# Running Tests Frequently During Development and in CI

TDD produces useful feedback only when the team runs tests frequently enough to detect deviations immediately after they appear. If you write a lot of code before running tests, the cause of a failure could lie across many different changes, making investigation time-consuming. Conversely, running the right test group after every small step keeps the Red–Green–Refactor cycle short, understandable, and easy to fix.

Test execution does not stop on the developer's machine. Continuous Integration (CI) automatically builds and verifies changes in a shared environment on every commit or pull request. CI catches environment differences, integration errors, order-dependent tests, and issues that a single personal machine cannot represent. Local feedback and CI complement each other: local tests enable fast development; CI verifies changes under consistent conditions before integration.

This article explains how to structure your testing cadence from writing a single line of code to merging changes: selecting the right tests at each moment, keeping feedback fast, building a layered pipeline, handling flaky tests, and using CI results as an explainable quality gate.

## 1. Why Run Tests Frequently?

Every code change can alter existing behavior, break a contract between two components, or expose differences between development and deployment environments. The longer you wait to verify, the more changes can be implicated in a single failure.

Running tests frequently helps:

- Detect defects while the context of the change is still fresh and easy to recall.
- Pinpoint the exact test that turned from green to red after a change.
- Keep the Red–Green–Refactor cycle small and manageable.
- Catch unintended behavioral changes during refactoring early.
- Reduce waiting time for integration and bug fixing on shared branches.
- Produce repeatable evidence that the change satisfies the described behavior.
- Prevent known defects from spreading further into branches and releases.

A green test does not prove the entire system is defect-free. It only provides evidence for the behaviors the test checked under specific conditions. Therefore, run frequency must be paired with an appropriate verification scope.

## 2. Testing Cadence in the Red–Green–Refactor Cycle

A small TDD cycle typically unfolds as follows:

1. Write a test describing a concrete behavior and confirm it fails because the behavior is not yet implemented.
2. Write the minimal code required to make the test pass.
3. Re-run the relevant tests and confirm they are green.
4. Refactor the code and tests as needed while preserving behavior.
5. Re-run the relevant tests after refactoring.
6. Move on to the next small behavior.

Running tests at each step helps distinguish three kinds of issues:

- **Expected Red:** the new test fails because the behavior does not exist or is incorrect.
- **Test error:** the test does not compile, the fixture is wrong, or the assertion does not express what needs to be checked.
- **Regression:** a previously green test turns red after a change.

Do not treat compilation errors, configuration errors, or environment startup failures as valid Red evidence. Before implementing, the test must compile, run, and fail specifically on the behavior it describes.

After refactoring, re-run relevant tests to ensure structural changes did not alter behavior. If a small refactor causes many unrelated tests to fail, check whether those tests are coupled to implementation details or shared state.

## 3. Selecting Test Scope by Moment

You do not always need to run the entire test suite. The goal is to receive feedback fast enough while still checking the real risks of the change.

| Moment | Test group to run | Purpose |
|---|---|---|
| After writing a new test | The new test or its test class | Confirm the test actually detects missing behavior. |
| After a small logic edit | Relevant unit tests | Fast feedback on the rule just modified. |
| After refactoring | Unit tests of the component and nearby callers | Ensure behavior is preserved. |
| Before committing | Relevant test groups and appropriate static checks | Catch local errors before sharing. |
| When opening or updating a pull request | CI PR verification suite | Verify changes in a clean, consistent environment. |
| Before integrating into main | Critical unit, integration, contract, and acceptance tests | Confirm compatibility and behavior at boundaries. |
| Scheduled or overnight | Broad suite, performance tests, and long-running checks | Find rare issues or issues requiring long execution times. |

If a change affects a small rule, run the relevant unit tests immediately. If it touches a repository, schema, or protocol, run the appropriate integration/contract tests before concluding. Select scope based on dependencies and risk, not solely on the name of the file you just edited.

## 4. Layering Tests to Balance Speed and Confidence

A test suite typically has multiple layers:

| Layer | Scope | Characteristics | When to run |
|---|---|---|---|
| Unit test | A function, class, or domain rule | Fast, few dependencies, easy to diagnose | Continuously during the development loop |
| Component test | A component with its required collaborators | Verifies interactions within a narrow boundary | After component changes |
| Integration test | Connections between the app and a database, broker, filesystem, or service | Catches configuration and real interaction errors | In branch/PR CI |
| Contract test | Contract between consumer and provider | Detects schema or communication semantic changes | When contracts or adapters change |
| Acceptance test | A business criterion from the caller's perspective | Covers meaningful flows, usually slower | On PRs or integration branches |
| End-to-end test | Flows spanning multiple systems | High value, but high cost and flakiness | Selectively before release or on a schedule |

