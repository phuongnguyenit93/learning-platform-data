# Limiting Rule-Engine Complexity When Needs Are Still Simple

In Domain-Driven Design (DDD), **Policy** and **Specification** help express business rules cleanly, testably, and reusably. However, not every condition needs a Policy class, a dedicated Specification, AND/OR combinators, a DSL, or a rule engine. When requirements involve only a few stable conditions used in a single place, a method with an `if` or `switch` statement is often the clearest design.

What matters is matching structural complexity to actual problem complexity. Starting with direct rules does not mean neglecting design; it means keeping the model simple when abstraction has no real justification yet. When rules begin changing frequently, get reused in multiple places, branch into multiple variants, or require independent configuration and explanation, the team can gradually extract Policies, Specifications, or dedicated rule-management mechanisms.

## 1. Why Limit Rule Machinery?

Rule machinery can include numerous Policy classes, Specifications, interfaces, factories, registries, rule evaluators, configurations, and condition combinators. These components earn their keep when the domain truly has rich rules and variations. When needs are small, however, they impose more cost than value.

For example, suppose an application currently allows cancelling an order only when its status is `DRAFT` or `CONFIRMED`. Creating:

- A `CancellationPolicy` interface.
- `DefaultCancellationPolicy`.
- `OrderCanBeCancelledSpecification`.
- `SpecificationEvaluator`.
- `RuleRegistry`.
- `RuleFactory`.

just to check two statuses forces readers through half a dozen classes to understand a trivial condition. Adding abstractions adds no clarity if the names and structure introduce no new meaning.

Limiting rule machinery helps:

- **Reduce cognitive overhead:** the team focuses on business rules instead of internal framework plumbing.
- **Keep flows readable:** readers see the condition and outcome right at the decision point.
- **Avoid speculative abstractions:** no need to maintain interfaces, factories, and config serving a single case.
- **Lower testing cost:** simple rules can be tested directly.
- **Avoid inventing pseudo-languages:** avoid turning a couple of conditions into a complex DSL that domain experts never use.
- **Preserve a clear evolution path:** as complexity grows, rules can be extracted incrementally rather than pre-building a generic platform.

The goal is not to reject Policies or Specifications. The goal is to introduce them only when they make the model easier to understand, modify, or verify.

## 2. Start with Direct Rules

When a rule has few conditions, is stable, belongs to a single object, and is used in one place, keep it close to the behavior responsible for it.

For example, an order can only be cancelled before shipping:

~~~java
public void cancel(CancellationReason reason) {
    if (status != OrderStatus.DRAFT
            && status != OrderStatus.CONFIRMED) {
        throw new IllegalStateException("This order cannot be cancelled");
    }

    this.cancellationReason = Objects.requireNonNull(reason);
    this.status = OrderStatus.CANCELLED;
}
~~~

This is a solid representation when cancellation rules belong to the `Order` lifecycle and have no variants. The Aggregate Root protects state; callers cannot bypass the condition by setting `status` directly.

### 2.1. Simple Conditionals Are Not Bad Design

Signs that direct conditionals are sufficient:

- The rule consists of one or a few easily readable conditions.
- The rule belongs to a single Entity, Aggregate, or Domain Service.
- Only one rule variation exists in the current scope.
- The rule rarely changes and does not need business-user configuration.
- Dynamic combination of multiple conditions is not needed.
- Detailed per-condition explanations beyond an appropriate message are unnecessary.

Example:

~~~java
public boolean canConfirm() {
    return status == OrderStatus.DRAFT && !lines.isEmpty();
}
~~~

If this is the only confirmation condition and it has meaning only inside `Order`, such a method is enough. There is no reason to create a Specification merely because a condition can be written as a boolean expression.

### 2.2. Keep Rules on Their True Owner

Simplicity does not mean dumping conditions into controllers or Application Services. If a condition protects an Aggregate invariant, keep it inside the Aggregate Root. If a rule belongs to a Value Object, place it in the Value Object. If a policy spans multiple concepts and does not naturally belong to one object, consider a Domain Service.

