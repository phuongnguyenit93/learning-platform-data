# Reconnects, Connection Lifecycle, and Multi-Instance Handling

The Events API enables Slack to actively push events to an application. Over HTTP, each event arrives at the Request URL as a separate request. Over Socket Mode, the application maintains a bidirectional WebSocket connection to Slack and receives event envelopes on that connection. The two event-receiving modes have different lifecycles and scaling behaviors, so a Java/Spring application must explicitly manage connections, acknowledgements, reconnects, and shared state across instances.

With Socket Mode, the WebSocket URL is issued dynamically via **apps.connections.open** and must be refreshed periodically. Slack may proactively send disconnect notices or close connections. An application that only works on initial startup without handling refreshes, rolling deployments, or multiple instances will soon drop events.

## 1. Choosing HTTP Events API vs. Socket Mode

Both event-receiving modes share the same business payload but differ operationally:

| Criterion | Events API over HTTP | Socket Mode |
|---|---|---|
| Connection | Short-lived, stateless requests | Long-lived, stateful WebSocket |
| Receiving target | Public HTTPS Request URL | WebSocket actively opened by the application |
| Request authentication | Verify Slack request signature using signing secret | WSS connection established using app-level token |
| Confirming event receipt | Return HTTP 2xx | Send response containing **envelope_id** |
| Deadline | Slack requires response within 3 seconds | Acknowledge envelope within 3 seconds |
| Retry | Slack retries HTTP delivery per published schedule | Slack relies on acknowledgement to determine whether an event was received |
| Multi-instance scaling | Easy to place behind a load balancer | Must manage WebSocket connection count and stateful connection distribution |
| Suitable for | Production services with a public HTTPS endpoint | Local development, environments behind firewalls, or where inbound HTTP is impossible |

Slack recommends considering HTTP for production apps if you can operate a stable public Request URL. Socket Mode is valuable when inbound endpoints cannot be opened, during local development, or when bidirectional connectivity across a firewall is needed. Do not pick Socket Mode simply because WebSockets sound faster; you must account for reconnects, connection limits, and multi-instance operations.

When enabling Socket Mode in app settings, Slack sends events and interactive payloads over WebSocket instead of the Request URL. Switching modes while the application has no active connection yet can create a window where events are missed. Plan the cutover, verify the connection has received **hello**, and only then treat the new ingestion path as ready.

## 2. Tokens and Permissions Required for Socket Mode

Socket Mode requires an app-level token starting with **xapp-** with the **connections:write** scope. This token is used to call **apps.connections.open** and obtain the WebSocket URL. Once the app is installed in a workspace, a bot token starting with **xoxb-** is still used for Web API calls such as **chat.postMessage**.

Do not confuse the two tokens:

- **App-level token (xapp-)**: opens and manages the Socket Mode connection.
- **Bot token (xoxb-)**: performs Web API operations under granted bot scopes.
- **Signing secret**: verifies HTTP requests from Slack when using the Events API over a public endpoint; does not replace the app-level token.

Keep the app-level token and bot token in a secret manager or protected environment variables. Do not log tokens, ticketed WebSocket URLs, sensitive envelope payloads, or responses containing credentials. Only grant **connections:write** to the app-level token needed to open Socket Mode.

## 3. Lifecycle of a Socket Mode Connection

A Socket Mode URL is not a static Request URL to save in configuration. The application calls **apps.connections.open** with the app-level token, receives a **wss://...** URL, and uses that URL to open the WebSocket.

A basic lifecycle:

1. Spring starts the Socket Mode component.
2. The SDK calls **apps.connections.open** to obtain a fresh WebSocket URL.
3. The client opens a connection to the issued URL.
4. Slack sends a **hello** message once the connection is established.
5. The application receives event envelopes and acknowledges each envelope.
6. Slack may send **disconnect** to warn or request a refresh.
7. The client fetches a new URL and reconnects.
8. When Spring stops, the application stops accepting new work and closes the connection gracefully.

Do not reuse an old URL after a connection has closed. URLs are issued at runtime and refreshed frequently; always request a fresh URL with the app-level token when reconnecting.

Example **hello** from Slack:

~~~json
{
  "type": "hello",
  "connection_info": {
    "app_id": "A123456"
  },
  "num_connections": 1,
  "debug_info": {
    "approximate_connection_time": 3600
  }
}
~~~

