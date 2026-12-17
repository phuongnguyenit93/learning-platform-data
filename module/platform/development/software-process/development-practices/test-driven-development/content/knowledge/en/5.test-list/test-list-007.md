# Tracking Covered and Missing Behaviors

In Test-Driven Development (TDD), the team needs to know what the software is expected to do, which behaviors already have test protection, and which behaviors are not yet verified. A **test list** helps turn requirements into concrete, trackable behaviors. This list supports choosing the next test in the Red–Green–Refactor cycle, spotting gaps, and communicating clearly about the confidence level of a change.

A test list is not merely a collection of `@Test` method names. It starts from behaviors observable by the user, business, or caller. Each important behavior is linked to one or more tests, run results, and appropriate evidence. This tracking distinguishes between "feature implemented," "test exists," "test passing," and "behavior verified at the required level." Those statuses are related, not synonymous.

## Why Track Behaviors?

As a feature grows across multiple TDD cycles, tests are added incrementally. Looking only at test count or line coverage makes it hard for the team to answer practical questions:

- Which business rules already have tests and which have not been examined?
- Have exact-threshold cases, bad inputs, or dependency failures been tested?
- Which behavior does an existing test verify? Does it truly check an important outcome or merely execute through code?
- Which tests failed after a change and which behaviors are affected?
- Are there parts only checked manually or only with user examples that lack automated tests?
- When requirements change, which tests and business flows need to be revisited?

A structured list helps the team see gaps before release, prioritize tests by risk, and avoid dropping behaviors during refactoring. It also makes test scope easier to review in code reviews and easier to hand over to other team members.

## Track Behaviors, Not Just Lines of Code

A single requirement often contains multiple behaviors. For example, "a user can apply a promo code" may include valid codes, expired codes, nonexistent codes, orders below the minimum subtotal, codes inapplicable to items in the cart, and failures when the promo code service is unavailable. A single test for a valid code does not verify all remaining cases.

Decompose requirements into rules with observable inputs, conditions, and outcomes. Each item in the list describes a behavior small enough to determine whether it has been tested or not.

| Perspective | Question to Answer | Example |
|---|---|---|
| Normal behavior | How does the main flow work? | A valid code reduces the total per the rule. |
| Boundaries | At which values does the outcome change? | Does an order at the exact minimum value qualify for the code? |
| Invalid inputs | How is bad data handled? | An empty code is rejected. |
| Business state | Which states does the behavior depend on? | An expired code cannot be applied. |
| Dependencies | What happens when an external service fails? | A timeout is reported as a service error, not an invalid code. |
| Interactions | How do rules combine together? | Do not simultaneously apply two non-stackable codes. |
| Security and permissions | Who is permitted to perform the behavior? | Unauthenticated users cannot use member-only codes. |
| Stability | Is behavior correct under repeated or concurrent runs? | Two requests cannot jointly exceed remaining code redemptions. |

Not every feature needs all of the perspectives above. Pick perspectives relevant to the contract and real risks. A good list describes behaviors that need protection, rather than creating ceremonial entries just to make the table longer.

## Distinguishing Tracking Statuses

To avoid misunderstandings, separate the status of the behavior, the test, and the test run. A simple model can use the following statuses:

| Status | Meaning | What Cannot Yet Be Concluded |
|---|---|---|
| Needs clarification | Requirement is not yet clear enough to determine expected outcome. | Cannot write a reliable oracle yet. |
| Untested | Behavior is identified but has no corresponding test. | Does not mean the code is necessarily wrong; behavior is not yet automatically verified. |
| Tested | A test expressing the behavior has been written. | Does not mean the test has run and passed. |
| Failing | The most recent run shows the test did not pass. | Need to determine whether the fault lies in code, oracle, setup, or environment. |
| Passing | The most recently recorded run passed. | Does not guarantee every input or every environment is correct. |
| Manual check only | A manual check step is recorded. | No automated protection exists for future changes. |
| Not applicable | Behavior is out of scope or unsupported per confirmed decision. | Must note reason and confirming person/process if the decision is significant. |

