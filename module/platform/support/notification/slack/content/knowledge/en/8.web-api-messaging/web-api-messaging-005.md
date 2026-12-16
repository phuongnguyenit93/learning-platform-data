# Persisting `channel` and `ts` from Successful Responses

When sending a message via the Slack Web API, the backend should persist two values returned by Slack after accepting the message: `channel` and `ts`. `channel` identifies where the message was created; `ts` is the timestamp identifying the message within that channel. Combining these two values, the application can reference the message later to open a thread, update or delete the message, fetch a permalink, and reconcile delivery status.

In the `SUPPORT_NOTIFICATION_SLACK` module, the standard approach is calling `chat.postMessage` with a bot token via the Slack Java SDK. Persisting the response must be tied to the appropriate installation/workspace and occur only when Slack confirms the operation succeeded. Do not fabricate `ts` from the application clock or store only user-entered channel names.

## 1. Why Save `channel` and `ts`?

When calling `chat.postMessage`, Slack returns a response containing details of the newly created message. The two key fields are:

- `channel`: ID of the channel where Slack posted the message.
- `ts`: timestamp of the created message, typically formatted as a string such as `1712345678.000200`.

This pair of values serves as the identifier for subsequent Web API operations to reference the exact message. Examples:

| Subsequent need | Required data |
|---|---|
| Update message via `chat.update` | `channel` and `ts` |
| Delete message via `chat.delete` | `channel` and `ts` |
| Get link to message via `chat.getPermalink` | `channel` and `ts` |
| Reply in a thread | `channel` and root timestamp used as `thread_ts` |
| Reconcile sent message | Workspace/installation, `channel`, `ts`, and internal event ID |

Channel names such as `#ops-alerts` can change or fail to be unique across workspaces. Pass channel IDs in requests and persist the channel ID returned by Slack. Similarly, a message timestamp is meaningful only within the context of a channel/workspace; do not store `ts` alone as a global key.

## 2. Reading the Response from `chat.postMessage`

Minimal example with the Slack Java SDK:

~~~java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(message));

if (!response.isOk()) {
    throw new SlackMessageException(
            "Slack rejected chat.postMessage: " + response.getError());
}

String actualChannelId = response.getChannel();
String messageTs = response.getTs();

if (actualChannelId == null || actualChannelId.isBlank()
        || messageTs == null || messageTs.isBlank()) {
    throw new SlackMessageException(
            "Slack accepted the request but returned no message identifier");
}

// Persist actualChannelId and messageTs after validating the response.
~~~

Points to note:

1. Check `response.isOk()` before reading and saving message identifiers.
2. Use `response.getChannel()` and `response.getTs()` from the successful response.
3. Do not save the input `channelId` as if it proved the message was created. The value returned by Slack confirms the actual message destination.
4. Do not create a successful delivery record if the response has `ok=false` or lacks required identifiers.
5. Keep `ts` as a string. Do not convert it to `double`, `float`, or a time type that rounds off fractional digits.

`chat.postMessage` can return a business-level error in the response even when the request reached Slack. Thus, checking HTTP status 200 alone is insufficient; the SDK response's success flag must be checked. When the SDK throws exceptions due to HTTP, network, or rate-limit errors, handle them by error category and do not assume a new message exists.

The bot token must have an appropriate messaging scope, typically `chat:write`, and the bot must have access to the target channel. Saving `channel` and `ts` does not replace scope or membership verification.

## 3. Storing Timestamps as Strings

Slack timestamps are typically represented as strings with an integer seconds part and a fractional part, e.g., `1712345678.000200`. The fractional part is significant in identifying the message. Converting to floating-point types can round or alter the representation, preventing the API from recognizing the message.

Store `ts` in the database using a string type such as `VARCHAR(32)`. Do not use `float` or `double`. If a system uses a decimal type, it must guarantee preserving all digits verbatim and converting back to the exact string when calling Slack; in most applications, a string is the simpler and safer choice.

Condensed schema example:

~~~sql
CREATE TABLE slack_message (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    workspace_id VARCHAR(32) NOT NULL,
    channel_id VARCHAR(32) NOT NULL,
    message_ts VARCHAR(32) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    message_kind VARCHAR(30) NOT NULL,
    thread_root_ts VARCHAR(32),
    send_status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    UNIQUE (workspace_id, channel_id, message_ts),
    UNIQUE (workspace_id, event_id)
);
~~~

