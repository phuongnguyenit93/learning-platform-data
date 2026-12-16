# Time, Message Count, and Payload Limits Under Current Methods

## Slack Scheduling Must Comply with API Limits

The Slack Web API allows applications to schedule a message for future posting via the `chat.scheduleMessage` method. For Java/Spring systems, this feature is useful for ticket reminders, maintenance announcements, or notifications ahead of an operational milestone.

A scheduled send has three groups of limits to check independently:

1. **Send time:** `post_at` must be a valid future timestamp within Slack's allowed window.
2. **Number of schedules created:** the method limits how many scheduled messages can be created within a time window per channel.
3. **Content size:** text and each Block Kit component must stay within message API limits.

In addition, the method is still subject to Slack's HTTP rate limits. A request can satisfy timing and payload checks yet still receive HTTP `429` for exceeding rate limits. Conversely, `ok=false` with a time or content error is not always a rate limit.

```mermaid
flowchart TD
    A[Receive schedule request] --> B[Validate post_at timestamp]
    B --> C{Within valid window?}
    C -->|No| X[Reject or ask for another time]
    C -->|Yes| D[Check per-channel schedule quota]
    D --> E{Quota available?}
    E -->|No| Y[Queue and wait for quota]
    E -->|Yes| F[Validate text and Block Kit]
    F --> G{Payload valid?}
    G -->|No| Z[Fix or trim content]
    G -->|Yes| H[chat.scheduleMessage]
    H --> I{HTTP and Slack API response}
    I -->|429| J[Respect Retry-After]
    I -->|ok=false| K[Classify method error]
    I -->|ok=true| L[Save scheduled_message_id]
```

## Time Limits of `chat.scheduleMessage`

`chat.scheduleMessage` accepts `post_at` as a Unix timestamp in seconds. This is the time Slack is asked to post the message, not the time the application created the delivery record.

Per Slack's published limits for scheduled messages, a message can be scheduled up to **120 days in the future**. Times in the past or too far ahead may be rejected with timing errors such as `time_in_past`, `time_too_far`, `time_too_close`, or `invalid_time` depending on the condition and method response. Do not rely on the API automatically adjusting invalid times.

Check current limits in the `chat.scheduleMessage` documentation before releasing, as Slack may update its rules. The application should maintain a safe buffer between the current time and `post_at` rather than scheduling right at the last second. A buffer helps avoid cases where a request reaches Slack after the intended time has passed due to network latency or queuing.

### Unix Timestamps in Java

Do not send `LocalDateTime` directly to Slack. `LocalDateTime` contains no time zone or offset, whereas `post_at` represents an absolute instant.

Given a time defined in the business time zone, convert it to `Instant` and take epoch seconds:

```java
Instant scheduledInstant = ZonedDateTime
    .of(localDateTime, businessZone)
    .toInstant();

long postAt = scheduledInstant.getEpochSecond();
```

The example illustrates basic conversion. In systems scheduling by local time, define clear rules for handling non-existent or duplicate times during daylight saving time (DST) transitions. Use an explicit `ZoneId` such as `Asia/Ho_Chi_Minh`; do not rely on the server's default time zone. If schedules run across regions, store the local time, `ZoneId`, DST handling rule, and resolved `Instant`.

### Validating the Time Range Before Calling Slack

The application should validate the target time against the current clock:

```java
private static final Duration MINIMUM_BUFFER = Duration.ofMinutes(2);
private static final Duration MAX_SCHEDULE_HORIZON = Duration.ofDays(120);

void validatePostAt(Instant postAt, Clock clock) {
    Instant now = clock.instant();

    if (!postAt.isAfter(now.plus(MINIMUM_BUFFER))) {
        throw new IllegalArgumentException(
            "Scheduled time must be sufficiently far in the future"
        );
    }

    if (postAt.isAfter(now.plus(MAX_SCHEDULE_HORIZON))) {
        throw new IllegalArgumentException(
            "Scheduled time exceeds Slack scheduling horizon"
        );
    }
}
```

Two minutes is an operational buffer chosen by the application in this example, not a claim of a Slack-enforced minimum. The 120-day mark is the maximum limit to re-verify against current method documentation. Inject `Clock` so unit tests do not depend on real wall-clock time.

### Recurring Schedules

`chat.scheduleMessage` creates a message posted once at `post_at`; it is not a recurring scheduler like cron. If you need daily, weekly, or periodic maintenance reminders, the application should store the recurrence rule in its database or own scheduler and then create each upcoming send via the Slack API.

