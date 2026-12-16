# Choosing a New Message, Updating an Existing Message, or Adding a Thread Reply

When a business event changes, a Slack application must decide whether to post a new message, update an already sent message, or add a reply to an existing thread. These three approaches create very different experiences: a new message draws attention as an independent event; an update maintains a single message representing the latest state; a reply records progression and discussion under a root message. Choosing the wrong one can flood channels with duplicate alerts, obscure history, or leave on-call responders unsure which status is current.

In a Java/Spring application, this decision should be based on event semantics and the lifecycle of the tracked object—such as an incident, payment, deployment, or job. Store the Slack message reference consisting of workspace, channel, and timestamp; then use `chat.postMessage` to create a message, `chat.update` to edit the application's message, or `chat.postMessage` with `thread_ts` to add a reply. Incoming Webhooks suit one-way posting; when controlled message updates or thread management are required, the Slack Web API is usually more appropriate.

```mermaid
flowchart TD
    A[New business event] --> B[Look up delivery/message reference]
    B --> C{Root message exists?}
    C -->|No| D{Independent event?}
    D -->|Yes| E[chat.postMessage new message]
    D -->|No| F[Wait for data or create delivery per policy]
    C -->|Yes| G{Update primary status?}
    G -->|Yes| H[chat.update root message]
    G -->|No| I{Timeline milestone?}
    I -->|Yes| J[chat.postMessage with thread_ts]
    I -->|No| K[Coalesce or suppress]
    E --> L[Store channel and ts]
    H --> M[Store revision and status]
    J --> N[Store reply ts]
```

## 1. Three Options Produce Three Information Patterns

| Delivery mode | Slack method | Meaning to readers | When appropriate |
|---|---|---|---|
| New message | `chat.postMessage` without `thread_ts` | An independent event or notice in the channel | New incident, new deploy, new periodic report |
| Update existing message | `chat.update` | Replaces content of a sent message to reflect current state | Open alert transitioning to acknowledged/resolved, progress of the same object |
| Thread reply | `chat.postMessage` with `thread_ts` | Adds a progression milestone under the root message | Recording owner acknowledgement, investigation findings, remediation steps |

Do not choose the method merely because one event arrived after another. Ask whether the new event represents an independent event, alters the state of the same summary message, or is a progression milestone worth recording. An incident can combine them: the root message serves as the current status summary, `chat.update` edits the summary, and replies record important milestones.

## 2. When Should You Create a New Message?

Create a new message when recipients need awareness of an independent event and adding a fresh channel entry makes sense. Examples:

- A new incident opens with a different incident ID.
- A new deployment starts with its own release/version.
- A new daily report is generated.
- A different transaction fails and needs separate on-call attention.
- Another service transitions to a degraded state.

A new message should contain enough information for readers to understand the event without hunting for earlier messages: event name, object ID, environment, severity, and required action. If an earlier message already exists for the same incident and the new event is only a status update, consider updating or threading instead of posting another standalone message.

Example sending a new message with the Slack Java SDK:

```java
var response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("[HIGH] Incident INC-2081 opened in production.")
    .blocks(blocks)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}

String messageTs = response.getTs();
String actualChannelId = response.getChannel();
```

A new message passes no `thread_ts`. After Slack returns `ok: true`, persist `channel` and `ts` so subsequent events can locate the exact root message. Store `ts` as a string; never convert it to `double` or synthesize timestamps yourself.

Do not send a new message on every status poll. If the system polls an incident every few seconds, emit an event only when a meaningful change occurs or when policy requires a reminder. Otherwise, the channel fills with nearly identical messages and responders miss real changes.

## 3. When Should You Update an Already Sent Message?

Use `chat.update` when an existing message represents an object and its content should reflect that object's latest state. For example, an incident message initially shows “Investigating”; then the application updates it to “Root cause identified”; finally it updates to “Recovered”. Readers always see the current state in the same position in the channel.

Suitable cases:

- Alerts with a clear lifecycle such as `OPEN → ACKNOWLEDGED → RESOLVED`.
- A deployment status card updating percentage progress or phase.
- A job summary updated with its final outcome.
- A summary bulletin with the same identifier refreshed on schedule.

Example updating a message:

```java
var response = methods.chatUpdate(request -> request
    .channel(channelId)
    .ts(originalMessageTs)
    .text("[RESOLVED] Incident INC-2081 has recovered.")
    .blocks(updatedBlocks)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

`channel` and `ts` must identify the exact message previously created. With the Slack Web API, the app/token can only update messages that the calling identity is authorized to update, typically messages posted by that same bot/user. You cannot arbitrarily edit other people's messages. Use the exact workspace and token that created the message; check permissions and actual method responses.

`chat.update` replaces the specified message content. Send the full text/blocks the application wants the message to have after the update; do not assume Slack will merge new blocks into old ones. Omitting fields or sending inconsistent content can strip earlier display elements. Preserve meaningful fallback `text` whenever the message uses Block Kit.

### Should Updates Record History?

Updates keep channels tidy, but readers may no longer see prior states on the current message itself. If transition history matters for investigation or auditing, store revisions in the database and/or add thread replies for major milestones. Never rely on the current text of a Slack message as the sole audit record.

## 4. When Should You Add a Thread Reply?

Use threads when the root message is a tracked topic or object and the new event is a related development. Replies keep updates grouped beneath the root message, avoid cluttering the channel with standalone messages, and let readers open the full discussion when needed.

Examples of helpful replies:

- “Payments team acknowledged at 10:05 UTC.”
- “Identified root cause as timeout connecting to provider.”
- “Rolled back version 2.8.1; error rate is decreasing.”
- “Verified transactions and closed incident.”

Send a reply via `chat.postMessage` with `thread_ts` set to the root message's timestamp:

```java
var reply = methods.chatPostMessage(request -> request
    .channel(channelId)
    .threadTs(rootMessageTs)
    .text("Payments team acknowledged INC-2081.")
);

if (!reply.isOk()) {
    throw new SlackDeliveryException(reply.getError());
}

String replyTs = reply.getTs();
```

Every reply in the same thread uses the root message's timestamp as `thread_ts`, never the timestamp of the most recent reply. Each reply's response has its own `ts`. Store `replyTs` if you later need to link to or update that specific reply.

Do not create a new thread entry for every tiny event. If an event only updates the headline state, update the root message; if an event is a milestone worth preserving, reply in the thread. For major changes, you can both update the summary on the root message and add a reply recording the progression.

## 5. Method Selection Decision Table

| Question | Chosen method |
|---|---|
| Is this an independent event with a new object or incident ID? | New message |
| Is this the latest state of the same alert or object? | Update root message |
| Is this an investigation step, acknowledgement, action, or note related to the root message? | Thread reply |
| Need to keep current status visible while also recording key milestones? | Update root + selective replies |
| Repeated event with no state change and no recipient action needed? | Coalesce, digest, or suppress |
| Root message no longer exists or lacks update permission? | Per policy: post new message linking reference, or route error for handling |
| Uncertain whether the previous send succeeded? | Reconcile state before creating a new message |

Decisions must be consistent per event type. Do not let individual workers infer differently from text or timestamps. Put the action type into a notification command or policy service so every instance enforces the same rules.

## 6. Message Reference Data Model

To update or reply to the right message, the application must persist a Slack reference linked to the business object. A record may contain:

| Field | Meaning |
|---|---|
| `workspace_key` | Slack workspace that received the notification |
| `recipient_key` | Logical recipient in application configuration |
| `channel_id` | Conversation containing the root message |
| `root_message_ts` | Timestamp of the root message |
| `last_reply_ts` | Timestamp of the latest reply if the app tracks it |
| `permalink` | Link to the root message if looked up |
| `business_key` | Incident ID, payment ID, or deployment ID |
| `message_purpose` | Message type, e.g., `INCIDENT_SUMMARY` |
| `current_status` | Last business state reflected |
| `revision` | Content version applied |
| `last_event_id` | Last processed event ID |
| `updated_at` | Timestamp when the reference was updated |

Lookup keys should include workspace, recipient/channel, and business key. One incident can have separate messages across multiple workspaces or channels; do not store only a single global `ts`. If the same incident has multiple message types, include `message_purpose` so a digest message does not accidentally overwrite a summary.

Internal entity example:

```java
public record SlackMessageReference(
    String workspaceKey,
    String recipientKey,
    String channelId,
    String rootMessageTs,
    String lastReplyTs,
    String businessKey,
    String messagePurpose,
    String currentStatus,
    long revision
) {}
```

Do not store bot tokens or webhook URLs inside message references. Look up tokens from a secret store per workspace. `channel_id` and timestamps are routing metadata, not credentials.

## 7. Separating Content Decisions from the Slack Adapter

Do not let event listeners directly decide between `chat.postMessage`, `chat.update`, or replies via scattered branches. Build a policy layer returning an explicit command; the adapter only executes the corresponding Slack API call.

Command model example:

```java
public enum MessageAction {
    POST_NEW,
    UPDATE_ROOT,
    REPLY_IN_THREAD,
    COALESCE,
    SUPPRESS
}

