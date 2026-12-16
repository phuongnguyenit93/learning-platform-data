# Creating Text and Block Kit Payloads for Webhooks

An Incoming Webhook accepts an HTTP POST containing a JSON payload. A simple payload may contain only the `text` field; when clearer alert presentation is needed, the application can also send a `blocks` array structured according to Block Kit. In Java/Spring applications, payloads should be constructed from normalized business data, preserve intelligible fallback text, and validate dynamic inputs before sending.

Incoming Webhooks are suitable for one-way delivery flows to the channel bound to the webhook. The application is responsible for building the content and sending the request; webhooks do not offer the full message-management capabilities of the Slack Web API. Therefore, payload design must ensure that the content displayed immediately upon delivery gives recipients what they need to read without requiring extra actions.

```mermaid
flowchart TD
    A[Business event] --> B[Notification formatter]
    B --> C[Normalize dynamic data]
    C --> D[Create fallback text]
    C --> E[Create Block Kit blocks]
    D --> F[JSON payload]
    E --> F
    F --> G[HTTP POST webhook URL]
    G --> H[Configured Slack channel]
    H --> I[Display message]
    G --> J[HTTP status and response]
```

## 1. Incoming Webhook Payload Structure

Payloads are sent as JSON. The `text` field holds the text content of the message. The `blocks` field is an array of Block Kit blocks for creating structured layouts. You can send `text` alone for brief notifications or combine `text` and `blocks` for alerts that need visual hierarchy.

Minimal payload example:

```json
{
  "text": "Tác vụ đồng bộ khách hàng đã hoàn tất."
}
```

Slack displays the `text` content in the channel configured for the webhook. For operational notifications, phrasing should clearly state the event and involved entity. A message like "An error occurred" lacks context; "Customer sync job failed in production" helps recipients understand the issue quickly.

When using Block Kit, a payload may look like this:

```json
{
  "text": "Thanh toán PAY-1042 thất bại trong production. Mức độ: High. Mở trang giao dịch để kiểm tra.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Thanh toán thất bại"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "plain_text", "text": "Payment\nPAY-1042" },
        { "type": "plain_text", "text": "Order\nORD-8821" },
        { "type": "plain_text", "text": "Environment\nproduction" },
        { "type": "plain_text", "text": "Severity\nHigh" }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Cổng thanh toán từ chối yêu cầu. Kiểm tra trạng thái giao dịch trước khi thử lại."
      }
    }
  ]
}
```

The payload-level `text` field is critical fallback content. Write it so recipients still understand the notification when an interface does not fully render blocks. Screen readers may also prioritize reading this `text` field instead of reading every block sequentially; therefore, fallback content should include the event, target entity, and primary severity, rather than a generic sentence like "You have a new notification".

Do not include fields unsupported by Slack in the payload expecting Slack to interpret them automatically. Block and text object structures must follow Block Kit specifications. Build payloads via a dedicated formatter so presentation rules can be tested independently from business logic.

## 2. Writing Concise and Actionable `text` Content

An operational notification should quickly answer: what happened, which entity is affected, which environment is involved, and what recipients need to do next. For actionable alerts, prioritize:

- Event name or status, e.g., `Payment failed` or `Deployment completed`.
- Entity reference ID for lookup, e.g., `PAY-1042` or `INC-2081`.
- Environment or service, e.g., `production` and `customer-sync`.
- Severity level if the alerting policy uses tiers.
- Next steps or a link to the details page in the application.

Example of better content:

```text
[HIGH] Payment PAY-1042 failed in production. Check the transaction details before retrying.
```

Do not put full stack traces, request bodies, personal data, or payment details into `text`. Include a reference ID and an internal link to an access-controlled page where on-call engineers can view details. Concise content also makes channels easier to scan and reduces the risk of critical alerts getting buried among long paragraphs.

Do not mark every error as `critical`. If every notification is flagged urgent, recipients will struggle to distinguish incidents needing immediate action from routine status updates. Let severity reflect business policy and routing rules.

## 3. Using Slack's Text Formatting

Slack supports its own formatting syntax inside message content. In Block Kit, text objects can use `plain_text` or `mrkdwn` depending on the purpose.

