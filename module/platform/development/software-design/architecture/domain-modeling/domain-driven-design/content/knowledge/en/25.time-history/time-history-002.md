# Modeling Time Intervals and Closed or Open Boundary Rules

In domain modeling, time is often not just a single timestamp. Many business concepts exist over an interval: item hold durations, contract validity periods, billing cycles, booking time slots, warranty periods, or the period during which a policy applies. To represent these concepts accurately, you must clearly define the start point, the end point, and whether those two endpoints belong to the interval.

A time interval can be closed at an endpoint, open at an endpoint, or a combination of both. For example, `[09:00, 10:00)` includes 09:00 but excludes 10:00. This half-open convention is often convenient for consecutive intervals: the first interval ends right as the next interval begins without double-counting any instant.

In Domain-Driven Design (DDD), the representation of a time interval should be encapsulated in a Value Object with clear semantics, invariant protection, and operations such as containment, intersection, adjacency, and duration calculation. This lesson covers boundary types, choosing conventions, using Java Time, storing and querying intervals, and common pitfalls when dealing with calendars, time zones, and historical data.

## 1. A Time Interval Is a Domain Concept

A time interval describes a set of instants or dates lying between two endpoints according to a defined rule. It typically has:

- **Start:** the starting instant or date.
- **End:** the ending instant or date.
- **Boundary semantics:** whether each endpoint is included or excluded.
- **Temporal domain:** whether the values are calendar dates, absolute instants, or local times.
- **Business meaning:** whether the interval represents validity, a duration limit, an appointment slot, or another period.

Examples:

- A contract is effective from 01/01 through the end of 31/12.
- A room is booked from 14:00 to 15:00.
- A reservation is valid for 15 minutes from the time of creation.
- A promotional price applies during a defined period.
- An employee belongs to a department during the period from date A to date B.

Do not simply store two timestamps and leave each place to guess how to interpret them. The exact same pair of `start` and `end` values can represent different sets of time depending on open/closed boundaries.

## 2. Closed and Open Boundaries

Mathematical notation helps express clearly whether endpoints are included or excluded.

| Interval Type | Notation | Meaning |
|---|---|---|
| Closed on both ends | `[a, b]` | Includes both `a` and `b` |
| Open on both ends | `(a, b)` | Excludes both `a` and `b` |
| Left-closed, right-open | `[a, b)` | Includes `a`, excludes `b` |
| Left-open, right-closed | `(a, b]` | Excludes `a`, includes `b` |

Example with the interval `[09:00, 10:00)`:

- 09:00 is in the interval.
- 09:30 is in the interval.
- 10:00 is not in the interval.
- 10:00 can belong to the next interval `[10:00, 11:00)`.

A closed endpoint is commonly called inclusive; an open endpoint is called exclusive. When naming properties or methods in code/APIs, make the semantics explicit such as `startInclusive`, `endExclusive`, `contains`, instead of using ambiguous names like `from` and `to` when readers do not know the convention.

### 2.1. Why must boundaries be clearly defined?

If a contract ends at 00:00 on 01/07, the phrase "effective until 30/06" can correspond to an exclusive end instant of 00:00 on 01/07. If the end is interpreted as inclusive, the exact same timestamp value may be interpreted differently.

Boundary mismatches can cause:

- Overcharging or undercharging by one day.
- Two appointments occupying the same instant.
- A reservation expiring earlier or later than policy dictates.
- Two policy versions being simultaneously effective at a given instant.
- Missing or double-counting transactions right at a period transition.

Therefore, boundary rules are part of the business language and data contract, not merely a code detail.

## 3. The Half-Open Convention `[start, end)`

Left-closed, right-open intervals are usually a helpful default for continuous time data and consecutive periods.

An interval `[start, end)` has the following properties:

- `start` is included.
- `end` is excluded.
- The duration is `end - start`.
- Two intervals `[a, b)` and `[b, c)` do not intersect.
- The union of two adjacent intervals is `[a, c)`.
- An instant right at `b` belongs to the second interval, not the first.

Example:

```text
[09:00, 10:00)  [10:00, 11:00)
|--------------)|--------------)
09:00          10:00          11:00
```

There is no gap between the two segments and no instant counted twice. This is why the half-open convention is widely used for time slots, reporting periods, and effective periods.

### 3.1. Checking containment

With `[start, end)`, an instant `t` belongs to the interval when:

\[
start \leq t < end
\]

If both ends are closed, the condition is `start <= t && t <= end`. If both ends are open, the condition is `start < t && t < end`. Do not use the same `contains` method across multiple conventions without storing or knowing the boundary type explicitly.

### 3.2. Do not "subtract the smallest unit" to create a closed boundary

An error-prone approach is turning `[start, end]` into `[start, end + 1 millisecond)` or subtracting one nanosecond from the end. This depends on system, data type, and database precision. It can fail when timestamp precisions differ or when the time domain has no shared smallest unit.

Represent boundary rules directly. If the business says "through the end of 30/06", for calendar dates this can be converted to an interval from the start of 30/06 to the start of 01/07 in the business timezone, using an exclusive end.

## 4. Choosing the Temporal Type Matching the Meaning

Java provides several temporal types. Do not use `java.util.Date`, `LocalDateTime`, or epoch milliseconds for every situation.

| Java Type | Representation | When to Use |
|---|---|---|
| `Instant` | A point on the UTC timeline | Event timestamps, commit times, absolute deadlines |
| `LocalDate` | Calendar date without time/timezone | Birth dates, calendar effective dates, daily periods |
| `LocalTime` | Time of day without date/timezone | Opening hours, recurring daily shift start times |
| `LocalDateTime` | Local date and time without a zone | Local calendar values that must be interpreted alongside a `ZoneId` elsewhere |
| `ZonedDateTime` | Date and time with a timezone | Local calendar rules tied to a geographic region |
| `OffsetDateTime` | Date and time with a UTC offset | Exchanging timestamps with an offset in APIs |
| `Duration` | Length of time in seconds/nanoseconds | Timeouts, 15-minute holds, exact durations |
| `Period` | Time span in calendar years/months/days | One-month contract, one-year calendar warranty |

`Instant` fits an absolute point in time. `LocalDate` fits a calendar date. `LocalDateTime` cannot identify a unique instant by itself without a timezone or offset.

### 4.1. A calendar day differs from 24 hours

"One day" on a calendar does not always equal 24 hours. When transitioning into or out of Daylight Saving Time (DST), a local day can be 23 or 25 hours long. Thus:

- "Hold item for 24 hours" is typically `Duration.ofHours(24)` on the timeline.
- "Hold until the same time tomorrow in local time" is a calendar calculation using `ZonedDateTime` and `ZoneId`.
- "Effective through the end of 30/06" is a calendar date rule, requiring boundary conversion using a specific timezone.

Do not arbitrarily substitute `Period.ofDays(1)` for `Duration.ofHours(24)`; they express different meanings.

## 5. Designing Value Objects for Time Intervals

In DDD, a time interval is usually well suited as a Value Object because it is defined by its endpoints and boundary rules, without needing its own identity. You can name it by domain meaning such as `ValidityPeriod`, `ReservationWindow`, `BookingInterval`, or `EmploymentPeriod` rather than always using the generic technical name `DateRange`.

A good Value Object should:

- Be immutable after creation.
- Enforce ordering invariants on both endpoints.
- State the boundary types clearly.
- Provide operations with consistent semantics.
- Use the proper temporal type.
- Never guess timezones or precision on its own.

