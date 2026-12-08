# Evaluating the Two Techniques Independently, Not as Mandatory Requirements of DDD

Domain-Driven Design (DDD) helps development teams model business domains using a shared language, define Bounded Context boundaries, and protect rules inside Entities, Value Objects, Aggregates, Repositories, and Domain Services. DDD does not dictate that every system must use a single storage style or deployment architecture.

**CQRS (Command Query Responsibility Segregation)** and **Event Sourcing** are two architectural techniques that can pair with DDD, yet they solve two different problems. CQRS separates the state-changing model from the data-reading model. Event Sourcing persists events that occurred as the authoritative data source to reconstruct state. You can use CQRS without Event Sourcing; you can also use Event Sourcing without applying strict CQRS. Both carry costs and should only be chosen when business, query, audit, or scaling needs are sufficiently clear.

This article evaluates both techniques independently, showing how they relate to DDD, implementation levels, trade-offs, examples, and selection criteria. A DDD system can still use CRUD, relational databases, and ordinary repositories when that serves the business well.

## 1. DDD Does Not Mean CQRS or Event Sourcing

DDD is an approach to software analysis and design focused on the domain. It provides strategic patterns for defining Bounded Contexts and tactical patterns for modeling behavior, state, and invariants.

CQRS and Event Sourcing are architectural choices for how data is processed and stored:

- DDD answers: which business domain must the system model, what do terms mean, and where do boundaries and invariants live?
- CQRS answers: should the path handling state-changing commands be separated from the path serving read queries?
- Event Sourcing answers: should a sequence of immutable events be stored as the source of truth to reconstruct state rather than storing only current state?

The three questions are related, yet none replaces the others. DDD does not require CQRS; CQRS does not require Event Sourcing; Event Sourcing does not automatically create a good domain model.

### 1.1. A Simple DDD System Can Still Use CRUD

Suppose an appointment scheduling application has:

- An `Appointment` Aggregate protecting timing and status rules.
- A Repository loading and saving the aggregate.
- An Application Service orchestrating booking, rescheduling, or canceling appointments.
- A relational database storing current state.

A transaction can load the aggregate, invoke domain behavior, and update rows in the database. Screens can query the same database via repositories or query services. This approach is completely compatible with DDD if the model and boundaries are designed properly.

Do not introduce an event store or a separate read database into an application just because you are learning DDD. Start from domain complexity and real requirements.

### 1.2. Do Not Confuse Domain Events with Event Sourcing

A Domain Event expresses something meaningful that happened in the domain, such as `AppointmentBooked` or `OrderCancelled`. An application can record domain events in memory, persist them in the same transaction to an outbox, and publish them to a broker while aggregate state is still stored by updating current rows.

That is using Domain Events, not Event Sourcing. Event Sourcing requires the sequence of events to be durably persisted as the authoritative data source to reconstruct state.

## 2. What Is CQRS?

CQRS stands for Command Query Responsibility Segregation. The core idea is separating two kinds of operations:

- **Command:** requests a state change or asks the system to execute a business action.
- **Query:** requests reading data without altering business state.

A command can be rejected due to rule violations, lack of permission, or an unsuitable current state. A query returns data tailored to caller needs and is typically optimized for presentation or analysis.

### 2.1. Commands and Queries Have Different Contracts

Example in a sales system:

| Operation | Type | Meaning |
|---|---|---|
| `PlaceOrder` | Command | Request creating a new order |
| `CancelOrder` | Command | Request canceling an order if status permits |
| `ChangeDeliveryAddress` | Command | Request changing the delivery address |
| `GetOrderDetails` | Query | Read order details for display |
| `SearchOrders` | Query | Search orders with filters and pagination |
| `GetSalesSummary` | Query | Read aggregated revenue metrics |

A command typically produces an outcome such as accepted, rejected, an identifier, or a decision result. A query returns a DTO, projection, or read model. Queries should not perform business changes as hidden side effects.

