# When to Use Acknowledge, Claim, or Open Business Page Buttons

A Slack notification may only need to provide information, but some situations require recipients to take the next step directly in the channel. Block Kit buttons help users acknowledge seeing an alert, claim responsibility for handling it, or open the exact related business page. Choosing the right interaction type helps teams respond quickly and reduces manual coordination.

These three actions have different meanings. **Acknowledge** records that someone has received the information; **claim** transfers task ownership to one person; **open business page** only navigates the user to the source system. You should not use a generic button like "OK" to represent all three states.

## 1. When does a notification need buttons?

Only add a button when there is a clear action that is valuable at the moment the notification is read and the application knows how to process the result. If the notification is purely informational, a plain text message or non-interactive Block Kit message is usually easier to read.

| Situation | What to use? | Why |
|---|---|---|
| On-call person needs to confirm they saw the alert | "Acknowledge" button | Records who acknowledged and when, letting the team know the alert has been received |
| Someone needs to take ownership of a ticket/incident | "Claim" button | Assigns an owner in a controlled way and prevents multiple people from assuming someone else is handling it |
| Recipient needs to view a record, dashboard, or incident details | "Open incident" link button | Navigates to the full data source without stuffing long content into Slack |
| Notification is just a status update, no response needed | No button needed | Avoids unnecessary interactions and keeps the message uncluttered |
| Task requires a long form, multiple choices, or multi-step approval | Open the business page or a dedicated workflow | A Slack message should be a quick entry point; complex workflows need a full UI and proper permission checks |

A practical rule: if the recipient does not need to do anything, do not add a button. If they only need to view more information, use a link. If you need to record an action that affects business state, use an interactive button and handle it on the backend.

## 2. Distinguishing acknowledge, claim, and open page

### Acknowledge seeing the alert (acknowledge)

An acknowledge button answers the question: "Has someone received this alert yet?" For example, an on-call engineer clicks "Acknowledge" to record that they have seen a payment error alert.

Information that should be stored includes:

- Alert or incident ID.
- Slack user ID of the person who acknowledged.
- Timestamp of acknowledgment in the system.
- Channel and message reference if needed to link back to the notification.
- Processing result of the click, e.g., `ACKNOWLEDGED` or `ALREADY_ACKNOWLEDGED`.

Acknowledging does not mean the person has taken ownership of handling it, resolved the incident, or closed the incident. If the workflow requires both, store two separate states.

### Claim / assign handling (claim/assign)

A "Claim" button answers the question: "Who is primarily responsible for this work?" When clicked, the backend needs to check the current state and assign an owner according to policy.

For example, two engineers click almost simultaneously. The backend must ensure only one person wins the first claim operation if the workflow requires a single owner. Do not rely on Slack's button rendering or the order requests arrive at the frontend to decide who gets the task.

Claiming usually requires storing the owner, claim timestamp, ticket/incident status, and change history. If the task already has an owner, the backend must return a result such as "Already claimed by ..." or allow handoff through a separate workflow. Never silently overwrite the current owner.

### Open business page (open page)

A link button only navigates the user to a page such as incident detail, ticket, deployment, or dashboard. It does not automatically acknowledge reading, assign an owner, or change business state.

The target page must still authenticate the user and check access permissions. Just because a user can see a URL in Slack does not mean they have permission to view the data. Do not embed tokens, passwords, or sensitive data in the URL query string.

## 3. Choosing buttons by impact level

Use labels that accurately describe the outcome the operation will produce.

| Button label | Meaning to execute on backend | What it should not imply |
|---|---|---|
| "Acknowledge" | Record that the user has received the alert | Does not mean the incident has been handled |
| "Claim" | Assign the clicking user as owner if eligible | Does not mean the incident has been resolved |
| "Open incident" | Open the incident detail page | Does not mean the user has taken responsibility |
| "Close incident" | Change status to closed if policy allows | Should not be placed next to acknowledge without explaining conditions |
| "Cancel deployment" | Execute a high-impact operation | Requires additional confirmation and strict permission checks |

Buttons with irreversible or high-impact actions should have a confirmation dialog, such as canceling a deployment or closing an incident. For simple, reversible actions like acknowledge, a confirmation dialog usually only slows the user down.

## 4. Using Block Kit `actions` and `button`

Block Kit uses the `actions` block to group interactive elements such as buttons, select menus, or date pickers. A button typically has these fields:

