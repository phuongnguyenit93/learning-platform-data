# ORM Instantiation Requirements and Protecting Valid State

In Domain-Driven Design (DDD), entities and aggregates must protect invariants so business state always remains valid. However, when using Object-Relational Mapping (ORM), objects are not always constructed in the ordinary way via `new` or a domain factory. An ORM may instantiate objects using reflection, proxies, or provider-specific mechanisms, and then populate data from the database into fields or properties.

This creates an important boundary: **creating a new object in the business domain** differs from **reconstituting an existing object from persistence**. Business constructors and factories protect new creation. The ORM needs an instantiation and hydration mechanism compatible with the framework. When the ORM loads data, the system must still ensure the aggregate is restored in a meaningful state and does not silently accept stale or invariant-violating data.

This lesson focuses on ORM instantiation requirements, how hydration works, the effects of field/property access and proxies, and design options for keeping a domain model valid. Examples use Java and JPA as a baseline; certain proxy, record, and constructor details may vary by ORM provider and version.

## After This Lesson

You will be able to:

- Explain why ORMs require specific constructors and attribute access capabilities.
- Distinguish a creation constructor from a reconstitution/rehydration mechanism.
- Understand how an ORM instantiates entities, populates fields, links associations, and builds proxies.
- Recognize the risks when setters or constructors containing business logic are invoked during hydration.
- Choose between mapping domain entities directly and separating the persistence model from the domain model.
- Protect invariants when reading legacy data, corrupted data, or data written by other systems.
- Use database constraints, lifecycle callbacks, and optimistic locking in their proper roles.
- Test both domain behavior and persist/reload round-trips through the ORM.

## 1. Why Do ORMs Have Special Instantiation Requirements?

In ordinary programming, we typically create objects via constructors or static factories:

```java
Order order = Order.create(customerId, requestedLines, now);
```

The factory receives input data, checks preconditions, constructs value objects, and sets initial state. Once returned, the caller can trust that `Order` is a valid new order under domain rules.

An ORM has a different job. When reading a row from the database, it must instantiate a Java object and populate stored values into that instance. It does not have a command like `PlaceOrder`, nor should it rerun the order creation flow as if the customer had just placed the order again.

A typical loading flow:

```mermaid
flowchart TD
    A[Repository requests loading Order]
    B[ORM locates data in persistence store]
    C[Instantiate instance or proxy]
    D[Hydration: populate fields/properties]
    E[Link associations and collections]
    F[Lifecycle callbacks if present]
    G[Return entity to application]
    A --> B --> C --> D --> E --> F --> G
```

Internal order and details depend on the provider, caching, and fetch strategy. The key point is that the ORM is **restoring persisted state**, not re-executing new creation business logic.

### An ORM is not a domain factory

The ORM needs to construct objects according to persistence structure. A domain factory needs to construct objects according to business rules. These two goals can share a single class in simple models, but you should not assume the constructor invoked by the ORM has verified all domain invariants.

Mixing the two responsibilities can force a constructor to satisfy both the framework and creation rules. That often leads to public empty constructors, setters on every field, or fake default values merely so the ORM can instantiate the object.

## 2. Entity Instantiation Requirements in JPA

For entities following the standard JPA model, note the following requirements:

- An entity class must have a no-argument constructor with `public` or `protected` visibility.
- The entity class must not be `final`.
- Methods and persistent instance fields must not be `final` per JPA entity rules.
- The entity must be a top-level class or a static nested class; inner classes bound to an outer instance are not suitable.

Example:

```java
@Entity
@Table(name = "orders")
@Access(AccessType.FIELD)
public class OrderEntity {
    @Id
    private UUID id;

    @Column(nullable = false)
    private String status;

    @Version
    private long version;

    protected OrderEntity() {
        // For ORM to instantiate entity when reading data.
    }
}
```

A `protected` constructor satisfies JPA's access requirement and restricts ordinary external code from creating an unhydrated persistence entity. Do not use this constructor to set default business states, emit events, or call external services.

### Why should entity classes not be `final`?

Some ORMs build proxies by generating subclasses to support lazy loading or state tracking. If the entity class is `final`, the provider cannot generate a proxy subclass that way. Some providers offer alternative bytecode enhancement mechanisms, though you should not assume every configuration supports the same behavior.

