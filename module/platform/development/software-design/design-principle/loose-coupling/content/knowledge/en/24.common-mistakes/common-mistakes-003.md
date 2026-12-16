# Turning Every Call Into Events and Losing Clear Control Flow

**Chapter:** Common Mistakes  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

When trying to reduce dependencies between components, a common reaction is to replace every direct call with events and a message broker. Instead of calling `Inventory.reserve()` or `PaymentGateway.charge()` and receiving a result, a service merely emits `ReserveInventoryRequested` and `ChargePaymentRequested`, then waits for other services to react on their own. While this can reduce direct call coupling, applying it indiscriminately makes business flows hard to follow: it becomes unclear who owns orchestration, which step must finish first, which conditions permit state transitions, and when the caller can report success.

**Event-driven architecture does not mean every interaction must be asynchronous.** A system can combine synchronous calls, commands, queries, and events. The choice depends on business questions: does the caller need an immediate result to decide the next step; can the operation finish later; is stale data acceptable; and who is responsible for managing a multi-step process?

Loose coupling is not about erasing every direct control flow. It is about limiting implementation dependencies, keeping collaboration contracts clear, and choosing the right communication style. This lesson examines the mistake of "eventifying everything," how to distinguish commands, queries, and events, when to use synchronous calls versus asynchronous events, how to preserve clarity with orchestration or bounded choreography, and how to handle consistency, failures, and observability.

## 1. Why Turning Every Call into Events Looks Appealing

A synchronous call typically creates a direct relationship between caller and callee:

```java
var reservation = inventory.reserve(order.lines());
var payment = payments.charge(order.total());
```

The caller must know the dependency's interface, results, and errors. If the caller invokes multiple services sequentially, their latency and availability directly affect the request. When one dependency is slow or unavailable, the caller may block or fail.

An event broker introduces an intermediary. A producer publishes a message under a contract; consumers subscribe and process independently. The producer does not need to know which specific consumers are running. This helps when an event has multiple subscribers, when processing can happen later, or when producers and consumers must deploy independently.

From there, it is tempting to conclude: if direct calls create coupling, replace all of them with events. Yet this approach often shifts coupling from the call graph onto schemas, distributed state, message ordering, retries, workflow ownership, and broker operations. Callers know less about implementations, while the system makes it harder to tell who is doing what and why.

### 1.1. Problems Caused by Over-Eventification

- An operation requires an immediate answer, yet the caller only emits a message and has no visibility into the final outcome.
- The business sequence is scattered across multiple consumers, with no single place showing overall progress.
- Consumers emit subsequent events themselves, creating circular flows or hard-to-trace chains.
- One step fails while a downstream step still runs because no clear state coordination exists.
- Operators struggle to determine where an order is stuck, how many times it retried, and who owns recovery.
- Events are used as commands, causing publishers to implicitly control consumers via message names and payloads.
- A minor schema or semantic change forces coordinated releases across many consumers.
- The system must handle duplicates, ordering, eventual consistency, and reconciliation even when the business does not need those traits.

Events can reduce runtime coupling between producers and consumers, but they do not automatically reduce business complexity.

## 2. Distinguishing Commands, Queries, and Events

Before choosing a communication mechanism, clarify what the message means.

| Type | Meaning | What Does the Sender Expect? | Examples |
|---|---|---|---|
| Command | Requests that a party perform an action | A responsible party handles it; may need an outcome or acceptance status | `ReserveInventory`, `CancelOrder` |
| Query | Requests reading data | A returned result for the caller to use | `GetAvailableStock`, `FindOrder` |
| Event | Announces a fact that already happened | Does not dictate what any consumer must do; subscribers decide how to react | `OrderPlaced`, `PaymentCaptured` |

### 2.1. Commands Describe What Should Happen

A command carries the intent to request an action. For instance, `ReserveInventory` means the caller wants Inventory to hold stock. Even if sent over a broker, it remains an asynchronous command; the consumer may accept, reject, or process it later. Command names should express a request, not pretend the action has already occurred.

Do not name a command `InventoryReserved` if the message is only asking to reserve stock. That name misleads consumers and readers into thinking an event has already completed.

### 2.2. Queries Request Data

Queries should not produce business side effects. If the caller needs current inventory counts to decide whether to let a user proceed, a synchronous query may fit. If slightly stale data is acceptable, the caller can read a read model or cache updated from events.

### 2.3. Events Describe Facts That Already Happened

