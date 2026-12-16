# Date/Time Formatting and Recipient Time Zones

Slack notifications frequently include incident timestamps, response deadlines, deployment schedules, or service recovery times. If a Java/Spring application sends a fixed time string without specifying a time zone, recipients in other regions can misinterpret the time. Slack supports dedicated date formatting syntax to display a single timestamp in each viewer's local time zone.

In the `SUPPORT_NOTIFICATION_SLACK` system, business timestamps should be stored as absolute points in time (UTC/`Instant`), and then rendered appropriately: either letting Slack convert automatically to each recipient's time zone, or explicitly formatting in a fixed business time zone when everyone needs a shared reference clock.

## 1. Why Care About Time Zones?

A timestamp like `2026-12-13 09:00` is ambiguous unless you know whether it is UTC, Vietnam time, or the server's local clock. The same absolute instant renders as different local times. For example, `2026-12-13T02:00:00Z` corresponds to `09:00` in `Asia/Ho_Chi_Minh` (UTC+07:00), whereas a recipient in another time zone sees their own local hour.

Three concepts should be distinguished:

- **Instant:** a single point on the timeline, typically stored or transmitted in UTC.
- **Time zone:** rules for converting an instant to local time, such as `Asia/Ho_Chi_Minh` or `America/Los_Angeles`; rules may include daylight saving time (DST) transitions.
- **Local date/time:** the date and time shown to a viewer in a chosen time zone. On its own, this value does not identify an absolute instant without a time zone.

Never store a bare string like `09:00` as the sole source of truth for an incident timestamp. Store an `Instant` or UTC timestamp, then format it when sending notifications.

## 2. Using Slack's Date Formatting Syntax

In message text that supports Slack formatting, dates and times can be expressed with the syntax:

```text
<!date^timestamp^token_string|fallback_text>
```

Where:

- `timestamp` is a Unix timestamp in **seconds** since the epoch `1970-01-01T00:00:00Z`.
- `token_string` specifies which date/time components to display, combining tokens and ordinary text.
- `fallback_text` is a readable string shown when a client cannot render Slack's date syntax.

Example:

```text
Deployment completed at <!date^1797129000^{date_short} at {time}|13 Dec 2026 02:30 UTC>
```

Slack takes the absolute timestamp and displays the date and time in the time zone configured by the person viewing the message. Thus, the same message shows different local times to two recipients in different time zones without the application sending two separate messages.

`fallback_text` does not set a time zone for Slack and does not force everyone to see the same local hour. It is purely fallback text. Include an explicit time zone in the fallback—usually UTC—so users still read it accurately when special syntax is not rendered.

## 3. Common Date and Time Tokens

Slack supports the following formatting tokens inside `token_string`:

| Token | Rendered Meaning |
| --- | --- |
| `{date_num}` | Numeric date, e.g. `2026-12-13` |
| `{date}` | Full date, including day of week, month, day, and year |
| `{date_short}` | Short date, e.g. `Dec 13, 2026` |
| `{date_long}` | Long date, e.g. `December 13, 2026` |
| `{date_pretty}` | Friendly date such as `today`, `yesterday`, or full date |
| `{date_short_pretty}` | Friendly short form such as `today`, `yesterday`, or short date |
| `{date_long_pretty}` | Friendly long form such as `today`, `yesterday`, or long date |
| `{time}` | Hour and minute per local display settings |
| `{time_secs}` | Hour, minute, and second |
| `{weekday}` | Day of week name |
| `{ago}` | Relative time span, e.g. `4 minutes ago` |

You can combine multiple tokens with text to form natural phrases:

```text
<!date^1797129000^{weekday}, {date_long} at {time}|Sunday, Dec 13, 2026 02:30 UTC>
<!date^1797129000^{date_short_pretty} · {time}|Dec 13, 2026 · 02:30 UTC>
<!date^1797129000^{date_num} {time_secs}|2026-12-13 02:30:00 UTC>
<!date^1797129000^{ago}|at 2026-12-13 02:30 UTC>
```

Choose tokens to fit the purpose. Operational alerts usually need a specific date and time; recent status updates can use `{ago}` so recipients immediately gauge event recency. Do not use `{ago}` alone for schedules or deadlines, because readers still need the absolute point in time.

