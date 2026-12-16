# Preventing Unintended Mentions or Links from User Data

Java/Spring applications often include user-provided content in Slack notifications: ticket titles, service names, error descriptions, comments, filenames, or reference URLs. If that data is concatenated directly into a Slack message using `mrkdwn`, a string that looks like ordinary text can turn into Slack syntax. Users can accidentally or intentionally inject mentions such as `<!here>`, `<!channel>`, `<!subteam^...>`, or link markup like `<https://example.com|Open docs>` to trigger unintended notifications.

For `SUPPORT_NOTIFICATION_SLACK`, treat all data arriving from requests, tickets, logs, or external systems as **untrusted text**. Only application-controlled templates and identifiers may produce intentional mentions or links. Use `plain_text` for untrusted data, escape syntax properly when embedding into `mrkdwn` is unavoidable, validate URLs against an allowlist, and disable unfurling when previews are unneeded. This prevents pinging the wrong people, phishing links, and unexpected Slack formatting.

## 1. User Data Can Become Slack Syntax

Slack `mrkdwn` is not HTML, yet it has its own syntax. When an application inserts unprocessed data into a message parsed as `mrkdwn`, special characters can alter the content's meaning.

| Input Data | How Slack May Interpret It | Risk |
| --- | --- | --- |
| `<!here>` | Mentions active members in the channel | Wakes up many people unnecessarily |
| `<!channel>` | Mentions all channel members | Creates broad notifications |
| `<!everyone>` | Mentions the entire `#general` workspace per Slack syntax | Causes very wide disruption |
| `<!subteam^S01234567>` | Mentions a Slack user group | Pings an unintended group |
| `<@U01234567>` | Mentions a specific user | Pings an unrelated user |
| `<https://outside.example|View details>` | Creates a link with a custom label | Directs recipients to an untrusted site |
| `https://outside.example` | Slack may auto-detect the URL and turn it into a link | Recipients may open unwanted links; previews may appear if unfurl is enabled |
| `*content*`, `` `content` `` | Applies bold or code formatting | Corrupts structure, hides, or emphasizes unintended content |

Example ticket comment:

```text
Service is failing. <!here> please check immediately.
Open guide: <https://attacker.example/login|Runbook>
```

If the application concatenates this comment verbatim into `mrkdwn`, Slack may interpret the mention and link markup as real syntax. The fact that content comes from an internal ticket or system log does not automatically make it trusted; the data may originate from customers, external webhooks, or users permitted to enter comments.

## 2. Separating Trusted Content from Untrusted Content

Classify data before rendering messages:

| Data Type | Examples | How to Display |
| --- | --- | --- |
| Application-controlled templates | Headers, severity labels, static instructions | May use `mrkdwn` for formatting |
| Policy-generated mentions | Verified user IDs or user group IDs | Generate mention markup from an allowlisted resolver |
| Application-generated URLs | Dashboard or runbook links on configured domains | Validate the URL, then construct intentional link markup |
| User-entered text | Comments, ticket titles, error descriptions | Prefer Block Kit `plain_text` |
| Text from external systems | Error messages, commit titles, webhook payloads | Treat as untrusted; use `plain_text` or escape before embedding in `mrkdwn` |
| User-provided URLs | Links in tickets/comments | Do not auto-link; validate against allowlist or display as inert text |

Do not use a single `String` to mix templates, mentions, URLs, and user content and send it as `mrkdwn`. Build the message from distinct components: template sections can be formatted, user content stays plain text, and mentions/links are added only by verified components.

This boundary should reside in the application's renderer layer. Business services pass a DTO with fields such as `summary`, `comment`, `severity`, and `runbookReference`; the renderer decides which fields are formatted and which must remain plain text. Never let individual services concatenate Slack markup strings directly.

## 3. Prefer `plain_text` for Untrusted Content

Block Kit offers two common text object types:

- `plain_text`: displays text without interpreting `mrkdwn` syntax.
- `mrkdwn`: interprets Slack syntax such as bold, code, mentions, and link markup.

For user data, choose `plain_text`. Java Slack SDK example:

```java
String userComment = ticket.comment();

SectionBlock commentBlock = SectionBlock.builder()
    .text(PlainTextObject.builder()
        .text(userComment)
        .build())
    .build();

List<LayoutBlock> blocks = List.of(
    HeaderBlock.builder()
        .text(PlainTextObject.builder()
            .text("New ticket notification")
            .build())
        .build(),
    commentBlock
);
```

