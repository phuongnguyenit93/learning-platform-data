# Reviewing Duplicate Tests, Low-Value Tests, and Causes of Fragile Tests

In the **Test Suite Assessment** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, a good test suite must provide trustworthy signals about software behavior. As a test suite grows, cases verifying the same contract, cases checking only implementation details, cases no longer aligned with the product, or cases failing intermittently without code changes can appear.

Reviewing a test suite is not simply deleting tests that look alike. Some cases share similar data yet protect distinct boundary cases; some cases across multiple test layers verify different risks. Conversely, many passing tests do not necessarily mean the system is well protected if they all miss the same defect.

The goal of assessment is to keep tests that provide useful evidence, remove confirmed duplication, replace obsolete cases with suitable tests, and fix sources of unstable outcomes. This keeps the Red–Green–Refactor loop giving fast feedback while protecting important behavior.

## Assessing a Test Suite by the Value of Evidence

A test is valuable when it answers a specific question about software behavior. Before deciding to keep, merge, or delete, examine:

- **Protected contract:** which business rule, API, state, or interaction does the test verify?
- **Fault detection capability:** does the test fail when that behavior is altered wrongly?
- **Independence:** can the test run standalone without depending on order or data from another case?
- **Diagnosability:** when it fails, do the test name and assertions make clear what is wrong?
- **Cost:** are runtime, setup, cleanup, and maintenance proportional to value?
- **Relevance:** is the behavior still supported by the product, and do callers or users rely on it?

A test can be viewed as one piece of evidence for a concrete contract. If two tests verify the same contract via the same execution path and the same kind of assertion, one of them may be redundant. If they verify different boundaries, having similar data or names is not enough to declare them duplicates.

## Distinguishing Duplicate Tests from Complementary Tests

The following situations are easily confused:

| Category | Signs | How to assess |
|---|---|---|
| Exact duplicate | Same inputs, action, outcome, and execution path | Can merge or remove one case after confirming |
| Same contract, equivalent data variants | Multiple tests repeat the same rule without checking a new partition | Consider a parameterized test |
| Same code line, different behavior | Same method yet verifying different thresholds, errors, or states | Keep cases representing each behavior |
| Same rule across layers | Unit test checks logic; integration test checks real adapter or database | Usually not duplicates because evidence differs |
| Test checking internal details | Verifies private helper calls or internal ordering outside the contract | Consider replacing with assertions on meaningful outcomes |
| Test without remaining contract | Feature removed, API unsupported, and no caller needs compatibility | Can remove after verifying scope |

For example, three tests calculating a 10% discount for different subtotals can be written as one parameterized test. Each input is still checked individually, while shared setup and assertion are expressed once:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "100000, 10000",
        "150000, 15000",
        "200000, 20000"
    })
    void appliesTenPercentDiscount(
        long subtotal,
        long expectedDiscount
    ) {
        assertEquals(expectedDiscount, policy.discountFor(subtotal));
    }
}
~~~

The examples above verify the same calculation rule. However, tests below the threshold, right at the threshold, for negative values, and for rounding may protect distinct behaviors. They should not be deleted merely because they all call the `discountFor` method.

## How to Spot Duplicate Candidates

Candidates can be found using several combined signals:

- Test names are nearly identical or describe the same behavior.
- Setup, input data, and expected results are identical.
- Assertions repeat the same outcome along the same execution path.
- Tests sit at multiple layers without verifying any additional integration boundary.
- A new test was added without a clear rationale relative to existing tests.
- Runtime grows without protecting any additional contract or critical branch.

Coverage reports can help find tests passing through the same code region, yet do not prove they are duplicates. Two tests traversing the same line can verify different outcomes. Conversely, two tests with different coverage can still miss the same business rule.

When assessing, build a small table noting the test, contract, test layer, distinguishing data, and reason to keep. If you cannot articulate a test's unique value, it is a candidate for further review, not yet sufficient proof to delete immediately.

## When to Merge, Keep, or Delete?

**Merge** when multiple tests express the same rule with the same structure. Parameterized tests fit a group of inputs sharing one contract. Keep parameter names and data clear so when one case fails, reports show which input failed.

**Keep separate** when each test serves a distinct diagnostic purpose, verifies a different business branch, or sets up a distinct state. A test rejecting payment and a test releasing inventory after rejection may both relate to payment failure yet verify different contracts.

**Delete** once it is confirmed that the test no longer protects supported behavior, completely duplicates another test, or locks down a meaningless implementation detail. Before deleting, verify:

1. Has the feature or contract truly been removed?
2. Do any callers, customers, or integrated systems still depend on that behavior?
3. Does another test protect the same contract at the right layer?
4. Does the test cover a special compatibility, security, or regression case?
5. Would deleting the test reduce fault detection without a replacement check?

Do not delete a test simply because it is failing. A failing test may be exposing a product bug, unstable data, or a flaw in the test itself. Classify the root cause before deciding.

## Identifying Low-Value Test Cases

Some tests stay green yet contribute very little:

- Only verifying a getter returns the exact value just assigned on a simple object.
- Only verifying a mock was called exactly as the test configured it, without checking system behavior.
- Testing a removed class or API without compatibility requirements.
- Checking only a private detail or internal call order outside the contract.
- Having overly weak assertions, such as checking non-null when specific state or data needs confirmation.
- Remaining disabled or skipped long-term without an owner.
- Incapable of failing on a realistic defect that could occur.
- Using an oversized fixture and heavy setup to check only one tiny outcome.

A test checking only that an object is non-null can miss value bugs:

~~~java
@Test
void calculatesOrderTotal() {
    long total = pricing.total(order);

    assertNotNull(total);
}
~~~

If the contract requires a total of 180,000 VND, a specific assertion has far more value:

~~~java
@Test
void calculatesOrderTotalAfterDiscount() {
    long total = pricing.total(order);

    assertEquals(180_000, total);
}
~~~

Not every assertion must inspect the entire structure. Choose assertions just strong enough to distinguish right from wrong results per the contract. Avoid both extremes: assertions too weak to catch defects and overly detailed assertions locking down implementation.

## Coverage Does Not Replace Behavioral Assessment

Line coverage and branch coverage tell you which code was executed. They do not prove by themselves that tests verified the right outcome. A test can traverse every branch without useful assertions.

Mutation testing can add another perspective: the tool creates small intentional changes in code, such as flipping comparison operators or removing conditions. If tests remain green, the suite may not distinguish original behavior from altered behavior.

Mutation score is also not a sole goal. A mutation might not affect the contract or might be hard to trigger in the environment. Use results to find areas needing improvement, then identify missing assertions or business examples. Do not increase test count just to raise a metric without adding evidence.

## What Is a Fragile Test?

A fragile test often fails when changes occur that do not alter the behavior it is meant to protect. A flaky test can pass or fail across runs with the same code and nominal inputs.

The two concepts are related but not identical:

- Fragile tests are usually tied too tightly to structure, environment, or data.
- Flaky tests usually have non-deterministic results due to time, concurrency, network, shared state, or randomness.

A test can be both fragile and flaky. Find the underlying dependency causing failures rather than adding unconditional retries.

## Common Causes of Fragile Tests

| Cause | Symptom | Resolution |
|---|---|---|
| Order dependency | Test passes only when run after another test | Create fresh state and isolated cleanup per case |
| Shared state | Static fields, singletons, or caches hold data from prior runs | Reset or isolate instances, keys, and namespaces |
| Real time | Outcome depends on current date, hour, or expiration time | Inject `Clock` and use fixed time |
| Randomness | IDs, data, or order change each run | Inject seeded random source or ID generator |
| Asynchrony | Assertions run before worker finishes | Wait for signal or condition with timeout |
| Network and external services | Timeouts, rate limits, or unavailable services | Fakes, stubs, sandboxes, or contract tests at boundaries |
| Shared data | Fixed IDs or uncleaned database | Unique IDs, transactions, or isolated schemas |
| Timezone and locale | Test machines have differing configs | Set zone and locale explicitly |
| Asserting internals | Refactor preserving behavior breaks tests | Check public outcomes and contracts |
| Unreleased resources | Files, sockets, executors, or containers persist across tests | Use try-with-resources, teardown, and timeouts |

## Avoiding Real-Time Dependencies

A test calling system time directly can change outcomes when run at different times:

~~~java
@Test
void trialIsActive() {
    TrialPolicy policy = new TrialPolicy();

    assertTrue(policy.isActive());
}
~~~

If the trial has an expiration, test outcome depends on the day it runs. Inject `Clock` to fix the instant:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class TrialPolicyTest {
    @Test
    void trialIsActiveBeforeExpiry() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-03-01T00:00:00Z"),
            ZoneOffset.UTC
        );
        TrialPolicy policy = new TrialPolicy(clock);
        Instant expiresAt = Instant.parse("2026-04-01T00:00:00Z");

        assertTrue(policy.isActive(expiresAt));
    }
}
~~~

