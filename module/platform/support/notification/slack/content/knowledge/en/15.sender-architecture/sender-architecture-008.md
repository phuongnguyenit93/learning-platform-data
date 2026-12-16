# Storing Workspace, Channel, ts, and Created Resource References

## Why a sender must store Slack identifiers

A Slack sender in a Java/Spring application often has to do more than fire a single HTTP request. After posting an alert, the application may need to update the message, post thread replies, delete an erroneous notice, attach files, or reconcile delivery outcomes. To execute those actions accurately, the system must persist the Slack identifiers returned alongside the source business event.

The most important identifiers for a message are:

- **Workspace ID**: identifies the Slack workspace to which the app installation and token belong.
- **Channel ID**: identifies the conversation where the message was posted.
- **Message timestamp (`ts`)**: identifies the message within the channel; must be stored verbatim as a string.
- **Thread timestamp (`thread_ts`)**: references the thread's parent message when the current message is a reply.
- **Resource references**: identifiers of resources created or shared alongside the message, such as Slack file IDs or source-system resource IDs.

Do not substitute workspace names, channel names, or business timestamps for these IDs. Display names can change; Slack timestamps are Slack-issued values and must be kept in their exact form.

```mermaid
flowchart TD
    A[Business event and event ID] --> B[Sender resolves workspace/channel]
    B --> C[Send message or upload resources]
    C --> D[Slack returns channel, ts, and resource IDs]
    D --> E[Persist message record and resource references]
    E --> F[Update, reply, delete, or reconcile]
```

For the `SUPPORT_NOTIFICATION_SLACK` module, storing identifiers links support alerts directly to their source tickets or incidents while enabling the application to manage the full message lifecycle rather than merely knowing a request was sent.

## Workspace ID: identifying the right Slack app installation

A Slack app can be installed in multiple workspaces. Each installation has its own identity and credentials. Therefore, a `channel_id` should never be stored or used independently without its corresponding workspace.

Slack typically supplies the workspace/team ID in installation, event, or interaction payloads. In payloads, `team.id` commonly represents the workspace; in Enterprise Grid organizations, enterprise identifiers may also appear. Preserve these IDs exactly as returned by Slack and verify which installation owns the token being used.

An installation table can store non-sensitive metadata:

| Field | Purpose |
|---|---|
| `workspace_id` | Slack team/workspace ID |
| `enterprise_id` | Enterprise organization ID if applicable |
| `app_id` | Slack app identifier |
| `bot_user_id` | Bot user ID issued for the installation |
| `credential_ref` | Reference to secret manager, not a plaintext token |
| `installation_status` | Installed or revoked status |
| `installed_at` / `updated_at` | Installation and update timestamps |

Do not store bot tokens directly in this table when a secret manager or controlled credential store can be used. `credential_ref` is purely a lookup key for the runtime workload to fetch secrets; it does not replace secret access-control checks.

When receiving a business event, the sender must determine the target workspace from the tenant or approved configuration. Never take an arbitrary `workspace_id` from user input and pair it with another workspace's credentials. Before sending, verify the installation is active and the selected token matches the target workspace.

## Channel ID: storing the actual target instead of relying on channel names

Channel names like `#support-queue` are helpful for humans but are not durable identifiers. Channels can be renamed, and identical names can appear across different workspaces. Always persist the Slack-issued `channel_id` paired with `workspace_id`.

Example target configuration:

```yaml
notifications:
  slack:
    destinations:
      support-queue:
        workspace-id: ${SLACK_SUPPORT_WORKSPACE_ID}
        channel-id: ${SLACK_SUPPORT_CHANNEL_ID}
      support-oncall:
        workspace-id: ${SLACK_SUPPORT_WORKSPACE_ID}
        channel-id: ${SLACK_ONCALL_CHANNEL_ID}
```

`support-queue` is an internal configuration key managed by the application; `channel-id` is the actual Slack ID. When an admin renames a channel, the ID normally remains the right reference to use. If a channel is deleted, archived, or the bot is removed from the channel, the sender must recognize the error and require configuration or permission updates.

