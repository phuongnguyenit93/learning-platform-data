# Domain Service and Behavior That Does Not Naturally Belong to an Object

In Domain-Driven Design (DDD), a **Domain Service** is a component that represents an important business rule or behavior that does not naturally belong to a specific Entity or Value Object. It helps the model express business decisions that involve multiple concepts or require an independent perspective, rather than forcing behavior into an unsuitable object or scattering logic across an Application Service.

A Domain Service belongs to the domain model: its name and inputs/outputs should use the Ubiquitous Language of the Bounded Context, and its internal logic must reflect business rules. It typically does not hold its own transactional state and should not become a place for accessing the database, making HTTP calls, or orchestrating an entire use case.

For example, a discount calculation policy may depend simultaneously on a customer's tier and the order's value. There is no natural reason for `Customer` to own the entire calculation because it also depends on the order; nor should `Order` decide the customer's membership tier on its own. A Domain Service such as `DiscountCalculator` can represent this combined rule, and `Order` then applies the result through its own behavior.

## 1. What is a Domain Service?

A Domain Service is an object or component in the Domain Layer, named in the business language, that contains domain logic unsuitable for placement in a specific Entity or Value Object.

A Domain Service typically has the following characteristics:

- **Business-oriented logic:** it represents a policy, calculation, decision, or behavior that domain experts care about.
- **No single Entity as its natural owner:** the rule may involve multiple objects or belong to no single object exclusively.
- **An interface in the domain language:** its name and parameters express business concepts without exposing protocols or infrastructure details.
- **Usually stateless:** many Domain Services are stateless; the result is determined from the input objects and values.
- **Does not replace an Aggregate:** Aggregate invariants must still be protected through the Aggregate Root.

Examples of possible Domain Services:

| Domain Service | Rule or Behavior |
| --- | --- |
| DiscountCalculator | Calculates a discount based on customer tier, order value, and promotion policies. |
| FundsTransferPolicy | Evaluates the conditions for transferring funds between a source account and a destination account. |
| ShippingCostCalculator | Calculates shipping fees based on package, address, and delivery method. |
| CreditEligibilityPolicy | Evaluates credit eligibility based on profile and policy. |
| TaxCalculator | Calculates tax obligations based on transaction type and applicable rules in the domain. |

A service's name must reflect an actual concept or rule of the Bounded Context. Not every class with the `Service` suffix is a Domain Service.

## 2. When Does a Behavior Need a Domain Service?

Before creating a Domain Service, try to determine whether the behavior naturally belongs to an existing object.

### 2.1. Behavior Belonging to an Entity

If a behavior changes the state or protects the invariants of an Entity, it should be placed on that Entity or Aggregate Root.

Examples:

- `Order` confirms or cancels an order.
- `Account` records a deposit or withdrawal.
- `Shipment` marks itself as handed over.
- `Subscription` renews or terminates.

These behaviors change the object's lifecycle and need to be protected by the object itself.

### 2.2. Behavior Belonging to a Value Object

If a behavior is a calculation or check naturally performed on the values that constitute a Value Object, place it inside the Value Object.

Examples:

- `Money` adds two monetary amounts with the same currency.
- `DateRange` checks whether two date ranges overlap.
- `Quantity` validates or multiplies a quantity according to the value type's rules.
- `Address` normalizes or compares address components according to the appropriate policy.

There is no need to create a Domain Service just to call a method that the Value Object can perform on its own.

### 2.3. Behavior That Does Not Naturally Belong to a Single Object

A Domain Service is appropriate when the rule:

- Depends on multiple Entities or Value Objects, with none of them naturally owning the entire rule.
- Expresses an independent business policy called from multiple flows.
- Needs to evaluate a relationship between objects.
- Produces a business result without necessarily mutating a specific object.

For example, calculating a discount based on the `Customer`'s membership tier and the `Order`'s total amount. Placing the calculation in `Customer` forces `Customer` to know the order structure; placing it in `Order` forces `Order` to know membership policies. A Domain Service can take the required concepts and apply the shared policy.

