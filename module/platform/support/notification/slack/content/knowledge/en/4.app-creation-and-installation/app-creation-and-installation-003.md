# Setting Up Bot Identity and Display Information

## 1. What Is Bot Identity?

When a Java/Spring application posts a notification to Slack, readers need to recognize which automated system sent the message and is responsible for that type of notification. **Bot identity** is the identity of the bot user provided by a Slack app when the application performs actions on behalf of the bot in a workspace.

Bot identity is typically represented by the bot's name, avatar, and Slack app information. For example, a system might display the sender as `Support Notifier` with its own icon. Readers can distinguish this automated message from a message written by a team member.

A bot user is a separate entity in Slack. It is neither the account of the developer who created the app nor the account of the person currently on call. Therefore, automated messages should clearly show that the notification was sent by the system. Do not name a bot after a specific employee or mislead recipients into thinking a human directly confirmed the content.

In the `SUPPORT_NOTIFICATION_SLACK` module, bot identity is part of the notification experience. It helps recipients identify the sender, understand the message type, and know where to find information about the application when support is needed.

## 2. Distinguishing Slack App Name and Bot User Name

The Slack app and bot user are related but serve different roles:

| Component | Role | Example |
|---|---|---|
| Slack app name | Application name managed and installed in the workspace; appears in app information | `Support Notifications` |
| Bot display name | Bot user name displayed as the message sender | `Support Notifier` |
| App description | Describes the app's purpose so admins and users understand what the app does | `Send operational alerts from the support system` |
| App icon / avatar | Visual identifier of the app or bot in the Slack UI | Bell icon or operations team logo |
| Bot user ID | Bot user identifier in the workspace | `U012ABCDEF` (illustrative value) |
| Bot ID | Corresponding bot identifier in Slack responses when present | `B012ABCDEF` (illustrative value) |

The app name and bot name can be the same, though it is not required. Separating the two names helps administrators understand which application is installed while allowing message readers to recognize which bot is sending notifications.

Display names can change through configuration. The ID issued by Slack is the technical identifier to use when the application needs to match a bot or user. Do not store the display name as an identifier key, because names can be changed, duplicated, and differ across workspaces.

## 3. Choosing an Identifiable Bot Name

A bot name should clearly describe its role and scope. A good name helps recipients quickly answer three questions: which system is sending, which group the notification belongs to, and how trustworthy the source is.

Some naming rules:

- **Describe the function accurately:** use names like `Support Notifier`, `Deployment Bot`, or `Billing Alerts` instead of generic names like `Bot`.
- **Stay consistent with the app name:** the bot name can be shorter than the app name, but users should be able to associate the two names.
- **Distinguish environments:** if there are staging and production bots, clearly reflect the environment in the name or configuration, such as `Support Notifier (Staging)` and `Support Notifier (Production)`.
- **Avoid impersonating humans:** do not use personal names or job titles that make automated messages look like messages from an employee.
- **Keep it readable in channels:** keep the name short, clear, and free of cryptic internal codes.
- **Keep it stable:** do not change the name constantly with every release version or individual event.

For example, if the same Slack app serves notifications from multiple services, you can use a shared bot name like `Platform Alerts` and specify the service in the message title. If environments need separation in permissions, tokens, or channels, creating separate apps for staging and production usually reduces confusion and limits incident blast radius.

## 4. Configuring Display Information in the Slack App

When creating or editing a Slack app, check the basic information in the app configuration section:

1. **App name:** set the name that identifies the application in the workspace.
2. **Description:** briefly explain the app's purpose, which team owns it, and what types of notifications it sends.
3. **App icon:** choose an image that is legible at small sizes, has good contrast, and follows brand guidelines.
4. **Bot user display name:** configure the bot name displayed as the message sender.
5. **App Home / bot presence:** check display or bot interaction options if the application uses them. Enable only features the product genuinely needs.

Section names in the Slack UI may change across versions. Check the app information and bot user configuration sections in the app's Slack API dashboard. Display information does not replace granting permissions or installing the app into a workspace.

### Configuration Example Using an App Manifest

A Slack App Manifest allows declaring display information and the bot user in YAML. The abbreviated example below illustrates the app name, bot name, and the bot scope used to send messages:

```yaml
display_information:
  name: Support Notifications
  description: Send operational notifications from the support application

features:
  bot_user:
    display_name: Support Notifier

oauth_config:
  scopes:
    bot:
      - chat:write
```

This snippet only illustrates the relevant fields, not a complete configuration for every application. A real app may also need redirect URLs, event subscriptions, interactivity, or other scopes depending on functionality. Declare only the permissions needed for the use case.

`display_information.name` sets the Slack app name; `features.bot_user.display_name` sets the bot user name. The `chat:write` scope allows the bot to send messages according to granted permissions. This scope does not automatically grant the bot permission to read all channels or join all conversations. The bot must still have access to the destination conversation according to Slack requirements and workspace policies.

## 5. Avatar and Visual Consistency

An avatar helps readers recognize automated messages in a channel with many senders. Choose an icon that:

- Remains clear at small sizes and does not rely on tiny text.
- Has good contrast in both light and dark themes.
- Does not use logos of partners or other brands without permission.
- Matches the app's purpose, such as an alert bell for a notification system.
- Maintains consistency across the app name, bot name, description, and message content.

Do not rely on colors or icons alone to imply severity if the organization lacks a shared convention. Alert severity should be expressed with explicit labels in the content, such as `SEV-1`, `SEV-2`, or `INFO`, so it does not depend solely on how the UI renders colors.

The app icon and bot identity are identification details, not independent proof of authenticity. Recipients still need to rely on the workspace, installation source, app permissions, and operational procedures to determine whether a message is legitimate.

## 6. Installing the App and Verifying the Bot Identity

After configuring display information, the app must be installed into the target workspace through the OAuth flow or Slack's installation flow. Upon installation, Slack issues a token corresponding to the approved permissions. The Java/Spring application uses the bot token to call the Slack Web API.

High-level workflow:

1. Create the Slack app in the workspace or app-managing organization.
2. Set the app name, description, icon, and bot display name.
3. Declare required bot scopes, such as `chat:write` if the app needs to send messages.
4. Install or reinstall the app into the workspace and approve the requested permissions.
5. Store the bot token in the runtime environment's secret manager or secret store.
6. Verify that the token belongs to the intended workspace and bot user before enabling notifications.
7. Invite the bot to the target channels if the conversation type and Slack permissions require it.

The Slack Web API `auth.test` method can help verify which workspace and user a token represents. The response may include fields such as `team`, `team_id`, `user`, `user_id`, and `bot_id` depending on token type and context.

Abbreviated response example:

```json
{
  "ok": true,
  "team": "Example Workspace",
  "team_id": "T012ABCDEF",
  "user": "support-notifier",
  "user_id": "U012ABCDEF",
  "bot_id": "B012ABCDEF"
}
```

Values in the example are hypothetical. Do not hard-code another workspace's `team_id`, `user_id`, or `bot_id` into shared configuration. In multi-workspace environments, verify installation results and store metadata corresponding to each set of credentials.

## 7. Managing Bot Identity by Environment

Staging and production notifications typically differ in criticality, recipients, and data. If both environments share the same name, icon, token, and channel, operators may mistake test alerts for real incidents.

An illustrative configuration:

| Attribute | Staging | Production |
|---|---|---|
| App name | `Support Notifications Staging` | `Support Notifications Production` |
| Bot display name | `Support Notifier (Staging)` | `Support Notifier (Production)` |
| Bot token | Dedicated staging secret | Dedicated production secret |
| Channel | Test channel | Production operations channel |
| Purpose | Test integration, templates, and delivery flow | Send real operational alerts |

Separating apps or installations by environment helps limit token scope and reduces the risk of misdirected messages. If the organization chooses to share a single app, it still needs explicit token configuration, a channel allowlist, environment naming, and delivery policies for each deployment.

Do not merely append an environment suffix in message text while sharing all configurations without controls. The bot name, channel, secrets, and environment metadata must be consistent so operators can easily recognize the target destination.

## 8. Using Bot Identity When Sending Messages from Java/Spring

When calling `chat.postMessage` with a bot token, Slack determines the bot user from the token and app installation. The application does not need to pass an employee's name in the payload to spoof a sender. Let the message reflect the configured bot identity and use the content to describe the event.

