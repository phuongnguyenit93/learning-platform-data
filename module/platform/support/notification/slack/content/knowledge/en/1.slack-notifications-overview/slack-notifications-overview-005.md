# The Journey from Business Event to Slack Message

A useful Slack notification starts with a meaningful event in the application, such as an order transitioning to a state requiring action, a background job failing, or a support request approaching its SLA deadline. The application needs to turn that event into understandable content, pick the right channel or conversation, send it via Slack, and record the outcome. Calling an HTTP endpoint directly where the event occurs quickly couples business code to Slack, makes testing difficult, and easily produces duplicate or noisy notifications.

In a Java/Spring system, Slack should be treated as a notification destination behind a clear integration boundary. The overall flow is:

```mermaid
flowchart TD
    A[Business event] --> B[Application emits event]
    B --> C[Notification service]
    C --> D[Normalize and build content]
    D --> E[Routing policy]
    E --> F{Delivery channel}
    F -->|Incoming Webhook| G[Webhook URL]
    F -->|Web API / Slack SDK| H[chat.postMessage]
    G --> I[Slack]
    H --> I
    I --> J[Result and delivery log]
    J --> K{Succeeded?}
    K -->|No| L[Bounded retry / Dead letter]
    K -->|Yes| M[Update status]
```

The diagram illustrates the main responsibilities. Depending on application scale, they can reside in one service or be split into separate components. What matters is that business logic does not need to know how Slack payloads are constructed or where tokens are stored.

## 1. Starting from a Business Event

An event describes what happened in the business domain. Examples:

- `PaymentFailed`: a payment failed and needs operator inspection.
- `SupportTicketEscalated`: a support ticket was escalated in priority.
- `DeploymentCompleted`: a deployment finished.
- `ScheduledJobFailed`: a scheduled job encountered an error.

Events should carry stable business data, such as entity IDs, status, timestamp, severity, and a link to the details page in the application. Avoid putting `channelId`, webhook URLs, or bot tokens directly into events. Those are integration configuration details that can change independently of business logic.

For example, an internal event can be represented as a Java record:

```java
import java.time.Instant;

public record PaymentFailed(
    String eventId,
    String paymentId,
    String orderId,
    String reason,
    Instant occurredAt,
    String detailsUrl
) {}
```

`eventId` is the unique identifier of the event. It helps the application detect when the same event is reprocessed if a consumer receives a message multiple times or when a process restarts. `detailsUrl` should be a URL constructed by the application from validated data; do not arbitrarily splice user-submitted URLs into operational notifications.

Events can be published in-process after a business transaction succeeds, or sent through a message broker. For systems that must guarantee no notifications are lost if the application stops abruptly, the Transactional Outbox pattern is often suitable: save the event to an outbox table in the same transaction that updates business data, then have a worker read the outbox and forward the event to the notification flow. This prevents the scenario where the transaction commits but the process crashes before sending the event.

## 2. Turning an Event into a Notification Request

The notification service receives the event, determines whether a notification should be sent, and creates a Slack-independent notification model. This model can contain:

- Title and main body content.
- Priority level or event type.
- Logical recipient, such as `support-on-call` or `platform-operations`.
- Routing key, such as `payment.alerts` or `deployments`.
- Reference to a parent message if replying in a thread.
- Deduplication key and tracing metadata.

Example:

```java
public record NotificationCommand(
    String eventId,
    String notificationType,
    String title,
    String message,
    String recipientKey,
    String threadTs,
    String detailsUrl
) {}
```

`recipientKey` is an application-managed logical name, not a free-form channel name entered by users. Configuration can map `support-on-call` to the corresponding channel ID per environment. As a result, when channels change or on-call rotations split, event-handling code does not need to change.

Before sending, apply notification policies: which event types are permitted, which severities must be sent immediately, which events should be batched over a time window, and which data must be masked. A technical error repeating thousands of times might only warrant a single open alert with a recurrence count instead of thousands of separate messages.

## 3. Choosing Incoming Webhooks or the Slack Web API

Slack offers multiple integration approaches. The two common choices serve different purposes.

