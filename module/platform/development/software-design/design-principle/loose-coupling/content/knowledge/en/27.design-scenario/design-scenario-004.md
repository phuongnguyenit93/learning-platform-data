# Separating the Time Source from Expiration Calculation Rules

## Scenario context

A subscription management system needs to determine customer expiration dates and access rights. A plan may last 30 days, 12 months, or end at the close of business in the customer's time zone. When a user renews, the system must calculate the new expiration based on policy: add the duration to the current date, extend from the previous expiration if still active, or start from the renewal timestamp if the plan has already expired.

The first version calls `Instant.now()` or `LocalDate.now()` directly in multiple places. Unit tests end up depending on real wall-clock time, runs near midnight can yield inconsistent results, and changing renewal rules forces edits to code that reads the system clock.

This is a loosely coupled design scenario: the time source is an environmental dependency, while expiration determination is a business rule. Separating the two responsibilities makes it possible to swap the time source, test boundary timestamps, and change policies without coupling them together.

After this lesson, you will be able to:

- Identify scattered system clock reads in business logic.
- Separate the time source from expiration policies using `Clock` or an equivalent abstraction.
- Distinguish `Instant`, `LocalDate`, `LocalDateTime`, `ZonedDateTime`, `ZoneId`, `Duration`, and `Period`.
- Explicitly define whether an expiration boundary is inclusive or exclusive and how edge instants are handled.
- Design rules around local calendars, time zones, DST, and business days.
- Write deterministic tests using `Clock.fixed()` and controlled timestamps.
- Wire the time source at the composition root/Spring and avoid depending on a global clock.

## 1. Identify problems in the initial design

Suppose a service activates a 30-day plan:

```java
public final class SubscriptionService {
    public Subscription activate(CustomerId customerId) {
        Instant now = Instant.now();
        Instant expiresAt = now.plus(Duration.ofDays(30));

        Subscription subscription = new Subscription(
            customerId,
            now,
            expiresAt
        );

        // Save subscription...
        return subscription;
    }
}
```

This snippet looks simple, yet `SubscriptionService` executes both the use case and selects the time source itself. Another class might read `LocalDate.now()` using the machine's default time zone. A renewal job might use `ZonedDateTime.now()` under a different configuration. As a result, components may disagree on the same notion of "now".

### 1.1. Resulting issues

- **Non-deterministic tests:** tests run today versus tomorrow can produce different outcomes.
- **Hard to verify boundaries:** it is difficult to reproduce the exact instant immediately before or right at expiration.
- **Environment dependence:** `LocalDate.now()` defaults to the system time zone; machines running in different regions may compute different dates.
- **Mixed rules and time source:** changing how time is obtained can force changes to business policies.
- **Multiple "now" sources:** steps within the same use case may read time at slightly different instants.
- **Hard to simulate past or future time:** testing renewals, grace periods, or historical data requires waiting or altering the system clock.

### 1.2. Distinguish two questions

**Time source** answers: "What time is it right now according to the clock the application trusts?"

**Expiration rule** answers: "Given a reference instant, plan duration, and plan policy, when must access expire?"

The two questions can be handled in separate components. The policy does not need to read the clock itself; the caller provides the reference timestamp.

## 2. Model time faithfully to business meaning

Before refactoring, determine whether "expiration" represents an absolute instant in time or a local calendar date. Choosing the wrong time type can break policy logic even after injecting `Clock`.

### 2.1. Java time types

| Type | Meaning | When to use |
|---|---|---|
| `Instant` | An absolute point on the UTC timeline | Creation, payment, exact expiration instants |
| `LocalDate` | Calendar date without time or time zone | Filing deadlines on a local date |
| `LocalTime` | Time on a wall clock without date or time zone | Daily opening hours |
| `LocalDateTime` | Date and time without a time zone | Local schedule data to be paired with `ZoneId` later |
| `ZonedDateTime` | Date and time with a specific time zone | Computing instants on a regional calendar |
| `OffsetDateTime` | Date and time with a fixed UTC offset | Exchanging timestamps with explicit offsets |
| `ZoneId` | Time zone rules, including history and DST | `Asia/Ho_Chi_Minh`, `Europe/Paris` |
| `Duration` | Time span in seconds/nanoseconds | 24 hours, 30 × 24 hours, timeouts |
| `Period` | Time span in calendar years/months/days | 1 month, 1 year, 30 calendar days |