- `type: "button"`.
- `text`: display label, usually a `plain_text` text object.
- `action_id`: identifier for the action that the application registers a handler for.
- `value`: reference data sent by the application and returned when the user clicks.
- `style`: display hint such as `primary` or `danger`.
- `url`: URL to open a page when the button is used as a link.
- `confirm`: confirmation dialog before executing the action.

Example of an alert with acknowledge, claim, and open incident buttons:

```json
{
  "text": "[PRODUCTION] Incident INC-842 needs attention. Please acknowledge or claim.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Payment Alert"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Payment error rate exceeded threshold. Incident: *INC-842*\nSeverity: *High*"
      }
    },
    {
      "type": "actions",
      "block_id": "incident_INC-842_actions_v1",
      "elements": [
        {
          "type": "button",
          "action_id": "incident_acknowledge",
          "text": {"type": "plain_text", "text": "Acknowledge"},
          "value": "INC-842"
        },
        {
          "type": "button",
          "action_id": "incident_claim",
          "text": {"type": "plain_text", "text": "Claim"},
          "value": "INC-842",
          "style": "primary"
        },
        {
          "type": "button",
          "text": {"type": "plain_text", "text": "Open incident"},
          "url": "https://ops.example.com/incidents/INC-842"
        }
      ]
    }
  ]
}
```

The first two buttons are interactive actions because they have an `action_id`; Slack sends an interaction payload to the app's Request URL when a user clicks. The "Open incident" button is a link button; it navigates the browser to the business page and should not be treated as proof that the user has acknowledged or claimed the incident.

`value` should contain a short reference ID, not the entire business object or confidential information. The backend must look up the data and check permissions based on identity, workspace, and current state.

## 5. Configuring Interactivity in the Slack app

To handle button actions, you need to enable Interactivity in the Slack app settings and provide a Request URL that Slack can call. This URL usually points to the deployed Bolt/Servlet endpoint, for example:

```text
https://notify.example.com/slack/events
```

The application must verify the request signature using the Signing Secret before trusting the payload. With Bolt for Java, the `RequestVerification` middleware is enabled by default in standard configurations. Do not disable signature verification just to make test buttons work.

If the application already receives slash commands or Events API requests through the same Bolt endpoint, you can share the Request URL across the interaction types Slack sends to the app. Ensure proxies/gateways do not alter the raw request body or strip signature headers.

Interactive buttons require a public HTTPS endpoint in HTTP mode. For local environments, use a controlled HTTPS tunnel so Slack can send requests to the development machine. Do not use an Incoming Webhook URL as the Request URL for receiving interactions; the webhook URL is a sending destination, whereas the Request URL is an incoming request endpoint.

## 6. Handling button actions with Bolt for Java

Bolt lets you register handlers by `action_id`. The example below reads the incident ID, Slack user ID, and channel, then performs the acknowledgment:

```java
app.blockAction("incident_acknowledge", (req, ctx) -> {
    var payload = req.getPayload();
    var action = payload.getActions().get(0);

    String incidentId = action.getValue();
    String slackUserId = payload.getUser().getId();
    String channelId = payload.getChannel().getId();
    String messageTs = payload.getMessage().getTs();

    acknowledgementService.acknowledge(
        incidentId,
        slackUserId,
        channelId,
        messageTs
    );

    return ctx.ack();
});
```

The example uses modern Java with `var`; on older JDKs, declare concrete types according to the pinned Slack Java SDK. `acknowledgementService` is an application-defined business service. Before recording, the service needs to verify that the incident exists, belongs to a valid workspace, the message actually references that incident, and the user is permitted to acknowledge it.

### Acknowledge quickly, update the message later

Slack requires the app to acknowledge an interaction within a short deadline, typically 3 seconds. Do not call a slow service, wait on a long lock, or run a multi-step workflow before calling `ctx.ack()`.

If the DB operation can complete quickly, execute a short transaction and then ack. If the work takes longer, write a durable command/job to a queue before acking, and let a worker handle the rest. Once a result is available, the application can update the message using `chat.update` or send an appropriate separate response.

Do not ack with success before a durable command has been persisted if the user expects the operation to be guaranteed. If the queue/DB is unavailable, return an appropriate error and log it instead of reporting "Received" and losing the request.

## 7. Safely handling the "Claim" button when multiple people click

The claim button can be clicked by multiple team members almost at the same time. The backend must atomically decide who becomes the owner. Do not read the owner and then write the owner in two separate statements without a transaction/condition, because two requests can both see the task as unclaimed.

