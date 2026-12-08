# Combining Specifications with AND, OR, and NOT When Semantically Appropriate

In Domain-Driven Design (DDD), a **Specification** encapsulates a business criterion into an expressible, reusable, and testable object. A specification can answer questions such as "is the order eligible for confirmation?", "does the customer qualify for a discount?", or "does the product meet the warehouse intake policy?". When multiple conditions participate in a decision, Specifications can be combined using logical **AND**, **OR**, and **NOT** operators.

Proper composition allows complex rules to be expressed from smaller, named, independently testable criteria. However, logical operators are only meaningful when the team accurately understands the scope, data, and interpretation of each condition. An expression `A OR B` can broaden eligibility to multiple groups; `A AND B` can narrow candidates; `NOT A` can inadvertently include cases with missing information if definitions are imprecise.

This lesson covers the semantics of AND, OR, and NOT, how to compose Specifications in Java, considerations around null and undetermined data, usage in domain models and queries, and testing strategies to ensure expressions match business policy.

## 1. Specifications Express a Business Criterion

A Specification is a way to encapsulate a condition determining whether an object satisfies a criterion. Instead of duplicating a long conditional expression across services or controllers, the team places the criterion in a unit with a clear name and responsibility.

Examples in an e-commerce system:

- `OrderIsSubmitted`: the order has been submitted.
- `OrderHasValidPayment`: the order has valid payment details.
- `OrderIsNotCancelled`: the order has not been cancelled.
- `CustomerIsEligibleForPromotion`: the customer qualifies for a promotion.
- `OrderMeetsMinimumAmount`: the order meets the minimum amount.

A Specification typically answers a boolean question over a candidate object. In DDD, Specifications can check a domain object, select matching objects, or express a policy condition. Implementations may be classes, lambdas, predicates, or expression trees depending on complexity and storage/query requirements.

### 1.1. Simple Criterion Example

```java
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);
}
```

A specification checking whether an order has been submitted:

```java
public final class OrderIsSubmitted implements Specification<Order> {
    @Override
    public boolean isSatisfiedBy(Order order) {
        return order.status() == OrderStatus.SUBMITTED;
    }
}
```

Named specifications help readers understand business intent without decoding a long boolean expression. When a criterion changes, the team has a clear place to update and test.

## 2. Semantics of AND, OR, and NOT

Logical operators combine the results of Specifications into a new criterion.

### 2.1. AND — All Conditions Must Hold

`A AND B` is true only when both A and B are true. In business rules, AND typically represents mandatory conditions that must hold simultaneously.

Example: an order is automatically confirmed only when:

- The order has been submitted.
- Payment has been recorded.
- The order has not been cancelled.
- The shipping address is valid.

This can be expressed as:

\[
Eligible = Submitted \land Paid \land NotCancelled \land ValidAddress
\]

If even one condition is false, the overall result is false. When a condition lacks sufficient data to conclude, define clearly whether it is treated as unsatisfied, pending further input, or routed to manual handling.

### 2.2. OR — At Least One Condition Holds

`A OR B` is true when A, B, or both are true. OR typically expresses alternative paths to satisfy a business condition.

Example: a customer may qualify for an offer if they are a Gold member **or** a company employee:

\[
EligibleCustomer = Gold \lor Employee
\]

If both are true, the result is still true. However, whether both benefits stack or only one applies is a separate policy that must be modeled explicitly. OR only answers whether the eligibility criterion holds; it does not decide how benefits are calculated when multiple branches match.

### 2.3. NOT — Negating a Condition

`NOT A` is true when A is false within the domain under consideration. Examples:

- The order has not been cancelled.
- The product does not belong to an excluded category.
- The customer is not on a restricted list.

NOT must be used carefully because "does not satisfy A" is not always equivalent to "is eligible." When data is missing or status is unknown, negating a condition can produce unintended results.

For example, `NOT CustomerIsBlocked` should not automatically return true if the system failed to look up customer status. "Not blocked" and "unknown whether blocked" are two distinct business states.

## 3. Truth Table and Composition Rules

Under two-valued logic (`true`/`false`), the operators follow this truth table:

| A | B | A AND B | A OR B | NOT A |
|---|---|---|---|---|
| true | true | true | true | false |
| true | false | false | true | false |
| false | true | false | true | true |
| false | false | false | false | true |

