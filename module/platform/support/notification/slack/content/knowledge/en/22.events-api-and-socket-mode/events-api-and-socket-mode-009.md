# Bolt for Java for Routing Events, Actions, and Acknowledgments

Bolt for Java is Slack's framework that helps Java applications receive requests from Slack, route events or interactions to appropriate handlers, and return acknowledgments according to Slack's protocol. Within a Spring application, Bolt can serve as the Slack integration layer; business services still handle authorization, incident updates, state persistence, and notification creation.

For `SUPPORT_NOTIFICATION_SLACK`, distinguish three flows: the Events API sends events such as mentions or messages; Interactivity sends actions such as buttons, selects, and modal submissions; the Web API is called by the application to send messages, ephemeral responses, or update views. Bolt routes inbound requests to handlers; handlers must confirm requests within deadlines before running or offloading long tasks to workers.

## 1. Where Does Bolt Sit in the Architecture?

A Slack application typically consists of these layers:

1. **Slack transport:** HTTP Events API or Socket Mode delivers requests/envelopes from Slack to the application.
2. **Bolt app:** verifies requests per configuration, parses payloads, and selects registered listeners.
3. **Handler:** handles specific event/action types, extracting actor, conversation, and action data.
4. **Application service:** enforces permissions, runs business logic, and persists state.
5. **Slack Web API client:** sends messages, ephemeral responses, opens/updates modals, or performs other Slack operations.

~~~mermaid
flowchart TD
    A[Slack Events API / Interactivity] --> B[HTTP endpoint or Socket Mode]
    B --> C[Bolt for Java App]
    C --> D{Route by payload}
    D --> E[Event listener]
    D --> F[Action / command / view listener]
    E --> G[Application service]
    F --> G
    G --> H[Database / Outbox]
    G --> I[Slack Web API]
    H --> J[Background worker]
    J --> I
~~~

Bolt handles routing and the Slack protocol. It does not decide which users should receive incidents, replace database transactions, or guarantee exactly-once notification delivery. Those responsibilities belong to business services and the delivery pipeline.

## 2. Initializing the Bolt App

Add Bolt for Java dependencies and choose the adapter matching your transport. Use the exact same compatible version across Java Slack SDK artifacts; avoid mixing different versions between `bolt`, `bolt-servlet`, or `bolt-socket-mode`.

In a single-workspace development app, configure the signing secret and bot token via a secret manager or environment variables:

~~~java
import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;

public final class SlackBoltConfiguration {

    public App createApp() {
        AppConfig config = new AppConfig();
        config.setSigningSecret(requiredEnv("SLACK_SIGNING_SECRET"));
        config.setSingleTeamBotToken(requiredEnv("SLACK_BOT_TOKEN"));

        return new App(config);
    }

    private String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration: " + name);
        }
        return value;
    }
}
~~~

This illustrates configuration for a single installation. In multi-workspace production setups, use Bolt's OAuth/installation store mechanism and resolve credentials by the request's team or enterprise context. Do not use a single static bot token across workspaces. Never write tokens or signing secrets into logs.

`SLACK_SIGNING_SECRET` verifies HTTP requests from Slack; the bot token calls the Web API under granted permissions. The two values serve different purposes and cannot replace each other.

## 3. Routing the Events API with Event Listeners

The Events API sends subscribed events to your endpoint. Bolt lets you register handlers by event class. For example, `app_mention` can be handled separately from `message` events:

~~~java
import com.slack.api.bolt.App;
import com.slack.api.model.event.AppMentionEvent;
import com.slack.api.model.event.MessageEvent;

public class SlackEventRoutes {

    public void register(App app, IncidentEventService incidents) {
        app.event(AppMentionEvent.class, (req, ctx) -> {
            AppMentionEvent event = req.getEvent();

            incidents.handleMention(
                event.getUser(),
                event.getChannel(),
                event.getText(),
                event.getTs()
            );

            return ctx.ack();
        });

        app.event(MessageEvent.class, (req, ctx) -> {
            MessageEvent event = req.getEvent();

            // Only process message types and conversations needed by the app.
            if (event.getSubtype() == null && event.getText() != null) {
                incidents.inspectMessage(
                    event.getUser(),
                    event.getChannel(),
                    event.getText()
                );
            }

            return ctx.ack();
        });
    }
}
~~~