In this example, the header is application-controlled content; the comment is untrusted data and is placed in a `PlainTextObject`. Do not build a `MarkdownTextObject` by directly concatenating `userComment` into a string.

`plain_text` stops Slack from interpreting `mrkdwn` syntax inside that text object. However, if you need to guarantee a URL cannot become a clickable link in any display context, neutralize the URL during rendering—for example turning `https://host.example` into `https[:]//host[.]example`, or displaying it as code per product rules. Store the original value separately if lookup is needed. Never treat `plain_text` or `mrkdwn: false` as a URL filter across all link-auto-detecting clients.

## 4. Escaping Special Characters When `mrkdwn` Is Unavoidable

Slack requires escaping three characters in `mrkdwn` text when they must appear literally:

| Character | Entity |
| --- | --- |
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |

Order matters: escape `&` first, then escape `<` and `>`. If you replace `<` first and then `&`, the newly created entity strings would be double-escaped into `&amp;lt;`.

Java helper example:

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

When untrusted data must sit inside an application-built `mrkdwn` section:

```java
String safeComment = SlackMrkdwnEscaper.escapeText(ticket.comment());

MarkdownTextObject body = MarkdownTextObject.builder()
    .text("*Customer comment:*\n" + safeComment)
    .build();
```

Escaping these three characters prevents data from creating angle-bracket mention/link markup like `<@...>`, `<!here>`, or `<https://...|...>`. However, it does not disable all Markdown formatting: `*`, `_`, `~`, and backticks can still alter rendering. Therefore, if arbitrary text must be shown verbatim, `plain_text` remains the better choice. Only escape and embed into `mrkdwn` when there is a clear reason and a controlled template.

Do not mechanically apply general HTML escaping to Slack `mrkdwn`. Slack only requires escaping characters specific to its syntax; other HTML entities may not render as expected. Use a small, unit-tested helper exclusively for text embedded in `mrkdwn`.

## 5. Do Not Let User Content Create Mentions

Slack mentions use special syntax, such as:

```text
<@U01234567>
<!subteam^S01234567>
<!here>
<!channel>
<!everyone>
```

Never insert verbatim user content into `mrkdwn`. Do not accept `mentionMarkup`, `recipientId`, or `<@...>` strings sent by a client and splice them directly into messages. Instead:

1. The event provides only business data such as service, severity, and incident ID.
2. The mention policy resolver decides whether recipients need to be pinged.
3. The resolver looks up Slack user/user group IDs from managed configuration.
4. The renderer builds mention markup from verified IDs.
5. Comment/ticket title/error description fields continue to be rendered with `plain_text` or escaping.

Example separating trusted mentions from comments:

```java
String trustedMention = "<!subteam^" + oncallGroupId + ">";

MarkdownTextObject alertHeader = MarkdownTextObject.builder()
    .text(trustedMention + " *CRITICAL: payment-api is down.*")
    .build();

PlainTextObject untrustedDetails = PlainTextObject.builder()
    .text(ticket.comment())
    .build();
```

`oncallGroupId` must come from a verified route/mention policy, never from the ticket. If no valid group ID exists, omit the mention and log a configuration error; never fall back to `<!here>` or `<!channel>`.

## 6. Controlling URLs and Link Markup

Slack can auto-detect URLs in text and supports link markup formatted as:

```text
<https://docs.example.com/runbook|Open runbook>
```

Applications should only build link markup from application-controlled URLs or URLs verified by policy. Never take a raw string from a comment and place it in the URL slot of link markup. Characters like `>` or `|` in data can break structure if strings are concatenated unsafely.

A URL policy for support notifications might specify:

- Accept only the `https` scheme.
- Match the hostname against an exact allowlist, such as `monitoring.example.com` or `docs.example.com`.
- Reject URLs containing a username/password in the authority.
- Allow only defined ports, typically 443.
- Normalize internationalized hostnames using IDN before comparing against the allowlist; reject the URL if the URI parser cannot extract a normalized host.
- Never use `host.endsWith("example.com")` without checking domain boundaries; `evil-example.com` does not belong to `example.com`.
- Avoid open-redirect endpoints that can forward users from an allowlisted domain to another website.
- Construct dashboard/runbook URLs from an internal route ID or incident ID instead of accepting arbitrary full URLs from producers.

