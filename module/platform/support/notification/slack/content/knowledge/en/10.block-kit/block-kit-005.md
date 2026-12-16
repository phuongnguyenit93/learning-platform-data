# Actions, buttons, and links to business operations

## Buttons turn a message into the starting point of an operation

Block Kit does more than display information. A message can include buttons allowing recipients to open a remediation page, acknowledge an alert, take ownership of a ticket, or trigger a business action in the system. In Java/Spring applications, both halves must be designed: the payload rendered in Slack and the backend that receives, authenticates, and processes interactions.

There are two common interaction patterns:

1. **Open a link:** the button navigates the user to a page in the business application, such as a ticket details page. The destination page authenticates the user and checks permissions before displaying or modifying data.
2. **Send an interaction to the backend:** the button dispatches a `block_actions` payload to the Request URL configured in the Slack app. The backend verifies the request, checks authorization and business state, and then executes the action.

When Interactivity is enabled, clicking a button sends an interaction to the Request URL; if the button also defines `url`, Slack opens that address in the browser as well. Thus, a single button can open a page and generate an interaction event for the backend to record or orchestrate further. Regardless of the pattern, clicking a button never proves by itself that the user is authorized to modify data. The source system's backend must always verify identity, permissions, and current state.

```mermaid
flowchart TD
    A[Java/Spring app builds alert] --> B[Slack message with Block Kit]
    B --> C{Recipient clicks button}
    C -->|Open page| D[Browser opens business URL]
    D --> E[App authenticates and checks permissions]
    C -->|Act in Slack| F[Slack sends block_actions]
    F --> G[Backend verifies signature and payload]
    G --> H[Checks user, permissions, and business state]
    H --> I[Executes command and updates result]
```

## Button structure in Block Kit

A button is a Block Kit element with `type: "button"`. Buttons commonly appear inside an `actions` block or as the `accessory` of a `section` block. Key properties include:

| Property | Role |
|---|---|
| `type` | Always `button` for a button element |
| `text` | Display label; uses a `plain_text` text object |
| `action_id` | Stable identifier so the backend knows which action was clicked |
| `value` | Short data attached to the action, usually a business reference ID |
| `url` | Address opened when the user clicks a link button |
| `style` | Visual emphasis, typically `primary` or `danger` when appropriate |
| `confirm` | Displays a confirmation dialog before proceeding with the action |
| `accessibility_label` | Assistive-technology label when the visual label lacks sufficient context |

Treat `action_id` as an event name in the contract between Block Kit and the backend, such as `ticket_acknowledge` or `ticket_assign_to_me`. Do not generate a random new action ID per message if the backend needs to recognize the same operation across many messages. You can use `block_id` to identify a specific block; when updating messages, manage these IDs consistently.

`value` typically carries a ticket ID or correlation key such as `SUP-4821`. This is data returned by the payload, not proof of authorization. Do not place bot tokens, webhook URLs, session tokens, personal data, or trusted business decisions inside `value`.

### `actions` block example

An alert message can offer a button to open the ticket and a button to acknowledge it:

```json
{
  "text": "Ticket SUP-4821 requires attention",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Ticket SUP-4821 requires attention*\nSeverity: *P1*\nStatus: Open"
      }
    },
    {
      "type": "actions",
      "block_id": "ticket_actions_sup_4821",
      "elements": [
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Open ticket"
          },
          "action_id": "ticket_open",
          "url": "https://support.example.com/tickets/SUP-4821"
        },
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Acknowledge"
          },
          "action_id": "ticket_acknowledge",
          "value": "SUP-4821",
          "style": "primary"
        }
      ]
    }
  ]
}
```

`ticket_open` links to the business page, which must still enforce login and view permissions on the ticket. `ticket_acknowledge` is an interactive action for the backend to handle; the value `SUP-4821` merely helps the backend look up the corresponding ticket.

### Button in a section accessory

