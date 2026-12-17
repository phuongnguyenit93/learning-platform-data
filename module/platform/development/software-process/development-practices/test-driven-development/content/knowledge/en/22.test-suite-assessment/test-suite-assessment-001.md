# Assessing Behavioral Deviation Detection Instead of Just Counting Cases

A test suite with many cases or high line coverage does not necessarily detect important defects. Tests are only valuable when they distinguish between correct behavior and incorrect behavior that a user or caller can observe. If code is changed in a way that violates a business rule yet all tests still pass, the test suite is missing a deviation, even though the test count and coverage percentage may look impressive.

Assessing a test suite therefore requires asking: **if the product's behavior is changed in a meaningful way, does the test suite fail in the right place?** Mutation testing helps answer this question by creating small variants of the source code and re-running the test suite. A variant that is made to fail by the tests shows that the test suite detected that change; a variant that stays green shows that it is necessary to examine whether data, an assertion, or a test scenario is missing.

In the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, test suite assessment is directly tied to Red–Green–Refactor: examples must describe behavior, assertions must observe meaningful outcomes, and the test suite must protect rules when code is changed. The goal is to assess deviation detection capability by risk, not to chase case counts or a single coverage number.

## Why Test Count Does Not Indicate Effectiveness

Compare two test suites:

- Suite A has 200 cases, but most of them only call methods and verify that the result is not `null`.
- Suite B has 35 cases, focused on business rules, boundary values, invalid inputs, and critical states.

If a business condition is flipped from `>=` to `>`, Suite A might still pass if no case tests right at the threshold. Suite B can catch it immediately thanks to an example at the boundary. Case count does not tell you which suite is sensitive to that deviation.

Common metrics are useful in different roles:

| Metric | What it tells you | What it cannot prove |
|---|---|---|
| Test count | Size of the test suite | Whether each case has a useful assertion |
| Line coverage | Which lines of code were executed | Whether incorrect results are detected |
| Branch coverage | Which conditional branches were traversed | Whether assertions distinguish correct from incorrect results |
| Test pass rate | Percentage of tests passing in a run | Whether the suite can catch defects that have not yet occurred |
| Mutation score | Percentage of meaningful variants killed by tests under a measurement convention | Overall product quality or coverage of every defect type |
| Defect escape rate | Defects that escaped to post-test environments | That every cause of escaped defects is a lack of tests |

Coverage is still useful for finding unexecuted code regions. However, a line can be executed without any assertion checking the result. A branch can be traversed while the test still accepts an incorrect value. Therefore, coverage is a signal of execution scope; assessing defect detection capability requires examining both the oracle and the test suite's reaction to behavioral changes.

## Identifying Behavioral Deviations to Detect

Before assessing, describe the component's contract in terms of observable behaviors. A behavioral deviation is a difference from the agreed contract, such as:

- Incorrect return value or incorrect state after an action.
- Boundary condition mishandled, for example a value exactly at the threshold placed in the wrong branch.
- Invalid data accepted or valid data rejected.
- A required side effect does not occur or occurs multiple times.
- Wrong exception type thrown, or an error swallowed without notifying the caller.
- Ordering, uniqueness, access permissions, or idempotency violated.
- Retry does not stop at the limit, expiration time is miscalculated, or an invalid state transition is still permitted.

Not every internal change is a behavioral deviation. Renaming variables, extracting methods, or changing data structures without altering the contract should not cause tests to fail. A good test suite is sensitive to the behavior it needs to protect while having low coupling to implementation details outside the contract.

Start with a list of key risks or rules. For each rule, note the inputs, action, expected outcome, and potential failure modes. This list will guide the selection of examples, assertions, and mutation variants.

## How Mutation Testing Works

Mutation testing creates small variants of source code, called *mutants*. Each mutant intentionally alters an expression or behavior, and the tool then runs the test suite against that variant.

For example, the original code checks the free shipping threshold:

```java
return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
```

A mutant might replace `>=` with `>`:

```java
return eligibleSubtotalVnd > 500_000L ? 0L : 30_000L;
```