### 2.2. Instant and LocalDate are not arbitrarily interchangeable

If the contract states a plan expires at an exact instant, store `Instant`:

```java
Instant expiresAt = activatedAt.plus(Duration.ofDays(30));
```

If the contract states a plan is valid through the end of June 30 in the customer's time zone, model `LocalDate` together with `ZoneId`, or convert it to an end-of-day `Instant` in the specified time zone.

Do not store a `LocalDateTime` and assume it uniquely identifies an absolute point in time. Without a `ZoneId` or offset, values can become ambiguous in regions observing DST.

### 2.3. Duration and Period are different

`Duration.ofDays(30)` is thirty 24-hour intervals. `Period.ofMonths(1)` is one calendar month. These two values are not equivalent.

For example, a "one-month" plan activated on the 31st may require a specific rule for a following month without a 31st day: clamping to the last day of the month, rejecting, or applying a contractually defined calculation.

Let business rules dictate the semantics, rather than letting a Java type choice accidentally decide the policy.

## 3. Turn the time source into a dependency

Java provides `java.time.Clock`, a replaceable abstraction for reading time. `Clock` allows production to use the system clock and tests to use a fixed clock.

### 3.1. Inject Clock via constructor

```java
public final class SubscriptionService {
    private final Clock clock;
    private final SubscriptionRepository subscriptions;
    private final ExpirationPolicy expirationPolicy;

    public SubscriptionService(
            Clock clock,
            SubscriptionRepository subscriptions,
            ExpirationPolicy expirationPolicy) {
        this.clock = clock;
        this.subscriptions = subscriptions;
        this.expirationPolicy = expirationPolicy;
    }

    public Subscription activate(
            CustomerId customerId,
            SubscriptionPlan plan) {
        Instant activatedAt = clock.instant();
        Instant expiresAt = expirationPolicy.expiresAt(activatedAt, plan);

        Subscription subscription = new Subscription(
            customerId,
            activatedAt,
            expiresAt
        );
        subscriptions.save(subscription);
        return subscription;
    }
}
```

The service captures one reference instant and passes it into the policy. Within the same use case, reuse that same `activatedAt` to compute dependent timestamps rather than reading the clock multiple times.

### 3.2. Production clock

```java
Clock clock = Clock.systemUTC();
```

`Clock.systemUTC()` provides instants from the system clock as a UTC-bound clock. It is appropriate when the domain stores and compares absolute instants. If a policy needs local dates, convert `Instant` using an explicitly supplied `ZoneId`.

### 3.3. No need to invent a Clock interface when Java's suffices

`java.time.Clock` is usually a small enough abstraction. Only create a custom `TimeProvider` if the domain/application needs a narrower contract, such as exposing only `Instant` and the organization wants to shield the Java time API:

```java
public interface TimeProvider {
    Instant now();
}

public final class SystemTimeProvider implements TimeProvider {
    private final Clock clock;

    public SystemTimeProvider(Clock clock) {
        this.clock = clock;
    }

    @Override
    public Instant now() {
        return clock.instant();
    }
}
```

Do not wrap `Clock` merely to rename it without gaining benefits in semantics, control, or compatibility. Every added abstraction incurs cost: extra types, implementations, and wiring.

## 4. Separate expiration policy from Clock

The policy should accept the required inputs such as start instant, duration, plan type, time zone, or business calendar. It returns a result according to rules without reading global time itself.

### 4.1. Simple duration-based policy

```java
public interface ExpirationPolicy {
    Instant expiresAt(Instant startsAt, SubscriptionPlan plan);
}

public final class FixedDurationExpirationPolicy implements ExpirationPolicy {
    @Override
    public Instant expiresAt(Instant startsAt, SubscriptionPlan plan) {
        return startsAt.plus(plan.duration());
    }
}
```

