# N+1, Fetch Plans, and the Cost of Large Aggregates

In Domain-Driven Design (DDD), an Aggregate defines the consistency boundary of a group of domain objects. In Java Persistence API (JPA) and ORMs like Hibernate, an Aggregate is often mapped as an object graph of Entities and relationships. However, the fact that an object relates to many other objects does not mean every query needs to load that entire graph.

A query can look simple in Java yet generate huge amounts of SQL. The classic case is the **N+1** problem: the application loads a list with one query, and then the ORM issues an extra query per element when code accesses a lazy relationship. Conversely, loading too many relationships at once can produce massive join results, duplicate rows, and heavy memory consumption.

This lesson explains how to identify N+1 queries, design fetch plans per use case, choose among join fetch, `EntityGraph`, batch fetching, and DTO projections, handle pagination with collections, and evaluate the cost of overly large Aggregates. The goal is for the domain model to maintain clear business boundaries while queries load only the data required for each operation.

## 1. Why Care About Fetch Plans?

### 1.1. An object graph does not mean a single query

Suppose a sales system has `Order` and `Customer`. An `Order` references one `Customer`:

~~~java
@Entity
public class Order {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    // ...
}
~~~

In code, accessing the customer looks like simply reading an attribute:

~~~java
List<Order> orders = orderRepository.findRecentOrders();

for (Order order : orders) {
    System.out.println(order.getCustomer().getName());
}
~~~

Yet the ORM may execute:

1. One query to load the list of Orders.
2. One query to load the Customer for the first Order.
3. One query to load the Customer for the second Order.
4. Continuing until all required Customers are loaded.

If there are 100 orders and each references a distinct customer, the total queries can approach 101. If multiple orders reference the same `Customer` and the persistence context already manages that `Customer`, the ORM may reuse the loaded instance; thus, the actual query count depends on data distribution and first-level caching.

### 1.2. N+1 is a data-access round-trip problem

N+1 describes a query pattern:

- Load an initial collection with one query.
- For each element in the collection, issue an additional query to fetch related data.

Example:

~~~sql
-- First query: load recent orders
SELECT id, customer_id, status, created_at
FROM orders
ORDER BY created_at DESC;

-- Afterward the ORM may run one query per customer
SELECT id, name
FROM customers
WHERE id = ?;
~~~

If N is the number of orders processed, total queries can reach 1 + N. As N grows, network latency, SQL parsing overhead, query planning, and round trips increase accordingly.

N+1 is not limited to to-one relationships. It also arises when loading a list of parents and sequentially accessing child collections, or when code calls a repository inside a loop.

### 1.3. Fewer queries are not automatically faster

You can eliminate N+1 by joining every relationship into a single SQL statement. However, joining multiple collections can multiply result rows by the product of the collection sizes.

For example, an `Order` has 10 `OrderLine` items and each `OrderLine` has 4 `Discount`s. Joining both collections can produce around 40 rows for a single `Order` before the ORM reconstructs the object graph. Across many Orders, duplicate data grows rapidly.

Therefore, the goal is not merely minimizing SQL query count. You must balance:

- Number of round trips.
- Number of rows and columns returned.
- Row duplication from joins.
- Memory required to assemble the object graph.
- Pagination capability.
- Consistency level required by the use case.

## 2. How Does N+1 Form?

### 2.1. Example with a to-one relationship

Suppose `Order` has a `ManyToOne` relationship to `Customer` configured as `LAZY`.

~~~java
@Entity
@Table(name = "orders")
public class Order {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    public Customer getCustomer() {
        return customer;
    }
}
~~~

Repository:

~~~java
public interface OrderRepository
    extends JpaRepository<Order, Long> {

    List<Order> findTop100ByOrderByCreatedAtDesc();
}
~~~

Application service:

~~~java
public List<OrderSummary> recentOrderSummaries() {
    List<Order> orders =
        orderRepository.findTop100ByOrderByCreatedAtDesc();

    return orders.stream()
        .map(order -> new OrderSummary(
            order.getId(),
            order.getCustomer().getName()
        ))
        .toList();
}
~~~

The repository query loads 100 Orders. When the mapper calls `getCustomer().getName()`, Hibernate may load each `Customer` individually. If the 100 Orders have 100 distinct Customers not yet in the persistence context, total SQL statements can be 101.

### 2.2. Example with a collection

