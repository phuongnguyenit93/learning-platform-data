# Why High Coverage Does Not Prove Assertions Are Strong Enough

Test coverage shows which parts of the code were executed when running a test suite. It is a useful signal for finding untested areas, but it does not indicate whether tests verify the right outcome or catch defects. A test can run through every line of a method and still pass when the business result is wrong, because it has no assertion or its assertion is too weak.

In **Practicing Test-Driven Development with the Red–Green–Refactor Cycle**, tests must describe behavior via a failing example before implementation, make minimal code to turn the test green, and protect behavior during refactoring. Therefore, assessing test suite quality requires looking at both coverage and assertion strength. This article explains the limits of coverage, how to spot weak tests, how to use mutation testing, and how to improve a test suite with JUnit.

## What Does Coverage Measure?

Coverage measures the extent to which code is executed during a test run. Depending on tools and configuration, reports may include several types:

| Metric | Meaning | What cannot be concluded from this metric alone |
| --- | --- | --- |
| Line coverage | Percentage of lines executed at least once | Whether those lines were checked for correct results |
| Statement coverage | Percentage of statements executed | Whether all results or decision branches were verified |
| Branch coverage | Percentage of decision branches traversed, usually including true and false | Whether compound conditions were thoroughly checked per component |
| Method coverage | Percentage of methods invoked | Whether methods were tested with sufficiently diverse data |
| Condition coverage | Extent to which sub-conditions evaluate to both true and false | Whether all condition combinations or paths were tested |

For example, a test calling `calculateDiscount()` executes the lines in that method. If the test only asserts the result is not `null`, coverage can rise substantially even though actual verification is very low.

Coverage answers the question **"which code ran?"**. Assertions answer **"what did the test prove?"**. The two questions are related, but neither replaces the other.

## Example: High Coverage Yet Weak Tests

Suppose an application applies a 10% discount for members when the order subtotal is at least 500,000 VND:

```java
final class DiscountCalculator {
    int discountFor(int subtotal, boolean member) {
        if (member && subtotal >= 500_000) {
            return subtotal / 10;
        }
        return 0;
    }
}
```

A weak test might call the method without checking the result:

```java
import org.junit.jupiter.api.Test;

class DiscountCalculatorWeakTest {
    @Test
    void calculatesDiscount() {
        var calculator = new DiscountCalculator();

        calculator.discountFor(600_000, true);
    }
}
```

This test can execute both branches of the `if` if a call for a non-member is added. Line/branch coverage reports could then be very high, yet if the implementation returns `0` for every case, the test still passes. No assertion verifies the discount policy.

Even when an assertion is present, checking too loosely fails to protect behavior:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;

class DiscountCalculatorWeakAssertionTest {
    @Test
    void memberReceivesDiscountAtThreshold() {
        var calculator = new DiscountCalculator();

        int discount = calculator.discountFor(500_000, true);

        assertTrue(discount >= 0);
    }
}
```

If the method always returns `0`, the assertion `discount >= 0` still holds. The test cannot distinguish the correct result `50_000` from the wrong result `0`.

## Strong Assertions Must Verify the Contract

A strong assertion verifies a specific result or a meaningful behavioral property. It must fail when the implementation violates the requirement being protected.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Test
    void appliesTenPercentDiscountToEligibleMember() {
        int discount = calculator.discountFor(500_000, true);

        assertEquals(50_000, discount);
    }

    @Test
    void givesNoDiscountToNonMember() {
        int discount = calculator.discountFor(500_000, false);

        assertEquals(0, discount);
    }

    @Test
    void givesNoDiscountBelowThreshold() {
        int discount = calculator.discountFor(499_999, true);

        assertEquals(0, discount);
    }
}
```

These three tests do not merely execute branches—they verify the outcome of each rule. If `>=` is changed to `>`, the test right at the threshold fails. If the member check is removed, the non-member test fails. If the method always returns `0`, the eligible member test fails.

A good assertion does not have to compare a fixed number. It can verify post-action state, the right exception type, persisted data, or an important invariant. What matters is that the assertion ties to the contract and sufficiently distinguishes correct behavior from likely wrong behaviors.

## Common Types of Weak Assertions

### Checking Only for Non-Null

```java
assertNotNull(result);
```

