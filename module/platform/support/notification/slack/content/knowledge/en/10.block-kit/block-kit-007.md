# Limits on block count, text length, and element types by surface

Block Kit lets you build structured Slack messages using blocks such as `header`, `section`, `context`, `actions`, and interactive elements such as buttons or selects. Each Slack surface has its own limits: messages sent to channels, modals shown in interactive dialogs, and the app's Home tab. A JSON-valid payload can still be rejected by Slack if it exceeds block counts, text lengths, nested item counts, or uses a block type unsupported on that surface.

In Java/Spring applications, treat building Block Kit payloads as a schema-controlled step. The formatter produces the content; a validation step checks limits for the target surface; then the adapter serializes and sends to Slack. This catches invalid payloads before alerts are sent to operational channels, avoiding retries on payloads guaranteed to be rejected.

```mermaid
flowchart TD
    A[Business data] --> B[Select surface]
    B --> C[Build blocks and elements]
    C --> D[Validate supported block types]
    D --> E[Validate counts and lengths]
    E --> F{Payload valid?}
    F -->|Yes| G[Serialize UTF-8 JSON]
    F -->|No| H[Return validation error]
    G --> I[Slack API or Incoming Webhook]
    I --> J[Read response and record result]
```

## 1. Three primary Block Kit surfaces

Block Kit is used across three main surfaces:

| Surface | How it is displayed | Common APIs | Total block limit |
|---|---|---|---:|
| Message | Message in a channel or DM | `chat.postMessage`, `chat.update`, Incoming Webhooks | 50 |
| Modal | Interactive dialog opened over the Slack UI | `views.open`, `views.push`, `views.update` | 100 |
| Home tab | Dedicated app home view in a workspace | `views.publish` | 100 |

These limits apply to the `blocks` array of each individual surface. You do not sum blocks across multiple messages or views. A 50-block message cannot borrow the 100-block limit of a modal. Likewise, a 100-block modal does not mean you can send 100 blocks to a channel.

For notification systems, a message is usually the primary surface. Modals and the Home tab are appropriate when the application needs users to inspect details or submit choices inside the Slack UI. Do not create a modal just to display a simple alert; a concise message in a channel is easier to track and requires fewer clicks.

## 2. Selecting block types by surface

Common blocks have varying levels of support. The following table focuses on blocks frequently seen in notification and interaction workflows; it is not an exhaustive list of every block or API variant.

| Block | Message | Modal | Home tab | Purpose |
|---|:---:|:---:|:---:|---|
| `section` | Yes | Yes | Yes | Main content, text, and fields |
| `header` | Yes | Yes | Yes | Short heading |
| `context` | Yes | Yes | Yes | Metadata or supporting notes |
| `divider` | Yes | Yes | Yes | Separates content groups |
| `image` | Yes | Yes | Yes | Image with alternative text |
| `actions` | Yes | Yes | Yes | Group of interactive elements |
| `input` | No | Yes | No | Data input field inside a modal |

Specialized blocks, such as blocks displaying files or videos, have their own requirements and support scope. If using a block outside this common set, check the Block Kit reference for that exact block type and surface before implementing. Never assume a block supported in messages also works in modals or the Home tab.

### Message

Messages deliver notifications to channels or DMs. A payload typically includes top-level `text` and optionally `blocks`. `text` provides meaningful fallback content when blocks cannot render in full or are read by assistive technology. For Incoming Webhooks, the URL is bound to a configured channel; for `chat.postMessage`, the application passes the channel ID.

Messages support presentation blocks such as `section`, `header`, `context`, `divider`, `image`, and `actions`. Interactive elements in messages require the Slack app to enable Interactivity and configure an interaction endpoint if the app expects callbacks. A button with `url` merely navigates the user; it does not automatically post an action payload to the backend.

### Modal

A modal is a view with a title, block content, and optional submit/close buttons. The `input` block is designed for modals to collect user input. Each input block requires a label and an appropriate element, such as `plain_text_input`, a select, or a datepicker. When opening or pushing a view via `views.open` or `views.push`, you must supply a valid `trigger_id` from a Slack interaction flow.

