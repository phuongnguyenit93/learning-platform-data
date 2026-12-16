# Distinguishing Bot Identity from Permission-Based Username or Icon Customization

When sending messages via the Slack Web API, applications often want messages to have a recognizable name and icon. Two things must be distinguished: **the bot user's identity** configured for the Slack app, and **per-message presentation** that can be customized via fields like `username` or icon when the app holds the appropriate permission.

For a Java/Spring backend, the default should be sending with a bot token and letting Slack display the configured bot identity. Add username or icon customization permissions only when there is a clear product need. Changing `username` or icon only alters how the message appears; it does not turn the bot into an employee or a different Slack account.

## 1. Bot Identity and Message Appearance Are Two Separate Layers

A Slack app can have a bot user with a default display name and avatar. When the bot calls **chat.postMessage**, Slack records the message as posted under the app's bot identity. Recipients can identify the app through its bot name, avatar, and app badge indicating the message came from an application.

When granted customization permission, the application can choose a different name or icon for a specific message. For example, the same operations bot can post payment alerts with the display name "Payment Alerts" and platform alerts as "Platform Monitor". Although their presentation differs, both messages are still sent by the same Slack app.

| Component | Role | Where configured |
|---|---|---|
| Bot user | Technical identity of the app within the workspace | Slack app bot user settings |
| Default display name | Name users see when the bot sends normal messages | App/bot display settings |
| Default icon | Identifying icon for the app or bot | App/bot display settings |
| Message username | Custom display name for an allowed message | Web API `username` field |
| Message icon | Emoji or image used for an allowed message | Web API `icon_emoji` or `icon_url` field |

Do not vary bot identity per recipient or from arbitrary event text. A consistent identity helps users recognize the sender, distinguish automated notifications from colleague messages, and trace incidents more easily.

## 2. Customization Fields in `chat.postMessage`

The **chat.postMessage** method supports the following message presentation fields when the app has the required permissions:

- **username**: display name used for the message.
- **icon_emoji**: Slack emoji used as the icon, such as **:rotating_light:**.
- **icon_url**: URL of an image used as the icon.

The application can set a username and choose one icon style per message. Using an emoji that fits the content is usually simpler to deploy and more consistent. If using an image, the URL must be reachable by Slack, and the image should be square, appropriately sized, and recognizable at small sizes.

Conceptual request example:

~~~json
{
  "channel": "C0123456789",
  "text": "Payment failure rate is increasing.",
  "username": "Payment Alerts",
  "icon_emoji": ":rotating_light:"
}
~~~

The channel ID in this example is placeholder data. In a real application, retrieve the ID from controlled routing configuration. Never pass `username`, icon, or `channel` directly from an unauthenticated public request.

### Choosing an emoji or an image

| Option | Example | When to use |
|---|---|---|
| Emoji | **:rotating_light:** | Recognizable alerts, statuses, or event categories |
| Image URL | Brand image or service icon URL | When a stable, managed visual identity is required |
| Bot's default icon | Omit icon fields | When preserving the application's standard identity |

Choose a single icon field per message to avoid conflicting configurations. Use built-in Slack emojis or custom emojis approved in the workspace. When using an icon URL, avoid internal URLs accessible only on private networks, short-lived signed URLs, or images requiring login cookies.

## 3. The `chat:write.customize` Scope

To customize `username` or icon when sending via the Web API, Slack requires the **chat:write.customize** scope. Standard message sending uses **chat:write**. The two scopes serve distinct purposes:

| Scope | Purpose |
|---|---|
| **chat:write** | Allows the app to post messages under its authorized bot/user identity |
| **chat:write.customize** | Allows the app to customize a message's username and icon within API capabilities |

If you only need to send alerts under the configured bot identity, **chat:write** is usually sufficient. Do not add **chat:write.customize** just to experiment or make messages look more human. Customization permission increases the potential for confusion about message origin, so it requires a clear rationale and usage rules.

### Granting the scope to a Slack app

In Slack app settings:

1. Open **OAuth & Permissions**.
2. Locate **Bot Token Scopes** if the backend sends under bot identity.
3. Add **chat:write.customize** only when the feature genuinely needs custom usernames/icons.
4. Save changes and reinstall the app or re-run the authorization flow per workspace instructions so the new permission takes effect.
5. Update credentials in the secret manager if the installation flow issues a new token.
6. Send a test message in a development workspace/channel and verify rendering.

Editing the scope list in app settings alone does not automatically expand permissions on previously issued tokens. If the API returns a missing-scope error, check whether the token loaded by the application belongs to the right installation and has been re-authorized.

### The scope does not authorize user impersonation

Customization permissions exist strictly for presenting app messages. Do not use them to make a message appear as if sent by a specific employee, administrator, or unrelated person. Do not set `username` to a real person's name to imply they personally sent the message.

