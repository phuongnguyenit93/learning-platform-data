# Socket Mode Receives Data and Does Not Replace the Web API for Sending Notifications

Socket Mode and the Slack Web API handle two opposite directions of work. Socket Mode opens a WebSocket connection so Slack can deliver Events API payloads and user interactions to the application. When the application needs to proactively post notifications to a channel, DM, or thread, it still calls the Web API over HTTP—typically `chat.postMessage` using a bot token with the `chat:write` scope. An active WebSocket connection does not automatically grant permission to send messages, nor does it turn an `xapp-` token into a Web API token.

This lesson belongs to the **Events API and Socket Mode** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module teaches how to build a Slack notification system for Java/Spring applications using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit—including routing to channels or threads, protecting tokens, handling rate limits, retries, delivery failures, and testing. The focus here is distinguishing event ingestion from notification delivery, configuring both token types properly, handling Socket Mode envelopes, and combining the receiver with the sender in a Java/Spring application.

After this lesson, you will be able to:

- Explain how Socket Mode uses WebSockets to receive Events API and interactive payloads.
- Distinguish the `xapp-` app-level token from the `xoxb-` bot token.
- Configure `connections:write` for Socket Mode connections and `chat:write` for sending messages.
- Understand why Socket Mode does not replace `chat.postMessage` or Incoming Webhooks.
- Start Socket Mode using Bolt for Java and the Slack Java SDK.
- Acknowledge envelopes on time, persist events durably, and prevent duplicate processing.
- Manage reconnects, connection refreshes, and multiple WebSocket connections.
- Combine an inbound receiver with an outbound notification worker in Spring Boot.

## 1. Distinguishing the Two Directions: Receiving Data vs. Sending Notifications

A Slack app typically has two independent flows:

- **Inbound:** Slack sends events or user actions to the application. Examples: a user mentions the bot, sends a DM, clicks a Block Kit button, submits a modal, or invokes a slash command.
- **Outbound:** The application proactively sends messages, updates messages, adds reactions, or performs actions via Slack APIs.

Socket Mode handles the inbound flow via a WebSocket connection proactively opened by the application to Slack. The Web API handles the outbound flow via HTTP requests to methods such as `chat.postMessage`, `chat.update`, or `conversations.open`.

```text
                 SLACK PLATFORM
                       |
          +------------+-------------+
          |                          |
          | inbound payload          | outbound request
          v                          ^
   Socket Mode WebSocket             | HTTPS Web API
          |                          |
          v                          |
   SocketModeApp / Bolt              MethodsClient
          |                          ^
          v                          |
   Event / Interaction handler       Notification worker
          |                          ^
          v                          |
   Durable inbox / business service -+--- outbox / queue
```

For example, a user mentions the bot and asks for a ticket status. Socket Mode delivers `app_mention` to the listener. The application persists the command, acknowledges the envelope, looks up the ticket, and uses `chat.postMessage` to reply. Receiving the mention runs over WebSocket; sending the reply runs over the HTTP Web API. Even if a listener calls Bolt's `ctx.say()`, the SDK still executes the send via the Slack Web API underneath.

Do not view Socket Mode as a general-purpose bidirectional messaging API. The protocol provides responses to acknowledge envelopes and can carry response payloads for certain interactive requests; that is an interaction response mechanism, not a substitute for standalone notification creation APIs or durable message delivery pipelines.

## 2. What Types of Data Does Socket Mode Receive?

Socket Mode enables an application to use the Events API and interactive features without needing a public HTTP Request URL for those payloads. When Socket Mode is enabled, Slack sends events and interactive payloads over the app's WebSocket connection instead of an HTTP Request URL.

Common payloads:

| Envelope Type | Examples | Purpose |
|---|---|---|
| `events_api` | `app_mention`, `message`, `reaction_added` | Slack notifies that an event occurred |
| `interactive` | `block_actions`, `view_submission`, `view_closed` | User clicks a button, selects a menu item, or submits a modal |
| `slash_commands` | `/notify`, `/ticket` | User invokes an application command |

Socket Mode is a transport mechanism. It does not automatically subscribe to all events and does not automatically grant OAuth scopes. The application must still enable Event Subscriptions, select needed bot/user events, configure interactive features, and grant appropriate scopes. To receive `app_mention`, you must subscribe to that event and hold the matching permissions; merely enabling Socket Mode is insufficient.

