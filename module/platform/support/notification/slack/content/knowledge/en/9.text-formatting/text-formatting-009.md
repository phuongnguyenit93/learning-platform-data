# text, blocks, and markdown_text by Method and SDK Capability

When sending notifications to Slack, a Java/Spring application can pass content as a `text` string, a UI structure via `blocks`, or a Markdown string via the `markdown_text` parameter if the called method supports it. These three options are related but not synonymous. `text` is the top-level message body; `blocks` is an array of Block Kit components; `markdown_text` is a dedicated parameter for Slack to interpret Markdown according to its rules. Within Block Kit there are also two easily confused concepts: a `mrkdwn` text object using Slack's own syntax, and a `markdown` block using standard Markdown.

Choosing the right format makes notifications readable, supports screen readers, prevents payload errors, and keeps dynamic content safe. Check the documentation for the specific method and Slack SDK version in use; a field existing in the Web API does not guarantee every method or every SDK version exposes a corresponding setter.

## 1. Distinguishing Message Content and Structure

A message sent via the Slack Web API can use one of these primary approaches:

| Delivery Approach | Purpose | How Slack Renders It |
|---|---|---|
| `text` | Simple text content or text using Slack `mrkdwn` | Primary body if `blocks` is absent; can serve as fallback when `blocks` is present |
| `blocks` | Build structured layouts with Block Kit such as header, section, context, divider, actions | Slack renders each block by its type and supported fields |
| `markdown_text` | Send a standard Markdown string via a top-level parameter on supported methods | Slack interprets the Markdown string into message content |

Do not send `text`, `blocks`, and `markdown_text` simultaneously as three competing bodies. For `chat.postMessage`, `chat.postEphemeral`, and `chat.update`, current method documentation states that `markdown_text` is not used together with `text` or `blocks`. If a multi-part layout is needed, use `blocks`; if only a Markdown passage is needed, consider `markdown_text` when both the endpoint and SDK support it.

## 2. `text`: Top-Level Content and Fallback

With `chat.postMessage`, if `blocks` is not provided, the `text` field is the main body of the message. Slack can process `mrkdwn` formatting in this string by default. Example:

```json
{
  "channel": "C0123456789",
  "text": "*Billing alert*\nCurrent error rate: `8.4%`. See <https://internal.example/metrics|dashboard>."
}
```

Common Slack `mrkdwn` syntax:

| Syntax | Result |
|---|---|
| `*content*` | Bold text |
| `_content_` | Italic text |
| `~content~` | Strikethrough |
| `` `code` `` | Inline code |
| Three backticks | Multi-line code block |
| `> content` | Blockquote |
| `<https://example.com|View page>` | Labeled link |
| `<@U0123456789>` | Mention a user by Slack user ID |
| `<#C0123456789>` | Link to a channel by ID |

Slack `mrkdwn` was inspired by Markdown but has its own syntax. For instance, bold uses a single `*` on each side; links typically use `<URL|label>`; lists in app-published text do not have dedicated list parsing like standard Markdown, so they are usually presented as lines with bullet markers inside the string.

### `text` When a Message Has `blocks`

When `blocks` is present, Slack renders the layout from the block array. The top-level `text` field serves as fallback content for notifications and accessibility. Because screen readers read the top-level `text` by default rather than traversing every inner block, pick one of two approaches:

- Provide a summary `text` that still contains all essential information users need to understand and act.
- If you do not want to maintain a separate summary, omit `text` and let Slack attempt to generate readable text from supported blocks.

Example:

```json
{
  "channel": "C0123456789",
  "text": "[PRODUCTION] billing-service has an elevated error rate; on-call needs to check the dashboard and incident.",
  "blocks": [
    {
      "type": "header",
      "text": {"type": "plain_text", "text": "Billing alert"}
    },
    {
      "type": "section",
      "fields": [
        {"type": "mrkdwn", "text": "*Service*\nbilling-service"},
        {"type": "mrkdwn", "text": "*Environment*\nproduction"},
        {"type": "mrkdwn", "text": "*Error rate*\n8.4%"},
        {"type": "mrkdwn", "text": "*Status*\nInvestigating"}
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Open <https://internal.example/incident/INC-842|incident INC-842> to view timeline and owner."
      }
    }
  ]
}
```

The `text` field is not required to be a full copy of the entire `blocks` JSON. It should be a standalone, understandable summary and avoid sensitive data that notification recipients are not authorized to view.

## 3. Text Objects in Block Kit: `plain_text` and `mrkdwn`

Block Kit uses text objects across many blocks and elements. A text object has a `type` field specifying how content is interpreted.

### `plain_text`

`plain_text` displays text without interpreting Slack formatting syntax. Use it when content consists of labels, names, statuses, or user-entered data needing no markup.

