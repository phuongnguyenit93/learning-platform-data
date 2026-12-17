# Confirm the Test Fails Specifically for the Missing Behavior

In Test-Driven Development (TDD), the **Red** step begins with a test describing desired behavior and running that test before implementing the behavior. The goal is not merely to see a failure indicator. We need to confirm that the test compiled, executed, traversed the right code path, and failed at the check that accurately reflects what the product cannot yet do.

A meaningful red test tells us three things: the requirement has been expressed as an observable expectation; the test data actually triggers the behavior under test; and the current code does not yet satisfy that expectation. If the test fails because of a wrong import, missing class, missing configuration, timeout, or an error in test data setup, we do not yet have evidence that the behavior is missing. Fix the secondary cause first and re-run to confirm Red for the right target.

## 1. Red Is Evidence About Behavior

Suppose a business rule states: orders with a subtotal of 500,000 VND or more receive free shipping. A good test must construct an order right at the threshold and verify the fee equals 0. If the current code still charges the standard fee, the test will fail at the assertion with concrete actual and expected values.

In the Red–Green–Refactor cycle, the Red step validates the quality of the test itself before we rely on it to guide code changes. Without observing this step, the test might not be checking what we think it is checking. For example, the test might use data that never enters the free-shipping branch, the assertion might always evaluate to true, or JUnit might not discover the test at all.

A satisfactory Red run has these signs:

- The test compiles and JUnit confirms the new test executed.
- The test fails at the specific assertion or behavioral expectation.
- The error message shows that the actual value differs from the expected value, or that the expected behavior did not occur.
- Setup data brought the program to the exact condition under test.
- Related baseline tests continue running normally, helping isolate the failure to the new behavior.

Red is not the end goal. It is the step confirming that the test can detect the gap between current behavior and desired behavior.

## 2. Example: Confirming Free Shipping at the Threshold

Suppose the fee calculator class already exists, but currently always returns the standard fee:

```java
final class ShippingFeeCalculator {
    long calculate(long subtotal) {
        return 30_000L;
    }
}
```

The new requirement states that orders with a subtotal from 500,000 VND receive free shipping. We write a test describing the exact condition at the threshold:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {

    @Test
    void waivesShippingAtFreeShippingThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        long fee = calculator.calculate(500_000L);

        assertEquals(0L, fee);
    }
}
```

When running the test, the expected result is `0`, while the current code returns `30_000`. JUnit reports an assertion failure. This is a meaningful Red: the test ran, called the right method, used input right at the threshold, and showed that the outcome does not yet satisfy the free-shipping rule.

An illustrative failure message might look similar to:

```text
expected: <0>
 but was: <30000>
```

This message tells us the gap that needs to be resolved. We do not yet need to know whether the code will use an `if`, a pricing strategy, or a policy configuration. The test only verifies the external contract: at the threshold, the shipping fee equals 0.

If the test fails to compile because `ShippingFeeCalculator` or `calculate` does not exist yet, create the minimal declaration so the test can run. Compilation errors help detect missing APIs, but do not yet prove that business behavior fails. In this example, the class already exists, so we receive direct evidence from the assertion.

## 3. Distinguish Target Failures from False Failures

Not every red outcome is a valid Red. Read the failure cause before moving to Green.

| Test run outcome | Is it a target Red? | How to handle |
|---|---|---|
| Assertion reports expected `0`, actual `30000` | Yes, if input and requirement are correct | Record missing behavior and implement minimal code. |
| Test fails to compile due to wrong import or missing dependency | Not yet | Fix configuration or syntax and re-run. |
| JUnit reports no tests found or zero tests executed | No | Check class name, annotations, source set, and run command. |
| `NullPointerException` occurs in the Arrange section | Not yet | Fix data setup or fixture so the test reaches the action under test. |
| Database connection fails when the test only needs to verify a simple rule | Not yet | Isolate dependencies or pick an appropriate test layer. |
| Test times out due to network calls or unbounded waiting | Not yet | Control time dependencies and make the test repeatable. |
| Assertion fails in an unrelated existing behavior | Insufficient evidence for the new behavior | Establish baseline status and find the root cause of the existing test. |

What must be confirmed is that the test reached the intended action and failed because the action's outcome did not meet the requirement. If an error occurs before the assertion, we do not yet know what the behavior under test actually produces.

## 4. Step-by-Step Process to Confirm Red

When adding a new test, follow this sequence:

1. **Pick one small behavior.** Describe the condition and expected outcome in business terms. Avoid testing multiple new rules in the same test.
2. **Create data that triggers the right behavior.** Choose inputs entering the branch to test, including boundary values if the rule has a threshold.
3. **Call the public API.** Perform the action as an actual caller would. Do not invoke private methods just to force a failure.
4. **Write a specific assertion.** Verify the observable outcome, state, or contract error.
5. **Run the new test specifically.** Check that JUnit discovered and executed the test, rather than only seeing a build status.
6. **Read the failure cause.** Confirm the test is red at the expected assertion and the input data matches what was intended.
7. **Check related baseline tests.** Ensure the new failure is not merely a side effect of the environment or an uncontrolled change.
8. **Record Red before moving to Green.** Once the behavioral gap is clearly understood, write the minimal amount of code to turn the test green.

```mermaid
flowchart TD
    A[Choose behavior and expected outcome] --> B[Prepare data matching condition]
    B --> C[Write test via public API]
    C --> D[Run new test]
    D --> E{Did test execute?}
    E -->|No| F[Fix config, syntax, or test discovery]
    F --> D
    E -->|Yes| G{Failed at behavioral expectation?}
    G -->|No, secondary error| H[Fix setup or isolate dependencies]
    H --> D
    G -->|No, test passed| I[Check requirement and test sensitivity]
    I --> D
    G -->|Yes| J[Red confirmed]
    J --> K[Move to Green]
