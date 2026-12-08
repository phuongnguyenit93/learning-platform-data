# Mapping Aggregates with JPA and Hibernate in Java

## Why Must Aggregate Mapping Be Designed Carefully?

In Domain-Driven Design (DDD), an Aggregate is the consistency boundary of a group of domain objects. The Aggregate Root is responsible for protecting invariants and serves as the external entry point. When using JPA and Hibernate to persist aggregates, the team needs to preserve that boundary in the object model, ORM relationships, and transactions.

Uncontrolled mapping can defeat the purpose of an aggregate: callers modify child entities directly, cascades delete into other aggregates, lazy loading pulls in a massive object graph, or a change to an order line is not protected by the root's concurrency mechanism. Conversely, when the responsibilities of each relationship are well understood, JPA can persist and reconstitute aggregates without forcing the domain model to become a pure set of data getters and setters.

This lesson focuses on mapping aggregates with the Java Persistence API (JPA) and Hibernate. JPA defines the annotations and persistence contracts; Hibernate is a popular implementation that also provides several proprietary extensions. Examples use the `jakarta.persistence` namespace common in Jakarta EE or Spring Boot 3+ applications. For older projects using JPA 2 and Spring Boot 2, the package may be `javax.persistence`; do not mix both namespaces in the same application.

After this lesson, learners will be able to:

- Map an Aggregate Root and child entities using `@Entity`, `@OneToMany`, and `@ManyToOne`.
- Represent Value Objects using `@Embeddable`, `@Embedded`, or `@ElementCollection`.
- Maintain cross-aggregate references by identifier instead of cross-aggregate ORM associations.
- Choose cascades, orphan removal, and fetch strategies according to the business lifecycle.
- Use repositories and transactions to load, mutate, and save aggregates through the root.
- Protect concurrent updates with `@Version` and understand the limits of versioning in aggregates with child entities.
- Avoid common mistakes when combining a domain model with JPA/Hibernate.

## Aggregate Mapping Principles

### The Aggregate Root is the entry and persistence point

An aggregate has one root. Domain repositories should load and save the root; child entities are loaded alongside it or in whatever way the persistence mapping requires to protect root behavior. External components should not fetch child entities and modify them independently.

For example, `Order` can be the root containing `OrderLine`. External callers invoke `order.addLine(...)`, `order.removeLine(...)`, or `order.place()`. The root checks state and invariants before mutating the collection. The repository can save both the root and its order lines within a single transaction.

### Only map relationships within the same Aggregate boundary

Within the same aggregate, JPA relationships can express lifecycle ownership. `Order` and `OrderLine` are commonly mapped with `@OneToMany`/`@ManyToOne` because an order line has no independent lifecycle outside the order.

Between two aggregates, prefer storing the ID of the referenced root. For example, `Order` holds `customerId`, `OrderLine` holds `productId`; there is no need to map `@ManyToOne Customer` or `@ManyToOne Product` just to connect aggregates. This preserves ownership and prevents loading an order from pulling in many other aggregates.

### Persistence mapping does not dictate the domain model

JPA describes how objects are stored and reconstituted. It should not dictate which entities exist, where aggregate boundaries lie, or where business rules are placed. Define identities, lifecycles, invariants, and relationships first, then choose the appropriate annotations.

## Mapping an Aggregate Root with `@Entity`

### A simple Aggregate Root

The following example models `Order` as an Aggregate Root. The order holds `customerId` as an identifier, a status, and a collection of order lines belonging to the same aggregate.

