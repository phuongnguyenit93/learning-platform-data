# Distinguishing Block Kit from legacy attachments and file attachments

When sending Slack notifications from a Java/Spring application, three concepts are easily confused: Block Kit, legacy message attachments, and files shared in a conversation. Block Kit is the structured UI component system for presenting messages; legacy attachments are an older message format still encountered in existing applications; and file attachments are documents or images uploaded to Slack and shared as files. Choosing the right concept keeps notifications readable and maintainable, and avoids confusing display layout with file content.

This lesson belongs to the **Block Kit** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module guides building a Slack notification system for Java/Spring applications using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit—including routing to channels or threads, protecting tokens, handling rate limits, retries, delivery errors, and testing. The focus here is understanding the differences among these three ways of representing or sharing content, picking the right one, and designing readable messages across Slack clients.

After this lesson, you can:

- Explain how Block Kit uses blocks to structure message content.
- Recognize legacy attachments in older payloads and understand why Block Kit should be preferred for new UIs.
- Distinguish a message attachment from a file uploaded and shared in Slack.
- Send Block Kit messages using the Web API and the Slack Java SDK.
- Plan migrations from legacy attachments while preserving fallback content and readability.

## 1. Three concepts, three purposes

An incident notification might include a heading, status, service and timestamp fields, an acknowledge button, and a log file. These pieces do not necessarily belong to the same mechanism.

| Concept | Nature | Used for |
|---|---|---|
| Block Kit | Array of structured blocks such as `section`, `header`, `context`, `actions` | Message layout and interactive components |
| Legacy message attachments | `attachments` field in the legacy message format, with text, fields, color, title, and legacy actions | Maintaining or reading existing Slack integrations |
| File attachments | File objects uploaded or shared in a conversation | Sharing logs, images, reports, documents, or output files |

Both Block Kit and legacy attachments govern how a message is presented. A file attachment is an independent file resource with a name, file type, access permissions, and lifecycle. A message may introduce a file using text or Block Kit, yet constructing a layout does not mean a file was uploaded to Slack.

For a `payment-api` alert:

- Use Block Kit to display the heading "Service degraded", severity, timestamp, and an "Open incident" button.
- Legacy attachments might be how an older bot rendered similar info using `color`, `pretext`, `fields`, and `fallback`.
- A file attachment might be a diagnostic report or sanitized log uploaded for operations to download.

Do not stuff long logs into a text field just to simulate a file attachment. Evaluate size, sensitivity, retention period, and who is authorized to access the file before sharing it.

## 2. What is Block Kit?

Block Kit is Slack's system for building UIs out of blocks and nested components. For messages, applications typically pass a `blocks` array alongside fallback `text` in a `chat.postMessage` request. Each block serves a clear role: heading, paragraph, field group, image, context, divider, or action area.

Common blocks:

| Block | Purpose |
|---|---|
| `header` | Short, prominent heading |
| `section` | Content block or field group; can include an accessory |
| `divider` | Horizontal separator between parts |
| `context` | Captions or secondary metadata such as source and timestamp |
| `actions` | Group of buttons or interactive elements |
| `image` | Displays an image from a valid URL with alternative text |

Block Kit works across messages, modals, and App Home. Each surface has its own supported blocks and rules; do not assume every block or element works everywhere. When building messages, verify the schema of the specific block and Slack surface in use.

Example Block Kit payload:

```json
{
  "channel": "C0123456789",
  "text": "Alert: payment-api is degraded.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Service degraded"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*payment-api* is experiencing a high error rate. Operations needs to investigate immediately."
      }
    },
    {
      "type": "section",
      "fields": [
        {"type": "mrkdwn", "text": "*Severity*\nHigh"},
        {"type": "mrkdwn", "text": "*Status*\nInvestigating"},
        {"type": "mrkdwn", "text": "*Started*\n10:42 UTC"},
        {"type": "mrkdwn", "text": "*Incident ID*\nINC-2026-0042"}
      ]
    },
    {"type": "divider"},
    {
      "type": "context",
      "elements": [
        {"type": "mrkdwn", "text": "Source: Monitoring · Automated update"}
      ]
    }
  ]
}
```

