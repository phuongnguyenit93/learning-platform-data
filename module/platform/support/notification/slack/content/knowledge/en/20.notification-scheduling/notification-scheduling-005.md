# `chat.scheduledMessages.list` and Tracking Created Schedules

Once an application has scheduled a Slack notification, it needs a way to check whether that schedule is still pending, when it is expected to be sent, and whether it still matches current business state. The Slack Web API provides `chat.scheduledMessages.list` to list messages currently scheduled in a channel. Applications can use this method to reconcile against internally stored schedules, detect missing or unwanted schedules, and monitor upcoming messages due soon.

The key point is that a scheduled message is not yet a message that has appeared in the channel. When creating a schedule with `chat.scheduleMessage`, Slack returns `scheduled_message_id`; after the message is actually posted, the message has its own timestamp (`ts`). These two identifiers serve two different stages and must not be used interchangeably.

```mermaid
flowchart TD
    A[App creates schedule via chat.scheduleMessage] --> B[Save scheduled_message_id and post_at]
    B --> C[Reconciliation scheduler by channel]
    C --> D[chat.scheduledMessages.list]
    D --> E[Paginate and filter by time window]
    E --> F[Compare against internal schedule ledger]
    F --> G{Schedule state}
    G -->|Still exists and still valid| H[Continue tracking]
    G -->|No longer in Slack| I[Reconcile events / channel history]
    G -->|Content or time is stale| J[Update or cancel schedule workflow]
    I --> K[Update state and audit]
    J --> K
    H --> L[When due: confirm message posted if needed]
    K --> C
```

## 1. What Is `chat.scheduledMessages.list` Used For?

The `chat.scheduledMessages.list` method returns the list of scheduled messages in a channel that the token has permission to access. Applications typically use this method to:

- Inspect messages scheduled previously.
- Reconcile Slack schedules against schedule records in the database/outbox.
- Find schedules within an expected posting time range.
- Paginate when a channel has many pending schedules.
- Detect schedules that no longer exist or are unrecognized by the application.
- Display upcoming schedules in an operations dashboard.

This method is a list-read operation. It does not create new schedules, alter schedule content, or confirm that a message was posted. To create a schedule, use `chat.scheduleMessage`; to cancel a created schedule, use the corresponding cancellation method such as `chat.deleteScheduledMessage` with the exact channel and scheduled message ID.

`chat.scheduledMessages.list` is a Slack Web API. Incoming Webhooks provide no API to list created schedules; if an application sends solely via webhooks, it must manage schedules in its own system and use an appropriately authorized Web API if it wants to reconcile schedules on Slack.

## 2. Distinguishing `scheduled_message_id`, `post_at`, and `ts`

A scheduled message has its own lifecycle. When creating a schedule, Slack returns the schedule ID and expected posting time. When the message is posted, Slack creates the actual message with `ts`.

| Value | Stage | Meaning | Where Used |
|---|---|---|---|
| `scheduled_message_id` | Before posting | Identifier of a pending schedule | Reconciling, managing, or cancelling the schedule |
| `post_at` | Before posting | Expected posting time, Unix timestamp in seconds | Scheduling, filtering, and calculating remaining time |
| `ts` | After posting | Timestamp of the message that appeared in the channel | Replying in a thread, updating the message, or getting a permalink |

Do not convert `scheduled_message_id` into `ts`, do not fabricate `ts` from `post_at`, and do not use a scheduled message ID as `thread_ts`. Once a message is posted, obtain the actual message timestamp from an event or appropriate Slack data source.

Store timestamps as integer seconds or a time type with suitable precision when representing `post_at`; store message `ts` as its original verbatim string. Avoid converting `ts` to `double`, as precision may be lost.

## 3. Parameters of `chat.scheduledMessages.list`

The method takes a required channel and optional parameters to narrow results or paginate:

| Parameter | Meaning | Usage |
|---|---|---|
| `channel` | Channel ID to list scheduled messages for | Pass the channel ID, not the display name |
| `oldest` | Lower timestamp bound of the query range | Use when only schedules from a certain time onward are needed |
| `latest` | Upper timestamp bound of the query range | Use to constrain schedules within a time window |
| `limit` | Number of items requested per page | Choose a sensible number; do not assume you will always receive that exact count |
| `cursor` | Pagination cursor returned by Slack | Pass the exact value into the next page request |

