# Time Zones and Business Calendars Within Domain Rule Boundaries

A point in time can be stored accurately in a system and still be interpreted incorrectly in the business. For example, a transfer order recorded at 23:30 UTC may belong to the next business day in the bank's timezone; a contract may take effect on April 1 locally; a booking at 02:30 on the day clocks spring forward for Daylight Saving Time may not even exist in that timezone.

In Domain-Driven Design (DDD), time is not merely a technical data type. **Time zones, business dates, cut-off times, holidays, and working calendars can be part of the domain language and policies.** You must distinguish absolute points in time, local dates/times, and the calendar an organization uses to decide business days.

This lesson pairs temporal understanding with placing responsibilities in the domain model. The goal is for the system to store events accurately, compute deadlines properly, process business days correctly, and explain why a transaction belongs to a particular business date.

After this lesson, learners can:

- Distinguish `Instant`, `LocalDate`, `LocalTime`, `LocalDateTime`, `OffsetDateTime`, and `ZonedDateTime`.
- Select time zones based on business context instead of relying on server time zones.
- Understand Daylight Saving Time (DST), local clock gaps, and overlaps.
- Model Business Date, Business Calendar, holidays, and transaction cut-off times.
- Calculate business days, due dates, and next processing times per domain rules.
- Use the Java Time API and `Clock` to write testable temporal logic.
- Persist timestamps, time zones, and historical data in databases with clear semantics.
- Avoid common pitfalls when integrating systems running across multiple time zones.

## 1. Time Has Multiple Meanings in Business

An application typically faces several distinct time-related questions:

- At what absolute point in time did the event occur?
- Which date did the user pick on a local calendar?
- At what hour does a store open in the store's timezone?
- From which date does a contract take effect?
- To which business day is a transaction submitted after cut-off assigned?
- How is a due date handled if it falls on a weekend or holiday?
- Does a daily recurring 09:00 schedule remain at 09:00 when DST changes?

All of these cannot be answered with a single timestamp type. Before choosing a data type, identify **the meaning of time in the business story**.

### Instant: a single point on the timeline

`Instant` represents an absolute point in time, independent of display timezone. Examples include when a payment was confirmed by the system or when a message was recorded.

An `Instant` can be displayed across many different timezones while remaining the exact same point in time.

### Local Date and Local Time: dates or times on a local calendar

`LocalDate` represents only a calendar date, such as a birth date or a policy's effective date. It carries no time of day and does not specify an `Instant`.

`LocalTime` represents only clock time, such as a store opening at 08:30. It has no date or timezone, so it cannot identify an absolute instant.

### LocalDateTime: local date and time without a timezone

`LocalDateTime` represents a date together with clock time, such as `2026-11-18 09:00`. By itself it does not indicate where in the world that moment occurs. To convert it to an `Instant`, a `ZoneId` and DST resolution rules are required.

### ZonedDateTime: local date-time with a timezone

`ZonedDateTime` holds local date-time, timezone, and the offset applied at that moment. It fits when expressing a point in time under specific timezone rules, such as 09:00 in `Europe/Paris`.

### OffsetDateTime: date-time with a UTC offset

`OffsetDateTime` carries an offset like `+07:00` or `-05:00`. An offset tells how far the local clock differs from UTC at that instant, without containing the historical/future rule set of a timezone region. Offset `+07:00` is not semantically equivalent to a `ZoneId` like `Asia/Ho_Chi_Minh`.

## 2. Choosing the Right Time Type in Java

The Java Time API in package `java.time` provides immutable types that are safer than legacy date-time APIs like `java.util.Date` and `Calendar` for most new logic.

