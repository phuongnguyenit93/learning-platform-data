# Storing `scheduled_message_id` Separately from Posted Message `ts`

## 1. Two Identifiers Belonging to Two Different Stages

Slack supports scheduling a message for future delivery via the `chat.scheduleMessage` Web API. When Slack accepts the schedule, the response returns `scheduled_message_id`. Only when the scheduled time arrives does Slack post the message into the conversation, and that posted message has its own `ts`.

These two values are not interchangeable:

- **`scheduled_message_id`** identifies a pending entry in Slack's scheduled messages queue. The application uses it to look up or cancel the schedule before the message is posted.
- **`ts`** identifies the actual message after Slack posts it into a channel or DM. The application uses it to reply in a thread, update, delete, or retrieve a permalink for the existing message.

Therefore, when persisting a scheduled send, keep separate columns for `scheduled_message_id` and `message_ts`. Immediately after scheduling succeeds, you may already have `scheduled_message_id` while `message_ts` is not yet present. Only after the message is posted and the application captures the message event or looks up the message should `message_ts` be populated.

## 2. Lifecycle of a Scheduled Message

The basic flow has two stages:

1. The application calls `chat.scheduleMessage` with `channel`, content, and `post_at`.
2. Slack confirms the schedule with `scheduled_message_id`.
3. While waiting, the application can list or cancel the schedule using the scheduled messages APIs.
4. When the scheduled time arrives, Slack posts the message to the conversation.
5. The posted message has a normal `ts` just like a message sent with `chat.postMessage`.
6. The application saves `ts` to manage the existing message.

```mermaid
sequenceDiagram
    participant App as Java/Spring app
    participant API as Slack Web API
    participant Queue as Slack scheduled queue
    participant Channel as Slack conversation
    App->>API: chat.scheduleMessage(channel, text, post_at)
    API->>Queue: Create scheduled item
    API-->>App: ok=true, scheduled_message_id
    Note over App: Save scheduled_message_id; message_ts not yet available
    Queue->>Channel: Post message when due
    Channel-->>App: message event with channel and ts
    Note over App: Save message_ts separately from scheduled_message_id
```

A scheduled message is a one-time scheduled send. If daily or weekly notifications are needed, the application still needs its own scheduler to create the next scheduled occurrence after each cycle or after confirming the previous one has been processed.

## 3. `chat.scheduleMessage` Response Is Not `chat.postMessage` Response

Example request:

```http
POST https://slack.com/api/chat.scheduleMessage
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json; charset=utf-8

{
  "channel": "C012ABCDEF",
  "text": "System maintenance starts in 15 minutes.",
  "post_at": 1797156000
}
```

`post_at` is a Unix timestamp in seconds. Example successful response:

```json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "scheduled_message_id": "Q1298393284",
  "post_at": "1797156000",
  "message": {
    "text": "System maintenance starts in 15 minutes.",
    "type": "delayed_message",
    "subtype": "bot_message"
  }
}
```

The response confirms a scheduled item was created. `message` in the response describes the pending content; it is not a message that has appeared in the channel and does not provide the final message's `ts`. Do not assign `scheduled_message_id` into the `ts` column, and do not fabricate a `ts` by turning `post_at` into a string.

When calling `chat.postMessage` directly, Slack returns the `channel` and `ts` of the newly created message. With `chat.scheduleMessage`, the response returns `scheduled_message_id` and `post_at`; the message timestamp only appears when the message is actually posted.

## 4. Distinguishing Fields to Persist

| Field | Suggested Storage Type | When Populated | What Is It Used For? |
|---|---|---|---|
| `channel_id` | `VARCHAR` | When creating the delivery | Target conversation |
| `scheduled_message_id` | `VARCHAR` | After `chat.scheduleMessage` returns `ok: true` | Cancelling or reconciling the pending schedule |
| `post_at` | `BIGINT` or UTC timestamp | When creating the schedule | Time Slack is expected to post the message |
| `message_ts` | `VARCHAR` | After the message has been posted and captured | Identifier of the actual message |
| `thread_ts` | `VARCHAR`, nullable | When the schedule is created as a reply or has thread context | Timestamp of the thread's parent message |
| `status` | Enum or `VARCHAR` | Throughout the lifecycle | Tracking schedule and message status |
| `event_id` | `VARCHAR`/UUID | From business logic | Linking to the source event |
| `delivery_id` | UUID | When creating the delivery | Identifying the delivery attempt in the application |

