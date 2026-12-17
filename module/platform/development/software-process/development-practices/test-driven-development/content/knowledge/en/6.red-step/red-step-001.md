# Write Exactly One Test Case for Missing Behavior

In the Red step of Test-Driven Development (TDD), write a single test case that describes a specific behavior the software does not yet support, then run the test to observe it fail because that behavior has not been implemented. The failing result confirms that the test actually detects the missing work and creates a clear starting point for the Green step.

The requirement for "one test case" has practical meaning: choose one small behavior, one concrete scenario, and one observable outcome. Do not start by describing an entire large feature in a single test method. One TDD cycle should be small enough that the author understands why the test is red, knows what needs to change to turn it green, and can refactor immediately afterward.

In the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, this practice is the opening step of the Red–Green–Refactor cycle. JUnit helps express behavior as automated tests; choosing one appropriately scoped test case helps the team receive fast feedback and progress gradually from requirements to a testable design.

## Identify the Behavior Before Writing the Test

Before opening the editor, state the behavior in a short sentence. That sentence should specify the condition or input, the action performed, and the outcome observable by the caller.

For example, a discount policy has a rule: orders with an eligible subtotal of 500,000 VND or more receive a 5% discount. A concrete scenario can be chosen:

> When the eligible subtotal is 500,000 VND, the policy returns a 5% discount.

This is a test case with a clear scope:

- **Input:** `500_000L`.
- **Action:** call `rateFor` on the discount policy.
- **Expected result:** the discount percentage is `5`.

This case verifies behavior right at the threshold. It does not yet assert cases below the threshold, above the threshold, negative orders, or other discount types. Those behaviors can become subsequent TDD cycles after the current cycle is complete.

Before writing, clarify words or conditions that could have multiple interpretations. For example, "from 500,000 VND" is usually understood to include the value equal to the threshold, but if the policy has not been confirmed, ask the business owner. Do not turn an unconfirmed assumption into a test's expected result.

## Write a JUnit 5 Test

Assume the project uses JUnit Jupiter. Create a test method that expresses the exact behavior chosen:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    @Test
    void appliesFivePercentAtMinimumEligibleSubtotal() {
        DiscountPolicy policy = new DiscountPolicy();

        assertEquals(5, policy.rateFor(500_000L));
    }
}
```

The name `appliesFivePercentAtMinimumEligibleSubtotal` describes the behavior to verify. The method creates the object, invokes the public action, and compares the actual result with the expected result. This is the Arrange–Act–Assert structure:

1. **Arrange:** prepare the required objects and data.
2. **Act:** invoke the action under test.
3. **Assert:** verify the observed result.

For a simple example, the three parts may take only a few lines. There is no need to create extra helper classes, mocks, or complex data if the behavior under test does not need them.

The test should use the public interface that callers will use. If the test has to access private fields, call private methods, or know the internal structure of the class to verify behavior, review the API. A test in the Red step should help clarify how the component is used while leaving room for the design to improve later.

## Prepare Minimal Code So the Test Can Run

If `DiscountPolicy` or the `rateFor` method does not yet exist, the project may not compile. Create a minimal stub so the test can compile and run:

```java
public final class DiscountPolicy {
    public int rateFor(long subtotal) {
        return 0;
    }
}
```

The temporary implementation returns `0`, so the test will receive `0` instead of `5`. The purpose of this stub is only to provide the signature needed for the test to execute and point out the missing behavior. Do not write the full algorithm before running the first test.

If the method already exists, there is no need to recreate the class. Write the test for the new or missing behavior using the existing API. If the current API cannot express the behavior cleanly, the test itself can help the team realize the interface needs redesigning.

## Run the Test and Confirm the Red State

Run the specific test method or class you just created in your IDE or with the project's build tool. With Gradle, the common task is `./gradlew test`; with Maven, it is `mvn test`. Depending on the project configuration, you can filter by class or method name for faster feedback.

A meaningful Red state must satisfy these conditions:

- JUnit discovered and executed the right test method.
- The test failed at the assertion because the actual result did not yet meet the expected behavior.
- The error message shows an understandable discrepancy, such as expecting `5` but receiving `0`.
- No configuration errors, unexpected compilation errors, or environment errors distorted the result.

In the example above, the expected result is `5`, while the stub method returns `0`. The test is red because the policy does not yet apply the discount at the threshold. This is the feedback needed to move to Green.

Not every failure signal is a useful Red state:

| Symptom | Meaning | How to handle |
|---|---|---|
| No tests found | JUnit has not discovered the method | Check annotations, source set, and run configuration |
| Fails to compile due to missing API | Minimal signature needed to run the test does not exist yet | Create a small stub for the class or method to be called |
| Missing JUnit library | Test environment is not configured | Check dependencies and JUnit Platform configuration |
| Connection or external dependency error | Test is affected by the environment | Isolate dependencies or set up an appropriate test double |
| Assertion fails on the exact value | Behavior under test is missing or incorrect | Record the Red state and implement just enough in the Green step |

If the test fails due to a configuration or environment error, fix that root cause first. A test that never ran cannot prove that behavior is missing.

## Why Start with Exactly One Case?

A focused test case makes feedback easy to read and reduces the number of assumptions in each development cycle.

**Know exactly what is missing.** When testing only one scenario, the failure pinpoints the behavior that needs to be added. If a single test method checks multiple rules at once, one defect can cause multiple assertions to fail and make the root cause hard to determine.

**Keep the Green step small.** One behavior usually requires only a limited code change to pass the test. As a result, developers are less tempted to build unrequested capabilities ahead of time.

**Discover the API step by step.** The first test shows how the component is used. Only when subsequent examples arrive does the team see whether to extend the API or change the design.

**Create an understandable history of progress.** Each cycle can answer a specific question: how the system handles this threshold, how it rejects negative data, or how it reacts when a dependency fails.

**Reduce diagnostic effort.** If a small test turns from green to red after a change, the scope to investigate is usually narrower.

"One case" does not mean only one assertion may be used in every situation. A test may need multiple assertions to prove the same behavior, but if the assertions check independent rules, they should be split into separate cases. The criterion is one clear behavioral goal, not a rigid assertion count.

## From the First Test Case to the Next TDD Cycle

Once the first test is red for the right reason, the next step is to write the least amount of code to turn it green. For the discount policy, you can implement:

```java
public final class DiscountPolicy {
    public int rateFor(long subtotal) {
        return subtotal >= 500_000L ? 5 : 0;
    }
}
```

Re-run the same test. If the result is `5`, the test turns green. At that point, you can refactor if the structure needs improvement, then re-run to confirm behavior has not changed.

After completing this cycle, pick the next behavior from the requirements or test list. For example, "orders under 500,000 VND receive no discount" is a new case with its own input and expected result. Write and run it in a new Red–Green–Refactor cycle. Do not bundle multiple scenarios into the first test up front just to reduce the number of runs.

The development sequence can be visualized as follows:

```mermaid
flowchart TD
    A[Select a missing behavior] --> B[Write one test case]
    B --> C[Run the test]
    C --> D{Fails specifically for missing behavior?}
    D -- No --> E[Fix configuration or test]
    E --> C
    D -- Yes --> F[Write minimal code]
    F --> G[Re-run: Green]
    G --> H[Refactor when needed]
    H --> I[Select next behavior]
