# Repository Ports and Spring Data Adapters

In Domain-Driven Design (DDD), a Repository provides a way to retrieve and save Aggregates without forcing the domain model to depend on a database or persistence framework. With Java and Spring, Spring Data JPA reduces boilerplate query code and implements persistence operations. However, if the domain model extends `JpaRepository` directly, uses `Pageable` inside domain interfaces, or lets JPA entities spread across the application, the boundary between business logic and infrastructure quickly blurs.

A clear organization is to define a **repository port** according to the needs of the model or use cases, then implement that port with a **persistence adapter (Spring Data adapter)**. The adapter uses Spring Data JPA to query the database, maps data to Aggregates, and persists changes back. Application services orchestrate use cases and transactions; Aggregates protect invariants; Spring Data handles storage details.

This lesson covers the role of Repositories in DDD, separating ports and adapters, designing domain interfaces, implementing with Spring Data JPA, mapping Aggregates, managing transactions and concurrency, separating read queries, and testing. Examples use Java and Spring Data JPA in common idioms; packages, IDs, and mappings should be adapted to your actual domain.

`DOMAIN_DRIVEN_DESIGN` uses Entities, Value Objects, Aggregates, Repositories, and Domain Events to model business domains. Repositories serve Aggregate Roots, whereas Spring Data is an infrastructure mechanism for executing saves and lookups. The domain model should express business language; adapters are responsible for translating between that language and storage structures.

## 1. Repositories in Domain-Driven Design

### 1.1. Repositories Provide a Retrievable Collection of Aggregates

A Repository gives the impression of working with an in-memory collection of Aggregates in the domain. An application service can ask to find an order by ID or save an order after modification, without needing to know which tables store the data, what SQL queries run, or what ORM mechanisms are used.

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    void save(Order order);
}
```

The interface above describes business needs at the `Order` Aggregate level. It does not expose `EntityManager`, `JpaRepository`, `Pageable`, or persistence entity classes.

### 1.2. Repositories Are Usually Defined for Aggregate Roots

An Aggregate is the consistency boundary of a group of objects. Repositories are normally provided for Aggregate Roots because the root is the entry point and protects invariants across the entire Aggregate.

Example:

```text
Order Aggregate
  Order (root)
    OrderLine
    ShippingAddress (Value Object)
    Money (Value Object)
```

The application loads `Order` through `OrderRepository`, then modifies `OrderLine` through the root's behavior. An independent `OrderLineRepository` is usually unnecessary if `OrderLine` only has a lifecycle inside `Order`.

### 1.3. Repositories Are Not Places for Business Rules

A Repository is responsible for retrieving and storing state. It should not decide whether an order may be cancelled, which price applies, or whether a customer qualifies for a promotion.

Those rules belong to Aggregates, Domain Services, or Domain Policies. A Repository can supply data for a policy to evaluate, but it does not replace domain behavior.

### 1.4. Repositories Differ from DAOs and Spring Data Repositories

These concepts are related but not identical:

| Concept | Primary Responsibility |
|---|---|
| DDD Repository | Abstracts retrieving/saving Aggregates in the domain language |
| DAO (Data Access Object) | Encapsulates technical-level data access operations |
| Spring Data Repository | Framework mechanism generating query and persistence operation implementations |
| Persistence Adapter | Implements an application/domain port using DAO, Spring Data, SQL, or storage APIs |

A Spring Data interface can be used directly in simple applications. However, when preserving dependency direction and isolating the domain model from JPA, it is usually better to define a dedicated port and connect to Spring Data via an adapter.

## 2. Repository Ports and Persistence Adapters

### 2.1. Dependency Direction

In Ports and Adapters (Hexagonal Architecture), application or domain defines a port describing a required capability. Infrastructure supplies an adapter implementing that capability.

```mermaid
flowchart LR
    subgraph Core[Domain and Application]
        U[Application Use Case]
        P[OrderRepository Port]
        A[Order Aggregate]
        U --> P
        U --> A
    end

    subgraph Infrastructure[Infrastructure]
        AD[Spring Data Order Adapter]
        SD[Spring Data JPA Repository]
        DB[(Relational Database)]
        AD --> SD
        SD --> DB
    end

    P -. implements .-> AD
    AD --> A
```

Domain/Application defines the abstraction; the adapter depends on that abstraction. Spring Data details do not need to be imported into the Aggregate.

### 2.2. Should the Port Live in Domain or Application?

Two common organizations exist:

- Place `OrderRepository` in the domain layer when it is a concept of the domain model and part of the domain experts' language.
- Place the port in the application layer when it only expresses retrieval needs specific to a use case or group of use cases.

There is no rigid rule forcing every project into the same package choice. What matters is that domain/application do not depend backward on Spring Data or database implementations.

### 2.3. Adapters Convert Between Two Models

An adapter may map:

- `OrderJpaEntity` to `Order` when reading.
- `Order` to `OrderJpaEntity` when writing.
- Database data types to Value Objects.
- Persistence exceptions to errors suited for the application boundary.

Having two models (domain and persistence) adds mapping code, but allows each model to serve its own purpose cleanly. In small systems, sharing a class may be acceptable if the trade-offs are understood; avoid letting ORM annotations and lifecycles dictate domain design.

## 3. Designing Repository Interfaces Around Domain Needs

### 3.1. Use Explicit ID and Domain Types

Instead of passing arbitrary strings:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
}
```

