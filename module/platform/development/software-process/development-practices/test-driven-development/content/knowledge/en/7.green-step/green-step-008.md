# Adding Follow-Up Ideas to a List Instead of Expanding the Green Step Arbitrarily

In Test-Driven Development (TDD), the Green step has a clear goal: write the smallest amount of production code to make the just-failed test pass. While implementing, developers often spot many improvement opportunities or features that could be added. An idea may be useful, but if implemented immediately during the Green step, the scope of change grows, it becomes hard to tell which test is driving the code, and it is difficult to determine when the TDD cycle is complete.

Record ideas that do not yet belong to the behavior under test in a separate task list. Then continue finishing the current test with just enough code. This list preserves ideas for the team to review and prioritize later while protecting the Red–Green–Refactor rhythm: each cycle has one small goal, fast feedback, and verifiable changes.

This lesson belongs to the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, in the **Green Step** chapter. Learners practice TDD with JUnit, test doubles, boundary-case testing, and handling dependencies to change code safely. The focus here is distinguishing what needs to be done for the current test to pass from ideas that should be recorded for another task.

## 1. The Goal of the Green Step

After writing a test in the Red step and confirming that it fails because the behavior is not yet implemented, the Green step only needs to add enough code for that test to pass. The code does not have to be the final design yet; clarifying structure, removing duplication, and improving names usually belong to the next Refactor step.

For example, the current confirmed requirement states that the cart subtotal function must sum each line item's price multiplied by its quantity. The first test can check a single line item:

```java
@Test
void returnsLineTotal_whenCartContainsOneItem() {
    Cart cart = cartWithItem("BOOK-01", 2, 50_000);

    int total = cart.subtotal();

    assertEquals(100_000, total);
}
```

A minimal implementation that can satisfy this behavior:

```java
public int subtotal() {
    return items.stream()
            .mapToInt(item -> item.unitPrice() * item.quantity())
            .sum();
}
```

If the test only requires summing line totals, there is no need to simultaneously build a promo code system, regional tax calculation, currency conversion, a membership program, and a promotions management UI. Those may be good ideas, but they need their own requirements, tests, and prioritization.

"Minimal code" does not mean writing sloppy code or skipping mandatory conditions. The code must fully satisfy the current test's contract, preserve confirmed invariants, and follow the project's quality rules. Only defer parts unnecessary for the behavior currently being worked on.

## 2. Distinguishing Current Work from Emerging Ideas

When an idea comes up, first identify which category it belongs to. Proper classification helps decide whether to act on it now, record it in a list, or pause to clarify requirements.

| Type of discovery | Signs | How to handle |
|---|---|---|
| Condition for the current test to pass | The test is Red because the requested behavior is missing or wrong | Include in the current Green step scope |
| Confirmed invariant or requirement violated | Current code breaks a protected behavior or corrupts data | Fix within the needed scope; add a test if evidence is missing |
| Untested case of the current requirement | Stated in acceptance criteria, but the test list lacks a matching item | Record and decide to add a test to the current work sequence |
| New feature or improvement | Valuable, but not needed to finish the test in progress | Record in the backlog or idea list |
| Internal structure improvement | Makes code easier to understand and change without changing behavior | Perform in a controlled Refactor step |
| Unanswered business question | Expected result or applicability conditions are unclear | Record the question and request confirmation; do not pick behavior arbitrarily |

An idea does not automatically become a requirement just because the developer can see how to implement it. If it is unclear whether it belongs to the current scope, record the question and the source needed for confirmation. Do not expand code based on unapproved assumptions.

## 3. Why Record Ideas in a List?

Recording separately helps preserve information without disrupting the TDD cycle:

- **Keeps scope small:** changes serve only the behavior under test, making them easier to review and finish.
- **Keeps feedback fast:** related tests run faster without setting up many out-of-scope components.
- **Easier diagnosis:** when a test fails, the cause is usually tied to a specific rule rather than a bundle of unrelated changes.
- **Easier prioritization:** the team can compare value, risk, cost, and dependencies of ideas before investing.
- **Does not lose ideas:** developers can capture context and benefits right when discovered, then return to the task at hand.
- **Easy traceability:** ideas can be linked to requirements, tests, user feedback, or discovered technical issues.

If every idea were implemented immediately, one small test could trigger many changes that are not tested individually. It would then become hard to tell mandatory conditions apart from optional conveniences and changeable design decisions.

## 4. Example: Cart Subtotal and Promo Code Ideas

