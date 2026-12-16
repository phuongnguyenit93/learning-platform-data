# Sending via Java HTTP Client or `Slack.send` in the Java Slack SDK

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application can send one-way alerts to Slack using Incoming Webhooks. Slack issues a webhook URL bound to a configured destination; the application sends an HTTP `POST` with a JSON payload to that URL. Requests can be made with Java's built-in HTTP client or using the `Slack.send` method from the Slack Java SDK.

Incoming Webhooks are suitable when destinations are relatively fixed and the application only needs to broadcast notifications. The webhook URL both identifies the destination and acts as the credential for posting. Therefore, manage the URL as a secret, configure timeouts, inspect responses, and control retries. If you need dynamic channel selection, message metadata, or conversation control across multiple APIs, consider the Slack Web API with a bot token.

## Preparing the Incoming Webhook

Before writing code, you need a Slack app and a webhook URL issued for the app:

1. Create or open the team-managed Slack app.
2. Enable the **Incoming Webhooks** feature in the app settings.
3. Install or reinstall the app into the workspace following your organization's approval workflow.
4. Create an Incoming Webhook and select the receiving channel.
5. Store the Slack-issued URL in a secret manager or deployment environment variables.

Each webhook URL is bound to one destination configuration. In modern Slack apps, do not assume that sending a `channel` field in the payload will switch the webhook to another channel. To change the destination, manage another webhook URL issued for that target or use the Web API with a channel ID.

A webhook URL typically takes the form of a Slack-provided HTTPS URL. Never assemble a URL from a team ID, channel ID, or token. Never put the URL in Git, committed configuration files, tickets, logs, exception messages, or telemetry data. Anyone with the URL can post messages to the destination linked to the webhook.

## Basic JSON Payload

The simplest payload contains a `text` field:

```json
{
  "text": "Cảnh báo: dịch vụ payment đang gặp lỗi."
}
```

Slack accepts payloads via HTTP `POST` with `Content-Type: application/json`. You can add `blocks` to lay out content with Block Kit. When using blocks, provide `text` as appropriate fallback content for notifications and surfaces that do not render blocks completely.

Incoming Webhooks support posting into threads if the payload includes `thread_ts` set to the root message's timestamp in the same conversation. The application must obtain that timestamp from a known source, such as an event or a Web API response. The Incoming Webhook response does not return the timestamp of the newly posted message for the application to use as an anchor for subsequent thread replies.

## Sending with Java's Built-in HTTP Client

Since Java 11, you can use `java.net.http.HttpClient`. This gives you control over timeouts, request headers, status codes, and response bodies without adding a separate HTTP library. Use Jackson `ObjectMapper` to serialize payloads; never build JSON via string concatenation because content may contain quotes, newlines, or Unicode characters.

The following example illustrates sending text with Java 11+:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

public final class SlackWebhookSender {
    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;
    private final URI webhookUri;

    public SlackWebhookSender(ObjectMapper objectMapper, URI webhookUri) {
        this.httpClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
        this.objectMapper = objectMapper;
        this.webhookUri = webhookUri;
    }

    public void sendText(String text) throws IOException, InterruptedException {
        String json = objectMapper.writeValueAsString(Map.of("text", text));

        HttpRequest request = HttpRequest.newBuilder(webhookUri)
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json; charset=utf-8")
            .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        boolean accepted = response.statusCode() == 200
            && "ok".equalsIgnoreCase(response.body().trim());

        if (!accepted) {
            // Chỉ ghi status và mã lỗi đã làm sạch; tuyệt đối không ghi webhookUri.
            throw new IllegalStateException(
                "Slack webhook rejected request: HTTP " + response.statusCode()
                    + ", response=" + sanitize(response.body()));
        }
    }

