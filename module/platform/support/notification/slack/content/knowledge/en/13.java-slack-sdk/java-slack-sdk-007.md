# Block Kit Builders Instead of Concatenating JSON Strings

When creating Block Kit messages in a Java/Spring application, do not construct JSON by concatenating strings. That approach breaks easily when content contains quotes, newlines, or special characters, and makes the structure of blocks, elements, and composition objects hard to inspect. The Java Slack SDK provides typed models and builders to construct payloads with clear structure, and the SDK then serializes the request when calling the Slack Web API.

For `SUPPORT_NOTIFICATION_SLACK`, the proper approach is separating UI construction into a factory or template builder, passing validated business data in, and sending the result using `MethodsClient`. Builders help prevent JSON syntax errors and let the IDE/compiler check object types. However, they do not replace validation against the Slack schema, content length checks, Slack mrkdwn handling, or checking OAuth scopes and conversation permissions.

## 1. Why Should You Not Concatenate JSON Strings?

A common pitfall is building payloads via string concatenation:

```java
String payload = "{\"type\":\"section\",\"text\":{"
    + "\"type\":\"mrkdwn\",\"text\":\"" + summary + "\"}}";
```

If `summary` contains double quotes, backslashes, or newlines, the JSON can become invalid. For example, content like `Payment API returned "timeout"` can break the JSON string if not escaped properly. When a payload has multiple nested blocks, string concatenation also makes braces, commas, and nested fields difficult to track.

Main issues with string concatenation:

- **Syntax errors:** Missing braces, commas, or improper escaping when dynamic data contains special characters.
- **Hard to maintain:** Reordering blocks or adding elements forces edits across multiple string fragments.
- **Hard to type-check:** The compiler cannot tell whether a string describes a `section`, `button`, or `option`.
- **Hard to reuse:** Each alert type easily spawns its own JSON variant, lacking consistency.
- **Formatting risks:** Dynamic content can accidentally create unintended mentions or mrkdwn syntax.

If you need to store JSON payloads externally, use a serializer like Jackson to generate JSON from objects or parse structured templates. Never concatenate untrusted data directly into JSON.

## 2. How Do Java Slack SDK Builders Work?

The Java Slack SDK models Block Kit as Java classes. Common classes include:

| Block Kit Component | Common SDK Model |
|---|---|
| List of blocks | `List<LayoutBlock>` |
| Section block | `SectionBlock` |
| Header block | `HeaderBlock` |
| Divider block | `DividerBlock` |
| Actions block | `ActionsBlock` |
| Markdown text | `MarkdownTextObject` |
| Plain text | `PlainTextObject` |
| Button element | `ButtonElement` |
| Select element | Corresponding element model, e.g., `StaticSelectElement` |

Each model has a builder for declaring required fields. The builder returns a strongly typed object; objects can then be assembled into parent blocks or a `LayoutBlock` list.

Example of a `section` with Markdown text and a button accessory:

```java
SectionBlock summaryBlock = SectionBlock.builder()
    .blockId("incident_summary")
    .text(MarkdownTextObject.builder()
        .text("*Payment API is experiencing disruption*\nSome transactions are timing out.")
        .build())
    .accessory(ButtonElement.builder()
        .actionId("ack_incident")
        .text(PlainTextObject.builder()
            .text("Acknowledge")
            .build())
        .value("INC-1042")
        .style("primary")
        .build())
    .build();
```

In this snippet:

- `SectionBlock` is the layout block.
- `MarkdownTextObject` describes the section's text content.
- `ButtonElement` is the element placed in `accessory`.
- `PlainTextObject` is the button label.
- `blockId` and `actionId` are identifiers used for interaction handling.

Model classes express nesting relationships directly in Java code. The IDE can suggest methods, the compiler catches many type errors before runtime, and code reviews can easily see which components belong to which block.

## 3. Building an Alert Message with Builders

The following example builds a message with a header, summary, divider, button, and context. Each block is created individually and assembled in the desired order via `Blocks.asBlocks`.

