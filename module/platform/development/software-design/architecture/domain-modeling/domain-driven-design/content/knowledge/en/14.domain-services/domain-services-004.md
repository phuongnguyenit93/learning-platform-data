# Keeping Services from Becoming a Dumping Ground for All Domain Logic

In Domain-Driven Design (DDD), a Domain Service is where a business behavior is placed when it does not naturally belong to a specific Entity or Value Object. This concept is useful when a decision needs to coordinate multiple objects or express an independent rule. However, if every piece of logic with an unclear home is turned into a service, the model gradually turns into a collection of large service classes containing nearly all domain rules.

A class like `OrderDomainService` may start with a few operations, then keep absorbing order creation, cancellation, price calculation, stock reservation, payment, shipping, and notification logic. At that point, Entities are left with only data and getters/setters, while the service controls everything. This is a sign that the model is losing the responsibilities and behaviors that rightfully belong to business objects.

This article focuses on keeping Domain Services properly scoped: understanding when they are needed, choosing the right behaviors to place in Entities or Value Objects, distinguishing Domain Services from Application Services, and breaking down a bloated service while preserving business language.

## 1. What Kind of Behavior Does a Domain Service Solve?

Some behaviors have a very clear subject:

- An `Order` can be placed, canceled, or confirmed.
- A `Customer` can change a contact address.
- `Money` can be added, subtracted, or converted according to currency rules.
- A `Reservation` can be confirmed or released.

These behaviors should be placed on the object that owns the relevant state and invariants. When the behavior is invoked, the object has enough data to check conditions and protect valid state.

However, some rules do not naturally belong to a single object. For example, determining a final price may require product information, quantity, customer tier, and promotion policies. You should not arbitrarily choose `Product` or `Customer` to own the entire calculation if the behavior is truly a domain pricing decision.

A **Domain Service** represents such a business behavior. It typically:

- Expresses a meaningful rule or decision in the Ubiquitous Language.
- Has no identity or dedicated business lifecycle like an Entity.
- Holds no per-request mutable state between calls.
- Accepts the required domain objects or values as inputs.
- Returns domain results or coordinates domain behaviors within permitted boundaries.
- Does not become the home for every application operation.

Service names should reflect a concrete business concept, such as `PricingService`, `CreditEligibilityPolicy`, or `TaxCalculationService`. Generic names like `DomainService`, `CommonService`, or `BusinessManager` do not help readers understand which decision the service is responsible for.

## 2. Why Shouldn't You Put All Logic into a Domain Service?

A large service may make an application run, yet design costs increase over time.

### 2.1. Entities Become Data Bags

If all behaviors are moved to services, Entities are often reduced to fields and getters/setters:

```java
public class Order {
    private OrderStatus status;
    private List<OrderLine> lines;

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

Then the service has to check and mutate state itself:

```java
public class OrderDomainService {
    public void place(Order order) {
        if (order.getStatus() != OrderStatus.DRAFT) {
            throw new IllegalStateException("Invalid status");
        }

        if (order.getLines().isEmpty()) {
            throw new IllegalStateException("Order is empty");
        }

        order.setStatus(OrderStatus.PLACED);
    }
}
```

The problem is that anywhere with access to the setter can change state without going through the rules. `Order`'s invariants are no longer protected at the object that owns them.

If a behavior relates only to `Order`, put it inside `Order`:

```java
public class Order {
    private OrderStatus status = OrderStatus.DRAFT;
    private final List<OrderLine> lines = new ArrayList<>();

    public void place() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be placed"
            );
        }

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An order must contain at least one line"
            );
        }

        status = OrderStatus.PLACED;
    }
}
```

`Order` protects its own state transition conditions. An Application or Domain Service can ask `Order` to perform the behavior without mutating state on its behalf.

### 2.2. The Service Becomes a God Object

A service with too many responsibilities often exhibits these signs:

- A generic class name containing multiple unrelated groups of behaviors.
- A constructor accepting numerous repositories, clients, and other services.
- A single method that checks rules, queries the database, calls HTTP, sends messages, and updates multiple Aggregates.
- Changing one small rule forces edits to a class shared by many other use cases.
- Unit tests require setting up or mocking too many components just to verify one domain decision.
- Different people on the team interpret the same service in different ways.

Poor example:

```java
public class OrderDomainService {
    private final OrderRepository orders;
    private final CustomerRepository customers;
    private final ProductRepository products;
    private final InventoryClient inventory;
    private final PaymentClient payments;
    private final ShippingClient shipping;
    private final EmailClient email;

