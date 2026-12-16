# Blocks, elements, composition objects, and display order

Block Kit is Slack's UI component system for presenting messages and interactive views. A Block Kit payload is not a single text string: it is a list of blocks; each block can contain elements and composition objects according to the structure defined by Slack. Understanding these three layers properly helps Java/Spring applications create readable alerts, place action buttons in the right positions, and handle interactions without confusing display structure with sending permissions.

In `SUPPORT_NOTIFICATION_SLACK`, an application can send Block Kit payloads via the Slack Web API `chat.postMessage` using the Slack SDK or via Incoming Webhooks when the webhook and payload support it. Block Kit determines message content and layout. Tokens, OAuth scopes, installations, channel IDs, and thread timestamps are still managed separately according to the delivery mechanism.

## 1. The three-layer model

A Block Kit message typically has a top-level `blocks` array. Each item in the array is a block. A block can contain elements or composition objects depending on the block type.

| Layer | Role | Examples |
|---|---|---|
| Block | High-level layout component, stacked as rows in a message or view | `section`, `header`, `divider`, `context`, `actions`, `image`, `input` |
| Element | Control or content component placed inside certain blocks | `button`, `static_select`, `datepicker`, `checkboxes`, `plain_text_input` |
| Composition object | Small data object used to describe text, options, or behavior configuration | text object, `option`, `option_group`, `confirm`, `dispatch_action_config` |

For example, a `section` block contains a text object and may have a button as an `accessory`. The button is an element; the button's label is a text composition object. Both the section and the button live in the block structure, but they are not at the same level and cannot substitute for one another.

```mermaid
flowchart TD
    A[Message payload] --> B[blocks array]
    B --> C[Block: section]
    B --> D[Block: divider]
    B --> E[Block: actions]
    C --> F[Composition: text object]
    C --> G[Element: button accessory]
    E --> H[Element: select]
    H --> I[Composition: option objects]
```

## 2. Block: the high-level layout unit

A block defines a portion of the UI and usually has a `type` field. Some blocks have a `block_id` to identify the block in interactive payloads. Common blocks when sending alerts include:

| Block | Purpose | Common fields or content |
|---|---|---|
| `header` | Short, prominent heading | `text` as a plain-text object |
| `section` | Main content, optionally combining fields and an accessory | `text`, `fields`, `accessory` |
| `divider` | Visual separator between sections | Usually only needs `type` and an optional `block_id` |
| `context` | Metadata or secondary notes in smaller typography | `elements` containing appropriate text or image elements |
| `image` | Displays an image | `image_url`, `alt_text`, optionally `title` |
| `actions` | Groups interactive controls into a row | `elements` such as buttons or selects |
| `input` | Data input field in an interactive view, usually a modal | `label`, `element`, `optional`, `dispatch_action` |

Slack also provides blocks for other specific content and surfaces, such as `rich_text`, `file`, `video`, or `table`. Not every block fits every surface or every use case. When designing alert messages, prefer simple, widely supported blocks and check the corresponding block documentation if you use specialized features.

### `section`: flexible content block

`section` is suitable for presenting incident descriptions, status, recipient information, or a group of fields. It can contain plain text/Markdown `text`, `fields` for displaying short values in columns, and an `accessory` such as a supported button, image, or select.

Example:

```json
{
  "type": "section",
  "block_id": "incident_summary",
  "text": {
    "type": "mrkdwn",
    "text": "*Payment error*\nThe `payment-api` service returned errors while processing transactions."
  },
  "fields": [
    {"type": "mrkdwn", "text": "*Severity*\nP1"},
    {"type": "mrkdwn", "text": "*Environment*\nProduction"}
  ],
  "accessory": {
    "type": "button",
    "action_id": "open_incident",
    "text": {"type": "plain_text", "text": "Open incident"},
    "value": "INC-1042"
  }
}
```

In this example, `section` is the block; `button` is the element placed in the `accessory` slot; and the text objects in `text` and `fields` are composition objects. `action_id` helps the backend identify the action type when Slack sends an interactive payload.

### `actions`: control group

`actions` is used to place one or more interactive elements into a group, such as an "Acknowledge" button, a severity select menu, or an action menu. The order of items in `elements` also determines display order. Each interactive element should have an appropriate `action_id` so listeners can distinguish actions.

