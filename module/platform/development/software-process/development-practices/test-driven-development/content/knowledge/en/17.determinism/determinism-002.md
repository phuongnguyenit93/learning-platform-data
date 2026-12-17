# Passing Clock to Control Instants and Durations in Java

Time-dependent logic is hard to test if code calls `Instant.now()`, `LocalDate.now()`, or `System.currentTimeMillis()` directly. The result then depends on the real clock at execution time, causing tests to pass only on a specific day, making expiration-boundary bugs difficult to reproduce, or forcing waits via `Thread.sleep()`.

Java provides `java.time.Clock` to represent a time source that can be passed into a component. In a real runtime environment, the application uses the system clock; in tests, you can use `Clock.fixed(...)` to freeze an instant or `Clock.offset(...)` to shift time intentionally. As a result, the same business rule can be tested before, exactly at, and after a deadline quickly and reliably.

In Test-Driven Development (TDD), passing `Clock` helps create deterministic time examples right at the Red step. The test describes a clear point in time, the implementation uses the injected time source, and the team refactors without depending on the test runner machine's clock. It is important to distinguish wall-clock time from elapsed time: `Clock` is suited for business instants, whereas measuring execution duration requires a monotonic time source such as `System.nanoTime()`.

## Why Calling the System Clock Directly Makes Tests Unstable

Consider a service that determines whether a discount coupon has expired:

```java
import java.time.Instant;

final class Coupon {
    private final Instant expiresAt;

    Coupon(Instant expiresAt) {
        this.expiresAt = expiresAt;
    }

    boolean isExpired() {
        return Instant.now().isAfter(expiresAt);
    }
}
```

The `isExpired()` method retrieves the current instant on its own. Tests have to guess where the clock is, and checking the exact case right at `expiresAt` is very difficult. A test can even cross a time boundary between preparing the test data and executing the assertion.

An even worse way to test is waiting:

```java
Thread.sleep(1000);
```

Real waiting makes the test suite slow, depends on the operating system scheduler, and can still be flaky when the machine is under load. TDD needs fast feedback; time tests should control the time source rather than waiting for the real clock to advance.

## Clock as a Replaceable Time Source

`java.time.Clock` is an abstract class that provides the current instant and timezone. Commonly used methods include:

| API | Purpose |
|---|---|
| `Clock.systemUTC()` | System clock in UTC |
| `Clock.system(ZoneId)` | System clock with a specified timezone |
| `Clock.fixed(Instant, ZoneId)` | Clock that always returns a fixed instant |
| `Clock.offset(Clock, Duration)` | Clock returning the base clock's time plus an offset |
| `Clock.tick(Clock, Duration)` | Clock that truncates instants to a specified tick duration |
| `clock.instant()` | Gets the current instant as an `Instant` |
| `clock.getZone()` | Gets the clock's timezone |
| `clock.withZone(ZoneId)` | Creates an equivalent clock with a different timezone |

`Clock` is not a monotonic timer. System time can be adjusted by NTP synchronization, an administrator, or the operating system. Therefore, use `Clock` for calendar instants and business rules; do not use it as a stopwatch to accurately measure the runtime of an operation.

## Passing Clock via the Constructor

