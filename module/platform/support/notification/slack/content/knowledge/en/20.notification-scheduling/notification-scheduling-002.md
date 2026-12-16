# `post_at`, Unix Timestamps, and Time Zone Conversion

The Slack Web API schedules a message for delivery using the `chat.scheduleMessage` method. The `post_at` parameter is a Unix timestamp in **seconds** since `1970-01-01T00:00:00Z` (UTC). Slack does not accept a local wall-clock time accompanied by a time zone name in this parameter; the Java/Spring application must convert the user-selected time into an absolute instant before calling the API.

This is a common source of bugs when an application serves users across multiple time zones. `2026-12-14 09:00` is not yet a unique point in time without a time zone. The same clock time can correspond to different UTC instants. Require an explicit IANA time zone, convert to `Instant`, and then use `Instant.getEpochSecond()` to produce `post_at`. Do not use epoch milliseconds, the server's default time zone, or blindly attach `UTC` to a local time.

## 1. `post_at` Is a Unix Timestamp in Seconds

`chat.scheduleMessage` accepts `channel`, `post_at`, and the message content. `post_at` is an integer representing seconds since the Unix epoch in UTC.

| Value | Meaning | Usable Directly for `post_at`? |
|---|---|---|
| `Instant` | An absolute point on the UTC timeline | Convert using `getEpochSecond()` |
| Unix epoch seconds | Seconds since `1970-01-01T00:00:00Z` | Yes |
| Unix epoch milliseconds | Milliseconds since the Unix epoch | No; wrong unit division/scaling will produce a wildly wrong timestamp |
| `LocalDateTime` | Date and clock time without a time zone/offset | No; must determine the zone first |
| `ZonedDateTime` | Date and time bound to a specific `ZoneId` and offset | Convert to `Instant`, then get epoch seconds |
| ISO-8601 string | Date-time representation, possibly with its own offset or zone | Parse with the exact zone/offset info and convert to `Instant` |

Example of a UTC instant:

```java
Instant instant = Instant.parse("2026-12-14T02:00:00Z");
long postAt = instant.getEpochSecond();
```

Do not use `instant.toEpochMilli()` for `post_at`. `toEpochMilli()` returns milliseconds, typically 13 digits for modern timestamps; Slack needs seconds, typically 10 digits. Do not manually divide or multiply timestamp numbers when Java's time API can preserve the exact unit.

## 2. Why Convert Time Zones Before Calling Slack?

Slack takes an absolute point in time. The time zone is only needed when interpreting the user's selection. Once converted to an `Instant`, that value no longer depends on any display time zone.

Example where a user selects 09:00 in Vietnam:

```text
User-selected time: 2026-12-14 09:00
Time zone:          Asia/Ho_Chi_Minh
UTC instant:        2026-12-14T02:00:00Z
post_at:            Instant.getEpochSecond()
```

The application sends the exact same `post_at` whether the server runs in Vietnam, Singapore, or a UTC region. Slack will post the message at that exact instant; each person's Slack client can display it in their personal time zone.

### `LocalDateTime` Has No Time Zone

`LocalDateTime` only holds year, month, day, hour, minute, second, and nanoseconds. It does not indicate whether that time is in Vietnam, London, or New York. Therefore, a `LocalDateTime` cannot be accurately converted to a Unix timestamp without a `ZoneId` or `ZoneOffset`.

The following code is incorrect if `localTime` is the user's local time:

```java
long postAt = localTime.toEpochSecond(ZoneOffset.UTC);
```

This code asserts that the time entered by the user is UTC. If the user picked Vietnam time, the result will be off by 7 hours. Only use `ZoneOffset.UTC` when the input is genuinely defined in UTC.

## 3. Use `ZoneId` Instead of Fixed Offsets

Java Time provides `ZoneId` to represent time zones by IANA name, for example:

| Region | `ZoneId` |
|---|---|
| Vietnam | `Asia/Ho_Chi_Minh` |
| Singapore | `Asia/Singapore` |
| Japan | `Asia/Tokyo` |
| London | `Europe/London` |
| New York | `America/New_York` |
| UTC | `UTC` |

