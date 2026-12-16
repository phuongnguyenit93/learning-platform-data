# Testing templates, escaping, mentions, and Block Kit payloads

Slack notifications are typically generated from templates containing dynamic data such as service names, alert contents, assignees, channels, and links to business systems. If tests only check that the send function does not throw an exception, the application can still send the wrong content, accidentally mention an entire channel, break JSON, or produce invalid Block Kit.

A good test suite needs to verify four layers separately: **templates generate the right content**, **dynamic data is rendered safely**, **mentions are only created intentionally**, and **Block Kit payloads conform to Slack's structure**. Only after that should you test the HTTP delivery adapter and verify that Slack accepts the payload in a test workspace.

## 1. Separating the layers to test

You should not combine template rendering, escaping, mentions, and HTTP delivery into one large test. Each layer has different risks and should be tested at the right boundary.

| Layer | What to verify | Example bugs to catch |
|---|---|---|
| Template | Correct content, order, fallback, and required data | Missing service name, wrong environment, missing incident link |
| Escaping | User data is not interpreted as Slack markup or JSON syntax | Customer name containing `<@U...>` triggers a mention, `&` corrupts content |
| Mention | Only permitted users/groups/channels are mentioned | Free-form text triggers `<!here>` or `<!channel>` |
| Block Kit | Valid JSON schema, block/element/type, and limits | `actions` missing `action_id`, wrong section text type, exceeding block count |
| HTTP adapter | Correct URL, headers, body, and response handling | Payload serialized incorrectly, retrying `invalid_blocks` errors by mistake |
| Integration | Slack actually accepts and renders the message correctly | Payload is valid JSON but Slack rejects the structure or permissions |

Keep the pure content-building part (template renderer) separate from Slack SDK calls. Then unit tests can verify content without needing tokens or network connectivity; integration tests focus solely on the HTTP contract and Slack behavior.

## 2. Distinguishing JSON escaping and Slack mrkdwn escaping

The two types of escaping solve two different problems:

- **JSON escaping** ensures a string is serialized into valid JSON. For example, quotation marks, backslashes, and newline characters must be represented properly by the serializer.
- **Slack mrkdwn escaping** prevents special characters in text from being interpreted as Slack syntax. In a `mrkdwn` text object, the characters `&`, `<`, and `>` need to be represented by their corresponding entities when you want them displayed as literal characters: `&amp;`, `&lt;`, `&gt;`.

Do not concatenate JSON strings manually and then apply a single HTML escape function to the entire payload. Build objects/models and use a JSON serializer. Escaping for Slack mrkdwn applies only at the boundary where dynamic data is inserted into a `mrkdwn` field.

### Input data example

Suppose a user enters a project name:

```text
Payments <@U0123456789> & <https://evil.example|open link>
```

If inserted verbatim into a mrkdwn field, the mention and link strings may be interpreted by Slack. When you need to display them verbatim, escape `&`, `<`, `>`:

```text
Payments &lt;@U0123456789&gt; &amp; &lt;https://evil.example|open link&gt;
```

When you need to display free-form data verbatim, the safer choice is usually a `plain_text` object instead of inserting directly into mrkdwn. `plain_text` does not interpret mention/link/mrkdwn syntax the way a mrkdwn field does.

Note: escaping `&`, `<`, `>` prevents `<...>`-based mention/link syntax, but it does not turn all mrkdwn formatting characters such as `*`, `_`, `~`, or backticks into literal text. If you must display completely untrusted content, use `plain_text`. Do not invent a backslash-escaping mechanism for all Slack mrkdwn if Slack does not support that syntax.

## 3. Writing a dedicated escape function for mrkdwn

If a template must insert dynamic values into mrkdwn, use a small function with a clear responsibility. `&` must be escaped first so that newly created entities are not escaped again.

```java
public final class SlackMrkdwnEscaper {
    private SlackMrkdwnEscaper() {}

    public static String escapeLiteral(String value) {
        if (value == null) {
            return "";
        }

        return value
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
```

This function only handles the characters that need escaping to prevent Slack `<...>` syntax and entities from being misinterpreted in mrkdwn. It is not a JSON serializer, does not strip all mrkdwn formatting, and does not replace allowlist checks for URLs/mentions.

