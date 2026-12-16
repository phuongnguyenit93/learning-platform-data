# Creating Notification Templates from Business Data

In a Java/Spring application, Slack notifications should be generated from normalized business data rather than concatenating strings inline in controllers or event sources. A good template turns data such as order ID, payment status, amount, timestamp, and owner into a readable, consistent, and testable message.

For a Slack notification system, the appropriate flow is: receive a business event, map it to a notification model, select a template by event type and locale, render the content, and convert the result into a Web API or Block Kit payload. This organization makes it possible to change presentation without modifying payment, support, or operational logic.

## 1. Separating Business Data from Slack Content

Suppose a payment system emits a failed-transaction event. The event may contain a transaction ID, internal customer ID, amount, currency, timestamp, and error code. The payment service should not construct Slack JSON or know channel names.

Instead, separate into layers:

- **Business event:** raw data describing what happened.
- **Notification model:** selected, normalized data suited for recipients.
- **Template:** defines content, field ordering, labels, and formatting.
- **Renderer:** substitutes data into the template and produces text/blocks.
- **Slack adapter:** maps the content into `ChatPostMessageRequest`, selects the routed destination, and sends.

~~~mermaid
flowchart LR
    A["Business event"] --> B["Notification mapper"]
    B --> C["Notification model"]
    C --> D["Template resolver"]
    D --> E["Template renderer"]
    E --> F["Text + Block Kit"]
    F --> G["Slack adapter"]
    G --> H["Slack Web API"]
~~~

For example, the payment service only emits `PaymentFailedEvent`. The notification component decides this is a high-severity alert, selects the `payment-failed` template, formats currency and time, and sends to the `payment-alerts` destination key.

## 2. Defining the Notification Model

The notification model should contain only the fields needed for recipients to understand the event and take action. Avoid passing raw JPA entities or entire HTTP requests into templates; those objects often contain internal fields, lazy associations, and data that must not be sent to Slack.

Example DTOs for payment alerts:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public record PaymentFailedEvent(
    String eventId,
    String transactionId,
    BigDecimal amount,
    String currency,
    Instant occurredAt,
    String reasonCode,
    String serviceName,
    String environment
) {}

public record PaymentAlertModel(
    String eventId,
    String transactionReference,
    String amountText,
    String occurredAtText,
    String reason,
    String serviceName,
    String environment,
    String severity,
    String dashboardUrl
) {}
~~~

Mapper transforming the event into a display model:

~~~java
import java.text.NumberFormat;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class PaymentAlertMapper {
    private final Locale locale;
    private final ZoneId zoneId;

    public PaymentAlertMapper(Locale locale, ZoneId zoneId) {
        this.locale = locale;
        this.zoneId = zoneId;
    }

    public PaymentAlertModel toModel(PaymentFailedEvent event) {
        NumberFormat money = NumberFormat.getCurrencyInstance(locale);
        money.setCurrency(java.util.Currency.getInstance(event.currency()));

        DateTimeFormatter timeFormat = DateTimeFormatter
            .ofPattern("dd/MM/yyyy HH:mm:ss z", locale)
            .withZone(zoneId);

        return new PaymentAlertModel(
            event.eventId(),
            event.transactionId(),
            money.format(event.amount()),
            timeFormat.format(event.occurredAt()),
            describeReason(event.reasonCode()),
            event.serviceName(),
            event.environment(),
            "High",
            buildDashboardUrl(event.eventId())
        );
    }

    private String describeReason(String code) {
        return switch (code) {
            case "INSUFFICIENT_FUNDS" -> "Insufficient funds";
            case "GATEWAY_TIMEOUT" -> "Payment gateway timed out";
            default -> "Unable to process transaction";
        };
    }

    private String buildDashboardUrl(String eventId) {
        return "https://ops.example.com/payments/events/" + eventId;
    }
}
~~~