Checking non-`null` is useful when the contract only requires that a result exists. But if the result has important fields, this assertion does not prove those fields are right. Verify the necessary values or state:

```java
assertNotNull(result);
assertEquals("ORD-42", result.orderId());
assertEquals(50_000, result.discount());
assertEquals(450_000, result.amountDue());
```

### Overly Broad Boolean Checks

```java
assertTrue(total >= 0);
```

This condition can miss major discrepancies. If the total should equal a specific value, assert it directly. If the input domain is broad, verify a mathematical property that truly needs protection, such as the total being no less than each component when all components are non-negative.

### Checking Exceptions Without Verifying Cause

```java
assertThrows(RuntimeException.class, () -> service.submit(command));
```

`RuntimeException` is too broad; many unrelated errors can make the test pass. If the contract specifies an input error, check the exact exception type or error code:

```java
var error = assertThrows(IllegalArgumentException.class,
        () -> service.submit(command));
assertEquals("amount must be positive", error.getMessage());
```

Verify message wording only when that phrasing is a stable part of the contract. For APIs, structured error codes are usually more durable than display messages.

### Assertions Unrelated to the Test Name

If the test name is `rejectsExpiredToken()` yet the assertion only checks that the object is non-null, the test does not prove the token was rejected. The name, data, action, and assertion must all describe the same behavior.

### Assertions That Only Verify Internal Calls

Verifying that a private helper was called or that an internal collaborator was called a specific number of times can lock the test to the implementation. Verify interactions only when they are part of the boundary contract, such as a payment request sent with the right amount or an email sent after an order is saved.

## Coverage Does Not Tell You Whether Data Is Diverse Enough

A branch can be executed with a single value and still contain a boundary bug. For instance, `subtotal >= 500_000` can be traversed with `600_000`, yet accidentally using `>` is only exposed at exactly `500_000`.

When assessing a test suite, examine whether data represents equivalence classes and boundary values:

- Value immediately below the threshold.
- Value exactly equal to the threshold.
- Value immediately above the threshold.
- Minimum/maximum valid values.
- Empty, missing, or null values if the contract allows them to occur.
- Malformed or out-of-domain data.
- Condition combinations that can change the decision.

For example, in the discount policy, branch coverage could be satisfied by just two tests: one for an eligible member and one for an ineligible case. Yet those two tests might not distinguish a non-member from a member below the threshold. When two conditions have independent business meaning, write separate tests to prove each condition.

## Reading Coverage Reports Properly

Do not treat an overall percentage like 90% as proof that 90% of behaviors have been verified. Read reports by code area and risk:

1. Find classes or packages with low coverage and assess their criticality.
2. Check whether uncovered lines/branches lie in business logic, error handling, or security boundaries.
3. Open the tests providing coverage for critical lines to inspect their assertions.
4. Check whether test data covers thresholds and decision branches.
5. Inspect methods with multiple branches that are verified by only one broad assertion.
6. Combine coverage with test reviews and mutation testing rather than optimizing a single number.

Low coverage can indicate untested areas, but high coverage does not prove strong tests. Also be cautious with generated code, simple getters/setters, configuration code, or out-of-scope code: they can shift the overall percentage without reflecting behavioral risk.

## Mutation Testing: Checking Whether Tests Catch Wrong Changes

Mutation testing evaluates test strength by introducing small, intentional changes into production code, called **mutants**, and re-running the test suite. If a test fails, the mutant is **killed**. If all tests stay green, the mutant **survived**, indicating the tests might not detect that change or the mutant does not alter tested behavior.

Common mutation operators:

- Changing `>` to `>=` or vice versa.
- Changing `==` to `!=`.
- Replacing `&&` with `||`.
- Replacing a return value with `0`, `null`, `true`, or `false`.
- Removing a method call or a statement.
- Replacing addition with subtraction or replacing an operand.

In the discount example, a mutant changing `subtotal >= 500_000` to `subtotal > 500_000` is caught only if a test checks right at the threshold. A mutant removing the `member` condition is caught only if a test checks a non-member at or above the threshold.

### Example: Checking a Mutant by Reasoning

