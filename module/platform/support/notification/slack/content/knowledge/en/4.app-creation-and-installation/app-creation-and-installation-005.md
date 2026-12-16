# Declaring OAuth Scopes Based on Actually Needed Features

## OAuth Scopes Determine What a Slack App Is Allowed to Do

An OAuth scope is a permission that a Slack app requests when installed into a workspace. Scopes indicate which groups of operations an application can perform, such as posting messages, reading channel lists, or uploading files. Slack grants permissions per installation and token type; adding a scope to the app configuration does not automatically grant that permission to already-issued tokens.

For a Java/Spring Slack notification system, the scope list should derive from the operations the application actually performs. A service that only sends alerts to preconfigured channels has different permission needs than a service that needs to search for channels, open DMs, read conversation history, or handle button interactions.

Three concepts must be distinguished:

- **Scope** is the OAuth permission requested and granted to a token.
- **Effective access** also depends on whether the app is installed in the workspace, which token is used, bot membership, and governance policies.
- **Slack app features** such as Incoming Webhooks, Event Subscriptions, or Interactivity must be enabled and configured accordingly. Adding a scope alone does not enable these features.

```mermaid
flowchart TD
    A[List operations the app needs] --> B[Select minimal scopes]
    B --> C[Slack admin reviews and installs app]
    C --> D[Slack issues token and approved permissions]
    D --> E[Java/Spring calls corresponding API method]
    E --> F{Valid scope and access?}
    F -->|Yes| G[Execute operation]
    F -->|No| H[Classify error and review permissions]
```

Scopes are typically declared in the **OAuth & Permissions** section of a Slack app, separated into Bot Token Scopes and User Token Scopes. For a bot that sends system-generated alerts, prefer a bot token. Request a user token only when a specific feature must act on behalf of a user and has organizational approval.

## Mapping Features to Scopes

The table below is a starting point for permission design. Final scopes must be cross-checked against the documentation of the exact Slack API method the application calls, because some methods have specific requirements depending on conversation type and token type.

| Feature to support | Commonly needed scope | When to request |
|---|---|---|
| Send messages via Web API (`chat.postMessage`) | `chat:write` (bot) | When the application posts messages with a bot token to conversations the bot has permission to join |
| Send via Incoming Webhooks | `incoming-webhook` | When the app needs to generate a webhook URL bound to a channel chosen during installation |
| Post to public channels the bot has not joined | `chat:write.public` along with `chat:write` | Only when a specific requirement cannot be solved by inviting the bot to the channel |
| List or discover public channels | `channels:read` | When the application genuinely needs to look up channels instead of using preconfigured channel IDs |
| Discover private channels | `groups:read` | When the application needs to list or inspect private channels the bot is allowed to access |
| Open a DM with a user | `im:write` and `chat:write` | When the application needs to open a direct conversation and post messages into it |
| Look up member information | `users:read` | When the application needs to call user lookup APIs by ID or read basic profiles |
| Look up member email | `users:read.email` | Only when a mandatory feature requires email addresses; this is more sensitive data and needs clear justification |
| Add reactions | `reactions:write` | When the application needs to attach emoji reactions to messages |
| Read reactions | `reactions:read` | When the application needs to read existing reactions |
| Upload files to Slack | `files:write` | When a business requirement genuinely needs file attachments |
| Read or download file contents | `files:read` | When the application needs to retrieve files from Slack |

The `channels:history`, `groups:history`, `im:history`, and `mpim:history` scopes should only be considered when the application needs to read message history for the corresponding conversation type. They are not default permissions for sending notifications. Likewise, scopes such as `app_mentions:read` or history scopes required for particular message events should only be added when the application registers Event Subscriptions and actually handles those events.

### Simple Notification Case

Suppose the application only sends alerts to two known channels: `#support-queue` and `#support-oncall`. The channel IDs are stored in deployment configuration, the bot is invited to both channels, and there is no need to search member lists.

With the Web API, the basic permission is typically `chat:write`. There is no need to add `channels:read` just to send to known channel IDs; nor is `users:read` needed if content does not require looking up user profiles. If using Incoming Webhooks for fixed channels, request `incoming-webhook` and enable Incoming Webhooks in the Slack app. Do not request both delivery mechanisms simultaneously if the system only uses one.

