# Analyzing Overlapping Rules and Precedence

In business software, a single input can satisfy multiple rules at the same time. A customer may be both a member and have a promo code; a transaction may both meet a free-shipping threshold and fall into a group requiring additional review; a request may be permitted by a role yet restricted by account status. If the system does not clearly define which rule wins or in what order rules are combined, outcomes can depend on data ordering, how conditionals are written, or implementation details.

**Overlapping rules** occur when multiple conditions evaluate to true for a single situation. **Precedence** determines how to resolve situations where rules compete or affect the same outcome. In Test-Driven Development (TDD), both must be clarified before implementation: determine the expected outcome from business policy, write tests for single-rule matches, multiple overlapping matches, priority ties, and boundaries. Only then write the minimal code to pass tests and refactor.

## Why Overlapping Rules Easily Cause Bugs

A single condition is usually easy to understand. Problems arise when multiple conditions affect the same outcome and the specification does not state the relationship between them.

For example, a store has three promotions:

- Members get 10% off on orders from 100,000 VND.
- The weekend promotion gives 20% off on orders from 150,000 VND.
- Code `WELCOME` deducts 30,000 VND for new customers.

A new customer who is a member placing an order on the weekend with a subtotal of 200,000 VND could satisfy all three rules. The system needs to know:

- Pick only one promotion, or allow stacking?
- If picking only one, which promotion has the highest priority?
- If two promotions have the same priority, how is that handled?
- Are thresholds evaluated before or after discounts?
- Are percentage discounts calculated on the initial subtotal or on the remaining amount after prior discounts?
- Can promo codes be combined with free shipping?

Without answers, two developers could write two algorithms that are each reasonable under their own interpretation yet produce different outcomes. TDD does not decide policy on behalf of the business; it turns an agreed policy into verifiable examples.

## Distinguishing Types of Relationships Between Rules

Before talking about priority, categorize the relationship between rules. Not every overlapping match requires discarding a rule.

| Relationship | Meaning | Common handling |
|---|---|---|
| Mutually exclusive | Cannot apply together under policy. | Select the winning rule by priority or specificity. |
| Stackable | Multiple rules are allowed to take effect together. | Apply all in a defined order, with a total cap. |
| Complementary | One rule determines eligibility, another determines calculation. | Combine parts according to divided roles. |
| Override | A special rule replaces a general result. | Exception or more specific rule beats the default rule. |
| Veto | One condition forbids an outcome even if others allow it. | Check veto conditions before applying others. |
| Independent | Rules affect different outcomes. | Evaluate independently without creating artificial priority. |

For example, a product discount and free shipping can be stackable benefits because they affect different charges. Two promo codes both discounting the subtotal may be mutually exclusive if policy allows only one code. A rule such as "locked accounts cannot place orders" can act as a veto condition, even when the customer qualifies for member perks.

Do not use a single `priority` number to solve every kind of relationship. First identify whether rules compete, stack, complement, or veto. Then pick the appropriate model.

## Defining Priority Policy Explicitly

A solid priority policy needs to answer at least four questions:

1. **Competition scope:** Which rules are compared against one another? They can be grouped by areas such as subtotal discounts, shipping fees, authorization, or transaction limits.
2. **Winning criteria:** Does a rule win by configured priority, specificity, role, timestamp, largest benefit, or another business criterion?
3. **Tie-breaking:** When two rules share equal priority, do we reject the configuration, pick by a published secondary criterion, or allow both?
4. **Application order:** If stackable, which calculation happens first and how is rounding handled at each step?

Do not default to "the first declared rule wins" or "the first rule in the list wins" unless that order is specified as part of the policy. Element ordering in a `List`, SQL query ordering, or ordering returned by a service can change and must not accidentally dictate business outcomes.

### Some Common Priority Strategies

| Strategy | Selection rule | Suitable example |
|---|---|---|
| Configured priority | Higher priority value wins. | Business-managed promotional campaigns. |
| Specificity wins | Narrow condition for a specialized case overrides a general condition. | Regional shipping price vs. national default price. |
| Veto wins | A forbid condition always blocks an action permitted by other rules. | A locked account cannot transact despite role permissions. |
| Highest or lowest permission level | Choose permission per a defined security policy. | Merging permissions from multiple groups or access policies. |
| More conservative outcome | Choose the stricter limit when risk needs control. | Transaction limits taking the lowest among applicable caps. |
| Ordered combination | Apply each rule along a defined pipeline. | Taxes, discounts, or price transformation steps. |