The two versions differ at the exact value of 500,000 VND. If the test suite has a case at the threshold and asserts the fee is 0, the mutant will make that case fail. If there is no case at the threshold, the mutant may survive and reveal a gap in the test suite.

General process:

1. The tool generates one or more small variants from the source code.
2. The test suite is run against each variant.
3. If a test fails because the variant changed the behavior, the mutant is *killed*.
4. If all tests remain green, the mutant *survived*.
5. The team reviews survived, unexecuted, non-compiling, or equivalent mutants to decide whether tests need to be added.

Mutation testing evaluates the test suite itself. It does not automatically prove that the production code is correct; it indicates whether the test suite detects the specific changes generated by the tool.

## Common Mutant States

State names may vary across tools, but common concepts include:

| State | Meaning | How to review |
|---|---|---|
| Killed | At least one test failed when the mutant ran | Check which test caught it and whether it failed on the right behavior |
| Survived | Relevant tests that ran remained green | Check for missing data, assertions, or scenarios |
| No coverage | No test executed the modified code region | Consider adding tests for risky code regions |
| Timed out | The mutant run exceeded the tool's time limit | Distinguish mutant-induced loops from inherently slow tests or overloaded environments |
| Non-viable | The variant could not compile or run | Usually not evidence that the test suite detects behavioral deviations |
| Equivalent | The variant produces no observable difference within the valid input domain | Verify and exclude from the denominator per measurement convention |

An unexecuted mutant should not be treated as detected by tests. An equivalent mutant also cannot be killed by a valid test because it does not change observable behavior. Clearly distinguish states when reporting; do not lump all non-surviving variants together as "good tests".

## JUnit 5 Example: Does the Test Suite Catch Threshold Bugs?

Suppose a discount policy states that an order with an eligible subtotal of 500,000 VND or more receives a 5% discount; below the threshold receives no discount. This is an illustrative rule; real projects must use an approved policy.

Production code:

```java
public final class DiscountPolicy {
    public int rateFor(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }
        return eligibleSubtotalVnd >= 500_000L ? 5 : 0;
    }
}
```

