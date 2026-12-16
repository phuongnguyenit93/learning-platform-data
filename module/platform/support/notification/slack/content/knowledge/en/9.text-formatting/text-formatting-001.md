# plain_text, mrkdwn, and Differences from Standard Markdown

When sending Slack notifications from a Java/Spring application, text content can be sent as **plain_text** or **mrkdwn**. These two types determine whether Slack displays the content as plain text or interprets a subset of formatting syntax. **mrkdwn** has a name similar to Markdown, but it only supports its own subset of syntax; you cannot take a standard Markdown document as-is and expect Slack to render it like a Markdown viewer.

Choosing the right text type makes notifications easier to read, prevents unintended links or mentions, and preserves user-supplied data. With Block Kit, each text object must also declare the proper **type** field according to the block type.

## 1. Distinguishing plain_text and mrkdwn

**plain_text** displays content as plain text. Slack does not interpret bold, italic, Slack-style links, or mention syntax. This type is suitable for headers, labels, reference IDs, service names, or content that must be preserved verbatim.

**mrkdwn** allows Slack to interpret a dedicated set of formatting syntax, including emphasis, code, links, and Slack-specific constructs such as user or channel mentions. This type is suitable for notifications containing descriptions, dashboard links, or owner mentions.

| Criterion | plain_text | mrkdwn |
|---|---|---|
| Text rendering | Plain text | Text formatted using Slack syntax |
| Bold/italic/strikethrough | Syntax not interpreted | Has dedicated syntax |
| Inline code and code blocks | Not formatted by syntax | Supports backtick characters |
| Links | Slack link syntax not interpreted | Can use Slack link syntax |
| User/channel mentions | Displays literal string | Can create mentions using Slack IDs |
| User-entered data | Suitable when verbatim display is needed | Requires escaping special characters and controlling mentions |
| Block Kit | Supported in fields that allow plain_text | Supported in fields that allow mrkdwn |

Not every Block Kit text field accepts both types. For example, a Header block requires **plain_text**; a Section block allows **plain_text** or **mrkdwn**. Always check the block schema before constructing a payload.

## 2. Slack mrkdwn Syntax

Slack mrkdwn shares some familiar syntax, but its markers and interpretation differ from standard Markdown.

### 2.1. Text Emphasis

| Purpose | Slack Syntax | Rendered Example |
|---|---|---|
| Bold | Single asterisk on both sides, e.g. `*content*` | **content** |
| Italic | Single underscore on both sides, e.g. `_content_` | *content* |
| Strikethrough | Single tilde on both sides, e.g. `~content~` | ~~content~~ |
| Inline code | Single backtick on both sides, e.g. `content` | Text rendered as code |
| Code block | Three backticks at the start and end of the block | Dedicated code block |

Example notification:

~~~text
*Alert:* service _payment-api_ is currently slow.
Incident ID: `INC-2026-031`
Status: ~In progress~
~~~

Slack interprets these formatting markers according to mrkdwn rules. If the same string is sent as plain_text, the asterisks, underscores, tildes, and backticks are displayed as ordinary characters.

### 2.2. Line Breaks and Lists

Slack mrkdwn supports line breaks inside content. You can use actual newline characters in the string. Slack does not automatically create structured lists like Markdown merely because each line starts with a hyphen or asterisk.

To create a readable list, use bullet characters or leading markers directly:

~~~text
*Remediation steps*
• Check the database
• Verify network connectivity
• Update incident status
~~~

When generating content in Java, use newline characters in the string or let the JSON serializer handle line breaks. Do not assemble JSON manually by inserting raw newline characters inside JSON structures.

### 2.3. Blockquotes and Code

You can use a greater-than sign at the start of a line to present quoted content:

~~~text
> Database connection timeout
> Retry count exceeded
~~~

Use a single backtick for short code snippets:

~~~text
Request ID: `req-8f2a`
~~~

Use three backticks for a code block. In an actual payload, the three backticks must be contiguous at the start and end of the block:

~~~text
```
java -jar support-notifier.jar
```
~~~

Code blocks help Slack display technical content clearly, but they do not replace log length limits or secret scrubbing before sending. Do not put access tokens, passwords, webhook URLs, or personal data inside code blocks.

### 2.4. Links in Slack Syntax

Standard Markdown uses a label in square brackets followed by a URL in parentheses. Slack mrkdwn uses angle brackets and the `|` separator:

~~~text
<https://status.example.com|Open status page>
~~~

If no label is needed, you can send the URL inside angle brackets:

~~~text
<https://status.example.com>
~~~

Slack can also auto-detect URLs in text. When a clear link label is needed, use Slack syntax instead of standard Markdown syntax.

