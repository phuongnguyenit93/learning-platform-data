# Bold, Italic, Code, Blockquotes, and Line Breaks

## Slack Uses Its Own mrkdwn Syntax

Slack messages can use formatting syntax to highlight key information, separate content, and help recipients scan alerts faster. However, Slack `mrkdwn` syntax has several differences from Markdown commonly used in documentation or GitHub. You should not take standard Markdown syntax as-is and assume Slack will render it identically.

In Java/Spring systems, content is usually sent via `chat.postMessage` or placed in Block Kit text objects. When sending via Web API, the `text` field is typically processed by Slack as `mrkdwn` by default. In Block Kit, you must explicitly choose `type: "mrkdwn"` when formatting is desired; `type: "plain_text"` displays plain text.

```mermaid
flowchart LR
    A[Business data] --> B[Java formatter]
    B --> C[Slack text or Block Kit]
    C --> D[Slack mrkdwn parser]
    D --> E[Message displayed in channel]
```

The formatter should be responsible for turning business data into structured content. Do not let individual services concatenate Slack syntax in their own ad-hoc ways, as that easily leads to inconsistent messages, broken line breaks, or accidental unintended mentions.

## Basic Formatting Syntax

Slack `mrkdwn` supports a simple set of syntax. The table below summarizes common usages:

| Purpose | Slack Syntax | Rendered Example |
|---|---|---|
| Bold | `*content*` | Urgent alert (bold text) |
| Italic | `_content_` | Pending (italic text) |
| Strikethrough | `~content~` | Cancelled (strikethrough) |
| Inline code | `` `content` `` | `HTTP 429` |
| Code block | Three backticks opening and closing the block | Multi-line block, whitespace preserved |
| Blockquote | `> content` at start of line | A paragraph rendered as a quote |
| Line break | Newline character in text | Content moves to the next line |

Common points of confusion:

- Slack uses a single `*` on each side for bold; standard Markdown `**bold**` is not the preferred `mrkdwn` syntax.
- Slack uses `_` for italic and `~` for strikethrough.
- Do not use HTML such as `<b>` or `<i>` to format content; Slack is not a general-purpose HTML browser.
- Code syntax uses backticks. Content inside code is not processed as normal `mrkdwn` syntax.
- Do not assume all Markdown features such as `#` headings, Markdown tables, or nested lists are supported verbatim by Slack. When a clear layout is needed, use Block Kit.

### Bold and Italic

Bold is suitable for status labels or severity levels; italic is suitable for secondary notes. Do not format the entire message in bold, as that removes emphasis.

Example content sent in the `text` field:

```text
*Ticket SUP-4821 requires attention*
Severity: *P1 - Critical*
Status: _Waiting for assignee_
```

For alerts, keep critical fields easy to scan: title, severity, object ID, assignee, and action link. Formatting only aids readability; it does not replace providing accurate information.

### Inline Code and Code Blocks

Inline code is well suited for presenting error codes, field names, technical IDs, or short configuration values:

```text
Request failed with code `missing_scope`.
Retry after `Retry-After: 30` seconds.
```

Code blocks are suitable when sending multiple log lines or a short configuration snippet. Use three backticks to open and close the block:

````text
Error calling Slack API:
```
POST /api/chat.postMessage
HTTP 200
{"ok":false,"error":"not_in_channel"}
```
````

Inside a code block, Slack displays content as code text; do not expect `*bold*`, mentions, or links to be processed as regular content. Do not send long logs or logs containing sensitive data to a channel. Filter out tokens, webhook URLs, emails, customer data, and secret fields before formatting logs.

### Blockquotes and Line Breaks

The `>` character at the start of a line creates quote styling. Use it when separating information quoted from a source system or a short note:

```text
> Customer is waiting for a response from support.
Source: Ticket SUP-4821
```

Newline characters in strings sent to Slack create new lines in the message. In Java, use `\n` in strings or text blocks to represent newlines. Do not concatenate fields without separators, as Slack may render them as one hard-to-read paragraph.

Example:

```java
String text = "*Ticket SUP-4821 requires attention*\n"
    + "Severity: *P1*\n"
    + "Status: Waiting for assignee\n"
    + "Open ticket: <https://support.example.com/tickets/SUP-4821|View details>";
```

