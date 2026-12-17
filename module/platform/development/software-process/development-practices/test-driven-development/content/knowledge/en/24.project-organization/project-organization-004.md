# Designing Verification Stages for Early Feedback

In Test-Driven Development (TDD), developers need to know quickly when a change breaks behavior described by tests. Having to wait for the entire test suite, spin up multiple services, or sit through a long pipeline before getting results slows down the Red–Green–Refactor cycle and tempts the team to delay running tests. Conversely, running only a handful of unit tests while skipping integration checks allows boundary defects to travel all the way to release before being caught.

A sound verification workflow organizes stages by feedback time, scope, and risk. Fast, deterministic checks run early and often; checks requiring infrastructure or more time run at appropriate later stages. Every stage needs a clear purpose, understandable results, and actionable decision rules. The goal is to catch defects close to the moment they are introduced, while the author still holds the full context of the change.

## 1. What Does Early Feedback Mean?

Early feedback means verification results arrive quickly enough for the developer to identify which change caused an issue and fix it while context is fresh. "Early" is not only about fast test execution; it also means selecting the right tests, delivering failure details to the right person, and not making developers wait on unrelated checks.

A useful verification stage should answer:

- **Purpose:** which rule, component, or boundary is being checked?
- **Timing:** does it run on file save, pre-commit, pull request, post-merge, or pre-release?
- **Scope:** does it run tests for the change, a module, or the entire system?
- **Dependencies:** does it require a database, broker, container, sandbox, or special data?
- **Outcome:** what conditions make the stage pass or fail?
- **Owner:** who acts when the check fails or the environment is unavailable?

A pipeline with many stages does not automatically produce good feedback. If stages run sequentially despite having no dependencies, results arrive late. If stages run in parallel but produce cryptic errors or lack logs, developers still lose substantial time investigating.

## 2. Distinguishing Check Types from Execution Stages

Check types describe what is being verified; execution stages describe when and where that check runs. These two concepts are related but not identical.

| Check type | Purpose | Feedback characteristics |
|---|---|---|
| Formatting and static analysis | Detect formatting issues, code conventions, and certain type or structural errors | Very fast; usually does not require running the application |
| Compile/build | Verify code compiles and dependencies resolve | Fast to moderate; catches syntax and build configuration errors |
| Unit test | Verify a function, class, or small rule | Fast; isolated using real in-memory objects and test doubles when needed |
| Component test | Verify a component along with its close collaborators | Broader scope than unit tests, yet still runnable locally |
| Contract test | Verify consumers and providers adhere to communication contracts | Focused on a single boundary; usually lighter than full-system tests |
| Integration test | Verify components or adapters wired for real | Requires a database, broker, filesystem, or test service |
| API/acceptance test | Verify behavior by use case and acceptance criteria | May span multiple layers; closer to the consumer's perspective |
| End-to-end test | Verify user flows through a near-complete system | Large scope; usually slow and sensitive to environment state |
| Performance/load test | Measure latency, throughput, and behavior under load | Requires controlled data, environment, and measurement |
| Security/dependency scan | Find vulnerabilities, weak configurations, or risky dependencies | Can run fast on every PR or deeper on a schedule/release |

Not every project needs every check type on every commit. Select based on risk and place checks in stages that yield useful evidence at a reasonable wait time.

## 3. Designing Staged Feedback Loops

A practical approach divides the workflow into progressively broader loops:

```mermaid
flowchart TD
    A[Edit code and tests] --> B[Inner loop: format, compile, unit tests]
    B -->|Pass| C[Pre-commit: related tests and fast checks]
    B -->|Fail| A
    C -->|Pass| D[Pull request: clean build, component, contract, integration]
    C -->|Fail| A
    D -->|Pass| E[Merge: main test suite and integration checks]
    D -->|Fail| A
    E --> F[Scheduled or pre-release: E2E, load, security, migration]
    F -->|Meets criteria| G[Release]
    F -->|Does not meet| H[Investigate and fix]
    H --> A
```

Stages typically hold the following responsibilities:

| Stage | Checks to prioritize | Goal |
|---|---|---|
| During development (inner loop) | Newly written test, related unit tests, formatting, and compilation | Keep the TDD cycle short and catch mistakes on the spot |
| Pre-commit | Unit tests of affected modules, fast static analysis, diff checks | Prevent obvious mistakes from entering commit history |
| Pull request | Clean build, unit/component suites, required contract and integration tests, review | Evaluate changes in a consistent CI environment |
| Post-merge | Main verification suite, broader integration tests, artifact verification | Catch issues from combining multiple changes |
| Scheduled or pre-release | E2E, performance, security, migration/backup-restore, and smoke tests | Check risks requiring large environments or long runtimes |

This is a reference framework. If a change touches payment flows or access control, certain integration or security tests may need to run immediately on the pull request. If a change edits only a pure function, there is no need to boot the whole system for initial feedback.

## 4. Optimizing the TDD Loop on the Developer Machine

The fastest feedback loop is the one developers run continuously while writing tests and code. For a small change, a sensible sequence is:

1. Write a test describing a behavior that does not exist yet.
2. Run that test alone and confirm it fails for the right reason (Red).
3. Write the minimal code to make the test pass (Green).
4. Re-run the newly written test and nearby unit tests.
5. Refactor code and tests, then re-run the related unit group.
6. Before committing, run a broader fast check group to detect adjacent impacts.

JUnit 5 supports classifying tests with `@Tag`, making it easy to select groups in the IDE or build tool:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    @Test
    @Tag("unit")
    void grantsFreeShippingAtMemberThreshold() {
        // Arrange: create policy and boundary inputs.
        // Act: evaluate free-shipping eligibility.
        // Assert: verify outcome against the rule.
    }
}

