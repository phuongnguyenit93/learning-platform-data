# Specification: Expressing Criteria and Evaluating Business Conditions

In Domain-Driven Design (DDD), many business decisions are expressed as criteria: which customers are eligible for an offer, which products are allowed for sale in a market, which orders can be confirmed, or which payments require review. These criteria often appear across multiple use cases and may change as business policies evolve.

A **Specification** is a design pattern used to encapsulate a business criterion into an evaluable object. Rather than scattering the same group of conditions across multiple application services or controllers, the team expresses the criterion in a single place with a clear name that can be tested, reused, and combined with other criteria.

Specifications help the domain model answer questions like "is this customer eligible?" or "does this order satisfy the express shipping policy?". They are especially useful when a condition has independent business meaning, deserves a name, and needs to be combined with other conditions. However, Specification does not replace every `if` statement, does not replace Aggregate invariants, and is not automatically a database query builder.

## 1. What Is a Specification?

A Specification represents a criterion that can be evaluated against an object or a dataset. The basic usage passes a candidate in and returns a result indicating whether the candidate satisfies the criterion.

Examples:

- Is the customer eligible to join the membership program?
- Is the product permitted for sale in the target market?
- Does the order qualify for free shipping?
- Is the contract currently within its effective period?
- Does the payment require manual review?

A Specification typically carries a name from the domain language and an evaluation operation:

    isSatisfiedBy(candidate)

The specification's name should communicate the criterion being described. For example, `EligibleForFreeShippingSpecification` is clearer than a generic function like `checkCondition`.

### Simple Example

Suppose a business has a free shipping policy when merchandise total reaches a threshold and the shipping address is in a supported region.

    FreeShippingSpecification
        = order total >= minimum amount
          AND destination is supported

The application can ask the specification:

    if (freeShippingSpecification.isSatisfiedBy(order)) {
        // Apply free shipping option
    }

The condition is encapsulated and named in business terms. When the value threshold or list of supported regions changes, the team has one clear place to update and test.

## 2. When Should You Use a Specification?

Not every condition needs its own class. A simple condition that appears only once and carries no independent business meaning can live directly in the method that uses it.

A Specification is worth considering when one or more of these signs appear:

- The criterion has a clear business name that domain experts frequently mention.
- The same condition is used across multiple use cases.
- The criterion consists of multiple smaller conditions that need to be combined.
- The rule is likely to change over time or by policy.
- You need to test the criterion in isolation without running the entire use case.
- You need to use the same criterion both to evaluate an object and to find objects satisfying it.
- You want to express a complex condition as readable, discussable components.

For example, "quantity greater than 0" can usually be checked directly inside a `Quantity` Value Object. By contrast, "customer is eligible for the loyalty program" may involve membership tier, active duration, point balance, and account status; that is a concept better suited to a Specification.

### Do Not Create a Specification for Every Comparison

If every expression such as `age > 18` or `quantity > 0` becomes a separate class, the model accumulates excessive abstractions and becomes harder to follow. Prioritize criteria that carry business meaning, are reusable, or have enough complexity to warrant naming.

## 3. Basic Structure of a Specification

A simple abstraction in Java can look like this:

```java
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        return candidate ->
                this.isSatisfiedBy(candidate)
                        && other.isSatisfiedBy(candidate);
    }

    default Specification<T> or(Specification<T> other) {
        return candidate ->
                this.isSatisfiedBy(candidate)
                        || other.isSatisfiedBy(candidate);
    }

    default Specification<T> not() {
        return candidate -> !this.isSatisfiedBy(candidate);
    }
}
```

This interface provides three core capabilities:

- Evaluating a candidate with `isSatisfiedBy`.
- Combining two criteria with `AND` or `OR`.
- Negating a criterion with `NOT`.

This is a minimal implementation of the Specification Pattern. In a production system, you may also need failure reasons, query translation support, or missing-data handling. Do not add those capabilities until the problem actually requires them.

### Combining Criteria

Suppose a customer receives an offer if their account is active, their tier is Gold or Platinum, and they are not blocked.

    ActiveCustomerSpecification
        AND
    (GoldOrPlatinumSpecification)
        AND
    NotBlockedCustomerSpecification