```java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

@Entity
@Table(name = "orders")
@Access(AccessType.FIELD)
public class Order {
    @Id
    @Column(name = "id", nullable = false, updatable = false)
    private UUID id;

    // Reference the Customer aggregate by ID, do not hold a Customer entity.
    @Column(name = "customer_id", nullable = false, updatable = false)
    private UUID customerId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 24)
    private OrderStatus status;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    @OneToMany(mappedBy = "order",
            cascade = CascadeType.ALL,
            orphanRemoval = true)
    private List<OrderLine> lines = new ArrayList<>();

    // JPA requires a no-argument constructor with public/protected visibility.
    protected Order() {
    }

    private Order(UUID id, UUID customerId) {
        this.id = Objects.requireNonNull(id, "id");
        this.customerId = Objects.requireNonNull(customerId, "customerId");
        this.status = OrderStatus.DRAFT;
    }

    public static Order draft(UUID customerId) {
        return new Order(UUID.randomUUID(), customerId);
    }

    public void addLine(UUID productId, Quantity quantity, Money unitPrice) {
        requireDraft();
        OrderLine line = new OrderLine(this, productId, quantity, unitPrice);
        lines.add(line);
    }

    public void place() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("An order needs at least one line");
        }
        status = OrderStatus.PLACED;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be changed");
        }
    }

    public UUID id() {
        return id;
    }

    public UUID customerId() {
        return customerId;
    }

    public OrderStatus status() {
        return status;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }
}
```

This is an illustrative example assuming `OrderStatus`, `OrderLine`, `Quantity`, and `Money` are defined in the same model. The ID is generated in the application/domain when creating the order, so `@GeneratedValue` is not needed. For projects using database- or Hibernate-assigned IDs, an appropriate generator can be configured; that choice does not change the ID's role in the domain.

The status enum is stored by name to avoid depending on declaration order:

```java
public enum OrderStatus {
    DRAFT,
    PLACED,
    CANCELLED
}
```

`@Access(AccessType.FIELD)` tells JPA to access fields directly. Because `@Id` is placed on a field, other mapping annotations are also placed on fields to avoid accidentally mixing field access and property access. Public setters are not needed merely for the ORM to write data when field access is used.

### Why should a JPA entity not be `final`?

JPA requires entity classes, persistent methods, and persistent instance fields not to be `final` for portability; Hibernate also typically needs proxies or bytecode enhancement to support lazy loading. Entities usually require a `public` or `protected` no-argument constructor. Therefore, a domain entity mapped directly with JPA generally cannot be designed identically to a pure immutable value object.

Persistence leakage can be reduced by:

- Using a `protected` no-argument constructor reserved for JPA.
- Keeping named creation constructors and domain behaviors, without exposing general-purpose setters.
- Using field access and exposing only necessary read methods.
- Avoiding Lombok `@Data` on entities since it commonly generates setters and `equals`/`hashCode` over all fields.
- Not returning entities directly over REST or serializing the entire object graph.

If JPA constraints significantly distort the domain model, a separate persistence model and mapper can be used for conversion. That is an architectural choice with a cost; not every application needs to separate the two models.

## Mapping Child Entities Belonging to an Aggregate

### `@OneToMany` and `@ManyToOne`

In a one-order-to-many-lines relationship, the `order_id` foreign key column resides in the `order_lines` table. Therefore, the `OrderLine` side is the owning side of the JPA relationship and uses `@ManyToOne`; the `Order.lines` collection uses `mappedBy = "order"` to point to the owning field on the child side.

```java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.util.Objects;
import java.util.UUID;

@Entity
@Table(name = "order_lines")
@Access(AccessType.FIELD)
public class OrderLine {
    @Id
    @Column(name = "id", nullable = false, updatable = false)
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false, updatable = false)
    private Order order;

    // Product is another aggregate: store only its identifier.
    @Column(name = "product_id", nullable = false, updatable = false)
    private UUID productId;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(name = "amount",
            column = @Column(name = "quantity_amount", nullable = false,
                    precision = 19, scale = 4)),
        @AttributeOverride(name = "unitCode",
            column = @Column(name = "quantity_unit", nullable = false, length = 12))
    })
    private Quantity quantity;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(name = "amount",
            column = @Column(name = "unit_price_amount", nullable = false,
                    precision = 19, scale = 4)),
        @AttributeOverride(name = "currency",
            column = @Column(name = "unit_price_currency", nullable = false, length = 3))
    })
    private Money agreedUnitPrice;

    protected OrderLine() {
    }

    OrderLine(Order order, UUID productId,
              Quantity quantity, Money agreedUnitPrice) {
        this.id = UUID.randomUUID();
        this.order = Objects.requireNonNull(order, "order");
        this.productId = Objects.requireNonNull(productId, "productId");
        this.quantity = Objects.requireNonNull(quantity, "quantity");
        this.agreedUnitPrice = Objects.requireNonNull(agreedUnitPrice,
                "agreedUnitPrice");
    }

    public UUID id() {
        return id;
    }

    public UUID productId() {
        return productId;
    }

    public Quantity quantity() {
        return quantity;
    }

    public Money agreedUnitPrice() {
        return agreedUnitPrice;
    }
}
```