`final` methods can also interfere with interception/proxying. Follow JPA requirements and the documentation of the provider in use.

### Embeddables and value objects

`@Embeddable` is commonly used to map a value object into columns of the owning entity's table. Constructor requirements and support for immutable types can depend on the JPA/provider version. For standard embeddable classes, provide an appropriate no-argument constructor and check provider documentation. Some modern ORMs support records or immutable embeddables in provider-specific ways; do not treat that as uniform capability across all providers.

### Do not generalize JPA requirements to every ORM

Hibernate, EclipseLink, and other persistence libraries may have proprietary extensions or instantiation mechanisms. If using a specific provider, distinguish standard JPA requirements from provider extensions. Domain model design should avoid relying on unverified implicit behavior.

## 3. A No-Argument Constructor Does Not Mean a Valid Object

A no-argument constructor reserved for the ORM may leave fields unpopulated:

```java
protected OrderEntity() {
    // The ORM will populate id, status, and persistence fields afterward.
}
```

While the constructor runs, `id` and `status` may still be `null`. This is not a business `Order` ready for use; it is a technical instance undergoing hydration.

Therefore, do not let application code call this constructor and use the object as a valid aggregate. `protected` visibility reduces accidental calls, though it does not enforce invariants on its own.

### Avoid fake default values

An error-prone habit is assigning default states inside the no-arg constructor just to avoid nulls:

```java
protected OrderEntity() {
    this.status = "DRAFT";
    this.total = BigDecimal.ZERO;
}
```

When the ORM loads data, these values may be overwritten. If hydration fails or a field is not mapped as expected, the object could retain the default values and look valid even though actual data is missing.

The no-arg constructor should be minimal and make no business assumptions. If default values are needed when creating a new order, put them in a domain factory such as `Order.create(...)`.

### Avoid side effects in constructors

Constructors intended for the ORM should not:

- Send emails or messages.
- Make HTTP calls or access other databases.
- Generate new business IDs every time the ORM reloads the entity.
- Write audit events as if the user had just created the object.
- Create child entities or collections as part of a business workflow.
- Read the security context or system clock to determine state.

ORMs may instantiate objects in many situations: queries, refreshes, proxy initialization, or cache restoration. Side effects in constructors can run at unexpected times and repeat unintentionally.

## 4. Distinguishing Creation and Reconstitution

In a domain model, distinguish two operations:

- **Creation:** begins a new business lifecycle, validates the incoming command, establishes initial state, and may emit domain events such as `OrderPlaced`.
- **Reconstitution/Rehydration:** recreates an existing object from a snapshot/persistence state, preserving its recorded identity and state without pretending the business event just happened again.

Example:

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private final OrderStatus status;

    private Order(
        OrderId id,
        CustomerId customerId,
        List<OrderLine> lines,
        OrderStatus status
    ) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.lines = List.copyOf(lines);
        this.status = Objects.requireNonNull(status);
        validateState();
    }

    public static Order create(
        OrderId id,
        CustomerId customerId,
        List<OrderLine> requestedLines
    ) {
        if (requestedLines == null || requestedLines.isEmpty()) {
            throw new EmptyOrderCannotBePlacedException();
        }
        return new Order(
            id, customerId, requestedLines, OrderStatus.DRAFT
        );
    }

    public static Order rehydrate(OrderSnapshot snapshot) {
        return new Order(
            snapshot.id(),
            snapshot.customerId(),
            snapshot.lines(),
            snapshot.status()
        );
    }

    private void validateState() {
        if (lines.isEmpty() && status != OrderStatus.DRAFT) {
            throw new InvalidPersistedOrderException(id);
        }
    }
}
```

The example omits snapshot types and other rules for brevity. Both factories produce an `Order` with valid invariants, yet their intent differs. `create(...)` expresses starting a new order; `rehydrate(...)` restores an existing state and does not emit `OrderPlaced`.

### Rehydration is not replaying a new use case

If reading an order from the database invoked `Order.create(...)` every time, the system could regenerate events, IDs, or wrong initial states. Rehydration must preserve the stored identity and state, then verify they still satisfy the required invariants.

### Sharing an internal constructor is fine

The example above uses a single private constructor to initialize structure and check common invariants. Two public factories express the two distinct intents. In complex domains, separate factories or a dedicated `OrderReconstitutor`/mapper can be used.

## 5. How Does ORM Hydration Work?

Hydration is the process by which an ORM loads persistence data into an instance. Conceptually, the steps typically include:

1. Identify the entity to load and read the corresponding data.
2. Create an instance or proxy using the provider's mechanism.
3. Populate persistent attributes via field access or property access.
4. Wire relationships and collections according to the fetch plan.
5. Apply persistence context management state, dirty tracking, and version.
6. Run appropriate lifecycle callbacks if declared by the entity.

Do not rely on a specific ordering across all associations or callbacks unless guaranteed by the specification/provider. In particular, do not assume the entire object graph has already been loaded when an entity is returned.

### Field access

If mapping annotations are placed on fields, JPA uses field access. The provider can read/write fields directly via persistence mechanisms without calling business setters.

```java
@Entity
@Access(AccessType.FIELD)
public class CustomerEntity {
    @Id
    private UUID id;

