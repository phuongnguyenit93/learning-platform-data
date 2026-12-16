# Preparing a Workspace and Channels for the Development Environment

Before creating a Slack app or configuring Incoming Webhooks, prepare a workspace and dedicated channels for developing and testing notifications. The goal is to have a safe place to send test messages, know clearly who will see the messages, and ensure notifications from a developer's machine do not mistakenly go to a production operations channel.

For a Java/Spring application, the workspace and channels are part of the environment configuration. If prepared properly from the start, the team can verify the delivery flow, access permissions, and routing without disturbing on-call operators or exposing real data.

## 1. Distinguishing Between a Workspace, a Slack App, and a Channel

These three concepts serve different roles:

- **Workspace** is the Slack workspace of an organization or team. Members, governance policies, and installed apps belong to the workspace scope.
- **Slack app** is an integration application created in the Slack API. An app can declare Incoming Webhooks, a bot user, OAuth scopes, and features such as interactivity.
- **Channel** is the place where members communicate and receive notifications in a workspace. A channel can be public to workspace members or private based on an invited member list.

A Slack app is installed into a workspace and can be granted access to appropriate channels. An Incoming Webhook is configured for a specific destination channel. With the Web API, the application typically passes the channel ID in each API call.

~~~mermaid
flowchart TB
    W["Development Workspace"]
    W --> A["Dev Slack App"]
    W --> C1["#dev-notification-test"]
    W --> C2["#dev-platform-alerts"]
    A --> H["Incoming Webhook bound to channel"]
    A --> B["Bot token and OAuth scopes"]
    H --> C1
    B --> C2
~~~

Do not treat a workspace name or channel name as authentication information. Tokens and webhook URLs are private application secrets; a channel ID is a destination identifier configured for the sender.

## 2. Choosing a Development Workspace

### Prefer a Sandbox Workspace

It is best to use a sandbox workspace or a test workspace approved by the organization. A separate workspace isolates members, apps, channels, and test notifications from daily operations.

If the organization does not allow creating a new workspace, ask the workspace owner or Slack admin about an approved development workspace. Do not install an app into a production workspace on your own without knowing the governance policies, app creation permissions, and approval process.

If sharing a workspace with production is unavoidable, create separate dev channels, use a dedicated dev Slack app and credentials, and restrict channel membership to the development team. This reduces the risk of misdirected messages, though risk still remains because the channels reside in the same workspace.

### Separating by Environment

Each environment should have its own destination and credentials. For example:

| Environment | Workspace | Slack app / credential | Suggested channel |
|---|---|---|---|
| Local | Sandbox workspace | Dev app and webhook/token | **#dev-notification-test** |
| Development | Sandbox or dev workspace | Development credential | **#dev-platform-alerts** |
| Staging | Approved test workspace | Staging credential | **#staging-platform-alerts** |
| Production | Production workspace | Production credential managed by authorized personnel | **#platform-alerts** |

The names in the table are illustrative conventions only. What matters is that local or development applications must not use production webhook URLs or bot tokens. Nor should a single channel be shared for test alerts and production alerts, because recipients will find it hard to distinguish the reliability of the information.

### Confirming Administrative Permissions

Before creating an app, confirm the following with the workspace owner or Slack admin:

- Are you allowed to create a Slack app in this workspace?
- Who has permission to install apps and approve OAuth scopes?
- Does the workspace have policies restricting Incoming Webhooks, bot users, or third-party apps?
- Which channels are allowed to receive test notifications?
- Who is responsible for revoking the app or credentials when testing ends?

Permissions to create apps, install apps, and grant scopes may be controlled by different administrative roles. If an action is blocked by workspace policy, document the request and ask an admin to perform or approve it according to the organization's process.

## 3. Designing Channels for Development Notifications

There is no need to create one channel for every message type right from the start. Begin with a general testing channel and add channels per responsible team when an actual need arises.

A small structure might include:

| Channel | Purpose | Who should join |
|---|---|---|
| **#dev-notification-test** | Send test messages, verify payloads, and validate webhooks | Integration developers and testers |
| **#dev-platform-alerts** | Receive alerts from development services | Platform development team |
| **#dev-support-alerts** | Test support-related notifications | Support feature development team |

For a small team, **#dev-notification-test** alone may be enough. Split channels when message volume grows, access permissions differ, or teams need independent monitoring. Too many low-readership channels will fragment information.

### Naming Conventions

Choose a convention that is recognizable, consistent, and searchable. For example:

- Use environment prefixes such as **dev-**, **staging-**, or **prod-**.
- Use the suffix to describe the team or purpose, such as **platform-alerts**, **support-alerts**, or **notification-test**.
- Keep names short and readable; avoid stuffing personal names or sensitive information into channel names.
- Do not use a generic name like **#alerts** across multiple environments if members could confuse them.

### Choosing Public or Private

Public channels are visible to workspace members and are suitable when the development team needs shared visibility of notifications. Private channels are visible only to invited members; they are suitable when content or access needs to be restricted.

Decide based on who needs to receive notifications and the sensitivity of the content. A private channel does not replace protecting tokens, webhook URLs, or sensitive data in messages. Do not put secret information into Slack simply because a channel is private.

If a bot uses the Web API to post to a private channel, invite the bot to that channel. For public channels, the bot should also be added to the channel so access is explicit; only consider a scope that allows posting to public channels without joining if the architecture genuinely requires it and an admin has approved it.

## 4. Creating Channels and Stating Their Purpose

In Slack, create a channel from the Channels section or the workspace's channel creation feature. Menu names and locations may vary depending on the UI version and account permissions.

After creating the channel:

1. Choose public or private according to the recipient group.
2. Add the members responsible for checking notifications.
3. Set a channel description stating the purpose and types of messages sent.
4. Set a short topic, such as the environment, owning team, and a link to testing guidelines.
5. Pin instructions or conventions for identifying test messages if the team needs to reference them regularly.

Example description for a test channel:

> Slack integration test channel for Java/Spring applications. Send mock data only; do not use for on-call operations or production communication.

Example topic:

> DEV · Owner: Platform team · Test messages only

The description should clearly state which environment the channel is for, which team owns it, and what recipients should do when they see a message. When the channel's purpose changes, update the description and topic so newcomers do not misunderstand.

## 5. Recording the Channel ID

Slack displays channel names to users, but the Web API requires a channel ID to send messages. Record the channel ID after creating the channel and put it into the corresponding environment's configuration.

You can get the channel ID from the channel details section or from the channel link provided by Slack. When using the link, the channel ID is the channel identifier segment in the URL. Slack's interface can change, so verify the ID against the right workspace and right channel before configuring the application.

Do not use a channel name instead of an ID in **chat.postMessage** calls. Names can be changed; the ID is a more stable value for routing configuration. Do not guess the ID from the channel name.

Maintain a controlled configuration table:

| Configuration key in application | Value | Notes |
|---|---|---|
| **SLACK_DEV_CHANNEL_ID** | Verified dev channel ID | Used with Web API |
| **SLACK_STAGING_CHANNEL_ID** | Verified staging channel ID | Present only in staging configuration |
| **SLACK_DEV_WEBHOOK_URL** | Dev webhook secret | Webhook bound to the dev channel |

Actual values must be retrieved from the team's workspace. Do not write real tokens or webhook URLs into documentation, source code, or committed configuration files. You may document environment variable names and instructions for retrieving secrets; secret values must be managed by a secret manager or the organization's secure configuration system.

## 6. Preparing Channels for Incoming Webhooks and Web API

### When Using Incoming Webhooks

An Incoming Webhook is suitable when the application posts to a fixed channel. When configuring the webhook in the Slack app, select the right workspace and prepared development channel. Slack generates a webhook URL bound to that destination.

Because a webhook URL is bound to a channel, changing channels usually means configuring an additional webhook for the new channel and updating the corresponding secret. Do not use a dev webhook URL in staging or production. If there are multiple environments, name secrets clearly by environment and restrict secret read permissions.

After creating the webhook, send a clearly labeled message such as **[DEV TEST]** to confirm the message appears in the expected channel. If the message goes to the wrong place, stop testing and re-verify the workspace, selected channel, and loaded secret.

### When Using the Slack Web API

With the Web API, the application sends the channel ID in the request. The Slack app must be installed into the workspace, and the bot needs the appropriate OAuth scope, typically **chat:write**, to send messages. Invite the bot to the destination channel, especially for private channels. Request additional scopes only when a specific feature requires them and has been approved.

When using multiple channels, map internal destination keys to verified IDs, for example:

~~~yaml
notifications:
  slack:
    destinations:
      dev-platform: ${SLACK_DEV_CHANNEL_ID}
      dev-support: ${SLACK_DEV_SUPPORT_CHANNEL_ID}
~~~

The example above only illustrates how to structure configuration. Environment variables must be declared in the runtime environment; do not put dummy IDs or secrets into source code. In the application, accept only defined destination keys rather than allowing external requests to pass arbitrary channels.