Statuses can be simplified in small projects. What matters is not conflating "test exists" with "test passed," or conflating "untested" with "not applicable." If a test previously passed but currently cannot run, the list must reflect the current result and corresponding timestamp or build.

## Creating a Test List from Requirements

Start from authoritative requirement sources such as acceptance criteria, API specifications, business rules, or examples confirmed by the product owner. Do not infer expected behavior solely from how current code happens to operate.

A process you can follow:

1. **Select a feature or change.** Limit scope so the list can be reviewed in one working session or one change.
2. **Record agreed rules.** For each rule, identify inputs, conditions, outcomes, and confirmation source.
3. **Decompose by scenario.** Start with the main flow, then examine boundaries, invalid data, special states, dependencies, and risky interactions.
4. **Find existing tests.** Link each behavior to class/method names, test IDs, or locatable test paths.
5. **Assess evidence.** Determine at which level tests ran, whether the last run passed or failed, and whether supplementary integration or manual checks are needed.
6. **Mark gaps and prioritize.** Note behaviors lacking tests, lacking a clear oracle, or checked only manually.
7. **Update after every change.** When adding, editing, or removing tests, update links and statuses so the list reflects current code.

```mermaid
flowchart TD
    A[Read confirmed requirements] --> B[List observable behaviors]
    B --> C[Link existing tests]
    C --> D{Appropriate evidence exists?}
    D -->|No| E[Mark gap and prioritize]
    D -->|Yes| F[Record test level and latest result]
    E --> G[Pick next behavior for TDD]
    F --> H[Monitor changes and regressions]
    G --> I[Write failing test]
    I --> J[Green then Refactor]
    J --> C
    H --> C
```

## Example: Test List for Promo Codes

Suppose a store has the following contract:

- Code `SAVE10` gives 10% off eligible items.
- The order must reach at least 200,000 VND before discount.
- The code has an expiration date; at the expiration instant, the code is no longer valid.
- Only one code can be applied per order.
- If the promo service does not respond, the system reports a temporary error rather than treating the code as invalid.

From these rules, an initial list can be created:

| ID | Behavior to Verify | Linked Test | Level | Example Status |
|---|---|---|---|---|
| DISC-01 | Valid code reduces eligible subtotal by exactly 10%. | `appliesTenPercentDiscountToEligibleSubtotal` | Unit | Tested / Passing |
| DISC-02 | Order below 200,000 VND cannot apply the code. | `doesNotApplyDiscountBelowMinimumSubtotal` | Unit | Tested / Passing |
| DISC-03 | Order of exactly 200,000 VND can apply the code. | None yet | Unit | Untested |
| DISC-04 | Code at exact expiration instant is no longer valid. | `rejectsCodeAtExpiryInstant` | Unit | Failing |
| DISC-05 | Cannot apply two codes to the same order. | None yet | Unit | Untested |
| DISC-06 | Timeout from promo service is reported as a temporary error. | `reportsUnavailablePromotionService` | Unit | Tested / Passing |
| DISC-07 | Two concurrent requests do not exceed remaining redemptions. | None yet | Integration | Untested |

Statuses in the table are only illustrative examples of how to record them. When used in a real project, replace them with actual run results and test paths. One item may link to multiple tests, such as a unit test for calculation rules and an integration test for updating redemption counts in the database.

The example shows that having happy-path tests is not enough to conclude all behaviors are protected. Exact thresholds, expiration instants, combining multiple codes, and concurrent access are all distinct behaviors that can cause bugs if overlooked.

## Linking Behaviors to JUnit Tests

