# `channel`, `text`, `blocks`, and Notification Content

## 1. Structure of a Message Sent via Slack Web API

When a Java/Spring application sends notifications using the Slack Web API, the commonly used method is `chat.postMessage`. A request needs to specify the target channel and the message content. Content can be plain text via the `text` field, or a structured layout via Block Kit `blocks`. When using blocks, the message-level `text` field remains very useful for providing fallback content and supporting accessibility.

Three components to distinguish:

- **`channel`:** identifies the conversation where the message will appear. Use a configured and permission-checked channel ID.
- **`text`:** message-level text content. This is the primary content for simple messages and typically acts as the fallback when a message contains blocks.
- **`blocks`:** a list of Block Kit blocks used to format headers, body text, data fields, context, or interactive components.

In the `SUPPORT_NOTIFICATION_SLACK` module, these components help the system deliver operational alerts, job results, and business updates with clear structure. Content needs sufficient context for recipients to act, while routing to the right channel or thread, protecting sensitive information, and avoiding noise.

## 2. The `channel` Field: Choosing the Right Conversation

`channel` is the parameter specifying where Slack posts the message. With `chat.postMessage`, pass the channel ID rather than the channel name. Channel IDs are more stable technical identifiers than display names and help the router control destinations by workspace, tenant, and recipient key.

Minimal request example:

```json
{
  "channel": "C012ABCDEF",
  "text": "Service report-service started successfully."
}
```

The value `C012ABCDEF` is illustrative data only. In a real application, the channel ID must be looked up from approved destination configuration, not accepted directly from clients or untrusted event content.

Before sending, verify:

- The channel belongs to the right Slack workspace/installation for the token in use.
- The bot has been added to the channel, especially for private channels.
- The token has the required message-sending scope, usually `chat:write`.
- The destination is authorized to receive that event type and data classification level.

A valid token does not mean the bot can post to every channel. If the channel does not exist, belongs to another workspace, or the bot lacks access permissions, Slack may return errors like `channel_not_found` or `not_in_channel`. The router must report the error clearly and stop sending to the invalid destination; do not automatically fall back to a global default channel.

In multi-tenant systems, mappings often follow the structure `tenantId -> installationId -> recipientKey -> channelId`. This lets the same business key such as `report-operations` point to each tenant's dedicated channel and prevents accidentally sending data across customers.

## 3. The `text` Field: Primary Content and Fallback Content

When a message only needs one short sentence, `text` is the simplest and most readable option:

```json
{
  "channel": "C012ABCDEF",
  "text": "Job EXP-8241 completed. Processed 10,000 records in 42 seconds."
}
```

A good notification usually answers: what happened, which entity is involved, what the impact is, and what the recipient should do next. Avoid overly generic messages like "An error occurred" or "Job failed" because recipients must hunt for context themselves.

When a message includes `blocks`, the message-level `text` field also serves as the fallback. Slack and assistive technologies may use this field to read content to screen reader users. Therefore, if you provide `text`, ensure it summarizes all critical information contained in the blocks; do not leave the fallback as a generic title while actionable details only reside in the visual layout.

Good fallback example:

```json
{
  "channel": "C012ABCDEF",
  "text": "[ERROR] Report export job EXP-8241 failed in production. Processed 8,200/10,000 records. See details on the job page.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "plain_text",
        "text": "Job EXP-8241 failed; processed 8,200/10,000 records."
      }
    }
  ]
}
```

The example above illustrates a fallback paired with a valid block. When sending plain text only, omit the `blocks` field altogether. When using blocks, write the fallback as a standalone summary that can be understood without seeing the block layout.

`text` can contain Slack's `mrkdwn` syntax, though it is not identical to full Markdown. For simple presentation, use plain text; if formatting is needed, stick to Slack-supported syntax such as bold, italic, code, links, and line breaks.

## 4. The `blocks` Field: Formatting Messages with Block Kit

`blocks` is an array of objects describing individual content blocks. Block Kit allows splitting information into scannable parts, such as:

- `header`: short notification title.
- `section`: paragraph or group of data fields.
- `context`: supplemental metadata such as service, environment, or timestamp.
- `divider`: visual separator between content groups.
- `actions`: buttons or interactive elements when the app handles corresponding interactions.

There is no need to use many blocks for every message. For a single-sentence notification, `text` is often easier to read. Use blocks when recipients need to compare multiple fields, quickly recognize severity, or locate follow-up links/actions.

Example of an operational alert message:

```json
{
  "channel": "C012ABCDEF",
  "text": "[ERROR] report-service failed to export report EXP-8241 in production. Processed 8,200/10,000 records. View details at https://internal.example/tasks/EXP-8241",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Report export job failed"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "mrkdwn", "text": "*Severity*\nERROR" },
        { "type": "mrkdwn", "text": "*Environment*\nproduction" },
        { "type": "mrkdwn", "text": "*Service*\nreport-service" },
        { "type": "mrkdwn", "text": "*Job ID*\nEXP-8241" }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Processed 8,200 out of 10,000 records. Review failed records before retrying."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "mrkdwn",
          "text": "Service: report-service | Event: evt-91d8f0 | Correlation: corr-a18d2c"
        }
      ]
    }
  ]
}
```