| Criterion | Incoming Webhooks | Slack Web API |
|---|---|---|
| Delivery method | POST JSON to an issued webhook URL | Call an API method, typically `chat.postMessage` |
| Routing | Bound to the channel configured for the webhook | Pass channel ID in the request |
| Threads | Can post to a thread when `thread_ts` is known | Supports `thread_ts` in the request |
| Authentication | Secret embedded in the webhook URL | Bot token or token with appropriate scopes |
| Best suited for | Simple alerts to a fixed channel | Multiple channels, threads, API operations, and detailed responses |

### Incoming Webhooks

An Incoming Webhook is suitable when the application only needs to push notifications to a channel selected in Slack configuration. The application sends an HTTP POST with a JSON payload, for example:

```json
{
  "text": "Payment PAY-1042 failed. Please check order ORD-8821."
}
```

You can add `blocks` to format content with Block Kit. The webhook URL represents permission to post to the configured destination, so it must be kept secret. Anyone possessing the URL can use it to send notifications to that channel.

A webhook is bound to the channel configured when it was created. Do not design a system assuming you can arbitrarily override the channel, sender name, or icon simply by adding payload fields. If you need to choose channels dynamically per event, use the Web API.

### Slack Web API

With the Web API, the application calls a method like `chat.postMessage`, passing the channel ID and content. The bot token needs appropriate scopes, usually `chat:write`, and the bot must have access to the target channel. Do not use a channel's display name as a durable identifier; store the channel ID in configuration.

Conceptual payload example:

```json
{
  "channel": "C0123456789",
  "text": "Payment PAY-1042 failed.",
  "thread_ts": "1712345678.000100"
}
```

`thread_ts` is the timestamp of the parent message in Slack. Omit this field to create a channel-level message. When posting to a thread is required, the system must have a way to store or look up the parent message's timestamp.

The Web API returns a JSON response containing an `ok` field. When `ok` is `false`, the response typically includes an `error` field describing the API-level failure. Therefore, checking only HTTP status 200 is not sufficient to conclude delivery succeeded.

### Slack SDK in Java