Event classes and getters must match the models in your Slack SDK version. The example illustrates two separate routes; it does not mean an app should subscribe to all workspace messages. Subscribe only to necessary events and grant matching OAuth scopes.

An event handler typically needs to:

- Extract user, channel, timestamp, and event data from the Bolt-parsed payload.
- Check `subtype` or conditions to avoid processing bot-generated messages unless required by business rules.
- Pass minimal data to the application service.
- Acknowledge the request within the deadline.
- Use the envelope's event ID as a deduplication key if the event is stored or processed asynchronously.

Do not treat an event payload as an authorized command. For instance, an event mentioning an incident only supplies context; the service must still verify that the user has permission to view the incident before returning data.

## 4. Routing Buttons and Selects with Action Listeners

When users interact with Block Kit, Slack sends an interactive payload. `action_id` is the routing key to the registered handler; `value` is data attached by the application to the element to reference a business object.

Button example:

~~~java
ButtonElement ackButton = ButtonElement.builder()
    .actionId("ack_incident")
    .text(PlainTextObject.builder().text("Acknowledge").build())
    .value("INC-1042")
    .style("primary")
    .build();
~~~

Route registration:

~~~java
import com.slack.api.bolt.App;

public class SlackActionRoutes {

    public void register(App app, InteractionQueue queue) {
        app.blockAction("ack_incident", (req, ctx) -> {
            var payload = req.getPayload();
            var action = payload.getActions().get(0);

            String actorUserId = payload.getUser().getId();
            String channelId = payload.getChannel().getId();
            String incidentId = action.getValue();

            queue.enqueue(new IncidentAssignmentCommand(
                payload.getTeam().getId(),
                actorUserId,
                channelId,
                incidentId
            ));

            return ctx.ack();
        });
    }
}
~~~

The handler simply enqueues a minimal command and acknowledges. Workers enforce permissions and incident state transitions afterward. In real implementations, validate nulls and payload structure for the interaction type; do not assume every action has `channel`, `team`, or an element in `actions`.

Do not use `action_id` or `value` as proof of identity. `action_id` is a route name; `value` is reference data. Actor identity comes from `user` in the verified payload. The backend must still confirm the actor has permission to claim the incident and that the incident has not already been claimed.

### Other Interactive Routes

Bolt supports distinct listeners for different interaction types:

| Interaction Type | Common Bolt Route | Purpose |
|---|---|---|
| Buttons, selects, date pickers in Block Kit | `blockAction(actionId, handler)` | Handle actions from messages or views |
| Slash command | `command(commandName, handler)` | Receive commands like `/incident-status` |
| Global/message shortcut | `globalShortcut` or `messageShortcut` | Launch a workflow from Slack |
| Modal submit | `viewSubmission(callbackId, handler)` | Validate and receive form data |
| Modal close | `viewClosed(callbackId, handler)` | Clean up temporary state when users close views |
| App Home opened | Event listener for `app_home_opened` | Render or update the Home tab |

Method names and handler signatures can vary across major versions. Check the Bolt for Java API for your project's version before copying examples verbatim.

## 5. Acknowledgment Is Part of the Protocol

Slack requires interactive requests to be acknowledged quickly; for many Events API and interactive requests, the common window is around 3 seconds. If the application takes too long before returning an acknowledgment, Slack may mark the request timed out and retry or show an error to the user.

In Bolt, handlers return a response built with `ctx.ack()` or an overload suited to the request type. For example:

~~~java
app.command("/incident-status", (req, ctx) -> {
    String userId = ctx.getRequestUserId();
    return ctx.ack("Command received. Checking incident status.");
});
~~~

For block actions, an empty acknowledgment is usually sufficient if the application will send a separate follow-up:

~~~java
app.blockAction("ack_incident", (req, ctx) -> {
    interactionQueue.enqueue(toCommand(req.getPayload()));
    return ctx.ack();
});
~~~