| Java Type | Meaning | Usage Example |
|---|---|---|
| `Instant` | Absolute point on the timeline | Payment timestamp, event `occurredAt` |
| `LocalDate` | Calendar date without time | Birth date, effective date, holiday |
| `LocalTime` | Clock time without date | Opening hours, cut-off time |
| `LocalDateTime` | Local date-time without zone | Appointment entered at a venue |
| `OffsetDateTime` | Date-time with UTC offset | API payload with explicit offset |
| `ZonedDateTime` | Date-time under `ZoneId` rules | Scheduled run in a city |
| `Duration` | Time span in seconds/nanoseconds | Timeout, processing duration |
| `Period` | Time span in calendar years/months/days | Contract term in months |
| `ZoneId` | Timezone region identifier | `Asia/Ho_Chi_Minh`, `Europe/London` |
| `ZoneOffset` | Fixed offset relative to UTC | `+07:00` |

Do not use `Duration` and `Period` interchangeably. A calendar day can be 23, 24, or 25 hours long in regions with DST. Adding a `Duration` of 24 hours means adding exactly 24 hours on the timeline; adding a `Period` of one day means moving to the next calendar day.

### Example: one Instant, two displays

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant occurredAt = Instant.parse("2026-11-18T03:00:00Z");

ZonedDateTime inHoChiMinh =
        occurredAt.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));

ZonedDateTime inLondon =
        occurredAt.atZone(ZoneId.of("Europe/London"));

System.out.println(inHoChiMinh);
System.out.println(inLondon);
~~~

Both `ZonedDateTime` values represent the exact same `Instant`. Local date and hour parts may differ. When storing events, usually save `Instant` as the canonical timestamp; when displaying or applying policies, convert to the business-appropriate timezone.

## 3. Time Zones Are Rules, Not Just an Offset Number

### ZoneOffset and ZoneId differ

Offset `+07:00` only states that local time is seven hours ahead of UTC. It does not describe historical or seasonal transitions.

A `ZoneId` like `Asia/Ho_Chi_Minh`, `America/New_York`, or `Europe/Paris` represents a set of timezone rules maintained in the timezone database. A region can change offsets over time due to DST or government policy changes.

Do not store a fixed offset and reuse it for all future dates if the business is tied to a geographic location. Store `ZoneId` when local rules must be applied.

### Time zones must belong to the business context

A single system can have multiple timezones simultaneously:

- Store timezone determines opening hours and business day.
- Bank timezone determines business days and payment cut-off times.
- User timezone determines how personal schedules are displayed.
- Exchange timezone determines trading sessions.
- Contract timezone may be stipulated in contract terms.

Do not use the server's default timezone as the business timezone. A server may run in UTC while branches across countries follow different calendars.

### Example: birth date and registration timestamp

A birth date is usually a `LocalDate`. If a birth date is stored as an `Instant` at UTC and converted to another timezone, the date can shift by a day.

A customer's registration timestamp is an event that occurred at a point in time, so use `Instant`. If you need to know what local time the customer saw when registering, store `ZoneId` or appropriate metadata additionally, rather than replacing `Instant` with a local time string.

## 4. DST: Local Time Gaps and Overlaps

Some regions shift clocks seasonally. When clocks spring forward, certain local times do not exist; when clocks fall back, certain times occur twice.

### Gap: nonexistent local time

Suppose a region jumps from `01:59:59` to `03:00:00`. `LocalDateTime` `02:30` on that date corresponds to no `Instant` in that region.

### Overlap: local time occurring twice

When clocks move back from `03:00` to `02:00`, `02:30` can occur twice, each time with a different offset. A lone `LocalDateTime` does not identify which occurrence was chosen.

~~~mermaid
flowchart TD
    A[Receive LocalDateTime + ZoneId] --> B{Is local time valid?}
    B -->|One offset| C[Convert to one Instant]
    B -->|No offset: DST gap| D[Apply gap policy]
    B -->|Two offsets: overlap| E[Pick earlier/later offset per policy]
    D --> F[Resolved Instant]
    E --> F
~~~

### Java can detect gaps and overlaps

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneRules;
import java.util.List;

