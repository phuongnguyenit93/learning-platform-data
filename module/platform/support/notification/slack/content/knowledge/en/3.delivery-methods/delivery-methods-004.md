# Distinguishing Outbound APIs from Events API and Socket Mode for Receiving Events

When integrating with Slack, an application often needs to perform two distinct communication flows: **sending notifications or requests to Slack**, and **receiving events emitted by Slack for the application to process**. The Slack Web API and Incoming Webhooks serve the outbound flow. The Events API and Socket Mode serve the inbound event-receiving flow. Socket Mode is a transport mechanism for delivering events over a WebSocket connection; it is not an API replacement for sending messages.

Clearly distinguishing these two directions helps structure a Java/Spring application cleanly: the notification service can call `chat.postMessage`, while the event-receiving endpoint or background listener handles user interactions, channel events, or interactive commands. A single application can use both flows simultaneously.

## 1. Bidirectional Communication Model

Start with a simple question: who initiates the communication?

- **Application initiates sending:** the application calls the Slack Web API via an authenticated HTTP request, or sends a payload to an Incoming Webhook URL. Slack processes the request and returns a response. Examples: posting alerts, updating messages, or sending notifications into a thread.
- **Slack initiates sending events:** Slack notifies the application when subscribed events occur, such as a user posting a message or interacting with a component. Slack can send an HTTP request to the Events API Request URL, or deliver an envelope over WebSocket when the application uses Socket Mode.

```mermaid
flowchart LR
    APP[Java/Spring Application]
    SLACK[Slack]
    APP -->|Web API or Incoming Webhook| SLACK
    SLACK -->|HTTP Events API| APP
    SLACK <-->|WebSocket: Socket Mode| APP
```

The Web API and Incoming Webhook arrows go from the application to Slack. The other two paths bring events from Slack back to the application. In the Socket Mode flow, the application opens a WebSocket connection to Slack; therefore, the diagram shows a bidirectional arrow to represent connection lifecycle and frame exchange, while event data is still pushed from Slack to the application.

## 2. Outbound APIs: Slack Web API and Incoming Webhooks

### Slack Web API

The Slack Web API provides methods for the application to perform actions in Slack. Common examples:

- `chat.postMessage`: post a message to a channel or conversation the application has access to.
- `chat.update`: update an existing message when the application has the required identifiers and permissions.
- `chat.postEphemeral`: send content visible only to a single user in a supported conversation.
- `conversations.replies`: read messages in a thread within granted permission scopes.

The application typically calls the Web API over HTTPS and sends a bot token or appropriate token type in the `Authorization` header. Bot tokens usually follow the `xoxb-...` format; tokens must be stored in a secret manager or the deployment environment's secret store. Do not place tokens in source code, logs, screenshots, or notification content.

Each method requires corresponding OAuth scopes. For example, posting messages typically requires the `chat:write` scope; reading conversation contents requires appropriate read scopes and access to that conversation. Grant only the scopes actually needed, then install or reinstall the app so the new permissions take effect per Slack's workflow.

The Web API response indicates how the request was handled at the API level. For a successful response, the application may receive `ok: true` along with method-specific data. For business or permission errors, the response may contain `ok: false` and an error code. When rate-limited, Slack returns HTTP `429 Too Many Requests` and a `Retry-After` header; the application must wait for that duration before retrying. Do not treat every HTTP response as successful simply because the network call did not throw an exception.

The example below illustrates calling a message-sending method using the Slack SDK for Java. Exact syntax may vary depending on the SDK version in use; the token and channel ID are loaded from secure configuration:

```java
// Service-layer illustration; never hardcode tokens in source code.
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text("Billing service has deployed successfully."));

if (!response.isOk()) {
    // Classify error from response.getError(), log with secrets stripped,
    // and apply retry policy appropriate to the error type.
}
```

In a Spring application, place SDK calls behind an interface such as `SlackMessageSender`. Controllers or business logic do not need to know about tokens, request assembly, or rate-limit handling details. The sender layer can normalize responses, persist results, and apply bounded retries.

### Incoming Webhooks

Incoming Webhooks are also an outbound flow. Slack issues a webhook URL bound to the app configuration and the channel selected during installation. The application sends an HTTP POST with a JSON payload to that URL to post notifications.

Webhooks are suitable when the destination is relatively fixed and the requirement is mainly one-way message posting. They are often simpler than the Web API because there is no need to specify a channel on each call. However, the webhook URL is secret information: anyone with the URL can use it to post to the configured destination. Protect the URL like a credential, keep it out of repositories and logs, and revoke or regenerate it if exposed.