### 2.4. Do Not Create a Domain Service Just to Avoid a Class Having Many Methods

An Entity having many methods does not automatically mean a Domain Service needs to be extracted. If those methods all express the Entity's behaviors and invariants, they still belong on the Entity. Extract a service only when the business responsibility truly does not belong to that object or when there is an independent policy that needs to be modeled.

## 3. How Does a Domain Service Differ from an Application Service?

This is an important distinction. Both may carry the name `Service` and both may be called from a use case, but they solve two different kinds of problems.

| Criterion | Domain Service | Application Service |
| --- | --- | --- |
| Purpose | Represents a business rule or behavior. | Orchestrates an application use case. |
| Language | Uses domain concepts and terminology. | Uses use case, command, query, and processing flow concepts. |
| Primary logic | Policies, decisions, and business calculations. | Loads Aggregates, invokes behaviors, manages transactions, coordinates ports, and saves results. |
| Dependencies | Primarily on the domain model and appropriate abstractions. | May depend on Repositories, Domain Services, and ports needed for the use case. |
| I/O and infrastructure | Does not directly call databases, HTTP, or message brokers. | Coordinates I/O through ports or adapters. |
| Examples | `DiscountCalculator`, `ShippingCostCalculator`. | `PlaceOrderService`, `CancelSubscriptionHandler`. |

Example with applying a discount:

1. The Application Service loads `Order` and `Customer` from their Repositories.
2. The Application Service calls the Domain Service to calculate the discount amount according to policy.
3. `Order` validates and applies the discount via the Aggregate's behavior.
4. The Application Service saves `Order` and completes the use case.

The Domain Service does not need to know whether the request came from a REST API or a message consumer. The Application Service should not rewrite the discount formula itself if it is a business rule that must be applied consistently.

## 4. Domain Service vs. Utility Service and Infrastructure Service

A utility class may contain shared functions without necessarily being part of the domain model.

| Type | Responsibility | Examples |
| --- | --- | --- |
| Domain Service | Rules with business meaning. | Calculating delivery fees according to shipping policy. |
| Application Service | Orchestrating a use case. | Creating an order, loading data, invoking fee calculation, saving the result. |
| Utility | Technical functions or general-purpose operations carrying no domain-specific policy. | Normalizing strings, formatting dates, converting bytes. |
| Infrastructure Service | Integrating with or providing technical mechanisms. | Sending email via SMTP, calling a carrier API, saving files. |

A name alone does not determine its nature. A class named `PricingService` can be a Domain Service if it contains business pricing policies; it can be an Application Service if it only orchestrates loading data and saving quotes; or it can be Infrastructure if it merely calls an external pricing provider.

## 5. Domain Service Design Principles

### 5.1. Name Using Business Language

The name should express a rule or behavior that domain experts recognize. For example:

- `DiscountCalculator`: calculates a discount amount.
- `ShippingCostCalculator`: calculates shipping fees.
- `CreditEligibilityPolicy`: evaluates credit eligibility.
- `ExchangeRatePolicy`: determines currency conversion rules.

Avoid overly generic names such as `CommonService`, `DataManager`, or `BusinessHelper`. Such names do not indicate which rule the class is responsible for.

### 5.2. Use Domain Types for Inputs and Outputs

Parameters and return values should use Entities, Value Objects, or appropriate domain types rather than passing meaningless primitives.

For example, use `Money` instead of a standalone `BigDecimal` when the currency matters. Use `CustomerTier` instead of an integer `1`, `2`, `3`. This makes the contract easy to understand and keeps rule validation in the right place.

### 5.3. Keep Domain Logic Independent of Infrastructure

A Domain Service should not depend directly on:

- Controllers or HTTP requests/responses.
- JPA EntityManager, JDBC Connection, or specific SQL.
- Message brokers or vendor SDKs.
- Email, SMS, or notification services.
- Web frameworks or deployment containers.

