# Sending Parent Messages and Thread Replies with thread_ts

In a Slack notification system for Java/Spring, an alert often requires an initial parent message and multiple follow-up replies to provide progress updates. Slack organizes these replies into a **thread**. When sending a reply, the application passes the timestamp of the parent message in the **thread_ts** field.

Threads group related updates into the same conversation, keeping the main channel easy to follow. To use them properly, you must distinguish between the channel ID, message timestamp, and thread timestamp; persist the timestamp returned by Slack; and always point replies back to the parent message.

## 1. Message structure in a Slack thread

A thread consists of one **parent/root message** and zero or more **replies**.

Example:

~~~text
#support-alerts

[10:15] Bot: Incident INC-2026-031 has been opened.
        ├── [10:18] Bot: Confirmed database connection error.
        ├── [10:22] Bot: Operations team is investigating.
        └── [10:35] Bot: Service has recovered.
~~~

The parent message appears in the channel. Replies are grouped beneath that message. A Slack thread is not a multi-level nested conversation tree: a subsequent reply still attaches to the parent message, not to the immediately preceding reply.

Slack uses two key fields:

| Field | Meaning |
|---|---|
| **ts** | Timestamp uniquely identifying the current message itself |
| **thread_ts** | Timestamp of the parent message that the reply belongs to |

For a parent message, Slack returns **ts** and usually does not include **thread_ts**. For a reply, **ts** is the reply's own timestamp, while **thread_ts** is the timestamp of the parent message.

Illustrative example:

~~~json
{
  "type": "message",
  "user": "U012ABCDEF",
  "channel": "C012ABCDEF",
  "ts": "1730000000.000100",
  "text": "Incident INC-2026-031 has been opened."
}
~~~

A reply in the thread can have the following structure:

~~~json
{
  "type": "message",
  "user": "U012ABCDEF",
  "channel": "C012ABCDEF",
  "ts": "1730000120.000200",
  "thread_ts": "1730000000.000100",
  "text": "Confirmed database connection error."
}
~~~

In this example, **1730000000.000100** is the timestamp of the parent message. The reply has its own timestamp of **1730000120.000200**, while its **thread_ts** field still points to the parent message.

Do not use the channel ID in place of **thread_ts**. The channel ID identifies where to send; **thread_ts** identifies the parent message within that channel.

## 2. Creating the parent message with chat.postMessage

To start a thread, first send a normal message using the **chat.postMessage** Web API. Use a bot token with the **chat:write** scope and ensure the bot has access to the target channel.

Example using the Slack Java SDK:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackThreadService {
    private final MethodsClient methods;

    public SlackThreadService(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public String createParentMessage(String channelId, String text)
            throws Exception {

        ChatPostMessageResponse response = methods.chatPostMessage(request ->
            request.channel(channelId)
                .text(text)
        );

        if (!response.isOk() || response.getTs() == null) {
            throw new IllegalStateException(
                "Slack could not create parent message: " + response.getError()
            );
        }

        return response.getTs();
    }
}
~~~

The value returned from **response.getTs()** is the timestamp of the newly created message. The application must persist this value to use as **thread_ts** when sending replies.

At a minimum, you should store the following information:

- Workspace ID to distinguish workspaces.
- Channel ID to identify the conversation.
- Parent message timestamp to identify the thread.
- Business reference or incident ID to link with the internal event.
- Delivery status and message creation time.

Slack timestamps are strings with a fractional part. Store them as a **String** or a data type that preserves the exact value; do not convert to `double`, do not round, and do not generate timestamps yourself. Converting to a floating-point number can lose the precision Slack needs to locate the exact message.

## 3. Sending a reply with thread_ts

Once you have the parent message timestamp, pass it in the **thread_ts** field of the **chat.postMessage** request.

~~~java
public String replyInThread(
        String channelId,
        String parentTs,
        String text
) throws Exception {

    ChatPostMessageResponse response = methods.chatPostMessage(request ->
        request.channel(channelId)
            .text(text)
            .threadTs(parentTs)
    );

    if (!response.isOk() || response.getTs() == null) {
        throw new IllegalStateException(
            "Slack could not send thread reply: " + response.getError()
        );
    }

    return response.getTs();
}
~~~

The values must match:

- **channelId** is the channel containing the parent message.
- **parentTs** is the **ts** field returned by Slack when the parent message was created.
- **text** is the reply content.

Do not pass the previous reply's timestamp into **thread_ts** to create a nested sub-thread. Every reply in the same thread points to the parent message timestamp.

Example business flow:

1. The service detects an incident and sends the parent message.
2. Slack returns the parent timestamp.
3. The application stores the parent timestamp along with the incident ID.
4. When an update occurs, the application loads the parent timestamp from the data store.
5. The application calls **chat.postMessage** with **thread_ts** set to the parent timestamp.
6. Slack displays the reply inside the original incident's thread.

You should persist the timestamp immediately after the parent message is created successfully. If you only store the content without saving the channel ID and timestamp, the application will have difficulty sending updates to the right thread.

## 4. Choosing whether to broadcast a reply to the channel

By default, a reply is displayed inside the thread. If you want a reply to also appear in the main channel, Slack supports setting the **reply_broadcast** field to **true** for appropriate replies.

Example payload:

~~~json
{
  "channel": "C012ABCDEF",
  "text": "The incident has been resolved.",
  "thread_ts": "1730000000.000100",
  "reply_broadcast": true
}
~~~

With the Slack Java SDK, you can configure the corresponding property on the request:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request ->
    request.channel(channelId)
        .text("The incident has been resolved.")
        .threadTs(parentTs)
        .replyBroadcast(true)
);
~~~

