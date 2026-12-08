# CQRS: Separating the State-Change Model and the Query Model

In a traditional CRUD application, the same object model is often used to read data, update data, and return results to the UI. This approach is simple and suitable for many systems. However, when write-side business logic has many rules while queries need to aggregate data from multiple sources or serve multiple screen types, a single model can become difficult to organize and optimize.

**CQRS (Command Query Responsibility Segregation)** is an approach that separates responsibility between two types of operations: commands that change state and queries that only read data. Each side can use a model, API, and storage approach suited to its purpose. The write side focuses on protecting business rules; the read side focuses on returning data conveniently and efficiently for query needs.

CQRS does not require two databases, microservices, or Event Sourcing. You can start with two models in the same application and the same database. The degree of separation should come from the actual needs of the system.

## Learning Objectives

After this lesson, you will be able to:

- Explain the Command Query Responsibility Segregation principle.
- Distinguish commands from queries and understand why queries should not change business state.
- Design a write model based on Aggregates and domain rules.
- Design a read model/projection suited to a screen or report.
- Describe the flow of commands, domain events, projections, and queries.
- Distinguish CQRS from CRUD, Repository, and Event Sourcing.
- Understand synchronous/asynchronous options and consistency lag.
- Handle read-your-writes, retries, idempotency, and projection updates.
- Recognize when CQRS is useful and when it adds unnecessary complexity.

## 1. Commands and Queries Are Two Different Responsibilities

CQRS is based on a clear distinction:

- **Command** expresses an intent requesting the system to change state. For example: PlaceOrder, ConfirmOrder, CancelSubscription.
- **Query** requests data without changing business state. For example: GetOrderDetails, SearchOrders, GetMonthlyRevenue.

A command can be accepted or rejected according to domain rules. A query returns data or indicates that the data was not found. The two types of operations have different goals and contracts.

| Criterion | Command | Query |
| --- | --- | --- |
| Purpose | Change state | Read and present data |
| Example | ConfirmOrder, CancelOrder | GetOrder, SearchOrders |
| Result | Processing result, ID, status, or business error | DTO, projection, page of data |
| Primary rule | Protect invariants and domain policies | Return accurate data according to query criteria |
| Writes business data? | Possibly yes | No |
| Suitable model | Aggregate, Entity, Value Object, Domain Service | Read model, projection, query model |
| Optimization | Correctness of changes | Speed, filtering, pagination, aggregation |

A query may update a cache or technical metrics, but it should not create business changes such as confirming an order or deducting inventory. If an operation both returns data and changes state, consider splitting it into a separate command and query.

### A Command Is Not an SQL Statement

A command name should express business intent, not merely describe a storage operation. For example, ConfirmOrder expresses the intent and rules to enforce more clearly than UpdateOrderStatus.

A command usually carries the minimal data needed to identify the target and request the action. It should not grant the caller permission to send the entire new state and overwrite the Aggregate.

### A Query Should Not Return an Aggregate Just for Display

An order list screen might need the order number, customer name, status, total amount, and order date. It does not need the entire Order Aggregate along with its domain behaviors. A compact read model is more appropriate.

A query model can be optimized for reading, even when its structure differs from the write model. This is a key point of CQRS: there is no need to force both sides to use the same object graph.

## 2. Write Model: Protecting Rules When Changing State

The write model is the model used to handle commands. In DDD, the write model typically consists of Aggregate Roots, Entities, Value Objects, Domain Services, and Repositories.

When receiving ConfirmOrder:

1. The application layer receives the command.
2. Load the Order Aggregate via the Repository.
3. Invoke the business behavior on the Aggregate.
4. The Aggregate checks state and invariants.
5. Persist changes within a transaction.
6. Record Domain Events or Integration Events if any.
7. Return the result to the caller.

The write model does not need to be designed to serve every kind of screen. It needs to express and protect the rules when data changes.

### Order Aggregate Example

```java
public final class Order {
    private final OrderId id;
    private OrderStatus status;
    private final List<OrderLine> lines;
    private long version;

    public Order(OrderId id, List<OrderLine> lines) {
        this.id = id;
        this.lines = new ArrayList<>(lines);
        this.status = OrderStatus.DRAFT;
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderCannotBeConfirmed(id, status);
        }
        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBeConfirmed(id);
        }

        status = OrderStatus.CONFIRMED;
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    public long version() {
        return version;
    }
}
```

