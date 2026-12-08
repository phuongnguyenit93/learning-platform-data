# Contrasting a Deep Model with Simply Adding More Technical Layers

In Domain-Driven Design (DDD), a Deep Domain Model expresses key business concepts, decisions, and rules in clear language. The model helps the development team and domain experts share an understanding of why an action is allowed, which states are valid, and what must happen when conditions change.

A system with many layers—such as Controller, Application Service, Repository, ORM, Adapter, and Database—does not automatically have a deep domain model. Those layers organize technical responsibilities: receiving requests, orchestration, data access, communication, and deployment. They are useful in many architectures, yet the number of layers does not measure how much business understanding has been captured in the model.

Conversely, a model can be relatively small yet deep if it names concepts accurately, keeps invariants in the right places, and makes complex rules easy to express. This lesson contrasts those two dimensions, shows how to discover a model through conversations with experts, and uses an ordering/discount example to recognize the difference.

## 1. What Is a Deep Model?

A domain model is how a development team represents part of business reality to solve a specific set of problems. It is neither a complete replica of the real world nor merely a class diagram. A useful model selects the concepts, relationships, states, and rules that matter for the bounded context at hand.

A model is considered deep when it expresses core logic rather than merely holding data. Readers can look at object names and behaviors to understand critical business decisions. Rules that previously lived scattered across notes, `if` statements, controllers, or generic services are consolidated into named concepts with clear owners.

For example, instead of having only a `status` field and a service mutating that value, the model can express behaviors:

- **`place()`**: place an order after checking required conditions.
- **`confirm()`**: confirm an order when confirmation criteria are met.
- **`cancel()`**: cancel an order if it is still in a cancellable stage.
- **`calculateDiscount()`**: compute discount according to applicable policies and conditions.
- **`reserveStock()`**: request stock reservation under authoritative inventory rules.

Method names alone do not make a model deep. What matters is that each behavior carries business meaning, enforces protected rules, and is not merely a disguised setter.

### 1.1. Depth Lies in Semantics and Rules

A deep model typically exhibits these traits:

1. **Precise language:** distinguishes concepts the business treats as different, even when they share the same data type.
2. **Meaningful behavior:** domain objects execute decisions within their responsibility.
3. **Explicit invariants:** invalid states are prevented where data and rules are owned.
4. **Explanatory abstractions:** a concept or policy unifies multiple cases sharing the same meaning.
5. **Proper boundaries:** each rule resides in the appropriate bounded context and Aggregate.
6. **Verifiable:** business examples and tests express conditions, outcomes, and exceptions.

### 1.2. A Deep Model Does Not Mean a Large Model

A deep model does not necessarily have many classes, interfaces, or patterns. Sometimes finding the right Value Object or Policy makes the model simpler by eliminating duplicated conditions.

Conversely, a model with hundreds of classes can remain shallow if those classes only hold getters/setters, data flows through layers of DTOs, and all decisions sit inside one generic service.

The goal is to increase expressiveness and rule protection, not component count.

## 2. Technical Layers Solve a Different Problem from a Deep Model

A layered architecture often follows a path like:

~~~mermaid
flowchart TD
    A[HTTP Controller] --> B[Application Service]
    B --> C[Repository Interface]
    C --> D[ORM / Persistence Adapter]
    D --> E[(Database)]
    B --> F[Domain Model]
~~~

Each layer addresses a legitimate concern:

- Controller translates HTTP protocols into use case calls.
- Application Service coordinates use case steps and transactions.
- Repository hides how Aggregates are loaded and saved.
- Adapter and ORM handle integration or persistence details.
- Domain Model expresses business concepts and rules.

Having these layers helps control dependencies and technical change. However, they do not by themselves answer questions like: which customers qualify for promotions, which orders are eligible for placement, which discounts can stack, or when an order can no longer be cancelled.

| Signal | Adding Technical Layers | Deep Domain Model |
|---|---|---|
| Primary question | How is code modularized and how do dependencies flow? | How does the business operate and make decisions? |
| Building blocks | Controller, Service, Repository, Adapter, Mapper | Entity, Value Object, Aggregate, Policy, Specification, Domain Event |
| Value | Isolates frameworks, protocols, databases, and orchestration | Expresses terms, behaviors, invariants, and rules |
| Sign of success | Infrastructure changes minimally affect other parts | Rule changes have clear owners and are testable |
| Risk of overuse | Too many abstractions and unnecessary pass-throughs | Overly complex model or premature abstraction |

