# Returning Complete Aggregates to Protect Invariants

In Domain-Driven Design (DDD), a Repository provides a way to retrieve and save Aggregates as if working with an in-memory collection of objects. When the application requests an Aggregate, the Repository must return enough state belonging to the Aggregate boundary so domain behaviors can check and protect invariants. If only the Aggregate Root is loaded while internal members affecting rules are omitted, the model may make wrong decisions or permit changes that leave data inconsistent.

However, a "complete Aggregate" does not mean loading all related data across the entire system. The Repository must load the full portion belonging to the Aggregate according to its designed consistency boundary. Other Aggregates are typically referenced by ID and retrieved separately when a use case requires them. List screens or reports needing only partial data should use projections/read models rather than returning a truncated Aggregate that still permits write behaviors.

This lesson explains what a Repository should return, how to determine completeness based on invariants, how to load internal members alongside references to other Aggregates, and issues involving ORMs, transactions, concurrency, performance, and testing.

Within `DOMAIN_DRIVEN_DESIGN`, Repository is part of tactical design alongside Entity, Value Object, Aggregate, and Domain Event. Repository bridges the domain model and persistence while helping the Aggregate Root retain control over business changes.

## 1. Repositories Work with Aggregate Roots

### 1.1. A Repository Is Not Merely a Table Query Layer

A Repository is often described as a collection capable of retrieving Aggregate Roots. Callers request an object by identifier or domain criterion; the Repository locates the data in persistence, reconstitutes the Aggregate, and returns it to the application.

For example:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    void save(Order order);
}
```

`OrderRepository` works with `Order`, which is the Aggregate Root. The interface does not need an `OrderLineRepository` just because the database has an `order_lines` table. Order lines are internal members of `Order` and are loaded/saved through the root's repository.

Beneath the surface, the Repository may use multiple tables, SQL queries, documents, or persistence APIs. Storage layout does not dictate the object returned by a domain repository.

### 1.2. Why Load Through the Aggregate Root?

The Aggregate Root is the control gate for changes inside the Aggregate. If callers load a child entity and update it directly, they can bypass the root's invariants.

For example, `Order` has rules:

- Confirmed orders cannot change order line quantities.
- An order must have at least one line before it can be confirmed.
- The total amount must stay consistent with order lines and approved adjustments.

If the application calls `orderLineRepository.updateQuantity(...)`, that operation might alter a line without checking `Order` status or updating the total. An Aggregate Root–oriented Repository forces callers to load `Order`, invoke domain behavior, and save the root back.

```text
Application Service
       |
       v
OrderRepository.findById(OrderId)
       |
       v
Order Aggregate (complete per invariants)
       |
       v
order.changeLineQuantity(...)
       |
       v
OrderRepository.save(order)
```

### 1.3. Repository Is a Domain Abstraction

The Repository interface is usually placed in the domain/application layer depending on the project's architecture. Concrete implementations reside in the infrastructure/persistence layer.

```text
Domain / Application
  OrderRepository (interface)
          ^
          | implements
Infrastructure
  JpaOrderRepository
  SqlOrderRepository
  DocumentOrderRepository
```

The domain model depends on an abstraction expressed in business language; it does not need to know whether data is stored using JPA, SQL, a document database, or another technology.

## 2. What Does "Complete Aggregate" Mean?

### 2.1. Complete Within the Consistency Boundary

A complete Aggregate is a representation containing enough internal state to execute the behaviors owned by the Aggregate Root and protect its invariants.

For example, if `Order` contains `OrderLine`s and the total-amount invariant depends on all lines, the Repository needs to load all relevant lines before a quantity-change or confirmation behavior executes.

If only three out of ten lines are loaded and `order.confirm()` is called, total or quantity checks could ignore the remaining seven lines. The Aggregate is not truly complete for the behavior being invoked.

### 2.2. Complete Does Not Mean Loading Everything

An Aggregate does not need to contain every piece of data the business might relate to it. For example, `Order` can store `CustomerId`, `ProductId`, `ReservationId`, and certain necessary snapshots. It does not need to load the entire `Customer`, `Product Catalog`, `Inventory`, or `Payment` Aggregate.

Distinguish three kinds of data:

| Data Kind | Typical Handling | Reason |
|---|---|---|
| Internal members of the Aggregate | Load completely per invariants and root behavior | Root must protect internal state as a single unit |
| Other Aggregates | Reference by ID; retrieve separately via appropriate use case/port | Avoid pulling multiple consistency boundaries into one object graph |
| Data solely for display/reporting | Projection/read model | No need to load full Aggregates for read queries |

Thus, "complete" is always understood within the scope of the designed Aggregate, not across the entire relational graph of the database.

### 2.3. Complete for Behavior, Not for Every Screen

A domain Repository returns Aggregates to execute behaviors and protect invariants. An order list screen might need only order number, creation date, customer name, total amount, and status. Loading every `OrderLine`, shipping address, and payment history for every row in the list would waste resources.

Do not solve that by returning a partially populated `Order` that still allows callers to invoke `confirm()` or `changeLineQuantity()`. Use a dedicated read type:

```java
public record OrderSummary(
    OrderId id,
    Instant placedAt,
    String customerName,
    Money total,
    OrderStatus status
) {}