No single strategy fits every domain. For instance, in authorization, "highest permission wins" could create a vulnerability if a deny policy is ignored. For safety limits, choosing the lowest limit usually makes more sense. Criteria must come from the domain and risk model.

## Example: Selecting One Discount Promotion When Multiple Rules Match

Suppose a store agrees on the following policy:

- `MEMBER10`: members get 10% off when subtotal is at least 100,000 VND.
- `WEEKEND20`: all customers get 20% off on weekends when subtotal is at least 150,000 VND, capped at 50,000 VND.
- Only one subtotal discount promotion applies per order.
- The promotion with the higher `priority` wins.
- If two matching promotions share the same highest `priority`, the configuration is considered ambiguous and must fail; do not pick arbitrarily by list order.
- The discount must not be negative or exceed the subtotal.

For a member ordering on the weekend with a subtotal of 200,000 VND, both `MEMBER10` and `WEEKEND20` match. `WEEKEND20` has higher priority, so it wins with a 40,000 VND discount. The member discount is not added on top.

### Decision Table

| Customer | Weekend | Subtotal | Matching rules | Outcome |
|---|---|---:|---|---|
| Member | No | 120,000 | `MEMBER10` | 12,000 discount |
| New customer | Yes | 200,000 | `WEEKEND20` | 40,000 discount |
| Member | Yes | 200,000 | Both | `WEEKEND20` wins, 40,000 discount |
| Member | Yes | 99,999 | None | No discount |
| New customer | No | 200,000 | None | No discount |

A decision table reveals input partitions and outcomes. It also highlights the cases requiring dedicated tests: single rule match, two overlapping rules, no matching rule, and subtotal boundaries.

## Modeling Rules and a Resolver in Java

The following example uses Java 17 and JUnit 5. Each rule has an ID, priority level, applicability predicate, and discount calculation. `PromotionResolver` finds matching rules, picks the highest-priority rule, and detects ties.

```java
import java.util.List;
import java.util.Optional;
import java.util.function.Predicate;
import java.util.function.ToIntFunction;

record OrderContext(int subtotal, String customerType, boolean weekend) {
    OrderContext {
        if (subtotal < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }
        if (customerType == null || customerType.isBlank()) {
            throw new IllegalArgumentException("Customer type is required");
        }
    }
}

record PromotionRule(
        String id,
        int priority,
        Predicate<OrderContext> condition,
        ToIntFunction<OrderContext> discount
) {
    boolean matches(OrderContext context) {
        return condition.test(context);
    }

    int discountFor(OrderContext context) {
        return discount.applyAsInt(context);
    }
}

record AppliedPromotion(String ruleId, int discountAmount) {}

final class PromotionResolver {
    Optional<AppliedPromotion> resolve(
            OrderContext context,
            List<PromotionRule> rules
    ) {
        List<PromotionRule> matching = rules.stream()
                .filter(rule -> rule.matches(context))
                .toList();

        if (matching.isEmpty()) {
            return Optional.empty();
        }

        int highestPriority = matching.stream()
                .mapToInt(PromotionRule::priority)
                .max()
                .orElseThrow();

        List<PromotionRule> highest = matching.stream()
                .filter(rule -> rule.priority() == highestPriority)
                .toList();

        if (highest.size() > 1) {
            throw new IllegalStateException(
                    "Ambiguous promotion priority: " + highestPriority
            );
        }

        PromotionRule winner = highest.get(0);
        int amount = winner.discountFor(context);
        if (amount < 0 || amount > context.subtotal()) {
            throw new IllegalStateException(
                    "Invalid discount from rule: " + winner.id()
            );
        }

        return Optional.of(new AppliedPromotion(winner.id(), amount));
    }
}
```

In this model, a larger `priority` number means higher priority. Tied rules at the highest level trigger a configuration error instead of relying on list ordering. `Optional.empty()` represents no matching promotion. The resolver selects at most one rule, matching the policy "only one subtotal discount promotion per order".

Example creating two rules:

```java
PromotionRule member10 = new PromotionRule(
        "MEMBER10",
        10,
        context -> context.customerType().equals("MEMBER")
                && context.subtotal() >= 100_000,
        context -> context.subtotal() / 10
);

PromotionRule weekend20 = new PromotionRule(
        "WEEKEND20",
        20,
        context -> context.weekend() && context.subtotal() >= 150_000,
        context -> Math.min(context.subtotal() / 5, 50_000)
);
```

With subtotal `200_000`, both conditions evaluate to true for a member on the weekend. The resolver selects `WEEKEND20` because priority `20` exceeds `10`; the discount is `40_000`.

## Writing Tests for Overlapping Cases with JUnit 5

Tests must verify not only the discount amount but also the winning rule. Checking only the final discounted total can let two different promotions happen to produce the same amount and mask a wrong selection.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class PromotionResolverTest {
    private final PromotionResolver resolver = new PromotionResolver();

    private final PromotionRule member10 = new PromotionRule(
            "MEMBER10",
            10,
            context -> context.customerType().equals("MEMBER")
                    && context.subtotal() >= 100_000,
            context -> context.subtotal() / 10
    );

    private final PromotionRule weekend20 = new PromotionRule(
            "WEEKEND20",
            20,
            context -> context.weekend() && context.subtotal() >= 150_000,
            context -> Math.min(context.subtotal() / 5, 50_000)
    );

    @Test
    void selectsHigherPriorityWhenBothRulesMatch() {
        OrderContext context = new OrderContext(200_000, "MEMBER", true);

        assertEquals(
                Optional.of(new AppliedPromotion("WEEKEND20", 40_000)),
                resolver.resolve(context, List.of(member10, weekend20))
        );
    }

    @Test
    void selectsMemberRuleWhenWeekendRuleDoesNotMatch() {
        OrderContext context = new OrderContext(120_000, "MEMBER", false);

        assertEquals(
                Optional.of(new AppliedPromotion("MEMBER10", 12_000)),
                resolver.resolve(context, List.of(member10, weekend20))
        );
    }

    @Test
    void returnsEmptyWhenNoRuleMatches() {
        OrderContext context = new OrderContext(90_000, "GUEST", false);

        assertEquals(
                Optional.empty(),
                resolver.resolve(context, List.of(member10, weekend20))
        );
    }

    @Test
    void rejectsTwoMatchingRulesWithSameHighestPriority() {
        PromotionRule anotherPriority20 = new PromotionRule(
                "NEW_CUSTOMER20",
                20,
                context -> context.customerType().equals("MEMBER"),
                context -> 10_000
        );
        OrderContext context = new OrderContext(200_000, "MEMBER", true);

        assertThrows(
                IllegalStateException.class,
                () -> resolver.resolve(
                        context,
                        List.of(member10, weekend20, anotherPriority20)
                )
        );
    }

    @Test
    void resultDoesNotDependOnInputListOrder() {
        OrderContext context = new OrderContext(200_000, "MEMBER", true);
        Optional<AppliedPromotion> expected = Optional.of(
                new AppliedPromotion("WEEKEND20", 40_000)
        );

        assertEquals(expected, resolver.resolve(context, List.of(member10, weekend20)));
        assertEquals(expected, resolver.resolve(context, List.of(weekend20, member10)));
    }
}
```

These tests protect five distinct behaviors: picking the highest-priority rule, picking the sole matching rule, handling no matching rules, detecting priority ties, and independence from input list order. The last test is crucial: it prevents an accidental change from turning list ordering into business policy.

## Testing Boundaries and Overlapping Conditions

For each rule, identify the input domain where a condition flips from false to true. If the condition is `subtotal >= 150_000`, at minimum test immediately below the threshold, at the threshold, and immediately above the threshold.

| Condition | Input | Expected |
|---|---:|---|
| `subtotal >= 150_000` | `149_999` | Does not match |
| `subtotal >= 150_000` | `150_000` | Matches |
| `subtotal >= 150_000` | `150_001` | Matches |

After testing each condition independently, test their intersection. For two rules A and B, consider at minimum:

| A matches | B matches | Test goal |
|---|---|---|
| No | No | Default outcome or no rule applied. |
| Yes | No | A is applied. |
| No | Yes | B is applied. |
| Yes | Yes | Overlap policy is enforced properly. |

With many conditions, you do not have to test every combination if the count is large. Use decision tables, equivalence partitioning, pairwise testing, and risk assessment to select meaningful combinations. Prioritize combinations likely to cause conflicts or affect financials, access control, and data integrity.

### Testing Veto Conditions

Some policies should not compete in ordinary priority races. For example, a locked account cannot place orders even if the customer is a member or has a promo code. Express this explicitly as a veto condition:

```java
if (account.isLocked()) {
    throw new AccountLockedException(account.id());
}