For instance, the rule that an order needs at least one line item before confirmation belongs to `Order`. Calculating shipping fees by zone and delivery method may belong to `ShippingCostPolicy` or a Domain Service when it does not belong to any single object.

## 3. Distinguishing Policy, Specification, and Rule Engine

These three concepts relate to rules yet solve different problems. Understanding their differences prevents building oversized machinery.

| Concept | Question It Answers | Typical Form |
| --- | --- | --- |
| Policy | Under which policy is an action or decision carried out? | A named rule or strategy that may return an outcome or decision. |
| Specification | Does this object or situation satisfy a condition? | A predicate that can be evaluated, composed, or reused. |
| Rule Engine | How do we manage and evaluate a set of rules that evolve independently of application code? | Rule evaluator, configuration, priority ordering, conditions, and actions. |

### 3.1. Policy Expresses Decision-Making

A Policy typically describes a business policy, such as:

- Order cancellation policy.
- Shipping fee policy.
- Credit approval policy.
- Inventory allocation policy.
- Discount application policy.

A Policy can be as simple as a method on an Entity or Domain Service. Only when a policy needs its own identity, variants, configuration, or independent reuse does it require a dedicated abstraction.

### 3.2. Specification Expresses Conditions

A Specification typically answers whether an object satisfies a condition. Examples:

- Is the order eligible for cancellation?
- Is the customer eligible for the promotion?
- Can the product be sold in this region?
- Is the request within approval limits?

A Specification is helpful when a predicate carries independent meaning, is reused, or needs composition with other predicates. If a condition is checked once and is very short, an `if` is clearer.

### 3.3. Rule Engines Are for Complex Rule Sets

A Rule Engine fits when an organization must manage many rules independently of software release cycles—for example:

- Multiple business teams manage rules within controlled boundaries.
- Rules have effective dates, regions, products, or customer segments.
- Rules involve precedence, conflicts, or combining many conditions and actions.
- Versions, authors, reasons, and evaluation histories must be recorded.
- Decisions require detailed explanations.
- The volume of rules and variants exceeds what normal source code can reasonably manage.

Rule Engines carry significant costs: rule configuration languages, validation, versioning, testing, observability, security, and conflict resolution. Never introduce a rule engine simply for a handful of `if` statements.

## 4. Example: Checking Order Cancellation Conditions

Suppose the current policy is very simple:

- `DRAFT` orders can be cancelled.
- `CONFIRMED` orders can be cancelled if not yet handed over to shipping.
- `SHIPPED` or `DELIVERED` orders cannot be cancelled via this flow.

### 4.1. Simple Version

~~~java
public final class Order {
    private OrderStatus status;
    private ShipmentId shipmentId;

    public void cancel(CancellationReason reason) {
        boolean canCancel =
                status == OrderStatus.DRAFT
                || (status == OrderStatus.CONFIRMED && shipmentId == null);

        if (!canCancel) {
            throw new IllegalStateException("Order cannot be cancelled");
        }

        status = OrderStatus.CANCELLED;
    }
}
~~~

This is sensible when the policy is stable and used only by `Order`. No extra interface or condition evaluator is needed.

### 4.2. When Should It Be Extracted into a Policy?

Suppose rules start evolving:

- Pre-order items have different cancellation deadlines than in-stock items.
- Cash-on-delivery orders may be cancelled after confirmation under certain rules.
- Enterprise orders require manager approval.
- Certain sales channels apply custom rules.
- Policies vary by contract or region.

Once these variations become named, separately managed business policies, you can extract:

~~~java
public interface OrderCancellationPolicy {
    CancellationDecision evaluate(OrderCancellationContext context);
}
~~~

~~~java
public record CancellationDecision(
        boolean allowed,
        String reasonCode
) {}
~~~

The Application or a Domain Service can select the appropriate policy by order type and context. `Order` still enforces its internal invariants when executing `cancel`.

Avoid embedding policy selection inside `Order` if doing so forces the Aggregate to know about system configurations, sales channels, or deployment details. Distinguish domain facts from orchestration choices.