Some non-equivalent examples:

| Standard Markdown | Slack mrkdwn |
|---|---|
| Bold with two asterisks on each side | Bold with one asterisk on each side |
| Link in `[Dashboard](URL)` form | Link in `<URL|Dashboard>` form |
| # Incident report | No corresponding heading syntax |
| - Item | Use bullet characters or leading markers in content |

Do not send raw Markdown link syntax expecting Slack to turn it into a labeled link. Slack may display it as plain text.

### 2.5. Mentioning Users, Channels, and Recipient Groups

Slack mrkdwn provides mention syntax based on Slack-issued IDs:

| Target | Syntax | Meaning |
|---|---|---|
| User | `<@U012ABCDEF>` | Mentions a specific member |
| Channel | `<#C012ABCDEF>` | Displays a link to a channel |
| User group | `<!subteam^S012ABCDEF>` | Mentions a user group |
| Everyone in channel | `<!here>` or `<!channel>` | Can trigger notifications to many members |

Use real IDs obtained from the Slack API or managed configuration. Do not assemble mentions from display names or email addresses. For user groups, use the exact group ID and corresponding Slack syntax.

Mentions such as `<!here>`, `<!channel>`, or `<!everyone>` can notify many people at once. Use them only when truly necessary and permitted by the team's alerting policy. Avoid passing user-entered mention strings directly into a mrkdwn payload.

### 2.6. Emoji

Slack mrkdwn supports emoji shortcodes, for example:

~~~text
:warning: Warning
:white_check_mark: Completed
:information_source: Information
~~~

Emoji shortcodes are Slack's own representation. Do not assume every emoji name from another system exists in Slack. With plain_text, the object can include the **emoji** property to control converting emoji shortcodes into emoji images according to Slack's schema.

## 3. How Standard Markdown Differs from Slack mrkdwn

Markdown is a markup family used by many documentation tools. Slack mrkdwn is a dedicated syntax subset for message bodies and Block Kit. Important differences include:

| Element | Standard Markdown | Slack mrkdwn |
|---|---|---|
| Bold | Two asterisks or two underscores | One asterisk |
| Italic | One asterisk or one underscore | One underscore |
| Strikethrough | Two tildes in many renderers | One tilde |
| Labeled link | Label in square brackets, URL in parentheses | `<URL|label>` |
| Heading | `#` prefix before title | `#` headings not supported; use Header block or suitable formatting |
| List | Hyphens or ordered numbers | Not auto-parsed into Markdown lists; use bullets/characters and newlines |
| Table | Pipe table syntax in many renderers | Markdown tables not supported; use Block Kit or text layout |
| Mention | No standard Slack mention syntax | `<@USER_ID>`, `<#CHANNEL_ID>` |
| Emoji | Renderer-dependent | Has shortcodes such as `:warning:` |
| Code | Backticks and code fences | Backticks and code fences per Slack syntax |

Therefore, Markdown content from READMEs, issues, or internal docs must be converted before sending to Slack if formatting needs to be preserved. Do not only replace bold markers; links, headings, tables, lists, and mentions all need to be handled according to the display goal.

### 3.1. Example of Converting Markdown to Slack mrkdwn

Input Markdown:

~~~text
# Incident: Payment API

**Severity:** Critical

See [Dashboard](https://status.example.com).

- Service: payment-api
- Owner: Linh
~~~

Equivalent Slack mrkdwn:

~~~text
*Incident: Payment API*

*Severity:* Critical

See <https://status.example.com|Dashboard>.

• Service: `payment-api`
• Owner: Linh
~~~

If you want visual hierarchy for a title, use a Header block instead of simulating headings with `#`. If you need a table, consider a Section block with fields or splitting into multiple sections.

### 3.2. Do Not Treat mrkdwn as a Markdown Converter

Slack makes no guarantee that every common Markdown construct will be interpreted. Some Markdown renderers support tables, headings, HTML, or nested lists; Slack mrkdwn is not a full renderer for those features.

If the application receives Markdown from another source, you can build a scoped conversion step:

1. Identify which input syntax the system actually uses.
2. Convert that syntax to Slack mrkdwn or Block Kit.
3. Escape dynamic content provided by users.
4. Validate the payload against the Slack schema.
5. Send a test message and inspect it in a Slack client.

Do not use regex to replace all complex Markdown if the input document contains code fences, nested links, or tables. For rich document needs, converting to structured Block Kit blocks is usually easier to control.

## 4. Using plain_text and mrkdwn in Block Kit

Block Kit uses a **text object** to specify content type. Example `plain_text` object:

~~~json
{
  "type": "plain_text",
  "text": "Deployment completed",
  "emoji": true
}
~~~

`mrkdwn` object:

~~~json
{
  "type": "mrkdwn",
  "text": "*Deployment completed*\nService: `payment-api`",
  "verbatim": true
}
~~~

**plain_text** is suitable for content that should be displayed verbatim. The **emoji** property controls converting emoji shortcodes in plain text according to Slack's capabilities. **mrkdwn** enables Slack formatting syntax. The **verbatim** property in a mrkdwn object controls whether Slack automatically parses certain content such as URLs, channel names, or user names; it does not turn mrkdwn into plain_text and does not disable explicit mrkdwn syntax written in the string.

### 4.1. Section Block Example

A Section block allows `plain_text` or `mrkdwn`:

~~~json
{
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Service:* `payment-api`\n*Status:* :warning: Degraded"
      }
    }
  ]
}
~~~

