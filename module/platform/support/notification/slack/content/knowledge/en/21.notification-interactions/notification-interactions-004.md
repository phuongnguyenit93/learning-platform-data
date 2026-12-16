# Acknowledging Receipt Within Slack's Deadline Before Long Processing

Slack requires applications to acknowledge an interaction request within roughly 3 seconds. Meanwhile, the action triggered by the user may require querying data, calling business services, creating tickets, or sending notifications to multiple channels. Waiting for all of that work to finish before replying to Slack makes the request likely to miss the deadline, shows an interaction error to the user, and can cause the backend to process the same operation multiple times.

The proper design separates **acknowledging receipt** from **completing business work**. The handler authenticates the request, checks minimal conditions, persists the job to a durable store, and returns an ACK immediately. A worker handles the long-running work afterward and sends results via `response_url`, `chat.update`, `chat.postMessage`, or an API suitable for the interaction type. An ACK only confirms the application accepted responsibility for processing; it does not mean the business operation is finished.

```mermaid
flowchart TD
    A[Slack interaction request] --> B[Verify signature / envelope]
    B --> C[Fast parse and validate]
    C --> D{Immediate response body needed?}
    D -->|Options / field errors| E[Return Slack-required response]
    D -->|Long processing| F[Persist interaction job]
    F --> G{Commit succeeded?}
    G -->|No| H[Do not ACK success]
    G -->|Yes| I[ACK within 3 seconds]
    I --> J[Worker processes business logic]
    J --> K[Send follow-up / update message]
```

## 1. What does an interaction ACK mean?

When a user clicks a button, selects a menu item, uses a shortcut, or submits a modal, Slack sends an interaction payload to the configured Request URL. The backend must respond within roughly 3 seconds. With HTTP Interactivity, the ACK is usually HTTP 200; depending on the interaction type, the response body may be empty or contain a synchronous payload required by Slack. With Socket Mode, the ACK is a response carrying the exact `envelope_id` of the received envelope.

An ACK does not mean:

- Business work is complete.
- A Slack message was sent or updated successfully.
- The user has been granted permission to perform the operation.
- An external side effect has committed.
- A follow-up message has appeared in the channel.

An ACK means the application accepted the interaction at the protocol level. Therefore, only ACK with success after the job has been durably persisted or handed off through a durability-confirmed mechanism. Putting a `Runnable` into an in-memory executor queue and immediately returning 200 risks losing work if the process crashes after Slack was told it was received.

## 2. The 3-second rule

Design handlers with a budget smaller than Slack's limit rather than aiming right at 3 seconds. A practical operational target is completing verification, parsing, persistence, and ACK within a few hundred milliseconds under normal conditions, leaving headroom for network latency, JVM pauses, and database latency.

Work suitable for the handler:

- Verifying the Slack signature or validating the Socket Mode envelope.
- Parsing the payload and identifying the interaction type.
- Validating action ID, user, workspace, and required fields.
- Running basic permission checks that execute quickly.
- Writing interaction/inbox and outbox jobs in a short transaction.
- Returning the exact ACK or response body required by the interaction type.

Work that should be offloaded to a worker:

- Calling slow business APIs or multiple services sequentially.
- Running reports, aggregate queries, or file processing.
- Creating/updating tickets, executing workflows, or awaiting approvals.
- Sending multiple Slack messages, uploading files, or retrying on rate limits.
- Waiting on an executor that might be full or an unreachable external system.

Set timeouts for verification, database calls, and publishing. Never let the request thread wait indefinitely. Monitor ACK duration separately from worker duration so you know whether bottlenecks are in ingress or business logic.

## 3. Distinguishing interaction types and required responses

Not every interaction can be acknowledged with an empty HTTP 200. Some types require a synchronous response body so Slack can keep rendering the UI properly.

| Interaction type | Synchronous ACK/response | Long-running work |
|---|---|---|
| `block_actions` | Usually empty HTTP 200 to confirm action receipt | Persist job then process; use `response_url` or Web API to respond later |
| `shortcut` | Fast HTTP 200; if opening a modal, use `trigger_id` immediately | Persist business work after performing the required UI action |
| `view_submission` | HTTP 200; may include `response_action` like `errors`, `update`, `push`, or `clear` | Persist work; update the view later via Web API if the modal stays open |
| `view_closed` | Fast HTTP 200 | Save closed state if business rules require; do not keep request open |
| `block_suggestion` / options request | Return the options list in the response body immediately | Pre-warm data/cache beforehand; cannot merely enqueue and return an empty body |