| Text Object Type | Rendering Behavior | When to Use |
|---|---|---|
| `plain_text` | Displays literal text without interpreting mrkdwn syntax | Transaction IDs, service names, user data, short labels |
| `mrkdwn` | Interprets Slack formatting syntax | Emphasis, links, lists, or controlled mentions |

Example of `mrkdwn`:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Payment:* PAY-1042\n*Environment:* `production`\n*Status:* :warning: Failed"
  }
}
```

Slack `mrkdwn` is not identical to GitHub Markdown. Do not assume all Markdown syntax is supported identically. Check Slack syntax for links, mentions, and formatting if your messages depend on them.

In `mrkdwn`, the characters `&`, `<`, and `>` have special meaning. When inserting untrusted dynamic data into a `mrkdwn` segment, escape them to `&amp;`, `&lt;`, and `&gt;` to prevent data from turning into unintended mentions or links. Data that does not need formatting should be placed in `plain_text` to avoid syntax interpretation.

Do not directly concatenate user-supplied input into `mrkdwn` strings. A string containing mention syntax such as `<!here>` or `<@U...>` can trigger unintended pings. If you need to mention a person or group, generate the syntax only from IDs verified and permitted by application policy.

## 4. Choosing Block Kit Blocks by Purpose

Block Kit helps divide a message into readable sections. Common blocks used in alerts include:

| Block | Purpose | Notes |
|---|---|---|
| `header` | Prominent title | Header text object uses `plain_text` |
| `section` | Main content or data fields | Can use `text`, `fields`, and an appropriate accessory |
| `context` | Brief metadata such as service, environment, or timestamp | Keep content brief and less prominent than the main body |
| `divider` | Separates groups of information | Use when a message has multiple parts |
| `actions` | Group of buttons or interactive elements | Navigation URL buttons; interactive callbacks require separate Slack app setup |

There is no need to use every block in every notification. An alert with just a title, two data fields, and a short description is often easier to read than a long payload packed with decorative sections.

### Header and Section

`header` works well for short titles, such as "Background job failed". Details should go in `section` blocks so recipients can see the entity ID, service, and status.

```json
{
  "type": "header",
  "text": {
    "type": "plain_text",
    "text": "Tác vụ nền thất bại"
  }
}
```

A `section` can use `fields` to arrange label/value pairs:

```json
{
  "type": "section",
  "fields": [
    { "type": "mrkdwn", "text": "*Service*\ncustomer-sync" },
    { "type": "mrkdwn", "text": "*Environment*\nproduction" },
    { "type": "mrkdwn", "text": "*Run ID*\nSYNC-2026-0412" },
    { "type": "mrkdwn", "text": "*Severity*\nHigh" }
  ]
}
```

Each field should be short and self-contained so recipients can compare them easily. Long text or root-cause explanations should be placed in a separate `section` rather than stuffed into fields.

### Context and Divider

`context` fits secondary information such as the alerting system name or occurrence timestamp. `divider` creates visual separation between identification details and remediation instructions.

```json
{
  "type": "context",
  "elements": [
    { "type": "mrkdwn", "text": "support-notification · production" },
    { "type": "mrkdwn", "text": "Occurred at: 2026-12-13 09:45 UTC" }
  ]
}
```

The timestamp in the example only illustrates format. Applications should convert timestamps to a time zone convenient for on-call staff or explicitly state the time zone so recipients do not have to guess.

### Actions and Remediation Links

If you want recipients to open a details page, you can use a button with a `url`. A URL button navigates the browser to the target; it does not automatically trigger a callback to your application.

```json
{
  "type": "actions",
  "elements": [
    {
      "type": "button",
      "text": {
        "type": "plain_text",
        "text": "Mở giao dịch"
      },
      "url": "https://app.example.com/payments/PAY-1042",
      "action_id": "open_payment_details"
    }
  ]
}
```

Construct URLs only from application-controlled routes and validated identifiers. Never place arbitrary user-supplied URLs into buttons. If you need buttons that execute actions inside Slack such as acknowledging or assigning an alert, you must configure Interactivity & Shortcuts in the Slack app and handle interactive payloads at a secured endpoint. An Incoming Webhook by itself only posts messages; it does not provide an endpoint to receive callbacks for button actions.

## 5. Complete Block Kit Payload for an Alert

The following example combines fallback text, a header, info fields, a cause description, context, and a button to open the transaction page:

```json
{
  "text": "[HIGH] Thanh toán PAY-1042 thất bại trong production. Kiểm tra trạng thái giao dịch trước khi thử lại.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Thanh toán thất bại"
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
        "text": "Cổng thanh toán từ chối yêu cầu. Kiểm tra trạng thái giao dịch trước khi gửi lại để tránh xử lý trùng."
      }
    },
    {
      "type": "divider"
    },
    {
      "type": "context",
      "elements": [
        { "type": "mrkdwn", "text": "payment-service · production" }
      ]
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": { "type": "plain_text", "text": "Mở giao dịch" },
          "url": "https://app.example.com/payments/PAY-1042",
          "action_id": "open_payment_details"
        }
      ]
    }
  ]
}
```

In a real system, IDs like `PAY-1042`, `ORD-8821`, and the URL must be generated from validated data. The path in the example uses an illustrative domain; replace it with your approved application domain. Check block count limits and text length limits in the Block Kit documentation before building payloads with large content.

## 6. Building Payloads with Java and Spring

You can use `Map` and `List` to construct JSON payloads when the structure is small. Spring's `RestClient` can serialize maps into JSON via configured message converters.

```java
import java.util.List;
import java.util.Map;

