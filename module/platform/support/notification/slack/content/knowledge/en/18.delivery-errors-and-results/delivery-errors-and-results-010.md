# Upload completion errors, canceling scheduled messages, and updating non-existent messages

Some Slack errors occur near the end of a resource's lifecycle: file bytes were uploaded but sharing was not completed; a scheduled message needs to be canceled but is almost due to post; or the application wants to update a message that has already been deleted. These cases must be handled according to the resource's actual state. Mechanically resending the same request can create duplicate files, stale notifications, or unintended new messages.

Three operations to distinguish:

- `files.completeUploadExternal` completes an upload initiated via `files.getUploadURLExternal` and optionally shares the file.
- `chat.deleteScheduledMessage` deletes a message still waiting in the scheduled queue.
- `chat.update` edits an existing message in a conversation using `channel` and timestamp `ts`.

The IDs of these three resource types are not interchangeable. `file_id` identifies a file, `scheduled_message_id` identifies a pending scheduled message, and `ts` identifies a posted message. In Java/Spring, persist the right ID type, state, and matching channel/workspace so you know whether to proceed, reconcile, or stop.

## 1. Distinguishing the three lifecycles

| Resource | Created via | Terminal operation | Primary identifier | States to track |
|---|---|---|---|---|
| File upload | `files.getUploadURLExternal` + POST bytes | `files.completeUploadExternal` | `file_id` | `TICKET_ISSUED`, `BYTES_UPLOADED`, `COMPLETING`, `SHARED`, `FAILED`, `UNKNOWN` |
| Scheduled message | `chat.scheduleMessage` | `chat.deleteScheduledMessage` or auto-post at due time | `scheduled_message_id` | `SCHEDULED`, `CANCEL_REQUESTED`, `CANCELED`, `POSTED`, `UNKNOWN` |
| Posted message | `chat.postMessage` or scheduled message once posted | `chat.update` or `chat.delete` | `channel` + `ts` | `POSTED`, `UPDATED`, `DELETED`, `NOT_FOUND`, `UNKNOWN` |

Do not pass `file_id` to `chat.update`, do not use `scheduled_message_id` as `ts`, and do not use a message timestamp in place of a scheduled message ID. Once a scheduled message is posted, it becomes a regular message with its own timestamp.

## 2. Completing uploads with `files.completeUploadExternal`

Slack uses a three-step upload flow:

1. Call `files.getUploadURLExternal` with `filename` and `length` to receive `upload_url` and `file_id`.
2. POST the raw bytes to `upload_url`.
3. Call `files.completeUploadExternal` with `file_id` and optional sharing info.

Only the third step completes the upload in Slack. Without calling `files.completeUploadExternal`, the file and associated metadata are discarded. Omitting `channel_id`/`channels` leaves the file private rather than appearing in a conversation.

`files.completeUploadExternal` requires the `files:write` scope and may be called only once per upload. A successful response typically has `ok: true` and a `files` array containing file IDs/names. Always check `ok`; never treat a successful byte POST as proof the file was shared.

### Example call with the Slack Java SDK

```java
FilesCompleteUploadExternalResponse response =
    methods.filesCompleteUploadExternal(req -> req
        .files(List.of(
            new FilesCompleteUploadExternalRequest.FileDetails(fileId, title)))
        .channelId(channelId)
        .initialComment("The report is ready."));

if (!response.isOk()) {
    String error = response.getError();
    // Classify upload completion error; do not blindly call again.
}
```

This pattern follows current Slack Java SDK models; `FileDetails` types and builders may vary across versions. Use the exact model from your pinned dependency. `fileId` must be the ID returned by the upload ticket; `channelId` must belong to the active workspace/install and the bot must have access to the target conversation.

## 3. Classifying upload completion errors

Common errors can be grouped by root cause:

| Error code | Meaning | Handling approach |
|---|---|---|
| `file_not_found` | File from upload ticket not found | Check file ID, byte POST result, and ticket age; if ticket is invalid, start a new upload flow |
| `invalid_arguments`, `missing_argument`, `invalid_array_arg` | Invalid arguments or `files` structure | Fix request builder, data types, and JSON before creating a new upload |
| `invalid_blocks` | Malformed intro blocks for the file | Validate Block Kit; if `initial_comment` is set, note that `blocks` is ignored |
| `msg_too_long` | `initial_comment` or blocks too long | Shorten comment/blocks and start a new upload |
| `channel_not_found`, `invalid_channel` | Wrong channel ID or outside accessible scope | Check workspace, channel ID, and installation |
| `no_permission`, `not_in_channel`, `posting_to_channel_denied` | Token/app lacks permission to share to the channel | Check membership, scopes, and workspace policy; do not retry before permissions are fixed |
| `blocked_file_type`, `file_type_not_allowed`, `file_uploads_except_images_disabled` | Workspace blocks file type or allows images only | Choose a permitted file type or use another storage system per policy |
| `slack_connect_blocked_file_type`, `slack_connect_file_upload_sharing_blocked` | Slack Connect policy blocks file | Discuss with admin/partner; do not evade by renaming extensions |
| `channels_limit_exceeded` | Exceeded 100 destinations in one request | Reduce destination list and redesign sharing |
| `missing_scope`, `invalid_auth`, `token_revoked` | Invalid token or missing permission | Fix credentials/scopes and installation before starting a new flow |
| `ratelimited` | Rate limit exceeded | Read HTTP `Retry-After` header and reschedule per Slack's requirement |
| `internal_error`, `service_unavailable`, `fatal_error` | Service error; partial operation may have succeeded | Mark `UNKNOWN` and reconcile file state before retrying |

Slack explicitly notes that some internal or fatal errors may occur after part of an operation succeeded. Therefore, never assume `ok: false` always means zero changes took place.

### Why not call complete a second time?

This method must be invoked only once per upload. If the response indicates a clear input error, fix the data and create a new upload ticket, upload bytes, and complete under a fresh lifecycle. If the completion request times out or returns a service error with an undetermined outcome, first reconcile the file ID using an appropriate file-read method like `files.info` if the app holds `files:read` and access permissions. Confirm whether the file was shared or remains private before deciding to create a new upload.

Do not resend the same `file_id` solely because the client missed the response. Doing so can violate the single-call rule and put application state out of sync with Slack.

## 4. Persisting upload state for recovery

The application should persist each stage's state to the database rather than keeping file IDs only in memory:

```text
NEW
  -> TICKET_ISSUED
  -> BYTES_UPLOADED
  -> COMPLETION_REQUESTED
  -> SHARED

Clear failure -> FAILED
Unclear complete outcome -> UNKNOWN
```

An upload record may store:

| Field | Purpose |
|---|---|
| `upload_job_id` | Internal ID to track the job |
| `workspace_id` | Workspace/installation owning the file |
| `file_id` | Slack ID returned from the upload ticket |
| `target_channel_id` | Intended sharing destination |
| `upload_state` | State across the three upload steps |
| `completion_attempted_at` | Timestamp when complete call started |
| `slack_error` | Normalized error code, if any |
| `correlation_id` | Links logs, queues, and business events |

Never store `upload_url` in logs; if persisted temporarily to resume a job, protect it as a secret and limit its lifetime. Mark `SHARED` only when the completion response confirms success or reconciliation proves the file was shared to the intended destination.

## 5. Scheduling and storing messages with `chat.scheduleMessage`

`chat.scheduleMessage` queues a message for future delivery. The method requires scope `chat:write`, `channel`, and `post_at` as a future Unix timestamp. A successful response returns `scheduled_message_id`, `channel`, and `post_at`.

Example:

```java
ChatScheduleMessageResponse response = methods.chatScheduleMessage(req -> req
    .channel(channelId)
    .postAt(postAtEpochSeconds)
    .text("Reminder for the team to review the ops report."));

if (!response.isOk()) {
    throw new IllegalStateException("Schedule failed: " + response.getError());
}

String scheduledId = response.getScheduledMessageId();
```

Save `scheduled_message_id` together with channel and workspace as soon as the response arrives. This ID differs from the `ts` of the message created once the scheduled message actually posts.

### Known limits

- Slack allows scheduling up to 120 days in the future. Further out returns `time_too_far`.
- Time cannot be in the past; common error is `time_in_past`.
- You cannot schedule more than 30 messages within the same 5-minute window for one channel; exceeding this may return `restricted_too_many`.
- When using `blocks`, `text` serves as fallback for notifications; without blocks, `text` is the primary content.
- Current Slack documentation warns of a bug: messages scheduled with `chat.scheduleMessage` will not post if the request includes the `metadata` parameter. Do not add `metadata` to schedule requests until official docs confirm the issue is resolved.