Payload type names and structures vary across Slack components. Handlers must dispatch by `type` and validate the corresponding fields. If a request type requires a specific response body, do not substitute an empty ACK just to make it asynchronous.

## 4. `block_actions`: fast ACK, background action processing

For Block Kit buttons or selects, Slack sends a `block_actions` payload. The handler needs to verify the request, extract user/action/message context, perform basic validation, and persist the job. After committing, return an empty HTTP 200. A worker continues to claim the incident, create a ticket, or execute the long action.

Example of a "Claim" button:

```java
@PostMapping(
    path = "/slack/interactions",
    consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
)
public ResponseEntity<Void> handleBlockAction(
    @RequestBody String rawBody,
    @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
    @RequestHeader("X-Slack-Signature") String signature
) {
    if (!signatureVerifier.verify(rawBody, timestamp, signature)) {
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
    }

    SlackInteractionPayload payload = parser.parseFormPayload(rawBody);
    validateBlockAction(payload);
    interactionIngress.persist(payload);

    return ResponseEntity.ok().build();
}
```

This is an illustrative structure. `persist` must return only after the transaction commits. `parseFormPayload` must extract the `payload` field from the form body and URL-decode it properly; signature verification must run against the raw body prior to parsing. Do not call `chat.postMessage` or long business services inside the controller.

After ACKing, the worker can POST to `response_url` if the payload provides it and it is still valid, or use `chat.update` with stored `channel`/`ts` to update the original message. If only the clicker needs a private result, choose an appropriate ephemeral response. Do not assume every interaction payload includes `response_url`.

## 5. `view_submission`: ACKing and handling form errors properly

When a user submits a modal, Slack sends `view_submission`. If the form data is invalid and field-level errors must be displayed, you must return a synchronous response body with `response_action: "errors"` within the ACK deadline. Do not enqueue a validation error for a worker to send later; by then the modal may have closed or the user will not see which field needs fixing.

Example field error response:

```json
{
  "response_action": "errors",
  "errors": {
    "incident_summary": "Please enter a summary."
  }
}
```

If the data is valid but downstream work takes time, persist the job before ACKing. UI behavior must be explicitly designed:

- If the modal can close upon acceptance, ACK with the appropriate response to complete the submission and send the result later via message/notification.
- If you want to keep the user in the modal flow, you can ACK with `response_action: "update"` showing a "Processing" status view, then have the worker call `views.update` when the result is ready.
- If you want to push immediately to another modal step, use `response_action: "push"` following Slack's schema and limits.

Never keep the user's request hanging while the backend runs business logic. When a worker needs to update a modal after ACK, store `view.id`, `view.hash`, or required context from the payload and use the Slack Web API according to granted scopes. Check hash/version to avoid overwriting a view modified by a newer interaction.

## 6. `block_suggestion`: cases requiring immediate data responses

External selects or dynamic suggestion components generate `block_suggestion` requests. Slack expects an options list in the response body to display to the user. This case cannot simply return an empty ACK and let a worker respond later.

To meet the deadline:

- Prepare suggestion data in a cache or index updated in the background.
- Limit query size and the number of options returned.
- Perform fast searches over pre-synced local data.
- If the data source is slow, return a policy-compliant fallback or empty list; do not hold the request past the deadline.
- Monitor latency separately for options requests.

Do not call multiple external services sequentially during an options request. If fresh data is needed, sync it ahead of time via a background job and have the handler query only the fast cache/index. Verify the options response structure against the select element type in use.

## 7. Shortcuts and short-lived `trigger_id`

Global shortcuts or message shortcuts typically include a `trigger_id`. If the interaction needs to open a modal using `views.open`, `trigger_id` must be used very quickly and has a short lifespan of roughly 3 seconds; it is also single-use. Therefore, never put `trigger_id` alone into a queue for a worker to open a modal seconds or minutes later.

