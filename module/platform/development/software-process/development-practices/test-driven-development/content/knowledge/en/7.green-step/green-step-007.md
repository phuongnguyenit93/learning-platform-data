# Running Related Tests and Handling Regressions

In the Green step of Test-Driven Development (TDD), developers write the minimal amount of code to turn the new test green. However, a single new test passing is not enough to prove a change is safe. Newly modified code can affect old behaviors in the same class, dependent components, or related business flows.

Therefore, after the new test passes, it is necessary to re-run related tests and resolve any regressions discovered. A regression is a bug that appears when a change breaks behavior that previously worked. The existing test suite serves as a memory of confirmed behaviors; re-running it helps catch unintended side effects before moving to Refactor or integrating the change.

## 1. Why Run Related Tests After Reaching Green?

A change often impacts more behaviors than just the new case under development. For example, when adding a 10% discount calculation, a developer might accidentally break the 0% discount case, the 100% discount case, or negative amount handling.

The new test only confirms the newly added rule. Old tests confirm behaviors the system already supported. Running both groups answers two questions:

- Does the new feature satisfy the requirement?
- Do previously confirmed behaviors still work?

If only the new test is run, a change may be considered complete even though an existing flow is broken. If the entire test suite is run after every small change without an appropriate order, feedback can be slow and root causes harder to pinpoint. Expand the test run scope incrementally.

## 2. Running Tests from Narrow to Broad Scope

A practical sequence that balances feedback speed and coverage is:

1. **Run the new test:** confirm the test is discovered by JUnit and transitions to passing after implementation.
2. **Run tests in the same class:** check adjacent behaviors of the modified component.
3. **Run the test group of related components or modules:** detect impacts on callers, repositories, adapters, or services using that component.
4. **Run appropriate integration tests:** verify boundaries such as databases, message brokers, or APIs are connected properly.
5. **Run the broader test suite in CI:** verify the change in the context of the integrated application and modules.

Not every change requires running every kind of test on every loop. Determine scope based on affected components and change risk. A pure change inside a calculation function may need unit tests and the module's test group; a change to how data is persisted needs database integration tests as well.

| Scope | Purpose | When to run |
|---|---|---|
| New test | Confirm newly added or fixed behavior | Immediately after writing code |
| Same class | Detect impacts on neighboring behaviors | After every change in the class |
| Component/module | Check callers and close dependencies | When changing APIs, logic, or shared state |
| Integration | Verify interactions across real boundaries | When changing persistence, configuration, or adapters |
| Broad suite/CI | Check system-wide impact | Before merging or releasing per team workflow |

If tests can be categorized using JUnit `@Tag`, the team can separately run unit, integration, or slow test groups according to build configuration. Tagging must be consistent and configured in the project; do not assume a specific tag or command when the project has not defined one.

## 3. Example: New Test Passes While Old Test Detects a Regression

Suppose `DiscountCalculator` already has a rule preserving the amount when the discount rate is 0. The team adds percentage-based discount behavior.