Instead of having a business class fetch the current time itself, pass `Clock` in through its constructor. For example, a service that checks coupon expiration:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class CouponExpiryService {
    private final Clock clock;

    public CouponExpiryService(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock is required");
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

The condition `!now.isBefore(expiresAt)` means the coupon expires at the exact instant `expiresAt` or later. This is a business decision that needs confirmation. If the rule allows usage up to and including the boundary instant, the condition may differ; tests must reflect the agreed-upon policy accurately.

In production configuration, instantiate the service with a system clock:

```java
Clock applicationClock = Clock.systemUTC();
CouponExpiryService service = new CouponExpiryService(applicationClock);
```

In tests, pass a fixed clock. The business class does not need to know whether the clock comes from the operating system or a test fixture; it only relies on the `Clock` contract.

## Using Clock.fixed to Test Before, At, and After a Deadline

`Clock.fixed` creates a clock that always returns the same `Instant`. This lets you verify boundaries without waiting:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CouponExpiryServiceTest {
    private static final Instant DEADLINE =
        Instant.parse("2026-06-01T12:00:00Z");

    @Test
    void couponIsNotExpiredOneSecondBeforeDeadline() {
        Clock clock = Clock.fixed(
            DEADLINE.minusSeconds(1), ZoneOffset.UTC
        );
        CouponExpiryService service = new CouponExpiryService(clock);

        assertFalse(service.isExpired(DEADLINE));
    }

    @Test
    void couponIsExpiredExactlyAtDeadline() {
        Clock clock = Clock.fixed(DEADLINE, ZoneOffset.UTC);
        CouponExpiryService service = new CouponExpiryService(clock);

        assertTrue(service.isExpired(DEADLINE));
    }

    @Test
    void couponIsExpiredOneSecondAfterDeadline() {
        Clock clock = Clock.fixed(
            DEADLINE.plusSeconds(1), ZoneOffset.UTC
        );
        CouponExpiryService service = new CouponExpiryService(clock);

        assertTrue(service.isExpired(DEADLINE));
    }
}
```

The three tests clearly describe the three regions: before, exactly at, and after the cutoff. They also validate the comparison operator. If someone accidentally replaces `!isBefore` with `isAfter`, the test at the exact deadline will catch the bug.

With TDD, you can start solely with the test at the exact deadline, confirm it is Red, implement the minimal condition to go Green, and then add the before- and after-deadline examples. The new examples then thoroughly verify boundary handling.

## Using Clock to Test Calendar Time Intervals

Some rules do not just compare an instant; they also calculate remaining duration or elapsed time since a milestone. You can use `Duration` alongside `Clock` to test calculations based on business instants.

For example, a service computing the remaining time until a deadline:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class DeadlineService {
    private final Clock clock;

    public DeadlineService(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock is required");
    }

    public Duration remainingUntil(Instant deadline) {
        return Duration.between(clock.instant(), deadline);
    }
}
```

Tests use a fixed instant:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DeadlineServiceTest {
    @Test
    void calculatesRemainingDurationFromFixedInstant() {
        Instant now = Instant.parse("2026-06-01T09:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        DeadlineService service = new DeadlineService(clock);
        Instant deadline = now.plus(Duration.ofHours(3));

        Duration remaining = service.remainingUntil(deadline);

        assertEquals(Duration.ofHours(3), remaining);
    }

    @Test
    void returnsNegativeDurationWhenDeadlineHasPassed() {
        Instant now = Instant.parse("2026-06-01T12:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        DeadlineService service = new DeadlineService(clock);
        Instant deadline = now.minus(Duration.ofMinutes(15));

        assertEquals(Duration.ofMinutes(-15), service.remainingUntil(deadline));
    }
}
```

`Duration.between(start, end)` can return a negative duration if `end` precedes `start`. If the business API requires remaining time never to be negative, apply that policy explicitly—for example, returning `Duration.ZERO` once past due—and write a test for that decision.

```java
public Duration nonNegativeRemainingUntil(Instant deadline) {
    Duration remaining = Duration.between(clock.instant(), deadline);
    return remaining.isNegative() ? Duration.ZERO : remaining;
}
```

Do not clamp negative values arbitrarily if the caller needs to know how long overdue something is. The contract should state clearly whether the result is a signed duration or a non-negative remaining time.

## Using LocalDate and ZonedDateTime with Clock

When business rules depend on a date in a timezone, use the overloads that accept a `Clock` instead of calling `LocalDate.now()` or `ZonedDateTime.now()` directly.

For example, determining whether a voucher is still valid on its expiration date in the store's timezone:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;

public final class DailyVoucherPolicy {
    private final Clock clock;
    private final ZoneId businessZone;

    public DailyVoucherPolicy(Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    public boolean isValidOn(LocalDate lastValidDate) {
        LocalDate today = LocalDate.now(clock.withZone(businessZone));
        return !today.isAfter(lastValidDate);
    }
}
```

Testing near the end of the day in a specific timezone:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class DailyVoucherPolicyTest {
    @Test
    void voucherRemainsValidOnLastCalendarDateInBusinessZone() {
        ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant instant = Instant.parse("2026-06-01T16:30:00Z");
        Clock clock = Clock.fixed(instant, ZoneId.of("UTC"));
        DailyVoucherPolicy policy = new DailyVoucherPolicy(clock, businessZone);

        assertTrue(policy.isValidOn(LocalDate.of(2026, 6, 1)));
    }
}
```

The instant `2026-06-01T16:30:00Z` corresponds to June 2 in Vietnam, so the example above would not hold if the target is June 1 in `Asia/Ho_Chi_Minh`. To properly demonstrate the final day boundary in Vietnam, choose an instant before local midnight, such as:

```java
Instant instant = Instant.parse("2026-06-01T16:30:00Z"); // 23:30 in Vietnam
```

Then the local date is still June 1 and the voucher remains valid on its last day. Always convert the instant to the business timezone before deriving a `LocalDate`; the same `Instant` can belong to two different dates in two different timezones.

## Distinguishing Instant, LocalDateTime, ZoneId, and Clock

Choosing the right time type avoids timezone bugs and clarifies contracts:

| Type | Meaning | Use case |
|---|---|---|
| `Instant` | A point on the UTC timeline | Creation, expiration, or event recording timestamps |
| `LocalDate` | Calendar date without time or timezone | Birthdays, holidays, calendar validity dates |
| `LocalDateTime` | Local date and time without specifying a timezone | Local opening hours before attaching a region |
| `ZonedDateTime` | Date and time bound to a timezone and regional rules | Appointments or scheduled times in a specific region |
| `Duration` | Time span in seconds and nanoseconds | A 90-minute duration, time remaining until a deadline |
| `Period` | Time span in calendar years, months, and days | Adding one calendar month or one calendar year |
| `Clock` | Provider of current instant and timezone | Injecting time into business logic and tests |

Do not use `LocalDateTime` to represent a global point in time if the system needs to compare or exchange timestamps across timezones. Use `Instant` for global timestamps and convert to `ZonedDateTime` or `LocalDate` at display or business boundaries.

## Clock.offset and Clock.tick in Tests

`Clock.offset` creates a clock shifted relative to a base clock. It is useful when testing logic at a future or past point without altering the base fixture:

```java
Clock base = Clock.fixed(
    Instant.parse("2026-06-01T09:00:00Z"),
    ZoneOffset.UTC
);

Clock oneHourLater = Clock.offset(base, Duration.ofHours(1));
assertEquals(
    Instant.parse("2026-06-01T10:00:00Z"),
    oneHourLater.instant()
);
```

`Clock.tick` creates a clock that updates only at a specified step, such as every second or every minute. It can be helpful when the application intentionally truncates time to a certain resolution. However, do not use `tick` merely to stabilize tests if the contract has no time-rounding rule; `fixed` is clearer for a deterministic instant.

## Measuring Execution Time Requires a Monotonic Clock

An important mistake is using `Clock` to measure how long an operation takes. `Clock` represents calendar time; it can jump forward or backward when the system clock is adjusted. To measure elapsed time within the same process, Java provides `System.nanoTime()`.

Example of measuring an operation's duration:

```java
long startedAt = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - startedAt;
```

Do not use `Instant.now()` or `clock.instant()` to measure latency or execution timeouts. If the system clock is adjusted backward, subtracting two calendar timestamps can produce an inaccurate result for actual elapsed duration.

If logic needs to test duration measurement, you can wrap the monotonic source with a small abstraction:

```java
@FunctionalInterface
interface Ticker {
    long readNanos();
}

final class ElapsedTimer {
    private final Ticker ticker;
    private final long startedAt;

    ElapsedTimer(Ticker ticker) {
        this.ticker = ticker;
        this.startedAt = ticker.readNanos();
    }

    long elapsedNanos() {
        return ticker.readNanos() - startedAt;
    }
}
```

In production, implement `Ticker` with `System::nanoTime`. In tests, use a controllable ticker:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ElapsedTimerTest {
    @Test
    void reportsElapsedTimeFromMonotonicTicker() {
        long[] current = {1_000L};
        Ticker ticker = () -> current[0];
        ElapsedTimer timer = new ElapsedTimer(ticker);

        current[0] = 4_500L;

        assertEquals(3_500L, timer.elapsedNanos());
    }
}
```

This is a separate abstraction for monotonic time; it does not replace `Clock` in business date/time logic. Use `Duration` to represent durations in APIs where appropriate, and convert to nanoseconds only at the boundary where performance is measured or compared.

## Common Mistakes When Testing Time

- **Calling `Instant.now()` directly in logic:** tests depend on execution time. Pass `Clock` via constructor or parameter.
- **Using `Thread.sleep()` to wait for time:** tests are slow and flaky. Use `Clock.fixed` or a simulated time source.
- **Unclear boundary checks:** testing only before or after the deadline while skipping the exact deadline. Write examples for all three positions whenever the policy distinguishes them.
- **Confusing timezone with instant:** `LocalDate` changes by region. Convert from `Instant` to the business timezone before extracting the date.
- **Using the machine's default timezone:** results differ between dev machines and CI. Specify `ZoneId` explicitly, typically using UTC for storage and the business zone for local calendars.
- **Using `Clock` to measure latency:** wall clocks can be adjusted. Use `System.nanoTime()` or a monotonic abstraction.
- **Confusing `Duration` with `Period`:** a calendar month is not always a fixed number of days. Choose the type based on real elapsed time versus calendar rules.
- **Leaving negative durations undecided:** a remaining-time service can return negative values past the deadline. Document in the contract whether signs are preserved or clamped at `Duration.ZERO`.
- **Misusing `Clock.tick`:** truncating time can hide discrepancies if the system does not guarantee that resolution.
- **Sharing a custom mutable clock across tests:** time state from an earlier test affects subsequent ones. Prefer immutable `Clock.fixed` or create a new clock for each test.

## Applying This in a TDD Workflow

When developing time-dependent logic, follow these steps:

1. **Identify the kind of time:** calendar instant, date in a timezone, business duration, or measured execution time.
2. **Clarify the boundaries:** does the rule trigger before, at, or after the cutoff? Which timezone applies? How are negative durations handled?
3. **Write a test with deterministic time:** create `Clock.fixed` or a controllable ticker and specify the expected outcome.
4. **Run Red:** confirm the test fails because the behavior has not been implemented yet.
5. **Inject the time source:** pass `Clock` or `Ticker` via the constructor; avoid calling global sources directly inside controlled logic.
6. **Green:** write the minimal code to satisfy the example.
7. **Expand edge cases:** add examples before, at, and after the cutoff, across day rollovers, or across timezones if relevant.
8. **Refactor:** keep time sources at component boundaries, remove direct clock calls, and re-run the test suite.

During code reviews, look for calls to `now()` or `currentTimeMillis()` buried inside business logic, check timezone specifications, and verify that duration measurements use a monotonic source. These are common causes of unstable time tests.

## Review Checklist

- [ ] Business logic receives `Clock` via constructor or parameter rather than calling the system clock directly.
- [ ] Tests use `Clock.fixed` for deterministic instants.
- [ ] Boundaries before, at, and after the deadline are tested when applicable.
- [ ] The business timezone is explicitly specified, independent of machine settings.
- [ ] `Instant`, `LocalDate`, `ZonedDateTime`, `Duration`, and `Period` are used with their proper semantics.
- [ ] The contract clearly defines how negative durations or past-due instants are handled.
- [ ] `Thread.sleep()` is not used to test time logic.
- [ ] `Clock` is not used to measure execution time; `System.nanoTime()` or a monotonic `Ticker` is used instead.
- [ ] Each test has its own or an immutable time source, with no unintended shared state.

## Conclusion

Passing `Clock` decouples the time source from business logic and makes point-in-time tests deterministic. Use `Clock.fixed` to verify before, at, and after cutoff points; use `Clock.offset` when time shifts are needed; and specify `ZoneId` explicitly for local date rules. For business durations, combine `Clock` and `Duration`; for execution timing, use a monotonic source such as `System.nanoTime()` instead of `Clock`. When the time source is controlled from the Red step onward, tests stay fast and repeatable, making implementation and refactoring safer.