    @Column(name = "credit_limit")
    private BigDecimal creditLimit;

    protected CustomerEntity() {}
}
```

This is helpful when you want to keep setters private or omit setters from the application API. However, it also means checks inside setters are not a reliable barrier for protecting state loaded by the ORM.

### Property access

If mappings are placed on getters, the provider uses property access and may call the corresponding setters to populate data.

```java
@Entity
@Access(AccessType.PROPERTY)
public class CustomerEntity {
    private UUID id;
    private BigDecimal creditLimit;

    protected CustomerEntity() {}

    @Id
    public UUID getId() {
        return id;
    }

    protected void setId(UUID id) {
        this.id = id;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    protected void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }
}
```

With property access, setters may be called during hydration. However, do not assume setters are called in business order or that all related fields are already populated when a given setter runs.

### Do not use setters to check multi-attribute invariants

Suppose `validFrom` and `validTo` must form a valid range. If `setValidFrom(...)` checks `validTo` immediately, the ORM may call that setter before `validTo` has been populated. The object might be rejected even though the final data is valid.

Conversely, if setters merely assign values so the ORM can hydrate, application code might call them and create invalid state. Therefore, property setters on persistence entities should not be treated as business APIs. Use explicit domain behaviors and validate the complete snapshot after reconstitution.

## 6. How Proxies and Lazy Loading Affect Entities

ORMs may use proxies to defer loading an association or entity until the application actually accesses it. A proxy is a stand-in object for an entity that may only know its ID before full data is loaded.

For example, `order.getCustomer()` might return a proxy of `CustomerEntity`. Only when calling a method that requires real data does the provider query the database.

### Consequences for class design

- Entities must meet JPA's non-final requirement when the provider uses subclass proxies.
- Constructors and accessor methods must be compatible with the provider's proxy mechanism.
- Accessing lazy associations outside the persistence context can cause lazy initialization errors.
- `equals()` and `hashCode()` must not accidentally trigger loading the entire object graph.
- Serializing entities/proxies directly to an API can cause cycles, unexpected queries, or data leaks.

### Be careful with `equals` and `hashCode`

Entities have identity; value objects have value equality. With proxied entities, strict `getClass()` comparison can yield different results between the real class and the proxy subclass. How equality is implemented depends on the ID strategy and provider.

Some principles:

- Do not use all mutable fields to compute a hash code for entities placed in a `HashSet`/`HashMap`.
- Do not access lazy associations inside `equals()` or `hashCode()`.
- Clarify identity before and after persist, especially when IDs are database-generated.
- Test equality with proxies if the application relies on that behavior.

No single `equals/hashCode` snippet is universally right for every ID strategy and ORM. Follow your provider's guidance and the domain's identity model.

### Do not let proxies leak past the persistence boundary

The application/query layer should return appropriate DTOs or read models rather than passing ORM proxies to controllers. If the domain model is separated from persistence entities, mappers can load needed data inside the persistence context and produce independent domain snapshots.

## 7. Two Mapping Strategies: Direct Domain Entities vs. Separate Persistence Model

No single strategy suits every project. The choice depends on domain complexity, ORM needs, immutability requirements, and mapping cost.

### Strategy A: map domain entities directly

For simple models, a domain entity can simultaneously be a JPA entity:

```java
@Entity
@Table(name = "orders")
@Access(AccessType.FIELD)
public class Order {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Version
    private long version;

    protected Order() {
        // For ORM.
    }

