# Port/Adapter for Slack and Other Notification Channels

When a Java/Spring application sends notifications via Slack, email, or another webhook service, business logic should not depend directly on the Slack Java SDK or a specific HTTP client. A port/adapter architecture establishes a stable contract at the application boundary: business logic requests notification delivery through a port, while an adapter translates that request into calls to Slack or another provider.

In the SUPPORT_NOTIFICATION_SLACK module, this organization makes it possible to change how Slack messages are sent or add email and other webhooks without rewriting alert-generation logic. It also enables testing business logic without a live Slack connection. This article covers designing ports, adapters, routing, dependency injection, error handling, and channel-specific capabilities in a Java/Spring application.

## 1. Why separate ports and adapters?

If a business service calls the Slack SDK directly, it has to know channel IDs, tokens, Block Kit structures, Slack error codes, and retry behavior. When the same event needs to be sent via email or another channel, that service easily turns into a tangle of provider-based conditional branches.

Example of direct coupling:

~~~java
@Service
public class IncidentService {
    private final MethodsClient slackMethods;

    public IncidentService(MethodsClient slackMethods) {
        this.slackMethods = slackMethods;
    }

    public void reportIncident(Incident incident) throws IOException, SlackApiException {
        slackMethods.chatPostMessage(request -> request
                .channel("C0123456789")
                .text("Incident " + incident.id() + " needs attention"));
    }
}
~~~

The business service is deciding both the delivery mechanism and the Slack destination itself. Switching channels, adding email, or replacing the Slack Web API with an Incoming Webhook requires modifying this class directly. Unit tests also have to mock Slack SDK types or depend on integration details.

With port/adapter, the service only calls a contract owned by the application:

~~~mermaid
flowchart LR
    B[Business service] --> P[Notification port]
    P --> R[Notification router]
    R --> S[Slack Web API adapter]
    R --> W[Slack Incoming Webhook adapter]
    R --> E[Email adapter]
    R --> H[Other webhook adapter]
    S --> SL[Slack Web API]
    W --> SW[Slack Incoming Webhook]
    E --> SMTP[Mail provider]
    H --> EXT[External service]
~~~

- **Port** is the interface describing what the application needs, such as sending a notification.
- **Adapter** implements the port using a specific technology such as the Slack SDK, HTTP, SMTP, or an email SDK.
- **Domain/application service** decides when to notify and what business content to communicate.
- **Router** selects the adapter based on routing policies and configured destinations.

The dependency direction should point from adapters inward toward the application's contract. The domain does not need to import `com.slack.api`, Spring `WebClient`, or SMTP libraries.

## 2. Defining a provider-neutral notification contract

First, model the business intent rather than modeling a Slack request. For example, a notification can include an event ID, logical destination, subject, body, and priority level.

~~~java
public enum NotificationSeverity {
    INFO,
    WARNING,
    CRITICAL
}

public enum DeliveryTransport {
    SLACK_WEB_API,
    SLACK_INCOMING_WEBHOOK,
    EMAIL,
    GENERIC_WEBHOOK
}

public record NotificationCommand(
        String eventId,
        String destinationKey,
        String subject,
        String body,
        NotificationSeverity severity,
        Map<String, String> attributes) {

    public NotificationCommand {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId is required");
        }
        if (destinationKey == null || destinationKey.isBlank()) {
            throw new IllegalArgumentException("destinationKey is required");
        }
        if (body == null || body.isBlank()) {
            throw new IllegalArgumentException("body is required");
        }
        attributes = attributes == null ? Map.of() : Map.copyOf(attributes);
    }
}
~~~

`destinationKey` is a logical destination name managed by the application, such as OPS_ALERTS, RELEASES, or SUPPORT_TEAM. It is not a channel ID, email address, or webhook URL. The adapter maps this key to the corresponding configuration.

Defining the port:

~~~java
public interface NotificationPort {
    DeliveryTransport transport();

    DeliveryReceipt send(NotificationCommand command, NotificationRoute route);
}
~~~

