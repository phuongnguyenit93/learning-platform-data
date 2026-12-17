# Guiding Behavior When Responses Arrive Late or Out of Order

Asynchronous processing lets an application keep working while waiting for the network, a database, a queue, or a background task. In return, results do not necessarily appear immediately after the call, and completion order can differ from request submission order. A newer query can finish before an older query; a message can be redelivered; a request can time out while an external service keeps processing; or two tasks can update the same object concurrently.

In Test-Driven Development (TDD), these situations must be expressed as testable contracts. Tests must specify which response is still valid, which response is stale, when state transitions to loading or timeout, which operations are retried, and which side effects must occur only once. If a test merely runs a task and waits for a fixed interval, outcomes easily depend on machine speed and thread scheduling.

This article guides you on controlling asynchronous completion timing with controllable Futures, fake executors, and fake schedulers; testing out-of-order responses, timeouts, retries, cancellation, duplicate messages, and concurrent updates. The goal is to build fast, reproducible tests that pinpoint the exact failing condition.

## 1. Why Can Asynchronous Responses Arrive Late or Out of Order?

In synchronous processing, a call usually returns its result before execution continues. With asynchronous processing, a call may return a Future, callback, or task identifier while the work is still running.

For example, a user types search keywords sequentially: "java", "java test", and "java test async". The application sends three requests. The network may return results in this order:

1. The third request completes.
2. The first request completes.
3. The second request completes.

If the application displays every response in completion order, stale results can overwrite the latest result. For search, usually only the response for the latest request remains relevant. Yet in payments or order processing, we cannot simply discard all older responses: each response may represent a distinct transaction that requires reconciliation.

Scenarios to distinguish:

| Scenario | Example | Test question |
|---|---|---|
| Slow response | API has not returned yet | Is the waiting state preserved properly? |
| Out-of-order completion | Newer request returns before older request | Does the stale response overwrite newer state? |
| Duplicate response | Broker redelivers the same event | Is the business side effect executed twice? |
| Timeout | Wait deadline expires while task still runs | Is a late result applied erroneously? |
| Retry | First attempt fails transiently | Does it retry the right number of times at the right intervals? |
| Cancellation | User leaves the screen | Does a late callback still update the UI? |
| Concurrency | Two workers update the same record | Are updates lost or invariants violated? |

Do not lump all of these into a single "async" concept. Each scenario has a different contract and needs its own tests.

## 2. Defining the Contract Before Writing Tests

Before implementing callbacks or consumers, answer these questions:

- Which request is being processed? Is there a request ID, correlation ID, or version?
- Which responses are allowed to update the current state?
- If a response arrives after a timeout or cancellation, how should it be handled?
- If the same event arrives multiple times, should the system ignore it, return the prior result, or reprocess it?
- Must ordering be maintained system-wide, per aggregate, or not at all?
- Which errors qualify for retry, how many attempts at most, and is there an idempotency key?
- At what point are side effects performed, and what mechanism guarantees they happen only once?
- When two tasks compete, how is the winner/loser rule determined?

For example, on a search screen, the contract might be: only the response belonging to the latest request updates the list; stale responses are ignored; when a new request starts, loading state turns on; when the current request finishes, loading turns off.

For a payment command, the contract is different: each transaction has its own ID; responses must be matched to the right transaction; retries must use the same idempotency key; a result must not be ignored simply because another transaction started afterward.

## 3. Do Not Use Thread.sleep to Synchronize Tests

An easy-to-write but unreliable pattern is:

~~~java
service.startAsyncWork();

Thread.sleep(500);

assertEquals(expected, service.result());
~~~

This assumes the work will finish within 500 milliseconds. On fast machines, the test wastes time; on slow CI, the test can still fail. Raising the wait duration makes the test slower without making it reliable. Sleep also fails to prove a specific ordering between two callbacks.

Instead, tests must control the event that drives task progress:

