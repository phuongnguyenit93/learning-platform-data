# Incoming Webhook for Notifications to a Configured Destination

An Incoming Webhook is a simple way for a Java/Spring application to send notifications to a Slack channel selected when configuring the application. The backend sends an HTTP POST containing JSON to the webhook URL; Slack receives it and posts the message to the corresponding channel. This flow is suitable for operational alerts, deployment results, ticket updates, or periodic reports when the system only needs to broadcast information.

In the `SUPPORT_NOTIFICATION_SLACK` module, Incoming Webhook is one notification delivery option alongside the Slack Web API, Slack SDK, and Block Kit. The key point when choosing a webhook is that the destination is tied to the webhook configuration. If the business logic needs to select channels dynamically, manage messages after sending, or control multiple Slack operations, consider the Web API. This lesson focuses on how to set up, integrate, route, and operate a webhook with a fixed destination.

## 1. How Does an Incoming Webhook Work?

An Incoming Webhook is a secret URL issued by Slack for a Slack app after the app is configured and an administrator or user authorizes the notification destination channel. Your application sends an HTTP POST with `Content-Type: application/json` and a payload containing the message content. Slack posts the message to the channel associated with that webhook.

```mermaid
sequenceDiagram
    participant Event as Business Event
    participant App as Spring Boot
    participant Hook as Incoming Webhook URL
    participant Slack as Slack channel
    Event->>App: Trigger alert or update
    App->>App: Build content and select target configuration
    App->>Hook: HTTP POST with JSON payload
    Hook->>Slack: Post message to linked channel
    Slack-->>App: HTTP response (success or error)
```

The webhook URL acts as a credential: anyone with the URL can use it to send messages with the permissions attached to the webhook. Therefore, the URL must be protected like a token or password. Do not put the URL in source code, public documentation, logs, error messages, or widely shared screenshots.

Incoming Webhooks usually do not require the backend to manage a bot token for each send call. Slack handles posting the message based on the issued webhook. This reduces configuration when sending to a stable channel.

## 2. When Should You Choose an Incoming Webhook?

A webhook is suitable when:

- Each notification type has a preconfigured target channel, such as `#ops-alerts` or `#deployments`.
- The backend primarily sends new messages and does not need to read channel contents.
- The application does not need to update or delete sent messages.
- You want to implement a simple HTTP delivery flow with minimal dependency on other Slack API methods.

For example, a payment service can send transaction failure alerts to an operations channel. A CI/CD pipeline can send deployment results to a release channel. A support system can send new ticket notifications to the responsible team's channel.

A webhook is not the best choice if the backend needs to select a channel depending on each request's data, create a message and later update it, delete messages, retrieve history, or manage multiple Slack actions. The Web API with a bot token is better suited for those needs.

| Need | Suitable Choice |
|---|---|
| Send alerts to a configured channel | Incoming Webhook |
| Each environment has its own notification channel | One configured webhook per required destination |
| Select channel by tenant or incident type at send time | Slack Web API |
| Send replies to a thread when `thread_ts` is already available | Incoming Webhook can accept `thread_ts`; Web API is suitable if broader message management is needed |
| Update or delete sent messages | Slack Web API |
| Receive questions, commands, or actions from users | Events API or Interactivity, combined with Web API when a response is needed |

A notification with Block Kit can still be a one-way notification. If a message has a button that only opens a URL, the backend does not need to handle a callback for that button. If a button has an `action_id` and must trigger business logic, Interactivity must be enabled and a separate endpoint must be built to receive the payload.

## 3. Creating and Configuring a Webhook in Slack

The configuration process typically consists of the following steps:

1. Open the Slack app configuration for the target workspace or create a new app according to workspace policy.
2. Enable the **Incoming Webhooks** feature in the app configuration.
3. Choose the action to add a webhook to the workspace and authorize the channel that will receive notifications.
4. Slack issues a webhook URL. Copy the URL into the secrets store of the deployment environment.
5. Repeat the configuration if additional webhooks are needed for other channels or workspaces.
6. Send a test message to a test channel to confirm permissions and content.

