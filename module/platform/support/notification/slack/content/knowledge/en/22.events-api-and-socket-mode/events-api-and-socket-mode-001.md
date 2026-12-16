# Receiving Events to Support Replies, Interaction Tracking, or Notification Lifecycle

## 1. Role of the Events API in a Notification System

Slack Web API and Incoming Webhooks help an application **send** notifications. Events API and Socket Mode help an application **receive** events occurring in Slack to respond or update business state.

With `SUPPORT_NOTIFICATION_SLACK`, events can support flows such as:

- Receiving operator replies in an incident thread.
- Tracking reactions used as acknowledgment or assignment signals.
- Detecting when a message has been edited or deleted if business logic requires synchronization.
- Collecting the `channel` and `ts` of a message that appears after a scheduled message is posted.
- Responding when the application is mentioned in a channel.
- Updating the notification lifecycle when a user performs a designed interaction.

The Events API is the mechanism for receiving events from Slack. It does not replace `chat.postMessage`, `chat.scheduleMessage`, or Incoming Webhooks for sending content. An application typically uses both directions: receiving events, processing business logic, and then calling the Web API to respond.

## 2. Distinguishing Events API, Socket Mode, and Interactivity

Slack sends several types of payloads into an application. You need to choose the right mechanism for each type of interaction:

| Mechanism | Data Received | Connection | When to Use |
|---|---|---|---|
| Events API over HTTP | Event callbacks and URL verification | Slack sends an HTTP POST to a public Request URL | The application has an HTTPS endpoint that receives requests from Slack |
| Socket Mode | Event envelopes and certain interaction payloads | The application opens an outbound WebSocket to Slack | The environment cannot expose a public Request URL or wants to receive payloads over WebSocket |
| Interactivity Request URL | Button clicks, menu selections, dialog/modal submissions, and interaction payloads | Slack sends interaction requests to a configured endpoint; Socket Mode can also receive interactive payloads | The application needs to handle actions from Block Kit or slash commands |

Events API and Socket Mode are two ways of receiving data from Slack. Socket Mode delivers events over WebSocket; it does not turn events into another message-sending API. Interactivity has its own payload and response deadline; if using Socket Mode, interactive payloads are delivered via envelopes and must also be acknowledged on time.

Do not treat a user clicking a Button as a `message` event. A button click is an interactive payload; a message event typically reflects content or changes in a conversation.

## 3. Choosing Event Subscriptions Based on Business Needs

An application only receives events that are subscribed to and have the appropriate permissions. Start from the business question, then select the event type and minimal OAuth scopes.

| Need | Common Event Type | Meaning |
|---|---|---|
| User mentions the application | `app_mention` | The application is mentioned in a conversation it has access to |
| Monitor messages in public channels | `message.channels` | Receive message events in public channels according to the app's permissions |
| Monitor messages in private channels | `message.groups` | Receive message events in private channels the app has access to |
| Monitor DMs | `message.im` | Receive message events in appropriate direct messages |
| Monitor reactions | `reaction_added`, `reaction_removed` | Detect when a reaction is added or removed |
| Monitor members joining a channel | `member_joined_channel` | Update membership context if the application needs it |

The list above is only an example. Event names and scopes must be cross-checked against the conversation type, token type, and Slack app version. Do not subscribe to every event just because you can; every subscription increases traffic, the scope of data the application receives, and data protection responsibilities.

## 4. Configuring Event Subscriptions in a Slack App

General configuration workflow:

1. Open the Slack app configuration and enable **Event Subscriptions**.
2. Choose a Request URL if receiving events over HTTP; Slack will send a URL verification request.
3. Declare Bot Events or User Events matching the business requirements.
4. Add the corresponding OAuth scopes to the bot or user token.
5. Reinstall the app into the workspace if scope changes require reinstallation.
6. Invite the bot into channels to monitor if the event requires the app to be present in the conversation.
7. Send a test event from a development workspace and verify that the app receives the expected payload.

Common scopes include `app_mentions:read`, `channels:history`, `groups:history`, `im:history`, and `reactions:read`. These are examples for orientation; check Slack's event subscription reference table to confirm the exact scopes for your events and installation.

Bot tokens and app-level tokens have different roles. A bot token is typically used to call Web APIs such as `chat.postMessage`; an app-level token is used to establish a Socket Mode connection when granted the `connections:write` scope.

## 5. Event Callback Structure

When Slack sends an event over HTTP, the body is typically an envelope with `type = event_callback`. Abbreviated example:

```json
{
  "type": "event_callback",
  "team_id": "T012ABCDEF",
  "api_app_id": "A012ABCDEF",
  "event_id": "Ev0123456789",
  "event_time": 1797156000,
  "event": {
    "type": "message",
    "user": "U012ABCDEF",
    "channel": "C012ABCDEF",
    "text": "Checked and confirmed the issue is resolved.",
    "ts": "1797156000.000200",
    "thread_ts": "1797150000.000100"
  }
}
```

Notable fields:

| Field | Meaning |
|---|---|
| `type` | Envelope type, usually `event_callback` |
| `team_id` | Workspace originating the event |
| `api_app_id` | Slack app receiving the event |
| `event_id` | Unique ID of the event for deduplication |
| `event_time` | Time Slack dispatched the event, Unix seconds |
| `event` | Specific event content; schema varies by event type |
| `event_context` | Authorization/event context that may appear in the envelope |
| `authorizations` | Authorization information related to the app and conversation |

Not every event has `user`, `channel`, `text`, or `thread_ts`. For example, `reaction_added` has item and reaction structures; `app_mention` has message fields. Parse according to the event type and use an appropriate model instead of assuming every event is a message.

`event_id` is different from `event.ts`. `event_id` identifies an event dispatch at the Events API layer; `ts` identifies a Slack message if the event references a message. The two fields serve two separate purposes.

## 6. URL Verification and `challenge`

When first configuring a Request URL, Slack sends a request with `type = url_verification` and a `challenge` field. The endpoint must return the challenge value in the format Slack expects to prove that the application controls that URL.

Example request:

```json
{
  "type": "url_verification",
  "challenge": "sample-verification-value"
}
```

Example response:

```json
{
  "challenge": "sample-verification-value"
}
```

URL verification must also have its request signature verified like any other Slack request. Do not skip signature verification just because the payload is `url_verification`. After a valid challenge response, Slack can mark the Request URL as verified and begin sending event callbacks.

## 7. Verifying the Slack Signature Before Processing the Body

With Events API over HTTP, Slack signs requests using the app's signing secret. The application needs to check two headers:

- `X-Slack-Request-Timestamp`
- `X-Slack-Signature`

The signature is computed using HMAC SHA-256 over the base string:

```text
v0:{timestamp}:{raw_request_body}
```

Here `raw_request_body` must be the exact body bytes Slack sent. Do not parse JSON and re-serialize it before computing the signature, because field ordering, whitespace, and escaping may differ from the original body.

Verification workflow:

1. Read the timestamp and signature from the headers.
2. Reject invalid timestamps or timestamps too old/too far from the current clock; a commonly used window is 5 minutes.
3. Build the string `v0:timestamp:raw_body`.
4. Compute HMAC SHA-256 using the signing secret.
5. Prepend the `v0=` prefix to the hex digest.
6. Compare the expected signature and received signature using a constant-time comparison.
7. Only after the signature is valid should you parse the JSON and process the payload.

Java 17 verifier example:

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HexFormat;

public final class SlackSignatureVerifier {
    private final byte[] signingSecret;

    public SlackSignatureVerifier(String signingSecret) {
        this.signingSecret = signingSecret.getBytes(StandardCharsets.UTF_8);
    }

    public boolean isValid(String timestampHeader,
                           String signatureHeader,
                           byte[] rawBody) {
        if (timestampHeader == null || signatureHeader == null || rawBody == null) {
            return false;
        }

        final long requestTimestamp;
        try {
            requestTimestamp = Long.parseLong(timestampHeader);
        } catch (NumberFormatException invalidTimestamp) {
            return false;
        }

        long now = Instant.now().getEpochSecond();
        if (requestTimestamp < now - 300 || requestTimestamp > now + 300) {
            return false;
        }

        try {
            byte[] prefix = ("v0:" + timestampHeader + ":")
                .getBytes(StandardCharsets.US_ASCII);
            byte[] signedContent = new byte[prefix.length + rawBody.length];
            System.arraycopy(prefix, 0, signedContent, 0, prefix.length);
            System.arraycopy(rawBody, 0, signedContent, prefix.length, rawBody.length);

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));
            String expected = "v0=" + HexFormat.of().formatHex(
                mac.doFinal(signedContent)
            );

