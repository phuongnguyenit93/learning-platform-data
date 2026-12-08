# Managing Executors, Schedulers, and Task Cancellation

When a Java application offloads work to another thread or runs tasks periodically, the challenge is not merely calling `submit(...)` or `schedule(...)`. You must answer: **who creates the thread pool, who is allowed to submit work, when does accepting work stop, how is running work canceled, and who is responsible for closing resources?** If these questions remain unclear, the application can leak threads, run work after a request ends, or fail to shut down cleanly during a new deployment.

In **Dependency Injection (DI)**, `ExecutorService` and `ScheduledExecutorService` are **infrastructure dependencies with a lifecycle**. Services can receive them via constructor to use them, while the **composition root** creates, configures, shares, and manages stopping them. This is practicing **Inversion of Control (IoC)**: business components never arbitrarily spin up unmanaged thread pools.

This lesson belongs to the **Concurrency and Asynchrony** chapter, focusing on managing executors, schedulers, and task cancellation. We will build a plain Java example using `Future`, `ScheduledFuture`, interruption handling, graceful shutdown, and testing with `CountDownLatch`, before connecting to DI containers, scopes, and lifecycles.

## 1. Distinguishing executors, schedulers, and tasks

An **Executor** is a component that accepts work for execution, separating *where work is requested* from *how work is run*. `ExecutorService` adds lifecycle management and operations such as `submit(...)` and `shutdown()`. `ScheduledExecutorService` supports delayed one-shot or periodic scheduling.

| Concept | Typical Java API | Responsibility |
| --- | --- | --- |
| Execute a task | `Executor.execute(Runnable)` | Requests execution; returns no handle |
| Execute with result or tracking | `ExecutorService.submit(Callable<T>)` | Returns `Future<T>` to obtain result, observe completion, or cancel |
| Schedule once | `ScheduledExecutorService.schedule(...)` | Returns `ScheduledFuture`, cancelable before or during execution |
| Run periodically | `scheduleAtFixedRate(...)`, `scheduleWithFixedDelay(...)` | Manages repeated executions until canceled, failed, or executor stops |
| Stop accepting new work | `ExecutorService.shutdown()` | Rejects new tasks; continues processing already-accepted tasks per executor policy |
| Forceful stop request | `shutdownNow()` | Attempts to interrupt running tasks and returns unstarted queued tasks |

A `Future` is a **handle for tracking a task**, not the thread itself. `future.cancel(true)` can send an interrupt signal to the executing thread, yet does not guarantee the task stops immediately. `future.get(timeout, unit)` only bounds **how long the caller waits for a result**; upon timeout, the task is not canceled automatically.

### A question of ownership

If `BookingMaintenanceService` receives an `ExecutorService` via constructor, the service **uses** the executor, but does not necessarily **own** it. The pool may also be serving `NotificationService` and `ReportService`. Thus, calling `executor.shutdown()` inside a business method can break other services trying to submit work.

**Recommended convention:** the composition root or a designated lifecycle-management component owns the pool; services only borrow it to submit tasks. If a factory creates a dedicated executor for a truly independent job, it must clearly define which factory/caller is responsible for closing that pool.

## 2. DI graph and the path of a task

```mermaid
flowchart TD
    Root["Composition root"] --> W["ExecutorService: worker pool"]
    Root --> S["ScheduledExecutorService: scheduler"]
    Root --> Store["BookingExpiryStore"]
    Root --> Clock["Clock"]
    W --> Service["BookingMaintenanceService"]
    S --> Service
    Store --> Service
    Clock --> Service
    Service --> Async["cleanupAsync(): Future"]
    Service --> Once["cleanupAfter(): ScheduledFuture"]
    Service --> Periodic["cleanupPeriodically(): ScheduledFuture"]
    Root --> Owner["ApplicationRuntime: owns lifecycle"]
    Owner --> Cancel["Cancel periodic schedules"]
    Cancel --> Stop["shutdown / awaitTermination / shutdownNow"]
```

The service **does not** call `Executors.newFixedThreadPool(...)` per request. It receives the executor, scheduler, repository, and clock from the wiring layer. Benefits include:

- Executor implementations or thread-pool policies can be swapped in application configuration without modifying business logic.
- Services share a pool **when sharing is intentional**; no hidden pools spawn behind constructors.
- There is a central point to measure work counts, control resources, and shut down the application.
- Unit tests can inject a controllable executor or a dedicated pool and close it cleanly.

