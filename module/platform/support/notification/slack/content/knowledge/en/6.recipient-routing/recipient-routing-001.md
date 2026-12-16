# Use Stable IDs Instead of Relying on Channel Names or Display Names

When routing Slack notifications, an application should store and send using the conversation ID rather than relying on a channel name like `#support-alerts` or a recipient's display name. Names help humans recognize channels, but they can be renamed, duplicated across workspaces, or changed according to user profiles. An ID is the identifier that the Slack Web API uses to pinpoint the exact conversation or user within a workspace.

In a Java/Spring system, separate three concepts: the logical recipient key managed by the application, the Slack ID used when calling the API, and the display name kept only for operational support. As a result, when a channel is renamed or an on-call team switches channels, the development team can update the mapping without modifying business logic.

```mermaid
flowchart TD
    A[Business event] --> B[recipientKey: support-on-call]
    B --> C[Recipient registry]
    C --> D[workspaceKey + channelId]
    D --> E[Check allowlist and status]
    E --> F[Slack Web API: chat.postMessage]
    F --> G[Slack conversation]
    G --> H[Save channel and message ts]
```

## 1. Why Are Channel Names Not Good Identifiers?

Channel names are designed for workspace members to easily read and search. Administrators may rename `#support-alerts` to `#support-on-call` when the organization changes its on-call practices. If source code or the database only stores names, a single rename can break routing or cause the application to send notifications to the wrong place.

Names are also insufficient to distinguish workspaces. An organization might have an `#alerts` channel in development, staging, and production. Identical names do not mean they are the same conversation. Furthermore, user display names can change, be identical, or vary by capitalization, whitespace, and Unicode characters.

| Value | Used for | Should it be a routing key? |
|---|---|---|
| Channel name such as `support-alerts` | Human display and search | No |
| Channel ID such as `C0123456789` | Identifying a conversation in the Slack API | Yes, within the corresponding workspace |
| Bot/user display name | Readable UI and logs | No |
| User ID such as `U0123456789` | Identifying a user for mentions or lookups | Yes, within the appropriate workspace/org |
| Recipient key such as `support-on-call` | Application business rules | Yes, as a logical key to look up mappings |

Slack channel IDs typically take a string form like `C...` or `G...`, but the application should not depend on prefixes or parse the ID structure itself. Treat IDs as opaque strings issued by Slack and store them verbatim.

## 2. Decoupling Recipient Keys from Slack Channel IDs

Business events should not contain channel IDs or channel names. An event only needs to state which logical recipient group the notification belongs to. For example, `PaymentFailed` can request delivery to `payments-on-call`; the router looks up the registry to find the corresponding workspace and channel ID.

Example event and command:

```java
public record PaymentFailed(
    String eventId,
    String paymentId,
    String orderId,
    String severity
) {}

public record NotificationCommand(
    String eventId,
    String recipientKey,
    String text,
    String threadTs
) {}
```

`recipientKey` belongs to the application's business domain, such as `support-on-call`, `payments-on-call`, or `engineering-digest`. This key should remain stable according to the notification's purpose, not tied to the current channel name. When the support team moves from channel A to channel B, only the mapping for `support-on-call` needs to change.

A recipient reference model can contain:

```java
public record SlackRecipient(
    String workspaceKey,
    String channelId,
    String displayName,
    boolean active
) {}
```

`workspaceKey` is an internal key that selects the workspace configuration and corresponding token. `channelId` is the identifier used in the API. `displayName` serves only admin screens or controlled logs; do not use it for sending. `active` allows pausing a destination without deleting configuration history.

## 3. Storing Mappings by Workspace and Channel ID

With a single workspace and a few fixed channels, mappings can live in Spring configuration. With multiple workspaces, tenants, or frequently changing channels, mappings can be stored in a database and managed via an admin UI or controlled configuration workflow.

Example `application.yml`:

```yaml
app:
  slack:
    workspace-key: production
    recipients:
      support-on-call:
        channel-id: ${SLACK_CHANNEL_SUPPORT_ON_CALL}
        display-name: support-alerts
        active: true
      payments-on-call:
        channel-id: ${SLACK_CHANNEL_PAYMENTS_ON_CALL}
        display-name: payments-alerts
        active: true
```

Environment variables must contain the actual channel IDs obtained from the target workspace. `display-name` is solely a descriptive label for operators; changing this label must not change the delivery destination. Do not put a channel name as a fallback value for `channel-id`.

