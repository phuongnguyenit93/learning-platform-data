# Separating Time-Dependent Business Logic from Real Waiting

In the **Determinism** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, time appears in many business rules: a trial plan expires at a certain instant, an order can only be canceled before a deadline, a verification code remains valid for only a few minutes, or a payment is considered overdue only after its due date. These rules need to know the current instant, yet they do not require the program itself to wait until the clock reaches that instant.

Two things must be separated:

- **Time-dependent business logic:** a true/false decision based on an instant or time span, such as determining whether a subscription is still active or has expired.
- **Real waiting:** delaying an action so it occurs after an interval, such as scheduling a notification 30 minutes later or waiting for an asynchronous service to finish.

In Test-Driven Development (TDD), verify time rules using a controllable time source. Test real waiting only at the integration level when confirming that a scheduler, threads, or a real-time subsystem actually operates. This separation keeps tests fast, stable, and independent of when they run.

## The Current Time Is a Dependency

A method calling **Instant.now()** or **LocalDate.now()** directly fetches time from the system itself. Its outcome depends on when the test runs. The same assertion can be Green in the morning and Red once the deadline passes.

Example:

~~~java
boolean isExpired(Instant expiresAt) {
    return !Instant.now().isBefore(expiresAt);
}
~~~

The logic may be right, yet tests struggle to pinpoint the current instant precisely. To test the expiration boundary, you would have to pick a deadline very close to the present or wait for the clock to tick past it. Both approaches easily cause flaky failures.

Instead, inject the time source as a dependency:

~~~java
import java.time.Clock;
import java.time.Instant;

final class SubscriptionPolicy {
    private final Clock clock;

    SubscriptionPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isActive(Instant expiresAt) {
        return clock.instant().isBefore(expiresAt);
    }
}
~~~

**Clock** is Java's abstraction for retrieving the current instant and timezone. Production code can still use the system clock, while tests supply a fixed clock. Business rules become deterministic because the same input instant always yields the same outcome.

## Using Clock.fixed to Test Specific Instants

**Clock.fixed** creates a clock that always returns the same instant. It is well suited for checking states before, at, and after a deadline without waiting.

Suppose the rule is that a subscription is active while the current instant is strictly before **expiresAt**. At the exact expiration instant, the subscription is no longer active.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SubscriptionPolicyTest {
    private static final Instant EXPIRY =
        Instant.parse("2026-04-01T00:00:00Z");

    @Test
    void isActiveBeforeExpiry() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-03-31T23:59:59Z"),
            ZoneOffset.UTC
        );

        SubscriptionPolicy policy = new SubscriptionPolicy(clock);

        assertTrue(policy.isActive(EXPIRY));
    }

    @Test
    void isInactiveAtExactExpiryInstant() {
        Clock clock = Clock.fixed(EXPIRY, ZoneOffset.UTC);
        SubscriptionPolicy policy = new SubscriptionPolicy(clock);

        assertFalse(policy.isActive(EXPIRY));
    }

    @Test
    void isInactiveAfterExpiry() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-04-01T00:00:01Z"),
            ZoneOffset.UTC
        );

        SubscriptionPolicy policy = new SubscriptionPolicy(clock);

        assertFalse(policy.isActive(EXPIRY));
    }
}
~~~

The three test cases define boundary handling clearly. They do not wait one second for time to pass; each case simply provides a different instant.

If the business contract specifies that the subscription remains active at the exact expiration instant, the condition differs. Confirm whether the rule is inclusive or exclusive of the endpoint before writing assertions. Never pick a comparison operator merely because it makes a test pass.

## Developing Time Rules via Red–Green–Refactor

An expiration policy can be developed through small examples:

1. An instant before the deadline: the subscription is active.
2. An instant equal to the deadline: confirm the rule at the boundary.
3. An instant after the deadline: the subscription is inactive.
4. A much later instant: the result remains inactive.
5. If there is a renewal rule: test the new deadline and post-renewal status.

In the Red step, write a test using **Clock.fixed**. If the class or method does not exist yet, create the minimal API so the test compiles and runs. Then implement the smallest comparison condition to achieve Green. Once the examples are Green, refactor naming or structure without altering the rule.

Do not use **Thread.sleep** to make an expiration test transition from Green to Red. Expiration is a comparison between two instants; it does not require tests to wait for real wall-clock time.

## Controlling Time Across Timezones

An absolute instant and a local calendar date are two different concepts.

- **Instant** represents a point on the global timeline.
- **LocalDate** represents a calendar date, without carrying a timezone itself.
- **ZonedDateTime** represents a date and time tied to a specific timezone.
- **Clock** provides the instant and zone used when querying the current date or time.

