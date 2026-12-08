# Letting JPA, JSON, or Frameworks Dictate the Entire Model

Domain-Driven Design (DDD) places the domain model at the center of software design. The model must express the concepts, rules, and decisions the organization truly cares about. JPA, JSON, ORMs, web frameworks, and message brokers are technologies that help store or exchange information. They can influence implementation, yet should not themselves decide what an Order is, when an Invoice is closed, or which aggregate is responsible for protecting an invariant.

A common design mistake is letting the structure demanded by a framework become the structure of the domain model. Entities are built primarily so an ORM can hydrate them; bidirectional associations are added merely for query convenience; every field is public so a JSON serializer can read it; enums and statuses are named after column names; aggregate boundaries are dictated by table joins. Gradually, the business model turns into a set of objects serving persistence or serialization. Rules are pushed out into services, controllers, and listeners, leaving the same concept handled in multiple ways.

This lesson explains how to recognize that dominance, distinguish the domain model from the persistence model and API/message contracts, organize mappings between models, and use JPA and frameworks pragmatically. The goal is not banning annotations or forcing every project into multiple conversion layers. The goal is keeping authority over business semantics in the right place while controlling technical costs.

After this lesson, learners will be able to:

- distinguish the domain model, persistence model, and transport/API model;
- recognize signs that frameworks are dictating aggregates, identity, lifecycles, or invariants;
- understand why JPA entities and JSON DTOs have different requirements from domain objects;
- choose between an independent domain model, a persistence-aware model, and a hybrid model;
- design mappings without distorting the semantics of Entities, Value Objects, and Aggregates;
- handle lazy loading, bidirectional associations, `equals`/`hashCode`, and serialization;
- protect domain invariants through public behavior rather than setters called by frameworks or clients;
- test mappings and adapters without letting framework tests replace business tests;
- choose a level of layering suited to complexity and maintenance cost.

## 1. Three Models Serving Three Different Purposes

A DDD system usually has at least three perspectives on the same information.

**Domain model** expresses business language, behavior, and rules. It answers: what does the object mean, who is permitted to change it, which conditions must always hold, and which events occur when behavior succeeds?

**Persistence model** expresses how data is stored and retrieved. It answers: which tables store the data, how keys and indexes are structured, how relationships are mapped, and which mechanisms protect transactions and concurrency?

**Transport/API model** expresses exchange contracts over HTTP, JSON, messages, or files. It answers: which fields consumers may send and receive, which schema version applies, which data is exposed, and how compatibility is maintained when contracts change?

~~~mermaid
flowchart LR
    Client[Client / Consumer] --> API[API DTO / Message Contract]
    API --> App[Application Service]
    App --> Domain[Domain Model]
    Domain --> App
    App --> Persistence[Persistence Model / Repository Adapter]
    Persistence --> DB[(Database)]
~~~

The three models may share some simple data types, yet that does not mean they must share the same structure.

Example of an order:

| Perspective | Can Represent |
|---|---|
| Domain model | `Order`, `OrderLine`, `Money`, `OrderStatus`, `place()`, `cancel()`, `changeDeliveryAddress()` |
| Persistence model | `order_row`, `order_line_row`, foreign keys, version, indexes, audit columns |
| API model | `CreateOrderRequest`, `OrderResponse`, `OrderLineResponse`, error responses |
| Integration contract | `OrderPlaced` event with event ID, order ID, snapshot, and schema version |

An API may let clients send `productId` and `quantity`. The domain model may need `ProductReference` and `Quantity`. The persistence model may store `product_id`, `quantity_value`, and `unit_code`. Those differences are normal as long as mapping preserves meaning.

### Diagnostic Questions

When a field appears in all three models, ask:

- Does it have the same semantics?
- Does it have the same lifecycle?
- Who has the right to create or change it?
- Must its name and type stay identical for compatibility?
- Is it merely another representation of the same concept?

If the answers differ, sharing one class can introduce unnecessary coupling.

## 2. Why Do Frameworks Easily Dominate the Model?

Frameworks offer convenient conventions. JPA wants entities to have identifiers, instantiation hooks, and mapping annotations. JSON serializers want to know which fields or accessors go into payloads. Web frameworks often tie request binding to deserializable objects. ORMs may encourage bidirectional associations to navigate object graphs.

These conventions are useful, yet designed to solve general technical problems. They do not know Order Context's policies or the meaning of a captured Payment.

When a team starts by asking "how does JPA need this class to look?" instead of "what does the business need this object to protect?", design easily gets inverted:

~~~text
Framework requirement
        |
        v
Class structure
        |
        v
Business rules scattered around
~~~

An approach aligned with DDD is:

~~~text
Business language and rules
        |
        v
Domain model and boundaries
        |
        v
Ports and adapters
        |
        v
JPA / JSON / framework integration
~~~

This does not mean the domain model must be completely ignorant of every technical detail. In many applications, using JPA annotations directly on domain entities is a reasonable trade-off. What must be preserved is that frameworks never replace decisions about semantics, invariants, and ownership.

## 3. Signs the Model Is Driven by JPA or JSON

Merely having annotations is not wrong. Look at the consequences for the model.

| Sign | Why It Warrants Review | Direction to Check |
|---|---|---|
| Every entity has public setters | Any caller can bypass business rules | Replace with business-named behaviors |
| Public empty constructor and objects stay half-built | Framework convenience can leak into domain API | Restrict constructors meant for persistence |
| Aggregates hold bidirectional associations everywhere | Object graph reflects joins more than consistency boundaries | Identify aggregate roots and ownership |
| Collections are mutated directly from outside | Root invariants are bypassed | Provide checked add/remove operations |
| Domain objects carry JSON annotations and return directly from APIs | Serialization exposes internal structure | Use response DTOs at boundaries |
| Enums are named after legacy columns or JSON fields | Storage/contract naming dictates ubiquitous language | Map external names in adapters |
| Lazy loading happens inside serializers | APIs accidentally trigger queries and N+1 | Build projections/DTOs in proper transactions |
| Entities depend on `HttpServletRequest` or framework contexts | Domain becomes tied to transport | Pass needed data through application layer |
| Rules live in lifecycle callbacks | Behavior is hidden and hard to call explicitly | Move business rules into domain operations |
| Aggregate boundaries match table boundaries | Storage structure dictates consistency | Identify invariants first, then design mappings |

A single annotation is not proof of bad design. Problems arise when technical requirements force the domain to accept invalid states, public mutation, meaningless associations, or external contracts tied to internal structure.

## 4. A JPA Entity Is Not Automatically a Domain Entity

In JPA, an entity is an object with an identity managed by the persistence provider. In DDD, an Entity is a domain concept with business identity and lifecycle. The two concepts often overlap in some systems, yet are not identical by definition.

A JPA entity might merely represent a table row. For instance, a reporting row with a technical ID yet no behavior or separate business lifecycle. Conversely, a domain entity might be stored across multiple tables or built from multiple data sources.

### Comparing Responsibilities

| JPA Entity | Domain Entity |
|---|---|
| Serves persistence context and mapping | Represents business identity and behavior |
| May need constructors/accessors for the provider | Exposes only APIs needed by the model |
| Associations reflect storage or navigation | Associations reflect semantics and ownership |
| Lifecycle relates to persist/merge/remove | Lifecycle relates to create, activate, complete, cancel |
| May hold technical fields like version | May hold business state and invariants |
| Does not necessarily contain rules | Should protect rules belonging to the entity/aggregate |

If one class is both a domain entity and a JPA entity, it carries two roles. This can be reasonable, provided limitations are consciously accepted and the domain API is kept free from framework dominance.

### Do Not Confuse a Table Row with an Aggregate

One table may store multiple aggregates, or one aggregate may be stored across multiple tables. Aggregate boundaries are decided by invariants and consistency requirements, not table counts.

For example, Order may be stored in `orders` and `order_lines`, yet that alone does not prove payment, shipping, and inventory information belong in the same aggregate. Payment and Inventory usually have their own lifecycles and owners.

## 5. Anemic Domain Models Driven by Setters and ORM Convenience

An anemic model typically has objects holding only data, while all behavior lives in external services:

~~~java
public class OrderEntity {
    private OrderStatus status;
    private BigDecimal total;

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }
}
~~~

Then services manipulate fields:

~~~java
public void cancel(OrderEntity order) {
    if (order.getStatus() == OrderStatus.SHIPPED) {
        throw new OrderCannotBeCancelled();
    }
    order.setStatus(OrderStatus.CANCELLED);
}
~~~

One problem is that any caller holding a reference can call `setStatus(CANCELLED)`, even when Order is already shipped. The rule is protected only if every caller remembers to call the right service.

A behavior-rich domain model expresses:

~~~java
public final class Order {
    private OrderStatus status;

    public void cancel(CancellationReason reason) {
        if (status == OrderStatus.SHIPPED) {
            throw new OrderCannotBeCancelled();
        }
        if (status == OrderStatus.CANCELLED) {
            throw new OrderAlreadyCancelled();
        }

        status = OrderStatus.CANCELLED;
        recordEvent(new OrderCancelled(id, reason));
    }
}
~~~

