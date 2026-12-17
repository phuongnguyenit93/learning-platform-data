# Determining When to End a Session and What Behavior Comes Next

In Test-Driven Development (TDD), a test list helps the team turn requirements into small behaviors that can be implemented and verified one by one. Right after a test turns green, a developer must decide two things: whether the work is complete enough to stop the session, and if continuing, which behavior should be tested next. Clear decisions preserve the Red–Green–Refactor rhythm, prevent arbitrary scope creep, and leave the work in a state that is easy to resume.

A TDD session usually focuses on a meaningful slice of functionality, such as calculating a cart total or applying a promo code. A session does not necessarily end only when the entire product's test list is finished. It ends when the selected scope reaches a stable state, or when there is a clear reason to pause and accurately record what remains unfinished. The test list then shows which behaviors are already protected, which are pending, and what the next step should be.

## Learning Objectives

After this lesson, you will be able to:

- Organize a test list into small, prioritizable, and trackable behaviors.
- Distinguish finishing a Red–Green–Refactor cycle from ending a working session.
- Identify the conditions for stopping a TDD session in a stable state.
- Select the next behavior based on value, risk, dependencies, and newly learned information.
- Record state when pausing mid-way so the next session can resume safely.
- Use JUnit and the testing workflow to confirm completed work.

## 1. TDD Sessions and the Test List

A **TDD session** is a focused block of time during which the team picks one or a few related behaviors, writes tests to drive implementation, improves the design, and verifies outcomes. The session scope should be small enough to understand and control, yet meaningful enough to produce observable progress.

A **test list** is the collection of behaviors or scenarios the team wants the software to support. Each item should describe the expected outcome in business or caller language. The list can evolve as the team understands requirements better: adding new cases, splitting a large item into smaller behaviors, or removing an item that is no longer needed.

For example, a shopping cart feature might start with the following list:

| Code | Behavior to Verify | Initial Priority | Status |
|---|---|---|---|
| CART-01 | A new cart has a total of 0 | High | Pending |
| CART-02 | Adding one product makes the total equal price times quantity | High | Pending |
| CART-03 | Adding multiple products makes the total equal the sum of line items | High | Pending |
| CART-04 | A valid promo code reduces the total per the rule | High | Pending |
| CART-05 | An expired promo code is rejected | Medium | Pending |
| CART-06 | An order meeting the threshold gets free shipping | Medium | Pending |

This list gives the whole team visibility into scope and planned order. It is not an immutable plan: if while implementing CART-02 the team notices money rounding rules are undefined, they can add the relevant question or test example before continuing.

### Each Item Must Describe Behavior, Not Just Technical Names

An item like "add `calculateTotal()` method" describes implementation work. An item like "when the cart has two products, the total equals the sum of both line items" describes behavior observable by the caller. A behavior-oriented list lets the team change code structure while keeping the test goal intact.

Overly large items are also hard to steer. "Complete checkout" may involve validating the cart, applying discounts, calculating taxes, shipping, payment, and saving the order. Decompose it into separately verifiable outcomes, then determine an order based on dependencies and risks.

## 2. Distinguishing Three Stopping Points

During TDD, three milestones are commonly confused:

1. **Ending a Red–Green–Refactor cycle:** a new test ran red because the behavior did not exist yet, minimal code was written to turn it green, then the design was improved and related tests remained green.
2. **Ending a behavioral slice:** a group of tests sufficient to describe and protect a business rule is finished. For example, cart totals working with an empty cart, one line item, and multiple line items.
3. **Ending a working session:** the selected scope reaches a stable stopping point, or the session must pause due to time, dependencies, or missing information. Status and next steps are recorded for resuming.

A session can contain multiple TDD cycles. Conversely, a session can end after a single cycle if the slice is complete and nothing remains within that scope. You do not have to finish the entire backlog to end a session.

## 3. Preparing a Starting Point for a Session

Before writing the first test, define the goal and working conditions:

- **Session goal:** which behavior or slice will be completed?
- **Scope:** which items in the test list belong to this session?
- **Acceptance conditions:** what evidence shows the behavior is correct?
- **Dependencies:** are any APIs, databases, sample data, or business decisions needed?
- **How to run tests:** which JUnit or build command gives the fastest feedback?
- **Planned stopping point:** when can the slice be considered stable?

For example, the session goal could be "complete cart total calculation before applying discounts." Scope covers CART-01, CART-02, and CART-03. Promo codes and shipping fees stay in the pending list because they are separate rules. This gives the session clear boundaries and avoids mixing multiple policies into one change.

If requirements are still ambiguous, record the question to confirm instead of turning an assumption into test criteria. If an external dependency is not ready, consider choosing another unblocked behavior, provided reordering does not violate business relationships.

## 4. Choosing the Next Behavior from the List

