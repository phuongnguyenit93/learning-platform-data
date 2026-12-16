# Distinguishing app configuration, installation permissions, and conversation permissions

## 1. Why separate these three layers of configuration and permissions?

When a Java/Spring application sends notifications to Slack, having a bot token or Incoming Webhook URL does not guarantee a message will reach the intended channel. Slack integration depends on several distinct decision layers: which features are declared on the Slack app, which workspace installed and granted permissions to the app, and whether the bot is permitted to join or post into the target conversation.

These three layers are often confused because they all appear while setting up a Slack app. Yet they answer different questions:

1. **Slack app configuration:** which features, endpoints, token types, and OAuth scopes are declared on the app?
2. **Workspace installation permissions:** has the workspace or organization approved installing the app and granted which scopes for that installation?
3. **Conversation permissions:** can the bot access a specific channel and post content there under the channel's policies?

Beyond the three layers on the Slack side, the Java/Spring application also maintains its own runtime configuration storing tokens, webhook URLs, channel IDs, and routing rules. That runtime configuration enables the application to use granted details; it does not create new permissions in Slack by itself.

The scope of the `SUPPORT_NOTIFICATION_SLACK` module is building a Slack notification system for Java/Spring applications using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit. Properly separating these layers enables accurate routing to channels or threads, protects credentials, handles delivery errors, and makes both configuration and access permissions testable.

## 2. Overall map

The setup and notification delivery flow can be visualized as follows:

```mermaid
flowchart TD
    A[Slack app configuration] --> B[Workspace installation and OAuth grant]
    B --> C[Bot token or Incoming Webhook URL]
    C --> D[Spring runtime configuration]
    D --> E[Choose destination channel or thread]
    E --> F{Conversation access allowed?}
    F -->|Yes| G[Send message]
    F -->|No| H[Fix membership or channel policy]
    H --> F
```

App configuration defines the capabilities and permissions the app requests. Installation records workspace approval and generates corresponding credentials. When sending, Slack still checks the destination and permissions within the conversation. If any layer is unsatisfied, requests can fail even when the remaining layers are configured properly.

| Layer | Question to answer | Example |
| --- | --- | --- |
| Slack app configuration | What is the app designed to do and which scopes does it need? | Enable Incoming Webhooks, declare bot user, add `chat:write` scope. |
| Workspace installation | Has the workspace installed the app and approved the scopes? | An admin or authorized installer approves OAuth; a bot token is issued. |
| Conversation permissions | Does the bot have permission to post to the specific channel? | Bot is invited to a private channel or channel policies permit posting. |
| Java/Spring configuration | Which credentials and destinations is the app using? | Secret `SLACK_BOT_TOKEN`, channel ID, and `recipientKey` mapping. |

## 3. Slack app configuration

### 3.1. App configuration describes capabilities, not granted permissions

A Slack app is managed in the Slack API app configuration portal. Here, developers declare the components the app can use, such as a bot user, Incoming Webhooks, OAuth & Permissions, Event Subscriptions, Interactivity, and the app manifest.

For a notification-only app, focus typically falls on:

- **Bot user:** the bot identity representing the app when posting via a bot token.
- **OAuth & Permissions:** the list of bot token scopes or user token scopes requested by the app.
- **Incoming Webhooks:** enable this feature if choosing webhook-based delivery.
- **App manifest:** describes app configuration in a portable format manageable across environments.
- **Event Subscriptions or Interactivity:** enable only when the app needs to receive Slack events or handle interactive actions like buttons, menus, or shortcuts.

A send-only application does not need Event Subscriptions or Interactivity enabled simply because it uses Block Kit. Block Kit formats outbound content; interactivity features are only needed when the app must receive and handle user actions. Declare only the endpoints and scopes required by actual functionality.

### 3.2. OAuth scopes define allowed API action groups

Scopes are permissions requested by the app when a workspace installs or re-authorizes it. For notification bots, `chat:write` is typically the foundational permission for posting messages through the appropriate Web API method. When using Incoming Webhooks, enable the Incoming Webhooks feature and grant `incoming-webhook` during installation so Slack generates a webhook for the chosen channel.

Other scopes are only required for corresponding capabilities. For instance, an app reading channel lists needs the relevant channel-read scope; an app receiving events needs Event Subscriptions configured with event-appropriate scopes. Avoid adding broad read, write, or admin scopes just for convenience on a notification feature.

