# Decomposing Complex Concepts into Small Models with Clear Relationships

In Domain-Driven Design (DDD), a domain model is how the development team expresses and enforces business understanding. As a system grows, an initially simple concept can accumulate additional state, rules, conditions, and relationships. A single `Order` class might hold customer details, line items, pricing, promotions, shipping, payment, invoicing, refunds, and delivery status. When everything is packed into one object or one module, even small changes become hard to predict.

Evolvable design starts by **decomposing concepts with distinct responsibilities into small models with clear names and relationships**. Each part should have a defined business meaning, invariants, and ownership. The parts collaborate via explicit contracts so readers know who owns what data, who is permitted to change it, whether a relationship is mandatory, and over what scope consistency is guaranteed.

Decomposing does not mean creating as many classes or services as possible. A good model makes rules easy to locate, valid states easy to express, and the impact of changes easy to contain. The goal is to reduce implicit dependencies, not to inflate the number of components.

## 1. Why is a monolithic model hard to change?

### 1.1. Multiple concepts mixed in one object

Suppose an `Order` class has these fields:

~~~java
public class Order {
    UUID id;
    UUID customerId;
    String customerName;
    String customerAddress;
    String shippingAddress;
    String billingAddress;
    List<OrderLine> lines;
    BigDecimal subtotal;
    BigDecimal discount;
    BigDecimal tax;
    BigDecimal shippingFee;
    BigDecimal total;
    String paymentStatus;
    String shipmentStatus;
    String invoiceStatus;
    boolean refundRequested;
    boolean priorityShipping;
    boolean giftWrapped;
    boolean manuallyApproved;
    // Many more fields and methods.
}
~~~

This class looks convenient because everything lives in one place. Yet it represents many distinct concepts:

- The order and its line items.
- Customer identity.
- Shipping address and billing address.
- Pricing, tax, and discount calculation results.
- Payment.
- Shipment.
- Invoicing.
- Refunds.

Each concept has its own lifecycle and change rules. When a single class owns all of them, payment changes can affect order confirmation; tax changes can affect shipping logic; a new boolean flag can introduce extra branches across unrelated methods.

### 1.2. Rules become scattered

Some rules live in `Order`, some in controllers, some in repositories, and some get reimplemented in UI screens. For example, checking whether an order can be cancelled appears in three places:

~~~java
if (order.status() != OrderStatus.SHIPPED) {
    // Allow cancellation in controller.
}
~~~

~~~java
if (!order.isPaid()) {
    // Allow cancellation in application service.
}
~~~

~~~java
if (order.status() == OrderStatus.CONFIRMED) {
    // Allow cancellation in UI.
}
~~~

The three checks do not express the same rule. When policy changes, the team no longer knows which one is the source of truth.

### 1.3. Implicit relationships create coupling

A nullable field can be interpreted in multiple ways:

- Address has not been provided yet.
- Address was not loaded yet.
- Address does not apply.
- Data is missing due to a mapping bug.

A list might be null or empty; an ID might point to a deleted object; a status might depend on another boolean flag. Readers must know unwritten conventions just to interpret the object.

Small models with explicit types and relationships eliminate many ambiguous states by design.

## 2. Decompose by business meaning, not field count

Before splitting a class, ask which parts truly represent distinct concepts in the domain language.

Two useful criteria for evaluating a decomposition are **cohesion** and **coupling**. Cohesion measures whether the elements inside a component serve a single business responsibility. Coupling measures how heavily one component depends on others. Aim for high cohesion and low coupling: related rules live together, while outward relationships are bounded by clear contracts. You do not need to eliminate every dependency; make necessary dependencies intentional and controllable.

### 2.1. Look for named concepts

In a sales workflow, domain experts might say:

- An order is created.
- A quote is valid for 30 minutes.
- The warehouse reserves inventory quantity.
- Payment is authorized.
- A shipment is created.
- An invoice is issued.

These nouns and verbs suggest concepts with distinct identities, lifecycles, or rules. They are the starting point for exploring the model.

Not every noun requires an Entity. "Total amount," "shipping address," or "validity period" may fit better as Value Objects. "Is eligible for refund?" may be a Policy or Specification.

### 2.2. Identify invariants

An invariant is a condition that must always hold for the model within the scope the domain commits to protect.

For example:

- Order total equals the sum of order lines after valid adjustments.
- An order line's quantity must be greater than 0.
- A delivered order cannot revert to Draft status.
- A reservation must not make available inventory negative.
- A signed contract must reference the exact version of accepted terms.

