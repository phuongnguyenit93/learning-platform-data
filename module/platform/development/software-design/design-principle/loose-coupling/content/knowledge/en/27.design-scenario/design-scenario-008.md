# Evaluating Direct Calls vs. Event Publishing for Post-Order Processing

When a customer places an order, the system often needs to carry out multiple tasks: reserve inventory, authorize payment, create a shipment request, send a confirmation email, update loyalty points, update search indexes, and record analytics data. These tasks do not share the same completion requirements. Some decisions directly determine whether the order can be accepted; others can complete after the order has been recorded.

**Direct (synchronous) calls fit when the ordering flow needs a component's result before making the current decision. Event-driven processing fits when a business fact has already occurred and other components can react asynchronously under an eventual contract.** The choice is not based on one approach being newer or requiring less code. It rests on business invariants, user experience, acceptable latency, fault tolerance, and the level of autonomy needed between components.

This lesson analyzes the post-order scenario in the **Loose Coupling Design Principles** module. Learners will compare direct calls, event publishing, and a hybrid of both; identify which tasks sit on the critical path; design intermediate states; handle dual writes, retries, and duplicates; and reach an explainable, verifiable decision.

## 1. Context: an order triggers many post-creation tasks

An online store receives an order placement request. The Order Service validates the cart, calculates totals, and saves the order. Afterward, the system must coordinate with other components:

| Task | Owning component | Immediate result required? |
|---|---|---|
| Check and reserve inventory | Inventory | Depends on order status semantics |
| Authorize payment | Payment | Depends on order acceptance policy |
| Create shipment request | Fulfillment/Shipping | Often processable after the order qualifies |
| Send email or push notification | Notification | Usually does not need to block the order response |
| Award loyalty points | Loyalty | Processable later; must prevent duplicate awards |
| Update search index | Search | Usually tolerates delay |
| Send analytics data | Analytics | Usually processed asynchronously |
| Generate invoice or receipt | Billing | Depends on regulations and issuance timing |

Every task may be important, yet importance does not mean it must complete within the same HTTP request. Distinguish:

- **Order acceptance preconditions:** if unmet, the system must not confirm the order in the corresponding state.
- **Post-processing tasks:** executed after a business event has occurred; transient errors do not necessarily invalidate the initial acceptance decision.
- **Tasks requiring a result before transitioning state:** can run asynchronously while the order stays in a `Pending` state until the result arrives.

### 1.1. Example order states

~~~text
Draft
  -> PendingValidation
  -> PendingPayment
  -> Confirmed
  -> FulfillmentPending
  -> Shipped

Failure branches:
  -> Rejected
  -> PaymentFailed
  -> Cancelled
~~~

Statuses must accurately reflect what the system has confirmed. If payment has only been requested, do not display the order as `Paid`. If an email has not been sent yet, do not treat that as a reason to revert an order from `Confirmed` to `Failed` unless email delivery is an order invariant.

### 1.2. Decision question

Once the Order Service has saved the order, should it:

1. call each service directly to execute follow-up tasks and wait for results;
2. publish `OrderPlaced` so consumers handle their own work;
3. or combine synchronous calls for critical decisions with events for work that can happen later?

To answer, clarify what "order placed successfully" means. Success might mean the system accepted the request and created a `Pending` order, or that inventory was reserved and payment authorized. Those two definitions lead to different designs.

## 2. Classify tasks by critical path

The critical path is the set of operations whose results are needed before the current flow can finish or make its decision. Do not place every post-order task on the critical path merely because they are triggered by the same request.

### 2.1. Tasks that often require decisions before confirmation

Depending on business policy, this may include:

- validating prices and order rules;
- checking or reserving inventory;
- running risk checks;
- authorizing payment;
- verifying purchase limits or ordering eligibility.

If any result is missing, the order may need to remain `Pending` rather than `Confirmed`. Execution can be synchronous or asynchronous; what matters is that states and contracts do not declare completion prematurely.

### 2.2. Tasks that can usually run later

Common examples:

- sending confirmation emails;
- sending push notifications;
- updating search indexes;
- emitting analytics events;
- updating dashboards;
- syncing data to CRM;
- awarding loyalty points once qualifying business conditions are met.

These tasks usually do not need to block the order response. However, "can happen later" does not mean "can be lost." Reliable delivery, retries, observability, and terminal failure handling are still required.

### 2.3. Tasks that can be asynchronous yet remain business conditions

Fulfillment may take seconds or minutes to confirm warehouse allocation, carrier availability, or delivery schedules. An order can be created first in `AwaitingFulfillment`. Only when the result arrives does the service advance the state.

