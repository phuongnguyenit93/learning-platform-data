# Escaping `&`, `<`, `>`, and User-Supplied Data

In the `SUPPORT_NOTIFICATION_SLACK` module, Java/Spring applications often include data from logs, forms, tickets, or business services inside Slack notifications. When content is parsed by Slack as `mrkdwn`, certain sequences have special meaning: `<` can start a mention, channel reference, or link syntax; `>` closes that syntax; `&` starts an entity. If untrusted data is inserted verbatim into a notification, Slack may interpret part of the data as formatting or mention markup.

The fundamental rule is to escape three special characters before inserting untrusted data into `mrkdwn` text:

| Original Character | Form to Send in `mrkdwn` | Reason |
| --- | --- | --- |
| `&` | `&amp;` | Prevent Slack from misinterpreting an ampersand-prefixed sequence as an entity |
| `<` | `&lt;` | Prevent creating mention, channel, link, or special command syntax |
| `>` | `&gt;` | Prevent closing or distorting special syntax |

Slack accepts these escaped forms in text content and renders the corresponding characters. There is no need to escape every Unicode character or turn the entire content into HTML. The rule above applies to data placed into a Slack `mrkdwn` context.

## Why Does Untrusted Data Need Escaping?

Slack `mrkdwn` uses angle brackets for several syntax forms:

```text
<@U0123456789>                 mention a user
<#C0123456789>                 reference a channel
<https://example.com|Runbook>  labeled link
<!here>                        mention active members in channel
```

Suppose a user submits the following content in a support form:

```text
Issue at <https://attacker.example|open guide> & needs check > now
```

If the application concatenates this string verbatim into `mrkdwn`, Slack may parse the segment starting with `<` as a link. Similarly, data looking like `<@U...>` or `<!here>` can trigger unintended mentions. Escaping prevents input data from becoming Slack syntax.

The following example shows the transformation:

```text
Raw:      <@U0123456789> & status > threshold
Escaped:  &lt;@U0123456789&gt; &amp; status &gt; threshold
```

The escaped content is treated as display text rather than mention syntax. If the business logic genuinely needs to mention someone or create a link, the application must construct the syntax intentionally from a verified ID or URL, never taking raw syntax from user input.

## Escaping Function for Slack `mrkdwn` in Java

You can use `String.replace` in order: escape `&` first, then escape `<` and `>`. This order avoids re-escaping the `&` character newly created in `&lt;` or `&gt;` within the same call.

```java
public final class SlackMrkdwnEscaper {
    private SlackMrkdwnEscaper() {}

    public static String escape(String raw) {
        if (raw == null) {
            return "";
        }

        return raw
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
```

Example usage when building alert content:

```java
String serviceName = SlackMrkdwnEscaper.escape(event.serviceName());
String userMessage = SlackMrkdwnEscaper.escape(event.description());

String text = "*Service:* " + serviceName
    + "\n*Details:* " + userMessage;
```

The `*` and `\n` markers in the example are formatting intentionally created by the application. Only dynamic values taken from the event are escaped. Do not escape the entire `text` after concatenation, because doing so would turn `<`, `>`, and `&` inside intentional Slack syntax into plain text.

This function takes a raw string and should only be called once at the boundary where data enters `mrkdwn`. If called again on an already-escaped string, `&` in `&lt;` becomes `&amp;lt;`, causing double-escaping. Use clear function naming and type conventions to avoid mixing raw strings with escaped strings.

## Slack `mrkdwn` Escaping Differs from JSON Serialization

These two steps solve two different problems:

1. **Slack escaping:** protects `mrkdwn` semantics by converting `&`, `<`, and `>` in untrusted data to `&amp;`, `&lt;`, and `&gt;`.
2. **JSON serialization:** ensures strings are validly represented in JSON, such as double quotes, backslashes, and newline characters.

When sending via Incoming Webhooks or Web API, escape data for the Slack context first, then use a JSON library such as Jackson to serialize the payload. A JSON serializer does not prevent Slack from interpreting `<@U...>` as a mention; conversely, Slack escaping does not replace JSON serialization.

Example with Jackson:

```java
String safeDescription = SlackMrkdwnEscaper.escape(event.description());
String message = "*Details:* " + safeDescription;

Map<String, Object> payload = Map.of("text", message);
String json = objectMapper.writeValueAsString(payload);
```

Do not build JSON manually by string concatenation. Data containing quotes or newlines can corrupt the payload if not serialized properly.

## Prefer `plain_text` When Displaying Arbitrary Content

If user-supplied data needs to be displayed verbatim without Slack formatting, use a text object with `type: "plain_text"` in Block Kit. `plain_text` does not interpret `mrkdwn` syntax, making it suitable for names, titles, free-form input, or log snippets that may contain special characters.

Example of a section block with plain text content:

