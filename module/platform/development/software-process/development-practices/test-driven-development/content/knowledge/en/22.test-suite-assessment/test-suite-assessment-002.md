# Distinguishing Line, Branch, and Requirements Coverage

When assessing a test suite, the word "coverage" is often used to describe how much code or how many requirements have been tested. However, line coverage, branch coverage, and requirements coverage measure different aspects. A test suite can execute every line of code while still missing conditional branches; it can also achieve high line and branch coverage without verifying an important business rule.

To assess test suite quality, you need to know which question each metric answers, how its denominator is calculated, and what it does not prove. Metrics should be used together with assertion review, boundary data, requirements traceability, and risk analysis. A single coverage percentage should never be treated as proof that software is defect-free.

## 1. Three Types of Coverage Answer Three Different Questions

| Coverage type | Primary question | Measured unit | What it does not prove by itself |
|---|---|---|---|
| **Line coverage** | Which executable lines of code ran at least once? | Executable line of code | That every branch, input value, or outcome was verified correctly |
| **Branch coverage** | Which outgoing directions from decision points were executed? | Branch of a condition or branching construct | That every condition combination, boundary datum, or business rule was verified |
| **Requirements coverage** | Which requirements or acceptance criteria have linked tests? | Requirement, use case, or acceptance criterion | That all related code lines/branches ran, or that linked tests check deeply enough |

Line and branch coverage are typically collected by tools when running tests against code. Requirements coverage requires an identified list of requirements linked to test cases, test suites, or test evidence. It depends on the quality of requirements management and how the team defines the "covered" state.

## 2. Line Coverage

Line coverage measures the percentage of executable lines of code that ran at least once during the measured tests. A common representation is:

\[
\text{Line coverage} =
\frac{\text{Executed executable lines}}{\text{Total measured executable lines}}\times 100\%
\]

For example, if a report records 80 of 100 executable lines executed, line coverage is 80%. Some tools rely on bytecode or their own definition of an executable line, so you should not compare percentages from two different tools or configurations without understanding how they compute the denominator.

Line coverage is useful for finding code that no test exercises. It is especially helpful when reviewing a new change: newly added lines that were not executed can signal a missing test or code that is no longer needed.

However, executing a line is not synonymous with verifying correct behavior. For example, a test may call a method and execute `return total >= threshold`, yet make no assertion on the result, or only pass values that make the condition `true`. The line was executed, yet the `false` branch may remain untested.

## 3. Branch Coverage

Branch coverage measures the percentage of branches at decision points that have been executed. For an `if` statement, there are usually at least two directions: condition true and condition false. For `switch`, branches correspond to the cases recorded by the tool. Compound conditional expressions or ternary operators may also create branches depending on how the tool measures them.

\[
\text{Branch coverage} =
\frac{\text{Executed branches}}{\text{Total measured branches}}\times 100\%
\]

For example, if an `if` is tested only with the condition true, the lines inside the true branch run, but the false branch has not been tested. Branch coverage exposes that gap even when line coverage appears high.

Branch coverage commonly helps identify missing tests for:

- Both true and false outcomes of a condition.
- `switch` cases and the default branch.
- Success and error handling paths.
- Conditions that permit or deny an action.
- Branches related to permissions, states, limits, and invalid data.

Branch coverage also has limitations. If a condition has multiple parts such as `isMember && isDomestic`, tests can hit both true and false outcomes of the overall decision without exercising every combination of each individual condition. Stricter testing standards, such as condition coverage or Modified Condition/Decision Coverage (MC/DC), are used when it is necessary to prove the independent effect of each condition. 100% branch coverage does not equal 100% MC/DC.

## 4. Example: Line Coverage Can Be High While Branch Coverage Is Missing

Suppose a free shipping policy states: domestic orders from members qualify for free shipping from 300,000 VND; guests need at least 500,000 VND; international orders do not qualify for free shipping.

