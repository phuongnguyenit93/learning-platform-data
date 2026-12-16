# Alt text, readability, and not using color as the sole signal

A Block Kit message can look clear to someone viewing the full UI yet remain confusing to screen-reader users, high-contrast mode users, or people reading on small screens. For Slack notifications to be genuinely useful, Java/Spring applications must provide alternative text for images, meaningful fallback content, clear action labels, and status indicators that do not rely exclusively on color.

In a Slack notification system, the goal is for recipients to understand the event, its severity, and the required action even if they cannot perceive colors, icons, or visual message layout. Block Kit should organize information for quick visual scanning while offering equivalent text content for assistive technologies.

## 1. Accessibility is part of notification design

An alert often uses multiple visual cues: red for critical errors, warning icons, large headings, charts, and an open-incident button. Those cues aid rapid scanning, yet not every user receives the same information from visuals and colors.

Cases to account for:

- Screen-reader users need content that reads clearly aloud in a logical order.
- Users with color vision deficiency still need to distinguish status and severity.
- Users zooming the UI or reading on small screens need concise headings, paragraphs, and buttons.
- Users hearing only notification announcements must understand the event without inspecting every block.
- Keyboard users need clear control labels that do not depend on visual placement.

Accessibility is not decoration bolted on at the end. Identify critical information first, then select blocks, icons, colors, and presentation accordingly.

## 2. Message-level `text` is critical fallback content

When sending a message with **blocks**, Slack can use the top-level **text** field as notification content and the content screen readers prioritize instead of stepping through each block. Therefore, never place critical information exclusively inside visual blocks while leaving **text** blank or filled with a generic phrase.

The **text** field should summarize everything recipients need to know:

1. The system or service generating the event.
2. Severity and current status.
3. Primary impact or symptom.
4. Event ID for correlation.
5. Next action or clearly labeled link.

For instance, a **text** field reading "There is a new alert" provides insufficient context. Listeners do not know which service failed, how severe it is, or what to do.

~~~json
{
  "text": "[Critical] Payment API: 18% of transactions failed in the last 5 minutes. Incident INC-4821 is under investigation. Open the incident record for details.",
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
        "text": "*Severity:* Critical\n*Status:* Investigating\n*Impact:* 18% of transactions failed in the last 5 minutes.\n*Incident ID:* INC-4821"
      }
    }
  ]
}
~~~

The **text** field is a standalone summary; blocks add layout and detail for visual readers. Never assume Slack will automatically translate complex block layouts into a complete spoken alternative.

## 3. Writing alt text for image blocks

Block Kit's image block has an **alt_text** field to describe images in text. Alt text should convey the information users need from the image rather than merely stating that an image exists.

Unhelpful examples:

- "Image"
- "Chart"
- "Screenshot"
- "Image below"

Helpful examples:

- "Chart showing error rate rising from 1% to 18% over 5 minutes; alert threshold is 5%."
- "Dashboard screenshot showing payment-api in degraded state."
- "Flow diagram showing the payment queue backed up at the confirmation step."

Good alt text usually:

- Is brief and describes the image's content or takeaway.
- States key trends, status, or outcomes when the image is a chart.
- Does not duplicate the full heading and paragraph immediately preceding the image.
- Does not invent information absent from the image.
- Avoids referencing color as the sole way to identify data.

Image block example:

~~~json
{
  "type": "image",
  "image_url": "https://assets.example.com/alerts/payment-error-rate.png",
  "alt_text": "Error transaction rate rose from 1% to 18% over 5 minutes, exceeding the 5% alert threshold.",
  "title": {
    "type": "plain_text",
    "text": "Payment error rate"
  }
}
~~~

The image URL is illustrative. In a real application, use a URL reachable by Slack that contains no tokens or secrets. Alt text should be generated alongside chart data so the description matches the rendered image.

### Alt text does not replace critical data

If a chart contains many data points or requires precise comparisons, a single alt-text sentence may not suffice. Add a summary or short data table in the message, or link to an appropriately permissioned dashboard.

For example, instead of saying only "Chart trends upward", write "Error rate rose from 1% to 18%; alert threshold is 5%". If recipients need minute-by-minute numbers, provide a table or link to the full dataset.

### Decorative images

If an image adds no information, never use it to communicate status or instructions. Image blocks still require `alt_text` per Slack's schema; briefly note the image's decorative or branding role, and ensure all critical business info already appears in text.

