# Business Policy: Named Decision-Making Rules

In Domain-Driven Design (DDD), many business behaviors are more than simple checks on an entity. A business may have policies for determining discount levels, credit approval conditions, order processing priority, shipping method selection, or refund eligibility. These decisions often depend on multiple pieces of data and may change by strategy, effective date, or customer segment.

A **Business Policy** is a meaningful decision-making rule in the domain that is explicitly named and modeled. Instead of letting multiple services write similar `if/else` branches independently, the team encapsulates the decision into an abstraction with domain-oriented language, clear inputs, and understandable outcomes. The application or aggregate uses the policy to make a decision; the domain still protects invariants that must never be violated.

A policy can be represented as an object, a domain service, or a composable set of rules. Not every condition needs its own class. Extract a policy only when its name, likelihood of change, complexity, or reuse makes it a business concept worth managing explicitly.

## 1. What Is a Business Policy?

A business policy describes how an organization makes a decision in a given situation. It answers the question: **given this context and data, what should the business allow, reject, select, or calculate?**

Examples:

- Which discount rate applies to a Gold-tier customer?
- Is an order eligible for free shipping?
- Does a loan application meet automatic approval criteria?
- When inventory is scarce, which order is prioritized for allocation first?
- How much is refunded when a customer cancels a service at a specific time?
- Which transactions need to be routed to manual review?

These questions do not necessarily belong to a single entity. They may need to combine customer details, products, orders, timestamps, contracts, or currently effective policies.

### 1.1. Characteristics of a Good Policy

A business-meaningful policy typically has the following characteristics:

- **A name expressing the decision:** for example, `ShippingEligibilityPolicy`, `CreditApprovalPolicy`, `DiscountPolicy`.
- **A clear scope of applicability:** indicating which transaction types, customers, products, or situations it applies to.
- **Explicit inputs:** receiving only the data required to make the decision.
- **Explicit outputs:** returning a decision, a calculated amount/rate, or rejection reasons.
- **A business owner:** a domain expert or authorized role who can explain and validate the rule.
- **Controlled changeability:** when a policy changes, the team knows where to update it, which version is effective, and which test cases need adjustment.

Not every policy needs to be swappable across multiple implementations. A simple, stable rule can be expressed directly inside an aggregate. A policy abstraction is useful when the decision has a distinct identity or can vary independently.

## 2. Why Name and Model a Policy?

Suppose multiple use cases need to determine a customer's discount. Initially, each service might write its own logic:

```java
if (customer.isGold()) {
    discount = total.multiply(new BigDecimal("0.10"));
} else if (customer.isSilver()) {
    discount = total.multiply(new BigDecimal("0.05"));
} else {
    discount = BigDecimal.ZERO;
}
```

Over time, this rule gets duplicated across checkout, quoting, order processing, and customer loyalty workflows. One place adds an exception for promotional products, while another forgets to update. The system ends up making different decisions for the same customer in the same situation.

When modeled as `CustomerDiscountPolicy`, the team can:

- Share a single decision definition across use cases with the same semantics.
- Give it a name that domain experts and developers can discuss together.
- Test tiers, exceptions, and monetary boundaries in one centralized place.
- Change the policy without hunting down and editing scattered conditional branches.
- Record the decision reason to explain it to users or operations staff.

### 2.1. Policies Make Rules Discussable

A technical conditional like `if (score >= 720 && debtRatio < 0.4)` does not communicate its business intent on its own. A policy named `AutomaticCreditApprovalPolicy` indicates that this is the automatic credit approval decision. The team can discuss who it applies to, which data is authoritative, which thresholds are allowed to change, and which cases should be routed to a specialist.

Policy names should use terminology that domain experts recognize. Avoid generic names like `RuleManager`, `BusinessHelper`, or `CommonValidator` if they do not state clearly which decision is being modeled.

## 3. Distinguishing Policy, Invariant, Specification, and Validation

These concepts are related, yet they solve different questions. Distinguishing them helps avoid misplacing responsibilities.