ZoneId zone = ZoneId.of("Europe/Paris");
LocalDateTime local = LocalDateTime.of(2026, 10, 25, 2, 30);

ZoneRules rules = zone.getRules();
List<ZoneOffset> offsets = rules.getValidOffsets(local);

if (offsets.isEmpty()) {
    // Gap: local time does not exist.
    throw new IllegalArgumentException("Local time falls in a DST gap");
}

if (offsets.size() == 1) {
    // Valid time, only one offset.
    var resolved = local.atOffset(offsets.get(0)).toInstant();
} else {
    // Overlap: two valid offsets exist, an explicit policy is needed.
    ZoneOffset chosen = offsets.get(0);
    var resolved = local.atOffset(chosen).toInstant();
}
~~~

Choosing `offsets.get(0)` in the example only illustrates the technical operation. The actual rule must be decided by the business: pick the first occurrence, the second occurrence, ask the user to choose, or reject ambiguous times.

### Do not let the library decide on behalf of the business

`ZonedDateTime` has default methods for resolving gaps/overlaps. While convenient for many cases, if the timestamp pertains to financial transactions, flight schedules, or market sessions, specify an explicit policy and test DST transition dates.

Examples:

- A recurring 09:00 meeting in New York usually stays at 09:00 local time year-round, even though the corresponding `Instant` shifts.
- A task running 24 hours after an earlier instant usually adds a `Duration` of 24 hours.
- A filing deadline "through the end of 31/3 at a location" is usually a deadline based on `LocalDate` and that location's timezone, not adding 24 hours from an arbitrary `Instant`.

## 5. Business Calendar as a Domain Concept

The Gregorian calendar gives day, month, and year. Yet many organizations follow their own working calendars:

- Bank business days.
- National or regional public holidays.
- Stock exchange trading calendars.
- Support center operating schedules.
- Factory shift schedules.
- Provider payment settlement calendars.

A `BusinessCalendar` defines which dates count as business days, holidays, special days, and how to adjust when a deadline falls on a non-working day.

A `BusinessCalendar` may include:

- Applicable `ZoneId`.
- Standard working weekdays.
- Fixed holiday list.
- Substitute holidays or annual ad-hoc holidays.
- Special working days or early-close days.
- Opening/closing hours and transaction cut-off times.
- Due-date adjustment conventions.
- Calendar versions or effective periods.

### A calendar differs from a holiday list

Storing only a holiday table is insufficient to represent a business calendar. A date might not be an official holiday yet a branch closes for maintenance; a Saturday might be a working day in one industry; a trading session might close early before a holiday.

A calendar must describe operational policies, not just a set of excluded dates.

### A calendar can be a separate Domain Service or Aggregate

If a calendar has rich rules, versions, approval permissions, and its own lifecycle, `BusinessCalendar` can be modeled as an aggregate or a domain service backed by managed calendar data. If it is simply a configured holiday set, a value object or policy may suffice.

Do not embed every country's holiday list inside the `Order` entity. `Order` can reference a `CalendarId` or receive calculated business-day results from an appropriate domain service.

## 6. Business Date: Business Dates Can Differ from Server Calendar Dates

A business date is the date an organization uses to classify and process transactions. It is typically derived from an `Instant` combined with a timezone and cut-off time.

For example, a bank has a transaction cut-off at 17:00 local time:

- Transactions arriving at 16:59 are assigned to today's business date.
- Transactions arriving at 17:05 are assigned to the next business day's business date.
- If the next day is a weekend/holiday, it rolls forward to the following business day.

A Business Date does not necessarily equal `LocalDate` of the current wall time. It is the output of a domain policy.

### Modeling cut-off times

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public record BusinessDayPolicy(
        ZoneId zone,
        LocalTime cutOff
) {
    public LocalDate businessDateAt(Instant instant) {
        ZonedDateTime local = instant.atZone(zone);
        LocalDate date = local.toLocalDate();

        if (!local.toLocalTime().isBefore(cutOff)) {
            return date.plusDays(1);
        }
        return date;
    }
}
~~~