Rules that must be enforced together suggest elements that belong close together. Rules that can evolve independently signal separate concepts or boundaries.

### 2.3. Use lifecycle and ownership to find boundaries

A concept deserves dedicated modeling when it exhibits one or more of these traits:

- Has its own identity and needs to be referenced.
- Has its own states or lifecycle.
- Has its own rules for change.
- Is owned by a different role or department.
- Changes at a different cadence than neighboring concepts.
- Can be used across multiple workflows without depending on the entire parent object.
- Needs to be tested or persisted independently.

For instance, `Payment` has a lifecycle of Pending, Authorized, Captured, Failed, and Refunded. It has its own identity and transaction history, so it should not be reduced to a few fields inside `Order`.

### 2.4. Do not split simply because a class is long

A 200-line class can still be a cohesive aggregate root with a clear, unified responsibility. Conversely, a 20-line class can still be mixing two unrelated concepts.

File length is a prompt to inspect, not a decision criterion. Analyze language, invariants, lifecycles, ownership, and reasons to change.

## 3. Choose the right modeling building block: Entity, Value Object, Aggregate, and Domain Service

### 3.1. Entity: a concept with identity

An Entity maintains identity across state changes. Two objects with identical fields can still be two distinct Entities.

For example:

- `Order`.
- `Customer`.
- `Payment`.
- `Shipment`.
- `Contract`.

Identity should be represented by a dedicated type:

~~~java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }
}

public record PaymentId(UUID value) {
    public PaymentId {
        Objects.requireNonNull(value);
    }
}
~~~

Dedicated ID types prevent accidentally passing a `CustomerId` where an `OrderId` is expected, even when both wrap a `UUID`.

### 3.2. Value Object: describing values and rules

A Value Object has no separate identity; it is defined by its value and is typically immutable.

For example:

- `Money`.
- `Quantity`.
- `Address`.
- `EffectivePeriod`.
- `Percentage`.
- `Dimensions`.

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        int fractionDigits = currency.getDefaultFractionDigits();
        if (fractionDigits >= 0
                && amount.stripTrailingZeros().scale() > fractionDigits) {
            throw new IllegalArgumentException(
                "Amount has too many fractional digits"
            );
        }
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Currency must match"
            );
        }
    }
}
~~~

This example illustrates the concept; real scale and rounding rules should match the currency, domain operation, and rounding policy. Encapsulating this in `Money` prevents callers from adding `BigDecimal` values while forgetting to check currency.

### 3.3. Aggregate: grouping objects that enforce invariants together

An Aggregate defines a consistency boundary. The Aggregate Root is the entry point for mutating internal state.

For instance, `Order` may own `OrderLine`. Callers modify lines through `Order` so `Order` checks status, quantity, and totals.

A separate `Payment` does not automatically belong inside `Order` merely because it relates to the order. If `Payment` has its own lifecycle and invariants, `Order` can hold a `PaymentId` or reference payment outcomes through an appropriate contract.

### 3.4. Domain Service: rules that do not belong naturally to one Entity or Value Object

A business rule may coordinate multiple concepts without belonging exclusively to any single object.

For example:

- Pricing a cart using a price list and discount policy.
- Evaluating a customer's eligibility for a program.
- Allocating a single payment across multiple obligations.

A Domain Service should have a name expressing the business behavior, not technical names like `Helper` or `Manager`. It should not become a dumping ground for logic stripped from Entities.

### 3.5. Policy and Specification

A Policy represents a decision rule. A Specification represents a condition testable against a candidate.

For example, "order qualifies for free shipping" can be modeled as a Specification. The rule selecting a shipping method can be a `ShippingPolicy`.

When a condition evolves independently or has multiple variants, naming it explicitly makes the system easier to extend than a long `if` chain inside `Order`.

## 4. Relationships must convey more than a reference field

A good relationship answers the following questions:

| Relationship dimension | Question to clarify |
|---|---|
| Identity | How are both sides identified? |
| Cardinality | One-to-one, one-to-many, or many-to-many? |
| Optionality | Is the relationship mandatory or optional? |
| Ownership | Which side owns the other's lifecycle? |
| Direction | Which side is allowed to navigate to or access the other? |
| Consistency | Must changes be atomic together or is eventual consistency acceptable? |
| Time | At what point in time is the relationship valid? |
| Deletion | When deleted or lifecycle ends, how is the relationship handled? |

