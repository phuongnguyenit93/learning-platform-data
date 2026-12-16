# Injecting Clocks and Schedulers to Control Time Dependencies

Time appears in many software rules: when an order expires, how much trial period remains, when to send reminders, whether a login session is still valid, and when periodic jobs should run. If source code calls the system clock directly, uses `Thread.sleep()`, or spawns timers across many modules, behavior becomes tied to execution timing and environment. Tests become slow, hard to reproduce, and flaky.

Loose-coupling design treats time as an externally supplied dependency. A **Clock** lets a component read the current instant from a controlled source. A **Scheduler** lets it request execution at a given time or cadence without forcing business logic to know how to create threads, timers, or integrate with a scheduling service.

Injecting these two dependencies separates timing decisions from execution mechanisms. Business logic can determine deadlines or reminder times using an explicit clock, while a scheduling adapter handles running the work. In tests, fixed or controllable clocks and fake schedulers advance time and trigger tasks deterministically without real waiting.

## 1. What Are Time Dependencies?

Time dependencies arise whenever a component's outcome depends on a clock, schedule, or execution sequence. They fall into several categories:

- **Current instant:** system date/time at processing time, such as checking whether an order has expired.
- **Elapsed duration:** time passed, such as how long a request took or how long a lock must be held.
- **Future instant:** deadlines, reminder times, or when a resource reopens.
- **Recurring schedule:** running daily, weekly, at the start of a month, or via a cron expression.
- **Ordering and delay:** task A must finish before B, or B runs only after a wait interval.
- **Local calendar time:** 9:00 AM in a specific timezone, the next business day, or daylight saving transitions.

These categories carry distinct semantics. An absolute instant like `2026-12-11T09:00:00Z` is not the same as a 15-minute duration. "Run in 15 minutes" is not necessarily equivalent to "run at 9:00 AM local time". Choosing the right data types and abstractions prevents bugs when clocks or timezones shift.

## 2. Why Calling the System Clock Directly Increases Coupling

An expiration check can look deceptively simple:

~~~java
public boolean isExpired(Instant expiresAt) {
    return Instant.now().isAfter(expiresAt);
}
~~~

This code reads the current time itself. During testing, results depend on the real clock and when the test runs. Tests have to construct timestamps far in the future or past, or wait until a boundary arrives. Boundary edge cases become hard to control.

Another option is passing the current time in:

~~~java
public boolean isExpired(Instant expiresAt, Instant now) {
    return !now.isBefore(expiresAt);
}
~~~

This function has explicit inputs, so identical inputs yield identical outputs. However, if many methods need the current time, threading `now` through many layers gets verbose. Java provides `java.time.Clock` to encapsulate a time source that can be constructor-injected:

~~~java
public final class SubscriptionPolicy {
    private final Clock clock;

    public SubscriptionPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

Production can supply `Clock.systemUTC()`. Tests can supply `Clock.fixed(...)`. The policy keeps the exact same API and does not care whether the clock comes from the OS or a test.

Calls such as `LocalDate.now()`, `new Date()`, `System.currentTimeMillis()`, or `Instant.now()` inside business logic introduce the same coupling. Centralize time reads behind an explicit dependency.

## 3. Distinguishing Wall-Clock Time from Elapsed (Monotonic) Time

Not every time-related operation should use the same clock.

### Wall-Clock Time

Wall-clock time is calendar time used by humans, typically represented via `Instant`, `LocalDate`, `LocalDateTime`, or `ZonedDateTime`. It suits:

- Payment or filing deadlines.
- Order creation dates.
- Meeting schedules or notification times.
- Daily reports aligned to a business timezone.

Wall clocks can be adjusted by NTP synchronization, system administrators, or timezone changes. Therefore, avoid subtracting two wall-clock readings to measure short durations accurately.

### Monotonic Time

A monotonic clock only moves forward within its measurement scope, making it suitable for timeouts and elapsed-time measurement. In Java, `System.nanoTime()` is typically used to measure intervals within a single process:

~~~java
long startedAt = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - startedAt;
~~~

The value from `nanoTime()` is not a calendar timestamp and must not be displayed as a date/time to users. Only take the difference between two readings within the same process context.

| Need | Appropriate source |
| --- | --- |
| Checking expiration dates | `Clock` / `Instant` |
| Recording business timestamps | `Clock` / `Instant` |
| Measuring call duration | Monotonic clock |
| In-process timeouts | Monotonic clock or runtime timeout mechanism |
| Running at 9:00 AM in a specific timezone | Local calendar with `ZoneId`, then resolved to `Instant` |
| Waiting 500 ms before retrying | Scheduler or appropriate delay mechanism |

Never use a timezone-less `LocalDateTime` to represent a global point in time. Whenever an unambiguous instant is needed, use `Instant` or `ZonedDateTime` per contract.

## 4. Injecting `Clock` to Control Business Decisions

`Clock` is a time-source abstraction. Java provides several built-in implementations:

- `Clock.systemUTC()` reads current UTC time.
- `Clock.system(ZoneId)` reads current time in a specified timezone.
- `Clock.fixed(instant, zone)` always returns a fixed instant.
- `Clock.offset(baseClock, duration)` creates a clock shifted by a duration relative to a base clock.

Example trial policy:

~~~java
public final class TrialPolicy {
    private final Clock clock;