- Use an incomplete CompletableFuture and complete it only when the test asks.
- Use a direct executor or queued executor to control callbacks.
- Use a fake scheduler to advance time without waiting on the real clock.
- Use CountDownLatch, Phaser, or barriers to synchronize threads at deterministic points.
- Use bounded timeouts only to keep tests from hanging indefinitely, never as a mechanism to create ordering.

A good test does not ask "how long to wait for a result?", it asks "when this result completes first, what must the state be?".

## 4. Creating a Replaceable Asynchronous Port in Tests

Pass asynchronous dependencies through a small interface. For instance, a search service does not need to know the concrete HTTP client:

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;

interface SearchGateway {
    CompletableFuture<List<String>> search(String query);
}
~~~

The production implementation can call an HTTP client. In tests, a fake gateway holds onto Futures so the test explicitly completes them.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;

final class ManualSearchGateway implements SearchGateway {

    private final Map<String, CompletableFuture<List<String>>> pending =
        new HashMap<>();

    @Override
    public CompletableFuture<List<String>> search(String query) {
        CompletableFuture<List<String>> future = new CompletableFuture<>();
        pending.put(query, future);
        return future;
    }

    void complete(String query, List<String> results) {
        pending.get(query).complete(results);
    }

    void fail(String query, Throwable error) {
        pending.get(query).completeExceptionally(error);
    }

    CompletableFuture<List<String>> futureFor(String query) {
        return pending.get(query);
    }
}
~~~

This fake uses no network and does not auto-complete Futures. The test decides when each response appears. Each test should create a fresh fake so Futures or state are never shared across tests.

In a real application, if the same query can be sent multiple times concurrently, keying the map by query alone is insufficient to distinguish requests. In that case, use a distinct request ID per call.

## 5. Using a Request ID to Discard Stale Responses

For a "latest result wins" flow, attach a monotonically increasing sequence number to each request. When the callback completes, update state only if its ID is still the current ID.

A sample implementation:

~~~java
import java.util.List;
import java.util.concurrent.Executor;

final class SearchState {
    final String query;
    final List<String> results;
    final boolean loading;
    final String error;

    SearchState(
        String query,
        List<String> results,
        boolean loading,
        String error
    ) {
        this.query = query;
        this.results = List.copyOf(results);
        this.loading = loading;
        this.error = error;
    }
}

final class LatestSearchController {

    private final SearchGateway gateway;
    private final Executor callbackExecutor;

    private long latestRequestId;
    private SearchState state =
        new SearchState("", List.of(), false, null);

    LatestSearchController(
        SearchGateway gateway,
        Executor callbackExecutor
    ) {
        this.gateway = gateway;
        this.callbackExecutor = callbackExecutor;
    }

    synchronized SearchState state() {
        return state;
    }

    void search(String query) {
        final long requestId;

        synchronized (this) {
            requestId = ++latestRequestId;
            state = new SearchState(query, List.of(), true, null);
        }

        gateway.search(query).whenCompleteAsync((results, error) -> {
            synchronized (LatestSearchController.this) {
                if (requestId != latestRequestId) {
                    return;
                }

                if (error != null) {
                    state = new SearchState(
                        query,
                        List.of(),
                        false,
                        error.getMessage()
                    );
                } else {
                    state = new SearchState(
                        query,
                        results,
                        false,
                        null
                    );
                }
            }
        }, callbackExecutor);
    }
}
~~~

The synchronization lock surrounds both incrementing the request ID and updating state. This prevents a race condition: an old callback checks that its ID is still current, then a new request starts before the old callback writes state. If the check and update are not atomic, a stale response could still overwrite newer state.

In UI applications, callbacks typically need to run on the UI executor. In tests, a direct executor can be passed so callbacks run immediately on the thread completing the Future:

~~~java
Executor directExecutor = Runnable::run;
~~~

A direct executor is suitable for testing response-selection logic. It does not fully simulate multi-threaded scheduling or memory visibility; genuine concurrency properties need separate synchronization tests.

