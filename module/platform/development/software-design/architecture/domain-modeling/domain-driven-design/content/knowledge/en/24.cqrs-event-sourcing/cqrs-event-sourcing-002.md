# Separating Read and Write Responsibilities Without Splitting the Database

In many applications, the same object model is used for both data-changing operations and data-querying operations. This approach is simple when business logic is still small. However, when write rules become increasingly complex while read screens need aggregated, filtered, sorted, or variously reported data, a single model can become hard to optimize and hard to understand.

**CQRS (Command Query Responsibility Segregation)** is an approach that separates the responsibilities of handling commands and queries. A command expresses an intent to change state; a query requests information and does not change business state. The two sides can use different models, classes, and data-access approaches to serve their respective purposes.

CQRS does not require splitting into two databases. A team can start with two separate processing paths inside the same application, sharing a single relational database and even the same schema. The write side continues protecting invariants through aggregates and transactions; the read side can use DTO projections, query services, optimized SQL, or dedicated read models within the same database. Splitting databases, asynchronous synchronization, and Event Sourcing are advanced architectural options, not prerequisites for applying CQRS.

## 1. Why Separate Read and Write Responsibilities?

A write use case usually needs to protect business rules. For example, confirming an order must check the status, order lines, finalized prices, and confirmation conditions. This operation should go through the aggregate root to protect invariants.

Meanwhile, an order list screen might need:

- Order code, customer name, and status.
- Total amount and currency.
- Placed, confirmed, and delivered timestamps.
- Assigned staff member's name.
- Filters by date range, status, region, and segment.
- Sorting by total amount or update time.

If every query loads full `Order`, `Customer`, and `Shipment` aggregates and then stitches data in memory, the system may generate many queries, load too many objects, and struggle to optimize for individual screens. Conversely, if a simple read model is used for writes, business rules may be bypassed.

CQRS separates two goals:

- **Write side:** executes business behavior, checks invariants, and changes state.
- **Read side:** retrieves and presents data according to consumer needs.

Both sides still operate within the same business domain and can share a database. The separation is first and foremost about responsibilities and processing models.

## 2. How Do Commands and Queries Differ?

A **Command** is a request for the system to perform an action that may change state. Command names usually express intent, such as `PlaceOrder`, `ConfirmOrder`, `CancelOrder`, or `ChangeDeliveryAddress`.

A **Query** is a request to read information, such as `GetOrderDetails`, `SearchOrders`, or `GetCustomerOrderHistory`. A query must not perform business state changes as a side effect of reading.

| Criterion | Command | Query |
| --- | --- | --- |
| Purpose | Request an action | Retrieve information |
| State impact | May change state | Does not change business state |
| Modeling approach | Based on intent and business rules | Based on data the consumer needs to see |
| Main components | Command handler, aggregate, domain service, repository | Query handler, query service, projection/read model |
| Result | Confirmation, ID, business outcome, or error | DTO/read model suited to the query |
| Example | `ConfirmOrder(orderId)` | `GetOrderSummary(orderId)` |

### 2.1. Commands Are Not Generic CRUD

A command should express a business action rather than merely saying "update record". For example, `ConfirmOrder` conveys intent better than `UpdateOrderStatus`. The command handler loads the aggregate, invokes behavior, and persists the result.

Not every command succeeds. The order might not be in a status that allows confirmation; inventory might be insufficient; the user might lack permission. The result must clearly reflect whether the command was accepted or rejected.

### 2.2. Queries Should Not Cause Business Side Effects

A query may write technical logs, update metrics, or use an internal cache, but it should not alter domain state such as automatically confirming an order, marking it as paid, or reducing inventory. If an operation both reads and changes state, model the state-changing part as a separate command.

### 2.3. HTTP Methods Do Not Automatically Create CQRS

REST commonly uses `GET` for queries and `POST`, `PUT`, `PATCH`, `DELETE` for mutating operations. This is a protocol convention. CQRS is a way of organizing responsibilities inside the application. An API using `GET` and `POST` does not automatically have two clearly separated read/write models.