`OrderLine` has no public API to move itself to another order. The line creation constructor is only called from the aggregate's package/domain root; the root manages adding lines and protecting order state. In a real project, these entities can be placed in an internal aggregate package to restrict access.

JPA considers `OrderLine.order` the owning side because that field holds the foreign key. When adding a line, both sides must be set in memory: create `OrderLine` with `this` as the order and add it to the collection. Only adding to `Order.lines` without setting `OrderLine.order` will prevent the relationship from being persisted as expected.

### `cascade` and `orphanRemoval`

In the example, `cascade = CascadeType.ALL` allows persistence operations on the root to propagate to the lines belonging to its lifecycle. `orphanRemoval = true` means that when a line is removed from the owning collection, the provider deletes the child record upon flush.

Only use these options when the child entity truly falls under the root's lifecycle ownership. They are typically appropriate for `OrderLine` because an order line does not exist independently once removed from an order. They are not appropriate for deleting `Customer` or `Product` when an order is deleted.

| Option | Meaning | When to Use |
|---|---|---|
| `CascadeType.PERSIST` | Persisting the root cascades to persisting child entities | New child entities belonging to the aggregate |
| `CascadeType.MERGE` | Merging the root cascades to merging child entities | When actually merging detached graphs |
| `CascadeType.REMOVE` | Removing the root cascades to removing child entities | Child lifecycle depends on the root |
| `CascadeType.ALL` | Includes common cascade operations | Tight ownership relationship whose impact is well understood |
| `orphanRemoval = true` | Deletes child record when removed from the relationship | Child has no independent lifecycle |

Do not choose `ALL` out of habit for every relationship. In particular, avoid cascading removal across aggregate boundaries. A customer may have hundreds of orders; deleting or closing a customer profile does not mean deleting order history.

### Do not use `@ManyToMany` to hide the business model

A direct many-to-many relationship can be convenient for a simple link table, but if the relationship has attributes or its own lifecycle, model it as an appropriate entity/aggregate. For example, an employee participating in a project with a start date, role, and allocation percentage should be represented by `ProjectAssignment` instead of a `@ManyToMany` collection that cannot hold rules.

Between two aggregates, you should also avoid creating `@ManyToMany` just to let the ORM manage a join table automatically. Determine which context owns the link and use IDs or a link model with clear responsibilities.

## Mapping Value Objects

### `@Embeddable` and `@Embedded`

A Value Object is defined by its values and has no independent identity. With JPA, a value object can be mapped using `@Embeddable` and embedded into an entity using `@Embedded`. Its fields are stored as columns in the owning entity's table.

Example `Money`:

```java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.math.BigDecimal;
import java.util.Objects;

@Embeddable
@Access(AccessType.FIELD)
public class Money {
    @Column(name = "amount", precision = 19, scale = 4, nullable = false)
    private BigDecimal amount;

    @Column(name = "currency", length = 3, nullable = false)
    private String currency;

    protected Money() {
    }

    public Money(BigDecimal amount, String currency) {
        this.amount = Objects.requireNonNull(amount, "amount");
        String normalizedCurrency = Objects.requireNonNull(currency, "currency")
                .trim().toUpperCase(java.util.Locale.ROOT);
        if (normalizedCurrency.length() != 3) {
            throw new IllegalArgumentException("Invalid money value");
        }
        this.currency = normalizedCurrency;
    }

    public BigDecimal amount() {
        return amount;
    }

    public String currency() {
        return currency;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Money money
                && currency.equals(money.currency)
                && amount.compareTo(money.amount) == 0;
    }

    @Override
    public int hashCode() {
        return Objects.hash(amount.stripTrailingZeros(), currency);
    }
}
```