If a requirement says "the promotion ends at the end of the day in Vietnam time," comparing **Instant** against a zoneless date can introduce errors. Identify the business timezone first, then convert the instant into the corresponding local date.

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;

final class PromotionPolicy {
    private final Clock clock;
    private final ZoneId businessZone;

    PromotionPolicy(Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    boolean isAvailableOn(LocalDate lastAvailableDate) {
        LocalDate today = LocalDate.now(
            clock.withZone(businessZone)
        );

        return !today.isAfter(lastAvailableDate);
    }
}
~~~

A test can fix an instant and use the business zone to determine the date:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class PromotionPolicyTest {
    @Test
    void evaluatesDateInBusinessTimezone() {
        ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
        Clock clock = Clock.fixed(
            Instant.parse("2026-05-31T17:30:00Z"),
            ZoneId.of("UTC")
        );
        PromotionPolicy policy = new PromotionPolicy(clock, vietnam);

        assertTrue(
            policy.isAvailableOn(LocalDate.of(2026, 6, 1))
        );
    }
}
~~~

The UTC instant in the example corresponds to the next calendar day in Vietnam. The test verifies that the policy evaluates the date in the business zone rather than the host machine's UTC date. In the real application, use the timezone specified by the product or account rather than treating the machine's default timezone as an implicit rule.

## Distinguishing Wall-Clock Time from Elapsed Time

Not every time problem uses the same kind of clock.

**Wall-clock time** answers the question "what time is it now?". Use **Instant**, **LocalDate**, **ZonedDateTime**, and **Clock** for payment deadlines, expiration dates, promotion schedules, or business days.

**Elapsed time** answers the question "how long did it take?". When measuring execution duration, timeouts, or the gap between two events in the same process, the system clock can be adjusted by time synchronization or an administrator. Java provides **System.nanoTime()** for monotonic duration measurement.

Do not take two **Instant.now()** readings to measure execution duration when the measurement must remain immune to wall-clock adjustments. Conversely, do not use **System.nanoTime()** to interpret expiration dates or calendar timestamps, as its value does not represent a global point in time.

One way to decouple timeout logic is to inject a monotonic tick source:

~~~java
import java.util.function.LongSupplier;
import java.util.concurrent.TimeUnit;

final class ElapsedTimePolicy {
    private final LongSupplier ticker;

    ElapsedTimePolicy(LongSupplier ticker) {
        this.ticker = ticker;
    }

    boolean hasElapsed(long startedAtNanos, long timeoutMillis) {
        long elapsed = ticker.getAsLong() - startedAtNanos;
        long timeoutNanos =
            TimeUnit.MILLISECONDS.toNanos(timeoutMillis);

        return elapsed >= timeoutNanos;
    }
}
~~~

In production, you can pass **System::nanoTime**. In tests, pass a test-controlled **LongSupplier**. Consequently, timeout tests do not need to wait for the real clock to tick.

## When Time Needs to Advance Within a Single Test

**Clock.fixed** does not advance on its own. Every call to **instant()** returns the exact same value. That works well for independent examples, though sometimes you need to test an object both before and after time moves forward.

You can build a controllable **Clock** strictly for test use:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;

final class AdjustableClock extends Clock {
    private Instant currentInstant;
    private final ZoneId zone;

    AdjustableClock(Instant initialInstant, ZoneId zone) {
        this.currentInstant = Objects.requireNonNull(initialInstant);
        this.zone = Objects.requireNonNull(zone);
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new AdjustableClock(currentInstant, newZone);
    }

    @Override
    public Instant instant() {
        return currentInstant;
    }

    void advance(Duration duration) {
        currentInstant = currentInstant.plus(duration);
    }
}
~~~

Test:

~~~java
@Test
void subscriptionExpiresWhenTestClockAdvances() {
    Instant expiry = Instant.parse("2026-04-01T00:00:00Z");
    AdjustableClock clock = new AdjustableClock(
        Instant.parse("2026-03-31T23:00:00Z"),
        ZoneOffset.UTC
    );
    SubscriptionPolicy policy = new SubscriptionPolicy(clock);

    assertTrue(policy.isActive(expiry));

    clock.advance(Duration.ofHours(1));

    assertFalse(policy.isActive(expiry));
}
~~~

This clock is intended only for sequential tests. If multiple threads read and update it concurrently, synchronize access or use a thread-safe test clock. Do not use it as a production clock in place of **Clock.systemUTC()**.

## Time Logic Does Not Mean Waiting

Consider two requirements:

- "A verification code expires 5 minutes after creation."
- "Send a reminder email 5 minutes after the code is created."

The first requirement is a business rule: whether the code is still valid depends on the current instant and the expiration instant. It can be tested immediately with **Clock.fixed**.

The second requirement is a scheduled action. It requires a scheduler to execute a callback after an interval. Tests should not wait 5 full minutes to verify scheduling logic; instead, verify that the service asks the scheduler to schedule the right delay and that the callback executes the intended action when invoked.

Separate planning from the waiting mechanism:

~~~java
import java.time.Duration;

interface TaskScheduler {
    void schedule(Duration delay, Runnable task);
}

interface ReminderSender {
    void sendReminder(String codeId);
}

final class VerificationReminder {
    private final TaskScheduler scheduler;
    private final ReminderSender sender;

