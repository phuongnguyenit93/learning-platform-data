# Reading Failure Reports and Shortening the Feedback Loop

In Test-Driven Development (TDD), the quality of the feedback loop determines how effective the **Red–Green–Refactor** cycle is. After writing a test, developers need to know quickly where the test failed, why it failed, and what small change can make it pass. A clear failure report pinpoints the root cause; a streamlined test-execution workflow delivers that information while changes are still small.

Reading a test report is more than spotting the word `FAILED`. You must distinguish compilation errors, test initialization errors, wrong assertions, unexpected exceptions, timeouts, and environment errors. Each category requires a different investigation approach. After fixing the issue, re-run the targeted test, then expand to related tests to confirm no regressions were introduced.

## The Feedback Loop in TDD

A practical feedback loop consists of the following steps:

```mermaid
flowchart TD
    A[Write a small test] --> B[Run the test]
    B --> C{Result?}
    C -->|Fails as expected| D[Read report and confirm cause]
    C -->|Setup or compilation error| E[Fix environment or test suite]
    D --> F[Write minimal code to pass]
    E --> B
    F --> G[Re-run targeted test]
    G --> H{Passes?}
    H -->|No| D
    H -->|Yes| I[Refactor and re-run]
    I --> J[Run related test group]
    J --> A
```

At the **Red** step, a new test should fail because the desired behavior is missing or incorrect. If the run stops on a compilation error, no tests found, or inability to open a test connection, we have not yet verified behavior with a failing assertion. At the **Green** step, focus on making the targeted test pass with a small change. At the **Refactor** step, re-run tests to ensure observable behavior remains intact.

Feedback time is the interval from starting a change to receiving reliable enough information to decide the next step. If every small edit forces waiting on a slow end-to-end suite, developers tend to batch multiple changes before checking. When a failure occurs then, the investigation scope is larger and identifying the breaking change becomes harder. A fast, dependable unit test suite keeps iterations small.

## Reading the Structure of a Failure Report

A report from JUnit or a build tool typically provides the following key details:

| Information | What to Look For | Meaning |
|---|---|---|
| Test suite and test name | Class, method, or display name (`@DisplayName`). | Identifies the exact failing scenario. |
| Status | Failed, Error, Skipped, or Aborted. | Distinguishes assertion failures from exceptions, skips, or aborted runs. |
| Message | Expected/actual, assertion message, or exception. | Shows which condition failed or which operation threw an error. |
| Stack trace | Class names, method names, and line numbers. | Traces the execution path leading to the error. |
| Cause chain | `Caused by` sections and nested exceptions. | Finds the root cause behind an outer wrapper exception. |
| Duration | Time for each test and the overall task. | Spots slow tests or unusual duration spikes. |
| Environment | JDK, library versions, config, environment variables, and data. | Compares results between local machines and CI. |

### Distinguishing Failed, Error, Skipped, and Build Errors

- **Failed:** the test reached a check, but the outcome did not meet the expected condition, usually a failing assertion. This is typically the most direct signal for inspecting production behavior or the test oracle.
- **Error:** the test did not finish normally due to an unexpected exception, setup failure, extension error, or infrastructure issue. Read the exception type and cause chain before changing business logic.
- **Skipped/Disabled:** the test did not run, e.g., marked `@Disabled` or excluded by an execution condition. This status does not prove the behavior is working.
- **Aborted:** the test was aborted intentionally or due to environmental conditions, such as an unmet assumption. Check the abort reason to see if that outcome was expected.
- **Compilation or discovery error:** the compile task failed, JUnit could not find a test engine, or test methods were not discovered. No test result exists yet to evaluate behavior.

Displayed status labels can vary across IDEs, JUnit, and build tools. Read the detailed message and task log rather than jumping to conclusions from a red indicator or total failure count alone.

## Reading an Assertion Failure

Suppose the free-shipping test at the 500,000 VND threshold reports:

```text
ShippingFeeCalculatorTest > waivesFeeAtFreeShippingThreshold FAILED
org.opentest4j.AssertionFailedError:
expected: <0> but was: <30000>
    at ShippingFeeCalculatorTest.waivesFeeAtFreeShippingThreshold(
        ShippingFeeCalculatorTest.java:24)
```

Read the report in order:

