# Designing `SlackNotificationService` and Structured Delivery Results

In a Spring Boot application, business logic should not have to understand Slack Web API call details, parse SDK exceptions, or guess whether a message was sent. A well-designed `SlackNotificationService` accepts a clear notification request, selects the conversation from controlled configuration, calls Slack, and returns a structured result so the caller can decide the next step.

This lesson belongs to the **Spring Boot Integration** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module teaches how to build a Slack notification system for Java/Spring applications using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit—including routing to channels or threads, protecting tokens, handling rate limits, retries, delivery errors, and testing. The focus here is designing the service boundary, input contract, and delivery result so the application can persist state, retry appropriate cases, and observe failures without depending on internal Slack SDK details.

After this lesson, you will be able to:

- Decouple business notification requests from the Slack Web API.
- Design a `SlackNotificationService` with clear responsibilities and high testability.
- Return a `DeliveryResult` containing status, event ID, conversation ID, and message timestamp.
- Distinguish Slack request rejections, configuration errors, rate limits, and uncertain outcomes.
- Let an orchestration layer decide retries, dead-lettering, or reconciliation based on structured results.
- Integrate the service into Spring Boot using configuration properties and dependency injection.

## 1. Why a Dedicated Service Is Needed

If controllers, listeners, or business services call `MethodsClient.chatPostMessage` directly, multiple parts of the application end up duplicating the same concerns: looking up channel IDs, building requests, checking `ok`, reading `ts`, classifying errors, and logging. When delivery behavior changes—such as adding threads or moving certain routes to DMs—scattered call sites easily drift out of sync.

`SlackNotificationService` establishes a uniform boundary. The business layer describes the event to notify; the service turns the request into a Slack message and returns a result. A higher orchestration layer can persist the result to an outbox, schedule retries, or raise operational alerts.

A practical division of responsibilities:

| Component | Responsibility |
|---|---|
| Business service / event listener | Identifies the event, severity, and target person or group |
| `NotificationCommand` | Carries the minimal data required to send a notification |
| `SlackDestinationResolver` | Maps the notification kind to a configured conversation ID |
| `SlackNotificationService` | Builds the request, calls Slack, classifies the response, and returns a result |
| `DeliveryResult` | Represents the delivery outcome with stable data, containing no secrets |
| Outbox / delivery coordinator | Persists state, prevents duplicate processing, handles retries or reconciliation |
| Slack Java SDK | Executes HTTP requests and deserializes Slack responses |

The service should not make business decisions such as who is permitted to view customer data or whether to escalate to an on-call responder. Those decisions belong in policy and business layers. The service receives a destination determined by the resolver and performs delivery within the bot's permissions.

## 2. Designing the Input Contract

Do not pass an arbitrary message string together with a channel ID supplied by an external request. Define a command describing the event and notification kind; the resolver uses the notification kind to obtain the conversation ID from managed configuration.

Example enum and command:

```java
public enum NotificationKind {
    SUPPORT_ALERT("support-alert"),
    SECURITY_INCIDENT("security-incident"),
    DEPLOYMENT_UPDATE("deployment-update");

    private final String routeKey;

    NotificationKind(String routeKey) {
        this.routeKey = routeKey;
    }

    public String routeKey() {
        return routeKey;
    }
}
```

```java
public record NotificationCommand(
        String eventId,
        NotificationKind kind,
        String text,
        String parentTs) {
}
```

Field meanings:

- `eventId`: unique event identifier in the business system, used for reconciliation and deduplication.
- `kind`: notification kind so the resolver selects the delivery route.
- `text`: fallback or primary message content. Even when using Block Kit, still provide meaningful `text` for notification previews and clients that do not render full blocks.
- `parentTs`: timestamp of the parent message if this update should be posted in a thread; leave `null` or blank for a new message.

Do not include bot tokens, Incoming Webhook URLs, or upload URLs in the command. Do not accept `channelId` directly from a public payload and pass it straight to Slack. If business logic needs to send a DM, verify the recipient from assignment data, open the DM via `conversations.open`, and pass the valid conversation ID to the sending layer.

