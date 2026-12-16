# Choosing `plain_text` or `mrkdwn` text objects by location

## 1. Text objects in Block Kit

Block Kit uses a **text object** to describe a piece of text across many UI components. A text object has a `type` field that determines how Slack interprets the content and a `text` field containing the string to display.

Two common types are:

- `plain_text`: displays plain text. Slack does not apply mrkdwn formatting syntax such as bold, labeled links, or special mentions.
- `mrkdwn`: interprets the string according to Slack's mrkdwn syntax, enabling formatting and certain link and mention syntax.

Which type to choose depends on **the schema of the location where the text object is placed**. Not every location in Block Kit accepts both types. Some components allow only `plain_text`; others support either `plain_text` or `mrkdwn`.

Basic structure example:

```json
{
  "type": "plain_text",
  "text": "Notification has been acknowledged"
}
```

And a formatted text object:

```json
{
  "type": "mrkdwn",
  "text": "*Alert:* error rate has exceeded the threshold"
}
```

These are two distinct object types. You cannot simply add `*` characters to a `plain_text` string and expect Slack to bold it; nor should you switch every field to `mrkdwn` when the schema requires plain text.

## 2. Distinguishing `plain_text` and `mrkdwn`

| Characteristic | `plain_text` | `mrkdwn` |
|---|---|---|
| Purpose | Verbatim display | Formatted text following Slack syntax |
| Bold, italic, strikethrough | Does not interpret syntax | Supports Slack syntax such as `*bold*`, `_italic_`, `~strikethrough~` |
| Labeled links | Does not interpret `<URL|label>` | Supports `<URL|label>` |
| Special mentions | Does not interpret mention syntax | Can use syntax such as `<@U...>`, `<!here>` when appropriate |
| Suitable for | Labels, titles, user-supplied text that must appear verbatim | Descriptions, alerts, and paragraphs needing emphasis or links |
| Constraints | Governed by each element's schema | Governed by each element's schema and Slack's mrkdwn syntax |

`mrkdwn` is Slack's own format, not full GitHub Markdown. Do not assume every Markdown syntax works: for example, links written as `[label](URL)` are not Slack's standard labeled-link syntax; use `<URL|label>` instead.

## 3. Choosing the text object type by location

Before constructing a payload, consult the schema documentation of the Block Kit element in use. The following table summarizes common locations:

| Block Kit element / location | Allowed text type | Notes |
|---|---|---|
| `section.text` | `plain_text` or `mrkdwn` | Use mrkdwn if the description needs formatting or links |
| `section.fields[]` | `plain_text` or `mrkdwn` | Each field is its own text object |
| `context.elements[]` text items | `plain_text` or `mrkdwn` | Can mix text objects and image elements per schema |
| `header.text` | `plain_text` | Header is a short title; does not use mrkdwn syntax |
| `button.text` | `plain_text` | Button labels must be plain text |
| `option.text` in select menus | `plain_text` | Option labels do not interpret mrkdwn |
| `confirm.title` | `plain_text` | Confirmation dialog title |
| `confirm.text` | `mrkdwn` | Confirmation dialog body supports Slack formatting |
| `confirm.confirm` and `confirm.deny` | `plain_text` | Labels for the confirm and cancel buttons |
| `input.label` | `plain_text` | Input field label |
| `input.hint` | `plain_text` | Short hint for the input field |

These are common locations, not the entire Block Kit schema. Other elements such as date pickers, overflow menus, images, or rich text have their own rules. When adding a new element, check the schema of that exact element rather than inferring from an adjacent one.

A common mistake is using `mrkdwn` for `header.text` or `button.text`. Slack may reject the payload for violating the schema. Conversely, using `plain_text` for `section.text` when links or bolding are needed causes the syntax to appear as literal characters.

## 4. Using `plain_text` for headings and UI labels

Headings and interactive labels should usually be short, clear, and independent of formatting syntax. Example `header`:

```json
{
  "type": "header",
  "text": {
    "type": "plain_text",
    "text": "Payment alert"
  }
}
```

Example button:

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

Slack displays the label `Open dashboard` as the button's text. The `url` field defines the target destination; the label does not contain the URL or link syntax. Separating label from destination helps readers understand the action and lets the application validate URLs independently.

A `plain_text` text object can support the `emoji` field to control emoji interpretation per schema. If no custom setting is needed, you can omit this field. Do not add `verbatim` to `plain_text`; that option belongs to `mrkdwn` text objects.

## 5. Using `mrkdwn` for formatted content