```

There is no need to save screenshots for every run. What matters is being able to read the test report and clearly explain why it failed. For complex changes, recording the test name, input, expected outcome, and assertion message makes review easier.

## 5. Write Assertions Capable of Detecting Missing Behavior

Assertions must be specific enough to distinguish right behavior from wrong behavior. A test that merely calls a method without checking the result can pass even if the feature does nothing.

For example, the following test has no assertion:

```java
@Test
void calculatesShippingFee() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    calculator.calculate(500_000L);
}
```

The test can pass even if the method always returns `30_000`, returns `0`, or enforces no rules at all. JUnit only knows the test finished without throwing an error. Add a meaningful expectation:

```java
assertEquals(0L, calculator.calculate(500_000L));
```

Similarly, avoid overly broad assertions:

```java
assertTrue(calculator.calculate(500_000L) >= 0L);
```

This condition accepts even a fee of `30_000`, so it fails to detect that free shipping has not been implemented. Assertions should compare against specific values or express the rule accurately enough.

When checking collections, verify exact elements and ordering if ordering belongs to the contract. When checking state, verify the required state rather than merely checking that an object is non-null. When checking exceptions, verify the exact exception type and check the message only if it is part of the contract.

## 6. Choose Data That Guides the Test into the Right Branch

A test can fail because the input does not trigger the rule the author intended to check. With the free-shipping rule from 500,000 VND, representative values should include just below the threshold, at the threshold, and just above the threshold:

| Subtotal | Expectation | Purpose |
|---:|---:|---|
| 499,999 | 30,000 | Confirm orders below the threshold still pay the fee. |
| 500,000 | 0 | Confirm the threshold counts as eligible. |
| 500,001 | 0 | Confirm values above the threshold receive free shipping. |

If a test uses `499_999L` yet expects free shipping, it is testing a rule different from "from 500,000 upward". If a test uses a large value without checking the boundary, it can miss a bug using `>` instead of `>=`.

When unsure whether the test enters the right branch, review input conditions, fixtures, configuration, and initial state. A parameterized test can be used once cases belonging to the same rule have been identified:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

@ParameterizedTest
@CsvSource({
    "499999, 30000",
    "500000, 0",
    "500001, 0"
})
void calculatesFeeAtAndAroundThreshold(long subtotal, long expectedFee) {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertEquals(expectedFee, calculator.calculate(subtotal));
}
```

During the Red phase, you may add just one core case first. After that behavior is implemented and the test is green, add subsequent boundary values to expand rule coverage.

## 7. Confirm Exception Tests Fail Properly

For behaviors requiring input rejection, Red may mean that the expected exception has not yet been thrown. For example, reservation quantity must be greater than 0:

```java
@Test
void rejectsZeroReservationQuantity() {
    InventoryService service = new InventoryService(new InMemoryInventory());

    assertThrows(
        IllegalArgumentException.class,
        () -> service.reserve("SKU-01", 0)
    );
}
```

If the current method accepts quantity 0 or does not throw an exception, JUnit reports that no exception was thrown. This is a meaningful Red if the contract truly specifies that quantity 0 must be rejected and test setup succeeded.

Ensure the lambda inside `assertThrows` contains only the action under test. If data creation, service invocation, and other assertions are placed inside the same lambda, an exception raised early during setup could make the test pass for the wrong reason. Example:

```java
// Separate setup from the action expected to throw an error.
InMemoryInventory inventory = new InMemoryInventory();
InventoryService service = new InventoryService(inventory);

assertThrows(
    IllegalArgumentException.class,
    () -> service.reserve("SKU-01", 0)
);
```