    public void confirm() {
        if (status != OrderStatus.ACCEPTED) {
            throw new OrderCannotBeConfirmedException();
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

Advantages:

- Fewer classes and less mapping.
- Fits simple domains whose persistence structure closely mirrors the domain model.
- Easy to implement when the provider handles the chosen types and relationships well.

Risks:

- Domain classes must satisfy ORM constructor, proxy, and mapping rules.
- The ORM can populate fields directly, bypassing business methods.
- Annotations, lazy loading, and persistence collections can influence domain design.
- Reconstituting legacy data and validating invariants need separate consideration.

If choosing this approach, keep fields private, minimize the no-arg constructor, avoid arbitrary public setters, and provide meaningful domain behaviors. Add post-load validation or an appropriate recovery mechanism if persisted data might be invalid.

### Strategy B: separate persistence model from domain model

For complex domains or when an ORM-independent domain model is required, use a persistence class to map the database and a mapper to build the domain aggregate.

```java
@Entity
@Table(name = "orders")
@Access(AccessType.FIELD)
public class OrderRow {
    @Id
    private UUID id;

    @Column(nullable = false)
    private UUID customerId;

    @Column(nullable = false)
    private String status;

    @Version
    private long version;

    protected OrderRow() {}

    // Getters for the mapper; do not expose this entity to the application.
}
```

The domain model keeps its own constructors/factories and invariants:

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final OrderStatus status;

    private Order(OrderId id, CustomerId customerId, OrderStatus status) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.status = Objects.requireNonNull(status);
        validateState();
    }

    public static Order rehydrate(OrderSnapshot snapshot) {
        return new Order(
            snapshot.id(), snapshot.customerId(), snapshot.status()
        );
    }

    private void validateState() {
        // Check domain invariants on the complete snapshot.
    }
}
```

The mapper converts the persistence representation into a domain snapshot:

```java
public final class OrderMapper {
    public Order toDomain(OrderRow row) {
        return Order.rehydrate(new OrderSnapshot(
            new OrderId(row.id()),
            new CustomerId(row.customerId()),
            OrderStatus.valueOf(row.status())
        ));
    }

    public void copyToRow(Order order, OrderRow row) {
        // Copy domain values into persistence fields.
    }
}
```

This is a skeleton example; a real mapper must map all order lines, value objects, versions, and related data. If a status in the database is unrecognized, the mapper should report a data error or apply an explicit migration policy, not silently fall back to a default status.

Advantages:

- The domain model does not need to meet ORM proxy/constructor requirements.
- Immutable domain objects and fully validating factories can be used.
- Persistence schemas can change with minimal impact on the domain model.
- The mapper establishes a clear boundary to catch stale or invalid data.

Costs:

- Additional classes and mapping code.
- Must manage identity, versions, and relationships between persistence rows and aggregates.
- May require query tuning to avoid loading or mapping too much data.

### Which strategy to choose?

| Criterion | Domain entity is JPA entity | Separate persistence model |
| --- | --- | --- |
| Domain complexity | Simple to moderate | Moderate to complex, many invariants |
| Upfront cost | Lower | Higher due to mappers and snapshots |
| ORM dependency | Domain classes bear ORM requirements | Primarily persistence model bears ORM requirements |
| Immutable domain | Harder with mutable JPA entities | Easier to organize |
| Validation on rehydrate | Requires an explicit post-hydration check | Factory/mapper can validate snapshot before constructing domain object |
| Schema changes | May leak into domain classes | Isolated through the mapper |

Do not separate the persistence model merely to have more layers. Use it when the benefits of isolation and domain protection outweigh the mapping cost.

## 8. Protecting Invariants When the ORM Loads Data

Creation constructors can validate input data. However, with field access, the ORM can write directly to fields after the constructor has run. Therefore, validation inside a constructor does not automatically guard hydrated data.

For example, `Order` requires:

- `id` and `customerId` are non-null.
- `status` must be a known status.
- A confirmed order must contain at least one order line.
- Total amount must match the lines per domain rules.

If the ORM loads `status = CONFIRMED` yet the line collection is empty due to faulty mapping or corrupted data, the constructor has already executed before fields were populated. The system needs a verification point once the complete required snapshot is present.

### Approach 1: use a rehydration factory and mapper

This is straightforward when the domain model is separated from persistence entities. The mapper loads the required data, assembles a complete snapshot, and calls `Order.rehydrate(snapshot)`. The factory checks invariants before returning the domain object.

The benefit is that validation rules live in the domain and do not depend on ORM hydration order.

### Approach 2: validate state after load

If using JPA entities directly as domain entities, `@PostLoad` can be used to verify local conditions once data is loaded:

```java
@Entity
@Access(AccessType.FIELD)
public class DateWindowEntity {
    @Id
    private UUID id;