Socket Mode also does not create business processing logic automatically. Listeners must still parse payloads, identify actors, verify permissions, persist data, and decide whether to send follow-up notifications.

## 3. Two Token Types Have Distinct Responsibilities

This is the easiest point to mix up when configuring Socket Mode:

| Token | Common Prefix | Token Type | Typical Scopes | Used For |
|---|---|---|---|---|
| App-level token | `xapp-` | App-level | `connections:write` | Calling `apps.connections.open` to open a Socket Mode WebSocket |
| Bot token | `xoxb-` | Bot | `chat:write`, required event scopes | Calling Web APIs and posting messages under bot identity |
| User token | `xoxp-` | User | `chat:write` or appropriate user scopes | Calling Web APIs on behalf of a user when genuinely needed by business rules |

`connections:write` is an app-level token scope authorizing generation of WebSocket URIs and connecting Socket Mode. It is not a message-sending scope. `chat:write` is a bot token or user token scope permitting posting messages via the Web API. Never pass an `xapp-` token to `Slack#methods(...)` expecting to call `chat.postMessage`.

Single-workspace apps typically maintain two separate secrets:

```text
SLACK_APP_TOKEN=xapp-...   # Socket Mode connection
SLACK_BOT_TOKEN=xoxb-...   # Web API message sending
```

Place both tokens in a secret manager or protected environment variables. Never log tokens into source code, logs, exception messages, or message contents. For apps installed across multiple workspaces, bot tokens are per-installation; when sending outbound messages, retrieve the token for the exact destination workspace.

## 4. Configuring the Slack App for Socket Mode and the Web API

In Slack app settings, perform these steps:

1. Go to **Settings → Basic Information**, create an App-Level Token with the `connections:write` scope, and store the `xapp-` value.
2. Go to **Settings → Socket Mode** and toggle **Enable Socket Mode** on.
3. Under **Features → Event Subscriptions**, enable subscriptions and select only the bot events or user events the application truly needs.
4. Under **Features → Interactivity & Shortcuts**, enable required interactions such as Block Kit buttons, shortcuts, or modals. When using Socket Mode, you do not need to enter an HTTP Request URL for these interactive payloads.
5. Under **OAuth & Permissions**, add the `chat:write` bot scope if the bot needs to send messages via the Web API.
6. Install or reinstall the app into the workspace so new scopes are granted to the installation.
7. Retrieve the `xoxb-` bot token from the installation and store it separately from the app-level token.

When Socket Mode is enabled, Events API and interactive payloads are sent exclusively over the WebSocket connection, not via an HTTP Request URL. Thus, an app may not need a public inbound endpoint for these payloads. However, if the app supports an OAuth installation flow across multiple workspaces, OAuth redirect/callback endpoints may still need separate deployment. Socket Mode replaces only the event/interaction-receiving Request URL, not every HTTP endpoint in the application.

Socket Mode fits when an application runs behind a firewall or avoids exposing public endpoints for Slack to push payloads. The server still needs outbound network access to Slack to call `apps.connections.open`, maintain WSS, and invoke HTTPS Web APIs.

Socket Mode only supports apps using granular permissions. Very old apps using classic permissions may need migration to granular permissions before enabling it. Check app status and distribution policies before adopting this architecture.

Distribution note: current Slack documentation states that Socket Mode apps are not yet permitted to be listed on the public Slack Marketplace. Slack supports deploying apps across an Enterprise organization using appropriate mechanisms. If a product requires public Marketplace listing, re-verify distribution rules and consider an HTTP Request URL for Events API/interactivity.

## 5. Socket Mode Connection Flow

A Socket Mode WebSocket URL is not a static URL defined by the application. The app-level token is used to call `apps.connections.open`; Slack returns a short-lived WSS URL that refreshes periodically.

```text
Java application
      |
      | HTTPS POST apps.connections.open
      | Authorization: Bearer xapp-...
      v
Slack Web API
      |
      | response: { ok: true, url: "wss://..." }
      v
Java WebSocket client
      |
      | connect to returned WSS URL
      v
Slack Socket Mode server
      |
      | hello
      | events_api / interactive / slash_commands envelopes
      v
Bolt listeners / SocketModeClient
```

Upon successful connection, Slack sends `hello` with app and connection details. `approximate_connection_time` helps estimate connection lifetime. Do not hard-code WSS URLs or persist old URLs for reuse after restarts; let the SDK request new URLs and reconnect.