Do not store time zones solely as fixed offsets like `+07:00` if business logic requires long-term local-time scheduling. Offsets do not carry historical rules or daylight saving time (DST) rules. A `ZoneId` such as `Europe/London` or `America/New_York` carries the rule set governing offset changes by date.

Example converting a normal local time:

```java
LocalDateTime localDateTime = LocalDateTime.of(2026, 12, 14, 9, 0);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime zonedDateTime = localDateTime.atZone(zone);
Instant instant = zonedDateTime.toInstant();
long postAt = instant.getEpochSecond();
```

For times outside DST transitions, `atZone(zone)` is a concise conversion. However, in time zones with DST, a local wall-clock time may not exist or may occur twice. For important schedules, handle both cases explicitly instead of relying on default API behavior.

## 4. Handling DST: Non-Existent Times and Ambiguous (Overlapping) Times

Some regions shift clocks seasonally. When springing forward into daylight saving time, clocks may skip a block of time; when falling back to standard time, a block of time may occur twice.

### DST gap: non-existent local time

For example, in a DST-observing region, clocks may jump from 01:59 to 03:00. In that case, 02:30 on the transition day does not exist. If the application silently shifts this time to another instant without notifying the user, the schedule may fire at a time they did not expect.

The safe policy is to detect invalid times and ask the user to choose an existing time. If the product wants to adjust automatically to the next valid time, it must clearly communicate that rule and persist the actual resolved time.

### DST overlap: local time occurring twice

When clocks fall back, e.g., 01:30 can happen twice with two different offsets. Having only `LocalDateTime` and `ZoneId` is still insufficient to pick a unique instant.

Require choosing a valid offset, such as the first occurrence or the second occurrence. Do not let the application silently choose an offset unbeknownst to the user if the schedule matters.

### Checking with `ZoneRules`

`ZoneRules.getValidOffsets(localDateTime)` returns:

- Empty list: the local time falls in a DST gap and does not exist.
- One offset: the local time is valid and maps to a unique instant.
- Two offsets: the local time falls in a DST overlap and has two valid instants.

Here is how to check before building `post_at`:

```java
List<ZoneOffset> offsets = zone.getRules().getValidOffsets(localDateTime);

if (offsets.isEmpty()) {
    throw new DateTimeException("Local time does not exist in this time zone");
}

if (offsets.size() > 1) {
    // Ask the user to select the desired offset/occurrence.
}
```

## 5. Safe Function to Convert Local Time to `post_at`

The following function accepts local time, an IANA time zone, and an optional offset. For normal times, offset can be `null`; for DST overlaps, the caller must pass an offset from the valid list. The function rejects non-existent times and does not arbitrarily pick an occurrence during an overlap.

```java
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

public final class SlackScheduleTime {
    private SlackScheduleTime() {}

    public static long toPostAt(
            LocalDateTime localDateTime,
            ZoneId zone,
            ZoneOffset selectedOffset) {

        if (localDateTime.getNano() != 0) {
            throw new DateTimeException(
                "Slack post_at has second precision; fractional seconds are not accepted");
        }

        List<ZoneOffset> validOffsets =
            zone.getRules().getValidOffsets(localDateTime);

        if (validOffsets.isEmpty()) {
            throw new DateTimeException(
                "The selected local time does not exist because of a DST transition");
        }

        ZoneOffset offset;
        if (validOffsets.size() == 1) {
            offset = validOffsets.get(0);
            if (selectedOffset != null && !selectedOffset.equals(offset)) {
                throw new DateTimeException("Selected offset is invalid for this local time");
            }
        } else {
            if (selectedOffset == null || !validOffsets.contains(selectedOffset)) {
                throw new DateTimeException(
                    "This local time occurs twice; an explicit valid offset is required");
            }
            offset = selectedOffset;
        }

        ZonedDateTime resolved = ZonedDateTime.ofStrict(
            localDateTime, offset, zone);

        Instant instant = resolved.toInstant();
        return instant.getEpochSecond();
    }
}
```

