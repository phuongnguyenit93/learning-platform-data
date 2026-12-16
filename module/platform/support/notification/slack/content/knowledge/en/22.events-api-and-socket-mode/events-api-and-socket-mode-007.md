# Socket Mode Envelope Acknowledgment Differs from HTTP Request Verification

Slack has two ways to deliver Events API and interactive payloads to an application: an HTTP Request URL and Socket Mode over WebSocket. Both require the application to confirm receipt of payloads, but the confirmation protocol and request authentication work completely differently.

With **HTTP mode**, Slack sends an HTTP POST to the application's endpoint. The application must verify the `X-Slack-Signature` using the Signing Secret over the raw request body, check the timestamp against replay attacks, and return HTTP 2xx within the deadline. With **Socket Mode**, the application maintains a WebSocket already authenticated by an App-level Token; each payload arrives inside an envelope carrying an `envelope_id`, and the application sends an acknowledgment message back over that same WebSocket. Computing an individual HMAC signature for each Socket Mode envelope is not necessary.

The critical point is that acknowledgment only confirms receipt of the payload at the transport protocol layer. It does not prove business logic has completed, a message has been sent, or the user has been served. The application still needs durable event persistence, duplicate-processing prevention, and business error handling.

## 1. Slack's Two Payload Delivery Protocols

| Aspect | HTTP Request URL | Socket Mode |
|---|---|---|
| Transport channel | HTTP POST to a public endpoint | Bidirectional WebSocket opened by the application to Slack |
| Connection | Short-lived, stateless request-response | Long-lived, stateful connection |
| Receiving target | Static Request URL configured by the application | Dynamic WSS URL issued when calling `apps.connections.open` |
| Payload authentication | Verify HMAC using Signing Secret, timestamp, and raw body | Already authenticated WebSocket connection; no per-envelope HTTP signature verification |
| Acknowledgment | Return HTTP 2xx, typically `200 OK` | Send JSON response containing `envelope_id` over the WebSocket |
| Response deadline | Events API and interactive requests must be acked within about 3 seconds | Java SDK guidelines require acking envelopes within 3 seconds |
| Retry metadata | HTTP retry headers such as `x-slack-retry-num`, `x-slack-retry-reason` | Envelope has `envelope_id`; Events API payloads have `event_id` for deduplication |
| Inbound infrastructure | Requires an HTTPS endpoint reachable by Slack | No public inbound Request URL needed; application needs outbound WebSocket |

Select the protocol in the Slack app configuration. When Socket Mode is enabled, Slack sends Events API and interactive payloads over WebSocket instead of sending them to an HTTP Request URL. No Request URL needs to be configured for these flows. When Socket Mode is disabled, the application can switch back to an HTTP Request URL.

## 2. What Is the Structure of a Socket Mode Envelope?

Each Socket Mode payload is wrapped inside an envelope. Important fields include:

- `type`: envelope type, such as `events_api`, `interactive`, or `slash_commands`.
- `envelope_id`: identifier of the current envelope; the application must echo this value back when acknowledging.
- `payload`: the actual Events API or interaction data.
- `accepts_response_payload`: indicates whether the acknowledgment may include a response payload or merely confirm receipt.

Events API envelope example:

```json
{
  "type": "events_api",
  "envelope_id": "b8f7c0b0-1d4c-4c91-a2d0-7f2a6c9e1001",
  "accepts_response_payload": false,
  "payload": {
    "token": "deprecated-verification-token",
    "team_id": "T0123456789",
    "api_app_id": "A0123456789",
    "event": {
      "type": "app_mention",
      "user": "U0123456789",
      "channel": "C0123456789",
      "text": "@notify deploy status?",
      "ts": "1712345678.000200"
    },
    "event_id": "Ev0123456789",
    "event_time": 1712345678
  }
}
```

`envelope_id` is used to reply to Slack for that specific payload delivery. For the Events API, `event_id` is the event identifier at the business/delivery level and is more suitable for deduplication. Do not use `envelope_id` instead of `event_id` in long-term deduplication stores.

Envelopes for slash commands or button interactions have the same outer wrapper, but the inner `payload` carries the schema specific to that interaction type. Do not assume every envelope contains `payload.event` or `event_id`.

## 3. How to Acknowledge an Envelope?

The application must send a JSON response containing the matching `envelope_id` over the WebSocket that received the envelope:

```json
{
  "envelope_id": "b8f7c0b0-1d4c-4c91-a2d0-7f2a6c9e1001"
}
```

