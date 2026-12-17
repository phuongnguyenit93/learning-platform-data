# Writing All Tests or All Implementation Upfront Before Returning to the Cycle

Test-Driven Development (TDD) relies on a short feedback loop: write a test for a required behavior, observe the test fail, implement just enough to make the test pass, and then improve the structure. A common mistake is keeping the "test-first" label while writing an entire large test suite upfront before starting implementation. The opposite mistake is writing almost the entire feature first and only coming back to create tests afterward. Both approaches delay the critical feedback that TDD needs.

Clarifying requirements and sketching examples before programming are still necessary. What should be avoided is turning preparation into a batch of writing all tests or all production code detached from actual execution feedback. In TDD, develop in small behavioral slices, keeping each step explainable and running tests frequently.

## 1. TDD Needs Continuous Feedback

The Red–Green–Refactor cycle has three linked steps:

1. **Red:** Write a test expressing a specific behavior that is not yet satisfied. Run it and confirm it fails for the expected reason.
2. **Green:** Write the smallest amount of production code to satisfy that behavior. Re-run the test and confirm it passes.
3. **Refactor:** Improve naming, structure, and design while tests continue to protect behavior.

Then pick the next example and repeat. Feedback appearing at each step helps the developer know whether the current requirements, understanding, API, and solution are suitable.

TDD does not require writing only one test method or one assertion per cycle. A single behavior may need multiple related assertions, or a group of parameterized tests. What is essential is that the scope of change is small enough for the Red/Green result to be meaningful and for the cause of a failure to be pinpointed.

## 2. First Mistake: Writing All Tests Before Implementation

In the "big-bang test-first" approach, the team reads the requirements, writes dozens or hundreds of tests for the entire feature, and only then starts writing production code. All tests are initially red together, and the developer has to implement a large block before any part turns green.

This approach often stems from a desire to finish the specification upfront, or from an interpretation that test-first means every test must be completed before the first line of production code. However, TDD is not a standalone test-writing phase followed by a standalone code-writing phase.

### Why Does This Approach Cause Difficulties?

- **Loss of per-behavior feedback:** Many red tests at once do not indicate which exact problem a small change just made actually solved.
- **Accumulation of unverified assumptions:** The team may write tests based on an understanding of the API, data, or rules that does not fit the real structure.
- **Difficulty choosing implementation order:** A large pile of red tests forces the developer to guess where to start and which dependencies must be handled first.
- **Prematurely locked-in design:** Tests may assume a specific API or class structure before concrete examples demonstrate that such structure makes sense.
- **Increased cost of rework:** When a misunderstood requirement is discovered, many already-written tests may have to be updated together.
- **Red loses meaning:** A test may be red because a class does not exist yet, the test fixture is incomplete, or multiple behaviors are unimplemented; it becomes hard to distinguish expected failures from setup errors.

Writing acceptance criteria, business examples, or high-level scenario lists upfront is still useful. Those artifacts help define scope and edge cases. However, turn each example into an executable test right before implementing the corresponding behavior, rather than writing all tests and leaving them red for a long time.

## 3. Second Mistake: Writing All Implementation First and Adding Tests Afterward

In the "big-bang test-last" approach, the developer implements the entire feature based on documentation or guesswork, and only afterward writes tests to check the existing code. This is a conventional development approach that can still produce some useful tests, but it is not TDD.

### Why Does This Approach Degrade Feedback Quality?

- **Tests tend to confirm how the code currently works:** The author is already familiar with the implementation and tends to write expected values based on actual outputs rather than independent requirements.
- **Design flaws are discovered late:** Awkward APIs, hard-to-replace dependencies, or mixed responsibilities may have already spread across many classes.
- **Hard to isolate root causes:** When a test fails, many changes have been made since the last check.
- **Edge cases are easily missed:** Implementation is typically built around the happy path first; tests written afterward may only cover examples the developer happened to think of.
- **Refactoring becomes risky:** Without reliable tests in place, extracting classes or changing structure can inadvertently alter behavior.

Test-last does not automatically mean poor tests. A team can still write characterization tests for legacy systems, regression tests, or integration tests after implementation. The difference is that those tests do not guide the initial development steps. If the goal is to practice TDD, tests need to be introduced before each new behavior, using test run results to decide the next implementation step.