    VerificationReminder(
        TaskScheduler scheduler,
        ReminderSender sender
    ) {
        this.scheduler = scheduler;
        this.sender = sender;
    }

    void scheduleReminder(String codeId) {
        scheduler.schedule(
            Duration.ofMinutes(5),
            () -> sender.sendReminder(codeId)
        );
    }
}
~~~

A fake scheduler can record the delay and hold the callback so the test triggers it explicitly:

~~~java
import java.time.Duration;

final class ManualTaskScheduler implements TaskScheduler {
    private Duration scheduledDelay;
    private Runnable scheduledTask;

    @Override
    public void schedule(Duration delay, Runnable task) {
        this.scheduledDelay = delay;
        this.scheduledTask = task;
    }

    Duration scheduledDelay() {
        return scheduledDelay;
    }

    void runScheduledTask() {
        if (scheduledTask == null) {
            throw new IllegalStateException("no task was scheduled");
        }

        scheduledTask.run();
    }
}
~~~

Tests verifying both the schedule and the action:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class RecordingReminderSender implements ReminderSender {
    private String sentCodeId;

    @Override
    public void sendReminder(String codeId) {
        sentCodeId = codeId;
    }

    String sentCodeId() {
        return sentCodeId;
    }
}

class VerificationReminderTest {
    @Test
    void schedulesReminderFiveMinutesLater() {
        ManualTaskScheduler scheduler = new ManualTaskScheduler();
        RecordingReminderSender sender = new RecordingReminderSender();
        VerificationReminder reminder =
            new VerificationReminder(scheduler, sender);

        reminder.scheduleReminder("CODE-7");

        assertEquals(Duration.ofMinutes(5), scheduler.scheduledDelay());
    }