Recommended flow:

1. Verify the interaction payload.
2. Check permissions and fetch the minimum data needed for the modal.
3. Call `views.open` immediately within the 3-second budget if this is a required UI action.
4. Persist long-running work or follow-up context after the modal has opened successfully.
5. ACK the interaction on time.

If `views.open` depends on a slow query, design the initial modal to be lightweight, use cached data, or open a loading state view first. Never expect an asynchronous worker to use an expired `trigger_id`. `trigger_id` is not a long-lived credential and must not be stored as a way to resume workflows later.

## 8. Authenticating HTTP interactions before ACKing

For HTTP Interactivity, Slack sends requests with `X-Slack-Request-Timestamp` and `X-Slack-Signature`. The backend must verify the signature on the raw request body before trusting the payload or enqueueing work.

Basic steps:

1. Read the raw body unchanged.
2. Extract the signature and timestamp headers.
3. Construct the base string `v0:{timestamp}:{rawBody}`.
4. Compute HMAC-SHA256 using the Slack app's Signing Secret.
5. Compare signatures using constant-time comparison.
6. Reject overly old timestamps using a replay window, typically around 5 minutes.
7. Only when valid, parse the `payload` form field and check user/action.

Do not parse JSON and re-serialize it before computing the signature because the body bytes will change. Do not use the legacy `token` in the payload as the primary verification mechanism. Never log the Signing Secret, signatures, or sensitive raw payloads.

With Socket Mode, do not run the HTTP signature verifier on envelopes. Authenticate the connection using the App-Level Token and process messages per the protocol/SDK. In both transports, only ACK after the work has been persisted by design.

## 9. ACKing the right Socket Mode envelope

In Socket Mode, Slack delivers envelopes over WebSocket. The application must send an ACK containing the matching `envelope_id` within the required deadline. If an envelope contains an interaction payload, the handler parses the interaction type, persists the job, and ACKs the envelope. A worker handles the business logic afterward.

Minimal envelope response example:

```json
{
  "envelope_id": "envelope-123"
}
```

Never use `action_id`, `trigger_id`, or `event_id` in place of `envelope_id`. If the envelope allows a response payload per the protocol, only send a synchronous payload when the interaction type requires it; long business work still runs in a worker.

Listener structure example:

```java
public void onInteractionEnvelope(SocketEnvelope envelope) {
    SlackInteractionPayload payload = parser.parse(envelope.payload());
    interactionIngress.persist(payload);
    socketModeClient.ack(envelope.envelopeId());
}
```

`SocketEnvelope`, `SocketModeClient`, and `ack` are illustrative abstractions; exact APIs depend on the Slack Java SDK version. Never ACK before `persist` succeeds. Never run long business logic inside the WebSocket callback because blocking the callback can delay subsequent envelopes.

## 10. Persisting before ACK via inbox/outbox

To prevent losing interactions on process restarts, persist the work to a durable database or broker before returning an ACK. A controllable pattern is transactional inbox/outbox:

- Inbox stores the verified interaction and intake status.
- Outbox stores the job for the worker to execute.
- Both records are committed in the same transaction.
- The controller ACKs after the transaction completes.
- A background publisher forwards the outbox to a broker; workers process jobs.

An inbox table might include `interaction_id`, `workspace_id`, `user_id`, `action_id`, `business_key`, `received_at`, `payload_ref`, and `status`. The outbox includes `job_id`, `interaction_id`, `job_type`, `created_at`, `published_at`, and attempt metadata.

You do not need to store the full payload if workers only need specific fields. If storing raw payloads is required, encrypt them or store them in an access-controlled repository with retention policies. Never store tokens, Signing Secrets, or capability URLs inside jobs.

If publishing directly to a broker, only ACK after publisher confirmation according to the broker's durability policy. Calling an async `send()` function and immediately returning 200 does not prove the broker durably received the message.

## 11. Spring service: transaction must commit before controller ACKs

Isolate ingress persistence into a separate Spring bean so `@Transactional` applies through a proxy. The controller proceeds to return ACK only after the transactional method finishes.