The Aggregate owns the order confirmation rules. A controller, query handler, or another client must not directly update the status column to bypass this behavior.

### Command and Handler

A command is immutable data expressing a request:

```java
public record ConfirmOrderCommand(
    UUID orderId,
    long expectedVersion,
    UUID actorId
) {}

public record ConfirmOrderResult(
    UUID orderId,
    String status,
    long version
) {}
```

The coordinating handler/application service:

```java
public final class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final OrderAuthorizer authorizer;

    public ConfirmOrderHandler(
        OrderRepository orders,
        OrderAuthorizer authorizer
    ) {
        this.orders = orders;
        this.authorizer = authorizer;
    }

    public ConfirmOrderResult handle(ConfirmOrderCommand command) {
        OrderId id = new OrderId(command.orderId());

        Order order = orders.findById(id)
            .orElseThrow(() -> new OrderNotFound(id));

        if (!authorizer.canConfirm(command.actorId(), order)) {
            throw new OrderConfirmationForbidden(id);
        }

        if (order.version() != command.expectedVersion()) {
            throw new OrderVersionConflict(id);
        }

        order.confirm();
        Order saved = orders.save(order);

        return new ConfirmOrderResult(
            command.orderId(),
            saved.status().name(),
            saved.version()
        );
    }
}

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    Order save(Order order);
}

public interface OrderAuthorizer {
    boolean canConfirm(UUID actorId, Order order);
}
```

This is a simplified example. In a real system, version must be protected using optimistic locking at the persistence layer, and an Outbox record must be written in the same transaction if the command emits an Integration Event. Comparing the version in code is an early check to express the result clearly, not a substitute for atomic concurrency control in storage.

## 3. Read Model: Returning Data According to Query Needs

A read model is a data structure organized to answer queries. It can be a DTO, projection, denormalized table, document, or view created from the write model and events.

For example, an order management screen might need:

- orderId and orderNumber.
- customerName.
- status.
- totalAmount and currency.
- createdAt.
- number of order lines.

The read model can pre-store customerName and totalAmount so there is no need to join multiple tables on every query. This structure can intentionally duplicate data to optimize reads.

```java
public record OrderSummaryView(
    UUID orderId,
    String orderNumber,
    String customerName,
    String status,
    BigDecimal totalAmount,
    String currency,
    Instant createdAt,
    int lineCount
) {}
```

The query handler only reads the read model:

```java
public final class GetOrderSummaryHandler {
    private final OrderSummaryQueries queries;

    public GetOrderSummaryHandler(OrderSummaryQueries queries) {
        this.queries = queries;
    }

    public Optional<OrderSummaryView> handle(UUID orderId) {
        return queries.findSummary(orderId);
    }
}

public interface OrderSummaryQueries {
    Optional<OrderSummaryView> findSummary(UUID orderId);
}
```

The query handler does not need to load the Order Aggregate and map each field into a response. It reads the exact projection needed for the query use case.

### One Write Model Can Have Many Read Models

The same Order data can be displayed in multiple ways:

| Need | Suitable Read Model |
| --- | --- |
| Order details page | OrderDetailsView |
| Orders by customer list | CustomerOrderList |
| Revenue dashboard | DailySalesSummary |
| Fulfillment tracking | OrderFulfillmentView |
| Best-selling products report | ProductSalesRanking |

There is no need to create a single read model containing every field for every screen. Each projection should serve a meaningful group of queries and can be optimized independently.

## 4. CQRS Flow: From Command to Projection

A CQRS flow typically has two paths:

- Write path: command → handler → Aggregate → Repository/database.
- Read path: query → query handler → read model → response.

If the read model is updated asynchronously, Domain Events or Integration Events are used to notify changes. A projection handler consumes events and updates the read structure.

```mermaid
flowchart LR
    C["Command"] --> CH["Command Handler"]
    CH --> A["Aggregate / Write Model"]
    A --> R["Repository"]
    R --> WDB[("Write Store")]
    A --> E["Domain Event"]
    E --> O["Outbox / Event Publisher"]
    O --> B["Message Broker"]
    B --> P["Projection Handler"]
    P --> RDB[("Read Store")]
    Q["Query"] --> QH["Query Handler"]
    QH --> RDB
    QH --> DTO["Read DTO"]
```