public record SlackMessageCommand(
    MessageAction action,
    String eventId,
    String workspaceKey,
    String recipientKey,
    String businessKey,
    String channelId,
    String rootMessageTs,
    String text,
    java.util.List<java.util.Map<String, Object>> blocks
) {}
```

The policy service can decide based on event type, before/after state, message reference, and history requirements:

```java
public MessageAction chooseAction(
    NotificationEvent event,
    SlackMessageReference reference
) {
    if (reference == null) {
        return MessageAction.POST_NEW;
    }

    if (event.isDuplicateOf(reference.lastEventId())) {
        return MessageAction.SUPPRESS;
    }

    if (event.changesCurrentSummary()) {
        return MessageAction.UPDATE_ROOT;
    }

    if (event.isMeaningfulTimelineEntry()) {
        return MessageAction.REPLY_IN_THREAD;
    }

    return MessageAction.COALESCE;
}
```

Methods like `isDuplicateOf`, `changesCurrentSummary`, and `isMeaningfulTimelineEntry` represent illustrative business logic. In production, define explicit event types and state transitions; never infer actions by comparing whether two text strings look similar.

## 8. Implementing the Sender for All Three Actions

The sender receives a command and calls the matching method. Dispatch skeleton example:

```java
public SlackSendResult execute(SlackMessageCommand command) throws Exception {
    return switch (command.action()) {
        case POST_NEW -> postNew(command);
        case UPDATE_ROOT -> updateRoot(command);
        case REPLY_IN_THREAD -> replyInThread(command);
        case COALESCE, SUPPRESS -> SlackSendResult.notSent(command.action().name());
    };
}

private SlackSendResult postNew(SlackMessageCommand command) throws Exception {
    var response = methods.chatPostMessage(request -> request
        .channel(command.channelId())
        .text(command.text())
        .blocks(command.blocks())
    );
    return toResult(response);
}

private SlackSendResult updateRoot(SlackMessageCommand command) throws Exception {
    var response = methods.chatUpdate(request -> request
        .channel(command.channelId())
        .ts(command.rootMessageTs())
        .text(command.text())
        .blocks(command.blocks())
    );
    return toResult(response);
}