If the application serves multiple workspaces, do not use a global map keyed only by recipient key if the same key can map to different channels per tenant. Use a composite key `(workspaceKey, recipientKey)` or a relational table containing both fields. Each workspace must be paired with a token issued within that exact workspace.

Example database table:

| Column | Purpose |
|---|---|
| `workspace_key` | Selects the workspace and secret set |
| `recipient_key` | Logical key managed by the application |
| `channel_id` | Conversation ID used in the Slack API |
| `display_name` | Latest channel name for display |
| `active` | Enables or pauses routing |
| `verified_at` | Timestamp when the mapping was last verified |
| `updated_at` | Timestamp of configuration change |

A unique constraint should be placed on `(workspace_key, recipient_key)` so that a recipient key in a workspace has only one active mapping, unless business requirements allow sending to multiple destinations. If a notification type needs to be sent to multiple channels, model the one-to-many relationship explicitly and test ordering, per-destination errors, and retry policies.

## 4. Retrieving and Verifying Channel IDs

A channel ID can be obtained in the Slack UI from channel details or the conversation URL, or via the Slack Web API using a token with appropriate read scopes. When onboarding a destination, the workflow should:

1. Identify the target workspace and verify that the token belongs to that workspace.
2. Select the channel via the UI or the allowed channel list.
3. Retrieve the channel ID and store it verbatim in configuration.
4. Use `conversations.info` to verify the ID if the application has the required read scope.
5. Confirm the bot has joined the channel when the delivery flow requires membership.
6. Send a test message using the actual configuration and verify the response.

`conversations.list` can be used in onboarding tools or channel catalog sync jobs. This API is paginated and requires read scopes appropriate for the conversation type. It should not be called on every notification send. Once a channel is selected, store its ID in the registry and use it directly in the delivery flow.

Example checking a channel using the Slack Java SDK:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.conversations.ConversationsInfoResponse;

public class SlackChannelLookup {
    private final MethodsClient methods;

    public SlackChannelLookup(MethodsClient methods) {
        this.methods = methods;
    }

    public ChannelCheck check(String channelId) throws Exception {
        ConversationsInfoResponse response = methods.conversationsInfo(request ->
            request.channel(channelId)
        );

        if (!response.isOk()) {
            return new ChannelCheck(false, null, response.getError());
        }

        var channel = response.getChannel();
        return new ChannelCheck(
            true,
            new ChannelDetails(channel.getId(), channel.getName(), channel.isMember()),
            null
        );
    }

    public record ChannelDetails(String id, String name, Boolean isMember) {}
    public record ChannelCheck(boolean success, ChannelDetails channel, String error) {}
}
```

This is an illustrative example; verify response types and getters against the Slack Java SDK version in use. Required conversation read scopes may differ between public and private channels. If the service only needs to send notifications and channel IDs are already managed, there is no need to grant extra read scopes just to look up names before every send.

A `channel_not_found` result does not necessarily mean the channel was deleted. The ID may belong to another workspace, the bot may lack permission to view a private channel, or the configuration may be wrong. Check the workspace, token, and access permissions before changing the mapping.

## 5. Sending by ID via the Slack Web API

The `chat.postMessage` method accepts a conversation ID in the `channel` field. With the Slack Java SDK, the router can look up the recipient key and pass the channel ID to the sender:

```java
public interface RecipientRegistry {
    SlackRecipient find(String workspaceKey, String recipientKey);
}

public class SlackNotificationSender {
    private final MethodsClient methods;
    private final RecipientRegistry recipients;
    private final String workspaceKey;

    public SlackNotificationSender(
        MethodsClient methods,
        RecipientRegistry recipients,
        String workspaceKey
    ) {
        this.methods = methods;
        this.recipients = recipients;
        this.workspaceKey = workspaceKey;
    }