## 6. Canceling schedules with `chat.deleteScheduledMessage`

To cancel a pending scheduled message, call `chat.deleteScheduledMessage` with two required arguments:

- `channel`: channel where the message was scheduled.
- `scheduled_message_id`: ID received from the `chat.scheduleMessage` response.

The method requires scope `chat:write`. Example:

```java
ChatDeleteScheduledMessageResponse response =
    methods.chatDeleteScheduledMessage(req -> req
        .channel(channelId)
        .scheduledMessageId(scheduledMessageId));

if (!response.isOk()) {
    String error = response.getError();
    // Classify schedule state; do not treat every error as retryable.
}
```

### The 60-second window

Slack does not allow canceling a scheduled message that has already posted or is due to post within 60 seconds of the cancel request. Attempting to cancel returns `invalid_scheduled_message_id`. This error code can also mean the ID is invalid, already deleted, or already posted.

Therefore, `invalid_scheduled_message_id` is insufficient to conclude cancellation succeeded. Verify state before updating the internal record:

1. Verify `channel` and `scheduled_message_id` match the stored pair.
2. Call `chat.scheduledMessages.list` to look for still-pending schedules.
3. If the ID still appears, check `post_at`; if under 60 seconds remain, wait for the message to transition or report that cancellation came too late.
4. If the ID no longer appears in the list, reconcile the conversation to determine whether the message was posted or the schedule was deleted.
5. Mark `CANCELED` only with proper confirmation; if still undetermined, keep `UNKNOWN`.

`chat.scheduledMessages.list` returns only schedules created via `chat.scheduleMessage` using the same token; it does not list schedules created by users via the Slack UI. This method paginates via `response_metadata.next_cursor`.

### When the message has already posted

Once a scheduled message posts, `chat.deleteScheduledMessage` is no longer the appropriate method. If business rules allow deleting a posted message, obtain the message's actual `ts` and call `chat.delete` with `channel` and `ts`. Bot tokens can delete only messages posted by that bot; user tokens can delete only messages that user is permitted to delete. Never pass `scheduled_message_id` to `chat.delete`.

If deletion is not permitted or no longer appropriate, you can post a follow-up correction message per business workflow. Do not auto-post corrections if doing so adds noise or exposes unnecessary details.

## 7. Errors when canceling scheduled messages

| Error code | Possible causes | Handling approach |
|---|---|---|
| `invalid_scheduled_message_id` | Wrong ID, already deleted/posted, or under 60 seconds before post time | Reconcile with `chat.scheduledMessages.list` and conversation; no continuous retries |
| `channel_not_found` | Wrong or no longer valid channel ID | Check channel/workspace mapping |
| `missing_scope` | Token lacks `chat:write` | Add scope and reinstall app per workflow |
| `invalid_auth`, `token_expired`, `token_revoked` | Invalid credentials | Fix token/installation then retry if schedule is still pending |
| `no_permission`, `access_denied` | Token lacks permission over the schedule/conversation | Check owner, workspace, and app permissions |
| `ratelimited` | Method rate-limited | Honor `Retry-After` |
| `internal_error`, `service_unavailable`, `fatal_error` | Service error or unclear outcome | Mark `UNKNOWN`, reconcile before calling again |

A timeout when calling cancel also creates an uncertain state: Slack may have deleted the schedule while the response was lost. Before retrying, check whether the schedule is still pending. If it disappeared, verify whether the message posted or was canceled by another operation.

## 8. Reconciling schedules with `chat.scheduledMessages.list`

When the response of a schedule or cancel call is lost, listing pending schedules helps resynchronize state. This method accepts `channel`, `oldest`/`latest` range, `limit`, and `cursor` as needed.

Logic example:

```java
ChatScheduledMessagesListResponse page = methods.chatScheduledMessagesList(req -> req
    .channel(channelId)
    .limit(100));

if (!page.isOk()) {
    // Record list-read failure and keep reconciliation incomplete.
} else {
    // Match scheduled_message_id in the pending list.
}
```

Response class and builder names may differ by Slack Java SDK version. When multiple pages exist, pass `response_metadata.next_cursor` verbatim to the next call. Do not match solely on text content since multiple schedules may share identical text; prefer stored ID, channel, post time, and internal correlation ID.

