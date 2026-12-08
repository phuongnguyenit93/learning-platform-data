# Injecting a Clock to Test Time-Dependent Rules

## 1. Why Is the System Clock a Dependency?

In **Dependency Injection (DI)**, a class receives the collaborators it needs from outside, typically via its constructor, instead of locating or creating them itself. With **Inversion of Control (IoC)**, the authority to choose implementations and wire them moves to the **composition root**. We usually think of dependencies as repositories, HTTP clients, or email senders, but **the source of current time** is also a dependency.

Consider a business rule: a promotion is active from 08:00 until before 09:00 UTC. The following code looks simple:

```java
// Example needing improvement: reading the real clock directly inside business logic.
boolean isPromotionActive(Instant startsAt, Instant endsAt) {
    Instant now = Instant.now();
    return !now.isBefore(startsAt) && now.isBefore(endsAt);
}
```

This snippet has three major problems:

1. **Cannot pick the timestamp in tests:** testing right at 09:00 requires waiting for the real clock or finding a way to patch a global static method.
2. **Causes flaky tests:** a test running near midnight or an expiration boundary can produce different results depending on machine speed.
3. **Time-fetching policy is hidden inside logic:** production, tests, and different environments have distinct needs, yet all are forced to use the real clock hardcoded in the logic.

Java provides `java.time.Clock` to solve exactly this kind of problem. A class can accept `Clock` via its constructor and then call `clock.instant()` or `LocalDate.now(clock)`. The composition root chooses **`Clock.systemUTC()` in production** and **`Clock.fixed(...)` in tests**.

**Practice goals:**

- Identify business rules that genuinely depend on time and declare the time source as an explicit dependency.
- Structure constructor injection with `Clock`, without needing a DI container or mocking framework.
- Test exact timestamps **before, at, and after** start/end boundaries.
- Distinguish `Instant`, `LocalDate`, `Duration`, `ZoneId`, and the role of timezones in business-date calculations.
- Understand the scope of `Clock.fixed`, `Clock.offset`, `Clock.tick`, and `Clock.systemUTC`.
- Avoid confusing wall clocks with monotonic elapsed-time clocks, while accounting for latency and failures in real systems.

**Scope:** Plain Java with the standard `java.time` API (examples run on JDK 8 or later). This is a DI design exercise and does not cover how frameworks auto-register a `Clock` bean.

## 2. Separating "Current Time" From Business Rules

Before writing code, define the business **time contract**.

Suppose a promotion has:

- `startsAt`: the effective start instant, **inclusive**.
- `endsAt`: the expiration instant, **exclusive**.
- `now`: a current instant read from `Clock` when the operation runs.

Rule:

```text
            startsAt                         endsAt
---------------|================================|---------------
      UPCOMING           ACTIVE                     EXPIRED
                        [startsAt, endsAt)
```

Equivalent expression:

```java
boolean active = !now.isBefore(startsAt)
        && now.isBefore(endsAt);
```

Using a **half-open** interval `[startsAt, endsAt)` ensures two back-to-back promotions are not both active at the exact transition instant. However, this is a **contract decision**, not a mandatory Java rule. A different contract might specify that the end boundary is **inclusive**; in that case, the check expression must change and tests must document it.

Do not write vague rules like "valid until the end of November 18" without specifying **which timezone** and the exact cutoff instant. For example, "until the end of Nov 18 in Vietnam time" is usually modeled as the start of Nov 19 in the business timezone, checked with `now.isBefore(endExclusive)`.

### 2.1. Three Concepts to Keep Distinct

| Concept | Common Java Type | Example and Meaning |
| --- | --- | --- |
| **An absolute instant** | `Instant` | `2026-11-18T09:00:00Z`, the same point on the global timeline. |
| **Calendar date in a timezone** | `LocalDate` with `ZoneId` | Nov 19 in `Asia/Ho_Chi_Minh`, which may still be Nov 18 in UTC. |
| **Elapsed duration** | `Duration` | 30 minutes, 24 hours, 90 seconds; used to add/subtract durations or define deadlines. |

`Clock` provides an `Instant` source together with an associated timezone. However, **a Clock's timezone should not implicitly dictate every rule**: if the application serves multiple markets, pass the business `ZoneId` explicitly or construct a `Clock` with the appropriate zone at the composition root.

## 3. Comparing Approaches

### 3.1. Hardcoding the Clock Inside the Service

```java
final class LegacyPromotionService {
    boolean active(Instant startsAt, Instant endsAt) {
        Instant now = Instant.now();
        return !now.isBefore(startsAt) && now.isBefore(endsAt);
    }
}
```

