# Fixing Bugs with a Failing Reproduction Test Before Changing Code

When fixing a bug in a running system, the first change should clarify the wrong behavior with a reproducible test case. If you start editing code right after reading the bug report, you might accidentally fix the wrong cause, only mask the symptom, or break another behavior. A failing regression test turns a bug report into technical evidence: for a specific input, what result the current system produces and what the right result must be.

In Test-Driven Development (TDD), bug fixing still follows Red–Green–Refactor. First, write a test describing the bug and run it against current code. The test must be red because the wrong behavior exists. Next, change the minimal code needed so the test passes alongside related tests. Finally, refactor if needed while keeping all tests passing. The reproduction case is kept as part of the regression suite to prevent the bug from returning.

This lesson explains how to investigate existing code, create a small reliable reproduction case, distinguish real bugs from environment issues, fix step by step, and verify impact on existing behavior. Examples use Java and JUnit Jupiter, though the workflow applies across many languages and frameworks.

## 1. Why Do You Need a Reproduction Test Before Fixing?

A bug report usually describes symptoms from the user's perspective: "inventory increased after placing an order," "the second page is missing a record," "a canceled user still receives notifications," or "the order calculated the wrong total." Symptoms do not necessarily point directly to the root cause. The defect may lie in boundary conditions, data conversion, call ordering, shared state, concurrency, or environment configuration.

A reproduction test clarifies three things:

1. **Failure condition:** specific data, initial state, and action sequence.
2. **Current behavior:** actual output of the code before fixing.
3. **Expected behavior:** the right result according to requirements or the agreed contract.

If you cannot yet create a stable failing test, the root cause may not be understood well enough. Editing code then relies heavily on guesswork.

A good reproduction case has these traits:

- Fails on the buggy version of the code.
- Passes after applying the right fix.
- Needs only minimal data and actions to expose the bug.
- Checks observable outcomes without depending on unrelated implementation details.
- Can be run repeatedly with the same result.
- Needs no external services or manual data when replaceable with fixtures/test doubles.
- Has a name stating the condition and buggy behavior.

This test is a long-term asset. When the bug returns due to another change, CI can catch it before a release reaches users.

## 2. Reading Bug Reports and Clarifying Reproduction Conditions

Before opening the IDE and editing code, clarify the report. A useful ticket typically contains:

- Application version, commit, or build where the bug occurs.
- Environment where the bug happens: local, staging, production, OS, or database engine.
- User role and permissions involved.
- Input data or record state.
- Action steps in exact order.
- Actual result.
- Expected result.
- Frequency: always happens, intermittent, or only under load.
- Relevant logs, trace IDs, or error messages.

If the ticket only says "sometimes fails to save," gather more details before jumping to conclusions. Ask the reporter about timing, data, and recent actions. If you cannot use production data for privacy reasons, create synthetic data with the same structure and bug-triggering conditions.

Do not copy sensitive customer data into test fixtures. Replace IDs, emails, tokens, and private content with dummy values while preserving needed technical properties like length, format, or relationships.

## 3. Reproducing Manually Before Automating

In some cases, you need to confirm a bug through manual steps or a small diagnostic script. This is useful when the bug involves the UI, integrations, configuration, or a complex sequence of actions.

Suggested workflow:

1. Use the exact reported version or commit.
2. Prepare minimal data per the ticket.
3. Execute each step in exact order.
4. Record the actual result and timestamp observed.
5. Repeat to determine whether the bug is deterministic.
6. Narrow down data or step count to the smallest set.
7. Turn the confirmed condition into an automated test.

Manual actions only help explore and confirm context. If the bug can be checked at the unit or component level, automate it so every future fix can be verified.

For rare or timing-dependent bugs, record random seeds, request IDs, data versions, and needed concurrency conditions. That information helps recreate the exact situation rather than retrying randomly.

## 4. Choosing the Appropriate Test Layer

Not every bug should be reproduced with an end-to-end test. Choose the lowest layer that can observe the violated contract accurately.

| Test layer | When appropriate | Example |
|---|---|---|
| Unit test | Rule lives inside a function or object | Negative quantity increases inventory |
| Component test | Multiple classes in a component coordinate wrongly | Service maps repository status incorrectly |
| Integration test | Bug lies in database, broker, HTTP adapter, or ORM | Unique constraint was not created |
| Contract test | Two systems disagree on schema or protocol | Consumer reads the wrong event field |
| End-to-end test | Only a cross-system flow exposes the bug | Checkout through UI and multiple services |