The delivery result should express what the adapter knows. For example:

~~~java
public record DeliveryReceipt(
        DeliveryTransport transport,
        String eventId,
        String externalMessageId,
        Instant acceptedAt) {
}
~~~

For the Slack Web API, `externalMessageId` can store the channel and `ts` pair in an agreed internal format. For email, it can be the provider message ID; for another webhook, it can be a request/correlation ID if returned by the provider. This field may be empty when the provider does not supply an identifier. `acceptedAt` is when the provider accepted the request; it does not mean the recipient has read the notification.

Do not put ChatPostMessageRequest, Block, MethodsClient, MimeMessage, or WebClient into NotificationCommand. Those types belong to adapters. If business logic requires rich content, define a neutral content model or create a dedicated port for that specific capability.

## 3. Distinguishing transport, destination, and provider

These three concepts should be kept separate:

| Concept | Example | Meaning |
|---|---|---|
| Transport | SLACK_WEB_API | The technical mechanism used to send |
| Destination key | OPS_ALERTS | The logical destination managed by the application |
| Provider destination | Slack channel ID C... or recipient email | The actual address looked up by the adapter from configuration |

A single workspace can have multiple destination keys sharing the Slack Web API. Another destination might use an Incoming Webhook because it only needs to post to a fixed channel. Channel IDs or webhook URLs should not be hardcoded into business services.

A route can be modeled as follows:

~~~java
public record NotificationRoute(
        DeliveryTransport transport,
        String destinationKey,
        String workspaceKey) {
}
~~~

NotificationRouteResolver is responsible for selecting a route based on event type, workspace/tenant, environment, and internal policy. For example, production alerts go to OPS_ALERTS, while successful deployment notices go to RELEASES. Routing rules live in one place that can be tested and changed under control.

Do not allow external clients to pass transport, channel ID, arbitrary email, or webhook URL directly to dictate the target. Business APIs should accept an event type or an allow-listed destination key; the backend resolves the route and enforces permissions.

## 4. Registering adapters via Spring dependency injection

A simple approach is for each adapter to declare the transport it supports. A registry builds a map at application startup and detects duplicate configurations.

~~~java
@Component
public class NotificationPortRegistry {
    private final Map<DeliveryTransport, NotificationPort> ports;

    public NotificationPortRegistry(List<NotificationPort> portList) {
        EnumMap<DeliveryTransport, NotificationPort> registry =
                new EnumMap<>(DeliveryTransport.class);

        for (NotificationPort port : portList) {
            NotificationPort previous = registry.put(port.transport(), port);
            if (previous != null) {
                throw new IllegalStateException(
                        "Duplicate notification port for " + port.transport());
            }
        }

        this.ports = Collections.unmodifiableMap(registry);
    }

    public NotificationPort get(DeliveryTransport transport) {
        NotificationPort port = ports.get(transport);
        if (port == null) {
            throw new IllegalArgumentException(
                    "No notification adapter configured for " + transport);
        }
        return port;
    }
}
~~~

Spring automatically injects beans implementing NotificationPort. The registry does not need to know which concrete class is Slack or email; it only knows the contract and transport.

The orchestration service can use the resolver and registry:

~~~java
@Service
public class NotificationDispatchService {
    private final NotificationRouteResolver routeResolver;
    private final NotificationPortRegistry registry;

    public NotificationDispatchService(
            NotificationRouteResolver routeResolver,
            NotificationPortRegistry registry) {
        this.routeResolver = routeResolver;
        this.registry = registry;
    }

    public DeliveryReceipt dispatch(NotificationCommand command) {
        NotificationRoute route = routeResolver.resolve(command);
        NotificationPort port = registry.get(route.transport());
        return port.send(command, route);
    }
}
~~~

The command carries the logical destinationKey requested by the use case; the resolver validates this key and returns the selected route. The adapter uses `route.destinationKey()` together with `workspaceKey` to look up the configured provider destination. If you need to pass a channel ID or secret reference further down, use an internal ResolvedDestination created only after backend validation.

