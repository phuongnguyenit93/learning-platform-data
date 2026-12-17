# Controlling Executors, Schedulers, or Test Clocks When Possible

Testing asynchronous code is often hard to stabilize because outcomes depend on when a task runs, task ordering, system time, or future schedules. If a test has to wait with `Thread.sleep()`, it can run slowly and still fail randomly on a heavily loaded machine. In Test-Driven Development (TDD), a better approach is to pass execution and time mechanisms through controllable dependencies so the test actively decides when tasks run and what the current time is.

For the **Practicing Test-Driven Development with the Red–Green–Refactor Cycle** module, controlling `Executor`, schedulers, and `Clock` makes asynchronous tests fast, deterministic, and repeatable. This article guides you on injecting dependencies, using direct or queued executors in unit tests, building a manual scheduler for virtual time, fixing the clock with `Clock.fixed`, and using latches/timeouts when multi-threaded behavior genuinely needs verification.

## Why Do Time and Execution Schedules Need Control?

A piece of code may depend on several factors outside business logic:

- **Executor:** decides which thread a task runs on and when a worker picks it up.
- **Scheduler:** decides when a task executes after a delay or on a recurring schedule.
- **Clock:** provides the current instant to check expirations, deadlines, wait durations, or business dates.
- **Concurrency:** multiple tasks can run simultaneously, complete in an order different from submission order, or contend over the same state.

If a test uses a real executor, real scheduler, and system clock, results can vary with machine speed, CI load, timezone, or execution time. A test might have to wait several seconds just to check one branch of logic. When replacing these factors with controllable dependencies, tests can run tasks immediately, run tasks one by one on command, or advance the clock to a deterministic point.

The goal is not to simulate every characteristic of the operating system. Control the timing and scheduling factors that affect the behavior under test; reserve a small set of dedicated integration or concurrency tests to confirm the application works properly with real executors and schedulers.

## Injecting an Executor Instead of Creating Threads Inside Components

`Executor` is Java's simple abstraction for accepting a `Runnable` and deciding how to run it. Components should receive an `Executor` via constructor instead of calling `Executors.newFixedThreadPool(...)` themselves or implicitly relying on `ForkJoinPool.commonPool()`.

For example, a service that processes reports asynchronously:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record Report(String id, String content) {}

interface ReportRepository {
    Report load(String reportId);
}

final class ReportService {
    private final ReportRepository reports;
    private final Executor executor;

    ReportService(ReportRepository reports, Executor executor) {
        this.reports = reports;
        this.executor = executor;
    }

    CompletableFuture<Report> loadAsync(String reportId) {
        return CompletableFuture.supplyAsync(
                () -> reports.load(reportId), executor);
    }
}
```

`ReportService` only knows it needs an executor. The application can pass a production thread pool; unit tests can pass a direct executor or a queued executor. The repository is also a separate dependency so tests control the returned data.

### Using a Direct Executor for Asynchronous Completion Logic

For tests that only need to verify the outcome of a `CompletableFuture` pipeline, you can use an executor that runs tasks immediately on the calling thread:

```java
import java.util.concurrent.Executor;

final class DirectExecutor implements Executor {
    @Override
    public void execute(Runnable command) {
        command.run();
    }
}
```

JUnit 5 test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ReportServiceTest {
    @Test
    void returnsReportLoadedByRepository() {
        ReportRepository repository = id -> new Report(id, "ready");
        var service = new ReportService(repository, new DirectExecutor());

        Report result = service.loadAsync("R-42").join();

        assertEquals(new Report("R-42", "ready"), result);
    }
}
```

A direct executor helps test outcomes without spawning threads or waiting for a scheduler. However, it executes synchronously: `loadAsync` can complete before returning the `CompletableFuture`. Therefore, a direct executor **does not test** thread handoff, parallel execution, cross-thread visibility, or race conditions. Use it only when the goal is pipeline logic and result handling.

### Using a Queued Executor to Decide When Tasks Run

If you need to confirm a task was submitted but has not yet executed, use an executor that holds `Runnable` instances in a queue. The test calls `runNext()` or `runAll()` to allow tasks to execute at the exact desired moment.

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