Simple at first, but forces tests onto the real clock. If a specific date is required, tests often resort to static patching or waiting on wall-clock time, increasing coupling.

### 3.2. Passing `Instant now` Into the Method

```java
boolean active(Instant now, Instant startsAt, Instant endsAt) {
    return !now.isBefore(startsAt) && now.isBefore(endsAt);
}
```

This is **completely valid** and great for a pure function. The logic does not need to know about any clock. The caller is responsible for supplying `now` at call time.

If many methods in a service need the current time, injecting `Clock` into the service avoids **forcing every caller to supply the timestamp**. Both approaches work well together: `PromotionService` reads `clock.instant()` once, then delegates to `PromotionWindow.statusAt(now)` as a pure method.

### 3.3. Constructor Injection with `Clock`

```java
final class PromotionService {
    private final Clock clock;

    PromotionService(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    PromotionStatus evaluate(PromotionWindow window) {
        return window.statusAt(clock.instant());
    }
}
```

This is the primary design for this exercise. The dependency is declared explicitly and can be swapped at wiring time; Java checks the parameter type at compile time.

`Clock` **is not a scheduling service**. It answers "what time is it now?" when asked; it does not wake up the program at a deadline. To run a job at a specific time, you still need a scheduler, queue, or timer with its own lifecycle and testability.

## 4. Plain-Java Program: Time-Window Promotions

We build a pure data/rule class `PromotionWindow`, a `PromotionService` accepting `Clock`, and a `BusinessCalendar` accepting both `Clock` and `ZoneId` to compute the market's calendar date.

- Promotion starts at **08:00 UTC** on Nov 18, 2026.
- Promotion ends at **09:00 UTC** the same day (end instant exclusive).
- In the demo we use a fixed clock at **08:30 UTC**, so the output is always identical.
- The calendar-date example uses **17:30 UTC**, when in `Asia/Ho_Chi_Minh` it is already **00:30 on Nov 19**.

Save all code into `TimeRuleDemo.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Objects;

enum PromotionStatus {
    UPCOMING, ACTIVE, EXPIRED
}

// Value object: holds only timestamps and rules, never reads a clock.
final class PromotionWindow {
    private final String code;
    private final Instant startsAt;
    private final Instant endsAt;

    PromotionWindow(String code, Instant startsAt, Instant endsAt) {
        if (code == null || code.trim().isEmpty()) {
            throw new IllegalArgumentException("INVALID_PROMOTION_CODE");
        }

        this.code = code;
        this.startsAt = Objects.requireNonNull(startsAt, "startsAt");
        this.endsAt = Objects.requireNonNull(endsAt, "endsAt");

        if (!startsAt.isBefore(endsAt)) {
            throw new IllegalArgumentException(
                    "PROMOTION_WINDOW_MUST_HAVE_POSITIVE_LENGTH");
        }
    }

    String code() {
        return code;
    }

    PromotionStatus statusAt(Instant now) {
        Objects.requireNonNull(now, "now");

        if (now.isBefore(startsAt)) {
            return PromotionStatus.UPCOMING;
        }
        if (!now.isBefore(endsAt)) {
            return PromotionStatus.EXPIRED;
        }
        return PromotionStatus.ACTIVE;
    }
}

// Application service: reads time only through the injected Clock.
final class PromotionService {
    private final Clock clock;

    PromotionService(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    PromotionStatus evaluate(PromotionWindow promotion) {
        Objects.requireNonNull(promotion, "promotion");

        // Take a single time snapshot per decision.
        Instant now = clock.instant();
        return promotion.statusAt(now);
    }
}

// Calendar date rule: business ZoneId is supplied explicitly.
final class BusinessCalendar {
    private final Clock clock;
    private final ZoneId businessZone;

    BusinessCalendar(Clock clock, ZoneId businessZone) {
        this.clock = Objects.requireNonNull(clock, "clock");
        this.businessZone = Objects.requireNonNull(
                businessZone, "businessZone");
    }

    LocalDate businessDate() {
        Instant now = clock.instant();
        return now.atZone(businessZone).toLocalDate();
    }
}

public class TimeRuleDemo {
    public static void main(String[] args) {
        // Demo composition root: choose a fixed instant.
        Clock demoClock = Clock.fixed(
                Instant.parse("2026-11-18T08:30:00Z"),
                ZoneOffset.UTC);

        PromotionWindow promotion = new PromotionWindow(
                "NOV2026",
                Instant.parse("2026-11-18T08:00:00Z"),
                Instant.parse("2026-11-18T09:00:00Z"));

        PromotionService service = new PromotionService(demoClock);
        System.out.println("Status: " + service.evaluate(promotion));

        // Same Instant, different calendar date depending on timezone.
        Clock nearMidnightUtc = Clock.fixed(
                Instant.parse("2026-11-18T17:30:00Z"),
                ZoneOffset.UTC);

        BusinessCalendar vietnam = new BusinessCalendar(
                nearMidnightUtc, ZoneId.of("Asia/Ho_Chi_Minh"));

        System.out.println("Business day: "
                + vietnam.businessDate());
    }
}
```