`Order` may hold a list of order lines:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();
~~~

Code:

~~~java
List<Order> orders = orderRepository.findAll();

for (Order order : orders) {
    int lineCount = order.getLines().size();
    // ...
}
~~~

The first query loads the Orders. Each call to `getLines()` can trigger a separate query to load the corresponding collection. For N Orders, total queries can reach 1 + N.

### 2.3. N+1 can be hidden by mappers and serializers

N+1 does not always appear on the query line itself. It can be triggered deeper down in:

- MapStruct or custom mappers.
- DTO assemblers.
- Template rendering.
- JSON serializers.
- Logging calling `toString()` and inadvertently traversing relationships.
- Code computing values or checking collections.

An endpoint may load `Order` properly, yet the serializer accesses `customer.address` and `order.lines`, firing queries much later.

Therefore, observe the entire flow from use case entry until data becomes a response, not just the repository method.

### 2.4. EAGER is not a universal fix

Changing `LAZY` to `EAGER` may trigger relationship queries earlier, yet does not guarantee the ORM will use a single join. Under certain fetch plans, the ORM may still emit extra selects per association.

`EAGER` can also force use cases that do not need those relationships to load redundant data. Thus, do not fix N+1 by switching every relationship to `EAGER`. Determine the data required for each use case and declare a corresponding fetch plan.

## 3. What Is a Fetch Plan?

### 3.1. A fetch plan describes the data to load for a use case

A fetch plan defines which associations or attributes must be loaded when executing a specific operation.

Example:

| Use Case | Data Needed |
|---|---|
| Display order list | Order ID, status, creation date, Customer name |
| View order details | Order, Customer, OrderLine |
| Cancel order | Order and data needed to verify cancellation policy |
| Revenue report | Aggregated columns, without building full Entities |
| Batch-process orders | Only relationships needed for the processing step, in chunks |

The same Aggregate may require different fetch plans. There is no single loading configuration optimal for every use case.

### 3.2. Distinguishing mapping fetch from use-case fetch

Mapping fetch describes the default of a relationship in the ORM. Use-case fetch describes the data needed for a specific query.

In JPA:

- **LAZY**: the association is loaded when accessed, if the provider can defer loading.
- **EAGER**: the association must be available when the Entity is loaded per the persistence contract; the provider may use joins or extra selects.

`FetchType` is mapping metadata. It is not a complete tool for optimizing all queries. Concrete fetch plans should be expressed in repository queries, `EntityGraph`s, or projections tailored to use-case needs.

### 3.3. Start with LAZY for associations

For associations that can substantially grow the object graph, `LAZY` generally helps avoid loading unnecessary data. JPA defines defaults:

- `OneToMany` and `ManyToMany` are `LAZY`.
- `ManyToOne` and `OneToOne` default to `EAGER` if unspecified.

Consequently, many teams explicitly declare `LAZY` on `ManyToOne` and `OneToOne` to prevent accidentally loading relationships in queries that do not need them.

However, `LAZY` does not solve N+1 by itself. It only defers loading. If code accesses associations in a loop, N+1 can still occur. Combine `LAZY` with an appropriate fetch plan.

### 3.4. Fetch plans do not alter domain ownership

Querying `Order` together with `Customer` does not mean `Order` owns `Customer`'s lifecycle. ORM mapping expresses storage relationships and loading strategies; it does not determine Aggregate boundaries.

DDD defines boundaries based on invariants and business ownership. Fetch plans serve use-case queries. Never merge Aggregates just so data can be joined in a single SQL query.

## 4. Using `JOIN FETCH` for Relationships Read Together

### 4.1. Join-fetching to-one relationships

If the order list screen always needs the customer name, `Order` and `Customer` can be loaded in the same query:

~~~java
public interface OrderRepository
    extends JpaRepository<Order, Long> {

    @Query("""
        select o
        from Order o
        join fetch o.customer
        where o.createdAt >= :from
        order by o.createdAt desc
        """)
    
    List<Order> findRecentWithCustomer(@Param("from") Instant from);
}
~~~

Hibernate may generate SQL similar to:

~~~sql
SELECT o.id, o.status, o.created_at,
       c.id, c.name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.created_at >= ?
ORDER BY o.created_at DESC;
~~~

One round trip fetches both `Order` and `Customer`. This fits when the association is needed in the result and row counts do not multiply excessively.

