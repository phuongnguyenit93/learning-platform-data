# Distinguishing Internal Structural Changes from Adding or Fixing Behavior

In Test-Driven Development (TDD), the **Refactor** step is the time to improve how code is organized after behavior is protected by tests. A refactoring changes the internal structure to make code easier to read, understand, test, and extend, while preserving externally observable behavior. Adding a feature or fixing a bug, on the other hand, changes the outcome received by users or callers. Distinguishing these three types of changes properly helps a team know when to write new tests, when to keep the existing test suite unchanged, and how to review a change safely.

For example, renaming a variable `x` to `subtotal`, extracting a fee calculation expression into a clearly named method, or moving a private method to an appropriate class can be refactoring if the result and external contract do not change. Adding a free shipping rule for orders of 500,000 VND or more is adding behavior. Fixing a condition that miscalculates the fee right at the threshold is fixing a behavioral bug. These changes may appear together in the same work request, but they need to be identified separately to control risk.

## External Behavior and Internal Structure

**External behavior** is what users, API clients, callers, or integrated systems can observe and rely on. It may include:

- Return values, state, and exceptions.
- Persisted data changes, transactions, or meaningful side effects.
- Messages, events, or requests sent to other systems.
- Access permissions, processing order, and consistency guarantees.
- API formats, schemas, protocols, or data contracts.
- Time and performance limits if they are part of a committed requirement.

**Internal structure** is how the code implements that behavior: variable names, how methods, classes, and interfaces are divided, dependency relationships, how conditionals are organized, internal algorithms, and where responsibilities are placed. Refactoring improves this structure without intentionally altering committed outcomes.

| Change Type | Goal | Signal Required in Tests |
|---|---|---|
| Refactor | Make code clearer or easier to change. | Existing behavioral tests continue to pass; expected values and contracts do not change. |
| Behavior addition | Support a new scenario or rule. | New tests describe the new behavior and initially fail as expected. |
| Bug fix | Change an incorrect outcome to the correct one per requirements. | Tests reproduce the bug before the fix; after the fix, tests pass. |
| Contract change | Adjust the API, data, protocol, or commitments to callers. | Tests and a compatibility plan exist for contract consumers. |

A structural change can accidentally alter behavior. For instance, when extracting a method, a developer might change the order of service calls, alter a boundary condition, or shift when data is written. Therefore, "I am only refactoring" is a statement of intent; tests and diff reviews are needed to verify the actual result.

## Why Distinguish Them in TDD?

The Red–Green–Refactor cycle separates three kinds of work:

1. **Red:** write a test expressing the desired behavior and confirm it fails because the behavior is missing or wrong.
2. **Green:** change just enough code to make the new test pass.
3. **Refactor:** improve the structure while keeping tests passing and preserving verified behavior.

If feature additions are mixed into the refactor step, a single change may both add a new rule and alter the structure. When tests fail, it becomes hard to tell whether the cause lies in the new behavior or in reorganizing the code. If a bug fix is labeled as refactoring, the team may skip writing a reproduction test and unintentionally alter other cases.

Separating goals makes feedback more meaningful. A new test first proves the behavior to be added or fixed. Once the test suite passes, refactor in small steps and rerun tests to verify that the new structure still preserves behavior.

## Example: Calculating an Invoice Total

Suppose an application has the following rules:

- The pre-discount subtotal is the sum of `unit price × quantity` across all line items.
- Members receive a 10% discount when the subtotal is 200,000 VND or more.
- Non-members receive no discount.

An initial implementation might put everything in one method:

```java
import java.util.List;

record LineItem(int unitPrice, int quantity) {}

final class InvoiceCalculator {
    int total(List<LineItem> items, boolean member) {
        int subtotal = 0;
        for (LineItem item : items) {
            subtotal += item.unitPrice() * item.quantity();
        }

        if (member && subtotal >= 200_000) {
            return subtotal - subtotal / 10;
        }
        return subtotal;
    }
}
```