## 3. CQRS Is Model Separation, Not Mandatory Database Separation

The most important takeaway of this lesson is: CQRS can be implemented inside a single application and a single database.

For example, a Spring Boot application can have:

- `ConfirmOrderCommandHandler` to handle order confirmation.
- `OrderRepository` to load and save the aggregate.
- `GetOrderDetailsQueryHandler` to query order details.
- `OrderReadRepository` using projections or SQL to fetch DTOs.
- A single PostgreSQL database storing write tables and providing data for queries.

```text
                    Application
                         |
              +----------+----------+
              |                     |
              v                     v
         COMMAND SIDE           QUERY SIDE
              |                     |
      Command Handler         Query Handler
              |                     |
       Aggregate Root          Read Model / DTO
              |                     |
      Write Repository        Query Repository
              |                     |
              +----------+----------+
                         |
                         v
                 One Database
             (same database/schema)
```

The diagram shows two different processing paths that can still use the same database. The write side does not need the query side to be a separate service; the query side does not need a separate database.

### 3.1. Levels of Separation

A team can adopt CQRS at various levels:

| Level | Organization | Database |
| --- | --- | --- |
| 1. Responsibility separation | Separate command handlers and query handlers | Shared |
| 2. Application model separation | Separate write models and read DTOs/projections | Shared |
| 3. Schema or read structure separation | Separate read model tables, views, or materialized views | Same database server/instance |
| 4. Data store separation | Separate write database and read database with projection sync | Different databases or storage |

You can stop at level 1 or 2 if it already solves the problem. There is no need to move to higher levels just to "do full CQRS".

### 3.2. Sharing a Database Does Not Mean Sharing a Model

The two sides can read/write different tables or the same table according to separate rules. For example, the write side manipulates aggregates through an ORM, while the query side uses SQL projections to retrieve a DTO. Using the same database does not force both sides to share the same entity classes or repository abstractions.

## 4. Write Model: Protecting Business Rules

The write model serves state changes. In DDD, it typically consists of aggregates, entities, value objects, domain services, and repositories.

A typical command handler:

1. Receives the command and validates structural data.
2. Authenticates the actor and checks authorization for the use case.
3. Loads the aggregate through the repository.
4. Invokes behavior on the aggregate or domain service.
5. Persists the aggregate within a transaction.
6. Records domain events or outbox entries if needed.
7. Returns the command result.

For example, `ConfirmOrder` should not directly update the `status` column with a generic query if confirmation involves multiple invariants. It should call `order.confirm()` so the aggregate checks the state and related conditions.

### 4.1. Commands Express Intent

```java
public record ConfirmOrderCommand(
        OrderId orderId,
        ActorId actorId
) {}
```

A command does not need to contain every field of `Order`. It carries enough data to identify the action and the requesting principal. Other data is loaded or checked through the appropriate use case.

### 4.2. Command Handlers Orchestrate the Write Model

```java
@Service
public class ConfirmOrderCommandHandler {
    private final OrderRepository orders;

    public ConfirmOrderCommandHandler(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public OrderId handle(ConfirmOrderCommand command) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

        order.confirm(command.actorId());
        orders.save(order);

        return order.id();
    }
}
```

This is an illustrative example. In a JPA application, if the aggregate is already managed in the persistence context, calling `save` may be unnecessary depending on the repository implementation. The transaction must encompass loading, executing behavior, and persisting changes.

### 4.3. Invariants Remain in the Domain Model

CQRS does not mean moving all validation into the command handler. The command handler orchestrates; the aggregate or domain service protects domain rules. A command may be invoked from HTTP, a message consumer, a batch job, or a CLI, yet invariants must still hold.

## 5. Read Model: Serving Queries and Presentation

A read model is a data shape optimized for one or more queries. It can be a DTO projection, database view, materialized view, summary table, or document generated from write data.

A read model does not need the same structure as the aggregate. An order list screen may need a row combining customer name, total amount, payment status, and shipping status. The query side can fetch the data with a single SQL join or projection without loading the entire object graph.