Using `JOIN` instead of `LEFT JOIN` means only Orders with a matching `Customer` are returned. If the relationship is nullable and you still want Orders without a `Customer`, consider `LEFT JOIN FETCH`.

### 4.2. Join-fetching a collection

If a detail page always needs order lines, the collection can be fetched:

~~~java
@Query("""
    select distinct o
    from Order o
    left join fetch o.lines
    where o.id = :id
    """)
Optional<Order> findDetailById(Long id);
~~~

An `Order` has multiple `OrderLine` items, so the SQL result has multiple rows for the same `Order`. The `DISTINCT` keyword requests non-duplicate entity results in JPQL. How Hibernate processes `distinct` and deduplication varies across versions; inspect the actual SQL and behavior of your provider.

Join-fetching a collection usually suits querying details of a moderately sized Aggregate. It is not suited by default for lists of many Aggregates.

### 4.3. Avoid joining multiple large collections in one query

Suppose `Order` has `lines` and `payments`. Join-fetching both collections can create a Cartesian product of rows:

- 5 order lines.
- 3 payments.
- May produce 15 result rows for a single `Order`.

If each `Order` has multiple collections, duplicated data grows rapidly. Hibernate may also reject simultaneously fetching multiple bag collections depending on mapping and version.

Consider:

- Fetch-joining to-one relationships.
- Fetching one needed collection.
- Using batch fetching for other collections.
- Running a second query to load related data.
- Using a DTO projection if only display data is needed.

Two well-planned queries are usually better than one giant query returning huge amounts of duplicated rows.

## 5. Using `EntityGraph` to Declare Data to Load

### 5.1. `EntityGraph` declares associations to fetch

JPA `EntityGraph` lets you declare which associations to load for a query without writing full JPQL join fetches.

With Spring Data JPA:

~~~java
@EntityGraph(attributePaths = {"customer"})
List<Order> findByStatus(OrderStatus status);
~~~

To also load `lines`:

~~~java
@EntityGraph(attributePaths = {"customer", "lines"})
Optional<Order> findDetailById(Long id);
~~~

`EntityGraph` is useful when reusing repository methods while varying fetch plans. The provider decides the exact execution strategy; check the SQL to see whether it joins or issues extra queries.

### 5.2. Fetch graph and load graph

JPA defines two ways to apply an `EntityGraph` via hints:

- **fetchgraph**: specified attributes are fetched; other attributes follow fetch-graph rules and are typically treated as `LAZY` for that query.
- **loadgraph**: specified attributes are fetched; other attributes retain their mapping's fetch behavior.

Spring Data supports `@EntityGraph` and lets you specify the type if needed. Understand these semantics when mappings contain `EAGER` associations, and avoid assuming `EntityGraph` always produces a single SQL query.

### 5.3. `EntityGraph` does not solve every problem

`EntityGraph` can still lead to large collection joins, duplicated rows, or pagination limits. It is a way to describe a fetch plan, not a guarantee of a specific SQL shape or cost.

Use `EntityGraph` when it clarifies the data a use case needs. If exact control over the SQL statement is required, projections or explicit JPQL queries may fit better.

## 6. Batch Fetching and Subselect Fetching

### 6.1. Batch fetching reduces lazy queries

Batch fetching allows the ORM to load multiple associations or collections in grouped queries instead of one query per Entity.

For example, instead of:

~~~sql
SELECT * FROM customers WHERE id = 1;
SELECT * FROM customers WHERE id = 2;
SELECT * FROM customers WHERE id = 3;
SELECT * FROM customers WHERE id = 4;
~~~

Hibernate can batch the IDs:

~~~sql
SELECT * FROM customers
WHERE id IN (1, 2, 3, 4);
~~~

With a batch size of 32, if 100 associations must be loaded, queries can drop from nearly 100 down to around 4, depending on actual IDs, caching, and how the ORM groups proxies/collections.

### 6.2. Configuring `@BatchSize`

Hibernate provides the annotation:

~~~java
@Entity
@BatchSize(size = 32)
public class Customer {
    // ...
}
~~~

Or placed on a collection:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<OrderLine> lines = new ArrayList<>();
~~~

A default batch fetch size can also be configured at the `SessionFactory` level. Batch size is a parameter to benchmark; there is no single right number for every system.

### 6.3. Batch fetching fits when LAZY must be kept