**Wiring diagrams are not runtime call flows:** once a service is constructed, no task is necessarily running yet. Only when `cleanupAsync()` or `cleanupPeriodically(...)` is called is a task submitted to the pool. Track both proper executor wiring and whether tasks actually execute per policy.

## 3. Choosing scope by lifetime and shareability

Executors are usually resources that **outlive a single request**, because creating and tearing down thread pools per call incurs overhead and makes stopping hard to control. However, "sharing" makes sense only when the pool can handle the load and workload types of the services wired into it.

| Component | Commonly considered scope | Rationale and conditions |
| --- | --- | --- |
| Executor for application tasks | Application level | Reuses threads, bounds worker count; configure load and queue appropriately |
| Scheduler for triggering schedules | Application level | Maintains periodic tasks and shuts down cleanly in one place |
| Per-request data | Per request or task parameter | Never keep mutable `currentUser`/`requestId` in shared services |
| `Future` of a task | Tied to caller or task tracker | Caller can wait, cancel, or observe failures per contract |
| `ScheduledFuture` of periodic task | Schedule registrant and lifecycle manager | Must be canceled before closing scheduler or changing schedule config |
| Connections/file handles used by tasks | Per resource ownership policy | Closed/released when the task finishes; not identical to pool lifetime |

**Singleton does not mean thread-safe.** A service injected into multiple requests can be invoked concurrently. Never store `currentBooking` or `currentRequestContext` in mutable fields assuming the executor isolates data automatically. Pass immutable data into each `Runnable`/`Callable` and ensure shared repositories or collaborators have proper concurrency policies.

When using a fixed pool, remember `Executors.newFixedThreadPool(n)` has an unbounded queue that can grow indefinitely with submitted tasks. In production, consider bounding the queue, rejection policies or backpressure, timeouts, and load measurement via `ThreadPoolExecutor` or an appropriate library. **DI solves wiring authority, not safe pool capacity.**

## 4. Scheduler: how do fixed rate and fixed delay differ?

The two periodic scheduling methods have distinct semantics:

```java
// Schedule anchored to start timestamps, attempting to keep the target period.
scheduler.scheduleAtFixedRate(job, 0, 10, TimeUnit.SECONDS);

// Schedule anchored to when the previous run finished.
scheduler.scheduleWithFixedDelay(job, 0, 10, TimeUnit.SECONDS);
```

Suppose a task takes 15 seconds:

| Method | Target timestamps | What to understand |
| --- | --- | --- |
| `scheduleAtFixedRate` | Starts around 0, 10, 20, 30... seconds | When a run is slow, subsequent runs start late and may execute back-to-back to catch up |
| `scheduleWithFixedDelay` | Finishes, then waits 10 more seconds | Enforces a gap between runs; suitable when back-to-back execution is undesirable |

With `ScheduledThreadPoolExecutor`'s periodic methods, **consecutive executions of the same periodic task do not overlap**; if one execution exceeds the period, the next starts late. This **does not prevent other tasks** in the same pool from running concurrently when the scheduler has multiple threads.

When choosing a schedule:

- Use **fixed rate** when tracking wall-clock cadence and back-to-back catch-up after delays is acceptable.
- Use **fixed delay** when guaranteeing a cooling-off pause after each run completes.
- If you need calendar schedules like "02:00 daily in timezone X," neither API models timezones, DST, or civil calendars automatically; compute the next run time or use a dedicated scheduler.
- A periodic task should not block long if the scheduler must trigger other critical tasks. When offloading execution to a worker pool, design queue handling, overload behavior, and potential overlapping runs.

**Important:** if an execution of a periodic task throws an uncaught exception, subsequent runs are suppressed per the `ScheduledExecutorService` contract. Choose either a *fail-stop* policy with error monitoring, or catch/log errors inside each run to continue; never swallow exceptions silently and assume the job succeeded.

## 5. Plain Java example: one owner for both pool and schedules

This example builds a service that purges expired bookings. `BookingMaintenanceService` receives its dependencies via constructor and provides three operations:

1. `cleanupAsync()` submits a cleanup run to the worker pool.
2. `cleanupAfter(...)` schedules a one-shot cleanup via the scheduler.
3. `cleanupPeriodically(...)` registers repeated cleanup with **fixed delay**.

`ApplicationRuntime` retains periodic `ScheduledFuture` handles registered through the runtime, cancels them on stop, and owns shutting down both executors. This illustrates **ownership at the composition root**; the service exposes no pool-closing methods.