### 5.1. Example of a half-open `InstantRange` in Java

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public record InstantRange(Instant startInclusive, Instant endExclusive) {
    public InstantRange {
        Objects.requireNonNull(startInclusive, "startInclusive");
        Objects.requireNonNull(endExclusive, "endExclusive");

        if (endExclusive.isBefore(startInclusive)) {
            throw new IllegalArgumentException("End must not be before start");
        }
    }

    public boolean contains(Instant instant) {
        Objects.requireNonNull(instant, "instant");
        return !instant.isBefore(startInclusive)
                && instant.isBefore(endExclusive);
    }

    public boolean isEmpty() {
        return startInclusive.equals(endExclusive);
    }

    public Duration duration() {
        return Duration.between(startInclusive, endExclusive);
    }

    public boolean overlaps(InstantRange other) {
        Objects.requireNonNull(other, "other");
        return startInclusive.isBefore(other.endExclusive)
                && other.startInclusive.isBefore(endExclusive);
    }
}
```

This example allows an empty interval when `startInclusive == endExclusive`, while disallowing `end` before `start`. An empty interval contains no instant and has zero duration. If a business domain such as reservations or bookings requires intervals to have positive length, tighten the invariant to `endExclusive.isAfter(startInclusive)` or use a dedicated factory/Value Object.

### 5.2. Why disallow mutating start/end?

An immutable Value Object ensures both endpoints are always validated together. If `start` is changed without updating `end`, an out-of-order interval or invalid duration can be created. When a change is needed, construct a new `InstantRange` and replace the value on the owning Entity/Aggregate.

## 6. Overlap, Adjacency, and Intersection of Two Intervals

Given two half-open intervals:

\[
A = [a_s, a_e), \quad B = [b_s, b_e)
\]

They overlap when:

\[
a_s < b_e \quad \land \quad b_s < a_e
\]

The condition uses strict inequality (`<`) because the end boundary is excluded. If `a_e == b_s`, the two intervals are adjacent but do not overlap.

### 6.1. Examples

| Interval A | Interval B | Result |
|---|---|---|
| `[09:00, 10:00)` | `[09:30, 10:30)` | Overlapping |
| `[09:00, 10:00)` | `[10:00, 11:00)` | Adjacent, non-overlapping |
| `[09:00, 10:00)` | `[10:01, 11:00)` | Disjoint, with a gap |
| `[09:00, 10:00)` | `[08:00, 09:00)` | Adjacent on the left, non-overlapping |
| `[09:00, 10:00)` | `[09:00, 10:00)` | Identical, overlapping |

### 6.2. Computing the intersection

The intersection of two half-open intervals has:

\[
start = \max(a_s, b_s), \quad end = \min(a_e, b_e)
\]

If `start < end`, the intersection is `[start, end)`. If `start == end`, the intersection is empty. If `start > end`, the two intervals do not intersect.

```java
public java.util.Optional<InstantRange> intersection(InstantRange other) {
    Instant start = startInclusive.isAfter(other.startInclusive)
            ? startInclusive : other.startInclusive;
    Instant end = endExclusive.isBefore(other.endExclusive)
            ? endExclusive : other.endExclusive;

    if (!start.isBefore(end)) {
        return java.util.Optional.empty();
    }
    return java.util.Optional.of(new InstantRange(start, end));
}
```

With half-open intervals, two segments touching at a single endpoint share no common instant. Therefore, the method returns `Optional.empty()` when `start >= end`; an intersection interval is only created when it has positive length.

### 6.3. Checking adjacency

Two half-open intervals are adjacent if:

\[
a_e = b_s \quad \lor \quad b_e = a_s
\]

Adjacency does not mean overlapping. This matters when merging consecutive work shifts or continuous policy versions.

## 7. Boundary Rules for Calendar Dates

For daily periods, the half-open convention is also very useful. A period "from 01/01 through the end of 31/01" can be represented by:

\[
[2026\text{-}01\text{-}01,\ 2026\text{-}02\text{-}01)
\]

on the `LocalDate` domain.

Java example:

```java
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(LocalDate startInclusive, LocalDate endExclusive) {
    public DateRange {
        Objects.requireNonNull(startInclusive, "startInclusive");
        Objects.requireNonNull(endExclusive, "endExclusive");
        if (endExclusive.isBefore(startInclusive)) {
            throw new IllegalArgumentException("Invalid date range");
        }
    }

    public boolean contains(LocalDate date) {
        return !date.isBefore(startInclusive) && date.isBefore(endExclusive);
    }
}
```

If an API accepts an end date meaning "inclusive of the last day", the application boundary can convert it via `endDate.plusDays(1)` to produce `endExclusive`, provided it is made clear that these are calendar dates and data type bounds are checked. Do not apply adding-one-day logic to timestamps or deadlines measured in hours.

### 7.1. Example of computing the final date

A user selects from June 1 through the end of June 30. Internally, the date range can be `[2026-06-01, 2026-07-01)`. The date matching condition is:

\[
2026\text{-}06\text{-}01 \leq date < 2026\text{-}07\text{-}01
\]

There is no need to simulate the end of the day as `23:59:59.999999999`. That approach depends on timestamp precision and easily misses higher-precision data.

## 8. Local Date-Times and Time Zones

A time slot like "from 09:00 to 17:00 in Ho Chi Minh City" must be paired with a date and timezone if you want to convert it into absolute instants. `LocalTime` alone is not enough to identify an interval on the timeline.

Example converting local date-times to `Instant`:

```java
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate date = LocalDate.of(2026, 6, 30);