This composition shows how a larger criterion is built from smaller, independently named and testable criteria.

Pay attention to evaluation order and short-circuiting of AND/OR. With AND, if the first condition is false, the second condition might not be evaluated. Therefore, Specifications should avoid side effects and must not depend on another criterion having executed beforehand.

## 4. Example: Customer Eligible for an Offer

Suppose a promotional campaign targets customers with an active account, in the Gold or Platinum tier, and not in a blocked state.

A simple domain model:

```java
public enum MembershipTier {
    BASIC,
    SILVER,
    GOLD,
    PLATINUM
}

public final class Customer {
    private final CustomerId id;
    private final MembershipTier tier;
    private final boolean active;
    private final boolean blocked;

    public Customer(
            CustomerId id,
            MembershipTier tier,
            boolean active,
            boolean blocked
    ) {
        this.id = Objects.requireNonNull(id);
        this.tier = Objects.requireNonNull(tier);
        this.active = active;
        this.blocked = blocked;
    }

    public MembershipTier tier() {
        return tier;
    }

    public CustomerId id() {
        return id;
    }

    public boolean isActive() {
        return active;
    }

    public boolean isBlocked() {
        return blocked;
    }
}
```

The individual specifications can be expressed separately:

```java
public final class ActiveCustomer
        implements Specification<Customer> {

    @Override
    public boolean isSatisfiedBy(Customer customer) {
        return customer.isActive();
    }
}

public final class PremiumMember
        implements Specification<Customer> {

    @Override
    public boolean isSatisfiedBy(Customer customer) {
        return customer.tier() == MembershipTier.GOLD
                || customer.tier() == MembershipTier.PLATINUM;
    }
}

public final class NotBlockedCustomer
        implements Specification<Customer> {

    @Override
    public boolean isSatisfiedBy(Customer customer) {
        return !customer.isBlocked();
    }
}
```

An application or domain service can combine them:

```java
Specification<Customer> eligibleForCampaign =
        new ActiveCustomer()
                .and(new PremiumMember())
                .and(new NotBlockedCustomer());

boolean eligible =
        eligibleForCampaign.isSatisfiedBy(customer);
```

The composite specification can be given its own class if the campaign represents an important business concept:

```java
public final class EligibleForPremiumCampaign
        implements Specification<Customer> {

    private final Specification<Customer> delegate =
            new ActiveCustomer()
                    .and(new PremiumMember())
                    .and(new NotBlockedCustomer());

    @Override
    public boolean isSatisfiedBy(Customer customer) {
        return delegate.isSatisfiedBy(customer);
    }
}
```

This approach lets the use case express business intent directly:

    if (eligibleForPremiumCampaign.isSatisfiedBy(customer)) {
        campaign.applyTo(customer);
    }

If the campaign changes to add a join-date requirement or regional restriction, the team can update the composite specification and its related parts without searching for scattered conditional expressions.

## 5. Specification and Aggregate Invariants

Specifications and invariants both deal with conditions, but they serve different roles.

An **Invariant** is a rule that must always hold true within the boundary of an Entity or Aggregate. The Aggregate Root is responsible for protecting invariants whenever state changes.

A **Specification** encapsulates an evaluable criterion. It can describe eligibility, search criteria, or a named rule. A Specification does not automatically become the sole guardian of invariants.

Examples:

- Invariant: an `OrderLine` quantity is always greater than 0.
- Specification: an order is eligible for free shipping.
- Invariant: a closed order cannot have new line items added.
- Specification: an order belongs to the group requiring manual review.

If a rule must hold true after every behavior that mutates an Aggregate, protect it inside the Aggregate or Value Object. Do not merely call a Specification in a controller and assume the invariant is guaranteed.

| Question | Invariant | Specification |
|---|---|---|
| Goal | Protect state validity | Evaluate a named criterion |
| Scope | Entity/Aggregate and its transitions | Candidate or set of objects under evaluation |
| When executed | Whenever a behavior may affect the invariant | When a use case needs to check a criterion |
| Result | Invalid state is prevented | Satisfied/not satisfied, or detailed evaluation result |
| Example | Total quantity in Order is non-negative | Order qualifies for express shipping |

A Specification can assist in checking an invariant, but the Aggregate must still control all mutation paths so no caller can skip the check.