```json
{
  "type": "section",
  "text": {
    "type": "plain_text",
    "text": "User input: <@U0123456789> & status > threshold"
  }
}
```

In this block, the data is placed in a `plain_text` field, so a string resembling mention syntax is still treated as text content. For fields that require formatting such as bold labels, links, or intentional mentions, use `mrkdwn` and escape dynamic parts before concatenation.

Not every position in Block Kit accepts both text object types. Check the schema of the specific block: for example, `header` requires `plain_text`, while `section` can use `plain_text` or `mrkdwn`. Choose the type matching the display goal and block schema.

## Dynamic Data in Intentional Mentions and Links

There are cases where the application wants to generate a real mention or link. In those cases, Slack syntax must be constructed from trusted sources:

- Mention: obtain `user_id` from a Slack event or authenticated API, then build `<@USER_ID>` in an application-managed template section.
- Channel reference: use a verified channel ID to build `<#CHANNEL_ID>` if you want to display a channel reference.
- Link: use a URL validated against application policy; escape the display label if the label contains dynamic data.

Example creating a mention from a trusted ID and escaping user-entered details:

```java
String trustedMention = "<@" + validatedSlackUserId + ">";
String safeDetails = SlackMrkdwnEscaper.escape(userProvidedDetails);

String text = trustedMention + " please check: " + safeDetails;
```

Do not accept a string like `<@U0123456789>` from a user and append it directly into `mrkdwn` intending a mention. Verify identity and ID via Slack, then construct markup at the application layer. If a real mention is not needed, escape the entire value or use `plain_text`.

Similarly, do not place an arbitrary URL into `<URL|label>` syntax without checking scheme and host against business requirements. Untrusted data may contain spoofed links or characters that alter how Slack parses markup.

## Notes on Other Formatting Characters

Escaping `&`, `<`, and `>` protects special characters in Slack syntax, but it does not turn every `mrkdwn` string into plain text. Slack also uses `*`, `_`, `~`, and backticks for bold, italic, strikethrough, and code. If untrusted content contains these markers, it can alter how surrounding text is presented.

Therefore:

- For free-form content that must display verbatim, prefer `plain_text`.
- For content that must be embedded into `mrkdwn`, escape `&`, `<`, and `>` per Slack rules and design templates so untrusted data is isolated.
- Do not assume backslashes or generic HTML escaping will disable all `mrkdwn` syntax.
- Do not allow users to supply a complete `mrkdwn` block if the application lacks explicit requirements and controls.

Do not use `StringEscapeUtils.escapeHtml4` as a default replacement. HTML has many entities and rules different from Slack `mrkdwn`; encoding additional characters such as quotes can alter displayed content. Use a small escape function covering the exact three characters Slack requires for `mrkdwn` text.

## Testing the Escaping Function

Test single characters, combinations, empty strings, nulls, and data resembling Slack syntax. Example with JUnit:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class SlackMrkdwnEscaperTest {
    @Test
    void escapesSlackSpecialCharacters() {
        assertEquals(
            "&amp; &lt;tag&gt;",
            SlackMrkdwnEscaper.escape("& <tag>"));
    }

    @Test
    void preventsUserInputFromBecomingMentionMarkup() {
        assertEquals(
            "&lt;@U0123456789&gt;",
            SlackMrkdwnEscaper.escape("<@U0123456789>"));
    }

    @Test
    void escapesAmpersandBeforeOtherCharacters() {
        assertEquals(
            "&amp;lt;",
            SlackMrkdwnEscaper.escape("&lt;"));
    }

    @Test
    void handlesNullAndEmptyInput() {
        assertEquals("", SlackMrkdwnEscaper.escape(null));
        assertEquals("", SlackMrkdwnEscaper.escape(""));
    }
}
```

Besides unit tests, run integration tests in a test workspace to confirm that input strings containing `<@...>`, `<!here>`, `<https://...>`, and `&` render as ordinary text when escaped. Test `plain_text` blocks separately to ensure user content does not trigger mentions or links. Do not use real accounts or sensitive data in test fixtures.

## Implementation Principles

- Treat all content from users, external logs, and other services as untrusted data.
- Before placing data into `mrkdwn`, escape `&`, `<`, and `>` in the proper order.
- Escape dynamic values, not the entire template that already contains Slack markup.
- Do not mix raw strings and escaped strings; avoid calling escape twice.
- Serialize JSON using Jackson or an equivalent library after preparing Slack content.
- Prefer Block Kit `plain_text` for arbitrary data that must be displayed verbatim.
- Only generate mentions, channel references, or links from verified IDs/URLs and application-controlled markup.
- Test escaping, JSON serialization, and how Slack renders content in a test workspace.

Separating untrusted data from Slack syntax preserves accurate alert content, avoids unintended mentions, and limits users' ability to control notification presentation. In Java/Spring applications, escape for the `mrkdwn` context, serialize JSON separately, and prefer `plain_text` when formatting is not needed.