ZonedDateTime localStart = date.atTime(LocalTime.of(9, 0)).atZone(zone);
ZonedDateTime localEnd = date.atTime(LocalTime.of(17, 0)).atZone(zone);

InstantRange range = new InstantRange(
        localStart.toInstant(),
        localEnd.toInstant()
);
```

Here `ZoneId` clarifies how the local time is interpreted. When using a region with DST, a `LocalDateTime` can fall into a nonexistent hour or an hour that appears twice. The API must define how to handle gaps/overlaps: reject, pick the earlier/later offset, or apply a specific calendar policy.

### 8.1. Do not hard-code offsets instead of ZoneId

`+07:00` is only a fixed offset. `Asia/Ho_Chi_Minh` is a timezone region with historical rules that can change by law. For location-bound schedules, store `ZoneId` whenever local rules may need to be re-evaluated in the future.

### 8.2. Store both calendar intent and resolved instant when needed

A future appointment "09:00 local time on day X" may need to store `LocalDate`, `LocalTime`, and `ZoneId`, because timezone laws could change before the appointment date. A transaction that has already occurred needs to store `Instant` to preserve the absolute point in time. These two kinds of information serve different purposes.

## 9. Unbounded Intervals on One Side

Some concepts may not have a defined end point:

- A price rate effective from a start date until superseded.
- An employment relationship effective from the hire date with no end date yet.
- An active policy with no expiration date yet.

An unbounded endpoint can be represented using `Optional<Instant>` or an explicit type like `Bound`/`Unbounded`. Do not use a fake timestamp like `9999-12-31` if it has no business meaning and can cause errors during calculations.

Example:

```java
public record EffectivePeriod(
        java.time.Instant startInclusive,
        java.util.Optional<java.time.Instant> endExclusive
) {
    public EffectivePeriod {
        java.util.Objects.requireNonNull(startInclusive);
        java.util.Objects.requireNonNull(endExclusive);
        endExclusive.ifPresent(end -> {
            if (end.isBefore(startInclusive)) {
                throw new IllegalArgumentException("End before start");
            }
        });
    }

    public boolean contains(java.time.Instant instant) {
        return !instant.isBefore(startInclusive)
                && endExclusive.map(instant::isBefore).orElse(true);
    }
}
```

If the business also allows an unbounded start (effective indefinitely into the past), model it explicitly. Avoid arbitrary `null` values because they do not show which endpoint is unbounded or how comparisons should behave.

## 10. Empty Intervals and Invalid Intervals

These two concepts must be distinguished:

- **Empty interval:** equal endpoints under the half-open convention `[a, a)`, containing no instant and having zero length.
- **Invalid interval:** `end` precedes `start`, violating the ordering invariant.

Some domains allow empty intervals to represent intersection results or empty query ranges. Other domains require a reservation, work shift, or contract term to have positive duration. There is no single rule for every kind of interval.

Choose based on semantics:

- `SearchWindow` may allow empty intervals.
- `BookingPeriod` typically requires positive duration.
- `ValidityPeriod` may allow `end` equal to `start` if the business defines that as a non-effective version, or may reject it.

Do not share one generic Value Object if different interval types have significantly different invariants. You can use an underlying primitive interval while exposing specifically named domain types.

## 11. Calculating Duration: Duration vs. Period

For two `Instant` values, `Duration.between(start, end)` computes the exact elapsed time on the timeline. For two `LocalDate` values, `Period.between(start, end)` expresses the difference in calendar years/months/days.

Example:

```java
Duration elapsed = Duration.between(startInstant, endInstant);
Period calendarDifference = Period.between(startDate, endDate);
```

Do not use `Duration.ofDays(30)` to represent "one month" if the policy refers to calendar months. A calendar month can have 28, 29, 30, or 31 days. Likewise, one calendar year is not always 365 days.

When computing an interval's duration, clarify whether endpoints are included. For `[start, end)`, the length is `end - start`, without adding one unit. For inclusive calendar dates, convert to an exclusive end before counting days to avoid off-by-one errors.

## 12. Querying Time Intervals in Databases

If time columns store `start_at` and `end_at` using the `[start, end)` convention, querying whether two intervals intersect typically uses:

```sql
SELECT *
FROM booking
WHERE start_at < :query_end_exclusive
  AND end_at > :query_start_inclusive;