### 4.3. Do Not Hand Over All Responsibility to the Policy

The Policy evaluates cancellation eligibility, while the Aggregate still protects its state and transitions. A poor design lets the Policy mutate `Order.status` or edit private fields through public setters.

A clean flow looks like:

1. Application loads `Order` and required data.
2. Policy evaluates eligibility per business policy.
3. If allowed, Application invokes `order.cancel(reason)`.
4. `Order` verifies its own invariants and transitions state.
5. Application saves the Aggregate.

If evaluated conditions depend directly on `Order`'s internal state, pass an immutable context produced by the Aggregate or let the Aggregate perform checks it owns. Avoid maintaining two sources of truth that can drift apart.

## 5. Example: Specification Only When the Predicate Has Independent Value

Suppose a store defines customer loyalty eligibility:

- Account is active.
- Customer email is verified.
- 12-month spend meets a threshold.

If used in only one place, write:

~~~java
public boolean isEligibleForLoyaltyBenefit(Customer customer) {
    return customer.isActive()
            && customer.emailVerified()
            && customer.spendInLast12Months()
                    .isAtLeast(new Money(new BigDecimal("10000000"), "VND"));
}
~~~

If this condition appears across multiple use cases, carries independent meaning, and needs to be combined with other conditions, a Specification becomes useful:

~~~java
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);
}
~~~

~~~java
public final class EligibleForLoyaltyBenefit
        implements Specification<Customer> {

    private final Money minimumSpend;

    public EligibleForLoyaltyBenefit(Money minimumSpend) {
        this.minimumSpend = minimumSpend;
    }

    @Override
    public boolean isSatisfiedBy(Customer customer) {
        return customer.isActive()
                && customer.emailVerified()
                && customer.spendInLast12Months().isAtLeast(minimumSpend);
    }
}
~~~

This Specification has a clear domain name and can be unit-tested independently. Still, introducing a generic `Specification` interface pays off only when multiple specifications genuinely need the same contract.

### 5.1. Composing Specifications

When multiple conditions need to be combined dynamically, you can add AND, OR, and NOT combinators:

~~~java
public final class AndSpecification<T> implements Specification<T> {
    private final Specification<T> left;
    private final Specification<T> right;

    public AndSpecification(
            Specification<T> left,
            Specification<T> right
    ) {
        this.left = left;
        this.right = right;
    }

    @Override
    public boolean isSatisfiedBy(T candidate) {
        return left.isSatisfiedBy(candidate)
                && right.isSatisfiedBy(candidate);
    }
}
~~~

This is an example of Composite Specification. Add composition machinery only when the team genuinely has reusable independent conditions combined in multiple ways. For a single three-part predicate, wrapper classes inflate type counts without adding value.

### 5.2. Specifications for Querying vs. In-Memory Evaluation

Some Specification designs use the same concept for both:

- Evaluating an object already loaded in memory.
- Translating conditions into database queries.

These two goals can diverge considerably. Never assume every Specification can translate into SQL or ORM expressions. For querying, a separate query object or query service often suffices; for domain rules, an in-memory predicate is usually enough.

## 6. Signs That Abstraction Is Finally Warranted

There is no fixed threshold of conditions or lines of code dictating when to extract a Policy or Specification. Watch the cost of change and comprehension instead.

| Signal | What May Be Needed | Reason |
| --- | --- | --- |
| Same rule copied across multiple places | Shared domain method or Policy | Avoid divergent interpretations |
| Rule has multiple named business variants | Policy or Strategy | Each variant can be understood and tested separately |
| Predicate is reused and composed | Specification | Condition carries independent meaning |
| Rule changes frequently by time or region | Config-backed or versioned Policy | Separate policy data from stable logic |
| Non-developers need to edit rules | Controlled configuration or Rule Engine | Changes governed by an independent workflow |
| Decisions require explanation and history | Decision result, audit, or Rule Engine | Trace applied rules and inputs |
| Rules have precedence and conflicts | Dedicated rule evaluator | Conflict resolution must be explicit |