Modals have view-level fields such as `title`, `submit`, `close`, `callback_id`, and `private_metadata`. These fields have their own limits and do not count toward the block count. For example, text in `title`, `submit`, and `close` is much shorter than section content; never apply the 3,000-character section limit to those fields.

### Home tab

The Home tab is a persistent, per-user interface for a Slack app. The application publishes the view using `views.publish`; content can include presentation blocks and supported interactive elements. The Home tab suits displaying subscription status, watched services, or personal settings.

The Home tab is not a channel message. Do not rely on message-level fallback `text` when designing a Home tab; construct the view according to the Home tab schema. When updating, handle user IDs and view state properly per the Slack API.

## 3. Common count and length limits

Important limits for commonly used blocks and elements:

| Component | Common limit |
|---|---:|
| Blocks in a message | Max 50 |
| Blocks in a modal | Max 100 |
| Blocks in a Home tab | Max 100 |
| `section.text` | Max 3,000 characters |
| `section.fields` | Max 10 items |
| Each field in a section | Max 2,000 characters |
| `header.text` | Max 150 characters |
| `context.elements` | Max 10 items |
| `actions.elements` | Max 25 items |
| Button text | Max 75 characters |
| `block_id` | Max 255 characters |
| `action_id` | Max 255 characters |
| Image `alt_text` | Max 2,000 characters |

These are common limits to check when constructing payloads; some elements impose additional limits on placeholders, options, values, URLs, or confirmation dialogs. Slack may update limits, and limits can differ across identically named fields on different block types. Before release, cross-check the Block Kit reference for each object in use.

For the message API, top-level `text` has its own limit (commonly documented by Slack as up to 40,000 characters). Do not apply this number to `section.text`, `header.text`, or button labels. Every field must obey its own limit.

API character units do not necessarily equal visible glyphs or emojis. In Java, `String.length()` counts UTF-16 code units. When truncating accented Vietnamese text or combined emojis, never split in the middle of a surrogate pair or grapheme cluster. Truncate along safe boundaries while still respecting API limits.

## 4. Specific limits of common blocks

### Section block

`section` can contain `text`, `fields`, and an `accessory`. `text` can be up to 3,000 characters long. If `fields` is used, the array holds at most 10 items and each field is at most 2,000 characters. Each field is a text object; do not place other block objects inside `fields`.