This is the minimal acknowledgment. If `accepts_response_payload` is `true`, certain interaction types allow including an additional `payload` field in the response:

```json
{
  "envelope_id": "b8f7c0b0-1d4c-4c91-a2d0-7f2a6c9e1002",
  "payload": {
    "text": "Request received."
  }
}
```

The response payload depends on the interaction type. For example, a slash command may receive a payload displaying a message; a modal submission may receive a `response_action` and a new view; a dynamic menu may receive an options list. Only send a response payload when the envelope permits it and it matches the interaction type's schema. For standard Events API envelopes, `accepts_response_payload` is `false`; only acknowledge the envelope.

Do not send an HTTP `200 OK` to acknowledge Socket Mode. Do not call `apps.connections.open` to confirm each envelope. The response must travel over the active WebSocket and contain the exact `envelope_id` Slack just sent.

## 4. Why Does Socket Mode Not Need Per-Envelope HMAC Verification?

Socket Mode receives payloads over a WebSocket opened with an App-level Token carrying the `connections:write` scope. The application connects outbound to Slack and receives data over an authenticated connection. Slack describes this as a pre-authenticated connection; therefore, checking `X-Slack-Signature` for each message on the socket is unnecessary.

This differs from HTTP mode. An HTTP endpoint accepts requests from the network and must verify each request's signature. There is no HTTP signature on a WebSocket envelope for the application to recompute.

Not needing per-envelope HMAC **does not mean skipping all security controls**. The application must still:

- Protect the App-level Token and grant only the required `connections:write` scope.
- Only process messages received on the WebSocket session managed by the application/SDK.
- Validate `api_app_id`, `team_id`, installation, and payload type against application configuration.
- Verify the user's business permissions before modifying data or performing sensitive operations.
- Validate payload structure and size before passing it into services.
- Do not trust the legacy `token` field in payloads as a modern verification mechanism; rely on connection protocol and proper authorization.
- Do not log the App-level Token, Bot Token, temporary WSS URL, or sensitive contents.

If the same service also exposes HTTP endpoints receiving Slack requests, such as HTTP Events API or HTTP interactivity, those HTTP requests must still undergo Signing Secret signature verification. The Socket Mode rule applies only to payloads received over WebSocket.

## 5. Verifying HTTP Requests with the Signing Secret

In HTTP mode, Slack attaches headers:

- `X-Slack-Signature`: HMAC signature of the request.
- `X-Slack-Request-Timestamp`: timestamp when Slack created the request.

The application captures the **raw request body** before JSON/form parsers transform the data. The base string for signing has the format:

```text
v0:{timestamp}:{raw_request_body}
```

Then compute HMAC-SHA256 using the Signing Secret and compare with the received signature. Use constant-time comparison and reject requests whose timestamp deviates too far from the current clock (Slack specifies a 5-minute threshold) to mitigate replay risks.

Steps for handling HTTP requests:

1. Read `X-Slack-Request-Timestamp` and `X-Slack-Signature`.
2. Verify the timestamp is within the allowed window.
3. Obtain the intact raw body without deserializing and re-serializing before verification.
4. Build the string `v0:{timestamp}:{body}` and compute HMAC-SHA256.
5. Compare signatures using constant-time comparison.
6. Only after verification succeeds should you parse the payload and run business logic.
7. Return HTTP 2xx within the deadline; for the Events API, Slack requires a response within 3 seconds.

Do not use the Signing Secret to generate a WebSocket URL and do not use an App-level Token to verify HTTP signatures. These are two distinct credentials with two distinct purposes.

## 6. HTTP Acknowledgment Differs from Socket Mode Acknowledgment

| Case | HTTP Mode | Socket Mode |
|---|---|---|
| Events API event | Return HTTP 2xx for POST | Send response containing `envelope_id` |
| Button/interactive payload | Return HTTP 200 within 3 seconds; may include appropriate response body | Acknowledge envelope; may include `payload` if `accepts_response_payload=true` |
| Slash command | Return HTTP 200 within 3 seconds; body can be the command reply | Acknowledge envelope; response payload may be sent in the ack if allowed |
| Modal submission | Return HTTP response matching interaction schema | Acknowledge envelope and optionally include `response_action`/view if allowed |
| Request verification | HMAC + timestamp over raw HTTP body | No per-envelope HMAC; relies on authenticated WebSocket connection |

In Bolt for Java, handlers typically return `ctx.ack()`. The Bolt adapter knows whether the transport is HTTP or Socket Mode and translates the ack outcome to the corresponding protocol. Do not manually send both an HTTP response and a WebSocket response for the same envelope when using Bolt; let the framework manage acknowledgment.