This is stateful asynchronous processing, not an optional side effect.

### 2.4. Illustrative classification table

| Task | On critical path by default? | Suggested handling |
|---|---:|---|
| Validate cart structure and prices | Yes | Inside Order Service or via well-contracted queries |
| Reserve inventory | Depends on confirmation policy | Synchronous if immediate decision needed; or async reservation workflow with `Pending` |
| Authorize payment | Depends on acceptance policy | Synchronous or stateful async workflow |
| Send confirmation email | Usually no | Event + Notification consumer |
| Update search index | Usually no | Event + projection |
| Send analytics | No | Event + Analytics consumer |
| Create shipment | Usually a downstream step | Event/command with fulfillment state |
| Award points | Depends on eligibility milestone | Event after business milestone, idempotent consumer |

## 3. Option A: direct calls after order placement

In this approach, the Order Service calls downstream services in a defined order and waits for responses. It is easy to follow when steps are few and the caller needs immediate results.

### 3.1. Direct call flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant I as Inventory
    participant P as Payment
    participant F as Fulfillment
    participant N as Notification
    C->>O: PlaceOrder
    O->>O: Validate and save Pending
    O->>I: ReserveInventory
    I-->>O: Reserved
    O->>P: AuthorizePayment
    P-->>O: Authorized
    O->>O: Mark Confirmed
    O->>F: CreateShipment
    F-->>O: ShipmentAccepted
    O->>N: SendConfirmation
    N-->>O: Accepted
    O-->>C: Order result
~~~

This illustrates calling every dependency sequentially for comparison. In practice, keep only steps requiring immediate results on the critical path; notifications are usually deferred. Each service typically has its own transaction. Do not hold Order's database transaction open across network calls to Inventory, Payment, Fulfillment, and Notification.

### 3.2. Advantages

- Callers receive step outcomes within the same request.
- Execution order is explicit in code.
- Errors can be returned directly if a step determines the current outcome.
- Fewer operational components when there are only a few dependencies.
- Easier to debug at small scale if tracing and error mapping are well designed.

### 3.3. Disadvantages

- Latency accumulates across each service.
- Order depends on the availability of every service in the chain.
- One slow dependency can cause the order request to time out.
- Reordering steps or adding services increases caller complexity.
- Failures after one service has committed can leave partial state.
- Improper retries can duplicate reservations, payments, or shipments.

### 3.4. Cumulative latency

If Order calls three services sequentially, total response time is roughly:

\[
T_{request} = T_{order} + T_{inventory} + T_{payment} + T_{other}
\]

This is an approximation excluding queueing, network overhead, retries, and serialization. If independent calls run in parallel, latency approaches the slowest call, though that is valid only when there are no ordering dependencies and the system handles partial failures properly.

### 3.5. Chained availability coupling

If a request requires both Inventory and Payment, completion probability depends on both being available during that window. An outage in one external service can break order placement even while Order Service is healthy.

Timeouts, circuit breakers, bulkheads, and fallbacks limit blast radius, yet do not remove business dependencies.

## 4. Dual-write risks when calling after commit

A common design mistake is saving the order in the database and then calling other services directly:

~~~java
@Transactional
public OrderId placeOrder(PlaceOrder command) {
    Order order = orderRepository.save(Order.create(command));
    paymentClient.authorize(order.id(), order.total());
    notificationClient.sendConfirmation(order.id());
    return order.id();
}
~~~

This snippet has several flaws:

- Network calls happen inside a database transaction.
- The transaction can hold locks while waiting on dependencies.
- Payment might authorize successfully while the Order transaction rolls back.
- Order commits, then the process crashes before sending the notification.
- Response timeouts leave it unknown whether the target service executed the side effect.

### 4.1. Two dangerous gaps

**Commit first, call later:** Order is saved, yet the process crashes before calling Payment or Notification. Post-processing work may be dropped.

**Call first, commit later:** Payment or Inventory executes a side effect, yet the Order transaction fails. The system needs compensation or reconciliation.

### 4.2. No transaction annotation automatically solves dual writes

`@Transactional` generally manages transactions for resources registered with the transaction manager. It does not automatically make HTTP calls or broker publishes atomic with a database transaction.

### 4.3. When direct calls are mandatory

Ensure:

- every call has a timeout;
- commands carry a stable idempotency key;
- the caller can query status when a response is unknown;
- compensation exists for committed side effects;
- durable workflow state exists to resume after crashes;
- bounded retry policies exist;
- reconciliation runbooks exist for unknown outcomes.

