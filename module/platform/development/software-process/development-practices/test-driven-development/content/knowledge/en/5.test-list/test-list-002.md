# Distinguishing an Idea List from Writing All Test Cases Upfront

When preparing tests for a feature, a team often needs to note what they want to check: valid data, boundary values, dependency failures, special states, and situations users might encounter. This list is useful for guiding thinking and avoiding overlooked risks. However, a test idea list does not mean writing all detailed test cases upfront before starting development.

In Test-Driven Development (TDD), the team picks a small behavior, describes it with an executable test, confirms the test fails, and then writes just enough code for the test to pass. Afterward, the team refactors and moves on to the next example. Because understanding of requirements and design grows incrementally during the work, the idea list should be a flexible map for choosing the next step. Executable test cases are added cycle by cycle, based on confirmed rules and feedback from running code.

This lesson belongs to the **Test List** section of the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module. The goal is to know how to capture the scope to explore, prioritize ideas, turn each idea into a concrete example and automated test, and avoid turning a planned list into a massive, rigid, and quickly outdated suite of upfront test cases.

## What Is a Test Idea List?

A test idea list is a concise collection of behaviors, conditions, questions, or risks that the team wants to examine during development. Each item reminds the test writer of a direction to explore, without necessarily containing full preconditions, data, step-by-step actions, and expected outcomes.

For example, for a shipping fee calculation feature, an idea list might include:

- Order below the free-shipping threshold.
- Order exactly at the threshold.
- Order above the threshold.
- Order with a promo code.
- Cart containing ineligible items.
- Shipping address in an unsupported region.
- Shipping fee lookup service not responding.
- User modifies the cart after viewing the fee.

These items help the team see the scope of behaviors to discuss. They do not yet assert which policy is correct. For example, the idea "order with a promo code" raises a question: is the free-shipping threshold based on the subtotal before or after applying the code? The team needs to confirm the business rule before writing an expected outcome into a test.

An idea list can be recorded in a task board, analysis notes, cards on a team board, or a checklist in a feature document. It can evolve as the team discovers new risks, clarifies requirements, or discards assumptions that no longer apply.

## How Do Detailed Test Cases and Automated Tests Differ?

A test case describes a specific scenario to verify. Depending on its purpose, a test case may record context, preconditions, input data, action, and expected outcome. When encoded in JUnit, a test case becomes a repeatable automated test.

For example, an idea item "check exact free-shipping threshold" can be turned into a concrete test case once the policy is confirmed:

| Component | Content |
|---|---|
| Context | Free shipping policy when eligible item subtotal is 500,000 VND or more |
| Input | Eligible item subtotal is 500,000 VND |
| Action | Call the shipping fee calculation function |
| Expected Outcome | Shipping fee equals 0 VND |

An idea item can lead to multiple different test cases. Conversely, a single test case may cover a representative example for one branch of a rule. You should not treat the number of items in the idea list as the number of test cases to write.

| Aspect | Test Idea List | Detailed Test Case / Automated Test |
|---|---|---|
| Purpose | Suggest what to explore and risks to examine | Verify a specific behavior |
| Level of Detail | Brief, can be phrased as a question | Has explicit data, action, and outcome |
| Timing | Can be formed during requirement analysis | Added when a rule is clear enough to verify |
| Stability | Often changes as understanding grows | Needs to be stable, repeatable, and protect agreed behavior |
| Usage | Choose what to work on next | Run automatically to confirm behavior and detect regressions |

A test idea list answers the question "what else do we need to think about?". A test case answers "for this specific situation, what must the system do?". Both artifacts support each other, but they serve different roles.

## Why Should You Not Write All Test Cases Upfront?

Writing down a few ideas ahead of time helps the team prepare well. Writing all detailed test cases upfront before thoroughly understanding the feature can create unnecessary cost and assumptions.

**Requirements may not yet be clear enough.** When it is unclear how a threshold, exception, or state should be handled, the author may invent expected outcomes. If those tests are created in bulk, the team has to rewrite many cases when business decisions change.

**Software design is still emerging.** TDD uses tests to discover APIs and component responsibilities. Writing all detailed scenarios upfront can lock the team into an unverified usage pattern or structure.

**Many test cases may overlap.** Some initial ideas may be covered by the same rule or a single parameterized test. Writing every case as a separate method before experimenting easily produces lengthy, hard-to-maintain test code.

**The list quickly becomes outdated.** In agile development, requirements and product understanding evolve. A detailed test suite prepared too early may no longer reflect the current policy.