class SqlOrderRepositoryIT {
    @Test
    @Tag("integration")
    @Tag("database")
    void persistsOrderAndReadsItBack() {
        // Verify adapter against a test database.
    }
}
```

Tags are only classification labels; the build tool must be configured to include or exclude tests by tag. Do not assume that adding `@Tag("unit")` automatically causes a test to run in every build command.

During the inner loop, prioritize running the test just written or tests for the affected component. Then run the full unit suite before committing or in CI. If the suite is small, running all unit tests on every change is often simpler and more reliable than maintaining an overly complex test-selection mechanism.

## 5. Selecting Verification Scope Based on Changes

Selecting relevant tests speeds up feedback, but under-selecting can miss ripple effects. Use a dependency map across modules, packages, and tests to determine the initial scope:

- Changing a pure class: run tests for that class and the relevant package.
- Changing a domain rule used by multiple use cases: run tests for the rule, consuming use cases, and boundary tests.
- Changing an interface or event schema: run consumer/provider tests, contract tests, and data-compatibility tests.
- Changing a repository, SQL, or migration: run service unit tests, repository contract tests, and integration tests against the corresponding DBMS.
- Changing configuration, dependency injection, or wiring: run startup/component tests and appropriate smoke tests.
- Changing security, authentication, or authorization: run related access-control tests and specialized security checks.

Impact-based test selection is a way to shorten feedback, not an excuse to drop the main suite. CI should still have a stage running a sufficiently broad suite before merge or release per project policy. When uncertain about impact scope, select the broader group.

## 6. Establishing Clear Quality Gates

A quality gate is a condition a change must meet to advance to the next stage. A good gate must have measurable criteria and clear actions when it fails.

Example:

| Gate | Passing criteria | When failing |
|---|---|---|
| Local/commit | Code formatted properly, compilation succeeds, fast tests pass | Fix locally before committing |
| Pull request | Clean build, mandatory tests pass, no blocking static-analysis issues | Hold PR from merging; display logs and failed tests |
| Merge | Main suite passes and artifacts build cleanly | Halt integration or raise an immediate alert |
| Release candidate | E2E/smoke, migrations, security, and performance meet defined criteria | Block release until risks are addressed or an exception is formally recorded |

Do not define gates subjectively like "tests look okay." Specify exactly which test suites are required, which artifact version is verified, and what results count as passing. If a check cannot run because the environment failed, its status should be `blocked`/`infrastructure failure`, never conflated with `pass`.

## 7. Parallelizing and Failing Fast in the Right Places

Independent checks can run in parallel to reduce total duration. For instance, static analysis, unit tests of independent modules, and license checks can run concurrently once build inputs are ready.

However, parallelism is not always faster:

- Tests sharing a database or resource can contend and turn flaky.
- Spinning up many containers simultaneously can exhaust CI CPU/RAM and slow down the entire job.
- If a later step depends on an earlier step's artifact, explicit ordering must be maintained.
- Too many tiny jobs increase startup overhead, log fetching, and orchestration complexity.

Run cheap checks with high defect-detection value early. If compilation fails, do not proceed to integration tests that depend on the unbuilt artifact. If unit tests are independent, split them by module and run in parallel. When a step fails, preserve enough logs and reports from other steps for diagnosis, without continuing expensive steps that no longer make sense.

## 8. Setting Feedback Time Targets

Each test group should have a time target suited to how it is used. Reference examples for a medium-sized Java project:

| Group | Reference target | Usage |
|---|---:|---|
| Single test or small test group | A few seconds | Run continuously during Red–Green–Refactor |
| Unit suite | A few seconds to ~1 minute | Run before commits and on every PR |
| Component/contract tests | A few seconds to a few minutes | Run per module or on PRs depending on dependencies |
| Integration tests | A few minutes | Run on PRs for critical boundaries or post-merge |
| Deep E2E/performance/security | Several minutes or longer | Run by risk scope, schedule, or pre-release |

These numbers are starting points, not universal standards. Measure actual durations—especially p50 and p95—because a test suite with a low average that occasionally spikes to very long runs still degrades the developer experience.

Also track:

- Time from saving a change to receiving the first test result.
- Time for CI to return mandatory check results on a pull request.
- Flaky test rate and rerun count.
- Mean time to identify the root cause of a failure.
- Ratio of defects caught locally/on PRs versus post-merge or post-release.
- Time spent provisioning and tearing down integration environments.

Do not optimize timing metrics by removing critical tests. The goal is to eliminate unnecessary waiting while preserving evidence aligned with risk.

## 9. Managing Flaky Tests and Infrastructure Errors

A flaky test is one that can pass or fail when code and input conditions remain unchanged. It undermines trust in the pipeline; teams gradually get used to rerunning tests or ignoring alerts.

When a test flakes:

1. Record the test, environment, data seed, and relevant logs.
2. Distinguish product bugs, synchronization bugs, shared-data dependencies, and infrastructure failures.
3. Reproduce with isolated execution or controlled repetition tools.
4. Fix root causes such as race conditions, fixed sleeps, test ordering, wall-clock dependence, or external service dependencies.
5. Quarantine temporarily only with an assigned owner, tracking issue, and remediation deadline; never silently drop the test from a gate.

If a database container fails to start, that is a test-environment failure, not proof that business logic is broken. The pipeline must distinguish `failed` from `blocked` or `infrastructure error` while preserving logs for the responsible owner to resolve.

## 10. Example: Changing a Free-Shipping Rule

Suppose a new requirement grants members free domestic shipping starting at 300,000 VND, while guest shoppers retain the 500,000 VND threshold. The feedback workflow can be designed as follows:

| Stage | Specific checks | Reason for running here |
|---|---|---|
| Inner loop | JUnit tests for members at 300,000, below threshold, and guests at 500,000 | Quickly verify the new rule and immediate regressions |
| Pre-commit | All unit tests in pricing/shipping packages, formatting, and static analysis | Catch impacts on related pricing rules |
| Pull request | Unit suite, checkout component tests, contract tests if policy is exposed via API | Verify use cases and consumer contracts |
| Integration | Configuration-loading tests for thresholds; persistence tests if policy is stored in DB | Verify real translation and wiring |
| Pre-release | Smoke/acceptance tests for cart and checkout | Verify the end-to-end customer flow |

If thresholds are passed directly into a pure policy, there is no need to boot a database in the inner loop. If the change introduces a migration or new configuration, integration tests must run before release. Verification scope follows the actual risk of the change, not a rigid checklist applied blindly to every commit.

## 11. Organizing Reports So Developers Can Act

A good test result should display:

- The verification stage and test group executed.
- The failed test or rule along with key input data.
- Expected and actual results.
- Relevant logs, stack traces, and report artifacts.
- Commit, JDK, configuration, and environment versions.
- Failure classification: production code, test, environment, or external dependency.
- Instructions to re-run the exact test or test group locally.

Avoid returning just a single line saying "Build failed." For parameterized tests, test names should include the distinguishing scenario or data. For integration tests, logs should identify which database or broker was unavailable without leaking secrets. For environment failures, guidance should explain recovery steps or where to inspect logs.

## 12. Avoiding Pipeline Anti-Patterns

| Anti-pattern | Consequence | Correction |
|---|---|---|
| Running all tests only at the end of the pipeline | Small errors are discovered late | Move formatting, compilation, and unit tests to the front |
| Running every test on every code save | Slow inner loop causes developers to stop running tests | Choose fast groups locally; expand at commit/PR |
| Running only related tests with no broad suite | Indirect impacts slip through | Keep a broad gate on PRs or before merge |
| Running every step sequentially | Wasted waiting time | Parallelize independent steps while preserving dependency order |
| Automatically retrying every failed test | Hides flakiness and lengthens pipelines | Classify errors; use bounded retries only for diagnosis |
| Quarantining tests without owners | Important tests get forgotten | Assign an owner, issue, and deadline |
| Basing gates solely on coverage percentage | Encourages tests that execute code without assertions | Review behaviors, branches, requirements, and risks |
| Logs missing data or leaking secrets | Hard to diagnose or creates security risks | Standardize reports and mask sensitive information |

## 13. Process for Designing a Project Verification Pipeline

1. **List risks and defect types to catch.** Include logic errors, type errors, communication errors, migrations, performance, and security.
2. **Inventory existing tests.** Classify unit, component, contract, integration, acceptance, and specialized tests.
3. **Measure execution time and stability.** Record p50/p95, flake rates, setup time, and resource costs.
4. **Build the inner loop first.** Ensure newly written tests, related unit tests, and compilation run fast and independently.
5. **Define staged gates.** Specify clearly what is mandatory before commit, merge, and release.
6. **Scope selection by impact.** Run relevant tests fast, while keeping a broad suite at appropriate control points.
7. **Parallelize selectively.** Split independent steps and bound resources to avoid contention.
8. **Standardize reporting.** Every failure must point to the test, inputs, expected/actual values, logs, and reproduction steps.
9. **Establish flaky-test handling.** Assign owners, track root causes, and set remediation deadlines.
10. **Review periodically.** Remove duplicate tests, fix slow tests, and adjust gates as risks or architecture evolve.

## 14. Verification Stages Review Checklist

- Can the TDD loop run a newly written test in a few seconds?
- Do formatting, compilation, and unit tests run before expensive steps?
- Does each stage have a clear purpose, scope, and pass/fail criteria?
- Do integration tests run with appropriate infrastructure and deterministic data?
- Do interface, schema, or event changes trigger related contract/integration tests?
- Does CI enforce a sufficiently broad gate before merge or release?
- Can independent steps run in parallel without resource contention?
- Are timeouts, retries, and `blocked` states clearly defined?
- Do flaky tests have owners and remediation plans?
- Do reports help developers re-run the exact test and understand the root cause?
- Are feedback times and stability measured periodically?

Designing verification stages for early feedback is about allocating the right evidence to the right moment. The inner loop keeps TDD fast; pull requests verify changes in a consistent environment; integration and pre-release checks protect major boundaries and risks. When goals, gates, timing targets, and failure reporting are clear, the test suite becomes an everyday development aid rather than a long queue only noticed right before release.