1. Identify test `waivesFeeAtFreeShippingThreshold` in `ShippingFeeCalculatorTest` as the failing case.
2. `expected: <0>` is what the test expected; `was: <30000>` is the actual value returned.
3. Line `ShippingFeeCalculatorTest.java:24` points to the assertion to inspect first. Open the test to verify the input really is `500_000` and the expected outcome comes from the agreed business rule.
4. Trace the call into `ShippingFeeCalculator.calculate`. If the condition in code uses `subtotal > 500_000`, a value equal to the threshold still gets charged. The rule requires "500,000 VND or more," so the condition must include the threshold value.
5. Fix the condition, re-run the targeted test, and then run the tests around the threshold.

The key is checking both sides of the comparison. If expected is written incorrectly or no longer matches requirements, changing production code to go green makes the system follow the wrong rule. If expected is right, actual narrows down the behavior to fix.

With `assertEquals`, JUnit takes the expected value first and the actual value second:

```java
@Test
void waivesFeeAtFreeShippingThreshold() {
    int subtotal = 500_000;

    assertEquals(
            0,
            calculator.calculate(subtotal),
            "Orders meeting the threshold must receive free shipping"
    );
}
```

Assertion messages should explain the business rule or context. There is no need to repeat the method name or write verbose messages when expected, actual, and the test name are already clear.

## Reading Stack Traces and Finding the Root Cause

A stack trace lists active calls at the moment an exception occurred. When reading it, find the first frame belonging to relevant application or test code, then trace surrounding calls. Frames from JUnit, reflection, or Gradle are usually execution infrastructure; they show how the test was invoked, but are rarely the first place to fix.

Example:

```text
java.lang.IllegalStateException: Cannot create order
    at com.example.OrderService.place(OrderService.java:42)
    at com.example.OrderServiceTest.rejectsUnavailableStock(OrderServiceTest.java:31)
Caused by: java.net.ConnectException: Connection refused
    at com.example.StockHttpClient.getStock(StockHttpClient.java:67)
```

The outer exception is `IllegalStateException`, but the deeper cause is `ConnectException` when calling the inventory service. If this is a unit test of decision logic in `OrderService`, making a real HTTP call shows an uncontrolled dependency. You can inject a `StockGateway` into the service and pass a stub or fake in the test. If this is an integration test meant to verify real connectivity, check the test service, address, port, credentials, and startup state.

When multiple `Caused by` sections exist, read from the reported exception down to the deepest cause, but do not assume the deepest cause is always the bug to fix. For example, `FileNotFoundException` may result from a misconfigured path; the system root cause is environment configuration. Combine the stack trace with input data, logs, and test setup.

## Classifying the Failure Before Fixing

| Error Category | Common Symptoms | Investigation Direction |
|---|---|---|
| Production compilation | `Compilation failed`, type error, or missing symbol. | Check method signatures, imports, types, and recent changes. |
| Test compilation | Error in `src/test`, missing dependency, or mismatched test API version. | Check JUnit imports, test dependency config, and assertion signatures. |
| No tests discovered | Zero tests run, engine not loaded, or class name mismatch. | Check `@Test`, test engine, naming conventions, and runner config. |
| Setup or teardown | Error in `@BeforeEach`, `@BeforeAll`, `@AfterEach`, or extension. | Check fixtures, data, resources, and init/close ordering. |
| Assertion failure | Expected differs from actual or boolean condition is false. | Verify oracle, inputs, business branches, and state before assertion. |
| Unexpected exception | `NullPointerException`, `IllegalStateException`, or I/O exception. | Check the first relevant code frame and `Caused by` chain. |
| Timeout or hang | Test exceeds time limit, blocks on lock, or waits on I/O. | Check loops, deadlocks, sleeps, network timeouts, and shared resources. |
| Flaky test | Same code and data pass sometimes and fail other times. | Look for time dependencies, randomness, execution order, concurrency, or shared state. |
| Environment/integration | Fails only on CI or when calling real services. | Compare JDK, config, env vars, permissions, data, and service versions. |

Avoid changing multiple components at once before classifying the failure. A small, targeted change makes the next test run far more informative.

## Workflow for Investigating a Failed Run