If these questions lack answers, the relationship still relies on implicit assumptions.

### 4.1. Cardinality

Cardinality describes how many elements can participate on each side of a relationship:

- A Draft `Order` may have 0..n `OrderLine` items; before Submit it must have at least one line.
- A `Customer` may have many `Order`s.
- An `Order` may have multiple `PaymentAttempt`s.
- A `Shipment` may consolidate items from multiple `Order`s in an appropriate fulfillment model.

Do not choose one-to-one or one-to-many merely for database mapping convenience. Ask the business how many elements are allowed and what constrains that count.

### 4.2. Optionality

Optionality describes whether a relationship may not exist yet.

For example:

- A Draft `Order` may not yet have a shipping address.
- A confirmed delivery `Order` must have a valid address.
- A `Payment` may not yet exist at order creation.
- An `Invoice` exists only after issuance conditions are met.

Simply making a field nullable does not model optionality properly. You may need to distinguish states before and after a specific behavior.

### 4.3. Ownership and lifecycle

If `OrderLine` has no independent meaning outside `Order` and its lifecycle is managed by `Order`, it can belong to the `Order` aggregate. Physical deletion, archiving, or hiding line items must still obey business retention and audit requirements.

If `Shipment` is managed independently by logistics, with its own states and history, `Order` should not own `Shipment`'s lifecycle. It only needs a shipment reference or relevant events.

Ownership answers who is responsible for protecting and mutating data. It does not mean whichever object holds the field reference owns the other.

### 4.4. Relationship direction and dependencies

Both sides do not need to hold references to each other.

For example:

- `Order` holds `CustomerId` to know which customer placed it.
- `Customer` does not necessarily hold a collection of all `Order`s inside its aggregate.
- `Payment` holds `OrderId` if the payment context needs to link the transaction.
- `Order` can store a `PaymentReference` or payment status synchronized via events.

Unidirectional relationships usually reduce coupling and avoid loading large object graphs.

### 4.5. Relationships with their own attributes

A simple many-to-many relationship can be represented by sets of IDs. However, if the relationship itself has data or its own lifecycle, model it as a concept.

For example, an employee assigned to a project has a role, start date, end date, and assignment status. The Employee–Project relationship is more than two IDs:

~~~java
public record ProjectAssignment(
        EmployeeId employeeId,
        ProjectId projectId,
        ProjectRole role,
        LocalDate startsOn,
        LocalDate endsOn) {
}
~~~

Similarly, an `OrderLine` holds the quantity and agreed price at the time of ordering, giving it distinct meaning within the `Order` model. Create an association Entity only when the relationship's attributes or lifecycle carry business meaning; do not create join classes for every many-to-many relationship.

### 4.6. Relationships over time

A `Contract` may link to a `Customer` as of signing time, even though the current `Customer` profile may later change.

If historical contracts must be reconstructed accurately, store a snapshot of signer details or reference an immutable record/version. Storing only `CustomerId` and reading the current name and address can alter the meaning of historical documents.

Likewise, `OrderLine` should store a `PriceVersionId` or a snapshot of the locked-in price rather than looking up the current catalog price on every display.

## 5. Distinguishing object composition from aggregate boundaries

A common mistake is treating every nested object as part of the same aggregate.

### 5.1. Composition in the object model

`Order` can contain `Address`, `Money`, `OrderLine`, and `DiscountSummary` as child objects. That keeps code structure clear.

However, composition alone does not determine:

- Do they all share the same transaction boundary?
- Can the objects be persisted separately?
- Can they be updated independently?
- Do they have separate lifecycles?

Those are questions of aggregate and persistence design.

### 5.2. One aggregate can comprise several small classes

~~~java
public class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines = new ArrayList<>();
    private ShippingAddress shippingAddress;
    private OrderStatus status = OrderStatus.DRAFT;

    public void addLine(ProductId productId, Quantity quantity,
                        Money unitPrice) {
        requireDraft();
        if (quantity.isZeroOrNegative()) {
            throw new InvalidOrderQuantity();
        }
        lines.add(OrderLine.create(productId, quantity, unitPrice));
    }

    public void changeShippingAddress(ShippingAddress address) {
        requireDraft();
        this.shippingAddress = Objects.requireNonNull(address);
    }

    public void submit() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBeSubmitted();
        }
        if (shippingAddress == null) {
            throw new ShippingAddressRequired();
        }
        status = OrderStatus.SUBMITTED;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderIsNotEditable();
        }
    }
}
~~~