If work must be guaranteed to run after commit, an in-memory direct call is not durable enough. Use an outbox/work queue to persist the work, then let a worker invoke the target service.

## 5. Option B: publishing an OrderPlaced event

In the event-driven approach, the Order Service publishes a business event once the order is recorded. Consumers subscribe to the event and execute work within their own responsibilities.

### 5.1. Event flow

~~~mermaid
flowchart TD
    C["Client"]
    O["Order Service"]
    DB[("Order DB + Outbox")]
    R["Outbox Relay"]
    B[("Event Broker")]
    W["Order Confirmation Workflow"]
    I["Inventory"]
    P["Payment"]
    F["Fulfillment"]
    N["Notification Consumer"]
    A["Analytics Consumer"]
    C --> O
    O --> DB
    DB --> R
    R --> B
    B --> W
    W -->|ReserveInventory| I
    I -->|Reserved or Rejected| W
    W -->|AuthorizePayment| P
    P -->|Authorized or Declined| W
    W -->|CreateShipment| F
    B --> N
    B --> A
~~~

The Order Service does not need to know every consumer. It publishes the event per contract; each consumer processes it and updates its own data.

The diagram separates `Order Confirmation Workflow` from independent consumers. If inventory reservation must finish before payment authorization, the workflow owner coordinates that order; do not let two consumers run concurrently just because both subscribe to `OrderPlaced`. Notification and Analytics can react independently when there is no business dependency between them.

### 5.2. Advantages

- Callers can return a response early after the order is recorded.
- Producers do not need to know the concrete list of consumers.
- Consumers can scale and deploy independently.
- One failing consumer does not necessarily block others.
- New consumers can be added without modifying call flows in the Order Service.
- Brokers support buffering, retries, and smoothing uneven load.

### 5.3. Disadvantages

- Final confirmed status is not immediately available.
- `Pending` and intermediate states must be modeled explicitly.
- Events can be delivered multiple times or out of order.
- Schema, versioning, retention, and compatibility must be managed.
- Requires monitoring lag, dead-letter queues, retries, and reconciliation.
- Distributed business flows are hard to trace without correlation IDs and tracing.

### 5.4. Events do not eliminate coupling

Producers and consumers still couple on:

- event names and meanings;
- schemas and versions;
- ordering rules;
- delivery semantics;
- timing of when events are emitted;
- data carried in the event.

Events reduce direct-call coupling and implementation coupling, yet introduce a data and operational contract. That contract must be governed like an API.

## 6. How do business events differ from commands?

Do not use events and commands interchangeably.

### 6.1. Events describe what happened

Examples:

- `OrderPlaced`;
- `OrderConfirmed`;
- `PaymentAuthorized`;
- `InventoryReserved`;
- `ShipmentCreated`.

Event names typically use past tense because they announce an already occurred fact. The producer owns the decision to emit the event.

### 6.2. Commands request an action

Examples:

- `ReserveInventory`;
- `AuthorizePayment`;
- `CreateShipment`;
- `CancelOrder`.

A command targets an owner or handler responsible for executing the action. It can be rejected.

### 6.3. Do not emit OrderConfirmed when only PlaceOrder was received

If an order has only been saved in `PendingPayment`, the accurate event is `OrderPlaced` or `OrderPendingPayment`. Emit `OrderConfirmed` only once confirmation preconditions are met.

Consumers should not have to guess whether an event means "request received" or "all conditions satisfied."

### 6.4. What data should an event carry?

An event should carry the data consumers need without exposing the entire internal aggregate. It may include:

- event ID;
- event type and version;
- order ID;
- necessary customer reference;
- item references and quantities;
- currency and amount if needed by consumers;
- `occurredAt`;
- correlation ID and causation ID.

Avoid placing unnecessary personal data or secrets into events. If consumers need extra data, consider a contracted query API rather than publishing entire database records.

## 7. Ensure OrderPlaced is never lost: Transactional Outbox

If the Order Service commits the order yet fails to publish the event, consumers may never learn the order was created. Transactional Outbox stores the order and outgoing event in the same transaction.

### 7.1. Write Order and Outbox in the same transaction

~~~java
@Transactional
public OrderId placeOrder(PlaceOrder command) {
    Order order = Order.create(command);
    orderRepository.save(order);

    OrderPlaced event = OrderPlaced.from(order);
    outboxRepository.append(
        OutboxMessage.create(event.eventId(), event)
    );

    return order.id();
}
~~~

If the transaction commits, both `Order` and `OutboxMessage` exist. If it rolls back, neither exists.

### 7.2. Relay publishes events after commit