## 4. Using `plain_text` and `mrkdwn` intentionally

Block Kit supports text objects such as **plain_text** and **mrkdwn**. Choose the right type for the content:

| Type | Use when | Notes |
|---|---|---|
| **plain_text** | Headings, labels, status names, or unformatted content | Predictable rendering; does not rely on Markdown syntax |
| **mrkdwn** | Bold emphasis, labeled links, or short structured text | Control formatting characters and input data |

Prefer **plain_text** for headers, labels, and user-entered content when formatting is unnecessary. Use **mrkdwn** in descriptions when emphasis or links are needed. Never concatenate untrusted input into `mrkdwn` without sanitization; characters like asterisks, underscores, angle brackets, or backticks can alter rendering.

Avoid using symbols or abbreviations as the sole content. For example, showing only "⚠️" does not explain what happened. Write "Severity: Critical" and optionally add an icon to help sighted users scan faster.

## 5. Never use color as the sole signal

Color can assist visual grouping, but it must never be the only way to convey status, severity, or outcomes. Users may have color blindness, use monochrome mode, choose different themes, or listen via screen readers.

Avoid designs like:

- A red bar meaning "failed" and a green bar meaning "succeeded" without status words.
- A chart distinguishing data series solely by color without labels or values.
- A red button expecting users to infer "delete" or "stop".
- A yellow icon indicating "pending" without a text label.

Pair color with at least one other indicator:

| Status | Text label | Optional addition |
|---|---|---|
| Critical | **Severity: Critical** | Warning icon |
| Warning | **Severity: Warning** | Attention icon |
| Processing | **Status: Processing** | Progress icon |
| Succeeded | **Status: Completed** | Checkmark icon |
| Failed | **Status: Failed** | Error icon |

When using color in attachments or charts, keep text status labels and add legends. Never expect readers to memorize that "red always means error" without explanatory text nearby.

## 6. Example alert with multiple equivalent signals

An alert can use color or icons for visual support while keeping its core text self-explanatory:

~~~json
{
  "text": "[Critical] payment-api has an 18% error rate, exceeding the 5% threshold. Status: Investigating. Incident INC-4821. Open the incident record for details.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Payment API: elevated error rate"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Severity:* Critical\n*Status:* Investigating\n*Error rate:* 18%\n*Alert threshold:* 5%\n*Incident ID:* INC-4821"
      }
    },
    {
      "type": "image",
      "image_url": "https://assets.example.com/alerts/payment-error-rate.png",
      "alt_text": "payment-api error rate rose to 18%, above the 5% alert threshold."
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Open incident INC-4821"
          },
          "url": "https://status.example.com/incidents/INC-4821",
          "accessibility_label": "Open incident record INC-4821 in the incident management system"
        }
      ]
    }
  ]
}
~~~

In this example, message-level `text` states severity, impact, status, and incident ID. The section repeats those details in a scannable layout. Alt text summarizes the chart's trend. The button label specifies the exact action and incident. Stripping away colors or icons leaves the message's meaning intact.

The URL in the example is illustrative. Generate links from internal systems and verify recipients have access to the destination page.

## 7. Writing clear button labels

Buttons need labels describing specific actions. Labels such as **View**, **Open**, **OK**, or **Click here** lack context when encountered out of visual context in a control list.

Prefer:

- "Open incident INC-4821"
- "View payment dashboard"
- "Open support request SUP-204"
- "Acknowledge alert"

Block Kit buttons support **accessibility_label** to provide an explicit label for assistive technologies. Use it when the visual label is brief or needs extra context. Assistive labels must match the button's actual behavior and never promise an outcome the action does not perform.

Do not rely on button color as the sole warning. If a button performs a destructive or high-impact operation, state the action explicitly in the label and include an appropriate confirmation step in the workflow.

## 8. Organizing content in an understandable order

A readable message should maintain a consistent information order:

1. Heading describing the event.
2. Severity and status in words.
3. Service, environment, timestamp, and impact.
4. Event ID or correlation ID.
5. Next action and links.
6. Images or extra details only if genuinely helpful.

Do not place essential data only inside an image at the end of a message. Do not repeat identical sentences across many blocks, causing screen readers to read verbose duplicate text. Message-level `text` should serve as a sufficient summary; blocks should add structure or needed details.

Keep headings short, use consistent labels, and avoid all-caps across long passages. When a message contains several groups of information, use `section` and `context` cleanly rather than stuffing everything into one giant `mrkdwn` block.

