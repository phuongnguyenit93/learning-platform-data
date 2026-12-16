# Thread Replies via `thread_ts` and Requiring the Parent Message Timestamp

Incoming Webhooks can post a new message into a Slack thread if the payload contains a valid **thread_ts** field. This value must be the timestamp of the root message in the thread, commonly referred to as the parent message's timestamp. Because a webhook URL is bound to one channel, the parent message must also reside in that exact channel.

What must be prepared before sending is knowing the exact timestamp of the parent message. An Incoming Webhook does not return the timestamp of the newly created message in its standard success response. If the application itself creates the root message using a webhook, it needs another way to obtain and store the timestamp before sending replies. Without a reliable timestamp, you cannot identify the right thread solely from a user ID, channel name, or message text.

## 1. What Is `thread_ts`?

Every Slack message has its own timestamp, typically represented as a string consisting of seconds and a fractional part, for example **1712345678.000100**. This timestamp is commonly called **ts**.

- A root message in a channel has its own **ts**.
- A reply message in a thread has its own **ts** and a **thread_ts** field pointing to the root message.
- When posting another reply into the same thread, use the root message's timestamp as **thread_ts**.

For example, suppose the root message has **ts = 1712345678.000100**. The first reply may have a different **ts**, yet subsequent replies still use **thread_ts = 1712345678.000100**. Do not use the previous reply's timestamp as `thread_ts` if the goal is to continue the same original thread.

~~~mermaid
flowchart TB
    R["Root message<br/>ts = 1712345678.000100"]
    R --> A["Reply 1<br/>thread_ts = root ts"]
    R --> B["Reply 2<br/>thread_ts = root ts"]
    R --> C["Reply 3<br/>thread_ts = root ts"]
~~~

A Slack thread is a collection of replies attached to a root message. Do not treat the latest reply as the parent of the next reply. Keep the root timestamp as the thread identifier throughout the event's lifecycle.

## 2. Incoming Webhook Payload for Sending a Reply

With Incoming Webhooks, place **thread_ts** directly in the JSON body alongside the message content:

~~~json
{
  "text": "Đã nhận sự cố và đang kiểm tra nguyên nhân.",
  "thread_ts": "1712345678.000100"
}
~~~

Send the payload to the webhook URL configured for the channel containing the root message:

~~~bash
curl -X POST \
  -H 'Content-Type: application/json' \
  --data '{
    "text": "Đã nhận sự cố và đang kiểm tra nguyên nhân.",
    "thread_ts": "1712345678.000100"
  }' \
  "$SLACK_WEBHOOK_URL"
~~~

In the payload, **thread_ts** is the exact timestamp string. Do not convert the timestamp to a floating-point number, round it, or reformat it, because the fractional digits carry message identification significance. Do not place `thread_ts` in the webhook's query string; send it inside the JSON body.

If **thread_ts** is omitted, the webhook creates a new top-level channel message instead of replying in a thread. If the timestamp does not exist, does not belong to the webhook's channel, or is rejected by Slack, the request may fail. Inspect the response and verify both channel and timestamp before retrying.

## 3. Conditions for Replying to the Right Thread

Before calling the webhook, the application must satisfy all of the following conditions:

1. It has the right webhook URL for the intended environment and channel.
2. It knows the timestamp of the root message, not the timestamp of an arbitrary reply.
3. The root message resides in the channel bound to the webhook URL.
4. The timestamp is stored and transmitted as an unmodified string.
5. Recipients and reply content types have been checked against notification policy.

Incoming Webhooks do not permit picking an arbitrary channel in the payload. If the root message lives in another channel, use the webhook bound to that channel or choose the Slack Web API with the corresponding channel ID. You cannot use channel A's webhook to reply to a thread in channel B.

Additionally, the timestamp must belong to a message accessible to the application in that workspace. Do not pair a timestamp from one workspace with a webhook from another workspace. When a system serves multiple workspaces, store the workspace/team ID, channel ID, and thread timestamp together in the same reference record.

## 4. Where to Obtain the Root Message Timestamp

### Approach 1: Create the Root Message Using the Slack Web API

This is the simplest and most reliable approach when the application needs to initiate threads proactively. Call **chat.postMessage** to post the root message. The success response contains the **ts** of the newly created message. Persist this value alongside the business event ID and channel ID.

When a reply is needed, you can use an Incoming Webhook bound to the same channel and pass the saved timestamp as **thread_ts**. Or continue using **chat.postMessage** with the channel ID and `thread_ts`.

~~~java
ChatPostMessageResponse root = methods.chatPostMessage(request ->
    request.channel(channelId)
        .text("Sự cố thanh toán đã được ghi nhận.")
);

if (!root.isOk() || root.getTs() == null) {
    throw new SlackDeliveryException("Unable to create Slack thread root");
}

String rootTs = root.getTs();
// Persist rootTs together with eventId, workspaceId and channelId.
~~~

