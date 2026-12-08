# Repository: Domain-Language Interface for Accessing Aggregates

In Domain-Driven Design (DDD), a **Repository** is a mechanism that provides an interface for finding and saving Aggregates in the domain model. It allows business code to work with an Aggregate Root as if accessing an in-memory collection of objects, without needing to know whether the data is stored in a relational database, document store, memory, or another mechanism.

A Repository is not merely a wrapper around SQL statements. It expresses the retrieval needs of the model in the language of the Bounded Context, typically centered around an Aggregate Root. Business rules still belong to the Aggregate; the Repository is responsible for finding and saving the Aggregate; Infrastructure provides the implementation using specific technologies.

For example, the Order Context might define `OrderRepository` with operations to find an order by `OrderId` and save an `Order`. The Application Service loads the `Order` through the Repository, invokes behavior such as `order.confirm()`, and then saves the Aggregate. `Order` does not know about JPA, SQL, or which database tables are used.

## 1. What is a Repository?

A Repository is an intermediary abstraction between the domain model and the storage mechanism. It provides a way to find Aggregates based on criteria meaningful to the application while supporting the persistence of Aggregate changes.

In DDD, a Repository typically has the following characteristics:

- **Focused on the Aggregate Root:** one Repository usually corresponds to one type of Aggregate Root.
- **Uses domain language:** names and parameters express concepts such as `OrderId`, `CustomerId`, or order status.
- **Hides storage details:** callers do not need to know SQL queries, table structures, ORMs, or how data is mapped.
- **Returns the domain model:** when loading data, the Repository provides an Aggregate capable of executing business behavior.
- **Supports saving Aggregates:** changes are persisted according to a mechanism aligned with the system's transactions and consistency.

For example, the methods might be:

~~~java
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(Order.OrderId id);
    void save(Order order);
}
~~~

This contract expresses the needs of the Order Context. It does not reveal whether `Order` is stored in an `orders` table, a document store, or another mechanism.

## 2. Why Does DDD Need Repositories?

If the domain model accesses the database directly, Entities may depend on SQL, an ORM, or a framework. Business rules then become difficult to test independently, and changing storage technology becomes harder.

If the Application Service directly contains queries and data mapping, retrieval responsibilities get mixed with use case orchestration. Multiple use cases might repeat the same way of finding Aggregates, leading to inconsistent loading and saving logic.

Repositories help to:

- **Decouple the domain model from storage:** the Domain does not need to know where data lives or how it is mapped.
- **Keep Aggregate ownership clear:** external callers retrieve the Root and invoke behavior rather than modifying records directly.
- **Reduce query duplication:** Aggregate lookup rules can be organized in an appropriate abstraction.
- **Simplify use case testing:** real Repositories can be replaced with in-memory implementations or test doubles when needed.
- **Support technology changes:** replacing JDBC with JPA or changing storage mechanisms has minimal impact on the domain contract.
- **Clarify retrieval language:** a method like `findPendingOrdersForCustomer()` is more meaningful than a SQL query duplicated in many places.

A Repository does not automatically make a model good. A Repository with too many generic methods or one that returns ORM data structures can blur the boundary between domain and infrastructure.

## 3. Repositories Are Usually Designed Around the Aggregate Root

An Aggregate is a consistency boundary consisting of a Root and internal objects. External code interacts with the Aggregate only through the Root. Therefore, a Repository typically loads and saves the Aggregate Root as a single unit.

For example, an `Order` Aggregate might contain:

- `Order`: Aggregate Root.
- `OrderLine`: order lines belonging to the lifecycle of `Order`.
- `Money`: Value Object representing money.
- `Address`: Value Object representing an address.

In this case, usually only `OrderRepository` is needed. When an `OrderLine` needs to be modified, the Application loads `Order`, invokes behavior on the Root such as `order.changeLineQuantity(...)`, and saves `Order`. There is no need to create `OrderLineRepository` if `OrderLine` does not have an independent lifecycle and is not accessed as a separate Aggregate.

### 3.1. Why Not Create a Repository for Every Entity?

If you create a Repository for every Entity or every table, callers can load a child object and modify it without going through the Aggregate Root. That can break the Aggregate's invariants.

For example, if `OrderLineRepository` allows deleting the last line of a confirmed order, it might bypass a rule that `Order` needs to protect. When all changes go through the `Order` Root, the model has a single point of consistency control.

