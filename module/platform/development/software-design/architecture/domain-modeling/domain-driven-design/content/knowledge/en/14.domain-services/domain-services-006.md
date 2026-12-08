# Business Policies Injected Through Interfaces When Calculation Rules Vary

In Domain-Driven Design (DDD), some calculations or business decisions do not naturally belong to a specific Entity or Value Object. When such a rule needs to coordinate data from multiple objects, we can place it in a **Domain Service**. If the calculation has multiple variants by contract, customer segment, market, or time period, the Domain Service can depend on a **business policy interface (Policy interface)** and receive the appropriate implementation via dependency injection.

This design lets the model clearly express what needs to be calculated while each policy supplies how it is calculated. For instance, the same discount calculation request might apply a volume-based policy, a customer-tier policy, or a contract-based policy. The Domain Service uses the `DiscountPolicy` contract; the implementation can vary by context without rewriting the entire pricing workflow.

Not every calculation needs an interface or a Domain Service. If a rule is simple, stable, and clearly belongs to an Entity or Value Object, place the behavior directly there. Extract a policy only when there is genuine variation in rules or when separating it clarifies responsibilities in the model.

## 1. Why Might a Business Policy Need to Vary?

A business may apply different calculation rules for the same type of decision:

- Contract customers receive custom discount rates.
- Bulk buyers receive tiered volume discounts.
- Different markets have different shipping fee formulas.
- A promotional campaign is valid only within a certain time window.
- Credit limits are evaluated under different policies for each customer group.

Putting all conditions into one large method can gradually turn source code into a chain of `if/else` branches based on customer type, market code, effective date, and contract type. Every policy change forces the team to edit the same block of code, raising the risk of accidentally breaking other cases.

For example, a pricing method might start like this:

```java
if (customer.isEnterprise()) {
    discount = subtotal.multiply(new BigDecimal("0.12"));
} else if (quantity >= 10) {
    discount = subtotal.multiply(new BigDecimal("0.08"));
} else if (isPromotionActive(date)) {
    discount = subtotal.multiply(new BigDecimal("0.05"));
}
```

This small snippet does not yet express priority order, policy stacking, contract periods, or the case where a customer is both enterprise and qualifies for bulk purchasing. As the number of rules grows, the responsibility of calculating prices and the responsibility of selecting policies easily become entangled.

Separating policies behind an interface makes two distinct questions explicit:

1. **What needs to be calculated?** For example, calculating the valid discount amount for an order.
2. **Which rule is used to calculate it?** For example, a volume-based policy or a contract-based policy.

## 2. Policy Is a Business Concept, Not Just a Design Pattern

A Policy describes a rule or decision-making approach in the business domain. It can decide whether an action is allowed, select an option, or compute a value.

Examples:

| Policy | Inputs | Output |
| --- | --- | --- |
| `DiscountPolicy` | Subtotal, quantity, contract details | Discount amount |
| `ShippingFeePolicy` | Weight, delivery zone, shipping method | Shipping fee |
| `CreditApprovalPolicy` | Credit limit, current balance, requested amount | Approved or rejected |
| `ReturnEligibilityPolicy` | Purchase date, delivery status, product category | Eligible for return or not |

A policy interface should use business language and clearly define its input/output contract. `DiscountPolicy` is far more meaningful than a generic technical interface such as `Calculator` or `Strategy`, because readers immediately understand which business rule is being applied.

A policy can be implemented as a class, a pure function, or a configured component. What matters is that its responsibility and rules are clearly defined. Do not create an interface merely to rename a simple operation when there is no likelihood of variants or replacement.

## 3. When to Separate Domain Service and Policy?

A behavior fits an Entity when it primarily mutates or protects the state of that Entity itself. An operation fits a Value Object when it belongs to the meaning of the value, such as adding two `Money` values of the same currency or checking whether two `DateRange`s overlap.

A Domain Service fits when a business rule:

- Coordinates multiple Entities or Value Objects.
- Has no single object naturally owning the entire behavior.
- Needs to express a domain-level decision or calculation.
- Can keep unnecessary state to a minimum, typically remaining stateless.