    public TrialPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean canUseTrial(Instant trialEndsAt) {
        return clock.instant().isBefore(trialEndsAt);
    }
}
~~~

The composition root supplies the clock for the application:

~~~java
Clock applicationClock = Clock.systemUTC();
TrialPolicy trialPolicy = new TrialPolicy(applicationClock);
~~~

Fixed-instant tests:

~~~java
@Test
void trialIsAvailableBeforeEndTime() {
    Instant now = Instant.parse("2026-12-11T02:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);
    TrialPolicy policy = new TrialPolicy(clock);

    assertTrue(policy.canUseTrial(
            Instant.parse("2026-12-11T03:00:00Z")
    ));
}

@Test
void trialIsUnavailableAtTheExactEndTime() {
    Instant end = Instant.parse("2026-12-11T03:00:00Z");
    TrialPolicy policy = new TrialPolicy(
            Clock.fixed(end, ZoneOffset.UTC)
    );

    assertFalse(policy.canUseTrial(end));
}
~~~

Both tests run with zero waiting and zero dependence on machine time. Exact boundary behavior is also verified explicitly: this example specifies that the trial is no longer available at the exact end instant.

### Controllable Test Clocks

When a test needs to observe multiple instants within a single scenario, create a test-only mutable clock:

~~~java
public final class MutableClock extends Clock {
    private Instant current;
    private final ZoneId zone;

    public MutableClock(Instant initial, ZoneId zone) {
        this.current = initial;
        this.zone = zone;
    }

    public void advance(Duration duration) {
        current = current.plus(duration);
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return new MutableClock(current, zone);
    }

    @Override
    public Instant instant() {
        return current;
    }
}
~~~

Tests can call `advance(Duration.ofMinutes(30))` to simulate elapsed time. This minimal implementation is for single-threaded tests; if multiple threads read and advance the clock concurrently, add synchronization or use a thread-safe test clock. Never use a mutable clock in production.

## 5. Injecting `Scheduler` to Separate Decisions from Execution Mechanisms

`Clock` answers "what time is it now?". `Scheduler` answers "when or on what schedule should this work run?". If a business class creates a `Timer`, `ScheduledExecutorService`, raw thread, or calls `Thread.sleep()`, it becomes coupled to scheduling mechanics and difficult to control in tests.

Define a small port:

~~~java
public interface TaskScheduler {
    ScheduledTask scheduleAt(Instant dueAt, Runnable task);
}

public interface ScheduledTask {
    boolean cancel();
}
~~~

The application service simply asks the scheduler to schedule work:

~~~java
public final class ReminderService {
    private final Clock clock;
    private final TaskScheduler scheduler;
    private final ReminderSender sender;

    public ReminderService(
            Clock clock,
            TaskScheduler scheduler,
            ReminderSender sender
    ) {
        this.clock = clock;
        this.scheduler = scheduler;
        this.sender = sender;
    }

    public ScheduledTask schedule(ReminderId id, Duration delay) {
        if (delay.isNegative()) {
            throw new IllegalArgumentException("Delay must not be negative");
        }

        Instant dueAt = clock.instant().plus(delay);
        return scheduler.scheduleAt(dueAt, () -> sender.send(id));
    }
}
~~~

`ReminderService` computes the target instant using its injected clock and asks the scheduler to execute the task. It has no knowledge of whether the scheduler uses a thread pool, timer, cloud service, or test fake.

In a real application, clarify whether sending a reminder is a durable business commitment or an ephemeral in-memory task. If reminders must survive process restarts, do not keep them only as `Runnable` objects in an in-memory scheduler; persist scheduled jobs or commands durably and execute them with a worker.

## 6. Scheduler Adapter Using `ScheduledExecutorService`

For in-process tasks, the port can be implemented with `ScheduledExecutorService`. The adapter converts an absolute instant into a delay duration:

~~~java
public final class ExecutorTaskScheduler implements TaskScheduler {
    private final ScheduledExecutorService executor;
    private final Clock clock;

    public ExecutorTaskScheduler(
            ScheduledExecutorService executor,
            Clock clock
    ) {
        this.executor = executor;
        this.clock = clock;
    }

    @Override
    public ScheduledTask scheduleAt(Instant dueAt, Runnable task) {
        Duration delay = Duration.between(clock.instant(), dueAt);
        long delayNanos = Math.max(0L, delay.toNanos());

        ScheduledFuture<?> future = executor.schedule(
                task,
                delayNanos,
                TimeUnit.NANOSECONDS
        );

        return () -> future.cancel(false);
    }
}
~~~

This adapter illustrates short-lived in-process tasks. Production code must bound durations converted to nanoseconds to avoid overflow, handle rejected submissions after executor shutdown, and define behavior when `dueAt` is already in the past. For instants far in the future, converting to a one-time delay will not track subsequent wall-clock adjustments. If local calendar accuracy across clock adjustments or durable schedules are required, use a dedicated scheduler or a worker polling persisted due times.

An executor with application-wide lifetime should be created and closed at the composition root:

~~~java
ScheduledExecutorService executor =
        Executors.newScheduledThreadPool(2);

TaskScheduler scheduler =
        new ExecutorTaskScheduler(executor, Clock.systemUTC());

// Inject scheduler into application services.
~~~

During application shutdown, the host should stop accepting new tasks, decide whether to wait for or cancel running tasks, call `shutdown()`, and await termination within an appropriate timeout. Avoid creating a separate executor inside each service when tasks can share a managed pool.

## 7. Fake Scheduler for Zero-Wait Testing

A fake scheduler stores scheduled tasks and lets tests trigger them deliberately:

~~~java
public final class FakeTaskScheduler implements TaskScheduler {
    private final List<Entry> entries = new ArrayList<>();

    @Override
    public ScheduledTask scheduleAt(Instant dueAt, Runnable task) {
        Entry entry = new Entry(dueAt, task);
        entries.add(entry);
        return () -> {
            entry.cancelled = true;
            return true;
        };
    }

    public void runDueTasks(Instant now) {
        for (Entry entry : entries) {
            if (!entry.cancelled
                    && !entry.executed
                    && !entry.dueAt.isAfter(now)) {
                entry.executed = true;
                entry.task.run();
            }
        }
    }

    private static final class Entry {
        private final Instant dueAt;
        private final Runnable task;
        private boolean cancelled;
        private boolean executed;

        private Entry(Instant dueAt, Runnable task) {
            this.dueAt = dueAt;
            this.task = task;
        }
    }
}
~~~

This fake suffices for single-threaded tests and is not a full scheduler implementation. It does not advance on its own or handle concurrency. In tests, combine `MutableClock` with the fake scheduler:

~~~java
@Test
void reminderIsSentWhenScheduledTimeIsReached() {
    Instant start = Instant.parse("2026-12-11T02:00:00Z");
    MutableClock clock = new MutableClock(start, ZoneOffset.UTC);
    FakeTaskScheduler scheduler = new FakeTaskScheduler();
    FakeReminderSender sender = new FakeReminderSender();

    ReminderService service = new ReminderService(clock, scheduler, sender);
    service.schedule(ReminderId.of("rem-42"), Duration.ofMinutes(10));

    clock.advance(Duration.ofMinutes(9));
    scheduler.runDueTasks(clock.instant());
    assertFalse(sender.wasSent(ReminderId.of("rem-42")));

    clock.advance(Duration.ofMinutes(1));
    scheduler.runDueTasks(clock.instant());
    assertTrue(sender.wasSent(ReminderId.of("rem-42")));
}
~~~

The test advances fake time and triggers due tasks explicitly. There is no `sleep`, no dependence on machine speed, and no waiting 10 real minutes.

## 8. One-Shot Schedules, Recurring Schedules, and Execution Policies

A scheduler may support several schedule types. Do not lump them into one ambiguous method when semantics differ:

| Schedule type | Meaning | Example |
| --- | --- | --- |
| One-shot | Run once at or after a specific instant | Send reminder at 14:00 |
| Fixed delay | Wait a fixed interval after the previous run finishes | Poll queue 30 seconds after each run |
| Fixed rate | Maintain periodic start cadence | Sample metrics every 10 seconds |
| Calendar schedule | Run on a local or business calendar | 9:00 AM on business days |
| Delayed retry | Retry after a policy-defined wait | Retry after 2 minutes with backoff |

Fixed rate and fixed delay differ. With fixed rate, target times follow a fixed cadence; if one run exceeds the period, subsequent runs may be delayed or catch up depending on implementation. With fixed delay, the interval starts only after the prior run finishes. Pick according to task semantics and load tolerance.

A scheduler must also specify:

- Are overlapping executions of the same task allowed?
- If the app pauses or restarts, how are missed runs handled?
- Is there a concurrency limit?
- When cancelled, is a running task interrupted?
- Does one failed run stop future runs?
- Is re-running a task safe and idempotent?

These decisions belong to the scheduler contract or use-case policy rather than relying implicitly on library defaults.

## 9. Timezones, Daylight Saving Time, and Local Schedules

A schedule like "run at 9:00 AM every day" needs a timezone. Storing `LocalDateTime` without a `ZoneId` leaves the same local time mapping to different UTC instants across regions.

Example:

~~~java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime localRun = LocalDate.now(businessZone)
        .plusDays(1)
        .atTime(9, 0)
        .atZone(businessZone);

Instant dueAt = localRun.toInstant();
~~~

This determines the next run at 9:00 AM the following day in the business timezone. In timezones with daylight saving transitions, a local hour can be skipped or occur twice. The system must define how to handle these cases:

- If the local time does not exist, shift to the next valid instant or skip the run?
- If the local time occurs twice, choose the earlier or later offset?
- Is the next run recalculated daily in the timezone or frozen as a sequence of `Instant`s?
- When timezone rules or calendars change, are already-scheduled runs recalculated?

For long-lived business schedules, usually store the schedule expression, `ZoneId`, and DST handling policy, then compute the next occurrence dynamically. Storing only a single `Instant` cannot preserve the meaning "9:00 AM local time daily" if timezone rules change.

## 10. In-Memory Schedulers vs. Durable Schedules

An in-memory scheduler fits short-lived in-process tasks such as debouncing, local timeouts, or delaying actions that need not survive restarts. It has limitations:

- Scheduled tasks are lost on crash or shutdown.
- Multiple application instances may schedule and run the same work.
- No durable history exists unless persisted manually.
- Exactly-once execution is hard to guarantee in distributed environments.

For reminders, billing, renewals, or tasks that must survive restarts, persist jobs and due times in durable storage. Workers query due jobs, lock or claim them safely, execute handlers, and record outcomes:

~~~mermaid
flowchart LR
    A[Use Case] --> B[Persist Scheduled Job]
    B --> DB[(Job Store)]
    W[Worker / Scheduler] --> DB
    W --> C[Claim Due Job]
    C --> D[Execute Handler]
    D --> E[Mark Complete / Retry]
    E --> DB
~~~

In multi-worker setups, use claiming or leases so multiple workers do not execute the same job concurrently. Even then, network errors or crashes can cause re-execution. Handlers should therefore be idempotent, use stable job IDs or idempotency keys, and update state inside appropriate transactions.

Never promise "exactly once" merely because a scheduler has a database table. In practice, design for at-least-once execution with safe duplicate handling, or use transactional protocols where infrastructure supports them.

## 11. Controlling Retries and Timeouts with Explicit Time

Retries often combine clocks, schedulers, and failure policies. Avoid sleep loops in business logic:

~~~java
while (true) {
    try {
        callProvider();
        break;
    } catch (TemporaryFailure ex) {
        Thread.sleep(5000);
    }
}
~~~

This blocks a thread while sleeping, has no retry limit, and is hard to test. A better design models retry policy explicitly:

- Which error categories are retryable?
- What is the maximum attempt count?
- What exponential backoff and jitter apply?
- What is the overall deadline?
- Is the operation idempotent?
- Which layer owns retries so multiple layers do not multiply retry attempts?

The scheduler schedules the next attempt, while policy computes target timestamps using the clock or delays from attempt counts. For timeouts on an in-flight call, use runtime timeout mechanisms or monotonic time; never compare wall-clock timestamps when accurate elapsed duration is required.

## 12. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Calling `Instant.now()` across business layers | Tests depend on machine clock and are hard to reproduce | Inject `Clock` |
| Using `Thread.sleep()` to test schedules | Slow, flaky tests with uncontrolled timing | Use fake schedulers and controllable clocks |
| Using wall clock for short timeouts | Clock adjustments skew measured durations | Use monotonic clocks or runtime timeouts |
| Storing `LocalDateTime` without timezone for global schedules | Ambiguous or shifted execution instants | Store `ZoneId` and convert explicitly |
| Creating executors inside every service | Hard to manage threads and shutdown | Manage schedulers at the composition root |
| Using in-memory schedulers for restart-critical work | Schedules are lost when the process stops | Persist durable jobs and run workers |
| Assuming tasks run only once | Duplicate side effects on retries or multi-worker setups | Enforce idempotency and claim/lease mechanisms |
| Omitting missed-run behavior | Tasks burst unexpectedly or vanish | Define a misfire policy |
| Allowing unintended overlapping periodic runs | Data contention and overload | Specify concurrency and overlap policies |

## 13. Process for Designing Clocks and Schedulers

When a use case has time dependencies, follow these steps:

1. **Classify the timing need.** Do you need a calendar instant, elapsed duration, timeout, delay, or recurring schedule?
2. **Define semantics.** UTC instant, local date, business timezone, or monotonic duration?
3. **Inject `Clock` where time is read.** Avoid direct system-clock calls in business logic.
4. **Define a `Scheduler` port matching needs.** One-shot, recurring, cancellable, retry, or durable schedule; include only needed operations.
5. **Place implementations in adapters/composition root.** Pick executors, scheduler libraries, or external services per environment.
6. **Specify lifecycle and concurrency.** Who owns thread pools, can runs overlap, and how does shutdown behave?
7. **Choose durability.** Must jobs survive restarts or run across multiple instances?
8. **Test with fake clocks and schedulers.** Advance time, fire tasks, cancel schedules, and simulate failures with zero real waiting.
9. **Design for resilience.** Idempotency, retries, misfire policies, observability, and handling overdue jobs.

Review checklist:

- Does business logic call `now()` or `sleep()` directly?
- Is `Clock` injected with clear timezone semantics?
- Is wall-clock time mistakenly used to measure elapsed duration?
- Does the `Scheduler` port reflect business intent accurately?
- Can tests control time and trigger tasks without real waiting?
- Must tasks survive restarts or execute across multiple instances?
- Are policies defined for late tasks, retries, cancellation, and overlap?
- Are tasks safe if executed more than once?
- Do schedulers and executors have clear lifecycles, resource bounds, and shutdown behavior?

## 14. Conclusion

Injecting `Clock` and `Scheduler` puts time dependencies under explicit control at the boundary. `Clock` supplies an explicit time source so business logic can evaluate deadlines, timestamps, and conditions; `Scheduler` accepts execution requests without coupling core logic to concrete timers, threads, or scheduling services.

Separate wall-clock time from elapsed time, specify timezones for local schedules, and choose between in-memory and durable schedulers according to operational needs. When clocks and schedulers are replaceable, tests can advance time and trigger scheduled tasks deterministically. This reduces temporal coupling, makes behavior predictable, and clarifies collaboration across components.