**Feedback arrives late.** TDD encourages writing and running tests in small cycles. Spending a lot of time writing every scenario before the first run delays feedback from real code and risks investing in scenarios that are not yet needed.

This does not mean skipping analysis or thinking of only one test at a time. The team should still map out risks and identify important behavior groups. The difference is converting only clear, high-value examples into executable test cases as needed in each development cycle.

## How to Build a Useful Idea List

A good list should be broad enough to mention major risks, yet compact enough for the team to use. You can start by grouping behaviors instead of trying to write detailed steps.

### Group by Business Rules

Record the decisions the feature must make. For a shipping fee feature, rules might include free-shipping conditions, how eligible subtotals are calculated, delivery zones, and handling excluded items.

### Group by Input Data

Consider typical inputs, boundary values, empty data, malformed data, negative values, and maximum or minimum limits. For rules with thresholds, note ideas for values immediately below, exactly at, and immediately above the threshold.

### Group by State and Flow

Consider state before and after an action, repeated operations, cancellations, resent requests, invalid state transitions, and steps occurring in different orders.

### Group by Dependencies and Environment Errors

Note risks related to databases, HTTP services, file systems, time, randomness, timeouts, and error responses. Identify which ideas can be unit-tested with test doubles and which require integration tests.

### Group by Quality and Risk

Depending on the feature, consider access permissions, sensitive data, performance, load capacity, consistency, and usability. Unit-level TDD does not replace specialized testing activities, but an idea list helps the team recognize risks that require another form of verification.

Example initial list for the shipping fee feature:

| Group | Idea | Question or Risk to Clarify |
|---|---|---|
| Rule | Free-shipping threshold | Does the threshold include a value equal to the limit? |
| Rule | Promo code | Is the subtotal evaluated before or after the discount? |
| Data | Empty cart | Return a fee, reject, or require adding an item? |
| Boundary | Values around threshold | Is there any confusion between `>` and `>=`? |
| State | Cart modification | Is the fee recalculated when quantities change? |
| Dependency | Shipping service failure | Show an error or use a fallback policy? |
| Zone | Address outside supported area | Display a notice and block order creation? |

This list is an exploration map. Unanswered questions should be kept visible for discussion with the business authority.

## Prioritizing Ideas Instead of Implementing Everything at Once

Not every idea has the same importance or needs to be implemented immediately. Prioritize based on the impact if a bug occurs, likelihood of failure, requirement uncertainty, and verification cost.

A simple categorization is:

- **Verify first:** core rules, data affecting money or entitlements, critical thresholds, and conditions that can block the main flow.
- **Address within the feature:** common branches, state changes, and likely dependency failures.
- **Add later:** rare situations, minor optimizations, or low risks already mitigated by other controls.

This order is not a commitment to ignore low risks. It helps the team pick a high-value next example and avoid generating bulk tests before knowing what is necessary.

For example, with the shipping fee feature, the team might prioritize verifying the free-shipping threshold first because it determines the price shown to customers. Next, the team handles subtotal calculation with promo codes, followed by unsupported areas and external service failures. If during development they discover that modifying the cart leaves the fee stale, that new idea moves to the top of the list.

## Turning Each Idea into a Test in TDD

Follow a short feedback loop:

1. **Pick an idea:** choose a high-value item that is clear enough to turn into an example.
2. **Clarify the outcome:** if the expected outcome is not yet known, discuss and agree on the rule before writing assertions.
3. **Write one test:** name it after the behavior, prepare inputs, and assert the observable outcome.
4. **Run the test:** confirm it fails because the behavior is not yet implemented, not due to configuration or environment errors.
5. **Write minimal code:** change the code so the test turns green.
6. **Refactor:** improve the design while tests are green and rerun the relevant test suite.
7. **Update the list:** mark the idea as handled, add newly discovered questions or risks, and pick the next cycle.

For example, suppose the team has confirmed the rule: "orders with an eligible item subtotal of 500,000 VND or more receive free shipping." Start with the idea of checking the exact threshold:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    @Test
    void waivesShippingAtTheMinimumEligibleSubtotal() {
        ShippingFeePolicy policy = new ShippingFeePolicy();

        assertEquals(0L, policy.feeFor(500_000L));
    }
}
```

At first, the method may not be implemented yet or may return the standard fee. The test must run and fail specifically because the result does not yet satisfy the rule. Then implement just enough for the test to pass. Next, pick the idea "immediately below the threshold incurs a fee" and add a separate test:

```java
@Test
void chargesShippingBelowTheMinimumEligibleSubtotal() {
    ShippingFeePolicy policy = new ShippingFeePolicy();

    assertEquals(30_000L, policy.feeFor(499_999L));
}
```

Once there are multiple examples for the same rule, you can refactor them into a parameterized test. For example:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @ParameterizedTest
    @CsvSource({
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void calculatesFeeAroundTheFreeShippingThreshold(
        long subtotal,
        long expectedFee
    ) {
        assertEquals(expectedFee, policy.feeFor(subtotal));
    }
}
```

