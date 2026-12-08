# Choosing Policy or Strategy Objects Instead of Scattered Conditional Branches

In a business domain, the same operation can be executed under different rules. Shipping fees vary by delivery method and region; discount rates vary by customer segment; credit approval criteria vary by application type; fee calculations may depend on contracts or effective dates.

When these variations are implemented using scattered `if/else` or `switch` branches across many places, business rules become duplicated and difficult to govern. A policy change can require editing multiple layers, while each location risks applying a slightly different rule version. Domain-Driven Design (DDD) encourages expressing rules in domain language and placing responsibilities inside the proper model. When there are multiple ways to execute the same operation, the team can model them with a **policy object** or **strategy**.

The idea is to encapsulate a variable rule or execution approach behind an explicit contract. Callers only know they need a behavior—such as calculating a fee, evaluating criteria, or determining a discount—without embedding all conditional branches to choose each implementation. This lesson explains when to introduce a policy/strategy, how to name and select the right object, how to compose multiple policies, and how to test them while keeping the design simple.

## 1. The Problem with Scattered Conditional Branches

Consider a shipping application with three delivery methods: standard, express, and same-day. Initially, the team writes conditionals inside a service:

```java
public Money calculateShippingFee(Shipment shipment) {
    if (shipment.method() == ShippingMethod.STANDARD) {
        return standardRate(shipment);
    } else if (shipment.method() == ShippingMethod.EXPRESS) {
        return expressRate(shipment);
    } else if (shipment.method() == ShippingMethod.SAME_DAY) {
        return sameDayRate(shipment);
    }

    throw new IllegalArgumentException("Unsupported method");
}
```

A small branch like this can be completely reasonable. Trouble begins when the same conditional gets copied across multiple locations:

- The quote screen has a `switch` to display the fee.
- The application service has an `if` to compute the fee during order creation.
- A background job has another `switch` when creating waybills.
- Reports have a separate formula to recalculate fees.
- A promotional campaign adds a special condition for express shipping.

When the express shipping policy changes, the team must locate and edit every branch. If one spot is missed, an order might be quoted one fee and charged another upon confirmation.

Common signs that conditional logic has become a problem:

- The same classification condition appears across multiple layers or bounded contexts.
- Adding a new variant forces edits to multiple unrelated `if/else` or `switch` blocks.
- A single method holds many branches, each implementing a distinct algorithm.
- Business rules are encoded with opaque type codes, boolean flags, or technical names.
- Testing one variant requires setting up unrelated data and dependencies.
- Branches change at different frequencies or under different business owners.

Not every conditional branch is bad. A short, stable condition appearing in one place can be the clearest representation. Distinguish simple conditionals from a set of policies with multiple variants and independent reasons to change.

## 2. What Are Policy and Strategy?

These two concepts are often used closely together, yet they have different emphases.

A **Policy** expresses a business rule or decision: what is allowed, which conditions apply, and how an outcome is determined per organizational policy. Example: loyalty members receive free shipping when an order exceeds a set threshold.

A **Strategy** is an interchangeable implementation of a behavior or algorithm. Strategies adhere to a shared contract while differing in execution. Example: strategies calculating shipping fees by weight, by zone, or by flat rate.

In object-oriented design, the Strategy Pattern encapsulates interchangeable algorithms and allows selecting the right one at runtime. In DDD, a policy object can be implemented using a strategy structure when the policy has multiple variants. The terms overlap, yet not every strategy is a business policy and not every policy requires multiple strategies.

| Concept | Primary Question | Example |
| --- | --- | --- |
| Policy | Which business rule or decision governs behavior? | Loyalty members receive free shipping when order qualifies |
| Strategy | What interchangeable ways exist to perform the operation? | Calculate fee by weight, distance, or flat rate |
| Strategy Pattern | How do we decouple interchangeable algorithms from callers? | `ShippingFeeStrategy` with multiple implementations |
| Specification | Does an object satisfy a business condition? | Does the order qualify for free shipping? |

In some systems, a policy can be expressed as a strategy, and specifications can serve as components the policy uses to check conditions. Teams should choose representations matching domain semantics rather than forcing every concept into a design-pattern label.

## 3. When to Replace Conditionals with Policy or Strategy

Policy/strategy works well when an operation has a stable purpose yet multiple execution approaches or rule sets that change independently.

Examples:

- Calculating shipping fees by method or delivery zone.
- Calculating discounts by customer segment.
- Calculating taxes by transaction type and jurisdiction.
- Evaluating credit applications by customer segment or credit product.
- Allocating payments across different rules.
- Determining warranty periods by product category and contract.
- Choosing order fulfillment paths by sales channel.

Before creating separate objects, check these questions:

1. Is there a shared business operation that all variants perform?
2. Do the variants differ substantially enough in algorithm or rules to warrant separation?
3. Are the variants interchangeable behind a single contract?
4. Should adding or changing a variant avoid modifying callers?
5. Can the policy/strategy name be stated naturally in domain language?

If the answers are mostly yes, an abstraction can help. If there are only two small, rarely changing, easily readable branches, a plain `if/else` may be better.

## 4. Identifying Points of Variation in Rules

Before designing an interface, pinpoint exactly what varies. Do not start by creating a generic interface and then hunting for classes to implement it.

For shipping fee calculation, varying factors might include:

- Shipping method: standard, express, same-day.
- Region: urban, suburban, remote.
- Package weight or dimensions.
- Distance or service zone.
- Customer contract type.
- Order placement time and delivery slot.

These factors do not each require a separate strategy. Often the shipping method selects the algorithm, while zone and weight are input parameters to that algorithm. Creating one class per combination causes class explosion.

Distinguish:

- **Algorithmic variation:** truly different calculation methods that are interchangeable.
- **Parameters of the same algorithm:** input values change while the formula stays the same.
- **Applicability conditions:** rules deciding which policy applies.
- **Validity constraints:** invariants that must hold before behavior executes.

For instance, `ExpressShippingStrategy` and `StandardShippingStrategy` can be two distinct calculations. `destinationZone` and `weight` are simply inputs passed to both strategies. Meanwhile, "same-day delivery is unsupported in remote zones" can be modeled as a specification or serviceability policy.

## 5. Defining the Policy or Strategy Contract

The contract should describe the required behavior at a business level without leaking implementation details. A good contract has clear inputs, meaningful outputs, and well-defined error conditions.

Example:

```java
public interface ShippingFeePolicy {
    Money calculateFee(ShippingQuoteInput input);
}

public record ShippingQuoteInput(
        ShippingMethod method,
        DeliveryZone zone,
        Weight weight,
        Money declaredValue
) {}
```

The name `ShippingFeePolicy` states that this is a shipping fee rule. The method `calculateFee` states the action. `ShippingQuoteInput` groups related fields into a meaningful type rather than passing many loose arguments.

If calculations are purely algorithmic without policy decisions, `ShippingFeeStrategy` can also be appropriate. What matters is that the team aligns on semantics and uses names consistently within the bounded context.

### 5.1. Return Domain Types

Do not return `double` or a unitless number for money. `Money` carries both amount and currency. For richer outcomes, return a `ShippingFeeQuote` containing fee, estimated delivery window, and applied policy details.

```java
public record ShippingFeeQuote(
        Money fee,
        DeliveryWindow deliveryWindow,
        String appliedPolicyCode
) {}
```

Include `appliedPolicyCode` only if the policy code matters for reconciliation or explaining decisions. Avoid adding internal config identifiers to domain results purely for debugging convenience.

### 5.2. Keep the Contract Stable

If each implementation requires a completely different set of inputs, the interface may be too broad or the input poorly modeled. Identify the shared data truly required for the decision versus variant-specific details. Use dedicated value objects or split use cases if the behaviors do not actually represent the same concept.

## 6. Java Example: Multiple Shipping Fee Calculation Strategies

Suppose a store has two calculation approaches:

- Standard shipping charges by zone and weight.
- Express shipping adds a surcharge for expedited service.

We can decouple the two algorithms from the application service.

```java
public interface ShippingFeeStrategy {
    ShippingMethod method();

    Money calculate(ShippingQuoteInput input);
}

public final class StandardShippingFeeStrategy
        implements ShippingFeeStrategy {

    @Override
    public ShippingMethod method() {
        return ShippingMethod.STANDARD;
    }

    @Override
    public Money calculate(ShippingQuoteInput input) {
        Money zoneFee = input.zone().standardFee();
        Money weightFee = input.weight().multiplyRate(
                input.zone().feePerKilogram()
        );
        return zoneFee.add(weightFee);
    }
}

public final class ExpressShippingFeeStrategy
        implements ShippingFeeStrategy {

    @Override
    public ShippingMethod method() {
        return ShippingMethod.EXPRESS;
    }

    @Override
    public Money calculate(ShippingQuoteInput input) {
        Money baseFee = input.zone().expressBaseFee();
        Money weightFee = input.weight().multiplyRate(
                input.zone().expressFeePerKilogram()
        );
        return baseFee.add(weightFee).add(input.zone().expressSurcharge());
    }
}
```