A single signal does not automatically justify a Rule Engine. For example, a configurable threshold does not need a rule engine; a validated configuration table with effective dates is often enough.

## 7. Evolve Incrementally Instead of Building Machinery Upfront

A safe approach starts with direct rules and upgrades only upon concrete evidence of complexity.

### Stage 1: Local Rule

Place the condition inside the owning Entity, Value Object, or Domain Service method. Use clear naming and test key cases.

Example: `Order` checks its current state before allowing cancellation.

### Stage 2: Extract a Named Method

When a condition grows long or hard to read, extract a private or domain-named query method:

~~~java
private boolean canBeCancelledBeforeShipment() {
    return status == OrderStatus.DRAFT
            || (status == OrderStatus.CONFIRMED && shipmentId == null);
}
~~~

This stays simple without creating a separate abstraction.

### Stage 3: Extract a Policy or Specification

When a rule is reused, gains variants, or needs independent testing and management, extract it into a clearly named Policy or Specification. Extract only the rule that carries shared meaning; avoid building a generic framework prematurely.

### Stage 4: Externalize Policy Data to Configuration

If only parameters such as thresholds, rates, or deadlines change, store them in typed, validated configuration with clear effective periods. There is no need to move entire logic into a rule language.

Example:

~~~java
public record LoyaltyPolicyConfig(
        Money minimumAnnualSpend,
        BigDecimal discountRate,
        LocalDate effectiveFrom,
        LocalDate effectiveUntil
) {}
~~~

Track which configuration version applied to each decision so existing transactions are not unexpectedly recalculated under newer policies.

### Stage 5: Rule Engine When Rule Governance Becomes a Requirement

Consider a Rule Engine only when the organization genuinely requires:

- Numerous rules managed by business roles.
- Rule changes decoupled from deployment cycles.
- Versioning, effective dates, and change histories.
- Priority ordering or conflict resolution.
- Decision explainability and rule traceability.
- Safe testing, approval, and rollout of rule configurations.

This is a product and operational capability, not merely adding a library.

~~~mermaid
flowchart TD
    A[New business rule arises] --> B{Simple and local rule?}
    B -->|Yes| C[Keep condition in Entity or Domain Service]
    B -->|No| D{Independent meaning or reused?}
    D -->|Yes| E[Extract Policy or Specification]
    D -->|No| F[Clarify responsibilities and data]
    E --> G{Only parameters change?}
    G -->|Yes| H[Put parameters in controlled configuration]
    G -->|No| I{Need to govern many rules independently?}
    I -->|No| J[Keep Policy/Specification in code]
    I -->|Yes| K[Evaluate Rule Engine and governance workflow]
~~~

## 8. Configuration Is Not Synonymous with a Rule Engine

A common mistake is assuming every changeable rule requires a rule engine. In reality, several tiers of solutions exist:

| Need | Usually Sufficient Solution |
| --- | --- |
| Fixed threshold in a policy | Named constant in the Domain |
| Threshold varying by environment | Typed, validated configuration |
| Rate varying over time | Policy table with effective date and version |
| Choosing among a few known strategies | Strategy or Policy implementations |
| Combining multiple independently meaningful predicates | Specification with modest composition |
| Business users authoring complex conditions and actions | Rule Engine with governance, testing, and auditing |

For example, if the GOLD discount changes from 7% to 8%, versioned configuration handles it. When business users must author rules like "customers in region A, buying product group B, with subtotal in range C, deduct D if E holds, deduct F if G holds" with varying precedence and effective dates, needs approach a rule engine.

### 8.1. Configuration Must Be Validated

Even simple configuration requires checks:

- Are values within valid bounds?
- Is the start date before the end date?
- Are there overlapping effective periods?
- Are currencies or measurement units consistent?
- When configuration is missing, does the system fall back to a default or reject?
- Does an in-flight decision use a single consistent policy version?

Avoid reading raw configuration ad hoc everywhere and letting each class interpret it differently. Parse configuration into a typed object and pass it to the component applying the policy.

## 9. Managing Multiple Variants Without Building a Premature Framework

