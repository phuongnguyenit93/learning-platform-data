# Creating a Slack App via Direct Configuration or App Manifest

For a Java/Spring application to send notifications via Slack, you first need to create a **Slack app**, configure the bot identity, and grant the right permissions for the intended delivery method. A Slack app is the unit that holds integration settings; a bot user is the identity representing the app in the workspace; and a bot token and an Incoming Webhook URL are two separate credential types created or issued during installation.

There are two common ways to configure an app:

- **Direct configuration in the Slack API Dashboard**: configure each feature in the UI. This is easy to inspect visually and works well when creating a test app or a simple app.
- **App Manifest**: describe the app configuration in YAML or JSON. This is suitable when you need to store configuration in Git, review changes, and recreate the app consistently across environments.

Whichever approach you choose, the app still needs to be installed into a workspace and granted permissions. Creating the configuration does not automatically generate a bot token that can be used in a Java application.

## 1. Preparation Before Creating an App

Before opening the Slack API Dashboard, identify the workspace that will receive notifications and the environment using the app. The creator must have permission to create or install apps under workspace policy. Some enterprise workspaces require an administrator to approve the app or changes to OAuth scopes.

Clarify messaging requirements from the start:

| Requirement | Required configuration |
|---|---|
| Send automated notifications as a bot | Bot user and bot token |
| Send messages via Web API `chat.postMessage` | Bot token with `chat:write` scope |
| Send one-way messages to a selected channel | Incoming Webhooks enabled and webhook URL for that channel |
| Send to multiple channels or channels chosen by configuration | Web API with bot token; bot needs access to each channel |
| Send notifications into a thread | Web API or Incoming Webhook with parent message timestamp as supported by the endpoint |
| Receive events or handle interactions from Slack | Event Subscriptions or Interactivity and an appropriate request-handling endpoint |

A single app can enable both Incoming Webhooks and the Web API. However, merely enabling a feature does not mean the app has full permissions or has been installed into a workspace.

It is good practice to create a separate test app for the development environment. For real deployments, you can use a dedicated app for production to isolate tokens, channels, and access permissions. Separating environments helps prevent accidentally sending test notifications to operational channels.

## 2. Creating an App via Direct Configuration

### 2.1. Creating a New Slack App

1. Open the Slack API Dashboard at https://api.slack.com/apps.
2. Select **Create New App**.
3. Select **From scratch**.
4. Enter a recognizable app name, for example **Spring Support Notifier**.
5. Select the workspace used for developing or installing the app.
6. Confirm app creation.

The app name is the integration name displayed in Slack. Choose a name that reflects its purpose, such as **Production Alerts** or **Support Notifications**, so recipients recognize the notification source.

Selecting a workspace during app creation determines the initial development workspace. The app can be distributed or installed in other workspaces depending on distribution settings and organizational policy. Do not assume an app created in a test workspace is automatically installed in the production workspace.

### 2.2. Configuring the Bot User

In the app configuration, open the **App Home** section or the bot user settings section corresponding to Slack's current UI. Enable or configure the bot user and set an easily recognizable display name.

For example:

- App name: **Spring Support Notifier**
- Bot display name: **Support Notifier**
- Purpose: send automated support alerts and notifications

The bot user is the sending identity when using a bot token. The app creator, the app installer, and the bot user are different roles. The installer grants permissions to the app; the bot user is the principal that the Java application uses when calling the Web API with a bot token.

The name and avatar should reflect the notification source. Avoid naming the bot after an employee so recipients do not mistake automated alerts for messages sent by that individual.

### 2.3. Enabling Incoming Webhooks if Needed

If the system needs to send via webhook:

1. On the app page, open **Incoming Webhooks**.
2. Toggle **Activate Incoming Webhooks** on.
3. Save changes.
4. Install the app into the workspace if it is not already installed.
5. Select **Add New Webhook to Workspace**.
6. Choose the destination channel and confirm access permissions.
7. Copy the webhook URL issued by Slack.

Each webhook is bound to the app and the selected channel. A webhook URL is a secret credential with permission to post messages to the configured destination. Do not put this URL into Git, source code, logs, screenshots, or public tickets.

A webhook URL differs from a bot token:

- A webhook URL is used as the HTTP POST target for Incoming Webhooks.
- A bot token is used to authenticate Web API methods such as `chat.postMessage`.
- Do not pass a webhook URL into the Slack SDK as if it were a bot token.
- Do not use a bot token in place of a webhook URL in an Incoming Webhooks request.

If routing to multiple channels based on business data is required, the Web API is usually more suitable. With webhooks, you can create webhooks for selected channels and store them under separate configuration names, but the application must manage each corresponding URL.

### 2.4. Granting OAuth Bot Scopes

Open **OAuth & Permissions** and add permissions under **Bot Token Scopes** according to actual functionality.

For an application that only sends notifications via the Web API, the scope typically needed is:

- **chat:write**: allows the bot to send messages.

You may consider **chat:write.public** when the app needs to post to public channels that the bot has not joined. This permission does not allow the bot to post to private channels it has not been invited to. In most systems, inviting the bot to destination channels is a clearer way to control access.

