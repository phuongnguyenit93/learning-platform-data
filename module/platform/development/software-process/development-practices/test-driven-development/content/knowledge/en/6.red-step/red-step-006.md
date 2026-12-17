# Handle Cases Where a New Test Passes Immediately on First Run

In the Red–Green–Refactor cycle, the Red step requires a new test to fail because the behavior being built is not yet satisfied. However, sometimes a developer writes a test case, runs it for the first time, and sees it pass right away. This state is often called **Green on first run**.

Green on first run does not automatically prove the test is wrong. The behavior might already exist in the codebase, be inherited from another component, or have been implemented previously. Yet it is equally possible that the test did not actually run, assertions do not verify what needs checking, setup data is wrong, or the build is running the wrong code. Determine the root cause before deciding the next step.

The goal of this lesson is to distinguish a valid test for existing behavior from a test that has not yet produced meaningful Red feedback, and then choose how to continue TDD without distorting requirements.

## 1. What Does a Meaningful Red Mean?

In TDD, a new case typically passes through three states:

1. **Red:** the test is discovered and executed, but fails because current code does not yet satisfy the expected behavior.
2. **Green:** the developer writes minimal code to make the test pass.
3. **Refactor:** improve code structure while keeping tests passing.

The key point is that Red must come from **the gap between current behavior and the behavior described in the test**. A compilation error from a missing dependency, an undiscovered test, or a build command that does not run tests is not a meaningful Red.

Likewise, a build-success message is not enough to prove the test case ran. Check the report showing that the exact test executed, assertions were evaluated, and it was not skipped.

Green on first run can stem from two categories of causes:

- **Behavior is already satisfied:** current code already does what the test describes. This can be a valid situation when working with existing code.
- **Test is not verifying the right behavior:** the test did not run, checks too weakly, uses wrong data, or does not pass through the production code under test. In that case, the Green state is not trustworthy.

## 2. Check First: Did the Test Actually Run?

When a new test reports passing immediately, confirm that the test runner discovered and executed the exact test method.

With JUnit Jupiter, a normal test requires the Test annotation and must sit in a test source set managed by the build tool. Example:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {

    @Test
    void calculatesDiscountForEligibleOrder() {
        DiscountCalculator calculator = new DiscountCalculator();

        assertEquals(900, calculator.totalAfterDiscount(1000));
    }
}
~~~

After running, the report should show that this class and method were executed. For example, a run summary may look like:

~~~text
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

The numbers must reflect the exact test being checked. If the result reports zero tests run, or the test is listed as skipped, build success does not mean the behavior was verified.

Points to check:

- The test file resides in the test directory, such as Maven's src/test/java.
- Class and method names conform to the build tool's test discovery conventions.
- The Test annotation is imported from org.junit.jupiter.api.Test if the project uses JUnit Jupiter.
- Maven Surefire or Gradle's test task is configured to run JUnit Platform.
- No test filter configuration excludes the new class or method from the run.
- The test is not marked Disabled, skipped by an assumption, or excluded by an environment condition.
- The command ran against the right module and the right project source set.

When in doubt about test discovery, run the specific test class or method using the project's wrapper and read the detailed report. With Maven, you can use Surefire's test-class selection option; with Gradle, you can use the test task's test filter. Then confirm the report lists the exact test name you just added.

## 3. Check Whether Assertions Actually Prove the Behavior

A test can run and pass while its assertions fail to check what needs checking. Read each assertion and ask: if production code implements this behavior wrong, will this assertion fail?

The following examples are usually too weak:

~~~java
@Test
void calculatesDiscount() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertNotNull(calculator);
}
~~~

This test only proves an object was instantiated. It does not check the discount calculation.

~~~java
@Test
void calculatesDiscount() {
    int expected = 900;

    assertEquals(expected, expected);
}
~~~

The assertion is always true because the same value is used on both sides. It does not call production code.

~~~java
@Test
void calculatesDiscount() {
    DiscountCalculator calculator = new DiscountCalculator();

    calculator.totalAfterDiscount(1000);

    assertTrue(true);
}
~~~

The test invokes the method without verifying its result. The code could return any value and the test would still pass.

A valuable test must call the public behavior of the object under test, then compare the actual result with an independently determined expected value. Example:

~~~java
@Test
void calculatesDiscountForEligibleOrder() {
    DiscountCalculator calculator = new DiscountCalculator();

    int actual = calculator.totalAfterDiscount(1000);

    assertEquals(900, actual);
}
~~~

In this example, the assertion checks the result of the actual call. If the business rule is a 10% discount for eligible orders, the expected value 900 must be derived from that rule, not calculated using the method under test itself.

For monetary data, prefer BigDecimal over double and define clear rounding rules. When comparing BigDecimal values, remember that equals also considers scale; use compareTo or an appropriate assertion if the contract only cares about numeric value.

