# Preventing Persistence Entities from Becoming Contracts Across Multiple Components

A persistence entity describes how an application represents and stores data in a specific storage mechanism. It typically carries column names, relationships, ORM annotations, identity keys, and data-loading rules. If multiple components use this entity directly as an input type, return type, or communication message, storage details become the shared contract of the entire system.

When that happens, a schema change or ORM mapping update can force APIs, UIs, other services, and background jobs to change together. Loose coupling design requires keeping entities within the data-owning boundary, publishing contracts tailored to consumer needs, and transforming data at the boundary. This approach lets each component change its storage model without pulling every collaborating party along.

After this lesson, learners will be able to recognize when persistence entities are used as shared contracts, explain risks from schemas and ORMs, choose appropriate public data types, organize mapping using DTOs/adapters, and test contracts at boundaries.

## 1. What Is the Responsibility of a Persistence Entity?

A persistence entity is a model a component uses to map data into a database or data store. With an ORM, an entity may contain:

- Table names, column names, primary keys, and foreign keys.
- One-to-one, one-to-many, or many-to-many relationships.
- ORM annotations or mapping configurations.
- Cascade rules, fetch strategies, optimistic locking, and lifecycle callbacks.
- Persistence-oriented fields such as `version`, `createdAt`, `deletedAt`, or technical statuses.

This information is useful to the data-owning component because it needs to save, load, and maintain integrity. However, consumers usually need to know business concepts and permitted operations, not how data is stored.

For example, `OrderEntity` might map to the `orders` table, have a relationship with `order_lines`, and use `@Version` to control concurrent updates. `CheckoutService` needs to know the order number, order status, and total amount; it does not necessarily need to know table names, fetch strategies, or how the ORM tracks changes.

## 2. When an Entity Becomes a Shared Contract

Suppose an application uses the same `CustomerEntity` class across repositories, REST APIs, payment services, reporting modules, and message events:

```java
import java.math.BigDecimal;
import java.util.List;
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
class CustomerEntity {
    @Id
    private Long id;

    @Column(name = "customer_number", nullable = false, unique = true)
    private String customerNumber;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @Column(name = "email_address", nullable = false)
    private String email;

    @Column(name = "internal_credit_limit")
    private BigDecimal creditLimit;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<OrderEntity> orders;

    // Getters and other methods.
}
```

A controller might directly return the entity:

```java
@GetMapping("/customers/{id}")
CustomerEntity getCustomer(@PathVariable Long id) {
    return customerRepository.findById(id).orElseThrow();
}
```

This solution looks convenient because it avoids creating another data type. However, it binds multiple boundaries to the same persistence model. If `email_address` is changed to a new contact structure, the `orders` relationship changes, or the customer table is split, the API and consumers may be affected even though the business contract does not need to change.

Furthermore, the entity may contain internal fields like credit limit, moderation status, or operational metadata. Returning the entity directly risks exposing data that does not belong to the API contract. Lazy relationships can cause unexpected queries, errors once the session has closed, or circular references during JSON serialization.

## 3. Types of Dependencies That Arise

### 3.1. Dependency on Schema and Field Names

If a consumer directly reads `customer.email`, it depends on how the entity represents email. When the model changes to `ContactInfo`, every consumer may need to update. If consumers query another component's tables or columns directly, coupling spreads even further into the database schema.

### 3.2. Dependency on ORM and Entity Lifecycle

Entities can carry annotations, proxies, lazy collections, managed/detached states, and cascade rules. Consumers that do not understand the ORM lifecycle may accidentally trigger queries, update data, or encounter unexpected errors.

### 3.3. Dependency on Relationships and Object Graph Structure

A new relationship or cardinality change can alter the object graph structure. If the entity is serialized directly, relationship changes can alter JSON output, create loops, or load far more data than necessary.

### 3.4. Dependency on Technical Fields

Fields such as `version`, `deletedAt`, `tenantId`, `rowStatus`, or internal surrogate keys may be needed for persistence but should not automatically become part of an API or event. Consumers relying on these fields will be affected when the storage mechanism changes.

### 3.5. Dependency on Release Lifecycle

When entities live in a shared library, multiple modules may have to upgrade versions together. A schema migration or mapping change can turn into coordinated release work, even when modules only need a few business values.

## 4. Distinguishing Persistence Models from Contract Models

The two models serve two different purposes:

| Aspect | Persistence Entity | Contract / DTO |
|---|---|---|
| Purpose | Store and load state | Exchange data across a boundary |
| Structure | Reflects schema and mappings | Reflects consumer needs |
| Lifecycle | May be tied to sessions, transactions, and ORMs | Usually independent of sessions and persistence contexts |
| Data fields | May include technical fields or internal relationships | Contains only permitted and required contract data |
| Change drivers | Can change with schemas or storage technology | Changes only when consumer needs or commitments change |
| Ownership | Data-owning component | Contract-publishing component and contract consumers |

