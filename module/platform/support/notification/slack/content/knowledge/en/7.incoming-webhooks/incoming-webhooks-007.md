# Webhooks Do Not Directly Return the New Message Timestamp in the Standard Response

An Incoming Webhook is a simple way for a Java/Spring application to send notifications to a configured Slack conversation. After receiving a valid HTTP POST, Slack typically returns a successful HTTP status along with the text body `ok`. This standard response only confirms that the request was accepted; it does not return a message object, `channel_id`, or timestamp (`ts`) of the newly created message.

This detail directly shapes routing and thread design in `SUPPORT_NOTIFICATION_SLACK`. If an application needs to store a new message's timestamp in order to update or reference the message later, Incoming Webhooks do not supply that data immediately in the response. When a timestamp is reliably needed, prefer sending with the Slack Web API `chat.postMessage`, because its response includes message details and `ts`.

## 1. What Does the Standard Incoming Webhook Response Contain?

A webhook delivery request typically takes the form of an HTTP POST with a JSON payload. For example:

```http
POST /services/... HTTP/1.1
Host: hooks.slack.com
Content-Type: application/json

{"text":"Dịch vụ thanh toán đang gặp lỗi."}
```

When Slack accepts the notification, the response normally looks like:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

ok
```

The response does not contain a structure like this:

```json
{
  "ok": true,
  "channel": "C012CHANNEL",
  "ts": "1712345678.000100",
  "message": {
    "text": "Dịch vụ thanh toán đang gặp lỗi."
  }
}
```

This is merely an illustrative example of the data shape an API returning a message object might provide; an Incoming Webhook does not return this JSON message object in its standard response.

Consequently, you cannot read `ts` from the `ok` body, cannot extract a channel ID from the response, and cannot rely on the webhook response to know the exact timestamp Slack assigned to the message. The receiving channel is already bound to the webhook URL in the Slack app configuration.

## 2. What Do `200 OK` and `ok` Confirm?

Upon receiving HTTP 200 with body `ok`, the application can mark the webhook request as accepted by Slack. This is useful for transport-level delivery status, yet it does not prove a user has read, seen, or acted on the alert. Visibility also depends on the channel, access permissions, Slack app status, and recipient experience.

Distinguish three states in the system:

| State | Meaning | Can It Be Concluded from the Webhook Response? |
|---|---|---|
| Request accepted | Slack returned a success response for the send attempt | Yes, when status and response body match expectations |
| Message has a specific timestamp | Has a `ts` identifying the message in the conversation | No, the standard response does not provide `ts` |
| Recipient read or acted | A user acknowledged the alert content | No, webhooks provide no read receipts or business confirmation |

In logs and metrics, use clear state names like `ACCEPTED_BY_SLACK` or `WEBHOOK_REQUEST_SUCCEEDED`. Avoid names like `MESSAGE_READ`, `ALERT_ACKNOWLEDGED`, or `DELIVERED_TO_USER` unless the application has separate signals proving them.

## 3. Handling the Response in Java/Spring

Applications should verify both HTTP status and response body. Do not treat every response that avoids throwing an exception as success; also never write the raw webhook URL to logs when handling errors.

Example using Java `HttpClient` and Jackson to build JSON:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

public class IncomingWebhookSender {
    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;

    public IncomingWebhookSender(HttpClient httpClient, ObjectMapper objectMapper) {
        this.httpClient = httpClient;
        this.objectMapper = objectMapper;
    }

    public void send(String webhookUrl, String text) throws Exception {
        String json = objectMapper.writeValueAsString(Map.of("text", text));

        HttpRequest request = HttpRequest.newBuilder(URI.create(webhookUrl))
            .timeout(Duration.ofSeconds(10))
            .header("Content-Type", "application/json; charset=utf-8")
            .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        boolean accepted = response.statusCode() == 200
            && "ok".equals(response.body().trim());

        if (!accepted) {
            throw new IllegalStateException(
                "Slack webhook request was not accepted; HTTP status="
                    + response.statusCode()
            );
        }
        // Thành công ở đây chỉ có nghĩa Slack đã chấp nhận request.
        // Incoming Webhook không trả về message timestamp.
    }
}
```

In a real application, `HttpClient` and `ObjectMapper` should be managed as shared dependencies. `webhookUrl` must be retrieved from a secret manager according to the selected destination. Exceptions or logs should record destination key, internal event ID, and HTTP status; never log the full URL, sensitive payloads, or responses containing configuration-exposing details.

