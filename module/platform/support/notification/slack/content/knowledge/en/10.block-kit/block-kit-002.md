# Section, header, context, divider, and image blocks

In the `SUPPORT_NOTIFICATION_SLACK` module, Block Kit helps Java/Spring applications present Slack alerts in a scannable structure: `header` states the status, `section` holds the main content, `context` displays metadata, `divider` separates groups of information, and `image` blocks illustrate with visuals. These blocks can be sent in payloads for Incoming Webhooks or the Slack Web API.

Each block has a distinct role. Choose blocks based on how recipients need to read the information, order content from critical details to supporting context, and avoid turning an alert into an overly long dashboard. Block Kit formats the presentation; the delivery mechanism, target channel, and access permissions are still governed by the Incoming Webhook or Web API.

## Structure of a Block Kit message

A message payload typically has a `blocks` array field. Each item is a block with a `type` and properties corresponding to that block type. You can add message-level `text` as fallback content for notifications and surfaces that do not render blocks in full.

JSON example combining five content types:

```json
{
  "text": "Deployment of payment-api to production completed.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Deployment completed"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Service:* `payment-api`\n*Status:* :large_green_circle: Healthy"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "mrkdwn",
          "text": "Environment: `production`"
        },
        {
          "type": "mrkdwn",
          "text": "Build: `a1b2c3`"
        }
      ]
    },
    {
      "type": "divider"
    },
    {
      "type": "image",
      "image_url": "https://cdn.example.com/ops/deployment.png",
      "alt_text": "Deployment status chart"
    }
  ]
}
```

In the example, message-level `text` is a short summary; `blocks` provides structured content. The `blocks` array preserves display order, so place status and critical content before metadata and illustrative images.

## Section block: main content

`section` is a versatile block for presenting paragraphs, label-value pairs, or a group of fields. The `text` field accepts a `mrkdwn` or `plain_text` text object. When you want to display multiple pairs of information side by side, you can use `fields` instead of creating many short sections.

Example section with formatted text:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Service:* `payment-api`\n*Status:* :large_green_circle: Healthy\n*Duration:* 42 seconds"
  }
}
```

Example section using fields:

```json
{
  "type": "section",
  "fields": [
    {
      "type": "mrkdwn",
      "text": "*Environment*\nproduction"
    },
    {
      "type": "mrkdwn",
      "text": "*Version*\n`2026.12.13`"
    },
    {
      "type": "mrkdwn",
      "text": "*Region*\n`ap-southeast-1`"
    },
    {
      "type": "mrkdwn",
      "text": "*Result*\n:large_green_circle: Succeeded"
    }
  ]
}
```

Fields are arranged into columns by Slack depending on the display surface and screen size. Do not rely on a fixed pixel layout. Use short labels, readable values, and group related fields together.

Common limits to check when creating a section are up to 3,000 characters for a text object, up to 10 items in `fields`, and up to 2,000 characters per field. Verify the limits for the message type and API version you use before accepting long payloads from other systems.

## Header block: short, prominent heading

`header` is meant for a short title of a message or content group. A header's text object must be `plain_text`, not `mrkdwn`. This suits service names, deployment results, or alert severity levels.

```json
{
  "type": "header",
  "text": {
    "type": "plain_text",
    "text": "Alert: elevated latency",
    "emoji": true
  }
}
```

Headers have a 150-character limit. Do not put full stack traces, long URLs, or user-entered content into a header. Put details in a section or another suitable block.

## Context block: metadata and secondary notes

`context` displays supporting information in smaller typography than section content. It can combine `mrkdwn` text, `plain_text` text, and image elements. This is the right place for environment, build ID, timestamp, on-call owner, or correlation ID.

```json
{
  "type": "context",
  "elements": [
    {
      "type": "mrkdwn",
      "text": "Environment: `production`"
    },
    {
      "type": "mrkdwn",
      "text": "Build: `a1b2c3`"
    },
    {
      "type": "plain_text",
      "text": "Region: Singapore"
    }
  ]
}
```

Context supports up to 10 elements. Keep metadata brief and useful; do not use context to put main content or long log snippets into a message. If there is a lot of metadata, choose the pieces that help recipients decide on the next action.

## Divider block: separating content groups

`divider` draws a horizontal separator between groups of blocks. This block has no text or custom data:

```json
{
  "type": "divider"
}
```

Place a divider when a message has distinct groups of information, such as a results section and a next-actions section. You do not need a divider between every section; too many separators make messages fragmented and longer.

## Image block: visual illustration

An `image` block displays an image inside a message. The `image_url` field holds an image URL accessible to Slack; `alt_text` describes the image for users on assistive technology or when the image fails to render.

```json
{
  "type": "image",
  "image_url": "https://cdn.example.com/ops/latency-chart.png",
  "alt_text": "API latency chart over the last 30 minutes"
}
```

The URL must be reachable from Slack's infrastructure. A localhost URL, an internal-network-only URL, or a signed URL with an overly short expiration may prevent the image from loading. Do not embed tokens, passwords, or secrets in URL query strings. If an image requires authentication or cannot be public, consider uploading the file to Slack using the appropriate file API and using a supported file block/object type.

`alt_text` is required for accessibility; briefly describe the image's meaning rather than writing only "image" or a filename. Add an image block only when the visual genuinely aids understanding of the alert, such as a trend chart or a sanitized status snapshot.

## Assembling blocks with the Slack Java SDK

The Slack Java SDK provides builders and helpers to create typed layout blocks. The following example uses SDK static imports to construct a message with a header, section, context, divider, and image:

```java
import static com.slack.api.model.block.Blocks.*;
import static com.slack.api.model.block.composition.BlockCompositions.*;
import static com.slack.api.model.block.element.BlockElements.*;