Run with the JDK (Java 8+):

```bash
javac TimeRuleDemo.java
java TimeRuleDemo
```

Expected output:

```text
Status: ACTIVE
Business day: 2026-11-19
```

**Explanation:**

1. `PromotionWindow` does not call `Instant.now()`; it has a pure `statusAt(Instant)` method that is easy to boundary-test.
2. `PromotionService` accepts `Clock` via its constructor and takes **one** `Instant` per decision.
3. `TimeRuleDemo.main` is the illustrative composition root, choosing `Clock.fixed` so the output never varies by the day you run it.
4. `BusinessCalendar` separates the business `ZoneId` to avoid implicitly depending on the host machine's default timezone.
5. No database, network, or DI container: the exercise focuses on modeling the time source as a dependency.

### 4.1. Where Will Production Configuration Differ?

In a real application, the composition root typically creates:

```java
// Partial bootstrap illustration; classes are defined in Section 4.
Clock productionClock = Clock.systemUTC();
PromotionService service = new PromotionService(productionClock);

// Zone used for business dates can come from validated configuration.
BusinessCalendar calendar = new BusinessCalendar(
        productionClock, ZoneId.of("Asia/Ho_Chi_Minh"));
```

`Clock.systemUTC()` provides a real-time UTC source. It **does not make physical time "perfectly accurate"**: OS clock drift, NTP sync, clock adjustments, and latency can still affect behavior. However, wiring is centralized and the time source is swappable for tests.

**Do not use `Clock.systemDefaultZone()` merely for convenience** if the rule is not supposed to depend on the runtime host's timezone. Moving a server from one timezone to another can silently alter business dates without any code change.

## 5. Boundary Test Case Table

With `startsAt = 08:00:00Z` and `endsAt = 09:00:00Z`, we must verify at least these timestamps:

| UTC Timestamp on Nov 18, 2026 | Expected Status | Explanation |
| --- | --- | --- |
| `07:59:59.999999999Z` | `UPCOMING` | Exactly 1 nanosecond before start. |
| `08:00:00Z` | `ACTIVE` | Exact start instant, **inclusive**. |
| `08:30:00Z` | `ACTIVE` | Inside the active window. |
| `08:59:59.999999999Z` | `ACTIVE` | Exactly 1 nanosecond before end. |
| `09:00:00Z` | `EXPIRED` | Exact end instant, **exclusive**. |
| `09:00:00.000000001Z` | `EXPIRED` | Past the end instant. |

**Why is exact-boundary testing important?** Common bugs are using `now.isAfter(startsAt)`, which accidentally excludes the start boundary, or `!now.isAfter(endsAt)`, which accidentally includes the end boundary. Testing only at 08:30 will never catch those off-by-one defects.

Tests do not need to run on Nov 18, 2026. We **inject a fixed clock** with the desired timestamp, so tests run identically at any date and on machines with any timezone.

## 6. Plain-Java Tests Without `sleep` or Static Mocking

Create `TimeRuleTest.java` in the same directory as `TimeRuleDemo.java`:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Objects;

// Illustrative spy clock: counts how many times the service requests an Instant.
final class CountingClock extends Clock {
    private final Clock delegate;
    int instantCalls;

    CountingClock(Clock delegate) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
    }

    @Override
    public ZoneId getZone() {
        return delegate.getZone();
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return new CountingClock(delegate.withZone(zone));
    }

    @Override
    public Instant instant() {
        instantCalls++;
        return delegate.instant();
    }
}

public class TimeRuleTest {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static Clock fixedAt(String timestamp) {
        return Clock.fixed(Instant.parse(timestamp), ZoneOffset.UTC);
    }

    static void expectStatus(PromotionWindow window,
                             String timestamp,
                             PromotionStatus expected) {
        PromotionService service = new PromotionService(
                fixedAt(timestamp));
        PromotionStatus actual = service.evaluate(window);
        check(actual == expected,
                "Wrong status at " + timestamp + ": " + actual);
    }