            return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.US_ASCII),
                signatureHeader.getBytes(StandardCharsets.US_ASCII)
            );
        } catch (Exception cryptoFailure) {
            throw new IllegalStateException("Unable to verify Slack signature", cryptoFailure);
        }
    }
}
```

The example uses Java 17 because of `HexFormat`. If the project uses an older Java version, replace it with an equivalent byte-array-to-hex-string conversion. In production, store the signing secret in a secret manager, and do not log secrets or sensitive raw bodies. Create a new `Mac` instance per request because `Mac` is stateful and should not be shared across threads.

## 8. Why Are Timestamp Freshness and Constant-Time Comparison Needed?

Checking HMAC alone is insufficient if old requests can be replayed. An attacker could capture a valid request and resend it verbatim if the application does not restrict request age. Checking the timestamp within a short window helps reduce replay risk.

Comparing signatures with `MessageDigest.isEqual` avoids standard string comparisons that can short-circuit at the first differing byte. This is a more suitable approach for authentication data.

Timestamp freshness does not replace deduplication. A valid event may be retried by Slack within a short period; the application still needs to use `event_id` to avoid processing business logic multiple times.

Do not use the legacy `token` field in the payload as an authentication mechanism instead of the signing secret. Use request signatures according to current Slack guidelines.

## 9. Receiving Events with a Spring Boot HTTP Endpoint

The endpoint needs to receive the raw body to verify the signature before parsing. Example controller structure:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

import java.io.IOException;
import java.util.Map;

@RestController
public class SlackEventsController {
    private final SlackSignatureVerifier verifier;
    private final ObjectMapper objectMapper;
    private final SlackEventInbox inbox;

    public SlackEventsController(
            SlackSignatureVerifier verifier,
            ObjectMapper objectMapper,
            SlackEventInbox inbox) {
        this.verifier = verifier;
        this.objectMapper = objectMapper;
        this.inbox = inbox;
    }

    @PostMapping(path = "/slack/events", consumes = "application/json")
    public ResponseEntity<?> receive(
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature,
            @RequestBody byte[] rawBody) throws IOException {

        if (!verifier.isValid(timestamp, signature, rawBody)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        JsonNode envelope = objectMapper.readTree(rawBody);
        String type = envelope.path("type").asText();

        if ("url_verification".equals(type)) {
            return ResponseEntity.ok(Map.of(
                "challenge", envelope.path("challenge").asText()
            ));
        }

        if ("event_callback".equals(type)) {
            String eventId = envelope.path("event_id").asText(null);
            if (eventId == null || eventId.isBlank()) {
                return ResponseEntity.badRequest().build();
            }

            // Persist to durable inbox before ACK; event_id has a unique constraint.
            inbox.acceptIfAbsent(eventId, rawBody);
            return ResponseEntity.ok().build();
        }

        // Valid payload but unsupported by the application: record and ACK,
        // avoiding asking Slack to retry an event type the application does not handle.
        return ResponseEntity.ok().build();
    }
}
```

`SlackEventInbox` is an application-built abstraction. `acceptIfAbsent` must persist the event to a database or durable broker and have a unique constraint on `event_id`. If durable storage fails, return a server error so Slack can retry instead of returning 200 and losing the event.

In the example, the body is read as `byte[]`; the verifier uses that exact content to compute the signature. Do not use a filter or middleware that parses and re-serializes JSON before the verifier receives the body. Appropriate request size limits and timeouts must be configured for the endpoint.

## 10. Acknowledge Within 3 Seconds

Slack requires the Events API endpoint to respond within about 3 seconds. If business processing takes longer, the request may time out and Slack will retry the event.

You should not execute tasks such as the following directly on the request thread:

- Calling multiple slow internal APIs.
- Running large analytical queries.
- Generating reports or processing files.
- Calling the Slack Web API and waiting for the response.
- Running a multi-step incident investigation workflow.

Instead, the endpoint should verify the signature, write the event to a durable inbox, and then return HTTP 200 immediately once the data is safely accepted. A background worker reads from the inbox and processes the business logic.

```mermaid
sequenceDiagram
    participant Slack
    participant API as Spring event endpoint
    participant DB as Durable inbox
    participant Worker
    Slack->>API: POST event callback
    API->>API: Verify signature and timestamp
    API->>DB: Insert event_id if absent
    DB-->>API: Commit
    API-->>Slack: HTTP 200 ACK
    Worker->>DB: Claim pending event
    Worker->>Worker: Process business logic
    Worker->>Slack: Call Web API if response is needed
```

ACKing after durable persistence avoids two risks: slow processing causing Slack retries, and ACKing before saving causing event loss if the process crashes. If using a broker, only ACK after the publish has been durably confirmed by the broker according to its configuration.