```json
{
  "type": "section",
  "text": {
    "type": "plain_text",
    "text": "Job completed"
  }
}
```

Some Block Kit fields accept only `plain_text`, such as header text and button labels. Check the specification for the block or element rather than assuming every text field supports `mrkdwn`.

### `mrkdwn`

`mrkdwn` enables Slack's formatting syntax inside a text object. Example:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Deployment completed*\nVersion: `2.8.1`\nEnvironment: _staging_"
  }
}
```

A `mrkdwn` text object can have a `verbatim` attribute. When `verbatim` is `true`, Slack skips certain automatic conversions of URLs, channel names, and some mentions into links; explicitly written parsing syntax can still work. When `verbatim` is omitted, default behavior allows this automatic processing.

Text object length limits depend on the specification—commonly up to 3,000 characters for the `text` field. Do not cram a long log into one section; shorten the content or split across suitable blocks.

## 4. `blocks`: Structured Layouts with Block Kit

`blocks` is an array of blocks, each having a `type` and its own fields. A message can combine header, section, context, divider, image, actions, or other blocks supported on message surfaces.

Example alert layout:

```json
{
  "channel": "C0123456789",
  "text": "[STAGING] billing-service release completed.",
  "blocks": [
    {
      "type": "header",
      "text": {"type": "plain_text", "text": "Deployment completed"}
    },
    {"type": "divider"},
    {
      "type": "section",
      "fields": [
        {"type": "mrkdwn", "text": "*Service*\nbilling-service"},
        {"type": "mrkdwn", "text": "*Version*\n2.8.1"},
        {"type": "mrkdwn", "text": "*Environment*\nstaging"},
        {"type": "mrkdwn", "text": "*Result*\nSuccess"}
      ]
    },
    {
      "type": "context",
      "elements": [
        {"type": "mrkdwn", "text": "Deployed by: <@U0123456789> · Pipeline #842"}
      ]
    }
  ]
}
```

### When to Use Blocks

- Need to highlight headers, statuses, or key metrics.
- Need to arrange multiple data fields into a scannable layout.
- Need to add buttons, select menus, or interactive actions.
- Need to combine text, images, context, and dividers.
- Need to reuse message templates across multiple event types.

Each block and element has its own limits on count, length, text object type, and supported surfaces. Message surfaces also limit the total number of blocks. Check the Block Kit reference and use Block Kit Builder to preview layouts before release.

### Markdown Block `type: markdown`

In addition to `mrkdwn` text objects, Block Kit currently provides a dedicated block with `type` set to `markdown`. This block accepts standard Markdown, which is useful when the application already has complete Markdown content—for instance, output generated by another system or model.

```json
{
  "channel": "C0123456789",
  "blocks": [
    {
      "type": "markdown",
      "text": "# Deployment report\n\n**Result:** Success\n\n- Service: `billing-service`\n- Version: `2.8.1`\n- Environment: staging\n\n[View pipeline](https://internal.example/pipelines/842)"
    }
  ]
}
```

The Markdown block supports constructs such as headings, lists, tables, links, code fences, and task lists per Slack's specification. The combined content of all Markdown blocks in one payload is limited to 12,000 characters. `block_id` on Markdown blocks is currently ignored and not retained. Do not confuse `type: markdown` with text object `type: mrkdwn`: they have different syntax, purposes, and limits.

## 5. `markdown_text`: Top-Level Markdown Parameter

`markdown_text` is a dedicated parameter on certain Slack methods. Its value is a standard Markdown string—not a text object and not a block. Example payload for a supporting method:

```json
{
  "channel": "C0123456789",
  "markdown_text": "# Production alert\n\n**Severity:** High\n\n- Service: `billing-service`\n- Error rate: 8.4%\n\n[View incident](https://internal.example/incident/INC-842)"
}
```

For methods where documentation specifies that `markdown_text` must not be combined with `text` or `blocks`, send only one of those forms. Sending both can cause Slack to return a `markdown_text_conflict` error. This field has a 12,000-character limit per current method documentation.

### Not Every Method Supports It

Parameter support depends on the method. Current Slack documentation lists `markdown_text` on methods such as `chat.postMessage`, `chat.postEphemeral`, `chat.update`, and streaming methods like `chat.startStream`/`chat.appendStream`. Other methods may only support `text`, `blocks`, or dedicated fields. With Incoming Webhooks, follow the webhook schema and use `text`/`blocks` supported by webhook docs; do not assume the Web API `markdown_text` parameter is accepted.

For streaming, `chat.startStream` opens a stream and `chat.appendStream` appends content to it. `chat.appendStream` accepts either `markdown_text` or `chunks`; do not pass both in the same request. Stream content length and lifetime limits apply across the entire stream, not only per append call.

Note that Slack's general formatting guide highlights `markdown_text` in the streaming context, while individual method references for some message-posting methods also list this parameter. Because documentation and platform capabilities can evolve by method, treat the API reference for the exact endpoint you are calling as the final authority.

## 6. Distinguishing the Three Markdown Forms in Slack

Similar names easily cause confusion:

| Component | Position in Payload | Syntax | Purpose |
|---|---|---|---|
| `mrkdwn` | `type` of a text object in a block; or default formatting of `text` in some methods | Slack-specific, e.g. `*bold*`, `<URL|label>`, `<@USER_ID>` | Format individual text objects or traditional message text |
| `markdown` block | An element inside the `blocks` array with `type: "markdown"` and `text` | Standard Markdown | Render a complete Markdown section within Block Kit |
| `markdown_text` | Top-level parameter on supporting methods | Standard Markdown | Send Markdown content directly without building a blocks array |

Example expressing the same idea in all three ways:

```text
Slack mrkdwn text object:
*Billing alert*\nSeverity: `High`\n<https://internal.example/metrics|View dashboard>

