# Handling Unstable Tests Responsibly and Tracking Fixes

A test executed with the same source code, data, and conditions that sometimes passes and sometimes fails without any related change is called a **flaky test** (an unstable test). Flaky tests erode confidence in the test suite: developers cannot tell whether the next red run signals a real defect or just noise, and CI noise can lead the team to ignore important alerts.

In Test-Driven Development (TDD), fast and trustworthy feedback is essential to sustaining the Red–Green–Refactor rhythm. Therefore, handling flaky tests is an integral part of development-process quality. The team must gather evidence, find the root cause, temporarily quarantine a test only when genuinely necessary, assign an owner, and track it until the test is restored. Quarantine is solely a measure to reduce disruption while fixing; it does not turn a broken test into a passing one.

## 1. Identifying Flaky Tests and Distinguishing Them from Real Failures

A single test failure is not enough to conclude a test is flaky. Recent code changes may have introduced a real regression, a fixture may be wrong, CI infrastructure may have had an outage, or the test may have an uncontrolled dependency. Flakiness is confirmed when the same code revision and equivalent conditions yield inconsistent results.

Common symptoms:

- The test occasionally times out despite no related code changes.
- The test fails only under parallel execution or when running the full suite.
- The test is order-dependent: passes when run alone, fails when run after another test.
- The test uses wall-clock time, randomness, networking, or shared resources.
- Assertions rely on non-guaranteed collection ordering.
- The test waits with `Thread.sleep` and occasionally runs before background work completes.
- Integration tests fail intermittently due to unready services or CI resource limits.

Distinguish three categories:

| Category | Symptoms | Remediation path |
|---|---|---|
| Real regression | Fails reproducibly on a specific input or change | Fix the code or adjust the test per verified contract |
| Flaky test | Same revision and equivalent conditions produce changing outcomes | Investigate nondeterminism and fix the root cause |
| Environment/infrastructure error | Multiple unrelated tests fail together; runner, network, or service errors occur | Fix the environment; do not label individual tests flaky without evidence |

Do not automatically quarantine a test just because it fails in CI. First determine whether the failure is consistently reproducible and whether it relates to the current change.

## 2. Gathering Evidence Before Quarantining

When flakiness is suspected, capture enough information for someone else to reproduce and investigate:

- Full test name, module/package, and tags.
- Commit SHA, branch, JDK version, build tool, and dependency versions.
- CI runner or agent, operating system, and resource configuration.
- Exact command run, timestamp, duration, and run count.
- Outcome of each run, stack traces, and relevant logs.
- Whether the test ran in isolation or in the suite, and whether parallel execution was enabled.
- Data, network ports, directories, queues, or shared resources involved.
- Immediately preceding tests if order dependence is suspected.

Never include tokens, passwords, personal data, or sensitive payloads in issues, logs, or investigation artifacts. Use synthetic fixture values and scrub credentials before sharing.

### Controlled Reproduction

You can start with these steps:

1. Run the suspected test alone multiple times on the same revision.
2. Run the entire test class and the full suite to look for order dependence.
3. Run with parallel execution toggled on and off.
4. Run on both a local machine and CI to compare environments.
5. If the framework supports randomized test ordering, run multiple seeds and save the failing seed.
6. Compare runtimes, logs, and resource states between green and red runs.

For example, with Gradle, you can select a single test:

~~~bash
./gradlew test --tests "com.example.orders.OrderServiceTest.rejectsDuplicateOrder"
~~~

With Maven Surefire, you can use `-Dtest=ClassName#methodName` to run a specific test. Exact commands depend on the current build configuration.

Repeated runs help surface flakiness, though they are not the only form of proof. A test might fail only under high load or parallel execution. Preserve the failing conditions and seed if identified.

## 3. Finding the Root Cause Instead of Merely Rerunning

Flaky tests usually stem from a source of nondeterminism. Classifying the cause helps pick the right fix.