public interface OrderQueries {
    List<OrderSummary> findRecentOrders(CustomerId customerId);
}
```

`OrderSummary` is a query projection, not an Aggregate Root. It does not expose `Order`'s write behaviors.

## 3. Starting from Invariants to Determine What Must Be Loaded

### 3.1. List the Aggregate Root's Behaviors

Before designing Repository queries, list the behaviors exposed by the root. For `Order`, these might include:

- `addLine(...)`
- `removeLine(...)`
- `changeLineQuantity(...)`
- `confirm(...)`
- `requestCancellation(...)`
- `recordShipment(...)`

Each behavior may require a different subset of data, yet all data needed to protect a behavior's invariants must be present and reliable.

### 3.2. Write Invariants as Checkable Conditions

For example:

| Behavior | Invariant to Protect | Required State |
|---|---|---|
| Add order line | Add only when order is in an editable state | `Order` status, line list if duplicate limits or totals apply |
| Change quantity | Positive quantity; total recalculated accurately | Target line and all data affecting the total |
| Confirm order | Order has at least one line and all confirmation conditions pass | All order lines, price snapshots, status, and internal conditions |
| Cancel order | Cancel only in permitted stages | Current status, internal fulfillment state of `Order` |
| Record completion | Completion conditions per order policy are satisfied | Status and fulfillment parts belonging to the Aggregate if within boundary |

Not every condition can be resolved solely from internal data. If confirming an order also depends on reservation results from Inventory or payment results from Payment, the application service should fetch those results from their contexts and pass the needed information into `Order`'s behavior. Do not have the Repository load other Aggregates just to create the illusion of one giant complete object graph.

### 3.3. Load All Members Affecting Invariants

Suppose `Order` has order lines, each containing quantity, locked-in unit price, and price adjustments. If the total is computed by summing lines, the Repository must load all lines and relevant adjustment data.

If `Order` has a very long history of events that do not participate in any invariant or write behavior, loading that entire history is unnecessary. History can be queried via a read model or separate store.

The key distinction is determining which data is part of current Aggregate state and which data is auxiliary for querying.

## 4. Example: Order Repository Returning a Complete Aggregate

### 4.1. Order Model

Suppose `Order` owns a list of `OrderLine`s. The order total is calculated from all lines. An order can be confirmed only when it has at least one line and has not been canceled.

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private OrderStatus status;

    Order(
        OrderId id,
        CustomerId customerId,
        List<OrderLine> lines,
        OrderStatus status
    ) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.lines = new ArrayList<>(lines);
        this.status = Objects.requireNonNull(status);
    }

    public void confirm() {
        if (status != OrderStatus.PLACED) {
            throw new OrderCannotBeConfirmed(id, status);
        }
        if (lines.isEmpty()) {
            throw new EmptyOrderNotAllowed(id);
        }
        status = OrderStatus.CONFIRMED;
    }

    public Money total() {
        return lines.stream()
            .map(OrderLine::subtotal)
            .reduce(Money.zero(Currency.getInstance("VND")), Money::add);
    }

    public OrderId id() {
        return id;
    }
}
```

This is a simplified example. In a real implementation, protect the list from external mutable access and clearly define rules for calculation, rounding, taxes, and discounts.

### 4.2. Repository Returning the Root Together with Its Lines

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    void save(Order order);
}
```

When `findById` returns an `Order`, the implementation must fully reconstitute the lines belonging to that `Order` if they participate in `confirm`, `total`, or related invariants.

```text
findById(orderId)
      |
      v
Load orders row
      |
      v
Load all order_lines for this order
      |
      v
Map rows to OrderLine entities
      |
      v
Reconstitute Order Aggregate
      |
      v