An Entity inside an Aggregate can have its own identifier, but that does not automatically make it an Aggregate Root. Determine boundaries based on invariants, lifecycle, and business ownership.

### 3.2. When Does an Object Need Its Own Repository?

An object can be a separate Aggregate Root when:

- It has an independent lifecycle and consistency rules.
- Its behaviors need to be modified without loading another Aggregate.
- It can be referenced by multiple other Aggregates.
- Its updates have a distinct cadence or concurrency requirements.

For example, `Customer` can be a separate Aggregate Root with `CustomerRepository`; `Order` references `Customer` by `CustomerId`. `Order` does not directly hold the entire `Customer` Aggregate just to record the buyer.

## 4. How Does a Repository Differ from a DAO and a Data Mapper?

Repository, DAO, and Data Mapper may all appear in the data access layer, but they describe different responsibilities.

| Concept | Responsibility | Perspective |
| --- | --- | --- |
| Repository | Provides an interface for finding and saving Aggregates according to the domain model's needs. | Domain/Application |
| DAO (Data Access Object) | Encapsulates specific data access operations or queries. | Data access |
| Data Mapper | Converts between the domain model and storage structures. | Persistence mapping |
| ORM | Supports mapping between objects and relational data. | Implementation technology |

In an application, a Repository implementation may use DAOs, Data Mappers, and an ORM. These concepts can work together, though they are not necessarily the same thing.

For example, `JpaOrderRepository` can use an internal Spring Data repository and `OrderMapper` to convert between `Order` and `OrderEntity`. Callers only know `OrderRepository`, not those technical components.

## 5. Designing Repository Interfaces in Domain Language

A Repository interface should express retrieval patterns that are meaningful to the use case or domain model. Avoid letting the contract become a mirror of an ORM API.

### 5.1. Use Typed Identifiers

Instead of passing `String` for every kind of ID, use Value Objects such as `OrderId`, `CustomerId`, or `ProductId`. Domain types prevent mixing up identifiers and allow validation in one place.

~~~java
public record OrderId(String value) {
    public OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Order ID is required");
        }
    }
}
~~~

### 5.2. Choose Finder Methods Based on Real Needs

A simple contract might include:

~~~java
public interface OrderRepository {
    Optional<Order> findById(Order.OrderId id);
    void save(Order order);
    void remove(Order order);
}
~~~

Depending on the context, you may need methods such as:

- `findByOrderNumber(OrderNumber number)`
- `findOpenOrderForCustomer(CustomerId customerId)`
- `existsByOrderNumber(OrderNumber number)`

Method names should express business conditions or stable retrieval needs. Do not add dozens of methods just because you can imagine a filter; let real use cases drive the design.

### 5.3. Avoid Generic CRUD Interfaces

A generic interface such as:

~~~java
interface GenericRepository<T, ID> {
    T get(ID id);
    void insert(T entity);
    void update(T entity);
    void delete(ID id);
    List<T> findAll();
}
~~~

may be useful in some frameworks or infrastructure layers, but should not be used by default as the Repository language for every Aggregate. Each Aggregate has its own needs and lifecycle. For example, deleting an `Order` might not be a physical deletion, but canceling the order according to policy; generic CRUD methods do not express that distinction.

Not every operation has to have a custom business name. `findById()` and `save()` can be appropriate abstractions. What matters is not letting the contract force the model into technical operations that do not reflect domain meaning.

### 5.4. Define Clear Semantics for save()

Some Repositories use `save()` for both creation and updates. Others separate `add()` and `update()`. Which approach to choose depends on the Aggregate lifecycle and persistence mechanism, but the contract must be clear:

- When is an Aggregate considered new?
- Who assigns the identifier?
- Can saving an existing Aggregate create a new record?
- If the identifier already exists with an older version, what is the result?
- Is deletion a physical delete, marking inactive, or performing a business behavior?

If deletion is a business decision, it should usually be expressed through a behavior such as `order.cancel(reason)`, with the Repository simply saving the new state. `remove()` is more appropriate when an Aggregate genuinely needs to be removed from the stored collection according to defined technical or lifecycle rules.

### 5.5. Avoid Returning ORM or Database Types

Do not let Domain/Application receive `Page<EntityJpa>`, `CriteriaQuery`, `ResultSet`, `EntityManager`, or provider-specific types. Return Aggregates, Value Objects, or application-owned result types.