    private String sanitize(String body) {
        return body == null ? "<empty>" : body.replaceAll("[\\r\\n]", " ");
    }
}
```

This example illustrates basic sending. In a production application, use a dedicated exception for webhook failures, limit the length of logged responses, and classify responses into transient vs. configuration errors. If you prefer not to log response bodies at all, log only the status code and a normalized error code. Also verify that `webhookUri` comes from a trusted secret, uses HTTPS only, and cannot be supplied arbitrarily by end users.

To post into a thread, add `thread_ts` to the payload before serialization:

```java
Map<String, Object> payload = Map.of(
    "text", "Cập nhật: bản vá đã được triển khai.",
    "thread_ts", rootMessageTimestamp
);
String json = objectMapper.writeValueAsString(payload);
```

`rootMessageTimestamp` must belong to the exact conversation bound to the webhook. If the timestamp is missing or uncertain, post a new notification or use the Web API to manage threads. Never pass a channel ID into `thread_ts`.

## Sending with `Slack.send` in the Slack Java SDK

The Slack Java SDK provides `Slack.send` to dispatch a `WebhookPayload` to an Incoming Webhook URL. The SDK handles creating and executing the HTTP request so application code does not have to manage serialization and HTTP calls directly for basic cases.

Example sending a text notification:

```java
import com.slack.api.Slack;
import com.slack.api.webhook.WebhookPayload;
import com.slack.api.webhook.WebhookResponse;
import java.io.IOException;

public final class SlackSdkWebhookSender {
    private final String webhookUrl;

    public SlackSdkWebhookSender(String webhookUrl) {
        this.webhookUrl = webhookUrl;
    }

    public void sendText(String text) throws IOException {
        WebhookPayload payload = WebhookPayload.builder()
            .text(text)
            .build();

        WebhookResponse response = Slack.getInstance().send(webhookUrl, payload);
        if (response.getCode() != 200 || !"ok".equalsIgnoreCase(response.getBody().trim())) {
            throw new IllegalStateException(
                "Slack webhook rejected request: HTTP " + response.getCode());
        }
    }
}
```

`Slack.send` is a synchronous call in this example and can throw `IOException` on transport failures. The example also checks both HTTP status and response body so not every response is treated as success. Inspect the API of your installed Slack Java SDK version to confirm payload types, accessors, and timeout configuration. Wrap the call in an application adapter to normalize errors, log correlation IDs, and enforce bounded retries; never place the webhook URL in exceptions or logs.

If the payload uses Block Kit, construct a list of layout blocks with the Slack SDK types and pass them to `WebhookPayload` per your SDK version's API. Keep a fallback `text` so alert content remains understandable when blocks are not fully rendered. You do not need a bot token just to send an Incoming Webhook; the webhook URL is this mechanism's dedicated credential.

## Placing the Webhook URL in Spring Configuration

Do not hardcode URLs in constructors or commit live values into `application.yml`. Declare only the environment variable name or secret reference:

```yaml
notification:
  slack:
    incoming-webhook-url: ${SLACK_INCOMING_WEBHOOK_URL}
