# Disabling or Replacing Buttons After Processing Completes

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application can send Slack alerts with Block Kit action buttons. On-call engineers can click buttons like **Claim**, **Mark as resolved**, or **Open ticket**. Once the business operation completes, the message should be updated to reflect the new state and remove buttons that are no longer appropriate.

Block Kit buttons do not have a `disabled` attribute that an application can toggle directly like an HTML control. The standard approach is calling the Slack Web API `chat.update` to replace the block list: remove the button from the `actions` block, replace the button area with status text, or rebuild the entire message in its completed state. However, updating the UI alone is not enough to prevent duplicate clicks. The backend must still authenticate the clicker, lock the operation, and guarantee the business action completes only once.

## Why update the message after processing?

A message with buttons represents a pending action. When the action has already finished while the button remains visible, users can keep clicking and generating duplicate requests. Stale messages also make it harder for viewers to tell whether an incident is open, in progress, or closed.

Lifecycle example:

```text
Incident created
       |
       v
Slack message + "Claim" button
       |
       v
On-call engineer clicks button
       |
       v
Slack sends block_actions payload to application
       |
       v
Application verifies, ACKs, and processes business logic
       |
       v
Business work completes
       |
       v
chat.update: remove old button, show completed status
```

Updating the message keeps the visible state synchronized with business state. For instance, the **Claim** button can be replaced with the line `In progress by @user`; once the incident is closed, all action controls are replaced with `Resolved` along with the timestamp and actor.

## Block Kit buttons have no `disabled` attribute

Block Kit button elements support fields such as `text`, `action_id`, `value`, `style`, `url`, `confirm`, and `accessibility_label` depending on context. There is no HTML-equivalent `disabled` field. Do not send JSON like the following expecting Slack to disable the button:

```json
{
  "type": "button",
  "text": {
    "type": "plain_text",
    "text": "Completed"
  },
  "action_id": "incident_resolve",
  "disabled": true
}
```

This is not a valid button attribute for locking operations in Block Kit. You must remove the button from the message or replace it with a text block. Simply changing the label to `Completed` while keeping `action_id` leaves the button clickable and allows the backend to keep receiving actions.

Two common presentation patterns:

| Business state | What the message should display |
| --- | --- |
| Waiting for owner | `Claim` button and incident details |
| Owner assigned | Text `In progress by ...`; remove claim button |
| Action executing | Text `Updating...`; do not leave old actions re-triggerable |
| Completed | Completion status text, actor, and timestamp; remove obsolete buttons |
| Operation failed | Actionable error notice and a new retry button if business rules permit |

## Creating the initial message with buttons

When sending a message, each button needs a stable `action_id` so the backend recognizes the action type. The `value` field can carry a non-secret business ID such as an incident ID or action reference. Never place bot tokens, webhook URLs, or sensitive data into `value`.

Block Kit payload example:

```json
{
  "text": "Incident INC-2048 is waiting for an on-call responder to claim.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*INC-2048 — payment-api*\nError rate exceeded threshold. Please confirm an owner."
      }
    },
    {
      "type": "actions",
      "block_id": "incident_actions_v1",
      "elements": [
        {
          "type": "button",
          "action_id": "incident_claim",
          "text": {
            "type": "plain_text",
            "text": "Claim"
          },
          "value": "INC-2048",
          "style": "primary"
        },
        {
          "type": "button",
          "action_id": "incident_open_runbook",
          "text": {
            "type": "plain_text",
            "text": "Open runbook"
          },
          "value": "INC-2048"
        }
      ]
    }
  ]
}
```

`action_id` identifies the action on the backend; `block_id` helps distinguish block version or position. `value` is app-generated data, yet must still be validated against the database. Never assume that because a payload contains an incident ID, the clicker has permission to act on that incident.

When sending via the Slack Web API, save `channel` and `ts` of the message from the `chat.postMessage` response. Both values are required inputs to update the exact message with `chat.update`. If the message was posted inside a thread, still save the individual timestamp of the message containing the buttons; when updating, use that message's `ts`.

## Receiving actions and ACKing Slack on time

When a user clicks a button, Slack sends an interaction payload containing fields such as `actions`, `user`, `channel`, `message`, and timestamp. Interactivity must be enabled in the Slack app settings and the Request URL must point to a backend capable of receiving HTTPS requests.

Before running business logic, the backend must:

1. Read the raw request body and verify `X-Slack-Signature` using the signing secret.
2. Check `X-Slack-Request-Timestamp` to reject overly old requests per Slack's replay protection rules.
3. Parse the payload and validate `action_id`, `value`, user ID, channel ID, and message timestamp.
4. Verify the user has permission to perform the action on the corresponding incident.
5. ACK the interaction within Slack's required deadline, typically around 3 seconds.

An ACK only confirms the backend received the interaction; it does not mean business work is done. If the operation takes time, ACK first and push the work to a worker. Once the worker finishes, it calls `chat.update` to update the message.