These two dimensions complement each other. A system can have both a clean layered architecture and a deep domain model. It can also have few layers yet clear domain logic. Do not use "many layers" as sole proof that a system applies DDD.

## 3. How Does a Shallow Model Typically Manifest?

A shallow model usually stores data in plain classes while rules run in external services or scripts. That is not always wrong; for simple CRUD, it can be fitting. Problems arise when the business has rich states, policies, and exceptions, yet the model remains a data bag.

Example:

~~~java
public class OrderData {
    private String status;
    private BigDecimal subtotal;
    private BigDecimal discount;
    private BigDecimal total;

    // getters and setters
}

public class OrderService {
    public void place(OrderData order, CustomerData customer) {
        if (order.getStatus().equals("DRAFT")
                && order.getSubtotal().compareTo(BigDecimal.ZERO) > 0) {
            if (customer.getTier().equals("GOLD")) {
                order.setDiscount(order.getSubtotal()
                    .multiply(new BigDecimal("0.10")));
            }
            order.setTotal(order.getSubtotal().subtract(order.getDiscount()));
            order.setStatus("PLACED");
        }
    }
}
~~~

This code can run, yet several issues emerge as the business grows:

- Order placement rules and discount rules are mixed inside one service.
- Status is a string, allowing unsupported values to be assigned.
- It is unclear whether the discount applies to all Gold customers or also depends on date, sales channel, spend threshold, and promo codes.
- Another code path can alter `status` or `total` without passing through these rules.
- The service must know the internal data structure of `Order` and `Customer`.
- It is hard to name concepts like eligibility, stacking policy, or maximum discount cap.

As rules grow, the service gets longer, more branched, and harder to test. Moving the code into a new `OrderDomainService` class only changes the file location if the logic remains a conditional block devoid of clear domain language.

### 3.1. Anemic Domain Model

An Anemic Domain Model is an organization where Entities mostly hold data and accessors while business behavior lives outside. It can fit CRUD-heavy applications or domains with minimal rules. Yet in complex domains, it scatters state and rules.

Do not treat all logic in Application Services as wrong. An Application Service is appropriate for orchestration: starting transactions, loading Aggregates, calling behavior, saving, and publishing outcomes. Rules governing state validity should be protected inside meaningful Aggregates, Value Objects, Policies, or Domain Services.

## 4. Discovering Depth by Understanding Business Decisions

A deep model does not emerge merely by turning nouns in a spec into classes. It develops through discussing, testing, and refining domain understanding.

An effective conversation with domain experts should explore:

- What outcome is the user trying to achieve?
- Which decisions must they make?
- Which conditions cause a decision to be accepted or rejected?
- What exceptions exist and why?
- Do two seemingly synonymous words actually carry the same meaning?
- When state changes, who is permitted to perform the next action?
- Which event marks a fact that has occurred?
- Do rules vary across products, channels, regions, or customer types?

### 4.1. Start with Concrete Examples

Instead of asking "Does the system need a `Promotion` class?", ask:

- Can a customer apply two promotions on the same order?
- If both promotions are valid yet cannot stack, which one does the system pick?
- Is the discount calculated before or after shipping fees?
- When an order is cancelled, are loyalty points or used benefits refunded?
- Is pricing locked when added to the cart or when placing the order?
- Does an order awaiting payment retain its promotion?

The answers can reveal concepts such as `DiscountEligibility`, `PromotionStackingPolicy`, `PriceSnapshot`, or `OrderPlacement`. Create an abstraction only when it helps express a real rule.

### 4.2. Find Hidden Distinctions in Language

Experts may use closely related words with distinct meanings:

| Easily Conflated Terms | Clarifying Question |
|---|---|
| List price vs. selling price | Which price is displayed, and which calculates the total? |
| Discount vs. refund | How does a pre-payment reduction differ from a post-transaction payout? |
| Placed order vs. confirmed order | Which event or condition separates the two states? |
| Cancelled vs. rejected | Who initiates it and at which stage is the order? |
| Physical stock vs. available stock | Are reserved, damaged, or audit-held items subtracted? |
| Customer vs. delivery recipient | Can these two roles be two different people? |

