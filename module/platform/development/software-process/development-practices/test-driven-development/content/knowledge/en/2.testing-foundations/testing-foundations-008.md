# Distinguishing Program Bugs, Test Defects, and Environment Issues

In Test-Driven Development (TDD), a failing test is a signal to investigate. It does not automatically prove that the production code has a bug. The cause may lie in the program under test, in the test itself, or in the test execution environment. Properly distinguishing these three categories helps teams fix the right thing, preserve the meaning of the test suite, and maintain fast feedback in the Red–Green–Refactor cycle.

The key is identifying the **root cause** of the failure. An `expected ... but was ...` message might stem from faulty production logic, yet it could also come from a wrong expected value in the test or improperly prepared input data. A connection error might mean test infrastructure is not ready, though if the behavior under test is handling lost connections, then that is a program scenario to verify. Always cross-check evidence against the behavioral contract the test protects.

## Learning Objectives

After this lesson, you will be able to:

- Recognize signs of bugs in production code, defects in test code, and environment issues.
- Read JUnit results, assertion messages, and stack traces to locate where a failure begins.
- Verify test data, expectations, and test doubles before concluding the program is wrong.
- Distinguish a meaningful Red run in TDD from compilation, configuration, or test initialization errors.
- Investigate flaky tests and confirm fixes by rerunning the appropriate scope.

## 1. Three Common Root Cause Categories

A test verifies the contract between inputs, conditions, and outcomes. Run results depend on three parts: production code executing behavior, test code setting up the scenario and asserting outcomes, and the environment providing tools and resources to run. Classify failures by where the root cause resides:

| Category | Root cause | Typical example | Investigation direction |
|---|---|---|---|
| Program bug (code under test) | Production code fails to fulfill the contract | Using `>` instead of `>=` at the free-shipping threshold | Check requirements, actual data, and processing branches in production code |
| Test defect | Test sets up the scenario wrongly or asserts the wrong outcome | Using an unsuitable comparison for `BigDecimal`, or shared data being mutated | Inspect arrange, expected values, assertions, fixtures, and test doubles |
| Environment/setup issue | Tools or external resources fail to meet execution preconditions | Test database not started, missing environment variable, wrong JDK version | Check configuration, versions, services, and permissions |

These three categories can interact. A different environment can expose a concurrency bug in production code; a test double violating a contract can mask a production bug; a test relying on default time zones can fail on another machine. Never conclude based solely on an exception type or the fact that a failure appears only in CI. Look for evidence showing which component broke a precondition.

## 2. Recognizing Bugs in the Program

A program bug occurs when the test is set up properly, expectations accurately reflect requirements, and the environment meets execution preconditions, yet production code still returns the wrong result or produces the wrong side effect.

Suppose the shipping fee rule specifies:

- Order subtotal under 500,000 VND: fee is 30,000 VND.
- Order subtotal of 500,000 VND or more: free shipping.

JUnit 5 test for the exact threshold value:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void waivesFeeAtFreeShippingThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        BigDecimal actual = calculator.calculate(new BigDecimal("500000"));

        assertEquals(0, actual.compareTo(BigDecimal.ZERO));
    }
}
```

Suppose production code uses the condition:

```java
if (subtotal.compareTo(FREE_SHIPPING_THRESHOLD) > 0) {
    return BigDecimal.ZERO;
}
return STANDARD_FEE;
```

The result at exactly 500,000 VND is 30,000 VND. Because the requirement clearly specifies "or more," the test above has accurate data and expectations; the bug lies in the program's comparison operator. Fix the code to `>=` and rerun the test to verify.

Other common signs of program bugs include:

- Wrong output at a boundary value even though normal cases pass.
- Object state transitions incorrectly after a valid operation.
- An external side effect is skipped or sent with wrong data.
- The program fails to handle invalid input per the contract.
- A bug surfaces only under concurrent requests, long runs, or specific dependency responses.

When suspecting a program bug, trace data from input to output: which value arrived, which condition executed, which branch was chosen, and what result was returned. Use a debugger or targeted logging if needed, while preserving the failing input for reproduction. A good fix brings behavior in line with the contract and keeps it protected by tests.

## 3. Recognizing Defects in the Test Itself

Tests are code too and can contain bugs. A test may prepare wrong data, misunderstand requirements, use unsuitable assertions, misconfigure mocks, or depend on execution order. In such cases, the program may be behaving correctly while the test still fails.

### Unsuitable Expectations or Assertions

`BigDecimal.equals` compares both value and scale. If the contract only cares about numeric amount, `0`, `0.0`, and `0.00` represent the same numeric value yet are unequal under `equals`:

```java
BigDecimal expected = BigDecimal.ZERO;
BigDecimal actual = new BigDecimal("0.00");