1. **Record the specific case.** Note the test class and method name, inputs, message, stack trace, timestamp, and relevant environment.
2. **Run the failing test in isolation.** Use build tool or IDE filters to reduce noise. Verify whether the failure reproduces when run standalone.
3. **Read the assertion and relevant frames.** Compare expected with actual; find the first meaningful application or test line; read the cause chain if an exception occurred.
4. **Verify the oracle and data.** Cross-check expected against requirements or approved examples. Check that data has the right domain, units, and preconditions.
5. **Distinguish production bugs, test bugs, and environment issues.** If the test uses bad data or uninitialized dependencies, fix the test. If code violates an agreed rule, fix production code. If an external dependency is unavailable, fix configuration or test environment.
6. **Make the smallest possible change.** Avoid editing assertions, fixtures, and production code simultaneously without reason. Small changes validate whether your hypothesis is correct.
7. **Re-run in expanding scope.** Run the method or class first, then related unit tests, then integration tests or the full task based on impact scope.
8. **Document the outcome and cause.** If the bug can recur, add a regression test capturing the triggering condition. Do not write merely "fixed"; state the rule being protected.

If a test fails only when run alongside other tests, check shared state such as `static` variables, mutable singletons, shared directories, fixed network ports, or uncleaned database records. A single test passing alone does not prove it is order-independent.

## Running Targeted Tests for Fast Feedback

During TDD, run the smallest test that answers your current question. Once the targeted test passes, widen the scope to catch interactions and regressions.

### Gradle and JUnit 5

With Gradle Wrapper on Windows PowerShell, you can run a single test class:

```powershell
.\gradlew.bat test --tests "com.example.ShippingFeeCalculatorTest"
```

Or filter down to a single method:

```powershell
.\gradlew.bat test --tests "com.example.ShippingFeeCalculatorTest.waivesFeeAtFreeShippingThreshold"
```

When more task logs are needed:

```powershell
.\gradlew.bat test --tests "com.example.ShippingFeeCalculatorTest" --info
```

Gradle typically generates HTML reports at `build/reports/tests/test/index.html` and XML results at `build/test-results/test/`. The HTML report is handy for viewing classes, methods, durations, and stack traces; XML is useful for CI or result aggregators. Paths may vary if the project customizes the `Test` task or build directory.

### Maven and JUnit 5

With Maven Wrapper, you can run a class or method via Surefire:

```powershell
.\mvnw.cmd -Dtest=ShippingFeeCalculatorTest test
```

```powershell
.\mvnw.cmd "-Dtest=ShippingFeeCalculatorTest#waivesFeeAtFreeShippingThreshold" test
```

Surefire reports typically reside in `target/surefire-reports/`. If the project uses different plugin configurations or modules, check the corresponding test task/goal in the build configuration to find the exact command and report location.

Package and class names in commands are examples; replace them with your project's actual names. Filters cut execution time and keep logs focused on the case under investigation. After fixing, always re-run related tests and a broader test suite suitable for the change.

## Ways to Shorten Feedback Time

### Choose the Right Test Level

Unit tests should verify a component's rules with controlled dependencies. There is no need to boot the full application or call Internet services to verify a simple calculation. Use stubs or fakes for external dependencies in unit tests; reserve integration tests for verifying adapters, queries, configuration, and cross-component contracts.

A well-balanced test structure typically has many fast unit tests, a moderate number of integration tests, and a small set of end-to-end tests for critical business flows. This is an organizational guideline, not a rigid ratio for every project.

### Reduce Unnecessary Setup Work

- Create minimal fixtures containing only data needed for the scenario under test.
- Avoid re-initializing the entire application context if the test only needs a single business class.
- Use in-memory data for unit tests when the goal is not verifying the database.
- Create files, containers, or external resources only when the behavior under test genuinely depends on them.
- Clean up resources after tests so the next run starts from a deterministic state.

Do not share a mutable fixture across multiple tests merely to save initialization time. Small savings can cost you order-dependent, hard-to-reproduce failures. Share immutable data or safe setup only when tests are demonstrably independent.

### Eliminate Causes of Slow or Flaky Tests

`Thread.sleep` makes tests both slow and flaky because wait times do not guarantee an event has completed. For asynchronous processing, wait on a bounded condition or use appropriate synchronization tools. For date/time-dependent logic, pass a controllable `Clock` instead of reading the system clock directly. For random data, fix a seed when reproducibility is needed and log the seed in failure messages.

Avoid real network calls in unit tests. For integration tests, use test services with clear configuration, reasonable timeouts, and dedicated data per run. If an external service can experience outages, reports must distinguish external dependency failures from business rule bugs.

### Run in Parallel Under Control

Parallel execution can cut total run time, but it is safe only when tests are independent in state and resources. Before enabling parallelism, check whether tests share filenames, ports, database records, global variables, or test accounts. Give each test its own resources or synchronize at the necessary boundaries.

If sequential execution passes while parallel execution fails, that is a signal to investigate resource contention or shared state. Do not disable parallel execution just to hide the bug if CI still runs tests in parallel.