If a schedule request times out before the application receives `scheduled_message_id`, you can use the pending list to reconcile by the same token, channel, `post_at`, and expected content. Because identical messages may exist, if a unique record cannot be identified, do not create another schedule automatically; transition to `UNKNOWN` handling to avoid duplicate sends.

## 9. Updating messages with `chat.update`

`chat.update` edits an existing message. The request requires:

- `channel`: conversation containing the message.
- `ts`: exact timestamp of the message.
- `text`, `blocks`, or `markdown_text` per method-supported formats.

The method requires scope `chat:write`. Bots can update messages posted by that same bot; user tokens are constrained by the user's message-editing permissions. Ephemeral messages cannot be updated via `chat.update`.

Example:

```java
ChatUpdateResponse response = methods.chatUpdate(req -> req
    .channel(channelId)
    .ts(messageTs)
    .text("Processing status: completed."));

if (!response.isOk()) {
    String error = response.getError();
    // Handle message_not_found and permission errors separately.
}
```

`messageTs` must be stored and passed as a `String`, preserving all digits after the decimal point. Never parse it as `double`, `long`, or epoch milliseconds and reformat it. Both `channel` and `ts` must point to the exact message in the right workspace.

## 10. Handling `message_not_found`

`message_not_found` means Slack could not find a message at the requested timestamp. Common causes:

- The message was deleted by a user or application.
- `ts` was stored incorrectly, rounded, or reformatted.
- `channel` is not the channel containing that message.
- The app is using a token/installation from another workspace.
- The message belongs to another thread, or a reply timestamp was mistakenly used instead of the parent message.
- The message is no longer available in a conversation accessible to the app.

Do not retry `chat.update` with the same `channel`/`ts` pair if the message genuinely no longer exists. Retrying helps only for transient errors like `internal_error` or `service_unavailable`; it cannot recreate a deleted message.

### Similar errors with different meanings

| Error code | Meaning | Action |
|---|---|---|
| `message_not_found` | No message at the requested timestamp | Verify ID/channel; if deleted, take the appropriate business branch |
| `cant_update_message` | Authenticated identity lacks permission to edit that message | Check message author and token; bots edit only their own messages |
| `edit_window_closed` | Workspace settings disallow editing messages at this time | Respect policy; post a follow-up if business rules allow |
| `is_inactive` | Channel is frozen, archived, or deleted | Verify channel status and approved replacement destination |
| `external_channel_migrating` | Channel is currently migrating | Wait for migration to stabilize and perform bounded retry |
| `streaming_state_conflict` | Message is currently in streaming state | Wait for stream completion or use streaming APIs per lifecycle |
| `missing_scope` / `no_permission` | Token lacks scope or app lacks permission | Fix scope, installation, or membership |
| `invalid_blocks`, `block_mismatch` | New content is invalid or incompatible with current block type | Fix payload and validate schema before sending |

Do not collapse these codes into `message_not_found`. A permission or edit-window error requires different handling than a deleted message.

### Verifying a message before updating

If the app has appropriate read scopes and conversation access, you can use the corresponding history/replies method to confirm the message still exists. Check the exact channel, timestamp, and thread context. If the app lacks read permissions, never infer the message was deleted merely because a permission-limited query could not find it.

Persist the timestamp from the `chat.postMessage` response as soon as the message is created. For threads, store `root_ts` and `reply_ts` separately; never swap them. If a reply is deleted while the root remains, updates to the root must use the root timestamp.

## 11. Should you post a new message when the old one is gone?

Do not automatically convert every `message_not_found` error into `chat.postMessage`. The message may have been intentionally deleted by a user, its content may have expired, or another workflow may have superseded it. Creating a new message in every case can resurrect information a user deliberately removed.

Post a replacement message only when business rules allow and explicit criteria apply—for example, current status must stay visible to the team. In that case:

1. Record the old message as `NOT_FOUND`.
2. Verify the business event is still active and has no replacement message yet.
3. Create a new message via `chat.postMessage`.
4. Store the new `channel` and `ts`; never overwrite the old timestamp.
5. Attach a correlation ID or reference to the business record for reconciliation.
6. If needed, state clearly that this is a fresh update rather than implying the old message was restored.

