# Blocks fail to render properly due to text type, surface, or payload limits

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application can send alerts using Incoming Webhooks, the Slack Web API, the Slack Java SDK, and Block Kit. When a message renders incorrectly, loses formatting, or is rejected by Slack, the root cause usually falls into one of three categories: the text object uses the wrong type, a block/element is unsupported on the target surface, or the payload exceeds structural/size limits.

An effective diagnostic approach is to identify the exact surface and API first, then inspect the generated JSON, the text type of each field, supported blocks/elements, and current limits. Do not rush to replace all `mrkdwn` with `plain_text` or randomly delete blocks; such edits can mask symptoms without fixing the actual cause.

## Identify the surface before inspecting the payload

Block Kit is used across multiple Slack surfaces, but not every block and element works everywhere. A payload valid for a message is not automatically valid for a modal or App Home.

| Surface | Commonly used API | Payload shape | Key checks |
| --- | --- | --- | --- |
| Channel or DM message | `chat.postMessage`, `chat.update` | Message with `text` and/or `blocks` | Blocks valid for messages; top-level `text` fallback; message block limit |
| Ephemeral message | `chat.postEphemeral` | Message with `text` and/or `blocks` | Must specify target `user`; check supported elements and ephemeral lifecycle |
| Thread reply | `chat.postMessage` with `thread_ts` | Message inside a thread | `thread_ts` determines placement; does not alter text types or block schema |
| Modal | `views.open`, `views.update`, `views.push` | View with `type`, `title`, `blocks`, `callback_id`, and appropriate metadata | Input blocks and interactive elements must be valid in modals; check view schema |
| App Home | `views.publish` | View of type `home` with `blocks` | Home surface has its own block/element set and limits |
| Incoming Webhook | POST webhook URL | Message payload with `text`/`blocks` | Only posts a message to the webhook destination; cannot open modals or publish Home tabs |
| Message response via `response_url` | URL in interaction payload | Response message per Slack contract | Expiration/use limits and response type; do not treat this URL as a general Web API method |

A thread reply is still a message surface. Adding `thread_ts` does not allow modal-only blocks. Likewise, an Incoming Webhook cannot replace `views.open` to open a modal. If blocks fail to render, verify that the payload is sent to the right API and surface before editing content.

## Distinguish `plain_text` and `mrkdwn`

Slack uses text objects with a `type` specifying how content is interpreted. The two common types are `plain_text` and `mrkdwn`. They are not freely interchangeable in every field.

| Type | Behavior | When to use |
| --- | --- | --- |
| `plain_text` | Displays content literally as text; does not interpret Slack formatting syntax | Button labels, headers, input labels, option text, and fields requiring plain text |
| `mrkdwn` | Interprets Slack's formatting syntax such as bold, italic, links, mentions, and line breaks | Section content, context blocks, or text fields that support `mrkdwn` |
| `rich_text` block | Structures rich content via dedicated blocks/elements, not a text object | Send support depends on API/surface; do not assume apps can drop it in everywhere as a `section` `mrkdwn` replacement |

Some fields strictly require `plain_text`. Common examples: `header` block text, `button` text, option text, `input` labels, and confirm dialog title/confirm/deny text. A `section` block can accept a text object supporting either `plain_text` or `mrkdwn`. Always check the schema of each block and element instead of switching every `type` to `mrkdwn`.

Valid `header` example:

```json
{
  "type": "header",
  "text": {
    "type": "plain_text",
    "text": "Production alert"
  }
}
```

Formatted `section` example:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*payment-api* is experiencing a high error rate.\n<https://runbooks.example.test/payment|Open runbook>"
  }
}
```

Example `button` that must use `plain_text`:

```json
{
  "type": "button",
  "action_id": "incident_open",
  "text": {
    "type": "plain_text",
    "text": "Open incident"
  },
  "value": "INC-2048"
}
```

If you put `mrkdwn` in a field that only accepts `plain_text`, Slack may reject the block or display raw formatting characters. If you put `plain_text` in a field needing formatting, the text renders, but formatting markers or link syntax will not be interpreted.

## Slack `mrkdwn` is not full Markdown

Slack `mrkdwn` has its own syntax. Do not assume all CommonMark or GitHub Flavored Markdown syntax works.

| Purpose | Common Slack syntax | Easy-to-confuse syntax |
| --- | --- | --- |
| Bold | `*text*` | `**text**` |
| Italic | `_text_` | `*text*` as used in standard Markdown |
| Strikethrough | `~text~` | `~~text~~` |
| Labeled link | `<https://example.test|Open page>` | `[Open page](https://example.test)` |
| User mention | `<@U0123456789>` | `@username` as plain text |
| Channel mention | `<#C0123456789>` | `#channel-name` when an actual mention is needed |
| Line break | Newline character | HTML `<br>` tag or Markdown headings |
| Inline code | Single backticks around code | Must be used in an `mrkdwn` field |