Identity syntax may need adjustment depending on the database management system. Key points:

- `workspace_id` distinguishes installations/workspaces.
- `channel_id` and `message_ts` together identify the Slack message.
- `event_id` is the internal event identifier to prevent enqueuing the same event multiple times.
- `thread_root_ts` stores the root message timestamp if the record is a reply.
- `send_status` reflects the application-side send status.

If a business event can generate multiple messages, replace the unique constraint on `event_id` with a more appropriate key, such as `(workspace_id, event_id, destination_key)`. Constraints must reflect business rules accurately; do not apply a unique key that accidentally rejects valid notifications.

## 4. Saving the Message After Slack Confirms Success

Responsibilities can be separated into three parts: a sender calling Slack, a repository persisting identifiers, and a service coordinating state. The following example illustrates a simple synchronous flow:

~~~java
@Service
public class SlackMessageService {
    private final MethodsClient methods;
    private final SlackMessageRepository repository;

    public SlackMessageService(
            MethodsClient methods,
            SlackMessageRepository repository) {
        this.methods = methods;
        this.repository = repository;
    }

    public SlackMessageRecord send(
            String workspaceId,
            String eventId,
            String channelId,
            String text) throws SlackApiException, IOException {

        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
                .channel(channelId)
                .text(text));

        if (!response.isOk()) {
            throw new SlackMessageException(response.getError());
        }

        String actualChannelId = response.getChannel();
        String messageTs = response.getTs();

        if (actualChannelId == null || actualChannelId.isBlank()
                || messageTs == null || messageTs.isBlank()) {
            throw new SlackMessageException("Missing channel or ts in Slack response");
        }

        SlackMessageRecord record = new SlackMessageRecord(
                workspaceId,
                eventId,
                actualChannelId,
                messageTs,
                null,
                "SENT");

        return repository.save(record);
    }
}
~~~

`SlackMessageRecord` and `SlackMessageRepository` are illustrative internal types. In a real application, add validation, SDK exception handling, and transactions for persistence operations. Do not write bot tokens or full requests/responses containing sensitive data to logs.

This example is easy to follow but has a distributed systems limitation: Slack may create the message successfully, and then the database fails when saving the record. In that situation, the message exists on Slack, yet the application lacks `channel`/`ts` to reference it. Blindly re-calling the API could cause the backend to create duplicate messages.

For production flows, track send state and reconciliation capabilities rather than assuming a database transaction can span both Slack and the database.

## 5. Using an Outbox to Track Send Status

In notification systems with queues or multiple workers, an outbox record can be created within the same transaction as the business event. Workers read the outbox, send the message to Slack, and then persist the response.

General flow:

~~~mermaid
sequenceDiagram
    participant Biz as Business logic
    participant DB as Database
    participant Worker as Slack worker
    participant Slack
    Biz->>DB: Write business data and outbox PENDING
    Worker->>DB: Claim outbox event
    Worker->>Slack: chat.postMessage
    alt Slack returns ok=true with channel and ts
        Slack-->>Worker: channel, ts
        Worker->>DB: Save channel, ts, and status SENT
    else Slack returns explicit error
        Slack-->>Worker: error
        Worker->>DB: Save error code and status FAILED/RETRY
    else Timeout or lost response
        Slack-->>Worker: Uncertain response
        Worker->>DB: Mark UNKNOWN for reconciliation
    end
~~~

An internal state set could be:

| Status | Meaning |
|---|---|
| `PENDING` | Event recorded, waiting to be sent |
| `SENDING` | Worker is executing the Slack call |
| `SENT` | Slack returned success and `channel`/`ts` have been persisted |
| `RETRY` | Transient error, eligible for retry per policy |
| `FAILED` | Unrecoverable error such as invalid payload or missing permissions |
| `UNKNOWN` | Request may have been processed by Slack, but backend received no definitive outcome |

These statuses are application-defined, not statuses returned by Slack. Updating outbox and message records in the database should use transactions. Do not hold a database transaction open while waiting on long HTTP responses; the worker can mark `SENDING` first, call Slack outside the transaction, and then open another transaction to save the result.

Even with an outbox, exactly-once delivery between the database and Slack cannot be assumed by default. If Slack posts the message and the worker crashes before saving `ts`, reprocessing may create a second message. Design reconciliation for `UNKNOWN` states, bound retries, and attach internal event IDs to messages where appropriate. Do not claim Slack provides an idempotency key for `chat.postMessage` unless the API version in use explicitly supports that mechanism.