These rules appear simple, yet applying them to real policies requires understanding candidate scope, input data, and the meaning of each branch.

### 3.1. Operator Precedence and Grouping

In mathematics and many programming languages, NOT binds tighter than AND, which binds tighter than OR. However, never rely on implicit precedence in an important policy. Group conditions with parentheses or by composing Specifications into named variables.

For example, the requirement "Gold customer or employee, and the order meets the minimum value" is:

\[
(Gold \lor Employee) \land MinimumAmount
\]

This differs from:

\[
Gold \lor (Employee \land MinimumAmount)
\]

In the second expression, a Gold customer is accepted even if the order fails the minimum value requirement. If policy requires every customer to meet the threshold, missing parentheses create a benefit loophole.

### 3.2. De Morgan's Laws

De Morgan's two laws convert between AND, OR, and NOT:

\[
\neg(A \land B) = (\neg A) \lor (\neg B)
\]

\[
\neg(A \lor B) = (\neg A) \land (\neg B)
\]

For instance, "not both conditions are true" is equivalent to "at least one condition is false." "Does not belong to any excluded group" can be expressed as "not in group A and also not in group B."

These laws hold in two-valued logic. If the system has unknown states, nulls, or unverifiable data, define their semantics explicitly before transforming expressions.

## 4. Designing Composable Specifications in Java

An interface can provide default methods `and`, `or`, and `not`. Each method returns a new Specification combining the behavior of its component specifications.

```java
import java.util.Objects;

@FunctionalInterface
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        Objects.requireNonNull(other, "other");
        return candidate ->
                this.isSatisfiedBy(candidate)
                && other.isSatisfiedBy(candidate);
    }

    default Specification<T> or(Specification<T> other) {
        Objects.requireNonNull(other, "other");
        return candidate ->
                this.isSatisfiedBy(candidate)
                || other.isSatisfiedBy(candidate);
    }

    default Specification<T> not() {
        return candidate -> !this.isSatisfiedBy(candidate);
    }
}
```

Methods using Java's `&&` and `||` perform short-circuit evaluation:

- For AND, if the left-hand side is false, the right-hand side is not invoked.
- For OR, if the left-hand side is true, the right-hand side is not invoked.
- For NOT, the result of a specification is inverted.

Short-circuiting avoids unnecessary checks. However, Specifications should be pure and free of side effects. Never rely on whether a branch is invoked to write data, send messages, or trigger business actions.

### 4.1. Creating Named Specifications

Suppose the model has an `Order` with status, total amount, customer tier, and a manual-review flag. We can define specifications:

```java
public final class OrderIsSubmitted implements Specification<Order> {
    @Override
    public boolean isSatisfiedBy(Order order) {
        return order.status() == OrderStatus.SUBMITTED;
    }
}

public final class OrderIsNotCancelled implements Specification<Order> {
    @Override
    public boolean isSatisfiedBy(Order order) {
        return order.status() != OrderStatus.CANCELLED;
    }
}

public final class OrderDoesNotRequireManualReview
        implements Specification<Order> {
    @Override
    public boolean isSatisfiedBy(Order order) {
        return !order.requiresManualReview();
    }
}
```

These classes can be replaced by lambdas when criteria are very simple. Prefer names that express business meaning and keep critical conditions independently testable.

## 5. AND Composition Example: All Mandatory Conditions

Suppose an order is automatically confirmed only when:

1. The order is submitted.
2. Payment has been recorded.
3. The order is not cancelled.
4. The order does not require manual review.

We can compose them:

```java
Specification<Order> eligibleForAutomaticConfirmation =
        new OrderIsSubmitted()
                .and(new OrderHasRecordedPayment())
                .and(new OrderIsNotCancelled())
                .and(new OrderDoesNotRequireManualReview());
```

The composite specification returns true only when all component conditions hold. When one condition changes, the team can test that criterion individually and re-verify the composite result.

### 5.1. Naming Condition Groups

If a group of criteria is reused in multiple places, give it a name:

```java
Specification<Order> paymentAndOrderStateAreValid =
        new OrderIsSubmitted()
                .and(new OrderHasRecordedPayment())
                .and(new OrderIsNotCancelled());

Specification<Order> eligibleForAutomaticConfirmation =
        paymentAndOrderStateAreValid
                .and(new OrderDoesNotRequireManualReview());
```

