# Distinguishing Technical Acknowledgment from Business Confirmation

## One button click involves two different kinds of confirmation

When a user clicks a button in Slack, Slack sends an interaction request to the application's Request URL. The Java/Spring backend needs to respond quickly so Slack knows the request was received. However, returning HTTP `200 OK` from the backend only confirms the communication layer; it does not prove that the business operation has completed.

For example, an on-call engineer clicks the **"Claim"** button on a ticket alert. Two separate things happen:

1. **Technical acknowledgment:** the backend received and verified the interaction request, then replied to Slack within the required deadline.
2. **Business confirmation:** the support system checked permissions, verified ticket state, and recorded the on-call engineer as the ticket assignee.

If the backend returns HTTP `200` right after receiving the request while a background worker has not yet updated the ticket, Slack has already received technical acknowledgment. The ticket may still be in `OPEN` or `UNASSIGNED` state. Only after the business transaction commits successfully should the system notify users that the ticket has been claimed.

```mermaid
sequenceDiagram
    actor U as On-call engineer
    participant S as Slack
    participant A as Spring Interaction API
    participant Q as Outbox/Queue
    participant B as Business Service
    participant DB as Database

    U->>S: Click "Claim"
    S->>A: block_actions request
    A->>A: Verify signature and payload
    A->>Q: Persist interaction command durably
    Q-->>A: Saved
    A-->>S: HTTP 200 (technical acknowledgment)
    S-->>U: Slack confirms action received
    Q->>B: Process command
    B->>DB: Check permissions and update ticket
    DB-->>B: Commit succeeded
    B->>S: Update message / send outcome response
    S-->>U: "Claimed by ..."
```

In the `SUPPORT_NOTIFICATION_SLACK` system, this distinction prevents users from confusing Slack receiving a click with a ticket changing state. The UI should reflect the exact stage: request received, processing, succeeded, or rejected.

## What is technical acknowledgment?

When Slack sends an interactive request such as `block_actions`, the application must respond within a short window, typically **3 seconds**. If the backend fails to respond on time, Slack may show an interaction error or report that the app did not respond.

In a custom Spring endpoint, technical acknowledgment is usually a successful HTTP response, such as HTTP `200 OK`. With Slack Bolt, the handler calls `ack()` to send acknowledgment. This is a protocol-level response to Slack, not evidence of a business outcome.

A technical acknowledgment has these characteristics:

- Confirms the request was received and handled at the protocol layer by the backend.
- Is sent within Slack's interaction SLA.
- Does not mean the ticket was assigned, the incident was closed, or the deployment was approved.
- Does not replace checking permissions, state, and business preconditions.
- Should not be sent before the backend is capable of taking responsibility to continue processing the request.

For very short tasks, the backend can run the business logic and then return HTTP 200 if completion within the deadline is guaranteed. For tasks that may take time, verify the request, persist the command to a durable outbox/queue, and return HTTP 200; a worker processes the business work afterward.

### HTTP 200 does not equal business success

HTTP `200` indicates the endpoint returned a successful response at the HTTP layer. It does not say that:

- The person who clicked has permission to claim the ticket.
- The ticket is still open and has not been claimed by someone else.
- The database committed the business change.
- An external system completed the action.
- The Slack message was updated with the final state.

Do not use text like "Claimed" right inside the acknowledgment response if the backend has only queued a pending command. You may return a neutral phrase such as "Request received, processing" if the interaction design needs immediate feedback; the final outcome must be sent only after the business service confirms it.

## What is business confirmation?

Business confirmation is the outcome recorded by the source system after applying domain rules. It answers the question: "Did the operation the user requested actually happen?"

For a `ticket_acknowledge` button, business confirmation may include:

1. Identifying the clicker from the Slack user ID and mapping them to a verified internal account.
2. Verifying the workspace and ticket belong to the right tenant/scope.
3. Checking whether the user has permission to claim the ticket.
4. Reading the current state and confirming the ticket can still transition to `ACKNOWLEDGED` or `ASSIGNED`.
5. Executing the state transition inside a database transaction.
6. Recording actor, timestamp, before/after state, and result in the audit log.
7. After commit, updating the Slack message so recipients see the actual result.