Structurally valid example:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Payment failed*\nTransaction PAY-1042 needs investigation."
  },
  "fields": [
    { "type": "mrkdwn", "text": "*Payment*\nPAY-1042" },
    { "type": "mrkdwn", "text": "*Environment*\nproduction" }
  ]
}
```

Do not cram full stack traces into a section. Keep `text` brief, use `fields` for structured data, and link to a details page when more context is needed.

### Header block

`header.text` uses a `plain_text` text object and has a 150-character limit. A header should be a short title like "Payment failed" or "Deployment completed". Do not put long descriptions, log lines, or remediation instructions into a header.

### Context block

`context.elements` has a maximum of 10 items. Context elements are typically text objects or image elements per the supported schema. Use context for service, environment, timestamp, or short correlation IDs. If substantial primary information must be shown, move it to a section instead of adding lots of context elements.

### Actions block

`actions.elements` has a maximum of 25 items. Each item must be an interactive element type supported by the actions block. You cannot arbitrarily place a `section` or `input` block inside the elements array.

An actions block packed with many buttons or selects quickly becomes hard to use on small screens. Include only genuinely necessary actions. When many choices or data entry workflows are needed, consider opening a modal rather than crowding every control into a single message.

### Image block

An image block requires a valid image URL and `alt_text` describing the image's meaning. `alt_text` is limited to 2,000 characters. Do not use images in place of critical information when users cannot load images or rely on screen readers. Keep core descriptions in text/sections and provide helpful alternative text.

## 5. Limits of interactive elements

Blocks can contain elements, and each element also has its own schema and limits. Common values to validate:

| Element/field | Common limit | Notes |
|---|---:|---|
| Button `text` | 75 characters | Short label using plain text |
| Button `value` | 2,000 characters | Application data sent back on interaction |
| Button `action_id` | 255 characters | Handler identifier; should be stable and unique within block scope |
| Button `url` | 3,000 characters | Use only valid, controlled URLs |
| Select `placeholder` | 150 characters | Short guidance text for the user |
| Option `text` | 75 characters | Option label |
| Option `value` | 150 characters | Internal value returned to the application |
| Overflow options | Max 5 | Keep menus short and easy to pick from |
| Select options | Typically max 100 | Check specifics by select type and option groups |

These limits are common baselines and do not replace individual element schemas. For example, multi-select, external select, conversation select, and user select have distinct attributes. `initial_option`, `initial_options`, `max_selected_items`, `min_query_length`, and `response_url` also carry element-specific rules.

Do not use `value` to store entire business objects or sensitive data. Send a short reference code and let the backend look up details from a trusted source. Never store secrets, tokens, or sensitive personal information in `action_id`, `value`, `block_id`, or URLs.

## 6. Block ID and Action ID

`block_id` and `action_id` help the application identify the block or element when Slack sends an interaction payload. They are not channel IDs, user IDs, or security keys.

- `block_id` has a max of 255 characters. It should be unique within a message/view and updated when generating a new block version during updates if the flow needs to distinguish versions.
- `action_id` has a max of 255 characters. Use meaningful names such as `acknowledge_incident` or `open_ticket` rather than opaque random strings.
- Avoid putting user IDs or unnecessary dynamic data into `action_id`; interaction payloads already provide context fields identifying the user and view.
- The backend must verify interaction requests via Slack's signing mechanism and check business permissions. Do not trust `value` or metadata solely because they arrived from the Slack client.

Example:

```json
{
  "type": "actions",
  "block_id": "incident_actions_v1",
  "elements": [
    {
      "type": "button",
      "action_id": "acknowledge_incident",
      "text": {
        "type": "plain_text",
        "text": "Acknowledge"
      },
      "value": "INC-2081"
    }
  ]
}
```

The button above requires Interactivity enabled in the Slack app and a backend handler for `acknowledge_incident`. If a button only opens a URL, no callback is needed for navigation; however, the URL must still come from a valid route without sensitive data.

## 7. Specific limits of Modals and Home tabs

Modals and the Home tab both use views with `blocks`, but they have distinct view-level fields.

| View field | Modal | Home tab | Notes |
|---|:---:|:---:|---|
| `type` | `modal` | `home` | Must match the surface |
| `title` | Yes | No | Modal title has a short limit (24 characters) |
| `submit` | Optional | No | Submit button label has a 24-character limit |
| `close` | Optional | No | Close button label has a 24-character limit |
| `blocks` | Yes | Yes | Up to 100 blocks |
| `callback_id` | Optional | Optional | Used to identify the view in the application |

Modals may use `private_metadata` to keep a reference ID for the workflow. Limits for metadata and `callback_id` are defined separately; do not use them to store large payloads. The Home tab is published per user and requires proper view-state update handling. Both surfaces must adhere to the block and element types supported in views.

Example modal with an input:

```json
{
  "type": "modal",
  "title": {
    "type": "plain_text",
    "text": "Update ticket"
  },
  "submit": {
    "type": "plain_text",
    "text": "Save"
  },
  "close": {
    "type": "plain_text",
    "text": "Cancel"
  },
  "blocks": [
    {
      "type": "input",
      "block_id": "ticket_note",
      "label": {
        "type": "plain_text",
        "text": "Resolution notes"
      },
      "element": {
        "type": "plain_text_input",
        "action_id": "note_value",
        "multiline": true
      }
    }
  ]
}
```

An `input` block fits modals to collect data. Do not place this block into `chat.postMessage` or Incoming Webhook message payloads. When interaction is needed inside a message, use supported elements in `actions` or a `section` accessory, and open a modal when lengthy data input is required.

## 8. Choosing the right element inside each block

Common elements and their proper contexts:

| Element | Common placement | Purpose |
|---|---|---|
| `button` | `actions`, `section.accessory` | Trigger a clear action or open a URL |
| `static_select` | `actions`, `section.accessory`, `input` in modals | Pick from a small known list |
| `external_select` | Supported select locations | Dynamically search options via options endpoint |
| `users_select` | Supported select locations | Select a Slack user |
| `conversations_select` | Supported select locations | Select a conversation |
| `checkboxes` | Supported interactive locations | Select multiple independent values |
| `radio_buttons` | Supported interactive locations | Select one value from a small group |
| `datepicker` | Supported interactive locations | Select a date |
| `plain_text_input` | `input` block in modals | Enter text |

Not every element is valid in every slot. For example, `plain_text_input` belongs inside a modal's `input` block; it cannot be placed arbitrarily in a message's `actions` block. An element may be valid in `section.accessory` yet invalid in `context.elements`. Check the allowed child elements of the parent block in the Block Kit reference.

## 9. Validating payloads before sending

Validate payloads step by step:

1. Identify the surface: message, modal, or Home tab.
2. Check the surface's maximum block count.
3. For each block, verify `type` and required fields.
4. Check nested item counts, such as `section.fields`, `context.elements`, and `actions.elements`.
5. Check lengths for text, labels, placeholders, values, URLs, and IDs per element.
6. Verify each element is permitted in its target placement.
7. Verify the payload serializes to valid JSON and contains no sensitive data.
8. Test-send to a test workspace/channel and inspect Slack's response.

Do not check only the total character count of the entire payload. A short payload can still be invalid because it has 11 section fields; another payload might have few blocks yet exceed the 150-character limit on `header.text`. Validation must understand nested block structures.

## 10. Example limit validation in Java

You can build a validator per surface and required constraints. The following example illustrates checking block counts, section text, fields, headers, and actions. This is not a complete validator for all of Block Kit; any additional element requires matching rules.

```java
import java.util.List;
import java.util.Map;