| Concept | Primary Question | Example |
|---|---|---|
| **Invariant** | What must always remain true for domain state to be valid? | Available stock quantity must never be negative |
| **Policy** | In this context, what business decision should be made? | Gold customers receive 10% off eligible product groups |
| **Specification** | Does an object satisfy a defined condition? | Is the customer eligible for installment payment? |
| **Input validation** | Does input data match basic format and bounds? | Valid email format, non-negative page size |
| **Authorization** | Does the current actor have permission to perform the action? | Is the staff member authorized to approve this application? |

### 3.1. Policy vs. Invariant

An invariant protects state validity. It must not be bypassed simply because a policy changes. A policy may decide a discount rate or priority rule, while the aggregate still enforces invariants such as a non-negative order total or valid order state transitions.

For example, a policy decides whether a customer gets a 10% or 5% discount. The `Order` aggregate still ensures that the discount does not exceed the total merchandise value according to order rules. The policy provides the decision; the aggregate validates and applies that decision so the resulting state stays valid.

### 3.2. Policy vs. Specification

A specification typically represents a predicate: whether an object or dataset satisfies a condition. For instance, `EligibleForInstallmentSpecification` can return `true/false`.

A policy usually has a broader scope: it can choose among multiple outcomes, compute an applicable value, decide the next step, or return reasons. A policy may use one or more specifications as conditions.

Example:

```java
boolean eligible = eligibleForInstallment.isSatisfiedBy(application);
```

compared with:

```java
CreditDecision decision = creditApprovalPolicy.decide(application);
```

`CreditDecision` might be `APPROVE`, `REJECT`, or `MANUAL_REVIEW`, along with reason codes and a proposed limit. Use a specification when the question is "does it satisfy the condition?"; use a policy when you need to express a business decision with a richer outcome.

### 3.3. Policy vs. Validation

Validation typically checks the basic correctness of incoming data, such as required fields, date formats, or quantities greater than 0. A policy uses valid data to make a business decision.

For example, `quantity = -1` is invalid input. An order with a valid quantity that exceeds the maximum purchase limit under a promotion is a business decision belonging to `PurchaseLimitPolicy`.

## 4. Placing Policies in the Right Layer of the Model

Not every policy belongs in the domain layer. Placement depends on the nature of the decision.

### 4.1. Domain Policy

If a rule expresses business knowledge and can be stated independently of protocols or frameworks, it belongs in the domain. A policy can be a domain service or an object with a clear interface.

Examples: policies for calculating discounts by customer tier and product category; refund eligibility policies; policies for determining initial credit limits.

### 4.2. Application Policy

Some decisions orchestrate how a use case executes rather than expressing core domain rules. Examples include selecting an integration provider based on technical availability, deciding which service to call first, or choosing a retry approach. These decisions can belong to application or infrastructure policies.

Avoid placing technical configurations into the domain just because they include the word "policy." HTTP retry policies or circuit breakers are technical operational policies, not business policies.

### 4.3. Rules Belonging to an Aggregate

If a condition is tightly tied to an aggregate's internal state and requires no external knowledge coordination, placing it inside the aggregate's behavior is usually clearer.

For example, `Order.cancel()` checks whether the order is in a cancellable state. If cancellation eligibility also depends on timing, contract type, payment history, and refund policy, a separate policy can decide cancellation eligibility while the aggregate still enforces valid state transitions.

### 4.4. Placement Guidelines Table

| Question | Typical Appropriate Location |
|---|---|
| Can an order transition from `SHIPPED` to `CANCELLED`? | `Order` aggregate |
| How much discount does a customer receive under the active program? | Domain policy |
| Should a loan application be approved, rejected, or sent to manual review? | Domain policy / domain service |
| Does the request contain required fields in the proper format? | Inbound adapter / validation boundary |
| Does the actor have permission to approve an application? | Authorization / application security policy |
| How many times at most should an HTTP call be retried? | Infrastructure / resilience policy |
| Which payment provider should be used per operational configuration? | Application / infrastructure policy, unless the choice is a product rule |

Exact boundaries can vary by model. Ask what business meaning the decision carries and who is responsible for validating it.

## 5. Modeling Policies with Interfaces and Decision Results

When a policy may have multiple implementations or needs to vary independently, you can define an interface.