`Order` remains a single aggregate, while responsibilities are expressed through small types and named behaviors. `OrderLine` can be an internal Entity if line identity matters during the order lifecycle; `Quantity`, `Money`, and `ShippingAddress` are Value Objects.

### 5.3. Two aggregates can link by ID

~~~java
public class Payment {
    private final PaymentId id;
    private final OrderId orderId;
    private PaymentStatus status;
}
~~~

`Payment` is managed in a separate aggregate. It knows `OrderId` without holding the entire `Order` object. The two aggregates can be coordinated via application services, domain events, or a suitable consistency workflow.

### 5.4. Do not use aggregates to mirror every database relationship

Database foreign keys describe storage links. Aggregate boundaries describe invariants and mutation authority. A table having a foreign key does not prove two entities belong in the same aggregate.

Conversely, a single aggregate may span multiple tables. Object structure and relational mapping structure do not have to match identically.

## 6. Example: decomposing the Order model

Suppose an e-commerce system has these requirements:

- Customers create orders with multiple line items.
- Each line stores quantity and locked-in price.
- Orders require a shipping address before submission.
- Payments are handled by the Payment context.
- Shipments are created once orders qualify for fulfillment.
- Submitted orders cannot have their line items edited.

### 6.1. Conceptual model

~~~mermaid
classDiagram
    class Order {
        OrderId id
        CustomerId customerId
        OrderStatus status
        addLine()
        changeShippingAddress()
        submit()
    }
    class OrderLine {
        OrderLineId id
        ProductId productId
        Quantity quantity
        Money unitPrice
    }
    class ShippingAddress {
        String recipient
        String street
        String city
        String postalCode
    }
    class Money {
        Decimal amount
        Currency currency
    }
    class Payment {
        PaymentId id
        OrderId orderId
        PaymentStatus status
    }
    class Shipment {
        ShipmentId id
        OrderId orderId
        ShipmentStatus status
    }
    Order "1" *-- "0..*" OrderLine
    Order "1" *-- "0..1" ShippingAddress
    OrderLine --> Money
    Payment --> OrderId
    Shipment --> OrderId
~~~

This diagram is a conceptual model. Exact cardinalities must follow use-case rules; for instance, `Order` can have 0 lines while Draft, yet must have at least 1 line upon submission.

### 6.2. Separation by responsibility

| Concept | Responsibility | Suggested model type |
|---|---|---|
| `Order` | Order state and rules | Aggregate Root |
| `OrderLine` | Line product, quantity, locked-in price | Entity inside `Order` |
| `Quantity` | Valid quantity value | Value Object |
| `Money` | Amount and currency | Value Object |
| `ShippingAddress` | Order shipping address | Value Object |
| `Payment` | Payment state and transactions | Separate Aggregate |
| `Shipment` | Delivery lifecycle | Separate Aggregate or model in Fulfillment Context |
| `PricingPolicy` | Price selection and calculation rules | Policy / Domain Service |

### 6.3. Behavior instead of scattered status flags

Instead of storing:

~~~java
boolean isSubmitted;
boolean isCancelled;
boolean isShipped;
boolean isRefunded;
~~~

Use a meaningful status and transition behavior:

~~~java
public enum OrderStatus {
    DRAFT,
    SUBMITTED,
    CONFIRMED,
    SHIPPED,
    CANCELLED,
    COMPLETED
}
~~~

A simple enum may still be insufficient if each state allows different behaviors by policy. State transition methods or a state machine can enforce valid transitions.

Do not let independent booleans create nonsensical combinations such as `isCancelled = true` and `isShipped = true` when the business forbids them.

### 6.4. Centralizing transition rules in the aggregate

~~~java
public void cancel(CancellationReason reason) {
    if (status == OrderStatus.COMPLETED
            || status == OrderStatus.CANCELLED) {
        throw new OrderCannotBeCancelled(status);
    }
    if (status == OrderStatus.CONFIRMED
            && fulfillmentHasStarted()) {
        throw new CancellationRequiresReview();
    }

    status = OrderStatus.CANCELLED;
    domainEvents.add(new OrderCancelled(id, reason));
}
~~~

This is an illustrative example; if fulfillment is owned by another context, `Order` should not directly access a `Shipment` object to check it. The application service can pass a verified decision/value, or the use case can coordinate across an appropriate contract. Do not pull cross-context dependencies into an aggregate merely for call convenience.

