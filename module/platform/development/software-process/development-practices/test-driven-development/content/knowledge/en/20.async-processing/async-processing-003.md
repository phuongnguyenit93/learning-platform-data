# Waiting on Conditions with a Deadline Instead of Fixed Guesses

In asynchronous processing tests, a task may complete after the initiating method has returned. For instance, an application puts a message onto a queue, and a worker processes the message and updates an order status. The test needs to wait for that status to appear before asserting the result.

Calling `Thread.sleep(2_000)` does not prove the task has completed. If the worker finishes early, the test wastes time; if the worker needs longer, the test still reads the state too early and fails. A more reliable approach is to **wait until the expected condition becomes true, with a maximum deadline**. The test checks repeatedly or awaits a completion signal, stops immediately once the condition is met, and reports a timeout if the deadline expires.

## 1. Why Do Fixed Waits Easily Create Flaky Tests?

`Thread.sleep(duration)` only asks the current thread to pause for at least the specified interval. It does not synchronize with the worker, does not guarantee the worker has run, and does not guarantee data has been written or made visible to the test thread by the time the sleep finishes.

Outcomes depend on CPU load, thread scheduling, network speed, service response times, and environment state:

- **Sleeping too briefly:** the test reads state before the worker finishes and fails randomly.
- **Sleeping too long:** the test is slow even when the task finishes almost instantaneously.
- **Varying load:** the test may stay green on a personal machine yet turn red in a heavily loaded CI environment.
- **No synchronization signal:** the test does not know whether the task is running, has finished, or has failed.
- **Hard-to-diagnose failures:** after the sleep ends, the assertion only shows the state is not right yet, without indicating whether the task timed out, errored, or never triggered.

A common example:

```java
service.submit(order);
Thread.sleep(2_000);

assertEquals(OrderStatus.PROCESSED, repository.findStatus(order.id()));
```

The test assumes two seconds are always enough. That assumption is not a synchronization condition and can break in any environment.

## 2. How Does Bounded Conditional Waiting Work?

A conditional wait typically has three elements:

1. **Condition to satisfy:** a state, result, or signal indicating the work has finished.
2. **Maximum deadline (timeout/deadline):** the time limit the test is willing to wait. When it expires, the test must fail clearly.
3. **Inspection method or signal:** periodic checking with an appropriate polling interval, or waiting on a completion signal such as a `Future`, `CountDownLatch`, or callback.

For example, a test can wait up to three seconds for an order status to become `PROCESSED`. If the status appears after 40 milliseconds, the test proceeds immediately; if it does not appear before the deadline, the test fails with a timeout.

The polling interval is how frequently the condition is checked, not how long the test must wait before starting. The deadline is the overall limit. Picking too tight a polling interval can create unnecessary load on the system under test; picking too wide an interval can make the test respond slowly after the condition has already become true.

## 3. Using Awaitility in JUnit 5

Awaitility is a Java library that helps write assertions for asynchronous conditions in a readable way. The following example waits for a status in a repository:

To run the example, add Awaitility to test dependencies alongside JUnit 5. The syntax below uses the `await()`, `atMost`, `pollInterval`, and `untilAsserted` APIs.

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;

import org.junit.jupiter.api.Test;

class OrderProcessingTest {
    @Test
    void eventuallyMarksOrderAsProcessed() {
        Order order = new Order("order-42");
        OrderService service = createService();

        service.submit(order);

        await()
                .atMost(Duration.ofSeconds(3))
                .pollInterval(Duration.ofMillis(25))
                .untilAsserted(() ->
                        assertEquals(
                                OrderStatus.PROCESSED,
                                service.findStatus(order.id())));
    }
}
```

`untilAsserted` runs the assertion repeatedly until it succeeds or times out. When the status becomes right early, the test proceeds right away; when three seconds pass without the right status, Awaitility reports a timeout error and preserves information about the unsatisfied condition.

The example uses `createService()` as an illustrative factory. In real tests, initialize the service with the test's dependencies, such as an in-memory queue or a broker used in integration tests. Ensure the worker has started and the test can safely observe state across threads.

### Checking a Boolean Condition

When you only need to wait for a simple flag or state, use `until`:

```java
await()
        .atMost(Duration.ofSeconds(2))
        .until(() -> future.isDone());