### `input`: input field in views

`input` is commonly used in modals to ask users to enter data or select values. Inside the block is an element such as `plain_text_input`, `static_select`, `datepicker`, or other supported controls. Do not put `input` into regular messages if that surface does not support this block; use a modal or an appropriate view instead.

## 3. Element: controls nested inside blocks

An element is a concrete component that a user can click, select, or type into. An element is not a top-level block. Valid placement depends on the element type and block type: for example, a button can be an `accessory` in a `section` or an item of `actions`; `plain_text_input` typically lives inside a modal's `input` block.

| Element | Purpose | Common locations |
|---|---|---|
| `button` | Triggers an action | `section.accessory`, `actions.elements` |
| `static_select` | Selects from a predefined list of options | `section.accessory`, `actions.elements`, `input.element` |
| `external_select` | Searches options from an external data source via options requests | Supported select locations |
| `multi_static_select` | Selects multiple static options | `actions` or `input` as supported |
| `users_select`, `conversations_select` | Selects a Slack user or conversation | Supported element locations |
| `datepicker`, `timepicker` | Picks a date or time | Accessory, actions, or input depending on type |
| `checkboxes`, `radio_buttons` | Selects multiple or single choices | `actions` or `input` |
| `overflow` | Displays a compact action menu | `section.accessory` or supported locations |
| `plain_text_input` | Text input | Usually the element of an `input` block in a modal |

You cannot arbitrarily place any element into any block. For instance, `plain_text_input` is not a standalone block; it is an element placed inside an `input` block of a view. When choosing an element, verify the exact locations allowed by Slack and the limits of each type.

### Identifying interactive elements

An interactive element usually has an `action_id`, an application-defined string to identify the action. A button can have a `value` to send a business identifier such as `INC-1042`; a select can return the chosen option. `action_id` and `value` are not secrets, are not OAuth scopes, and do not authenticate the user on their own.

Button example:

```json
{
  "type": "button",
  "action_id": "ack_incident",
  "text": {
    "type": "plain_text",
    "text": "Acknowledge"
  },
  "value": "INC-1042",
  "style": "primary"
}
```

The backend must verify the Slack request (for example, using the signing secret in HTTP mode), check whether the user is authorized to perform the business operation, and validate `value` against internal data. Do not trust `value` just because it appears in a button payload.

## 4. Composition objects: data nested in blocks or elements

A composition object does not create an additional layout row. It describes content or configuration for a block/element. Common types include:

| Composition object | Purpose | Example fields |
|---|---|---|
| Text object | Describes plain text or Markdown text | `type`, `text`, sometimes `emoji` or `verbatim` |
| Option object | A choice in a select, checkbox, or radio group | `text`, `value`, `description`, `url` depending on type |
| Option group | Groups options together | `label`, `options` |
| Confirm object | Asks the user to confirm before an action | `title`, `text`, `confirm`, `deny` |
| Dispatch action config | Controls when actions are dispatched on input interaction | `trigger_actions_on` |
| Filter object | Restricts conversation types available for selection | `include`, `exclude_external_shared_channels`, `exclude_bot_users` depending on schema |

### Text objects: `plain_text` and `mrkdwn`

A text object typically has `type` set to `plain_text` or `mrkdwn`:

- `plain_text` displays text verbatim. Use it for button labels, headings, or content that does not need Markdown formatting.
- `mrkdwn` enables Slack's formatting syntax such as `*bold*`, `_italic_`, line breaks, and appropriate Slack references.

Do not assume standard GitHub Markdown is fully supported by Slack. Links, user/channel mentions, and specialized formatting should follow Slack syntax. Untrusted user input or logs must be escaped or placed in appropriate plain text fields to avoid unintended formatting.

### Options and option groups

An option object usually has `text` as a plain-text object and `value` as a string that the backend receives when the user selects it. `value` should be a short business code, not a token or sensitive data. An option group only groups options to make long lists easier to browse; it is not a standalone block.

Select example:

```json
{
  "type": "static_select",
  "action_id": "select_severity",
  "placeholder": {
    "type": "plain_text",
    "text": "Select severity"
  },
  "options": [
    {
      "text": {"type": "plain_text", "text": "P1 - Critical"},
      "value": "P1"
    },
    {
      "text": {"type": "plain_text", "text": "P2 - High"},
      "value": "P2"
    }
  ]
}
```

## 5. Display order is determined by the `blocks` array

Slack renders blocks in the order they appear in the payload's `blocks` array. The first block appears first, followed by the next. There is no CSS `order` property or arbitrary coordinates to move a block to any position. If you want to change the layout, reorder the elements in the array before sending or updating the message/view.

Example ordered alert message:

1. `header`: incident title.
2. `section`: description, severity, and affected service.
3. `divider`: separates content sections.
4. `section`: guidance or investigation details.
5. `actions`: acknowledge button and action menu.
6. `context`: event ID, update time, or alert source.

```json
{
  "text": "P1: payment-api is failing. Open incident INC-1042 to investigate.",
  "blocks": [
    {
      "type": "header",
      "text": {"type": "plain_text", "text": "Incident P1: payment-api"}
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Status:* Disrupted\n*Impact:* Payment transactions are failing"
      }
    },
    {"type": "divider"},
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Check the `payment-api` dashboard and logs. Post progress updates in this thread."
      }
    },
    {
      "type": "actions",
      "block_id": "incident_actions",
      "elements": [
        {
          "type": "button",
          "action_id": "ack_incident",
          "text": {"type": "plain_text", "text": "Acknowledge"},
          "value": "INC-1042",
          "style": "primary"
        },
        {
          "type": "button",
          "action_id": "open_runbook",
          "text": {"type": "plain_text", "text": "Runbook"},
          "url": "https://example.com/runbooks/payment-api"
        }
      ]
    },
    {
      "type": "context",
      "elements": [
        {"type": "mrkdwn", "text": "Event `evt-9021` · Source: monitoring"}
      ]
    }
  ]
}
```

Inside an `actions` block, elements are arranged in the order of `elements`. Inside `context`, elements are also presented in list order. `section.fields` are arranged in columns managed by Slack; `accessory` sits beside the section content according to Slack's layout. Thus, array order dictates overall order, while placement within a block follows that block's schema and rendering rules.

On small screens or across different surfaces, Slack may adjust presentation to fit the available space. Do not rely on exact pixel positions. Put important information first, use headers and dividers to establish hierarchy, and keep primary actions easy to find.

## 6. `block_id` and `action_id` in interactions

`block_id` identifies a block in a message or view; `action_id` identifies an interactive element so the application knows which listener should handle it. The two fields serve different levels.

| Field | Attached to | Purpose |
|---|---|---|
| `block_id` | Block | Identifies the UI region or block that originated the interaction |
| `action_id` | Interactive element | Classifies the action such as `ack_incident` or `select_severity` |
| `value` | Interactive element | Sends a reference code or business value back to the backend |

Use meaningful IDs that are unique within the corresponding message/view context. When updating an interactive message or view, generate appropriate IDs for the new layout version according to Slack's rules so stale payloads are not misinterpreted. Do not use `block_id` or `action_id` as a substitute for authorization checks; the backend must verify the user, workspace, message, and business state before executing an action.

When Slack sends an interaction payload, the backend can receive details about the user, team, container, message/view, and triggered action. Use these fields to cross-check the installation and context, then invoke business logic. In HTTP mode, verify the signature using the signing secret before parsing and processing the payload; in Socket Mode, handle envelopes according to the configured connection mechanism.

## 7. Sending Block Kit with the Java Slack SDK

The Slack SDK for Java provides models and builders for blocks, elements, and composition objects. The following example creates a section with a button accessory, a divider, and a context block:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.model.block.Blocks;
import com.slack.api.model.block.LayoutBlock;
import com.slack.api.model.block.SectionBlock;
import com.slack.api.model.block.DividerBlock;
import com.slack.api.model.block.ContextBlock;
import com.slack.api.model.block.composition.MarkdownTextObject;
import com.slack.api.model.block.composition.PlainTextObject;
import com.slack.api.model.block.element.ButtonElement;
import java.util.List;

public class IncidentBlockPublisher {
    private final MethodsClient methods;

    public IncidentBlockPublisher(MethodsClient methods) {
        this.methods = methods;
    }

