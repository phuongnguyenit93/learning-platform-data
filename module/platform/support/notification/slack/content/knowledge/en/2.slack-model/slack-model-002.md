# Public channels, private channels, and direct messages

In a Slack notification system for Java/Spring applications, choosing the right destination is just as important as crafting the right notification content. An operational alert may need to appear in a shared channel so the whole team can collaborate on it; a security incident needs to be sent to a private channel with restricted membership; and a reminder with a specific owner may fit a direct message (DM).

This lesson belongs to the **Slack Model** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module covers building a notification system using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit, including routing to channels or threads, protecting tokens, handling rate limits, retries, delivery errors, and testing. The focus here is understanding the three common destination types, their access conditions, and how to choose the appropriate API in a Java/Spring application.

After this lesson, you will be able to:

- Distinguish between public channels, private channels, and direct messages in Slack.
- Explain why a bot can post to one channel but is rejected in another.
- Choose between Incoming Webhook and Web API based on routing requirements.
- Store and use conversation IDs, user IDs, and `thread_ts` properly.
- Design permission error handling, rate limiting, and testing for each destination type.

## 1. Slack models destinations as conversations

In the Slack UI, users see channels named `#support-alerts`, one-on-one chats, and group DMs. At the API layer, these spaces are represented as conversations. Methods such as `chat.postMessage` take a conversation ID as the delivery destination; they do not care what channel name or recipient name the app displays.

Common conversation types:

| Type | Meaning | Access permissions |
|---|---|---|
| Public channel | Open channel in a workspace, typically prefixed with `#` | Workspace members can discover and join, subject to workspace policy |
| Private channel | Channel restricted to invited members | Only members can view content and participate |
| Direct message (IM) | Direct conversation between a bot and a user, or between users | Participants in the conversation |
| Group direct message (MPIM) | Direct conversation among multiple people | Participants in the group DM |

Slack uses the `conversations.*` API family to work with conversation types. For instance, `conversations.list` can list `public_channel`, `private_channel`, `im`, and `mpim` types if the token holds the corresponding scopes. `conversations.info` fetches information about a conversation; `conversations.open` opens or retrieves a direct conversation with a user.

Distinguish between these three identifier types:

- `channel_id` or `conversation_id`: identifies the notification destination. For message-sending APIs, the `channel` field of `chat.postMessage` accepts this ID, even when the destination is a DM.
- `user_id`: identifies a user in the workspace. When opening a DM, the application passes the user ID to `conversations.open`, and then uses the conversation ID returned by Slack to send messages.
- `thread_ts`: timestamp of the parent message in a conversation, used to post replies into that message's thread.

Do not use display names such as `#support-alerts` as long-term storage keys. Channel names can change; the application should store conversation IDs in its configuration or data store. IDs are opaque values: do not write business logic based on ID prefixes to guess whether a channel is public, private, or a DM.

## 2. Public channels

Public channels are suited for notifications that many members in a workspace need to discover, monitor, and handle together. For example:

- `#support-alerts`: service error alerts that the support team needs to monitor.
- `#deployments`: deployment notifications and release outcomes.
- `#incident-updates`: incident updates where multiple responsible teams coordinate.

Workspace members can generally discover and join public channels, though workspace administrative policies may still restrict certain actions. The bot also needs appropriate permissions. With the Web API, the application typically uses a bot token with the `chat:write` scope and ensures the bot has joined the channel. If posting to a public channel the bot has not joined is required, the additional `chat:write.public` scope can allow posting without joining beforehand. This scope applies only to public channels; it does not grant access to private channels.

If the bot needs to join a public channel, `conversations.join` can be used with the conversation ID and appropriate scope. Another option is inviting the bot into the channel via the Slack UI. Once joined, the application should store the confirmed channel ID instead of looking it up by name on every send.

Do not send every event to a public channel. Only post information there that a broad audience is authorized to view and act upon. Detailed logs, customer data, tokens, credentials, or restricted incident details should not appear in general channels.

## 3. Private channels

Private channels are reserved for a group of invited members. Non-members cannot discover or read the channel's content the way they can with public channels. This is the right choice for flows such as:

- Security alerts intended only for the incident response team.
- Internal operational information requiring a limited audience.
- Incident handling discussions containing sensitive data within internal policy limits.

