# Principle of least privilege and avoiding reading history unnecessarily

## 1. Why apply the principle of least privilege?

A Slack app should only be granted the permissions needed to perform its defined functions. This is the principle of **least privilege**: if an application only sends alerts to a few channels, it does not need permission to read full message history, access DMs, or manage every conversation in the workspace.

The broader the permissions, the larger the blast radius if a token leaks, application code has a bug, or a processing flow is abused. A bot with permission only to post messages into designated channels has a much smaller impact surface than one that can send, read history across many conversation types, and access files and user records.

For the `SUPPORT_NOTIFICATION_SLACK` system, clearly separate the requirements:

- Send new notifications to configured channels.
- Send replies into threads whose identifiers the application has stored.
- Read history or thread contents to sync, analyze, or respond conversationally.
- Read channel lists or member profiles to discover targets.
- Upload files, receive events, or perform other interactive operations.

These are distinct capabilities and may require different scopes. Do not pre-grant all permissions just because the application might need them later. When a new requirement arises, identify the exact API, required scopes, and business justification before updating permissions.

## 2. Distinguishing tokens and scopes

A **token** is the credential Slack uses to identify the app or user calling the API. A **scope** describes the API operation groups that the token is allowed to perform once permissions are approved. A valid token does not mean the application holds every permission; effective access still depends on token type, granted scopes, installation, and conversation access rights.

Common token types:

| Token type | Role | Notes for notification systems |
|---|---|---|
| Bot token | Represents the bot user of an app installation in a workspace | Usually the right choice for sending automated notifications with `chat.postMessage` |
| User token | Represents a user who granted permissions to the app | Use only when a feature genuinely needs to act under a user identity; never substitute for a bot token out of convenience |
| App-level token | Authenticates certain app-level features, such as Socket Mode | Not the standard token for calling `chat.postMessage` as a bot user |
| Incoming Webhook URL | Secret allowing messages to be posted to a configured channel | A URL-based credential; protect like a secret and do not confuse with Web API tokens |

Common prefixes such as `xoxb-`, `xoxp-`, or `xapp-` help identify token types during operations, but should never be used as the sole verification mechanism. Rely on how the token was issued, installation metadata, and verification results from Slack.

**The Slack SDK does not create a separate permission system.** The Java SDK is a client library calling the Slack Web API. What a request is permitted to do is still governed by the token, scopes, and the Slack app's corresponding access rights.

## 3. Mapping scopes to actual features

Before adding scopes, build a mapping table from features to APIs and permissions. For an alert-only bot, the configuration can stay very small.

| Need | API or mechanism | Typically related permissions | Needs to read history? |
|---|---|---|---|
| Send a new message via Web API | `chat.postMessage` | Bot scope `chat:write` | No |
| Reply to a thread with known `thread_ts` | `chat.postMessage` with `thread_ts` | `chat:write` | No |
| Send a message via Incoming Webhooks | POST to configured webhook URL | Separately configured and protected webhook | No |
| Read conversation list or metadata | Corresponding `conversations.*` methods | Metadata read scopes matching conversation type and API | Does not necessarily require reading message history |
| Read channel or DM message history | `conversations.history` | History scope matching conversation type | Yes |
| Read thread contents | `conversations.replies` | History scope matching conversation type | Yes |
| Upload files to Slack | Corresponding file upload APIs | File upload permission, typically `files:write` | No |

Exact scope names and access rules may depend on conversation type, token type, and changes in the Slack API. Cross-check the official documentation of the specific API method your application calls before declaring scopes. The table above guides design and does not replace verifying official permission requirements for each API.

If the bot only sends notifications, start with `chat:write` and access to the target channels. Do not add `channels:history`, `groups:history`, `im:history`, or `mpim:history` "just in case." History scopes grant access to read contents of the corresponding conversations and substantially expand the data scope the app can reach.

## 4. Sending messages without reading history

A common design mistake is calling `conversations.history` to find the latest message before posting an alert. When the goal is simply creating a new message, that step is unnecessary: `chat.postMessage` returns `channel` and `ts` on success. The application can store those values for future reference.

