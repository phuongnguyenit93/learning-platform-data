# Emoji, Unicode, Vietnamese, and Multilingual Content

Slack notifications may contain accented Vietnamese, multiple languages, emoji, and special characters. To render content consistently, a Java/Spring application must handle text as Unicode from ingestion, normalization, and JSON payload creation through Slack display. Common bugs such as stripped diacritics, replacement boxes, split emoji, or unintended mentions usually stem from processing strings by bytes or UTF-16 code units rather than by the Unicode characters users actually see.

In a Slack notification system, text should be built from validated business data. The formatter must distinguish plain content from Slack `mrkdwn` syntax, preserve Vietnamese diacritics, use emoji purposefully, and produce clear fallback text when clients cannot render full Block Kit layouts.

```mermaid
flowchart TD
    A[Business data and user text] --> B[Validate and normalize Unicode]
    B --> C[Select plain_text or mrkdwn]
    C --> D[Escape dynamic data and control mentions]
    D --> E[Build text, blocks, and fallback]
    E --> F[Encode UTF-8 JSON]
    F --> G[Slack Web API or Incoming Webhook]
    G --> H[Slack renders across devices]
```

## 1. Unicode and UTF-8 in Slack Notifications

Unicode assigns code points to characters across writing systems, including accented Latin scripts such as Vietnamese, CJK characters, and emoji. UTF-8 is an encoding of Unicode code points into bytes. When sending JSON to Slack, the application should use an HTTP client and JSON serializer with proper UTF-8 support, and declare `Content-Type: application/json; charset=utf-8` where appropriate for the client.

Example payload containing Vietnamese:

```json
{
  "text": "Cảnh báo: giao dịch thanh toán đã thất bại. Vui lòng kiểm tra trạng thái trước khi thử lại."
}
```

JSON can represent Unicode characters directly like `Cảnh báo` or via `\uXXXX` escapes. Both representations are equivalent after parser decoding. There is no need to convert all Vietnamese characters into `\u` escapes manually if the serializer handles Unicode properly.

Avoid unnecessary transcoding such as extracting bytes using the machine's default charset and reconstructing strings with another charset. For instance, `new String(bytes)` depends on the environment's default charset if no charset is specified; behavior can differ between development machines and production. Whenever converting bytes, explicitly specify `StandardCharsets.UTF_8`.

```java
import java.nio.charset.StandardCharsets;

byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
```

With Spring `RestClient`, `WebClient`, or the Slack Java SDK, let the message converter or SDK serialize objects to JSON. Never concatenate JSON manually with `+`, because quotes, newlines, backslashes, and Unicode characters require proper JSON escaping.

## 2. Accented Vietnamese and Unicode Normalization

A character seen on screen can sometimes be represented by multiple equivalent Unicode code point sequences. For example, the letter `ế` can be encoded as a single precomposed code point or as `e` combined with a circumflex and an acute accent. Readers see the same character, yet code-point-by-code-point string comparison may yield different results.

Unicode normalization transforms equivalent sequences into a canonical form. For Vietnamese text, NFC is typically the right choice when the application needs consistent comparison, search, keying, or validation. Do not apply NFKC indiscriminately to all content, because compatibility normalization can alter distinctions that certain business workflows need to preserve.

Java provides `java.text.Normalizer`:

```java
import java.text.Normalizer;

public final class TextNormalizer {
    private TextNormalizer() {}

    public static String toNfc(String value) {
        if (value == null) {
            return null;
        }
        return Normalizer.normalize(value, Normalizer.Form.NFC);
    }
}
```

You can normalize user text prior to comparison or indexing. For display content, consider preserving the source text in business records and normalizing the copy used for search or comparison. Never strip Vietnamese diacritics to "avoid font issues"; doing so reduces readability and can make proper names or business terms ambiguous.

Example comparing two Unicode forms:

```java
String first = "ế";
String second = "e\u0302\u0301";

boolean sameAfterNormalization = Normalizer.normalize(first, Normalizer.Form.NFC)
    .equals(Normalizer.normalize(second, Normalizer.Form.NFC));
```

Comparison after NFC returns `true` even when the raw input strings differ under `String.equals`. This helps with lookups and deduplication, though it does not mean the original data must always be overwritten.

## 3. Counting String Length Properly

In Java, `String.length()` returns the number of UTF-16 code units, not the number of visible characters a reader sees. An emoji outside the Basic Multilingual Plane takes two UTF-16 code units. An emoji combined with a skin-tone modifier, zero-width joiner (ZWJ), or variation selector can consist of multiple code points yet render as one symbol.

Example:

```java
String text = "A🙂B";

int utf16Units = text.length();
int codePoints = text.codePointCount(0, text.length());
```

These two counts can differ. `codePointCount` counts Unicode code points and avoids treating a surrogate pair as two separate characters, but it still does not accurately count the grapheme clusters a user perceives as single characters. For example, a family emoji may consist of multiple joined code points rendered as one glyph.

When limiting payload length according to display rules, do not truncate arbitrarily with `substring(0, limit)`. Doing so can slice through a surrogate pair, combining mark, or ZWJ emoji sequence. If truncation must respect user-perceived characters, use a library supporting grapheme clusters such as ICU4J and test against real emoji sequences. At the same time, verify the limits of each Slack field or block, as API limits may be specified by string length rather than rendered glyphs.

## 4. Unicode Emoji and Slack Emoji Shortcodes

Slack can render emoji sent either as direct Unicode characters or as shortcode syntax like `:warning:` and `:white_check_mark:` inside `mrkdwn`-capable content. Both approaches are useful and have distinct characteristics.

| Representation | Example | When to Use |
|---|---|---|
| Direct Unicode | `⚠️`, `✅`, `🚀` | Short content that needs to look natural and readable everywhere |
| Slack shortcode | `:warning:`, `:white_check_mark:`, `:rocket:` | Source code searchability and consistent symbols inside `mrkdwn` |
| Workspace custom emoji | `:team_status:` | Only when the workspace defines that emoji and recipients can view it |

Shortcodes must be recognized by Slack. Custom emoji names exist only in the workspace where they were created; another workspace may lack the same name. For multi-workspace content or text reused outside Slack, provide text wording or common Unicode emoji fallbacks.

Do not use emoji as the sole indicator of status. For example, sending only `🚨` does not identify which system failed or who needs to act. Combine icons with explicit labels:

```text
🚨 [HIGH] Payment PAY-1042 failed in production.
✅ Restored customer-sync service.
⚠️ Notification queue is growing rapidly; worker inspection required.
```

Emoji rendering can vary across operating systems, fonts, and Slack versions. An icon may differ slightly in color or shape; choose common, easily recognizable emoji that are unambiguous in operational contexts.

## 5. Emoji in `plain_text` and `mrkdwn`

Block Kit text objects have two common types:

- `plain_text`: displays text without interpreting `mrkdwn` syntax. Suitable for headers, labels, identifiers, and user data.
- `mrkdwn`: interprets Slack syntax such as emphasis, links, mentions, and emoji shortcodes.

Example of a `section` using both types:

```json
{
  "type": "section",
  "fields": [
    {
      "type": "plain_text",
      "text": "Environment\nproduction"
    },
    {
      "type": "mrkdwn",
      "text": "*Status*\n:warning: Inspection needed"
    }
  ]
}
```

With `plain_text`, Unicode emoji can be placed directly in `text` if needed. With `mrkdwn`, shortcodes or Unicode can be used depending on the content and desired rendering. Do not assume shortcodes are always parsed in every `plain_text` field.

If using the `emoji` property of a text object, follow the Block Kit schema and behavior of that text object type in your API/SDK version. Do not add fields to objects without checking the schema. A valid payload requires accurate `type`, `text`, and supported attributes.

