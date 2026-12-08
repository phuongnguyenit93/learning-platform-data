# Lazy Loading, Proxies, and Impact on equals and hashCode

In Java applications using JPA/Hibernate, an entity can be loaded lazily (lazy loading). Instead of reading all relationships immediately when querying, the ORM may return a **proxy** or collection wrapper representing unpopulated data. When the application accesses that data while the persistence context is still active, Hibernate executes the necessary query.

This mechanism avoids loading a large object graph when only part of the data is needed. However, proxies can expose differences between the actual class and the proxy class, and between loaded objects and unloaded objects. If `equals()` or `hashCode()` relies on `getClass()`, uninitialized fields, lazy relationships, or IDs generated only after persist, seemingly identical entities may fail equality checks or have hash codes that change over time.

This article explains how lazy loading and proxies work, common mistakes when accessing relationships, their impact on equality/hash code, and how to choose an appropriate strategy for entities in a DDD model.

## 1. What Is Lazy Loading?

Lazy loading is a strategy that loads portions of data only when needed. In JPA, relationships can be configured as `LAZY`; Hibernate typically creates a proxy for to-one relationships or a collection wrapper for to-many relationships.

For example, an order has a customer and multiple order lines:

```java
@Entity
public class OrderEntity {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private CustomerEntity customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private Set<OrderLineEntity> lines = new HashSet<>();
}
```

When querying `OrderEntity`, the ORM may load only the row from the `orders` table. The `customer` relationship may be represented by a proxy and `lines` by an uninitialized collection wrapper. When calling `order.getCustomer().getName()` or iterating over `order.getLines()`, Hibernate may issue SQL to load the data.

### 1.1. EAGER and LAZY are not merely two performance toggles

- **EAGER:** the relationship must be loaded per the mapping when the entity is fetched. The ORM may use a join or additional queries; EAGER does not guarantee a single SQL statement.
- **LAZY:** relationship data may be deferred until accessed. An active persistence context is required for the ORM to load the data if not yet initialized.

`LAZY` does not mean "guaranteed not to load", and `EAGER` does not mean "always join". Actual loading depends on mapping, query, fetch plan, provider, and ORM version.

In JPA, `@ManyToOne` and `@OneToOne` default to EAGER per the specification, while `@OneToMany` and `@ManyToMany` default to LAZY. Many teams proactively declare fetch types and fetch plans to avoid relying on defaults. For to-one relationships, using LAZY requires noting proxy/bytecode enhancement support and provider-specific behavior.

### 1.2. Why is lazy loading needed?

Suppose a screen only displays the order ID and status. If every order load pulled in the customer, addresses, all order lines, payment history, and delivery history, the system would read far more data than necessary.

Lazy loading can help:

- Reduce the columns and relationships loaded when unnecessary.
- Avoid building unnecessarily large object graphs.
- Allow use cases to load data on demand.
- Lower query overhead in flows that use only part of an aggregate.

However, lazy loading can also generate many small queries if the application accesses relationships inside a loop. Therefore, design fetch plans per use case instead of treating lazy loading as an automatic performance solution.

## 2. How Do Proxies Work in Hibernate?

A proxy is an object representing an entity that has not yet been fully populated. Hibernate can generate a proxy subclass extending the entity class or use bytecode enhancement to defer loading data. The proxy holds identifier information and knows how to load real state when an operation needs missing data.

Example:

```java
OrderEntity order = entityManager.find(OrderEntity.class, 100L);
CustomerEntity customer = order.getCustomer();
```

Depending on mapping and persistence context state, `customer` may be a proxy. Obtaining the proxy does not necessarily query the entire `customers` row. Only when calling a property requiring real state does the ORM initialize the proxy.

### 2.1. A proxy does not necessarily have the same runtime class as the entity

If the entity class is `CustomerEntity`, the returned object may have a Hibernate-generated runtime class, such as a proxy subclass. Consequently:

```java
customer.getClass() == CustomerEntity.class
```

may evaluate to `false`, even though the object represents a `CustomerEntity` with a specific identifier.