Bot token scopes and user token scopes have different meanings. A bot token represents the app's bot; a user token represents an authorizing user. For automated server-side notification systems, a bot token is usually better suited because its lifecycle and posting behavior do not depend on an employee's personal account. Use user tokens only when product requirements genuinely require acting on a user's behalf and the permission model has been thoroughly evaluated.

Scopes answer the question "which groups of actions can the app call?". They do not automatically place the bot into every channel, bypass workspace governance policies, or grant read access to all workspace content.

### 3.3. Webhook configuration differs from Web API configuration

Incoming Webhooks are an integration option for posting messages to the destination linked with the webhook. After enabling Incoming Webhooks and completing the installation/authorization flow, the configurator selects a target channel and Slack provides a webhook URL. That URL is a credential capable of posting messages, so it must be kept secret.

A webhook is bound to the channel chosen during setup. With standard Slack app Incoming Webhooks, the app cannot arbitrarily switch target channels by changing a channel name inside the payload. If you need dynamic routing across multiple channels, thread replies, or other API operations, consider the Web API with a bot token and channel ID.

The Slack Web API follows a request model targeting specific methods, such as `chat.postMessage`. The application sends the bot token in authentication, supplies the channel ID, and provides message content. When replying in a thread, the request includes the root message's `thread_ts`. The Slack SDK for Java is a helper library for calling the Web API; the SDK does not grant scopes or bypass Slack permission checks.

## 4. Workspace installation permissions

### 4.1. Installation is where the workspace approves the app

After configuring the Slack app, it must be installed into a workspace or distributed under organization policy. During OAuth installation, Slack displays the app's identity and requested permissions. An authorized installer or administrator approves according to workspace policy.

Upon successful installation, Slack creates or updates credentials tied to the workspace and granted scopes. For a bot token, the value typically carries an `xoxb-` prefix; an Incoming Webhook URL is a separate secret URL. Installing into another workspace produces a separate set of credentials. Therefore, do not assume a single token is shared across all workspaces or all customers.

In organizations with strict governance, developers may not be allowed to install apps themselves. The process may require admin review, scope approval, listing in an internal app catalog, or re-approval when permissions change. This is a workspace- or organization-level decision and cannot be fixed by adding an environment variable in the Java app.

### 4.2. Scope changes usually require re-authorization

Adding scopes in the Slack app configuration portal only updates what permissions the app intends to request. The workspace must approve the new permissions before the token receives those scopes. In standard workflows, after adding or modifying OAuth scopes, you must reinstall or complete the OAuth flow again to update the grant.

This explains a frequent issue: the codebase calls a new API and the app configuration already lists the corresponding scope, yet the API still returns a missing-scope error. The cause may be that the workspace is still using a token issued before the new scope was approved. Check the actual grant of the installation, then perform the re-authorization flow per governance policy.

When an app is uninstalled, a token is revoked, or a secret is rotated, a running application can lose the ability to send. Deployment processes must update secrets in configuration management, safely restart or reload the component holding credentials, and run a test send to a test channel.

### 4.3. Tokens and webhooks belong to an installation

Bot tokens and webhook URLs are credentials, not public configuration. They must be stored in a secret manager or the deployment platform's secret management mechanism. Never write them into source code, committed YAML files, logs, exceptions, screenshots, or documentation.

Applications should clearly separate credentials by environment and workspace. For example, staging uses its own bot token and test channels; production uses admin-approved credentials and agreed operational channels. Never reuse production webhooks in automated testing.

## 5. Permissions in channels and threads

### 5.1. Having a scope does not mean the bot has joined a channel

After installing the app, a bot may hold `chat:write` yet still fail to post to a specific channel. In typical deployments, the bot must be invited to the target channel to post messages. This is especially critical for private channels: the bot must be added to the channel, and only authorized members can access its content.

For public channels, Slack offers the `chat:write.public` scope for cases where a bot needs to post to public channels without joining them. This is a broader permission and should be used only when clearly required, approved by an administrator, and compliant with workspace policy. The simpler, more controllable approach is inviting the bot to the specific channels the application needs to message.

Some workspaces also enforce governance rules or restrictions on apps joining, posting, or accessing channels. Thus, even when a token holds matching scopes, workspace policies and channel state can still cause requests to be rejected.

### 5.2. Channel ID, channel name, and access rights

Channel names help humans understand purpose, while applications should persist channel IDs as technical identifiers when calling the Web API. Channel names can change; IDs keep configuration mappings stable within a workspace. In multi-workspace deployments, mappings must be tied to the matching workspace and credential.

For example, routing configuration can map an application `recipientKey` to a channel ID:

| `recipientKey` | Configured destination | Purpose |
| --- | --- | --- |
| `platform-operations` | Platform operations team channel ID | Service health alerts and infrastructure incidents. |
| `report-operations` | Report processing team channel ID | Report export or sync job outcomes. |
| `business-alerts` | Business team channel ID | Events requiring business team intake. |

Channel ID values in the table are environment configuration and should not be hardcoded into business logic. Before promoting mappings to production, verify that the bot has been added to each corresponding channel and channel policies permit posting.

### 5.3. Threads are part of the parent conversation

A thread is not a separate channel. A thread is attached to a root message inside a channel and is identified by the root message's timestamp (`ts`). When posting a reply, the application supplies the channel ID along with the corresponding `thread_ts`. The bot must have access to the channel containing the root message; knowing the timestamp does not grant access on its own.

If the application needs to update a task across multiple runs or multiple instances, persist the relationship between a business key like `task-EXP-8241` and the channel ID plus root message timestamp. When no thread mapping is found, the application needs a clear policy: start a new message, raise a configuration error, or enqueue the request for handling. Never pick an arbitrary thread at random.

## 6. Java/Spring configuration consuming granted permissions

On the application side, a dedicated configuration layer loads credentials and destinations. The example below illustrates using environment variables; actual values must be supplied from a secret manager or deployment environment.

```yaml
slack:
  mode: ${SLACK_MODE:web-api}
  bot-token: ${SLACK_BOT_TOKEN:}
  webhook-url: ${SLACK_WEBHOOK_URL:}
  destinations:
    platform-operations: ${SLACK_CHANNEL_PLATFORM_OPS:}
    report-operations: ${SLACK_CHANNEL_REPORT_OPS:}
```

In a Spring application, bind these properties with `@ConfigurationProperties` and validate configuration on startup. For example:

```java
@ConfigurationProperties(prefix = "slack")
public record SlackProperties(
    String mode,
    String botToken,
    String webhookUrl,
    Map<String, String> destinations
) {}
```

The configuration layer should validate based on delivery mode. If `mode` is `web-api`, a bot token and required channel mappings must exist. If `mode` is `webhook`, a valid webhook URL must exist. Never log the entire configuration object because it may contain secrets. When a channel ID is missing, the application should raise a configuration error naming the `recipientKey` so operators can fix the exact mapping.

When calling the Web API, the adapter uses the workspace-issued bot token and routed channel ID. Illustrative Java pseudocode:

```java
public SendResult send(SlackDestination destination, SlackMessage message) {
    ChatPostMessageResponse response = slack.methods(token)
        .chatPostMessage(request -> request
            .channel(destination.channelId())
            .text(message.fallbackText())
            .blocks(message.blocks())
            .threadTs(destination.threadTs())
        );

    if (!response.isOk()) {
        return SendResult.failed(response.getError());
    }
    return SendResult.sent(response.getTs());
}
```

This outlines the API call flow; production code must handle missing thread timestamps, network errors, rate limits, failed responses, and exact types for the Slack SDK version in use. Using the Slack SDK does not alter OAuth scope or conversation permission requirements.

With Incoming Webhooks, the adapter posts JSON to the configured webhook URL. Because a webhook URL is already bound to the channel chosen during installation, application-side routing must pick the corresponding webhook if the system targets multiple webhook destinations. Never log this URL or return it to clients.

## 7. Common errors when the three permission layers mismatch

| Symptom | Layer to check first | Resolution |
| --- | --- | --- |
| `invalid_auth` or invalid token | Workspace installation and runtime secret | Verify token belongs to the right workspace, installation state, loaded secret, and whether token was revoked/rotated. |
| `missing_scope` | Slack app configuration and OAuth grant | Confirm the scope is declared, approved by the workspace, and the active token was re-issued. |
| `not_in_channel` | Conversation permissions | Invite the bot to the target channel or evaluate `chat:write.public` for public channels if truly needed. |
| Channel not found or inaccessible | Destination mapping and conversation permissions | Verify the channel ID belongs to the right workspace, still exists, and the bot has access. |
| Works in test channel but fails in production channel | Conversation permissions or workspace policy | Compare bot membership, channel type, governance policies, and mappings between environments. |
| Webhook errors or posts to wrong channel | Incoming Webhooks config and runtime secret | Verify which channel and workspace the webhook was created for and whether the app uses the right URL. |
| API error when posting to thread | Conversation permissions and thread data | Check channel ID, `thread_ts` timestamp, parent message, and bot permissions in the channel. |

