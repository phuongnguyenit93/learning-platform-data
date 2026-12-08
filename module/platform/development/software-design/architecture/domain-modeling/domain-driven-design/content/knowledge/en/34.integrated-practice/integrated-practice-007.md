# Designing Integration Events and Analyzing Cross-Context Failure States

In a system partitioned into multiple Bounded Contexts, a business change rarely ends inside a single context. An `Order` may trigger stock reservation, payment, and shipping requests; each context owns a separate model, language, and transaction boundary. Therefore, integration design is not just choosing Kafka, RabbitMQ, or a message broker. The deeper questions are: **which events are permitted to cross boundaries, what do those events mean to the receiving context, and how will the system represent the state when a step in the workflow fails?**

In Domain-Driven Design, an integration event is a communication contract at a Bounded Context boundary. It should express a business fact that has occurred in the publishing context, while the receiving context translates that fact into its own language and model. When communication is asynchronous, the two contexts do not share a transaction. That introduces eventual consistency, duplicate delivery, message ordering, timeouts, retries, and compensation. If these states go unmodeled, the system easily lands in intermediate states where nobody knows how to proceed.

This article uses an ordering workflow as a running example. The goal is to design sufficiently clear event contracts, establish a reliable path from transactions to brokers, and—most importantly—distinguish between **failure events**, **failure handling**, and a **business process currently in a failed state**.

## 1. Start from Business Semantics, Not the Broker

Suppose the system has four Bounded Contexts:

| Bounded Context | Primary Responsibility | Some Owned Concepts |
|---|---|---|
| Ordering | intakes and manages orders | Order, OrderLine, OrderStatus |
| Inventory | reserves and releases stock | Reservation, StockItem |
| Payment | authorizes, captures, and refunds | Payment, Authorization |
| Shipping | creates and tracks deliveries | Shipment, Delivery |

Ordering should not send the entire `Order` object to Inventory. Inventory does not need to know how Ordering calculates prices, promotions, or display addresses. It needs a published fact such as `OrderPlaced` with enough data to decide whether stock can be reserved.

A workflow can be illustrated as follows:

```mermaid
flowchart LR
    O[Ordering<br/>OrderPlaced] --> I[Inventory<br/>ReserveStock]
    I -->|StockReserved| O
    I -->|StockReservationRejected| O
    O --> P[Payment<br/>AuthorizePayment]
    P -->|PaymentAuthorized| O
    P -->|PaymentRejected| O
    O --> S[Shipping<br/>CreateShipment]
    S -->|ShipmentCreated| O
    S -->|ShipmentRejected| O
    O --> C[Process Manager<br/>tracks workflow]
    C --> R[Retry / Compensation / Manual Review]
```

This diagram highlights two types of information that must be kept separate. On one side are **business facts** like `PaymentAuthorized`; on the other side is **process state** like `WaitingForPayment` or `CompensationRequired`. Events describe what happened. Process states describe what the system is waiting for or must do next.

If you only have events without a state model, when `PaymentAuthorized` arrives after `StockReservationRejected`, developers must deduce from logs where the workflow stands. If you only have a single column `status = FAILED`, the system still cannot tell which step failed, whether it can retry, or whether a refund is required. Hence these two layers must be designed together.

## 2. Distinguishing Domain Events and Integration Events

A Domain Event reflects a meaningful change inside the internal model of a Bounded Context. An Integration Event is a representation published so other contexts can understand and react.

| Aspect | Domain Event | Integration Event |
|---|---|---|
| Scope | inside one Bounded Context | across context boundaries |
| Audience | domain model, internal handlers | other contexts or external systems |
| Language | internal Ubiquitous Language | context's Published Language |
| Coupling | may tie to internal model | must be stable with an evolution strategy |
| Transport | in-process or internal mechanism | message broker, queue, topic |
| Transaction | can share context's transaction | published after source transaction commits |
| Purpose | coordinates changes within model | communicates a business fact outward |

