# Distinguishing Repositories from DAOs and Table-Based CRUD Operations

In software development, Repositories, DAOs, and CRUD functions can all appear in the data access layer. They often participate together in reading and writing data, yet represent different perspectives on responsibility.

In Domain-Driven Design (DDD), a **Repository** provides a way to retrieve and store Aggregates in the language of the domain model. Callers work with `Order`, `Customer`, or another Aggregate Root without needing to know whether data is stored in relational tables, a document store, or another mechanism.

A **DAO (Data Access Object)** focuses on accessing a data source. A DAO typically reflects storage structures, queries, tables, views, or persistence operations. A set of table-based CRUD functions typically provides create, read, update, and delete operations directly on records.

Repositories and DAOs can collaborate within the same architecture: the Repository expresses a contract aligned with the domain, while its implementation may use one or more DAOs to read and write data. However, renaming a CRUD class to `OrderRepository` does not automatically turn it into a DDD Repository. What matters is which model the abstraction protects and at what business level it provides operations.

## Learning Objectives

After this lesson, you will be able to:

- Explain what a Repository is in DDD and its role with respect to Aggregate Roots.
- Distinguish between Repositories, DAOs, and table-based CRUD functions.
- Recognize why an interface that merely renames `insert`, `update`, and `delete` may not be a domain Repository.
- Design Repositories around the identity and lifecycle of an Aggregate.
- Understand how a Repository implementation collaborates with DAOs or an ORM.
- Distinguish business queries from reporting/read-model queries.
- Place transaction boundaries at appropriate locations.
- Review anti-patterns such as one repository per table or letting the domain depend on SQL.

## 1. Three Perspectives on Data Access

### Repository: Accessing Aggregates Through the Domain Model

A Repository is an abstraction that allows finding and saving Aggregate Roots. It is usually designed to feel like an in-memory collection of Aggregates: callers ask to find an `Order` by ID, add, or save an `Order` after modifying it.

For example:

- `OrderRepository` finds and saves `Order`.
- `CustomerRepository` finds and saves `Customer`.
- `ShipmentRepository` finds and saves `Shipment`.

A Repository does not necessarily have to provide all CRUD operations. It should provide only the operations needed for the application to work with the Aggregate in domain language. Whether an Aggregate can be deleted or only closed/canceled according to business rules must be decided by rules, not because the database has a `DELETE` statement.

### DAO: Accessing a Data Source

A DAO encapsulates specific data access operations. It can:

- Run SQL or call stored procedures.
- Read and write tables, views, or documents.
- Convert stored data into records/DTOs.
- Optimize queries for indexes or data structures.
- Perform batch operations or specialized queries.

DAOs can often be designed per table or per query group. For example, `OrderHeaderDao`, `OrderLineDao`, or `CustomerReadDao`. This organization can be appropriate in the persistence layer because it reflects how data is stored or retrieved.

### Table-Based CRUD Operations: Operating Directly on Records

A simple CRUD class typically has methods such as:

- `insert(OrderRow row)`
- `findById(long id)`
- `update(OrderRow row)`
- `deleteById(long id)`

This is a useful interface for data manipulation, but it does not fully express the meaning of an Aggregate. Callers could update a status column arbitrarily, delete records without checking policy, or modify child tables independently of the parent table.

CRUD is a common set of technical operations; it does not by itself define business boundaries or invariants to protect.

## 2. Comparing Repository, DAO, and CRUD

| Criterion | Repository in DDD | DAO | Table-Based CRUD |
| --- | --- | --- | --- |
| Perspective | Domain model and Aggregates | Data source | Records/tables |
| Primary object | Aggregate Root | Row, record, DTO, or data query | A table or storage resource |
| Language | `Order`, `Customer`, `Shipment` | `OrderRow`, `OrderHeader`, query result | `insert`, `update`, `delete` |
| Responsibility | Retrieving and saving Aggregates | Encapsulating data access | Performing CRUD operations |
| Business rules | Protected by Aggregate; Repository supports load/save | Usually does not own domain rules | Usually does not own domain rules |
| Knows database structure | Should not expose to callers | May know it intimately | Typically knows it intimately |
| Typical scope | One Repository per Aggregate Root requiring persistence | Can be multiple DAOs per table or query | Usually one CRUD component per table |
| Typical caller | Application Service | Repository implementation or application/query adapter | Technical service or DAO consumer |

Not every DAO has to map one-to-one with a table, nor must every Repository reside in a `domain` package. This is a distinction of abstraction and responsibility. In a concrete architecture, the Repository interface may be declared in the domain or application layer; the implementation belongs to infrastructure. What matters is that domain/application does not depend on storage details.

## 3. A Repository Is Not Just a Renamed DAO