If there is only one supporting action, a button can sit as an accessory inside `section` for a tighter layout:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Sync job failed*\nJob: `daily-customer-sync`"
  },
  "accessory": {
    "type": "button",
    "text": {
      "type": "plain_text",
      "text": "View run"
    },
    "action_id": "job_open_run",
    "url": "https://ops.example.com/jobs/daily-customer-sync/runs/latest"
  }
}
```

Choose an `actions` block when grouping multiple buttons or clearly separating options. Use an accessory when a single action ties directly to its adjacent content. Do not add buttons purely for decoration; every button should have a clear purpose and predictable outcome for the user.

## Distinguishing URL buttons from command buttons

A button with `url` fits opening detail pages, approval screens, or monitoring pages inside the application. When the user opens the page, the web application must authenticate the login session, verify object access permissions, and protect state-changing operations with its own security controls.

A button without a URL that specifies `action_id` is typically used to send a command to the Slack Interactivity backend. Examples:

- `ticket_acknowledge`: records that an owner has acknowledged the ticket.
- `ticket_assign_to_me`: asks the system to assign the ticket to the clicking user.
- `incident_resolve`: requests closing an incident after checking preconditions.
- `deployment_approve`: requests approving a deployment.

The `action_id` name describes the intended action, while the backend decides whether that action is permitted in the current state. For example, `incident_resolve` must not automatically mark an incident resolved solely because that action ID arrived in a payload.

Do not use URLs containing secret tokens to turn links into an authentication mechanism. Do not embed sensitive data in query strings because URLs can appear in browser history, proxy logs, or analytics systems. Use non-sensitive reference IDs and let the destination page authenticate users with an appropriate session or OAuth flow.

## Enabling Slack Interactivity and configuring the Request URL

To receive button click events, the Slack app must enable **Interactivity & Shortcuts** and configure a **Request URL** pointing to an HTTPS endpoint reachable by Slack. This endpoint typically resides in the Java/Spring backend, for example:

```text
https://api.example.com/integrations/slack/interactions
```

Slack sends an HTTP POST to the Request URL when a user interacts with a Block Kit element. The body is usually `application/x-www-form-urlencoded`, where the `payload` field holds the interaction JSON. For buttons, the payload has `type: "block_actions"` and an `actions` array describing the clicked element.

A simplified payload looks like:

```json
{
  "type": "block_actions",
  "user": {
    "id": "U012ABCDEF"
  },
  "team": {
    "id": "T01234567"
  },
  "channel": {
    "id": "C0123456789"
  },
  "message": {
    "ts": "1734000000.000100"
  },
  "actions": [
    {
      "action_id": "ticket_acknowledge",
      "block_id": "ticket_actions_sup_4821",
      "value": "SUP-4821",
      "action_ts": "1734000010.000200",
      "type": "button"
    }
  ]
}
```

Actual payloads may include extra fields such as `container`, `response_url`, `trigger_id`, or metadata depending on the interaction type. Read only the fields needed per the current Slack schema; do not assume every payload carries the same set of fields.

### Verifying Slack request signatures

Never trust a request merely because it hits the right URL. The backend must verify the signature using the Slack app's **Signing Secret** before processing the payload. Slack sends the `X-Slack-Signature` and `X-Slack-Request-Timestamp` headers.

Verification steps:

1. Read the intact raw request body as bytes before parsing form parameters or JSON.
2. Check that the request timestamp falls within an acceptable window, typically around 5 minutes of skew, to mitigate replay attacks.
3. Construct the signature base string in the format `v0:{timestamp}:{raw_body}`.
4. Compute HMAC-SHA256 using the Signing Secret and prepend `v0=` to the hex digest.
5. Compare the received signature against the computed signature using constant-time comparison.
6. Parse and process `payload` only after the signature is valid.

Do not verify the signature on JSON that has been parsed and re-serialized, as the byte sequence may differ from the raw body Slack signed. Never log the Signing Secret or full signatures. The Signing Secret is specific to the app; it is distinct from bot tokens and Incoming Webhook URLs.

## Handling interactions in Java/Spring

The interaction endpoint should perform as little synchronous work as possible. Slack requires applications to respond quickly, typically within about 3 seconds. If business logic involves multiple service calls or slow database updates, verify the request, validate basic structure, enqueue the command, and return HTTP 200 to acknowledge receipt. A background worker continues processing and updates the message afterward.

Illustrative controller structure:

```java
@RestController
@RequestMapping("/integrations/slack")
public class SlackInteractionController {
    private final SlackSignatureVerifier signatureVerifier;
    private final SlackInteractionParser parser;
    private final SlackInteractionQueue queue;