Only enable broadcast when the information needs to be visible in the channel without opening the thread. For example, an update that an incident has recovered may need to appear in the main channel. Minor technical updates, additional logs, or internal discussions should stay in the thread to reduce noise.

A broadcast reply does not create a new parent message for another thread. It remains a reply to the chosen thread while being displayed more broadly according to Slack's rules.

Do not use broadcast as the default for every reply. For an alerting system, classify severity levels and only broadcast milestones that matter to the entire channel.

## 5. Reading thread contents with conversations.replies

When you need to reconstruct an incident's history, synchronize state, or display the full discussion in a thread, use **conversations.replies**. The request requires the channel ID and the timestamp of the parent message:

~~~http
GET https://slack.com/api/conversations.replies
Authorization: Bearer <SLACK_BOT_TOKEN>
Content-Type: application/x-www-form-urlencoded

channel=C012ABCDEF&ts=1730000000.000100
~~~

The response contains the parent message and the replies the token has permission to view. Depending on the conversation type, the app needs the corresponding history-reading scope, for example:

| Conversation type | Commonly used history scope |
|---|---|
| Public channel | `channels:history` |
| Private channel | `groups:history` |
| 1:1 DM | `im:history` |
| Group DM | `mpim:history` |

Exact scopes also depend on the token type, conversation type, and app permissions. The bot must have access to the conversation; history scopes do not automatically add the bot to private channels.

Slack paginates results. When the response includes **response_metadata.next_cursor**, the application must make subsequent calls with that cursor to retrieve the remaining pages. Do not assume a single response always contains the entire thread, especially when the thread has many replies.

Example using the Slack Java SDK:

~~~java
import com.slack.api.methods.response.conversations.ConversationsRepliesResponse;

public ConversationsRepliesResponse getThread(
        String channelId,
        String parentTs
) throws Exception {

    ConversationsRepliesResponse response = methods.conversationsReplies(request ->
        request.channel(channelId)
            .ts(parentTs)
    );

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack could not read thread: " + response.getError()
        );
    }

    return response;
}
~~~

In practice, you must add a pagination loop if you want to load the entire thread. Note that **conversations.history** is used to retrieve messages of a conversation, whereas **conversations.replies** is used to retrieve the parent message and replies of a specific thread.

## 6. Sending replies into a thread when using Incoming Webhooks

An Incoming Webhook can also send a reply if the payload includes the **thread_ts** of a parent message in the channel attached to the webhook.

Example:

~~~json
{
  "text": "Completed the first verification step.",
  "thread_ts": "1730000000.000100"
}
~~~

The webhook still posts to the channel bound when the URL was created. **thread_ts** only identifies the thread within that channel; it does not allow changing the target channel.

There is one point to design upfront: a successful Incoming Webhook response is typically an `ok` body and does not provide the message timestamp like the **chat.postMessage** response does. If the application needs to create a parent message and then store its timestamp for sending many subsequent replies, the Web API is usually more convenient because the response returns **ts**. If using a webhook, the application must have another reliable way to obtain the parent message timestamp, such as receiving a message event or fetching the message via an API with appropriate read permissions.

