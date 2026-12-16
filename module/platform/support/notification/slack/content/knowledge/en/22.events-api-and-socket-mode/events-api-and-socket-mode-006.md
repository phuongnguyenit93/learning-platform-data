# Socket Mode with App-Level Token and `connections:write`

Socket Mode allows an application to receive Events API events, slash commands, and Block Kit interactions over a WebSocket connection proactively opened by the application to Slack. This approach fits when a Java/Spring application runs inside a private network or an environment that cannot expose a public HTTP Request URL for Slack to reach. The application calls `apps.connections.open`, receives a dynamic WebSocket URL, and maintains a bidirectional connection to receive envelopes.

With `SUPPORT_NOTIFICATION_SLACK`, Socket Mode handles the **inbound** flow of events and interactions. An app-level token starting with `xapp-` with the `connections:write` scope is used solely to open the Socket Mode connection. A bot token typically starting with `xoxb-` is still required if the application calls Web APIs such as `chat.postMessage`, `chat.update`, or needs to access resources under bot scopes. The two tokens have different purposes and permissions and cannot replace each other.

## 1. What Problem Does Socket Mode Solve?

In standard HTTP Events API mode, Slack sends requests to the application's public Request URL. The application must operate an HTTPS endpoint reachable by Slack, verify request signatures, and respond within a time limit.

With Socket Mode, the application opens an outbound WebSocket connection to Slack on its own. Slack delivers Events API and interactive payloads over that connection. The application does not need a public Request URL for these payloads; the WebSocket connection replaces the HTTP event-receiving path.

| Criterion | Events API over HTTP | Socket Mode |
| --- | --- | --- |
| Connection direction | Slack calls the application's endpoint | Application opens a WebSocket to Slack |
| Public Request URL | Requires a reachable HTTPS endpoint | No Request URL required for Events API/interactive payloads |
| Firewall | Must allow inbound connections to the endpoint | Must allow outbound WebSocket connections to Slack |
| Receiving events | HTTP requests containing event payloads | WebSocket envelopes containing payloads and `envelope_id` |
| Confirming payload receipt | HTTP 2xx | Send acknowledgement containing `envelope_id` over WebSocket |
| Connection lifecycle | Each event is an individual request | Long-lived connection requiring reconnect/refresh |

Socket Mode is helpful for systems in private subnets, behind corporate firewalls, or when avoiding exposing inbound endpoints solely to receive events. It does not remove outbound network requirements: the runtime must still reach Slack API and WebSocket endpoints over TLS. If an egress proxy or firewall blocks WebSockets, the application still cannot receive events.

Slack currently requires apps to use granular permissions to enable Socket Mode and notes that apps using Socket Mode cannot yet be listed on the public Slack Marketplace. If a product needs distribution through the Marketplace, check this distribution restriction before choosing this architecture.

When enabling Socket Mode in app settings, Slack switches Events API and interactive payloads to WebSocket. If you switch modes while the application has no active connection yet, there may be a gap where events are not received. Prepare tokens, dependencies, and connections before switching production environments.

## 2. Distinguishing App-Level Tokens and Bot Tokens

This is the most critical configuration aspect of Socket Mode:

| Token | Common Prefix | Related Scope | Purpose |
| --- | --- | --- | --- |
| App-level token | `xapp-` (or `xoxe.xapp-` when token rotation is enabled) | `connections:write` | Call `apps.connections.open` to generate a WebSocket URL and open the Socket Mode connection |
| Bot token | `xoxb-` | e.g., `chat:write`, `app_mentions:read` | Call Web APIs under bot permissions and execute Slack app business logic |
| User token | `xoxp-` | Corresponding user scopes | Call APIs on behalf of a user when the app has an appropriate use case and permissions; not required for basic Socket Mode |

`connections:write` is an app-level scope. It permits generating a WebSocket URI and connecting Socket Mode via `apps.connections.open`; this scope does not grant permission to post messages into channels. To send messages, a bot token must be installed in the workspace and have an appropriate bot scope, such as `chat:write`.

