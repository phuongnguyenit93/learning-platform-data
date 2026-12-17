# Adding New Cases When Rules or Risks Are Discovered While Coding

In Test-Driven Development (TDD), the test list is where the team records the behaviors and risks they need to protect with tests. This list is not created solely during requirement analysis. While reading code, writing tests, or implementing a change, we frequently discover unspecified rules, edge cases, dependencies that can fail, or abnormal states. When you uncover a situation that can alter the outcome or cause harm, evaluate it and add an appropriate test case.

A new case turns a fresh discovery into repeatable evidence. If it is an existing bug, the regression test must reproduce the bug before the fix and stay green after the fix. If it is a new rule, the test describes the desired outcome before writing the implementation. Over time, the test suite preserves team knowledge and prevents later changes from accidentally breaking agreed behavior.

Not every idea that surfaces while coding needs to become a test. Prioritize situations grounded in requirements, real data, encountered bugs, system dependencies, or significant consequences. A test should protect a specific rule or risk and have a clear expected outcome.

## 1. When Should You Add a Test Case?

Consider adding a case when any of the following signals appear:

| Discovery Signal | Question to Ask | Example |
|---|---|---|
| Clarified requirement | Are there any undescribed conditions or exceptions? | Does a discount voucher expire at the start or end of its expiration date? |
| Boundary value | Does the outcome change at a specific threshold? | Is a reservation quantity equal to current stock accepted? |
| Invalid data | Which inputs must the system reject? | Zero quantity, negative number, or empty item code. |
| Reproduced bug | Can the bug-triggering condition be captured in a test? | An order is charged twice when a request is resent. |
| External dependency | How does it behave when a dependency errors or slows down? | The data store times out while saving an order. |
| State and ordering | How does a previous operation affect a subsequent one? | Canceling an inventory hold that has already expired. |
| Concurrency | Can two simultaneous requests violate an invariant? | Two customers simultaneously holding the last unit of stock. |
| Permissions and sensitive data | Is there a path that exposes or modifies data without authorization? | A user accessing another account's order. |
| Environment differences | Does the outcome depend on time zone, locale, or operating system? | An expiration date is interpreted differently when running in another time zone. |

A key signal is the question "what happens if...?" appearing while coding. Do not ignore the question just because the initial requirement did not mention it. Check whether it is a rule within product scope, a technical risk to control, or an assumption that does not need handling in the current change.

## 2. Process for Adding a New Case While Coding

When you discover a rule or risk, you can follow this process:

1. **Record the scenario:** describe the condition, action, and observable outcome in business language. Avoid writing just "test another error case."
2. **Identify the discovery source:** clarified requirement, reproduced bug, code review, operational logs, user feedback, or a dependency limitation.
3. **Assess impact:** if the situation happens, what is the severity, how likely is it to occur, and how can it be detected?
4. **Choose the test layer:** decide whether the rule belongs to a unit test, component interaction belongs to an integration test, service contract belongs to a contract test, or user flow needs an end-to-end test.
5. **Write an observable test:** prepare data that triggers the situation and assert the expected outcome via the public interface.
6. **Run the test:** if describing a bug or missing behavior, confirm the test fails for the right reason. If the test passes immediately, check whether the behavior is already supported, the data failed to trigger the condition, or the assertion is not sensitive enough.
7. **Fix or complete the code:** make a small change to turn the test green, then rerun related tests.
8. **Keep the test case:** give it a clear name, place it in the appropriate suite, and update notes or the risk list if the team manages them separately.

```mermaid
flowchart TD
    A[Discover rule or risk] --> B[Describe condition and consequence]
    B --> C{Within scope to protect?}
    C -->|No| D[Record assumption or escalate requirement]
    C -->|Yes| E[Choose test layer and data]
    E --> F[Write test case]
    F --> G[Run and verify result]
    G --> H{Behavior meets requirement?}
    H -->|Not yet| I[Fix code or clarify requirement]
    I --> G
    H -->|Yes| J[Keep test in regression suite]
```

If there is not enough information to decide the expected outcome, clearly note the question and who needs to confirm it. Do not choose a business rule on your own merely because the current implementation makes it convenient. A test for a wrong assumption can turn a bug into a hard-to-change contract.

## 3. Describing a Test Case Clearly Enough for Others to Rerun

