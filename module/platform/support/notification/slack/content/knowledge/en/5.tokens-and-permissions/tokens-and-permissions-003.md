# chat:write and conditions for sending with a bot identity

For a Java/Spring application to send notifications under a Slack bot identity, it needs the right bot token, installation in the target workspace, and a scope permitting message delivery. The `chat:write` scope allows the bot to call message-sending methods such as `chat.postMessage`, but this scope alone does not automatically add the bot to every channel or grant read and write access to every conversation. Effective sending permission also depends on the conversation type, the bot's membership, and how the app was installed.

This lesson belongs to the **Tokens and Permissions** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module covers building a Slack notification system for Java/Spring applications using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit—including routing to channels or threads, protecting tokens, handling rate limits, retries, delivery errors, and testing. The focus here is the `chat:write` scope, the identity Slack attributes as the sender, and the prerequisites required before delivering a notification.

After this lesson, you will be able to:

- Distinguish between a bot token and a user token when sending messages.
- Explain the role of the `chat:write` scope and the supplementary `chat:write.public` scope.
- Determine when the bot must be a member of a channel or conversation.
- Configure a bot token securely in a Spring application and send messages using the Slack Java SDK.
- Diagnose common errors such as `missing_scope`, `not_in_channel`, `channel_not_found`, and `invalid_auth`.

## 1. What does `chat:write` grant?

The Slack Web API authenticates requests using an access token. The token represents an identity and the scopes granted when the app was installed into the workspace. When `chat.postMessage` is called, Slack checks the token, scope, workspace, target conversation, and the sending identity's access rights.

The `chat:write` scope allows the app to send messages using Web API methods, most commonly `chat.postMessage`. With a bot token, the message is recorded as sent by the app's bot. This scope is permission to call the API; it is not channel membership permission, does not automatically open DMs, and does not override conversation access prerequisites.

For example, a bot with `chat:write` that has joined `#support-alerts` can post messages to that channel. If the bot has not joined a private channel, adding `chat:write` alone will not allow it to post there. For public channels, the additional `chat:write.public` scope can allow the bot to post without joining the channel first.

Distinguish the following components:

| Component | Role |
|---|---|
| Access token | Identifies the identity and workspace represented by the request |
| Bot token | Token representing the installed app's bot user |
| User token | Token representing a Slack user who authorized the app |
| `chat:write` scope | Allows the token to call message-sending APIs |
| `chat:write.public` scope | Allows the bot to post to public channels it has not joined |
| Membership | Determines whether the bot belongs to the target conversation |
| Conversation ID | Exactly identifies the receiving channel or DM |

You cannot conclude that a request will succeed merely by seeing `chat:write` in configuration. You must verify the actual token, workspace, conversation type, and membership.

## 2. Bot token and sender identity

Slack distinguishes a bot user from workspace users. When an app is installed with a bot user and uses a bot token, message-sending requests represent the bot. In the Slack UI, readers see the app's bot name and profile; message history and access permissions reflect the bot's identity.

Bot tokens typically carry the `xoxb-` prefix, while user tokens typically carry the `xoxp-` prefix. Prefixes help identify token types during configuration, but should never be relied upon as the sole validation mechanism. The application must load tokens from a trusted secret source and let Slack validate the token on API calls.

| Token | Represented identity | When appropriate |
|---|---|---|
| Bot token (`xoxb-...`) | App's bot user in the workspace | Automated alerting systems, status updates, and operational notifications |
| User token (`xoxp-...`) | User who authorized the app | Tasks that must execute under that specific user's identity and permissions, with proper consent and policy approval |

If the goal is to send alerts under a bot identity, configure a bot token in the Slack client. Using a user token makes messages appear from that user—creating the impression that the individual personally sent the alert—and ties access permissions to a personal account. Never use a user token simply to bypass bot membership requirements.

A bot token is bound to an app installed in a specific workspace. A test workspace token cannot be used as a production workspace token. When an app is installed across multiple workspaces, tokens must be managed per workspace and events routed to the corresponding token.

A bot token is a secret capable of sending messages under the app's bot identity. Never place tokens into source code, Git, screenshots, public tickets, or logs. If a token is compromised, revoke or rotate it through Slack app administration, update the secret in the runtime environment, and verify that the new token works.

## 3. App installation and scope assignment