For reporting queries, use projections or dedicated read models. There is no need to force every query result into an Aggregate if the caller only needs display data.

## 6. Where Should Interfaces and Implementations Live?

A common organization places the abstraction near the inner module that owns the need, while the implementation resides in Infrastructure.

For example:

~~~text
com.example.order
├── domain
│   ├── Order.java
│   ├── OrderId.java
│   └── OrderRepository.java
├── application
│   └── PlaceOrderService.java
└── infrastructure
    └── persistence
        ├── JpaOrderRepository.java
        ├── OrderEntity.java
        └── OrderMapper.java
~~~

Domain defines `OrderRepository` in domain language. Infrastructure depends on that interface and provides an implementation using the storage technology.

In some architectures, the Repository interface is placed in the Application Layer because use cases are the direct consumers of the retrieval port. This approach can also work, provided the domain model does not depend on infrastructure implementations and the contract does not leak persistence details.

There is no rule requiring every project to place the interface in the same package. Place it near what owns the meaning and need of the abstraction, while maintaining inward dependency direction.

## 7. End-to-End Example: OrderRepository in Java

Suppose the `Order` Aggregate has the following behaviors:

- Draft orders can have order lines added.
- Only orders with valid lines can be confirmed.
- Confirmed orders cannot have their line list edited through the normal flow.
- Each order has its own `OrderId`.

### 7.1. Aggregate Root

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
    }

    public void addLine(OrderLine line) {
        requireDraft();
        lines.add(Objects.requireNonNull(line));
    }

    public void confirm() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("An empty order cannot be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be changed");
        }
    }

    public record OrderId(String value) {
        public OrderId {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException("Order ID is required");
            }
        }
    }

    public record OrderLine(String productCode, int quantity) {
        public OrderLine {
            if (productCode == null || productCode.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
    }

    public enum OrderStatus {
        DRAFT, CONFIRMED
    }
}
~~~

This is a simplified example; in a real project, `OrderLine` and `OrderId` might be extracted into separate types. Rules for pricing, payment, inventory, and order cancellation need to be added according to confirmed policies.

### 7.2. Repository Interface

~~~java
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(Order.OrderId id);
    void save(Order order);
}
~~~

The Application only needs to know this contract. It does not know whether `Order` is stored in one or multiple tables.

### 7.3. Application Service Using the Repository

~~~java
public final class ConfirmOrderService {
    private final OrderRepository orders;

    public ConfirmOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public void confirm(Order.OrderId orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFound(orderId));

        order.confirm();
        orders.save(order);
    }
}
~~~

`OrderNotFound` is an exception or business result defined in the application. The Application Service orchestrates loading, invoking behavior, and saving the Aggregate. It does not modify `status` directly or re-check all of `Order`'s rules.

### 7.4. Infrastructure Implementation

The implementation can use JPA, JDBC, or another storage mechanism. Conceptual example:

~~~java
public final class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderJpaRepository database;
    private final OrderMapper mapper;

    public JpaOrderRepository(
            SpringDataOrderJpaRepository database,
            OrderMapper mapper
    ) {
        this.database = database;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(Order.OrderId id) {
        return database.findById(id.value())
                .map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        database.save(mapper.toEntity(order));
    }
}
~~~

`SpringDataOrderJpaRepository`, `OrderMapper`, and the persistence types are assumed infrastructure details. `JpaOrderRepository` converts data between the storage model and the Aggregate. The Domain does not import these types.

### 7.5. Repositories Save the Aggregate as a Unit

An `Order` may be mapped to one `orders` record and multiple `order_lines` records. Even if the database uses multiple tables, the Repository still provides the Aggregate Root per the contract. When loading an `Order`, the implementation needs to restore enough data for the Root to protect invariants in subsequent behaviors.

Do not return a partially loaded `Order` while still allowing behaviors that require unloaded information. If performance optimization is needed, clearly define an aggregate loading strategy or use a read model for read-only queries.

## 8. Repositories and Transaction Boundaries

A Repository is responsible for retrieving and saving Aggregates, but it is not necessarily the place that manages the entire use case transaction. The Application Layer typically defines the use case boundary; a transaction manager or infrastructure framework executes the transaction.

For example:

1. Application begins a transaction.
2. Repository loads `Order`.
3. Application calls `order.confirm()`.
4. Repository saves the Aggregate.
5. Transaction commits.