```java
import com.slack.api.model.block.Blocks;
import com.slack.api.model.block.LayoutBlock;
import com.slack.api.model.block.HeaderBlock;
import com.slack.api.model.block.SectionBlock;
import com.slack.api.model.block.DividerBlock;
import com.slack.api.model.block.ActionsBlock;
import com.slack.api.model.block.ContextBlock;
import com.slack.api.model.block.composition.MarkdownTextObject;
import com.slack.api.model.block.composition.PlainTextObject;
import com.slack.api.model.block.element.ButtonElement;
import java.util.List;

public class IncidentBlockFactory {

    public List<LayoutBlock> create(IncidentData incident) {
        HeaderBlock header = HeaderBlock.builder()
            .text(PlainTextObject.builder()
                .text("Incident " + incident.severity() + ": " + incident.serviceName())
                .build())
            .build();

        SectionBlock summary = SectionBlock.builder()
            .blockId("incident_summary")
            .text(MarkdownTextObject.builder()
                .text("*Status:* " + incident.status()
                    + "\n*Impact:* " + incident.summary())
                .build())
            .fields(List.of(
                MarkdownTextObject.builder()
                    .text("*Environment*\n" + incident.environment())
                    .build(),
                MarkdownTextObject.builder()
                    .text("*Incident ID*\n" + incident.incidentId())
                    .build()
            ))
            .build();

        ActionsBlock actions = ActionsBlock.builder()
            .blockId("incident_actions")
            .elements(List.of(
                ButtonElement.builder()
                    .actionId("ack_incident")
                    .text(PlainTextObject.builder()
                        .text("Acknowledge")
                        .build())
                    .value(incident.incidentId())
                    .style("primary")
                    .build()
            ))
            .build();

        ContextBlock context = ContextBlock.builder()
            .elements(List.of(
                MarkdownTextObject.builder()
                    .text("Source: monitoring · Event: `" + incident.eventId() + "`")
                    .build()
            ))
            .build();

        return Blocks.asBlocks(
            header,
            summary,
            DividerBlock.builder().build(),
            actions,
            context
        );
    }

    public record IncidentData(
        String incidentId,
        String serviceName,
        String severity,
        String status,
        String summary,
        String environment,
        String eventId
    ) {}
}
```

This code illustrates how to assemble models; exact fields and builder methods must match the Slack SDK version used in your project. In production, validate input data before constructing blocks, especially text length, null values, and content sourced from logs or users. If a field is not needed, omit the corresponding block/element rather than passing null values into lists.

`Blocks.asBlocks` builds the block list in the exact order arguments are passed. If you want actions above context, simply swap the argument order. Block ordering is part of the reading experience, so it should be tested as a UI requirement.

## 4. Sending the Block List with the Slack SDK

After creating `List<LayoutBlock>`, pass the list into a `chat.postMessage` request. The SDK handles serializing the models to JSON and sending the request to Slack.

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.model.block.LayoutBlock;
import java.util.List;

public class SlackIncidentSender {
    private final MethodsClient methods;
    private final IncidentBlockFactory blockFactory;

    public SlackIncidentSender(
        MethodsClient methods,
        IncidentBlockFactory blockFactory
    ) {
        this.methods = methods;
        this.blockFactory = blockFactory;
    }

    public String send(String channelId, IncidentBlockFactory.IncidentData incident)
        throws Exception {
        List<LayoutBlock> blocks = blockFactory.create(incident);

        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text("Alert " + incident.incidentId()
                + ": " + incident.serviceName() + " is experiencing an incident.")
            .blocks(blocks)
        );

        if (!response.isOk() || response.getTs() == null) {
            throw new IllegalStateException(
                "Slack chat.postMessage failed: " + response.getError()
            );
        }

