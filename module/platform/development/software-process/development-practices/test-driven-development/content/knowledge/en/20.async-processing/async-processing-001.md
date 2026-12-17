# Separating Behavior Under Test from Execution Scheduling

Asynchronous processing allows work to be queued and executed later on another thread or process. This approach is useful when sending notifications, processing orders, running background tasks, or calling remote services. However, if tests must wait for a scheduler, executor, or system clock to execute work, results easily depend on machine speed, CI load, and scheduling order. Tests that use `Thread.sleep()` are often slow and flaky.

A testable design separates **business behavior** from **the mechanism that decides when and where work runs**. The logic for handling a message can be invoked directly in unit tests. The orchestration component accepts an `Executor` or scheduler via its constructor to control task submission. In tests, use a manual executor or fake scheduler to decide precisely when to run tasks. In production, an adapter connects to the real thread pool, queue, or scheduler.

In Test-Driven Development (TDD), this separation helps tests start from small, deterministic behavior. Teams can verify logic with JUnit 5 without waiting for background threads, then write separate tests for task submission, completion, failure, cancellation, or interaction with asynchronous infrastructure.

## Distinguishing Behavior from Execution Mechanism

An asynchronous processing flow typically has at least three responsibilities:

1. **Business behavior:** deciding what to do upon receiving data, such as confirming an order, calculating charges, or generating notification content.
2. **Orchestration:** deciding how work is dispatched, retried, cancelled, or completed.
3. **Execution infrastructure:** providing the actual thread pool, scheduler, message broker, or background service.

If all three responsibilities live inside a single method, tests may have to spin up a real executor just to verify a simple rule. Business errors and scheduling errors then become mixed together, making diagnosis harder as well.

For example, when an order is accepted, the system needs to send a confirmation email. The rules for building the email content and deciding the recipient are business behavior. Submitting the work to an executor is orchestration. The thread pool and mail server belong to infrastructure. Each part can be tested at the appropriate level.

| Part to test | Question | Typically suitable testing approach |
|---|---|---|
| Business behavior | Are the content and decisions correct? | Call the handler/service directly with concrete data |
| Orchestration | Is work dispatched or scheduled properly? | Manual executor or fake scheduler |
| Asynchronous result | Does the Future complete or report errors properly? | Control the executor, await the Future with a timeout |
| Infrastructure | Are the thread pool, broker, or adapter wired properly? | Integration tests with real infrastructure or a test environment |

Not every test needs to verify all three parts. Start from the test's purpose and bring in scheduling mechanisms only when that mechanism itself is what needs verification.

## Placing Processing Logic in a Directly Callable Handler

Suppose an application receives a request to send an order notification. The handler contains the behavior to perform and does not know whether the work is called from an HTTP thread, an executor, or a message broker consumer.

```java
public record OrderConfirmed(String orderId, String customerEmail) {}

public interface EmailGateway {
    void send(String recipient, String subject, String body);
}

public final class OrderConfirmationHandler {
    private final EmailGateway emailGateway;

    public OrderConfirmationHandler(EmailGateway emailGateway) {
        this.emailGateway = emailGateway;
    }

    public void handle(OrderConfirmed event) {
        if (event.orderId() == null || event.orderId().isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (event.customerEmail() == null || event.customerEmail().isBlank()) {
            throw new IllegalArgumentException("customerEmail is required");
        }

        String subject = "Order confirmation " + event.orderId();
        String body = "Order " + event.orderId() + " has been confirmed.";
        emailGateway.send(event.customerEmail(), subject, body);
    }
}
```

