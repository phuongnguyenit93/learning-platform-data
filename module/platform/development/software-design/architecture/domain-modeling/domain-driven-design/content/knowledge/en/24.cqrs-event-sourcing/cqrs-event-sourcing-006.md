# Role of Aggregates, Event Versioning, and State Snapshots

In Domain-Driven Design (DDD), an Aggregate is the consistency boundary of a cluster of domain objects. The Aggregate Root receives commands, checks invariants, and decides which behaviors are allowed to occur. When combined with Event Sourcing, the Aggregate's current state is reconstructed from the sequence of recorded events instead of storing only a single latest-state snapshot.

For this approach to operate safely, three closely related concerns must be managed: which Aggregate owns an event stream, which version protects ordering and concurrent updates, and how snapshots are used to reduce state-restoration cost. You must distinguish the version of an event's position in a stream from the schema version of its payload; these two concepts solve different problems.

This lesson covers the role of Aggregates in CQRS and Event Sourcing, how to process commands and append events with optimistic concurrency, how to replay to restore state, how to design snapshots, and how to evolve event schemas while keeping history readable.

## 1. Aggregates Are the Business Decision Boundary

An Aggregate is a cluster of Entities and Value Objects treated as a single consistency unit. The Aggregate Root is the sole object external code uses to request state changes on that cluster. It is responsible for protecting the Aggregate's invariants.

For example, the `Order` Aggregate may contain:

- `OrderId` to identify the order.
- Order statuses such as `DRAFT`, `PLACED`, `CONFIRMED`.
- Order lines `OrderLine`.
- Total amount and delivery information.
- Rules forbidding placing an empty order, forbidding editing a confirmed order, and forbidding line quantities less than or equal to 0.

When a `PlaceOrder` command arrives, the Aggregate Root checks the status and order lines before deciding whether the order can be placed. The Application Service orchestrates the use case, while the Aggregate decides valid business changes.

```mermaid
flowchart TD
    A[Command: PlaceOrder] --> B[Application Handler]
    B --> C[Load Order Aggregate]
    C --> D[Order Root checks invariants]
    D --> E{Is valid?}
    E -->|No| F[Reject command]
    E -->|Yes| G[Decide OrderPlaced]
    G --> H[Append event to Order stream]
```

### 1.1. Why Does Event Sourcing Still Need Aggregates?

Event Sourcing does not eliminate the domain model or invariants. It changes how state is persisted and how changes are recorded. Aggregates still need to:

- Receive commands and inspect current state.
- Protect invariants before events are appended.
- Decide which events express the business fact that just occurred.
- Keep state-transition logic consistent when replaying history.

Do not let a controller or event store decide on its own whether a command is valid. The event store is responsible for storing events per stream and enforcing version checks; it does not replace the Aggregate's business logic.

### 1.2. One Aggregate Root Typically Corresponds to One Event Stream

In common Event Sourcing designs, each Aggregate Root has a stream identified by Aggregate type and ID, such as `Order-ORD-1001`. The stream contains events in the order recorded for that Aggregate.

```text
Order-ORD-1001
  revision 0: OrderCreated
  revision 1: OrderLineAdded
  revision 2: OrderLineAdded
  revision 3: OrderPlaced
  revision 4: OrderConfirmed
```

Events in the stream show the change history of one Aggregate. A stream is not a global log guaranteeing business order across all Aggregates. If a workflow involves Order, Inventory, and Payment, each Aggregate can have its own stream; coordinating across them requires events, process managers, or sagas.

## 2. Distinguishing CQRS and Event Sourcing

CQRS (Command Query Responsibility Segregation) separates the change-handling model (commands) from the read model (queries). Event Sourcing persists state-change events as the primary data source to reconstruct state.

The two concepts can be combined, yet they are not synonymous:

| Criterion | CQRS | Event Sourcing |
|---|---|---|
| Core idea | Separate write and read responsibilities | Persist change history as immutable events |
| Write model | Handles commands and protects invariants | Aggregate decides events to append |
| Read model | Can use separate tables, views, or projections | Usually builds projections from event streams |
| Primary data source | Can be current-state tables | Event stream is the source of truth |
| Must go together? | No | No |