```java
@Service
public class SlackInteractionIngress {
    private final InteractionRepository interactions;
    private final InteractionOutboxRepository outbox;

    public SlackInteractionIngress(
        InteractionRepository interactions,
        InteractionOutboxRepository outbox
    ) {
        this.interactions = interactions;
        this.outbox = outbox;
    }

    @Transactional
    public void persist(InteractionCommand command) {
        boolean inserted = interactions.insertIfAbsent(command);
        if (!inserted) {
            return;
        }
        outbox.append(command.interactionId(), command.jobType());
    }
}
```

`insertIfAbsent` should rely on a unique constraint or an atomic upsert. Do not simply call `existsById` followed by `save`, as two concurrent requests could both see no existing row. If the interaction was already persisted previously, you can ACK the duplicate without creating a new job.

Do not catch and swallow a commit exception just to return HTTP 200. If the database rolls back or outbox insertion fails, `persist` must propagate the error to the controller. Only ACK once the transaction commits; otherwise Slack is told it succeeded while the work may have been lost.

## 12. Branching in the controller by interaction type

The controller must separate synchronous responses from asynchronous jobs. Pseudo-code example:

```java
public ResponseEntity<?> receive(SlackInteractionPayload payload) {
    return switch (payload.type()) {
        case "block_actions" -> {
            validateAction(payload);
            ingress.persist(InteractionCommand.from(payload));
            yield ResponseEntity.ok().build();
        }
        case "view_submission" -> {
            Map<String, String> errors = validateViewFields(payload);
            if (!errors.isEmpty()) {
                yield ResponseEntity.ok(viewErrors(errors));
            }
            ingress.persist(InteractionCommand.from(payload));
            yield ResponseEntity.ok().build();
        }
        case "block_suggestion" ->
            ResponseEntity.ok(optionsService.findFast(payload));
        default -> ResponseEntity.badRequest().build();
    };
}
```

This is an illustrative structure assuming the signature was already verified prior to calling it. `viewErrors` must construct the exact schema Slack expects. If `view_submission` needs to update a waiting-state modal, the controller can return the corresponding response action instead of an empty body. `block_suggestion` must return options immediately; do not put this branch on a queue and return an empty ACK.

Never return HTTP 200 for an unsupported payload type without recording it. If Slack sends a new interaction type after an app update, log the sanitized type code and handle per policy rather than silently ignoring it.

## 13. Idempotency when Slack retries or users click multiple times

An interaction can be delivered multiple times due to network issues or users clicking a button repeatedly. Fast ACKing does not eliminate the need for idempotency.

Generate a stable processing key from business context and the action. For example, with block actions you can combine workspace/team, user, message timestamp, `action_ts`, action ID, and business key. For modal submissions, you can use view ID, callback ID, user, and an operation ID placed by the app inside `private_metadata` or form data. Do not use `trigger_id` as a long-term key.

Place a unique constraint on the interaction/operation key. When a duplicate request arrives:

- Do not re-run business side effects.
- If the previous attempt persisted successfully, return ACK on time.
- If the previous attempt is still processing, keep the single job and let the worker finish.
- If the previous result is undetermined, reconcile before re-executing.

For operations like "claim incident", update state using a transaction or compare-and-set so only one person wins the claim. Subsequent clicks can receive a response stating who claimed the incident.

## 14. Worker executes business logic and sends results after ACK

The worker pulls jobs from the outbox/broker and performs the long-running work. Break side effects into stateful steps so retrying one step does not repeat an already completed step.

Example state machine:

```text
RECEIVED
  -> VALIDATED
  -> BUSINESS_ACTION_PENDING
  -> BUSINESS_ACTION_DONE
  -> SLACK_RESPONSE_PENDING
  -> COMPLETED

Transient error -> RETRY_WAIT
Unrecoverable error -> DEAD_LETTERED
Uncertain side-effect outcome -> UNKNOWN
```

If ticket creation succeeds but sending the Slack update fails, the worker only retries the Slack send step—never creating a second ticket. If `chat.postMessage` times out after Slack may have created the message, record `UNKNOWN` and reconcile before resending. Never treat every exception as proof that the side effect did not occur.

Workers should have I/O timeouts, bounded concurrency, rate limiters, jittered backoff, and a dead-letter policy. When Slack returns HTTP 429, read `Retry-After` and schedule a retry; do not block the thread with `Thread.sleep`.