Events should use past tense and express a confirmed fact under the contract. `OrderPlaced` means the order was placed as defined by the system; it does not mean payment, shipping, and notifications have all finished.

Consumers can listen to events to update read models, send notifications, or start another workflow. The producer should not assume a particular subscriber will react immediately and succeed.

### 2.4. Do Not Use Events as Disguised RPC

A confusing pattern is publishing `CalculatePriceRequested` and then waiting for a matching `PriceCalculated` to continue the original request. If the caller needs an immediate result and must correlate request and response, this is actually request/reply over a broker. It can be appropriate in some topologies, but it still carries RPC concerns like correlation, timeouts, and failures; do not treat it as ordinary event notification.

Choose request/reply deliberately when protocol or topology reasons demand it. Merely disguising a method call behind two messages and a reply queue can increase complexity without meaningfully reducing coupling.

## 3. Keep Synchronous Calls When the Caller Needs an Immediate Decision

Synchronous calls fit when the dependency's outcome determines whether the caller can proceed or what response to return to the user.

Examples:

- Verifying access permissions before returning sensitive data;
- Checking and reserving inventory before confirming an order that must prevent overselling;
- Authorizing payment when the next step depends on the result;
- Checking current credit limits;
- Reading data where the business requires freshness at processing time.

In these cases, the caller needs a meaningful outcome: succeeded, rejected, pending, or unknown. Emitting an event and immediately returning success can violate semantics when the core action has not been confirmed.

### 3.1. Synchronous Does Not Mean Coupled to Concrete Implementations

You can keep control flow clear while reducing coupling through ports/interfaces and dependency injection:

```java
public interface InventoryPort {
    ReservationResult reserve(ReservationRequest request);
}

public final class PlaceOrderService {
    private final InventoryPort inventory;

    public PlaceOrderService(InventoryPort inventory) {
        this.inventory = inventory;
    }

    public OrderResult place(PlaceOrderCommand command) {
        var reservation = inventory.reserve(
            new ReservationRequest(command.orderId(), command.lines())
        );

        if (!reservation.confirmed()) {
            return OrderResult.rejected("INVENTORY_UNAVAILABLE");
        }

        return OrderResult.readyForPayment(command.orderId());
    }
}
```

The use case has explicit control flow: call the port, inspect the result, decide the next step. It does not depend on an HTTP client, SDK, or concrete implementation. Tests can inject a fake `InventoryPort`; the adapter can switch from REST to gRPC without changing the application contract.

### 3.2. Containing the Impact of Synchronous Calls

Keeping a call synchronous does not mean waiting indefinitely. You need:

- Timeouts and deadlines aligned with the request budget;
- Bounded retries, applied only when the operation is safe;
- Idempotency keys for operations with side effects;
- Circuit breakers to avoid repeatedly calling failing dependencies;
- Bulkheads so one dependency cannot exhaust caller resources;
- Error contracts distinguishing rejections, transient failures, and indeterminate outcomes.

This keeps business flow clear while containing failure blast radius.

## 4. Use Events for Tasks That Can Complete Later

Events fit when something has already happened and consumers can react independently without blocking the current operation's response.

Examples after an order is confirmed:

- Sending a confirmation email;
- Updating analytics;
- Updating search indexes;
- Refreshing dashboard read models;
- Notifying customer support systems;
- Updating product recommendation data.

These tasks can usually happen asynchronously. If the email provider experiences a temporary outage, the order can still be confirmed while the notification worker retries independently.

```mermaid
flowchart TD
    CLIENT["Client"] --> API["Order API"]
    API --> USECASE["PlaceOrder use case"]
    USECASE --> INVENTORY["Reserve inventory"]
    INVENTORY --> PAYMENT["Authorize payment"]
    PAYMENT --> SAVE["Persist confirmed order + outbox"]
    SAVE --> RESULT["Return order result"]
    SAVE --> OUTBOX["Outbox publisher"]
    OUTBOX --> BROKER["Event broker"]
    BROKER --> EMAIL["Email consumer"]
    BROKER --> SEARCH["Search index consumer"]
    BROKER --> ANALYTICS["Analytics consumer"]
```

The core flow remains coordinated by the use case. Events are published after order state is recorded; auxiliary consumers operate independently. The producer does not need to know how many consumers exist or which libraries they use.

### 4.1. Events Are Notifications, Not Command Checklists