## 4. Comparing Deviations from the Cycle

| Approach | What Happens | Common Consequences | How to Adjust |
|---|---|---|---|
| Writing all tests upfront | A large batch of red tests before any implementation | Accumulated assumptions, hard to isolate causes, slow feedback | Pick one small behavior, write a test, run it, implement, and continue. |
| Writing all code upfront | Feature is implemented before tests guide it | Tests mirror implementation; bugs and poor design are caught late | Write a test for the next behavior before editing production code. |
| Writing tests and code together without running | Unknown whether tests actually fail/pass for the expected reason | Broken tests, undiscovered tests, or compile errors may go unnoticed | Run tests at each Red and Green milestone. |
| Writing one huge test for many rules | A single run checks multiple behaviors at once | Failure messages are hard to localize; implementation must handle many things | Split by meaningful behaviors and small dependencies. |

## 5. Example: Developing a Discount Policy Cycle by Cycle

Suppose the confirmed requirements are:

- Orders from 1,000,000 VND receive a 10% discount on the entire total.
- Orders below the threshold receive no discount.
- Negative totals are invalid.
- The example uses the smallest integer currency unit and values divisible by 10 so rounding handling is unnecessary.

We do not need to write all tests for every case before implementing. Let us start with the single most important example.

### Cycle 1 — Red: One Eligible Example

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    @Test
    void appliesTenPercentAtTheMinimumThreshold() {
        DiscountPolicy policy = new DiscountPolicy();

        assertEquals(100_000L, policy.discountFor(1_000_000L));
    }
}
```

The expected `100_000` is calculated from the confirmed requirement, not taken from program output. Run the test before implementing and confirm it fails because the discount behavior is not yet met. If the test fails to compile because the class or method does not exist yet, that is the initial setup step; create the minimal structure so the test can run and fail at the assertion.

For example, a temporary skeleton returning 0 can be created so the test compiles and fails at `assertEquals`:

```java
public final class DiscountPolicy {
    public long discountFor(long orderTotal) {
        return 0L;
    }
}
```

### Cycle 1 — Green: Just-Enough Implementation

```java
public final class DiscountPolicy {
    public long discountFor(long orderTotal) {
        return orderTotal / 10;
    }
}
```

Re-run the test. It passes for the threshold example. This implementation does not yet handle below-threshold or negative inputs, but there is no need to add untested assumptions in the first cycle. The goal of Green is to satisfy the current example with the simplest possible solution.

### Cycle 1 — Refactor: Improve Only When There Is a Reason

At this point, a constant can be named if it makes the rule clearer. There is no need to add an interface, factory, or generic configuration when there is only one rule and no real need yet.

### Cycle 2 — Add a Below-Threshold Example

```java
@Test
void givesNoDiscountBelowTheThreshold() {
    DiscountPolicy policy = new DiscountPolicy();

    assertEquals(0L, policy.discountFor(999_999L));
}
```

Run the new test. It fails because the current implementation always takes 10% of the total. This is a meaningful Red: the new test exposes the missing behavior, while the previous test continues to protect the at-threshold case.

### Cycle 2 — Green: Minimal Code Edit

```java
public final class DiscountPolicy {
    private static final long MINIMUM_ORDER_TOTAL = 1_000_000L;

    public long discountFor(long orderTotal) {
        if (orderTotal < MINIMUM_ORDER_TOTAL) {
            return 0L;
        }
        return orderTotal / 10;
    }
}
```

Run both tests. Both must pass. If the old test turns red, the new change broke previous behavior and must be investigated before continuing.

### Cycle 3 — Add an Invalid Input Case

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeOrderTotal() {
    DiscountPolicy policy = new DiscountPolicy();

    assertThrows(
        IllegalArgumentException.class,
        () -> policy.discountFor(-1L)
    );
}
```

The new test is red because the current code returns `0` for negative numbers instead of throwing `IllegalArgumentException`. Minimal implementation to pass:

```java
public final class DiscountPolicy {
    private static final long MINIMUM_ORDER_TOTAL = 1_000_000L;

    public long discountFor(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }
        if (orderTotal < MINIMUM_ORDER_TOTAL) {
            return 0L;
        }
        return orderTotal / 10;
    }
}
```