```

The diagram shows one small cycle. After refactoring, the existing test suite continues to protect the confirmed behaviors in subsequent cycles.

## How to Write Clear Test Names and Structure

A test name should state the condition and outcome rather than describing implementation details. For example:

| Unclear name | Better behavior-expressing name |
|---|---|
| `testRate` | `appliesFivePercentAtMinimumEligibleSubtotal` |
| `test1` | `rejectsNegativeSubtotal` |
| `checkDiscountMethod` | `returnsZeroBelowMinimumThreshold` |

Some practical guidelines:

- Use names that express the behavior, the key condition, and the expected outcome.
- Each test should be independent, prepare its own data, and not rely on execution order.
- Use concrete values so readers understand why the scenario matters.
- Avoid checking internal details that are not part of the component's contract.
- Do not add mocks or test doubles if the behavior can be verified directly and reliably.
- Keep data setup small; extract complex setup logic to a helper only when there is a clear reason.

## Common Mistakes in the Red Step

- **Writing multiple behaviors in one test:** the failure result does not point to a specific target. Pick one scenario and one rule.
- **Choosing too broad a behavior:** the test requires the entire checkout, persistence, and notification flow right in the first cycle. Find a small behavior that can be verified independently.
- **Guessing business outcomes:** assertions are based on unconfirmed assumptions. Clarify the rule before writing the test.
- **Writing implementation code before the test:** the loop no longer starts from missing behavior and the team loses the chance to use the test to shape the API.
- **Accepting compilation or configuration errors as Red:** the test has not actually run, so it has not confirmed the missing behavior.
- **Using generic names:** a name like `testDiscount` does not indicate which scenario is being verified. Use behavior-based names.
- **Depending on internal details:** tests break easily during refactoring even when behavior has not changed. Test through the public API.
- **Adding unnecessary data:** unrelated variables and fixtures make the test hard to read. Prepare only what the scenario needs.

## Checklist Before Moving to Green

Before starting implementation, confirm:

- [ ] A behavior that is not yet supported or not yet verified has been selected.
- [ ] The behavior has clear conditions, inputs, and expected results.
- [ ] The expected result has been confirmed against the business requirements.
- [ ] The test is written through an interface that callers can invoke.
- [ ] JUnit discovers and executes the test method properly.
- [ ] The test fails on an assertion reflecting the missing behavior.
- [ ] No configuration or environment errors caused the failure.
- [ ] The test scope is small enough to know what needs to be implemented next.

## Conclusion

The Red step starts with a single test case describing one missing behavior, with concrete inputs and expected results. When the test is run and fails specifically for the missing behavior, the team has evidence to move on to writing minimal code in the Green step. Keeping each cycle focused on a single goal speeds up feedback, clarifies the API, and reduces diagnostic effort. After the test passes and is refactored, the team moves on to the next behavior, building a reliable test suite step by step alongside the software.
