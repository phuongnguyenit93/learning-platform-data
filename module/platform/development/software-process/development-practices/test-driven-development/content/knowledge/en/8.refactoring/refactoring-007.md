# Keeping the Test Suite Runnable After Every Change Step

In Test-Driven Development (TDD), refactoring is the step of improving code structure while preserving externally observable behavior. The automated test suite provides the signal confirming this. Therefore, throughout the refactoring process, the team must keep relevant tests runnable and passing after every small change.

If many changes are made at once before running tests, when an error occurs it is hard to tell which change caused the regression. If tests are run after each narrow-scoped step, the cause is usually easy to isolate and fix immediately while the context is still fresh. This is how TDD's fast feedback is brought into maintenance and design improvement work.

## 1. Why Keep Tests Green After Every Step?

A program may produce correct results for tested cases while still containing hard-to-understand structure, duplication, or unnecessary dependencies. Refactoring improves those issues without intentionally changing the program's output.

For example, a method calculating an order total might multiply unit price by quantity directly inside a loop. When this calculation is repeated in multiple places, it can be extracted into a separate method whose name expresses business meaning. The calculated result must still stay the same.

Keeping the test suite passing after every step helps:

- **Detect regressions early:** a change that breaks behavior is caught right after it is made.
- **Isolate root causes:** if tests were green right before a change and red immediately after, the scope to investigate is smaller.
- **Establish a baseline for the next change:** only proceed with refactoring once the current state has been verified.
- **Protect agreed behavior:** tests describing the contract help anyone editing code understand what must be preserved.
- **Reduce risk when improving design:** the team can make many small changes instead of one large, hard-to-control edit.

In Red–Green–Refactor, the Green state is evidence that behaviors covered by the current test suite still meet expectations. Refactoring must never be used as an excuse to weaken assertions or change expected results to fit new output.

## 2. Distinguishing Refactoring from Behavior Changes

Before editing code, determine whether the planned change is actually refactoring.

| Change Type | Purpose | Expectation for Behavioral Tests |
|---|---|---|
| Refactor | Improve internal structure | Observable outputs and contract remain unchanged |
| Functional change | Add or alter product behavior | May require new tests or updating expected values per agreed requirements |
| Bug fix | Change incorrect behavior to correct behavior | Reproduction test typically fails before the fix and passes after the fix |
| Test change | Improve how behavior is described or checked | Must verify the new test still checks the same contract, unless requirements changed |

Some common refactoring operations:

- Renaming variables, methods, or classes to reflect responsibilities accurately.
- Extracting a method or class when a block of code has distinct meaning.
- Consolidating duplicated code blocks.
- Moving a method to a more appropriate class.
- Simplifying conditionals and control flow.
- Reducing dependencies between components.
- Changing internal data structures while preserving public results.

A useful litmus test is to ask: given the same inputs and initial state, can callers observe a different result than before? If yes, the change may have affected behavior or the contract. Clarify the goal before continuing.

Not every rename is harmless. Renaming a public method or changing its signature can affect external callers. If it is a published API, the change may be a contract change rather than solely internal refactoring.

## 3. Starting from a Reliable Test Suite

Do not refactor on top of a red test suite or one where completeness is unclear. Before starting, verify:

1. The project compiles successfully.
2. Relevant tests run and are in a passing state.
3. The test runner discovers the right classes and methods to execute.
4. No important tests are unintentionally skipped.
5. Tests contain assertions checking meaningful outcomes or state.
6. External dependencies are controlled well enough for stable, repeatable results.

If a test is already failing beforehand, determine whether it is a known bug, an environment issue, or a functional bug. Do not begin refactoring before understanding the baseline state because it will be hard to tell whether a new failure is linked to the edit just made.

For legacy code without sufficient tests, add characterization tests for existing behavior before performing large refactorings. These tests record the actual results the system must continue to preserve. If current behavior violates requirements, identify the right behavior and write a reproduction test before fixing it.

## 4. Step-by-Step Refactoring Workflow

A safe workflow can be followed like this:

1. **Choose one small structural goal.** For example: extract the line-item calculation into a separate method.
2. **Run baseline tests.** Confirm relevant tests pass before making changes.
3. **Perform exactly one transformation.** Keep the scope small and add no new functionality.
4. **Run the nearest tests.** Run the related test class for fast feedback.
5. **Run a broader test suite.** If the change affects multiple components, run integration tests or the full appropriate suite.
6. **Review the diff.** Check whether the change matches the goal and accidentally altered conditions, values, or contracts.
7. **Continue only when green.** If tests turn red, stop the refactoring chain and investigate the latest change.

The verification flow can be pictured as follows:

~~~mermaid
flowchart TD
    A["Baseline tests are green"] --> B["Choose one small structural change"]
    B --> C["Execute refactoring"]
    C --> D["Run related tests"]
    D --> E{"Tests pass?"}
    E -- "Yes" --> F["Run broader suite when appropriate"]
    F --> G{"Suite passes?"}
    G -- "Yes" --> H["Review diff and continue to next step"]
    H --> B
    E -- "No" --> I["Stop and find root cause"]
    G -- "No" --> I
    I --> J["Fix or revert the change just made"]
    J --> D