The handler can be tested directly. There is no need to create threads, wait for an executor, or start a scheduler to verify the email content and outbound data.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderConfirmationHandlerTest {
    @Test
    void sendsConfirmationToTheCustomer() {
        RecordingEmailGateway email = new RecordingEmailGateway();
        OrderConfirmationHandler handler = new OrderConfirmationHandler(email);

        handler.handle(new OrderConfirmed("order-42", "customer@example.test"));

        assertEquals(1, email.messages().size());
        assertEquals("customer@example.test", email.messages().get(0).recipient());
        assertEquals("Order confirmation order-42", email.messages().get(0).subject());
    }

    @Test
    void rejectsAnEventWithoutOrderId() {
        OrderConfirmationHandler handler =
            new OrderConfirmationHandler(new RecordingEmailGateway());

        assertThrows(
            IllegalArgumentException.class,
            () -> handler.handle(new OrderConfirmed(" ", "customer@example.test"))
        );
    }
}
```

`RecordingEmailGateway` is a simple test double that records messages for inspection. It replaces the email-sending boundary; it does not simulate an executor. Thus, tests verify the handler's behavior accurately without depending on an email service or thread scheduling.

## Injecting an Executor into the Orchestration Component

Java provides `Executor` to decouple where work is submitted from how it is executed. A dispatcher can accept an executor through its constructor:

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class AsyncOrderNotifier {
    private final OrderConfirmationHandler handler;
    private final Executor executor;

    public AsyncOrderNotifier(
        OrderConfirmationHandler handler,
        Executor executor
    ) {
        this.handler = Objects.requireNonNull(handler);
        this.executor = Objects.requireNonNull(executor);
    }

    public CompletableFuture<Void> dispatch(OrderConfirmed event) {
        return CompletableFuture.runAsync(() -> handler.handle(event), executor);
    }
}
```

In production, you can pass an `ExecutorService` configured with an appropriate thread count, queue, and rejection policy. In tests, pass a manual executor to hold tasks until the test explicitly runs them.

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.add(command);
    }

    int queuedTaskCount() {
        return tasks.size();
    }

    void runNext() {
        Runnable task = tasks.poll();
        if (task == null) {
            throw new IllegalStateException("no task is queued");
        }
        task.run();
    }
}
```

`ManualExecutor` does not create new threads. It simply stores `Runnable` instances and runs one task when the test calls `runNext()`. This is a tool for controlling execution timing, allowing orchestration verification without waiting on the operating system scheduler.

## Deterministically Testing Task Submission and Completion

With a manual executor, tests can verify that work has been submitted but has not yet run, then explicitly execute it and verify the outcome:

```java
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AsyncOrderNotifierTest {
    @Test
    void queuesNotificationAndCompletesAfterExecutorRunsIt() {
        ManualExecutor executor = new ManualExecutor();
        RecordingEmailGateway email = new RecordingEmailGateway();
        OrderConfirmationHandler handler = new OrderConfirmationHandler(email);
        AsyncOrderNotifier notifier = new AsyncOrderNotifier(handler, executor);

        CompletableFuture<Void> completion = notifier.dispatch(
            new OrderConfirmed("order-42", "customer@example.test")
        );

        assertEquals(1, executor.queuedTaskCount());
        assertFalse(completion.isDone());
        assertTrue(email.messages().isEmpty());

        executor.runNext();

        assertTrue(completion.isDone());
        completion.join();
        assertEquals(1, email.messages().size());
    }
}
```

The test actively controls when the task runs. Before `runNext()`, the future is not done and no email has been sent. After running the task, the future completes and the gateway records one message. There is no need for `Thread.sleep()` or guessing how long a thread pool will take to process it.

A manual executor runs tasks on the test thread itself, so it does not prove that code is safe under concurrent multi-threaded access. It verifies task submission and the behavior when the task executes. Contention, synchronization, and thread-safety properties require separate tests using thread-coordination primitives or controlled integration tests.

## Using a Direct Executor for Synchronous Logic Testing

In some cases, `Runnable::run` can be passed as an executor:

```java
Executor directExecutor = Runnable::run;
AsyncOrderNotifier notifier = new AsyncOrderNotifier(handler, directExecutor);

CompletableFuture<Void> completion = notifier.dispatch(event);
completion.join();
```

This executor runs the task immediately on the calling thread. It is useful when you want to verify processing outcomes through an asynchronous API without spawning threads. However, because the task executes immediately, tests cannot prove that the dispatcher actually defers or offloads work to another thread. Use `ManualExecutor` when you need to inspect state before and after a task is dequeued.

You should not replace every executor in every test with a direct executor. If the behavior under verification depends on parallelism, ordering, or thread isolation, a dedicated test is needed for those characteristics.

## Separating Scheduling Policy from the Real Scheduler

For work that runs after a delay or repeats on a schedule, separate the "when should it run" decision from the timer mechanism. The policy can compute wait durations as a pure function, while the scheduler receives the request and executes it later.

For example, an exponential retry policy can compute wait durations without creating any timer:

```java
import java.time.Duration;