The diagram is one common implementation, not a mandatory structure. For small applications, the write model and read model can share the same database. An event broker and Outbox are only needed when asynchronous projection updates or integration requirements call for them.

### Updating Projections

A projection handler turns events into read data. For example, when OrderConfirmed is emitted, the projection can update the status in OrderSummaryView.

```java
public final class OrderSummaryProjection {
    private final OrderSummaryStore store;

    public OrderSummaryProjection(OrderSummaryStore store) {
        this.store = store;
    }

    public void on(OrderConfirmed event) {
        store.applyIfNewer(
            event.eventId(),
            event.orderId(),
            "CONFIRMED",
            event.aggregateVersion()
        );
    }
}

public interface OrderSummaryStore {
    // Atomically deduplicate eventId and apply only a newer aggregate version.
    boolean applyIfNewer(
        UUID eventId,
        UUID orderId,
        String status,
        long aggregateVersion
    );
}
```

A projection handler must handle duplicates and out-of-order events. The store must perform deduplication and version comparison atomically; if split into a check step followed by an update step, two concurrent workers could still apply the same event or overwrite a newer state. Checking aggregateVersion is suitable for projections that only need the latest state. If a projection must apply every event in order, an event sequence and gap-detection mechanism are required. The exact mechanism depends on whether the projection receives the full stream or only certain event types.

## 5. Two Ways to Implement CQRS

CQRS describes separation of responsibilities; the degree of physical separation can vary.

### Logical CQRS Within a Single Application

The write model and read model are separated in code and interfaces, but can share the same process and database.

For example:

- Command handlers use Aggregates and Repositories.
- Query handlers use SQL projections or query services.
- Both share the same database, accessing it through different contracts.

Advantages:

- Easier to deploy and operate.
- No broker needed to synchronize projections.
- Can use a shared database transaction when appropriate.
- Suitable for separating responsibilities in a modular monolith.

The trade-off is that both models still share database resources and may need coordinated schemas/migrations.

### Physical CQRS with a Separate Read Store

The write side and read side can use different databases or technologies. For example, the write side uses a relational database to protect transactions; the read side uses a search engine or document store to serve queries.

Advantages:

- Independent optimization for write and read workloads.
- Read models can be denormalized or indexed as needed.
- Read side can scale independently.
- Heavy reporting workloads can be isolated from write transactions.

Trade-offs:

- Requires mechanisms to update and rebuild projections.
- Introduces consistency lag.
- Must operate a broker, Outbox/Inbox, and retries when using event-driven projections.
- Must handle duplicates, event ordering, and schema evolution.

| Criterion | Logical CQRS | Physical CQRS |
| --- | --- | --- |
| Process | Can be in the same application | Can separate services/processes |
| Database | Can be shared | Usually has a separate read store |
| Synchronization | Can be direct within a transaction | Usually via events/messages |
| Consistency | Can read immediately after write | May have eventual consistency |
| Operations | Simpler | More components |
| When suitable | Need separation of responsibilities in code | Distinct scale or data-shape requirements |

Do not start with two databases just because CQRS allows it. Start from the difference between write and read needs, then separate physically when there is a measurable reason.

## 6. Consistency and Read Model Lag

When a projection is updated asynchronously, a command can succeed before the read model reflects the change. This is consistency lag.

For example:

1. The client sends ConfirmOrder.
2. The write model saves the Order in CONFIRMED status.
3. The command handler returns success.
4. The event is published and the consumer updates OrderSummary.
5. An immediate query might still see PENDING status for a short period.

This is not necessarily a bug if the API contract already defines that the read model has lag. However, the user experience must be designed so it does not mislead users.

### Read-Your-Writes

Some ways to help callers see changes they just made:

- Return the new state in the command response using data from the write side.
- Return a version or projection checkpoint so the client knows what to wait for.
- Allow querying with a consistency token or minimum version.
- For certain screens, read temporarily from the write side after a successful write.
- Update the UI optimistically while being able to reconcile when the projection responds.

Never assume querying a read store will immediately reflect a command that just succeeded if the projection runs asynchronously.

### Projection Version/Checkpoint

A projection can store the last applied version for each Aggregate. When a query needs to read at least version 12, the query handler can wait until the projection reaches that version, return an updating status, or use an appropriate fallback.