```java
public record PlaceOrderCommand(
    CustomerId customerId,
    List<OrderLineInput> lines
) {}

public interface PlaceOrderUseCase {
    OrderId execute(PlaceOrderCommand command);
}

public record OrderDetailsView(
    String orderNumber,
    String customerName,
    String status,
    List<OrderLineView> lines,
    MoneyView total
) {}

public interface GetOrderDetailsQuery {
    Optional<OrderDetailsView> execute(OrderId id);
}
```

Commands and queries can use different data types because they serve different goals. `PlaceOrderCommand` expresses business intent; `OrderDetailsView` is designed for the read screen.

### 2.2. Separating Responsibilities Does Not Necessarily Mean Splitting the Database

CQRS has multiple adoption levels:

1. Separate command handlers and query handlers in code while sharing one database.
2. Separate the domain write model from read projections in the same database.
3. Use separate schemas or databases for read models and write models.
4. Separate processes/services for commands and queries when load, technology, or deployment needs genuinely require it.

CQRS does not mandate two databases, two microservices, or a message broker. A modular monolith codebase with two clearly separated handler types already applies the CQRS principle.

### 2.3. Write Model and Read Model

**Write model** is responsible for enforcing rules and changing state. It is typically designed around aggregates and invariants.

**Read model** is designed to answer queries. It can denormalize, combine data from multiple aggregates or contexts, pre-store computed values, and have a different structure from the write model.

For example, the `Order` aggregate can be optimized to protect order placement/cancellation rules. Meanwhile, an admin screen needs a table displaying order code, customer name, payment status, shipping status, and total amount. A read model can aggregate data from multiple sources to serve that screen in one query.

Do not push every display field into the aggregate just to make queries easier. Conversely, do not use read projections to enforce command invariants because projections may update with lag.

## 3. Simple CQRS: One Database, Two Processing Paths

A low-complexity starting point is separating handlers while still sharing the same relational database.

```mermaid
flowchart TD
    C[Client] --> CMD[Command Handler]
    C --> QRY[Query Handler]
    CMD --> AGG[Domain Aggregate]
    AGG --> REP[Repository]
    REP --> DB[(Shared Database)]
    QRY --> READ[Read Query / Projection]
    READ --> DB
```

The command handler loads the aggregate via the repository, invokes domain behavior, and persists changes. The query handler can use SQL projections or query adapters to fetch only the required data. Sharing the same database does not diminish the separation of responsibilities.

### 3.1. Command Handler

```java
public final class CancelOrderHandler {
    private final OrderRepository orders;

    public CancelOrderHandler(OrderRepository orders) {
        this.orders = orders;
    }

    public void handle(CancelOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

        order.cancel(command.reason());
        orders.save(order);
    }
}
```

The handler orchestrates the action; the `Order` aggregate remains the place protecting cancellation status invariants. Do not move all rules into handlers just because CQRS separates commands from queries.

### 3.2. Query Handler

```java
public final class SearchOrdersHandler {
    private final OrderReadDao readDao;

    public SearchOrdersHandler(OrderReadDao readDao) {
        this.readDao = readDao;
    }

    public PageResult<OrderListItem> handle(SearchOrdersQuery query) {
        return readDao.search(
            query.customerId(),
            query.status(),
            query.pageRequest()
        );
    }
}
```

The query handler can read projections directly without loading aggregates if no business behavior is being executed. This reduces object-graph loading overhead and allows queries to have structures suited to the UI.

### 3.3. When Is the Simple Level Sufficient?

This level is usually enough when:

- Commands and queries have different shapes, yet load does not yet require splitting databases.
- Business changes can stay within a single local transaction.
- Read queries need dedicated projections or SQL, yet do not need asynchronous updates.
- The team wants clear responsibility separation and testability without operating extra infrastructure.

This is typically a sensible proving ground before moving read models to a separate database.

## 4. CQRS with Dedicated Read Projections

When read workloads are heavy or shaped very differently from the write model, dedicated read projections can be built. The write side persists changes to the primary data source and emits events; projection handlers update the read store.