`ExpirationPolicy` does not need to know the current time. The same inputs always yield the same output, making it easy to test and reuse across environments.

### 4.2. Calendar-month policy

```java
public final class CalendarMonthExpirationPolicy {
    public LocalDate expiresOn(LocalDate startsOn, int months) {
        return startsOn.plusMonths(months);
    }
}
```

`LocalDate.plusMonths()` resolves non-existent dates by adjusting to the last valid day of the month. If the business contract requires a different behavior, implement it explicitly and write tests for days 29, 30, and 31.

### 4.3. Local-date and time-zone policy

```java
public final class LocalDateExpirationPolicy {
    public Instant endExclusive(
            LocalDate lastValidDate,
            ZoneId customerZone) {
        return lastValidDate.plusDays(1)
            .atStartOfDay(customerZone)
            .toInstant();
    }
}
```

Here the policy returns an exclusive end boundary: the start of the day following the last valid date. This representation enables access checks using a simple comparison `now.isBefore(endExclusive)`.

`atStartOfDay(zone)` applies time zone rules for that date. Do not manually add 24 hours to an `Instant` to find the next day when the business meaning is "the next calendar day" in a time zone.

## 5. Define expiration semantics clearly

The phrase "expires on June 30" can be interpreted in at least two ways:

1. No longer valid starting at 00:00 at the beginning of June 30.
2. Valid through all of June 30 and no longer valid starting at 00:00 on July 1.

If the contract does not specify this clearly, different services may implement conflicting behavior.

### 5.1. Inclusive end vs. exclusive end

A safe approach is storing validity windows as `[startsAt, endsAtExclusive)`:

```java
public record ValidityWindow(Instant startsAt, Instant endsAtExclusive) {
    public boolean contains(Instant instant) {
        return !instant.isBefore(startsAt)
            && instant.isBefore(endsAtExclusive);
    }
}
```

This interval includes the start instant and excludes the end instant. Two consecutive windows can touch without overlapping:

```text
Plan A: [2026-06-01T00:00Z, 2026-07-01T00:00Z)
Plan B: [2026-07-01T00:00Z, 2026-08-01T00:00Z)
```

At exactly `2026-07-01T00:00Z`, Plan A has expired and Plan B becomes active.

### 5.2. Avoid representing "23:59:59.999999999"

Do not create an end-of-day timestamp by subtracting one nanosecond or millisecond from the next day and storing it as an inclusive value. Timestamp precision can differ across databases, message formats, and runtimes.

Using the start of the next day in the target zone with exclusive semantics is much clearer. Even if the database stores timestamps at lower precision, comparisons remain stable.

### 5.3. Separate expiration timestamp from business lifecycle state

A subscription whose `expiresAt` has passed may not automatically transition to `EXPIRED` if a workflow relies on a job or event to update it. You can distinguish:

- **Validity:** whether access is currently valid at the time of inspection.
- **Lifecycle state:** whether the subscription is `ACTIVE`, `SUSPENDED`, `CANCELLED`, or `EXPIRED`.
- **Processing status:** whether the expiration job has already processed it.

Do not use a single timestamp to replace the entire state machine. If there is lag between expiration time and the status-updating job, APIs must decide whether to rely on validity or persisted lifecycle state.

## 6. Time zones and DST

Local calendar rules require an explicit `ZoneId`. A time zone is not merely a fixed offset; it encodes historical rules and daylight saving time (DST), which can shift local time forward or backward.

### 6.1. Do not rely on the system default zone

Code like:

```java
LocalDate today = LocalDate.now();
```

implicitly uses the machine's default time zone. When the application runs in a different container or region, the result can change.

Use:

```java
LocalDate today = LocalDate.now(clock.withZone(customerZone));
```

or:

```java
LocalDate today = clock.instant()
    .atZone(customerZone)
    .toLocalDate();
```

Here `customerZone` must come from configuration or validated business data, never arbitrarily from the host's default time zone.