// This assertion fails because the scales differ.
assertEquals(expected, actual);
```

In this example, if system conventions require only a monetary value equal to 0, the assertion should compare numerically:

```java
assertEquals(0, actual.compareTo(BigDecimal.ZERO));
```

If the contract mandates a specific scale—for instance, all monetary amounts must have exactly two decimal places—then scale is part of the behavior and the original test may be right. Clarify the requirement before changing assertions; never relax a comparison automatically just to turn a test green.

Other test defects can occur when:

- Expected values are miscalculated or copied from the implementation under test, leaving the test without an independent baseline.
- Prepared data fails to satisfy scenario preconditions, e.g., testing "logged-in user" while forgetting to create a session.
- Assertions check the wrong object or read state before an operation completes.
- A mock or stub returns data violating the dependency's contract.
- The test verifies volatile internal details instead of outcomes meaningful to callers.
- A shared fixture is mutated by one test, making another test order-dependent.

### Re-examining Arrange–Act–Assert

When a test fails, read its three sections in order:

1. **Arrange:** do objects, inputs, initial state, and test doubles match the scenario under test?
2. **Act:** does the test invoke the right operation on the right object? Is any asynchronous operation still unfinished?
3. **Assert:** do expected outcomes derive from requirements? Does the assertion compare the right data type at the right time?

For instance, if testing a paid order fails because a fake repository did not persist the update, first verify the service was wired with the right repository and that the fake simulates save semantics per contract. Simply changing the assertion to accept the stale state would mask a problem in either the test or the program.

## 4. Recognizing Environment Issues

Environment issues occur when a test cannot execute under required conditions because tools, configuration, or external resources are unavailable or incompatible. Common culprits include:

- JDK or runtime version differing from project requirements.
- Incompatible JUnit, build plugin, or library versions.
- Missing environment variables, config files, certificates, or permissions.
- Database, mock server, container, or network port not yet ready.
- External test data not yet seeded or left in an unexpected state.
- Locale, time zone, system clock, or OS differing from runtime assumptions.

For example, an integration test opens a database connection in `@BeforeEach`:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import org.junit.jupiter.api.BeforeEach;

class OrderRepositoryIntegrationTest {
    private Connection connection;

    @BeforeEach
    void connectToTestDatabase() throws SQLException {
        String url = System.getenv("TEST_DB_URL");
        connection = DriverManager.getConnection(url);
    }
}
```

If `TEST_DB_URL` is unconfigured or the test database is not running, the failure happens during setup. The test's assertions never execute. Check configuration and services per project instructions, then rerun. This outcome does not prove order persistence logic is broken.

However, do not label every failure that occurs only on CI as "environment." If production code relies on the machine's default time zone when requirements specify UTC timestamps, differing environments are exposing a design or implementation bug. If a test depends on execution order because of shared static state, that may be a defect in the test or production code. Distinguish which conditions belong to the contract from those that are merely operational requirements of the test suite.

## 5. Reading Run Output and Stack Traces

When JUnit or the build tool reports a failure, look past the red summary line. Identify the phase and the earliest location containing useful evidence:

| Symptom | What it indicates | What to check next |
|---|---|---|
| Compilation error before tests run | Production or test code fails to compile, or toolchain mismatch | Read compiler error, locate file and line; check JDK version if API/language-level error |
| No tests found or tests not discovered | Issue with runner config, naming/annotations, dependencies, or source sets | Inspect JUnit configuration, plugins, and test source locations |
| Error in `@BeforeEach` or `@BeforeAll` | Fixture or resource setup failed before the test body | Check setup, environment variables, data, and dependent services |
| `AssertionFailedError` at assertion line | Actual value differs from expected value | Verify requirements, actual, expected, and comparison logic |
| Exception thrown in test body or production code | An operation threw an error outside test expectations | Read exception type and first frame in project code; verify whether the exception was expected |
| Timeout or fails only in full suite | Possible concurrency, shared state, resource, or runtime issue | Run individually, repeat runs, and check cross-test interference |

Status names and presentation vary across JUnit, Gradle, Maven, and IDEs. A runner may group assertion failures and unexpected exceptions differently. Therefore, rely on stack traces and execution phases to locate causes rather than merely trusting "failure" versus "error" labels.

In a stack trace, find the first frame belonging to project code and read the frames above it to understand the call path. For assertion errors, the test line usually points to where the comparison failed; inspect both expected and actual values. For exceptions, check whether they originated in setup, the test body, or production code. The top frame is not always the root cause, yet it is a helpful starting point to trace execution flow.

## 6. A Systematic Investigation Workflow

When a test fails, follow these steps in order to avoid fixing the wrong component:

### Step 1: Capture Evidence

Record the test name, command executed, commit or code version, environment (JDK, OS, build profile), and all relevant error messages. If the failure happened on CI, save the job logs and corresponding run configuration. Never keep only a screenshot of the summary line.

### Step 2: Run the Failing Test in Isolation

Run just the single failing test with the required configuration. If it passes alone but fails in the full suite, investigate shared state, ordering, data, ports, or contended resources. If it still fails, analyze conditions inside that test.

### Step 3: Determine How Far the Test Got