Types `Money`, `Weight`, `DeliveryZone`, and `ShippingMethod` must be defined per the actual domain model. This code illustrates swappable algorithm structure; actual pricing formulas and rules must be confirmed with domain experts.

### 6.1. Selecting a Strategy in One Place

Avoid repeating `switch` blocks everywhere to pick a strategy. Use a centralized resolver or registry:

```java
public final class ShippingFeeStrategyRegistry {
    private final Map<ShippingMethod, ShippingFeeStrategy> strategies;

    public ShippingFeeStrategyRegistry(
            List<ShippingFeeStrategy> availableStrategies
    ) {
        this.strategies = availableStrategies.stream()
                .collect(Collectors.toUnmodifiableMap(
                        ShippingFeeStrategy::method,
                        Function.identity()
                ));
    }

    public ShippingFeeStrategy get(ShippingMethod method) {
        ShippingFeeStrategy strategy = strategies.get(method);
        if (strategy == null) {
            throw new UnsupportedShippingMethodException(method);
        }
        return strategy;
    }
}
```

The registry maps each shipping method to its implementation. If two strategies register the same `ShippingMethod`, map construction fails fast rather than silently picking one. In production, you can also verify full coverage of all supported methods at startup.

### 6.2. Callers Do Not Need to Know Each Algorithm

```java
public final class ShippingQuoteService {
    private final ShippingFeeStrategyRegistry strategies;

    public ShippingQuoteService(ShippingFeeStrategyRegistry strategies) {
        this.strategies = strategies;
    }

    public Money quote(ShippingQuoteInput input) {
        ShippingFeeStrategy strategy = strategies.get(input.method());
        return strategy.calculate(input);
    }
}
```

When a new shipping method is introduced, the team adds an implementation and registers it. `ShippingQuoteService` does not need a new branch per algorithm. If selection rules grow beyond a simple enum key, strategy selection itself can move into a dedicated policy.

## 7. Java Example: Policy Deciding Free Shipping Eligibility

Not every policy is a calculation algorithm. A policy can make a yes/no decision based on multiple business facts.

Example: free shipping applies when the customer is a member, merchandise total meets a threshold, and the address is in a supported zone.

```java
public interface FreeShippingPolicy {
    boolean isEligible(FreeShippingContext context);
}

public record FreeShippingContext(
        BuyerSegment buyerSegment,
        Money merchandiseTotal,
        DeliveryZone deliveryZone
) {}

public final class MemberFreeShippingPolicy
        implements FreeShippingPolicy {

    private final Money minimumOrderTotal;

    public MemberFreeShippingPolicy(Money minimumOrderTotal) {
        this.minimumOrderTotal = minimumOrderTotal;
    }

    @Override
    public boolean isEligible(FreeShippingContext context) {
        return context.buyerSegment() == BuyerSegment.MEMBER
                && context.merchandiseTotal().isAtLeast(minimumOrderTotal)
                && context.deliveryZone().supportsFreeShipping();
    }
}
```

The name `MemberFreeShippingPolicy` shows the policy applies to members. A boolean result works if callers only need eligibility status. If callers must explain why an order is or is not eligible, return a domain result type like `FreeShippingAssessment` containing both the decision and reasons.

### 7.1. Distinguishing Decision Policies from Calculation Strategies

In this example:

- `FreeShippingPolicy` decides whether shipping is free.
- `ShippingFeeStrategy` computes the fee when shipping is not free.

Both components can be coordinated inside a shipping pricing domain service. Separating them keeps names and responsibilities sharp.

## 8. Selecting a Policy: Resolver, Factory, or Registry?

When multiple implementations exist, the application needs a way to pick the right one. You can use a factory, resolver, or registry depending on complexity.