```mermaid
flowchart LR
    C[Command] --> W[Write Handler]
    W --> A[Aggregate]
    A --> WDB[(Write Store)]
    WDB --> OB[Outbox / Domain Event]
    OB --> BUS[Message Broker]
    BUS --> PROJ[Projection Handler]
    PROJ --> RDB[(Read Store)]
    Q[Query] --> RDB
```

The read store can be a denormalized relational schema, document database, search index, or cache. Technology choices must be based on query patterns and operations, not because CQRS mandates a specific database.

### 4.1. What Is a Projection?

A projection is the logic converting one or more events/changes into a suitable read structure. For example, upon receiving `OrderPlaced`, the projection creates a row in `OrderListView`; upon receiving `PaymentCaptured`, it updates `paymentStatus`; upon receiving `ShipmentDelivered`, it updates `deliveryStatus`.

A read model can be built by:

- Updating individual fields from events.
- Rebuilding from a snapshot or historical event set.
- Running batch queries from the write store.
- Combining multiple data sources under a clear contract.

Projections must handle duplicate messages, event ordering, and rebuildability. Never assume events always arrive once or in order if infrastructure does not guarantee it.

### 4.2. Read-Side Eventual Consistency

When a read model is updated asynchronously, a command may have committed while an immediate query still sees old data. This is eventual consistency.

Example:

1. The user places an order.
2. The write transaction commits and returns `OrderId`.
3. The `OrderPlaced` event is published.
4. The projection handler has not processed the event yet.
5. The user opens the order list and does not see the new order yet.

The system must decide how to handle this experience:

- Return command status and indicate "updating".
- Query the write model for screens that must read immediately after writing.
- Use a read-your-writes token or version to wait until the projection reaches the needed point.
- Update part of the read model synchronously if the scope is small and requirements are clear.

Never promise instant read-after-write if the projection architecture introduces lag without guarantees.

### 4.3. Measuring and Operating Projection Lag

The read side needs metrics such as:

- Latency from event commit to projection update.
- Consumer lag and queued message count.
- Retry and dead-letter counts.
- Last processed version/event position.
- Number of divergent projection records when compared to source.

If projection lag grows, users may see stale data even though commands succeed. Provide the ability to rebuild or replay projections and a way to communicate status to callers.

## 5. What Is Event Sourcing?

Event Sourcing stores business events that occurred as the authoritative data source. An aggregate's current state is reconstructed by applying the sequence of events in order.

In traditional CRUD models, applications usually write new state into a data row, such as `status = 'CANCELLED'`. Earlier history may be overwritten or stored in a separate audit table.

In Event Sourcing, the application appends new events such as `OrderPlaced`, `OrderPaid`, and `OrderCancelled`. Old events are not updated to alter history. Current state is computed from the event stream.

### 5.1. Events Are Occurrences That Happened

Events should be named in the past tense and represent a fact:

- `OrderPlaced` – the order was placed.
- `PaymentAuthorized` – the payment was authorized.
- `PaymentCaptured` – the payment was captured.
- `OrderCancelled` – the order was cancelled.

An event is not a command. `CancelOrder` is a request; `OrderCancelled` is an outcome that occurred after rules were checked and the change was accepted.

### 5.2. Per-Aggregate Event Streams

An aggregate usually has an event stream identified by the aggregate ID. The event store appends new events to the stream along with a sequence/version.

Order stream example:

```text
Order-100
  v1 OrderPlaced
  v2 PaymentAuthorized
  v3 OrderConfirmed
  v4 ShipmentRequested
```

Current state is reconstructed by applying events in order:

```java
public static Order rehydrate(List<DomainEvent> history) {
    Order order = new Order();
    history.forEach(order::apply);
    return order;
}
```

This is pseudo-code. In a real implementation, you must manage event types, schema versions, stream versions, event metadata, and aggregate initialization rules.

### 5.3. An Event Store Is Not a Message Broker

An event store stores event streams as the source of truth for aggregate state. A message broker transmits messages between processes and consumers.

The two components can connect, yet they do not share the same responsibilities:

| Component | Primary Responsibility |
|---|---|
| Event Store | Append and read event streams, guarantee per-stream ordering/versioning |
| Message Broker | Distribute messages to consumers, support retries/partitioning/retention as configured |
| Outbox | Record events to publish within the local transaction |
| Projection Store | Store read models built from events or source data |

Not every broker is an event store, and not every event store provides full message distribution capabilities.

## 6. How Event Sourcing Changes Writing and Reading Data

With Event Sourcing, the repository typically loads the event stream, reconstructs the aggregate, applies the command, and appends new events if valid.

```mermaid
flowchart TD
    CMD[Command] --> HANDLER[Command Handler]
    HANDLER --> REPO[Event-sourced Repository]
    REPO --> STORE[(Event Store)]
    STORE -->|Load stream| AGG[Rehydrate Aggregate]
    AGG -->|Apply command| DECIDE[Domain Decision]
    DECIDE -->|New events| APPEND[Append with expected version]
    APPEND --> STORE
```

Typical flow:

1. Load the aggregate's event stream by ID.
2. Reconstruct aggregate state by applying events.
3. Pass the command to the aggregate.
4. The aggregate checks invariants and decides new events.
5. Append events with expected stream version.
6. If the version is no longer accurate, handle the concurrency conflict.
7. Publish events or update projections via a separate pipeline.

### 6.1. Aggregates Decide Events; Do Not Let Callers Write Facts Directly

Do not let an application service create `OrderCancelled` simply because it received `CancelOrder`. The aggregate must check state and decide whether cancellation is permitted.

```java
public List<DomainEvent> decide(CancelOrder command) {
    if (status == OrderStatus.SHIPPED) {
        throw new OrderCannotBeCancelledException(id);
    }
    return List.of(new OrderCancelled(id, command.reason(), command.requestedAt()));
}
```

Simplified example. In Event Sourcing, events express facts after commands are accepted. If a command is rejected, do not append a fake business event as though the action succeeded. A separate audit/security log can be written for rejected attempts.

### 6.2. Append-Only and Optimistic Concurrency

Two commands may both read stream version 12 and both decide on changes. When appending, the event store must check expected version. Only one command can succeed in appending at the next version; the other encounters a conflict and must reload state and re-evaluate business logic.

```text
append(streamId, expectedVersion = 12, events = [OrderCancelled])
```

If the stream has already reached version 13, appending with expected version 12 must fail. This mechanism prevents two writers from overwriting or creating an invalid event order within the same stream.

Do not automatically retry appending old events onto a new state without re-running the command. Rules may have changed after the other event was written.

## 7. How Are CQRS and Event Sourcing Independent?

The two techniques often appear together because event streams are convenient for building read projections. However, do not treat them as a single pattern.

| Combination | Description | When Suitable |
|---|---|---|
| CRUD, no CQRS, no Event Sourcing | Single write/read model storing current state | Relatively simple domain and queries |
| CQRS, no Event Sourcing | Commands and queries separate responsibilities; write side still updates current state | Read model differs from write model or read workload differs |
| Event Sourcing, no strict CQRS | State reconstructed from events; queries read/replay streams or use simple projections | Need event history as source of truth without fully separating query architecture |
| CQRS + Event Sourcing | Write side appends events; read side builds dedicated projections | Need both reconstructible history and multiple specialized read models |

In practice, an Event Sourcing system typically uses some form of read projection for efficient querying. However, that does not mean deploying full CQRS as two separate services/databases. Similarly, CQRS can share the same relational database without needing an event store.

### 7.1. CQRS Does Not Require an Event Log as the Source of Truth

The write side can update a standard `orders` table. On commit, an outbox writes `OrderStatusChanged` so projections update the read store. This is CQRS with current state as the source of truth, not Event Sourcing.

### 7.2. Event Sourcing Does Not Force Every Query Into a Separate Read Database

An application can load a stream and compute a small state for a read use case, or create a projection in the same database. If queries are complex and demand performance, a separate read model helps; yet that is an additional decision.

### 7.3. Domain Events Do Not Mandate Event Sourcing