Each webhook is bound to the channel selected during authorization. Do not rely on adding a `channel` field manually in the JSON payload to change the destination. When you need to send to multiple channels, manage multiple corresponding webhook URLs and select the appropriate configuration in the backend. For private channels, ensure the app has been granted permissions and added to the channel according to workspace policy.

It is best to separate webhooks by environment, such as development, staging, and production. Staging configurations should not point to production alert channels. If a URL is exposed, revoke or regenerate the webhook from the Slack app configuration, then update the secret in the environments that use it.

## 4. Storing the URL Safely in Spring Configuration

Do not write the real URL into an `application.yml` file committed to Git. You can declare an environment variable and let Spring read the value at startup:

```yaml
integrations:
  slack:
    webhook-url: ${SLACK_WEBHOOK_URL}
```

In the deployment environment, set `SLACK_WEBHOOK_URL` using a secret manager or a protected environment variable mechanism. Do not print this value in logs when the application starts. If an application sends to multiple channels, create separate configurations such as `SLACK_WEBHOOK_OPS` and `SLACK_WEBHOOK_RELEASE`, then map business destination names to the corresponding configurations.

Example routing structure:

```text
Event DEPLOYMENT_COMPLETED  -> webhook release
Event PAYMENT_FAILURE       -> webhook ops
Event TICKET_CREATED        -> webhook support
```

The names `ops`, `release`, and `support` are internal configuration keys. Do not allow external requests to pass an arbitrary webhook URL directly; doing so could turn the notification endpoint into an uncontrolled HTTP dispatch point. Map validated event types to an allowed destination instead.

## 5. Sending Messages with Spring WebClient

For a Spring WebFlux application or a Spring application that has added the WebFlux dependency to use `WebClient`, the send operation can be encapsulated in a dedicated service. This service receives business content, builds the JSON payload, and sends it to the configured URL.

```java
import java.net.URI;
import java.time.Duration;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Mono;

@Service
public class SlackIncomingWebhookSender {
    private final WebClient webClient;
    private final URI webhookUri;

    public SlackIncomingWebhookSender(
            WebClient.Builder builder,
            @Value("${integrations.slack.webhook-url}") String webhookUrl) {
        this.webClient = builder.build();
        this.webhookUri = URI.create(webhookUrl);
    }

    public Mono<Void> sendText(String message) {
        if (message == null || message.isBlank()) {
            return Mono.error(
                    new IllegalArgumentException("Slack message must not be blank"));
        }

        Map<String, String> payload = Map.of("text", message);

        return webClient.post()
                .uri(webhookUri)
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(payload)
                .retrieve()
                .bodyToMono(String.class)
                .defaultIfEmpty("")
                .flatMap(body -> "ok".equalsIgnoreCase(body.trim())
                        ? Mono.empty()
                        : Mono.error(new IllegalStateException(
                                "Slack Incoming Webhook returned an unexpected response")))
                .timeout(Duration.ofSeconds(5));
    }
}
```

Slack typically returns HTTP 200 with the text body `ok` when the webhook accepts the message successfully. WebClient's `retrieve()` raises an error on non-successful HTTP statuses; the body check also catches successful responses that do not have the expected content. The timeout here limits how long to wait for the call. A timeout does not prove Slack did not receive the message: the request may have reached Slack while the response was lost.

This code assumes the project already has `spring-boot-starter-webflux` and a Spring-managed `WebClient.Builder`. In a Spring MVC application, you can still use WebClient by adding the corresponding dependency; if you want a synchronous API, you can implement a similar service using `RestClient` from a compatible Spring Framework version. Do not call `.block()` inside a reactive flow handling a request; let the caller compose and subscribe according to the application architecture.

In production, errors should be classified at the calling service layer, logging the event ID and error type, while strictly never logging the webhook URL or the full request containing sensitive data. Connection and response timeouts should also be configured on the HTTP client according to the system's real-world timings.