You can use CQRS with a standard relational database: commands update Aggregates, queries read projections. You can also use Event Sourcing with only a few direct queries from reconstructed state. When combining both, the event stream is the write source and read models are built from events.

### 2.1. Event Sourcing Is Not Merely Emitting Notification Events

A CRUD application can update the `orders` table and emit `OrderUpdated` over a message broker. If the message only serves notifications and the current table remains the primary data source, that is not full Event Sourcing.

In Event Sourcing, the event stream stores business events as the basis for reconstructing state. If projections or read tables are lost, the system can rebuild them from event history (within retention limits and stored data). A message broker can transport events, yet a broker is not automatically an event store.

### 2.2. Event Stores Differ from Message Brokers

An event store typically requires capabilities such as:

- Appending events to a stream.
- Reading events by stream and in order.
- Checking expected revision to prevent conflicting concurrent writes.
- Storing metadata, event IDs, event types, and schema versions.
- Providing subscriptions or event-emitting mechanisms for projections.
- Durable persistence and support for history recovery.

Message brokers focus on transporting messages to consumers, supporting delivery, partitioning, retries, or configured retention. A broker can participate in an Event Sourcing architecture, yet not every broker provides event-store semantics such as per-stream append with expected revision.

## 3. Aggregates Decide Events; They Do Not Receive Events as Commands

Commands express requests to be evaluated, such as `AddOrderLine` or `PlaceOrder`. Events express facts that have occurred, such as `OrderLineAdded` or `OrderPlaced`.

Processing flow:

1. The Application Handler receives a command.
2. Repository/Event Store loads the Aggregate's stream.
3. The Aggregate is reconstructed from a snapshot (if any) and subsequent events.
4. The Aggregate evaluates the command against current state.
5. The Aggregate returns one or more decided events.
6. The Event Store appends events with expected revision.
7. Projections and consumers update after the events are persisted successfully.

Command and event examples:

| Command (intent) | Event (fact that occurred) |
|---|---|
| `CreateOrder` | `OrderCreated` |
| `AddOrderLine` | `OrderLineAdded` |
| `ChangeOrderQuantity` | `OrderLineQuantityChanged` |
| `PlaceOrder` | `OrderPlaced` |
| `ConfirmOrder` | `OrderConfirmed` |
| `CancelOrder` | `OrderCancelled` |

Do not name an event `ConfirmOrder` because that is a request. `OrderConfirmed` is only recorded once the Aggregate has accepted the request and business conditions are satisfied.

## 4. Event Streams and Aggregate Versions

Each event in a stream typically has an increasing position or revision. The revision indicates where the event sits in the Aggregate's history. When a stream is newly created, a system may adopt `0` or `1` as the first revision; consistency across the entire event store is what matters.

Example:

| Revision | Event | Meaning |
|---:|---|---|
| 0 | `OrderCreated` | Create order |
| 1 | `OrderLineAdded` | Add first order line |
| 2 | `OrderLineAdded` | Add second order line |
| 3 | `OrderPlaced` | Place order |
| 4 | `OrderConfirmed` | Confirm order |

The Aggregate can retain `version` equal to the last applied revision. When appending, the caller passes `expectedRevision` so the Event Store confirms the stream has not changed since the Aggregate was loaded.

### 4.1. Optimistic Concurrency via Expected Revision

Suppose two requests both load `Order-ORD-1001` at revision 3. Request A decides `OrderConfirmed`; request B decides `OrderCancelled`. If both append without checking version, the stream could contain conflicting events in a business-unexpected order.

With optimistic concurrency:

- A appends with `expectedRevision = 3` and succeeds, moving the stream to revision 4.
- B also appends with `expectedRevision = 3`, yet the Event Store detects the stream is already at revision 4 and rejects it.
- B must reload the Aggregate, re-evaluate the command against the new state, and decide to reject or emit another event.

