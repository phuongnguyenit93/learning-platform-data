# Separating Display Queries from Loading Aggregates for Mutation

In Domain-Driven Design (DDD), a Repository provides a way to access and store Aggregates in the language of the domain. When a use case needs a business mutation, the application usually loads the Aggregate Root via a Repository, invokes Aggregate behavior to protect invariants, and saves the result. However, an order list screen or dashboard often needs only a few fields, filtering, sorting, and pagination. Loading full Aggregates for such display queries can waste resources, pull in unnecessary associations, and blur the Repository's responsibilities.

Therefore, we must distinguish two needs: **reading Aggregates to perform business mutations** and **querying data for display or reporting**. Repositories typically serve the first need by loading an Aggregate Root capable of executing behaviors. Query services or read models serve the second need by returning projections tailored to the screen. Both paths may share the same database or storage infrastructure, yet they have different purposes and contracts.

This lesson explains the boundary between Repositories and display queries, how to design APIs for each side, how to coordinate them in the application layer, and key considerations around transactions, pagination, performance, consistency, and security.

## 1. Two Different Kinds of Data Read Needs

Consider an Ordering system with an `Order` Aggregate Root. A use case to confirm an order must check status, order lines, and business preconditions before transitioning state. An order list screen needs only order number, customer name, creation date, total amount, and status.

The two use cases have different goals:

- **Reading to mutate (command-side):** requires an Aggregate with enough information and behavior to check invariants, perform changes, and persist consistently.
- **Reading for display (query-side):** requires data selected, computed, or aggregated according to the screen's question; does not need to load the full Aggregate and usually does not alter domain state.

| Criterion | Loading Aggregates for Mutation | Queries for Display |
|---|---|---|
| Goal | Execute a business behavior | Return data for a screen, report, or read API |
| Result | Aggregate Root with behavior and invariants | DTO, projection, or read model |
| Data scope | Enough data required to execute behavior | Only fields needed for the query |
| Responsibility | Repository loads/saves Aggregates | Query service reads and shapes data |
| Domain data mutation | Possible; must go through Aggregate behavior | Typically does not mutate business state |
| Optimization | Consistency and domain behavior | Filtering, sorting, pagination, aggregation, and read speed |

Not every read operation requires separating into two physical systems. First and foremost, this is a separation of intent and return model. A small application can implement both interfaces against the same database and within the same module.

## 2. What Is a Repository Responsible For in DDD?

A Repository is an abstraction allowing the domain/application layer to access Aggregate Roots as if working with a collection of domain objects. The Repository hides storage details such as SQL, ORM, document stores, or database connections.

A typical Repository provides operations such as:

- Finding an Aggregate Root by identifier.
- Adding or saving an Aggregate Root.
- Removing an Aggregate Root if permitted by business rules and specified by storage policy.
- Potentially providing a few Aggregate finders serving use cases, without becoming a general-purpose reporting query engine.

Example interface in Ordering:

```java
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    void save(Order order);
}
```

`findById()` returns `Order` because the use case needs to invoke Aggregate behavior. `save()` accepts the Aggregate Root to persist changes. The interface does not expose `EntityManager`, `Connection`, SQL statements, or table names.

### 2.1. Repositories Are Typically Defined by Aggregate Root

DDD encourages Repositories to center around Aggregate Roots rather than creating one Repository per child Entity or per table. If `OrderLine` only has a lifecycle inside `Order`, the application generally does not need an independent `OrderLineRepository`. To add or edit a line, the use case loads `Order`, invokes `addLine()` or `changeQuantity()`, and saves `Order`.

This keeps the Aggregate's consistency boundary meaningful. If an object genuinely has an independent identity, lifecycle, and invariants, evaluate whether it should be its own Aggregate Root; in that case, a separate Repository may make sense.

### 2.2. A Repository Is Not a CRUD Mirror of the Database

An interface like `GenericRepository<T>` with `findAll()`, `findByField()`, `updateColumn()`, and `deleteById()` can be useful in the infrastructure layer or in simple CRUD applications. However, placing that exact model into the domain layer easily exposes storage layout and allows modifying data without going through the Aggregate Root.

Repository names and signatures should reflect how the application works with Aggregates. Queries serving reporting or complex search are generally better suited to a query service.

## 3. Why Not Load Aggregates for Every Screen?