## 11. Slack Retries and Duplicate Event Handling

If Slack does not receive a successful response within the deadline, the endpoint may receive the same event again. Slack provides retry headers such as:

- `X-Slack-Retry-Num`: retry attempt sequence number.
- `X-Slack-Retry-Reason`: reason for the retry, such as timeout or HTTP error.

Slack may retry up to three times after the initial delivery when the endpoint times out or returns an unsuccessful response. Retries follow an escalating schedule, typically immediately, after about one minute, and after about five minutes. Do not rely on Slack's retries as the sole durable queue; verify current policy in the documentation and ensure resilience at the application layer.

An event callback has a unique `event_id`. Use it as the deduplication key:

```sql
CREATE TABLE slack_event_inbox (
    event_id       VARCHAR(120) PRIMARY KEY,
    team_id        VARCHAR(80),
    api_app_id     VARCHAR(80),
    event_type     VARCHAR(120),
    payload        JSONB NOT NULL,
    received_at    TIMESTAMPTZ NOT NULL,
    processed_at   TIMESTAMPTZ,
    status         VARCHAR(24) NOT NULL
);
```

When Slack retries the same event, `INSERT ... ON CONFLICT DO NOTHING` or an equivalent mechanism prevents creating a second inbox row. The endpoint still returns 200 for a previously recorded event because that delivery has already been accepted.

Do not use `ts` as the deduplication key for all events: multiple distinct events can reference the same message, such as reaction added and message changed. `event_id` is the key of the event delivery; `channel` and `ts` are references to the Slack object.

## 12. Separating Event Ingestion from Business Processing

An inbox/worker architecture can use the following statuses:

| Status | Meaning |
|---|---|
| `RECEIVED` | Event has been durably persisted |
| `PROCESSING` | Worker has claimed the event |
| `PROCESSED` | Business logic has completed |
| `RETRY_WAIT` | Business processing failed temporarily and is waiting for retry |
| `FAILED` | Event cannot be processed automatically or has exhausted retry attempts |

Slack receiving HTTP 200 only means the endpoint has accepted responsibility for processing the event. It does not mean the business action has completed. Tracking separate inbox statuses helps distinguish delivery from Slack from internal processing progress.

Workers need a lease or atomic claim mechanism so multiple replicas do not process the same inbox row concurrently. If a worker dies mid-execution, lease expiration allows another worker to take over. Business logic must still be idempotent because the process may have executed part of the side effects before dying.

## 13. Event Ordering and Message/Thread Handling

Do not assume every event arrives in the exact order in which users performed the actions. Network conditions, retries, and multiple workers can cause events to arrive or be processed out of their original order.

For message events:

- `channel` identifies the conversation.
- `ts` identifies the specific message.
- `thread_ts` identifies the root message of the thread if the event is a reply.
- `event_id` identifies the event callback.
- `event_time` or event timestamps assist in analyzing when the event occurred, but do not replace business versioning mechanisms.

For example, a reply in an incident thread has `thread_ts` pointing to the original message. When storing a reply, keep both the reply's `ts` and the root's `thread_ts`. Do not set `thread_ts` to the timestamp of the latest reply if you want to continue in the same thread.

If an event updates the state of an entity, use the business system's version or sequence number if available. Do not rely solely on the worker's event reception time to decide which event is newer.

## 14. Tracking Replies and Operator Responses

A notification can be linked to an internal incident or task via a mapping table:

| Field | Role |
|---|---|
| `notification_id` | Internal notification ID |
| `workspace_id` | Slack workspace |
| `channel_id` | Channel containing the root message |
| `root_ts` | `ts` of the root message |
| `incident_id` | Related business incident |
| `last_event_id` | Most recent processed event if reconciliation is needed |

When receiving a `message` event, the worker checks `channel` and `thread_ts`. If `thread_ts` matches the `root_ts` of a known notification, the application can associate the reply with the corresponding incident.

Do not treat every message in a channel as a response to a notification. Check the thread context and sender permissions. If a channel-level message has no `thread_ts`, only process it as a related response when there is an explicit business rule.

A message event can be a new message, an edited message, or another subtype. Check `subtype` and accompanying fields before interpreting it as a new reply.

## 15. Using Reactions as Interaction Signals

`reaction_added` and `reaction_removed` can support acknowledgment workflows. For example, a team can agree on the `white_check_mark` reaction to mark an alert as claimed by an assignee, or the `eyes` reaction to indicate someone is looking into it.

