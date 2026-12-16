# Sending HTTP POST with JSON and Appropriate Content-Type

An Incoming Webhook accepts an HTTP `POST` containing a JSON payload at a URL issued by Slack. To send messages properly, a Java/Spring application needs to use the correct webhook URL, set `Content-Type: application/json`, encode the body as valid UTF-8 JSON, and check Slack's response. A request can reach the right endpoint and still be rejected if the body is malformed or the header declares the wrong media type.

In the `SUPPORT_NOTIFICATION_SLACK` module, Incoming Webhooks are well suited for one-way notification flows to a pre-configured channel. The webhook URL is a secret credential bound to an authorized destination. This article focuses on HTTP request structure, JSON payloads, sending with Spring WebClient, reading responses, and testing so notifications are reliably accepted.

## 1. Structure of a Webhook HTTP Request

A basic request has three components:

1. **Method and URL:** use `POST` to the Incoming Webhook URL issued by Slack.
2. **HTTP headers:** set `Content-Type: application/json` to declare that the body is JSON.
3. **Request body:** contains the JSON payload with message content, typically starting with the `text` field.

Illustrative example:

```http
POST /services/REDACTED/REDACTED/REDACTED HTTP/1.1
Host: hooks.slack.com
Content-Type: application/json

{
  "text": "Dịch vụ billing-api đã triển khai thành công lên staging."
}
```

The path in the example has been replaced with dummy values. In practice, use the exact URL issued by Slack; do not assemble, modify, or store real URLs in documentation or logs. The URL typically contains secret components, so anyone with the URL can send messages to the linked channel.

`Content-Type` describes the format of the request body. For a JSON payload, the appropriate value is `application/json`. The `Accept` header describes the response type the client expects; you can set `Accept: text/plain` since Incoming Webhooks usually return plain text `ok`, but this header does not replace the request's `Content-Type`.

JSON is transmitted as UTF-8. Use a JSON serialization library to handle Vietnamese diacritics, double quotes, backslashes, and newline characters. Do not concatenate strings manually to build JSON because message content may contain characters that require escaping.

## 2. Minimal JSON Payload

The simplest payload uses the `text` field:

```json
{
  "text": "Có 3 giao dịch cần kiểm tra trong môi trường production."
}
```

The `text` field contains the content Slack will display. Notifications should be written concisely, stating the event and information that helps recipients decide the next action. For example:

```json
{
  "text": "[HIGH] payment-service không kết nối được database. Mã sự cố: INC-4821. Xem chi tiết tại https://monitor.example.invalid/incidents/INC-4821"
}
```

The URL in the example belongs to an illustrative domain. In a real application, only send links that recipients are authorized to access. Do not place tokens, passwords, payment data, or sensitive content into messages.

When building payloads in Java, you can use a `Map` or DTO and let Jackson serialize it:

```java
Map<String, Object> payload = Map.of(
        "text", "Dịch vụ billing-api đã triển khai thành công."
);
```

When `payload` is passed into `WebClient.bodyValue`, Spring uses an appropriate HTTP message codec to serialize the object to JSON, provided the application has a JSON codec such as Jackson. This approach handles escaping properly and prevents errors when messages contain Vietnamese diacritics or special characters.

## 3. Content-Type and Encoding

`Content-Type` must match the actual format of the body. If the body is JSON, send `application/json`. If you send a plain text string while declaring JSON, Slack will attempt to parse that string as JSON and may return a payload error. Conversely, if the body is JSON but the header declares another type, the server or proxy may misinterpret it.

| Request Body | Appropriate Content-Type | Notes |
|---|---|---|
| Serialized JSON object | `application/json` | Standard choice for Incoming Webhooks |
| Manually built JSON string | `application/json` | String must be complete JSON with valid quotes and escaping |
| Plain text | `text/plain` | Do not use instead of an Incoming Webhook JSON payload |
| Multipart form | `multipart/form-data` | Not a normal request format for Incoming Webhooks |

Example of an invalid body:

```text
text=Deploy completed
```

This is form-encoded content, not a JSON object. When using JSON, the body must look like:

```json
{
  "text": "Deploy completed"
}
```

### Vietnamese Characters and Special Characters

When sending Vietnamese notifications, the body must be UTF-8 encoded so Slack displays it accurately. With Jackson and Spring WebClient, let the library handle object serialization rather than converting strings using the machine's default charset.

Example of a message containing double quotes, newlines, and Vietnamese diacritics:

```java
String message = "Cảnh báo: \"dịch vụ thanh toán\" bị lỗi.\n" +
        "Nhóm trực kiểm tra cấu hình kết nối.";

Map<String, Object> payload = Map.of("text", message);
```

The serializer will escape double quotes and newline characters according to JSON syntax. Do not manually replace newlines with the literal character sequence `\\n` if the goal is an actual line break in the message; let the serializer convert the newline character into a JSON escape sequence.

## 4. Sending JSON with Spring WebClient

`WebClient` is the HTTP client of Spring WebFlux and can be used in both reactive applications and Spring MVC applications if the appropriate dependency is included. The following example accepts a `Map`, sets JSON Content-Type, sends a POST, and checks both HTTP status and response body.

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
public class SlackWebhookClient {
    private final WebClient webClient;
    private final URI webhookUri;

    public SlackWebhookClient(
            WebClient.Builder builder,
            @Value("${integrations.slack.webhook-url}") String webhookUrl) {
        this.webClient = builder.build();
        this.webhookUri = URI.create(webhookUrl);
    }

    public Mono<Void> send(String message) {
        if (message == null || message.isBlank()) {
            return Mono.error(
                    new IllegalArgumentException("Message must not be blank"));
        }

        Map<String, Object> payload = Map.of("text", message);

        return webClient.post()
                .uri(webhookUri)
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.TEXT_PLAIN)
                .bodyValue(payload)
                .exchangeToMono(response -> response.bodyToMono(String.class)
                        .defaultIfEmpty("")
                        .flatMap(body -> {
                            boolean accepted = response.statusCode().is2xxSuccessful()
                                    && "ok".equals(body.trim());
                            if (accepted) {
                                return Mono.empty();
                            }
                            return Mono.error(new SlackWebhookException(
                                    response.statusCode().value(),
                                    sanitizeSlackResponse(body)));
                        }))
                .timeout(Duration.ofSeconds(5));
    }

    private String sanitizeSlackResponse(String body) {
        if (body == null || body.isBlank()) {
            return "empty response";
        }
        return body.trim().substring(0, Math.min(body.trim().length(), 200));
    }
}
```

`SlackWebhookException` is an internal exception to define in the application. The `sanitizeSlackResponse` method merely illustrates how to bound the response retained for diagnostics; if logging responses, filter data according to security policy. Never include `webhookUri` in exception messages or logs.

Key points in the example:

- `.post()` creates an HTTP POST.
- `.uri(webhookUri)` uses the webhook URL loaded from secret configuration.
- `.contentType(MediaType.APPLICATION_JSON)` sets the `Content-Type` request header to match the JSON body.
- `.accept(MediaType.TEXT_PLAIN)` indicates the expected response media type; this header is optional.
- `.bodyValue(payload)` converts the object to JSON via Spring's codec.
- `.exchangeToMono(...)` lets you inspect the HTTP status and body content in the same processing branch.
- `.timeout(...)` bounds the wait time; a timeout does not prove Slack did not receive the request.

If using `retrieve()` instead of `exchangeToMono`, configure `onStatus` to map HTTP errors to appropriate exceptions. Do not simply call `bodyToMono(String.class)` and ignore the response; doing so could cause the application to record success even when Slack returns an error body on a response whose HTTP status alone is insufficient to express it.

## 5. Configuring the Webhook URL in Spring

Do not write real webhook URLs into `application.yml` committed to Git. Declare only the environment variable name:

```yaml
integrations:
  slack:
    webhook-url: ${SLACK_WEBHOOK_URL}