If using the Slack SDK for Java, you can use its corresponding Incoming Webhook client to send payloads. Whether using an SDK or a direct HTTP client, the standard response limitation remains identical: there is no message timestamp to read from the response.

## 4. Why Is the Timestamp Important for Threads?

Slack identifies messages by their `ts` timestamp within the scope of a conversation. When creating a thread, `thread_ts` is usually the root message's timestamp. To post a reply to an existing thread, the application needs the conversation ID and the thread's root timestamp.

An Incoming Webhook can post a reply to a known thread if the payload contains a valid `thread_ts`. For example:

```json
{
  "text": "Kết quả kiểm tra ban đầu: đang xử lý.",
  "thread_ts": "1712345678.000100"
}
```

In this scenario, `thread_ts` must come from a pre-existing root message belonging to the exact conversation bound to the webhook. The webhook does not need to return a new timestamp to post a reply into that thread.

The problem arises when the Incoming Webhook itself creates a new root message and the application wants to use that newly created message as the parent for subsequent replies. The `ok` response does not include the root message's `ts`, leaving the application without the timestamp needed to anchor future thread replies. Guessing a timestamp from send time, taking a business event timestamp, or using the timestamp of the most recent message is unsafe.

```mermaid
flowchart TD
    A[App sends root message via Incoming Webhook] --> B[Slack returns HTTP 200 and body ok]
    B --> C[No message ts in response]
    C --> D{Need to reply to the newly created message?}
    D -->|No| E[Save request-accepted status]
    D -->|Yes| F[Need to obtain timestamp from another source]
    F --> G[Prefer chat.postMessage if ts is needed immediately]
    F --> H[Or query history with read permission and correlation key]
```

## 5. How to Obtain the Timestamp When Business Logic Needs It

### Approach 1: Use `chat.postMessage` to Create the Root Message

This is the preferred option when the application needs threads, message updates, permalinks, or exact references to newly posted messages. The `chat.postMessage` method returns a response containing `channel` and `ts` on success. The application saves both values for subsequent operations.