This is an illustrative example; in a real application, validate the currency code, validate `eventId` before placing it in a URL, and read the dashboard domain from controlled configuration. Do not use user-supplied input directly to construct destination hosts or URLs.

## 3. Templates as a Presentation Contract

A template describes how to present a type of notification without holding complex business logic. It should define:

- Message title.
- Severity and status.
- Data fields permitted for display.
- Fallback content in the `text` field.
- Block Kit structure if needed.
- Links or actions for recipients.
- Language and formatting according to locale.

Example text template using illustrative placeholder syntax:

~~~text
[{{severity}}] {{serviceName}}: payment transaction failed
Transaction ID: {{transactionReference}}
Amount: {{amountText}}
Occurred at: {{occurredAtText}}
Reason: {{reason}}
Environment: {{environment}}
Event: {{eventId}}
~~~

This sample illustrates placeholder syntax. If using a template engine such as FreeMarker or Thymeleaf, configure the engine to render only application-trusted templates and disallow evaluating arbitrary expressions from external data. With a small number of templates, Java methods or text blocks may suffice; do not add a template engine solely to substitute a few fields.

Do not place channel IDs, bot tokens, or webhook URLs inside templates. Destination selection belongs to the application's routing policy, while templates handle content only.

## 4. Choosing a Template Implementation Approach

There are three common approaches:

| Approach | Suitable when | Notes |
|---|---|---|
| Java method or text block | Few templates, stable structure, code reviewed alongside the application | Easy to refactor and type-check |
| Template files in `resources` | Content needs separation from Java and there are many templates | Requires managing encoding, versioning, and render errors |
| Template engine such as FreeMarker | Many variants, conditional formatting, and dedicated content owners | Keep business logic out of templates; control rendering permissions |

For a new application, start with the simplest approach that meets the template count. As content grows, text can move to resource files or a template engine without changing business events or notification models.

An internal interface can define the contract:

~~~java
public interface SlackNotificationTemplate<T> {
    String templateKey();
    RenderedSlackMessage render(T model, Locale locale);
}

public record RenderedSlackMessage(
    String fallbackText,
    java.util.List<com.slack.api.model.block.LayoutBlock> blocks
) {}
~~~

Each template takes a specific model type and returns rendered content. If a template needs data missing from the model, add it through the mapper rather than querying the database inside the template.

## 5. Creating Templates with Java Text Blocks

For a simple text message, Java text blocks preserve line breaks and keep content readable:

~~~java
public final class PaymentAlertTextTemplate {
    private PaymentAlertTextTemplate() {}

    public static String render(PaymentAlertModel model) {
        return """
            [%s] %s: payment transaction failed
            Transaction ID: %s
            Amount: %s
            Occurred at: %s
            Reason: %s
            Environment: %s
            Event: %s
            """.formatted(
                model.severity(),
                model.serviceName(),
                model.transactionReference(),
                model.amountText(),
                model.occurredAtText(),
                model.reason(),
                model.environment(),
                model.eventId()
            ).strip();
    }
}
~~~

`String.formatted` works well when templates are simple and placeholders are known. Avoid concatenating strings across multiple classes, which easily drops labels, newlines, or field order. If data may contain Slack formatting characters, handle them safely before inserting into `mrkdwn` content.

## 6. Generating Block Kit from the Same Notification Model

One notification model can generate both fallback text and Block Kit. Both representations must describe the same event; do not let fallback text state a transaction failed while blocks show a success status.

Example using the Slack Java SDK:

~~~java
import com.slack.api.model.block.LayoutBlock;

import java.util.List;

import static com.slack.api.model.block.Blocks.asBlocks;
import static com.slack.api.model.block.Blocks.header;
import static com.slack.api.model.block.Blocks.section;
import static com.slack.api.model.block.Blocks.context;
import static com.slack.api.model.block.composition.BlockCompositions.markdownText;
import static com.slack.api.model.block.composition.BlockCompositions.plainText;