### Unit tests for escaping

```java
class SlackMrkdwnEscaperTest {

    @Test
    void escapesSlackControlCharactersInOrder() {
        String input = "A & B <@U123> > C";

        assertEquals(
            "A &amp; B &lt;@U123&gt; &gt; C",
            SlackMrkdwnEscaper.escapeLiteral(input)
        );
    }

    @Test
    void keepsUnicodeAndOrdinaryText() {
        String input = "Payment failed — customer Nguyễn An 🚨";

        assertEquals(input, SlackMrkdwnEscaper.escapeLiteral(input));
    }

    @Test
    void handlesNullAsEmptyWhenTemplateAllowsOptionalValue() {
        assertEquals("", SlackMrkdwnEscaper.escapeLiteral(null));
    }
}
```

If a required field must not be null, validate it in the template/domain layer and throw a meaningful error instead of silently converting null to an empty string. The `null -> ""` rule is only appropriate for optional fields.

Additional tests should cover:

- Strings containing only `&`, `<`, `>`.
- Strings already containing literal `&lt;` to verify the output becomes `&amp;lt;` when the exact original string must be displayed.
- Unicode, emoji, Vietnamese diacritics, and combining characters.
- Newlines `\n`, tabs, quotation marks, and backslashes.
- Very long strings and empty strings.
- Inputs containing `<!here>`, `<!channel>`, `<@U...>`, and `<https://...>`.

Do not rely on a single snapshot test to verify escaping. Asserting specific characters and expected outputs helps catch incorrect escaping order.

## 4. Using `plain_text` for free-form data

Not every field in Block Kit needs mrkdwn. For user-entered names, ticket titles, filenames, descriptions from external systems, or customer content, prefer a `plain_text` text object when formatting is not needed.

Payload example:

```json
{
  "type": "section",
  "text": {
    "type": "plain_text",
    "text": "Payments <@U0123456789> & urgent"
  }
}
```

Here the string is rendered as plain text; Slack does not treat `<@U0123456789>` as mention syntax. When a template needs both formatted content and free-form data, split them into separate blocks or section text objects instead of concatenating everything into one mrkdwn string.

Example:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Service encountered an error*"
  },
  "fields": [
    {
      "type": "plain_text",
      "text": "Payments <@U0123456789>"
    },
    {
      "type": "plain_text",
      "text": "production"
    }
  ]
}
```

Separating dynamic fields from fixed mrkdwn makes templates easier to test and reduces markup injection risk.

## 5. Controlling mentions via allowlist

Slack mentions should not be built by concatenating arbitrary usernames. To mention a specific user, Slack uses ID syntax such as `<@U0123456789>`. Channel mentions and user group mentions also have their own syntax. Special syntaxes such as `<!here>`, `<!channel>`, and `<!everyone>` can notify many people.

Build mentions from IDs that have been verified in your system:

```java
public final class SlackMentions {
    private SlackMentions() {}

    public static String user(String slackUserId) {
        if (slackUserId == null || !slackUserId.matches("[UW][A-Z0-9]+")) {
            throw new IllegalArgumentException("Invalid Slack user ID");
        }
        return "<@" + slackUserId + ">";
    }
}
```

The regex above is only a preliminary format check. The backend must still verify that the user ID belongs to the corresponding workspace/installation and is permitted to receive notifications. Do not treat a string matching `U...` as proof of valid identity.

### Do not create mentions from display names

Do not do this:

```java
String mention = "@" + userSuppliedName;
```

Display names can change, collide, or contain unwanted characters. Use a Slack user ID retrieved from verified data and construct properly formatted mention syntax.

### Do not let free-form content trigger mass mentions

Do not concatenate user-entered content directly into mrkdwn. For example, content containing `<!here>` or `<!channel>` can cause unintended notifications if placed into a mrkdwn field as Slack syntax. For free-form content, use `plain_text` or escape `<` before inserting into mrkdwn.

Mass mentions should be an intentional decision of the template and policy. If business logic requires pinging an entire channel, use a dedicated flag, restrict who is allowed to trigger it, and test it separately. Do not let data from tickets, logs, or external webhooks decide `<!here>` on their own.

## 6. Testing mentions

A mention test suite should prove both valid mentions and the prevention of unintended mentions.

```java
class SlackMentionsTest {