If you can reproduce the bug in a unit test, that test is usually faster and easier to diagnose than a full-flow test. However, do not force an integration bug into a mocked unit test if the real cause lives in the database or broker. Test doubles cannot prove a real constraint exists.

You can keep a broader-layer test to protect a critical flow while creating a smaller test to pinpoint the cause. Each test should have its own purpose.

## 5. Example: Negative Quantity Increasing Inventory Bug

Suppose an inventory management system has an `Inventory` class. When reserving stock, the requested quantity must be greater than 0 and must not exceed available units. A ticket reports that a request with a negative quantity causes inventory count to go up.

Old implementation:

~~~java
public final class Inventory {

    private int available;

    public Inventory(int available) {
        this.available = available;
    }

    public void reserve(int quantity) {
        if (quantity > available) {
            throw new InsufficientStockException();
        }

        available -= quantity;
    }

    public int available() {
        return available;
    }
}
~~~

If `available` is 10 and `quantity` is -3, the condition `quantity > available` is false. Subtracting `10 - (-3)` makes inventory become 13. This is a bug caused by a missing lower-bound check.

Before fixing the implementation, write a test describing the contract:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class InventoryTest {

    @Test
    void rejectsNegativeReservationQuantity() {
        Inventory inventory = new Inventory(10);

        assertThrows(
            IllegalArgumentException.class,
            () -> inventory.reserve(-3)
        );

        assertEquals(10, inventory.available());
    }
}
~~~

Run the test on the old code. The test must be red because the method throws no exception and inventory changed. If the test only checks the exception without checking `available`, it can miss a bug where the implementation mutates state before throwing.

After confirming the test is red for the right reason, apply the minimal fix:

~~~java
public void reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException(
            "Quantity must be positive"
        );
    }

    if (quantity > available) {
        throw new InsufficientStockException();
    }

    available -= quantity;
}
~~~

Rerun the reproduction test and related tests. The new test must pass; existing tests for valid reservations and insufficient-stock rejections must continue passing.

This is a simple example, yet the crucial rule is the same as for complex production bugs: the test must express both the bug-triggering condition and the postconditions to protect.

## 6. Checking Valid Boundaries and Adjacent Behaviors

One reproduction test proves only one failure case. Once the cause is identified, check adjacent values to avoid an overly broad fix.

For the quantity example:

- `quantity = -1`: must be rejected.
- `quantity = 0`: must be rejected if the business requires positive quantities.
- `quantity = 1`: must reserve successfully when stock is available.
- `quantity = available`: must reserve successfully if draining all stock is allowed.
- `quantity = available + 1`: must be rejected.
- `available = 0`: every positive quantity must be rejected.

You can use a parameterized test:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest
@ValueSource(ints = {-10, -1, 0})
void rejectsNonPositiveQuantity(int quantity) {
    Inventory inventory = new Inventory(10);

    assertThrows(
        IllegalArgumentException.class,
        () -> inventory.reserve(quantity)
    );

    assertEquals(10, inventory.available());
}
~~~

And check the positive boundary:

~~~java
@Test
void canReserveExactlyAllAvailableUnits() {
    Inventory inventory = new Inventory(10);

    inventory.reserve(10);

    assertEquals(0, inventory.available());
}
~~~

Do not add every possible permutation just because you are using a parameterized test. Pick equivalence classes and boundary values that can shift logic branches.

## 7. Making Sure the Test Is Red Because of the Bug to Fix

A red test does not automatically prove the bug has been reproduced. A test can fail because:

- Fixtures lack data or set up the wrong state.
- Mocks are misconfigured.
- Database or broker environments are not ready.
- Tests fail to compile due to mismatched APIs.
- Assertions check the wrong unit or format.
- Another test mutated global state.
- Timeouts are too short or a race condition is unsynchronized.

When a test is red, read the failure and verify the cause. You can temporarily tweak the implementation in a scratch branch or run the test with a control input to verify the assertion distinguishes right and wrong behavior. Then restore the code before making the real fix if needed.

A verification process for a red test:

1. Run the new test in isolation.
2. Verify the test compiles and reaches the expected assertion.
3. Read actual and expected values.
4. Confirm the test fails due to wrong behavior, not setup errors.
5. Rerun the test to verify the failure is stable.
6. Run the test on the exact pre-fix version of the code.
7. Document the reproduction condition in the test name or description.

Do not accept a test that is only "red" due to a `NullPointerException` in setup when the ticket calls for checking a different business outcome.

## 8. Keeping Reproduction Cases Small and Focused

When a bug is reported in a long flow, the initial test may have many steps. Once reproduced successfully, shrink it:

- Remove unrelated data.
- Replace external services with fakes or stubs if that boundary is not the cause.
- Reduce the number of operations.
- Use specific values that expose the boundary condition.
- Keep only assertions related to the violated contract.
- Extract fixture helpers if setup is long, without hiding key inputs.

A small test lets readers understand the bug in seconds. However, do not shrink it so far that you drop the condition actually triggering the bug. If the bug only occurs under two concurrent requests, a sequential test is not a valid reproduction.

For example, the negative-quantity bug does not need a Spring context, database, and HTTP server. A unit test on `Inventory` suffices. If the bug is a migration missing a foreign key, a unit test on the entity is not enough; you need a test against a migrated database.

## 9. Investigating the Root Cause Before Fixing

Once you have a stable red test, trace the path of data and conditions. Useful techniques:

- Set breakpoints where inputs enter and state updates.
- Track values before and after each transformation.
- Find all call sites of the related method.
- Check boundary conditions and error branches.
- Inspect call order and side effects.
- Review commit history around when the bug appeared if available.
- Check contracts between classes and systems.

Do not patch only where the symptom shows up if the cause lies in an earlier layer. For instance, if an API converts a negative quantity into a bogus positive number, adding a guard in the UI does not protect other callers. Rules must sit in the component owning the invariant, optionally supplemented by boundary validation for early feedback.

Questions that help avoid symptom-only patches:

1. Where is the invalid value created?
2. Which component is responsible for enforcing the invariant?
3. Are there multiple paths calling the same behavior?
4. Does the fix change any public contract?
5. Is there stored data needing migration or cleanup?
6. Did any side effects already occur before the error was detected?

## 10. Minimal Fix First, Refactor Later

Once the reproduction test is red and the root cause is clear, make the smallest fix needed to satisfy the contract.

A good fix usually:

- Blocks the error condition right where sufficient information exists.
- Preserves existing valid behavior.
- Leaves unrelated APIs unchanged.
- Does not mix multiple refactorings into the same edit.
- Produces consistent error messages or rejection outcomes.
- Includes tests for both the bug and valid nearby cases.

If legacy code is hard to fix due to tight coupling, refactoring to create a test seam may be necessary. In that case, make a small structural change, keep observable behavior intact, and check with characterization tests before changing the buggy logic. Avoid rewriting an entire module inside a single bug fix without clear evidence it is needed.

Only after the reproduction test is green should you perform valuable refactoring. Rerun tests after every step to verify behavior remains unchanged.

## 11. Using Characterization Tests When Legacy Behavior Is Undocumented

In legacy code, sometimes a full specification is missing. Before modifying code, you may need characterization tests to record current behavior. These tests help distinguish intentional behavior from accidental behavior.

For example, a shipping fee function has many old rules. Before refactoring, create tests for examples the system currently uses and check them against the business. Do not automatically treat all current behavior as right: characterization tests only record reality, whereas bug regression tests must record confirmed expected behavior.

The two test types have different purposes:

| Test type | What it records | Used when |
|---|---|---|
| Characterization test | Current behavior of legacy code | Specification is missing; safe refactoring is needed |
| Bug regression test | Right behavior to maintain | A bug and expected behavior have been identified |
| Acceptance test | Behavior agreed from business perspective | User flows or acceptance criteria need verification |

If a characterization test records the bug itself, do not keep it as expected behavior. Update or replace it with a regression test expressing the confirmed rule.

## 12. When Bugs Are Flaky or Intermittent

Flaky bugs are hard to reproduce because they depend on timing, threads, data order, or environment. Do not rush to add retries to tests until they pass. First, identify the condition creating instability.

Several approaches:

- Record random seeds to reproduce data.
- Use barriers/latches to control thread ordering.
- Use a fixed `Clock` to test time boundaries.
- Use manually completable `Future`s to test callbacks.
- Create isolated data per test.
- Use request IDs or correlation IDs to connect logs.
- Isolate database schemas or queues per test run.
- Retain minimal traces or logs from failing runs.

If the bug only occurs under load, you may need stress tests or dedicated integration tests. Still, create a small test for the violated invariant if possible. For instance, instead of firing thousands of random requests, have two workers read the same old version and synchronize to attempt concurrent writes.

Never claim a bug is fixed simply because rerunning a test several times saw no error. Tests must explicitly exercise the triggering condition and verify the expected outcome.

## 13. Fixing Bugs in Asynchronous Systems

With callbacks, message queues, or background tasks, reproduction tests must control completion order and timing.

For example, if an older response overwrites a newer result:

1. Create two requests A and B.
2. Complete B first.
3. Verify state shows B's result.
4. Complete A afterward.
5. Verify state still shows B's result.

Use uncompleted `CompletableFuture` instances or fake gateways so the test actively invokes completion in the desired order. Avoid `Thread.sleep`, as sleep durations cannot deterministically guarantee callback ordering.

For message consumers, tests can deliver the same event ID twice and verify the business effect happens only once. If real transactions, broker acknowledgements, or redeliveries need checking, add infrastructure-layer integration tests.

## 14. Checking Side Effects and Post-Error State

A fix can make the primary test pass while still leaving behind bad data or side effects. When testing failure behavior, check relevant postconditions:

- Does aggregate state remain unchanged when a command is rejected?
- Does the database roll back partial records?
- Were events emitted or emails sent before validation failed?
- Do retries create duplicate records or transactions?
- Was a cache updated with invalid data?
- Were resources such as files, streams, locks, or connections closed?

You do not need to check every side effect in a single test. Split by contract so each test protects one clear group of postconditions.

If an external operation cannot be rolled back—such as an email already sent or a payment gateway call—idempotency or compensation workflows are needed. Regression tests should verify that protection mechanism itself.

## 15. Keeping Tests Independent of Implementation Details

A reproduction test should be specific enough to prove the bug without locking down non-contract details. Prefer asserting:

- Return values.
- Observable state.
- Persisted data.
- External events or calls belonging to the contract.
- Stable error codes or messages that callers depend on.

Avoid asserting:

- How many times a private method was called.
- Order of internal helpers that does not affect results.
- Variable names or internal collection types.
- Engine-specific database error strings if not part of the public API.
- One concrete implementation when multiple equivalent ones exist.

If the bug itself is interaction order—for instance, never charging payment before inventory confirms stock—verifying that order is part of the contract and should be tested. What matters is protecting essential behavior, not every internal step.

## 16. Running the Right Test Suite After the Fix

Once the reproduction test passes, do not stop there. Run tests that could be affected:

1. The new test reproducing the bug.
2. Tests of the related class or module.
3. Tests for adjacent edge cases.
4. Integration tests if the fix touches database, broker, or API boundaries.
5. The full suite appropriate for the change scope.

If other tests fail, classify the cause before editing further. The fix may have exposed a wrong assumption in an old test or altered valid behavior. Never delete or relax assertions just to turn the suite green without verifying expected behavior.

When the test suite is large, run the relevant group first for quick feedback, then run wider suites per project workflow. Record the command run and results so reviewers can verify.

## 17. Example: Regression Test for Pagination Missing the Last Page

Suppose a pagination API uses offset and limit. A ticket reports that when total items are not divisible by page size (or edge cases around divisibility), the last page is returned incomplete or missing. A buggy implementation might compute page count using integer division:

~~~java
int pageCount = totalItems / pageSize;
~~~

With 20 items and `pageSize` 10, division yields 2. That looks fine when counting from 1, yet with 21 items the result is still 2 instead of 3. You need a test for the remainder case:

~~~java
@Test
void includesPartialLastPage() {
    int totalItems = 21;
    int pageSize = 10;

    int pageCount = Pagination.pageCount(totalItems, pageSize);

    assertEquals(3, pageCount);
}
~~~

The test is red on the old implementation. A fix can use ceiling division:

~~~java
static int pageCount(int totalItems, int pageSize) {
    if (totalItems < 0) {
        throw new IllegalArgumentException("totalItems must be non-negative");
    }
    if (pageSize <= 0) {
        throw new IllegalArgumentException("pageSize must be positive");
    }

    return (totalItems + pageSize - 1) / pageSize;
}
~~~

Add tests for 0 items, exact multiples, counts smaller than `pageSize`, and invalid `pageSize`. For integers near the type limit, `totalItems + pageSize - 1` risks overflow; you can use an overflow-safe formula:

~~~java
static int pageCount(int totalItems, int pageSize) {
    if (totalItems < 0 || pageSize <= 0) {
        throw new IllegalArgumentException();
    }

    return totalItems == 0
        ? 0
        : 1 + (totalItems - 1) / pageSize;
}
~~~

This example shows how a reproduction test not only protects the reported input but also helps uncover adjacent boundary cases.

## 18. Writing Commits and Change Descriptions So Reviewers Understand

A bug-fix change should explain:

- Symptom or bug-triggering condition.
- What the new test reproduces.
- Root cause.
- How the fix alters behavior.
- Which tests ran and their results.

Example commit message:

~~~text
Fix inventory reservation for non-positive quantities