Do not reuse a Domain Event class as a public DTO just because both shapes currently match. When the domain model changes, integration contracts can break if both layers share the same data types.

A clean design looks like:

```text
Aggregate
   |
   | Domain Event
   v
Domain Event Handler / Publisher
   |
   | translate
   v
Integration Event
   |
   v
Outbox -> Message Broker -> Consumer
```

Receiving contexts do not need to know which Entity implemented `Order`, which ORM was used, or how many child entities the Aggregate contains. They only receive the published contract.

## 3. Identifying Which Events Are Worth Publishing

Not every aggregate change should become an integration event. An internal event like `OrderLinePriceRecalculated` may serve Ordering alone. Publishing every minor change exposes implementation details instead of business semantics in public contracts.

A good integration event usually answers three questions:

1. What happened?
2. Which business object did it happen to?
3. Which facts does the receiving context need to decide its action?

For example, `OrderPlaced` is more meaningful than `OrderRowInserted`. `PaymentAuthorized` is more meaningful than `PaymentStatusColumnUpdated`. Event names use past tense because an event describes a fact that already happened.

### Event Notification vs. Event-Carried State Transfer

There are two common ways to design payloads.

**Event notification** carries minimal data and states that a fact occurred. Consumers can query additional data via API if genuinely needed.

```json
{
  "eventType": "OrderPlaced",
  "eventId": "01J9EXAMPLEEVENT01",
  "aggregateId": "ORD-10042"
}
```

Advantage: small contract. Disadvantage: consumers may become dependent on calling back to the producer, increasing temporal coupling.

**Event-carried state transfer** includes the facts consumers need to act.

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "eventId": "01J9EXAMPLEEVENT01",
  "occurredAt": "2026-11-18T09:30:00Z",
  "aggregateId": "ORD-10042",
  "correlationId": "CHECKOUT-70091",
  "items": [
    {
      "sku": "SKU-42",
      "quantity": 2
    }
  ],
  "currency": "VND",
  "totalAmount": 420000
}
```

The payload should not be a snapshot of the entire aggregate. Publish only the facts and fields required by the published contract. Fields like `internalCalculationVersion`, table names, or ORM structures are implementation details and do not belong in the contract.

## 4. Designing Metadata for Tracing and Deduplication

An integration event typically needs at least the following metadata:

| Field | Role |
|---|---|
| `eventId` | unique identifier for this event publication |
| `eventType` | type of business fact |
| `schemaVersion` | contract version |
| `occurredAt` | timestamp when the fact occurred |
| `aggregateId` | identity of the source aggregate |
| `sequence` | change order within the aggregate if consumers need it |
| `correlationId` | groups messages belonging to one business process |
| `causationId` | indicates which message triggered the current event |
| `producer` | publishing context |

`eventId` and `correlationId` serve two different purposes. `eventId` detects duplicates of a specific message. `correlationId` traces an entire process across many messages.

Never use timestamps as idempotency keys. Two distinct events can share a timestamp, and a retried message keeps the same timestamp. Message identity must stay stable across redeliveries.

## 5. Outbox Bridges the Gap Between Database and Broker

There is a very common failure mode:

```text
BEGIN TRANSACTION
  update Order -> CONFIRMED
COMMIT

publish OrderConfirmed -> broker
        |
        +-- process crash
        +-- broker unavailable
        +-- network timeout
```

The Order is `CONFIRMED`, yet `OrderConfirmed` may never reach the broker. Even if retried during the original HTTP request, that retry also fails if the process dies.

Transactional Outbox inserts the publication record in the same transaction as the business change:

```text
BEGIN TRANSACTION
  update Order -> CONFIRMED
  insert OutboxMessage(OrderConfirmed, eventId, payload)
COMMIT

Outbox Publisher
  -> reads unpublished messages
  -> publishes to broker
  -> marks as published