    private Instant startsAt;
    private Instant endsAt;

    protected DateWindowEntity() {}

    @PostLoad
    private void validateLoadedState() {
        if (startsAt == null || endsAt == null || !startsAt.isBefore(endsAt)) {
            throw new PersistenceException("Invalid persisted date window");
        }
    }
}
```

`@PostLoad` runs after the provider loads the entity per lifecycle callbacks. The example only checks two already-mapped scalar fields. It is not the place to call external services, query additional aggregates, emit domain events, or run business workflows.

If an invariant depends on lazy collections or associations, the callback may run before those relationships are loaded. Do not force-load the entire object graph inside a callback. Use a mapper/reconstitution or a deliberate verification step after loading sufficient data.

### Approach 3: validate using database constraints

The database can protect certain structural conditions:

```sql
CREATE TABLE date_windows (
    id UUID PRIMARY KEY,
    starts_at TIMESTAMP NOT NULL,
    ends_at TIMESTAMP NOT NULL,
    CONSTRAINT ck_date_window_order CHECK (starts_at < ends_at)
);
```

`NOT NULL`, `CHECK`, `UNIQUE`, foreign keys, and other constraints prevent invalid data from multiple write paths, not only from the current Java application.

However, database constraints do not replace domain invariants. A rule depending on multiple objects, time-based policies, user permissions, or workflows cannot always be fully expressed as SQL constraints.

### Combining multiple layers of protection

A resilient design usually combines:

- Domain factories and aggregate behaviors to enforce business rules.
- Rehydration validation to detect stale or invalid data upon restoration.
- Database constraints to protect integrity in storage.
- Migrations and data repair to handle historical data that no longer conforms.
- Integration tests to confirm the ORM mapping truly preserves state.

## 9. Lifecycle Callbacks Are Not the Place for Business Logic

JPA provides callbacks like `@PrePersist`, `@PostPersist`, `@PreUpdate`, `@PostUpdate`, `@PostLoad`, and `@PreRemove`. They are useful for certain operations tied to the persistence lifecycle, yet should not replace Application Services or Domain Events.

For instance, callbacks may be used to:

- Verify certain persistence fields have been loaded.
- Set technical metadata such as `updatedAt` when policy is clearly defined.
- Normalize a simple persistence value.
- Record technical information suited to the lifecycle.

Do not use callbacks to:

- Send emails or call a message broker directly.
- Make HTTP calls or query external services.
- Execute multi-step business workflows.
- Create domain events as though the user just executed a command.
- Arbitrarily access lazy associations or `EntityManager`.

Callbacks can execute across various persistence operations and depend on provider behavior. If a callback sends a message and the transaction later rolls back, the system may broadcast a fact that never happened. For events requiring publication, write an outbox record within the application transaction.

### `@PostLoad` does not replace rehydration

`@PostLoad` is a persistence lifecycle hook, not a domain factory. It does not provide a complete contract for reconstituting an aggregate, especially when invariants involve multiple associations or translating data from legacy schemas. Use it for simple, local checks; use a mapper/reconstitution when validating the full domain model.

## 10. Value Objects and ORM Mapping

Value Objects are typically immutable and defined by their values. An ORM, however, must map attributes into columns or documents. Choose a mechanism where persistence does not break value object semantics.

### Embeddable

A value object like `Money` can be mapped with `@Embeddable`:

```java
@Embeddable
@Access(AccessType.FIELD)
public class MoneyEmbeddable {
    @Column(name = "amount", nullable = false)
    private BigDecimal amount;

    @Column(name = "currency", nullable = false, length = 3)
    private String currency;

    protected MoneyEmbeddable() {}

    public BigDecimal amount() {
        return amount;
    }

