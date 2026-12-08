# Identifying Identity, Value, and Relationships Before Choosing Storage

## Why Understand Domain Concepts Before Designing Data?

When starting a system, development teams immediately spot many nouns: customer, order, product, address, monetary amount, order line, and payment method. It is very tempting to turn these nouns directly into tables, columns, or data classes right away. Yet among those nouns, some concepts must be tracked throughout a lifecycle, some merely describe a value, and some only make sense in relationship to another concept.

Domain-Driven Design (DDD) asks teams to understand business meaning before picking technical representations. A good domain model answers questions like: what makes an order still the same order after multiple changes? Are two identical addresses the same object? Can one order belong to multiple customers? Who is allowed to change a finalized price? These questions concern identity, value, lifecycle, rules, and relationships. They govern how the model behaves, not just how data is stored.

In DDD, three foundational building blocks express those answers: **Entity**, **Value Object**, and **Association**. Recognizing these three accurately helps the team build a model that reflects the business, protects rules, and lays the groundwork for defining aggregates and persistence boundaries later.

After this lesson, learners will be able to:

- Distinguish entities from value objects based on identity, continuity, and business meaning.
- Identify which attributes establish identity and which merely describe values.
- Describe relationships using roles, cardinality, optionality, ownership, and lifecycle.
- Identify invariants that must be protected when the model changes.
- Avoid letting database schemas or ORM mappings dictate the domain model upfront.

## Start from the Meaning and Behavior of Concepts

A noun appearing in requirements does not automatically become an entity or a value object. Place it in a concrete business situation and ask:

- Who or what does this concept represent in the business?
- Do users need to distinguish it from other objects that currently share the same attributes?
- Does it have its own lifecycle and get tracked across multiple changes?
- When its attributes change, does the business consider it the same object or a new value?
- Which rules or behaviors must it protect?
- Which concepts does it relate to, and what does that relationship mean?

Use real examples and the domain experts' language. For instance, if the delivery address changes, is the order still the same order? Yes. If a customer identifier changes, is that a new customer or just an information update? The answer depends on domain rules, and must be confirmed before designing.

## Entity: Concepts with Identity and Continuity

An **Entity** is a domain object distinguished primarily by its identity rather than solely by its set of attributes at a point in time. An entity can change its name, address, status, or other attributes while remaining the same entity.

For example, an order can move from awaiting confirmation to confirmed, shipped, or cancelled. Its delivery address and status may change per business rules, yet the order is still recognized as that exact order through its stable identity.

### Identity Is Not the Whole Set of Attributes

Suppose two customers share the same name, birth date, and address. If the business needs to distinguish these two people, they are two distinct entities even though their descriptive attributes match. Conversely, a customer who changes address remains the same customer if their identity does not change under domain rules.

Identity is typically represented by a stable identifier such as `CustomerId` or `OrderId`. Identifiers can be system-generated or originate from the business—for example, a case code issued by an organization. Do not assume domain identity must be an auto-incrementing database primary key. A physical primary key is a storage choice; domain identity is how the business distinguishes an entity.

An entity typically exhibits these characteristics:

- Has an identifier distinguishing it from other entities within the model scope.
- Maintains continuity over time even as attributes change.
- Has a lifecycle or state that needs tracking.
- May have behaviors that change state according to business rules.
- Has validity conditions that must be protected.

Not every entity needs complex behavior. What matters is that its identity and lifecycle are meaningful to the domain.

### Comparing Entities by Identity

For entities, two references carrying the same identifier denote the same entity within the model's scope, even if loaded at different times or holding slightly different attributes due to updates. Two entities with the same name or attributes do not thereby become one.

Examples:

| Entity | Identity | Attributes That Can Change |
|---|---|---|
| Customer | `CustomerId` | Display name, contact address, account status |
| Order | `OrderId` | Status, delivery address, policy-permitted notes |
| Catalog product | `ProductId` or domain product code | Name, description, commercial status |
| Account | `AccountId` | Balance, status, transaction limits |