This is one reason why implementing `equals()` with a `getClass()` comparison runs into trouble when one side is a loaded entity and the other is a proxy.

### 2.2. Accessing ID vs. accessing state differs

A proxy can often supply its identifier without loading the whole entity. Accessing other attributes, however, may initialize the proxy and issue SQL. Exact details depend on the provider, access strategy, enhancement, and how the identifier is declared.

Do not assume every getter is free. A seemingly read-only method can trigger a query if it accesses a lazy relationship or an unpopulated field.

### 2.3. Collection wrappers are also proxies in practical terms

For `@OneToMany` or `@ManyToMany`, Hibernate can replace a regular `Set`/`List` with an implementation that tracks initialization state, dirty checking, and persistence operations.

Example:

```java
Set<OrderLineEntity> lines = order.getLines();
```

Obtaining the collection reference does not necessarily load its elements. Operations such as `size()`, `iterator()`, `contains()`, or iterating over the collection may trigger a query, depending on collection type and loaded state.

Because the collection wrapper performs tracking, do not replace or manipulate the collection in ways that break the dirty checking the ORM relies on. At the same time, never let an entity's `equals()`/`hashCode()` traverse lazy collections.

## 3. Persistence Context and Proxy Lifecycle

The JPA persistence context manages entities loaded or persisted within a unit of work. Hibernate uses this context to track entity identity, state, and modifications.

An uninitialized proxy can load data while the persistence context remains open. If the proxy is accessed after the session/entity manager is closed, Hibernate no longer has a way to execute the query.

### 3.1. LazyInitializationException

Example:

```java
OrderEntity order = orderRepository.findById(100L).orElseThrow();
entityManager.close();

int lineCount = order.getLines().size(); // May throw LazyInitializationException
```

The error occurs because the collection has not been initialized, yet the persistence context has closed. This is not a missing-data error; it is an error from accessing lazy state outside the persistence context scope.

### 3.2. Do not solve this by turning on EAGER for every relationship

Switching every relationship to EAGER may make a lazy error disappear in one flow while causing excessive data loading, complex joins, or N+1 queries in other flows. Load the exact data a use case needs within the transaction, then convert to a DTO/read model before leaving the persistence boundary.

Common approaches:

- JPQL `JOIN FETCH` for a specific query.
- JPA `EntityGraph` to declare a fetch plan per use case.
- Batch fetching or subselect fetching depending on ORM and query pattern.
- Projections selecting only the fields needed for display.
- Having the application service finish reading data inside the transaction and return a DTO rather than returning entities with lazy relationships outside.

### 3.3. Open Session in View does not replace fetch design

Open Session in View (OSIV) keeps the persistence context open throughout web request processing, allowing views/serializers to access lazy associations after the application service has finished. This can mask lazy errors, yet also causes database queries to fire in the presentation layer unpredictably.

A JSON response can inadvertently trigger numerous queries when a serializer traverses relationships. Proactively determine what data must be returned and load it within the query/application boundary. OSIV is an architectural choice requiring evaluation, not a substitute for an explicit fetch plan.

## 4. N+1 Queries and the Effect of Lazy Loading

N+1 occurs when the application loads N entities with one query and then triggers an additional query per entity to load a relationship.

Example:

```java
List<OrderEntity> orders = orderRepository.findRecentOrders();

for (OrderEntity order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

If the first query fetches 50 orders, accessing `customer` can generate up to 50 extra queries. Total queries equal 1 + N.

### 4.1. Approaches to address it

**Fetch join:**

```java
@Query("""
    select o
    from OrderEntity o
    join fetch o.customer
    where o.createdAt >= :from
    """)
