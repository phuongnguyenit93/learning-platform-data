# Length Limits, Truncated Content, and Splitting Notifications

Slack messages have length limits. When an application sends text that is too long, Slack may truncate the overflowing content or reject a Block Kit component that exceeds its specific limit. Therefore, a Java/Spring system must check lengths before sending, prioritize essential information, and split long content into ordered parts.

The goal is not merely avoiding API errors. Recipients need to read the alert, understand which part comes next, and know where to open the full content when a message involves lengthy logs or reports. A short, structured message is usually far more useful than a very long paragraph cut off mid-sentence.

## 1. Length Limits to Distinguish

Limits depend on the message type and individual fields. Do not apply the limit of the message-level text field across every Block Kit component.

| Component | Common Limit | How to Apply |
|---|---:|---|
| Web API message-level `text` | Up to 40,000 characters | Slack recommends keeping around 4,000 characters for readability |
| Section block, `text` field | Up to 3,000 characters | Split content into multiple sections or messages |
| Header block, `text` field | Up to 150 characters | Keep headers concise, stating event and service |
| Section block, each field | Up to 2,000 characters | Use fields for short values; never stuff long log snippets |
| Section block, number of fields | Up to 10 fields | Split into multiple sections if there are many attributes |

These are common limits for Slack messages and Block Kit; Slack may adjust limits or set separate rules for newer components. Before releasing, cross-check current documentation for the API method and block types in use. Payloads with many blocks are also subject to message-level block count limits.

For message-level `text`, Slack may truncate overly long content at the 40,000-character mark. Even below that ceiling, a message tens of thousands of characters long is hard to read in Slack. Use roughly 4,000 characters as a practical design target, and trim further if the message uses heavy formatting or needs to read well on mobile devices.

## 2. Character Length Differs from Byte Size

Message limits are specified in characters, not UTF-8 bytes of the HTTP request. Accented Vietnamese, emoji, and characters outside the Basic Multilingual Plane can occupy varying numbers of bytes or code units.

In Java, **String.length()** counts UTF-16 code units, which does not necessarily equal the number of Unicode code points or perceived characters. An emoji may be encoded as a surrogate pair, increasing **length()** by two units. A single visible character can also consist of multiple combining code points.

When enforcing limits on the application side:

- Do not slice strings at arbitrary indices that might split a surrogate pair.
- Use **codePointCount** and **offsetByCodePoints** when capping by Unicode code points.
- For multilingual text, prefer breaking on paragraph or word boundaries to preserve readability.
- Leave a safety margin below Slack's limit because prefixes, part numbers, and formatting expand the message.

Do not use JSON byte size as a substitute check for per-field character limits. HTTP request size may still require its own check at the transport layer, but that is a separate control.

## 3. Design Short Messages Before Splitting

Before splitting a notification, decide what recipients actually need to take action. An operational alert typically needs only:

1. Title and severity level.
2. Service, environment, and occurrence time.
3. Brief impact or symptom.
4. Event ID / correlation ID.
5. Next step and link to the dashboard or detailed record.

Short message example:

~~~text
[HIGH] Payment API: transaction failure rate increased
Environment: production
Detected: 2026-12-13 10:42 UTC
Impact: 18% of transactions failed in the last 5 minutes.
Event: pay-4821
Next: check the payment dashboard and logs by correlation ID.
~~~

Do not embed full stack traces, request bodies, or user data inside alert messages. When investigation is needed, attach a link to an authenticated, access-controlled logging system. A summary lets recipients decide quickly while bulky data lives where it belongs.

## 4. When to Split into Multiple Messages

Split messages when content has multiple independent parts that recipients must read in order, or when a Block Kit field exceeds its limit. Do not split purely to hit a mechanical threshold when summarizing is better.

Appropriate scenarios:

- Reports covering multiple items or services.
- Long error lists where each line must be preserved.
- Test results containing multiple data groups.
- An incident requiring multiple progress updates over time.
- Content exceeding a target readability threshold even if under API limits.

Scenarios better served by files or external storage:

- Long stack traces, raw logs, or large JSON payloads.
- Multi-page reports or large data tables.
- Content meant to be downloaded, archived, or processed by other tools.
- Data containing sensitive information requiring separate access controls.

A practical rule is to send one summary message, then post detailed parts into its thread or attach a link to a file/report. Do not post dozens of consecutive channel-level messages, as that clutters the main conversation.

## 5. Splitting Content into Ordered Parts

When splitting across multiple messages, give each part a clear label such as **[1/3]**, **[2/3]**, **[3/3]**. Readers must know which parts belong to the same notification and be able to spot missing parts.

One presentation pattern:

~~~text
[Incident INC-4821] Investigation report (1/3)
Summary and scope of impact...

[Incident INC-4821] Investigation report (2/3)
Observed services and errors...

[Incident INC-4821] Investigation report (3/3)
Actions taken and next steps...
~~~

