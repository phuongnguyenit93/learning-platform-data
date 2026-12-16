# Links, Display Labels, and Message Permalinks

## 1. Why Notifications Need Clear Links

An operational notification often needs to direct readers to where they can view further details: a dashboard, log search, runbook, deployment page, or incident record. Simply pasting a long URL makes it hard for recipients to tell where the link goes and makes the message difficult to read on small devices.

Slack supports rendering links with **readable labels**. Instead of putting the raw URL into the body, an application can display a phrase like `View billing dashboard` with the target URL attached behind it. When a link points to an already-sent Slack message, the application can retrieve a **permalink** so recipients can open that message directly.

In the `SUPPORT_NOTIFICATION_SLACK` system, three concepts should be distinguished:

- **Target URL:** the resource address the application wants the recipient to open, such as a dashboard or runbook.
- **Display label:** short text describing the link's destination, such as `Open dashboard`.
- **Permalink:** a URL provided by Slack to open a specific message inside Slack.

The display label helps readers understand the action; the target URL identifies the resource; the permalink locates the Slack message. These three values are related but not interchangeable.

## 2. Link Syntax in Slack mrkdwn

Slack uses its own **mrkdwn** format for formatted text. The common link syntax is:

```text
<https://example.com/path|Display label>
```

The part before `|` is the URL; the part after `|` is the label visible to readers. Example:

```text
See the <https://monitoring.example.com/d/billing|billing dashboard> for more details.
Open the <https://wiki.example.com/runbooks/payment-timeout|timeout runbook>.
```

Slack renders the label as a clickable link. If no separate label is needed, the URL can be wrapped in angle brackets:

```text
<https://status.example.com>
```

Slack can also auto-detect some URLs written directly in text, but labeled syntax keeps content shorter and clearer. Do not use standard Markdown `[label](URL)` syntax assuming Slack will render it like GitHub; use Slack's `mrkdwn` syntax.

## 3. Choosing Good Display Labels

Labels should describe a specific destination or action. Readers need to know which resource they will open before clicking.

| Target URL | Recommended Label | Labels to Avoid |
|---|---|---|
| Billing monitoring dashboard | `Open billing dashboard` | `Click here` |
| Incident log page | `View incident logs` | `Link` |
| Error remediation runbook | `Open timeout runbook` | `More info` |
| Release deployment page | `View deployment` | `Go` |
| Original message in Slack | `Open incident notification` | `Slack URL` |

A good label typically has these traits:

- Concise, accurately describing the content or action.
- Contextual when the message contains multiple links.
- Does not promise an action the URL does not perform, such as `Fix error` if the link only opens a dashboard.
- Contains no tokens, secrets, or personal information.
- Does not reuse the same vague label for different URLs in the same message.

If there are multiple links, place each link near its related content. For example, right after the incident description line you can place `Open dashboard` and `View runbook`; avoid grouping a long list of URLs at the end of the message without explanation.

## 4. Escaping Characters and Handling URLs

In Slack `mrkdwn`, the characters `&`, `<`, and `>` have special meaning. When they appear as ordinary text, escape them accordingly:

| Character | Escaped Form |
|---|---|
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |

For example, if message text contains a comparison like `latency < 500 ms`, escape the less-than sign so Slack does not misinterpret it as special syntax:

```text
Current latency: 320 ms (alert threshold &lt; 500 ms).
```

When creating a labeled link, verify the URL is well-formed and encode reserved characters according to URI rules. Do not build URLs by concatenating untrusted data. Use a URI builder or equivalent library to encode query parameters; only then place the complete URL into `<URL|label>` syntax.

Do not leave an unencoded `|` character in the URL portion, as it separates the URL and the label in Slack syntax. If a URL needs to contain that character, URI-encode it before building `mrkdwn`. Labels should also stay short and avoid characters that make the syntax hard to parse.

Do not put tokens, API keys, passwords, or session IDs in URL query strings for convenience links. URLs can appear in Slack, previews, proxy logs, browser history, or be forwarded to others. Use links that require proper authentication and authorization on the target system.

## 5. Creating Messages with Links Using Slack Web API

Labeled links are sent in the `text` field or in a Block Kit element with `mrkdwn` text type. Example payload:

```json
{
  "channel": "C012ABCDEF",
  "text": "[SEV-2] billing-api error rate increased. See <https://monitoring.example.com/d/billing|billing dashboard> and <https://wiki.example.com/runbooks/payment-timeout|timeout runbook>."
}
```

When calling `chat.postMessage`, the request still uses a Bearer token in the `Authorization` header and a JSON body as in previous Web API lessons. Link syntax specifies how Slack presents the text; it does not change recipients' access permissions to the target URL.

If the message uses `blocks`, place the link inside the `text` field of an element with `type: "mrkdwn"`. A `plain_text` element renders plain text and does not parse `mrkdwn` syntax. Therefore, if a labeled link is needed inside a section, use the appropriate text type.

Abbreviated Block Kit example:

```json
{
  "channel": "C012ABCDEF",
  "text": "Billing alert: error rate increased. Open the dashboard for details.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Billing API alert*\nError rate increased in production. <https://monitoring.example.com/d/billing|Open dashboard> to investigate."
      }
    }
  ]
}
```

