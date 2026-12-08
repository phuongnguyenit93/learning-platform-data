# Orchestration Saga and Choreography Saga in Distributed Transactions

## 1. Problem: a business process spanning multiple services

In an e-commerce system, an order placement request may require multiple independent decisions:

1. **Ordering** records order `ORD-1001`.
2. **Inventory** checks and reserves items.
3. **Payments** validates a payment method and performs authorization/capture according to policy.
4. **Fulfillment** creates a processing or shipping request.
5. **Notifications** sends a confirmation message.

If each business capability lives in a Microservice owning its own database, they no longer share a single database transaction. Each service can commit its own changes and then lose connectivity, crash, or become unable to reach the next service.

For example, Inventory reserved 2 books, but Payments declines the payment. The system must not leave stock reserved indefinitely. Conversely, if funds were captured but the shipment-creation service fails, refunding or continuing must follow business policy—you cannot simply execute SQL `ROLLBACK` across every database.

**Saga** is a pattern for organizing a distributed business process as a sequence of **local transactions** and **compensating actions** when needed. There are two common coordination styles:

- **Orchestrated Saga (orchestration):** a Saga Orchestrator / Process Manager tracks progress and issues commands to services; it decides the next step based on received outcomes.
- **Choreographed Saga (choreography):** services emit business events, and interested services react and execute their own next local transactions per an agreed contract; a central coordinator is not required.

Both are **workflow-organization choices**, not mechanisms that turn multiple databases into a single global ACID transaction. This lesson helps you decide when to use each style, handle failures, and avoid common pitfalls.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why local transactions do not automatically guarantee the entire checkout is atomic.
2. Identify the components of a Saga: forward steps, outcomes, waiting states, compensating actions, and terminal points.
3. Diagram the same order flow using **orchestration** and **choreography**.
4. Distinguish **commands**, **domain events**, **reply/outcome events**, and **compensation commands**.
5. Design idempotency, outbox/inbox, timeouts, retries, reconciliation, and durable Saga state persistence.
6. Recognize the limits of compensation: some compensating actions are not complete undos.
7. Compare observability, coupling, ownership, and complexity between the two strategies.
8. Describe a Java/Spring implementation and how to test hard failure branches.
9. Recognize situations where orchestration and choreography should be combined or a simpler architecture chosen.

## 2. Why are distributed transactions a distinct problem?

### 2.1. A local transaction does not span all services

An Order Service can use a PostgreSQL transaction:

~~~sql
BEGIN;
INSERT INTO orders (order_id, status)
VALUES ('ORD-1001', 'PENDING');
COMMIT;
~~~

Inventory Service also has a stock-reservation transaction:

~~~sql
BEGIN;
UPDATE stock
SET available_qty = available_qty - 2,
    reserved_qty = reserved_qty + 2
WHERE sku = 'BOOK-01'
  AND available_qty >= 2;
INSERT INTO reservations (...) VALUES (...);
COMMIT;
~~~

Payments has its own database and may call a payment gateway outside the organization. No single SQL `ROLLBACK` statement automatically undoes all three systems plus operations already sent to the payment provider.

Once Inventory commits a reservation, Ordering cannot use a local transaction to return the stock. It must ask Inventory to execute a new business operation, such as **ReleaseReservation**, which Inventory validates and commits.

### 2.2. Local ACID differs from workflow-wide business consistency

A local transaction can guarantee invariants inside the database it owns:

- Inventory does not reserve more than available stock under the agreed inventory model.
- Payments does not record the same provider transaction ID twice.
- Ordering does not transition from `CANCELLED` to `DELIVERED` in violation of its state machine.

Across the entire process, however, intermediate states can exist:

~~~text
Order    = PENDING_PAYMENT
Stock    = RESERVED
Payment  = PROCESSING
Shipment = NOT_CREATED
~~~

This is not necessarily corrupted data. It can be **valid in-progress state**. Saga design must define temporary states, processing deadlines, observability, and follow-up actions so those states do not linger unintentionally forever.

### 2.3. Saga is not Two-Phase Commit

**Two-Phase Commit (2PC)** attempts to coordinate a commit/abort decision across participants supporting an appropriate transaction protocol. In Microservices, using 2PC across diverse technologies or payment gateways is often infeasible or introduces undesirable coupling and availability risks.

**Saga** lets each local transaction complete and uses compensating business actions when a subsequent step fails to meet conditions. The trade-off is accepting a window during which service states are not yet consistent with each other and proactively handling cases that cannot be completely undone.

Do not claim 2PC is always wrong or Saga is always right: the problem and participating systems determine the choice. Saga is especially useful when multiple participants do not share a transaction manager and require resilient progress.

## 3. What components make up a Saga?

A Saga can be described as follows:

| Component | Role | Example |
| --- | --- | --- |
| Saga ID | Identifies one workflow execution | `saga-checkout-1001` |
| Correlation ID | Links related messages | `checkout-1001` |
| Business entity ID | Business object being processed | `ORD-1001` |
| Local transaction | Change owned by a single context | Inventory records reservation |
| Forward action | Action advancing the workflow | `ReserveStock`, `AuthorizePayment` |
| Reply/business event | Announces a confirmed outcome | `StockReserved`, `PaymentAuthorized` |
| Compensating action | Corrective step when needed | `ReleaseStock`, `VoidAuthorization` |
| Saga state | Current step and workflow status | `WAITING_FOR_PAYMENT` |
| Deadline/timer | Wait limit and stall detection | reservation expiration |
| Idempotency key | Identifies an operation to avoid duplicate execution | `reserve-ORD-1001` |
| Recovery metadata | Data for retries/reconciliation | `attemptId`, `version`, `lastError` |

**Saga ID** does not have to equal Order ID. One Order may have separate checkout, cancel, and refund Sagas. Correlation ID is for observability or linking; do not mechanically reuse a correlation ID as an idempotency key for commands with different semantics.

## 4. Choosing a single workflow for a fair comparison

Let us use the same illustrative process:

~~~text
1. Create Order in PENDING state
2. ReserveStock
3. AuthorizePayment
4. ConfirmOrder
5. RequestFulfillment
6. Complete checkout workflow
~~~

Possible **compensating steps** include:

~~~text
ReserveStock succeeds, Payment declined:
  -> ReleaseStock
  -> CancelOrder

Payment authorized, subsequent step fails:
  -> VoidPaymentAuthorization (if still permitted)
  -> ReleaseStock
  -> CancelOrder

Payment already captured:
  -> RefundPayment (if policy requires)
  -> track RefundSucceeded and related obligations
~~~

**Authorize, capture, void, and refund are distinct financial operations.** You cannot assume every payment gateway supports voiding after capture or instant refunds. Flows must align with business policy and provider contracts.

In this example, **Notifications is not a step guaranteeing checkout success**: a failed confirmation email should not automatically cancel a paid order. It is a side effect that can be retried and monitored independently. This is an important boundary when designing Sagas.

## 5. Centralized Coordination Saga — Orchestration

### 5.1. Mental model

A **Saga Orchestrator** persists workflow state and decides the next step:

~~~mermaid
flowchart TB
    U[Client] --> O[Ordering API]
    O --> SG[Saga Orchestrator / Process Manager]
    SG -->|ReserveStock command| I[Inventory]
    I -->|StockReserved / StockRejected| SG
    SG -->|AuthorizePayment command| P[Payments]
    P -->|PaymentAuthorized / PaymentRejected| SG
    SG -->|ConfirmOrder command| O
    SG -->|RequestFulfillment command| F[Fulfillment]
    F -->|FulfillmentAccepted / Rejected| SG
~~~

Each service retains authority over its local transactions. The Orchestrator **must never** directly write to Inventory's or Payments' private database just because it is "central."