`scheduled_message_id` is an opaque string issued by Slack. Store it verbatim; do not parse numeric parts, do not assume anything about the `Q` prefix, and do not convert it into a timestamp type. `message_ts` should also be stored as a string because it is a Slack message identifier, even though it looks like a Unix timestamp with a decimal part.

`post_at` and `message_ts` look similar to timestamps but mean different things. `post_at` is the planned send time, whereas `message_ts` is the ID of an already-created message in a conversation.

## 5. Example Schema for Schedules and Messages

You can store the Slack schedule and the actual message in the same table if the lifecycle is simple:

```sql
CREATE TABLE slack_scheduled_delivery (
    delivery_id           UUID PRIMARY KEY,
    event_id              VARCHAR(160) NOT NULL,
    idempotency_key       VARCHAR(400) NOT NULL UNIQUE,
    workspace_id          VARCHAR(80) NOT NULL,
    channel_id            VARCHAR(80) NOT NULL,
    scheduled_message_id  VARCHAR(120),
    post_at_epoch_seconds BIGINT NOT NULL,
    message_ts            VARCHAR(40),
    thread_ts             VARCHAR(40),
    status                VARCHAR(32) NOT NULL,
    template_id           VARCHAR(120),
    template_version      INTEGER,
    created_at            TIMESTAMPTZ NOT NULL,
    updated_at            TIMESTAMPTZ NOT NULL,
    posted_at             TIMESTAMPTZ,
    cancelled_at          TIMESTAMPTZ,
    last_error_code       VARCHAR(120)
);

CREATE UNIQUE INDEX uq_slack_scheduled_id
    ON slack_scheduled_delivery (workspace_id, channel_id, scheduled_message_id)
    WHERE scheduled_message_id IS NOT NULL;

CREATE UNIQUE INDEX uq_slack_posted_message
    ON slack_scheduled_delivery (workspace_id, channel_id, message_ts)
    WHERE message_ts IS NOT NULL;
```

Two separate indexes protect the two identifier types at their proper scopes. `message_ts` is only unique within a conversation; therefore, combine it with `channel_id` when creating a uniqueness key. `scheduled_message_id` is stored with workspace and channel to avoid mismatched reconciliation across installations.

If the system records multiple attempts or requires detailed auditing, `slack_scheduled_delivery` and an attempt history table can be separated. Regardless of schema, never use one ambiguous `slack_message_id` column to store a schedule ID at one point and a message timestamp at another.

## 6. Creating Scheduled Messages with the Java Slack SDK

The Java Slack SDK provides `MethodsClient.chatScheduleMessage(...)`. Example:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatScheduleMessageResponse;

import java.time.Duration;
import java.time.Instant;

public record ScheduledDelivery(
    String eventId,
    String channelId,
    String scheduledMessageId,
    long postAtEpochSeconds
) {}

public interface ScheduledDeliveryRepository {
    ScheduledDelivery saveScheduled(
        String eventId,
        String channelId,
        String scheduledMessageId,
        long postAtEpochSeconds
    );
}

public class SlackScheduleService {
    private final MethodsClient methods;
    private final ScheduledDeliveryRepository repository;

    public SlackScheduleService(
            MethodsClient methods,
            ScheduledDeliveryRepository repository) {
        this.methods = methods;
        this.repository = repository;
    }

    public ScheduledDelivery schedule(
            String channelId,
            String text,
            Instant scheduledAt,
            String eventId) throws Exception {

        Instant now = Instant.now();
        if (!scheduledAt.isAfter(now)) {
            throw new IllegalArgumentException("Scheduled time must be in the future");
        }
        if (scheduledAt.isAfter(now.plus(Duration.ofDays(120)))) {
            throw new IllegalArgumentException("Slack scheduling is limited to 120 days");
        }

        long postAt = scheduledAt.getEpochSecond();

        ChatScheduleMessageResponse response = methods.chatScheduleMessage(request -> request
            .channel(channelId)
            .text(text)
            .postAt(postAt)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack schedule rejected: " + response.getError()
            );
        }