Root message delivery flow:

1. The notification service receives a business event.
2. The routing policy retrieves the channel ID from approved configuration.
3. The Slack adapter calls `chat.postMessage` with a bot token holding `chat:write`.
4. When Slack returns success, the adapter extracts `channel` and `ts` from the response.
5. The application persists that reference alongside its `event_id` or `incident_id`.

Condensed example response:

```json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "ts": "1733834700.000200"
}
```

`ts` is the Slack-assigned message identifier. Preserve it verbatim as a string. There is no need to read channel history to infer the timestamp just created.

### Sending example with the Slack Java SDK

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackAlertSender {
    private final MethodsClient methods;
    private final String channelId;

    public SlackAlertSender(String botToken, String channelId) {
        this.methods = Slack.getInstance().methods(botToken);
        this.channelId = channelId;
    }

    public String send(String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack chat.postMessage failed: " + response.getError()
            );
        }

        return response.getTs();
    }
}
```

This snippet illustrates the minimal delivery path. In a Spring application, load the token from a secret manager or environment secrets configuration; the channel ID must come from controlled routing configuration. There is no reason to add message-reading APIs to this sender class.

## 5. Replying to a known thread without reading history

If the application stores the `channel_id` and `root_ts` of the original message, it can continue the thread via `chat.postMessage` using the `thread_ts` field. Posting a reply does not require reading the entire thread history.

Example:

```java
public String reply(String channelId, String rootTs, String text)
        throws Exception {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .threadTs(rootTs)
        .text(text)
    );

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack thread reply failed: " + response.getError()
        );
    }

    // This ts belongs to the new reply; rootTs remains unchanged.
    return response.getTs();
}
```

`rootTs` must be the `ts` of the parent message, not the `ts` of the latest reply. The application can store the reference keyed by `incident_id` in its database:

| Field | Purpose |
|---|---|
| `incident_id` | Business key for looking up the incident in the application |
| `channel_id` | Conversation containing the root message |
| `root_ts` | `ts` of the root message, used as `thread_ts` for replies |
| `created_at` | Timestamp when the application saved the reference |

When an incident update occurs, the service reads the application's own reference record and sends a reply. This reads data owned by the application itself, rather than reading Slack history. This approach reduces required scopes and avoids depending on searching messages in the channel.

## 6. When is reading history genuinely needed?

Reading history can be a legitimate requirement, but it must have a concrete justification. Scenarios that may need it include:

- Syncing Slack content into an internal archive or search tool.
- Building conversation analytics or reporting based on posted messages.
- Recovering thread references when the application lost `root_ts` data and has no other data source.
- Driving a workflow that must read conversation content to determine state or responses.
- Supporting an admin tool that displays history within authorized boundaries.

Even when one of these requirements exists, constrain the scope:

1. Identify the exact conversation type to read: public channel, private channel, DM, or group DM.
2. Select the API and scopes matching that conversation type.
3. Restrict channel IDs to an allowlist or administrator-approved scope.
4. Fetch only the time range or message count required for the task.
5. Handle pagination and store checkpoints so every run does not reload all data.
6. Retain sensitive content no longer than necessary; enforce retention and deletion policies.
7. Audit the reason for reading, conversations accessed, and processing outcomes.

Do not use history permissions to replace an application-owned business datastore or reference table. If the goal is merely knowing whether a notification was sent, store the API result, `channel`, `ts`, and delivery status in your application.

## 7. History-reading scopes and their consequences

Slack provides history-reading scopes corresponding to each conversation type. Common names include:

| Scope | Related data scope |
|---|---|
| `channels:history` | History content of public channels accessible to the app |
| `groups:history` | History content of private channels accessible to the app |
| `im:history` | DM history content |
| `mpim:history` | Group DM history content |

Adding a scope does not guarantee the bot can read every conversation of that type. The app must still satisfy Slack access and membership requirements. Conversely, do not add all four scopes just to handle a single notification channel.

Reading history can pull data into your system that the application does not need for alerting, such as private employee discussions or content in cross-team channels. This increases security, access control, auditing, retention, and personal-data handling obligations. Enable these scopes only with a data-owner-approved use case.

Conversation metadata read scopes like `channels:read` or equivalents also merit separate consideration. If channel IDs are statically configured and managed outside Slack, a message-sending app may not need to list all channels. Never grant metadata read permissions merely to avoid storing a small configuration value the application already knows.

## 8. Incoming Webhooks and permission boundaries

Incoming Webhooks are a different message-delivery mechanism from calling the Web API with a bot token. A webhook URL is created and configured for a specific target channel. The application sends an HTTP POST to that URL to post content; for basic notification delivery, no history-reading scopes are needed.

Points to remember:

- A webhook URL is a secret. Anyone possessing the URL can use it to post content to the configured destination.
- A webhook is bound to its configured channel; do not treat it as an arbitrary routing mechanism to any channel.
- Sending messages via a webhook does not grant the application permission to read messages or threads.
- If you need `ts` immediately in the send response or need other Web API operations, pick the appropriate method and design a clear reference-persistence flow.
- If you only need to send notifications, do not add bot history scopes to the installation just because webhooks are used in the same module.

With the Slack Web API, the `chat:write` bot scope is the typical starting point for message delivery. With Incoming Webhooks, usage relies on webhook configuration and its secret URL. The two mechanisms have different authentication models, so manage their secrets and permissions separately.

## 9. Block Kit, Events API, and extended features

Block Kit is a message presentation format. When sending `blocks` in a `chat.postMessage` payload, the application still needs the corresponding message-sending permission; using Block Kit alone never requires history-reading scopes.

Some extended features may introduce additional permission needs:

| Feature | What to consider |
|---|---|
| Buttons or interactive components | Configure an Interactivity Request URL and verify Slack requests; additional API scopes are only needed if server-side handlers call extra APIs requiring permissions |
| Receiving message events from Slack | Declare Event Subscriptions and needed bot events; certain event types require corresponding read scopes |
| Uploading files | Grant only the required upload permission, e.g. `files:write`, if the product actually sends files |
| Reading user details | Add appropriate user information scopes only when a feature needs to look up identities or profiles |
| Reading threads for sync | Use `conversations.replies` and the history scope matching the conversation type when specifically required |

Do not enable Event Subscriptions or Socket Mode if the application only sends one-way notifications and has no need to receive events. Do not add message-reading scopes just to render buttons in Block Kit. Treat sending, receiving events, reading history, and handling files as separate permission decisions.

## 10. Declaring minimal bot scopes

For a Slack app that only needs to send notifications to channels the bot has been added to, an illustrative manifest may declare only `chat:write`:

```yaml
display_information:
  name: Support Notifications

