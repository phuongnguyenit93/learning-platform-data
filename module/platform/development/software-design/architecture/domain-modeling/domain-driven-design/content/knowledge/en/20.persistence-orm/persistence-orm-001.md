# Domain Model and Persistence Model: When to Share or Separate

In Domain-Driven Design (DDD), the **domain model** expresses business concepts, behaviors, and rules; the **persistence model** expresses how data is organized for storage and querying in a specific persistence mechanism. The two models can share classes when the domain is simple and persistence does not significantly affect the design. When business rules are rich, Aggregate boundaries need protection, or the schema has many specific requirements, separating them often makes the domain model clearer and easier to change.

There is no rule that every DDD application must have two separate sets of classes. Separating models also introduces mapping, conversion, and maintenance costs. The decision should be based on how much the two responsibilities differ, domain complexity, ORM characteristics, and how fast the schema changes.

## 1. The Two Models Serve Two Different Goals

The domain model answers business questions:

- Under what conditions can an order be confirmed?
- Is a customer allowed to change the shipping address after the order has been shipped?
- What rules govern how the total amount is calculated?
- Which Aggregate owns an invariant?
- Which Domain Event does an action produce?

The persistence model answers storage questions:

- Which tables, columns, and keys is the data mapped to?
- Are relationships represented by foreign keys or join tables?
- Which columns need indexes, unique constraints, or a version?
- Which strategy does the ORM use to load relationships?
- How is legacy data migrated to a new schema?

For example, the domain model might represent `Order` as an Aggregate Root with a `confirm()` behavior. The persistence model might store orders in the `orders` table, order lines in `order_lines`, link them with `order_id`, and use a `version` column for optimistic locking.

```mermaid
flowchart LR
    A["Domain Model\nOrder, OrderLine, Money\nBehavior and invariants"]
    B["Repository / Mapper\nConversion and coordination"]
    C["Persistence Model\nOrderRecord, OrderLineRecord\nTables, columns, relations, version"]
    D[("Database")]
    A <--> B
    B <--> C
    C <--> D
```

The two models may overlap structurally in some applications, but their design goals remain different.

## 2. A Domain Model Is Not a Copy of the Schema

A good domain model uses the business language and places behavior where rules can be protected. It should not be designed merely to mirror each table or column.

For example, the `orders` table might contain `status`, `customer_id`, `shipping_address`, and `total_amount`. However, the domain model might need:

- `OrderId` instead of a bare UUID.
- `Money` instead of two separate values `total_amount` and `currency_code`.
- `ShippingAddress` as a Value Object.
- Methods such as `addLine()`, `changeShippingAddress()`, and `confirm()` to protect the lifecycle.
- A collection of `OrderLine` items that can only be modified through the Aggregate Root.

Conversely, the persistence model might need `@Version`, technical columns, foreign keys, audit fields, column names compatible with legacy systems, or structures optimized for querying. Those details are not necessarily business concepts.

A table is also not synonymous with an Entity. One Entity can be stored across multiple tables; multiple domain concepts can be stored together in one table; a Value Object can be embedded in the record of its owning Entity. Storage structure is a technical decision based on querying, consistency, and operational requirements.

## 3. When Can the Domain Model and Persistence Model Share Classes?

Sharing classes can be a reasonable choice when:

- The application is primarily CRUD with simple business rules.
- Data objects nearly coincide with business concepts.
- The ORM does not force classes to have behaviors or relationships that weaken the model.
- The schema changes infrequently and has few special persistence needs.
- The team accepts a level of dependency on the ORM to reduce the number of classes and mappings.
- The benefit of separation is not yet large enough to justify the cost of maintaining two models.

For example, an internal catalog management application has a `Category` object with a name, description, and active status. If the rules only consist of validating a required name and enabling/disabling the category, a single class that both carries simple behavior and is mapped by JPA can be clear enough.

```java
@Entity
@Table(name = "categories")
public class Category {
    @Id
    private UUID id;

    @Column(nullable = false, unique = true)
    private String name;

    @Column(nullable = false)
    private boolean active;

    protected Category() {
        // For ORM.
    }

    public Category(UUID id, String name) {
        this.id = Objects.requireNonNull(id);
        rename(name);
        this.active = true;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Category name is required");
        }
        this.name = newName.trim();
    }

    public void deactivate() {
        this.active = false;
    }
}
```

This is a deliberate choice: the class is both a domain object and a JPA entity. The annotations and the ORM constructor are persistence dependencies accepted for the sake of simplicity. If rules or storage needs become more complex later, the models can be separated.

