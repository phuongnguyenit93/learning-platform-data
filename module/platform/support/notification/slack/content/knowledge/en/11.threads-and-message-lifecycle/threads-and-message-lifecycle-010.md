# Deleted Messages, Archived Channels, and Handling Stale References

Slack notification systems for Java/Spring commonly persist the channel ID and parent message timestamp so subsequent updates can be posted into the right thread. Although Slack issues these identifiers, their lifecycle depends on the state of the message, channel, app, and workspace. A message can be deleted; a channel can be archived or deleted; an app can lose access. When that happens, the routing record remains in your database, yet the Slack reference it holds may no longer be usable.

This lesson focuses on detecting and handling stale references across the notification lifecycle. You must distinguish deleted messages from archived channels, inspect state before recovering, process events safely, and decide explicitly when a new parent message should be created. The goal is to keep notifications in the right channel and thread while preventing duplicate sends or automatic fallback to inappropriate destinations.

## 1. Distinguishing states in the Slack lifecycle

Not every failure when sending a reply shares the same cause. Before choosing a remediation path, identify which object changed.

| Object | State | Implication for notifications |
|---|---|---|
| Parent message | Active | Its timestamp can serve as a thread reference if the channel still permits posting |
| Reply | Deleted | That reply no longer exists; the parent message and other replies may still remain |
| Parent message | Deleted | The stored parent timestamp no longer points to a usable root message |
| Channel | Archived | The channel may still be identifiable in the workspace, but it is archived and does not accept new messages like an active channel |
| Channel | Deleted | The channel is no longer a valid target; the old channel ID cannot be used for sending |
| App or bot | Uninstalled / lost access | The channel and message may still exist, but credentials lack permission to access or post |
| Workspace | No longer available to app | References bound to that workspace cannot be used with the current installation/token |

Distinguish three critical cases:

- **A deleted message** does not mean the channel was deleted. The channel may still be active and accepting new notifications.
- **An archived channel** does not mean the channel was deleted. The channel may still appear in Slack and history, yet it is no longer suitable as a delivery target.
- **An active channel** does not guarantee the bot has access. The app may have been uninstalled, the bot removed from the channel, or the token revoked.

Accordingly, send failures must be diagnosed across the message reference, channel state, and credentials. Never fix errors by spawning a new thread immediately upon receiving any failure response.

## 2. Detecting deleted messages

### 2.1. The message_deleted event

If the application needs to track messages deleted from Slack clients, you can subscribe to the Events API for message deletion events matching the conversation type. The event typically supplies the channel, the deleted message's timestamp, and details of the message prior to deletion.

Illustrative payload example:

~~~json
{
  "type": "message_deleted",
  "channel": "C012ABCDEF",
  "deleted_ts": "1730000000.000100",
  "previous_message": {
    "type": "message",
    "user": "U012ABCDEF",
    "ts": "1730000000.000100",
    "text": "Incident INC-2026-031 has been opened."
  },
  "event_ts": "1730000300.000300"
}
~~~

If the deleted message was a reply, the previous message payload can include the thread timestamp pointing to the parent message:

~~~json
{
  "type": "message_deleted",
  "channel": "C012ABCDEF",
  "deleted_ts": "1730000120.000200",
  "previous_message": {
    "type": "message",
    "user": "U012ABCDEF",
    "ts": "1730000120.000200",
    "thread_ts": "1730000000.000100",
    "text": "Confirmed database connection error."
  },
  "event_ts": "1730000400.000400"
}
~~~

The two cases carry different meanings:

- If the deleted timestamp matches the saved parent timestamp, the thread's root message has been deleted. Stop using that parent timestamp for sending replies.
- If the deleted message is a reply, the parent timestamp may still remain valid. Mark only that corresponding reply as deleted; do not invalidate the entire thread simply because one reply disappeared.

Do not rely solely on message text for identification. Use the saved channel ID, timestamp, and business reference. Text contents may collide or have been edited.

### 2.2. Do not assume replies are also deleted