The command should be validated before calling Slack. `eventId`, `kind`, and `text` must have values; `parentTs` should only be used when the application has persisted the original message's timestamp in the same conversation. A command missing required fields is a local input error, not a Slack error, and should not be retried.

## 3. Routing Conversations via Spring Boot Configuration

Store conversation IDs in environment configuration. Use stable route keys in code, while specific IDs are supplied via environment variables or deployment configuration.

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  destinations:
    support-alert: ${SLACK_CHANNEL_SUPPORT_ALERT}
    security-incident: ${SLACK_CHANNEL_SECURITY_INCIDENT}
    deployment-update: ${SLACK_CHANNEL_DEPLOYMENT_UPDATE}
```

Example properties for Spring Boot 3 and Java 17:

```java
import java.util.Map;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "slack")
public record SlackProperties(
        String botToken,
        Map<String, String> destinations) {
}
```

Register properties and the Slack client:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(SlackProperties.class)
public class SlackConfiguration {
    @Bean
    MethodsClient slackMethodsClient(SlackProperties properties) {
        if (properties.botToken() == null || properties.botToken().isBlank()) {
            throw new IllegalStateException("SLACK_BOT_TOKEN is required");
        }
        return Slack.getInstance().methods(properties.botToken());
    }
}
```

The resolver simply returns the configured ID:

```java
import org.springframework.stereotype.Component;

@Component
public class SlackDestinationResolver {
    private final SlackProperties properties;

    public SlackDestinationResolver(SlackProperties properties) {
        this.properties = properties;
    }

    public String channelFor(NotificationKind kind) {
        if (kind == null || properties.destinations() == null) {
            return null;
        }
        return properties.destinations().get(kind.routeKey());
    }
}
```

In production, verify the bot has been invited to all target channels. The bot token requires the `chat:write` scope; that scope does not automatically add the bot to private channels. If a route has no ID, the service returns a configuration error so administrators can fix it. Never redirect security alerts to a public channel when a private route is missing or the bot loses access.

## 4. Designing a Structured `DeliveryResult`

A good delivery result tells the caller what happened and what the next action should be. Returning a `boolean` is not enough: `false` could mean a bad token, missing scope, rate limit, non-existent channel, or a timeout after Slack may have already posted the message.

Use an enum for status and a record for result data:

```java
public enum DeliveryStatus {
    SENT,
    INVALID_REQUEST,
    CONFIGURATION_ERROR,
    REJECTED,
    RETRYABLE_FAILURE,
    UNKNOWN
}
```

```java
public record DeliveryResult(
        DeliveryStatus status,
        String eventId,
        String conversationId,
        String messageTs,
        String slackError,
        Integer httpStatus,
        Long retryAfterSeconds,
        String diagnosticCode) {

    public boolean sent() {
        return status == DeliveryStatus.SENT;
    }

    public boolean retryAfterDelay() {
        return status == DeliveryStatus.RETRYABLE_FAILURE;
    }
}
```

Meaning of each field:

| Field | Meaning |
|---|---|
| `status` | Business-meaningful delivery status |
| `eventId` | Event identifier from the source system |
| `conversationId` | Actual channel or conversation used as destination |
| `messageTs` | Timestamp returned by Slack when the message is posted successfully |
| `slackError` | Slack error code such as `not_in_channel` or `missing_scope`, if present |
| `httpStatus` | HTTP status when the SDK throws an HTTP response exception |
| `retryAfterSeconds` | Wait duration from the `Retry-After` header on HTTP 429 |
| `diagnosticCode` | Stable diagnostic code defined by the application |

Do not include access tokens, webhook URLs, full request payloads, or stack traces in `DeliveryResult`. The result may be persisted in a database, sent over a message broker, or returned from a REST layer; it must be safe to log under the application's data policy.

The statuses are used as follows:

- `SENT`: Slack confirmed `ok: true` and returned a message timestamp.
- `INVALID_REQUEST`: the command is missing an event ID, notification kind, or required text.
- `CONFIGURATION_ERROR`: no matching route exists or conversation ID configuration was not provided.
- `REJECTED`: Slack returned `ok: false` or HTTP 4xx for an error that cannot be fixed by retrying immediately.
- `RETRYABLE_FAILURE`: Slack returned HTTP 429; the caller can reschedule according to `Retry-After`.
- `UNKNOWN`: timeout, connection failure, or HTTP 5xx leaving the application uncertain whether the message was created; requires reconciliation before resending.