## 6. Combined Emoji, Skin Tones, and ZWJ

Some emoji are not single Unicode code points. They may consist of:

- A base emoji plus a variation selector specifying emoji presentation.
- An emoji plus a skin-tone modifier.
- Two or more emoji joined by a zero-width joiner (ZWJ) to form a composite glyph.
- Flags formed from regional indicator code points.
- Base characters and combining marks forming a single visible grapheme.

For example, a profession or family emoji may span multiple code points. When processing strings, never assume each emoji occupies one Java `char` or one `substring` index.

For operational content, prefer simple, standard emoji when detailed depictions of people or identities are unnecessary. If users can enter emoji, preserve valid Unicode strings intact and avoid splitting or rebuilding individual components. Do not strip zero-width joiners or variation selectors with a generic character filter, as doing so alters how emoji render.

## 7. Handling Special Characters in Slack mrkdwn

Slack `mrkdwn` has its own syntax. Within `mrkdwn` text, `&`, `<`, and `>` carry special meaning and must be escaped when originating from untrusted dynamic data. Otherwise, an input string could be interpreted as link or mention syntax.

Example escape helper:

```java
public static String escapeSlackMrkdwn(String value) {
    if (value == null) {
        return "";
    }
    return value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
```

You must escape `&` before `<` and `>` to avoid re-escaping the newly created entities. This function only handles the basic special characters of Slack `mrkdwn`; it is not a general HTML filter and does not replace application policy checks on URLs, mentions, or content.

When mentioning a user or channel, do not escape the mention and expect Slack to auto-detect it. Build mention syntax from verified, authorized IDs such as `<@U0123456789>`. Never concatenate display names or raw user input directly into mentions. In particular, never allow arbitrary strings to trigger `@here`, `@channel`, or `@everyone` outside alerting policy.

For fields needing no formatting, prefer `plain_text`. This reduces `mrkdwn` syntax risks and lets accented Vietnamese render as ordinary text.

## 8. Line Breaks, Tabs, and Whitespace

Vietnamese notifications frequently use line breaks to separate titles, entity IDs, and action steps. In JSON, newlines inside strings must be escaped as `\n` when authoring JSON manually; when using a serializer, pass a Java string with newline characters and let the serializer encode them.

Example:

```java
String message = "Payment failed\n"
    + "Transaction ID: PAY-1042\n"
    + "Environment: production\n"
    + "Action: check transaction status before retrying.";
```

Do not strip all whitespace or collapse every run of spaces into a single space when content has intentional layout. Conversely, avoid excessive blank lines that bloat messages. For data copied from email, HTML, or external systems, normalize line endings (`\r\n`, `\r`) to `\n` where appropriate and strip unneeded control characters.

Never strip Vietnamese diacritics or alter casing arbitrarily to sanitize text. If you need an accent-free search key, build a separate derived field rather than replacing the original text displayed in Slack.

## 9. Multilingual Content and Locales

An application may send notifications to multiple teams using different languages. Separate event data from translation and formatting. Events carry neutral data such as event type, transaction ID, timestamp, and severity; the formatter chooses templates based on recipient or workspace locale.

Example template structure:

| Locale | Title | Body |
|---|---|---|
| `vi-VN` | Thanh toán thất bại | Giao dịch `{paymentId}` thất bại trong `{environment}`. |
| `en-US` | Payment failed | Payment `{paymentId}` failed in `{environment}`. |
| `ja-JP` | 決済に失敗しました | `{paymentId}` の決済が `{environment}` で失敗しました。 |

Do not construct sentences by concatenating fragments in a fixed order when target languages have different word orders. Use templates or locale-aware message formatting libraries. Format dates, numbers, and currencies according to the appropriate locale, while explicitly stating the time zone in operational notifications whenever timing matters.

Java supports `Locale` and `DateTimeFormatter`:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