Run all relevant tests. Each cycle added one behavior and immediately checked the impact of the change. The team can continue with exact boundary values, just above the threshold, overflow cases, or rounding rules if they are part of the requirements.

## 6. Why Shouldn't You Implement Too Much Before Running Tests?

Even when there is already a red test, practitioners new to TDD sometimes keep writing an entire class or multiple classes before running tests again. This loses the benefit of a small Green step.

For example, after writing the discount test, the developer simultaneously adds customer configuration, database, cache, REST controller, and a coupon system before running the test. If the test fails, many changes could be causing the error. If the test passes, it is hard to tell which parts were actually necessary.

Keeping changes small helps you:

- Know exactly which test just turned green.
- Catch compile or API errors early.
- Avoid adding abstractions not yet supported by examples.
- Reduce the amount of code to inspect when a test fails.
- Keep refactoring steps within a controllable scope.

This does not mean production code must always be a single line. A complex behavior may require multiple classes or a relatively substantial change. However, the process should be divided into meaningful testable milestones and tests run after each milestone, rather than bundling everything into one long stretch.

## 7. Preparing Requirements Upfront Is Not Writing All Tests Upfront

TDD does not forbid analysis or planning. Before starting, the team can:

- Read acceptance criteria and clarify domain terminology.
- List success, failure, and boundary-value examples.
- Identify non-functional constraints and integration risks.
- Sketch a test list at the level of names or scenarios.
- Pick the first valuable slice with few dependencies.

These activities provide direction. When implementation starts, turn one scenario into an executable test, run it, and then develop that behavior. The test list can evolve as new examples clarify requirements or uncover incorrect assumptions.

A useful practice is keeping unimplemented examples as a small backlog. After each Green/Refactor cycle, select the next example by value and risk. There is no need to turn the entire backlog into red tests at the same time.

## 8. When Is Writing Multiple Tests in One Pass Reasonable?

Not every multi-case test group violates TDD. There are legitimate situations for writing a group of tests at once:

- A parameterized data table describing multiple values of an already well-understood rule.
- A contract test suite that needs to run against multiple implementations of the same interface.
- Characterization tests recording multiple inputs/outputs of legacy code before refactoring.
- A regression test suite for confirmed bugs.
- Integration or acceptance tests covering an agreed set of criteria.

What matters is not leaving all new tests red together for a long time while production code is implemented blindly. If there are many equivalent examples, `@ParameterizedTest` can be used, but run them and develop in small behavioral groups. If a new test fails, identify the cause before expanding further.

## 9. What to Do If You Accidentally Wrote All Tests Upfront?

If you already have a large suite of tests that are all red, there is no need to delete them. Bring the work back to a small feedback rhythm:

1. Run the entire test suite and classify errors: compilation, fixture, configuration, assertion, or environment.
2. Pick one test representing a foundational behavior that can be implemented independently.
3. Make that test runnable and confirm Red happens for the right reason.
4. Implement the smallest part to make the test pass.
5. Re-run the passing test and related foundational tests.
6. Pick the next test that can be satisfied without implementing a huge block.
7. If a test assumes an unreasonable API, revisit the requirements and design; only change expected values when there is a business basis.

You can temporarily group or track tests whose turn has not come in a work list, but do not use `@Disabled` en masse to create the illusion of a green suite. Visibility of unfinished work must be preserved.

## 10. What to Do When All Code Was Written First?

If a feature has already been implemented without tests, create a path to bring it into a testable state:

1. Identify public behaviors and confirmed requirements.
2. Write characterization tests for existing critical flows.
3. Run tests to record a baseline and check the environment.
4. Isolate hidden dependencies such as database, clock, random, files, and external services via appropriate seams.
5. Extract pure logic and business rules into independently testable components.
6. Add tests for new behaviors before making subsequent changes.
7. Refactor step by step and re-run regression tests.

Do not write tests by copying actual results without cross-checking requirements. If current behavior is found to be wrong, clearly separate baseline-recording tests from tests representing bugs to be fixed.

## 11. Organizing the Scope of Each Test Cycle

A good TDD cycle can be described as a small vertical slice: from an input to a meaningful outcome. Avoid splitting work horizontally by writing all models, then all repositories, then all services, and finally writing tests at the end. Instead, pick a behavior observable across the necessary components.

Example with a member registration feature:

| Cycle | Behavior | Expected Test |
|---|---|---|
| 1 | Register a valid email | New member is created with `ACTIVE` status. |
| 2 | Duplicate email | Returns a business error and does not create a second record. |
| 3 | Empty email | Rejects the input before persisting. |
| 4 | Persistence failure | Error is propagated or mapped according to the contract. |
| 5 | Send post-registration notification | Sends the right message according to the confirmed policy. |

Each cycle may require a change in the domain, application, or adapter layer. It is not necessary to complete the entire architecture before the first test runs. Keep boundaries clear enough so the first behavior can be checked, then let the design evolve alongside examples.

## 12. Distinguishing TDD from Other Testing Activities

TDD is a development approach in which tests guide each incremental change. It can work alongside other activities, but does not replace them:

| Activity | Goal | Relationship to TDD |
|---|---|---|
| Acceptance criteria | Align on behavior and acceptance conditions | Provides the source for selecting test-first examples. |
| Test planning | Plan scope, risks, and test levels | Can be done upfront; does not require writing all tests before production code. |
| Characterization testing | Record current system behavior | Useful when bringing legacy code into a refactorable state. |
| Regression testing | Prevent old bugs from reappearing | Tests are retained after each change and run regularly. |
| Integration testing | Verify components/infrastructure cooperate | Complements unit-level TDD, especially at external boundaries. |
| Exploratory testing | Discover undocumented behaviors and risks | Can uncover new examples to add to the automated test suite. |

A team can plan testing at the system level before coding while still using TDD to develop each small rule and component.

## 13. Signs That the Team Has Drifted Out of the TDD Rhythm

- Many new tests have been written but never run.
- A large pile of red tests persists across multiple edits.
- Production code is written for a long period before the first test exists.
- Tests are added after implementation and expected values are adjusted to match actual outputs without checking requirements.
- A single commit contains too many new behaviors, making it impossible to tell which test drove which change.
- Developers cannot explain whether a test is red due to missing behavior or fixture/configuration issues.
- Refactoring is performed when regression tests have not been run or are not yet trustworthy.

These signs are not a reason to mechanically enforce a line-count or minute limit. Use them to review the length of your feedback loop and break work down when needed.

## 14. Checklist for Keeping Cycles Small

- [ ] Requirements and expected result for the current example are clear.
- [ ] Only one behavior or one equivalence group is selected for the current cycle.
- [ ] The test has run and failed for the exact unmet behavior.
- [ ] No compilation, fixture, or environment error is mistaken for Red.
- [ ] Production code is only added to the extent needed to turn the current example green.
- [ ] Previous tests still run and pass after the change.
- [ ] Refactoring preserves already-confirmed behavior.
- [ ] The next test is chosen based on examples, risk, and business value.
- [ ] If multiple tests were written upfront, they are still implemented and verified in small groups.
- [ ] If converting legacy code, characterization tests and regression tests protect behavior before refactoring.

## 15. Hands-On Exercise

A shipping fee calculation feature has the requirements:

- Orders from 500,000 VND receive free shipping.
- Orders below the threshold incur a 30,000 VND fee.
- Negative order totals are invalid.

Carry out two rounds:

1. **Try the big-bang test-first approach:** List all the tests you think are needed, write them as one batch, and observe the difficulties when they are all red together. You do not need to keep this approach in production.
2. **Return to TDD:** Pick one test at the threshold, run Red, implement Green, Refactor; then add the below-threshold test and negative-input test step by step.
3. Record each time a test turns from red to green and which production code change caused it.
4. Try implementing the entire logic first and writing tests afterward; compare determining expected values and spotting edge cases with behavior-by-behavior test-first.
5. Write a paragraph explaining why a test list can be prepared upfront, yet executable tests should not all be left red while implementing the entire block.

The result should demonstrate the difference between preparing test scope and using tests to guide each incremental change.

## Conclusion

Writing all tests upfront before implementing delays feedback and accumulates unverified assumptions. Writing all code upfront before testing causes tests to follow the implementation and catch bugs late. TDD keeps both activities tightly coupled through small behavioral slices: Red to confirm what is missing, Green to satisfy the example, and Refactor to improve structure. Scenario lists and acceptance criteria can be drafted from the start, but execute them incrementally with feedback at each step. This helps the team better understand what they are building, isolate faults quickly, and keep changes safe as the system grows.