    public void placeOrder(...) { ... }
    public void cancelOrder(...) { ... }
    public void calculatePrice(...) { ... }
    public void reserveStock(...) { ... }
    public void authorizePayment(...) { ... }
    public void createShipment(...) { ... }
    public void sendConfirmation(...) { ... }
}
```

This class mixes the domain model, use case orchestration, and infrastructure communication. Adding the `DomainService` suffix does not make all of its contents domain logic.

### 2.3. Rules Become Scattered or Duplicated

When a service holds rules for multiple objects, other places can accidentally reimplement the same rules. For example, the condition “only Draft orders can have line items edited” might appear in a controller, a service, a batch job, and a message handler.

If the rule belongs to `Order`, let `Order` enforce it. All call paths use the same behavior and the same invariants. This reduces the risk of a use case forgetting to check the condition.

### 2.4. Hard to Test and Hard to Change

A pure domain pricing calculation can be tested with a few inputs and outputs. If it sits inside a large service that must boot a database, a Payment API, and a mail client, testing becomes expensive and pinpointing failures becomes difficult.

Proper separation of responsibilities allows testing the domain independently, the application by orchestration flow, and adapters by integration contracts.

## 3. Choosing Where to Place Behavior: Entity, Value Object, or Domain Service?

Do not start by asking “Which service do I need to create?” Start by asking “Which concept in the business language does this rule belong to?”

### 3.1. Place Behavior in an Entity When Its Identity and State Determine the Rule

If a behavior changes an Entity's state or protects its invariants, prefer placing the behavior inside the Entity or Aggregate Root.

Examples:

- `Order` confirms an order when conditions are met.
- `Account` locks an account when limits are violated.
- `Reservation` releases reserved inventory.
- `Subscription` renews when conditions are valid.

An Entity has identity across its lifecycle. It is the right place to control state transitions under its responsibility.

### 3.2. Place Behavior in a Value Object When Calculations Belong to Values

Value Objects are usually immutable and defined by their values. Operations on values should live inside the Value Object itself when that is the natural expression.

For example, `Money` can validate currency when adding:

```java
public record Money(
    BigDecimal amount,
    Currency currency
) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Currencies must match"
            );
        }

        return new Money(
            amount.add(other.amount),
            currency
        );
    }
}
```

There is no need to create `MoneyService` just to add two amounts of the same currency. The rule belongs to the meaning of `Money`.

### 3.3. Use a Domain Service When Behavior Has No Natural Subject

A behavior may involve multiple Entities or Value Objects without any single object being its rightful owner.

For example, pricing may require:

- The product's base price.
- Purchase quantity.
- Customer tier.
- Promotion campaign conditions.
- Rules for combining discounts.

If the final decision is “the selling price applied to this transaction,” that may be the responsibility of a Pricing Service or a Pricing Policy.

| Question | Usually Appropriate Placement |
|---|---|
| Does the rule protect the state of a single Entity? | Entity / Aggregate Root |
| Is it an operation or validation belonging to a value? | Value Object |
| Is it a domain decision combining multiple objects with no natural owner? | Domain Service / Domain Policy |
| Does it orchestrate repositories, transactions, and multi-step use cases? | Application Service |
| Does it call a database, HTTP, message broker, or file system? | Infrastructure Adapter |

This table is a guide for asking questions, not a rigid law. A policy can be modeled as a Value Object, a Domain Service, or a structured policy object depending on its complexity and lifecycle.

## 4. A Domain Service Should Have Small Scope and Clear Language

A good Domain Service usually has a business purpose that can be described easily in a single sentence. For example:

- `PricingService` determines the price applied to a transaction.
- `CreditEligibilityPolicy` decides whether an application meets credit criteria.
- `TaxCalculator` computes tax obligations according to domain rules.
- `RouteSelectionPolicy` selects a valid delivery option based on business criteria.

If you cannot explain a service in one short sentence without using the word “and” repeatedly, it may contain multiple responsibilities.

### 4.1. One Service, One Decision or Cohesive Group of Behaviors

There is no need to create one class per method. Behaviors sharing the same concept, the same rules, and the same reason to change can live together. Conversely, two behaviors that merely happen to work with `Order` do not necessarily belong in the same service.

For example, calculating price and determining free-shipping eligibility may both belong to Pricing if the business views them as a single quote decision. However, sending an order confirmation email is a notification task, not part of the pricing decision.

### 4.2. Domain Services Usually Do Not Hold Their Own Business State

A Domain Service usually does not need fields that change per customer or per request. The inputs of a single call contain the necessary data; the result is returned explicitly.

Avoid keeping variables like `currentOrder`, `currentCustomer`, or `lastPrice` as fields on a shared service. That creates a risk of one request's data affecting another request, especially when the service is a singleton in a dependency injection container.

Stateless does not mean a service cannot have dependencies. It may accept a domain policy or a necessary abstraction, but that dependency should not turn the service into a store for per-transaction state.

### 4.3. Inputs and Outputs Should Be Domain Types

Prefer accepting Entities, Value Objects, enums, or business-meaningful result types. Avoid letting domain services accept HTTP requests, ORM entities, Maps, or protocol-bound DTOs.

Example:

```java
public record PriceQuote(
    Money unitPrice,
    Money discount,
    Money total
) {}
```

`PriceQuote` expresses the pricing result. The Application layer can convert it into a response DTO, while a persistence adapter can map the values that need to be stored into a persistence model.

### 4.4. Do Not Turn Every Rule into a Service Class

A simple rule does not need an extra abstraction just to increase the number of classes. If a condition clearly belongs to `Order`, write it in `Order`. If `Money` can add and check currencies itself, let `Money` do it.

A Domain Service adds value when it makes the model easier to understand by naming a genuine domain behavior that lacks a natural subject. If a new class merely forwards a call or wraps a single line of code without expressing a concept, you probably do not need to create it yet.

## 5. Java Example: Separating Pricing Logic from Order and Application Service

Suppose a business sells products to customers across different tiers. The final price depends on base price, quantity, customer tier, and promotion policy. `Order` needs to record line items and order status; Pricing is responsible for calculating the applicable price.

### 5.1. Input Domain Types

```java
public enum CustomerTier {
    STANDARD,
    SILVER,
    GOLD
}

