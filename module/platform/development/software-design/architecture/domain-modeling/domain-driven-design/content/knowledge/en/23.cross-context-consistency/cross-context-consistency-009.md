# Bounding Consistency Commitments and Avoiding the Free Distributed Transaction Assumption

In Domain-Driven Design (DDD), each Bounded Context owns its own model, data, and business rules. When a workflow spans multiple contexts—such as Ordering, Inventory, and Payment—the system must coordinate multiple decisions persisted in different places. A local database transaction can protect changes within one consistency boundary, but it does not automatically turn multiple contexts into a single atomic commit unit.

If a design assumes every cross-context change can commit or roll back simultaneously at zero cost, the system will easily break when networks slow down, services go offline, messages duplicate, or one step succeeds while another fails. Distributed transactions can provide certain guarantees in suitable environments, yet usually entail coordination, locks, timeouts, and operational dependencies. In many DDD systems, a multi-step workflow with eventual consistency, intermediate states, and compensating actions is a more practical choice.

This lesson helps identify consistency boundaries, distinguish local transactions from distributed transactions, choose the appropriate commitment level for each business rule, and design cross-context workflows capable of recovering from failures.

## 1. Why Must Cross-Context Consistency Be Designed?

Suppose a customer places an order. The workflow needs to:

1. Ordering records the order.
2. Inventory reserves product quantities.
3. Payment authorizes payment.
4. Ordering confirms the order once necessary conditions are met.

Each context may own a separate Aggregate and database transaction. When Inventory successfully reserves stock but Payment declines, the system has a valid committed change in Inventory and a failure in Payment. You cannot assume a `rollback()` in Ordering will automatically erase changes already committed in Inventory.

```mermaid
sequenceDiagram
    participant O as Ordering
    participant I as Inventory
    participant P as Payment
    O->>O: Save order PENDING
    O->>I: ReserveInventory
    I->>I: Commit stock reservation
    I-->>O: InventoryReserved
    O->>P: AuthorizePayment
    P->>P: Decline authorization
    P-->>O: PaymentDeclined
    Note over O,I: Stock is reserved; compensating step needed
    O->>I: ReleaseInventory
    I->>I: Commit stock release
    I-->>O: InventoryReleased
```

This is not necessarily a design flaw. It is an inherent characteristic of a multi-step distributed workflow. Good design models intermediate states, failure outcomes, and recovery paths instead of hiding them behind false assumptions of atomicity.

## 2. Consistency Boundaries and Data Ownership

A consistency boundary is the scope within which the system can enforce a set of invariants using a specific consistency mechanism. In DDD, an Aggregate is usually the consistency boundary at the domain model level: the Aggregate Root checks Aggregate invariants before changes are persisted.

At the system level, a bounded context typically owns its data and transactions. Other contexts interact through APIs, commands, events, or defined integration contracts.

Examples:

| Context | Owned Data | Typical Invariants |
|---|---|---|
| Ordering | Orders, order lines, order status | A placed order has at least one valid line; a confirmed order meets confirmation criteria |
| Inventory | Stock and reserved quantities | Never reserve beyond allocatable stock |
| Payment | Transactions and payment status | Never capture beyond authorized amount; a payment request is not executed twice |
| Shipping | Delivery orders and shipping status | Never ship a cancelled order; status transitions follow valid workflow |

Each context is responsible for protecting the invariants of the data it owns. Ordering should not directly update Inventory's stock column or alter Payment's transaction status. Doing so bypasses consistency boundaries and couples two models to each other's schemas.

### 2.1. Not Every Relationship Needs a Shared Transaction

An order can reference `CustomerId` or `Sku` without loading and updating the entire Customer or Catalog Aggregate in the same transaction. Ask which business rules must be enforced immediately, which context owns them, and which data is merely referenced.

If an invariant genuinely requires multiple pieces of data to change atomically, that signals a need to revisit Aggregate boundaries, data ownership, or transaction mechanisms. Do not create oversized transactions simply because an object graph has many relationships.

### 2.2. A Bounded Context Can Contain Multiple Aggregates

Bounded Context and Aggregate are not the same kind of boundary. One context can contain multiple Aggregates with separate transactions. A use case within the same context may still need to coordinate multiple Aggregates; when that happens, decide which rules need immediate consistency and whether a single local transaction can span those changes.

## 3. Distinguishing Consistency Commitment Levels