If the model uses one `status` field or one `BigDecimal` type for all concepts, these distinctions easily vanish. A deep model encodes meaningful differences into types, names, and behaviors.

### 4.3. Use Event Storming and Example Mapping

Event Storming helps teams uncover domain events, commands, actors, policies, and open questions. Example Mapping clarifies a user story through concrete rules and examples.

Example order placement flow:

~~~mermaid
flowchart LR
    A[Customer requests placement] --> B{Order has valid lines?}
    B -->|No| C[Placement rejected]
    B -->|Yes| D[Calculate eligible discount]
    D --> E[OrderPlaced]
    E --> F[Reserve inventory]
    F --> G[Payment authorization]
    G --> H[OrderConfirmed]
~~~

The diagram is a starting point for discussion. The team must verify what happens when stock reservation fails, payment is declined, promotions expire, or prices change between cart addition and placement.

## 5. Ubiquitous Language Is the Foundation of a Deep Model

Ubiquitous Language is the shared language spoken by domain experts and the development team within a Bounded Context. It appears in conversations, documentation, class names, methods, events, APIs, and tests.

Ubiquitous Language is not a glossary decorating code. Each term needs a clear definition and examples so the team knows when it applies.

Examples in Ordering:

- **Draft Order:** an order currently being edited.
- **Placed Order:** an order submitted by the customer that passed placement checks.
- **Confirmed Order:** an order that satisfied confirmation policies.
- **Unit Price:** the price of one unit at the moment it is locked.
- **Discount Eligibility:** conditions for an order or customer to receive a benefit.
- **Discount Stacking:** rules governing whether multiple benefits can combine.

If Catalog also uses the word "Product" to mean catalog entries, Ordering can use `ProductSnapshot` to express product data captured at order time. One word can carry different meanings across contexts; do not force a global model unless the business requires it.

### 5.1. Bringing Language into Code

Names like `calculate()`, `process()`, and `handleData()` are too vague when they obscure behavior. Names like `placeOrder()`, `applyEligiblePromotion()`, and `releaseReservedStock()` state business intent.

Accurate names let readers predict what can change and where to find rules. If a method name cannot be explained in the expert's language, check whether the model reflects technical details instead of domain concepts.

### 5.2. Ubiquitous Language Is Scoped

Ubiquitous Language is defined per Bounded Context. "Customer" in Sales may be a prospective buyer; in Billing, it may be the legal payer; in Support, it may be the contact person. Use context maps and ACLs to translate between models during integration rather than forcing every context to share one class.

## 6. From Data to Domain Concepts

One way to spot a shallow model is looking at raw primitives and generic fields. A data type may be valid for storage yet fail to express rules.

| Shallow Representation | More Semantic Concept | Added Value |
|---|---|---|
| `String sku` | `Sku` | Normalizes and validates SKU format |
| `BigDecimal amount` | `Money` | Binds amount to currency and valid operations |
| `int quantity` | `Quantity` | Protects positive quantity and unit rules |
| `String status` | `OrderStatus` or state transitions | Constrains states and valid transitions |
| `LocalDate start/end` | `DateRange` | Protects date ranges and boundary calculations |
| `boolean eligible` | `DiscountEligibility` | Expresses reasons for eligibility/ineligibility |

Not every primitive needs wrapping in a class. If a value has no rules, no distinct semantics, and adds no clarity, keeping a simple type may be better. A Value Object helps when it protects a specific meaning or invariant.

## 7. End-to-End Example: Ordering Model with a Discount Policy

Suppose domain experts state the initial rules:

1. Only draft orders may add line items.
2. A SKU appears at most once per order; adding the same SKU again is rejected or must use a dedicated quantity-increase behavior.
3. Quantity must be greater than 0.
4. Only Gold customers meeting a minimum spend receive a 10% discount.
5. Discount cannot exceed subtotal.
6. Upon order placement, prices and discount are locked onto the order.
7. Placed orders cannot modify line items.

These rules produce named concepts: `Order`, `OrderLine`, `Sku`, `Quantity`, `Money`, `CustomerTier`, `DiscountPolicy`, and `OrderPlaced`.

### 7.1. Value Objects Expressing Constraints

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

record Sku(String value) {
    Sku {
        Objects.requireNonNull(value);
        value = value.trim();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("SKU cannot be empty");
        }
    }
}