Do not assume a channel ID automatically grants access. The bot still needs permission to join or post in the conversation based on channel type, OAuth scopes, and workspace policies.

## Message timestamp `ts` and `thread_ts`

### `ts` as the message identifier

When `chat.postMessage` succeeds, Slack returns `channel` and `ts` for the posted message. For example:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1734000000.000100",
  "message": {
    "text": "Ticket SUP-4821 needs attention"
  }
}
```

The application must preserve the exact `ts` string, including its fractional digits. Never parse it as a `double`, round it, or convert it to Unix milliseconds and reconstruct it. Even tiny discrepancies can cause `chat.update`, `chat.delete`, or thread replies to target a nonexistent message.

For `chat.postMessage`, record the message as created only when `ok` is `true`. HTTP `200` with `ok: false` does not yield a created message to store. If a valid response lacks expected fields, record a response-error state rather than fabricating a timestamp.

### Distinguishing `ts` from `thread_ts`

`ts` identifies the current message itself. `thread_ts` identifies the parent message of the thread to which a reply belongs.

| Message type | `message_ts` | `thread_ts` |
|---|---|---|
| Top-level message outside a thread | Timestamp returned by Slack | Absent or null |
| Reply inside a thread | Reply's own timestamp | Parent message's timestamp |
| Parent message used by the app as a thread root | Parent message's timestamp | Same value may be stored in an internal `thread_root_ts` field for consistent lookup |

Name database columns explicitly according to meaning, such as `message_ts` and `thread_ts`. Do not reuse a single `ts` column for both a reply's timestamp and the root timestamp if the application needs to update or delete individual messages.

When posting a reply via `chat.postMessage`, pass the parent message's `thread_ts`. The response still returns the newly created reply's `ts`; persist both so you can later update that specific reply or continue the same thread.

## Storing message records linked to source events

A Slack message should have an internal record linked to the event ID, installation, destination, and API outcome. Illustrative relational schema:

```sql
CREATE TABLE slack_message (
    id                UUID PRIMARY KEY,
    event_id          VARCHAR(100) NOT NULL,
    workspace_id      VARCHAR(64) NOT NULL,
    channel_id        VARCHAR(64) NOT NULL,
    message_ts        VARCHAR(32),
    thread_ts         VARCHAR(32),
    sender_type       VARCHAR(16) NOT NULL,
    sender_id         VARCHAR(64),
    transport         VARCHAR(32) NOT NULL,
    delivery_status   VARCHAR(24) NOT NULL,
    payload_version   VARCHAR(32),
    created_at        TIMESTAMP NOT NULL,
    updated_at        TIMESTAMP NOT NULL,
    UNIQUE (workspace_id, channel_id, message_ts)
);
```

This schema is illustrative; data types and UUID syntax depend on the database. For unsent messages or uncertain outcomes, `message_ts` may be null. Adjust unique constraints appropriately for your database if multiple rows with `message_ts = NULL` are allowed.

Field meanings:

- `event_id` links the message to the source event, such as an escalated ticket or an opened incident.
- `workspace_id` and `channel_id` define the Slack scope.
- `message_ts` identifies the message created by Slack.
- `thread_ts` stores the parent message if the current message is a reply.
- `sender_type` and `sender_id` record whether the message was sent by a bot or a specific user identity.
- `transport` records whether it was sent via Web API, Incoming Webhook, or another mechanism.
- `delivery_status` tracks delivery state and follow-up processing.
- `payload_version` indicates which formatter/Block Kit schema produced the message.

### Linking messages to business data

Do not store only Slack text and try to locate tickets later by parsing message text. Store the source object ID in dedicated columns or reference tables, such as `source_type = TICKET`, `source_id = SUP-4821`. This enables updates, reconciliation, and deletion handling without depending on display phrasing.

One message can link to multiple resources, and one resource can appear across multiple messages. A join table can be used:

```sql
CREATE TABLE slack_message_resource (
    message_id          UUID NOT NULL,
    resource_type       VARCHAR(32) NOT NULL,
    source_resource_id  VARCHAR(128),
    slack_file_id       VARCHAR(64),
    resource_version    VARCHAR(64),
    created_at          TIMESTAMP NOT NULL,
    PRIMARY KEY (message_id, resource_type, source_resource_id)
);
```

If one resource can be linked multiple times in the same message, add `resource_sequence` or a dedicated surrogate ID instead of the illustrative composite primary key above. Store only the IDs and versions needed to locate resources; avoid copying file bytes or signed URLs into reference tables unless specifically required for retention.

## Storing references to created or shared resources

Slack notifications may contain uploaded files, images, links to tickets, or source-system resources. Distinguish Slack-issued resource IDs from source-system resource IDs.

| Reference type | Value to store | Do not use as primary key |
|---|---|---|
| Uploaded Slack file | `file_id` returned by Slack | Filename or temporary download URL |
| Source file in support system | Internal document/file ID and version | Time-limited signed URL |
| Embedded external image | Source-store asset ID, controlled canonical URL if needed | URL with query string containing tokens |
| Ticket/incident page | `source_type`, `source_id`, and version if applicable | Full page contents or arbitrary user-supplied URL |
| Message permalink if fetched | Permalink URL per Slack permissions | Never replaces `workspace_id`, `channel_id`, and `message_ts` |

### Slack file resources

With modern file upload flows, an application can call `files.getUploadURLExternal`, upload bytes to the temporary upload URL, and call `files.completeUploadExternal` to finalize and share the file. Slack returns `file_id` and file metadata in the response. Persist `file_id` along with the workspace and message/resource linkage.

Temporary upload URLs are sensitive data used only during the upload step. Never persist them long-term, log them, or include them in Slack messages. Once finalized, use `file_id` to reference the file in Slack. If metadata retrieval or status checks are needed, call the appropriate API matching current scopes and permissions.

Completing an upload and sharing a file into a conversation can be separate steps. Track each step's state to know whether a file was uploaded but not yet shared, which channel it was shared into, or whether completion failed. Never mark a resource `SHARED` merely because bytes were sent to the upload URL.

### External resources

When a message links to a ticketing system or dashboard, store the source resource ID and type. If a canonical URL is persisted to reconstruct links, build it from a configured base URL and validated ID; never store signed URLs as resource identifiers.

For external images, store `asset_id` or `source_resource_id`, version, and visibility classification. If an image is made accessible so Slack can fetch `image_url`, record metadata about the sharing decision and approved audience. Never store credentials used to access the asset inside message tables.

## Key differences between the Web API and Incoming Webhooks

Not all delivery mechanisms return the same metadata.

| Delivery method | Typical returned information | Storage implications |
|---|---|---|
| Web API `chat.postMessage` | JSON response with `ok`, `channel`, `ts`, and message data | Can immediately save workspace, channel, and message timestamp for update/reply/delete |
| Incoming Webhooks | Typically returns simple `ok` body when accepting the request | No `channel`/`ts` in webhook response to save directly; save configured workspace/channel and delivery status, never fabricate `ts` |

An Incoming Webhook URL is configured for a chosen destination, yet a normal success response does not supply a message timestamp like `chat.postMessage`. If the business flow needs to edit, delete, or reply to a specific message later, the Web API is usually better suited because it returns `channel` and `ts`. Never infer `ts` from send time or message content.

If an architecture continues using Incoming Webhooks while needing to track created messages, a separate, explicitly designed and authorized mechanism—such as an appropriate event stream—must locate the message. Such a mechanism must be carefully tested for latency, read permissions, and accurate correlation back to the source event; never assume event observation is instantaneous or lossless.

## Managing states and handling uncertain deliveries

A message record must distinguish the delivery request's status from the state of the Slack message created. Internal states can include:

| Status | Meaning |
|---|---|
| `PENDING` | Event saved, Slack not yet called |
| `SENDING` | Worker is executing the request |
| `SENT` | Slack confirmed success and application saved message identifiers |
| `RETRY_WAIT` | Transient error or HTTP 429; waiting for eligible retry time |
| `FAILED_PERMANENT` | Scope, auth, channel, or payload error requiring fixes |
| `UNKNOWN` | Timeout/lost response leaves uncertainty whether Slack created the message |
| `DELETED` | Slack confirmed the message was deleted |

Never transition `UNKNOWN` straight to `FAILED_PERMANENT` or immediately resend. For `chat.postMessage`, Slack may have created the message before the response was lost. Attach a stable `event_id`, log attempts, and run reconciliation to prevent duplicates.

A transactional outbox can persist events alongside business transactions. Workers read the outbox, call Slack, and update state. However, database transactions do not span the Slack API; a window still exists where the request succeeded but the database has not yet saved `channel`/`ts`. Handle uncertain states with reconciliation, and never claim exactly-once if the system cannot guarantee it.

### Idempotency and unique constraints

`event_id` should remain stable across retries of the same event. A unique constraint across `workspace_id`, `event_id`, and notification kind prevents creating two message records for the same task. If one event intentionally produces multiple messages, include `notification_kind` or `sequence` in the key.

Never use `message_ts` as a pre-send idempotency key, as it only exists after Slack creates the message. Never use message text as a key, because identical alerts may validly repeat or wording may change across template updates.

## Java/Spring repository and service example

A condensed entity modeling Slack identifiers:

```java
@Entity
@Table(name = "slack_message")
public class SlackMessageEntity {
    @Id
    private UUID id;