If a rule needs external information, the Application layer can load the data beforehand and pass it into the Domain Service. In special cases, a Domain Service may use an abstraction belonging to the domain model, but care must be taken not to turn it into an I/O orchestration layer.

### 5.4. Do Not Hold Unnecessary Transactional State

A Domain Service typically does not retain state from a request across multiple calls. If a service holds mutable data such as the current customer, current order, or the result of the previous call, concurrent requests can interfere with one another.

A policy with immutable configuration or passed-in parameters can be appropriate. Lifecycle state, on the other hand, must be owned by an Entity or Aggregate.

### 5.5. Do Not Turn Domain Services into a Catch-All for Every Logic

If a Domain Service has dozens of unrelated methods, the team may be using it as a catch-all utility class. Split it according to genuine business policies and concepts, while keeping Entity-owned behaviors on the Entity itself.

### 5.6. Do Not Turn a Domain Service into a Disguised Application Service

A Domain Service whose main method loads Repositories, calls APIs, sends emails, opens transactions, and updates multiple Aggregates is likely performing orchestration. Move that flow to the Application Layer and keep the business decision inside the Domain.

## 6. Example: Discount Calculation Domain Service

Suppose a sales policy defines the discount rate based on two factors:

- The customer's membership tier.
- The pre-discount subtotal of the order.

Illustrative policy example:

| Membership Tier | Base Rate |
| --- | ---: |
| STANDARD | 0% |
| SILVER | 3% |
| GOLD | 7% |

If the order value is 5,000,000 VND or more, the customer receives an additional 2 percentage points. The total discount cannot exceed 10%. This is a hypothetical policy for illustration; real projects must confirm rules with domain experts.

### 6.1. Why Not Place the Entire Rule in Customer or Order?

`Customer` owns the membership tier, but does not own the order value. `Order` owns the line items and total amount, but does not necessarily own the membership policy. Placing the entire rule in either object would force that object to know too much about the other's responsibilities.

A Domain Service can accept the membership tier and the order value, then calculate the discount amount. It does not need to mutate `Customer` or `Order`.

### 6.2. Modeling the Domain Types

~~~java
import java.math.BigDecimal;
import java.util.Objects;

public record Money(BigDecimal amount, String currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        if (amount.signum() < 0 || currency.isBlank()) {
            throw new IllegalArgumentException("Invalid money");
        }
    }

    public Money multiply(BigDecimal rate) {
        return new Money(amount.multiply(rate), currency);
    }

    public boolean isAtLeast(Money other) {
        requireSameCurrency(other);
        return amount.compareTo(other.amount) >= 0;
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }
}

public enum CustomerTier {
    STANDARD, SILVER, GOLD
}
~~~

In a real project, `Money` and `CustomerTier` are usually placed in separate files. The example assumes all calculations use the same currency and omits rounding rules.

### 6.3. Domain Service Implementing the Policy

~~~java
import java.math.BigDecimal;
import java.util.Objects;

public final class DiscountCalculator {
    private static final Money LARGE_ORDER_THRESHOLD =
            new Money(new BigDecimal("5000000"), "VND");
    private static final BigDecimal LARGE_ORDER_BONUS =
            new BigDecimal("0.02");
    private static final BigDecimal MAX_DISCOUNT_RATE =
            new BigDecimal("0.10");

    public Money calculate(CustomerTier tier, Money subtotal) {
        Objects.requireNonNull(tier);
        Objects.requireNonNull(subtotal);

        BigDecimal rate = baseRate(tier);
        if (subtotal.isAtLeast(LARGE_ORDER_THRESHOLD)) {
            rate = rate.add(LARGE_ORDER_BONUS);
        }
        rate = rate.min(MAX_DISCOUNT_RATE);

        return subtotal.multiply(rate);
    }

    private BigDecimal baseRate(CustomerTier tier) {
        return switch (tier) {
            case STANDARD -> BigDecimal.ZERO;
            case SILVER -> new BigDecimal("0.03");
            case GOLD -> new BigDecimal("0.07");
        };
    }
}
~~~