### Using Separate Apps and Credentials

For a development workflow with multiple environments, it is advisable to create separate Slack apps or separate installations/credentials for development and production according to organizational policy. This allows revoking test credentials without affecting production notification routes and helps admins review permissions per environment.

If the organization manages apps centrally, follow the app distribution and installation process defined by admins. Do not create duplicate apps or grant broader scopes on your own just to bypass workspace restrictions.

## 7. Configuring the Spring Application by Environment

The application should read Slack configuration from a profile or environment variables. Enable sending notifications locally only after the test channel and dev credentials have been prepared.

Example configuration for a webhook:

~~~yaml
# application-dev.yml
notifications:
  slack:
    enabled: ${SLACK_NOTIFICATIONS_ENABLED:false}
    webhook-url: ${SLACK_DEV_WEBHOOK_URL:}
~~~

Example configuration for the Web API:

~~~yaml
# application-dev.yml
notifications:
  slack:
    enabled: ${SLACK_NOTIFICATIONS_ENABLED:false}
    bot-token: ${SLACK_DEV_BOT_TOKEN:}
    channel-id: ${SLACK_DEV_CHANNEL_ID:}
~~~

These are two configuration options depending on the delivery method; there is no need to declare both a webhook URL and a bot token if the application only uses one method. Disabling notifications by default prevents local setups from accidentally sending messages when unconfigured. When enabling, verify that the secret and channel ID belong to the right environment.

Do not store real values of **SLACK_DEV_WEBHOOK_URL** or **SLACK_DEV_BOT_TOKEN** in Git. Profile files should only contain variable names and safe default values. On developer machines, use a secret manager, uncommitted local environment variables, or the secret provisioning mechanism defined by the team.

Name destinations after their business purpose, such as **dev-platform**, instead of scattering channel IDs directly across multiple services. This makes it possible to change channels without modifying business code.

## 8. Checks Before Sending the First Message

Before connecting the application, confirm the following conditions:

1. The workspace is approved for testing and is not the production workspace.
2. The channel exists in the right workspace, has the right public/private setting, and has the right members.
3. The description or topic clearly states the channel's purpose and environment.
4. The channel ID has been copied and cross-checked against the intended channel.
5. The Slack app has been created or installed following the workspace's process.
6. The webhook URL or bot token belongs to the dev environment and is stored as a secret.
7. If using the Web API, the bot has the required scopes and has joined the destination channel.
8. The Spring configuration uses the dev profile and notifications are enabled intentionally.

The first message should use mock data and have a clearly identifiable prefix, for example:

~~~text
[DEV TEST] Slack notification connection check
Service: support-notification
Environment: development
Event: test-001
~~~

Verify that the message appears in the right channel, that the content is not truncated or garbled, and that there are no unexpected duplicates. If the check fails, verify in order: the workspace, destination channel, credentials, bot permissions, and Slack's response. Do not switch to testing with production data to troubleshoot.

## 9. Managing Channels After Setup

Development channels still need owners and usage rules. Designate a team or person responsible for cleaning up channels, reviewing members, and updating guidelines when environments change.

When a testing phase concludes:

- Disable automatic sending configuration if it is no longer used.
- Revoke temporary webhooks or credentials that are no longer needed.
- Delete or archive the channel according to the workspace's retention policy.
- Update the destination mapping table if the channel is replaced.
- Recheck local and development profiles so they no longer point to retired channels.

Do not reuse a webhook URL or bot token that has been widely shared. If credential exposure is suspected, revoke or rotate it following governance procedures and update secrets in the relevant environments.

## 10. Workspace and Channel Preparation Checklist

- [ ] Selected an approved sandbox or dev workspace.
- [ ] Confirmed permissions to create and install a Slack app with the workspace admin.
- [ ] Identified the test channel and responsible team.
- [ ] Channel name, description, and topic clearly state the environment and purpose.
- [ ] Selected public/private according to access needs.
- [ ] Recorded the exact channel ID from the workspace.
- [ ] Separated dev webhook URLs or bot tokens from staging and production.
- [ ] If using the Web API, the bot has the minimal scope and has joined the destination channel.
- [ ] Spring dev profile disables sending by default if unconfigured.
- [ ] Sent a test message with mock data and confirmed the right destination.

Once the workspace, channels, and dev credentials are ready, the team can move on to creating the Slack app, enabling Incoming Webhooks, or configuring the bot/Web API on a controlled destination.