Intermediate names help readers recognize rule groups and shorten expressions. However, avoid introducing too many abstract names that force readers to jump across multiple files just to understand a condition.

## 6. OR Composition Example: Alternative Paths

Suppose a promotion targets Gold customers or employees, provided the order meets a minimum amount. You might construct:

```java
Specification<Customer> isGold = new CustomerHasTier(CustomerTier.GOLD);
Specification<Customer> isEmployee = new CustomerIsEmployee();

Specification<Customer> qualifiesForAudience = isGold.or(isEmployee);

Specification<Order> meetsMinimumAmount = new OrderMeetsMinimumAmount(
        new Money(new java.math.BigDecimal("500000"),
                  java.util.Currency.getInstance("VND")));
```

Because these Specifications accept different types (`Customer` and `Order`), they cannot be combined directly using `and` on the generic interface. An application service or domain policy must accept both objects and coordinate the two criteria:

```java
public final class PromotionEligibility {
    private final Specification<Customer> eligibleAudience;
    private final Specification<Order> minimumOrderAmount;

    public PromotionEligibility(
            Specification<Customer> eligibleAudience,
            Specification<Order> minimumOrderAmount) {
        this.eligibleAudience = eligibleAudience;
        this.minimumOrderAmount = minimumOrderAmount;
    }

    public boolean isEligible(Customer customer, Order order) {
        return eligibleAudience.isSatisfiedBy(customer)
                && minimumOrderAmount.isSatisfiedBy(order);
    }
}
```

The key point is that AND/OR only combine specifications sharing the same candidate type directly. If a criterion spans multiple objects or data sources, introduce a policy or higher-level specification with an appropriate input type rather than forcing awkward casts.

### 6.1. OR Does Not Imply Benefit Stacking

If a customer is both Gold and an employee, `isGold.or(isEmployee)` only concludes that the customer belongs to the eligible audience. It does not decide:

- Whether the customer receives one benefit or two.
- Which benefit takes precedence.
- Whether it stacks with another coupon code.
- Whether the discount is applied before or after tax.

Those questions belong to the benefit-calculation policy and must be modeled separately. A Specification determines condition satisfaction; a Policy decides the action or outcome when conditions hold.

## 7. NOT Composition Example: Excluding a Group

Suppose a campaign does not apply to products in an excluded category. You can define:

```java
Specification<Product> isInExcludedCategory =
        new ProductInCategory(ProductCategory.CLEARANCE);

Specification<Product> isEligibleProduct = isInExcludedCategory.not();
```

Or name the positive criterion directly:

```java
public final class ProductIsPromotionEligible
        implements Specification<Product> {
    @Override
    public boolean isSatisfiedBy(Product product) {
        return product.category() != ProductCategory.CLEARANCE;
    }
}
```

Positive names are often easier to read at call sites. `not()` is useful when reusing an existing criterion or composing dynamically, though there is no requirement to negate every condition via NOT.

### 7.1. Negating a Condition Can Be Overly Broad

Suppose `CustomerHasVerifiedEmail` returns false when the email is unverified, and also returns false when customer data has not yet loaded. Calling `.not()` turns both cases into true, which may accidentally accept unverified customers.

Distinguish at least three states when the domain requires it:

- Verified.
- Unverified.
- Unknown or unable to check.

If an unknown state must lead to rejection or pending verification, design boolean Specifications so unknown states never become accepted through negation.

## 8. Combining Complex Expressions

Real-world policies often have multiple branches. For instance, an order may move to fulfillment when:

- Paid and stock is confirmed.
- Or cash-on-delivery and stock is confirmed.
- While the order is not cancelled and not on fraud hold.

This can be expressed as:

\[
CanFulfill = ((Paid \land StockConfirmed) \lor (CashOnDelivery \land StockConfirmed))
\land \neg Cancelled \land \neg FraudHold
\]

In Java:

```java
Specification<Order> paidAndStockConfirmed =
        new OrderHasRecordedPayment()
                .and(new OrderHasConfirmedStock());

Specification<Order> codAndStockConfirmed =
        new OrderUsesCashOnDelivery()
                .and(new OrderHasConfirmedStock());

Specification<Order> fulfillmentEligible =
        paidAndStockConfirmed
                .or(codAndStockConfirmed)
                .and(new OrderIsNotCancelled())
                .and(new OrderIsNotOnFraudHold());
```