A list screen often needs data aggregated from multiple sources: order details, customer name, line count, total amount, status label, and latest delivery timestamp. Using a Repository to load each Aggregate and traverse the object graph to assemble the screen can cause several issues.

### 3.1. Loading More Data Than Needed

The screen needs five fields, yet the ORM might load multiple collections and associations. This increases data transferred from the database, objects allocated in memory, and mapping overhead.

### 3.2. Many Small Queries (N+1)

The application loads a list of orders, then accesses the customer or lines of each order. If the ORM lazily loads each association, one initial query can trigger dozens or hundreds of additional queries.

### 3.3. Screens Become Coupled to Aggregate Structure

Screens often require a custom presentation shape, such as `customerName`, `itemCount`, `totalAmount`, and `lastShipmentAt`. These fields do not necessarily belong in the same Aggregate object graph. Forcing Aggregates to serve as response models can pollute the domain model with getters or associations purely for the UI.

### 3.4. Pagination and Aggregation Become Inefficient

Loading full Aggregates and filtering or sorting in memory prevents the database from leveraging indexes, joins, aggregate functions, and paging. On large datasets, this cost grows rapidly.

### 3.5. Reading Can Accidentally Trigger Logic or Leak Data

When serializing an Aggregate directly, frameworks may traverse lazy associations, create circular references, or expose internal fields not intended for end users. Separating read DTOs helps control displayed data and prevents leaking the domain model.

Not every query using an Aggregate is wrong. A detail page might load an Aggregate to display values belonging to it. However, when the goal is strictly reading, do not load a mutable object graph merely because it is the only mechanism available.

## 4. Query Service and Read Model

A Query Service delivers data tailored to read needs. It can query the database via SQL, use ORM projections, call a read store, or read a materialized view. Results are typically DTOs or projections containing only required fields.

Example DTO for an order list:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record OrderListItem(
    String orderId,
    String customerName,
    int itemCount,
    BigDecimal totalAmount,
    String currency,
    String status,
    Instant placedAt
) {}
```

A Query Service can define an interface matching the questions the UI asks:

```java
import java.util.List;

public interface OrderQueries {
    List<OrderListItem> findRecentOrders(OrderFilter filter, PageRequest page);
}
```

`OrderListItem` is a read DTO. It does not need a `confirm()` behavior or to protect `Order` invariants. It simply expresses the data the screen needs to display.

### 4.1. What Is a Projection?

A projection is a way of selecting and representing a subset of data from the storage model or data source. For example, a query can join `orders` with `customers`, count order lines, and directly return `OrderListItem`.

```sql
SELECT
    o.order_id,
    c.display_name AS customer_name,
    COUNT(ol.order_line_id) AS item_count,
    o.total_amount,
    o.currency,
    o.status,
    o.placed_at
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
LEFT JOIN order_lines ol ON ol.order_id = o.order_id
WHERE o.tenant_id = :tenantId
  AND (:status IS NULL OR o.status = :status)
GROUP BY
    o.order_id, c.display_name, o.total_amount,
    o.currency, o.status, o.placed_at
ORDER BY o.placed_at DESC, o.order_id DESC
LIMIT :pageSize OFFSET :offset;
```

This query illustrates how the database selects exactly the fields needed for the screen, aggregates line counts, and paginates. Production SQL must be adapted to the database engine, indexes, counting rules, and authorization requirements. If an order can contain multiple line types or joins produce duplicate rows, counts must be specified accurately, such as counting distinct line identifiers.

### 4.2. Read Models Can Differ from Domain Models

The Domain Model is optimized for protecting rules and executing behavior. The Read Model is optimized for answering questions. Consequently, the same underlying data may be organized differently:

- Domain Model: `Order` contains `OrderLine`s, status, and behaviors to place, confirm, and cancel.
- Read Model: `OrderListItem` contains order ID, customer name, line count, total amount, and status label.
- Dashboard Model: daily total revenue, order counts by status, and average order value.

A Read Model can be a projection computed at query time or pre-stored data (materialized/read table). Do not add reporting-only fields into an Aggregate just to reuse a single class.

## 5. Designing Two Paths in the Application Layer

The Application Service orchestrates use cases. For mutating operations, it uses a Repository to load the Aggregate Root, invoke behavior, and save. For display queries, it calls a Query Service and returns DTOs.

### 5.1. Command Path: Loading an Aggregate to Mutate

```java
record ConfirmOrder(OrderId orderId) {}

