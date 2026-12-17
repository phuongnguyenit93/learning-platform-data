# How a Test Case Catches Faulty Changes

A code change can break behavior that was previously working, even if the program still compiles and runs normally. For example, changing a condition from `>=` to `>` can cause an order right at the free-shipping threshold to be charged a fee. Without a test covering that threshold, the defect can slip past code review and surface only when users hit it.

A test case catches faulty changes by describing an observable behavior, preparing deterministic inputs, executing the software, and comparing the actual result against the expected result. When a change causes the result to diverge from the commitment, the assertion fails and the test suite points to where to investigate.

In Test-Driven Development (TDD), tests are written beforehand to describe desired behavior. The Red–Green–Refactor cycle makes tests part of a continuous feedback loop: the test fails before a matching implementation exists, minimal code makes the test pass, and refactoring proceeds while preserving verified behaviors.

## 1. How Does a Test Case Catch Defects?

A test case typically has four parts:

1. **Conditions and input data:** initial state or parameters prepared.
2. **Action:** the function call, API operation, or user action performed.
3. **Expected result:** the behavior specified by requirements or business rules.
4. **Assertion:** comparing the actual result against expectations and failing the test when they differ.

A test can be structured using **Arrange–Act–Assert**:

~~~text
Arrange: prepare initial data and state
   |
   v
Act: perform the action under test
   |
   v
Assert: compare the result with expected behavior
~~~

For example, a shipping policy states:

- Orders with a subtotal under 500,000 VND pay a shipping fee of 30,000 VND.
- Orders with a subtotal of 500,000 VND or more receive free shipping.
- Negative subtotals are invalid input.

For this requirement, tests need to verify both sides of the threshold and the threshold point itself. Testing only a 100,000 VND order might miss a bug in the free-shipping condition.

| Input | Expected result | Reason to test |
|---:|---:|---|
| 0 | 30,000 VND | Minimum valid value |
| 499,999 | 30,000 VND | Just below the threshold |
| 500,000 | 0 VND | Right at the threshold |
| 500,001 | 0 VND | Just above the threshold |
| -1 | Invalid input error | Outside the valid input domain |

Values right next to boundaries catch conditional bugs far more effectively than values deep inside an interval.

## 2. Writing Behavior-Describing Tests with JUnit 5

Suppose we need to implement `ShippingFeePolicy`. Start with a test describing the business rule, without needing to know yet how production code will be structured.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @ParameterizedTest
    @CsvSource({
        "0, 30000",
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void grantsFreeShippingAtAndAboveThreshold(
        long subtotal,
        long expectedFee
    ) {
        long actualFee = policy.feeFor(subtotal);

        assertEquals(expectedFee, actualFee);
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.feeFor(-1)
        );
    }
}
~~~

`@ParameterizedTest` runs the same behavior with multiple datasets. `@CsvSource` makes the relationship between inputs and expected outcomes clear. That way, the test covers cases below, at, and above the threshold without duplicating nearly identical methods.

`assertEquals(expected, actual)` compares the expected value with the actual value. `assertThrows` verifies that invalid input produces the contracted exception type. If the method throws no exception or throws a different exception type, the test fails.

On the first run, if `ShippingFeePolicy` has not been created yet, the test will not compile. That is the initial signal in TDD: behavior has been specified, while the implementation does not yet satisfy it. Next, create the minimal code:

~~~java
public final class ShippingFeePolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    public long feeFor(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }

        return subtotal >= FREE_SHIPPING_THRESHOLD
            ? 0L
            : STANDARD_FEE;
    }
}
~~~

Running the tests with this implementation satisfies all cases. This is the **Green** state. The tests now capture the behavior subsequent changes must preserve.

## 3. Observing a Test Catch a Faulty Change

Suppose a developer wants to adjust the free-shipping condition. While editing, they accidentally change:

~~~java
return subtotal >= FREE_SHIPPING_THRESHOLD
    ? 0L
    : STANDARD_FEE;
~~~

into:

~~~java
return subtotal > FREE_SHIPPING_THRESHOLD
    ? 0L
    : STANDARD_FEE;
~~~

The two expressions differ by a single character, yet the business meaning has changed. An order with a subtotal of exactly 500,000 VND no longer gets free shipping. When rerunning `ShippingFeePolicyTest`, the test for input `500000` receives a fee of 30,000 VND while expecting 0.

**Test fails at the boundary case**

~~~text
Input:    subtotal = 500000
Expected: 0
Actual:   30000

AssertionFailedError:
expected: <0>
 but was: <30000>
~~~