DateTimeFormatter formatter = DateTimeFormatter
    .ofPattern("dd/MM/uuuu HH:mm:ss", Locale.forLanguageTag("vi-VN"))
    .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

String occurredAt = formatter.format(Instant.now());
```

This example selects the Vietnam time zone for recipients in Vietnam. If a channel has on-call responders across multiple regions, use UTC or display the time zone explicitly to prevent confusion. Never assume the server's locale is the recipient's locale.

## 10. Designing Fallback Text for Multilingual Content and Emoji

When a payload includes Block Kit, the top-level `text` field should summarize key information in a language the receiving team understands. Do not leave fallback text containing only emoji or a contextless title.

Example:

```json
{
  "text": "[HIGH] Thanh toán PAY-1042 thất bại trong production. Nhóm payments cần kiểm tra giao dịch trước khi thử lại.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "🚨 Thanh toán thất bại"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Mã giao dịch:* PAY-1042\n*Trạng thái:* :warning: Cần kiểm tra"
      }
    }
  ]
}
```

Fallback text does not need to repeat every decorative detail from the blocks. It should state the core meaning, subject, and action. When sending the same notification type to multiple language groups, generate fallback text in the recipient's locale instead of using a single Vietnamese sentence for all workspaces.

## 11. Length Limits and Safe Text Truncation

Slack imposes length limits across different fields and blocks. Limits can vary among message `text`, headers, sections, button labels, and other components; consult Slack documentation for the specific method and block in use rather than applying one universal number to every field.

When content exceeds limits:

- Shorten the description while preserving reference IDs and required actions.
- Offload lengthy details such as stack traces to an access-controlled logging system.
- Split large reports into multiple linked messages or use a digest.
- Truncate along grapheme cluster boundaries when shortening display text, never splitting surrogate pairs, combining marks, or ZWJ sequences.
- Keep fallback text meaningful even when detailed blocks are shortened.

`String.length()` does not measure visible characters. `codePointCount()` is safer when counting code points, but does not preserve composite emoji boundaries. When exact truncation by grapheme cluster is required, use ICU4J or an appropriate Unicode library, and test with accented Vietnamese alongside multi-code-point emoji.

## 12. Java Formatter Example for Vietnamese Content

The example below normalizes text to NFC, escapes dynamic data used in `mrkdwn`, and builds fallback text alongside Block Kit. Identifiers should be validated before being placed into links or messages.

```java
import java.text.Normalizer;
import java.util.List;
import java.util.Map;

public class SlackVietnameseFormatter {
    public Map<String, Object> paymentFailed(
        String paymentId,
        String environment,
        String reason
    ) {
        String safePaymentId = normalize(paymentId);
        String safeEnvironment = normalize(environment);
        String safeReason = escapeMrkdwn(normalize(reason));

        String fallback = "[HIGH] Thanh toán " + safePaymentId
            + " thất bại trong " + safeEnvironment
            + ". Vui lòng kiểm tra trạng thái giao dịch.";

        List<Map<String, Object>> blocks = List.of(
            Map.of(
                "type", "header",
                "text", Map.of(
                    "type", "plain_text",
                    "text", "🚨 Thanh toán thất bại"
                )
            ),
            Map.of(
                "type", "section",
                "fields", List.of(
                    Map.of("type", "plain_text", "text", "Mã giao dịch\n" + safePaymentId),
                    Map.of("type", "plain_text", "text", "Môi trường\n" + safeEnvironment)
                )
            ),
            Map.of(
                "type", "section",
                "text", Map.of(
                    "type", "mrkdwn",
                    "text", "*Nguyên nhân:* " + safeReason
                )
            )
        );

        return Map.of("text", fallback, "blocks", blocks);
    }

    private String normalize(String value) {
        if (value == null) {
            return "";
        }
        return Normalizer.normalize(value, Normalizer.Form.NFC);
    }