## 9. Tables and charts need text alternatives

When reporting multi-value metrics, never send only a dashboard screenshot or chart image. Include a summary sentence with figures and units.

Example:

~~~text
Payment error rate over 5 minutes:
- 10:40: 1%
- 10:41: 3%
- 10:42: 8%
- 10:43: 18%
Alert threshold: 5%
Conclusion: error rate crossed threshold at 10:42 and continues rising.
~~~

If there are multiple data series, name each series and unit in the description. Never refer only to "the red line" or "the blue bar". When using chart images, summarize key takeaways in `alt_text` and provide a link to detailed data.

For long tables, summarize key rows and link to the full report. When using Block Kit `fields`, ensure each field has a clear label and value rather than relying on left/right placement or color to convey relationships.

## 10. Writing readable Vietnamese notifications

For Vietnamese notifications, prefer short sentences, clear subjects, and consistent terminology. Useful guidelines:

- Use "Mức độ", "Trạng thái", "Dịch vụ", and "Môi trường" as consistent labels.
- Write "Đang xử lý" instead of using only a spinner icon.
- Write "Đã hoàn tất" instead of using only a checkmark.
- Write units alongside values, such as "18% trong 5 phút".
- Explain abbreviations on first use if recipients may be unfamiliar with them.
- Place incident IDs where they are easy to find and keep codes intact for cross-referencing.
- Avoid long multi-clause sentences or obscure internal acronyms.

When recipients span multiple teams or roles, do not assume everyone knows every service abbreviation. Add brief clarification when helpful, such as "payment-api (dịch vụ xử lý thanh toán)".

## 11. Accessibility checks before release

Test messages both visually and aurally:

1. Read message-level `text` in isolation: does the recipient understand the event and required action?
2. Check every image block's `alt_text`: does it describe the truly important information in the image?
3. Read buttons as a standalone list: does each label clearly state the action and target object?
4. Strip color and icons mentally: are severity, status, and outcomes still clear?
5. Inspect the message on a small screen: are headings and paragraphs easy to scan?
6. Use a screen reader in the Slack client to confirm logical reading order without losing key meaning.
7. Check links: do labels describe the destination and do recipients have access?
8. Check Vietnamese text, punctuation, emojis, and proper nouns so they read and render cleanly.
9. Verify dynamic input cannot break `mrkdwn` syntax.
10. Confirm critical information never appears solely inside images, colors, icons, or block positions.

Do not limit testing to JSON schema validity. A structurally valid payload can still be incomprehensible to screen-reader users or color-blind readers.

## 12. Common design mistakes

| Poor design | Issue | Improvement |
|---|---|---|
| Message-level `text` only says "New alert" | Lacks context for notifications and screen readers | Summarize service, severity, impact, and event ID |
| Image block lacks useful description | Users who cannot see images miss information | Write `alt_text` describing the outcome or takeaway |
| Relying solely on red/green for error/success | Fails to convey status without color perception | Add text status labels |
| Button labeled only "View" | Unclear what it opens | Use specific labels like "Open incident INC-4821" |
| Chart distinguished only by colored lines | Hard to tell data series apart | Add series names, units, values, and summary |
| All content crammed into one long `mrkdwn` block | Hard to scan and read sequentially | Split into header, section, and context |
| `alt_text` repeats the heading verbatim without describing the image | Adds no information | Describe trends or details visible only in the chart |
| Using username/icon alone to signify severity | Users have no alternative way to read it | Write severity in words inside the message |

## 13. Accessible Block Kit checklist

- [ ] Message-level `text` fully summarizes the event, severity, impact, and action.
- [ ] Every image block has `alt_text` describing the image's content or meaning.
- [ ] Critical content does not live solely inside images.
- [ ] Status and severity always include text labels, not just color or emoji.
- [ ] Buttons have labels specifying the concrete action and object.
- [ ] `accessibility_label` is used when screen readers need extra context.
- [ ] `plain_text` is preferred for headings and labels; `mrkdwn` is used safely.
- [ ] Charts include series names, units, and numeric summaries.
- [ ] Block ordering is consistent without unnecessary repetition.
- [ ] Tested with a screen reader and viewed on small screens.

Good Block Kit design helps sighted readers spot information quickly while delivering full meaning through text and assistive technologies. Write core content in words first, provide alt text for images, label controls clearly, and treat color purely as a supplementary cue.