Scopes are declared in the Slack app's OAuth configuration. For a bot that only needs to send messages, start with the minimal required permission:

```yaml
oauth_config:
  scopes:
    bot:
      - chat:write
```

This is a condensed example of scope configuration in a manifest; exact field names and full structure depend on how you manage your Slack app. Only add other scopes when a specific feature requires them.

Basic permission setup flow:

1. Open the Slack app configuration and verify that a bot user is enabled.
2. Add the `chat:write` scope under bot token scopes.
3. Install the app into the target workspace, or reinstall if scopes were just modified.
4. Complete the authorization steps required by the workspace and obtain the issued bot token.
5. Store the token in a secret manager or environment variable for the Java/Spring service.
6. Invite the bot to the target channels, unless posting to public channels using `chat:write.public`.
7. Send a non-sensitive test notification and confirm the sender displays as the bot.

Changing the scope list in app settings does not automatically grant new permissions to an existing token. After adding scopes, you must reinstall or re-run the OAuth flow so Slack issues a token with the updated permissions. Then update the corresponding token in the runtime environment.

If only posting to channels the bot has already joined, you do not need to add channel-reading scopes just to call `chat.postMessage` when the application already knows the conversation ID. If the application must search for channels by name, list conversations, or look up channel details, identify the appropriate read scopes for those methods and grant them only when truly necessary.

## 4. Sending prerequisites by conversation type

The `chat:write` scope and membership work together depending on the target destination type.

### Public channels

For public channels, the easiest approach to control is inviting the bot to the channel and using `chat:write` to send. The bot can be invited via the Slack UI or join via an appropriate API method if the token holds the necessary scope.

If there is a clear reason for the bot to post into public channels without joining them, you can add `chat:write.public`. This scope applies only to public channels. It does not let the bot read channel history, does not grant access to private channels, and does not replace other scopes required by other API methods.

```yaml
oauth_config:
  scopes:
    bot:
      - chat:write
      - chat:write.public
```

Only add `chat:write.public` when the design genuinely requires posting to public channels the bot has not joined. In most alerting systems with a managed set of target channels, inviting the bot to the exact channels keeps access transparent and easy to audit.

### Private channels

The bot must be a member of a private channel before posting messages into it. `chat:write.public` has no effect on private channels. Knowing the conversation ID does not prove the bot has access to the channel.

Your workflow should require an administrator or authorized member to invite the bot into the private channel. Afterward, store the confirmed conversation ID in configuration. If the bot is removed from the channel, send requests may fail; handle this as a membership error and request permission restoration. Never automatically fall back to routing sensitive content to a public channel.

### Direct messages

To send a DM, the bot needs a direct conversation with the recipient. If the application opens a DM via `conversations.open`, that method may require the `im:write` scope; once opened successfully, use the returned conversation ID together with `chat:write` to call `chat.postMessage`.

If the application already holds a valid DM conversation ID and the bot has access to it, the sending flow uses `chat:write`. Do not treat a user ID as though it were always a conversation ID. Always use the exact result from `conversations.open` when creating or retrieving a DM.

### Threads

A thread is not a separate conversation type. A thread reply is still sent to the conversation containing the parent message, along with `thread_ts` set to the parent message's timestamp. The bot must have permission to post in that conversation; `chat:write` does not allow replying to a thread in a channel the bot cannot access.

| Target | Sending scope | Key access condition |
|---|---|---|
| Public channel the bot has joined | `chat:write` | Bot is a member and uses the right conversation ID |
| Public channel the bot has not joined | `chat:write` and `chat:write.public` | Channel is genuinely public; supplementary scope is granted to the bot token |
| Private channel | `chat:write` | Bot must be invited and be a member |
| Existing DM | `chat:write` | Use a DM conversation ID the bot can access |
| Open DM then send | `im:write` to open, `chat:write` to send | `conversations.open` returns a valid conversation ID |
| Thread | `chat:write` | Bot can post in the parent conversation and `thread_ts` belongs to that conversation |

The scopes in this table are those directly tied to the described sending flows. If the application calls additional methods, check the specific scope requirements for each method in the Slack documentation.

## 5. Sending messages with the Slack Java SDK in Spring