## 6. Envelopes and ACK in Socket Mode

A Socket Mode message contains a payload, `envelope_id`, `type`, and an `accepts_response_payload` flag:

```json
{
  "envelope_id": "unique-envelope-id",
  "type": "events_api",
  "accepts_response_payload": false,
  "payload": {
    "type": "event_callback",
    "event_id": "Ev123",
    "event": {
      "type": "app_mention",
      "user": "U123",
      "channel": "C123",
      "text": "<@B123> status of ticket SUP-2041?"
    }
  }
}
```

`envelope_id` identifies the message the application must acknowledge. The application sends a response over the WebSocket containing at least the same `envelope_id`:

```json
{
  "envelope_id": "unique-envelope-id"
}
```

Slack requires acknowledging every envelope to confirm the application received the payload. With the Java Slack SDK, Socket Mode guidelines require ACKing within three seconds. If an interactive envelope has `accepts_response_payload=true`, the response may include a reply payload appropriate for the interaction type. Do not send arbitrary notification messages inside an ACK; use the Web API for standalone notifications.

An ACK confirms envelope receipt, not business completion. An application can acknowledge after durably saving a command to an inbox, then run business logic and send messages via the Web API in another worker. If you ACK first and attempt to persist work afterward, a database error after ACK can lose the request.

For Events API payloads received via Socket Mode, Slack describes the WebSocket as pre-authenticated, so per-event HMAC signature verification is unnecessary unlike HTTP Request URL ingestion. This applies only to WebSocket channel authenticity; the application must still validate schemas, app/installation context, and user business permissions before executing actions.

## 7. Why ACK Fast Yet Still Process Durably?

Listeners should not hold envelopes open while calling multiple services or waiting on the Web API to send messages. A sound processing flow:

1. Receive the envelope.
2. Validate the envelope type and required fields.
3. Write the event/interaction command to a durable inbox in a short transaction.
4. ACK the envelope within Slack's deadline.
5. Worker picks up the saved command and runs business logic.
6. If notifications must be sent, the worker calls the Web API using the appropriate bot token.
7. Persist delivery results, including channel ID and message timestamp.

For example, upon receiving `app_mention`, the listener only needs to save the event ID, workspace, user ID, channel, sanitized text, and ingestion time. Post-ACK, the worker parses the request, checks ticket read permissions, looks up data, and posts the reply via `chat.postMessage`.

Use `event_id` or an appropriate idempotency key to prevent processing an event multiple times. When ACKs miss the deadline, Slack may retry envelopes; on reconnects or worker restarts, the same business operation may also be recovered. Never assume an event arrives strictly once. A unique constraint in the inbox stops duplicate events from creating two business commands or two notifications.

## 8. Using Bolt for Java to Receive Events

The Slack Java SDK provides `bolt-socket-mode` to connect a Bolt `App` to Socket Mode. For Spring Boot 3 applications using Jakarta APIs, use `bolt-jakarta-socket-mode`. Pick one variant compatible with your project's WebSocket stack; never include both `javax` and `jakarta` adapters in the same application.

Maven dependency example for Spring Boot 3/Jakarta:

```xml
<properties>
    <slack-sdk.version>1.59.0</slack-sdk.version>
</properties>

<dependencies>
    <dependency>
        <groupId>com.slack.api</groupId>
        <artifactId>bolt</artifactId>
        <version>${slack-sdk.version}</version>
    </dependency>
    <dependency>
        <groupId>com.slack.api</groupId>
        <artifactId>bolt-jakarta-socket-mode</artifactId>
        <version>${slack-sdk.version}</version>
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
</dependencies>
```

Slack Java SDK modules should share the same version. Version `1.59.0` here illustrates the dependency sample from the Socket Mode guide; when creating a new project, choose a current compatible release from the Java SDK Reference and pin versions uniformly. If using Spring Boot 2 or a `javax.websocket` stack, pick `bolt-socket-mode` with matching `javax` dependencies instead of the Jakarta adapter.

Environment configuration example:

```yaml
slack:
  app-token: ${SLACK_APP_TOKEN}
  bot-token: ${SLACK_BOT_TOKEN}
  app-id: ${SLACK_APP_ID}
```

## 9. Initializing Bolt App and `SocketModeApp`

For single-workspace apps, `AppConfig.singleTeamBotToken` configures the bot token so Bolt can invoke Web APIs when needed. `SocketModeApp` takes the app-level token to open the WebSocket connection.