When using Java text blocks, newlines in the content are also preserved according to Java's rules. Check the final string in unit tests to avoid extra blank lines or lost newline characters during data conversion.

## Links, Mentions, and Slack References

Slack `mrkdwn` has special syntax for links and certain Slack entities. It is not HTML anchor tags or Markdown link syntax like `[label](url)`.

### Labeled Links

To create a labeled link, use the `<URL|label>` form:

```text
<https://support.example.com/tickets/SUP-4821|Open ticket SUP-4821>
```

Build URLs from validated data and restrict allowed hostnames. Do not put arbitrary user-entered URLs directly into messages without validation, especially when notifications may be trusted by many members.

### User and Channel Mentions

User mentions use Slack user IDs:

```text
<@U012ABCDEF> please check ticket SUP-4821.
```

Channel references use channel IDs:

```text
Discuss further in <#C0123456789>.
```

Do not use display names or channel names in place of IDs in mention syntax. IDs are more stable than names and allow Slack to resolve the exact target. The system should obtain IDs from configuration or verified Slack data.

Broad mentions use special syntax `<!here>` and `<!channel>` and can disrupt many people. Use them only when there is a clear operational reason and recipients are chosen according to policy. For routine alerts, mention the specific group or assignee if needed, or post to the channel without generating a broad notification.

### Auto-Links and Untrusted Data

Slack can automatically detect URLs in text. When a clear label is needed, use labeled link syntax. If dynamic data contains special characters or strings resembling Slack syntax, the formatter must handle them carefully to avoid turning data into unintended mentions or links.

Slack `mrkdwn` requires escaping certain special characters in regular text:

| Character to Display Literally | Escaped Form |
|---|---|
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |

For example, if a user-entered ticket title is `A < B & C > D`, escape those characters before inserting into `mrkdwn`. Do not arbitrarily HTML-escape the entire string; only handle the characters Slack requires and ensure intentional URLs/links or mention syntax are built separately.

A simple Java helper to escape plain text:

```java
static String escapeSlackText(String value) {
    if (value == null) {
        return "";
    }
    return value
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
```

Replacement order matters: escape `&` first so that `&lt;` and `&gt;` sequences produced afterward are not escaped a second time. This helper only handles the three special characters Slack requires escaping; it does not neutralize formatting markers like `*`, `_`, `~`, or backticks. For arbitrary input data, prefer placing values inside a Block Kit `plain_text` text object. If insertion into `mrkdwn` is unavoidable, apply field-specific validation/normalization rules and do not treat this helper as a complete escaper. Do not apply this helper directly to an entire `mrkdwn` string that already contains intentionally constructed link or mention syntax.

## Formatting in Block Kit

When a message requires multiple parts, sections, context, buttons, or a clear layout, use Block Kit instead of simulating layout with multiple spaces or Markdown tables.

In Block Kit, text objects typically use one of two types:

- `mrkdwn`: Slack parses `mrkdwn` formatting syntax.
- `plain_text`: Slack displays plain text without processing `mrkdwn` syntax.

Abbreviated payload example:

```json
{
  "text": "Ticket SUP-4821 requires attention",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Ticket SUP-4821 requires attention*\nSeverity: *P1*"
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "plain_text",
          "text": "Status: Open"
        },
        {
          "type": "mrkdwn",
          "text": "Assignee: <@U012ABCDEF>"
        }
      ]
    }
  ]
}
```

The top-level `text` field serves as fallback content and is useful for notifications or clients that do not render full blocks. Write concise fallback content that still conveys the main event. Not every text property in Block Kit supports the same type; follow the schema of each block and its corresponding text object.

### Choosing mrkdwn vs. plain_text

| Case | Recommended | Reason |
|---|---|---|
| Title with bold text, links, or mentions | `mrkdwn` | Needs Slack to process formatting syntax |
| User name or value from external data | `plain_text` if formatting is not needed | Prevents input string from being interpreted as `mrkdwn` syntax |
| Identifier or short status | `plain_text` or inline code in `mrkdwn` | Choose based on display requirements |
| Description paragraph with links and emphasis | `mrkdwn` | Needs labeled links or bold/italic |

