# Deleting Messages with `chat.delete` Based on Identity and Permissions

## `chat.delete` deletes messages under the identity of the calling token

The Slack Web API provides the `chat.delete` method to delete a message in a conversation. In a Java/Spring application, this call must specify the exact channel and timestamp of the message, using a token with appropriate permissions. Slack evaluates the operation based on the identity represented by the token; having a message-posting scope does not mean the token can delete arbitrary messages across the workspace.

The key principle is that **a token can only delete messages that the authenticated identity has permission to delete**. In typical cases:

- A bot token represents the Slack app's bot. The bot can delete messages posted by that same bot, provided the app remains installed, the token is valid, and the bot has access to the conversation.
- A user token represents an authorizing user. That user can delete messages they posted themselves according to the permissions Slack grants their account.
- Another bot token or another user's token cannot be used as a generic administrative privilege to delete someone else's messages arbitrarily via `chat.delete`.

OAuth scopes and authorship are two separate requirements. `chat:write` is the scope commonly used for Web API write operations including `chat.delete`; the scope does not make the bot the author of messages posted by others, nor does it replace channel membership or workspace policies.

```mermaid
flowchart TD
    A[Application requests message deletion] --> B[Select token and workspace]
    B --> C{Token valid and has chat:write?}
    C -->|No| D[Auth error or missing_scope]
    C -->|Yes| E{Token identity allowed to delete message?}
    E -->|No| F[cant_delete_message or access error]
    E -->|Yes| G[POST chat.delete with channel and ts]
    G --> H{Slack API returns ok=true?}
    H -->|Yes| I[Record as deleted]
    H -->|No| J[Classify error and handle]
```

## Identifying the exact message to delete

`chat.delete` requires two primary values:

| Parameter | Meaning |
|---|---|
| `channel` | ID of the conversation containing the message |
| `ts` | Exact timestamp of the message to delete |

`ts` is the value Slack returned when posting the message, such as from `chat.postMessage`. Store the raw timestamp string, for example `1734000000.000100`; do not convert it to a floating-point number or round it, as losing precision could point to the wrong message.

Example response after sending:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1734000000.000100",
  "message": {
    "text": "Ticket SUP-4821 has been received"
  }
}
```

The application should store the `channel` + `ts` pair along with the event ID or business ID in its data store. That way, a retraction operation can locate the exact message posted by the application. Do not try to find a message by guessing a timestamp from business event time or using another message's timestamp.

### Root messages and replies in a thread

Every message in a thread has its own timestamp. A reply's `thread_ts` points to the root message, while the reply's `ts` is the timestamp of that reply itself. To delete a reply, pass the reply's `ts` along with the channel. To delete the root message, pass the root message's `ts`.

Do not pass `thread_ts` instead of `ts` when the target is deleting a specific reply. Before deleting a root message, understand the impact on the thread context and replies under current Slack behavior; test in a staging workspace with sample threads, and do not assume deleting the root message behaves the same as deleting a standalone reply. If conversation history needs to be preserved, consider updating the content or marking status instead of deleting the thread's starting point.

## OAuth permissions and token identity

### Bot token

A bot token represents the bot user belonging to the Slack app. If the application posted an alert using a bot token, that same bot identity is normally used to retract it. The bot needs the `chat:write` scope, must be installed in the right workspace, and must have access to the relevant conversation.

Example: the bot posts a temporary alert to `#support-oncall` and then discovers the alert was generated from bad data. If the bot still has access and posted that message, the application can call `chat.delete` with the saved `channel` and `ts`.

### User token

A user token represents a user who authorized the app. Using a user token does not automatically elevate the application to admin privileges; Slack still evaluates the operation against that user and the granted scopes. If that user is not the message author, do not assume their user token can delete someone else's message.

For automated notification systems, a bot token is usually the better choice since messages are posted under the bot identity. Only use a user token when there is an explicit requirement to act on behalf of a user and the organization has approved that model. Never store personal staff tokens as a fallback to bypass bot permission errors.

### Scopes do not replace authorship

`chat:write` allows a token to invoke write operations supported by that scope. However, Slack still enforces ownership identity on the message. When receiving `cant_delete_message`, adding scopes or reinstalling the app does not turn someone else's message into the bot's message. Verify the actual author, the token in use, and the appropriate administrative workflow.

If administrators need to remove content posted by others, use moderation workflows or administrative tools supported by Slack and the organization for that scenario. Do not treat `chat.delete` as an unrestricted deletion API, and do not swap tokens to another identity to bypass authorship checks.

## Calling `chat.delete` with the Slack SDK for Java

With the Slack SDK for Java, you can call the method via `MethodsClient`. Example:

```java
public void deleteMessage(String channelId, String messageTs) {
    ChatDeleteResponse response = methods.chatDelete(request -> request
        .channel(channelId)
        .ts(messageTs)
    );

    if (!response.isOk()) {
        throw new SlackDeleteException(response.getError());
    }
}
```