    private String escapeMrkdwn(String value) {
        return value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
```

This is an example formatter and does not include domain validation, transaction ID verification, or data masking policies. In a real application, URLs should be constructed from controlled internal routes. If `reason` can be long, truncate along grapheme cluster boundaries or link details to a log page. If a field needs no formatting, prefer `plain_text` over escaping and placing it into `mrkdwn`.

## 13. Testing Unicode, Vietnamese, and Emoji

Testing should cover realistic data the application may receive, not just ASCII strings. A solid test suite catches charset, normalization, truncation, and `mrkdwn` syntax errors before messages reach operational channels.

Cases to verify:

| Input Data | What to Verify |
|---|---|
| `Cảnh báo giao dịch thất bại` | Vietnamese diacritics are preserved after JSON serialization/deserialization |
| `ế` and `e` with combining marks | NFC yields a consistent representation for comparison |
| `🚨`, `✅`, `⚠️` | Emoji are not lost or replaced with garbled characters |
| Emoji with skin-tone modifier | Strings are not sliced between code points |
| ZWJ emoji | Joiner characters are not stripped in a way that alters the glyph |
| `<!here>` in user data | Does not trigger unintended mentions when placed in `mrkdwn` |
| Strings with `&`, `<`, `>` | Escaped in the right order in `mrkdwn` |
| Japanese or Korean text | JSON preserves Unicode and Slack renders it properly |
| Content exceeding block limits | Formatter shortens or offloads details without breaking Unicode |
| Data with `\r\n` and tabs | Line endings are handled per policy without breaking layout |

Formatter unit tests can inspect the returned map before sending. Integration tests can serialize payloads with Jackson, deserialize them back, and compare Unicode content. To verify fonts and emoji rendering across devices, send test messages to a test channel and inspect them on the clients used by the support team.

## 14. Pre-Send Checklist for Multilingual Notifications

- Strings remain in Unicode and serialize to JSON as UTF-8.
- Accented Vietnamese is preserved; diacritics are never stripped to work around font issues.
- Normalization is applied purposefully, typically NFC for comparisons.
- Never truncate strings with `substring` at positions that could split surrogates or graphemes.
- Choose `plain_text` for literal data and `mrkdwn` for formatted content.
- Escape dynamic data in `mrkdwn` and govern mention syntax.
- Emoji convey clear meaning; custom shortcodes have fallbacks for other workspaces.
- Fallback text communicates the event and action without relying solely on emoji.
- Language, time formatting, and locale match the receiving team.
- Content respects individual Slack field/block limits and contains no secrets.
- Tested with Vietnamese, composite emoji, and at least one non-Latin script if supported by the system.

## 15. End-to-End Example: Payment Alert for an On-Call Team in Vietnam

Suppose the payment service emits a `PaymentFailed` event with transaction ID, environment, reason, and timestamp. The formatter selects the `vi-VN` locale, normalizes text fields to NFC for consistency, formats the time in the chosen time zone, and builds fallback text: `[HIGH] Thanh toán PAY-1042 thất bại trong production. Vui lòng kiểm tra trạng thái giao dịch.`

Block Kit displays the header `🚨 Thanh toán thất bại`, fields `Mã giao dịch` and `Môi trường`, an escaped reason snippet, and a link to the internal details page. Emoji help on-call responders gauge severity quickly while remaining accompanied by the text `HIGH` and a concrete description. When sending to a US-based team, the formatter can select the `en-US` template and appropriate time zone while the business event retains its original data.

The payload is serialized with a JSON library and delivered via the Slack Web API or an Incoming Webhook. The adapter records the outcome without mutating Unicode content; logs store only event ID, recipient key, status, and error code—never tokens or webhook URLs. When content is lengthy, the formatter truncates safely or links details to a protected page.

With this organization, accented Vietnamese, emoji, and other languages are handled as Unicode end-to-end across the system. Notifications remain readable, meaningful to recipients, and structurally stable across different workspaces, operating systems, and Slack client versions.