When a parent message is deleted, do not automatically infer that all related replies vanished or that the thread can continue normally. Display behavior and readability depend on the actual state returned by Slack.

If state reconciliation is needed, you can attempt to read the thread via **conversations.replies** while the token still has access. Inspect the response and verify which messages actually remain. If Slack returns an error or the parent is no longer found, mark the old reference as invalid.

Do not restore deleted content by reconstructing it from application records and reposting it as if it were the original parent message. If business tracking must continue, create a new parent message linked to the same incident ID and clearly note that it is a continuation thread.

## 3. Detecting archived or deleted channels

### 3.1. Archived channels

Slack can emit a channel-archival event, typically **channel_archive** for public channels and equivalent events for other conversation types. Upon receiving the event, the application must identify the affected channel ID and locate notifications referencing that channel.

You can check metadata using **conversations.info** if the app still has access. Channel info can indicate the **is_archived** status. Never rely solely on channel names, because channels can be renamed and old names can be reused.

Condensed example response:

~~~json
{
  "ok": true,
  "channel": {
    "id": "C012ABCDEF",
    "name": "support-alerts",
    "is_archived": true
  }
}
~~~

An archived channel can still be identified by ID, but it is no longer a target for posting new messages. Send requests may return an error such as **is_archived**. Inspect the actual response rather than assuming a single error code across every endpoint.

### 3.2. Deleted channels

When a channel is deleted, the old ID no longer points to a usable conversation. Depending on the API and workspace state, requests may return **channel_not_found** or another permission/destination error.

Do not create a new channel and substitute it for the old ID by default. A new channel may have different members, privacy settings, and purpose. Selecting a replacement destination must be confirmed by the notification owner or a workspace administrator.

### 3.3. Distinguishing archived, deleted, and lost access

| Signal | Next check | Handling |
|---|---|---|
| **is_archived = true** | Channel metadata and workspace policy | Request channel unarchival or confirm a new channel |
| **channel_not_found** | Workspace, channel ID, channel status, and app permissions | Verify whether the channel was deleted or the app can no longer see it |
| **not_in_channel** | Bot membership and channel type | Invite the bot to the channel if the channel is still active |
| **missing_scope** | Token OAuth scopes | Grant the right scope and reinstall the app per workflow |
| **invalid_auth / token_revoked** | Credentials and app installation status | Re-issue credentials securely and update secrets |
| **message_not_found / thread_not_found** | Parent timestamp and message state | Mark thread reference invalid and reconcile |

A **channel_not_found** error alone does not prove the channel was deleted. The app might lack visibility into a private channel, or the token might belong to another workspace. Verify using the right credentials and confirm with workspace administrators before changing routing.

## 4. Tracking changes via the Events API

If notifications must react to message or channel modifications, subscribe to relevant events such as:

- **message_deleted**: a message was deleted.
- **channel_archive** and **channel_unarchive**: a public channel was archived or unarchived.
- Equivalent events for private conversations, if supported by the app and permissions.
- Message-changed events if the application must synchronize content edits.

Only subscribe to events required by business logic. A service that strictly pushes outbound notifications does not need to read every message in the workspace. Required scopes depend on event type, conversation type, token, and Slack app configuration; check current scope documentation when enabling Event Subscriptions.

### 4.1. Request verification and duplicate event handling

The event receiver endpoint must verify Slack signatures using the Signing Secret, validate request timestamps to limit replay attacks, and process only verified payloads. A bot token does not replace the Signing Secret during request verification.

Slack may redeliver events when an endpoint fails to respond in time or encounters network issues. Therefore:

1. Verify the request.
2. Inspect the event ID and event type.
3. Record the event ID in an idempotency store.
4. Return HTTP 200 promptly once the event is safely received and stored.
5. Process business logic asynchronously in a worker or queue.
6. If the event ID has already been processed, ignore duplicate deliveries.

Events API envelopes typically contain **event_id**, **event_time**, and an **event** object. Use the event ID for deduplication; never rely solely on message timestamps as a unique key across all events.