```

If the transaction rolls back, both the Order change and the outbox record roll back. If the transaction commits while the broker is temporarily down, the outbox record persists for a worker to retry. This achieves eventual delivery without holding database transactions open while waiting on the broker.

Outbox does not make delivery exactly-once. The publisher may publish successfully and crash before marking the record published. The next run can resend the same `eventId`. Therefore, consumers must still be idempotent.

## 6. Consumers Must Be Designed for At-Least-Once Delivery

Suppose Inventory receives `OrderPlaced` and creates a reservation. The consumer succeeds and crashes before checkpointing the message as completed. The broker may redeliver the message.

If the handler is not idempotent:

```text
OrderPlaced(eventId=E1)
    -> Reserve 2 units
    -> crash

OrderPlaced(eventId=E1)  // redelivery
    -> Reserve 2 more units
```

Inventory must recognize that `E1` was already processed. An Inbox or deduplication table can be used:

```text
InboxMessage
-------------------------------
consumerName
eventId
processedAt
resultReference
UNIQUE(consumerName, eventId)
```

A consumer transaction can perform:

```text
BEGIN
  insert InboxMessage(Inventory, E1)

  if duplicate:
      return known result

  apply Reservation
  save domain changes
COMMIT
```

Critically, marking the message processed and applying the business changes must happen inside the same consumer transaction. Recording inbox after business work still permits duplicates on a crash in between. Recording inbox before without a shared transaction can mark a message processed while the reservation never committed.

## 7. Do Not Assume Global Ordering Across Contexts

A consumer may receive:

```text
PaymentAuthorized(E2)
OrderPlaced(E1)
```

or:

```text
OrderPlaced(E1)
PaymentAuthorized(E2)
PaymentAuthorized(E2)  // duplicate
```

If the business requires ordering changes for the same aggregate, the producer can emit an increasing `sequence` and the broker can partition by `aggregateId`. The consumer must still check `sequence` and decide how to handle gaps.

For example:

```text
Order ORD-10042

sequence 10 -> OrderPlaced
sequence 11 -> OrderConfirmed
```

If a consumer has processed sequence 10 and receives sequence 12, it can park message 12 or request a replay mechanism. Do not automatically treat sequence 12 as valid just because it arrived before sequence 11.

Ordering across two different aggregates or two different contexts usually has no strict global meaning. `PaymentAuthorized` and `StockReserved` can arrive in either order. The Process Manager must decide based on the current set of states rather than assuming a fixed network order.

## 8. Modeling Failure States

`FAILED` provides far too little information for a cross-context workflow. Distinguish at least these categories:

| Category | Example | Retry? | Next Action |
|---|---|---:|---|
| Transport failure | broker timeout, consumer unavailable | Yes | retry with backoff |
| Duplicate | same `eventId` arrives again | No business re-processing | return idempotent outcome |
| Business rejection | out of stock, card declined | Usually no | transition process to corresponding business branch |
| Contract failure | invalid schema, missing required field | Do not blindly retry | quarantine, alert, fix contract/consumer |
| Timeout | no response within SLA | Conditional | retry or transition to timeout state |
| Compensation failure | refund or stock release fails | Conditional | retry compensation, then manual review |

For instance, `StockReservationRejected` is not a message delivery failure. The message reached Inventory and was processed successfully; the business result is **cannot reserve stock**. Retrying infinitely will only repeat the exact same decision.

Conversely, `InventoryUnavailable` may be a transient technical error. Retrying makes sense because the business decision has not yet been made.

### A Useful State Machine

A checkout Process Manager might use these states:

```text
                    +------------------+
                    |  CheckoutStarted |
                    +--------+---------+
                             |
                             v
                    +------------------+
                    | WaitingForStock  |
                    +---+----------+---+
                        |          |
              StockReserved   StockRejected
                        |          |
                        v          v
               +----------------+  +----------------+
               | WaitingPayment |  |  OrderFailed   |
               +---+--------+---+  +----------------+
                   |        |
        Authorized |        | Rejected
                   |        v
                   |   +----------------+
                   |   | PaymentFailed  |
                   |   +----------------+
                   v
             +-------------+
             |  Confirmed  |
             +------+------+ 
                    |
                    v
             +------------------+
             | WaitingShipment  |
             +---+----------+---+
                 |          |
          Created        Rejected
                 |          |
                 v          v
          +-----------+ +--------------------+
          | Completed | | CompensationNeeded |
          +-----------+ +---------+----------+
                                   |
                                   v
                         +----------------------+
                         | ManualReviewRequired |
                         +----------------------+
