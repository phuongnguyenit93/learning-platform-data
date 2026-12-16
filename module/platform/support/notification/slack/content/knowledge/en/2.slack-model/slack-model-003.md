# Bot users, members, and sender identity

When integrating Slack into a Java/Spring application, you must clearly establish **which app is sending**, **which identity appears on the message**, and **whether that identity has access to the target channel**. These three concepts are related but distinct. Confusing the bot user with the app installer, or confusing message-posting scopes with channel membership, can cause the system to post under the wrong identity or fail even with a valid token.

This lesson places these concepts within the scope of a Slack notification system using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit. Identity decisions must remain consistent when routing notifications to channels or threads.

## 1. Distinguishing Slack app, bot user, and workspace member

A Slack app is an integration package created by the development team. The app declares features, configuration, OAuth scopes, and connection points used by external applications. When the app is installed into a workspace, Slack grants permissions for that installation. If the app has a bot user configured, the workspace receives a bot identity representing the app.

A **bot user** is the identity the app uses to participate in conversations and send notifications as a bot. In the Slack UI, the bot typically appears as a member with its own name and avatar. A bot user can be invited to channels, mentioned by name, and listed among channel members.

A **workspace member** is typically a human user account belonging to an individual in the workspace. A person can install an app or grant permissions to it, but doing so does not turn the bot user into that person. The installer and the bot user are two distinct principals that can have different permissions and access scopes.

You must also distinguish **channel membership**. An account can belong to a workspace without belonging to a private channel. Similarly, an app being installed in a workspace does not mean the bot is automatically joined to every channel.

| Component | Represents | Role in notification system |
|---|---|---|
| Slack app | Integration created by the development team | Declares configuration, OAuth scopes, webhooks, and API capabilities |
| Bot user | Bot identity of the app in a workspace | Acts as the notification sender when using a bot token or Incoming Webhook |
| Workspace member | User in a workspace | Can install apps, grant permissions, or receive notifications |
| Channel member | User or bot added to a specific channel | Determines who can participate and interact in the channel |
| Bot ID | Bot entity identifier | Identifies the bot in Slack data |
| User ID | Identifier of a user, including bot users | Used when looking up users, mentioning, or verifying identity |

Slack commonly uses prefixes such as **U** for user IDs, **B** for bot IDs, and **A** for app IDs. These are helpful clues when reading logs or payloads, but identifiers must be obtained from the Slack API or actual configuration—never fabricated or relied upon solely by prefix.

The relationship can be visualized as follows:

~~~text
Slack workspace
  |
  +-- Human member
  |     +-- Installs or authorizes the Slack app
  |
  +-- Installed Slack app
        |
        +-- Bot user
              |
              +-- Invited to appropriate channels
              +-- Sends messages with bot identity
~~~

Installing the app, creating or enabling the bot user, and adding the bot to channels are separate steps. When designing a deployment flow, verify all three conditions in accordance with the workspace permission model.

## 2. Sender identity depends on the delivery mechanism

Slack offers multiple ways to send notifications. Message content may look identical, but the displayed identity depends on the credential and delivery mechanism used.

### 2.1. Incoming Webhooks

An Incoming Webhook is a URL issued by Slack for an app after configuration and installation. The webhook is bound to the app and the channel selected during setup. When the Java application sends an HTTP POST to this URL, the message appears under the corresponding app/bot identity.

Characteristics to remember:

- The webhook represents the app, not the person running the Java process.
- The destination channel is bound to the webhook. A standard webhook is not a mechanism for arbitrarily selecting a new channel per request.
- The displayed name and avatar follow the app's identity configuration. Do not design the system assuming each request can freely override the sender, name, avatar, or channel.
- Messages can be sent into a thread by supplying the parent message's timestamp in the **thread_ts** field.
- The webhook URL is an access secret. Anyone holding the URL can exercise the posting permissions it grants, so never put the URL in source code, logs, or public error responses.