Acknowledgment does not imply:

- Business logic has committed.
- A message has been posted to the channel.
- The actor received an ephemeral message.
- The user has read or agreed to the result.

Use concise acknowledgment copy to confirm receipt if the interaction type supports a visible response. Final results should be delivered after business services confirm success or failure.

## 6. Do Not Execute Long Tasks Before Acking

The following activities can push handlers past the deadline:

- Querying multiple external systems.
- Running heavy reports or database queries.
- Waiting on a long-running business transaction.
- Making multiple Slack Web API calls.
- Uploading files or assembling large payloads.
- Waiting for users or another service to respond.

For long tasks, verify the request, validate required fields, enqueue the work, and return an acknowledgment. Queues must be durable if dropping interactions is unacceptable; in-memory queues can lose jobs during process restarts.

Recommended processing flow:

1. Bolt receives and verifies the request.
2. Handler extracts event/action ID, actor, workspace, and business reference.
3. Handler writes a command to a queue/outbox with deduplication.
4. Handler returns `ctx.ack()` immediately after enqueuing succeeds.
5. Worker verifies permissions, updates business state, and saves the outcome.
6. Worker sends ephemeral feedback to the actor or updates a shared message based on the outcome.

If enqueuing fails, do not return a successful acknowledgment and silently drop the request. Return an appropriate error response if still within the deadline; log the queue failure for operational investigation.

## 7. Handling Event Retries and Preventing Duplicate Processing

Slack may resend events when endpoints time out or fail to acknowledge. The Events API provides `event_id` in event envelopes and retry headers like `X-Slack-Retry-Num`/`X-Slack-Retry-Reason`. Bolt helps parse requests, but applications still need idempotency at the business layer.

For events persisted for asynchronous processing:

- Use `event_id` as a stable deduplication key for event envelopes.
- Define a unique constraint in the database rather than merely checking with a SELECT before INSERT.
- Write event receipt and command/outbox records in the same transaction when durability guarantees are needed.
- If an event has already been processed, acknowledge the retry without repeating side effects.
- Log retry headers for observability, but never use them as unique keys.

For action payloads, not every interaction carries an `event_id` like the Events API. You can use appropriate interaction references combining team, user, action, message/view reference, and action timestamp; design keys around business semantics so double clicks do not assign an incident twice.

For instance, an incident claim command should enforce a business guard in the database:

~~~sql
UPDATE incident
SET assignee_user_id = :actor_user_id,
    status = 'ACKNOWLEDGED'
WHERE incident_id = :incident_id
  AND assignee_user_id IS NULL
  AND status = 'OPEN';
~~~

Check the updated row count to determine whether the user actually claimed the incident or if it was already claimed. Deduplicating only Slack events without protecting business updates still leaves race conditions when users click buttons concurrently.

## 8. Spring Boot with Bolt in HTTP Mode

HTTP mode fits when the application exposes a public endpoint where Slack sends Events API and Interactivity requests. Bolt provides a servlet adapter; Spring Boot apps can register the adapter at a path such as `/slack/events`. Exact registration details depend on the servlet container and Bolt version.

Servlet registration configuration example:

~~~java
@Configuration
public class SlackBoltHttpConfiguration {

    @Bean
    public App slackBoltApp(
        SlackEventRoutes eventRoutes,
        SlackActionRoutes actionRoutes,
        IncidentEventService incidents,
        InteractionQueue queue
    ) {
        App app = createConfiguredBoltApp();
        eventRoutes.register(app, incidents);
        actionRoutes.register(app, queue);
        return app;
    }

    @Bean
    public ServletRegistrationBean<SlackAppServlet> slackEventsServlet(App app) {
        SlackAppServlet servlet = new SlackAppServlet(app);
        return new ServletRegistrationBean<>(servlet, "/slack/events");
    }
}
~~~

`createConfiguredBoltApp()` represents the `App`/`AppConfig` setup from earlier. `SlackAppServlet` imports and constructors must match your `bolt-servlet` artifact and version. If the project already uses a servlet container or custom adapter, maintain a single ingestion point and avoid duplicate path registrations.