## 6. Testing Out-of-Order Responses with Manually Controlled Futures

The first test verifies the waiting state before any response arrives:

~~~java
@Test
void remainsLoadingUntilCurrentSearchCompletes() {
    ManualSearchGateway gateway = new ManualSearchGateway();
    LatestSearchController controller =
        new LatestSearchController(gateway, Runnable::run);

    controller.search("java");

    assertTrue(controller.state().loading());
    assertEquals("java", controller.state().query);
    assertTrue(controller.state().results.isEmpty());

    gateway.complete("java", List.of("JUnit"));

    assertFalse(controller.state().loading());
    assertEquals(List.of("JUnit"), controller.state().results);
}
~~~

The next test completes the newer request before the older request:

~~~java
@Test
void ignoresOlderResponseWhenItArrivesAfterNewerResponse() {
    ManualSearchGateway gateway = new ManualSearchGateway();
    LatestSearchController controller =
        new LatestSearchController(gateway, Runnable::run);

    controller.search("java");
    controller.search("java async");

    gateway.complete("java async", List.of("Async TDD"));
    assertEquals(
        List.of("Async TDD"),
        controller.state().results
    );

    gateway.complete("java", List.of("Old result"));

    assertEquals("java async", controller.state().query);
    assertEquals(
        List.of("Async TDD"),
        controller.state().results
    );
    assertFalse(controller.state().loading());
}
~~~

This test directly describes the ordering under test. No sleep, no network, and no reliance on machine speed. If the implementation omits the request ID check, the old response overwrites the list and the test fails.

We also need to test the reverse ordering: the older request completes before the newer request. While the newer request is still pending, the stale result must not turn off loading for the newer request.

~~~java
@Test
void olderResponseDoesNotEndLoadingOfNewerRequest() {
    ManualSearchGateway gateway = new ManualSearchGateway();
    LatestSearchController controller =
        new LatestSearchController(gateway, Runnable::run);

    controller.search("first");
    controller.search("second");

    gateway.complete("first", List.of("stale"));

    assertEquals("second", controller.state().query);
    assertTrue(controller.state().loading());
    assertTrue(controller.state().results.isEmpty());
}
~~~

These tests guard both out-of-order directions. Testing only one direction could miss a bug where an old callback finishes while a new request has not yet returned.

## 7. Distinguishing Request ID, Correlation ID, and Version

Asynchronous systems often carry several types of identifiers. They are not interchangeable:

| Identifier | Purpose | Example |
|---|---|---|
| Request ID | Identifies a single request invocation | The second search request |
| Correlation ID | Links steps across the same business flow | Checkout spanning multiple services |
| Message/Event ID | Identifies a specific message | The OrderPaid event |
| Aggregate version/sequence | Identifies the version or update order of an object | Order version 12 |
| Idempotency key | Identifies retries of the same intent | Retrying a charge request |

For search, a request ID may suffice to decide which response is latest. For event processing, an aggregate version helps detect stale or missing events. For payments, an idempotency key prevents the provider from creating two transactions when the client retries.

Do not rely on bare timestamps as an absolute ordering. Clocks across machines can drift, multiple events can share the same timestamp, and creation time is not necessarily commit order. Sequences assigned by the aggregate or event source are usually more appropriate when business ordering is required.

## 8. Testing Out-of-Order Events by Version

Suppose an order projection receives versioned events. Event version 8 has already been applied; later, the consumer receives version 7 due to a retry or delayed delivery. The projection must not revert to stale data.

A simple processor:

~~~java
record OrderSnapshot(long version, String status) {}

record OrderEvent(long version, String status) {}

final class OrderProjection {

    private OrderSnapshot snapshot =
        new OrderSnapshot(0, "NEW");

    void apply(OrderEvent event) {
        if (event.version() <= snapshot.version()) {
            return;
        }

        snapshot = new OrderSnapshot(
            event.version(),
            event.status()
        );
    }