List<OrderEntity> findRecentWithCustomer(Instant from);
```

**EntityGraph:**

```java
@EntityGraph(attributePaths = {"customer"})
List<OrderEntity> findByCreatedAtAfter(Instant from);
```

**Projection:**

```java
public record OrderListItem(
    Long id,
    String orderNumber,
    String customerName,
    OrderStatus status
) {}
```

For screens needing only the customer name and order status, a projection is usually more efficient than loading the entire aggregate and its relationships.

### 4.2. Do not fetch-join collections indiscriminately when paginating

Fetch-joining a collection can duplicate result rows by the number of elements in the collection, complicating pagination or preventing the database/provider from executing it as intended. One approach is to paginate IDs first and load required details in a second query, or use projections/batch fetching.

Inspect the actual SQL and query plan. An annotation does not guarantee good performance if it loads too much data or creates massive duplicate row sets.

## 5. `equals()` and `hashCode()` in Java

`equals()` determines whether two objects are considered equal under the class's semantics. `hashCode()` provides the hash value used by structures such as `HashSet` and `HashMap`.

The Java contract requires:

- If `a.equals(b)` is `true`, then `a.hashCode() == b.hashCode()` must hold.
- Within a single execution, the hash code must remain stable while the information used in comparisons does not change.
- `equals()` must be reflexive, symmetric, transitive, consistent, and return `false` for `null`.

With ORM entities, upholding this contract is harder because IDs may be generated after persist, proxies have different runtime classes from the real entity, and lazy relationships can trigger SQL.

## 6. Why Can `getClass()` Break `equals` with Proxies?

A common implementation:

```java
@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (other == null || getClass() != other.getClass()) return false;
    CustomerEntity that = (CustomerEntity) other;
    return Objects.equals(id, that.id);
}
```

When `this` is a loaded `CustomerEntity` and `other` is a proxy subclass, `getClass()` returns two different classes. Two objects representing the same database row return `false` from `equals()`.

This is a specific issue when comparing runtime classes in a proxied environment. It does not mean `getClass()` is always wrong in Java; it means the implementation must account for proxies and the ORM's inheritance strategy.

### 6.1. `instanceof` can help partially, but is not a universal fix

Some implementations use `instanceof`:

```java
if (!(other instanceof CustomerEntity that)) {
    return false;
}
```

A proxy subclass is still a `CustomerEntity`, so the check can work. However, with entity inheritance, `instanceof` may treat two distinct subtypes as the same base type. If the domain requires distinguishing concrete subtypes, a consistent, proxy-aware type comparison strategy is needed.

Do not mechanically replace `getClass()` with `instanceof` without examining entity inheritance, the proxy provider, and domain identity semantics.

### 6.2. Avoid calling methods that initialize proxies inside `equals`

If `equals()` accesses lazy relationships or invokes getters with data-loading side effects, comparison can issue SQL or throw `LazyInitializationException` when the session is closed.

`equals()` and `hashCode()` should avoid:

- Traversing lazy collections.
- Comparing the entire object graph.
- Calling computed methods requiring database access.
- Using bidirectional associations such as `order.getCustomer().getOrders()`.
- Using mutable fields that change over the lifecycle.

Entity equality should rest on a stable identifier or a deliberately chosen business key, not on every field of the object.

## 7. IDs Generated After Persist and Changing `hashCode`

Another major issue is generated IDs. Before persist, an entity may have `id == null`; after insert, the database/ORM assigns an ID.

If `hashCode()` depends directly on the ID, the hash value changes after the entity has already been added to a `HashSet` or used as a key in a `HashMap`.

```java
OrderEntity order = new OrderEntity(); // id = null
Set<OrderEntity> orders = new HashSet<>();
orders.add(order);

entityManager.persist(order); // id is generated

