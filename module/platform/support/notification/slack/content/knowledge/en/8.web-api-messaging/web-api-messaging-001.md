# `chat.postMessage` and Request/Response Structure

## 1. What is `chat.postMessage` used for?

`chat.postMessage` is a Slack Web API method used to create a new message in a channel, group conversation, or direct message that the token has permission to access. For the `SUPPORT_NOTIFICATION_SLACK` system, this is the core operation for sending alerts, job results, reports, or incident updates to the right conversation.

A single API call can create:

- A root message in a channel or DM.
- A reply belonging to an existing thread using `thread_ts`.
- A message formatted with `mrkdwn` or Block Kit `blocks`.
- A message with buttons or interactive components if the app has Interactivity configured to handle them.

`chat.postMessage` creates a new message. It does not edit an existing message, does not cancel a scheduled message, and does not automatically select a channel based on the service name. To update a sent message, use `chat.update`; to send on a future schedule, use `chat.scheduleMessage`; to post a message via Incoming Webhook, use a separate webhook URL.

## 2. Access Permission Requirements Before Sending

A bot token usually requires the `chat:write` OAuth scope to post messages. The bot also needs permission to access the target conversation:

- For a public channel, the bot typically must be invited to the channel. The `chat:write.public` scope can allow the bot to post to public channels without joining them, if the app has been granted that scope.
- For a private channel, the bot must be invited to the channel and have appropriate permissions.
- For a DM, the app needs a valid conversation and permission to send according to the token/flow type in use.

Prefer passing a channel ID such as `C012ABCDEF` instead of a name like `#support-alerts`. Channel names can change, can collide across workspaces, or require additional resolution; an ID is a more stable identifier for requests.

If the token lacks a scope or the bot does not have permission to access the channel, Slack may return errors such as `missing_scope`, `not_in_channel`, or `channel_not_found`. Do not continuously retry these configuration errors; fix the permissions or destination mapping instead.

## 3. Basic HTTP Request

The Web API method is invoked via HTTP `POST` to the endpoint `https://slack.com/api/chat.postMessage`. For a JSON request, send the access token in the `Authorization` header and set `Content-Type: application/json; charset=utf-8`.

Minimal request example:

```http
POST /api/chat.postMessage HTTP/1.1
Host: slack.com
Authorization: Bearer xoxb-your-bot-token
Content-Type: application/json; charset=utf-8

{
  "channel": "C012ABCDEF",
  "text": "Service billing-api is operating normally."
}
```

Components to understand:

| Component | Meaning |
|---|---|
| HTTP method | `POST` |
| Endpoint | `/api/chat.postMessage` |
| `Authorization` | Appropriate bot token or user token, Bearer format |
| `Content-Type` | JSON when sending a JSON body |
| `channel` | Target conversation ID receiving the message |
| `text` | Primary text content or fallback text when using blocks |

Do not put tokens in the query string, JSON body, or logs. Retrieve tokens from a secret manager or secure environment configuration.

## 4. JSON Request: Required and Common Fields

A request can contain various fields depending on the message type. Common fields include:

| Field | Type | Role |
|---|---|---|
| `channel` | string | Target conversation; required for posting a message |
| `text` | string | Message text or fallback when using blocks |
| `blocks` | array | List of Block Kit blocks to create rich layouts |
| `attachments` | array | Legacy message attachments; use only when compatibility with legacy content is needed |
| `thread_ts` | string | Timestamp of the parent message if sending a reply in a thread |
| `reply_broadcast` | boolean | When sending a reply, requests displaying the reply in the main channel stream |
| `mrkdwn` | boolean | Enables/disables Slack mrkdwn parsing for `text` as needed |
| `parse` | string | Controls how Slack parses links/formatting in text |
| `link_names` | boolean | Controls automatic linking of user/channel names in text |
| `unfurl_links` | boolean | Allows Slack to expand previews for URLs |
| `unfurl_media` | boolean | Allows Slack to expand previews for media URLs |
| `metadata` | object | Structured metadata attached to the message if the use case and policy allow |

Not every request needs every field. For standard alerts, `channel` and `text` are usually sufficient. When a clearer layout is needed, use `blocks` and provide a helpful fallback `text`. When replying, include the `thread_ts` of the root message.

## 5. Simple Request with Text and mrkdwn