When there are a few clear variants, Strategy/Policy suffices. Example:

~~~java
public interface ShippingCostPolicy {
    Money calculate(Shipment shipment, Destination destination);
}
~~~

~~~java
public final class FlatRateShippingPolicy implements ShippingCostPolicy {
    private final Money rate;

    public FlatRateShippingPolicy(Money rate) {
        this.rate = rate;
    }

    @Override
    public Money calculate(Shipment shipment, Destination destination) {
        return rate;
    }
}
~~~

~~~java
public final class WeightBasedShippingPolicy implements ShippingCostPolicy {
    private final Money pricePerKilogram;

    public WeightBasedShippingPolicy(Money pricePerKilogram) {
        this.pricePerKilogram = pricePerKilogram;
    }

    @Override
    public Money calculate(Shipment shipment, Destination destination) {
        return pricePerKilogram.multiply(shipment.totalWeightInKilograms());
    }
}
~~~

Both implementations are named after specific policies. The application or a simple factory selects the implementation by service type. Dynamic registries, rule parsers, or DSLs are unnecessary while variants are few and code-controlled.

As variants grow, first examine where they truly differ. Perhaps they only differ by parameters, perhaps they are independent policies, or perhaps distinct conditions were tangled into one policy. Choose the smallest structure reflecting that difference.

## 10. Avoid Overusing Specifications

Specification is a useful pattern, yet easily over-applied:

### 10.1. Wrapping a Simple `if` Through Many Layers

If checking a single condition requires traversing a factory, interface, implementation, and evaluator, the abstraction costs too much. Keep the expression where it naturally belongs.

### 10.2. Turning Every Predicate into a Specification

Not every boolean method needs its own class. A single-use internal check can be a private method or clearly named query method.

### 10.3. Specifications Knowing Too Much About Infrastructure

A domain Specification should not depend on `EntityManager`, SQL, or HTTP. If external data must be checked, the application loads it first or uses a clean abstraction; do not turn Specifications into ad-hoc query runners.

### 10.4. Combining Conditions Without Clear Meaning

A complex AND/OR expression may be technically valid yet opaque to the business. Name meaningful condition groups—such as `EligibleForPremiumShipping`—rather than making readers decode a deep boolean tree.

### 10.5. Mixing In-Memory Specifications with Database Queries

A Java predicate does not automatically translate to SQL. For complex querying needs, design a dedicated query model rather than promising every Specification runs everywhere.

## 11. Testing Rules at the Right Level

Higher abstraction does not automatically produce better tests. Tests should focus on business behavior and edge cases.

For direct conditions:

- Verify allowed states.
- Verify rejected states.
- Verify state remains unchanged when an action fails.

For Policies:

- Test each policy variant.
- Test thresholds, exceptions, and outcomes.
- Test versions or effective timestamps if applicable.

For Specifications:

- Test true and false predicates.
- Test AND/OR/NOT operations if actually used.
- Test edge cases and missing data.

For Rule Engines:

- Test individual rules and combined rule sets.
- Test priority ordering, conflicts, and no-match handling.
- Test versioning, approvals, and configuration rollback.
- Test decision explainability for why an outcome was chosen.
- Test performance and resource limits under large rule sets.

Example JUnit test for direct order cancellation rules:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class OrderCancellationTest {
    @Test
    void draftOrderCanBeCancelled() {
        Order order = Order.draft(new OrderId("ORD-1"));

        order.cancel(new CancellationReason("Customer request"));

        assertEquals(OrderStatus.CANCELLED, order.status());
    }

    @Test
    void shippedOrderCannotBeCancelled() {
        Order order = Order.shipped(
                new OrderId("ORD-2"),
                new ShipmentId("SHP-1")
        );

        assertThrows(
                IllegalStateException.class,
                () -> order.cancel(new CancellationReason("Customer request"))
        );
        assertEquals(OrderStatus.SHIPPED, order.status());
    }
}
~~~

Factories and data types in the example are assumed to belong to the `Order` model. What matters is that tests validate the business policy regardless of whether the rule sits in an `if` statement or a Specification class.