The bot must be invited to a private channel before it can post there. The `chat:write.public` scope does not bypass the membership requirement and does not grant access to private channels. If the bot is not a member, Slack may return `not_in_channel` or indicate that the conversation is unavailable to the current token.

Configuration workflows should include an access verification step:

1. An administrator or authorized member invites the bot app into the private channel.
2. Obtain the channel's conversation ID from verified configuration or via the API with the appropriate read scope.
3. Send a test notification containing no sensitive data.
4. Enable the production notification route only after confirming the bot can post and the channel has the intended membership.

When members are removed from a channel or the channel is archived, posting permissions can change. Therefore, permission errors should be recorded and surfaced as an actionable configuration state; never automatically fall back to a public channel. Redirecting to a broader destination could expose information to unauthorized viewers.

Private channels restrict participants, but they do not replace the organization's data classification policy. The application must still strip tokens, passwords, and secrets from message content, while complying with workspace retention and data access rules.

## 4. Direct messages (DM)

A DM is a direct conversation with a user. In the Slack API, a one-on-one DM is typically represented by a conversation of type `im`. A multi-person DM is typically represented by `mpim`. They differ from private channels in how they are formed and used: DMs generally serve direct or contextual small-group exchanges, whereas a private channel is a named collaboration space with managed membership.

DMs are appropriate when a notification has a clear individual recipient, such as:

- Reminding an on-call engineer about an alert requiring acknowledgment.
- Notifying an owner that a task has failed.
- Sending private results to a user who subscribed to that notification type.

With a bot token and appropriate scopes, the application can call `conversations.open` with a user ID to open or retrieve the DM conversation, then call `chat.postMessage` with the returned conversation ID. The `chat:write` scope is used for sending messages; opening a DM may require the `im:write` scope. Check the required scopes for the exact method and token type your application uses. If scopes are added after app installation, the app must be reinstalled into the workspace for the token to receive the new permissions.

Do not pass a user ID directly into the `channel` field of `chat.postMessage` when aiming to send a DM. Open the conversation first and use the returned conversation ID. This also allows the application to handle cases cleanly where a DM cannot be opened or the user is no longer available.

DMs should not be the default choice for all alerts. Sending too many individual messages creates noise, fragments context, and reduces shared team visibility. Send DMs only when a specific person owns the action or the user has opted into personal notifications; events requiring coordination generally belong in an appropriate channel.

## 5. Choosing destinations and routing notifications

A notification application should translate business events into configured destinations. For example, the application can map event types to conversation IDs:

| Event | Recommended destination | Reason |
|---|---|---|
| Service degraded but still operating | Public support channel | Operations team needs shared visibility |
| Security incident detected | Private security channel | Restrict audience by role |
| Task assigned to an employee requires confirmation | Assignee's DM | Recipient and action are clear |
| Progress update for an ongoing incident | Thread of the original notification | Keeps updates in context, reduces channel clutter |

Delivery routes can be managed via Spring configuration:

```yaml
slack:
  destinations:
    support-alerts: ${SLACK_CHANNEL_SUPPORT_ALERTS}
    security-incidents: ${SLACK_CHANNEL_SECURITY_INCIDENTS}
```

Here, the environment variable values are verified conversation IDs. Key names `support-alerts` and `security-incidents` are internal application business identifiers, not channel names sent directly to Slack. At startup or when administrators update configuration, the application can validate these IDs and record route status.

Before sending, the router should determine:

1. Event type and priority level.
2. Group of people who need to receive the notification.
3. Corresponding conversation ID and expected conversation type.
4. Whether the bot has permission to post to that destination.
5. Whether the new message should start a root notification or reply in an existing thread.

If configuration contains a private channel ID that the bot has not been invited to, the router should report a configuration or access error. Do not infer an alternative channel as a fallback.

## 6. Choosing Incoming Webhook or Web API

Both Incoming Webhooks and the Web API can deliver Slack content, but destination selection works differently.

An **Incoming Webhook** is bound to a single conversation chosen when configuring the webhook for the app. The webhook URL is a secret and represents permission to post to that destination. On each webhook call, the application posts a payload to the configured URL; do not treat the same URL as a general-purpose API to dynamically pick channels per event. If the system has multiple fixed destinations, you can configure a separate webhook per destination and manage each URL as a separate secret.

Webhooks suit simple flows with fixed destinations. The payload can include `text`, `blocks`, and `thread_ts` when replying in a thread of the conversation bound to the webhook. Example payload structure:

```json
{
  "text": "The payment-api service encountered an error.",
  "thread_ts": "1732100000.000100",
  "blocks": []
}
```

The **Web API** is suitable when the application must route dynamically to multiple channels, private channels, or DMs. With `chat.postMessage`, the application passes the conversation ID in the `channel` field. To send a DM, the application opens the DM using `conversations.open` first. To post to a private channel, the bot must be a member of that channel. For public channels, `chat:write.public` can be used if the design requires the bot to post without joining the channel.

The Web API is also suitable when the application needs to combine conversation management operations, inspect channel info, or work with threads. Either way, Block Kit only controls how content is formatted; it does not grant access permissions and does not change the destination.

## 7. Sending messages with the Slack Java SDK in Spring

A Java application can use the Slack Java SDK to call the Web API. Declare the `slack-api-client` dependency with the SDK version managed by your project:

```xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>slack-api-client</artifactId>
    <version>${slack-sdk.version}</version>
</dependency>
```

Store the bot token in an environment variable or secret manager. Do not place tokens directly in source code, committed configuration files, or logs.

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
```

Create a shared `MethodsClient` via a Spring bean:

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
        return Slack.getInstance().methods(botToken);
    }
}
```

The service below posts a message to the conversation selected by the router. The `parentTs` parameter can be left empty to create a new message; if populated, the message replies in the thread of the parent message within the same conversation.

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;
import org.springframework.stereotype.Service;

@Service
public class SlackNotificationService {
    private final MethodsClient methods;

    public SlackNotificationService(MethodsClient methods) {
        this.methods = methods;
    }

    public String postMessage(
            String conversationId,
            String text,
            String parentTs) throws IOException, SlackApiException {

        ChatPostMessageRequest.Builder request =
                ChatPostMessageRequest.builder()
                        .channel(conversationId)
                        .text(text);

        if (parentTs != null && !parentTs.isBlank()) {
            request.threadTs(parentTs);
        }

        ChatPostMessageResponse response =
                methods.chatPostMessage(request.build());

        if (!response.isOk()) {
            throw new IllegalStateException(
                    "Slack rejected message: " + response.getError());
        }

        return response.getTs();
    }
}
```

The application should obtain `conversationId` from configuration or the result of `conversations.open`, rather than taking an arbitrary channel name from an event payload and posting directly. The `ts` value from a successful response can be persisted so subsequent updates reply in the proper thread. When using Block Kit, provide meaningful fallback `text` so readers can still understand the notification when a client or assistive tool does not fully render blocks.

## 8. Threads keep updates in the same context

A thread is a chain of replies attached to a root message inside a conversation. It is not a new channel type and does not alter channel membership permissions.

When sending the initial notification, Slack returns a timestamp `ts`. Persist this timestamp together with the conversation ID and internal event ID. When an update arrives for the same incident, send a new message with:

- `channel`: the exact conversation ID of the original notification.
- `thread_ts`: the timestamp `ts` of the root message.

`thread_ts` must belong to the exact conversation passed in `channel`. Do not take a message timestamp from one channel to reply in another channel. With Incoming Webhooks, `thread_ts` must also point to a message within the conversation bound to that webhook.

For example, an incident alert can create a root message in `#incident-updates`; subsequent status updates, assignees, and recovery times are posted as replies in that thread. This approach allows readers to follow the entire timeline in one place and prevents the channel from being flooded with scattered messages.

## 9. Handling permission and delivery errors

When Slack rejects a post, distinguish between configuration errors, permission errors, and transient errors. Common errors include:

| Error or status | Possible cause | Handling approach |
|---|---|---|
| `not_in_channel` | Bot has not joined the channel | For public channels, have the bot join; for private channels, invite the bot and retry |
| `channel_not_found` | Wrong conversation ID, no longer exists, or token lacks visibility | Verify workspace, ID, and access permissions; do not redirect to another destination |
| `missing_scope` | Token lacks the scope required for the called method | Add the minimal scope, reinstall the app, and issue a new token if needed |
| `invalid_auth` | Token invalid, expired, or misconfigured | Check secret and token issuance flow; do not log the token |
| `is_archived` | Channel has been archived | Update configuration to a valid conversation after administrator confirmation |
| HTTP `429` | Slack is rate-limiting API calls | Honor the `Retry-After` header before retrying |
| HTTP `5xx` or network error | Temporary service or connectivity issue | Bounded retry with backoff and jitter |