`OrderConfirmed` can be consumed by multiple subscribers for different purposes. If a producer emits a series of events like `SendEmailNow`, `UpdateSearchIndexNow`, and `IncrementAnalyticsNow`, it is dictating consumer work and turning events into a distributed command checklist.

Emit events reflecting business facts (`OrderConfirmed`). Let consumers decide how to act within their responsibilities. If a step must be coordinated and confirmed, use explicit commands or a workflow instead of assuming event notification guarantees completion.

### 4.2. Choose Events Around Meaningful Business Occurrences

An event should not simply reflect a class name or database table update. A good event describes what happened in business terms and carries enough data for consumers to understand the contract.

For example, `CustomerEmailChanged` is meaningful across systems. `CustomerRowUpdated` ties directly to storage structure and obscures what business change took place.

## 5. Avoid Choreography That Makes the Business Flow Disappear

**Choreography** lets components react to each other's events without a central coordinator directing the entire sequence. Each service emits an event after completing its part; another listens and continues.

Choreography works well when reactions are independent, steps are few, and no single party needs to track overall progress. But when a workflow has multiple conditional steps, error branches, and compensating actions, excessive choreography scatters logic everywhere.

For example, an order may pass through:

1. Reserving inventory;
2. Authorizing payment;
3. Confirming the order;
4. Creating a shipping request;
5. Sending notifications.

If each service emits an event to trigger the next, teams may struggle to answer:

- Who owns the overall order state?
- If payment is declined, who releases the reservation?
- If shipping creation fails after payment was authorized, which compensation runs?
- Could a delayed or duplicate event drive an invalid workflow transition?
- When an order stays in `PENDING`, who is responsible for resuming or expiring it?

If the answers are scattered across multiple consumers with no workflow model, the business flow has lost transparency.

### 5.1. When Is Choreography Appropriate?

Choreography usually fits when:

- Multiple consumers react independently to the same fact;
- No immediate aggregated result is required;
- Steps do not form a workflow with complex conditional dependencies;
- One consumer failing does not alter the core outcome;
- Each consumer can retry and recover independently;
- Event contracts are stable with clear owners.

For instance, `OrderConfirmed` handled independently by Email, Analytics, and Search consumers is a strong fit.

### 5.2. When Is Orchestration Needed?

**Orchestration** uses a coordinator or workflow engine to manage state and step ordering. The coordinator sends commands to participants, receives results or response events, decides the next step, and handles timeouts and compensation.

Orchestration usually fits when:

- The workflow has multiple interdependent steps;
- Overall state and progress lookup are required;
- Conditional branches, timeouts, or compensations exist;
- One team or service clearly owns the process;
- Operators need to know which step a workflow is paused on.

An orchestrator does not need to know participant implementation details; it relies on stable command and event contracts. Thus orchestration can maintain healthy coupling while keeping the business flow explicit.

## 6. Example: Coordinating an Order Workflow with Explicit State

Suppose an order must reserve inventory and authorize payment. These steps determine business state, and each outcome drives the next step.

A workflow model might look like:

```mermaid
stateDiagram-v2
    [*] --> PENDING_INVENTORY
    PENDING_INVENTORY --> PENDING_PAYMENT: ReservationConfirmed
    PENDING_INVENTORY --> REJECTED: ReservationRejected
    PENDING_PAYMENT --> CONFIRMED: PaymentAuthorized
    PENDING_PAYMENT --> COMPENSATING: PaymentDeclined / Timeout
    COMPENSATING --> CANCELED: ReservationReleased
    COMPENSATING --> MANUAL_REVIEW: CompensationFailed
    CONFIRMED --> [*]
    REJECTED --> [*]
    CANCELED --> [*]
    MANUAL_REVIEW --> [*]
```

The coordinator owns workflow state. Participants own their local data and operations. For example:

- The Order Workflow sends `ReserveInventory`.
- Inventory processes it and replies with `ReservationConfirmed` or `ReservationRejected`.
- The workflow sends `AuthorizePayment` only after reservation is confirmed.
- If payment is declined or expires per policy, the workflow sends `ReleaseReservation`.
- If release fails, the workflow moves to `MANUAL_REVIEW` and raises an operational alert.

### 6.1. A Coordinator Should Not Become a Service That Knows Every Implementation

The coordinator must know contracts, states, and transition conditions. It should not know whether Inventory uses PostgreSQL or which SDK Payment uses. Adapters and participants encapsulate implementations.

If a workflow is simple and consists of two synchronous steps within a single request, an application service can coordinate via method calls. There is no need to introduce a broker or workflow engine just to express a few conditional branches.