The assertion turned a business discrepancy into concrete feedback. The developer sees which input failed, what result was expected, and what actual result occurred. After restoring `>=`, rerunning the test turns green.

The detection process can be summarized as:

~~~text
Working version of code
        |
        v
Run test suite: PASS
        |
        v
Change comparison operator
        |
        v
Rerun test: FAIL
        |
        v
Read assertion and pinpoint discrepancy
        |
        v
Fix condition, rerun: PASS
~~~

This is how a regression test guards existing behavior against a new change. The test does not need to know who edited the code or which line changed; it only observes that the behavioral contract remains intact.

## 4. A Test Only Catches Changes It Actually Verifies

A passing test does not prove the entire program is bug-free. It only shows that the conditions and behaviors checked in that run matched expectations. If the dataset omits `500000`, the test can stay green even when the free-shipping condition is broken.

Compare these two test suites:

| Test suite | Test data | Catches `>=` changed to `>`? |
|---|---|---|
| A | 100,000 and 600,000 | No; both results remain correct |
| B | 499,999, 500,000, and 500,001 | Yes; the 500,000 case fails |

This shows tests must be designed around rules and boundaries, not just a couple of convenient examples. Before concluding a test protects behavior, ask yourself: **If the condition or outcome were altered in a common faulty way, which assertion would fail?**

### Line Coverage Does Not Equal Defect Detection

Code coverage reports which lines or branches executed during a test run. However, a line can execute without any assertion checking its result. For example, a test calls `feeFor(500000)` but only verifies the method throws no exception; it never checks that the fee equals 0. The conditional line runs, coverage increases, yet the business bug slips right through.

Therefore, distinguish:

- **Coverage:** which parts of the code did the test pass through?
- **Assertion:** which outcomes or effects did the test verify?
- **Fault detection capability:** when behavior is broken, does the test fail at the right time?

Coverage is useful for finding untested code, but it does not replace designing accurate expectations and strong assertions.

### Mutation Testing: Testing Whether Tests Catch Simulated Faults

Mutation testing evaluates test quality by introducing small, deliberate changes into code, called mutations. For instance, a tool may replace `>=` with `>`, swap `0` for another value, or invert a condition. Then it reruns the tests:

- If tests fail by catching the mutation, that mutation is considered **killed**.
- If tests still pass, the mutation **survived**; the tests may lack test data, lack assertions, or the mutation may not alter observable behavior.

In the Java ecosystem, PIT is a popular mutation testing tool. You do not need to run mutation testing on every small change; it is particularly helpful when evaluating test sensitivity for critical logic or when coverage is high yet bugs keep escaping.

Mutation testing also has limits. Some mutations cannot be observed externally or do not alter valid behavior. When a mutation survives, examine why before mechanically adding assertions.

## 5. Regression Tests Must Be Stable and Independent

A test gives trustworthy feedback only when its results are repeatable. If the same code and data yield green sometimes and red other times, the team struggles to tell whether a recent change actually introduced a bug.

Common causes of unstable tests:

- Shared data mutated by other tests.
- Dependence on execution order or leftover state from a previous run.
- Uncontrolled calls to networks, external services, or the real clock.
- Fixed `sleep` delays waiting for asynchronous operations.
- Generating random numbers or IDs without recording seeds and input data.
- Mocking too many internal details, causing tests to break when code structure is refactored.

To keep tests stable:

1. Create isolated data for each test or purposeful group of tests.
2. Initialize and clean up state explicitly; do not depend on execution order.
3. For time, network, or external systems, use an injectable clock, fakes, stubs, or controlled test environments.
4. For async processing, wait for a completion condition with a timeout rather than sleeping for a fixed duration.
5. Assert outcomes meaningful to users or the component's contract, avoiding excessive assertions about internal structure.

Test doubles can help control dependencies: stubs provide predefined responses, fakes provide simple working implementations, and mocks allow verifying specific interactions. Only verify calls when the call itself is part of the behavior under protection, such as ensuring no charge request is sent for an invalid order.

## 6. Reading Failure Output to Find the True Cause

When a test fails, do not rush to change assertions to match the current result. First, determine what changed and what expectation serves as the baseline.

| Symptom | Interpretation | Investigation direction |
|---|---|---|
| Test does not compile | Missing class, signature mismatch, import, or dependency | Read compiler errors and inspect API changes |
| Assertion fails | Actual value differs from expected | Verify requirement, inputs, processing branches, and recent changes |
| Unexpected exception | Code entered an error branch or a dependency failed | Read stack trace, state, and test data |
| Test fails randomly | Possible race condition, shared data, or environment dependence | Rerun under control, check order, clock, and shared state |
| Existing test fails after requirement change | Test may be guarding behavior intentionally changed | Confirm the new requirement, then update test and code together under review |