There is no need to create DTOs for every class or copy an entire entity into another type. DTOs are valuable when creating real boundaries: public APIs, inter-module communication, integration events, or use cases with data needs differing from the storage model.

## 5. Example: Converting an Entity to a DTO at the API Boundary

Instead of returning `CustomerEntity`, the API can publish a type containing only information permitted for display:

```java
record CustomerSummary(
    String customerNumber,
    String displayName,
    String email
) {}
```

A controller or application service converts the entity to the DTO:

```java
class CustomerQueryService {
    private final CustomerRepository customers;

    CustomerQueryService(CustomerRepository customers) {
        this.customers = customers;
    }

    CustomerSummary getSummary(long id) {
        CustomerEntity customer = customers.findById(id)
            .orElseThrow(CustomerNotFoundException::new);

        return new CustomerSummary(
            customer.getCustomerNumber(),
            customer.getFullName(),
            customer.getEmail()
        );
    }
}
```

The API returns `CustomerSummary`, not the ORM entity. If the schema changes, repositories and mappings can be updated within the data-owning component. Consumers continue receiving the published contract.

DTOs also help control which data is allowed to be public. `creditLimit`, `orders` relationships, or technical fields do not appear if consumers do not need them. For each API, choose the right set of fields for its purpose rather than using one giant DTO for every screen and use case.

## 6. Keeping Repositories and Entities Behind the Ownership Boundary

Repositories normally work with persistence entities and are used internally inside the data-owning component. Other consumers should not be required to import repositories or call the ORM directly.

For example, a business query port can return a DTO:

```java
interface CustomerDirectory {
    CustomerSummary findSummary(String customerNumber);
}
```

The internal implementation can use the repository and entity:

```java
class JpaCustomerDirectory implements CustomerDirectory {
    private final CustomerRepository repository;

    JpaCustomerDirectory(CustomerRepository repository) {
        this.repository = repository;
    }

    @Override
    public CustomerSummary findSummary(String customerNumber) {
        CustomerEntity entity = repository
            .findByCustomerNumber(customerNumber)
            .orElseThrow(CustomerNotFoundException::new);

        return new CustomerSummary(
            entity.getCustomerNumber(),
            entity.getFullName(),
            entity.getEmail()
        );
    }
}
```

The consumer depends on `CustomerDirectory`, not on `CustomerRepository`, `CustomerEntity`, or JPA. This provides a clear boundary to hide storage details.

## 7. Using Dependency Inversion and Dependency Injection

**Dependency Inversion** lets high-level business modules depend on abstractions reflecting their needs. For example, the billing module needs customer information to identify the payer; it can depend on `CustomerDirectory` instead of importing the customer module's entities and repositories.

**Dependency Injection** provides the appropriate implementation, such as `JpaCustomerDirectory` in production or a fake in tests. Constructor injection makes dependencies explicit and allows swapping implementations without changing the consumer.

Abstractions must be designed in the consumer's language and around its needs. If `CustomerDirectory` returns `CustomerEntity` or requires the consumer to pass `EntityManager`, the abstraction still leaks persistence. Simply renaming a class is not enough to create a loosely coupled boundary.

## 8. Entities, DTOs, and Events Should Not Be Shared Just Because They Hold Similar Data

An entity, an API DTO, and an event may share several similar fields, yet have different lifecycles and commitments:

| Data Type | Design Question | Example |
|---|---|---|
| Entity | How is state stored and maintained? | `CustomerEntity` mapped to `customers` table |
| Query DTO | What information does the consumer need to view? | `CustomerSummary` for profile screen |
| Command | What is the consumer asking the system to do? | `UpdateCustomerEmail` |
| Event | What happened and what do consumers need to know? | `CustomerEmailChanged` |

Entities should not be broadcast as events. An event is an integration contract that may be stored or processed later by multiple consumers. If an event directly mirrors column names, ORM relationships, or internal state, the storage schema becomes a long-term commitment to consumers.

For example, the `CustomerEmailChanged` event can contain `customerNumber`, `newEmail`, and `occurredAt`. It does not need the entire `CustomerEntity`, order list, or `@Version` field if consumers do not need them.

## 9. Changing Schemas Without Forcing Simultaneous Consumer Changes

When the storage model needs to change, keep migrations inside the data-owning component and maintain external contracts in phases:

1. **Expand schema:** add new columns or tables while keeping old structures during the transition period.
2. **Switch internals:** update repositories and mappings to read/write the new structure; backfill data as needed.
3. **Preserve contracts:** continue returning the old DTO or event schema while the persistence model changes.
4. **Verify consumers:** confirm APIs, events, and consuming modules still receive the expected data and committed semantics.
5. **Contract old schema:** drop old columns or tables only after the data-owning component verifies no internal paths still use them.