Example:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackThreadPublisher {
    private final MethodsClient methods;

    public SlackThreadPublisher(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public MessageReference publishRoot(String channelId, String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk() || response.getTs() == null) {
            throw new IllegalStateException(
                "Slack chat.postMessage failed: " + response.getError()
            );
        }

        return new MessageReference(response.getChannel(), response.getTs());
    }

    public void reply(MessageReference root, String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(root.channelId())
            .threadTs(root.timestamp())
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack thread reply failed: " + response.getError()
            );
        }
    }

    public record MessageReference(String channelId, String timestamp) {}
}
```

The example assumes `MethodsClient` was initialized with a bot token from the right installation and the token holds the `chat:write` scope. The business layer must persist `MessageReference` alongside tenant/workspace and internal event ID to avoid picking the wrong channel or token during asynchronous processing.

### Approach 2: Query Conversation History After Sending the Webhook

If the system is forced to use an Incoming Webhook to create the message, it can query conversation history via the Web API after sending to locate the newly posted message. This requires a token with appropriate history-reading scopes and access to the target conversation. The application must already know the conversation ID, as the webhook response does not return it.

To match safely, embed a unique correlation key into the message content or structure in a manner consistent with user experience, then search for the message carrying that key within the relevant time window. Accept the result only when exactly one matching message is found; if zero or multiple matches appear, mark the state unknown and handle it through operational procedures. Do not search solely by generic text, do not assume the latest message in history came from the just-sent request, and do not pick whichever timestamp is closest to the system clock.

This fallback approach adds substantial complexity: handling pagination, indexing delays before messages appear in history, read permissions, duplicate messages, and concurrent messages from other users or bots. If obtaining timestamps is a core product requirement, using the Web API from the start is simpler and more reliable.

### Approach 3: Receive the Timestamp from a Suitable Slack Event

An application subscribed to the Events API with permission to receive message events can receive an event containing `channel` and `ts` when Slack emits the message. That event can be used to link the message to a business event if a sufficiently reliable correlation key exists.

However, do not assume every message created by a webhook will be delivered to your handler as expected, or that the event will arrive before the sending flow needs the timestamp. You must verify subscriptions, scopes, message event subtypes, conditions for receiving bot messages, and duplicate-event protection. This is an event-driven architecture that must be tested separately, not a drop-in field missing from the webhook response.

## 6. Storing Message References in Proper Context

Once you have a timestamp from the Web API or a reliable reconciliation source, never store `ts` alone as a global key. A timestamp is meaningful only within its corresponding conversation. An internal message reference record might include:

| Field | Meaning |
|---|---|
| `installationId` | Slack installation used to send or receive the message |
| `teamId` | Workspace containing the conversation, if applicable |
| `channelId` | Conversation ID containing the message |
| `messageTs` | Timestamp of the referenced message |
| `rootThreadTs` | Timestamp of the root message if the message belongs to a thread |
| `eventId` | Business event ID used for internal correlation |
| `deliveryMethod` | `INCOMING_WEBHOOK` or `WEB_API` |

If the message is a root, `rootThreadTs` can equal `messageTs`. If the message is a reply, store the reply's timestamp and the thread's root timestamp according to business needs. Before calling `chat.update` or posting a reply, verify that `channelId`, `messageTs`, and installation belong to the same context.

Do not use system clock time like `Instant.now()` as a substitute for Slack's `ts`. The time the application starts sending, the time the HTTP response arrives, and the timestamp Slack assigns to the message are distinct points in time. Network latency, queues, and concurrent messages make such guesswork prone to targeting the wrong message.

## 7. Handling Timeouts and Retries Without a Timestamp

Not having a timestamp in the response also makes timeout handling critical. If an application sends a request and the connection times out before receiving a response, two possibilities exist: Slack never received the request, or Slack received and posted the message while the response failed to reach the application. In the second case, a blind retry can create duplicate messages.

Classify scenarios appropriately:

- **HTTP 200 and body `ok`:** mark the request accepted by Slack; there is no `ts` to save.
- **HTTP 429:** honor `Retry-After` if supplied by the response, schedule bounded retries, and avoid bursty resends.
- **HTTP 5xx or network error:** apply backoff with jitter and cap attempt counts; for uncertain timeouts, record status `UNKNOWN` so reconciliation can happen before resending.
- **HTTP 4xx from payload or URL:** fix configuration or payload; do not infinitely retry an unrecoverable error.
- **Revoked or invalid webhook:** handle as a credential/destination error, updating the secret or configuration through administrative procedures.

An internal outbox with a unique `eventId` prevents the application from spawning multiple delivery jobs for the same business event. However, an outbox does not automatically make Incoming Webhooks idempotent on Slack's side. When the outcome of a send attempt is unclear, reconcile using a correlation key or escalate to manual handling before retrying if duplicates carry significant impact.

## 8. Choosing a Delivery Method Based on Timestamp Needs

| Requirement | Incoming Webhook | Slack Web API `chat.postMessage` |
|---|---|---|
| Send fixed notifications to a configured destination | Suitable | Suitable |
| Only need to know Slack accepted the request | Suitable | Suitable |
| Obtain `channel` and `ts` directly from response | Not supported in standard response | Yes |
| Create root message and save it for replies/updates | Requires extra lookup | Directly suitable |
| Reply to a thread with known `thread_ts` | Can send if webhook and payload support it | Yes |
| Need multiple API methods or message management | Limited | Better fit |

If the application only posts standalone alerts without needing later updates or message linking, Incoming Webhooks remain a lean choice. If business workflows require threads, updates, permalinks, or exact message reference storage, use the Web API to post root messages and receive `ts` immediately in the response.

## 9. Implementation Checklist

Before releasing a notification delivery flow, confirm the following:

1. Check success based on both HTTP status and response body per the webhook contract.
2. Do not look for or parse `ts` from the `ok` body; standard responses do not contain message timestamps.
3. Record `ACCEPTED_BY_SLACK` separately from whether users read or acknowledged the alert.
4. Store destination keys and configured workspace/channel on the application side; do not expect webhook responses to return channel IDs.
5. If timestamps are needed immediately, post root messages via `chat.postMessage` and persist both `channel` and `ts`.
6. If querying history or consuming Events API to retrieve timestamps, use correlation keys, verify permissions, and handle non-unique matches.
7. Only use known `thread_ts` values belonging to the right conversation; never synthesize timestamps from the system clock.
8. Classify errors, honor `Retry-After`, cap retries, and handle uncertain timeout outcomes to reduce duplicate messages.
9. Mask webhook URLs and sensitive content in logs; do not include credentials in exceptions or telemetry.
10. Test success cases, HTTP errors, post-send timeouts, duplicate messages, missing lookup matches, and cross-conversation thread errors.

Incoming Webhooks fit simple outbound notifications, yet their standard response only reports that Slack accepted the request. Whenever an application needs to identify newly posted messages by timestamp for tracking or follow-up threads, design timestamp retrieval through the Web API or a controlled correlation mechanism.