Not every screen or workflow requires the exact same level of consistency. Identify what the business must guarantee rather than defaulting to "everywhere must see new data immediately."

### 3.1. Strong Consistency Within a Single Transaction

After a transaction commits, reads obeying the datastore's isolation/consistency model observe the committed state according to the guarantees the database provides. Within an Aggregate, this is typically how critical invariants are protected: check conditions, update state, and persist inside one transaction.

For example, `Inventory.reserve()` checks available quantity and increments reserved quantity in the same transaction with concurrency control. Two concurrent requests must not read the same stale available quantity to reserve beyond stock.

Strong consistency does not automatically solve every concurrency issue. Choose the isolation level, optimistic locking, pessimistic locking, or conditional update statements suited to the database and invariant.

### 3.2. Eventual Consistency Across Contexts

Eventual consistency allows replicas or read models to update with latency. If no further changes arrive and messages are processed successfully, all sides converge to a compatible state under the designed workflow.

For instance, after an order is placed, an event can update a read model powering a dashboard. For a brief window, the dashboard shows stale status. That is acceptable if the UI indicates freshness timestamps and does not use the dashboard as an invariant decision source.

Eventual consistency does not mean "allowed to stay wrong forever." The system needs retries, stuck-message detection, error handling, reconciliation, and recovery so workflows converge.

### 3.3. Read-Your-Writes and User Experience

A user who just placed an order typically expects their own screen to reflect the action they just performed. If read models update with latency, several options apply:

- Return the required status and data directly in the command response.
- Display `PENDING` or "Processing" status until the workflow finishes.
- After the command, query the write model or a read source with read-your-writes guarantees when required by the business.
- Attach a version or timestamp so the client knows whether read data is newer than the write result.

Do not force every query to read synchronously across all contexts just to avoid a brief dashboard lag. Distinguish experiences requiring immediate feedback from reports that can update afterward.

### 3.4. Monotonic Reads and Session Data

In systems with multiple replicas, a user might read a newer version and subsequently see an older version if requests hit replicas with different lag. If the experience requires data not to regress to older versions, session affinity, version tokens, or routing to sufficiently fresh replicas may be needed.

This is a read guarantee at the application/infrastructure level. Do not claim the system provides monotonic reads without mechanisms and tests proving it.

## 4. Local Transactions: Protecting What Must Be True Immediately

A local transaction is owned by a single datastore or single transaction manager. It typically wraps loading an Aggregate, checking invariants, mutating state, and persisting data within the same consistency boundary.

Inventory example:

```java
public final class ReserveInventoryHandler {
    private final StockRepository stocks;
    private final UnitOfWork unitOfWork;

    public ReserveInventoryHandler(
            StockRepository stocks,
            UnitOfWork unitOfWork) {
        this.stocks = stocks;
        this.unitOfWork = unitOfWork;
    }

    public void handle(ReserveInventory command) {
        unitOfWork.inTransaction(() -> {
            StockItem stock = stocks.findBySku(command.sku())
                .orElseThrow(() -> new StockItemNotFound(command.sku()));

            InventoryReserved event = stock.reserve(
                command.reservationId(), command.quantity()
            );

            stocks.save(stock);
            // Write event to outbox in the same transaction if external publishing is needed.
            unitOfWork.addOutboxEvent(event);
        });
    }
}
```

This example assumes `UnitOfWork` can persist both the Aggregate and outbox record in the same transaction. Actual implementation depends on the persistence framework. The core point is that the inventory invariant is checked where stock is owned and before the transaction commits.

### 4.1. Concurrency Control Is Part of the Commitment

If two requests simultaneously read `available = 5` and each reserves 4, checking inside Java objects alone is insufficient if both transactions fail to lock or check versions. Mechanisms preventing lost updates or overselling are required.

An optimistic locking strategy using version:

```sql
UPDATE stock_item
SET reserved = reserved + :quantity,
    version = version + 1
WHERE sku = :sku
  AND on_hand - reserved >= :quantity
  AND version = :expectedVersion;
```

If zero rows are updated, either the data changed or available stock is insufficient. The application must reload and decide the outcome; never assume the update succeeded.

## 5. Why Aren't Distributed Transactions Free?

Distributed transactions attempt to coordinate multiple resource managers so a transaction spanning multiple systems shares a common commit/rollback result. A familiar protocol is Two-Phase Commit (2PC), consisting of a prepare phase and a commit phase.

