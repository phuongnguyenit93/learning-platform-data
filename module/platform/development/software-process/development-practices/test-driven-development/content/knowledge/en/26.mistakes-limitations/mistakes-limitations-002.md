# Skipping Red Step Verification and Not Knowing Whether Tests Can Catch Bugs

In Test-Driven Development (TDD), writing a test first is only meaningful when we confirm that the test actually detects missing behavior. If you write a test and run it only to see it pass immediately, the test might be checking an already-existing behavior, failing to call the target code, being skipped, or having an assertion that is too weak. If the test is red due to configuration, test data setup, or environment errors, we also lack evidence that it is protecting the business rule.

**The Red step** needs to produce a deliberate failure: the test is discovered and executed, reaches the behavior under test, and fails because the current outcome does not yet meet the requirement. After the code turns green, we should also verify whether the test is sensitive enough to catch a plausible bug. A test merely executing through the code does not mean the test can catch a regression.

This lesson explains how to confirm the failure reason during Red, distinguish assertion errors from compilation and setup errors, verify that the test actually calls production code, and then use deliberate changes (mutations) to evaluate fault-detection capability. Examples use Java and JUnit 5.

## 1. Why Must the Red Step Not Be Skipped?

The Red–Green–Refactor cycle relies on a chain of evidence:

1. A new test describes a specific behavior the product needs.
2. The test fails before that behavior is implemented.
3. Production code is added to make the test pass.
4. After refactoring, the test continues to protect the same behavior.

If you skip running the test before writing code, you do not know whether the test actually detects the missing part. The test might:

- Always pass because the assertion does not check an important result.
- Not run due to misconfigured test discovery or being marked disabled.
- Only inspect prepared test data without calling the production component.
- Follow a different branch from the one the requirement is meant to protect.
- Fail due to a setup error, `NullPointerException`, or missing dependency rather than missing behavior.
- Be written to match the code's current output, even if that output violates the requirement.

A test only becomes useful evidence when you know clearly that it ran, what it checked, and why it failed.

## 2. What Makes a Meaningful Red Result?

Suppose the business rule is: orders with five or more items receive a 5% discount on the subtotal. With a subtotal of 10,000 VND and five items, the required discount is 500 VND.

A meaningful Red result has these signs:

- The framework finds the test and confirms the test was executed.
- The Arrange section constructs valid data.
- The Act section calls the exact method or use case under test.
- The assertion compares the actual result against an expected value derived from the requirement.
- The failure shows that actual differs from expected on that exact behavior.

Example of a helpful failure message:

~~~text
expected: <500>
 but was: <0>
~~~

This message shows that the test received a result from the discount calculation, but the current code returned 0 instead of 500.

The following cases are not yet enough to conclude the behavior was checked:

| Run Result | Meaning | Action Needed |
|---|---|---|
| Assertion fails with rule-based expected/actual | Good Red evidence | Safe to implement the behavior |
| Test not found | Test did not run | Fix test discovery or run command |
| Test skipped/disabled | No execution evidence | Find out why it was skipped |
| Compilation fails due to missing type or method | API is not yet sufficient to run the test | Create minimal signature then re-run if appropriate |
| NullPointerException in Arrange or setup | Test data was not prepared properly | Fix setup before evaluating behavior |
| Unrelated connection error or timeout | Environment or dependency caused Red | Isolate dependency or fix environment |
| Test passes even though behavior is not implemented | Test fails to detect the missing part | Check assertion, execution path, and data |

Not every compilation error on the first try is wrong. When a test references a non-existent API, the compiler may report a missing class or method. That is a signal that the code does not yet have the minimal structure for the test to run. However, a compilation error does not prove the assertion will catch wrong behavior. Whenever possible, add a minimal signature with a temporary return value so the test executes and fails at the expected assertion.

## 3. Write Tests from Requirements, Do Not Use Current Output as Expected

Before writing a test, turn the requirement into concrete examples:

| Input | Condition | Expected Result |
|---|---|---:|
| Subtotal 10,000, 4 items | Below threshold | 0 VND |
| Subtotal 10,000, 5 items | At threshold | 500 VND |
| Subtotal 10,000, 6 items | Above threshold | 500 VND |