This is an abbreviated example; constructors, event collections, and other states are omitted. The key point is that state transitions pass through semantic operations where invariants are checked.

JPA may need a mechanism to hydrate objects. That does not force the application to open every setter to all callers. You can use field access, appropriate constructors, package visibility, or persistence adapters to constrain mutation within the language and provider's capabilities.

## 6. Setters Are Not Always Wrong, Yet Business Setters Hide Decisions

A setter like `setDescription` may fit metadata lacking complex rules. However, setters like the following are usually signals to review:

- `setStatus(CANCELLED)`
- `setPaid(true)`
- `setAvailableQuantity(...)`
- `setCreditLimit(...)`
- `setApprovedBy(...)`
- `setClosedAt(...)`

Setter names only say a field changed. They do not express conditions, reasons, or business events.

Replace them with operations:

- `cancel(reason)`
- `capture(paymentReference)`
- `reserve(quantity)`
- `approve(by, decision)`
- `close(at, actor)`
- `changeCreditLimit(newLimit, approval)`

Operations can accept validated facts and protect invariants. If changes require external policies or data, the application service fetches them first and then invokes the domain operation.

## 7. JSON DTOs Are Not Domain Models

JSON is an interchange format. API requests/responses have distinct requirements:

- compatibility with older clients;
- stable field names;
- syntactic validation;
- nullable or optional fields;
- versioning;
- hiding internal data;
- date/time and currency formatting;
- error handling per HTTP contract.

The domain model may need different names and structures to reflect business language. Returning domain entities directly as JSON creates coupling: renaming an internal field can accidentally alter the API; serializers can invoke getters triggering lazy loading; clients can send fields they are not allowed to modify.

### Example Request and Domain Object

API request:

~~~java
public record CreateOrderRequest(
        String customerId,
        List<CreateOrderLineRequest> lines,
        String deliveryAddressId
) {
}
~~~

The application service translates the request into domain behavior:

~~~java
public OrderId handle(CreateOrderRequest request) {
    CustomerId customerId = CustomerId.from(request.customerId());

    List<OrderLineRequest> lines = request.lines().stream()
            .map(line -> new OrderLineRequest(
                    ProductId.from(line.productId()),
                    Quantity.of(line.quantity())
            ))
            .toList();

    Order order = orderFactory.create(
            customerId,
            lines,
            AddressId.from(request.deliveryAddressId())
    );

    orderRepository.save(order);
    return order.id();
}
~~~

Here the API accepts strings and numbers because those are convenient JSON types. The domain uses `CustomerId`, `ProductId`, and `Quantity` to express semantics. Requests are not allowed to send `status = PAID` or `total = 0` to force state; the system calculates and controls lifecycles itself.

### Response DTOs Should Also Be Designed Separately

~~~java
public record OrderResponse(
        String orderId,
        String status,
        BigDecimal totalAmount,
        String currency,
        List<OrderLineResponse> lines
) {
}
~~~

Mappers convert domain objects to responses. UI-only labels, links, pagination, or display fields can be added without modifying the domain model.

### Do Not Bind JSON Directly to Aggregates

If a serializer can construct `Order` from JSON by populating fields, clients can submit properties they should not be allowed to change. This weakens aggregate boundaries and creates a design-level mass assignment vulnerability.

Use request DTOs with an explicit set of permitted fields, then have the application service call factories or domain operations. Fields like `status`, `approvedAt`, `capturedAmount`, or `internalVersion` should be server-managed unless a specific use case permits modification.

## 8. Persistence Models and Mapping Boundaries

There are three common options.

### Option A: Independent Domain Model, Separate Persistence Model

The domain model carries no JPA annotations. Repository adapters convert between domain objects and persistence records.

~~~text
Application Service
       |
       v
OrderRepository (port)
       |
       v
JpaOrderRepository (adapter)
       |
       +--> OrderRow / OrderLineRow
       |
       v
Database
~~~

Advantages:

- Domain does not depend on JPA.
- Persistence schema can evolve independently.
- Relationships and fetch strategies do not leak into domain.
- Easy to test domain without an ORM.

Costs:

- Two-way mapping required.
- Identity and version handling needed.
- Complex aggregates may need careful mappers.
- Risk of missing or inconsistent mappings.

### Option B: Domain Model Uses JPA Directly

A class can be both a domain entity and a JPA entity:

~~~java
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
        // For persistence provider.
    }

    public void cancel(CancellationReason reason) {
        if (status == OrderStatus.SHIPPED) {
            throw new OrderCannotBeCancelled();
        }
        status = OrderStatus.CANCELLED;
    }
}
~~~

This reduces mapping and fits applications whose domain model is relatively close to a relational model. Watch out for:

- Annotations must not decide invariants.
- Field access avoids needing public setters for persistence.
- Provider constructors should remain restricted.
- Do not let API serializers return entities directly.
- JPA relationships must align with aggregate ownership.
- Behaviors still need tests independent of the database.

### Option C: Hybrid Model

Some domain types like `Money`, `Quantity`, or `Address` can be mapped via embeddables/converters; aggregate roots use JPA; APIs still keep separate DTOs. This is a pragmatic choice when full separation benefits do not outweigh mapping costs.

No single option fits every system. Evaluate coupling level, model complexity, schema change frequency, portability needs, and testability.

## 9. Example: Separating Domain Aggregate from JPA Row

Suppose Order has placing and cancelling behavior. The domain model knows nothing about storage tables:

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private OrderStatus status;

    private Order(OrderId id, CustomerId customerId,
                  List<OrderLine> lines, OrderStatus status) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.lines = new ArrayList<>(lines);
        this.status = Objects.requireNonNull(status);
        validate();
    }

    public static Order place(
            OrderId id,
            CustomerId customerId,
            List<OrderLine> lines
    ) {
        if (lines == null || lines.isEmpty()) {
            throw new OrderMustContainALine();
        }
        return new Order(id, customerId, lines, OrderStatus.PLACED);
    }

    public void cancel(CancellationReason reason) {
        if (status == OrderStatus.SHIPPED) {
            throw new OrderCannotBeCancelled();
        }
        if (status == OrderStatus.CANCELLED) {
            throw new OrderAlreadyCancelled();
        }
        status = OrderStatus.CANCELLED;
    }

    public OrderId id() {
        return id;
    }

    public CustomerId customerId() {
        return customerId;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    public OrderStatus status() {
        return status;
    }

    private void validate() {
        if (lines.isEmpty()) {
            throw new OrderMustContainALine();
        }
    }
}
~~~

The persistence model can be designed around the schema:

~~~java
@Entity
@Table(name = "orders")
public class OrderRow {
    @Id
    UUID id;

    UUID customerId;

    @Enumerated(EnumType.STRING)
    OrderStatus status;

    @Version
    long version;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL,
               orphanRemoval = true)
    List<OrderLineRow> lines = new ArrayList<>();

    protected OrderRow() {
    }
}
~~~

Mapper:

~~~java
final class OrderMapper {
    Order toDomain(OrderRow row) {
        List<OrderLine> lines = row.lines.stream()
                .map(this::toDomain)
                .toList();

        return Order.reconstitute(
                new OrderId(row.id),
                new CustomerId(row.customerId),
                lines,
                row.status
        );
    }

    OrderRow toRow(Order order) {
        OrderRow row = new OrderRow();
        row.id = order.id().value();
        row.customerId = order.customerId().value();
        row.status = order.status();

        row.lines = order.lines().stream()
                .map(line -> toRow(line, row))
                .collect(Collectors.toCollection(ArrayList::new));

        return row;
    }
}
~~~

The `reconstitute` method and `OrderLine` mapper must be designed in a real implementation; the example focuses only on the boundary. Reconstitution must verify stored data can form a valid aggregate, or provide a mechanism for legacy data that no longer satisfies newer invariants.

### Mapping Is Not Blind Field Copying

Mappers must understand:
- which domain type an ID maps to;
- which columns construct a Value Object;
- what `null` in the database means;
- how legacy statuses map;
- whether collections have business ordering;
- which fields are snapshots;
- how version protects concurrency;
- how invalid data is handled.

If mapping merely uses reflection to copy identically named fields, a schema change can accidentally change domain meaning.

## 10. JPA Value Objects: Embeddables and Converters

Value Objects are often stored across multiple columns of a row. JPA provides `@Embeddable` and `@Embedded` to map a group of attributes.

~~~java
@Embeddable
public class MoneyEmbeddable {
    @Column(name = "amount", precision = 19, scale = 4)
    private BigDecimal amount;

    @Column(name = "currency", length = 3)
    private String currency;

    protected MoneyEmbeddable() {
    }

    public MoneyEmbeddable(BigDecimal amount, String currency) {
        this.amount = Objects.requireNonNull(amount);
        this.currency = Objects.requireNonNull(currency);
    }
}
~~~

A domain `Money` can be mapped via adapters or converters. Distinguish `MoneyEmbeddable` as a persistence representation from `Money` as a domain concept if their lifecycles or invariants differ.

### AttributeConverter

A converter can map a Value Object to a single column:

~~~java
@Converter(autoApply = false)
public class CustomerCodeConverter
        implements AttributeConverter<CustomerCode, String> {

    @Override
    public String convertToDatabaseColumn(CustomerCode value) {
        return value == null ? null : value.value();
    }

    @Override
    public CustomerCode convertToEntityAttribute(String value) {
        return value == null ? null : CustomerCode.of(value);
    }
}
~~~

Converters fit when a type has a simple database representation. For multi-attribute Value Objects, Embeddables or dedicated mappers can be clearer.

### Null Semantics Must Be Defined

A nullable database column may represent "unknown", "not applicable", "not entered", or "absent". Do not let `null` spread automatically throughout the domain if the domain needs to distinguish those states.

You can use `Optional` at boundaries or Value Objects/enums representing specific states. Not every nullable field needs `Optional` in every class; what matters is that semantics are explicit.

## 11. JPA Relationships Do Not Decide Aggregate Boundaries

JPA provides `@OneToOne`, `@OneToMany`, `@ManyToOne`, and `@ManyToMany`. These annotations describe persistence relationships. They do not themselves define aggregates.

For example, Order can reference Customer via `CustomerId` instead of holding the full Customer object. Customer has its own lifecycle and is owned by Customer Context. If Order needs name or address at order placement time, it can store the needed snapshot.

Similarly, Order can hold a `ReservationId` issued by Inventory rather than embedding the `InventoryItem` aggregate inside Order.

### Aggregate Boundaries Come from Invariants

Ask:

- Which changes must be checked atomically?
- Who protects invariants?
- Can eventual consistency be accepted?
- Which objects have independent lifecycles?
- Which objects can be accessed by ID?
- Does aggregate size make transactions too large?

A database relationship can exist without needing an object reference in the domain. Foreign keys are storage constraints; they do not force the domain to expose navigation properties.

### Avoid Oversized Aggregates Caused by Convenient Joins

If Order holds Customer, Inventory, Payment, Shipment, and the whole Product Catalog as an object graph, a tiny operation may hydrate hundreds of objects. More importantly, consistency boundaries blur and contexts start sharing models.

Usually it is better to reference other aggregates by identity and communicate via application services or domain events.

## 12. Lazy Loading and N+1 Should Not Dictate Domain Behavior

Lazy loading is an ORM loading strategy. It can be helpful, yet when domain methods or JSON serializers accidentally touch lazy collections, the system can fire unexpected queries.

For example:

~~~java
Order order = repository.findById(id).orElseThrow();
return order.getLines().stream()
        .map(this::toResponse)
        .toList();
~~~

If `getLines()` triggers lazy loading, each order in a list can issue extra queries. When serializing many orders, N+1 appears.

How to handle:
- choose fetch plans tailored to use cases;
- use projections/read models for screen queries;
- map DTOs inside intentional transactions;
- do not let serializers decide which associations to load;
- avoid switching every relationship to `EAGER` just to patch one endpoint.

`EAGER` loading can also create massive graphs and unnecessary queries. Fetch strategy is an adapter/query decision, not a reason to cram more concepts into an aggregate.

## 13. Bidirectional Associations and Object Graph Cycles

A bidirectional relationship where Order has lines and each OrderLine has an order reference can be convenient for an ORM. Yet it creates several problems:

- both sides must be kept in sync;
- easily causes cycles during JSON serialization;
- `equals`/`hashCode` may traverse an infinite graph;
- a child may mutate a parent unintentionally;
- test fixtures become harder to construct;
- object graphs can load data beyond the use case's scope.

In the domain model, if OrderLine exists only within Order's lifecycle, it usually needs no public reference to mutate the root. OrderRoot provides `addLine`/`removeLine` operations and manages the internal collection.

In the persistence model, bidirectional associations may still be needed to map foreign keys. In that case, helper methods in the persistence adapter or entity can synchronize both sides. Do not let that requirement leak into the domain API.

## 14. equals and hashCode with JPA Entities

JPA entities have key-based identity. Yet keys may remain unassigned until persisted. If `equals`/`hashCode` relies on mutable fields or an unassigned generated ID, objects in a `HashSet` can become unfindable after the ID changes.

Some principles:

- Do not use all mutable fields to identify an entity.
- Do not let `equals`/`hashCode` access lazy associations.
- Define semantics clearly when IDs are not yet assigned.
- Do not use business keys as identity if business keys can change.
- Verify provider proxy behavior.
- Use Value Objects for value-based equality instead of applying entity rules to every class.

In the domain model, Entity equality is typically based on stable identity within the model's scope. Value Objects rely on their constituent values. Persistence adapters must ensure mappings do not break those semantics.

There is no single universal `equals`/`hashCode` implementation for every JPA provider and every ID strategy. Choose based on provider, ID lifecycle, and how collections are used, and write tests covering transient, managed, detached, and proxy cases where applicable.