record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
    }
}

record Money(BigDecimal amount, Currency currency) {
    Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        amount = amount.stripTrailingZeros();
    }

    static Money zero(Currency currency) {
        return new Money(BigDecimal.ZERO, currency);
    }

    Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    Money subtract(Money other) {
        requireSameCurrency(other);
        return new Money(amount.subtract(other.amount), currency);
    }

    Money multiply(BigDecimal factor) {
        int scale = Math.max(currency.getDefaultFractionDigits(), 0);
        BigDecimal result = amount.multiply(factor)
            .setScale(scale, RoundingMode.HALF_UP);
        return new Money(result, currency);
    }

    int compareTo(Money other) {
        requireSameCurrency(other);
        return amount.compareTo(other.amount);
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Cannot compute across different currencies");
        }
    }
}

record OrderLine(Sku sku, Quantity quantity, Money unitPrice) {
    OrderLine {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(quantity);
        Objects.requireNonNull(unitPrice);
        if (unitPrice.amount().signum() < 0) {
            throw new IllegalArgumentException("Unit price cannot be negative");
        }
    }

    Money lineTotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity.value()));
    }
}
~~~

These types do more than rename primitives. They place value rules where they belong: non-empty `SKU`, positive `Quantity`, `Money` disallowing mismatched currency arithmetic, and `OrderLine` disallowing negative unit prices.

Rounding rules in this example are illustrative. A real system must align precision, rounding mode, currency units, and rounding timing with the bounded context's financial policy.

### 7.2. Policy Expressing the Discount Rule

If a discount rule is a named business concept, model it as a Policy or Domain Service rather than duplicating an `if` block across use cases.

~~~java
import java.math.BigDecimal;

enum CustomerTier {
    REGULAR,
    SILVER,
    GOLD
}

interface DiscountPolicy {
    Money discountFor(CustomerTier tier, Money subtotal);
}

final class LoyaltyDiscountPolicy implements DiscountPolicy {
    private final Money goldMinimumSpend;

    LoyaltyDiscountPolicy(Money goldMinimumSpend) {
        this.goldMinimumSpend = goldMinimumSpend;
    }

    @Override
    public Money discountFor(CustomerTier tier, Money subtotal) {
        if (tier != CustomerTier.GOLD
                || subtotal.compareTo(goldMinimumSpend) < 0) {
            return Money.zero(subtotal.currency());
        }

        return subtotal.multiply(new BigDecimal("0.10"));
    }
}
~~~

The Policy has a clear name, inputs, and outcome. When the business changes, the team can directly discuss the Loyalty Discount Policy, minimum spend threshold, and discount rate. If promotional campaigns, coupon codes, or non-stacking rules arrive later, the model can expand based on confirmed requirements.

### 7.3. Aggregate Protecting State Transitions

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record OrderId(String value) {}

enum OrderStatus {
    DRAFT,
    PLACED
}

record OrderPlaced(
    OrderId orderId,
    Money subtotal,
    Money discount,
    Money total
) {}

final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
    }

    public void addLine(OrderLine line) {
        ensureDraft();
        Objects.requireNonNull(line);

        boolean duplicateSku = lines.stream()
            .anyMatch(existing -> existing.sku().equals(line.sku()));
        if (duplicateSku) {
            throw new IllegalArgumentException("SKU already exists in order");
        }
        lines.add(line);
    }

    public OrderPlaced place(
            CustomerTier tier,
            DiscountPolicy discountPolicy) {
        ensureDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("Cannot place an empty order");
        }

        Money subtotal = lines.stream()
            .map(OrderLine::lineTotal)
            .reduce(Money::add)
            .orElseThrow();

        Money discount = discountPolicy.discountFor(tier, subtotal);
        Money zero = Money.zero(subtotal.currency());
        if (discount.compareTo(zero) < 0
                || discount.compareTo(subtotal) > 0) {
            throw new IllegalStateException("Policy returned invalid discount");
        }

        Money total = subtotal.subtract(discount);
        status = OrderStatus.PLACED;
        return new OrderPlaced(id, subtotal, discount, total);
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    public OrderStatus status() {
        return status;
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be modified");
        }
    }
}
~~~

The Aggregate Root controls adding lines and placing the order. It does not expose a mutable collection to callers. When placing, it checks status, verifies non-empty lines, computes subtotal, calls the policy, validates the discount result, and only then transitions to `PLACED`.