`DiscountCalculator` represents the domain policy. It does not query `CustomerRepository` or `OrderRepository`, knows nothing about HTTP, and stores no state between calls. The same inputs will produce the same output under the current policy.

In a real application, it may be necessary to add promotion types, validity periods, excluded products, stacking order of offers, per-customer limits, and rounding rules. These conditions should be modeled using clear domain types and policies.

### 6.4. The Aggregate Is Responsible for Applying the Result

The Domain Service calculates the discount amount, but `Order` must still protect the order's invariants when applying the result:

~~~java
public void applyDiscount(Money discount) {
    Objects.requireNonNull(discount);
    if (!discount.currency().equals(subtotal().currency())) {
        throw new IllegalArgumentException("Currency mismatch");
    }
    if (discount.amount().compareTo(subtotal().amount()) > 0) {
        throw new IllegalArgumentException("Discount cannot exceed subtotal");
    }
    this.discount = discount;
}
~~~

This is an illustrative method inside `Order`. It protects the invariant that the discount amount does not exceed the subtotal and uses the same currency. Rules about when a discount is permitted to be applied should also be checked inside the Aggregate.

### 6.5. Application Service Orchestration

~~~java
public final class ApplyDiscountService {
    private final OrderRepository orders;
    private final CustomerRepository customers;
    private final DiscountCalculator discountCalculator;

    public ApplyDiscountService(
            OrderRepository orders,
            CustomerRepository customers,
            DiscountCalculator discountCalculator
    ) {
        this.orders = orders;
        this.customers = customers;
        this.discountCalculator = discountCalculator;
    }

    public void apply(OrderId orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFound(orderId));
        Customer customer = customers.findById(order.customerId())
                .orElseThrow(() -> new CustomerNotFound(order.customerId()));

        Money discount = discountCalculator.calculate(
                customer.tier(),
                order.subtotal()
        );

        order.applyDiscount(discount);
        orders.save(order);
    }
}
~~~

The Repository, ID, and exception types are assumed to already exist in the model. The example shows the Application Service loading data and orchestrating; the Domain Service evaluating the policy; and `Order` protecting its own state. If loading `Customer` and `Order` needs to guarantee the same snapshot or faces a risk of concurrent data modification, the use case must define the appropriate point-in-time policy and concurrency control mechanism.

## 7. Can a Domain Service Modify an Entity?

A Domain Service is not strictly required to be a pure calculation function. Some domain behaviors involving multiple objects may require a service to perform operations on those objects. However, responsibilities must be kept clear:

- A Domain Service may apply a rule involving multiple objects if it is genuinely a domain behavior.
- Entities and Aggregate Roots must still protect their own invariants.
- A Domain Service must not bypass public methods to directly mutate internal state.
- Saving Aggregates, managing transactions, or calling external systems typically belongs to Application and Infrastructure.

For example, a domain service may evaluate the ability to transfer funds between two accounts, while `Account` still provides withdrawal and deposit behaviors to protect balance invariants. The Application Service orchestrates loading the two Aggregates, invoking the policy, executing the behaviors, and saving according to the designed transaction boundary.

If an action requires an atomic transaction across multiple Aggregates, reconsider the model or use an appropriate coordination process. Do not use a Domain Service to disguise a large transaction that the system cannot guarantee.

## 8. Domain Service and Repository

A Domain Service does not own Repositories by default. The fact that a rule needs data does not mean the Domain Service must query the database itself.

A commonly suitable structure is:

1. The Application Service determines the data required for the use case.
2. The Application loads Aggregates or read models via Repositories/query ports.
3. The Application passes the domain objects or values into the Domain Service.
4. The Domain Service calculates or evaluates the policy.
5. The Aggregate applies the result through its own behavior.
6. The Application persists the changes and completes the use case.