SQL example using a conditional update:

```sql
UPDATE incident
SET owner_slack_user_id = :slackUserId,
    claimed_at = CURRENT_TIMESTAMP,
    status = 'IN_PROGRESS'
WHERE incident_id = :incidentId
  AND status = 'OPEN'
  AND owner_slack_user_id IS NULL;
```

If the number of updated rows is `1`, the current user successfully claimed it. If it is `0`, the incident may have already been claimed by someone else, closed, or is no longer in a claimable state. The backend needs to read the current state and return a clear response.

Another approach is a transaction with optimistic locking (`@Version`) or a row lock. Whichever approach is used, the claim operation must be atomic and idempotent according to business policy.

Do not update the owner just because the payload has `value: "INC-842"`. Verify:

- `team_id`/workspace belongs to a valid installation.
- `channel_id` and `message.ts` match the incident's notification.
- `action_id` is in the app's allowlist.
- The incident is still open and the user has permission to claim it.
- The User ID in the payload is an authenticated Slack identity.
- The request has not been processed before, or repeated operations can safely return the same result.

## 8. Idempotency and handling repeated clicks

A user might click a button twice, Slack might resend the request, or network issues might leave the client unsure whether the first click was processed. The application needs to avoid creating multiple business actions for the same interaction.

You can build an internal deduplication key from verified fields such as:

```text
team_id + channel_id + message_ts + user_id + action_id + action_ts
```

Store the key with a unique constraint so only one request is processed. If the same interaction arrives again, return ack without repeating side effects. This key is an internal mechanism; it is not an idempotency key guaranteed by Slack for every workflow.

For acknowledge, the operation can be designed to be idempotent: the same user clicking again does not create a new acknowledgment record. For claim, if the owner is already that same person, return "You have already claimed this"; if the owner is someone else, return "Already claimed by ..." according to display policy.

## 9. Responding with the result after clicking

After handling a button action, help the user understand whether the operation succeeded. There are three common response patterns:

| Response type | When to use | Example |
|---|---|---|
| Update original message with `chat.update` | The status is shared information the whole team needs to see | Replace the claim button with the line "In progress by @minh" |
| Ephemeral response | The result is only meant for the person who clicked | "You have claimed incident INC-842." |
| Post a message/thread reply | Need to record progress in the conversation | "Minh claimed the incident; ETA update in 10 minutes." |

Avoid posting a new message for every click if you only need to update the shared status. You can update the original message to keep the channel free of duplicate notifications. If an audit trail is needed, log the event to the database or post a thread reply per policy.

Example of updating the message after a successful claim:

```java
methods.chatUpdate(req -> req
    .channel(channelId)
    .ts(messageTs)
    .text("[PRODUCTION] Incident INC-842 is now being handled by <@U0123456789>."));
```

This is a text-content example; in a real application, you can rebuild `blocks` to remove the claim button or display the new status. `chat.update` requires the correct `channel` and `ts`, a token with `chat:write`, and permission to update the message per Slack's rules. If the message has been deleted or can no longer be updated, record the status instead of unexpectedly posting a brand new message.

## 10. Business page link buttons

If the goal is navigation, use a button with `url` or a link in a section. The destination page can be:

- Incident detail or ticket.
- Metrics dashboard, log search, or trace.
- Deployment/rollback page.
- Customer record in a permission-controlled CRM.
- Runbook or incident response documentation.

URL example:

```json
{
  "type": "button",
  "text": {"type": "plain_text", "text": "Open ticket"},
  "url": "https://support.example.com/tickets/TCK-2048"
}
```

### Protecting URLs

- Use HTTPS and domains belonging to managed systems.
- Do not put access tokens, API keys, passwords, or session cookies in URLs.
- Do not use URLs arbitrarily supplied by a notification sender without checking an allowlist/domain.
- The destination page must authenticate the user and check permissions on each record.
- Use non-sensitive reference IDs; if time-limited links are needed, generate a short-lived signed token with minimal scope and do not use it as a substitute for permission checks on the destination page.
- Avoid putting PII or sensitive incident details in query strings because URLs can appear in browser history, proxy logs, or referrers.

If you need to track whether a user opened the page, do not treat a plain URL button click as reliable proof that they viewed or understood the content. You can record it when the user performs an authenticated action inside the business page.

## 11. When is a confirmation dialog needed?

Button elements support `confirm` to show a confirmation dialog before sending the action. Use it when the operation has high impact, is hard to reverse, or could cause disruption.