During prepare, the coordinator asks participants to confirm they can commit and hold necessary state. Once all participants are ready, the coordinator decides to commit; if any participant declines, the coordinator can request rollback.

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant O as Ordering DB
    participant I as Inventory DB
    participant P as Payment DB
    C->>O: PREPARE
    C->>I: PREPARE
    C->>P: PREPARE
    O-->>C: READY
    I-->>C: READY
    P-->>C: READY
    C->>O: COMMIT
    C->>I: COMMIT
    C->>P: COMMIT
    O-->>C: COMMITTED
    I-->>C: COMMITTED
    P-->>C: COMMITTED
```

2PC is not free:

- Coordinator and participants must support a compatible protocol.
- Participants may have to hold locks or prepared state while awaiting the decision.
- Network or coordinator failures can leave participants waiting for recovery.
- Extended transactions reduce throughput and increase contention.
- Hard to apply across external providers, payment APIs, or SaaS systems lacking XA/2PC support.
- Operations, observability, and recovery are more complex than local transactions.

2PC can fit in certain controlled systems with supporting resource managers and clear atomicity requirements. Yet do not assume every REST API, message broker, or independent database can join a single distributed transaction.

### 5.1. HTTP Calls Do Not Automatically Join Database Transactions

If a database transaction calls a Payment API and later rolls back, the transaction accepted by the Payment provider is not automatically undone. Similarly, if reserving stock via an API succeeds and Ordering's database fails, stock may remain reserved.

Reversing an external action typically requires a separate compensating command such as `VoidAuthorization` or `ReleaseInventory`. That is a new business action, not a database rollback.

### 5.2. Distributed Transactions Do Not Replace Business Design

Even with 2PC, the system still must define which rules belong to which context, which states are valid, and how timeouts are handled. Transaction protocols do not decide policies like "how long to hold stock" or "what order status applies if payment fails."

## 6. Eventual Consistency Requires Recovery Processes

Without distributed transactions, each context commits its local transaction and emits an event or returns an outcome to the coordinating process. The workflow must tolerate delayed messages, duplicate messages, or temporarily unavailable consumers.

Commonly needed components:

- **Transactional Outbox:** persist events in the same transaction as source data changes.
- **Publisher:** send outbox records to the broker and mark delivery status under retry mechanisms.
- **Inbox/Deduplication:** consumers record processed messages to avoid repeating effects.
- **Idempotent handlers:** handle the same command/event multiple times without unintended extra side effects.
- **Retry policies:** retry transient errors with bounds, backoff, and deadlines.
- **Dead-letter/Failure queues:** hold messages that cannot be processed automatically for investigation.
- **Reconciliation:** compare states across contexts when errors or discrepancies occur.

```mermaid
flowchart LR
    A[Local Aggregate change] --> B[Local DB transaction]
    B --> C[(Business data + Outbox)]
    C --> D[Outbox Publisher]
    D --> E[Message Broker]
    E --> F[Consumer / Inbox]
    F --> G[Idempotent local handler]
    G --> H[(Downstream data)]
    F -->|Transient error| I[Retry with backoff]
    I --> F
    F -->|Permanent error| J[Dead-letter + alert]