    @Test
    void sendsReminderWhenScheduledTaskRuns() {
        ManualTaskScheduler scheduler = new ManualTaskScheduler();
        RecordingReminderSender sender = new RecordingReminderSender();
        VerificationReminder reminder =
            new VerificationReminder(scheduler, sender);

        reminder.scheduleReminder("CODE-7");
        scheduler.runScheduledTask();

        assertEquals("CODE-7", sender.sentCodeId());
    }
}
~~~

No real time elapses in either test. The tests verify that the service requests the proper delay and that the action executes when the scheduler invokes the callback. The real scheduler mechanism is tested separately at the integration level.

In a real system, the reminder instant might be calculated from **Clock** and a business deadline. In that case, the service should compute the **Duration** from the current instant to the reminder instant, then pass that delay to the scheduler. Time calculation and execution mechanics should still maintain a clear boundary.

## Testing a Real Scheduler Without Fixed Sleeps

Occasionally, you need to verify that a real scheduler is properly configured and actually invokes callbacks. This is an integration test because it exercises real scheduling machinery. Never use **Thread.sleep(5000)** and assume the callback must have finished. Fixed waits both slow down tests and fail to prove the condition actually occurred.

You can use a **CountDownLatch** to wait for a completion signal with a bounded timeout:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class RealSchedulerIntegrationTest {
    @Test
    void scheduledTaskEventuallyRuns() throws InterruptedException {
        ScheduledExecutorService executor =
            Executors.newSingleThreadScheduledExecutor();
        CountDownLatch completed = new CountDownLatch(1);

        try {
            executor.schedule(
                completed::countDown,
                20,
                TimeUnit.MILLISECONDS
            );

            assertTrue(
                completed.await(2, TimeUnit.SECONDS),
                "scheduled task did not run before timeout"
            );
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

This test does wait for real time, yet it waits on an observable condition with a timeout so it never hangs forever. The 20-millisecond delay is merely the scheduling delay for the integration case; the assertion does not require the callback to execute at exactly 20 milliseconds. The OS and scheduler can run the task slightly later.

Keep tests of this kind few in number and separate from the frequently run unit test suite. If your library supports virtual time or a test scheduler, prefer that mechanism for retries, timeouts, debouncing, and periodic tasks because logical time can advance without waiting in real time.

## Using Virtual Time for Retries, Timeouts, and Periodic Tasks

Some systems react to time without needing the real system clock in unit tests. Examples:

- Retrying a request after 1, 2, then 4 seconds.
- Canceling an operation if it exceeds a deadline.
- Processing an event only after no new events arrive for 300 milliseconds.
- Dispatching a periodic task every hour.
- Automatically expiring a session after an inactivity period.

If your framework provides a test scheduler, you can instruct it to advance by 1 second or 1 hour instantaneously. Tasks logically due will execute without **Thread.sleep**.

Distinguish virtual time from **Clock.fixed**. **Clock.fixed** controls the instant code reads from **Clock**; it does not execute tasks registered on a scheduler. A virtual scheduler controls task execution timing. An application may require both abstractions when it both reads current business instants and schedules delayed actions.

Do not build a complex custom virtual scheduler if the framework you use already provides an appropriate tool. Place both time and scheduling abstractions at boundaries so tests can substitute controllable implementations.

## Avoiding Other Sources of Nondeterminism in Time Tests

A time test can be unstable for several reasons beyond **now()**:

- The machine's default timezone differs from the business timezone.
- Daylight Saving Time rules cause some local hours to repeat or not exist.
- System clock resolution varies across environments.
- Asynchronous tasks run on another thread and have not finished when assertions execute.
- Execution schedules are affected by CPU load or system resource contention.
- Tests depend on the current calendar date, weekends, or real holidays.
- The wall clock is adjusted during duration measurement.

To keep tests deterministic:

- Fix instants and zones in unit tests.
- Pass **Clock** instead of calling **now()** directly in business logic.
- Use explicit date fixtures instead of relying on the run date.
- Use controllable schedulers or virtual time for delayed tasks.
- Await completion conditions with timeouts in integration tests.
- Never use sleep to guess when another thread has finished.
- Use **System.nanoTime()** or a ticker abstraction for elapsed duration.

## Common Mistakes

- **Using Thread.sleep to test expiration:** tests become slow and depend on scheduler precision.
- **Calling Instant.now() directly inside logic:** makes exact boundary testing difficult.
- **Using Clock.fixed to test a scheduler:** a clock does not trigger scheduled callbacks on its own.
- **Confusing wall-clock instants with elapsed duration:** Instant and nanoTime serve two distinct purposes.
- **Ignoring the business timezone:** dates or times can shift at day boundaries.
- **Overly exact timing assertions:** requiring a callback to run on an exact millisecond is unrealistic for OS schedulers.
- **Waiting without a timeout:** tests can hang indefinitely if a callback never executes.
- **Using timeouts that are too tight:** machine load can make integration tests fail randomly.
- **Checking only that the callback was invoked:** misses whether the service requested the right delay from the scheduler.
- **Testing schedulers with only a unit test:** a fake scheduler does not verify real scheduler wiring.

## Workflow for Choosing a Testing Approach

When facing a time-related requirement, walk through these questions:

1. **Is the requirement a decision or an action?** If determining state at a point in time, it is business logic. If executing after a wait, it is scheduling.
2. **Which kind of time matters?** Wall-clock instant, date in a timezone, or elapsed duration?
3. **Inject the time source into code:** use **Clock** for wall-clock instants; use a monotonic ticker for elapsed duration.
4. **Write boundary examples:** before deadline, at deadline, after deadline; or retry/timeout thresholds.
5. **Use controllable time:** **Clock.fixed**, an adjustable clock, or a virtual scheduler.
6. **Isolate scheduled tasks:** verify delay and callback via a fake scheduler.
7. **Test real integration when necessary:** use condition waits, finite timeouts, and resource cleanup.
8. **Re-run existing cases:** confirm changing the time source did not alter the agreed-upon rules.

## Review Checklist Before Finishing

- Business logic does not read system time directly in the middle of rules.
- **Clock** or a ticker is injected across clear boundaries.
- Cases before, at, and after the deadline have explicit expected results.
- Zones are specified according to business rules.
- Wall-clock instants are distinguished from monotonic elapsed durations.
- Unit tests do not use **Thread.sleep**.
- Schedulers can be swapped for fakes or virtual time.
- Callback tests verify both the requested delay and the executed action.
- Integration tests using a real scheduler have timeouts and cleanup.
- No assumptions are made that a scheduler fires at an exact millisecond.

Determinism in time testing comes from controlling the time source and separating rules from waiting mechanics. Use **Clock** to test business decisions at specific instants; use a monotonic ticker for elapsed duration; and use fake or virtual schedulers for delayed tasks. Reserve real waiting for integration tests with bounded timeouts and clear completion signals. This keeps the Red–Green–Refactor loop fast and repeatable even when software handles expirations, timeouts, and asynchronous work.