A relay or CDC connector reads the outbox and publishes messages. Once the broker acknowledges receipt, the relay marks or checkpoints the record per the chosen mechanism.

Do not publish messages directly before database commit assuming the transaction will succeed.

### 7.3. Outbox can publish duplicates

A relay may publish successfully and crash before saving its checkpoint. Upon restart, it may republish the event. Therefore, Outbox typically guarantees at-least-once delivery rather than end-to-end exactly-once on its own.

Consumers must be idempotent. Stable event IDs enable consumers to detect duplicates.

### 7.4. Outbox requires operations

Monitor:

- unpublished record count;
- age of the oldest unpublished record;
- publish failures;
- retry counts;
- time from commit to publish;
- dead-letter or poison events;
- storage size and cleanup.

An outbox is a durable mechanism needing an owner, alerts, and recovery procedures.

## 8. Consumers handle events safely

An event may be delivered multiple times, a consumer may crash mid-processing, or messages may arrive out of order. Consumers must be designed for these cases.

### 8.1. Idempotent consumers

~~~java
@Transactional
public void handle(OrderPlaced event) {
    if (!inboxRepository.insertIfAbsent(event.eventId())) {
        return;
    }

    loyaltyRepository.awardPendingPoints(
        event.orderId(),
        event.customerId(),
        event.total()
    );
}
~~~

`insertIfAbsent` must execute atomically with a unique constraint on event ID. The inbox record and loyalty mutation must share the same local transaction. If the transaction rolls back, the consumer can reprocess; if it commits, duplicates are skipped.

If a consumer calls an external API or sends an email, database transactions do not protect that side effect. An idempotency key at the target service, a dedicated outbox, or an equivalent deduplication mechanism is required.

### 8.2. Bounded retries

Retries should distinguish:

- transient errors like timeouts or rate limits;
- configuration or authentication errors;
- invalid data;
- non-retryable business errors;
- unknown errors requiring status queries.

Use backoff, jitter, retry limits, and dead-letter queues for messages that cannot be processed automatically.

### 8.3. Ordering and event versions

If a consumer receives `OrderCancelled` before `OrderPlaced` due to retries or different partitions, it must know how to respond. Use aggregate sequence/version numbers, partition keys by order ID, and guarded state transitions.

Never assume a broker guarantees global ordering. Understand the exact ordering guarantees and configuration of your broker.

### 8.4. Consumers must check current state

An older event must not regress a newer state. Consumers can inspect aggregate versions or permit only valid transitions. If a late event arrives after an order is `Cancelled`, the consumer needs explicit business rules instead of applying it blindly.

## 9. Option C: combining direct calls and events

In many systems, a sensible balance keeps decisions needing immediate results on the critical path while publishing events for work that can run later.

### 9.1. Hybrid flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant I as Inventory
    participant P as Payment
    participant DB as Order DB + Outbox
    participant B as Broker
    participant N as Notification
    participant F as Fulfillment
    C->>O: PlaceOrder
    O->>I: ReserveInventory
    I-->>O: Reserved
    O->>P: AuthorizePayment
    P-->>O: Authorized
    O->>DB: Save Confirmed + OrderConfirmed
    DB-->>O: Commit
    O-->>C: Confirmed
    DB->>B: Relay OrderConfirmed
    B-->>N: Event
    B-->>F: Event
~~~

This example assumes stock reservation and payment authorization must return results before the order is `Confirmed`. If either can complete later, use a `Pending` state and an asynchronous workflow.

### 9.2. Do not hold Order transactions open during network calls

A generally safer design:

1. create the operation/order in a `Pending` state;
2. commit the initial state;
3. execute commands to services whose results are required;
4. record outcomes in a new local transaction;
5. emit corresponding events via outbox;
6. if the process crashes, let a durable workflow or reconciliation resume from saved state.

Specific steps depend on the business. The key point is never assuming a database transaction covers HTTP calls to other services.

### 9.3. Post-processing tasks use events

Once the order is confirmed, the Order Service emits `OrderConfirmed`. Notification, Analytics, Search, and other consumers process independently.

If Notification slows down, the order remains `Confirmed`. Notification needs retries and can report delivery status separately. If Fulfillment is mandatory before the order transitions to `ReadyToShip`, it needs its own workflow and states.

### 9.4. Hybrid does not mean calling everything everywhere

Use synchronous calls only for dependencies whose outcomes are required for the immediate decision. Other tasks should use events or durable queues. If a service both calls directly and subscribes to an event for the same side effect, prevent duplicate execution and establish a single ownership path.

## 10. Comparing the three options