`methods` is built from the Slack app token or user token configured for the right workspace. Do not pass tokens in command parameters or write tokens to logs. Check `isOk()` and `getError()`; an HTTP request may succeed at the transport layer while the Slack API returns `ok: false` if the message cannot be deleted.

Example creating a client with a bot token loaded from a secret store:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);
```

In a Spring application, inject the client as a bean or gateway so it can be mocked in tests. Never instantiate clients with hard-coded tokens in source code or committed configuration files.

## Calling `chat.delete` via HTTP

`chat.delete` is a Web API method invoked via an HTTP POST to Slack's endpoint:

```http
POST https://slack.com/api/chat.delete
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json; charset=utf-8
```

```json
{
  "channel": "C0123456789",
  "ts": "1734000000.000100"
}
```

The token in the example is a placeholder only. In real environments, retrieve credentials from a secret manager and ensure the HTTP client does not log or trace the `Authorization` header.

A successful response typically looks like:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1734000000.000100"
}
```

Only mark the message as deleted when `ok` is `true`. If the HTTP status succeeds but the JSON has `ok: false`, treat it as a failure at the Slack API layer. For HTTP `429`, read `Retry-After` and wait the specified duration; on timeouts, the outcome may be unknown, so reconcile before retrying.

## Classifying deletion errors

Do not retry all errors identically. Common responses should be classified by root cause:

| Error or symptom | Possible cause | Appropriate action |
|---|---|---|
| `cant_delete_message` | Token identity is not the author or lacks permission to delete the message | Verify message author and token; escalate to moderation workflow if removing others' content |
| `message_not_found` | Message does not exist, was already deleted, or timestamp is incorrect | Verify `channel` + `ts`; if already deleted, sync local state per policy |
| `channel_not_found` | Wrong channel ID, belongs to another workspace, or token lacks access | Verify workspace, channel ID, and access permissions |
| `not_in_channel` | Bot is not a member of the target conversation | Verify membership and channel policy; do not retry continuously |
| `missing_scope` | Token has not been granted the required scope | Review `chat:write` and authorization/reinstall workflow |
| `invalid_auth` or `token_revoked` | Token is invalid or has been revoked | Check secret and app installation status; do not repeat requests with the same credentials |
| HTTP `429` | Rate limit | Wait per `Retry-After`, enqueue, and retry within limits |
| HTTP `5xx` or timeout | Transient error or no response received | Mark outcome unknown if needed; reconcile before resending |

Exact error names may vary by method or change across Slack API versions. Log sanitized error codes, method, workspace, channel ID, and relevant timestamp for diagnosis; never log tokens, webhook URLs, or sensitive payloads.

### Handling already-deleted messages

If the application receives `message_not_found`, the message may have been deleted earlier by a user, or the application may be using the wrong timestamp or channel. Do not default all cases to success. You can mark the local state as `ABSENT` or `ALREADY_REMOVED` after verifying the error scope against the response and system policy.

Deletion is not always reversible. If an audit trail is required, store a minimal record of the deletion request, requester, target, timestamp, and outcome in a system with an appropriate retention policy. Do not copy sensitive message contents into audit logs solely to prove the action occurred.

## Designing a safe deletion workflow in Java/Spring

Do not allow arbitrary services to invoke `chat.delete` simply by passing an arbitrary timestamp. Build a service with an explicit policy that only permits deleting messages managed by the application or backed by valid authorization.

A sent message record managed by the application can store:

| Field | Purpose |
|---|---|
| `eventId` | Links the message to the source business event |
| `workspaceId` | Identifies the workspace the token must belong to |
| `channelId` | Conversation where the message was posted |
| `messageTs` | Exact timestamp returned by Slack |
| `authorType` / `authorId` | Identity that sent the message, e.g., bot identity |
| `deliveryStatus` | Current delivery state |
| `deletionStatus` | Deletion request status and outcome |
| `requestedBy` | User or process requesting deletion |
| `deletedAt` | Timestamp when Slack confirmed deletion |

When receiving a deletion request, the service should:

1. Load the message record by internal ID—never accept arbitrary `channel` and `ts` from untrusted clients.
2. Verify the workspace and Slack identity of the token match the stored message.
3. Enforce business policy: deletion reason, current status, time window, or authorized roles.
4. Call `chat.delete` with the stored channel and timestamp.
5. Check `ok` in the response and classify errors before mutating local state.
6. Write a minimal audit log and update local status to `DELETED`, `FAILED`, or `UNKNOWN` accordingly.

Condensed service example:

```java
public void deleteOwnedMessage(String messageRecordId, Actor requester) {
    SlackMessageRecord record = repository.findById(messageRecordId)
        .orElseThrow(MessageRecordNotFoundException::new);

    deletionPolicy.assertCanDelete(requester, record);
    identityPolicy.assertTokenMatchesAuthor(record, slackIdentity);

    ChatDeleteResponse response = methods.chatDelete(request -> request
        .channel(record.channelId())
        .ts(record.messageTs())
    );

    if (!response.isOk()) {
        throw SlackDeleteException.from(response.getError());
    }

    repository.markDeleted(record.id(), Instant.now());
    audit.logDeletion(requester.id(), record.id(), "DELETED");
}
```

This illustrates separation of responsibilities. `deletionPolicy` verifies the requester's permissions within the application; `identityPolicy` confirms the Slack token matches the message author; Slack remains the final authority on whether the operation is allowed. In real implementations, handle transport errors, `UNKNOWN` outcomes, database transactions, and duplicate requests.

### Preventing accidental deletion and handling duplicate requests

Deletion is an operation that can erase conversation context. Establish clear policies:

- Only delete system-sent messages for valid reasons, such as test alerts or content confirmed to be erroneous.
- Do not delete messages merely because a ticket closed; update the message to a completed status instead to preserve handling history.
- For sensitive actions, require authorization from an entitled user and record the deletion reason.
- Persist `channel` and `ts` from the initial send response to avoid targeting the wrong message.
- Use a unique deletion request ID or local state lock to prevent multiple workers from executing the same command concurrently.
- If Slack returns `message_not_found`, reconcile state before considering the request complete.
- Do not infinitely retry permission, scope, or channel errors; route them to operators.

If a request times out after Slack may have already deleted the message while the response was lost, mark `UNKNOWN` and verify state appropriately. Resending immediately may return `message_not_found`; that does not necessarily mean the first attempt failed. Reconcile to avoid inaccurate reporting and retry loops.

## Deleting messages inside a thread

When the system posts updates to a thread, each reply has its own `ts`. To retract a specific reply, retrieve that reply's timestamp from its send response or from the application's message record. Do not use the thread's root timestamp for every reply.

Before deleting the root message, evaluate the impact on the entire conversation and the risk of readers losing their anchor reference. If only an incorrect update needs fixing, delete that specific reply or use `chat.update` to replace content per policy. If an entire exchange needs removal, define the scope clearly and verify current Slack behavior in a test workspace before proceeding.

## Testing permissions and the deletion lifecycle

Tests should verify both token identity and API response handling, not merely that an HTTP request was dispatched.

| Scenario | Expected result |
|---|---|
| Bot token with `chat:write` deletes a message posted by that bot | Slack accepts if the bot and channel remain valid |
| Bot token attempts to delete a message posted by another member | Rejected; do not swap tokens or broaden scopes to bypass authorship |
| User token deletes a message posted by that user | Succeeds if scope and access rights are satisfied |
| User token attempts to delete someone else's message | Rejected due to authorship rules |
| Token missing `chat:write` | Scope error; no automatic retry |
| Wrong channel ID or timestamp | Target/message error; inspect source record |
| Message already deleted beforehand | Classify `message_not_found` and reconcile local state |
| HTTP 429 | Respect `Retry-After` and retry with limits |
| Timeout during deletion | Mark outcome unknown and reconcile before resending |
| Message is a reply in a thread | Use the reply's `ts`, confirming correct channel and deletion scope |

In automated tests, mock the Slack SDK to verify how the service classifies `ok=false`, and test policies preventing deletion of messages not owned by the application identity. In a staging workspace, use test messages created by the bot; never use real user messages or production data to test deletion permissions.

## Pre-production checklist for deletion features

- [ ] Clearly identify whether the token is a bot token or user token and which workspace it belongs to.
- [ ] Token holds `chat:write` and has valid installation/authorization.
- [ ] Records store the exact `channel` and `ts` of application-managed messages.
- [ ] Token identity matches the author of deletable messages.
- [ ] Application policy defines who can request deletion and under what conditions.
- [ ] `cant_delete_message`, `message_not_found`, `missing_scope`, and access errors are classified separately.
- [ ] HTTP 429 respects `Retry-After`; timeouts are handled as indeterminate outcomes.
- [ ] Duplicate requests do not cause infinite retries or corrupted local state.
- [ ] Thread roots and replies are identified by their individual timestamps.
- [ ] Audit records capture sufficient operational metadata without storing tokens or unnecessary sensitive content.
- [ ] Deletion permissions are verified in a staging workspace with test messages created by the test bot.

## Conclusion

`chat.delete` deletes messages under the identity of the calling token and the permissions Slack grants to that identity. A bot token can generally only delete messages posted by that bot; a user token acts as the authorizing user and does not grant admin power to delete anyone's messages. Store `channel` and `ts` accurately, require `chat:write`, inspect `ok` in responses, classify permission errors, and reconcile timeouts. In Java/Spring applications, gate deletions behind a clear business policy, verify authorship, write minimal audit records, and test root messages and thread replies separately.