## 4. Generating Slack Date Tokens in Java/Spring

Java `Instant` stores an absolute point in time. Use `getEpochSecond()` to generate the timestamp for Slack. Do not pass `toEpochMilli()` directly, because that value is in milliseconds—a thousand times larger than what Slack expects.

```java
Instant occurredAt = incident.getOccurredAt();
long slackTimestamp = occurredAt.getEpochSecond();

String dateText = "Detected at <!date^" + slackTimestamp
    + "^{date_short} {time}|"
    + occurredAt.toString()
    + ">";

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("*:rotating_light: payment-api incident*\n" + dateText)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

The example above uses Slack message formatting in the `text` field. With Block Kit, place this syntax inside a `mrkdwn` text object; `plain_text` does not process Slack formatting tokens. Exact class names and builders depend on the Slack Java SDK version in use.

Create a shared helper to avoid inconsistent string concatenation:

```java
String slackDate(Instant instant, String tokenString, String fallback) {
    long epochSeconds = instant.getEpochSecond();
    return "<!date^" + epochSeconds + "^" + tokenString
        + "|" + fallback + ">";
}

String text = "Maintenance starts: " + slackDate(
    maintenanceStart,
    "{date_long} at {time}",
    "2026-12-13 02:00 UTC"
);
```

In production code, control `tokenString` and `fallback` from trusted templates. If fallback content originates from user data, escape special characters per Slack formatting rules so it cannot corrupt syntax or inject unintended content.

## 5. Displaying in Each Recipient's Time Zone

When using Slack date tokens, Slack converts the timestamp to the local time zone configured by each user in Slack. This is ideal when a channel has members across multiple countries or regions. The application sends only one absolute timestamp; Slack handles per-viewer rendering.

For example, an incident call starts at a single UTC instant. A user in Vietnam may see `09:00`, while a user in another time zone sees their corresponding local time. Both are looking at the exact same moment, not two different schedules.

To make this rendering effective:

- Encourage members to configure the correct time zone in their Slack preferences.
- Use `{date}` or `{date_short}` alongside `{time}` for important timestamps.
- Provide a clear fallback with a UTC offset or `UTC` suffix.
- Avoid sending bare local time strings without a time zone like `09:00` in multi-region channels.

If business logic needs a user's time zone for scheduling, sending individual reminders, or displaying outside Slack, the backend can read the time zone field from the user's Slack profile via the appropriate API and user-read scope. Profile data may be missing or stale; define a business-specified default time zone. There is no need to query user profiles just to render a Slack date token, because Slack already renders it per viewer.

## 6. When All Recipients Must Use the Same Time Zone

Some operational schedules must follow a single unified business time zone, such as a Vietnam team's shift hours or a data center's end-of-day cutoff. In such cases, do not rely solely on Slack date tokens, because tokens render in each viewer's personal time zone.

Format the `Instant` using an explicit `ZoneId` and include the time zone name or UTC offset in the text. Use an IANA zone ID such as `Asia/Ho_Chi_Minh` instead of manually adding a fixed number of hours; `ZoneId` handles DST rules for regions with seasonal clock changes.

```java
ZoneId operationsZone = ZoneId.of("Asia/Ho_Chi_Minh");
DateTimeFormatter formatter = DateTimeFormatter
    .ofPattern("dd/MM/yyyy HH:mm XXX '['VV']'")
    .withZone(operationsZone);