public class PaymentAlertBlockTemplate {
    public RenderedSlackMessage render(PaymentAlertModel model) {
        String fallback = "[%s] %s: transaction %s failed. Amount %s. "
            .formatted(
                model.severity(),
                model.serviceName(),
                model.transactionReference(),
                model.amountText()
            )
            + "Reason: " + model.reason()
            + ". Event: " + model.eventId();

        List<LayoutBlock> blocks = asBlocks(
            header(h -> h.text(plainText(
                "Payment failed - " + model.serviceName()
            ))),
            section(s -> s.text(markdownText(
                "*Severity:* " + escapeSlackMrkdwn(model.severity())
                    + "\n*Status:* Failed"
                    + "\n*Transaction ID:* "
                    + escapeSlackMrkdwn(model.transactionReference())
                    + "\n*Amount:* " + escapeSlackMrkdwn(model.amountText())
                    + "\n*Occurred at:* " + escapeSlackMrkdwn(model.occurredAtText())
                    + "\n*Reason:* " + escapeSlackMrkdwn(model.reason())
            ))),
            context(c -> c.elements(List.of(
                plainText("Environment: " + model.environment()),
                plainText("Event: " + model.eventId())
            )))
        );

        return new RenderedSlackMessage(fallback, blocks);
    }

    private static String escapeSlackMrkdwn(String value) {
        return value == null ? "" : value
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
~~~

The Block Kit helpers follow the Java Slack SDK; confirm builder names and composition types with the SDK version pinned in your project. In the example, dynamic data placed into `mrkdwn` escapes Slack's special characters. When formatting is unnecessary, prefer `plain_text` for dynamic data to reduce syntax risks from input-controlled values.

Do not construct Slack `mrkdwn` links from user-supplied URLs. For dashboard URLs, validate scheme and host against an allowlist before creating buttons or links.

## 7. Formatting Currency, Time, and Locale

Business data usually requires formatting before display. Do not let every template format values in its own inconsistent way.

- **Currency:** use `NumberFormat` with the appropriate `Locale` and `Currency`; do not concatenate numbers with currency symbols using arbitrary strings.
- **Time:** store business timestamps as `Instant` or timezone-aware types, then convert to the `ZoneId` chosen for the recipient group.
- **Counts and rates:** display explicit units, such as `18%`, `250 transactions`, or `3.2 seconds`.
- **Locale:** choose language from workspace settings, recipient group, or saved preferences; do not guess from event content.

For instance, the same monetary amount may be formatted differently by locale. Conventions must be aligned between templates and source systems, especially when multiple countries or currencies appear in the same channel. If messages include multiple currencies, always include the currency code to avoid ambiguity.

Timezones must be explicit. If alerts are read by operations teams across countries, display UTC or both UTC and the on-call team's local time. Never omit the timezone from incident timestamps.

## 8. Handling Missing and Invalid Data

Templates should not fail just because an optional field is null. Define required fields and fallback representations when fields are missing:

| Field | When missing | Handling |
|---|---|---|
| Event ID | Cannot trace | Reject alert creation or generate a correlation ID in the business layer |
| Service name | Origin unknown | Use verified service name from configuration |
| Amount/currency | Not every event has an amount | Omit the amount line or display "Not applicable" |
| Occurred at | Missing event timestamp | Use ingestion time and label it clearly as ingestion time |
| Reason code | Unmapped code | Use a generic description, keeping sanitized error code if needed |
| Dashboard URL | No detail page available | Omit button/link, retain event ID for lookup |

Do not turn `null` into the string `"null"` in messages. The mapper should normalize data before invoking the renderer and enforce validation on required fields.

If an event contains a negative amount, an invalid currency code, or an unparseable timestamp, handle the error in the mapper and record the event for inspection. Never silently display a misleading default such as `0 VND`, as recipients may misread the data.

## 9. Safety When Placing Business Data into Slack `mrkdwn`

Slack `mrkdwn` has special syntax for bolding, links, mentions, and special characters. User-supplied data or data from external systems can unintentionally or maliciously inject unintended syntax.

Rules:

- Escape `&`, `<`, and `>` in dynamic values before inserting them into Slack `mrkdwn`.
- Prefer `plain_text` for names, codes, or descriptions that do not require formatting.
- Only generate mentions from verified Slack user IDs permitted by policy.
- Do not allow event payloads to control channel, username, icon, or destination URL.
- Validate URLs against a scheme/host allowlist before attaching to buttons.
- Remove or mask sensitive data such as access tokens, passwords, card details, and unnecessary personal data.

For example, if a transaction reference contains text resembling mention syntax, do not pass it verbatim into `mrkdwn`. Use `plain_text` or escape it before rendering. A template must never let user-entered content trigger a mention of other users.

## 10. Registering and Selecting Templates in Spring Boot

Spring can manage templates as beans and look them up by template key. Example:

~~~java
import org.springframework.stereotype.Component;
import java.util.Map;

@Component
public class SlackTemplateRegistry {
    private final Map<String, SlackNotificationTemplate<?>> templates;

    public SlackTemplateRegistry(
            java.util.List<SlackNotificationTemplate<?>> templateList) {
        this.templates = templateList.stream().collect(
            java.util.stream.Collectors.toUnmodifiableMap(
                SlackNotificationTemplate::templateKey,
                template -> template
            )
        );
    }

    public SlackNotificationTemplate<?> get(String key) {
        SlackNotificationTemplate<?> template = templates.get(key);
        if (template == null) {
            throw new IllegalArgumentException(
                "Unknown Slack template key: " + key
            );
        }
        return template;
    }
}
~~~

In a real application, generic models should be handled via a strongly typed dispatcher or a non-generic interface at the registry boundary. Do not perform unchecked casts from `Object`; map template keys to event types in configuration or code and verify compatibility before rendering.

If templates are stored in `resources/templates`, use clear names such as `slack/payment-failed.ftl` or `slack/support-updated.ftl`. Load templates only from the classpath or a trusted template store. Do not allow users to upload templates that can execute expressions or access Spring beans.

## 11. Keeping Template Configuration and Delivery Destinations Separate

Spring Boot can use `@ConfigurationProperties` to manage default locale, timezone, dashboard URL, and destination keys:

~~~yaml
notifications:
  slack:
    enabled: ${SLACK_NOTIFICATIONS_ENABLED:false}
    default-locale: vi-VN
    zone-id: Asia/Ho_Chi_Minh
    dashboard-base-url: https://ops.example.com
    destinations:
      payment-alerts: ${SLACK_PAYMENT_CHANNEL_ID:}
      support-alerts: ${SLACK_SUPPORT_CHANNEL_ID:}
~~~

Channel ID values come from environment variables or environment-specific secure configuration. Do not put tokens or webhook URLs inside templates. Separate:

- **Template key** chooses how to format the message, e.g., `payment-failed`.
- **Destination key** chooses where to send it, e.g., `payment-alerts`.
- **Credential** identifies the app/workspace and sending permissions.

These three configuration concepts are not interchangeable. The same template may route to different channels across environments, and the same channel may receive multiple different templates.

## 12. Connecting the Renderer to the Slack Adapter

After rendering, the adapter builds the request model and sends via `MethodsClient`. The sending layer should not know details of the original event; it only receives the completed payload and verified destination.

~~~java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackNotificationSender {
    private final MethodsClient methods;

    public SlackNotificationSender(MethodsClient methods) {
        this.methods = methods;
    }

    public String send(String channelId, RenderedSlackMessage rendered)
            throws java.io.IOException, com.slack.api.methods.SlackApiException {
        ChatPostMessageRequest request = ChatPostMessageRequest.builder()
            .channel(channelId)
            .text(rendered.fallbackText())
            .blocks(rendered.blocks())
            .unfurlLinks(false)
            .unfurlMedia(false)
            .build();

        ChatPostMessageResponse response = methods.chatPostMessage(request);
        if (!response.isOk()) {
            throw new SlackDeliveryException(
                "Slack rejected notification: " + response.getError()
            );
        }
        return response.getTs();
    }
}
~~~

Before calling the sender, the router must map the destination key to a channel ID belonging to the right workspace. Check `isOk()` and the `error` field; HTTP 200 does not guarantee the Web API accepted the message. On success, store `channel` and `ts` if later updates to the same thread are needed.

## 13. Versioning and Managing Template Changes

Templates are part of product behavior. Changing labels, data fields, or links can affect recipients and incident-response workflows. Review template changes alongside code:

- Choose stable template keys that describe purpose.
- Record template version or revision when investigating which template produced a sent message.
- Maintain compatibility with the notification model or version the model on structural changes.
- Do not remove required fields that legacy workers or reports still rely on.
- Test templates against sanitized real data and boundary cases.
- Preview both fallback text and blocks before enabling in production.

For major content changes, test in a sandbox workspace first. Avoid editing templates directly in production without version history and rollback capability.

## 14. Testing Templates from Business Data

Tests should cover the mapper, renderer, and final payload:

1. A failed payment event produces the expected notification model.
2. Amounts are formatted according to currency and locale.
3. Timestamps display in the right timezone with timezone labels.
4. Null optional fields do not produce the string `"null"` or break the renderer.
5. Unknown reason codes produce a safe fallback description.
6. Fallback text and Block Kit describe the same status.
7. Data containing `&`, `<`, `>`, or mention syntax does not alter `mrkdwn` semantics.
8. Dashboard URLs belong strictly to allowlisted hosts.
9. Missing template keys produce a clear configuration error.
10. Missing destination keys are rejected before calling Slack.
11. Payloads satisfy length and Block Kit limits.
12. Logs contain no tokens or sensitive business data.

Example unit test for a text template:

~~~java
@Test
void rendersPaymentFailureWithBusinessContext() {
    PaymentAlertModel model = new PaymentAlertModel(
        "evt-42",
        "txn-9001",
        "1.250.000 ₫",
        "13/12/2026 10:30:00 ICT",
        "Insufficient funds",
        "payment-api",
        "production",
        "High",
        "https://ops.example.com/payments/events/evt-42"
    );

    String text = PaymentAlertTextTemplate.render(model);

    assertTrue(text.contains("txn-9001"));
    assertTrue(text.contains("1.250.000"));
    assertTrue(text.contains("Insufficient funds"));
    assertTrue(text.contains("production"));
}
~~~

The test verifies rendered output without calling real Slack. Integration tests that actually send messages should only run in a sandbox workspace and channel with synthetic data.

## 15. Pre-Production Checklist for Templates

- [ ] Business events map to small, strongly typed notification models.
- [ ] JPA entities and HTTP requests are never passed directly into templates.
- [ ] Templates handle presentation only, containing no business or routing logic.
- [ ] Fallback text and Block Kit describe the same event.
- [ ] Currency, time, locale, and timezone formatting are consistent.
- [ ] Missing fields have explicit handling rules.
- [ ] Dynamic data is escaped or uses `plain_text` where appropriate.
- [ ] URLs, mentions, and destinations are validated against allowlists.
- [ ] Template keys, destination keys, and credentials are managed separately.
- [ ] Unit tests cover mappers, renderers, boundary data, and payloads.
- [ ] Templates have been previewed in a sandbox workspace before production rollout.
- [ ] Logs contain no tokens or sensitive business data.

Creating templates from business data keeps Slack notifications consistent and easy to evolve. Normalize events into display models, render using controlled templates, and hand the finished payload to the Slack adapter for routing and delivery.