Return complete Order
```

Loading can be performed via joins, multiple queries within the same transaction, batch fetching, or document loading. The exact strategy depends on persistence, but the domain result must guarantee sufficient state for invariants.

### 4.3. Do Not Return an Order with Only Partial Lines

Suppose a query fetches only the first 20 lines:

```sql
SELECT *
FROM order_lines
WHERE order_id = :orderId
ORDER BY line_no
FETCH FIRST 20 ROWS ONLY;
```

This query may suit a preview screen, but it is insufficient to construct an `Order` Aggregate if the order has more than 20 lines and totals or confirmation rules depend on all lines.

If a use case only needs to view a subset, return an `OrderLinePage` or separate projection. If the use case needs to modify `Order`, the Repository must load the full state required for that behavior.

## 5. Referencing Other Aggregates by ID

### 5.1. Do Not Load Entire Related Aggregates

An `Order` may reference `CustomerId`, `ProductId`, `PaymentId`, or `ReservationId`. Those objects may belong to separate Aggregates or bounded contexts.

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private PaymentId paymentId;
}
```

`Order` does not need to hold the full `Customer`, `Product`, or `Payment` object just to record related identifiers. This avoids loading large graphs, reduces circular dependencies, and keeps data ownership in the right Aggregate.

### 5.2. When Data Outside the Aggregate Is Needed

The application service can query the corresponding context or Repository, then pass required outcomes into domain behavior. For example, when confirming an order:

1. Load the complete `Order` from `OrderRepository`.
2. Obtain the reservation result from Inventory per its contract.
3. Obtain the payment result from Payment per its contract.
4. Call `order.confirm(reservationStatus, paymentStatus)` or an appropriate behavior.
5. Save `Order` via `OrderRepository`.

The application service coordinates multiple data sources; `Order` decides solely based on necessary information and rules within its scope.

### 5.3. Snapshots Differ from Current References

`Order` often needs to store product name, unit price, and description at the time of purchase to preserve transaction history. That is a snapshot belonging to `Order`, not a reason to embed the entire `Product` Aggregate.

If a screen needs the current product name, query Product Catalog separately. If an invoice needs the name and price at placement time, use the snapshot saved with `Order`. These two needs have different semantics.

## 6. Repositories and ORMs: Loading Completely Without Arbitrary Fetching

### 6.1. Lazy Loading Can Cause Missing State

ORMs often support lazy loading to query associations only when accessed. This can optimize certain scenarios, but if an aggregate is returned after the persistence context closes, accessing a collection can trigger lazy initialization errors.

A more serious issue is that code may not realize a collection is merely an unloaded proxy. If domain behavior runs outside session scope, it can fail or force persistence logic to leak into the domain model.

A Repository should clearly define the fetch plan needed for the aggregate. When returning an Aggregate for business processing, the components needed for that behavior must be loaded within an appropriate retrieval/transaction boundary.

### 6.2. Eager Loading Every Relationship Is Also Not the Solution

Marking every relationship eager can cause each root load to pull in many tables and collections, producing cartesian products, duplicate rows in results, or N+1 queries on nested associations.

Instead of making everything eager, identify which members belong to the Aggregate and are needed for invariants. You can use:

- Fetch joins for a controlled set of associations.
- Batch fetching to reduce N+1 queries.
- Multiple intentional queries within the same transaction.
- Document mapping if the persistence model aligns with the aggregate.
- Separate projections for read queries not needing Aggregates.

Fetch optimizations must never alter Aggregate semantics. A fast query that returns incomplete state for write behavior is an incorrect optimization.

### 6.3. Avoiding N+1 When Loading Internal Collections

If a page needs to load multiple Aggregates, each with multiple lines, querying each collection individually can cause N+1 queries. Batch fetching or querying by a list of IDs can reduce round-trips.

However, when loading many Orders for a screen, full Aggregates are usually unnecessary. An aggregated projection can be more efficient and express the query intent directly.

### 6.4. Do Not Let the Domain Model Depend on the ORM Session

Domain methods should not implicitly query the database when accessing a property. For example, `order.total()` should not trigger a hidden query to load more lines. The Repository is responsible for loading state before returning the aggregate.

If behavior needs missing data, check whether that data truly belongs to the aggregate, whether the repository loaded insufficiently, or whether the aggregate boundary is wrong. Do not let lazy loading hide design decisions.

## 7. Repositories Must Ensure Consistent State Under Concurrent Updates