## 6. How Do Specification and Policy Differ?

A Specification typically answers a conditional question: "does this object satisfy the criterion?". A Policy usually describes how to decide or act given a specific context.

Example in a promotional campaign:

- Specification: is the customer eligible to participate in the campaign?
- Policy: if eligible, how is the discount calculated?
- Strategy: which calculation algorithm is selected based on campaign type?

A policy may use one or more specifications as inputs, but the two concepts are not identical.

| Component | Role | Example |
|---|---|---|
| Specification | Evaluates a criterion | Is the customer eligible for the offer? |
| Policy | Defines how to handle or decide | Does an eligible customer get 10% or 15% off? |
| Strategy | Provides an interchangeable algorithm | Calculate shipping by distance or by weight? |
| Invariant | Keeps state always valid | Total amount is non-negative; closed orders cannot be edited |

If a Specification starts computing complex outputs, calling multiple services, and mutating state, it is likely taking on the responsibility of a policy or application service.

## 7. Using Specifications for Checking vs. Querying

Two common scenarios arise:

1. You already have an object and need to ask whether it satisfies a condition.
2. You need to find objects in a data store that satisfy the condition.

Both can rely on the same business concept, but their execution mechanisms differ.

### Checking a Single Candidate

When the candidate is already in memory, the Specification can evaluate it directly:

    boolean eligible =
            specification.isSatisfiedBy(customer);

This is simple and well suited to domain logic where the necessary data is already available.

### Finding Many Candidates

If you need to find all eligible customers in a database, do not load millions of customers into memory and call `isSatisfiedBy` on each object.

Instead, the query layer should translate the criterion into SQL, Criteria API, a query DSL, or the corresponding query mechanism.

Example:

    SELECT *
    FROM customer
    WHERE active = true
      AND blocked = false
      AND tier IN ('GOLD', 'PLATINUM');

Some systems build a Query Specification or Criteria Object to represent conditions translatable to a database. This belongs to querying/persistence and should not be automatically equated with a Domain Specification that only implements `isSatisfiedBy`.

### Both Abstractions Can Coexist

A design might include:

    Domain Specification
        -> isSatisfiedBy(Customer)

    Query Specification
        -> toPredicate(CriteriaBuilder, Root<Customer>)

The Domain Specification expresses business semantics. The Query Specification expresses how to query data in a specific persistence technology. If both reflect the same criterion, tests are needed to ensure they do not drift apart when policies change.

Do not place `CriteriaBuilder`, SQL strings, or ORM entities inside a domain specification if the goal is to keep the domain independent of persistence.

## 8. Avoid Querying Repositories Inside a Specification

An ideal Specification evaluates data already provided to it rather than silently calling repositories or HTTP services.

Example of a hard-to-control design:

```java
public final class EligibleCustomer
        implements Specification<Customer> {

    private final CustomerRepository customers;
    private final PaymentGateway payments;

    @Override
    public boolean isSatisfiedBy(Customer customer) {
        boolean active = customers.isActive(customer.id());
        boolean paid = payments.hasNoOverdueDebt(customer.id());

        return active && paid;
    }
}
```

Problems:

- Each evaluation can trigger multiple queries.
- Latency and call counts become unpredictable.
- The Specification is no longer a pure evaluation.
- Unit tests require mocking multiple dependencies.
- Results can change between evaluations as external data changes.
- With AND/OR composition, short-circuiting makes service call counts unpredictable.

You can separate data gathering from evaluation:

1. The application service fetches the required facts through repositories or ports.
2. The application constructs a candidate or context holding the data.
3. The Specification evaluates that candidate.
4. The application decides the next step.

Example:

    public record CustomerEligibilityContext(
            Customer customer,
            boolean hasOverdueDebt,
            Instant evaluatedAt
    ) {}

    public final class EligibleForCampaign
            implements Specification<CustomerEligibilityContext> {

        @Override
        public boolean isSatisfiedBy(
                CustomerEligibilityContext context
        ) {
            return context.customer().isActive()
                    && !context.customer().isBlocked()
                    && !context.hasOverdueDebt();
        }
    }

This approach makes explicit which data is used for evaluation and allows testing the criterion independently. If fetched facts must be consistent at a point in time, the application also needs to establish the appropriate transaction or snapshot.