## 6. Using `channel` and `ts` to Reply in a Thread

When sending a root message, the response returns `channel` and `ts`. For a new channel-level message, the returned timestamp serves as the root timestamp to pass as `thread_ts` when sending replies.

Example sending a root message and saving the record:

~~~java
ChatPostMessageResponse parentResponse = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text("Incident INC-4821: database connection failed"));

if (!parentResponse.isOk()) {
    throw new SlackMessageException(parentResponse.getError());
}

String parentChannel = parentResponse.getChannel();
String parentTs = parentResponse.getTs();

repository.saveParent(
        workspaceId,
        eventId,
        parentChannel,
        parentTs);
~~~

Later, when an incident update occurs, reuse the channel ID and root timestamp:

~~~java
ChatPostMessageResponse replyResponse = methods.chatPostMessage(request -> request
        .channel(parentChannel)
        .threadTs(parentTs)
        .text("Database connection restored; monitoring continues."));

if (!replyResponse.isOk()) {
    throw new SlackMessageException(replyResponse.getError());
}

String replyChannel = replyResponse.getChannel();
String replyTs = replyResponse.getTs();

repository.saveReply(
        workspaceId,
        updateEventId,
        replyChannel,
        replyTs,
        parentTs);
~~~

There are two distinct timestamps to distinguish:

- `parentTs` is the timestamp of the thread's root message, passed into `thread_ts`.
- `replyTs` is the timestamp of the newly created reply, returned by Slack in the reply call's response.

If more replies need to be added to the same thread later, continue passing `parentTs` as `thread_ts`—do not use the previous reply's timestamp unless the product intentionally starts a new thread from that message. For standard replies inside a thread, all replies reference the root message.

Store both `thread_root_ts` and `message_ts` on reply records. If only the reply timestamp is stored, the backend may not know which root thread to use for subsequent updates.

## 7. Updating or Deleting Saved Messages

Once `channel` and `ts` are stored, the application can call message management methods:

~~~java
ChatUpdateResponse updateResponse = methods.chatUpdate(request -> request
        .channel(record.channelId())
        .ts(record.messageTs())
        .text("Incident INC-4821 has been resolved"));

if (!updateResponse.isOk()) {
    throw new SlackMessageException(updateResponse.getError());
}
~~~

Similarly, deleting a message uses the same identifier pair:

~~~java
ChatDeleteResponse deleteResponse = methods.chatDelete(request -> request
        .channel(record.channelId())
        .ts(record.messageTs()));

if (!deleteResponse.isOk()) {
    throw new SlackMessageException(deleteResponse.getError());
}
~~~

Response class names and imports may differ depending on the Slack Java SDK version. These examples illustrate how `channel` and `ts` are passed; check the API of the project's dependency version. The bot token must have appropriate scopes, and Slack may restrict edits/deletes based on sender, channel, and current policies.

If you need a permalink, call `chat.getPermalink` with the corresponding `channel` and `message_ts`. Store the permalink as convenience data if the UI needs to display a link, while keeping the `channel`/`ts` pair as the canonical message identifier.

## 8. Selecting the Right Record in Multi-Workspace Systems

If the application sends notifications to multiple workspaces, looking up messages solely by `channel_id` and `ts` is insufficient when data is managed centrally without installation context. Store `workspace_id` or the corresponding enterprise identifier alongside the message.

A lookup query should include full keys:

~~~sql
SELECT workspace_id, channel_id, message_ts, thread_root_ts, send_status
FROM slack_message
WHERE workspace_id = :workspaceId
  AND channel_id = :channelId
  AND message_ts = :messageTs;
~~~

When handling an event from a workspace, identify the verified installation first and then look up records within that workspace. Do not allow external clients to freely pass `workspace_id`, `channel_id`, and `ts` so the backend operates using another workspace's token. Enforce record and installation authorization in the service layer.

If channels are stored via routing configuration, you can also persist a `destination_key` such as `OPS` or `RELEASE`. This is an internal key explaining why the message was routed to that channel; it does not replace the channel ID returned by Slack.

## 9. Handling Errors Before Saving `channel` and `ts`

Only save successful responses. Classification of common scenarios:

| Scenario | Save `channel`/`ts` as success? | Handling guidance |
|---|---|---|
| `response.isOk()` with valid `channel` and `ts` | Yes | Save record with `SENT` status |
| `response.isOk()` is `false` | No | Save error code, classify error, and decide on retry |
| SDK throws authentication or missing scope error | No | Check token, scopes, and installation |
| HTTP 429 or rate limit exception | No | Honor `Retry-After` and schedule retry |
| Timeout after POST | Unclear | Mark `UNKNOWN` and reconcile before resending |
| Successful response but missing identifiers | Do not mark `SENT` | Record anomaly and investigate response/SDK |

When retrying transient errors, use bounded backoff with jitter. When Slack returns HTTP 429, honor `Retry-After`. Do not retry payload errors, missing scope errors, or missing bot channel permissions without fixing the root cause.

If the response succeeds but database persistence fails, emit operational logs containing the event ID and sanitized diagnostics for reconciliation. Do not log tokens, webhook URLs, or full sensitive messages. If `ts` is unavailable for lookup, do not fabricate a timestamp from current time.

## 10. Testing Persistence of `channel` and `ts`

Separate the Slack-calling layer from the persistence layer so response mapping can be tested without a live workspace. Mock `MethodsClient` or wrap the Slack SDK behind an internal interface to simulate different scenarios.

Important test cases:

- When response `ok=true`, the repository receives the exact `channel` and `ts` from the response.
- When `ok=false`, no `SENT` record is created and no fake `ts` is saved.
- When the response lacks `channel` or `ts`, the application does not mark the send as successful.
- Timestamps are persisted intact as strings, including fractional digits.
- Channel-level messages save `thread_root_ts` equal to the root message's `ts`.
- Replies save the reply's `message_ts` and retain the parent's `thread_root_ts`.
- Subsequent replies use `thread_root_ts` as `thread_ts`.
- Unique keys prevent the same event from creating duplicate records in the application.
- Workspace ID is persisted and used when querying records in multi-workspace systems.
- Database failures after Slack returns success are recorded for reconciliation rather than misconstrued as Slack definitely not having posted the message.
- 429, timeout, authentication, and missing-scope errors are classified properly.

Unit tests for response mapping can use a mock repository and an internal Slack adapter. Tests should not rely on real tokens or post messages into production channels.

## 11. Observability and Protecting Message Data

Logs should contain the internal event ID, workspace ID, channel ID if policy permits, message timestamp, send status, and processing duration. Channel IDs and timestamps are usually not secrets like access tokens, yet they remain operational data that should be protected according to system policies.

Do not log bot tokens, OAuth refresh tokens, client secrets, or Signing Secrets. Also consider message bodies because alerts may contain customer data or internal information. You can log event IDs instead of full bodies and store message text only when there is a clear business requirement.

Track metrics:

- Count of successful and failed `chat.postMessage` calls.
- Count of `SENT`, `RETRY`, `FAILED`, and `UNKNOWN` records.
- Latency from event emission to Slack acceptance.
- Count of messages missing identifier records after sending.
- Count of duplicate sends detected during reconciliation.
- Error rates by workspace, destination, and Slack error code.

A `SENT` record means Slack accepted the request and the application persisted the message identifiers. It does not prove recipients read or acted upon the notification.

## 12. Pre-Production Checklist

- [ ] Persist `channel` and `ts` only after `response.isOk()` is `true`.
- [ ] Take `channel` and `ts` from the Slack response, never fabricate or rely solely on request values.
- [ ] Store `ts` as a string to preserve full precision.
- [ ] Identify records by workspace, channel, and message timestamp.
- [ ] Persist internal `event_id` to prevent duplicate enqueues and aid reconciliation.
- [ ] For replies, save both the reply timestamp and the thread's root timestamp.
- [ ] Use `thread_root_ts` as `thread_ts` for subsequent replies.
- [ ] Do not mark `SENT` when the response errors or lacks identifiers.
- [ ] Handle timeouts/`UNKNOWN` and database failures after Slack accepted the message.
- [ ] Implement bounded retries, backoff, and `Retry-After` handling.
- [ ] Cover response mapping, persistence, threading, and multi-workspace cases in tests.
- [ ] Do not log tokens or sensitive payloads.

Persisting `channel` and `ts` accurately allows the backend to manage Slack messages across a notification's entire lifecycle. Combining response validation, durable storage, clear workspace keys, and unknown-state handling lets a Java/Spring application update or reply to the right thread without guessing which message was created.