JUnit's `assertThrows` accepts exceptions that are subclasses of the expected type. If the contract requires an exact exception class, consider `assertThrowsExactly` in JUnit versions that support it. Choose the verification strictness matching the API's promise, avoiding coupling to concrete exception subtypes when callers only need to know the error category.

## 8. Verify JUnit Discovered and Executed the Test

A build command can succeed even if the new test never ran. Common causes are placing the test class in the wrong source set, missing the `@Test` annotation, a class name not matching discovery conventions, or a mismatched filter in the run command.

With Gradle, you can run a single test class:

```bash
./gradlew test --tests "com.example.ShippingFeeCalculatorTest"
```

Or filter by test name:

```bash
./gradlew test --tests "com.example.ShippingFeeCalculatorTest.waivesShippingAtFreeShippingThreshold"
```

On Windows, use `gradlew.bat` when running from Command Prompt or PowerShell. If the project uses Maven, the corresponding command is typically:

```bash
mvn -Dtest=ShippingFeeCalculatorTest#waivesShippingAtFreeShippingThreshold test
```

After running, check the report for the test name and the number of executed tests. If the report shows `0 tests`, that is not Red. Fix test discovery and re-run. When adding a new test, run it individually to read errors quickly; then run related test groups to confirm existing behavior remains stable.

## 9. Handling a New Test That Passes Immediately

If a newly written test passes before any change to production code, do not try to tamper with the test to manufacture a fake failure. Several possibilities need investigation:

1. **Behavior is already supported:** existing code may already meet the requirement. Review history or the implementation before deciding whether any change is needed.
2. **Input does not trigger the branch:** test data may not represent the scenario intended to be tested.
3. **Assertions are not strict enough:** the test may only verify non-null values or overly broad conditions.
4. **Test does not call the code under test:** fakes, mocks, or fixtures may return the expected value directly.
5. **Test did not execute as intended:** the run command or filter may be executing a different test class.
6. **Requirement was misunderstood:** the current output may match the actual rule, while the test expected the wrong thing.

Check each possibility against data, run reports, and original requirements. If the behavior already exists, a green test still has value as regression documentation; do not introduce product changes solely to complete a Red cycle.

## 10. Keep Baseline Tests Stable

A new test may fail on the right assertion while other tests also turn red due to incomplete changes or shared state. Before drawing conclusions, know the baseline status of the relevant test group.

Ways to keep Red evidence reliable:

- Use separate data for each test and re-initialize fakes or fixtures on every run.
- Do not depend on test execution order or leftover data from previous tests.
- Pin time using `Clock.fixed(...)` when rules involve dates or times.
- Simulate network, database, and external service responses using test doubles in unit tests.
- Do not use `Thread.sleep` to wait for arbitrary durations; use synchronization mechanisms or controllable clocks.
- Keep assertions focused on public outcomes and avoid checking implementation details outside the contract.

If an existing test was already failing on the current branch, record that status so it is not misattributed to the new test. If the new test breaks an existing behavior, check whether requirements conflict or the change is intentional before proceeding.

## 11. Common Mistakes in the Red Step

- **Accepting any error as Red:** compilation, discovery, or environment errors do not prove missing behavior.
- **Writing tests that are too large:** multiple conditions failing together make it hard to pinpoint the specific behavioral gap.
- **Using non-boundary data:** the test may never enter the branch the requirement intends to protect.
- **Missing assertions:** the test passes even though the feature does nothing right.
- **Overly broad assertions:** the test accepts wrong results and thus fails to catch defects.
- **Mocking the expected result itself:** the test only verifies that a mock returns configured data, without testing the real component.
- **Ignoring test reports:** a succeeding build command does not guarantee the new test ran.
- **Editing production code before confirming Red:** loses the opportunity to prove the test can detect missing behavior.
- **Intentionally failing a test with unrelated conditions:** produces a red signal with no value in protecting requirements.

## 12. Red Confirmation Checklist

Before moving to the Green step, check:

- [ ] The test describes a specific, defined behavior or rule.
- [ ] Prepared data triggers the exact condition to be tested.
- [ ] The test calls the public API and has assertions expressing the expected result.
- [ ] The test compiles, is discovered by JUnit, and executes.
- [ ] The test fails at the expected assertion or behavioral expectation.
- [ ] The error message reveals the gap between the actual result and the expected result.
- [ ] No setup, environment, or dependency errors occur before the behavior under test.
- [ ] Related baseline tests have a known status.
- [ ] The expected result is grounded in confirmed requirements or business decisions.

When these conditions are met, Red has fulfilled its purpose: proving the test can detect missing behavior. From here, write the smallest amount of code to meet the expectation, re-run the test until green, and only then improve the structure. This feedback loop gives the team greater confidence in the test suite and makes code changes safer with each TDD step.