### 6.2. ZoneId differs from offset

`+07:00` is an offset at a specific point in time. `Asia/Ho_Chi_Minh` is a time zone identifier with rules. If a policy depends on local calendars spanning multiple years, storing `ZoneId` is more meaningful than a fixed offset.

For absolute instants, store `Instant` (UTC). For calendar dates or business schedules, also store `ZoneId` or the corresponding business calendar so policies can be re-evaluated accurately.

### 6.3. DST creates days that are not 24 hours long

In regions with DST, a local calendar day can be 23 or 25 hours long. If the contract is "add one calendar day", use `LocalDate.plusDays(1)` and convert with `ZoneId`. If the contract is "add exactly 24 hours", use `Duration.ofHours(24)`.

These two rules are different and must be described in business terminology.

## 7. Common renewal policies

Separating the clock from policies makes it clear how renewal rules work without duplicating clock-reading code.

### 7.1. Sequential renewal from current expiration

If the subscription is still valid, add the new duration to the old expiration; if already expired, start from the current time:

```java
public final class RenewalPolicy {
    public Instant nextExpiry(
            Instant now,
            Instant currentExpiry,
            Duration extension) {
        Instant base = currentExpiry.isAfter(now) ? currentExpiry : now;
        return base.plus(extension);
    }
}
```

The policy receives `now` from the caller. It never calls `Instant.now()` internally.

### 7.2. Calendar-month renewal

```java
public LocalDate nextCalendarExpiry(
        LocalDate today,
        LocalDate currentExpiry,
        Period extension) {
    LocalDate base = currentExpiry.isAfter(today) ? currentExpiry : today;
    return base.plus(extension);
}
```

If the current expiration is the last day of a month, determine whether adding one month clamps to the end of the next month or follows another policy. Write tests to turn that decision into a contract.

### 7.3. Grace period

A grace period can be measured from `expiresAt` or from the moment the system records the expiration. The two approaches have different semantics if the job runs late.

```java
public Instant graceEndsAt(Instant expiresAt, Duration gracePeriod) {
    return expiresAt.plus(gracePeriod);
}
```

Do not use the job execution time as the anchor if the policy requires the grace period to start immediately when the plan expires. The reference instant must be determined by the domain rule.

### 7.4. Business days and holidays

Some expirations or response deadlines are measured in business days rather than calendar days. This requires a `BusinessCalendar` or working-schedule policy that knows weekends and holidays.

```java
public interface BusinessCalendar {
    LocalDate nextBusinessDay(LocalDate date, Region region);
}
```

Do not embed holiday lists into `Clock`. The clock only provides the current instant; the working calendar is a separate dependency/policy.

## 8. Deterministic testing with Clock.fixed

Once the clock is injected, tests can freeze time to reproduce exact business scenarios.

```java
class SubscriptionServiceTest {
    private static final Instant NOW = Instant.parse("2026-06-15T10:00:00Z");

    @Test
    void activatesSubscriptionForThirtyDays() {
        Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);
        SubscriptionRepository repository = new InMemorySubscriptionRepository();
        ExpirationPolicy policy = (start, plan) -> start.plus(Duration.ofDays(30));
        SubscriptionService service = new SubscriptionService(clock, repository, policy);

        Subscription subscription = service.activate(
            new CustomerId("C-101"),
            SubscriptionPlan.thirtyDays()
        );

        assertEquals(NOW, subscription.activatedAt());
        assertEquals(NOW.plus(Duration.ofDays(30)), subscription.expiresAt());
    }
}
```

The test does not need to wait 30 days or alter the OS clock. It always runs with the same input and yields the same output.

### 8.1. Clock.fixed and Clock.offset

- `Clock.fixed(instant, zone)` returns the exact same instant on every read.
- `Clock.offset(baseClock, duration)` creates a clock shifted by a duration relative to a base clock, useful for certain simulation tests.
- `Clock.system(zone)` uses the system clock with a specific zone.