| Criterion | Direct calls | Event-driven | Hybrid |
|---|---|---|---|
| Initial response | Waits for synchronous steps | Can return right after recording | Waits for critical path |
| Latency | Accumulates across dependencies | Lower at producer | Moderate based on synchronous steps |
| Runtime coupling | Higher availability and timing coupling | Lower direct-call coupling | Limited to critical path |
| Contract coupling | Command/query APIs | Event schemas and semantics | Both, with clear boundaries |
| Intermediate states | May be hidden or need management | Usually must be modeled | Depends on workflow |
| Consumer extensibility | Caller must learn new dependencies | Add independent consumers | Good for post-processing |
| Error handling | Timeouts, retries, compensation | Retries, DLQ, replay, reconciliation | Combines both |
| Operational complexity | Grows with call chain | Broker and consumer operations | Must operate both communication styles |
| Best suited for | Immediate results needed, few dependencies | Many independent reactions after an event | Use cases with immediate invariants and deferred side effects |

No single option is best for every order. Evaluate each task and the meaning of the status returned by the API.

## 11. Task decision matrix

Ask these questions:

1. Is the result needed before returning the response or advancing state?
2. If delayed, which invariants could be violated?
3. If the target service is unavailable, is a `Pending` state acceptable?
4. Can the step be retried without creating duplicate side effects?
5. Does the consumer need immediate confirmation or only notification once an event happens?
6. Must multiple independent consumers react to the same event?
7. Who owns the data and final state?
8. What is the maximum acceptable latency?

### 11.1. Illustrative decisions

| Task | Illustrative decision | Rationale |
|---|---|---|
| Validate prices and coupons | Synchronous or inside Order | Needed to determine order total |
| Reserve inventory | Sync if immediate confirmation required; async if order is `Pending` | Anti-oversell invariant belongs to Inventory |
| Authorize payment | Sync or async workflow per policy | Clear payment status required before confirmation |
| Send confirmation email | Event | Need not block order creation; retryable |
| Search indexing | Event | Can be briefly stale |
| Analytics | Event | Does not affect order placement decision |
| Create shipment | Event/command after right milestone | Fulfillment has its own lifecycle and states |
| Award loyalty points | Event at qualifying milestone | Prevent double awarding and handle cancellations/refunds |

### 11.2. Check semantics before classifying

A task's name alone is not enough to decide. "Generate invoice" might mean an internal draft receipt or a legally binding invoice issued only after specific conditions. "Send email" might be a convenience notice or a legally mandated disclosure. Ask business owners about the consequences when a task is delayed or fails.

## 12. Model states and outcomes for clients

Asynchronous communication requires explicit response contracts so clients do not confuse accepted with completed.

### 12.1. Response when only accepted

~~~json
{
  "orderId": "ord-123",
  "status": "PENDING_CONFIRMATION",
  "operationId": "op-456"
}
~~~

This response indicates the order was recorded, while confirmation has not finished. The client can poll a status endpoint or receive notifications.

### 12.2. Response when confirmation conditions are met

~~~json
{
  "orderId": "ord-123",
  "status": "CONFIRMED"
}
~~~

Return `CONFIRMED` only when required invariants are satisfied. Never return this status simply because the Order Service published an event.

### 12.3. Operation status

Individual steps can be tracked:

| Operation | Example states |
|---|---|
| Inventory reservation | `PENDING` / `RESERVED` / `REJECTED` / `UNKNOWN` |
| Payment authorization | `PENDING` / `AUTHORIZED` / `DECLINED` / `UNKNOWN` |
| Notification | `PENDING` / `SENT` / `RETRYING` / `FAILED` |
| Fulfillment | `PENDING` / `ACCEPTED` / `REJECTED` / `COMPLETED` |

Not all internal states need to be exposed on public APIs. Expose the information clients need to understand outcomes and take next actions.

### 12.4. Timeouts and Unknown

A timeout only indicates the caller did not receive a response in time. The target service may have committed. Use stable request IDs, idempotency, and status queries to resolve unknown outcomes.

Never automatically issue a new command with a fresh ID just because the previous request timed out.

## 13. Ensure reliability for event workflows

Publishing events helps only if events are stored, delivered, processed, and observed reliably.

### 13.1. Producer responsibilities

Producers are responsible for:

- emitting events accurately after business facts occur;
- versioned schemas;
- stable event IDs;
- timestamps and aggregate versions where needed;
- omitting unnecessary data;
- durable storage prior to relay;
- publishing semantics and compatibility rules.

### 13.2. Consumer responsibilities

Consumers are responsible for:

- checking schema and version;
- idempotent handling;
- handling duplicates and out-of-order delivery;
- retrying transient failures;
- routing unrecoverable errors to a DLQ;
- recording metrics and logs with correlation IDs;
- never mutating another owner's data directly.

### 13.3. Broker responsibilities

Brokers provide delivery, persistence, partitioning, retention, and consumer coordination per configuration. Do not assume all brokers provide identical semantics. Read the exact guarantees of the platform in use.

### 13.4. Express "exactly-once" carefully

A broker may provide exactly-once semantics within a bounded scope, yet side effects on databases or external APIs still typically require idempotency. Do not claim an entire workflow is exactly-once if boundaries do not share a single transaction.

### 13.5. Dead-letter queues and replay

Repeatedly failing messages must be stored with failure reasons, event IDs, and enough context for investigation. Replays must be controlled to avoid repeating side effects or applying stale events over newer states.

## 14. Observability and operations

Direct calls and event-driven flows exhibit different failure modes. Both need tracing and metrics, while event workflows additionally need backlog and lag visibility.

### 14.1. Metrics for direct calls

- p50/p95/p99 latency per dependency;
- timeout and error rates;
- retry counts;
- circuit breaker state;
- connection pool saturation;
- count of requests failed due to dependencies.

### 14.2. Metrics for events

- outbox backlog;
- publish latency;
- consumer lag;
- processing duration;
- retry and dead-letter counts;
- age of oldest unprocessed event;
- duplicate rate;
- event-to-state convergence time.

### 14.3. Correlation IDs and trace context

Propagate correlation IDs or trace context from the order request through events and consumers. With multiple consumers, traces fan out into branches while staying linked by order ID and operation ID.

Never put tokens, secrets, or personal data into trace attributes.

### 14.4. Alert on business impact

Alerts should reflect what users or operations care about:

- orders stuck in `Pending` too long;
- payments lacking final resolution;
- unreleased reservations;
- notification backlogs exceeding thresholds;
- event consumers failing to converge;
- outbox relay stalling.

Alerting only on CPU or broker connections without tracking order states can miss business failures.

## 15. Analyze failure scenarios

Evaluate the architecture by asking what happens when each step fails.

| Scenario | Direct calls | Event-driven / hybrid |
|---|---|---|
| Order DB commits, then process crashes | Post-commit calls may never run | Outbox retains event for later relay |
| Inventory times out after reserving | Outcome unknown; query/idempotency/compensation | Consumer retries; command needs idempotency |
| Payment unavailable | Request waits or fails; can leave `Pending` | Workflow keeps retrying; order stays `Pending` |
| Notification provider errors | Can slow request if called synchronously | Consumer retries independently |
| Consumer receives event twice | Not applicable if not using events | Inbox/idempotency prevents duplicate handling |
| Events arrive out of order | Not applicable the same way, though responses may lag | Aggregate versions and guarded transitions |
| Broker unavailable | Unaffected if not using events, unless queued | Outbox backlog grows; alerts and relay recover |
| Side effect succeeds, response lost | Caller must query status | Consumer needs idempotency and tracking |

### 15.1. Order commits without emitting an event

With an outbox, the event record resides in the database within the same transaction. The relay publishes once the broker recovers. Without an outbox or durable queue, events can be lost in a crash window.

### 15.2. Consumer succeeds yet ACK fails

The broker may redeliver the event. Consumers must use event IDs or idempotency keys so points are not awarded, shipments created, or side effects executed twice.

### 15.3. Payment succeeds yet Order is not updated

The payment owner holds the authorization state. Order needs to query or receive an event to converge. If deadlines pass, reconciliation verifies state and advances or compensates per policy.

### 15.4. Order is cancelled during post-processing

A consumer might receive `OrderPlaced` after the order has already been cancelled. Events need aggregate versions or consumers must check current state before irreversible side effects. A subsequent `Cancelled` event must also trigger compensation for work already started.

## 16. Hybrid design example in Java

The following illustrates the Order Service saving state and outgoing events in one transaction. Stock reservation and payment are modeled as a stateful workflow; notifications are handled asynchronously via events.

### 16.1. Create order in awaiting state

~~~java
@Transactional
public OrderId placeOrder(PlaceOrder command) {
    Order order = Order.pendingConfirmation(command);
    orderRepository.save(order);

    outboxRepository.append(
        OutboxMessage.from(
            OrderPlaced.from(order)
        )
    );

    return order.id();
}
~~~

`OrderPlaced` announces the order was recorded. It does not assert that payment or inventory succeeded.

### 16.2. Workflow coordinates confirmation preconditions