Reject zero and negative reservation quantities before changing
available stock. Add regression tests for invalid quantities and
preserve the existing insufficient-stock behavior.
~~~

If the project uses a pull request template, fill out the description per team standards. You do not need to narrate the entire debugging journey; focus on evidence that helps reviewers evaluate the fix.

## 19. Common Mistakes

**Fixing code before writing the test.** The test may accidentally describe the new implementation instead of proving the old bug. Write and run the reproduction test on the pre-fix version.

**Accepting any failure reason as Red.** Compile errors, broken fixtures, or an unstarted database do not prove the bug. Verify the test fails because expected and actual differ.

**Writing overly broad tests.** Long end-to-end tests can be hard to diagnose. Pick the lowest layer that can prove the violated contract.

**Checking only the exception.** Code can mutate state before throwing. Check relevant postconditions as well.

**Using sensitive production data.** Fixtures can leak information. Build synthetic data preserving necessary technical characteristics.

**Fixing multiple issues at once.** Reviewers struggle to tell which test protects which change. Focus on the confirmed cause and separate independent refactorings when possible.

**Deleting the test after the bug is fixed.** The bug can return unnoticed. Keep regression tests in the suite.

**Adding retries to mask flaky tests.** Retries can hide failures temporarily without fixing races or shared state. Find the bug trigger and synchronize tests properly.

**Running only the new test.** The fix might break adjacent behavior. Run related tests and an appropriate suite.

**Changing expected values to turn tests green.** If expected is not grounded in the business contract, the test stops protecting against the bug. Verify requirements with an authoritative source before altering assertions.

## 20. End-to-End Bug-Fixing TDD Workflow

You can apply the following cycle for every bug:

1. **Clarify the report.** Record version, environment, inputs, reproduction steps, actual, and expected.
2. **Confirm the bug on current code.** Use manual steps or a controlled diagnostic test.
3. **Select the test layer.** Unit, component, integration, contract, or end-to-end matching the failing boundary.
4. **Write a minimal reproduction case.** Keep just the data and actions needed to expose the bug.
5. **Run the test and verify Red.** The test must compile, reach the assertion, and fail due to the wrong behavior.
6. **Investigate the root cause.** Trace data, conditions, ordering, and side effects.
7. **Apply the minimal fix.** Edit the component owning the invariant and preserve valid behavior.
8. **Rerun the new test.** Verify Green.
9. **Run adjacent and regression tests.** Check boundaries, state, and relevant integrations.
10. **Refactor with control.** Improve structure only when valuable and rerun tests after each step.
11. **Keep the test in the suite.** Name it clearly, independent of external data or execution order.
12. **Report evidence.** State root cause, change, and checks executed.

~~~mermaid
flowchart TD
    A["Bug report"] --> B["Clarify conditions and expected"]
    B --> C["Reproduce on current code"]
    C --> D["Write minimal regression test"]
    D --> E["Run test: Red for the right bug"]
    E --> F["Investigate root cause"]
    F --> G["Apply minimal code fix"]
    G --> H["Run test: Green"]
    H --> I["Run adjacent and integration tests"]
    I --> J["Refactor when needed"]
    J --> K["Rerun and keep regression test"]
    K --> L["Record evidence for reviewer"]
~~~

## 21. Reproduction Case and Bug-Fix Checklist

Before completing a fix, check:

- [ ] Bug report has clear version, environment, and conditions.
- [ ] Actual and expected have been verified.
- [ ] Sensitive data was replaced with synthetic fixtures.
- [ ] Test was written against pre-fix code.
- [ ] Test failed because the assertion caught the wrong behavior.
- [ ] Test runs repeatably and stably.
- [ ] Test layer fits the failing boundary.
- [ ] Reproduction case is small without dropping critical conditions.
- [ ] Root cause has been identified.
- [ ] Fix sits in the component owning the rule.
- [ ] Test verifies both return value/outcome and relevant postconditions.
- [ ] Adjacent edge cases are protected.
- [ ] New test passes after the fix.
- [ ] Related tests and needed integration tests all pass.
- [ ] Regression test is retained in the suite.
- [ ] No retries or resets were added just to hide flakiness.
- [ ] Changes and evidence are clearly described for reviewers.

Fixing bugs with TDD begins with an explainable failing reproduction case. Turn the report into concrete inputs and expected values, run the test on the buggy code, and only edit code once you confirm Red comes from the behavior to fix. After Green, verify adjacent cases, keep the regression test, and refactor under control. This turns every resolved bug into a rule permanently protected in the test suite.