This is a simple example without weekend or holiday adjustments yet. In a real system, the candidate date must pass through `BusinessCalendar` to find an actual working day. Policy must also clarify which day a transaction arriving exactly at cut-off belongs to; the example above assigns times at or after cut-off to the next day.

### Do not enforce one business date across every context

Order Context may use the order placement date in the store's timezone. Payment Context may use the accounting settlement date per the bank calendar. Reporting Context may use the report closing date. The exact same `Instant` can be classified into different Business Dates according to each context's policy.

## 7. Calculating Business Days and Due Dates

### Calendar days and business days differ

Adding 5 calendar days and adding 5 business days yield different results whenever the span includes weekends or holidays.

For example, if a request is received on Thursday with a 2-business-day SLA, completion falls on Monday if Saturday and Sunday are non-working days. If Friday is a holiday, the outcome shifts even later.

### BusinessCalendar with working days

~~~java
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.util.Set;

public final class BusinessCalendar {
    private final Set<LocalDate> holidays;

    public BusinessCalendar(Set<LocalDate> holidays) {
        this.holidays = Set.copyOf(holidays);
    }

    public boolean isBusinessDay(LocalDate date) {
        DayOfWeek day = date.getDayOfWeek();
        boolean weekend = day == DayOfWeek.SATURDAY
                || day == DayOfWeek.SUNDAY;

        return !weekend && !holidays.contains(date);
    }

    public LocalDate nextBusinessDay(LocalDate date) {
        LocalDate candidate = date;
        do {
            candidate = candidate.plusDays(1);
        } while (!isBusinessDay(candidate));
        return candidate;
    }

    public LocalDate addBusinessDays(LocalDate start, int days) {
        if (days < 0) {
            throw new IllegalArgumentException("days must be non-negative");
        }

        LocalDate result = start;
        for (int i = 0; i < days; i++) {
            result = nextBusinessDay(result);
        }
        return result;
    }
}
~~~

This example assumes a Monday-to-Friday workweek and preloaded holidays. It does not yet handle shift schedules, early-close days, or multiple regions. Whether the start date counts as day one must also be clearly defined in the business contract.

### Due date adjustment conventions

A payment whose due date falls on a weekend can be adjusted using one of the following conventions:

- **Following**: roll forward to the next business day.
- **Modified Following**: roll forward to the next business day, unless that crosses into a new month, in which case roll back to the preceding business day.
- **Preceding**: roll back to the preceding business day.
- **Unadjusted**: keep the calendar date unchanged, even if it is a holiday.

These conventions are common in finance and contracts. Picking a convention is a business/legal decision, not something to hard-code by developer preference.

~~~java
public enum BusinessDayConvention {
    FOLLOWING,
    MODIFIED_FOLLOWING,
    PRECEDING,
    UNADJUSTED
}
~~~

A date-adjustment service must accept an explicit `BusinessCalendar` and convention. When adjusting dates, retain both the unadjusted date and adjusted date if the decision needs to be explained.

## 8. Cut-Offs, Sessions, and Opening Hours

Some business domains need not only business days, but also times within the day:

- A store accepts orders until 21:00.
- A bank accepts transfer instructions until 17:00.
- A stock exchange has a morning session, afternoon session, and break.
- A support center operates from 08:00 to 18:00.
- Batch processing runs after end-of-day close.

A schedule model may need:

- Start and end `LocalTime`.
- `ZoneId`.
- Intraday breaks.
- Midnight-crossing rules.
- Special-day exceptions.
- Per-transaction-type cut-offs.

For instance, a store opens from 22:00 until 02:00 the next morning. This time window crosses a calendar date boundary. A representation having only `startTime` and `endTime` without defining what `endTime < startTime` means will easily cause bugs.