// Only evaluate promotions after passing the veto condition.
```

Tests must prove that a locked account is still rejected even when every promotional condition is satisfied, and that no payment side effects occur. Do not hope some high priority will coincidentally block behavior if security policy requires an absolute veto.

## Distinguishing Choosing One Rule from Stacking Multiple Rules

The resolver example above selects exactly one rule. If the business allows stacking, the design must explicitly state which rules can combine, total caps, and calculation order.

Suppose a policy allows a 10% discount on subtotal followed by subtracting 5,000 VND, with total discount capped at 40,000 VND. In that case, calculation order changes the outcome:

- Calculate 10% on the initial subtotal, then subtract 5,000 VND.
- Subtract 5,000 VND first, then calculate 10% on the remaining amount.

With a subtotal of 200,000 VND, the first approach discounts `25_000`; the second discounts `24_500`. Both are mathematically plausible, yet only one matches the policy. The specification must clarify the calculation base and rounding rules.

A stacking pipeline can define steps with an explicit order:

```java
int afterPercentage = subtotal - percentageDiscount(subtotal);
int afterFixed = Math.max(0, afterPercentage - fixedDiscount);
int totalDiscount = Math.min(subtotal - afterFixed, MAX_TOTAL_DISCOUNT);
```

Do not use `priority` to implicitly mean both "pick the winner" and "application order". If all rules stack, priority may only govern order; if they are mutually exclusive, priority decides which rule is selected. These two meanings need separate names and tests.

For monetary calculations, specify the smallest unit, data types, and rounding mode. If using `BigDecimal`, choose `RoundingMode` and scale explicitly; if using integers in minor units, ensure division and percentage calculations follow consistent rounding rules. Tests should include examples where two orders or two rounding methods yield different results.

## Precedence in Other Business Domains

Overlapping rules and precedence appear in many places:

| Domain | Rules that may overlap | Precedence questions |
|---|---|---|
| Pricing & promotions | Default price, customer price, regional price, seasonal campaign. | Does specialized price override default price? Do perks stack? |
| Authorization | Permissions from roles, groups, direct grants, and deny policies. | Does deny override allow? At what level are permissions merged? |
| Taxes & fees | Regional tax, product-category tax, exemptions, and special fees. | Determine jurisdiction, applicable exemptions, and pre/post-fee calculation base. |
| Approval workflows | Monetary thresholds, transaction types, departments, and risk levels. | Single or multi-level approval? Which condition forces an extra approver? |
| Limits | Account limits, daily limits, transaction limits, and product limits. | Take the lowest limit, specialized limit, or remaining total limit? |
| Data validation | Format rules, domain constraints, and cross-field checks. | Which error is reported first? Continue collecting errors or fail fast? |
| Request routing | Cache, primary data, fallback, and circuit breaker. | Which source is authoritative? When is stale data allowed? |

For example, authorization often requires a "deny overrides" policy when one deny rule must beat all allow rules. For limits, the result may be the minimum between the account limit and the transaction limit. For taxes, the order of applying exemptions and computing tax must follow specific laws and policies. Do not copy promotional priority selection into these domains blindly.

## Clarifying Rules When the Specification Omits Overlap Handling

If two rules match simultaneously but documentation does not specify the outcome, that is a requirement gap. Do not infer behavior from `if` statement order, configuration row order, or the system's current output.

Document a concrete example:

> Customer is a member, ordering on the weekend, subtotal 200,000 VND. `MEMBER10` and `WEEKEND20` both match. Apply only the higher-priority promotion or stack both discounts?

Then ask the business owner to confirm:

- Expected outcome and rationale.
- Which rule takes priority, and whether exceptions exist.
- How priority ties are handled.
- Whether rules are stackable or mutually exclusive.
- Calculation base and rounding rules.
- Scope, effective dates, and time zones if applicable.

Once a decision is confirmed, convert the example into a test case and link it to the rule ID. If still unresolved, mark it as needing clarification and do not implement a guessed outcome as if it were policy.

## TDD Workflow for Overlapping Rules

1. **List relevant rules.** Record ID, matching conditions, outcome, scope, and requirement source.
2. **Identify relationships.** Mark mutually exclusive, stackable, complementary, override, veto, or independent.
3. **Clarify precedence.** Define winning criteria, tie-breaking, and application order if multi-step.
4. **Build a decision table.** Include no-match, individual rule matches, multiple simultaneous matches, and boundaries.
5. **Write tests first.** Each test verifies observable outcomes and the winning rule; expected values come from approved policy.
6. **Run Red.** Confirm tests fail due to missing or incorrect behavior. Compilation and configuration errors are not business-rule Red.
7. **Minimal implementation.** Encode relationships and priority explicitly; do not rely on accidental list ordering.
8. **Run Green and refactor.** Preserve expected results; separate conditions and selectors when responsibilities differ.
9. **Check combinations and stability.** Reverse input ordering, test ties, boundaries, and high-risk combinations.
10. **Review when policy changes.** Update decisions, tests, and configuration data together; check impact on overlapping rules.

```mermaid
flowchart TD
    A[List the rules] --> B[Classify relationships between them]
    B --> C{Does spec define overlap handling?}
    C -->|No| D[Clarify with business owner]
    D --> E[Lock down oracle and precedence]
    C -->|Yes| E
    E --> F[Build decision table and test cases]
    F --> G[Write tests and confirm Red]
    G --> H[Implement selector or pipeline]
    H --> I[Green, Refactor, and run related tests]
    I --> J[Verify ties, boundaries, and input order]