## 9. Returning Failure Reasons Instead of Just a Boolean

A boolean works when you only need to know pass or fail. However, many use cases need to explain why a candidate did not satisfy the condition.

For example, a customer is ineligible because:

- The account is blocked.
- The membership tier is insufficient.
- There is overdue debt.
- The campaign has expired.

A detailed evaluation result can be used:

```java
public record SpecificationResult(
        boolean satisfied,
        List<String> reasons
) {
    public SpecificationResult {
        reasons = List.copyOf(reasons);
    }

    public static SpecificationResult accepted() {
        return new SpecificationResult(true, List.of());
    }

    public static SpecificationResult rejected(String reason) {
        return new SpecificationResult(false, List.of(reason));
    }
}
```

A specification can return multiple failures to support forms or review workflows:

```java
public interface ExplainableSpecification<T> {
    SpecificationResult evaluate(T candidate);
}
```

Distinguish criterion failure reasons from technical errors. "Customer membership tier is insufficient" is a business outcome. "Database timeout" is an infrastructure failure and must not be turned into a business rejection reason.

Also agree on how results combine:

- For AND, you may stop at the first failure or collect all reasons.
- For OR, one satisfied branch may suffice for the composite specification to pass.
- For NOT, the reason needs to be phrased so users understand the negated condition.

Do not build an overly complex validation framework if the use case only needs a boolean.

## 10. Time-Dependent Criteria

Many specifications depend on time:

- The contract is active at the time of evaluation.
- The promotion falls within its effective date range.
- The customer has been active for at least 12 months.
- The order is still within the cancellation window.
- The application is overdue for review.

Do not call the system clock directly across specifications, because that makes testing hard and can cause the same use case to evaluate against slightly different timestamps.

Pass the evaluation timestamp explicitly:

    public record EvaluationContext(Instant evaluatedAt) {}

    public final class ContractCurrentlyEffective
            implements Specification<ContractEvaluation> {

        @Override
        public boolean isSatisfiedBy(
                ContractEvaluation candidate
        ) {
            Instant now = candidate.evaluatedAt();

            return !now.isBefore(candidate.contract().startsAt())
                    && now.isBefore(candidate.contract().endsAt());
        }
    }

Time boundary rules must be explicitly defined. For instance, is `endsAt` treated as the instant effectiveness expires or the last instant it remains active? Use a consistent convention and test the exact boundary timestamps.

If a command carries a business-defined effective timestamp, preserve that timestamp throughout the use case. If the policy requires evaluating against the current time, the application must provide one consistent timestamp for the evaluation.

## 11. Policy-Driven Specifications

Some criteria depend on configuration or policy versions. For instance, the minimum spend threshold for free shipping may differ by market or time period.

Do not hard-code frequently changing values inside multiple specifications. You can pass immutable policy data via constructor:

    public final class MinimumOrderValue
            implements Specification<Order> {

        private final Money threshold;

        public MinimumOrderValue(Money threshold) {
            this.threshold = Objects.requireNonNull(threshold);
        }

        @Override
        public boolean isSatisfiedBy(Order order) {
            return order.total().isGreaterThanOrEqualTo(threshold);
        }
    }

The application or a domain policy provider selects the threshold matching the market and effective timestamp, then constructs the specification.

If a criterion depends on a policy version, record the version or policy details used when making important decisions. For example, an order granted free shipping under November's policy must remain explainable later even if the current threshold has changed.

## 12. Controlled Specification Composition

AND, OR, and NOT allow building composite criteria. However, composition must preserve clear business meaning.

Example:

    EligibleForExpressDelivery
        = OrderIsConfirmed
          AND DestinationSupportsExpress
          AND OrderMeetsExpressValue
          AND NOT ContainsRestrictedItem

Notes to keep in mind:

- Use a composite name that reflects the business goal.
- Do not let a composed expression grow so long that no one can understand it.
- Leaf criteria should have clear responsibilities and semantics.
- Avoid specifications with side effects because evaluation order may vary.
- Define how reasons are collected when one or more criteria fail.
- Be careful with NOT on missing or undetermined data; not every null value is equivalent to false.

### Logical Properties

For pure specifications, combinators satisfy familiar properties:

- `A AND B` is true only when both A and B are true.
- `A OR B` is true when at least one of them is true.
- `NOT A` is true when A is false.
- `A AND A` is equivalent to `A`.
- `A OR A` is equivalent to `A`.

These properties are helpful when testing compositions. However, if a specification has side effects or relies on external state, reordering can alter behavior—another reason to keep evaluations pure with explicit inputs.

## 13. Specifications in the Application Flow

The application layer typically orchestrates data and use cases, while specifications describe business criteria.

A typical flow:

1. Receive a command or evaluation request.
2. Load required data via repositories/ports.
3. Build an evaluation context if the criterion needs time, market, or external facts.
4. Invoke the specification.
5. If satisfied, proceed with the use case or invoke Aggregate behavior.
6. If not satisfied, return the appropriate business outcome.
7. Persist changes and publish post-commit events if the use case modified state.

Example:

```java
public final class ApplyCampaignHandler {
    private final CustomerRepository customers;
    private final CampaignRepository campaigns;
    private final Specification<CampaignEligibility> eligibility;

    public ApplyCampaignHandler(
            CustomerRepository customers,
            CampaignRepository campaigns,
            Specification<CampaignEligibility> eligibility
    ) {
        this.customers = customers;
        this.campaigns = campaigns;
        this.eligibility = eligibility;
    }

    public CampaignResult handle(ApplyCampaignCommand command) {
        Customer customer = customers.findById(command.customerId())
                .orElseThrow(CustomerNotFoundException::new);

        Campaign campaign = campaigns.findById(command.campaignId())
                .orElseThrow(CampaignNotFoundException::new);

        CampaignEligibility candidate =
                CampaignEligibility.from(customer, campaign);

        if (!eligibility.isSatisfiedBy(candidate)) {
            return CampaignResult.notEligible();
        }

        campaign.applyTo(customer.id());
        campaigns.save(campaign);

        return CampaignResult.applied();
    }
}
```

This is a simplified example. If applying the campaign must protect invariants of another Aggregate, the write operation must go through the corresponding Aggregate Root. A Specification only evaluates criteria; it does not grant permission to mutate arbitrary objects.

## 14. Specifications and Concurrency

A criterion may be true at check time yet no longer true when writing data.

For example, a customer has sufficient credit limit when the application evaluates eligibility, but another transaction consumes that limit before the use case commits.

Therefore:

- Specifications assist in evaluating eligibility at a point in time.
- Aggregate invariants protect state during mutation.
- Transactions and optimistic concurrency detect competing updates.
- When a conflict occurs, the application may need to reload state and re-evaluate the criterion.
- Side effects should execute safely only after state changes have committed.

Do not treat a Specification result as a permanent permit. If a criterion depends on concurrently mutable state, establish how correctness is guaranteed at commit time.

For example, a specification determining whether an order qualifies for a coupon may return true during check time. Still, the `Coupon` or `Promotion` Aggregate must enforce usage limits when recording redemption. If multiple requests contend for the final redemption, checking beforehand alone is not enough.

## 15. Specifications in Testing

Specifications can be tested independently using candidates representing satisfied, unsatisfied, and boundary cases.

Example test table for free shipping:

| Candidate | Order Total | Region | Outcome |
|---|---:|---|---|
| A | 500,000 | Supported | Satisfied if threshold is 500,000 |
| B | 499,999 | Supported | Not satisfied |
| C | 600,000 | Unsupported | Not satisfied |
| D | 600,000 | Supported | Satisfied |
| E | 0 | Supported | Not satisfied |

Always test boundary conditions, especially greater-than versus greater-than-or-equal-to.

Example:

```java
class MinimumOrderValueTest {

    private final Specification<Order> specification =
            new MinimumOrderValue(Money.of(500_000, "VND"));

    @Test
    void acceptsOrderAtThreshold() {
        Order order = orderWithTotal(Money.of(500_000, "VND"));

        assertTrue(specification.isSatisfiedBy(order));
    }

    @Test
    void rejectsOrderBelowThreshold() {
        Order order = orderWithTotal(Money.of(499_999, "VND"));

        assertFalse(specification.isSatisfiedBy(order));
    }
}
```