~~~

For a small, isolated change, targeted tests may suffice for fast confirmation. However, before concluding a refactoring pass, rerun broader tests to detect impacts on related components.

## 5. Java Example: Extracting Line-Item Calculation

Suppose a system has a class calculating the order total. Each order line has a unit price and quantity. Initial code:

~~~java
package com.example;

import java.util.List;

public final class OrderTotalCalculator {

    public long calculate(List<OrderLine> lines) {
        long total = 0;

        for (OrderLine line : lines) {
            total += line.unitPrice() * line.quantity();
        }

        return total;
    }
}
~~~

Order line object:

~~~java
package com.example;

public record OrderLine(long unitPrice, int quantity) {
}
~~~

JUnit tests verifying the contract:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderTotalCalculatorTest {

    private final OrderTotalCalculator calculator =
        new OrderTotalCalculator();

    @Test
    void returnsZeroForEmptyOrder() {
        assertEquals(0, calculator.calculate(List.of()));
    }

    @Test
    void calculatesTotalForOneLine() {
        List<OrderLine> lines = List.of(
            new OrderLine(20_000, 3)
        );

        assertEquals(60_000, calculator.calculate(lines));
    }

    @Test
    void sumsSeveralOrderLines() {
        List<OrderLine> lines = List.of(
            new OrderLine(20_000, 3),
            new OrderLine(15_000, 2)
        );

        assertEquals(90_000, calculator.calculate(lines));
    }
}
~~~

The tests check three cases: empty order, single line, and multiple lines. Before refactoring, run them and confirm all pass.

### First Refactoring Step: Clearly Naming the Calculation

The unit-price-times-quantity calculation can be extracted into its own method:

~~~java
package com.example;

import java.util.List;

public final class OrderTotalCalculator {

    public long calculate(List<OrderLine> lines) {
        long total = 0;

        for (OrderLine line : lines) {
            total += lineTotal(line);
        }

        return total;
    }

    private long lineTotal(OrderLine line) {
        return line.unitPrice() * line.quantity();
    }
}
~~~

The `lineTotal` method names a small rule and makes the loop easier to read. It remains private because currently only the total calculator needs it. Tests do not need to change because the public interface and results stay unchanged.

After this step, rerun OrderTotalCalculatorTest. If a test fails, check the moved calculation, data types, and return value. Do not move on to another refactoring step before understanding the failure.

### Second Refactoring Step: Clarifying the Loop's Responsibility

If the variable name `total` does not clearly convey its meaning, it can be renamed to `orderTotal`:

~~~java
public long calculate(List<OrderLine> lines) {
    long orderTotal = 0;

    for (OrderLine line : lines) {
        orderTotal += lineTotal(line);
    }

    return orderTotal;
}
~~~

This is a local rename. Rerun tests to confirm there are no typos or wrong references. Even though the change is small, running tests after every step preserves a consistent feedback rhythm.

### Outcomes to Preserve

The initial tests remain unchanged:

- Empty order returns 0.
- One line with unit price 20,000 and quantity 3 returns 60,000.
- Two lines with subtotals 60,000 and 30,000 return 90,000.

There is no need to write a separate test calling the private `lineTotal` method. Tests should verify OrderTotalCalculator's public contract. If tests only check private methods, the suite becomes coupled to the internal structure that refactoring aims to improve.

## 6. Which Tests to Run After Each Step?

Not every change requires running the entire test suite after every keystroke. Choose scope based on the change's impact, while always keeping a path from fast feedback to broad confirmation.

| Test Type | When to Run | Goal |
|---|---|---|
| Targeted unit test | After a small change in one class or rule | Fast feedback on direct behavior |
| Related unit tests | After changing a method used by multiple classes | Detect regressions in callers |
| Integration test | After changing repository boundaries, transactions, or adapters | Verify collaborating components |
| Contract/API test | When changing adapters or inter-service communication | Verify the contract between both sides |
| Full test suite | Before finishing a refactoring pass or integrating changes | Check regressions across a broad scope |
| CI pipeline | Before merging or releasing per team workflow | Verify results in a standardized environment |

Targeted tests shorten the feedback loop, yet they do not replace integration tests when changes affect data, transactions, or system communication. Know the limits of each test layer.

## 7. Keeping Tests Stable When Code Has Dependencies

A test suite is only useful for refactoring if it can run repeatedly with consistent results. Dependencies such as databases, system clocks, networks, queues, and third-party services can cause tests to fail for reasons unrelated to structural changes.

Issues can be reduced by:

- Using a fake repository in unit tests to control data.
- Using stubs to return deterministic responses from external services.
- Using mocks to verify important interactions belonging to the contract.
- Injecting `Clock` or a time source to control timestamps in tests.
- Creating isolated data per test and cleaning up state after execution.
- Avoiding dependence on execution order between tests.
- Using real integration environments only in tests meant to verify that integration.