    static void boundaryTests() {
        PromotionWindow window = new PromotionWindow(
                "NOV2026",
                Instant.parse("2026-11-18T08:00:00Z"),
                Instant.parse("2026-11-18T09:00:00Z"));

        expectStatus(window,
                "2026-11-18T07:59:59.999999999Z",
                PromotionStatus.UPCOMING);
        expectStatus(window,
                "2026-11-18T08:00:00Z",
                PromotionStatus.ACTIVE);
        expectStatus(window,
                "2026-11-18T08:30:00Z",
                PromotionStatus.ACTIVE);
        expectStatus(window,
                "2026-11-18T08:59:59.999999999Z",
                PromotionStatus.ACTIVE);
        expectStatus(window,
                "2026-11-18T09:00:00Z",
                PromotionStatus.EXPIRED);
        expectStatus(window,
                "2026-11-18T09:00:00.000000001Z",
                PromotionStatus.EXPIRED);

        boolean invalidWindowRejected = false;
        Instant sameTime = Instant.parse("2026-11-18T08:00:00Z");
        try {
            new PromotionWindow("INVALID", sameTime, sameTime);
        } catch (IllegalArgumentException expected) {
            invalidWindowRejected = true;
        }
        check(invalidWindowRejected,
                "Empty window must be rejected");

        System.out.println("BOUNDARIES PASS");
    }

    static void offsetAndIsolationTests() {
        Clock base = fixedAt("2026-11-18T08:30:00Z");
        Clock shifted = Clock.offset(base, Duration.ofMinutes(45));

        PromotionWindow window = new PromotionWindow(
                "NOV2026",
                Instant.parse("2026-11-18T08:00:00Z"),
                Instant.parse("2026-11-18T09:00:00Z"));

        PromotionService serviceA = new PromotionService(base);
        PromotionService serviceB = new PromotionService(shifted);

        check(serviceA.evaluate(window) == PromotionStatus.ACTIVE,
                "Base clock must still be in active window");
        check(serviceB.evaluate(window) == PromotionStatus.EXPIRED,
                "Offset clock must be past expiration");

        // Services do not interfere with each other's clock.
        check(serviceA.evaluate(window) == PromotionStatus.ACTIVE,
                "Clock was affected by another service");

        // withZone does not change Instant, only the clock's zone.
        Clock vietnamZone = base.withZone(
                ZoneId.of("Asia/Ho_Chi_Minh"));
        check(new PromotionService(vietnamZone).evaluate(window)
                        == PromotionStatus.ACTIVE,
                "Instant-based status must not change with timezone");

        System.out.println("OFFSET PASS");
    }

    static void calendarTests() {
        Clock fixed = fixedAt("2026-11-18T17:30:00Z");

        LocalDate dateUtc = new BusinessCalendar(
                fixed, ZoneOffset.UTC).businessDate();

        LocalDate dateVn = new BusinessCalendar(
                fixed, ZoneId.of("Asia/Ho_Chi_Minh"))
                .businessDate();

        check(LocalDate.of(2026, 11, 18).equals(dateUtc),
                "Incorrect UTC date");
        check(LocalDate.of(2026, 11, 19).equals(dateVn),
                "Incorrect Vietnam date");

        System.out.println("CALENDAR PASS");
    }

    static void clockUsageTests() {
        CountingClock spy = new CountingClock(
                fixedAt("2026-11-18T08:30:00Z"));
        PromotionService service = new PromotionService(spy);

        check(spy.instantCalls == 0,
                "Constructor must not read the clock");

        PromotionWindow window = new PromotionWindow(
                "NOV2026",
                Instant.parse("2026-11-18T08:00:00Z"),
                Instant.parse("2026-11-18T09:00:00Z"));

        check(service.evaluate(window) == PromotionStatus.ACTIVE,
                "Wrong status at fixed instant");
        check(spy.instantCalls == 1,
                "One evaluation must take only one time snapshot");

        boolean missingClockRejected = false;
        try {
            new PromotionService(null);
        } catch (NullPointerException expected) {
            missingClockRejected = true;
        }
        check(missingClockRejected,
                "Null Clock was not rejected");

        System.out.println("CLOCK USAGE PASS");
    }