orders.contains(order); // May return false if hashCode changed
```

`HashSet` places an object into a bucket based on its hash code at insertion time. If the hash code changes, the object remains in the old bucket while lookup searches the new bucket.

### 7.1. Do not use mutable fields as hash keys

Beyond late-generated IDs, fields such as `status`, `updatedAt`, `name`, or relationships can change. If they participate in `hashCode()`, updating the entity after inserting it into a `HashSet` can break lookup.

An important principle: attributes used in equality/hash code must remain stable for as long as the object is used as a key in a hash-based collection.

## 8. Choosing Identity or Business Key?

DDD distinguishes entities from value objects. Entities have continuous identity across changes; value objects are defined by value. Thus, entity equality typically relies on identity or a truly stable business key, whereas value object equality relies on all constituent values.

### 8.1. Comparing by generated database ID

Advantages:

- The ID is unique within its defined scope.
- Two instances loaded in separate persistence contexts can be recognized as the same entity.
- No need to compare all mutable state.

Limitations:

- New entities do not yet have an ID.
- The ID may be assigned late depending on generation strategy.
- Proxies and inheritance must be handled.
- Two new entities with `id == null` should not be considered equal.

A common rule is that two entities with different references are equal only when both have non-null IDs and those IDs are equal. Two new entities without IDs are not equal unless they are the same reference.

### 8.2. Comparing by natural/business key

A business key is an attribute or set of attributes with business meaning and stability, such as a national registration number or an immutable contract code within the domain scope.

Advantages:

- Equality can be determined before the database generates an ID.
- Hash code is stable if the key is immutable.
- Reflects the identity recognized by the business.

Risks:

- The key may not truly be unique.
- The key might change due to policy updates or data corrections.
- Key comparison may require normalization and consistent casing/formatting.
- A business key might be unique only per tenant or bounded context, requiring the scope in equality.

Do not use email, display name, or phone number as an immutable business key if the business allows changing them.

### 8.3. Using default object identity

If the application only compares entities within a single persistence context and does not need to recognize two instances representing the same row across separate sessions, the default `Object.equals()` implementation may suffice. Do not override `equals`/`hashCode` solely because an entity has an ID.

When entities cross multiple persistence contexts, get detached/merged, or live in long-lived Sets/Maps, define the required semantics clearly before choosing an implementation.

## 9. Common `equals`/`hashCode` Strategy for Entities with Generated IDs

No single implementation fits every ORM, inheritance mapping, and ID strategy. For a concrete entity without complex entity inheritance, a common approach is:

- `equals()` returns true immediately for the same reference.
- Compare only against the same entity type per chosen semantics; proxy subclasses must be accepted.
- Two objects with different references are equal only when both IDs are assigned and equal.
- `hashCode()` returns a value that stays constant before and after ID assignment.
- Never access lazy associations.

Illustrative example for a concrete entity without domain inheritance:

```java
@Entity
public class CustomerEntity {
    @Id
    @GeneratedValue
    private Long id;

    protected CustomerEntity() {}

    public Long getId() {
        return id;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof CustomerEntity that)) {
            return false;
        }
        Long thisId = getId();
        Long otherId = that.getId();
        return thisId != null && thisId.equals(otherId);
    }

    @Override
    public int hashCode() {
        return CustomerEntity.class.hashCode();
    }
}
```

`hashCode()` is fixed by entity class so it does not change when the ID is generated. Proxy subclasses inherit and return the same hash value from this implementation. This approach can produce collisions because every customer of the same class shares the same hash code; `HashSet` remains contractually correct, though performance can degrade when collections grow very large.

This snippet only illustrates the strategy for a single concrete entity. With inheritance, multiple proxy classes, composite IDs, or providers other than Hibernate, verify equality and hash code against the actual mapping. A carefully designed base class or Hibernate-specific class resolution may be needed, keeping in mind that using ORM APIs inside an entity introduces coupling worth weighing.

### 9.1. Why not use `id.hashCode()` directly?

If ID is null before persist, the implementation may return a different value or throw an error. After persist, the hash code changes. That violates stability when the entity resides in a hash-based collection.

### 9.2. Why not use `Objects.hash(id)`?

`Objects.hash(id)` still depends on the ID. It does not solve the late-generated ID issue; it is merely shorter syntax.

### 9.3. Does a constant hash code make `Set` incorrect?

No. Hash-based collections use hash codes to pick a bucket and `equals()` to distinguish elements. Multiple objects sharing a hash code are still stored accurately; only performance can suffer under high collision rates.

## 10. Natural Key Strategy

If the domain has a genuinely immutable business key, it is often a good choice for equality.

For example, a `CountryCode` value object can compare by normalized ISO code. For a `TaxRegistration` entity, if the registration number is unique and immutable within a country, the pair `(countryCode, registrationNumber)` can serve as the business key.

```java
@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (!(other instanceof TaxRegistration that)) return false;
    return countryCode.equals(that.getCountryCode())
        && registrationNumber.equals(that.getRegistrationNumber());
}