## 7. Transport Acknowledgment Does Not Mean Business Completion

When sending an ack, the application only notifies Slack that the payload has been received. It does not mean:

- The incident has been resolved.
- A message has been sent via `chat.postMessage`.
- A file has finished uploading and sharing.
- A button action successfully updated the database.
- The user has received or read the business response.

Keep these two states separate:

| State | Meaning | Example |
|---|---|---|
| Transport acknowledgment | Slack knows the app received the envelope/request | `envelope_id` acked or HTTP 200 returned |
| Business completion | The application finished the work according to business rules | Incident claimed, report generated, notification sent |

For long-running work, write the event/command to a durable queue or inbox before acking, and let workers process asynchronously afterward. Writing to the queue must be fast and bounded in time to meet the ack window. If the queue/database fails to accept the work, do not report ack success and silently lose the payload.

Example flow:

```mermaid
sequenceDiagram
    participant Slack
    participant Socket as SocketModeApp
    participant Inbox as Durable inbox/queue
    participant Worker
    participant API as Slack Web API
    Slack->>Socket: Envelope (envelope_id, payload)
    Socket->>Inbox: Persist event/command + dedupe key
    Inbox-->>Socket: Stored
    Socket-->>Slack: AckResponse(envelope_id)
    Worker->>Inbox: Claim pending job
    Worker->>API: Perform business action
    API-->>Worker: Result
    Worker->>Inbox: Mark completed / retry / dead-letter
```

## 8. Preventing Duplicate Processing and Distinguishing IDs

Slack may resend events if it does not receive acknowledgment or when the connection encounters issues. The application needs idempotency at the business layer.

| ID | Scope | Used For |
|---|---|---|
| `envelope_id` | One Socket Mode envelope | Matching the ack response to the envelope being handled |
| `event_id` | One Events API event | Deduplicating events and protecting side effects from running twice |
| `action_ts` | One specific interactive action | Can combine with team/user/action/message to build an internal dedupe key |
| `message.ts` | One Slack message | Referencing messages in APIs like update/delete/replies |
| `trigger_id` | One interaction able to open a modal or perform a short-lived action | Use strictly within Slack's time limit and purpose; never use as a durable event ID |

For the Events API, prefer `event_id` as the unique key in the inbox. For interaction payloads without `event_id`, construct an internal key from suitable fields such as `team_id`, user ID, `action_id`, `action_ts`, channel, and message timestamp. Do not rely solely on `envelope_id` as a long-term idempotency key because a retry may be wrapped in a new envelope.

Example inbox table:

```sql
CREATE TABLE slack_event_inbox (
    event_key       VARCHAR(255) PRIMARY KEY,
    workspace_id    VARCHAR(64) NOT NULL,
    envelope_id     VARCHAR(128),
    event_type      VARCHAR(64) NOT NULL,
    payload_json    TEXT NOT NULL,
    status          VARCHAR(24) NOT NULL,
    received_at     TIMESTAMP NOT NULL,
    processed_at    TIMESTAMP
);
```

`event_key` is the application-generated idempotency key; `envelope_id` is stored solely for protocol reconciliation. For sensitive payloads, limit stored content, encrypt data appropriately, and define retention. Do not store raw payloads indefinitely just for debugging.

## 9. Java Slack SDK: Bolt Manages Envelope Acks Automatically

The Slack Java SDK includes the `bolt-socket-mode` module to run a Bolt `App` over Socket Mode. Registering listeners is nearly identical to HTTP mode. For a fixed workspace, `App` uses the Bot Token to call the Web API; `SocketModeApp` uses the App-level Token to open the connection.

Example dependencies for a Jakarta stack (suitable for modern Java applications using Jakarta WebSocket):

```xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>bolt-jakarta-socket-mode</artifactId>
    <version>${slack-java-sdk.version}</version>
</dependency>
<dependency>
    <groupId>jakarta.websocket</groupId>
    <artifactId>jakarta.websocket-client-api</artifactId>
    <version>2.2.0</version>
</dependency>
<dependency>
    <groupId>org.glassfish.tyrus.bundles</groupId>
    <artifactId>tyrus-standalone-client</artifactId>
    <version>2.2.0</version>
</dependency>
```