Suppose the currently confirmed requirement only says: "The order subtotal equals the sum of each product's price multiplied by its corresponding quantity." The test in progress checks a cart with two products:

```java
@Test
void sumsLineTotals_whenCartContainsMultipleItems() {
    Cart cart = new Cart(List.of(
            new CartItem("BOOK-01", 2, 50_000),
            new CartItem("PEN-02", 3, 10_000)
    ));

    assertEquals(130_000, cart.subtotal());
}
```

For the test to pass, the code needs to sum the line totals. While writing it, the developer realizes customers might want to enter promo codes, apply taxes, or get free shipping. These ideas are not conditions for computing `subtotal()` under the current requirement.

We can record them in a task list:

| Idea | Expected benefit | Information to clarify |
|---|---|---|
| Apply percentage-based promo codes | Support promotional campaigns | What expiration dates, usage limits, and order conditions apply to codes? |
| Calculate tax by shipping address | Display accurate total payable amount | What are the tax source, rounding rules, and tax calculation responsibility? |
| Free shipping by order value | Encourage larger orders | Is the threshold applied before or after discounts? |

After recording the ideas, continue finishing the subtotal test. If one of the new features is brought into scope by the product owner, it will have its own requirements and tests. For example, promo codes might need tests for valid codes, expired codes, orders below the minimum, and already-used codes. Each test will drive a small change in subsequent TDD cycles.

## 5. How to Record an Idea Clearly Enough for Later Action

A note like "do promotions" is rarely enough for someone else to understand why the idea arose or what decisions are needed. Record the following concise fields:

| Field | Content |
|---|---|
| Title | Describe the action or problem in a short sentence |
| Context | The test, requirement, or situation that surfaced the idea |
| Value | How users, the system, or the development team benefit |
| Type | New feature, improvement, technical, bug, or question needing confirmation |
| Expected scope | Components or flows that might be affected |
| Open questions | Rules, data, dependencies, or decisions needing clarification |
| Links | Related issue, test, requirement, feedback, or document |
| Status | Newly recorded, needs confirmation, prioritized, in progress, completed, or discarded |

For example, an entry can be written as follows:

```text
Title: Support percentage-based promo codes
Context: Discovered while implementing the cart subtotal test
Value: Enables running campaign-based promotional programs
Type: New feature
Expected scope: Cart pricing / checkout
Open questions: Do codes have expiration dates and a maximum discount cap?
Links: Test sumsLineTotals_whenCartContainsMultipleItems
Status: Needs confirmation with product owner
```

Record the link to the current test so readers know where the idea originated. That link does not mean the current test must verify the new feature.

## 6. Process When an Idea Appears Mid-Green Step

You can apply this short sequence:

1. **Pause and check scope:** ask whether the idea is necessary for the current test to pass according to acceptance criteria.
2. **Check the basis:** see whether the idea is a confirmed requirement, an existing invariant, or a bug breaking protected behavior.
3. **Record it:** if it is an out-of-scope feature or improvement, write down the title, context, value, and open questions in the appropriate list.
4. **Return to the current test:** write only the code needed to turn the Red test green, preserving existing behaviors.
5. **Run related tests:** confirm the new test passes and existing tests still pass.
6. **Move to Refactor:** once tests are green, improve structure if needed without adding new behavior.
7. **Review ideas later:** the team evaluates and prioritizes items per the work management process, then creates dedicated tests when an idea is accepted.

If upon re-analysis you discover the idea is actually an agreed acceptance criterion, do not ignore it just to keep the change small. Update the test list and break it into suitable small cycles. The goal is controlling scope, not intentionally leaving requirements incomplete.

## 7. When to Address Immediately Instead of Only Listing It?

Some discoveries must be handled in the current work:

- **The new test is checking part of the same rule:** if the current test's input data shows that minimal logic must handle multiple specified cases, satisfy that contract. Do not turn a test green by skipping mandatory conditions.
- **An existing test is broken:** if a change loses confirmed behavior, fix the regression before continuing.
- **There is a bug corrupting data or violating an invariant:** assess impact and handle according to the team's bug-fixing process.
- **There is a mandatory security or safety requirement:** clarify and satisfy authoritative requirements before completing or releasing the related behavior.
- **An uncontrollable dependency makes tests unreliable:** you may need to inject the dependency via an interface or use an appropriate test double to test the current behavior.