## 7. Decomposing by invariants and consistency boundaries

### 7.1. The key question: what must be true immediately?

If an `OrderLine` changes, the `Order` total must be updated consistently according to order rules. That can be an internal invariant of `Order`.

However, when `Order` is submitted, `Inventory` needs to reserve stock. `Order` and `Inventory` may belong to two different aggregates or Bounded Contexts. Stock reservation can occur afterward via an asynchronous process.

Distinguish between:

- Invariants that must be enforced synchronously inside one aggregate.
- Coordination rules across aggregates within a local transaction.
- Cross-Bounded-Context workflows requiring eventual consistency, retries, or compensation.

### 7.2. Oversized aggregates

If a single aggregate embeds `Customer`, `Order`, `Payment`, `Inventory`, `Shipment`, and `Invoice` just so everything can update in one transaction, it will:

- Load massive object graphs.
- Increase lock contention under concurrent updates.
- Pull unrelated rules into the same place.
- Hinder parallel development across teams or services.
- Cause changes in one area to impact all others.

Split by invariants and ownership. Use IDs, domain events, or application workflows to coordinate independent aggregates.

### 7.3. Undersized aggregates

Turning every field or table into its own aggregate also causes problems:

- One business action requires multiple loads and saves.
- Invariants get split and become hard to protect.
- Unnecessary transactions or events proliferate.
- Application services must orchestrate excessive fine-grained details.

Good boundaries keep things that must change together close, while allowing independent parts to evolve separately.

### 7.4. Transactions are not the sole criterion

A database transaction can update multiple aggregates if the business requires it and the same database supports it. Yet if multiple aggregates routinely have to change together to protect a single invariant, reconsider the model. Conversely, not every change must share one transaction merely because it happens during one use case.

Choose consistency boundaries based on business commitments; then select the implementation mechanism—transactions, locking, events, or Sagas.

## 8. Relationships between Bounded Contexts

### 8.1. Do not share one model across every context

A term like `Customer` can carry different meanings:

- Sales cares about purchase history and customer tier.
- Billing cares about invoicing details and payment obligations.
- Support cares about support ticket history.

Contexts may share a `CustomerId` or certain reference fields without sharing the same `Customer` class or aggregate.

### 8.2. Use explicit contracts between contexts

Ordering can publish `OrderSubmitted` with order ID, buyer reference, finalized lines, and details needed by Inventory. Inventory does not need to receive the entire `Order` object graph.

Contracts should define:

- Event/command name.
- Subject identity.
- Required and optional fields.
- Units of measure, currency, and timezone.
- Schema version.
- Timestamp semantics.
- Retry and duplicate-handling policies.

### 8.3. Anti-Corruption Layer

When a context integrates with an external model having different terminology or semantics, an Anti-Corruption Layer translates that contract into the internal model.

For example, an external carrier system returns status codes `IN_TRANSIT`, `DELIVERED`, `EXCEPTION`. The Fulfillment Context can map these to appropriate internal statuses and domain terms.

Do not let vendor field names, enums, and semantics leak into the domain model simply for mapping convenience.

### 8.4. Reference by ID across boundaries

An aggregate normally holds only the ID of another aggregate rather than a direct object reference. This:

- Prevents loading graphs across boundaries.
- Clarifies ownership.
- Reduces lifecycle coupling.
- Makes changing persistence or service boundaries easier.

If data from another context is needed, use a read model, local projection, or appropriate contract/API. Never query another context's database directly.

## 9. Designing modules and packages around concepts

### 9.1. Group code by business capability

Instead of putting all Entities into a global package:

~~~text
domain/
  entities/
  valueobjects/
  services/
  repositories/
~~~

Group by concept or subdomain:

~~~text
ordering/
  order/
    Order.java
    OrderLine.java
    OrderStatus.java
    OrderRepository.java
  pricing/
    PriceVersion.java
    Money.java
    PricingPolicy.java
  fulfillment/
    Shipment.java
    ShipmentStatus.java
~~~

Exact layout depends on the module and bounded context. What matters is that code belonging to a concept is easy to find together while dependencies between modules point in clear directions.

### 9.2. Keep dependency direction intentional

The domain model should not depend on controllers, ORM repository implementations, HTTP clients, or message brokers.

A common dependency direction:

~~~mermaid
flowchart TD
    A["Inbound Adapter: REST / Message"] --> B["Application Use Case"]
    B --> C["Domain Model"]
    B --> D["Ports"]
    E["Infrastructure Adapters: JPA / Broker / HTTP"] --> D
