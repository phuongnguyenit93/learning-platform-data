# Assessing the Need to Refactor When Tests Are Green

In Test-Driven Development (TDD), after the new test and related tests pass, the team can move to the Refactor step. This is the time to assess whether the current code structure makes understanding, testing, or changing the code difficult. If so, improve the structure in small steps and rerun tests to verify that behavior remains unchanged.

A green test suite is an important condition for safe refactoring, but it does not automatically mean every piece of code needs to be modified. Refactoring is valuable when a structural change solves a concrete problem: reducing duplicated logic, clarifying business rules, reducing dependencies, narrowing responsibilities, or making the next change less costly. If the code is already easy to understand, stable, and not getting in the way of work, you can stop after the Green step.

## Learning Objectives

After this lesson, you can:

- Explain the role of Refactor in the Red–Green–Refactor cycle.
- Distinguish refactoring from behavior changes, bug fixes, and system rewrites.
- Recognize signs that code structure is increasing the cost of change.
- Evaluate benefits, scope, and risks before deciding to refactor.
- Check the protection level of the test suite and add characterization tests when needed.
- Perform a small structural change, re-verify behavior, and know when to stop.

## 1. What Is Refactoring and Why Assess First?

**Refactoring** is changing the internal organization of code without altering the software's observable behavior. For example, you can rename a method for clarity, extract a calculation into a separate function, consolidate duplicated logic, or move a responsibility to a more appropriate class. Consumers of the component still receive the same results for the same inputs and conditions.

In TDD, Refactor is the third step:

1. **Red:** write a test for a new behavior and confirm it fails because the behavior is not yet satisfied.
2. **Green:** implement the minimum needed to make the new test pass while keeping previous tests passing.
3. **Refactor:** improve the structure when there is a reason, and rerun tests to confirm behavior has not changed.

Not every TDD cycle requires a structural change. Sometimes the newly written code is already clear enough, free of duplication, and located in the right place of responsibility. In that case, not refactoring is also a sound decision. The goal is to keep the design understandable and easy to change, not to always produce a diff in the third step.

### Distinguishing Types of Changes

| Type of Work | Goal | Example | How to Verify |
|---|---|---|---|
| Refactor | Preserve behavior, improve structure | Extract a shared tax calculation into a clearly named method | Behavioral tests before and after produce the same results |
| Behavior change | Make the software do something new or different | Change free shipping threshold from 500,000 to 600,000 VND | Add or update tests according to the new requirement |
| Bug fix | Restore correct behavior that is being violated | Fix operator `>` to `>=` per policy | Reproduction test is red before and green after the fix |
| Rewrite | Replace a large part or all of an implementation | Rebuild the pricing service using a different architecture | Characterization tests and equivalence verification over a broad scope |

A change may include both refactoring and behavior changes, but they should be separated into distinct steps or changes whenever possible. If you both alter structure and change business rules in one large diff, when tests fail it becomes hard to pinpoint the cause.

## 2. What Evidence Does a Green Test Suite Give Us?

When the relevant test suite is green, we have evidence that the current code satisfies the behaviors checked by those tests in the environment where they ran. This serves as a safety net to detect regressions while changing structure.

However, green tests do not prove all behavior is correct. A test suite might miss edge cases, fail to check an error branch, or only assert internal details. Before refactoring, check whether the tests sufficiently protect the code you plan to change.

Ask yourself:

- Which public behaviors of the component will be affected by the structural change?
- Do the tests check return values, state, and important side effects?
- Are boundary values, invalid data, and conditional branches covered?
- Are there external dependencies or time-dependent behaviors that need to be controlled?
- Do the tests depend on method names, helper call order, or private fields?

If evidence is lacking, add **characterization tests** or behavioral tests before changing structure. A characterization test records how the current software behaves at an observable boundary, which is especially useful for legacy code with incomplete documentation. If the current behavior appears wrong, verify the requirement before recording it as an expectation; tests should not turn a known bug into a new contract.

### Example of Insufficient Protection

Suppose a test only verifies the total of an ordinary order. The code is about to be split into multiple methods and have its tax calculation changed. Before refactoring, consider adding examples for:

- An order with a total of 0.
- An order right at the threshold for tax or discount.
- A customer belonging to a discounted tier.
- Invalid input data.
- Rounding results according to currency rules.

Add only cases that belong to the contract or carry real risk. Once these characterization tests are green, they help reveal whether a structural change accidentally altered the output.