    private String eventId;
    private String workspaceId;
    private String channelId;
    private String messageTs;
    private String threadTs;
    private String senderId;
    private String transport;
    private String deliveryStatus;

    // Getters/setters or constructors per project conventions.
}
```

Keep `messageTs` and `threadTs` as `String`. Never map them to `long` or `double`. If chronological sorting is needed, add a separate normalized timestamp column, while preserving the original Slack timestamp column verbatim for API calls.

Example after `chat.postMessage` succeeds:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(destination.channelId())
    .text(messageText)
);

if (!response.isOk()) {
    deliveryRepository.markFailed(eventId, response.getError());
    return;
}

SlackMessageEntity record = new SlackMessageEntity();
record.setEventId(eventId);
record.setWorkspaceId(destination.workspaceId());
record.setChannelId(response.getChannel());
record.setMessageTs(response.getTs());
record.setTransport("WEB_API");
record.setDeliveryStatus("SENT");
repository.save(record);
```

This is a simplified example. In production, persist `SENDING` before calling the API, handle the case where the API succeeds but database saving fails, ensure unique event IDs, and store sanitized errors. If the response returns a different channel than configured, inspect it and save the Slack-confirmed value or flag an anomaly per policy rather than silently misassigning it.

## Using saved references for the message lifecycle