An identifier must remain stable across the lifecycle expected by the business. A code might change under policy, yet if it serves as the sole identifier for tracking history, changing it must follow explicit rules. Never pick an attribute as an identifier merely because it happens to be unique in sample data.

### Entity Behavior and Validity

An entity should not be just a bag of attributes that any component can mutate freely. Place behaviors related to domain rules close to the object responsible for protecting them.

For example, an order can be confirmed only when it has at least one order line and satisfies business conditions. Rather than allowing any caller to assign `status = CONFIRMED`, the model can expose a `confirm()` behavior and check preconditions itself before transitioning state.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class Order {
    private final OrderId id;
    private OrderStatus status;
    private final List<OrderLine> lines;

    public Order(OrderId id) {
        this.id = Objects.requireNonNull(id, "id");
        this.status = OrderStatus.DRAFT;
        this.lines = new ArrayList<>();
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Order is not a draft");
        }
        if (lines.isEmpty()) {
            throw new IllegalStateException("An order needs at least one line");
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

This is a condensed example to show where rules belong. A real model also needs constructors or factories guaranteeing valid initial state, safe collection handling, domain error handling, and clearly defined confirmation conditions. `IllegalStateException` here simply keeps the snippet concise; real applications may use dedicated domain error types.

### When Does a Concept Not Need to Be an Entity?

Do not make a concept an entity simply because a noun has multiple attributes or is stored as a database record. If the concept has no distinct business identity, needs no continuous tracking, and is cared about only through its values, it fits better as a Value Object.

For example, a delivery coordinate may just be a latitude/longitude pair. If two coordinates are equal, the business treats them as the same value; there is no need to invent a `CoordinateId` to distinguish them.

## Value Object: Concepts Defined by Their Values

A **Value Object** is a domain object without a distinct identity; it is described and compared by its constituent values. Two value objects with the same values under domain comparison rules are considered equivalent, even if created at different times or in different memory locations.

Examples:

- `Money` consisting of amount and currency.
- `Address` consisting of address components meaningful to the business.
- `DateRange` consisting of start date and end date.
- `Percentage` or `DiscountRate` representing a valid rate.
- `Dimensions` consisting of length, width, and height in a specified unit.

If a customer's address changes, the model can replace the old address value object with a new one. There is no need to assign a separate identity to each address version unless the business needs to track address history as an independent lifecycle concept.

### Key Characteristics of Value Objects

**Defined by value.** Comparison relies on components meaningful to the domain. Two `Money` objects with the same amount but different currencies are not equal. Two date ranges with the same start date but different end dates are not equal.

**Prefer immutability.** Once created, a value object's attributes are not modified in place. When a change is needed, create a new value and replace the old one. This prevents unintended mutations of shared state and makes rules easier to reason about.

**Self-validating.** A value object should enforce its own validity conditions upon creation. For example, `DateRange` must ensure the end date is not earlier than the start date if single-day ranges are permitted; `Money` needs a valid currency and precision rules.

**Can contain behavior.** A value object is not just a data structure. `Money` can provide addition, subtraction, or multiplication by a rate while verifying matching currencies and rounding rules. `DateRange` can test overlap or date containment.

### Value Object Example: Money

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        amount = amount.stripTrailingZeros();
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currencies must match");
        }
        return new Money(amount.add(other.amount), currency);
    }
}
```

In Java, a `record` provides a value-based representation with a constructor, accessors, and `equals`/`hashCode` based on its components. Normalizing `BigDecimal` in this example prevents representations like `10.0` and `10.00` from differing by scale during `equals` checks. Rounding rules, decimal places, and amount limits must still be determined by the business and currency; there is no single universal rounding policy across all domains.

This example also does not forbid negative amounts, since some domains require representing adjustments or negative entries. If a specific concept such as `PaymentAmount` must not be negative, express that rule in that value object or the behavior owning it according to business policy.

### Value Object Example: Address

```java
import java.util.Objects;