`oldest` and `latest` are string timestamps per the API contract; `post_at` in the response represents the expected posting time. Check how the method applies time filters in current Slack documentation and the SDK version in use. Do not infer that a request time field has the same Java type as the `post_at` field in the response.

Channel is the query scope. If the application schedules across multiple channels, call the method per channel that the token is permitted to access, or across the set of channels stored in the application's registry. Do not assume a call without a channel will return every schedule across the workspace.

## 4. Example Request and Response

Illustrative request:

```json
{
  "channel": "C0123456789",
  "limit": 100,
  "oldest": "1797163200",
  "latest": "1797249600"
}
```

A successful response may contain the `scheduled_messages` array and pagination metadata:

```json
{
  "ok": true,
  "scheduled_messages": [
    {
      "id": "Q0123456789",
      "channel_id": "C0123456789",
      "post_at": 1797206400,
      "date_created": 1797110000,
      "text": "Operations report will be sent at 08:00 UTC."
    }
  ],
  "response_metadata": {
    "next_cursor": "dXNlcl9jdXJzb3JfZXhhbXBsZQ=="
  }
}
```

IDs and timestamps in the example are illustrative data. Actual responses may contain additional fields such as blocks or metadata depending on the scheduled content. Read needed fields and ignore unused ones; do not require every scheduled message to have the exact same set of attributes.

Check `ok` before processing the list. If `ok` is `false`, read `error` to classify the failure. HTTP 200 does not automatically mean the method succeeded. If `response_metadata.next_cursor` is present, there is another page to read; if the cursor is empty or absent, pagination is complete per the response.

## 5. Calling the Method with the Slack Java SDK

The Slack Java SDK provides wrappers for the Slack Web API. Java method names typically follow camel case, such as `chatScheduledMessagesList`, while the Slack endpoint uses dots: `chat.scheduledMessages.list`.

Example listing one page:

```java
var response = methods.chatScheduledMessagesList(request -> request
    .channel(channelId)
    .limit(100)
);

if (!response.isOk()) {
    throw new IllegalStateException(
        "Unable to list scheduled messages: " + response.getError()
    );
}

var scheduledMessages = response.getScheduledMessages();
```

Response types, getters, and builders may vary by Slack Java SDK version. Check the dependency in use before finalizing imports or model types. In all cases, the adapter must check `isOk()`, extract the `error` code on failure, and process `scheduled_messages` on success.

Do not create a new `MethodsClient` on every polling run. Use a Spring-managed client and retrieve tokens from the secret store/secure configuration. Never log tokens or Authorization headers.

## 6. Paginating with `response_metadata.next_cursor`

If a channel has many scheduled messages, the response may be split across multiple pages. `next_cursor` is an opaque string issued by Slack; the application must pass that exact value back, never decode it, fabricate it, or reuse it for another channel.

Pagination flow:

1. Call initially with `channel` and an appropriate `limit`.
2. Check `ok` and process the scheduled messages in the current page.
3. Read `response_metadata.next_cursor`.
4. If the cursor is non-empty, call the same method again with the same channel and that cursor.
5. Stop when the cursor is no longer present or an internal page/time limit is reached.

Java example:

```java
public List<ScheduledMessageView> listAll(String channelId) throws Exception {
    List<ScheduledMessageView> result = new ArrayList<>();
    String cursor = null;

    do {
        final String pageCursor = cursor;
        var response = methods.chatScheduledMessagesList(request -> {
            request.channel(channelId).limit(100);
            if (pageCursor != null && !pageCursor.isBlank()) {
                request.cursor(pageCursor);
            }
            return request;
        });

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack scheduled message list failed: " + response.getError()
            );
        }

        for (var item : response.getScheduledMessages()) {
            result.add(ScheduledMessageView.from(item));
        }

        var metadata = response.getResponseMetadata();
        cursor = metadata == null ? null : metadata.getNextCursor();
    } while (cursor != null && !cursor.isBlank());

    return result;
}
```