```java
import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;
import com.slack.api.bolt.jakarta_socket_mode.SocketModeApp;
import com.slack.api.model.event.AppMentionEvent;

public final class SlackSocketModeBootstrap {
    private SlackSocketModeBootstrap() {}

    public static SocketModeApp create(
            String botToken,
            String appToken,
            InboundEventInbox eventInbox) {

        AppConfig appConfig = AppConfig.builder()
                .singleTeamBotToken(botToken)
                .build();

        App app = new App(appConfig);
        app.event(AppMentionEvent.class, (req, ctx) -> {
            // Persist before ACK; a worker handles the longer business flow.
            eventInbox.accept(req);
            return ctx.ack();
        });

        return new SocketModeApp(appToken, app);
    }
}
```

`InboundEventInbox` is an application interface injected into the factory. It receives the Bolt request to persist both the event and metadata needed for reconciliation—especially `event_id` when provided by the request. To run standalone, call `start()` to open the connection and block the current thread; in Spring or lifecycle-managed processes, `startAsync()` avoids blocking the startup thread. When stopping the application, close the Socket Mode client via the lifecycle API of your SDK version to release the WebSocket and background threads.

`ctx.ack()` confirms the envelope. `eventInbox.accept(...)` must persist the event durably before ACK. If persistence fails, do not return a successful ACK; handle errors per listener retry policy and ensure the inbox has an idempotency key. Do not call `ctx.say()` or wait for `chat.postMessage` before ACKing if work might take long; let workers send replies afterward.

## 10. Integrating the Receiver into Spring Boot

In Spring Boot, separate Bolt app configuration from Socket Mode startup components. Example:

```java
import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;
import com.slack.api.bolt.jakarta_socket_mode.SocketModeApp;
import com.slack.api.model.event.AppMentionEvent;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackSocketConfiguration {
    @Bean
    App slackBoltApp(
            @Value("${slack.bot-token}") String botToken,
            InboundEventInbox eventInbox) {

        AppConfig config = AppConfig.builder()
                .singleTeamBotToken(botToken)
                .build();

        App app = new App(config);
        app.event(AppMentionEvent.class, (req, ctx) -> {
            eventInbox.storeAppMention(req);
            return ctx.ack();
        });
        return app;
    }

    @Bean
    SocketModeApp slackSocketModeApp(
            @Value("${slack.app-token}") String appToken,
            App slackBoltApp) {
        return new SocketModeApp(appToken, slackBoltApp);
    }
}
```

```java
import com.slack.api.bolt.jakarta_socket_mode.SocketModeApp;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class SlackSocketModeRunner implements ApplicationRunner {
    private final SocketModeApp socketModeApp;

    public SlackSocketModeRunner(SocketModeApp socketModeApp) {
        this.socketModeApp = socketModeApp;
    }

    @Override
    public void run(ApplicationArguments args) {
        socketModeApp.startAsync();
    }
}
```

`InboundEventInbox.storeAppMention` should persist the event along with essential metadata such as event ID, workspace, user, and channel to a database or durable queue in a short operation. For multi-workspace apps, do not use `singleTeamBotToken`; configure an OAuth installation store and resolve bot tokens by workspace/enterprise installation. The Socket Mode app-level token still governs the app-level connection, while outbound bot tokens are chosen per installation.

In production, add a health indicator for WebSocket state, token-free structured logging, graceful shutdown, concurrency limits, and reconnect monitoring. The `ApplicationRunner` above only illustrates startup; shutdown must invoke the lifecycle API matching the SDK version pinned in the project.

## 11. Sending Notifications via the Web API After Receiving Events

Socket Mode listeners do not send messages merely by ACKing envelopes. To create new notifications, use `MethodsClient` or `AsyncMethodsClient` with the bot token.

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackWebApiConfiguration {
    @Bean
    MethodsClient slackMethods(
            @Value("${slack.bot-token}") String botToken) {
        return Slack.getInstance().methods(botToken);
    }
}
```

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import org.springframework.stereotype.Service;

@Service
public class SlackNotificationSender {
    private final MethodsClient methods;

    public SlackNotificationSender(MethodsClient methods) {
        this.methods = methods;
    }

    public String send(String channelId, String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(req -> req
                .channel(channelId)
                .text(text));

        if (!response.isOk()) {
            throw new IllegalStateException(
                    "Slack rejected message: " + response.getError());
        }
        return response.getTs();
    }
}
```