If the ticket was already claimed by someone else beforehand, the backend may reject the command or return an idempotent result per policy. Even if the outcome is a rejection, the request may still have received a successful technical acknowledgment; the two results do not contradict each other.

### Example states to distinguish

| Status | Meaning | Who confirms? |
|---|---|---|
| `RECEIVED` | Endpoint received the request and verified signature/payload | Interaction API |
| `QUEUED` | Command was durably persisted for later processing | Outbox/queue |
| `PROCESSING` | Worker is checking and executing business logic | Business worker |
| `SUCCEEDED` | Business change committed successfully | Source system |
| `REJECTED` | Command is valid at the protocol level but disallowed by business rules | Source system |
| `FAILED` | Business processing encountered an error and did not complete | Source system |
| `UNKNOWN` | Cannot determine whether the transaction or side effect completed | Reconciliation process |

You do not necessarily have to store all of these states in every application, but you need a way to distinguish a received request from a completed business action. In particular, never transition `QUEUED` to `SUCCEEDED` simply because HTTP 200 was returned to Slack.

## Why acknowledgment must be fast while business processing can be slow

Slack requires endpoints to respond quickly so the interactive UI does not hang. Meanwhile, business processing may need database calls, multiple service checks, authorization checks, ticket updates, and audit logging. Trying to run everything synchronously inside the Slack request risks exceeding the response deadline.

A suitable implementation pattern is:

1. Read the raw request body and verify the Slack signature.
2. Parse the payload after verification; validate required `type`, `team`, `user`, and `actions`.
3. Create an internal command with a stable ID and minimal reference info.
4. Persist the command to a transactional outbox or durable queue.
5. Only after persistence succeeds, return HTTP 200 to Slack.
6. A worker picks up the command, verifies permissions and current state, and executes the business logic.
7. Once a final outcome is available, update the message or send an appropriate response.

Do not return HTTP 200 and only then try to push the command into an in-memory/non-durable queue if losing the command would lose the user's action. If enqueueing fails before acknowledgment, return an appropriate error and log it for investigation; never confirm receipt when the application has nowhere to store the request.

### Verifying signatures before acknowledgment

Interaction requests must be verified using the Slack app's Signing Secret. The backend checks `X-Slack-Signature` and `X-Slack-Request-Timestamp` against the raw body before trusting the payload.

General procedure:

- Read the raw body intact before form parsing.
- Validate the timestamp to limit replay attacks.
- Construct the signature base string `v0:{timestamp}:{raw_body}`.
- Compute HMAC-SHA256 using the Signing Secret.
- Compare signatures using constant-time comparison.
- Only parse `payload` and store the command after the signature is valid.

A request with an invalid signature must not be treated as valid and must not be placed on the business queue. Return HTTP `401` or `403` per endpoint convention; never send a success acknowledgment for an untrusted payload.

## Spring endpoint example: persist command then return HTTP 200

The example below illustrates the processing boundary. `SlackSignatureVerifier` must verify the raw body, and `SlackPayloadParser` decodes the `payload` form field after verification.

```java
@RestController
@RequestMapping("/integrations/slack")
public class SlackInteractionController {
    private final SlackSignatureVerifier signatureVerifier;
    private final SlackPayloadParser payloadParser;
    private final InteractionOutbox outbox;

    public SlackInteractionController(
            SlackSignatureVerifier signatureVerifier,
            SlackPayloadParser payloadParser,
            InteractionOutbox outbox) {
        this.signatureVerifier = signatureVerifier;
        this.payloadParser = payloadParser;
        this.outbox = outbox;
    }

    @PostMapping(
        path = "/actions",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<Void> receive(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Signature") String signature,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp) {

        signatureVerifier.verify(rawBody, timestamp, signature);
        SlackInteraction interaction = payloadParser.parse(rawBody);
        InteractionCommand command = InteractionCommand.from(interaction);

        outbox.store(command); // Must persist durably before acknowledgment.
        return ResponseEntity.ok().build();
    }
}
```

This is an illustrative skeleton; add exception handling, body size limits, schema validation, transactions, and metrics. `outbox.store` must durably commit before the method returns a response. If using a broker, clarify whether the publish operation is durably confirmed before returning 200.