If behavior fails, the transaction can roll back according to the implementation mechanism. Transaction annotations or APIs belong to Application/Infrastructure and should not be placed in Entities.

### 8.1. One Repository Does Not Equal One Transaction

A use case may call multiple Repositories within the same database transaction if the Aggregates and data reside within a single supported transaction boundary. However, if the Repositories point to independent databases or Bounded Contexts, you cannot assume a single local transaction will cover them all.

When coordinating multiple independent Aggregates or systems, Domain Events, Outbox, Sagas, or compensating workflows may be required. Repositories do not automatically solve cross-service consistency.

### 8.2. Handling Concurrent Updates

Two requests may load the same Aggregate version and modify it concurrently. Without control, the later write can overwrite the earlier write's changes.

Common mechanisms include:

- **Optimistic locking:** the Aggregate or record has a version; the save operation checks the current version.
- **Pessimistic locking:** the database locks the data within the transaction scope when needed.
- **Unique constraints:** protect uniqueness conditions such as order numbers.
- **Idempotency:** recognize duplicate requests to avoid creating or applying the same change multiple times.

The Repository implementation can translate storage conflicts into an error or result appropriate for the Application. Conflict resolution policy should be defined by business needs, such as asking the user to reload and retry or rejecting the action.

## 9. Repositories and Read Queries

Not every query should go through an Aggregate Repository. Repositories focus on loading and saving Aggregates to execute domain behavior. Reporting screens or list views needing aggregated data can use a dedicated query service, DAO, or read model.

For example:

- To cancel an order: load the `Order` Aggregate via `OrderRepository`, call `order.cancel(reason)`, and save.
- To display a list of 100 orders with customer name, total amount, and status: a query service can query an optimized projection without reconstituting 100 full Aggregates.
- To generate a monthly revenue report: use an analytical query or suitable read model instead of calling `findAll()` and computing in memory.

This distinction is especially useful when applying CQRS:

- **Command side:** load Aggregates via Repository and execute state-changing behavior.
- **Query side:** query data tailored to display needs, potentially using projections or read models.

Full CQRS is not needed for every application. The practical principle is not forcing an Aggregate Repository to be the tool for every kind of query.

## 10. Flexible Searching While Preserving Domain Language

As the number of search conditions grows, a Repository may need search methods or Specifications.

For example:

~~~java
public interface OrderRepository {
    Optional<Order> findById(Order.OrderId id);
    List<Order> findOpenOrdersForCustomer(CustomerId customerId);
    void save(Order order);
}
~~~

If conditions are complex, a criteria object belonging to Application or Domain depending on its meaning can be used:

~~~java
public record OpenOrderCriteria(
        CustomerId customerId,
        Instant createdAfter,
        int limit
) {}
~~~

Do not let the domain contract accept types like `JpaSpecificationExecutor`, `CriteriaBuilder`, or SQL fragments. The implementation can translate criteria into concrete queries.

Be cautious with `findAll()`. Loading all Aggregates can consume excessive memory, time, and create unnecessary load. Provide pagination, limits, or specialized queries when use cases require them.

## 11. Testing Repositories

Repositories can be tested at multiple levels:

### 11.1. Independent Domain Testing

Test Aggregate behavior without a database. The goal is to verify rules such as only draft orders being editable or empty orders not being confirmable.

### 11.2. Implementation Testing

Test `JpaOrderRepository` against a test database to verify:

- Aggregates are saved and reloaded accurately.
- Child Entities and Value Objects are mapped properly.
- Changes are recorded according to transactions.
- Versions or unique constraints behave as expected.
- Null states, relationships, and legacy data are handled appropriately.

### 11.3. Repository Contract Testing

If there are multiple implementations, the same contract test suite can be used to ensure every implementation adheres to the interface's behavior. For example, `findById()` returns `Optional.empty()` when not found, `save()` has consistent semantics, and reloading an Aggregate preserves necessary data.

### 11.4. When to Use an In-Memory Repository?

An in-memory implementation is useful for testing Application Services or experimenting with the model. It needs to simulate the semantics under test accurately, such as unique identifiers and saving changes. However, it cannot replace real persistence testing for transactions, mapping, locking, and constraints.

## 12. Common Mistakes

### 12.1. Creating a Repository for Every Table

Repositories in DDD typically center around Aggregate Roots, not one class per table. Creating repositories for `OrderLine` or auxiliary tables can expose storage structure and bypass the Root.