## 3. Signs That Refactoring Should Be Considered

A single sign does not mandate refactoring. Look at whether it causes recurring difficulty, bugs, or real cost of change.

| Sign in Code | Potential Problem | Refactoring Direction to Consider |
|---|---|---|
| Identical logic appears in multiple places | Updating a rule requires finding and editing multiple copies | Extract Method, Pull Up Method, or extract into a shared component |
| Method is too long, doing multiple tasks | Hard to grasp the flow and hard to test individual rules | Extract Method, Decompose Conditional |
| Complex nested conditionals | Hard to see branches and edge cases | Guard Clause, Decompose Conditional, replace condition with a named method |
| A class has too many responsibilities | Small changes can affect multiple features | Extract Class, split responsibilities by domain |
| One change requires editing many unrelated classes | Spreading dependencies, hard to locate rule ownership | Move Method, clarify boundaries, or refine the domain model |
| Variable or method names do not express meaning | Readers must trace multiple lines to understand | Rename Variable, Rename Method, Introduce Explaining Variable |
| Tests are hard to set up due to hidden dependencies | Logic is hard to isolate and feedback is slow | Introduce Parameter, Inject Dependency, separate pure logic from I/O |
| Unused branches or code remain | Increases noise and misleads about supported behavior | Remove Dead Code after confirming there are no callers |

### Code Smells Are Not Automatic Conclusions

Signs such as long methods, many parameters, or high line counts are merely prompts to inspect. A long method that expresses a clear sequential business process can be easier to understand than many fragmented tiny methods. A large class can be reasonable if it represents a domain concept with cohesive responsibilities.

Evaluate by impact: do readers struggle to understand rules, do changes frequently introduce bugs, does a requirement force edits in many places, or are tests hard to write or run? If there is no concrete problem, do not refactor merely to make the code fit a template.

## 4. Evaluating Benefits and Costs

Before starting, state clearly the problem you want to solve and the expected benefit. A good decision considers both long-term value and immediate cost and risk.

### Evaluation Questions

**Current cost of change:**

- Is this rule modified frequently?
- Does each edit require updating multiple locations?
- Do new developers spend a lot of time understanding the code?
- Do regressions frequently appear in this area?

**Expected benefits:**

- Will new names or structure make the rule easier to understand?
- Is duplicated logic removed without introducing unnecessary dependencies?
- Can the next change be made in a clearer single location?
- Can tests run faster or isolate dependencies better?

**Costs and risks:**

- Does the change touch many classes, APIs, or stored data?
- Does the test suite sufficiently protect the affected boundaries?
- Is data migration, configuration change, or multi-team coordination required?
- Is the testing and review effort proportional to the benefit?

### Simple Decision Matrix

| Expected Benefit | Risk and Scope | Appropriate Decision |
|---|---|---|
| High | Low, localized | Proceed in small steps |
| High | High, wide impact | Add characterization tests, narrow the scope, and plan clearly |
| Low | Low | Can leave as-is and note if needed |
| Low | High | Usually defer; justification is not strong enough yet |

For example, extracting a duplicated calculation within the same class usually has small scope and is easy to verify. Changing the entire architecture to fix one unclear variable name may create more risk than benefit. Choose a refactoring scale proportional to the problem.

## 5. Example: Identifying and Removing Duplicated Logic

Suppose a system calculates order totals for member customers and guest customers. Both calculate tax at the same rate and both must reject negative subtotals. Members receive an additional discount.

### Before Refactoring

```java
import java.math.BigDecimal;

public class OrderTotalCalculator {
    public BigDecimal totalForMember(BigDecimal subtotal) {
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        BigDecimal tax = subtotal.multiply(new BigDecimal("0.08"));
        BigDecimal discount = subtotal.multiply(new BigDecimal("0.05"));
        return subtotal.add(tax).subtract(discount);
    }

    public BigDecimal totalForGuest(BigDecimal subtotal) {
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        BigDecimal tax = subtotal.multiply(new BigDecimal("0.08"));
        return subtotal.add(tax);
    }
}
```

Both methods duplicate input validation and tax calculation. If the tax rate changes, the team must find and update multiple places. This is a sign that refactoring may help because the same rule is represented repeatedly.

### Tests Protecting Current Behavior