### Leverage Incremental Builds and Filters

During development, use class/method filters for quick checks. Let the build tool leverage incremental compilation and caching when inputs have not changed. When suspecting stale build state or needing a completely fresh run, use the tool's re-run option; understand the time cost before applying it across the whole project.

Do not run a full clean build after every tiny edit when your current question concerns a single method. Conversely, do not stop at targeted tests when changes span multiple classes or integration boundaries.

### Separate Fast and Slow Suites

Tests can be grouped by source sets, tasks, tags, or build tool configuration. For example, the team can run unit tests on every development cycle and pull request, while integration or end-to-end tests run in an appropriate CI stage. Suite separation must be documented in the workflow so critical tests are not overlooked.

Never tag a test as slow or exclude it from CI simply because it fails often. First determine what it tests, whether setup time can be reduced, or whether dependencies can be stabilized.

## When Tests Fail Only on CI

If a test passes locally but fails on CI, compare differences that can affect outcomes:

- JDK version, operating system, locale, and timezone.
- Dependency versions, build plugins, and test engine configuration.
- Environment variables, secrets, permissions, and test service endpoints.
- Test execution order or level of parallelism.
- Files, temporary directories, network ports, and shared data.
- CPU/memory resources and runner time limits.

Inspect the report artifacts from that exact CI run, including XML files, logs, and stack traces. If reproducible locally with the same JDK version and config, run the failing test alone first. If it occurs only under load or parallel runs, retain parallelism and resource details for investigation. Do not edit expected values or bump timeouts wholesale just to turn CI green without finding the root cause.

## Using JUnit to Make Reports Easier to Read

Test names should describe the condition and outcome. `@DisplayName` can provide a readable sentence in reports while method names follow project naming conventions:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    @DisplayName("Waives shipping fee when subtotal reaches threshold")
    void waivesFeeAtFreeShippingThreshold() {
        assertEquals(
                0,
                new ShippingFeeCalculator().calculate(500_000),
                "Orders meeting the threshold must receive free shipping"
        );
    }
}
```

With multiple independent conditions in the same scenario, `assertAll` reveals multiple failing assertions in a single run:

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void calculatesOrderSummary() {
    OrderSummary summary = service.summarize(sampleOrder());

    assertAll(
            () -> assertEquals(3, summary.itemCount()),
            () -> assertEquals(150_000, summary.subtotal()),
            () -> assertEquals(0, summary.shippingFee())
    );
}
```

Group assertions only when they describe parts of one overall result and can be evaluated independently. If one assertion depends on a precondition verified by a prior assertion, split them into separate tests or checks to avoid continuing on invalid data.

## Practices That Make the Feedback Loop Unreliable

- **Changing expected just to make the test pass:** cross-check against requirements or a verified oracle first. Expected changes when the contract changes, not merely because actual differs.
- **Adding `sleep` or raising timeouts arbitrarily:** investigate synchronization, deadlocks, load, or external dependencies; set timeouts according to the real contract.
- **Re-running repeatedly until green:** if one run passes and another fails under the same conditions, investigate the flaky test. Retries hide bugs and make CI reports confusing.
- **Running the entire suite for every edit:** use filters in short loops, while still running related groups and broader checks before completing a change.
- **Mocking every call:** tests may end up verifying interaction details while missing real behavior. Keep integration tests at boundaries that need verification.
- **Skipping failing tests because they are hard to reproduce:** preserve logs, data, seeds, versions, and run conditions; create a regression test once the root cause is found.
- **Editing multiple layers at once:** small changes guided by specific hypotheses make the next run's output easier to interpret.

## Checklist Before Completing a TDD Cycle

- [ ] I know the exact test class and method that ran.
- [ ] I have read the status, assertion or exception message, and relevant stack trace.
- [ ] I have verified expected values against requirements, approved examples, or an appropriate oracle.
- [ ] I distinguished production bugs, test bugs, and environment issues.
- [ ] I re-ran the targeted test after the change.
- [ ] I ran related tests after the targeted test passed.
- [ ] I ran integration tests or a broader suite when the scope of change required it.
- [ ] If the failure was intermittent, I captured details to reproduce and investigate rather than merely retrying.

Reading reports well turns a failed run into actionable information: which test failed, which condition broke, where the root cause lies, and what the next step must verify. By combining incremental test execution, controlled dependencies, and fast unit tests, the team can maintain short feedback loops in Red–Green–Refactor and change code more safely.