Conversely, ideas for new features, optimizations without criteria, additional format support, or UI enhancements can usually be recorded for later prioritization if they do not affect the requirement at hand. If unable to tell them apart, create an open question instead of deciding unilaterally.

## 8. Keeping the Test List and Backlog Consistent

The test list describes behaviors to verify for a requirement; the backlog or idea list tracks work that may be done in the future. The two lists are related but serve different purposes:

| Aspect | Test list | Backlog / idea list |
|---|---|---|
| Goal | Describe behaviors and cases to verify | Track opportunities, features, improvements, and work to prioritize |
| Detail level | Condition, action, expected result | Context, value, scope, questions, and links |
| When used | Selecting a test for a TDD cycle | Planning and deciding the next work item |
| Done state | Has a passing test and verification evidence | Work has been implemented and verified under its own criteria |

When an idea is accepted, turn it into a concrete requirement or test list item. Do not convert a vague note straight into a test. Clarify acceptance criteria, determine inputs and outputs, and then write a failing test to start a new TDD cycle.

If an idea is discarded or no longer valuable, record its status and reason so it is not re-proposed without context. If an idea is superseded by another solution, link the old item to the new decision.

## 9. Avoiding Turning the Idea List into a Catch-All Dump

Recording ideas is helpful when the list stays clear enough for the team to review. Several practices keep the list manageable:

- Merge duplicate notes into one item linked to the discovery sources.
- Write titles around desired outcomes, avoiding overly vague phrasing like "improve system."
- Distinguish grounded ideas from assumptions needing confirmation.
- Do not create a separate item for every tiny implementation detail if they belong to the same improvement.
- Note impact and urgency when an idea relates to a bug or risk.
- Periodically review, prioritize, defer, or discard items that are no longer relevant.
- Do not use the backlog to evade a bug that is currently causing new or existing tests to fail.

A task list does not replace discussions with the product owner. If an idea changes user behavior, data, or business policy, an appropriate decision is needed before turning it into test criteria.

## 10. Relationship to Red–Green–Refactor

Recording out-of-scope ideas gives each TDD cycle a clear path:

1. **Red:** pick a confirmed behavior and write a failing test.
2. **Green:** implement the minimal code for the current test to pass. Record additional ideas if they are not conditions for this behavior.
3. **Refactor:** improve structure and maintainability without altering test-protected results.
4. **Pick the next cycle:** return to the test list or backlog, prioritize another behavior, and begin with a new test.

If during the Green step we simultaneously add promo codes, calculate tax, and change order persistence, a single Red test can turn into a massive change that is hard to review. Separating those ideas into distinct items allows each item to be clarified, prioritized, and tested independently. This also lets test doubles simulate only the dependencies needed for the behavior at hand rather than scaffolding the entire system.

## 11. Common Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Implementing every idea that comes to mind | Green step bloats, hard to review and diagnose | Record out-of-scope ideas in the backlog |
| Treating "minimal" as skipping requirements | Test passes but behavior fails to meet specification | Recheck acceptance criteria and related invariants |
| Writing overly brief idea notes | Others cannot tell the context or benefit | Add discovery source, value, and open questions |
| Using the backlog to defer bug fixes | Current bug continues affecting users or data | Classify bugs and handle by impact severity |
| Failing to update the test list after accepting an idea | New work lacks clear verifiable behaviors | Convert into acceptance criteria and dedicated tests |
| Putting structural improvements into Green | Hard to separate behavior changes from design changes | Finish the test, then refactor in a separate step |
| Never reviewing recorded ideas | Backlog fills with stale or duplicate items | Periodically prioritize, merge, defer, or discard |

## 12. Checklist Before Finishing the Green Step

- [ ] The current test moved from a meaningful failure to passing.
- [ ] New code fully satisfies the behavior confirmed in the test and acceptance criteria.
- [ ] Changes include only what is needed for the behavior in progress.
- [ ] Related tests and regression tests have been run.
- [ ] Out-of-scope ideas were recorded with context, value, and items to clarify.
- [ ] Impacted bugs or existing invariants were classified and handled appropriately.
- [ ] Unconfirmed business assumptions were not turned into production behavior.
- [ ] You can move to Refactor while still knowing clearly which test protects which behavior.

Adding follow-up ideas to a list helps teams preserve useful discoveries without causing the Green step to lose focus. When code serves only the behavior under test, tests give clear feedback, reviews stay focused, and Refactor can improve design on an already-green foundation. Other ideas remain saved for the team to review and implement through separate TDD cycles when appropriate.