After a test passes and the code has been refactored, review the list. The next behavior should add more information or value while keeping scope manageable.

### Selection Criteria

| Criterion | Guiding Question | Example |
|---|---|---|
| User value | Which behavior delivers the next useful outcome? | Calculate total accurately before adding promotions |
| Risk | Which rule is likely to cause bugs or severe damage if wrong? | Miscalculating money, payment authorization, or order state |
| Dependencies | Which behavior must be completed first so another can work? | Need basic total before applying a percentage discount |
| Simplicity | Is there a small example that clarifies the design first? | Empty cart before a cart with multiple promotion types |
| New information | Did what we just learned change our understanding of requirements? | Discovered rounding rules must be defined before writing tax tests |

There is no single fixed order for every project. A useful practice is choosing the smallest valuable behavior while clarifying important risks or dependencies. Once a basic rule is stable, edge cases and error flows are usually the logical next step.

### Example Ordering for the Shopping Cart

After CART-01 passes, the team can choose CART-02 because it is the next simple behavior and lays the groundwork for line items. After CART-02, CART-03 extends the rule to multiple line items. Once basic total behaviors are stable, the team can pick CART-04 to introduce discount policies.

One possible order:

1. An empty cart has a total of 0.
2. One product with quantity one has a total equal to the product price.
3. One product with quantity greater than one has the right total.
4. Multiple line items sum accurately.
5. Invalid quantities are rejected per the rule.
6. A valid promo code is applied.
7. An expired or invalid promo code is rejected.
8. Free-shipping threshold is applied accurately.

If a new requirement changes the order, update the list and note why. For example, if the discount policy depends on customer tier, customer permissions and data may need clarification before testing promo codes.

## 5. Using the Red–Green–Refactor Cycle to Complete Each Item

Once the next behavior is selected, write only an example sufficient to express that behavior. Then execute the TDD cycle:

### Red — confirm the behavior is not yet satisfied