| Root cause | Example | Typical remediation |
|---|---|---|
| Time | Using `now()` or assuming a task finishes in 100 ms | Inject `Clock`; use bounded wait conditions |
| Randomness | Randomly generated data without saving the seed | Deterministic seeds and log seed on failure |
| Ordering | Relying on `HashMap` iteration order or queries without `ORDER BY` | Specify ordering in the contract or assert order-independently |
| Shared state | Static mutable state, singletons, or shared caches | Isolate fixtures and reset state cleanly |
| Concurrency | Race conditions, missing synchronization, or fixed-time sleeps | Use synchronization primitives and check invariants |
| Network/services | Timeouts, rate limits, or unready services | Isolated test servers, readiness checks, bounded timeouts and retries |
| Filesystem | Fixed paths, leftover files, or OS differences | Dedicated temporary directories and cleanup |
| Database | Shared IDs, external transactions masking behavior, or stale data | Dedicated databases/schemas, independent fixtures, clear transaction boundaries |
| CI resources | Unstable CPU, memory, or workers | Measure timings, reduce contention, avoid machine-speed assumptions |

### Time and Asynchronous Tasks

Do not assume a background task finishes after a fixed sleep duration:

~~~java
Thread.sleep(500);
assertTrue(job.isCompleted());
~~~

On a fast machine, 500 ms wastes time; on a busy runner, it may not be enough. Wait on a condition with an explicit upper bound, for instance using Awaitility:

~~~java
import static org.awaitility.Awaitility.await;
import static java.util.concurrent.TimeUnit.SECONDS;

await().atMost(5, SECONDS).until(job::isCompleted);
~~~

Wait conditions need a finite timeout and a helpful failure message. Never increase timeouts endlessly to mask a deadlock or a task that never completes.

For date/time-dependent logic, inject a `Clock` into the component and use `Clock.fixed(...)` in tests. That lets tests check moments before, right at, and after boundaries without depending on the system clock.

### Randomness and Generated Data

If a test requires randomness, use a reproducible seed:

~~~java
long seed = 12345L;
Random random = new Random(seed);
~~~

In data-generating tests, log the seed in failure messages or logs. If using a property-based testing library, configure it to report and replay the failing seed. Do not abandon data diversity altogether; preserve reproducibility for debugging.

## 4. Fixing Tests to Be Independent and Deterministic

Many flaky tests are fixed by clarifying resource ownership and execution conditions:

- Each test creates its own required data rather than waiting on another test to run first.
- Use unique IDs per test or per worker.
- Use `@TempDir` instead of fixed paths.
- Close streams, connections, and clients through appropriate lifecycle hooks.
- Clean up only resources created by the test, even when assertions fail.
- Set timeouts on blocking operations, without using timeouts as a substitute for proper synchronization.
- Put ordering into queries or assertions only when ordering is part of the contract.
- Disable sharing of mutable state between tests if no isolation mechanism exists.

For database tests, prefer per-worker schemas or databases. Never run `DELETE FROM` or `TRUNCATE` against a database shared across pipelines. For brokers, create per-test topics/queues or correlation IDs and assert only on messages belonging to the current test.

## 5. What Is Quarantine and When Should It Be Used?

Quarantine is the temporary removal of a confirmed unstable test from the main blocking gate so it does not continually halt the team's ability to integrate. The test must still be identified, reported, and tracked separately.

Consider quarantining only when:

- Evidence confirms the test is unstable on the same revision or under reproducible conditions.
- Real regressions and widespread infrastructure outages have been ruled out.
- The test is causing significant disruption to the pipeline or feedback loop.
- There is a tracking issue, an assigned owner, and a remediation deadline.
- There is a way to run the test in a separate lane or separate report so failures do not vanish.
- The team understands the business risk protected by the test.

Do not quarantine merely to turn a build green, avoid fixing a hard bug, or silence a test that regularly catches real regressions. If a test fails consistently after a change, that is a signal to fix the code or update the test per requirements—not a flaky test.

### Quarantine Does Not Mean Deleting the Test

When quarantining:

- Keep the test in the repository.
- Attach a searchable quarantine tag or metadata.
- Record the issue and link it in code or configuration.
- Run the test in a separate job that does not block the main pipeline per agreed policy.
- Continue recording pass/fail results and failure rates.
- Set a review date and an owner.

If a test is completely ignored, the team will not know whether it has stabilized or whether the bug remains. A quarantined test must not be counted as passing.

## 6. Tagging Quarantined Tests in JUnit 5

JUnit 5 provides `@Tag` for classifying tests. The team can use a tag such as `quarantined` to exclude tests from the fast gate while still selecting them in a dedicated job.

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ExternalInventoryIT {
    @Test
    @Tag("integration")
    @Tag("quarantined")
    void handlesProviderRateLimit() {
        // Test is retained and executed in the quarantine lane.
        assertTrue(inventoryClient.isAvailable());
    }
}
~~~

The body above only illustrates tag placement; real tests must have assertions describing concrete behavior and stable fixtures. Do not use a generic assertion just to make the test compile or run.

Example Gradle configuration excluding quarantined tests from the fast group:

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'integration', 'quarantined'
    }
}

tasks.register('quarantineTest', Test) {
    description = 'Runs tests temporarily quarantined from the main gate'
    group = 'verification'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags 'quarantined'
    }
}
~~~

In this configuration, `test` skips tests tagged `integration` or `quarantined`; `quarantineTest` selects only the `quarantined` tag. The project must also add a corresponding integration task so normal infrastructure tests still execute. If a test carries both `integration` and `quarantined`, verify that include/exclude rules actually route it into the intended lane.

With Maven, Surefire/Failsafe can include or exclude JUnit tags via `groups` and `excludedGroups`. Inspect existing plugin configurations and test naming conventions so quarantined tests are not accidentally dropped from every task.

## 7. Managing the Quarantine List with Owners and Deadlines

Every quarantined test requires a minimal tracking record:

| Field | Information to record |
|---|---|
| Test | Full class and method name |
| Reason | Description of symptoms and suspected cause |
| Evidence | CI run links, scrubbed logs, seed, or environment details |
| Impact | Which pipeline or behavior is affected |
| Owner | Individual or team responsible for investigating |
| Issue | Link to the root-cause fix ticket |
| Quarantine date | When quarantine began |
| Due date | Date by which to fix or re-evaluate |
| Separate run lane | Job or command still executing the test |
| Restoration criteria | Evidence required to return the test to the main gate |

These fields can be managed in an issue tracker, flaky-test dashboard, or annotations per project convention. Avoid maintaining an ad-hoc list with no owners or periodic reviews.

### Setting Clear Deadlines

The team can establish policies such as:

- Owner acknowledges the ticket by the next business day.
- Tests covering high-risk flows are prioritized first.
- All quarantined items are reviewed every sprint or on a fixed cadence.
- Overdue quarantines are escalated to the module maintainer or CI lead.

These are policy examples; specific deadlines should match the team's risk tolerance and capacity. What matters is never letting quarantines linger indefinitely.

## 8. Tracking Flaky Tests with Metrics

Do not just count how many tests are currently quarantined. Track trends to see whether the problem is shrinking or growing:

- **Flake rate:** failures classified as flaky divided by total runs over a defined window.
- **Retry pass rate:** percentage of retries turning from fail to pass; used only as an investigative signal, not a pass criterion.
- **Quarantine count:** number of tests currently quarantined.
- **Quarantine age:** elapsed time from quarantine date to the present.
- **Time to repair:** elapsed time from detection to fix and restoration.
- **Repeat offender:** tests or modules where flakiness recurs repeatedly.
- **CI noise:** number of builds disrupted by unstable failures.

Example tracking table:

| Test | Runs | Flaky failures | Flake rate | Quarantine age | Owner |
|---|---:|---:|---:|---:|---|
| ExternalInventoryIT.rateLimit | 200 | 8 | 4% | 3 days | Team Inventory |
| OrderServiceTest.concurrentSubmit | 500 | 5 | 1% | 1 day | Team Orders |
| ReportWriterTest.usesTempFile | 300 | 0 | 0% | Restored | Team Reporting |