Consider the following two interfaces:

```java
public interface OrderTableCrud {
    void insert(OrderRow row);
    Optional<OrderRow> selectById(long id);
    void update(OrderRow row);
    void deleteById(long id);
}
```

This interface works with `OrderRow` and table operations. It is well suited as a DAO or CRUD gateway.

A DDD Repository might have a contract like this:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Callers work with the `Order` Aggregate without needing to know how many tables exist, what codes the status column uses, or where order lines are stored. The Repository implementation is responsible for reconstituting the Aggregate and persisting its state according to the storage mechanism.

### Differences Expressed Through the Contract

A DAO might offer `updateStatus(orderId, "C")`. A domain Repository should generally not offer a generic operation allowing callers to set any status arbitrarily. Instead, callers load `Order` and invoke `order.confirm()` or `order.cancel(reason)`. The Aggregate checks preconditions, and the Repository saves the result once the behavior is valid.

Similarly, a DAO might have `insertOrderLine(row)`. If `OrderLine` is an internal Entity of the `Order` Aggregate, callers should not persist it independently via a public repository or DAO in the application layer. The `Order` Repository loads and saves all state belonging to the Aggregate according to the appropriate persistence mapping.

### A Repository Can Use DAOs Internally

A Repository implementation can coordinate multiple DAOs:

- `OrderHeaderDao` reads the header.
- `OrderLineDao` reads the order lines.
- `OrderRepository` assembles the data into an `Order` Aggregate.
- When saving, the Repository writes the header and order lines within an appropriate transaction.

Having multiple DAOs internally does not change the domain contract. Callers still interact only with `OrderRepository`.

## 4. Repositories Are Typically Defined by Aggregate Root

In DDD, Repositories are generally provided for Aggregate Roots, not for every Entity or every table. The reason is that the Aggregate Root is the access gateway and the place where invariants within the Aggregate boundary are protected.

Suppose `Order` contains `OrderLine`:

- `Order` is the Aggregate Root.
- `OrderLine` is an internal Entity.
- `OrderLine` is added, modified, or removed only through `Order`'s behavior.
- The Repository loads and saves `Order`, including the state of its order lines according to persistence mapping.

If an `OrderLineRepository` is created so the application can load a single line and update it directly, callers can bypass `Order`'s rules. That weakens the Aggregate boundary.

A table having its own primary key does not imply it needs its own Repository. The decision to create a Repository is based on the Aggregate's lifecycle and responsibilities, not the number of tables.

### Repositories Do Not Own Business Rules

A Repository should not decide whether an order can be confirmed. It is responsible for finding and saving Aggregates. Confirmation rules belong to `Order` or an appropriate Domain Service.

Some queries may use business criteria such as `findPendingOrdersForCustomer(customerId)`. This method can still fit a Repository if it returns Aggregates and serves a clear domain use case. However, do not turn a Repository into a dumping ground for every filter, report, and screen query.

## 5. Example: Application Service Working Through a Repository

The Application Service orchestrates the use case. It loads the Aggregate via the Repository, invokes domain behavior, and saves it back:

```java
public final class ConfirmOrderService {
    private final OrderRepository orders;

    public ConfirmOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public void execute(OrderId orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFound(orderId));

        order.confirm();
        orders.save(order);
    }
}

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

In this example:

- The Application Service does not know table names or SQL.
- The Repository returns the `Order` Aggregate.
- `order.confirm()` enforces business preconditions.
- `orders.save(order)` requests persistence of the Aggregate's state.
- The Repository implementation decides how to write the data.

The Repository does not need to provide `updateStatus()` because status changes must be controlled by `Order`. If the order cannot be confirmed, the Aggregate rejects the behavior and the Application Service handles the outcome according to the use case.

## 6. DAOs and Repository Implementations in the Infrastructure Layer

One implementation approach uses DAOs to encapsulate SQL and the Repository to map between the persistence model and the domain model.

Suppose the database has two tables:

```sql
CREATE TABLE order_header (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    currency CHAR(3) NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(18, 2) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES order_header(id)
);
```

DAOs can work directly with the table structures:

```java
public interface OrderHeaderDao {
    Optional<OrderHeaderRow> findHeader(long id);
    void upsert(OrderHeaderRow row);
}

public interface OrderLineDao {
    List<OrderLineRow> findByOrderId(long orderId);
    void replaceForOrder(long orderId, List<OrderLineRow> rows);
}
```

The Repository implementation converts between rows and the Aggregate. Below is a sketch illustrating responsibilities; reconstituting an Aggregate requires a constructor/factory or internal mapping appropriate for the actual model:

```java
public final class SqlOrderRepository implements OrderRepository {
    private final OrderHeaderDao headers;
    private final OrderLineDao lines;
    private final OrderMapper mapper;