The call above is an HTTP Web API request to `chat.postMessage`, using a bot token with `chat:write`. Slack returns `ok` to indicate the business outcome; HTTP 200 does not automatically guarantee `ok=true`. Upon success, save `channel` and `ts` to update messages or reply in threads later.

In multi-workspace apps, `MethodsClient` must be created or retrieved using the token of the matching workspace installation. Never use workspace A's bot token to post to a channel in workspace B. When posting to private channels, the bot must have channel access; when sending DMs, open or obtain an appropriate conversation ID.

## 12. Using `AsyncMethodsClient` for Notification-Sending Workers

In high-event systems, workers can send notifications using `AsyncMethodsClient` to avoid blocking threads waiting for HTTP responses. This is still the HTTP Web API, not Socket Mode WebSocket.

```java
import com.slack.api.Slack;
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.util.concurrent.CompletableFuture;

public class AsyncSlackSender {
    private final AsyncMethodsClient methods;

    public AsyncSlackSender(String botToken) {
        this.methods = Slack.getInstance().methodsAsync(botToken);
    }

    public CompletableFuture<String> send(String channelId, String text) {
        return methods.chatPostMessage(req -> req
                        .channel(channelId)
                        .text(text))
                .thenApply((ChatPostMessageResponse response) -> {
                    if (!response.isOk()) {
                        throw new IllegalStateException(response.getError());
                    }
                    return response.getTs();
                });
    }
}
```

The async client includes queueing and rate-limit support. Workers must still inspect `response.isOk()`, handle exceptions, save outcomes, and enforce retry budgets. Do not mark the outbox `SENT` right when creating the `CompletableFuture`; update it only after the future completes with a successful response.

For important notifications, write events to an outbox before processing. Socket Mode receives events and writes to the inbox; business services create notification commands; workers deliver via the Web API; delivery outcomes are persisted. Thus, a Socket Mode disconnect does not lose durably persisted notification commands.

## 13. Incoming Webhooks Are Also a Separate Sending Path

In addition to the Web API, Slack supports Incoming Webhooks. A Webhook URL is a dedicated HTTPS endpoint bound to a configured channel granted during installation. Applications can POST payloads to this URL to send messages without using `chat.postMessage`.

Incoming Webhooks do not run over Socket Mode either. They are an independent outbound mechanism:

| Mechanism | Data Direction | Invocation Method | Target |
|---|---|---|---|
| Socket Mode | Inbound | WebSocket connection from app to Slack | Slack pushes events/interactions to app |
| Web API `chat.postMessage` | Outbound | HTTPS POST to `slack.com/api/chat.postMessage` | Specified channel or conversation ID |
| Incoming Webhook | Outbound | HTTPS POST to webhook URL | Channel bound to the webhook configuration |

If you need flexible channel routing, opening DMs, updating messages, or managing threads via conversation IDs and timestamps, the Web API is usually more suitable. If you only need to post to a fixed channel via a configured URL, Incoming Webhooks can be simpler. Both approaches are independent of Socket Mode.

Do not confuse the `xapp-` app-level token with an Incoming Webhook URL. A Webhook URL is a secret capable of posting messages to the configured destination; protect it as a credential and never log or commit it to repositories.

## 14. Event Subscriptions Still Must Be Configured

Socket Mode only replaces the transport to the Request URL; it does not automatically decide which events Slack will send. In app settings, you must still declare needed bot events or user events and grant matching scopes.

Examples:

| Need | Example Event/Subscription | Scope or Config to Check |
|---|---|---|
| Receive bot mentions | `app_mention` | `app_mentions:read` and bot event registration |
| Receive DMs to bot | `message.im` | Event subscription and appropriate DM read permissions |
| Receive reactions | `reaction_added` | Event subscription and related content read scopes if needed |
| Receive button clicks | `block_actions` | Enable Interactivity; not a standard bot event subscription |
| Receive slash commands | Declared slash command | Enable command and handle interactive payload |
| Receive modal submissions | `view_submission` | Enable Interactivity and handle modal callbacks |

Exact scope names depend on event type and token type; request only the minimum required permissions. When changing scopes, reinstall the app if Slack requires it so the installation receives the updated grants.

## 15. Reconnecting and Refreshing Connections

A Socket Mode connection does not stay open indefinitely. Slack requires applications to prepare for periodic connection refreshes, typically every few hours. Applications may receive disconnect reasons such as `warning`, `refresh_requested`, or `link_disabled`.