Do not mock every object. Mocking internal classes and verifying private method call order can make tests brittle when changing structure. Use test doubles at dependency boundaries and verify results callers actually need.

For flaky tests, first locate causes such as race conditions, shared data, overly short timeouts, or ordering dependencies. Rerunning tests multiple times can help spot flakiness, not fix it. Do not ignore failing tests just to keep the pipeline green.

## 8. When Tests Turn Red After a Refactoring Step

If tests were green right before a change and red right after, stop making further changes. Diagnose in order:

1. Identify which test failed and which assertion no longer holds.
2. Read the diff of the change just made.
3. Check whether inputs, outputs, boundary conditions, or state changed unexpectedly.
4. If the bug came from refactoring, fix that small change or revert just the step taken.
5. Rerun targeted tests.
6. Once targeted tests pass, run related tests and continue.

Distinguish behavioral failures from environment failures. For example, failing to download a dependency or a test runner failing to start is a build/environment error; an assertion receiving the wrong value is a behavioral regression signal. Both must be resolved before proceeding.

Do not edit expected values just to make tests green again. Expected values should change only when requirements or contracts are intentionally altered and agreed upon. During pure refactoring, if an expected value changes, examine whether behavior was accidentally modified.

## 9. When the Test Suite Itself Needs Refactoring

Sometimes the test suite also has duplicated code, unclear names, or overly long setup blocks. You can refactor tests for readability, while protecting the meaning of assertions.

For example, if multiple tests construct the same calculator, you can use a shared field or helper to reduce duplication. However, helpers must not obscure input data and expected outcomes. Readers need to see which case each test verifies.

When editing tests:

- Change one test structure at a time.
- Keep data and expected results unchanged if the goal is test refactoring.
- Rerun tests after extracting a helper or changing setup.
- Confirm tests are still discovered and executed.
- Check that assertions are not removed, weakened, or turned into superficial checks.
- Avoid merging multiple tests with different goals into one large test solely to cut line count.

Mutation testing or temporarily changing an expected value to an incorrect one can be used to confirm an assertion can still detect discrepancies. After confirming, restore the test code to the right expected value.

## 10. When Refactoring Affects the Database or API

Some structural changes can impact boundaries that unit tests do not fully see.

For example, moving data persistence logic from one class to another repository can affect:

- Transaction boundaries.
- Read and write ordering.
- Atomicity of multiple operations.
- Foreign key constraints or indexes.
- Retry handling and connection failures.

In this case, unit tests remain useful for protecting business rules, yet integration tests are needed to verify real database or adapter behavior.

If table schemas or API contracts change, evaluate compatibility with existing data and clients. This may no longer be pure refactoring if callers observe changes. Separate behavioral changes or migrations into dedicated work with clear tests and a compatibility plan.

## 11. Common Mistakes

**Making many changes before running tests.** When the suite turns red, it is hard to tell which step caused the failure. Split refactoring into small transformations and verify after each step.

**Running only one test and concluding the whole system is safe.** Targeted tests only verify the scope they cover. Changes affecting multiple classes need related tests or integration tests.

**Editing expected values to hide bugs.** During refactoring, behavior must be preserved. If expected values change while requirements have not, investigate regressions.

**Testing implementation details.** Tests coupled to private method names, internal call order, or field layout obstruct refactoring. Test results and public contracts instead.

**Ignoring flaky tests.** An unstable test undermines trust in the green signal. Find and fix the root cause instead of rerunning until it passes.

**Refactoring while baseline tests are red.** Without a reliable starting point, identifying new failures is hard. Understand and address the baseline state first.

**Treating green tests as absolute proof of zero bugs.** Tests only verify behaviors that have been described and executed. Still evaluate coverage gaps, risks, and testing at appropriate layers.

## 12. Checklist for Keeping Tests Green After Every Refactoring Step

Before refactoring:

- [ ] Structural goal is clearly described.
- [ ] Related tests are running and passing.
- [ ] Tests are fully discovered, with none unintentionally skipped.
- [ ] Critical behaviors have strong enough assertions.
- [ ] Out-of-scope dependencies are controlled.

After each change:

- [ ] Only one small transformation was made.
- [ ] Nearest tests were run and results confirmed.
- [ ] If tests turned red, stopped and investigated the change just made.
- [ ] Expected values were not edited to mask regressions.
- [ ] Reviewed the diff to catch unintended behavior changes.

Before finishing:

- [ ] Ran related unit tests and integration tests.
- [ ] Ran the full suite appropriate for the project.
- [ ] Confirmed no tests were unexpectedly skipped.
- [ ] Reviewed code changes and test changes.
- [ ] Confirmed the public contract remains intact.

Keeping tests green after every refactoring step turns structural change into a sequence of small, verifiable decisions. Start from a reliable test suite, change one thing at a time, get immediate feedback, and continue only while behavior stays protected. As a result, code becomes clearer and simpler over many cycles while the team keeps regression risk under control.