For tests that advance time step by step, you can write a custom test-controlled `Clock` or an advanceable abstraction. Do not actually sleep to wait for time to pass.

### 8.2. Testing boundary instants

For a validity window `[start, endExclusive)`, test:

| Instant | Expected result |
|---|---|
| `start - 1 ns` | Not yet valid |
| `start` | Valid |
| `endExclusive - 1 ns` | Still valid |
| `endExclusive` | Expired |
| `endExclusive + 1 ns` | Expired |

These tests catch reversed `isBefore`/`isAfter` comparisons or inconsistent inclusive/exclusive usage.

### 8.3. Verify time is read once

If a use case calls `clock.instant()` multiple times, results may differ when tested with an advancing clock or when crossing a second/day boundary in production. For business operations needing a consistent anchor, read the clock once at the start of the use case and pass that value down to policies.

## 9. Testing local calendars and end-of-month dates

A test using only UTC and mid-month dates is insufficient to cover calendar policies.

### 9.1. Testing short months

```java
@Test
void addsOneMonthToEndOfLongMonthUsingCalendarRule() {
    LocalDate start = LocalDate.of(2026, 1, 31);

    LocalDate result = start.plusMonths(1);

    assertEquals(LocalDate.of(2026, 2, 28), result);
}
```

The test clearly reflects the Java semantics in use. If the business requires a different rule, change the implementation and expected value according to the agreed policy.

### 9.2. Testing calendar dates in a time zone

```java
@Test
void endsAtStartOfNextLocalDay() {
    ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
    LocalDate lastValidDay = LocalDate.of(2026, 6, 30);

    Instant end = lastValidDay.plusDays(1)
        .atStartOfDay(zone)
        .toInstant();

    assertEquals(
        LocalDateTime.of(2026, 7, 1, 0, 0),
        end.atZone(zone).toLocalDateTime()
    );
}
```

### 9.3. Testing DST

For zones with DST, pick spring/fall transition dates and verify the policy. Do not hardcode that every day has 24 hours.

```java
ZoneId zone = ZoneId.of("Europe/Paris");
LocalDate dayBeforeTransition = LocalDate.of(2026, 3, 29);

Instant start = dayBeforeTransition.atStartOfDay(zone).toInstant();
Instant nextDay = dayBeforeTransition.plusDays(1).atStartOfDay(zone).toInstant();
Duration elapsed = Duration.between(start, nextDay);
```

Tests should verify the calendar rules the product requires, not merely assert a fixed number for all zones. The JDK time zone database is also updated when regulations change, so builds and runtimes must be kept up to date.

## 10. Integrating Clock with Spring

Spring can provide `Clock` as a bean at the composition root:

```java
@Configuration
public class TimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Services receive `Clock` via constructor:

```java
@Service
public class SubscriptionApplicationService {
    private final Clock clock;
    private final ExpirationPolicy expirationPolicy;

    public SubscriptionApplicationService(
            Clock clock,
            ExpirationPolicy expirationPolicy) {
        this.clock = clock;
        this.expirationPolicy = expirationPolicy;
    }
}
```

If an application needs clocks with different zones, use qualifiers or provide a single UTC `Clock` and pass `ZoneId` per business context. Avoid letting individual services create `Clock.systemDefaultZone()`.

### 10.1. Do not let test profiles alter policies

You can replace the `Clock` bean with `Clock.fixed()` in a test context. The policy does not need to know whether it is running in production or tests; it receives time values through its dependencies.

### 10.2. Separate time zone configuration

If the system has a default business time zone, declare the `ZoneId` or configuration property explicitly. If the time zone belongs to a customer/branch, store and validate it as domain data. Do not treat the server's time zone as the source of truth.

## 11. System clocks, monotonic clocks, and distributed clocks

Not every time-measurement need should use `Clock`.

### 11.1. Wall clock

`Clock`/`Instant` represents calendar time (wall clock), suitable for storing timestamps, comparing expirations, and exchanging values across systems. Wall clocks can be adjusted by NTP synchronization, machine configuration, or system time changes.

### 11.2. Monotonic clock

To measure elapsed time, timeouts, or operation durations within the same process, use a monotonic time source such as `System.nanoTime()`. It does not represent calendar date/time and should not be persisted as a business timestamp.

For example:

```java
long started = System.nanoTime();
try {
    performOperation();
} finally {
    long elapsedNanos = System.nanoTime() - started;
    metrics.recordDuration(Duration.ofNanos(elapsedNanos));
}
```

### 11.3. Never assume clocks across machines are perfectly synchronized

In distributed systems, clocks on two nodes can drift apart. Timestamps from two services do not reliably establish exact causal ordering. Use trace/span relationships, message sequences, or versions to analyze ordering; never rely solely on wall-clock timestamps.

For deadlines transmitted over the network, establish conventions for how they are represented and how remaining time is calculated. Never transmit monotonic values from one process to another because their origins are not shared.

## 12. Reproducing and controlling time in jobs/schedulers

A scheduler may run a job every minute to clean up expired subscriptions. The job needs to know the current instant, while the policy determines which records have expired.

```java
public final class ExpirationJob {
    private final Clock clock;
    private final SubscriptionRepository subscriptions;