Because `and` and `or` are chained sequentially, the expression above groups left-to-right in call order: the OR is formed first, then ANDed with the remaining conditions. If grouping could be ambiguous to readers, use intermediate variables or factory methods to make business grouping explicit.

### 8.1. Avoid Hard-to-Read Boolean Expressions

Do not write a long condition with many `&&`, `||`, and `!` operators directly inside an application service. Break it into named, meaningful Specifications:

```java
Specification<Order> paymentPath =
        new OrderHasRecordedPayment()
                .or(new OrderUsesCashOnDelivery());

Specification<Order> readyToFulfill =
        paymentPath
                .and(new OrderHasConfirmedStock())
                .and(new OrderIsNotCancelled())
                .and(new OrderIsNotOnFraudHold());
```

The name `paymentPath` clarifies the two alternative payment mechanisms; `readyToFulfill` expresses the final decision. Ensure the code structure accurately mirrors the policy's parentheses.

## 9. Useful Algebraic Laws When Combining Specifications

For pure Specifications with the same input type under two-valued logic, several laws help simplify expressions.

### 9.1. Associativity

\[
(A \land B) \land C = A \land (B \land C)
\]

\[
(A \lor B) \lor C = A \lor (B \lor C)
\]

AND or OR conditions can be regrouped without changing the logical outcome.

### 9.2. Commutativity

\[
A \land B = B \land A
\]

\[
A \lor B = B \lor A
\]

Logically, reordering does not change the result. However, if a Specification has side effects, makes network calls, or can throw different exceptions, execution order can produce differences. Keep Specifications pure checks with no side effects.

### 9.3. Distributivity

\[
A \land (B \lor C) = (A \land B) \lor (A \land C)
\]

\[
A \lor (B \land C) = (A \lor B) \land (A \lor C)
\]

These transformations can help organize or optimize expressions, though they should never obscure the readable structure of the policy. Prefer phrasing that domain experts can readily verify.

### 9.4. Idempotence and Complements

\[
A \land A = A
\]

\[
A \lor A = A
\]

\[
A \land \neg A = False
\]

\[
A \lor \neg A = True
\]

The last two laws hold only when A produces a definite result in two-valued logic and NOT operates over the same candidate domain. When unknown/null values exist, different semantics must be defined.

## 10. Handling Null and Undetermined Data

A boolean Specification normally returns only `true` or `false`. Yet business data may be missing, unsynchronized, or unverified. Decide explicitly how to handle this instead of letting nulls throw exceptions or negate into true.

### 10.1. Fail Closed for Mandatory Conditions

For safety or benefit eligibility conditions requiring verification, one option is to treat missing data as ineligible:

```java
Specification<Customer> hasVerifiedEmail = customer ->
        customer.emailVerificationStatus() == VerificationStatus.VERIFIED;
```

If `emailVerificationStatus()` can be null, enum `==` comparison returns false on null. Confirm that this matches the intended policy. Modeling with a non-null status such as `UNKNOWN`, `PENDING`, `VERIFIED`, `REJECTED` is often clearer.

### 10.2. Do Not Use NOT to Infer Unknowns

If a query fails or data cannot be loaded, do not return `false` and negate it into `true`. Represent technical failures separately or use a three-state result when the business needs the distinction.

Example result type:

```java
public enum EvaluationResult {
    SATISFIED,
    NOT_SATISFIED,
    UNDETERMINED
}
```

When using a three-state result, define the corresponding truth tables for AND/OR/NOT. Do not blindly apply two-valued truth tables to `UNDETERMINED`.

### 10.3. Differences with SQL NULL

SQL uses three-valued logic in many expressions: `TRUE`, `FALSE`, and `UNKNOWN`. For example, `NULL = 5` evaluates to `UNKNOWN`; `NOT UNKNOWN` remains `UNKNOWN`. Consequently, Java conditions and SQL conditions can diverge on nullable fields.

When translating a Specification into a database query, verify:

- Whether the field is nullable.
- Whether null means unsatisfied, unknown, or a special value.
- Whether negation should include null records.
- Whether the query needs explicit `IS NULL` or `IS NOT NULL`.