```

Eventual consistency demands operational design. If messages stay stuck forever without alerts or reconciliation, the system has no practical convergence guarantee.

## 7. Saga: Coordinating Multiple Local Transactions

A Saga is a workflow composed of multiple local transactions, where each step performs a change in its data-owning context. When a step succeeds, the saga advances to the next step. When a step fails after prior steps committed, the saga can run compensations to reduce or offset business effects.

Order workflow example:

| Step | Context | Command | Outcome/Event |
|---|---|---|---|
| 1 | Ordering | `PlaceOrder` | `OrderPlaced`, status `PENDING` |
| 2 | Inventory | `ReserveInventory` | `InventoryReserved` or `InventoryReservationRejected` |
| 3 | Payment | `AuthorizePayment` | `PaymentAuthorized` or `PaymentDeclined` |
| 4 | Ordering | `ConfirmOrder` | `OrderConfirmed` when criteria met |
| Compensation | Inventory | `ReleaseInventory` | `InventoryReleased` if payment fails after reservation |
| Compensation | Payment | `VoidAuthorization` or `RefundPayment` | Compensation outcome per actual payment state |

A Saga does not have to run strictly linearly. A process manager can listen to events, persist workflow state, and emit the next command. For straightforward flows, an active orchestrator coordinates; for event-centric flows, policies can react to events. Either way, invariant ownership stays within each context.

### 7.1. Orchestration and Choreography

**Orchestration:** a process manager coordinates the next step based on received outcomes. This makes workflow state and error paths easy to see, suiting workflows with many branches or timeouts.

**Choreography:** contexts react to each other's events without a central coordinator. This reduces coupling to a process manager, though overall flow becomes hard to follow when many consumers emit events.

Neither option is universally better. When workflows involve many branches, deadlines, retries, compensations, or status-tracking needs, orchestration is usually easier to operate. When flows are short and reactive relationships are clear, choreography can be simpler.

### 7.2. Compensation Is a New Business Action

Rollback restores uncommitted transactions. Compensation is a new command aimed at offsetting a committed change. For instance, `ReleaseInventory` frees reserved stock; it does not erase history that stock was ever held.

Compensation can fail, arrive late, or need retries. Thus, sagas need states such as `COMPENSATION_PENDING`, `COMPENSATION_FAILED`, and manual intervention mechanisms if self-recovery fails.

### 7.3. Not Every Action Can Be Fully Compensated

Sending emails, shipping goods, or notifying partners may not be recallable. For irreversible actions, sequence steps carefully, defer execution until preconditions are met, or use a meaningful business corrective action instead of assuming rollback is possible.

## 8. Modeling Intermediate States Honestly

If a workflow takes time to finish, status must reflect that reality. Do not assign `CONFIRMED` as soon as a reservation request is sent or a payment request is submitted.

A simple lifecycle might look like:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING: PlaceOrder
    PENDING --> CONFIRMED: InventoryReserved + PaymentAuthorized
    PENDING --> REJECTED: InventoryRejected
    PENDING --> CANCELLATION_PENDING: PaymentDeclined
    CANCELLATION_PENDING --> CANCELLED: CompensationCompleted
    CANCELLATION_PENDING --> MANUAL_REVIEW: CompensationFailed
    CONFIRMED --> DISPATCHED: ShipmentDispatched
    REJECTED --> [*]
    CANCELLED --> [*]
```

This is an illustrative example; real states must reflect cancellation, payment, reservation, and shipping policies. Some systems distinguish `PAYMENT_PENDING`, `INVENTORY_PENDING`, or `PARTIALLY_RESERVED` so operators know precisely where the workflow sits.

### 8.1. Set Deadlines on Waiting States

`PENDING` states should not exist indefinitely. Define:

- Maximum wait time for reservation or payment.
- What happens upon expiration.
- Who emits timeout or compensation commands.
- How to avoid handling timeouts simultaneously with late-arriving success outcomes.
- How to reconcile when uncertain whether the external party processed the command.

A timeout does not prove an operation failed. A request may have been processed upstream while the response was lost. Before resending a mutating command, use an idempotency key or query status by reference to avoid duplicate side effects.

### 8.2. Unknown Outcomes

Suppose Ordering sends `AuthorizePayment`, Payment processes and commits, and the connection drops before the response returns. Ordering does not know whether payment was authorized. Do not jump to concluding failure and send a new command with a different ID.

Use a stable `paymentRequestId`, enabling status queries or retries with the same idempotency key. Only once a verified outcome is known does the process manager decide the next step.

## 9. Idempotency, Duplicates, and Message Ordering

Brokers can deliver a message multiple times. Consumers must be designed so repeated processing does not create unintended multiple changes.

An idempotent handler can:

- Use `eventId` or `commandId` as a unique key.
- Persist processed messages in an Inbox in the same transaction as local changes.
- Use `reservationId` to ensure the same stock-hold request creates only one reservation.
- Check current state before applying a state transition.
- Return the previous result when receiving the same request idempotency key.

