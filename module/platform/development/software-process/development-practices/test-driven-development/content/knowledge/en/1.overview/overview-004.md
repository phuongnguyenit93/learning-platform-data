# Distinguishing TDD, Test-First, and Test-After

When developing software, a team can write tests before writing production code, or write code first and add tests afterward. Test-Driven Development (TDD) also starts with a test, but additionally prescribes a short, iterative rhythm: **Red – Green – Refactor**. Distinguishing these three approaches helps choose the right workflow for each change and understand why TDD uses tests to guide design rather than merely to verify already-written code.

## 1. Three Approaches

### Test-Driven Development (TDD)

TDD is a development practice in which an automated test describes a required behavior before writing the corresponding production code. The developer works in small slices:

1. **Red:** write a test for the next behavior and run it. The test must fail because the behavior has not been implemented yet or is not yet right.
2. **Green:** write the minimum amount of production code to make the test pass. The goal in this step is to satisfy the stated behavior.
3. **Refactor:** improve names, structure, or code organization while preserving behavior. Re-run tests to confirm the change did not break functionality.

Then repeat the cycle with the next small behavior. Therefore, TDD does not mean writing the entire test suite for a feature before starting to code. The core point is a short, continuous feedback loop that includes a refactoring step once the code works properly.

### Test-First

Test-first is a way of organizing work in which the developer writes tests before production code. Tests may describe the contract of a function, an API, or a business requirement. This approach helps clarify expectations before deciding how to implement them.

TDD is a specific, disciplined form of test-first: write one small test, observe it fail, make it pass with a minimal change, and refactor before moving on to the next behavior. A team can also write multiple tests upfront for an entire feature and then implement everything in one pass. That is still test-first in the broad sense, though not necessarily TDD if the team does not maintain the Red–Green–Refactor cycle.

### Test-After

With test-after, the developer writes production code first and only creates tests afterward to verify existing behavior. This approach is commonly seen when adding tests to legacy systems, checking a completed piece of code, or building a safety net before making modifications.

Test-after can still uncover bugs and prevent bugs from reappearing. However, if you merely observe how the code currently works and write tests to match it, you can easily end up verifying the assumptions or defects in the implementation itself. Therefore, behavior must be checked against requirements, business rules, or agreed-upon contracts.

## 2. Direct Comparison

| Aspect | TDD | General Test-First | Test-After |
|---|---|---|---|
| When tests are written | Before each small change in production code | Before production code; can be written incrementally or in batches | After production code already exists |
| Work rhythm | Red → Green → Refactor, repeated continuously | No fixed cycle required | Code → test → fix defects if found |
| Primary purpose | Use expected behavior to guide implementation and design | Clarify expectations before implementing | Verify, document, or protect the behavior of existing code |
| Feedback | Usually very fast because each cycle handles only one small change | Depends on how work is sliced and when tests are run | Can arrive later, after substantial code has already been written |
| Opportunity to guide design | High: tests force the author to think about usage before implementation | Present, depending on how strongly tests guide each step | Lower: initial design has already formed before tests exist |
| Common situations | Business rules, domain logic, data processing, and frequently modified code | Defining API contracts or preparing a test suite for an implementation scope | Legacy systems, characterization tests for existing behavior, checking existing code |

None of the three approaches guarantees quality merely by the order in which tests are written. Quality also depends on whether tests accurately reflect requirements, check important cases, and remain sufficiently independent from implementation details.

## 3. The Same Requirement Under Three Approaches

Suppose a store offers free shipping for orders with a total of 500,000 VND or more. The condition right at the threshold is critical: an order of 500,000 VND gets free shipping, whereas an order of 499,999 VND does not.

### With TDD: Tests Guide the Code