Never assume `NOT predicate` in Java is automatically equivalent to `NOT (...)` in SQL.

## 11. Specifications Should Be Pure and Side-Effect-Free

A Specification should answer "does the object satisfy the criterion?" rather than performing actions during evaluation.

Avoid writing:

```java
Specification<Order> sendsNotification = order -> {
    notificationService.send(order.customerEmail());
    return order.total().isPositive();
};
```

This code is hazardous when combined with AND/OR because short-circuiting may cause notifications to be sent or skipped depending on branch order and prior results. Repeated evaluation can also send duplicate notifications.

Instead:

```java
Specification<Order> hasPositiveTotal =
        order -> order.total().isPositive();

if (hasPositiveTotal.isSatisfiedBy(order)) {
    notificationService.send(order.customerEmail());
}
```

The Specification evaluates the condition; the application service or policy handler executes side effects once the decision is made. If an action requires a transaction or event, handle it through the appropriate mechanism.

## 12. Combining Specifications Over the Same Candidate Type

The generic interface `Specification<T>` lets you combine specifications that accept the same type `T`. For instance, `Specification<Order>` combines with `Specification<Order>`. You cannot directly AND `Specification<Customer>` with `Specification<Order>` because they describe different candidate domains.

When a decision depends on multiple objects, options include:

- Creating a policy accepting both objects and invoking each component Specification.
- Introducing a candidate type holding the needed references, such as `PromotionCandidate(customer, order)`.
- Using a domain service to coordinate data and evaluate the policy.

Candidate type example:

```java
public record PromotionCandidate(Customer customer, Order order) {}

Specification<PromotionCandidate> eligibleForPromotion = candidate ->
        customerAudience.isSatisfiedBy(candidate.customer())
        && minimumOrderAmount.isSatisfiedBy(candidate.order());
```

This is useful when multiple rules regularly combine over the same business dataset. For a single simple decision, a policy method can be more readable than adding an extra abstraction.

## 13. Using Specifications for Querying and Object Selection

Specifications are not limited to authorizing actions. They can also express search criteria, such as finding orders that are paid, not cancelled, and above a monetary threshold.

For an in-memory collection:

```java
Specification<Order> reportableOrder =
        new OrderHasRecordedPayment()
                .and(new OrderIsNotCancelled())
                .and(new OrderMeetsMinimumAmount(minimumAmount));

List<Order> selected = orders.stream()
        .filter(reportableOrder::isSatisfiedBy)
        .toList();
```

This is straightforward when the dataset is small and already loaded. For large datasets, do not load everything into memory just to filter it.

### 13.1. Distinguishing Domain Specification and Query Specification

A Specification checking domain objects can execute in memory. A query specification can translate criteria into SQL, JPA Criteria, or a repository query. The two goals are related but do not have to share the same implementation.

Examples:

- Domain Specification: `OrderCanBeCancelled` checks business conditions on a loaded `Order`.
- Query Specification: `OrdersWaitingForPayment` constructs a query to find orders awaiting payment.

Avoid putting `CriteriaBuilder`, `EntityManager`, or SQL into the domain model merely to reuse one interface. They can share criterion names and semantics, while query adapters belong in application/infrastructure.

### 13.2. Not Every Specification Translates to SQL

A condition might call an external service, run a complex algorithm, or depend on data not stored in the database. It may suit in-memory evaluation yet cannot be directly translated to SQL.

If both evaluation modes are needed, separate the portion expressible as a query from the portion evaluated after loading data. Do not assume every Java expression tree can be automatically translated into an efficient query.

## 14. Empty Specifications and Empty Condition Sets

When combining a dynamic list of Specifications, the empty list case requires clear semantics.

Mathematically:

- AND of an empty set is usually `true` (vacuously true).
- OR of an empty set is usually `false`.

This fits some scenarios:

- If no extra mandatory conditions exist, do not reject an object merely because the list is empty.
- If no alternative branches exist, no path can succeed.

In business rules, however, an empty list might indicate misconfiguration or a missing policy. For example, a promotion with zero allowed customer groups may need to be disabled rather than defaulting to everyone or no one. Decide this explicitly at the policy/configuration level rather than relying implicitly on operator identity values.

If you implement `allOf` and `anyOf`, document and test their behavior for empty lists.