```

This condition corresponds to:

\[
booking.start < query.end \quad \land \quad query.start < booking.end
\]

Because the end is exclusive, two bookings touching exactly at an endpoint are not considered overlapping.

### 12.1. Querying intervals containing an instant

```sql
SELECT *
FROM price_period
WHERE valid_from <= :instant
  AND :instant < valid_until;
```

If `valid_until` can be unbounded, express it explicitly:

```sql
WHERE valid_from <= :instant
  AND (valid_until IS NULL OR :instant < valid_until)
```

Do not blindly use `BETWEEN` because SQL `BETWEEN` is typically inclusive on both ends, differing from the `[start, end)` interval.

### 12.2. Constraints disallowing invalid intervals

Database constraints can be added:

```sql
CHECK (end_at >= start_at)
```

If the domain forbids empty intervals, use `end_at > start_at`. Constraints protect data in storage, while Value Objects still need to validate and provide meaningful domain errors.

### 12.3. Preventing overlapping booking intervals

A booking rule may require that no two active bookings for the same resource overlap. Checking in application code before inserting can suffer from race conditions under concurrent requests.

An appropriate database or transaction mechanism is needed, such as an exclusion constraint on range types in PostgreSQL, resource-level locking, or a controlled atomic update design. PostgreSQL example with range types:

```sql
-- Illustrative idea: table name, status, and range type depend on schema.
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE booking
ADD CONSTRAINT no_overlapping_active_booking
EXCLUDE USING gist (
    resource_id WITH =,
    tstzrange(start_at, end_at, '[)') WITH &&
)
WHERE (status = 'ACTIVE');
```

`[)` specifies left-closed, right-open boundaries; the `&&` operator checks for overlap. This is PostgreSQL-specific syntax; verify data types, indexes, and actual system conditions. Not every database offers range types or equivalent exclusion constraints.

## 13. Modeling Validity and History

Time intervals are often used to model when a business fact is effective. For example, a price rate is effective during a period, or an employee belongs to a department during an interval.

### 13.1. Valid Time and Transaction Time

In historical modeling, distinguish:

- **Valid time:** the period during which a fact is effective in the business world.
- **Transaction time:** the period during which that information is stored/known in the system.

Example: on 10/06 the system receives information that a new price actually took effect on 01/06. Valid time starts on 01/06; transaction time starts when the information is recorded on 10/06.

Two time axes answer two different questions:

- "Which price was effective on 05/06?" — valid time.
- "On 07/06, which price did the system know?" — transaction time.

If the business requires auditing or reconstructing historical decisions, both may need to be stored. Do not use a `createdAt` column in place of valid time.

### 13.2. Adjacent effective versions

Suppose a policy has versions:

```text
Version 1: [2026-01-01, 2026-04-01)
Version 2: [2026-04-01, 2026-07-01)
Version 3: [2026-07-01, infinity)
```

At exactly 01/04, Version 1 is no longer effective and Version 2 begins. The half-open convention avoids an instant where a policy belongs to two versions at once.

If you need to retain the history of what users knew at each point in time, add transaction-time or audit history instead of overwriting older versions.

## 14. Time Intervals in APIs and Integration Contracts

APIs should specify clearly:

- Timestamp format, such as ISO-8601.
- Whether `Z` or an offset is required.
- Which timezone is used when receiving local date-times.
- Whether endpoints are inclusive or exclusive.
- Whether `end` can be null/unbounded.
- Whether empty intervals are accepted.
- Supported precision (seconds, milliseconds, microseconds, etc.).

Example of a clear payload:

```json
{
  "startInclusive": "2026-06-30T09:00:00+07:00",
  "endExclusive": "2026-06-30T17:00:00+07:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

If an API only passes `from` and `to`, the documentation must state the boundary convention. Do not leave consumers to pick inclusive/exclusive on their own.

For calendar dates, you can use:

```json
{
  "startDateInclusive": "2026-06-01",
  "endDateExclusive": "2026-07-01"
}
```

If a UI allows users to select an inclusive end date, the adapter converts it according to calendar date rules before calling the domain. Do not force consumers to send `23:59:59.999` to express the end of a day.

## 15. Precision and Time Normalization

Systems may support different precisions: seconds, milliseconds, microseconds, or nanoseconds. If the application uses nanoseconds while the database only stores microseconds, two distinct timestamps in Java can become the exact same value upon persistence.

Clarify:

- Standard precision of the domain/API.
- How rounding or truncation works when persisting.
- Whether UTC normalization is applied.
- Whether equality compares down to nanoseconds or business precision.
- Whether all adapters follow the same conversion rules.

Do not arbitrarily round time inside the domain if it could change boundary decisions. If the system only supports milliseconds, normalize at the boundary and use the same precision across comparisons, persistence, and tests.

## 16. Common Pitfalls When Modeling Intervals

| Mistake | Consequence | Improvement |
|---|---|---|
| Failing to specify inclusive/exclusive bounds | Modules interpret endpoints differently | Use explicit names like `startInclusive`/`endExclusive` |
| Using closed-both-ends for consecutive periods | Easy to double-count instants/days | Consider `[start, end)` |
| Subtracting one millisecond/nanosecond to form end | Depends on precision and storage | Use an exclusive end directly |
| Using `LocalDateTime` as an absolute instant | Cannot resolve instant without a zone | Use `Instant` or pair explicitly with `ZoneId` |
| Assuming a day is always 24 hours | Incorrect across DST or calendar rules | Distinguish `Duration` and `Period` |
| Using `BETWEEN` for half-open intervals | SQL includes both endpoints | Write `< end` and `>= start` explicitly |
| Checking overlap only in Java | Race condition under concurrent bookings | Use proper constraints/locking/transactions |
| Using meaningless `null` | Unclear whether end is infinite or missing | Use `Optional`/bound types and explicit contracts |
| Allowing unintended empty intervals | Zero-duration reservations or bookings | Enforce invariants per interval type |
| Using one range type for every business rule | Validity, booking, and billing semantics get mixed | Create appropriately named domain Value Objects |
| Ignoring valid time vs. transaction time | Cannot reconstruct what was previously known | Store both axes when auditing is required |

## 17. Testing Interval Value Objects

Tests should focus on boundary cases because interval bugs usually appear right at `start` or `end`.

### 17.1. Testing contains

```java
@Test
void containsUsesInclusiveStartAndExclusiveEnd() {
    Instant start = Instant.parse("2026-06-30T02:00:00Z");
    Instant end = Instant.parse("2026-06-30T03:00:00Z");
    InstantRange range = new InstantRange(start, end);

    assertTrue(range.contains(start));
    assertTrue(range.contains(start.plusSeconds(1)));
    assertFalse(range.contains(end));
}
```

### 17.2. Testing overlap and adjacency

```java
@Test
void adjacentHalfOpenRangesDoNotOverlap() {
    Instant a = Instant.parse("2026-06-30T09:00:00Z");
    Instant b = Instant.parse("2026-06-30T10:00:00Z");
    Instant c = Instant.parse("2026-06-30T11:00:00Z");

    InstantRange first = new InstantRange(a, b);
    InstantRange second = new InstantRange(b, c);

    assertFalse(first.overlaps(second));
}
```

### 17.3. Testing invariants

- An `end` before `start` must be rejected.
- Empty intervals must be accepted or rejected per the contract.
- `null` endpoints must be rejected or represented by an explicit unbounded type.
- Intersection, union, and adjacency operations must obey the same boundary convention.
- Date ranges converting from inclusive end to exclusive end must work accurately across February and leap years.
- Converting local date-times across DST must follow the chosen policy.

### 17.4. Testing database queries

Do not only test Value Objects in memory. Integration tests are needed to verify SQL overlap queries, constraints preventing double-booking, and timestamp precision on the actual database. Specifically test two concurrent transactions booking the same resource in overlapping intervals.

## 18. Time Interval Design Checklist

- [ ] Temporal domain identified: calendar date, local time, or instant.
- [ ] Business meaning of `start` and `end` defined.
- [ ] Inclusive/exclusive boundaries stated clearly in names and contracts.
- [ ] `[start, end)` convention considered for consecutive periods.
- [ ] Ordering invariant and empty-interval rule defined.
- [ ] Unbounded endpoints explicitly modeled without fake timestamps.
- [ ] Timezone specified when converting local times to instants.
- [ ] Absolute durations distinguished from calendar periods (`Duration`/`Period`).
- [ ] Timestamp precision aligned between application and database.
- [ ] Overlap and containment queries use the correct operators for boundaries.
- [ ] Non-overlapping rules protected under concurrent transactions.
- [ ] Valid time and transaction time separated if history/auditing is needed.
- [ ] Tests cover `start`, `end`, adjacency, empty, overlap, and timezones.

## 19. Connecting with Other DDD Concepts

A time interval is usually a Value Object because it is defined by its endpoints and boundary rules. Entities or Aggregates can own one or more intervals such as a contract term, reservation, or validity period. An Aggregate Root protects invariants such as preventing two active bookings for the same resource from overlapping; a Repository queries by intervals; Domain Events can record when a validity period starts, ends, or changes.

When modeling history, distinguish when an event was recorded from the period during which a fact is effective. When integrating across bounded contexts, the Published Language must clearly convey time types, timezones, and boundary rules so parties do not interpret them differently.

Modeling time intervals correctly is not merely picking two fields `start` and `end`. It is a semantic decision about which instants are included, how durations are calculated, timezones, precision, and how concurrent transactions are handled. A clearly named Value Object with consistent boundary rules makes business decisions about validity, scheduling, and history accurate, testable, and easy to communicate across contexts.
