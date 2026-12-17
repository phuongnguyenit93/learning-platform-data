# Reproducing a Bug, Fixing It with TDD, and Keeping Regression Tests

A bug is only fixed safely when the team can reproduce it with a clear scenario and keep that scenario as a test. If you just patch code by guessing and test it manually once, the bug can return during the next refactor or change.

In Test-Driven Development (TDD), we turn a bug report into a repeatable test. The test must specify the right result according to requirements, fail on the buggy version, and then turn green after the smallest change. That test is retained as a **regression test** to warn if the same bug appears again.

This practice uses Java and JUnit 5 to address a boundary bug in a volume discount policy. The confirmed rule is that orders with five or more items receive a 5% discount on the subtotal. The current code applies the discount only when there are more than five items, so orders with exactly five items are miscalculated.

## 1. Starting from a Verifiable Bug Report

Suppose the support team receives a report:

> Orders with exactly five items do not receive the volume discount, even though the sales policy specifies a 5% discount for five or more items.

Do not start by immediately changing the operator in code. First, verify the facts to distinguish a real bug from invalid data or environment issues:

| Fact | Scenario Value |
|---|---|
| Behavior under test | Volume-based item discount |
| Business condition | 5 or more items receive a 5% discount |
| Subtotal | 10,000 VND |
| Item count | 5 |
| Correct result | 500 VND discount |
| Observed result on buggy version | 0 VND discount |
| Component involved | VolumeDiscountPolicy |

The requirement "five or more items" includes the value 5 itself. This is the boundary point to test. If the requirement only said "more than five", the expected value would be different; therefore, always confirm the phrasing with the rule owner before writing the test.

A good bug report also records the application version, environment, input data, and execution path. With this pure calculation example, no network, database, or real-time clock is needed, so a fully in-memory reproducible scenario can be created.

## 2. Determining the Correct Result Before Looking at the Fix

Turn the requirement into an arithmetic example:

\[
\text{discount} = 10.000 \times 5\% = 500 \text{ VND}
\]

Expected must come from the confirmed business rule. Do not take the program's current output as expected. If the code currently returns 0 VND, writing assertEquals(0, actual) only documents the bug instead of catching it.

Before writing the test, note down the small contract:

- Inputs: non-negative subtotal and validated item count.
- Condition: item count of 5 or more.
- Result: 5% discount on subtotal.
- Fewer than 5 items: this discount does not apply.
- Currency unit: integer representing VND or the smallest currency unit in the system.

In this example, input data is assumed to have passed validation at an earlier layer. The exercise focuses strictly on the item count boundary; handling negative quantities, rounding, and value limits require separate contracts if demanded by the product.

## 3. Reading the Current Implementation to Understand the Bug Path

Suppose the current code is:

~~~java
public final class VolumeDiscountPolicy {
    public long discountInCents(long subtotalInCents, int itemCount) {
        if (itemCount <= 5) {
            return 0L;
        }

        return subtotalInCents * 5 / 100;
    }
}
~~~

The condition itemCount <= 5 sends an item count of exactly 5 into the branch returning 0. Only an item count of 6 gets discounted. This is the root-cause hypothesis based on code; the next test will confirm that this path produces the observed discrepancy.

Do not change <= to < right at this step. Fixing before writing the test forfeits the chance to prove the test can reproduce the bug on the old version.

## 4. Red — Write the Minimal Regression Test

Write a test for the exact data in the report. The test needs to invoke the real implementation of VolumeDiscountPolicy and check the public result:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class VolumeDiscountPolicyTest {
    private final VolumeDiscountPolicy policy =
        new VolumeDiscountPolicy();

    @Test
    void grantsDiscountAtMinimumEligibleItemCount() {
        long discount = policy.discountInCents(10_000L, 5);

        assertEquals(500L, discount);
    }
}
~~~

Run this test by itself before modifying production code. For example, with Maven Wrapper:

~~~bash
./mvnw -Dtest=VolumeDiscountPolicyTest test
~~~

Or with Gradle Wrapper:

~~~bash
./gradlew test --tests "*VolumeDiscountPolicyTest"
~~~

Choose the command corresponding to your project's build tool. On the buggy version, the expected output of the Red run is:

~~~text
expected: <500>
 but was: <0>
~~~

This is a meaningful failure because:

1. JUnit found and executed the test.
2. The test invoked the right discountInCents method.
3. Inputs match the bug report.
4. The assertion compares actual against an expected computed from the rule.
5. The discrepancy lies in the discount result, not in setup or environment.

If the test is not found, is skipped, fails to compile, or stops at an initialization error, you cannot conclude you have a proper Red yet. Address those causes before changing business logic.

## 5. Distinguishing a Reproduced Bug from a Broken Test