Parameterized tests are a way to express multiple selected examples for the same rule. They do not replace maintaining an idea list: the list still helps the team notice other rules such as promo codes, excluded items, or service errors. Those ideas will be converted into tests once prioritized and clarified.

## Maintaining the List Throughout Development

The idea list should be reviewed whenever new information arrives. After a Red–Green–Refactor cycle, several things can happen:

- An idea is verified and has an automated test protecting the behavior.
- An idea is split into several smaller rules.
- A question is answered and is no longer a risk.
- A test reveals a new case the team had not thought of.
- An idea is no longer applicable because feature scope changed.
- An item needs to move to integration testing, acceptance testing, or performance testing instead of unit testing.

Statuses can be managed with simple labels such as `Unreviewed`, `Needs Clarification`, `Selected`, `Tested`, `Moved Test Type`, and `No Longer Applicable`. There is no need to build a heavy management process for a small list; the goal is to help the team see what remains open and why.

When a test uncovers a regression defect, consider adding the corresponding idea to the list or recording it directly in the test suite if the rule is clear. Automated tests themselves are the long-term asset; the idea list is a guiding tool that can be adjusted to avoid duplicating existing tests.

## When Do You Need to Write Detailed Test Cases Upfront?

Not every testing activity applies TDD in the same way. Some contexts require detailed test plans and test cases before execution, such as customer acceptance testing, compliance testing, manual operational procedures, regression testing for large systems, or testing requiring coordination across multiple teams and environments.

In those cases, detailed test cases help establish responsibilities, data, execution conditions, and required evidence. The team can still start with an idea list to define scope, then convert agreed items into formal scripts. That is a requirement of those specific testing activities, not a reason every unit test in TDD must be written as a full script from the start.

For unit tests in TDD, prioritize small, independent, fast, behavior-focused tests. For activities requiring traceability, sign-off, or process evidence, use an appropriate level of documentation. What matters is choosing the approach based on risk and testing purpose.

## Common Mistakes

- **Turning the idea list into a fixed contract:** unclarified items are mistaken for agreed requirements. Record open questions and who needs to confirm them.
- **Writing all test cases upfront:** the team invests in assumed data and outcomes, then has to fix them in bulk when understanding changes. Convert one idea into a test per development cycle.
- **Keeping only vague ideas:** an item like "check shipping fee" does not remind anyone of thresholds, promo codes, or zones. Break it into meaningful exploration directions.
- **Treating an idea item as an executed test:** a checklist line does not prove the software works. Only mark something as tested when an executable test exists and its run passes appropriately.
- **Creating too many duplicate tests:** multiple similar methods can be replaced by a single parameterized test when they verify the same rule.
- **Not updating the list:** handled items remain marked unclear while new risks go unrecorded. Review the list after important cycles.
- **Focusing only on unit tests:** the list ignores integration, UI, performance, or security risks. Move appropriate items to the test type capable of verifying them.
- **Using test case count as a quality metric:** having many cases does not guarantee the right risks are covered. Evaluate rule clarity, example quality, and defect-detection capability.

## Checklist When Reviewing a Test Idea List

Before choosing the next idea, the team can ask themselves:

- [ ] Does the list address the important business rules?
- [ ] Have boundary values, invalid data, and special states been considered?
- [ ] Are unanswered questions clearly marked as not yet agreed upon?
- [ ] Have external dependencies and environment failures been considered?
- [ ] Which idea carries the highest risk and should be verified first?
- [ ] Which items already have automated tests, and which require a different test type?
- [ ] Are there duplicate or outdated items in the list that need updating?

## Conclusion

A test idea list helps the team see the behaviors and risks to explore; detailed test cases and automated tests verify a specific scenario with clear expected outcomes. In TDD, map out ideas broadly enough, clarify the rules, and then turn one high-value example at a time into tests through Red–Green–Refactor cycles. This approach preserves necessary preparation, produces early feedback, and lets the list evolve alongside the team's understanding without maintaining an unverified suite of scripts upfront.