    OrderSnapshot snapshot() {
        return snapshot;
    }
}
~~~

Test:

~~~java
@Test
void ignoresEventWithOlderVersion() {
    OrderProjection projection = new OrderProjection();

    projection.apply(new OrderEvent(8, "PAID"));
    projection.apply(new OrderEvent(7, "SUBMITTED"));

    assertEquals(
        new OrderSnapshot(8, "PAID"),
        projection.snapshot()
    );
}
~~~

This example uses an "ignore older version" policy. It fits when each event carries enough data to build a snapshot or when the projection only needs the latest state. If events are deltas that must be applied sequentially, skipping a version can lose changes. In that case, receiving version 9 while at version 7 requires the consumer to detect the gap and wait, reload a snapshot, or request replay of the missing event.

Tests should distinguish:

- Version equal to current version: duplicate, do not apply a second time.
- Version lower than current: stale event, do not regress state.
- Next sequential version: apply.
- Version jump: detect gap according to the contract.
- Invalid version: reject or route to a dead-letter flow.

## 9. Testing Duplicate Delivery and Idempotency

Messaging systems typically provide at-least-once delivery. A consumer may receive the same message again if an acknowledgment is lost or a worker restarts. Therefore, business processing often needs to be idempotent: reapplying the same event does not cause its effect to happen again.

For example, a consumer tracks processed event IDs:

~~~java
import java.util.HashSet;
import java.util.Set;

final class PaymentEventHandler {

    private final Set<String> processedIds = new HashSet<>();
    private int receiptCount;

    void handle(String eventId) {
        if (!processedIds.add(eventId)) {
            return;
        }

        receiptCount++;
    }

    int receiptCount() {
        return receiptCount;
    }
}
~~~

Test:

~~~java
@Test
void processesSameEventOnlyOnce() {
    PaymentEventHandler handler = new PaymentEventHandler();

    handler.handle("evt-100");
    handler.handle("evt-100");

    assertEquals(1, handler.receiptCount());
}
~~~

This is only an illustrative fake. In production, the set of processed IDs must be stored durably and updated atomically alongside the business effect. An in-memory `Set` loses data on process restart and does not protect across multiple concurrent workers.

For payments, idempotency must be supported at the provider boundary or by a deduplication table with a unique key. Integration tests need to verify that the same idempotency key does not create two transactions or two effective records.

## 10. Testing Timeouts Without Waiting for Real Time

A timeout can mean two things:

- The client stops waiting and returns a timeout outcome.
- The background task actually stops or is cancelled.

These two are not equivalent. An HTTP request can time out at the client while the server keeps processing. Thus, a timeout does not automatically guarantee side effects have stopped.

To test deadline logic, inject a Clock and use fixed time. For example:

~~~java
import java.time.Clock;
import java.time.Instant;

final class DeadlinePolicy {

    private final Clock clock;

    DeadlinePolicy(Clock clock) {
        this.clock = clock;
    }

    boolean expired(Instant deadline) {
        return !clock.instant().isBefore(deadline);
    }
}
~~~

Test at the exact deadline instant:

~~~java
@Test
void deadlineIsExpiredAtItsExactInstant() {
    Instant deadline = Instant.parse("2026-12-15T10:00:00Z");
    Clock clock = Clock.fixed(deadline, ZoneOffset.UTC);

    DeadlinePolicy policy = new DeadlinePolicy(clock);

    assertTrue(policy.expired(deadline));
}
~~~

A fixed clock fits testing time conditions. If the application needs to test scheduled timeout callbacks, inject a scheduler and use a fake scheduler whose time can be advanced explicitly in tests. Never use Thread.sleep to wait for timers.

If production uses CompletableFuture.orTimeout, testing directly with real time is usually unnecessary for business logic. You can separate the timeout policy from the scheduling mechanism and test the scheduler adapter separately.