    public String currency() {
        return currency;
    }
}
```

The mapper can convert `MoneyEmbeddable` into domain `Money` via a factory validating precision, currency, and rounding rules. When using immutable embeddables or records, verify that your provider and version support that instantiation style.

### Do not let null representation break invariants

An embeddable may span multiple columns. Depending on the mapping/provider, an all-null column group may be represented as a null reference rather than an object with null fields. Define in the domain whether `Money` is allowed to be absent, and how the mapping distinguishes "absent value" from "zero value".

### Immutable Value Objects and field access

If the ORM writes directly to an embeddable's fields, the value object's validating constructor might not be used to instantiate it. With a separated domain model, the mapper converts the persistence representation through the domain factory. When using immutable value objects directly, rely on official provider support and test real hydration behavior.

## 11. Migrations and Historical Data

Invariants can change as the business evolves. For instance, the system previously allowed confirmed orders with no lines because data was imported from a legacy system; now a new rule requires every confirmed order to have at least one line.

Simply adding validation to `rehydrate(...)` can prevent the system from reading legacy data. Do not drop validation just to keep the application running without understanding the consequences.

A remediation workflow may include:

1. Identify which historical records violate the new invariant.
2. Classify records that can be fixed automatically versus records needing a business decision.
3. Write auditable and safely rerunnable migrations/data repairs.
4. Preserve origin markers or repair history if auditing is needed.
5. Deploy the new validation once data is normalized or an explicit compatibility policy is in place.
6. Monitor rehydration failures to detect any remaining faulty write sources.

### Do not turn bad data into default state

If the database contains `status = 'CONFIRMED_V2'` yet the current enum does not recognize it, do not silently turn it into `DRAFT`. That erases historical truth and can permit invalid behaviors. Report a contextual mapping error, run a migration, or design an intentional compatibility policy.

## 12. Versioning, Optimistic Locking, and Write Integrity

ORMs commonly support optimistic locking via `@Version`:

```java
@Entity
public class OrderEntity {
    @Id
    private UUID id;

    @Version
    private long version;

    protected OrderEntity() {}
}
```

Versioning detects when two transactions concurrently update the same record from different versions. It is not a domain invariant, yet it is a persistence mechanism protecting concurrent updates.

When an optimistic locking conflict occurs, the application can reload the aggregate and decide whether to retry or return a conflict. Do not automatically retry every command if the action has external effects or is not idempotent.

### Database constraints and domain validation complement each other

- The domain checks rules in business terms before accepting behavior.
- The database protects integrity at write time, even when other writers exist.
- Optimistic locking detects updates based on stale state.
- The application decides how to respond or retry per use case.

Do not rely solely on Java-side validation because batch jobs, migrations, or other services may write directly to the database. Nor should all business logic be moved into SQL constraints, since the domain must express rules and outcomes meaningfully to users.

## 13. Testing the ORM and Post-Reconstitution State

A unit test calling a constructor or factory does not prove the ORM can instantiate and hydrate an entity properly. Both domain and persistence must be tested.

### Domain unit tests

- `create(...)` rejects invalid input data.
- `rehydrate(...)` rejects snapshots violating invariants.
- Rehydration preserves recorded identity, state, and data.
- Rehydration does not re-emit creation events or repeat side effects.
- Domain behavior after rehydration continues to work correctly.

### Persistence integration tests

- The ORM can instantiate the entity via the provided constructor.
- Persisting and reloading preserves data accurately.
- Field/property access works per the chosen mapping.
- Embeddables/value objects map properly, including null/zero and precision.
- Lazy proxies work within the persistence context and are not misused outside it.
- `@PostLoad` checks only necessary state and produces no side effects.
- Database constraints reject invalid data.
- Optimistic locking detects concurrent updates.

### Testing historical data

Include tests for legacy records or obsolete enum values if the system supports migrations across versions. Tests must confirm errors are detected or migrations transform properly without silently assigning default states.

### Round-trip test example

```java
@DataJpaTest
class OrderPersistenceTest {
    @Autowired EntityManager entityManager;