Unit tests should make up the majority of checks run frequently during development because they deliver fast feedback. Integration and acceptance tests remain essential at boundaries that unit tests cannot prove. Do not force every test into a single layer just to make the pipeline faster.

A unit test using a fake repository can verify business rules, but it does not prove that a SQL query works on a real database. A contract test can prove client and provider agree on a schema, but it does not prove TLS configuration in the deployment environment. Place tests in the right layer for the evidence needed.

## 5. Small Test Run Example in JUnit 5

Suppose a discount policy applies a 10% discount when the subtotal reaches 500,000 VND. Tests should describe just below the threshold, at the threshold, and above the threshold.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {

    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "499999, 0",
        "500000, 50000",
        "600000, 60000"
    })
    void calculatesDiscountAtAndAroundThreshold(
            String subtotalText, String expectedText) {
        BigDecimal actual = policy.discountFor(new BigDecimal(subtotalText));

        assertEquals(
            0,
            new BigDecimal(expectedText).compareTo(actual)
        );
    }
}
~~~

While developing this policy, run just the test class or method for fast feedback. After changing the threshold condition, re-run the test class. Before committing, also run tests for the use cases that call this policy to catch caller integration errors.

Using `BigDecimal` and `compareTo` allows the test to compare numeric values independent of scale. If scale is part of the display or storage contract, verify scale separately with an appropriate assertion.

## 6. Running Tests Locally with Repeatable Commands

Every project should have a standard way to run tests documented in contributing guides or build scripts. With the Gradle Wrapper:

~~~bash
# Run all unit tests in the project
./gradlew test

# Run a specific test class
./gradlew test --tests "com.example.DiscountPolicyTest"

# Run a specific test method
./gradlew test --tests "com.example.DiscountPolicyTest.calculatesDiscountAtAndAroundThreshold"
~~~

On Windows PowerShell, you can use:

~~~powershell
.\gradlew.bat test
.\gradlew.bat test --tests "com.example.DiscountPolicyTest"
~~~

With Maven, common commands are:

~~~bash
mvn test
mvn -Dtest=DiscountPolicyTest test
~~~

Task names and test selection syntax depend on the project's build configuration. Use the repository-managed wrapper and build-tool version to avoid discrepancies between local machines and CI.

Do not rely solely on the IDE's Run button if the pipeline uses a different command. The IDE may use a different classpath, environment variables, or configuration. Standard project commands make it easier for developers to reproduce CI results.

## 7. Running Related Tests Without Missing Dependencies

Running a single test class is very fast, but it can miss tests for callers or other components sharing the same contract. Before committing, expand the scope along dependencies.

For example, changing `DiscountPolicy` can affect:

- `DiscountPolicyTest`: rules and boundary values.
- `CheckoutServiceTest`: whether the use case applies the policy.
- `InvoiceCalculationTest`: final totals.
- `CheckoutAcceptanceTest`: whether callers receive the correct amount due.

A practical rule is to run small tests after each edit, then run test groups for dependent components before sharing changes. When dependencies are unclear, run the full unit suite before committing or rely on a dependency-aware test selector verified by the project.

Running only tests that "seem related" can miss indirect impacts. Exercise extra caution with changes to public APIs, shared data types, serialization, build configuration, or database schemas.

## 8. Structuring the CI Pipeline into Feedback Stages

A CI pipeline can be divided into stages:

1. Check out the exact commit and set up the runtime.
2. Restore dependencies from trusted repositories or properly keyed caches.
3. Compile and run formatting/lint checks.
4. Run unit tests.
5. Generate test and coverage reports.
6. Run required integration/contract tests.
7. Run selected acceptance tests.
8. Package artifacts and archive reports.
9. Publish check status to the pull request.

Independent steps can run in parallel to shorten total time, but order must be preserved where dependencies exist. For example, do not run integration tests before the database service is ready or before migrations finish.

The pipeline should put cheap, easily diagnosable failures first. If code does not compile, there is no need to spin up an entire cluster of services to find that out. Once unit tests fail, the team can halt more expensive stages unless additional reports still need to be collected.