JUnit 5 tests can describe both the new and existing behaviors:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Test
    void keepsAmountWhenDiscountIsZero() {
        assertEquals(1000, calculator.apply(1000, 0));
    }

    @Test
    void appliesTenPercentDiscount() {
        assertEquals(900, calculator.apply(1000, 10));
    }

    @Test
    void removesFullAmountWhenDiscountIsOneHundredPercent() {
        assertEquals(0, calculator.apply(1000, 100));
    }
}
```

A simple implementation could be:

```java
class DiscountCalculator {
    int apply(int amount, int percent) {
        if (amount < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("Invalid discount input");
        }

        return amount - amount * percent / 100;
    }
}
```

If a developer mistakenly returns `amount * percent / 100`, the 10% discount test receives `100` instead of `900`, while the 0% test might fail or behave inconsistently depending on the formula error. Conversely, if a formula mistake alters the 0% case, the old test catches the bug. Thus, new and old tests supply evidence for different parts of the contract.

Values in the example use integers to focus on regression testing. For real monetary business logic, storage units, rounding rules, and appropriate numeric types must be defined before writing assertions.

## 4. Reading Failure Output and Classifying Root Causes

When a test fails, do not rush to edit the assertion line or modify code by guesswork. First, read the information JUnit provides:

- Name of the failing test class and method.
- Which assertion was not satisfied.
- Expected and actual values, if applicable.
- Stack trace and line of code where the error occurred.
- Whether the test fails consistently or only in certain runs.

Then classify the failure. Common categories include:

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| Expected differs from actual | New logic altered old behavior | Inspect formula, conditions, and input data |
| Unexpected exception thrown | Control flow or null/boundary condition changed | Read stack trace and check error contract |
| Test not found or fails to compile | Configuration, imports, test naming, or API signature | Confirm test is discovered and compiles properly |
| Test only fails when run with a group | Shared state or order dependency | Run in isolation; inspect fixtures and cleanup |
| Test is intermittently green and red | Timing, network, concurrency, or unstable data | Find source of nondeterminism and isolate dependencies |
| Integration test fails | Configuration, schema, contract, or adapter | Check logs and integration boundaries |

Not every failure appearing after a commit is a regression caused by code changes. The test environment may be unavailable, data may be shared, or an external service may be disrupted. Evidence is required before drawing a conclusion.

## 5. Regression Investigation Process

When an existing test fails after a change, handle it in this order:

1. **Preserve evidence:** record the test, expected, actual, stack trace, and related commit or change.
2. **Reproduce the failure:** run the failing test individually to see if the error occurs consistently.
3. **Re-run with the group:** determine whether the error occurs only in isolation or only when run alongside other tests.
4. **Narrow down the change:** inspect lines of code, conditions, APIs, or dependencies that changed recently.
5. **Create a minimal scenario:** reduce input data and execution steps to the minimum needed to reproduce the bug.
6. **Confirm the contract:** verify whether the expected behavior is still accurate under current requirements.
7. **Fix the root cause:** adjust code, fixture, configuration, or test depending on the confirmed cause.
8. **Re-run tests:** run the reproduction test, related tests, and a broader scope as needed.

Re-running an individual test is a diagnostic step, not a fix. If a flaky test happens to turn green on a subsequent run, the instability cause remains and can reappear in CI.

## 6. Deciding Whether to Fix Code or Fix Tests

When an old test fails, determine whether the contract changed or the code just broke old behavior.

**Fix production code** when the requirement remains unchanged but actual results no longer meet the requirement. For example, the 0% discount rule must still preserve the amount, yet the new algorithm returns 0.

**Fix the test** when the requirement was intentionally changed and the old test asserts behavior that is no longer true. In that case, update the specification or corresponding business decision, then write assertions reflecting the new contract. Do not edit a test simply because it is failing or blocking feature completion.

**Fix the test fixture or configuration** when the test depends on shared data, environment, or improperly prepared resources. Ensure changing the fixture does not mask a real bug in production code.

Do not delete, skip, or disable a regression test just to make the pipeline green. If a test is outdated, confirm the reason, update the test appropriately, and record the contract change decision.

## 7. Using Test Lists and Test Doubles to Isolate Faults

The test list helps identify which behaviors are affected. When a test fails, cross-reference it against listed variants:

- Does the failure happen on valid inputs, boundary values, or invalid data?
- Does the failure involve a specific initial state or state transition?
- Which dependency returned a different result than expected?
- Did an unexpected side effect occur, or was an expected side effect missing?

For unit tests, test doubles can fix dependency responses to reproduce a specific branch. For instance, a payment gateway stub can always return a rejection to test that the system does not confirm an order when payment fails. Once logic is isolated, integration tests must verify that the real adapter converts responses from the payment gateway properly.

Do not replace every dependency with a mock in every test. Some bugs only surface when real components interact, such as wrong data mapping or uncommitted transactions. Choose test doubles for isolation and use integration tests for boundary contracts.

## 8. Handling Flaky Tests and Environment Dependencies

A flaky test gives inconsistent results even when code and conditions appear unchanged. Common sources include:

- Using real system clock or depending on time zones.
- Sharing database records that other tests can modify.
- Waiting for fixed durations instead of waiting for a deterministic condition.
- Making uncontrolled network or external service calls.
- Running in parallel while sharing files, network ports, accounts, or state variables.
- Failing to clean up resources after a test fails.

Remediation approaches:

1. Make input data and time controllable, such as injecting a fixed `Clock`.
2. Allocate dedicated data and resources per test or per run.
3. Use lifecycle callbacks, `@TempDir`, and `try-with-resources` to manage resources.
4. Replace external dependencies with stubs/fakes when testing unit logic.
5. For concurrency tests, verify synchronization mechanisms and completion conditions instead of relying on arbitrary `Thread.sleep`.
6. Re-run tests multiple times and in parallel mode to confirm the root cause is eliminated.

If a test must temporarily be marked unstable for investigation, clearly document the reason, owner, and remediation plan per team workflow. Temporarily excluding it from a CI group does not count as a fix and should not lose traceability.

## 9. When to Add a New Regression Test?

If investigation reveals a bug that no existing test caught, add a test describing the exact scenario causing the bug. For bugs reproducible at the unit level, write the test before fixing the code:

1. Create minimal data to reproduce the bug.
2. Write an assertion for the correct behavior per the contract.
3. Run the test and confirm it fails on the buggy code.
4. Fix the code so the test turns green.
5. Re-run old and related tests to confirm no new bugs are introduced.
6. Keep the test in the test suite to protect the behavior going forward.

If the bug only occurs when multiple components collaborate, write an integration test at the exact boundary. Do not try to simulate the entire system in a unit test if that fails to reproduce the root cause.

## 10. Integrating Test Execution into the CI Workflow

Continuous Integration (CI) automatically runs tests on commits or pull requests. A pipeline can be divided into stages:

```text
Commit / Pull request
        |
        v
Compile and static checks
        |
        v
Unit tests
        |
        v
Integration tests
        |
        v
Appropriate end-to-end tests
        |
        v
Aggregate results and report
```

If a stage fails, the pipeline needs to surface the test, logs, and sufficient details for developers to identify the cause. Team workflows typically require resolving failures before merging code into the main branch.

Do not look solely at the green/red status of the pipeline. Inspect the report to see which tests ran, which were skipped, which were not discovered, and whether any were flaky. A green pipeline that inadvertently skipped critical test groups does not provide complete evidence.

## 11. Checklist Before Completing the Green Step

| Question | Passing criteria |
|---|---|
| Did the new test pass? | Discovered by JUnit and assertion passes |
| Were tests in the same class re-run? | Neighboring behaviors remain accurate |
| Was the scope of related components checked? | Callers and close dependencies are unaffected |
| Were necessary integration tests run? | Data or service boundaries are verified |
| Were all failures classified? | Known whether production, test, fixture, or environment bug |
| Was the regression fixed at the root cause? | Both reproduction test and old tests are green |
| Is there a new test for the newly found bug? | Bug can be caught again in the future |
| Did CI run the right test groups? | No important tests skipped or failures masked |

A complete Green step must prove that code satisfies the new test and preserves existing related behaviors. Running tests in expanding scopes, reading failures carefully, and fixing the right root cause helps teams maintain fast feedback while protecting the system against subsequent changes. Once all related tests are green, you can move to Refactor with stronger evidence that the change is safe.