`ScheduledMessageView` is an illustrative internal DTO; actual `ScheduledMessage` types and getters must match the SDK version. For systems with large schedule volumes, you do not have to collect all pages into a single `List`. Each page can be processed and written to the database to bound memory usage.

Set a page count or runtime limit for a single reconciliation pass. If a cursor repeats abnormally or a page fails midway, persist an appropriate checkpoint and resume on a later schedule. Do not run an unbounded pagination loop inside a user-facing HTTP request.

## 7. Converting `post_at` to Human-Readable Time

`post_at` is a Unix timestamp in seconds. In Java, convert it to `Instant` using `Instant.ofEpochSecond`, then format it in the recipient's time zone.

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;

long postAtSeconds = scheduledMessage.getPostAt();
Instant scheduledAt = Instant.ofEpochSecond(postAtSeconds);

DateTimeFormatter displayFormatter = DateTimeFormatter
    .ofPattern("dd/MM/uuuu HH:mm:ss z")
    .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

String displayTime = displayFormatter.format(scheduledAt);
```

The SDK getter type may be `Long`, `long`, or another type depending on the model. If nullable, check for null before converting. Do not multiply a seconds timestamp by 1,000 and pass it into `Instant.ofEpochSecond`; doing so will produce a wrong time. Only use milliseconds when calling `Instant.ofEpochMilli`.

Store times in the system as UTC or `Instant`; convert to a time zone only for display. When a user creates a schedule by local time, also store the time zone ID or calendar rule if daylight saving time changes must be handled. Never store a bare `"08:00"` string without knowing the date and time zone.

## 8. Tracking Schedules with an Internal Schedule Ledger

Do not treat `chat.scheduledMessages.list` results as the sole source of truth for the entire schedule lifecycle. The application must store the send intent, creator, notification type, related event, and useful expiration in its database. The Slack list helps reconcile pending schedule state on Slack's side.

A schedule ledger can include:

| Field | Meaning |
|---|---|
| `schedule_job_id` | Internal schedule job ID |
| `event_id` | Related business event |
| `workspace_key` | Target Slack workspace |
| `recipient_key` | Logical recipient |
| `channel_id` | Resolved channel |
| `scheduled_message_id` | Schedule ID returned by Slack |
| `post_at` | Expected posting time, stored in UTC |
| `created_at` | When the application created the schedule |
| `status` | Internal schedule status |
| `payload_hash` | Hash of the scheduled payload |
| `payload_version` | Formatter/schema version |
| `message_ts` | Timestamp of the actual message once posted, if confirmed |
| `last_checked_at` | Most recent reconciliation check |
| `last_error_code` | Most recent error code, if any |

Internal statuses can include `PENDING_CREATE`, `SCHEDULED`, `DUE`, `POSTED`, `CANCELLED`, `MISSING`, `UNKNOWN`, and `FAILED`. Define state transitions clearly so you do not infer `POSTED` solely because a schedule no longer appears in Slack's list.

Save `scheduled_message_id` immediately when `chat.scheduleMessage` returns success. If the schedule-creation response times out, the outcome may be undetermined; reconcile the list before creating a new schedule to avoid duplicate scheduling.

## 9. Reconciling the Slack List Against the Ledger

A reconciliation pass fetches the schedule list from Slack per channel and compares it with internal records. Discrepancies can be classified as follows:

| Internal Ledger | Present in Slack List? | Interpretation and Action |
|---|---|---|
| `SCHEDULED` | Yes, same ID and timestamp | Schedule still exists; update `last_checked_at` |
| `SCHEDULED` | No | Transition to `UNKNOWN`/`MISSING_PENDING_RECONCILIATION`; check if posted, cancelled, or no longer accessible |
| `CANCELLED` | Yes | Schedule may not have been cancelled successfully; inspect and handle per policy |
| No record | Yes | Schedule unrecognized by the application; inspect creator source, then import or alert operations |
| `POSTED` | No | Normal if the message has been posted; retain the separate message reference |
| `FAILED` | Yes | Reconcile state before creating a new schedule |

Key point: a scheduled message no longer appearing in the list does not automatically prove it was posted. It may have been posted, cancelled by another user, deleted, or become invisible to the current token. Reconcile against message events, channel history, or appropriate internal traces before concluding.

If a schedule appears in Slack with no ledger record, do not automatically delete it. It may have been created manually by a user or another app. Record the ID, channel, and timestamp, then apply data ownership policy to import or notify an administrator.

## 10. Monitoring Upcoming Due Schedules and Overdue Schedules

The internal scheduler can compare `post_at` with current time to categorize entries:

- **Upcoming:** sufficient time remains before posting.
- **Due:** expected time has arrived or just passed.
- **Overdue:** a grace period has elapsed without confirmed results.
- **Expired:** the notification is no longer useful per business rules.

Do not use a single overdue threshold for every notification type. A meeting reminder may need attention within minutes of delay; a daily digest may tolerate a longer delay. Configure `gracePeriod` and `expiresAt` per notification type.

Example query for schedules needing inspection:

```sql
SELECT schedule_job_id, workspace_key, channel_id,
       scheduled_message_id, post_at, status