When parts relate to the same event, prefer posting the first message as the root message and sending the rest into its thread. With the Web API, the **chat.postMessage** response returns **ts** for the root message; store that timestamp and pass **thread_ts** for subsequent parts. With Incoming Webhooks, you need the root timestamp from a reliable source before posting replies; webhooks do not return the created message's timestamp in standard success responses.

If there is no root thread, parts can be posted as separate channel messages, but they need a shared prefix, part order, and sensible pacing. For long notifications or multiple updates, threads generally keep channels easier to follow.

## 6. Splitting Strings in Java Without Breaking Unicode

The example below splits a string by a maximum number of Unicode code points. The algorithm prefers breaking at newlines or spaces near the end of each chunk while preserving every character across splits:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class SlackTextChunker {
    private SlackTextChunker() {}

    public static List<String> split(String text, int maxCodePoints) {
        if (text == null || text.isEmpty()) {
            return List.of();
        }
        if (maxCodePoints <= 0) {
            throw new IllegalArgumentException("maxCodePoints must be positive");
        }

        List<String> chunks = new ArrayList<>();
        int start = 0;

        while (start < text.length()) {
            int remaining = text.codePointCount(start, text.length());
            int count = Math.min(maxCodePoints, remaining);
            int end = text.offsetByCodePoints(start, count);

            if (end < text.length()) {
                int newline = text.lastIndexOf('\n', end - 1);
                if (newline > start
                        && text.codePointCount(start, newline + 1) >= maxCodePoints / 2) {
                    end = newline + 1;
                } else {
                    int space = text.lastIndexOf(' ', end - 1);
                    if (space > start
                            && text.codePointCount(start, space + 1) >= maxCodePoints / 2) {
                        end = space + 1;
                    }
                }
            }

            chunks.add(text.substring(start, end));
            start = end;
        }

        return List.copyOf(chunks);
    }
}
~~~

This function avoids splitting surrogate pairs and prefers line or space boundaries. It does not guarantee keeping every multi-code-point visible cluster intact, such as skin-tone emoji or emoji sequences joined by zero-width joiners. If the application requires exact grapheme boundary handling across many languages, use a Unicode library supporting grapheme segmentation and still leave a safety margin.

When prepending part numbers to each chunk, include the prefix in the length budget. For example, if the total target is around 3,900 code points, allocate about 3,800 for the body and reserve the rest for labels, part numbers, or headers. That limit is an application readability policy, not a hard API ceiling.

## 7. Sending Parts in the Same Thread with Slack Java SDK

The following example creates a root message, retrieves **ts**, and then sends each chunk into the same thread. Requests are sent sequentially to preserve order:

~~~java
import java.io.IOException;
import java.util.List;

import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackLongMessageSender {
    private static final int MAX_BODY_CODE_POINTS = 3800;
    private final MethodsClient methods;

    public SlackLongMessageSender(MethodsClient methods) {
        this.methods = methods;
    }

    public void sendReport(String channelId, String eventId, String report)
            throws IOException, SlackApiException {
        List<String> chunks = SlackTextChunker.split(
            report, MAX_BODY_CODE_POINTS
        );
        if (chunks.isEmpty()) {
            throw new IllegalArgumentException("Report must not be empty");
        }

        ChatPostMessageResponse root = methods.chatPostMessage(request ->
            request.channel(channelId)
                .text("Report " + eventId + " has " + chunks.size()
                    + " parts. Details are posted in this thread.")
        );
        requireSuccess(root.isOk(), root.getError());

        String rootTs = root.getTs();
        if (rootTs == null || rootTs.isBlank()) {
            throw new SlackDeliveryException("Slack did not return root timestamp");
        }

        for (int i = 0; i < chunks.size(); i++) {
            String part = "[" + (i + 1) + "/" + chunks.size() + "] "
                + chunks.get(i);

            ChatPostMessageResponse reply = methods.chatPostMessage(request ->
                request.channel(channelId)
                    .threadTs(rootTs)
                    .text(part)
            );
            requireSuccess(reply.isOk(), reply.getError());
        }
    }

    private static void requireSuccess(boolean ok, String error) {
        if (!ok) {
            throw new SlackDeliveryException("Slack rejected message: " + error);
        }
    }
}
~~~

This example uses a 3,800-code-point body cap to leave room for the prefix. Also verify total length after prepending the part label, especially if titles or event IDs can be long. In a real application, persist **rootTs**, part count, and per-part delivery state so delivery can resume after failures.

Do not send all parts in parallel when ordering matters. If part three arrives before part two, readers struggle to follow the sequence and retries can scramble order. Use a sequential worker per thread or an equivalent ordering mechanism.

## 8. Splitting Block Kit According to Per-Block Limits

Block Kit has individual limits for each block type and text field. For example:

- Header blocks fit short titles only.
- Section blocks fit moderate descriptive paragraphs.
- Fields fit short values placed side by side.
- Context fits brief metadata such as event ID, service, or environment.

If a description exceeds the section limit, split it across multiple section blocks or post messages in a thread. Never cram an entire long report into a single section text field. Track the block count in the message and check per-block limits in the Block Kit documentation.