final class QueuedExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.add(command);
    }

    boolean hasTasks() {
        return !tasks.isEmpty();
    }

    void runNext() {
        Runnable task = tasks.poll();
        if (task == null) {
            throw new IllegalStateException("no queued task");
        }
        task.run();
    }

    void runAll() {
        while (hasTasks()) {
            runNext();
        }
    }
}
```

Tests can observe state before and after the task runs:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class QueuedReportServiceTest {
    @Test
    void completesOnlyAfterExecutorRunsQueuedWork() {
        var executor = new QueuedExecutor();
        ReportRepository repository = id -> new Report(id, "generated");
        var service = new ReportService(repository, executor);

        var result = service.loadAsync("R-43");

        assertFalse(result.isDone());
        assertTrue(executor.hasTasks());

        executor.runNext();

        assertTrue(result.isDone());
        assertEquals(new Report("R-43", "generated"), result.join());
    }
}
```

A queued executor is very useful for verifying task submission, sequential processing order, or state before and after work executes. It does not simulate a real thread pool, worker limits, contention, or memory visibility. If those characteristics are part of the requirements, test them with a real executor in a separate test.

## Providing a Scheduler Through a Replaceable Port

`ScheduledExecutorService` supports running tasks after a delay or periodically. If a component creates its own scheduler, tests have trouble controlling when tasks trigger. You can define a small abstraction tailored to the application's needs:

```java
import java.time.Duration;

interface Cancellable {
    boolean cancel();
}

interface TaskScheduler {
    Cancellable schedule(Duration delay, Runnable task);
}
```

The production adapter implements the port with `ScheduledExecutorService`:

```java
import java.time.Duration;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

final class ExecutorTaskScheduler implements TaskScheduler {
    private final ScheduledExecutorService executor;

    ExecutorTaskScheduler(ScheduledExecutorService executor) {
        this.executor = executor;
    }

    @Override
    public Cancellable schedule(Duration delay, Runnable task) {
        if (delay.isNegative()) {
            throw new IllegalArgumentException("delay must not be negative");
        }
        var future = executor.schedule(task, delay.toNanos(), TimeUnit.NANOSECONDS);
        return () -> future.cancel(false);
    }
}
```

The application can manage the `ScheduledExecutorService` lifecycle in the composition root or dependency injection container. `ExecutorTaskScheduler` receives an externally managed scheduler; it does not shut down the shared executor itself. This prevents one component from accidentally shutting down a scheduler that other components still need.

## Building a Manual Scheduler for Tests

A manual scheduler stores tasks along with their due timestamps. Tests explicitly advance virtual time with `advanceBy(...)`; the scheduler runs tasks that have become due in order. There is no need to wait for a real clock or call `Thread.sleep()`.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

final class ManualTaskScheduler implements TaskScheduler {
    private static final class Entry {
        private final Instant dueAt;
        private final Runnable task;
        private boolean cancelled;
        private boolean completed;

        private Entry(Instant dueAt, Runnable task) {
            this.dueAt = dueAt;
            this.task = task;
        }
    }

    private Instant now;
    private final List<Entry> entries = new ArrayList<>();

    ManualTaskScheduler(Instant initialTime) {
        this.now = initialTime;
    }

    @Override
    public Cancellable schedule(Duration delay, Runnable task) {
        if (delay.isNegative()) {
            throw new IllegalArgumentException("delay must not be negative");
        }
        var entry = new Entry(now.plus(delay), task);
        entries.add(entry);
        return () -> {
            if (entry.cancelled || entry.completed) {
                return false;
            }
            entry.cancelled = true;
            return true;
        };
    }

    void advanceBy(Duration amount) {
        if (amount.isNegative()) {
            throw new IllegalArgumentException("amount must not be negative");
        }
        Instant targetTime = now.plus(amount);

        while (true) {
            Entry next = entries.stream()
                    .filter(entry -> !entry.cancelled && !entry.completed)
                    .filter(entry -> !entry.dueAt.isAfter(targetTime))
                    .min(Comparator.comparing(entry -> entry.dueAt))
                    .orElse(null);
            if (next == null) {
                now = targetTime;
                return;
            }
            now = next.dueAt;
            next.completed = true;
            next.task.run();
        }
    }