If multiple adapters are needed for the same transport—such as two Slack Web API clients for two installations or multiple email providers—the registry should be keyed by provider/installation or configured adapter name, not solely by the transport enum. Never silently overwrite an earlier bean with a later one, as that makes behavior depend on initialization order.

## 5. Slack Web API adapter

The Slack Web API is appropriate when the application needs dynamic channel selection, Block Kit messages, thread replies, storing `channel` and `ts`, or performing follow-up actions on messages.

The adapter receives the port command, maps the destination key to an installation and channel ID, retrieves the bot token from the installation store/secret provider, and invokes the Slack SDK.

~~~java
@Component
public class SlackWebApiNotificationAdapter implements NotificationPort {
    private final SlackInstallationProvider installations;
    private final SlackDestinationRegistry destinations;

    public SlackWebApiNotificationAdapter(
            SlackInstallationProvider installations,
            SlackDestinationRegistry destinations) {
        this.installations = installations;
        this.destinations = destinations;
    }

    @Override
    public DeliveryTransport transport() {
        return DeliveryTransport.SLACK_WEB_API;
    }

    @Override
    public DeliveryReceipt send(
            NotificationCommand command,
            NotificationRoute route) {
        SlackDestination destination =
                destinations.resolve(route.destinationKey(), route.workspaceKey());

        MethodsClient methods = installations.methodsClient(
                route.workspaceKey());

        try {
            ChatPostMessageResponse response = methods.chatPostMessage(request -> request
                    .channel(destination.channelId())
                    .text(formatText(command)));

            if (!response.isOk()) {
                throw SlackDeliveryExceptionMapper.fromSlackError(
                        response.getError());
            }

            String channel = response.getChannel();
            String ts = response.getTs();

            if (channel == null || channel.isBlank()
                    || ts == null || ts.isBlank()) {
                throw new UnknownDeliveryOutcomeException(
                        "Slack accepted request but returned no usable message reference");
            }

            return new DeliveryReceipt(
                    transport(),
                    command.eventId(),
                    channel + ":" + ts,
                    Instant.now());
        } catch (IOException | SlackApiException exception) {
            throw SlackDeliveryExceptionMapper.fromException(exception);
        }
    }

    private String formatText(NotificationCommand command) {
        return "[" + command.severity() + "] " + command.body();
    }
}
~~~

SlackInstallationProvider, SlackDestinationRegistry, SlackDestination, and the exception mapper are illustrative internal components. In a real implementation, select the installation according to the event's workspace and verify that the channel belongs to the right workspace. Never let destinationKey map to another tenant's channel.

The adapter must also check the Slack SDK's business-level response. HTTP 200 does not guarantee `ok=true`. When the response succeeds, extract `channel` and `ts` from Slack to store in the receipt. Keep `ts` as a string so precision is never lost.

`formatText` is only a minimal formatter example. When Block Kit is needed, the adapter can call a dedicated SlackMessageFormatter to build blocks. Dynamic content must be escaped properly for `mrkdwn` context; broad mentions should only be added according to a controlled policy.

## 6. Slack Incoming Webhook adapter

An Incoming Webhook fits one-way delivery flows to an already-linked channel. It does not require a bot token per call, but the webhook URL is a secret credential and is normally bound to a fixed channel. The adapter can use Spring WebClient and configure URLs by destination key.

~~~java
@Component
public class SlackIncomingWebhookAdapter implements NotificationPort {
    private final WebClient webClient;
    private final SlackWebhookRegistry webhooks;

    public SlackIncomingWebhookAdapter(
            WebClient.Builder builder,
            SlackWebhookRegistry webhooks) {
        this.webClient = builder.build();
        this.webhooks = webhooks;
    }

    @Override
    public DeliveryTransport transport() {
        return DeliveryTransport.SLACK_INCOMING_WEBHOOK;
    }