If the content does not need formatting:

~~~json
{
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "plain_text",
        "text": "Service: payment-api\nStatus: Degraded",
        "emoji": true
      }
    }
  ]
}
~~~

### 4.2. Header Block and Context Block Examples

A Header block requires a `plain_text` text object:

~~~json
{
  "type": "header",
  "text": {
    "type": "plain_text",
    "text": "Production incident",
    "emoji": true
  }
}
~~~

A Context block can use text objects matching its element schema:

~~~json
{
  "type": "context",
  "elements": [
    {
      "type": "plain_text",
      "text": "Incident: INC-2026-031"
    },
    {
      "type": "mrkdwn",
      "text": "<https://status.example.com|Status page>"
    }
  ]
}
~~~

Do not apply one text object type across every block. Check the Block Kit documentation for the specific block type, because some blocks only accept `plain_text` or restrict child element types.

### 4.3. Message Text Outside Block Kit

When calling **chat.postMessage**, an application can send both the top-level **text** field and **blocks**. The `text` field can use mrkdwn by default; the **mrkdwn** parameter on the send method can disable mrkdwn interpretation for that text portion.

Example:

~~~json
{
  "channel": "C012ABCDEF",
  "text": "Deployment completed for payment-api.",
  "mrkdwn": false,
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Deployment completed*\nService: `payment-api`"
      }
    }
  ]
}
~~~

Message-level settings and Block Kit text objects have separate scopes. When formatting is needed inside a block, declare **type: mrkdwn** directly on the corresponding text object. Do not rely on a message-level flag as a substitute for declaring the type on each block.

When a message includes blocks, the top-level **text** field also serves as fallback content for notifications and screen readers. Screen readers often prioritize the top-level `text` field instead of traversing every block. Therefore, provide a meaningful summary sentence, or design block content so that critical information is also present in an appropriate fallback.

## 5. Escaping Dynamic Content and Avoiding Unintended Mentions

A common bug is concatenating user-entered data into a mrkdwn string. Special characters can be interpreted by Slack as links or mentions.

In mrkdwn, escape the following literal characters when inserting dynamic content into formatted text:

| Character | Escaped Form |
|---|---|
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |

Escape the ampersand first, then escape less-than and greater-than signs so you do not double-escape the newly created entities.

For example, user input:

~~~text
Please check <@U012ABCDEF> & <https://evil.example>
~~~

If placed verbatim into mrkdwn, Slack may interpret the angle-bracketed segments as mentions or links. Escape before inserting into mrkdwn text:

~~~text
Please check &lt;@U012ABCDEF&gt; &amp; &lt;https://evil.example&gt;
~~~

Java function example:

~~~java
public final class SlackTextEscaper {
    private SlackTextEscaper() {
    }