    public static void main(String[] args) {
        boundaryTests();
        offsetAndIsolationTests();
        calendarTests();
        clockUsageTests();
        System.out.println("ALL PASS");
    }
}
```

Compile and run:

```bash
javac TimeRuleDemo.java TimeRuleTest.java
java TimeRuleTest
```

Expected output:

```text
BOUNDARIES PASS
OFFSET PASS
CALENDAR PASS
CLOCK USAGE PASS
ALL PASS
```

### 6.1. What Do These Tests Prove?

- **Boundary testing:** both ends of `[startsAt, endsAt)` have defined behavior verified to the nanosecond.
- **Determinism:** `Clock.fixed` always returns the same `Instant`, independent of run date and without `Thread.sleep`.
- **Simulating time progression:** `Clock.offset` tests an instant 45 minutes ahead of the base clock without altering OS time.
- **Graph isolation:** two services receive two different clocks and produce different results without touching global state.
- **Timezones:** one `Instant` can map to two different `LocalDate` values depending on business zone, while `Instant`-based status stays unchanged when only the zone changes.
- **Number of clock reads:** the `CountingClock` spy proves the constructor does not read the time and each evaluation takes only one snapshot.
- **Fail-fast:** a missing required dependency is caught immediately at service construction.

These are **unit tests for time rules and dependency usage**; they do not prove that a real system runs scheduled jobs on time or that server clocks never drift. Those require separate integration tests and operational monitoring.

## 7. Why Should You Read `now` Once Per Decision?

Another anti-pattern is reading multiple timestamps across branches of the same decision:

```java
// Do not read two different instants for one invariant.
if (!clock.instant().isBefore(windowStarts)
        && clock.instant().isBefore(windowEnds)) {
    // ...
}
```

The two reads could straddle a deadline. If the real clock adjusts between reads or an intermediate calculation takes time, the logic compares **two different time states**. For decisions that require consistency, capture a single snapshot:

```java
Instant now = clock.instant();

if (!now.isBefore(windowStarts)
        && now.isBefore(windowEnds)) {
    // ...
}
```

Furthermore, a timestamp recorded on an event should have a clear meaning: is it the time of **decision**, **request receipt**, or **successful persistence**? These can differ. Do not force them to share one value if the contract genuinely distinguishes those milestones; name them clearly and separate them into lifecycle events.

### 7.1. Object Creation Should Not Read the Clock Unnecessarily

In the demo, `PromotionService` only stores `Clock` in its constructor. That means you can construct the service at 07:00 and evaluate a promotion at 08:30 using the time when `evaluate` is called. If the constructor stored `Instant now = clock.instant()` and reused it across all requests, an application-scoped service would **forever make decisions based on startup time**.

Only capture a snapshot in the constructor if the object itself represents a **point-in-time snapshot** and that is the business contract. If a service needs the current time for each operation, read the clock inside the operation.

## 8. `Clock.fixed`, `Clock.offset`, `Clock.tick`, and Real Clocks

| API | Characteristics | Use Case |
| --- | --- | --- |
| `Clock.systemUTC()` | System time source in UTC zone. | Production composition root for `Instant`-based rules. |
| `Clock.system(zone)` | System time with specified `ZoneId`. | Applications working with local date/time in an explicit zone. |
| `Clock.fixed(instant, zone)` | Always returns a fixed `Instant`. | Testing fixed timestamps and boundary cases. |
| `Clock.offset(base, duration)` | Reads base clock and shifts by duration. | Testing before/after states; combine with a fixed clock for deterministic results. |
| `Clock.tick(base, duration)` | Truncates to discrete tick increments; may cache for efficiency. | Simulating lower resolution or systems not needing nanosecond changes. |

**Do not use `Clock.tick` as a mechanism to schedule jobs on ticks.** It only affects timestamps returned on reads, not execution scheduling. With `Clock.offset(Clock.systemUTC(), duration)`, results still **change with real time**; for fully deterministic tests, offset a fixed or controlled fake clock.

### 8.1. Do You Need a Custom `FakeClock`?

For most **single-instant rule tests**, `Clock.fixed` is enough. When a use case needs to observe **multiple steps with advancing time** in the same test flow, you can write a controlled `MutableClock`; when doing so, specify its concurrency and ownership boundaries.

Illustrative sketch (sequential execution):

```java
// Illustrative snippet implementing a mutable Clock.
final class MutableClock extends Clock {
    private Instant now;
    private final ZoneId zone;

    MutableClock(Instant initial, ZoneId zone) {
        this.now = Objects.requireNonNull(initial);
        this.zone = Objects.requireNonNull(zone);
    }

    void advance(Duration delta) {
        now = now.plus(Objects.requireNonNull(delta));
    }