## 15. Testing Single and Composite Specifications

Tests should verify both individual component criteria and the semantics of the composed expression.

### 15.1. Testing Individual Specifications

For each criterion, create at least:

- A satisfying candidate.
- A non-satisfying candidate.
- Boundary values if thresholds apply.
- Missing-data or undetermined-state cases.

For example, `OrderMeetsMinimumAmount` should test below threshold, at threshold, and above threshold. Confirm whether "minimum 500,000" includes exactly 500,000.

### 15.2. Truth-Table Testing

For two specifications A and B, test all four true/false combinations to verify AND and OR. Test that NOT inverts results according to the chosen logic.

```java
@Test
void andRequiresBothSpecifications() {
    Specification<String> a = value -> value.contains("A");
    Specification<String> b = value -> value.contains("B");

    Specification<String> both = a.and(b);

    assertTrue(both.isSatisfiedBy("AB"));
    assertFalse(both.isSatisfiedBy("A"));
    assertFalse(both.isSatisfiedBy("B"));
    assertFalse(both.isSatisfiedBy("C"));
}

@Test
void orRequiresAtLeastOneSpecification() {
    Specification<String> a = value -> value.contains("A");
    Specification<String> b = value -> value.contains("B");

    Specification<String> either = a.or(b);

    assertTrue(either.isSatisfiedBy("A"));
    assertTrue(either.isSatisfiedBy("B"));
    assertTrue(either.isSatisfiedBy("AB"));
    assertFalse(either.isSatisfiedBy("C"));
}

@Test
void notInvertsTheSpecificationResult() {
    Specification<String> containsA = value -> value.contains("A");

    assertFalse(containsA.not().isSatisfiedBy("A"));
    assertTrue(containsA.not().isSatisfiedBy("B"));
}
```

### 15.3. Testing Composite Policies with Business Examples

Do not test operators alone. Create examples domain experts can read:

| Customer | Order Value | Excluded | Expected Result |
|---|---:|---|---|
| Gold | 600,000 | No | Eligible |
| Employee | 600,000 | No | Eligible |
| Regular | 600,000 | No | Not eligible |
| Gold | 400,000 | No | Not eligible |
| Employee | 600,000 | Yes | Not eligible |

This table checks `(Gold OR Employee) AND MinimumAmount AND NOT Excluded`. If an expert disagrees with any row, update the policy definition before editing code.

### 15.4. Testing Short-Circuiting and Purity

If a Specification risks invoking expensive logic, you can verify that AND does not invoke the right side when the left is false and OR does not invoke the right side when the left is true. Still, avoid writing tests that encourage side effects inside predicates. It is better to keep Specifications pure and measure performance with appropriate benchmarks when needed.

## 16. Optimizing Evaluation Order

With AND, placing cheap conditions that reject many candidates first reduces evaluations of later conditions. With OR, placing cheap conditions that frequently succeed first enables early short-circuiting.

Example:

```java
Specification<Order> eligible =
        new OrderIsNotCancelled()       // in-memory status check
                .and(new OrderHasValidPayment())
                .and(new OrderHasCreditApproval());
```

If credit approval is expensive, order status can be evaluated first. However, reorder only when:

- The Specifications are pure with no side effects.
- Their results do not change during the same evaluation.
- Reordering does not suppress failure reasons needed by the user.
- Performance evidence shows current ordering is an issue.

If a criterion must call external systems or query data, consider loading data upfront and passing in a complete candidate instead of letting Specifications perform network calls during evaluation.

## 17. Specification, Policy, and Validation Have Different Roles

These terms are often used interchangeably, so their responsibilities should be separated:

| Component | Question Answered | Example |
|---|---|---|
| Specification | Does the object satisfy a criterion? | Is the order eligible for cancellation? |
| Policy | When a condition or event occurs, what decision/action applies? | When payment is recorded, confirm order if still valid |
| Validation | Is the data or request structurally and syntactically valid? | Quantity must be > 0; email format is valid |
| Authorization | Is the principal permitted to perform the action? | Is the staff member allowed to refund this order? |
| Invariant | Which condition must always be protected within the consistency boundary? | Total reserved quantity cannot exceed available stock |