**approximate_connection_time** is the estimated duration the connection may remain open, in seconds. You can use this value to anticipate refresh timing, but you must still handle actual disconnects because closure timing can differ from estimates.

## 4. Recognizing `hello`, `warning`, and `refresh_requested`

Slack may send a **disconnect** message with a **reason** field. Signals to watch for:

| Reason | Operational Meaning | Action |
|---|---|---|
| **warning** | Slack warns the connection is about to close; documentation notes warnings may appear about 10 seconds before disconnect | Prepare a new connection and drain work tied to the old connection |
| **refresh_requested** | Slack requests refreshing the connection | Obtain a new URL, reconnect, and shift event ingestion to the new connection |
| **link_disabled** | Socket Mode has been disabled in app settings | Stop repeated reconnects; inspect app configuration or fail back to HTTP mode as planned |

Do not wait until TCP/WebSocket fully closes before preparing to reconnect. Upon receiving **warning** or **refresh_requested**, initiate connection replacement. If running multiple connections, you can open the replacement connection first and close the old one after the new connection confirms **hello**, provided total connections stay within Slack's limit.

Example **disconnect**:

~~~json
{
  "type": "disconnect",
  "reason": "refresh_requested",
  "debug_info": {
    "host": "wss-111.slack.com"
  }
}
~~~

**disconnect** is a lifecycle control message. Do not push it onto the business queue like a user event. Route it to the connection manager to handle refreshes.

## 5. Opening a New Connection and Reconnecting with Backoff

When a connection drops due to network errors, DNS, proxies, or Slack server recycling, the client must obtain a new URL. Use backoff with jitter to prevent multiple instances from hammering **apps.connections.open** simultaneously after a wide outage.

An illustrative retry schedule:

| Attempt | Base Wait Interval |
|---:|---:|
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| Subsequent | Exponentially increasing, capped at 1 minute |

Add random jitter so instances do not retry at the exact same instant. When receiving HTTP 429 from **apps.connections.open**, obey **Retry-After**. Once the connection stays stable for a period, reset the backoff counter.

Distinguish transient errors from configuration errors:

- Network errors, timeouts, or HTTP 5xx: reconnect with backoff.
- HTTP 429: wait according to **Retry-After**.
- App token revoked or missing scope: stop tight retries and alert an administrator to fix credentials/permissions.
- Socket Mode disabled: stop calling open indefinitely; inspect app configuration.

Do not use an unbounded reconnect loop with a fixed delay. That can cause a reconnect storm, spike load on the Slack API, and flood logs with errors.

With the Java Slack SDK's low-level **SocketModeClient**, **connectToNewEndpoint()** requests a new WebSocket URL and connects to that endpoint. The connection manager should serialize this operation so two disconnect callbacks do not trigger two concurrent reconnects for the same connection.

## 6. State Machine for the Connection Manager

A connection manager should track explicit states rather than a single **connected** boolean:

~~~mermaid
stateDiagram-v2
    [*] --> STOPPED
    STOPPED --> CONNECTING: Spring start
    CONNECTING --> CONNECTED: WebSocket open + hello
    CONNECTING --> RECONNECT_WAIT: open/connect failed
    CONNECTED --> REFRESHING: warning / refresh_requested
    REFRESHING --> CONNECTED: new connection hello
    CONNECTED --> RECONNECT_WAIT: unexpected close
    RECONNECT_WAIT --> CONNECTING: backoff elapsed
    CONNECTED --> STOPPING: Spring shutdown
    REFRESHING --> STOPPING: Spring shutdown
    RECONNECT_WAIT --> STOPPING: Spring shutdown
    STOPPING --> STOPPED: socket closed
~~~

State meanings:

- **STOPPED**: connection not yet opened or completely closed.
- **CONNECTING**: calling **apps.connections.open** or establishing the WebSocket.
- **CONNECTED**: **hello** received and ready to accept envelopes.
- **REFRESHING**: creating a replacement connection.
- **RECONNECT_WAIT**: waiting out backoff before retrying.
- **STOPPING**: ceasing new work, draining in-flight work, and closing the socket.

Only mark a connection healthy after receiving **hello**, not immediately after the constructor or **connect()** returns. When maintaining multiple connections, track each connection's individual state alongside overall app health.