Conceptual scope configuration example:

```yaml
oauth_config:
  scopes:
    bot:
      - chat:write
```

This is only an illustrative scope declaration, not a complete Slack app manifest. If the application uses Incoming Webhooks, add `incoming-webhook` and enable the corresponding feature in the app configuration. Do not put tokens or webhook URLs into manifests stored in a repository.

## Choosing Permissions by Delivery Mechanism

### Incoming Webhooks

Incoming Webhooks fit notifications with a fixed destination or a preconfigured set of destinations. When Incoming Webhooks is enabled and the `incoming-webhook` scope is granted, the installation flow can return a webhook URL bound to the selected workspace and channel.

The webhook URL acts as a secret allowing messages to be posted to the bound destination. The application stores the URL in a secret manager and calls it when sending. Do not treat a webhook URL as a channel ID, do not put the URL into logs, and do not share it in tickets or public documentation.

Incoming Webhooks does not imply the bot token has the `chat:write` scope. The two delivery methods have different credentials and destination identification mechanisms. If the system only sends via webhook, do not request additional Web API bot scopes when no other API operations require them.

### Web API and Slack SDK

When the application needs dynamic channel selection, posting to threads, or additional Slack methods, the Web API is usually more suitable. With `chat.postMessage`, the bot token needs the `chat:write` scope and the bot must have permission to post in the target conversation.

Example of sending an alert using the Slack SDK for Java:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Ticket SUP-4821 requires attention")
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

In this example, `chat:write` is the permission associated with posting a message. `channelId` is provided from configuration or routing logic. If the bot has already been invited to the channel and the channel ID is known, the application does not need channel-listing permissions just to post.

If posting a reply in a thread is needed, the application also passes `thread_ts` alongside the channel when calling `chat.postMessage`. Thread replies still use the message-posting permission; there is no separate scope exclusively for threads. Similarly, using Block Kit in the payload does not create a need for a separate scope: permissions depend on the delivery method and enabled interactive operations.

### Sending DMs or Mentioning Users

If sending a DM is needed, the application usually must open a conversation via `conversations.open`, which requires `im:write`, and then send the message via `chat.postMessage` with `chat:write`. Workspace policies and the app's ability to interact with target users must be checked.

When mentioning a member in a message, Slack uses the user ID, such as `<@U012ABCDEF>`. If the system already has the user ID from a trusted event or configuration, there is no need to read the entire directory just to construct mention syntax. Add `users:read` only if profile lookup is genuinely required; add `users:read.email` only if a feature requires email and has been approved.

### Reading Events, History, and Interactivity

A system that only sends outbound alerts does not need permission to read message history. If the application expands to respond when mentioned, handle message events, or read history, list the specific events/API methods and choose the corresponding scopes. For example, bot mention events may require `app_mentions:read`; message events in channels or DMs may require the history scope corresponding to the conversation type.

Buttons and menus in Block Kit require enabling Interactivity and configuring a Request URL so Slack can send interaction payloads back to the backend. Displaying blocks does not require a separate scope merely because the payload includes buttons. If a button handler later posts a message, that posting action still requires the corresponding permission such as `chat:write`. If the handler reads or modifies data in another system, that system's permissions are managed separately.

## Why You Should Not Request Speculative Scopes

Every additional scope expands a token's action radius. If a token is leaked, misused, or the application has a bug, broader permissions can increase impact. Broad scopes also make it harder for Slack admins to evaluate installation requests and can lengthen the approval process.

Examples of commonly over-requested permissions:

- **`channels:read`** when channel IDs are already configured and the application only needs to send messages.
- **`users:read` or `users:read.email`** when the application already has the user IDs to mention and does not need directory lookups.
- **History scopes** when the application only emits one-way notifications and does not read conversation content.
- **`chat:write.public`** when the bot can simply be invited to public channels like a regular member.
- **`files:write`** when messages only need text or Block Kit without file uploads.

Do not add every scope that might be useful in the future. When a new feature arises, update the permission matrix, explain the need, and request additional approval at that time.

## Workflow for Declaring, Installing, and Changing Scopes

A controllable workflow consists of the following steps:

1. **List operations:** clearly state whether the application will send messages, open DMs, read events, look up members, or upload files. Describe the corresponding Slack API methods or features.
2. **Select the appropriate token:** use a bot token for automated application tasks; use a user token only if genuinely acting on behalf of a user.
3. **Look up each method's scopes:** cross-reference official Slack API documentation for the token type and conversation type to be used.
4. **Declare minimal scopes:** add permissions to Bot Token Scopes or User Token Scopes in OAuth & Permissions. Separately enable Incoming Webhooks, Event Subscriptions, or Interactivity if required by features.
5. **Install the app into the workspace:** execute the OAuth installation and have a Slack admin approve it if the workspace requires it. Use only the token issued for the right target workspace.
6. **Store credentials securely:** place the bot token and webhook URL in a secret manager or equivalent secure storage; do not commit them into source code, manifests, or sample configuration files.
7. **Verify after installation:** confirm the app is installed, the bot is present in target channels, and API methods work with the granted permissions.
8. **Review upon change:** if adding or changing scopes, re-run the authorize/reinstall flow as required by Slack and the workspace; update credentials used in the runtime environment in a controlled manner.

Adding a scope to the app configuration does not automatically update the permissions of an already-issued token. If you deploy code relying on an added scope while skipping re-authorization, the API may return `missing_scope`. Likewise, a token with the right scope can still be rejected if the app is not installed in the right workspace, the bot has not joined the channel, or an admin has revoked permissions.

## Diagnosing Permission Errors in the Application

Not every Slack delivery failure is a scope error. The sender must distinguish API responses and handle them by root cause:

| Symptom | Possible cause | What to check |
|---|---|---|
| `missing_scope` | Token was not granted the scope required by the method | Cross-check method and token type; verify scopes granted after the latest installation |
| `not_in_channel` | Bot is not a member of the channel | Verify channel ID and invite bot to channel if policy allows |
| `channel_not_found` | Wrong ID, non-existent conversation, or token lacks access | Check destination configuration, workspace, and access permissions |
| `invalid_auth` or `token_revoked` | Wrong, expired, or revoked token | Check secret and installation status; follow valid credential issuance workflow |
| HTTP 429 | Exceeded method rate limit | Honor `Retry-After`, queue, and retry with limits |

Do not retry `missing_scope`, `not_in_channel`, or `invalid_auth` indefinitely; they require configuration, installation, or permission changes. For HTTP 429, honor the wait duration returned by Slack. Do not log access tokens, webhook URLs, or full sensitive payloads during diagnosis.

## Testing the Permission Matrix

Before releasing, test both allowed and denied cases in a test workspace. A small matrix helps catch excessive or missing scopes:

| Scenario | Expected result |
|---|---|
| Send text to a channel the bot has joined with `chat:write` | Slack accepts the message |
| Send to a channel the bot has not joined | Rejected; application records a channel permission error and does not retry continuously |
| Send using a properly configured webhook | Message appears in the channel bound to the webhook |
| Call channel-listing feature without read scope | API rejects; application does not automatically request broader permissions |
| Add new scope without authorizing/reinstalling | Old token still lacks new permission and may return `missing_scope` |
| Send too fast | Sender handles 429 per `Retry-After` and caps retries |
| Post Block Kit message using granted send method | Content renders; buttons only work when Interactivity is configured |

A good test must prove that each feature works only with the declared permissions and that the application handles missing or revoked permissions clearly. When adding features, update the matrix alongside source code and app configuration changes.

## Minimal Design Example

For a service that only sends ticket alerts to configured channels, the initial design can be simple:

- Choose the Web API with a bot token and `chat:write`.
- Configure channel IDs in the deployment environment and invite the bot to the channels.
- Use `chat.postMessage` to send text or Block Kit; use `thread_ts` when appending updates to a known thread.
- Do not request `channels:read`, `users:read`, history scopes, or `files:write` if there is no corresponding feature.
- If the requirement is solely posting to a fixed channel and no Web API features are needed, consider Incoming Webhooks with `incoming-webhook`.

Later, when sending DMs, reading mentions, or uploading reports to Slack becomes necessary, the development team adds the exact scopes for the new operations, evaluates data impact, requests approval, and re-authorizes the app. This keeps the Slack app's permissions tied to the application's actual responsibilities while helping Slack admins understand why each permission is requested.