The Slack Java SDK provides a client for calling the Web API and maps requests/responses to Java types. Example of sending a message with `chat.postMessage`:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackApiSender {
    private final MethodsClient methods;

    public SlackApiSender(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public ChatPostMessageResponse send(
        String channelId,
        String text,
        String threadTs
    ) throws Exception {
        return methods.chatPostMessage(request -> {
            request.channel(channelId).text(text);
            if (threadTs != null && !threadTs.isBlank()) {
                request.threadTs(threadTs);
            }
            return request;
        });
    }
}
```

In production code, never pass the token through parameters controlled by external requests. Load the token from secure application configuration and initialize the client in a Spring-managed bean. After calling the API, inspect both `response.isOk()` and the error code if it fails. Package names or API signatures can change across SDK versions, so verify against the pinned dependency version in your project.

## 4. Organizing Integration in a Spring Application

A maintainable structure usually separates three responsibilities:

1. `NotificationService` decides what content to send and when to send it.
2. `SlackMessageRouter` maps logical recipients to configured channels or webhooks.
3. `SlackSender` performs network communication and translates Slack responses into internal results.

An interface can be defined so business logic does not depend on a specific protocol:

```java
public interface NotificationSender {
    SendResult send(NotificationCommand command);
}

public record SendResult(
    boolean success,
    String externalMessageTs,
    String errorCode,
    String errorMessage
) {}
```

One implementation can use Incoming Webhooks, while another uses the Web API or Slack SDK. The router selects the implementation and target destination based on configuration. In a small system, there may be only one sender; the interface is still useful for isolating network dependencies and simplifying business service tests.

Example Spring configuration for a webhook:

```yaml
app:
  slack:
    webhook-url: ${SLACK_WEBHOOK_URL}
    connect-timeout: 2s
    read-timeout: 5s
```

Never commit real URLs to Git. The environment variable in the example shows how configuration is passed to the application; in production, retrieve secrets from a secret manager or the deployment platform's secret management mechanism. Never write full URLs or bot tokens into logs, exceptions, or error messages.

Example sender using `WebClient`:

```java
import java.time.Duration;
import java.util.Map;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
public class SlackWebhookSender {
    private final WebClient webClient;
    private final String webhookUrl;

    public SlackWebhookSender(WebClient.Builder builder, String webhookUrl) {
        this.webClient = builder.build();
        this.webhookUrl = webhookUrl;
    }

    public String send(String text) {
        return webClient.post()
            .uri(webhookUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(Map.of("text", text))
            .retrieve()
            .bodyToMono(String.class)
            .block(Duration.ofSeconds(5));
    }
}
```

This is a simplified example to illustrate the request. In production implementations, configure connect/read timeouts on the HTTP client, handle status codes explicitly, limit payload size, and avoid calling `block()` on a reactive application's event loop. For synchronous Spring MVC applications, use `RestClient` or an appropriate synchronous HTTP client. If using `WebClient` reactively, return `Mono<SendResult>` and compose the pipeline instead of blocking threads.

A configuration bean should validate required environment variables on startup. If a webhook URL or token is missing, the application should report an invalid configuration clearly instead of waiting until an event occurs to fail.

## 5. Creating Readable Content with Block Kit

A good notification helps recipients quickly understand three things: what happened, how urgent it is, and what the next step is. For operational alerts, prioritize actionable information: entity ID, environment, timestamp, known cause, and a link to the details page.

Block Kit lets you organize content into blocks such as `header`, `section`, `context`, `divider`, and `actions`. Example of a notification with a header, details, and a button to open the handling page:

```json
{
  "text": "Payment PAY-1042 failed in production",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Payment failed"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "mrkdwn", "text": "*Payment*\nPAY-1042" },
        { "type": "mrkdwn", "text": "*Order*\nORD-8821" },
        { "type": "mrkdwn", "text": "*Environment*\nproduction" },
        { "type": "mrkdwn", "text": "*Severity*\nHigh" }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Payment gateway declined the request. Verify transaction status before retrying."
      }
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": { "type": "plain_text", "text": "Open transaction" },
          "url": "https://app.example.com/payments/PAY-1042"
        }
      ]
    }
  ]
}
```

The top-level `text` field serves as fallback content for notifications and surfaces that do not render full blocks. Keep this text meaningful even when recipients do not see Block Kit blocks. Use `plain_text` for data that does not require formatting; only use `mrkdwn` when Slack formatting is genuinely needed.

Dynamic content must be controlled. Never concatenate user-entered text directly into Slack `mrkdwn` syntax or mention syntax. Normalize length, strip unnecessary control characters, and prevent input data from triggering unintended mentions like `@here` or `@channel`. Only construct user or group mentions from an application-allowed list of IDs. Never include passwords, tokens, sensitive payment data, or confidential content in notifications.

## 6. Routing to Channels and Threads

Routing should be based on business rules and configuration, for example:

| Event Type | Logical Recipient | Recommended Delivery |
|---|---|---|
| Production payment error | `payments-on-call` | Dedicated payments channel |
| Escalated support ticket | `support-on-call` | Support channel or ticket thread |
| Deployment completed | `deployments` | Deployment information channel |
| Low-severity internal job error | `engineering-digest` | Batched into periodic digest |

Store channel IDs in environment-specific configuration, such as `SLACK_CHANNEL_SUPPORT_ON_CALL`. Do not derive channel IDs from channel name strings and do not allow external clients to pass arbitrary destination channels. When supporting multiple workspaces, the routing key must include the workspace or tenant to prevent sending to the wrong place.

Threads help group related updates into the same conversation. When creating a parent message via the Web API, Slack returns `ts`; the application can store that timestamp alongside the business entity ID. Subsequent updates use that timestamp as `thread_ts` to reply in the right thread. Define the lifecycle of the association clearly: which threads are reused, when a new thread is created, and how to handle cases where a timestamp is no longer valid.

With Incoming Webhooks, you can provide `thread_ts` in the payload if the application already knows the parent message's timestamp. However, webhook responses do not provide full message management capabilities like the Web API. If the flow needs to create threads, update or delete messages, inspect history, or dynamically pick channels, the Web API is usually more appropriate.

## 7. Protecting Tokens and Webhook URLs

Webhook URLs and bot tokens are credentials. Follow these principles:

- Store them in a secret manager or the deployment environment's secret vault; grant read access only to services that need to send to Slack.
- Never put secrets in source code, committed configuration files, container images, logs, metric labels, or error messages.
- Separate secrets across development, staging, and production; never share one webhook across all environments.
- Scope bot permissions strictly to required functionality and only invite the bot to relevant channels.
- Maintain a process to revoke and rotate tokens or webhook URLs when exposure is suspected.
- Mask secret values in logs and error-tracking systems; avoid logging full webhook URLs because the secret is embedded in the URL itself.

If someone reports that a webhook URL appeared in logs or a repository, treat it as potentially compromised: revoke or replace the URL, update the secret in deployment environments, and audit the leak source. Removing the string in a new commit does not make secrets remaining in Git history safe.

## 8. Handling Rate Limits, Retries, and Delivery Errors

Sending notifications is a network operation to an external service. It can fail due to connectivity, configuration, permissions, rate limits, or Slack-side errors. Classify errors to choose the appropriate action.

| Scenario | Handling Approach |
|---|---|
| HTTP 429 | Read `Retry-After`, wait at least the requested duration, then retry |
| HTTP 5xx or transient network error | Bounded retry with exponential backoff and jitter |
| Invalid token or missing scope | Mark as configuration/permission error, alert operations; do not retry continuously |
| Channel does not exist or bot is not in channel | Check mapping and access permissions; configuration fix required |
| Invalid payload | Record error and fix data or formatter; do not retry the same payload |
| Timeout after sending request | Outcome uncertain; check duplicate risk before retrying |

The Slack Web API typically responds with HTTP 429 when rate limits are exceeded and supplies a `Retry-After` header. Honor this value rather than retrying immediately. Rate limits can apply per method and workspace, so a centralized worker should coordinate dispatch schedules for the same destination group. Limiting concurrency and using a queue prevents multiple threads from retrying simultaneously and creating extra load.

For transient errors, backoff can grow exponentially—for example, 1 second, 2 seconds, 4 seconds—with random jitter so workers do not retry in sync. Set maximum retry attempts and total wait time limits. When exhausted, move the record to an action-required state or dead-letter queue so operators can inspect it.

Not every timeout means Slack failed to receive the message. Slack may have received the request and created the message while the response was lost on the return path. Blind retries can create duplicate messages. Use `eventId` or a unique notification key to deduplicate on the application side, persist delivery status, and design a clear policy for uncertain outcomes. Internal deduplication reduces duplicates caused by event redelivery; it does not automatically guarantee Slack creates only one message when HTTP outcomes are indeterminate.

A delivery record can store `eventId`, `notificationType`, `recipientKey`, `attemptCount`, `nextAttemptAt`, `status`, `lastErrorCode`, `lastAttemptAt`, and `externalMessageTs`. These fields help answer: which notifications have not been sent, how many attempts were made, what failed, and which Slack message corresponds to it.

## 9. Avoiding Noise for Recipients

Reliability is not only about delivering messages. The system must also send to the right people, at the right time, and at a manageable frequency.

- Send only events with clear next actions; lower-urgency information can go into a digest.
- Group identical errors by keys such as service, environment, and error code; update recurrence counts on an open notification if the architecture supports it.
- Distinguish `info`, `warning`, and `critical` levels using consistent content and routing rules.
- Avoid posting the same alert to multiple channels unless there is an explicit operational reason.
- Apply frequency limits and circuit-breaking/pausing mechanisms when an event source spikes abnormally.
- Include links to where to resolve the issue and specify the owning team so recipients know what to do.

Critical alerts can be sent immediately to the on-call channel. For lower-urgency events, a worker can aggregate multiple records into a periodic digest. Monitor both notifications generated and notifications actually sent to detect cases where the system is silently dropping too many notifications.

## 10. Testing the Entire Journey

Testing should cover both business decisions and HTTP boundaries. You do not need to call live Slack in every test.

**Unit tests for formatter and router:** verify `PaymentFailed` generates the expected title, body, severity, and `recipientKey`; verify each event type maps to the right channel; verify sensitive data and unintended mentions are excluded.

**Unit tests for NotificationService:** use a mock `NotificationSender` to verify the service sends only when policy permits, does not send twice for the same event key within the processing scope, and records failure results.

**HTTP tests for Incoming Webhooks:** use a mock HTTP server or mock `WebClient` to check POST method, content type, JSON body, timeouts, HTTP 429, HTTP 5xx, and error responses. Never use production webhooks in automated tests.

**Tests for Web API/Slack SDK:** mock `MethodsClient` or the adapter layer to check channel ID, `thread_ts`, block contents, and verification of the `ok` field. Include cases where HTTP succeeds but Slack returns `ok: false`.

**Integration tests for retry and outbox:** simulate process crash after outbox persistence, consumer redelivery of the same event, retry after 429, and uncertain-outcome timeouts. Verify final status, attempt counts, and that no unexpected duplicate delivery records are created.

Key scenarios to include in the test suite:

| Scenario | Expected Outcome |
|---|---|
| Payment fails for the first time | Notification created and routed to payments team |
| Same `eventId` received again | No additional send created per deduplication policy |
| Webhook returns 429 | Wait per `Retry-After`, then retry within limits |
| Slack API returns `ok: false` | Record API error despite successful HTTP status |
| Bot lacks access to channel | Log diagnosable error, do not retry infinitely |
| Valid `threadTs` provided | Message posted into the right thread |
| Payload contains user-entered mention strings | Content handled safely per policy, no unintended pings |

When running end-to-end tests against a test workspace, use a dedicated channel, dedicated secrets, and synthetic data. Record internal event IDs alongside Slack timestamps so a notification can be traced from application logs to the target conversation.

## 11. Observability and Operations

A good integration gives operations visibility into delivery health without leaking secrets. Useful metrics include:

- Notifications created, succeeded, and failed by event type.
- Latency from when an event occurred to when Slack accepted the message.
- Retry counts, 429 responses, and records moved to the dead-letter queue.
- Notifications merged, skipped by policy, or deduplicated.
- Age of the oldest unprocessed outbox record.

Logs should contain `eventId`, `notificationType`, `recipientKey`, attempt number, outcome, and normalized error code. Never log tokens, webhook URLs, full authorization headers, or payloads containing sensitive data. When errors occur, log enough context to locate relevant configuration and channels without exposing secrets.

Operational runbooks should answer how to check whether the bot is in a channel, how to update channel mappings, how to rotate secrets, how to replay a failed notification, and how to pause a noisy alert type. Replaying should require a controlled action and preserve the event key to avoid creating unintended duplicates.

## 12. Comprehensive Example: From PaymentFailed to Slack

Suppose the payment system emits `PaymentFailed` after updating transaction state. A worker reads the event and calls `NotificationService`; the formatter builds content containing payment ID, order ID, environment, and action URL. The router maps `payments-on-call` to the configured channel ID. The sender uses the Slack Web API to post a Block Kit message.

If Slack confirms success, the application persists `externalMessageTs` with status `SENT`. When a subsequent update for the same payment occurs, the application can use the stored timestamp as `thread_ts` to add details to the thread. If Slack returns 429, the worker schedules a retry per `Retry-After`. If the bot lacks permissions, the record moves to a configuration-error state so operators can fix channel membership or scopes. If a timeout makes the outcome uncertain, the application applies reconciliation and deduplication rules before deciding whether to retry.

This flow keeps payment code focused solely on emitting business events. The notification layer handles interpreting events, routing, protecting credentials, communicating with Slack, and tracking delivery. When switching from Incoming Webhooks to the Web API, changing channels, or adding Block Kit, most business logic remains unchanged because the integration boundary is clearly defined.