    int pendingTaskCount() {
        return (int) entries.stream()
                .filter(entry -> !entry.cancelled && !entry.completed)
                .count();
    }
}
```

This manual scheduler only supports one-shot tasks, which is enough for examples and simple schedule tests. If the application needs recurring tasks, extend the contract and fake to describe periods, missed-tick policies, task cancellation, and error handling. Do not assume a small fake fully simulates every semantic of `ScheduledExecutorService`.

### Testing That a Task Runs Only When Due

Example service scheduling reminders:

```java
import java.time.Duration;

record Reminder(String id, String message) {}

interface ReminderSender {
    void send(Reminder reminder);
}

final class ReminderService {
    private final TaskScheduler scheduler;
    private final ReminderSender sender;

    ReminderService(TaskScheduler scheduler, ReminderSender sender) {
        this.scheduler = scheduler;
        this.sender = sender;
    }

    Cancellable remindLater(Reminder reminder, Duration delay) {
        return scheduler.schedule(delay, () -> sender.send(reminder));
    }
}
```

Test using the manual scheduler and a sender that records reminders:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ReminderServiceTest {
    @Test
    void sendsReminderWhenScheduledDelayHasElapsed() {
        var scheduler = new ManualTaskScheduler(Instant.parse("2026-05-01T09:00:00Z"));
        var sent = new ArrayList<Reminder>();
        ReminderSender sender = sent::add;
        var service = new ReminderService(scheduler, sender);
        var reminder = new Reminder("REM-7", "Review the order");

        service.remindLater(reminder, Duration.ofMinutes(10));

        assertTrue(sent.isEmpty());
        assertEquals(1, scheduler.pendingTaskCount());

        scheduler.advanceBy(Duration.ofMinutes(9));
        assertTrue(sent.isEmpty());

        scheduler.advanceBy(Duration.ofMinutes(1));
        assertEquals(List.of(reminder), sent);
        assertEquals(0, scheduler.pendingTaskCount());
    }
}
```

The test runs instantaneously despite simulating a ten-minute interval. It checks the service contract: the reminder is not sent before it is due and is sent when the scheduler advances to the due time. The test does not measure operating system timing accuracy; that is the responsibility of the production adapter and can be verified at the integration level when needed.

### Testing Task Cancellation

The cancellation contract also needs testing if users can cancel a reminder:

```java
@Test
void doesNotSendReminderAfterCancellation() {
    var scheduler = new ManualTaskScheduler(Instant.parse("2026-05-01T09:00:00Z"));
    var sent = new ArrayList<Reminder>();
    var service = new ReminderService(scheduler, sent::add);
    var reminder = new Reminder("REM-8", "Check payment");

    Cancellable scheduled = service.remindLater(reminder, Duration.ofMinutes(5));

    assertTrue(scheduled.cancel());
    scheduler.advanceBy(Duration.ofMinutes(5));

    assertTrue(sent.isEmpty());
    assertEquals(0, scheduler.pendingTaskCount());
}
```

`cancel()` returning `true` only indicates that the manual scheduler accepted the cancellation request before the task completed. With a real scheduler, a task might already have started running before cancellation; `cancel(false)` does not interrupt an already-running task. If the application needs stronger guarantees, you must design a coordination mechanism or cancellation token within the task itself and test the corresponding race conditions.

## Injecting Clock to Test Time-Dependent Logic

Do not call `Instant.now()` or `LocalDate.now()` directly throughout business logic. Instead, accept a `Clock` externally and use `clock.instant()`, `LocalDate.now(clock)`, or `ZonedDateTime.now(clock)`. In production, pass `Clock.systemUTC()` or a clock in the business timezone; in tests, use `Clock.fixed(...)`.

Example checking access expiration:

```java
import java.time.Clock;
import java.time.Instant;

final class TrialAccess {
    private final Clock clock;

    TrialAccess(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

JUnit 5 test fixing the point in time:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TrialAccessTest {
    private static final Instant NOW = Instant.parse("2026-05-01T09:00:00Z");

    @Test
    void remainsActiveBeforeExpiration() {
        var access = new TrialAccess(Clock.fixed(NOW, ZoneOffset.UTC));

        assertFalse(access.isExpired(NOW.plusSeconds(1)));
    }

    @Test
    void expiresAtTheExactBoundary() {
        var access = new TrialAccess(Clock.fixed(NOW, ZoneOffset.UTC));

        assertTrue(access.isExpired(NOW));
    }

    @Test
    void isExpiredAfterTheDeadline() {
        var access = new TrialAccess(Clock.fixed(NOW, ZoneOffset.UTC));

        assertTrue(access.isExpired(NOW.minusSeconds(1)));
    }
}
```

`Clock.fixed` makes every test see the same instant regardless of when the test runs. The test also clarifies the boundary policy: this example treats access as expired at the exact instant `expiresAt`. If business rules require access to remain valid at that exact instant, update the condition and write tests demonstrating the rule clearly.

### Testing Dates and Timezones

If logic depends on calendar dates, the business timezone must be decided. `LocalDate.now()` without arguments uses the machine's default timezone, so the same test can produce different results on a laptop and in CI. Use `LocalDate.now(clock)` and construct clocks with an explicit `ZoneId`:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;

final class BillingPeriod {
    private final Clock clock;

    BillingPeriod(Clock clock) {
        this.clock = clock;
    }

    LocalDate currentBillingDate() {
        return LocalDate.now(clock);
    }
}

var billingClock = Clock.fixed(
        Instant.parse("2026-05-01T00:30:00Z"),
        ZoneId.of("Asia/Ho_Chi_Minh"));
```

The UTC instant above corresponds to the calendar date in Vietnam's timezone. For global business logic, store absolute instants as `Instant` when appropriate and convert to dates/timezones only at business boundaries that require a local calendar.

## Coordinating Clock and Scheduler

Clock and scheduler solve two related but distinct concerns. `Clock` answers "what time is it now?"; the scheduler answers "which task should run when its time comes?". Both can be injected if logic needs to inspect current time and schedule work.

Do not assume that changing a `Clock.fixed` will automatically make `ScheduledExecutorService` run tasks. A real scheduler uses operating system wait timers; the clock is just a source of timestamps read by application code. In unit tests, the manual scheduler has its own virtual time to drive tasks. If a test needs a single shared timeline, design an advanceable test clock and have the manual scheduler read from that same time source, or maintain a single `advanceBy` API driving both. Never mix a virtual clock with a real scheduler.

For periodic tasks, clearly specify whether the scheduler uses fixed-rate or fixed-delay:

- **Fixed-rate:** executions are scheduled at a steady cadence measured from the schedule start time. If one run takes too long, subsequent runs may be delayed or execute back-to-back depending on the API and executor.
- **Fixed-delay:** the delay is measured after the previous execution finishes.

The two policies behave differently when tasks run long. Choose according to business requirements and write tests for computing the next execution time, handling errors, and cancelling schedules. Do not merely check that the schedule method was called.

## When Should You Test with a Real Executor?

Direct executors and queued executors are great for logic, but they cannot uncover every concurrency bug. If requirements involve concurrent access, synchronization ordering, race conditions, or worker limits, some tests using a real `ExecutorService` are necessary.

Do not use `Thread.sleep()` to guess whether a task has finished. Use synchronization primitives such as `CountDownLatch`, `Semaphore`, `Future.get(timeout, unit)`, or `CompletableFuture.orTimeout(...)` to wait for meaningful conditions with a bounded timeout.

Example verifying two tasks can start concurrently on a two-worker thread pool:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class ExecutorConcurrencyTest {
    @Test
    @Timeout(5)
    void allowsTwoTasksToReachTheStartBarrierConcurrently() throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        var bothStarted = new CountDownLatch(2);
        var release = new CountDownLatch(1);

        Runnable task = () -> {
            bothStarted.countDown();
            try {
                if (!release.await(2, TimeUnit.SECONDS)) {
                    throw new AssertionError("release barrier timed out");
                }
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
                throw new RuntimeException(exception);
            }
        };

        try {
            var first = executor.submit(task);
            var second = executor.submit(task);

            assertTrue(bothStarted.await(2, TimeUnit.SECONDS));
            release.countDown();
            first.get(2, TimeUnit.SECONDS);
            second.get(2, TimeUnit.SECONDS);
        } finally {
            release.countDown();
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(2, TimeUnit.SECONDS));
        }
    }
}
```