Do not pass the app-level token to `MethodsClient` to call `chat.postMessage`. Do not pass the bot token to `apps.connections.open` to open Socket Mode. Separating configuration into `SLACK_APP_TOKEN` and `SLACK_BOT_TOKEN` avoids credential mix-ups and scopes access properly when rotating or revoking tokens.

## 3. Enabling Socket Mode in the Slack App

Configure in the Slack app management portal:

1. Open the target app and go to **Basic Information**.
2. Under **App-Level Tokens**, create a new token.
3. Grant the `connections:write` scope to the app-level token and store the token in a secret manager. Standard tokens carry the `xapp-` prefix; if token rotation is enabled, access tokens may carry `xoxe.xapp-`.
4. Go to **Socket Mode** and toggle **Enable Socket Mode** on.
5. Under **Event Subscriptions**, enable event subscriptions and select the bot events the application needs to receive. For example, `app_mention` requires the `app_mentions:read` bot scope.
6. If using slash commands, declare commands under **Slash Commands** and grant the `commands` bot scope per app configuration.
7. If using Block Kit buttons or modals, configure **Interactivity** and the corresponding features; Socket Mode will deliver interactive payloads over WebSocket.
8. Install or reinstall the app into the workspace so new bot scopes take effect and to obtain the `xoxb-` bot token.

Abbreviated manifest example:

```yaml
_metadata:
  major_version: 1
display_information:
  name: Support Notification
features:
  bot_user:
    display_name: Support Notification
oauth_config:
  scopes:
    bot:
      - app_mentions:read
      - chat:write
settings:
  socket_mode_enabled: true
  event_subscriptions:
    bot_events:
      - app_mention
```

The manifest above illustrates the app configuration and event subscription structure. The app-level token must still be created separately under App-Level Tokens with `connections:write`; do not place real token values in manifests or source control. Add bot scopes and subscriptions matching the exact event/interaction types the application needs to handle.

## 4. Configuring Dependencies for Spring Boot 3

The Slack Java SDK provides a Bolt adapter for Socket Mode. For Spring Boot 3 applications using the Jakarta namespace, you can use `bolt-jakarta-socket-mode` alongside the Jakarta WebSocket API and Tyrus 2.x.

Gradle Kotlin DSL example:

```kotlin
val slackSdkVersion = providers.gradleProperty("slackSdkVersion").get()

dependencies {
    implementation("com.slack.api:bolt-jakarta-socket-mode:$slackSdkVersion")
    implementation("jakarta.websocket:jakarta.websocket-client-api:2.2.0")
    implementation("org.glassfish.tyrus.bundles:tyrus-standalone-client:2.2.0")
}
```

In `gradle.properties`, manage `slackSdkVersion` according to the Slack Java SDK version tested by the project. Slack SDK modules such as `bolt-jakarta-socket-mode`, `bolt`, and `slack-api-client` should share the exact same release version. Tyrus and the Jakarta WebSocket client must be compatible with each other and the Java runtime.

If the application uses Spring Boot 2 or a legacy stack based on `javax.websocket`, the SDK also provides `bolt-socket-mode` and Tyrus 1.x. Do not mix `javax.websocket` with `jakarta.websocket` in the same client configuration. Choose the right adapter for the application's namespace and inspect the dependency tree if another library pulls in an incompatible WebSocket version.

## 5. Configuring Tokens in Spring

Place tokens in environment variables or a secret manager; do not hard-code them in Java or committed configuration files.

Example `application.yml`:

```yaml
slack:
  app-token: ${SLACK_APP_TOKEN}
  bot-token: ${SLACK_BOT_TOKEN}
  socket-mode:
    enabled: true
```

Bind configuration with `@ConfigurationProperties`:

```java
@Validated
@ConfigurationProperties(prefix = "slack")
public record SlackProperties(
    @NotBlank String appToken,
    @NotBlank String botToken,
    SocketMode socketMode
) {
    public record SocketMode(boolean enabled) {}
}
```