| Mechanism | Appropriate When | Example |
| --- | --- | --- |
| Factory | Instantiating an implementation requires logic or setup parameters | Creating a policy by contract type and config |
| Resolver | Policy selection depends on evaluating business data | Selecting pricing policy by region and segment |
| Registry | Implementations are pre-created and looked up by key | Looking up a strategy by `ShippingMethod` |
| Dependency Injection | Implementations are wired at application startup | Spring injecting a list of `ShippingFeeStrategy` |

If policy selection depends on non-trivial business rules, do not hide it inside a `Map` or purely technical factory. Model it as `ShippingPolicySelection` or a named policy, then test the selection conditions.

Example:

```java
public final class ShippingPolicyResolver {
    private final List<ShippingFeePolicy> policies;

    public ShippingPolicyResolver(List<ShippingFeePolicy> policies) {
        this.policies = List.copyOf(policies);
    }

    public ShippingFeePolicy resolve(ShippingContext context) {
        return policies.stream()
                .filter(policy -> policy.supports(context))
                .findFirst()
                .orElseThrow(() -> new NoApplicableShippingPolicyException());
    }
}
```

This snippet assumes policy order is deterministic and `supports` has no side effects. If multiple policies match simultaneously, `findFirst()` can cause outcomes to depend on registration order. When precedence matters, model priority explicitly or reject ambiguous setups instead of relying on implicit ordering.

## 9. Composing Multiple Policies

A domain workflow may apply several rules together. For instance, order pricing may include base price, member discount, promo code, and maximum discount cap. Never assume all policies stack in the same way.

Common composition patterns include:

### 9.1. Processing Pipeline

Policies execute in a meaningful sequence. Example:

1. Calculate base price.
2. Apply segment discount.
3. Apply promo code discount.
4. Enforce maximum discount cap.
5. Calculate taxes and total per policy.

Order affects results. Calculating tax before versus after discounts changes totals. Such ordering rules must be confirmed and explicitly modeled.

### 9.2. Priority Policy

When multiple policies could apply but only one may be chosen, define precedence explicitly. For example, dedicated contract pricing overrides public promotions. Never rely on list order injected by a framework unless that order is explicitly defined as a rule.

### 9.3. Composite Policy

A composite policy coordinates multiple sub-policies under defined rules. For instance, `OrderDiscountPolicy` combines member discounts and seasonal promotions while enforcing an overall discount cap.

### 9.4. Mutually Exclusive Policies

Some promotions cannot stack. In such cases, the policy must specify whether to pick the best offer, prioritize contracts, or reject simultaneous application. That is a business decision, not a loop implementation detail.

Before building a composite, document the rules: apply all or just one, in what order, with what caps, how invalid policies are handled, and who owns the decision.

## 10. How Do Policy and Specification Work Together?

A **Specification** typically represents an evaluable condition over an object or context. It answers "does this object satisfy the condition?".

Examples:

- Does the order reach the free shipping threshold?
- Does the customer belong to the discount-eligible segment?
- Is the contract currently within its effective period?

A Policy typically expresses the decision rule or handling behavior when conditions hold. Specifications can serve as components inside a policy.

```java
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);
}

public final class MinimumOrderTotalSpecification
        implements Specification<OrderPricingContext> {

    private final Money minimum;

    public MinimumOrderTotalSpecification(Money minimum) {
        this.minimum = minimum;
    }

    @Override
    public boolean isSatisfiedBy(OrderPricingContext context) {
        return context.total().isAtLeast(minimum);
    }
}
```

A policy can compose multiple specifications:

```java
public final class MemberFreeShippingPolicy {
    private final Specification<OrderPricingContext> minimumTotal;
    private final Specification<OrderPricingContext> memberOnly;
    private final Specification<OrderPricingContext> supportedZone;

    public boolean isEligible(OrderPricingContext context) {
        return minimumTotal.isSatisfiedBy(context)
                && memberOnly.isSatisfiedBy(context)
                && supportedZone.isSatisfiedBy(context);
    }
}
```

This illustrates collaboration, not a rule that every condition requires its own class. When conditions are simple and used once, inline expressions inside the policy can be more readable.

## 11. Placing Policies in the Right Bounded Context and Layer

A business policy belongs in the bounded context that owns the rule. Sales pricing policies should not live in the warehouse context merely because inventory valuation needs prices. Other contexts can receive outcomes or contracts rather than sharing internal policy implementations directly.

Across application layers, distinguish:

- **Domain policy:** business rules, such as `CreditApprovalPolicy`.
- **Application selection/orchestration:** selecting and invoking the policy in a use case, such as an application service loading an application and requesting evaluation.
- **Infrastructure configuration:** reading parameters, connecting data sources, or wiring implementations.

Never let domain policies read config files, call HTTP endpoints, or query specific databases. If a rule needs external data, the application layer fetches it via ports and passes a snapshot to the policy, or the domain model uses a domain-meaningful abstraction when truly warranted.

### 11.1. Time-Varying Policies

Some policies vary by date, contract, or version. Outcomes should be tied to the evaluation timestamp and applied policy version. For example, a confirmed order must retain a price snapshot or policy reference to explain historical outcomes after price tables change.

Never recalculate history with today's policy if the business requires preserving conditions active at transaction time. You may need `effectiveFrom`, `effectiveTo`, `policyVersion`, or parameter snapshots.

### 11.2. Do Not Turn Every Rule into Dynamic Configuration

Core business rules belong explicitly in code alongside tests. Moving everything into configuration tables or dynamic expressions can weaken control, complicate reviews, and blur policy ownership.

Make only values that truly require operational or temporal adjustment configurable. Changes that alter semantics require proper governance, versioning, and auditing.

## 12. Testing Policies and Strategies

Separating policies and strategies enables testing each rule independently. Each implementation should have examples covering applicability conditions, expected results, and edge cases.

### 12.1. Testing Individual Strategies

For `StandardShippingFeeStrategy`, test:

- Base fees per zone.
- Zero or invalid weights.
- Measurement units and rounding rules.
- Currency mismatches.
- Values exceeding weight brackets.

For `ExpressShippingFeeStrategy`, also test surcharges and zones where express shipping is unsupported.

### 12.2. Testing Policy Selection

Resolvers should be tested for:

- Exactly one matching policy.
- No matching policy.
- Multiple matching policies.
- Priority or exclusion rules.
- Policies expired at the requested timestamp.

When multiple policies match yet only one result is allowed, tests must verify either the deterministic winner or rejection of the ambiguous setup.

### 12.3. Testing with Business Examples

Domain experts and engineers can build decision tables together:

| Segment | Order Meets Threshold | Supported Zone | Free Shipping Result |
| --- | --- | --- | --- |
| Member | Yes | Yes | Yes |
| Member | No | Yes | No |
| Member | Yes | No | No |
| Guest | Yes | Yes | No |

Such tables validate rules before coding and convert directly into test cases. If additional factors apply (such as product types or campaign dates), extend the table accordingly.

## 13. When NOT to Use Policy or Strategy

Do not create abstractions just to eliminate every conditional statement. Simpler structures often suffice when:

- There are only one or two short, stable, non-duplicated branches.
- The check is simple validation rather than a rule with independent meaning.
- Branches perform unrelated behaviors and do not share a common contract.
- Adding an interface and multiple classes forces readers across files for a trivial rule.
- Variants do not change independently and need no separate testing.

For example, checking `quantity > 0` inside a value object does not need a `PositiveQuantityPolicy` if it carries one simple, stable meaning.

Similarly, a `switch` over a status enum can be ideal when expressing a clear state machine covering all states and behaviors. Do not replace every state transition with scattered strategies if doing so obscures the full lifecycle.

## 14. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Creating a strategy for every `if` branch | Class proliferation and hard-to-trace simple flows | Extract only when real variants and change drivers exist |
| Naming classes `DefaultStrategy` or `Processor` | Fails to express business rules | Use names describing the specific policy or calculation |
| Using an overly generic interface | Implementations need unrelated params or type checks | Model shared behavior and inputs accurately |
| Selecting strategies with `switch` in many places | Selection rules remain scattered | Centralize lookup or selection in a resolver/registry |
| Relying on implicit registration order | Behavior shifts when DI or config order changes | Model priority explicitly or reject ambiguity |
| Mixing policies with API calls and persistence | Domain rules couple to infrastructure | Separate domain decisions from orchestration and adapters |
| Stacking all policies without defining order | Incorrect or unexplainable totals | Define pipeline order, priority, and exclusion rules |
| Making every parameter dynamic configuration | Hard to review and govern policy changes | Separate code rules from governed config parameters |
| Not saving applied policy version | Cannot explain historical outcomes | Persist policy version or required snapshots |
| Confusing Policy, Strategy, and Specification | Misnamed models and tangled responsibilities | Distinguish decision, algorithm, and condition |

