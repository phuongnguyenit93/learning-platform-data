# Top-level text, screen-reader content, and notification previews

When sending a Block Kit message via the Slack Web API, a Java/Spring application can supply both `blocks` and the top-level `text` field. These two parts serve different reading contexts: `blocks` builds the visual and interactive layout inside Slack, whereas `text` provides fallback content for notification previews and accessibility.

In `SUPPORT_NOTIFICATION_SLACK`, top-level `text` should summarize all information recipients need even if they only glance at a notification preview or use a screen reader. Do not treat `text` as decorative metadata; it is an essential part of the message content contract.

## 1. Distinguishing `text` and `blocks`

A `chat.postMessage` request can include `text`, `blocks`, or both. Each field has its own role:

| Component | Role | Where users typically see it |
| --- | --- | --- |
| Top-level `text` | Fallback text content, notification text, and default content for screen readers | Notification previews, push notifications, and plain-text contexts |
| `blocks` | Rich layout including headers, sections, context, fields, images, buttons, and interactive elements | Message body in the Slack UI |
| Text objects inside blocks | Text of individual components, using `plain_text` or `mrkdwn` depending on block type | Visual content in blocks; may be used to synthesize a fallback if top-level `text` is omitted |

For example, an alert may use Block Kit to render a formatted header, service info, severity, and a dashboard button. Top-level `text` can summarize: "CRITICAL: payment-api production cannot connect to database. Payments team needs to act immediately. Incident INC-4821." Recipients understand the severity and core issue right from the notification preview without opening the message.

If you send only `blocks` without `text`, Slack may attempt to generate fallback text by aggregating content from supported blocks. That auto-generated result does not always preserve the exact order, context, or urgency the application intended. For critical alerts, explicitly provide top-level `text`.

## 2. Top-level text is used for notification previews

When a message uses Block Kit, Slack can use top-level `text` as the notification text. This is what recipients see on their devices or in notification lists before opening the channel. Previews may be truncated depending on client and device, so the opening words must convey the most critical facts.

Good top-level `text` for an alert quickly answers:

- **What happened?** For example: `payment-api` lost database connectivity.
- **Where?** For example: `production` environment.
- **What severity?** For example: `CRITICAL`.
- **Who needs to pay attention or act?** For example: Payments on-call team.
- **What reference ID identifies it?** For example: `INC-4821`.

Avoid generic strings like "New notification", "View details", or "Alert" as top-level `text` for every event type. They do not help recipients judge whether they need to open Slack immediately.

Example of appropriate content:

```text
CRITICAL: payment-api in production lost database connectivity. Payments team needs to act immediately. Incident INC-4821.
```

Preview text should be concise and front-load key facts. Dashboard URLs, long stack traces, and detailed diagnostics belong in blocks or observability tools linked via a dashboard/runbook button.

## 3. Top-level text and screen readers

Accessibility is a critical reason to design top-level `text` intentionally. When a message includes `blocks` and top-level `text`, Slack screen readers default to reading the top-level `text` field instead of stepping through individual blocks. If top-level `text` is omitted, Slack attempts to construct an approximation from supported block content.

That means a message that looks clean visually can still be confusing for screen-reader users if top-level `text` omits essential details. For example, if `blocks` shows "Database connection lost" and an "Open dashboard" button, while `text` only says "New alert", someone relying on a screen reader misses the severity, environment, and incident ID.

Treat top-level `text` as a self-contained summary. It does not need to repeat every visual detail of `blocks`, but it must retain core business information:

- Service name and environment.
- Severity or status.
- Short description of the event.
- Required action or target team, if any.
- Incident ID or key timestamp when relevant.

If visual content conveys information needed for a decision, include that information in top-level `text` or ensure it exists in Slack-supported fallback text. Never assume screen readers announce every button, field, or image the same way sighted users perceive the layout.

## 4. Designing equivalent content between blocks and fallback

Top-level `text` does not have to mirror `blocks` character-for-character. It should communicate the same core meaning in a sequential, easy-to-read form. While `blocks` can organize information into columns or components, top-level `text` should order facts by priority.

| Content in blocks | Content to include in top-level text |
| --- | --- |
| Header "Payment API incident" | Service name and incident type |
| Badge or text `CRITICAL` | Severity in clear words |
| Field `Environment: prod` | Affected environment |
| Field `Error rate: 82%` | Key metric if it affects decision-making |
| Button "Open dashboard" | Mention e.g. "Open dashboard to inspect" if the action matters; buttons are not read in place of fallback |
| Context with `INC-4821` and timestamp | Incident ID and key timestamp |

Visual layout in blocks:

```text
Header: Payment API incident
Section: Database connection lost
Fields: Severity = CRITICAL | Environment = prod
Context: Incident INC-4821
Button: Open dashboard
```

Equivalent top-level `text`:

```text
CRITICAL: payment-api production lost database connectivity. Incident INC-4821. Payments team needs to check immediately.
```

Visual readers get structured layout and action buttons; notification previews and screen-reader users still get the core meaning. If a button is the only way to take an action, describe the button's purpose in text—such as "Open dashboard to inspect"—rather than relying only on button color or placement.

## 5. Sending top-level text with Block Kit using the Slack Java SDK

The example below creates an alert with a header, section, context, and button. `.text(...)` supplies an explicit fallback, while `.blocks(...)` defines the visual layout.