Create `ExecutorOwnershipDemo.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

interface BookingExpiryStore {
    int purgeExpired(Instant now);
}

final class InMemoryBookingExpiryStore implements BookingExpiryStore {
    private final Map<String, Instant> expiresAt = new ConcurrentHashMap<>();

    void add(String bookingId, Instant expiry) {
        if (bookingId == null || bookingId.trim().isEmpty()) {
            throw new IllegalArgumentException("Invalid bookingId");
        }
        expiresAt.put(bookingId, Objects.requireNonNull(expiry, "expiry"));
    }

    @Override
    public int purgeExpired(Instant now) {
        Objects.requireNonNull(now, "now");
        int removed = 0;
        for (Map.Entry<String, Instant> item : expiresAt.entrySet()) {
            if (!item.getValue().isAfter(now)
                    && expiresAt.remove(item.getKey(), item.getValue())) {
                removed++;
            }
        }
        return removed;
    }

    int size() {
        return expiresAt.size();
    }
}

final class BookingMaintenanceService {
    private final BookingExpiryStore store;
    private final ExecutorService workers;
    private final ScheduledExecutorService scheduler;
    private final Clock clock;

    BookingMaintenanceService(
            BookingExpiryStore store,
            ExecutorService workers,
            ScheduledExecutorService scheduler,
            Clock clock) {
        this.store = Objects.requireNonNull(store, "store");
        this.workers = Objects.requireNonNull(workers, "workers");
        this.scheduler = Objects.requireNonNull(scheduler, "scheduler");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    Future<Integer> cleanupAsync() {
        return workers.submit(() -> store.purgeExpired(clock.instant()));
    }

    ScheduledFuture<Integer> cleanupAfter(long delay, TimeUnit unit) {
        if (delay < 0) {
            throw new IllegalArgumentException("delay must be >= 0");
        }
        Objects.requireNonNull(unit, "unit");
        return scheduler.schedule(
            () -> store.purgeExpired(clock.instant()), delay, unit);
    }

    ScheduledFuture<?> cleanupPeriodically(
            long initialDelay, long delay, TimeUnit unit) {
        if (initialDelay < 0 || delay <= 0) {
            throw new IllegalArgumentException("Invalid delay");
        }
        Objects.requireNonNull(unit, "unit");

        return scheduler.scheduleWithFixedDelay(() -> {
            try {
                store.purgeExpired(clock.instant());
            } catch (RuntimeException error) {
                // Illustrative policy: log error and continue future runs.
                // Production needs proper logger, metrics, and alerting.
                System.err.println("Cleanup failed: "
                    + error.getClass().getSimpleName());
            }
        }, initialDelay, delay, unit);
    }
}

final class ApplicationRuntime implements AutoCloseable {
    private final BookingMaintenanceService service;
    private final ExecutorService workers;
    private final ScheduledExecutorService scheduler;
    private final List<ScheduledFuture<?>> recurring = new ArrayList<>();
    private boolean closed;

    ApplicationRuntime(BookingMaintenanceService service,
                       ExecutorService workers,
                       ScheduledExecutorService scheduler) {
        this.service = Objects.requireNonNull(service, "service");
        this.workers = Objects.requireNonNull(workers, "workers");
        this.scheduler = Objects.requireNonNull(scheduler, "scheduler");
    }

    BookingMaintenanceService service() {
        return service;
    }

    synchronized ScheduledFuture<?> startRecurring(
            long initialDelay, long delay, TimeUnit unit) {
        if (closed) {
            throw new IllegalStateException("ApplicationRuntime is closed");
        }
        ScheduledFuture<?> handle =
            service.cleanupPeriodically(initialDelay, delay, unit);
        recurring.add(handle);
        return handle;
    }

    @Override
    public void close() {
        synchronized (this) {
            if (closed) {
                return;
            }
            closed = true;
            // Do not schedule new runs; allow in-flight run to complete.
            for (ScheduledFuture<?> handle : recurring) {
                handle.cancel(false);
            }
        }
        stopGracefully(scheduler);
        stopGracefully(workers);
    }

    private static void stopGracefully(ExecutorService executor) {
        executor.shutdown(); // Reject new work.
        try {
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow(); // Attempt to interrupt running tasks.
                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    System.err.println("Executor did not stop completely");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}

final class CompositionRoot {
    private CompositionRoot() {
    }

    static ApplicationRuntime build(BookingExpiryStore store, Clock clock) {
        Objects.requireNonNull(store, "store");
        Objects.requireNonNull(clock, "clock");
        ExecutorService workers = Executors.newFixedThreadPool(2);
        ScheduledExecutorService scheduler =
            Executors.newSingleThreadScheduledExecutor();
        BookingMaintenanceService service =
            new BookingMaintenanceService(store, workers, scheduler, clock);
        return new ApplicationRuntime(service, workers, scheduler);
    }
}

public class ExecutorOwnershipDemo {
    public static void main(String[] args)
            throws InterruptedException, ExecutionException, TimeoutException {
        Instant now = Instant.parse("2026-01-01T12:00:00Z");
        Clock clock = Clock.fixed(now, java.time.ZoneOffset.UTC);
        InMemoryBookingExpiryStore store = new InMemoryBookingExpiryStore();
        store.add("BK-EXPIRED", Instant.parse("2026-01-01T11:00:00Z"));
        store.add("BK-ACTIVE", Instant.parse("2026-01-01T13:00:00Z"));

        // Composition root owns the pool and scheduler.
        try (ApplicationRuntime app = CompositionRoot.build(store, clock)) {
            Future<Integer> immediate = app.service().cleanupAsync();
            System.out.println("REMOVED " + immediate.get(2, TimeUnit.SECONDS));

            ScheduledFuture<Integer> oneShot =
                app.service().cleanupAfter(0, TimeUnit.SECONDS);
            System.out.println("SCHEDULED_REMOVED "
                + oneShot.get(2, TimeUnit.SECONDS));

            // Schedule one hour out; cancel before running to illustrate cancellation.
            ScheduledFuture<?> periodic =
                app.startRecurring(3600, 3600, TimeUnit.SECONDS);
            System.out.println("CANCELLED " + periodic.cancel(false));
            System.out.println("REMAINING " + store.size());
        } // Closes recurring handles, scheduler, and worker pool.
    }
}
```