For recurring schedules spanning longer than 120 days, do not create a full year of scheduled messages upfront. Keep the recurrence rule in the application and create only occurrences falling within Slack's allowed window. Once an occurrence is posted or cancelled, the scheduler creates the next occurrence per policy.

## Per-Channel Scheduled Message Limits

Slack publishes a limit of at most **30 scheduled messages every 5 minutes per channel**. This is a limit on how many schedules can be created, not the total number of messages a channel can hold overall, and not a guarantee that all messages will post in exact order when schedules are created concurrently.

The application must distinguish three numbers:

- **Schedule creation quota:** how many `chat.scheduleMessage` calls are accepted within the per-channel time window.
- **Method HTTP rate limit:** API rate throttling; exceeding it can return HTTP `429` with a `Retry-After` header.
- **Pending schedule count:** the number of scheduled messages already created that have not yet reached their posting time. Do not infer that the 30/5-minute limit is the maximum total pending schedules in a channel.

Do not partition quota per thread or per worker. If multiple services create schedules for the same channel, they must share a counter. An in-memory limiter inside each JVM does not protect the limit when the application runs multiple instances.

### Throttling with a Sliding Window

For a limit of 30 schedules per 5 minutes/channel, a sliding window can count recently accepted schedule creations. Before sending a new request, the dispatcher checks quota for the key:

`workspace_id + app_id + channel_id + chat.scheduleMessage`

If nearing the threshold, enqueue the delivery and calculate when to re-check as older creation timestamps exit the window. Set the internal threshold safely below Slack's limit to leave headroom for other work and reduce risk from concurrent workers.

For example, the limiter can track scheduling timestamps in a Redis sorted set. A Lua script or atomic operation removes timestamps older than 5 minutes, counts the remainder, and adds a new entry if quota remains. Do not execute `GET` and `SET` separately because two instances could both see remaining quota and exceed the threshold together.

The 30/5-minute limit applies per channel; therefore, a channel at full quota does not necessarily block schedules for another channel. However, channels may still share app/workspace HTTP rate limits or other method limits. Separate buckets by the right scope and honor every 429 response.

### Scheduling Dispatch by Priority

If a rollout needs to create hundreds of reminder schedules across many channels, do not send all requests at once. Place them into a priority queue:

| Level | Example | Dispatch Strategy |
|---|---|---|
| P0 | Reminder before an approved urgent operational event | Prioritize early schedule creation while still respecting quota and deadlines |
| P1 | On-call or urgent ticket owner reminder | Queued after P0, preserving business deadlines |
| P2 | Routine task reminder | Allocate turns based on remaining quota |
| P3 | Periodic digest or report | Batch and schedule during low load |

Priority determines internal processing order, not permission to exceed Slack limits. If a channel's quota is exhausted, P0 must still wait for a valid turn or use a pre-approved fallback channel. Never automatically redirect messages to `#general` or another channel just to bypass quota.

## Payload Limits for Scheduled Messages

A scheduled message is still a Slack message. Content must obey the message API and individual Block Kit element limits; scheduling does not allow a larger payload type.

Common limits to validate include:

| Component | Commonly Published Limit | Implementation Notes |
|---|---:|---|
| Message `text` field | Up to 40,000 characters | Slack may truncate content exceeding the limit; validate upfront |
| Number of blocks in a message | Up to 50 blocks | Split content logically or move details to an enterprise page |
| `mrkdwn` or `plain_text` text object in many blocks | Usually up to 3,000 characters per text object | Check limits specific to each block and object type |
| Header block text | Up to 150 characters | Keep headings concise; do not put long descriptions in headers |
| Section `fields` | Up to 10 fields | Each field has its own limit; avoid stuffing data |
| Actions block | Up to 25 elements | Include only buttons/selects needed for the task |
| Context block | Up to 10 elements | Use for brief metadata such as source and timestamp |

These are common Slack message/Block Kit limits; exact limits vary by element type and are updated by Slack. Before releasing, check current Block Kit and API method documentation for the exact schema in use. Do not assume every block allows 3,000 characters merely because some text objects have that cap.

### Using `text` Fallback When Sending Blocks

When `chat.scheduleMessage` sends Block Kit, include a concise fallback `text` so the notification remains meaningful in push notifications or clients that do not fully render blocks.

Compact payload example:

```json
{
  "channel": "C0123456789",
  "post_at": 1797152400,
  "text": "Maintenance reminder: the Payments service has scheduled maintenance. See runbook for details.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Payments Maintenance Reminder"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Time:* 22:00\n*Scope:* Payments API\n*Action:* Monitor dashboards during the maintenance window."
      }
    }
  ]
}
```