When running Red, read the report and stack trace rather than just seeing a red build:

| Result | Does It Reproduce the Business Bug? | Next Action |
|---|---|---|
| Assertion reports expected 500, actual 0 | Yes, if inputs and requirements are right | Proceed to Green |
| No tests found or test count is 0 | Not yet | Check test discovery, source sets, and filters |
| Compilation error | Not yet | Check package, imports, signatures, and dependencies |
| NullPointerException in Arrange/setup | Not yet | Fix the fixture so the test reaches the target behavior |
| Unrelated timeout or connection error | Not yet | Isolate dependencies or fix the test environment |
| Test passes immediately on buggy implementation | No evidence yet | Check SUT, assertion, data, and execution path |

A red test caused by a wrong expected value is also not evidence of a product bug. If the rule "five or more items" has not been confirmed, expected 500 might be wrong. Thus, business evidence and execution evidence must be verified separately.

With this pure calculation bug, do not mock the policy under test. If you mock VolumeDiscountPolicy and configure the mock to return 500, the test only verifies mock configuration rather than reproducing the bug in the real implementation.

## 6. Green — Make the Minimal Fix to Turn the Test Green

Once you have a proper Red, change the condition so only counts less than 5 are excluded from the promotion:

~~~java
public final class VolumeDiscountPolicy {
    public long discountInCents(long subtotalInCents, int itemCount) {
        if (itemCount < 5) {
            return 0L;
        }

        return subtotalInCents * 5 / 100;
    }
}
~~~

The difference lies in the operator:

| Condition | Count 4 | Count 5 | Count 6 |
|---|---:|---:|---:|
| Before fix: itemCount <= 5 returns 0 | 0 | 0 | 500 |
| After fix: itemCount < 5 returns 0 | 0 | 500 | 500 |

Rerun VolumeDiscountPolicyTest. The test should turn green. If not, check whether you are running the right module, source set, and the version of the code just edited.

Do not add abstractions or large refactors in the same Green step. The goal is to fix the exact condition causing the bug so reviewers can see the direct link between the red test and the code change.

## 7. Adding Neighboring Cases to Protect the Boundary

The initial regression test protects the exact case in the report: five items. Cases immediately below and immediately above the threshold can be added to fully describe the boundary:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class VolumeDiscountBoundaryTest {
    private final VolumeDiscountPolicy policy =
        new VolumeDiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "4, 0",
        "6, 500"
    })
    void handlesCountsAroundMinimumThreshold(
        int itemCount,
        long expectedDiscount
    ) {
        assertEquals(
            expectedDiscount,
            policy.discountInCents(10_000L, itemCount)
        );
    }
}
~~~

The regression test right at the threshold remains in VolumeDiscountPolicyTest; the supplementary parameterized test checks below and above. Cases can be combined into a single parameterized test if the project prefers fewer test methods, as long as the threshold case of 5 is retained.

There is no need to add dozens of random values if they do not increase bug-detection power. Pick data representing each branch and transition point:

- 4: immediately below threshold, no discount.
- 5: at threshold, discount applies.
- 6: immediately above threshold, discount continues.

If a rule has multiple thresholds, test each threshold with values just below, right at, and just above it.

## 8. Refactor — Preserving Behavior While Improving Design

When tests are green, examine whether the code can be made clearer without changing the contract. For this small example, the implementation is already simple enough; there is no need to create a factory, strategy, or discount policy framework just to add structure.

If the policy later has multiple tiers, the threshold and rate can be extracted as constants:

~~~java
public final class VolumeDiscountPolicy {
    private static final int MINIMUM_ITEM_COUNT = 5;
    private static final int DISCOUNT_PERCENT = 5;

    public long discountInCents(long subtotalInCents, int itemCount) {
        if (itemCount < MINIMUM_ITEM_COUNT) {
            return 0L;
        }

        return subtotalInCents * DISCOUNT_PERCENT / 100;
    }
}
~~~

After every refactor, rerun the regression test and boundary tests. If a change that only renames variables or extracts constants causes behavior tests to fail, check whether a condition or calculation was accidentally altered.

Do not rewrite expected values just to make tests green after a refactor. Expected represents the contract and changes only when business rules change intentionally.

## 9. Verifying That the Test Actually Catches the Fixed Bug

After tests are green, you can try a controlled faulty change to confirm the test is sensitive to the bug:

1. Temporarily change the correct condition itemCount < 5 back to itemCount <= 5.
2. Rerun the regression test at threshold 5.
3. Confirm the test fails with expected 500 and actual 0.
4. Restore the correct condition itemCount < 5.
5. Rerun and confirm the test is green.

This is a manual mutation check. It tests whether the test catches the exact boundary bug that was fixed. Do not commit or leave behind the mutant implementation.