    @Test
    void formatsVerifiedUserId() {
        assertEquals("<@U0123456789>", SlackMentions.user("U0123456789"));
    }

    @Test
    void rejectsDisplayNameInsteadOfUserId() {
        assertThrows(
            IllegalArgumentException.class,
            () -> SlackMentions.user("minh.nguyen")
        );
    }

    @Test
    void doesNotTreatUntrustedTextAsMention() {
        String input = "Please check <!here> <@U999999999>";

        assertEquals(
            "Please check &lt;!here&gt; &lt;@U999999999&gt;",
            SlackMrkdwnEscaper.escapeLiteral(input)
        );
    }
}
```

Tests should verify:

- User IDs are looked up from the directory/installation of the correct workspace.
- Display names are not used instead of user IDs.
- `<!here>`, `<!channel>`, `<!everyone>` appear only in approved templates.
- `<@U...>` strings from user data do not become mentions.
- Channel IDs or user group IDs are not taken directly from untrusted input.
- Mentions are not added to fallback text if the template does not intend to notify.
- The number of mentions stays within product limits and does not make the message noisy.

If the app serves multiple workspaces, test the same user ID across two different workspaces to ensure lookup and authorization use the right installation. Never assume an ID in workspace A can be used with workspace B's token.

## 7. Testing templates independently of the Slack SDK

A template renderer should accept a well-typed input model and return a message model. Templates should not call `MethodsClient` directly or read environment variables.

Internal model example:

```java
public record IncidentNotification(
    String incidentId,
    String serviceName,
    String environment,
    String severity,
    String summary,
    String incidentUrl,
    String ownerSlackUserId) {
}
```

The renderer can construct the content:

```java
public final class IncidentMessageTemplate {