Compile and run with JDK 8 or later:

```bash
javac ExecutorOwnershipDemo.java
java ExecutorOwnershipDemo
```

Expected output in a normal runtime environment:

```text
REMOVED 1
SCHEDULED_REMOVED 0
CANCELLED true
REMAINING 1
```

`Clock.fixed(...)` makes cleanup results independent of the wall clock. `cleanupAsync()` is submitted to the worker pool and awaited via `Future.get(2, SECONDS)`; `cleanupAfter(0, ...)` is executed once by the scheduler; the periodic task is scheduled one hour ahead and canceled before starting. Thus, the example **needs no `Thread.sleep(...)` to produce expected results**. On an overloaded machine, a timed wait can still expire; `TimeoutException` reports that the caller did not receive the result in time, not that the task was canceled.

In a real application, `InMemoryBookingExpiryStore` is only a learning adapter. Real data cleanup may require transactions, batching, time limits, safe re-entrancy, and cross-process coordination. `ConcurrentHashMap` supports atomic `remove(key, value)` per entry, yet does not replace consistent design for a multi-step workflow.

### A limitation of the ownership example

`ApplicationRuntime` manages schedules registered via `startRecurring(...)`. If other code calls `service().cleanupPeriodically(...)` directly, the runtime **does not separately track that handle**, even though closing the scheduler stops it from running indefinitely. In larger applications, **expose schedule registration only through the lifecycle-management component** or centralize registration so every schedule has a clear owner. `ApplicationRuntime` synchronizes `startRecurring` and the closed flag to avoid registering new schedules after the runtime closes.

`close()` cancels recurring handles with `cancel(false)`: it does not request interrupting an active run, then `shutdown()` waits for accepted tasks within a timeout. Upon timeout, `shutdownNow()` runs as a fallback; it only *attempts* to interrupt tasks and cannot guarantee threads stop immediately. The demo does not implement multi-stage server shutdown such as draining HTTP traffic, waiting on in-flight work, and closing connections; production servers must establish that sequence explicitly.

## 6. Task cancellation is cooperative, not a "kill thread" button

With `Future<?> handle`:

```java
boolean accepted = handle.cancel(false); // Cancel if possible, do not interrupt.
boolean mayInterrupt = handle.cancel(true); // Permit interrupt if already running.
```

The two options are not equivalent:

- **`cancel(false)`**: if the task has not started, attempts to prevent it from running. If already running, does not request an interrupt. Depending on state, `cancel(...)` may mark the future cancelled even while execution has not actually ended.
- **`cancel(true)`**: if the task is running, the executor may interrupt the executing thread. The task must **cooperate with interruption**, checking the flag or stopping at an interruptible wait point.
- Returning **`true` is not proof that the thread stopped**. To confirm cleanup finished, use coordination such as `CountDownLatch`, dedicated completion state, or shutdown management.
- `isCancelled()` and `isDone()` describe the future's state, not proving all task side effects were undone.

A task that cooperates with interruption:

```java
Runnable cancellableJob = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            // Do one short unit of work.
            // Sleep here is only for illustration.
            TimeUnit.MILLISECONDS.sleep(100);
        }
    } catch (InterruptedException interrupted) {
        // Restore interrupt flag if upper layers need to observe it.
        Thread.currentThread().interrupt();
    } finally {
        // Release resources owned by this task.
    }
};
```

`Thread.sleep(...)` here **illustrates an interruptible wait point**, not a test synchronization technique. In production, the task must define stopping state, resource cleanup, and non-reversible steps. Never catch `InterruptedException` and keep looping as if nothing happened: that swallows the stop signal.

**Important limitation:** an I/O call or external library may not respond promptly to interruption. Configure timeouts, client cancellation APIs, or resource-closing hooks per library contract; never rely solely on `cancel(true)`.

### `Future.get(timeout)` is not `cancel`

```java
Future<Integer> future = service.cleanupAsync();
try {
    Integer removed = future.get(2, TimeUnit.SECONDS);
    System.out.println(removed);
} catch (TimeoutException tooSlow) {
    future.cancel(true); // Explicit decision, if allowed by the contract.
}
```

When `get` times out, the task may still be running. Cancellation is a **caller decision** based on whether aborting the operation is acceptable. A task that already wrote data and then gets interrupted does not roll back that write automatically. Design idempotency, transactions, or compensation if business logic requires it.

When `get` throws `ExecutionException`, the `Callable`'s real exception is typically in `getCause()`. Once a future has been canceled, calling `get` can throw `CancellationException`. Distinguish these errors when designing job-status APIs.

## 7. Testing without sleep: results, schedules, and signaled cancellation

When testing async code, **do not guess that a task finishes in N milliseconds** and call `Thread.sleep(...)`. Use `Future.get(timeout)` to observe results, `CountDownLatch` to know when a task has started or exited, and close every pool created inside tests.