```mermaid
sequenceDiagram
    participant A as Command A
    participant B as Command B
    participant E as Event Store
    A->>E: Load stream revision 3
    B->>E: Load stream revision 3
    A->>E: Append expected=3
    E-->>A: Success, revision 4
    B->>E: Append expected=3
    E-->>B: Concurrency conflict
    B->>E: Reload revision 4
    B->>B: Re-evaluate command
```

Optimistic concurrency is not just a technique to avoid overwrites. It helps protect invariants when multiple commands compete to change the same Aggregate.

### 4.2. Do Not Blindly Retry Every Conflict

When encountering a conflict, you can reload and re-evaluate the command if the command still makes sense. However, not every command should be retried unconditionally. For instance, `CancelOrder` may no longer be valid after the order has been handed over. The Aggregate must re-decide based on the new state.

For commands causing external effects such as charging payment or sending a request to a supplier, an idempotency key is required to prevent duplicate execution when the caller does not know whether the prior append succeeded.

## 5. Distinguishing Types of Versions

In CQRS and Event Sourcing, the word "version" can refer to several different things. Do not reuse a single field without clearly specifying its meaning.

| Version Type | Meaning | Used to Solve |
|---|---|---|
| Stream revision / Aggregate version | Position of an event in a stream or how far the Aggregate state has applied | Ordering, expected revision, and optimistic concurrency |
| Event schema version | Structural version of an event type's payload | Reading old events when schemas change |
| Snapshot revision | Last revision included in a snapshot | Knowing from which position to replay |
| Snapshot schema version | Structural version of a snapshot | Transforming snapshots when format changes |
| Projection checkpoint | Event position processed up to by a read model | Tracking projection progress and resuming |

For example, `OrderConfirmed` can have `schemaVersion = 2` while being recorded at `streamRevision = 17`. Number 2 describes the payload structure; number 17 describes the event's position in the order's history. They cannot substitute for each other.

### 5.1. Event Envelope

A stored event typically has a payload and metadata. Metadata helps identify, order, trace, and interpret schemas:

```json
{
  "eventId": "8b1d...",
  "aggregateType": "Order",
  "aggregateId": "ORD-1001",
  "streamRevision": 17,
  "eventType": "OrderConfirmed",
  "schemaVersion": 2,
  "occurredAt": "2026-11-18T10:15:30Z",
  "correlationId": "checkout-781",
  "causationId": "command-992",
  "payload": {
    "confirmedAt": "2026-11-18T10:15:30Z",
    "confirmationReference": "CNF-42"
  }
}
```

This is an illustrative envelope. Event stores may store metadata separately from payloads, use binary formats, or use a schema registry. Do not put unnecessary sensitive information into events because events are typically kept for a long time and may be replayed or supplied to multiple consumers.

## 6. Reconstructing Aggregates via Replay

Replay is the process of rebuilding Aggregate state by applying recorded events in exact order. Each event describes a change; the event-application function updates internal state.

Example:

```java
final class Order {
    private final OrderId id;
    private OrderStatus status;
    private final List<OrderLine> lines = new ArrayList<>();
    private long version = -1;

    private Order(OrderId id) {
        this.id = id;
        this.status = OrderStatus.DRAFT;
    }

    static Order rehydrate(OrderId id, List<StoredEvent> history) {
        Order order = new Order(id);
        for (StoredEvent stored : history) {
            order.apply(stored.event());
            order.version = stored.streamRevision();
        }
        return order;
    }

    private void apply(DomainEvent event) {
        switch (event) {
            case OrderCreated e -> status = OrderStatus.DRAFT;
            case OrderLineAdded e -> lines.add(e.line());
            case OrderPlaced e -> status = OrderStatus.PLACED;
            case OrderConfirmed e -> status = OrderStatus.CONFIRMED;
            case OrderCancelled e -> status = OrderStatus.CANCELLED;
        }
    }

    long version() {
        return version;
    }
}
```

This snippet illustrates replay; types such as `OrderId`, `StoredEvent`, `DomainEvent`, and event records must be defined in the application. On Java versions that do not yet support pattern matching in switch as shown, `instanceof` or an equivalent dispatcher can be used.

### 6.1. `decide` and `apply` Have Different Responsibilities