Incoming Webhooks fit one-way notifications with a relatively stable destination channel, such as deployment alerts or service status notifications. If you need dynamic channel selection, membership checks, conversation lookups, or broader Slack operations, the Web API is usually a better fit.

### 2.2. Web API with a bot token

When calling **chat.postMessage** with a bot token, Slack processes the request under the bot user identity of the installed app. This is the common choice for automated notification systems that need to route across multiple channels or threads.

A bot token typically has the **xoxb-** prefix. The prefix is merely an indicator; the application must manage the token as a secret credential and load the proper token from deployment configuration.

To post messages, the app needs the appropriate scope, usually **chat:write**. The bot must also have permission to access the target channel:

- For private channels, the bot must be invited to the channel and hold the required permissions.
- For public channels, the bot generally needs to join the channel. The **chat:write.public** scope can allow the bot to post to public channels it has not joined, but does not grant equivalent permission for private channels.
- For threads, the request needs the **thread_ts** of the parent message in the same channel.

Do not treat a valid token as proof that the bot can post to every channel. Token validity and channel access are two separate checks.

### 2.3. Web API with a user token

Slack also has user tokens, typically prefixed with **xoxp-**, representing an authorizing user. When calling an API with a user token, actions execute under that user's identity according to the granted permissions.

This approach is appropriate only when the product genuinely needs to act on behalf of a user and has an appropriate authorization flow. For system alerts, using a user token can mislead recipients into thinking an individual personally sent the notification. Therefore, prefer the bot user as the automated sender identity.

Do not grab the installer's token and assume it is a bot token. Nor should you choose a token solely based on configuration variable names. Explicitly identify which principal a token represents and verify it via the API.

### 2.4. Slack SDK and Block Kit do not determine the sender

The Slack Java SDK is a helper library for calling the Slack API. The SDK does not create an independent sender identity; identity is determined by the token passed into the client.

Similarly, Block Kit formats visible content such as sections, contexts, buttons, or actions. A message using Block Kit is still posted under the identity of the token or webhook used. Adding blocks, altering content, or adding buttons does not turn a bot into a human user.

| Mechanism | Credential | Typical displayed sender identity | When to use |
|---|---|---|---|
| Incoming Webhook | App webhook URL | App/bot user bound to webhook | One-way notifications to a configured channel |
| Web API chat.postMessage | Bot token | Bot user | Automated notifications, channel or thread routing |
| Web API chat.postMessage | User token | Authorizing user | Actions that genuinely must run under a user's identity |
| Slack Java SDK | Token passed into SDK | Matches the token's principal | Calling the Web API from Java/Spring applications |
| Block Kit | Not a credential | Does not change identity | Building structured notification content |

## 3. Verifying which identity a token represents

Do not infer identity from the app name, environment variable name, or the person deploying the service. When initializing the integration, call **auth.test** using the exact token that will be used to send notifications. This API returns the principal and workspace details bound to the token, which can include **user_id** and **bot_id**.

Example using the Slack Java SDK:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.auth.AuthTestResponse;

public class SlackIdentityService {
    private final MethodsClient methods;

    public SlackIdentityService(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public void verifyBotIdentity() throws Exception {
        AuthTestResponse identity = methods.authTest(request -> request);

        if (!identity.isOk()) {
            throw new IllegalStateException(
                "Slack auth.test failed: " + identity.getError()
            );
        }

        String workspaceId = identity.getTeamId();
        String senderUserId = identity.getUserId();
        String senderBotId = identity.getBotId();

        // Record required IDs per the system's logging policy.
        // Do not log tokens or webhook URLs.
    }
}
~~~

With a bot token, **user_id** is the user ID of the authenticated bot user; **bot_id** is the bot identifier if returned by Slack. These two IDs mean different things. Do not pass **bot_id** as an argument to APIs expecting a user ID, such as user lookups or building mention syntax.

The **auth.test** result also helps detect workspace misconfiguration. A token might be valid yet belong to a different workspace than the channel ID the application is routing to. Verify the workspace and principal during startup or integration health checks.

When posting via the Web API, the example below shows a client created from a bot token calling **chat.postMessage**:

~~~java
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public void sendToChannel(
    MethodsClient methods,
    String channelId,
    String message
) throws Exception {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(message)
    );

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack chat.postMessage failed: " + response.getError()
        );
    }
}
~~~