If external contracts also need to change, manage that as a separate API change: add compatible fields, migrate consumers, monitor deprecation, and remove old fields only after a transition period.

## 10. When Can a Data Type Be Shared?

Sharing a data type is not always wrong. An immutable value object with stable business meaning and no ORM annotations or persistence lifecycle can be shared when parties genuinely agree on the same concept.

For example, `Money` or `PostalCode` can be shared types if representation rules and semantics are clearly defined. However, a persistence entity typically carries mapping responsibilities, relationships, and storage lifecycles. It has more reasons to change and should not automatically become a shared contract.

Before sharing a type, ask:

- Does this type represent a stable business concept or a detail of a data store?
- Do consumers need all of its fields and behavior?
- Does the type depend on ORM, schema, sessions, or proxies?
- Do different consumers have the same needs and the same meaning for every field?
- Will a change for one consumer impact the remaining consumers?

If parties only need a subset of data or have different change lifecycles, separate contracts are usually clearer and less restrictive.

## 11. Testing to Protect Data Boundaries

Tests must confirm that consumers depend on contracts and storage implementations satisfy those contracts.

1. **Mapping unit tests:** verify entities convert into DTOs with accurate fields, formats, and rules excluding internal data.
2. **Testing consumers with fakes:** supply a fake `CustomerDirectory` to test billing module logic without needing JPA or a database.
3. **Provider contract tests:** verify `JpaCustomerDirectory` returns accurate data, handles not-found cases, and maps errors per contract.
4. **API serialization tests:** confirm responses contain only public fields and do not accidentally serialize ORM relationships or internal fields.
5. **Migration tests:** confirm the new schema still produces the same contract during transition and data migrates accurately.
6. **Event schema tests:** verify events have structures and semantics compatible with current consumers.

Tests should not depend on table names or ORM annotations when the goal is verifying consumer behavior. Those details belong to persistence adapter and migration tests.

## 12. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Returning ORM entities directly from REST controllers | API becomes tied to schema, risking field leaks and unintended relationship loading | Use response DTOs tailored to the API |
| Placing entities in a shared library for multiple modules | All modules depend on the same mappings and versions | Keep entities in the data-owning module; publish small contracts |
| Using one giant DTO for every consumer | Consumers depend on unrelated fields and each other's changes | Design DTOs per purpose or use case |
| Using entities directly as events | Storage schema becomes a long-term integration contract | Design events around business occurrences and consumer needs |
| Letting other modules query internal tables directly | Schema coupling and fragmented data ownership | Provide owner-managed APIs or query ports |
| Creating abstractions that still return entities | Persistence details still leak across the boundary | Return ORM-independent contract types |

## 13. Process for Reviewing a Boundary

When you discover an entity used across multiple components, follow this sequence:

1. **Find consumers:** identify which modules, APIs, events, and jobs receive or import the entity.
2. **Document usage purpose:** which fields, operations, or relationships do consumers actually need?
3. **Identify data owner:** which module is responsible for the schema, rules, and data integrity?
4. **Design contracts per need:** choose dedicated DTOs, commands, queries, or events with just enough fields and semantics.
5. **Place mapping at boundaries:** convert entities to contracts in application services, adapters, or mappers belonging to the owning component.
6. **Migrate consumers:** update each consumer to the contract and verify no ORM or internal schema dependencies remain.
7. **Test compatibility:** run contract tests and migration tests before removing old access paths.

Do not delete an entity or field just because no references appear in one module. There may be consumers outside the repository or direct queries in a reporting system. Verify usage scope and migration plans before changing published contracts.

## 14. Self-Assessment Checklist

- Are persistence entities being returned directly via APIs or events?
- Do consumers import annotations, repositories, proxies, or ORM types from another component?
- Do consumers depend on internal table names, columns, or relationships?
- Does each consumer receive only the fields needed for its use case?
- Do DTOs, commands, and events have distinct, stable, documented semantics?
- Does mapping sit at the boundary controlled by the data-owning component?
- Can schemas or ORMs change without modifying consumers?
- Do contract tests, serialization tests, and migration tests protect the boundary?

If a persistence change forces multiple consumers to edit code even though business rules haven't changed, check where entities are being used as contracts and move those dependencies to an appropriate contract.

## Conclusion

Persistence entities should serve storing and maintaining data within the boundaries of their owning component. When entities become shared types for APIs, modules, and events, schemas, ORM annotations, and persistence lifecycles constrain multiple consumers. Use DTOs, commands, queries, and events tailored to needs, convert data at adapters or application boundaries, apply Dependency Inversion and Dependency Injection, and test contracts along with migrations. As a result, storage models can evolve while collaborating components continue relying on stable contracts.