## 12. Common Mistakes

### 12.1. Building a Rule Engine Before It Is Needed

A few stable conditions do not warrant a rule management system, DSL, or config UI. Start with simple domain code and observe the cost of change.

### 12.2. Abstracting Just to Avoid `if/else`

`if/else` is not inherently bad. When a condition is short, well-named, and placed in the right owner, it can be the clearest expression of a rule.

### 12.3. Moving Rules to Configuration Without Governance

Allowing direct database edits to thresholds or conditions without validation, versioning, permissions, and auditing introduces greater risk than keeping rules in code.

### 12.4. Creating One Generic Policy for Unrelated Rules

A `BusinessPolicy` class with dozens of unrelated methods yields no clarity. Group by meaningful domain concepts.

### 12.5. Confusing Policy with Specification

A Policy typically expresses decision-making or policy-driven behavior; a Specification expresses a condition. They can work together, yet not every rule must be forced into one pattern.

### 12.6. Letting Application Services Own All Domain Conditions

When a condition protects an Aggregate invariant, enforce it in the Aggregate. The Application layer can gather data and select policies, yet should not be the sole guardian of valid state.

### 12.7. Letting Policies Mutate Aggregates Directly

A Policy should return a decision or business outcome. The Aggregate retains control over state changes through its own behavior.

### 12.8. Not Clarifying Who Owns the Policy

A rule may touch multiple Bounded Contexts. Identify which Context owns its meaning and decision; avoid shared rule libraries that blur language boundaries.

## 13. Process for Deciding Design Complexity

When encountering a new rule, ask:

1. Which Aggregate or Value Object owns this rule?
2. Is it a short, stable condition used in only one place?
3. If long, can extracting a named method clarify its meaning?
4. Is the rule reused or split into named business variants?
5. Is it a Policy-based decision or a predicate suited to a Specification?
6. Do only parameters change, or do logic and rule structure also change?
7. Who needs to change the rule: developers or business users?
8. Are versioning, effective dates, auditing, explainability, and approvals required?
9. Do the operational costs of a Rule Engine outweigh the value it provides?

Possible outcomes include:

- Keep `if/else` or `switch` inside the model.
- Extract a clearly named method.
- Extract a Policy or Domain Service.
- Create a Specification when the predicate holds independent meaning.
- Use typed, versioned configuration.
- Adopt a Rule Engine when rule governance becomes an explicit requirement.

You do not need to climb every level. Pick the simplest level satisfying current needs while keeping a clean path to evolve.

## 14. Checklist for Limiting Rule Machinery

- [ ] The rule resides on its true business owner.
- [ ] Simple conditions are not wrapped in unnecessary layers.
- [ ] `if/else` or `switch` is used when it is the clearest expression.
- [ ] Policies are extracted only when independent policy semantics or variants exist.
- [ ] Specifications are extracted only when predicates warrant reuse or composition.
- [ ] Rule Engines are considered only when independent rule governance is needed.
- [ ] Configuration is typed, validated, versioned, and time-bounded when applicable.
- [ ] Aggregates continue protecting their invariants.
- [ ] Rules are tested for satisfied, unsatisfied, and boundary cases.
- [ ] Decisions are explainable at an appropriate level of detail.
- [ ] Operational overhead of abstractions does not exceed their value.
- [ ] Rules can be extracted incrementally if complexity grows.

## 15. Conclusion

DDD provides Policy and Specification to model business rules, yet does not demand turning every condition into an object or part of a rule engine. When a rule is short, stable, and scoped to one Aggregate, a direct method is usually clearest. When policies gain variants, reuse, or independent governance needs, extracting Policies or Specifications makes sense. Typed configuration handles many parameter-only changes; a Rule Engine is warranted only when the organization must govern complex rule sets through a dedicated workflow.

Let domain complexity guide your level of abstraction. Start simple, place rules on the right owner, test behavior thoroughly, and introduce structure only upon concrete signals. That keeps the model readable today while remaining adaptable as business needs evolve.