`post_at` is an integer number of seconds, so the example explicitly rejects nanoseconds instead of silently truncating or rounding. If the UI allows users to select milliseconds, define a clear rounding policy; for scheduled notifications, second precision should generally be required.

`ZonedDateTime.ofStrict(...)` verifies that the chosen offset is genuinely valid for the zone and local time. This avoids Java silently adjusting a non-existent time or quietly picking an offset in an overlap.

## 6. Parsing Inputs With an Offset vs. Local Time Only

The UI may submit either format. Distinguish between them:

### Input that already includes an offset

For example, `2026-12-14T09:00:00+07:00` explicitly specifies the offset. It can be parsed as `OffsetDateTime`, converted to `Instant`, and turned into epoch seconds:

```java
OffsetDateTime requested = OffsetDateTime.parse(
    "2026-12-14T09:00:00+07:00");

long postAt = requested.toInstant().getEpochSecond();
```

An offset determines the instant, though it does not necessarily identify the user's IANA time zone name. If the schedule needs to remain aligned with local time in the future or display the chosen region again, store `ZoneId` separately as well.

### Input as separate local time and zone

If the UI sends `localDateTime` alongside `timeZone`, parse the two values separately:

```java
LocalDateTime local = LocalDateTime.parse("2026-12-14T09:00:00");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

long postAt = SlackScheduleTime.toPostAt(local, zone, null);
```

Do not implicitly infer the time zone from the browser or server clock. If the UI auto-detects the zone, send an explicit IANA value and allow the user to confirm before scheduling.

## 7. Validating the Timestamp Before Calling `chat.scheduleMessage`

After converting to epoch seconds, verify that the timestamp is still in the future and within Slack's limits. Slack allows scheduling up to 120 days in advance. A time in the past or too far in the future may be rejected with errors such as `time_in_past` or `time_too_far`.

Example validation using `Clock` for testability:

```java
public static void validatePostAt(long postAt, Clock clock) {
    Instant scheduledAt = Instant.ofEpochSecond(postAt);
    Instant now = clock.instant();

    if (!scheduledAt.isAfter(now)) {
        throw new IllegalArgumentException("Scheduled time must be in the future");
    }

    if (scheduledAt.isAfter(now.plus(Duration.ofDays(120)))) {
        throw new IllegalArgumentException("Slack scheduling window is at most 120 days");
    }
}
```

The application can enforce an additional minimum buffer between the current time and send time, such as 30 or 60 seconds, to prevent requests arriving at Slack too close to the deadline due to network latency and clock skew. This is an operational policy of the application; distinguish it from limits published by Slack.

Do not use `LocalDateTime.now()` in the default time zone to validate a `post_at` that is already an instant. Use `Clock`/`Instant` for absolute comparisons. Synchronize system clocks via NTP or platform mechanisms to avoid clock skew across instances.

## 8. Submitting the Schedule via the Slack Java SDK

After computing and validating `postAt`, pass the epoch seconds value into the `postAt(...)` builder of the Slack Java SDK:

```java
long postAt = SlackScheduleTime.toPostAt(local, zone, selectedOffset);
validatePostAt(postAt, clock);

ChatScheduleMessageResponse response = methods.chatScheduleMessage(req -> req
    .channel(channelId)
    .postAt(postAt)
    .text("Reminder for the team to review the operations report."));

if (!response.isOk()) {
    throw new SlackScheduleException(response.getError());
}

String scheduledMessageId = response.getScheduledMessageId();
```

`channelId` must be a channel ID belonging to the corresponding workspace/installation and the bot must have access. The method requires the `chat:write` scope. Store `scheduledMessageId`, `channelId`, `postAt`, and workspace immediately upon receiving the response. `scheduled_message_id` is the ID of the pending schedule; it is not the `ts` timestamp of the message once posted.