Distinguishing `RETRYABLE_FAILURE` from `UNKNOWN` is critical. HTTP 429 indicates Slack is throttling requests and provides a wait duration; a timeout can occur after Slack has already accepted the message. Retrying an uncertain outcome blindly can create duplicate messages.

## 5. Implementing `SlackNotificationService`

The following service uses synchronous `MethodsClient` to illustrate request construction, response checking, and translating exceptions into `DeliveryResult`. The client can be swapped for an async client in another scenario, while keeping the result contract unchanged so the business layer does not depend on the client type.

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;
import org.springframework.stereotype.Service;

@Service
public class SlackNotificationService {
    private final MethodsClient methods;
    private final SlackDestinationResolver destinations;

    public SlackNotificationService(
            MethodsClient methods,
            SlackDestinationResolver destinations) {
        this.methods = methods;
        this.destinations = destinations;
    }

    public DeliveryResult send(NotificationCommand command) {
        if (command == null
                || command.eventId() == null || command.eventId().isBlank()
                || command.kind() == null
                || command.text() == null || command.text().isBlank()) {
            return new DeliveryResult(
                    DeliveryStatus.INVALID_REQUEST,
                    command == null ? null : command.eventId(),
                    null, null, null, null, null, "invalid_command");
        }

        String conversationId = destinations.channelFor(command.kind());
        if (conversationId == null || conversationId.isBlank()) {
            return new DeliveryResult(
                    DeliveryStatus.CONFIGURATION_ERROR,
                    command.eventId(), null, null, null, null, null,
                    "destination_not_configured");
        }

        ChatPostMessageRequest.Builder request = ChatPostMessageRequest.builder()
                .channel(conversationId)
                .text(command.text());

        if (command.parentTs() != null && !command.parentTs().isBlank()) {
            request.threadTs(command.parentTs());
        }

        try {
            ChatPostMessageResponse response = methods.chatPostMessage(request.build());

            if (response == null) {
                return unknown(command, conversationId, null, "empty_slack_response");
            }

            if (!response.isOk()) {
                String error = response.getError();
                if ("ratelimited".equals(error)) {
                    return new DeliveryResult(
                            DeliveryStatus.RETRYABLE_FAILURE,
                            command.eventId(), conversationId, null, error,
                            null, null, "slack_rate_limited");
                }
                return new DeliveryResult(
                        DeliveryStatus.REJECTED,
                        command.eventId(), conversationId, null, error,
                        null, null, "slack_rejected_request");
            }

            if (response.getTs() == null || response.getTs().isBlank()) {
                return unknown(command, conversationId, null,
                        "missing_message_timestamp");
            }

            String actualConversationId = response.getChannel() == null
                    ? conversationId : response.getChannel();

            return new DeliveryResult(
                    DeliveryStatus.SENT,
                    command.eventId(), actualConversationId, response.getTs(),
                    null, 200, null, null);

        } catch (SlackApiException exception) {
            var httpResponse = exception.getResponse();
            Integer httpStatus = httpResponse == null
                    ? null : httpResponse.code();
            String retryAfterHeader = httpResponse == null
                    ? null : httpResponse.header("Retry-After");
            Long retryAfter = parseRetryAfter(retryAfterHeader);

            if (httpStatus != null && httpStatus == 429) {
                return new DeliveryResult(
                        DeliveryStatus.RETRYABLE_FAILURE,
                        command.eventId(), conversationId, null, null,
                        httpStatus, retryAfter, "slack_http_429");
            }

            if (httpStatus != null && httpStatus >= 500) {
                return unknown(command, conversationId, httpStatus,
                        "slack_server_response_uncertain");
            }

            return new DeliveryResult(
                    DeliveryStatus.REJECTED,
                    command.eventId(), conversationId, null, null,
                    httpStatus, null, "slack_http_rejected_request");

        } catch (IOException exception) {
            // Outcome may be uncertain: Slack may have received the request before timeout.
            return unknown(command, conversationId, null,
                    "transport_outcome_unknown");
        }
    }