## 4. When Should the Two Models Be Separated?

Separating the domain model and persistence model is often useful when one or more of the following signs appear:

- The domain model has rich behavior and invariants, while the ORM requires unsuitable constructors, setters, or mutable relationships.
- The Aggregate needs strict access control, whereas persistence needs to manipulate collections or relationships differently.
- The schema must remain compatible with legacy systems, and column names or table structures do not reflect the business language.
- A domain object needs to be stored across multiple tables or combine data from multiple sources.
- A read model needs denormalization or joining multiple tables to optimize queries.
- The application has multiple storage mechanisms or needs to evolve the database independently from the domain model.
- ORM proxies, lazy loading, or cascades leak persistence behavior into the domain model.
- The API model, reporting model, and domain model have markedly different shapes.

For example, `Order` is an Aggregate Root with invariants regarding order lines and status. JPA, however, needs to manage `@OneToMany` relationships, a no-argument constructor, foreign keys, cascades, and a version. If these requirements make it difficult for the domain class to preserve encapsulation, separate `OrderRecord` and `OrderLineRecord` classes can be used in infrastructure.

## 5. Example of a JPA-Independent Domain Model

The domain model focuses on business meaning and carries no ORM annotations:

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    private Order(OrderId id, List<OrderLine> lines, OrderStatus status) {
        this.id = Objects.requireNonNull(id);
        this.lines = new ArrayList<>(lines);
        this.status = Objects.requireNonNull(status);
    }

    public static Order create(OrderId id) {
        return new Order(id, List.of(), OrderStatus.DRAFT);
    }

    public static Order reconstitute(
        OrderId id,
        List<OrderLine> lines,
        OrderStatus status
    ) {
        return new Order(id, lines, status);
    }

    public void addLine(OrderLine line) {
        requireDraft();
        lines.add(Objects.requireNonNull(line));
    }

    public void confirm() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new OrderMustContainAtLeastOneLine();
        }
        status = OrderStatus.CONFIRMED;
    }

    public OrderId id() {
        return id;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    public OrderStatus status() {
        return status;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderCannotBeChanged(status);
        }
    }
}
```

This snippet is a simplified example; `OrderLine`, `OrderId`, `OrderStatus`, and the exceptions are defined separately. The `reconstitute()` factory is intended for reconstructing the Aggregate from persisted data. It should verify that the restored data satisfies the required invariants; you should not create an arbitrary restoration path that allows invalid state to be loaded.

The domain model does not know which table JPA uses, how collections are cascaded, or which column stores the version. It only knows the behaviors and rules of an order.

## 6. The Persistence Model Reflects ORM and Schema Needs

Persistence classes can have a structure tailored to JPA:

```java
@Entity
@Table(name = "orders")
class OrderRecord {
    @Id
    UUID id;

    @Column(nullable = false)
    String status;

    @Version
    long version;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL,
               orphanRemoval = true, fetch = FetchType.LAZY)
    List<OrderLineRecord> lines = new ArrayList<>();

    protected OrderRecord() {}
}

@Entity
@Table(name = "order_lines")
class OrderLineRecord {
    @Id
    UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    OrderRecord order;

    @Column(nullable = false)
    String sku;

    @Column(nullable = false)
    int quantity;

    protected OrderLineRecord() {}
}
```

`OrderRecord` and `OrderLineRecord` are persistence structures. They can have mutable collections and bidirectional relationships to serve the ORM. `version` is a concurrency detail; `mappedBy`, `cascade`, and `orphanRemoval` are persistence configurations. The domain model does not need to know about these details.

In a separated design, `OrderRecord` should not be returned to the application layer or API. Infrastructure uses it to read/write data and then converts it to the domain model.

## 7. Mapping Between the Two Models

When separated, a mapper or persistence adapter is needed to handle conversion. Simple example:

```java
final class OrderMapper {
    Order toDomain(OrderRecord record) {
        List<OrderLine> lines = record.lines.stream()
            .map(line -> new OrderLine(
                new OrderLineId(line.id),
                new Sku(line.sku),
                Quantity.of(line.quantity)
            ))
            .toList();

        return Order.reconstitute(
            new OrderId(record.id),
            lines,
            OrderStatus.valueOf(record.status)
        );
    }