    @Override
    public Instant instant() {
        return now;
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new MutableClock(now, newZone);
    }
}
```

This snippet is a **code example assuming the `java.time` and `java.util.Objects` imports above**, not a standalone file. `withZone` creates a new clock with the current snapshot, so it **does not share subsequent `advance` calls**; if the application needs two views advancing together, design shared state and synchronization explicitly.

**Do not reuse this single-threaded `MutableClock` as a singleton across parallel tests.** One test advancing the clock alters another test's results. Create a separate clock per test, or use immutable/fixed state whenever possible.

## 9. Calendar Clocks, Timezones, and Daylight Saving Time (DST)

Not all time rules should use `Instant` directly. There are two common groups:

### 9.1. Absolute Deadlines

Example: a token expires at `2026-11-18T09:00:00Z`. Here `Instant` fits because it represents a single point globally.

```java
Instant now = clock.instant();
boolean expired = !now.isBefore(expiresAt);
```

This rule does not depend on display timezone. Changing the clock's zone while keeping the same `Instant` does not change the result.

### 9.2. Local Calendar-Date Rules

Example: "discount for orders created on November 19 in Vietnam time." The rule uses `LocalDate` in a `ZoneId`:

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate today = clock.instant()
        .atZone(businessZone)
        .toLocalDate();

boolean specialDay = today.equals(LocalDate.of(2026, 11, 19));
```

Use a meaningful `ZoneId` rather than "hardcoding +7 hours" to model business timezones. In regions with DST changes or historical offset changes, converting **local date-time to Instant** must follow the zone's rules. A `LocalDateTime` alone **does not uniquely identify an Instant** during DST overlaps or gaps.

**Warning example:** "tomorrow at the same local time" can differ from "exactly 24 hours later" in DST regions. `plusDays(1)` on `ZonedDateTime` and `plus(Duration.ofHours(24))` do not always mean the same thing. Use whichever matches the business contract.

### 9.3. Modeling "End of Day" Properly

Instead of setting `23:59:59.999` and guessing data precision, use the **exclusive** start of the next day:

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate lastEligibleDay = LocalDate.of(2026, 11, 19);
Instant endExclusive = lastEligibleDay.plusDays(1)
        .atStartOfDay(businessZone)
        .toInstant();

boolean stillEligible = clock.instant().isBefore(endExclusive);
```

This expresses the rule in the local calendar and converts it to an absolute instant. It also avoids hardcoding maximum milliseconds in a day. When a region has DST or calendar transitions, `atStartOfDay(zone)` uses zone rules to pick the valid start-of-day instant.

### 9.4. Avoid Implicitly Reading the JVM Default Timezone

`LocalDate.now()` or `ZonedDateTime.now()` without a `Clock` uses the default system time source. Tests running in UTC on CI can behave differently from a developer's laptop in Asia. When local dates are part of a rule, pass **`Clock` and `ZoneId`** or a `Clock` configured with the proper zone at the composition root.

## 10. `Clock` Is Not a Monotonic Elapsed-Time Clock

This is a critical technical boundary.

`Clock.instant()` provides **wall-clock time**: used for dates, expiration timestamps, event timestamps, and comparing against UTC deadlines. A machine's wall clock can be adjusted by the OS, time sync, or admin action; it is **not monotonic**.

For **measuring execution duration**, use a monotonic elapsed-time source such as `System.nanoTime()`:

```java
long started = System.nanoTime();

performOperation();

long elapsedNanos = System.nanoTime() - started;
```

`performOperation()` is a placeholder call. `nanoTime` does not provide wall-clock timestamps and **must not be converted directly into an `Instant`**. It is suited for measuring relative intervals within the same runtime, not for storing database timestamps or checking whether a promotion expires at 09:00 UTC.

If elapsed-time measurement also needs deterministic tests, define a separate **`Ticker`/monotonic time source** (e.g., an interface returning relative `long` nanoseconds) and inject it. Do not try to use `Clock.fixed` to test elapsed-time logic, because a fixed clock never advances.

### 10.1. What Additional Dependencies Do Timeouts and Retries Need?

A client configured with a 2-second timeout does not automatically trigger a timeout just because `Clock.instant()` returns a time 2 seconds later. Testing timeouts/retries **without waiting in real time** usually requires also controlling a scheduler, timer, or executor.

```text
Ask current wall time     -> Clock
Measure elapsed duration  -> monotonic source / Ticker
Run work after 2 seconds  -> Scheduler / Timer / Executor
```

Each abstraction has a distinct responsibility. The composition root wires each appropriate component, while unit tests replace only what they need to control.

## 11. Common Design and Testing Mistakes

### 11.1. Using `Thread.sleep` to Wait for Expiration

```java
// Do not test time rules by waiting in real time.
Thread.sleep(1_000);
assertTrue(service.expired());
```

This test is slow, scheduler-dependent, and prone to failure on heavily loaded CI machines. For `Clock`-based rules, inject `Clock.fixed` **past the expiration instant** and verify immediately.

### 11.2. Comparing Against the Date the Test Runs

```java
// Can fail near midnight or in different timezones.
LocalDate today = LocalDate.now();
```

Do not generate test data relative to `today` when the goal is testing a specific date rule. Use fixed dates meaningful to the contract.

### 11.3. Static-Mocking `Instant.now()` for Every Test

Although a library can override static API return values, doing so increases coupling to mock mechanics, scoping, and cleanup. Injecting `Clock` **declares the service's dependency explicitly**, giving each test its own time source. There is no need to add a `ClockProvider` wrapper interface around `Clock` if the standard API suffices.

### 11.4. Capturing Time in the Constructor and Keeping It Forever

```java
// Wrong if the service must evaluate against each request's time.
final class BadPromotionService {
    private final Instant startupTime;