A Policy interface is useful when the specific rule portion can vary independently of the Domain Service. For example, `OrderPricingService` coordinates calculating the total amount, while `DiscountPolicy` determines the discount amount under the active policy.

Do not put all logic into Domain Services. If `Order` has the rule “cannot add line items after confirmation,” that is a behavior of `Order`; there is no need for an `OrderPolicyService` just to wrap a simple condition.

## 4. Designing a Policy Interface in Domain Language

Suppose the system needs to calculate a discount for an order. We explicitly define the facts required to apply the policy:

```java
public record PricingFacts(
    Money subtotal,
    int totalQuantity,
    CustomerTier customerTier,
    LocalDate pricingDate
) {
    public PricingFacts {
        Objects.requireNonNull(subtotal);
        Objects.requireNonNull(customerTier);
        Objects.requireNonNull(pricingDate);
        if (totalQuantity < 0) {
            throw new IllegalArgumentException("totalQuantity cannot be negative");
        }
    }
}
```

`PricingFacts` represents domain facts prepared from the order and customer information. The policy interface can be defined as follows:

```java
public interface DiscountPolicy {
    Money calculateDiscount(PricingFacts facts);
}
```

The interface expresses a simple contract: accept pricing facts and return the discount amount. Implementations must adhere to the agreed rules on currency, value range, and rounding.

A good contract should answer:

- Which inputs are required and in what units are they interpreted?
- Can the result be negative or exceed the subtotal?
- If ineligible, return zero or reject the calculation?
- How is the result's currency determined?
- Is the effective date the order creation date, confirmation date, or transaction date?
- Is it necessary to record the policy version to explain the result later?

These questions are part of business design. If the contract is ambiguous, implementations may return inconsistent results despite implementing the same interface.

## 5. Multiple Implementations for the Same Policy

We can create multiple discount policies under the same contract.

**Volume-based policy:**

```java
public final class VolumeDiscountPolicy implements DiscountPolicy {
    private final int minimumQuantity;
    private final BigDecimal discountRate;

    public VolumeDiscountPolicy(int minimumQuantity, BigDecimal discountRate) {
        if (minimumQuantity <= 0) {
            throw new IllegalArgumentException("minimumQuantity must be positive");
        }
        if (discountRate.signum() < 0 || discountRate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException("discountRate must be between 0 and 1");
        }
        this.minimumQuantity = minimumQuantity;
        this.discountRate = discountRate;
    }

    @Override
    public Money calculateDiscount(PricingFacts facts) {
        if (facts.totalQuantity() < minimumQuantity) {
            return Money.zero(facts.subtotal().currency());
        }
        return facts.subtotal().multiply(discountRate);
    }
}
```

**Customer-tier policy:**

```java
public final class CustomerTierDiscountPolicy implements DiscountPolicy {
    @Override
    public Money calculateDiscount(PricingFacts facts) {
        BigDecimal rate = switch (facts.customerTier()) {
            case STANDARD -> new BigDecimal("0.00");
            case SILVER -> new BigDecimal("0.03");
            case GOLD -> new BigDecimal("0.07");
            case PLATINUM -> new BigDecimal("0.10");
        };
        return facts.subtotal().multiply(rate);
    }
}
```

Both implementations accept `PricingFacts` and return `Money`, yet calculate differently. Numbers in the examples are illustrative only; actual rates must come from confirmed business policies.

These classes should remain immutable: policy parameters are passed to the constructor and do not change during calculation. If discount rates can change over time, determine which policy is effective for the transaction and store the information needed to explain or reproduce the outcome.

## 6. Injecting a Policy into a Domain Service

A Domain Service can accept the policy interface via its constructor. It coordinates the facts and validates the result against the domain contract:

```java
public record PricingResult(
    Money subtotal,
    Money discount,
    Money total
) {}

public final class OrderPricingService {
    private final DiscountPolicy discountPolicy;

    public OrderPricingService(DiscountPolicy discountPolicy) {
        this.discountPolicy = Objects.requireNonNull(discountPolicy);
    }

    public PricingResult calculate(PricingFacts facts) {
        Money discount = discountPolicy.calculateDiscount(facts);

        if (!discount.currency().equals(facts.subtotal().currency())) {
            throw new InvalidDiscountCurrency();
        }
        if (discount.isNegative() || discount.compareTo(facts.subtotal()) > 0) {
            throw new InvalidDiscountAmount();
        }

        Money total = facts.subtotal().subtract(discount);
        return new PricingResult(facts.subtotal(), discount, total);
    }
}
```

In this example, `Money` is a Value Object with appropriate arithmetic and comparison operations. `OrderPricingService` does not need to know the specific formula of each discount type. It depends only on the `DiscountPolicy` contract and guarantees that the result stays consistent with the order subtotal.

Result validation in the Domain Service is necessary if the constraint “discount must be between 0 and subtotal” is a universal invariant for all policies. If an implementation returns an invalid result, the service can reject it before it is used.

## 7. Dependency Injection and Where Implementations Are Configured

Dependency Injection (DI) supplies the concrete implementation wherever the interface is needed. The Domain Service does not instantiate implementations with `new` and does not depend directly on a concrete class.

Example with Spring:

```java
@Configuration
public class PricingConfiguration {
    @Bean
    DiscountPolicy discountPolicy() {
        return new VolumeDiscountPolicy(
            10,
            new BigDecimal("0.08")
        );
    }

    @Bean
    OrderPricingService orderPricingService(DiscountPolicy policy) {
        return new OrderPricingService(policy);
    }
}
```

When the business changes the default calculation, the composition root can supply a different implementation or updated configuration parameters. The Domain Service keeps its contract and calculation flow unchanged.

DI does not require Spring. The object graph can be wired manually at the composition root:

```java
DiscountPolicy policy = new VolumeDiscountPolicy(
    10,
    new BigDecimal("0.08")
);
OrderPricingService pricingService = new OrderPricingService(policy);
```

The core principle is that dependencies are supplied from outside and declared explicitly through the constructor. Do not let Entities or Value Objects look up beans from a Spring container; doing so couples the domain model to a framework and hides dependencies.

## 8. When Policies Vary per Transaction

Injecting a single implementation directly into a Domain Service works well when one application, tenant, or deployment scope uses one policy over a period of time. However, sometimes each order needs a different policy depending on contract, market, or effective date.

In that case, separate two decisions:

1. **Which policy applies to this transaction?** Based on contract, segment, market, and validity period.
2. **What result does that policy compute?** Applying the specific algorithm to the pricing facts.

You can define a policy selection port:

```java
public interface DiscountPolicyResolver {
    DiscountPolicy resolve(PricingFacts facts);
}
```

The Domain Service can accept the resolver instead of a fixed policy:

```java
public final class OrderPricingService {
    private final DiscountPolicyResolver policyResolver;

    public OrderPricingService(DiscountPolicyResolver policyResolver) {
        this.policyResolver = Objects.requireNonNull(policyResolver);
    }

    public PricingResult calculate(PricingFacts facts) {
        DiscountPolicy policy = policyResolver.resolve(facts);
        Money discount = policy.calculateDiscount(facts);
        // Validate general bounds and calculate total as in the previous example.
        return buildResult(facts.subtotal(), discount);
    }
}
```

`DiscountPolicyResolver` is a domain contract if selecting the policy is a business decision. Its implementation can use configuration or preloaded data to determine the policy. If selection is merely technical wiring per environment, it can be performed at the composition root or application layer without adding a domain abstraction.

Avoid letting a resolver become a general-purpose service locator. It should have one clear responsibility: selecting the effective discount policy for specific pricing facts. If repository access is needed, separate data loading from calculation so domain rules remain easy to test.

## 9. Time-Effective Policies

A policy may change while results from past transactions must still remain explainable. For instance, an order created on March 10 received an 8% discount; on April 1, the business changed the rate to 6%. If the system stores only the total amount without storing the applied policy or version, reconciliation becomes difficult.