        String scheduledMessageId = response.getScheduledMessageId();
        if (scheduledMessageId == null || scheduledMessageId.isBlank()) {
            throw new IllegalStateException(
                "Slack acknowledged schedule without scheduled_message_id"
            );
        }

        return repository.saveScheduled(
            eventId,
            channelId,
            scheduledMessageId,
            postAt
        );
    }
}
```

`ScheduledDeliveryRepository` is an application-defined interface. The example highlights the key point: extract `scheduled_message_id` from the response and save it separately; do not read `response.getTs()` because a schedule response is not a `chat.postMessage` response.

In production, create a `SCHEDULING` record before calling Slack and update it to `SCHEDULED` after receiving the response. If Slack created the schedule but the database failed to persist the response, transition the delivery into a reconciliation state rather than immediately calling schedule again.

## 7. Cancelling a Schedule with the Java Slack SDK

When an operator cancels a pending schedule, pass the schedule ID into `scheduledMessageId`:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatDeleteScheduledMessageResponse;

public void cancel(
        MethodsClient methods,
        String channelId,
        String scheduledMessageId) throws Exception {

    ChatDeleteScheduledMessageResponse response = methods.chatDeleteScheduledMessage(request -> request
        .channel(channelId)
        .scheduledMessageId(scheduledMessageId)
    );

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack scheduled-message cancellation failed: " + response.getError()
        );
    }
}
```

After the response confirms `ok: true`, update the delivery to `CANCELLED`. If Slack returns `invalid_scheduled_message_id`, the schedule may have already been deleted, already posted, or entered the window where cancellation is no longer allowed. Reconcile state before attempting other operations.

## 8. Converting Local Time to `post_at`

Slack requires `post_at` to be a Unix timestamp in seconds. Convert a timestamp with an explicit time zone into an `Instant`, then take `getEpochSecond()`.

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;

LocalDateTime localScheduleTime = LocalDateTime.of(2026, 12, 15, 9, 0);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant scheduledAt = localScheduleTime.atZone(zone).toInstant();