The timestamp in the example only illustrates structure. In real execution, `post_at` must be computed from a validated `Instant`; never copy a sample timestamp into production.

### Trimming Payloads Instead of Arbitrary String Truncation

When a payload is too long, do not cut strings at arbitrary positions, as that can break mrkdwn, JSON, or URLs. Prefer:

- Keeping the title, severity, time, and target requiring action.
- Grouping secondary fields into context or fields if schema allows.
- Moving logs, large tables, and long histories to an authenticated enterprise page.
- Placing a clear link to the authoritative data source.
- Splitting a large report into linked messages or digests per policy.
- Escaping dynamic data and validating each text object before building the payload.

Do not put tokens, long-lived signed URLs, or customer data into a scheduled message merely because recipients will receive it later. A payload accepted by Slack stays in the pending queue and could be delivered after the audience or access permissions have changed.

## Creating Schedules with the Slack SDK for Java

The Slack SDK for Java provides a method corresponding to `chat.scheduleMessage`. Example:

```java
public ScheduledSlackMessage schedule(
        String channelId,
        Instant postAt,
        String text) throws IOException, SlackApiException {

    validatePostAt(postAt, clock);

    ChatScheduleMessageResponse response = methods.chatScheduleMessage(request -> request
        .channel(channelId)
        .postAt(postAt.getEpochSecond())
        .text(text)
    );

    if (!response.isOk()) {
        throw new SlackScheduleException(response.getError());
    }

    return new ScheduledSlackMessage(
        response.getChannel(),
        response.getScheduledMessageId(),
        postAt
    );
}
```

`methods` is created from the bot token of the right Slack app installation. The token needs the appropriate write scope, usually `chat:write`, and the bot must have access to the target channel. Accessor names and response types may vary by SDK version; pin the library version and check the corresponding generated API.

A successful response provides `scheduled_message_id` for managing the schedule. This is **not** the `ts` of the message after posting. Before the message actually appears, the application should store `scheduled_message_id`, `channel`, and `post_at`; once Slack posts the message, retrieve `ts` via an event or appropriate read API if you need to manage the posted message's lifecycle.

### Durable Schedule Storage

Do not store schedules solely in a JVM `ScheduledExecutorService`. If the process restarts, in-memory schedules can be lost and the application will not know whether Slack accepted a schedule.

An internal record may include:

| Field | Purpose |
|---|---|
| `delivery_id` | Internal job ID |
| `event_id` | Stable source event ID |
| `workspace_id` | Target workspace |
| `channel_id` | Recipient channel |
| `requested_at` | Request creation timestamp |
| `post_at` | Expected Slack posting time, stored as Instant/UTC |
| `scheduled_message_id` | Schedule ID returned by Slack |
| `status` | `PENDING`, `SCHEDULING`, `SCHEDULED`, `CANCELLED`, `POSTED`, `UNKNOWN`, or `FAILED` |
| `payload_version` | Formatter/schema version that generated the content |
| `attempt_count` | Number of API calls |

Write the delivery to the outbox/database before calling Slack. After an `ok=true` response, save `scheduled_message_id` in a separate transaction. If Slack created the schedule but the database fails before saving the ID, transition the record to `UNKNOWN` and reconcile before calling again to avoid creating two schedules for the same event.

There is no atomic distributed transaction between the database and the Slack API. A unique constraint on workspace, event ID, reminder type, and occurrence prevents creating duplicate delivery records, but does not by itself prevent Slack from receiving two `chat.scheduleMessage` calls if the first response is lost.

## Cancelling and Inspecting Created Schedules

### Cancelling Before the Message Is Posted

Use `chat.deleteScheduledMessage` with `channel` and `scheduled_message_id` to cancel an unposted schedule. Note that this method cancels a scheduled message; it is not `chat.delete`, which is for messages already posted in a channel.

SDK example:

```java
ChatDeleteScheduledMessageResponse response =
    methods.chatDeleteScheduledMessage(request -> request
        .channel(channelId)
        .scheduledMessageId(scheduledMessageId)
    );

if (!response.isOk()) {
    throw new SlackScheduleException(response.getError());
}
```

If posting time has arrived or the schedule no longer exists, Slack may return a corresponding error. In that case, check state before deciding whether to use `chat.delete` on the posted message; do not retry a cancel command in an infinite loop.

### Listing Created Schedules