| Wrong change | Test needed to detect it |
| --- | --- |
| Always return `0` | Test an eligible member and expect the specific discount amount |
| Remove member condition | Test a non-member at the threshold |
| Change `>=` to `>` | Test right at the threshold |
| Change `subtotal / 10` to `subtotal / 100` | Test verifying the exact discount amount |
| Give discount to all orders | Test an order below the threshold |

Mutation testing is useful because it asks whether tests detect certain concrete faults. However, mutation score is not the probability that the software has no bugs. A mutant can be an equivalent mutant, unreachable, or unrepresentative of important failure modes in the system.

## Using PIT with a Java Project

PIT (PITest) is a popular mutation testing tool for Java. It creates mutants at the bytecode level and runs tests to determine which mutants are killed or survive. PIT can be configured via Maven or Gradle plugins; plugin versions and configuration must be compatible with the project's Java, JUnit, and build tool.

Illustrative Gradle configuration example:

```groovy
plugins {
    id "info.solidsoft.pitest" version "<pitest-gradle-plugin-version>"
}

pitest {
    targetClasses = ["com.example.order.*"]
    targetTests = ["com.example.order.*Test"]
    threads = 4
    outputFormats = ["HTML", "XML"]
}
```

Replace the placeholder with the plugin version suited to your project and check the corresponding JUnit 5 plugin configuration if needed. Restricting `targetClasses` to one important package helps you start faster than running mutation across the entire system.

After running PIT, inspect surviving mutants and check each case:

- Is the test missing an assertion?
- Does the data fail to hit a branch or boundary value?
- Is the mutant behaviorally equivalent within the valid input domain?
- Did the test fail, but for a reason unrelated to the mutant?
- Can the code be simplified to eliminate an unnecessary condition or branch?

Do not add assertions solely to kill a mutant if those assertions check internal details outside the contract. First determine whether the mutant can produce an observable error and which behavior the test should protect.

## Mutation Score and How to Interpret It

Mutation score is typically calculated from the number of killed mutants relative to evaluable mutants, depending on how the tool handles equivalent mutants or execution errors. Formulas and denominators can vary between tools, so read the definition in the report rather than comparing figures across different configurations.

A low mutation score in an important business package is a signal to investigate. A high score still does not prove the test suite is complete: mutation operators only simulate a finite set of changes and do not represent all logic bugs, integration bugs, security flaws, or misunderstood requirements.

Use mutation score to find specific weaknesses and track trends across the same scope/configuration. Do not set a single threshold as a target for the whole project when packages have different risks and characteristics.

## Combining Coverage, Assertions, and Mutation Testing

These three perspectives complement each other:

| Perspective | Question | Usage |
| --- | --- | --- |
| Coverage | Which code was executed? | Find untested areas or unexecuted branches |
| Assertion review | What is the test verifying? | Check expected/actual, state, and protected contract |
| Mutation testing | Do tests catch certain wrong changes? | Find weak assertions or missing data via surviving mutants |

For example, coverage shows the discount calculation branch ran. Assertion review reveals the test only checked `discount >= 0`. Mutation testing creates a mutant returning `0` and shows the test still passes. The team then has concrete evidence that the expected discount amount must be verified.

Not every project needs to run mutation testing on every commit. You can start with packages containing critical business logic, running on a schedule or in a separate pipeline. Coverage and unit tests should still provide regular feedback; mutation testing adds a deeper assessment layer.

## Assessing Assertion Quality by Behavior

When reviewing a test, ask:

- If the implementation always returns a default value, does the test fail?
- If an operator at a threshold is changed, does the test catch it?
- If a business condition is removed, does the test fail?
- If the result is wrong yet still non-null or positive, does the assertion catch it?
- Does the test verify post-action state or persisted data when that is part of the contract?
- Does the assertion check the right error type or key error code?
- Do the test name, data, and assertion all describe one behavior?
- Could the test pass because it has no assertion, the assertion is not executed, or the test never reaches the right branch?

A good test usually has a clear Arrange–Act–Assert structure. Prepare meaningful data, invoke one primary action, and assert observable outcomes. Multiple assertions are fine if they protect one behavior together, but avoid packing independent scenarios into one hard-to-diagnose test.

## TDD Helps Avoid Tests Written Only to Increase Coverage

In TDD, tests are written before production code is implemented. This helps avoid the habit of writing tests afterward merely to execute existing lines. A quality workflow:

1. **Red:** write a test describing an unmet behavior or boundary case; run it and confirm it fails for the right reason.
2. **Green:** write minimal code so the specific assertion succeeds.
3. **Refactor:** improve structure while keeping tests green.
4. **Assess the test:** consider whether a plausible wrong change would make the test fail; use mutation testing where appropriate.

If tests are only added after implementation is finished to raise coverage, the author may inadvertently test the existing behavior without confirming requirements. Writing tests first forces the team to state the expected result before knowing how the code will be implemented.

## Pitfalls of Chasing Coverage Percentages

### Setting High Coverage Targets at All Costs

A blanket coverage threshold can encourage writing tests for getters/setters or low-risk branches while critical logic still has weak assertions. Use coverage as an indicator and assess by the risk of each code region.

### Writing Tests Just to Execute Lines

Tests that call methods without assertions make reports look nicer without protecting behavior. During review, identify which wrong changes the test would fail on.

### Using Overly Broad Assertions

`assertNotNull`, `assertTrue(result >= 0)`, or `assertThrows(RuntimeException.class, ...)` may be valid under some contracts, but are often insufficient when requirements are more specific. Verify meaningful values, states, or error types.

### Running Mutation Testing Without Inspecting Mutants

A mutation score number does not explain what the test suite lacks. Read surviving mutants and decide whether to add tests, strengthen assertions, or exclude equivalent mutants.

### Killing Mutants by Checking Internal Details

Mocking every call or verifying private method ordering may kill mutants while making tests brittle. Prefer checking external behavior and boundary contracts.

### Ignoring Flaky Tests

Flaky tests can undermine pipeline reliability. Non-deterministic tests do not provide strong evidence even with high coverage. Control time, data, shared state, and external dependencies.

## Test Suite Assessment Workflow

The following sequence can be used in periodic reviews:

1. **Identify risk areas:** select business logic, money handling, authorization, state, or critical adapters.
2. **Read coverage by package/class:** find unexecuted lines and branches.
3. **Read the tests producing coverage:** check whether data, test names, and assertions verify the contract.
4. **Try plausible wrong changes:** think about errors such as flipping operators, removing conditions, returning default values, or omitting state updates.
5. **Run targeted mutation testing:** inspect surviving mutants in critical regions.
6. **Improve tests:** add boundary data or specific assertions; do not add tests just to increase count.
7. **Re-run the suite and check stability:** confirm tests are independent, repeatable, and runnable in CI.

## Practice Roadmap

| Stage | Exercise | Signs of mastery |
| --- | --- | --- |
| 1. Read coverage | Generate line and branch coverage reports for a business class | Can explain executed lines/branches and uncovered parts |
| 2. Spot weak assertions | Review tests checking only null, broad booleans, or having no assertions | Can name a wrong change that the current test still lets pass |
| 3. Improve tests | Write tests with specific expected values, states, and boundary data | Tests fail when behavior violates the contract |
| 4. Try mutation | Run PIT on a small package | Can interpret killed/survived mutants and their causes |
| 5. Handle surviving mutants | Add tests or identify equivalent mutants | Has clear rationale for each test change or exclusion decision |
| 6. Periodic assessment | Combine coverage, assertion review, and mutation testing | Reports reflect risk and behavioral quality, not just one percentage |

## Test Suite Quality Review Checklist

- Coverage is used to find unexecuted regions, not treated as sole proof of quality.
- Important tests have specific assertions tied to the business contract.
- Tests distinguish correct results from plausible wrong results.
- Thresholds and independent conditions have appropriate representative data.
- Exceptions are checked for exact type or error code when required by the contract.
- Assertions do not lock tests to unnecessary internal details.
- Mutation testing is used purposefully and surviving mutants are reviewed.
- Equivalent mutants are distinguished from real test gaps.
- The test suite runs stably, independently, and can reproduce failures.
- TDD is used to define expected behavior before implementation.

High coverage shows that the test suite traversed many parts of the code, but only meaningful assertions confirm behavior. When combining coverage reports with assertion review and mutation testing, the team can spot tests that run without checking, add boundary data, and protect important rules. That is how test suite assessment aligns with the goals of Red–Green–Refactor: fast feedback and trustworthy evidence as software changes.