```java
enum CustomerType {
    MEMBER,
    GUEST
}

final class ShippingPolicy {
    private static final long MEMBER_THRESHOLD = 300_000L;
    private static final long GUEST_THRESHOLD = 500_000L;

    boolean hasFreeShipping(
            CustomerType customerType,
            boolean domestic,
            long total) {
        if (!domestic) {
            return false;
        }

        long threshold = customerType == CustomerType.MEMBER
                ? MEMBER_THRESHOLD
                : GUEST_THRESHOLD;

        return total >= threshold;
    }
}
```

An initial test suite might contain two scenarios:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    private final ShippingPolicy policy = new ShippingPolicy();

    @Test
    void grantsFreeShippingToDomesticMemberAtThreshold() {
        assertTrue(policy.hasFreeShipping(CustomerType.MEMBER, true, 300_000));
    }

    @Test
    void rejectsInternationalOrder() {
        assertFalse(policy.hasFreeShipping(CustomerType.GUEST, false, 600_000));
    }
}
```

These two tests traverse the executable lines in the method: the destination check, the `return false` branch, threshold selection, and comparison result. Yet they never enter the guest threshold selection branch (`GUEST_THRESHOLD`), nor do they test totals below the threshold. Therefore, line coverage can reach 100% while branch coverage is still below 100%.

Notice that the `rejectsInternationalOrder` test stops at `!domestic`; it does not exercise the guest threshold logic. Passing `GUEST` in a test does not mean the `GUEST` branch ran. Input data affects branch execution only if execution actually reaches that decision point.

### Adding Tests to Cover Missing Branches

Parameterized tests can clearly express customer type, destination, total, and expected outcome:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingPolicyBranchTest {
    private final ShippingPolicy policy = new ShippingPolicy();

    @ParameterizedTest
    @CsvSource({
            "MEMBER, true, 300000, true",
            "MEMBER, true, 299999, false",
            "GUEST, true, 500000, true",
            "GUEST, true, 499999, false",
            "GUEST, false, 600000, false"
    })
    void evaluatesEachRelevantPolicyPath(
            CustomerType customerType,
            boolean domestic,
            long total,
            boolean expected) {
        assertEquals(
                expected,
                policy.hasFreeShipping(customerType, domestic, total));
    }
}
```

The new cases traverse the guest branch and both outcomes of the threshold comparison. They also verify values exactly at and immediately below the threshold. When evaluating actual branch coverage, inspect your tool's report because branch counting can depend on bytecode and conditional structure.

## 5. Requirements Coverage

Requirements coverage measures the extent to which requirements are linked to tests or verification evidence. The unit is not a line of code or a conditional branch, but a requirement, use case, business rule, or acceptance criterion.

A simple calculation:

\[
\text{Requirements coverage} =
\frac{\text{Requirements with linked tests per defined criteria}}{\text{Total requirements in scope}}\times 100\%
\]

The team must clearly define what "having linked tests" means. States can be distinguished as:

- **Mapped:** at least one test case is linked to the requirement.
- **Implemented:** the test has been implemented in the test suite.
- **Executed:** the test ran in a specific test execution.
- **Passed:** the test ran and achieved the expected outcome.
- **Failed/Blocked:** the test ran and failed or could not run due to dependencies.

If you only count linked requirements, a high rate indicates good traceability but does not prove tests ran or passed. If the report counts requirements with passing tests, clearly state the run timestamp, environment, and software version verified.

### Example of Tracing Requirements to Tests

For the shipping policy in the previous example, the team can assign requirement IDs:

| Requirement ID | Description | Illustrative linked test | Example status |
|---|---|---|---|
| SHIP-01 | Domestic member order from 300,000 VND receives free shipping | `grantsFreeShippingToDomesticMemberAtThreshold` | Mapped; must run to confirm |
| SHIP-02 | Domestic member order below 300,000 VND does not receive free shipping | `rejectsMemberOrderBelowThreshold` | Mapped; must run to confirm |
| SHIP-03 | Domestic guest order from 500,000 VND receives free shipping | `grantsFreeShippingToGuestAtThreshold` | Mapped; must run to confirm |
| SHIP-04 | Domestic guest order below 500,000 VND does not receive free shipping | `rejectsGuestOrderBelowThreshold` | Mapped; must run to confirm |
| SHIP-05 | International order does not receive free shipping regardless of total | `rejectsInternationalOrder` | Mapped; must run to confirm |