## 7. Acknowledging Envelopes Within Three Seconds

Every Socket Mode payload carries an **envelope_id**. The application must send a response with the matching **envelope_id** to confirm receipt. Slack requires acknowledgement within 3 seconds. Running business logic or calling the Web API before acking can exceed the deadline and cause Slack to redeliver the event.

The processing flow should be:

1. Receive the envelope.
2. Perform minimal validation of envelope type and required metadata.
3. Write the event to a durable inbox/queue with an idempotency key.
4. Send the acknowledgement immediately after durable persistence succeeds.
5. A separate worker processes business logic after acknowledgement.

An ack only means the application accepted responsibility for processing the envelope. It does not mean business operations finished or a reply message was posted to Slack.

Minimal illustrative ack response:

~~~json
{
  "envelope_id": "dbdd0ef3-1543-4f94-bfb4-133d0e6c1545"
}
~~~

Some envelopes set **accepts_response_payload: true**; in that case, the application can include an appropriate response payload for the interaction type. If this field is false, send only the acknowledgement. Do not send arbitrary response payloads for every envelope type.

## 8. Writing to a Durable Inbox Before Acking

If the application acks immediately upon receiving a WebSocket frame and processes in memory, a restart right after the ack can lose the event. Save the event to a database or durable broker before acking.

Reference inbox record:

| Field | Role |
|---|---|
| **id** | Internal ID |
| **event_id** | Events API event ID if provided by the payload |
| **envelope_id** | Envelope ID used for ack and diagnostics |
| **workspace_id** | Related workspace/installation |
| **payload_type** | events_api, interactive, slash_commands... |
| **payload** | Bounded and securely stored content |
| **received_at** | Ingestion timestamp |
| **status** | RECEIVED, PROCESSING, PROCESSED, FAILED |

For Events API events carrying **event_id**, define a unique constraint or idempotency key scoped by event ID and installation. For interactive payloads or slash commands lacking the same event identifier, construct a deduplication key from the payload type's stable IDs, or store the envelope and enforce appropriate business rules. Do not assume **envelope_id** serves as a business idempotency key across all retries.

If the durable store is temporarily unable to write, do not ack the envelope as safely received. Log the error so Slack has an opportunity to retry and the database can recover. Because the deadline is only 3 seconds, inbox operations must be fast, have timeouts, and avoid running extra heavy business queries.

## 9. Example Using the Java Slack SDK's `SocketModeClient`

The Java Slack SDK provides **SocketModeClient** in the **slack-api-client** module. The snippet below illustrates a listener for Events API envelopes; **inboxRepository** is an application-implemented component:

~~~java
import com.slack.api.Slack;
import com.slack.api.socket_mode.SocketModeClient;
import com.slack.api.socket_mode.request.EventsApiEnvelope;
import com.slack.api.socket_mode.response.AckResponse;
import com.slack.api.socket_mode.response.SocketModeResponse;

String appToken = System.getenv("SLACK_APP_TOKEN");

SocketModeClient client = Slack.getInstance().socketMode(appToken);

client.addWebSocketErrorListener(error -> {
    // Log error category and update connection state.
    // Do not log appToken or WebSocket URL.
});

client.addEventsApiEnvelopeListener((EventsApiEnvelope envelope) -> {
    try {
        inboxRepository.persistIfAbsent(envelope);

        SocketModeResponse ack = AckResponse.builder()
            .envelopeId(envelope.getEnvelopeId())
            .build();

        client.sendSocketModeResponse(ack);
    } catch (Exception storageError) {
        // Do not ack when durable inbox persistence fails.
        // Log sanitized error and let delivery retry.
    }
});

client.connect();
// Keep client alive throughout the application lifecycle.
// Close client on Spring shutdown; do not close immediately after connect().
~~~

The methods **addEventsApiEnvelopeListener**, **sendSocketModeResponse**, **connect**, and **connectToNewEndpoint** belong to the API documented by the Java Slack SDK. Package names or client closing semantics may vary across versions/modules; check your pinned dependency. When using Bolt, **SocketModeApp** is a more convenient adapter and offers **startAsync()** so it does not block Spring's startup thread.

Do not let the listener perform long work such as querying multiple systems, rendering large reports, or sending batches of messages before acking. Persist envelopes rapidly and offload the rest to workers.