long postAt = scheduledAt.getEpochSecond();
```

Do not convert `LocalDateTime` directly to epoch because it has no time zone. A time like `09:00` can represent different UTC instants depending on region. Store both the UTC instant and the business time zone if users create schedules by local time.

Do not use `toEpochMilli()` for `post_at`; the API expects seconds, not milliseconds. Passing milliseconds causes Slack to interpret it as a timestamp far beyond limits and may return `time_too_far`.

## 9. Slack Scheduling Limits and Constraints

According to current Slack documentation:

- Messages can be scheduled up to **120 days** in the future.
- No more than **30 messages can be scheduled within the same 5-minute window for the same channel**; exceeding the limit can return `restricted_too_many`.
- `post_at` must be a valid future timestamp; past times can return `time_in_past`.
- The channel must be a public channel, private channel, or DM that the token has permission to post to.
- The bot token requires the `chat:write` scope and access to the target conversation.

Do not treat the 120-day limit as a recurring schedule. For recurrence extending further out, the application must create individual schedules within Slack's allowed window. If many notifications share the same channel and timestamp, stagger timestamps or batch content per policy to avoid `restricted_too_many`.

## 10. Saving `scheduled_message_id` Immediately After Slack Confirms

After an `ok: true` response, the application must store at least:

- `workspace_id` and `channel_id`.
- `scheduled_message_id` verbatim.
- `post_at` confirmed by Slack.
- `event_id`, `delivery_id`, and internal idempotency key.
- `status = SCHEDULED`.
- Content/template version or payload reference per retention policy.

Do not populate `message_ts` at this time. Set `message_ts = NULL` to signify that the message has not yet been posted or the application has not yet captured the actual timestamp.

Example record:

| Field | Illustrative Value |
|---|---|
| `delivery_id` | `8d7b...` |
| `event_id` | `evt-maint-2026-120` |
| `channel_id` | `C012ABCDEF` |
| `scheduled_message_id` | `Q1298393284` |
| `post_at_epoch_seconds` | `1797156000` |
| `message_ts` | `NULL` |
| `status` | `SCHEDULED` |

When the message appears, update `message_ts` and `posted_at`, and transition status to `POSTED`. Do not delete `scheduled_message_id` immediately upon posting; keep it for auditing and historical reconciliation, while marking it no longer usable for cancelling the posted message.

## 11. Capturing `ts` After Slack Posts the Message

Once a scheduled message is posted, it becomes a normal message in the conversation and has a `ts`. The timestamp can be captured through approaches fitting the architecture:

1. **Events API:** subscribe to the message event matching the conversation type and required permissions, receiving `channel` and `ts` for the new message. For example, public channels use `message.channels`, private channels use `message.groups`, and DMs use the corresponding event. Verify the app has access to the conversation and test receiving messages created by the app itself in the target workspace.
2. **Conversation history lookup:** use `conversations.history` or an appropriate read API to search for the message in the channel around `post_at`; requires the corresponding scopes and access rights.
3. **Reconciliation process:** if an event is missed or a webhook event is not processed, a worker can look up the message by channel, time, and application correlation markers.

The message event provides `channel` and `ts`. However, do not assume the event always carries `scheduled_message_id` for automatic linking back to the schedule record. Design explicit correlation upfront.

Because `chat.scheduleMessage` currently carries a warning in documentation that messages may fail to post if the `metadata` parameter is used, do not rely on metadata to link schedules until Slack documentation confirms this issue is resolved. A practical approach is adding a short application reference code into the content or a context block, or matching by channel, timestamp, normalized content, and sender. If the message cannot be uniquely identified, leave it in a reconciliation state rather than assigning the wrong `ts`.

When receiving a message event, save the Events API `event_id` to prevent duplicate processing. A unique key `(workspace_id, channel_id, message_ts)` prevents storing the same message twice if events are redelivered or processed concurrently by workers.

## 12. Listing Pending Schedules with `chat.scheduledMessages.list`

`chat.scheduledMessages.list` returns pending scheduled messages. Results can be filtered by `channel`, `oldest`/`latest` time range, and paginated via cursor.

Example response:

```json
{
  "ok": true,
  "scheduled_messages": [
    {
      "id": "Q1298393284",
      "channel_id": "C012ABCDEF",
      "post_at": 1797156000,
      "date_created": 1797069600,
      "text": "System maintenance starts in 15 minutes."
    }
  ],
  "response_metadata": {
    "next_cursor": ""
  }
}
```

In the list response, the `id` field is the scheduled item identifier matching the stored `scheduled_message_id`. Match it alongside `channel_id` and `post_at`; do not confuse this `id` with the `ts` of a posted message.

The list API returns pending schedules. If an ID no longer appears, that alone does not prove the message was posted: the schedule might have been cancelled or reached its due time. Use the Events API or conversation history lookup to confirm the actual message.

When using cursors, continue reading until `next_cursor` is empty if you need to reconcile all results in scope. Do not assume the first page holds every pending schedule.

## 13. Cancelling a Scheduled Message Before Posting

To cancel a schedule, call `chat.deleteScheduledMessage` with `channel` and `scheduled_message_id`:

```http
POST https://slack.com/api/chat.deleteScheduledMessage
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json