public final class RetryDelayPolicy {
    private final Duration initialDelay;
    private final Duration maximumDelay;

    public RetryDelayPolicy(Duration initialDelay, Duration maximumDelay) {
        if (initialDelay.isNegative() || initialDelay.isZero()) {
            throw new IllegalArgumentException("initialDelay must be positive");
        }
        if (maximumDelay.compareTo(initialDelay) < 0) {
            throw new IllegalArgumentException("maximumDelay is too small");
        }
        this.initialDelay = initialDelay;
        this.maximumDelay = maximumDelay;
    }

    public Duration delayForAttempt(int attempt) {
        if (attempt < 1) {
            throw new IllegalArgumentException("attempt must be at least one");
        }

        long multiplier = 1L << Math.min(attempt - 1, 30);
        Duration calculated = initialDelay.multipliedBy(multiplier);
        return calculated.compareTo(maximumDelay) > 0
            ? maximumDelay
            : calculated;
    }
}
```

Testing the policy only requires inputs and outputs:

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class RetryDelayPolicyTest {
    private final RetryDelayPolicy policy = new RetryDelayPolicy(
        Duration.ofSeconds(2), Duration.ofSeconds(10)
    );

    @Test
    void increasesDelayAndCapsItAtMaximum() {
        assertEquals(Duration.ofSeconds(2), policy.delayForAttempt(1));
        assertEquals(Duration.ofSeconds(4), policy.delayForAttempt(2));
        assertEquals(Duration.ofSeconds(8), policy.delayForAttempt(3));
        assertEquals(Duration.ofSeconds(10), policy.delayForAttempt(4));
    }

    @Test
    void rejectsAttemptNumbersBelowOne() {
        assertThrows(IllegalArgumentException.class,
            () -> policy.delayForAttempt(0));
    }
}
```

No scheduler is started here. The test only guards the delay calculation rules. Note that a real retry policy may need jitter to avoid many clients retrying simultaneously; if jitter is present, inject a seeded random source or value-generating abstraction so tests remain deterministic.

## Testing Schedulers via a Replaceable Interface

When you need to verify that work is scheduled with a specific delay, define a small port:

```java
import java.time.Duration;

public interface TaskScheduler {
    ScheduledTask schedule(Duration delay, Runnable task);
}

public interface ScheduledTask {
    boolean cancel();
    boolean isCancelled();
}
```

The production adapter can implement the port using `ScheduledExecutorService`. In tests, use a scheduler that records delays and tasks, then execute them manually:

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

final class RecordingScheduler implements TaskScheduler {
    record Entry(Duration delay, Runnable task, ManualScheduledTask handle) {}

    private final List<Entry> entries = new ArrayList<>();

    @Override
    public ScheduledTask schedule(Duration delay, Runnable task) {
        ManualScheduledTask handle = new ManualScheduledTask();
        entries.add(new Entry(delay, task, handle));
        return handle;
    }

    List<Entry> entries() {
        return List.copyOf(entries);
    }

    void runEntry(int index) {
        Entry entry = entries.get(index);
        if (!entry.handle().isCancelled()) {
            entry.task().run();
        }
    }
}

final class ManualScheduledTask implements ScheduledTask {
    private boolean cancelled;

    @Override
    public boolean cancel() {
        if (cancelled) {
            return false;
        }
        cancelled = true;
        return true;
    }