A webhook is not an endpoint for Slack to send events to your application. The webhook URL is a destination your application calls; do not use it in place of an Events API Request URL.

## 3. Events API: Slack Pushes Events over HTTP

The Events API allows the application to subscribe to the event types it needs to receive. After configuring Event Subscriptions and granting the corresponding permissions, Slack sends an HTTP POST to the Request URL published by the application whenever a matching event occurs.

For example, the application can subscribe to message events within its granted scope. When a new message arrives, Slack sends a request containing an event envelope. The envelope typically includes routing metadata such as `team_id`, `api_app_id`, `event_id`, `event_time`, and an `event` object describing the specific event. The exact structure depends on the event type and payload version.

### Event-Receiving Endpoint in Spring

The Request URL must be reachable by Slack over HTTPS in the deployment environment. The endpoint needs to handle several request types:

1. **URL verification:** when Slack verifies the endpoint, the application returns the `challenge` value in the required format.
2. **Event callback:** authenticate the request, read the envelope, persist the event, and return a successful response quickly.
3. **Invalid requests:** reject if the signature is invalid, the timestamp is out of bounds, or the payload is malformed.

Do not run long-running business logic synchronously inside the HTTP request receiving the event. Slack requires endpoints to respond within a short window (typically 3 seconds). If processing takes too long or the response fails, Slack may redeliver the event. A sound pattern is to verify, check for duplicates, enqueue work to a durable queue, and return HTTP 2xx; a worker handles the business logic asynchronously afterward.

### Verifying Request Signatures

For HTTP requests from Slack, verify the signature using the app's Signing Secret before trusting the payload. Slack provides the `X-Slack-Request-Timestamp` and `X-Slack-Signature` headers. General verification steps:

1. Read the raw request body verbatim; do not parse and re-serialize JSON before computing the signature.
2. Check that the timestamp falls within an acceptable window to mitigate replay attacks with old requests. Slack's guidelines typically use a 5-minute window.
3. Construct the base string formatted as `v0:{timestamp}:{raw_body}`.
4. Compute HMAC-SHA256 using the Signing Secret, prepend `v0=` to the hex digest, and compare against the received signature using a constant-time comparison.
5. Process the payload only if the signature is valid.

The Signing Secret is different from the bot token. The Signing Secret verifies incoming requests; the bot token calls the Web API. Never use these two secrets interchangeably.

### Handling Duplicate Events and Retries

Each event has an `event_id` for the application to identify the event delivery. Slack may retry when the endpoint times out or fails to return a successful response. Therefore, the application needs idempotency: store received `event_id` values in a datastore or queue with uniqueness guarantees, and avoid executing the same business side effect again when an event is redelivered.

Slack may include retry headers indicating redelivery attempts and retry reasons. Log this metadata for investigation, but do not rely on the headers always being present. If the endpoint returns 2xx after persisting the event in a durable queue, the worker still needs to handle internal failures with its own retries and observable state.

## 4. Socket Mode: Receiving Events over WebSocket

Socket Mode provides a way to receive payloads from Slack over a WebSocket connection initiated by the application. Slack delivers event envelopes and interactive payloads over that connection. This is useful when the application runs inside a private network, behind a firewall, or in a development environment without a public Request URL.

To use Socket Mode, enable Socket Mode in the app settings and generate an app-level token with the `connections:write` scope. App-level tokens usually have the `xapp-...` format. This token is used to open the Socket Mode connection; it is distinct from the `xoxb-...` bot token used for Web API methods. If the application needs to respond to events by posting messages, it still needs a bot token and appropriate OAuth scopes to call the Web API.

### Lifecycle of Receiving an Envelope

When the connection is active, the application receives frames containing envelopes. For standard events, the envelope includes an `envelope_id` for the application to acknowledge receipt. The application must send the corresponding acknowledgement (ack) within Slack's required window, typically 3 seconds. Ack confirms payload receipt; it does not mean business processing has finished.

A typical processing flow:

1. A background process opens the Socket Mode connection using the app-level token.
2. The listener receives an envelope and inspects the payload type.
3. The application writes the payload to a queue or durable storage if guaranteed processing is required.
4. The application sends an ack with `envelope_id` as early as possible.
5. A worker executes business logic asynchronously, checks idempotency, and persists results.
6. If a reply to the user or channel is needed, the worker calls the Slack Web API using a bot token with appropriate scopes.

For interactive payloads that support response payloads inside the ack, the application must follow the response structure of that envelope type. Do not assume all envelopes share the same content or response format.