public class BlockKitValidator {
    public void validateMessage(List<Map<String, Object>> blocks) {
        if (blocks == null) {
            return;
        }
        if (blocks.size() > 50) {
            throw new IllegalArgumentException("Message can have at most 50 blocks");
        }

        for (Map<String, Object> block : blocks) {
            String type = (String) block.get("type");
            switch (type == null ? "" : type) {
                case "header" -> validateHeader(block);
                case "section" -> validateSection(block);
                case "context" -> validateListSize(block, "elements", 10);
                case "actions" -> validateListSize(block, "elements", 25);
                default -> { }
            }
        }
    }

    private void validateHeader(Map<String, Object> block) {
        Map<String, Object> text = (Map<String, Object>) block.get("text");
        String value = text == null ? null : (String) text.get("text");
        if (value == null || value.length() > 150) {
            throw new IllegalArgumentException("header.text must be at most 150 characters");
        }
    }

    private void validateSection(Map<String, Object> block) {
        Map<String, Object> text = (Map<String, Object>) block.get("text");
        if (text != null) {
            String value = (String) text.get("text");
            if (value != null && value.length() > 3000) {
                throw new IllegalArgumentException("section.text exceeds 3000 characters");
            }
        }

        Object rawFields = block.get("fields");
        if (rawFields instanceof List<?> fields) {
            if (fields.size() > 10) {
                throw new IllegalArgumentException("section.fields allows at most 10 items");
            }
            for (Object rawField : fields) {
                if (rawField instanceof Map<?, ?> field) {
                    Object rawText = field.get("text");
                    if (rawText instanceof String value && value.length() > 2000) {
                        throw new IllegalArgumentException("Each section field can be at most 2000 characters");
                    }
                }
            }
        }
    }