public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }
}

public record PromotionRate(BigDecimal value) {
    public PromotionRate {
        Objects.requireNonNull(value);

        if (value.signum() < 0 ||
            value.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException(
                "Rate must be between 0 and 1"
            );
        }
    }
}
```

These types represent data in domain language and enforce basic validation at creation time. Rounding rules, maximum discount caps, and promotion stacking rules must be added according to real business policies.

### 5.2. Defining the Discount Policy

The discount policy can be modeled with a domain abstraction:

```java
public interface DiscountPolicy {
    PromotionRate rateFor(CustomerTier tier);
}
```

A simple implementation can use a fixed rule table:

```java
public final class StandardDiscountPolicy
        implements DiscountPolicy {

    @Override
    public PromotionRate rateFor(CustomerTier tier) {
        return switch (tier) {
            case STANDARD -> new PromotionRate(
                new BigDecimal("0.00")
            );
            case SILVER -> new PromotionRate(
                new BigDecimal("0.05")
            );
            case GOLD -> new PromotionRate(
                new BigDecimal("0.10")
            );
        };
    }
}
```

If policies are managed as campaigns with codes, expiration dates, statuses, and approvers, they may need their own model. This example treats the policy simply as a rule supplied to the pricing service.

### 5.3. Domain Service Executing the Pricing Decision

```java
public final class PricingService {
    private final DiscountPolicy discountPolicy;