    OrderRecord toRecord(Order order, OrderRecord target) {
        target.id = order.id().value();
        target.status = order.status().name();

        // Synchronize lines by identity; do not blindly replace the entire collection.
        synchronizeLines(target, order.lines());
        return target;
    }
}
```

The mapper snippet illustrates the responsibility and intentionally omits `synchronizeLines()`. In a real system, collection synchronization must handle added lines, removed lines, modified lines, parent-child relationships, and orphan removal. Do not simply delete all old lines and recreate them if the lines have distinct identities or history.

Mapping can reside in the adapter implementing the Repository. The domain layer only defines the repository interface working with the Aggregate Root:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Infrastructure can implement it using JPA, JDBC, or another storage mechanism. The application service calls the repository in the domain language without depending on `OrderRecord`.

## 8. A Repository Is Not a Per-Table DAO

In DDD, a Repository is typically defined per Aggregate Root. It provides a way to load and save the Aggregate as a consistent unit. A Repository does not necessarily expose every CRUD operation of every table.

For example, `OrderRepository` works with `Order`. Loading `OrderLineRecord` and synchronizing the lines is the adapter's responsibility. There is no need to create an `OrderLineRepository` that lets the application service modify order lines independently if `OrderLine` belongs to the `Order` Aggregate.

For read-only queries, a dedicated query service or read model can be used instead of loading the entire Aggregate. For example, an order list screen may need the order number, customer name, total amount, and creation date; it does not need to reconstitute every behavior of `Order`.

## 9. How Can an ORM Affect the Domain Model?

When sharing classes, you must understand how ORM characteristics can affect the model:

### Constructors and field access

JPA typically requires a no-argument constructor with `public` or `protected` visibility. This can leave the domain class with a constructor solely for the ORM. Field access helps avoid public setters, yet the class still carries mapping annotations and rules.

### Lazy loading and proxies

The ORM may generate proxies or access the database when a lazy relationship is read. If a domain method accidentally traverses a lazy collection outside a transaction, errors or unintended queries may occur. The domain model becomes affected by persistence timing and environment.

### Bidirectional relationships

JPA may require bidirectional references such as `OrderRecord.lines` and `OrderLineRecord.order`. This relationship serves persistence but can complicate the object graph, cause cycles during serialization, and make encapsulation harder to maintain.

### Collections and cascades

The ORM manages collections, dirty checking, cascades, and orphan removal. The way the ORM tracks collections can restrict replacing collections with immutable collections or defensive copies. If the domain needs strict change control, separating the persistence model can be simpler.

### Equality and identity

Domain entities are typically compared by domain identity. ORM proxies, IDs generated upon persist, and entity lifecycles can make `equals()`/`hashCode()` difficult to implement. Mutable attributes or collections should not be included in Entity equality.

These issues do not mean JPA cannot be used with a domain model. They are trade-offs to weigh based on class organization and the specific ORM.

## 10. Value Objects and Persistence Mapping

A Value Object is identified by its values, not by persistence identity. A `Money` can be mapped to two columns `amount` and `currency_code`; an `Address` can be embedded into the customer or order table.

With JPA, `@Embeddable` and `@Embedded` can be used if annotations in domain classes are acceptable. If you want an ORM-independent domain model, create a `MoneyRecord` or corresponding columns in the persistence model and let the mapper convert them.

Do not create a separate table for every Value Object just because it is a class. Likewise, do not treat a Value Object as an Entity just because persistence needs a technical key. Mapping decisions depend on storage and querying needs; identity is still determined by the business.

## 11. Read Models and CQRS: Not All Read Data Is a Domain Entity

Screens, reports, and searches often need joined or aggregated data from multiple Aggregates. Loading Aggregates solely for display can be expensive and place unnecessary pressure on the domain model.

A dedicated read model can be created:

```java
public record OrderListItem(
    UUID orderId,
    String customerName,
    BigDecimal totalAmount,
    String currencyCode,
    Instant submittedAt,
    String status
) {}
```

A query service can map SQL results directly into `OrderListItem`. This is a model for reading, not an Aggregate Root, and should not be used to update order status.

In CQRS, the write model and read model can have different structures. The write model protects behavior and invariants; the read model is optimized for querying. The two models can be updated synchronously or asynchronously depending on consistency and architectural requirements.

## 12. Separating Models Does Not Mean More Mapping Is Better

Every conversion layer has a cost:

- Additional mapper code and tests.
- Risk of data loss or incorrect conversion.
- Having to synchronize changes between the domain model and persistence model.
- Handling identity, collections, relationships, and null data.
- Increased code-reading time when an operation passes through multiple layers.

If the two models are nearly identical and have no independent reasons to change, separating them may only add boilerplate. The goal is to separate when the two models genuinely face different pressures, not to add extra layers to follow an architectural recipe.

## 13. Implementation Strategies

| Strategy | Characteristics | Suitable When |
| --- | --- | --- |
| Shared classes | Domain classes carry ORM annotations and are persisted directly | CRUD or simple domains with little conflict between rules and mapping |
| Separate domain model + persistence model | Mapper converts between Aggregates and persistence records/entities | Rich behavioral domains, or schemas/ORMs with distinct requirements |
| Domain model + separate read model | Write model protects rules; query model optimizes reads | Screens and reports have query needs different from the write model |
| Partial sharing | Some Value Objects or simple types are mapped directly; complex Aggregates are separated | Systems with uneven complexity |

You can start with a simple strategy and split where real pressure exists. Not every module has to use the exact same level of separation.

## 14. Common Mistakes

**Designing the domain model around tables.** Every table becomes a class with getters/setters and no behavior. The model then reflects the schema rather than the business language and rules.

**Putting all ORM annotations into the domain without consideration.** This creates persistence coupling and can force domain classes to accept unsuitable constructors, proxies, or relationships. Share only when those trade-offs are acceptable.

**Splitting every class into two duplicates.** If the domain and persistence models are identical and change together, mappers only add code. Identify concrete benefits before separating.

**Letting persistence entities leak up into the application/API.** The API then depends on the schema, lazy loading, and ORM structure. Return domain results or appropriate DTOs/read models.

**Using a read model to update an Aggregate.** Read models typically lack behavior and invariants. Business changes must go through the write model or Aggregate Root.

**Mapping collections by deleting and recreating everything.** This can lose child line identities, history, foreign keys, or audit trails. Synchronize by identity and Aggregate rules.

**Letting mappers decide business rules.** Mappers convert data; they should not decide whether an order can be confirmed or which price is valid. Rules belong to the domain model or domain service.

**Confusing ORM transactions with Aggregate boundaries.** A transaction can update multiple tables, but that alone does not prove the objects belong to the same Aggregate. Aggregate boundaries are defined by invariants and business consistency.

## 15. Process for Deciding Between Sharing or Separating

When designing a module, you can follow these steps:

1. **Identify domain concepts:** list Entities, Value Objects, Aggregates, and behaviors to protect.
2. **Identify persistence pressures:** look for requirements regarding schema, keys, indexes, legacy compatibility, ORM, queries, and concurrency.
3. **Compare structures:** check whether the domain model is forced to add setters, relationships, or constructors solely so the ORM can work.
4. **Assess independent change:** do domain rules and the schema often change for different reasons?
5. **Choose the minimal separation:** share in simple areas; separate Aggregates or read models where clear differences exist.
6. **Define repositories:** the domain layer works with Aggregate Roots; infrastructure implements persistence and mapping.
7. **Design transactions and versioning:** protect invariants during writes while controlling update conflicts.
8. **Test mappings:** verify round-trip data does not lose identity, state, or Value Objects.
9. **Test domain behavior independently:** domain unit tests should not need to start the ORM or database.
10. **Evaluate costs:** if mapping does not establish a useful boundary, consider sharing classes to reduce complexity.

## 16. Design Review Checklist

- Do domain classes express business terminology and behavior?
- Does the ORM force domain classes to expose setters or public mutable collections?
- Does the domain model depend on table names, column names, or schema details?
- Are there concrete reasons for the domain and persistence models to evolve independently?
- Can the Aggregate Root protect invariants without being bypassed by the ORM?
- Do repositories work with Aggregate Roots rather than letting the application layer manipulate individual tables directly?
- Does mapping preserve identity, relationships, and state?
- Are read models separated from the write model when query needs differ?
- Can domain unit tests run without a database?
- Is the cost of mappers and maintaining two models justified by the benefits of separation?

## 17. Key Principles to Remember

The domain model expresses the business; the persistence model expresses how data is stored. Sharing classes is appropriate when the domain is simple and the ORM does not distort behavior or Aggregate boundaries. Separating is appropriate when the domain has many invariants, the schema/ORM creates distinct pressures, separate read models are needed, or persistence must change independently.

Decide based on real pressures and choose just enough separation. When separating, place mapping in infrastructure, have Repositories work with Aggregate Roots, and keep read models for queries. When sharing, understand ORM dependencies clearly and protect domain behavior through encapsulation. The ultimate goal is an understandable model, accurately stored data, and controlled cost of change.