A CRUD application can emit `OrderPlaced` after a state-updating transaction commits. Events can be recorded via an outbox for integration. If current state remains the source of truth and events only serve notifications/integration, the system is not using Event Sourcing.

## 8. Event Sourcing and Business History

A common reason to consider Event Sourcing is needing to know not only current state, but the entire sequence of events that led to that state.

Example of a credit account:

```text
CreditAccountOpened(limit = 100000000 VND)
CreditReserved(order = SO-100, amount = 20000000 VND)
CreditCaptured(order = SO-100, amount = 20000000 VND)
CreditReleased(order = SO-100, amount = 5000000 VND)
CreditLimitChanged(old = 100000000, new = 80000000 VND)
```

From the event sequence, the system can reconstruct exposure and explain changes over time. However, Event Sourcing does not automatically guarantee accurate inputs, complete events, or explainable business decisions if event schemas and metadata are poorly designed.

### 8.1. Event Logs Differ from Simple Audit Logs

An audit log typically records who did what, when, and before/after values for auditing. Event Sourcing uses events as the source of truth to reconstruct domain state.

A system can have a thorough audit log while still using CRUD. Conversely, Event Sourcing requires events designed with enough information to replay aggregates and manage versions, not merely text logs for investigation.

### 8.2. Events Must Contain Data Needed for Reconstruction

A `CustomerTierChanged` event carrying only `customerId` may be insufficient to reconstruct state if replay must call an external API to learn the new tier. Events should hold the necessary facts, such as old/new tier or new tier plus required metadata.

Never require historical replay to depend on current data from another system, as that data may have changed. If external references are needed, explicitly define which data is a snapshot, which is merely a reference, and how to handle cases when external sources become unavailable.

## 9. Snapshots and Replay Performance

If an aggregate has millions of events, loading the full stream on every command can be time-consuming. Snapshots store reconstructed state at a given version to reduce the number of events to replay.

Example:

```text
Event stream:
  v1 ... v10000

Snapshot:
  version = 9500
  state = OrderStateSnapshot(...)

Load:
  restore snapshot at v9500
  replay events v9501..v10000
```

Snapshots are a performance optimization, not a source of truth replacing the event stream. If a snapshot is corrupted or its schema changes, it can be rebuilt from events under a tested strategy.

### 9.1. When Should Snapshots Be Created?

Do not snapshot at an arbitrary number. Measure replay time, stream size, aggregate load frequency, and latency requirements. You can snapshot by event count, time, or when saving an aggregate past a threshold.

### 9.2. Snapshots Must Have Version/Schema

A snapshot needs to know which event version was applied and the snapshot's schema. When aggregate structure changes, provide a way to migrate or discard old snapshots and replay. Do not let snapshots become a data source harder to upgrade than the event stream itself.

## 10. Event Versioning and Evolution

Events are kept long-term, so schemas may survive across multiple software versions. When the domain changes, old events must still be readable or converted via a compatibility strategy.

Common approaches:

- **Upcasting:** convert old events to new structures on read.
- **Versioned event types:** create new event types/versions and keep handlers for old events.
- **In-place tolerant deserialization:** add optional fields with explicit defaults when semantics are compatible.
- **Projection rebuilds:** rebuild read models when projection logic changes.

Old event example:

```json
{
  "eventType": "OrderPlaced",
  "version": 1,
  "data": {
    "orderId": "ORD-1",
    "total": 100000
  }
}
```

New event version with currency:

```json
{
  "eventType": "OrderPlaced",
  "version": 2,
  "data": {
    "orderId": "ORD-1",
    "total": 100000,
    "currency": "VND"
  }
}
```

Do not infer currency for old events if the system previously supported multiple currencies. Defaults are safe only when the domain explicitly confirms historical semantics.

### 10.1. Semantic Changes Are More Dangerous Than Structural Changes

A `total` field once meant pre-tax total and later came to mean post-tax total. The payload still parses, yet replay yields different results. When semantics change, use a new event type/version or an upcaster with explicit rules rather than silently changing how history is interpreted.

