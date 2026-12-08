# Distinguishing Processing Time from Business Effective Time

In Domain-Driven Design (DDD), time is not merely a technical attribute for logging. Many business rules depend on when an event occurred, when the system received or processed it, and from what point in time the change takes effect for the business.

These three points in time can differ. A contract is entered into the system today but takes effect from the beginning of last month. A funds transfer order is received at 10:00, processed at 10:02, yet the transaction's value date is the next business day. A delivery event occurs at the warehouse at 23:55 but reaches the central system after midnight due to a connection loss.

If only a single timestamp field is stored and used for every purpose, the system can miscalculate prices, taxes, limits, contract statuses, or historical reports. This lesson distinguishes processing time, recorded time, and business effective time; guides how to model effective periods, time zones, change history, and bitemporal data; and provides Java and SQL examples along with strategies for testing boundary time cases.

## 1. Why Must Different Types of Points in Time Be Distinguished?

### 1.1. A Single Action Can Have Multiple Timestamps

Suppose a company enters a new service fee rate into the system on June 12. The approved policy takes effect from June 1.

We have at least three milestones:

- Business effective time: June 1.
- Time the system records the change: June 12.
- Time a process reads or recalculates data: could be June 12 or later.

If a report answers the question "which fee rate applies to a service on June 5?", the system must use the effective date. If the question is "as of June 8, which fee rate did the system know about?", the recorded time is needed. These are two different questions and can have two different answers.

### 1.2. Using the Wrong Point in Time Leads to Business Errors

Common mistakes include:

- Using `createdAt` instead of `effectiveFrom`, causing retroactive policies not to apply to past transactions.
- Using the message processing date instead of the event occurrence time, skewing daily reports when messages arrive late.
- Using a UTC date instead of a local date, causing transactions near midnight to be counted in the wrong business day.
- Overwriting old values, making it impossible to explain why a previous invoice was calculated at a different price.
- Using the current time to determine the policy for a transaction with a future value date.

Time must be modeled according to its business meaning. Clear field names are the first step to avoiding confusion.

## 2. Types of Time to Distinguish

Not every system needs all of the fields below. Choose the milestones that are meaningful in the workflow.

| Concept | Question Answered | Example Field Names |
|---|---|---|
| Occurrence time / Event time | When did the event happen? | `occurredAt`, `eventTime` |
| Received time | When did the system receive the data? | `receivedAt` |
| Processing time | When did the system start or finish processing? | `processingStartedAt`, `processedAt` |
| Recorded time / Transaction time | When was the data recorded into the system? | `recordedAt`, `transactionFrom` |
| Effective time / Valid time | When does the data or rule take effect for the business? | `effectiveFrom`, `validFrom` |
| Scheduled time | When is the action scheduled to happen? | `scheduledAt` |
| Expiration time | When does the right or status expire? | `expiresAt` |

These names do not always have a uniform definition across every organization. What matters is that each system clearly defines their semantics and uses them consistently across APIs, events, databases, and reports.

### 2.1. Occurrence time — when the event happened

Occurrence time describes when a real-world action or event took place according to the originating source.

Examples:

- A device scans a parcel at 23:55.
- A customer confirms an order at 09:15.
- A staff member signs a report at 14:30.
- An ATM records a customer withdrawal at 08:02.

This point in time may be supplied by a device or source system. Clock reliability, time zone, and precision of the source must be considered. A timestamp from an unsynchronized device clock should not be assumed by default to be absolute standard time.

### 2.2. Received time — when the system received the data

Received time is when a system receives a message or piece of data.

For example, a device scans a parcel at 23:55 but loses connectivity. The message is sent and received at 00:10 the next day.

In that case:

- `occurredAt`: 23:55.
- `receivedAt`: 00:10.

If warehouse activity reports are based on the day of occurrence, use `occurredAt`. If measuring data transmission latency, use `receivedAt` minus `occurredAt`.

### 2.3. Processing time — when processing occurred

Processing time describes when the system performs the work of processing data. Depending on the workflow, both start and completion times may be needed:

- `processingStartedAt`: when the worker begins processing.
- `processedAt`: when processing finishes.
- `failedAt`: when processing failure is recorded.