    @Override
    public boolean isCancelled() {
        return cancelled;
    }
}
```

The fake scheduler does not measure real time. It stores delays and callbacks, allowing tests to invoke callbacks at the exact desired moment. For example, a component that schedules retries can be tested to verify that the second attempt is scheduled after four seconds and the callback does not run before the test requests it.

If you need to verify that tasks actually trigger after a wall-clock interval, you can build a fake scheduler with a virtual time concept and an `advanceBy(Duration)` method. Make sure the fake scheduler properly handles ordering of tasks with the same due time, cancellation, and tasks scheduled while another task is running. Avoid writing a large custom scheduler if an existing testing library already provides virtual time.

## Testing CompletableFuture and Error Handling

When an API returns a `CompletableFuture`, define its completion contract:

- The future completes normally when the work succeeds.
- The future completes exceptionally when the handler throws an error.
- Does cancellation propagate to the work, or does it only cancel waiting for the result?
- Are errors translated, or is the original exception type preserved?
- Are retries performed, and which component is responsible for retrying?

With a manual executor, errors can be tested without spawning threads:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class AsyncFailureTest {
    @Test
    void completesFutureExceptionallyWhenHandlerFails() {
        ManualExecutor executor = new ManualExecutor();
        OrderConfirmationHandler failingHandler = new OrderConfirmationHandler(
            new FailingEmailGateway()
        );
        AsyncOrderNotifier notifier = new AsyncOrderNotifier(failingHandler, executor);

        CompletableFuture<Void> completion = notifier.dispatch(
            new OrderConfirmed("order-42", "customer@example.test")
        );
        executor.runNext();

        CompletionException error = assertThrows(
            CompletionException.class,
            completion::join
        );
        assertEquals("email provider unavailable", error.getCause().getMessage());
    }
}
```

`FailingEmailGateway` is a test double that throws an exception according to the scenario. In real projects, consider verifying a domain exception type or stable error code instead of matching verbatim error messages if the message text is not part of the contract.

When awaiting a future executed by a real executor, use a wait timeout so tests do not hang indefinitely:

```java
completion.get(2, java.util.concurrent.TimeUnit.SECONDS);
```

This timeout is a test-safety bound and should not be used to assert that a scheduler must run after an exact number of milliseconds. Do not assert execution duration against tight bounds because machine and CI load can vary.

## Concurrency Testing Differs from Scheduling Testing

A manual executor helps control execution order, but it does not create genuine contention between multiple threads. If the goal is to detect race conditions, deadlocks, or synchronization bugs, purposeful concurrency tests are required.

Useful coordination tools in Java include:

- `CountDownLatch` to wait until one or more tasks reach a specific point.
- `CyclicBarrier` or `Phaser` to synchronize multiple threads across phases.
- `Future.get(timeout, unit)` to wait for a result with a bound.
- JUnit 5 `@Timeout` to protect tests from running indefinitely.
- `ExecutorService` with a controlled thread pool size to create contention scenarios.