Slack supports text formatting using mrkdwn. Example:

```json
{
  "channel": "C012ABCDEF",
  "text": "*SEV-2:* `billing-api` error rate increased to 8.4%. Open <https://monitoring.example.com/d/billing|dashboard> to investigate.",
  "mrkdwn": true,
  "unfurl_links": false,
  "unfurl_media": false
}
```

Some commonly used syntax:

| Syntax | Display |
|---|---|
| `*text*` | Bold |
| `_text_` | Italic |
| `~text~` | Strikethrough |
| `` `code` `` | Inline code |
| ` ```code``` ` | Code block |
| `<https://example.com|Open page>` | Labeled link |
| `<@U012ABCDEF>` | Mention a user by Slack user ID |
| `<!here>` | Mention active members in the channel; use with caution |

Only create mentions when attention is truly needed. An alert sent to a large channel should not default to `<!channel>` or `<!here>`, as it can create noise for many people.

Dynamic content such as service names, ticket titles, or error summaries must be properly escaped for mrkdwn syntax before insertion. JSON serialization via Jackson does not replace the mrkdwn escaping step; these are two separate layers.

## 6. Using Block Kit in a Request

When a message needs a header, metrics, context, and action buttons, `blocks` can be sent:

```json
{
  "channel": "C012ABCDEF",
  "text": "SEV-2: billing-api exceeded error threshold. Current error rate is 8.4%; open the dashboard to investigate.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Billing API: elevated error rate"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*SEV-2* — failed transaction rate has exceeded the alert threshold."
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Service*\nbilling-api"
        },
        {
          "type": "mrkdwn",
          "text": "*Environment*\nproduction"
        },
        {
          "type": "mrkdwn",
          "text": "*Error rate*\n8.4%"
        },
        {
          "type": "mrkdwn",
          "text": "*Threshold*\n5%"
        }
      ]
    },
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
  ]
}
```

In this example, the top-level `text` serves as the fallback and a readable summary. The blocks divide the message into header, description, fields, and actions. A button with a URL only opens a link; if the button needs to send an action payload back to the application, Interactivity must be configured and interactive payloads handled separately.

When using blocks, avoid setting `text` to just `Notification`. Screen readers often rely on top-level text as the notification content; provide a summary that conveys the main point or use an accessible block structure according to Slack guidelines.

## 7. Block Kit Limits and Validation

Block Kit enforces limits on the number of blocks, number of elements, and text length depending on the element type. For example, a message has a limit on total blocks; `section` text and fields also have their own limits. Limits may vary by element and documentation version.

Implementation principles:

- Validate the payload against the Block Kit schema before sending.
- Keep key information at the top of the message.
- Do not cram entire logs or stack traces into a section.
- Move detailed data to a dashboard or permission-controlled logs.
- Check whether text and fields exceed element limits.
- Use Block Kit Builder and a test channel to verify rendering on desktop/mobile.

If Slack returns `invalid_blocks` or `msg_too_long`, fix the payload; do not retry the invalid request as-is.

## 8. Fallback Text and Accessibility

When sending `blocks`, the top-level `text` field plays an important role. It can be used in push notifications, previews, and screen reader support. Write a meaningful summary even when the recipient cannot view the full block layout.

Good fallback example:

```text
SEV-2: billing-api has an 8.4% error rate, exceeding the 5% threshold in production. Open the Billing dashboard to investigate.
```

Weak fallback:

```text
You have a new notification.
```

The fallback should answer what event occurred, which target is affected, and where the primary action is. There is no need to duplicate every field of the blocks, but critical information must not be omitted.

## 9. Sending a Message in a Thread

To send a reply in a thread, add `thread_ts` set to the timestamp of the root message:

```json
{
  "channel": "C012ABCDEF",
  "thread_ts": "1797150000.000100",
  "text": "Rolled back the new version. Error rate is dropping and the team continues monitoring."
}
```

`thread_ts` is the `ts` of the root message, not the ID of the latest reply if you want the reply to remain in the same thread. Without `thread_ts`, Slack creates a new root message.

By default, a reply stays inside the thread and does not necessarily appear as a new message in the channel. You can set `reply_broadcast: true` to broadcast the reply to the main channel stream:

```json
{
  "channel": "C012ABCDEF",
  "thread_ts": "1797150000.000100",
  "reply_broadcast": true,
  "text": "Incident has recovered; error rate is back below threshold."
}
```

Only broadcast milestones that truly require the entire channel's attention. If every minor update is broadcast, threads lose their context-grouping purpose and the channel becomes noisy.

## 10. What is the Structure of a Successful Response?

The Slack Web API returns a JSON envelope. Example of a successful `chat.postMessage` response:

```json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "ts": "1797156000.000200",
  "message": {
    "type": "message",
    "user": "U0BOTID",
    "text": "Service billing-api is operating normally.",
    "ts": "1797156000.000200",
    "team": "T012ABCDEF"
  }
}
```

Key fields:

| Field | Meaning |
|---|---|
| `ok` | `true` when Slack accepts the operation successfully |
| `channel` | ID of the conversation containing the message |
| `ts` | String timestamp identifying the newly created message |
| `message` | Created Slack message object; detailed fields depend on message type |
| `response_metadata` | Additional metadata if returned by the API |

`channel` and `ts` are the critical reference pair for the application to store in delivery history. When sending a reply, the response `ts` is the timestamp of the new reply; `thread_ts` remains the timestamp of the root message.

Store `ts` as a string. Do not parse it into a `double`, do not round it, and do not generate timestamps from the application clock.

## 11. HTTP 200 Can Still Be an API Error

Do not check HTTP status alone. Some Web API errors are returned with HTTP 200 while the JSON body has `ok: false`:

```json
{
  "ok": false,
  "error": "not_in_channel"
}
```

In this case, the request reached Slack and Slack responded validly, but the send operation was rejected. The application must record the error and must not mark the delivery as `SENT`.

Verification rules:

1. Check the HTTP response and handle error statuses at the transport layer.
2. Parse the JSON body.
3. Verify that the `ok` field is Boolean `true`.
4. For `chat.postMessage`, confirm that valid `channel` and `ts` values are present.
5. Persist the result and message reference to the database.
6. Only after persisting the success result should the delivery transition to `SENT`.

If `ok: true` is returned without `channel` or `ts`, Slack may have accepted the message, but the application lacks sufficient references to manage it. Do not immediately resend because that risks creating duplicates; record a state requiring reconciliation.

## 12. Common Error Codes

| Error code | Common cause | Handling guidance |
|---|---|---|
| `invalid_auth` | Invalid token | Check credentials and installation |
| `token_revoked` | Token has been revoked | Update OAuth installation/secret |
| `missing_scope` | Token lacks `chat:write` or a related scope | Add minimum required scopes and reinstall app if necessary |
| `not_in_channel` | Bot has not joined the channel | Invite the bot to the channel or fix routing |
| `channel_not_found` | Wrong channel ID or bot cannot access it | Check workspace and channel mapping |
| `is_archived` | Channel is archived | Select a valid destination |
| `msg_too_long` | Text exceeds limit | Shorten text and move details to a link |
| `invalid_blocks` | Invalid Block Kit payload | Validate schema and fix blocks |
| `restricted_action` | Workspace policy forbids the operation | Check policy and app permissions |
| `ratelimited` or HTTP 429 | Request rate limit exceeded | Honor `Retry-After` and perform controlled retry |

Not all errors are retryable. Token, scope, channel, or payload errors require fixing the root cause. HTTP 429 requires delaying; do not resend immediately.

## 13. Handling HTTP 429 and `Retry-After`

When Slack returns HTTP 429, the response may include a `Retry-After` header indicating the minimum number of seconds to wait before retrying. Record the status and wait duration in attempt history.

Rules:

- Do not retry before `Retry-After`.
- Small jitter can be added after the Slack-allowed time to avoid multiple workers retrying simultaneously.
- Limit total retry attempts and delivery deadline.
- Throttle per channel and workspace; do not create bursts by increasing worker concurrency.
- Monitor 429 rate and backlog age.

`chat.postMessage` is typically rate-limited per channel, in addition to broader workspace/app limits. Design the sender so it does not burst many messages into the same channel. Do not hard-code an arbitrary quota and treat it as a Slack guarantee; check current rate limits documentation and always treat 429 as the final authority.

## 14. Java Slack SDK: Creating a Client and Sending Messages