## 11. Testing Retries and Backoff with a Controllable Scheduler

Retries require an explicit policy:

- Which errors are retried: timeouts, transient network errors, HTTP 503?
- Which errors are not retried: invalid data, permission denied?
- Maximum number of attempts?
- By what rule does the wait interval grow?
- Is there jitter to prevent many clients from retrying simultaneously?
- Do retries preserve the same idempotency key?

Do not test retries by sleeping for real backoff intervals. Inject a scheduler or scheduling abstraction so tests explicitly execute scheduled tasks.

Example pure retry policy:

~~~java
import java.time.Duration;

final class RetryPolicy {

    private final int maxRetries;
    private final Duration initialDelay;

    RetryPolicy(int maxRetries, Duration initialDelay) {
        this.maxRetries = maxRetries;
        this.initialDelay = initialDelay;
    }

    boolean shouldRetry(int retriesSoFar, Throwable error) {
        return retriesSoFar < maxRetries
            && error instanceof TemporaryFailure;
    }

    Duration delayFor(int retryNumber) {
        long multiplier = 1L << Math.max(0, retryNumber - 1);
        return initialDelay.multipliedBy(multiplier);
    }
}
~~~

Test:

~~~java
@Test
void increasesDelayForEachRetry() {
    RetryPolicy policy =
        new RetryPolicy(3, Duration.ofMillis(100));

    assertEquals(Duration.ofMillis(100), policy.delayFor(1));
    assertEquals(Duration.ofMillis(200), policy.delayFor(2));
    assertEquals(Duration.ofMillis(400), policy.delayFor(3));
}
~~~

In production, bound both the retry count and total retry duration. With jitter, inject a seeded random source or fake generator so delay intervals remain testable. When retrying a command with side effects, keep the same idempotency key or use a deduplication mechanism to avoid executing twice.

## 12. Testing Cancellation and Late Callbacks

Cancellation is usually a request to stop caring about the result or to abort the task. Not every API can stop the actual work. CompletableFuture.cancel can mark the future cancelled, but does not guarantee an external HTTP server or worker has stopped processing.

In UI search, when the user starts a new search or leaves the screen, the controller can mark the old request invalid. Even if the old callback still runs, the request ID prevents it from updating state.

Tests can simulate:

1. Start request A.
2. Start request B.
3. Complete B.
4. Complete A afterward.
5. Verify state still reflects B.

This is also why you should not rely solely on calling cancel to guard against stale responses. Have an explicit validity check at the state update point.

For business commands such as payments or sending emails, cancellation after acceptance may not reverse side effects. Model cancellation states, compensation, or separate cancel requests per the contract; do not assume a cancelled callback means the business action never occurred.

## 13. Testing Executors and Thread Boundaries

Some bugs only surface when a callback runs on another thread. A direct executor helps test simple logic, but does not test thread switching or data contention.

You can use a single-threaded executor with a queue or a manual executor to control when callbacks run. A manual executor holding Runnables until the test calls runNext() lets you verify state has not changed before the callback executes.

For genuine multi-threaded tests, use synchronization primitives:

~~~java
CountDownLatch callbackStarted = new CountDownLatch(1);
CountDownLatch allowCallbackToFinish = new CountDownLatch(1);

ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    executor.submit(() -> {
        callbackStarted.countDown();
        allowCallbackToFinish.await();
        // Perform the update under test.
        return null;
    });

    assertTrue(callbackStarted.await(1, TimeUnit.SECONDS));

    // Assertions here run while the callback is blocked.

    allowCallbackToFinish.countDown();
} finally {
    executor.shutdownNow();
}
~~~

The timeout on await here is a bound so the test does not hang forever, not a way to create business delays. In real tests, inspect the task's Future, release latches in finally, and always shut down the executor to avoid thread leaks.

You can use Phaser or CyclicBarrier when synchronizing multiple workers at the same point. Never use Thread.sleep hoping another thread has reached the right position.