~~~

The application layer orchestrates use cases. The domain model expresses rules. Infrastructure implements ports for storage or external communication.

### 9.3. Repositories per aggregate root

Repositories typically provide loading and saving for aggregate roots. There is no need to create a repository for every Value Object or child table if it lacks an independent lifecycle.

For example, `OrderLine` is accessed through `OrderRepository` if it belongs to the `Order` aggregate. An independent `Payment` aggregate can have its own `PaymentRepository`.

### 9.4. Do not let ORM mapping dictate the model

JPA may require fields, constructors, or annotations for mapping. Those technical requirements should not dictate business concepts.

You can use separate persistence entities and mappers if the domain model needs high independence. For simpler systems, sharing classes may be fine if mapping does not distort domain behavior. Base the choice on complexity and rate of change rather than rigid dogma.

## 10. Separating policies and varying rules

### 10.1. Avoid accumulating conditional branches

A shipping fee calculation method can gradually devolve into:

~~~java
if (customer.isVip() && order.total() > threshold) {
    // Free shipping.
} else if (order.isInternational() && order.weight() > limit) {
    // Special surcharge.
} else if (campaignEnabled && ...) {
    // Promotional rule.
}
~~~

If rules belong to different policies and change independently, extract them into named policies.

### 10.2. Strategy for algorithmic variants

~~~java
public interface ShippingFeePolicy {
    Money calculate(ShippingRequest request);
}

public final class DomesticShippingFeePolicy
        implements ShippingFeePolicy {
    @Override
    public Money calculate(ShippingRequest request) {
        // Domestic shipping fee rules.
        return request.baseFee();
    }
}
~~~

Strategy works well when multiple algorithms implement a single contract. Do not create an interface for a method with no real variants or substitution need.

### 10.3. Specification for composable conditions

~~~java
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);
}
~~~

Specifications can be combined with AND, OR, or NOT when the business needs composability. If callers need an explanation when a condition fails, return an evaluation result with reason codes instead of a bare boolean.

### 10.4. Avoid passing an ambiguous bag of parameters

Do not use `Map<String, Object>` or a giant request object full of nullable fields to represent every policy variant. Define explicit input types per use case, or use sealed types when cases differ structurally.

## 11. Making valid states easy to represent

### 11.1. Avoid boolean soup

Multiple independent booleans create many combinations, most of which are invalid.

For instance, four booleans yield 16 combinations. If the domain permits only 5 valid states, the rest must be ruled out.

Instead, use an enum, sealed interface, or state machine so only valid states can be represented.

### 11.2. Use dedicated types for required preconditions

If a behavior can run only after a valid address exists, you can introduce a type representing a validated address or use state-transition methods enforcing the precondition before transitioning.

Do not create a new type for every field; do so only when it meaningfully eliminates an invalid state.

### 11.3. Distinguish unknown, not applicable, and absent

A bare `null` fails to explain why data is missing. Depending on semantics, you can use:

- `Optional<T>` for query results that might not exist.
- An explicit state such as `NotApplicable`.
- A sealed result for `Known`, `Unknown`, and `NotProvided`.
- A behavior requiring data completion prior to transitioning state.

Do not use `Optional` as the default field type for every Entity attribute. It fits better at API boundaries or query returns; the domain model should express the domain meaning of missing data explicitly.

## 12. Step-by-step refactoring example

Suppose an existing `Order` class contains:

- Customer name and address.
- Order lines.
- Payment status.
- Shipment status.
- Booleans controlling promotions and delivery.
- A long `calculateTotal()` method.

You can refactor in small increments.

### Step 1: Name the values

Replace `BigDecimal total` with `Money`, `int quantity` with `Quantity`, and status strings with enums or dedicated types. This clarifies units and invariants.

### Step 2: Extract Value Objects

Create `ShippingAddress`, `BillingAddress`, `Money`, `Quantity`, and `PriceSnapshot`. Move validation into appropriate constructors or factories.

### Step 3: Extract Entities with separate identity and lifecycle

If `Payment` has multiple attempts, states, and its own reconciliation, create a `Payment` aggregate. If `Shipment` has multiple deliveries and tracking history, create a `Shipment` aggregate.

### Step 4: Define the Aggregate Root

`Order` manages `OrderLine` items and `submit`/`cancel` rules. `Payment` and `Shipment` are accessed through their own repositories or IDs.