The message-level `text` field should provide a useful summary for notifications and fallback display scenarios. Block content must comply with Slack's Block Kit limits and structure.

## 6. Link Buttons in Block Kit

When you want an action to stand out more than an inline sentence link, you can use a button element in Block Kit. A button can contain a URL to open a web page. The button label should clearly describe the action, such as `Open dashboard` or `View runbook`.

Example URL button structure:

```json
{
  "type": "actions",
  "elements": [
    {
      "type": "button",
      "text": {
        "type": "plain_text",
        "text": "Open dashboard"
      },
      "url": "https://monitoring.example.com/d/billing",
      "action_id": "open_billing_dashboard"
    }
  ]
}
```

A URL button opens the specified resource. If a button needs to send an interaction back to the application for processing, design interactivity and request verification according to Slack's mechanism; do not confuse a URL button with a button that executes a server-side workflow. Use buttons only when there is a primary action that needs emphasis; for multiple reference links, `mrkdwn` text is usually easier to read.

## 7. What Is a Permalink and When Is It Needed?

A **permalink** is a URL generated by Slack to open a specific message. It is a link to a message inside Slack, distinct from dashboard or runbook URLs that the message might contain.

A permalink is useful when:

- Another system needs to direct operators back to the original alert message.
- An incident dashboard wants a link to the discussion in Slack.
- A digest or report needs to point to a previously sent notification message.
- A responder wants to share an exact message or reply with colleagues who have access to the conversation.

A permalink does not grant access permissions. Anyone clicking it must still have permission to view the workspace and the conversation containing the message. If the recipient lacks access to the corresponding private channel or Slack Connect channel, the link does not allow them to read the content.

## 8. Retrieving a Permalink Using `chat.getPermalink`

The Slack Web API provides the `chat.getPermalink` method. The application passes `channel` and `message_ts` to retrieve the URL of an existing message:

```http
POST https://slack.com/api/chat.getPermalink
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json

{
  "channel": "C012ABCDEF",
  "message_ts": "1733834700.000200"
}
```

A successful response may include `ok: true` and the `permalink` field:

```json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "permalink": "https://workspace.slack.com/archives/C012ABCDEF/p1733834700000200"
}
```

The IDs and URL above are examples only. Use the exact `channel` and `ts` received from the message-sending response; do not construct permalinks manually by concatenating timestamps. URL generation may follow Slack-specific rules and should not be manually reproduced in application code.

### Slack Java SDK Example

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatGetPermalinkResponse;

public class SlackPermalinkService {
    private final MethodsClient methods;