DTO example:

```java
public record OrderSummaryView(
        UUID orderId,
        String customerName,
        String orderStatus,
        BigDecimal totalAmount,
        String currency,
        Instant placedAt
) {}
```

This DTO serves the list screen. It is not an aggregate and should not be used to change order state.

### 5.1. Query Handlers Can Use SQL Directly

```java
@Repository
public class OrderReadRepository {
    private final NamedParameterJdbcTemplate jdbc;

    public OrderReadRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<OrderSummaryView> findSummary(UUID orderId) {
        String sql = """
                SELECT o.id AS order_id,
                       c.display_name AS customer_name,
                       o.status AS order_status,
                       o.total_amount AS total_amount,
                       o.currency AS currency,
                       o.placed_at AS placed_at
                FROM orders o
                JOIN customers c ON c.id = o.customer_id
                WHERE o.id = :orderId
                """;

        var rows = jdbc.query(sql, Map.of("orderId", orderId), (rs, rowNum) ->
                new OrderSummaryView(
                        rs.getObject("order_id", UUID.class),
                        rs.getString("customer_name"),
                        rs.getString("order_status"),
                        rs.getBigDecimal("total_amount"),
                        rs.getString("currency"),
                        rs.getTimestamp("placed_at").toInstant()
                ));

        return rows.stream().findFirst();
    }
}
```

This SQL snippet only illustrates a read projection. Table/column names and data types must match the actual schema. The query side can use JDBC, JPA projections, jOOQ, or another query tool; CQRS does not mandate a specific library.

### 5.2. Query Handlers Do Not Need to Load Aggregates

```java
public record GetOrderSummaryQuery(UUID orderId) {}

@Service
public class GetOrderSummaryQueryHandler {
    private final OrderReadRepository readRepository;

    public GetOrderSummaryQueryHandler(OrderReadRepository readRepository) {
        this.readRepository = readRepository;
    }

    @Transactional(readOnly = true)
    public OrderSummaryView handle(GetOrderSummaryQuery query) {
        return readRepository.findSummary(query.orderId())
                .orElseThrow(() -> new OrderNotFoundException(
                        new OrderId(query.orderId())));
    }
}
```

The query handler returns data shaped for the read request. It does not call `order.confirm()` or update the aggregate. The `readOnly = true` annotation can help the framework/database optimize or prevent certain write operations, but the annotation itself does not replace the design principle that queries do not mutate business state.

## 6. Sharing a Database While Separating Read/Write Paths

A practical implementation can keep a single relational schema:

```text
                  Application Layer
                         |
              +----------+----------+
              |                     |
              v                     v
          Write Side             Read Side
              |                     |
      Order Aggregate          OrderSummaryView
              |                     |
      JPA Repository           JDBC / Projection
              |                     |
              +----------+----------+
                         |
                         v
                 PostgreSQL Database
       +--------------------------------------+
       | orders                               |
       | order_lines                          |
       | customers                            |
       | payments                             |
       | shipments                            |
       | (optional) order_summary_projection  |
       +--------------------------------------+
```

In this example, the write side uses JPA to load and save aggregates. The query side uses JDBC to read joined data. Both share the same database and can read the same underlying tables. If needed, the query side can also use views or separate projection tables.

### 6.1. Benefits of Starting This Way

- No need to operate an extra database or message broker.
- No data synchronization overhead between two independent stores.
- Can use existing database transactions.
- Allows optimizing queries without complicating the write model.
- Allows moving individual heavy queries to dedicated projections when needed.
- Easy to experiment with CQRS on a specific use case.

### 6.2. Limitations to Understand

- Heavy queries can still contend for resources with write transactions.
- Sharing a database means writes and reads share CPU, I/O, connection, and lock limits.
- If the query side needs a separate schema or has a very different workload, sharing a database may not be enough.
- If read models are updated asynchronously, lag can appear even when both sides are in the same application.

CQRS solves separation of responsibilities and models; it does not automatically solve all performance or workload-isolation issues.