`chat.scheduledMessages.list` lets the application retrieve scheduled messages by channel or supported method scope. Use it to reconcile schedules when the database failed to persist the response, verify whether a schedule still exists, and detect orphaned schedules.

When reconciling, compare workspace, channel, `post_at` time, content/reference, and `scheduled_message_id` if known. If the API returns a cursor, handle pagination. Do not assume the first page contains every schedule.

### Changing Time or Content

If a user changes the time or content of a schedule, the safe workflow is typically:

1. Identify the old schedule by `channel` and `scheduled_message_id`.
2. Delete the old schedule using `chat.deleteScheduledMessage` if it is still pending.
3. Create a new scheduled message with the validated `post_at` and payload.
4. Store the new schedule ID and link it to the same internal event/occurrence.
5. If deletion succeeds but creating the new schedule fails, keep state awaiting recreation; do not assume the old schedule still exists.

Do not use `chat.update` as if it edits an unposted scheduled message. `chat.update` is for existing messages; pending schedules must be managed using the corresponding scheduled message methods.

## Handling Rate Limits and Method Errors

Scheduled messages have per-channel creation limits and remain subject to Slack Web API rate limits. When receiving HTTP `429`, read the `Retry-After` header, store the retry time, and send no further requests within the throttled bucket scope until that time.

Error categories to distinguish:

| Error or Response | Possible Cause | Handling |
|---|---|---|
| `time_in_past` | `post_at` has already passed | Recompute timestamp or mark occurrence expired |
| `time_too_far` | Exceeds maximum scheduling window | Hold distant occurrences in the internal scheduler and schedule only once inside the valid window |
| `time_too_close` / `invalid_time` | Timestamp fails method rules or format | Check epoch seconds, time zone, and buffer |
| `channel_not_found` | Wrong channel ID or token cannot access target | Check workspace, installation, and destination registry |
| `not_in_channel` | Bot has not joined the channel when membership is required | Verify channel and invite bot per policy |
| `missing_scope` / `invalid_auth` | Token lacks permissions or is invalid | Fix OAuth scope/credentials; do not retry an unchanged request |
| `msg_too_long` / `invalid_blocks` | Payload exceeds limits or has invalid schema | Trim and validate payload before recreating schedule |
| HTTP `429` | Rate limit | Honor `Retry-After` and per-channel schedule creation quota |
| HTTP `5xx` or timeout | Transient error or undetermined outcome | Reconcile schedule before retrying if the request may have been accepted |

Specific error names may vary by method and API version. Rely on actual responses and current Slack documentation; do not treat this table as an exhaustive list.

### Separating Posting Time from Retry Time

Two time fields are often confused:

- `post_at`: the time Slack will post the message if the schedule is created successfully.
- `next_attempt_at`: the time the application is allowed to call the API again after a rate limit or transient error.

If `chat.scheduleMessage` gets a 429, do not overwrite `post_at` with `Retry-After`. Keep the desired business time intact, set `next_attempt_at` after the cooldown, and retry creating the schedule. If that time has already passed or is too close when retrying, re-evaluate the occurrence per policy rather than sending an incorrectly timed schedule.

### Timeout During Schedule Creation

If a request times out after sending, Slack may have created the scheduled message while the application failed to receive `scheduled_message_id`. Retrying immediately may create a second schedule.

Mark `UNKNOWN`, use `chat.scheduledMessages.list` to look for a matching schedule if permissions and reliable matching data are available, and save the ID if the exact schedule is found. If unverifiable, apply the at-most-once/at-least-once policy chosen for that notification type; do not claim the method automatically deduplicates without an idempotency guarantee published by Slack.

## Example Scheduling Service in Spring

The service should validate timing and content before calling Slack, then persist the schedule ID and status:

```java
@Service
public class SlackSchedulingService {
    private final MethodsClient methods;
    private final Clock clock;
    private final ScheduledDeliveryRepository repository;

    public SlackSchedulingService(
            MethodsClient methods,
            Clock clock,
            ScheduledDeliveryRepository repository) {
        this.methods = methods;
        this.clock = clock;
        this.repository = repository;
    }

    public void schedule(ScheduledDelivery delivery) throws IOException {
        Instant postAt = delivery.postAt();
        validatePostAt(postAt, clock);
        validatePayload(delivery.text(), delivery.blocks());

        repository.markScheduling(delivery.id());

        try {
            ChatScheduleMessageResponse response = methods.chatScheduleMessage(request -> request
                .channel(delivery.channelId())
                .postAt(postAt.getEpochSecond())
                .text(delivery.text())
            );

            if (!response.isOk()) {
                repository.markFailed(delivery.id(), response.getError());
                return;
            }

            repository.markScheduled(
                delivery.id(),
                response.getChannel(),
                response.getScheduledMessageId(),
                postAt
            );
        } catch (SlackApiException e) {
            repository.recordApiFailure(delivery.id(), e);
            throw e;
        } catch (IOException e) {
            repository.markUnknown(delivery.id(), "SCHEDULE_RESPONSE_NOT_RECEIVED");
            throw e;
        }
    }
}
```