For example, when the cart is empty, the total must be 0:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CartTest {
    @Test
    void emptyCartHasZeroTotal() {
        Cart cart = new Cart();

        assertEquals(0, cart.totalInCents());
    }
}
```

Run the test and confirm it executes yet fails because the behavior is not implemented. Compilation errors, JUnit discovery failures, or environment initialization errors are not meaningful Red signals for this rule.

### Green — implement the minimal piece

```java
public class Cart {
    public long totalInCents() {
        return 0L;
    }
}
```

This is the minimal implementation for the empty-cart behavior. Rerun the test to confirm it turns green. As new behaviors are added, implement just enough so all related tests continue passing.

### Refactor — clarify the design

If the code has redundant structure, unclear naming, or mixed responsibilities, improve it while preserving observable outcomes. After refactoring, rerun the new test and related tests. Only mark the item complete once test evidence is confirmed and no unfinished changes remain within that scope.

## 6. When Is a Test Item Considered Complete?

An item in the list should not be marked complete just because a test was written or ran green once. Examine the full evidence:

- The requirement or rule is clear enough to determine the expected outcome.
- The test accurately expresses observable behavior and has concrete assertions.
- The test ran and passed in the project environment.
- Important cases belonging to the same rule, especially boundaries and errors, have been considered.
- The code has been refactored as needed and related tests still pass.
- No unrecorded bugs or changes remain that could alter the outcome.

Not every item needs many tests. A simple behavior may only need one example. A rule with many conditions may need several representative examples, a decision table, or a parameterized test. Coverage depth should fit the risk and contract, not a fixed number of tests.

For instance, CART-01 may be done after one test verifying a new cart has a total of 0. CART-04 may need more tests: valid code, expired code, nonexistent code, discount cap, and ensuring the post-discount total is non-negative. Each case should derive from a confirmed policy.

## 7. Determining the End of a Working Session

A session can end when it reaches one of two states: the scope is complete and stable, or there is a reason to pause with unfinished state clearly documented.

### Stable Stopping Point

A session can end in a stable state when:

1. Behaviors within session scope are complete or returned to the pending list with a reason.
2. No unexpected red tests remain in the declared scope.
3. New and related tests are all green after refactoring.
4. Code and test data are in an understandable state, with no forgotten temporary experiments.
5. The test list has updated statuses and priorities.
6. The next behavior has been chosen, or a specific question needing resolution before resuming is noted.
7. Changes are saved at an appropriate checkpoint per team workflow.

A session does not need to finish every item in the list. If the session goal is cart totals, getting CART-01 through CART-03 passing and stable is a sensible stopping point while promo codes and shipping remain pending.

### Pausing Due to Blockers or Running Out of Time

Sometimes a session must stop while a test is red, a dependency is not ready, or a requirement awaits confirmation. In that situation, do not mark the in-progress item as complete. Record:

- The test item currently in progress and expected behavior.
- The latest test run, its result, and the command used to run it.
- Whether the red test is intentional due to missing behavior or failing for another error.
- Modified files or components and the current state of the code.
- Questions, dependencies, or decisions blocking progress.
- The first step to take when resuming.

If possible, bring the code back to a green state before ending. If you need to keep a red test to resume next session, clearly mark it as work in progress, do not include it in changes considered complete, and do not let others mistakenly think the suite is green.

## 8. Choosing the Next Behavior After Finishing a Slice

Once a slice is complete, review the list along three directions:

- **Expand cases:** basic behavior works; next verify quantities, boundary data, errors, or alternate states.
- **Complete dependent rules:** a new behavior becomes feasible because the foundation is stable, such as applying promo codes once basic totals work.
- **Verify boundaries:** when internal logic is stable, test integration with repositories, APIs, or external systems if part of the requirement.

For example, after completing basic totals, the team might choose valid promo codes. But if the promo code policy does not yet specify whether the percentage applies before or after tax, the next step should be clarifying that requirement. Writing tests based on an unagreed assumption creates a false contract.

### Do Not Choose a Test Merely Because It Is Easy to Write

A simple test can create good momentum, but ordering should weigh value and risk. If the feature risks miscalculating money at rounding boundaries, that case may matter more than a low-risk display branch. If a dependency could alter the whole design, create a small example to test that assumption early.

### When Should You Reopen a Completed Item?

The test list is a living tool. Reopen an old item if:

- Requirements or business policies change.
- A new behavior reveals a previous assumption was wrong.
- A real bug exposes an untested scenario.
- Refactoring or architectural changes alter the observable contract.
- Existing tests no longer verify the behavior their names or descriptions claim.

When reopening, note the reason and add new examples. Do not alter tests merely to make existing code pass if the required behavior is still wrong.

## 9. Recording State to Resume the Next Session

A brief handoff note helps someone else or your future self continue without reconstructing the whole process. A template can be used:

```text
Session goal:
Completed scope:
Tests run:
Final result:
In-progress item (if any):
Open dependencies or questions:
Selected next behavior:
Reason for selection:
Test run command:
Checkpoint/working branch:
```

Example:

```text
Session goal: Complete basic cart total.
Completed scope: CART-01, CART-02, CART-03.
Tests run: CartTest, CartTotalTest.
Final result: All related tests green after refactoring.
In-progress item: None.
Open dependencies or questions: None yet.
Selected next behavior: CART-04 - valid promo code.
Reason for selection: Basic total is stable and serves as input to discount rules.
Test run command: ./gradlew test --tests '*Cart*Test'
Checkpoint/working branch: cart-total-baseline.
```

The command in the example is illustrative; use the project's actual command. Specify the scope of tests run so the person resuming does not mistake one passing test class for the entire suite being green.

## 10. Mistakes When Deciding Stopping Points and Next Behaviors

- **Stopping right after the first test turns green:** may skip edge cases, related tests, and refactoring. Evaluate the entire chosen slice.
- **Trying to finish the whole list in one session:** makes scope too large and makes fast feedback hard to sustain. Pick a session goal with clear boundaries.
- **Marking complete without assertions:** tests that run without checking outcomes do not protect behavior.
- **Leaving a red test without notes:** the next person cannot tell whether the failure is intentional or a regression.
- **Choosing the next behavior by code structure:** the list should prioritize business value and risk rather than missing class or method names.
- **Failing to update the list after learning something new:** old items may now be out of order or missing scenarios.
- **Skipping refactoring because time is running out:** hard-to-read code costs time in the next session and increases risk. If refactoring cannot happen yet, record the technical debt and reason.
- **Assuming one green suite run is enough:** you must know which command ran, which tests executed, and which environment conditions were used.

## 11. Checklist for Ending a TDD Session

Before stopping, check yourself:

- [ ] The session goal and scope were clearly defined.
- [ ] Completed items have tests that self-verify outcomes.
- [ ] New tests ran meaningfully red before implementation, when applying the TDD workflow.
- [ ] Minimal code turned the tests green.
- [ ] Code was refactored and related tests were rerun.
- [ ] No unexpected red tests remain within the scope declared complete.
- [ ] The list has updated statuses, pending items, and priorities.
- [ ] The next behavior or question needing resolution is clearly recorded.
- [ ] If unfinished work remains, current state and reproduction steps are recorded.
- [ ] Changes are saved at an appropriate checkpoint per team workflow.

A good stopping point for a TDD session is a state where the team can explain what has been confirmed, what remains pending, and why the next behavior was chosen. When the test list is updated after each cycle, a session can stop at a stable slice while keeping a clear direction for the next one. This helps TDD sustain fast feedback, protect behavior, and support safe code changes across many development sessions.