The `OrderPlaced` event carries the locked values. The Application Service can save the Aggregate and publish the domain event after transaction commit. Repository and transaction implementations are omitted here because the focus is rule ownership.

### 7.4. The Application Layer Is Still Necessary

The Application Service does not disappear when the domain model is deep. It orchestrates the use case:

~~~java
public final class PlaceOrderHandler {
    private final OrderRepository orders;
    private final DiscountPolicy discountPolicy;
    private final UnitOfWork unitOfWork;

    public void handle(PlaceOrder command) {
        unitOfWork.inTransaction(() -> {
            Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));

            OrderPlaced event = order.place(
                command.customerTier(),
                discountPolicy
            );
            orders.save(order);
            unitOfWork.addDomainEvent(event);
        });
    }
}
~~~

The handler manages the transaction, loads the Aggregate, and saves the result. Rules for empty orders, duplicate SKUs, order status, and discount bounds remain protected inside the domain model. Technical layering and a deep model coexist, each solving its own class of problems.

## 8. From a Rule to an Explanatory Abstraction

A good abstraction unifies cases sharing the same meaning and makes code express rules. It is not merely an interface created for mocking.

For example, if several promotion types share conditions around effective dates, customer segments, order value, and discount caps, the model may need a `PromotionEligibility` concept. If multiple stacking policies exist, `DiscountStackingPolicy` can express priorities and combination rules.

However, do not create these classes immediately if the business currently has only one simple rule. Wait until the team confirms multiple cases truly share one concept.

### 8.1. Signs an Abstraction Has Value

- Domain experts can name it in conversation.
- It explains multiple related examples or rules.
- It removes semantic duplication, not just syntactically similar code.
- It has clear responsibility boundaries and input data.
- It enables making a business change in one intentional place.
- It lets tests describe rules rather than checking implementation details.

### 8.2. Signs of a Fake Abstraction

- Names like `Manager`, `Processor`, `Helper`, or `CommonService` convey no domain concept.
- An interface has a single implementation without representing a meaningful policy or port.
- A class forwards calls verbatim without adding semantics or boundaries.
- A base class holds shared hooks while subclasses do not share the same business rule.
- An abstraction is created just because "DDD needs lots of classes."

## 9. Roles of Entity, Value Object, Aggregate, Domain Service, and Policy

DDD building blocks help put responsibilities in the right places. They are not a mandatory checklist of classes for every module.

| Building Block | Question It Answers | When Appropriate |
|---|---|---|
| Entity | What identifies the object across changes? | Has identity and its own lifecycle |
| Value Object | Which components define and validate this value? | No identity needed; equality by value |
| Aggregate | Which states must be protected as one consistent unit? | Has invariants controlled through one root |
| Domain Service | Which business behavior does not naturally belong to a specific Entity/VO? | A meaningful domain decision with no natural single owner |
| Policy | Which rule or strategy determines the outcome? | A named policy that can vary by conditions |
| Specification | Does an object or situation satisfy a business criterion? | Reusable or composable criteria |
| Domain Event | Which business fact has occurred? | Needs recording or coordinating downstream reactions |

### 9.1. Put Behavior in Aggregates When Protecting Invariants

If editing a line item affects the order's total or status, the Aggregate Root should control the change. Putting that logic in an Application Service forces every caller to remember call ordering and uphold the same rule independently.

### 9.2. Use Domain Services When Behavior Does Not Belong to One Entity

A pricing calculation may require data from Order, Customer, and Promotion. If it is a named business decision that does not naturally belong to one object, a Domain Service or Policy may fit. Do not create a Domain Service just to move logic from one class to another.

### 9.3. Use Specifications When Criteria Form a Concept

For example, `EligibleForFreeShipping` can express free-shipping eligibility. For a single simple conditional check, a boolean method may suffice. When criteria are reused, combined, or need explicit explanation, a Specification can improve expressiveness.

## 10. Strategic Design Places Deep Models in the Right Spots

A deep model should not be built as one shared model across the entire enterprise. Strategic Design identifies subdomains and bounded contexts to show where deep investment pays off and where each language applies.