Do not write timestamps to logs as sensitive identifiers if policy restricts conversation metadata. Typically, storing it in the notification delivery state record with appropriate access controls is sufficient.

### Approach 2: Receive the Timestamp from a Message Event

If the root message was created by a user or another integration, the Slack Events API can deliver a message event containing **channel**, **ts**, and sometimes **thread_ts**. The application must subscribe to the appropriate events, have channel access permissions, and verify requests/events per Slack guidelines.

If the event is a root message, use its **ts** field as the root timestamp. If the event is a reply inside a thread, use the event's **thread_ts** to reference the root message. Do not assume every message posted by the app itself via webhook will be echoed back as an event; verify your integration's event behavior and prepare an alternative lookup path.

### Approach 3: Query Channel History

If the channel ID is known and the application has permission to read the corresponding history, it can call **conversations.history** to find the root message and extract its **ts** field. Filter using sufficiently reliable criteria such as an event ID in metadata, a unique correlation marker, or a known time window. Do not pick a message solely because its text matches, as multiple messages may have identical text.

Reading channel history requires appropriate scopes and permissions. For public channels, scopes typically involve **channels:history**; for private channels, typically **groups:history**. The token must also have access to the channel. Request history-reading scopes only when the application genuinely needs lookup capabilities.

### Persist the Timestamp Immediately Upon Receipt

Do not wait until a reply is needed to figure out how to guess a timestamp. As soon as you receive a timestamp from an API response or verified event, persist it alongside the event identifier:

| Stored Field | Meaning |
|---|---|
| **workspaceId** | Workspace containing the message |
| **channelId** | Channel containing the root message |
| **eventId** | Stable business event ID |
| **rootTs** | Timestamp of the root message, used as `thread_ts` |
| **createdAt** | Time the application recorded the reference |
| **status** | Notification delivery or update status |

Store **rootTs** as a string. If the system receives a reply event, normalize the reference to the root timestamp before persisting: use **thread_ts** when present; otherwise, use the root message's **ts**.

## 5. You Cannot Get the Timestamp from an Incoming Webhook Response

When an Incoming Webhook succeeds, Slack normally returns HTTP 200 with the body **ok**. This response does not provide a **ts** field like **chat.postMessage** does. Therefore, merely saving the HTTP 200 result is insufficient to learn the root message's timestamp.

If the application needs to open a thread and reply later, there are three design options:

- Use **chat.postMessage** to create the root message and save **ts** from the response.
- Use an Incoming Webhook to create the root message, then query channel history with appropriate read permissions and a stable correlation key.
- Receive the timestamp from an event or another system that already knows the exact root message, and save the reference before sending replies.

Do not use the timestamp of when the application sent the request as **thread_ts**. System clock time and Slack-assigned message timestamps are not the same identifier. Likewise, do not infer timestamps from message ordering or message content.

## 6. Integrating Replies with Spring `RestClient`

If the webhook URL is configured in Spring, you can post a reply with a payload containing both **text** and **thread_ts**. Example:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class SlackWebhookThreadSender {
    private final RestClient client;
    private final URI webhookUrl;

    public SlackWebhookThreadSender(
            RestClient.Builder builder,
            SlackProperties properties) {
        this.client = builder.build();
        this.webhookUrl = properties.webhookUrl();
    }

    public void reply(String rootTs, String text) {
        if (rootTs == null || rootTs.isBlank()) {
            throw new IllegalArgumentException("Root message timestamp is required");
        }
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Message text must not be blank");
        }

        client.post()
            .uri(webhookUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of(
                "text", text,
                "thread_ts", rootTs
            ))
            .retrieve()
            .toBodilessEntity();
    }
}
~~~

The example assumes **SlackProperties** is bound from secure configuration and **webhookUrl** points to the channel containing the root message. **RestClient** throws exceptions on unsuccessful HTTP responses under default settings. In production, normalize errors, log status codes and sanitized responses, and never log webhook URLs or sensitive payloads.

Before calling **reply**, the routing layer must verify that the thread record belongs to the right workspace and channel for the webhook being used. Never allow callers to pass an arbitrary **rootTs** from an external request.

## 7. Block Kit in Thread Replies

Incoming Webhooks can post Block Kit payloads into a thread by combining **blocks** with **thread_ts**. Example:

~~~json
{
  "text": "Cập nhật xử lý sự cố",
  "thread_ts": "1712345678.000100",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Trạng thái:* Đã xác định nguyên nhân\n*Tiếp theo:* Đang triển khai bản sửa."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "mrkdwn",
          "text": "Event: incident-482 · Environment: staging"
        }
      ]
    }
  ]
}
~~~

Keep **text** as fallback content so notifications retain context when clients do not fully display blocks. Use **plain_text** for untrusted data; use **mrkdwn** only after sanitizing input content. Do not place tokens, personal data, or sensitive internal details into threads just because threads feel less visible than the main channel.