    public static String escapeMrkdwn(String value) {
        if (value == null) {
            return "";
        }

        return value
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
~~~

Only escape dynamic data that needs to be displayed literally. Slack syntax intentionally generated by the application, such as user mentions or labeled links, must be built from verified data and must not be escaped if Slack is expected to interpret it.

With **plain_text**, Slack does not interpret mrkdwn syntax. Even so, still use a JSON serializer to encode quotes, backslashes, and newline characters properly for JSON. Plain text does not mean you can concatenate JSON strings by hand.

### 5.1. Controlling Mentions and Notifications

A string containing `<!here>` or `<!channel>` can trigger notifications to many people when interpreted by Slack. Do not place untrusted content into mrkdwn without escaping. If you want to mention a member, retrieve the user ID from a trusted source and generate the mention syntax intentionally.

If you do not want Slack to auto-parse user names or channel names in a mrkdwn object, consider the **verbatim** property. This property controls auto-parsing; it does not replace escaping for untrusted content and does not suppress explicit mention syntax intentionally generated by the application.

## 6. Choosing Text Types for Each Notification Component

An operational notification can combine both types:

- Use `plain_text` for fixed headers, labels, IDs, and strings that must remain literal.
- Use `mrkdwn` for descriptions, labeled links, inline code, and verified mentions.
- Use Block Kit to arrange content into sections, fields, context, and actions.
- Use the top-level `text` field as a clear fallback.
- Escape user-supplied data before inserting into `mrkdwn`.

Example of a complete notification:

~~~json
{
  "text": "Production incident INC-2026-031: payment-api is degraded. View the status page.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Production incident",
        "emoji": true
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Service:* `payment-api`\n*Severity:* :warning: High\n*Incident:* `INC-2026-031`"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "The service is degraded. <https://status.example.com/incidents/INC-2026-031|Open incident details>"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Environment: production"
        }
      ]
    }
  ]
}
~~~

In this example, the header and context use `plain_text` to keep content simple. The sections use `mrkdwn` to emphasize labels, display identifiers in code, and create a labeled link. The top-level `text` field summarizes the content for notifications and accessibility.

## 7. Common Formatting Errors

| Symptom | Cause | Fix |
|---|---|---|
| Double asterisks appear literally | Standard Markdown syntax used | Change to a single asterisk on each side |
| Markdown link does not show expected label | Slack does not use standard Markdown link syntax | Use angle brackets, URL, pipe separator, and label |
| `#` sign does not create a heading | Slack mrkdwn does not support Markdown-style headings | Use a Header block or formatted text |
| Pipe table renders garbled | Slack mrkdwn does not render Markdown tables | Use fields, multiple sections, or line-by-line text |
| Mention does not create a link | Display name used instead of ID syntax | Use mention syntax with a valid user ID or channel ID |
| User-entered content accidentally pings members | Dynamic data inserted raw into mrkdwn | Escape angle brackets and ampersands; control mentions |
| Block Kit returns validation error | Wrong text object type or structure | Check the schema for each block |
| Header block invalid | `mrkdwn` object used in a field accepting only `plain_text` | Switch text object to `plain_text` |
| Rendered content differs from notification alert | Top-level `text` field does not reflect block content | Write meaningful fallback text |
| Emoji shortcode does not convert to emoji | Incompatible text type or `emoji` option | Check `plain_text` and the `emoji` property |

When troubleshooting errors, first identify whether the content is being sent in the top-level `text` field or in a Block Kit text object. Then check the **plain_text/mrkdwn** type, syntax, escaping, and block schema. Do not fix issues by stripping all formatting markers across the string, as that can break valid URLs, code, or mentions.

## 8. Formatting Testing Process

Create a test channel and verify each case:

1. Send the same string as `plain_text` and `mrkdwn` to compare how Slack interprets it.
2. Test bold, italic, strikethrough, inline code, and code blocks.
3. Test labeled links in Slack syntax and compare them against Markdown links.
4. Test mentions using a test user ID and channel ID.
5. Send dynamic content containing less-than signs, greater-than signs, ampersands, quotes, and newlines to verify escaping.
6. Confirm that user-entered mention strings do not trigger unintended notifications.
7. Verify that Header blocks use `plain_text` and Section blocks use the appropriate text object type.
8. Verify fallback text when a message uses Block Kit.
9. Inspect the notification on both desktop and mobile to confirm readable layout.
10. Verify that logs and payloads contain no tokens, webhook URLs, or sensitive data.

You can maintain a set of sample payloads as regression fixtures in the project. When changing the formatter or upgrading the Slack SDK version, resend those payloads to the test channel and compare the rendered output.

## 9. Application Principles

Slack mrkdwn is Slack's own formatting syntax, not full Markdown. Use `plain_text` when content must be displayed verbatim, and use `mrkdwn` when controlled formatting, links, or mentions are needed. With Block Kit, declare the proper type for each text object and provide meaningful fallback text at the message level.

For Java/Spring notifications, convert input Markdown according to a supported syntax subset, escape dynamic data before placing it into `mrkdwn`, and use a JSON serializer to construct payloads. This approach keeps notification content accurate, readable in Slack, and free of unintended mentions or links.

## 10. Official Reference Documentation

- [Formatting message text](https://docs.slack.dev/messaging/formatting-message-text/)
- [Text object](https://docs.slack.dev/reference/block-kit/composition-objects/text-object/)
- [Block Kit blocks](https://docs.slack.dev/reference/block-kit/blocks/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Block Kit Builder](https://app.slack.com/block-kit-builder/)