This is a simplified value object; a real model needs to validate valid currency codes, decimal places, and whether negative values are allowed. This example allows negative numbers because `Money` might represent an adjustment; if a concept like unit price must not be negative, enforce that condition in `UnitPrice` or the corresponding domain behavior. `equals` uses `compareTo` to treat `10.0` and `10.00` as equal values, and `hashCode` normalizes scale accordingly. To keep the example compatible with standard JPA mapping, the class has a `protected` no-argument constructor and non-`final` fields. No public setters are provided; domain code replaces the entire value object with a new valid instance when a change is needed.

When an entity contains multiple `Money` instances, use `@AttributeOverrides` to assign distinct column names to each instance. For instance, `OrderLine` above maps `agreedUnitPrice.amount` to `unit_price_amount` and `agreedUnitPrice.currency` to `unit_price_currency`.

### `Quantity` embedded in `OrderLine`

`OrderLine` in the previous example uses `Quantity` with two fields `amount` and `unitCode`. A corresponding mapping can look like this:

```java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.math.BigDecimal;
import java.util.Objects;

@Embeddable
@Access(AccessType.FIELD)
public class Quantity {
    @Column(name = "amount", precision = 19, scale = 4, nullable = false)
    private BigDecimal amount;

    @Column(name = "unit_code", length = 12, nullable = false)
    private String unitCode;

    protected Quantity() {
    }

    public Quantity(BigDecimal amount, String unitCode) {
        this.amount = Objects.requireNonNull(amount, "amount");
        this.unitCode = Objects.requireNonNull(unitCode, "unitCode").trim();
        if (amount.signum() <= 0 || this.unitCode.isEmpty()) {
            throw new IllegalArgumentException("Invalid quantity");
        }
    }

    public BigDecimal amount() {
        return amount;
    }

    public String unitCode() {
        return unitCode;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Quantity quantity
                && unitCode.equals(quantity.unitCode)
                && amount.compareTo(quantity.amount) == 0;
    }

    @Override
    public int hashCode() {
        return Objects.hash(amount.stripTrailingZeros(), unitCode);
    }
}
```

The `amount > 0` rule fits an order line quantity; a `StockBalance` or `StockAdjustment` might need different rules. `unitCode` should be validated against the unit catalog and appropriate dimensions in the domain. As with every Value Object, `equals`/`hashCode` must be defined over amount and unit; the snippet focuses on the fields JPA maps.

### `@ElementCollection` for a collection of Value Objects

If an aggregate contains a collection of value objects without independent identities, `@ElementCollection` can be used. For example, a profile with multiple contact phone numbers or a product with multiple packaging dimensions modeled as value objects.

```java
@ElementCollection
@CollectionTable(name = "product_dimensions",
        joinColumns = @JoinColumn(name = "product_id"))
private Set<Dimensions> dimensions = new HashSet<>();
```

`Dimensions` must be mapped with `@Embeddable`. Elements are stored in a collection table with a foreign key back to the owning entity. There is no separate repository for individual `Dimensions`; adding and removing values is managed through the aggregate root.

Example of a simple embeddable:

```java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.math.BigDecimal;
import java.util.Objects;

@Embeddable
@Access(AccessType.FIELD)
public class Dimensions {
    @Column(name = "length_value", precision = 12, scale = 3, nullable = false)
    private BigDecimal length;

    @Column(name = "width_value", precision = 12, scale = 3, nullable = false)
    private BigDecimal width;

    @Column(name = "height_value", precision = 12, scale = 3, nullable = false)
    private BigDecimal height;

    protected Dimensions() {
    }

    public Dimensions(BigDecimal length, BigDecimal width, BigDecimal height) {
        this.length = positive(length, "length");
        this.width = positive(width, "width");
        this.height = positive(height, "height");
    }

    private static BigDecimal positive(BigDecimal value, String name) {
        Objects.requireNonNull(value, name);
        if (value.signum() <= 0) {
            throw new IllegalArgumentException(name + " must be positive");
        }
        return value;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Dimensions dimensions
                && length.compareTo(dimensions.length) == 0
                && width.compareTo(dimensions.width) == 0
                && height.compareTo(dimensions.height) == 0;
    }

    @Override
    public int hashCode() {
        return Objects.hash(length.stripTrailingZeros(),
                width.stripTrailingZeros(), height.stripTrailingZeros());
    }
}
```

The example omits the unit of measurement to focus on mapping. A real model should include an explicit unit or clear unit convention; otherwise, the three measurements could be confused between centimeters, millimeters, or inches. Value Objects also need `equals`/`hashCode` based on meaningful components so collections operate properly by value.

If an element needs its own identifier, is referenced independently, or has its own state or lifecycle, consider a child entity instead of `@ElementCollection`. Do not use `@ElementCollection` for a concept that is actually an entity merely because it is easier to map.

### Choosing between `@Embedded`, `@ElementCollection`, and child entities

| Domain Model | Typical Mapping | Identifying Signs |
|---|---|---|
| Single Value Object | `@Embedded` | Defined by its values and belongs to an owning entity |
| Collection of Value Objects | `@ElementCollection` | Elements have no independent identity or lifecycle |
| Child Entity in the same Aggregate | `@OneToMany`/`@ManyToOne` | Has identity within the aggregate and is managed by the root |
| Another Aggregate | Store ID or embedded ID type | Has its own root and invariants, not part of the current aggregate's lifecycle |

## Referencing Other Aggregates by Identifier

### Avoid cross-Aggregate ORM associations

Suppose `Order` needs to know which customer placed the order. One could write:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

However, this creates a direct object relationship between two aggregates. It can cause `Order` to load `Customer`, allow code to traverse the association to access data outside the boundary, and encourage inappropriate cascades or graph operations.

Usually, it is better to store the ID:

```java
@Column(name = "customer_id", nullable = false, updatable = false)
private UUID customerId;
```

When a use case needs customer information, the application service or query service looks it up by ID. `Order` does not own `Customer`'s lifecycle and does not need to know that aggregate's internal structure.

### When are physical foreign keys still appropriate?

Storing an ID does not mean removing every foreign key in the database. If both tables live in the same database and references must always point to an existing record, you can create a foreign key at the schema level without mapping it as an object association in the domain model. That is a storage-layer decision; it does not force domain code to hold another aggregate's object.

If two bounded contexts have independent databases or separate deployment lifecycles, cross-context foreign keys are generally inappropriate. In that case, identifiers are exchanged via integration contracts, and reference validity is handled according to the contexts' synchronization policies.

## Fetch Strategy: Loading Exactly the Data Needed

### Lazy and Eager

The fetch strategy determines when a relationship is loaded. JPA has different defaults: `@ManyToOne` and `@OneToOne` default to `EAGER`; `@OneToMany` and `@ManyToMany` default to `LAZY`. To avoid unintended loading, it is generally good practice to explicitly declare `fetch = FetchType.LAZY` on entity relationships, especially `@ManyToOne`.

`LAZY` means relationship data can be loaded when accessed while the persistence context is active. If accessed after the session/entity manager is closed, Hibernate may throw `LazyInitializationException`. Do not solve this by turning on `EAGER` for every relationship; instead, determine the data needed for the use case and load it explicitly.

### N+1 queries

Suppose a list screen loads 50 orders and then reads `order.customer` or a collection on each order. If each access triggers a separate query, the system may execute one query for the list plus many additional queries for each row — commonly called the N+1 problem.