This is an illustrative skeleton. You need to add HTTP `429` and `Retry-After` classification, handling of database errors when saving `scheduled_message_id`, shared quota checks, and timeout reconciliation. Do not catch all exceptions and mark `FAILED`, because the request may have been accepted by Slack. In production code, also pass `blocks` using the builder method appropriate for your SDK version and validate the schema before sending.

## Testing Time, Count, and Payload Limits

Unit tests should verify time boundaries using a fake `Clock`:

- Past times are rejected before calling Slack.
- Times too close to now are rejected per the internal buffer.
- Times within the valid window convert accurately to epoch seconds.
- Times beyond 120 days are rejected or retained in the internal scheduler.
- Schedules across DST are resolved per configured time zone policy.

Per-channel quota tests:

- Multiple workers scheduling to the same channel do not exceed the 30/5-minute window.
- Two different channels have separate buckets.
- Two instances sharing a Redis/database limiter do not issue permits past the threshold.
- Upon receiving 429, all workers sharing that bucket honor `Retry-After`.
- After cooldown, the dispatcher paces dispatches rather than creating a simultaneous burst.

Payload tests:

- `text` near and exceeding the 40,000-character limit.
- Messages with exactly 50 blocks and payloads exceeding 50 blocks.
- Section text, header, fields, actions, and context obey their respective limits.
- Invalid Block Kit JSON schemas are caught before calling Slack.
- Fallback `text` still summarizes the message when blocks are not rendered.
- Unicode data, emojis, and mrkdwn characters are handled accurately when measuring length.

Schedule lifecycle tests:

- `ok=true` saves `scheduled_message_id`, channel, and `post_at`.
- `ok=false` does not mark `SCHEDULED`.
- Cancelling before posting time uses the right `scheduled_message_id`.
- Timeouts where Slack may have created the schedule lead to `UNKNOWN` and reconciliation rather than blind retry.
- Posted schedules are distinguished from pending scheduled messages.
- Rescheduling creates a new schedule only after cancelling the old schedule succeeds.

## Pre-Release Checklist

- [ ] `post_at` is converted from `Instant` to Unix epoch seconds.
- [ ] Past, too-close, and maximum 120-day checks are in place.
- [ ] Recurring schedules are managed in the internal scheduler; Slack only receives individual occurrences.
- [ ] A shared limiter keyed by workspace/app/channel enforces schedule creation quota.
- [ ] The limit of 30 scheduled messages in 5 minutes per channel is not exceeded.
- [ ] HTTP 429 is handled explicitly and honors `Retry-After`.
- [ ] `text` payload, block count, and per-element Block Kit limits are validated.
- [ ] Concise fallback `text` is provided when sending blocks.
- [ ] `scheduled_message_id` is saved and never confused with the posted message's `ts`.
- [ ] Appropriate `SCHEDULING`, `SCHEDULED`, `CANCELLED`, `POSTED`, and `UNKNOWN` states exist.
- [ ] Schedule cancellation uses `chat.deleteScheduledMessage`; posted messages use the regular message lifecycle.
- [ ] Timeouts during schedule creation are reconciled before retrying.
- [ ] Schedules, time zones, and DST rules are persisted explicitly.
- [ ] Unit/integration tests cover timing, quota, payload, cancellation, and error responses.

## Conclusion

`chat.scheduleMessage` requires checking `post_at`, per-channel schedule creation quota, and payload size concurrently. Slack publishes a maximum 120-day horizon and a limit of 30 scheduled messages in 5 minutes per channel; these limits are distinct from HTTP rate limits and must be re-verified against current method documentation. Use Unix timestamps in seconds from `Instant`, store the business time zone, validate text/Block Kit before calling the API, and store `scheduled_message_id` separately from the posted message's `ts`. When receiving 429, honor `Retry-After`; on timeout, reconcile schedules before retrying to avoid duplicate schedules. Organizing the system this way lets a Java/Spring application schedule accurately, keep payloads valid, and coordinate high notification volumes without exceeding Slack limits.