In production, do not log `SlackProperties`, `AppConfig`, or Authorization headers. Both the app-level token and bot token are credentials granting access; restrict secret-reading permissions to required processes and maintain a revocation/rotation process.

## 6. Initializing Bolt App and `SocketModeApp`

Bolt for Java lets you register event, command, and interaction handlers just like in HTTP mode. The primary difference is the `SocketModeApp` adapter, which takes the app-level token and maintains the WebSocket connection.

Example creating a Bolt app for a single workspace:

```java
import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;
import com.slack.api.bolt.jakarta_socket_mode.SocketModeApp;
import com.slack.api.model.event.AppMentionEvent;

@Configuration
@EnableConfigurationProperties(SlackProperties.class)
public class SlackSocketModeConfiguration {

    @Bean
    App slackBoltApp(
        SlackProperties properties,
        NotificationEventInbox inbox
    ) {
        AppConfig appConfig = AppConfig.builder()
            .singleTeamBotToken(properties.botToken())
            .build();

        App app = new App(appConfig);

        app.event(AppMentionEvent.class, (req, ctx) -> {
            inbox.storeIfAbsent(req.getEvent());
            return ctx.ack();
        });

        return app;
    }

    @Bean
    SocketModeApp slackSocketModeApp(
        SlackProperties properties,
        App slackBoltApp
    ) {
        return new SocketModeApp(properties.appToken(), slackBoltApp);
    }
}
```

`NotificationEventInbox.storeIfAbsent` represents a fast, durable persistence operation with an idempotency key. Do not run long queries, call other services, or make multiple Slack API calls before `ctx.ack()`. Handlers must return an acknowledgement within Slack's deadline. The example uses `AppMentionEvent` and `app_mention`; if the application receives other events, register the corresponding event classes and bot scopes.

Start Socket Mode without blocking the main thread using `startAsync()`:

```java
@Bean
ApplicationRunner startSlackSocketMode(SocketModeApp socketModeApp) {
    return args -> socketModeApp.startAsync();
}
```

`start()` opens the connection and blocks the calling thread; `startAsync()` is better suited when Spring needs to continue starting the web server and other beans. In production applications, tie the Socket Mode lifecycle to the Spring lifecycle: start once, track connection state, stop accepting new work on shutdown, and close the client using the lifecycle API of the pinned SDK version. If using the low-level `SocketModeClient`, the client supports `close()` and can be managed via `try-with-resources` or bean lifecycle.

Do not create a new `SocketModeApp` for every event or every notification sent. Socket Mode is a long-lived event-receiving connection; let Spring manage a single instance according to the designed app installation/connection strategy.

## 7. How Does the App-Level Token Open the Connection?

At the protocol layer, the Slack Java SDK performs the following steps:

1. Calls `apps.connections.open` with the app-level token in the HTTP Authorization Bearer header.
2. Slack validates `connections:write` and returns a response with `ok: true` and a `url` field having the `wss://` scheme.
3. The client opens a WebSocket to the issued URL.
4. Slack sends a `hello` message once the connection is established.
5. Slack sends envelopes containing Events API payloads or interactive payloads.
6. The application confirms each envelope using `envelope_id`.

The WebSocket URL is generated dynamically and refreshed periodically. Do not store the URL statically in configuration, hard-code sample URLs, or reuse an old URL as a permanent endpoint. The SDK handles acquiring a new endpoint when reconnecting.

HTTP-level request example to understand the mechanism:

```http
POST https://slack.com/api/apps.connections.open
Authorization: Bearer xapp-your-app-level-token
Content-Type: application/x-www-form-urlencoded
```

A successful response has the form:

```json
{
  "ok": true,
  "url": "wss://wss.slack.com/link/?ticket=temporary-ticket"
}
```

This is an illustrative example; actual tickets and URLs are issued by Slack at runtime. Do not put the app token in query parameters or log URLs containing tickets. Use the Authorization header per the API contract.