If the application needs to read channel or user information or receive events, identify additional scopes based on the specific APIs and events. Do not add a batch of speculative scopes. Broad permissions increase the blast radius if a token is leaked and make it harder for installers to evaluate permission requests.

Bot scopes differ from user scopes. For systems sending alerts under a bot identity, configure permissions in the bot scopes section and use the bot token after installation.

### 2.5. Installing the App into a Workspace

After configuring the bot user and scopes:

1. Open **OAuth & Permissions**.
2. Select **Install to Workspace** or **Reinstall to Workspace**.
3. Review the list of permissions requested by Slack.
4. Select the right workspace and confirm **Allow**.
5. After installation, retrieve the bot token in the **OAuth Tokens for Your Workspace** section.

A bot token usually starts with the **xoxb-** prefix. This token represents the app's bot user in the installed workspace. Store the token in a secret manager or environment variable of the Java/Spring service.

When scopes change, the app usually needs to be reinstalled for the workspace to grant the new permissions. After reinstalling, verify that the token and permissions have been updated properly. Do not assume saving changes on the Dashboard automatically applies new permissions to an existing installation.

### 2.6. Adding the Bot to a Channel

Installing the app into a workspace does not mean the bot has joined every channel. For channels where the bot needs to send messages, invite the bot to the channel according to workspace policy, for example using the Slack command:

~~~text
/invite @support-notifier
~~~

The mention name in the example is illustrative; type the `/invite` command and select the right bot user from Slack's suggestion list. In private channels, the inviter must have appropriate permissions and the bot must be added to the channel. If the bot has not joined, message-sending requests may fail even if the bot token is valid.

With **chat:write.public**, the bot can post to public channels without joining when the app has been granted that scope. This permission does not replace private channel access and should not be added merely to avoid managing membership.

## 3. Creating an App Using an App Manifest

An App Manifest is an app configuration description in YAML or JSON. Instead of opening each configuration page to toggle features and add scopes, developers declare the required sections in a structured document.

General workflow:

1. Open the Slack API Dashboard and select **Create New App**.
2. Select **From an app manifest** if creating a new app, or open the **App Manifest** section of an existing app.
3. Select the development workspace when prompted by Slack.
4. Choose YAML or JSON format.
5. Paste the manifest and check for validation errors.
6. Create the app or apply the manifest changes.
7. Install the app into the workspace and grant the requested permissions.

The manifest describes the app configuration; installation and permission approval remain a separate step. You cannot obtain a bot token merely by saving a YAML file.

### 3.1. Sample Manifest for a Notification App

The following example declares a bot user, Web API messaging permission, and enables Incoming Webhooks:

~~~yaml
_metadata:
  major_version: 1
  minor_version: 1

display_information:
  name: Spring Support Notifier
  description: Sends support and service notifications

features:
  bot_user:
    display_name: Support Notifier
    always_online: false
  incoming_webhooks:
    incoming_webhooks_enabled: true

oauth_config:
  scopes:
    bot:
      - chat:write
      - incoming-webhook

settings:
  org_deploy_enabled: false
  socket_mode_enabled: false
  token_rotation_enabled: false
~~~

Main sections:

| Field | Meaning |
|---|---|
| `_metadata` | Manifest schema version |
| `display_information` | Display name and description of the app |
| `features.bot_user` | Declares the bot user and display name |
| `features.incoming_webhooks` | Enables creating Incoming Webhooks |
| `oauth_config.scopes.bot` | List of bot OAuth scopes; `chat:write` is for the Web API and `incoming-webhook` is for Incoming Webhooks |
| `settings.org_deploy_enabled` | Organization-level app distribution setting |
| `settings.socket_mode_enabled` | Enables or disables Socket Mode |
| `settings.token_rotation_enabled` | Token rotation setting |

The sample manifest declares **chat:write** for the Web API sending flow and **incoming-webhook** for Incoming Webhooks. If the app only uses one mechanism, request only the corresponding scope and configure only the required feature. If the app uses both, keep both configurations and manage the two credential types separately.

Do not declare tokens, webhook URLs, confidential channel IDs, or secret values in the manifest. The manifest can be committed to the repository; credentials must be issued and stored in a secret management system.

### 3.2. When Are Event Subscriptions and Interactivity Needed?

An application that only sends outbound notifications usually does not need to subscribe to events. Enable Event Subscriptions only when the app must receive Slack events, for example needing to know when a member sends a message or a channel changes.

Similarly, enable Interactivity only when Block Kit content has buttons, menus, or interactive components that need to send actions back to the backend. When enabling these features, you must configure an HTTPS Request URL reachable by Slack and implement an appropriate request-handling endpoint.

For example, a bot that only sends deployment alerts via **chat.postMessage** does not need to subscribe to **message.channels** just to send messages. Adding unrelated events increases permissions and operational overhead.

If using Socket Mode, the app connects over WebSocket and requires configuring an app-level token with the appropriate scope. Socket Mode is an option for receiving events, not a prerequisite for sending notifications via the Web API or Incoming Webhooks.