Here, message-level `text` is meaningful fallback content. It helps notification previews, clients that do not render full blocks, and accessibility. Avoid leaving `text` empty or setting it to just "Notification" when readers need to know the nature of the alert.

## 3. What are legacy message attachments?

Before Block Kit became the standard way to compose message UIs, Slack used message attachments. An attachment typically included fields like `fallback`, `color`, `pretext`, `author_name`, `title`, `title_link`, `text`, `fields`, `image_url`, `thumb_url`, `footer`, and `ts`. Those fields produced the older styling—such as a colored side bar, linked title, and field list.

Example legacy attachment payload:

```json
{
  "channel": "C0123456789",
  "text": "Alert from monitoring",
  "attachments": [
    {
      "fallback": "payment-api has high error rate; incident INC-2026-0042",
      "color": "danger",
      "pretext": "Attention required",
      "title": "payment-api is degraded",
      "title_link": "https://status.example.com/incidents/INC-2026-0042",
      "text": "Operations is investigating the root cause.",
      "fields": [
        {"title": "Severity", "value": "High", "short": true},
        {"title": "Status", "value": "Investigating", "short": true}
      ],
      "footer": "Monitoring"
    }
  ]
}
```

Legacy attachments still appear in older messages and some existing integrations. They are not uploaded Slack files. The `attachments` key merely names a message structure; it does not mean Slack received a PDF, image, or log file.

For new UIs, prefer Block Kit because blocks have explicit schemas, more flexible layouts, and modern interactive elements. When maintaining legacy applications, you still need to understand legacy attachments to parse payloads, handle existing messages, or migrate gradually. Never remove `attachments` support without checking which consumers and templates still rely on it.

## 4. Comparing Block Kit and legacy attachments

| Criterion | Block Kit | Legacy attachments |
|---|---|---|
| Structure | Typed array of blocks and elements | Attachment object with legacy fields |
| Layout | Flexible, with rich block types | Fixed traditional presentation fields |
| Interactivity | Buttons, selects, date pickers, and surface-supported elements | May involve older interaction-model actions |
| Maintainability | Fits new UIs and modern schemas | Primarily needed for compatibility or legacy systems |
| Actual files | Does not upload files | Does not upload files |
| Client fallback | Provide appropriate message-level `text` | Usually has `fallback` inside the attachment and still needs proper text handling |

Block Kit is not simply a rename of legacy attachments. JSON structures, field names, and interaction handling differ. For example, an attachment's `color` sidebar has no single equivalent block in Block Kit. When migrating, convey severity through headings, text, icons, or context per the new design rather than trying to mirror every legacy property one-for-one.

Do not send both a full Block Kit block set and an attachment with duplicated content merely to maintain two UIs. When a transition period is needed, identify which clients and consumers still rely on attachments, test how Slack renders payloads containing both fields, and set an end-of-compatibility milestone. For new messages, keep a single primary layout source to avoid duplicated or cluttered content.

## 5. How do file attachments differ from message attachments?

A file attachment is an actual file object in Slack, such as:

- A PDF incident report.
- A dashboard screenshot.
- A log file stripped of sensitive information.
- A CSV export of operational metrics.
- An incident runbook document.

Files are uploaded using Slack's current Files API flow and can then be shared into permitted conversations. In the Slack Java SDK, choose the upload method supported by your SDK version, such as the `filesUploadV2` flow; for direct HTTP workflows, follow the external file upload steps documented in current Slack docs. Do not use deprecated upload endpoints or legacy method names without confirming their support status in your target API version.

General workflow:

1. Verify the file is an allowed type, within size limits, and free of secrets or unnecessary personal data.
2. Call the Files API to upload the file to Slack.
3. Complete the upload and specify the conversations authorized to receive the file.
4. Inspect the response and store the file ID or permalink as required by application policy.
5. Post a Block Kit or text message explaining what the file is and why readers should inspect it.

