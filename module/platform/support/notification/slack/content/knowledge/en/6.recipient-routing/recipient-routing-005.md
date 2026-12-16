# Distinguishing User IDs from Conversation IDs When Calling the API

When sending a Slack notification to a specific person, an application often receives a `user_id` from an event, business data, or a user search result. However, a user's identity and the conversation receiving messages are two distinct concepts. `user_id` identifies a person; `conversation_id` identifies a Slack conversation such as a channel, DM, or group DM.

For the `SUPPORT_NOTIFICATION_SLACK` system on Java/Spring, distinguishing these two ID types helps route notifications to the right recipient, avoid posting to the wrong channel, and properly use APIs like `users.info`, `conversations.open`, `chat.postMessage`, and `conversations.replies`. The practical rule is to obtain the user ID to identify the recipient, resolve the conversation ID scoped to the installation, and use the conversation ID for conversation-level operations.

## 1. Two ID Types Representing Two Objects

### User ID: Identity of a Person

A User ID identifies a Slack member account. In event payloads, the `user` field typically holds the ID of the actor who performed the action or triggered the event. Methods such as `users.info` and `users.getPresence` operate on user IDs because they query information or status for a person.

For example, an App Mention event may contain `user` as `U012ABCDEF`. This value tells you who mentioned the bot. It does not indicate which channel contains the event; the channel is usually represented by a separate `channel` field in the payload.

### Conversation ID: Identifier of a Conversation

A Conversation ID identifies a conversational space in Slack. That space can be a public channel, private channel, direct message (DM) between the bot and one person, or a group DM. APIs such as `chat.postMessage`, `conversations.history`, and `conversations.replies` require conversation context to know where the message belongs.

For example, a bot may open a DM with user `U012ABCDEF` and receive conversation ID `D045GHIJKL`. Both IDs relate to the same messaging flow, yet they do not represent the same entity: one ID denotes the person, and the other denotes the conversation.

| Property | User ID | Conversation ID |
|---|---|---|
| Represents | A Slack member | A channel or conversation |
| Typical APIs | `users.info`, `users.getPresence`, `users` field of `conversations.open` | `chat.postMessage`, `conversations.history`, `conversations.replies` |
| Example payload field | `user` | `channel` |
| Interchangeable as keys? | No | No |

Common prefixes such as `U`, `C`, `G`, or `D` can help when reading logs, but you should not rely on prefixes to generate or infer IDs. Use the exact value returned by Slack and treat IDs as opaque identifiers.

## 2. Reading the Right Fields in a Slack Event

An event typically contains several distinct identifiers. Shortened payload example:

```json
{
  "type": "event_callback",
  "team_id": "T012TEAMAB",
  "event": {
    "type": "app_mention",
    "user": "U012USERAB",
    "channel": "C012CHANNEL",
    "ts": "1712345678.000100",
    "text": "@notify check payment service"
  }
}
```

In this example:

- `team_id` identifies the workspace where the event originated.
- `event.user` identifies the person who mentioned the bot.
- `event.channel` identifies the conversation where the mention appeared.
- `event.ts` is the message timestamp; it is neither a user ID nor a conversation ID.

If the bot needs to reply right inside the channel where the event arrived, use `event.channel` as the conversation ID and optionally use `event.ts` as `thread_ts` to reply in a thread. If the bot needs to send a private DM to the person who mentioned it, use `event.user` to open or look up the DM and send to the conversation ID returned by Slack.

```mermaid
flowchart TD
    A[Slack event] --> B[Read team_id]
    A --> C[Read event.user]
    A --> D[Read event.channel]
    C --> E{Where to send?}
    D --> F[Reply in current conversation]
    E -->|Current channel| F
    E -->|Private DM to user| G[conversations.open with user_id]
    G --> H[Get channel.id from response]
    H --> I[chat.postMessage with conversation_id]
    F --> J[chat.postMessage with current conversation_id]
```

Do not take `user` and drop it straight into every field named `channel`. Likewise, do not pass `channel` to `users.info`; each API requires the exact identifier type of the resource it operates on.

## 3. Opening a DM with a User ID, Then Sending with a Conversation ID