{
  "channel": "C012ABCDEF",
  "scheduled_message_id": "Q1298393284"
}
```

The API returns `ok: true` if the schedule is removed from the queue. The application then transitions the delivery to `CANCELLED` and records `cancelled_at`.

Important limitations to know:

- `chat.deleteScheduledMessage` only deletes pending schedules before posting.
- Slack does not allow deleting an already-posted schedule or a schedule due to be posted within 60 seconds of the delete request; `invalid_scheduled_message_id` may be returned.
- The API requires both `channel` and `scheduled_message_id`; do not pass `message_ts` into this field.

If the schedule has already been posted and you want to delete the actual message, use `chat.delete` with `channel` and `ts`, along with the required permissions. The two delete operations are distinct because they act on two different entities.

## 14. Updating the Content of a Schedule

Slack does not provide a direct edit operation for the content of a pending scheduled item in the normal workflow. The way to handle it is:

1. Call `chat.deleteScheduledMessage` with the old `scheduled_message_id`.
2. Confirm the `ok: true` response.
3. Create a new schedule with `chat.scheduleMessage` using the new content or `post_at`.
4. Save the new `scheduled_message_id` and keep the old ID's history in `CANCELLED` status.

Do not overwrite the old ID with the new ID without keeping an audit trail. If the delete step fails because the schedule has already posted or is close to due time, reconcile the actual message before creating a new schedule to avoid duplicate sends.

Once the message has been posted, `chat.update` can be used with `channel` and `ts` if you need to edit the existing message's content and the token has appropriate permissions. At that point, the update operation uses `ts`, not `scheduled_message_id`.

## 15. State Machine for Scheduled Deliveries

An application state machine can use the following states:

| Status | Meaning | Common Transitions |
|---|---|---|
| `SCHEDULING` | Application recorded the request but has no Slack confirmation yet | `SCHEDULED`, `FAILED`, `UNKNOWN` |
| `SCHEDULED` | Slack confirmed the schedule and the application saved `scheduled_message_id` | `POSTED`, `CANCELLED`, `UNKNOWN` |
| `POSTED` | Message appeared and the application saved `message_ts` | `UPDATED`, `DELETED` if business logic performs them |
| `CANCELLED` | Schedule was cancelled before posting | Terminal state |
| `FAILED` | Slack rejected schedule creation or non-retryable configuration error | Fix cause and create a new delivery per policy |
| `UNKNOWN` | Timeout or lost response leaving unclear whether Slack created the schedule | Reconcile to determine `SCHEDULED`, `POSTED`, `CANCELLED`, or `FAILED` |

`SCHEDULED` does not mean the message was sent. Only `POSTED` indicates the message has appeared and its `ts` has been recorded. `CANCELLED` is cancelling a schedule; `DELETED` is deleting a posted message. Do not use a single `CANCELLED` state to represent both actions.

```mermaid
stateDiagram-v2
    [*] --> SCHEDULING
    SCHEDULING --> SCHEDULED: Slack ok and schedule ID saved
    SCHEDULING --> FAILED: Slack rejected
    SCHEDULING --> UNKNOWN: Timeout / unclear response
    SCHEDULED --> POSTED: Message event received and ts saved
    SCHEDULED --> CANCELLED: deleteScheduledMessage ok
    SCHEDULED --> UNKNOWN: Missed event / needs reconciliation
    UNKNOWN --> SCHEDULED: Pending schedule found
    UNKNOWN --> POSTED: Posted message found
    UNKNOWN --> CANCELLED: Cancellation confirmed
    POSTED --> UPDATED: chat.update succeeded
    POSTED --> DELETED: chat.delete succeeded
    CANCELLED --> [*]
    FAILED --> [*]