## 10. Using Bolt for Java with Spring

If the application already uses Bolt, you can create an **App**, register event handlers, and run **SocketModeApp**. App-level token and bot token remain two separate values:

~~~java
import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;
import com.slack.api.bolt.socket_mode.SocketModeApp;
import com.slack.api.model.event.AppMentionEvent;

String botToken = System.getenv("SLACK_BOT_TOKEN");
String appToken = System.getenv("SLACK_APP_TOKEN");

AppConfig appConfig = AppConfig.builder()
    .singleTeamBotToken(botToken)
    .build();

App app = new App(appConfig);

app.event(AppMentionEvent.class, (req, ctx) -> {
    // Persist event to durable inbox before acknowledging.
    inboxRepository.persistMention(req);
    return ctx.ack();
});

SocketModeApp socketModeApp = new SocketModeApp(appToken, app);
socketModeApp.startAsync();
~~~

This is a structural example; repository injection and DI wiring must fit your application. **SocketModeApp.start()** blocks the calling thread; use **startAsync()** when starting from the Spring lifecycle to avoid occupying the application context initialization thread.

If using **bolt-socket-mode**, add the WebSocket backend required by that module, such as Tyrus. For Jakarta EE, choose **bolt-jakarta-socket-mode** and a compatible backend. Pin all Java Slack SDK modules to the same version to avoid dependency conflicts.

## 11. Managing `SocketModeApp` in the Spring Lifecycle

Do not start a WebSocket connection from a controller or on every incoming HTTP request. Connections are long-lived application resources; there should be a single lifecycle owner per connection.

One way to organize this in Spring:

- Create **App** and register listeners as a bean.
- Create **SocketModeApp** or **SocketModeClient** as a separate bean.
- Use **SmartLifecycle** or a lifecycle bean to call **startAsync()** once the application context is ready.
- On shutdown, stop accepting new work, wait for in-flight tasks within a bounded timeout, and close the connection.
- Report readiness only once the connection is open and has received **hello**.

Pseudocode for a lifecycle wrapper:

~~~java
public final class SlackSocketLifecycle implements SmartLifecycle {
    private final SocketModeApp socketModeApp;
    private final SlackConnectionManager connectionManager;
    private volatile boolean running;

    public SlackSocketLifecycle(
            SocketModeApp socketModeApp,
            SlackConnectionManager connectionManager) {
        this.socketModeApp = socketModeApp;
        this.connectionManager = connectionManager;
    }

    @Override
    public void start() {
        socketModeApp.startAsync();
        running = true;
    }

    @Override
    public void stop(Runnable callback) {
        try {
            // Manager closes connection using the pinned SDK version's API.
            connectionManager.close();
        } finally {
            running = false;
            callback.run();
        }
    }

    @Override
    public boolean isRunning() {
        return running;
    }
}
~~~

This is an illustrative lifecycle skeleton. **SlackConnectionManager** is an application component responsible for draining listeners and invoking the disconnect/close API provided by the pinned SDK version. **running = true** only indicates the lifecycle started; it does not replace WebSocket health status. Update connection health from callbacks/listeners after receiving **hello**.

Avoid letting Spring instantiate duplicate **SocketModeApp** beans from simultaneous component scanning and manual configuration. An application instance can accidentally open multiple connections and exceed quotas if every pod initializes duplicates.

## 12. Refreshing Connections Without Interrupting Event Ingestion

Slack permits up to 10 open WebSocket connections for one app. During periodic refreshes or rolling deployments, an extra connection can help maintain continuous event reception:

1. Read the estimated lifetime from **hello**.
2. Before the old connection expires, request a new URL.
3. Open a replacement connection.
4. Wait for **hello** from the new connection.
5. Verify the new connection is healthy.
6. Close the old connection and release the slot.

If no connection slots remain, choose a controlled replacement strategy: close the old connection then open the new one, or scale down connections used by another instance before opening. Never exceed the limit of 10 just to keep both old and new connections alive.

Slack can send payloads to any open connection and does not guarantee any fixed distribution pattern. Therefore, after opening a new connection, do not assume the new instance receives only new events or events for a specific workspace.

## 13. Multi-Instance Handling: The 10-Connection-Per-App Limit