In this example, the header states the event, the section groups scannable fields, the description explains impact, and context provides trace identifiers. The fallback `text` carries the same core information so recipients still understand the message when blocks cannot be viewed.

## 5. Choosing `plain_text` or `mrkdwn`

Many blocks have a text field of type `plain_text` or `mrkdwn`.

**`plain_text`** is suitable for data that must be displayed verbatim, especially customer names, job IDs, filenames, user-entered text, or strings with special characters. This type reduces the risk of input data being interpreted as formatting syntax or mentions.

**`mrkdwn`** is suitable for application-controlled content that needs formatting, such as bold labels, line breaks, or titled links. Slack supports its own subset of syntax; do not assume all GitHub Markdown syntax behaves identically in Slack messages.

Example:

```json
{
  "type": "section",
  "fields": [
    {
      "type": "plain_text",
      "text": "Customer ID: CUST-4821"
    },
    {
      "type": "mrkdwn",
      "text": "*Severity:* `WARNING`"
    }
  ]
}
```

If user data is placed inside `mrkdwn`, special characters must be controlled so input cannot inject unintended links, mentions, or formatting. Do not concatenate arbitrary user strings into content parsed with Slack syntax. Prefer `plain_text` for data that does not require formatting.

## 6. Designing Content by Notification Purpose

Different event categories require different fields. You can standardize content by event type before rendering.

| Message group | Recommended content | Expected recipient action |
| --- | --- | --- |
| Operational alerts | Severity, service, environment, timestamp, signal/impact, correlation ID, dashboard or runbook. | Assess impact and mitigate the incident. |
| Job results | Job name and ID, status, processed record count, duration, error count, detail link. | Review results, download output, or handle failed records. |
| Business updates | Business entity, new status, impact, owner or SLA, record link. | Approve, acknowledge, or perform the next step. |
| Incident recovery | Recovered incident, timestamp, impact duration, remaining issues if any. | Confirm service stability and monitor post-recovery. |

Do not include full stack traces, request bodies, or raw data records in Slack. Messages should summarize the event and link to an authenticated source system for details. Avoid sending personal data, tokens, webhook URLs, session cookies, or payment details.

## 7. Formatting Timestamps, Links, and Trace IDs

Timestamps should include explicit time zones. For systems running across multiple regions, store time internally in UTC and display in a time zone agreed upon with recipients. Avoid displaying local time without a time zone because readers may misinterpret when the event occurred.

Links should point to access-controlled dashboards, runbooks, task detail pages, or business records. In `mrkdwn`, Slack supports the link format:

```text
<https://internal.example/tasks/EXP-8241|Open job details>
```

Identifiers such as `eventId`, `jobId`, `correlationId`, or `traceId` help recipients and engineering teams locate the exact record in the system. Do not include trace IDs containing secrets or tokens in messages.

If a message needs to mention a Slack user or channel, use verified IDs and appropriate mention syntax. Do not freely interpolate `@here`, `@channel`, or mentions from user-supplied text into messages. Mentions can trigger notifications to many people and increase noise; use them only when event rules and recipient policy permit.

## 8. Controlling Length, Block Count, and Invalid Content

Slack enforces limits on message size and structure per block type. If content is too long or a block violates the schema, the API may reject the request or content may be truncated. Because limits depend on block type and vary across Slack documentation, the renderer should validate payloads before sending and reference current limits for each block type.

Practical guidelines:

- Keep titles short and recognizable when a channel has high message volume.
- Limit the number of displayed fields; include only data that helps recipients decide.
- Truncate long descriptions and link to detail pages rather than stuffing everything in.
- Do not create empty blocks or null required fields.
- Validate URLs, block types, and element counts before calling the API.
- Provide clear fallback `text` when using `blocks`.
- Use consistent severity conventions and labels across notification types.

The renderer should return internal validation errors before calling Slack if a payload is invalid. Do not retry an invalid payload because retrying cannot fix schema or content errors.

## 9. Sending Messages with the Slack SDK for Java

The Slack SDK for Java provides `MethodsClient` to call the Web API. Message sending can be encapsulated in an adapter that receives the channel ID and rendered content from the application layer.

Simple text send example:

```java
public SendResult sendText(String channelId, String text) {
    ChatPostMessageResponse response = slack.methods(botToken)
        .chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
            .unfurlLinks(false)
            .unfurlMedia(false)
        );

    if (!response.isOk()) {
        return SendResult.failed(response.getError());
    }

    return SendResult.sent(response.getChannel(), response.getTs());
}
```