A message may be received at 10:00, begin processing at 10:01, and finish at 10:03. These milestones are useful for measuring queue lag, processing duration, and investigating incidents.

Processing time is usually recorded by the processing system. It does not by itself determine which business day a transaction belongs to.

### 2.4. Recorded time — when the data was recorded by the system

Recorded time indicates from what point in time the system stores a version of information in a database or ledger.

For example, a staff member enters a decision on June 12. The system records that version starting from June 12, even though the decision takes effect from June 1.

Recorded time is crucial when answering a historical question: "At June 8, what information was the system storing?"

In a bitemporal model, recorded time is often called transaction time or system time. It describes the history that the system knows and stores, not necessarily when the business reality actually changed.

### 2.5. Effective time / Valid time — when it takes business effect

Effective time indicates when a piece of data, policy, or state is considered true in the business world.

Examples:

- A new salary takes effect from July 1.
- An insurance contract takes effect from 00:00 on January 1.
- A new product price applies to orders created starting tomorrow.
- A new delivery address takes effect from the moment the customer confirms the change.

Effective time can be in the past, present, or future relative to the time the system records it.

### 2.6. Scheduled time — when execution is planned

Scheduled time indicates that an action is scheduled; it does not assert that it has occurred or been processed.

For example, a payment order is scheduled for the next business day. If a worker processes it late, `scheduledAt` remains unchanged; `processedAt` records the actual time.

`scheduledAt` should not be used as the occurrence time. An action can be canceled, delayed, or fail.

## 3. How Do Processing Time and Effective Time Differ?

### 3.1. Example of a policy change with retroactive effect

A business approves a new fee rate on June 12 and specifies that the fee applies starting June 1.

| Attribute | Value |
|---|---|
| effectiveFrom | 2026-06-01 |
| approvedAt | 2026-06-12T09:00:00Z |
| recordedAt | 2026-06-12T09:05:00Z |
| processedAt | 2026-06-12T09:06:00Z |

When calculating fees for a service that took place on June 5, the system must select the policy whose `effectiveFrom` matches that date.

If it only queries the latest record by `recordedAt`, the system may apply the wrong policy for another date or fail to reproduce historical results.

### 3.2. Example of a change taking effect in the future

A customer signs a contract on August 20, but the contract takes effect on September 1.

- `occurredAt`: time the contract was signed.
- `recordedAt`: time the contract was saved.
- `effectiveFrom`: effective start date.

Between August 20 and the end of August 31, the contract already exists in the system but is not yet in effect. The model must distinguish record status from effective status.

### 3.3. Example of a late-arriving event

A warehouse device records that goods left the warehouse at 23:58. The message arrives at the central system at 00:07 the next day and is processed at 00:08.

If daily outbound inventory reports use `processedAt`, the outbound quantity shifts to the next day. If validated `occurredAt` is used, the report reflects the actual day the event took place.

However, if the device clock is wrong or the timestamp is untrustworthy, the system needs rules for handling source time quality. Not every timestamp sent by a client is more trustworthy than the time the server received it.

## 4. Modeling Time in Java

### 4.1. Choosing time types by meaning

The Java Time API provides types with different semantics:

| Type | Meaning | When to Use |
|---|---|---|
| Instant | A point on the global timeline | `occurredAt`, `recordedAt`, `processedAt` |
| LocalDate | Calendar date without time or timezone | Calendar effective date, birth date, due date |
| LocalTime | Time of day without a date | Opening hours, order cut-off time |
| LocalDateTime | Local date and time without a timezone | Local calendar value before determining the zone |
| OffsetDateTime | Date and time with a specific UTC offset | Exchanging timestamps with an offset |
| ZonedDateTime | Date and time tied to a timezone region and calendar rules | Local schedules with DST |
| Duration | Time span in seconds/nanoseconds | Processing duration, timeout |
| Period | Time span in calendar years/months/days | Calendar terms, age |

Do not choose a type just because it is convenient to convert. Determine whether the data represents a point on the timeline or a date/time on a business calendar.

### 4.2. Using Instant for absolute points in time

Example:

~~~java
public record ProcessingMetadata(
    Instant receivedAt,
    Instant processingStartedAt,
    Instant processedAt
) {
    public ProcessingMetadata {
        Objects.requireNonNull(receivedAt);
        Objects.requireNonNull(processingStartedAt);
    }
}
~~~

`Instant` contains no timezone. It represents a point on the timeline, typically stored and exchanged in UTC. When displaying to users, convert to the timezone appropriate for the business or user.

### 4.3. Using LocalDate for calendar effective dates

If a policy states "effective from July 1 in the Vietnam market" and has no meaning tied to an exact instant within the day, `LocalDate` may be appropriate.

~~~java
public record EmploymentPeriod(
    LocalDate startDate,
    LocalDate endDateExclusive
) {
    public EmploymentPeriod {
        Objects.requireNonNull(startDate);

        if (endDateExclusive != null
            && !endDateExclusive.isAfter(startDate)) {
            throw new IllegalArgumentException(
                "End date must be after start date"
            );
        }
    }

    public boolean contains(LocalDate date) {
        return !date.isBefore(startDate)
            && (endDateExclusive == null
                || date.isBefore(endDateExclusive));
    }
}
~~~

Do not convert a calendar date to an `Instant` at 00:00 UTC if the rule is actually a local date. 00:00 UTC may fall in the morning of the same day in another timezone or on a different day west of UTC.

### 4.4. LocalDateTime does not identify an absolute point in time

A `LocalDateTime` such as `2026-10-25T02:30` does not state which timezone it belongs to. In some regions with daylight saving time, a local hour can occur twice or not occur at all when clocks change.

If you need to convert a `LocalDateTime` to an `Instant`, you must have a `ZoneId` and rules for handling gap/overlap cases. Do not rely on the machine's default timezone.

### 4.5. Offset and ZoneId are not the same

An offset such as `+07:00` only tells the difference from UTC at a given moment. A `ZoneId` such as `Asia/Ho_Chi_Minh` carries regional timezone rules and historical changes.

If the business needs to reproduce a local schedule, store `ZoneId`. If you only need to exchange an already resolved timestamp, `Instant` or `OffsetDateTime` may be suitable.

## 5. Effective Time Periods

### 5.1. Using half-open intervals [from, to)

An easy-to-manage convention is an effective period that includes the start point and excludes the end point:

\[
[from, to)
\]

This means:

- At `from`, the record is in effect.
- Before `to`, the record is in effect.
- At `to`, the record is no longer in effect.

Examples:

- Price tier A: `[2026-01-01, 2026-04-01)`.
- Price tier B: `[2026-04-01, 2026-07-01)`.

Adjacent intervals neither overlap nor leave a gap at the transition point. April 1 belongs to price tier B.

### 5.2. Why avoid using 23:59:59.999?

Representing the end of a day as `23:59:59.999` depends on the timestamp precision of the database and application. A system with microsecond or nanosecond precision can record a point in time after that value that still belongs to the day in question.

Half-open intervals avoid guessing end-of-day precision. With `LocalDate`, use an exclusive end date. With `Instant`, use an exclusive transition instant.

### 5.3. Open-ended intervals at the start or end

A rule may have no end date:

- `effectiveFrom` has a value.
- A `null` `effectiveTo` means there is no end time yet.

Some models also need intervals with an unspecified start time, but this should only be allowed if it has clear business meaning. Avoid using `null` arbitrarily so it does not become ambiguous between "infinite", "undetermined", or "missing data".

### 5.4. Checking for overlapping intervals

Two half-open intervals `[aStart, aEnd)` and `[bStart, bEnd)` overlap when:

\[
aStart < bEnd \quad \text{and} \quad bStart < aEnd
\]

If one end is infinite, it can be treated as having no upper bound during calculation.

Not every kind of data forbids overlap. A customer can have multiple contracts simultaneously in effect across different scopes. But for a single tax rate for the same product, region, and transaction type, overlap may be a data error.

Uniqueness rules must specify all classification dimensions: same product, same market, same customer type, same policy type, or other scope.

## 6. Modeling Effective Policies in the Domain Model

### 6.1. Separating policy values from effective time