In some models, a Domain Service may need an abstraction to query a domain concept, such as checking whether an identifier is already in use. If choosing this approach, the abstraction must express a domain need and not expose SQL or storage technology. However, first check whether the Application can load the needed information and pass it into the service; avoid turning the Domain Service into a query orchestration layer.

## 9. Domain Service and Domain Event

A Domain Service describes a rule or behavior; a Domain Event describes a business occurrence that has happened. The two concepts can work together, but they do not replace each other.

Example:

| Component | Role | Example |
| --- | --- | --- |
| Domain Service | Calculates the discount according to policy. | `DiscountCalculator.calculate(...)` |
| Entity behavior | Applies the result to the order and protects invariants. | `order.applyDiscount(discount)` |
| Domain Event | Records that an event has occurred. | `OrderDiscountApplied` |
| Application Service | Orchestrates loading, calculating, applying, and saving. | `ApplyDiscountService` |

If an event is meaningful to other parts of the system, the Aggregate can record a Domain Event after the behavior succeeds. The Application or infrastructure mechanism publishes the event after the data is persisted according to the chosen consistency strategy.

## 10. Does a Domain Service Need an Interface?

Not every Domain Service needs an interface. If the service is a pure, stable policy without multiple implementations, a concrete class may be sufficient.

An interface is useful when:

- Multiple policies or calculation methods need to be swapped by Bounded Context or business configuration.
- A module needs to depend on a stable contract while the implementation is selected at the composition root.
- There is a genuine domain boundary that needs to be represented and controlled.

Do not create interfaces just to mock every class in unit tests. A Domain Service can be tested directly because it typically does not require a database or network.

For example, if there are multiple shipping cost policies by region, you can define `ShippingCostPolicy` and implementations such as `StandardShippingPolicy` and `ExpressShippingPolicy`. But if there is only one small formula, a concrete class is simpler.

## 11. Testing a Domain Service

A Domain Service should be tested using domain inputs and business outcomes. There is no need to spin up a web server, database, or message broker if the service only performs pure logic.

Example with JUnit:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Test
    void standardCustomerGetsNoBaseDiscountForSmallOrder() {
        Money discount = calculator.calculate(
                CustomerTier.STANDARD,
                new Money(new BigDecimal("1000000"), "VND")
        );

        assertEquals(new BigDecimal("0.00"), discount.amount().setScale(2));
    }

    @Test
    void goldCustomerGetsBaseDiscountForSmallOrder() {
        Money discount = calculator.calculate(
                CustomerTier.GOLD,
                new Money(new BigDecimal("1000000"), "VND")
        );

        assertEquals(new BigDecimal("70000.00"), discount.amount().setScale(2));
    }

    @Test
    void largeGoldOrderReceivesCappedDiscount() {
        Money discount = calculator.calculate(
                CustomerTier.GOLD,
                new Money(new BigDecimal("5000000"), "VND")
        );

        assertEquals(new BigDecimal("450000.00"), discount.amount().setScale(2));
    }
}
~~~

The test example assumes the `Money` and `CustomerTier` types above are placed in an appropriate package. In a real project, `BigDecimal` scale and rounding must be standardized, and boundary tests at the 5,000,000 VND threshold, currency mismatch cases, and exception policies should be added.

Useful test questions:

- Does each customer tier receive the correct base rate?
- Do orders meeting the threshold receive the bonus offer properly?
- Is the total discount capped according to policy?
- How are boundary values just below, equal to, and just above the threshold handled?
- Is invalid input rejected clearly?
- Do the same inputs always yield the same output under the same policy version?

## 12. Common Mistakes

### 12.1. Moving Entity Behavior to a Domain Service

If `Order` can confirm or cancel itself by protecting its own state, there is no need to create `OrderService` just to call setters. Keep the behavior on the Aggregate Root.

### 12.2. A Domain Service That Is Just a Pass-Through Layer

A class with a method that directly calls a single Entity method without adding any policy or domain meaning usually adds no value. Check whether the behavior belongs directly on the Entity or Value Object.

### 12.3. A Domain Service Containing Technical Logic