When untrusted data must be placed in `mrkdwn`, escape `&`, `<`, `>` and separately handle formatting markers that may appear in the value. When formatting is unnecessary, `plain_text` is usually simpler and safer.

## Organizing Formatters in Java/Spring

Separate business data from Slack strings. The source service constructs a DTO describing the event; the formatter is responsible for selecting content, escaping data, and building the payload; the Slack gateway simply sends the payload to Slack.

Simple DTO and formatter example:

```java
public record SupportAlert(
    String ticketId,
    String title,
    String severity,
    String ticketUrl
) {}

public class SlackMessageFormatter {
    public String format(SupportAlert alert) {
        if (!alert.ticketId().matches("[A-Z0-9-]{1,32}")) {
            throw new IllegalArgumentException("Invalid ticket ID");
        }
        String safeId = alert.ticketId();
        String safeSeverity = Severity.valueOf(alert.severity()).name();
        URI ticketUrl = trustedTicketUrl(alert.ticketUrl());

        return "*Ticket " + safeId + " requires attention*\n"
            + "Severity: *" + safeSeverity + "*\n"
            + "<" + ticketUrl + "|Open ticket>";
    }
}
```

This is an abbreviated example: `ticketId` is constrained by a pattern, `severity` is mapped via an enum, and `trustedTicketUrl` represents URL validation against a hostname allowlist and HTTPS scheme. The `title` field may contain user-entered content, so it is omitted from the `mrkdwn` string; if display is needed, place it in a Block Kit `plain_text` text object. Do not escape an already-validated URL in a way that breaks link syntax. Also decide which fields are allowed to carry user data so input values cannot create unintended mentions or formatting.

A good formatter should:

- Use consistent rules for title, severity, status, and links across all alerts.
- Escape dynamic data before inserting into `mrkdwn`.
- Only create mentions from verified, intentional Slack IDs.
- Exclude tokens, webhook URLs, or sensitive data from content.
- Keep messages short, structured, and free of broad mentions unless necessary.
- Be independently testable without calling real Slack.

## Complete Alert Content Example

A compact text alert might use:

```text
*Ticket SUP-4821 requires attention*
Severity: *P1 - Critical*
Status: _Open_
Assignee: <@U012ABCDEF>
Error code: `PAYMENT_TIMEOUT`
> Customer is waiting for a response.
<https://support.example.com/tickets/SUP-4821|Open ticket>
```

If the alert needs additional fields such as timestamp, source system, and an open-ticket button, use Block Kit to split into section and action blocks. Whether using `text` or `blocks`, ensure the fallback field still communicates the main event and content does not rely solely on color or formatting.

## Testing Formatting Before Sending

Do not only test that the formatter returns a non-empty string. Test syntax and dynamic data cases that could alter how Slack parses content.

Cases to include in unit tests:

1. Titles containing `&`, `<`, and `>` are escaped accurately.
2. Untrusted data containing `*`, `_`, `~`, or backticks is placed in `plain_text` or handled per policy, without accidentally creating unintended formatting.
3. Error codes are placed in inline code and do not break backticks when input contains that character.
4. URLs only produce links when scheme/hostname are permitted; invalid URLs are rendered as sanitized text or stripped per policy.
5. Mentions are only created from verified Slack user IDs; display name data does not turn into a mention.
6. Newlines are preserved properly without creating unnecessary blank lines.
7. Block Kit JSON is valid, and `mrkdwn` and `plain_text` are chosen appropriately.
8. Fallback `text` remains meaningful when blocks are not displayed.

Test payloads with unit tests and verify rendering in a test workspace using an actual Slack client. A string that looks right in logs does not guarantee identical rendering in Slack, because the Slack parser and each block have their own rules.

## Conclusion

Slack `mrkdwn` provides ways to emphasize, quote, display code, link, and mention in messages. Its syntax differs from standard Markdown: use `*bold*`, `_italic_`, `~strike~`, backticks for code, and `<URL|label>` for links. Keep newlines clear, escape `&`, `<`, `>` in plain values, choose `mrkdwn` or `plain_text` appropriately in Block Kit, and test payloads before sending. A centralized formatter keeps Java/Spring alerts readable, consistent, and prevents input data from accidentally generating unintended syntax or mentions.