```java
String fallbackText = "CRITICAL: payment-api production lost database connectivity. "
    + "Payments team needs to check immediately. Incident INC-4821.";

List<LayoutBlock> blocks = List.of(
    HeaderBlock.builder()
        .text(PlainTextObject.builder()
            .text("Payment API incident")
            .build())
        .build(),
    SectionBlock.builder()
        .text(MarkdownTextObject.builder()
            .text("*:rotating_light: Database connection lost*")
            .build())
        .fields(List.of(
            MarkdownTextObject.builder().text("*Severity*\nCRITICAL").build(),
            MarkdownTextObject.builder().text("*Environment*\nprod").build()
        ))
        .build(),
    ContextBlock.builder()
        .elements(List.of(
            MarkdownTextObject.builder().text("Incident `INC-4821`").build()
        ))
        .build(),
    ActionsBlock.builder()
        .elements(List.of(
            ButtonElement.builder()
                .text(PlainTextObject.builder().text("Open dashboard").build())
                .url("https://monitoring.example.com/incidents/INC-4821")
                .actionId("open_incident_dashboard")
                .build()
        ))
        .build()
);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(fallbackText)
    .blocks(blocks)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Builders follow the Slack Java SDK style; block types and method names may vary across versions. Align your project dependency with the actual API. `fallbackText` should be constructed from normalized event data, never taken directly as an unvalidated string from external requests.

## 6. Avoiding fallbacks that are too short or too long

A fallback that is too short leaves recipients unable to understand the event; a fallback that is too long is hard to read in notification previews and overwhelming for screen readers. Choose the level of detail per notification type.

| Phrasing | Assessment | Why |
| --- | --- | --- |
| `New alert` | Insufficient | Omits service, environment, and severity |
| `CRITICAL: payment-api prod database connection lost. INC-4821.` | Good | States severity, service, environment, incident, and reference ID |
| Full stack trace of several thousand characters | Unsuitable | Hard to read, preview gets truncated, and overwhelms screen readers |
| `payment-api failed; see details` | Missing context | Does not state severity, environment, or where to check details |

A reusable pattern:

```java
String fallbackText = "%s: %s (%s) - %s. Incident %s."
    .formatted(
        event.severity(),
        event.service(),
        event.environment(),
        event.summary(),
        event.incidentId()
    );
```

In practice, cap the length of each field, strip control characters, and verify `summary` contains no tokens, passwords, or personal data. Place severity and service at the beginning of the sentence so they remain useful even if the notification preview is truncated at the end.

## 7. When should top-level text be omitted?

Slack can synthesize a fallback from `blocks` when a request omits `text`. This can work for simple messages where blocks already follow a clear text order and lack complex interactive components. However, auto-generated fallbacks may not accurately capture urgency or relationships between fields.

Only consider omitting top-level `text` when:

- Block content is simple and text objects already express the full meaning clearly.
- You have verified Slack's synthesized fallback in real clients.
- No important information is conveyed solely via images, color, or layout placement.
- Notification previews remain clear without losing actionable information.

For production alerts, incidents, or notifications requiring a response, provide explicit top-level `text`. This gives you control over fallback content and reduces reliance on how Slack summarizes blocks.

## 8. Combining image alt text and alternative content

Top-level `text` is the overall message fallback; `alt_text` is the alternative description for a specific image inside Block Kit. The two mechanisms serve different scopes. When a block includes a meaningful chart or diagram, provide `alt_text` describing the image's key takeaway.

For example, an image block can use `alt_text` such as "Chart showing payment-api error rate rising from 2% to 82% over 10 minutes". Top-level `text` still needs to state the incident and severity so notification previews make sense. Never use `alt_text` to replace the entire message fallback.

If an image is purely decorative, avoid putting essential information solely inside the image. Recipients must still understand the alert even if images do not load or screen readers do not convey visual layout.

## 9. Testing notification previews and accessibility

Testing should inspect both the outgoing payload and how the message is read across different contexts. Recommended checks:

| Case | What to verify |
| --- | --- |
| Message with `blocks` and top-level `text` | Notification preview displays meaningful fallback text |
| Message with `blocks` and no `text` | Slack generates fallback from supported blocks without dropping key meaning |
| Screen reader reading message with top-level `text` | Text conveys severity, service, environment, and event |
| Screen reader reading message without top-level `text` | Synthesized text from blocks is coherent and omits no essential details |
| Block with image | Includes `alt_text` describing key information |
| Block with button | Action purpose is clearly stated, not dependent on color or position |
| Truncated preview | Priority info like severity and service appear at the beginning |
| Sensitive content | Fallback, blocks, and notification previews never expose secrets |

In unit tests, verify request builders always attach `text` per the notification type's policy. In integration tests, send messages to a test workspace, inspect previews on desktop/mobile, and test with screen-reader tools to evaluate the actual reading experience. Accessibility testing does not end at confirming the `text` field is present; verify the text is genuinely meaningful.

## 10. Practical guidelines

- Use `blocks` for rich message presentation and top-level `text` as fallback content.
- For critical alerts, explicitly supply top-level `text` instead of relying on Slack's auto-generated fallback.
- Write concise, self-contained fallbacks stating severity, service, environment, and event.
- Put key facts at the beginning of the sentence since notification previews can be truncated.
- When top-level `text` is present, design it as the primary screen-reader content; do not assume screen readers will read all blocks.
- Use `alt_text` for informational images and clearly describe button purposes in text.
- Never let fallbacks, block text, alt text, or previews expose tokens or sensitive data.
- Test on Slack desktop/mobile and with a screen reader.

When top-level `text` accurately captures a message's meaning, Block Kit can deliver rich visual experiences while keeping notification previews crisp and content accessible. Everyone receives accurate alerts, even before opening the channel or when using assistive technology.