A policy can consist of a value and the period during which that value applies.

~~~java
public record EffectivePeriod(
    LocalDate fromInclusive,
    LocalDate toExclusive
) {
    public EffectivePeriod {
        Objects.requireNonNull(fromInclusive);

        if (toExclusive != null
            && !toExclusive.isAfter(fromInclusive)) {
            throw new IllegalArgumentException(
                "Effective period end must be after start"
            );
        }
    }

    public boolean contains(LocalDate date) {
        return !date.isBefore(fromInclusive)
            && (toExclusive == null
                || date.isBefore(toExclusive));
    }

    public boolean overlaps(EffectivePeriod other) {
        boolean thisEndsAfterOtherStarts =
            toExclusive == null
                || other.fromInclusive.isBefore(toExclusive);

        boolean otherEndsAfterThisStarts =
            other.toExclusive == null
                || fromInclusive.isBefore(other.toExclusive);

        return thisEndsAfterOtherStarts
            && otherEndsAfterThisStarts;
    }
}
~~~

`EffectivePeriod` can be a Value Object because it is identified by its two endpoints and interval rules. The `contains` and `overlaps` methods express the domain behavior of an effective period.

### 6.2. Tax policy effective by date

~~~java
public record TaxRate(
    String taxCode,
    BigDecimal rate,
    EffectivePeriod period
) {
    public TaxRate {
        if (taxCode == null || taxCode.isBlank()) {
            throw new IllegalArgumentException(
                "Tax code is required"
            );
        }

        Objects.requireNonNull(rate);
        Objects.requireNonNull(period);

        if (rate.signum() < 0) {
            throw new IllegalArgumentException(
                "Tax rate cannot be negative"
            );
        }
    }

    public boolean appliesOn(LocalDate businessDate) {
        return period.contains(businessDate);
    }
}
~~~

A tax rate does not need to hold processing time to determine its applicable date. Version creation or recording time is managed separately in change history.

### 6.3. Policy schedule selecting a version by business date

A `PolicySchedule` can hold multiple time-effective versions. When looking up a policy, it uses `businessDate`:

~~~java
public final class TaxPolicySchedule {

    private final List<TaxRate> rates;

    public TaxPolicySchedule(List<TaxRate> rates) {
        this.rates = List.copyOf(rates);
    }

    public TaxRate rateFor(LocalDate businessDate) {
        List<TaxRate> matches = rates.stream()
            .filter(rate -> rate.appliesOn(businessDate))
            .toList();

        if (matches.size() != 1) {
            throw new IllegalStateException(
                "Expected exactly one applicable tax rate"
            );
        }

        return matches.get(0);
    }
}
~~~

The example assumes the list has already been checked to have no overlapping intervals. In a real implementation, uniqueness should be validated as soon as a version is added or inside the schedule's constructor/factory.

### 6.4. Do not use createdAt to select an effective policy

A new record created today may take effect starting last month or next month. Therefore, queries for "policy applicable on date X" must filter by the effective period.

`createdAt` or `recordedAt` only answers when the record was saved. If you need to know "what did the system know at time Y", you must also combine transaction time.

## 7. Change History and Retroactive Effect

### 7.1. Overwriting current data loses history

Suppose an initial fee rate is 5%. Later, the business adjusts it to 6% starting April 1.

If you only run `UPDATE rate = 6%` on the same record, the system loses the old fee rate information. It cannot accurately answer which policy applied to March transactions, or what fee rate staff saw back in March.

Each version can be stored as a separate record with an effective period. When a change occurs, close the old period and create a new period instead of erasing history.

### 7.2. Future-effective changes

A policy approved today that takes effect next month can be saved immediately with a future `effectiveFrom`.

When querying on the current date, the system does not yet select that version. Once the start date arrives, the version automatically becomes the active policy based on temporal data.

There is no need to wait until the effective date to record an already approved decision. However, approval status, recorded status, and effective status must be distinguished.

### 7.3. Retroactive changes

A retroactive change occurs when the system receives information today stating that a value should have taken effect earlier.

For example, on June 12 a decision is received adjusting fees effective from June 1. The system must determine:

- Which transactions in the period are affected?
- Do already issued invoices need adjustment?
- Do reports or balances need recalculation?
- Is the old version retained to explain results before the new decision was known?
- Who approved the retroactive change?

You should not automatically modify every historical transaction just because a policy was entered retroactively. Adjustment workflows must follow legal and business rules.

### 7.4. Separating the change action from the effective period

A change command can contain:

- `effectiveFrom`: effective start date.
- `requestedAt`: time the request was submitted.
- `approvedAt`: time it was approved.
- `recordedAt`: time the version was saved.

It is not strictly necessary to store all of them if there is no need. But if auditing and decision explanation are required, each milestone must have its own semantics.

## 8. Bitemporal — Managing Two Dimensions of Time

### 8.1. Two different historical questions

Bitemporal modeling manages two dimensions simultaneously:

- **Valid time**: the period during which information is true in the business world.
- **Transaction time**: the period during which the system stores that version of information as current known data.

Example:

On June 12, the system first records that a 6% fee rate takes effect from June 1.

| Version | Valid time | Transaction time | Rate |
|---|---|---|---|
| A | [01/01, infinity) | [01/01, 12/06) | 5% |
| B1 | [01/01, 01/06) | [12/06, infinity) | 5% |
| B2 | [01/06, infinity) | [12/06, infinity) | 6% |

This condensed table shows:
- Asking "what fee rate is effective on June 5 according to current knowledge?" -> 6%.
- Asking "on June 8, what fee rate was the system storing for June 5?" -> 5%.

With only valid time, the second question cannot be answered accurately after history is updated.

### 8.2. Valid time and transaction time do not replace each other

Valid time answers when information applies in the business. Transaction time answers when the system knew or stored that information.

One decision can be recorded today and take effect in the past. Another decision can be recorded today and take effect in the future.

Bitemporal modeling is not just adding two timestamp columns for completeness. It requires retaining historical versions along both axes and having update rules that do not destroy previously recorded information.

### 8.3. A simple bitemporal data model

Example table storing fee rate history:

~~~sql
CREATE TABLE service_rate_history (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    service_code VARCHAR(80) NOT NULL,
    rate NUMERIC(12, 4) NOT NULL,

    valid_from DATE NOT NULL,
    valid_to DATE,

    recorded_from TIMESTAMPTZ NOT NULL,
    recorded_to TIMESTAMPTZ,

    recorded_by VARCHAR(120) NOT NULL
);
~~~

Conventions:
- `valid_from` inclusive.
- `valid_to` exclusive; `null` means no end date yet.
- `recorded_from` inclusive.
- `recorded_to` exclusive; `null` means the version is currently retained by the system as active knowledge.

This is an illustrative schema. Business keys, non-overlapping constraints, and update strategies suited to the target database must be added.

### 8.4. Querying by business time and system-known time

To find the fee rate effective at `businessDate` according to what the system knew at `knownAt`:

~~~sql
SELECT service_code, rate
FROM service_rate_history
WHERE service_code = :serviceCode
  AND valid_from <= :businessDate
  AND (valid_to IS NULL OR :businessDate < valid_to)
  AND recorded_from <= :knownAt
  AND (recorded_to IS NULL OR :knownAt < recorded_to);
~~~

The query has two independent time conditions. If the recorded time condition is omitted, the system only returns the version currently known, without reproducing the historical perspective.

### 8.5. Recording retroactive adjustments without erasing known history

When receiving a new change:

1. Close the transaction time of the versions currently considered active by the system by setting `recorded_to`.
2. Create one or more new versions with `recorded_from` set to the new recording timestamp.
3. Split the valid period if only a portion of time is adjusted.
4. Keep the old versions so questions about what the system knew before the edit can still be answered.
5. Execute inside a transaction so half-updated history is never exposed.

Interval splitting must ensure that active versions do not overlap within the same business scope if the policy requires uniqueness.

### 8.6. When is bitemporal needed?

Bitemporal is useful when you need to answer all of the following simultaneously:

- What was actually in effect on a past date?
- At that point in time, what information did the system know?
- Who recorded the change and when?
- Which data version was an old report generated from?
- How does a retroactive decision affect prior results?