private SlackSendResult replyInThread(SlackMessageCommand command) throws Exception {
    var response = methods.chatPostMessage(request -> request
        .channel(command.channelId())
        .threadTs(command.rootMessageTs())
        .text(command.text())
        .blocks(command.blocks())
    );
    return toResult(response);
}
```

This is a structural example; response types, builders, and `blocks` overloads must match the project's Slack Java SDK version. `toResult` should check `isOk()`, extract `error` on failure, and capture `channel`/`ts` on success. On `UPDATE_ROOT`, persist the new revision; on `POST_NEW`, create a new message reference; on `REPLY_IN_THREAD`, store the reply timestamp if tracking is needed.

Do not call `chat.update` when `rootMessageTs` is empty or belongs to another workspace/channel. Do not send a reply without a valid root message reference. These are routing data errors and should be caught before sending.

## 9. Combining Root Updates and Replies to Preserve Both Status and History

For major incidents, an effective presentation pattern is:

- The root message always shows current status, severity, owner, and runbook link.
- Replies record meaningful milestones such as acknowledgement, root cause discovery, rollback, and recovery verification.

Initial root example:

```text
[HIGH] INC-2081 — Payment service degraded
Status: OPEN
Owner: Unassigned
Started: 10:00 UTC
Action: Check timeout errors with payment provider.
```

When on-call acknowledges, update the root:

```text
[HIGH] INC-2081 — Payment service degraded
Status: ACKNOWLEDGED
Owner: payments-on-call
Started: 10:00 UTC
Action: Investigating timeout errors with payment provider.
```

At the same time, add a reply:

```text
10:05 UTC — payments-on-call acknowledged. Inspecting provider logs and related request IDs.
```

When the incident recovers, update the root to `RESOLVED` and add a reply summarizing root cause and remediation if timeline preservation is needed. Do not post replies for every minor change such as per-second percentage updates; update the root or coalesce those updates instead.

## 10. Controlling Ordering and Concurrent Updates

When multiple events for the same incident arrive close together, two workers may read the same stale revision and both call `chat.update`. The worker handling the older event can finish after the worker handling the newer event and overwrite the fresher status. Slack does not know which business revision is newest.

To prevent out-of-order overwrites:

- Attach an incrementing `eventVersion` or sequence number per business key.
- Claim/serialize sending by key `(workspace, channel, businessKey, messagePurpose)`.
- Apply an update only if the incoming version is greater than the stored version.
- Use optimistic locking (`revision`) in the database.
- Prevent multiple workers from updating the same root message concurrently.
- If events arrive out of order, persist them and only apply valid state machine transitions.

Example checking version before updating:

```java
public boolean applyUpdate(
    String referenceId,
    long incomingVersion,
    String newStatus
) {
    return repository.updateIfVersionIsOlder(
        referenceId,
        incomingVersion,
        newStatus
    );
}
```

`updateIfVersionIsOlder` should be an atomic conditional update statement, such as `WHERE revision < :incomingVersion`. If no row is updated because the stored version is already equal or greater, treat the event as stale/duplicate per policy. Never check versions solely in JVM memory because other replicas do not share memory.

For thread replies, timeline order can also matter. If multiple workers send replies concurrently, display order may differ from business event order. Partition queues by incident key and process ordered timeline entries sequentially.

## 11. Idempotency and Timeouts Across Actions

The three actions carry different retry risks:

| Action | If a timeout occurs after Slack may have received the request | Handling |
|---|---|---|
| `POST_NEW` | Message may have been created without the app receiving `ts` | Transition to `UNKNOWN`, reconcile before reposting |
| `UPDATE_ROOT` | Message may already be updated even though response was lost | Can retry with same channel/ts and same revision content; do not create a new message |
| `REPLY_IN_THREAD` | Reply may have been created without the app receiving `ts` | Transition to `UNKNOWN`, reconcile before replying again to avoid duplicates |

Generate an internal unique key per event, business key, recipient, and action. Track states `PENDING`, `IN_FLIGHT`, `SENT`, `UNKNOWN`, `RETRY_WAIT`, or `FAILED`. For `POST_NEW` and `REPLY_IN_THREAD`, a post-send timeout must be treated as indeterminate because both create new messages. `UPDATE_ROOT` targets the same message so retrying identical content is generally lower risk, though revision ordering must still be preserved.

Do not assume putting `eventId` in message text makes Slack deduplicate automatically. Short reference IDs can be included in messages to aid searching/reconciliation, but idempotency must be enforced inside the application.

## 12. When the Root Message Can No Longer Be Updated

`chat.update` can fail if the message does not exist, the channel is wrong, the token lacks permission, or the message does not belong to an identity allowed to edit it. Do not automatically turn every update failure into `chat.postMessage`, as that creates multiple messages representing the same incident.

When encountering errors:

1. Check the `error` from Slack and the reference's workspace/channel.
2. Verify whether the root message still exists and whether the token has permission to update it.
3. Check whether the reference became stale due to channel archiving or migration data.
4. If the message cannot be updated, apply a defined fallback: post a new message linking the old incident/root, or escalate for operational intervention.
5. Record the fallback reason and create a new reference; do not overwrite the old reference's history.

If the channel was archived or the bot was removed, fix recipient mapping/membership per workflow. Posting a new message to a different channel without verification can send data to an unauthorized group.

## 13. What Can Incoming Webhooks Do?

Incoming Webhooks provide one-way message delivery to a configured channel. They work well for new messages with text or Block Kit. However, webhook responses do not provide rich metadata like `chat.postMessage`, typically omitting channel ID and `ts` needed for lifecycle management.

Therefore:

- Use webhooks when you only need to post new messages and do not need message references for updates/replies.
- Use the Slack Web API when you need `channel` and `ts` from the response, update messages via `chat.update`, or add replies via `thread_ts`.
- Do not assume adding `ts`, `thread_ts`, or `channel` fields to a webhook payload turns a webhook into a message lifecycle API.
- If a flow starts with a webhook but later needs updates, migrate that flow to the Web API or design a Slack-supported referencing mechanism; never fabricate timestamps.

## 14. How Should Content Change on Updates?

When updating a message, keep structure stable so readers recognize the bulletin. Parts that typically change:

- `Status`: `OPEN`, `ACKNOWLEDGED`, `INVESTIGATING`, `MITIGATING`, `RESOLVED`.
- `Owner`: accountable person or team.
- `Last updated`: timestamp when the new state was confirmed.
- `Action`: next remediation step.
- `Impact`: current impact scope if it changed significantly.

Parts that should typically stay stable:

- Business key / incident ID.
- Service name and environment.
- Link to runbook or detail page.
- Brief initial event description.

Do not change a root title into a completely different event just to reuse a message. If it is a different business object or a new incident, create a new message. If the old issue was resolved and a new outage occurs later, do not reuse the closed root message unless business rules define it as the same incident.

For thread replies, each reply should include timestamp or event milestone, actor/service, and outcome. Avoid posting raw logs, long stack traces, or repetitive content; links to permissioned logging systems are better suited.

## 15. Mentions and Broadcast Replies

Thread replies stay inside the thread by default. Slack supports an option to broadcast a reply to the channel where permitted by the method, but it should not be enabled by default. Broadcasting makes a reply prominent in the main channel and can cause noise if used for every progress milestone.

Broadcast only when the whole channel needs to know immediately, such as when an incident recovers or a broad decision is needed. Investigation notes, progress logs, and technical exchanges should stay inside the thread. Mention users/groups only when recipient IDs are verified and policy allows; never inject `@here` or `@channel` arbitrarily.

If using the Slack Java SDK, verify the builder method name corresponding to `reply_broadcast` in your current SDK version. Do not assume all versions share the same overloads. In all cases, broadcasting only affects how a reply is displayed; replies still require the root message's `thread_ts`.

## 16. Permissions, Limits, and Common Errors

| Error / scenario | Possible cause | Action |
|---|---|---|
| `message_not_found` or equivalent | Wrong `ts`, message deleted, or wrong channel | Reconcile reference against initial response |
| `cant_update_message` or equivalent permission error | Token does not own message or lacks edit permission | Use the same bot/user identity that posted the message, or controlled fallback |
| `not_in_channel` | Bot has not joined channel | Invite bot to channel or fix mapping |
| `channel_not_found` | Wrong workspace/channel ID or no access | Verify workspace mapping and channel ID |
| `missing_scope` | Token lacks required scope | Update OAuth scopes and reinstall app per process |
| `invalid_blocks` / `invalid_arguments` | Invalid update or reply payload | Validate Block Kit before calling API |
| HTTP 429 | Rate limit | Honor `Retry-After` and requeue |
| Timeout | Unclear whether operation completed | Distinguish POST/reply from update; use `UNKNOWN` when reconciliation is needed |

Exact error codes depend on method and response. Always check both HTTP status and `ok`; never mark success based solely on HTTP 200. Do not retry permission errors or invalid payloads in an infinite loop.

## 17. Testing Content Decisions and Senders

Testing should separate two layers: the policy deciding the action and the adapter executing Slack API calls.

**Unit tests for policy:**

- No message reference and new incident → `POST_NEW`.
- Same incident transitions `OPEN` to `ACKNOWLEDGED` → `UPDATE_ROOT`.
- Same incident has major investigation milestone → `REPLY_IN_THREAD`.
- Duplicate event matching `lastEventId` → `SUPPRESS` or duplicate handling per policy.
- Repeated event not changing summary → `COALESCE`.
- New incident with different business key → `POST_NEW`.

**Unit tests for adapter:**

- `POST_NEW` calls `chat.postMessage` without `thread_ts`.
- `UPDATE_ROOT` calls `chat.update` with matching channel and root `ts`.
- `REPLY_IN_THREAD` calls `chat.postMessage` with `thread_ts` equal to root timestamp.
- `ok: false` translates to a clearly coded error.
- Successful responses persist `channel`, `ts`, and corresponding revision.

**Ordering and concurrency tests:**

- Late-arriving older event versions do not overwrite newer revisions.
- Two workers cannot update the same root concurrently outside policy.
- Ordered replies are processed sequentially partitioned by business key.
- Post/reply timeouts transition to `UNKNOWN` instead of immediately posting duplicates.
- Update timeouts can retry the same revision per policy.

**Integration tests:**

- Use a test workspace and channel.
- Create root message, update root, add reply, and verify all three behaviors.
- Verify broadcast replies are enabled only for permitted event types.
- Confirm the bot can update messages it created.
- Never use production channels or real customer data for testing.

## 18. End-to-End Example: An Incident Lifecycle

Suppose the payment service emits `IncidentOpened` with ID `INC-2081`. The router picks the production workspace and `payments-on-call` channel. Because no message reference exists yet, policy selects `POST_NEW`. The sender calls `chat.postMessage`, Slack returns `channel` and `ts`, and the application stores the root reference with status `OPEN` and revision 1.

Five minutes later, on-call acknowledges. `IncidentAcknowledged` shares the same business key and alters the summary state, so policy selects `UPDATE_ROOT`. The application calls `chat.update` with the same channel and root timestamp, updating owner and status to `ACKNOWLEDGED`. Simultaneously, because this is a significant milestone, the application may add a reply “payments-on-call acknowledged” to the thread.

As the team identifies the root cause and rolls back, investigation milestones are posted as thread replies. The root message is updated only when status or primary action changes meaningfully. Once stabilized, the application updates the root to `RESOLVED` and adds a closing summary reply if needed. A new incident with a different ID gets a fresh root message.

If an older event arrives late after the incident has already resolved, the revision check prevents it from overwriting the root back to `INVESTIGATING`. If `chat.update` times out, the worker retries with the same root timestamp and revision after checking state; if a reply times out, the delivery enters `UNKNOWN` to prevent duplicate replies. When responders view the root message, they see the final state; when they open the thread, they see meaningful handling milestones.

This pattern gives channels one authoritative message per tracked object, preserves significant developments in threads, and reserves new messages for independent events. By separating policy from the Slack adapter and persisting message references durably, a Java/Spring application can adapt content to business lifecycles without spamming channels or losing handling context.