## 14. Testing Race Conditions with Deterministic Synchronization Points

Race conditions happen when outcomes depend on the interleaving order of operations. Running a test thousands of times may expose a bug, but is not the best way to express a contract.

Identify the point of contention and place a barrier so two tasks arrive there together. For example, two workers both read version 4 and then both attempt an update; the test should verify that only one update wins if optimistic locking requires it.

An integration test should:

- Open two independent transactions or persistence contexts.
- Ensure both read the same version before writing.
- Allow the first transaction to commit.
- Then have the second transaction attempt to commit stale data.
- Verify the conflict is detected and winning data is not overwritten.

Do not substitute a single shared Java object for a database transaction test if the goal is verifying database locks or isolation. Each layer needs tests for its own mechanism.

## 15. Message Ordering: Global or Per Key?

Not every system needs to preserve global ordering. Global ordering can reduce parallelism. Many systems only require ordering per key, such as all events belonging to the same order.

For example:

- Events for Order A must follow version order.
- Events for Order B can be processed concurrently with Order A.
- Messages sharing the same aggregate key are routed to the same partition or processing pipeline.
- Consumers check sequence numbers to detect missing or duplicate events.

Tests should verify ordering at the right scope:

| Scope | Contract |
|---|---|
| System-wide | Only use when business rules genuinely require global order |
| By aggregate key | Events for the same order follow version sequence |
| By request | Responses match the right request ID |
| No ordering required | Independent tasks can complete in any order |

If two tasks are independent, tests should not assume a specific completion order. Instead, verify both results and shared invariants.

## 16. Testing Asynchronous Errors and Exception Wrapping

Errors inside callbacks or CompletableFutures may be wrapped in CompletionException or ExecutionException. Tests should check the cause per the contract rather than assuming all layers throw the same exception type.

Example:

~~~java
CompletableFuture<String> future =
    CompletableFuture.failedFuture(
        new IllegalArgumentException("invalid input")
    );

CompletionException error = assertThrows(
    CompletionException.class,
    future::join
);

assertInstanceOf(
    IllegalArgumentException.class,
    error.getCause()
);
~~~

For services, verify state when a Future fails:

- Loading must end.
- Are previous results retained or cleared per the contract?
- Is the error represented as state or propagated to the caller?
- Is an error response from an older request ignored once a newer request has started?
- Are retries applied only to transient errors?

Do not let a failing callback leave state stuck in infinite loading. Nor should you display an error from an obsolete request on the current screen.

## 17. Testing That Side Effects Occur Only After Valid Completion

In asynchronous processing, a side effect may happen before the caller receives a response. For instance, a worker sends an email and then completes the Future. If the caller times out and retries, the email might be sent twice.

Define the boundary where side effects execute:

- Write state and an outbox event within the same transaction.
- Have the consumer mark the event ID as processed atomically with the business update.
- Send requests to external services with an idempotency key.
- Do not mark success before side effects are confirmed per the contract.
- If a side effect is irreversible, provide a compensation or reconciliation process.

Unit tests can verify the outbound gateway is called once per invocation. Integration tests must check real transactions, outboxes, or unique keys. Do not claim a system is exactly-once solely because a mock was verified once; usually you must combine at-least-once delivery with idempotent processing.

## 18. Common Mistakes When Testing Asynchronous Code

**Using Thread.sleep to wait.** Tests are slow and depend on machine speed. Use controllable Futures, executors, or schedulers.

**Testing only success responses.** Overlooks timeouts, failures, cancellation, and late responses. Write tests for all meaningful contract branches.

**Not associating responses with a request ID.** Stale results can overwrite fresh state. Check request ID or version before updating.

**Assuming cancel stops real work.** External work may still run. Guard the result-application point and use idempotency/compensation for side effects.

**Retrying all errors.** Permanent business errors get retried needlessly. Classify transient vs. non-retryable errors.