A useful test case should tell the reader:

- **Initial condition:** data, state, and configuration of the system before the action.
- **Action:** the operation or API call under test.
- **Expected outcome:** return value, state, error, or side effects that must be observed.
- **Reason for this case:** new rule, boundary, past bug, or risk to mitigate.
- **Test layer:** unit, integration, contract, or end-to-end.

Short description example:

| Component | Description |
|---|---|
| Scenario | Two requests simultaneously hold the last unit of stock. |
| Condition | SKU `SKU-01` has only one sellable unit left. |
| Action | Two hold requests for one unit are processed concurrently. |
| Expected outcome | Only one request succeeds; inventory is non-negative and there cannot be two valid holds for the same unit. |
| Reason | Prevent overselling inventory under concurrent access. |
| Layer | Integration test with real persistence and synchronization mechanism. |

Name the test after the condition and outcome, such as `allowsOnlyOneReservationForTheLastUnit`. This name states the protected rule more clearly than `testConcurrentReservation` or `testErrorCase`.

## 4. Example: Discovering Additional Rules While Building an Inventory Hold Feature

Suppose the initial feature only had the requirement: a customer can hold a quantity of a product if the warehouse has enough stock. While implementing, the team realizes several questions directly affect correctness:

- Are quantities of 0 or negative numbers valid?
- Does holding the exact remaining quantity succeed?
- If the request exceeds inventory by one unit, how does the system respond?
- Can two concurrent requests competing for the last unit both succeed?
- If the same request is resent after a timeout, is an extra hold created?
- If saving the hold fails, is inventory reduced without a corresponding hold?

These questions become cases to evaluate and add to the list:

| Code | Test Case | Expected Outcome | Suggested Priority | Layer |
|---|---|---|---|---|
| R01 | Hold positive quantity when stock is sufficient | Create hold and reduce sellable quantity by the exact amount. | High | Unit / integration |
| R02 | Hold quantity equal to 0 | Reject input; inventory unchanged. | High | Unit |
| R03 | Hold negative quantity | Reject input; inventory unchanged. | High | Unit |
| R04 | Hold exact remaining quantity | Succeeds; remaining quantity equals 0. | High | Unit |
| R05 | Hold one unit more than remaining stock | Reject due to insufficient stock; inventory unchanged. | High | Unit |
| R06 | Two requests contend for the last unit | At most one request succeeds; inventory non-negative. | High | Integration |
| R07 | Resend same request key after timeout | Return result of previous execution per idempotency contract. | High if retry is supported | Integration |
| R08 | Saving the hold fails | Do not leave inventory and holds in an inconsistent state. | High | Integration |

Priorities in the table are only examples. The team should adjust them based on business value, likelihood, severity, and actual change scope. Not every inventory hold feature has the same requirements for retries or concurrency.

### Verifying Input Data and Boundaries with JUnit 5