Do not infer the timestamp from the application's send time. System clock time and Slack timestamps do not necessarily match to the required precision.

## 7. Updating and deleting messages in the thread lifecycle

Beyond creating messages and replies, the system may need to update the status or delete a message previously sent by the bot.

### 7.1. Updating a message with chat.update

Use **chat.update** with the channel ID and the timestamp of the specific message to edit. If updating the parent message, use the parent message's timestamp. If updating a reply, use that reply's own timestamp.

~~~java
import com.slack.api.methods.response.chat.ChatUpdateResponse;

public void updateMessage(
        String channelId,
        String messageTs,
        String newText
) throws Exception {

    ChatUpdateResponse response = methods.chatUpdate(request ->
        request.channel(channelId)
            .ts(messageTs)
            .text(newText)
    );

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack could not update message: " + response.getError()
        );
    }
}
~~~

**thread_ts** is not the parameter that identifies the message to update. For **chat.update**, the **ts** field must be the timestamp of the specific message you want to modify.

A bot can usually only update messages posted by that same principal and remains subject to Slack's restrictions. Do not assume a bot can edit messages sent by other members.

### 7.2. Deleting a message with chat.delete

Use **chat.delete** with the channel ID and the timestamp of the message sent by the bot:

~~~java
import com.slack.api.methods.response.chat.ChatDeleteResponse;

public void deleteMessage(String channelId, String messageTs)
        throws Exception {

    ChatDeleteResponse response = methods.chatDelete(request ->
        request.channel(channelId)
            .ts(messageTs)
    );

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack could not delete message: " + response.getError()
        );
    }
}
~~~

Only delete messages when there is a clear business policy, such as retracting a test notification or removing an alert sent by mistake. Do not use deletion to hide incident history that must be retained for auditing processes.

### 7.3. Tracking changes from Slack

If the application needs to know when a message is edited or deleted by a user from a Slack client, you can subscribe to the Events API for the message event types appropriate to the conversation. Events such as `message_changed` and `message_deleted` help synchronize external state.

Only enable events and read scopes that are necessary if the business logic requires two-way synchronization. A service that only sends notifications and replies does not need to read full message history just to know whether a send request succeeded.

## 8. Storing thread identifiers in a Java/Spring application

You should maintain a record linking the business event to the Slack thread. Example data structure:

~~~sql
CREATE TABLE slack_notification_thread (
    id BIGINT PRIMARY KEY,
    workspace_id VARCHAR(32) NOT NULL,
    channel_id VARCHAR(32) NOT NULL,
    parent_ts VARCHAR(32) NOT NULL,
    business_reference VARCHAR(128) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    UNIQUE (workspace_id, business_reference)
);
~~~

Meaning:

- **workspace_id** prevents mixing up threads across workspaces.
- **channel_id** identifies the conversation containing the thread.
- **parent_ts** stores the parent message timestamp as a string.
- **business_reference** links to an incident, deployment, or support request.
- The unique constraint prevents a single business event from accidentally creating multiple parent threads under duplicate processing.

When creating a parent message, only persist the thread record after Slack returns success with a timestamp. If the system uses an outbox, you can store a `PENDING` state first, then update the channel ID and parent timestamp upon successful delivery.

Do not use message content as the thread identifier key. Two incidents may have identical text while requiring two distinct threads.

## 9. Error handling and retries when sending to a thread

Common errors when working with threads:

| Symptom or error code | Possible cause | How to handle |
|---|---|---|
| `thread_not_found` | The timestamp does not point to a valid parent message in the channel | Check the stored channel ID and parent timestamp |
| `channel_not_found` | Wrong channel ID, channel was deleted, or app lacks access | Verify the channel and workspace |
| `not_in_channel` | Bot has not joined the target channel | Invite the bot to the channel according to workspace policy |
| `is_archived` | The channel has been archived | Confirm a replacement channel and update configuration |
| `missing_scope` | The token lacks the corresponding API permission | Add the required scope, reinstall the app, and update credentials |
| `cant_update_message` | The bot lacks permission to update that message or it does not belong to the current principal | Only update messages sent by the bot and verify the timestamp |
| `message_not_found` | The message was deleted or the timestamp is incorrect | Re-read thread state and decide whether to create a new notification |
| HTTP 429 or `ratelimited` | Request rate limit exceeded | Respect `Retry-After` and throttle the queue |