Condensed envelope example:

~~~json
{
  "type": "event_callback",
  "team_id": "T012ABCDEF",
  "event_id": "Ev012ABCDEF",
  "event_time": 1730000400,
  "event": {
    "type": "channel_archive",
    "channel": "C012ABCDEF",
    "user": "U012ABCDEF"
  }
}
~~~

Do not handle an archive event by immediately deleting all thread records. Update the channel state and flag affected routes so delivery workers can pause or transition to awaiting confirmation.

### 4.2. Avoiding race conditions and out-of-order events

Events can be retried or arrive after a newer change. For instance, a channel may already have been unarchived when an older archive event finally reaches the queue. Applying events strictly in arrival order could falsely mark the channel as archived.

When processing events, store the event ID, event type, Slack timestamp, and applied state. If an event arrives late, reconcile current state via **conversations.info** when possible. Only update state according to the latest verified information.

Never let an older event overwrite a newer state in the database.

## 5. Managing message and channel references in the database

The application should store reference state separately from business content. A thread record can include:

~~~sql
CREATE TABLE slack_notification_thread (
    id BIGINT PRIMARY KEY,
    workspace_id VARCHAR(32) NOT NULL,
    channel_id VARCHAR(32) NOT NULL,
    parent_ts VARCHAR(32) NOT NULL,
    business_reference VARCHAR(128) NOT NULL,
    channel_state VARCHAR(24) NOT NULL,
    parent_state VARCHAR(24) NOT NULL,
    last_verified_at TIMESTAMP NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    UNIQUE (workspace_id, business_reference)
);
~~~

Internal states that can be used:

| Field | Suggested state | Meaning |
|---|---|---|
| channel_state | ACTIVE | Channel verified as active |
| channel_state | ARCHIVED | Channel verified as archived |
| channel_state | DELETED | Channel verified as no longer existing |
| channel_state | UNKNOWN | State not yet verified |
| parent_state | ACTIVE | Parent message verified present |
| parent_state | DELETED | Parent message deleted |
| parent_state | UNKNOWN | Parent message not yet verified |
| parent_state | REPLACED | Old thread replaced by a new thread |

These states are an internal application model, not mandatory Slack state names. You can add a reply table if you need to track individual reply timestamps separately.

Do not delete thread records when a Slack message is deleted. Retain metadata needed for traceability: business reference, channel ID, parent timestamp, detection time, and invalidation reason. Do not retain full copies of deleted message bodies unless backed by a business requirement and appropriate retention policy.

## 6. Handling stale references

### 6.1. Before sending a reply

Before calling **chat.postMessage** with **thread_ts**, fetch the routing record by workspace and business reference. Verify:

- Does the channel ID belong to the active credentials' workspace?
- Has the channel been verified active?
- Is the parent timestamp still verified as a valid root message?
- Has that incident or business item already been moved to a new thread?
- Does the app/bot still have permission to post to the channel?

If the record is in **DELETED**, **ARCHIVED**, **REPLACED**, or **UNKNOWN** state, do not send a reply blindly. Execute a verification step or transition into a defined recovery workflow.

### 6.2. When the parent message has been deleted

If the parent message was deleted:

1. Mark the old parent reference as **DELETED**.
2. Stop sending replies with the old parent timestamp.
3. Preserve the link to the business reference to keep internal handling history intact.
4. If the incident still requires updates on Slack, create a new parent message in a confirmed channel.
5. Store the new timestamp and mark the old thread as **REPLACED**.
6. Optionally note the incident code and reference to the old thread if still appropriate and permitted to share.

Do not automatically repost the deleted message verbatim. Deleting a message may have been an intentional decision by a user or administrator; automatic recreation could go against that intent.

### 6.3. When the channel is archived

If a channel is archived:

- Mark `channel_state` as **ARCHIVED**.
- Pause posting new messages to that channel.
- Check whether the channel should be unarchived.
- If continuing there is required, ask an authorized user to unarchive it per workspace procedures.
- If choosing a new channel, verify privacy settings, membership, and intended purpose before updating routing.