The Orchestrator manages **cross-context sequencing and workflow policy**. Inventory manages stock invariants; Payments manages financial transaction state; Ordering manages the Order lifecycle; Fulfillment manages shipments.

### 5.2. Happy path

~~~mermaid
sequenceDiagram
    autonumber
    participant S as Checkout Saga Orchestrator
    participant I as Inventory
    participant P as Payments
    participant O as Ordering
    participant F as Fulfillment

    S->>I: ReserveStock(orderId, operationId)
    I-->>S: StockReserved(reservationId)
    S->>P: AuthorizePayment(orderId, paymentOperationId)
    P-->>S: PaymentAuthorized(paymentId)
    S->>O: ConfirmOrder(orderId)
    O-->>S: OrderConfirmed
    S->>F: RequestFulfillment(orderId)
    F-->>S: FulfillmentAccepted
    S->>S: Mark Saga COMPLETED
~~~

**An event named `StockReserved` must signify that the business transaction has committed**, not merely that "the request message was received." If only enqueued, the outcome must carry a different status so the Orchestrator does not advance prematurely.

### 5.3. Failure and compensation flow

Suppose Inventory reserved stock but Payments rejects:

~~~mermaid
sequenceDiagram
    autonumber
    participant S as Checkout Saga
    participant I as Inventory
    participant P as Payments
    participant O as Ordering

    S->>I: ReserveStock
    I-->>S: StockReserved(RES-1)
    S->>P: AuthorizePayment
    P-->>S: PaymentRejected
    S->>S: Enter COMPENSATING
    S->>I: ReleaseStock(RES-1)
    I-->>S: StockReleased
    S->>O: CancelOrder(reason=PAYMENT_REJECTED)
    O-->>S: OrderCancelled
    S->>S: Mark Saga COMPENSATED
~~~

The Orchestrator manages the compensation sequence and each task's status. If `ReleaseStock` times out, it **must not immediately record `StockReleased`**. It must inspect the reservation status, safely retry with the same operation ID, or route into reconciliation.

### 5.4. Orchestrator states

One possible design:

~~~text
CREATED
  -> RESERVING_STOCK
  -> STOCK_RESERVED
  -> AUTHORIZING_PAYMENT
  -> PAYMENT_AUTHORIZED
  -> CONFIRMING_ORDER
  -> REQUESTING_FULFILLMENT
  -> COMPLETED

Any eligible step with a business error:
  -> COMPENSATING
  -> WAITING_FOR_COMPENSATION
  -> COMPENSATED / MANUAL_REVIEW

Any step with an unclear outcome:
  -> WAITING_FOR_RECONCILIATION
  -> proceed or compensate based on verified truth
~~~

Status names are illustrative. With multiple failure points and resources, store **step statuses**, operation IDs, deadlines, Saga version, and received outcomes rather than a single enum alone.

### 5.5. Advantages of orchestration

- **Clear control flow:** a single state machine represents the full process.
- **Centralized timeout/timer management:** easy to spot Sagas waiting too long.
- **Explicit compensation:** the Orchestrator knows which steps finished and need compensating.
- **Workflow observability and operations:** query by Saga ID, current step, retries, last error.
- **Easier branch testing:** decision logic and failure handling are centralized.
- **Fits complex multi-step/conditional flows:** especially with waiting for events, human approvals, deadlines, and complex compensations.

### 5.6. Disadvantages and risks

- The Orchestrator can become a **central concentration of logic**, requiring clear ownership and resilient operations.
- Process changes may require updating the workflow definition.
- Placing inventory validation, pricing rules, and warehouse logic inside the Orchestrator **violates context boundaries**.
- System progress may depend on Orchestrator availability; persistence, HA, and recovery are mandatory.
- Putting too many synchronous calls inside one orchestrator handler holds requests open and undermines durable wait states.

A good Orchestrator coordinates **sequencing policy**, without mutating into a "super service" with permission to modify every database.

## 6. Event-Driven Coordination Saga — Choreography

### 6.1. Mental model

In choreography, contexts listen to key events and independently execute their own business steps. There is no dedicated service issuing commands for every step.

~~~mermaid
flowchart LR
    O[Ordering] -->|OrderPlaced| B[(Event Broker)]
    B -->|OrderPlaced| I[Inventory]
    I -->|StockReserved| B
    B -->|StockReserved| P[Payments]
    P -->|PaymentAuthorized| B
    B -->|PaymentAuthorized| O
    O -->|OrderConfirmed| B
    B -->|OrderConfirmed| F[Fulfillment]
    F -->|FulfillmentAccepted| B
~~~

Edges go through the broker to emphasize that the publisher does not directly invoke another handler. The broker **does not decide the business workflow**: each subscriber reacts according to its contract.

### 6.2. Happy path

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Ordering
    participant B as Broker
    participant I as Inventory
    participant P as Payments
    participant F as Fulfillment

    O->>O: Persist Order PENDING
    O->>B: Publish OrderPlaced
    B-->>I: OrderPlaced
    I->>I: Reserve stock locally
    I->>B: Publish StockReserved
    B-->>P: StockReserved
    P->>P: Authorize payment locally
    P->>B: Publish PaymentAuthorized
    B-->>O: PaymentAuthorized
    O->>O: Confirm order locally
    O->>B: Publish OrderConfirmed
    B-->>F: OrderConfirmed
    F->>F: Accept fulfillment locally
    F->>B: Publish FulfillmentAccepted
~~~

Event contracts must clarify emission conditions: `OrderPlaced` means the order is recorded, not necessarily paid; `PaymentAuthorized` means the provider confirmed a valid authorization, not necessarily settled funds.

### 6.3. Rejection and compensation flow

Suppose Payments declines:

~~~mermaid
sequenceDiagram
    autonumber
    participant I as Inventory
    participant B as Broker
    participant P as Payments
    participant O as Ordering

    I->>B: StockReserved(orderId, reservationId)
    B-->>P: StockReserved
    P->>P: Authorization rejected
    P->>B: PaymentRejected(orderId)
    B-->>I: PaymentRejected
    I->>I: Release reservation
    I->>B: StockReleased(orderId, reservationId)
    B-->>O: PaymentRejected + StockReleased
    O->>O: Cancel order when required conditions met
    O->>B: OrderCancelled
~~~

This scenario requires clearly defining **who aggregates overall workflow state**. Ordering may own the checkout/order lifecycle and know when `Cancelled` conditions are met. Choreography does not mean no service holds state or timers.

### 6.4. Advantages of choreography

- Contexts emit **domain events** and react autonomously to what matters to them.
- Producers do not need to know all consumers or issue direct step-by-step commands.
- Fits short, linear flows or flows with multiple independent side effects.
- Easy to add a new consumer such as Analytics or Notifications without changing the producer if event contracts are stable.
- Each team manages its own context's reactive logic.

### 6.5. Disadvantages and risks

- **Workflow logic scattered across codebases:** hard to tell who decides the final step.
- **Hidden coupling via events:** changing event semantics can break multiple consumers.
- **Event storms and loops:** event A triggers B, B emits C, C triggers A.
- **Hard to tell when the workflow finishes:** each context maintains different local state.
- **Distributed timeouts and compensation:** may be unclear who detects stalled steps, retries, or escalates.
- **Difficult end-to-end testing:** requires integration tests across multiple listeners and contracts.
- **Hard to reconstruct timelines:** requires correlation IDs, event catalogs, tracing, and structured logging.

Choreography works well for "`OrderPlaced` → send email" because there are few dependencies; however, a multi-step Saga with charges, refunds, stock holds, and cross-service compensations can quickly become opaque if conditions are scattered across event handlers.

## 7. Comparing orchestration and choreography