    private DeliveryResult unknown(
            NotificationCommand command,
            String conversationId,
            Integer httpStatus,
            String diagnosticCode) {
        return new DeliveryResult(
                DeliveryStatus.UNKNOWN,
                command.eventId(), conversationId, null, null,
                httpStatus, null, diagnosticCode);
    }

    private Long parseRetryAfter(String value) {
        if (value == null || value.isBlank()) {
            return null;
        }
        try {
            return Long.parseLong(value.trim());
        } catch (NumberFormatException ignored) {
            return null;
        }
    }
}
```

This is a baseline example demonstrating the contract and handling branches. In a real project, `parseRetryAfter`, error mapping, and result creation can be extracted into separate components, along with timeouts, metrics, and structured logging. Do not log `exception.getMessage()` blindly because the exception or HTTP client may embed URLs, headers, or request data that must not be leaked.

Note on classification: HTTP 429 is treated as retryable after the duration requested by Slack. HTTP 5xx and `IOException` are mapped to `UNKNOWN` so the orchestration layer reconciles first, since the application cannot be sure the message was not created. A Slack response with `ok:false` is treated as a request-level business error and typically requires fixing the route, scope, or membership rather than retrying repeatedly.

## 6. How the Calling Layer Handles `DeliveryResult`

`SlackNotificationService` only returns the result. A coordinator or worker is responsible for updating outbox state and deciding the next action.

| `DeliveryStatus` | Caller action |
|---|---|
| `SENT` | Store `conversationId` and `messageTs`; mark delivery successful |
| `INVALID_REQUEST` | Mark data error; do not retry |
| `CONFIGURATION_ERROR` | Report configuration error or move to pending-configuration queue; do not switch to another channel |
| `REJECTED` | Record `slackError`/`httpStatus`; require fixing scope, membership, token, or content |
| `RETRYABLE_FAILURE` | Schedule retry according to `retryAfterSeconds`, bounded by max attempts |
| `UNKNOWN` | Reconcile message status before resending |

Example coordinator:

```java
import java.time.Duration;
import org.springframework.stereotype.Component;

@Component
public class NotificationDeliveryCoordinator {
    private final SlackNotificationService slack;
    private final DeliveryStore deliveryStore;

    public NotificationDeliveryCoordinator(
            SlackNotificationService slack,
            DeliveryStore deliveryStore) {
        this.slack = slack;
        this.deliveryStore = deliveryStore;
    }