Do not treat archived as deleted. If the channel is unarchived, its ID may remain unchanged; nevertheless, the application should re-verify channel state and bot permissions before resuming sends.

### 6.4. When the channel has been deleted

If the channel is confirmed deleted, mark the channel reference as **DELETED** and require confirmation of a replacement channel. Create or select the new channel per governance rules, invite the bot if needed, create a new Incoming Webhook if using webhooks, and update the channel ID or webhook secret in configuration.

With the Web API, the new channel ID is used in subsequent requests. With Incoming Webhooks, a new URL bound to the new channel must be created. You cannot redirect an existing webhook by adding a channel field to the payload.

## 7. Handling example in Java/Spring

Receiving Slack events can be decoupled from updating business state. The following example illustrates marking a deleted parent; repository classes and event DTOs represent application models:

~~~java
public void handleMessageDeleted(SlackMessageDeletedEvent event) {
    String channelId = event.channel();
    String deletedTs = event.deletedTs();

    SlackThreadReference reference =
        threadRepository.findByWorkspaceAndChannelAndParentTs(
            event.workspaceId(),
            channelId,
            deletedTs
        );

    if (reference != null) {
        reference.markParentDeleted(event.eventTs());
        threadRepository.save(reference);
        notificationQueue.pauseForBusinessReference(
            reference.getBusinessReference()
        );
        return;
    }

    // If deletedTs is not the saved parent timestamp,
    // it may be a reply. Mark the matching reply if tracked.
    replyRepository.findByChannelAndMessageTs(channelId, deletedTs)
        .ifPresent(reply -> {
            reply.markDeleted(event.eventTs());
            replyRepository.save(reply);
        });
}
~~~

This logic handles only events already verified and deduplicated at the ingestion layer. Ensure the event DTO has passed signature, workspace, and event ID checks before invoking the service.

Before sending a reply, you can check internal state:

~~~java
public void sendThreadUpdate(String businessReference, String text) {
    SlackThreadReference reference =
        threadRepository.findByBusinessReference(businessReference)
            .orElseThrow(() ->
                new IllegalArgumentException("Unknown notification thread")
            );

    if (!reference.canReceiveReply()) {
        throw new IllegalStateException(
            "Slack thread reference is no longer active"
        );
    }

    ChatPostMessageResponse response = methods.chatPostMessage(request ->
        request.channel(reference.getChannelId())
            .text(text)
            .threadTs(reference.getParentTs())
    );

    if (!response.isOk()) {
        slackFailureHandler.handle(reference, response.getError());
        return;
    }

    reference.recordReplySent(response.getTs());
    threadRepository.save(reference);
}
~~~

`canReceiveReply()` is an internal rule: it returns true only when both the channel and parent reference are verified usable. In multi-worker environments, check state within a transaction or use optimistic locking to prevent one worker from sending a reply just after another marks the thread deleted.

Pre-send checks alone cannot eliminate all race conditions: a message or channel can still be deleted immediately after the check. Therefore, handling error responses from Slack remains mandatory.

## 8. Error classification and retry policy

Not every error should be retried. Classify by root cause and recoverability:

| Error category | Examples | Retry? | Action |
|---|---|---|---|
| Parent no longer exists | Invalid thread/message reference | Do not retry with old parent timestamp | Mark stale, reconcile, and create a new thread if approved |
| Channel archived | `is_archived` | Do not retry while channel remains archived | Wait for unarchive or confirm a new channel |
| Channel deleted / inaccessible | `channel_not_found` | Do not retry blindly | Verify deletion, workspace, and membership |
| Missing permissions | `not_in_channel`, `missing_scope` | Do not retry before fixing permissions | Invite bot or grant required scopes |
| Invalid credentials | `token_revoked`, `invalid_auth` | Do not retry with old token | Re-issue credentials and update secrets |
| Rate limit | HTTP 429 / `ratelimited` | Yes | Honor `Retry-After` |
| Transient server errors | HTTP 5xx | Limited retries | Exponential backoff and jitter |
| Ambiguous timeout | No response received | Uncertain | Mark `UNKNOWN`, reconcile before creating a new message |