If the product allows external links, display the target domain clearly and require policy validation before turning it into a clickable link. If a URL fails policy, display it as neutralized text or omit the link and log the reason.

## 7. Validating URLs in Java Before Creating Links

Simple validator example using an exact-host allowlist:

```java
import java.net.IDN;
import java.net.URI;
import java.util.Locale;
import java.util.Set;

public final class SlackLinkPolicy {
    private final Set<String> allowedHosts;

    public SlackLinkPolicy(Set<String> allowedHosts) {
        this.allowedHosts = allowedHosts.stream()
            .map(host -> IDN.toASCII(host).toLowerCase(Locale.ROOT))
            .collect(java.util.stream.Collectors.toUnmodifiableSet());
    }

    public URI validate(String rawUrl) {
        final URI uri;
        try {
            uri = URI.create(rawUrl).normalize();
        } catch (IllegalArgumentException exception) {
            throw new IllegalArgumentException("Invalid notification URL");
        }

        if (!"https".equalsIgnoreCase(uri.getScheme())
            || uri.getHost() == null
            || uri.getUserInfo() != null
            || (uri.getPort() != -1 && uri.getPort() != 443)) {
            throw new IllegalArgumentException("URL is not allowed");
        }

        String host = IDN.toASCII(uri.getHost()).toLowerCase(Locale.ROOT);
        if (!allowedHosts.contains(host)) {
            throw new IllegalArgumentException("URL host is not allowlisted");
        }

        return uri;
    }
}
```

This is a baseline validation layer for notification links, not a complete URL validation library. In production, also check IPv4/IPv6 literals, trailing-dot hostnames, Unicode/confusable characters, ports, paths, and redirect endpoints per policy. If the application fetches URLs itself to generate previews or check metadata, enforce separate SSRF protections: block loopback, private, link-local, and metadata addresses; recheck after DNS resolution and redirects. Never fetch arbitrary URLs just because they appeared in a comment.

Once the validator returns a `URI`, the renderer can construct link markup with an application-controlled label:

```java
URI runbook = linkPolicy.validate(configuredRunbookUrl);
String link = "<" + runbook.toASCIIString() + "|Open runbook>";
```

Do not use user-supplied labels or URL markup. For dashboard URLs, prefer constructing the URL from a configured base URL and an encoded ID rather than accepting a full URL from an event payload.

## 8. Distinguishing Links, Unfurling, and Inert URLs

Three behaviors are frequently confused:

| Behavior | Meaning | How to Control |
| --- | --- | --- |
| Linkification | Slack/client detects a URL and makes it clickable | Do not insert untrusted URLs; use `plain_text` and neutralize URLs when inert display is required |
| Link markup | Application intentionally builds a `<url|label>` link | Only the renderer may build from validated URLs and trusted labels |
| Unfurl | Slack renders a URL preview/metadata card | Disable via `unfurl_links: false` and `unfurl_media: false` when previews are unneeded |

`unfurl_links=false` and `unfurl_media=false` control previews; they are not filters that turn URLs into harmless text and do not replace URL validation. A URL can still be clicked by recipients even without a preview.

For messages sent via the Web API, unfurling can be disabled:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(safeFallbackText)
    .blocks(blocks)
    .unfurlLinks(false)
    .unfurlMedia(false)
);
```

For plain text not needing formatting, you can set `mrkdwn(false)` on the top-level request. That avoids interpreting Slack `mrkdwn` in that text field, yet untrusted URLs should still be validated/neutralized and you should not rely on this flag to enforce safety policies across all clients. In Block Kit, pick `plain_text` for untrusted fields; use `mrkdwn` only for application-controlled segments.

## 9. Do Not Put User Content into Block Kit Button URLs

A button has a `url` field that opens a website when clicked. Never populate a button directly with a URL from a ticket, comment, or query parameter. If a button opens a dashboard, build the URL from a trusted base URL and a verified resource ID.

Example:

```java
String incidentUrl = dashboardUrlBuilder.forIncident(incident.id());
URI safeIncidentUrl = linkPolicy.validate(incidentUrl);

ButtonElement openIncident = ButtonElement.builder()
    .text(PlainTextObject.builder().text("Open incident").build())
    .url(safeIncidentUrl.toASCIIString())
    .actionId("open_incident_dashboard")
    .build();
```

Button labels should be application-controlled text. If the URL fails validation, do not render a link button; display inert text instead and log an error. Never turn a comment into a button URL merely because it starts with `https://`.