- If the build failed to compile or the runner found no tests, inspect test source code, dependencies, and toolchain config.
- If `@BeforeEach` or `@BeforeAll` failed, check fixtures and external resources.
- If assertions ran, compare actual against expected and check expected against requirements.
- If an exception occurred, determine whether it was an expected outcome or an unexpected error.

### Step 4: Verify the Test Itself

Re-read the requirement or acceptance criteria. Inspect inputs, initial state, expected calculation, matchers, and test doubles. Whenever possible, compute expected results independently from production code. A test cannot serve as a baseline if it duplicates the exact algorithm under test to compute its expected output.

### Step 5: Verify the Environment

Compare JDK versions and dependencies against project configuration. Check environment variables, permissions, services, ports, files, and required data. For flaky issues, log timestamps, frequency, and execution conditions. Avoid arbitrarily changing machine settings before recording initial state.

### Step 6: Fix the Root Cause and Rerun

If the test and environment are valid, fix the production code. If the test is faulty, fix setup or assertions based on the contract. If the environment lacks preconditions, restore proper test configuration. Then rerun the individual test, related tests, and finally the appropriate project test suite.

The workflow can be summarized concisely as:

```text
Test fails
    |
    v
Did the test compile, get discovered, and initialize?
    | No                            | Yes
    v                               v
Inspect test code, runner,      Did the test execute the assertion
toolchain, and environment      or target operation?
                                    |
                                    v
                         Verify expected values and test data
                                    |
                         +----------+----------+
                         |                     |
                    Test wrong?           Test right?
                         |                     |
                         v                     v
                     Fix test          Check production code
                                           or dependencies
```

## 7. Handling Flaky Tests

A flaky test is a test whose outcome changes across runs given the same code and inputs. This describes a symptom rather than a separate root-cause category. The root cause can still lie in the program, the test, or the environment:

| Manifestation | Possible cause | How to check |
|---|---|---|
| Fails only when running the full suite | Tests share data, static state, or execution order | Run alone, change order, inspect fixtures and cleanup |
| Occasional timeouts | Race condition, improper waiting, machine load, or slow service | Inspect synchronization, wait conditions, and timing logs |
| Different results across time zones | Code or test relies on default time zone | Use fixed timestamps and explicit time zones |
| Different results with external data | Test depends on unstable APIs, network, or live data | Use controlled test data; dedicate separate integration tests for real dependencies |
| Fails when run in parallel | Conflicting shared resource names, ports, or files | Isolate resources per test and verify parallel safety |

Avoid adding long waits or retrying multiple times solely to mask instability. If a test must wait for an asynchronous event, wait on a condition with a timeout rather than assuming a fixed sleep interval. If time data is needed, pass a `Clock` or controllable time source. If using a database, create isolated data and clean up predictably.

When a test fails intermittently, rerun it repeatedly with the same inputs and record conditions on every run. If it can be reproduced only by running after another test, check for state leakage. If the failure disappears when run alone, that is a clue about inter-test interaction, not a reason to ignore the bug.

## 8. Keeping the Red–Green–Refactor Loop Meaningful

In TDD, the Red step aims to prove a behavior is unimplemented or broken. A red run is meaningful only when:

- Test code compiles and the runner actually executes the intended test.
- Required fixtures and environment are ready.
- The test fails because observable output does not satisfy the described behavior.
- Expectations derive from requirements, examples, or acceptance criteria.

If a test is red due to missing dependencies, wrong JDK configuration, or an error in `@BeforeEach`, that is not yet proof of missing business behavior. Fix execution conditions before continuing the TDD cycle. If a test is red due to a wrong assertion, fix the test based on requirements before using it to guide implementation.

In the Green step, implement minimal code to pass the test. In the Refactor step, improve structure and rerun the test suite to protect behavior. If a refactoring breaks a test, investigate using the same workflow: is the test still valid, did the environment change, or did the edit alter behavior? Never delete or relax a test just because it gets in the way of refactoring.

A fix is confirmed when the previously failing test passes because its root cause has been addressed, related tests continue passing, and results are reproducible in the project environment. If the root cause remains unidentified, document unknowns and collected evidence; never mark an issue resolved just because of a lucky passing run.

## 9. Checklist When a Test Fails

Before making edits, ask yourself:

- [ ] Have I saved the test name, command run, logs, and environment details?
- [ ] Did the test compile, get discovered, and reach the target section?
- [ ] Are setup and input data right for the scenario?
- [ ] Are expected values confirmed against requirements and computed independently from production code?
- [ ] Do assertions compare the right values, data types, and state?
- [ ] Do stubs, fakes, or mocks accurately simulate dependency contracts?
- [ ] Are the JDK, dependencies, environment variables, and test services ready?
- [ ] Does the test fail in isolation, or only alongside other tests or in parallel?
- [ ] Have I fixed the root cause and rerun related tests?

The habit of classifying evidence before editing helps teams avoid two common mistakes: altering production code to appease a faulty test, or altering tests to hide a genuine production bug. Once you know whether a failure belongs to the program, the test, or the environment, JUnit feedback becomes far more trustworthy and the Red–Green–Refactor cycle can guide code changes safely.