Slack `mrkdwn` does not provide full Markdown tables, `#` headings, arbitrary HTML, or arbitrary nested lists like Markdown documents. To present tabular data, typically use `fields`, multiple sections, or clearly structured text. For long content, shorten the message and link to verified documentation.

Never send raw HTML expecting Slack to render it like a browser. Slack Block Kit has its own schema; HTML tags are not treated as valid markup in text objects.

## Escape dynamic data before inserting into `mrkdwn`

Data from exceptions, user input, service names, or external systems can contain `&`, `<`, `>`, and strings resembling mention/link syntax. Concatenating them directly into `mrkdwn` lets Slack interpret them as unintended markup or corrupt the content.

For dynamic text that must not contain markup, escape special characters per Slack's rules before inserting into `mrkdwn`. A basic helper:

```java
public final class SlackMrkdwnEscaper {
    private SlackMrkdwnEscaper() {}

    public static String escapeText(String value) {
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

Replacement order matters: escape `&` first so you do not double-escape the `&` introduced by `&amp;`. This helper handles plain text only; do not run it over an entire message that already contains valid `mrkdwn` syntax, or you will break intentional links and mentions created by the application.

Separate trusted markup from escaped dynamic text:

```java
String safeService = SlackMrkdwnEscaper.escapeText(serviceName);
String safeSummary = SlackMrkdwnEscaper.escapeText(summary);