@Override
public int hashCode() {
    return Objects.hash(countryCode, registrationNumber);
}
```

This example is safe only if both attributes are immutable, non-lazy, and initialized before the object is placed into a collection. If they are mutable or might be unpopulated on a proxy, choose a different approach.

Do not call a business key "natural" simply because it looks unique. Confirm with domain experts that it never changes, has clear uniqueness scope, and carries business identity meaning.

## 11. Bidirectional Relationships and `equals`/`hashCode` Cycles

An `Order` entity may reference `Customer`, while `Customer` holds an `orders` collection. If Lombok `@Data` or an auto-generated implementation includes all fields in `equals()`, `hashCode()`, and `toString()`, comparisons can recurse endlessly:

```text
Order.equals()
  -> Customer.equals()
      -> Customer.orders.equals()
          -> Order.equals()
              -> ...
```

This can cause infinite recursion, unintended lazy collection loading, or bursts of queries.

### 11.1. Do not include associations in equality

Entity equality should rely on identity or a business key, not bidirectional relationships. Avoid including `@OneToMany`, `@ManyToMany`, or lazy associations in `equals()`/`hashCode()`.

### 11.2. Be careful with Lombok `@Data`

`@Data` generates getters, setters, `equals()`, `hashCode()`, and `toString()` over fields based on configuration. For JPA entities with lazy relationships and mutable fields, it is usually not a safe choice.

You can use `@Getter`/`@Setter` selectively and define `equals`/`hashCode` manually. If using `@EqualsAndHashCode`, explicitly specify included fields and test with proxies, detached entities, and new entities.

### 11.3. `toString` can also trigger lazy loading

Logging an entity should not accidentally traverse all relationships. `toString()` should avoid associations and sensitive data. Log the necessary ID or business key instead of serializing the object graph.

## 12. Proxies, Inheritance, and Symmetric `equals`

The `equals()` contract requires symmetry: if `a.equals(b)` is true, `b.equals(a)` must also be true. Proxies and entity inheritance can make this tricky to uphold.

For example, a base class `Payment` has subtypes `CardPayment` and `BankTransfer`. If `Payment.equals()` uses `instanceof Payment` and compares only IDs, two different subtypes might be treated as equal. If it uses `getClass()`, a proxy subclass might be treated as a different class.

Approaches:

- Avoid entity inheritance if it does not reflect a necessary domain model.
- Define equality by aggregate/entity type and well-scoped identity.
- If distinguishing subtypes is necessary, use a proxy-aware class resolution strategy and verify symmetry.
- With Hibernate, APIs exist to extract the persistent class from a proxy/lazy initializer; note that some class resolution methods may initialize the proxy and trigger a query.
- Never write a generic `instanceof` across an entire hierarchy without checking domain semantics.

In many systems, separating subtypes into distinct aggregates/entities or using composition simplifies equality and persistence mapping compared to a deep hierarchy.

## 13. Proxies and Field Access Inside Entities

JPA allows field or property access depending on annotation placement and mapping. With property access, the ORM uses getters/setters; with field access, the ORM accesses fields via provider mechanisms. Proxy subclasses typically override methods to intercept calls, while bytecode enhancement can alter how attributes are loaded.

An equality implementation reading fields directly may behave differently when `this` or `other` is a proxy. If using getters, the identifier getter may be handled by the proxy without loading the full entity, though this should not be assumed universally across every field or provider.

Test the following cases:

- Regular entity compared with regular entity.
- Loaded entity compared with uninitialized proxy.
- Uninitialized proxy compared with loaded entity.
- Two proxies representing the same ID.
- Two new entities without IDs.
- Detached entity compared with an entity loaded in another persistence context.
- Subtype and superclass if inheritance is used.

Tests should verify both `a.equals(b)` and `b.equals(a)`, hash codes, and the proxy's initialization state after comparison.

## 14. Lazy Loading in DDD: Domain Model and Persistence Model

In DDD, the aggregate is the consistency boundary and the domain model expresses business behavior. ORM proxies are persistence details. If domain entities depend directly on lazy proxies, invoking a domain method can trigger queries or fail once the session closes.

There are two common organization options:

### 14.1. Using JPA entities directly as domain entities

This reduces mapping and class counts. However, it requires discipline:

- Do not let domain methods access lazy relationships outside the defined fetch plan.
- Do not let `equals`/`hashCode`/`toString` traverse associations.
- Do not return entities to the API or view after the transaction closes.
- Control ORM constructor, setter, and proxy requirements.
- Test behavior with a real persistence context.

### 14.2. Separating the persistence model from the domain model

The persistence adapter loads JPA entities, maps them to pure domain aggregates, application/domain code executes behavior, and the mapper converts changes back to the persistence model.

The benefit is that the domain knows nothing about proxies, lazy collections, or ORM annotations. In exchange, the team maintains mappers, manages change tracking, and weighs graph loading costs.

No single option fits every project. When domains are complex and framework independence is needed, separating models can be worthwhile. For simple CRUD applications, sharing entities can be reasonable if the ORM does not distort the model.

## 15. Safe Practical Strategy

A practical set of principles:

1. **Choose identity deliberately.** Use object identity, generated IDs, or immutable business keys depending on semantics.
2. **Do not compare all fields.** Avoid mutable state and lazy associations in `equals`/`hashCode`.
3. **Do not let hash codes change after persist.** Especially when IDs are late-generated and entities may sit in Sets/Maps.
4. **Handle proxies explicitly.** Avoid mechanical `getClass()`; `instanceof` also requires considering inheritance.
5. **Never access lazy relationships in equality.** Equality should be fast, deterministic, and free of I/O.
6. **Do not use Lombok `@Data` on JPA entities by default.** Control `equals`/`hashCode`/`toString` explicitly.
7. **Load data per use case.** Use fetch joins, EntityGraphs, batch fetching, or projections as appropriate.
8. **Never let lazy entities escape the persistence boundary.** Convert to DTOs/read models inside the transaction.
9. **Test on the real ORM.** Proxies, ID generation, and inheritance can vary across providers and versions.

## 16. Sample Test Suite for `equals`/`hashCode`

With a generated ID strategy, tests must cover both new entities and entities with IDs:

```java
class CustomerEntityEqualityTest {
    @Test
    void sameReferenceIsEqualBeforePersist() {
        CustomerEntity customer = new CustomerEntity();

        assertEquals(customer, customer);
    }