### 7.1. A Complete Aggregate Can Still Be Stale

A Repository may return all members of an Aggregate at read time. Yet if another process updates the Aggregate before the caller saves, the in-memory state may already be stale.

For example, two staff members both load an `Order` at version 5. The first updates the address and saves version 6. The second changes a line quantity based on version 5. Without concurrency control, the second operation could overwrite the first's changes or compute based on outdated data.

### 7.2. Optimistic Locking

A common approach is storing a version on the Aggregate and checking it on update:

```java
@Version
private long version;
```

On write, the persistence layer updates only if the current version still matches. If another process has updated it, the operation fails with an optimistic locking conflict. The application service can reload the Aggregate and ask the user to retry, or re-run the use case if safe.

Versioning must apply across the consistency boundary. If internal Aggregate data spans multiple tables, changes must be coordinated in the same transaction so one part is not updated without the other.

### 7.3. Pessimistic Locking and Transaction Isolation

For high-contention business workflows, pessimistic locks or stronger isolation levels can be used. This decision depends on requirements and load characteristics; holding locks too long can reduce throughput and cause deadlocks.

A Repository does not only "read enough data". The persistence flow must also ensure changes are written under mechanisms that protect invariants during concurrent updates.

### 7.4. Do Not Rely on Pre-Checks in the Application Service

Checking in the application service before loading or saving an Aggregate can improve user experience, but it does not replace invariants inside the root and concurrency control in persistence. A condition such as "order has not been canceled" must be checked on the state of the Aggregate being updated and saved with an appropriate version or lock.

## 8. A Repository Is Not a Query Service

### 8.1. The Command Side Needs Aggregates

When a use case mutates domain state, load the complete Aggregate via the Repository to invoke root behavior and protect invariants.

```java
public void changeQuantity(
    OrderId orderId,
    OrderLineId lineId,
    Quantity quantity
) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(() -> new OrderNotFound(orderId));

    order.changeLineQuantity(lineId, quantity);
    orderRepository.save(order);
}
```

### 8.2. The Query Side Can Return Projections

A reporting screen may need data from Order, Customer, and Fulfillment. Loading multiple Aggregates just to assemble data can be inefficient. A query service/read model can perform joins or read from a read database to return suitable DTOs.

```java
public record OrderListItem(
    OrderId orderId,
    String customerName,
    Money total,
    OrderStatus orderStatus,
    String latestShipmentStatus
) {}

public interface OrderReadService {
    Page<OrderListItem> search(OrderSearchCriteria criteria);
}
```

`OrderListItem` is not an Aggregate and must not be used to modify `Order` state. If the user selects a write action, the application loads the real Aggregate via the Repository.

### 8.3. CQRS Helps Separate the Two Needs

In CQRS, the write model focuses on Aggregate invariants and behavior; the read model can be optimized for screens, reports, or search.

```mermaid
flowchart TD
    C[Command / Write Use Case] --> R[OrderRepository]
    R --> A[Order Aggregate complete per invariants]
    A --> S[Save and commit]

    Q[Query / Read Screen] --> QS[OrderReadService]
    QS --> P[Projection / Read Model]
```

Complex CQRS is not required for every application. Simply keep the boundary clear: Aggregates serve write behaviors; projections serve read-only queries.

## 9. Designing Repository APIs in Domain Language

### 9.1. Common Methods

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    Order getRequired(OrderId id);

    void save(Order order);

    boolean existsById(OrderId id);
}
```

`findById` expresses the possibility of not being found. `getRequired` can be a convenience if the codebase standardizes exceptions when missing. `save` persists the root and all aggregate changes within an appropriate transaction.

Do not place every reporting search criterion into an aggregate repository. Queries like "count orders by month grouped by province" usually belong in a query service/read model.

### 9.2. Finders Based on Domain Concepts

Some finders belong on a Repository if they locate Aggregate Roots by a business concept:

```java
Optional<Order> findByOrderNumber(OrderNumber orderNumber);
Optional<Order> findOpenOrderFor(CustomerId customerId);
```

Be careful with `findOpenOrderFor`: if multiple open orders can exist, the method name and return type must reflect actual cardinality. Do not use a method name implying uniqueness when the domain allows multiple results.

### 9.3. Avoid Generic Repositories for Every Table

A `GenericRepository<T, ID>` with `save`, `delete`, and `findAll` can be useful at a technical layer, but if it becomes the sole domain API, callers can easily manipulate child entities or tables directly. A Repository should express the Aggregate Root and meaningful operations.

Repositories do not need to expose SQL, joins, table names, or fetch hints to the domain layer. Those details belong in the implementation.

## 10. Reconstitution: Restoring Complete Aggregates from Stored Data

### 10.1. Reconstitution Is Not Creation

When loading data, the Repository must reconstruct the Aggregate from stored state. It must preserve ID, status, value objects, child entities, and version. Do not invoke a business creation factory if doing so generates a new ID, resets status, or re-emits creation events.

```text
Database rows/documents
       |
       v