The Java Slack SDK provides `MethodsClient` for synchronous Web API calls. Reuse the client rather than creating a new client for every message.

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackMessageSender {
    private final MethodsClient methods;

    public SlackMessageSender(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public SentSlackMessage send(String channelId, String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
            .unfurlLinks(false)
            .unfurlMedia(false)
        );

        if (!response.isOk()) {
            throw new SlackMessageRejectedException(response.getError());
        }

        if (response.getChannel() == null || response.getTs() == null) {
            throw new SlackAcknowledgementIncompleteException(
                "Slack acknowledged the message without channel/ts"
            );
        }

        return new SentSlackMessage(response.getChannel(), response.getTs());
    }
}

public record SentSlackMessage(String channelId, String messageTs) {}
```

`SlackMessageRejectedException` and `SlackAcknowledgementIncompleteException` are application-defined exceptions. In production code, declare them in separate files and handle `SlackApiException` or `IOException` in the orchestration layer. Do not log tokens or raw exception messages if they might contain credentials.

## 15. Building Block Kit with Java Slack SDK

The Slack Java SDK provides model builders for Block Kit. Example creating a header and a section:

```java
import com.slack.api.model.block.Blocks;
import com.slack.api.model.block.composition.MarkdownTextObject;
import com.slack.api.model.block.composition.PlainTextObject;
import com.slack.api.model.block.LayoutBlock;
import com.slack.api.model.block.HeaderBlock;
import com.slack.api.model.block.SectionBlock;

import java.util.List;

List<LayoutBlock> blocks = Blocks.asBlocks(
    HeaderBlock.builder()
        .text(PlainTextObject.builder()
            .text("Billing API: elevated error rate")
            .build())
        .build(),
    SectionBlock.builder()
        .text(MarkdownTextObject.builder()
            .text("*SEV-2* — current error rate is 8.4%.")
            .build())
        .build()
);
```

Then send:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("SEV-2: billing-api exceeded error threshold; open dashboard to investigate.")
    .blocks(blocks)
);
```

Builder classes belong to the Slack Java SDK; imports and overloads may differ across versions. The example creates only a header and section to focus on structure. When adding buttons, create an `ActionsBlock` with `ButtonElement`, `PlainTextObject`, and an appropriate `action_id`; interactive buttons require configuring Interactivity in the Slack app.

## 16. Sending a Thread Reply in Java

When you have `rootTs` of the parent message:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .threadTs(rootTs)
    .text("Rollback succeeded. Error rate is returning to normal.")
    .replyBroadcast(false)
);

if (response.isOk()) {
    String replyTs = response.getTs();
    // Store replyTs separately; rootTs remains the root message timestamp.
}
```

Setting `.replyBroadcast(true)` broadcasts the reply to the channel according to Slack behavior. Use `false` by default to keep updates within the thread unless the content needs channel-wide visibility.

## 17. Using `AsyncMethodsClient` for Asynchronous Calls

If the sender needs to handle many requests without blocking the calling thread, `AsyncMethodsClient` can be used. The result is a `CompletableFuture`:

```java
import com.slack.api.Slack;
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.util.concurrent.CompletableFuture;

AsyncMethodsClient methods = Slack.getInstance().methodsAsync(botToken);

CompletableFuture<ChatPostMessageResponse> future = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Sync report has completed.")
);