    public SendResult send(NotificationCommand command) throws Exception {
        SlackRecipient recipient = recipients.find(
            workspaceKey,
            command.recipientKey()
        );

        if (recipient == null || !recipient.active()) {
            return SendResult.failure("recipient_unavailable");
        }

        var response = methods.chatPostMessage(request -> {
            request.channel(recipient.channelId()).text(command.text());
            if (command.threadTs() != null && !command.threadTs().isBlank()) {
                request.threadTs(command.threadTs());
            }
            return request;
        });

        if (!response.isOk()) {
            return SendResult.failure(response.getError());
        }

        return SendResult.success(response.getChannel(), response.getTs());
    }
}
```

In this example, the sender does not need to know the channel name. The name appears only in the admin layer or configuration UI. `MethodsClient` must be created with the token of the selected workspace; do not pair a channel ID from workspace A with a token from workspace B.

The `SendResult` model can store the channel and timestamp returned by Slack:

```java
public record SendResult(
    boolean success,
    String channelId,
    String messageTs,
    String errorCode
) {
    public static SendResult success(String channelId, String messageTs) {
        return new SendResult(true, channelId, messageTs, null);
    }

    public static SendResult failure(String errorCode) {
        return new SendResult(false, null, null, errorCode);
    }
}
```

Only mark delivery as successful when the API response has `ok: true`. Store the `channel` ID and `ts` from the response, because Slack may return the actual processed channel ID and message timestamp. Do not use display names to infer timestamps or assemble IDs from other strings.

## 6. Using User IDs Instead of Display Names

Routing may need to mention an individual or an on-call group in the message body. When doing so, use the corresponding Slack user ID or group ID instead of display names, emails, or guessed `@username` strings. Display names can collide or change; IDs allow Slack to identify the exact target.

In Slack `mrkdwn`, a user mention has the form `<@U0123456789>`. Construct this syntax from a verified and allowlisted user ID in the registry. Do not concatenate raw user-supplied strings directly into mention syntax, as the content could trigger unintended mentions or ping the wrong person.

If user IDs need to be looked up, use admin tools or the Slack Web API with appropriate scopes, then store the ID alongside the workspace/org context according to the application's data model. When a user leaves the organization or is deactivated, the recipient mapping needs to be updated; a stable ID does not mean the account remains active or able to receive notifications.

Similarly to channels, keep the display name as cached data for operator readability. If the name changes, update the display label without changing the ID key. Do not use email as a Slack delivery identifier because emails can change and may not be returned by the API without sufficient scopes or privacy policies.

## 7. Pairing Channel IDs with Thread Timestamps

When sending a root message, Slack returns `ts`. To post updates to the thread, set `thread_ts` to the parent message's timestamp. Timestamps are only meaningful within their respective conversation, so you must store the pair of channel ID and thread timestamp.

Example linkage record:

| Field | Example | Meaning |
|---|---|---|
| `workspace_key` | `production` | Workspace that sent the notification |
| `channel_id` | `C0123456789` | Conversation containing the thread |
| `root_message_ts` | `1712345678.000100` | Timestamp of the root message |
| `business_key` | `INC-1042` | Tracked incident |

Do not store `thread_ts` alone and assume it can be used in any channel. When an incident is notified to multiple channels, each destination may have its own root message and separate timestamp.

## 8. Managing Renames and Channel Changes

When a channel is renamed, the channel ID usually remains the conversation identifier used by the API. Therefore, notifications continue reaching the right channel if the ID mapping remains valid. You can update `displayName` so the admin UI displays the new name. There is no need to modify the recipient key or business events solely because a channel was renamed.

When the organization moves notifications to a different channel, this is an actual destination change. Update the mapping from the recipient key to the new channel ID through a controlled process. Change history should be recorded—including actor, timestamp, old/new values, and reason—for auditing when notifications go to the wrong place.

If a channel is archived, the bot is removed from the channel, or the app loses permissions, the mapping may still exist in configuration, but delivery will fail. Mark the recipient inactive or update it to a new destination after owner confirmation. Do not automatically search for a similarly named channel and redirect notifications there; doing so could send data to an unauthorized group.

Channel IDs must be scoped to a workspace. When migrating the app to another workspace, do not assume old IDs work in the new workspace. Create or select channels in the target workspace, retrieve the new IDs, verify membership, and update the mapping. Retain `workspaceKey` in the registry to avoid mixing IDs across environments.

## 9. Do Not Trust Channel IDs Provided by External Clients

If the application exposes a REST endpoint allowing another system to request a Slack notification, do not accept an arbitrary `channelId` from the request and pass it straight to `chat.postMessage`. A buggy or compromised client could send notifications to unauthorized channels.

Instead, the internal API should accept an allowed notification type or recipient key. The backend checks caller permissions, determines the workspace, and looks up the channel ID in the registry. If the business case genuinely requires choosing among multiple channels, use a list of recipient keys authorized for that caller.

Example internal request:

```json
{
  "eventId": "evt-2026-00142",
  "recipientKey": "support-on-call",
  "message": "Ticket SUP-8821 requires priority handling."
}
```

The backend resolves the recipient key without the client needing to know the channel ID. This also allows changing channels without updating every calling system.

## 10. Channel Catalog Synchronization and Error Handling

If the registry is updated manually, a verification step is needed when mappings change. If the registry is synchronized automatically, use paginated Slack APIs, appropriate read scopes, and rate limits. Store the ID as the primary key; name, channel type, and membership status are updatable metadata.

Common routing errors:

| Error or situation | Possible cause | Action |
|---|---|---|
| `channel_not_found` | Wrong ID, wrong workspace, inaccessible private channel, or archived channel | Verify workspace, ID, and permissions with the channel owner |
| `not_in_channel` | Bot has not joined the channel | Invite the bot to the channel and retry in a controlled manner |
| `missing_scope` | Token lacks required scope | Update OAuth scopes and reinstall the app if needed |
| `invalid_auth` | Incorrect or invalid token | Check the secret and workspace for the token |
| Recipient key has no mapping | Configuration is not registered | Flag a configuration error; do not fall back to an arbitrary channel |
| Mapping points to an old channel | Channel has been replaced | Owner confirms the new channel and updates the mapping |

Do not infinitely retry configuration or permission errors. For HTTP 429, honor `Retry-After`; for transient network errors, use bounded retries with backoff. When a timeout leaves the delivery outcome unknown, apply deduplication by event ID and reconciliation to limit duplicate messages.

Incoming Webhooks are a different case: a webhook URL is created for a configured destination channel. You cannot treat a channel name or an arbitrary `channel` field in the payload as a general routing mechanism. If the application needs to dynamically select destinations by recipient key and channel ID, use the Slack Web API with a bot token.

## 11. Testing Routing with Stable IDs

Tests should verify that the router does not depend on channel names and does not pick a destination on its own when a mapping is missing.

**Unit tests for the registry:** the same recipient key returns the configured channel ID; changing the display name does not change the channel ID; inactive or nonexistent mappings are rejected.

**Unit tests for the sender:** mock `MethodsClient` and verify the request passes the exact channel ID, content, and `thread_ts`; no request uses the display name as the `channel` field.

**Channel rename test:** update display name metadata while keeping the channel ID; subsequent notifications still go to the same conversation.

**Channel move test:** update the mapping to a newly verified ID; the business event keeps the old recipient key and the sender uses the new ID.

**Multi-workspace test:** the same recipient key in two workspaces can point to two different channel IDs; the sender always uses the token for the correct workspace.

**Permission tests:** simulate `channel_not_found`, `not_in_channel`, `missing_scope`, and `invalid_auth`; verify errors are classified, not retried infinitely, and do not fall back to another channel.

Cases that can be included in a test matrix:

| Scenario | Expected outcome |
|---|---|
| Channel renamed, ID unchanged | Notification still reaches the right conversation |
| Two workspaces have channels with the same name | Each workspace uses its own ID and token |
| Unconfigured recipient key | Returns error, does not send to a default channel |
| Mapping switched to a new ID | Notification uses the new ID after verification |
| Thread timestamp belongs to another channel | Rejects or records error; does not post to the wrong thread |
| Client sends channel ID outside allowlist | Backend rejects that ID |

## 12. Complete Example: Routing Support Alerts

Suppose the application receives `SupportTicketEscalated` and needs to notify the support on-call team. The handler creates a `NotificationCommand` with `recipientKey = support-on-call`. The registry looks up the `(production, support-on-call)` mapping and returns the verified channel ID. The sender uses a `MethodsClient` initialized from the production workspace's bot token to call `chat.postMessage` with that ID.

If the channel is renamed from `#support-alerts` to `#support-on-call`, Slack still accepts requests using the existing channel ID; administrators simply update the display name in the registry. If the on-call team moves to a new channel, the owner confirms the new channel, invites the bot, retrieves the channel ID, and updates the mapping. Business code continues emitting the same recipient key.

When Slack returns `ok: true`, the application stores `channel` and `ts` alongside the event ID. If updates need to be posted in the thread, store both the channel ID and the root timestamp. If `not_in_channel` is returned, ask the channel owner to add the bot; if `channel_not_found` is returned, verify the workspace, ID, and channel status. These errors must be handled as configuration or permission issues rather than automatically redirecting alerts to a similarly named channel.

With this design, channel names only assist human reading and administration. Recipient keys keep business rules stable, while workspace and channel IDs pinpoint exactly where Slack receives notifications. This makes renames, on-call team transitions, and multi-environment operations controllable without coupling business code to Slack's display structure.