With `workspace_id`, `channel_id`, `message_ts`, and `thread_ts`, the application can execute the following operations per Slack app permissions:

- **Reply in thread:** call `chat.postMessage` with the parent message's `channel` and `thread_ts`; save the reply's new `ts`.
- **Update message:** call `chat.update` with the target message's `channel` and `ts`, provided the token has permission to update that message.
- **Delete message:** call `chat.delete` with `channel` and `ts`, subject to token identity and author permissions allowed by Slack.
- **Fetch permalink:** call the appropriate API with `channel` and `message_ts` if a message link is needed; permalink access still depends on conversation permissions.
- **Track files:** use `slack_file_id` together with the workspace to fetch metadata or manage resources per supported APIs.

Never pass `thread_ts` in place of `message_ts` when updating or deleting a specific reply. `thread_ts` identifies the root thread; `message_ts` identifies the target message being modified.

## Security, data isolation, and retention

Slack IDs are generally not secrets in the sense of tokens, yet they are still internal identifying data. Control who can query message and resource tables, especially in multi-tenant or multi-workspace applications.

Key principles:

- Always query messages by both workspace and internal ID; avoid looking up by `channel_id` alone in multi-tenant systems.
- Verify that the record's workspace matches the active installation/token before calling the API.
- Store tokens in a secret manager; keep only `credential_ref` or installation IDs in business tables.
- Never persist temporary upload URLs, signed URLs, or `response_url` values in long-term reference tables.
- Do not store full payloads containing personal data if only `payload_version`, event ID, and source object IDs are needed.
- Enforce retention limits on message metadata and resource references per organizational policy; purge or redact references when source resources are deleted on request.
- Audit update/delete/share actions with actor, timestamp, message ID, and sanitized outcome.