public class PaymentSlackPayloadFactory {
    public Map<String, Object> create(PaymentFailed event) {
        String fallback = "[HIGH] Thanh toán " + event.paymentId()
            + " thất bại trong " + event.environment()
            + ". Kiểm tra giao dịch trước khi thử lại.";

        List<Map<String, Object>> blocks = List.of(
            Map.of(
                "type", "header",
                "text", Map.of(
                    "type", "plain_text",
                    "text", "Thanh toán thất bại"
                )
            ),
            Map.of(
                "type", "section",
                "fields", List.of(
                    Map.of("type", "mrkdwn", "text", "*Payment*\n" + event.paymentId()),
                    Map.of("type", "mrkdwn", "text", "*Order*\n" + event.orderId()),
                    Map.of("type", "mrkdwn", "text", "*Environment*\n" + event.environment()),
                    Map.of("type", "mrkdwn", "text", "*Severity*\nHigh")
                )
            ),
            Map.of(
                "type", "section",
                "text", Map.of(
                    "type", "mrkdwn",
                    "text", "Reason: " + escapeMrkdwn(event.reason())
                )
            )
        );

        return Map.of("text", fallback, "blocks", blocks);
    }

    private String escapeMrkdwn(String value) {
        return value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
```

Escaping order matters: replace `&` first so you do not re-escape the entities just created. If a field is placed inside `plain_text`, `mrkdwn` syntax escaping is unnecessary; however, you should still bound length and strip inappropriate control characters. The factory example only demonstrates how to assemble a payload; in real code, check that `event.reason()` is non-null and apply data-masking policies before sending to Slack.

Event model used in the example:

```java
public record PaymentFailed(
    String paymentId,
    String orderId,
    String environment,
    String reason
) {}
```

For large payloads or multiple notification types, create dedicated DTOs for `Block`, `TextObject`, `SectionBlock`, and `ButtonElement`. Typed DTOs let the compiler assist with refactoring, improve reusability, and reduce field-name typos. Whether using DTOs or maps, the final JSON must conform to the Block Kit schema.

### Sending the Payload to the Webhook URL

The webhook URL is a credential because anyone possessing the URL can post messages to the configured channel. Load the URL from a secret manager or environment configuration, do not commit URLs to Git, and do not write the full URL to logs.

You can bind the URL into a Spring Boot configuration record:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.slack")
public record SlackWebhookProperties(String webhookUrl) {}
```

Register this record with `@EnableConfigurationProperties(SlackWebhookProperties.class)` or your application's configuration-properties scanning mechanism.

Example service using Spring `RestClient`:

```java
import java.net.URI;
import java.util.Map;

import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class SlackWebhookSender {
    private final RestClient restClient;
    private final URI webhookUri;

    public SlackWebhookSender(RestClient.Builder builder, SlackWebhookProperties properties) {
        this.restClient = builder.build();
        this.webhookUri = URI.create(properties.webhookUrl());
    }

    public String send(Map<String, Object> payload) {
        return restClient.post()
            .uri(webhookUri)
            .contentType(MediaType.APPLICATION_JSON)
            .body(payload)
            .retrieve()
            .body(String.class);
    }
}
```

`SlackWebhookProperties` is application configuration holding the URL loaded from a secret, e.g., via `SLACK_WEBHOOK_URL`. In production, configure connect timeout, response timeout, and status code handling on the HTTP client appropriate for your Spring version. `RestClient.retrieve()` throws exceptions by default on HTTP 4xx/5xx; the integration layer must catch and classify errors at the sending boundary while stripping the secret URL from logged error information.

Incoming Webhooks normally return an `ok` body when the request is accepted. Check both HTTP status and body according to the contract in use. Webhooks do not return `channel` and `ts` like `chat.postMessage`; if the application needs to persist the timestamp to reply in a thread, update, or delete the message, choose the Web API or design an appropriate lookup mechanism.

## 7. Separating the Formatter from Business Logic

Do not construct JSON strings or Block Kit structures directly inside an event listener. The listener should invoke a formatter responsible for translating business data into a Slack payload. This allows the same event to be delivered via Incoming Webhook or another adapter without mixing business logic with presentation details.

A simple structure:

```java
public interface SlackPayloadFactory<T> {
    Map<String, Object> create(T event);
}

public class PaymentFailedHandler {
    private final SlackPayloadFactory<PaymentFailed> payloadFactory;
    private final SlackWebhookSender sender;

    public PaymentFailedHandler(
        SlackPayloadFactory<PaymentFailed> payloadFactory,
        SlackWebhookSender sender
    ) {
        this.payloadFactory = payloadFactory;
        this.sender = sender;
    }

    public void handle(PaymentFailed event) {
        Map<String, Object> payload = payloadFactory.create(event);
        sender.send(payload);
    }
}
```

In queued systems, the handler can persist the delivery request first and let a worker perform the HTTP request. In that setup, the formatter should be pure or produce deterministic output for the same event, while the worker manages retries, delivery state, and duplicate prevention. Do not let a retry produce a different payload simply because the formatter reads the current time or mutable data on each invocation.

## 8. Limitations to Understand When Using Incoming Webhooks

An Incoming Webhook is a one-way delivery mechanism to a pre-configured destination. This directly impacts payload design and operational workflows.

| Need | Incoming Webhook | Recommended Approach |
|---|---|---|
| Send text or Block Kit | Yes | POST JSON payload |
| Send to the channel bound to the webhook | Yes | Use the configured webhook URL |
| Dynamically choose a channel per event | Not a general routing mechanism | Use Web API `chat.postMessage` with channel ID |
| Receive the new message's timestamp | Does not return rich metadata like Web API | Use Web API if you need to store `ts` |
| Update or delete a message | Not fully supported via plain webhook | Use Web API with appropriate permissions |
| Handle callbacks from button actions | Not provided by sending via webhook alone | Configure Slack app Interactivity and a handler endpoint |

Do not assume you can change channels by adding a `channel` field to the JSON. The webhook URL is bound to its target configuration when created. If an application needs to send the same alert type to several fixed channels, you can configure multiple webhooks and pick the URL using an allowlisted recipient key. If you need dynamic routing, thread management, or message updates, the Web API is a better fit.

## 9. Validating Payloads and Handling Errors

Payloads must be validated before sending. Common errors include invalid JSON, blocks missing required fields, wrong text object types, invalid URLs, or content exceeding Slack's limits.

Verify the following:

- The payload serializes to valid JSON.
- Fallback `text` is meaningful and contains no secrets.
- Every block has a valid `type` and fields appropriate to that block type.
- `header` uses a valid text object; `section` has at least the required content field.
- `mrkdwn` escapes untrusted dynamic data.
- URLs are constructed from allowed domains and routes.
- There are no unintended mentions or sensitive data.
- Total block count and individual text lengths are within current Block Kit limits.

Incoming Webhooks may return HTTP errors or response bodies explaining the cause. Distinguish payload/configuration errors from transient errors:

| Error Category | Examples | Handling |
|---|---|---|
| Payload | Malformed JSON, invalid block, content exceeds limits | Fix the formatter; do not retry the broken payload |
| URL or destination | Invalid webhook, archived channel, or revoked URL | Check configuration and recreate/update the secret per procedure |
| Permission/policy | Workspace blocks the action or policy forbids it | Escalate to administrators |
| Rate limit | HTTP 429 | Respect `Retry-After` if provided |
| Transient failure | HTTP 5xx, timeout, or network error | Bounded retry with backoff and jitter |

Do not infinitely retry a payload rejected for structural errors. On timeout, Slack may have already received the message even though the response never reached the application; resending can create duplicate messages. Record an unknown status, use an event ID to deduplicate within the system, and apply a reconciliation process before replaying.

## 10. Keeping Notifications Readable and Low-Noise

Block Kit does not automatically make a notification useful. A payload full of blocks, emojis, and buttons can still create noise if it does not help recipients decide an action. Choose a layout matched to the urgency level:

- Immediate-action alerts: clear title, entity ID, environment, short cause, and remediation link.
- Status updates: one sentence of text or a short section.
- Summary reports: group data by service or time window rather than sending one message per small record.
- Repeated events: coalesce by keys such as service, environment, and error code if policy permits.

Do not use `@here` or `@channel` mentions by default. Trigger mentions only when there is a clear policy and the event genuinely requires immediate on-call attention. For lower-urgency data, send periodic digests instead of emitting individual messages.

Avoid putting excessive technical detail into channels. Full stack traces, request/response bodies, or personal data belong in access-controlled logging systems. Slack messages should carry a correlation ID and a link to where details can be looked up.

## 11. Testing the Formatter and Payload

The formatter should be tested as an independent component. You can inspect the map before serialization, or serialize to JSON and verify the structure with Jackson.

**Unit test for text:** verify that the fallback contains the event name, entity ID, environment, and required severity; verify that it contains no tokens or sensitive data.

**Unit test for Block Kit:** verify block order, block types, text objects, and button URLs; verify optional blocks are omitted when optional data is absent.

**Escaping test:** pass a reason containing `&`, `<`, `>`, mention-like strings, or links; verify that the data cannot produce unintended mentions inside `mrkdwn`.

**Payload serialization test:** serialize to valid JSON, deserialize back or assert required fields; verify no null values break `Map.of` or JSON output.

**HTTP test for the sender:** use a mock HTTP server or mock HTTP client to verify POST, content type, body, timeouts, and error responses. Never call a production webhook in unit tests.

**Integration test:** use a dedicated test webhook and test channel to verify messages render properly. Do not send customer information or real production data in test payloads.

Example test scenarios:

| Scenario | Expected Result |
|---|---|
| `text` only | Slack receives a simple text message |
| `text` and `blocks` | Layout renders and fallback content is meaningful |
| Reason contains special characters | Data is escaped inside `mrkdwn` |
| URL not in allowed domain | Formatter rejects or omits the URL button |
| Block missing required field | Test catches it before sending |
| HTTP 429 | Sender waits according to `Retry-After` before retrying |
| Timeout after POST | Status is marked unknown, avoiding blind retries |
| Webhook URL revoked | Configuration error is recorded, no infinite retries |

## 12. End-to-End Example: Failed Sync Job Alert

Suppose the application emits a `CustomerSyncFailed` event containing run ID, environment, service, reason, and a link to the monitoring page. The formatter builds a concise fallback text: `[HIGH] Customer sync failed in production. Run SYNC-2026-0412 needs review.` It then builds Block Kit blocks including a "Customer sync failed" header, fields for run ID, service, and environment, a section describing the escaped reason, and a URL button to open the monitoring page.

A worker retrieves the webhook URL from the secret manager, posts the JSON payload via HTTP POST, and records the result. If Slack returns `ok`, the worker marks the delivery successful. If the payload is rejected, developers fix the formatter and replay by event ID. If HTTP 429 is returned, the worker honors `Retry-After`; if a timeout leaves the outcome unclear, the system marks the state as unknown for reconciliation before resending.

Because the webhook URL is bound to a configured channel, the notification arrives in the webhook's channel. If the on-call team changes channels, operators update the webhook or select a different webhook through a managed recipient key. If requirements grow to demand dynamic channel selection, thread replies, or updating messages after an incident resolves, migrate that flow to the Slack Web API.

A good payload combines meaningful fallback content, blocks tailored for quick scanning, and controlled dynamic data. When the formatter is decoupled and well tested, a Java/Spring system can evolve alert presentation without tangling business logic or flooding channels with hard-to-act-on notifications.
