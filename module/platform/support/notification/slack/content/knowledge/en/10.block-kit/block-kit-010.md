# Block Kit Builder, validation, and multi-screen testing

Block Kit Builder is Slack's visual tool for creating and previewing Block Kit messages and views. Developers can add blocks, edit text and elements, inspect the preview, and copy the JSON for their application. The tool shortens the UI design loop, yet payloads still need to be validated on the exact target surface and through the real Java/Spring sending flow.

For `SUPPORT_NOTIFICATION_SLACK`, a solid workflow is to design the payload in Builder, verify the JSON and block structure, move the payload into source code or versioned message templates, and then send it to a test workspace to check desktop, mobile, and interactive behavior. Builder does not grant OAuth scopes, validate tokens, guarantee bot channel access, or replace checking responses from the Slack Web API or Incoming Webhooks.

## 1. What is Block Kit Builder used for?

Block Kit Builder is a design and preview environment for Block Kit payloads. Instead of writing all JSON from scratch, developers can pick block types, add elements, edit composition objects, and observe the rendered preview. It also lets you inspect or copy the corresponding JSON to integrate into an application.

Builder is especially helpful for:

- Drafting the order of `header`, `section`, `divider`, `context`, and `actions` for an alert.
- Trying out different layouts for `fields`, `accessory`, buttons, selects, and text objects.
- Catching structural or invalid nesting errors early in a payload.
- Creating an initial JSON sample to translate into Slack SDK for Java models/builders.
- Comparing layout options before the team agrees on a shared message template.

Builder is a design aid. Its preview does not represent every Slack client version, screen width, permission state, or live dataset. A payload that looks good in Builder can still fail at send time due to missing scopes, wrong channel IDs, unsupported blocks on the target surface, or exceeding content limits.

## 2. Design workflow from Builder to application

Follow a repeatable process to design and verify messages:

1. **Identify the surface:** channel/DM message, modal, or Home tab. Each surface supports a distinct set of blocks and behaviors.
2. **Define the goal:** what recipients must understand first and what action they need to take.
3. **Assemble the layout:** add blocks in reading order; place elements and composition objects in valid slots.
4. **Inspect the preview:** review copy, length, hierarchy, and action placement.
5. **Inspect the JSON:** verify `type`, required fields, `block_id`, `action_id`, `value`, and nesting structure.
6. **Move into source code:** convert the JSON into Slack SDK Block Kit models or store it as a versioned template.
7. **Validate real payloads:** validate JSON, send to a test workspace, and handle Slack's response.
8. **Test across screens:** view the message on desktop and mobile, including long-content edge cases and interactions.
9. **Finalize the version:** commit the template, sample fixtures, and test results so future edits can be compared.

```mermaid
flowchart TD
    A[Choose surface and goal] --> B[Design in Block Kit Builder]
    B --> C[Check preview and JSON]
    C --> D{Payload valid?}
    D -- No --> B
    D -- Yes --> E[Move to template / Java Slack SDK]
    E --> F[Send to test workspace]
    F --> G[Verify response and interaction]
    G --> H[Check desktop and mobile]
    H --> I{Meets requirements?}
    I -- No --> B
    I -- Yes --> J[Version and release]
```

## 3. Designing a sample message in Block Kit Builder

Suppose an operational alert needs a title, description, severity, environment, remediation steps, and an acknowledge button. You can start with this structure:

| Order | Component | Purpose |
|---|---|---|
| 1 | `header` | State the service and incident severity |
| 2 | `section` | Describe the incident and impact |
| 3 | `section.fields` | Show severity, environment, or incident ID |
| 4 | `divider` | Separate description from remediation guidance |
| 5 | `section` | Provide guidance or a runbook link |
| 6 | `actions` | Place acknowledge or action buttons |
| 7 | `context` | Display source and correlation ID |

Sample payload to paste into Builder for preview:

```json
{
  "text": "P1: payment-api is disrupted. Incident INC-1042 needs an owner.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Incident P1: payment-api",
        "emoji": true
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Payments are disrupted*\nSome transactions cannot complete. Operations needs to investigate immediately."
      }
    },
    {
      "type": "section",
      "fields": [
        {"type": "mrkdwn", "text": "*Severity*\nP1"},
        {"type": "mrkdwn", "text": "*Environment*\nProduction"},
        {"type": "mrkdwn", "text": "*Incident*\nINC-1042"},
        {"type": "mrkdwn", "text": "*Status*\nInvestigating"}
      ]
    },
    {"type": "divider"},
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Check the `payment-api` dashboard and logs. Post updates in this alert's thread."
      }
    },
    {
      "type": "actions",
      "block_id": "incident_controls",
      "elements": [
        {
          "type": "button",
          "action_id": "ack_incident",
          "text": {"type": "plain_text", "text": "Acknowledge"},
          "value": "INC-1042",
          "style": "primary",
          "confirm": {
            "title": {"type": "plain_text", "text": "Acknowledge incident?"},
            "text": {"type": "mrkdwn", "text": "You will be recorded as the owner of `INC-1042`."},
            "confirm": {"type": "plain_text", "text": "Confirm"},
            "deny": {"type": "plain_text", "text": "Cancel"}
          }
        },
        {
          "type": "button",
          "action_id": "open_runbook",
          "text": {"type": "plain_text", "text": "Open runbook"},
          "url": "https://example.com/runbooks/payment-api"
        }
      ]
    },
    {
      "type": "context",
      "elements": [
        {"type": "mrkdwn", "text": "Source: monitoring · Event: `evt-9021`"}
      ]
    }
  ]
}
```

In Builder, try reordering `fields`, tweaking description copy, and adjusting `actions` placement to evaluate whether on-call responders can locate key facts quickly. Keep message-level fallback `text` so notification previews and surfaces that do not render full blocks retain core info.

## 4. Validating JSON and Block Kit structure

Previewing is only the first step. Before integrating, validate JSON layer by layer.

### Valid JSON

The JSON must parse cleanly. Common mistakes include trailing commas, missing braces, mismatched quotes, or improperly escaped newlines. When generating JSON from Java, use Jackson or an equivalent serializer; never concatenate strings manually to build JSON, as quotes, newlines, or Unicode characters easily break output.

### Valid schema

Check that every block has a valid `type` and required fields. For example:

- `header` requires `text` as a `plain_text` object.
- `section` requires appropriate content such as `text`, `fields`, or an accessory per schema.
- `actions` holds `elements` containing supported elements.
- `button` needs an appropriate `text` label and should have `action_id` if handling interactions.
- `static_select` requires an appropriate placeholder and valid options list.
- `input` is only valid on supported surfaces, usually modals.

Never take a JSON payload that works in a message and copy it verbatim into a modal or Home tab without re-validating. Different surfaces allow different blocks and rules.

### Ordering and identifiers

The `blocks` array determines overall order. The `elements` array inside `actions` determines control order. `block_id` identifies the block; `action_id` identifies the interactive element; `value` carries reference data to the backend. These values must stay consistent with listeners registered in the application.

Avoid constructing `action_id` from dynamic user data. Use a stable ID per operation type, such as `ack_incident`, and place the incident ID in `value`. The backend must look up the incident and check the actor's permissions; never treat `value` as proof of authorization.

## 5. Builder validation vs. runtime validation

There are multiple validation layers, each catching a distinct class of errors:

| Layer | What it checks | Examples of errors that can still occur |
|---|---|---|
| Block Kit Builder | Structure and design-time preview | Payload is valid statically but fails with runtime data |
| JSON parser | JSON syntax | Bad quotes, trailing commas, or invalid escapes |
| Schema/model validation | Block types, required fields, nested types | Placing an element in an unsupported slot |
| Slack API validation | Slack accepts payload and method | `invalid_blocks`, `invalid_arguments`, content limits |
| Authorization | Token, scopes, and conversation access | `missing_scope`, `not_in_channel`, `channel_not_found` |
| Interaction handling | Action ID, user, team, message, and business rules | Button renders but listener is missing or user lacks permission |
| Client rendering | Display across real devices and surfaces | Long text wraps awkwardly, accessory is hard to tap |

The Slack Web API can return HTTP 200 with `ok: false` in the JSON response. When sending via `chat.postMessage`, check `response.isOk()` in the Slack SDK or the JSON `ok` field. For Incoming Webhooks, check both HTTP status and response body per the webhook contract. A clean preview does not prove a request succeeded.

## 6. Testing across screen sizes and surfaces

Since Slack renders Block Kit, the application cannot control layout with CSS or pixel coordinates. Slack adapts presentation based on client, window width, and surface. Therefore, testing must focus on readability, information order, and usability.

### Desktop

On desktop, horizontal space is wider. Fields can display in multiple columns, accessories sit alongside sections, and multiple buttons in `actions` remain visible side by side. Even so, avoid stuffing everything into one giant section or too many columns that force horizontal scanning.

Check:

- Are the heading and severity immediately recognizable when skimming a busy channel?
- Are fields paired logically without creating overly tall columns?
- Does the primary button have a clear label distinct from secondary links?
- Do links to runbooks or dashboards point to the right environment with proper access controls?
- Does the message stay legible when many alerts arrive back-to-back?

### Mobile

On mobile, narrow widths cause text to wrap and fields to stack. Buttons and selects need short, easily tappable labels. An overly long message forces users to scroll extensively before reaching the actions.

Check:

- Does critical information appear at the top rather than buried beneath secondary blocks?
- Do headings, service names, and severities truncate cleanly without becoming misleading?
- Do buttons have short labels that do not rely on sitting next to a section?
- Do fields still make sense when collapsed into a narrow layout?
- Do long URLs or text blobs hurt readability?
- Can users open modals or interact with selects without losing needed context?

### Message, modal, and Home tab

Do not treat these three surfaces as interchangeable previews:

| Surface | Purpose | What to verify |
|---|---|---|
| Message | Notifications in channels or DMs | Fallback text, block order, actions, readability in busy channels |
| Modal | Collecting input or confirming an action | Input blocks, labels, hints, validation, submit/cancel, and input errors |
| Home tab | Personalized app screen for a user | Navigation structure, per-user content, loading states, and view updates |

An `input` block suits modals but should not be placed into messages by default. An action on a message can open a modal; once the user submits, the backend must acknowledge within the deadline and validate input per business rules.

## 7. Managing dynamic data and templates in Java/Spring

Do not modify JSON via string concatenation per event. Keep templates stable and populate them with validated dynamic data. With the Slack SDK for Java, use models/builders to construct blocks; if storing JSON templates, use Jackson to parse and bind data cleanly.

A template might take fields like `incidentId`, `serviceName`, `severity`, `environment`, and `runbookUrl`. Before building the payload, check required fields, length limits, and allowed URLs. Data from logs, exceptions, or users must be sanitized/escaped before entering `mrkdwn` to avoid unintended formatting or mentions.

Basic example of building safe text:

```java
public record IncidentViewData(
    String incidentId,
    String serviceName,
    String severity,
    String environment,
    String summary
) {}

public String toSlackMrkdwn(IncidentViewData data) {
    String safeService = escapeSlackMrkdwn(data.serviceName());
    String safeSummary = escapeSlackMrkdwn(data.summary());

    return "*" + safeService + "*\n"
        + "Severity: " + escapeSlackMrkdwn(data.severity()) + "\n"
        + "Environment: " + escapeSlackMrkdwn(data.environment()) + "\n"
        + safeSummary;
}

private String escapeSlackMrkdwn(String value) {
    if (value == null) return "";
    return value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
```