A workflow handler can receive `OrderPlaced` and dispatch commands to Inventory and Payment sequentially or in parallel if business rules allow. Each step uses a stable operation ID and persists outcomes.

~~~java
public void startConfirmation(OrderPlaced event) {
    inventory.reserve(
        event.orderId(),
        event.items(),
        event.reservationRequestId()
    );
}
~~~

This snippet illustrates the idea. If Inventory responds synchronously, the workflow must persist the result and handle timeouts. If using command events, results arrive via events and the state machine advances upon receipt.

### 16.3. When preconditions are satisfied

~~~java
@Transactional
public void confirmOrder(OrderId orderId) {
    Order order = orderRepository.getRequired(orderId);
    order.confirm();
    orderRepository.save(order);

    outboxRepository.append(
        OutboxMessage.from(OrderConfirmed.from(order))
    );
}
~~~

`OrderConfirmed` is written in the same transaction as the `Confirmed` status. Consumers such as Notification and Analytics can process independently.

### 16.4. Notification consumer

~~~java
public void onOrderConfirmed(OrderConfirmed event) {
    notificationQueue.enqueue(
        event.eventId(),
        ConfirmationMessage.forOrder(event.orderId())
    );
}
~~~

In a real system, enqueuing also needs durable delivery and idempotency. If the Notification Service uses its own database, it can save the inbox record and notification job in one transaction before a worker calls the provider.

### 16.5. Note on transaction boundaries

Never wrap the entire chain of network calls in a single `@Transactional`. Each owner manages its own local transaction. The workflow persists progress state and uses commands/events to advance or compensate.

## 17. Decision analysis exercise

For each task below, decide whether to use direct calls, events, or hybrid. State your rationale and conditions:

1. Inventory must confirm reservation before the order becomes `Confirmed`.
2. The payment provider may return `Pending` with results arriving later via webhook.
3. Confirmation emails can be sent up to one minute late.
4. Search indexes must update, yet search screens tolerate brief staleness.
5. Loyalty awards points only once the order is delivered and unrefunded.
6. Analytics must receive every recorded order to compute funnels.

### 17.1. Decision table template

| Task | Invariant | Tolerable latency | Choice | Reliability mechanism |
|---|---|---|---|---|
| Reserve inventory | No overselling | Per order confirmation SLA | Fill in | Fill in |
| Payment | No duplicate authorization | Per order policy | Fill in | Fill in |
| Email | Not required before response | E.g. ≤ 1 minute | Fill in | Fill in |
| Search | Brief staleness allowed | Per search SLA | Fill in | Fill in |
| Loyalty | Award only after qualifying milestone | Can be post-delivery | Fill in | Fill in |
| Analytics | Does not mutate orders | Deferred processing | Fill in | Fill in |

### 17.2. Questions to answer

- At which state is an order considered successful?
- Which tasks can fail without changing the order placement outcome?
- If a required task fails after order creation, which state is persisted?
- Can it be retried safely?
- Who owns the data and final state?
- Is compensation required?
- How are users informed about pending states?
- How does the system detect backlogs or stuck workflows?

## 18. Criteria for selecting an approach

Use the table below to review decisions:

| Criterion | Direct calls | Event | Hybrid |
|---|---|---|---|
| Immediate result required | Strong | Weak unless awaiting events | Strong for selected steps |
| Multiple independent consumers | Caller must coordinate | Well suited | Well suited for post-processing |
| Tasks with repeatable side effects | Needs idempotency | Needs idempotency | Needed at both boundaries |
| Low-availability consumer | Impacts caller | Can buffer | Only critical dependencies impact caller |
| Multi-step sequencing needed | Orchestrator/caller | Saga/event workflow | Combined |
| Limited team broker operations | Simpler initially | Needs event operations capability | Needs ops capability for async part |
| Pending state acceptable | May not be needed if waiting | Usually required | Only for async workflows |

Do not choose event-driven processing if the team lacks monitoring, retries, replay, and duplicate handling. Do not choose direct calls merely to avoid operating a broker if doing so creates a long critical path coupling every task together.

## 19. Common mistakes

### 19.1. Publishing events before transaction commit

Consumers can process an `OrderPlaced` event while the Order transaction rolls back. Use an outbox or durable after-commit mechanism; in-memory after-commit callbacks can still be lost on process crashes.

### 19.2. Calling every service sequentially inside the request

Latency and availability coupling scale with dependency count. Classify tasks and keep only required outcomes on the critical path.

### 19.3. Treating HTTP 200 as all post-processing completed

If the API only confirms order recording, the response must express that state. Do not claim email, shipment, or loyalty are complete if they were only enqueued.