When receiving a reaction event, check:

- `user` who added/removed the reaction.
- Which emoji `reaction` is.
- Whether `item.type` is a message or another object.
- `item.channel` and `item.ts` identifying the related message.
- Whether the message belongs to a notification or incident managed by the application.

Do not treat a reaction as proof that a user has read the message. A reaction is only an explicit user action. If the business logic requires acknowledgment, define the meaning of each reaction, who has permission to acknowledge, and how to handle reaction removal.

A person may add and then remove a reaction; Slack may send two corresponding events. Store the change history instead of merely updating a single boolean flag if auditing is needed. Deduplicate each event using `event_id`.

## 16. Avoiding Event Loops When the Bot Responds to Itself

If an application receives message events and then posts replies itself, bot-generated messages may generate additional events under the subscription. Without filtering, the application can continuously trigger itself.

Some measures:

- Ignore messages created by the app/bot itself if the workflow does not need to process them.
- Check `bot_id`, `app_id`, `user`, and `subtype` according to the actual payload.
- Do not use an overly broad condition such as dropping every message with a `subtype`; that can drop necessary business events.
- Set an idempotency key for event-triggered side effects.
- Cap the number of automatic replies for a notification or thread.
- Use internal metadata in the database to mark messages created by the application's sender; do not rely purely on text matching.

Logic example:

```java
public boolean shouldProcessMessage(JsonNode event, String ownBotId, String ownAppId) {
    String botId = event.path("bot_id").asText("");
    String appId = event.path("app_id").asText("");

    if (!ownBotId.isBlank() && ownBotId.equals(botId)) {
        return false;
    }
    if (!ownAppId.isBlank() && ownAppId.equals(appId)) {
        return false;
    }

    return true;
}
```

This is an illustrative filter layer. In a real system, examine the event type and business logic before skipping. There are cases where messages created by other bots need to be processed, or responses from another automated workflow need to be tracked.

## 17. What Is Socket Mode?

Socket Mode allows an application to receive events and interactive payloads over a WebSocket connection opened by the application itself to Slack. The application does not need to expose a public HTTP Request URL to receive these payloads.

Socket Mode is suitable when:

- The application runs in a private network or development environment without a public endpoint.
- Infrastructure prefers outbound WebSocket connections.
- You want to receive Events API and interaction payloads over an SDK-managed connection.

Socket Mode does not eliminate configuring event subscriptions, scopes, or installing the app. It only changes how Slack delivers payloads to the application.

When enabling Socket Mode, create an app-level token with the `connections:write` scope. This token usually has the `xapp-` prefix. A bot token usually has the `xoxb-` prefix and is still used to call the Slack Web API if the handler needs to send messages or perform other operations.

Do not confuse the two tokens: the app-level token opens the Socket Mode connection; the bot token grants permission to invoke APIs according to the bot's OAuth scopes.

## 18. Socket Mode Envelope Structure

Slack sends an envelope over WebSocket. Abbreviated example for the Events API:

```json
{
  "envelope_id": "5f2a1b2c-3d4e-5f60-7890-abcdef123456",
  "type": "events_api",
  "accepts_response_payload": false,
  "payload": {
    "type": "event_callback",
    "team_id": "T012ABCDEF",
    "api_app_id": "A012ABCDEF",
    "event_id": "Ev0123456789",
    "event": {
      "type": "app_mention",
      "user": "U012ABCDEF",
      "channel": "C012ABCDEF",
      "text": "<@U0BOTID> please check this alert",
      "ts": "1797156000.000200"
    }
  }
}
```

Important fields:

- `envelope_id`: ID of the envelope that must be acknowledged.
- `type`: payload type, such as `events_api` or the corresponding interactive type.
- `accepts_response_payload`: indicates whether the acknowledgement may include a response payload.
- `payload`: content of the event or interactive payload.

`envelope_id` is not `event_id`. `envelope_id` serves the Socket Mode acknowledgement protocol; `event_id` serves event callback deduplication. When an event is redelivered, the envelope ID may differ while the event ID of the event callback remains the same.

## 19. Acknowledging Envelopes in Socket Mode

The application must send an acknowledgement for the envelope using `envelope_id` within a short deadline, typically 3 seconds. Basic acknowledgement format:

```json
{
  "envelope_id": "5f2a1b2c-3d4e-5f60-7890-abcdef123456"
}
```