FROM slack_schedule
WHERE status IN ('SCHEDULED', 'DUE', 'UNKNOWN')
  AND post_at <= :now
ORDER BY post_at ASC
LIMIT :batchSize;
```

This query only retrieves internal schedules that are due or need reconciliation. It does not replace `chat.scheduledMessages.list`; an internal schedule may have been cancelled or modified directly in Slack. Compare against Slack to determine remote status.

## 11. Confirming That a Message Was Posted

`chat.scheduledMessages.list` provides visibility into pending schedules, not a log of sent history. At `post_at`, a scheduled message can be posted by Slack as a normal message. The application needs another mechanism to confirm appearance if business requirements demand delivery confirmation.

Options may include:

- Subscribing to the Events API and handling appropriate message events for channels the app is permitted to observe.
- Reading conversation history using a method matching granted scopes and access permissions, then matching content/metadata and time window.
- Embedding a unique business reference code in metadata or controlled content to aid reconciliation.
- When a Slack API response/event provides the message timestamp, saving `ts` alongside channel and schedule job.

Do not match solely by text because multiple scheduled messages may have identical text. Use an event ID or non-sensitive internal marker to link a message to its schedule. When verifying via channel history, bound the time range and handle pagination; do not scan full channel history on a short interval.

Once posting is confirmed, update the ledger to `POSTED`, save `message_ts`, and optionally obtain a permalink via `chat.getPermalink`. Never use `scheduled_message_id` as the timestamp when calling `chat.getPermalink`.

## 12. Detecting Schedules Modified or Cancelled Outside the Application

Users can cancel a scheduled message from the Slack UI or another system. The internal ledger may still read `SCHEDULED` while `chat.scheduledMessages.list` no longer returns that schedule.

The handling workflow should:

1. Mark the record for reconciliation rather than immediately concluding it was posted.
2. Check message events or channel history in the time window around `post_at`.
3. If the matching message is found, update to `POSTED` and save `ts`.
4. If evidence shows the schedule was cancelled, update to `CANCELLED_EXTERNAL` or equivalent state.
5. If undetermined, keep `UNKNOWN` and alert operations based on severity.

If the payload or timestamp in Slack differs from the ledger, check whether the schedule was edited from another client. You can record the remote snapshot and log an audit change; do not overwrite the original payload the application requested if retaining that trace is required.

## 13. Scheduling Polling and Avoiding Excessive API Calls

There is no need to call `chat.scheduledMessages.list` every few seconds. Choose a frequency based on schedule volume, criticality, and acceptable detection latency for external changes.

One approach:

- Poll periodically per channel at a configurable interval.
- Query only the relevant schedule time window using `oldest`/`latest` when appropriate.
- Paginate and persist results page by page.
- Cache snapshots briefly if multiple screens read the same data.
- Use the Events API or internal events to update status when timely signals arrive.
- Poll more frequently only when schedules are nearing due time or `UNKNOWN` entries need reconciliation.

An example cadence might be every few minutes for low-volume channels, with a closer check near posting time for notifications requiring fast confirmation. This is an application policy, not an SLA commitment from Slack. Always monitor method rate limits and handle HTTP 429 using `Retry-After`.

If a workspace has many channels, do not spawn concurrent polling jobs for every channel unboundedly. Use a scheduler with bounded concurrency, partitioned by workspace, prioritizing channels with schedules due soon.

## 14. Error Handling for `chat.scheduledMessages.list`

The list method can fail due to authentication, permissions, parameters, or rate limits. Classify the response before updating the ledger.

| Situation | Handling |
|---|---|
| `ok: true` with entries | Process page and cursor |
| `ok: true`, empty list | No schedules match current channel/filters; do not conclude all schedules completed |
| `ok: false` | Read `error`; do not overwrite the latest snapshot with a fake empty list |
| Channel inaccessible | Check channel ID, workspace, and bot permissions |
| Invalid token or missing scope | Fix secret/app configuration; do not retry continuously |
| HTTP 429 | Honor `Retry-After`, defer polling within appropriate scope |
| HTTP 5xx or network error | Bounded retry with backoff and jitter |
| Corrupt cursor or non-advancing pagination | Stop the scan, log the error, and retry per policy |

Do not erase the current remote snapshot simply because a single list call failed. Keep `lastSuccessfulSyncAt` and a `STALE` indicator so the operations UI knows the data is not fresh. Only when the list returns empty on a successful request should it be treated as a valid observation for the queried channel and filters.

## 15. Java Service to List and Normalize Scheduled Messages

Convert SDK responses into internal DTOs rather than letting the application layer depend directly on SDK models. Example:

```java
import java.time.Instant;