```

## 16. Handling Timeouts During Schedule Creation

A difficult case happens when the application sends `chat.scheduleMessage`, Slack creates the schedule, but the response is lost before the application saves `scheduled_message_id`. If retried immediately, the application may create two schedules with the same content and timestamp.

Handle it as an undetermined outcome:

1. Create a delivery record with an idempotency key before calling Slack.
2. Record `SCHEDULING` state and the active attempt.
3. Call `chat.scheduleMessage`.
4. If the response succeeds, save `scheduled_message_id` and transition to `SCHEDULED`.
5. If it times out or the process dies before saving the response, transition to `UNKNOWN` when possible.
6. Call `chat.scheduledMessages.list` to search for a matching schedule by channel, `post_at`, and content/correlation marker.
7. If a unique match is found, save the ID and transition to `SCHEDULED`.
8. If past due time, check message history or the Events API to determine whether the message was posted.
9. If multiple matches exist or a unique match cannot be established, do not auto-reschedule; route to reconciliation.

Slack does not provide a custom idempotency key for `chat.scheduleMessage` in this API contract. A database unique constraint only prevents the application from creating two logical deliveries; it does not make Slack deduplicate two received schedule requests.

## 17. Do Not Use `scheduled_message_id` for Normal Message Operations

After the message is posted, use `channel` together with `ts` for message operations:

| Need | API | Identifier to Use |
|---|---|---|
| Cancel schedule before posting | `chat.deleteScheduledMessage` | `channel` + `scheduled_message_id` |
| List pending schedules | `chat.scheduledMessages.list` | Filterable by `channel`; response returns schedule `id` |
| Reply in thread after posting | `chat.postMessage` | `channel` + `thread_ts` of parent message |
| Update posted message | `chat.update` | `channel` + `ts` |
| Delete posted message | `chat.delete` | `channel` + `ts` |
| Get permalink | `chat.getPermalink` | `channel` + `message_ts` |

Do not pass `scheduled_message_id` into `thread_ts`, `chat.update`, `chat.delete`, or `chat.getPermalink`. Slack will not treat a schedule ID as a message timestamp.

If scheduling a reply into a thread, `thread_ts` must be the real `ts` of an existing parent message. An unposted schedule does not yet have a future message's `ts` to serve as parent for another schedule. You cannot use one schedule's `scheduled_message_id` as `thread_ts` for the next schedule.

## 18. `metadata` and Linking Schedules with Internal Events

Normally, message metadata can help applications link business events to Slack messages. However, `chat.scheduleMessage` documentation currently warns that scheduled messages will not be posted if the `metadata` parameter is used.

Therefore:

- Do not add `metadata` to `chat.scheduleMessage` assuming it behaves like `chat.postMessage`.
- Use `event_id` and `delivery_id` in the application database to manage schedules.
- If correlation is needed when receiving message events, a non-sensitive reference code can be added to the text or a context block per product design.
- Alternatively, match by channel, timestamp, normalized content, and app identity; if not confident enough, keep `UNKNOWN`.
- Re-check Slack documentation before changing metadata usage, as this warning may be updated in the future.

Do not place tokens, customer information, or confidential data into visible reference codes inside messages.

## 19. Security and Access Control

A scheduled message will be posted into the specified conversation. Members with access to view the conversation can read its content once the message appears. Scheduling does not create a private storage area outside the channel.

Principles to maintain:

- Use a bot token with the `chat:write` scope and access to the required channel.
- Only schedule into routed and approved channels.
- Verify the audience at schedule creation time; consider that channel membership or composition may change before `post_at`.
- Do not store tokens or webhook URLs inside schedule records.
- Do not place secrets into text, blocks, URLs, or correlation codes.
- If scheduling into Slack Connect, use content approved for external partners.
- When a schedule is no longer appropriate, cancel via `scheduled_message_id` before the cutoff where Slack no longer allows cancellation.

Access permissions may change while waiting. Successfully creating a schedule does not guarantee all recipients will still be channel members when the message is posted.

## 20. Testing Schedule IDs and Message Timestamps

Tests should confirm the two identifiers are never mixed:

1. `chat.scheduleMessage` returns `ok: true`; save `scheduled_message_id` and leave `message_ts` null.
2. `scheduled_message_id` is stored verbatim as a string.
3. `post_at` is converted from a zoned timestamp to epoch seconds, not milliseconds.
4. `chat.scheduleMessage` returns `ok: false`; delivery does not transition to `SCHEDULED`.
5. When a message event arrives, save `channel` and `ts` into `message_ts`, keeping `scheduled_message_id` intact.
6. Duplicate Events API deliveries do not create two message records because of the `(workspace_id, channel_id, ts)` key.
7. `chat.deleteScheduledMessage` uses the schedule ID; `chat.delete` uses message `ts`.
8. Using a schedule ID as `thread_ts` is disallowed.
9. Updating a schedule uses the cancel-then-reschedule workflow; history of the old ID is retained.
10. Timeouts where Slack may have accepted the schedule transition to `UNKNOWN` rather than blindly retrying.
11. `chat.scheduledMessages.list` is paginated and treated strictly as a list of pending schedules.
12. Schedules firing within the next 60 seconds are not assumed to cancel successfully.
13. Posted messages have `ts` and can be queried or have permalinks retrieved via the appropriate APIs.
14. Metadata is not sent on scheduled messages while Slack's warning about messages failing to post remains in effect.

Use a test workspace and channel, schedule for the near future, and verify both before and after posting. Mock APIs can test parsers and database mapping, while integration tests should verify actual Slack behavior.

## 21. End-to-End Example: Maintenance Reminder

Suppose the system needs to announce upcoming maintenance. The application creates a delivery with `event_id = maintenance-2026-120`, selects channel `C012ABCDEF`, and computes `post_at` from the local time chosen by the operator.

After calling `chat.scheduleMessage`, Slack returns `scheduled_message_id = Q1298393284`. The application persists the schedule ID and `post_at` with status `SCHEDULED`, while `message_ts` remains null. If the operator reschedules before due time, the application cancels via `chat.deleteScheduledMessage`, then creates a new schedule and persists the new schedule ID.

At maintenance time, Slack posts the message. The Events API sends a message event containing `channel` and `ts`. The notification service matches the correlation marker, updates the record with `message_ts`, and transitions to `POSTED`. From this point forward, if content needs editing or the message needs deleting, the application uses `chat.update` or `chat.delete` with `ts`.

```mermaid
flowchart TD
    A[Create maintenance event] --> B[Compute post_at from timezone]
    B --> C[chat.scheduleMessage]
    C --> D[Save scheduled_message_id]
    D --> E[status SCHEDULED, message_ts NULL]
    E --> F{Cancel before send time?}
    F -->|Yes| G[chat.deleteScheduledMessage]
    G --> H[status CANCELLED]
    F -->|No| I[Slack posts message]
    I --> J[Receive message event: channel + ts]
    J --> K[Save message_ts, status POSTED]
    K --> L[chat.update / chat.delete / getPermalink using ts]