Wait times must be bounded; do not turn a query into an indefinitely hanging request. If read-your-writes is mandatory and frequent, a more synchronous read model may be needed for that use case.

### Do Not Use a Read Model to Enforce Write Invariants

A read model can lag or be aggregated from multiple sources. Do not use it as the final source of truth for rules that must be accurate at write time, such as reserving inventory or enforcing balance limits. Commands must be handled by the write model and the context that owns the data.

## 7. Transactions, Outbox, and Reliable Projection Processing

If a command modifies an Aggregate and needs to emit an event to update projections, there is a dual-write risk: the database commits while publishing fails, or the message is published while the database rolls back.

The Transactional Outbox solves this by writing the Aggregate state and the Outbox record in the same transaction. A publisher reads the Outbox after commit and sends the event.

```mermaid
sequenceDiagram
    participant Handler as Command Handler
    participant DB as Write Database
    participant Publisher as Outbox Publisher
    participant Broker as Message Broker
    participant Projector as Projection Handler
    participant ReadDB as Read Database

    Handler->>DB: Save Aggregate + Outbox
    DB-->>Handler: Commit
    Publisher->>DB: Read unpublished events
    Publisher->>Broker: Publish event
    Broker-->>Publisher: Acknowledge
    Broker->>Projector: Deliver event
    Projector->>ReadDB: Update projection + Inbox
    ReadDB-->>Projector: Commit
```

Outbox prevents losing events between commit and publish, but the publisher can still deliver duplicates. The projection handler must be idempotent: record the Inbox or eventId in the same transaction as the projection update. If the event has already been processed, the consumer skips duplicate effects.

### Rebuilding Projections

Read models can usually be recreated from the authoritative data source:

- If using an event store, replay the event stream to build the projection.
- If using a relational write store, run batch/queries to regenerate the projection.
- If Integration Events are only retained for a short period, another snapshot or data source sufficient for rebuilding is needed.

The source of truth and event retention period must be clearly identified. You cannot assume every CQRS system has a complete event log.

During a rebuild, the projection must manage checkpoints, versions, and shifting traffic to the new version. If new events continue arriving during the rebuild, a catch-up mechanism is needed so no updates are missed.

## 8. CQRS Does Not Mean Event Sourcing

The two concepts are often combined, yet they solve different problems.

- **CQRS** separates the state-change handling model from the query model.
- **Event Sourcing** stores events that occurred as the primary data source to reconstruct state.

A system can use CQRS while the write side still stores current state in a relational database. After a command succeeds, it emits Domain Events or Integration Events to update read models.

An Event Sourcing system often benefits from pairing with CQRS because the event stream can serve write-side rehydration and read-side projections. However, Event Sourcing brings additional costs in event schema evolution, replay, upcasting, snapshots, concurrency, and operating an event store.

| Question | CQRS | Event Sourcing |
| --- | --- | --- |
| Problem solved | Separate write and read responsibilities | Store change history as source of truth |
| Write persistence | Can store current state | Stores event stream |
| Read model | Can have separate projections | Usually built from event stream |
| Requires event store? | No | Yes |
| Requires broker? | No | Not necessarily |
| Can be used alone? | Yes | Yes, though often combined with CQRS |

Do not call an application that emits Integration Events "Event Sourcing" if it still treats current state in a database as the source of truth.

## 9. Designing Command/Query Contracts and Access Control

Separating responsibilities also means each type of API should have an appropriate contract.

A command contract should:

- Express a specific action.
- Contain only data the caller is allowed to provide.
- Include an identifier or idempotency key when the operation may be retried.
- Include an expected version/ETag if concurrency control is needed.
- Return the processing result, without necessarily returning the entire Aggregate.

A query contract should:

- Express filtering, sorting, and pagination criteria.
- Return DTOs/read models suited to the screen.
- Check data access permissions, not just endpoint invocation permissions.
- Cause no business side effects.
- Bound query size and cost.

Example:

```java
public record SearchOrdersQuery(
    UUID customerId,
    String status,
    Instant createdAfter,
    Instant createdBefore,
    int page,
    int pageSize
) {}

public record OrderListItem(
    UUID orderId,
    String orderNumber,
    String status,
    BigDecimal total,
    String currency
) {}

public record PageResult<T>(
    List<T> items,
    int page,
    int pageSize,
    long totalItems
) {}
```