### 6.2. State Machines Clarify Transition Conditions

Instead of letting multiple consumers decide order state independently, explicitly define:

- Current state;
- Events/commands accepted in that state;
- Next state;
- Timeouts and expirations;
- Compensating actions;
- Handling for duplicates or out-of-order messages.

This makes workflows easier to test and operate. An invalid incoming event can be ignored, routed to a dead-letter queue, or flagged for reconciliation per contract—never silently triggering an arbitrary transition.

## 7. Understand Eventual Consistency Before Choosing Events

When a producer emits an event and consumers process it later, state across components does not update simultaneously. This is **eventual consistency**, provided the system has a convergence mechanism so replicas or read models eventually reflect the same truth.

This works for data that can tolerate bounded staleness, such as:

- Analytics dashboards;
- Search indexes;
- Recommendations;
- Notification histories;
- Reporting read replicas.

However, if a caller must make a decision based on current state, stale data can cause bugs. For instance, reading stock from a stale projection and confirming a sale can oversell inventory. Projections can display approximate counts, while final reservation still needs an authoritative check at the inventory owner.

### 7.1. Publish a Pending State Instead of Pretending Completion

If a long-running workflow executes asynchronously, the API can return `202 Accepted` with an `operationId` or `orderId` and status `PENDING`. The caller polls status or receives callbacks when progress changes.

The contract should clarify:

- `Accepted` means the request was received, not that the business process is complete;
- Which statuses are exposed and how they transition;
- Which ID callers use to query status;
- Expected wait times and expiration statuses;
- How failures or manual interventions are handled.

Never return `200 OK` with `status=CONFIRMED` right after merely enqueuing a command if confirmation has not actually occurred.

### 7.2. Distinguish Message State from Business State

A broker may confirm a message was received or a consumer acknowledged it. That does not mean the order is paid, the reservation succeeded, or the business transaction completed.

For example:

- `message published`: producer sent the message;
- `message acknowledged`: broker/consumer acknowledged at the protocol level;
- `command accepted`: service accepted the request for processing;
- `reservation confirmed`: inventory was reserved;
- `order confirmed`: workflow reached the corresponding business state.

Do not collapse these milestones into one generic "success" state.

## 8. Managing Failures in Asynchronous Communication

Moving calls to messages does not eliminate failures. It changes where and when they surface.

### 8.1. Producers Do Not Know Whether Consumers Finished

A producer knows the broker received an event, not whether every consumer processed it successfully. If the business requires knowing the outcome, an acknowledgment/response contract or explicitly updated workflow state is needed.

### 8.2. Retries and Dead-Letter Queues

Consumers can retry transient failures with backoff and limits. Messages failing permanently or exceeding retry limits can move to a dead-letter queue (DLQ) for investigation. An owner and replay procedure are required; a DLQ is not an unmonitored dumping ground.

### 8.3. Idempotency

Messages can be delivered more than once. Consumers must handle duplicates safely using event IDs, idempotency keys, or appropriate constraints. Do not assume a broker provides end-to-end exactly-once guarantees across all system side effects.

### 8.4. Ordering

If event order matters, define an ordering key/partition, sequence/version, or rules for late-arriving messages. Do not rely on global broker ordering when the broker only guarantees ordering within a partition or narrower scope.

### 8.5. Timeouts and Indeterminate Outcomes

If a caller sends a command via a broker and times out waiting for a reply, it cannot assume the command never executed. Query status by correlation/operation ID or retry safely with idempotency. This mirrors HTTP timeouts: losing a response does not prove side effects did not happen.

## 9. Keeping Event Publishing Consistent with Data

A classic bug is updating the database and publishing an event as two independent operations:

```java
orderRepository.save(order.confirm());
eventPublisher.publish(new OrderConfirmed(order.id()));
```

If the database commits but publishing fails, the system has a confirmed order with no event emitted. If publishing succeeds but the database transaction rolls back, consumers react to an event that never persisted in source data.

### 9.1. Transactional Outbox

The transactional outbox writes business state changes and the event to be published within the same database transaction. A separate publisher reads the outbox and forwards events to the broker, marking records as published afterward via an appropriate mechanism.

```mermaid
flowchart TD
    USECASE["Use case"] --> TX["Database transaction"]
    TX --> ORDER["Update order"]
    TX --> OUTBOX["Insert outbox event"]
    OUTBOX --> PUBLISHER["Outbox publisher"]
    PUBLISHER --> BROKER["Message broker"]
    BROKER --> CONSUMER["Consumer"]
```