A Policy can combine multiple Specifications with AND/OR/NOT to reach a decision. Yet a Specification does not need to execute actions, whereas a Policy orchestrates decisions and resulting outcomes.

For example, `OrderCanBeCancelled` can be a Specification. `CancellationPolicy` can use that specification to decide whether to accept the request, compute a cancellation fee, or route to an approval workflow. The Aggregate Root must still protect invariants when state actually changes.

## 18. Common Mistakes When Combining AND, OR, and NOT

| Mistake | Consequence | Improvement |
|---|---|---|
| Missing parentheses or grouping | An OR branch may bypass a mandatory condition | Use intermediate variables and restate the policy in plain words |
| Using OR assuming only one branch matches | Overlapping true branches go unhandled | Separate eligibility criteria from priority/stacking rules |
| Using NOT on unknown data | Unverified cases may get accepted | Distinguish false from unknown and fail closed when needed |
| Combining Specifications of different candidate types | Awkward casts or mixed responsibilities | Use a policy or shared candidate object |
| Specifications with side effects | Short-circuiting or re-evaluation causes erratic actions | Keep predicates pure; move side effects to application/policy handlers |
| Writing overly long boolean expressions | Hard to review and pinpoint failing rules | Split into named Specifications |
| Using domain Specifications directly for SQL | Domain couples to persistence and semantics may diverge | Separate appropriate query specifications/adapters |
| Ignoring SQL NULL semantics | Query results differ from Java checks | Define null handling clearly and test queries |
| Leaving empty-list semantics undefined | Policy may default too broadly or too narrowly | Define `allOf`/`anyOf` behavior for empty sets |
| Reordering for performance prematurely | Adds complexity without real benefit | Measure workload and only optimize pure conditions |

## 19. Process for Building a Policy from Specifications

A practical workflow includes:

1. **Describe the decision in domain language:** write a statement a domain expert can confirm.
2. **Decompose atomic criteria:** identify mandatory conditions, alternative paths, and exclusions.
3. **Determine the candidate type:** an Aggregate, an entity, or a multi-object candidate.
4. **Clarify unknown data:** null, pending, unavailable, and unverifiable states.
5. **Choose combinators:** apply AND, OR, and NOT with grouping reflecting exact semantics.
6. **Name clearly:** choose Specification names reflecting business meaning rather than technical field names.
7. **Test individually and composed:** use truth tables, examples, counterexamples, and boundary values.
8. **Place appropriately:** domain model, policy, application, or query adapter by responsibility.
9. **Review with domain experts:** verify each branch and overlapping-condition scenarios.
10. **Track changes:** update examples and tests as policy evolves.

## 20. Pre-Production Checklist for Composite Specifications

- [ ] Each component Specification has a clear name and definition.
- [ ] Combined Specifications share the same candidate type or are coordinated via an appropriate policy.
- [ ] AND accurately captures mandatory conditions.
- [ ] OR accurately captures alternative paths.
- [ ] NOT does not inadvertently accept undetermined data.
- [ ] Parentheses and condition grouping are explicit.
- [ ] Cases where multiple OR branches hold simultaneously are handled at the policy level if needed.
- [ ] Specifications have no side effects and make no arbitrary external calls.
- [ ] Semantics of null and unknown are defined.
- [ ] Domain evaluation and database querying are not conflated.
- [ ] Empty specification/list behavior is defined.
- [ ] Tests cover individual conditions, combinations, boundaries, and unknown states.
- [ ] Final decisions remain protected by the Aggregate Root if invariants are affected.
- [ ] Domain experts have verified examples and expected outcomes.

## 21. Connecting with Other DDD Concepts

Specifications help express reusable, composable business criteria. Entities or Aggregates supply candidate objects; Value Objects provide validated values; Policies consume one or more Specifications to make decisions; Application Services orchestrate use cases and invoke domain behaviors.

In some cases, Specifications assist Repository queries in finding matching objects. When criteria must execute inside a database, use a query adapter or query specification capable of generating efficient queries. Domain Specifications should not depend on an ORM solely to support search.

AND, OR, and NOT are tools for expressing logic, not a substitute for understanding the policy. Before combining, the team must know which conditions are mandatory, which are alternatives, what is excluded, and how undetermined data is handled. Once semantics are clear, small Specifications compose into policies that are readable, testable, and aligned with the domain's Ubiquitous Language.