If the old message was deleted because data is no longer permitted to be displayed, do not create a replacement. Transition business state to `CANCELED`, `SUPPRESSED`, or the appropriate application state.

## 12. Storing exact states and IDs in Java/Spring

A Slack resource tracking table should keep identifiers and states distinct:

```sql
CREATE TABLE slack_delivery_resource (
    resource_id          VARCHAR(64) PRIMARY KEY,
    workspace_id         VARCHAR(64) NOT NULL,
    channel_id           VARCHAR(64),
    file_id              VARCHAR(64),
    scheduled_message_id VARCHAR(64),
    message_ts           VARCHAR(32),
    thread_root_ts       VARCHAR(32),
    resource_state       VARCHAR(32) NOT NULL,
    last_slack_error     VARCHAR(128),
    correlation_id       VARCHAR(128),
    updated_at           TIMESTAMP NOT NULL
);
```

This schema is illustrative. In real systems, file uploads, scheduled messages, and posted messages can be separated into dedicated tables so each has proper data constraints. What matters is that `scheduled_message_id` and `message_ts` are distinct fields, and timestamps are stored as strings.

An internal enum can represent outcomes:

```java
enum SlackResourceState {
    UPLOAD_PENDING,
    UPLOAD_BYTES_SENT,
    UPLOAD_COMPLETING,
    FILE_SHARED,
    SCHEDULED,
    CANCEL_REQUESTED,
    CANCELED,
    POSTED,
    UPDATED,
    DELETED,
    NOT_FOUND,
    UNKNOWN,
    FAILED
}
```

These states are defined by the application, not returned by Slack. Every state transition must be durably recorded before or after the API call per an appropriate outbox/transaction design so the application can resume reconciliation after process restarts.

## 13. Error classification and recovery decisions

| Operation | Error | Classification | Action |
|---|---|---|---|
| Complete upload | `file_not_found` | Invalid ticket/file ID | Check upload stage; start new upload flow if ticket is broken |
| Complete upload | `invalid_blocks`, `msg_too_long` | Payload | Fix comment/blocks then start new upload flow |
| Complete upload | `no_permission`, `not_in_channel`, `blocked_file_type` | Permission/policy | Fix membership or pick permitted file/destination |
| Complete upload | `internal_error`, `fatal_error`, timeout | Potentially unclear outcome | Reconcile file ID before re-uploading |
| Delete scheduled | `invalid_scheduled_message_id` | Stale ID, already posted/deleted, or under 60s | List pending and check posted messages |
| Delete scheduled | `missing_scope`, `no_permission` | Permissions | Fix token/scope/installation |
| Delete scheduled | `ratelimited` | Transient | Honor `Retry-After` |
| Update message | `message_not_found` | Message no longer at `ts` | Verify channel/timestamp; do not retry unchanged |
| Update message | `cant_update_message`, `edit_window_closed` | Permission/policy | Check author and settings; follow up if allowed |
| Update message | `internal_error`, `service_unavailable` | Transient | Bounded retry after verifying message remains valid target |

`internal_error`, `fatal_error`, and timeout errors require caution because the operation may have partially succeeded. ID, payload, permission, and policy errors are never solved by continuous retries.

## 14. Avoiding race conditions when canceling or updating

A scheduled message can be posted by Slack at the exact moment the application sends a cancel request. Similarly, a user can delete a message while a worker prepares an update. To prevent overwriting state incorrectly:

- Use optimistic locking or a version column when updating database state.
- Allow only one worker to process a resource at a time via leases/claims.
- Record `CANCEL_REQUESTED` before calling the API, then transition to `CANCELED`, `POSTED`, or `UNKNOWN` per response/reconciliation.
- For `chat.update`, if the message is gone, never auto-create a new message inside the same retry branch.
- Use an internal idempotency key per notification job to stop two workers from executing the same operation.
- Do not assume Slack provides a universal idempotency key for complete upload, schedule, cancel, or update.

Example state transitions when canceling a schedule:

```mermaid
stateDiagram-v2
    [*] --> SCHEDULED
    SCHEDULED --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELED: deleteScheduledMessage ok:true
    CANCEL_REQUESTED --> POSTED: due time passed and message appeared
    CANCEL_REQUESTED --> SCHEDULED: clear error response, schedule still pending
    CANCEL_REQUESTED --> UNKNOWN: timeout or un-reconciled invalid ID
    UNKNOWN --> CANCELED: list confirms canceled
    UNKNOWN --> POSTED: confirmed message posted
    UNKNOWN --> SCHEDULED: schedule still pending and actionable
```