## 8. Envelopes and `envelope_id`

Every Socket Mode payload is wrapped in an envelope. An envelope typically contains:

| Field | Meaning |
| --- | --- |
| `type` | Envelope type, e.g., `events_api`, `interactive`, or another interaction payload type |
| `envelope_id` | Unique ID used to acknowledge receipt of the envelope |
| `payload` | Contents of the Events API or interactive payload |
| `accepts_response_payload` | Indicates whether the acknowledgement may include a response payload |

Event envelope example:

```json
{
  "envelope_id": "dbdd0ef3-1543-4f94-bfb4-133d0e6c1545",
  "type": "events_api",
  "accepts_response_payload": false,
  "payload": {
    "type": "event_callback",
    "event": {
      "type": "app_mention",
      "user": "U123ABC456",
      "text": "<@U999> help",
      "channel": "C123ABC456"
    }
  }
}
```

`envelope_id` is a protocol identifier so Slack knows the application received the payload. It is not a business event ID and should not replace `event_id` in the Events API or internal idempotency keys. Persist normalized event IDs/payloads to prevent duplicate processing during retries or reconnects.

Because payloads arrive over a WebSocket already authenticated by the Socket Mode connection, the application does not verify `X-Slack-Signature` for each envelope as in HTTP Events API ingestion. This does not mean payloads can mutate business state unchecked: you must still validate workspace/installation, user, channel, action tokens, permissions, and data structures before executing commands.

## 9. Acknowledging Envelopes Within the Deadline

The application must send an acknowledgement for each envelope so Slack knows the payload was received. With Socket Mode, the acknowledgement is sent back over the WebSocket and contains `envelope_id`. Slack requires fast confirmation, within about 3 seconds.

With Bolt, `ctx.ack()` inside handlers performs the protocol acknowledgement. Do not manually send a second acknowledgement via `SocketModeClient` when Bolt is already managing envelopes.

If using the low-level Socket Mode client, the Slack Java SDK provides `AckResponse`:

```java
try (SocketModeClient client = Slack.getInstance().socketMode(appToken)) {
    client.addEventsApiEnvelopeListener(envelope -> {
        eventInbox.storeIfAbsent(envelope.getPayload());

        SocketModeResponse ack = AckResponse.builder()
            .envelopeId(envelope.getEnvelopeId())
            .build();

        client.sendSocketModeResponse(ack);
    });

    client.connect();
}
```

The example above illustrates a listener for Events API envelopes. If handling the low-level protocol manually, you must handle and acknowledge all envelope types the app subscribes to, including interactive payloads and commands; do not handle only `events_api`. For envelopes with `accepts_response_payload = true`, the application can send an appropriate interactive response payload. For standard events, a simple acknowledgement needs only `envelope_id`.

Do not wait for long business operations before ACKing. A good pattern is minimal payload validation, writing to a durable inbox/queue in a short transaction, ACKing immediately, and having a worker process business logic and record outcomes. If durable persistence fails, do not pretend the command was received; have a clear error strategy and observability.

## 10. Handling Events API and Interactive Payloads Over the Same Connection

Socket Mode supports both the Events API and interactions:

| Payload | Example | Handling |
| --- | --- | --- |
| Events API | `app_mention`, `message`, `reaction_added` | Subscribe to events and grant corresponding bot/user scopes |
| Slash command | `/support-status` | Declare command and handle command payloads |
| Block Kit action | `Acknowledge`, `Resolve` buttons | Enable interactivity and handle `block_actions` |
| Modal | `view_submission`, `view_closed` | Handle submission/close and return response actions when envelope permits |
| App Home | `app_home_opened` | Handle tab-open event and update view if needed |

Socket Mode changes the payload-receiving transport, not the business structure of events or interactions. Payloads inside envelopes match those received over HTTP mode. Rules for user authorization, idempotency, stale button checks, and business state transitions still apply.