The expected value must come from the agreed rule. Do not run existing code and copy actual into expected just to make the test green. Doing so turns old behavior into the standard, even when it is wrong.

A test should check a meaningful outcome:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    @Test
    void appliesFivePercentDiscountAtFiveItems() {
        DiscountPolicy policy = new DiscountPolicy();

        long discount = policy.discountFor(10_000L, 5);

        assertEquals(500L, discount);
    }
}
~~~

This test has Arrange (create policy), Act (call `discountFor`), and Assert (check the discount amount). The expected 500 is calculated directly from the requirement: 5% of 10,000.

Do not write an assertion like:

~~~java
assertEquals(
    subtotal * policy.discountPercentFor(itemCount) / 100,
    policy.discountFor(subtotal, itemCount)
);
~~~

If `discountPercentFor` and `discountFor` use the same wrong rule, both sides can produce the same value and the test still passes. Expected values should be independent, explicit, and simple enough to verify by hand.

## 4. Bring the Test to an Observable Failure

If the class or method does not exist yet, a minimal structure may be needed so the test compiles. For instance:

~~~java
public final class DiscountPolicy {
    public long discountFor(long subtotalInCents, int itemCount) {
        return 0L;
    }
}
~~~

This is an intentionally temporary implementation. Running the previous test will produce:

~~~text
expected: <500>
 but was: <0>
~~~

At this point we have confirmed:

1. The test is discovered and run.
2. The production method is invoked.
3. The data reaches the method.
4. The assertion checks the result against the requirement.
5. The temporary implementation does not yet satisfy the rule, so the test is red.

Do not keep this placeholder longer than necessary. After confirming Red, move to Green with the minimal implementation:

~~~java
public final class DiscountPolicy {
    public long discountFor(long subtotalInCents, int itemCount) {
        if (itemCount < 5) {
            return 0L;
        }
        return subtotalInCents * 5 / 100;
    }
}
~~~

When re-run, the test must be green. If the test stays red, read expected, actual, and the stack trace to pinpoint whether the bug is in the condition, calculation, currency unit, or data.

## 5. Confirm the Test Actually Runs

A test can exist in the source code without being executed. Before trusting a Red result, verify:

- The test uses the right framework annotation, such as `@Test` from JUnit Jupiter.
- The test sits in a source set configured by the build tool.
- The run command targets the right module, class, or method.
- The test has no `@Disabled` or assumption causing it to be skipped.
- The test report shows the test ran, not merely that the build finished.
- If using profiles or tags, the test belongs to the group currently being executed.

Example Maven command:

~~~bash
./mvnw -Dtest=DiscountPolicyTest test
~~~

Example Gradle command:

~~~bash
./gradlew test --tests "*DiscountPolicyTest"
~~~

Choose the command matching your project's build tool. When running in an IDE, check the JUnit 5 configuration and the exact test class.

If the build reports `BUILD SUCCESSFUL` with a test count of 0, that is not evidence of a green test. Check the test report, the number of tests discovered, and skipped statuses.

## 6. Read the Exact Failure Cause

When Red appears, do not just look at the red color. Read the error type and location:

### AssertionFailedError

This is usually a sign that the test reached the assertion, but expected and actual differ. Confirm that actual comes from the method under test and expected accurately reflects the requirement.

### Compilation error

The compiler could not build a runnable test. Check package, imports, class names, method signatures, and JUnit dependencies. If the production API does not exist yet, create a minimal signature or adjust the test design before continuing.

### NullPointerException or setup error

The test has not yet reached the behavior under test. Inspect fixtures, constructors, data, and mocks/stubs. Do not alter production logic to hide a test setup bug.

### Timeout or connection error

The test may depend on infrastructure or improper asynchronous synchronization. If the goal is a unit test, replace external services with fakes/stubs. If the goal is an integration test, check the environment and how completion conditions are awaited.

### Skipped test

Look for `@Disabled` annotations, unmet assumptions, tag filters, or environment conditions. A skipped test produces neither Red nor Green evidence.

A helpful practice is writing down the failure reason in one sentence: "The test failed because `discountFor(10000, 5)` returned 0 while the contract requires 500." If you cannot state this sentence accurately, the test may not be checking the right behavior.

## 7. Check Whether the Test Can Catch Bugs After Turning Green