Before changing structure, tests are needed to confirm results for both customer types and negative inputs:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderTotalCalculatorTest {
    private final OrderTotalCalculator calculator = new OrderTotalCalculator();

    @Test
    void calculatesMemberTotalWithTaxAndDiscount() {
        BigDecimal total = calculator.totalForMember(new BigDecimal("10000"));

        assertEquals(0, total.compareTo(new BigDecimal("10300")));
    }

    @Test
    void calculatesGuestTotalWithTax() {
        BigDecimal total = calculator.totalForGuest(new BigDecimal("10000"));

        assertEquals(0, total.compareTo(new BigDecimal("10800")));
    }

    @Test
    void rejectsNegativeSubtotalForMember() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.totalForMember(new BigDecimal("-1")));
    }

    @Test
    void rejectsNegativeSubtotalForGuest() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.totalForGuest(new BigDecimal("-1")));
    }
}
```

The tests compare numeric values using `compareTo` to avoid depending on `BigDecimal` scale. Run them against the initial version to confirm the test suite reflects current behavior. If results differ from requirements, resolve that discrepancy before using the tests as a safety net for refactoring.

### After Refactoring

We can move the shared input validation and tax calculation into separate methods:

```java
import java.math.BigDecimal;

public class OrderTotalCalculator {
    private static final BigDecimal TAX_RATE = new BigDecimal("0.08");
    private static final BigDecimal MEMBER_DISCOUNT_RATE = new BigDecimal("0.05");

    public BigDecimal totalForMember(BigDecimal subtotal) {
        validateSubtotal(subtotal);

        BigDecimal tax = calculateTax(subtotal);
        BigDecimal discount = subtotal.multiply(MEMBER_DISCOUNT_RATE);
        return subtotal.add(tax).subtract(discount);
    }

    public BigDecimal totalForGuest(BigDecimal subtotal) {
        validateSubtotal(subtotal);

        return subtotal.add(calculateTax(subtotal));
    }