## 8. Designing Thread Lifecycles for Business Events

An incident can generate multiple updates: detection, assignment, root-cause identification, remediation, and closure. Rather than posting a top-level channel message for every update, post one root message and send subsequent changes into the same thread.

Recommended flow:

1. Receive a new event and generate a stable **eventId**.
2. Select an allowlisted channel for the event type.
3. Post the root message and capture **ts**, or obtain a verified timestamp from another source.
4. Persist the **channelId + rootTs** pair with the event ID.
5. On each update, load the thread reference from the data store and verify workspace/channel.
6. Post a reply with **thread_ts = rootTs**.
7. When the incident closes, post a final update and mark the thread as closed to further automated updates.

Do not create a new root message on each retry of the same event. If the root-creation request times out, Slack may have received the message even though the application received no response. Reconcile before creating a new root to avoid spawning two threads for one incident.

If multiple workers can update the same event, use locking or controlled state updates so multiple roots are not created concurrently. Persist delivery state and correlation IDs to handle cases where a worker crashes between sending and recording the outcome.

## 9. Common Errors When Sending Thread Replies

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Reply appears as a new top-level channel message | Payload is missing **thread_ts** or the field was serialized incorrectly | Inspect JSON body and timestamp data type |
| Slack rejects the thread reply | Timestamp does not exist, wrong channel, or wrong workspace | Cross-check **rootTs**, channel ID, and webhook URL |
| Reply lands in a different thread | Used the previous reply's timestamp instead of the root timestamp | Normalize to the parent message's **thread_ts** |
| Webhook succeeds but app lacks the root timestamp | Incoming Webhook does not return **ts** in standard success responses | Obtain timestamp via Web API, events, or a verified source |
| Reply sent to the wrong environment | Webhook secret or thread reference used across environments | Isolate configurations and reference records by workspace/environment |
| Duplicate replies sent | Timeout after Slack accepted the message, or stateless retries | Use event IDs, persist state, and reconcile before retrying |

On failure, check the HTTP response and Slack's response content. Do not infinitely retry an invalid timestamp or nonexistent thread. If a reference cannot be verified, transition the event to a needs-attention state instead of accidentally posting a top-level channel message.

## 10. Rate Limits and Retries

Posting replies is still subject to Slack rate limits. When receiving HTTP 429, read **Retry-After** and wait at least as long as Slack requests. For connection errors or HTTP 5xx, use exponential backoff with jitter and a maximum attempt limit.

Persist state for each update:

- **pending**: reply request created but not yet sent.
- **sent**: Slack confirmed successful delivery.
- **retrying**: transient error with attempts remaining.
- **failed**: unrecoverable error or attempts exhausted.

A timeout after sending is an uncertain outcome: Slack may have created the reply while the client never received the response. Retries cannot be assumed universally safe. Attach a unique update ID in content or suitable metadata to aid reconciliation, check thread state before resending if needed, and avoid creating duplicate content.

## 11. Testing Thread Replies

Test with a mock HTTP client first, then use a test channel to confirm real behavior:

1. Payload contains accurate **thread_ts** and Slack places the reply in the right thread.
2. Payload without **thread_ts** creates a new top-level channel message.
3. Timestamp is preserved as a string without precision loss.
4. A previous reply's timestamp is never mistakenly used as the root timestamp.
5. A webhook bound to a different channel is rejected for the current thread.
6. Without a root timestamp, the application refuses to send a reply and records the reason.
7. HTTP 429 is handled according to **Retry-After**.
8. HTTP 4xx from bad timestamps or permissions is not retried infinitely.
9. Post-send timeouts are recorded as unknown state for reconciliation.
10. Logs contain no webhook URLs or sensitive content.

In a test workspace, create a root message, capture its timestamp from the Web API response or a verified source, then post a reply via webhook and confirm it appears beneath the parent message. Also verify that a second reply still uses the root timestamp, not the first reply's timestamp.

## 12. Pre-Send Thread Reply Checklist

- [ ] Exact timestamp of the root message has been obtained.
- [ ] Timestamp is stored and transmitted as an unmodified string.
- [ ] Root message is verified to belong to the right workspace and channel.
- [ ] Webhook URL is bound to the exact channel containing the root message.
- [ ] Payload includes **thread_ts** in the JSON body.
- [ ] Subsequent replies continue referencing the root message timestamp.
- [ ] Application has a strategy to obtain the timestamp when roots are created via webhook.
- [ ] Delivery state, deduplication, and bounded retries are in place.
- [ ] Replies and error cases have been tested in a sandbox channel.
- [ ] Webhook URLs and sensitive data are not written to logs.

Thread replies work properly only when the application holds a reliable root message reference. Obtain the timestamp from a Web API response, verified event, or authorized history query, persist it alongside the workspace and channel, and only then send **thread_ts** through an Incoming Webhook.