A test turning from red to green proves the current implementation satisfies the written example. It does not prove the test can detect other important bugs.

After Green, ask yourself: **If someone accidentally breaks this rule, will the test turn red?**

This can be checked with an intentional wrong change, commonly called a mutation:

1. Keep the green implementation.
2. Temporarily change a condition or result in a way that introduces a plausible bug.
3. Re-run the relevant tests.
4. Confirm the test fails due to the altered behavior.
5. Restore the correct implementation.
6. Re-run to confirm the test is green.

For example, the correct implementation uses `itemCount < 5` to return 0. Try creating a mutant that changes the condition to `itemCount <= 5`:

~~~java
// Deliberate mutant: wrong right at the five-item threshold.
if (itemCount <= 5) {
    return 0L;
}
return subtotalInCents * 5 / 100;
~~~

The test with five items must fail: expected 500 but actual 0. If the test stays green, check whether the test runs the right class, uses the right data, and has an assertion inspecting the result.

After confirming the test catches the mutant, restore the right condition:

~~~java
if (itemCount < 5) {
    return 0L;
}
return subtotalInCents * 5 / 100;
~~~

Re-run the tests and confirm green. Mutant changes are only used during controlled verification; never commit or release that broken code.

## 8. Try Meaningful Mutants for the Rule

A mutant should represent a mistake a programmer could plausibly introduce by accident. For the discount rule, you can try:

| Correct Rule | Mutant (Simulated Bug) | Test That Must Detect It |
|---|---|---|
| Threshold is 5 or more items | Change `>= 5` to `> 5` | Exactly 5 items must still get the discount |
| Discount rate is 5% | Change 5 to 0 | Discount must equal 5% |
| Use subtotal as the base | Calculate on item count | Non-zero subtotal must produce the right result |
| No discount below threshold | Return 5% for all quantities | Four items must get a 0 discount |
| Result does not exceed subtotal | Remove cap if policy requires a cap | Test maximum discount |

There is no need to create arbitrary mutants or edit every line of code. Choose faults directly related to the requirements and risks of the behavior.

If a mutant fails to break any test, it may mean:

- Boundary cases are missing.
- The assertion does not check an important value.
- The test does not run or calls the wrong object.
- The mutant lies outside the scope of behavior the test is responsible for protecting.
- The mutant is behaviorally equivalent under current conditions.

Distinguish equivalent mutants from missed mutants. Not every textual change produces an observable error.

## 9. Expand Tests to Protect Boundaries

A test at the exact threshold can catch `>=` turning into `>`, yet still not be enough to protect the entire rule. Add cases just below and just above the threshold:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountPolicyBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "4, 0",
        "5, 500",
        "6, 500"
    })
    void appliesDiscountAtAndAboveTheThreshold(
        int itemCount,
        long expectedDiscount
    ) {
        assertEquals(
            expectedDiscount,
            policy.discountFor(10_000L, itemCount)
        );
    }
}
~~~

This test set checks three groups:

- Just below the threshold: no discount yet.
- At the threshold: discount begins applying.
- Just above the threshold: discount still applies.

If the requirements include extra rules such as zero subtotal, negative quantity, rounding, or maximum discount, write separate tests for those rules. Do not cram too many conditions into one test, making failure causes hard to pinpoint.

## 10. Signs of Weak Tests

### No Meaningful Assertion

A method annotated with `@Test` that does not check the result can still be reported by JUnit as passing:

~~~java
@Test
void calculatesDiscount() {
    DiscountPolicy policy = new DiscountPolicy();
    policy.discountFor(10_000L, 5);
}
~~~

This test only proves the method did not throw an error. It does not prove the discount is 500.

### Checking Only That an Object Is Not Null

For object types, `assertNotNull` can confirm a result was created, yet remain too weak if the contract requires a specific value. For primitive `long`, `assertNotNull` does not apply; use an assertion appropriate for the data type.

### Checking Fixture Data Instead of System Output

If a test only asserts the input count before calling the method, it does not protect the discount calculation. Assertions need to relate to the outcome after Act.

### Using a Mock to Generate the Expected Outcome

If you mock the object containing the very rule under test and then assert the mock's return value, the test only verifies test configuration. Keep the implementation of the system under test real; replace collaborators at appropriate boundaries.