    @Override
    public DeliveryReceipt send(
            NotificationCommand command,
            NotificationRoute route) {
        URI webhookUri = webhooks.resolve(route.destinationKey());

        Map<String, Object> payload = Map.of(
                "text", "[" + command.severity() + "] " + command.body());

        String responseBody;
        try {
            responseBody = webClient.post()
                    .uri(webhookUri)
                    .contentType(MediaType.APPLICATION_JSON)
                    .bodyValue(payload)
                    .retrieve()
                    .bodyToMono(String.class)
                    .block(Duration.ofSeconds(5));
        } catch (WebClientRequestException exception) {
            throw new RetryableDeliveryException(
                    "Could not reach Slack Incoming Webhook", exception);
        } catch (WebClientResponseException exception) {
            throw SlackWebhookExceptionMapper.fromHttpError(exception);
        }

        if (!"ok".equals(responseBody == null ? "" : responseBody.trim())) {
            throw SlackWebhookExceptionMapper.fromBody(responseBody);
        }

        return new DeliveryReceipt(
                transport(),
                command.eventId(),
                null,
                Instant.now());
    }
}
~~~

This is a synchronous example to illustrate the adapter boundary. In a reactive application, compose the `Mono` rather than calling `block`. Connection/response timeouts must be configured, HTTP statuses handled, and errors classified based on the actual response. Never log `webhookUri` or include it in exceptions.

An Incoming Webhook typically returns only the plain-text acknowledgment `ok`, without providing a `channel`/`ts` pair like `chat.postMessage`. Consequently, the receipt may have no `externalMessageId`. If the business flow needs thread management, message updates, or permalinks, use the Slack Web API or add another workflow with the necessary data.

## 7. Adapters for email and other webhooks

A common port lets you add adapters without altering event-emitting services. For example, an email adapter takes the same NotificationCommand and translates subject/body into an email:

~~~java
@Component
public class EmailNotificationAdapter implements NotificationPort {
    private final MailSender mailSender;
    private final EmailDestinationRegistry destinations;

    public EmailNotificationAdapter(
            MailSender mailSender,
            EmailDestinationRegistry destinations) {
        this.mailSender = mailSender;
        this.destinations = destinations;
    }

    @Override
    public DeliveryTransport transport() {
        return DeliveryTransport.EMAIL;
    }

    @Override
    public DeliveryReceipt send(
            NotificationCommand command,
            NotificationRoute route) {
        EmailDestination destination =
                destinations.resolve(route.destinationKey());

        SimpleMailMessage message = new SimpleMailMessage();
        message.setTo(destination.address());
        message.setSubject(command.subject());
        message.setText(command.body());

        mailSender.send(message);

        return new DeliveryReceipt(
                transport(),
                command.eventId(),
                null,
                Instant.now());
    }
}
~~~

The example assumes the application already has Spring Mail and `MailSender` configured. The email adapter needs no knowledge of Slack channels, Block Kit, or Slack tokens.

A generic webhook adapter can serialize events according to the receiving system's schema. That adapter requires hostname allow-listing, HTTPS, authentication, and its own timeouts. Do not build an adapter that accepts arbitrary URLs from NotificationCommand, as that can turn the notification service into a proxy sending requests to untrusted addresses.

Not every adapter needs to support the same features. Email has subject and recipient; Slack has channels and threads; other webhooks may have custom event schemas. The shared port should contain only the intersection that is genuinely needed.

## 8. Separating capabilities instead of forcing every channel to support every feature

Slack offers capabilities such as thread replies, message updates, file uploads, and Block Kit. Email or another webhook may have no equivalent concept. Adding all those methods to NotificationPort forces adapters to throw `UnsupportedOperationException` or provide fake implementations.

Keep the core notification port minimal, and create separate ports for specific capabilities. For example:

~~~java
public interface SlackThreadPort {
    DeliveryReceipt reply(
            SlackMessageReference parent,
            NotificationCommand command);
}

public record SlackMessageReference(
        String workspaceId,
        String channelId,
        String threadRootTs) {
}
~~~

SlackThreadPort belongs at the Slack integration boundary or with application services that require threading. The Slack adapter implements it using `chat.postMessage` with `thread_ts`. The email adapter does not have to implement this interface.