Discount policy example:

```java
public interface DiscountPolicy {
    DiscountDecision decide(DiscountContext context);
}
```

The `DiscountContext` input contains the required data:

```java
public record DiscountContext(
    CustomerTier customerTier,
    List<OrderLineSnapshot> lines,
    Money subtotal,
    Instant decisionTime,
    SalesChannel salesChannel
) {}
```

The result should express the business decision rather than being a contextless decimal number:

```java
public record DiscountDecision(
    Money amount,
    String policyCode,
    String reasonCode
) {}
```

An implementation:

```java
public final class TieredDiscountPolicy implements DiscountPolicy {
    @Override
    public DiscountDecision decide(DiscountContext context) {
        BigDecimal rate = switch (context.customerTier()) {
            case GOLD -> new BigDecimal("0.10");
            case SILVER -> new BigDecimal("0.05");
            case STANDARD -> BigDecimal.ZERO;
        };

        Money amount = context.subtotal().multiply(rate);
        return new DiscountDecision(
            amount,
            "TIERED_DISCOUNT_V1",
            "CUSTOMER_TIER_" + context.customerTier()
        );
    }
}
```

This example omits rounding rules, maximum caps, and excluded product categories. A production system must define those conditions per business rules and use a monetary type with an explicit currency.

### 5.1. Why Return a Decision Object?

A business decision often needs to be explainable. Instead of returning only `true/false` or `10`, a decision object can contain:

- Outcome: allowed, rejected, manual review required, or applied rate/amount.
- Policy code and version used.
- Reason codes for auditing or explanation.
- Missing conditions or next steps.
- Decision timestamp and reference data if history needs to be stored.

Avoid placing full sensitive data into decisions or logs. Store only what is needed for explainability, auditing, and compliance.

### 5.2. Policies Should Be Pure and Deterministic

If the same input and same policy version produce different results due to system clock time, randomness, or hidden state, testing and explanation become difficult. When time is a business factor, pass `decisionTime` into the context. When randomness or external data is needed, model the dependency explicitly and record the input values used.

A pure policy usually does not query a database or make HTTP calls on its own. The application prepares the required data and passes it in. If a policy genuinely needs a domain-facing service, define an appropriate abstraction and clarify its impact on transactions, latency, and testability.

## 6. Example 1: Discount Policy

A store runs a membership program. The discount rate depends on the customer tier and product group. Some promotional items cannot be combined with member discounts.

### 6.1. Defining the Rules

Suppose the illustrative policy is:

| Customer Tier | Discount Rate on Eligible Products |
|---|---:|
| Standard | 0% |
| Silver | 5% |
| Gold | 10% |

Exception: products with `promotionType = EXCLUSIVE` receive no additional member discount. The discount is calculated per eligible order line and summed up.

### 6.2. Implementing the Policy

```java
public final class MemberDiscountPolicy implements DiscountPolicy {
    @Override
    public DiscountDecision decide(DiscountContext context) {
        BigDecimal rate = rateFor(context.customerTier());

        Money discount = context.lines().stream()
            .filter(line -> !line.exclusivePromotion())
            .map(line -> line.lineTotal().multiply(rate))
            .reduce(Money.zero(context.subtotal().currency()), Money::add);

        return new DiscountDecision(
            discount,
            "MEMBER_DISCOUNT_V1",
            "TIER_" + context.customerTier()
        );
    }

    private BigDecimal rateFor(CustomerTier tier) {
        return switch (tier) {
            case GOLD -> new BigDecimal("0.10");
            case SILVER -> new BigDecimal("0.05");
            case STANDARD -> BigDecimal.ZERO;
        };
    }
}
```

### 6.3. Applying the Decision to the Aggregate

The policy determines the discount amount; `Order` is responsible for applying the result and protecting order invariants:

```java
public void applyDiscount(DiscountDecision decision) {
    if (status != OrderStatus.DRAFT) {
        throw new OrderCannotBeChangedException(id);
    }
    if (decision.amount().isNegative() || decision.amount().isGreaterThan(subtotal)) {
        throw new InvalidDiscountException(decision.amount());
    }
    this.discount = decision.amount();
    this.discountPolicyCode = decision.policyCode();
}
```