```

State names should reflect business meaning. `WaitingPayment` indicates which fact the system is waiting for. `CompensationNeeded` indicates a prior change succeeded but the workflow cannot continue down the normal path. `ManualReviewRequired` is a terminal state requiring human or operational intervention.

You do not need to store the entire state machine inside the `Order` Aggregate. When this state only coordinates a workflow spanning multiple contexts, a Process Manager or Saga is a more suitable home.

## 9. Analyzing Failures at Each Workflow Point

Consider the workflow:

```text
OrderPlaced
   -> ReserveStock
   -> AuthorizePayment
   -> CreateShipment
   -> OrderCompleted
```

### Case A: Failing to Publish `OrderPlaced`

`Order` has committed, but the broker never received the event.

**Business state:** Order remains `Placed`.

**Integration state:** Outbox publication pending.

**Action:** retry publication. Do not create a second Order and do not flip Order to `Failed` merely because the broker is down.

### Case B: Inventory Receives Event, Out of Stock

Message was delivered. Inventory returns `StockReservationRejected`.

**Business state:** Inventory processed technically without error, but the business operation was rejected.

**Process state:** `StockRejected`.

**Action:** Ordering can move Order to `Rejected` or open a product substitution workflow. Do not retry the exact same request infinitely if inventory data has not changed.

### Case C: Payment Succeeds, Response Lost

Payment context authorized funds, yet Ordering never received `PaymentAuthorized`.

Retrying with a fresh payment request risks double-charging.

The solution is an idempotency key in Payment, such as `paymentOperationId` tied to `OrderId`. The same operation must return the same known result.

```text
AuthorizePayment(operation=PAY-ORD-10042)
    -> authorized
    -> response lost

retry AuthorizePayment(operation=PAY-ORD-10042)
    -> same authorization result
```

### Case D: Payment Succeeds, Shipping Fails

This is a significant business failure. You cannot roll back Payment's database via a simple distributed transaction.

The Process Manager can request:

```text
PaymentAuthorized
   + ShipmentRejected
   -> issue RefundPayment
   -> release StockReservation
   -> OrderCancelled
```

This is **compensation**, not rollback. Payment truly occurred; the system issues a new business action to undo its effect.

### Case E: Compensation Also Fails

If `RefundPayment` times out, the process must not falsely pretend it reached `OrderCancelled`. It must reflect that compensating work remains incomplete.

```text
CompensationNeeded
       |
       +--> RefundRetrying
       |       |
       |       +--> Refunded -> Completed
       |
       +--> RetryExhausted
               |
               v
        ManualReviewRequired
```

This is why failure states must be designed as part of the domain workflow rather than just an exception in code.

## 10. When to Use a Saga or Process Manager

A Saga or Process Manager fits when a business process spans multiple transactions and must track step outcomes.

A Process Manager might retain:

```text
CheckoutProcessId
OrderId
StockState
PaymentState
ShipmentState
CurrentStep
RetryCount
NextActionAt
CorrelationId
```

It must not turn into an Aggregate holding every rule from every context. Its responsibility is coordinating the workflow: receiving facts, updating process state, dispatching the next command, and handling compensation when needed.

Example:

```mermaid
sequenceDiagram
    participant O as Ordering
    participant PM as Checkout Process Manager
    participant I as Inventory
    participant P as Payment
    participant S as Shipping

    O->>PM: OrderPlaced
    PM->>I: ReserveStock
    I-->>PM: StockReserved
    PM->>P: AuthorizePayment
    P-->>PM: PaymentAuthorized
    PM->>S: CreateShipment
    S-->>PM: ShipmentRejected
    PM->>P: RefundPayment
    P-->>PM: PaymentRefunded
    PM->>I: ReleaseStock
    I-->>PM: StockReleased
    PM->>O: CheckoutCompensated