Do not let Spring Security's default CSRF protection block the endpoint before the Slack signature is verified. When excluding this route from browser-focused CSRF tokens, exclude only the specific integration endpoint and replace it with Slack signature verification; never disable CSRF application-wide.

## Handling the command and confirming business outcome afterward

The worker reads the persisted command and calls the business service. Do not trust the button's `value` as a pre-validated decision; use it as a reference to load the ticket from the source system.

Example command handler:

```java
@Component
public class TicketAcknowledgeHandler {
    private final TicketService ticketService;
    private final SlackMessageUpdater messageUpdater;

    public TicketAcknowledgeHandler(
            TicketService ticketService,
            SlackMessageUpdater messageUpdater) {
        this.ticketService = ticketService;
        this.messageUpdater = messageUpdater;
    }

    public void handle(InteractionCommand command) {
        TicketActionResult result = ticketService.acknowledge(
            command.ticketId(),
            command.workspaceId(),
            command.slackUserId(),
            command.actionId()
        );

        messageUpdater.showResult(command, result);
    }
}
```

`ticketService.acknowledge` must map the Slack user ID to an internal actor, check permissions, and perform the state transition inside a transaction. `messageUpdater` runs only after the service returns a committed result or an explicit business outcome. If the Slack update fails, the ticket state remains the authoritative result; the worker can retry updating the UI without re-executing the business operation.

### Updating the message after getting the result

Once business logic finishes, the application can:

- Use `chat.update` to replace the buttons with the final status on the original message.
- Use the interaction's `response_url` to send an appropriate response when supported by the payload and still within its validity window.
- Send a private notice to the clicker if the outcome requires personal confirmation.

Example content after commit:

```text
*Ticket SUP-4821 has been claimed*
Assignee: @Nguyễn An
Status: In Progress
```

If business rules reject the action because someone else already claimed the ticket, the message must clearly state that, e.g., "Ticket has already been claimed by someone else." Never display "Claimed" just because the button was clicked or the endpoint returned 200.

## Preventing duplicate processing when users click multiple times

Users may click a button multiple times, Slack may resend requests under certain transport conditions, or two workers might pick up the same command if the consumer is not designed properly. Therefore, business logic must be idempotent.

A command can store:

| Field | Purpose |
|---|---|
| `interaction_id` | Unique internal ID of the received interaction |
| `team_id` | Workspace sending the interaction |
| `user_id` | Slack user who clicked |
| `action_id` | Selected action |
| `value` or `source_id` | Validated ticket/incident reference ID |
| `message_ts` | Message containing the button |
| `action_ts` | Timestamp of the action if provided in payload |
| `status` | `QUEUED`, `PROCESSING`, `SUCCEEDED`, `REJECTED`, `FAILED` |

You can place a unique constraint on an appropriate interaction key, such as workspace, message timestamp, action ID, user ID, and action timestamp. However, business idempotency must rely on domain object rules: a ticket can only be claimed by one actor at a time if the workflow requires it.

For example, updating a ticket with a conditional statement:

```sql
UPDATE support_ticket
SET assignee_id = :actor_id,
    status = 'IN_PROGRESS',
    acknowledged_at = CURRENT_TIMESTAMP
WHERE ticket_id = :ticket_id
  AND status = 'OPEN'
  AND assignee_id IS NULL;
```

If the updated row count is `1`, the operation won and can record a success audit in the same transaction. If it is `0`, the ticket may have already been claimed or its status is no longer eligible; re-read the state and return the corresponding business outcome. Never treat a second click as a new success solely because the command was technically acknowledged.

## Situations that easily cause confusion

| Situation | Technical acknowledgment | Business outcome |
|---|---|---|
| Valid signature, command saved, worker waiting | Succeeded | Not yet complete; currently `QUEUED` |
| Clicker lacks permission to claim ticket | May succeed | `REJECTED` after permission check |
| Ticket already claimed by someone else | May succeed | State unchanged; returns current state |
| Database/outbox failed to persist command | Should not ACK success | Not durably accepted |
| Command committed, but Slack message update failed | Succeeded | Business succeeded; only Slack display needs retry |
| Business service timed out after possible commit | May have ACKed | `UNKNOWN`; reconcile database before retrying |
| Slack did not receive HTTP response on time | Acknowledgment may fail | Business logic may still run if command was persisted; requires idempotency and observability |