For interactive payloads that allow a response payload, the acknowledgement can include a response payload according to the contract of that interaction type. Do not send arbitrary payloads when `accepts_response_payload` is false.

Safe workflow:

1. Receive the envelope from the WebSocket.
2. Extract `envelope_id` and the payload.
3. Validate the payload type and app/workspace context per configuration.
4. Persist the event to a durable inbox or broker.
5. Send the acknowledgement using `envelope_id`.
6. Background worker processes business logic afterward.

If not ACKed on time, Slack may retry the envelope. If you ACK before persisting data and the process crashes, the event can be lost from the ingestion flow; therefore, persist durably before ACKing. Keep the ingestion step very short so it does not exceed the deadline.

## 20. Starting Socket Mode with the Java Slack SDK

The Java Slack SDK provides Socket Mode support in the Bolt ecosystem. Structural startup example:

```java
import com.slack.api.bolt.App;
import com.slack.api.bolt.socket_mode.SocketModeApp;

public class SlackSocketModeRunner {
    public void start(String appLevelToken) throws Exception {
        App app = new App();

        // Register event handlers or interactive handlers on App.
        // Handlers should put the payload into a durable inbox and ACK early.

        SocketModeApp socketModeApp = new SocketModeApp(appLevelToken, app);
        socketModeApp.start();
    }
}
```

This is a skeleton to illustrate how to connect. How handlers are registered, bot authorization is configured, and shutdown lifecycle is handled must match the exact `slack-bolt` version used by the project. Do not hard-code the app-level token; retrieve it from a secret manager or environment variables.

In Spring Boot, manage the Socket Mode connection according to the application context lifecycle: start when the bean is created or the application is ready, and close the connection on shutdown. Do not open a new WebSocket for every event or every notification sent.

## 21. Reconnect and Socket Mode Operations

WebSockets can disconnect due to network issues, proxies, deployments, or Slack closing the connection. The application must be able to reconnect and must not assume a connection will last forever.

Operational principles:

- Use the SDK Socket Mode client to manage the protocol and reconnect according to the version's capabilities.
- Track connected/disconnected states and reconnect timestamps.
- Use backoff with jitter when manually recovering connections at the application layer.
- Avoid creating unintended duplicate connections when Spring beans reinitialize.
- ACK envelopes on time before running business logic.
- Deduplicate events using `event_id` after reconnecting.
- Put unprocessed events into a durable inbox so they do not depend on connection memory.
- Monitor ping/pong, connection errors, and pending envelope counts according to instrumentation capabilities.

Reconnecting does not mean events being processed before the disconnect automatically complete inside the application. A durable inbox and idempotent workers are still necessary.

## 22. Comparing Events API HTTP and Socket Mode

| Criterion | Events API over HTTP | Socket Mode |
|---|---|---|
| Inbound transport | HTTP POST | WebSocket |
| Public endpoint | Requires a reachable HTTPS Request URL | Does not require a public Request URL for payloads received via Socket Mode |
| Authentication | Signing secret and request signature | App-level token to open a TLS connection to Slack |
| URL verification | Uses `url_verification` challenge for Request URL | Does not use HTTP Request URL challenge for the WebSocket flow |
| ACK | HTTP 2xx within about 3 seconds | Send envelope acknowledgement with `envelope_id` within about 3 seconds |
| Retry/dedup | Slack may retry HTTP delivery; dedup with `event_id` | Slack may retry the envelope if not ACKed; dedup events with `event_id` |
| Suitable for | Production with a public endpoint and stable ingress | Private networks, development, or outbound-only networks |
| Operations | TLS ingress, signature verification, HTTP scaling | WebSocket lifecycle, reconnect, app token, envelope ACK |

Both models can share the same event processing pipeline after the ingestion step. Avoid enabling both HTTP Events API and Socket Mode for the same flow unintentionally, because the application could receive the same type of event through multiple paths and would need cross-transport duplicate handling.

## 23. Linking Events API to the Scheduled Message Lifecycle

When using `chat.scheduleMessage`, the initial response returns `scheduled_message_id`, not the `ts` of the posted message. After Slack posts the scheduled message, a message event can provide the actual `channel` and `ts` of the message.

A reconciliation flow can look like:

1. When scheduling, store `scheduled_message_id`, `channel_id`, `post_at`, internal `event_id`, and status `SCHEDULED`.
2. When receiving a message event, check `channel`, timing, sender, and a non-sensitive correlation marker.
3. If the corresponding scheduled record is uniquely identified, store `message_ts` and transition to `POSTED`.
4. If not uniquely identified, keep the status pending reconciliation; do not assign `ts` based on guesswork.