## 15. Process for Converting Conditionals into Policy/Strategy

When encountering scattered conditional branches in existing code or new designs, follow these steps.

### Step 1: Collect Existing Branches

Document the condition, behavior, and result of each branch. Find every place duplicating the same rule. Avoid extracting classes until you understand the full behavior.

### Step 2: Identify the Common Operation

Phrase it in one business sentence, such as "calculate shipping fee for a delivery request" or "evaluate buyer credit eligibility." If there is no single shared operation, the branches may belong to different use cases.

### Step 3: Separate Variants from Parameters

Identify what differs algorithmically versus what is merely input data, applicability conditions, or validation. Avoid creating classes for each parameter combination.

### Step 4: Choose the Right Concept

Decide whether it is a policy, strategy, specification, or entity/value-object behavior. Name it using Ubiquitous Language within its bounded context.

### Step 5: Define a Small, Meaningful Contract

Choose required inputs, outputs, and domain errors. Use value objects or result types to carry units and semantics instead of opaque technical parameters.

### Step 6: Separate Implementations and Selection Point

Move variants into separate implementations. Centralize selection in a factory, resolver, or registry. If selection involves business rules, model that decision explicitly.

### Step 7: Define Composition Rules

If multiple policies can apply together, specify order, priority, exclusions, and limits. Never rely on uncontrolled collection or initialization order.

### Step 8: Test Each Variant and Selection Logic

Write tests for implementations, the resolver, zero-match and multi-match cases, and edge cases. Confirm results against expert-reviewed decision tables.

### Step 9: Re-Evaluate Complexity

After refactoring, verify that adding a variant no longer requires modifying callers, class counts remain reasonable, and the flow stays readable. If the abstraction reduces readability without curbing ripple changes, simplify it.

## 16. Practical Principles

When choosing policy or strategy objects over conditional branches, remember:

- **Start from business rules.** Understand what varies before designing an interface.
- **Distinguish Policy, Strategy, and Specification.** Decisions, interchangeable algorithms, and conditions play distinct roles.
- **Separate true variants from parameters.** Never create classes for every data combination.
- **Name using Ubiquitous Language.** Names should clarify the operation and scope inside the bounded context.
- **Use meaningful contracts.** Inputs and outputs should be domain types with explicit units and semantics.
- **Centralize selection.** Use an appropriate resolver, factory, or registry; avoid repeating `switch` blocks.
- **Define priority and composition explicitly.** Never depend on implicit ordering when multiple policies apply.
- **Keep policies in the right layer.** Domain rules do not directly call frameworks, databases, or external APIs.
- **Test variants and selection decisions.** Use domain examples and decision tables.
- **Do not overuse abstractions.** A small, stable conditional can be clearer than multiple strategy classes.
- **Record policy audit trails when needed.** Historical outcomes must be explainable by applied policy or version.

Policy objects and the Strategy Pattern transform multi-variant conditionals into named behaviors with clear contracts and responsibilities. When variation points are properly identified, callers simply request a business operation while selection and execution are governed at an intentional boundary. This reduces duplicated logic, makes individual rules testable, and keeps the model aligned with domain language—while still requiring restraint so simple checks do not turn into an over-engineered class hierarchy.

## 17. Self-Check Questions

1. Why can scattered conditional branches cause the same policy to be applied inconsistently across places?
2. Distinguish Policy, Strategy Pattern, and Specification using a shipping fee calculation example.
3. What signs indicate a set of `if/else` branches has become a variation point worth extracting?
4. Why is it important to distinguish algorithmic variants from input parameters and applicability conditions?
5. What information should a `ShippingFeeStrategy` contract express?
6. How do a registry, a factory, and a resolver differ when selecting an implementation?
7. What are the risks of calling `findFirst()` based on implicit registration order?
8. When multiple policies apply together, what composition rules must the team define?
9. Why should a domain policy not directly invoke an HTTP client or database?
10. When should you keep `if/else` or `switch` instead of introducing a policy or strategy object?
11. How do you test cases where zero policies or multiple policies match?
12. Pick a conditional branch in your domain, identify its variants, propose policy/strategy names, define input/output contracts, and specify how implementations are selected.