    @PostMapping(
        path = "/interactions",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<Void> receive(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Signature") String signature,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp) {

        signatureVerifier.verify(rawBody, timestamp, signature);
        SlackInteraction interaction = parser.parseFormPayload(rawBody);
        queue.publish(interaction);
        return ResponseEntity.ok().build();
    }
}
```

`parseFormPayload` must properly decode the `payload` form field after verifying the signature on the raw body. `SlackSignatureVerifier` must check the timestamp, HMAC-SHA256, and constant-time comparison as described above. This is an illustrative skeleton; add exception handling, body-size limits, schema validation, and application-appropriate security configuration.

Do not let default Spring Security CSRF protection block the Slack endpoint before signature verification. If you need to exempt this endpoint from browser-oriented CSRF tokens, exempt only the specific Slack integration route and replace it with Slack signature verification; never disable CSRF across the entire application.

### Routing actions to business commands

After verifying the request, the backend reads `action_id` to select the handler. Example:

```java
public void handle(SlackInteraction interaction) {
    for (SlackAction action : interaction.actions()) {
        switch (action.actionId()) {
            case "ticket_acknowledge" -> ticketService.acknowledge(
                action.value(), interaction.userId()
            );
            case "ticket_assign_to_me" -> ticketService.assignToUser(
                action.value(), interaction.userId()
            );
            default -> auditService.recordUnsupportedAction(
                action.actionId(), interaction.teamId()
            );
        }
    }
}
```

The example assumes `interaction` has been parsed and authenticated. In practice, the handler must verify that `teamId` belongs to a configured workspace, `userId` is an authorized member, the channel/message matches a valid context, and the ticket still exists. Never trust `value` as authoritative data; use it to look up the object in the source system and then verify permissions and current state.

## Protecting business operations

Buttons can trigger critical changes. The backend should apply checks comparable to a standard business API:

- **Verify request origin:** verify the Slack signature on the raw body and timestamp to prevent spoofing and replay.
- **Verify workspace:** accept only `team.id`/workspaces present in the configured list.
- **Verify user:** resolve the user ID and map it to an internal account; check roles, permissions, and data scope.
- **Verify target object:** load the ticket/incident from the source system by reference ID; do not trust status, assignee, or amounts sent inside `value`.
- **Verify current state:** allow only valid transitions. For example, a closed ticket cannot be re-acknowledged unless the workflow explicitly allows it.
- **Prevent duplicate processing:** use a suitable idempotency key, such as combining message/action timestamp and action ID, or a uniquely persisted business command key.
- **Audit:** record who requested which action, on which object, the outcome, and timestamp; avoid logging secrets or unnecessary sensitive data.
- **Rate limit:** throttle interactions by user, workspace, or action type to mitigate abuse.

A `confirm` dialog helps users avoid accidentally clicking delete or resolve buttons. It is purely a UI confirmation; the backend must still verify permissions and business rules. `style: "danger"` likewise highlights risk visually without adding a technical security barrier.

### Confirm dialog example for sensitive actions

```json
{
  "type": "button",
  "text": {
    "type": "plain_text",
    "text": "Close incident"
  },
  "action_id": "incident_resolve",
  "value": "INC-2048",
  "style": "danger",
  "confirm": {
    "title": {
      "type": "plain_text",
      "text": "Confirm closing incident?"
    },
    "text": {
      "type": "mrkdwn",
      "text": "Close only after the root cause is resolved and the service is operating stably."
    },
    "confirm": {
      "type": "plain_text",
      "text": "Close incident"
    },
    "deny": {
      "type": "plain_text",
      "text": "Go back"
    }
  }
}
```

The dialog helps recipients understand the consequences before confirming. When Slack sends the interaction after confirmation, the backend must still check incident-closing permissions, current state, and prerequisites such as a post-incident checklist.

## Responding after a user clicks a button

After receiving `block_actions`, the backend must acknowledge the request within Slack's timeout. Afterward, it can update the user experience in one of the following ways:

1. **Update the message via Web API:** call `chat.update` with the message's channel and timestamp to replace buttons with the new status, e.g., "Acknowledged by ...". The bot requires appropriate scopes and access to the conversation.
2. **Respond via `response_url`:** for interaction payloads that provide this field, use the response URL within Slack's defined lifetime and usage limits to post a reply or update the message. Treat this URL as sensitive while active; do not log it.
3. **Send a private message:** use an appropriate mechanism to notify the clicking user of the outcome if the workflow requires personal confirmation.

When processing asynchronously, you can return HTTP 200 immediately after successful enqueuing and let the background worker invoke `chat.update`. If enqueuing fails, do not return a false success; record the error and apply proper retry/observability mechanisms. Never hold the HTTP request open waiting for long tasks that exceed Slack's response window.

An updated message should show the result clearly and avoid leaving expired buttons behind. For example, once a ticket is acknowledged, the backend can replace the `actions` block with a line "Acknowledged by @user" and retain the message timestamp so subsequent updates target the right message.

## Keeping business URLs safe and useful

Link buttons should navigate to a specific route such as `/tickets/SUP-4821`, `/incidents/INC-2048`, or a deployment page. URLs should:

- Use HTTPS and the application's official hostname.
- Never contain access tokens, passwords, webhook URLs, or personal data in the query string.
- Disallow arbitrary user-controlled hostnames; enforce an allowlist to prevent open redirects.
- Use non-sensitive reference IDs; let the destination page authenticate and check object access.
- Handle cases where the object has been deleted, closed, or the user no longer has permission.

If routing by environment, construct the URL from a trusted configured base URL rather than accepting a full URL from untrusted event data. For instance, the application can combine a configured base URL with a pattern-validated ticket ID.

## Choosing the right interaction pattern

| Need | Suitable component | Backend handling |
|---|---|---|
| Open ticket detail page | Button with `url` | Web page verifies session and ticket view permission |
| Mark as acknowledged | Button with `action_id` and `value` | Receive `block_actions`, verify user, and update ticket |
| Assign ticket to clicker | Interactive button | Map Slack user ID to internal account, then check assignment permission |
| Close incident | Interactive button with `confirm` | Check role, closing preconditions, and prevent duplicate operations |
| Pick one of multiple statuses | Select/menu or clearly labeled buttons | Validate selected value against enum and business state machine |
| Open deployment approval page | URL button | Approval page requires independent login and approval permission |

Do not create buttons for actions whose validation rules and outcome handling are not yet implemented on the backend. A button should appear only when recipients understand what happens upon clicking.

## End-to-end testing for buttons

Testing does not stop at validating Block Kit JSON. Verify the full path from message through backend to source system.

Scenarios to test:

1. Slack app has Interactivity enabled and an externally reachable HTTPS Request URL.
2. Valid requests with correct signatures are accepted; invalid signatures or stale timestamps are rejected.
3. Raw body is verified before parsing the form payload; the URL-encoded `payload` is decoded accurately.
4. `action_id` routes to the right handler; unsupported actions do not mutate business data.
5. Disallowed workspaces or users are blocked from executing operations.
6. Unauthorized users cannot assign, close, or approve objects simply by clicking a button.
7. Tampered `value` or references to other objects cannot bypass permission and state checks.
8. Repeated clicks do not produce duplicate operations; processing is idempotent per business rules.
9. The endpoint responds quickly within Slack's limit; long work executes asynchronously.
10. The message updates in the exact channel and timestamp after the operation completes.
11. Link URLs use HTTPS, allowed hostnames, and no secrets.
12. Logs and audits never record the Signing Secret, tokens, `response_url`, or sensitive data.

Test on a staging workspace with a dedicated Slack app. Use simulated ticket/incident data, covering success cases, revoked permissions, changed states, and replayed requests.

## Conclusion

Block Kit buttons create a path from Slack messages to business pages or operations. URL buttons open remediation pages; buttons with `action_id` deliver interaction payloads to the backend when Slack Interactivity is enabled and the Request URL is configured. Java/Spring applications must verify signatures on raw request bodies, respond promptly, check workspace, user, permissions, and object state, and execute idempotently. `value`, `confirm`, and `style` help pass context and guide users, but they do not replace backend security checks. Designing these layers properly turns Slack alerts into controllable coordination tools rather than buttons that can unexpectedly mutate data.