This is a basic escaping example for Slack mrkdwn special characters, not a comprehensive filter for every content type. For required mentions, links, or Slack syntax, construct them intentionally from validated data rather than directly concatenating untrusted inputs.

Give each template a name and version, such as `incident-alert-v2`. Store JSON templates or block builders alongside test fixtures. When changing layouts, compare previews and real-device renders before release so a minor edit does not drop a button or alter an `action_id` before listeners are updated.

## 8. Testing interactions and response flows

Builder helps design buttons/selects, but it does not implement backend listeners. For a button to work, the Slack app must enable interactivity and configure an endpoint or Socket Mode. The backend must receive the payload, verify the request source, and acknowledge within Slack's timeout.

In HTTP mode, check the signing secret on the raw request before parsing the payload. With Bolt for Java, register listeners by `action_id`; with custom handlers, route payloads by `type`, `action_id`, and context. Next, validate user, workspace, message, and business permissions. Never run slow work prior to acknowledgement; acknowledge promptly and hand off to a queue or executor if needed.

Action mapping example:

| `action_id` | Backend action | Required checks |
|---|---|---|
| `ack_incident` | Assign incident owner | Incident is still open; user belongs to an authorized group |
| `open_runbook` | Open guidance link | URL is preconfigured and from a trusted origin |
| `select_severity` | Update incident severity | Value is in the allowed severity set; user is authorized to update |

A button rendering properly does not guarantee the action succeeded. Respond by updating the message, replying in a thread, or sending an appropriate notice once the business action is confirmed. Use idempotency keys or state checks to prevent duplicate operations when users click repeatedly.

## 9. Automated and manual testing

Combine unit tests for payload structure with integration tests in a test Slack workspace.

| Test type | Scope |
|---|---|
| Template unit tests | Sample data produces the right blocks, elements, text objects, and order |
| JSON parse tests | Payloads serialize/parse cleanly without escaping or Unicode bugs |
| Schema tests | Blocks and elements use valid fields, placements, and surfaces |
| Boundary tests | Long text, missing optional fields, large field/option lists, and near-limit payloads |
| API integration | Token, scopes, channel, method, and `ok` response work properly |
| Interaction integration | Buttons/selects invoke the right listener, ACK on time, and enforce permissions |
| Desktop/mobile review | Content is legible, actions are easy to tap, and layout is not fragile |
| Regression tests | Template changes do not drop `action_id`, `block_id`, or fallback text |

Manual test cases should cover long service names, multi-line summaries, long URLs, busy channels, narrow screens, unauthorized users clicking acknowledge, and messages already updated by someone else. Use synthetic or redacted data; never paste tokens, webhook URLs, or real customer data into Builder.

## 10. Pre-release template checklist

1. Confirmed the right surface: message, modal, or Home tab.
2. Reviewed preview and JSON in Block Kit Builder.
3. Verified JSON parses cleanly and blocks/elements/composition objects match schema.
4. Verified `blocks` and `elements` arrays keep proper reading and interaction order.
5. Confirmed `block_id`, `action_id`, and `value` match listeners and business rules.
6. Checked lengths and escaped dynamic content before inserting into `mrkdwn`.
7. Verified fallback text carries core information.
8. Test-sent the template using the right workspace's installation and token.
9. Checked Web API or webhook responses per contract; errors are never misread as success.
10. Tested buttons/selects end-to-end with backend listeners, request verification, and user permissions.
11. Reviewed the message on desktop and mobile with both short and long data.
12. Versioned the template with test fixtures to catch regressions.

Block Kit Builder enables fast design and structural inspection prior to integration. Final quality still depends on schema validation, sending permissions, interaction listeners, and testing in real Slack clients. Keeping these steps in the development workflow helps Java/Spring teams produce alerts that are clear, actionable, and consistent across screen sizes.