public record Address(
    String street,
    String district,
    String city,
    String postalCode,
    String countryCode
) {
    public Address {
        street = requireText(street, "street");
        district = requireText(district, "district");
        city = requireText(city, "city");
        postalCode = requireText(postalCode, "postalCode");
        countryCode = requireText(countryCode, "countryCode");
    }

    private static String requireText(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value.trim();
    }
}
```

This is a simple representation. A system operating across multiple countries may require varying rules for postal codes, provinces/states, street numbers, or address formats. Do not impose a fixed set of fields across all regions unless the business requires it.

### A Value Object Is Not a DTO

A DTO (Data Transfer Object) transports data across a technical boundary, such as an API request/response or a message. A Value Object is a domain model concept carrying business meaning and rules. A DTO might hold the same fields as a value object without automatically becoming one. Conversely, a value object can be mapped to a DTO when exchanged across an API.

Likewise, a value object does not have to be stored in a separate table. It can be stored as columns in the owning table, an embedded structure, a specialized column type, or computed when needed. Storage choices do not alter its domain nature.

## Distinguishing Entities from Value Objects

Focus on how the business identifies and tracks the concept—not on class size, attribute count, or how an ORM maps it.

| Criterion | Entity | Value Object |
|---|---|---|
| Identification | By stable identity | By all meaningful constituent values |
| Comparison | Two references with the same ID are the same entity | Two values equivalent under comparison rules are equal |
| Attribute changes | Can change while remaining the same entity | Typically create a new value to replace the old one |
| Lifecycle | Has a lifecycle needing tracking | Usually has no independent lifecycle |
| Examples | Order, account, CRM customer | Money, address, date range, percentage |
| Core question | “Who/what is this over time?” | “What does this value mean and is it valid?” |

A helpful test is changing individual attributes in a realistic scenario. If changing the shipping address leaves the order as the same order, `Order` has entity characteristics. If changing one component of an address yields a new address value, `Address` fits a value object.

However, classification depends on context. A shipping address inside an order can be a value object captured at order placement time. In a delivery-location management system, a location may have its own identifier, history, and verification workflow; in that context, the location concept may be an entity. The same word does not have to take the same modeling form in every bounded context.

## Association: Modeling Business-Meaningful Relationships

Entities and value objects rarely exist in isolation. They relate to one another: an order belongs to a customer, an order has order lines, an account belongs to an account holder, or an appointment is booked for a service. **Association** describes meaningful connections between concepts in the model.

Do not view a domain relationship as merely a foreign key. A foreign key is how a relational database enforces referential integrity; an association must also express roles, business meaning, cardinality, optionality, lifecycle, and change rules.

### Six Questions to Describe a Relationship

1. **Roles:** In what roles do the two sides relate? For example, `Order` is placed by `Customer`, or `Order` contains `OrderLine`.
2. **Cardinality:** How many objects on the other side can one object connect to? One-to-one, one-to-many, or many-to-many?
3. **Optionality:** Is the relationship mandatory immediately when creating the object? Can a draft order exist without a shipping address yet?
4. **Ownership and lifecycle:** Which object is responsible for creating, modifying, or ending the relationship? If an order is cancelled, do order lines exist independently?
5. **Traversal direction:** From which side to which side does the business need to navigate? Is bidirectional navigation genuinely needed, or is unidirectional enough?
6. **Rules and consistency:** Which invariants does the relationship impose? Are there count limits, uniqueness constraints, or status conditions?

For example, “a customer has many orders” and “an order belongs to a customer” may describe the same relationship from opposite ends. That does not mean the model must maintain two bidirectional collections in memory. Traversal direction should serve actual behaviors and rules.

### Cardinality and Optionality

Common forms:

| Relationship | Meaning | Example |
|---|---|---|
| 1–1 | Each object on one side relates to exactly one object on the other | A primary identity profile belongs to one account, if domain rules enforce it |
| 0..1–1 | One side may not yet have a related object | A draft order may not yet have a shipping address assigned |
| 1–N | One object relates to multiple objects on the other side | An order has one or more order lines |
| N–N | Multiple objects on each side can relate to multiple on the other | Employees participate in many projects and a project has many employees |

Notation like `0..1`, `1`, `0..*`, and `1..*` expresses minimum and maximum bounds clearly. Never write “one-to-many” while omitting whether zero related objects are permitted. Minimum bounds are often critical business rules.

Many-to-many relationships may require an intermediate domain concept when the relationship itself has attributes or a lifecycle. For example, an employee participating in a project may have a role, start date, end date, and allocation percentage. Then `ProjectAssignment` may be an entity or value object depending on whether the business needs an identity and separate tracking for that assignment.

### Relationship Does Not Mean Ownership

One object referencing another does not mean it owns the other's lifecycle. An order may reference the customer who placed it, yet cancelling the order does not delete the customer. Conversely, order lines usually share the order's lifecycle: if a line is removed before confirmation, it no longer holds independent meaning.

Distinguish among:

- **Referential link:** knowing about or needing access to another concept.
- **Lifecycle ownership:** responsibility for creating, modifying, and ending the related object.
- **Rule ownership:** responsibility for protecting validity rules involving the relationship.

These three responsibilities can belong to the same object, though not always.

### Unidirectional vs. Bidirectional Relationships

Create bidirectional navigation only when the business or model behaviors truly need it. If `Order` needs `CustomerId` to identify who placed it, `Customer` does not necessarily need to hold a list of all orders in memory. That list can be queried via a repository or read model when needed.

Bidirectional relationships increase the state that must stay synchronized. If one side is added to a collection without updating the other, the model can fall into an inconsistent state. Prefer giving one side responsibility for controlling the relationship and exposing explicit behaviors to change it.

## Aggregate and Consistency Boundaries of Relationships

When multiple entities and value objects must be protected by one set of consistent rules, DDD uses the **Aggregate** concept. An Aggregate is a consistency boundary; external callers access it through the **Aggregate Root**. The root protects invariants across the whole aggregate.

For example, `Order` can be an aggregate root containing `OrderLine`s and value objects like `Money` or `Address`. External code asks `Order` to add lines, change addresses, or confirm the order via the root's behaviors. This guarantees that rules such as “a confirmed order cannot have lines arbitrarily edited” are enforced in one place.

```mermaid
classDiagram
    class Order {
      +OrderId id
      +OrderStatus status
      +confirm()
      +changeShippingAddress(Address)
    }
    class OrderLine {
      +OrderLineId id
      +ProductId productId
      +Quantity quantity
      +Money unitPrice
    }
    class Address {
      +street
      +city
      +countryCode
    }
    class Money {
      +amount
      +currency
    }
    Order "1" *-- "0..*" OrderLine : contains
    Order "1" *-- "0..1" Address : shipping address
    OrderLine "1" --> "1" Money : unit price