```

Spring can bind the configuration via `@ConfigurationProperties`:

```java
import java.net.URI;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "notification.slack")
public record SlackWebhookProperties(URI incomingWebhookUrl) {}
```

Register the properties using `@ConfigurationPropertiesScan` or the corresponding configuration mechanism in your application. Inject `SlackWebhookProperties` into the sender at construction time. In production environments, environment variable values should be supplied by the deployment platform's secret manager; separate webhook URLs across dev, staging, and production.

If there are multiple fixed channels, store one webhook URL per route in the secret store and map internal route names to their respective secrets. Never take URLs from user HTTP payloads or external data and send directly, as doing so can turn the sender into an open relay to arbitrary URLs.

## Handling Responses and Delivery Errors

When a request succeeds, an Incoming Webhook typically returns HTTP `200` with the body `ok`. On failure, Slack may return an HTTP status and an error string describing the cause. Common errors include:

| Response or Error Code | Common Meaning | Recommended Action |
| --- | --- | --- |
| HTTP `200`, body `ok` | Slack accepted the payload | Mark delivery successful |
| `invalid_payload` or `no_text` | Invalid payload or missing appropriate content | Fix schema and validate before sending |
| `invalid_token` or `no_active_hooks` | Webhook URL invalid, revoked, or no longer active | Inspect secret configuration and regenerate/reissue webhook via admin workflow |
| `channel_not_found` | Webhook destination unavailable or link misconfigured | Verify webhook and channel with administrator; do not auto-switch destination |
| `action_prohibited` | Workspace or organization policy blocks the operation | Check policies and workspace admin permissions |
| HTTP `429` | Slack is applying rate limits | Honor `Retry-After` if provided by response and retry with bounds |
| HTTP `5xx` or network error | Transient issue on the network or service side | Retry with backoff and jitter, capping attempts |

Exact error codes can vary by webhook type and workspace state. Record status code, normalized error code, internal route, and correlation ID for diagnostics. Never log raw URLs, tokens, or full payloads if payloads contain sensitive data.

Timeouts must be handled carefully: Slack may have received and posted the message while the response was lost on the return path. Retrying immediately can deliver two identical notifications to the channel. For critical alerts, attach an event ID/correlation ID to business data, persist delivery state, and apply bounded retries; Incoming Webhooks provide no general idempotency mechanism to deduplicate all replays automatically.

## Choosing Retries by Error Type

Do not retry all errors under the same policy:

- Payload or configuration errors like `invalid_payload`, `no_text`, and `invalid_token` require fixing data or secrets before resending.
- HTTP `429` requires waiting according to `Retry-After` if present, then retrying with bounds.
- `5xx` errors and certain network errors can be retried using exponential backoff with jitter.
- Post-send timeouts require weighing duplicate risk; check business state or run a reconciliation process before replaying critical alerts.
- Once attempt limits are exceeded, move the notification to an error queue or dead-letter queue and emit an operational signal.

An example policy might start with at most three retries for transient errors, increasing the wait duration each time with added jitter. These numbers are illustrative only; tune them to your SLA, urgency, and actual rate limits. Never perform infinite synchronous retries on a web application request thread.

## Incoming Webhooks, Block Kit, and Routing Limits

Webhook payloads can carry `text`, `blocks`, and certain Slack-supported message properties. Block Kit makes alerts more structured, such as headers, status, info fields, and buttons to open runbooks. However, buttons only render UI; to receive and handle interactions, the Slack app must enable interactivity and expose an endpoint that processes payloads with signature verification.

A webhook URL is already bound to its receiving channel. If you need to route to multiple channels by tenant, severity, or environment, select the corresponding webhook URL from an administrator-configured route store. If you need to query conversations, send DMs, use dynamic channel IDs, or receive timestamp responses to chain threads, the Web API `chat.postMessage` with a bot token is generally a better fit.

Incoming Webhooks do not return rich message metadata like the Web API. If a workflow must store the timestamp of newly posted messages, look up messages after sending, or chain multiple replies in a thread, consider moving that flow to the Web API. Never assume the `ok` body contains a channel ID or timestamp.

## Testing the Sender

Test serialization and response-handling logic independently of Slack, then run integration tests in a test workspace:

| Test Case | Expected Outcome |
| --- | --- |
| Text with quotes, newlines, and Unicode | Valid JSON, content arrives intact in Slack |
| Block Kit payload with fallback `text` | Slack renders blocks and suitable fallback content |
| HTTP `200` with body `ok` | Sender marks success |
| HTTP `400` with `invalid_payload` | No automatic retry; data error recorded |
| HTTP `429` with `Retry-After` | Sender waits the exact duration before retrying |
| HTTP `5xx` | Bounded retry with backoff |
| Timeout after request was sent | Status marked unknown; blind replay avoided |
| Missing or invalid webhook URL | Configuration error reported without exposing the URL value |
| Route picks webhook from another environment | Test fails before sending to Slack |
| Logs on delivery failure | Contain no webhook URL, token, or sensitive payload |

With an HTTP client, you can mock `HttpClient` or extract a transport interface to test request bodies, headers, timeouts, and response classification. With the SDK, mock the adapter at the application layer and run targeted integration tests to confirm the SDK version, webhook URL, and workspace configuration work properly.

## Implementation Principles

- Load webhook URLs from a secret manager or environment variables; never hardcode or log URLs.
- Use HTTPS with bounded connect and request timeouts.
- Serialize payloads with a JSON library instead of manual string concatenation.
- Check both status code and response body; never treat every HTTP response as success.
- Classify configuration, rate-limit, and transient errors to pick appropriate retry behavior.
- Reduce duplicate risks on timeout using correlation IDs, delivery state, and controlled retries.
- Use administrator-configured routes; never accept arbitrary webhook URLs or target channels from users.
- Switch to the Web API when dynamic routing, response metadata, or advanced conversation operations are needed.

Sending via Java's HTTP client fits when fine-grained control over requests and responses is needed. `Slack.send` fits when you want to leverage the Slack Java SDK for basic webhook operations. Regardless of the choice, Java/Spring applications still must protect webhook URLs, verify delivery results, and enforce bounded error handling so alerts arrive in the right channel without creating noise.