Example of a cancel deployment button:

```json
{
  "type": "button",
  "action_id": "deployment_cancel",
  "text": {"type": "plain_text", "text": "Cancel deployment"},
  "style": "danger",
  "value": "DEP-842",
  "confirm": {
    "title": {"type": "plain_text", "text": "Cancel deployment?"},
    "text": {"type": "mrkdwn", "text": "This action will stop the running deployment."},
    "confirm": {"type": "plain_text", "text": "Cancel deployment"},
    "deny": {"type": "plain_text", "text": "Go back"}
  }
}
```

A confirmation dialog only reduces accidental clicks in the UI. The backend must still verify permissions, deployment state, and cancellation conditions at the moment the action is received. Do not treat the user clicking "Confirm" as sufficient reason to skip authorization or business validation.

Do not require a confirmation dialog for every button. Simple acknowledge buttons should execute quickly; constant confirmation dialogs waste on-call engineers' time when handling alerts.

## 12. Designing messages to avoid noise

A good interactive message makes the situation, who needs to act, and the outcome of each button clear.

Guidelines:

- Set a header describing the event and priority level.
- Show enough information to decide whether action is needed.
- Use specific verb labels: "Acknowledge", "Claim", "Open incident".
- Do not place multiple similar-sounding buttons like "OK", "Done", "Resolve" if the backend handles them differently.
- Use only one `primary` button for the message's main action; do not highlight every option.
- Use `danger` for destructive or high-risk operations, not just to draw attention.
- Limit the number of choices; if a workflow has many steps or many fields, open the business page.
- Update the original message when the state changes so later readers see the latest status.
- Include a top-level fallback `text` so notifications and screen readers have context.

Example of a message showing status after acknowledge:

```text
[PRODUCTION] Payment Alert — INC-842
Acknowledged by @minh at 10:42 UTC.
The acknowledger has received the alert; the incident is still open.
```

Example of status after claim:

```text
[PRODUCTION] Payment Alert — INC-842
In progress by @minh.
Incident status: IN_PROGRESS.
```

The content must accurately reflect backend data. Do not update the message to "Resolved" just because someone clicked the acknowledge button.

## 13. Persisting interaction state in Java/Spring

Do not use the Slack message as the primary source of truth for business state. Store acknowledge/claim state in the database, then sync the display to Slack.

Example schema:

```sql
CREATE TABLE incident_response (
    incident_id       VARCHAR(64) PRIMARY KEY,
    acknowledged_by   VARCHAR(64),
    acknowledged_at   TIMESTAMP,
    claimed_by        VARCHAR(64),
    claimed_at        TIMESTAMP,
    status            VARCHAR(32) NOT NULL,
    slack_team_id     VARCHAR(64),
    slack_channel_id  VARCHAR(64),
    slack_message_ts  VARCHAR(32)
);

CREATE TABLE slack_interaction_log (
    interaction_key  VARCHAR(255) PRIMARY KEY,
    incident_id      VARCHAR(64) NOT NULL,
    slack_user_id    VARCHAR(64) NOT NULL,
    action_id        VARCHAR(128) NOT NULL,
    action_ts        VARCHAR(32),
    result           VARCHAR(32) NOT NULL,
    received_at      TIMESTAMP NOT NULL
);
```

This schema is illustrative. An incident may require multiple historical acknowledgments, in which case use an append-only event table instead of storing only a single `acknowledged_by`. `slack_message_ts` must be stored as a string to preserve Slack's timestamp format. Separating workspace and channel helps avoid message collisions across multiple installations.

### Idempotent acknowledge service

Pseudo-code example at the service layer:

```java
@Transactional
public AcknowledgeResult acknowledge(
        String incidentId,
        String slackUserId) {

    Incident incident = repository.findByIdForUpdate(incidentId)
        .orElseThrow(IncidentNotFoundException::new);

    if (incident.isClosed()) {
        return AcknowledgeResult.closed();
    }

    if (incident.isAcknowledged()) {
        return AcknowledgeResult.alreadyAcknowledged(
            incident.getAcknowledgedBy());
    }

    incident.acknowledge(slackUserId, clock.instant());
    return AcknowledgeResult.acknowledged();
}
```

`findByIdForUpdate` and the result types are application-defined examples. Optimistic locking or conditional updates can be used instead. Define the policy when multiple people acknowledge: store only the first person, store all acknowledgers, or store only an acknowledged flag.