If posting into a thread, include the parent message's timestamp:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(message)
    .threadTs(parentMessageTs)
);
~~~

**channelId** and **parentMessageTs** must belong to the same channel. Persist channel IDs and timestamps returned by Slack from prior deliveries rather than inventing IDs or using display names as identifiers.

## 4. Checking membership and channel access

Sender identity and channel access must be verified independently. A bot user may exist in the workspace yet not be added to a private channel where the application wants to post notifications.

Common operations:

- Use **auth.test** to learn which principal the current token represents and which workspace it belongs to.
- Use **conversations.members** to retrieve the list of user IDs in a conversation the token has permission to read. This API is paginated; do not assume a single response contains all members.
- Use **users.info** when looking up a user ID's profile, for instance to display member names in business logs or an admin UI.
- Use **conversations.info** when reading conversation metadata and verifying channel type.
- For private channels, ask an administrator or authorized member to invite the bot following workspace procedures. Granting additional OAuth scopes does not automatically make the bot a member of every private channel.

**users.list** returns users across the workspace scope readable by the token. This API does not replace checking membership of a specific channel. To know whether the bot has joined a channel, inspect the membership of that conversation itself.

A notification delivery flow can execute in this order:

1. Verify token and workspace with **auth.test**.
2. Resolve the target channel via the configured channel ID.
3. Verify the bot has access to the channel based on conversation type and granted scopes.
4. Post the message using the bot token.
5. Persist the channel ID, Slack-returned timestamp, and delivery outcome for traceability.

Do not call member-listing APIs before every single notification unnecessarily. You can check during channel configuration, at startup, or when Slack returns an access error. This reduces request volume and avoids unnecessary load on the Slack API.

## 5. Reading identity from message events

When the application receives Slack events, a message payload can include several fields that help identify the sender source:

| Field | Meaning |
|---|---|
| **user** | User ID of the sender; for bot messages, this may be the bot user's user ID |
| **bot_id** | Bot ID of the sending bot |
| **app_id** | App ID associated with the message |
| **channel** | Channel containing the message |
| **ts** | Timestamp identifying the message |
| **thread_ts** | Timestamp of the parent message if the message belongs to a thread |
| **subtype** | Special message subtype, if any |

Illustrative example of a message sent by a bot:

~~~json
{
  "type": "message",
  "user": "U012ABCDEF",
  "bot_id": "B012ABCDEF",
  "app_id": "A012ABCDEF",
  "channel": "C012ABCDEF",
  "ts": "1730000000.000100"
}
~~~

Actual payloads vary by message type and context. Some messages have **bot_id**, some have only **user**, and certain fields may be absent. Therefore:

- Do not conclude a message came from a human solely because the **user** field is present; bot users also have user IDs.
- Do not use **bot_id** as a user ID.
- Do not rely on **username** or display names to authenticate a sender; names can change and are not stable identifiers.
- When handling events, inspect the identifier fields present, event type, and app context; handle missing fields safely.
- If you need to identify a specific user, use the user ID and look up their profile via an API with the appropriate scope.

For internal notification flows, store necessary identifiers such as workspace ID, app ID, bot user ID, channel ID, and message timestamp. There is no need to persist tokens or full payloads containing data unrelated to traceability.

## 6. Mentioning members and routing notifications

When you need to mention a person in a notification, use their user ID in Slack's mention syntax, such as **<@U012ABCDEF>**. Do not interpolate display names into the text assuming Slack will resolve the right person. Two members can share similar names, and display names can change.

Similarly, use channel IDs for routing. Channel names help humans read configuration, whereas channel IDs provide a stable identifier for API requests. You can keep both names and IDs in configuration for readable logs, but delivery requests must use IDs.

Example routing configuration:

~~~yaml
slack:
  bot-token: "<value injected from secret SLACK_BOT_TOKEN>"
  channels:
    production-alerts:
      id: "<channel ID of the production workspace>"
    support:
      id: "<channel ID of the support workspace>"
~~~

In this example, **production-alerts** and **support** are configuration keys managed by the application. Actual IDs must be taken from the corresponding Slack workspaces. Do not substitute channel names for IDs when calling **chat.postMessage**.

When sending alerts into a thread, store the root message's timestamp alongside the channel ID. A timestamp alone is insufficient for routing if the system does not know which channel holds that message. If the thread is no longer applicable or the parent message does not exist, handle the Slack error and decide whether to post a new message per application policy.

## 7. Protecting credentials and identity configuration

Both bot tokens and Incoming Webhook URLs are secrets capable of posting notifications to Slack. Store them in a secret manager or securely managed environment variables, restrict read access, and rotate them if exposed.

Implementation principles:

- Never commit tokens or webhook URLs to Git.
- Never write credentials into logs, exception messages, metric labels, or client responses.
- Never expose bot tokens to browsers or mobile apps.
- Grant only the OAuth scopes required for the implemented functionality.
- Separate configuration by environment and workspace; never reuse channel IDs from one environment in another.
- Name configuration variables to reflect the principal clearly, such as **SLACK_BOT_TOKEN**, rather than a generic name like **SLACK_TOKEN**.
- When changing apps or reinstalling an app, re-verify the token, bot user ID, and channel membership.

The bot's name and avatar should be configured clearly in the Slack app so recipients recognize the notification source. Do not use an employee's personal identity in a way that makes automated alerts look as if that person sent them directly.

## 8. Common errors and troubleshooting checks

| Symptom | Common cause | Verification steps |
|---|---|---|
| **auth.test** succeeds but channel post fails | Token is valid but bot lacks permissions or is not in the channel | Check channel ID, channel type, membership, and OAuth scopes |
| Message appears under an individual's name | Application is using a user token | Check the token passed into the Slack SDK and inspect **auth.test** results |
| Bot cannot post to a private channel | Bot has not been invited to the channel or lacks relevant permissions | Invite the bot to the channel and verify access permissions |
| Works in one channel but fails in another | Different membership or routing configuration | Verify each channel ID and membership |
| Mention fails to link to the right person | Display name used instead of user ID | Use mention syntax with the user ID |
| Thread reply appears as a new top-level message | Missing or wrong **thread_ts** | Check parent message timestamp and matching channel |
| Logs record bot ID while API requires user ID | Mixing up the two identifier types | Use **user_id** for operations requiring a user ID; keep **bot_id** for bot identification |

During integration testing, use a test channel and verify at least the following:

1. **auth.test** returns the expected workspace and bot user.
2. Messages posted with the bot token display the bot's proper name and avatar.
3. The bot can post to public or private channels according to configured permissions.
4. Thread replies attach to the intended parent message.
5. Mentions use the exact user ID and resolve to the right member.
6. Using a user token by mistake or a token from another workspace is caught by the identity verification step.
7. Logs support traceability via workspace ID, channel ID, and timestamp without leaking credentials.

A useful test is comparing two deliveries in a test environment: first with a bot token, second with a user token authorized for testing. Observe the displayed identity to confirm the system uses the proper principal. Never run this experiment on production notification channels.

## 9. Design rules to keep consistent

For automated alerting and notification systems, choose a bot user as the default sender identity. Use Incoming Webhooks when destination channels are fixed and the primary need is delivering content. Use the Web API with a bot token when you need to select channels, reply in threads, inspect conversations, or coordinate multiple Slack operations.

Always verify tokens with **auth.test**, check channel access per conversation, and use Slack-provided user IDs, channel IDs, and timestamps. App installer, bot user, workspace member, and channel member are distinct roles; modeling these roles accurately ensures notifications reach the right place, under the right identity, and remain traceable when errors occur.

Block Kit only formats content. The Slack SDK only assists with API calls. Actual identity always comes from the credential used and the app configuration in the workspace.