When Slack returns a permission error or identifier error, fix the configuration before retrying. Do not retry infinitely with the same invalid timestamp.

For HTTP 429 errors, read the **Retry-After** header and only retry after the duration specified by Slack. For network errors or timeouts, the delivery outcome may be uncertain: Slack may have received the message even though the application did not receive the response.

To reduce the risk of creating multiple parent threads for the same incident:

- Use a stable business reference.
- Persist delivery status per attempt.
- Only create a new parent when it is confirmed that no successful parent exists yet.
- Store the timestamp immediately upon receiving a successful response.
- On an ambiguous timeout, reconcile before creating a new parent.
- Include the incident code in the text so operators can spot duplicate notifications if any occur.

Do not mark a thread as created successfully solely because the client sent the request over the network. Only update the status to succeeded when a valid response containing the parent message timestamp is received.

## 10. Complete incident flow example

A notification flow can be organized as follows:

~~~text
1. Incident service detects an error
   |
   v
2. Create parent message in #support-alerts
   |
   v
3. Slack returns channel_id and parent_ts
   |
   v
4. Save incident_id -> workspace_id, channel_id, parent_ts
   |
   +--> 5a. Database error confirmed
   |        Send reply with thread_ts = parent_ts
   |
   +--> 5b. Operations team is handling it
   |        Send reply with thread_ts = parent_ts
   |
   +--> 5c. Service recovered
            Send reply with thread_ts = parent_ts
            Optionally broadcast reply if the whole channel needs to know
~~~

Example content:

- Parent: :warning: Incident INC-2026-031 — payment-api cannot connect to the database.
- Reply 1: Confirmed error on database cluster db-prod-02.
- Reply 2: Operations team is failing over traffic to the standby node.
- Reply 3: :white_check_mark: Service has recovered; continuing to monitor for 15 minutes.

All replies use the same parent timestamp. If recovery needs to be announced to the whole channel, only the final reply can use **reply_broadcast: true**. Intermediate updates stay in the thread so the main channel is not flooded with logs.

## 11. Pre-deployment testing checklist

Use a test workspace and test channel to verify:

1. Send a parent message via **chat.postMessage** and store the exact **ts** returned by Slack.
2. Send multiple replies with the same **thread_ts** and confirm they all appear in a single thread.
3. Verify replies use the parent message's timestamp, not the preceding reply's timestamp.
4. Attempt to send a reply with an invalid channel ID or non-existent timestamp and verify error handling.
5. Send a reply with **reply_broadcast: true** and confirm its display behavior in the channel.
6. Read a thread with **conversations.replies** and handle the cursor when the response is paginated.
7. Update a reply using that reply's own timestamp.
8. Delete a test message created by the bot and verify the parent is not deleted by mistake.
9. Verify the bot cannot post to a channel it does not have access to.
10. Simulate a timeout and confirm the application does not blindly create a duplicate parent.
11. Confirm logs record the channel ID, parent timestamp, and business reference without containing tokens.
12. Check that long notifications or frequent updates are grouped in a thread so the main channel remains easy to follow.

## 12. Design principles

Use **chat.postMessage** to create the parent message and retrieve **ts** from the response. Use **thread_ts** set to the parent message timestamp for every reply. Store the timestamp as a string along with the workspace ID, channel ID, and business reference for accurate routing.

Only broadcast a reply when the content needs to be seen in the main channel. Use **conversations.replies** when you need to read back a thread, and use **chat.update** or **chat.delete** with the message's own timestamp when managing its lifecycle. With Incoming Webhooks, you can send replies using **thread_ts**, but you need a reliable source for obtaining the parent message timestamp.

This design keeps alerts and progress updates in the right thread, reduces channel noise, avoids misdirected messages, and supports full traceability across the notification lifecycle.

## 13. Official references

- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [conversations.replies](https://docs.slack.dev/reference/methods/conversations.replies/)
- [chat.update](https://docs.slack.dev/reference/methods/chat.update/)
- [chat.delete](https://docs.slack.dev/reference/methods/chat.delete/)
- [Working with messages](https://docs.slack.dev/messaging/sending-and-scheduling-messages/)
- [Slack message formatting](https://docs.slack.dev/messaging/formatting-message-text/)