Additional cases can be written at exact expiration and past expiration to verify boundaries. Do not use `Thread.sleep` to wait for time to elapse. If the task is measuring elapsed execution duration, use a controllable monotonic ticker; if it is business scheduling, use a defined `Clock` and zone.

## Controlling Randomness and Identifiers

Random data is useful in production, yet can make failures hard to reproduce. If a test generates random IDs, log that ID in failure messages or inject an ID generator to control inputs.

~~~java
import java.util.function.Supplier;

final class OrderCreator {
    private final Supplier<String> idGenerator;

    OrderCreator(Supplier<String> idGenerator) {
        this.idGenerator = idGenerator;
    }

    Order create() {
        return new Order(idGenerator.get());
    }
}
~~~

In tests, supply a deterministic ID:

~~~java
@Test
void createsOrderWithGeneratedId() {
    OrderCreator creator = new OrderCreator(() -> "ORDER-TEST-1");

    Order order = creator.create();

    assertEquals("ORDER-TEST-1", order.id());
}
~~~

If testing a randomized algorithm, use a fixed seed so the sequence can be reproduced. Do not use the same seed to assume every library or version generates identical sequences unless the library's contract guarantees it.

## Testing Asynchrony Without Guessing Time

A common cause of flaky tests is calling `Thread.sleep` and assuming the task finished. Sleep only pauses the test thread; it does not confirm the worker finished processing.

You can wait for a completion condition using `CountDownLatch` and a timeout:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class NotificationWorkerTest {
    @Test
    void completesNotification() throws InterruptedException {
        CountDownLatch completed = new CountDownLatch(1);
        RecordingSender sender = new RecordingSender();

        NotificationWorker worker = new NotificationWorker(sender);
        worker.sendAsync("USER-10", completed::countDown);

        assertTrue(
            completed.await(2, TimeUnit.SECONDS),
            "notification did not complete before timeout"
        );
        assertEquals("USER-10", sender.lastRecipient());
    }
}
~~~

This example illustrates a worker accepting a completion callback. In applications using `CompletableFuture`, wait on the future with a finite timeout and inspect the result. In applications using schedulers or reactive streams, prefer framework test schedulers or virtual time to control logical time.

Timeouts do not make tasks run on time; they only prevent infinite hangs and provide a bound for CI environments. When timeouts occur, investigate the worker, deadlocks, configuration, or environment load rather than repeatedly increasing timeouts.

## Avoiding Tests Dependent on Networks and External Services

A unit test should not directly call a payment gateway, email server, or third-party API. Network responses vary by time, rate limits, and account configuration.

Place dependencies at adapter boundaries:

- Use fakes or stubs for business logic and response handling.
- Use sandboxes for select integration tests needing real protocols.
- Use contract tests to verify request/response against agreed contracts.
- Use E2E against real services only when that is the goal under verification and the environment permits.

If tests call external services, record request ID, endpoint, latency, and response for diagnosis. Do not use retries to hide connection failures or rate limits. A single retry can help distinguish transient errors, yet tests still need to report that the initial attempt failed.

## Reducing Coupling to Implementation Details

A test verifying every internal call often fails when structure is refactored, even when business outcomes are unchanged.

For example, if the goal is confirming an order is saved in `PAID` status, prefer reading the state via a repository or test API. Only verify that an internal method was called when that interaction itself is a critical contract, such as issuing a capture command to a payment gateway.

Signs a test is too coupled to implementation:

- Checking call counts on private helpers or intermediate methods.
- Verifying ordering of calls that has no meaning to callers.
- Mocking every collaborator, including simple calculators and value objects.
- Asserting on class names, object structures, or internal strings outside the API.
- A method-extraction refactor breaks many tests despite unchanged output.

Keep assertions at meaningful observable levels: return values, persisted state, emitted events, or contracted interactions with external systems.

## Test Data and Shared State

A test suite becomes fragile when cases share mutable data. For example, one test updates order status while another assumes the order is still `PENDING`. When running in parallel or changing order, results can vary.

Isolation principles:

- Create fresh objects and fixtures per case when cost is reasonable.
- Use unique IDs or isolated namespaces for database records.
- Delete only data created by the current test.
- Avoid static mutable collections and singletons storing test state.
- Set up and restore system properties, mocked environments, or global configurations.
- Use separate temporary directories for files.
- Close connections, mock servers, executors, and containers after use.