## 15. Testing lifecycle errors

Tests should verify resource state and recovery decisions, not merely exception throwing:

- Upload bytes succeed yet complete returns `file_not_found`; application does not mark file shared.
- Complete returns `ok: true`; file ID and target channel are saved accurately.
- Complete times out; application marks `UNKNOWN` and reconciles before starting a new upload.
- `internal_error` or `fatal_error` does not cause infinite complete loops on the same upload.
- `no_permission`, `not_in_channel`, `blocked_file_type` are not retried like network errors.
- Canceling a pending schedule succeeds with the right `channel` and `scheduled_message_id`.
- Schedule with under 60s remaining returns `invalid_scheduled_message_id`; application checks pending list and posted messages.
- Canceling an already posted schedule does not falsely mark `CANCELED`.
- `chat.scheduledMessages.list` is used only to reconcile schedules created by the same token and handles pagination.
- `chat.update` with `message_not_found` does not post a new message if business rules disallow it.
- `cant_update_message` and `edit_window_closed` are distinguished from `message_not_found`.
- Bots cannot update others' messages; ephemeral messages are excluded from the update flow.
- Decimal timestamps are stored as `String` and remain unaltered across `chat.update` calls.
- Two concurrent workers cannot simultaneously complete, cancel, or post replacements for one resource.
- Logs contain no tokens, upload URLs, webhook URLs, or sensitive file contents.

Unit tests can mock `MethodsClient` to produce `ok:false` responses per error code. Integration tests should use a sandbox workspace/channel to verify real files, scheduled messages, and messages. Never test near-due schedule cancellation or message deletion in production without an approved test procedure.

## 16. Incident handling runbook

When any of the three operations fail, act according to the resource type:

**Upload completion:** identify upload ticket, file ID, and byte POST outcome; check `ok/error`; if outcome is unclear, reconcile the file; if payload/permission failed, fix root cause and start a new upload flow; never blindly call complete a second time.

**Canceling schedules:** use `channel` and `scheduled_message_id`; on `invalid_scheduled_message_id`, inspect pending schedules and the conversation; if the message already posted or is within 60 seconds, handle as a regular message per policy; never confuse scheduled ID with `ts`.

**Updating messages:** verify original channel and `ts`; distinguish `message_not_found` from author/permission/edit-window/channel failures; if the message was deleted, post a replacement only when permitted by business rules and save the new timestamp separately.

Each incident record must retain correlation ID, Slack method, resource ID, error code, before/after state, and recovery decision. Never write credentials or secret URLs to logs.

## 17. References

- [Slack: files.completeUploadExternal](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [Slack: files.getUploadURLExternal](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [Slack: chat.scheduleMessage](https://docs.slack.dev/reference/methods/chat.scheduleMessage/)
- [Slack: chat.deleteScheduledMessage](https://docs.slack.dev/reference/methods/chat.deleteScheduledMessage/)
- [Slack: chat.scheduledMessages.list](https://docs.slack.dev/reference/methods/chat.scheduledMessages.list/)
- [Slack: chat.update](https://docs.slack.dev/reference/methods/chat.update/)
- [Slack: chat.delete](https://docs.slack.dev/reference/methods/chat.delete/)

## 18. Key principles to remember

`files.completeUploadExternal` is the final step of an upload and may be called only once per upload; if the outcome is unclear, reconcile the file ID before starting a new flow. `chat.deleteScheduledMessage` cancels only pending schedules and cannot cancel once the message has posted or is within 60 seconds of posting. `chat.update` requires the exact channel and timestamp of an existing message, and the token must have permission to edit it.

In Java/Spring, store `file_id`, `scheduled_message_id`, and `ts` separately, keep timestamps as strings, persist state at every step, and handle `UNKNOWN` when responses are inconclusive. Do not retry ID, payload, permission, or policy errors like network errors; do not automatically post replacement messages when old messages are gone unless explicitly permitted by business rules. Lifecycle-aware handling prevents duplicate files, unintended scheduled posts, and resurrecting notifications that users already deleted.