final class OrderNotFound extends RuntimeException {
    OrderNotFound(OrderId id) {
        super("Order not found: " + id);
    }
}

public interface UnitOfWork {
    void inTransaction(Runnable work);
}

public final class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final UnitOfWork unitOfWork;

    public ConfirmOrderHandler(OrderRepository orders, UnitOfWork unitOfWork) {
        this.orders = orders;
        this.unitOfWork = unitOfWork;
    }

    public void handle(ConfirmOrder command) {
        unitOfWork.inTransaction(() -> {
            Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));

            order.confirm();
            orders.save(order);
        });
    }
}
```

`order.confirm()` is where the Aggregate's state and invariants are checked. The Repository loads and saves the Aggregate; the Unit of Work or transaction manager ensures changes commit within the appropriate transaction boundary. Some ORMs track dirty checking automatically so `save()` may not require an explicit call; the interface here expresses save intent and can be adapted to the persistence mechanism.

### 5.2. Query Path: Querying DTOs for Display

```java
import java.util.List;

public final class ListOrdersHandler {
    private final OrderQueries queries;

    public ListOrdersHandler(OrderQueries queries) {
        this.queries = queries;
    }

    public List<OrderListItem> handle(OrderFilter filter, PageRequest page) {
        return queries.findRecentOrders(filter, page);
    }
}
```

The query handler does not load `Order` and iterate through each Aggregate. It invokes a query-dedicated abstraction and receives the exact data the screen needs.

### 5.3. Diagram of the Two Paths

```mermaid
flowchart TD
    A[HTTP/API or UI] --> B{Use case type}
    B -->|Business mutation| C[Command Handler]
    C --> D[OrderRepository]
    D --> E[Load Order Aggregate]
    E --> F[Execute behavior and check invariants]
    F --> G[Save in transaction]
    B -->|Read for display| H[Query Handler]
    H --> I[OrderQueries]
    I --> J[SQL / Projection / Read Model]
    J --> K[OrderListItem DTO]
    K --> A
```

Both paths can share one database. Separating the interfaces and return types is already sufficient to clarify intent. Only when scaling, throughput, or data independence requirements demand it should a team consider separating read stores or adopting full CQRS.

## 6. Distinguishing Repository, DAO, and Query Service

These concepts may share the same underlying infrastructure technologies, yet differ in role.

| Component | Focus | Typical Result | Typical Consumer |
|---|---|---|---|
| DDD Repository | Collection of Aggregate Roots | Aggregate Root | Application/domain-facing use case |
| DAO | Data or table/record access | Record, persistence entity, or raw data | Persistence adapter or service |
| Query Service | Answering specific read questions | DTO, projection, read model | Query handler, controller, UI |
| Read Model | Data structure optimized for reading | Selected/aggregated data | Screens, reports, read APIs |

DAO is not a wrong concept. A Repository implementation can use DAOs or an ORM underneath. What matters is preventing detailed persistence APIs from flowing back into the domain model and avoiding turning a single generic Repository into the dumping ground for every display query.

## 7. Pagination, Filtering, and Sorting on the Query Side

List screens typically require stable pagination and multi-condition filtering. These operations should be performed where data is queried rather than loading all Aggregates and filtering in memory.

Example pagination types:

```java
import java.time.Instant;

public record PageRequest(int page, int size) {
    public PageRequest {
        if (page < 0) throw new IllegalArgumentException("page must be >= 0");
        if (size <= 0 || size > 200) {
            throw new IllegalArgumentException("invalid size");
        }
    }

    public int offset() {
        return Math.multiplyExact(page, size);
    }
}

public record OrderFilter(String status, Instant placedAfter, Instant placedBefore) {}
```

With continuously changing data, `OFFSET`-based pagination can cause records to duplicate or be skipped between pages when new orders arrive. Keyset pagination based on a stable sort key pair, such as `placedAt` and `orderId`, can be used:

```sql
SELECT order_id, status, placed_at, total_amount, currency
FROM orders
WHERE tenant_id = :tenantId
  AND (placed_at, order_id) < (:lastPlacedAt, :lastOrderId)