### 12.2. Letting Entities Call Repositories Directly

Entities should not query the database themselves to find other objects. This makes the model dependent on persistence and makes behavior hard to test. The Application or an appropriate Domain Service can load required data and pass it into the model.

### 12.3. Putting SQL in the Domain

SQL, `EntityManager`, JDBC, and ORM types belong to Infrastructure. The Domain should only know the retrieval contract required if it truly belongs to the domain language.

### 12.4. Using Repositories for All Reporting Queries

Reconstituting full Aggregates for a list screen or report can be inefficient. Use a query service or projection for appropriate read needs.

### 12.5. Returning Persistence Entities

If the Application receives `OrderEntity` or ORM types, storage details have leaked outward. Map back to Aggregates or appropriate result types.

### 12.6. Turning Every Filter into a Repository Method

An interface with dozens of near-identical methods is hard to maintain. Prioritize real needs, meaningful criteria, and query services when queries are not meant for loading Aggregates to modify them.

### 12.7. Assuming Repositories Automatically Guarantee Transactions

Repositories do not automatically solve all transactional, concurrency, or distributed consistency issues. Transaction boundaries and coordination mechanisms must be defined at the use case level.

### 12.8. Over-Abstraction

There is no need for a generic repository, factory, and separate adapter layer for every type just to follow a pattern. Abstractions should solve a real boundary and make the model easier to understand.

## 13. Repository Design Process

When designing Repositories for a Bounded Context, you can follow these steps:

1. **Identify Aggregate Roots:** clarify which objects have lifecycles and invariants that need to be managed as a unit.
2. **Identify retrieval needs:** does the use case need to load the Aggregate by ID, business key, or what conditions?
3. **Design the domain contract:** name methods using domain terms and real needs; do not expose SQL or ORM details.
4. **Define save semantics:** clarify creation, updates, deletion, versioning, and not-found handling.
5. **Place the abstraction appropriately:** put the interface near the module owning the need; put the implementation in Infrastructure.
6. **Design mapping:** convert between storage data and Aggregates without leaking persistence types.
7. **Define transactions and concurrency:** clarify transaction boundaries, optimistic locking, unique constraints, and idempotency.
8. **Separate read queries when needed:** use query services or read models for screens and reports that do not require Aggregates.
9. **Test the contract and implementation:** verify retrieval behavior, mapping, transactions, and error cases.

~~~mermaid
flowchart TD
    A[Identify Aggregate Root] --> B[List use case retrieval needs]
    B --> C[Design Repository interface in domain language]
    C --> D[Place interface in the layer owning the need]
    D --> E[Infrastructure implements persistence adapter]
    E --> F[Test mapping, transactions, and concurrency]
    B --> G{Only read/reporting data needed?}
    G -->|Yes| H[Use query service or read model]
    G -->|No| C
~~~

## 14. Repository Design Checklist

- [ ] Repository is designed around the Aggregate Root.
- [ ] Contract uses names and data types in domain language.
- [ ] Repository returns Aggregates or appropriate result types, not persistence entities.
- [ ] Child objects are not accessed and modified independently outside the Aggregate Root.
- [ ] Finder methods reflect actual use case needs.
- [ ] Semantics of `save`, `add`, `update`, and `remove` are clear.
- [ ] Interface does not depend on SQL, ORM, or a specific framework.
- [ ] Implementation resides in Infrastructure and performs appropriate mapping.
- [ ] Transaction boundaries are clearly defined by use cases or application mechanisms.
- [ ] Optimistic locking, unique constraints, and idempotency have been considered.
- [ ] Reporting queries or read screens use a query service/read model when appropriate.
- [ ] Domain, Repository implementation, and contract tests exist where needed.

## 15. Conclusion

Repositories in DDD provide an interface for accessing Aggregates in domain language. They enable the Application to load an Aggregate Root, invoke behavior, and save changes without depending on the storage mechanism. Repositories are usually designed per Aggregate Root; child Entities belonging to the Root's lifecycle do not need separate Repositories if they lack an independent boundary.

The Repository contract should express real retrieval needs, while the implementation in Infrastructure handles SQL, ORM, mapping, and storage details. The Application manages use case flow and transactions; the Aggregate protects invariants. For reporting queries or read-only data, query services and read models may be more appropriate than reconstituting full Aggregates. When these responsibilities are clear, Repositories become a boundary that keeps the domain model independent, testable, and adaptable over time.