## 15. Responding to the user after ACK

Once ACKed, the application can still report the outcome via an appropriate mechanism:

| Goal | Response method |
|---|---|
| Private message to the clicker | POST `response_url` with `response_type: "ephemeral"` if payload has the URL and it is not expired |
| Message to the entire channel | `response_url` with `in_channel`, or `chat.postMessage` to a verified channel |
| Replace message/buttons with new status | `response_url` with `replace_original`, or `chat.update` using stored channel and `ts` |
| Log progress in a thread | `chat.postMessage` with `thread_ts` set to the root message timestamp |
| Update an open modal | Slack Web API such as `views.update` with a valid view reference |

`response_url` has an expiration time and a usage count limit; do not treat it as an unlimited update channel. If work might outlive the URL's lifetime, save the message reference and use the Web API with an appropriate token. Never return the URL to a browser or write it to logs.

The initial ACK and follow-up are independent operations. If ACK succeeded but the follow-up fails, do not ask Slack to resend the interaction; the worker handles follow-up retries using internal delivery state.

## 16. When durable storage or queues fail

If the job cannot be persisted, the application cannot guarantee it will be processed after ACKing. Never return a success ACK simply because the payload was placed into a local variable or an in-memory executor.

| Situation | Action |
|---|---|
| Database commit succeeded | ACK; worker processes from outbox |
| Broker publish confirm succeeded | ACK; consumer processes durable message |
| Database/broker write failed | Do not ACK success; return an appropriate error and log intake failure |
| Persist succeeded, but ACK was lost | Request may arrive again; dedup prevents creating a second job |
| Worker stopped after ACK | Job remains in durable queue/outbox and runs on recovery |
| Executor full, but outbox holds data | Job is not lost; scheduler can resubmit later |
| All storage overloaded | Reject intake per policy; never confirm an unpersisted job |

For HTTP interactions, if persistence fails before the deadline, do not pretend it was received successfully. Return an error or let the request fail per transport mechanics; do not assume Slack will always redeliver interactions the way it does Events API events. You may need to guide the user to retry and show clear status in the app UI.

With Socket Mode, do not send an envelope ACK unless durably saved. Monitor reconnects and SDK/protocol retry behavior, yet still design dedup because connection state may be uncertain after network drops.

## 17. Distinguishing interaction ACK from Events API ACK

Both interaction requests and Events API callbacks require fast responses, but their payload types, purposes, and response bodies differ. Do not share the exact same parser or response strategy across every endpoint just because both receive requests from Slack.

| Aspect | Interactivity | Events API |
|---|---|---|
| Examples | Button, select, shortcut, modal submission | Message event, reaction event, member event |
| HTTP ACK | HTTP 200 within ~3 seconds | HTTP 2xx within ~3 seconds |
| Response body | May require errors/options/response_action | Usually simple ACK; URL verification uses a dedicated challenge |
| Identifier | Action/view/message context; build appropriate idempotency key | `event_id` of the event callback |
| Follow-up | `response_url`, `chat.update`, `views.update`, or `chat.postMessage` | Worker runs business logic and Web API follow-ups |
| Signature | Slack request signature on raw body | Slack request signature on raw body |

Separate endpoints or at least separate handlers by payload type. A `block_suggestion` interaction needs an options response; an Events API `event_callback` needs to persist the event and ACK. Sharing verification/persistence infrastructure is fine, but never blindly share response logic.

## 18. Observability: measuring ACK and processing times separately

To know whether the system meets Slack's deadline, you need separate metrics for ingress and workers.

Metrics to track:

- `slack_interaction_ack_latency`: time from receiving the request to returning ACK.
- `slack_interaction_ack_deadline_miss_total`: count of requests exceeding the deadline.
- `slack_interaction_signature_failures_total`: count of invalid-signature requests.
- `slack_interaction_persist_failures_total`: database/outbox/broker failures prior to ACK.
- `slack_interaction_duplicate_total`: count of deduplicated duplicate requests.
- Queue depth and oldest job age.
- `slack_interaction_worker_duration`: business processing time after ACK.
- Retry rate, DLQ rate, and `UNKNOWN` outcome rate.
- Follow-up `response_url`/Web API success, error, and timeout rates.