First, write tests describing both sides of the threshold using JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    @Test
    void qualifiesAtTheFreeShippingThreshold() {
        assertTrue(ShippingPolicy.hasFreeShipping(500_000));
    }

    @Test
    void doesNotQualifyBelowTheThreshold() {
        assertFalse(ShippingPolicy.hasFreeShipping(499_999));
    }
}
```

In the Red step, you can create a minimal implementation skeleton so the code compiles while the behavior is still incorrect:

```java
final class ShippingPolicy {
    static boolean hasFreeShipping(long orderTotal) {
        return false;
    }
}
```

Run the tests: the at-threshold case fails because the method returns `false`. This is the expected signal of the Red step; if a test fails due to JUnit configuration or environment setup errors, that is not yet proof that the business requirement has been checked.

In the Green step, make the minimal change to satisfy the condition:

```java
final class ShippingPolicy {
    static boolean hasFreeShipping(long orderTotal) {
        return orderTotal >= 500_000;
    }
}
```

Re-run all related tests. When both cases pass, you can Refactor—for example, extracting the threshold into a clearly named constant:

```java
final class ShippingPolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;

    static boolean hasFreeShipping(long orderTotal) {
        return orderTotal >= FREE_SHIPPING_THRESHOLD;
    }
}
```

Extracting a constant does not alter the business rule. Re-run the tests after refactoring to confirm behavior is preserved. The next cycle can add another behavior, such as handling a zero total or invalid input, if those cases belong to the system requirements.

### With Test-First, Not Necessarily TDD

A developer may draft a list of tests upfront for every case of the shipping policy, such as at threshold, below threshold, above threshold, and invalid data. Then they implement all the logic and only afterward run and adjust the entire group of tests.

The tests were still written before production code, so this is test-first. However, if the team does not use each individual failure to guide a small change, does not re-verify after each step, and skips the Refactor rhythm, that workflow does not fully represent TDD.

### With Test-After

A developer can write `ShippingPolicy.hasFreeShipping` first, based on requirements or an initial understanding of the rule. Afterward, they create the two JUnit tests as in the example above to verify the outcomes at 500,000 and 499,999 VND.

These two tests are still useful and can catch bugs, such as using `>` instead of `>=`. The difference is that feedback from testing arrives only after the implementation has been written. If the threshold requirement was not clarified from the start, someone writing test-after might only confirm their already-coded understanding without discovering the actual rule that should apply.

## 4. Choosing an Approach by Situation

- **Prefer TDD** when logic has clear rules, many boundary cases, or changes frequently. Small cycles help catch deviations early and encourage code with testable interfaces.
- **Use broad test-first** when a contract needs to be agreed upon before multiple people or components implement in parallel. Once agreed, still break work into small slices for early feedback.
- **Use test-after** when adding tests to legacy code, documenting behavior currently used by the system, or checking an existing implementation. Before locking down behavior, verify that it matches requirements rather than being a bug that needs fixing.
- **Combine flexibly** when appropriate. For example, write specification tests for an API before implementation, use TDD for the internal business logic, and add integration tests after connecting components.

When fixing a bug, an effective approach is creating a test that reproduces the bug before modifying the code. The initial test must fail because of the bug to be fixed; after the fix, it passes and continues preventing the bug from returning. Even if the system was originally built test-after, this bug-fixing step can still apply a test-first or TDD rhythm.

## 5. Checkpoints to Avoid Misunderstandings

1. **Tests must fail for the right reason.** In the Red step, verify that the failure reflects the missing behavior. Unexpected compilation errors, misconfigurations, or uninitialized dependencies do not prove the requirement has been tested.
2. **Each cycle should be small enough.** A test focused on one behavior helps pinpoint the cause when something fails and keeps feedback time short.
3. **Check boundaries and edge cases too.** With comparison conditions, test values just below, at, and just above the threshold when they are part of the requirement.
4. **Test observable behavior.** Prefer outcomes or contracts that callers care about; avoid relying excessively on variable names, private methods, or internal structures that might change during Refactor.
5. **Refactor while tests are green.** Make structural changes after establishing a safe behavioral checkpoint, then re-run tests to detect regressions.
6. **Manage dependencies intentionally.** When a unit of code depends on an external service, clock, or storage system, test doubles can be used to control responses and keep tests stable. Only substitute dependencies when doing so helps verify necessary behavior; do not let mocks hide integration defects.
7. **Do not equate TDD with complete testing.** TDD does not by itself prove requirements are right, does not replace integration, end-to-end, or exploratory testing, and high coverage does not mean all critical behaviors have been verified.

## 6. Self-Check Before Choosing a Workflow

Before a change, ask yourself:

- Can the expected behavior be expressed as a small, observable test?
- Are there boundary cases easy to miss, such as values equal to the threshold?
- Can the test run fast and independently from external services?
- If the code already exists, does the current behavior match requirements or is it merely historical behavior to be documented?
- After the test passes, can structure be improved without changing behavior?

If behavior can be described clearly and you want step-by-step feedback, start with TDD. If the immediate goal is agreeing on a contract, test-first is a suitable choice; if you need to protect or understand existing code, test-after can be a practical starting point. Whichever approach you choose, good tests should reflect requirements independently of the implementation and be re-run regularly.