future.whenComplete((response, failure) -> {
    if (failure != null) {
        recordTransportOrApiException(failure);
        return;
    }

    if (response.isOk()) {
        markSent(response.getChannel(), response.getTs());
    } else {
        recordSlackApiError(response.getError());
    }
});
```

`recordTransportOrApiException`, `markSent`, and `recordSlackApiError` are illustrative methods. In multi-replica systems, understand the scope of the SDK's metrics datastore and rate-limit behavior. Do not treat a created future as a sent message; only update `SENT` after the response is verified and the result is durably persisted.

## 18. Distinguishing Transport Errors and API Errors

Two error groups must be handled differently:

- **Transport/HTTP errors:** timeout, DNS, TLS, connection reset, HTTP 429, or HTTP 5xx. A complete JSON response may not have been received.
- **Body-level API errors:** the HTTP response may be 200, yet `ok: false` with an `error` such as `not_in_channel` or `invalid_blocks`.

With the Slack Java SDK, a response with `isOk() == false` is an API rejection. The SDK may also throw `SlackApiException` or `IOException`; inspect the available status/response to classify the failure. Do not lump all exceptions into retryable errors.

If a request times out after Slack might already have created the message, the appropriate state is `UNKNOWN` or pending reconciliation. Immediate retry may create a duplicate message. If there is evidence the request never left the application, it can be handled as a retryable transport failure.

## 19. Storing `channel` and `ts` After a Successful Send

After an `ok: true` response, persist at least:

- `workspace_id` to identify the installation.
- `channel_id` from the response.
- `message_ts` from the response.
- Root `thread_ts` if the message is a reply.
- Business `notification_id`, `delivery_id`, `event_id` if applicable.
- Send timestamp and template ID/version if the system uses templates.

Minimal schema example:

```sql
CREATE TABLE slack_message_reference (
    delivery_id       UUID PRIMARY KEY,
    workspace_id      VARCHAR(80) NOT NULL,
    channel_id        VARCHAR(80) NOT NULL,
    message_ts        VARCHAR(40) NOT NULL,
    thread_ts         VARCHAR(40),
    sent_at           TIMESTAMPTZ NOT NULL,
    template_id       VARCHAR(120),
    template_version  INTEGER
);

CREATE UNIQUE INDEX uq_slack_message_reference
    ON slack_message_reference (workspace_id, channel_id, message_ts);
```

`message_ts` and `thread_ts` are strings. When replying in a thread, `message_ts` is the timestamp of the new reply, while `thread_ts` is the timestamp of the root message. Storing both enables accurate updates, deletions, or conversation linking.

## 20. Idempotency and Duplicate Send Risks

`chat.postMessage` should not be treated as an exactly-once operation merely because the application has a `delivery_id`. The database can prevent duplicate logical deliveries using a unique idempotency key, but it cannot roll back a Slack message if Slack already created the message and the response was lost.

Example scenario:

1. Worker calls `chat.postMessage`.
2. Slack creates the message successfully.
3. The connection drops before the application receives `ts`.
4. The database still does not have the message reference.
5. The worker retries immediately and may create a second message.

To reduce risk:

- Record a `STARTED` attempt before calling Slack.
- Persist `channel` and `ts` immediately upon receiving a successful response.
- Use an application-layer idempotency key to prevent duplicate logical delivery creation.
- On an uncertain timeout, transition to `UNKNOWN` and reconcile before retrying.
- Use a non-sensitive correlation marker if you need to locate messages in the conversation.
- Do not claim exactly-once if Slack does not provide a suitable idempotency mechanism for the use case.

If using `client_msg_id` per the deployed API version's contract, understand its meaning and limitations; do not assume it guarantees exactly-once delivery or replaces durable delivery state.

## 21. Separating the Request Builder from the Sender and Business Logic

A maintainable Spring design should separate into layers:

1. **Notification service:** decides whether to send and to which audience.
2. **Message renderer:** builds fallback `text` and `blocks` from validated data.
3. **Slack gateway:** constructs the `chat.postMessage` request and calls the SDK.
4. **Delivery repository:** persists attempts, status, `channel`, and `ts`.
5. **Retry scheduler:** handles rate limits, transient errors, and unknown states.

```mermaid
flowchart TD
    A[Business event] --> B[Notification service]
    B --> C[Message renderer]
    C --> D[Slack gateway]
    D --> E[MethodsClient / AsyncMethodsClient]
    E --> F[Slack chat.postMessage]
    F --> G[Verify response: ok, channel, ts]
    G --> H[Delivery repository]
    H --> I[SENT / FAILED / RETRY_WAIT / UNKNOWN]