Do not call the API if zone conversion or validation fails. Return an understandable error to the user, such as “The selected time does not exist due to a daylight saving time transition” or “Time must be within the next 120 days”, rather than sending a meaningless timestamp.

## 9. Storing Schedule Data for Display and Reconciliation

For a one-time schedule, store both the instant sent to Slack and the original local time information. Example schema:

```sql
CREATE TABLE slack_notification_schedule (
    schedule_id          VARCHAR(64) PRIMARY KEY,
    workspace_id         VARCHAR(64) NOT NULL,
    channel_id           VARCHAR(64) NOT NULL,
    requested_local_time TIMESTAMP NOT NULL,
    zone_id              VARCHAR(64) NOT NULL,
    resolved_offset      VARCHAR(8),
    scheduled_instant    TIMESTAMP WITH TIME ZONE NOT NULL,
    post_at_seconds      BIGINT NOT NULL,
    scheduled_message_id VARCHAR(64),
    status               VARCHAR(32) NOT NULL,
    created_at           TIMESTAMP NOT NULL
);
```

This schema is an example; `TIMESTAMP WITH TIME ZONE` types and how instants are stored depend on the database. `scheduled_instant` can be stored as a UTC `TIMESTAMP` under a consistent convention. `post_at_seconds` preserves the exact seconds sent to Slack; `zone_id` allows re-displaying in the user's time zone; `resolved_offset` records the choice in case of a DST overlap.

Why store both local time and instant?

- `scheduled_instant`/`post_at_seconds` indicates the exact absolute time Slack was asked to post.
- `requested_local_time` and `zone_id` show what the user picked on their local clock.
- `resolved_offset` explains which occurrence was selected when a local time happened twice.
- `scheduled_message_id` enables cancelling or reconciling the pending schedule.

When a user changes their profile time zone after scheduling, do not automatically alter already-persisted instants. Keep the confirmed time intact or require the user to explicitly edit the schedule.

## 10. One-Time vs. Recurring Schedules with Time Zones

For a one-time schedule, once the user confirms the local time and zone, convert it to an `Instant` and store `post_at`. Subsequent profile time zone changes should not silently alter an already-confirmed timestamp.

For recurring schedules by local time, such as “every day at 09:00 in London”, do not store a fixed epoch timestamp and add `86_400` seconds each day. A DST transition day can be 23 or 25 hours long in local time. Instead, store:

- The recurrence rule (e.g., daily, every Monday, or a validated schedule expression).
- The `LocalTime` or local date/time to apply.
- The IANA `ZoneId`.
- The policy for DST gaps and overlaps.
- The next computed instant to feed into the Slack schedule.

On each cycle, compute the next local occurrence in the zone, resolve DST per policy, convert to `Instant`, check the 120-day limit, and create the Slack schedule. To maintain a long-running recurring schedule, the application must continue creating individual scheduled messages within Slack's allowed window; Slack scheduled messages do not replace a recurrence engine.

## 11. Common Time Errors

| Error | Cause | Fix |
|---|---|---|
| Message is off by several hours | Using UTC for a `LocalDateTime` or using the wrong zone | Require an explicit `ZoneId` and convert via `ZonedDateTime`/`Instant` |
| Message is off by a factor of 1,000 | Sending epoch milliseconds instead of seconds | Use `Instant.getEpochSecond()` |
| Message posts immediately or is in the past | Unit miscalculation, clock skew, or user picked a past time | Validate with `Clock` and synchronize clocks |
| `time_in_past` | `post_at` is no longer in the future when Slack receives the request | Include an operational buffer and validate right before calling |
| `time_too_far` | Timestamp exceeds the 120-day window | Constrain schedules within Slack's allowed window |
| DST gap time silently shifted | Using `LocalDateTime.atZone()` without checking zone rules | Detect empty `getValidOffsets()` and require a different time |
| DST overlap picks the wrong occurrence | Not requiring an offset when two valid offsets exist | Let the user choose the occurrence/offset |
| Server and user display different times | Using the server's default time zone or storing local time without a zone | Store `Instant` alongside the original `ZoneId` |
| Recurring schedule drifts after DST | Adding a fixed 24 hours / 86,400 seconds | Compute each occurrence from local time and `ZoneId` |