Model an `OpeningInterval` or `TradingSession` with explicit semantics. When checking whether an `Instant` falls within opening hours, convert the `Instant` to the location's `ZoneId` first and then apply the local schedule.

## 9. Java Time API: Use Clock Instead of Direct System Clock Calls

If domain logic calls `Instant.now()` or `LocalDate.now()` directly, tests depend on the real clock and execution time. Instead, the application layer should supply a `Clock` or timestamp to the use case.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

public final class SubscriptionService {
    private final Clock clock;
    private final ZoneId businessZone;

    public SubscriptionService(Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    public Instant registeredAt() {
        return clock.instant();
    }

    public LocalDate registrationBusinessDate() {
        return LocalDate.now(clock.withZone(businessZone));
    }
}
~~~

In production, configure `Clock.systemUTC()` and the specific business `ZoneId`. In tests, use `Clock.fixed()`:

~~~java
Clock fixed = Clock.fixed(
        Instant.parse("2026-11-18T03:00:00Z"),
        ZoneId.of("UTC")
);

SubscriptionService service =
        new SubscriptionService(fixed, ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

Tests always see the exact same `Instant` and Business Date regardless of when the test runs.

### Passing timestamps into domain behavior

For behavior needing a timestamp, pass `Instant` in:

~~~java
public void activate(Instant activatedAt) {
    if (status != SubscriptionStatus.PENDING) {
        throw new IllegalStateException("Subscription cannot be activated");
    }

    this.status = SubscriptionStatus.ACTIVE;
    this.activatedAt = Objects.requireNonNull(activatedAt);
}
~~~

The Application Service obtains the timestamp from `Clock` and invokes the aggregate. The aggregate does not depend on a global clock. This keeps logic testable and makes clear which point in time serves as the business basis.

## 10. Recurring Schedules and Periodic Jobs

A schedule running "every day at 09:00 in Tokyo" should not be stored simply as an `Instant` plus 24 hours. When DST changes in certain regions, adding 24 hours shifts local time to 08:00 or 10:00.

For recurring schedules in local time, store:

- Desired `LocalTime`.
- `ZoneId`.
- Recurrence rule (daily, business days, day of week).
- Gap/overlap resolution policy.
- Effective start and end dates.
- Calendar ID if running only on business days.

Example configuration:

~~~json
{
  "scheduleId": "daily-report",
  "localTime": "09:00",
  "zoneId": "Asia/Tokyo",
  "frequency": "BUSINESS_DAILY",
  "calendarId": "TOKYO_OFFICE",
  "gapPolicy": "NEXT_VALID_TIME",
  "overlapPolicy": "EARLIER_OFFSET"
}
~~~

A scheduler can compute the next `Instant` from this configuration. Once calculated, persist the scheduled run instant and a lock/idempotency key to avoid double execution when multiple workers process jobs.

For a task meaning "after exactly 24 hours", semantics differ: take current `Instant` plus `Duration.ofHours(24)`. Do not confuse local-time schedules with elapsed durations.

## 11. Holidays and Versioned Calendars

Holiday calendars can change due to government, organizational, or operational decisions. A holiday may be announced late, swap with a working day, or apply to a specific region only.

If a calendar is updated, you must know which calendar version old transactions used when calculating due dates. Recalculating from the latest holiday list can silently alter historical outcomes without a trace.

You can store:

- `CalendarId`.
- `CalendarVersion` or effective period.
- Calculated business date.
- Applied convention.
- Original date and adjusted date.
- Calculation timestamp and rule source.

For instance, a payment due date was calculated using the 2026 bank calendar version. When the 2027 calendar updates, already finalized transactions should not automatically change their due dates unless the contract specifies recalculation.

Calendars can be managed by a dedicated context. Consumers receive a copy of the calendar version or call a date calculation service. Either way, define who owns the calendar and how updates are communicated.

## 12. Persisting Time in Databases

### Distinguishing timestamps with and without time zones

In SQL, database engines assign different semantics to timestamp types. In PostgreSQL:

- `TIMESTAMP WITHOUT TIME ZONE` stores local date-time without carrying a zone or offset.
- `TIMESTAMP WITH TIME ZONE` (`timestamptz`) represents an `Instant`; PostgreSQL normalizes the point in time and displays it in the session timezone when queried.

The name `timestamptz` does not mean PostgreSQL retains the original `ZoneId` such as `Europe/Paris`. If the business timezone used must be preserved, store `ZoneId` separately.

Example:

~~~sql
CREATE TABLE payment (
    payment_id UUID PRIMARY KEY,
    captured_at TIMESTAMP WITH TIME ZONE NOT NULL,
    business_date DATE NOT NULL,
    business_zone_id VARCHAR(64) NOT NULL,
    calendar_id VARCHAR(64),
    calendar_version VARCHAR(32)
);
~~~

`captured_at` is the absolute instant. `business_date` is the date calculated per business rules. `business_zone_id` and `calendar_version` help explain how it was classified.

### Storing calendar dates as DATE

Birth dates, holidays, calendar effective dates, or due dates should typically be stored as `DATE`. Do not convert them into midnight UTC merely to standardize on a timestamp type.

### Storing LocalDateTime when unresolved local time is genuinely needed

A user-selected appointment may need to store `LocalDateTime` and `ZoneId` before resolving to an `Instant`, especially if the user could pick a time falling inside a DST gap/overlap. Once confirmed, `LocalDateTime`, `ZoneId`, chosen offset, and `Instant` can all be stored to faithfully reproduce the decision.

### Do not store ZoneId as an offset if regional rules are needed

Storing `+07:00` does not replace `Asia/Ho_Chi_Minh`. Even for regions without DST today, future policies can change. Whenever business rules tie to a location, store `ZoneId`.

## 13. Querying by Local Date Should Use Half-Open Intervals

A common mistake is querying events within a day using a timestamp condition ending at `23:59:59.999`. That depends on timestamp precision and can miss data at sub-millisecond fractions of a second.

Instead, convert the local date into a half-open `Instant` interval:

**[startInclusive, endExclusive)**

~~~java
LocalDate businessDate = LocalDate.of(2026, 11, 18);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant startInclusive = businessDate.atStartOfDay(zone).toInstant();
Instant endExclusive = businessDate.plusDays(1)
        .atStartOfDay(zone)
        .toInstant();
~~~

SQL:

~~~sql
SELECT *
FROM payment
WHERE captured_at >= :start_inclusive
  AND captured_at < :end_exclusive;
~~~

A half-open interval captures every instant of the day and prevents overlap between two consecutive days. Use `atStartOfDay(zone)` to obtain the start of the day per zone rules; never blindly add 24 hours because local days may not be 24 hours long in DST regions.

If a business day uses a 17:00 cut-off instead of midnight, compute the boundaries via `BusinessDayPolicy` rather than `atStartOfDay`.

## 14. Calendars and Time Zones in DDD Architecture

### Value Objects for Zones and Points in Time

You can create domain types like `BusinessZone`, `BusinessDate`, `CutOffTime`, or `CalendarId` to express clearer semantics than raw Java types.

Example:

~~~java
public record BusinessZone(ZoneId value) {
    public BusinessZone {
        Objects.requireNonNull(value, "value");
    }
}

public record BusinessDate(LocalDate value) {
    public BusinessDate {
        Objects.requireNonNull(value, "value");
    }
}
~~~

These wrappers are useful when they carry custom validation or semantics. There is no need to create a new wrapper class for every Java type if it adds no meaning.

### BusinessCalendar as a domain policy

`BusinessCalendar` can be a domain service when resolving a business day requires combining:

- `ZoneId`.
- Weekend pattern.
- Holiday set.
- Exceptional working days.
- Business-day convention.
- Calendar version.

If calendars are authored, approved, and published by version, a dedicated aggregate may be needed. If they are simply reference data updated from an external source, the context owning the calendar can publish a Published Language or integration events to consumers.

### Do not put global calendars inside one aggregate

An Order in Vietnam, a banking transaction in London, and a trading schedule in New York can use different calendars. Never embed a global holiday list inside the `Order` aggregate. Store a `CalendarId` or the resolved decision outcome if the business requires keeping a snapshot.

### Domain Events must record meaningful time

An event can contain:

~~~java
public record PaymentCaptured(
        UUID paymentId,
        Instant occurredAt,
        LocalDate businessDate,
        ZoneId businessZone,
        String calendarVersion
) implements DomainEvent {
}
~~~

Not every event needs all four fields. Yet for transactions with accounting dates, business dates, or deadlines, recording the Business Date and applied rule helps explain outcomes later.

## 15. End-to-End Example: Calculating Payment Processing Date

Suppose Payment Context receives a transfer order. The bank processes Monday through Friday, with a 17:00 cut-off in `Asia/Ho_Chi_Minh`. If an order arrives at or after cut-off, or on a non-working day, it rolls to the next business day.

### Business policy

1. Convert the receipt `Instant` to local date-time using the bank's `ZoneId`.
2. If local time is before cut-off and that date is a business day, use that date.
3. If at or after cut-off, advance to the next calendar day.
4. Advance to the next business day per `BusinessCalendar`.
5. Store `receivedAt`, `businessDate`, `zoneId`, `calendarId`, and `calendarVersion` alongside the decision.

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public final class PaymentBusinessDatePolicy {
    private final ZoneId zone;
    private final LocalTime cutOff;
    private final BusinessCalendar calendar;

    public PaymentBusinessDatePolicy(
            ZoneId zone,
            LocalTime cutOff,
            BusinessCalendar calendar
    ) {
        this.zone = zone;
        this.cutOff = cutOff;
        this.calendar = calendar;
    }

    public LocalDate determineBusinessDate(Instant receivedAt) {
        ZonedDateTime local = receivedAt.atZone(zone);
        LocalDate candidate = local.toLocalDate();

        if (!local.toLocalTime().isBefore(cutOff)) {
            candidate = candidate.plusDays(1);
        }

        while (!calendar.isBusinessDay(candidate)) {
            candidate = candidate.plusDays(1);
        }

        return candidate;
    }
}
~~~

The example uses an inclusive cut-off convention: exactly 17:00 shifts to the next day. If the bank defines exactly 17:00 as still belonging to today, change the check to `isAfter(cutOff)`. This detail must be confirmed with the business.

### Store the outcome, not just the inputs

If you store only `receivedAt` and recompute `businessDate` on display using the latest calendar, a holiday update could alter historical results. Whenever `businessDate` is an accepted outcome of a transaction, store it along with the applied rule/version metadata.

If policy permits recalculation, emit an adjustment event or store a new decision linked to the old one. Never silently overwrite historical outcomes.

## 16. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using `LocalDateTime` to store a global event | Cannot resolve an `Instant` | Use `Instant` or `OffsetDateTime` with offset |
| Using server timezone as business timezone | Results vary when deployed in different regions | Specify `ZoneId` per context/location |
| Storing fixed offset instead of `ZoneId` | Cannot apply DST or timezone rule updates | Store `ZoneId` when business rules bind to a region |
| Using `Instant` for birth dates/holidays | Date can shift when displayed in another zone | Use `LocalDate` |
| Adding 24 hours to get the next day | Incorrect around DST transitions | Use `LocalDate`/`Period` and `ZoneId` |
| Adding a 1-day `Period` for a 24-hour timeout | Actual elapsed time may differ from 24 hours | Use `Duration` for elapsed time |
| Ignoring DST gaps/overlaps | Schedules run wrong or times become ambiguous | Specify gap/overlap policies |
| Using current holidays to recalculate old transactions | Historical results change unintentionally | Store Business Date and Calendar Version |
| Assuming Saturday/Sunday are always non-working | Wrong for industry-specific or local calendars | Let `BusinessCalendar` decide |
| Using `updated_at` as business timestamp | Does not reflect effective date or occurrence time | Store each temporal semantics separately |
| Querying days using `23:59:59.999` | Misses data due to precision | Use `[start, end)` intervals |
| Calling `Instant.now()` throughout the domain | Tests depend on real clock, hard to reproduce | Inject `Clock` or pass timestamps |
| Storing recurring schedules as `Instant` + 24h | Local execution time shifts seasonally | Store `LocalTime` + `ZoneId` + recurrence policy |
| Not recording cut-off rules | Cannot explain how business date was determined | Store policy/calendar version and outcome |

## 17. Workflow for Designing Time and Business Calendars

When a use case has temporal requirements, follow these steps:

1. **Identify the question:** do we need an `Instant`, local date, local time, or business date?
2. **Identify ownership:** which context owns the timezone, working calendar, cut-off time, or deadline policy?
3. **Choose data types:** `Instant`, `LocalDate`, `LocalTime`, `LocalDateTime`, `ZonedDateTime`, or dedicated domain types.
4. **Select `ZoneId`:** derive from location, organization, market, or contract terms; never implicitly from the server.
5. **Define DST policy:** how to handle gaps/overlaps if local times are ambiguous.
6. **Define `BusinessCalendar`:** working week, holidays, special days, and calendar versioning.
7. **Define conventions:** inclusive/exclusive cut-offs, following/preceding, how day-one counting works.
8. **Determine snapshots:** must the business date outcome be persisted alongside the transaction?
9. **Design persistence/queries:** store `Instant` and appropriate `ZoneId`; query dates using half-open intervals.
10. **Test boundaries:** DST, weekends, holidays, cut-offs, leap years, month ends, and timezone rule changes.

## 18. Review Checklist

- [ ] Are absolute instants distinguished from local dates/times?
- [ ] Is `Instant` used for event timestamps or absolute points in time?
- [ ] Is `LocalDate` used for calendar dates without time of day?
- [ ] Is `LocalTime` used for clock times not bound to a date?
- [ ] Is `LocalDateTime` used only when semantics are genuinely local date-time?
- [ ] Is `ZoneId` used for regional rules instead of storing only an offset?
- [ ] Does the timezone belong to the business context/location rather than the server?
- [ ] Do DST gaps and overlaps have explicit policies?
- [ ] Does `BusinessCalendar` define working days and holidays?
- [ ] Are cut-off and due-date adjustment conventions confirmed?
- [ ] Are calendars versioned/effective-dated when historical outcomes must be reproduced?
- [ ] Is `Clock` used for reproducible time testing?
- [ ] Is `Duration` distinguished from `Period`?
- [ ] Is Business Date persisted when it is a finalized business outcome?
- [ ] Do daily queries use half-open intervals in the target `ZoneId`?
- [ ] Are tests written for DST, holidays, weekends, cut-offs, and month/year boundaries?
- [ ] Are calendar and timezone data updated, monitored, and clearly owned?

## Conclusion

Time in DDD must be modeled according to the meaning the business uses. `Instant` represents absolute points in time; `LocalDate` and `LocalTime` represent local calendar dates and clock times; `ZoneId` supplies regional rules; `BusinessCalendar` and cut-off times determine working days or business dates. DST, holidays, and versioned calendars can alter calculation outcomes, so server timezones or library defaults should never dictate policy. By choosing the right temporal types, recording applied rules, and testing calendar boundaries, a system can handle deadlines, transactions, and operational schedules consistently across geographic regions.