Example of sending a simple notification with the Slack Java SDK:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SupportSlackNotifier {
    private final MethodsClient methods;
    private final String channelId;

    public SupportSlackNotifier(String botToken, String channelId) {
        this.methods = Slack.getInstance().methods(botToken);
        this.channelId = channelId;
    }

    public void sendAlert(String service, String environment, String detail)
            throws Exception {
        String text = "[ALERT] " + service + " on " + environment
            + ": " + detail;

        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack send failed: " + response.getError()
            );
        }
    }
}
```

In this example, `botToken` must be loaded from secret configuration and `channelId` must be selected from approved configuration. The sender identity comes from the bot token and app installation. Service name, environment, and event details belong to the message content; they do not change the bot's identity.

In a Spring application, wrap the Slack client behind a service or adapter to centrally manage tokens, timeouts, API errors, and routing policies. Avoid creating clients or passing tokens through multiple business layers unnecessarily.

## 9. What Bot Identity Does Not Determine

The name and avatar help identify the sender, but they do not determine the bot's permissions. Clearly distinguish the following factors:

| Factor | What does it determine? | What does it not determine? |
|---|---|---|
| App name and bot display name | How users recognize the app and bot in the UI | Does not grant scopes or message-sending permissions |
| App icon | Visual identification | Does not prove a message was authenticated by a business system |
| Bot token | Installation identity and granted API permissions | Does not automatically allow access to every channel |
| Bot scopes | Groups of API operations the app is allowed to perform | Does not replace permission to join or access a conversation |
| Channel membership and policy | Conversations the bot can access under Slack conditions | Does not determine what content is allowed to be shared under internal organizational policy |

Renaming the bot or changing its icon does not give the token additional permissions. Conversely, granting additional scopes does not automatically change the name or avatar. When updating scopes, reinstall or re-approve as required by Slack. When changing only display information, update the app configuration and check the UI after the changes take effect.

## 10. Testing and Operating Bot Identity

Before using a bot to send real alerts, verify:

1. Are the app name, bot display name, and description accurate for the purpose?
2. Is the avatar clear at small sizes and consistent with team conventions?
3. Does the token represent the right workspace and bot user?
4. Does the bot have the necessary scopes and access to the test channel?
5. Does a test message display the expected bot name and avatar in the channel?
6. Does the environment naming help distinguish staging and production?
7. Do logs avoid recording tokens, webhook URLs, and sensitive data?
8. Is there a process for renaming, changing icons, revoking tokens, and uninstalling the app when no longer used?

A simple test is to send a message containing no sensitive data to a test channel, then confirm that the displayed sender is the intended bot, the content is easy to understand, and the message arrives in the right channel. If the display name is wrong, check the app installation and the bot user represented by the token; do not try to fix identity by putting an employee's name in the message text.

When changing an app or bot identity in production, notify the team owning the integration and update operational documentation. If the app is installed in multiple workspaces, verify each installation individually. When a token is leaked or an app is no longer used, revoke or rotate credentials following secret management procedures.

## 11. Common Mistakes

- **Confusing app name with bot display name:** an app can have a different administrative name and bot display name; check both.
- **Making the bot name too generic:** readers cannot tell which system or owning team sent the message.
- **Using a real person's name for the bot:** creates the impression that an individual sent or approved the message.
- **Sharing production and staging bots without distinguishing marks:** easily causes operators to react to test alerts as real incidents.
- **Assuming changing the name or icon changes permissions:** display metadata does not replace bot scopes, tokens, or conversation permissions.
- **Assuming a valid token can post to every channel:** the bot still must satisfy access permissions and membership for the target channel.
- **Logging tokens in source code or logs for easier debugging:** exposes credentials that could be used to call APIs on the bot's behalf.
- **Using message content to spoof the sender:** bot identity must be configured in the Slack app and determined through the installation/token.

Bot identity should be consistent, transparent, and easy to recognize. When configuring a Slack app, set a clear app name and bot user name, choose an appropriate avatar, verify the token belongs to the right workspace, differentiate environments, and test messages before enabling production alerts.