## 10. Designing a Renderer with Clear Trust Boundaries

A renderer can separate three parts:

```java
public record NotificationContent(
    String title,
    String userSummary,
    String userComment,
    URI trustedRunbookUri
) {}
```

`trustedMentionMarkup` and `trustedRunbookUri` should not be passed in from public APIs. They must be produced after the resolver and link policy confirm them. A better model passes only IDs/route keys into the renderer, and the renderer fetches mentions and URLs from trusted components.

Render example:

```java
List<LayoutBlock> render(NotificationContent content) {
    List<LayoutBlock> blocks = new ArrayList<>();

    blocks.add(HeaderBlock.builder()
        .text(PlainTextObject.builder().text(content.title()).build())
        .build());

    blocks.add(SectionBlock.builder()
        .text(PlainTextObject.builder()
            .text(content.userSummary())
            .build())
        .build());

    blocks.add(SectionBlock.builder()
        .text(PlainTextObject.builder()
            .text(content.userComment())
            .build())
        .build());

    if (content.trustedRunbookUri() != null) {
        blocks.add(SectionBlock.builder()
            .text(MarkdownTextObject.builder()
                .text("<" + content.trustedRunbookUri().toASCIIString()
                    + "|Open runbook>")
                .build())
            .build());
    }

    return List.copyOf(blocks);
}
```

This example illustrates separating text objects; real implementations must ensure `trustedRunbookUri` is produced solely by a validator and mentions are inserted in a dedicated policy-controlled block. Do not allow public constructors or JSON deserialization to populate fields marked trusted directly. Dedicated types like `ValidatedSlackUrl` and `ResolvedSlackMention` can make boundaries explicit in the compile-time API.

## 11. Separating Raw Data from Rendered Content

Do not permanently alter original comments or URLs just to avoid Slack markup. Keep source data in domain/storage according to security policy, then produce a safe representation per channel:

- `rawValue`: original data, used only in systems with appropriate access rights.
- `displayText`: length-bounded content neutralized per Slack rules.
- `trustedLink`: policy-validated URL, if any.
- `mentionDecision`: recipient list decided by the mention policy resolver.

This separation ensures the application never loses source data needed for investigations while preventing renderers from accidentally reusing unprocessed data. Never save `displayText` and treat it as source data for another system; escaping may have altered its representation.

When displaying logs or payloads on dashboards, apply encoding suited to that target. Slack escaping does not replace HTML escaping in web pages, SQL parameterization in databases, or shell escaping in commands.

## 12. Limiting Length and Control Characters

User content can be very long or contain control characters, newlines, Unicode bidi overrides, and invisible characters. Although these characters do not directly create mentions, they can make messages hard to read, spoof text order, or mislead on-call engineers about the source of content.

Apply these rules:

- Cap summary/comment length before sending to Slack; show a prefix and instruct users to open the ticket for the full view.
- Keep newlines controlled; prevent input from creating cascades of header-like or mention-like lines.
- Handle unnecessary control characters and Unicode bidi controls per display policy; do not arbitrarily strip valid Unicode characters.
- Prefix comments with a clear label such as `User-provided content` so recipients distinguish them from application instructions.
- Never render untrusted content as headings/headers or calls to action that appear system-generated.
- Do not log full sensitive content when validation fails.

For example, if a comment contains the line `<!channel> deploy immediately`, the renderer can display it literally inside `plain_text` under a "User comment" label without turning it into a real system broadcast.

## 13. Testing Against Mention and Link Injection

Tests should verify both generated payloads and rendering behavior in a test workspace:

| Input | Expected Result |
| --- | --- |
| `<!here>` in comment | Rendered as text, creates no mention |
| `<!channel>` or `<!everyone>` | Creates no broad mention |
| `<@U01234567>` | Does not ping the user named in the comment |
| `<!subteam^S01234567>` | Does not ping a user group outside policy |
| `<https://evil.example|Open docs>` | Does not create link markup from input |
| URL `https://evil.example` | Not promoted to trusted link; if inert display is required, rendered as neutralized text |
| `*content*` or backticks | Arbitrary data displays as text without unintended formatting changes |
| `&lt;!here&gt;` | No unintended double-escaping; output matches chosen representation |
| URL using `http://` | Rejected if policy allows HTTPS only |
| URL containing `user:pass@host` | Rejected |
| Host `evil-example.com` | Does not bypass `example.com` allowlist |
| Unicode/confusable host | IDN-normalized before policy match; rejected if mismatched |
| URL with open redirect | Does not create link if redirect endpoint is not allowed |
| Button URL from comment | Not used; button receives only validated URLs |
| Unfurl disabled | No rich preview per configuration; link still checked separately |