## 7. Ways to Implement Read Models in the Same Database

Not every CQRS application needs a separate projection table. There are multiple options.

### 7.1. DTO Projections from Existing Tables

A query uses `SELECT` to fetch only the required fields, optionally joining multiple tables and returning a DTO. This is simple and requires no separate projection synchronization.

Suitable when queries can be optimized with indexes, joins, and standard projections.

### 7.2. Database Views

A view encapsulates a commonly used query. The query side can read the view instead of repeating joins across multiple repositories.

Regular views do not necessarily store result data separately; the database executes the query when the view is accessed. Performance and database optimization behavior should be verified.

### 7.3. Materialized Views

A materialized view stores precomputed query results. It can speed up reads but requires a refresh mechanism. Depending on the database, refreshing can be resource-intensive or leave data stale for a period.

### 7.4. Read Projection Tables

A table such as `order_summary_projection` stores aggregated data tailored for reading. It can be updated synchronously in the same transaction or asynchronously via events.

If updated synchronously in the same database transaction, the read model can be consistent immediately after commit, though commands must do extra work writing the projection. If updated asynchronously, the write side is lighter, but queries may read lagging data.

### 7.5. Do Not Create Read Tables Just to Rename DTOs

If a projection can be fetched easily from existing tables with good performance, a separate table may only add synchronization and migration overhead. Measure actual queries before adding stored read models.

## 8. Updating Read Models While Still Using One Database

If the read side uses a separate projection table, you must choose how to update the projection. Two approaches are common.

### 8.1. Synchronous Updates in the Same Transaction

After the aggregate changes, the application layer or an internal component updates the projection within the same database transaction. If the transaction rolls back, both the write model change and the projection update roll back.

Advantages:

- Queries can see new data immediately after commit.
- No broker needed to synchronize projections.
- No lag from event consumers processing messages.

Limitations:

- Write transactions carry extra projection-update operations.
- The write path depends on the read model structure.
- If a command must update multiple large projections, transaction duration increases.
- Must avoid leaking query/reporting logic into domain aggregates.

### 8.2. Asynchronous Updates via Events

The write side saves the aggregate and domain events/outbox records. A handler reads events and updates the projection table afterward.

Advantages:

- The write path is less coupled to individual projections.
- Multiple read models can be built independently.
- Events can be reprocessed to rebuild projections if designed to support it.

Limitations:

- The read model has lag.
- Must handle duplicates, retries, ordering, and projection failures.
- Must monitor lag and have a rebuild procedure.

Using events to update projections does not require Event Sourcing. Events can be emitted from a regular CRUD application after transaction commit or via Transactional Outbox.

## 9. Read-After-Write Consistency

If the write side and read side access the same source tables in one database, queries can read new state after the write transaction commits, depending on isolation level and connection handling. However, if a query reads a projection updated asynchronously, **eventual consistency** can occur.

For example, a customer successfully confirms an order, yet the list screen reading from a projection has not been updated. For a few hundred milliseconds or a few seconds, the list may still show the old status.

The team must decide per use case:

- Does the command confirmation screen need to return the new state immediately?
- Can queries tolerate lagging data?
- Can we read directly from the write database after a command to display immediate results?
- Should we pass `commandId`/`version` so the client waits until the projection reaches the desired version?
- When the projection is slow, will the UI show a pending state or reload?

### 9.1. Read-Your-Writes

Read-your-writes is the expectation that after a user performs a successful write, they can read back the result of that action. If the read model is asynchronous, the system can support this in several ways:

- Return the necessary result directly from the command response.
- After a command, temporarily query from the write model or an authoritative source.
- Return a version/sequence and let the client wait until the projection reaches that version.
- Display an "updating" state until the projection is ready.

Never assume a projection has updated immediately just because a command returned HTTP 200.

### 9.2. Do Not Use Eventual Consistency When Business Decisions Need Immediate Truth

A reporting query can tolerate lag. However, checking credit limits before disbursement or confirming final inventory may require reading more consistent data. A query model should not become the decision source for critical invariants if its data can lag in ways the business cannot accept.