For example, using a latch to confirm a task has entered the processing point:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class WorkerExecutionTest {
    @Test
    void workerSignalsWhenItReachesTheProcessingPoint() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);

        try {
            executor.submit(started::countDown);

            assertTrue(started.await(2, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
        }
    }
}
```

The timeout here only bounds waiting to detect hangs; it does not replace synchronization. Avoid using `Thread.sleep()` hoping a thread has reached a certain state; use a latch, barrier, or synchronization signal that directly represents the awaited point.

For hard-to-reproduce concurrency bugs, tools like jcstress may be more suitable than a standard unit test. Do not expect a handful of JUnit runs to prove a program is free of race conditions.

## Testing Cancellation, Retries, and Task Ordering

Orchestration behaviors can also be part of the contract. Test each rule separately:

**Cancellation before execution:** after calling cancel, the callback must not execute. A fake scheduler can keep the handle and let the test invoke the callback to verify it is skipped.

**Retry after failure:** when the handler fails, does the orchestration component schedule the next attempt with the right delay? The delay calculation policy should be tested independently of the scheduler.

**Attempt limit:** once the maximum number of attempts is reached, does the system stop retrying and report the final failure?

**Ordering:** if requirements mandate that tasks stay ordered, verify it at the promised boundary. Do not assume a thread-pool executor guarantees completion order merely because tasks were submitted in order.

**Duplicate handling prevention:** if a message broker can redeliver messages, test handler idempotency or the deduplication mechanism. Delivering the same message twice should not produce two side effects if the contract requires exactly-once business processing.

Do not bundle all of these scenarios into one large test. Each test should have one clear objective so that when it fails, the team knows which orchestration rule is broken.

## Distinguishing Handler, Dispatcher, and Adapter Tests

A practical test structure might include:

| Component | Dependencies in test | What to verify |
|---|---|---|
| Business handler | Fake/spy gateway or real domain objects | Business decisions, outbound data, validation |
| Dispatcher | Manual executor | Task is submitted, does not run before triggered, future completes properly |
| Retry coordinator | Recording scheduler and real policy | Attempt count, delays, cancellation, and retry limits |
| Executor/scheduler adapter | Test-configured executor or scheduler | Proper integration with infrastructure APIs, lifecycle, and shutdown |
| Integration flow | Real broker or runtime in a test environment | Serialization, delivery, ack/retry, and integration configuration |

This layering keeps most tests fast while still providing evidence for risks that only surface in real infrastructure.

## Common Mistakes

- **Using `Thread.sleep()` to wait for tasks:** tests become slow and unstable. Use a controllable executor/scheduler or synchronization signals.
- **Putting business logic inside lambdas that are hard to call directly:** tests must run the entire async machinery just to verify one rule. Extract a directly callable handler or service.
- **Using a direct executor and concluding concurrency is tested:** `Runnable::run` executes synchronously on the calling thread. It does not prove multi-threaded safety.
- **Checking only `isDone()` without inspecting the result:** a future can complete exceptionally or with wrong data. Verify the outcome or failure cause.
- **Waiting indefinitely on a future:** orchestration bugs hang the test suite. Use timeouts on wait operations and diagnose the root cause.
- **Assuming completion order matches submission order:** thread pools can execute in parallel. Only assert ordering if the contract specifies it and the design enforces it.
- **Mixing retry policy with timers:** tests have to wait for real time to verify delay calculations. Separate the policy into a pure function and the scheduler into an adapter.
- **Failing to test exceptions inside background tasks:** errors can be swallowed or fail to propagate to the Future. Clearly define where errors are recorded and forwarded.
- **Not cleaning up executors:** live background threads prevent the test suite from exiting or interfere with other tests. Close `ExecutorService` in `finally` or lifecycle hooks.
- **Using test doubles for everything:** fake schedulers can hide misconfiguration in real adapters. Add integration tests for critical infrastructure boundaries.
- **Testing thread details instead of behavior:** thread names or thread counts rarely belong to the business contract. Only assert them when operational requirements genuinely call for it.

## TDD Workflow for Asynchronous Processing

An asynchronous flow can be developed following this cadence:

1. **Choose a business behavior:** identify inputs, decisions, and outcomes to protect.
2. **Write handler tests:** invoke the logic directly and use a fake gateway to verify behavior.
3. **Red then Green:** implement the minimal handler until tests pass.
4. **Separate orchestration:** create a dispatcher that accepts an `Executor` or scheduler via its constructor.
5. **Write orchestration tests:** use a manual executor or recording scheduler to verify task submission and triggering.
6. **Verify asynchronous outcomes:** check Future success, failure, or cancellation according to the contract.
7. **Test necessary infrastructure:** use a real executor, broker, or scheduler in scoped integration tests.
8. **Refactor and clean up resources:** keep logic independent of scheduling mechanisms, close executors, and clear test state.

When reading an asynchronous test, ask yourself: is it verifying a business rule, task submission, a Future outcome, or infrastructure behavior? If one test tries to answer all of them at once, consider splitting it into smaller tests.

## Review Checklist

- [ ] Business logic can be called directly without starting an executor or scheduler.
- [ ] The orchestration component receives its executor/scheduler via constructor or parameter.
- [ ] Unit tests use a controllable executor or scheduler when verifying dispatch and execution timing.
- [ ] Tests do not use `Thread.sleep()` to guess when a task finishes.
- [ ] Futures are verified for both success and error outcomes according to the contract.
- [ ] Wait operations have timeouts to prevent hanging the suite.
- [ ] Concurrency tests use latches/barriers or appropriate tools rather than mistaking direct executors for concurrency.
- [ ] Retries, cancellation, ordering, and idempotency are tested if required by the system.
- [ ] Executors, schedulers, and background resources are cleaned up according to their lifecycle.
- [ ] Integration tests exist for properties that cannot be proven with test doubles.

## Conclusion

Separating the behavior under test from the scheduling mechanism makes asynchronous tests fast and deterministic. Put business logic into a directly callable handler, inject an `Executor` or scheduler into the orchestration component, and use manual executors and fake schedulers to control execution timing. Use Futures to verify results and errors, latches or barriers when concurrency needs testing, and reserve integration tests for real infrastructure. In TDD, each test layer should protect a clear contract; that way, the team can change execution mechanisms while keeping business behavior stable.