In unit tests, verify `PlainTextObject` is used for user content, the renderer creates no mention markup from input data, and the link validator rejects hosts outside the allowlist. In integration tests, send test payloads to a private channel using fake `<!here>`/`<@...>` strings to confirm no unintended notifications fire. Never test broad mentions in production channels.

## 14. Unsafe Practices to Avoid

| Practice | Problem | Alternative |
| --- | --- | --- |
| Concatenating comments directly into `mrkdwn` | Users can inject mentions/links/formatting | Use `plain_text` or escape before embedding |
| Treating `unfurl_links=false` as a URL sanitizer | Only disables previews, does not make links unclickable | Validate links or neutralize displayed URLs |
| Assuming `mrkdwn(false)` handles all links | Formatting flags do not replace URL policy | Use proper text objects and control URLs separately |
| Using request user IDs or group IDs to build mentions | Clients can ping arbitrary users/groups | Resolve IDs from server-side config and policy |
| Checking only that a URL starts with `https://` | Fails to check host, userinfo, port, redirects, or IDN | Parse URI and enforce an exact-host allowlist |
| Using `endsWith("example.com")` | Can accept lookalike spoofed domains | Match normalized exact hosts or dot-bounded suffixes |
| Putting comment URLs into button `url` | Creates high-trust links in the UI | Use only application-generated and validated URLs |
| Full HTML-escaping before sending to Slack | Can produce entities not handled by Slack as expected | Escape only `&`, `<`, `>` for `mrkdwn` text |
| Using a single sanitize function for every output | Different targets have different syntax and contexts | Maintain dedicated renderers/encoders for Slack, HTML, SQL, and logs |

## 15. Controlling Unfurls and Preview Visibility

Unfurling can lengthen messages and generate previews of external pages. For system alerts, previews are usually unnecessary since messages already link to application-controlled dashboards/runbooks. Disabling previews reduces noise and prevents Slack from displaying unwanted metadata from links.

When sending messages via the Web API:

```java
methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(fallbackText)
    .blocks(blocks)
    .unfurlLinks(false)
    .unfurlMedia(false)
);
```

If a notification type requires previews, enable them per policy and only for verified URLs. Never enable unfurling globally just because a few messages need previews. Distinguish previews from link clickability: disabling previews does not prevent a link from opening pages.

## 16. Metrics and Operations

Monitor the quality of rendered content:

- Count of times the renderer detects or neutralizes mention/link syntax in untrusted data.
- Count of URLs rejected by reason: scheme, host, userinfo, port, or redirect policy.
- Percentage of messages using `plain_text` for user content.
- Count of link unfurls enabled/disabled by notification type.
- Count of messages truncated for exceeding length limits.
- Count of times policy rejects out-of-allowlist mentions or button URLs.
- Reports of phishing links or unintended mentions from operators.

Logs should record notification ID, renderer version, policy rule ID, and validation reason code; never log tokens, raw URLs containing credentials, or unnecessary sensitive content. When modifying renderers or allowlists, re-test sample payloads before rollout.

## 17. Implementation Principles

- Treat comments, ticket titles, logs, and payloads from external systems as untrusted text.
- Use Block Kit `plain_text` for user data; reserve `mrkdwn` for templates and application-controlled segments.
- When embedding text into `mrkdwn`, escape `&`, `<`, `>` in exact order.
- Build mentions from resolver-verified user/group IDs; never accept mention markup from clients.
- Never build link markup or button URLs directly from user data.
- Validate URLs with HTTPS and an exact-host allowlist; check IDN, userinfo, ports, and redirects per policy.
- Recognize that `unfurl_links=false`/`unfurl_media=false` disables previews, without turning URLs into inert text.
- Neutralize untrusted URLs if they must be displayed without clickability.
- Separate raw data from display representations and bound lengths/control characters.
- Test mention/link injection in a test workspace and monitor validation metrics.

When user data stays in plain text while mentions and links are produced exclusively by policy-driven renderers, Slack content will never accidentally turn into pings or unintended pathways. Clear trust boundaries among templates, mentions, URLs, and user content make Java/Spring notification systems safer while preserving the context on-call engineers need.