Disabling unfurl in this example prevents Slack from expanding link previews when the message only needs a reference URL. If previews are helpful for recipients, they can be enabled according to the message type's policy.

With Block Kit, the renderer produces a `List<LayoutBlock>` and the adapter passes it into the request:

```java
public SendResult sendBlocks(
        String channelId,
        String fallbackText,
        List<LayoutBlock> blocks) {

    ChatPostMessageResponse response = slack.methods(botToken)
        .chatPostMessage(request -> request
            .channel(channelId)
            .text(fallbackText)
            .blocks(blocks)
            .unfurlLinks(false)
            .unfurlMedia(false)
        );

    if (!response.isOk()) {
        return SendResult.failed(response.getError());
    }

    return SendResult.sent(response.getChannel(), response.getTs());
}
```

`ChatPostMessageResponse`, `LayoutBlock`, and builder configurations must match the Slack SDK version in the project. The example highlights responsibility boundaries: the renderer builds blocks, the router determines the channel, and the adapter calls Slack and checks `ok`. Do not let business services manually assemble JSON or manage tokens.

On a successful response, store the channel and timestamp `ts` returned by Slack. This timestamp is essential for tracing the message or posting subsequent updates in a thread using `thread_ts`.

## 10. Handling Responses and Send Errors

The Slack Web API can return HTTP 200 while the `ok` field in JSON is `false`. Therefore, check both HTTP transport errors and API status in the response. Common errors:

| Error | Possible cause | Handling guidance |
| --- | --- | --- |
| `channel_not_found` | Wrong channel ID, channel does not belong to token's workspace, or bot cannot access it. | Verify mapping and workspace/installation. |
| `not_in_channel` | Bot has not joined the channel. | Invite the bot to the channel and retry after permissions are updated. |
| `missing_scope` | Token lacks required scope for the send method. | Inspect OAuth grants, add minimum scope, and re-authorize. |
| `invalid_auth` | Wrong token, revoked token, or wrong secret loaded. | Verify credentials and workspace identity. |
| `invalid_blocks` or similar validation errors | Block Kit payload violates schema or has invalid fields. | Fix the renderer and validate payloads before sending. |
| HTTP 429 | Rate limit. | Honor `Retry-After`, apply backoff, and bound retries. |

Configuration errors such as wrong channels, missing scopes, or invalid blocks should not be retried continuously. Transient errors such as timeouts or certain server errors may be retried with backoff and jitter. Timeouts can happen after Slack has already received the message, so retries risk creating duplicates; store `eventId` and delivery status to support reconciliation.

## 11. Testing Content and Routing

Test the renderer independently of Slack. Unit tests can verify:

- `TASK_FAILED` events generate the right title, severity, job ID, and link.
- Fallback `text` contains sufficient core information when the message has blocks.
- User-entered data fields are rendered as `plain_text` when formatting is not needed.
- Long content is truncated according to rules and does not exceed block limits.
- Mentions appear only when permitted and use verified Slack user IDs.
- The router selects the correct channel ID by tenant and `recipientKey`.
- Schema-invalid payloads are rejected before calling Slack.

Integration tests should use a sandbox workspace and channel. Verify `ok` responses, channels, and `ts` timestamps; simulate `missing_scope`, `not_in_channel`, `channel_not_found`, 429, and network errors via HTTP stubs or mock adapters. Do not use production channels or production secrets in automated tests.

## 12. Content Templates by Event Type

### 12.1. Operational Alert

```text
[CRITICAL] payment-service failed to process transactions
Environment: production
Time: 2026-12-13 09:15 UTC
Impact: new payment requests are being delayed
Correlation ID: corr-72ab19
Action: inspect payment dashboard and runbook
```

### 12.2. Job Result

```text
[SUCCESS] Report export job EXP-8241 completed
Processed: 10,000 records
Failed: 0 records
Duration: 42 seconds
Output: open detail page to download report
```

### 12.3. Business Update

```text
[ACTION REQUIRED] Support request CS-2048 is approaching SLA breach
Assigned team: Customer Operations
Due by: 2026-12-13 16:00 UTC
Action: open record and update assignee
```

The templates above illustrate content structure. Actual values must come from verified events, obeying permissions and data policies of the receiving channel.

## 13. Principles to Remember

`channel` identifies the conversation, `text` supplies the main content or fallback, and `blocks` shapes the layout. Select channel IDs from a router that validates workspace and permissions, write `text` clearly enough to stand on its own, and use Block Kit only when structured layout helps recipients act faster.

In Java/Spring, normalize events before rendering, prefer `plain_text` for unformatted data, control `mrkdwn` and mentions, validate payload limits, and send through an adapter using the Slack SDK. Check `ok` and response errors, persist channel and `ts`, and handle rate limits with bounded retries. A good message tells recipients what happened, the severity/impact, who needs to care, and the next step without turning the channel into a noisy log stream.