A message might say "Diagnostic report for INC-2026-0042 has been shared" and include a suitable link. Block Kit handles the introductory presentation and buttons to internal tools; the file remains a separate resource shared via the Files API.

File viewing permissions depend on the conversation where the file is shared and Slack policies. Never assume everyone who sees a message can download any file via a public URL. Avoid creating public links for sensitive logs or reports; prefer sharing in conversations with the right membership and verifying access permissions.

## 6. Sending Block Kit with the Slack Java SDK

The Slack Java SDK provides typed builders for creating blocks instead of manually stitching JSON. This makes the code express each component's role clearly and reduces field-naming bugs. The example below creates an alert message with a header, section, fields, divider, and context.

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.model.block.LayoutBlock;
import java.io.IOException;
import java.util.List;
import org.springframework.stereotype.Service;

import static com.slack.api.model.block.Blocks.asBlocks;
import static com.slack.api.model.block.Blocks.context;
import static com.slack.api.model.block.Blocks.divider;
import static com.slack.api.model.block.Blocks.header;
import static com.slack.api.model.block.Blocks.section;
import static com.slack.api.model.block.composition.BlockCompositions.asSectionFields;
import static com.slack.api.model.block.composition.BlockCompositions.asContextElements;
import static com.slack.api.model.block.composition.BlockCompositions.markdownText;
import static com.slack.api.model.block.composition.BlockCompositions.plainText;

@Service
public class SlackAlertPublisher {
    private final MethodsClient methods;

    public SlackAlertPublisher(MethodsClient methods) {
        this.methods = methods;
    }