If permalinks are stored, treat them as pointers to access-controlled resources rather than credentials. Even so, never leak private-channel permalinks into public places or uncontrolled logs.

## Testing identifier storage and usage

Test repositories, response mappings, and lifecycle actions against mocked Slack data before hitting a real workspace.

| Scenario | Expected outcome |
|---|---|
| `chat.postMessage` returns `ok=true`, channel, and ts | Correctly persists workspace, channel, verbatim ts, and event ID |
| `ok=false` | Does not create a `SENT` message record; persists sanitized error |
| Message is a reply | Persists reply's `message_ts` and root's `thread_ts` separately |
| Timestamp with fractional digits | Read/write leaves original string unaltered |
| Two workspaces have channels with the same name | Records stay isolated by workspace ID and channel ID |
| Channel is renamed | Routing still uses saved channel ID; display name metadata can update separately |
| Incoming Webhook returns `ok` | Persists configured destination and result; never fabricates `message_ts` |
| File upload succeeds but complete/share not done | Resource stays in incomplete-upload state, not marked shared |
| Database save fails after Slack returns success | Records out-of-sync condition and triggers reconciliation workflow |
| Token belongs to another workspace | Blocked before calling Slack or handled as authentication mismatch |
| Event is replayed | Unique key/idempotency prevents unintended duplicate message records |
| Reply in a thread needs deletion | Uses `channel_id` and `message_ts` of that specific reply |

For integration tests, use a staging workspace and a dedicated app. Never use production channels or files containing real data to test updates, deletions, or uploads.

## Data design checklist for a Slack sender

- [ ] Installation records exist per workspace with secure credential references.
- [ ] Every message record stores `workspace_id` and `channel_id`.
- [ ] `message_ts` is stored verbatim as a string from `chat.postMessage` responses.
- [ ] `thread_ts` is stored separately for replies; never mixed with the current message's timestamp.
- [ ] Messages are linked to `event_id` and source resource IDs.
- [ ] Slack file IDs are stored instead of temporary upload URLs.
- [ ] Metadata distinguishes Web API from Incoming Webhooks; never assumes webhooks return `ts`.
- [ ] Statuses cover `PENDING`, `SENDING`, `SENT`, `RETRY_WAIT`, `UNKNOWN`, and appropriate final errors.
- [ ] Unique constraints or idempotency keys guard delivery events.
- [ ] Handles the case where Slack succeeds but the database fails to persist the response.
- [ ] Validates matching workspace/token/destination before update, reply, or delete operations.
- [ ] No tokens, signed URLs, or temporary upload URLs are stored in message tables.
- [ ] Retention and audit policies cover message/resource references.

## Conclusion

A Slack sender can manage the full notification lifecycle when it accurately persists workspace ID, channel ID, message `ts`, thread root `thread_ts`, and created resource references. `chat.postMessage` returns `channel` and `ts` for storage; Incoming Webhooks typically return only `ok`, so timestamps must never be fabricated. Keep timestamps as strings, link messages to event IDs and source resources, save Slack file IDs rather than temporary upload URLs, and distinguish `UNKNOWN` outcomes from confirmed failures. These records form the foundation for replies, updates, deletions, reconciliation, and sender testing in Java/Spring applications.