Persistence mapper
       |
       v
Reconstitute Aggregate Root + internal members
       |
       v
Return Aggregate to caller
```

### 10.2. Do Not Return Half-Reconstituted Aggregates

If stored data is missing a required member or cannot reconstruct a valid value object, the Repository must detect the data error and handle it per policy. Do not return a root with null collections or dummy members so the caller can continue.

Depending on the system, the error may be classified as corrupted data, incomplete schema migration, or persistence failure. Log sufficient information for investigation without exposing sensitive data.

### 10.3. Validation During Reconstitution

Not all current invariants can be applied verbatim to historical data. For instance, a new policy may require a field that older orders never stored. Mappers or migrations need an appropriate conversion strategy.

The Repository must ensure the aggregate is reconstituted in a state the current model can understand and process. If version compatibility is needed, perform explicit mapping/migration rather than silently fabricating incorrect defaults.

## 11. Testing Repositories Returning Complete Aggregates

### 11.1. Round-Trip Testing

An integration test should:

1. Create a valid Aggregate.
2. Save via the Repository.
3. End or clear the persistence context.
4. Reload by ID.
5. Verify the root and required internal members were restored.
6. Invoke a domain behavior requiring those members.
7. Save and reload again to confirm changes were persisted.

For example:

```java
@Test
void loadsOrderWithAllLinesNeededForConfirmation() {
    Order order = anOrderWithLines(3);
    orderRepository.save(order);
    entityManager.flush();
    entityManager.clear();

    Order loaded = orderRepository.findById(order.id()).orElseThrow();

    assertEquals(3, loaded.lineCount());
    loaded.confirm();

    orderRepository.save(loaded);
    entityManager.flush();
}
```

`clear()` prevents the ORM from returning the same object already sitting in the persistence context, thereby testing the actual reconstitution path from the database.

### 11.2. Testing Collection-Dependent Invariants

If totals or confirmation conditions depend on all order lines, create data with more lines than the default page size or fetch limit. Load the Aggregate and verify that behavior uses the full data.

### 11.3. Testing Against Unintended Loading of Other Aggregates

Inspect query counts or observe SQL to ensure loading `Order` does not accidentally pull in entire `Customer`, `Product`, `Payment`, and `Shipment` graphs. External aggregate references should be handled per use case.

### 11.4. Testing Concurrency

Create two transactions loading the same Aggregate version, modify independently, and save. Verify one transaction detects a conflict according to optimistic/pessimistic locking policy. If invariants span internal data across multiple tables, verify full rollback when part of the update fails.

### 11.5. Testing Separate Projections

Ensure read models carry data needed for screens without being used as Aggregate Roots. Write behaviors must load the complete Aggregate from the Repository.

## 12. Common Mistakes

**Loading only the Aggregate Root while omitting internal members needed for invariants.** The root may exist in memory without enough state to protect rules. Define fetch plans by behavior.

**Loading every relationship in the database.** This creates oversized object graphs, redundant queries, and cross-dependencies. Load only what belongs to the aggregate; reference other Aggregates by ID.

**Returning a partial DTO typed as an Aggregate.** Callers may invoke write behaviors on incomplete data. Use projections/read models with separate types.

**One Repository per table.** Domain repositories usually work with roots. Child tables are saved alongside the root via the persistence adapter.

**Using lazy loading as the default strategy without considering session lifecycle.** Domain methods may trigger hidden queries or fail once the session closes. Repositories should load required state before returning the Aggregate.

**Eager loading everything.** Over-fetching can cause N+1 queries, cartesian products, and memory pressure. Choose fetch strategies based on invariants and use cases.

**Assuming a complete Aggregate needs no concurrency control.** Data may already be stale by the time of save. Use versioning/locking and appropriate transactions.

**Repositories coordinating multiple Aggregates.** A Repository loads/saves one aggregate root. Application services or process managers coordinate cross-aggregate workflows.

**Calling creation factories when loading data.** Reconstitution must preserve saved IDs, status, and history without re-firing creation actions.

**Using Repositories for all reporting queries.** Query services/read models are better suited when only projections or multi-aggregate data are needed.

## 13. Process for Designing Invariant-Driven Repositories

You can apply the following process:

```mermaid
flowchart TD
    A[Select Aggregate Root] --> B[List behaviors and invariants]
    B --> C[Identify internal members needed per invariant]
    C --> D[Distinguish other Aggregates and reference data]
    D --> E[Design Repository to load root with required internal state]
    E --> F[Design fetch plan and transactions]
    F --> G[Add concurrency control]
    G --> H[Design separate projections for queries]
    H --> I[Test round-trip, invariants, and concurrency]