Socket Mode allows at most 10 concurrent open WebSocket connections for a Slack app. With multiple connections, each payload can arrive on any connection. Slack does not guarantee that events for a given workspace, channel, or user always hit the same instance.

This means:

- Do not rely on one pod's session memory to process subsequent events.
- Do not assume sticky sessions will keep the same event stream together.
- Do not open one connection per thread or per tenant.
- Do not scale Socket Mode replicas unboundedly; connection counts are capped per app.
- You must use a shared durable inbox, installation store, and idempotency for instances to coordinate.

For example, deploying 6 pods with 2 connections each already exceeds the 10-connection quota. If a pod restarts and opens a replacement connection before the old one closes, it may temporarily exceed the quota or fail to obtain a new connection.

## 14. Three Multi-Instance Deployment Models

### Active-Active with a Bounded Connection Pool

Several instances hold Socket Mode connections and receive payloads distributed by Slack. Each instance writes envelopes to a shared durable inbox; a worker pool processes from the common inbox.

Suitable when higher throughput and fault tolerance are needed. Track total connections across the entire app, not just connections per pod.

### Active-Standby with a Leader Lease

One instance is elected leader and owns the connection. Standby instances open no connections but stand ready to take over if the leader loses its lease.

This model minimizes connections and simplifies ownership, though failover can introduce a brief gap while the standby fetches a new URL. Leases need fencing/versioning so an old leader cannot continue mutating state after ownership shifts.

### Separate Socket Ingress and Independently Scaled Workers

Run a small group of ingress processes solely responsible for holding WebSockets, acking, and writing to the durable inbox. Downstream workers scale independently to process business events and call the Slack Web API.

This model is typically easier to control under surging business processing load: scaling up workers does not increase Socket Mode connections.

| Model | Advantages | Trade-offs |
|---|---|---|
| Active-active | Higher throughput, redundant connections | Must manage connection quota and shared state |
| Active-standby | Few connections, simple ownership model | Failover may create a short ingestion gap |
| Ingress + worker | Decouples event ingestion from business processing, independent scaling | Requires durable inbox and extra component operations |

## 15. Shared State for Distributed Bolt Applications

If the application supports OAuth and multiple workspace installations, every event-handling instance must be able to look up the corresponding installation. The Java Slack SDK supports **InstallationStore**; when separating the OAuth web app from Socket Mode processes, both components must share the same store for saving and querying installation data.

State that should be shared via a database or broker:

- Installations by workspace/team and enterprise context.
- Encrypted bot tokens or secret references.
- Durable inbox and idempotency records.
- Event processing status.
- Connection ownership/leases if using leader election.
- Tenant mappings to configurations and audience policies.

Do not save bot tokens in local files on individual pods and assume all instances share state. Use a shared **InstallationStore** or secret manager per your app's OAuth design. Verify the team/workspace in the envelope before choosing an installation; never use another workspace's token.

## 16. Idempotency When Slack Retries or Multiple Connections Receive Events

Slack may resend events when acknowledgements do not arrive on time. Applications may also reprocess after worker restarts or broker redeliveries. Handlers must therefore be idempotent.

For Events API events, use **event_id** as the deduplication key scoped to the appropriate installation/app. Enforce a unique constraint in the durable inbox. If the event already exists, skip duplicate enqueueing while still acking the new envelope once you verify the event is safely persisted.

For interactive payloads, use appropriate identifiers such as action timestamp, view ID, callback/action ID, and user ID depending on the interaction type. Do not rely solely on request arrival time because retried payloads arrive at different timestamps.

Do not treat **envelope_id** as a business event ID. Envelope IDs exist to acknowledge a specific delivery; event IDs identify events within the Events API.

## 17. HTTP Events API Also Needs Fast Acknowledgement

When using a public HTTP Request URL, Slack expects HTTP 2xx within 3 seconds. Otherwise, Slack treats delivery as failed and retries up to three times on the published schedule:

1. First retry almost immediately.
2. Second retry after about one minute.
3. Final retry after about five minutes.

Slack sends headers:

- **x-slack-retry-num**: retry attempt number (**1**, **2**, or **3**).
- **x-slack-retry-reason**: reason such as timeout, connection failure, or HTTP error.

If the application intentionally does not want to receive a specific event again, it can return non-2xx with the **x-slack-no-retry: 1** header. Only use this when dropping an event by policy; never use it to mask infrastructure errors.