In Slack app configuration, set the same request URL for Events API and Interactivity if the Bolt adapter handles both payload types at that endpoint. If deploying two separate endpoints, configure routes accordingly and ensure both go through Bolt pipelines with request verification.

## 9. Socket Mode with Bolt for Java

Socket Mode changes the transport between Slack and the application: instead of Slack calling a public HTTP endpoint, the application opens a WebSocket connection to Slack. Bolt still routes events/actions to the same registered handlers.

Startup example:

~~~java
import com.slack.api.bolt.App;
import com.slack.api.bolt.socket_mode.SocketModeApp;

public class SlackSocketModeRunner {

    public void start(App app) throws Exception {
        String appToken = requiredEnv("SLACK_APP_TOKEN");
        SocketModeApp socketModeApp = new SocketModeApp(appToken, app);
        socketModeApp.start();
    }

    private String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration: " + name);
        }
        return value;
    }
}
~~~

Socket Mode requires an app-level token with the `connections:write` scope (usually prefixed with `xapp-`) and a bot token/installation to call the Web API. App tokens and bot tokens are distinct credentials. Never pass an app token where a bot token is expected, or vice versa.

When using Socket Mode:

- Enable Socket Mode in Slack app configuration and generate the required app token.
- Continue subscribing to necessary events and granting corresponding bot scopes.
- No public HTTP-callback-style Request URL is needed for Events API/Interactivity.
- Maintain the WebSocket connection, handle reconnects, and monitor connection health.
- Do not build raw envelope acknowledgment manually if the Bolt Socket Mode adapter already manages the protocol.

Socket Mode does not remove the fast-processing requirement. Slack sends envelopes with IDs that require acknowledgment over WebSocket; the Bolt adapter manages acknowledgment based on handler results. Handlers must still finish quickly and offload long tasks to workers.

## 10. Choosing HTTP Mode vs. Socket Mode

| Criterion | HTTP Mode | Socket Mode |
|---|---|---|
| Connection | Slack calls the application's endpoint | Application opens a WebSocket to Slack |
| Public endpoint | Requires an HTTPS URL reachable from Slack | No public Events API Request URL needed |
| Primary credentials | Signing secret and bot token/installation | App-level token, bot token/installation |
| Suitable for | Production with ingress/API gateway and stable endpoints | Development, internal networks, or hard-to-expose environments |
| Operations | TLS, ingress, request timeouts, HTTP scaling | WebSocket lifecycle, reconnects, connection health |
| Business routing | Bolt handlers | Same Bolt handlers |

Choose the transport based on infrastructure and operational needs. Do not subscribe to the same event simultaneously over HTTP and Socket Mode for the same installation unless you have a strategy to prevent double processing.

## 11. Separating Routes from Business Services

Handlers should be thin. They extract data from Slack payloads, construct commands/events, and call services. Do not place full assignment rules, authorization checks, retries, or channel routing logic inside handler lambdas.

Example package layout:

~~~text
support/notification/slack/
  config/
    SlackBoltConfiguration.java
    SlackTransportConfiguration.java
  routes/
    SlackEventRoutes.java
    SlackActionRoutes.java
    SlackCommandRoutes.java
  application/
    IncidentEventService.java
    IncidentAssignmentService.java
    InteractionQueue.java
  delivery/
    SlackPrivateFeedbackSender.java
    SlackChannelNotifier.java
    SlackOutboxWorker.java
~~~

Benefits of this separation:

- Handler routing can be tested without a real database.
- Business logic can be tested without Bolt or Slack.
- HTTP can be swapped for Socket Mode without rewriting application services.
- Ephemeral reply mechanics can change without touching incident assignment logic.
- Outbox, idempotency, and retries apply consistently in one delivery layer.

For multiple workspaces, a resolver determines the installation from request context before constructing Slack clients. Do not store a global token-bound `MethodsClient` and reuse it across handlers if the app is installed in multiple workspaces.

## 12. Common Pitfalls in Routing and Acking