Create `ExecutorOwnershipDemoTest.java` **in the same directory** as the example file:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public class ExecutorOwnershipDemoTest {
    private static final Clock FIXED_CLOCK = Clock.fixed(
        Instant.parse("2026-01-01T12:00:00Z"), ZoneOffset.UTC);

    public static void main(String[] args) throws Exception {
        testIndependentApplicationRuntimes();
        testScheduledOnceAndRecurringCancellation();
        testAsyncFailureIsObservable();
        testCooperativeCancellation();
        System.out.println("ExecutorOwnershipDemoTest PASSED");
    }

    static void testIndependentApplicationRuntimes() throws Exception {
        InMemoryBookingExpiryStore first = new InMemoryBookingExpiryStore();
        InMemoryBookingExpiryStore second = new InMemoryBookingExpiryStore();
        Instant expiredAt = Instant.parse("2026-01-01T11:00:00Z");
        first.add("BK-1", expiredAt);
        second.add("BK-2", expiredAt);

        // Each test owns an isolated runtime, worker pool, and scheduler.
        try (ApplicationRuntime a = CompositionRoot.build(first, FIXED_CLOCK);
             ApplicationRuntime b = CompositionRoot.build(second, FIXED_CLOCK)) {
            int removed = a.service().cleanupAsync().get(2, TimeUnit.SECONDS);
            check(removed == 1, "A must remove one booking");
            check(first.size() == 0, "Store A must be empty");
            check(second.size() == 1, "A must not affect store B");
        }
    }

    static void testScheduledOnceAndRecurringCancellation()
            throws Exception {
        InMemoryBookingExpiryStore store = new InMemoryBookingExpiryStore();
        store.add("BK-3", Instant.parse("2026-01-01T11:00:00Z"));

        try (ApplicationRuntime runtime =
                 CompositionRoot.build(store, FIXED_CLOCK)) {
            ScheduledFuture<Integer> once =
                runtime.service().cleanupAfter(0, TimeUnit.SECONDS);
            check(once.get(2, TimeUnit.SECONDS) == 1,
                "Scheduler must run one-shot job");

            ScheduledFuture<?> recurring = runtime.startRecurring(
                3600, 3600, TimeUnit.SECONDS);
            check(recurring.cancel(false), "Must cancel unstarted schedule");
            check(recurring.isCancelled(), "Handle must report cancelled");
        }
    }

    static void testAsyncFailureIsObservable() throws Exception {
        BookingExpiryStore brokenStore = cutoff -> {
            throw new IllegalStateException("storage failed");
        };

        try (ApplicationRuntime runtime =
                 CompositionRoot.build(brokenStore, FIXED_CLOCK)) {
            Future<Integer> future = runtime.service().cleanupAsync();
            boolean observed = false;
            try {
                future.get(2, TimeUnit.SECONDS);
            } catch (ExecutionException failure) {
                observed =
                    failure.getCause() instanceof IllegalStateException;
            }
            check(observed, "Must observe task failure via Future");
        }
    }

    static void testCooperativeCancellation() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch exited = new CountDownLatch(1);
        Future<?> handle = null;

        try {
            handle = executor.submit(() -> {
                started.countDown();
                try {
                    // Wait indefinitely until interrupted: no guessing sleep.
                    new CountDownLatch(1).await();
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                } finally {
                    exited.countDown();
                }
            });

            check(started.await(2, TimeUnit.SECONDS),
                "Job must start before cancellation");
            check(handle.cancel(true), "Cancellation request must be accepted");
            check(exited.await(2, TimeUnit.SECONDS),
                "Job must exit upon interruption");
            check(handle.isCancelled(), "Future must report cancelled");
        } finally {
            if (handle != null) {
                handle.cancel(true);
            }
            executor.shutdownNow();
            executor.awaitTermination(2, TimeUnit.SECONDS);
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
javac ExecutorOwnershipDemo.java ExecutorOwnershipDemoTest.java
java ExecutorOwnershipDemoTest
```

Expected output:

```text
ExecutorOwnershipDemoTest PASSED
```

Tests in the example create **isolated executors** and clean them up afterward, preventing one test's leftover tasks from affecting the next. `CountDownLatch` ensures the test knows the task is waiting before calling `cancel(true)`, avoiding a race between "cancel before start" and "cancel while running." The `exited` latch proves the task actually left its execution block in this test, whereas `future.isCancelled()` only reflects the future's status.

Timeouts in tests are **wait bounds**, not "sleep long enough for the task to finish." Under heavy CI load, tight timeouts can fail due to system latency; adjust timeouts sensibly while keeping signal-based synchronization instead of blind `sleep`s.

## 8. Ordered shutdown: stop accepting, cancel, wait, then clean up

A typical shutdown flow:

```mermaid
flowchart TD
    A["Receive stop signal"] --> B["Stop accepting new requests or tasks"]
    B --> C["Cancel recurring jobs, spawn no new runs"]
    C --> D["executor.shutdown()"]
    D --> E{"awaitTermination succeeded?"}
    E -->|"Yes"| F["Close resource clients/pools last"]
    E -->|"No"| G["shutdownNow() - best effort interrupt"]
    G --> H["Wait further, record unstopped jobs"]
    H --> F
```

The actual order must reflect application dependencies. If workers still need the database client to finish accepted tasks, **do not close the database before workers finish**. If a periodic scheduler submits work to the worker pool, **stop the scheduler first**, then shut down workers.

`shutdown()` **does not wait** for the pool to finish stopping: it transitions the executor to reject new work. Use `awaitTermination(timeout, unit)` to wait with a bound. `shutdownNow()` typically interrupts running workers and returns unstarted tasks, yet uncooperative tasks can continue running. Observe timeout conditions rather than logging "cleanly stopped" without proof.

If the coordinating thread is interrupted while waiting, normally trigger emergency shutdown and **restore the interrupt flag** with `Thread.currentThread().interrupt()`. The sample illustrates this principle in `stopGracefully(...)`.

**Canceled `ScheduledFuture`s should not linger in the queue forever.** On `ScheduledThreadPoolExecutor` specifically, `setRemoveOnCancelPolicy(true)` removes canceled tasks from the queue promptly. That is an implementation-class configuration, not a method on all `ScheduledExecutorService`s; it is useful when an application creates and cancels many long-delay schedules.

## 9. Errors, timeouts, and overload must not be hidden

Async execution means exceptions do not necessarily appear at `submit(...)`. A throwing `Callable` usually surfaces as `ExecutionException` from `Future.get()`; if the caller never retrieves the result or uses another observation mechanism, failures can go unnoticed in monitoring.

For periodic jobs:

- **Fail-stop:** let exceptions escape `Runnable` so subsequent runs halt, then monitor `ScheduledFuture`/errors. Suitable when continuing could cause harm.
- **Controlled continuation:** catch exceptions, log/metric/alert, and allow future runs to proceed. The `cleanupPeriodically(...)` sample uses this style; in production, do not rely solely on `System.err`.
- **Retries:** require an explicit policy for retry count, backoff, idempotency, and distinguishing transient from permanent failures. `scheduleWithFixedDelay` **is not automatically** a safe retry policy for every task.

Pools can also experience **overload**: queued tasks pile up, latency climbs, and memory grows. Suitable responses include bounding queues, failing fast, throttling producers, or backpressure. Never increase thread counts indefinitely to "fix" tasks blocking on databases or networks.

**Same-pool deadlock** can also happen easily: Task A runs on a single-threaded executor, submits Task B to that very same executor, and calls `B.get()`; B has no thread to run because A holds the worker waiting for B. Avoid blocking inside tasks on subtasks in an under-provisioned pool; compose asynchronously or isolate executors by workload class where appropriate.

## 10. Request context does not follow threads automatically

A service may handle many requests concurrently. Never store current-request info in mutable singleton fields:

```java
// Anti-pattern: later requests can overwrite the previous request's value.
class UnsafeAsyncService {
    private String currentUser;

    void run(String userId, ExecutorService executor) {
        currentUser = userId;
        executor.submit(() -> System.out.println(currentUser));
    }
}
```

Replace with a **snapshot of the data needed for the task**:

```java
void run(String userId, ExecutorService executor) {
    final String capturedUser = java.util.Objects.requireNonNull(userId);
    executor.submit(() -> System.out.println(capturedUser));
}
```

A `ThreadLocal` attached to the request-handling thread **does not automatically appear on executor worker threads**. If you need to carry correlation IDs, tenant info, or security context, pass scoped data explicitly into the task or use library/framework-supported context propagation, ensuring cleanup so information never leaks to the next task on the same worker.

Specifically, with request-scoped beans or transaction resources, **never retain an object valid only during the request** and use it after the request ends. Offloading execution to an executor does not extend the lifetime of short-lived dependencies.

## 11. `CompletableFuture` and framework async mechanisms

`CompletableFuture` lets you build async pipelines:

```java
java.util.concurrent.CompletableFuture<Integer> result =
    java.util.concurrent.CompletableFuture.supplyAsync(
        () -> store.purgeExpired(clock.instant()), workers);
```

Here, the executor is **passed explicitly**. If you call `supplyAsync(...)` without supplying an executor, Java normally uses `CompletableFuture`'s default execution facility (commonly `ForkJoinPool.commonPool()` under standard conditions). That can execute work outside your application-configured pool; avoid relying on defaults when tasks require quotas, observability, context, or clear shutdown rules.

**`CompletableFuture.cancel(true)` does not carry the same interrupt guarantee as `Future` from `ExecutorService.submit(...)`.** By `CompletableFuture`'s contract, `mayInterruptIfRunning` has no effect on interruption when its implementation does not use interrupts to control execution. Canceling a stage also does not mean upstream tasks or side effects stopped. Design a dedicated cancellation mechanism if running tasks must genuinely be halted.

In a DI framework, executors can be lifecycle-managed beans/bindings, schedulers can be registered via annotations or configuration modules, and the runtime may offer its own propagation, retry, and shutdown hooks. **Those are framework-specific features.** The general rules remain: identify **who owns the pool, who submits work, when to cancel, and who closes resources**.

## 12. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Service creates `newFixedThreadPool(...)` per request | Thread leaks, hard to monitor and stop | Inject executor; composition root owns the pool |
| Service borrows executor and calls `shutdown()` | Other services can no longer submit work | Only the owner performs shutdown |
| Calling `shutdown()` alone and assuming tasks stopped | Tasks keep running; resources close prematurely | `awaitTermination` with timeout, fallback, and monitoring |
| `future.get(timeout)` expires and is ignored | Task may keep consuming resources | Decide cancellation/monitoring per business contract |
| Trusting `cancel(true)` always interrupts I/O | Tasks may ignore interrupts | Timeouts and dedicated cancellation APIs |
| Catching `InterruptedException` and continuing silently | Stop signal is lost | Clean up and restore interrupt flag when appropriate |
| Periodic scheduler throws uncaught exceptions silently | Schedule halts with nobody noticing | Explicit logging/metrics/fail-stop policy |
| Using fixed rate for slow jobs without understanding cadence | Runs pile up back-to-back after delays | Choose fixed delay or coordinate load as needed |
| Submitting unbounded tasks to a fixed pool with unbounded queue | Rising latency and memory usage | Capacity planning, bounded queues, backpressure |
| Singleton field storing `currentRequest` | Request data mixes across tasks | Pass an isolated snapshot to each task |
| Testing async using `Thread.sleep(...)` | Flaky, machine-speed dependent | `Future.get(timeout)`, latches, completion signals |
| Closing the database before workers stop | Tasks fail accessing closed resources | Establish teardown order from the owner |

## 13. Checklist before deploying async tasks

1. **Identify task type:** one-shot, periodic, deadline-bound, cancelable, or mandatory to complete?
2. **Choose the right API:** `execute`, `submit`, `schedule`, fixed rate, or fixed delay matching actual semantics.
3. **Clarify ownership:** who creates executors/schedulers, who submits, who holds handles, who may cancel and shut down?
4. **Design scope:** pass request/tenant data per task; keep no short-lived state in singletons.
5. **Set load limits:** pool size, queue bounds, wait timeouts, rejection/backpressure, and monitoring.
6. **Specify error policy:** who observes exceptions, do periodic jobs halt or continue, are retries idempotent?
7. **Specify cancellation:** how tasks respond to interrupts, which resources need closing, where tasks can abort?
8. **Build ordered shutdown:** stop accepting work, cancel schedules, await tasks, escalate if overdue, close resources last.
9. **Write signal-based tests:** use `Future`/`CountDownLatch`, never guessed delays; close test-owned pools.
10. **When using a DI container:** verify pool bindings, scopes, shutdown hooks, proxy/context propagation, and real framework policies.

## 14. Self-practice exercises

**Exercise 1 — Find the ownership bug.** `NotificationService` receives `ExecutorService` via constructor, then calls `shutdown()` after sending one email. `ReportService` uses the same pool. Describe the resulting failure and move shutdown responsibility to the composition root.

**Exercise 2 — Compare two schedules.** A booking-cleanup job takes 15 seconds with a configured period of 10 seconds. Describe the difference between `scheduleAtFixedRate` and `scheduleWithFixedDelay`. Do executions of *the same periodic task* automatically overlap?

**Exercise 3 — Cooperative cancellation.** Modify `testCooperativeCancellation()` so the task processes chunks in a loop checking `Thread.currentThread().isInterrupted()` between chunks. Use a latch to verify the task actually exits; do not check only `future.isCancelled()`.

**Exercise 4 — Deadlines and running work.** A caller calls `future.get(500, MILLISECONDS)` and receives `TimeoutException`. Has the task stopped automatically? If the system decides to abandon the task, what must be done and what are the limits of `cancel(true)`?

**Exercise 5 — Splitting pools.** A pool has a single worker. Task A submits Task B to the same pool and waits on `B.get()`. Explain the deadlock risk and propose how to avoid synchronous waiting in this model.

**Exercise 6 — Request scope.** A singleton service has a `currentTenant` field and submits an async task reading that field. Rewrite it so tenant is captured as immutable per-task data, and explain how to handle cases requiring `ThreadLocal` or request-scoped beans.

**Exercise 7 — Shutdown.** Sketch the shutdown sequence for a system with an HTTP server, recurring scheduler, worker pool, and database pool. Which component must stop accepting work first? Which component must be closed only after tasks complete?

**Exercise 8 — Testing schedules.** Add a test with `cleanupAfter(0, TimeUnit.SECONDS)` using `ScheduledFuture.get(timeout)` to assert the result. Then create a schedule with a very long delay and cancel it using `cancel(false)`; ensure the test closes all executors even if an assertion fails.

**Conclusion:** DI/IoC clarifies **who supplies executors/schedulers** to services; the composition root defines **scope and ownership**; `Future` and `ScheduledFuture` provide ways to observe or request task cancellation. Cancellation requires task cooperation, while shutdown requires an ordered sequence to stop accepting work, wait, and clean up resources. Controlling the three boundaries—**creation, usage, and termination**—is essential for keeping asynchronous tasks safe and testable as an application grows from plain Java to a DI container.