```

Do not let business controllers manually assemble JSON and call Slack directly. Separating the gateway makes it possible to mock the API in unit tests and change transport details without leaking Slack specifics into domain services.

## 22. Testing Requests and Responses

Important test cases:

1. Request has the correct channel ID and text.
2. Block Kit request includes fallback text and valid block schema.
3. Reply has `thread_ts` set to the root message timestamp.
4. `reply_broadcast` is enabled only according to policy.
5. Response `ok: true` persists `channel` and `ts` intact.
6. HTTP 200 with `ok: false` does not transition the delivery to `SENT`.
7. `missing_scope`, `not_in_channel`, and `channel_not_found` are classified as errors requiring configuration fixes.
8. `invalid_blocks` and `msg_too_long` are not retried with the same payload.
9. HTTP 429 persists `Retry-After` and does not resend early.
10. Uncertain timeout transitions to `UNKNOWN` without blind retry.
11. Database failure after Slack acknowledgement does not trigger an immediate re-send.
12. Logs do not contain bot tokens, webhook URLs, or sensitive data.

MockWebServer or WireMock can be used to verify request bodies, headers, status codes, and response JSON. Integration tests should use a sandbox Slack app, a dedicated channel, and a least-privilege token. Use Block Kit Builder to preview layouts and check accessibility/fallback before release.

## 23. End-to-End Example: Sending an Alert and Updating the Thread

Suppose `billing-api` exceeds its error threshold. The notification service creates a delivery to the operations channel:

1. The renderer generates fallback text and Block Kit blocks.
2. The gateway calls `chat.postMessage` with `channel` and content.
3. Slack returns `ok: true`, `channel`, and `ts`.
4. The repository stores `channel_id`, `root_ts`, and delivery state `SENT`.
5. When the team identifies the root cause, the sender calls `chat.postMessage` again with `thread_ts = root_ts` to add an update.
6. The reply response returns a new `ts`; the application stores the reply timestamp separately while retaining the thread's `root_ts`.
7. When the incident recovers, a final reply records the resolved status; if channel-wide attention is needed, it can be intentionally broadcast.

```mermaid
sequenceDiagram
    participant Service as Notification service
    participant Slack as Slack Web API
    participant DB as Delivery database
    Service->>Slack: chat.postMessage(channel, text, blocks)
    Slack-->>Service: ok=true, channel, ts=root_ts
    Service->>DB: Save root_ts and SENT
    Service->>Slack: chat.postMessage(channel, thread_ts=root_ts, text=update)
    Slack-->>Service: ok=true, ts=reply_ts
    Service->>DB: Save reply_ts and thread_ts
```

## 24. Common Mistakes

- **Using channel name instead of channel ID in long-lived mappings:** channel names can change; store the ID.
- **Checking HTTP 200 only:** Web API can return `ok: false` in JSON.
- **Not saving `ts`:** loses the reference needed to reply, update, delete, or generate permalinks.
- **Storing `ts` as a number:** can lose precision; keep it as a string.
- **Using a reply timestamp as `thread_ts` for the root:** subsequent replies may no longer belong to the intended thread.
- **Broadcasting every reply:** makes the channel noisy.
- **Omitting fallback text for Block Kit:** notifications and screen readers may lack context.
- **Putting raw stack traces into messages:** risks exposing data and makes messages hard to read.
- **Retrying every error:** scope, channel, and payload errors will not resolve themselves on retry.
- **Retrying immediately after timeout:** can create duplicate messages.
- **Creating a Slack client per request:** increases overhead and complicates connection management.
- **Hard-coding tokens in source code:** risks credential leakage and makes rotation difficult.
- **Assuming `delivery_id` guarantees exactly-once on Slack:** it only controls internal identification.

## 25. Implementation Principles

Call `chat.postMessage` via HTTP POST with the token in the Authorization header, passing the channel ID and message content. Use `text` for simple messages; use Block Kit when structure is needed and always provide meaningful fallback text. For replies, pass the `thread_ts` of the root message and only broadcast intentionally.

After calling, verify `ok` in JSON rather than HTTP status alone. On success, store `channel` and `ts` as strings; on failure, classify the error to fix permissions, fix the payload, or retry according to `Retry-After`. For uncertain timeouts, keep state `UNKNOWN` and reconcile before resending. Separate renderer, gateway, and delivery persistence so messages remain consistent, testable, and traceable.

## 26. References

- [Slack API: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/) — request parameters, responses, and errors for the message sending method.
- [Slack API: Sending messages](https://docs.slack.dev/messaging/sending-and-scheduling-messages/) — guide to sending messages, threads, and formatting.
- [Slack API: Block Kit](https://docs.slack.dev/block-kit/) — block structure and UI components.
- [Slack API: Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/) — Web API rate limits and how to handle HTTP 429.
- [Slack Java SDK](https://docs.slack.dev/tools/java-slack-sdk/) — Java SDK for Slack Web API and Block Kit.