Example splitting an alert into sections:

~~~json
{
  "text": "Alert payment-api: transaction failure rate increased.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Payment API needs attention"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Severity:* High\n*Environment:* production\n*Event:* pay-4821"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Impact:* 18% of transactions failed in the last 5 minutes."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Check the dashboard and logs by correlation ID."
        }
      ]
    }
  ]
}
~~~

The message-level **text** field serves as fallback content for notifications and clients that do not render full blocks. Keep it brief, naming the alert source and primary impact. Do not assume Slack will automatically generate complete text from every block.

## 9. Preserving Formatting When Splitting Content

Arbitrary string splitting can break Markdown structure or message syntax:

- Tables can split between rows and lose column headers.
- Code fences can open in one message without being closed.
- Lists can lose context if the next part lacks a heading.
- A sentence or URL can be sliced in half.
- Vietnamese text or emoji can be cut at invalid Unicode boundaries.

For structured content, split at paragraph or section boundaries rather than slicing raw characters:

1. Parse the document into paragraphs, headings, tables, and code blocks.
2. Group consecutive parts so total length stays below the application threshold.
3. Repeat headings or section titles at the start of the next chunk when needed.
4. For long code blocks, split on line boundaries and open/close code fences in each message.
5. For long tables, repeat the header row in each part.
6. Keep URLs and reference IDs intact; if a URL is too long, send an internally managed shortened link.

If content cannot be split while preserving structure, attach a file or link to the full version and post a summary in Slack.

## 10. Using Files or Links for Very Long Content

Slack messages are meant to notify and direct recipients to actionable information—not to store entire logs or large reports. For lengthy content:

- Store reports in an authenticated document or logging system.
- Use Slack's currently supported file upload mechanism if recipients need to inspect the file directly inside the workspace.
- Post a summary message with the file name, creation time, and link to the full source.
- Set retention periods and access permissions on the file or link.
- Never upload secrets, tokens, personal data, or unsanitized logs.

When using Slack file uploads, check the current upload methods and required Slack app scopes. Do not rely on outdated guides if the API flow has changed. If a file is stored outside Slack, confirm recipients have access before sending the link.

## 11. Retries and Handling Partial Delivery

When a notification is split into multiple messages, earlier parts may succeed while a later part fails. Never blindly resend from the beginning, as that creates duplicates.

Persist state per part:

| Field | Meaning |
|---|---|
| **eventId** | Originating business event |
| **rootTs** | Timestamp of the thread's root message |
| **partIndex** | Part sequence number |
| **partCount** | Total number of parts |
| **status** | `pending`, `sent`, `retrying`, or `failed` |
| **attempts** | Number of delivery attempts |

Each part needs an internal idempotency key, such as event ID plus part index. Before retrying, check that part's status. Slack may have received a message even if the application timed out waiting for the response, so timeouts should be treated as indeterminate and may require reconciliation.

On HTTP 429, honor **Retry-After**. For connection errors or HTTP 5xx, use exponential backoff with jitter and cap total attempts. For payload errors or missing scopes, stop retrying and fix the root cause. Do not send later parts before earlier parts are confirmed when sequential reading order matters.

## 12. Testing Limits and Truncated Content

Test with a mock client or simulated HTTP server before sending to a test workspace:

1. Short text sends successfully and preserves content.
2. Text near the application threshold splits into the expected number of parts.
3. Text exceeding Slack limits is split or converted into a file/link before sending.
4. Section text stays within its block-specific limit.
5. Headers and fields stay within their respective limits.
6. Accented Vietnamese and emoji are never split into corrupted characters.
7. Chunks preserve original content and order when reassembled.
8. Part prefixes do not push total length past the configured threshold.
9. Failure in one part does not resend already-delivered parts.
10. HTTP 429, timeouts, and HTTP 5xx follow retry policy.
11. Messages with Block Kit retain useful fallback text.
12. Logs contain no sensitive content or tokens.

For string chunkers, verify key invariants: concatenating all chunks in order must reconstruct the exact input string; each chunk must stay within the configured code point limit; no characters may be dropped or duplicated. Test with strings containing no spaces, multiple lines, emoji, and Vietnamese.

## 13. Pre-Send Checklist for Long Notifications

- [ ] Content is summarized and actionable information for recipients is identified.
- [ ] Message-level `text` is below the application threshold and well under Slack's limit.
- [ ] Every Block Kit field obeys its specific limit.
- [ ] Content is split along appropriate paragraph, line, or section boundaries.
- [ ] Chunks include sequence numbers, event ID, and needed context.
- [ ] Related parts are posted in the same thread when appropriate.
- [ ] Root timestamp is saved before sending thread replies.
- [ ] Per-part delivery state and retry tracking exist.
- [ ] Long logs are stored as files or access-controlled links.
- [ ] Unicode, ordering, partial failures, and truncation have been tested.

Good design for long notifications starts by keeping the primary message short and actionable. When extensive detail is required, split structurally, label every part, and track delivery state so recipients neither miss information nor receive unwanted duplicates.