```

In practice, some steps can run in parallel. If Inventory and Payment are independent, the Process Manager can send both commands after `OrderPlaced` and wait for both `StockReserved` and `PaymentAuthorized`. In that case, the state model must track two independent branches instead of a linear chain.

## 11. Java: Representing Integration Events and Process State

A contract can be modeled as a separate record from the domain model:

```java
public record OrderPlacedIntegrationEvent(
        String eventId,
        int schemaVersion,
        Instant occurredAt,
        String aggregateId,
        String correlationId,
        List<OrderItem> items,
        MoneySnapshot total
) {}

public record OrderItem(
        String sku,
        int quantity
) {}

public record MoneySnapshot(
        String currency,
        long minorUnits
) {}
```

Consumers should not receive the `Order` Aggregate directly:

```java
public final class InventoryOrderPlacedHandler {

    private final Inbox inbox;
    private final ReservationService reservations;

    public void handle(OrderPlacedIntegrationEvent event) {
        if (inbox.alreadyProcessed("inventory", event.eventId())) {
            return;
        }

        reservations.reserve(
                event.aggregateId(),
                event.items()
        );

        inbox.markProcessed("inventory", event.eventId());
    }
}
```

This snippet illustrates the idea only. In production, `reserve` and `markProcessed` must be designed within the same transaction boundary suitable for Inventory. If both `Inbox` and reservation reside in the database, the transaction must cover both operations to prevent a “marked processed without reserving stock” state.

The Process Manager can have explicit state:

```java
public enum CheckoutStatus {
    WAITING_FOR_STOCK,
    WAITING_FOR_PAYMENT,
    WAITING_FOR_SHIPMENT,
    COMPLETED,
    REJECTED,
    COMPENSATION_NEEDED,
    MANUAL_REVIEW_REQUIRED
}

public record CheckoutProcess(
        String processId,
        String orderId,
        CheckoutStatus status,
        boolean stockReserved,
        boolean paymentAuthorized,
        boolean shipmentCreated,
        boolean paymentRefunded,
        int retryCount
) {}
```

Notice that `CheckoutStatus` is not `OrderStatus`. Order uses Ordering's language; the Process Manager uses the cross-context process language. The two concepts are related yet should not be forced into a single enum.

## 12. Retries Must Pair with Error Classification

Retrying is not a blanket reflex for every exception.

```text
message received
      |
      v
  classify error
      |
      +----------------------+-----------------------+
      |                      |                       |
 transient              business rejection     contract error
      |                      |                       |
 exponential backoff     publish outcome       quarantine
      |                      |                       |
 retry until limit       continue process       alert + fix
      |
 exhausted
      v
 dead letter / manual review
```

Retry policies should be bounded. A message with a schema error will not heal itself after 1000 retries. It needs to go to quarantine or a dead-letter queue for the contract-owning team to fix.

For transient errors, exponential backoff and jitter prevent many consumers from retrying simultaneously. Still, exact policies must follow business SLAs. Never choose `retry 5 times` just because it is a familiar number.

## 13. Dead-Letter and Quarantine Messages Must Preserve Sufficient Context

A useful dead-letter message stores more than just the payload. It should include:

| Information | Purpose |
|---|---|
| `eventId` | locate the original message |
| `eventType/version` | identify the contract |
| `consumer` | know which context failed |
| `firstReceivedAt` | determine message age |
| `lastError` | diagnose root cause |
| `retryCount` | know how many attempts occurred |
| `correlationId` | trace the whole workflow |
| `payload` | replay if valid |
| `headers/traceId` | link to observability |

Replays must also be idempotent. Putting an old message back on a queue does not mean the system can ignore subsequent business changes. Before replaying, verify whether the consumer can process the old fact in the current state or whether a separate compensating use case is required.

## 14. Anti-Corruption Layer Protects the Receiving Model

A receiving context should not turn external payloads into domain objects by deserializing straight into Entities. A Published Language may differ from the receiving context's Ubiquitous Language.

For instance, Ordering publishes:

```json
{
  "eventType": "OrderPlaced",
  "items": [
    { "sku": "SKU-42", "quantity": 2 }
  ]
}
```

Inventory can translate it into:

```java
public final class InventoryOrderTranslator {