import com.slack.api.Slack;
import com.slack.api.model.block.LayoutBlock;
import com.slack.api.webhook.WebhookPayload;
import com.slack.api.webhook.WebhookResponse;
import java.io.IOException;
import java.util.List;

public final class DeploymentWebhookSender {
    public void send(String webhookUrl) throws IOException {
        List<LayoutBlock> blocks = asBlocks(
            header(h -> h.text(plainText("Deployment completed"))),
            section(s -> s.text(markdownText(
                "*Service:* `payment-api`\n*Status:* :large_green_circle: Healthy"))),
            context(c -> c.elements(asElements(
                markdownText("Environment: `production`"),
                markdownText("Build: `a1b2c3`")
            ))),
            divider(),
            image(i -> i
                .imageUrl("https://cdn.example.com/ops/deployment.png")
                .altText("Deployment status chart"))
        );

        WebhookPayload payload = WebhookPayload.builder()
            .text("Deployment of payment-api to production completed.")
            .blocks(blocks)
            .build();

        WebhookResponse response = Slack.getInstance().send(webhookUrl, payload);
        if (response.getCode() != 200 || !"ok".equalsIgnoreCase(response.getBody().trim())) {
            throw new IllegalStateException(
                "Slack rejected webhook request: HTTP " + response.getCode());
        }
    }
}
```

This example is for Incoming Webhooks; the URL must come from a secret provider and must not be logged. Helpers and builders may differ slightly across Slack Java SDK versions, so match your project's exact dependency version. For the Web API, you can reuse the same `List<LayoutBlock>` in a `chat.postMessage` request while passing the channel ID and bot token for the corresponding installation.

When building blocks from dynamic data, escape untrusted values before inserting them into `mrkdwn`. Use `plain_text` for arbitrary content that does not require formatting. JSON serialization is handled by the SDK when sending; do not concatenate JSON strings manually.

## Choosing blocks by purpose

| Display need | Recommended block | Notes |
| --- | --- | --- |
| Status heading or alert title | `header` | `plain_text`, concise |
| Main content, explanation, or label/value pairs | `section` | Choose `mrkdwn` when formatting is needed, `plain_text` when verbatim text is needed |
| Environment, build ID, timestamp, correlation ID | `context` | Brief metadata, not main content |
| Separating results from next actions | `divider` | Use only when there are distinct content groups |
| Useful chart or illustration | `image` | URL accessible by Slack and includes `alt_text` |

An operational alert typically has a clean structure: header for status, section for service and cause, context for environment and build, divider before remediation guidance, then a section or image for supplementary info. Not every block needs to appear in every message.

## Limits, accessibility, and testing

Beyond per-block limits, a Slack message has a total block count limit. Keep payloads concise, break up long content, or link to a runbook for details. Validate the schema before sending to avoid error responses due to wrong text object types, missing required fields, or exceeded limits.

For accessibility:

- Provide message-level `text` as a suitable summary or fallback.
- Use `plain_text` for headings and data that should be read verbatim.
- Write meaningful `alt_text` for every image block.
- Do not rely solely on color or emoji to convey status; include words such as "Failed", "Running", or "Succeeded".
- Keep a logical block order so screen-reader users can follow the flow of information.

Recommended test cases:

| Case | Expected result |
| --- | --- |
| Header using valid `plain_text` | Slack renders the heading properly |
| Header using `mrkdwn` | Payload is rejected or validation catches the schema error before sending |
| Section containing `&`, `<`, `>` from user input | Content is escaped or uses `plain_text`, avoiding unintended mentions |
| Section with multiple fields | Information pairs display legibly on desktop and mobile |
| Context exceeding element limit | Validation blocks or the application truncates before sending |
| Divider between groups | Content is logically separated |
| Unreachable image URL | Image does not render; the alert still has appropriate text and alt text |
| Image missing `alt_text` | Validation blocks the payload before sending |
| Message with both `text` and `blocks` | Message-level summary remains meaningful |

Inspect generated JSON payloads before sending and run some integration tests in a test workspace. For errors from Slack, log the error code and correlation ID; do not log webhook URLs, bot tokens, or sensitive data inside blocks.

## Design principles

- Use `header` for short titles, `section` for main content, `context` for metadata, `divider` to separate groups, and `image` for illustrations.
- Order blocks by information priority; do not add blocks purely for decoration.
- Choose `plain_text` for arbitrary data and escape dynamic data when using `mrkdwn`.
- Provide message-level `text` and `alt_text` for images to support accessibility.
- Validate block limits and schemas before sending.
- Use image URLs reachable by Slack; never expose secrets in URLs.
- Reuse `LayoutBlock` lists between Incoming Webhooks and the Web API when appropriate, while keeping authentication and routing separate for each delivery method.

Combining `section`, `header`, `context`, `divider`, and `image` according to their purpose makes Slack alerts structured, readable, and actionable. In Java/Spring applications, build blocks using Slack SDK types, sanitize dynamic data for its display context, and keep essential content accessible across all Slack surfaces.