Do not return sensitive data just because the read store contains it. The query side needs to enforce authorization, tenant scope, and data filtering just like the write side.

## 10. When Is CQRS Useful?

CQRS can be suitable when:

- The write model has many rules and behaviors, while queries have a very different shape.
- Certain screens need to aggregate data from multiple Aggregates or Bounded Contexts.
- Read workloads are much larger than write workloads and need independent scaling.
- Heavy reporting interferes with write transactions.
- Multiple projections are needed for different reading purposes.
- The write model needs to preserve domain language while queries need optimized DTOs.

CQRS may be unnecessary when:

- It is a small CRUD application with simple write and read models.
- One database and one model already meet performance needs.
- There are no distinct query needs or significant read/write load differences.
- The team lacks capacity to operate projections, message delivery, and consistency lag.
- The costs of synchronization, retries, and rebuilds outweigh the benefits.

CQRS is an architectural option, not a mandatory requirement of DDD. You can apply logical separation first, measure performance and complexity, and only then separate databases or processes.

## 11. Common Mistakes

- **Splitting into two databases too early:** increases operational and synchronization costs before there is a need.
- **Letting query handlers call Aggregates and traverse object graphs:** misses the benefit of dedicated read models.
- **Letting command handlers write directly to the read model:** creates two change sources that are hard to keep synchronized.
- **Letting queries change business state:** breaks the command/query distinction.
- **Using projections as the source of truth for writes:** projections can lag or be rebuilt.
- **Ignoring consistency lag:** users see stale data after a command succeeds.
- **Not deduplicating events:** projections can double-count or apply duplicate updates.
- **Not checking event versions:** older events can overwrite newer state.
- **Treating Outbox as exactly-once:** publishers can still deliver duplicates.
- **Equating CQRS with Event Sourcing:** adds unnecessary complexity and confuses the source of truth.
- **Creating too many tiny commands/queries:** internal APIs become fragmented without improving clarity.
- **Skipping authorization on the query side:** read models can leak data across tenants or users.

## 12. Process for Applying CQRS

When considering CQRS for a use case, follow this sequence:

1. **List commands and queries.** Identify which operations change state and which only read.
2. **Define the write model.** Specify the Aggregates and rules that need protection.
3. **Identify read needs.** List screens, reports, filters, and aggregated data.
4. **Design read models.** Create just enough projections for each meaningful read need.
5. **Choose the level of separation.** Start in the same process/database if appropriate; separate physically when needed.
6. **Choose how projections update.** Synchronous within the transaction or asynchronous via events.
7. **Design consistency.** Define consistency lag, read-your-writes, and how to display updating states.
8. **Protect delivery.** Use Outbox/Inbox, idempotency, and version checks when needed.
9. **Design rebuilds.** Identify the source of truth, checkpoints, and how to regenerate projections.
10. **Measure.** Monitor command latency, query latency, projection lag, retries, duplicates, and sync errors.
11. **Review complexity.** Confirm that practical benefits outweigh operational and maintenance costs.

Review checklist:

- [ ] Do commands clearly express intent to change state?
- [ ] Do Aggregates/write models protect invariants?
- [ ] Do queries only read and return the right read models?
- [ ] Are read models optimized for query needs?
- [ ] Does the query side enforce authorization and tenant filtering?
- [ ] Is the level of logical/physical separation appropriate to the needs?
- [ ] Are consistency lag and read-your-writes defined?
- [ ] Are Outbox/Inbox and idempotency used when needed?
- [ ] Can projections be rebuilt and catch up with new events?
- [ ] Is CQRS clearly distinguished from Event Sourcing?
- [ ] Are there metrics proving the benefits and tracking operational costs?

## Conclusion

CQRS separates the responsibilities of changing state and querying data so each side can use an appropriate model. The write model focuses on protecting domain rules through Aggregates and command handlers; the read model focuses on returning DTOs/projections efficiently for queries. Both sides can share a process and database or be physically separated when real needs arise.

If projections are updated asynchronously, the system must accept and manage consistency lag, support read-your-writes, handle duplicates, and provide rebuild capabilities. CQRS does not mean Event Sourcing: you can separate commands and queries while still storing current state as usual. Start from the real difference between write and read needs, then choose the smallest level of separation that satisfies the system's requirements.