**Retries creating duplicate side effects.** Keep idempotency keys or deduplication keys stable across attempts.

**Assuming global ordering.** Unnecessarily restricts parallelism. Only enforce ordering at the scope required by business rules.

**Using a direct executor to conclude thread safety.** Direct executors test callback logic but do not simulate races. Add multi-threaded tests with barriers when needed.

**Failing to close executors.** Lingering threads can hang tests or interfere with other tests. Use try/finally and proper shutdown.

**Asserting overly specific exception messages.** Frameworks may wrap errors. Check exception types and causes against stable abstractions.

**Testing only with a mock broker.** Mocks do not prove partition ordering, acknowledgment, redelivery, or transactions. Add integration tests for those properties.

## 19. TDD Workflow for Late and Out-of-Order Responses

A workflow can proceed as follows:

1. **Describe the asynchronous contract.** Define request IDs, versions, timeouts, retries, cancellation, and duplicate policies.
2. **Write tests for incomplete states.** Verify loading or pending state.
3. **Control Futures in tests.** Complete with success or failure at moments chosen by the test.
4. **Write tests for reversed order.** Complete a newer request before an older one and verify stale responses do not overwrite.
5. **Write tests for duplicates and version gaps.** Verify idempotency or missing-event detection.
6. **Write tests for timeouts, retries, and cancellation.** Use fake Clocks/schedulers without waiting for real time.
7. **Implement validity checks.** Use request IDs, correlation IDs, sequences, or versions per contract.
8. **Verify side effects.** Confirm they do not execute twice and run only under valid conditions.
9. **Test concurrency at the right layer.** Use barriers, transactions, and real databases/brokers when needed.
10. **Refactor and re-run.** Keep tests independent of execution order or environment speed.

~~~mermaid
flowchart TD
    A["Define async contract"] --> B["Create controllable Future or scheduler"]
    B --> C["Test pending state"]
    C --> D["Test in-order completion"]
    D --> E["Test out-of-order responses"]
    E --> F["Test timeout, retry, and cancellation"]
    F --> G["Test duplicates and side effects"]
    G --> H["Implement request ID / version / idempotency"]
    H --> I["Test concurrency at the appropriate layer"]
    I --> J["Refactor and verify stable suite"]
~~~

## 20. Asynchronous Response Testing Checklist

Before finishing a change, verify:

- [ ] The contract clearly defines which responses remain valid.
- [ ] Requests and responses are matched via an appropriate request ID or correlation ID.
- [ ] Event ordering is protected at the right scope, e.g., per aggregate key.
- [ ] Tests control Futures instead of using sleep.
- [ ] Pending/loading states are verified before Futures complete.
- [ ] Newer responses arriving before older ones are not overwritten.
- [ ] Stale responses do not clear the loading state of newer requests.
- [ ] Duplicate events do not create repeated business side effects.
- [ ] Stale versions, duplicate versions, and missing versions are handled explicitly.
- [ ] Timeouts are not confused with external tasks having stopped.
- [ ] Retries are bounded, classify errors, and use deterministic backoff.
- [ ] Idempotency keys remain stable across retries.
- [ ] Cancellation and late callbacks are handled per the contract.
- [ ] Error callbacks do not leave state stuck or show stale errors.
- [ ] Executors, schedulers, and test resources are closed properly.
- [ ] Race conditions are tested with barriers or deterministic synchronization mechanisms.
- [ ] Integration tests verify brokers, databases, or real adapters when needed.

Reliable asynchronous testing starts with a clear contract for requests, responses, versions, timeouts, and side effects. Actively control when Futures complete, test both valid and out-of-order sequences, and guard updates with appropriate identifiers or versions. For duplicates, retries, and cancellation, verify business side effects rather than only Future state. When tests do not rely on sleep or machine speed, teams can reproduce failures and continue the Red–Green–Refactor loop with fast, stable feedback.