Never respond to every error by adding every possible scope. Read the error code, identify the missing layer, and adjust only the minimum permissions required. Expanding scopes unnecessarily widens access and may lead administrators to reject installation.

## 8. Step-by-step setup workflow

A repeatable workflow across staging and production should follow this sequence:

1. **Define the delivery flow:** choose Incoming Webhooks for fixed destinations or the Web API/Slack SDK when dynamic routing, threads, or API operations are required.
2. **Configure the Slack app:** create a bot user if needed, enable Incoming Webhooks if used, declare minimal scopes, and configure Event Subscriptions/Interactivity only when receiving events or handling interactions.
3. **Install into the workspace:** complete OAuth installation, obtain admin approval if required by policy, and verify the actual granted scopes.
4. **Grant conversation permissions:** invite the bot into each target channel; verify channel type, membership, and posting policies.
5. **Store credentials:** save bot tokens or webhook URLs in an environment-specific secret manager; never store them in the repository.
6. **Configure the Spring application:** load credentials, channel IDs, `recipientKey` mappings, and delivery mode; validate configuration at startup.
7. **Test incrementally:** send a test message to a test channel, then test threads, Block Kit, multi-channel routing, and missing-permission scenarios.
8. **Deploy to production:** confirm the right workspace, channel, secret, and app administrator owner; monitor delivery outcomes post-release.

Following this order helps pinpoint issues at the proper layer. For instance, if a token lacks a scope, inviting the bot to a channel will not resolve `missing_scope`; if the bot is not a member of a private channel, adding `chat:write` does not automatically grant access to that channel.

## 9. Testing permissions without exposing secrets

Tests should verify each layer independently:

- **Slack app configuration:** verify declared features and scopes match actual functionality; avoid requesting unused permissions.
- **Workspace installation:** confirm the app is installed in the expected workspace and the corresponding token holds the required scopes.
- **Conversation permissions:** verify the bot belongs to the right channels; test posting to a test channel and a known thread.
- **Runtime configuration:** verify the application loads the right secrets and mappings for the current environment without printing secret values to logs.
- **Failure testing:** simulate invalid tokens, missing scopes, inaccessible channels, invalid webhooks, and wrong thread timestamps.

In unit tests, mock the Slack adapter to verify the router selects the right destination and the renderer builds the right message. In integration tests, use a test workspace or test channel with separate credentials. Never use production tokens in test logs, CI records, or snapshot files. When verifying credential presence, log only configured status or a masked identifier—never full tokens or webhook URLs.

A routing test should cover at least two cases: a `report-operations` event routes to the configured report channel, and an unmapped event is rejected with a clear configuration error. A permission test should prove the bot can post to a test channel where it is a member, while the application handles inaccessible target channels gracefully.

## 10. Practical example: one bot alerting two channels

Suppose a Spring application has two notification types: background service errors go to an operations channel and report export results go to a reporting channel. The development team creates a Slack app with a bot user and the required posting scope. An admin installs the app into the production workspace and approves the permissions. Next, the bot is invited to both channels.

The application stores the bot token in a secret manager and configures two channel IDs as separate runtime values. When a service error event occurs, the router picks `platform-operations`; when a report export finishes, the router picks `report-operations`. The Slack Web API receives the respective channel ID and message content. If one channel has not invited the bot yet, only notifications routed to that channel fail; notifications to the other channel continue working.

If the team wants to change the reporting channel, an administrator updates the channel ID mapping and verifies bot permissions in the new channel. No new scopes are needed if the operation remains message delivery using existing permissions. Only if the team later adds channel history reading will they evaluate the corresponding read scope, update the Slack app configuration, and complete re-authorization.

This example shows how scopes, installation, and membership satisfy three distinct conditions. Scopes allow calling the send operation; installation grants those permissions to the app in the workspace; membership and conversation policies govern whether the bot can post to a specific destination.

## 11. Design principles to remember

Slack app configuration describes the features and scopes the app requests. Workspace installation is where the organization approves and actually grants permissions, producing tokens or webhooks for that installation. Channel permissions determine whether the bot can access and post into a specific conversation. Java/Spring configuration merely loads and uses the granted credentials, channel IDs, and routing rules.

When troubleshooting errors, identify which layer caused the failure before changing settings. Check scopes and OAuth grants for API permission errors; check membership and channel policies when the bot cannot post to a conversation; check secrets and workspaces when tokens or webhooks are invalid. Keeping scopes minimal, managing credentials as secrets, and testing on dedicated channels ensure the Slack system delivers alerts reliably to the right recipients and operates safely.