    public String publish(String channelId, String incidentId) throws Exception {
        List<LayoutBlock> blocks = Blocks.asBlocks(
            SectionBlock.builder()
                .blockId("incident_summary")
                .text(MarkdownTextObject.builder()
                    .text("*Payment error*\nThe `payment-api` service is disrupted.")
                    .build())
                .accessory(ButtonElement.builder()
                    .actionId("ack_incident")
                    .text(PlainTextObject.builder().text("Acknowledge").build())
                    .value(incidentId)
                    .style("primary")
                    .build())
                .build(),
            DividerBlock.builder().build(),
            ContextBlock.builder()
                .elements(List.of(MarkdownTextObject.builder()
                    .text("Source: monitoring").build()))
                .build()
        );

        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text("Payment alert: " + incidentId)
            .blocks(blocks)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack message failed: " + response.getError()
            );
        }
        return response.getTs();
    }
}
```

This example assumes `MethodsClient` has been created with the bot token of the right installation carrying the `chat:write` scope, and that the bot has access to the channel. Builder names and overloads may vary depending on the Slack SDK version in use; check your actual dependency when integrating. If using an Incoming Webhook, you can send the same Block Kit structure via a webhook client, though standard webhook responses do not return the message `ts`.

The message-level `text` field serves as a useful fallback for notification previews and accessibility, especially when a message has blocks. Do not rely solely on buttons or images to convey critical information; core content must be expressed in appropriate text.

## 8. Limits and design rules

Block Kit enforces limits by block type and display surface. Regular messages support up to 50 blocks; modals and the Home tab support up to 100 blocks under Slack's common limits. Individual blocks also have their own limits, such as text length, number of fields, or number of elements. Check the specific block documentation when payloads approach limits and handle validation errors from Slack.

Some design principles:

- Only use blocks and elements supported on the target surface: message, modal, or Home tab.
- Put important content at the top; do not force recipients to read multiple secondary blocks to understand an alert.
- Use `header`, `section`, `divider`, and `context` to create hierarchy; do not overuse blocks purely for decoration.
- Use `plain_text` for labels and content that does not require formatting; use `mrkdwn` when emphasis or Slack-syntax links are needed.
- For buttons and selects, use meaningful `action_id` values and short `value` strings without secrets.
- Keep message-level fallback text where appropriate; do not leave critical information only inside images or controls.
- Respect option, element, text-length, and block-count limits for each type.
- Treat user-supplied payloads as untrusted data; escape Markdown content and validate action values on the backend.
- Check message previews on both desktop and mobile; Slack adjusts layout based on surface and display size.

## 9. Testing structure and display order

Test both the JSON/model before sending and the interactive behavior after Slack receives the message:

1. **Schema:** every block has a valid `type` and contains all required fields.
2. **Nesting:** elements sit in allowed locations; composition objects match their schemas.
3. **Order:** the `blocks` array preserves the expected order of title, content, dividers, actions, and metadata.
4. **Element order:** buttons/selects inside `actions.elements` appear in the intended order.
5. **IDs:** `block_id` and `action_id` do not collide unexpectedly; listeners map actions accurately.
6. **Fallback:** the message has suitable fallback text and primary information remains readable when buttons cannot be used.
7. **Limits:** block counts, text lengths, fields, and options stay within each block/surface's limits.
8. **Permissions:** the token has the `chat:write` scope, the bot has access to the conversation, and the installation matches the workspace.
9. **Interaction:** buttons/selects return expected payloads; the backend verifies requests and checks user permissions before processing.
10. **Responsive:** check on desktop/mobile to ensure content order remains clear when the layout adapts.

If Slack returns `invalid_blocks` or parameter errors, record the error code, destination key, and correlation ID; avoid logging tokens or sensitive data. You can validate JSON with unit tests first, then post to a test workspace to confirm Slack renders it properly. Do not treat HTTP 200 as sufficient if the Web API response has `ok: false`.

When designing with Block Kit, keep clear boundaries: blocks build layout, elements provide controls, and composition objects describe inner data. The `blocks` array determines overall order; each block's schema governs element placement and nested content. This structure keeps Slack alerts readable and actionable while honoring your Java/Spring application's routing, tokens, and authorization rules.