## 10. CQRS Does Not Mean Event Sourcing

These two concepts are often mentioned together, yet they solve different problems.

**CQRS** separates read and write model responsibilities. The write side can still store current state by updating rows in a database like a normal application.

**Event Sourcing** stores a sequence of events as the primary data source to reconstruct aggregate state. Instead of storing only the final state, the system stores facts such as `OrderPlaced`, `OrderLineAdded`, and `OrderConfirmed`.

| Criterion | CQRS | Event Sourcing |
| --- | --- | --- |
| Problem solved | Separate read and write models/flows | Store change history as events as the data source |
| Write storage | Can update current-state tables | Appends events to an event store |
| Read model | Can be direct DTO/queries or projections | Usually built from event streams or projections |
| Must be used together? | No | No |
| Can share the same database? | Yes | Event store can live in an existing database or separate storage |

You can apply CQRS without Event Sourcing: commands update the `orders` table, and queries use SQL projections. You can also use Event Sourcing and CQRS together: commands produce events, and projections build read models. Do not adopt Event Sourcing just because you separated commands and queries.

## 11. CQRS in Multi-Bounded-Context Architectures

CQRS can help a bounded context organize its read and write use cases separately. It does not automatically create new bounded contexts, nor does it replace a Context Map.

For example, the Sales context owns the `Order` aggregate. An order screen query can read from a Sales read model. The Shipping context only needs shipping information published through an integration contract; it should not query Sales's internal tables directly simply because both contexts share a database server.

Data ownership boundaries must still be respected. Sharing database infrastructure does not mean contexts are free to read/write each other's tables at will.

### 11.1. Cross-Context Read Models

An aggregated dashboard might need data from Sales, Billing, and Shipping. You can build a reporting projection updated from integration events or each context's query APIs. That projection serves reads and does not become the source of truth for the original aggregates.

### 11.2. ACL and Mapping

When one context consumes data from another context, external contracts must be translated into a model suited to the consuming context. Do not share internal domain entities or repositories across contexts just to reduce mapping.

## 12. CQRS in the API and Application Layer

An API can separate read and write routes by use case:

```text
GET    /orders/{id}          -> GetOrderDetailsQuery
GET    /orders               -> SearchOrdersQuery
POST   /orders               -> PlaceOrderCommand
POST   /orders/{id}/confirm  -> ConfirmOrderCommand
POST   /orders/{id}/cancel   -> CancelOrderCommand
```