Suppose the API has a method `reserve(sku, quantity)` that throws `IllegalArgumentException` when quantity is non-positive. We can write a parameterized test for invalid values:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class InventoryServiceTest {
    private final InMemoryInventory inventory = new InMemoryInventory();
    private final InventoryService service = new InventoryService(inventory);

    @ParameterizedTest
    @ValueSource(ints = {0, -1})
    void rejectsNonPositiveQuantity(int quantity) {
        inventory.setAvailable("SKU-01", 5);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.reserve("SKU-01", quantity)
        );

        assertEquals(5, inventory.available("SKU-01"));
    }

    @Test
    void allowsReservationEqualToAvailableQuantity() {
        inventory.setAvailable("SKU-01", 5);

        service.reserve("SKU-01", 5);

        assertEquals(0, inventory.available("SKU-01"));
    }
}
```

`InMemoryInventory` is a fake storing data in memory; the methods in the example illustrate how to set up and observe inventory. In a real project, use fixtures or test data builders following existing conventions. The first test verifies both the error and the invariant that invalid input does not alter inventory. The second test protects the exact boundary: a request equal to the available quantity is still accepted.

### Distinguishing Unit Tests and Integration Tests

An in-memory fake is suitable for verifying rules such as quantity must be positive or cannot hold beyond available stock. However, it does not prove that locking mechanisms, transactions, or conditional update statements in the database work properly when multiple requests arrive simultaneously.

Case R06 needs to run through the real storage adapter or an equivalent integration environment. The test should initialize one unit of inventory, issue two concurrent requests, and verify that only one request receives a successful outcome. R08 also needs to test the transaction boundary: when writing the hold fails, the inventory change must be rolled back or compensated according to the chosen contract.

Do not use unit tests to fake every concurrency mechanism and conclude the real system is safe. Choose the test layer according to where the risk actually arises.

## 5. Prioritizing New Cases by Risk Level

A test list can grow quickly if every possibility is recorded without evaluation. Prioritize based on consequence and probability:

| Criterion | Evaluation Question |
|---|---|
| Severity | If a bug occurs, will it lose money, lose data, violate permissions, or disrupt a critical workflow? |
| Likelihood | Is this condition common, easy to trigger, or has it appeared in production? |
| Detectability | Could the bug silently corrupt data without raising alerts? |
| Scope of change | Does the modified code affect many callers, legacy data, or other services? |
| Test cost | Can it be reliably tested in a unit test or does it require a dedicated integration environment? |

A bug that has occurred before is usually worth keeping as a regression test, especially if the consequence is severe. A rare case that can lose data or mischarge may also deserve high priority. Conversely, an input variant with no difference in rule or consequence can be covered by a parameterized test or one equivalence class rather than creating a separate test.

Three simple levels can be used:

- **High:** affects data, money, access permissions, safety, or core flows; previously encountered bugs; or high-risk changes.
- **Medium:** affects secondary flows, likely edge cases, or important dependencies that have recovery mechanisms.
- **Low:** unlikely scenarios with minor consequences already protected by other checks.

Priority helps organize work; it does not replace engineering judgment. If a case needs business rule confirmation, clarify with the requirement owner before locking in the expected outcome.

## 6. Avoiding Duplicate Tests

When discovering another example, check the existing test suite to see if the behavior is already covered. If an existing test already verifies the right rule but the data does not represent the new boundary, you can extend a parameterized test or add a value to the data set.

For example, if you already have tests checking shipping fees below and above the threshold, adding the exact threshold value can be a new row in `@CsvSource` rather than another test class. However, if the new case has significantly different preconditions or outcomes, create a separate test so the test name clearly explains the behavior.

Some principles to keep the list lean:

- A test should have one primary behavioral goal.
- Use parameterized tests when multiple inputs check the same rule.
- Do not create tests solely to increase test count or coverage percentage.
- Remove duplicate tests when they verify the same contract at the same layer without providing additional diagnostic value.
- Keep tests at the lowest layer that can reliably test the risk; add higher-layer tests when real integration verification is needed.

Do not merge different scenarios just because they throw the same exception. For example, negative input and a payment service timeout have different causes, responsibilities, and handling. They need to be described separately even though both may end with a failing outcome.

## 7. Using Equivalence Classes and Boundary Value Analysis

When a new rule is discovered, identify input groups handled in the same way, then choose representatives and boundary points. This approach helps cover important behavior without trying every value.

Suppose the hold quantity must be greater than 0 and not exceed sellable quantity `available`:

| Input Class | Representative Value | Outcome |
|---|---:|---|
| Invalid: less than 0 | -1 | Reject |
| Invalid: equal to 0 | 0 | Reject |
| Valid: less than stock | 4 when 5 available | Accept |
| Valid: equal to stock | 5 when 5 available | Accept |
| Invalid: exceeds stock | 6 when 5 available | Reject |

If the rule varies by user role, order status, or product type, examine independent data dimensions and high-risk combinations. Pairwise testing or a decision matrix can be used to choose representative combinations. There is no need to generate the full Cartesian product of all values if many combinations have no business meaning.

## 8. Updating the List When Fixing Bugs

When a bug is discovered while coding, the workflow should preserve the cause and the correct outcome:

1. Reproduce the bug with the smallest possible test.
2. Confirm the test fails on the existing version because the assertion accurately describes the bug.
3. If needed, note additional environment conditions or data that help reproduce it.
4. Fix the code and run the new test to verify the bug is resolved.
5. Run related tests to detect unintended side effects.
6. Keep the regression test in the permanent suite and name it after the fixed behavior.

For example: a user sends the same payment request twice because the first timed out on the client side. If the system creates two transactions, write a test using the same idempotency key and assert that only one transaction is created. After fixing, this test protects the retry contract during subsequent changes.

If the bug only manifests when multiple components combine, the reproduction test should live at the appropriate integration layer. Unit tests can be added for related logic, but do not replace reproduction evidence at the layer where the bug occurs.

## 9. Managing the Test List in a Team

The test list can reside in test code, a test management tool, or team documentation. Regardless of the tool, the information must be sufficient for others to understand why the case exists and how to verify it.

A concise record might include:

| Field | Content |
|---|---|
| ID / name | Stable identifier or meaningful test name. |
| Rule / risk | What needs to be protected. |
| Condition | Initial data and state. |
| Expected outcome | Observable and verifiable behavior. |
| Layer | Unit, integration, contract, or end-to-end. |
| Priority | Impact level and likelihood. |
| Status | Not written, in progress, automated, or needs review. |
| Source | Requirement, bug, operational feedback, or design decision. |

If tests are already in source code, there is no need to maintain a manual table duplicating every test name and run status. Documentation should add information that test code cannot clearly express, such as risk rationale, business decisions, or links to requirements. Avoid keeping two sources recording the same status that quickly drift out of sync.

When reviewing changes, reviewers can ask: does the new rule have a test yet, has the newly discovered risk been recorded, does the test run at the right layer, and is the expected outcome confirmed by requirements? These questions help keep the list reflective of the team's current understanding.

## 10. Keeping Test Cases Stable and Valuable Long-Term

A new test must be reliable so the team can run it frequently:

- **Deterministic data:** use fixtures, builders, or fakes with consistent outcomes; do not rely on external data that changes unexpectedly.
- **No execution-order dependency:** each test sets up its own state and cleans up needed resources.
- **No arbitrary waits:** avoid `Thread.sleep`; use fake clocks, fixed timestamps, or proper synchronization mechanisms.
- **Assert through the contract:** verify public outcomes and critical invariants, not tightly locked internal structures.
- **Helpful messages:** when a test fails, its name and assertions indicate which condition failed.
- **Speed matched to the layer:** unit tests run fast; integration tests can run in appropriate pipelines but must be maintained and executed intentionally.

If a new test is flaky, fix the cause of instability before treating it as reliable evidence. A flaky test that gets ignored regularly erodes trust in the entire suite and makes real bugs harder to notice.

## 11. When Should You Not Add a Test Immediately?

There are discoveries that need clarification before turning into tests:

- **Undecided requirement:** for instance, the team has not agreed on which time zone an expiration date uses. Record the question and seek a decision from the business owner.
- **Out of scope for the change:** an improvement idea with no current requirement or practical risk can go into the backlog instead of expanding current scope.
- **Unobservable outcome:** if it only checks an internal detail that creates no behavioral difference, consider whether the test is protecting what matters.
- **Already sufficiently covered:** if the new case only repeats the same data and same outcome at the same layer, update an existing test or add nothing.
- **Wrong assumption:** if the scenario is based on a temporary implementation detail rather than the contract, do not turn it into a product rule.

Not adding a test immediately does not mean forgetting the risk. Record the question, assumption, or follow-up task in an appropriate place and identify who will decide. Once the rule is clarified, add the test before completing the affected change.

## 12. Practical Checklist When Discovering a New Rule or Risk

Before finishing a change, check yourself:

- [ ] Have I considered boundary values, invalid data, and related states?
- [ ] Were any bugs or assumptions discovered during implementation that need to be preserved?
- [ ] Does the new case have clear initial conditions and expected outcomes?
- [ ] Did I choose the right test layer for where the risk arises?
- [ ] Did the test fail for the right reason before the fix, when reproducing a bug or unsupported behavior?
- [ ] After the fix, do both the new test and related tests pass?
- [ ] Is the test stable, independent, and checking the contract rather than internal details?
- [ ] Has the team's risk list or documentation been updated if needed?

When the team adds tests right as rules or risks are discovered, knowledge no longer stays only in the developer's head. Each case placed at the right layer with a clear rationale and expected outcome becomes part of the regression suite. This helps the team catch deviations early, retain lessons from past bugs, and change code more safely through the Red–Green–Refactor cycle.