Markdown block or markdown_text:
# Billing alert

**Severity:** High

[View dashboard](https://internal.example/metrics)
```

Do not convert syntax mechanically. If the source content is already standard Markdown, consider a Markdown block or `markdown_text` when the method supports it. If an interactive layout is needed, use Block Kit with `plain_text`/`mrkdwn` text objects and corresponding elements.

## 7. Using the Slack Java SDK to Build Content

The Slack Java SDK provides request builders for the Web API and typed models for Block Kit. Common usage with simple text:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text("*Billing alert*\nCurrent error rate: `8.4%`."));

if (!response.isOk()) {
    // Classify response.getError() and log safely.
}
```

### Building Blocks with Typed Models

For Block Kit, the SDK offers helpers such as `plainText()`, `markdownText()`, `section()`, `header()`, `divider()`, and `asBlocks()`. Example:

```java
import static com.slack.api.model.block.Blocks.*;
import static com.slack.api.model.block.composition.BlockCompositions.*;

ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .blocks(asBlocks(
        header(h -> h.text(plainText("Billing alert"))),
        section(s -> s.text(markdownText("*Severity:* `High`"))),
        divider(),
        section(s -> s.text(plainText("On-call team is investigating.")))
    )));
```

In this example, the Java helper `markdownText("...")` builds a `MarkdownTextObject` with `type: "mrkdwn"` inside Block Kit. It does **not** mean the request is sending the top-level `markdown_text` parameter. The helper name and the API parameter name look similar, yet they generate different JSON.

### Using `blocksAsString()` When Layout Comes from Templates

The SDK also has a `blocksAsString(String)` setter to pass a pre-serialized JSON array of blocks. This fits layouts loaded from controlled templates or configuration files. Validate the JSON, check against the schema, and never concatenate untrusted content directly into JSON strings.

### Using the `markdown_text` Parameter with the Java SDK

The Web API may support `markdown_text` while a particular SDK version's builder might not expose a corresponding setter. Before writing `.markdownText(...)`, inspect `ChatPostMessageRequest` or the method's request class in the exact pinned version of `slack-api-client`. Do not confuse the `markdownText()` helper used to create a `MarkdownTextObject` inside blocks with a request-level setter.

If your SDK version's request builder includes that top-level field, use the SDK-provided setter and pass only `markdown_text`. If not, consider upgrading the SDK to a supporting version or calling the endpoint via an HTTP client with a JSON body and `Authorization: Bearer ...`; when calling HTTP directly, still handle `ok` responses, API errors, rate limits, and timeouts as usual.

## 8. Length and Count Limits

Limits depend on field and block types. Key thresholds to remember:

| Component | Limit / Practice |
|---|---|
| Top-level message `text` | Keep around 4,000 characters or shorter for readability; very long content may be split or truncated |
| Very long top-level `text` | Slack may truncate beyond 40,000 characters |
| `markdown_text` | Up to 12,000 characters per current method reference |
| Text object in Block Kit | `text` field commonly limited to 3,000 characters; check each block/element |
| Markdown block | Combined Markdown blocks in a single payload up to 12,000 characters |
| `blocks` | Message surfaces cap block counts; check current Block Kit limits and per-block limits |

Do not send stack traces, full logs, or multi-page reports in a single message. Summarize the event, display key metrics, and link to a dashboard, log viewer, or ticket with appropriate access controls.

## 9. Escaping Dynamic Data and Avoiding Unintended Mentions

Slack uses `&`, `<`, and `>` to control certain parsing behaviors inside text objects. When inserting data from users or external systems into `mrkdwn`, escape these characters to `&amp;`, `&lt;`, and `&gt;` unless they are meant to be parsed.

For example, user input such as `@here please check` should not automatically become a channel-wide mention simply because the application concatenated it into a message. Sequences like `<!here>`, `<!channel>`, `<@USER_ID>`, or `<#CHANNEL_ID>` can trigger mentions or links. Use `plain_text` for data needing no markup, or escape and explicitly control permitted mentions.

Practical rules:

- Prefer `plain_text` for customer names, user-entered titles, transaction IDs, and unformatted content.
- Use `mrkdwn` only for application-controlled content or properly escaped text.
- Generate mentions only from verified Slack user IDs when the business workflow genuinely needs to notify that person.
- Never assemble JSON by manual text substitution; use object models or serializers.
- Validate URLs, link text, and sensitive data before placing them in messages.

## 10. Choosing Formats by Method

| Method / Mechanism | `text` | `blocks` | `markdown_text` | Notes |
|---|---|---|---|---|
| `chat.postMessage` | Yes | Yes | Yes in current method reference | `markdown_text` cannot accompany `text` or `blocks`; `text` acts as fallback when using blocks |
| `chat.postEphemeral` | Yes | Yes | Yes in current method reference | Visible only to the specified user; content is not persistent |
| `chat.update` | Yes | Yes | Yes in current method reference | Updates eligible messages only; cannot update ephemeral messages |
| `chat.startStream` | Per stream schema | Possible via `chunks` | Yes | Opens a streaming conversation |
| `chat.appendStream` | Not used as a new message | Possible via `chunks` | Yes | Requires `markdown_text` or `chunks`; never send both at once |
| Incoming Webhooks | Yes | Yes | Do not assume supported | Follow webhook schema; use `text` and `blocks` |

This table is a guide to reading the current API reference and does not replace specific method docs or SDK version checks. An SDK may lag behind API schema additions; inspect request classes, models, and release notes before adopting new fields.

## 11. Testing Content Before Release

A JSON-valid message is not guaranteed to render properly or remain accessible. Test the following scenarios:

- Simple `text`, `mrkdwn`, and line breaks render as expected.
- `plain_text` does not interpret markup; `mrkdwn` properly renders links, code, and mentions.
- Block Kit structure is valid, uses the right text object type per block, and stays within limits.
- Markdown blocks render standard Markdown such as headings, lists, tables, and code fences.
- `markdown_text` is sent only to supporting methods and never combined with `text`/`blocks` when disallowed.
- Fallback `text` contains enough key details for notifications and screen readers, or is intentionally omitted so Slack derives readable text from blocks.
- Dynamic content containing `&`, `<`, `>`, mention strings, special-character URLs, and Unicode does not corrupt formatting.
- Test character and block count limits; handle `invalid_blocks`, `msg_blocks_too_long`, `markdown_text_conflict`, or equivalent errors.
- Check API `ok` responses and verify logs do not leak tokens or sensitive data.

In Java unit tests, inspect JSON serialized from models to verify `type`, `text`, `blocks`, and fallback fields. In integration tests, post to a sandbox workspace/channel and inspect results in a Slack client or Block Kit Builder. Never use production channels to test malformed payloads or mass mentions.

## 12. Quick Decision Workflow

1. If only a single sentence or a few lines are needed, use top-level `text`.
2. If a layout, multiple fields, buttons, or interactivity are needed, use `blocks`.
3. If content is standard Markdown and needs no interactive layout, consider a Markdown block or `markdown_text` when supported by the method.
4. When using Block Kit text objects, choose `plain_text` for unformatted text and `mrkdwn` for Slack syntax.
5. When using the Java SDK, distinguish `markdownText()` (creating a text object) from `markdown_text` (request parameter); verify setters in your dependency version.
6. Check fallback/accessibility, length limits, dynamic data escaping, and preview before release.

Choosing the right formatting does more than improve aesthetics. It keeps messages readable across devices, gives screen readers proper context, prevents user data from triggering unintended mentions, and keeps the application from relying on parameters unsupported by a method or SDK.

## References

- [Slack: chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: chat.postEphemeral](https://docs.slack.dev/reference/methods/chat.postEphemeral/)
- [Slack: chat.update](https://docs.slack.dev/reference/methods/chat.update/)
- [Slack: Formatting message text](https://docs.slack.dev/messaging/formatting-message-text/)
- [Slack: Markdown block](https://docs.slack.dev/reference/block-kit/blocks/markdown-block/)
- [Slack: Text object](https://docs.slack.dev/reference/block-kit/composition-objects/text-object/)
- [Slack Java SDK: Composing messages](https://docs.slack.dev/tools/java-slack-sdk/guides/composing-messages/)