Not every table needs bitemporal modeling. For data that does not require reconstructing historical perspectives, `validFrom`/`validTo` plus an audit log may suffice. Weigh storage, querying, interval-splitting, and operational costs.

## 9. Time in Domain Events and Event Sourcing

### 9.1. An event can carry multiple timestamps

Example contract activation event:

~~~java
public record ContractActivated(
    UUID eventId,
    ContractId contractId,
    Instant occurredAt,
    LocalDate effectiveFrom,
    String sourceContext
) {
}
~~~

Where:
- `occurredAt` is when the activation event was raised.
- `effectiveFrom` is the date the contract starts taking effect.
- `eventId` identifies the specific message or event.

A consumer may receive the event later. The consumer should record `receivedAt` and `processedAt` separately if operational monitoring is needed.

### 9.2. Event time is not processing time

In an event-driven system, event time typically describes when the event occurred at the source. Processing time is when a consumer processes the event.

If a consumer replays a message a day later, event time does not change. If processing time is used to build business history, the ordering or dates of events can become wrong.

### 9.3. Event Sourcing does not automatically solve every time question

Event Sourcing stores a sequence of events to reconstruct state. However, you must define what an event's timestamp means:

- When the business action occurred?
- When the command was accepted?
- When the event was appended to the event store?
- When the event takes effect in the business?

An event stream has an append order, but append order is not always the same as real-world occurrence order. Messages can arrive late or be corrected retroactively.

If state needs to be reconstructed "as of business effective date X", the projection must apply effective time semantics and handle late-arriving events. Do not simply replay in append order and assume the result is always right for every historical question.

### 9.4. Handling late-arriving and out-of-order events

Consumers must distinguish:

- Duplicate event: already processed the same Event ID.
- Late-arriving event: `occurredAt` is older than already processed events.
- Out-of-order event: sequence or version is not in the expected order.
- Retroactive event: a new event recording a change effective in the past.

Handling strategies can include:
- Deduplicating by Event ID.
- Checking Aggregate version or sequence.
- Buffering pending events if preceding events are missing.
- Rebuilding projections or recalculating effective periods.
- Issuing compensating commands per business workflows.

Do not automatically discard every event whose `occurredAt` is earlier than the most recent event. It may be late-arriving yet completely valid data.

## 10. Time Zones and Business Calendars

### 10.1. Store absolute instants, display in a meaningful timezone

For exact points of occurrence, store `Instant` or a timestamp type with clear timezone semantics. When displaying, convert to the timezone specified by the business or user.

For example, a transaction stored as `2026-11-18T16:30:00Z` may display as the next morning in another timezone. Do not alter the original timestamp just to match a screen display.

### 10.2. Business date can differ from UTC date

A bank may close its business day according to a branch's timezone. A transaction at `00:30 UTC` might still belong to the previous business day in another region.

Clearly define:
- The business timezone of the organization or branch.
- The daily cut-off time.
- Holiday and weekend rules.
- How transactions after the cut-off time are handled.

Do not use parameterless `LocalDate.now()` in domain logic because it relies on the machine's default timezone. Accept a `Clock` or a business date explicitly resolved by the application layer.

### 10.3. Daylight Saving Time creates gaps and repeated times

In regions with DST:
- When clocks spring forward, certain local hours do not exist.
- When clocks fall back, certain local hours occur twice.

If appointments are stored as `LocalDateTime` without a `ZoneId` or offset, some points in time become ambiguous.

When accepting local appointment times, require a regional timezone and rules for resolving gaps/overlaps. Users can be prompted to choose one of the two offsets when an hour occurs twice.

### 10.4. Do not rely on the server's default timezone

Servers may run in UTC while users are in different timezones. Different nodes may be configured with different timezones. If code relies on the default timezone, results can differ across development machines, CI, and production.

Configure timezones explicitly, prefer UTC for absolute timestamps, and pass a specific `ZoneId` when calculating business calendars.

## 11. Time in APIs and Integration Contracts

### 11.1. Field names must express semantics

Avoid APIs with a single ambiguous `timestamp` field:

~~~json
{
  "timestamp": "2026-06-12T09:05:00Z"
}
~~~