    public ReserveStockCommand translate(OrderPlacedIntegrationEvent event) {
        return new ReserveStockCommand(
                event.aggregateId(),
                event.items().stream()
                        .map(item -> new StockRequirement(
                                item.sku(), item.quantity()))
                        .toList()
        );
    }
}
```

After the translator, Inventory's domain model does not need to know the name `OrderPlaced`. It only knows its own command or domain concept, such as `ReserveStock`.

An ACL is also the right place for field mapping, units of measure, currencies, differing enums, and temporary compatibility rules while a producer migrates.

## 15. Versioning Integration Events

Integration events are published contracts. Consumers may deploy slower than producers, so schemas must evolve deliberately.

A safe change is typically adding an optional field:

```text
V1: sku, quantity
V1 + optional warehouseId
```

Older consumers can still read the payload if the new field is optional.

Breaking changes like renaming `sku` to `productCode` require a migration strategy:

```text
Producer
  -> emit V1 + V2
  -> old consumers read V1
  -> new consumers read V2
  -> migrate all consumers
  -> retire V1
```

Do not use Java class or package names as contract identity. Logical names such as `inventory.stock-reserved` paired with `schemaVersion` withstand code refactoring much better.

## 16. Observability Must Follow the Business Process

Isolated per-service logs are not enough to diagnose cross-context failures. Propagate `correlationId` and `causationId` across messages.

A trace might look like:

```text
Correlation: CHECKOUT-70091

Ordering
  E1 OrderPlaced
       |
Inventory
  E2 StockReserved
       |
Payment
  E3 PaymentAuthorized
       |
Shipping
  E4 ShipmentRejected
       |
Process Manager
  C1 CompensationNeeded
       |
Payment
  E5 PaymentRefunded
       |
Inventory
  E6 StockReleased
       |
Ordering
  E7 CheckoutCompensated
```

From this trace you can answer: which step was slow, which event was retried, whether compensation succeeded, and which process is stuck.

Process-level metrics should be tracked:

| Metric | Meaning |
|---|---|
| publication lag | time from commit to publish |
| consumer lag | how long messages wait for consumers |
| retry count | integration instability level |
| duplicate rate | idempotency and delivery behavior |
| compensation rate | number of processes requiring compensation |
| manual review rate | failures unable to self-recover |
| stuck process age | oldest process not yet terminal |

The `manual review rate` metric is especially informative. If it climbs, the problem may lie in compensation design or contracts rather than message broker infrastructure.

## 17. Testing Failure States Instead of Only Happy Paths

An integration workflow should have tests covering at least these cases:

| Scenario | Expectation |
|---|---|
| DB commit + broker down | outbox remains pending |
| broker publish + publisher crash | consumer handles duplicate safely |
| consumer crash before commit | message is redelivered |
| consumer crash after commit | duplicate causes no second business effect |
| event out of order | state machine handles gap per policy |
| business rejection | no infinite retries |
| transient failure | retries with backoff and limit |
| invalid schema | quarantine/dead-letter |
| compensation success | process reaches terminal state |
| compensation failure | `ManualReviewRequired` or equivalent state |
| old event replay | consumer does not break current invariants |

A good test does not just assert `status = FAILED`. It must assert **failure reason and next action**.

Example:

```java
@Test
void should_request_refund_when_shipment_is_rejected_after_payment() {
    process.handle(new PaymentAuthorized("PAY-1"));
    process.handle(new ShipmentRejected("SHIP-1", "NO_CAPACITY"));

    assertThat(process.status())
            .isEqualTo(CheckoutStatus.COMPENSATION_NEEDED);

    assertThat(commands.sent())
            .contains(new RefundPayment("PAY-1"));
}
```

This test verifies business consequences. It does not depend on Kafka clients or database implementations.

## 18. Do Not Confuse Transport Failures with Domain Failures

A helpful rule is asking: **what did the consumer already learn and decide?**

- Never received the message: integration delivery failure.
- Received but cannot parse: contract failure.
- Parsed, but system temporarily cannot reach database: technical transient failure.
- Processed and decided “out of stock”: business rejection.
- Prior step succeeded, next step cannot proceed: process compensation state.

Each of these states has a distinct policy. Merging them into `FAILED` makes retries and operations blind.

## 19. When Synchronous Calls Are Appropriate

Not every interaction between contexts needs to become an event. If a use case requires an immediate answer and cannot accept eventual consistency, a synchronous API may fit.

However, synchronous calls create temporal coupling: the calling context depends on the called context's availability. If a workflow can continue a few seconds later and only needs the eventual fact, asynchronous integration events are usually a better fit.

Both can coexist in one workflow:

```text
Checkout API
   -> synchronous validation needing immediate response
   -> commit Order
   -> asynchronous OrderPlaced
       -> Inventory
       -> Payment
       -> Shipping
