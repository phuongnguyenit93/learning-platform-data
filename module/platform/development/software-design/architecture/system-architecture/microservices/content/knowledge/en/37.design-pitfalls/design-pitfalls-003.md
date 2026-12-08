# Overly Broad Shared Domain Models and Business Libraries

> **Context:** Software Design Architecture → System Architecture → Microservices → Design Pitfalls. This README analyzes the anti-pattern of sharing a single domain model or business library across too many bounded contexts. It explains why reusing classes, enums, value objects, and business rules across services can create implicit coupling, force teams into synchronized releases, distort domain semantics, and cause small changes to ripple widely. The document presents how to spot it, sensible sharing boundaries, Java/Spring examples, contracts/APIs/events, anti-corruption layers, and a safe dependency extraction roadmap.

## 1. The Problem Starts with Good Reuse Intentions

When a system is split into microservices, teams often notice concepts appearing in multiple places: `Customer`, `Address`, `Money`, `OrderStatus`, `Product`, `Discount`, `Payment`, `Tax`, `ShippingAddress`. To avoid duplication, the team creates a library such as `common-domain`, `shared-model`, or `business-core`, and pulls those classes into many services.

Initially, this approach seems effective:

- No need to redefine classes in every repository.
- Teams use the same enums and validation set.
- A bug in a business rule can be fixed in one place.
- APIs and database mappings look uniform.
- IDEs and compilers help catch incompatible changes.

Yet as domains evolve independently, the shared model often becomes a bottleneck:

- Order wants to add `PARTIALLY_FULFILLED`, but Payment does not understand that status.
- Pricing needs to represent list price, discounted price, and converted price; Payment needs captured, refunded, and settled amounts.
- Customer Profile allows unverified contact addresses; Shipping accepts only verified delivery addresses.
- Inventory needs quantities by SKU, warehouse, and reservation; Catalog needs product information for display.
- A tiny change in the library forces multiple services to bump versions and redeploy.
- Teams must request reviews from the library-owning team even when a change serves only one domain.

This is an **overly broad shared domain model / shared business library**: multiple bounded contexts depend directly on the same model or business rules despite having different goals, languages, and rates of change.

Crucially, the problem is not having a shared library. The problem appears when the shared library becomes **the source of truth for the business semantics of multiple independent domains**.

## 2. Distinguishing Technical Reuse from Domain Model Reuse

Not all duplicated code should be consolidated. Two categories behave very differently:

| Sharing category | Examples | Risk when shared |
| --- | --- | --- |
| Technical primitives | Logging wrapper, tracing setup, retry helper, HTTP client configuration | Can create version/tooling coupling, but typically does not impose business semantics |
| Business models | `Order`, `Payment`, `Customer`, `DiscountPolicy`, `InventoryStatus` | Can force multiple domains to share a single semantic meaning |
| Transport contracts | OpenAPI schemas, event schemas, generated API clients | Creates contract coupling; requires versioning and compatibility policies |
| Persistence models | JPA entities, database row models, ORM mappings | Can couple services to each other's schemas and data lifecycles |
| Domain rules | Tax calculation, payment eligibility, order transitions | A change in one domain can force changes in others |
| Cross-cutting policies | Authorization primitives, audit metadata, tenant context | Needs a clear owner and contract; must not carry arbitrary business state |

A technical library helps services configure Micrometer, HTTP timeouts, or JSON serialization consistently. A domain library defines what counts as an Order, Payment, Customer, or Refund. Those definitions rarely stay identical just because they share a name.

**Principle:** Share technical mechanisms when semantics are genuinely identical; keep business models inside the bounded context that owns them, and communicate through deliberate contracts.

## 3. Bounded Context: The Same Word Does Not Mean the Same Model

In Domain-Driven Design, a bounded context is the boundary within which a domain model and ubiquitous language have consistent meaning. One term can appear in multiple contexts while carrying different rules.

E-commerce example:

| Term | Catalog Context | Order Context | Payment Context | Shipping Context |
| --- | --- | --- | --- | --- |
| Customer | Profile for display personalization | Buyer tied to an order at placement time | Payer identity and permitted payment methods | Consignee and delivery contact details |
| Address | Reference or store address | Address snapshot chosen at checkout | Billing address required by provider | Standardized and verified delivery address |
| Money | List price and display currency | Total amount due when order is finalized | Authorized/captured/refunded amount | COD amount or shipping fee |
| Status | Product publication status | Order lifecycle | Authorization/capture status | Fulfillment/delivery status |
| Product | Searchable content and attributes | Line item with locked SKU, price, quantity | Reference description during charge processing | Physical goods to pack and ship |

Contexts may share the word `Customer`, yet Order needs an immutable snapshot to preserve transaction history, while Customer Profile reflects current information. If Order holds a reference to a mutable `Customer` object in a shared library, updating a profile address can alter how historical orders are interpreted.

Similarly, `Money` across domains contains an amount and currency, yet rounding rules, precision, FX rules, tax inclusion, and price-lock timing can differ. A small value object can be shared if its mathematical contract is truly identical; the surrounding business policies still belong to each context.

## 4. Types of Coupling Caused by Shared Models

### 4.1. Compile-time coupling

Service A imports classes from a shared library. When the library changes a method, constructor, or enum, A's compilation can fail even when A needs no behavioral change.

### 4.2. Semantic coupling

A class keeps the same name while different domains interpret it differently. For instance, `OrderStatus.CANCELLED` in Order means the order was cancelled; Payment `CANCELLED` may mean only that an authorization was voided; Shipping `CANCELLED` may mean a shipment was never dispatched. Sharing an enum creates an illusion of consistency while eroding distinct semantics.

### 4.3. Release coupling

A change in the shared library forces multiple services to upgrade versions. Teams lose the ability to release independently or must maintain multiple version branches for long periods.

### 4.4. Data coupling

Shared entities or ORM mappings encourage multiple services to read/write the same tables, relationships, or transaction boundaries. One team changing a schema can break another service.

### 4.5. Governance coupling

The team maintaining the shared library becomes a gatekeeper for multiple domains. Other teams' roadmaps get blocked by that team's review queue, release cadence, and priorities.

### 4.6. Runtime coupling

A shared library might call a service, cache, or remote configuration during execution. A seemingly local dependency then pulls multiple services into the same failure mode.

### 4.7. Security coupling

Shared models can carry sensitive fields such as email, phone, payment metadata, or tenant context into services that do not need them. An overly broad class expands access beyond intended purpose.

These forms of coupling often appear together. Splitting repositories or renaming packages will not solve them if semantics, data, and release processes remain shared.

## 5. Signs a Business Library Has Grown Too Broad

Common symptoms:

- A `common-domain` package contains classes from Order, Payment, Inventory, Customer, and Shipping.
- Changing an enum in one domain causes compile errors across unrelated services.
- A class has many nullable fields because each service uses a different subset.
- Methods in the library contain numerous `if (context == ...)` branches.
- The library depends on Spring, JPA, Kafka, or specific vendors just to share value objects.
- Teams must cut a shared library release for a minor change.
- Services must deploy in a fixed order even without cross-service transactions.
- A team cannot update a business rule because the library owner lacks review capacity.
- API DTOs are used directly as domain entities.
- Consumers directly access internal fields or tables of the producer.
- The shared library contains `OrderService`, `PaymentPolicy`, `CustomerRepository`, and business interfaces across domains.
- Adding a field to `Customer` triggers rebuilds of every service even though only one service needs it.
- Many adapters exist to convert from the shared model to local models, yet nobody dares remove the shared model.
- Dependency versions climb constantly while services cannot upgrade in lockstep.
- Library tests must boot large databases, brokers, or application contexts just to change a value object.