| Criterion | Orchestration | Choreography |
| --- | --- | --- |
| Who decides the next step? | Orchestrator / Process Manager | Each subscriber reacting to events |
| Where is workflow state stored? | Typically explicit Saga state in the Orchestrator | Distributed; requires an aggregating owner or process tracking when needed |
| Primary communication style | Commands + replies/events | Domain events and event handlers |
| Process comprehensibility | Centralized in workflow definition | Requires piecing together subscriptions/contracts |
| Compensation | Coordinated via an explicit plan | Contexts react to events; must avoid loops/infinite waits |
| Coupling | Orchestrator knows participants and capabilities | Consumers know event semantics; coupling is often implicit |
| Onboarding new consumers | Side-effect listeners can be added independently | Easy to add consumers if published events are stable |
| Multi-branch workflows | Usually easier to govern | Can become hard to control as steps grow |
| Timeout tracking | More centralized | Requires explicit timer/monitor design |
| Team ownership | A team owns the workflow | Ownership of reactions is distributed; needs governance |
| Deployment | Adds an orchestration component | Fewer orchestration components, higher event coupling |
| Failure recovery | Durable Saga state supports resumption | Depends on inboxes, events, state machines, and distributed tracking |
| Testing | State machine + participant contract tests | Event sequence / integration / contract tests |
| Best suited for | Checkout, payments, bookings, flows with compensation | Event fan-out, short workflows, relatively independent side effects |

Neither choice is universally superior. When processes grow complex, **pure choreography** can devolve into an implicit hidden workflow; when every event is micromanaged by an Orchestrator, **over-orchestration** strips services of autonomy.

## 8. Commands and events: distinguishing their nature

A **command** expresses an intent asking another party to perform an action:

~~~json
{
  "commandId": "cmd-reserve-1001",
  "commandType": "ReserveStock",
  "orderId": "ORD-1001",
  "items": [{"sku": "BOOK-01", "quantity": 2}]
}
~~~

An **event** announces a fact that has already occurred:

~~~json
{
  "eventId": "evt-reserved-1001",
  "eventType": "StockReserved",
  "orderId": "ORD-1001",
  "reservationId": "RES-200",
  "occurredAt": "2026-11-11T10:00:01Z"
}
~~~

If the Orchestrator sends `ReserveStock`, Inventory can still reject; a command does not prove a reservation was created. If Inventory emits `StockReserved`, the event must reflect a committed result matching its contract semantics.

### Events named like commands are a warning sign

An "event" named `OrderPleaseChargeCreditCard` published to a topic for Payments to act on is actually a misnamed command. While it does not break code by itself, it muddles ownership and processing responsibility.

In choreography, subscribers typically react to **business facts** rather than the producer targeting a specific recipient. In orchestration, the Orchestrator issues **explicit directives** to participants.

### Replies and completion events

The Orchestrator needs to know whether a command finished. It can receive a synchronous response, a command reply over a queue, or a domain event carrying a correlation/operation ID.

~~~text
ReserveStock(commandId=cmd-1)
  -> StockReserved(causationId=cmd-1, reservationId=RES-200)

AuthorizePayment(commandId=cmd-2)
  -> PaymentAuthorized(causationId=cmd-2, paymentId=PAY-100)
~~~

Never treat an event from an older Saga run as the response for a new Saga run simply because `orderId` matches. Verify **operation identity**, version, current state, and an authoritative source.

## 9. No physical rollback: understanding compensation properly

A **compensating transaction** is a new business transaction that mitigates or addresses the impact of a prior step. It is **not** bit-reversal or a SQL rollback on another system.

| Succeeded Step | Possible Compensation | Limitations to Understand |
| --- | --- | --- |
| ReserveStock | ReleaseStock | Items may already be picked/shipped; not always releasable |
| AuthorizePayment | VoidAuthorization | Void window may have expired or funds already captured |
| CapturePayment | RefundPayment | Refunds can be slow, incur fees, and follow provider rules |
| CreateShipment | CancelShipment | If handed to carrier, cancellation may fail |
| SendEmail | Send correction notice | Cannot "recall" an email already read by the recipient |
| PublishEvent | Publish corrective event | Old consumers may already have executed side effects |
| CreateBooking | CancelBooking | May incur cancellation fees or be non-refundable |

In practice, compensation workflows often introduce **new states** like `REFUND_PENDING`, `REFUNDED`, `CANCEL_REQUESTED`. "Compensated" does not mean the world returns exactly to how it looked before the Saga began.

### Pivot transactions and points without simple compensation

Some Sagas have a **pivot step**: after it, normal compensation is no longer viable or becomes prohibitively costly—for example, when a parcel is handed to the carrier or funds have settled. Steps after the pivot require retry/forward-recovery policies rather than assuming an inverse operation always exists.

Reduce risk by placing easily reversible steps earlier and hard-to-reverse steps later, though business requirements ultimately govern order.

### Compensations can also fail

`ReleaseStock` can time out. `RefundPayment` can encounter transient provider errors. Therefore a Saga needs:

- Operation IDs for compensations.
- Bounded retries with backoff and jitter.
- Explicit compensation-pending states.
- Deadlines and escalation mechanisms.
- Dashboards/alerts for unresolved Sagas.
- Controlled manual intervention when automatic recovery fails.
- Reconciliation against authoritative sources before repeating actions.

## 10. A timeout is not a failure outcome

One of the most dangerous mistakes:

~~~text
Orchestrator -> Payments: AuthorizePayment
Payments executes with PSP and commits successfully
Response is lost on the network
Orchestrator receives timeout
Orchestrator concludes PaymentRejected
Orchestrator initiates invalid refund or sends another charge
~~~

**Timeout = outcome on the other side is uncertain.** The request might never have arrived, arrived and not yet processed, or succeeded with a lost response.

A safer handling sequence:

1. Every command carries a stable `operationId`/idempotency key.
2. The participant durably records the operation and its outcome.
3. After a timeout, the Orchestrator queries status by `operationId` or waits for a confirmed event.
4. If the outcome remains unclear, transition to `WAITING_FOR_RECONCILIATION` instead of guessing.
5. Proceed or compensate only with sufficient business evidence.
6. When retrying, use **the same operation identity** and ensure the participant handles it idempotently.

In choreography, the same principle applies to event handlers: missing a reply event does not prove an action never happened; timers, reconciliation, or authoritative queries are required.

## 11. Idempotency is the foundation of Saga

Message brokers and networks can redeliver commands/events. A Saga must assume the same message can be processed more than once.

### 11.1. Idempotent command handler

Inventory receives `ReserveStock` twice with `operationId=reserve-ORD-1001`. If both executions deduct stock, the system oversells or double-reserves.

A rule:

~~~text
Same (tenant, operationType, operationId) + same payload:
    return/replay same business result

Same key + different payload:
    reject conflict / investigate

New operationId:
    apply new command according to business invariants
~~~

Enforcement must rely on durable storage and unique constraints/atomic operations, never a single-process in-memory `ConcurrentHashMap`.

### 11.2. Idempotent event consumer

Event `PaymentAuthorized` with `eventId=evt-101` is redelivered. Ordering must not "confirm order" twice if doing so causes extra side effects; a projector must not add monetary totals twice.

An inbox table can be persisted:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Within the same local transaction, the consumer inserts the message ID and updates state. If the duplicate key already exists, skip duplicate side effects or return the prior outcome per contract.

### 11.3. Difference between message ID and operation ID

- **messageId/eventId:** identifies a specific message/delivery entry to deduplicate deliveries.
- **operationId/idempotencyKey:** identifies the same business action across multiple message attempts.
- **sagaId:** identifies the workflow.
- **correlationId:** links observability and related interactions.
- **aggregateVersion:** tracks progression of changes on a source entity.