## 6. Text Payloads and Block Kit

A minimal payload can consist solely of the `text` field:

```json
{
  "text": "Deployment of billing-api to staging has completed."
}
```

When more structured information needs to be presented, the webhook can send Block Kit in the `blocks` field. Provide a top-level `text` as fallback content so the notification remains understandable in contexts where blocks are not fully rendered and to support screen readers.

```json
{
  "text": "Deployment of billing-api to staging succeeded. Version 2.4.1.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Deployment Succeeded"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "mrkdwn", "text": "*Service*\nbilling-api" },
        { "type": "mrkdwn", "text": "*Environment*\nstaging" },
        { "type": "mrkdwn", "text": "*Version*\n2.4.1" },
        { "type": "mrkdwn", "text": "*Result*\nSucceeded" }
      ]
    }
  ]
}
```

When building Block Kit from dynamic data, you must validate and limit content length, sanitize input values, and avoid injecting untrusted data into message formatting in a way that breaks structure. The payload must conform to Slack's Block Kit schema. If a single block is invalid, Slack may reject the entire request; therefore, test formatters before deploying to production.

Include only the information needed for the recipient to take action. For example, a payment alert should contain an internal reference ID permitted for sharing, the environment, severity, and a link to the management system. Do not put access tokens, authentication credentials, card data, or unnecessary personal data into Slack.

## 7. Sending Messages to a Thread

An Incoming Webhook can send a message into a thread if the payload includes the `thread_ts` field containing the parent message's timestamp. For example:

```json
{
  "text": "Issue mitigated and monitoring for an additional 15 minutes.",
  "thread_ts": "1700000000.000100"
}
```

The `thread_ts` value must be a valid timestamp of a parent message in a channel that the webhook can post to. However, a successful Incoming Webhook response only confirms with `ok`; it does not return the full `channel` and `ts` of the new message like `chat.postMessage` does. If the workflow needs to store the timestamp to create subsequent threads, obtain the parent information from a received event or use the Web API to create and manage messages. Do not fabricate timestamps from the current time.

Threads help group updates belonging to the same incident or deployment, reducing scattered messages in the channel. Use threads only when there is a clear parent message and recipients can find the initial context.

## 8. Routing Multiple Notification Types

One webhook URL is bound to one configured destination. When the system needs to send multiple types of notifications, create a small routing layer instead of scattering URLs across business services.

```java
public enum SlackDestination {
    OPS,
    RELEASE,
    SUPPORT
}
```

The routing service can map an enum or event type to the corresponding sender. Each sender holds a separate webhook URL retrieved from secret configuration. Business flows only pass a valid destination, never a URL. This approach makes it easy to review where an event type will appear and reduces the risk of sending alerts to the wrong channel.

For multi-tenant systems, avoid using a single global configuration variable if each tenant has its own channel. Store the mapping from tenant to an administered destination identifier, enforce permissions on changing the mapping, and protect the corresponding credentials. If the number of channels changes frequently or requires flexible routing based on runtime data, the Web API may be easier to manage than many webhook URLs.

## 9. Handling Rate Limits, Retries, and Delivery Errors

Slack may rate-limit incoming messages. The sender design needs traffic throttling, especially when many events occur simultaneously after an outage. When receiving HTTP 429, read `Retry-After` if provided by the response and only resend after that wait period. Do not retry continuously in a tight loop.

| Situation | Handling |
|---|---|
| HTTP 200 and body `ok` | Mark the send request as accepted by Slack |
| HTTP 429 | Respect `Retry-After`, enqueue the message for redelivery |
| HTTP 400 or rejected payload | Check JSON, required fields, and Block Kit; fix data before resending |
| HTTP 403 or 404 | Verify webhook validity, app/workspace, and channel access permissions; do not retry indefinitely |
| HTTP 5xx or transient network error | Bounded retry with exponential backoff and jitter |
| Timeout after sending | Treat outcome as uncertain; avoid blind retries because Slack may have already posted the message |