The controller only translates requests into commands/queries and translates results into response DTOs. Business rules should not live in the controller.

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final ConfirmOrderCommandHandler confirmHandler;
    private final GetOrderSummaryQueryHandler summaryHandler;

    public OrderController(
            ConfirmOrderCommandHandler confirmHandler,
            GetOrderSummaryQueryHandler summaryHandler
    ) {
        this.confirmHandler = confirmHandler;
        this.summaryHandler = summaryHandler;
    }

    @PostMapping("/{id}/confirm")
    public ResponseEntity<Void> confirm(@PathVariable UUID id) {
        confirmHandler.handle(new ConfirmOrderCommand(
                new OrderId(id), currentActorId()));
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/{id}/summary")
    public OrderSummaryView summary(@PathVariable UUID id) {
        return summaryHandler.handle(new GetOrderSummaryQuery(id));
    }
}
```

This snippet only illustrates flow separation. Actor extraction, authentication, authorization, error mapping, and response contracts must be implemented according to the real application.

## 13. Optimizing Read Performance Without Complicating the Write Side

A practical benefit of CQRS is that the query model can be designed around how data is read rather than aggregate structure.

For example, a monthly revenue report may need data grouped by time and region. Instead of loading thousands of `Order` instances and calculating in Java, the query can use SQL aggregation or a summary table.

Techniques that can be used:

- Select only needed columns instead of `SELECT *`.
- Use projection DTOs instead of loading entity graphs.
- Add indexes matching common filters and sort orders.
- Use database views for repeated queries.
- Use materialized views or summary tables when calculations are expensive.
- Paginate and limit results.
- Cache read results if semantics allow.

CQRS does not replace inspecting query plans and optimizing the database. The query side should be tuned based on real workloads.

### 13.1. Read Models Can Be Denormalized

Read models can duplicate some data such as customer name or total amount to reduce joins. This is acceptable because read models serve queries. However, there must be a mechanism to update them when source data changes, and you must define which values are historical snapshots.

### 13.2. Do Not Over-Optimize Early

If querying directly from existing tables is already fast enough, do not create separate projections. Start with separated command/query handlers and DTO projections; only add read stores when metrics show a need.

## 14. Security and Authorization on Both Sides

Separating reads and writes does not remove authorization requirements. An actor might be allowed to view information without being allowed to modify it, or allowed to edit certain fields without viewing sensitive data.

Permissions should be checked by use case:

- The command side checks permission to perform the action and object conditions.
- The query side checks data viewing permissions, tenant scope, and field-level access if needed.
- Response projections only return fields allowed to be exposed.
- Queries should not access sensitive data simply because a join is convenient.
- Audit logs record important write actions according to policy.

Do not assume permission to read an order implies permission to confirm or cancel it. Similarly, a command handler should not return the entire aggregate just because an actor is allowed to perform one action.

## 15. Testing CQRS

Tests should verify that both sides fulfill their responsibilities and that data is observed accurately under the consistency model.

### 15.1. Testing the Command Side

- Valid commands modify the aggregate properly.
- Invalid commands are rejected.
- Invariants remain intact.
- Transactions roll back when errors occur.
- Domain events/outbox records are written accurately when changes happen.
- Concurrency conflicts are handled appropriately.

### 15.2. Testing the Query Side

- Queries return the correct DTOs with only exposed fields.
- Filtering, sorting, and pagination work correctly.
- Queries do not mutate business state.
- Queries handle missing data and access permissions properly.
- Projections or views update according to the chosen mechanism.

### 15.3. Testing Consistency

If the read model is updated synchronously in the same transaction, verify both the write model and projection commit/roll back together.

If the read model is updated asynchronously, test that:

- Events are processed successfully.
- Duplicate events do not corrupt projections.
- Out-of-order events are handled according to policy.
- Projection lag is measured and alerted on.
- Projections can be rebuilt or reconciled if needed.

### 15.4. Integration Tests on the Target Database

Query plans, transaction isolation, locking, and projections can differ across databases. For critical behaviors, test against a real database or equivalent environment rather than relying solely on mocked repositories.

## 16. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Assuming CQRS requires two databases | Unnecessary operational and sync costs | Start with two paths in the same database |
| Assuming CQRS means Event Sourcing | Introduces event store and replay before needed | Distinguish read/write model separation from event-history storage |
| Using aggregates for every query | Loads large object graphs and is hard to optimize | Use DTO projections/query services |
| Using queries to change business state | Unpredictable behavior and breaks query semantics | Extract the mutation into a command |
| Putting all domain rules in command handlers | Bloated application layer, scattered invariants | Place behaviors in aggregates/domain services as appropriate |
| Creating a separate read model for every screen | Too many projections and sync costs | Use direct projections first, measure, then optimize |
| Sharing a database and ignoring context ownership | Contexts depend on each other's internal schemas | Respect bounded contexts and data contracts |
| Updating projections asynchronously while assuming immediate data | UI and business decisions may use stale data | Publish consistency/lag semantics and design read-your-writes |
| Not handling duplicates when updating projections | Aggregations or counts get doubled | Use event IDs, inboxes, and idempotent handlers |
| Denormalizing without sync rules | Read models become stale or wrong | Define the source of truth and update/rebuild rules |
| Testing handlers only with mocks | Misses SQL, transaction, or isolation bugs | Add integration tests on the target database |

## 17. Step-by-Step Process for Applying CQRS

A team can adopt CQRS incrementally instead of refactoring the entire application at once.

### Step 1: Pick a Use Case with a Clear Need

Find a place where the write model has many invariants while queries need a different data shape or are loading too many entities. Do not start by converting every endpoint.

### Step 2: Identify Commands and Queries

List state-changing actions and read needs. Name them after business intent and the data consumers need.

### Step 3: Keep the Write Path Through the Domain Model

Command handlers load aggregates, call behavior, and persist within transactions. Ensure invariants are not moved out to controllers or arbitrary SQL.

### Step 4: Create Query Handlers and DTO Projections

Separate queries from aggregates. Use projections/SQL to fetch only the required data. Initially, you can query existing tables directly.

### Step 5: Share the Database

Keep the current database and transactions. There is no need to add a broker or separate read database until load, scale, or isolation requirements demand it.

### Step 6: Measure and Evaluate Queries

Monitor response times, query counts, lock waits, CPU/I/O, and connection pools. Identify which queries genuinely need dedicated views or projections.

### Step 7: Choose a Read Model Update Mechanism

If projection tables are needed, decide whether to update synchronously in the transaction or asynchronously via events/outbox. Clearly declare consistency semantics and handle duplicates/lag if applicable.

### Step 8: Test Commands, Queries, and Consistency

Verify invariants, response DTOs, access permissions, transactions, and post-write behavior. If asynchronous projections exist, test retries and rebuilds.

### Step 9: Expand Selectively

Only separate schemas, databases, or services when workload and operational requirements prove the benefit. Do not split just to make the architecture look more sophisticated.

## 18. Practical Principles

When separating read–write responsibilities with CQRS without splitting the database yet, keep in mind:

- **Commands express intent to change.** Invoke behaviors on aggregates to protect invariants.
- **Queries only read.** Return data shaped for consumers without creating business side effects.
- **Separate responsibilities first, infrastructure later.** Both handlers and models can share one database.
- **Write models preserve domain language.** Do not turn aggregates into DTOs or plain data tables.
- **Read models optimize for querying.** Use projections, SQL, views, or summaries when justified.
- **Do not load aggregates for every query.** The query side can use JDBC or dedicated projections.
- **Event Sourcing is not required.** CQRS works with ordinary CRUD persistence.
- **Choose consistency intentionally.** Synchronous and asynchronous projections have different trade-offs.
- **Respect bounded contexts.** Sharing a database does not mean contexts may arbitrarily read/write each other's internal tables.
- **Enforce authorization on both sides.** Read permissions and write permissions are two separate decisions.
- **Measure before splitting databases.** CQRS does not automatically improve performance if queries and writes still contend for resources.
- **Adopt incrementally.** Start with a use case that has a clear problem and expand only when backed by evidence.

CQRS lets the write model focus on behavior and invariants, while the read model focuses on the data consumers need. This separation can begin entirely within a single application and a single database: command handlers work with aggregates, query handlers return DTO projections, and both sides share transactions/storage when appropriate. Only when real needs around workload, scaling, or isolation emerge should the team consider separate read stores and synchronization mechanisms. An incremental approach retains the benefits of CQRS without forcing the system to carry infrastructure and consistency complexity too early.

## 19. Self-Check Questions

1. What responsibilities does CQRS separate, and why is it useful when write and read models have different needs?
2. Distinguish commands from queries in terms of intent, state impact, and results.
3. Why is a command like `ConfirmOrder` better than a generic `UpdateOrderStatus` operation in a domain model?
4. Why does CQRS not require two databases or two services?
5. What components does a write model in DDD typically include, and what does an aggregate root protect?
6. How can a read model differ from an aggregate? Give an example of a DTO projection for an order list screen.
7. Compare DTO projections, database views, materialized views, and read projection tables.
8. What are the benefits and limitations of both sides sharing a database?
9. Distinguish updating read models synchronously in a transaction from updating asynchronously via events.
10. What is read-your-writes, and how can it be supported when projections update with lag?
11. How does CQRS differ from Event Sourcing? Can CQRS be used with ordinary CRUD persistence?
12. Pick a use case in your system and identify the commands, queries, write model, read DTOs, and an initial single-database implementation.