    @Test
    void persistsAndReloadsOrderState() {
        OrderEntity row = new OrderEntity(/* appropriate factory/fixture */);
        entityManager.persist(row);
        entityManager.flush();
        UUID id = row.getId();

        entityManager.clear();

        OrderEntity reloaded = entityManager.find(OrderEntity.class, id);
        assertNotNull(reloaded);
        assertEquals("DRAFT", reloaded.getStatus());
    }
}
```

This is an illustrative skeleton; constructors/fixtures and getters are simplified. `entityManager.clear()` forces the persistence context to evict managed instances so the subsequent `find` actually reads back from the persistence store or lower-level cache depending on configuration.

## 14. Common Mistakes

- **Using a public no-arg constructor as an entity creation API:** application code may instantiate empty persistence objects and misuse them.
- **Putting business logic in the ORM constructor:** hydration may trigger side effects or produce wrong initial states.
- **Assuming constructor validation guards ORM-loaded data:** field access can write fields directly after the constructor runs.
- **Using setters to validate multi-field invariants:** the ORM may call setters in an order incompatible with business logic.
- **Exposing public setters for all attributes:** callers can mutate state outside aggregate behaviors.
- **Making entities `final` or persistent methods `final`:** may conflict with proxies and JPA requirements.
- **Emitting events in `@PostLoad` or `@PostPersist`:** reading data may cause duplicate business effects or events before transaction completion.
- **Making HTTP/other database calls in lifecycle callbacks:** couples the persistence lifecycle to the network and makes testing hard.
- **Believing `@PostLoad` validates the entire aggregate graph:** associations may not yet be loaded.
- **Exposing ORM proxies to the API:** causes unexpected lazy loading, serialization cycles, and persistence coupling.
- **Using a single persistence class as the domain model despite complex invariants:** mapping and framework concerns can dominate domain design.
- **Separating the persistence model without reason:** increases mapping code without adding value.
- **Ignoring legacy data when invariants change:** new validation can break reading historical records.
- **Validating only in Java:** other writers can insert invalid data into the database.
- **Relying only on database constraints:** domain rules and business messages are inadequately modeled.

## 15. Process for Designing ORM-Compatible Entities

When mapping an aggregate/entity to an ORM, follow these steps:

1. **Choose the model:** can the domain entity double as the persistence entity, or is a separate persistence model needed?
2. **Check provider requirements:** no-arg constructor, final classes/methods, proxies, field/property access, and embeddable support.
3. **Separate creation from reconstitution:** creation factories enforce creation rules; rehydration restores an existing snapshot.
4. **Keep the ORM constructor minimal:** do not emit events, call services, or create fake business states.
5. **Choose access strategy:** field access or property access; understand how the provider populates data.
6. **Protect invariants after hydration:** mapper/factory or post-load validation on complete state.
7. **Protect the database:** `NOT NULL`, `CHECK`, `UNIQUE`, foreign keys, and version where appropriate.
8. **Manage proxies/lazy loading:** prevent persistence proxies from leaking past boundaries and keep `equals/hashCode` from triggering unintended loads.
9. **Design migrations:** determine how historical data is handled when domain rules change.
10. **Test round-trips:** persist, clear, reload, verify mapping, invariants, and concurrency.

## Review Checklist

- [ ] JPA entities meet provider constructor and proxy requirements.
- [ ] The no-arg constructor has appropriate visibility and serves only the ORM.
- [ ] The ORM constructor does not generate business IDs, emit events, or call external services.
- [ ] Creation factories and rehydration factories have distinct semantics.
- [ ] The ORM access strategy is clearly defined.
- [ ] Setters are not relied upon to protect multi-attribute invariants during hydration.
- [ ] Field access is not mistakenly assumed to execute setter validation.
- [ ] Proxies and lazy associations do not leak across API/application boundaries.
- [ ] Equality/hashCode are compatible with identity and proxy strategies.
- [ ] Rehydration validates complete snapshots when needed.
- [ ] Lifecycle callbacks contain no workflows or external I/O.
- [ ] Database constraints complement domain validation.
- [ ] Historical data has a migration plan when invariants change.
- [ ] Integration tests cover persist/load, callbacks, proxies, and optimistic locking.

## Conclusion

The ORM needs to instantiate and populate entities via persistence mechanisms, whereas the domain model needs to create and restore objects according to business rules. A no-arg constructor and proxy compatibility are technical requirements; they do not prove an object is valid. Separate creation from rehydration, understand field/property access, keep side effects out of constructors and lifecycle callbacks, and verify state once hydration completes. Simple domains can map JPA entities directly if boundaries are carefully maintained; complex domains benefit from a separate persistence model with mappers and rehydration factories to protect invariants more clearly. Database constraints, migrations, and integration tests complete the safety net so reconstituted data retains true meaning in the domain model.