`section.text` fits descriptions with rich context, links, or emphasized phrases. Example:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*billing-api* is running on `production`. Current error rate is *8.4%*. <https://monitoring.example.com/d/billing|Open dashboard> to investigate."
  }
}
```

In this example:

- `*billing-api*` highlights the service name.
- `` `production` `` renders the environment as inline code.
- `*8.4%*` emphasizes the metric that needs attention.
- `<URL|Open dashboard>` creates a labeled link.

A section can use `fields` to present short items in columns:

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
      "text": "*Severity*\nSEV-2"
    },
    {
      "type": "plain_text",
      "text": "Region: ap-southeast-1"
    },
    {
      "type": "plain_text",
      "text": "Affected services: 2"
    }
  ]
}
```

Each field can choose the text type suited to its own content. Use `mrkdwn` when bold labels or formatting are needed; use `plain_text` when only verbatim values are needed. Do not add formatting purely for decoration, as excessive emphasis makes alerts harder to scan quickly.

## 6. `context` can mix text and images

`context` typically shows supporting metadata such as event source, environment, or timestamp. Text items in context can use `plain_text` or `mrkdwn` per schema; context can also contain image elements.

Example:

```json
{
  "type": "context",
  "elements": [
    {
      "type": "mrkdwn",
      "text": "Source: *Support Notification*"
    },
    {
      "type": "plain_text",
      "text": "Detected at 10:15 UTC"
    },
    {
      "type": "image",
      "image_url": "https://assets.example.com/icons/monitoring.png",
      "alt_text": "Monitoring"
    }
  ]
}
```

In `context`, an image's `alt_text` is a plain descriptive string, not a text object. Do not wrap it in `{ "type": "mrkdwn", ... }`. Provide a meaningful description to support screen-reader users.

## 7. Confirmation dialogs combine different text types

A `confirm` object for a button can mix text object types per slot. This is a clear example because a single object holds a title, body text, and two button labels:

```json
{
  "type": "button",
  "text": {
    "type": "plain_text",
    "text": "Close incident"
  },
  "action_id": "close_incident",
  "confirm": {
    "title": {
      "type": "plain_text",
      "text": "Confirm closing incident?"
    },
    "text": {
      "type": "mrkdwn",
      "text": "The incident will be marked *resolved*. Have you confirmed the service is operating normally?"
    },
    "confirm": {
      "type": "plain_text",
      "text": "Close incident"
    },
    "deny": {
      "type": "plain_text",
      "text": "Keep monitoring"
    }
  }
}
```

The button label, confirm title, and confirm/deny buttons use `plain_text`; the explanatory `confirm.text` uses `mrkdwn`. Do not convert all of them to a single type merely because they share the same parent object.

## 8. `plain_text` and user-supplied data

If a string originates from users, tickets, customer names, or error messages, explicitly decide whether it is allowed to contain formatting.

For example, a system-managed service name is `billing-api`. If displayed verbatim, `plain_text` is appropriate. If inserted into a formatted `mrkdwn` snippet, special characters must be handled so data does not accidentally become formatting or link syntax.

Example user input:

```text
Payment <gateway> returned & timeout
```

If this string must be inserted into `mrkdwn`, escape the special characters according to Slack syntax:

```text
Payment &lt;gateway&gt; returned &amp; timeout
```

In Java, a small helper can escape dynamic text before interpolating it into an `mrkdwn` template:

```java
public static String escapeSlackMrkdwn(String value) {
    if (value == null) {
        return "";
    }

    return value
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
```

The function must replace `&` first so it does not re-escape the `&` characters just introduced. This escaping is for text inserted into `mrkdwn`; it does not replace JSON serialization. When building the request, still use Jackson or the Slack SDK to serialize strings into valid JSON.

If formatting is not needed, the simpler approach is to put the data in a location that supports `plain_text`. However, do not change a slot's text type just to avoid escaping if the schema requires `mrkdwn`.

## 9. `verbatim` in mrkdwn

An `mrkdwn` text object can support the `verbatim` field. When set to `true`, Slack restricts automatic conversion of certain strings into URLs, user mentions, or channel mentions. This field is useful when content contains text resembling usernames or channel names that should be displayed close to the provided string.

Example:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "Log sample contains strings #payments and user@example.com.",
    "verbatim": true
  }
}
```

`verbatim` does not turn `mrkdwn` into plain text and is not a sanitization mechanism. Explicit formatting syntax still needs proper handling; do not use `verbatim` as a substitute for escaping, URL validation, or sensitive-data controls.

## 10. Message-level text and fallback

When sending a message with `blocks` via `chat.postMessage`, the message-level `text` field is a plain string, not a text object with a `type` field. This field can serve as fallback notification text or accessibility text when the message includes blocks.

Example:

```json
{
  "channel": "C012ABCDEF",
  "text": "SEV-2 alert: billing-api has an elevated error rate on production. Open the dashboard for details.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Billing API alert"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Error rate increased on *production*. <https://monitoring.example.com/d/billing|Open dashboard>."
      }
    }
  ]
}
```

In this example, message-level `text` summarizes the event; `header` uses `plain_text`; `section` uses `mrkdwn` to emphasize the environment and create a link. Fallback content should convey the main takeaway rather than something generic like `Notification`.

## 11. Using the Slack Java SDK to create text objects

The Slack Java SDK provides composition object types to build Block Kit payloads. Commonly used classes include `PlainTextObject` and `MarkdownTextObject`. Example:

```java
import com.slack.api.model.block.composition.MarkdownTextObject;
import com.slack.api.model.block.composition.PlainTextObject;