When a policy is effective over time, determine:

- Which date governs effectiveness: quote date, order date, confirmation date, or payment date?
- Is the effective range inclusive of start and end dates?
- When a contract changes mid-workflow, does an in-flight transaction keep the old policy?
- Do we need to store `policyId`, version, applied rate, or breakdown details?
- Are confirmed transactions recalculated under the new policy?

These are business rules, not mere configuration details. Policies should accept an explicit effective date rather than calling the system clock in multiple places. Passing `pricingDate` in `PricingFacts` keeps calculations deterministic and testable.

If historical results must be reproducible, store a snapshot of the facts and policy version used. Do not store only a Java class name, as implementation names can change during refactoring or new version deployments.

## 10. Keeping Policies Independent of Infrastructure

Policy implementations are typically pure domain logic: they take facts and return a decision or value. They should not open database connections, make HTTP calls, read environment variables, or fetch the current time when those dependencies can be passed in explicitly.

For example, if a discount policy needs an exchange rate, an application service or an appropriate domain service can fetch `ExchangeRate` from a rate port and include it in the facts. The policy calculates using the resolved rate. This way, identical inputs produce identical outputs, and tests need no network access.

If a policy requires an external decision such as a partner's credit assessment result, distinguish:

- Internal business rules executed by the Domain Service or Policy.
- Partner communication executed by adapters/infrastructure.
- Decisions or facts received being translated into domain types before further processing.

Do not let a single policy class calculate discounts, query customers, call a shipping service, and write to the database. That obscures responsibilities and makes individual rules hard to test.

## 11. Testing Policies and Domain Services

Because policies are separated via an interface, each implementation can be tested independently, and the Domain Service can be tested using a fake policy (stub or fake).

Example testing the volume policy:

```java
class VolumeDiscountPolicyTest {
    private final DiscountPolicy policy = new VolumeDiscountPolicy(
        10,
        new BigDecimal("0.08")
    );

    @Test
    void appliesDiscountWhenQuantityReachesThreshold() {
        PricingFacts facts = new PricingFacts(
            Money.usd("1000.00"),
            10,
            CustomerTier.STANDARD,
            LocalDate.parse("2026-03-10")
        );

        Money discount = policy.calculateDiscount(facts);

        assertEquals(Money.usd("80.00"), discount);
    }

    @Test
    void returnsZeroBelowThreshold() {
        PricingFacts facts = new PricingFacts(
            Money.usd("1000.00"),
            9,
            CustomerTier.STANDARD,
            LocalDate.parse("2026-03-10")
        );

        Money discount = policy.calculateDiscount(facts);

        assertEquals(Money.usd("0.00"), discount);
    }
}
```

The example assumes `Money.usd()` is a factory method on the `Money` Value Object. In a real project, use your existing currency factory API and standardize scale/rounding in equality assertions.

For `OrderPricingService`, you can use a fake policy to verify that the service uses the returned result properly and rejects discounts with mismatched currency or amounts exceeding the subtotal. For a resolver, test selecting policies by customer tier, contract, and effective date.

Boundary conditions should also be tested:

- Immediately below, equal to, and immediately above quantity thresholds.
- Effective start and end dates.
- Customers qualifying for multiple conditions simultaneously and priority ordering.
- Zero discount or discount equal to the entire subtotal if permitted by business rules.
- Policy returning an incompatible currency.
- No applicable policy found for a transaction.
- Two policy versions not altering results of already finalized transactions.

## 12. Common Mistakes When Injecting Policies

**Creating an interface for every calculation.** A stable, simple formula can live directly inside a Value Object or Domain Service. Abstractions without clear benefit add extra classes and indirection.

**Letting a Domain Service depend on a concrete implementation.** Calling `new VolumeDiscountPolicy()` inside the service makes swapping or testing policies harder. Accept the interface via the constructor when variants are needed.

**Using technical names instead of business language.** `CalculatorStrategy` does not state which rule is applied. Name it `DiscountPolicy`, `CreditApprovalPolicy`, or `ShippingFeePolicy`.