For legacy stacks using `javax.websocket`, use `bolt-socket-mode`, `javax.websocket-api`, and Tyrus 1.x per the SDK version's guide; in that case import `SocketModeApp` from `com.slack.api.bolt.socket_mode`. For the Jakarta stack in the example below, the import is `com.slack.api.bolt.jakarta_socket_mode.SocketModeApp`. Do not mix `bolt-socket-mode` and `bolt-jakarta-socket-mode` in the same runtime. All `com.slack.api` artifacts should use the same version.

### Creating Bolt App and `SocketModeApp`

```java
import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;
import com.slack.api.bolt.jakarta_socket_mode.SocketModeApp;
import com.slack.api.model.event.AppMentionEvent;

String botToken = System.getenv("SLACK_BOT_TOKEN");
String appToken = System.getenv("SLACK_APP_TOKEN");

AppConfig config = AppConfig.builder()
    .singleTeamBotToken(botToken)
    .build();

App app = new App(config);

app.event(AppMentionEvent.class, (req, ctx) -> {
    // Perform only a fast, durable handoff if the event needs long processing.
    // For example: enqueue by event_id before returning ack.
    return ctx.ack();
});

SocketModeApp socketModeApp = new SocketModeApp(appToken, app);
socketModeApp.startAsync();
```

`SLACK_APP_TOKEN` must be an App-level Token with the `connections:write` scope (usually starting with `xapp-`). `SLACK_BOT_TOKEN` is the Bot Token issued when installing the app in a workspace (usually starting with `xoxb-`) and is used for the Web API. The two tokens are not interchangeable. `start()` blocks the current thread; `startAsync()` is better suited when starting inside Spring Boot so it does not block the application startup thread.

In a Spring application, define `App` and `SocketModeApp` as beans, then invoke `startAsync()` in a lifecycle hook such as `ApplicationRunner` or `SmartLifecycle`. Manage stopping the client using the lifecycle API of your pinned SDK version; do not create a new `SocketModeApp` for every request or event. For multi-workspace apps, configure an appropriate Bolt authorization/installation store instead of `singleTeamBotToken`.

### When Managing `SocketModeClient` Directly

If not using Bolt, the SDK provides `SocketModeClient`. The application must read envelopes, select handlers, construct an ack response, and send it via the client:

```java
import com.slack.api.Slack;
import com.slack.api.socket_mode.SocketModeClient;
import com.slack.api.socket_mode.request.EventsApiEnvelope;
import com.slack.api.socket_mode.response.AckResponse;
import com.slack.api.socket_mode.response.SocketModeResponse;

String appLevelToken = System.getenv("SLACK_APP_TOKEN");

try (SocketModeClient client = Slack.getInstance().socketMode(appLevelToken)) {
    client.addEventsApiEnvelopeListener((EventsApiEnvelope envelope) -> {
        // Persist/handoff fast before ack if you must guarantee zero event loss.
        SocketModeResponse ack = AckResponse.builder()
            .envelopeId(envelope.getEnvelopeId())
            .build();

        client.sendSocketModeResponse(ack);
    });

    client.connect();
}
```

The snippet illustrates a listener for Events API envelopes using the Socket Mode client API in the Slack Java SDK. If handling interactive/slash command envelopes manually, register listeners appropriate for each message type and only send `payload` inside the ack when `accepts_response_payload` allows it. `SocketModeClient` supports closing resources via `close()`; try-with-resources manages the lifecycle in synchronous examples. For Jakarta WebSocket, use the corresponding Jakarta client artifact/backend (e.g., `slack-jakarta-socket-mode-client`) per your SDK version's Javadoc; in Spring Boot apps, high-level `bolt-jakarta-socket-mode` is usually simpler.

## 10. WebSocket Connection Lifecycle

Socket Mode does not use a static WSS URL saved in configuration. Slack generates the URL at runtime via `apps.connections.open`; the URL may be refreshed periodically. When using the SDK, `SocketModeApp`/`SocketModeClient` manages most of these details. If implementing the protocol manually, handle:

1. Call `apps.connections.open` with the App-level Token in the Authorization header.
2. Check that the response is `ok` and extract the WSS URL.
3. Open a WebSocket connection to the received URL.
4. Process the `hello` message to confirm the session is open.
5. Receive envelopes, process them, and send acks with the exact `envelope_id`.
6. Watch for `disconnect` messages and reasons such as `warning`, `refresh_requested`, or `link_disabled`.
7. When a refresh is needed, request a new WSS URL and reconnect; do not reuse an expired URL.

Slack may send a warning about 10 seconds before disconnecting via a `disconnect` message with reason `warning`. Even without a warning, the application must be ready to handle `refresh_requested` and unexpected disconnects. Use reconnects with backoff/jitter, cap retry attempts, and monitor connection state.