Similarly, you can create SlackFilePort for file uploads or SlackMessageManagementPort for message updates/deletions. Add capabilities only when a real use case exists. Do not turn the shared port into a mirror of the entire Slack API.

A useful rule of thumb: business logic that needs a capability depends on the port describing that capability; adapters that do not support it are not registered for that use case.

## 9. Routing by event, environment, and workspace

The router selects the adapter and destination based on policy. For example:

| Event | Environment | Transport | Destination key |
|---|---|---|---|
| Critical incident | Production | Slack Web API | OPS_ALERTS |
| Successful deploy | Production | Slack Incoming Webhook | RELEASES |
| New support ticket | Production | Email | SUPPORT_TEAM |
| Scheduled report | Staging | Slack Web API | TEST_NOTIFICATIONS |

A resolver can read route configurations from a database or configuration store. In multi-workspace systems, the route must explicitly contain or derive the installation/workspace. Never use a single default channel ID or token across all tenants.

Fallback policies also need to be defined. For example, if the Slack adapter encounters a transient error, Slack can be retried; if a permanent configuration error occurs, an alert email can be sent to the operations team per policy. However, a timeout after `chat.postMessage` produces an uncertain outcome: Slack may have already posted the message. Automatically sending an immediate fallback email could cause recipients to receive two notifications. Only fail over when clear rules exist for the `UNKNOWN` state or when the event has appropriate deduplication/reconciliation mechanisms.

Do not let the router implicitly pick an adapter based on which bean initializes first or which adapter errors first. Routing rules must be deterministic, observable, and testable.

## 10. Normalizing errors across adapters

Each provider has its own error codes. Adapters should map technical errors into categories the application service understands while preserving sanitized provider codes for diagnostics.

Example internal error categories:

~~~java
public class RetryableDeliveryException extends RuntimeException {
    public RetryableDeliveryException(String message) {
        super(message);
    }

    public RetryableDeliveryException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class PermanentDeliveryException extends RuntimeException {
    public PermanentDeliveryException(String message) {
        super(message);
    }
}

public class UnknownDeliveryOutcomeException extends RuntimeException {
    public UnknownDeliveryOutcomeException(String message) {
        super(message);
    }
}

public class RateLimitedDeliveryException extends RetryableDeliveryException {
    private final Instant retryAt;

    public RateLimitedDeliveryException(String message, Instant retryAt) {
        super(message);
        this.retryAt = retryAt;
    }