Batch fetching is helpful when:

- The initial list has many Entities.
- Code may need to access associations across many elements.
- Joining full collections into one massive result is undesirable.
- A few batched queries are acceptable instead of a single query.

It is especially helpful for to-one associations or lazy collections accessed in a processing flow. Still, if a use case needs only a few columns, a DTO projection may remain cheaper than loading an Entity graph.

### 6.4. Subselect fetching

Hibernate can use subselect fetching to load collections for multiple parent Entities using a query derived from the original parent query, rather than one query per parent.

This mechanism can be helpful when a set of parent Entities is loaded and collections on many elements will be accessed. It depends on the provider, mapping, and original query; inspect the SQL and measure performance in realistic scenarios.

## 7. Using DTO Projections When a Full Aggregate Is Unneeded

### 7.1. Reading data does not require constructing Entities

A list screen might only need:

- Order ID.
- Status.
- Customer name.
- Total amount.
- Creation timestamp.

Loading full `Order`, `Customer`, and `OrderLine` graphs just to display a few fields forces the ORM to build an unnecessary object graph.

DTO projections query only the columns required:

~~~java
public record OrderSummary(
    Long orderId,
    String customerName,
    OrderStatus status,
    BigDecimal total,
    Instant createdAt
) {
}
~~~

Repository:

~~~java
@Query("""
    select new com.example.orders.OrderSummary(
        o.id,
        c.name,
        o.status,
        o.total,
        o.createdAt
    )
    from Order o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc
    """)
List<OrderSummary> findSummariesByStatus(
    OrderStatus status
);
~~~

This is a data-projection query for reads. It avoids loading the full Entity graph and will not trigger lazy loading from the DTO as long as the DTO holds only scalar/value fields.

### 7.2. Projections align with query models

In DDD, the write model and read model can have different requirements:

- Commands need the Aggregate to check invariants and transition state.
- Queries usually only need formatted data for screens or reports.

Not every query needs to call a repository to load an Aggregate and convert it to a DTO. Dedicated projections, query services, or read models can be used when appropriate.

### 7.3. Do not use projections to replace Aggregates when behavior is needed

If a use case must confirm, cancel, or modify an order, load the Aggregate authorized to perform the behavior and enforce invariants. Never fetch a DTO and directly update tables to bypass ORM overhead.

Projections optimize reads. Business mutations must still go through the model owning the state.

## 8. Pagination and Collection Fetching

### 8.1. Why do collection fetch joins complicate pagination?

Pagination normally applies `LIMIT`/`OFFSET` to SQL results. When joining a collection, a single parent Entity can appear across multiple rows.

For example, an `Order` with 10 `OrderLine` items occupies 10 SQL rows. If the database limits to 20 rows, the result might contain only two Orders instead of the 20 Orders the user expects.

Some ORMs may load the entire result set and paginate in memory when combining collection fetch joins with pagination. That consumes memory and can produce warnings or poor performance.

### 8.2. List pages: fetch to-one or use projections

For list pages, prefer:

- DTO projections selecting only the needed columns.
- Join-fetching needed to-one relationships.
- Batch fetching if accessing collections on page elements is required.
- Avoiding join-fetching large collections on paginated queries.

### 8.3. Two-step approach: fetch page IDs first, then load details

A common pattern:

Step 1: fetch the IDs of Orders belonging to the page:

~~~java
@Query("""
    select o.id
    from Order o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """)
Page<Long> findPageOfIds(
    OrderStatus status,
    Pageable pageable
);
~~~

Step 2: load those Orders along with the required collection:

~~~java
@Query("""
    select distinct o
    from Order o
    left join fetch o.lines
    where o.id in :ids
    """)
List<Order> findWithLinesByIdIn(
    Collection<Long> ids
);
~~~

Then reorder results to match the page's ID order, since `IN` does not guarantee preserving input order.

This issues two controlled queries: one to paginate IDs and one to hydrate data for the selected IDs. Handle empty pages and keep `IN` list sizes within database limits.

### 8.4. Keyset pagination for large datasets

With large datasets and deep pagination, `OFFSET` grows increasingly expensive. Keyset pagination uses values from the last record of the previous page as the starting point for the next page.

Example sorting by `createdAt` and `id`:

~~~sql
SELECT id, status, created_at
FROM orders
WHERE status = ?
  AND (
      created_at < ?
      OR (created_at = ? AND id < ?)
  )
ORDER BY created_at DESC, id DESC
FETCH FIRST 50 ROWS ONLY;
~~~

A deterministic sort order and matching index are required. Keyset pagination suits infinite scroll or sequential batch reads, though it does not support jumping to arbitrary page numbers like `OFFSET` does.

## 9. The Cost of Large Aggregates

### 9.1. An Aggregate is a consistency boundary, not the entire tree of related objects

A common mistake is treating every related object as needing to live inside a single Aggregate. This causes Aggregates to grow continuously and forces the ORM to load large amounts of data for simple behaviors.

An Aggregate should contain the parts that must be protected together by invariants. Objects related merely via reference or workflow can belong to separate Aggregates.

For instance, `Order` may own `OrderLine` because total amount, status, and line-editing rules must be protected inside the order boundary. However, `Customer`, `Product Catalog`, `Payment`, and `Shipment` typically have independent lifecycles and responsibilities; `Order` can store IDs or needed snapshots instead of embedding the full object graph.

### 9.2. Large Aggregates increase loading costs

An Aggregate with thousands of child Entities can cause:

- Many SQL rows and large amounts of data transferred over the network.
- Increased object graph hydration time.
- Higher memory pressure and garbage collection overhead.
- Longer persistence context lifetimes.
- Greater risk of N+1 if deep relationships are accessed.
- Difficulty paginating or partially processing collections.

Even when modifying one small attribute, the ORM may have to load extensive data if the mapping or behavior requires the entire collection.

### 9.3. Large Aggregates increase write costs

A large Aggregate can:

- Increase the number of rows to insert/update/delete.
- Lengthen transaction duration.
- Increase optimistic lock conflicts if multiple operations update the Root simultaneously.
- Increase database lock contention.
- Make retries costly because extensive data must be reloaded and recalculated.

If two use cases modify two independent parts of a massive Aggregate yet both bump the Root's version, they will conflict even without touching the same child. That signals a need to revisit consistency boundaries or update patterns.

### 9.4. Do not split an Aggregate just because it has many attributes

An Aggregate with many fields is not necessarily too large. What matters is the count of related objects, invariants, volume of data loaded, and update contention.

Conversely, an Aggregate with few fields yet an unbounded collection can become very expensive. Evaluate data volume and behavior over time, not simply the number of class fields.

## 10. When Should a Large Aggregate Be Split?

### 10.1. Check invariants before splitting

Ask:

- Which children must be modified together with the Root to uphold invariants?
- Does any behavior need to read or update the entire collection?
- Does a child have an independent lifecycle?
- Can a child be referenced by ID instead of by object?
- If updated asynchronously, can the business tolerate a pending state?

If two groups of data do not require atomic updates together and have separate ownership, they may be two distinct Aggregates.

### 10.2. Replace object relationships with ID references

Instead of `Order` holding a direct reference to a large `Customer` object, store `CustomerId`:

~~~java
public class Order {

    private OrderId id;
    private CustomerId customerId;

    // ...
}
~~~

When needing to display the customer's name, a query service fetches `Customer` info via projection or a separate query. When confirming an order, `Order` uses only snapshot data or required fields per policy.

ID references clarify Aggregate boundaries and avoid loading an entire object graph simply because a conceptual relationship exists.

### 10.3. Use snapshots when history must preserve values at transaction time

An `OrderLine` may need to retain the product name, unit price, and description at order placement time. If it only references `ProductId` and always reads current catalog data, order history would shift whenever the catalog updates names or prices.

A snapshot is data intentionally copied to preserve historical meaning. It is not a reason to embed the entire `Product` Aggregate inside `Order`.

### 10.4. Accept eventual consistency when appropriate

After splitting Aggregates, changes may no longer reside in a single transaction. A workflow can use Domain Events, a Process Manager, or a Saga to coordinate.

For example, `Order` is confirmed first and emits `OrderConfirmed` so Fulfillment creates a job. If Fulfillment rejects it, the workflow requires handling states and compensating actions per policy.

Do not split if an invariant strictly requires atomic enforcement and no suitable design alternative exists. Conversely, do not maintain a giant Aggregate solely to keep every change inside one transaction.

## 11. Choosing a Fetch Strategy by Use Case Type