```

This diagram is an illustrative model. It assumes `OrderLine` is a child entity with an identity inside this aggregate. A draft order may not yet have lines or an address; `confirm()` checks that the order contains at least one line before confirming. Conditions that vary by state should be expressed through domain behaviors and rules rather than relying purely on static diagram cardinality.

### When Should Two Entities Live in the Same Aggregate?

Ask whether a business rule requires both objects to change within the same consistent transaction. If yes, they may belong in the same aggregate. If two objects have independent lifecycles, ownership, and change rules, placing them together can bloat the aggregate and create unnecessary coupling.

Do not bundle entities into one aggregate merely because they appear together on the same screen or are saved in a single request. Nor should you split aggregates merely because they live in different database tables. Boundaries must come from business invariants and consistency needs.

### Referencing Across Aggregates

One aggregate typically references another aggregate by the target aggregate root's identifier rather than holding the full object graph. For instance, `Order` can hold `CustomerId` to know who placed it, while `Customer` remains a separate aggregate. This helps each aggregate protect its own invariants and prevents one operation from accidentally reaching deep into another model.

When a business workflow spans multiple aggregates, the team can use application services, domain events, or appropriate business processes to coordinate. Avoid stuffing everything into one large transaction just to update multiple objects simultaneously. Clarify the exact level of consistency the business requires.

## End-to-End Example: Order, Customer, and Product

Suppose an online store allows customers to order products for delivery to an address. An initial model might include:

| Concept | Suggested Classification | Reason |
|---|---|---|
| `Customer` | Entity in customer management context | Has identity and a profile evolving over time |
| `Order` | Entity and likely aggregate root | Has order ID, status, and its own lifecycle |
| `Product` | Entity in catalog context | Has product identity and commercial status |
| `Money` | Value Object | Meaning depends on amount and currency |
| `Address` | Value Object inside an order | Captured as shipping details at placement time |
| `Quantity` | Value Object | Value must obey valid quantity rules |
| `OrderLine` | Child entity or Value Object depending on rules | Depends on whether a line has independent identity and lifecycle |

This is a starting classification for discussion, not a rigid formula for every system.

### Why Can OrderLine Be Modeled in Two Ways?

If an order line is merely a descriptive part of an order—replaced as a whole when quantity or product changes and never referenced independently—it can be a value object. If the business needs to track an individual line across operations, assign a line ID, record per-line fulfillment status, or reference that line from another workflow, it may need identity and be modeled as an entity inside the `Order` aggregate.

The deciding factor is not whether the line has an `id` column in the database. An ORM may generate a surrogate key for a value object stored in a collection. Ask whether the business needs to distinguish and track that line as a distinct object.

### Price at Order Placement Time

A product's current price can change after a customer places an order. If an order must preserve the committed amount, the order line should store a `Money` value captured at placement time. Do not refetch the current price from `Product` and recalculate the total every time an order is read, unless business policy dictates live repricing.

This shows that the relationship between `OrderLine` and `Product` does not necessarily mean the order depends on the product's entire current state. The order can store `ProductId`, product description, and agreed price as a snapshot per domain rules. This protects transaction history.

### Conceptual Relationship Model

```mermaid
classDiagram
    class Customer {
      +CustomerId id
      +Name name
    }
    class Order {
      +OrderId id
      +CustomerId customerId
      +OrderStatus status
    }
    class Product {
      +ProductId id
      +ProductName name
    }
    class OrderLine {
      +ProductId productId
      +Quantity quantity
      +Money agreedPrice
    }
    Order "0..*" --> "1" Customer : placed by
    Order "1" *-- "0..*" OrderLine : contains
    OrderLine "0..*" --> "1" Product : refers to