Socket Mode removes the need to expose an HTTP Request URL for receiving Events API traffic, but it does not eliminate connection management requirements. The application must handle disconnects, reconnect with backoff, shut down gracefully, monitor listener health, and avoid spawning unintended duplicate consumers. Ensure payloads are acknowledged and persisted properly along the lifecycle, especially if the process stops between receiving an event and saving the data.

## 5. Comparing the Mechanisms for Sending and Receiving

| Mechanism | Direction | Transport | Primary Auth | Best Fit |
|---|---|---|---|---|
| Slack Web API | Application → Slack | HTTPS request/response per method | OAuth token and scopes | Sending messages, updating messages, calling Slack methods |
| Incoming Webhooks | Application → Slack | HTTPS POST to webhook URL | Secret webhook URL | One-way notifications to a configured channel |
| Events API | Slack → Application | HTTP POST to Request URL | Signing Secret to verify request signature | Receiving events via a Slack-reachable HTTPS endpoint |
| Socket Mode | Slack → application over an app-initiated connection | WebSocket and envelope/ack | App-level token with `connections:write` to open connection | Receiving events when you do not want or cannot expose a Request URL |

A common point of confusion is that Socket Mode and the Web API can coexist in the same application while serving two different purposes. Socket Mode brings events into the application; the Web API allows the application to perform actions back in Slack. Similarly, the Events API and Socket Mode are two transport options for receiving events; they do not replace outbound notification delivery mechanisms.

## 6. Combining Inbound and Outbound Flows in Java/Spring

A bot application typically needs both receiving and sending. For example, a user mentions the bot in a channel, the application receives the event, inspects the content, looks up internal data, and replies in a thread.

```mermaid
sequenceDiagram
    participant U as Slack User
    participant S as Slack
    participant R as Spring receiver
    participant Q as Queue / worker
    participant A as Slack Web API
    U->>S: Send message or interaction
    S->>R: Event via HTTP or Socket Mode
    R->>R: Authenticate / validate envelope
    R->>Q: Persist job and event_id
    R-->>S: HTTP 2xx or Socket ack
    Q->>Q: Execute business logic
    Q->>A: chat.postMessage with bot token
    A->>S: Request to send reply
    S-->>A: API response
```

Components should be separated by responsibility:

- `SlackEventReceiver`: receives HTTP callbacks or Socket Mode envelopes, validates format, and authenticates via the corresponding mechanism.
- `EventDeduplicator`: ensures a single `event_id` does not trigger the same business side effect multiple times.
- `EventQueue` and workers: handle long-running work, internal retries, and state persistence.
- `SlackMessageSender`: calls the Web API or Incoming Webhook, manages tokens, rate limits, and delivery errors.
- `NotificationRouter`: decides which events need replies, which channel/thread is the target, and whether to route to another channel.

Below is a structural illustration of an HTTP receiver. `signatureVerifier` must be fully implemented following Slack's HMAC rules using the raw body; never replace it with a simple header check:

```java
@RestController
@RequestMapping("/integrations/slack")
class SlackEventsController {
    private final SlackSignatureVerifier signatureVerifier;
    private final SlackEventQueue eventQueue;

    SlackEventsController(
            SlackSignatureVerifier signatureVerifier,
            SlackEventQueue eventQueue) {
        this.signatureVerifier = signatureVerifier;
        this.eventQueue = eventQueue;
    }

    @PostMapping("/events")
    ResponseEntity<?> receive(
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature,
            @RequestBody byte[] rawBody) {

        if (!signatureVerifier.isValid(timestamp, signature, rawBody)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        // Parse after signature verification. Handle url_verification separately;
        // event_callback is written to a durable queue before returning 2xx.
        SlackInboundRequest request = parseSlackRequest(rawBody);
        if (request.isUrlVerification()) {
            return ResponseEntity.ok(
                Map.of("challenge", request.challenge()));
        }

        eventQueue.enqueueIfNew(request.eventId(), request);
        return ResponseEntity.ok().build();
    }
}
```

This is a responsibility skeleton, not standalone compilable classes: `SlackSignatureVerifier`, `SlackEventQueue`, `SlackInboundRequest`, and `parseSlackRequest` are components the application needs to implement. In production, handle URL verification explicitly per Slack's payload spec, limit body size, handle parse errors, and handle queue write failures. Do not return 2xx if the event has not been persisted in the committed ingestion store; returning success and then losing the event leaves Slack unaware that the work was never saved.

If using Socket Mode, replace the HTTP controller with the SDK's background listener or WebSocket client. Post-ingestion processing can share the same `EventDeduplicator`, queue, and workers. If both HTTP Events API and Socket Mode exist across different environments, explicitly configure only one active receiving mode per flow to avoid registering two unintended consumers.