A clean organization separates two operations:

- `decide(command)`: reads current state, checks invariants, and creates a list of events if the command is valid.
- `apply(event)`: applies an already-accepted event to update internal state.

`decide` answers "what is allowed to happen?". `apply` answers "how does this event change state?". When replaying history, the system only calls `apply`, without re-running command validation or calling external services.

### 6.2. Replay Requires Determinism

When applying the same sequence of events in the same order, the Aggregate must produce the exact same state. Therefore, `apply` logic should not:

- Call external APIs or query current data from another context.
- Use `Instant.now()` to recompute historical values.
- Generate random numbers or new IDs.
- Depend on current configuration if that configuration can change replay outcomes.
- Send emails, charge payments, or execute side effects.

If a decision at the time it occurred depended on an exchange rate, tax, product name, or policy in effect then, record the necessary data or result inside the event. Replay must reproduce the decision that happened, not recalculate it using current data.

### 6.3. Events Are Facts, Not Commands

The `OrderLineAdded` event should contain enough data to restore the added line, such as SKU, name, and unit price finalized at that moment. During replay, the system must not call Catalog to fetch the current price and replace the historical price.

Similarly, `PaymentAuthorized` records the verified result from Payment. Replay must not call the Payment API again.

## 7. What Is a Snapshot and What Problem Does It Solve?

When an Aggregate has thousands or millions of events, loading the entire stream and replaying from the beginning on every command can cost substantial time and resources. A snapshot persists the Aggregate's state at a specific revision so subsequent restorations do not have to re-apply the entire history.

Example:

```text
Event stream Order-ORD-1001:
  revision 0 ... 99    -> already included in snapshot
  revision 100 ... 124 -> must be replayed after snapshot

Snapshot:
  aggregateId = ORD-1001
  streamRevision = 99
  state = Order state after applying up to revision 99
```

When loading the Aggregate:

1. Find the latest valid snapshot for the Aggregate.
2. Restore state from the snapshot.
3. Read events with revisions greater than `snapshotRevision`.
4. Apply the remaining events in order.
5. Set Aggregate version to the last applied revision.

```mermaid
flowchart LR
    A[Load Aggregate] --> B[Read latest snapshot]
    B --> C[Restore state at revision R]
    C --> D[Read events where revision > R]
    D --> E[Replay in order]
    E --> F[Aggregate at current revision]
```

### 7.1. Snapshots Are Optimizations, Not Sources of Truth

The event stream remains the authoritative history. A snapshot is a checkpoint that can be regenerated from the stream. If a snapshot is corrupted, incompatible, or lost, the system can discard it and replay from an older snapshot or from the beginning.

Do not delete old events just because a snapshot exists, unless the system has a dedicated retention policy that has been carefully evaluated. Deleting history can destroy auditability, projection replay, or compliance with business/legal obligations.

### 7.2. Snapshots Must Explicitly Record Included Revision

A snapshot must store at least:

- Aggregate type and Aggregate ID.
- Last revision included in the snapshot.
- Serialized state.
- Snapshot schema version.
- Creation timestamp and metadata needed for verification.

If a snapshot records the wrong revision, the system may miss events during replay or apply events twice. For instance, if the snapshot already contains state up to revision 50 yet metadata says 49, replaying revision 50 again can double-increment quantities.

### 7.3. Snapshots Must Be Consistent with the Stream

A snapshot must accurately reflect the state after applying all events up to the revision recorded in the snapshot. Snapshots can be created while reading a stream, or from an Aggregate replayed up to a specific revision. If the stream continues receiving events while a snapshot is being created, save an explicit checkpoint and never tag the snapshot with a revision newer than its actual state.

Snapshotting does not need to block new event appends. It only needs to capture a valid state at a specific revision. Events after that revision will be replayed on load.

## 8. When Should Snapshots Be Created?

Do not snapshot after every single event if serialization and write costs exceed replay cost. Neither should you wait until a stream grows to millions of events before evaluating performance.

Some signals:

- Aggregate load time grows with stream length.
- Number of events to replay exceeds a configured threshold.
- Commands have tight latency requirements and frequently load long-lived Aggregates.
- Replay CPU and I/O account for a significant share of load.
- Some Aggregates have unusually long histories compared to the rest.

The strategy can be based on event count, replay duration, stream size, or a combination. For example, snapshotting every 500 events is a starting threshold for measurement, not the right number for every system.

### 8.1. Periodic or Threshold-Based Snapshots?

| Strategy | Advantage | Limitation |
|---|---|---|
| Every N events | Easy to predict maximum events to replay | Low-activity Aggregates may still generate unnecessary snapshots |
| Time-based | Easy to schedule and operate | Streams can grow rapidly between two snapshots |
| By replay duration | Aligns closely with latency targets | Requires measurement and can fluctuate with load |
| By stream size | Controls storage and read cost | Size does not always reflect replay complexity |

Measure load latency, replayed event count, snapshot size, snapshot creation time, and error rate before picking a threshold.

## 9. Snapshots Are Not Read Models

Both snapshots and read models can be data built from events, yet they serve different goals.

| Criterion | Snapshot | Read Model / Projection |
|---|---|---|
| Goal | Speed up restoring a single Aggregate | Answer queries and display UI |
| Shape | State sufficient to continue the Aggregate | Data organized by screen/question |
| Scope | Usually one Aggregate stream | Can aggregate multiple Aggregates |
| Updates | Checkpoint at a specific revision | Processes events by projection checkpoint |
| Rebuildable from events? | Yes | Yes, if history and projection logic remain sufficient |
| Used to check commands instead of Aggregate? | Snapshot is the Aggregate's restoration point, followed by replaying the rest | No; read models can lag and do not protect invariants |

For example, an `Order` snapshot holds order lines, status, and totals needed to keep handling commands. An `OrderListItem` read model holds only order code, customer name, total, and status for rendering a list. Do not use `OrderListItem` as an Aggregate snapshot because it lacks the state required to protect invariants.

## 10. Event Schema Versioning and History Evolution

Over time, the domain model changes. An older event may lack a field required by new code, or a field may change type. You cannot assume every event in history has the same structure as the current code version.

Old event example:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "payload": {
    "orderId": "ORD-1001",
    "total": 129900
  }
}
```

A newer version needs to store both currency and precise amount:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "payload": {
    "orderId": "ORD-1001",
    "totalAmount": "129900.00",
    "currencyCode": "VND"
  }
}
```

Event schema version is the version of payload structure and meaning. It is not stream revision. A single stream can contain revision 0 at schema version 1, revision 1 at schema version 2, and revision 2 at schema version 2.

### 10.1. Upcasters

An upcaster transforms event payloads from older schemas into the representation current code understands during reading. For instance, an upcaster can convert `total` to `totalAmount` and supply `currencyCode` according to verified rules.

```java
public interface EventUpcaster {
    boolean supports(String eventType, int schemaVersion);

    UpcastedEvent upcast(StoredEvent event);
}
```

Upcasters should be deterministic, testable, and leave the original stored event untouched. If missing data cannot be inferred safely, do not fill in guessed values. Establish a clear migration policy or historical-event handling approach.

### 10.2. Event Evolution Strategies

- **Tolerant reader:** consumers ignore unused fields and accept additional fields when safe.
- **Upcasting:** convert old payloads to the new internal schema on read.
- **Event type versioning:** create a new event name when semantics change significantly, e.g., `OrderPlacedV2`.
- **In-place migration:** transform historical event data via a controlled, audited, backed-up migration process; since this alters stored history, it requires special care.
- **Dual handling:** support old and new schemas in parallel during a transition period.

There is no single strategy for all systems. If only adding an optional field, tolerant reader may suffice. If event meaning changes, renaming or explicitly versioning the event is usually safer than pretending old and new payloads share the same semantics.

### 10.3. Do Not Change the Meaning of Old Events

Events are facts that occurred. If `OrderPlaced` in the past meant an order placed under an old policy, do not alter its interpretation to carry the meaning of the current policy. If the business needs to record a new fact, create a new event or an approved, auditable migration.

## 11. Projections and Checkpoints in CQRS

