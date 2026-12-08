# Rules Varying by Customer, Product, or Effective Time

In Domain-Driven Design (DDD), a business rule may vary depending on customer, product, contract, region, or effective time. For example, Gold-tier customers receive a different discount than Standard customers; perishable products follow a separate shipping policy; a contract applies specific pricing only within a defined date range.

If every variation is coded as nested `if/else` chains inside a service, the codebase quickly becomes hard to read and control. DDD offers two useful concepts for modeling this kind of problem: **Policy** describes the decision-making rule or calculation method; **Specification** describes the condition an object or transaction must satisfy. Combining them properly enables the system to determine which transactions qualify, select the right policy, and explain how an outcome was produced.

## 1. Why Do Rules Vary by Context?

A rule usually has an applicability scope. The same discount calculation can yield different results depending on:

- **Customer:** membership tier, customer segment, dedicated contract, credit limit, or purchase history.
- **Product:** SKU, category, brand, item type, storage requirements, or profit margin.
- **Time:** campaign start/end dates, contract signing date, order date, or confirmation date.
- **Channel and geography:** store, website, distributor, country, or delivery zone.
- **Transaction attributes:** quantity, order total, payment method, or order status.

For example, a B2B seller might apply:

1. Customers with a dedicated contract receive contracted prices for specified SKUs.
2. Without a contract price, Gold-tier customers receive 7% off standard product categories.
3. If neither applies, a volume promotion may grant 5% off when purchasing 20 or more units.
4. Each policy is only effective during its published period.

The difficulty is not just the calculation formula. The system must also determine which policy applies when a transaction matches multiple conditions simultaneously, what happens when no policy matches, and how historical results are explained after policies change.

## 2. Distinguishing Policy and Specification

Policy and Specification are often used together, yet they carry distinct responsibilities.

| Concept | Question Answered | Example |
| --- | --- | --- |
| Specification | Does the transaction or object satisfy a condition? | Customer is Gold tier; product belongs to eligible category; transaction date is within effective period |
| Policy | When conditions apply, how should the decision or calculation be made? | Apply 7% discount; calculate shipping fee; approve credit limit |
| Policy selection / Resolver | Among multiple policies, which one is selected for this case? | Prefer contract pricing over customer-tier policy |

A Specification expresses an evaluable condition, typically returning `true` or `false`. A Policy describes the behavior or rule that produces a decision/result. A Resolver selects the policy based on scope, effective period, and business-agreed priority order.

Examples:

- `CustomerTierIsGold` is a Specification.
- `ProductCategoryIsStandard` is a Specification.
- `IsWithinPromotionPeriod` is a Specification.
- `GoldCustomerDiscountPolicy` is a Policy calculating the discount amount.
- `ContractPricePolicy` is a Policy retrieving contracted pricing.

Avoid putting all policy-selection conditions inside the calculation formula. Conversely, a Specification should not perform calculations or mutate transaction state. Separating these two responsibilities makes each piece easier to test and evolve independently.

## 3. Modeling Facts Used to Evaluate Rules

Before writing Specifications, identify the domain facts needed to evaluate a transaction. You can define an immutable facts object instead of passing many loose parameters.

For example, when pricing an order line:

```java
public record PricingFacts(
    CustomerId customerId,
    CustomerTier customerTier,
    ProductId productId,
    ProductCategory productCategory,
    int quantity,
    Money subtotal,
    Instant evaluatedAt
) {
    public PricingFacts {
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(customerTier);
        Objects.requireNonNull(productId);
        Objects.requireNonNull(productCategory);
        Objects.requireNonNull(subtotal);
        Objects.requireNonNull(evaluatedAt);
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
```

`PricingFacts` is a snapshot of the facts needed for the pricing decision. `evaluatedAt` must be determined by business rules—for instance, order placement time or confirmation time. Do not arbitrarily use current system time inside individual Specifications, as conditions might evaluate at slightly different instants.

In a real system, some facts may come from other contexts. An application service or orchestrating component fetches the required information through appropriate contracts and constructs `PricingFacts`. A Policy should not query every subsystem itself to look up customers, products, and effective dates.

## 4. Specifications Express Composable Conditions

A simple Specification can be modeled using a generic interface:

```java
@FunctionalInterface
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        return candidate ->
            this.isSatisfiedBy(candidate) && other.isSatisfiedBy(candidate);
    }

    default Specification<T> or(Specification<T> other) {
        return candidate ->
            this.isSatisfiedBy(candidate) || other.isSatisfiedBy(candidate);
    }

    default Specification<T> not() {
        return candidate -> !this.isSatisfiedBy(candidate);
    }
}
```

Concrete Specifications express domain terminology:

```java
public final class GoldCustomerSpecification
        implements Specification<PricingFacts> {
    @Override
    public boolean isSatisfiedBy(PricingFacts facts) {
        return facts.customerTier() == CustomerTier.GOLD;
    }
}

public final class StandardProductSpecification
        implements Specification<PricingFacts> {
    @Override
    public boolean isSatisfiedBy(PricingFacts facts) {
        return facts.productCategory() == ProductCategory.STANDARD;
    }
}

public record MinimumQuantitySpecification(int minimum)
        implements Specification<PricingFacts> {
    public MinimumQuantitySpecification {
        if (minimum <= 0) {
            throw new IllegalArgumentException("minimum must be positive");
        }
    }

    @Override
    public boolean isSatisfiedBy(PricingFacts facts) {
        return facts.quantity() >= minimum;
    }
}
```

They can be composed:

```java
Specification<PricingFacts> goldCustomerBuyingStandardProduct =
    new GoldCustomerSpecification()
        .and(new StandardProductSpecification());

boolean eligible = goldCustomerBuyingStandardProduct.isSatisfiedBy(facts);
```

Composite Specifications express conditions as readable, testable business expressions. Still, avoid building a complex DSL if you only have a few simple conditions. The goal is to clarify rules, not invent a general-purpose framework.

## 5. Policies Execute the Decision or Calculation

Once a transaction is known to qualify, the Policy performs the corresponding calculation or decision. For example, a discount calculation interface:

```java
public interface DiscountPolicy {
    Money calculate(PricingFacts facts);
}
```

One implementation can apply a fixed percentage rate:

```java
public final class PercentageDiscountPolicy implements DiscountPolicy {
    private final BigDecimal rate;

    public PercentageDiscountPolicy(BigDecimal rate) {
        Objects.requireNonNull(rate, "rate is required");
        if (rate.signum() < 0 || rate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException("rate must be between 0 and 1");
        }
        this.rate = rate;
    }

    @Override
    public Money calculate(PricingFacts facts) {
        return facts.subtotal().multiply(rate);
    }
}
```

Another policy can apply quantity-tiered discounts:

```java
public final class TieredQuantityDiscountPolicy implements DiscountPolicy {
    @Override
    public Money calculate(PricingFacts facts) {
        int quantity = facts.quantity();
        BigDecimal rate;
        if (quantity >= 100) {
            rate = new BigDecimal("0.12");
        } else if (quantity >= 50) {
            rate = new BigDecimal("0.08");
        } else if (quantity >= 20) {
            rate = new BigDecimal("0.05");
        } else {
            rate = BigDecimal.ZERO;
        }
        return facts.subtotal().multiply(rate);
    }
}
```

The discount rates here are illustrative only. Production rules must specify rounding behavior, discount caps, and whether discounts can stack.

## 6. Effective Time Is Part of Applicability Scope

Policies are rarely effective indefinitely. A promotional campaign may start at 00:00 on June 1 and end as soon as June 30 finishes. A contract applies from its signing date until expiration. A new price list may be announced today yet take effect next week.

Model effective intervals explicitly instead of scattering date checks across services.

```java
public record EffectivePeriod(Instant fromInclusive, Instant toExclusive) {
    public EffectivePeriod {
        Objects.requireNonNull(fromInclusive);
        if (toExclusive != null && !fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("toExclusive must be after fromInclusive");
        }
    }

    public boolean contains(Instant instant) {
        return !instant.isBefore(fromInclusive)
            && (toExclusive == null || instant.isBefore(toExclusive));
    }
}
```

The half-open interval `[fromInclusive, toExclusive)` includes the start instant and excludes the end instant. This representation prevents consecutive versions from overlapping at the boundary: policy A ends at 00:00 on July 1; policy B begins at that exact instant.

If the business operates by calendar dates, you can use `LocalDate` for `validFrom` and `validUntilExclusive`, converting to instants in the market's timezone when needed. Keep timezones and time precision consistent; avoid using `LocalDateTime` without timezone context when comparing instants across systems.

## 7. A Policy Has Both Conditions and Calculation Logic

An applicable policy typically consists of three parts:

1. **Applicability scope:** which customers, products, channels, or transactions qualify.
2. **Effective period:** the timeframe during which the policy may apply.
3. **Behavior:** if selected, what outcome the policy produces.

We can represent a pricing rule as follows:

```java
public record DiscountRule(
    String policyId,
    int version,
    int priority,
    EffectivePeriod effectivePeriod,
    Specification<PricingFacts> applicability,
    DiscountPolicy policy
) {
    public DiscountRule {
        Objects.requireNonNull(policyId);
        Objects.requireNonNull(effectivePeriod);
        Objects.requireNonNull(applicability);
        Objects.requireNonNull(policy);
        if (version <= 0) {
            throw new IllegalArgumentException("version must be positive");
        }
    }

    public boolean appliesTo(PricingFacts facts) {
        return effectivePeriod.contains(facts.evaluatedAt())
            && applicability.isSatisfiedBy(facts);
    }
}
```

`priority` expresses the business-defined precedence order. Never let list insertion order, database query order, or bean initialization order accidentally decide which policy wins.

`DiscountRule` here is a runtime model assembled with executable Specifications and Policies. If rules are configured in a database, you typically persist configuration data such as `policyId`, version, priority, effective period, and parameters; upon loading, infrastructure maps configuration to the corresponding implementations. Do not attempt to serialize lambdas or objects containing Java logic as configuration records.

## 8. Selecting a Policy When Multiple Rules Match

A transaction may satisfy multiple Specifications at once. For instance, a Gold customer buying 50 standard products during a promotion may qualify for both the customer-tier policy and the quantity-based policy.

Before implementing a resolver, the business must define how conflicts are handled:

- **Prefer one policy:** contract pricing beats customer-tier policy; customer-tier policy beats general promotions.
- **Allow stacking:** multiple discounts combine sequentially in a defined order.
- **Select best outcome:** apply whichever rule yields the most favorable result for the customer if policy permits.
- **Disallow overlaps:** configuration data must guarantee each transaction matches at most one rule.

This is a business decision. Never simply call `findFirst()` and depend on collection element order.

Example resolver that selects a single rule with the highest priority and throws an error if two rules tie for highest priority:

```java
public final class DiscountPolicyResolver {
    public DiscountRule resolve(
        PricingFacts facts,
        List<DiscountRule> rules
    ) {
        List<DiscountRule> matches = rules.stream()
            .filter(rule -> rule.appliesTo(facts))
            .toList();

        if (matches.isEmpty()) {
            throw new NoApplicableDiscountPolicy();
        }

        int highestPriority = matches.stream()
            .mapToInt(DiscountRule::priority)
            .max()
            .orElseThrow();

        List<DiscountRule> highest = matches.stream()
            .filter(rule -> rule.priority() == highestPriority)
            .toList();

        if (highest.size() != 1) {
            throw new AmbiguousDiscountPolicy(highest.stream()
                .map(DiscountRule::policyId)
                .toList());
        }

        return highest.get(0);
    }
}
```

The resolver refuses to silently pick a rule when configuration conflicts. The case where no policy matches is also modeled explicitly. Depending on the business, the system may define a default fallback policy, which must be documented and tested like any real rule.

## 9. Combined Example: Pricing by Customer, Product, and Time

Suppose a business has three rules:

| Rule | Condition | Effective Period | Priority | Calculation |
| --- | --- | --- | ---: | --- |
| Contract price | Customer has a contract for the SKU | Contract term | 300 | Use contracted price and discount |
| Gold benefit | Gold customer, Standard product group | Current quarter | 200 | 7% off |
| Volume promotion | Standard product group, quantity >= 20 | Promotional month | 100 | 5% off |

A Gold customer buying 25 Standard products during the promotional month matches both the second and third rules. The resolver picks the Gold benefit because priority 200 outranks 100. If the customer has a dedicated contract covering that SKU, the contract rule has priority 300 and is chosen first.

```mermaid
flowchart TD
    A["PricingFacts"] --> B["Filter by effective period"]
    B --> C["Evaluate customer Specifications"]
    C --> D["Evaluate product and transaction Specifications"]
    D --> E{"Any matching rule?"}
    E -->|"No"| F["Default policy or reject pricing"]
    E -->|"Yes"| G["Sort by business priority"]
    G --> H{"Multiple rules tied at top priority?"}
    H -->|"Yes"| I["Report ambiguous configuration"]
    H -->|"No"| J["Select Policy"]
    J --> K["Calculate result and record policy/version"]
```