- **Core Domain:** the part creating competitive differentiation; usually merits deep discovery and modeling investment.
- **Supporting Subdomain:** supports core capabilities; may need a tailored model proportional to its value.
- **Generic Subdomain:** common capabilities; can use standard solutions where appropriate.
- **Bounded Context:** the boundary within which one model and Ubiquitous Language hold consistent meaning.
- **Context Map:** describes relationships and integration patterns between contexts.

For example, one company might have:

| Bounded Context | Understanding of Product |
|---|---|
| Catalog | Product with descriptions, images, and display attributes |
| Ordering | Product details captured on an order line at purchase time |
| Inventory | SKU and allocatable stock units |
| Billing | Line item, tax rate, and accounting document treatment |

Do not build one global `Product` class holding every field and behavior. Each context should model only what its rules require, translating via contracts/ACLs during integration.

### 10.1. Do Not Deepen Every Subdomain Equally

Modeling effort should weigh business value against complexity. Core Domains may warrant multiple discovery cycles, policies, and specialized abstractions. Generic Subdomains may use off-the-shelf libraries or services. DDD does not require building everything custom.

### 10.2. A Deep Model in the Wrong Context Still Causes Harm

A sophisticated abstraction is not right if it mixes languages across contexts. For example, sharing one `CustomerStatus` across Sales, Billing, and Support can mask distinct policies. A deep model must be deep within the scope of the problem it solves.

## 11. Deep Models Evolve Through Multiple Learning Cycles

A domain model is not designed perfectly at the outset. It grows as the team uncovers previously misunderstood cases, tries new expressions, and verifies them with real examples.

A practical loop:

1. Pick a high-value use case and a domain expert who knows it well.
2. Record terms, decisions, events, and exception cases.
3. Identify candidate concepts and relationships.
4. Build a small model sufficient to express the rules.
5. Write examples and tests for normal, boundary, and failure cases.
6. Put the model into code and notice where language stays fuzzy.
7. Revisit with experts and refine names or boundaries.
8. Remove abstractions that are no longer needed.

### 11.1. Use Tests as Living Examples of Business Language

Tests can express rules directly:

~~~java
@Test
void goldCustomerReceivesDiscountWhenOrderMeetsMinimumSpend() {
    Order order = orderWithSubtotal(money("2_000_000", "VND"));
    Money threshold = money("1_000_000", "VND");
    DiscountPolicy policy = new LoyaltyDiscountPolicy(threshold);

    OrderPlaced placed = order.place(CustomerTier.GOLD, policy);

    assertEquals(money("200_000", "VND"), placed.discount());
    assertEquals(money("1_800_000", "VND"), placed.total());
}

@Test
void regularCustomerDoesNotReceiveGoldDiscount() {
    Order order = orderWithSubtotal(money("2_000_000", "VND"));
    DiscountPolicy policy =
        new LoyaltyDiscountPolicy(money("1_000_000", "VND"));

    OrderPlaced placed = order.place(CustomerTier.REGULAR, policy);

    assertEquals(money("0", "VND"), placed.discount());
}
~~~

`orderWithSubtotal()` and `money()` are test fixtures. The tests describe rules and expected outcomes without depending on controllers, ORMs, or repository implementations.

### 11.2. Examples Help Uncover Unclear Rules

If an expert says "Gold customers get a 10% discount," ask:

- Is 10% applied to the subtotal before or after tax?
- Is there a maximum discount cap?
- If an order is returned, is the discount amount refunded?
- Is Gold tier evaluated when creating the cart or when placing the order?
- If a customer is downgraded after placing an order, does the existing order change?

These questions do not ask for extra technical layers. They clarify policies and may lead to necessary Value Objects or events such as `CustomerTierSnapshot`, `DiscountApplied`, or `OrderPlaced`.

## 12. Distinguishing a Deep Model from a Long Workflow

A multi-step workflow is not automatically a deep model. Workflows describe orchestration order; a domain model expresses the meaning and rules of each decision.

For example, an order workflow might consist of:

1. Authenticate customer.
2. Validate products.
3. Calculate pricing.
4. Reserve inventory.
5. Authorize payment.
6. Confirm order.
7. Send notification.

An Application Service or Saga can coordinate steps. Yet rules like "do not reserve beyond stock," "do not confirm an empty order," and "do not apply mutually exclusive promotions together" still need protection in the Aggregate or Policy owning them.