Sending emails, calling REST APIs, reading files, or writing SQL are infrastructure responsibilities. Putting them in a Domain Service couples the model to technology and makes testing difficult.

### 12.4. A Domain Service Containing an Entire Use Case

If a service loads multiple Repositories, checks permissions, opens transactions, calls APIs, and sends notifications, it may be a disguised Application Service. Separate business decision-making from orchestration.

### 12.5. Using Primitives and Generic Names

A method like `calculate(int type, BigDecimal amount)` does not indicate what concept `type` represents. Use domain types and meaningful parameter names whenever doing so helps express the policy.

### 12.6. Placing Every Class with a `Service` Suffix in the Domain Layer

The name `Service` does not prove a class belongs to the Domain. Examine whether the logic is a business rule or merely orchestration or technical integration.

### 12.7. Using a Domain Service to Bypass Aggregate Design

If a rule is an Aggregate invariant, do not move it out to a Domain Service and let callers mutate state freely. The Root must still protect invariants regardless of whether a domain service assists with calculations.

### 12.8. Creating Too Many Interfaces and Abstractions

You do not need an interface, factory, and strategy for every small calculation. An abstraction should appear when it represents a genuine concept, policy variant, or boundary.

## 13. Process for Determining Whether a Domain Service Is Needed

When encountering a piece of business logic, ask in order:

1. Does this logic naturally belong to an Entity or Aggregate Root?
2. Is it a calculation or behavior on the values of a Value Object?
3. Does it involve multiple objects or an independent policy?
4. Can domain experts recognize and name this rule?
5. Can the logic execute from domain data without directly accessing infrastructure?
6. Does the result need to be applied by an Aggregate through its own behavior?
7. Is the rest merely use case orchestration, data querying, or system integration?

If the answers regarding an independent policy and business meaning are yes, a Domain Service may be appropriate. If the logic belongs to a single object, place it on that object. If it only orchestrates a flow, keep it in the Application Service.

~~~mermaid
flowchart TD
    A[Business logic identified] --> B{Naturally belongs to Entity/Aggregate?}
    B -->|Yes| C[Place behavior on Entity or Aggregate Root]
    B -->|No| D{Calculation on values?}
    D -->|Yes| E[Place behavior on Value Object]
    D -->|No| F{Independent business rule or involves multiple objects?}
    F -->|Yes| G[Consider Domain Service]
    F -->|No| H{Mainly use case orchestration or I/O?}
    H -->|Yes| I[Place in Application Service or Infrastructure]
    H -->|No| J[Clarify model and responsibilities]
~~~

## 14. Domain Service Design Checklist

- [ ] The service represents a meaningful business rule or behavior.
- [ ] The behavior does not naturally belong to a specific Entity or Value Object.
- [ ] The service and method names use the Ubiquitous Language of the Bounded Context.
- [ ] Inputs and outputs use domain types where appropriate.
- [ ] The service contains no HTTP, SQL, ORM, or message broker logic.
- [ ] The service does not hold mutable transactional state between calls.
- [ ] The Aggregate Root still protects its own invariants.
- [ ] The Application Service is responsible for orchestrating the use case and saving changes.
- [ ] Domain Events are recorded only when a business event genuinely occurs.
- [ ] Interfaces are created only when there is a genuine abstraction or policy variant.
- [ ] Tests exist for common cases, boundary cases, and invalid data.

## 15. Conclusion

A Domain Service helps a DDD model express a business rule or behavior that does not naturally belong to an Entity or Value Object. It fits policies involving multiple concepts, such as calculating discounts based on customer tier and order value. The service should be named in the business language, work with domain types, and remain independent of infrastructure details.

A Domain Service does not replace an Entity, Aggregate Root, or Application Service. Entities still protect their lifecycle and invariants; Value Objects handle value-related behaviors; Application Services orchestrate use cases, load data, and persist changes; Infrastructure performs technical integration. Placing each behavior in the right place keeps the model clear, avoids bloated Service classes, and keeps business rules independently testable.