| Signal | Meaning | Action |
|---|---|---|
| `hello` | Connection established | Mark receiver connected and log connection metadata |
| `disconnect` with `warning` | Slack warns the connection will close soon | Prepare to open a new connection if continuous availability is needed |
| `disconnect` with `refresh_requested` | Slack requests refreshing the connection | Obtain a new WSS URL and reconnect |
| `disconnect` with `link_disabled` | Socket Mode was disabled in app settings | Report config issue and avoid infinite retries |
| Network close/error | Connection dropped unexpectedly | Use reconnect/backoff, observe errors, and restore subscription handling |

Do not retain a single WSS URL long-term; fetch new URLs via the SDK or `apps.connections.open`. Slack permits up to 10 concurrent WebSocket connections per app. When maintaining multiple connections, payloads can arrive on any connection; do not assume round-robin distribution or that an event always returns to the same process.

Multiple connections can support rolling restarts or boost ingestion capacity, but they do not replace a durable inbox and idempotency. If running multiple replicas, all replicas must share a common event/inbox store and claim mechanism to prevent processing the same event twice.

## 16. Handling Events and Notifications in the Same Architecture

A practical architecture can separate four components:

| Component | Responsibility |
|---|---|
| Socket Mode receiver | Maintain WebSocket, receive envelopes, and dispatch to Bolt listeners |
| Inbound event inbox | Record event ID, workspace, event type, and normalized payload; deduplicate |
| Business processor | Verify actor, permissions, business data, and create notification commands |
| Outbound sender | Deliver via `MethodsClient`, `AsyncMethodsClient`, or Incoming Webhook; persist outcomes |

Mention flow example:

1. Slack sends `app_mention` over Socket Mode.
2. Bolt listener receives the event and writes to the inbox using `event_id`.
3. Listener ACKs the envelope.
4. Worker reads the inbox and validates user, workspace, content, and ticket access permissions.
5. Worker constructs the reply and creates a notification command.
6. Outbox publisher calls `chat.postMessage` using a bot token with `chat:write`.
7. When response is `ok:true`, save `channel` and `ts`.

If an event updates a ticket and must notify multiple channels, create separate delivery records per destination. Never let the listener hold the WebSocket callback waiting for all outbound requests to complete.

## 17. Example Sender with Error Handling

The Web API may return HTTP 200 with `ok:false`, or the request may fail due to network/HTTP errors. The sender must distinguish these categories:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;

public class SlackMessageGateway {
    private final MethodsClient methods;

    public SlackMessageGateway(MethodsClient methods) {
        this.methods = methods;
    }