When an owner needs to be shown, state it explicitly in the message body—for example, "Owner: Payments team"—or mention them using a verified Slack user ID in accordance with workspace policy. Never use the `username` field as a substitute for real sender attribution.

## 4. Customization Does Not Change Technical Identity

Three pieces of information can be separated:

1. **Bot identity**: the Slack app/bot user installed in the workspace that owns the API credentials.
2. **Message presentation**: `username` and icon, which may vary per message if the token holds the appropriate scope.
3. **Message content**: title, text, or Block Kit describing the event and required action.

For example, a bot has the default name "Support Notifier". When sending payment alerts, a message might use username "Payment Alerts" with an alert emoji. When sending platform alerts, a message might use username "Platform Monitor" with a server emoji. These are display labels chosen by the same app, not two independent Slack accounts.

Customization does not grant extra channel access, does not switch workspaces, does not make the bot a member of a new channel, and does not alter OAuth permissions. The bot still needs access to the target channel and the token still needs the send method's scope.

## 5. Sending Customized Messages with the Slack Java SDK

The Slack Java SDK provides builders for `chat.postMessage` requests. Corresponding Java properties typically use camelCase, such as `username`, `iconEmoji`, and `iconUrl`.

Example sending a message with `username` and emoji:

~~~java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.io.IOException;

public class SlackAlertSender {
    private final MethodsClient methods;

    public SlackAlertSender(MethodsClient methods) {
        this.methods = methods;
    }

    public String sendPaymentAlert(String channelId, String text)
            throws IOException, SlackApiException {
        ChatPostMessageResponse response = methods.chatPostMessage(request ->
            request.channel(channelId)
                .text(text)
                .username("Payment Alerts")
                .iconEmoji(":rotating_light:")
        );

        if (!response.isOk()) {
            throw new SlackDeliveryException(
                "Slack rejected payment alert: " + response.getError()
            );
        }

        return response.getTs();
    }
}
~~~

Example using an image URL as the icon:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request ->
    request.channel(channelId)
        .text("Support service has recovered.")
        .username("Support Monitor")
        .iconUrl("https://assets.example.com/slack/support-monitor.png")
);
~~~

The URL in the example is an illustrative address, not a real resource. **SlackDeliveryException** is an application-defined runtime exception. Always check `ok` and `error` in the response; do not treat HTTP 200 as success if the API response reports **ok = false**.

### Keep client and tokens in the configuration layer

In Spring, instantiate **MethodsClient** from a bot token injected via secure configuration. Do not create a new client per message and do not log tokens. If the application serves multiple workspaces, look up the client/credential for the verified installation instead of sharing one global bot token.

The call examples above assume the token has been granted both **chat:write** and **chat:write.customize**. If only **chat:write** is present, omit the username/icon fields and let Slack use the bot's default identity.

## 6. Managing Display Profiles Instead of Accepting Arbitrary Values

Do not let every place in the codebase invent names and icons independently. Define a small set of pre-approved presentation profiles:

| Profile | Username | Icon | Notification type |
|---|---|---|---|
| **payment-alert** | Payment Alerts | **:rotating_light:** | Payments |
| **platform-alert** | Platform Monitor | **:gear:** | Platform |
| **support-update** | Support Monitor | **:speech_balloon:** | Support |

These profiles are examples. Actual names and icons should align with the team's identity conventions. Business layers select a profile by event type; the message sender looks up the profile from configuration and ensures it belongs to an allowlist.

A simple Java model:

~~~java
public record SlackPresentation(
    String username,
    String iconEmoji
) {}
~~~

Then the sender accepts a validated profile:

~~~java
public String send(
        String channelId,
        String text,
        SlackPresentation presentation) throws IOException, SlackApiException {

    ChatPostMessageResponse response = methods.chatPostMessage(request ->
        request.channel(channelId)
            .text(text)
            .username(presentation.username())
            .iconEmoji(presentation.iconEmoji())
    );

    if (!response.isOk()) {
        throw new SlackDeliveryException(
            "Slack rejected message: " + response.getError()
        );
    }
    return response.getTs();
}
~~~

In production, only call the customized overload when the feature is enabled and the token holds the corresponding scope. Otherwise, use a basic send method that omits username/icon. Profile configuration should be validated at application startup to catch blank names, invalid icons, or unapproved profiles.

## 7. Safety Rules for Usernames and Icons

Names and icons are part of trust signals in Slack. Changing them arbitrarily can prevent recipients from recognizing that a message came from the app, cause them to mistake automated alerts for real people, or lead them to ignore messages whose appearance shifts constantly.

Apply these rules:

- Use names that clearly signify a system, such as **Payment Alerts** or **Support Monitor**.
- Never use names or avatars of employees, administrators, executives, or public figures to impersonate them.
- Never accept `username` or icon values from user payloads or public APIs.
- Restrict profiles via an allowlist and review changes as part of application configuration.
- Keep icons consistent by event type; avoid changing icons on every send.
- Avoid putting environment names in the username if environment is already clear from content or channel; if necessary, use a consistent convention like **DEV Payment Alerts**.
- Never use images containing secrets or URLs with embedded tokens in query strings.

If a message requires recipients to take critical action, the body must still explicitly state the source system, environment, and event ID. Do not rely on icons or usernames to convey severity.

## 8. Block Kit and Message Identification

When using Block Kit, `username` and icon remain Web API-level message presentation attributes. Block contents should focus on event details. Example:

~~~json
{
  "channel": "C0123456789",
  "text": "Alert: payment service is experiencing errors.",
  "username": "Payment Alerts",
  "icon_emoji": ":rotating_light:",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Payment requires inspection"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Severity:* High\n*Service:* payment-api\n*Environment:* production"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "mrkdwn",
          "text": "Event: pay-4821 · Correlation: corr-73a1"
        }
      ]
    }
  ]
}
~~~

The **text** field provides fallback content for notifications and clients that do not fully render blocks. Do not place untrusted user input into **mrkdwn** without escaping formatting characters. Username/icon do not replace headers or fallback text.

## 9. Differences from Incoming Webhooks

This lesson focuses on **chat.postMessage** in the Slack Web API. Incoming Webhooks have their own configuration and payload mechanism, where the app/webhook can have a default name and icon tied to the webhook configuration. Do not assume the **chat:write.customize** scope or all Web API rules apply verbatim to webhooks.

If the same system supports both webhooks and the Web API, define presentation profiles at the application layer while implementing adapters matching each mechanism's capabilities. Test how Slack renders webhook messages separately from bot-token messages. Do not assume both mechanisms share the same identity, badge, or handling of custom fields.

## 10. Common Errors and How to Handle Them

| Symptom | Possible cause | Handling guidance |
|---|---|---|
| API reports **missing_scope** | Token lacks **chat:write.customize** | Grant required scope, reinstall app, and verify new token |
| Message still uses default name/icon | Missing scope, stale token, or client did not serialize custom fields | Check scopes, installation, and serialized request |
| Username/icon rejected | Invalid value format or unreachable icon URL | Use vetted profiles and valid emojis/URLs |
| Message misidentified as coming from a real person | Username/avatar mimics an individual | Switch to a clear system name and approved icon |
| Customization works in dev but not production | Production token or installation lacks the scope | Check production scope config and installation flow |
| API returns HTTP 200 but message fails | JSON response has **ok = false** | Inspect the **error** field and classify the error |

Do not continuously retry **missing_scope** or invalid icon data. These are configuration or payload errors whose root cause must be fixed before resending.

## 11. Testing Permissions and Display Behavior

Test in a development workspace with a bot user and test channel:

1. With **chat:write** only: message sends successfully using the bot's default identity.
2. With **chat:write.customize** added: message displays the custom username and icon per the request.
3. Without **chat:write.customize**: customized request is rejected or ignored per Slack response; application logs a clear error.
4. Sending with **iconEmoji**: emoji renders properly on Slack clients.
5. Sending with **iconUrl**: Slack can fetch and display the image.
6. Omitting username/icon: default identity is preserved.
7. Profiles outside the allowlist are rejected before calling Slack.
8. Event data cannot arbitrarily alter username/icon.
9. Messages across different profiles still clearly identify the same source application.
10. Logs and exceptions do not contain tokens or image URLs with secrets.

After verifying in a sandbox, re-verify scopes and profiles in each workspace before enabling the feature in production. Never use real employee accounts as presentation samples to test customization permissions.

## 12. Checklist Before Enabling Customization

- [ ] Configured a clear default name and icon for the bot user.
- [ ] Confirmed cases where per-message username/icon customization is genuinely needed.
- [ ] Bot token has **chat:write** to send messages.
- [ ] Only granted **chat:write.customize** when customization is needed.
- [ ] Reinstalled/re-authorized the app after changing scopes.
- [ ] Usernames and icons come from an approved profile allowlist.
- [ ] Does not impersonate a real person's identity or avatar.
- [ ] Icon URLs are reachable by Slack and contain no secrets.
- [ ] Messages still clearly state source system, environment, and event ID.
- [ ] Tested display behavior and scope errors in a sandbox workspace.

Keeping bot identity consistent is fundamental so recipients trust the message source. Use custom usernames or icons only when **chat:write.customize** is granted, profiles are governed, and there is no ambiguity about which person or application actually sent the message.