### 10.2. Do Not Use Internal Events as Default Integration Contracts

Events serving aggregate reconstruction may contain internal details. Integration events serving other contexts require stable contracts and appropriate language. Publish integration events transformed from domain events after commit instead of letting external consumers read the event store directly.

## 11. Security, Personal Data, and Retention

Events are usually immutable and retained long-term, creating challenges for personal data or data that must be deleted/edited under regulations.

Before choosing Event Sourcing, verify:

- Do events contain personal data or secrets?
- Can sensitive data be kept out of events using references/tokens?
- If data must be erased, can payloads be deleted/masked per policy while preserving event integrity?
- Are crypto-shredding, field encryption, or separating identifying data from events needed?
- How are retention and event store access permissions managed?
- Who is allowed to replay or read history, and is all access audited?

Do not write sensitive data into events assuming it can be edited later like a CRUD row. If data must change or be deleted, design how that data is stored and linked from the outset. Specific legal requirements must be verified with the appropriate legal/compliance team.

## 12. Consistency, Concurrency, and Idempotency

Event Sourcing does not eliminate concurrency. Two commands can read the same stream version and both attempt to append. The event store must check expected version or an equivalent compare-and-swap mechanism.

### 12.1. Per-Stream Optimistic Concurrency

Each event in a stream has a sequence/version. On append, the caller specifies the version it read. If the current version has changed, the append is rejected.

```text
read stream Order-100 at version 7
decide command -> OrderCancelled
append expectedVersion=7
```

If another command already appended version 8, this operation conflicts. The caller must load the new stream and re-evaluate the command. Never append old events as if state had not changed.

### 12.2. Command Idempotency

Clients can resend commands due to timeouts. Use `commandId` or an idempotency key and store the processing outcome so the same intent does not create duplicate side effects. Key scope and retention duration must match business needs.

### 12.3. Event Consumers Also Need Idempotency

An event can be published multiple times. Consumers must store processed event IDs or design idempotent projection updates. If a projection increments a counter, applying the same event twice corrupts counts unless deduplication is present.

### 12.4. Aggregate Boundaries Still Matter

Event streams typically belong to one aggregate. If an invariant requires updating multiple aggregates or multiple contexts simultaneously, Event Sourcing does not automatically provide a global transaction. Define aggregate boundaries, reservations, process managers/Sagas, and corresponding consistency models.

## 13. CQRS/Event Sourcing and DDD Tactical Patterns

Both techniques can support tactical patterns, yet they do not replace them.

| DDD pattern | Relationship with CQRS/Event Sourcing |
|---|---|
| Aggregate | Write model can use aggregates to protect invariants; Event Sourcing can persist per-aggregate event streams |
| Repository | CRUD repository loads/saves aggregates; event-sourced repository loads/replays/appends event streams |
| Domain Event | Can publish via outbox in CRUD; in Event Sourcing, the event stream is the authoritative data source |
| Value Object | Used normally in both approaches |
| Domain Service | Holds business behavior that does not naturally belong to one entity; independent of CQRS or ES |
| Bounded Context | Each context can choose its own CQRS/ES level; the whole system does not need the same technique |

A payment processing context may need event history for audit requirements, while a product catalog management context uses simple CRUD. DDD encourages choosing per context based on complexity and requirements.

## 14. Benefits and Costs of CQRS

### 14.1. Achievable Benefits

- Write model focuses on protecting invariants and handling commands.
- Read model is tailored to queries, screens, or reports.
- Read side can scale independently when read workloads are heavy.
- Queries avoid loading complex aggregate graphs.
- Multiple read stores can be used to match different needs.
- Command/query boundaries clarify APIs and tests.

### 14.2. Costs and Risks

- More models and mappings.
- Projections must be updated, replayed, and monitored.
- Stale data can appear due to eventual consistency.
- Must handle duplicate/out-of-order events.
- Read stores require rebuild and migration strategies.
- Debugging across write/read paths is more complex.
- More infrastructure if separating databases or processes.

### 14.3. Signs CQRS May Be Worth Considering