This separation preserves both responsibilities: the policy determines the entitled discount; the aggregate verifies that applying it does not break valid order state. If the aggregate only allows recalculating discounts in `DRAFT` status, that rule remains protected regardless of which caller invokes the policy.

## 7. Example 2: Credit Approval Policy

A financial institution receives credit limit applications. The decision can be:

- `APPROVE`: meets automatic approval criteria.
- `REJECT`: violates an explicit rejection criterion.
- `MANUAL_REVIEW`: requires further evaluation by a specialist.

Do not represent all outcomes as a boolean, because `false` could mean rejected or merely insufficient data.

### 7.1. Defining the Decision

```java
public enum CreditDecisionType {
    APPROVE,
    REJECT,
    MANUAL_REVIEW
}

public record CreditDecision(
    CreditDecisionType type,
    Money proposedLimit,
    List<String> reasonCodes,
    String policyVersion
) {}
```

### 7.2. The Policy

```java
public interface CreditApprovalPolicy {
    CreditDecision decide(CreditApplicationSnapshot application);
}

public final class StandardCreditApprovalPolicy implements CreditApprovalPolicy {
    @Override
    public CreditDecision decide(CreditApplicationSnapshot application) {
        if (application.isIdentityUnverified()) {
            return manualReview("IDENTITY_REVIEW_REQUIRED");
        }
        if (application.hasFraudAlert()) {
            return reject("FRAUD_ALERT");
        }
        if (application.debtToIncomeRatio().compareTo(new BigDecimal("0.45")) > 0) {
            return reject("DEBT_RATIO_TOO_HIGH");
        }
        if (application.creditScore() < 680) {
            return manualReview("CREDIT_SCORE_REVIEW");
        }
        return approve(application.requestedLimit());
    }

    private CreditDecision reject(String reason) {
        return new CreditDecision(CreditDecisionType.REJECT, null,
            List.of(reason), "STANDARD_CREDIT_V1");
    }

    private CreditDecision manualReview(String reason) {
        return new CreditDecision(CreditDecisionType.MANUAL_REVIEW, null,
            List.of(reason), "STANDARD_CREDIT_V1");
    }

    private CreditDecision approve(Money limit) {
        return new CreditDecision(CreditDecisionType.APPROVE, limit,
            List.of("AUTOMATIC_APPROVAL"), "STANDARD_CREDIT_V1");
    }
}
```

The thresholds and rules here only illustrate code organization; they are not credit recommendations. In a real system, the policy must be approved by an authorized person, use authoritative data sources, handle missing data, and comply with relevant regulations.

### 7.3. Application Orchestrating the Decision

The application service loads the application and required data, invokes the policy, and then executes the corresponding behavior:

```java
CreditDecision decision = approvalPolicy.decide(application.snapshot());

switch (decision.type()) {
    case APPROVE -> application.approve(decision.proposedLimit(), decision.policyVersion());
    case REJECT -> application.reject(decision.reasonCodes(), decision.policyVersion());
    case MANUAL_REVIEW -> application.requestManualReview(decision.reasonCodes());
}

applicationRepository.save(application);
```

The policy neither persists the application nor sends emails. It produces a decision. The application orchestrates the workflow; the aggregate validates valid state transitions and records the decision outcome.

## 8. Example 3: Shipping Method Selection Policy

An order may use standard delivery, express delivery, or store pickup. The choice depends on region, package dimensions, promised delivery time, order value, and carrier capacity.

Instead of scattering conditional branches in checkout, you can introduce `ShippingMethodPolicy`:

```java
public interface ShippingMethodPolicy {
    ShippingDecision decide(ShippingContext context);
}

public record ShippingDecision(
    ShippingMethod method,
    Money fee,
    Instant estimatedDelivery,
    String reasonCode
) {}
```

An implementation may:

1. Exclude methods that do not serve the delivery region.
2. Exclude methods that do not meet size or weight constraints.
3. Calculate fees per policy.
4. Select the method that meets the delivery commitment while optimizing cost.
5. Return a reason if no suitable method exists.