**Putting too many branches into one implementation.** If one policy ends up holding multiple unrelated conditions, extracting an interface has not solved the complexity. Identify truly independent rules and how they compose.

**Letting a policy access infrastructure directly.** Hidden repositories, HTTP clients, or system clocks inside a policy make calculations non-repeatable. Pass the necessary facts in or isolate integration ports.

**Selecting the policy in the wrong layer.** If policy selection is a business rule, do not hide it inside Spring configuration or a controller. If selection is merely deployment configuration, do not turn it into a complex Domain Service.

**Failing to define version and effective time.** Pricing outcomes may become unreproducible after policies change. Persist required details per business and audit requirements.

**Allowing a policy to mutate Entity state.** A calculation or decision policy should return an explicit result. Updating Aggregates should happen through Root behavior or the appropriate application workflow.

## 13. When Is It Needed, and When Is It Not?

| Situation | Appropriate Approach |
| --- | --- |
| Stable formula belonging to a Value Object | Place the operation in the Value Object |
| Rule relating only to one Entity's state | Place behavior in the Entity/Aggregate Root |
| Calculation coordinating multiple objects with no natural owner | Use a Domain Service |
| Same decision has multiple interchangeable calculation rules | Extract a Policy interface and inject implementations |
| Policy varies by contract, market, or time | Use a resolver/provider if selection is a business rule |
| Variation is only parameters such as rates or thresholds | Typed, versioned configuration may suffice instead of many classes |
| Logic is solely formatting or technical conversion | Place in the appropriate adapter/application/infrastructure layer |

A practical criterion is independent rate of change. If calculation rules change frequently while the orchestration flow stays stable, a policy interface establishes a good boundary. If both rule and flow always change together, separating them may bring little benefit.

## 14. Process for Applying Policies Through Interfaces

You can implement this approach in the following steps:

1. **Discover the business decision:** ask domain experts which rules are used and which cases have different calculations.
2. **Identify the stable part:** find the shared inputs, outputs, and responsibilities across all variants.
3. **Name in domain language:** pick an interface name expressing the policy, such as `DiscountPolicy`.
4. **Design input facts:** use strongly typed Entities/Value Objects; include timestamps and units in the contract when needed.
5. **Create implementations:** each implementation executes one meaningful rule and can be tested independently.
6. **Inject dependencies:** supply implementations via constructor or composition root; do not let the domain model look up beans itself.
7. **Determine selection mechanism:** if policies vary per transaction, define a resolver with clear responsibility.
8. **Validate common bounds:** protect invariants universal to all policies at the appropriate Domain Service or Value Object.
9. **Manage effectiveness:** define effective dates, versions, and facts to store for explaining results.
10. **Test all variants:** test thresholds, exceptions, priorities, invalid outputs, and missing-policy cases.

## 15. Design Checklist

Before introducing a policy into the model, ask yourself:

- Is this a business rule that domain experts can name?
- Are there genuinely multiple calculation variants or an independent axis of change?
- Does the behavior naturally belong to an Entity or Value Object?
- Is the Domain Service coordinating concepts that lack a natural owner?
- Does the interface have clear inputs, outputs, and units?
- Can implementations compute from passed-in facts without hidden infrastructure access?
- Where is the policy selected, and is that selection a business decision or deployment configuration?
- Are effective dates and versions defined when rules change?
- Does the Domain Service validate universal invariants on the result?
- Are implementations and boundary cases covered by tests?

## 16. Principles to Remember

When a business calculation has multiple variants, describe the stable contract with a Policy interface written in domain language. A Domain Service can accept an implementation via its constructor to coordinate the calculation without depending on a specific formula. If policies are chosen per transaction, use an explicit selection mechanism based on contract, customer, market, or effective time.

Keep rules inside the domain model, pass required facts explicitly, and let dependency injection wire the implementation. Create abstractions only when genuine variation or replacement exists; this keeps policy changes controlled and testable without coupling business workflows to frameworks or infrastructure.