## 4. Configuring the Java/Spring Application After Installing the App

After installing the app, provide the bot token to the service's runtime environment. Example Spring Boot configuration:

~~~yaml
slack:
  bot-token: "<SLACK_BOT_TOKEN>"
  channels:
    support: "<SLACK_SUPPORT_CHANNEL_ID>"
    production-alerts: "<SLACK_PRODUCTION_ALERTS_CHANNEL_ID>"
~~~

In deployment environments, these variables must be supplied from a secret manager or secure configuration mechanism. Do not put real tokens in YAML files committed to Git.

If using Incoming Webhooks, URLs can be managed separately by channel:

~~~yaml
slack:
  webhooks:
    support: "<SLACK_SUPPORT_WEBHOOK_URL>"
    production-alerts: "<SLACK_PRODUCTION_WEBHOOK_URL>"
~~~

There is no need to configure both a bot token and webhook URLs if the application uses only one mechanism. When using both, name them clearly to avoid passing the wrong credential into a client or HTTP request.

With the Web API, initialize the Slack SDK with the bot token. With Incoming Webhooks, send an HTTP POST to the webhook URL. Both require handling delivery errors and protecting credentials; a successfully created app does not guarantee every request will be accepted.

## 5. Confirming the App Is Ready

After creation and installation, verify in the following order:

1. **Right app and workspace**: the app name, installation workspace, and environment must match the service configuration.
2. **Bot user exists**: confirm the bot's display name and that the bot is installed in the workspace.
3. **Valid token**: call **auth.test** using the bot token to verify the workspace and principal identity.
4. **Sufficient scopes**: confirm the bot token has **chat:write** if using **chat.postMessage**.
5. **Proper channel membership**: the bot has been invited to the destination channel, especially for private channels.
6. **Working webhook**: if using Incoming Webhooks, verify the URL was created for the right channel and send a test notification.
7. **No credential leakage**: logs do not contain bot tokens or webhook URLs.

The following non-secret information can be recorded to support operations:

| Information | Purpose |
|---|---|
| App ID | Identify the Slack app |
| Workspace ID | Identify the installation workspace |
| Bot user ID | Identify the bot identity |
| Channel ID | Route notifications |
| Environment name | Distinguish development, staging, and production |
| Granted scopes list | Cross-check required permissions |

Do not record tokens or webhook URLs in this verification table. If a credential is exposed, revoke or rotate it via Slack's mechanism and update the secret in the deployment environment.

## 6. Common Errors When Creating and Installing an App

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cannot create or install app | Workspace restricts app creation/installation permissions | Ask an administrator for approval or permission per process |
| App has bot user but cannot send messages | Missing `chat:write`, wrong token used, or app not reinstalled | Check bot scopes, token, and installation status |
| Token valid but posting to channel fails | Bot has not joined channel or wrong channel ID | Check membership and channel ID |
| Bot not visible in channel | App installed in workspace but bot not invited to channel | Invite bot to the target channel |
| Incoming Webhook does not appear | Feature not enabled or webhook not added to workspace | Enable Incoming Webhooks and complete Add New Webhook to Workspace |
| Webhook posts to wrong channel | Wrong channel selected when creating webhook or wrong URL used | Cross-check URL with channel config and recreate webhook for the right destination |
| Changed scopes but permissions unchanged | App not reinstalled | Reinstall app and confirm granted permissions |
| Manifest rejected | Invalid structure, field name, or unsupported value | Read Slack's validation error and fix the manifest according to schema |
| Test messages sent to production | Shared app, token, or channel configuration across environments | Separate apps/credentials/channels by environment |

When a manifest has errors, fix them according to Slack's validation messages. Do not add undocumented fields not present in the schema just because a similar feature exists in the Dashboard. If manifest changes alter OAuth scopes, perform the permission approval step again by installing or reinstalling the app.

## 7. Choosing the Appropriate Configuration Approach

| Criterion | Direct configuration | App Manifest |
|---|---|---|
| How to operate | Toggle and enter each item in the Dashboard | Declare in YAML or JSON |
| Suitable for | Experimental apps, infrequent changes, visual workflow | Apps requiring versioned configuration management |
| Change reviewability | Relies on Dashboard and action history | Reviewable via Git and pull requests |
| Environment reproducibility | Requires repeating steps or manual notes | Same manifest can be applied to other environments |
| Configuration validation | Checked per feature page | Slack validates manifest before applying |
| Secret management | Tokens and webhooks still stored separately | Manifest contains no credentials; secrets still managed separately |

For Slack integration in Java/Spring, App Manifests are useful when the team needs to recreate apps or review scope changes. Direct configuration is convenient for experimenting and exploring the UI. The two approaches can complement each other: create the app using a manifest, then continue managing installations, credentials, and channels on the Dashboard.

Whichever method you choose, maintain a consistent workflow: create the app, configure the bot user and delivery features, grant minimal scopes, install the app into the right workspace, add the bot to required channels, and verify with a test notification. Only after those steps will the Java/Spring service have everything needed to send alerts under the right identity and to the right destination.