### Expected Calculated with the Same Logic as Production

If both test and production call the same helper function to compute expected, a bug in that helper can make both wrong together. Use concrete values or a simple, independent calculation.

### Test Runs but Assertions Cannot Distinguish Right from Wrong

For example, checking that a list only has size 1 when the requirement also specifies the exact element. The test can still pass when the element is wrong. Check the important properties of the outcome.

## 11. Code Coverage Does Not Prove Tests Can Catch Bugs

Code coverage tells you which lines, branches, or methods tests executed according to the measurement tool. It does not tell you whether assertions are strong enough to catch wrong results.

For example, a test can call `discountFor` and reach 100% line coverage while only checking that the method does not throw an exception. If the discount formula is changed from 5% to 0%, the test still passes.

Combine multiple forms of evidence:

| Evidence | Question Answered |
|---|---|
| Test discovery and execution report | Did the test actually run? |
| Expected/actual assertions | Does the test check results against requirements? |
| Boundary tests | Are transition points between rules protected? |
| Mutation or deliberate fault injection | Does the test catch representative bugs? |
| Coverage | Which parts of the code were executed? |

Coverage is useful for finding unexecuted regions of code. Mutation is useful for evaluating whether tests catch certain wrong changes. Neither metric replaces reading requirements and evaluating assertions.

## 12. Process for Confirming Red and Test Sensitivity

When writing a test for a new behavior, proceed in order:

1. Write an example from the requirement with concrete inputs and expected value.
2. Create a test with clear Arrange–Act–Assert.
3. Run that specific test and confirm the framework discovered it.
4. Read the failure type; ensure the test is red at the expected assertion, not in setup or environment.
5. If needed, add the minimal production signature so the test can execute.
6. Implement the minimum needed for the test to turn green.
7. Re-run the test and related tests.
8. Try a mutant representing a plausible bug.
9. Confirm the test turns red for the mutant, then restore the correct code.
10. Re-run to confirm green and keep the regression test.

Not every test needs multiple hand-written mutants. Focus on critical rules, error-prone boundaries, and tests the team does not yet trust. On projects with automated mutation testing, tools can generate and evaluate mutants within a chosen scope.

## 13. How to Handle Tests That Do Not Fail as Expected

| Situation | Check First | Action to Take |
|---|---|---|
| Test is green immediately without implementation | Does the test call the right SUT? Does it have a concrete assertion? | Trace execution path and create a controlled temporary wrong implementation |
| Test not found | Package, annotation, source set, filter | Fix test run configuration |
| Test red due to `NullPointerException` | Arrange, fixture, constructor | Make data valid before Act |
| Test red because dependency is unavailable | External boundary, network, database | Use fake/stub or prepare integration environment |
| Test red due to compilation | API, import, dependency | Create minimal signature or fix configuration |
| Test stays green when formula is broken | Assertion, expected, test discovery | Add tests that distinguish right from wrong |
| Test red in full suite but green alone | Shared state, ordering | Isolate fixtures and clean up state |

If you do not yet know why a test is red, do not continue writing production code. First get the test running to the right assertion and producing an explainable result.

## 14. Self-Check List

- [ ] The test is discovered and executed by the framework.
- [ ] The test has clear Arrange, Act, and Assert sections.
- [ ] Expected comes from confirmed requirements, not copied from current actual output.
- [ ] The test invokes the right production component under test.
- [ ] The Red result is an assertion failure caused by missing behavior.
- [ ] Compile, setup, timeout, or environment errors have been separated from business failures.
- [ ] After Green, the test verifies a meaningful value or state.
- [ ] Boundary cases exist for important conditions.
- [ ] A representative wrong change can make the test fail.
- [ ] After testing a mutant, the right code is restored and tests run green.
- [ ] Code coverage alone is not relied upon to conclude tests are strong enough.
- [ ] The test execution report shows the test was not skipped or ignored.

Do not skip verifying the Red step. Make sure the test runs and fails for the exact missing behavior, and after Green check that a representative bug can make the test turn red again. Combining independent expected values, meaningful assertions, boundary values, and deliberate mutations turns tests into a genuine safety net. As a result, the Red–Green–Refactor cycle rests on clear evidence rather than just a green build indicator.