If carrier capacity data comes from an external provider, the application or adapter loads a capacity snapshot before invoking the policy. Avoid letting a domain policy call carrier APIs directly while computing a decision.

## 9. Composing Multiple Policies

A large decision may require multiple smaller policies. For example, determining final pricing may require:

- `BasePricePolicy`: base price by product and sales channel.
- `CustomerDiscountPolicy`: discount rate by customer tier.
- `PromotionEligibilityPolicy`: determines whether a product or order is eligible for a promotion.
- `ShippingFeePolicy`: calculates shipping fees.
- `TaxPolicy`: calculates taxes by region and goods category.

Avoid creating a monolithic `PricingPolicy` containing every condition if parts have different owners, change cycles, or meanings. However, if rules always change together and represent a single unified decision, a composite policy can make sense.

### 9.1. Policy Composition

One policy can use other policies through abstractions:

```java
public final class CheckoutPricingPolicy {
    private final BasePricePolicy basePricePolicy;
    private final DiscountPolicy discountPolicy;
    private final TaxPolicy taxPolicy;

    public CheckoutPricingPolicy(BasePricePolicy basePricePolicy,
                                 DiscountPolicy discountPolicy,
                                 TaxPolicy taxPolicy) {
        this.basePricePolicy = basePricePolicy;
        this.discountPolicy = discountPolicy;
        this.taxPolicy = taxPolicy;
    }

    public PriceBreakdown calculate(CheckoutContext context) {
        Money subtotal = basePricePolicy.calculate(context);
        DiscountDecision discount = discountPolicy.decide(
            context.toDiscountContext(subtotal));
        Money taxableAmount = subtotal.subtract(discount.amount());
        Money tax = taxPolicy.calculate(taxableAmount, context.taxContext());

        return new PriceBreakdown(subtotal, discount.amount(), tax,
            taxableAmount.add(tax));
    }
}
```

Policy application order is a critical business rule. For instance, whether tax is calculated before or after discounts depends on regulations and transaction type. Document the order explicitly, clarify currency/rounding rules, and test edge cases.

### 9.2. Combining with Conditions and Priority

A decision may require multiple specifications:

```java
boolean eligible = activeCustomer
    .and(notBlocked)
    .and(productAvailable)
    .isSatisfiedBy(context);
```

If multiple rules can yield conflicting outcomes, you need an explicit priority policy: which rule wins, whether exceptions are allowed, and who has override authority. Never let collection iteration order or arbitrary bean registration order decide business outcomes.

## 10. Policies Can Change Over Time

Many policies have effective dates, expiration dates, or versions. For example, promotional campaigns change seasonally; interest rates or credit criteria change upon approved decisions; shipping fees vary by region.

Do not store only the final result if the business needs to explain why a decision was made. You can record:

- `policyCode` and `policyVersion`.
- `decidedAt` or the business timestamp used to select the policy.
- Key inputs or snapshots needed for auditing.
- `decisionType`, `reasonCodes`, and applied values.
- The person or system that approved the policy version.

### 10.1. Selecting a Policy by Effective Date

If a policy takes effect at a specific point in time, the application can select the policy version matching `decisionTime`. Version selection is itself a rule that can be modeled via a `PolicyRegistry` or policy selector.

```java
public interface DiscountPolicyProvider {
    DiscountPolicy policyEffectiveAt(Instant decisionTime);
}
```

Avoid calling `LocalDate.now()` directly inside a policy if decision timing needs to be reproducible. Pass `decisionTime` explicitly for testing and auditing.

### 10.2. Do Not Automatically Reapply New Policies to Old Decisions

An order quoted under `DISCOUNT_V2` may need to preserve its committed price. If reading the order recalculates it using `DISCOUNT_V3`, the result could change and break the customer commitment.

Distinguish between:

- **Computing a new decision:** using the policy currently effective for the new timestamp and context.
- **Reproducing an old decision:** using the snapshot/version and data recorded when the decision was made.
- **Adjusting a decision:** a new business action with corresponding authorization, reason, and audit trail.

### 10.3. Data-Driven Policy Configuration