When sending a private message to an individual, the clean and controllable approach is calling `conversations.open` with the user ID. Slack returns a conversation object; extract the conversation ID from the response to call `chat.postMessage`.

General flow:

1. Receive or look up the recipient's `user_id`.
2. Determine the matching installation/workspace and bot token.
3. Call `conversations.open` with the user ID.
4. Verify the response succeeded and extract `channel.id` (this is the DM's conversation ID).
5. Call `chat.postMessage` with the returned conversation ID.
6. Record the delivery result along with the workspace and conversation ID, without logging the token.

Java example using the Slack SDK:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.methods.response.conversations.ConversationsOpenResponse;
import java.util.List;

public class SlackDirectMessageSender {
    private final MethodsClient methods;

    public SlackDirectMessageSender(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public String sendToUser(String userId, String text) throws Exception {
        ConversationsOpenResponse opened = methods.conversationsOpen(request -> request
            .users(List.of(userId))
        );

        if (!opened.isOk() || opened.getChannel() == null) {
            throw new IllegalStateException(
                "Could not open Slack DM: " + opened.getError()
            );
        }

        String conversationId = opened.getChannel().getId();
        ChatPostMessageResponse posted = methods.chatPostMessage(request -> request
            .channel(conversationId)
            .text(text)
        );

        if (!posted.isOk()) {
            throw new IllegalStateException(
                "Could not send Slack DM: " + posted.getError()
            );
        }

        return conversationId;
    }
}
```

This is an example for an authorized installation and bot token. In a real Spring application, load the token from the corresponding installation rather than passing tokens through user requests. `conversations.open` requires scopes and permissions suited to the conversation type; sending messages requires `chat:write`. If using a user-lookup API, verify appropriate user read scopes as well.

Some message-posting methods may accept a user ID as a way of specifying a DM recipient. Nevertheless, do not generalize that behavior across all APIs or store a user ID as if it were a conversation ID. Explicitly opening the DM provides the application with a conversation ID to use consistently for posting messages, reading history, or operating on threads.

## 4. Using the Right ID for Each Slack API

| API | Primary identifier input | Meaning |
|---|---|---|
| `users.info` | `user` (user ID) | Retrieves profile of a member |
| `users.list` | No specific user ID required to list | Returns list of members the token is allowed to view |
| `conversations.open` | `users` (one or more user IDs) | Opens or retrieves a DM/group DM and returns a conversation object |
| `chat.postMessage` | `channel` (conversation ID; some DM flows may accept a user ID depending on API behavior) | Posts a message to a conversation |
| `chat.postEphemeral` | `channel` and `user` | Sends content visible only to one user in a conversation |
| `conversations.history` | `channel` (conversation ID) | Reads conversation history |
| `conversations.replies` | `channel` and `ts` | Reads a thread within a conversation |
| `chat.update` | `channel` and `ts` | Updates an existing message in a conversation |

Notably, `chat.postEphemeral` requires both ID types: `channel` determines where it appears, while `user` determines the sole person allowed to see the content. This is a clear example showing how the two identifiers play complementary rather than interchangeable roles.

## 5. Conversation ID, Channel ID, and Thread Timestamp

In the Slack API, conversation is the overarching concept for all chat spaces. Channel ID is commonly used as the API field name, though its value may represent a public channel, private channel, or DM. Thus, when reading `channel` in an API request, understand it as the conversation ID in that endpoint's context.

A thread is yet another identifier layer. `thread_ts` is the timestamp of the root message within a conversation—not a conversation ID and not a user ID. To reply in a thread, you must provide both the right conversation ID and a `thread_ts` belonging to that exact conversation.

Example:

```java
String conversationId = "C012CHANNEL";
String parentMessageTs = "1712345678.000100";

methods.chatPostMessage(request -> request
    .channel(conversationId)
    .threadTs(parentMessageTs)
    .text("Investigating and will post updates here.")
);
```

Do not use `user_id` as `thread_ts`, do not use a timestamp as a channel ID, and do not carry a thread timestamp from one conversation into another.

## 6. Routing in Multi-Workspace Applications

A user ID is meaningful only within the Slack context where it was issued. For apps installed across multiple workspaces or Enterprise Grid, do not look up DMs using a bare `user_id` string globally across the system. Tie recipient information to the installation/workspace that emitted the event or was configured.

An internal routing key can include:

| Field | Purpose |
|---|---|
| `installationId` | Selects the Slack installation and corresponding credentials |
| `enterpriseId` | Records the organization if applicable |
| `teamId` | Identifies the workspace of the installation or event |
| `userId` | Identifies the recipient within the workspace context |
| `conversationId` | Conversation ID returned by Slack when opening a DM or extracted from an event |
| `threadTs` | Root thread if the notification needs to reply in a thread |

Routing should proceed in order: identify the installation from the event or tenant; retrieve the installation's token; verify the user ID belongs to an authorized context; open the DM or retrieve a valid conversation ID; finally post the message. If no matching installation can be found or the workspace cannot be determined, halt delivery and record a configuration error rather than trying a default token.

Do not assume a user shares the same DM conversation ID across all workspaces. A DM is a specific conversation bound to the installation context and participating members. When caching `user_id` to DM conversation ID mappings, key the cache by installation/workspace and user ID, set an appropriate TTL, and handle cases where the API returns an error or the mapping is no longer usable.

## 7. Common Errors When Mixing Up IDs

| Symptom | Common cause | Resolution |
|---|---|---|
| `users.info` reports invalid user | Passing a conversation ID into the `user` field | Obtain the user ID from the event or an appropriate user list |
| Posting fails due to invalid channel | Passing a user ID to an API expecting a conversation ID, or using a conversation outside the current installation | Call `conversations.open` and use the returned `channel.id` |
| Message appears in the wrong place | Using a channel ID from another event or a stale mapping | Check `team_id`, installation, and destination mapping |
| Unable to read thread | Wrong `thread_ts` or mismatched channel | Use the conversation ID and root timestamp pair from the same message |
| `chat.postEphemeral` not visible | User is not in the conversation, or `user` and `channel` are swapped | Pass the right channel ID and user ID; verify the user is present in the conversation as required by the API |
| Unable to open DM | Missing scope, wrong installation token, or user unavailable in workspace | Check scopes, installation, user status, and `conversations.open` response |

Do not handle every error by sequentially trying user ID, channel ID, or channel name. Random fallback probing increases requests, complicates tracing, and risks misdelivery. Validate identifier types against the endpoint contract before sending.

## 8. Testing User and Conversation Routing

Tests should verify that ID types flow accurately through every layer:

1. **In-channel event:** `event.user` is kept as the sender; `event.channel` is used to reply in the current conversation.
2. **Private DM:** the resolver calls `conversations.open` with the user ID and the sender uses the conversation ID from the response.
3. **Wrong ID type:** passing a conversation ID to `users.info` or a user ID to an endpoint accepting only conversations must be caught in unit tests.
4. **Multi-workspace:** the same user key in two different installations must select credentials and mappings for the matching workspace.
5. **Thread:** the `channel` and `thread_ts` pair must come from the same conversation.
6. **Ephemeral message:** the request contains the right conversation ID and user ID; verify the recipient has permission to view in the conversation.
7. **API failure:** when `conversations.open` or `chat.postMessage` returns `ok=false`, do not record the notification as successfully sent.
8. **Mapping cache:** expired or invalidated mappings are refreshed via the API instead of looping infinitely on an old ID.

In sender unit tests, mock `MethodsClient` to confirm `conversations.open` receives the user ID and `chat.postMessage` receives the conversation ID from the response. Do not assert only on message text; assert the exact routing arguments. In integration tests, use a test workspace and a bot user with appropriate permissions, avoiding test notifications in production channels.

## 9. Key Principles to Remember

User ID answers "who is the recipient or actor?". Conversation ID answers "which conversation does the message belong to?". An event can include both because Slack needs to represent both the sender and where the action took place. For DMs, use the user ID to open or resolve the conversation, then use the conversation ID returned by Slack for conversational operations. When working with threads, add the root timestamp within that exact conversation.

Keep `team_id`, `user_id`, `conversation_id`, and `thread_ts` separate in your data model, and select credentials per installation. This helps Java/Spring route notifications to the right recipients via the Slack Web API or Slack SDK, preserve workspace context, and reduce bugs caused by mixing up ID types.