If a workflow is just a chain of service calls with all rules inside shared `if` branches, adding a process manager does not deepen the domain model. Depth comes from modeling the decisions and states that the workflow coordinates.

## 13. How Do a Deep Model and Technical Layers Work Together?

An architecture can separate into zones:

~~~mermaid
flowchart TB
    subgraph Inbound[Inbound / Delivery]
        A[REST Controller]
        B[Message Consumer]
    end
    subgraph Application[Application Layer]
        C[Use Case Handler]
        D[Transaction / Unit of Work]
    end
    subgraph Domain[Domain Model]
        E[Aggregate Root]
        F[Value Objects]
        G[Policies / Domain Services]
        H[Domain Events]
    end
    subgraph Outbound[Outbound / Infrastructure]
        I[Repository Adapter]
        J[External API Adapter]
        K[(Database / Event Store)]
    end
    A --> C
    B --> C
    C --> E
    C --> D
    E --> F
    E --> G
    E --> H
    D --> I
    I --> K
    C --> J
~~~

The Domain Model does not need to know HTTP, SQL, or message broker structures. The Application Layer coordinates use cases. Infrastructure implements ports and technical details. This separation supports the domain model; by itself, it does not replace business discovery.

### 13.1. Application Services Should Not Become "Domain God Services"

If an Application Service holds all pricing, discount, inventory, status, and cancellation authority rules, it becomes an artificial owner of many concepts. Move each rule into the appropriate Aggregate, Value Object, Policy, or Domain Service.

### 13.2. Repositories Are Not Places for Every Business Query

Repositories typically load and save Aggregate Roots. Queries serving screens or reports can use Query Services and projections. Putting all business conditions into Repository implementations obscures the domain model and leaks persistence details.

### 13.3. Mappers Are Not the Domain Model

Mappers translate between DTOs, persistence models, or external contracts. They are necessary at boundaries, yet converting `OrderRequest` to `OrderEntity` does not create a behavioral `Order` model.

## 14. When Is a Deep Domain Model Not Yet Needed?

DDD is not a reason to turn every application into a multi-layered domain model. For simple CRUD functionality with few rules, few states, and no concurrency contention, a simple data model and service may fit well.

Signs heavy investment may not yet be needed:

- Data is mainly created, read, updated, and deleted via forms.
- There are no significant invariants beyond field validation.
- There are few states or context-dependent policies.
- There is no specialized terminology or complex business decisioning.
- Rules are stable, standard, and served well by off-the-shelf patterns.

If complexity grows, the model can be deepened incrementally. Do not predict every future requirement and build abstractions before understanding exists.

## 15. Signs a Model Needs Deepening

Consider improving the domain model when:

- The same rule is repeated across multiple controllers or services.
- One business change forces edits across unrelated places.
- Developers must read many files just to understand one decision.
- Status is represented by unconstrained strings or booleans.
- Primitives carrying distinct meanings are used interchangeably.
- Domain experts use terms missing from the codebase.
- Many exceptions are handled via nested conditionals.
- It is unclear which Aggregate or context owns an invariant.
- Tests verify implementation details instead of business rules.

Not every sign demands creating more classes. Sometimes renaming, extracting a function, moving an invariant into an Aggregate, or clarifying a state is enough.

## 16. Common Mistakes

- **Equating many layers with a deep model:** layering solves technical structure without expressing the business on its own.
- **Turning every noun into a class:** creates objects lacking identity, rules, or distinct meaning.
- **Creating an interface for every class:** meaningless abstractions only add files.
- **Renaming a Service while keeping `if`/`else` logic:** file location changes, the model gets no deeper.
- **Leaving Entities as getters/setters only:** state can be mutated from anywhere.
- **Putting all logic in the Aggregate Root:** the Aggregate bloats into a god object; proper boundaries are needed.
- **Putting all logic in a Domain Service:** a generic service becomes a dumping ground for unowned rules.
- **Using one global model across all Bounded Contexts:** terms with different meanings are forced into the same structure.
- **Creating Value Objects for every primitive:** adds boilerplate if no semantics or invariants are gained.
- **Modeling around database structure:** tables and columns dictate domain concepts instead of business rules.
- **Modeling around vendor APIs:** external DTOs leak into internal language.
- **Designing too early:** abstractions rest on assumptions rather than confirmed examples and understanding.
- **Ignoring exception examples:** the model handles only the happy path and fails when real rules surface.
- **Failing to update Ubiquitous Language:** code and how experts name business concepts drift apart.
- **Deepening every subdomain equally:** investment fails to match value and complexity.