    public SlackMessage render(IncidentNotification incident) {
        String title = "Incident " + incident.incidentId();
        String summary = SlackMrkdwnEscaper.escapeLiteral(incident.summary());
        String owner = incident.ownerSlackUserId() == null
            ? "Unassigned"
            : SlackMentions.user(incident.ownerSlackUserId());

        return SlackMessage.builder()
            .fallbackText(title + ": " + incident.summary())
            .header(title)
            .summary(summary)
            .owner(owner)
            .url(incident.incidentUrl())
            .build();
    }
}
```

`SlackMessage` is an application-defined internal DTO. In a real design, `summary` can be represented as `plain_text` rather than mrkdwn; `owner` is a mention only after the user ID is verified; `incidentUrl` must pass an HTTPS/domain allowlist. The example focuses on decoupling the renderer from transport.

### What to assert in template tests

- The title contains the exact incident ID and priority level.
- The environment displays accurately without mixing up production/staging values.
- The summary does not lose Unicode or newlines or get turned into a mention.
- An empty owner produces a clear fallback rather than `<@null>`.
- The URL matches the record, uses an allowed domain, and contains no tokens.
- Fallback text provides sufficient context for notification previews and clients that do not render blocks.
- Optional fields do not produce empty blocks or `null` text.
- The template does not insert `<!here>`/`<!channel>` unless permitted by policy.

## 8. Testing Block Kit structure

Block Kit is structured JSON. A message can contain `header`, `section`, `context`, `divider`, `actions`, and other blocks. Within each block, elements and text objects must have the exact `type` and required fields.

Example message with header, summary, and button:

```json
{
  "text": "Incident INC-842: payment error rate is elevated. Open the incident to view details.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Payment Alert"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Incident:* INC-842\n*Severity:* High"
      }
    },
    {
      "type": "actions",
      "block_id": "incident_INC-842_actions_v1",
      "elements": [
        {
          "type": "button",
          "action_id": "incident_open",
          "text": {
            "type": "plain_text",
            "text": "Open incident"
          },
          "url": "https://ops.example.com/incidents/INC-842"
        }
      ]
    }
  ]
}
```

In tests, do not merely assert that the JSON contains the substring `"type":"actions"`. Parse the JSON into a tree and inspect paths, data types, and key values. For example:

- Top-level `text` contains a fallback.
- `blocks` is an array and is non-empty.
- Each block has a valid `type`.
- `header.text.type` is `plain_text`.
- `section.text.type` is `mrkdwn` or `plain_text` as designed.
- Buttons have valid `text` and a unique `action_id` when interactive.
- Link buttons have an HTTPS URL belonging to an allowed domain.
- `block_id` values are stable and not duplicated within the same message if the application uses them for identification.

### Block Kit limits

Slack enforces limits on block count, text length, field count, and element count within blocks. These limits depend on block type and may be updated. For example, a message has a total block limit; a section has text and field limits; an actions block limits element count. Manage these limits in a centralized validation layer and check the current Block Kit documentation when upgrading the SDK/API.

Do not scatter magic limit numbers across multiple templates. Create a validator using constants aligned with verified documentation, and write boundary tests for maximum values, over-limit values, and Unicode data. Do not truncate strings arbitrarily by UTF-16 code unit count if doing so can split a surrogate pair or emoji; choose code-point/grapheme truncation suitable for display requirements.

## 9. Testing JSON serialization

Do not manually concatenate JSON strings. Use a serializer to handle quotation marks, backslashes, newlines, tabs, and Unicode.

Example testing an application-owned payload DTO with Jackson:

```java
@Test
void serializesDynamicTextAsValidJson() throws Exception {
    SlackMessage message = SlackMessage.builder()
        .fallbackText("Customer said: \"retry\"\\again\nPayment failed 🚨")
        .build();

    String json = objectMapper.writeValueAsString(message);
    JsonNode root = objectMapper.readTree(json);

    assertEquals(
        "Customer said: \"retry\"\\again\nPayment failed 🚨",
        root.path("fallbackText").asText()
    );
}
```

In real Slack payloads, properties are typically serialized in snake_case such as `block_id`, `action_id`, and `response_url` depending on the model. Configure the serializer/model to match the Slack SDK or use DTOs with matching field names. The test above illustrates the round-trip principle: serializing and parsing back must preserve the original content.

If using the Slack Java SDK `Payload` and Block Kit models, test the actual serializer used by the SDK transport or capture the request body at the HTTP adapter. Do not test a separate Jackson serializer and assume the SDK's Gson/serializer produces identical JSON.

## 10. Contract tests for Block Kit templates

You can store a set of reviewed JSON payload fixtures to detect unintended changes. Fixtures should focus on critical contracts rather than pinning everything such as JSON property ordering.

Example contracts:

| Contract | Assertion |
|---|---|
| Fallback | Top-level `text` exists and has understandable content |
| Header | At most one header exists and its title is non-empty |
| Dynamic summary | External-source content is placed in `plain_text` or properly escaped when using mrkdwn |
| Mention | Only mentions produced by helper/policy appear |
| Actions | Every interactive button has a registered `action_id` |
| Link | URL is HTTPS and its domain is in the allowlist |
| IDs | `block_id`/`action_id` are stable and versioned when templates change |
| Limits | Block, field, element counts and lengths are within limits |
| Accessibility | Fallback text exists; images have alt text; button labels are descriptive |

Golden/snapshot tests are useful for large layouts, but can create noisy diffs when JSON key order or non-critical metadata changes. Combine snapshots with semantic assertions so tests only fail when the contract is genuinely broken.

## 11. Testing Slack Java SDK Block Kit helpers

The Slack Java SDK provides models and helpers to build Block Kit. You can use builders/helpers instead of manual JSON strings.

Example creating a payload:

```java
import static com.slack.api.model.block.Blocks.*;
import static com.slack.api.model.block.composition.BlockCompositions.*;
import static com.slack.api.webhook.WebhookPayloads.payload;