    private static void validateSubtotal(BigDecimal subtotal) {
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }
    }

    private static BigDecimal calculateTax(BigDecimal subtotal) {
        return subtotal.multiply(TAX_RATE);
    }
}
```

The existing tests continue to run without changing expectations. Observable behavior remains: members receive tax and discount, guests receive tax, and both reject negative subtotals. The new structure clearly names the tax rate, discount rate, and shared calculation. When tax policy changes, the team has one place expressing the tax calculation rule.

This example does not handle currency rounding because the illustrative contract does not specify a rounding rule. If a real product has scale or rounding rules, add characterization tests for those rules before changing the calculation.

## 6. Commonly Used Refactorings

| Refactoring | When Helpful | Primary Impact |
|---|---|---|
| Rename Method / Variable | Current name hides meaning | Clarifies intent, minimal structural impact |
| Extract Method | A block of code has a distinct purpose or describable name | Separates part of the processing into a named method |
| Inline Method | An intermediate method adds no meaning | Removes unnecessary indirection |
| Extract Class | A class holds multiple independent groups of responsibilities | Separates data and behavior by responsibility |
| Move Method | A method uses another class's data more than its own class's | Places behavior closer to the appropriate data and responsibility |
| Replace Conditional with Polymorphism | Multiple branches by object type keep growing | Moves specific behavior into appropriate types |
| Introduce Parameter Object | Multiple parameters always travel together | Groups meaningful data into its own type |
| Encapsulate Collection | Callers can arbitrarily mutate an internal collection | Controls how data is accessed and updated |
| Remove Dead Code | Code has no remaining usage paths and has been verified unused | Reduces distracting noise |

You do not need to memorize technique names to decide to refactor. Start from the problem and choose the smallest transformation that can solve it. Each step should produce a result that is easy to review and verifiable by tests.

## 7. Process for Safe Assessment and Execution of Refactoring

### Step 1: Confirm the Green State

Run relevant tests and note the command, scope, and results. If tests are red due to an unresolved bug, determine the cause first. Do not use an unclear test state as the starting point for structural changes.

### Step 2: Point Out the Concrete Problem

Describe what is causing difficulty: a rule is duplicated in three places, a method mixes validation with I/O, a name does not reflect business concepts, or one change routinely forces edits across multiple classes. Avoid vague goals like "make code cleaner" without pointing out the problem.

### Step 3: Assess Test Protection

Identify observable behaviors that could be affected. If tests are missing, add necessary characterization tests or boundary tests and run them on the current code. Use tests to record results before changing anything.

### Step 4: Choose One Small Transformation

Pick a change with narrow scope, such as renaming, extracting a method, or moving one responsibility. Avoid combining multiple unrelated goals in the same step.

### Step 5: Rerun Tests Immediately After the Change

Run tests closest to the edited area first, then run all related tests. If a test fails, stop further transformations and find the cause while the diff is still small.

### Step 6: Review the New Structure

Ask whether the original problem has decreased. If the new method only shifts complexity elsewhere, or adds a class without clarifying responsibilities, reconsider the change. There is no need to keep refactoring merely because you started.

### Step 7: Stop When the Benefit Is Achieved

Finish when the code is easier to understand or change per the stated goal, related tests remain green, and there is no obvious small beneficial step left in the current scope. Note other issues as separate items if they do not need immediate resolution.

## 8. Investigating When Tests Fail During Refactoring

In principle, refactoring preserves behavior. If a test fails after a transformation, treat it as a signal to investigate:

1. Identify which test failed and where the actual result differs from expected.
2. Check whether the change just made accidentally altered a condition, order, or data.
3. Check whether the test depended on an implementation detail that changed.
4. Verify whether the test still reflects the observable contract.
5. Fix the code to restore behavior, or update the test only when the contract has been confirmed to have changed.

For example, if renaming a method or extracting a function breaks a test because the test calls a private method directly, that test may be coupled to implementation details. Revisit the test boundary. Conversely, if the actual total changes from 10,300 to 10,800, discount logic may have been lost; behavior must be restored.

Do not change an expected value to make a test green without verifying requirements. Doing so can turn a regression into an accepted result.

## 9. When Not to Refactor Yet

There are situations where refactoring should be deferred or narrowed:

- **Tests are not reliable enough yet:** add characterization tests first or choose a smaller change.
- **Current behavior is not understood yet:** consult domain owners, read contracts, and observe the system before changing it.
- **Code is stable and rarely changes:** expected benefit may be lower than the cost of creating a diff and reviewing it.
- **Change is too broad for the problem:** split into small steps or plan it separately.
- **Behavior changes are happening concurrently:** separate refactoring so causes can be isolated when tests fail.
- **No concrete benefit:** note the code smell if needed and wait until an actual change makes the problem worth solving.

Deferring refactoring does not mean ignoring quality. Record existing risks or costs and revisit them when that area of code is modified more frequently or has appropriate protective tests.

## 10. Common Mistakes

- **Refactoring just because tests are green:** the green state is an opportunity to review, not a mandate to alter structure. State a concrete problem first.
- **Confusing refactoring with adding features:** adding a new business branch changes behavior. Create new tests and implement it in a separate TDD cycle.
- **Changing too many things at once:** makes finding the cause hard when tests fail. Break into small transformations.
- **Believing green tests prove the entire system is right:** tests only provide evidence for the behaviors they check. Assess relevant coverage before changing.
- **Optimizing before measuring:** can make code more complex without solving a real problem. Measure performance when performance is the reason to refactor.
- **Creating premature abstractions:** a new class or interface can make flow harder to follow if there is no need for variation yet.
- **Changing assertions to match new code:** only do this when requirements or tests have been confirmed wrong, not to hide regressions.
- **Not rerunning tests after each step:** accumulated errors make identifying which transformation caused a failure harder.
- **Not stopping at the right time:** continuing edits after the benefit is achieved increases scope and unnecessary risk.

## 11. Checklist Before Deciding to Refactor

Before starting, ask yourself:

- [ ] Related tests are green and the test command has been noted.
- [ ] I can describe the specific structural problem I want to solve.
- [ ] How does this problem increase the cost of reading, editing, testing, or extending?
- [ ] Does the affected behavior already have sufficiently reliable tests?
- [ ] If tests are missing, have I added the necessary characterization tests?
- [ ] Is the expected benefit proportional to the scope and risk of the change?
- [ ] Have I chosen a small transformation that can be reviewed and verified?
- [ ] Will tests be rerun after each change?
- [ ] Can I stop once the problem is solved without expanding scope?

When the test suite is green, use that moment to evaluate code structure based on the real cost of change. If a concrete problem is worth solving, choose the smallest useful refactoring, preserve behavior, and rerun tests after each step. If there is no clear benefit yet, end the TDD cycle in the green state and continue to the next behavior when needed. That is how Refactor supports evolutionary design while keeping TDD's safe feedback rhythm.