```

The deciding factor is not “event-driven is always better”. The question is where the business process's consistency boundaries and latency requirements lie.

## 20. Design Process from Event Storming to Production

A practical workflow can follow these steps.

### Step 1: Identify Business Facts

During Event Storming, list business-meaningful events such as `OrderPlaced`, `StockReserved`, `PaymentAuthorized`, `ShipmentCreated`.

### Step 2: Assign Owners

Every fact must have an owning Bounded Context. If two contexts claim ownership over the same state, domain boundaries are blurry.

### Step 3: Define Published Language

Select only the facts that genuinely must cross boundaries and design payloads independent of internal models.

### Step 4: Determine Consistency Requirements

Ask business experts: what must hold true immediately in one transaction, what can settle after a few seconds, and what may require compensation.

### Step 5: Design Failure States

Map both the happy path and branches such as `Rejected`, `Timeout`, `RetryExhausted`, `CompensationNeeded`, and `ManualReviewRequired` if the domain requires them.

### Step 6: Choose Delivery Mechanisms

Only after understanding semantics should you choose outbox, broker, retry policies, partitioning, dead-letter queues, and inbox.

### Step 7: Write Contracts and Compatibility Rules

Define event types, versions, identities, correlation, payloads, and evolution policies.

### Step 8: Test Failures

Inject crashes and timeouts at different points. Check which final state the system reaches, whether any messages are lost, and whether compensation repeats safely.

### Step 9: Observability

Ensure a single `correlationId` can be traced across producer, broker, consumer, and process manager.

### Step 10: Replay Operations

Define who is authorized to replay, from where, whether replay is idempotent, and when to escalate to manual review.

## 21. A Complete Layered View

The entire design can be visualized in layers:

```mermaid
flowchart TB
    A[Domain Model<br/>Aggregate + Domain Event]
    B[Transaction<br/>Aggregate state + Outbox]
    C[Integration Contract<br/>Published Language]
    D[Transport<br/>Broker / Queue]
    E[Consumer Boundary<br/>ACL + Inbox]
    F[Local Domain Model<br/>Command + Aggregate]
    G[Process Manager<br/>Cross-context state]
    H[Recovery<br/>Retry / Compensation / Manual Review]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H --> D