- Read workload is much larger than write workload or has a distinct resource profile.
- Queries need denormalization or combining data across multiple contexts.
- Write model needs to protect complex invariants while query models require a very different shape.
- Many screens/reports require specialized projections.
- Need to scale or deploy the read side independently.

### 14.4. Signs CQRS Is Not Yet Needed

- Simple CRUD with few rules and straightforward queries.
- A single schema serves both reads and writes with good performance.
- The team lacks need or capacity to operate projection/event pipelines.
- Eventual consistency would make the user experience unacceptable.
- Separating models only creates mappings and boilerplate without solving a concrete problem.

## 15. Benefits and Costs of Event Sourcing

### 15.1. Achievable Benefits

- Preserves history of business events rather than only final state.
- Can reconstruct state at a point in time if events and semantics are kept intact.
- Can audit how state evolved.
- Can build new projections from event history.
- Supports analyzing and investigating action sequences.
- Enables modeling business workflows around events that occurred.

### 15.2. Costs and Risks

- Long-term event schema design and versioning.
- Replay can be resource-intensive; requires snapshots and stream growth control.
- Querying directly on event streams is usually unsuitable for complex reporting.
- Immutable events complicate personal data requiring erasure/editing.
- Must handle concurrency via stream versions.
- Must manage duplicate commands/events and projection rebuilds.
- Debugging, migrations, and operations require deeper expertise.
- Event stores and pipelines can introduce additional failure points.

### 15.3. Signs Event Sourcing May Be Worth Considering

- Change history is a core part of the business, not just secondary auditing.
- Need point-in-time state reconstruction or explaining historical decisions.
- Events have clear, stable meanings and can be stored as facts.
- Multiple read models must be rebuilt from history.
- The domain has complex state transitions where events are a natural expression.
- The team can manage schema evolution, replay, concurrency, privacy, and event store operations.

### 15.4. Signs Event Sourcing Is Not Yet Needed

- Current state plus a basic audit log suffices.
- History holds no significant business value.
- Data changes frequently while event semantics remain unclear.
- Personal data deletion/editing regulations are difficult to satisfy with immutable events.
- The team lacks operational readiness for event stores and projections.
- Replay benefits do not outweigh versioning and migration costs.

## 16. Contextual Technique Selection Examples

| Context | CQRS? | Event Sourcing? | Reason |
|---|---|---|---|
| Small catalog management app | Usually not needed | Usually not needed | Simple CRUD and queries suffice |
| Read-heavy admin screens, complex reports | Can separate query model | Not mandatory | Dedicated read models solve queries without storing events as source of truth |
| E-wallet needing detailed transaction history and balance reconstruction | Can be useful | May fit | Event history carries high business and audit value; requires tight design |
| Booking system with capacity invariants yet few queries | May not be needed | Not necessarily | Aggregates, transactions, and constraints may suffice |
| Analytics platform needing multiple projections from event streams | Usually useful | Depends on data source | Can use integration events and CQRS while write store stays CRUD |
| Contract workflow needing every change and effective date | Can be useful | May fit | History is part of the domain, though retention/privacy must be assessed |

Do not pick techniques based solely on industry labels. Two financial systems can have different requirements; an e-commerce application can use CRUD in most contexts and Event Sourcing in one specialized context.

## 17. A Controlled Adoption Roadmap

You do not need to convert the entire system to CQRS or Event Sourcing at once.

1. **Model the domain first.** Define aggregates, invariants, use cases, and Bounded Contexts.
2. **Measure read/write workloads.** Identify slow queries, resource-heavy loads, and problematic models.
3. **Separate commands/queries in code if beneficial.** Share the database initially to limit changes.
4. **Create targeted read projections.** Pick one screen/report with complex queries and measure effectiveness.
5. **Design projection updates.** Use transactions/outbox and idempotent consumers if updating asynchronously.
6. **Evaluate history needs.** Determine whether events are truly needed as source of truth or an audit log suffices.
7. **Pilot Event Sourcing on one suitable aggregate.** Define events, stream versions, command concurrency, replay, and schema evolution.
8. **Test recovery and migration.** Include duplicates, out-of-order events, projection rebuilds, snapshots, and old event versions.
9. **Evaluate operations and privacy.** Monitor lag, stream growth, retention, access permissions, and data-deletion processes.
10. **Scale out with evidence.** Split databases/processes or add patterns only when needs and metrics prove the benefit.