PlainTextObject title = PlainTextObject.builder()
    .text("Payment alert")
    .build();

MarkdownTextObject detail = MarkdownTextObject.builder()
    .text("*billing-api* is experiencing an elevated error rate. <https://monitoring.example.com/d/billing|Open dashboard>.")
    .build();
```

Then place each object into the corresponding element according to the type required by the builder. For example, `header` takes a `PlainTextObject`, whereas `section` text can take either `PlainTextObject` or `MarkdownTextObject`. The SDK's Java types catch some type mismatches at compile time, but they do not replace checking Block Kit schemas and limits.

When using the SDK, prefer official builders and models over assembling JSON via string concatenation. If the application builds custom DTOs or `Map` structures, validate the output payload because the compiler cannot guarantee every key and object type complies with Slack's schema.

## 12. Complete operational notification example

Suppose `billing-api` detects an elevated transaction failure rate on production. The message can use a header for the alert title, a `mrkdwn` section for the description, `fields` for properties, `context` for timestamps, and a button for the primary action.

```json
{
  "channel": "C012ABCDEF",
  "text": "SEV-2: billing-api has an elevated error rate on production. Open the billing dashboard to investigate.",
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
        "text": "*SEV-2* — elevated transaction failure rate detected on production."
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "plain_text",
          "text": "Service: billing-api"
        },
        {
          "type": "plain_text",
          "text": "Environment: production"
        },
        {
          "type": "mrkdwn",
          "text": "*Error rate*\n8.4%"
        },
        {
          "type": "mrkdwn",
          "text": "*Time*\n10:15 UTC"
        }
      ]
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Incident: inc-7f21"
        },
        {
          "type": "mrkdwn",
          "text": "Source: *Support Notification*"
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

This example illustrates selecting text objects by location. URLs, IDs, and metrics are sample data; in production, replace them with verified data, verify the channel audience, and ensure links contain no secrets.

## 13. Common mistakes when choosing text objects

- **Using `mrkdwn` in `header.text`:** headers require `plain_text`; Slack may reject the payload.
- **Using `mrkdwn` in `button.text`:** button labels must be `plain_text`; mrkdwn formatting is not applied in this slot.
- **Using `plain_text` for a section needing links:** Slack renders `<URL|label>` as literal text instead of creating a link.
- **Assuming `mrkdwn` is full Markdown:** Slack's syntax has differences; use Slack's exact syntax.
- **Confusing message-level `text` with a text object:** the message-level field is a string; `section.text` or `header.text` is a text object.
- **Setting `verbatim` on `plain_text`:** this property is for `mrkdwn` text objects.
- **Inserting untrusted data into `mrkdwn`:** special characters can alter how text is parsed; escape dynamic data or use a supported `plain_text` slot.
- **Using Slack escaping instead of JSON serialization:** mrkdwn escaping and JSON serialization are two separate steps.
- **Putting button labels or titles into a single mrkdwn string:** each slot has its own schema; construct the proper object type.
- **Skipping fallback text checks:** messages with blocks still need meaningful message-level content for fallback notifications and accessibility.

## 14. Process for choosing a text object type

When building a Block Kit message, follow this process:

1. Identify the element and target slot, such as `header.text`, `section.text`, `button.text`, or `confirm.text`.
2. Check the schema of that exact slot to see whether it requires `plain_text`, `mrkdwn`, or permits both.
3. Pick `plain_text` for headings, labels, and values that must appear verbatim; pick `mrkdwn` for content needing formatting, links, or mention syntax.
4. If inserting dynamic data into `mrkdwn`, escape special characters and validate URLs/mentions per policy.
5. Serialize the payload with Jackson or the SDK; never construct JSON via string concatenation.
6. Validate the payload with Block Kit tooling and test-send it to a development channel.
7. Confirm the message renders properly in the Slack client, including fallback text and assistive-technology reading.

For Java/Spring notification systems, choosing the right text object keeps messages readable and schema-compliant. Use `plain_text` in slots meant for labels and headings, use `mrkdwn` where formatted content is supported, and always sanitize dynamic data before embedding it in a message.