Incoming Webhooks do not provide an idempotency key for Slack to automatically deduplicate repeated sends. If a timeout occurs after Slack has received the message, a retry can create a second message. To reduce duplication, attach an internal event ID to the delivery record, prevent duplicate enqueues in the system, and limit the number of attempts. For critical alerts, store the delivery status and uncertain outcomes so they can be reconciled or handled manually.

For high throughput, push send requests into a queue or transactional outbox to decouple business transactions from Slack calls. Workers send at a configured rate, respect `Retry-After`, apply backoff, and move persistently failing messages to a dead-letter queue. You can aggregate similar updates or group updates for the same incident into a thread to reduce noise.

Not every error can be solved by retrying. An invalid or revoked URL, lost app permissions, an invalid channel, and a malformed payload are errors that require fixing configuration or data. Retrying these errors only increases load and obscures the root cause.

## 10. Testing the Sender Without Posting to a Real Channel

Separate the formatter, destination selector, and HTTP sender so they can be tested independently. For the sender, use a mock HTTP server such as MockWebServer or WireMock to verify requests without needing a real Slack workspace.

Cases to include:

- Text delivery: verify HTTP method is POST, `Content-Type` is JSON, and payload contains the exact `text`.
- Block Kit delivery: verify `blocks` has a valid structure and includes fallback `text` content.
- Thread delivery: verify `thread_ts` taken from the parent message is passed intact.
- Success: HTTP 200 response with body `ok` is treated as accepted.
- Slack-side errors: verify handling of 400, 403, 404, 429, and 5xx.
- Timeouts and network errors: verify uncertain delivery status, retry limits, and error record creation.
- Log security: confirm the webhook URL does not appear in logs or application-generated exception messages.
- Routing: verify each event type maps to the right sender and arbitrary URLs are not accepted from requests.

Final integration testing should use a dedicated test workspace and channel. Send a message with an easily recognizable test code, confirm it appears in the right channel, and inspect logs and metrics. Do not run continuous automated tests against production channels because test messages themselves can create noise for on-call responders.

## 11. Monitoring and Operations

Write structured logs with the event ID, notification type, internal destination identifier, attempt count, send timestamp, and error category. You may log the channel ID if security policy permits. Strictly never log webhook URLs, secrets, or payloads containing sensitive data.

Track metrics such as messages accepted by Slack, errors by HTTP category, retry counts, delivery latency, queue depth, and messages moved to the dead-letter queue. Alert when a webhook consistently fails or when the queue grows abnormally. An `ok` response only confirms Slack accepted the request to post the message; it does not prove recipients read or acted upon the notification.

When rotating a webhook, update the secret in the deployment environment, verify the new sender can post to the intended channel, and then revoke the old URL. Have a procedure ready for exposed credentials and restrict secret access strictly to the services that need to send notifications.

## 12. Pre-Use Checklist

- [ ] Incoming Webhook is enabled in the Slack app and authorized for the correct channel.
- [ ] Every webhook URL is managed as a secret, never stored in Git or logs.
- [ ] Configurations are separated by environment and destination.
- [ ] Backend maps event types to allowed destinations and does not accept arbitrary URLs from requests.
- [ ] Payload includes an appropriate `text`; Block Kit is validated before sending.
- [ ] `thread_ts` is used only when a valid parent message timestamp is available.
- [ ] Timeouts, traffic throttling, 429 handling, and bounded retries are implemented.
- [ ] Timeouts are treated as uncertain outcomes to limit duplicate messages.
- [ ] Logging and metrics are in place without exposing URLs or sensitive data.
- [ ] Success, error, timeout, and routing scenarios have been tested in a test workspace.

Incoming Webhook is a lightweight choice for one-way notification flows with stable destinations. By configuring URLs as secrets, routing with internal keys, controlling throughput, and handling uncertain delivery outcomes, a Java/Spring application can broadcast alerts to Slack in a manageable way. When requirements expand to dynamic routing or message management, migrate the corresponding delivery logic to the Slack Web API.