### Step 5: Extract varying rules

Turn pricing or shipping logic into `PricingPolicy`/`ShippingFeePolicy` when they carry independent rules or variants.

### Step 6: Define relationships

State explicitly:

- `Order` has 0..n `OrderLine` when Draft, at least 1 when Submitted.
- `Order` holds `CustomerId` without owning `Customer`'s lifecycle.
- `Order` keeps a `ShippingAddress` snapshot after confirmation.
- `Payment` references `OrderId`.
- `Shipment` references `OrderId` and is owned by the Fulfillment Context.

### Step 7: Separate cross-boundary workflows

The Application Service orchestrates order submission, persists state, and publishes events. Inventory, Payment, and Fulfillment process within their own contexts. If reliability between database and broker is needed, use an Outbox.

### Step 8: Protect behavior with tests

Write tests for `Order`'s invariants before splitting. After refactoring, preserve promised behaviors and add tests for the new boundaries.

~~~mermaid
flowchart TD
    A["Large Order, many responsibilities"] --> B["Identify concepts and invariants"]
    B --> C["Extract Value Objects"]
    C --> D["Extract Entities with separate lifecycles"]
    D --> E["Define Aggregate Boundaries"]
    E --> F["Define relationships and contracts"]
    F --> G["Extract varying policies / workflows"]
    G --> H["Test and deploy incrementally"]
~~~

Everything does not need to happen at once. Refactoring in verifiable slices reduces risk and keeps continuous delivery intact.

## 13. Clarifying relationships in APIs and persistence

### 13.1. APIs should not accidentally expose object graphs

Returning an Entity directly can couple the API to:

- Internal domain structure.
- ORM lazy loading and proxies.
- Circular references.
- Fields not meant for consumers.
- Persistence mapping changes.

Design DTOs around each use case's needs. DTOs can hold ID references, summaries, or snapshots rather than entire connected object graphs.

### 13.2. Distinguish commands and queries

Commands express intent to mutate:

- `SubmitOrder`.
- `ChangeShippingAddress`.
- `CancelOrder`.

Queries retrieve data:

- `GetOrderDetails`.
- `ListOrders`.
- `FindApplicablePrice`.

Commands should invoke domain behavior to enforce invariants. Queries can use screen-optimized projections without loading entire aggregates.

### 13.3. Relationship mapping does not replace ownership

JPA `OneToMany`, `ManyToOne`, or cascade settings only describe persistence mapping and storage behavior. They do not automatically determine:

- Who owns the business rule.
- Who is permitted to mutate.
- Whether cascading deletion should occur.
- Whether two objects share an aggregate.
- Whether they can be updated independently.

Configure `cascade remove` only when the child object's lifecycle truly depends on the parent under business retention rules.

### 13.4. Use ID references to avoid bloated graphs

If an `Order` needs to know `CustomerId`, storing the ID is usually sufficient. When displaying the customer's name, an application query can fetch `CustomerSummary` via a port or read model.

Do not load `Customer` along with every `Order`, `Payment`, and `Shipment` just to render one detail page. Fetch plans and DTOs should serve concrete use cases.

## 14. Modularizing without overengineering

### 14.1. A new class must solve a real problem

Creating a class merely to forward a call without adding semantics, invariants, or a variation point makes code harder to navigate.

Before splitting, verify:

- Does the new concept's name appear in the domain language?
- Does it have its own responsibility or reason to change?
- Does it protect an invariant of its own?
- Can it be tested independently in a meaningful way?
- Does it reduce coupling or merely shift coupling onto another interface?

### 14.2. Avoid unnecessary micro-classes and interfaces

You do not need an interface for every class, a factory for every constructor, or a service for every action. Introduce abstractions when there are genuine boundaries, variants, external dependencies, or substitution needs.

A small Value Object can be a record. An Entity behavior can be a direct method. A port is useful when domain/application code needs isolation from infrastructure implementations.

### 14.3. Avoid an overly broad shared kernel

A `common` or `shared` package holding every context's data types easily becomes a source of dependency cycles and cascading edits.

Share only genuinely stable concepts that carry identical semantics. If two contexts use the same word with different semantics, keep separate models and translate across contracts.

### 14.4. Decompose along axes of change

Parts commonly change due to:

- Legal or regulatory policy.
- Pricing rules.
- Integration providers.
- Operational workflows.
- Communication channels.
- Storage or query patterns.