Thresholds or rate tables can be stored in a database or configuration store so authorized staff can update them without deploying code. However, that configuration is still a business policy and requires:

- Clear schema and validation.
- Approval workflow and edit permissions.
- Versioning and effective dates.
- Consistency checks before activation.
- Audit logging for changes.
- Controlled caching and cache invalidation.
- Ability to roll back to a previous version.

Do not turn every condition into dynamic configuration. Complex rules requiring code, tests, and review are often safer when deployed as versioned implementations.

## 11. Policy, Strategy Pattern, and Domain Service

A policy can be implemented using the Strategy Pattern, but the two concepts are not synonymous.

- **Policy** is a domain concept: which decision-making rule is being applied?
- **Strategy Pattern** is a code organization technique: swapping one algorithm/implementation for another through an abstraction.
- **Domain Service** is where domain behavior resides when it does not naturally belong to a specific entity or value object.

A `DiscountPolicy` can be implemented via the Strategy Pattern and can also be a domain service. However, not every technical strategy is a business policy; for example, a connection pool selection strategy is not a business policy.

There is no need to introduce an interface if there is only one small, stable rule with no reason to swap implementations. When multiple implementations are needed—selected by tenant, country, product, or effective date—an abstraction becomes much more useful.

## 12. Policies and Decision Authority

Business policies are often tied to authority. Not every user or service is allowed to select or modify a policy.

Clarify:

- Who owns and approves the policy?
- Who is allowed to request a policy evaluation?
- Who has authority to override a result and under what conditions?
- Does an override require a reason, a second approver, or an audit record?
- Which policy version applies to each transaction type?
- When input data is missing or unreliable, does the system reject or route to manual review?

Do not confuse override authority with bypassing invariants. An authorized person may approve a business-permitted exception, yet aggregate state must still remain valid according to the model. If an exception is a formal case, model it as a named behavior and state.

## 13. Testing Policies

Policies often concentrate many decision branches, so they should be tested using scenario tables and boundary values.

### 13.1. Unit Testing with Business Examples

For `MemberDiscountPolicy`, tests can cover:

| Customer Tier | Product | Expected Outcome |
|---|---|---:|
| Standard | Eligible | 0% |
| Silver | Eligible | 5% |
| Gold | Eligible | 10% |
| Gold | Exclusive promotion | 0% on that line |
| Gold | Both eligible and exclusive lines | Discount applied only to eligible lines |

Example:

```java
class MemberDiscountPolicyTest {
    private final DiscountPolicy policy = new MemberDiscountPolicy();

    @Test
    void goldCustomerGetsTenPercentOnEligibleLines() {
        DiscountContext context = context(
            CustomerTier.GOLD,
            List.of(eligibleLine("100.00"), exclusiveLine("50.00")),
            Money.of("150.00", "USD")
        );

        DiscountDecision decision = policy.decide(context);

        assertEquals(Money.of("10.00", "USD"), decision.amount());
        assertEquals("MEMBER_DISCOUNT_V1", decision.policyCode());
    }
}
```

### 13.2. Testing Boundaries and Monetary Calculations

For financial or discount policies, define and test:

- Thresholds equal to the exact minimum/maximum.
- Values immediately below and immediately above thresholds.
- Rounding per line versus after summing totals.
- Different currencies or missing exchange rates.
- Effective start and end dates.
- Products or customers belonging to multiple eligibility groups.
- Missing, stale, or unreliable data.
- Two rules applying simultaneously or producing conflicting outcomes.

### 13.3. Testing Policy Versions and Explainability

For versioned policies, verify that the same input and version produce deterministic results; timestamps before/after an effective date select the right version; decisions accurately record `policyCode`, `policyVersion`, and `reasonCodes`.

If a policy depends on external data, test the data-fetching adapter separately and test the policy using prepared snapshots. There is no need to start a database or HTTP server just to test pure decision logic.

## 14. Common Mistakes

**Naming policies too generically.** `BusinessRules` or `PolicyManager` does not help readers understand which decision is modeled. Use names reflecting specific domain semantics.

**Putting every condition into one giant policy.** When rules have different owners and change cycles, a huge policy becomes hard to test and explain. Split by business meaning, not line-by-line `if` statements.