```

If you need to retrieve the result afterward, fetch it through an API with a timeout or verify the `Future`'s exception; do not merely check `isDone()` and ignore whether the task completed normally.

### Waiting for Multiple Conditions

If the behavior requires multiple observable changes, wait for a condition that reflects the final contract. For example, a processed order needs both `PROCESSED` status and a receipt ID. A single assertion block can be used:

```java
await()
        .atMost(Duration.ofSeconds(3))
        .untilAsserted(() -> {
            OrderResult result = repository.findResult("order-42");
            assertEquals(OrderStatus.PROCESSED, result.status());
            assertEquals("receipt-42", result.receiptId());
        });
```

The condition should reflect a complete business outcome. If a test only waits on an intermediate flag like "worker started", it may continue before the final effect is persisted.

## 4. Preferring Direct Future Waiting When the API Returns a Future

If an asynchronous method returns `CompletableFuture`, `Future`, or an equivalent type, use that completion signal directly. This is usually the most direct synchronization method because it avoids polling another state.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class ReportServiceTest {
    @Test
    void createsReportWithinTheAllowedTime() throws Exception {
        ReportService service = new ReportService();

        CompletableFuture<Report> future = service.createAsync("customer-7");

        Report report = future.get(3, TimeUnit.SECONDS);

        assertEquals("customer-7", report.customerId());
        assertEquals(ReportStatus.READY, report.status());
    }
}
```

`get(timeout, unit)` waits up to three seconds for the future to complete. If the task throws an error, the future completes abnormally and the test receives `ExecutionException`; if it does not finish in time, the test receives `TimeoutException`. Both are useful outcomes for diagnosis.

With `CompletableFuture`, you can use `orTimeout(...)` to attach a timeout to the future itself, but note that this completes the future with `TimeoutException`; it does not automatically stop the running background task. Cancelling or stopping tasks must be supported by the API and execution mechanism.

## 5. Waiting for Signals with CountDownLatch When an Event Is What Needs Verification

Sometimes a component does not return a future but invokes a callback or listener when work completes. In that case, `CountDownLatch` can serve as an explicit synchronization signal:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

class MessageHandlerTest {
    @Test
    void signalsWhenMessageHasBeenHandled() throws Exception {
        CountDownLatch handled = new CountDownLatch(1);
        AtomicReference<String> receivedId = new AtomicReference<>();
        MessageHandler handler = new MessageHandler(message -> {
            receivedId.set(message.id());
            handled.countDown();
        });

        handler.accept(new Message("message-9"));

        assertTrue(handled.await(2, TimeUnit.SECONDS),
                "Message was not handled before timeout");
        assertEquals("message-9", receivedId.get());
    }
}
```

`await` returns `false` if time runs out before the latch reaches zero. The latch also establishes a happens-before relationship between operations prior to `countDown()` and operations after `await()` returns successfully, allowing the test to observe data recorded by the callback. The example requires importing `assertEquals` and the `Message` and `MessageHandler` types representing the application's API.

A latch fits well when there is a specific completion event. If you need to wait for state that may appear later without a callback, conditional polling may be more suitable.

## 6. Setting Reasonable Timeouts

A timeout should reflect the bound the system under test must meet, plus a reasonable buffer for environmental variance. Do not pick an overly tight timeout just to make tests fast, nor set a very long timeout that masks deadlocks or non-completing bugs.

When choosing a deadline, consider:

- Normal processing time and acceptable variance.
- The test execution environment, such as CI on resource-shared machines.
- Dependent steps such as starting workers, connecting to a broker, or writing to a database.
- The time needed to surface real failures without letting the pipeline stall for long.
- The overall test suite budget and lower-level timeouts.

Define timeouts clearly in the test or in a well-named shared configuration. If a system has an internal SLA, use that requirement as a baseline. Test timeouts should not be interpreted as production performance guarantees if the test environment does not represent production load.

## 7. Choosing the Polling Interval and Observation Condition

The polling interval is a trade-off between responsiveness and checking cost. For a condition reading an in-memory variable, a short interval can be acceptable. For conditions querying a database or calling an endpoint, polling too frequently can generate heavy load and alter the very system under test.

Some principles:

- Make condition checks lightweight with no side effects on each poll.
- Use a polling interval only small enough for tests to react promptly within the deadline.
- If checking an external system, consider a larger polling interval or an event-notification mechanism.
- Ensure the read operation reflects the consistent state being verified; caches or lagging replicas can make results appear late.
- Do not re-send side-effecting commands on every poll check. Start the work once and only observe the outcome.

A bad example is calling `service.submit(order)` inside the polling condition. Each check would create another task. Call `submit` once before `await`, then wait for the status of that specific order.

## 8. Handling Timeouts and Asynchronous Errors Clearly

A timeout indicates the condition was not observed within the deadline. It does not necessarily tell you why. The task might never have been scheduled, might be stuck, might have failed, or might have completed without propagating its result to where the test reads.

When a test times out:

1. Check whether the worker actually received the work.
2. Check logs or task error states.
3. Check whether dependencies such as brokers, databases, or external services are responding.
4. Verify that the awaited condition is the right final state, not an intermediate state.
5. Verify that data shared across threads uses thread-safe structures or appropriate synchronization.
6. Ensure executors, workers, and test resources are closed or stopped after each test; a lingering background thread can hang the test suite or affect subsequent tests.

If the API provides a distinct error state, check for that failure instead of waiting endlessly for a success state. For instance, a job might end in `FAILED`; the wait condition should recognize both `COMPLETED` and `FAILED`, and the assertion should explain the business failure if the job failed.

## 9. Clocks and Deadlines

Measuring wait durations should rely on a monotonic clock, not a wall-clock calendar that can jump due to time synchronization or timezone changes. In Java, `System.nanoTime()` is suitable for measuring elapsed durations; `Instant.now()` represents a calendar timestamp.

The Awaitility library manages wait deadlines for tests. If writing a custom polling loop, compute the deadline using monotonic time and always re-check after sleeping:

```java
import java.util.concurrent.TimeUnit;