```

## 22. Common Mistakes

- **Saving `scheduled_message_id` in the `ts` column:** the two IDs represent two different objects and two different stages.
- **Assuming the schedule response already has the final timestamp:** the response returns the schedule ID, not the posted message's `ts`.
- **Using `scheduled_message_id` as `thread_ts`:** Slack expects the parent message's timestamp, not a schedule ID.
- **Calling `chat.delete` to cancel a schedule:** use `chat.deleteScheduledMessage` before posting.
- **Calling `chat.deleteScheduledMessage` after the message has posted:** use `chat.delete` with `ts` if you want to delete the actual message.
- **Converting `post_at` to milliseconds:** Slack accepts Unix seconds.
- **Using `LocalDateTime` without a time zone:** can schedule at the wrong time.
- **Discarding the schedule ID after posting:** loses the audit trail of the original schedule.
- **Treating disappearance from the list as posted:** it could also have been cancelled; message events or history are needed to verify.
- **Retrying immediately after timeout:** can create two scheduled messages; reconcile first.
- **Using `metadata` on `chat.scheduleMessage` while Slack still warns against it:** the message may fail to post.
- **Assuming cancellation always succeeds:** Slack does not allow cancelling already-posted schedules or schedules firing within 60 seconds.
- **Failing to store `channel_id` alongside the ID:** makes calling the cancel API difficult and risks reconciling against the wrong conversation.

## 23. Implementation Principles

Treat `scheduled_message_id` as the identifier of a pending schedule and `ts` as the identifier of a posted message. Store them in two separate fields, along with `channel_id`, `post_at`, `event_id`, and lifecycle state. After scheduling succeeds, store only `scheduled_message_id`; populate `message_ts` only when the actual message is captured via the Events API or conversation lookup.

Cancel schedules using `chat.deleteScheduledMessage`; act on posted messages using `chat.update`, `chat.delete`, `chat.getPermalink`, or `thread_ts` with the proper `ts`. Handle timeouts through reconciliation rather than blind retry; preserve history of old IDs when cancelling and rescheduling; always keep time zones explicit and convert `post_at` to Unix seconds.

## 24. References

- [Slack: Sending and scheduling messages](https://docs.slack.dev/messaging/sending-and-scheduling-messages/) — guide to scheduling, listing, deleting, and updating scheduled messages.
- [Slack API: `chat.scheduleMessage`](https://docs.slack.dev/reference/methods/chat.scheduleMessage/) — `post_at` parameter, `scheduled_message_id` response, limits, and errors.
- [Slack API: `chat.scheduledMessages.list`](https://docs.slack.dev/reference/methods/chat.scheduledMessages.list/) — listing pending schedules and pagination.
- [Slack API: `chat.deleteScheduledMessage`](https://docs.slack.dev/reference/methods/chat.deleteScheduledMessage/) — cancelling schedules using channel and schedule ID.
- [Slack Events API: `message` event](https://docs.slack.dev/reference/events/message/) — capturing `channel` and `ts` when a message appears.
- [Slack API: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/) — posted message response with `channel` and `ts`.