Before refactoring, tests expressing the important behavior are needed:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class InvoiceCalculatorTest {
    private final InvoiceCalculator calculator = new InvoiceCalculator();

    @Test
    void appliesMemberDiscountAtMinimumSubtotal() {
        List<LineItem> items = List.of(new LineItem(100_000, 2));

        assertEquals(180_000, calculator.total(items, true));
    }

    @Test
    void doesNotDiscountNonMember() {
        List<LineItem> items = List.of(new LineItem(100_000, 2));

        assertEquals(200_000, calculator.total(items, false));
    }

    @Test
    void doesNotDiscountMemberBelowMinimumSubtotal() {
        List<LineItem> items = List.of(new LineItem(199_999, 1));

        assertEquals(199_999, calculator.total(items, true));
    }
}
```

Suppose all three tests pass. Now the goal is to make the method easier to read without changing the billing rules. We can extract the subtotal calculation and discount application into methods whose names express their meaning:

```java
import java.util.List;

record LineItem(int unitPrice, int quantity) {}

final class InvoiceCalculator {
    int total(List<LineItem> items, boolean member) {
        int subtotal = subtotalOf(items);
        return applyMemberDiscount(subtotal, member);
    }

    private int subtotalOf(List<LineItem> items) {
        int subtotal = 0;
        for (LineItem item : items) {
            subtotal += item.unitPrice() * item.quantity();
        }
        return subtotal;
    }

    private int applyMemberDiscount(int subtotal, boolean member) {
        if (member && subtotal >= 200_000) {
            return subtotal - subtotal / 10;
        }
        return subtotal;
    }
}
```

This is refactoring because inputs within the tested scope still produce the same results, while the internal structure is easier to read. We did not change expected values, add new discount conditions, or change the contract of `total`. Rerun the entire `InvoiceCalculatorTest` after extracting the methods. If a test fails, inspect the structural change before continuing.

### When Is Changing the Same Area of Code a Bug Fix or a Feature Addition?

Suppose a new requirement specifies that members receive a maximum discount of 30,000 VND. This is new behavior because some inputs previously produced different results. Add a test describing the discount cap and confirm Red before implementing:

```java
@Test
void capsMemberDiscountAtThirtyThousand() {
    List<LineItem> items = List.of(new LineItem(500_000, 1));

    assertEquals(470_000, calculator.total(items, true));
}
```

Then change the logic according to the new rule, for example computing `Math.min(subtotal / 10, 30_000)`. This is adding behavior. It should not be recorded as refactoring because the output for some cases has changed.

Conversely, if the original requirement already specified a 30,000 VND cap but the current code deducts 50,000 VND for a 500,000 VND order, fixing the result is a bug fix. Write a test reproducing the wrong result, confirm the test fails, and then fix the code. Only afterward refactor if the structure still needs improvement.

## Changes That Are Typically Refactoring

The following operations are usually considered refactoring when they preserve the contract and observable outcomes:

- Renaming variables, methods, or classes to express meaning more clearly.
- Extracting an expression or block of code into a method with a specific responsibility (*Extract Method*).
- Consolidating duplicated code snippets into a shared function (*Extract/Consolidate Duplicate Code*).
- Splitting a class with too many responsibilities into smaller classes.
- Moving a method or field to the class that owns the appropriate data/responsibility (*Move Method/Field*).
- Replacing magic numbers or hardcoded strings with named constants.
- Replacing nested conditional expressions with guard clauses or clearer structures.
- Encapsulating data fields and controlling internal access.
- Changing a collection implementation or algorithm when outputs and committed characteristics remain unchanged.
- Passing dependencies via constructor or interface to make them easier to control in tests, provided external behavior stays the same.

Not every rename or class split is automatically safe. For example, moving a method to another class might alter invocation timing, transactions, or access permissions if dependencies and transaction boundaries are configured differently. The impact of the specific operation must be evaluated in the actual architecture.

## Changes That Typically Alter Behavior

The following situations are usually feature additions, bug fixes, or contract changes:

- Adding a conditional branch for a new type of input.
- Changing thresholds, formulas, rounding rules, or business rules.
- Changing exception types, status codes, messages, or API formats observable by callers.
- Changing the order of sending events, writing data, or calling services when that order is meaningful.
- Changing access permissions or validation rules.
- Adding, removing, or changing side effects such as sending emails, creating invoices, or updating inventory.
- Changing how missing data, timeouts, or dependency failures are handled.
- Changing schemas, event structures, or storage formats used by other components.
- Changing performance when response time or resource usage is a required commitment.

Some changes may be considered internal in one system but a contract change in another. For example, renaming a private field usually does not affect callers; renaming a JSON field in a public API can break clients. The observability boundary must be determined according to the actual consumers of the component.

## Safe Refactoring Process in TDD

1. **Identify the behavior to preserve.** Read the requirements and related tests. Know clearly which inputs, results, exceptions, and side effects belong to the contract.
2. **Ensure a protective test suite exists.** Run relevant tests before editing. If important behavior is untested, add tests before refactoring or note the limits of the evidence.
3. **Choose one small structural change.** For example, rename one method, extract one function, or move one responsibility. Change only one main idea at a time.
4. **Refactor without changing the oracle.** Do not edit expected values to match new results. Keep the data and assertions protecting behavior unchanged.
5. **Rerun tests quickly.** If a test fails, read the expected/actual values and stack trace, then revert or fix the structural change.
6. **Review the diff.** Check whether the change accidentally altered a condition, changed side-effect order, changed an API, or added behavior.
7. **Repeat with the next step.** When the test suite passes and the diff matches the goal, continue refactoring in small parts.
8. **Run broader tests.** Before finishing, run integration or end-to-end tests related to the affected boundaries.

```mermaid
flowchart TD
    A[Behavioral tests are passing] --> B[Choose a small structural improvement]
    B --> C[Refactor the code]
    C --> D[Rerun tests]
    D --> E{Is behavior still preserved?}
    E -->|Yes| F[Review diff and continue]
    F --> B
    E -->|No| G[Investigate or revert the structural change]
    G --> C
    F --> H[Run related integration tests]