Socket Mode supports up to 10 concurrent WebSocket connections per app. With multiple connections, Slack may route each payload to any connection; do not assume payloads are partitioned statically per instance. If running multiple replicas, design a shared queue and deduplication store, and track connection counts to stay within limits.

## 11. Comparing HTTP Retries with Socket Mode Acknowledgment

In HTTP Events API, Slack considers a delivery failed if it does not receive HTTP 2xx within 3 seconds. Slack may retry up to three times on an escalating schedule; retry requests carry `x-slack-retry-num` and `x-slack-retry-reason` headers. Therefore, HTTP handlers should ack early and deduplicate by `event_id`.

In Socket Mode, Slack requires acking each envelope to know the application received the payload. Envelopes provide `envelope_id` for the corresponding response. Do not apply HTTP retry headers to WebSocket envelopes; those are HTTP delivery metadata. Regardless of transport, the application must still be designed idempotently because events can be redelivered when acknowledgments or connections are disrupted.

| Issue | HTTP Mode | Socket Mode |
|---|---|---|
| Ack failure | Slack retries the HTTP request; inspect retry headers | Slack may redeliver the payload; ack the envelope to confirm receipt |
| Events API deduplication | Use `event_id` | Use `event_id`, do not use `envelope_id` as a long-term key |
| Ack identifier | No envelope ID; respond on the open request | `envelope_id` required in the ack |
| Connection failures | HTTP timeout/5xx/redirect/TLS | WebSocket disconnect, refresh, or reconnect failure |
| Recovery | HTTP endpoint resumes accepting requests once recovered | Reopen connection using a new WSS URL and continue receiving envelopes |

Ack is not an exactly-once mechanism. If the application writes to the database successfully but loses the connection before acking, Slack may redeliver the event. If the application acks before durably saving the event and the process crashes, work can be lost. Therefore, the right order for critical operations is: dedupe + persist to inbox/queue, ack, then process asynchronously.

## 12. Choosing HTTP or Socket Mode?

Socket Mode is suitable for local development, running behind firewalls, or when unable to expose an HTTP-receiving endpoint. It allows the application to initiate outbound connections while still receiving Events API and interactive payloads.

HTTP is generally better suited for production needing simple operations, horizontal scaling, and broad distribution. Slack recommends HTTP for production connection reliability; apps wishing to appear on the public Slack Marketplace must use HTTP rather than Socket Mode. Socket Mode is stateful, requiring reconnect and connection-count management; stateless HTTP is easier to route behind load balancers/proxies.

| Criterion | Choose Socket Mode When | Choose HTTP When |
|---|---|---|
| Network | Cannot open inbound endpoints; outbound WebSockets are permitted | Can provide a stable HTTPS Request URL |
| Environment | Local development, internal networks, behind firewalls | Production services with ingress and load balancers |
| Scaling | Can manage connection state and the 10-connections/app limit | Need stateless scaling by HTTP request |
| Marketplace | Not eligible for public Slack Marketplace currently | Required for public Marketplace |
| Operations | Team can monitor reconnects/refreshes and WebSocket health | Want standard HTTP observability, proxies, and autoscaling |

## 13. Testing Acknowledgment and Verification

### Testing Socket Mode

- Received envelopes have an `envelope_id` and the app sends an ack containing that exact ID.
- Events API envelopes with `accepts_response_payload=false` receive only a minimal ack.
- Slash commands/modals/dynamic menus receive a response payload only when the flag allows and the schema matches the interaction type.
- Handlers ack within the 3-second deadline.
- `event_id` deduplicates events; envelope retries do not trigger duplicate side effects.
- App-level Token has `connections:write`; Bot Token is used solely for the Web API.
- The app handles `hello`, `warning`, `refresh_requested`, `link_disabled`, and unexpected disconnects.
- WSS URLs are not stored or logged as static endpoints.
- Multiple instances do not exceed connection limits or skip coordination.
- HTTP Signing Secret verification is not required for envelopes received over an authenticated WebSocket.

### Testing HTTP Mode

- Requests with valid signatures are accepted; invalid signatures are rejected.
- Raw bodies are used prior to deserialization.
- Timestamps older than the allowed window are rejected for replay protection.
- HTTP Events API returns 2xx within 3 seconds.
- Retry headers are recorded and `event_id` prevents duplicate processing.
- HTTP interactions return acknowledgments within 3 seconds with schema-compliant response bodies when applicable.
- If the same service hosts additional HTTP endpoints, each Slack HTTP endpoint verifies signatures independently.