features:
  bot_user:
    display_name: Support Notifier

oauth_config:
  scopes:
    bot:
      - chat:write
```

This is a minimal manifest illustrating message-sending scope, not a complete configuration for every app. Production apps require additional fields and settings depending on installation flow, redirects, and use cases. Do not add `channels:history`, `groups:history`, `im:history`, or `mpim:history` if the app does not read the corresponding contents.

If sending to public channels the bot has not joined is required, Slack provides the `chat:write.public` scope for certain public-channel posting scenarios. Evaluate carefully before adding this permission. For alerting systems with a known list of targets, a more controllable approach is usually inviting the bot into the exact approved channels and granting only `chat:write`.

After modifying OAuth scopes, the app may need to be reinstalled or re-approved by an administrator so tokens receive the new permissions. Updating the manifest or source code does not automatically add scopes to already-issued tokens.

## 11. Protecting tokens and constraining deployment scope

Least privilege must be paired with sound secret management:

- Store bot tokens and webhook URLs in a secret manager or deployment platform vault.
- Never commit secrets to Git, sample config files, documentation, tickets, or logs.
- Isolate secrets between staging and production; never use production tokens in test environments.
- Restrict which personnel and service accounts have permission to read secrets.
- Rotate or revoke tokens on suspected exposure, staff turnover, or app decommissioning.
- Never log full HTTP request headers or webhook URLs when handling errors.
- Monitor authentication failures and permission changes to catch misconfigurations.

Beyond scopes, restrict delivery destinations to channel IDs in approved configuration. Never accept an arbitrary `channel_id` from an untrusted payload and send messages there. Separate configuration by environment and record installation, workspace, and target channels for operational auditing.

## 12. Testing least privilege

Permission testing should verify both allowed and disallowed operations. For an alert-only bot, a test suite can include:

1. Sending a message to a test channel the bot has been added to; verify the API succeeds and the app stores `channel` and `ts`.
2. Sending a reply using the stored `thread_ts`; verify the reply appears in the right thread.
3. Verifying the app does not declare history scopes when it has no history-reading features.
4. Verifying the delivery flow does not call `conversations.history` or `conversations.replies` when only posting new messages or replying to known threads.
5. Verifying the bot cannot post to targets outside the allowlist per application policy.
6. Verifying tokens never appear in logs, exception messages, or pipeline output.
7. Revoking or rotating a token in a test environment to confirm authentication errors are classified and handled cleanly.

A useful design check is auditing the installation's scope list alongside the Slack API methods actually called in source code. Every scope should have at least one specific feature explaining why it exists. Scopes with no use case, no owner, or no active usage should be removed once you verify no flow depends on them.

## 13. End-to-end example: alert-only bot

Suppose `support-api` needs to send an alert whenever a request-processing job fails. The application only needs a bot user, a bot token with `chat:write`, and access to the configured `#support-alerts` channel.