String text = "*" + safeService + "*\n" + safeSummary;
```

Only construct mention syntax such as `<@USER_ID>` from verified user IDs. Never allow external input to inject markup capable of mentioning `@here` or `@channel`, inserting links, or altering message semantics.

`mrkdwn` text objects offer a `verbatim` attribute on supported fields. This attribute controls certain auto-linking/parsing behaviors such as URLs, user/channel names, and emoji; it does not turn text into `plain_text` and does not replace input escaping.

## A block valid on one surface may be invalid on another

Each surface has its own schema and supported element set. Check Block Kit documentation for the exact block, element, and API. Common rules include:

- `header` blocks accept only `plain_text`.
- `button` text must be `plain_text`.
- `input` blocks require a `label` and an `element` per the input schema; you cannot drop an arbitrary `button` into an input element slot.
- `actions` blocks accept only supported interactive elements.
- `section` `accessory` must be an element permitted as a section accessory.
- Modals require a valid view structure, including `type`, `title`, and `callback_id`/`submit`/`close` appropriate to the view type.
- App Home uses view type `home`; do not pass a modal view to `views.publish`.
- `rich_text` blocks have their own schema rather than being a text object; do not assume every API/surface permits apps to send them. For app-generated messages, prefer `section` `mrkdwn` unless current API documentation confirms `rich_text` support.
- Newer blocks or elements may not yet be supported on the surface or client version your application targets.

If a block fails only in a modal while working in messages, check modal compatibility before altering text. If a button works in a message's `actions` block but fails in a `section`, verify whether `button` is placed inside an `actions` block or a valid `accessory` slot.

## Block limits and payload size limits

Slack enforces limits on block count, element count, text length, and overall message size. Limits can differ by surface and change across documentation/API versions. Common Block Kit ceilings include up to 50 blocks for messages and up to 100 blocks for modals or App Home; `section` text, `fields`, `header`, and button labels also have their own character limits.

Do not count only top-level `text` characters. The payload also contains JSON keys, block IDs, text objects, fields, accessories, URLs, metadata, and other properties. A message can breach limits due to many fields or blocks even when each individual text object looks short.

When designing payloads:
- Keep messages concise and split long details into follow-up messages or threads.
- Use `fields` to display a few parallel pieces of info rather than stuffing dozens of fields into a single section.
- Cap block counts per surface with headroom below the maximum limit.
- Truncate stack traces/log excerpts and provide a link to a log viewer.
- Never dump full event JSON or database rows into Block Kit.
- Measure UTF-8 JSON byte size after serialization, not only Java character count.
- Verify endpoint- and surface-specific limits in current Slack documentation before releasing.

An internal rule can enforce a tighter budget than Slack's ceiling—for example, at most 20 blocks for standard alerts and a summary length cap. Internal budgets keep messages readable and leave room for future fields; they do not replace Slack's official limits.

## Distinguish schema errors from size errors

Errors returned by Slack indicate whether the payload has invalid structure or exceeds limits. Retain sanitized error codes and response metadata for diagnostics.

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `invalid_blocks` | Invalid Block JSON or block structure | Inspect block types, required fields, element placement, and text types |
| `invalid_arguments` | Wrong or missing API parameters | Inspect `channel`/`view`/`ts` and the method's request schema |
| `invalid_payload` | Invalid webhook JSON or payload | Inspect serialization, content type, and structure |
| `msg_too_long` | Text/message exceeds limits | Inspect top-level `text` and total content |
| `no_text` | Missing content required by the endpoint | Inspect fallback `text` and `blocks` |
| `invalid_blocks_format` or similar error | Incorrect block/element formatting | Compare the actual payload against the target surface's schema |
| HTTP 429 | Rate limit | Read `Retry-After`; do not tweak Block Kit because this is not a schema error |
| HTTP 5xx | Temporary Slack/proxy/server error | Classify as infrastructure error; do not assume payload is invalid |

For the Slack Web API, HTTP responses may be 200 while JSON contains `ok: false` and `error`. Therefore, always check both HTTP status and the `ok` field. If `response_metadata.messages` is present, store sanitized diagnostics because it often pinpoints the exact offending block or field.

For Incoming Webhooks, typical success is HTTP 200 with plain-text body `ok`; errors usually return short text bodies like `invalid_payload`. Do not apply the Web API JSON parser to webhook responses. An HTTP 200 with any body other than `ok` is not proof of successful delivery.

## Always provide a meaningful top-level `text` fallback

When sending a message with `blocks`, top-level `text` serves as a fallback for notifications and accessibility. Screen readers may rely on top-level `text` when supplied; otherwise Slack derives spoken output from blocks in its own way. Provide a short, meaningful fallback summarizing the main point.

Example:

```json
{
  "text": "Production alert: payment-api is experiencing a high error rate. Open the runbook to investigate.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Production alert"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*payment-api* is experiencing a high error rate.\n<https://runbooks.example.test/payment|Open runbook>"
      }
    }
  ]
}
```

The fallback must not be an empty string or generic text like `Notification`. It should convey the service, impact, and key action even if blocks fail to render as expected.

Never put credentials or sensitive data in the fallback. Top-level `text` is also part of the message payload and can show up in notification previews, search, or other clients.

## Inspect the actual JSON produced by the SDK

When using the Slack Java SDK, builders help prevent manual JSON typos, yet do not guarantee every block combination is valid on every surface. Inspect the serialized payload, not just the builder code.

Condensed builder example:

```java
List<LayoutBlock> blocks = Blocks.asBlocks(
    Blocks.header(h -> h.text(
        BlockCompositions.plainText("Production alert"))),
    Blocks.section(s -> s.text(
        BlockCompositions.markdownText(
            "*payment-api* is experiencing a high error rate."))),
    Blocks.actions(a -> a.elements(List.of(
        Blocks.button(b -> b
            .actionId("incident_open")
            .text(BlockCompositions.plainText("Open incident"))
            .value("INC-2048"))
    )))
);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Production alert: payment-api is experiencing a high error rate.")
    .blocks(blocks));

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Builder names and accessors may vary by Slack Java SDK version. Verify your actual dependency, imports, and response types. Never assume compilation success implies payload validity; Slack still validates schema and permissions at request time.

If constructing JSON manually via `Map`/`ObjectNode`, check:
- `type` on every block and element.
- Presence of all required fields.
- Valid enum values.
- Correct text object type for each field.
- No nulls or mistyped fields.
- No double-serialized nested JSON strings.
- No trailing commas or broken newline/quote escaping.
- Block counts, fields, and total size within budget.