Instead, use specific names:

~~~json
{
  "occurredAt": "2026-06-12T09:00:00Z",
  "recordedAt": "2026-06-12T09:05:00Z",
  "effectiveFrom": "2026-06-01"
}
~~~

Consumers know which milestone is for business history and which is for auditing.

### 11.2. Timestamp formats should include an offset or UTC

For `Instant`, APIs typically exchange ISO 8601/RFC 3339 strings with `Z` or an offset, such as `2026-06-12T09:00:00Z`. Do not send local datetimes without a timezone if consumers need to determine an absolute point in time.

For calendar effective dates, use an ISO date string like `2026-06-01` and clearly define which business scope's calendar date it represents.

### 11.3. Contracts must specify precision

Databases and programming languages may support different precisions: seconds, milliseconds, microseconds, or nanoseconds.

If one system stores microseconds while another only keeps milliseconds, timestamp comparisons may diverge. Agree on precision, rounding/truncation, and comparison rules in the contract.

### 11.4. Do not infer effective time from receivedAt

A consumer receiving a message at 10:05 does not mean the change took effect at 10:05. If the producer does not provide `effectiveFrom`, define an explicit default policy or reject missing data instead of silently assigning `receivedAt`.

## 12. Testing Time Logic

### 12.1. Inject Clock for repeatable tests

~~~java
public final class PolicyService {

    private final Clock clock;

    public PolicyService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isCurrentlyEffective(
        EffectivePeriod period,
        ZoneId businessZone
    ) {
        LocalDate businessDate =
            LocalDate.now(clock.withZone(businessZone));

        return period.contains(businessDate);
    }
}
~~~

Tests use a fixed `Clock`:

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-06-01T00:30:00Z"),
    ZoneOffset.UTC
);
~~~

Then pass the business `ZoneId` to determine the business date. The same test will produce the same result on every machine.

### 12.2. Checking boundaries of effective periods

For the interval `[from, to)`, tests should verify:

- Date before `from`: `false`.
- Exactly `from`: `true`.
- Date in between: `true`.
- Date before `to`: `true`.
- Exactly `to`: `false`.
- Date after `to`: `false`.

If `to` is `null`, verify the period remains effective on dates after `from` according to policy.

### 12.3. Checking overlapping and adjacent intervals

Examples:
- `[01/01, 01/04)` and `[01/04, 01/07)` do not overlap.
- `[01/01, 01/05)` and `[01/04, 01/07)` overlap.
- `[01/01, infinity)` and `[01/04, 01/07)` overlap.

Testing these cases helps catch bugs when adding policy versions.

### 12.4. Testing timezones and DST

For timezone-dependent business logic:
- Verify the same `Instant` converts to different dates in two timezones.
- Verify points in time falling inside a DST gap.
- Verify repeated times when DST ends.
- Verify the machine's default timezone does not affect results.

Do not test only UTC if the business genuinely uses local calendars.

### 12.5. Testing late-arriving events and retroactive adjustments

Create tests in sequence:
1. Record a currently active policy.
2. Record a transaction under that policy.
3. Receive a change with `effectiveFrom` in the past.
4. Check the current result by valid time.
5. Check the perspective at a recorded time prior to the change.
6. Confirm old history remains queryable.

These tests are especially important for financial, contract, insurance, and compliance data.

## 13. Common Mistakes

### Using a single timestamp field for every purpose

`occurredAt`, `processedAt`, `recordedAt`, and `effectiveAt` answer different questions. Give them clear names and semantics.

### Using processing time instead of business time

Late-arriving messages may be counted in the wrong day or period. Use event time or effective time according to business rules.

### Using createdAt to select a policy version

The most recently recorded version is not necessarily the version effective for the transaction under consideration. Query by effective period.

### Overwriting history

Running `UPDATE` on current values without keeping old versions leaves the system unable to reconstruct historical results. Use version history or bitemporal modeling when needed.

### Storing LocalDateTime as if it were an Instant

`LocalDateTime` does not identify a timezone and can be ambiguous across DST transitions. Use a type suited to the data's meaning.

### Using the server's default timezone