## 7. Choosing Events API or Socket Mode?

Choose the Events API when the application has an HTTPS endpoint reachable from Slack, ingress and TLS certificates are well-managed, and the operations team is comfortable with stateless HTTP models. This fits cleanly with Spring MVC/WebFlux, gateways, WAFs, and existing HTTP observability infrastructure.

Choose Socket Mode when the application runs in a private network, cannot expose a callback endpoint, or prefers receiving events via an application-initiated WebSocket connection. This reduces the need to open inbound endpoints, but requires managing long-lived connections, app-level tokens, and reconnection logic.

| Criterion | Events API over HTTP | Socket Mode |
|---|---|---|
| Public endpoint | Requires an HTTPS Request URL reachable by Slack | No public Request URL needed for receiving events |
| Connection | Slack sends requests to the application | Application opens and maintains a WebSocket to Slack |
| Auth secrets | Signing Secret verifies signatures; separate token for Web API | App-level token opens connection; separate bot token if calling Web API |
| Ingestion response | HTTP response within Slack's timeout window | Ack envelope by `envelope_id` within required window |
| Operations | Manage ingress, TLS, endpoints, and HTTP retries | Manage WebSocket, reconnects, heartbeat/lifecycle, and listeners |
| Best suited for | Services with existing webhook/HTTP infrastructure | Internal networks, dev environments, or systems without inbound HTTP |

Both options require authentication, idempotency, asynchronous processing, error observability, and retry testing. Socket Mode does not make event delivery exactly-once; the Events API likewise does not guarantee a business handler runs only once. The application must still deduplicate and persist processing state.

## 8. Common Mistakes and How to Test

### Confusing Communication Direction

A webhook URL gets configured as an event-receiving endpoint, or developers wait for Slack to call the Web API to push messages. Always verify who initiates the request and which mechanism owns the endpoint. An Incoming Webhook URL is an outbound target; an Events API Request URL is an inbound event receiver.

### Using the Wrong Token

A bot token does not replace a Signing Secret when verifying HTTP events. An app-level token likewise does not replace a bot token when calling `chat.postMessage`. Name configuration variables clearly, such as `SLACK_BOT_TOKEN`, `SLACK_SIGNING_SECRET`, and `SLACK_APP_TOKEN`, and grant least-privilege permissions to each.

### Taking Too Long Before Acknowledging

If an endpoint waits on database calls, external services, or heavy business logic before responding, Slack may time out and redeliver the event. Test with slow downstream handlers, enqueue to durable storage, and ack immediately after safe ingestion. With Socket Mode, acknowledge envelopes early and process asynchronously.

### Not Deduplicating Events

Simulate the same `event_id` being delivered multiple times and verify only one business side effect is produced. Also test cases where a worker finishes work but the process stops before updating status, as well as cases where a queue redelivers a message after a visibility timeout.

### Neglecting Rate Limits and Delivery Errors

When workers reply to events via the Web API, test `ok: false` responses, missing scope errors, invalid channels, HTTP 429, and transient network errors. For 429, honor `Retry-After`; for permission or data errors, fix configuration or mark as failed instead of retrying indefinitely.

### Minimum Test Checklist

- Web API sends successfully and handles API error responses.
- Incoming Webhook posts to the configured channel; webhook URL does not appear in logs.
- Events API rejects invalid signatures, stale timestamps, and bodies modified after signing.
- URL verification returns the exact `challenge`.
- Valid events are durably persisted and the endpoint responds within the time limit.
- Retried events with the same `event_id` do not trigger duplicate actions.
- Socket Mode opens connections, receives envelopes, acks the right `envelope_id`, and handles reconnects.
- App-level token, bot token, and Signing Secret are loaded from appropriate secret configuration.
- Workers can retry internal jobs without accidentally sending duplicate Slack replies.

## 9. Rules to Remember

When reading a Slack integration requirement, classify it first:

1. If the application wants to **perform an action in Slack**, look at the Slack Web API or Incoming Webhooks.
2. If the application wants to **be notified by Slack about an event**, look at the Events API over HTTP or Socket Mode over WebSocket.
3. If both receiving and replying are needed, combine a receiving mechanism with outbound Web API calls; manage endpoints/connections, tokens, scopes, and retry lifecycles separately.
4. Whichever approach is used, authenticate the sender, ack quickly after durable ingestion, deduplicate events, handle rate limits, and keep secrets out of source code.

Understanding communication direction is the foundation for choosing the right API, token type, and deployment model. When this boundary is explicit in a Java/Spring architecture, notification delivery and event ingestion can be developed, tested, and operated independently while working seamlessly within the same application.