```

## Common Design and Testing Mistakes

- **Relying on declaration order:** the first rule in the list wins without a policy basis. Use explicit precedence or a specified pipeline model.
- **Nested `if/else` without a decision table:** overlapping conditions get hidden. Write simultaneous-match cases as explicit tests.
- **Leaving ties undefined:** two equal-priority rules can cause non-deterministic outcomes. Reject the configuration or specify a secondary criterion.
- **Confusing priority with stacking:** choosing one winner differs from applying multiple rules in order. State the strategy explicitly.
- **Testing each rule only in isolation:** every single-rule test passes, yet when multiple conditions hold, the system picks the wrong one. Add tests for the intersection of conditions.
- **Checking only the final total:** two different rules can coincidentally produce the same sum. Check the selected rule ID or outcome when it is part of the contract.
- **Skipping boundaries:** `<`/`<=` bugs, expiration timestamps, or discount caps are easily missed. Check immediately below, at, and above thresholds.
- **Computing expected values with the same logic:** tests repeat bugs in the implementation. Derive expected values independently from confirmed policy.
- **Not testing input order:** results shift when list or query order changes. Test order invariance whenever order is not part of policy.
- **Treating every condition as normal priority:** veto rules like locked accounts must be modeled separately.
- **Ignoring rounding and calculation base:** stacked calculations can be wrong even when individual percentages are correct. Specify order, units, and rounding.

## Overlapping Rules Review Checklist

- [ ] Every rule has a clear ID, condition, scope, and requirement source.
- [ ] Relationships between rules are defined: mutually exclusive, stackable, complementary, override, veto, or independent.
- [ ] Priority criteria and the meaning of priority values are documented.
- [ ] Equal-priority ties have deterministic handling.
- [ ] Application order is specified when rules stack or transform the same data.
- [ ] Calculation base, units, and rounding rules are defined.
- [ ] Tests exist for individual rules, no-match cases, and overlapping cases.
- [ ] Tests exist immediately below, at, and immediately above key thresholds.
- [ ] Tests confirm results do not depend on input ordering if order is not policy.
- [ ] Tests exist for veto conditions and forbidden side effects.
- [ ] Expected values come from confirmed policy, not by invoking the implementation.
- [ ] Configuration or policy changes are reviewed alongside related tests.

Analyzing overlapping rules turns fragmented business conditions into a predictable policy. When a team clarifies rule relationships, priority criteria, tie-breaking, and application order, TDD protects both typical cases and error-prone combinations. The test suite then verifies not only individual rules, but how they work together in real-world scenarios.