Example inbox table:

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
```

The consumer can begin a transaction, insert `message_id`, apply local changes, and commit together. If the primary key already exists, the message was already processed and must not be applied again. How insert conflicts are handled depends on the database and must avoid letting duplicate errors drop other valid messages.

### 9.1. Idempotency Does Not Solve All Ordering Issues

Two distinct events can arrive out of order. For example, `InventoryReserved` may arrive after `InventoryReleased` due to retries or multiple partitions. Consumers need versions, sequences, or state transition rules to detect stale events.

Events can include `aggregateVersion` or sequence numbers. Consumers compare versions against processed state and reject or isolate stale events per policy. Do not rely purely on wall-clock time because clocks across systems can skew.

## 10. Choosing Consistency Levels by Business Requirement

Do not choose eventual consistency merely because it is easy to implement, nor force strong consistency on all data just to keep every screen live. Evaluate the consequences if data is temporarily out of sync.

| Data/Rule | Typically Appropriate Commitment | Reason |
|---|---|---|
| Reserved inventory quantity | Consistent within Inventory transaction | Prevents reserving beyond available stock |
| Payment status and captured amount | Consistent within Payment | Prevents incorrect/duplicate charges or refunds |
| Order eligible for confirmation | Ordering checks verified results before committing `CONFIRMED` | Order status must reflect business conditions |
| Revenue dashboard | Eventual consistency usually acceptable | Reports can tolerate brief lag |
| Confirmation email | Asynchronous processing after order confirmation | Email sending need not sit inside order creation transaction |
| Analytics counters | Eventual consistency | Can update gradually and reconcile |
| Sensitive access permissions | Checked at authoritative operation time | Cannot rely on stale projections to grant access |

Selections in this table are guidance. Final decisions depend on risk, SLAs, regulatory requirements, datastore capabilities, and user expectations.

## 11. Do Not Use Lagging Read Models for Write Decisions

Read models are typically optimized for queries and may update asynchronously. They fit display, search, or aggregation. However, if a read model lags, it may fail to reflect the latest state where invariants are owned.

For example, a screen shows 3 items left. Another request just reserved 2 items, yet the projection has not updated. If the next command relies on the number 3 to reserve another 3, Inventory could oversell.

The query side can display estimates or recent figures. Write decisions must be re-checked inside the data-owning context using appropriate transactions and concurrency control.

## 12. Reconciliation and Operating Eventual Consistency

Eventual consistency requires discrepancy detection. Beyond retries, systems should have reconciliation jobs or operational processes comparing states across contexts.

Order reconciliation examples:

- An order in Ordering has been `PENDING` past its deadline.
- Inventory holds a matching reservation, yet Payment has no transaction.
- Payment authorized, yet Ordering never recorded `PaymentAuthorized`.
- A reservation expired, yet Ordering is still waiting.

A reconciliation process can query by `orderId`, `reservationId`, and `paymentRequestId`, then:

- Re-emit events or request state sync once the outcome is clear.
- Emit compensating commands if policy permits and actual state confirms compensation is needed.
- Route ambiguous cases to a manual review queue.
- Record an audit trail explaining why state was repaired.

Do not auto-"fix" discrepancies by overwriting another context's data. Each context remains the owner of its data; reconciliation should ask the owning context to act via defined contracts.

## 13. Observing Distributed Workflows

Operating a cross-context workflow requires end-to-end visibility:

- `correlationId` to group activities of the same use case.
- `causationId` to know which message triggered the current message.
- `orderId`, `reservationId`, `paymentRequestId` as business identifiers.
- Event type, schema version, and aggregate version.
- Timestamps for creation, publish, receipt, processing start, and completion.
- Retry counts, queue residence time, and last error.
- Saga/process manager status and per-step deadlines.

Useful metrics include overdue `PENDING` workflows, oldest message age, retry rates, dead-letter counts, failed compensation rates, and read-model update lag. Logs should not contain sensitive payment details or personal data beyond permitted needs.

## 14. Common Mistakes

- **Assuming multiple databases share one transaction:** APIs or message brokers do not automatically join a database transaction.
- **Holding transactions open while calling multiple external services:** keeping locks during network waits hurts throughput and raises timeout risks.
- **Using distributed transactions for every use case:** coordination and operational costs can outweigh benefits.
- **Using eventual consistency for mandatory invariants:** invalid states can exist and cause harm before being repaired.
- **Treating timeouts as definite failures:** upstream may have committed even if the response was lost.
- **Lacking intermediate states:** system reports `CONFIRMED` when the workflow has not finished.
- **Sagas without compensation or timeouts:** workflows can stall indefinitely after a committed step.
- **Assuming compensation is rollback:** compensation is a new business action and can fail.
- **Non-idempotent consumers:** duplicate messages create duplicate reservations, charges, or notifications.
- **Failing to control order/versions:** stale events overwrite newer state.
- **Using lagging read models for write decisions:** decisions are based on outdated data.
- **No reconciliation:** discrepancies or stuck messages persist unnoticed.
- **Not tracking correlation:** hard to trace a workflow across contexts.
- **Applying one consistency SLA to all data:** raises costs where unneeded and leaves critical spots unprotected.

## 15. Cross-Context Consistency Design Process

When designing a use case spanning multiple contexts, follow these steps:

1. **List invariants:** what must never be violated, and who owns each rule?
2. **Identify consistency boundaries:** which Aggregates and transactions protect local invariants?
3. **Separate immediate conditions from post-commit work:** what must hold before returning success, and what can complete afterward?
4. **Choose query consistency levels:** strong, read-your-writes, or eventual consistency based on screen needs.
5. **Design intermediate states:** pending, rejected, compensation pending, and manual review if needed.
6. **Choose coordination mechanisms:** events, outbox, saga/process manager, or distributed transactions when genuinely appropriate.
7. **Design idempotency and ordering:** define IDs, versions, and duplicate-prevention strategies.
8. **Define timeouts and unknown outcomes:** do not treat timeouts as proof of failure; provide safe lookups or retries.
9. **Design compensation:** specify compensating actions and cases needing manual intervention.
10. **Design reconciliation and observability:** monitor overdue workflows, discrepancies, retries, and dead-letters.
11. **Test failures:** simulate dropped connections, duplicates, delays, out-of-order messages, and process restarts.

```mermaid
flowchart TD
    A[Cross-context use case] --> B[List invariants and owners]
    B --> C[Identify Aggregates / local transactions]
    C --> D{Need atomicity across resources?}
    D -->|Yes, infra supports| E[Evaluate distributed transaction and cost]
    D -->|No or infeasible| F[Design local transactions + saga]
    E --> G[Define failure/recovery]
    F --> H[Define pending, timeout, compensation]
    H --> I[Outbox, inbox, idempotency, retry]
    G --> J[Reconciliation and observability]
    I --> J
    J --> K[Test failures and confirm SLAs]