The outbox closes the gap between data commit and event publication. The publisher can still send duplicates if the broker receives a message before the acknowledgment returns, so consumers still require idempotency.

### 9.2. Event Contracts Need Owners and Versioning

When multiple consumers share an event, its schema and semantics form a contract between producer and consumers. Define the owner, compatibility rules, how fields are added, how new fields are handled, and deprecation schedules. Avoid dumping entire entities or database rows into events just to spare consumers a query; payloads should contain meaningful data sufficient for consumer use cases.

## 10. Observability: Making Asynchronous Flows Traceable

Synchronous flows typically have a call stack or trace linking steps. With events, each step may run in a different process at a different time. Without observability, investigating a stuck order becomes difficult.

Every message or workflow should include appropriate identifiers:

- `eventId` to identify an event and support deduplication;
- `correlationId` to connect messages belonging to the same flow;
- `causationId` to identify which message triggered the current one;
- `operationId` or `workflowId` to look up long-running progress;
- `aggregateId` to tie events to an order or business entity.

Track at minimum:

- Published/consumed message counts;
- Consumer lag and oldest message age;
- Retry, error, and DLQ rates;
- Processing latency per consumer;
- Current workflow states and time spent in each state;
- Counts of timed-out workflows or workflows requiring manual review;
- Duplicate, out-of-order, or unconsumed event rates.

Never log sensitive payloads or credentials. Identifiers should enable tracing without exposing personal data.

### 10.1. Tracing Across Message Boundaries

Producers should propagate trace context in message headers using the system's observability standard. Consumers continue the trace or create spans linked to the parent trace. For workflows spanning hours or days, a single distributed trace may be impractical; `workflowId` and state history become the primary investigation tools.

### 10.2. Workflow State Must Be Queryable

For long-running business processes, provide an authoritative way to read current state, the last completed step, the latest error, and the next step. Do not force operators to stitch together logs from five consumers just to learn whether an order is awaiting payment or shipment.

## 11. Comparing Three Design Approaches

Suppose after creating an order, the system must reserve stock, charge payment, and send an email.

### 11.1. Fully Synchronous

```mermaid
flowchart LR
    API["Order API"] --> ORDER["Order service"]
    ORDER --> INV["Inventory.reserve"]
    ORDER --> PAY["Payment.charge"]
    ORDER --> MAIL["Email.send"]
    ORDER --> RESP["Return result"]
```

The upside is readable flow and an immediate combined result for the caller. The downside is that the request depends on the availability and latency of all three dependencies; slow email delivery can stall the request even though it does not determine order success.

### 11.2. Turning Everything into Events

```mermaid
flowchart TD
    API["Order API"] --> E1["OrderRequested event"]
    E1 --> INV["Inventory consumer"]
    INV --> E2["InventoryReserved event"]
    E2 --> PAY["Payment consumer"]
    PAY --> E3["PaymentCompleted event"]
    E3 --> ORDER["Order consumer"]
    ORDER --> E4["OrderConfirmed event"]
    E4 --> MAIL["Email consumer"]
```

This model decouples steps through the broker, yet obscures who owns the workflow, who handles declined payments, when reservations get released, what status returns to the client, and how recovery works if a consumer fails. Business flow is buried inside a chain of reactions.

### 11.3. Combining Orchestration and Events Where Each Fits

```mermaid
flowchart TD
    API["Order API"] --> WF["Order workflow"]
    WF -->|"Command"| INV["Inventory service"]
    INV -->|"Reservation result"| WF
    WF -->|"Command"| PAY["Payment service"]
    PAY -->|"Payment result"| WF
    WF --> SAVE["Confirm order + outbox"]
    SAVE --> BROKER["OrderConfirmed event"]
    BROKER --> MAIL["Email consumer"]
    BROKER --> SEARCH["Search consumer"]
    BROKER --> ANALYTICS["Analytics consumer"]
    WF --> API
```

The workflow manages mandatory steps and overall state. The `OrderConfirmed` event announces a confirmed fact for independent consumers to react to. If the workflow is long-running, the API can return `PENDING` with an ID for status lookup. Email, Search, and Analytics do not block order placement.

No single diagram fits every system. If reservation and payment can finish cleanly within a simple synchronous call boundary, an application service may be clearer and far simpler than a workflow engine. If the process is long-running with multiple participants and compensations, orchestration may fit better.