    public Instant retryAt() {
        return retryAt;
    }
}
~~~

Reference error mapping:

| Error category | Examples | Handling |
|---|---|---|
| Retryable | Connection timeout, HTTP 5xx | Bounded retry with backoff and jitter |
| Rate limited | HTTP 429, Slack `ratelimited` | Respect `Retry-After` or provider-returned retry time |
| Permanent | Invalid payload, missing scope, wrong destination | Mark failed and require configuration/data fix |
| Reauthorization | Token revoked or installation removed | Transition installation to reauthorization-required state |
| Unknown outcome | Timeout after POST that may have been processed | Reconcile before retrying or failing over |

Do not turn every error into RetryableDeliveryException. Retrying a revoked token or invalid payload indefinitely clogs queues and generates unnecessary load. Conversely, transient network errors should not be immediately marked permanent.

`missing_scope` and channel-access errors should be distinguished. A token may be valid while lacking a scope or while the bot is absent from the channel. The adapter should preserve the provider error code in sanitized metadata so operators know whether to fix scopes or channel membership.

## 11. Placing retries and Outbox in the orchestration layer

The adapter is responsible for calling the provider and translating the response. Retry policies, rescheduling, and state persistence generally belong to the application service or worker, where they can coordinate with the queue/database.

For critical notifications, write the outbox event in the same transaction as the business action:

~~~mermaid
sequenceDiagram
    participant Biz as Business service
    participant DB as Database
    participant Worker as Notification worker
    participant Router as Router
    participant Adapter as Provider adapter
    participant Provider as Slack / Email
    Biz->>DB: Commit business change + outbox
    Worker->>DB: Claim pending notification
    Worker->>Router: Resolve transport and destination
    Router->>Adapter: Send normalized command
    Adapter->>Provider: Provider API request
    Provider-->>Adapter: Response
    Adapter-->>Worker: Delivery receipt or normalized error
    Worker->>DB: Persist status and receipt
~~~

The worker can manage `PENDING`, `SENDING`, `SENT`, `RETRY`, `FAILED`, and `UNKNOWN` states. These are internal model states, not provider states.

Do not hold a database transaction open while waiting for an HTTP call. Claim work in a short transaction, call the adapter outside the transaction, and persist the result in another transaction. If the worker crashes after Slack accepts the message but before the receipt is persisted, the outcome is unknown; an outbox alone cannot guarantee exactly-once delivery. You need internal idempotency keys, reconciliation, and a policy for handling potential duplicates.

Place retries in one unified location so adapters do not perform nested retries. If the SDK, WebClient, and worker all retry independently, the actual number of attempts can grow exponentially. Adapters should return classified errors; the worker decides when and how many times to retry.

## 12. Adapter configuration and security

Each adapter requires its own configuration, yet secrets do not belong in the domain model.

| Configuration | Appropriate storage | Notes |
|---|---|---|
| Slack bot token / refresh token | Secret manager or encrypted installation store | Bound to a specific workspace/installation |
| Incoming Webhook URL | Secret manager | Never commit to Git, never log |
| Slack Signing Secret | Secret manager | Used to verify incoming callbacks, never used as a bot token |
| Email credentials | Secret manager or mail provider configuration | Never place passwords in NotificationCommand |
| Generic webhook credentials | Secret manager | Bound to an allow-listed endpoint |

Use ConfigurationProperties or constructor injection to configure adapters. Adapters can be toggled per environment, but startup should detect missing mandatory configuration rather than waiting until an alert triggers to fail.

The destination registry should map logical keys to controlled IDs or secret references. Never return webhook URLs or tokens from the registry to controllers, DTOs, or logs. Never allow end users to supply an arbitrary hostname for an adapter to call.

When switching providers or rotating secrets, adapters can be reconfigured without touching the domain. However, verify installations, scopes, channel membership, and secret versions before switching production routes.

## 13. Testing ports and adapters independently

Separating ports from adapters enables distinct testing layers.

### Business unit tests

Use a fake or mock NotificationPort to verify that business logic emits the intended notification:

~~~java
@Test
void incidentServiceRequestsCriticalNotification() {
    RecordingNotificationPort port = new RecordingNotificationPort();
    IncidentNotificationService service =
            new IncidentNotificationService(port);

    service.notifyCriticalIncident("INC-4821");

    assertEquals(1, port.commands().size());
    assertEquals(
            NotificationSeverity.CRITICAL,
            port.commands().get(0).severity());
}
~~~

RecordingNotificationPort is an application-defined test fake. This test needs no Slack token, workspace, or network. It verifies that business logic chooses the right content and alert severity.

### Router unit tests

Verify routing cases:

- Production incidents select Slack Web API and OPS_ALERTS.
- Routine deployments select the configured release route.
- Tenants/workspaces with no mapping are explicitly rejected.
- Destination keys outside the allow-list cannot pick arbitrary URLs or channels.
- Misconfigured adapters are caught before sending.

### Adapter tests

The Slack Web API adapter must verify that requests contain the right channel ID, right text/blocks, and that `ok` responses map to a receipt with `channel`/`ts`. Responses such as `missing_scope`, `token_revoked`, `ratelimited`, 5xx, and timeouts must be classified distinctly.

The Incoming Webhook adapter must verify POST JSON, Content-Type, body text, `ok` response, and HTTP error handling. The email adapter must verify recipient, subject, and body. Use a mock HTTP server or mock provider client to avoid sending real messages.

### Shared contract tests

A shared contract test suite can be created for every NotificationPort:

- Rejects commands missing an event ID or body.
- Returns a receipt bound to the matching event ID when the provider accepts.
- Never returns a successful receipt when the provider rejects the request.
- Maps errors into retryable/permanent/rate-limited categories.
- Never exposes secrets in exceptions or logs.
- Never alters destinations outside validated configuration.

Adapters with differing capabilities should have dedicated tests for capability ports such as threads or file uploads. Do not force the email adapter to simulate Slack threads just to satisfy an ill-fitting contract.

## 14. Multi-channel observability

Logs and metrics should share a correlation/event ID to trace notifications end-to-end from business logic to adapters. Fields to record include:

- Internal `event_id`.
- Event type and severity level.
- Selected transport.
- Internal destination key.
- Workspace/tenant per logging policy.
- Status (`SENT`, `RETRY`, `FAILED`, or `UNKNOWN`).
- Sanitized provider error code.
- Delivery latency and attempt count.

Never log bot tokens, refresh tokens, webhook URLs, Signing Secrets, email passwords, or payloads containing sensitive data. Avoid placing channel IDs, emails, or tenant IDs in high-cardinality metric labels unless the observability system is explicitly sized for it.

Useful metrics include deliveries by transport, success rate, latency, failures by category, messages awaiting retry, and count of `UNKNOWN` outcomes. Tracking by provider helps determine whether an issue is isolated to Slack or affects the entire notification system.

## 15. Common design mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Domain service calls Slack SDK directly | Business logic coupled to provider | Depend on NotificationPort |
| Port contains ChatPostMessageRequest or Block Kit models | Other adapters cannot implement naturally | Use neutral commands |
| Single interface forces every adapter to support threads, files, updates | Adapters must fake it or throw unsupported | Extract capability ports |
| Destination is a URL supplied by client | Risk of sending to untrusted endpoints and leaking secrets | Use an allow-listed destination key |
| Router selects adapter by bean order | Unpredictable behavior when configuration changes | Route explicitly via policy |
| Each adapter retries without limits | Retry storms and duplicate sends | Coordinate retries centrally |
| Timeouts treated as guaranteed failures | Risk of duplicate sends or dual failover | Use `UNKNOWN` status and reconcile |
| Receipt claims recipient read the message | Misrepresents provider response semantics | Only record that provider accepted the request |

There is no need to over-abstract every detail upfront. If a product only sends to Slack with no plans for other channels, a small Slack sender may suffice. Port/adapter becomes valuable when the application has multiple providers, multiple delivery mechanisms, or needs independent business-logic testing. Keep abstractions small around current use cases and expand as real needs arise.

## 16. Pre-deployment checklist

- [ ] Domain/application services depend only on application ports, with no Slack SDK imports.
- [ ] NotificationCommand expresses business intent and contains no tokens, webhook URLs, or provider requests.
- [ ] Destination key is an allow-listed logical key mapped on the backend.
- [ ] Each adapter translates commands into provider requests and normalizes results/errors.
- [ ] Slack Web API adapter checks `ok` and persists `channel`/`ts` when available.
- [ ] Incoming Webhook adapter checks HTTP status and confirmation body.
- [ ] Email or other webhook adapters implement only applicable capabilities.
- [ ] Threading, file uploads, and message operations live in separate capability ports when needed.
- [ ] Router selects transport/destination via explicit policy.
- [ ] Retries, backoff, rate limits, and `UNKNOWN` states are orchestrated centrally.
- [ ] Outbox/queue persists work that must survive restarts.
- [ ] Secrets are managed outside the domain and never appear in logs.
- [ ] Business unit tests run against fake ports; adapters have dedicated tests and fitting contract tests.
- [ ] Failover is tested to avoid duplicate sends when provider outcomes are uncertain.

Port/adapter establishes a clean boundary between business decisions and how notifications reach recipients. Keeping ports small, routes explicit, adapters responsible for provider translation, and dedicated capability ports for channel-specific features allows a Java/Spring application to expand from Slack to email or other webhooks while keeping errors, access control, and delivery behavior under control.