**Confusing policy with invariant.** Policies can change over time; invariants protect valid state. Never let policy changes cause an aggregate to violate its invariants.

**Confusing policy with specification.** A specification typically answers a predicate; a policy can yield multi-state decisions or compute values. Choose the abstraction based on the outcome you need to express.

**Placing business logic in controllers.** Multiple adapters may invoke the same use case. Decision-making rules belong in the appropriate domain/application boundary, not coupled to HTTP.

**Letting policies call databases or HTTP clients directly.** This makes decisions hard to test, increases coupling, and can hold transactions open too long. Prepare inputs through the application layer or explicit ports.

**Using hidden system time.** Calling `now()` inside a policy makes results difficult to reproduce. Pass the decision timestamp in the context.

**Not storing the policy version.** When a policy changes, the system cannot explain why an older transaction produced its result. Store the version and required details per audit requirements.

**Letting execution order decide priority.** When multiple rules match, define explicit priority rules instead of relying on collection ordering or bean configuration order.

**Creating abstractions without a reason.** If there is only a small, stable calculation with no separate identity, a method on a domain object can be clearer than an interface with multiple classes.

## 15. Business Policy Design Process

1. **Identify the decision to model.** Start from recurring business questions or rules with multiple branches and exceptions.
2. **Collaborate with domain experts.** Clarify terminology, goals, authority, common cases, and exceptions.
3. **Distinguish from invariants and validation.** Document what is a changeable decision versus what must always hold true.
4. **Name the policy.** Use domain language that reflects the specific decision.
5. **Define inputs and outputs.** Use a clear context and a decision object with reasons when needed.
6. **Choose placement.** Domain policy, aggregate behavior, application policy, or infrastructure policy according to the nature of the rule.
7. **Identify data sources.** Clarify which data is caller-provided, which must be fetched via ports, and the effective timestamp of the data.
8. **Define versioning and change authority.** Record approvers, effective dates, auditing, and rollback if the policy changes.
9. **Write scenario-table tests.** Include boundaries, exceptions, rule conflicts, and decision reasons.
10. **Integrate into the use case.** The application orchestrates the policy, and the aggregate executes valid state transitions.

## 16. Evaluation Checklist

Before finalizing a policy, verify:

- Does the policy have a name that clearly expresses a business decision?
- Have domain experts confirmed its goal, scope, and terminology?
- Is the policy distinguished from invariants, specifications, validation, and authorization?
- Are inputs sufficient and sourced from reliable data?
- Does the output clearly express the decision and necessary reasons?
- Does the aggregate continue protecting its invariants when applying the decision?
- Is the policy free of direct dependencies on frameworks, databases, or HTTP?
- Are evaluation time and policy version clearly specified?
- Do conflicting rules have a clear priority order or resolution strategy?
- Has it been defined who has authority to modify or override the policy?
- Is auditing sufficient to explain historical decisions?
- Do unit tests cover thresholds, exceptions, and effective dates?
- Is an interface or factory genuinely needed for this policy?

## 17. Self-Check Questions

1. What is a Business Policy, and why should a decision-making rule be explicitly named?
2. Distinguish a policy from an invariant inside an aggregate.
3. When should you use a Specification instead of a Policy?
4. Why does input validation not replace business condition checks?
5. How should a policy receive inputs and return results to remain explainable?
6. When should a rule reside inside an aggregate rather than a separate domain policy?
7. Why should a domain policy not directly call a database or HTTP service?
8. Why do decision timestamps and policy versions matter when policies change?
9. Distinguish Business Policy from the Strategy Pattern and application/infrastructure policies.
10. How do you test thresholds, exceptions, and priority ordering across multiple rules?

## Conclusion

Business Policies model domain-significant decision rules as concepts with clear names, scopes, inputs, and outcomes. A policy can calculate, select, or produce multi-state decisions; a specification typically checks a condition; an aggregate continues protecting invariants when applying the outcome. Placing policies in the right layer, providing transparent data, managing versions, and testing by scenario allow development teams to evolve rules in a controlled way while keeping business experts and engineers aligned on the decisions the system makes.