Do not assume the message event contains `scheduled_message_id`. Maintain an internal mapping and a safe correlation marker if needed. Slack documentation has caveats regarding `metadata` when scheduling messages; check current API documentation before using metadata as the linking mechanism.

## 24. Event Data Security

Event payloads may contain user content, channel names, user IDs, message text, file references, or workspace-scoped information. Treat them as untrusted input.

Principles:

- Verify the signature before parsing and processing HTTP events.
- Enforce timestamp freshness to prevent replay.
- Use TLS for both the HTTP endpoint and WebSocket.
- Store the signing secret, bot token, and app-level token in a secret manager.
- Do not log the full raw event body if it may contain private content.
- Verify that `team_id` and `api_app_id` belong to an installation managed by the application.
- Enforce request size limits and validate schemas per event type.
- Escape dynamic content before embedding it into Slack mrkdwn or internal HTML UIs.
- Store payloads under clear retention and access policies.
- Do not treat a user ID or channel ID as proof that the sender is authorized to perform all business actions.

With Socket Mode, per-request HTTP signing-secret verification for WebSocket envelopes is not needed as in the Request URL flow, but you must still protect the app-level token, use TLS, and verify app/workspace context. Every business side effect must rely on application authorization, not merely on the fact that the payload arrived over a connection.

## 25. Rate Limits and Event Traffic

The Events API has a limit on the number of events Slack sends to an app within a time window per workspace. If the application subscribes to too many events or cannot keep up with processing, it may hit event limits or build up a backlog on its own side.

To reduce load:

- Subscribe only to events that are genuinely needed.
- ACK quickly after writing to the durable inbox.
- Use a bounded worker pool and a queue with defined capacity.
- Deduplicate before executing side effects.
- Coalesce or ignore unnecessary events according to business policy.
- Monitor event ingestion rate, processing lag, retries, and failed event counts.
- Handle the `app_rate_limited` signal if Slack sends it when the app exceeds event delivery limits; use it for alerting and adjusting subscriptions/consumer capacity.

Do not process an event by synchronously calling multiple Slack APIs before ACKing. That easily exceeds the 3-second deadline and causes Slack to retry the event, increasing load further.

## 26. Observability and Logging for Event Processing

Store sufficient metadata to trace an event across stages:

| Field | Purpose |
|---|---|
| `event_id` | Event deduplication and correlation |
| `envelope_id` | ACK reconciliation in Socket Mode; does not replace event ID |
| `team_id` / workspace alias | Identify workspace |
| `api_app_id` | Identify Slack app |
| `event_type` | Classify event |
| `channel_id` | Related conversation if applicable |
| `message_ts` / `thread_ts` | Message and thread references if applicable |
| `retry_num` / `retry_reason` | Analyze HTTP retries if applicable |
| `received_at`, `processed_at` | Calculate processing lag |
| `status`, `error_code` | Track processing outcome |

Do not arbitrarily turn `event_id`, `user_id`, or `channel_id` into high-cardinality metric labels. Use them in controlled logs or traces. Do not log the signing secret, app-level token, bot token, or raw message text by default.

## 27. Testing Events API and Socket Mode

A useful test suite should cover:

1. URL verification returns the exact `challenge` after a valid signature.
2. Valid signatures are accepted; invalid signatures are rejected.
3. Request timestamps older than the allowed window are rejected.
4. The verifier uses the raw body; changing a single byte invalidates the signature.
5. Event callbacks are written to the durable inbox before HTTP 200.
6. Resending the same `event_id` does not trigger side effects a second time.
7. An unavailable inbox or broker prevents the endpoint from ACKing success when the event has not been durably saved.
8. Slow worker processing does not delay HTTP ACK past the deadline.
9. `message` events in threads are properly linked using `channel` and `thread_ts`.
10. `reaction_added` and `reaction_removed` are distinguished.
11. Messages created by the app itself do not trigger reply loops.
12. Socket Mode envelopes are ACKed with `envelope_id` on time.
13. `envelope_id` is not used as `event_id` for deduplication.
14. Socket Mode reconnects do not produce duplicate side effects.
15. Events with a `team_id` or `api_app_id` not belonging to the app are rejected or quarantined per policy.
16. Large payloads, unsupported event types, and missing fields are handled in a controlled manner.