## 14. Securing interaction payloads

A button action is a request from Slack, but the data inside must still be validated before changing business state.

- Verify the Slack signature using the Signing Secret and check the request timestamp.
- Only accept registered `action_id` values; do not execute actions based on arbitrary action strings.
- Obtain the Slack user ID from the verified payload, not the actor's identity from `value`.
- Verify the workspace/team and installation match the incident data.
- Check that the user has permission to acknowledge, claim, close, or perform the requested operation.
- Verify the channel and message timestamp belong to a notification created by the application.
- Treat `value` as an input reference; look up the actual state in the database.
- Do not place secrets, tokens, or customer data in `value` or URL buttons.
- Redact payloads and personal information in logs.

A Slack signature proves the request came from Slack and the body was not altered in transit; it does not prove the user has business authorization on the incident. Authorization must still be performed on the backend.

## 15. Error handling and race conditions

| Situation | How to respond |
|---|---|
| Incident already claimed by someone else | Do not overwrite owner; return result to the clicker and update the message if needed |
| Incident already closed | Reject claim/ack per policy and display the closed status |
| Clicker lacks permission | Do not modify data; return an appropriate response and log an audit event |
| Action is resent | Deduplicate or return the same idempotent result |
| Slack message was deleted | Do not assume the action is still valid; check the incident and handle per business logic |
| `chat.update` fails after DB update | Keep the saved business state; schedule message re-sync, do not roll back a successful claim just because the UI failed |
| Interaction ack timeout | Check whether the command/job was durably persisted; avoid duplicate processing |
| Business page URL expired | Generate a new link via an authenticated page; do not send long-lived tokens in URLs |

Decouple business state from Slack display state. If the DB has recorded the claimer but `chat.update` hits a rate limit, the incident still belongs to that person; a worker can update the message after the rate limit clears. Never let a UI failure revert a successful business transaction.

## 16. Testing

Tests must verify backend behavior, not just that buttons appear in Slack:

- The message has fallback text and the right three types of choices per business rules.
- The acknowledge button records the right incident, Slack user ID, and timestamp.
- The claim button assigns only one owner when two people click simultaneously.
- Repeated clicks on the same action do not create duplicate side effects.
- Unauthorized users cannot claim or close an incident.
- A forged `value` or an incident ID belonging to another workspace does not modify data.
- The URL button opens the right domain/record; the target page still requires login and checks permissions.
- A confirmation dialog is used for high-impact actions; the backend still checks state after confirmation.
- Requests with invalid signatures are rejected by Bolt; valid requests are processed by the handler.
- The handler acknowledges within Slack's required deadline; long tasks run via a worker/queue.
- `chat.update` updates the exact message using the stored `channel` and `ts`.
- If updating Slack fails, business state remains accurate and a re-sync mechanism exists.
- Logs do not contain the Signing Secret, Bot Token, sensitive URLs, or full payloads.

Unit tests can mock the Bolt service and repository to verify permissions, idempotency, and race conditions. Integration tests use a sandbox workspace/channel to verify Block Kit renders properly and button actions reach the endpoint. Never test cancellation/closing actions or modify production data using test buttons.

## 17. Flow for choosing interaction type

```mermaid
flowchart TD
    A[Prepare Slack notification] --> B{What does the recipient need to do?}
    B -->|Read information only| C[Send message without buttons]
    B -->|Confirm alert seen| D[Acknowledge button]
    B -->|Take responsibility| E[Claim button]
    B -->|View details| F[Open business page button]
    B -->|Execute multi-step workflow| G[Open workflow or business page]
    D --> H[Backend verifies and records state]
    E --> I[Backend atomically claims and checks permissions]
    F --> J[Target page authenticates and authorizes]
    G --> J
    H --> K[Update display status]
    I --> K
```

## 18. Key principles to remember

The "Acknowledge" button records who received the alert; the "Claim" button assigns task ownership; the "Open page" button only navigates to the source system. These three actions are not interchangeable. Only add a button when there is a clear next step; if no response is needed, send a regular message.

For interactive buttons, use Block Kit `actions`/`button`, register `action_id`, enable Interactivity, and handle payloads via Bolt after verifying signatures. Ack requests quickly, validate user/workspace/channel/incident on the backend, persist state durably, and handle claims atomically to avoid contention. For link buttons, protect URLs and check permissions on the destination page. Update the Slack message after business state is recorded—never treat a button click or UI update as the primary source of truth.