Never execute a slow Slack call or a long business transaction before ACKing. If the endpoint responds past the deadline, Slack may display an interaction error even if the backend eventually finishes. Verify the signature on the raw body before parsing, and never log the signing secret or full payloads containing sensitive data.

## Updating the message with `chat.update`

`chat.update` updates an already posted message. For messages posted by the app's bot, the bot token needs appropriate write permissions, typically the `chat:write` scope. The request requires the channel ID and timestamp of the target message. When passing `blocks`, send the complete list of blocks the message should display after the update; do not send only the action block if you want to preserve other content.

JSON example updating the message after an incident is claimed:

```json
{
  "channel": "C0123456789",
  "ts": "1734000000.000100",
  "text": "INC-2048 is now being handled by on-call.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*INC-2048 — payment-api*\n:large_yellow_circle: In progress by <@U0123456789>."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Claimed at 14:32 UTC"
        }
      ]
    }
  ]
}
```

The updated message no longer contains an `actions` block, so the old button is removed from the UI. Message-level `text` still provides an appropriate fallback. If you want to keep the **Open runbook** button while removing the **Claim** button, rebuild the actions block containing only the still-valid button.

Example replacing status after completion:

```json
{
  "channel": "C0123456789",
  "ts": "1734000000.000100",
  "text": "INC-2048 has been resolved.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*INC-2048 — payment-api*\n:large_green_circle: *Resolved*\nHandler: <@U0123456789>"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Completed at 14:48 UTC · Duration: 16 minutes"
        }
      ]
    }
  ]
}
```

Do not include an `actions` block in the new list if the goal is to remove all buttons. If another action should remain, include only that button in the new blocks list after verifying it is still valid in the current state.

## Update example using the Slack Java SDK

You can construct a new `LayoutBlock` list and call `chatUpdate`. Example using Slack Java SDK builders:

```java
import static com.slack.api.model.block.Blocks.asBlocks;
import static com.slack.api.model.block.Blocks.section;
import static com.slack.api.model.block.Blocks.context;
import static com.slack.api.model.block.composition.BlockCompositions.markdownText;
import static com.slack.api.model.block.composition.BlockCompositions.plainText;
import static com.slack.api.model.block.composition.BlockCompositions.asElements;

List<LayoutBlock> completedBlocks = asBlocks(
    section(s -> s.text(markdownText(
        "*INC-2048 — payment-api*\n:large_green_circle: *Resolved*"))),
    context(c -> c.elements(asElements(
        plainText("Completed by on-call · 14:48 UTC")
    )))
);

ChatUpdateResponse response = methods.chatUpdate(request -> request
    .channel(channelId)
    .ts(messageTs)
    .text("INC-2048 has been resolved.")
    .blocks(completedBlocks));

if (!response.isOk()) {
    throw new SlackMessageUpdateException(response.getError());
}
```

This is a simplified example; verify packages, builders, and response types against the Slack Java SDK version in the project. `channelId` and `messageTs` must belong to a message the application is permitted to update. Never fabricate `messageTs` from the application clock, and never use the root timestamp if the button lives on a different reply inside a thread.

If you want to keep a still-valid button, build a new `actions` block with the corresponding `action_id`. The backend must still validate state before executing that action; the continued presence of a button never grants business authorization.

## Handling repeated clicks and nearly simultaneous clicks

Removing buttons from the message happens after the backend receives and processes a click. There is a window between when Slack dispatches an interaction and when `chat.update` succeeds. During that window, other users may click the button or Slack may resend the payload. Therefore, deduplication must live on the backend.

A safe flow:

1. Verify the Slack signature and parse the interaction.
2. Build an idempotency key from an action/event ID if available, or from a stable business combination like incident ID, action type, and revision.
3. Inside a transaction, verify the incident is in a state allowing the action and claim the operation using optimistic locking or an atomic update.
4. If already processed, ACK the interaction and return the current state; do not re-run side effects.
5. If claiming succeeds, persist the action request/outbox and ACK quickly.
6. A worker processes business logic and updates the message with `chat.update`.

Example atomic update in the database:

```sql
UPDATE incident
SET status = 'CLAIMED',
    assigned_user_id = :slack_user_id,
    version = version + 1,
    updated_at = now()
WHERE id = :incident_id
  AND status = 'OPEN'
  AND version = :expected_version;
```

If the updated row count is `1`, the claim won. If it is `0`, the incident may have already been claimed, closed, or its version changed. The backend returns the current state and does not execute side effects again. Only update the UI after the business state has been committed successfully.

Never rely on the button disappearing to guarantee once-only execution. Two click requests can arrive concurrently before the message is updated. Unique constraints on action requests or conditional database updates are far more reliable concurrency controls.

## Updating the UI across lifecycle states

You do not necessarily have to wait for an entire long workflow to finish before changing the message. You can update across business states:

| State | Blocks to display | Buttons |
| --- | --- | --- |
| `OPEN` | Incident details and impact info | `Claim`, `Open runbook` |
| `CLAIMED` | Assignee and claim timestamp | Remove `Claim`; optionally keep `Open runbook` |
| `IN_PROGRESS` | Progress and current owner | Keep only still-valid actions |
| `RESOLVED` | Outcome, resolver, and timestamp | Remove processing buttons; optionally keep doc links if needed |
| `FAILED` | Sanitized failure reason | Optionally add `Retry` if backend permits retries and enforces idempotency |

For asynchronous processing, you can update the message to `Processing...` right after a successful claim, then update again upon completion. Each update must build the full blocks for the new state to avoid losing content or leaving stale actions behind.

## Using `response_url` or `chat.update`?

An interaction payload may include `response_url` for the application to respond to the related message per Slack's rules. `response_url` is useful for interactive replies and can be used to replace the original message when appropriate. However, this URL has an expiration time and a usage count cap; treat it as sensitive data.

For durable status update workflows, `chat.update` is usually easier to control because the application proactively uses its bot token, stored channel ID, and message timestamp. It fits background workers, retries, and per-message auditing. Whichever mechanism you pick, handle update errors and never mark the UI as synced unless Slack confirmed the update.

Do not store `response_url` long-term in business tables unnecessarily. Never log this URL. If the response URL expires or exhausts its uses, use the Web API with the app's permissions to update the message.

## When business logic succeeds but `chat.update` fails

The database might already record an incident as `RESOLVED`, while Slack rejects the message update due to timeout, revoked token, or network failure. In that case, the business state is complete, yet the message still shows the old button.

Decouple business outcome from UI synchronization outcome:

- Persist the completed business state before or inside the business transaction.
- Create an outbox event requesting the Slack message update.
- Have a worker update the blocks and remove the button.
- On transient update errors, retry with bounded attempts per policy.
- If the message was deleted or can no longer be updated, record the sync error and emit an operational signal.
- The backend action handler always checks incident state; stale clicks cannot re-run a completed action.

Never roll back closing an incident just because the Slack message update failed. Slack is a display surface; the business database is the canonical source of state. When the message is re-synced, it must reflect the current state from the database rather than relying on an old click payload.

## Security and permission checks for handling actions

When receiving an interaction, the backend must verify:

- Request signature is valid via the signing secret and the timestamp is not too old.
- `action_id` belongs to the application's supported action allowlist.
- User ID has permission to act on the incident per role and tenant.
- Channel ID, message timestamp, and incident ID match stored records.
- The incident is still in a state permitting the action.
- `value` is never used as authentication proof or access authorization.

When updating a message, fetch the bot token from a secret store for the right installation/workspace. Never let clients supply arbitrary channel IDs or message timestamps to update other messages. Audit the clicker, action, incident, outcome, and correlation ID; never log the signing secret, bot token, or response URL.

## Testing button removal and replacement

Test the initial payload, the interaction handler, business state, and the post-update message:

| Scenario | Expected result |
| --- | --- |
| Initial message has `incident_claim` button | Button appears with valid `action_id` and `value` |
| Valid interaction, claim succeeds | Backend ACKs quickly, business state transitions to `CLAIMED` |
| After claim, `chat.update` succeeds | Claim button is removed; assignee text is displayed |
| Incident resolved | Updated message has no expired action controls |
| Button clicked twice | Only one business operation succeeds |
| Two users click simultaneously | Conditional update/lock lets only one user claim |
| Interaction with invalid signature or stale timestamp | Rejected before running business logic |
| Unauthorized user | Incident unchanged; appropriate response returned |
| `chat.update` times out after business completion | Outbox retains sync request; backend does not re-run action |
| Message update fails with `missing_scope` | Permission error logged and operational alert fired |
| Message update retry | Blocks reflect latest database state, never restoring old buttons |
| Button still visible during slow update | Backend rejects duplicate clicks via state and idempotency |

Unit tests can check that the block list passed to `chat.update` does not include completed actions. Integration tests in a test workspace verify buttons disappear or are replaced with text after the operation. Concurrency tests at the database layer must prove two clicks do not produce two side effects.

## Implementation principles

- Do not use a `disabled` attribute on Block Kit buttons; update the block list with `chat.update` to remove or replace buttons.
- Save the channel ID and `ts` of the exact message to update.
- ACK interactions fast, usually within ~3 seconds; run long work in background workers.
- Verify Slack signature, timestamp, action ID, user, channel, and business permissions.
- Prevent duplicate clicks using idempotency keys, unique constraints, or conditional database updates.
- Treat the business database as the canonical state source; the Slack message is a display to keep in sync.
- If business work finishes but updating the message fails, use an outbox/retry to sync the UI.
- Send the complete list of blocks to display on each `chat.update`; never leave stale actions behind unintentionally.
- Never log bot tokens, signing secrets, or `response_url`.
- Test repeated clicks, simultaneous clicks by multiple users, update timeouts, and retries.

Replacing buttons with status text after completion keeps Slack messages aligned with actual progress and avoids inviting users to trigger expired actions. Combining `chat.update` with interaction verification, business locking, and a UI-sync outbox keeps both backend state and displayed messages consistent even under repeated clicks or network failures.