ORDER BY placed_at DESC, order_id DESC
LIMIT :pageSize;
```

Tuple comparison syntax depends on the database engine. If unsupported, express the equivalent condition using comparison clauses. Keyset pagination fits sequential traversal over large datasets; it does not cover every case where jumping directly to an arbitrary page is needed.

Filter and sort parameters must be validated. Column names or sort directions should never be concatenated directly from user strings into SQL. Use a whitelist for supported sort fields and parameter binding for values.

## 8. Separating Queries Does Not Mean Full CQRS

CQRS (Command Query Responsibility Segregation) distinguishes models that process commands from those that serve queries. This idea can be applied lightly: one interface loads Aggregates for mutation and a query service returns projections for reading. Both sides can still share the same database, transaction boundary, or deployment.

Full CQRS often has separate write and read models, potentially synchronized via domain events or integration events. This is helpful when the system has heavy read traffic, query structures differ vastly from write models, or both sides must scale independently. However, it brings synchronization, operational, delayed-event handling, and eventual consistency costs.

Do not introduce event sourcing, message brokers, or a separate read database merely to split a list query out of a Repository. Start by separating responsibilities and measuring real needs.

### 8.1. One Database, Two Abstractions

At a simple level, `OrderRepository` and `OrderQueries` can have implementations reading/writing the same relational database. The Repository uses an ORM to reconstitute Aggregates; the Query Service uses SQL projections to return DTOs. Two databases or two synchronized datasets are not required.

### 8.2. Separate Read Stores and Eventual Consistency

When using a separate read store, read data can lag behind write data for a window of time. For instance, a command just confirmed an order, yet the dashboard still shows the old status because the projection has not processed the event yet.

In that case, decide:

- Which screens accept eventual consistency?
- Which screens must read back from the write store after a command?
- Should the projection return a version or timestamp?
- How are duplicate, out-of-order, or failed events handled?
- Is there a mechanism to rebuild read models and reconcile data?

Some use cases can return the newly updated state directly in the command response, while summary dashboards tolerate slightly delayed updates. Decisions must be grounded in business expectations.

### 8.3. Do Not Use Projections as the Source for Invariant Decisions

Read models may lag or contain only partial data. Thus, query results are appropriate for display, search, or user hints, but should not be the sole basis for approving an important mutation.

For example, a screen might show available stock as 3 at read time. Before a command to reserve 2 items runs, another order might already reserve 2 items. Inventory must re-check quantities inside its Aggregate or authoritative write mechanism when handling `ReserveInventory`. Relying solely on a projection could cause overselling.

This rule applies equally to credit limits, remaining seats, payment status, and approval permissions. The query side supports user experience; final decisions must be protected where invariants live, inside appropriate transactions or concurrency controls.

## 9. Transactions and Aggregate Ownership

Repositories should not cause the application layer to forget transaction boundaries. A use case modifying an Aggregate usually needs to:

1. Start an appropriate transaction.
2. Load the Aggregate Root via the Repository.
3. Invoke business behavior.
4. Save changes and emit domain events safely.
5. Commit the transaction.

If a use case needs to modify multiple Aggregates, reconsider business boundaries. Avoid loading multiple Aggregates by default and holding them all in one large transaction. Coordinating workflows, domain events, or eventual consistency may be needed.

Query Services typically do not need to load Aggregates or hold write transactions. However, reporting queries may require consistent snapshots or read-only transactions depending on the database and data requirements. "Read" does not mean transaction isolation can be ignored.

## 10. Access Control and Sensitive Data on the Query Side

Projections containing only needed fields reduce the risk of over-exposing data, but do not guarantee security on their own. Query Services must still enforce:

- Authorization by user, role, and tenant.
- Data scope filters before returning results.
- Policies for masking or omitting personal data unnecessary for the screen.
- Parameter binding and whitelists for filters/sorting.
- Page size limits and controls on expensive queries.
- Auditing or logging appropriate for sensitive queries.

For example, `tenantId` should come from a verified authentication context rather than trusting an arbitrary tenant value sent by the client. If a query joins multiple contexts or tables, ensure permission filtering applies consistently across all returned data.

## 11. Common Mistakes

- **Using Repositories to load Aggregates for every screen:** increases object allocations, extra queries, and coupling to the domain model.
- **Using Repositories as general-purpose query builders:** interfaces accumulate excessive filters and projections, obscuring Aggregate responsibilities.
- **Creating a Repository for every table:** exposes persistence layout and bypasses Aggregate Root boundaries.
- **Returning Aggregates directly from APIs:** can expose internal fields, lazy relationships, or domain structures not meant for clients.
- **Using DTOs as domain entities:** causes request/response structures to dictate the domain model.
- **Putting business logic into Query Services:** read queries should not mutate state or enforce invariants.
- **Filtering and paginating in memory:** loads excessive data and fails to leverage database query capabilities.
- **Confusing query separation with distributed CQRS:** introducing complex infrastructure before real need exists.
- **Ignoring eventual consistency:** screens may display stale data after a command and confuse users.
- **Omitting authorization checks in projections:** fast queries can still leak data across tenants or roles.
- **Lacking page size limits:** queries can return massive datasets and overload the system.

## 12. Process for Deciding Between Repository and Query Service

When designing a use case, ask the following questions:

1. Does the use case need to change business state?
2. Does it need to check invariants or invoke Aggregate behaviors?
3. Should the result be an Aggregate Root or a data projection for a screen?
4. Which fields does the screen need, and must it join or aggregate across sources?
5. Does it require filtering, sorting, pagination, or full-text search?
6. Can read data lag behind the write model?
7. Where are authorization and tenant rules enforced?
8. Is a separate read store needed, or is a projection on the same database sufficient?

```mermaid
flowchart TD
    A[Use case needs data] --> B{Mutates domain state?}
    B -->|Yes| C[Repository loads Aggregate Root]
    C --> D[Invoke behavior and check invariants]
    D --> E[Save in transaction]
    B -->|No| F{Only needs display/aggregated data?}
    F -->|Yes| G[Query Service]
    G --> H[Projection or Read Model]
    H --> I[DTO for UI/API]
    F -->|Unclear| J[Clarify use case goal and rules]