With Incoming Webhooks, inspect both the HTTP status code and the response body. A webhook response may be short plain text rather than JSON; do not assume every error uses the same JSON structure as the Web API. If a webhook returns an error due to URL, channel, or permissions, fix the configuration before retrying.

Do not retry authentication, missing scope, invalid ID, or missing membership errors indefinitely. These errors require fixing configuration or permissions. In particular, never log bot tokens or full Incoming Webhook URLs in logs, exception messages, or broadly accessible monitoring data.

## 10. Rate limits, retries, and deduplication

Slack enforces rate limits by method and delivery context. When the Web API returns HTTP `429`, the application must read `Retry-After` and wait at least the specified duration before retrying. Do not hardcode an arbitrary wait interval and ignore Slack's header.

For transient errors such as `5xx` or connection failures, use exponential backoff with jitter and a maximum retry limit. A per-workspace or per-conversation queue helps smooth traffic and prevent overwhelming a single channel. When retries are exhausted, place the notification into a dead-letter/error queue for controlled operational review and replay.

Timeouts must be handled carefully: the request may have reached Slack and the message may have been posted, even though the application did not receive the response. Retrying immediately can cause users to see duplicate messages. Attach a unique `event_id` for the event in your system, persist delivery state in an outbox, and record `ts` upon receiving a successful response. For indeterminate timeout outcomes, apply reconciliation or controlled retry policies; do not assume Slack provides generic idempotency across all `chat.postMessage` calls.

Alert content should also be grouped and rate-controlled. For example, instead of posting a message for every failed health check, the application can send one alert when health transitions from healthy to failing, post updates in its thread, and send a recovery reply when the service returns to normal.

## 11. Testing routing and access permissions

Tests should cover both destination selection decisions and delivery outcomes. Recommended test cases include:

1. Support events map to the correct public channel ID.
2. Security events map to the configured private channel; an uninvited bot produces a clear permission error.
3. Personal notifications open a DM using the user ID, then send using the conversation ID returned by Slack.
4. Incident updates use the exact `thread_ts` and conversation ID of the original message.
5. `missing_scope`, `not_in_channel`, and `channel_not_found` errors do not trigger infinite retries or fallback to other channels.
6. HTTP `429` honors `Retry-After`; transient errors apply bounded backoff.
7. Timeouts do not lose event state and do not create infinite retry loops.
8. Logs and exceptions do not contain bot tokens or webhook URLs.

In unit tests, mock `MethodsClient` to verify the router passes the right conversation ID, content, and `thread_ts`. In integration tests, use a test Slack workspace with a bot and separate destinations for public channels, private channels, and DMs. Confirm the bot has been invited to the private channel before testing successful delivery. Never run message delivery tests against production channels without proper configuration and approval.

## 12. Example of destination selection in a support system

Suppose a support application has three event types:

- `SERVICE_DEGRADED`: service degradation, sent to public channel `support-alerts` so the support team can monitor together.
- `SECURITY_EVENT`: security anomaly detected, sent to private channel `security-incidents` where the bot has been invited.
- `ACTION_REQUIRED`: an employee needs to confirm a task, opening a DM with the assignee's user ID and sending the notification.

When an incident is created, the application sends a root message to the selected conversation and stores `conversation_id`, `ts`, and `event_id`. Subsequent updates use the persisted `conversation_id` and `thread_ts` to continue in the thread. If the assignee changes, the application updates the DM route from assignment data; never infer recipients from Slack display names.

This design separates three responsibilities: business logic decides who needs to be notified, the router picks the configured conversation, and the Slack client executes delivery and handles responses. Consequently, changing channels or rotating assignees does not force alert-formatting code to know Slack permission details.

## Conclusion

Public channels support broad collaboration within a workspace; private channels restrict participants; DMs deliver information directly to an individual or small group. All three are handled by the Slack API as conversations, yet access conditions and conversation-opening mechanics differ. Persist conversation IDs, grant minimal scopes, verify bot membership where required, and choose Incoming Webhooks for fixed destinations or the Web API for dynamic routing. By combining threads, rate limiting, controlled retries, and permission testing, a Java/Spring system can deliver alerts to the right recipients while preserving context and reducing noise.