## 9. Example CI Workflow for Gradle and JUnit 5

The example below illustrates a GitHub Actions workflow running on pull requests and pushes to the main branch. Branch names, Java versions, and cache settings should be adjusted to fit the repository.

~~~yaml
name: Java CI

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Run tests
        run: ./gradlew test

      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reports
          path: |
            **/build/reports/tests/**
            **/build/test-results/**
~~~

This workflow demonstrates the essentials: running in a clean environment, specifying an explicit JDK version, using the Gradle Wrapper, and archiving reports even when tests fail. In real projects, unit and integration tests can be split into separate jobs, and database services, contract verification, or security scans can be added.

Do not copy a workflow verbatim without reviewing action permissions, version-pinning policies, runners, secrets, and organizational security requirements. CI is part of the software supply chain; third-party actions and credentials must be managed as risky dependencies.

## 10. Keeping the CI Environment Consistent with Development

A test may pass locally but fail in CI due to environmental differences. Common sources of divergence include:

- Different JDK or build-tool versions.
- Different default locales, timezones, or encodings.
- Operating systems with different case sensitivity.
- Different working directories.
- Missing environment variables or configuration.
- Mismatched versions of databases, brokers, or test services.
- Execution order or parallel runs exposing shared state.
- Different dependency versions downloaded due to unlocked or uncontrolled resolution.

Ways to reduce divergence:

- Use the Gradle/Maven Wrapper and declare a Java toolchain.
- Lock dependency versions according to project conventions.
- Pin locale/timezone whenever they affect results.
- Use UTF-8 explicitly for text data.
- Use deterministic fixtures and per-test isolated data.
- Provision test services at managed versions.
- Never rely on files or environment variables that happen to exist on a developer's machine.

CI should be a reproducible environment, not a special pet server with mysterious state. If a test only works when someone is logged in or has a file in their home directory, that is a dependency that must be eliminated or explicitly configured.

## 11. Tests Must Be Order-Independent and Parallel-Safe

An independent test prepares its own data, does not rely on another test having run beforehand, and cleans up resources it owns. When tests run in parallel, hidden assumptions about order break down and latent bugs surface.

Common culprits:

- Sharing static mutable state.
- Writing to the same file or directory.
- Binding to the same fixed port.
- Modifying the same database record.
- Using current wall-clock time or uncontrolled random numbers.
- Failing to close executors, streams, servers, or connections.
- Depending on a configuration variable mutated by another test.

Create fresh data per test, use `TempDir` for files, allocate dynamic ports for test servers, and inject a fixed `Clock` when testing time. For databases, use transaction rollbacks or separate schemas/databases depending on system capabilities. Enable parallel execution only after tests and fixtures can tolerate concurrent runs.

If a group of tests genuinely must run sequentially because they share an indivisible resource, document the reason and restrict sequentiality to that scope. Do not disable parallel execution for the entire suite just to hide one test with shared state.

## 12. Handling Flaky Tests

A flaky test is a test that passes and fails intermittently with the same code, data, and conditions. Flaky tests erode trust in CI: the team may start ignoring warnings or hitting rerun until green.

Common causes:

- Synchronizing asynchronous work with `Thread.sleep`.
- Unstable network or external service dependencies.
- Wall-clock time, timezones, or current date logic.
- Race conditions and shared data.
- Un-guaranteed element ordering.
- Overly short timeouts.
- Uncleaned resources.
- Provider rate limits or quotas.

When a flaky test is detected:

1. Record the test name, commit, environment, and logs.
2. Check whether the test depends on time, network, ordering, or shared state.
3. Attempt to reproduce by running repeatedly or in parallel.
4. Establish explicit synchronization using latches, barriers, or bounded polling.
5. Isolate external dependencies with stubs/sandboxes where appropriate.
6. Fix the root cause and re-run the relevant suite.
7. Monitor the failure rate after the fix.

Do not add retries as a default fix. Retries can mask race conditions or production bugs. If a test requires retries due to an unavoidable external dependency, there must be a documented reason, bounded limits, logging, and an owner; flaky status must still be tracked.

## 13. Synchronizing Asynchronous Tests by Condition, Not Sleep Time

Unstable example:

~~~java
executor.submit(task);
Thread.sleep(200);
assertTrue(result.isDone());
~~~

This test assumes 200 ms is enough on every machine. Under high CI load, the task may not have run yet; when the task finishes quickly, the test wastes time.

Use `CountDownLatch` or `Future.get` with a timeout:

~~~java
CountDownLatch completed = new CountDownLatch(1);

executor.submit(() -> {
    try {
        process();
    } finally {
        completed.countDown();
    }
});

assertTrue(completed.await(5, TimeUnit.SECONDS));
~~~

The timeout here is a safety bound so the test does not hang forever. The latch confirms completion directly rather than guessing from a fixed sleep duration. In unit tests, a controllable executor can even let the test decide exactly when tasks run.

## 14. Managing Test Data and Resources in CI

CI typically creates a fresh environment for each run. Therefore, tests must prepare data and clean up resources explicitly.

For files, use a separate temporary directory per test. For databases, use migrations to build the schema, fixtures to load data, and cleanup after the test. For brokers, use topic/queue names unique to the run or test suite and clean them up afterward. For mock HTTP servers, use dynamic ports and stop the server in a lifecycle hook.

Test data should be:

- Deterministic and reproducible.
- Independent of production data.
- Free of real credentials or personal information.
- Representative of valid, boundary, and error cases.
- Protected from being overwritten by other tests.
- Equipped with cleanup or lifecycle isolation.

If integration tests require service containers, configure specific versions and health checks. Do not assume a container is ready the instant its process starts. The pipeline must wait on a readiness condition with a timeout and clear failure reporting.

## 15. Using Caches to Speed Up Builds Without Corrupting Results

Caching dependencies or build outputs can shorten CI times, but caches must never become the source of truth. If a cache key is too broad, builds may reuse stale outputs after configuration or dependencies change.

Principles:

- Base cache keys on dependency lockfiles, wrappers, or relevant configuration files.
- Provide a fallback when a cache miss occurs.
- Never cache test results as a substitute for running tests.
- Do not share mutable test data across workflows.
- Ensure the cache can be wiped and the build still produces correct results.
- Never store secrets in caches or public artifacts.
- Monitor cache hit/miss rates to verify the cache actually helps.

The build must remain correct without any cache. Caching only optimizes downloading or regenerating reproducible artifacts; it must never alter verification logic or skip required tests.

## 16. Running Tests in Parallel Under Control

Parallelization can shorten pipeline times when tests are independent. However, adding workers does not always make builds faster. Tests contending for CPU, memory, database connections, or rate limits can run slower and become flakier.

Before increasing parallelism, check:

- Do tests use isolated resources?
- Are there connection pool or container limits?
- Do tests call external services with quotas?
- Is there shared static state or fixed file paths?
- Can logs trace individual tests and workers during concurrent execution?
- Does the concurrency level fit the runner's CPU and memory?

Independent jobs—such as unit tests and linting, or independent modules—can run in parallel. However, do not run migrations concurrently against a shared database where they may conflict.

Measure actual execution times before and after changes. Never trade stability to shave off a few seconds without evidence.

## 17. Inspecting Coverage and Test Quality

Coverage shows which lines of code were executed during tests, not whether assertions verified the right behavior. A test that runs through every line without checking outcomes can yield high coverage while still missing bugs.

When reviewing coverage, ask:

- Are critical business rules tested?
- Are boundary values and error paths tested?
- Do assertions distinguish correct outcomes from incorrect ones?
- Are any tests merely executing code without asserting anything meaningful?
- Do new changes have tests protecting the newly added behavior?
- Are there high-risk areas left untested?

Coverage can serve as a signal and quality gate, but a single percentage should not stand in for overall quality. Coverage thresholds must fit the project and avoid incentivizing shallow tests written just to hit a number.

## 18. Test Reports Must Help Diagnose Failures Quickly

A pipeline that only reports "failed" without providing the test name, assertion details, and logs drives up investigation time. CI should archive reports in a format developers can view and download.

Useful reports typically include:

- Test name and test class.
- Expected and actual values of assertions.
- Stack traces along with root causes.
- Relevant logs with correlation IDs.
- Runtime and dependency versions.
- Start time, duration, and runner identifier.
- Artifacts needed to reproduce, stripped of sensitive data.
- Clear distinction between compilation, setup, assertion, and teardown failures.

Reports must be archived even when the pipeline fails. If artifacts are only uploaded on full passes, the team loses the most critical evidence right when it is needed for investigation.

## 19. Defining Quality Gates for Pull Requests

A pull request should enforce required checks proportional to the risk of the change. Quality gates may include:

- Successful build and compilation.
- Passing required unit tests.
- Passing relevant integration/contract tests.
- Passing lint or static analysis per policy.
- Appropriate dependency/security checks.
- No skipped tests outside approved exceptions.
- Mandatory code reviews and other repository rules.

Do not make an expensive or irrelevant check required for every change if it yields no useful signal. Conversely, do not skip integration tests when changes affect databases or protocols simply because unit tests passed.

Every quality gate needs an owner and a failure-handling path. When a check turns red, developers must know which test broke, who can help, and how to reproduce it locally.

## 20. Do Not Turn CI into a "Rerun Until Green" Button

When a test fails, rerunning can help distinguish transient runner issues from reproducible defects. But rerunning until green without investigating hides vital signals.

A sound workflow:

1. Read the report from the first failed run.
2. Check whether the test failed on the same assertion.
3. If infrastructure is suspected, capture logs and service health status.
4. Perform a purposeful rerun to test a hypothesis.
5. If the test continues failing, fix the production code or test.
6. If the test fails sporadically, file an issue and assign an owner to resolve the flakiness.
7. Grant temporary exceptions only with clear scope, justification, deadline, and approver.

A green rerun does not erase evidence of the initial failure. Retain history so the team can track pipeline quality and test stability.

## 21. Selecting Tests by Changes Without Creating Blind Spots

Some build tools can select tests based on modules, dependencies, or history. This shortens feedback loops, but risks missing tests if dependency analysis is incomplete.

A layered approach can be applied:

- Run tests for the affected module during the development loop.
- Run tests for directly dependent modules on PRs.
- Run the full unit suite on the integration branch.
- Run contract/integration tests for affected boundaries.
- Run the broad suite on a schedule or before release.

If a change affects shared types, public APIs, serialization, schemas, or global configuration, widen the test scope. Do not trust automated test selection unless the project has verified it accurately tracks dynamic dependencies and reflection.

## 22. Distinguishing Test Errors, Environment Errors, and Product Bugs

When CI turns red, identify which layer failed before editing code:

| Symptom | Likely cause | Remediation path |
|---|---|---|
| Does not compile | Code, dependency, or build configuration error | Read compiler output and reproduce using the wrapper. |
| Test service fails to start | Setup, container, port, or credential error | Check health checks, configuration, and startup logs. |
| Consistent assertion failure | Production behavior defect or incorrect expected value | Cross-check requirements and input data. |
| Fails only under parallel execution | Shared state or race condition | Isolate resources and synchronize properly. |
| Fails only in CI | Environment mismatch or hidden dependency | Compare JDK, locale, timezone, filesystem, and env vars. |
| Intermittent timeouts | Indefinite waits, slow service, or deadlock | Use synchronization signals, sensible timeouts, and traces. |
| Old tests fail after API change | Un-updated callers or contracts | Check dependencies and update intentionally. |

Never change expected values just to make the pipeline green. If the test accurately describes the requirement, fix the implementation. If the requirement has changed, update the test alongside proper evidence and review.

## 23. Protecting the Main Branch and Integrating Continuously

Continuous Integration is more than running tests after merge. Its goal is to integrate changes frequently so conflicts and compatibility errors surface early.

Helpful practices:

- Create small pull requests focused on a single reviewable change.
- Sync branches with main frequently per team workflow.
- Run CI on every pull request and every commit update.
- Use required checks to block merges when mandatory checks fail.
- Avoid keeping feature branches open too long without integrating.
- Keep main in a buildable and testable state.
- When CI goes red on main, prioritize restoring green status and finding the root cause.
- Document decisions whenever a test must be temporarily disabled.

Frequent integration shrinks the divergence between teammates' changes. It also surfaces cases where two changes pass individually but fail when combined much sooner.

## 24. Scheduling Time-Consuming Tests

Not every test needs to run on every file save. Schedules can be divided as follows:

| Schedule | Typical contents | Rationale |
|---|---|---|
| While coding | Relevant unit tests | Near-instantaneous feedback. |
| Before commit | Unit suite and fast static checks | Reduce broken code pushed to remote. |
| Every pull request | Critical unit, integration/contract, and acceptance tests | Block regressions before merge. |
| After merge to main | Broader integration suite and packaging | Verify the state of the shared branch. |
| Nightly or scheduled | Broad regression, performance, compatibility, and long tests | Catch issues requiring significant time or resources. |
| Before release | Release checks, migrations, smoke tests, and critical flows | Validate artifacts and target configuration. |

The schedule must reflect execution duration and risk level. A security check or migration check may need to run on every PR if changes frequently affect it. A heavy benchmark can run on a schedule and before release, though it should not be skipped when a change significantly impacts performance.

## 25. Daily Workflow Combining Local Tests and CI

A practical workflow can follow these steps:

1. Pull the latest changes on your working branch and verify the current build.
2. Pick a small behavior and write a Red test.
3. Run the new test to confirm it fails for the right reason.
4. Write minimal code and re-run tests until Green.
5. Refactor and re-run relevant tests.
6. Run test groups for callers or dependent modules.
7. Run the standard test command before committing.
8. Commit a small change with a clear description of intent.
9. Open or update the pull request and wait for CI to run.
10. Read the report for every failed check, not just the overall status.
11. Fix the root cause, re-run local tests, and update the pull request.
12. Merge only when required checks and reviews satisfy project criteria.

~~~mermaid
flowchart TD
    A[Pick a small behavior] --> B[Write RED test]
    B --> C[Run test and confirm expected failure]
    C --> D[Write minimal code]
    D --> E[Run test GREEN]
    E --> F[REFACTOR]
    F --> G[Run related tests]
    G --> H[Run pre-commit suite]
    H --> I[Commit and open pull request]
    I --> J[CI runs build and tests]
    J --> K{Required checks green?}
    K -->|No| L[Read report and fix root cause]
    L --> G
    K -->|Yes| M[Review and integrate]
~~~

## 26. Common Mistakes When Organizing Frequent Testing

- **Running tests only at the end of the day:** failures are hard to link back to the change that caused them.
- **Running tests only inside the IDE:** results may not reflect standard CI build commands.
- **Having only unit tests:** misses database, protocol, or wiring errors.
- **Having only end-to-end tests:** slow feedback and difficult root-cause analysis.
- **Running the entire suite after every minor edit:** slow feedback loops discourage developers from running tests.
- **Skipping tests after refactoring:** structural edits can inadvertently change behavior.
- **Rerunning tests until green:** masks flaky tests and race conditions.
- **Ignoring flaky tests:** erodes confidence in quality gates.
- **Using cache as a substitute for testing:** the pipeline may rely on stale results.
- **Selecting tests too narrowly:** misses callers or dependent modules.
- **Failing to archive reports on failure:** loses the evidence needed for investigation.
- **Making a coverage threshold the sole target:** incentivizes superficial tests.
- **CI not protecting the main branch:** known defects still get integrated.
- **No owner for the pipeline:** infrastructure failures and flaky tests linger indefinitely.

## 27. Test Execution Workflow Review Checklist

**During development**

- [ ] Was the new test run and confirmed Red for the right reason?
- [ ] Were related tests run immediately after reaching Green?
- [ ] Were tests re-run after refactoring?
- [ ] Were callers and dependent modules checked before committing?
- [ ] Are test data, time, and resources deterministic and independent?
- [ ] Do local test commands match the project's standard commands?

**In CI**

- [ ] Does CI run in a clean environment with explicit runtime/build-tool versions?
- [ ] Do fast unit tests run before expensive stages?
- [ ] Are integration, contract, and acceptance tests selected according to risk?
- [ ] Are test reports saved even when the pipeline fails?
- [ ] Do tests running in parallel isolate their resources?
- [ ] Can caches be cleared while the build still succeeds accurately?
- [ ] Are flaky tests tracked with assigned owners?
- [ ] Do required checks protect the main branch and pull requests?
- [ ] Do test-skipping exceptions have clear reasons, scopes, and deadlines?

**Continuous improvement**

- [ ] Is feedback time measured for each layer?
- [ ] Does the team know which tests are slowest and why?
- [ ] Are duplicate or low-value tests reviewed?
- [ ] Is coverage used as a signal alongside assertion quality?
- [ ] Is the pipeline adjusted as architecture or risks evolve?

Running tests frequently keeps TDD's feedback rhythm short: Red tests confirm what is missing, Green confirms the minimal solution, and Refactor protects behavior while improving structure. Local tests support fast decisions at each step; CI verifies changes in a consistent environment and protects the integration branch. When tests are properly layered, data is deterministic, reports are easy to investigate, and flaky tests are resolved at the root, the team can integrate frequently while maintaining confidence in software quality.