```

This flow is a thinking guide, not a rigid rule. Some read use cases need an Aggregate because a meaningful behavior follows immediately; some command use cases fetch reference data from a query service before loading an Aggregate. What matters is clearly distinguishing data used for business decisions from data used solely for presentation.

## 13. Checklist for Designing Repositories and Display Queries

Before finalizing a use case, check:

- [ ] Repositories focus on loading/saving Aggregate Roots needed for business behavior.
- [ ] Application Services invoke Aggregate behaviors instead of modifying stored data directly.
- [ ] Display-only queries return appropriate DTOs or projections.
- [ ] Query Services do not expose mutable Aggregates or internal object graphs.
- [ ] Queries select only needed fields and perform filtering/pagination in the database where appropriate.
- [ ] Risk of N+1 queries and unnecessary association loading has been checked.
- [ ] Filters, sorting, tenant scope, and authorization are validated.
- [ ] Command transactions protect Aggregate mutations.
- [ ] Query consistency requirements are clearly defined.
- [ ] Separate read stores/CQRS are introduced only when concrete needs exist.
- [ ] DTOs and read models are not confused with domain models.

## 14. Self-Check Questions

1. What is the primary responsibility of a Repository in DDD?
2. Why are Repositories typically defined by Aggregate Root rather than by table?
3. What is the difference between loading an Aggregate for mutation and querying DTOs for display?
4. Why can using Aggregates for a list screen cause N+1 queries and over-fetching?
5. How do a Query Service and a Read Model differ in role?
6. Does an application need a separate database for read models as soon as it separates a Query Service?
7. When should full CQRS be considered, and what consistency costs come with it?
8. Why does the application layer need to coordinate transactions when loading and saving Aggregates?
9. How should a Query Service protect tenant boundaries and access permissions?
10. For an order list screen and an order confirmation use case, how would you design the two data paths?

## Conclusion

Repositories in DDD serve loading and saving Aggregate Roots to execute business behavior. Display queries have a different objective: returning the exact data a screen or report needs, typically as DTOs, projections, or read models. Separating these two responsibilities allows Aggregates to focus on protecting invariants while the query side is optimized for filtering, sorting, pagination, and aggregation.

Start by identifying whether a use case reads to mutate or reads to present. Use a Repository for paths requiring Aggregates; use a Query Service for paths needing specialized read data. Both can be implemented on the same database initially, scaling out to CQRS or separate read stores only when load, query structure, and consistency requirements genuinely demand it.