When the event occurs, the notification service selects the channel from the allowlist, builds the message, calls `chat.postMessage`, and saves `channel_id` and `ts`. If an incident update is needed, the application reads `root_ts` from its database and calls `chat.postMessage` with `thread_ts`. Neither flow needs to read channel history.

If the product later needs to sync employee replies from Slack back into the system, that is a new requirement. The team must identify which conversations are read, data usage purposes, retention windows, corresponding history permissions, and the approval process. Only after that decision is approved should you add scopes and implement the read flow.

```mermaid
flowchart TD
    A[Application event] --> B[Notification service]
    B --> C[Select channel from allowlist]
    C --> D[Slack API with chat:write]
    D --> E[Receive channel and ts]
    E --> F[Save root_ts in database]
    F --> G[Update needed?]
    G -->|Yes| H[Send reply with saved thread_ts]
    G -->|No| I[Done]
    H --> I
```

This design keeps the bot's permissions focused on delivering notifications. The application owns its own delivery state and thread references, avoiding the need to read Slack conversation data merely to fulfill alerting.

## 14. Common pitfalls

- **Granting every scope upfront:** increases blast radius if a token leaks and makes permissions hard to audit.
- **Adding history scopes to send messages:** sending messages and reading history are separate functions; `chat:write` is usually enough for sending flows.
- **Reading history to locate the message just posted:** take `channel` and `ts` directly from the `chat.postMessage` response and persist them.
- **Re-reading the thread before every reply:** if `root_ts` is already stored, reply directly using `thread_ts`.
- **Confusing the SDK with an authorization mechanism:** the SDK is just a client; Slack tokens and scopes still determine permissions.
- **Confusing Incoming Webhooks with bot tokens:** a webhook URL is a separate secret and does not grant conversation-reading rights.
- **Assuming a scope guarantees access to every channel:** the app must still satisfy conversation access rights and membership.
- **Using `chat:write.public` instead of managing membership without evaluation:** broader permissions may be unnecessary if the bot only posts to a fixed list of channels.
- **Treating manifest scope edits as already active:** installations and tokens must be updated through Slack's required reinstallation/approval flow.
- **Failing to audit scopes periodically:** stale permissions may linger long after a feature is removed.

Start from the smallest viable capability, choose the appropriate token and scopes, save `channel_id` and `ts` upon successful delivery, and read history only for approved use cases. This minimizes the Slack data accessible to your application, simplifies audits, and limits exposure if credentials are ever compromised.