```

Each layer answers a distinct question:

| Layer | Question |
|---|---|
| Domain Model | Which business rule just occurred? |
| Transaction | Was the fact durably stored alongside the change? |
| Integration Contract | What do other contexts need to know? |
| Transport | How could messages be lost, duplicated, or delayed? |
| Consumer Boundary | How is external payload translated into internal model? |
| Local Domain Model | What does the receiving context decide? |
| Process Manager | What state is the cross-context workflow in? |
| Recovery | When the next step fails, retry or compensate? |

If a design cannot answer one of these questions, the corresponding failure mode is usually unmodeled.

## 22. Common Design Mistakes

### Sending Aggregates Over Messages

This couples contracts to internal structure and turns every domain model change into an integration concern. Send business facts and required data instead.

### Publishing Before Commit

Consumers can receive a fact that the producer ultimately rolls back. Use an outbox or a mechanism guaranteeing publication after commit.

### Assuming Exactly-Once

Both publishers and consumers can crash between two operations. Design for idempotency instead of relying on unrealistic assumptions.

### Retrying Business Rejections

`StockReservationRejected` does not magically become `StockReserved` on the tenth retry. Retries fit only when the cause can change or the failure is transient.

### One `FAILED` Column for All Errors

Cannot distinguish transport failures, business rejections, and compensation failures. Model enough states to decide the next action.

### Using Events to Disguise RPC

Consumer receives an event while producer synchronously waits for a response. If the use case requires synchronous request-response, an API is clearer.

### Letting the Process Manager Own All Business Rules

The Process Manager orchestrates. Rules for pricing, inventory, payments, and shipping remain inside their respective contexts. If the Process Manager starts computing prices or enforcing Inventory invariants, boundaries are eroding.

### Having No Terminal State for Failures

Infinite retries can wedge the system. When a failure cannot self-recover, you need a terminal or operational state like `ManualReviewRequired` and a clear handling procedure.

## 23. Integration Event Review Checklist

Before promoting an integration event to production, use this checklist:

- [ ] Event describes a business fact that has occurred.
- [ ] Owning Bounded Context is clearly identified.
- [ ] Payload does not leak internal aggregate structure.
- [ ] Event type uses a stable published language.
- [ ] Stable `eventId` exists for deduplication.
- [ ] `schemaVersion` or equivalent compatibility strategy exists.
- [ ] `correlationId` exists for the business process.
- [ ] Producer durably records publication within the transaction when guaranteed non-loss is needed.
- [ ] Consumers handle duplicates safely.
- [ ] Policy for out-of-order messages is defined.
- [ ] Retries are bounded and distinguish transient errors from business rejections.
- [ ] Contract errors have a quarantine/dead-letter path.
- [ ] Business process has states for timeouts or compensation if needed.
- [ ] Compensation is a new, idempotent business action.
- [ ] Terminal state exists for unrecoverable failures.
- [ ] End-to-end trace exists from first event to last event.
- [ ] Tests cover crashes, duplicates, timeouts, out-of-order delivery, and replays.
- [ ] Operational owners exist for manual review and replay.

## 24. Checklist for Analyzing an Active Failure State

When production reports a checkout in `FAILED`, analyze in this order:

1. Which fact was last committed, and in which context?
2. Was the corresponding event written to the outbox?
3. How many times was the event published?
4. Did the consumer receive `eventId`?
5. Did the consumer fail at transport, contract, or domain decision?
6. If the domain decision was a rejection, which branch must the process take?
7. If prior steps succeeded, is compensation required?
8. Was a compensation command created?
9. Can the compensation be retried safely?
10. Which event is the process waiting for, and does that state have an SLA?
11. If retries are exhausted, what is the terminal state?
12. Does the Correlation ID link the entire message chain?

Asking in this sequence shifts operations from “consumer is erroring” to “which state is the business process in, and what is the next action”.

## Conclusion

Designing integration events in DDD is designing language and consistency boundaries, not merely message formats. The publishing context owns the business fact; the receiving context translates that fact into its own model. Outbox ties publication to the source transaction, inbox and idempotency let consumers survive duplicates, and Process Managers or Sagas model workflows spanning multiple transactions.

The hardest parts appear when failures happen. A good system knows not only whether a message was delivered, but also what the business process is waiting on, why it was rejected, whether it can retry or must compensate, and when human intervention is required. When these states are modeled from the start, eventual consistency becomes an observable, operable property rather than a source of production surprises.