Common solutions:

- Use projection/DTO queries to select only the fields needed for display.
- Use `JOIN FETCH` for relationships needed in a specific use case.
- Use `@EntityGraph` to declare the graph to load for a repository method.
- Split queries in batches or configure Hibernate batch fetching when appropriate.
- Avoid serializing entities directly, because a serializer can inadvertently trigger lazy associations.

Do not fetch-join multiple to-many collections simultaneously without inspecting the output. Joins can multiply rows, cause duplicate data, break pagination, or produce huge queries. For read screens, projections are usually simpler and more efficient than loading the full aggregate.

### Query Models do not need to be Aggregates

DDD does not require every read query to load an aggregate root. For lists, dashboards, or reports, a query service can return projections tailored to read needs. Domain repositories focus on loading/saving aggregates for write behavior; query models serving reads can use SQL, JPQL, Criteria API, or an appropriate search tool.

## Repositories and Transactions with JPA

### Repositories should operate at the Aggregate Root level

A domain repository typically provides operations like finding a root by ID and adding a new root. Do not create public repositories for every child entity if they only have meaning inside the aggregate.

```java
import java.util.Optional;
import java.util.UUID;

public interface OrderRepository {
    Optional<Order> findById(UUID orderId);
    void add(Order order);
}
```

A JPA adapter implements this interface:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.util.Optional;
import java.util.UUID;

public class JpaOrderRepository implements OrderRepository {
    @PersistenceContext
    private EntityManager entityManager;

    @Override
    public Optional<Order> findById(UUID orderId) {
        return Optional.ofNullable(entityManager.find(Order.class, orderId));
    }

    @Override
    public void add(Order order) {
        entityManager.persist(order);
    }
}
```

This adapter assumes `add` is only used for new aggregates and `findById` is called within a transaction. When an aggregate is loaded and managed, changes made via domain behavior are tracked by Hibernate (dirty checking); calling `persist` again is unnecessary. If `merge` is used with a detached entity, you must use the instance returned by `merge`, because `merge` copies state onto a separate managed instance.

### Transactions belong in the Application Service

The Application Service orchestrates the use case and establishes the transaction boundary:

```java
import jakarta.transaction.Transactional;
import java.util.UUID;

public class PlaceOrderHandler {
    private final OrderRepository orders;

    public PlaceOrderHandler(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void place(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));
        order.place();
        // Hibernate dirty checking writes state and related changes on flush.
    }
}
```

The annotation in the example uses `jakarta.transaction.Transactional`; Spring projects may also use `org.springframework.transaction.annotation.Transactional`. Use one consistently with your application's transaction manager. The transaction must encompass loading the aggregate, invoking behavior, and flushing/committing changes.

Do not open transactions inside individual small entity methods. Entities know nothing about `EntityManager` or the transaction manager. Nor should aggregates be kept managed across multiple requests; the persistence context and transaction should have a clear scope, typically one write use case.

## Optimistic Locking with `@Version`

### Preventing concurrent overwrites

When two transactions load the same order, both may see version 4. The first transaction updates and commits, incrementing the version to 5. The second transaction attempts to write with version 4, fails to update, and receives an optimistic locking error. The application must reload state and decide whether to return a conflict error or retry according to policy.

```java
@Version
@Column(name = "version", nullable = false)
private long version;
```

`@Version` can be used with JPA-supported types such as integers or timestamps depending on the provider. The version field is managed by the provider; do not let domain code set the version value directly.

### Important note for Aggregates with Child Entities

Placing `@Version` on the root is necessary, but do not assume every change to every child entity automatically increments the root's version. In a bidirectional `@OneToMany(mappedBy = ...)` relationship, the root's collection is the inverse side; updating a child entity may only update the child row and fail to bump the root version in the way the team expects.

If an invariant requires every change within the aggregate to contend on the same root version, choose a mapping and locking strategy that guarantees it. You can use `EntityManager.lock(root, LockModeType.OPTIMISTIC_FORCE_INCREMENT)` to force incrementing the root's version, or use pessimistic locking or an appropriate update design. Test the behavior against your actual mapping and Hibernate version; do not infer it solely from the presence of `@Version`.

Example forcing a version increment:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;

public void addLineWithAggregateVersion(Order order,
                                        UUID productId,
                                        Quantity quantity,
                                        Money price) {
    entityManager.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
    order.addLine(productId, quantity, price);
}
```