    @Test
    void twoNewEntitiesAreNotEqual() {
        CustomerEntity first = new CustomerEntity();
        CustomerEntity second = new CustomerEntity();

        assertNotEquals(first, second);
    }

    @Test
    void hashCodeDoesNotChangeWhenIdIsAssigned() {
        CustomerEntity customer = new CustomerEntity();
        int beforePersist = customer.hashCode();

        customer.assignIdForTest(10L);

        assertEquals(beforePersist, customer.hashCode());
    }
}
```

The test above is illustrative and must be adapted to how IDs are assigned in your project. For proxies, integration tests are needed:

```java
CustomerEntity loaded = entityManager.find(CustomerEntity.class, id);
entityManager.clear();

CustomerEntity proxy = entityManager.getReference(CustomerEntity.class, id);

assertTrue(loaded.equals(proxy));
assertTrue(proxy.equals(loaded));
assertEquals(loaded.hashCode(), proxy.hashCode());
```

In real tests, verify that `proxy` is not yet initialized before calling `equals` if the goal is to test an uninitialized proxy. Status can be checked via appropriate persistence APIs, such as `PersistenceUnitUtil.isLoaded()` or Hibernate APIs. Then confirm the comparison does not trigger unexpected queries.

### 16.1. Testing hash-based collections

```java
Set<CustomerEntity> customers = new HashSet<>();
CustomerEntity customer = new CustomerEntity();
customers.add(customer);