Test names should describe the condition and outcome, helping readers link test methods to items in the list. For example, with the minimum order value rule:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void appliesDiscountAtMinimumSubtotal() {
        assertEquals(20_000, policy.discountFor(200_000));
    }

    @Test
    void doesNotApplyDiscountBelowMinimumSubtotal() {
        assertEquals(0, policy.discountFor(199_999));
    }
}
```

These two tests link to two different behaviors: exactly at the threshold and immediately below it. With only the second test, a bug using `>` instead of `>=` could still slip through. Clear test names keep the tracking table from relying on guesswork when searching source code.

For multiple values testing one rule, JUnit 5 supports parameterized tests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountPolicyBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
            "199999, 0",
            "200000, 20000",
            "200001, 20000"
    })
    void calculatesDiscountAtAndAroundMinimum(
            int subtotal,
            int expectedDiscount
    ) {
        assertEquals(expectedDiscount, policy.discountFor(subtotal));
    }
}
```

In a real project, the rule below the threshold might return `0` or raise a business error depending on the contract. Examples should be adjusted to match the confirmed choice. If data rows have different business meanings, separate methods can be used to keep reports more readable.

## Prioritizing Missing Behaviors

Not all gaps carry the same risk. Prioritize tests based on the consequence if behavior is wrong, likelihood of occurrence, scope of impact, and difficulty of detection.

| Priority | Indicators | Examples |
|---|---|---|
| High | Can cause data loss, mischarging, privilege escalation, contract breach, or break a critical flow. | Miscalculating payment amount; authorization bug; concurrent inventory update. |
| Medium | Affects a subset of users or a recoverable business branch. | Expired promo code mishandled; inaccurate filtering. |
| Low | Minor impact, easy to detect and fix. | Low-importance help text or minor formatting without business impact. |

Simple risk scoring can support discussion, but scores should not replace professional judgment. If a behavior has severe consequences even at low probability, it may still need high priority. Recording the priority rationale helps the team understand why an item is handled first.

A useful list also distinguishes **untested** from **undecided business rules**. For an item lacking a clear oracle, the next step might be asking the requirement owner or recording the decision, rather than writing assertions based on guesswork.

## Using the Test List in the Red–Green–Refactor Cycle

The test list helps pick the next small behavior and track completion:

1. **Pick an unprotected item with appropriate priority.** Consider risk, recent changes, and feedback from encountered bugs.
2. **Clarify the oracle.** Determine the expected outcome from specs, business rules, or confirmed examples.
3. **Write one small test.** Create a test for that exact behavior and run it to confirm Red. If the test fails to compile or is not discovered, fix the setup before treating it as a meaningful Red.
4. **Write minimal code.** Make the test pass and rerun related tests.
5. **Refactor.** Improve design, naming, and structure while keeping verified behavior intact.
6. **Update the list.** Record the test link, test level, run result, and remaining gaps.
7. **Expand verification.** Run integration or end-to-end tests when behavior crosses multiple component boundaries.

For example, if `DISC-03` has no test yet and is marked high priority, the developer can write `appliesDiscountAtMinimumSubtotal` first. When the test fails because current code rejects an order at the exact threshold, the Green step fixes the condition. After passing and refactoring, update item `DISC-03` with the run's evidence. If another missing behavior is noticed along the way, add a separate item instead of broadly marking "promo codes are done."

## Tracking Results and Evidence

A "passing" status should tie to a traceable run. Depending on project scale, evidence may include:

- Test name or test ID linked to the behavior.
- Test level: unit, integration, acceptance, or manual check.
- Run command, task, or CI job.
- Pass/fail result and timestamp or build ID.
- Notes on environment conditions if results depend on the environment.
- Confirmer or link to acceptance criteria when behavior requires business sign-off.

It is not necessary to record every detail in the main table. For large lists, run details can live in CI reports while the list holds only links or build IDs. The goal is for someone else to locate the evidence without guessing which run is being referenced.

When a test fails, update its status and categorize the cause: production code, assertion/oracle, test data, setup, dependency, or environment. When a test is skipped or disabled, do not keep its status as "passing" as if it were still executing. If a test is deleted, check whether the behavior it protected is covered by another test.

## Distinguishing Test Lists from Code Coverage

Code coverage shows which parts of code were executed during a run, such as percentages of lines, branches, or statements traversed. A behavior list shows which rules have tests and which evidence confirms expected outcomes. Both perspectives complement each other:

| Code Coverage | Behavior List |
|---|---|
| Focuses on lines, branches, and methods executed. | Focuses on user/business outcomes needing protection. |
| Can be high even with weak or wrong assertions. | Can expose an untested rule even if related code lines already ran. |
| Useful for finding unexecuted code. | Useful for finding unverified behaviors. |
| Does not verify correct results by itself. | Requires reliable oracles and sufficiently strong assertions. |

For example, a test might call `calculateDiscount` and traverse both conditional branches, yet assert only that the result is non-negative. Coverage may show the branch ran while the behavior "exactly 200,000 VND receives a 10% discount" remains unverified. Therefore, do not use a single coverage percentage as a proxy for test quality.

## Maintaining the List as Software Evolves

A test list is only useful if kept in sync with requirements and source code. When changing behavior, review related items:

- **Adding behavior:** add a new item and identify the corresponding test.
- **Changing a rule:** update the oracle, expected outcomes, and related items; confirm the authorized stakeholder approved the change.
- **Removing behavior:** mark as no longer applicable with a reason or remove the item per team convention. Check which tests become obsolete.
- **Splitting or merging tests:** update links so a behavior does not point to a deleted method or an incorrect scope.
- **Architectural changes:** check the required test level. A behavior previously confirmed by a unit test may need an integration test when data boundaries change.
- **Production bugs found:** add the behavior and a regression test that reproduces the bug, then link it to the corresponding item.

Keeping the list close to source code or where the team regularly reviews changes makes updates happen naturally. Avoid maintaining two identical lists in different places without an owner, as they quickly drift apart. If test management tools auto-generate reports, link reports with the behavior list to reduce manual updates.

## Common Mistakes

- **Listing only test method names:** unclear which rule each test protects. Start from behaviors, then link to tests.
- **Marking complete as soon as a test is written:** the test may never have run or may be failing. Record having a test separately from run results.
- **Bundling multiple behaviors into one item:** hard to tell which case is missing. Split by observable conditions and outcomes.
- **Treating code coverage as sufficient evidence:** executed code does not mean assertions verify the right behavior. Check assertion content and oracles.
- **Not recording unclear behaviors:** the team may accidentally pick a business outcome on its own. Mark as needing clarification and seek confirmation.
- **Using "not applicable" to skip hard items:** record the reason, scope, and confirmed decision; otherwise keep the item open for action.
- **Not updating after requirement changes:** the list points to old behaviors and misleads about protection level. Review links within the same change.
- **Creating overly granular items:** the list becomes hard to maintain. Choose a decomposition level sufficient to determine independently whether a test exists.
- **Testing only happy paths:** bugs often appear at boundaries, bad data, permissions, time, or dependencies. Add cases based on risk.

## Minimal Tracking Template

A small tracking table can use the following columns:

| Field | Content to Record |
|---|---|
| ID | Stable behavior identifier, e.g., `DISC-03`. |
| Behavior | Observable condition and outcome. |
| Requirement Source | Specification, acceptance criteria, or business decision. |
| Priority | High, medium, or low with rationale if needed. |
| Linked Test | Class/method, test ID, or link to test. |
| Test Level | Unit, integration, acceptance, or manual. |
| Status | Needs clarification, untested, tested, passing, failing, manual only, or not applicable. |
| Evidence | Build ID, CI job, report, or confirmer. |
| Notes | Gaps, assumptions, reason not applicable, or next steps. |

For small teams, start with ID, behavior, linked test, and status; add other columns when traceability is needed. Do not let updating the table become work detached from development. Update it when writing tests, modifying behavior, reviewing code, or handling bugs.

Tracking covered and missing behaviors keeps TDD aimed at the rules that truly need protection. When a list starts from requirements, breaks down into clear scenarios, links to tests, and preserves run evidence, the team knows what is confirmed, what remains risky, and where the next Red step should target. Consequently, testing becomes an observable, maintainable part of changing software.