    public PricingService(DiscountPolicy discountPolicy) {
        this.discountPolicy =
            Objects.requireNonNull(discountPolicy);
    }

    public PriceQuote quote(
            Money unitPrice,
            Quantity quantity,
            CustomerTier tier) {

        Money subtotal = unitPrice.multiply(quantity.value());
        PromotionRate rate = discountPolicy.rateFor(tier);

        Money discount = subtotal.multiply(rate.value());
        Money total = subtotal.subtract(discount);

        return new PriceQuote(unitPrice, discount, total);
    }
}
```

`PricingService` combines values and policy to produce a pricing decision. It does not need to know whether `Order` is persisted via JPA or whether the customer sent a request via REST. Nor does it load `Customer` or `Product` from the database itself; the required data is supplied by the orchestrating layer.

This code is a conceptual example. In a real system, it is necessary to clarify whether discounts apply to unit price or subtotal, how rounding works, taxes, shipping fees, campaign limits, and the order in which policies apply. Those details must be confirmed with domain experts.

### 5.4. Order Owns Order Placement Behavior

`Order` still protects its own state and invariants:

```java
public class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public Order(OrderId id, List<OrderLine> lines) {
        this.id = Objects.requireNonNull(id);
        this.lines = new ArrayList<>(lines);
        this.status = OrderStatus.DRAFT;
    }

    public void place() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be placed"
            );
        }

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An order must contain at least one line"
            );
        }

        status = OrderStatus.PLACED;
    }

    public OrderId id() {
        return id;
    }
}
```

`PricingService` is not allowed to change `Order` state. It produces a quote; `Order` decides whether it can be placed according to its invariants. In a fuller model, `Order` can accept priced line items and store a price snapshot at placement time.

### 5.5. Application Service Orchestrating the Use Case

The Application Service loads data, invokes domain behaviors, persists results, and coordinates related steps:

```java
public class PlaceOrderUseCase {
    private final OrderRepository orders;
    private final CustomerRepository customers;
    private final ProductCatalog products;
    private final PricingService pricing;

    public PlaceOrderUseCase(
            OrderRepository orders,
            CustomerRepository customers,
            ProductCatalog products,
            PricingService pricing) {
        this.orders = orders;
        this.customers = customers;
        this.products = products;
        this.pricing = pricing;
    }