## 18. Testing CQRS and Event Sourcing

### 18.1. Command/Domain Tests

- Valid commands produce expected changes or events.
- Commands violating invariants are rejected.
- Unauthorized commands do not produce business events.
- Concurrency conflicts are handled by reloading and re-evaluating.
- Idempotency keys prevent the same intent from causing duplicate side effects.

### 18.2. Projection/Query Tests

- Projections apply events accurately.
- Processing the same event twice does not corrupt/inflate data.
- Late or out-of-order events are handled according to policy.
- Rebuilding projections from scratch produces equivalent results.
- Query filtering, sorting, pagination, and read-model mapping are accurate.
- Projection lag is measured and detectable.

### 18.3. Event Sourcing Tests

- Rehydrating streams produces exact state.
- Old event versions are upcast or handled accurately.
- Expected version prevents conflicting appends.
- Snapshots and replays produce identical results.
- Missing/invalid events are handled safely.
- Aggregate logic changes do not break old history replay unexpectedly.

### 18.4. Integration and Recovery Tests

- Outbox writes in the same transaction as write-side changes.
- Consumers receiving duplicates do not repeat side effects.
- Broker/database outages between steps do not lose recoverable state.
- Projections can rebuild after deleting the read store.
- Read-your-writes behavior matches the published contract.
- Events containing sensitive data comply with retention/access policies.

## 19. Decision Checklist

Before choosing CQRS or Event Sourcing, answer:

- What concrete problem is being solved: queries, throughput, history, or audit?
- Is there measured evidence showing the current model falls short?
- Is code-level handler separation in CQRS with one database already enough?
- Does the read model truly need a separate schema/store?
- Can the system tolerate read-projection lag?
- Is read-your-writes or snapshot consistency required?
- Is event history authoritative business data or is an audit log enough?
- Do events carry enough information to replay without depending on mutable external state?
- Are event versioning, upcasting, and snapshot strategies in place?
- How is concurrency per aggregate stream protected?
- Are commands and consumers idempotent?
- Can projections be rebuilt and reconciled?
- How are personal data, retention, and access permissions handled?
- Can the team operate the event store, broker, monitoring, and recovery?
- Do measurable benefits outweigh development and operational costs?

## 20. Self-Check Questions

1. How do DDD, CQRS, and Event Sourcing answer different questions?
2. Distinguish Commands from Queries, and why might the two operations need different models?
3. Does CQRS require two databases or two microservices?
4. How does a read model differ from a write model in purpose and structure?
5. How can eventual consistency impact the read-after-write experience?
6. How does Event Sourcing differ from audit logs and Domain Events in a CRUD application?
7. Why is an event store different from a message broker?
8. How does an aggregate decide new events when handling a command?
9. How does expected stream version protect concurrency?
10. Why can CQRS be used without Event Sourcing, and why does Event Sourcing not mandate completely separated CQRS?
11. What role do snapshots play, and why do they not replace the event stream?
12. Which risks must be considered regarding event versioning, privacy, and retention?
13. When does a DDD system only need CRUD and ordinary repositories?
14. Propose an incremental adoption roadmap based on real issues in a Bounded Context.

## Conclusion

DDD focuses on the business model and rules; CQRS separates state-changing responsibilities from querying; Event Sourcing uses an event sequence as the source of truth to reconstruct state. CQRS can share a database and does not require Event Sourcing. Event Sourcing can combine with various query approaches, though it usually needs projections for efficient reads. Both techniques bring benefits in specific contexts while adding costs in models, versioning, consistency, replay, monitoring, and operations. Start from the domain, invariants, and measurable needs; choose each technique for the right Bounded Context and expand only when benefits clearly outweigh the complexity introduced.