The barrier lets the test wait until both tasks reach the starting point before allowing them to continue. The test has timeouts so it will not hang indefinitely if the executor runs only one worker or a task gets stuck. This is an example of verifying a real concurrency property; there is no need for this test style on every business branch. Multi-threaded tests can be environment-sensitive, so keep them few, with clear synchronization conditions and without arbitrary wait durations.

## Controlling Errors and Timeouts in Asynchronous Tasks

An asynchronous task can complete successfully, throw an exception, or fail to finish within the allowed time. Tests should verify the failure contract:

- When a `CompletableFuture` completes exceptionally, the caller receives the expected error type.
- Timeouts are distinguished from business errors if the two scenarios are handled differently.
- Cancelled tasks stop producing side effects if the contract requires cancellation.
- Errors in a periodic task have a defined policy: stop the schedule, continue next time, record the error, or transition to another state.
- Resources like executors, schedulers, and connections are closed by the proper owner.

For example, testing `CompletableFuture` failures can use a throwing repository and a direct executor so the test does not have to wait:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

class ReportServiceFailureTest {
    @Test
    void completesExceptionallyWhenRepositoryFails() {
        ReportRepository repository = id -> {
            throw new IllegalStateException("storage unavailable");
        };
        var service = new ReportService(repository, new DirectExecutor());

        assertThrows(CompletionException.class,
                () -> service.loadAsync("R-500").join());
    }
}
```

`join()` wraps the underlying exception in `CompletionException`; if an API returns `Future` and uses `get()`, errors are typically wrapped in `ExecutionException`. Tests should check the cause or published exception type if that is part of the contract. Do not catch all exceptions and turn them into a success result, as that can hide system failures.

## Managing Executor and Scheduler Lifecycles

Executors and schedulers typically hold threads or system resources. It must be clear which component creates and owns them:

- If the composition root or dependency injection container creates a shared thread pool, components receiving the executor should not call `shutdown()` themselves.
- If a test creates its own `ExecutorService`, the test must close it in `finally` or use appropriate resource management.
- Avoid mutable `static` executors shared across multiple tests because state and tasks can leak.
- Name threads and configure sensible worker counts so logs are easy to diagnose.
- Do not create a new thread pool per request if the design calls for a managed shared pool.
- On application shutdown, stop accepting new tasks, wait for required tasks to finish within a deadline, and then force shutdown if needed.

With JUnit 5, you can use `@BeforeEach` to create a test-specific executor and `@AfterEach` to shut it down. If a test needs to ensure resources have stopped, call `awaitTermination` with a timeout and assert the result.

## Common Mistakes When Testing Asynchronous Code

### Using `Thread.sleep()` to Wait for Results

Sleeping does not guarantee a task has finished; it only pauses the test for an interval. On slow machines, the task may not have run yet; on fast machines, the test still wastes time. Use a direct/queued executor, manual scheduler, latch, or future with timeout.

### Using `Clock.fixed` While Still Waiting on a Real Scheduler

A clock does not drive `ScheduledExecutorService` timers. Use a manual scheduler for virtual-time unit tests or a real scheduler in integration tests with clear wait conditions.

### Using a Direct Executor to Conclude Code Is Thread-Safe

A direct executor runs everything on the same thread and therefore never exposes race conditions or visibility issues. Dedicated concurrency tests with a real executor are required when those properties matter.

### Using a Queued Executor Without Draining the Queue

Futures will never complete if the test forgets to call `runNext()` or `runAll()`. Inspect queue state and complete futures explicitly.

### Sharing a Scheduler Across Tests

Pending tasks left over from a previous test can run during a subsequent test. Create a fresh manual scheduler for each test or provide a controlled reset operation.

### Failing to Test Cancellation Policies

Cancelling a `ScheduledFuture` does not guarantee a running task stops. Clarify whether an in-flight task is allowed to finish and test that exact contract.

### Forgetting to Shut Down Real Executors

Non-daemon threads can keep the JVM alive after tests finish. Always shut down test-created executors and await termination with a timeout.

### Relying on Unguaranteed Completion Order

Two tasks submitted in order A then B can finish in order B then A when running concurrently. If ordering is required, use a serialization mechanism or explicitly test the ordering contract; do not assume a thread pool preserves completion order.

## The Red–Green–Refactor Cycle for Asynchronous Code

You can apply TDD in the following sequence:

1. **Red – describe behavior and timing:** write tests for outcomes, pre/post-execution state, deadlines, or error responses. Identify which factors need control: executor, scheduler, or clock.
2. **Green – add injectable dependencies:** accept `Executor`, `TaskScheduler`, or `Clock` via constructor; implement minimal code to pass the test.
3. **Refactor – separate responsibilities:** separate business logic from thread management, timers, and OS APIs. Keep port contracts small and clear.
4. **Add edge cases:** cancelled tasks, exact boundary deadlines, dependency failures, slow tasks, or multiple tasks due simultaneously.
5. **Verify real concurrency when needed:** add a few tests with a real executor and synchronization primitives, complete with timeouts and cleanup.
6. **Confirm resource lifecycles:** ensure executors/schedulers are closed by the right owner and tests leave behind no threads or pending tasks.

Do not start by building a generic scheduler framework if the application only needs one-shot scheduling. Create an abstraction just sufficient for current behavior; expand when real requirements emerge for recurring schedules, cancellation, retries, or coordinating task groups.

## Practice Roadmap

| Stage | Exercise | Sign of completion |
| --- | --- | --- |
| 1. Inject Executor | Convert a `CompletableFuture` to take an executor via constructor | Unit tests run with a direct executor |
| 2. Control queue | Create a queued executor and manually run tasks one by one | Pre/post-execution states are observable |
| 3. Test schedules | Create a `TaskScheduler` port and manual scheduler | Tests advance virtual time without sleep |
| 4. Test deadlines | Inject `Clock` and use `Clock.fixed` | Tests verify rules before, at, and after deadlines |
| 5. Test errors/cancellation | Drive exceptions, timeouts, and cancellation | Error and cancellation behaviors match the contract |
| 6. Verify multi-threading | Use a real executor with latches/future timeouts | Tests verify essential concurrency properties and always clean up |
| 7. Production integration | Manage thread pools and schedulers at the composition root | No ad-hoc thread pools created and no resource leaks |

## Asynchronous Test Review Checklist

- Components accept executors, schedulers, or clocks as explicit dependencies when control is needed.
- Unit tests do not use `Thread.sleep()` to guess completion times.
- Direct executors are used only for logic that does not require verifying concurrency.
- Queued executors or manual schedulers allow tests to decide when tasks run.
- `Clock.fixed` is used for time-dependent logic and timezones are explicit.
- Real concurrency tests use latches/futures with timeouts and perform cleanup.
- Error, timeout, and cancellation behaviors are tested against the contract.
- Executors/schedulers have clear lifecycle ownership.
- Tests are independent, use deterministic data, and do not share pending tasks across tests.

Controlling executors, schedulers, and clocks turns time and execution schedules into testable dependencies. Direct executors help verify pipeline logic, queued executors and manual schedulers let tests drive task execution explicitly, and `Clock.fixed` makes deadline rules deterministic. By combining these unit tests with a targeted set of concurrency tests using real executors, teams can keep the Red–Green–Refactor loop fast while still validating the multi-threaded properties that truly matter.