    BadPromotionService(Clock clock) {
        startupTime = clock.instant();
    }

    // Later decisions forever use startup time.
}
```

This is a lifecycle bug: `Clock` was injected, yet read at the wrong time. If the service is shared across the application lifetime, `startupTime` is not "now" for subsequent requests.

### 11.5. Using `LocalDateTime` Without a Timezone for Global Expiry

When timestamps are persisted or exchanged across systems, `LocalDateTime` lacking a zone/offset creates ambiguity. Use `Instant` for absolute instants or `ZonedDateTime`/`OffsetDateTime` when semantics require a zone/offset. Store `LocalDateTime` only when the domain truly means a local wall time not bound to a specific instant.

### 11.6. Using a Fixed Clock for Integration Tests Relying on a Real Scheduler

A service receiving `Clock.fixed` can evaluate deadlines properly, yet a framework scheduler still uses the real system clock. If an integration test expects a scheduler to fire, there must be a way to trigger and control the scheduler, not merely swap the use case's clock.

### 11.7. Sharing a Mutable Clock Across Tests

A static `MutableClock` adjusted by multiple tests creates test-order dependencies. Each test should create its own clock or object graph and keep no cross-test state.

### 11.8. Ignoring Clock Skew Across Servers

`Clock.systemUTC()` does not guarantee two JVMs on two servers agree to the nanosecond. Critical expiration rules are also affected by clock synchronization, network latency, authoritative server-side verification, and how tokens/deadlines are issued. Distributed systems may need an explicitly defined clock-skew tolerance policy rather than adding arbitrary offsets in every service.

## 12. Combining Clock with Repositories or Business Events

A real use case often not only computes status but also **persists data**. You can inject both a repository and a clock:

```java
// API illustration; dependent types are assumed contracts.
final class BookingService {
    private final Clock clock;
    private final BookingRepository repository;

    BookingService(Clock clock, BookingRepository repository) {
        this.clock = Objects.requireNonNull(clock, "clock");
        this.repository = Objects.requireNonNull(
                repository, "repository");
    }