Use mock requests to test HMAC, payload parsing, and inbox behavior. Integration tests should use a development Slack app and workspace, register the appropriate event scopes, and test both HTTP Request URL and Socket Mode if the product supports both modes.

## 28. Example Incident Response Flow

Suppose the notification service sends an initial alert to the `#support-alerts` channel and saves `channel_id`, `root_ts`, and `incident_id`. An operator replies in the thread: "Rolled back and the error rate has dropped".

The Events API receives a `message` event. The endpoint verifies the signature, writes the event to the inbox using `event_id`, and ACKs. The worker reads the event, checks that `thread_ts` matches `root_ts`, authenticates the sender, and links the reply to the incident. After updating the incident state, the worker can use `chat.postMessage` to send a confirmation reply or update the notification status.

If an operator adds a `white_check_mark` reaction to the original message, a `reaction_added` event can update the acknowledgment state according to agreed rules. The application still stores who added the reaction and when, without interpreting the reaction as proof that all members have read it.

```mermaid
flowchart TD
    A[Slack notification sent] --> B[Store channel_id and root_ts]
    B --> C[Operator reply or reaction]
    C --> D[Events API / Socket Mode]
    D --> E[Verify and durable inbox]
    E --> F[Fast ACK]
    F --> G[Worker dedups event_id]
    G --> H[Match channel and thread_ts]
    H --> I[Update incident / acknowledgement]
    I --> J[Send reply via Web API if needed]
```

## 29. Common Pitfalls

- **Confusing Events API with Web API:** Events API receives events; Web API performs message sending or management operations.
- **Subscribing to all events:** increases ingested data, processing cost, and unnecessary permission scope.
- **Skipping URL verification:** Slack cannot verify the HTTP endpoint.
- **Not verifying the signing secret:** the endpoint may accept forged requests.
- **Computing HMAC on re-serialized JSON:** the signature no longer matches the raw body.
- **Not checking timestamp freshness:** increases request replay risk.
- **Running business logic before ACKing:** easily exceeds the 3-second deadline and triggers retries.
- **ACKing before durable persistence:** a process crash can lose the event.
- **Not deduplicating with `event_id`:** retries cause repeated side effects.
- **Using `ts` as the event dedup key:** multiple distinct events can reference the same message.
- **Confusing `envelope_id` with `event_id`:** one ID is for Socket Mode ACK, the other is for event deduplication.
- **Assuming Socket Mode needs no token:** requires an `xapp-` app-level token with `connections:write`.
- **Using an app-level token to call `chat.postMessage`:** Web API calls typically require an appropriate bot/user token.
- **Treating button clicks as message events:** interactive payloads have their own reception and ACK mechanisms.
- **Not filtering bot-authored messages:** can cause reply loops.
- **Treating reactions as read receipts:** reactions only represent a specific user action.
- **Not handling reconnects:** WebSockets can drop during deployments or network errors.
- **Lacking a durable inbox:** events held only in memory can be lost when the process stops.

## 30. Implementation Principles

Choose Events API over HTTP when you have a stable public HTTPS endpoint and want to verify requests using a signing secret. Choose Socket Mode when the application needs to receive payloads over an outbound WebSocket and cannot or does not want to expose a public Request URL. In both cases, ACK within about 3 seconds after durably recording the payload, deduplicate using `event_id`, process business logic in a background worker, and store `channel`, `ts`, and `thread_ts` when the event includes those references.

Subscribe only to the right events and minimal scopes; distinguish message events from interactive payloads; protect the signing secret and app-level token; handle retries, reconnects, and duplicate events; and avoid loops from bot-generated messages. When linking replies to notifications or incidents, use the stored channel and thread context rather than relying on free-form text or an inappropriate timestamp.

## 31. References

- [Slack API: Events API](https://docs.slack.dev/apis/events-api/) — overview of event delivery, subscriptions, and retries.
- [Slack API: Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/) — signing secret, request timestamp, and HMAC signature.
- [Slack API: Using Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/) — app-level token, WebSocket envelope, and acknowledgement.
- [Slack API: Subscribing to events](https://docs.slack.dev/apis/events-api/using-the-events-api/) — configuring event subscriptions and event types.
- [Slack Java SDK: Bolt for Java](https://docs.slack.dev/tools/java-slack-sdk/guides/bolt-basics/) — building apps and handling events in Java.
- [Slack Java SDK: Socket Mode](https://docs.slack.dev/tools/java-slack-sdk/guides/socket-mode/) — connecting Socket Mode with the Java SDK.