| Need | Usually Suitable Strategy | Things to Watch |
|---|---|---|
| Details of one Order with a moderate collection | `JOIN FETCH` or `EntityGraph` | Monitor row count after joins |
| List of Orders with Customer | To-one join fetch or DTO projection | Avoid loading unneeded collections |
| List of Orders with many order lines | DTO projection or batch fetch | Do not join large collections when paginating |
| Batch-processing many Aggregates | Batch size, chunking, projections | Bound persistence context and transactions |
| Aggregate summary reports | SQL/JPQL aggregation or projection | Do not hydrate full Entities |
| State-changing commands | Load enough Aggregate to enforce invariants | Control transactions and versions |
| Screens needing multiple data sources | Query service/read model | Do not force one Aggregate to own all data |

These are starting points. Measure queries and inspect real data before making final decisions.

## 12. Detecting and Diagnosing N+1

### 12.1. Enable SQL logging in development

With Hibernate, enable SQL and bind parameter logging in development or test profiles. Example Spring Boot configuration:

~~~properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Logger names may vary by Hibernate version. Bind parameter logs can contain sensitive data; never enable them casually in production or share unsanitized logs.

### 12.2. Observe SQL statement counts per use case

When invoking an endpoint or use case, check:

- How many `SELECT` statements execute?
- Which statements repeat with different IDs?
- Are queries firing inside loops?
- Are relationships loaded that the response never uses?
- Is the returned row count unusually large?

A sequence of identical queries differing only by ID parameter is a clear sign of N+1.

### 12.3. Use Hibernate Statistics or observability tools

Hibernate Statistics can report entity loads, collection fetches, query executions, and cache hits. Tools such as datasource proxies or APMs also help inspect query counts and durations.

Do not measure query count alone. A single join query can run slower than several small queries if it generates huge row counts or lacks indexes.

### 12.4. Inspect execution plans and indexes

Once slow SQL is identified, check the database execution plan:

- Are appropriate indexes used?
- Does the join create high cardinality?
- Are filter predicates selective?
- Are there expensive sorts or scans?
- Do estimated row counts diverge wildly from actual row counts?

N+1 is a data-access layer problem, yet indexes and execution plans still determine each query's cost.

### 12.5. Be careful when asserting query counts in tests

Integration tests can assert query counts to catch N+1 regressions. However, query counts can shift due to caching, flushing, ORM version, or test setup.

When asserting query counts:

- Use a database and configuration close to production.
- Clear or control the persistence context before measuring.
- Disable or control caches if measuring real queries.
- Separate setup queries from the queries under test.
- Verify scaling behavior as item counts grow, not just a rigid magic number without context.

A test running with N=1 will not expose N+1. Use multiple items and verify query count does not grow linearly with N for the chosen fetch plan.

## 13. Process for Optimizing a Use Case with N+1

Follow these steps:

1. Identify the use case and the data actually needed in the output.
2. Reproduce with a dataset large enough to make query growth visible.
3. Enable SQL logging or query metrics to spot repeated queries.
4. Identify which associations are accessed late.
5. Choose a strategy: join fetch, `EntityGraph`, batch fetching, or DTO projection.
6. Check pagination and row counts after joins.
7. Re-measure query count, latency, data transferred, and memory.
8. Run behavioral tests to ensure business results remain unchanged.
9. Document the fetch plan at the repository/use case to avoid relying on accidental access.

Do not optimize based on assuming one query is always faster than multiple queries. Use measurements and representative data.

## 14. Common Mistakes

### Switching all relationships to EAGER

This can load redundant data and still fail to stop the provider from issuing multiple selects. Use fetch plans per use case.

### Join-fetching all collections

Joining multiple collections creates a Cartesian product of rows, duplicate data, and may hit Hibernate bag limitations. Pick needed collections and consider batching or separate queries.

### Using collection fetch joins with pagination

Paginating over joined rows may not correspond to the desired number of Aggregates. Use projections, paginate IDs first and fetch details in a follow-up query, or use batch strategies.

### Using one repository method for every screen

A query loading details may not fit a list view. Separate queries by need and name them clearly.

### Loading an Aggregate just to display a few columns

DTO projections are usually cheaper when Aggregate behavior or invariants are not needed.

### Splitting Aggregates solely to reduce query counts

Aggregate boundaries must rest on invariants and business ownership. Query optimization must not compromise rule protection.