    public void handle(PlaceOrderCommand command) {
        Customer customer = customers
            .findById(command.customerId())
            .orElseThrow(CustomerNotFoundException::new);

        Product product = products
            .findById(command.productId())
            .orElseThrow(ProductNotFoundException::new);

        PriceQuote quote = pricing.quote(
            product.unitPrice(),
            command.quantity(),
            customer.tier()
        );

        Order order = Order.create(
            command.orderId(),
            customer.id(),
            product,
            command.quantity(),
            quote
        );

        order.place();
        orders.save(order);
    }
}
```

This is a flow sketch illustrating responsibilities. In a real application, the use case may handle multiple line items, transaction boundaries, inventory checks, Domain Event emission, and failure scenarios. Those steps must be modeled specifically according to the real workflow.

The key point is that each component keeps its proper role:

- `Customer` provides customer profile information.
- `Product` provides product information and base price.
- `PricingService` decides price according to domain policy.
- `Order` protects order lifecycle and invariants.
- The Application Service coordinates the components to complete the use case.

## 6. Distinguishing Domain Services from Application Services

The two service types are often conflated because both can be represented by a class with methods. Yet they answer different questions.

**Domain Service** answers: “According to business rules, what is true or how is this behavior performed?”

**Application Service** answers: “To complete the use case, which components need to be called and in what sequence?”

| Criterion | Domain Service | Application Service |
|---|---|---|
| Goal | Expresses a domain rule or decision | Orchestrates a use case |
| Language | Business terminology | Application action/use case names |
| Inputs | Entities, Value Objects, domain policies | Commands, input models, IDs, or data from adapters |
| Responsibility | Calculations, evaluations, or domain behaviors with no natural owner | Loads Aggregates, invokes domain behavior, manages flow and transactions |
| Repository | Usually does not coordinate multiple repositories itself; may use a domain abstraction when a rule truly requires it | Usually coordinates repositories to fetch and persist Aggregates |
| Infrastructure | Does not directly call frameworks or technical APIs | May use ports and transaction mechanisms via abstractions/configuration |
| Examples | `PricingService`, `CreditEligibilityPolicy` | `PlaceOrderUseCase`, `CancelSubscriptionUseCase` |

### 6.1. A Use Case Flow Can Call Multiple Domain Services

An Application Service can coordinate multiple domain rules:

1. Load customer and product information.
2. Call `PricingService` to calculate a quote.
3. Call `Order` to create or place the order.
4. Save the Aggregate.
5. Publish or forward events according to the application's mechanism.

Do not put this entire chain into a single Domain Service simply because multiple steps relate to the business. Execution order, transactions, and repository coordination are application responsibilities.

### 6.2. An Application Service Is Not a Catch-All for Every Rule

An Application Service may validate input data, use-case-level access permissions, and orchestration conditions. However, `Order` invariants must still be protected by `Order`. If an application service contains a business condition that every path modifying `Order` must obey, consider moving that condition into the Aggregate.

### 6.3. A Domain Service Is Not a Renamed Application Service

A class named `OrderDomainService` that performs the following operations is actually doing application orchestration:

- Loading `Order` from a repository.
- Loading `Customer` from a repository.
- Calling a Payment API.
- Calling an Inventory API.
- Updating `Order` and `Shipment`.
- Sending emails.
- Managing transactions.

Move that flow to a use case / Application Service. Specific domain decisions within that flow can be extracted into appropriate Entities, Value Objects, or Domain Services.

## 7. When a Domain Service Needs External Data or Dependencies

A Domain Service is usually designed with explicit input data. However, some rules require information not already present inside the objects, such as the exchange rate at transaction time or a current credit limit.

Business data must be distinguished from the mechanism used to fetch data.

### 7.1. Prefer Passing Prepared Data into the Service

If the application has already loaded the required data, pass it as a domain value. For example, pass `ExchangeRate` into a conversion calculation rather than letting the Domain Service call a rate provider's HTTP API itself.

This keeps the service easy to test and free of external protocol dependencies.

### 7.2. Use Abstractions When Data Retrieval Truly Belongs to Domain Needs

If the domain needs a capability with business meaning, an interface can be defined in domain language:

```java
public interface ExchangeRateProvider {
    ExchangeRate rateFor(
        Currency source,
        Currency target,
        BusinessDate date
    );
}
```

A Domain Service can use this abstraction to make a domain decision. Infrastructure implements the interface with a concrete API, cache, or data source.

However, do not default to placing every query inside a Domain Service. If the application merely needs to load an Aggregate or fetch data for orchestration, repositories and query ports should be used at the Application Layer.

### 7.3. Keep Concrete Technologies Out of Domain Services

Avoid direct dependencies such as:

- `EntityManager` or `JpaRepository`.
- `RestTemplate`, `WebClient`, or vendor SDKs.
- `KafkaProducer` or message broker clients.
- Servlet requests/responses.
- File system APIs or cloud storage SDKs.

If a service needs an external capability, define an appropriate contract and place it on the inner side that uses it. Infrastructure adapters implement that contract.

### 7.4. Be Careful with Operations That Have Side Effects

A Domain Service calculating a price can be a pure computation. However, charging money, sending emails, or creating shipments are interactions with side effects that can time out or fail independently.

Such interactions are usually orchestrated by the application through outbound ports. The domain still decides business conditions and represents outcomes via appropriate states or events.

Do not let a single domain method decide price, call a payment gateway, and send an email. When one step fails, it becomes very difficult to determine which business state was accepted and how to compensate.

## 8. Refactoring a God Service into a Model with Clear Responsibilities

Suppose a system initially has a class:

```java
public class OrderDomainService {
    public void placeOrder(...) { ... }
    public void cancelOrder(...) { ... }
    public Money calculatePrice(...) { ... }
    public void reserveStock(...) { ... }
    public void authorizePayment(...) { ... }
    public void createShipment(...) { ... }
    public void sendConfirmation(...) { ... }
}
```

To break up this class, do not mechanically split each method into a new service. Classify each behavior by its subject and reason to change.

### Step 1: List Behaviors and the Rules They Protect

Example:

| Behavior | Rule or Responsibility | Appropriate Home |
|---|---|---|
| Place order | Order must be Draft and have at least one line | `Order` Aggregate |
| Cancel order | Can only cancel in permitted states | `Order` Aggregate or corresponding domain policy |
| Calculate price | Combines price, customer tier, and promotions | Pricing Service / Policy |
| Reserve stock | Protects quantity available to reserve in stock | `Inventory` Aggregate |
| Authorize payment | Manages transaction state | `Payment` Aggregate / Payment Context |
| Create shipment | Manages delivery batches and shipping details | Shipping Context |
| Send email | Delivers information to notification channel | Notification Adapter called by application |

This table shows that a single use case can traverse multiple components owning different responsibilities. There is no reason for all of them to sit inside `OrderDomainService`.

### Step 2: Return Invariants to the Proper Aggregates

Move order placement/cancellation rules into `Order`. Move stock reservation rules into the `Inventory` Aggregate. Move transaction state into the `Payment` Aggregate. Each Aggregate protects the data and decisions under its authority.

### Step 3: Extract Domain Decisions Without a Natural Subject

Move pricing calculation into `PricingService`. If free-shipping eligibility is a separate policy, it can be modeled as `ShippingEligibilityPolicy`. Do not create a new service if a Value Object or a method on an Entity already expresses the rule well.

### Step 4: Move Orchestration Flow to the Application Service

The place-order use case invokes components in sequence. It is responsible for loading data, coordinating repositories, and handling each step's outcome.

If a process spans multiple events and involves timeouts, retries, or compensating actions, consider a Process Manager or Saga. Do not force an entire asynchronous workflow into a synchronous Domain Service method.

### Step 5: Move Technology Connections into Adapters

Databases, HTTP clients, message brokers, and email providers belong in Infrastructure. Adapters translate data types and technical errors into contracts understood by application/domain.

### Step 6: Review Names and Dependencies

After splitting, class names should reflect their true roles. A Domain Service constructor should not accept a laundry list of infrastructure clients. An Application Service may have multiple ports because it orchestrates a use case, though it too should be split if it accumulates too many reasons to change.

## 9. Responsibility Diagram After Refactoring

The order placement flow can be organized as follows:

```mermaid
flowchart TD
    C["REST Controller"] --> U["PlaceOrderUseCase"]
    U --> R1["CustomerRepository"]
    U --> R2["ProductCatalog"]
    U --> P["PricingService"]
    U --> O["Order Aggregate"]
    U --> R3["OrderRepository"]
    U --> I["Inventory Port"]
    U --> PAY["Payment Port"]
    U --> N["Notification Port"]

    P --> DP["DiscountPolicy"]
    O --> INV["Order invariants"]

    R1 --> DB[("Customer Store")]
    R2 --> CAT[("Product Catalog")]
    R3 --> DB2[("Order Store")]
    I --> WMS["Inventory Adapter"]
    PAY --> PG["Payment Adapter"]
    N --> EMAIL["Notification Adapter"]