    public void deliver(NotificationCommand command) {
        DeliveryResult result = slack.send(command);

        switch (result.status()) {
            case SENT -> deliveryStore.markSent(
                    result.eventId(),
                    result.conversationId(),
                    result.messageTs());
            case RETRYABLE_FAILURE -> deliveryStore.scheduleRetry(
                    result.eventId(),
                    Duration.ofSeconds(result.retryAfterSeconds() == null
                            ? 1 : result.retryAfterSeconds()));
            case UNKNOWN -> deliveryStore.markForReconciliation(
                    result.eventId(), result.diagnosticCode());
            case INVALID_REQUEST, CONFIGURATION_ERROR, REJECTED ->
                    deliveryStore.markFailed(
                            result.eventId(),
                            result.status().name(),
                            result.slackError(),
                            result.diagnosticCode());
        }
    }
}
```

`DeliveryStore` is an illustrative application interface, not a Slack API. State persistence must be durable. If the system uses transactions, write the outbox before sending; do not hold a database transaction open across the network wait. When Slack returns a result, update the delivery record in a short transaction.

If `retryAfterSeconds` is missing, the caller must apply a bounded default policy and record the missing header. Do not turn a `null` value into an infinite retry loop. For configuration or permission errors, require corrective action before re-queuing the job.

## 7. Why `UNKNOWN` Results Must Be Reconciled

A request can reach Slack and post the message successfully, only for the connection to drop before the application receives the response. The application sees an `IOException` or timeout, even though the message may already appear in the channel. Retrying immediately can send two identical messages to readers.

This is why `UNKNOWN` differs from `RETRYABLE_FAILURE`. `UNKNOWN` does not say Slack rejected the request; it says the application lacks sufficient evidence to determine the outcome. Reconciliation can use:

- `eventId` included in message content or metadata to trace the message.
- Conversation ID and send time window.
- Message history or stored message data if the application has appropriate read scopes and access permissions.
- Internal sanitized request logs.
- A manual confirmation step for high-impact alerts.

Do not assume `chat.postMessage` provides a universal idempotency key for Slack to deduplicate messages automatically. If business logic requires deduplication, generate a unique key on the application side—such as `(eventId, destinationKey, notificationVersion)`—and ensure only one worker can process a given delivery job at a time.

If reconciliation finds no message, the caller can decide to resend according to policy. If found, save `messageTs` and transition to `SENT`. If reconciliation cannot be performed due to missing read permissions or altered history, keep the `UNKNOWN` status and escalate to operations; never silently assume success or failure.

## 8. Logging and Metrics Without Leaking Data

Structured results keep logs consistent across delivery routes. A log event may include:

```json
{
  "eventId": "INC-2026-0042",
  "destinationKey": "support-alert",
  "status": "SENT",
  "conversationId": "C0123456789",
  "messageTs": "1732100000.000100",
  "durationMs": 420
}
```

Log `conversationId` and `messageTs` only when allowed by logging policy. Do not log bot tokens, webhook URLs, upload URLs, full payloads containing customer data, or unsanitized exception messages. For errors, prefer `diagnosticCode`, `slackError`, and HTTP status.

Useful metrics:

- Successful message count by destination key.
- Failure count by `DeliveryStatus` and Slack error code.
- HTTP 429 rate and retry wait duration.
- Number of delivery jobs in `UNKNOWN` status and their age.
- Latency from event creation to delivery result.
- Average retry attempts and count of jobs moved to dead-letter.

Do not attach `eventId`, email, or user ID as high-cardinality metric labels. Use bounded labels such as `destination`, `status`, and `error_category`; keep event IDs in logs or traces for per-case lookup.

## 9. Testing `SlackNotificationService`

The service can be tested without calling real Slack by mocking `MethodsClient` and `SlackDestinationResolver`. Focus on the result contract and request construction.

Important unit test cases:

1. Valid command and Slack returns `ok:true`: result is `SENT` with conversation ID and `messageTs`.
2. Command missing `eventId`, `kind`, or `text`: `INVALID_REQUEST`, no call to Slack.
3. Unconfigured route: `CONFIGURATION_ERROR`, no call to Slack.
4. Command with `parentTs`: request includes `thread_ts` matching the timestamp.
5. Command without `parentTs`: request creates a new message without passing a thread timestamp.
6. Slack returns `ok:false` with `not_in_channel`: `REJECTED`, preserving the error code for membership handling.
7. Slack returns `ok:false` with `missing_scope`: `REJECTED`, no automatic retry.
8. Slack returns HTTP 429: `RETRYABLE_FAILURE` with `Retry-After` extracted if present.
9. Slack returns HTTP 5xx: `UNKNOWN`, requiring reconciliation.
10. Connection error or timeout: `UNKNOWN`, do not blindly retry immediately.
11. Response `ok:true` but missing `ts`: `UNKNOWN`, do not mark as sent.
12. Missing or blank token at startup: Spring context fails to initialize the Slack client.

Some tests should verify that the request sends the exact `channel`, `text`, and `thread_ts`. If you prefer not to depend on SDK builder classes in unit tests, wrap `MethodsClient` behind a small application interface—such as `SlackMessageGateway`—and use a fake gateway to test the service. Separate integration tests will verify the adapter invokes the Slack SDK properly.

## 10. Testing the Coordinator and Delivery Lifecycle

Beyond the service, test how the caller handles each outcome:

| Simulated result | Behavior to verify |
|---|---|
| `SENT` | Stores `messageTs` and marks delivery complete |
| `INVALID_REQUEST` | Marks data error, does not create a retry job |
| `CONFIGURATION_ERROR` | Reports missing configuration, does not use a fallback channel |
| `REJECTED` | Persists error and waits for permission or configuration fix |
| `RETRYABLE_FAILURE` | Schedules after the Slack-specified duration, bounded retries |
| `UNKNOWN` | Transitions to reconciliation state, does not immediately resend |

Also test two workers receiving the same `eventId` concurrently to verify that the idempotency key or job-claiming mechanism allows only one worker to send. For notifications requiring guaranteed no-loss delivery, test restarting after writing the outbox but before Slack responds; once the application restarts, the job must be recovered from persisted state.

Integration tests should use a Slack test workspace and channel. Verify the bot has `chat:write`, has joined the target channel, and the real response contains `ok:true`, `channel`, and `ts`. Do not test membership errors or retry storms on production channels.

## 11. Extending to Block Kit, DMs, and `AsyncMethodsClient`

The `DeliveryResult` design should remain independent of how messages are constructed. Today the service may send plain text; later it can send Block Kit by extending the command with a list of blocks while keeping fallback `text`. The result still contains status, conversation ID, and timestamp.

If DMs are needed, add a recipient-routing step: verify the user ID, call `conversations.open`, and use the returned conversation ID to send. Do not pass a user ID directly into the channel field when the API expects a conversation ID. To update a thread, use `parentTs` belonging to that conversation.

If migrating to `AsyncMethodsClient`, the service can return `CompletableFuture<DeliveryResult>` without changing the meaning of the statuses. A normally completed future still needs `ok` checked on the response; an exceptionally completed future needs to be classified into `RETRYABLE_FAILURE`, `REJECTED`, or `UNKNOWN` depending on HTTP status and cause. The orchestration layer remains responsible for persisting results and retries.

Do not let a single interface return `DeliveryResult` in some runtime configurations and `CompletableFuture<DeliveryResult>` in others. Choose one consistent contract per adapter or provide separate interfaces for sync and async so callers understand how to use it.

## 12. Complete Flow Example in a Support Application

When monitoring detects `payment-api` degradation, an event listener creates a `NotificationCommand` with `eventId`, `SUPPORT_ALERT`, alert content, and no `parentTs`. The outbox persists the job before a worker processes it. `SlackNotificationService` uses the resolver to get the support channel's conversation ID and calls `chat.postMessage`.

If Slack returns `ok:true`, the service returns `SENT` along with `channel` and `ts`; the coordinator stores these values. When an update arrives for the same incident, the event listener creates a new command with `parentTs` set to the saved original message timestamp so the follow-up appears in the thread. If Slack returns HTTP 429, the result has `RETRYABLE_FAILURE` and `retryAfterSeconds`; the coordinator reschedules after the specified interval. If the connection times out, the result is `UNKNOWN`; the system reconciles before deciding to resend.

If the security channel is not configured, the service returns `CONFIGURATION_ERROR`. The coordinator marks a configuration error and alerts operations. It does not redirect the alert to a public support channel. Once an administrator configures the right ID and confirms bot access, the job can be re-queued through a controlled workflow.

This design ensures the business layer only needs to understand one command and one result. Slack API details are encapsulated in the adapter/service, while durability, retries, deduplication, and reconciliation are managed in the delivery layer. When delivery mechanisms change, the structured contract lets the rest of the application keep running reliably.

## References

- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: Web API errors](https://docs.slack.dev/reference/methods/)
- [Slack: Web API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack Java SDK: Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Spring Boot: Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Java: CompletableFuture](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletableFuture.html)

## Conclusion

`SlackNotificationService` should accept a business command, obtain the conversation ID from a configured resolver, call Slack, and return a structured `DeliveryResult`. The result must distinguish successful delivery, invalid input, missing configuration, Slack rejection, rate limits, and uncertain states. The orchestration layer uses that result to save `messageTs`, schedule retries according to `Retry-After`, fix permissions, or reconcile timeouts before resending. Clearly separating service, resolver, result, and delivery coordinator makes Spring Boot integration easier to test, observe, and protect against duplicates or misrouted alerts.