If parts change for different reasons, give them appropriate boundaries. Yet do not split a rule solely on vague speculation that it might change someday.

## 15. Signs a model has clear relationships

A newcomer reading the code can answer:

- Which business concept does this object represent?
- What is its identity?
- Which objects does it own?
- Which objects are merely referenced?
- Which states are valid?
- Which behaviors transition state?
- Which invariants are protected here?
- Which rules belong to another policy or service?
- Does a change require a synchronous transaction or an asynchronous event?
- Upon deletion, expiration, or version change, how are relationships handled?

If the answers exist only in the author's head or an external document, the model does not yet express them clearly enough.

## 16. Common mistakes

**Splitting classes by field count.** A small class does not guarantee high cohesion. Split by concept, invariants, lifecycle, and ownership.

**Creating a God Object.** One object managing too many workflows makes changes ripple widely. Separate concepts with independent lifecycles and rules.

**Making every table an aggregate.** Aggregate boundaries depend on invariants, not table counts or foreign keys.

**Stuffing every related object into one aggregate.** Association does not equal ownership. Use ID references when objects have independent lifecycles.

**Merely wrapping fields in classes.** Wrappers add no value without clear semantics, invariants, or behaviors.

**Using booleans for multi-state lifecycles.** Independent flags create contradictory combinations. Use meaningful states and valid transitions.

**Letting controllers enforce invariants.** Controllers are adapters. Domain behavior must protect state whether invoked from an API, job, or message consumer.

**Moving all logic into Domain Services.** Services are not dumping grounds for misplaced logic. Place behavior on Entities or Value Objects when it belongs to those concepts.

**Sharing Entities across Bounded Contexts.** Contexts can reference the same identity while preserving distinct models and languages.

**Letting ORM cascades dictate lifecycles.** Persistence mappings do not replace domain ownership rules.

**Creating interfaces and factories everywhere.** Unmotivated abstractions add indirection. Create them only when boundaries or variations require them.

**Splitting modules while keeping cyclic dependencies.** New packages provide no benefit if modules still call back and forth arbitrarily. Define clear dependency directions and contracts.

## 17. Model decomposition process

1. Gather terms and behaviors from domain experts.
2. Identify concepts, identities, values, and lifecycles.
3. List invariants and where they must be enforced.
4. Group objects that must change together.
5. Extract Value Objects to encapsulate values and rules.
6. Extract Entities when independent identity and lifecycle exist.
7. Define Aggregate Roots and consistency boundaries.
8. Clarify cardinality, optionality, ownership, direction, and deletion semantics.
9. Use ID references across aggregates or Bounded Contexts where appropriate.
10. Extract policies, specifications, or domain services for rules with distinct responsibilities.
11. Define commands, queries, and integration contracts.
12. Organize modules/packages by concept and dependency direction.
13. Refactor slice by slice, preserving behavior with tests.
14. Re-evaluate when invariants, ownership, or business language evolve.

## 18. Model review checklist

**Concepts**

- Does every class/module have a name expressing a business concept?
- Are Entities and Value Objects distinguished by identity?
- Is terminology consistent with the Bounded Context's language?
- Does any object combine multiple reasons to change?

**Invariants and lifecycles**

- Where are critical invariants protected?
- Can invalid states be represented?
- Do state-changing behaviors have clear names?
- Does a child object's lifecycle truly depend on the parent?

**Relationships**

- Are cardinality and optionality clear?
- Are ownership and navigation direction explicit?
- Does the relationship use an object reference or an ID, and why?
- Are effective timestamps and snapshots preserved when needed?
- Do deletion/cascade behaviors align with business lifecycles?

**Boundaries and change**

- Do Aggregates protect the right consistency boundaries?
- Are any aggregates too large or too small?
- Do varying rules have dedicated policies when needed?
- Do Bounded Contexts maintain separate models?
- Do modules have clear dependency directions with no cycles?

**Testability**

- Can invariants be tested without booting the entire application?
- Can valid and invalid transitions be tested?
- Are there tests for mandatory, optional, and cardinality-bounded relationships?
- Are there tests for duplicate events or concurrent updates where relevant?
- Does refactoring preserve all committed behaviors?

Evolvable design does not come from breaking everything into the smallest possible classes. It comes from giving each concept clear responsibility and ownership, modeling relationships through explicit types and contracts, and enforcing invariants at the right boundaries. When a rule changes, the team can locate the exact component to modify and predict what else is affected.