```

The diagram shows responsibilities at a conceptual level. Depending on the workflow, Inventory and Payment may be processed synchronously or asynchronously; notifications may be sent after the transaction commits via an outbox. Do not read the diagram as a single synchronous call chain across all components.

## 10. Signs That a Domain Service Is Growing Too Large

Revisit the design when one or more signs appear:

- The service has an overly generic name, such as `OrderService`, yet contains multiple distinct decisions.
- A single method modifies the state of multiple Aggregates.
- The service performs domain calculations while also calling databases or external APIs.
- Methods within the same class do not share a common business concept.
- The constructor requires too many unrelated dependencies.
- Changing a discount policy forces edits to a shipping handling class.
- Testing a simple calculation requires mocking multiple repositories and clients.
- Entities have only getters/setters and do not protect invariants themselves.
- Similar rules are duplicated across controllers, services, and batch jobs.
- One service becomes a bottleneck because multiple teams must edit unrelated parts of it.

A single sign on its own does not prove the design is wrong. For example, a Domain Service may need two domain dependencies to evaluate a complex rule. Look at cohesion and reasons to change among behaviors rather than merely counting methods or fields.

## 11. Common Mistakes

**Putting all non-getter/setter logic into services.** Entities and Value Objects need behavior. Place rules where state and invariants are owned.

**Creating a service for an operation belonging to a Value Object.** Adding `Money` or validating an `EmailAddress` does not need a separate service if the Value Object can perform it itself.

**Moving Aggregate logic into a Domain Service to avoid editing the Entity.** If the behavior mutates state and protects Aggregate invariants, the Root must retain control.

**Calling every service a Domain Service.** A class coordinating repositories, transactions, and external APIs is usually an Application Service or adapter, even if its class name includes `Domain`.

**Using a Domain Service to orchestrate multi-step workflows.** Flows for ordering, reserving inventory, payment, and shipping require application orchestration or a Process Manager, especially when asynchrony and compensation are involved.

**Creating one service per method.** Breaking things down does not mean excessive fragmentation. Behaviors sharing one concept and one reason to change can stay together.

**Storing request state in service fields.** Shared services are usually instantiated once and invoked concurrently. Transient data for a single request should be local variables or method parameters.

**Letting a service depend directly on ORMs or SDKs.** Domain Services should use domain types and appropriate abstractions. Adapters handle technical details.

**Putting all rules into Application Services.** Application orchestrates; Aggregates and Domain Services must still protect and express business rules.

**Splitting services by technical structure instead of business language.** Names like `Helper`, `Manager`, or `Processor` obscure real decisions. Use terms domain experts recognize.

## 12. Domain Service Review Checklist

Before creating or expanding a Domain Service, check:

**Business Meaning**

- Does the service express a concrete domain behavior or decision?
- Does the service name use the domain's Ubiquitous Language?
- Can its responsibility be explained in one clear sentence?
- Does this behavior genuinely not belong naturally to an Entity or Value Object?

**Scope**

- Does the service contain multiple unrelated groups of rules?
- Do its methods share the same reason to change?
- Should any behaviors be moved back to an Aggregate Root?
- Should any operations belong to a Value Object?
- Are any operations actually use case orchestration?

**Dependencies and State**

- Does the service hold state that changes per request?
- Do inputs/outputs use domain types?
- Are there direct dependencies on ORMs, HTTP clients, or message brokers?
- If external data is needed, is there a clear abstraction placed on the appropriate inner side?

**Testing and Coordination**

- Can domain rules be tested independently?
- Is the Application Service responsible for transactions and use case sequencing?
- Are other Aggregates modified through their Roots?
- Are side effects and integration errors handled at appropriate boundaries?

## 13. Conclusion

Domain Services exist to express business behaviors that lack a natural subject in an Entity or Value Object. They should have clear names, cohesive scope, and typically hold no business state of their own. Entity/Aggregate invariants still need to be protected inside the objects that own them; Value Objects should still perform operations belonging to their values.

Application Services orchestrate use cases, repositories, and transactions. Infrastructure Adapters connect databases, APIs, message brokers, and other technologies. When a service starts doing all of these at once, reclassify each behavior according to business language and ownership, then move them back to the proper components.

The goal is not to create lots of tiny classes. The goal is for every rule to have an easy-to-find home, an accountable owner, and an appropriate way to be tested. A well-sized Domain Service clarifies the model; a Domain Service that swallows all logic obscures the very model DDD aims to illuminate.