`OrderId` helps prevent mixing up order IDs with `CustomerId`, `ProductId`, or IDs from other contexts. It also allows format validation and equality to be controlled in one place.

```java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }
}
```

### 3.2. Name Methods Using Business Language

Method names should express what the use case needs:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    Optional<Order> findByCustomerAndId(
        CustomerId customerId,
        OrderId orderId
    );

    void save(Order order);
}
```

Avoid putting table names, column names, or query structures into domain interfaces, such as `selectOrderByStatusAndCreatedAtDescFromOrdersTable`. Those details belong to the adapter.

### 3.3. Do Not Put Framework APIs into Domain Ports

Do not make domain repositories depend on:

- `JpaRepository` or `CrudRepository`.
- `Pageable`, `Page`, or `Sort`.
- `Specification`, `EntityGraph`, or `EntityManager`.
- `PageableExecutionUtils` or Spring-internal projections.
- `DataAccessException` or Hibernate exceptions.

These types tie the port to a framework or persistence mechanism. If a use case needs pagination, define a query/response type at the application layer and translate it to Spring Data APIs in the adapter.

### 3.4. Return Results That Fit the Meaning

`Optional<Order>` expresses the possibility of not finding a match. If a use case requires the entity to exist, the application service can translate the empty result into `OrderNotFound`.

Do not return `null` to represent not found. Nor should `save` return `Optional` if the save contract always creates or updates an Aggregate.

### 3.5. Avoid Overly Generic Repositories

An interface like `GenericRepository<T, ID>` with dozens of methods—`findAll`, `save`, `delete`, `findByExample`, `search`—can keep the domain from expressing real needs. A dedicated Repository per Aggregate is usually clearer.

Create shared abstractions only when multiple Repositories truly share semantics and the abstraction simplifies the code, not simply to save a few declaration lines.

## 4. Where Does Spring Data JPA Live?

### 4.1. Spring Data Generates Implementations for Persistence Interfaces

Spring Data JPA allows declaring interfaces extending `JpaRepository`:

```java
public interface SpringDataOrderRepository
        extends JpaRepository<OrderJpaEntity, UUID> {

    Optional<OrderJpaEntity> findByCustomerIdAndId(
        UUID customerId,
        UUID orderId
    );
}
```

Spring Data generates implementations at runtime from the interface and mapping metadata. Query methods can be derived from names, declared with `@Query`, or built with Criteria/Specifications or custom repository fragments as needed.

This interface is a persistence detail because it operates on `OrderJpaEntity`, `UUID`, and Spring Data APIs.

### 4.2. An Adapter Is Not Mandatory If Domain and Persistence Models Are Shared

A small CRUD application may let services use `JpaRepository<OrderEntity, UUID>` directly. This is a simple option that can work when the domain model does not need separation and framework coupling is acceptable.

When models have complex Aggregates, numerous invariants, multiple persistence technologies, or need independent domain testing, a dedicated adapter protects boundaries much better.

### 4.3. Reference Package Structure

```text
com.example.orders
  domain
    model
      Order.java
      OrderLine.java
      OrderId.java
      Money.java
    repository
      OrderRepository.java

  application
    PlaceOrderService.java
    FindOrderService.java

  infrastructure
    persistence
      jpa
        OrderJpaEntity.java
        OrderLineJpaEntity.java
        SpringDataOrderRepository.java
        OrderRepositoryAdapter.java
        OrderPersistenceMapper.java
```

This is a reference layout. Some projects place ports in `application.port.out`, while others group by feature or bounded context. Keep dependency direction clear and do not treat package structure as an end in itself.

## 5. Domain Model and Persistence Model Example

### 5.1. Domain Value Objects and Aggregate

A simplified model:

```java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }
}

public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value);
    }
}

public record ProductId(UUID value) {
    public ProductId {
        Objects.requireNonNull(value);
    }
}

public record OrderLineId(UUID value) {
    public OrderLineId {
        Objects.requireNonNull(value);
    }
}

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }
}

public enum OrderStatus {
    DRAFT, PLACED, CANCELLED
}