Projections read event streams and build read models. A projection can update an order list table, revenue dashboard, or customer report.

A projection usually needs to store a checkpoint to know how far it has processed. When a consumer stops partway through, it can resume from the checkpoint after safely handling unfinished events.

```mermaid
flowchart TD
    A[(Event Store)] --> B[Projection Worker]
    B --> C{Event already processed?}
    C -->|No| D[Apply to Read Model]
    D --> E[Commit Read Model + Checkpoint]
    E --> B
    C -->|Yes| F[Skip duplicate]
    F --> B
    E --> G[(Query Database)]
```

### 11.1. Projections Need Idempotency

If a worker updates the read model and then stops before saving the checkpoint, the event may be processed again. Design projection and checkpoint updates in the same transaction when using the same datastore, or use event ID/version for deduplication.

### 11.2. Projections Can Be Rebuilt

If a read model is corrupted or changes structure, a new projection can be built from event history. Establish a rebuild process that avoids disrupting queries for too long, such as building a new table and switching traffic once the checkpoint catches up.

### 11.3. Snapshots Do Not Replace Projection Checkpoints

A snapshot records the Aggregate revision already included in the Aggregate's state. A projection checkpoint records the position processed by a read model. They belong to two different processes and should not share a version field.

## 12. Example Flow of Command, Append, and Replay

An event-sourced command handler can be expressed in pseudo-Java as follows:

```java
public final class PlaceOrderHandler {
    private final OrderRepository orders;
    private final EventStore eventStore;

    public void handle(PlaceOrder command) {
        Order order = orders.load(command.orderId());

        // The Aggregate decides events based on replayed state.
        List<DomainEvent> newEvents = order.decide(command);

        // Append must check expected revision atomically.
        eventStore.append(
            order.id(),
            order.version(),
            newEvents
        );
    }
}
```

Here, `OrderRepository.load()` reads the snapshot and event stream to construct the Aggregate. `decide()` checks invariants without persisting data yet. `append()` persists events if the stream is still at the version the Aggregate read. If the version has changed, the event store returns a concurrency conflict and the handler must reload and re-evaluate the command.

### 12.1. Event Store Append with Expected Revision

```java
public interface EventStore {
    List<StoredEvent> readStream(AggregateId id, long afterRevision);

    AppendResult append(
        AggregateId id,
        long expectedRevision,
        List<DomainEvent> events
    );
}
```

`append()` must ensure checking the revision and writing events is a single atomic operation in the event store. Do not perform `read current revision` followed by `insert` as two unlocked or unconstrained operations, because two concurrent commands could both pass the check.

### 12.2. Only Successfully Appended Events Are Recorded Changes

An Aggregate can create events in memory, yet until the Event Store confirms a successful append, those events are not authoritative history. If append fails, the command must not return success as if changes committed.

After append succeeds, events can be published to projections and consumers. The publishing mechanism must prevent losing events when a process stops; the event store can provide durable subscriptions or use a corresponding outbox mechanism.

## 13. Snapshot Lifecycle and Recovery

Snapshots need a clear lifecycle:

1. The Aggregate is replayed up to revision R.
2. A snapshot worker serializes the state at R.
3. The snapshot is written along with Aggregate ID, revision R, and snapshot schema version.
4. Subsequent loads use the snapshot if valid, then replay events from R+1.
5. If the snapshot is corrupted or its schema unsupported, the system skips it and falls back to an older snapshot or replays from the beginning.

Do not create a snapshot from a mutable Aggregate that continues changing without pinning a revision. Ensure the serialized state matches the exact revision recorded in metadata.

### 13.1. Snapshots Can Be Corrupted or Incompatible

Common causes:

- The Aggregate's schema changed.
- The serializer changed how data types are represented.
- The snapshot was partially written or corrupted.
- Snapshot metadata does not match the revision.
- A bug in previous replay code produced invalid state.

Have a snapshot schema version, integrity checks if needed, logging when discarding snapshots, and rebuild capability. Do not treat a snapshot as the sole data copy of an Aggregate.

### 13.2. Snapshots Are Not Where You Fix History