    private void validateListSize(Map<String, Object> block, String key, int max) {
        Object value = block.get(key);
        if (value instanceof List<?> list && list.size() > max) {
            throw new IllegalArgumentException(key + " exceeds limit of " + max);
        }
    }
}
```

The illustrative validator uses `String.length()` as a baseline check. If the application handles emojis or combining sequences, add Unicode-aware truncation and checks, and verify how Slack enforces limits for the specific field. In real Java codebases, prefer typed DTOs and Bean Validation over unchecked casts from `Map`. Handle unknown block types, null fields, accessories, and nested element limits before production use.

For modals or Home tabs, replace the 50-block limit with 100 and add view-schema validation. Never reuse a single message validator across all surfaces without explicitly passing the surface type.

## 11. Handling validation errors and Slack responses

If a payload exceeds limits or uses invalid blocks/elements, Slack may return errors such as `invalid_blocks`, `invalid_arguments`, or a more specific method error. Do not retry the same payload unchanged; the next attempt will fail identically.

When receiving an error:

- Record the method, surface, and error code.
- Correlate the failure with the internal event ID and formatter version.
- Never log tokens, webhook URLs, or sensitive payload data.
- If Slack's response contains diagnostic details, retain only what is necessary and bound its length.
- Fix the formatter/validator first before replaying the event through a controlled process.

If a request returns `ok: true` with warnings in metadata, do not automatically retry. Log and review warnings separately. If `ok: false`, inspect `error` and diagnose accordingly. For HTTP 429, honor `Retry-After`; that is a rate-limit error, distinct from Block Kit schema errors.

## 12. Testing by surface

A solid test suite covers both count limits and surface compatibility.

| Scenario | Expected result |
|---|---|
| Message with 50 blocks | Passes count check |
| Message with 51 blocks | Rejected by validator before sending |
| Modal with 100 blocks | Passes count check if each block is valid |
| Modal with 101 blocks | Rejected by validator |
| Home tab with 101 blocks | Rejected by validator |
| Section with 11 fields | Rejected by validator |
| A field longer than 2,000 characters | Rejected by validator or safely truncated by formatter |
| Header longer than 150 characters | Rejected by validator |
| Actions with 26 elements | Rejected by validator |
| Context with 11 elements | Rejected by validator |
| Input block inside a message | Rejected by validator due to wrong surface |
| Button label longer than 75 characters | Rejected by validator or safely truncated by formatter |
| Element in wrong position in parent block | Rejected by validator |
| HTTP 200 but `ok: false` | Not marked as succeeded |

Unit tests for validators do not need a live Slack workspace. Integration tests should post representative payloads to a test workspace, open modals, or publish Home tabs with a test app, then verify Slack's responses and rendering. Never use production channels to test invalid or oversized payloads.

## 13. Designing payloads to avoid hitting limits

For operational notifications, prefer a concise message containing a title, key fields, a short description, and one primary action. If there are more than 10 attributes, show only the critical ones and link to a details page for the rest. If there are more than 25 actions, consolidate them into a menu or modal instead of piling on buttons.

When content is long, split it into clearly related sections or store details in the internal system and provide a link. Do not split one alert into multiple messages lacking correlation IDs, as recipients will struggle to see they belong to the same event. When multiple messages are needed, include the same event ID or incident key so responders can search and group them.

In modals, request only the fields necessary to finish a task. In the Home tab, paginate or load on demand at the application tier for large lists; do not generate hundreds of blocks just to dump every record. Treat Slack's limits as UI design boundaries, not merely errors to catch after sending.

## 14. End-to-end example: alert and remediation action

Suppose the payment system needs to alert an on-call channel. The message includes a `header` "Payment failed", a `section` with transaction ID and environment, a short section describing the cause, `context` with service and timestamp, and `actions` with "Open transaction" and "Acknowledge" buttons. The payload stays well below 50 blocks, section fields stay at or under 10, and button text stays within 75 characters.

The "Open transaction" button can use a URL to an authenticated internal page. The "Acknowledge" button requires Interactivity enabled; the backend verifies the Slack request, checks user permissions, and updates the incident. If the action requires entering notes, the backend opens a modal with an `input` block and a submit button. The modal is validated separately against the 100-block limit, title, submit, close, and input schema.

If operations wants an overview of watched alerts, the app can publish a per-user Home tab. The Home tab uses up to 100 blocks and only blocks/elements supported on that surface. Its content should not depend on message fallback text.

With this design, each surface has its own structure and limits validated prior to sending. Java/Spring can catch oversized payloads or misplaced elements right in the formatter, surface clear errors to developers, and keep Slack notifications readable and actionable across devices.