This snippet illustrates a persistence/application adapter; `order` must be a managed entity and the call must occur within a transaction. Do not put `EntityManager` inside the domain entity. Use force increment when aggregate-level concurrency control is needed, not mechanically on every read operation.

### Handling optimistic locking failures

When a version mismatch occurs, the transaction typically must roll back. The application can translate the persistence error into an outcome like `ConcurrentModification` or prompt the user to reload data. Only retry automatically when the operation is safe to repeat, causes no duplicate side effects, and has a bounded retry limit.

For operations such as deducting inventory, reserving stock, or transitioning state, additional database constraints or conditional updates may be needed. Optimistic locking does not replace all integrity constraints.

## Database Constraints and Mapping

JPA annotations can describe part of the schema such as `nullable = false`, `unique = true`, and `@UniqueConstraint`. Hibernate also offers proprietary extensions like `@Check`, though it is not a standard JPA annotation. Schema migrations should be the primary source of truth in real deployment environments.

Illustrative DDL example:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE order_lines (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    product_id UUID NOT NULL,
    quantity_amount NUMERIC(19, 4) NOT NULL CHECK (quantity_amount > 0),
    quantity_unit VARCHAR(12) NOT NULL,
    unit_price_amount NUMERIC(19, 4) NOT NULL CHECK (unit_price_amount >= 0),
    unit_price_currency CHAR(3) NOT NULL
);
```

The example omits foreign keys to `customer` or `product` because they are modeled as separate aggregates and may belong to different contexts/data stores. If the tables share a database and storage policy requires referential enforcement, physical foreign keys can be added while keeping scalar IDs in the domain model.

Constraints protect data at the database layer; the aggregate must still enforce business rules to provide meaningful behavior and errors. Not every invariant can be expressed as a row-level `CHECK`. For example, "a placed order must have at least one line" requires logic in the root or an appropriate additional storage mechanism.

In production, use versioned migrations for controlled schema changes. Hibernate schema generation is useful during development or testing, but `ddl-auto=update` should not automatically modify a production schema without review. Many applications set Hibernate to `validate` mode to verify mappings against migration-managed schemas.

## JPA Lifecycle Callbacks Do Not Replace Domain Behavior

JPA provides callbacks such as `@PrePersist`, `@PreUpdate`, `@PostLoad`, and `@PostPersist`. They fit certain technical tasks like assigning persistence timestamps or preparing simple persistence data. Important domain policies should not be placed in callbacks.

For example, do not rely on `@PreUpdate` to decide whether an order can be cancelled. Callbacks may run during flush context, fail to express business intent clearly, and do not replace `order.cancel(reason)`. Similarly, do not publish domain events directly from `@PostPersist`: callbacks do not guarantee messages are sent reliably alongside the transaction.

If an aggregate raises Domain Events, events can be collected after domain behavior succeeds and written to an outbox record in the same transaction as the aggregate. A separate relay sends integration events after commit. This avoids situations where the database commits successfully but the message is lost, or a message is sent for a change that later rolls back.

## Common Mistakes When Mapping Aggregates

| Mistake | Consequence | Correction |
|---|---|---|
| Creating repositories for individual child entities | Bypasses the Aggregate Root and invariants | Expose repositories at the root level; the root manages child entities |
| Exposing public setters on all fields | Callers can create invalid state | Use named domain behaviors and field access |
| Using `@ManyToOne` to another aggregate out of habit | Creates object links and loads data across boundaries | Store the ID of the referenced aggregate root |
| Cascading `REMOVE` to Customer/Product | Accidentally deletes data owned by other aggregates | Cascade only within lifecycle ownership scope |
| Enabling `orphanRemoval` on every collection | Deletes data when merely removing a reference | Enable only when the child truly cannot exist independently |
| Not updating the owning side of a relationship | Hibernate does not persist the relationship as expected | Root updates both the collection and the owning-side field |
| Using EAGER on every relationship | Loads large graphs, queries hard to control | Explicitly default to LAZY and fetch per use case |
| Returning entities directly over APIs | Lazy loading errors, circular references, leaking internals | Use DTOs/projections |
| Using `@Data` on entities | Generated setters, equals/hashCode, and toString may traverse the graph | Write APIs and equality deliberately |
| Assuming `@Version` on root automatically covers all child changes | May miss aggregate-level concurrency conflicts | Test mapping; force increment or use appropriate locking |
| Putting domain logic in ORM callbacks | Rules are hard to see and hard to test | Place behavior in entities/aggregates/domain policies |
| Letting Hibernate auto-alter production schemas | Schema changes hard to review and roll back | Use versioned migrations and Hibernate validate |

## Process for Mapping an Aggregate

1. **Define domain boundaries:** list the root, child entities, value objects, and aggregate references before writing annotations.
2. **Define lifecycles:** decide which objects are created/deleted with the root and which have independent lifecycles.
3. **Choose mappings:** `@Entity` for entities, `@Embeddable` for value objects, `@ElementCollection` for sets of value objects, entity relationships for owned components within the aggregate.
4. **Designate the owning side:** identify the field holding the foreign key and write helpers to update both sides in memory.
5. **Keep the root as the access gate:** repositories load the root; child entities cannot be modified independently from outside.
6. **Choose cascades and fetches:** cascade by lifecycle, orphan removal by ownership; load relationships per use case.
7. **Design transactions and concurrency:** transactions span a write use case; versions/locks protect concurrent modifications.
8. **Add constraints and migrations:** protect data integrity in the DB and test against the real schema.
9. **Test behavior and mapping:** test domain invariants, cascades, orphan removal, lazy loading, optimistic locks, and rollbacks.

## Review Checklist

- [ ] The Aggregate Root is mapped as an entity with a stable identifier.
- [ ] Repositories operate at the Aggregate Root level.
- [ ] Child entities are modified only through root behavior.
- [ ] ORM relationships only model ownership within the aggregate when appropriate.
- [ ] Other aggregates are referenced by ID without direct object graphs.
- [ ] Value Objects use `@Embedded`, `@Embeddable`, or `@ElementCollection` appropriately.
- [ ] Owning side and inverse side are updated consistently.
- [ ] Cascade and orphan removal accurately reflect business lifecycles.
- [ ] Deletion does not cascade across aggregate boundaries.
- [ ] Fetch strategies are explicitly chosen; N+1 and projections have been considered for read use cases.
- [ ] Entities comply with JPA/Hibernate constructor and proxy requirements.
- [ ] General-purpose setters or Lombok `@Data` are not used in ways that weaken invariants.
- [ ] `@Version` and locking strategies match actual mappings, including child entities.
- [ ] Transactions encompass loading, mutating, and saving the aggregate.
- [ ] Domain Events are published after commit or via a reliable outbox.
- [ ] Database constraints and migrations protect data integrity.
- [ ] Mappings are tested against the actual JPA/Hibernate version and database.

## Conclusion

Mapping Aggregates with JPA and Hibernate requires preserving the ownership and consistency boundaries of the domain model. The Aggregate Root is the entry and persistence point; child entities belonging to the root's lifecycle can use ORM relationships with suitable cascades; Value Objects are embedded or stored as value collections; other aggregates are typically referenced by ID. When combined with deliberate fetch strategies, root-level repositories, clear transactions, optimistic locking, and database constraints, the persistence layer can support a DDD model without losing business meaning.