    void requestCancellation(String bookingId) {
        Instant now = clock.instant();

        Booking booking = repository.find(bookingId);
        if (!now.isBefore(booking.cancellationDeadline())) {
            throw new IllegalStateException(
                    "CANCELLATION_DEADLINE_PASSED");
        }

        repository.saveCancellation(bookingId, now);
    }
}
```

This snippet **is not a standalone program** because `BookingRepository` and `Booking` are undefined; it illustrates combining dependencies. Unit tests using a fake repository and `Clock.fixed` can verify **cancellation allowed/expired** without touching a real database.

**Consider race conditions:** time and database state can change between reading the booking and saving the cancellation. If the expiration condition is a mandatory data-integrity rule, a real system may need to check it **inside a transaction or conditional update statement**, using an appropriate time source and consistency level. Clock injection makes the time decision **testable**; it does not automatically ensure transactions or synchronization with database time.

### 12.1. Where Should Event Timestamps Come From?

If a service emits `PromotionEvaluatedEvent`, clarify whether the timestamp represents:

- Time of **receiving the request**;
- Time of **evaluating the rule**;
- Time of **writing the event to storage**; or
- Time of **publishing the event**.

These are four potentially distinct moments. Inject `Clock` into the component that owns the timestamp's meaning, rather than letting adapters generate timestamps independently while business logic assumes they match.

## 13. Practical Workflow for Introducing `Clock` Into Legacy Code

A safe refactoring path:

1. **Locate time reads:** `Instant.now()`, `LocalDate.now()`, `ZonedDateTime.now()`, `System.currentTimeMillis()`, `new Date()`, and deadline calculations in the codebase.
2. **Classify by semantics:** absolute instant, local calendar date, elapsed duration, execution schedule, or timeout? Do not force everything onto `Clock`.
3. **Define boundary contracts:** `>= startsAt`, `< endsAt`, which zone's date, how rounding behaves? Encode them in tests.
4. **Inject `Clock` where current time is genuinely needed**, and move pure calculations to methods accepting `Instant` where sensible.
5. **Wire at the composition root:** `Clock.systemUTC()` for production and `Clock.fixed(...)` in tests; pass business `ZoneId` when needed.
6. **Write deterministic tests:** before, right at, and after each boundary; check invalid values and behavior across repeated calls.
7. **Control I/O paths:** when using repositories, events, or jobs, add appropriate fakes/spies and integration tests for real adapters.
8. **Review concurrency/lifecycle:** avoid unsafely shared mutable clocks, request state retained in singletons, or mismatched scheduler vs. application clocks.
9. **Monitor and observe in production:** clock skew, timezone, deadline, and date-data bugs need appropriate observability without logging sensitive data.

**When does a DI container enter?** As an application grows, a framework can configure a shared `Clock` bean and inject it into services. This reduces wiring boilerplate, but does not replace choosing the right `Instant`/`LocalDate`, zone, boundaries, and real tests. Learning manual `Clock` injection in plain Java clarifies those decisions before automating them.

## 14. Extended Practice Exercises

**Scenario:** a system allows booking cancellations up to 24 hours before check-in time. Check-in time is stored as an `Instant`. The system also sends a reminder on the **calendar day before check-in** in each property's local timezone.

Carry out the following:

1. **Write the deadline contract:** if check-in is `2026-12-10T08:00:00Z`, what is the free-cancellation deadline? Is cancelling exactly at the deadline allowed? Pick one rule and state it explicitly.
2. **Design the service:** create `CancellationPolicy` accepting `Clock` and `Duration cancellationWindow`, validate the constructor, and use `clock.instant()`.
3. **Boundary tests:** `Clock.fixed` at 1 nanosecond before, exactly at, and 1 nanosecond after the deadline; assert the outcomes.
4. **Controlled time shift:** use `Clock.offset` to test an overdue booking without sleeping.
5. **Timezone check:** the same `Instant` can be two different dates in `Asia/Ho_Chi_Minh` and `America/New_York`. Create `ReminderDayPolicy` using the property's `ZoneId`, not the server default timezone.
6. **Distinguish 24 hours from one calendar day:** in a DST region, is `checkIn.minus(Duration.ofHours(24))` equivalent to "the previous day at the same local time"? Explain and choose the right semantics.
7. **Wire tests:** create a fake `BookingRepository` to verify that when past deadline no cancellation is saved; when eligible, the timestamp supplied by the clock is recorded.
8. **Handle concurrency:** if a request arrives right at the deadline while an admin concurrently moves check-in, propose where to check the condition inside a transaction.
9. **Limitations of Clock:** if reminders must be sent automatically on schedule, what scheduler dependency is still needed? How would you test the schedule without waiting for real time?
10. **Deployment tests:** design an integration test checking how timestamps and timezones are persisted in the database, plus a test using a DST-observing zone.

**Self-check hint:** under the rule "cancellable **before** the deadline," the condition is `clock.instant().isBefore(checkIn.minus(Duration.ofHours(24)))`. If the contract allows cancelling **at** the deadline, adjust the expression and tests. The "previous day" rule must specify zone and calendar semantics; `Duration.ofHours(24)` is not always one calendar day under DST. Fake repositories verify business orchestration, but do not replace real transaction/integration tests.

## 15. End-of-Lesson Checklist

| Question | Sign of Good Design |
| --- | --- |
| Does the service still call `Instant.now()` or `LocalDate.now()`? | Time source is passed explicitly when testing or environment variation is needed. |
| Are effective intervals and inclusivity/exclusivity documented? | Boundary test table covers before/at/after every milestone. |
| Are appropriate time types used? | `Instant` for absolute timestamps; `LocalDate` + zone for calendar dates; `Duration` for spans. |
| Is time read consistently within a single decision? | One `clock.instant()` snapshot is used when rules require the same instant. |
| Do unit tests use `sleep` or depend on today's date? | Uses `Clock.fixed`, `Clock.offset`, or purposeful fakes; fast and deterministic. |
| Are timezones configured explicitly? | No hidden dependence on JVM/CI default timezone. |
| Is `Clock` confused with a scheduler or ticker? | Distinguishes calendar time, elapsed time, and job triggering. |
| Are scope and concurrency controlled? | Mutable clocks are not recklessly shared; request state is not held beyond scope. |
| Are there integration tests for external boundaries? | Verifies database, timezones, deadlines, and real scheduler behavior when needed. |

**Key takeaway:** Current time is an **injectable dependency**. Using `java.time.Clock` moves time-source selection to the composition root, lets you test time-based rules in plain Java, and eliminates reliance on `Thread.sleep` or wall-clock time. Clarify effective boundaries, timezones, and timestamp semantics first; then combine with repositories, lifecycles, and DI containers to solve larger problems.