    public ChatPostMessageResponse post(String channelId, String text)
            throws IOException, SlackApiException {

        ChatPostMessageResponse response = methods.chatPostMessage(req -> req
                .channel(channelId)
                .text(text));

        if (!response.isOk()) {
            // Business/API error such as channel_not_found or missing_scope.
            throw new IllegalStateException(
                    "Slack API rejected the message: " + response.getError());
        }
        return response;
    }
}
```

In production implementations, do not throw a single generic exception and retry everything. Errors like `missing_scope`, `not_in_channel`, or `channel_not_found` require fixing permissions/routing. HTTP 429 requires obeying `Retry-After`; timeouts after sending a request can leave an indeterminate outcome that requires reconciliation before retrying. Use an outbox and persist `event_id` for resilient processing.

## 18. Testing Socket Mode and the Web API Separately

Test the receiver and sender as two independent adapters, then test the integrated flow:

| Test Group | Scenario | Expected Result |
|---|---|---|
| Token | App token missing `connections:write` | Socket Mode connection fails to open; config error clearly reported |
| Token | Using `xapp-` for `chat.postMessage` | Web API rejects authenticating as bot token; sender test catches misconfiguration |
| Token | Bot token missing `chat:write` | Web API returns scope error; delivery is not marked successful |
| Receiver | Receives `hello` | Receiver transitions to connected state |
| Receiver | Receives `events_api` envelope | Listener saves event and ACKs exact envelope ID |
| Receiver | Receives `interactive` envelope | Bolt dispatches right action/view handler and ACKs |
| Receiver | Fails to ACK within deadline | Test observes retry/redelivery and idempotency |
| Receiver | Connection refresh/disconnect | Client reconnects and keeps receiving payloads |
| Receiver | Two active connections | Events can hit any connection; inbox deduplicates |
| Sender | `chat.postMessage` returns `ok:true` | Stores channel ID and message timestamp |
| Sender | Response `ok:false` | Logs error code, does not mark `SENT` |
| Sender | HTTP 429 | Retries per `Retry-After` and rate-limit policy |
| Sender | Timeout after sending request | Transitions to `UNKNOWN`/reconcile per policy |
| Integration | Bot mention leads to reply | Inbound over Socket Mode, outbound over Web API |
| Integration | Slack WebSocket drops while outbox still has jobs | Sender continues processing persisted jobs while Web API works |

Mock `SocketModeClient` or Bolt listeners to test dispatch/ACK without connecting to a real workspace. Use a mock HTTP server or mock `MethodsClient` to test outbound responses and errors. An integration test against a sandbox workspace should verify app settings, event subscriptions, bot scopes, channel membership, and actual message delivery.

## 19. Common Misconceptions

**Socket Mode can send messages on its own.** Socket Mode receives events and interactions over WebSocket. ACKs only confirm envelopes; new messages still require the Web API or Incoming Webhooks.

**An app-level token can call any Web API.** `xapp-` with `connections:write` opens the Socket Mode connection. `chat.postMessage` requires a bot/user token with `chat:write`.

**Enabling Socket Mode is enough to receive all events.** You still must enable Event Subscriptions, select events, and grant matching scopes.

**No public endpoint means the app needs no HTTP.** The app still makes outbound HTTPS Web API calls; OAuth install/redirect endpoints may still require public HTTP URLs.

**ACKing an envelope means business logic is complete.** An ACK only confirms receipt. Persist commands before ACKing, then process business logic and send messages in workers.

**WebSocket connections never drop.** Slack refreshes connections periodically; applications must support reconnects and graceful shutdown.

**Multiple connections always split events evenly.** Slack can route payloads to any open connection; never rely on ordering or affinity.

**Socket Mode removes authorization checks.** The WebSocket channel is authenticated, but actors must still be checked for business permissions on resources before mutating state.

**`ctx.say()` sends over Socket Mode.** Bolt provides a convenient helper, yet message sending still uses the Web API underneath.

## 20. Complete Example: Receiving an Event and Sending an Alert

Suppose a monitoring system sends an alert into the backend via an internal message broker. A worker persists the incident and creates a notification command. Simultaneously, staff can mention the bot in Slack to ask about incident status.

When a staff member mentions the bot, Socket Mode delivers `app_mention` to the Bolt listener. The listener writes the event to the inbox and ACKs the envelope. The business processor verifies workspace and user, looks up the incident, and builds a reply. The outbound sender uses `MethodsClient` with an `xoxb-` bot token holding `chat:write` to call `chat.postMessage` into the appropriate channel or thread.

When monitoring opens a new incident, the notification worker also calls `chat.postMessage` over the Web API. It does not need to wait for Socket Mode to receive any event. If the WebSocket is reconnecting while the HTTPS Web API remains operational, workers can still deliver alerts. Conversely, if the Web API is failing while Socket Mode still receives mentions, the receiver can still ACK and persist requests; the sender will retry from the outbox once the API recovers.

Separating the two flows lets the application receive interactive inputs without a public inbound endpoint while still sending proactive notifications via APIs with proper scopes and tokens.

## References

- [Slack: Using Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Slack Java SDK: Socket Mode](https://docs.slack.dev/tools/java-slack-sdk/guides/socket-mode/)
- [Slack Java SDK: Using the Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Slack: `apps.connections.open`](https://docs.slack.dev/reference/methods/apps.connections.open/)
- [Slack: `connections:write` scope](https://docs.slack.dev/reference/scopes/connections.write/)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: `chat:write` scope](https://docs.slack.dev/reference/scopes/chat.write/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)

## Conclusion

Socket Mode is the inbound transport: Slack pushes Events API and interactive payloads to the app over a WebSocket opened with an `xapp-` app-level token holding `connections:write`. The Web API is the outbound transport: the application calls HTTPS methods like `chat.postMessage` using an `xoxb-` bot token holding `chat:write`. Listeners must ACK each envelope on time and persist work durably before ACKing; workers send notifications via the Web API and record `channel` and `ts`. By cleanly separating the receiver, inbox, business processor, and sender, the application can accept interactions behind a firewall while still delivering proactive alerts with proper authorization, retries, and delivery state tracking.