When all five requirements in scope have linked tests, mapped requirements coverage is 100%. Only after those tests actually run and pass can passed requirements coverage be reported as 100%. Even then, that result does not prove every line and branch in the implementation ran. A requirement may be verified via an API or acceptance test while some internal error-handling lines remain unexecuted.

Conversely, high line and branch coverage does not guarantee every requirement is tested. Code may be executed by technical tests without assertions verifying a key business rule, or a requirement may never have been added to the test suite.

## 6. Building a Requirements Traceability Matrix

A traceability matrix links requirements to test cases, test types, and results. It helps the team detect untested requirements, obsolete tests, or requirement changes not yet reflected in the suite.

A useful matrix typically has these columns:

- **Requirement ID:** stable requirement identifier.
- **Description / acceptance criteria:** verifiable behavior.
- **Test ID:** one or more linked test cases.
- **Test level:** unit, integration, contract, API, or acceptance.
- **Latest result:** not run, pass, fail, or blocked.
- **Version / environment:** build version and environment where the test was executed.
- **Owner / notes:** responsible person or reason for missing coverage.

For example, a single requirement may need multiple tests: one checking the exact threshold value, another checking just below the threshold, and an integration test confirming threshold configuration data loads properly. A single test may also verify multiple requirements if criteria are related, but the link must be clear enough for reviewers to know which assertion provides evidence for which criterion.

Do not link one test to dozens of requirements just to inflate the rate. Each link needs concrete evidence in the test's input data, action, or assertion.

## 7. Why All Three Coverage Types Are Needed

The three metrics complement one another because they examine three different layers:

| Scenario | Line coverage | Branch coverage | Requirements coverage |
|---|---|---|---|
| Test runs the threshold calculation line but only tests members | May be high | Guest branch is missing | Guest requirement may be missing |
| Test exercises both `if` directions, but assertions do not check business results | May be high | May be high | Requirement is not necessarily verified |
| Acceptance test checks requirement via API without hitting a rare error branch | May not be high | May not be high | Main requirement may be covered |
| Legacy code lacks tests linked to current requirements | May be high due to other technical tests passing through | May be high | Low or untraceable |

When reviewing reports, ask:

1. Are any critical lines of code unexecuted?
2. Are any success, rejection, or error branches unexecuted?
3. Are any requirements or acceptance criteria missing tests?
4. Do linked tests have assertions that truly prove behavior rather than merely calling code?
5. On which version and environment did the tests run?

## 8. High Coverage Does Not Mean Good Tests

Coverage measures executed or traced scope; it does not directly measure assertion quality. A test can execute many lines while only checking that the method does not throw an exception. If the return value is wrong and the test misses it, line coverage can still be high.

Example:

```java
@Test
void calculatesShippingPolicy() {
    policy.hasFreeShipping(CustomerType.MEMBER, true, 300_000);
}
```

The test calls the method and executes the code, but does not verify the result. A test with a clear assertion:

```java
@Test
void grantsFreeShippingAtMemberThreshold() {
    assertTrue(policy.hasFreeShipping(CustomerType.MEMBER, true, 300_000));
}
```

Even a proper assertion protects only one scenario. Tests must be added for other classes and boundaries per requirements. Mutation testing can be used to assess whether tests detect intentional wrong changes, such as changing `>=` to `>` or removing a condition. Mutation score also has limitations, but it provides additional evidence about assertion fault-detection power.

## 9. Advanced Coverage Levels and Condition Combinations

When a decision has multiple conditions, overall branch coverage may not suffice. Consider:

```java
if (isMember && isDomestic && total >= threshold) {
    grantFreeShipping();
}
```

Branch coverage focuses on the overall decision outcome. Tests can make the overall condition true once and false once without proving each sub-condition can independently alter the outcome.

Related concepts:

- **Condition coverage:** each sub-condition takes both true and false values at least once.
- **Condition/Decision coverage:** tests both the overall decision outcome and the true/false values of each sub-condition.
- **MC/DC:** proves each sub-condition can independently affect the decision outcome while other conditions are held appropriately.
- **Path coverage:** tests execution paths through branch combinations; the number of paths can grow very large, especially with loops.

Not every project needs full MC/DC or path coverage. These techniques fit high-risk domains or where industry standards require them. For typical business software, branch coverage combined with boundary tests, decision tables, and requirements traceability is usually a practical baseline; the final choice should rest on project risk and standards.

## 10. Improving a Test Suite Based on Coverage Reports

A helpful workflow is:

1. **Define measurement scope.** Select modules, packages, or changed code; exclude generated or out-of-scope code with clear rationale.
2. **Run tests and generate reports.** Use the same tool, version, and configuration across comparisons.
3. **Find unexecuted lines.** Identify new code, error branches, or dead code; decide whether a test is needed or unused code should be removed.
4. **Find unexecuted branches.** Add true/false, success/failure, valid/invalid, and boundary cases.
5. **Cross-check requirements.** Verify each acceptance criterion has linked tests and corresponding assertions.
6. **Assess assertion quality.** Check whether tests fail on meaningful wrong changes; consider mutation testing for high-risk parts.
7. **Prioritize by risk.** Address payment logic, access control, data, limits, and high-impact branches first.
8. **Re-measure after changes.** Re-run the suite and examine all three perspectives, not just the total percentage.

## 11. Using Coverage in the TDD Workflow

In TDD, tests are written first to describe a small behavior. Coverage can support evaluation after each cycle, but does not replace defining behavior:

1. **Red:** write a test for an unsupported requirement or branch and confirm it fails for the right reason.
2. **Green:** implement the minimum to make the test pass; run relevant tests.
3. **Refactor:** improve structure without changing behavior; re-run tests to confirm.
4. **Assess coverage:** inspect which lines and branches ran, and update links between tests and requirements.
5. **Add targeted tests:** add missing boundary cases, error branches, or acceptance criteria based on risk.

Do not write tests just to turn uncovered lines green. First ask what behavior that line represents, whether it needs to exist, and which test proves that behavior. If code cannot be invoked through a reasonable interface, the design may need review or dead code may need removal.

## 12. Setting Coverage Thresholds Responsibly

A team may set line or branch coverage thresholds in CI to prevent test quality from degrading. When setting them:

- Choose thresholds based on risk, quality history, and code type; do not apply one number across every module.
- Track coverage of new or changed code so low legacy percentages do not drag down or obscure the quality of new changes.
- Discourage empty tests or weak assertions written solely to hit a percentage.
- Handle generated code, thin adapters, and hard-to-test code under a transparent policy.
- Combine requirements coverage reports and test case reviews to see which requirements lack evidence.
- Track trends and exemption reasons instead of looking at a single measurement.

Coverage thresholds are a warning guardrail, not a standalone optimization target. A suite with a lower percentage focused on high-risk rules can be more useful than a suite at 100% built from many tests without meaningful assertions.

## 13. Test Suite Assessment Checklist

- Does line coverage reveal important unexecuted code sections?
- Does branch coverage include success, rejection, and error directions?
- Do compound conditions require condition coverage or MC/DC?
- Does every requirement and acceptance criterion have an ID and linked tests?
- Does the requirements coverage definition distinguish mapped, executed, and passed?
- Do linked tests have specific assertions and representative/boundary data?
- Are mutation testing or reviews used to assess assertion strength in high-risk areas?
- Are reports generated from consistent tools, configurations, and versions for comparison?
- Do coverage thresholds encourage meaningful tests rather than running code just to meet a percentage?

Line coverage tells you which code ran; branch coverage tells you which decision directions were executed; requirements coverage tells you which requirements have linked test evidence. Combining these three perspectives with quality assertions, boundary tests, and risk assessment helps the team understand what the test suite protects and where evidence is still missing.