These numbers only illustrate formatting, not universal quality thresholds. Flake rates depend on counting methods and run counts; define them consistently before comparing across modules.

### Never Use Retry Passes to Hide Failures

Some CI systems support retrying failed tests. Retries can gather additional evidence or reduce temporary disruption, but the initial failure must still be recorded. If a retry passes, the outcome should be classified as `flaky/retried`, never reported as a clean pass.

Do not configure infinite retries or automatically retry all error types. For consistently reproducible business bugs, retries only delay regression detection. For tests calling external services, retries need bounded limits, backoff, and should only apply when the operation is safe to repeat.

## 9. Designing CI So Quarantines Remain Visible

The pipeline should clearly distinguish statuses:

| Status | Meaning | Impact on gate |
|---|---|---|
| Passed | Test ran and assertions succeeded | Counted as pass |
| Failed | Test failed consistently or is unclassified | Blocks per main test policy |
| Flaky/retried | First run failed, subsequent retry passed | Still logs warning and triggers investigation |
| Quarantined | Test temporarily outside the main gate | Does not block main gate, yet still runs in a separate lane |
| Skipped | Test was not executed | Not counted as pass |
| Infrastructure error | Runner or infrastructure failed to respond | Reported separately to distinguish from product bugs |

CI should archive JUnit XML reports, scrubbed logs, and retry metadata. Dashboards should display quarantined tests, last run outcomes, owners, and ticket age. If the quarantine job fails to run or hits an environment error, that status must also be visible; never treat "no report" as a passing test.

A reference pipeline:

~~~text
Pull request
    |
    v
Fast tests (main gate)
    |
    +----> Failed: block per policy
    |
    v
Integration tests (main gate)
    |
    v
Quarantine lane (non-blocking, still reported)
    |
    v
Aggregate results + alert owners
    |
    v
Merge decision per project policy
~~~

Not every quarantined test can be allowed to proceed to release. If a test protects a critical risk such as transactional correctness or access control, the team needs a compensating control or must keep the gate blocking until safety is proven. Decisions must be risk-based, not based solely on how annoying the test is.

## 10. When Should a Test Be Restored to the Main Gate?

A test should only leave quarantine when:

1. The root cause has been identified or an explicit control is in place.
2. The fix has been reviewed and accompanied by regression tests if needed.
3. The test runs stably across repetitions under the conditions that previously caused failure.
4. The test runs reliably both standalone and inside the suite.
5. The test runs reliably under parallel execution if the suite supports parallelism.
6. The separate CI lane records no abnormal failures over an agreed observation window.
7. The owner updates the ticket and removes the `quarantined` tag.

No single green run count fits every test. For low-risk tests, several clean runs across multiple jobs may suffice to confirm an obvious fix. For concurrency or critical infrastructure tests, require more runs, more seeds, or representative load. Write down acceptance criteria before evaluating results to avoid moving the goalposts after seeing the data.

After restoration, keep monitoring the flake rate. If the test turns unstable again, reopen the ticket or create a new issue linked to prior history.

## 11. Approaches to Avoid

| Practice | Problem | Better alternative |
|---|---|---|
| Repeatedly raising timeouts | Masks hung tasks or missing synchronization | Wait on conditions with sensible timeouts and investigate root causes |
| Retrying until green | Hides failures and undermines CI trust | Bounded retries, preserve initial failure, label as flaky |
| Deleting red tests | Loses regression protection | Keep the test, fix root cause, or quarantine responsibly |
| Marking `@Disabled` without a ticket | Nobody knows why the test was skipped | Quarantine tag, owner, issue, and separate lane |
| Quarantining an entire class/module | Removes far more evidence than necessary | Isolate only the exact test or minimal group |
| Treating quarantined tests as passing | Corrupts quality reporting | Separate status and explicit reporting |
| Using fixed sleeps | Depends on runner speed | Synchronize on conditions with timeouts |
| Weakening assertions to pass easily | Erodes the verification contract | Keep the oracle and fix the real cause |
| Immediately blaming CI | Overlooks races or shared state in code | Compare environments and perform controlled reproduction |