        return response.getTs();
    }
}
```

Message-level `text` serves as a useful fallback for notification previews and clients that do not render full blocks. When sending succeeds, store `channel` and `ts` from the response if you need to update the message or start a thread later. `MethodsClient` must be created with the token of the right installation; the token needs the `chat:write` scope and the bot must have access to the conversation.

If sending the same payload via an Incoming Webhook, models can be used to serialize payloads matching the structure accepted by webhooks. However, the webhook URL remains a separate credential and the standard Incoming Webhook response does not provide a message timestamp like a `chat.postMessage` response.

## 5. What Builders Help With and What They Do Not Solve

| Aspect | What Builders Support | Still Needs Separate Handling |
|---|---|---|
| JSON structure | SDK serializes objects, reducing brace/JSON-escaping errors | Validate serialized payload when using templates or custom serializers |
| Type safety | Compiler/IDE helps select the right models and methods | Some constraints are checked by Slack only at runtime |
| Nesting relationships | Expresses blocks containing elements or composition objects | Verify elements are permitted in the right slot and surface |
| Reusability | Create factories/templates reused across multiple alert types | Manage template versioning and listener compatibility |
| Dynamic data | Pass values into models instead of manual JSON concatenation | Check nulls, length, untrusted data, and Slack mrkdwn |
| Validity | Reduces certain payload shape errors | Slack API can still return `invalid_blocks`, `invalid_arguments`, or `ok=false` |
| Send permissions | Not addressed | Tokens, scopes, installation, channel membership, and resource permissions |

Builders do not automatically escape Slack mrkdwn syntax. The JSON serializer only ensures Java values are represented as valid JSON. For instance, the string `*critical*` is still interpreted by Slack as Markdown formatting if placed inside `MarkdownTextObject`. If untrusted data is placed in mrkdwn, it can produce unintended formatting, links, or mentions.

For data that should be displayed verbatim, prefer `PlainTextObject`. When mrkdwn is required, escape special characters per Slack rules or keep fixed formatting in code and place untrusted data into appropriate plain-text regions. Never use JSON escaping in place of mrkdwn escaping; these are two distinct layers.

## 6. Separating Factory, Data, and Sender in Spring

A maintainable design separates three responsibilities:

- **Data DTO:** Carries business information such as incident ID, severity, service name, and summary.
- **Block factory:** Converts the DTO into `List<LayoutBlock>`, without holding tokens or calling the Slack API.
- **Sender:** Selects the installation/token and conversation, calls `chat.postMessage`, inspects the response, and stores message references.

Example package layout:

```text
notification/
  slack/
    blockkit/
      IncidentData.java
      IncidentBlockFactory.java
    client/
      SlackMessageSender.java
    routing/
      SlackDestinationResolver.java
```

In Spring, the factory and sender can be declared as `@Component` or `@Service` beans. Tokens should be obtained via an installation registry/secret provider; do not pass tokens into the factory because the factory's sole job is constructing content. This separation allows unit testing blocks without network calls and testing senders with a mocked `MethodsClient`.

## 7. Safely Handling Dynamic Data

Builders eliminate manual JSON concatenation, but they do not make dynamic data trustworthy. Before putting data into Block Kit:

1. Normalize nulls and missing values; do not construct `PlainTextObject` with null content.
2. Bound field lengths per block/element schema limits.
3. Escape or use plain text for log data, exceptions, and user-supplied content.
4. Construct Slack mentions only from verified user IDs using intentional mention syntax.
5. Validate runbook/dashboard URLs against an allowlist if URLs come from dynamic data.
6. Never put tokens, webhook URLs, cookies, or sensitive customer data into text or button `value` fields.

Basic escaping example for text placed in mrkdwn:

```java
public final class SlackMrkdwn {
    private SlackMrkdwn() {}