If the test remains green when the condition is intentionally broken, check:

- Was the test actually executed?
- Did the test call the real instance of VolumeDiscountPolicy?
- Is expected really 500?
- Are you running the wrong class or module?
- Is any test configuration skipping this test?

A green run after restoring the code confirms the test and the right implementation are in sync in the current environment. It does not replace running the relevant test suite in CI.

## 10. Keeping Regression Tests in the Test Suite

Once the bug is fixed, do not delete the test simply because it was originally created to investigate a specific report. Regression tests must stay alongside other tests and run automatically in the pipeline.

Test names should describe the condition and outcome, for example:

- grantsDiscountAtMinimumEligibleItemCount
- doesNotGrantDiscountBelowMinimumItemCount
- continuesGrantingDiscountAboveMinimumItemCount

Names like testBug123 or testFix do not tell readers which behavior is protected. The ticket ID can be noted in the test description or commit, while the test name still states the rule.

When a new requirement changes the policy, update the test according to the confirmed decision. Do not delete regression tests silently; the change history should show which old rule was replaced by which new rule.

## 11. When a Bug Appears Only in a Larger Flow

Not every bug can be reproduced by calling a single method directly. A bug might surface only when multiple components collaborate, data is persisted, or a request passes through multiple layers.

Narrow it down from the real path:

1. Capture the request or input data causing the bug.
2. Identify the use case, service, and dependencies invoked.
3. Find the smallest point that still reproduces the discrepancy.
4. Replace out-of-scope external systems with fakes or stubs returning fixed data.
5. Keep a test at the lowest layer capable of reproducing the bug and add an integration test if the bug lies at the boundary between components.

For example, if an API returns a wrong total due to a discount policy, a policy unit test is the best place to guard the threshold condition. If the bug happens only because the API maps item count to a wrong value, add tests at the request mapping layer or an integration test for that flow.

Do not force every bug into a unit test if the root cause lies in serialization, transactions, or integration configuration. Choose the test layer matching where the contract is violated.

## 12. Common Mistakes When Fixing Bugs with TDD

**Fixing code before having a reproducing test.** The team does not know whether the test can detect the old bug. Run the test on the buggy version first.

**Writing expected to match actual.** The test will legitimize the bug. Expected must be based on confirmed requirements.

**Testing only an input far from the boundary.** Testing with 10 items will not catch a bug that occurs only at exactly 5. Test boundary values.

**Mocking the component under test.** The test skips real logic and cannot reproduce bugs in the implementation.

**Confusing setup errors with Red.** A NullPointerException, compilation error, or undiscovered test does not prove the business rule is wrong.

**Changing multiple things at once.** When the test turns green, it is hard to tell which change resolved the bug. Prefer minimal changes.

**Deleting regression tests after fixing.** Old bugs can return without the pipeline catching them.

**Skipping tests after refactoring.** A test that was green before refactoring does not prove structural changes preserved behavior.

**Testing only on a local machine.** Tests need to live in the suite and run in an appropriate pipeline to guard future changes.

## 13. A Repeatable Practice Workflow

For every bug report, apply this sequence:

1. Record inputs, wrong result, version, and environment.
2. Confirm the right requirement with the rule owner if ambiguous.
3. Trace the data path and component producing the wrong result.
4. Create the smallest test reproducing the bug on the current version.
5. Run the test and confirm Red comes from an expected/actual assertion.
6. Apply the minimal code fix to reach Green.
7. Add boundary cases near the failing condition.
8. Refactor if valuable and rerun tests after each step.
9. Try an intentional mutation to confirm the regression test catches the representative bug.
10. Restore the right implementation, run relevant tests, and include the regression test in the pipeline.
11. Document the decision and link the test to the bug report so maintainers understand why it exists.

## 14. Self-Check List

- [ ] The bug report has concrete inputs and a wrong result.
- [ ] The right rule is confirmed, especially at boundary values.
- [ ] Expected is computed from requirements, not copied from actual.
- [ ] The test ran on the buggy version and failed at the expected assertion.
- [ ] The test was not skipped and did not stop at setup or environment errors.
- [ ] The test calls the real implementation of the component under test.
- [ ] The production code change is small and directly addresses the root cause.
- [ ] The test turns green after the fix.
- [ ] Cases just below, at, and just above the threshold are protected.
- [ ] An intentional mutation causes the regression test to fail.
- [ ] The right implementation is restored and the test passes again.
- [ ] The regression test is kept in the suite and pipeline.
- [ ] The test is placed at the layer matching where the contract was violated.

A bug is fixed with TDD when the team can point to which test reproduces it, why the test was red, which change made it green, and which test will detect if the bug returns. Keeping that scenario in the test suite turns a bug report into part of the project's executable knowledge, supporting safer future fixes and refactors.