    public String publish(String channelId, String incidentId)
            throws IOException, SlackApiException {

        List<LayoutBlock> blocks = asBlocks(
                header(h -> h.text(plainText("Service degraded"))),
                section(s -> s.text(markdownText(
                        "*payment-api* is experiencing a high error rate. Operations needs to investigate."))),
                section(s -> s.fields(asSectionFields(
                        markdownText("*Severity*\nHigh"),
                        markdownText("*Status*\nInvestigating"),
                        markdownText("*Incident ID*\n" + incidentId),
                        markdownText("*Source*\nMonitoring")))),
                divider(),
                context(c -> c.elements(asContextElements(
                        markdownText("Automated update from support system"))))
        );

        ChatPostMessageResponse response = methods.chatPostMessage(
                ChatPostMessageRequest.builder()
                        .channel(channelId)
                        .text("Alert: payment-api is degraded. Incident ID " + incidentId)
                        .blocks(blocks)
                        .build());

        if (response == null || !response.isOk() || response.getTs() == null) {
            String error = response == null ? "empty_response" : response.getError();
            throw new IllegalStateException(
                    "Slack rejected alert: " + error);
        }

        return response.getTs();
    }
}
```

This example shows builder organization; exact helper names or overloads may differ by the Slack Java SDK version in your project. Consult the Javadoc for your pinned dependency before copying code. The key point is that the request includes fallback `text` and structured `blocks`; `channelId` must be a configured conversation ID where the bot has posting permission.

If you draft layouts using Slack's Block Kit Builder, transfer the verified JSON into test fixtures or application templates. Never take an arbitrary user-provided payload and send it directly without validating schema and target destinations.

## 7. Adding interactive buttons in Block Kit

Block Kit can include buttons or other interactive elements. For example, an alert can provide "Open incident" or "Acknowledge" buttons. A button does not automatically execute a business action merely because the message was posted; the application must enable interactivity and handle interaction payloads at its configured endpoint.

Example `actions` block:

```json
{
  "type": "actions",
  "elements": [
    {
      "type": "button",
      "text": {
        "type": "plain_text",
        "text": "Acknowledge"
      },
      "action_id": "acknowledge_incident",
      "value": "INC-2026-0042",
      "style": "primary"
    },
    {
      "type": "button",
      "text": {
        "type": "plain_text",
        "text": "Open incident"
      },
      "url": "https://status.example.com/incidents/INC-2026-0042",
      "action_id": "open_incident"
    }
  ]
}
```

When a user clicks a button with `action_id`, Slack sends an interaction payload to the application's Request URL. The backend must verify the request signature with the Signing Secret, check the user, team, message, and incident ID, and then execute the authorized action. Never trust `value` as proof that the user is authorized to acknowledge any incident. Verify permissions in the business system before updating state.

Slack requires applications to respond rapidly to interactions; acknowledge the request within Slack's timeout (typically around three seconds) and offload longer work to a queue or background worker. If the message needs updating after a click, persist `channel` and `message ts` from the proper context and use the Web API with appropriate scopes. A button does not turn a message into a stateful workflow unless the backend manages that state.

## 8. Fallback content and accessibility

Block Kit renders attractively in Slack clients, yet applications should still provide clear message-level `text`. Slack can use this text for notification previews or surfaces that do not render blocks in full. Screen-reader users also need understandable content without inferring meaning from color or visual placement.

Best practices:

- Keep `text` concise while naming the event, service, and needed action.
- Use `header` for headings, `section` for explanations, and `fields` for label/value pairs.
- Never rely solely on `danger` or `warning` color to convey severity; write "High", "Warning", or "Resolved" explicitly.
- Provide meaningful `alt_text` for image blocks.
- Keep button labels short and action-oriented, avoiding two buttons with nearly identical labels but different meanings.
- Avoid overusing emojis, fields, or excessive sections that force heavy scrolling.
- Verify messages on desktop, mobile, and assistive modes.

If a Block Kit message embeds a chart image, state the key conclusion in text. An image must never be the sole place containing actionable information.

## 9. Migrating legacy attachments to Block Kit

When modernizing an older bot, you do not have to migrate every message at once. First, locate templates generating `attachments` and identify what information recipients actually need.

Common mapping approach:

| Legacy attachment | Suggested Block Kit equivalent |
|---|---|
| `pretext` | A `section` or `context` placed before the main content |
| `title` and `title_link` | `header` for the title; put links in `section` when needed |
| `text` | `section` with `mrkdwn` or `plain_text` as appropriate |
| `fields` | `section.fields` with individual label/value pairs |
| `color` | Convey severity via words, icons, and structure; do not rely solely on color |
| `footer` | `context` |
| `image_url` or `thumb_url` | `image` block or `section` accessory suited to the layout |
| Legacy `actions` | `actions` block with matching buttons or elements |
| `fallback` | Message-level fallback `text` with full core meaning |

Migration steps:

1. Inventory all legacy fields currently in use and identify which ones truly matter to recipients.
2. Design the equivalent Block Kit layout with fallback `text`.
3. Validate links, image URLs, button actions, and per-block limits.
4. Test in a development workspace and compare readability across clients.
5. If older consumers require compatibility, plan payload handling for the transition period while avoiding rendering duplicate content.
6. Roll out templates incrementally, monitor errors, and remove legacy code once no consumers depend on it.

Never convert `fallback` into an identical visible block while keeping the legacy attachment in the same message without testing first. Verify how Slack renders payloads containing both `blocks` and `attachments`, as well as how downstream consumers read the message. For new messages, make Block Kit the primary layout source.

## 10. Sharing files alongside a Block Kit message

If an alert needs to include a log file or report, separate the two operations:

1. Upload and share the file via the Files API to the authorized conversation.
2. Post a Block Kit message explaining the file's contents, incident ID, and next action.

Example message content:

```text
Diagnostic report for INC-2026-0042 has been shared in the channel.
The file has been stripped of tokens, credentials, and customer data.
Download only if you are authorized to work on this incident.
```

Do not assume a URL in `image_url`, `title_link`, or `ref_url` uploads a file. Link fields only reference existing resources; they do not create a Slack file object. When a file must be stored in Slack, use the Files API and manage sharing permissions separately.

Before uploading, inspect the file for secrets, emails, customer information, or sensitive operational data. When sharing logs, filter or redact sensitive fields before upload. Configure retention and deletion policies per organizational requirements; a Block Kit message does not replace file lifecycle management.

## 11. Payload limits and Block Kit testing

Block Kit enforces limits on block count, text length, and elements per block. Limits can differ across messages, modals, the Home tab, and individual block types. Before deploying, check current Slack documentation limits for each block type rather than applying one uniform limit across all surfaces.

Applications should validate payloads before calling Slack:

- `blocks` is a valid array and each block has `type` and required fields.
- `action_id` is unique within the required scope so the backend routes actions cleanly.
- `text` or `plain_text` has content within element length limits.
- URLs use HTTPS and belong to trusted origins where required by policy.
- `alt_text` is meaningful for images.
- Dynamic content is properly escaped or encoded before entering `mrkdwn`.
- No tokens, webhook URLs, or sensitive data appear in blocks, attachments, or files.

Cases to test:

1. Block Kit message includes fallback `text` and renders properly on Slack desktop/mobile.
2. Header, section, fields, context, and divider appear in the expected order.
3. Messages with empty or oversized dynamic inputs are handled before sending.
4. Legacy attachments continue to be parsed properly by consumers needing compatibility.
5. New messages do not accidentally duplicate content when both `blocks` and `attachments` are present.
6. Buttons send expected `action_id`, value, and message context; backend verifies signatures and user permissions.
7. File upload succeeds before the message announcing the file is posted.
8. Sensitive files are rejected or sanitized prior to upload.
9. Oversized payloads are caught in unit tests rather than failing only in production.
10. Logs never contain tokens, webhook URLs, or sensitive file contents.

Use Slack Block Kit Builder to prototype layouts, yet still run integration tests with a real app because permissions, interactivity, file sharing, and rendering depend on workspace configuration. Test messages in sandbox channels; never use production channels to test state-mutating buttons or sample file uploads.

## 12. Example representation choices for a support system

Suppose a support application has three requirements:

- A `SERVICE_DEGRADED` alert needs a title, severity, status, and open-incident button: use Block Kit.
- A legacy bot sends reports via `attachments` with `color`, `fields`, and `fallback`: continue reading legacy payloads during transition, then migrate the template to Block Kit.
- An incident needs to provide a diagnostic file: upload the file via the Files API, share it in the appropriate channel, and post a Block Kit message describing the file.

For new alerts, the Spring service constructs `blocks` from validated business data, sets clear fallback `text`, and sends via `chat.postMessage`. When an on-call responder clicks "Acknowledge", the interactivity endpoint verifies the request, checks that the user is authorized to claim the incident, and updates the source system. If the message needs updating, the application calls the Web API using saved `channel` and `ts`. Log files are uploaded separately and shared only in conversations with authorized members.

This design keeps clear boundaries: Block Kit formats message content; legacy attachments are maintained solely for compatibility; the Files API manages real files; and the backend remains responsible for authentication, authorization, and action execution. As a result, notifications stay readable without confusing a message layout with a shared document.

## References

- [Slack: Block Kit](https://docs.slack.dev/block-kit/)
- [Slack: Block Kit blocks](https://docs.slack.dev/reference/block-kit/blocks/)
- [Slack: Message attachments](https://docs.slack.dev/messaging/attachments/)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: Files API](https://docs.slack.dev/messaging/working-with-files/)
- [Slack: Interactivity](https://docs.slack.dev/interactivity/handling-user-interaction/)

## Conclusion

Block Kit is the modern way to build message layouts using structured blocks and interactive elements. Legacy attachments are an older message format still needed when maintaining existing integrations; they are not files. File attachments are resources uploaded and shared via the Files API with their own access controls and lifecycle. Prefer Block Kit for new messages, provide fallback `text`, migrate legacy attachments in a controlled manner, and upload files via the Files API flow. Keeping these three concepts distinct enables Java/Spring applications to deliver readable, maintainable notifications and share documents within the right scope.