## 12. Testing Time Conversion

Do not check only that the Slack API returns `ok: true`; verify that the converted timestamp matches the user's intent.

- The same local time and zone produce the same `post_at` on machines with different default time zones.
- `Instant.getEpochSecond()` is sent, not `toEpochMilli()`.
- A `LocalDateTime` missing a zone is rejected at the API boundary if business logic requires a zone.
- `Asia/Ho_Chi_Minh` converts using the zone's correct offset rules.
- A time inside a DST gap is rejected or handled per published policy.
- A time inside a DST overlap requires an explicit offset, and the two choices produce two distinct instants.
- Fractional seconds are rejected or handled per a defined rounding rule.
- Past times and times beyond 120 days are blocked before calling Slack.
- A fake `Clock` is used to test future boundaries without waiting in real time.
- `ok:false` responses with `time_in_past`/`time_too_far` are surfaced as appropriate validation errors.
- `scheduled_message_id`, `post_at_seconds`, `zone_id`, and `scheduled_instant` are persisted consistently.
- Recurring schedules compute each occurrence in the zone instead of adding a fixed 24 hours.

Example unit test for not confusing seconds and milliseconds:

```java
@Test
void convertsLocalTimeToEpochSeconds() {
    LocalDateTime local = LocalDateTime.of(2026, 12, 14, 9, 0);
    ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

    long postAt = SlackScheduleTime.toPostAt(local, zone, null);
    Instant result = Instant.ofEpochSecond(postAt);

    assertEquals(Instant.parse("2026-12-14T02:00:00Z"), result);
}
```

This test example confirms that 09:00 in `Asia/Ho_Chi_Minh` corresponds to 02:00 UTC on the selected date. DST tests can be added using zones with daylight saving transitions such as `Europe/London` or `America/New_York`.

## 13. Safe Scheduling Workflow

1. Receive the user-selected date/time and an explicit IANA `ZoneId`.
2. If the input already has an offset, parse as `OffsetDateTime`; if it is local time, inspect zone rules.
3. Detect DST gaps and overlaps; require an explicit choice when needed.
4. Convert to `Instant` and `post_at` epoch seconds.
5. Verify the time is in the future and within Slack's allowed window.
6. Verify channel, workspace, token, and `chat:write` scope.
7. Call `chat.scheduleMessage` with `post_at` in integer seconds.
8. Store `scheduled_message_id`, channel, workspace, instant, zone, and local input.
9. Display the time back in the selected zone for user confirmation.
10. Monitor the response and handle `time_in_past`, `time_too_far`, rate limits, or permission errors by category.

## 14. References

- [Slack: chat.scheduleMessage](https://docs.slack.dev/reference/methods/chat.scheduleMessage/)
- [Slack: Scheduling messages](https://docs.slack.dev/messaging/scheduling-messages/)
- [Java: Instant](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Instant.html)
- [Java: ZoneId](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZoneId.html)
- [Java: ZoneRules](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/zone/ZoneRules.html)

## 15. Key Principles to Remember

`post_at` is a Unix timestamp in UTC seconds. Convert user-selected times through `ZoneId` and `Instant`, then use `getEpochSecond()`; do not send epoch milliseconds and do not use the server's default time zone. For DST-observing regions, check non-existent and ambiguous times using `ZoneRules`, requiring an explicit user choice when needed.

Store both the scheduled instant and the local time/zone details for display, auditing, and handling changes. Validate future timing, the 120-day maximum window, channel access, and `chat:write` permission before calling `chat.scheduleMessage`. For recurring schedules, compute each occurrence by IANA time zone rather than adding a fixed 24 hours. These steps ensure messages appear at the exact time users expect even when the application operates across multiple time zones.