One Saga can have many `operationId`s; one operation can have many delivery messages. Confusing these IDs can cause compensating the wrong reservation or merging two independent payment attempts.

## 12. Transactional Outbox: DB commit and event publication

Both orchestration and choreography need a reliable way to publish messages after local changes. Doing this:

~~~text
BEGIN transaction;
UPDATE orders;
COMMIT;

publish OrderPlaced;
~~~

allows the process to crash after `COMMIT` and before `publish`, leaving participants unaware the Order was created.

With **Transactional Outbox**:

~~~sql
BEGIN;

UPDATE orders
SET status = 'PENDING'
WHERE order_id = 'ORD-1001';

INSERT INTO outbox_events
    (event_id, aggregate_id, event_type, payload, created_at)
VALUES
    ('evt-1001', 'ORD-1001', 'OrderPlaced',
     '{"orderId":"ORD-1001"}', CURRENT_TIMESTAMP);

COMMIT;
~~~

An outbox publisher/CDC reads the record and publishes it to the broker. If the publisher crashes after publishing and before marking it done, the event may be sent again. Hence inbox/idempotency remains necessary.

### Outbox does not turn the whole system into one transaction

Outbox solves **persisting state and recording the publish intent inside the same local transaction**. It does not wrap Inventory DB, Payment DB, and provider APIs into a shared ACID transaction.

### Outbox and commands in orchestration

An Orchestrator can likewise write **new Saga state + outbound command** in the same Orchestrator DB transaction:

~~~text
BEGIN
  UPDATE checkout_saga SET step = WAITING_FOR_STOCK
  INSERT outbox command ReserveStock(operationId=reserve-1001)
COMMIT
~~~

On restart, the publisher re-emits the command from the outbox; participants must handle duplicates safely. Recipients can send replies/events back via the broker for the Orchestrator to advance state.

## 13. Inbound processing and duplicate handling

A participant receives `ReserveStock(commandId=cmd-1)`. A solid pipeline:

~~~text
receive message
  -> authenticate/validate caller and schema
  -> check dedupe / operation state
  -> apply domain transaction
  -> save result/outbox event atomically when possible
  -> commit
  -> acknowledge broker after durable update
~~~

If the broker acknowledges before the transaction commits, a crash can lose the command. If the DB commits and then crashes before ack, the message may be redelivered; deduplication protects the outcome.

### Consumer offsets and "exactly once"

Some brokers/stream frameworks offer exactly-once semantics within a defined processing boundary; however, that **does not automatically include** external databases or payment providers. Whenever external side effects exist, idempotency and reconciliation remain mandatory.

In Kafka consumer groups, offsets/partitions, rebalances, and retries must be managed so an old Saga is never reprocessed as new. In RabbitMQ, ack/nack/requeue and dead-letter policies likewise affect delivery. Technology names are no substitute for contract design.

## 14. Orchestrator state machine

A Saga Orchestrator should never hold state variables solely in RAM. It needs **durable workflow state** to survive restarts, retries, rolling deployments, and delayed replies.

Illustrative schema:

~~~sql
CREATE TABLE checkout_sagas (
    saga_id VARCHAR(128) PRIMARY KEY,
    order_id VARCHAR(128) NOT NULL,
    status VARCHAR(48) NOT NULL,
    current_step VARCHAR(48) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    reservation_id VARCHAR(128),
    payment_id VARCHAR(128),
    last_operation_id VARCHAR(128),
    deadline_at TIMESTAMPTZ,
    next_retry_at TIMESTAMPTZ,
    last_error_code VARCHAR(100),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

A companion table can store step history, attempts, incoming message IDs, and compensation outcomes.

### State transition examples

| Current Saga State | Signal | Guard Condition | Next Saga State |
| --- | --- | --- | --- |
| WAITING_FOR_STOCK | StockReserved | `operationId` matches, valid reservation | WAITING_FOR_PAYMENT |
| WAITING_FOR_STOCK | StockRejected | Authoritative rejection | CANCELING_ORDER |
| WAITING_FOR_PAYMENT | PaymentAuthorized | `paymentId` and `operationId` match | CONFIRMING_ORDER |
| WAITING_FOR_PAYMENT | PaymentRejected | Definitive rejection outcome | RELEASING_STOCK |
| WAITING_FOR_PAYMENT | DeadlineExceeded | Outcome uncertain | RECONCILING_PAYMENT |
| RELEASING_STOCK | StockReleased | Reservation matches | CANCELING_ORDER |
| CONFIRMING_ORDER | OrderConfirmed | `orderId` and version valid | REQUESTING_FULFILLMENT |
| REQUESTING_FULFILLMENT | FulfillmentAccepted | Fulfillment accepted | COMPLETED |

**An event must not be applied in every state.** If a `PaymentAuthorized` from an old attempt arrives after the Saga is `Cancelled`, the handler must check operation identity, version, and reconciliation policy rather than blindly confirming the order.

### Optimistic locking for Saga state

When two replies arrive nearly simultaneously, prevent lost updates:

~~~sql
UPDATE checkout_sagas
SET status = 'WAITING_FOR_PAYMENT',
    current_step = 'AUTHORIZE_PAYMENT',
    version = version + 1
WHERE saga_id = 'saga-checkout-1001'
  AND status = 'WAITING_FOR_STOCK'
  AND version = 3;
~~~

If `UPDATE` affects 0 rows, the handler must reload state, classify duplicate/stale/conflict, and handle accordingly. Database locks or other concurrency controls can also be used; what matters is protecting state transitions atomically.

## 15. Java/Spring: illustrative Orchestrator architecture

Code organization:

~~~text
CheckoutSagaMessageListener
  -> Validate event/message envelope
  -> CheckoutSagaApplicationService
  -> SagaStateRepository + Inbox
  -> Domain decision (next command / compensation)
  -> OutboxRepository
  -> Transaction COMMIT
  -> Outbox publisher sends command

Inventory command listener
  -> Inventory domain + repository
  -> local transaction + outbox event
~~~

Pseudo-Java focused on concepts:

~~~java
public enum CheckoutState {
    WAITING_FOR_STOCK,
    WAITING_FOR_PAYMENT,
    RECONCILING_PAYMENT,
    RELEASING_STOCK,
    CANCELING_ORDER,
    COMPLETED,
    COMPENSATED,
    MANUAL_REVIEW
}

public record StockReserved(
    String eventId,
    String sagaId,
    String orderId,
    String operationId,
    String reservationId
) {}

@Service
public final class CheckoutSagaHandler {
    private final SagaRepository sagas;
    private final InboxRepository inbox;
    private final OutboxRepository outbox;

    public CheckoutSagaHandler(
        SagaRepository sagas,
        InboxRepository inbox,
        OutboxRepository outbox
    ) {
        this.sagas = sagas;
        this.inbox = inbox;
        this.outbox = outbox;
    }

    @Transactional
    public void onStockReserved(StockReserved event) {
        if (!inbox.tryRegister("checkout-saga", event.eventId())) {
            return;
        }

        CheckoutSaga saga = sagas.lockById(event.sagaId());

        if (saga.state() != CheckoutState.WAITING_FOR_STOCK) {
            saga.recordUnexpectedEvent(event.eventId());
            return;
        }

        saga.assertExpectedOperation(event.operationId());
        saga.recordReservation(event.reservationId());
        saga.moveTo(CheckoutState.WAITING_FOR_PAYMENT);

        outbox.saveCommand(
            "AuthorizePayment",
            saga.sagaId(),
            saga.paymentOperationId(),
            saga.paymentCommandPayload()
        );
        sagas.save(saga);
    }
}
~~~

Repository classes, `CheckoutSaga`, and domain methods must be implemented in the project. This is an **illustrative architectural skeleton**, not complete standalone runnable code.

Key points:

- Inbox registration and Saga state updates reside in the same local transaction.
- Locks/versions protect against multiple workers processing the same Saga.
- Reply `operationId` must match the awaited step.
- Outbound commands are written to the Outbox inside the same transaction.
- Broker ack/offset commit occurs after durable commit per consumer configuration.
- When unexpected/stale events appear, there must be a policy to persist/reconcile or safely ignore; never silently swallow a critical `PaymentAuthorized` without verifying actual funds.

### Business steps do not execute inside a single Orchestrator transaction

The handler does not open transactions directly to Inventory DB or Payment DB. It creates an **intent** for participants to execute local transactions. Even if the Orchestrator makes synchronous HTTP calls, it must persist state before/after calls appropriately and support recovery on lost responses; never hold a DB transaction open across long network waits.

## 16. Java/Spring: choreography via event handlers

In choreography, Order Service publishes `OrderPlaced`; Inventory consumes it:

~~~java
public record OrderPlacedEvent(
    String eventId,
    String orderId,
    String correlationId,
    List<OrderLine> items
) {}

@Service
public final class InventoryEventHandler {
    private final InventoryApplicationService inventory;
    private final InboxRepository inbox;
    private final OutboxRepository outbox;

    public InventoryEventHandler(
        InventoryApplicationService inventory,
        InboxRepository inbox,
        OutboxRepository outbox
    ) {
        this.inventory = inventory;
        this.inbox = inbox;
        this.outbox = outbox;
    }

    @Transactional
    public void onOrderPlaced(OrderPlacedEvent event) {
        if (!inbox.tryRegister("inventory-order-events", event.eventId())) {
            return;
        }

        ReserveOutcome result = inventory.reserveForOrder(
            event.orderId(), event.items()
        );

        if (result.reserved()) {
            outbox.saveEvent("StockReserved", event.orderId(),
                result.reservationId(), event.correlationId());
        } else {
            outbox.saveEvent("StockRejected", event.orderId(),
                result.reasonCode(), event.correlationId());
        }
    }
}
~~~

Here, Inventory **decides on its own** whether stock can be reserved. It does not update Order DB. Payments listens to `StockReserved` and produces a payment outcome per policy; Ordering listens to relevant outcomes to update the Order.

Types and repositories are illustrative, not a built-in library. Real designs require proper transactional boundaries, command identities, version checks, late-event handling, and multi-retry business rules.

### Danger of hidden coupling

If Payments simply listens to `StockReserved` emitted by Inventory without understanding why that event was emitted, changing the checkout process can break Payments even without changing any direct API. You need an event catalog, semantic contracts, consumer maps, versioning, and governance.

## 17. Choreography still needs state, timers, and an accountable owner

A misconception: choreography means **having no state machine**. In reality, every service has its own state machine:

- Ordering: Order `PENDING`, `CONFIRMED`, `CANCEL_PENDING`, `CANCELLED`.
- Inventory: Reservation `RESERVED`, `EXPIRED`, `RELEASED`.
- Payments: Payment `CREATED`, `AUTHORIZED`, `VOIDED`, `CAPTURED`, `REFUNDED`.
- Fulfillment: Shipment `REQUESTED`, `ACCEPTED`, `SHIPPED`, `CANCELLED`.

When states depend on each other, there must be an **owner of the overall business outcome**—for example, Ordering owns the order lifecycle. A progress-tracking service can listen to events to display saga status or detect stalled workflows without necessarily directing every step; once it starts issuing coordinating commands, the design has shifted toward a hybrid/orchestration model.

### Who detects a missing step?

Suppose `StockReserved` was emitted, yet Payments never emits `PaymentAuthorized` or `PaymentRejected`. Choreography needs:

- A timer/timeout with an explicit owner.
- A mechanism to query or verify Payments.
- Rules on whether stock may be released yet.
- Operation ID/correlation to avoid mis-compensating.
- Alerts/manual intervention if outcomes cannot be determined.
- Rules for handling events arriving after the deadline.

You cannot simply say "the broker will handle it." The broker delivers messages; **business timeout decisions** belong to the application system.

## 18. A Saga can combine both styles

The orchestration/choreography dichotomy is not absolute.

For example:

- **Checkout Saga Orchestrator** drives `ReserveStock` → `AuthorizePayment` → `ConfirmOrder` and financial/inventory compensations.
- **Ordering** publishes `OrderConfirmed`.
- **Notifications** and **Analytics** react independently via choreography.
- **Fulfillment** may run its own long-lived workflow handling packing, dispatch, and delivery using either its own Orchestrator or event choreography depending on complexity.

~~~mermaid
flowchart TB
    CO[Checkout Orchestrator] -->|commands| I[Inventory]
    CO -->|commands| P[Payments]
    CO -->|commands| O[Ordering]
    O -->|OrderConfirmed event| B[(Broker)]
    B --> N[Notifications]
    B --> A[Analytics]
    B --> F[Fulfillment workflow]
~~~

This is often the practical organization: **centralized orchestration for steps carrying critical compensation obligations**, and event fan-out for independent side effects.

There is no need to build an Orchestrator for every event. Sending a new-product announcement typically only needs a listener with proper retries and observability.

## 19. Choosing Saga boundaries by business capability

Not every step of a request belongs in the same Saga. Start from business invariants and obligations that must be guaranteed.

### During checkout

- Reservations must be released if the order is rejected.
- Payment authorization must match the right order/amount.
- Once an Order is `Confirmed`, remaining obligations are tracked.
- Fulfillment can be a separate workflow after checkout succeeds.
- Notifications do not determine the financial validity of the order.

### Avoid overly broad Sagas

A Mega Saga encompassing ordering, packing, shipping, delivery confirmation, product reviews, and marketing emails spanning weeks becomes extremely hard to compensate and define completion for.

Split along business boundaries with clear outcomes. For instance, Checkout Saga ends at "order confirmed and eligible for fulfillment"; Fulfillment Saga then manages shipments and delivery. Two workflows connect via events rather than forming one giant distributed transaction.

### Avoid overly narrow Sagas

If all steps only update tables in one database within the same context, a local ACID transaction is usually simpler and more consistent. Do not adopt a Saga just because the system runs Kafka.

## 20. Step classification: compensatable, pivot, retryable

A helpful design exercise is classifying Saga transactions:

**Compensatable:** has a business action to reduce/reverse its effect when needed. E.g., `ReserveStock` has `ReleaseStock`.

**Pivot:** the key commitment step after which reversal is no longer simple or carries major external consequences. E.g., `CapturePayment` or handing goods to the carrier depending on the model.

**Retryable:** steps after the pivot that must drive forward to a valid result via controlled retry/recovery rather than defaulting to rollback.

Classification is not a rigid rule based on method names. An authorized payment may be voidable within a time window; a reservation may not be releasable after picking/shipping. Confirm with domain experts and provider contracts.

### Example classification

~~~text
ReserveStock        -> compensatable
AuthorizePayment    -> may be voidable
ConfirmOrder        -> local state transition
CapturePayment      -> potentially pivot / requires refund, not simple rollback
RequestFulfillment  -> retryable or compensatable by current fulfillment stage
SendNotification    -> independent side effect
~~~

Each step's classification can shift based on state and timing. Saga state must reflect real conditions, not a static list.

## 21. A Saga with multiple participants or multiple instances

If an Order has 3 line items across 2 warehouses, Inventory may create multiple reservations. If payment is split into 2 installments, Payments has multiple attempts. If Fulfillment splits into 2 shipments, the process grows further.

**Never store a single `reservationId` and a single `paymentId` if the business supports multiple records.**

Example state:

~~~json
{
  "sagaId": "checkout-ORD-1001",
  "orderId": "ORD-1001",
  "status": "WAITING_FOR_PAYMENT",
  "reservations": [
    {"reservationId": "RES-A", "warehouse": "WH-1", "status": "RESERVED"},
    {"reservationId": "RES-B", "warehouse": "WH-2", "status": "RESERVED"}
  ],
  "paymentAttempts": [
    {"paymentId": "PAY-1", "status": "AUTHORIZATION_PENDING"}
  ]
}
~~~

When compensating, release **the exact set of reservations that actually committed**. If one reservation release fails, do not mark all reservations released. You may need compensation fan-out and state aggregation.

An Orchestrator can manage such collections more easily; choreography can still work if contracts and progress ownership are tightly designed.

## 22. Duplicate, late, and out-of-order events

### 22.1. Duplicate delivery

~~~text
StockReserved(evt-1) arrives twice
PaymentAuthorized(evt-2) arrives twice
~~~

Handlers must deduplicate `eventId` or guard state transitions idempotently. A duplicate email notification is annoying; a duplicate payment command without idempotency causes financial loss.

### 22.2. Late arrival

The Saga is already `CANCELLED` and then `PaymentAuthorized` arrives from an older attempt. Never treat it as merely an "invalid event" to discard unconditionally. Reconcile: is there an actual authorization/charge that needs voiding or refunding?

### 22.3. Out-of-order arrival

~~~text
OrderCancelled(version=5)
OrderConfirmed(version=4)
~~~

Consumers must not revert the order back to `CONFIRMED` if an older event arrives later. Per-aggregate version/sequence numbers and state machines control stale updates.

### 22.4. Events from multiple contexts

Payment `version=3` cannot be compared directly to Order `version=3` to decide which is "newer." Each context has its own ordering; rely on correlation/causation/operation IDs and domain rules.

### 22.5. Choosing a partition key

In Kafka, placing events for the same aggregate into one partition preserves log order within that scope, yet does not guarantee **total ordering across topics/contexts**. Consumer concurrency, retries, rebalances, and key strategies still require careful control.

## 23. Schemas, versioning, and cross-service contracts

A Saga can run for minutes, hours, or longer while producers/consumers undergo rolling deployments. A v1 Saga may receive a message emitted by a v2 service.

Contracts should specify:

- Message type: command or event.
- Schema format: JSON Schema, Protobuf, Avro, or others.
- Contract owner and consumers.
- Versioning/compatibility policy.
- Exact semantics of outcomes.
- `operationId`, `sagaId`, `eventId`, `aggregateId`, `correlationId`.
- Error codes for business rejections vs. retryable failures.
- Default/unknown values, new enums, data privacy.
- Emission conditions and duplicate/ordering policies.
- How messages from older Saga versions are handled post-deploy.

**Schema compatibility does not imply semantic compatibility.** Changing `PaymentAuthorized` to mean "captured" while keeping the exact same fields can severely break compensation logic.

### Workflow versioning

An Orchestrator may need to pin the workflow definition version at Saga creation so an in-flight Saga does not have its logic altered mid-execution when a new version deploys. Workflow engines may provide dedicated versioning mechanisms; follow the specific engine's contract.

Choreography must also support event versions and ensure old/new subscribers operate safely during transitions.

## 24. Observing a Saga end-to-end

Checking HTTP `200` or broker acks alone is insufficient to confirm checkout completion. Business-level observability is required.

| Signal | Meaning |
| --- | --- |
| Saga started / completed / compensated | Workflow completion rates |
| Saga age by state | How many Sagas have waited too long |
| Step latency | How long `ReserveStock`, `AuthorizePayment`, `ConfirmOrder` take |
| Compensation started/succeeded/failed | Business recovery capability |
| Unknown payment result | Number of transactions needing reconciliation |
| Retry count/backoff | Transient failures and retry-storm risk |
| Inbox duplicates | Redelivery rate and deduplication activity |
| Outbox pending age | Messages committed but not yet emitted |
| Consumer lag/DLQ | Stuck in broker/consumer |
| Cross-service trace | Pinpoints slow or failing hops |
| Financial/stock reconciliation | Validates actual data and obligations |

### Structured log example

~~~text
sagaId=checkout-1001 orderId=ORD-1001
step=RESERVE_STOCK state=WAITING retry=0
operationId=reserve-ORD-1001
traceId=t-1001

sagaId=checkout-1001 orderId=ORD-1001
eventType=StockReserved reservationId=RES-200
step=AUTHORIZE_PAYMENT state=WAITING retry=0

sagaId=checkout-1001 orderId=ORD-1001
eventType=PaymentRejected
step=RELEASE_STOCK state=COMPENSATING
~~~

Do not log access tokens, payment credentials, card numbers, or sensitive data. `orderId`/`sagaId` can appear in access-controlled logs, but avoid making them high-cardinality metric labels.

### Correlation and distributed tracing

Use `traceId`/`spanId` to observe technical requests; use `sagaId`/`correlationId` to connect long-lived workflows across multiple traces. A three-day Saga does not need to fit inside a single trace.

## 25. Testing Sagas: happy path alone is not enough

A test suite should include:

### 25.1. State machine unit tests

For the Orchestrator:

- `StockReserved` in `WAITING_FOR_STOCK` → transitions to `WAITING_FOR_PAYMENT`.
- `PaymentRejected` in `WAITING_FOR_PAYMENT` → emits `ReleaseStock`.
- `StockReleased` in `RELEASING_STOCK` → proceeds to `CancelOrder`.
- Reply with mismatched `operationId` → not misapplied.
- Duplicate event → does not emit commands twice unintentionally.
- Stale event → does not move state backward.
- Timeout → `RECONCILING` instead of concluding success/failure.

### 25.2. Participant contract tests

- Inventory emits `StockReserved` only after committing the reservation.
- Payments does not equate HTTP timeout with `PaymentRejected`.
- Compensation commands carry stable idempotency keys.
- Old schema/event versions remain readable during rolling deployments.
- Business rejections are distinct from transport errors.

### 25.3. Integration tests

- Event broker delivers duplicate commands/events.
- Consumer crashes before and after DB commit.
- Outbox publisher crashes after sending and before checkpointing.
- Orchestrator crashes while waiting for payment.
- Participant database unavailable.
- Out-of-order messages.
- Unstable network causing severely delayed replies.
- Saga running with producer/consumer on different versions.

### 25.4. End-to-end failure injection

- `ReserveStock` succeeds, `AuthorizePayment` is declined.
- `AuthorizePayment` succeeds, response is lost.
- `ReleaseStock` times out after Inventory already released.
- `PaymentCaptured`, but Fulfillment rejects the shipment.
- Refund requested, but provider temporarily unresponsive.
- Two checkout requests with the same order and idempotency key.
- A Saga stranded after restart/redeploy.
- Notifications fail, yet Order is not wrongly cancelled.

Run these tests in test environments with synthetic data and provider sandboxes; never inject faults on live transactions without authorization.

## 26. Common anti-patterns

### Anti-pattern 1 — Calling multiple RPCs and assuming one global transaction

~~~text
Order.create()
Inventory.reserve()
Payments.charge()
Fulfillment.ship()
return success
~~~

If Payments times out, you cannot simply catch an exception and roll back the Order DB. You need intermediate states, operation identities, compensation, and reconciliation.

### Anti-pattern 2 — Compensation as direct SQL reversal

Ordering directly executes `UPDATE inventory.stock` to return items. This breaks domain ownership, bypasses invariants, and destroys audits. The Inventory owner must execute `ReleaseReservation` per contract.

### Anti-pattern 3 — Orchestrator holding state only in RAM

When the process restarts, the Saga loses its current step and no longer knows whether `ChargePayment` was sent. Durable state, inbox/outbox, and timeout recovery are required.

### Anti-pattern 4 — Event choreography with no progress owner

`PaymentRejected` is emitted, unclear whether Inventory or Ordering should release stock, and no one detects stranded reservations. Clear responsibility and a state/timer owner are needed.

### Anti-pattern 5 — Publishing events before DB commit

Consumers receive `OrderPlaced` while the Order transaction rolls back. Use outbox or a reliable commit/publish mechanism.

### Anti-pattern 6 — Acknowledging messages before commit

Consumer acks a command and crashes before writing the reservation. The message is never redelivered, leaving the workflow stuck. Ack after durable commit, with idempotency.

### Anti-pattern 7 — Retrying commands with a new identity

After a timeout, the client generates a new `paymentOperationId` and resends `ChargePayment`, risking double billing. Keep identity stable and query the outcome.

### Anti-pattern 8 — One event mutating every context via private schemas

Producer emits raw DB entities full of internal fields; consumers couple to column names and unpublished logic. Use published contracts with clear semantics and data minimization.

### Anti-pattern 9 — Deleting failed messages to clear lag

A poison message fails, and an operator skips the offset without DLQ/reconciliation. Sagas can stall permanently in waiting states. Quarantine, investigate, and replay safely.

### Anti-pattern 10 — Treating refund as instant rollback

Refunds can take days, incur fees, be rejected, or be reversed. Sagas must track `REFUND_PENDING`/`FAILED`, reconciliation, and support obligations.

### Anti-pattern 11 — Choreography with excessive event loops

A emits an event triggering B, B triggers C, C loops back to trigger A. Use state machines, causation IDs, idempotency, careful event design, or switch to explicit orchestration.

### Anti-pattern 12 — Orchestrator as a God Service

The Orchestrator holds all inventory, pricing, refund, and shipping rules. It becomes a distributed monolith. Keep business rules inside Bounded Contexts; the Orchestrator only coordinates progress.

## 27. When to prefer orchestration?

Orchestration is usually worth considering when:

- Workflows involve multiple dependent steps and conditional branches.
- Compensations are complex, carrying financial or critical data risks.
- Step-level SLAs, timeouts/long-running timers, or human approvals are required.
- Clear visibility into every Saga's overall progress and manual escalation tracking are needed.
- Workflow changes should be visible in a single place.
- Multiple participants must share a unified sequencing policy.
- The project already operates a well-maintained workflow/process engine.

For example, travel booking involving Flight, Hotel, Payment, Refund, and policy-specific compensations. An Orchestrator with durable state generally clarifies flow design far better than scattering logic across event listeners.

However, an Orchestrator is an operational component requiring HA, persistence, versioning, metrics, authorization, and ownership. If you only have "`OrderPlaced` → send email," the benefits may not justify the cost.

## 28. When does choreography fit?

Choreography usually makes sense when:

- Multiple consumers react independently to a single domain event.
- Processes are short, with few branches and few coupled compensation obligations.
- Contexts want to add subscribers without the producer needing to know.
- Every event has clear semantics, ownership, and good versioning.
- Event broker infrastructure, schema registry/contract tests, tracing, and DLQs are reliably operated.
- Adequate business state/timer tracking exists for the workflow's scale.

For example, `OrderConfirmed` emits one event, and Notifications, Analytics, and Loyalty independently update their parts. If Notifications fails, it retries/alerts separately without cancelling the Order; this fits choreography well.

However, if awarding loyalty points becomes a mandatory condition for confirming payment or requires multi-step compensation, re-evaluate workflow boundaries and coordination style.

## 29. An architectural decision can evolve over time

A project starts with two services:

~~~text
OrderPlaced -> Inventory reserves stock
StockReserved -> Payments authorizes payment
PaymentAuthorized -> Ordering confirms order
~~~

Choreography may suffice. A year later, the system adds:

- Pre-orders / multi-warehouse stock reservations.
- Split payment methods, partial captures, vouchers.
- Partial order cancellations, multiple shipments.
- Payment reconciliation when webhooks arrive late.
- A 10-minute checkout SLA requiring escalation if delayed.
- Manual handling when providers fail to respond.
- Overlapping retry, timeout, and compensation rules.

At that point, moving the **critical core flow** into a Checkout Orchestrator reduces workflow fragmentation, while notification/analytics events stay choreographed.

Conversely, if an Orchestrator grows bloated because every secondary feature only emits one event, extract independent side effects into subscribers. Architecture should evolve with real complexity rather than applying a permanent label across the entire system.

## 30. Team ownership and contracts

Example ownership table:

| Capability | Example Owning Team | Decision Authority |
| --- | --- | --- |
| Order aggregate | Commerce Team | Order lifecycle and confirmation/cancellation criteria |
| Checkout Saga policy | Commerce Team / Workflow Team | Step progression, deadlines, compensation decisions |
| Stock reservation | Inventory Team | Reserving/releasing items, stock availability |
| Payment operations | Payments Team | Authorization/capture/refund/reconciliation |
| Fulfillment | Logistics Team | Creating shipments, handling delivery/cancellations |
| Event platform | Platform Team | Broker, delivery, schema tooling, platform monitoring |
| Notifications | Engagement Team | Sending messages, templates, retries |

In orchestration, the Saga-owning team clarifies participant interfaces and never writes other teams' business rules.

In choreography, each team owns the events it publishes and its listeners. At least one point of accountability must ensure **the overall workflow reaches a valid state**, especially when money and goods are involved.

### Contract for a step

~~~yaml
capability: ReserveStock
owner: Team Inventory
caller: Checkout Saga Orchestrator
command:
  name: ReserveStock
  operationId: reserve-ORD-1001
  orderId: ORD-1001
  items: [BOOK-01 x 2]
outcomes:
  - StockReserved
  - StockRejected
idempotencyScope: tenant-plus-operationId
timeoutHandling: unknown-until-verified
compensation:
  command: ReleaseStock
  requires: reservationId
observability:
  correlationId: checkout-1001
  sagaId: saga-1001
~~~

This is an illustrative document, not a standard schema or runnable configuration.

## 31. Security and data in Sagas

Every message can pass through brokers, logs, DLQs, and diverse services. Treat messages as **data access contracts**:

- Caller/workload identities must be verified via service-to-service policy.
- High-privilege commands like `RefundPayment` require strict authorization.
- Never trust self-asserted `userId`/`orderId` fields as proof of authorization.
- Never put raw payment credentials, passwords, tokens, or unnecessary personal data into events.
- Broker topic/queue ACLs restrict producers and consumers.
- Data in transit and at rest are properly protected.
- DLQs/logs also require redaction, retention, and access controls.
- Manual compensations require approval/auditing to prevent fraud.
- Correlation IDs do not substitute for security principals.
- A compromised worker process must not possess unrestricted access to every participant.

Long-running Sagas must also consider **permissions changing over time**: a user might log out or have permissions revoked while a workflow still needs to complete previously valid obligations. Which decisions require re-checking permissions and which rest on already-accepted commitments must have clear business policy, never relying on the lifespan of a browser session.

## 32. DLQ, retries, and manual incident handling

When a command/event cannot be processed:

1. Distinguish **transient** errors (DB unavailable, broker reset) from **permanent** errors (schema-invalid payload, missing required field).
2. Use bounded retries with backoff for transient errors, respecting deadlines.
3. Never hot-loop retry a malformed message infinitely.
4. Route messages needing investigation to a DLQ/quarantine with source metadata, correlation, and error reason.
5. Alert when Saga age exceeds thresholds or compensations stall.
6. Preserve replayability; never delete messages just to zero out a lag dashboard.
7. Maintain manual action guidelines with approvals and audits when needed.
8. After fixing, replay through idempotent handlers and verify against authoritative sources.

### A compound failure scenario

~~~text
PaymentAuthorized event arrives late
  -> Saga already in COMPENSATING
  -> Orchestrator emits VoidAuthorization
  -> PSP times out
  -> Worker restarts
  -> VoidAuthorization reply arrives twice
~~~

A sound design requires operation IDs for both authorization and void, durable state, retry semantics, inbox deduplication, and reconciliation. A system relying solely on "called void API successfully" without persisting the outcome may lose track of the final state.

## 33. Saga and data consistency

Intermediate states are normal, but **inconsistent states must not be allowed to persist indefinitely**.

For example:

~~~text
Ordering:    Order=PAYMENT_PENDING
Inventory:   Reservation=RESERVED
Payments:    Payment=AUTHORIZED
Fulfillment: NOT_REQUESTED
~~~

Shortly after an event, Ordering may not have updated yet; that is eventual consistency. The system should have:

- Waiting states with deadlines.
- Reconciliation jobs finding stalled Sagas/events.
- Rules to release reservations when workflows are abandoned.
- Authoritative source queries when verifying funds.
- Read models/projections indicating whether data is caught up.
- UX that does not push customers to pay again just because the screen has not received an event yet.

**Strong invariants still reside within each context's local transactions.** Saga coordinates across them via messages and compensations, rather than replacing atomic updates inside Inventory or Payment.

## 34. Practice exercises: designing two Sagas for an order

### Exercise 1 — Diagram orchestration

Given Ordering, Inventory, Payments, and Fulfillment services. Diagram a Checkout Orchestrator sending `ReserveStock` and `AuthorizePayment` then `ConfirmOrder`. Add the `PaymentRejected` branch: `ReleaseStock` → `CancelOrder`. Specify Saga ID, operation ID, and `WAITING` state at each step.

### Exercise 2 — Diagram choreography

For the same problem, design the chain `OrderPlaced` → `StockReserved` → `PaymentAuthorized` → `OrderConfirmed`. Add `StockRejected` and `PaymentRejected`. State clearly which team listens to which event, who publishes which event, and who is accountable for detecting missing responses.

### Exercise 3 — Lost response after commit

Payments successfully authorized, but the Orchestrator only received `DEADLINE_EXCEEDED`. May `AuthorizePayment` be issued again with a new ID? Describe how to look up the payment attempt, reconcile, and retry using a stable identity.

### Exercise 4 — Unexecutable compensation

Shipping has handed the parcel to the carrier; the Saga requests `CancelShipment` but the carrier refuses. Design the exception state, operational procedure, and refund/exchange obligations if applicable. Explain why SQL `ROLLBACK` cannot solve this.

### Exercise 5 — Event replay

The broker delivers `PaymentAuthorized` twice. Design an inbox and transition guard to avoid confirming the order twice or creating duplicate shipments. Distinguish `eventId` from `operationId`.

### Exercise 6 — Event arriving after Saga completion

A `StockReserved` from an older attempt arrives after the order is already `Cancelled`. What must the system do to ensure no unintended reservation stays held? Describe how to inspect `operationId`/`reservationId` and reconcile.

### Exercise 7 — Multiple warehouses

An Order requests items from WH-1 and WH-2. WH-1 reserves stock; WH-2 rejects. Design compensation to release only the committed reservation without releasing another order's reservation by mistake.

### Exercise 8 — Outbox publisher crash

Order DB committed `OrderPlaced` in the Outbox; the publisher sent it to Kafka and crashed before checkpointing. Describe why the event can arrive twice and how the consumer ensures at most one reservation.

### Exercise 9 — Saga State DB disconnect

The Orchestrator emitted `ReserveStock` and failed to save the next step. Design transactions/outbox and safe recovery steps. Why is holding Saga state in a Java static `Map` insufficient?

### Exercise 10 — Gradual transition from choreography to orchestration

A system has three event handlers and keeps adding refund/compensation branches. Propose a roadmap to extract a workflow controller, keep public domain events intact, and gradually migrate sequencing authority without creating two orchestrators controlling the same Saga simultaneously.

## 35. Self-check questions

1. How does a Saga differ from a local database transaction and from 2PC?
2. Does orchestration mean the Orchestrator owns every participant's database?
3. Does choreography strictly forbid any state or timers?
4. Under what condition does a command differ from an event?
5. Should `StockReserved` be emitted before Inventory commits the reservation?
6. Why cannot a timeout automatically equate to `PaymentRejected`?
7. Which idempotency key must remain stable when retrying `AuthorizePayment`?
8. How do Message ID, operation ID, and Saga ID differ?
9. Why does Outbox not replace Inbox or idempotent consumers?
10. When should you compensate with `RefundPayment` instead of `VoidAuthorization`?
11. Can compensations fail? Who handles them when they do?
12. How does choreography risk hidden coupling?
13. Why shouldn't a Notifications failure automatically cancel a paid Order?
14. Can a multi-day Saga hold its state solely in memory?
15. Should a reply with the right `orderId` but wrong `operationId` be applied to the current Saga?
16. Why must event versions be checked during rolling deployments?
17. Do events from Payments and Inventory share a default global total order?
18. What information and permissions should manual review provide?
19. Which observability signals help detect stalled Sagas?
20. Must a process updating only two tables in the same database always use a Saga?

## 36. Pre-implementation Saga checklist

| Item | Decision Question |
| --- | --- |
| Business outcome | When is the workflow considered succeeded, failed, or pending? |
| Saga boundary | Which steps truly belong to the same business obligation? |
| Coordination model | Orchestration, choreography, or hybrid? |
| Owner | Which team owns sequencing, timeouts, and escalation? |
| Participant ownership | Which service owns each local transaction? |
| Commands/events | Contracts, semantics, producers, and consumers? |
| State persistence | Where is Saga progress persisted durably? |
| Local invariants | Which constraints/versions/transactions protect each context? |
| Compensation | Which steps can compensate, how, and is it complete? |
| Pivot | When is simple cancellation no longer possible? |
| Idempotency | Operation IDs, message IDs, key scope, and retention? |
| Reliability | Outbox, inbox, ack/offset, retry, backoff, DLQ? |
| Timeout | Which authoritative source reconciles undetermined states? |
| Ordering | Per-aggregate sequence/version and late-event handling? |
| Security | Workload authn/authz, PII, secrets, manual approvals? |
| Versioning | Can old/new events and workflow definitions run safely side by side? |
| Observability | Saga age, step latency, compensation failures, tracing? |
| Recovery | Restart/replay/reconciliation and provider timeout scenarios? |
| Testing | Happy path, failures at every step, duplicates, out-of-order, crashes? |
| Operations | Dashboards, alerts, runbooks, and manual-handling owners? |

## 37. Conclusion

**Saga** is a pattern for coordinating local transactions into a business workflow with valid outcomes, using **compensating actions** when a later step fails. Sagas **do not** provide global atomicity and do not eliminate the need to handle intermediate states.

In **orchestration**, an Orchestrator / Process Manager tracks progress, sends commands, and manages compensations/timers; in exchange, you must operate a durable coordination component and avoid turning it into a God Service.

In **choreography**, services publish events and react independently; producers know less directly about consumers, yet workflows easily scatter, hidden coupling arises, and clear ownership, observability, timeouts, and compensation policies are required.

Whichever style you choose, the shared foundation remains **local transactions, Bounded Context sources of truth, idempotency, outbox/inbox, duplicate/out-of-order handling, timeout reconciliation, failable compensations, and durably persisted state**. A strong Saga design does more than map the happy path; it answers the hardest question: **when money, stock, and orders have partially changed and the system fails, who is responsible for driving the business to a correct, verifiable outcome?**