## 15. JPA Lifecycle Callbacks Are Not the Default Home for Business Rules

Callbacks such as `@PrePersist`, `@PreUpdate`, or `@PostLoad` serve persistence lifecycles. They suit technical metadata like audit timestamps or storage normalization when semantics are clear.

Do not place important business decisions in callbacks invisible to callers:

~~~java
@PreUpdate
void validateOrder() {
    if (status == OrderStatus.CANCELLED && shippedAt != null) {
        throw new IllegalStateException();
    }
}
~~~

If the rule is "a shipped order cannot be cancelled", it should be protected by `Order.cancel()`. Callbacks may serve as an extra persistence defense, yet not the sole place holding invariants.

One reason is that callbacks can be triggered by ORM operations, bulk updates, or lifecycles different from the domain behavior readers expect. Business operations should be invoked explicitly and testable without a persistence context.

## 16. JSON Serialization and Domain Objects

Serialization can inadvertently:
- invoke getters with side effects or lazy loading;
- expose internal fields;
- create cycles via bidirectional associations;
- break contracts when renaming properties;
- serialize enums by class name;
- format money and dates inconsistently;
- let clients send fields not meant to be modified.

Do not use domain entities as responses merely because a serializer can read them. DTOs allow precise contract control.

### Do Not Let Jackson Annotations Define Domain Semantics

Annotations like `@JsonProperty`, `@JsonIgnore`, `@JsonFormat`, or custom serializers can be useful on DTOs. Placing them directly on domain entities ties domain classes to a specific library and contract.

If a domain model is used internally inside a small application, that coupling may be acceptable. Yet when an API has multiple consumers or models need independent evolution, separating DTOs significantly lowers risk.

### Do Not Serialize Persistence Object Graphs

Do not return entities with lazy collections, bidirectional relationships, or proxies directly. Build response DTOs in the application/query layer with an explicit fetch plan.

~~~java
OrderResponse toResponse(OrderView view) {
    return new OrderResponse(
            view.id().value().toString(),
            view.status().name(),
            view.total().amount(),
            view.total().currency().getCurrencyCode(),
            view.lines().stream()
                    .map(this::toLineResponse)
                    .toList()
    );
}
~~~

This example uses `OrderView` to represent data fetched appropriately for the use case. DTOs do not need to carry the full aggregate.

## 17. Enums and Field Names Driven by External Schemas

Legacy databases may store:
- `O`, `P`, `C`;
- `0`, `1`, `2`;
- `CLOSED_BY_USER`;
- `CANCELLED_AFTER_PAYMENT`.

APIs may require status `"cancelled"`. Domain language may use `OrderStatus.CANCELLED` and event `OrderCancelled`.

Do not let storage values or wire formats become domain names solely for mapping convenience.

With JPA, `@Enumerated(EnumType.STRING)` is usually more readable than `ORDINAL`, yet renaming enum constants can affect stored data. If stable storage codes are needed, use a converter or explicit mapping.

~~~java
public enum OrderStatus {
    DRAFT,
    PLACED,
    CANCELLED,
    SHIPPED
}
~~~

Adapters can translate statuses to legacy codes or API values. When contracts change, versioning and migration must be evaluated at boundaries.

## 18. Request Validation Differs from Domain Invariants

Request validation checks input shape:
- required fields;
- lengths;
- email format;
- JSON types;
- element counts;
- ID format.

Domain invariants check validity in business context:
- an Order must have at least one line when placed;
- quantity must fit product rules;
- dispatched orders cannot be cancelled via the normal flow;
- delivery dates must satisfy calendar rules;
- price currency must match the order.

For example, DTOs can use Bean Validation:

~~~java
public record CreateOrderRequest(
        @NotBlank String customerId,
        @NotEmpty List<@Valid CreateOrderLineRequest> lines
) {
}
~~~

Yet domain factories must still protect invariants because objects can be created from messages, batch jobs, or tests without passing through HTTP validation.

Do not treat `@Valid` annotations as the sole fence protecting the domain. Transport validation and domain invariants serve different purposes.

## 19. Event Serialization and Integration Contracts

A Domain Event represents a fact within one bounded context. An Integration Event is a contract published to other contexts or external systems. The two may differ in content.

A Domain Event may carry domain types, strong IDs, and internal data. Before publishing, an adapter can convert it into a stable integration DTO:

~~~java
public record OrderPlacedIntegrationEvent(
        String eventId,
        String orderId,
        String customerReference,
        Instant occurredAt,
        int schemaVersion
) {
}
~~~