    public SlackPermalinkService(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public String getPermalink(String channelId, String messageTs)
            throws Exception {
        ChatGetPermalinkResponse response = methods.chatGetPermalink(request -> request
            .channel(channelId)
            .messageTs(messageTs)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack chat.getPermalink failed: " + response.getError()
            );
        }

        return response.getPermalink();
    }
}
```

This is an SDK call example focused on retrieving the permalink. In a real application, handle timeouts, authentication errors, scopes, conversation access permissions, and retries according to the Slack adapter's policy. Do not log the bot token or `Authorization` header.

## 9. Storing Permalinks Alongside Message References

When the root message is sent successfully, Slack returns `channel` and `ts`. The application can store this pair alongside `incident_id`, then call `chat.getPermalink` to fetch the permalink. The permalink can be stored in the same record immediately or fetched when needed.

Example data structure:

| Field | Role |
|---|---|
| `incident_id` | Incident identifier in the business system |
| `channel_id` | Conversation containing the message |
| `message_ts` | `ts` assigned by Slack for the message |
| `thread_ts` | `ts` of the root message if the record is a reply or part of a thread |
| `permalink` | Slack URL returned for the specific message |
| `created_at` | Timestamp when the application saved the reference |

Do not use `permalink` as a primary key in place of `channel_id` and `message_ts`. Those two identifiers are required to call message APIs; the permalink serves user navigation. If the permalink has not been fetched yet or the API temporarily fails, the application can still retain the channel/ts pair to retry later.

For replies, you can call `chat.getPermalink` using the reply's own `ts` to get a link to that reply. To link to the thread's root message, use the root message's `ts`. Clearly decide whether the UI link should open the original notification or a specific update.

## 10. Permalinks with Incoming Webhooks

Incoming Webhooks typically return a delivery acknowledgment such as `ok`, rather than a message object containing `channel` and `ts` like `chat.postMessage`. Therefore, if the application needs a permalink immediately after sending, the Web API is usually more convenient.

If Incoming Webhooks are still used, the application needs another way to obtain `channel` and `ts` before calling `chat.getPermalink`, such as receiving the corresponding Slack event or querying messages via API with the required scopes and permissions. Do not fabricate timestamps from the application clock, and do not assume a webhook's `ok` response contains a permalink.

Choose the delivery method according to actual requirements:

- Only need to post notifications to a fixed channel: Incoming Webhooks can suffice.
- Need to store `ts`, post replies, update messages, or fetch a permalink immediately from the response: using Slack Web API is generally more convenient.

## 11. Unfurling and Link Previews

When a message contains URLs, Slack may display link previews (unfurls) for certain links. Previews provide extra context for readers, but they can also lengthen messages or expose unnecessary content.

In `chat.postMessage`, the application can control some of this behavior using fields such as `unfurl_links` and `unfurl_media`:

```json
{
  "channel": "C012ABCDEF",
  "text": "Open <https://monitoring.example.com/d/billing|billing dashboard>.",
  "unfurl_links": false,
  "unfurl_media": false
}
```

Disabling unfurling helps reduce preview clutter in notifications that need to stay compact. However, it does not make a URL private and does not replace access control checks on the resource. Recipients can still copy or share the URL according to the target system's permissions.

## 12. Security and Link Controls

Before placing a URL into a message, verify the URL source, protocol, host, and access permissions:

- Prefer HTTPS.
- Only allow approved hosts or domains if the URL is built from input data.
- Never include tokens, API keys, passwords, session cookies, or long-lived signatures in URLs.
- Do not trust URLs supplied by users or external systems without validation.
- Avoid shortened links with unclear destinations because readers cannot tell which page they will open.
- Check the audience: an internal dashboard link may be inappropriate in a Slack Connect channel.
- Ensure target resources enforce their own authentication and authorization; a Slack permalink does not grant access to a dashboard, or vice versa.

If a message is sent to a channel containing external participants, generate content and URLs tailored for that audience. A permalink to an internal private channel may not open for a partner, yet the URL itself or resource name could still leak information. Do not rely on recipient access errors as a security control for data already placed inside a message.

## 13. Testing Links and Permalinks

Testing should cover both display syntax and access permissions:

1. Display labels accurately describe the URL destination and are not misleading.
2. URLs are validly encoded, use HTTPS, and contain no secrets.
3. Slack renders `mrkdwn` links properly in both messages and Block Kit.
4. Text containing `&`, `<`, or `>` is escaped so it does not break syntax.
5. `plain_text` is not used where Slack needs to parse `mrkdwn` syntax.
6. `chat.getPermalink` is called with the correct channel ID and message `ts`.
7. `ok: false` responses, timeouts, or missing `permalink` fields are handled cleanly.
8. Users with channel access can open the permalink; unauthorized users are not granted new access through the link.
9. Dashboard, runbook, and permalink links are tested separately for internal vs. external audiences.
10. When unfurling is disabled, URLs still work and the message retains sufficient context.

In integration tests, send a message to a test channel, retrieve the permalink via the API, and open it with an authorized account. Never use production channels or put sensitive data into test URLs.

## 14. End-to-End Example: Alert with Dashboard and Permalink

Suppose `billing-api` detects an elevated error rate. The notification service creates a root message with a labeled link to the dashboard and a link to the runbook. After `chat.postMessage` succeeds, the application stores `channel` and `ts`, then calls `chat.getPermalink` to obtain the notification's Slack URL.

As the operations team updates the incident, replies are posted into the thread using the root message's `thread_ts`. If a specific reply needs to be shared, the application can retrieve a permalink for that reply's `ts`. The system saves the link in the incident record so the internal dashboard can link back to the Slack discussion.

```mermaid
flowchart TD
    A[billing-api incident] --> B[Create message with labeled links]
    B --> C[chat.postMessage]
    C --> D[Receive channel and ts]
    D --> E[Save message reference]
    E --> F[chat.getPermalink]
    F --> G[Save permalink]
    G --> H[Display link on incident dashboard]
```

Recipients see `Open billing dashboard`, `View runbook`, and can open the Slack message permalink. Each link serves a distinct purpose: investigating the incident, following the remediation procedure, and returning to the posted notification.

## 15. Common Pitfalls

- **Using Markdown `[label](url)` instead of Slack syntax:** use `<URL|label>` in `mrkdwn`.
- **Swapping URL and label positions:** the URL goes before `|`, the label goes after.
- **Using `plain_text` for `mrkdwn` links:** plain text does not parse link syntax; choose a text object with `type: "mrkdwn"` when needed.
- **Using vague labels:** `Click here` or `Link` fails to indicate the destination.
- **Failing to escape special characters:** `&`, `<`, and `>` can corrupt content or syntax.
- **Constructing permalinks manually:** can produce incorrect URLs; fetch from `chat.getPermalink`.
- **Using a reply's `ts` when intending to open the root message:** select the timestamp matching the link's goal.
- **Assuming a permalink grants permission:** readers still need access to the workspace and conversation.
- **Assuming webhook responses return `ts` or a permalink:** webhooks typically do not return a message object like the Web API; use another approach if references are needed.
- **Putting secrets into URLs:** URLs can be logged, previewed, or forwarded; never use query strings to pass credentials.
- **Sending internal links to partner-shared channels:** classify the audience and build appropriate URLs before sending.

When building Slack notifications for Java/Spring, use `mrkdwn` to give URLs clear labels, use Block Kit when emphasizing an action, and retrieve permalinks from Slack once `channel` and `ts` are available. Store message identifiers and navigation URLs separately, and verify access controls for both the channel and the target resources.