## 12. Process for Choosing Synchronous Calls, Commands, or Events

For each interaction, answer these questions:

1. **Is this a request or a fact?** Requesting action means a command; announcing something that happened means an event; requesting data means a query.
2. **Does the caller need the result immediately?** If the outcome decides the next step within the same operation, consider a synchronous call or intentional request/reply.
3. **Can the work finish later?** If yes and callers accept a pending state, events or queues may fit.
4. **Can data be stale?** If yes, read models or caches updated by events can reduce synchronous dependencies.
5. **Who owns multi-step progress?** If conditions, timeouts, and compensation exist, designate a coordinator or workflow owner.
6. **What happens on errors or duplicate messages?** Define retries, idempotency, DLQs, and reconciliation before implementing.
7. **How does the caller learn the outcome?** Return a result, pending status, status query endpoint, or callback under a clear contract.
8. **Is it observable and investigable?** Add correlation IDs, workflow IDs, metrics, and authoritative state queries.
9. **Does it truly reduce coupling?** Check schemas, availability, operational burden, and how many consumers must coordinate changes.

A quick decision table:

| Need | Typically Appropriate Mechanism |
|---|---|
| Verify permissions or reserve stock before proceeding | Synchronous call through a port with timeout/error contract |
| Read fresh data to build a response | Synchronous query to owner or sufficiently fresh read model |
| Send email after order confirmation | Asynchronous event |
| Update search index or analytics | Asynchronous event |
| Multi-step process with conditions and compensation | Orchestrated workflow; commands for actions, events for outcomes/facts |
| Multiple independent consumers reacting to the same fact | Event choreography |
| Caller needs request/reply over a broker due to topology | Messaging request/reply with explicit correlation and timeouts |

## 13. Testing to Preserve Clear Processing Flows

When combining synchronous and asynchronous communication, tests should cover both core flows and message boundaries.

### 13.1. Unit Testing Orchestration

Use fake ports to verify required business ordering: never send a payment command before reservation succeeds; when payment is declined, request reservation release; when payment is pending, keep workflow state pending.

Assert only business-meaningful ordering. Do not lock down call order of internal helpers outside the contract.

### 13.2. Contract Tests for Commands and Events

Verify schemas, event names, versions, required fields, semantics, and error behaviors. Older consumers must keep reading new events under the agreed compatibility policy.

### 13.3. Integration Tests for Outbox and Consumers

Verify order updates and outbox records commit in the same transaction; the publisher emits messages; consumers handle duplicates idempotently; transient errors retry; invalid messages follow the DLQ policy.

### 13.4. Testing Workflow Failures and Compensation

Simulate participant timeouts, declines, duplicate responses, delayed events, and failed compensations. Verify the workflow transitions to clear, queryable states.

### 13.5. Testing Observability

Confirm `correlationId`, `workflowId`, and event IDs propagate across steps, and that metrics and logs suffice to locate stuck processes without logging sensitive data.

## 14. Signs a System Is Over-Eventified

- A simple request must publish a message, wait for a reply message, and correlate IDs just to invoke an operation that could return directly.
- Events carry names like `DoSomethingNow` or `PleaseCallServiceX` rather than describing business facts.
- Consumers execute one mandatory step and emit the next command with no workflow owner.
- Nobody can tell the current status of a business process.
- Changing consumer order breaks the workflow without any state-transition tests catching it.
- Messages retry endlessly or DLQs grow with no owner.
- Callers report success upon merely enqueuing a command before business work finishes.
- The system has more brokers, topics, and events yet still requires coordinated releases and frequent schema changes.
- Debugging a transaction requires manually grepping logs across services without correlation or workflow IDs.

When you see these signs, you do not necessarily have to convert everything back to synchronous calls. Clarify workflow ownership, separate commands from events, move mandatory steps into explicit orchestration, and reserve events for facts consumed independently.

## 15. Conclusion

Turning every call into events solves the wrong problem. Events reduce direct invocation coupling and support independent processing, but they introduce eventual consistency, delivery guarantees, ordering, idempotency, retries, and observability challenges. Using events to drive every mandatory step without a workflow owner scatters business flow and complicates recovery.

Use synchronous calls through ports when callers need results to decide immediately; use queries for data; use commands to request actions; and use events to announce confirmed facts to independent consumers. For long-running processes with conditions and compensation, maintain an explicit orchestrator or workflow state. Well-designed loose coupling still lets readers trace control flow, see who owns state, and understand what happens when a step fails.