A telltale sign is **increasingly generic naming**: `BaseEntity`, `BaseStatus`, `UniversalCustomer`, `GenericTransaction`, `CommonAddress`. These abstractions usually mask real differences between domains.

## 6. Why Does a Shared Model Initially Seem Reasonable?

Several organizational and technical causes contribute:

1. **Over-applied DRY:** teams treat every similar-looking snippet as duplication to eliminate.
2. **Schema-driven design:** an initial database or class diagram is treated as the universal model for the whole system.
3. **Legacy monolith:** modules used the same entities because they lived inside one process and one transaction.
4. **Build convenience:** a shared Maven/Gradle module is faster to create than designing explicit contracts.
5. **Missing ownership:** it is unclear which team owns semantics for each domain.
6. **Local optimization:** teams save a few repeated classes while raising system-wide release and coordination costs.
7. **Standardization pressure:** wanting every service to share one `Status`, `Money`, or `Customer`.
8. **Lack of consumer contracts:** teams lack API/event schema governance and use shared Java classes as a protocol.
9. **Fear of inconsistent data:** confusing single-domain consistency with forcing every context to use the same object.
10. **Missing contract tooling:** lacking a schema registry, code generation, or compatibility tests.

DRY should eliminate duplication of **rules that share the same reason to change**. Two identical pieces of code today may serve two distinct policies tomorrow. If two teams routinely evolve independently, copying a small value object can be cheaper than maintaining a shared abstraction.

## 7. Anti-Pattern Example: One `shared-domain` JAR for All Services

Poor structure:

~~~text
shared-domain/
  model/
    Customer.java
    Address.java
    Order.java
    Payment.java
    Product.java
    Inventory.java
    Transaction.java
  enums/
    Status.java
    Type.java
    State.java
  services/
    DiscountCalculator.java
    TaxCalculator.java
    PaymentPolicy.java
    ShippingPolicy.java
  repository/
    CustomerRepository.java
    OrderRepository.java
    PaymentRepository.java
~~~

All services depend on it:

~~~text
order-service ---------+
payment-service -------+
inventory-service -----+----> shared-domain.jar
shipping-service ------+
catalog-service -------+
customer-service ------+
~~~

A change to `Customer.java` can impact every consumer. `shared-domain.jar` becomes a compile-time mini-monolith: domains do not share a deployment process yet are bound by the same model and release cycle.

Code symptoms:

~~~java
public class Customer {
    private String id;
    private String email;
    private String phone;
    private Address billingAddress;
    private Address shippingAddress;
    private String loyaltyTier;
    private String paymentCustomerToken;
    private boolean verified;
    private boolean blocked;
    private Instant createdAt;
    private Instant lastOrderAt;
}
~~~

Not every service needs every field. Payment needs reference tokens; Shipping needs recipient/address; Marketing needs consent and preferences; Order needs a snapshot. An overly broad object leaks data and rules outside their context.

Generic method example:

~~~java
public boolean isAllowed(Customer customer, String operation) {
    if ("PAYMENT".equals(operation)) {
        return customer.isVerified() && !customer.isBlocked();
    }
    if ("SHIPPING".equals(operation)) {
        return customer.getShippingAddress() != null;
    }
    if ("MARKETING".equals(operation)) {
        return customer.isMarketingConsent();
    }
    return true;
}
~~~

This method packs unrelated policies into one place. As Payment changes KYC, Shipping changes address validity, and Marketing changes consent, the shared library becomes a release bottleneck across three domains.

## 8. Better Design: Each Bounded Context Owns Its Domain Model

Suggested structure:

~~~text
order-service/
  order-domain/
    Order.java
    OrderLine.java
    OrderMoney.java
    OrderStatus.java
    OrderPolicy.java
  order-application/
  order-adapters/
  order-api/

payment-service/
  payment-domain/
    Payment.java
    Authorization.java
    Capture.java
    Refund.java
    PaymentStatus.java
  payment-application/
  payment-adapters/
  payment-api/

inventory-service/
  inventory-domain/
    StockItem.java
    Reservation.java
    InventoryQuantity.java
    ReservationStatus.java
  inventory-application/
  inventory-adapters/
~~~

Each context represents the same concept according to its needs. `OrderMoney` and `PaymentAmount` may both hold a `BigDecimal` and currency, yet have different constructors, precision, invariants, and lifecycles.

This creates **local autonomy**: Order evolves its order lifecycle without forcing Payment to understand new enums. Payment evolves its refund model without touching Order entities. Communication between them happens over versioned API/event contracts with clear semantics.

You do not need to duplicate all logic. Identify what is genuinely a stable primitive, what is a business rule, and what is exchanged data.

## 9. When Is Sharing a Value Object Appropriate?

A value object can be shared if all consumers genuinely agree on:

- Meaning and invariants.
- Valid value ranges.
- Equality/hash code rules.
- Precision, scale, and rounding.
- Serialization format.
- Validation and normalization.
- Backward compatibility.
- Ownership and lifecycle.

For instance, an ISO 4217 `CurrencyCode` can be a relatively stable primitive if domains share its semantics. However, `Money` is not just `amount + currency`: one domain may require rounding to currency minor units, another keeps high precision during tax calculation, and another applies FX rates at settlement time.

A sharing decision should answer:
1. If consumer A wants to change a rule, must consumer B also change?
2. Is there an independent, stable standard with a clear owner?
3. Does the class contain business policies or only represent a primitive?
4. Does small duplication actually pose a greater risk than coupling?
5. Can a schema/contract be shared instead of a Java class?

If these cannot be answered clearly, keep the type inside the context first. You can extract it later once semantics stabilize and evidence shows multiple consumers genuinely need the same contract.

## 10. Types of Libraries Worth Sharing and Their Limits

| Library type | Usually safe to share | Avoid |
| --- | --- | --- |
| Platform/runtime | Logging, tracing, metrics setup, health conventions | Business-specific metrics and state machines |
| Resilience | Timeouts, retry budgets, circuit breaker integration | Non-idempotent business retry decisions |
| Serialization | JSON/Avro/Protobuf support, date/time formats | Using transport objects as domain models |
| Security integration | Token verification adapters, authorization clients | Sharing full user/customer profiles |
| API client | Generated transport models and client methods | Exposing JPA entities or internal domain classes |
| Event contract | Schemas, event envelopes, compatibility metadata | A single `UniversalEvent` lacking semantics |
| Test utilities | Test clocks, fixture infrastructure, container setup | Business fixtures baking in all domain assumptions |
| Domain primitives | Small types with truly uniform semantics | Packing distinct policies into a `common-domain` |

Technical libraries also require versioning, support policies, and ownership. However, they typically evolve with runtime mechanics; shared business libraries evolve with rules across multiple domains, creating much higher coupling.

## 11. Separating Domain Models, API DTOs, and Persistence Entities

A common source of coupling is using a single Java class for all three purposes:

- Domain model to enforce invariants and execute business behavior.
- API DTO for HTTP exchange.
- Persistence entity for mapping the database schema.

These three models have distinct lifecycles:

| Model | Priority | Changes when |
| --- | --- | --- |
| Domain | Business semantics, invariants, behavior | Business rules change |
| API DTO | Contract with callers | API version/compatibility changes |
| Persistence entity | Storage mapping and queries | Schema/index/ORM changes |

Design to avoid:

~~~java
@Entity
public class Order {
    @Id
    private UUID id;
    private String customerEmail;
    private BigDecimal total;
    @Enumerated(EnumType.STRING)
    private OrderStatus status;
}
~~~

This class is both an entity and prone to being serialized directly as a response. Adding a lazy relationship or altering a database column can unintentionally break the API response.

Separate them:

~~~java
// Domain model owned by Order context
public record OrderId(UUID value) {}

public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public void confirm() {
        if (lines.isEmpty()) {
            throw new IllegalStateException("Order has no lines");
        }
        if (status != OrderStatus.PENDING) {
            throw new IllegalStateException("Order cannot be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }
}
~~~

~~~java
// API response contract
public record OrderResponse(
    String orderId,
    String status,
    BigDecimal total,
    String currency
) {}
~~~

~~~java
// Persistence adapter maps database rows to domain
@Entity
@Table(name = "orders")
class OrderJpaEntity {
    @Id
    UUID id;
    String status;
}
~~~

This example is condensed; real code needs constructors/factories, immutable collections, mapping, and proper transaction boundaries. The goal is ensuring persistence or transport changes do not force the domain and consumers to change simultaneously.

## 12. Do Not Share JPA Entities Across Microservices

JPA entities reflect database relationships and storage layout. If multiple services import entities from a shared JAR, they can inadvertently depend on:
- Table and column names.
- Lazy/eager relationships.
- Cascade rules.
- Enum persistence representations.
- ORM lifecycle callbacks.
- Versioning/optimistic locking.
- Schema migration ordering.
- Transaction boundaries.

One service can end up reading another service's database through shared entities without calling its API. When the owner changes its schema, consumers can break even if the public endpoint has not changed.

**Database ownership must follow bounded contexts.** The service owning the data controls the schema; other services use APIs/events or published read models. If a shared database is necessary for operational reasons, enforce schema/table ownership and access policies rather than sharing entities that create hidden coupling.

## 13. Using API Contracts Instead of Shared Java Domain Classes

Suppose Order needs to notify Shipping of an order state. Rather than having Shipping import `Order` from `shared-domain`, publish a contract:

~~~json
{
  "orderId": "ord-123",
  "fulfillmentReference": "ful-456",
  "deliveryAddress": {
    "recipient": "Example",
    "postalCode": "700000",
    "country": "VN"
  },
  "lines": [
    {
      "sku": "SKU-001",
      "quantity": 2
    }
  ]
}
~~~

This is an illustrative DTO. Shipping receives exactly the fields required for fulfillment. It does not need Order's loyalty tier, payment token, customer preferences, or internal status transitions.

Benefits:
- The producer controls the published contract.
- Consumers receive only needed information.
- Transport models do not leak domain internals.
- Contracts can be versioned independently of implementations.
- Consumers can write adapters translating the contract to internal models.
- API schema compatibility can be checked in CI.

Do not turn an API contract into a new shared domain model. A contract should express only what the producer commits to exchange, not dump every internal class.

## 14. Using Event Contracts for Asynchronous Communication

An event like `OrderPlaced` should express a fact that occurred inside the Order context:

~~~json
{
  "eventId": "evt-123",
  "eventType": "com.example.order.OrderPlaced",
  "eventVersion": 1,
  "occurredAt": "2026-11-12T03:15:00Z",
  "orderId": "ord-123",
  "currency": "VND",
  "totalAmount": "250000.00",
  "lines": [
    {
      "sku": "SKU-001",
      "quantity": 2,
      "unitPrice": "125000.00"
    }
  ]
}
~~~

Shipping can translate it into a `ShipmentRequest`; Analytics into an `OrderFact`; Payment into a `PaymentIntent`. Each consumer owns its own model and depends solely on the event contract.

An event needs:
- Clear name and semantics: what happened, not just an object dump.
- Event ID and occurred timestamp.
- Appropriate aggregate/business reference.
- Schema version or compatibility policy.
- Producer owner.
- Consumer expectations.
- PII/data classification.
- Idempotency/replay semantics.
- Retention and deprecation policies.

Do not emit events containing the entire `Order` object "in case consumers need it later." Publish the minimum required data or design controlled event enrichment.

## 15. Anti-Corruption Layer: Protecting the Consumer's Domain

A consumer receives an upstream API/event contract, yet should not let upstream models leak into its internal domain.

For example, Shipping receives `OrderPlacedEvent`:

~~~java
public record OrderPlacedEvent(
    String orderId,
    String currency,
    BigDecimal totalAmount,
    List<OrderLineEvent> lines
) {}

public record OrderLineEvent(
    String sku,
    int quantity
) {}
~~~

Shipping translates it into its own model:

~~~java
public record ShipmentId(UUID value) {}

public record ShipmentItem(
    Sku sku,
    Quantity quantity
) {}

public record DeliveryOrder(
    ExternalOrderReference orderReference,
    List<ShipmentItem> items,
    DeliveryAddress destination
) {}
~~~

Adapter:

~~~java
@Component
class OrderEventTranslator {
    DeliveryOrder toDeliveryOrder(
        OrderPlacedEvent event,
        DeliveryAddress destination
    ) {
        List<ShipmentItem> items = event.lines().stream()
            .map(line -> new ShipmentItem(
                new Sku(line.sku()),
                new Quantity(line.quantity())
            ))
            .toList();

        return new DeliveryOrder(
            new ExternalOrderReference(event.orderId()),
            items,
            destination
        );
    }
}
~~~

This is illustrative. `OrderEventTranslator` acts as an anti-corruption layer: it translates an external contract into Shipping's language. If Order alters a field unrelated to Shipping semantics, the translator absorbs the change without touching Shipping's domain.

An ACL is valuable when upstream has a legacy model or differing semantics. You do not need elaborate adapter layers for every field when contracts and domains already align cleanly; apply just as much as needed.

## 16. Shared Kernel: Intentional Domain Sharing

DDD includes the **Shared Kernel**: a small subset of a model jointly owned by two contexts and evolved through explicit coordination. It is not a license to create a `common-domain` holding everything.

A Shared Kernel should be chosen only when:
- Semantics are genuinely shared and relatively stable.
- Teams agree on change and review mechanics.
- Scope is small, clear, and backed by contract tests.
- Rate of change is lower than the benefit of sharing.
- Clear ownership and release policies exist.
- Both contexts accept coordinating whenever the kernel changes.

For instance, a standardized set of measurement units can be a Shared Kernel. Yet `OrderStatus`, `PaymentStatus`, and `ShipmentStatus` should not be merged just because all three represent states.

**The cost of a Shared Kernel is the cost of consensus.** If every change requires multi-team meetings and release coordination, sharing has exceeded its benefit.

## 17. Context Maps and Relationships Between Teams

A context map describes relationships between bounded contexts:

- **Customer/Supplier:** the downstream consumer can make requests, while the upstream still owns the model and contract.
- **Conformist:** downstream adopts the upstream model; dependency risks must be acknowledged.
- **Anti-corruption layer:** downstream translates external models into its own domain.
- **Open Host Service:** upstream exposes a clear interface for multiple consumers.
- **Published Language:** a shared exchange schema/contract.
- **Separate Ways:** two contexts do not integrate if integration cost exceeds value.
- **Shared Kernel:** a small subset is jointly owned.

Example:

~~~text
Order Context (upstream)
    |
    | OrderPlaced v1 event
    v
Published event contract
    |
    +------> Shipping Context
    |            |
    |            +--> ACL --> DeliveryOrder
    |
    +------> Analytics Context
    |            |
    |            +--> Translator --> OrderFact
    |
    +------> Payment Context
                 |
                 +--> Adapter --> PaymentIntent
~~~

Each consumer chooses its own semantics. The event schema is an exchange language, not a mandatory domain model across the entire system.

## 18. Organizing Shared Libraries by Layer

A suggested package categorization:

~~~text
platform-libraries/
  observability-spring/
  security-spring/
  resilience-http/
  testcontainers-support/
  json-support/

contracts/
  order-events/
  payment-api/
  inventory-api/

order-service/
  order-domain/
  order-application/
  order-adapters/
  order-api/

payment-service/
  payment-domain/
  payment-application/
  payment-adapters/
  payment-api/
~~~

**Platform libraries** hold technical integrations, configurations, and helpers with stable semantics. **Contracts** hold published exchange schemas/DTOs. **Domain modules** belong to the service owning the business behavior.

Do not create a single `common` layer where everything lands. Split by reason to change and owner:
- `observability-spring` changes when platform telemetry changes.
- `order-events` changes when Order's public event contract changes.
- `order-domain` changes when Order's business rules change.
- `payment-domain` changes when Payment's business rules change.

Package names alone do not enforce boundaries; dependency direction and ownership do.

## 19. Java Package Design: Preventing Imports from Another Service's Domain

Example Maven module layout:

~~~text
order-service/
  pom.xml
  order-domain/
  order-application/
  order-adapter-persistence/
  order-adapter-web/
  order-contracts/
~~~

Internal dependency direction:

~~~text
web adapter --------+
persistence adapter -+--> application --> domain
messaging adapter ---+
~~~

Domain must not depend on Spring MVC, JPA entities, or clients of other services. Application orchestrates use cases and invokes ports; adapters implement external communication.

Across services, depend only on published contracts/clients or their corresponding adapters:

~~~text
shipping-service
  shipping-domain
  shipping-application
  shipping-adapter-order-events
        |
        v
  order-events-contract (published artifact)
~~~

Shipping does not import `com.example.order.domain.Order`. When it needs data, it consumes event/API DTOs and translates them into Shipping's model.

## 20. Gradle Example: Scoped Business and Contract Modules

Poor:

~~~kotlin
dependencies {
    implementation(project(":common-domain"))
}
~~~

Every service depends on one wide module, obscuring which classes are public contracts and which are internal.

Better:

~~~kotlin
dependencies {
    implementation(project(":order-events-contract"))
    implementation(project(":platform-observability"))
}
~~~

In `shipping-service`, depending on `order-events-contract` is strictly for deserializing published events; Shipping's domain still owns `DeliveryOrder`, `ShipmentStatus`, and fulfillment rules.

If using generated clients, expose only transport DTOs/clients. Do not pull in the producer's persistence entities or application services.

## 21. Java Example: Shared Enums Leak Semantics

Anti-pattern:

~~~java
public enum Status {
    NEW,
    ACTIVE,
    PENDING,
    COMPLETED,
    FAILED,
    CANCELLED,
    REFUNDED,
    SHIPPED,
    DELIVERED
}
~~~

This enum is shared by Order, Payment, Shipment, and Inventory. When one domain adds `PARTIALLY_REFUNDED`, other consumers must upgrade versions or start receiving unknown values.

Dedicated design:

~~~java
public enum OrderStatus {
    PENDING_CONFIRMATION,
    CONFIRMED,
    FULFILLING,
    COMPLETED,
    CANCELLED
}

public enum PaymentStatus {
    CREATED,
    AUTHORIZED,
    CAPTURED,
    PARTIALLY_REFUNDED,
    REFUNDED,
    DECLINED
}

public enum ShipmentStatus {
    LABEL_CREATED,
    READY_FOR_PICKUP,
    IN_TRANSIT,
    DELIVERED,
    DELIVERY_FAILED,
    RETURNED
}
~~~

When communicating over events, the producer publishes statuses defined in the specific contract or event type. Consumers map to their internal enums. Identical enum value names do not prove identical semantics.

## 22. Java Example: Prematurely Shared `Money`

A `Money` class used across all domains might start as:

~~~java
public record Money(BigDecimal amount, Currency currency) {}
~~~

Yet critical business questions remain unanswered:
- Are negative amounts allowed?
- Is scale preserved or normalized?
- Which rounding mode applies?
- Are unsupported currencies allowed?
- Can two amounts with different currencies be compared?
- Are taxes/discounts applied before or after rounding?
- Is the FX rate taken at quote, order, or settlement time?
- Can a refund be smaller than a capture?

If the shared library picks one policy, it forces that policy on every domain. If it chooses none, every service guesses and behavior diverges.

You can separate them:
- A `CurrencyCode` primitive if semantics are uniform.
- `OrderTotal` with Order's price-lock and rounding rules.
- `PaymentAmount` with Payment's precision/settlement rules.
- `RefundAmount` bounded by capture rules.
- `ShippingFee` with Logistics' currency and rules.

All may use `BigDecimal` and JDK `Currency` while keeping distinct types and invariants. Minor constructor duplication is far cheaper than a policy change breaking the entire system.

## 23. Avoiding Universal `BaseEntity` and Generic Domain Frameworks

A library might define:

~~~java
public abstract class BaseEntity<ID> {
    private ID id;
    private Instant createdAt;
    private Instant updatedAt;
    private long version;
    private boolean deleted;
}
~~~

And every domain entity extends it. However:
- Some domains use event-sourced identities.
- Some domains have no soft deletes.
- Some domains require different audit fields.
- Some version per aggregate, others per record.
- `updatedAt` can mean business time vs. persistence time.

An overly broad base class ties domain models to a persistence lifecycle. Share small technical interfaces or composition for genuinely common metadata, rather than forcing every aggregate to inherit a single model.

Prefer composition and explicit mapping. Introduce abstractions only when multiple consumers share both semantics and reason to change.

## 24. Contract Versioning Instead of Shared Binary Versioning

Shared JARs create binary dependencies; changing a class can force consumers to recompile. Published API/event contracts can evolve using compatibility rules.

Common rules:
- Adding optional fields with clear defaults/semantics is usually more compatible than changing existing fields.
- Never change a field's meaning while keeping its name.
- Never reuse a deprecated enum value for a new meaning.
- Consumers must tolerate unknown fields if the contract permits them.
- Producers maintain backward compatibility during migration windows.
- Breaking changes introduce a new version or deprecation window.
- Old events in a broker may be replayed after consumers upgrade.
- Schema registry compatibility modes must align with retention and replay policies.

Library SemVer alone is no substitute for contract governance. A minor version change can break business semantics without breaking binary compatibility.

## 25. Expand-Contract for APIs and Schemas

A migration typically has three phases:

**Expand**
1. Producer adds the new field/endpoint/event in a backward-compatible way.
2. Consumers update to read both old and new formats.
3. Compatibility tests run in CI.

**Migrate**
1. Deploy producer and consumers in a safe order.
2. Shift traffic or feature flags gradually.
3. Run controlled backfill or dual-read/dual-write if justified.
4. Monitor consumer versions and mapping errors.

**Contract**
1. Verify no consumers still rely on the old field.
2. Wait out the deprecation window.
3. Remove the old field/endpoint/schema.
4. Delete compatibility adapters once proven unused.
5. Document contract versions and migration outcomes.

Never ship a breaking change simply because all consumers live in the same monorepo. In production, old and new versions can coexist across pods, regions, queues, or mobile clients.

## 26. Consumer-Driven Contract Testing

Contract tests align producers and consumers without sharing domain classes.

Workflow:
1. Consumer defines the request/response or event fields it depends on.
2. Contracts are published to a broker/repository.
3. Producer verification runs against all active contracts.
4. CI blocks breaking changes before deployment.
5. Consumers test adapters mapping contracts into their own domain models.
6. Compatibility is verified across all still-live versions.

Contract tests should assert required behavior rather than locking producers to full implementation details. Asserting every JSON field a consumer ignores creates fresh transport-level coupling.

For events, test that current consumers can process older messages; retention can surface older event versions days after a release.

## 27. Anti-Corruption Layers and Mapping Have a Cost

Separating domain models creates mapping code. This is a deliberate cost to preserve boundaries.

Example:

~~~java
@Component
class PaymentIntentMapper {
    PaymentIntent toDomain(CreatePaymentRequest request) {
        return PaymentIntent.create(
            new PaymentId(UUID.fromString(request.paymentId())),
            new OrderReference(request.orderId()),
            PaymentAmount.from(
                request.amount(),
                CurrencyCode.of(request.currency())
            )
        );
    }
}
~~~

Mappers should:
- Live at the adapter/integration boundary.
- Only translate data and validate contracts.
- Not combine business policies of two domains at once.
- Explicitly document ignored or defaulted fields.
- Have tests for missing/unknown fields and enum values.
- Produce no unexpected side effects.

If mapping is complex because two models have differing semantics, that signals the boundary is protecting two distinct domains. If mapping merely copies 40 identical fields, inspect whether the contract itself is too broad.

## 28. Avoid Using Shared Libraries to Synchronize Business Rules

Another example is `DiscountCalculator` imported into Cart, Pricing, and Order. Different domains may need discounts computed at different times:

- Cart computes estimates for display.
- Pricing issues quotes with expiry and eligibility rules.
- Order locks the price at confirmation.
- Finance computes revenue/discounts after refunds.

Calling the same `calculateDiscount()` method risks accidentally treating Cart's estimate as Order's final locked price.

Approach:
- Pricing context owns official quote policy.
- Cart calls the Pricing API or uses a clearly labeled estimate contract.
- Order stores a snapshot of the accepted quote/price breakdown.
- Finance consumes events/snapshots to book entries under accounting rules.
- Consumers do not re-derive business rules via a shared library.

If a business rule truly requires centralized execution, expose a dedicated service/API or explicit domain capability. That still carries network/runtime cost and requires SLOs; not every rule warrants a microservice.

## 29. Choosing Between Copy, Library, API, and Event

| Option | Appropriate when | Risk |
| --- | --- | --- |
| Copy a small snippet | Simple logic, rarely changes, semantics may diverge | Drift if rules genuinely must stay identical |
| Shared technical library | Stable technical mechanism needed uniformly across services | Version/tooling coupling |
| Small Shared Kernel | Domain subset agreed and evolved jointly by contexts | Coordination/release coupling |
| API/service call | One domain owns an authoritative capability/rule | Network latency, availability, runtime dependency |
| Event contract | Consumers react to facts without needing synchronous calls | Eventual consistency, schema/replay |
| Consumer-owned read model | Consumer needs fast queries in a tailored shape | Projection lag, data duplication |
| Anti-corruption layer | Consumer needs to insulate its domain from upstream models | Mapping code and maintenance |

No single option fits all cases. Decide based on **reason to change, ownership, consistency, latency, availability, and desired independence**.

## 30. When Should You Keep a Shared Library?

A library can be kept if:
- Scope is very small.
- Semantics are clear and stable.
- It contains no multi-domain policies.
- Consumers genuinely require identical behavior.
- It has a maintainer, release cadence, and compatibility policy.
- It avoids pulling unnecessary framework/persistence dependencies.
- It does not force synchronized service releases.
- Tests verify consumer compatibility.
- A deprecation plan exists when no longer needed.

For instance, a `currency-code` library representing standard currency codes and format validation can make sense. Once it decides tax rounding, FX sources, payment capture, or order pricing, it has crossed into business policy.

A good shared library is smaller than initially expected and exposes a narrower API.

## 31. When to Create an API Instead of Importing a JAR

Consider an API when a domain owns a capability other domains need to invoke, such as:
- Official pricing quotes.
- Payment authorization/capture.
- Inventory reservations.
- Customer identity verification.
- Jurisdiction-based tax determination.

An API establishes a clear boundary and lets the owner change implementations freely. Account for:
- Latency and timeouts.
- Retries/idempotency.
- Availability dependencies.
- Versioning and consumer compatibility.
- Caching and freshness.
- Failure/degraded behavior.
- Security/authorization.
- Observability and cost.

Do not turn every method in a shared library into an HTTP endpoint. If a method is a small, pure, stable primitive, a network API adds unnecessary complexity. A domain capability with state, policy, and clear ownership is usually what fits a service boundary.

## 32. When to Use Events Instead of Calling an API

Events fit when consumers need to know something happened and can process asynchronously:
- `OrderPlaced`
- `PaymentCaptured`
- `InventoryReserved`
- `ShipmentDispatched`
- `RefundCompleted`

APIs fit when the caller needs a current answer or must trigger a synchronous action whose result is needed immediately.

Do not use events merely to avoid a slow API if the consumer still needs an immediate decision. Events introduce eventual consistency, retries, duplicate delivery, and replay semantics. Consumers require idempotency and may have to handle late or out-of-order events.

## 33. Refactoring Roadmap from an Overly Broad Shared Model

Do not delete a shared library all at once if many services rely on it. Follow a safe roadmap:

### Phase 1: Inventory and classify

- List all public packages/classes and actual consumers.
- Map each class to a bounded context or platform concern.
- Identify business rules and mutable state.
- Distinguish transport DTOs, persistence entities, and primitives.
- Document the dependency graph and current versions.
- Identify inactive consumers.

### Phase 2: Lock down ownership and semantics

- Assign an owner for each domain concept.
- Document differing interpretations of shared terms.
- Finalize which public API/event contracts should exist.
- Define invariants and data sources of truth.
- Categorize breaking changes and consumer risk.

### Phase 3: Build separate models in consumers

- Consumers define internal domain types.
- Add mappers/ACLs at boundaries.
- Replace shared domain imports with contracts/DTOs or adapters.
- Run contract tests and integration tests.
- Keep adapters compatible with live versions.

### Phase 4: Migrate consumers one by one

- Start with low-risk consumers.
- Deploy new models while legacy contracts remain supported.
- Monitor runtime behavior and data consistency.
- Remove old dependencies once zero references remain.
- Avoid changing semantics outside migration scope.

### Phase 5: Shrink the shared library

- Move business classes back to their domain owners.
- Retain only primitives/technical helpers proven to share semantics.
- Separate contract artifacts from domain implementations.
- Strip unnecessary framework dependencies.
- Publish new versions and deprecate old modules with deadlines.
- Add CI rules preventing new services from importing internal domain packages of other domains.

### Phase 6: Complete and govern

- Update the service catalog, dependency graph, and `CODEOWNERS`.
- Remove legacy code/versions once zero consumers remain.
- Update runbooks, dashboards, and release policies.
- Measure consumer count, release coupling, and build dependencies before and after.
- Record ADRs and document whether any Shared Kernel remains.

## 34. Strangler Pattern for Shared Libraries

Replace parts incrementally by wrapping the old dependency:

~~~text
Before:
Shipping Service
      |
      v
Shared Customer / Order Model
      |
      v
Shared Business Rules

Transition:
Shipping Adapter
      |
      +--> Legacy Shared Model (temporary)
      |
      +--> New Order Event Contract
                 |
                 v
          Shipping Domain Model

After:
Shipping Adapter --> Contract Translator --> Shipping Domain
```

During the transition:
- Do not switch all consumers at once.
- Adapters keep compatibility with the old shared model.
- Test new mappings alongside legacy behavior.
- Emit metrics showing which consumers still use the legacy path.
- Set a deadline and owner for removing the dependency.
- Do not let temporary adapters turn into a new shared model.

Strangling reduces blast radius, but requires an exit condition. Keeping both models indefinitely inflates mapping and testing overhead.

## 35. Avoiding Dual Writes and Uncontrolled Data Migration

Separating models may involve altering database schemas or migrating data. Risks:
- Two services writing to the same record.
- Old and new models having differing validations.
- Dual writes succeeding on one side and failing on the other.
- Backfills missing old rows or double-processing.
- Event replays triggering duplicate business effects.
- Code rollbacks unable to roll back data.

Principles:
1. Establish the source of truth for each phase.
2. Use expand-contract for schemas.
3. Prefer transactional outbox/CDC with checkpoints over uncoordinated dual writes.
4. Make backfills idempotent with batching and checkpoints.
5. Verify reconciliation counts, checksums, and domain invariants.
6. Measure lag and mapping errors.
7. Maintain rollback/forward-fix strategies.
8. Never drop legacy columns/tables until proving zero consumers remain.
9. Document exactly when write authority moves from the old service to the new owner.
10. Verify backups/restores before risky data migrations.

Separating domain models does not automatically demand splitting databases immediately. You can separate code ownership and contracts first, then migrate persistence incrementally if that lowers risk.

## 36. CI Dependency Rules to Prevent Regression

Enforce:
- Domain modules import only the JDK and minimal pure libraries.
- Services do not import `.domain` packages from other services.
- Transport contracts contain no JPA entities or Spring application services.
- Platform libraries contain no business policies.
- Dependency graphs enforce bounded-context allowlists/denylists.
- `CODEOWNERS` requires review for contract changes.
- Contract tests run whenever schemas/APIs change.
- Architecture tests validate package boundaries.
- SBOM and dependency scanning cover shared artifacts.
- Version pinning and compatibility matrices are maintained.

Conceptual architecture rule example:

~~~text
order-domain:
  allowed:
    - java.*
    - approved-domain-primitives

shipping-domain:
  forbidden:
    - com.example.order.domain.*
    - com.example.payment.domain.*

shipping-adapters:
  allowed:
    - com.example.contracts.order.*
~~~

Tools like ArchUnit enforce package dependencies in Java. Rules should reflect real boundaries; avoid banning legitimate technical imports merely because of package naming.

## 37. ArchUnit Example for Boundary Enforcement

Illustrative test:

~~~java
@AnalyzeClasses(packages = "com.example")
class DomainBoundaryTest {

    @ArchTest
    static final ArchRule shipping_domain_must_not_depend_on_order_domain =
        noClasses()
            .that().resideInAPackage("..shipping.domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("..order.domain..");
}
~~~

This uses the ArchUnit API; package names and dependencies must match your project. Add rules for Payment, Inventory, and other domains. Do not block a Shipping adapter from depending on `order.contracts` when that is an approved public integration boundary.

Architecture tests turn principles into CI gates. They do not replace design reviews: a `contracts` package can still be designed too broadly or carry wrong semantics.

## 38. Versioning and Releasing Shared Artifacts

For technical libraries or contracts:
- Clear ownership.
- Semantic versioning aligned with compatibility type.
- Changelogs documenting behavioral/contract changes.
- Deprecation windows.
- Consumer inventories.
- Release automation and immutable artifacts.
- Tests against supported consumer versions.
- No `SNAPSHOT`/floating versions in production.
- No bloated transitive dependency trees pulled by shared libraries.
- Security patch procedures.

A version bump alone does not prove safety. A minor change can break business meaning even without breaking API signatures. Distinguish **binary compatibility, source compatibility, wire compatibility, and semantic compatibility**.

## 39. Organizing Ownership of Contracts and Libraries

Illustrative ownership matrix:

| Artifact | Owner | Consumers | Change authority |
| --- | --- | --- | --- |
| `order-domain` | Order Team | Order Service only | Order decides |
| `order-events-contract` | Order Team | Shipping, Analytics, Payment | Producer owner per compatibility policy |
| `payment-domain` | Payment Team | Payment Service only | Payment decides |
| `platform-observability` | Platform Team | Multiple services | Platform decides technical API |
| `currency-code` primitive | Platform/Domain Governance by agreement | Multiple domains | Joint review if semantics truly shared |
| `shipping-domain` | Shipping Team | Shipping Service only | Shipping decides |

Contract owners must announce changes and support migrations. Consumers are responsible for handling contracts according to their own semantics. Consumers should not require authority to edit a producer's internal implementation.

## 40. Costs and Benefits of Intentional Duplication

Duplication is often treated as bad, yet distinctions matter:
- **Accidental duplication:** copying the same bug or complex algorithm across places.
- **Intentional model duplication:** each bounded context maintains its own representation of a concept.
- **Contract duplication:** consumer keeps an internal DTO matching a contract; mapping is deliberate.
- **Policy duplication:** copying a business rule that requires a single authoritative source; risks drift.

Comparison:

| Criterion | Shared business model | Separate models + contracts |
| --- | --- | --- |
| Initial class count | Fewer | More |
| Compile-time coupling | Higher | Lower |
| Release independence | Usually lower | Higher |
| Mapping code | Minimal initially | Present at boundaries |
| Domain evolvability | Constrained by consumers | More flexible per context |
| Semantic leakage risk | High if model is broad | Lower if contracts are narrow |
| Coordination | Centralized on library owner | Focused on contract changes |
| Runtime dependency | May be none | May arise if moved to API |

Intentional duplication lets domains evolve independently. However, copying a tax algorithm or authorization policy that must stay uniform creates drift. Keep **authoritative rules** with their owner and expose capabilities over appropriate APIs, events, or contracts.

## 41. Do Not Turn Contracts into "Shared Model v2"

After removing `common-domain`, teams sometimes create `global-contracts` holding every DTO. If that becomes a dumping ground where every service imports everyone else's classes, the anti-pattern has simply changed names.

A good contract:
- Contains only published content.
- Has a producer owner.
- Has an explicit schema/version.
- Contains no context-dependent business behavior.
- Contains no persistence annotations.
- Contains no "just in case" fields.
- Has compatibility tests.
- Has a deprecation lifecycle.
- Is imported only by consumers that need it.
- Uses a schema registry/IDL instead of Java classes where appropriate.

Never build a `UniversalCustomerDTO` combining Profile, Order, Payment, Marketing, and Shipping data. If a consumer needs multiple sources, compose via APIs or read models with clear ownership and data minimization.

## 42. Shared Databases and Shared Libraries Often Amplify Each Other

When multiple services share JPA entities and a database schema, compile-time coupling and data coupling grow together.

Example:
- Order Service imports `CustomerEntity` from a common JAR.
- Payment Service uses the same entity to read payment profiles.
- Customer Service changes an address relation or cascade rule.
- A migration breaks lazy loading or serialization in consumers.
- Services can accidentally write data outside their domain ownership.

Remediation:
- Database schemas have owners.
- Consumers use APIs/events or read models.
- If sharing a physical database, restrict permissions by schema/table.
- Never share ORM entities.
- Keep migrations backward-compatible.
- Audit cross-service queries.
- Decouple internal data models from another service's persistence representation.

A shared database does not always require immediate elimination; however, ownership and permissions must be explicit, with a decoupling plan if it blocks independent deployment.

## 43. API Composition and Read Models Instead of One Giant Object

A UI screen may need Customer, Order, Payment, and Shipment details. Do not create a `GlobalCustomerOrderPaymentShipment` class as a shared domain model.

Options:
- API composition in a backend-for-frontend.
- A screen-specific read model/projection.
- A query service with an owner and freshness contract.
- GraphQL/API gateway with schema composition if suitable.
- Consumers maintaining projections from required events.

Read models aggregate data but must remain distinct from sources of truth. Document:
- Owner and data sources.
- Freshness/lag objective.
- Rebuild/replay strategy.
- Data retention/privacy.
- Behavior when a source is unavailable.
- How bad data is repaired.

This serves queries without forcing domain owners to share one aggregate.

## 44. Impact on Testing

An overly broad shared business library bloats the test matrix:
- A small change triggers tests across many services.
- Mocks and fixtures rely on shared classes.
- Version mismatches surface only in integration tests.
- Consumers may compile fine yet violate business semantics.
- Classes full of context branches are hard to cover thoroughly.

Once boundaries are separated:
- Unit test invariants inside the domain owner.
- Run contract tests at the producer/consumer boundary.
- Run integration tests for mapping/ACLs.
- Run architecture tests to forbid bad dependencies.
- Run consumer compatibility tests for live schemas/versions.
- Run end-to-end tests for critical journeys rather than every class combination.

Do not replace all testing with contract tests. Contract tests verify integration; domain unit tests still validate business rules. Target tests by risk and semantics.

## 45. Impact on Deployment and Operations

Shared libraries can force synchronized service releases:
- A CVE in the library forces many services to bump versions.
- A breaking API forces ordered deployments.
- Rollbacks become difficult when service A uses model v2 and B still uses v1.
- Canaries cannot operate independently.
- Incident traces struggle to isolate service versions vs. contract versions.

After separation:
- Platform libraries upgrade on technical schedules.
- Contract artifacts upgrade per compatibility rules.
- Domain implementations deploy independently.
- Consumer adapters support multiple wire versions during deprecation windows.
- Service owners manage their own migrations.

Still, keeping many contract versions alive indefinitely creates cost. Maintain a deprecation policy and telemetry tracking consumer versions so backward compatibility does not drag on forever.

## 46. Security and Privacy When Models Are Shared

Shared models tend to accumulate fields to satisfy every consumer, causing services to receive more data than necessary.

For example, `Customer` holds email, phone, billing address, shipping address, loyalty score, marketing consent, and payment token. Shipping only needs recipient/address; Analytics only needs region and segment; Payment needs a provider token reference. Sending the entire object increases:
- Blast radius if logs/traces accidentally serialize the object.
- The number of services with access to PII.
- Difficulty enforcing purpose-based retention and deletion.
- Cross-tenant exposure risk.
- Difficulty auditing who legitimately needs each field.

Apply data minimization:
- Contracts carry only necessary fields.
- Tokenize/pseudonymize identifiers where appropriate.
- Never log full DTOs or object graphs.
- Classify fields and restrict consumer permissions.
- Keep secrets/payment credentials in vaults/token providers.
- Enforce retention, deletion, and audit policies.
- Never treat importing a shared JAR as authorization to access data.

## 47. Performance and Runtime Implications

A shared JAR does not add network hops, yet it can:
- Pull large transitive dependencies into every service.
- Increase startup time and classpath complexity.
- Trigger version conflicts across Spring/Jackson/Hibernate.
- Force services onto identical caching or validation strategies.
- Inflate memory footprints even when a service uses only part of the module.

Moving to APIs lowers compile-time coupling while adding network latency, timeouts, and availability dependencies. Moving to events introduces eventual consistency and broker operations. Never refactor a shared library by blindly turning every method into a remote call.

Evaluate by:
- Reason to change.
- Release frequency and independence.
- Latency budgets.
- Availability/failure behavior.
- Consistency requirements.
- Operational costs.
- Team ownership.
- Data privacy.

## 48. Observing Coupling to Verify Refactoring Effectiveness

Measure:
- Number of services depending on a shared business artifact.
- Number of services requiring rebuild/redeploy when a library changes.
- Count of breaking changes and compatibility incidents.
- Wait time for reviews/releases from the shared library owner.
- Rate of dependencies on internal packages of other domains.
- Count of shared classes with many nullable fields or context flags.
- Number of services sharing persistence entities.
- Count of lockstep deployments and cross-team approvals.
- Build graph fan-out.
- Time from contract change to consumer adoption.
- Number of live consumer versions.
- Incidents caused by semantic mismatch or schema drift.

Do not optimize purely by package count. A tiny library used by many services may introduce negligible coupling, while a single `GlobalOrder` class holding an entire state machine creates major risk.

## 49. Plan for Reviewing an Existing Shared Library

A practical review proceeds step by step:

1. Inventory public classes, methods, transitive dependencies, and consuming services.
2. Tag each class with a bounded context or technical platform concern.
3. Document each class's reason to change: business policy, contract, or runtime utility.
4. Identify fields/methods used by only a subset of consumers.
5. Compare semantics across consumers—especially statuses, money, addresses, identities, and lifecycles.
6. Classify each class as DTO, entity, domain object, or helper.
7. Spot dependencies on Spring/JPA/Kafka/HTTP and side effects.
8. Inspect release history, version conflicts, and coordinated deployments.
9. Decide what stays shared, what moves to domain owners, and what becomes a published contract.
10. Draft a migration plan with consumer ordering, tests, and deprecation windows.
11. Monitor after each step; remove old modules only when zero consumers remain.
12. Update the service catalog, `CODEOWNERS`, and ownership records.

The review output should be specific decisions per module/package, not a blanket label that "shared libraries are bad."

## 50. Decision Example for an E-Commerce System

Assume `commerce-common-domain` is currently used by Cart, Order, Payment, Inventory, and Shipping.

| Current component | Suggested decision | Rationale |
| --- | --- | --- |
| `TraceContext` helper | Move to platform observability | Cross-cutting technical concern |
| `CustomerEntity` JPA | Keep inside Customer/Profile owner | Persistence ownership |
| `OrderStatus` | Move to Order domain | Dedicated state machine |
| `PaymentStatus` | Move to Payment domain | Authorization/capture/refund lifecycle |
| `ShipmentStatus` | Move to Shipping domain | Fulfillment lifecycle |
| `CurrencyCode` primitive | Can stay shared if semantics align | Small primitive, minimal policy |
| `Money` with rounding/tax rules | Split into context-specific types | Monetary semantics differ |
| `OrderCreatedDto` | Publish as a narrow event contract | Consumers need a stable payload |
| `DiscountCalculator` | Move to Pricing capability | Single owner for pricing policy |
| `RetryTemplate` wrapper | Platform resilience library | Technical mechanism |
| Universal `CustomerAddress` | Split into Profile/Order/Shipping models | Address purposes differ |
| `BaseEntity` | Evaluate removing or replacing with composition | Persistence lifecycles differ |

This table is an illustrative categorization, not a rigid prescription for every system. Final decisions must reflect actual semantics and consumers.

## 51. Design Checklist Before Creating a Shared Library

- [ ] Identify whether classes serve technical mechanisms, transport contracts, or business domains.
- [ ] Identify bounded contexts and semantic owners.
- [ ] Verify evidence that consumers genuinely require identical behavior.
- [ ] Assess reason to change and independent release capability.
- [ ] Avoid bundling multiple business policies just because class names match.
- [ ] Never share JPA entities or repositories across services.
- [ ] Never bundle application services/business workflows of multiple domains in one JAR.
- [ ] Keep API/event contracts narrow and owned.
- [ ] Separate DTOs from domain and persistence models.
- [ ] Establish compatibility and deprecation policies.
- [ ] Add contract tests and architecture tests.
- [ ] Assess security and data minimization.
- [ ] Confirm release ownership, support, and maintenance capacity.
- [ ] Weigh mapping cost against coupling cost.
- [ ] Record an ADR for any Shared Kernel or cross-context reuse decision.

## 52. Refactoring Checklist for an Existing Shared Model

- [ ] Inventory all consumers and deployed versions.
- [ ] Map each class to a domain owner or platform owner.
- [ ] Identify differing semantics across contexts.
- [ ] Designate the source of truth for each business concept.
- [ ] Design the API/event contracts to publish.
- [ ] Create dedicated models and mappers/ACLs in consumers.
- [ ] Add contract/compatibility tests.
- [ ] Migrate consumers one by one in a controlled order.
- [ ] Maintain compatibility while old and new versions coexist.
- [ ] Verify schemas, databases, and message replay.
- [ ] Monitor build/deploy coupling and runtime errors.
- [ ] Remove old dependencies once zero references remain.
- [ ] Update catalogs, `CODEOWNERS`, docs, and ownership records.
- [ ] Re-measure fan-out, lead time, and coordinated release count.
- [ ] Assign an owner and deadline for any remaining legacy parts.

## 53. Common Anti-Patterns

| Anti-pattern | Consequence | Mitigation |
| --- | --- | --- |
| `common-domain` holding all entities | Domains coupled at compile time | Separate domain models per bounded context |
| One system-wide `Status` enum | Loss of semantics, hard to extend | Dedicated enums mapped via contracts |
| Shared JPA entities | Schema and transaction coupling | Persistence ownership per service |
| Universal Customer/Address | Bloated fields and data leakage | Context-specific representations |
| Shared business calculators | Rule changes ripple across domains | Single authoritative owner, API if needed |
| Using DTOs as domain entities | Contracts and business logic entangled | Separate transport/domain/persistence |
| Shared library full of Spring beans | Runtime/version coupling | Narrow platform libraries or internal modules |
| Global contracts holding every model | Anti-pattern recreated in shared schemas | Contracts scoped per capability/event |
| Shared Kernel without governance | Prolonged release coordination | Small scope, explicit owner and policy |
| Copying every business rule | Business outcomes drift | Authoritative API/capability |
| Turning every class into an HTTP API | Network coupling and latency | Expose only meaningful domain capabilities |
| Keeping legacy adapters indefinitely | Dual models linger, hard to retire | Deadlines, metrics, and deprecation |
| Version bumps without contract tests | Runtime consumer failures | Compatibility gates |
| Sharing PII in broad models | Larger blast radius | Data minimization and field-specific contracts |

## 54. Frequently Asked Questions

**Is sharing a domain model always wrong in microservices?**

No. A small Shared Kernel can make sense when semantics are genuinely identical, change infrequently, and have clear ownership and coordination. The issue is broad sharing that forces multiple bounded contexts to change together.

**If two services both use `Money`, should we create one shared class?**

Only if precision, scale, rounding, validation, and meaning are identical. If Order locks prices, Payment captures funds, and Finance settles balances under different rules, use separate types even if both wrap `BigDecimal` and a currency code.

**Should we copy a simple value object into another service?**

Possibly. Intentional copying lets each context own its semantics. Avoid copying complex business algorithms where the enterprise requires a single authoritative computation.

**How does a Shared Kernel differ from `common-domain`?**

A Shared Kernel is a small, agreed-upon slice across contexts with explicit governance and coordinated evolution. An overly broad `common-domain` lumps disparate models together without ownership or semantic boundaries.

**Can generated API clients be shared?**

Yes, provided the artifact contains only transport clients/DTOs matching a published contract, with versioning and compatibility. Do not pull the producer's domain entities or internal repositories into consumers.

**Do event contracts eliminate coupling?**

No. They shift coupling to the wire contract and timing. You still need schema compatibility, consumer idempotency, replay strategies, and clear ownership. However, consumers no longer import the producer's domain implementation.

**Why add an anti-corruption layer if it requires writing mappers?**

Mappers insulate the consumer's domain from upstream semantics and churn. Mapping effort is often cheaper than letting an Order change force Shipping to rewrite its internal model.

**Must we split the database right when separating domain models?**

Not necessarily. You can separate code ownership and contracts first, then migrate persistence incrementally. However, define schema owners and restrict read/write privileges; a shared database must not become ambiguous ownership.

**If services belong to the same team, is sharing a model fine?**

Being on the same team lowers coordination friction, yet does not unify distinct business lifecycles. Services may still deploy independently, run multiple versions concurrently, and have separate failure boundaries. Share by semantics, not just org charts.

**Should we keep a `common-kernel` library for primitives?**

Yes, if scope stays narrow and shares a single reason to change. Do not let it gradually absorb statuses, entities, business rules, repositories, and workflows. When the library grows rapidly, revisit bounded contexts and ownership.

**How do we choose between copying and an API?**

If logic is small, pure, stable, and needs no authoritative owner, copying a small type can be simpler. If it represents a business capability with authoritative state/rules, an API or event contract fits better. Weigh latency, availability, consistency, and operations.

**Can we keep the legacy shared library during migration?**

Yes. Keep compatible adapters, migrate consumers incrementally, and track references. Set an owner, deadline, and removal criteria; prevent the legacy module from remaining a permanent default dependency.

**Must we delete every `common` class from a monorepo?**

No. Folder names do not determine boundary quality. A small technical module, published contract, or stable utility can be sensible. Inspect contents, semantics, dependency direction, and ownership.

**How do we prevent new teams from recreating the anti-pattern?**

Enforce architecture rules in CI, provide service templates, maintain a service catalog, run contract tests, and ask "who owns the semantics?" in reviews. Also offer golden paths so teams do not invent shared JARs just to compensate for missing tooling.

---

**Key takeaway:** *Each bounded context needs to own the models and business rules reflecting its own language, invariants, and lifecycle. Share technical primitives or narrow contracts when semantics are genuinely uniform; use APIs, events, and anti-corruption layers to communicate across domains. A modest amount of mapping or intentional duplication is usually far cheaper than forcing multiple services to evolve and release around one overly broad business model.*