If using shared seed data, keep that data immutable. When a test needs modification, create a copy or isolated namespace rather than mutating fixtures used by other tests.

## Workflow for Investigating a Flaky Test

When a test flickers between green and red, do not alter expected values right away. Investigate in order:

1. **Gather evidence:** save logs, stack traces, run timestamps, data IDs, seeds, request IDs, and environment info.
2. **Run repeatedly:** determine failure frequency and see whether it fails standalone or only in the full suite.
3. **Try reordering and parallel runs:** look for shared state, order dependencies, or resource conflicts.
4. **Isolate external dependencies:** swap non-focal services with fakes/stubs to see if the failure disappears.
5. **Check timing and synchronization:** look for sleeps, timeouts, race conditions, system clocks, and incomplete callbacks.
6. **Check fixtures and cleanup:** ensure the test starts from a known state and leaves no data behind.
7. **Fix the root cause:** eliminate nondeterminism or clarify the contract, then re-run both standalone and related groups.
8. **Monitor after fixing:** confirm the test stays stable in CI rather than passing only on a developer machine.

If a test must be temporarily quarantined to keep the pipeline running, record the owner, reason, ticket, and review date. Quarantine is not a fix; a disabled test no longer provides protection. Avoid letting ignored test lists turn into unowned defect graveyards.

## A Repeatable Test Suite Review Workflow

Assess each test group step by step:

1. **Inventory:** group by feature, test layer, runtime, and pass/fail/skip status.
2. **Describe contracts:** note which behavior each test protects and why that behavior still matters.
3. **Find duplicates:** compare inputs, actions, expected outcomes, assertions, and dependency scope.
4. **Assess strength:** verify whether assertions distinguish right/wrong outcomes or merely check mocks or non-null values.
5. **Verify relevance:** cross-check against still-supported features, APIs, and callers.
6. **Classify decision:** keep, merge, rewrite, move layers, or delete after gathering evidence.
7. **Investigate fragile tests:** run standalone, repeatedly, in parallel, and inspect nondeterministic sources.
8. **Change in small batches:** avoid mass deletions or rewrites that obscure what reduced protection.
9. **Re-run appropriate suites:** verify outcomes and feedback times after changes.
10. **Record decisions:** state reasons for keeping/deleting, replacement contracts, and remaining risks.

Reviews should occur periodically or whenever test suite costs rise noticeably. Do not wait until builds become severely slow to act.

## Common Mistakes When Cleaning Up a Test Suite

- **Deleting tests because names look similar:** misses distinct boundary cases.
- **Relying solely on line coverage:** confuses code execution with behavior verification.
- **Merging everything into one parameterized test:** loses descriptive names or makes data hard to read.
- **Keeping a test just because it is green:** overlooks obsolete tests or weak assertions.
- **Deleting a failing test:** can hide a product defect.
- **Unconditional retries:** hides flaky tests and degrades CI signal.
- **Increasing timeouts without investigating:** masks race conditions or deadlocks.
- **Using fixed sleeps:** slows tests without guaranteeing synchronization.
- **Over-mocking:** tests mock setup instead of real behavior.
- **Using shared mutable fixtures:** creates order dependencies and parallel-run failures.
- **Open-ended quarantine:** gradually erodes suite protection coverage.

## Pre-Completion Review Checklist

- Each test has a clearly expressible goal and contract.
- Similar tests were compared by behavior, not just name or coverage.
- Critical boundary cases and error branches remain protected.
- Tests at multiple layers holding distinct value are kept for their proper purpose.
- Tests without remaining contracts are verified before deletion.
- Assertions check business outcomes or contracted interactions.
- Time, locale, zone, and randomness are controllable.
- Asynchronous tests wait on conditions with timeouts rather than guessing sleeps.
- Data and resources are isolated, with ownership-accurate cleanup.
- External services are controlled at adapter boundaries or sandboxes.
- Tests can run standalone, repeatedly, reordered, and in parallel as needed.
- Quarantined tests have owners and resolution deadlines.
- After merging or deleting, the suite still catches representative bugs.
- Runtime and diagnosability improved, or at least did not degrade unreasonably.

A quality test suite is not measured by test count or coverage percentage alone. It must retain examples distinguishing correct and incorrect behavior, repeat with stable results, and incur costs proportional to the evidence gained. When reviewing by contract, verifying before deleting, isolating nondeterministic sources, and fixing flaky tests at their root cause, teams can preserve fast, reliable feedback throughout Red–Green–Refactor.