    public ExpirationJob(Clock clock, SubscriptionRepository subscriptions) {
        this.clock = clock;
        this.subscriptions = subscriptions;
    }

    public int expireDueSubscriptions() {
        Instant now = clock.instant();
        return subscriptions.markExpiredBefore(now);
    }
}
```

Queries must match `endExclusive <= now` semantics or equivalent conditions. Jobs may run late or re-run; state updates must be idempotent and enforce concurrency control.

### 12.1. Scheduler time is not business policy

The scheduler decides when to attempt running the work. The policy decides expiration criteria. Do not bake "job runs at 00:00" into the definition of expiration when the business requires a different absolute boundary.

### 12.2. Handling delayed jobs

If the scheduler stops for an hour, the next run must process all due subscriptions, not just records that expired in the previous minute. Querying by the current instant and current state is generally safer than assuming a job runs precisely every minute.

## 13. Persisting and exchanging expiration dates

When storing data, choose consistent types and conventions:

- absolute instants: store UTC timestamp/`Instant`;
- calendar dates: store date without time;
- business time zones: store `ZoneId` when local calendar re-interpretation is needed;
- durations: store duration/period or plan type so policies can be reapplied;
- semantics: document explicitly whether `endsAt` is inclusive or `endsAtExclusive`.

Do not store the string `"30 days"` if the system needs to know whether it means 30 × 24 hours or 30 calendar days. Store typed representations like `Duration`, `Period`, or a plan code with versioned rules.

### 13.1. API contracts

If an API returns `expiresAt`, the timestamp should have an explicit time zone/offset, typically ISO-8601 UTC:

```json
{
  "subscriptionId": "sub-204",
  "expiresAt": "2026-07-15T10:00:00Z",
  "validUntilExclusive": true
}
```

If returning a calendar date:

```json
{
  "validThrough": "2026-06-30",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

Consumers need to know the semantics and time zone to display correctly. Do not send a zoneless `LocalDateTime` and leave each consumer guessing.

### 13.2. Versioning policy changes

If expiration rules change, you may need to store the policy version or a snapshot of the parameters applied at activation time. Otherwise, recalculating old subscriptions with a new policy can unintentionally alter historical outcomes.

## 14. Refactoring workflow for this scenario

### Step 1: Locate all direct time reads

Search for `Instant.now()`, `LocalDate.now()`, `ZonedDateTime.now()`, `new Date()`, and wrappers reading the system clock. Categorize usages into business logic, logging, elapsed-time measurement, and schedulers.

### Step 2: Clarify expiration semantics

Is it an absolute instant, calendar date, end-of-day instant, or business-calendar deadline? Is the boundary inclusive or exclusive? Which time zone applies?

### Step 3: Supply reference time into use cases

Inject `Clock` into application services or at appropriate boundaries. Read it once per business decision that requires internal consistency.

### Step 4: Extract pure policies

Create policies taking start time, plan, zone, or calendar. Never let policies call the system clock or read environment state.

### Step 5: Convert data to proper types

Use `Instant` for absolute instants, `LocalDate` for calendar dates, `ZoneId` for time zone rules, `Duration` for exact elapsed spans, and `Period` for calendar spans.

### Step 6: Wire the clock at the composition root

Production uses the appropriate system clock. Tests use a fixed/test-controlled clock. Configure zones at the boundary and pass them explicitly.

### Step 7: Write boundary tests

Test before/at/after expiration, end-of-month, leap days, DST, grace periods, and renewals. Verify both persistence queries and API contracts.

### Step 8: Eliminate hidden time sources

Once consumers are migrated, prevent policies or domain entities from calling `now()` directly. Use architecture/static checks if the project needs to enforce this rule.

### Step 9: Monitor legacy data and rollout

If inclusive/exclusive semantics or timestamp types change, run migrations, reconcile records, and perform a compatible rollout. Do not alter existing customers' expirations without a business decision.

## 15. Common mistakes

- **Injecting Clock while the policy still calls `Instant.now()`:** the time source remains hidden in part of the logic.
- **Using default `LocalDate.now()`:** results depend on the host machine's time zone.
- **Using `Duration.ofDays(30)` for "one month":** confuses thirty 24-hour intervals with a calendar month.
- **Using `LocalDateTime` as an absolute timestamp:** lacks zone/offset and becomes ambiguous.
- **Adding 24 hours to advance to the next day:** wrong for calendar-date policies in DST regions.
- **Leaving inclusive/exclusive undefined:** service and database may evaluate the exact expiration instant differently.
- **Constructing end-of-day via nanoseconds:** depends on timestamp precision and drifts when stored.
- **Reading the clock multiple times in one use case:** calculations within the same transaction may use different reference instants.
- **Using wall clock for timeouts:** system clock adjustments can skew durations; use a monotonic clock.
- **Assuming node clocks are perfectly synchronized:** timestamps do not always reflect causal order.
- **Putting the business calendar inside Clock:** mixes the time source with holiday policies.
- **Testing with sleep or mutating the system clock:** slow, flaky, and can interfere with other environments.
- **Failing to store ZoneId when local date interpretation is needed:** cannot accurately reconstruct semantics later.
- **Recalculating old expirations with a new policy:** can alter contracts already granted to customers.

## 16. Self-assessment checklist

- [ ] Does business logic read the system clock directly in multiple places?
- [ ] Is the time source injected via `Clock` or an abstraction with a clear rationale?
- [ ] Do expiration policies accept reference timestamps rather than calling `now()` themselves?
- [ ] Were `Instant`, `LocalDate`, `ZoneId`, `Duration`, or `Period` chosen appropriately?
- [ ] Does the contract explicitly state whether expiration is inclusive or exclusive?
- [ ] Do calendar-date rules use explicit zones and handle DST?
- [ ] Do monthly rules define behavior for end-of-month dates and leap years?
- [ ] Does a single use case use a consistent timestamp when required?
- [ ] Are wall clocks and monotonic clocks used for their proper purposes?
- [ ] Is the production clock wired at the composition root/Spring config?
- [ ] Do tests use `Clock.fixed()` or a controllable clock?
- [ ] Do tests cover immediately before, right at, and immediately after expiration?
- [ ] Do APIs/databases persist timestamps and zones with clear semantics?
- [ ] Does the migration protect expirations already granted to existing customers?

## 17. Conclusion

The time source and expiration calculation rules are two distinct responsibilities. Inject `Clock` at the application boundary, read a consistent reference instant, and pass it into pure policies. Choose time types according to semantics: `Instant` for absolute instants, `LocalDate` and `ZoneId` for calendar dates, `Duration` for exact spans, and `Period` for calendar months/years. Define clearly whether expiration boundaries are inclusive or exclusive, handle DST and end-of-month dates, and test using a fixed clock. This separation makes rules verifiable, time sources replaceable, and system behavior consistent across runtime and test environments.