### 19.4. Using events as ownerless commands

Events describe what happened. If a producer wants a service to execute an action and needs an outcome, use a command or proper workflow contract.

### 19.5. Not versioning events

Independently released consumers can encounter new schemas. Compatibility rules, consumer contract tests, and deprecation plans are essential.

### 19.6. Assuming events are delivered once

Consumers can process duplicates. Use event IDs, inboxes, unique constraints, and idempotency for side effects.

### 19.7. Lacking recovery when consumers stall

Backlogs can grow unbounded or messages pile into dead-letter queues. Alerts, replay procedures, and operational owners are needed.

### 19.8. Using events to obscure an unclear workflow

Multiple consumers react to `OrderPlaced`, yet nobody owns the final state of the process. When multi-step coordination and compensation are needed, consider Saga orchestration or a workflow owner.

### 19.9. Confusing OrderPlaced and OrderConfirmed

The two events carry different semantics. Using the wrong one can cause consumers to initiate shipping or award loyalty points before business conditions are met.

### 19.10. Ignoring cancellations and refunds

Post-order workflows must define what happens if an order is cancelled while payment, inventory, or fulfillment is in progress. Never assume steps already executed vanish on their own.

## 20. Decision-making process

When designing post-order processing:

1. **Define success:** order created, order confirmed, or full fulfillment completed?
2. **List tasks:** inventory, payment, shipment, notification, loyalty, search, and analytics.
3. **Identify owners:** which service owns the data and invariants of each task?
4. **Classify the critical path:** which results are required before returning a response or advancing state?
5. **Choose communication style:** direct calls, async commands/events, or hybrid.
6. **Place transaction boundaries:** never assume HTTP/broker operations share a database transaction.
7. **Guard dual writes:** use an outbox when state changes and events must commit atomically.
8. **Define state machines:** `Pending`, `Confirmed`, `Failed`, `Unknown`, `Cancelled`, and per-operation states.
9. **Design idempotency:** request IDs, event IDs, inboxes, and unique constraints.
10. **Define timeouts/retries:** classify errors, backoff, limits, and circuit breakers.
11. **Design compensation:** release reservations, void/refund payments, or cancel shipments per business semantics.
12. **Design observability:** correlation IDs, latency, backlogs, lag, retries, and workflow states.
13. **Test failure paths:** crashes, duplicates, timeouts, out-of-order events, broker outages, and partial success.
14. **Evaluate UX:** do responses and displayed statuses accurately reflect what has completed?
15. **Document the decision:** rationale, trade-offs, SLOs, owners, and review triggers.

## 21. Review checklist

- [ ] Is the meaning of "order placed successfully" defined precisely?
- [ ] Are immediate invariants distinguished from post-processing?
- [ ] Does every task have a clear service owner?
- [ ] Are synchronous calls restricted to the necessary critical path?
- [ ] Are database transactions kept closed during long network calls?
- [ ] Are orders and outgoing events stored durably via outbox or equivalent?
- [ ] Do events strictly describe facts that occurred with clear semantics?
- [ ] Do consumers implement idempotency and duplicate handling?
- [ ] Are timeouts, retries, dead-letter queues, and replays in place?
- [ ] Are `Pending`/`Unknown` states and corresponding status queries modeled?
- [ ] Are cancellations, compensation, and reconciliation handled?
- [ ] Do event schemas have versioning and compatibility policies?
- [ ] Are metrics tracked for outbox backlog, consumer lag, and convergence time?
- [ ] Do API responses avoid claiming unfinished tasks are done?
- [ ] Does the decision explain latency, availability, coupling, and operational costs?

## 22. Key takeaways

- Not every post-order task must finish before returning a response.
- Direct calls fit when callers need immediate results to protect invariants or decide current state.
- Events fit when a business fact has occurred and multiple consumers can react independently afterward.
- Events reduce call coupling yet introduce schema, semantic, and operational coupling.
- Hybrid often fits best by keeping critical decisions on the critical path and handling downstream side effects via events.
- Never hold database transactions open while waiting on multiple network calls.
- Transactional Outbox mitigates dual-write risks; consumers still need idempotency because events can be redelivered.
- `Pending`, `Unknown`, retries, compensation, and reconciliation must be modeled explicitly.
- Define "order placed successfully" before picking communication styles; API statuses must accurately reflect what is actually complete.

Good design does not try to force every task to be synchronous or asynchronous. It places every decision at the service owning the invariant, keeps the critical path short, and uses clear event contracts for deferred work. This gives components greater autonomy while ensuring orders are confirmed accurately and post-processing tasks are never lost during failures.