long timeoutNanos = TimeUnit.SECONDS.toNanos(3);
long deadline = System.nanoTime() + timeoutNanos;

while (!conditionIsSatisfied()) {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        throw new AssertionError("Condition was not satisfied before timeout");
    }

    long pollNanos = Math.min(
            TimeUnit.MILLISECONDS.toNanos(25), remaining);
    TimeUnit.NANOSECONDS.sleep(pollNanos);
}
```

This snippet only illustrates the mechanism; in regular tests, prefer a conditional-wait library already established and well understood in the project. A hand-written polling loop must also handle interrupts, exceptions during checks, and diagnostic details on timeout.

## 10. Anti-Patterns to Avoid

| Practice | Problem | Alternative |
|---|---|---|
| `Thread.sleep(2000)` then assert | Assumes fixed completion time | Wait on a condition with a deadline |
| Increasing sleep when CI turns red | Masks symptoms, slows the suite, still unreliable | Synchronize via Future, latch, or proper state polling |
| Waiting without a timeout | Test can hang indefinitely | Always set a finite deadline |
| Polling DB/API too aggressively | Adds load and interferes with the system under test | Increase interval or use completion events |
| Re-issuing commands on each poll | Creates multiple tasks or duplicate side effects | Trigger once, observe by identifier |
| Waiting only on a "started" flag | Test proceeds before the final outcome is ready | Wait for the final contract state or result |
| Swallowing worker exceptions | Test may time out while losing the root cause | Capture and assert task errors; propagate via Future/callback |
| Simply raising timeouts to turn tests green | May mask deadlocks or orchestration bugs | Find the root cause; set justified timeouts per requirements |

## 11. TDD Workflow for Asynchronous Behavior

1. **Define the completion condition.** Clearly state the state or event that proves the work finished.
2. **Choose the synchronization signal.** Prefer `Future` when the API returns one; use latches/callbacks for events; use polling when only state can be observed.
3. **Write a test with a deadline.** Set an appropriate timeout and assert the final outcome. Do not use fixed sleep to guess timing.
4. **Run Red.** Confirm the test fails because the behavior is not yet implemented or the task does not emit the required outcome.
5. **Implement Green.** Write minimal asynchronous handling so the condition is satisfied and errors propagate properly.
6. **Refactor.** Clarify task lifecycle, cancellation, error handling, thread safety, and state observability.
7. **Test failure branches.** Add tests for timeouts, processing errors, retries, cancellation, and duplicate message handling if part of the contract.

## 12. Checklist Before Completing an Asynchronous Test

- What final condition is the test waiting for?
- Is there a finite and justified deadline?
- Can we wait on a Future or event signal instead of polling?
- If polling, is the condition lightweight and free of side effects?
- Is the work initiated only once?
- Is data read after synchronization guarantees cross-thread visibility?
- When a task fails, can the test detect and report the underlying error?
- Is the timeout short enough to catch hangs yet wide enough for environment variance?
- Is the test repeatable and independent of execution order?

Waiting on conditions with a deadline makes asynchronous tests reflect the actual state of work. Tests proceed as soon as the condition becomes true and fail clearly when the deadline expires. Combining Futures, latches, or controlled polling with Red–Green–Refactor keeps feedback fast while avoiding reliance on timing guesses.