Alert when p95/p99 ACK latency approaches the deadline, not only after 3 seconds is breached. Monitor queue age to spot cases where handlers ACK quickly while workers fall behind.

Logs may contain internal interaction ID, action ID, workspace key, controlled user ID, business key, queue job ID, ACK status, and error class. Never log the Signing Secret, sensitive raw payloads, `response_url`, bot token, or App-Level Token. Do not put high-cardinality fields like user IDs, message text, or interaction IDs into metric labels.

## 19. Testing ACK before long processing

Tests must prove ACK time does not depend on how long the worker takes to finish.

**Controller tests:**

- Valid signature and successful persist return the right ACK response.
- Invalid signature is rejected and creates no job.
- Controller does not invoke long-running business handlers.
- `view_submission` with field errors returns `response_action: errors` synchronously.
- `block_suggestion` returns the options body instead of an empty ACK.
- Shortcuts opening modals use `trigger_id` within the short window.

**Persistence tests:**

- Inbox and outbox are written in the same transaction.
- Commit failure does not return a success ACK.
- Unique constraints prevent duplicate requests from creating a second job.
- ACK happens only after the transaction commits.

**Worker tests:**

- Worker executes after the controller has returned ACK.
- Worker restart does not lose incomplete jobs.
- Completed side effects are not repeated when retrying a later step.
- HTTP 429 honors `Retry-After`.
- Timeouts after a message might have been sent transition to `UNKNOWN` for reconciliation.

**Socket Mode tests:**

- ACK contains the matching `envelope_id`.
- Persist occurs before ACK.
- Callback does not run long business logic.
- Persistence failure does not send a success ACK.

| Scenario | Expected result |
|---|---|
| Worker takes 30 seconds to process | Handler still ACKs right after persist |
| Database commit fails | No success ACK returned |
| ACK lost after commit | Repeated request is deduplicated |
| User clicks button twice | Only one business side effect |
| Modal has field error | Field error returned in synchronous response |
| Options request | Options list returned within deadline |
| `trigger_id` about to expire | Opens modal immediately or refuses expired trigger |
| Socket envelope persisted | ACKs matching `envelope_id` after persist |
| Worker hits 429 | Retries after `Retry-After`, ingress is not blocked |

## 20. Composite example: receiving an incident claim request

A bot posts a Block Kit message for incident `INC-2081` with an `acknowledge_incident` button. When an engineer clicks the button, Slack sends `block_actions` to the Spring endpoint. The controller reads the raw body, verifies `X-Slack-Signature` and timestamp, parses user/action/message context, and quickly verifies the action ID is supported.

The ingress service records the interaction in the inbox and creates an outbox job in the same transaction. A unique key tied to the incident and claim operation prevents repeated clicks from creating multiple jobs. Once the database commit finishes, the controller returns HTTP 200 within Slack's deadline. At this moment, the system has only confirmed receipt of the request; it has not claimed the incident is assigned.

The worker picks up the job, checks the incident state, and executes the claim via transaction/compare-and-set. If the clicker is the first to win the claim, the worker updates the incident owner and uses `chat.update` or a still-valid `response_url` to replace the message with `ACKNOWLEDGED`. If someone else claimed it first, the worker sends an appropriate reply to the clicker without overwriting the owner.

If the claim step calls an internal service taking 20 seconds, the interaction was already ACKed right after persistence. If the Slack API returns 429 when updating the message, the worker schedules a retry per `Retry-After`; the initial request is not held open. If the worker crashes after claiming but before updating the Slack message, the job preserves state so only the notification step resumes—without claiming the incident again.

If the database fails to commit, the controller does not return a success ACK. If the commit succeeds but the HTTP response is lost, the retried request is identified via the idempotency key and creates no second claim. This design guarantees Slack receives timely confirmation while long-running work remains retryable and independently recoverable.

The core rule is authenticate, persist, and ACK fast; move everything that can take time to a worker. Interaction types requiring synchronous response bodies such as field errors or dynamic options must still return the right schema within the deadline. With this clear boundary, a Java/Spring application can satisfy Slack's timing requirements while maintaining reliability, retryability, and business consistency.