Payload payload = payload(p -> p
    .text("Incident INC-842 requires investigation.")
    .blocks(asBlocks(
        section(s -> s.text(markdownText("*Incident INC-842*"))),
        section(s -> s.text(plainText("Payments <@U0123456789>"))),
        divider()
    ))
);
```

This example illustrates combining fixed mrkdwn with dynamic plain text. Helper names, packages, and builders may vary by SDK version; check the Javadoc of the pinned dependency. `Payload` here is an Incoming Webhook payload; for Web API, use the method's request model such as `ChatPostMessageRequest` and pass `blocks` in the type supported by the SDK.

In tests, you can inspect the model before sending and inspect the final JSON at the transport boundary. This catches both template bugs and serialization/adapter bugs.

## 12. Testing link buttons and URLs

A button with a `url` field navigates the user to a business page. URLs must be validated independently of JSON escaping.

Recommended assertions:

- Accept only `https` in production.
- Host must belong to the system's domain allowlist.
- Disallow `javascript:`, `data:`, or unsupported schemes.
- Must not contain access tokens, API keys, passwords, or session cookies in query strings.
- URLs are properly encoded when query parameters are present.
- The URL points to the exact incident/ticket corresponding to the message.
- The target page still enforces authentication and authorization.

Do not use a simple regex to validate an entire URL. Parse with `URI`, check scheme/host/port, and apply an allowlist. Verify redirect targets if the system has a short-URL or redirect service.

## 13. Testing mention content and fallback text

Slack messages with `blocks` should still include an appropriate top-level `text` fallback for notification previews and clients that do not render full blocks. Fallback text is also a surface that can trigger unintended mentions.

Tests should ensure:

- Fallback does not accidentally contain `<!here>`, `<!channel>`, or `<!everyone>`.
- If a template intentionally mentions a user, the mention appears in the right place with the right user ID.
- If only displaying a user's name is desired, use plain text instead of mention syntax.
- Do not construct mentions from `summary`, log lines, filenames, or customer-controlled fields.
- Fallback text does not leak data that blocks restrict by role.
- Fallback is concise and communicates the event and primary action.

Do not assume mentions are only parsed inside blocks; top-level text must also be checked according to how Slack processes message text and method parse options.

## 14. Testing responses and payload errors

A payload can be valid JSON and still be rejected by Slack due to Block Kit schema or limits. Adapter tests should distinguish:

| Response | Meaning | Assertion |
|---|---|---|
| HTTP 200 + Web API `ok: true` | Slack accepted the method | Mark as accepted |
| HTTP 200 + `ok: false`, `invalid_blocks` | Invalid Block Kit payload | Permanent request error; do not retry verbatim |
| HTTP 200 + `ok: false`, `msg_too_long` | Content exceeds limit | Fix template or shorten |
| HTTP 200 + `ok: false`, `missing_scope` | Token lacks permissions | Configuration blocked |
| HTTP 429 | Rate limit | Respect `Retry-After` |
| HTTP 5xx | Service error | Bounded retry |
| Webhook HTTP 200/body `ok` | Incoming Webhook accepted request | Mark as accepted |
| Webhook HTTP 400/body `invalid_payload` | Invalid webhook payload | Fix payload; do not retry verbatim |

Do not share the same response parser for Slack Web API and Incoming Webhooks. Web API returns JSON `ok/error`; Incoming Webhooks typically return an HTTP status and text body.

## 15. Integration testing in a test workspace

Unit tests and contract tests cannot prove every Slack client renders identically. Maintain a controlled integration test against a sandbox workspace/channel:

1. Install a test app with the minimum required scopes.
2. Configure a dedicated webhook or Bot Token for the test environment.
3. Send one representative payload for each important template.
4. Verify the message is accepted and renders blocks, links, mentions, and fallback properly.
5. Test Unicode data, special characters, and empty fields.
6. Test button actions if the template is interactive.
7. Delete or clean up test messages if workspace policy permits.
8. Revoke test credentials when no longer in use.

Do not send malformed payloads, test mass mentions, or run stress tests in production channels. Do not use production credentials in CI. Integration tests should run on a schedule or pre-release, while unit/contract tests run on every pipeline execution.

## 16. Testing accessibility and reading experience

Block Kit messages can render differently across desktop, mobile, notification previews, and screen readers. Tests should verify:

- Top-level `text` describes the notification when blocks are not displayed.
- Image blocks have appropriate `alt_text`.
- Button labels describe the action rather than just saying "Click here".
- Important information is not conveyed solely by color or emoji.
- Block order makes sense when read top to bottom.
- Messages are not overly long and link to detailed sources when needed.
- Mrkdwn content does not create unreadable layouts with line breaks or Unicode.

For urgent alerts, place severity and the primary action near the top of the message so recipients understand quickly even if previews are truncated.

## 17. Minimum test suite before releasing a template

| Category | Minimum tests |
|---|---|
| Template | Complete content, fallback, optional fields, environment, and severity |
| Escaping | `&`, `<`, `>`, quotes, backslashes, newlines, Unicode, emoji, and fake mention strings |
| Mention | Valid user ID, user outside workspace, mass mentions blocked, display names not turned into mentions |
| Block Kit | Block types, text object types, action IDs, URLs, block IDs, and limits |
| Serialization | JSON round-trip, snake_case, and no manual JSON concatenation |
| Response | `invalid_blocks`, `msg_too_long`, `missing_scope`, 429, 5xx, and webhook text responses |
| Integration | Send to sandbox, verify actual rendering, links, and mentions |
| Security | No leaked tokens/URLs, free-form data cannot create links/mentions or out-of-allowlist URLs |
| Accessibility | Fallback text, alt text, button labels, and reading order |

A template should only be marked ready when all relevant tests pass and a representative payload has been verified in a sandbox workspace.

## 18. Example test organization in a Spring project

Packages can be organized by responsibility:

```text
src/main/java/com/example/notification/slack/
  template/
    IncidentMessageTemplate.java
  format/
    SlackMrkdwnEscaper.java
    SlackMentions.java
  validation/
    SlackPayloadValidator.java
    SlackUrlPolicy.java
  delivery/
    SlackMessageSender.java