    public static String escapeText(String value) {
        if (value == null) return "";
        return value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
```

This is basic escaping for special characters in Slack mrkdwn, not a complete sanitizer for links, mentions, or every specialized syntax. If you want to create links or mentions, construct them from verified data following proper Slack syntax rather than arbitrary string concatenation.

## 8. Testing Builder-Generated Payloads

Unit tests should verify both model structure and content. Example using Jackson to serialize the block list and inspect the JSON tree:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.slack.api.model.block.LayoutBlock;
import org.junit.jupiter.api.Test;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class IncidentBlockFactoryTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void createsBlocksInExpectedOrder() throws Exception {
        var factory = new IncidentBlockFactory();
        var incident = new IncidentBlockFactory.IncidentData(
            "INC-1042", "payment-api", "P1", "Investigating",
            "Timeout while processing transactions", "production", "evt-9021"
        );

        List<LayoutBlock> blocks = factory.create(incident);
        JsonNode json = mapper.valueToTree(blocks);

        assertEquals("header", json.get(0).get("type").asText());
        assertEquals("section", json.get(1).get("type").asText());
        assertEquals("divider", json.get(2).get("type").asText());
        assertEquals("actions", json.get(3).get("type").asText());
        assertEquals("context", json.get(4).get("type").asText());
        assertEquals("ack_incident",
            json.get(3).get("elements").get(0).get("action_id").asText());
    }
}
```

This test checks block order and `action_id` after serialization. Depending on the SDK version and Jackson configuration, you may need an ObjectMapper compatible with Slack SDK models or assert model getters directly rather than assuming all properties serialize identically. Beyond unit tests, send payloads to a test workspace so Slack validates the schema and you can inspect the real UI.

Key test cases:

- Content containing quotes, newlines, Vietnamese characters, and emoji still serializes validly.
- Null or overly long data is handled before creating objects.
- Block and element order matches the design.
- `block_id`, `action_id`, and `value` match the listener.
- Payloads include fallback text and contain no secrets.
- Slack API responses are checked via `isOk()`, not HTTP status alone.
- Tokens, scopes, channels, and installation are valid in integration tests.
- Buttons actually trigger interactions and the backend verifies the user before executing actions.

## 9. When Should You Use JSON Templates?

Java builders fit when message structure is defined alongside source code and compile-time type checking is desired. JSON templates can fit when content is managed by operations or product teams independently of backend releases, though they still must be parsed by a serializer and schema-validated before sending.

| Criterion | Java SDK Builder | JSON Template |
|---|---|---|
| Structural changes | Requires code edits and app deployment | Templates can be updated via a separate workflow |
| Type checking | Well supported via Java models | Requires schema validation or dedicated tests |
| Dynamic data | Bound to objects via explicit methods | Bound through controlled template engine/JSON tree |
| Reusability | Java factories and methods | Versioned template files |
| Best suited for | Stable layouts with logic tied to business rules | Many content templates managed independently |

Even when using JSON templates, never concatenate strings to substitute placeholders. Parse the template into a JSON tree, update target nodes using Jackson, and re-serialize. Verify that template versions and action IDs remain compatible with running listeners.

## 10. Pre-Release Checklist

1. Use Slack SDK models/builders instead of JSON string concatenation.
2. Choose the right blocks, elements, and composition objects for the target surface.
3. Create a dedicated factory to maintain block ordering and reuse layouts.
4. Validate nulls, lengths, and dynamic content before constructing objects.
5. Distinguish JSON serialization from Slack mrkdwn escaping.
6. Use plain text for data that does not need formatting; construct mentions/links intentionally.
7. Keep `block_id` and `action_id` stable and aligned with listeners.
8. Include fallback text for messages containing blocks.
9. Verify JSON/models in unit tests and test-send via the Slack API.
10. Check `response.isOk()`, store `channel`/`ts` when needed, and classify errors.
11. Select tokens by installation, confirm `chat:write` and conversation permissions.
12. Never put tokens, webhook URLs, or sensitive data into payloads.

Java Slack SDK builders represent Block Kit as typed, readable, and testable objects. Use builders to construct blocks, elements, and composition objects; use factories to manage layout; and use senders to handle tokens, destinations, and responses. This separation reduces JSON errors from string concatenation while keeping validation, security, and Slack permissions in their proper layers of responsibility.