```

The diagram expresses domain meaning for discussion. In aggregate design, `Order` may store only `CustomerId` and `ProductId`; it does not necessarily embed full `Customer` and `Product` entities inside itself. Descriptive details and prices required for order history can be captured as value objects or snapshot data according to policy.

## The Same Concept Can Have Different Forms Across Bounded Contexts

DDD does not require one global model for all parts of a system. A concept can be represented differently depending on context because purposes, rules, and lifecycles differ.

For example, in the CRM bounded context, `Customer` may be an entity with identity, interaction history, and relationship status. In the Order Management bounded context, an order may only need `CustomerId`, recipient name, and the address captured at order placement. In reporting, a `CustomerSummary` may be a read model or DTO containing only display fields.

Do not force these three representations into a single system-wide `Customer` class. Define each model's context, language, and responsibilities; communication between contexts is designed with appropriate contracts.

## Process for Identifying Identity, Value, and Relationships

### Step 1: Collect Terms from Real Scenarios

Pick a business workflow and record the concepts experts use. Collect real examples, statuses, and exceptions. Do not immediately turn the noun list into entities or tables.

### Step 2: Ask About Identity and Continuity

For each concept, ask whether the business needs to distinguish it over time. When attributes change, does the object remain itself? Is historical lookup or external referencing required? If yes, pick an appropriate identifier and confirm its uniqueness scope.

### Step 3: Find Descriptive Values

Identify concepts defined by a group of values that need no separate identity. Document validity conditions, comparison rules, operations, and immutability. Group business-meaningful values into value objects rather than passing loose primitives around.

### Step 4: Describe Relationships

For each pair of concepts, name the relationship in business language. Determine both sides' roles, cardinality, optionality, ownership, lifecycle, traversal direction, and related rules. Test by describing one normal case and one edge case.

### Step 5: Define Invariants and Consistency Boundaries

Ask which conditions must always remain true after every business action. Identify which entity or aggregate root is responsible for protecting each condition. If a rule requires multiple objects to change together atomically, consider whether they belong in the same aggregate or require a coordinating process.

### Step 6: Validate the Model with Examples and Counterexamples

Test scenarios such as changing an address, cancelling an order, changing prices, removing a line, merging customer profiles, or switching currencies. Does the model express the business-correct result? If external callers must mutate multiple attributes directly, behaviors or responsibilities may be misplaced.

### Step 7: Only Then Choose Storage

Once the model and boundaries are clear, decide how to map entities, value objects, and relationships to a database or store. Consider query needs, consistency, performance, history, integration, and operations. One entity does not have to map to one table; one value object does not require a separate table; one association does not have to be an eagerly loaded collection.

## Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating every noun as an entity | Model gets cluttered with unnecessary objects and identities | Ask whether the concept must be distinguished over time |
| Using all attributes to identify an entity | Changing a name or address breaks identity | Use a stable identifier per domain rules |
| Using database keys as domain identity | Model becomes coupled to storage technology | Distinguish domain identity from physical keys |
| Treating value objects as DTOs or pure data structs | Validation rules and behavior leak elsewhere | Put validation, equality, and value behaviors inside the value object |
| Allowing in-place mutation of value objects | Shared state becomes hard to control | Prefer immutability and replace with a new value |
| Making every relationship bidirectional | Bloated object graphs hard to keep synchronized | Keep only traversal directions needed for domain behavior |
| Confusing reference with lifecycle ownership | Deleting or modifying one object wrongly affects another | Clarify roles, ownership, and lifecycle |
| Grouping entities into one aggregate because they share a screen | Huge aggregates, contention, and tight coupling | Draw boundaries around business invariants and consistency |
| Designing the model from tables or an ORM first | Data schemas dictate business language and rules | Discover concepts and behaviors first; map persistence afterward |

## Initial Model Review Checklist

Before moving the model into storage design, check:

- [ ] Every entity has a clear business reason to exist as an object with identity.
- [ ] Entity identifiers are stable and their uniqueness scope is defined.
- [ ] Value objects compare by meaningful values and have clear validity rules.
- [ ] Value objects prefer immutability and are not turned into entities merely because they are stored separately.
- [ ] Every relationship has a clear name and roles in the domain language.
- [ ] Cardinality and optionality are verified with real scenarios.
- [ ] Ownership and lifecycles of related objects are clearly distinguished.
- [ ] Unidirectional or bidirectional navigation is justified by domain behavior.
- [ ] Invariants and consistency boundaries have been identified.
- [ ] Aggregate boundaries were not chosen purely from table structures or UI layouts.
- [ ] The model has been tested with examples, exceptions, and counterexamples.
- [ ] Storage decisions are made after domain meaning is clear.

## Conclusion

Identifying identity, value, and relationships is an essential step in turning business understanding into a meaningful domain model. Entities track objects with identity and continuity; Value Objects express values defined by their components and rules; Associations describe how concepts connect, own, and collaborate. Once the model clarifies lifecycles, invariants, and consistency boundaries, the team has a solid foundation for defining aggregates and selecting appropriate storage mechanisms.