JUnit 5 test suite:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void returnsZeroBelowMinimumEligibleSubtotal() {
        assertEquals(0, policy.rateFor(499_999L));
    }

    @Test
    void appliesFivePercentAtMinimumEligibleSubtotal() {
        assertEquals(5, policy.rateFor(500_000L));
    }

    @Test
    void appliesFivePercentAboveMinimumEligibleSubtotal() {
        assertEquals(5, policy.rateFor(500_001L));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.rateFor(-1L)
        );
    }
}
```

Consider the following mutants:

| Mutant | Deviation introduced | Case capable of killing the mutant |
|---|---|---|
| Change `>=` to `>` | Value exactly at the threshold is treated as below the threshold | `appliesFivePercentAtMinimumEligibleSubtotal` |
| Return `5` for all non-negative values | Orders below the threshold also receive the discount | `returnsZeroBelowMinimumEligibleSubtotal` |
| Return `0` for all values | Orders meeting the threshold receive no discount | Case at or above the threshold |
| Remove negative check | Negative input is accepted | `rejectsNegativeSubtotal` |

The example shows how three cases—below, exactly at, and above the threshold—plus an invalid input case can detect different deviations. If the case right at the threshold is omitted, the `>=` to `>` mutant can survive even while line coverage remains 100%.

## Reading Mutation Score Properly

A common calculation is:

\[
\text{Mutation Score} =
\frac{\text{Killed Mutants}}
{\text{Killed Mutants} + \text{Survived Mutants}}
\times 100\%
\]

For example, out of 80 evaluable mutants, 68 mutants are killed and 12 mutants survived:

\[
\frac{68}{68 + 12} \times 100\% = 85\%
\]

The denominator in this formula excludes equivalent, unexecuted, or non-runnable mutants. Some tools or reports have different conventions for timeouts and error states; publish the calculation method the team uses rather than directly comparing scores with different definitions.

Mutation score is an analytical aid, not a quality certification. A high score can come from easily detected mutants while missing critical architectural or integration defects. A low score can be skewed by many equivalent mutants or low-risk code regions. More important than an absolute threshold is understanding which mutants survive, what risks they represent, and whether additional tests are needed.

Do not aim for 100% at all costs. Eliminating equivalent mutants can be time-consuming; some variants do not reflect meaningful defects; and overly granular tests written to kill every mutant can lock the design to the implementation. Prioritize deviations that can cause real consequences.

## Mutation Types That Often Reveal Gaps

A mutation operator is a rule a tool uses to generate variants. Common types include:

| Mutation type | Example change | Risk to verify |
|---|---|---|
| Conditional operator change | `>=` to `>` or `<=` to `<` | Boundary value errors |
| Logical operator change | `&&` to `||` | Compound conditions loosened or tightened incorrectly |
| Condition inversion | `if (valid)` to `if (!valid)` | True/false branches inverted |
| Constant replacement | `5` to `0` or changing a limit | Incorrect fees, rates, or limits |
| Return value replacement | Returning `null`, `0`, `true`, or another constant | Wrong result that is still type-valid |
| Call removal | Removing a state update or event emission | Required side effect does not occur |
| Arithmetic operator change | `+` to `-`, `*` to `/` | Incorrectly calculated totals or quantities |
| Exception handling change | Removing a throw or catching and swallowing an error | Error not propagated properly to caller |
| Loop condition change | `i < size` to `i <= size` | Missed or extra elements processed |

Not every tool generates all of the mutation types above. The operator set depends on language, framework, and configuration. Choose operators suited to the project's technology and risks; do not assume every real-world defect can be simulated by a small token substitution.

## Analyzing Surviving Mutants

When a mutant survives, do not rush to add assertions just to raise the score. Investigate in order:

1. **Inspect the changed code:** which expression or behavior did the mutant alter?
2. **Identify inputs that expose the difference:** is there a boundary value, state, or data point where the original and the mutant produce different results?
3. **Check whether the code region ran:** if not, it may be a coverage gap; if it did, the issue may be in the oracle or assertion.
4. **Check the contract:** does that difference actually violate a requirement? If not, the mutant may be equivalent within the valid domain.
5. **Design a minimal example:** choose an input and clear observable outcome to distinguish correct behavior from the mutant.
6. **Add the test at the right layer:** unit test for pure rules, contract test for adapters, integration test for infrastructure interactions.
7. **Re-run original tests and the mutant:** the new test must pass on correct code and make the mutant fail.

A surviving mutant does not always mean a test must be added. The behavior might not belong to the contract, the mutant might be equivalent, or testing at another layer might be more appropriate. Document the reason when excluding a mutant from assessment so the team understands the decision.

## From a Surviving Mutant to a Good Test

Suppose the `>=` to `>` mutant survived. Analysis shows the test suite only uses 450,000 and 600,000 VND. Both values produce the same result in the original code and the mutant. An example right at the threshold is missing.

A new test should express behavior rather than test the operator:

```java
@Test
void appliesDiscountWhenSubtotalEqualsMinimumThreshold() {
    assertEquals(5, policy.rateFor(500_000L));
}
```

This test does not say "must use `>=`"; it says that an order with an eligible subtotal equal to the threshold receives the discount. If the team refactors the expression while preserving the contract, the test remains valid. This is the difference between protecting behavior and locking onto implementation details.

In TDD, this example can be added before fixing code. Run it on the existing version to observe Red, implement or fix the condition to reach Green, then refactor and re-run the entire test suite. Mutation testing then checks whether the new example truly distinguishes the detected deviation.

## Combining Mutation Testing with Coverage

Coverage and mutation testing answer two complementary questions:

- Coverage: did tests pass through this line or branch of code?
- Mutation: when behavior in that code region is altered, do tests detect it?

A low-coverage region often needs review for missing scenarios. A high-coverage region with surviving mutants may have been executed without sufficiently strong assertions. A `No coverage` mutant indicates code untouched by the test suite; a `Survived` mutant indicates the test suite did not distinguish original behavior from the variant in that run.

Use both metrics together with domain understanding. There is no need to force every line to have its own assertion; some lines are simple pass-throughs or generated code. Prioritize risky paths, decision conditions, error handling, and side effects.

## Complementary Techniques for Assessing Detection Capability

Mutation testing is useful, but it does not cover every kind of deviation. It can be combined with:

**Boundary value testing.** Choose values immediately below, right at, and immediately above thresholds; check empty, minimum, maximum, and count limits.

**Property-based testing.** Describe properties that must always hold across many automatically generated inputs, such as non-negative totals or commutativity of money addition within a valid domain. When a failure is found, the tool can shrink the input to produce a reproducible example.

**Metamorphic testing.** When it is hard to know the exact output for every input, verify relationships between runs. For example, adding a line item with a positive price should not decrease the total.

**Contract testing.** Run the same contract suite across multiple adapters or verify interactions between consumer and provider.

**Fault injection.** Deliberately induce timeouts, connection drops, storage errors, or malformed responses to verify system failure handling.

**Regression testing.** When a real defect is discovered, add a reproduction case before fixing it to ensure the defect does not return.

These techniques complement one another. Mutation testing alters code to evaluate tests; fault injection introduces failures in the environment or dependencies; property-based testing explores broad inputs; regression tests preserve evidence from past defects.

## Prioritizing Assessment by Risk

Running mutation testing across the entire repository can be time-consuming. Start with critical areas:

- Calculations of money, fees, taxes, discounts, and balances.
- Access control verification and state transition conditions.
- Payment processing, order handling, and operations with side effects.
- Retries, timeouts, rate/count limits, idempotency, and asynchronous processing.
- Input parsing, boundary validation, and error handling.
- Persistence adapters, mapping, and transactions.

A simple way to prioritize is to evaluate three factors: severity if wrong, likelihood of occurrence, and difficulty of detection after deployment. High-consequence areas should have behavioral examples and strong assertions, even when the project's average mutation score is already high.

Do not pick areas solely because they have many easy-to-kill mutants. Consider which parts could cause financial loss, data leaks, duplicate processing, or service disruption. Mutation testing is most valuable when it serves risk-reduction decisions.

## Using Mutation Testing Tools in a Java Project

For Java, PIT (Pitest) is a popular mutation testing tool. It integrates with the build system, generates mutants using supported operators, runs relevant tests, and produces reports for the team to inspect each mutant's status.

When introducing the tool to a project:

1. Pin plugin and dependency versions according to the repository's version management conventions.
2. Configure the scope of packages or classes to assess.
3. Ensure unit tests can run independently without relying on unstable external data.
4. Start with one high-risk package to check runtime and report quality.
5. Inspect surviving mutant details and links to related tests.
6. Store reports in CI or use them as a baseline to compare across changes.

Exact commands depend on the Gradle/Maven plugin and project configuration. Do not copy a plugin version or a fixed mutation score threshold from another project without checking compatibility and enabled operators.

Mutation testing can be expensive because tests must be re-run many times. Tools typically optimize by running only tests relevant to the mutated line, stopping early once a mutant is killed, or running in parallel. Monitor execution time and limit scope to keep feedback fast enough.

## Setting Thresholds and Tracking Trends

A team can set a mutation score threshold for a package or critical code group, but thresholds must be understood in context:

- Which operator set is enabled?
- How are equivalent mutants handled?
- Are no coverage and timeouts reported separately?
- Which parts of the codebase are excluded from mutation scope?
- Are high-risk areas assessed more deeply?
- Does runtime fit the pipeline?

Tracking trends across changes is usually more useful than looking at a single number. If the score drops, identify which package or mutant type caused the drop. If the score rises while tests become coupled to implementation details or much slower, weigh the benefits against the costs.

Avoid turning mutation score into an individual target or reward/punishment condition. When a team chases scores alone, redundant assertions, internal detail checks, or removal of difficult mutants without risk review can appear. Use metrics as signals to ask questions and improve test design.

## Signs of a Test Suite with Good Detection Capability

- Important business rules have examples at normal and boundary values.
- Assertions verify contract outcomes, states, or side effects.
- Tests fail when a meaningful deviation is introduced, not only when code fails to compile.
- Test data is clear, meaningful, and reproducible.
- Tests are independent, not relying on execution order or uncontrolled external state.
- Surviving mutants are reviewed with clear reasons when no additional test is needed.
- Real defects that slipped through are turned into regression tests.
- Tests focus on public behavior, allowing safe internal refactoring.
- Execution time fits the team's feedback cadence.

No single metric replaces reading tests and understanding the contract. A good test suite both catches significant deviations and makes clear which behavior broke when it fails.

## Common Mistakes When Assessing a Test Suite

- **Equating many tests with high quality:** a large count may repeat the same scenario. Assess by the rules and risks protected.
- **Treating coverage as proof of defect detection:** code may execute while assertions remain weak. Combine coverage with mutation testing and assertion review.
- **Chasing a 100% mutation score:** this can create brittle tests or waste effort on equivalent mutants. Prioritize mutants representing realistic deviations.
- **Adding assertions without understanding the mutant:** assertions might only check internal details. Identify the input and observable outcome to distinguish.
- **Failing to distinguish survived from no coverage:** a missing assertion differs from unexecuted code. Investigate by status.
- **Treating all timeout mutants as killed:** timeouts may stem from environment issues or slow tests. Check the cause before including them in the denominator.
- **Ignoring equivalent mutants:** non-behavior-changing variants can artificially depress scores. Document and exclude them under a transparent convention.
- **Letting tests depend on implementation:** structural changes fail tests even when behavior is unchanged. Verify through the public contract.
- **Not updating tests after production bugs:** the same defect can reappear. Add a regression test demonstrating the bug before fixing it.
- **Assessing only unit tests:** integration, migration, configuration, and communication bugs go undetected. Add appropriate contract and integration tests.

## Test Suite Assessment Workflow in TDD

The following sequence can be applied in an improvement cycle:

1. **Identify behaviors and risks:** record rules, inputs, outcomes, and consequences if wrong.
2. **Review the current test suite:** check test names, data, assertions, independence, and execution scope.
3. **Run tests and coverage:** confirm the suite is stable and find unexecuted critical areas.
4. **Run mutation testing:** generate variants in the selected scope and classify results.
5. **Analyze surviving mutants:** identify observable differences and whether they violate the contract.
6. **Write new behavior-driven tests:** choose a small example that fails the mutant while passing on correct code.
7. **Re-run original tests and the mutant:** confirm the new test truly detects the deviation.
8. **Refactor:** improve fixtures, names, assertions, or test design while still protecting behavior.
9. **Record results:** store the score along with conventions, equivalent mutants, assessed areas, and remaining risks.

In TDD, there is no need to run mutation testing after every line of code. It can be used periodically, before major changes, or on high-risk packages. When a gap is found, return to the Red–Green–Refactor rhythm for the specific example.

## Review Checklist

- [ ] Critical behaviors are described with clear contracts and examples.
- [ ] Test data includes boundary values and risky branches.
- [ ] Assertions verify observable outcomes, not merely `not null` or unnecessary internal calls.
- [ ] Coverage is used to find unexecuted areas, not treated as sole proof of quality.
- [ ] Mutation testing runs on a meaningful scope with a clear scoring convention.
- [ ] Killed, survived, no coverage, timeout, and equivalent mutants are distinguished.
- [ ] Surviving mutants are analyzed against the contract and risk before adding tests.
- [ ] New tests pass on correct code and fail on target mutants.
- [ ] Tests are independent, stable, and do not rely on time or uncontrolled external environments.
- [ ] Escaped real-world bugs are converted into regression tests.
- [ ] Mutation score reports are accompanied by scope, operators, and measurement limitations.
- [ ] Assessment goals focus on detecting meaningful deviations rather than chasing counts or a single score.

## Conclusion

Test suite assessment should focus on the ability to detect behavioral deviations. Test count and coverage show size or execution scope, but do not prove assertions can distinguish correct behavior from incorrect behavior. Mutation testing creates intentional variants to test the suite's reaction; surviving mutants help uncover gaps in data, oracles, or assertions. Combining risk-based analysis, boundary value testing, property-based testing, and regression tests helps the team improve the test suite in a targeted way. In TDD, each example should protect an observable behavior, catch important deviations, and still allow refactoring without locking onto implementation details.