Provide the bot token to runtime configuration via environment variables or a secret manager. Never commit real tokens into `application.yml`.

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
```

Create a `MethodsClient` using the bot token:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackConfiguration {
    @Bean
    MethodsClient slackMethods(
            @Value("${slack.bot-token}") String botToken) {
        if (botToken == null || botToken.isBlank()) {
            throw new IllegalStateException("SLACK_BOT_TOKEN is required");
        }
        return Slack.getInstance().methods(botToken);
    }
}
```

Service to send messages to a configured conversation:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;
import org.springframework.stereotype.Service;

@Service
public class SlackBotNotificationService {
    private final MethodsClient methods;

    public SlackBotNotificationService(MethodsClient methods) {
        this.methods = methods;
    }

    public String send(String conversationId, String message)
            throws IOException, SlackApiException {
        ChatPostMessageRequest request = ChatPostMessageRequest.builder()
                .channel(conversationId)
                .text(message)
                .build();

        ChatPostMessageResponse response = methods.chatPostMessage(request);
        if (!response.isOk()) {
            throw new IllegalStateException(
                    "Slack rejected message: " + response.getError());
        }
        return response.getTs();
    }
}
```

In this example, `MethodsClient` is initialized with a bot token, so requests are sent under the bot's identity. `conversationId` must be an ID belonging to the workspace represented by the token, and the bot must have permission to post to that conversation. Do not pass display names like `#support-alerts` when the method expects a conversation ID.

In production systems, delegate destination selection to a dedicated router. The sending service should only accept a validated conversation ID, sanitized content, and metadata to persist. This prevents arbitrary events from selecting channels outside the allowlist.

## 6. Common errors when using `chat:write`

Slack returns errors indicating specific causes. Log the error code, method, workspace, and masked conversation ID if needed; never log the access token.

| Error | Common cause | How to handle |
|---|---|---|
| `missing_scope` | Token has not been granted the scope required by the method | Check scopes for the right token type; add minimal scope, reinstall app, and update token |
| `not_in_channel` | Bot has not joined the target channel | Invite the bot to the channel; for public channels, consider `chat:write.public` if joining is undesired |
| `channel_not_found` | Wrong ID, conversation no longer exists, or token cannot access the conversation | Verify workspace, conversation ID, channel status, and bot permissions |
| `invalid_auth` | Invalid, revoked, or misconfigured token | Inspect loaded runtime secret and token issuance flow; rotate if compromised |
| `is_archived` | Channel has been archived | Update the delivery route after an administrator confirms a new destination |
| HTTP `429` | Requests exceeded rate limits | Read `Retry-After`, wait as instructed, and retry with limits |
| HTTP `5xx` or network error | Temporary Slack or connectivity outage | Retry with backoff and jitter; track state to avoid duplicate sends |

Not every error can be resolved by adding scopes. For example, `not_in_channel` usually requires a membership change; adding scopes does not automatically invite the bot to the channel. `channel_not_found` can also occur when the token cannot see the conversation, so verify both the ID and permissions.

Do not retry infinitely on authentication failures, missing scopes, wrong IDs, or missing membership. These are configuration or permission issues requiring administrative action. For HTTP `429`, honor the `Retry-After` header; for transient errors, use bounded retries and move failed records to a dead-letter queue if needed.

## 7. Protecting the bot token in the application

Because a bot token can send messages under the application's identity, protect it as a production credential:

- Store the token in a secret manager or the deployment platform's secrets vault.
- Pass the token into the application only via environment variables or a secret injection mechanism.
- Never commit tokens to Git, Docker images, log files, or documentation guides.
- Never include tokens in exception messages, tracking URLs, telemetry, or error reports.
- Restrict which personnel and services can read the secret; isolate tokens across development, staging, and production environments.
- Revoke or rotate the token if exposure is suspected, then update the secret and re-verify the service.

Do not hardcode a default value for `SLACK_BOT_TOKEN` in source code. If the environment variable is missing, the application should fail Slack client initialization with a clear configuration error. Never log the token value to aid debugging; log only that the secret is missing or that Slack rejected the token.

When deploying multiple replicas, every replica must receive the token for the correct workspace and identical permission policy. When a token is rotated, update secrets via the platform's deployment mechanism and ensure instances do not keep using the old revoked token.

## 8. Diagnostic procedure before expanding permissions

When a bot fails to send a message, check in the following order to find the root cause:

1. **Verify environment:** which environment is the app running in and which workspace does the token belong to?
2. **Verify identity:** is the Slack client initialized with a bot token or a user token? Is the token missing, incorrect, or revoked?
3. **Verify scope:** does the bot token have `chat:write`? If opening a DM, does it have the scope needed for `conversations.open`?
4. **Verify destination:** does the conversation ID belong to the right workspace and still exist?
5. **Verify membership:** is the bot in the private or target channel? If it is an unjoined public channel, does the configuration have `chat:write.public` and is that permission truly required?
6. **Verify response:** inspect the Slack error code and HTTP status to distinguish permission errors from rate limits or transient faults.
7. **Post-fix check:** send a non-sensitive test message and verify that the bot name appears properly in the conversation.

Do not add scopes in bulk before knowing which method returned `missing_scope`. Over-broad permissions increase blast radius if a token leaks and make permission audits harder. Grant only the scopes the delivery flow actually needs.

## 9. Testing bot identity and sending conditions

Tests should prove both sender identity and destination access rights. Key cases to cover include:

| Case | Expected outcome |
|---|---|
| Bot token has `chat:write`, bot joined public channel | Send succeeds and sender displays as the bot |
| Bot token has `chat:write`, bot joined private channel | Send succeeds inside the private channel |
| Bot has not joined private channel | Slack rejects; app records membership error without routing to another channel |
| Bot has not joined public channel and lacks `chat:write.public` | Do not assume delivery works; handle per actual permission error |
| Bot has not joined public channel and has `chat:write.public` | Can post to public channel per granted scope |
| Token lacks `chat:write` | Send request fails with scope error |
| Token revoked or belongs to wrong workspace | Request fails; app does not log the token |
| DM opened via `conversations.open` | Open call has appropriate scope and returns a conversation ID for sending |
| Thread update | Reply uses the right conversation ID and `thread_ts` of the parent message |

Unit tests can mock `MethodsClient` to verify that the service passes the right conversation ID and text while handling `ok=false` responses. Integration tests should use a test Slack workspace with a public channel, a private channel, and a test user account for DMs. Confirm the bot has been invited into the private channel before testing successful delivery.

Never use production tokens to test missing-scope or membership failures. Never include real tokens in test fixtures. Test logs only need event IDs, destination types, response codes, and outcomes; never access tokens or webhook URLs.

## 10. Configuration example for a support notification system

Suppose a support application has a bot `support-notifier` sending alerts to `#support-alerts` and a private channel `security-incidents`.

Configuration workflow:

1. Create or select a Slack app with bot user `support-notifier`.
2. Grant the `chat:write` bot scope.
3. Install the app into the operational workspace and obtain the bot token.
4. Invite the bot to `#support-alerts` and the private `security-incidents` channel.
5. Store the bot token in the secret manager; store the two conversation IDs in runtime configuration.
6. Start the Spring service, send a separate test notification to each channel, and confirm the bot name is listed as the sender.

Example configuration:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  destinations:
    support-alerts: ${SLACK_CHANNEL_SUPPORT_ALERTS}
    security-incidents: ${SLACK_CHANNEL_SECURITY_INCIDENTS}
```

Here, the `SLACK_CHANNEL_*` variables hold conversation IDs verified by an administrator, not channel names. Only consider adding `chat:write.public` if the application needs to post to a public channel the bot has not joined. For private channels, inviting the bot remains mandatory.

When receiving a `SERVICE_DEGRADED` event, the router picks the support channel's conversation ID. When receiving `SECURITY_EVENT`, the router picks the private channel's ID. The Slack client uses the same bot token to send; differing access is governed by the bot's membership in each conversation. If the token is valid but the bot is removed from the private channel, only the security route fails with a permission error; the application should raise an operational alert and retain the event for handling rather than rerouting its content to the support channel.

## Conclusion

`chat:write` allows a bot to call message-sending APIs, while the bot token identity ensures messages are attributed to the bot. To deliver successfully, the application must use a token belonging to the right workspace, hold the proper scopes, specify an accurate conversation ID, and satisfy destination membership rules. `chat:write.public` only adds the ability to post to unjoined public channels; private channels still require inviting the bot. Grant minimal scopes, safeguard tokens, inspect Slack responses, and test both identity and access before enabling notifications in production.