```

## 16. Checklist

Before finalizing a cross-context consistency design, check:

- [ ] Each invariant has a clear owning context or Aggregate.
- [ ] Mandatory invariants are enforced prior to commit within the proper consistency boundary.
- [ ] No direct updates are made to data owned by another context.
- [ ] Local transactions are short-lived and avoid holding locks across network waits where avoidable.
- [ ] Consistency guarantees of each read model and screen are explicitly documented.
- [ ] Pending states accurately represent incomplete workflows.
- [ ] Distributed transactions are chosen only when participants support them and benefits outweigh costs.
- [ ] Sagas model timeouts, retries, and compensation.
- [ ] Timeouts/unknown outcomes have lookup or idempotency-key retry mechanisms.
- [ ] Outbox/inbox or equivalent mechanisms protect message exchange.
- [ ] Consumers handle duplicates and out-of-order delivery via versions/sequences.
- [ ] Reconciliation exists for overdue workflows or discrepancies.
- [ ] Correlation IDs, metrics, logs, and operational alerts are in place.
- [ ] Disconnections, restarts, delayed/duplicate messages, and compensation failures have been tested.

## 17. Self-Check Questions

1. What is a consistency boundary, and which invariants does an Aggregate protect?
2. Why can't a local transaction automatically roll back changes already committed in another context?
3. What types of data suit strong consistency vs. eventual consistency?
4. What user expectations does read-your-writes address?
5. What operational costs and limitations accompany 2PC?
6. Why don't HTTP calls automatically participate in database transactions?
7. How does a Saga differ from a distributed transaction in commit and recovery?
8. How does compensation differ from rollback, and why can compensation fail?
9. How should timeouts be handled when you do not know whether upstream committed?
10. Why do consumers need idempotency and event ordering control?
11. When should you use an eventually consistent read model vs. re-checking in the write model?
12. How do reconciliation and observability help a system converge?

## Conclusion

Cross-context consistency must be designed around data ownership, invariants, and the business consequences of latency. Aggregates and local transactions protect conditions that must hold immediately within a consistency boundary. Events, outboxes, and sagas coordinate steps across multiple contexts when the business tolerates intermediate states. Distributed transactions can fit in certain environments, yet carry costs in protocol support, locking, availability, and operations.

Identify what must hold before commit, what can finish progressively, and which status users should see. Model pending states, timeouts, unknown outcomes, retries, idempotency, compensation, and reconciliation from the start. When consistency commitments are stated clearly, the system can recover from failures without assuming a free distributed transaction.