## 17. Process for Evaluating Whether a Model Is Truly Deep

Use these questions during reviews:

1. Which concepts in the model do domain experts recognize and use?
2. Does each concept have a clear definition and examples?
3. Are behaviors named after business intent?
4. Where are invariants protected, and can they be bypassed through another call path?
5. Are states and transitions clearly expressed?
6. Are distinct business-language concepts conflated into the same primitive?
7. Do named Policies or Specifications eliminate duplicated logic?
8. Are Aggregate Boundaries driven by invariants rather than object references?
9. Do Bounded Contexts have clear language boundaries?
10. Are technical layers leaking frameworks or DTOs into the domain model?
11. Can tests be read like business examples?
12. Are there any abstractions with no users or expressing no rules?

### 17.1. Quick Assessment Table

| Dimension | Shallow Model | Model with Depth |
|---|---|---|
| Language | Technical or generic names | Agreed domain terminology |
| State | Free-form strings/booleans | Valid states and transitions |
| Rules | Scattered `if`/`else` | Invariants, policies, or specifications with clear owners |
| Behavior | Setters and generic CRUD | Methods expressing business intent |
| Data types | Primitives overloaded for multiple meanings | Value Objects where semantics and rules apply |
| Boundaries | Driven by tables or object graphs | Driven by invariants and ownership |
| Testing | Heavy multi-layer mocks checking implementation | Scenarios verifying domain decisions |
| Change | One rule requires editing many places | Rules live in clearly modeled locations |

This is a discussion tool, not a rigid scorecard. A simple model can still be the right choice if the business truly is simple.

## 18. Checklist for Developing a Deep Model

Before finalizing part of a domain model, check:

- [ ] The Bounded Context and business problem being solved are clear.
- [ ] Terms have been confirmed with domain experts.
- [ ] Closely related concepts with different meanings are distinguished.
- [ ] Rules are described with normal, boundary, and failure examples.
- [ ] Entities, Value Objects, and Aggregates are chosen by semantics, identity, and invariants.
- [ ] Business behavior sits where state and rules are owned.
- [ ] Policies or Domain Services are named when they genuinely express a domain decision.
- [ ] Application Services focus on orchestrating use cases and transactions.
- [ ] Repositories and Adapters hide persistence/integration details.
- [ ] Abstractions are not created solely to increase class or interface count.
- [ ] One shared model is not forced onto multiple Bounded Contexts.
- [ ] Tests describe rules in the business language.
- [ ] The model is refined as new understanding emerges.
- [ ] Modeling investment matches the subdomain's role.

## 19. Self-Check Questions

1. How does a deep model differ from an architecture with many technical layers?
2. Why do having many Controllers, Services, Repositories, and Mappers not prove a domain model is deep?
3. What is an Anemic Domain Model, and when does it become a problem?
4. How does Ubiquitous Language help build a deep model?
5. Why should you not turn every noun in documentation into a class?
6. When should a primitive become a Value Object?
7. Where should invariants be protected, and why should they not be checked only in controllers?
8. How do Domain Service, Policy, and Specification differ in purpose?
9. How does Strategic Design help place deep models in the right Bounded Context?
10. Why can the same term mean different things across Catalog, Ordering, and Billing?
11. How do Event Storming and Example Mapping support model discovery?
12. How do you recognize an explanatory abstraction versus a mere pass-through wrapper?
13. When does a CRUD application not yet need a complex domain model?
14. What signs indicate that business rules are scattered?

## Conclusion

A deep model demonstrates depth of business understanding: concepts are accurately named, decisions are clearly expressed, invariants have designated protectors, and exception cases are verifiable. Many technical layers help organize code and isolate infrastructure, yet they do not create that understanding on their own.

Start from the expert's language and examples, identify meaningful distinctions, and model behavior and rules inside the right Bounded Context. Use Entities, Value Objects, Aggregates, Policies, Domain Services, and Domain Events when they help express the domain better. Keep Application Services, Repositories, and Adapters focused on their technical responsibilities. A deep model is not the model with the most classes; it is the model that helps the team understand and evolve the business more accurately.