src/test/java/com/example/notification/slack/
  template/
    IncidentMessageTemplateTest.java
  format/
    SlackMrkdwnEscaperTest.java
    SlackMentionsTest.java
  validation/
    SlackPayloadValidatorTest.java
    SlackUrlPolicyTest.java
  delivery/
    SlackMessageSenderTest.java
```

This is a suggested layout. The key is that template/format/validation can be tested independently, while sender tests verify requests/responses and retry policy. Do not place escaping or mention-building logic inside controllers or scatter it across business services.

## 19. Workflow for testing a new template

1. Identify the recipients, notification purpose, and the action users need to take.
2. Create a strongly typed input model.
3. Build the template using blocks/text objects; use `plain_text` for free-form content when formatting is not needed.
4. If dynamic data must be inserted into mrkdwn, escape `&`, `<`, `>` and never concatenate untrusted markup strings.
5. Build mentions from verified IDs and apply an allowlist for mass mentions.
6. Validate Block Kit structure, text length, block/element counts, `action_id`, `block_id`, and URLs.
7. Serialize using the adapter/SDK serializer and parse back to check the JSON contract.
8. Run unit/contract tests with Unicode data, special characters, and boundary payloads.
9. Send an integration test to a sandbox workspace/channel and inspect rendering.
10. Observe Slack responses, classify payload errors, and release only verified templates.

## 20. References

- [Slack: Formatting message text](https://docs.slack.dev/messaging/formatting-message-text/)
- [Slack: Block Kit](https://docs.slack.dev/block-kit/)
- [Slack: Block Kit blocks reference](https://docs.slack.dev/reference/block-kit/blocks/)
- [Slack: Block Kit composition objects](https://docs.slack.dev/reference/block-kit/composition-objects/)
- [Slack: chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack Java SDK: Incoming Webhooks](https://docs.slack.dev/tools/java-slack-sdk/guides/incoming-webhooks/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)

## 21. Principles to remember

Test templates, escaping, mentions, and Block Kit in separate layers. The JSON serializer handles JSON syntax; Slack mrkdwn escaping handles `&`, `<`, `>` when literal display is needed in mrkdwn. For free-form or untrusted content, prefer `plain_text` over direct insertion into mrkdwn. Mentions must be built from verified Slack IDs and governed by an allowlist; never let uncontrolled content trigger `<!here>`, `<!channel>`, or `<!everyone>`.

Block Kit must be checked for JSON structure, text objects, action IDs, URLs, fallback text, accessibility, and current limits. Use unit tests for renderers/escapers, contract tests for serialized payloads, and integration tests in a sandbox workspace. Do not retry `invalid_blocks` or `msg_too_long` errors verbatim; fix the template before resending. Layered testing helps Java/Spring applications deliver accurate, safe, and consistent notifications on Slack.