```

Questions to answer:

1. Which Aggregate Root is being loaded?
2. Which write behaviors will be invoked after loading?
3. Which invariants must those behaviors protect?
4. Which internal members participate in the invariants?
5. Are any collections partially loaded or paginated?
6. Which data actually belongs to other Aggregates and should be kept only by ID?
7. Which data is read-only and should be a projection?
8. Within which transaction/session does the Repository guarantee complete reconstitution?
9. Which mechanism detects concurrent updates?
10. Are there tests proving a reloaded Aggregate still protects invariants properly?

## 14. Checklist

Before finalizing a Repository for an Aggregate, check:

- [ ] Repository works with the Aggregate Root, not an arbitrary table.
- [ ] Behaviors and invariants the Aggregate must protect have been listed.
- [ ] All internal members required for invariants are completely loaded.
- [ ] No collection is limited or paginated and then treated as complete state.
- [ ] Other Aggregates are referenced by ID or appropriate snapshots.
- [ ] Repository does not load full object graphs of other contexts.
- [ ] Queries/projections are separated from Aggregates used for write behaviors.
- [ ] Fetch plans do not cause N+1 queries or excessive eager loading.
- [ ] Domain methods do not trigger hidden lazy queries.
- [ ] Reconstitution preserves ID, status, and historical data.
- [ ] Transactions and concurrency control protect multi-table updates of the same Aggregate.
- [ ] Repository does not emit domain events or perform side effects outside persistence responsibility.
- [ ] Tests cover round-trip, invariants, full collections, and concurrency.

## 15. Self-Check Questions

1. Why should a Repository return an Aggregate Root instead of a child entity queried from a separate table?
2. Does "complete Aggregate" mean loading all other referenced Aggregates?
3. If `Order.confirm()` needs to check all order lines, can the Repository load only the first 20 lines?
4. Why should a projection for a list screen not be used to update `Order`?
5. When should `CustomerId` be kept instead of a direct reference to the `Customer` Aggregate?
6. What issues can lazy loading cause when an Aggregate is returned outside a persistence session?
7. Why might a completely loaded Aggregate still need optimistic locking?
8. What must a Repository do differently from a factory when reconstituting an Aggregate from the database?

**Suggested Answers:**

- Question 1: The Aggregate Root controls the behaviors and invariants of internal members. Accessing child entities directly can bypass those rules.
- Question 2: No. It only needs to be complete within the Aggregate boundary. Other Aggregates are typically referenced by ID and queried separately when a use case needs them.
- Question 3: No, if invariants or behaviors depend on all lines. Limited queries are only suitable for projections or read pages.
- Question 4: A projection may lack internal state and does not protect invariants. It is strictly for reading; write behaviors must load the real Aggregate.
- Question 5: When `Customer` is a separate Aggregate and `Order` only needs to identify the customer. Using an ID reduces coupling and avoids pulling `Customer`'s object graph into `Order`.
- Question 6: Hidden queries, N+1 queries, or lazy initialization errors when the session closes may occur. The Repository should load necessary parts before returning the Aggregate.
- Question 7: The Aggregate could be updated by another transaction after read time. Versioning/locking detects stale state and prevents overwriting changes.
- Question 8: A factory creates a new lifecycle and applies creation rules; a Repository restores saved identity, state, and members without re-running creation actions.

## Conclusion

A Repository must return the Aggregate Root together with all internal state needed for domain behaviors to protect invariants accurately. "Completeness" is determined by the consistency boundary and use case, not by every relationship in the database. Other Aggregates should be referenced by ID or snapshot; read-only queries should use separate projections. Combining proper fetch plans, accurate reconstitution, transactions, and concurrency control allows Repositories to support the domain model without leaking persistence details into business behavior.