The outcome should record which policy and version were applied. If the Gold discount rate later changes from 7% to 6%, the business still needs to explain why an older order received 7%.

## 10. Stacking Rules and Application Order

When the business allows multiple policies to apply together, model the combination logic rather than summing percentages arbitrarily.

For example, given an initial subtotal of 1,000,000 VND, policy A grants 10% off and policy B grants an additional 5% off:

- Direct rate addition: total discount 15%, leaving 850,000 VND.
- Sequential application: after A, 900,000 VND remains; B deducts 5% of 900,000, leaving 855,000 VND.

The two approaches yield different totals. Policies may specify that certain discounts do not stack, some apply sequentially, or a maximum total discount cap applies.

One design approach classifies policies by role and uses a `DiscountCompositionPolicy` to enforce ordering, stacking rules, and overall caps. Avoid letting individual implementations mutate totals directly or call other policies arbitrarily, which makes final results hard to control.

## 11. Changing Policies While Keeping Old Transactions Explainable

Business policies change over time. The system should distinguish:

- **Policy definition:** rule content, applicability scope, and formula.
- **Policy version:** a specific revision of the rule.
- **Effective period:** the timeframe during which that version is active.
- **Evaluation time:** the timestamp used to select the applicable policy.
- **Applied policy snapshot:** the policy/version and required facts used for the transaction.

Never overwrite a policy already used by historical transactions if doing so makes old outcomes unexplainable. Create a new version with a new effective period while keeping older versions available for lookup.

For confirmed orders, store `policyId`, `policyVersion`, evaluation timestamp, and breakdown components. If exact reproduction is needed, store an input snapshot or key facts such as customer tier, SKU, quantity, discount rate, and base price. Storing only a policy ID may not suffice if old configuration records are later edited or deleted.

### Retroactive Changes

Occasionally, a business decides a new rule takes effect from a past date. Distinguish the decision date, effective date, and how already-settled transactions during the affected window are handled.

Never silently recalculate all historical orders. The business must decide whether to issue adjustments, refunds, supplemental invoices, or apply changes only to unfinalized transactions. History should record the new decision and any adjustment actions as distinct events.

## 12. Where Policy and Specification Live in DDD Architecture

Policies and Specifications belong in the domain model when they express business rules. Place them inside the domain package or module of the bounded context that owns the rules.

Reference layout:

```text
pricing/
├── domain/
│   ├── model/
│   │   ├── PricingFacts.java
│   │   ├── Money.java
│   │   └── DiscountRule.java
│   ├── policy/
│   │   ├── DiscountPolicy.java
│   │   ├── PercentageDiscountPolicy.java
│   │   └── TieredQuantityDiscountPolicy.java
│   ├── specification/
│   │   ├── Specification.java
│   │   ├── GoldCustomerSpecification.java
│   │   └── StandardProductSpecification.java
│   └── service/
│       └── DiscountPolicyResolver.java
├── application/
│   └── PriceOrderHandler.java
└── infrastructure/
    └── persistence/
```

The application layer orchestrates loading data and invoking domain services. Infrastructure handles persistence or fetching policy configuration if policies are stored in a database. The domain model should not depend on Spring, ORMs, or message brokers.

Not every Specification belongs in the domain. A specification filtering data for a reporting screen can be a query concern. Place it in the domain model only when the condition expresses a genuine business rule or domain concept.

## 13. Query Specifications vs. Domain Rule Specifications

The Specification Pattern can serve two distinct scopes:

1. **Domain Specification:** checks whether an object or transaction satisfies a business rule—for example, whether an order qualifies for free shipping.
2. **Query Specification:** describes data retrieval criteria translatable to SQL, criteria queries, or repository queries—for example, finding all orders confirmed this month.

Both share the idea of representing conditions, yet their responsibilities must not be mixed. Domain Specifications take domain objects or facts and are independently unit-testable. Query Specifications may depend on persistence schemas or query mechanisms.

Do not force every Specification into an expression tree that automatically translates to SQL if the problem does not require it. Choose just enough abstraction for the rules at hand.

## 14. Testing Specifications and Policies

Every Specification needs tests for satisfied and unsatisfied cases. Composite Specifications need tests covering `and`, `or`, `not`, and boundary conditions.

For Policies, test outcomes against input facts and agreed rules. Example scenarios:

| Scenario | Expected Outcome to Verify |
| --- | --- |
| Gold customer, Standard product | Gold benefit Specification is satisfied |
| Standard customer, Standard product | Gold Specification is not satisfied |
| Quantity exactly at threshold 20 | Volume policy applies per `>= 20` rule |
| Timestamp exactly at `fromInclusive` | Policy becomes active |
| Timestamp exactly at `toExclusive` | Policy has expired |
| Two matching rules with equal priority | Resolver reports ambiguous configuration |
| No matching rule | Applies defined fallback or returns explicit error |
| Policy returns mismatched currency | Outcome is rejected |
| Policy version changes | Historical transaction still resolves applied version |

Alongside unit tests, add integration tests for configuration loading and the resolver to detect overlapping effective periods, missing policies, or invalid setups. If policies are managed by business users, validate configurations prior to publishing so errors are caught early.

## 15. Common Mistakes When Modeling Variable Rules

**Packing all conditions into one service.** Nested `if/else` chains across customer, SKU, and effective dates quickly become unreadable. Extract Specifications and Policies when they carry distinct meaning and change independently.

**Confusing conditions with calculations.** A Specification only determines eligibility; a Policy calculates or decides the outcome. Mixing both responsibilities makes testing and reuse difficult.

**Leaving priority undefined when multiple rules match.** Picking the first list item makes behavior depend on data ordering. Define explicit priority or combination strategies in domain terms.

**Overlapping or unintended gaps in effective periods.** Use clear boundary conventions, validate overlaps on save, and define fallbacks.

**Calling current system time in multiple places.** Conditions may evaluate against slightly different timestamps. Pass one consistent `evaluatedAt` sourced per business rules.

**Overwriting old policies.** Historical transactions lose explainability. Manage versions and effective periods explicitly.

**Over-abstracting.** A stable formula does not need an interface, resolver, and general rule engine. Extract only when real variations, scopes, or independent change drivers exist.

**Letting Policies touch infrastructure directly.** Calling repositories, APIs, or system clocks inside a policy makes calculations hard to test and reproduce. Pass prepared facts through clean contracts.

## 16. Process for Building Rules Varying by Customer, Product, and Time

Follow these steps:

1. **Gather current rules:** ask experts which customer, product, contract, channel, and timing factors affect the decision.
2. **Define applicability scope:** state exact conditions for each transaction group, avoiding vague phrases like "good customer" or "special product."
3. **Extract Specifications:** express evaluable, composable conditions.
4. **Extract Policies:** describe the calculation or decision when conditions hold.
5. **Define effective periods:** use intervals with unambiguous boundaries and consistent timezones.
6. **Specify priority and stacking:** handle cases where multiple policies match or none match.
7. **Design the resolver:** select policies deterministically and detect conflicting configurations.
8. **Manage versions and history:** record applied policies and facts needed to explain transactions.
9. **Respect boundaries:** keep domain rules in the owning bounded context; let application/infrastructure load data and configurations.
10. **Test boundaries and evolution:** test composite conditions, start/end instants, priorities, fallbacks, and historical versions.

## 17. Review Checklist

Before deploying a ruleset to production, ask:

- Are applicability conditions clearly stated by customer, product, and transaction?
- Do Specifications only check conditions without performing calculations outside their responsibility?
- Do Policies clearly express the decision or formula?
- Does the resolver follow deterministic rules when multiple policies match?
- Are tied priorities and overlapping effective periods detected?
- Do time boundaries follow clear inclusive/exclusive conventions?
- Do all conditions use the same evaluation timestamp?
- Is there an explicit default policy when no rule matches?
- Are policy versions and applied facts persisted to explain historical transactions?
- Have business experts confirmed all numbers, limits, and rounding rules?
- Are exact thresholds and effective-time boundaries covered by tests?

## 18. Key Principles to Remember

When rules vary by customer, product, or effective time, separate applicability conditions from decision logic into components with clear responsibilities. Specifications answer whether a transaction qualifies; Policies compute or decide the outcome; the Resolver selects the policy according to scope, effective period, and business-agreed priority.

Manage effective intervals with consistent boundary conventions, use a deterministic evaluation timestamp, detect configuration conflicts, and record applied policy versions. Introduce abstractions when they reflect real business variation; keep designs simple when rules are stable. Doing so allows policy changes to be controlled, tested, and explained without tangling core domain workflows.