Do not serialize aggregates or domain event objects directly if doing so exposes internal structure and couples consumers to producer packages/classes.

Integration contracts need:
- schema version;
- event ID;
- meaningful timestamp;
- correlation/causation IDs when needed;
- clear field semantics;
- compatibility policies;
- duplicate and ordering handling rules.

Message schemas are boundaries. Field or semantic changes must be evaluated from the consumer's perspective, not merely whether producer code compiles.

## 20. Mapping and Testing

When separating models, mapping is a critical part of adapters. Test it like a contract.

### Domain Unit Tests

Verify:
- factories create valid objects;
- operations protect invariants;
- states transition properly;
- events are recorded when behavior succeeds;
- rejected behaviors leave objects unchanged.

No JPA or JSON framework is needed in domain unit tests.

### Mapper Tests

Verify:
- converting domain objects to persistence models preserves all values;
- persistence rows reconstitute accurately into domain objects;
- `Money`, `Quantity`, IDs, and enums do not lose semantics;
- null/legacy values are handled according to rules;
- collection ordering is preserved when meaningful.

~~~java
@Test
void mapsMoneyWithoutLosingCurrency() {
    Money domain = Money.of("125.50", Currency.getInstance("VND"));

    MoneyEmbeddable row = mapper.toRow(domain);
    Money restored = mapper.toDomain(row);

    assertThat(restored).isEqualTo(domain);
}
~~~

### Adapter Integration Tests

Run against an appropriate database to verify:
- actual JPA mapping;
- cascade/orphan removal;
- optimistic locking;
- unique constraints;
- transaction rollback;
- required lazy/eager behavior;
- converters and schemas.

### API Contract Tests

Verify:
- stable JSON fields and formats;
- internal fields are not leaked;
- requests cannot mass-assign status;
- error responses match contracts;
- schema version compatibility.

A fake mapper test does not prove real database mapping works. A controller test does not prove aggregates protect invariants. Each test belongs at its proper layer.

## 21. Evolving Schemas Without Forcing the Domain to Change

Database schemas change for performance, migrations, legacy compatibility, or data normalization. Those changes are not necessarily domain changes.

For example, a `full_name` column is split into `given_name` and `family_name`. If the domain concept remains `CustomerName`, the persistence mapper can build the Value Object from both columns. If the domain adds a preferred name, the schema can add a column used by APIs or the domain only when needed.

Conversely, a business change such as allowing multiple delivery addresses valid over time may require changing the domain model, even though the database might store it in a new table or a JSON column.

Distinguish:
- schema changes;
- API contract changes;
- domain rule changes;
- data migrations;
- mapping changes.

They may happen together yet are not synonymous. Recording impact at each boundary avoids letting schemas dictate models.

## 22. When Can You Share One Class?

You do not always need three distinct classes for one concept. Sharing is viable when:
- semantics are genuinely identical;
- lifecycles are identical;
- APIs do not expose internal data;
- persistence requirements do not force public mutation;
- mapping is uncomplicated;
- changes at one boundary are unlikely to break another;
- the team accepts the coupling and has appropriate tests.

For example, a small Value Object like `CurrencyCode` or `CountryCode` can be shared between domain and persistence if invariants, representation, and dependencies are stable. An immutable configuration class might also be deserialized and used directly in the application when the contract is clear.

Separate when:
- APIs need different fields or independent versioning;
- persistence requires technical fields;
- the domain has different invariants/lifecycles;
- multiple consumers depend on contracts;
- ORMs force public setters or unsuitable object graphs;
- data must be hidden or transformed;
- a storage change could unintentionally alter domain semantics.

Decisions should rely on actual coupling and cost, not rigid "always separate" or "always share" rules.

## 23. Choosing a Strategy by Complexity

| Scenario | Potentially Suitable Approach |
|---|---|
| Simple CRUD, few rules, one small app | One persistence-aware model may suffice |
| Domain with significant invariants and lifecycle | Behavior-rich domain model; separate persistence adapter or controlled mapping |
| Multiple API consumers and schema versions | Separate DTOs/contracts |
| Multiple bounded contexts | Separate models per context, explicit integration contracts |
| Complex legacy database | Separate persistence model and Anti-Corruption Layer |
| Complex read performance needs | Dedicated read models/projections without bloating aggregates |
| Event-driven systems | Domain events and integration events separated by semantics |
| Simple ORM mapping, near-relational model | Can use JPA directly while preserving behavior and boundaries |

One system can choose different approaches per module. Avoid forcing a uniform architecture when complexity differs.

## 24. Design Process Keeping Frameworks in Service of the Model

When starting a new capability or refactoring part of a system, follow this sequence:

1. **Clarify business language:** terms, actors, decisions, and lifecycles.
2. **Identify invariants:** what must always hold and who enforces it?
3. **Define aggregate boundaries:** which operations require mutual consistency?
4. **Design domain API:** factories, operations, and events in domain language.
5. **Define use cases:** which ports do application services need?
6. **Design persistence mappings:** tables, keys, versions, fetch plans, and transactions.
7. **Design transport contracts:** requests, responses, and integration events.
8. **Write boundary tests:** domain, use case, mapper, adapter, and API.
9. **Evaluate coupling:** do schema or serializer changes force domain edits?
10. **Measure performance and tune adapters:** fetch strategies, projections, and indexes.
11. **Record trade-offs:** why shared or separate models were chosen.
12. **Review on contract changes:** identify affected consumers and historical data.

This sequence does not force teams to finish domain design completely before looking at the database. Discovery can be iterative. Yet technical decisions should be evaluated against models and use cases instead of accidentally becoming the source of business definitions.

## 25. Common Mistakes

| Mistake | Consequence | Adjustment |
|---|---|---|
| Treating JPA entities as the domain model uncritically | Persistence lifecycles and public APIs can weaken invariants | Evaluate coupling, limit mutation, and separate adapters when needed |
| Returning domain entities directly as JSON | APIs tie to internal structure, lazy loading, and cycles | Use request/response DTOs |
| Binding requests directly to aggregates | Clients can mutate disallowed fields | Map commands/requests to domain operations |
| Aggregate boundaries following tables | Consistency boundaries fail to reflect business rules | Start from invariants and ownership |
| Using bidirectional associations everywhere | Large object graphs, complex cascades, and serialization issues | Keep only associations needed for semantics |
| Placing business rules in JPA callbacks | Hidden behavior tied to persistence lifecycles | Place rules in entity/aggregate operations |
| Exposing public setters for ORM convenience | Callers bypass business transitions | Use field access or controlled adapters/reconstitution |
| Using `EAGER` to avoid lazy errors | Excessive queries and huge graphs | Tailor fetch plans per use case |
| Using `ORDINAL` for enums | Changing enum order corrupts data | Use `STRING` or stable code converters |
| `equals`/`hashCode` based on mutable fields | Collections break when state changes | Use stable identity and test lifecycles |
| Blindly field-copying mappers | Lost semantics, null bugs, and legacy rule issues | Purposeful mappers with round-trip tests |
| Using domain events directly as integration schemas | Consumers couple to internal classes | Convert to versioned integration DTOs |
| Relying on Bean Validation for all invariants | Messages/batch jobs can bypass HTTP validation | Protect invariants in the domain |
| Over-splitting layers without benefit | Mapping boilerplate and maintenance overhead | Choose separation level by coupling and complexity |

## 26. Review Checklist

- [ ] The domain model has clear language, behavior, and invariants.
- [ ] The persistence model is treated as a storage representation, not the domain definition.
- [ ] API/message DTOs have proper contracts and versioning.
- [ ] JPA annotations do not dictate aggregate boundaries or business lifecycles.
- [ ] Public APIs do not open setters for critical state bypassing rules.
- [ ] Persistence constructors/reconstitution are appropriately restricted.
- [ ] Aggregate roots control changes to collections and child entities.
- [ ] JPA relationships reflect mapping needs, not automatic domain associations.
- [ ] Lazy loading and N+1 are controlled in the query/adapter layer.
- [ ] JSON serializers do not directly traverse persistence object graphs.
- [ ] Request DTOs accept only fields permitted by the use case.
- [ ] Domain invariants remain protected when inputs arrive from messages, batch jobs, or tests.
- [ ] `Money`, `Quantity`, IDs, and enums map without losing semantics.
- [ ] `equals`/`hashCode` account for generated IDs and ORM proxies.
- [ ] JPA lifecycle callbacks are not the sole home of business rules.
- [ ] Domain Events and Integration Events are distinguished.
- [ ] Mappers, JPA adapters, and API contracts have appropriate tests.
- [ ] Decisions to share or separate models have clear rationale.
- [ ] Schema changes are not automatically treated as domain changes.
- [ ] Trade-offs and coupling are reviewed when frameworks or contracts change.

## Conclusion

JPA, JSON, and frameworks are implementation tools, each with its own model and constraints. The domain model should reflect business language, behavior, and invariants; the persistence model should serve storage; the transport model should protect consumer contracts. They may share certain types when semantics truly coincide, yet should not be forced into the same shape merely to reduce mapping. When aggregate boundaries come from invariants, domain operations guard lifecycles, adapters control mappings, and DTOs protect contracts, frameworks can change without forcing the business model to change with them.