```

In deployed environments, `SLACK_WEBHOOK_URL` must be provided from a secret manager or the platform's secret store. If there are multiple destinations, declare separate secrets and map notification types to an approved internal configuration.

For example:

```text
PAYMENT_FAILURE       -> SLACK_WEBHOOK_OPS
DEPLOYMENT_COMPLETED -> SLACK_WEBHOOK_RELEASE
TICKET_CREATED       -> SLACK_WEBHOOK_SUPPORT
```

Do not accept arbitrary webhook URLs from query parameters, request bodies, or user-supplied input. The backend should select only among pre-configured, controlled destinations. This avoids turning the sender into an endpoint capable of making HTTP requests to arbitrary addresses and reduces the risk of posting to the wrong channel.

At application startup, you can validate that the URL configuration is present and has valid URI syntax, without printing its value. If a secret is missing, report the configuration error using the variable name such as `SLACK_WEBHOOK_URL`; do not include the secret value in error messages.

## 6. Sending Block Kit in the JSON Body

Incoming Webhooks also accept payloads with a `blocks` field to lay out messages using Block Kit. For example:

```json
{
  "text": "Triển khai billing-api lên staging thành công, phiên bản 2.4.1.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Triển khai thành công"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "mrkdwn", "text": "*Dịch vụ*\nbilling-api" },
        { "type": "mrkdwn", "text": "*Môi trường*\nstaging" },
        { "type": "mrkdwn", "text": "*Phiên bản*\n2.4.1" },
        { "type": "mrkdwn", "text": "*Kết quả*\nThành công" }
      ]
    }
  ]
}
```

For messages using blocks, include a top-level `text` as fallback content and to support screen readers. Validate payloads against the Block Kit schema before sending; an invalid block type or missing required field may cause Slack to reject the request.

When constructing JSON from dynamic data, use objects/DTOs and serialize them. Do not build JSON via string concatenation, especially with content coming from tickets, usernames, or error logs. Normalize and bound data length before placing it into blocks.

## 7. Sending Messages to a Thread

If you have the parent message's timestamp, the payload can include `thread_ts` to post the message inside a thread:

```json
{
  "text": "Đã khôi phục kết nối database và đang theo dõi thêm.",
  "thread_ts": "1700000000.000100"
}
```

`thread_ts` must be a valid timestamp of a root message in the channel bound to the webhook. Do not synthesize a timestamp from the current time. Incoming Webhooks typically return only `ok` on success, rather than returning the `ts` and `channel` of the newly posted message like `chat.postMessage`. If a workflow needs the timestamp of the newly posted message for ongoing thread management, the Web API is a better fit.

## 8. Reading and Handling Slack's Response

When a request is accepted, an Incoming Webhook typically returns HTTP `200 OK` with a plain text body of `ok`. The application should check both status and body to distinguish Slack accepting the request from error responses.

| Result | Meaning | Handling |
|---|---|---|
| HTTP 200, body `ok` | Slack accepted the message-posting request | Record that delivery was accepted by Slack |
| HTTP 400 | Invalid payload or request | Check JSON, Content-Type, and Block Kit schema; fix before resending |
| HTTP 403 | Workspace or policy may be blocking the action | Check app status and granted permissions |
| HTTP 404 | Webhook URL may be wrong, inactive, or nonexistent | Check secret, workspace, and webhook status |
| HTTP 429 | Rate limit exceeded | Read `Retry-After` if present and reschedule delivery |
| HTTP 5xx | Temporary service-side error | Bounded retry with backoff and jitter |
| Timeout or connection loss | Uncertain whether Slack accepted the request | Record unknown status; avoid blind retries that cause duplicate messages |

Specific status codes and error messages depend on Slack's actual response. Retain sanitized error codes for diagnostics, but do not log webhook URLs or sensitive payloads. An `ok` response only confirms Slack accepted the request; it does not prove recipients read the message.

### Distinguishing Request Errors from Business/Integration Errors

- If Slack reports a payload error, verify whether the JSON parses, `text` is valid, and blocks match the schema.
- If the URL is invalid or the webhook was revoked, update the credential through the Slack administration workflow.
- If rate-limited, throttle traffic and respect the wait duration; swapping URLs is not a fix for rate limits.
- On timeout, do not conclude that the message definitely failed. Slack may have posted the message before the response was lost.

Do not retry all errors under the same policy. Configuration and payload errors require fixing the root cause; only transient errors are appropriate for automatic retries.

## 9. Testing HTTP Requests

Separate payload construction from HTTP delivery so they can be tested independently. Use MockWebServer, WireMock, or an equivalent mock HTTP server to verify requests without sending messages to real Slack.

Points to verify:

1. The HTTP method is `POST` and the request targets the configured test environment URL.
2. The `Content-Type` header is `application/json`.
3. The body parses as a JSON object and contains the expected `text` or `blocks` fields.
4. Vietnamese content, double quotes, backslashes, and newlines are serialized accurately.
5. `thread_ts` is passed accurately when posting to a thread.
6. HTTP 200 with body `ok` is treated as success.
7. HTTP 400, 403, 404, 429, 5xx, and unexpected bodies are handled according to their error categories.
8. Timeouts do not automatically trigger infinite retries or duplicate messages.
9. The webhook URL does not appear in logs, exceptions, or test reports.

An example JUnit test for formatter logic can verify the object before sending:

```java
@Test
void createsJsonPayloadWithVietnameseText() {
    String message = "Cảnh báo: dịch vụ đã khôi phục.\nNhóm trực đã nhận việc.";

    Map<String, Object> payload = Map.of("text", message);

    assertEquals(message, payload.get("text"));
}
```

This is only a unit test on input data. HTTP testing with a mock server is still required to confirm Spring actually sends the right headers and JSON body. Final integration testing should use a dedicated test workspace and channel, with messages carrying a test identifier for easy recognition.

## 10. Security and Operations

- Store the webhook URL in a secret manager or protected environment variable; do not commit it to Git.
- Do not write URLs, full request targets, tokens, or sensitive payloads to logs. Disable wire logging containing headers/bodies in production.
- Use HTTPS to Slack; do not disable TLS certificate verification to work around connection errors.
- Allow only defined internal event types to choose destinations; do not accept URLs from untrusted input.
- Set reasonable connection and response timeouts. When a timeout occurs after a POST, treat the outcome as unknown.
- Throttle requests per channel and notification type. When encountering 429, read `Retry-After` and schedule delivery in a queue.
- Use bounded retries, exponential backoff, and jitter for transient errors; do not retry malformed payloads or revoked URLs.
- Log event ID, internal destination, send timestamp, HTTP status, and sanitized error category.
- Monitor success rate, error counts by status, latency, retry counts, and queue depth.

If many notifications need to be sent at once, place jobs into a queue or transactional outbox. Workers can enforce rate limits, coalesce duplicate alerts, and move persistently failing messages to a dead-letter queue. This prevents an incident wave from flooding a channel with hundreds of messages.

## 11. Pre-Production Checklist

- [ ] Requests use HTTP `POST` to a valid Incoming Webhook URL.
- [ ] The `Content-Type` header is `application/json`.
- [ ] The body is valid JSON serialized by an appropriate library.
- [ ] Vietnamese content is sent as UTF-8 and renders properly.
- [ ] Payloads have a suitable `text`; Block Kit conforms to Slack's schema.
- [ ] `thread_ts` is used only with a valid parent message timestamp.
- [ ] The application checks both HTTP status and the `ok` response body.
- [ ] Errors are classified across payload, permission, invalid webhook, rate limit, and transient failures.
- [ ] Timeouts are handled as unknown outcomes to avoid duplicate deliveries.
- [ ] Webhook URLs and sensitive payloads do not appear in logs.
- [ ] Headers, body, encoding, responses, and retries have been tested using a mock server or test workspace.

Sending Incoming Webhooks properly starts with an HTTP POST carrying a valid JSON body and a matching `Content-Type`. By letting Spring handle object serialization, verifying the response, protecting the secret URL, and handling each error category distinctly, a Java/Spring application can deliver Slack notifications reliably while reducing the risk of malformed requests or channel noise during incidents.