HTTP handlers should also follow the durable inbox pattern: verify request signature, persist event durably, return 2xx quickly, and process asynchronously. Do not run long work before responding. If delivery failure rates stay too high for too long, Slack may temporarily disable event subscriptions; monitor response success rates and re-enable via app settings after fixing issues.

## 18. Inbound Verification: HTTP Differs from Socket Mode

With HTTP Events API, the public endpoint must verify the Slack request signature using the signing secret, timestamp, and raw request body before trusting the payload. Check timestamps against replay and compare HMAC in constant time.

With Socket Mode, the application receives data over a WebSocket opened using an app-level token. Do not run HTTP signature verification on raw WebSocket envelopes as though they were HTTP requests. Still, verify:

- App ID and workspace/team belong to a known installation.
- The user has permission to perform the business action.
- Referenced channels or resources belong to a valid workspace.
- The payload type is expected and supported by the handler.
- Input fields are valid and safe.

Socket Mode does not mean every action inside a payload is trustworthy at the business layer. It only changes the transport authentication mechanism.

## 19. Graceful Shutdown and Rolling Deployments

When Spring receives a shutdown signal:

1. Mark the instance as not accepting new work.
2. Stop claiming additional events from the durable inbox while shutting down.
3. Allow listeners to finish active persist/ack operations within a deadline.
4. Wait for active workers to finish or let leases expire under recovery mechanisms.
5. Close the WebSocket connection.
6. Release leader leases or connection ownership if held.
7. Complete shutdown before the platform kills the process.

Do not ack an event just because it entered an in-memory executor queue. If the process is killed before processing, the event can be lost. Do not hold WebSockets open indefinitely after a pod enters terminating state.

During rolling deployments, you can open connections on new pods before closing old pods if slots permit. Wait for new pods to receive **hello** and pass readiness checks before draining old pods. If quotas forbid overlap, hand off via leases and accept a controlled cutover gap.

## 20. Readiness, Liveness, and Health Checks

Decouple process health from Slack connection health:

- **Liveness:** JVM and Spring process are alive; event loops are not deadlocked.
- **Readiness:** application has sufficient healthy connections or HTTP endpoint ready to accept events.
- **Dependency health:** Slack API responds when opening connections or calling Web APIs.

Do not restart pods repeatedly just because Slack has a brief outage. For transient errors, keep the process alive, switch readiness to false or degraded, and let the connection manager reconnect with backoff. If liveness probes kill every pod when Slack disconnects, the system triggers a restart storm right while Slack is degraded.

For active-active setups, readiness can depend on a minimum number of healthy connections and durable inbox availability. For active-standby, a standby without a WebSocket can still be healthy if ready to acquire a lease; model this state separately so load balancers do not evict it prematurely.

## 21. Observing Connections and Delivery

Track the following metrics:

| Metric | Meaning |
|---|---|
| **slack_socket_connections_active** | Count of currently open WebSocket connections |
| **slack_socket_connection_age_seconds** | Age of the current connection |
| **slack_socket_reconnect_total** | Total reconnect count |
| **slack_socket_disconnect_total** | Disconnect count by reason |
| **slack_socket_hello_total** | Count of confirmed connection openings |
| **slack_socket_ack_latency_seconds** | Duration from receiving envelope to ack |
| **slack_socket_ack_timeout_total** | Count of envelopes missing the ack deadline |
| **slack_event_inbox_pending** | Count of events waiting for workers |
| **slack_event_duplicate_total** | Count of previously seen events |
| **slack_event_processing_duration** | Business processing duration post-ack |

Structured logs should contain **connection_id**, **instance_id**, **envelope_id**, **event_id** if present, workspace ID, payload type, disconnect reason, and attempt. Do not log app tokens, bot tokens, WebSocket URLs, signing secrets, or payloads containing private data.

Alert when connection counts approach the 10-connection limit, connections fail to receive **hello**, reconnects spike continuously, ack latency nears 3 seconds, or inbox backlogs grow. These indicators pinpoint whether failures stem from connections, acknowledgements, or downstream workers.

## 22. Testing Reconnects and Multi-Instance Setups

Lifecycle testing must go beyond opening a connection successfully once. Use a sandbox workspace and test app to verify:

1. App starts up and receives **hello**.
2. **approximate_connection_time** is logged to track refreshes.
3. **warning** triggers preparing a replacement connection.
4. **refresh_requested** causes the client to fetch a new URL and reconnect.
5. Network-dropped connections reconnect with backoff and jitter.
6. HTTP 429 from **apps.connections.open** respects **Retry-After**.
7. **link_disabled** does not cause an infinite reconnect loop.
8. Envelopes are persisted and acked within 3 seconds.
9. Durable store failures prevent the handler from issuing a false ack.
10. Retried events are received but enqueued only once per idempotency key.
11. Two active connections can receive payloads on different instances.
12. Rolling deployments do not exceed the 10-connection limit.
13. Worker restarts do not lose acked events.
14. Shared **InstallationStore** resolves the right bot token per workspace.
15. Shutdown closes sockets and releases leases.

Slack provides a way to test reconnects in development: append **&debug_reconnects=true** to the WebSocket URL to shorten connection lifetime to roughly 360 seconds. Use this option only in sandbox apps; never include it in production URLs. This lets you test refreshes without waiting hours.

For HTTP Events API, test endpoints responding slower than 3 seconds, returning 5xx, dropping connections, and receiving retry headers. Confirm handlers use **event_id** to prevent duplicate enqueueing.

## 23. When Should You Migrate from Socket Mode to HTTP?

Socket Mode fits when an application cannot receive inbound HTTP or during local development. When moving to production with multiple replicas, evaluate the cost of managing WebSocket connections and the 10-connection/app cap.

Consider HTTP Events API when:

- A stable public HTTPS endpoint is available.
- Ingress needs horizontal scaling via load balancers and many replicas.
- You want to avoid managing stateful connections and periodic refreshes.
- You need observability, WAF, or API gateway integration at the HTTP layer.

Keep Socket Mode when:

- The application runs in a private network unable to expose inbound endpoints.
- The deployment environment allows outbound WebSockets but blocks inbound HTTP.
- Required connections fit comfortably within limits with a reliable connection manager.

Migration requires checking app settings, event subscriptions, Request URLs, and connection states. Only one event-receiving mode is active at a time per app configuration. Plan the cutover to avoid any gap between disabling one mode and enabling the other.

## 24. Reconnect and Multi-Instance Operational Checklist

- [ ] App-level token has the **connections:write** scope and is stored securely.
- [ ] Bot token is used exclusively for the Web API.
- [ ] Every connection fetches a new URL from **apps.connections.open**.
- [ ] Clients receive **hello** before being marked healthy.
- [ ] **warning**, **refresh_requested**, and **link_disabled** have distinct handling.
- [ ] Reconnects use backoff, jitter, and respect **Retry-After**.
- [ ] Every envelope is persisted durably before acking.
- [ ] Acks are sent within 3 seconds using the exact **envelope_id**.
- [ ] Event IDs prevent duplicate enqueueing when available.
- [ ] No reliance on sticky sessions or pod-local memory.
- [ ] Total Socket Mode connections do not exceed 10 per app.
- [ ] Shared **InstallationStore** is used when separating OAuth and Socket Mode processes.
- [ ] Downstream workers scale independently from ingress connections.
- [ ] Shutdown/rolling deployments perform proper draining and lease handoff.
- [ ] Readiness reflects connection health; liveness avoids restart storms during transient Slack errors.
- [ ] Metrics for connections, acks, retries, inbox backlogs, and duplicates are monitored.
- [ ] Reconnects and retries have been verified in a sandbox workspace.

Reconnects and multi-instance handling are part of event-ingestion design, not emergency patches after a WebSocket drops. Let the connection manager govern URLs and socket lifecycles, persist envelopes to a durable inbox before acking, use shared state and idempotency across instances, and keep total connections within Slack's quota. With those in place, Java/Spring applications can recover from refreshes, restarts, or scaling without depending on any single process.

## References

- [Slack: Using Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Slack: The Events API](https://docs.slack.dev/apis/events-api/)
- [Slack: Comparing HTTP and Socket Mode](https://docs.slack.dev/apis/events-api/comparing-http-socket-mode/)
- [Java Slack SDK: Socket Mode](https://docs.slack.dev/tools/java-slack-sdk/guides/socket-mode/)
- [Java Slack SDK reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)