Not every red test means new code is buggy. The test environment might not be ready, fixtures might be wrong, or requirements might have changed. Even so, never delete tests or relax assertions just to turn a pipeline green. Locate the source of the discrepancy before deciding to fix code, test data, or expectations.

A good assertion message shortens investigation time. You can add a message explaining the case being tested:

~~~java
assertEquals(
    expectedFee,
    actualFee,
    "Orders from 500000 VND must receive free shipping"
);
~~~

Test names should also describe the condition and outcome, such as `grantsFreeShippingAtAndAboveThreshold`. When a class holds many tests, clear names identify the affected behavior without reading the entire implementation.

## 7. Connecting Tests to the Red–Green–Refactor Cycle

TDD helps development teams create tests right when needed and use them as guardrails while evolving code.

### Red — describe behavior and observe failure

Write a test for a specific requirement before writing the implementation. Pick representative data and boundary data. Run the test to confirm the behavior is not yet supported or that the new test catches the issue. A red test must have an understandable cause, such as a missing class, wrong result, or missing behavior.

### Green — write minimal code and confirm success

Write the simplest implementation that satisfies the test. Rerun the new test, then rerun related tests to ensure changes did not break existing behavior. Avoid adding unrequested logic if it increases complexity without tests guarding it.

### Refactor — improve design and keep tests green

Once behavior is verified, improve naming, structure, or responsibility boundaries. Rerun tests after each meaningful refactoring step. If a test fails, check whether behavior accidentally changed or whether the test depended on implementation details.

After finishing a change, run tests in expanding scopes:

1. Newly written or edited tests for rapid feedback.
2. Tests within the same component and tests related to changed dependencies.
3. Integration or contract test suites related to affected boundaries.
4. Broader suites in the CI pipeline, including critical end-to-end flows per project policy.

If a bug is discovered in production, reproduce the behavior with a repeatable test. Whenever possible, write the failing regression test reproducing the bug before fixing it. Afterward, keep that test in the suite so similar changes cannot silently reintroduce the bug.

## 8. Example of a Change Protected by Tests

Suppose the team needs to raise the free-shipping threshold from 500,000 to 600,000 VND. This is an intentional requirement change, so old tests need to be updated alongside new tests.

Before the change:

~~~java
private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
~~~

After the change:

~~~java
private static final long FREE_SHIPPING_THRESHOLD = 600_000L;
~~~

Tests need to verify the new cases:

| Input | Expected under new rule |
|---:|---:|
| 599,999 | 30,000 VND |
| 600,000 | 0 VND |
| 600,001 | 0 VND |

If you change the constant without updating the tests, old tests report that prior behavior no longer holds. That is helpful feedback: it prompts the developer to confirm whether the difference is an approved business change or an unintended bug.

Once the new requirement is confirmed, update expectations and test data to describe the 600,000 threshold. Then rerun all related tests. Other tests must still preserve unchanged rules, such as rejecting negative subtotals. In this way, tests both document the new behavior and protect unchanged rules outside the scope of the change.

## 9. Practice: Designing a Test That Catches Faulty Changes

When receiving a requirement, you can follow this workflow:

1. State the business rule in observable terms, avoiding implementation details.
2. Identify valid inputs, invalid inputs, and boundary points.
3. Anticipate one or two plausible faulty changes, such as flipping a comparison operator, dropping a null check, or charging a fee twice.
4. Write tests for those cases using JUnit; use parameterized tests when one rule needs multiple datasets.
5. Ensure assertions verify meaningful outcomes or effects, not merely that code ran without error.
6. Run tests to observe Red, implement minimally to reach Green, and refactor while keeping tests green.
7. Rerun related tests after changes; use mutation testing when a deeper check on fault detection is needed.
8. Keep regression tests in the repository and let CI run them on subsequent changes.

### Self-Check List

- [ ] The test expresses one clear rule or behavior.
- [ ] Data includes normal cases and key boundary points.
- [ ] Assertions compare expected results against actual results.
- [ ] The test can fail when a common faulty change is introduced.
- [ ] The test runs independently with repeatable outcomes.
- [ ] Failure messages help pinpoint the condition and discrepancy.
- [ ] Related tests are rerun after fixes or refactorings.
- [ ] Past bugs are reproduced with regression tests where appropriate.

A test case is valuable when it turns a requirement into a repeatable check and provides clear feedback against faulty changes. Combining tests designed around behavior, boundary data, and strong assertions with the Red–Green–Refactor cycle helps catch regressions early, understand change impact, and keep code safer as development continues.