### Keeping massive Aggregates to avoid eventual consistency

Overly large Aggregates cause lock contention and heavy data loads. If parts can evolve independently, consider splitting and coordinating via policy.

### Accessing lazy associations outside a transaction

Lazy loading can fail once the persistence context closes. Do not rely on Open Session in View to mask unclear fetch plans. Load needed data inside the use case and convert to DTOs.

### Measuring only query counts

A single massive query can still be very slow. Track row counts, latency, execution plans, memory, and network payload.

## 15. Practical Exercise: Optimizing an Order Screen

A sales system has:

- `Order` references `Customer`.
- `Order` has a collection of `OrderLine`.
- Each `OrderLine` references `Product`.
- `Order` has a collection of `Payment`.
- The list screen displays order ID, customer name, status, total amount, and line count.
- The detail screen displays each order line, product name, and payment history.

Perform the following:

1. Write the current query and observe SQL when loading a list of 50 orders.
2. Identify which relationships trigger N+1.
3. Propose a DTO projection for the list screen.
4. Propose a fetch plan for a single Order's detail screen.
5. Explain why `lines` and `payments` should not be simultaneously join-fetched for lists.
6. Design ID-first pagination followed by loading collections if needed.
7. Measure query counts, row counts, and latency before/after.
8. Evaluate whether the `Order` Aggregate currently holds objects that need independent lifecycles.

### 15.1. Hint for the list screen

A projection might include:

~~~java
public record OrderListItem(
    Long id,
    String customerName,
    OrderStatus status,
    BigDecimal total,
    Instant createdAt,
    Long lineCount
) {
}
~~~

The query can use a to-one join and a count:

~~~java
@Query(
    value = """
    select new com.example.orders.OrderListItem(
        o.id,
        c.name,
        o.status,
        o.total,
        o.createdAt,
        count(line)
    )
    from Order o
    join o.customer c
    left join o.lines line
    where o.status = :status
    group by o.id, c.name, o.status, o.total, o.createdAt
    order by o.createdAt desc
    """,
    countQuery = "select count(o) from Order o where o.status = :status"
)
Page<OrderListItem> findOrderList(
    OrderStatus status,
    Pageable pageable
);
~~~

Depending on the database and JPA provider, paginated queries may need a dedicated count query or further tuning. Inspect actual SQL and ensure counts are not multiplied if additional collections are joined.

### 15.2. Hint for the detail screen

For one `Order` ID, load `Customer` and `Lines` in one fetch plan, then load `Payments` in a second query if needed. This avoids a Cartesian product between the two collections.

If `Product` only needs a display name, use a separate projection for the `Product` IDs in `OrderLine`. If product names at order placement time must be preserved, store a snapshot on `OrderLine` per historical policy rather than depending on the current Catalog name.

## 16. Fetch Plan and Aggregate Design Checklist

Before finalizing a persistence use case, verify:

- The exact data required by the use case is identified.
- `LAZY`/`EAGER` mappings of involved associations are understood.
- No N+1 queries occur when processing representative datasets.
- Fetch joins are used only for appropriate associations with bounded cardinality.
- Multiple large collections are not joined without careful consideration.
- `EntityGraph` behavior is verified with real SQL.
- Batch fetching uses a benchmarked batch size.
- DTO projections are used for read-only queries.
- Pagination is not distorted by collection joins.
- Persistence contexts are not held open excessively in batches.
- Aggregate boundaries rely on invariants and ownership, not solely ORM relationships.
- Aggregates do not load unbounded collections for every behavior.
- Objects with independent lifecycles are referenced by ID when appropriate.
- Snapshots are used when historical data must be preserved.
- Query counts, row counts, latency, and execution plans have been reviewed.
- Integration tests or performance checks are in place to catch regressions.

## Conclusion

N+1 arises when an application loads a collection and inadvertently issues extra queries per element while traversing associations. Fetch plans specify which data needs loading for each use case. `JOIN FETCH`, `EntityGraph`, batch fetching, and DTO projections offer different trade-offs, each with its own costs and limits.

In DDD, an Aggregate is an invariant-protection boundary, not a directive for the ORM to load an entire tree of related objects. Overly large Aggregates inflate read, write, memory, and update-contention costs. When optimizing, keep ownership and business rules clear, choose query strategies based on real needs, and measure both query counts and processed data volume.