Results can differ across environments. Use UTC for absolute points in time and an explicit `ZoneId` for business calendars.

### Ending intervals with 23:59:59.999

Timestamp precision may vary. Use half-open intervals `[from, to)`.

### Assuming event append order is business order

Events can arrive late or be recorded retroactively. Clear temporal semantics and versioning are required.

### Using bitemporal everywhere

Bitemporal modeling increases storage, query, and operational overhead. Use it only when you need to answer both valid-time questions and "what did the system know at that time".

### Not testing boundary dates

Bugs often hide right at `effectiveFrom`, `effectiveTo`, cut-offs, and DST transitions. Turn them into concrete test cases.

## 14. Practice Exercise: Managing Service Price Versions

A service platform has pricing tables that vary by market. Staff can enter a pricing table today that takes effect at the beginning of next month. Sometimes the business receives a retroactive adjustment decision effective from the start of the current month.

Requirements:

- Each market and service type has one effective price rate on a given business day.
- Effective periods within the same scope must not overlap.
- The system must store the entry timestamp and the user who entered it.
- It must be possible to query the currently active price rate for any date.
- It must be possible to explain which price rate the system knew for the 5th of this month as of the 10th of this month.
- A retroactive change must not delete previously recorded version history.

Tasks:

1. Identify which fields represent valid time and which represent transaction time.
2. Choose `LocalDate` or `Instant` for the effective period and explain why.
3. Design the `EffectivePeriod` Value Object.
4. Design an Aggregate or repository managing price versions.
5. Define half-open interval rules and overlap checking.
6. Design a bitemporal table and queries by `businessDate`/`knownAt`.
7. Write tests for future changes, retroactive changes, and adjacent intervals.
8. Define the approval and invoice recalculation workflow if retroactive pricing affects completed transactions.

### 14.1. Suggested dataset

| Version | Price | Valid time | Recorded time |
|---|---:|---|---|
| A | 5% | [01/01, infinity) | [01/01, 12/06) |
| B1 | 5% | [01/01, 01/06) | [12/06, infinity) |
| B2 | 6% | [01/06, infinity) | [12/06, infinity) |

Questions to answer:
- What is the applicable rate for June 5 according to current knowledge?
- On June 8, what rate was the system storing for June 5?
- On June 15, what rate is the system storing for June 10?
- If a new adjustment arrives on June 20 effective from June 10, how do the historical answers change?

## 15. Time and History Design Checklist

Before finalizing a model or use case with a temporal aspect, check:

- Are `occurredAt`, `receivedAt`, `processedAt`, and `recordedAt` clearly defined where needed?
- Is effective time determined to be a calendar date or an absolute instant?
- Are `Instant`, `LocalDate`, `ZonedDateTime`, or other types chosen to match semantics?
- Are the business timezone and cut-off clearly defined?
- Is there no dependency on the machine's default timezone?
- Do effective periods use consistent inclusive/exclusive conventions?
- Are overlap rules defined for the exact business scope?
- Do future and retroactive changes have clear workflows?
- Is old history preserved when reconstructing past views is required?
- Is bitemporal modeling used only when both valid time and transaction time are required?
- Is event time not confused with consumer processing time?
- Do API/event contracts state timestamp semantics and precision?
- Are there unit tests for boundaries, timezones, DST, and `Clock`?
- Are there integration tests for storing and querying history?
- Are approval, auditing, and recalculation processes in place for affected data?

## Conclusion

Processing time indicates when the system performed the work; recorded time indicates when the system saved a version of information; business effective time indicates when information is considered true in the business world. They may coincide, but they should never be assumed to be identical by default.

A good temporal model starts by identifying the business questions that need to be answered. Use `Instant` for absolute points in time, `LocalDate` for calendar dates, `ZoneId` for timezone rules, and half-open intervals for effective versions when appropriate. When you need to know both what was in effect in the past and what the system knew at an earlier time, bitemporal modeling preserves both historical dimensions.

Properly distinguishing temporal milestones helps a system handle late-arriving messages, retroactive policies, future changes, and historical reports in an explainable way. Most importantly, every time field must make clear which event it represents and which question it answers.