    public SqlOrderRepository(
        OrderHeaderDao headers,
        OrderLineDao lines,
        OrderMapper mapper
    ) {
        this.headers = headers;
        this.lines = lines;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return headers.findHeader(id.value())
            .map(header -> {
                List<OrderLineRow> lineRows =
                    lines.findByOrderId(header.id());
                return mapper.toDomain(header, lineRows);
            });
    }

    @Override
    public void save(Order order) {
        OrderHeaderRow header = mapper.toHeaderRow(order);
        List<OrderLineRow> lineRows = mapper.toLineRows(order);

        headers.upsert(header);
        lines.replaceForOrder(order.id().value(), lineRows);
    }
}
```

The code above requires additional mapper/DAO components and must run inside an appropriate transaction. The key point is that `SqlOrderRepository` is responsible for translating between the two models. The Application Service does not need to combine `OrderHeaderRow` and `OrderLineRow` or know how to update two tables.

## 7. CRUD Is Not Always the Right Business API

CRUD operations describe how data is created, read, updated, and deleted. The business domain usually describes actions with more specific meaning:

| Technical CRUD | Potentially Appropriate Business Behavior |
| --- | --- |
| `updateStatus(id, "C")` | `order.confirm()` |
| `deleteOrder(id)` | `order.cancel(reason)` or `order.archive()` per policy |
| `insertOrderLine(row)` | `order.addItem(productId, quantity, price)` |
| `updateQuantity(lineId, 4)` | `order.changeLineQuantity(lineId, 4)` |
| `updateBalance(accountId, amount)` | `account.deposit(amount)` or `account.withdraw(amount)` |

Not all CRUD is wrong. A simple admin screen or reference data table may fit CRUD well. The problem arises when CRUD operations allow modifying an Aggregate without going through behaviors that protect invariants.

Ask whether the operation merely updates data or changes a business fact. If there are rules around state, permissions, conditions, or related effects, the API should reflect behavior and let the model control it.

## 8. Repositories and Complex Read Queries

Repositories in DDD typically serve loading Aggregates for modification or working within a use case. However, screens and reports may need to query multiple Aggregates, filter, paginate, aggregate, or join multiple sources.

Do not force all such queries through an Aggregate Repository. A dedicated query service, DAO, or read model can be used.

For example:

```java
public interface OrderQueries {
    List<OrderSummaryView> findRecentOrders(
        CustomerId customerId,
        int limit
    );