```

In some cases, tests may not yet cover all behavior. Then a green test suite is evidence only within the tested scope, not mathematical proof that every behavior is preserved. Combine reviews, specification testing, integration tests, and contract understanding to assess risk.

## Refactoring Test Code Must Also Preserve Meaning

Test code can also be refactored for readability and reduced duplication. You can extract fixtures, build builders for complex data, rename test methods, or group shared values. However, test refactoring must preserve the condition being tested and the strength of the assertions.

For example, a test repeating setup data can be clarified with a fixture helper:

```java
private List<LineItem> orderAtMinimum() {
    return List.of(new LineItem(100_000, 2));
}

@Test
void appliesMemberDiscountAtMinimumSubtotal() {
    assertEquals(180_000, calculator.total(orderAtMinimum(), true));
}
```

Extracting `orderAtMinimum()` is a test refactoring if it produces the exact same data and the assertion still checks the exact same outcome. If during this process the expected value is changed from `180_000` to `200_000`, or the discount assertion is deleted, the check itself has changed. That requires a separate business reason and should not be bundled into a test cleanup.

Avoid creating too many helpers that force readers to jump through multiple layers of abstraction just to see what the test data is. Fixtures should clarify intent, not hide important conditions. A good test clearly shows the context, action, and expected outcome.

## When Existing Tests Are Not Reliable Enough

Legacy code may lack a solid test suite. Before refactoring, create **characterization tests** (tests recording current behavior) at the boundary you need to change. These tests record actual outcomes for selected inputs to help detect unintended changes.

However, a characterization test does not itself assert that current behavior is correct according to requirements. If you discover the code is wrong, distinguish clearly between:

- Current behavior that must be preserved during refactoring.
- Current behavior that is a bug needing to be fixed per requirements.
- Unclear behavior that must be confirmed by the business owner.

If both refactoring and a bug fix are needed, split them into separate steps: first record and protect the behavior to keep; next write a new test expressing the correct result; fix the bug so the test passes; finally refactor the structure if needed. This separation makes change history and test results easier to understand.

For large changes, the *Branch by Abstraction* technique can be used: create a stable abstraction boundary, gradually migrate components to the new implementation, and keep contract tests to verify behavior. This is a step-by-step architectural migration technique; each step must preserve the committed contract.

## Which Tests Help Protect Refactoring?

No single test type suffices for every change. Choose tests based on boundaries and risk:

| Test Type | Role During Refactoring |
|---|---|
| Unit test | Protects rules and results of a component when reorganizing methods/classes. |
| Integration test | Detects changes in queries, transactions, serialization, configuration, or inter-component contracts. |
| Contract test | Verifies that an API or protocol relied upon by another component still complies with the contract. |
| Acceptance/end-to-end test | Verifies that key business flows still work from the user's perspective. |
| Characterization test | Records current behavior of legacy code when specifications or full test suites are missing. |
| Performance test/benchmark | Tracks latency and resources if performance is a requirement to preserve. |

For example, extracting a pure calculation function is usually well protected by unit tests. Moving query code to a new repository requires additional integration tests to verify SQL, mapping, and transactions. Restructuring a public API may require contract tests with clients or consumers. Choosing the right test level avoids both extremes: overly isolated unit tests that fail to test real boundaries, or running full end-to-end flows for every small edit.

## Signs a Refactoring Accidentally Changed Behavior

Inspect carefully if the diff shows any of the following signs:

- Expected values or test input data were changed without a separate reason.
- Conditions `>`, `>=`, `<`, or `<=` changed.
- The call order of methods with side effects changed.
- An exception was caught and ignored, changed in type, or turned into an empty result.
- A service call or write operation was added, removed, or moved.
- Transaction scope, locking, or concurrency handling changed.
- Field names, data types, or exchange formats changed at a public boundary.
- Tests were deleted, disabled, or had assertions weakened in the same change.
- Tests only pass when skipping a previously passing group of tests.

These signs do not automatically prove a bug, but they indicate the change may have gone beyond structural scope. Its impact must be clearly explained and tests added if behavior actually changed.

## Common Mistakes

- **Calling every change a refactor:** adding a rule or fixing a wrong result changes behavior. Label the change type accurately so it gets the appropriate tests.
- **Refactoring and adding a large feature at the same time:** when a failure occurs, it is hard to isolate the cause. Split into small steps with clear goals.
- **Editing expected values to make tests green:** expected values only change when the contract changes and is confirmed. Refactoring preserves expected values.
- **Refactoring while the test suite is red:** there is no stable baseline to know whether the structural change caused the failure or the failure already existed. Determine the cause of the red state first.
- **Believing green tests prove everything:** tests only cover the behaviors described. Review gaps and affected boundaries.
- **Looking only at code while ignoring side effects:** the order of emitting events, writing data, transactions, or API calls can be public behavior.
- **Over-splitting classes:** many small classes with unclear responsibilities can make code harder to follow. Refactoring should improve understandability and modifiability.
- **Deleting duplicate tests without checking their meaning:** two tests that look similar may protect two different conditions. Identify the behaviors before merging.
- **Failing to check integration contracts:** passing unit tests do not prove adapters, APIs, or schemas remain compatible. Run tests appropriate to the boundary.

## Checklist for Classifying a Change

Before starting, ask yourself:

- [ ] Will this change cause any valid input to produce a different result than before?
- [ ] Does it change exceptions, state, side effects, formats, or processing order observable by another party?
- [ ] If so, is this new behavior, a bug fix, or a confirmed contract change?
- [ ] If the goal is solely refactoring, are existing behavioral tests passing as a baseline?
- [ ] Can I describe the structural improvement in one sentence without mentioning a new business outcome?
- [ ] Does the diff keep expected values, data, and assertions of behavioral tests unchanged?
- [ ] Have I rerun unit tests and relevant integration tests?
- [ ] If the test suite is insufficient, have I explicitly noted the evidence limits or added characterization tests?

Distinguishing refactoring from adding or fixing behavior helps the TDD cycle keep a clear rhythm: tests define behavioral changes, minimal code makes tests pass, and refactoring improves structure under the protection of existing tests. When each change has its own purpose, teams can easily read diffs, investigate bugs, and evolve the design while preserving the commitments the software currently provides.