| Pitfall | Consequence | Fix |
|---|---|---|
| Handler runs slow queries/network calls before ack | Slack times out and may retry events | Enqueue fast, return ack, then process in background |
| Registering overly broad `message` event routes | Processes bot messages or irrelevant messages | Filter subtypes, channels, and business conditions |
| Using `value` as actor identity | Can execute under spoofed identity | Read `user` from verified payload and check permissions in backend |
| Not deduplicating event retries | Repeated side effects or notifications | Use event ID and unique constraints |
| Action double-clicks lack idempotency | Two people or the same person claims an incident twice | Protect with transactions/state guards |
| Acking success before durable enqueue | Interaction can be lost on process restart | Enqueue durably or write outbox before ack |
| Calling Web API synchronously inside handler | Handler slows down and breaches SLA | Workers send follow-ups after ack |
| Mixing tokens across workspaces | `missing_scope`, `invalid_auth`, or cross-tenant leaks | Resolve installation accurately from team context |
| Running HTTP and Socket Mode together without dedupe | One event can run twice | Use one transport or a shared deduplication key |
| Logging full payloads/credentials | Exposes response URLs, tokens, or private data | Log correlation IDs and sanitized error codes |

When handlers fail, distinguish request verification errors, queue failures, business errors, and Slack delivery errors. Do not retry everything identically. An already-processed event whose ack response was lost must deduplicate; Web API 429 must honor `Retry-After`; `invalid_blocks` requires fixing the payload.

## 13. Testing Bolt Routing and Acknowledgment

Testing should span multiple layers:

### Unit Tests for Handlers and Services

- `app_mention` events route to the right event service.
- Out-of-scope message subtypes are ignored.
- The `ack_incident` button produces a command with the right actor, workspace, channel, and incident ID.
- Unrecognized action IDs do not trigger unintended business logic.
- Unauthorized users cannot mutate incident state.
- Concurrent actions cannot assign an incident twice.

### Acknowledgment Tests

- Handlers return ack responses immediately after enqueuing succeeds.
- Slow tasks do not block handlers waiting on the Slack Web API.
- Queue failures prevent falsely reporting durable receipt.
- Command ack responses match the request type without leaking unnecessary details.
- Modal submission validation errors return appropriate response actions instead of closing views improperly.

### Transport Tests

- HTTP mode verifies the signing secret and rejects forged requests.
- Raw request bodies are used correctly during signature verification.
- Socket Mode connects with the right app token and reconnects upon disconnects.
- The same event is not processed twice during retries or across multiple instances.
- Web API clients use the matching installation.

### Slack Integration Tests

Use a test workspace to send a real event and a real action. Confirm Bolt routes execute, acknowledgments are accepted by Slack, and workers send replies to the right user/channel. Never test buttons that mutate live assignments in production channels.

## 14. Implementation Checklist

- Create a Bolt App with appropriate signing secret and tokens/installations.
- Choose the HTTP adapter or Socket Mode and configure the transport accordingly.
- Subscribe only to needed events and grant minimal scopes.
- Register handlers by event class, action ID, command, or callback ID.
- Extract actor/workspace/channel from verified payloads.
- Validate business authorization before mutating data.
- Return acknowledgments quickly; never block on long tasks or Slack Web API calls.
- Persist commands/events durably before acking if dropping interactions is unacceptable.
- Deduplicate events with `event_id`; protect actions with business idempotency.
- Use ephemeral messages for private feedback; use channels/threads for shared updates.
- Resolve tokens per installation/workspace.
- Log correlation IDs and error codes; never log secrets or response URLs.
- Test routing, acks, retries, double clicks, reconnects, and multiple workspaces.

Bolt for Java centralizes receiving and routing Slack requests inside a single `App`, with dedicated handlers for events, actions, commands, and views. Keep handlers thin, verify actors and workspaces, persist work durably before acknowledging when required, and let application services and workers run business logic or send follow-ups. The exact same routes can run over HTTP mode or Socket Mode; transports change, while fast acking, deduplication, authorization, and delivery rules must stay consistent.