If replaying event history yields a different result than a snapshot, investigate the cause. Do not blindly trust the snapshot and ignore the event stream. A snapshot is a derived result; event history is the source for reconstruction. If history contains a bug, design an upcaster, controlled migration, or event correction with an audit trail.

## 14. Designing Aggregates So Streams Do Not Grow Unboundedly

Snapshots reduce replay cost, yet they do not cure every problem of an oversized Aggregate. If an Aggregate holds too much data or every operation appends to one single stream, issues can arise:

- Streams grow continuously and snapshots become increasingly large.
- Many commands contend over the same revision.
- Loading the Aggregate consumes excessive memory.
- Invariants of unrelated parts share a single lock.
- Hard to partition and scale processing.

Re-examine the Aggregate Boundary. An Aggregate should group state that must change consistently together. Objects with independent identity and lifecycles can be separate Aggregates, referenced by ID and coordinated via events/process managers when needed.

### 14.1. Do Not Keep Full History in Aggregate State

An Aggregate usually only needs enough current state to decide commands. It does not need to keep the entire audit list or every past event in memory. Full history resides in the event store; historical queries can use dedicated projections.

### 14.2. Do Not Use Snapshots to Mask Wrong Aggregate Boundaries

If a snapshot has to store a giant object graph, or commands frequently load and mutate unrelated data, the issue may lie in Aggregate boundaries. Before increasing snapshot frequency, review invariants and data ownership.

## 15. Security and Privacy of Event History

Events are usually stored long-term, and can be replayed and distributed to many consumers. Therefore, do not arbitrarily record every incoming datum into events.

Some principles:

- Store only data needed to reconstruct state or satisfy defined business purposes.
- Avoid storing passwords, tokens, full card numbers, or authentication secrets.
- Define personal data handling under applicable retention policies and regulations.
- Restrict read access to event streams; event stores often hold sensitive business history.
- Logs and metadata should avoid copying sensitive payloads unnecessarily.
- If personal data must be erased or hidden, design a strategy upfront because append-only events complicate history deletion.

You can store references to sensitive data in a separately controlled store, or encrypt fields appropriately. However, if keys are deleted or data becomes inaccessible, determine whether replay can still reconstruct business state.

## 16. Common Mistakes

- **Assuming Event Sourcing automatically replaces Aggregates:** without a place protecting invariants, commands can produce invalid events.
- **Using events like commands:** events must express facts that happened, not pending requests.
- **Omitting expected revision:** two concurrent commands can append conflicting changes.
- **Confusing stream revision with event schema version:** one indicates position in history, the other indicates payload structure.
- **Treating a message broker as an event store:** brokers do not necessarily provide per-stream appends and optimistic concurrency.
- **Replay with side effects:** calling APIs, sending emails, or reading current time alters historical outcomes.
- **Recalculating historical data from current sources:** current prices, exchange rates, or policies may differ from when the event occurred.
- **Treating snapshots as the source of truth:** corrupted or stale snapshots can break accurate reconstruction.
- **Not storing snapshot revision:** replay may skip events or apply them twice.
- **Confusing snapshots with read models:** snapshots restore Aggregates; projections serve queries.
- **Not versioning event schemas:** new code cannot read old events or misinterprets their meaning.
- **Directly editing old events without migration/audit:** business history loses trustworthiness.
- **Snapshotting too frequently:** serialization and storage costs can exceed benefits.
- **Using snapshots to hide oversized Aggregates:** consistency boundaries remain flawed.
- **Not controlling sensitive data:** event history may retain data longer than intended.

## 17. Process for Designing Aggregates, Versions, and Snapshots

When designing an Aggregate in Event Sourcing, follow these steps:

1. **Identify invariants:** which conditions must be protected when receiving commands?
2. **Choose Aggregate Boundaries:** which state must change consistently together?
3. **Design events:** events express facts that occurred and contain enough data for replay.
4. **Design stream identity:** define Aggregate type, ID, and revision convention.
5. **Protect concurrency:** append with expected revision and handle conflicts by reloading and re-evaluating.
6. **Separate decide/apply:** commands produce events; replay only applies events without calling side effects.
7. **Define versions clearly:** stream revision, event schema version, snapshot schema version, and projection checkpoint.
8. **Build projections:** create read models suited to queries and support rebuilding.
9. **Measure replay:** set snapshot thresholds based on latency, event count, and stream size.
10. **Design snapshots:** store Aggregate ID, revision, and schema version; discardable and regenerable.
11. **Establish an event evolution strategy:** tolerant reader, upcaster, event type versioning, or migration.
12. **Test failures:** concurrency conflicts, replay, corrupted snapshots, old events, projection duplicates, and process restarts.

```mermaid
flowchart TD
    A[Design Aggregate] --> B[Identify invariants and boundaries]
    B --> C[Define events and streams]
    C --> D[Command: load + decide]
    D --> E[Append with expected revision]
    E --> F{Append succeeded?}
    F -->|No| G[Reload and re-evaluate or reject]
    F -->|Yes| H[Publish to projections/consumers]
    H --> I[Measure replay and stream length]
    I --> J{Need snapshot?}
    J -->|Yes| K[Create snapshot at revision R]
    J -->|Not yet| L[Continue using event stream]
    K --> M[Load: snapshot R + replay events after R]
    L --> D
    M --> D
```

## 18. Checklist

Before finalizing an Aggregate/Event Sourcing design, verify:

- [ ] The Aggregate Root is where commands are received and invariants are protected.
- [ ] Each Aggregate has a stable stream identity.
- [ ] Events express facts that occurred and contain enough data needed for replay.
- [ ] Stream revision increments sequentially with a clear convention.
- [ ] Appends use an atomically checked expected revision.
- [ ] Concurrency conflicts lead to reloading and re-evaluating commands, not blind retries.
- [ ] `decide` and `apply` have separated responsibilities.
- [ ] Replay is deterministic, without API calls or side effects.
- [ ] Event schema version is separated from stream revision.
- [ ] Snapshots store Aggregate ID, revision, and snapshot schema version.
- [ ] Snapshots are purely optimization checkpoints and can be rebuilt.
- [ ] Projection checkpoints are separated from snapshot revisions.
- [ ] Read models are not used in place of Aggregates to protect invariants.
- [ ] There is a strategy to upcast/version historical events.
- [ ] Measurable criteria exist to decide snapshot frequency.
- [ ] Aggregate Boundaries are not expanded merely to avoid event coordination.
- [ ] Event history does not store sensitive data beyond identified needs.
- [ ] Replay, concurrency, snapshots, schema evolution, and projection rebuilds have been tested.

## 19. Self-Check Questions

1. What role does an Aggregate Root play in CQRS and Event Sourcing?
2. Why does one Aggregate usually have its own event stream?
3. How do CQRS and Event Sourcing differ? Can each concept be used independently?
4. What capabilities distinguish an Event Store from a message broker?
5. How does expected revision protect an Aggregate from concurrent updates?
6. How does stream revision differ from event schema version?
7. Why should `decide(command)` and `apply(event)` be separated?
8. How must replay achieve determinism and avoid side effects?
9. What costs do snapshots reduce, and why are they not the source of truth?
10. Which revision must a snapshot store to avoid missing or double-applying events?
11. How do snapshots differ from Read Models and projection checkpoints?
12. What problem do upcasters solve when event schemas change?
13. When should you review Aggregate Boundaries instead of increasing snapshot frequency?
14. Why must sensitive data in event history be carefully considered?

## Conclusion

Aggregates decide whether commands are valid and which events are produced; event streams persist the facts that occurred in order for each Aggregate. Stream revisions support concurrency and pinpoint historical positions, while event schema versions describe payload structures. Replay reconstructs state from events, and snapshots are checkpoints that reduce the number of events read during recovery.

Keep each component's role clear: Aggregates protect invariants, Event Stores persist history and verify expected revisions, projections serve queries, snapshots optimize loading, and upcasters help read old events under current models. When boundaries and versions are defined accurately, Event Sourcing can support auditing and state reconstruction while keeping concurrency, performance, and schema changes under control.