Never assemble JSON via string concatenation. Use Jackson or the SDK serializer so characters are escaped properly.

## Step-by-step diagnostic procedure

When a message fails to render properly, work through these steps in order:

1. **Identify API and surface:** `chat.postMessage`, `chat.update`, `chat.postEphemeral`, `views.open`, `views.publish`, or Incoming Webhook.
2. **Capture a sanitized payload:** inspect the JSON after serialization; strip tokens, webhook URLs, `response_url`, and sensitive data before logging.
3. **Inspect the full response:** HTTP status, `Content-Type`, Web API `ok`/`error`, or webhook text body.
4. **Check schema:** block types, element types, required fields, text types, and element placement.
5. **Check formatting:** whether `mrkdwn` follows Slack syntax, dynamic data is escaped, and fallback `text` is meaningful.
6. **Check limits:** block count, fields, text length, message size, and total JSON bytes.
7. **Isolate the failing block:** strip the payload down to a minimal single block, then add blocks back one by one until the error reproduces.
8. **Check client/surface:** compare the message on desktop/mobile and the actual surface; distinguish payload bugs from rendering differences.
9. **Save a regression test:** create a synthetic fixture reproducing the bug and validate payloads before release.

Binary isolation quickly locates offending blocks: start from a minimal payload, add groups of blocks, then add elements individually. Never use production payloads containing customer data as test fixtures.

## Examples of diagnosing common mistakes

### Button `text` field uses `mrkdwn`

Invalid payload:

```json
{
  "type": "button",
  "text": {
    "type": "mrkdwn",
    "text": "*Open incident*"
  },
  "action_id": "incident_open"
}
```

Fix with `plain_text`:

```json
{
  "type": "button",
  "text": {
    "type": "plain_text",
    "text": "Open incident"
  },
  "action_id": "incident_open"
}
```

Button labels do not need markup; for emphasis, use button `style` where supported by Slack rather than embedding `mrkdwn` in the label.

### Markdown link used instead of Slack syntax

Broken payload if you expect Slack to render a clickable link:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "[Open dashboard](https://monitor.example.test)"
  }
}
```

Slack syntax:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "<https://monitor.example.test|Open dashboard>"
  }
}
```

### `header` used where `plain_text` is required

If `header` content was built with `markdownText` or a `mrkdwn` text object, switch to `plainText`. Do not change all section text; fix only fields that reject `mrkdwn`.

### Payload too long

If a section embeds an entire stack trace or thousands of log lines:
- Keep only a summary, error category, and the few essential leading/trailing lines.
- Include a link to an authenticated log viewer.
- Move long progress updates into thread replies.
- Upload a sanitized file when the workflow truly requires the full artifact.
- Re-check block character limits and total message size after trimming.

Do not automatically split a long stack trace across many channel messages if doing so spams the channel; use threads or a logging system instead.

### Message renders differently across clients

If the API accepts the payload yet desktop and mobile render differently, verify:
- Whether the block/element is consistently supported across client versions.
- Whether new accessories or rich text features are being used.
- Whether fallback text is sufficiently clear.
- Whether content relies on colors, emoji, or alignment that some clients omit.
- Whether it depends on HTML/CSS or Markdown outside Slack `mrkdwn`.

You cannot apply custom CSS to adjust Block Kit rendering. Design layouts using Slack-provided components and ensure meaning remains clear despite minor presentation differences.

## Use Block Kit Builder and automated testing

Block Kit Builder is great for prototyping layouts and quick previews. However, previews do not replace real API tests: permissions, surface constraints, scopes, channel membership, and endpoint limits can still cause requests to fail.

A solid testing pipeline includes:

- Storing sanitized JSON fixtures per surface.
- Validating schemas before sending.
- Testing text types per block/element.
- Testing `mrkdwn` escaping with `&`, `<`, `>`, newlines, and mention-like strings.
- Testing block count, field count, and text length limits.
- Testing Web API `ok: false` responses even with HTTP 200.
- Testing Incoming Webhook plain-text `ok` and text error codes.
- Testing messages, threads, modals, and Home using each surface's actual API.
- Testing fallback text and accessibility content.
- Using a test workspace/channel; never sending test payloads to production channels.

Example test checking button text and section text:

```java
@Test
void buttonLabelUsesPlainText() {
    Map<String, Object> button = payload.blocks().stream()
        .filter(block -> "actions".equals(block.get("type")))
        .flatMap(block -> elements(block).stream())
        .filter(element -> "button".equals(element.get("type")))
        .findFirst()
        .orElseThrow();

    Map<String, Object> label = (Map<String, Object>) button.get("text");
    assertThat(label.get("type")).isEqualTo("plain_text");
}
```

This is illustrative pseudo-code; adapt types to your project's DTOs/SDK. Ideally, internal Block Kit models define distinct types for `PlainText` and `MarkdownText` so text-type errors are caught early rather than treating every text object as an untyped `Map`.

## Design surface-safe payload builders

If your application sends messages, modals, and Home tabs, avoid a single permissive builder accepting every block everywhere. Create surface-specific builders or validators:

| Component | Responsibility |
| --- | --- |
| `MessageBlockFactory` | Builds blocks and elements for messages/ephemeral/threads |
| `ModalViewFactory` | Builds modal views and validates input/action/submit/close |
| `HomeViewFactory` | Builds Home views per the Home tab schema |
| `SlackTextFactory` | Explicitly constructs `PlainText` and `MarkdownText` |
| `PayloadValidator` | Checks required fields, element placement, limits, and surface |
| `SlackResponseMapper` | Classifies Web API JSON or Incoming Webhook text responses |

Example strongly typed text model:

```java
public sealed interface SlackText
    permits PlainText, MarkdownText {}

public record PlainText(String value) implements SlackText {}

public record MarkdownText(String value, boolean verbatim) implements SlackText {}
```

A `header` factory accepts only `PlainText`; a `section` factory accepts schema-supported text types. That way, passing `mrkdwn` to a button label can be blocked directly in unit tests.

Internal validators should return clear errors like `BUTTON_TEXT_MUST_BE_PLAIN_TEXT`, `BLOCK_NOT_SUPPORTED_ON_MODAL`, or `MESSAGE_BLOCK_LIMIT_EXCEEDED`. These are application error codes, not Slack error codes; do not mix them in the same taxonomy if dashboards need to distinguish pre-send validation errors from errors returned by Slack.

## Pre-release Block Kit checklist

- [ ] Identified the exact API and surface: message, ephemeral, thread, modal, Home, or webhook.
- [ ] Every text object uses a `type` supported by its field.
- [ ] `header`, `button`, option, and `input` labels use `plain_text` per schema.
- [ ] `mrkdwn` follows Slack syntax without assuming CommonMark or HTML.
- [ ] Dynamic data is escaped; mentions/links are constructed only from verified IDs.
- [ ] Top-level fallback `text` is concise, meaningful, and free of sensitive data.
- [ ] Block counts, element counts, text lengths, and total payload stay within current limits.
- [ ] JSON is produced via SDK/serializer rather than manual string concatenation.
- [ ] Web API checks both HTTP status and `ok`; webhooks check HTTP 200 and body `ok`.
- [ ] Dedicated tests exist for `invalid_blocks`, `invalid_arguments`, `msg_too_long`, and anomalous responses.
- [ ] Previewed in Block Kit Builder and API-tested in a test workspace.
- [ ] Fixtures, logs, and debug payloads are sanitized.

## Implementation principles

- Identify the surface before choosing blocks and elements; never reuse raw modal payloads for messages or Home.
- Use `plain_text` where required and `mrkdwn` where formatting is supported.
- Remember Slack `mrkdwn` has its own syntax, not full Markdown or HTML.
- Escape dynamic text before embedding into `mrkdwn`; build mentions from verified IDs.
- Keep a meaningful top-level `text` fallback on messages containing `blocks`.
- Monitor block, field, character, and JSON size limits per current Slack documentation.
- Use SDK/JSON serializers and surface-aware validators to catch issues before sending.
- Distinguish Web API JSON errors from Incoming Webhook text errors.
- On failure, isolate offending blocks/elements with minimal payloads and save sanitized regression fixtures.
- Do not rely solely on Block Kit Builder previews; test against the real API, workspace, and supported clients.

Blocks failing to render properly typically indicate the payload uses the wrong text type, wrong surface, or exceeds limits. When a Java/Spring application identifies the right API, validates schema per block/element, escapes dynamic data, and checks responses per the exact Web API or Incoming Webhook contract, failures become easy to reproduce and fix accurately without dropping critical alert content.