Beyond testing individual specifications, test their combinations:

- AND must reject when any branch fails.
- OR must pass when at least one branch passes.
- NOT inverts the result.
- The composite specification accurately reflects the business policy.
- Null or missing values are handled according to an explicit contract.

If the same criterion has both a Domain Specification and a Query Specification, add integration tests or contract tests confirming that query results match in-memory candidate evaluation across representative cases.

## 16. Common Mistakes

### Turning Every Condition into a Specification

Creating a class for every small comparison fragments code and increases navigation cost. Extract only when the condition has a name, carries business meaning, is reused, or is sufficiently complex.

### Using Specifications to Replace Invariants

Calling a specification in a use case before modifying an Aggregate does not guarantee every mutation path obeys the rule. Invariants must be enforced inside the Aggregate or Value Object.

### Accessing Repositories and External Services Inside Specifications

This makes evaluation unpredictable, hard to test, and prone to extra queries. Gather data first and pass a candidate/context into the specification.

### Mixing Domain Criteria with SQL/ORM

Putting `CriteriaBuilder`, `EntityManager`, or SQL inside a domain specification couples the domain to persistence. Keep query translation in Infrastructure or the query layer.

### Specifications with Side Effects

An evaluation check must not send emails, update the database, or publish events. Side effects belong to explicitly orchestrated behaviors or use cases.

### Overly Large Specifications

A composite specification containing dozens of unnamed conditions becomes hard to understand and modify. Split it into named, independently testable criteria.

### Confusing Criteria with Policies

A Specification answers whether a condition is met. A Policy can decide actions, pricing, or handling steps. Keep responsibilities distinct.

### Acting on Stale Results After State Changes

Eligibility evaluated before a transaction is not guaranteed to remain valid at commit time. Re-evaluate or enforce invariants at write time.

### Returning Boolean When Reasons Are Needed

Some use cases require explanations for users or audits. In those cases, consider an evaluation result carrying a list of reasons instead of a plain boolean.

## 17. Process for Designing a Specification

You can follow this process:

1. **Capture domain language:** write down the question domain experts want answered.
2. **Identify the candidate:** which object or context is being evaluated?
3. **Identify required data:** which fields, states, timestamps, or external facts are needed?
4. **Write clear criteria:** express the condition in domain terms, specifying boundaries and missing-data behavior.
5. **Decide placement:** domain specification, application policy, or query specification?
6. **Extract sub-criteria:** only when they have independent meaning or need reuse.
7. **Determine the result type:** boolean or result with reasons?
8. **Write tests:** satisfied, unsatisfied, boundary, and composition cases.
9. **Check consistency needs:** can the criterion change concurrently, and does it need re-evaluation at commit time?
10. **Track policy changes:** record version or effective timestamp if decisions need future explanation.

## 18. Checklist for Using Specifications

Before introducing a Specification into the domain model, verify:

- [ ] Does the criterion have a clear business name and meaning?
- [ ] Is the evaluated candidate properly defined?
- [ ] Is all required data supplied explicitly?
- [ ] Can the Specification evaluate without calling repositories or external services?
- [ ] Is it inadvertently replacing an invariant that belongs in an Aggregate?
- [ ] Are AND, OR, or NOT combinations actually needed?
- [ ] Are sub-criteria clearly named and tested individually?
- [ ] Is a boolean result sufficient, or are failure reasons needed?
- [ ] Does the criterion depend on time or a policy version?
- [ ] Is the domain specification free of SQL/ORM queries?
- [ ] Can the query layer execute the criterion efficiently without loading all records?
- [ ] Could concurrency invalidate the evaluation result?
- [ ] Are boundary cases and combinations tested?

## 19. Conclusion

Specifications turn business criteria into named components that can be evaluated, combined, and tested. They clarify questions around eligibility, applicability conditions, and selecting objects matching a policy.

A Specification works best when used within its proper scope: criteria evaluated on explicit data, without side effects, and without replacing Aggregate invariants. When large-scale querying is required, the query layer can translate criteria to the database through an appropriate abstraction while the domain model keeps business semantics independent of storage technology.

Combining Specifications with Aggregates, Policies, Repositories, and Application Services with proper responsibilities keeps rules readable, testable, and adaptable as business policies evolve.