// After persist and ID assignment:
assertTrue(customers.contains(customer));
```

If an entity's hash code changes after persist, this test can fail. Add tests when entities are detached, merged, or reloaded in a different persistence context if the system compares across contexts.

## 17. Common Mistakes

**Assuming LAZY is always faster than EAGER.** Lazy loading can cause N+1 and extra round trips. Fetch plans must match use cases and be measured via real SQL.

**Turning on EAGER to fix `LazyInitializationException`.** This can load excessive data across all flows. Load required data inside the transaction using fetch joins, EntityGraphs, or projections.

**Comparing `getClass()` without considering proxies.** A proxy's runtime class can differ from the entity class, causing two objects with the same identity to fail equality.

**Using `instanceof` without considering inheritance.** Two subtypes might be treated as the same type if only base class IDs are compared.

**Using a generated ID directly in `hashCode` when ID can be null.** Hash codes change after persist and break `HashSet`/`HashMap` lookups.

**Using all fields in `equals`/`hashCode`.** Mutable fields and lazy associations cause equality to shift or trigger queries.

**Using Lombok `@Data` on entities with relationships.** Generated equality and `toString` can traverse the object graph, causing recursion and N+1.

**Assuming `equals` cannot cause database queries.** If the implementation accesses lazy getters/associations, comparison can initialize proxies.

**Failing to test with real proxies.** Unit tests constructing plain Java objects do not catch runtime class differences or lazy initialization issues.

**Letting ORM entities escape the persistence boundary.** Serializers or UIs can inadvertently load lazy associations after the transaction closes.

## 18. Design Checklist

Before finalizing entity mapping and equality, verify:

- Which relationships need LAZY and which use cases need those relationships loaded?
- Does the fetch plan avoid N+1 and loading unnecessary object graphs?
- Can entities be returned outside after the persistence context closes?
- Is entity equality based on identity or a specific business key?
- Is the business key genuinely unique, immutable, and non-lazy?
- If using generated IDs, are two new entities prevented from being treated as equal?
- Does the hash code remain stable before and after ID assignment?
- Does `equals()` handle proxies and entity inheritance with clear semantics?
- Do `equals()`/`hashCode()` avoid associations and mutable fields?
- Does `toString()` avoid lazy relationships and sensitive data?
- Is Lombok `@Data` or generated equality used and in need of review?
- Do tests cover regular entities, proxies, detached entities, and `HashSet`/`HashMap`?
- Do tests verify comparisons do not trigger unintended queries?

## 19. Self-Check Questions

1. What is lazy loading, and how can Hibernate use proxies to defer loading entities?
2. Why can a proxy's runtime class differ from the declared entity class?
3. Under what conditions does `LazyInitializationException` occur?
4. How do N+1 queries arise when accessing lazy relationships inside a loop?
5. Why can `getClass()` inside `equals` cause a proxy and a real entity to compare unequal?
6. Why does replacing `getClass()` with `instanceof` not solve every inheritance scenario?
7. Why can a `hashCode` based on a generated ID change after persist and affect `HashSet`?
8. When is a business key better suited than a database ID for determining equality?
9. Why should lazy collections or bidirectional associations not be included in `equals`/`hashCode`?
10. What tests are needed to verify equality with an uninitialized proxy?

## Conclusion

Lazy loading and proxies allow an ORM to defer data loading, but they cause entities to vary in runtime class and initialization state. Consequently, `equals()` and `hashCode()` should rest on a stable identity or business key without depending on lazy associations or mutable fields. With generated IDs, avoid hash code changes after persist; with proxies and inheritance, verify symmetry and entity type semantics on the real ORM. Fetch plans should be tailored to use cases, and lazy entities should not escape the persistence boundary. Understanding these interactions lets teams use an ORM while maintaining consistent entity behavior and a controllable domain model.