For HTTP 429, read **Retry-After** and retry only after the delay Slack specifies. For 5xx errors, apply exponential backoff, jitter, and a maximum attempt cap.

On timeout after sending a parent message, Slack may have created the message while the response was lost. Never create a new parent immediately. Mark the attempt **UNKNOWN**, reconcile via business reference or received events, and only then decide whether to create a replacement message.

## 9. Safe recovery workflow

A consistent recovery workflow can proceed as follows:

1. **Halt sends to the failing reference**: pause replies using the suspected channel ID or parent timestamp.
2. **Identify the target object**: determine whether the failure involves a message, channel, membership, or credentials.
3. **Reconcile with Slack**: use verified events, **conversations.info**, or **conversations.replies** if the token still has access.
4. **Update internal state**: set `ACTIVE`, `ARCHIVED`, `DELETED`, `UNKNOWN`, or `REPLACED`.
5. **Request confirmation of a new destination if needed**: verify the new channel, privacy, membership, and recipients.
6. **Recreate the reference**: post a new parent via **chat.postMessage** and save the returned timestamp, or create a new webhook for the chosen channel.
7. **Resume the queue**: resume delivery only after routing is verified.
8. **Record history**: save the business reference, old/new references, cause, and recovery timestamp.

If state cannot be verified, keep notifications pending. Never fall back automatically to a similarly named channel or DM the incident creator, as those targets may not be authorized to receive the content.

## 10. Testing checklist

Use a test workspace and test channel to validate these scenarios:

1. Create a parent message and persist its channel ID and timestamp.
2. Delete a reply and verify the application marks only that reply as deleted.
3. Delete the parent message and verify the application stops sending replies using the old parent timestamp.
4. Deliver the same `message_deleted` event multiple times and confirm it is processed once per event ID.
5. Archive the test channel and verify the queue pauses sends to that channel.
6. Unarchive the test channel and verify the application re-validates state before resuming sends.
7. Delete the test channel or simulate a non-existent channel; confirm it does not automatically switch to another channel.
8. Revoke app permissions in a test environment and confirm credential/permission errors are classified separately.
9. Deliver an out-of-order archive event after the channel was unarchived and confirm the newer state is not overwritten.
10. Simulate a timeout when creating a parent and confirm a duplicate thread is not created blindly.
11. Confirm logs capture event ID, workspace ID, channel ID, timestamp, and business reference without exposing tokens or Signing Secrets.
12. Test the recovery flow creating a new parent linked to the old incident and clearly recording the replacement thread status.

## 11. Design principles

Treat channel ID, parent timestamp, and business reference as lifecycle-bound references rather than immutable data. Use **message_deleted** to detect deleted messages and appropriate archive/unarchive events to track channel status. Re-verify with the Slack API when necessary while guarding against duplicate and late-arriving events.

When a parent is deleted, stop replying to the old timestamp. When a channel is archived, pause delivery and confirm whether to restore or switch destinations. When a channel is deleted, update to a new channel only after owner confirmation. For any ambiguous error, hold state for reconciliation instead of retrying blindly.

Managing references this way helps Java/Spring systems keep delivering notifications to the right destination, maintain linkage with business incidents, and avoid sending content to unintended channels or recipients when Slack references change.

## 12. Official references

- [Slack Events API](https://docs.slack.dev/apis/events-api/)
- [message_deleted event](https://docs.slack.dev/reference/events/message_deleted/)
- [channel_archive event](https://docs.slack.dev/reference/events/channel_archive/)
- [channel_unarchive event](https://docs.slack.dev/reference/events/channel_unarchive/)
- [conversations.info](https://docs.slack.dev/reference/methods/conversations.info/)
- [conversations.replies](https://docs.slack.dev/reference/methods/conversations.replies/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [chat.delete](https://docs.slack.dev/reference/methods/chat.delete/)