    Page<OrderReportRow> searchOrders(
        OrderSearchCriteria criteria,
        PageRequest page
    );
}
```

`OrderQueries` can be implemented using optimized SQL, projections, or materialized views. It returns data for reading and does not necessarily return Aggregates with behavior.

This distinguishes the command side from the query side:

- **Command/write:** load Aggregate Root via Repository, invoke domain behavior, and save changes.
- **Query/read:** use DAO/query service/read model to return data suited to display or reporting needs.

If the project uses CQRS, the read and write paths can be separated further. However, you do not need to adopt CQRS solely to have both Repositories and DAOs; a simple application can use the same database and transactions while keeping abstractions separate.

## 9. Transactions and Unit of Work

Repositories usually operate within a transaction boundary coordinated by an Application Service or Unit of Work. When saving an Aggregate spanning multiple tables, changes must be written consistently according to the system's transaction policy.

For example, saving `Order` and its `OrderLine`s may require the same transaction. If writing the header succeeds while writing lines fails, the database must not be left with a half-persisted Aggregate when atomicity is required by the model.

The Application Service can define the transaction boundary using a framework or abstraction:

```java
@Transactional
public void confirm(OrderId orderId) {
    Order order = orders.findById(orderId)
        .orElseThrow(() -> new OrderNotFound(orderId));

    order.confirm();
    orders.save(order);
}
```

`@Transactional` is an example with Spring. In other architectures, transactions may be managed by a Unit of Work or equivalent mechanism. A Repository should not open an independent transaction for each SQL statement if the use case requires multiple persistence operations to succeed or roll back together.

### Do Not Use Transactions as a Substitute for Aggregate Boundaries

A database transaction can update multiple Aggregates, but that does not mean they should be merged into a single Aggregate. Aggregate boundaries are determined by invariants that must be protected; the transaction boundary is an execution decision. When a workflow spans multiple Bounded Contexts or independent services, eventual consistency and coordination mechanisms may be required instead of a distributed transaction.

## 10. Repositories, DAOs, and Implementation Choices

There are several ways to implement a Repository:

- Use an ORM like JPA/Hibernate to load and save Aggregates.
- Use JDBC or a SQL mapper for fine-grained query control.
- Use a document database to store an Aggregate in a single document.
- Use one or more DAOs beneath the Repository.
- Use an adapter calling another persistence service.

Technology does not define the abstraction. A Repository can use SQL or an ORM; a DAO can also use an ORM. What matters is which contract callers see and what responsibility that contract expresses.

Example with Spring Data JPA:

```java
public interface SpringDataOrderJpaRepository
        extends JpaRepository<OrderJpaEntity, Long> {
}
```

The interface above is a persistence-layer repository in Spring Data terminology. It provides CRUD operations on `OrderJpaEntity`. It is not automatically a Domain Repository in the DDD sense if application/domain uses it directly and exposes persistence entities.

An adapter can implement the Domain Repository using Spring Data:

```java
public final class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;
    private final OrderMapper mapper;

    public JpaOrderRepository(
        SpringDataOrderJpaRepository jpa,
        OrderMapper mapper
    ) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpa.findById(id.value()).map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        jpa.save(mapper.toJpaEntity(order));
    }
}
```

This example only illustrates the adapter and mapping. In a real JPA application, you must properly handle updating managed Entities, cascading to child entities, optimistic locking, versioning, and transactions. Do not create a naive mapper if it loses identity or overwrites state unintentionally.

## 11. Common Mistakes

- **Renaming a DAO to Repository:** the interface still operates directly on rows or tables and fails to provide an Aggregate-oriented contract.
- **Creating a Repository for every table:** exposes storage structure and allows modifying child entities independently.
- **Using generic CRUD for all changes:** callers can update status or delete data without passing through domain rules.
- **Putting SQL or ORM types into the domain contract:** locks the model to a storage technology.
- **Putting all reporting queries into the Repository:** the Repository becomes a container for queries unrelated to Aggregate lifecycles.
- **Letting Repositories hold business rules:** confirmation, cancellation, or pricing should not be decided in the data access layer.
- **Each DAO opening its own transaction:** a multi-step use case may lose atomicity.
- **Assuming one table equals one Aggregate:** model boundaries are not determined by schema.
- **Assuming a Repository must be a full in-memory collection:** that is a mental model for the abstraction, not a requirement to load all data.
- **Assuming Spring Data JPA automatically replaces DDD Repositories:** framework CRUD repositories are persistence details; an adapter is needed when the domain contract differs.

## 12. Process for Designing and Reviewing Repositories

When designing a Repository, you can follow these steps:

1. **Identify the Aggregate Root.** Clarify which Entity represents the consistency boundary and owns internal objects.
2. **Identify retrieval use cases.** Which operations need to load or save the Aggregate?
3. **Design the contract in domain language.** Use ID types and Aggregates instead of rows, table names, or SQL types.
4. **Provide only necessary operations.** Avoid adding CRUD or `findAll()` if use cases do not need them.
5. **Separate specialized read queries.** Use query services/DAOs/read models for reporting, search, or projections.
6. **Implement in infrastructure.** Use ORM, DAO, or SQL and convert data to the domain model.
7. **Define transaction boundaries.** Ensure changes requiring atomicity execute within the same Unit of Work.
8. **Test mapping and persistence.** Verify the Aggregate is reconstituted properly, child entities are not lost, and domain rules remain protected.
9. **Review dependencies.** Application/domain should not know specific tables, queries, or providers.

Checklist:

- [ ] Does the Repository work with the Aggregate Root rather than individual tables?
- [ ] Does the interface use domain terminology and explicit ID types?
- [ ] Do callers avoid receiving rows/ORM entities instead of Aggregates?
- [ ] Are business behaviors executed on the Aggregate rather than via arbitrary column updates?
- [ ] Do child Entities lack separate Repositories when their lifecycle belongs to the Root?
- [ ] Are DAOs/SQL/ORM kept inside the infrastructure implementation?
- [ ] Are complex read queries separated from write Repositories?
- [ ] Do transaction boundaries cover operations requiring atomicity?
- [ ] Does mapping preserve Aggregate identity, relationships, and invariants?
- [ ] Are CRUD operations used only where appropriate to business meaning?

## Conclusion

A Repository in DDD is an abstraction for retrieving and saving Aggregate Roots in the language of the domain model. A DAO encapsulates data source access operations; table-based CRUD represents create, read, update, and delete operations on records. All three concepts can work together, but they cannot replace one another merely by renaming.

Design Repository contracts around Aggregates and use cases, let Aggregates protect business rules, and let implementations use DAOs, ORMs, or SQL to handle persistence. Use query services or read models for specialized read queries, place transactions at appropriate use case boundaries, and keep storage details inside infrastructure. When done well, the domain model is not dictated by the schema, while the data layer retains freedom to optimize storage and querying.