public record OrderLine(
    OrderLineId id,
    ProductId productId,
    int quantity,
    Money unitPrice
) {
    public OrderLine {
        Objects.requireNonNull(id);
        Objects.requireNonNull(productId);
        Objects.requireNonNull(unitPrice);
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
```

Aggregate root:

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public Order(
        OrderId id,
        CustomerId customerId,
        List<OrderLine> lines,
        OrderStatus status
    ) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.lines = new ArrayList<>(lines);
        this.status = Objects.requireNonNull(status);
        if (this.lines.isEmpty()) {
            throw new IllegalArgumentException("Order requires at least one line");
        }
    }

    public void cancel() {
        if (status != OrderStatus.PLACED) {
            throw new IllegalStateException("Only placed orders can be cancelled");
        }
        status = OrderStatus.CANCELLED;
    }

    public OrderId id() { return id; }
    public CustomerId customerId() { return customerId; }
    public List<OrderLine> lines() { return List.copyOf(lines); }
    public OrderStatus status() { return status; }
}
```

The snippet focuses on demonstrating the Aggregate and invariants. In real projects, include factories, methods to add/remove order lines, events, and proper control over collection mutation.

### 5.2. JPA Entity as the Storage Model

A persistence entity can be designed to suit the ORM and schema:

```java
@Entity
@Table(name = "orders")
public class OrderJpaEntity {
    @Id
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Column(name = "status_code", nullable = false)
    private String statusCode;

    @Version
    private Long version;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLineJpaEntity> lines = new ArrayList<>();

    protected OrderJpaEntity() {}

    public OrderJpaEntity(UUID id, UUID customerId, String statusCode) {
        this.id = id;
        this.customerId = customerId;
        this.statusCode = statusCode;
    }

    public UUID getId() { return id; }
    public UUID getCustomerId() { return customerId; }
    public String getStatusCode() { return statusCode; }
    public List<OrderLineJpaEntity> getLines() { return lines; }

    public void setCustomerId(UUID customerId) { this.customerId = customerId; }
    public void setStatusCode(String statusCode) { this.statusCode = statusCode; }

    public void addLine(OrderLineJpaEntity line) {
        line.setOrder(this);
        lines.add(line);
    }

    public void removeLine(OrderLineJpaEntity line) {
        lines.remove(line);
        line.setOrder(null);
    }
}
```

`OrderLineJpaEntity` holds the `order_id` foreign key and fields to persist. `cascade = ALL` and `orphanRemoval = true` are only appropriate if order lines truly belong to the lifecycle of `Order`. Do not apply delete cascades to other Aggregates such as `Customer` or `Product`.

A nullable `Long version` allows Spring Data JPA to detect new entities via the version property while `version` is still null. If using pre-assigned IDs with a primitive version type, review the `isNew` strategy or implement `Persistable` so `save` does not misclassify new entities as existing ones.

The child entity can look like:

```java
@Entity
@Table(name = "order_lines")
public class OrderLineJpaEntity {
    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private OrderJpaEntity order;

    @Column(name = "product_id", nullable = false)
    private UUID productId;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "unit_price_amount", precision = 18, scale = 2, nullable = false)
    private BigDecimal unitPriceAmount;

    @Column(name = "unit_price_currency", length = 3, nullable = false)
    private String unitPriceCurrency;

    protected OrderLineJpaEntity() {}

    public OrderLineJpaEntity(
        UUID id,
        UUID productId,
        int quantity,
        BigDecimal unitPriceAmount,
        String unitPriceCurrency
    ) {
        this.id = id;
        this.productId = productId;
        this.quantity = quantity;
        this.unitPriceAmount = unitPriceAmount;
        this.unitPriceCurrency = unitPriceCurrency;
    }

    public UUID getId() { return id; }
    public UUID getProductId() { return productId; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPriceAmount() { return unitPriceAmount; }
    public String getUnitPriceCurrency() { return unitPriceCurrency; }
    public void setQuantity(int quantity) { this.quantity = quantity; }
    public void setUnitPriceAmount(BigDecimal amount) { this.unitPriceAmount = amount; }
    public void setUnitPriceCurrency(String currency) { this.unitPriceCurrency = currency; }
    public void setOrder(OrderJpaEntity order) { this.order = order; }
}
```

### 5.3. Why Not Let JPA Entities Automatically Become the Domain Model?

You can use a single class for both domain and persistence, but consider the trade-offs:

- JPA imposes certain conventions on constructors, field access, or proxies.
- Lazy loading can cause attribute accesses to trigger unexpected queries.
- ORM annotations make the domain depend on persistence technology.
- Entity `equals/hashCode` can be tricky when IDs are generated upon persist.
- Collections may be replaced or dirty-checked by the ORM.
- Schemas and domain models evolve at different rates.

If sharing a class, actively manage these trade-offs. Separating persistence entities is not mandatory; protecting the model and invariants is the actual goal.

## 6. Mapping Between Aggregates and JPA Entities

### 6.1. Mappers Keep Translation Centralized

Adapters should not contain repetitive field-conversion code everywhere. A dedicated mapper can be used:

```java
@Component
public class OrderPersistenceMapper {

    public OrderJpaEntity toNewEntity(Order order) {
        OrderJpaEntity entity = new OrderJpaEntity(
            order.id().value(),
            order.customerId().value(),
            order.status().name()
        );
        synchronizeLines(order, entity);
        return entity;
    }

    public Order toDomain(OrderJpaEntity entity) {
        List<OrderLine> lines = entity.getLines().stream()
            .map(this::toDomain)
            .toList();

        return new Order(
            new OrderId(entity.getId()),
            new CustomerId(entity.getCustomerId()),
            lines,
            OrderStatus.valueOf(entity.getStatusCode())
        );
    }

    public OrderLine toDomain(OrderLineJpaEntity entity) {
        return new OrderLine(
            new OrderLineId(entity.getId()),
            new ProductId(entity.getProductId()),
            entity.getQuantity(),
            new Money(entity.getUnitPriceAmount(),
                Currency.getInstance(entity.getUnitPriceCurrency()))
        );
    }

    public void copyToEntity(Order order, OrderJpaEntity target) {
        target.setCustomerId(order.customerId().value());
        target.setStatusCode(order.status().name());
        synchronizeLines(order, target);
    }

    private void synchronizeLines(Order order, OrderJpaEntity target) {
        Map<UUID, OrderLineJpaEntity> existing = target.getLines().stream()
            .collect(Collectors.toMap(OrderLineJpaEntity::getId, Function.identity()));
        Set<UUID> desiredIds = order.lines().stream()
            .map(line -> line.id().value())
            .collect(Collectors.toSet());

        for (OrderLine line : order.lines()) {
            UUID lineId = line.id().value();
            OrderLineJpaEntity entity = existing.get(lineId);
            if (entity == null) {
                target.addLine(toNewEntity(line));
            } else {
                entity.setQuantity(line.quantity());
                entity.setUnitPriceAmount(line.unitPrice().amount());
                entity.setUnitPriceCurrency(line.unitPrice().currency().getCurrencyCode());
            }
        }

        target.getLines().stream()
            .filter(line -> !desiredIds.contains(line.getId()))
            .toList()
            .forEach(target::removeLine);
    }

    private OrderLineJpaEntity toNewEntity(OrderLine line) {
        return new OrderLineJpaEntity(
            line.id().value(),
            line.productId().value(),
            line.quantity(),
            line.unitPrice().amount(),
            line.unitPrice().currency().getCurrencyCode()
        );
    }
}
```

The example assumes domain types and persistence entities already have the illustrated constructors, getters, and setters. `synchronizeLines` updates children by ID, adds new children, and removes children no longer belonging to the Aggregate; this avoids replacing the entire collection with new objects sharing the same IDs. If an Aggregate needs to restore versions, snapshots, events, or complex state, the mapper must pass sufficient data so the hydrated domain object remains valid.

In the example, `OrderStatus.name()` is used as the storage code for illustration. If enum constant names can change independently of stored data, use stable persistence codes and an explicit converter; renaming a constant then will not force changing the meaning of stored data.

### 6.2. Write Mapping Must Update Existing Aggregates Properly

A common mistake is always instantiating a new `OrderJpaEntity` from the domain object and calling `save`, even when the entity already exists in the persistence context. This can lose relationships, overwrite fields, or complicate orphan removal.

The adapter can locate the existing entity and update fields owned by the Aggregate:

`copyToEntity` should synchronize children by ID, update the owning side, and handle orphans per the Aggregate's semantics. Do not simply assign a new list object if the current entity is managed by JPA; replacing the whole collection can complicate identity tracking and orphan removal.

### 6.3. Saving New vs. Updating Existing Are Different Situations

For a new entity, the adapter builds a new persistence graph. For an existing entity, the adapter can load the managed entity and update its state. The exact design depends on ID generation, JPA lifecycle, versioning, and mapping strategy.

Do not assume `save` always means SQL `INSERT` or always `UPDATE`. Spring Data JPA uses `EntityInformation` to decide whether an entity is new or existing; `SimpleJpaRepository.save` typically calls `persist` for new entities and `merge` for those considered existing. This detail affects managed object instances and should be understood when designing adapters.

### 6.4. Do Not Let Mappers Break Invariants

A mapper must restore a valid Aggregate. Do not use public setters to assemble arbitrary state while bypassing constructors or factories. If legacy data fails new invariants, use migrations or an explicit restoration rule rather than silently creating invalid objects.

## 7. Implementing a Repository Adapter with Spring Data

### 7.1. Spring Data Interface

```java
public interface SpringDataOrderRepository
        extends JpaRepository<OrderJpaEntity, UUID> {

    Optional<OrderJpaEntity> findByCustomerIdAndId(
        UUID customerId,
        UUID orderId
    );
}
```

This is the persistence repository. It can use derived queries, `@Query`, projections, or custom fragments depending on the query needs.

### 7.2. Adapter Implementing the Domain Port

```java
@Repository
public class OrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository jpaRepository;
    private final OrderPersistenceMapper mapper;

    public OrderRepositoryAdapter(
        SpringDataOrderRepository jpaRepository,
        OrderPersistenceMapper mapper
    ) {
        this.jpaRepository = jpaRepository;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpaRepository.findById(id.value())
            .map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        OrderJpaEntity entity = jpaRepository.findById(order.id().value())
            .orElseGet(() -> mapper.toNewEntity(order));

        mapper.copyToEntity(order, entity);
        jpaRepository.save(entity);
    }
}
```

This is an illustrative skeleton; the mapper needs to provide `toNewEntity`, and the update strategy must properly handle new/managed entities, collections, and optimistic versions. In a real adapter, you can avoid a pre-existence query by using ID/version tracking or dedicated persistence methods, provided semantics stay clear and unnecessary round-trips are avoided.

### 7.3. Do Not Create Extra Layers Merely to Forward a Single Call

If an adapter only calls `jpaRepository.findById` without adding conversion, error handling, or boundary protection, it may add little value. A port/adapter structure should solve a real need: isolating the domain model, swapping persistence, isolating query frameworks, or translating data.

### 7.4. Use Constructor Injection

Constructor injection makes dependencies explicit, supports testing, and avoids objects being instantiated missing dependencies. Avoid field injection in adapters and application services.

## 8. Transaction Boundaries and Application Services

### 8.1. Transactions Usually Wrap a Use Case

The application service coordinates loading the Aggregate, invoking domain behavior, and saving changes. With Spring, `@Transactional` is usually placed on the application service or an equivalent use case class:

```java
@Service
public class CancelOrderService {
    private final OrderRepository orders;

    public CancelOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void cancel(OrderId orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFound(orderId));

        order.cancel();
        orders.save(order);
    }
}
```

Transactions keep a use case's persistence operations within a single commit/rollback unit. Aggregates protect invariants in memory; transactions protect atomicity of database writes.

### 8.2. `save`, `flush`, and `commit` Are Not the Same

- `save` asks Spring Data to persist or merge an entity.
- `flush` synchronizes the persistence context to the database, which may surface constraint/SQL errors early.
- `commit` finishes the transaction and makes changes durable per transaction semantics.

Calling `save` does not mean data has committed. If a method runs within a caller-opened transaction, commit occurs when the outer transaction boundary completes. Without an explicit transaction, a repository method may use a framework-configured transaction per call, which is rarely the desired boundary for a multi-step use case.

### 8.3. Do Not Put Transactions on Every Method Without Understanding Propagation

Spring Data repositories carry default transaction behavior for many CRUD operations. Application services should still define business transaction boundaries so multiple repository operations belong to the same transaction. Understand `REQUIRED`, `REQUIRES_NEW`, `readOnly`, and propagation before nesting annotations.

### 8.4. The Domain Model Should Not Depend on Transaction Annotations

Do not place `@Transactional` on Aggregates or Value Objects. Transactions are an application/infrastructure mechanism. Aggregates only express behavior and invariants.

### 8.5. Domain Events and Outbox

If domain behavior emits events that must be published after commit, the application/persistence boundary can record an Outbox entry within the same transaction as the Aggregate. Do not publish directly to a broker mid-database transaction if you need to guarantee no lost or phantom events when one side commits and the other fails.

A repository adapter can participate in saving the Aggregate and Outbox under a Unit of Work mechanism, but should not turn the Repository into an orchestrator for the entire integration workflow.

## 9. Aggregate Boundaries, Fetching, and JPA Relationships

### 9.1. Load Enough of the Aggregate to Protect Invariants

When loading an Aggregate for a write use case, the Repository must supply the state required to execute domain behavior accurately. If invariants depend on all `OrderLine` items, you cannot load only the root without its collection and then allow behaviors that calculate totals or verify quantities.

### 9.2. Do Not Pull Entire Other Aggregates into the Graph

Aggregates should reference other Aggregates by ID when appropriate. For example, `Order` holds `CustomerId` and `ProductId`, not necessarily JPA object graphs pointing to full `Customer` and `Product` entities.

This helps avoid:

- Overly large query graphs.
- Unexpected lazy loading.
- Incorrect lifecycle cascades.
- Cross-Aggregate locking and transactions.
- Tight coupling between contexts.

### 9.3. Lazy Loading and N+1

`LAZY` avoids loading unnecessary relationships, yet if a mapper accesses associations inside a loop, the ORM can trigger N+1 queries. `EAGER` can load too much data or generate complex joins.

Choose a fetch plan per use case using `@EntityGraph`, fetch joins, projections, or dedicated adapter queries. Inspect actual SQL and query counts in integration tests.

### 9.4. Do Not Use `FetchType.EAGER` to Fix Every N+1

`EAGER` does not guarantee a single query and can cause over-fetching in other use cases. A Repository can offer different retrieval methods as needed, as long as they still return valid Aggregates and do not leak persistence details to the domain.

### 9.5. Deletes and Orphan Removal

Removing a child from an Aggregate may mean that child no longer exists and should be deleted from the database. `orphanRemoval = true` fits lifecycle-owned components, but must not be used for independent objects or other Aggregates.

Test deletion behavior inside real transactions; bidirectional mappings must synchronize both the root's collection and the child's back-reference.

## 10. Read Queries and Write Models

### 10.1. Aggregate Repositories Are Not Tools for Every Report

Repositories serve loading and saving Aggregates. A reporting screen needing monthly revenue totals, order counts by status, or paginated lists does not need to hydrate thousands of Aggregates.

You can use a dedicated query service/read port returning projections:

```java
public interface OrderSummaryQuery {
    PageResult<OrderSummary> search(
        OrderSearchCriteria criteria,
        PageRequestSpec page
    );
}
```

`PageRequestSpec` and `PageResult` in the example are application-level types defined by the project; they do not have to be Spring Data types.

### 10.2. Reading Projections with Spring Data Adapters

```java
public interface OrderSummaryProjection {
    UUID getOrderId();
    String getStatus();
    BigDecimal getTotalAmount();
    String getCurrencyCode();
}
```

Spring Data can populate projections from queries. The adapter translates projections into `OrderSummary` for the application layer. Projections do not need to be converted into Aggregates when a use case only displays data.

### 10.3. Right-Sized CQRS

Separating command models and query models can help when read requirements differ significantly from write requirements. You do not need full CQRS or event sourcing merely because you have both a Repository and a Query Service interface.

What matters is that write Aggregates still protect invariants, while query paths are optimized for reading without creating a write backdoor that bypasses the model.

### 10.4. Pagination and Sorting at the Right Layer

Spring Data uses `Pageable`, `Page`, `Slice`, and `Sort`. If an application port needs pagination, define your own types and convert them inside the adapter. Do not let `Pageable` appear in the domain model.

For large datasets, `Slice` or keyset/cursor pagination may suit better than `Page` when total row counts are unnecessary. Evaluate query counts and `COUNT(*)` cost.

## 11. Optimistic Locking and Concurrent Updates

### 11.1. A Repository Cannot Assume a Single Writer Per Aggregate

Two requests can load the same `Order`, modify it, and save concurrently. Without concurrency control, the later update can overwrite the earlier update.

### 11.2. Using `@Version`

In the JPA entity:

```java
@Version
private Long version;
```

In the earlier example, a nullable `Long` also helps Spring Data detect new entities when IDs are pre-assigned. If using a primitive type, configure an appropriate new-entity detection mechanism, such as implementing `Persistable`.

Hibernate/JPA uses the version to detect updates based on stale state. If the database version has changed, the transaction can fail with an optimistic locking failure instead of silently overwriting.

The use case transaction should span loading the Aggregate, domain execution, and saving. In the `CancelOrderService` example, `@Transactional` keeps the loaded JPA entity in the same persistence context; if another transaction updates first, the flushed update uses the stale version and fails. If an Aggregate is read in one transaction and saved in another, the adapter must not load the latest record and blindly overwrite it with stale state; carry the expected version across the port (e.g., via a `Versioned<Order>` wrapper) and compare against the freshly loaded version before updating. `@Version` continues protecting the window between that comparison and commit.

### 11.3. Translating Concurrency Errors into Appropriate Behavior

Adapters or application boundaries can translate `OptimisticLockException`/`ObjectOptimisticLockingFailureException` into application errors such as `ConcurrentOrderModification`. Do not let Hibernate exceptions leak into the domain.

The use case can ask the user to reload, perform bounded retries, or apply a conflict-resolution policy. Do not retry blindly if the action is non-idempotent or input data is stale.

### 11.4. Optimistic Locking Does Not Replace Invariants

Versions detect write conflicts; Aggregates check whether behavior is valid under business rules. The two mechanisms complement each other.

### 11.5. Use Pessimistic Locking Only with Good Reason

JPA supports lock modes such as `PESSIMISTIC_WRITE`, but database locks can reduce throughput and introduce deadlocks. Use them only when concurrency demands and business semantics require them, while designing timeouts and lock ordering.

## 12. Exception Handling and Persistence Boundaries

### 12.1. Distinguishing Not Found from Data Access Failures

Not finding an `Order` can be a valid query outcome. Database unavailability, timeouts, constraint violations, or deadlocks are different errors. Repository ports need clear contracts regarding `Optional`, exceptions, or result types.

### 12.2. Do Not Let Hibernate Exceptions Spread Across the Domain

Spring translates many persistence exceptions into `DataAccessException`. Adapters/application boundaries can map exceptions needing specific semantics:

- Unique constraint violation → `DuplicateExternalOrderReference`.
- Optimistic lock → `ConcurrentOrderModification`.
- Database unavailable → infrastructure error eligible for retry per policy.

Do not catch every exception and return `Optional.empty()`. That loses information and turns system failures into "not found."

### 12.3. Keep Technical Details in Infrastructure

The domain can define business errors such as `OrderCannotBeCancelled`. It should not know constraint names like `uk_orders_tenant_external_ref` or specific SQLState codes.

## 13. Testing Repository Ports and Spring Data Adapters

### 13.1. Unit Tests for the Domain Model

Test Aggregates and Value Objects independently of Spring and databases:

```java
@Test
void placedOrderCanBeCancelled() {
    Order order = placedOrder();

    order.cancel();

    assertEquals(OrderStatus.CANCELLED, order.status());
}

@Test
void draftOrderCannotBeCancelled() {
    Order order = draftOrder();

    assertThrows(IllegalStateException.class, order::cancel);
}
```

These tests verify domain invariants and behavior, not SQL or JPA mappings.

### 13.2. Slice Tests with `@DataJpaTest`

Spring Boot provides `@DataJpaTest` to test the JPA slice: entity mappings, repository queries, and database behavior under test configuration.

```java
@DataJpaTest
class SpringDataOrderRepositoryTest {
    @Autowired
    SpringDataOrderRepository repository;

    @Test
    void findsOrderByCustomerAndId() {
        // Persist fixture, flush, then assert query result.
    }
}
```

This is an illustrative skeleton. Use a test database compatible with production if queries, collations, locking, or dialects differ significantly. H2 can be useful for fast tests, but it does not prove all PostgreSQL/MySQL behaviors.

### 13.3. Integration Tests for Adapters

Test `OrderRepositoryAdapter` with the real mapper and Spring Data:

- Save a new Aggregate and reload it.
- Modify an Aggregate and save it again.
- Verify child collections and orphan removal.
- Verify Value Objects map properly.
- Verify versioning and optimistic locking.
- Verify queries by tenant/business key.

These tests catch mapping bugs that domain unit tests cannot see.

### 13.4. Testing Transaction Boundaries

Test use cases involving multiple persistence operations: if the final step fails, prior changes must roll back when atomicity is required. Do not assert only in-memory objects; read back from the database after the transaction.

### 13.5. Contract Tests for Port Implementations

If multiple adapters implement the same `OrderRepository` (JPA, document database, in-memory test double), a shared contract test suite can verify supported semantics: `findById`, `save`, identity, not-found handling, and concurrency behavior.

In-memory fakes are helpful for application unit tests, but they do not replace integration tests against the real adapter.

## 14. When Should a Domain Entity Serve Directly as a JPA Entity?

### 14.1. Sharing Models Can Make Sense

For simple CRUD with few invariants, a small bounded context, and a stable schema, sharing a domain/JPA class can cut mapping code and speed up development.

### 14.2. Separate Models When Benefits Outweigh Costs

Consider separating when:

- The domain model has complex invariants and immutable constructors.
- ORM proxies/lazy loading cause persistence behavior leaks.
- One Aggregate persists across multiple tables or data sources.
- You need to swap databases or add adapters.
- API/query models differ substantially from Aggregates.
- The domain model is used across multiple application adapters.

### 14.3. Do Not Separate Solely for an Architecture Diagram

Separating domain and persistence models adds mappers, code, and tests. If the two models are always identical and there is no boundary to protect, you may be introducing unnecessary abstraction.

Decide based on domain complexity, rate of change, testability, and maintenance cost.

## 15. Common Mistakes

**Making domain interfaces extend `JpaRepository`.** The domain becomes coupled to Spring Data. Define ports with domain types and implement via adapters.

**Creating a Repository for every Entity.** That breaks Aggregate boundaries and allows updating children outside the root. Normally create Repositories only for Aggregate Roots.

**Putting `Pageable`, `Page`, or `Specification` into the domain.** These are framework APIs. Translate at application/infrastructure boundaries.

**Using JPA entities directly in domain services.** Persistence concerns can leak into business logic. Use mappers/adapters when separation is needed.

**Putting business rules in Repositories.** Repositories retrieve and save; Aggregates and Domain Policies decide behavior.

**Creating overly generic repositories.** The abstraction fails to express domain needs and exposes unwanted methods. Design interfaces per Aggregate/use case.

**Loading entire object graphs.** Leads to huge queries, N+1 issues, and cross-Aggregate coupling. Load only the state needed for the use case.

**Using `EAGER` to cure N+1.** `EAGER` can over-fetch and still does not guarantee a single query. Design fetch plans per use case.

**Mapping Aggregates while omitting children or invariants.** Partially hydrated Aggregates can execute invalid behavior. Mappers must restore valid state.

**Always instantiating a new entity on update.** This can lose managed state, relationships, or orphan semantics. Clearly handle create/update and JPA lifecycles.

**Treating `save` as `commit`.** Save, flush, and commit are distinct steps. Place transaction boundaries on use cases.

**Ignoring optimistic locking.** Concurrent writers can overwrite each other. Use versions or appropriate concurrency controls.

**Catching every persistence exception as not found.** Database errors get hidden. Distinguish absence, conflict, constraints, and infrastructure failures.

**Testing only with mock repositories.** Mocks do not verify mappings, queries, transactions, or locking. Add adapter integration tests.

## 16. Workflow for Designing Repositories with Spring Data

```mermaid
flowchart TD
    A[Identify Aggregate Root and use cases] --> B[Define Repository Port in domain language]
    B --> C[Design Persistence Entities and schema]
    C --> D[Define Spring Data Repository]
    D --> E[Write Mapper between entity and Aggregate]
    E --> F[Implement Persistence Adapter]
    F --> G[Place transaction boundaries in Application Service]
    G --> H[Design fetch plans and concurrency]
    H --> I[Test domain, adapter, and use cases]
```

Implementation steps:

1. Identify the Aggregate Root and invariants to protect.
2. List use cases needing lookup, save, or query operations.
3. Define ports using domain/application IDs, Value Objects, and result types.
4. Design persistence entities and mappings suited to the schema.
5. Create Spring Data interfaces for database operations.
6. Implement the adapter and bidirectional mapper.
7. Place transaction boundaries at application use cases.
8. Determine fetch plans, optimistic locking, and exception translation.
9. Separate query/read models when Aggregate hydration is unnecessary.
10. Test domain behavior, JPA mappings, adapters, and transactions.

## 17. Checklist

Before finalizing a Repository and Spring Data adapter, verify:

- [ ] Repositories are designed for appropriate Aggregate Roots.
- [ ] Ports do not depend on Spring Data, JPA, or Hibernate.
- [ ] Method names express domain/use-case intent.
- [ ] IDs and Value Objects have explicit types.
- [ ] `null` is not used to represent not found.
- [ ] Persistence entities are separated when needed to protect the domain model.
- [ ] Spring Data interfaces appear only in infrastructure.
- [ ] Mappers restore Aggregates completely and validly.
- [ ] Updates properly handle managed entities, child collections, and orphan removal.
- [ ] Cascades reflect lifecycle ownership and do not delete other Aggregates.
- [ ] Fetch plans avoid N+1 queries and over-fetching.
- [ ] Transactions wrap use cases requiring atomicity.
- [ ] Differences between `save`, `flush`, and `commit` are understood.
- [ ] Optimistic/pessimistic locking fits concurrency requirements.
- [ ] Persistence exceptions are categorized and translated at proper boundaries.
- [ ] Queries/reports use projections when Aggregates are unnecessary.
- [ ] Domain unit tests and adapter integration tests exist.
- [ ] Transaction rollback, mappings, and concurrency are tested.

## 18. Self-Check Questions

1. How does a DDD Repository differ from a Spring Data Repository?
2. Why are Repositories typically created only for Aggregate Roots?
3. Should a port live in the domain or application layer?
4. Why should a domain interface not extend `JpaRepository`?
5. What are the responsibilities of Persistence Adapters and Mappers?
6. When does sharing a Domain Model and JPA Entity make sense?
7. How do `save`, `flush`, and `commit` differ?
8. Why does `@Transactional` usually live on application services?
9. What problem does optimistic locking solve, and does it replace invariants?
10. When should you use a projection/query service instead of loading Aggregates?

**Suggested Answers:**

- Q1: A DDD Repository is an Aggregate-level abstraction in domain language; a Spring Data Repository is a framework mechanism generating persistence operations.
- Q2: The Aggregate Root is the entry point and protects invariants of objects inside the Aggregate.
- Q3: Depends on ownership: domain if the Repository is a domain concept; application if it is purely an output port serving use cases. Both must avoid infrastructure dependencies.
- Q4: Because it couples the domain to Spring Data and leaks persistence APIs such as `Pageable`, `Sort`, and `EntityManager`.
- Q5: The Adapter calls Spring Data and implements the port; the Mapper translates between persistence entities and Aggregates/Value Objects.
- Q6: When the domain is simple with few invariants and ORM coupling is acceptable; separate when the domain is complex or persistence concerns distort the model.
- Q7: `save` requests persist/merge; `flush` synchronizes the persistence context to the database; `commit` completes the transaction.
- Q8: Because use cases often involve multiple operations requiring atomicity; application services know business boundaries and coordinate them.
- Q9: Optimistic locking detects concurrent updates; it does not check whether behavior is valid under business rules.
- Q10: When screens/reports need only a subset of data, pagination, or aggregations; projections avoid unnecessary Aggregate hydration.

## Conclusion

A Repository in DDD is an abstraction that lets the application work with Aggregates without depending on storage mechanisms. Spring Data JPA can implement persistence details behind an adapter; mappers translate between JPA entities and the domain model. Good design keeps Repositories at Aggregate Root boundaries, lets Aggregates protect invariants, places transactions on use cases, handles concurrency and exceptions explicitly, and uses query projections for reads that do not need Aggregates. Not every project needs separate models, but once ports/adapters are chosen, keep dependency direction consistent and leave Spring Data in infrastructure.