## 12. Example Workflow for Resolving a Flaky Test

Suppose `ExternalInventoryIT.rateLimit` occasionally fails with a timeout. It passes when run alone but intermittently fails when the suite runs in parallel.

An investigation workflow:

1. Save the CI run, commit SHA, logs, and parallel execution settings.
2. Run the test alone multiple times; results are stable.
3. Run the test class with parallel execution enabled; the failure reproduces.
4. Inspect fixtures and discover multiple tests share the same queue.
5. Confirm messages from other tests alter the consumer's outcomes.
6. Fix the fixture so each test uses a dedicated queue or unique correlation ID.
7. Re-run the test standalone, the full class, and the parallel suite.
8. If the test was quarantined, keep it in the separate lane for the agreed observation window.
9. Once stability criteria are met, remove the `quarantined` tag, update the ticket, and monitor post-restoration.

In this case, the root cause was a shared resource rather than rate-limit handling logic. Raising timeouts or adding retries alone would never resolve the conflict.

Another example: a test checking promotion expiry uses `LocalDate.now()` and fails near midnight. The fix is injecting a `Clock` into the logic and using `Clock.fixed` in tests, rather than leaving a test quarantined long-term when a small change makes it deterministic.

## 13. Integrating Flaky-Test Responsibility into Team Workflow

To prevent the situation where everyone sees a problem and nobody fixes it:

- Whoever spots it creates an issue with evidence and impact level.
- The module owner confirms whether it is a regression, flaky test, or environment error.
- Maintainers approve quarantine per policy and risk level.
- The owner investigates, fixes the root cause, and adds tests to prevent recurrence.
- Reviewers verify that assertions still protect the right behavior.
- The CI lead updates tags/lanes and dashboards if needed.
- The team reviews the quarantine list periodically and escalates overdue items.

For tests impacting data integrity, payments, security, or consistency, conduct a risk assessment before removing them from the main gate. If temporarily quarantined, define compensating controls and identify who holds authority to accept the risk.

## 14. Flaky Test Handling and Tracking Checklist

| Question | Sign of readiness |
|---|---|
| Has flakiness been verified? | Same revision and equivalent conditions yield inconsistent results |
| Have real regressions and broad environment failures been ruled out? | Evidence-based classification is documented |
| Are logs and reproduction conditions captured? | Test name, commit, runner, seed, and command are saved |
| Has the root cause been investigated? | Time, randomness, ordering, state, and resources were examined |
| Is quarantine genuinely needed? | Disruption is significant and risks were weighed |
| Is the quarantine narrowly scoped? | Only the minimal required tests are quarantined |
| Are there an owner, issue, and deadline? | Accountable person and review date are explicit |
| Does the test still run and report results? | Separate lane exists; results are never counted as pass |
| Do retries preserve failure evidence? | Initial failure is recorded; retries are bounded |
| Are restoration criteria defined? | Stable standalone, in suite, and in parallel where applicable |
| Is the test monitored after restoration? | Flake rate and recurrences are tracked |

## 15. Maintaining Trustworthy Feedback in TDD

TDD relies on red and green tests carrying real meaning. When flaky tests appear, the team must protect feedback reliability by investigating root causes instead of normalizing random failures. Quarantine can reduce short-term disruption, but it must be paired with an owner, issue, deadline, separate reporting, and restoration criteria.

A trustworthy test suite is not one that never experiences environment hiccups. It is one where the team can distinguish product defects, infrastructure errors, and nondeterminism; has the evidence to handle each category; and never lets quarantined tests disappear from maintenance responsibility. Once a test is fixed and returned to the main gate, the Red–Green–Refactor loop regains reliable feedback.