public record ScheduledMessageView(
    String scheduledMessageId,
    String channelId,
    Instant postAt,
    Instant createdAt,
    String text
) {
    public static ScheduledMessageView from(SlackScheduledMessage item) {
        return new ScheduledMessageView(
            item.getId(),
            item.getChannelId(),
            Instant.ofEpochSecond(item.getPostAt()),
            Instant.ofEpochSecond(item.getDateCreated()),
            item.getText()
        );
    }
}
```

`SlackScheduledMessage` here is a placeholder internal adapter model name; replace it with the actual model type from the Slack Java SDK version in use. Check for null and numeric types on `post_at`/`date_created` before calling `Instant.ofEpochSecond`. If a message was created with blocks and empty text, the DTO can carry required metadata or store a separate payload snapshot instead of relying only on text.

A Spring service can accept `channelId`, invoke the list adapter, persist the snapshot, and update `lastSuccessfulSyncAt`. Do not make web controllers paginate through many synchronous Slack requests when schedule counts are large; run reconciliation in the background and serve persisted results to the UI.

## 16. Cancelling or Adjusting Schedules After Reconciliation

If reconciliation reveals a schedule is no longer appropriate, the application may need to cancel and recreate it. Cancellation must use the exact channel and `scheduled_message_id` with the corresponding method; do not use the `ts` of a posted message.

Before cancelling:

- Verify the schedule still exists in the Slack list or remote state has been reconciled.
- Verify the schedule belongs to the application or modification is permitted by policy.
- Check that the business event is still valid and replacement content is ready.
- Audit the cancellation reason and the actor/process performing it.
- If a new time is needed, create the replacement schedule and save the new ID once Slack confirms.

Do not assume every attribute of a scheduled message can be edited in place. When changing content or time, the workflow is typically to cancel the old schedule and create a new one, as supported by API and permissions. Keep a link between the old schedule and replacement schedule in the ledger for traceability.

## 17. Security and Access Control

The scheduled messages list may contain internal notification content, channel IDs, timestamps, and business metadata. Protect list outputs just like other notification data:

- Use only tokens belonging to the right workspace with necessary permissions.
- Never log bot tokens or Authorization headers.
- Restrict who can view schedules of private channels.
- Do not include raw payloads or sensitive content in metric labels.
- Mask personal data if the UI only needs time, channel, and status.
- Store payload snapshots with access control if content reconciliation is needed.
- Never share private channel snapshots with unauthorized users.

`scheduled_message_id` is not an authentication secret, yet it remains an internal identifier managed alongside workspace/channel. Never treat possession of this ID as proof a user is authorized to view or cancel a schedule.

## 18. Monitoring and Alerting on Anomalous Schedules

An operations dashboard should show pending schedule count, schedules due soon, overdue schedules, ledger mismatches, and last Slack sync timestamp.

Useful metrics:

- Scheduled message count by workspace/channel and status.
- Schedules due within 5-minute, 1-hour, or 24-hour windows.
- Overdue count and overdue age.
- `UNKNOWN` or `MISSING` records awaiting reconciliation.
- Schedules cancelled outside the application.
- Last successful polling timestamp and sync lag.
- `chat.scheduledMessages.list` error rate by error class.
- HTTP 429 count and applied `Retry-After` durations.

Do not use scheduled message IDs, channel IDs, or message content as metric labels if cardinality can grow unboundedly. Use workspace tier, method, status, and error class; keep per-schedule details in access-controlled logs or data tables.

Structured log example:

```json
{
  "event": "slack_schedule_reconciliation",
  "workspaceKey": "production",
  "channelKey": "payments-on-call",
  "listedCount": 12,
  "matchedCount": 11,
  "unknownCount": 1,
  "nextCursorPresent": false,
  "syncStatus": "PARTIAL"
}
```

Values are illustrative. Never log tokens, raw payloads, or sensitive content. If an error occurs on a page, mark that sync pass as `PARTIAL` rather than reporting full success.

## 19. Testing `chat.scheduledMessages.list` and Reconciliation

Unit tests for the adapter should cover:

- Passing the exact channel ID.
- Passing `oldest`, `latest`, and `limit` as requested.
- Handling `ok: false` without wiping the last successful snapshot.
- Reading `response_metadata.next_cursor` and fetching the next page.
- Stopping when the cursor is empty or null.
- Avoiding infinite loops if the cursor does not advance.
- Converting `post_at` accurately from Unix seconds to `Instant`.
- Preserving the scheduled message ID as a string.

Reconciliation tests should include:

- Schedule in Slack and ledger match ID/timestamp.
- Schedule in ledger disappears from Slack list.
- Schedule in Slack has no internal ledger entry.
- Schedule cancelled externally.
- Schedule is due but message posting is not yet confirmed.
- Schedule posted with a captured message `ts`.
- A failed poll does not erase the snapshot.
- HTTP 429 delays polling per `Retry-After`.

Integration tests should use a test workspace, private channel, and non-sensitive content. Create a scheduled message at an appropriate time, call list to confirm ID and `post_at`, then verify the posted message via event or channel history per granted permissions. Never use production channels to create test schedules or cancel users' schedules.

## 20. End-to-End Example: Tracking a Daily Report Schedule

Suppose a Spring application schedules a payments report to channel `payments-on-call` at 08:00 Vietnam time. When `chat.scheduleMessage` succeeds, Slack returns `scheduled_message_id` and `post_at`. The application saves both values alongside workspace key, channel ID, event ID, payload hash, and status `SCHEDULED` in the ledger.

A scheduler runs reconciliation periodically. It calls `chat.scheduledMessages.list` for the channel, reads all pages via `next_cursor`, and normalizes each entry into a DTO. Schedules whose ID matches the ledger with the same `post_at` are marked as still present. If a schedule exists in the ledger but Slack does not return it, the application marks `UNKNOWN` and checks message events or channel history in the corresponding time window; it does not immediately create a new schedule because the message may have already posted or the schedule may have been cancelled.

If an administrator cancels the schedule from Slack, the next reconciliation detects the ID is missing from the list. The application verifies no message was posted, updates to `CANCELLED_EXTERNAL`, and records the detection time. If the business event still needs delivery, policy may require creating a new schedule after confirmation, saving the new ID, and linking it to the old record.

When the message actually appears in the channel, the Events API or history reconciliation provides proof and the `ts` timestamp. The application updates the ledger to `POSTED`, saves `message_ts`, and can retrieve a permalink via `chat.getPermalink`. The scheduled message ID is retained as the identifier of the initial schedule creation; the new timestamp is used for operations on the posted message.

With this model, `chat.scheduledMessages.list` serves as a Slack-side observation source for inspecting pending schedules, while the schedule ledger retains business intent and processing history. The two sources are reconciled by channel, scheduled message ID, and timestamp; `UNKNOWN` states are handled explicitly; and polling is bounded and respects rate limits. Consequently, a Java/Spring application can track created schedules, detect external modifications, and confirm delivery results without mistaking a pending schedule for a posted message.