When using Bolt, listeners such as `app.event(...)`, `app.command(...)`, and action handlers are registered the same way as in HTTP mode. The Socket Mode adapter receives envelopes and passes payloads into Bolt. This is why Bolt is recommended if an application has multiple interaction types; it handles protocol mechanics and handler dispatch.

## 11. Combining Socket Mode with the Slack Web API

Socket Mode is only the event-receiving path. When the application needs to reply to mentions, post alerts, or update messages, it still calls the Slack Web API with the bot token:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Support request received. Event ID: " + eventId)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Separate the receiving and sending flows:

- The Socket Mode connection receives events and interactions using the app-level token.
- Bolt handlers acknowledge envelopes quickly and write events to the inbox.
- Workers read from the inbox/outbox, apply business logic, and send messages using the bot token.
- Web API responses are stored to trace channel, `ts`, and delivery outcomes.

Do not perform blocking synchronous HTTP Web API calls inside a handler before ACKing. If an immediate interaction reply is needed, use supported response payloads and acknowledge within the time limit; long tasks should move to workers.

Incoming Webhooks can still be used as a separate outbound mechanism. Socket Mode does not replace webhook URLs, nor does it turn a webhook URL into a token for opening WebSockets.

## 12. Reconnecting and Refreshing Connections

A Socket Mode connection is not permanent. Slack may request periodic refreshes or disconnect due to app configuration changes, network interruptions, or operational reasons. The application must be ready to open a new endpoint and keep receiving payloads.

Common control messages:

| Message | Meaning | Action |
| --- | --- | --- |
| `hello` | WebSocket connection established | Mark connection active and record safe metadata |
| `disconnect` with `reason: warning` | Slack warns the connection will close soon | Prepare to establish a new connection |
| `disconnect` with `reason: refresh_requested` | Slack requests session refresh | Obtain a new endpoint and reconnect |
| `disconnect` with `reason: link_disabled` | Socket Mode has been disabled in app settings | Stop infinite reconnects and report configuration error |
| WebSocket error/close | Network error or closed connection | Use SDK reconnect/backoff and monitor status |

Slack may send a warning before closing a connection and may send `refresh_requested`; the application must still handle disconnects without warning. The Java SDK's `SocketModeClient` provides `connectToNewEndpoint()` to obtain a new endpoint and reconnect. When using Bolt's `SocketModeApp`, let the adapter manage reconnects per the SDK version in use; do not build a competing reconnect loop around the SDK without a specific reason.

Do not continuously retry reconnecting without backoff when tokens are invalid or Socket Mode is disabled. Distinguish credential/configuration errors from transient network failures. Monitor connection state and readiness; a process should only be considered ready to receive events once the connection has opened successfully.

## 13. Multiple WebSocket Connections and Multi-Replica Deployments

Slack allows up to 10 concurrent open WebSocket connections for a single app. When multiple connections exist, each payload may be routed to any connection; the application should not assume Slack broadcasts the same payload to all connections or distributes them in a fixed order.

This affects deployment design:

- A simple single instance can maintain one Socket Mode connection.
- Multiple replicas can open multiple connections to increase availability or throughput, but total connections across the app must be counted so they do not exceed Slack's limit.
- All replicas must write commands/events into a shared inbox or durable broker.
- Idempotency and deduplication remain necessary because events may be redelivered when acknowledgements do not complete.
- Do not use local memory on each replica as the single source of truth for interactions or incidents.
- During rolling deploys, open new connections and verify they are active before closing old instances if the deployment strategy requires minimizing disruption.

Multiple connections do not mean each event is processed multiple times on every replica; Slack delivers a payload to one connection. However, the system still needs idempotency to protect against retries, redeliveries, or repeated user commands. A database inbox design with unique event keys and atomic worker claims lets replicas coordinate safely.

## 14. Socket Mode in the Spring Boot Lifecycle

Socket Mode is a long-running client, so its lifecycle should be managed alongside the Spring ApplicationContext:

1. Bind and validate both the app-level token and bot token on startup.
2. Create the Bolt `App` and register event/command/action handlers.
3. Create one `SocketModeApp` per app installation/connection strategy.
4. Start with `startAsync()` once the Spring context is ready.
5. Expose connection status so readiness/health checks reflect event-receiving capability.
6. On shutdown, stop accepting new work, let the inbox/outbox retain unprocessed work, and close the WebSocket client using the SDK version's lifecycle API.

Do not treat the Spring Boot web server listening on a port as proof that Socket Mode is working. An application can serve its HTTP health endpoint normally while the WebSocket has disconnected. Provide a dedicated health indicator for connection state, last connected timestamp, and pending event count.

If running multiple replicas, evaluate readiness according to the connection distribution design. Do not let all replicas restart simultaneously when a transient health probe fails; that can cause a reconnect storm or exceed connection limits. Use backoff, jitter, and controlled rolling restarts.

## 15. Protecting the App-Level Token and Bot Token

The `xapp-` app-level token grants permission to open Socket Mode connections. The `xoxb-` bot token grants API permissions per the granted bot scopes. Both must be protected:

- Retrieve tokens from a secret manager or protected environment.
- Do not commit tokens into `application.yml`, Gradle files, manifests, or repositories.
- Do not log Authorization headers, app tokens, bot tokens, or WebSocket URLs containing tickets.
- Grant `connections:write` to the app-level token and only necessary bot scopes to the bot token.
- Maintain accurate token mappings per Slack app/workspace installation.
- Revoke and regenerate tokens if exposure is suspected; roll out new secrets via rolling restarts or supported refresh mechanisms.
- If token rotation is enabled, handle access tokens and refresh tokens per Slack's workflow; do not assume the app-level token is immutable if the organization enabled rotation.

The app-level token is not a bot identity and should not be used as user/installation proof for business authorization. When receiving events, extract `team.id`, installation context, and user ID from payloads parsed by the SDK; verify they match installation data managed by the application.

## 16. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `apps.connections.open` returns `missing_scope` | App-level token lacks `connections:write` | Create/update app-level token with the right scope |
| `invalid_auth` when opening connection | Bot token used instead of app token, wrong token, or revoked token | Check `xapp-` token and secret source |
| Slack sends no events | Socket Mode not enabled, events not subscribed, or app not reinstalled after scope changes | Check app settings, event subscriptions, and installation |
| WebSocket fails to connect | Egress firewall/proxy blocks WebSockets or temporary URL expired | Check outbound TLS/WebSocket and let SDK fetch a new URL |
| Events received but Slack reports timeouts/retries | Envelopes not ACKed within deadline | Check handler latency, queue/database latency, and `envelope_id` ACK |
| Messages fail to send after receiving events | Bot token lacks `chat:write`, bot not in channel, or wrong channel | Check bot scopes, membership, and Web API responses |
| Events processed twice | Redeliveries, double-clicked interactions, or inbox lacks unique key | Use event IDs/idempotency keys and atomic transactions |
| Socket Mode drops periodically | Slack requested refresh or unstable network | Monitor `disconnect` reasons and SDK reconnect behavior |
| Spring Boot starts but receives no events | `startAsync()` did not run, wrong token, or connection not ready | Check startup logs and Socket Mode health indicator |
| `javax`/`jakarta` dependency conflict | Wrong adapter or WebSocket implementation selected | Use `bolt-jakarta-socket-mode` with compatible Jakarta/Tyrus 2.x for Spring Boot 3 |

Do not log tokens or ticket-bearing URLs while investigating. Log only error codes, connection states, safe app/workspace IDs, and necessary correlation IDs.

## 17. Testing Socket Mode

Testing should cover app configuration, envelope protocol, reconnects, and Spring integration:

| Test Case | Expected Result |
| --- | --- |
| App-level token has `connections:write` | `apps.connections.open` returns a WebSocket URL |
| Bot token used to open Socket Mode | Rejected; test verifies tokens are not mixed up |
| Socket Mode enabled and app subscribed to `app_mention` | Handler receives mention event |
| Envelope received | Application ACKs exact `envelope_id` within deadline |
| Duplicate envelope | Inbox deduplicates; business logic does not run twice |
| Interactive button payload | Action handler receives payload and checks permissions/version |
| Handler writes to inbox slowly or DB fails | Does not report success receipt if command is not durably saved |
| `refresh_requested` | Client fetches new endpoint and reconnects |
| WebSocket close/network interruption | SDK reconnects per policy; health state reflects disconnect |
| Token revoked | Connection stops working and configuration alert is emitted |
| Multiple replicas | Total connections stay within limit; shared inbox and idempotent handling |
| Spring context shutdown | Client stops gracefully, unprocessed work remains in inbox |

In unit tests, test Bolt handlers with sample payloads and mocked inboxes/services. In integration tests, use a test Slack app/workspace with a dedicated app-level token; verify real connections, event reception, acknowledgements, and Web API calls using the bot token. Never put production tokens in test logs or CI. You can simulate reconnects by closing the WebSocket or using debug reconnect mode if supported by the current SDK/Slack docs version.

## 18. Metrics and Operations

Monitor both connections and event processing:

- Socket Mode connection state: connecting, connected, reconnecting, disconnected.
- Timestamp of most recent `hello` and duration of each connection.
- Counts of `refresh_requested`, reconnects, WebSocket errors, and reconnect duration.
- Envelopes received by type: `events_api`, `interactive`, and commands.
- Time from envelope receipt to ACK; rate of late or failed ACKs.
- Events in inbox, pending event age, and deduplication counts.
- Handler/worker processing duration and error rates by action/event type.
- Failed Web API calls after receiving events, separated from Socket Mode transport errors.
- Active open connections across the app and alerts when approaching the limit.

Logs should contain `envelope_id`, event ID, workspace ID, payload type, connection state, and correlation ID. Do not log raw payloads containing `response_url`, trigger IDs, or unnecessary personal data. Alert when connections remain down longer than operational thresholds, acknowledgement latency rises, or inbox backlogs breach SLAs.

## 19. Implementation Principles

- Use an `xapp-` app-level token with the `connections:write` scope to open Socket Mode.
- Use an `xoxb-` bot token with bot scopes such as `chat:write` for the Web API; never mix up the two tokens.
- Enable Socket Mode, declare event subscriptions/interactivity, and install the app with required scopes.
- For Spring Boot 3, choose `bolt-jakarta-socket-mode` with compatible Jakarta WebSocket/Tyrus 2.x.
- Use Bolt `SocketModeApp` when handling Events API, slash commands, and Block Kit interactions; let Bolt manage the envelope protocol.
- Acknowledge every envelope within the deadline without waiting for long business tasks.
- Persist events to a durable inbox/queue and use idempotency to handle redeliveries safely.
- Do not hard-code WebSocket URLs; let the SDK obtain new endpoints and handle refreshes/reconnects.
- Manage connections with the Spring lifecycle, health checks, and graceful shutdown.
- Bound connection counts, coordinate multiple replicas via a shared inbox, and monitor backlogs.
- Protect app tokens, bot tokens, and ticketed URLs; track connection state, ack latency, and reconnects.

Socket Mode with `connections:write` provides an outbound WebSocket event-ingestion path suited for Java/Spring applications that do not want to expose a public Request URL. When the app-level token is properly separated from the bot token, the SDK manages connections, envelopes are acknowledged quickly, and events are persisted durably before business processing, the system can receive Slack events and interactions reliably across multi-replica deployments.

## References

- [Slack Developer Docs — Using Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Slack Developer Docs — Socket Mode for Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/guides/socket-mode/)
- [Slack Developer Docs — `connections:write` scope](https://docs.slack.dev/reference/scopes/connections.write/)
- [Slack Developer Docs — Tokens and app-level token rotation](https://docs.slack.dev/authentication/tokens/)