## 4. Check Data and Execution Branch

A test may use input that does not traverse the branch under test. For example, the requirement is to verify discounts for eligible orders, yet the data is below the threshold. Or the test initializes an object with default state, while the behavior under test depends on pre-configured state.

Cross-check four areas:

| Area to check | Question |
|---|---|
| Arrange | Does initial state match the case's condition? |
| Input | Does the input value traverse the intended business branch? |
| Act | Does the test call the right public method or flow? |
| Assert | Does the expected result differ from plausible wrong results? |

For example, suppose the discount rule applies when the order subtotal is 1,000 or more:

~~~java
@Test
void appliesDiscountAtEligibilityThreshold() {
    DiscountCalculator calculator = new DiscountCalculator();

    int actual = calculator.totalAfterDiscount(1000);

    assertEquals(900, actual);
}
~~~

This case tests the exact value at the threshold. Using an input of 500 might only exercise the non-discounted branch and fail to prove the threshold condition is handled correctly.

Also examine values just below the threshold, just above the threshold, empty values, or invalid inputs if the contract specifies them. Green on first run can simply happen because the data never triggered the branch the author thought it was testing.

## 5. Check Test Doubles and Mocks

When using mocks or stubs, ensure the test verifies the behavior of the object under test rather than verifying data supplied by the test double itself.

The example below does not verify DiscountCalculator logic if calculator is actually a mock:

~~~java
DiscountCalculator calculator = mock(DiscountCalculator.class);
when(calculator.totalAfterDiscount(1000)).thenReturn(900);

assertEquals(900, calculator.totalAfterDiscount(1000));
~~~

The test merely confirms the mock returns the configured value. It proves nothing about how the real class calculates discounts.

If the goal is to verify the logic of DiscountCalculator, create the real object and replace only external dependencies that need isolation. Mocks fit verifying contract interactions, such as a business service sending a request to a payment gateway after confirming an order. Stubs fit providing fixed responses from dependencies; fakes fit when a simple working in-memory implementation is needed.

When tests use dependency injection, verify that the right implementation is passed in. A test configuration can accidentally wire a fake that already implements the rule, making the test pass while the intended production class is never invoked.

## 6. Check Executed Code and Build Environment

Sometimes tests run against code different from what the developer just edited. This can happen when:

- Running the wrong module or subproject.
- The IDE and wrapper use different build configurations.
- Multiple classes share the same name across different packages or source sets.
- The build uses stale artifacts or outdated compilation outputs.
- Tests run under a different profile, environment variable, or configuration than expected.

Confirm the imported class path, the active module, and the JDK used by Maven or Gradle. When needed, re-run the target test using the wrapper from the proper project directory and use a clean test task if there is reason to suspect stale build outputs. Avoid overusing clean as a reflex substitute for inspecting reports and configuration.

If tests depend on date/time, timezone, locale, shared data, or external services, check whether those factors route the test through different branches across runs. TDD tests should control dependencies outside the scope of the behavior being verified.

## 7. Use a Deliberate Probe to Confirm Test Sensitivity to Faults

After checking structure and data, you can confirm the test's ability to detect discrepancies using a deliberate probe.

A simple way is to temporarily change the expected value to a value known to be wrong:

~~~java
assertEquals(901, actual);
~~~

Re-run the test. If the test fails with a mismatch between expected and actual, the assertion is active and the test executed. After confirming, restore the exact expected value per the requirement.

A stronger approach uses mutation-testing thinking: temporarily alter a branch in production code in a way that breaks behavior, then verify whether the test catches that change. For instance, if the discount logic is bypassed, the discount-application test must fail. Right after the probe, restore production code and confirm the test passes with the right implementation.

Never leave faulty edits in source code or commit experimental mutations. The purpose is to verify the test's detection power, not to fabricate a fake Red to satisfy a ritual. If the test still passes after a change that ought to break the result, re-examine assertions, data, invoked branches, and behavioral coverage.

Mutation testing tools can automatically generate controlled faulty variants and report which mutations are caught by tests. This is a useful way to evaluate test suite quality, especially when a project has many rules and logic branches.

## 8. What to Do If Current Code Already Satisfies the Behavior?

After confirming the test executed, assertions are strong enough, data is right, and real code was actually called, you may conclude the behavior already exists in the current implementation. In that case, Green on first run is a valid result.

This situation often arises when:

- Adding tests for legacy code that lacks tests.
- A behavior was implemented as a consequence of an earlier feature.
- A parent class or shared component already provides the required behavior.
- A previous change intentionally or incidentally satisfied the new requirement.
- The new test describes a case the current implementation already supports.

Handle it using these steps:

1. **Keep the test if it accurately describes the contract.** A passing test still holds regression value, protecting existing behavior against future changes.
2. **Note that the behavior already existed.** Do not report that this test drove the implementation through a Red–Green cycle if it never produced Red feedback.
3. **Evaluate remaining missing cases.** Return to the test list and choose the next unmet behavior, or an untested boundary/risk.
4. **Continue TDD with a new case.** Write a test for missing behavior, confirm Red for the right reason, then implement minimal code.
5. **Refactor when warranted.** If the new test shows the existing design is already sufficient, there is no need to change structure merely to look busy.

Tests added to existing code can be viewed as **characterization tests** when the goal is to document current behavior. If current behavior matches the requirement, the test becomes a protective layer for that contract. If current behavior violates the requirement, the test must express the correct result and fail until the code is fixed.

## 9. Diagnostic and Action Table

| Observation | Possible cause | Recommended action |
|---|---|---|
| Build succeeds but tests run equals 0 | Test not discovered or wrong module executed | Check source set, class name, annotations, and filters |
| Test marked skipped | Disabled, assumption, or environment condition | Inspect skip reason and adjust condition configuration |
| Assertion always true | Comparing identical values or checking a constant | Write independent expected value and verify real object result |
| Test calls method without checking result | Missing assertion or irrelevant assertion | Define observable postconditions |
| Test uses mock pre-returning expected | Testing the mock instead of the implementation | Instantiate real object; mock only out-of-scope dependencies |
| Input does not traverse target branch | Wrong Arrange or test data | Pick matching state and boundary values |
| Test runs against stale code or another module | IDE/wrapper config or artifact mismatch | Run target test via wrapper on right project and verify module |
| Test is sound, runs properly, current code satisfies requirement | Behavior already exists | Keep as regression/characterization test and pick missing case |
| Test stays green when logic is deliberately broken | Test is insensitive to that behavior | Fix assertions, data, or test scope |

## 10. Workflow for Handling Green on First Run

When encountering this situation, proceed in order:

1. **Read the test report:** confirm the exact class and method ran and were not skipped.
2. **Re-read assertions:** identify which actual outcome the test checks and whether expected is independent.
3. **Inspect Arrange and Act:** confirm state, inputs, and calls traverse the intended branch.
4. **Check test doubles:** ensure the target implementation is invoked, not a mock returning expected directly.
5. **Check build target:** confirm the right module, JDK, source set, and source code executed.
6. **Probe test sensitivity:** use a deliberate wrong expected value or temporary mutation to confirm the test catches discrepancies.
7. **Draw a conclusion:** if the test has a defect, fix the test; if the behavior already exists, keep and record the test; if behavior does not exist yet the test still passes, keep hunting for defects in setup, branching, or environment.

Never change expected values merely to make a test fail, and never edit production code to create an artificial failure. Red has value only when it reflects an unmet requirement.

## 11. Example of Deciding the Next Step

Suppose the team is building a 10% discount feature for orders from 1,000 upward. A developer writes a test checking a 1,000 order and gets 900 on the first run.

After diagnosis:

- Test runner confirms the method ran.
- The test calls the real DiscountCalculator object.
- Assertion compares the result against 900 derived from the requirement.
- Input 1,000 is right at the threshold.
- Current implementation already contains the 10% discount logic.
- Temporarily changing expected to 901 makes the test fail.

Conclusion: the test is valid and the current implementation already satisfies the behavior. Keep the test to protect the threshold discount rule. Next, you might pick a case checking order 999 to confirm no discount below the threshold, or 1,001 to check above the threshold. If one of those cases fails, that is the Red starting point for the missing behavior.

If the wrong-expected probe still passes, you cannot yet conclude the implementation is correct. Re-check test discovery, assertions, data, and invoked code before proceeding.

## 12. Checklist Before Accepting a Green-on-First-Run Case

- [ ] Report confirms the exact test executed.
- [ ] Test was not skipped or excluded from the run.
- [ ] Assertions check actual outcomes from the object under test.
- [ ] Expected values are determined independently of the implementation.
- [ ] Arrange creates the required state and data accurately.
- [ ] Act invokes the right public behavior.
- [ ] Mocks/stubs do not mistakenly replace the logic under test.
- [ ] Build runs the right module, source set, and JDK.
- [ ] Test fails when expected is deliberately replaced with a wrong value.
- [ ] If the implementation already satisfies the behavior, the test is kept as a regression test and the test list is updated.

Green on first run is a signal to investigate, not a reason to manufacture an error. When the test genuinely checks the right behavior and existing code already satisfies it, record that fact and pick the next case. When the test is not yet reliable, fix the root cause so every Red–Green–Refactor pass delivers accurate feedback and moves the design forward based on real requirements.