### Testing Business Logic

- Queue/database persists durably before ack.
- If the queue is unavailable, the app does not falsely report success receipt.
- Workers process events after ack with separate retries/dead-letter handling.
- Duplicate events do not send two Slack messages or update state twice.
- Logs never contain App-level Tokens, Bot Tokens, Signing Secrets, WSS URLs, or sensitive raw payloads.

## 14. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Sent HTTP 200 but Slack misses Socket Mode ack | Wrong protocol used; Socket Mode needs a WebSocket response with `envelope_id` | Send `AckResponse`/response envelope over the socket |
| Computing HMAC on Socket Mode envelopes | Mistakenly applying HTTP verification to WebSocket | Rely on authenticated WebSocket; validate authorization and payload at application layer |
| Missing `envelope_id` or wrong ID sent | Slack cannot correlate the ack with the envelope | Echo back the exact `envelope_id` received |
| Acking after calling Web API or slow queries | Exceeds acknowledgment deadline | Persist fast then ack; offload long work to workers |
| Using `xoxb-` to call `apps.connections.open` | Confusing Bot Token with App-level Token | Use `xapp-` App-level Token with `connections:write` |
| Using `xapp-` to call `chat.postMessage` | App-level Token cannot replace Bot Token | Use Bot Token/user token with appropriate scopes for Web API |
| `invalid_auth` when opening socket | Wrong, revoked, or under-scoped app token | Reissue App-level Token and verify `connections:write` |
| Connection drops after several hours | WSS URL refreshed periodically or Slack sent disconnect | Request a new URL and reconnect; use SDK or implement refresh per protocol |
| Events processed twice | Not deduplicating by `event_id` or ack was lost | Inbox unique key and idempotent worker |
| Spring Boot opens unintended extra connections | Multiple replicas or duplicate bean initialization | Manage lifecycle and connection counts per deployment |
| HTTP requests fail signature rejection | Deserialized body used, stale timestamp, or wrong secret | Verify raw body, clock, and Signing Secret |

## 15. Safe Implementation Workflow

1. Decide between HTTP or Socket Mode based on network, scaling, and app distribution requirements.
2. If using Socket Mode, enable Socket Mode in Slack app settings and create an App-level Token with `connections:write`.
3. Install the app to obtain a Bot Token if listeners need to call the Web API.
4. Subscribe to events and enable required Interactivity/Slash Commands; leave Request URLs blank for flows routed over Socket Mode.
5. Load `SLACK_APP_TOKEN` and `SLACK_BOT_TOKEN` from a secret store; never commit them to the repository.
6. Create `App` and `SocketModeApp` using the Slack Java SDK; manage start/stop via the Spring lifecycle.
7. Ack envelopes fast, write events to a durable inbox, and deduplicate with appropriate IDs.
8. Monitor connections, refreshes, reconnects, queue age, and processing errors.
9. If using HTTP mode, configure an HTTPS Request URL, verify HMAC on the raw body, and return HTTP 2xx within 3 seconds.
10. Test duplicates, timeouts, disconnects, token revocation, reconnects, and queue failures before production deployment.

## 16. References

- [Slack: Using Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Slack: Comparing HTTP & Socket Mode](https://docs.slack.dev/apis/events-api/comparing-http-socket-mode/)
- [Slack Java SDK: Socket Mode](https://docs.slack.dev/tools/java-slack-sdk/guides/socket-mode/)
- [Slack: Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack: The Events API](https://docs.slack.dev/apis/events-api/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)

## 17. Key Principles to Remember

Socket Mode acknowledgment is a response over WebSocket containing `envelope_id`; HTTP verification is HMAC signature validation on each HTTP request using the Signing Secret, timestamp, and raw body. The two mechanisms do not substitute for one another. With Socket Mode, the connection is already authenticated via an App-level Token with `connections:write`, so per-envelope HMAC is unnecessary; with HTTP mode, you must verify signatures and return HTTP 2xx within the deadline.

An ack only confirms Slack delivered the payload to the application. Persist work before acking, process asynchronously, deduplicate by `event_id` or an appropriate interaction key, and never use `envelope_id` as a long-term business key. Use Bolt for Java so the framework manages acks, protect both token types separately, and prepare for reconnects when WebSockets refresh. These principles let Java/Spring applications receive Slack Events API and interactive payloads safely without confusing transport confirmation with business completion.