The last point is crucial: Slack may fail to receive a response even though the backend persisted the command. That does not mean the command does not exist. If Slack or the user retries, the backend must detect the duplicate interaction and avoid applying the business change twice.

## Giving user feedback without overstating the outcome

UI messages should accurately reflect the state known to the backend:

- After the command is saved: "Request received, processing."
- When the worker starts: "Checking permissions and ticket status."
- When the transaction commits: "Claimed by ..."
- When business rules reject: "Ticket has already been claimed by someone else" or "You do not have permission to perform this action."
- When the system cannot determine the outcome: "Unable to confirm result yet; please check the ticket in the system."

Avoid using the same "Success" label for HTTP acknowledgment, enqueueing, and business commit. Operational dashboards should also expose separate metrics: interactions received, commands persisted, business operations completed, rejections, and `UNKNOWN` states.

## Testing acknowledgment and business confirmation

Tests must verify both layers independently:

| Scenario | Expected result |
|---|---|
| Request with valid signature, outbox commit succeeds | Endpoint returns HTTP 200 within SLA; command is `QUEUED` |
| Invalid signature or overly old timestamp | Request is rejected; no business command created |
| Outbox/database error before commit | No success acknowledgment returned; error logged/metered |
| Worker has not run yet, command saved | Slack was acknowledged; business action not yet reported as succeeded |
| Authorized user, ticket still OPEN | Business transaction commits; status `SUCCEEDED` |
| Unauthorized user | Business result `REJECTED`; ticket unchanged |
| Ticket previously claimed | Not reassigned; current state returned |
| Two simultaneous clicks | Only one state transition wins via condition/unique key |
| Slack message update fails after commit | State transition not re-run; only UI update retried |
| Business timeout with uncertain commit | Records `UNKNOWN`, re-reads state before retrying |
| Slack missed response, command already saved | Replayed interaction creates no duplicate business side effects |
| Callback or worker throws an exception | Error recorded; status never falsely marked `SUCCEEDED` |

Use a test clock or latches to verify endpoint response latency instead of relying on long `Thread.sleep()` calls. Mock the outbox, business service, and Slack updater separately to verify each layer owns only its own state. Integration tests on a staging workspace should exercise real buttons, valid signatures, and message updates after business work completes.

## Pre-release checklist

- [ ] Endpoint verifies Slack signature on raw body before parsing payload.
- [ ] Endpoint returns technical acknowledgment within Slack's interaction SLA.
- [ ] Command is durably persisted before returning HTTP 200 when asynchronous handling is needed.
- [ ] HTTP 200 is not recorded as business success.
- [ ] Worker validates workspace, user, permissions, and source object state.
- [ ] State transition and audit entry commit inside the business transaction.
- [ ] Command has an idempotency key and rules preventing double-claiming the same ticket.
- [ ] Appropriate states exist for `QUEUED`, `PROCESSING`, `SUCCEEDED`, `REJECTED`, `FAILED`, and `UNKNOWN`.
- [ ] Slack message displays "completed" only after a confirmed business outcome.
- [ ] Slack update errors after commit do not re-trigger business logic.
- [ ] Reconciliation exists for timeouts or lost acknowledgments when a command may have persisted.
- [ ] Logs exclude Signing Secret, bot token, `response_url`, and sensitive data.
- [ ] Separate tests verify HTTP acknowledgment, enqueueing, and business commit.

## Conclusion

Technical acknowledgment and business confirmation are two distinct outcomes. For Slack Interactivity, the backend must verify the request and respond fast, usually within ~3 seconds; HTTP 200 or `ack()` only confirms the transport layer. Business confirmation is issued only after the source system verifies identity, permissions, and state, and commits the change. For long tasks, persist the command durably before acknowledging, process asynchronously, and update the Slack message based on the final result. Clearly distinguish `RECEIVED`, `QUEUED`, `SUCCEEDED`, and `REJECTED`, and design idempotency so repeated clicks or lost responses never create duplicate side effects.