String fixedZoneTime = formatter.format(maintenanceStart);
String message = "Maintenance schedule (operations time): " + fixedZoneTime;
```

Example output looks like `13/12/2026 09:00 +07:00 [Asia/Ho_Chi_Minh]`. Everyone receives the same business time string regardless of their Slack time zone settings. You can combine both approaches if needed: show a Slack date token for the viewer's local time, and add the operations center's time in parentheses.

Do not use `ZoneOffset.ofHours(7)` as a substitute for a time zone in workflows subject to DST or statutory rule changes. A regional `ZoneId` is a better source of rules. If the system runs across multiple environments, put the business time zone in managed configuration rather than reading the server's default time zone.

## 7. Handling Scheduled Times and User-Entered Timestamps

User-entered times are typically local dates/times, such as "09:00 tomorrow in my time zone." The backend must know the user's time zone before converting to an `Instant` for Slack. Parsing `09:00` using the server's time zone can produce wrong results if the application is deployed in another region.

Example converting a local time to an `Instant`:

```java
LocalDateTime requestedLocalTime = LocalDateTime.of(
    2026, 12, 14, 9, 0
);
ZoneId recipientZone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime recipientTime = requestedLocalTime.atZone(recipientZone);
Instant scheduledAt = recipientTime.toInstant();
long slackTimestamp = scheduledAt.getEpochSecond();
```

In systems with DST-observing time zones, a local time may not exist (spring forward) or may occur twice (fall back) during clock transitions. For critical schedules, define a policy for these cases (reject, choose earlier/later offset, or prompt the user to confirm). Once the absolute instant is resolved, store both the `Instant` and the original time zone if local schedule explanation is needed.

When sending individual reminders to each recipient, the same `Instant` can be paired with Slack date tokens so Slack renders in each person's time zone. If the schedule is a shared team schedule in a central time zone, format explicitly with `ZoneId` as shown earlier.

## 8. Common Date/Time Formatting Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Passing milliseconds instead of seconds | Slack misinterprets the timestamp, possibly showing a date far in the future | Use `Instant.getEpochSecond()` |
| Sending local time without a time zone | Recipients misinterpret the time | Convert to `Instant` or state the time zone explicitly |
| Thinking fallback sets display time zone | Viewers still see times in their own Slack time zone | Treat fallback as backup text, not a time zone setting |
| Using only `{time}` for deadlines | Missing date causes confusion across midnight or different local dates | Combine date and time |
| Relying on JVM default time zone | Output varies across local machines, containers, and production | Specify `ZoneId` explicitly |
| Using ambiguous abbreviations like `CST` | Can refer to multiple different time zones | Write IANA zone ID or UTC offset |
| Placing tokens in Block Kit `plain_text` | Tokens may display as raw text | Use a `mrkdwn` text object |
| Assuming everyone read it because Slack shows the right hour | Confuses rendering with acknowledgment | Track user acknowledgment via a separate workflow if needed |

## 9. Testing Formatting and Time Zones

Test timestamp values, Slack formatting strings, and client rendering. A baseline test suite:

| Case | Expected Result |
| --- | --- |
| Standard UTC `Instant` | Epoch seconds match the source instant |
| Timestamp at last second of day | Date displays accurately in each viewer's time zone |
| Same timestamp, two Slack accounts in different zones | Each person sees their corresponding local time |
| Fallback on a client that does not render tokens | Fallback string clearly includes date, time, and time zone |
| `ZoneId.of("Asia/Ho_Chi_Minh")` | Business time carries `+07:00` offset |
| DST region at transition time | Ambiguous/non-existent local time handled per policy |
| Millisecond timestamp passed to helper | Test catches unit mismatch or out-of-range value |
| Block Kit `mrkdwn` | Slack renders date/time tokens |
| Block Kit `plain_text` | Does not rely on Slack tokens for rendering |

In unit tests, use a fixed `Clock` or `Instant` instead of `Instant.now()` for repeatable results. In integration tests, use a test workspace with accounts in different time zones and inspect both desktop and mobile if notifications are used across devices.

## 10. Application Principles

- Store business timestamps as `Instant`/UTC; never use time-zone-less local time as the source of truth.
- Use `<!date^timestamp^token_string|fallback_text>` so Slack automatically displays each viewer's local time.
- Pass Unix timestamps in seconds via `Instant.getEpochSecond()`.
- Pick appropriate date/time tokens; include both date and time for deadlines or critical schedules.
- Write readable fallbacks with an explicit time zone; fallback does not control Slack's time zone.
- When everyone must follow one business time zone, format with an IANA `ZoneId` and state the zone/offset clearly.
- Use `mrkdwn` when Slack formatting is needed in Block Kit; do not rely on tokens in `plain_text`.
- Test recipient time zones, DST transitions, midnight rollovers, and timestamp units.

By separating absolute points in time from local presentation, a Java/Spring application can send a single event to many recipients while each understands the exact time in their region. For shared operational schedules, stating the business time zone keeps the entire team aligned on one timeline.
