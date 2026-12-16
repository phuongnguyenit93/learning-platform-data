# Dead-Letter Queues, Quarantining Invalid Payloads, and Replay Conditions

Not every Slack notification succeeds on the first try. Some failures are transient, such as HTTP 429, network errors, or HTTP 5xx; some are configuration errors, such as a token lacking scopes or a bot not yet in a channel; and some are malformed payloads that will fail no matter how many times they are resent. Keeping all of these in the same retry loop can cause workers to spin indefinitely, clog queues, and obscure fresh alerts.

A dead-letter queue (DLQ) isolates deliveries that have exhausted their retry budget or cannot be handled automatically. A DLQ record retains enough context to investigate, fix the root cause, and decide whether to replay. In a Java/Spring Slack notification system, a DLQ must work alongside an outbox or message broker, an error classifier, a bounded retry policy, and a controlled replay workflow.

```mermaid
flowchart TD
    A[Business event] --> B[Validate and create delivery]
    B --> C[Queue / Outbox]
    C --> D[Slack sender worker]
    D --> E{Send outcome}
    E -->|Success| F[SENT and ACK]
    E -->|Transient error| G[Bounded retry]
    G -->|Budget remaining| C
    G -->|Budget exhausted| H[Dead-letter queue]
    E -->|Invalid payload or config| H
    E -->|Unknown outcome| I[UNKNOWN / reconcile]
    H --> J[Investigate and fix root cause]
    J --> K{Eligible for replay?}
    K -->|No| L[Archive / suppress]
    K -->|Yes| M[Audited replay request]
    M --> C
```

## 1. What problem does a DLQ solve?

A DLQ separates deliveries that cannot proceed through the automated pipeline from the main queue. This ensures a malformed payload or a misconfigured channel does not occupy workers indefinitely or block valid notifications from being processed.

A delivery typically moves through states such as:

| State | Meaning |
|---|---|
| `PENDING` | Durably persisted and waiting to be processed |
| `IN_FLIGHT` | Claimed by a worker and currently sending |
| `RETRY_WAIT` | Potentially transient error; next attempt scheduled |
| `SENT` | Slack confirmed operation success (`ok: true` for Web API) |
| `UNKNOWN` | Request may have reached Slack, but the application could not determine the outcome |
| `DEAD_LETTERED` | Quarantined from automatic retry flow |
| `SUPPRESSED` | Should no longer be sent due to expiration, cancellation, or lost business relevance |

`UNKNOWN` must be distinguished from `DEAD_LETTERED`. For example, a timeout after `chat.postMessage` does not prove Slack did not create the message. Sending the delivery straight to the DLQ and replaying it could create duplicate alerts. First reconcile or apply an ambiguous-outcome policy.

A DLQ is not a catch-all for every send error. Transient errors with remaining retry budget belong in `RETRY_WAIT`; already-succeeded sends must not enter the DLQ; expired events can be `SUPPRESSED`. The DLQ is reserved for deliveries needing investigation or an explicit manual decision before continuing.

## 2. Distinguishing transient, permanent, and unknown errors

Retry decisions must be based on root cause, not merely whether a request threw an exception.

| Error category | Examples | Action |
|---|---|---|
| Rate limit | HTTP 429 | Read `Retry-After`, update cooldown, and reschedule |
| Temporary server error | HTTP 5xx | Bounded retry with exponential backoff and jitter |
| Network error before request is sent | Clearly identified DNS/connect failure | Can retry within budget |
| Auth/permission | `invalid_auth`, `token_revoked`, `missing_scope` | Stop automatic retries; fix secret or OAuth scope |
| Channel permission | `not_in_channel`, `channel_not_found` | Check workspace, channel ID, and membership |
| Payload | `invalid_blocks`, `invalid_arguments`, `msg_too_long` | Quarantine to fix formatter or data |
| Recipient config error | Recipient key has no mapping or mapping is inactive | Quarantine or require registry update |
| Unknown outcome | Timeout after request may have been sent | Reconcile; do not retry blindly |

Exact error codes depend on the Slack method and response. For the Slack Web API, inspect both HTTP status and the `ok` field; HTTP 200 can still carry `ok: false`. For HTTP 429, `Retry-After` gives the earliest allowed retry time. For Incoming Webhooks, classify by HTTP status and response body according to the webhook contract.

Do not treat every `IOException` as safe to retry. If an error occurs before any bytes are sent, the request may not have reached Slack. If the connection drops after the request was sent and before receiving the response, the outcome may be unknown. Adapters should surface enough context to differentiate these cases when the transport allows it.

## 3. Deciding when a delivery enters the DLQ

A delivery may be quarantined immediately or after a number of attempts:

- **Quarantine immediately:** unserializable payload, missing required field, invalid recipient key, revoked token, missing scope, unauthorized channel, or content violating policy.
- **Retry first, then DLQ:** 5xx errors, transient network errors, or downstream dependency faults once attempts or total retry duration are exhausted.
- **Reconcile before deciding:** timeouts or dropped connections after Slack may have received the request.
- **Suppress:** event has expired or no longer needs notification per business rules.

Example cap policy:

| Condition | Policy example | Result |
|---|---|---|
| Retry count | Up to 5 retries after initial attempt | Exhausted budget goes to DLQ |
| Total retry duration | At most 30 minutes | Expired duration goes to DLQ or suppress by event type |
| 429 | Follow `Retry-After`, bounded by delivery age | Retry after Slack's allowed time |
| Invalid payload | Do not retry payload as-is | Immediate DLQ for fixing |
| Auth/scope | Stop retries until configuration is fixed | DLQ or blocked state with operational alert |

Numbers are examples and must be configured per criticality and useful lifetime of each notification type. An incident alert may warrant a longer lifetime than a deployment status update; do not apply a single global TTL without evaluating business context.

## 4. Quarantining invalid payloads before calling Slack

Many errors can be caught before building the HTTP request. Validating at the producer or prior to worker dispatch reduces load on Slack and avoids retrying payloads guaranteed to be rejected.

Checks to run:

- Event has full business identifiers and `eventId`.
- `recipientKey` exists in the allowlist and is active.
- Workspace key and channel ID belong to the same workspace configuration.
- Payload serializes to valid JSON.
- Block Kit uses valid block types, valid placements, and stays within limits.
- Text stays within per-field limits; Unicode strings are not truncated mid-codepoint.
- URLs are built from allowed domains/routes.
- Mentions use verified IDs; no unintended broad pings.
- Content contains no tokens, webhook URLs, credentials, or disallowed sensitive data.

If validation fails, save the delivery with an error code such as `PAYLOAD_SCHEMA_INVALID`, `RECIPIENT_NOT_CONFIGURED`, or `CONTENT_POLICY_REJECTED`. Do not send a request to Slack. Record the formatter/schema version so developers know which version generated the payload.

Do not write raw payloads containing sensitive data into logs merely for diagnostics. You can store encrypted payloads or a reference to an access-controlled store, accompanied by a hash to verify payload integrity.

## 5. Designing the DLQ record

The DLQ must retain enough information for operators to answer: which delivery failed, who it was for, which event generated it, how many times it was tried, what the final error was, and where it can be replayed.

A record can include:

| Field | Purpose |
|---|---|
| `dead_letter_id` | Unique ID of the DLQ record |
| `delivery_id` | Original delivery ID |
| `event_id` | Business event key |
| `workspace_key` | Target workspace |
| `recipient_key` | Logical recipient |
| `channel_id` | Resolved channel at send time, if available |
| `transport` / `method` | Incoming Webhook or Slack method called |
| `payload_ref` | Reference to encrypted or securely stored payload |
| `payload_hash` | Hash to verify payload |
| `schema_version` | Payload structure version |
| `formatter_version` | Code/template version that generated content |
| `attempt_count` | Number of attempts executed |
| `first_attempt_at` / `last_attempt_at` | Send attempt timestamps |
| `last_error_class` / `last_error_code` | Final error category and code |
| `http_status` | HTTP status if present |
| `slack_request_id` | Request ID from Slack if available |
| `created_at` / `dead_lettered_at` | Creation and quarantine timestamps |
| `replay_count` | Number of replays executed |
| `resolution_status` | Investigation and resolution status |

Do not store bot tokens, `Authorization` headers, webhook URLs, or temporary upload URLs in the DLQ. Secrets must be fetched fresh from the secret manager when a worker executes a replay. If payloads are stored, apply encryption at rest, read access controls, access auditing, and retention aligned with the data inside the notification.

## 6. Storing DLQs in a database or message broker

A DLQ can be implemented as a dedicated database table, a specialized broker queue, or broker-native dead-letter routing. The choice depends on your existing architecture; what matters is that records are not lost on process restart and state transitions remain consistent.

| Storage option | Advantages | Controls needed |
|---|---|---|
| DLQ table in database | Easy to query, filter, audit, and build ops UIs | Storage growth, retention, transactions, and access control |
| Broker dead-letter topic/queue | Isolates processing flow and leverages broker features | Original headers, schemas, retry topics, retention, and replay tooling |
| Outbox + DLQ table/topic combined | Strong control over business state and message transitions | Must ensure publish/move does not create data gaps |

When using a database, deliveries and DLQ state can live in the same database so transitions happen transactionally. When using a broker, verify the ACK/reject semantics and dead-letter exchange/topic behavior of that broker. Do not assume all brokers behave identically or automatically preserve all headers.

A common mistake is ACKing the original message before persisting the DLQ record. If the process stops between the two steps, the message disappears from the queue without a quarantine record. With a database, update the delivery and insert the DLQ record in the same transaction. With a broker, use transactions/outbox or a publish-confirm-ack workflow so no record is lost when moving queues.

## 7. Distinguishing a retry queue from a dead-letter queue

A retry queue holds work that will be retried automatically at a future time. A DLQ holds work that has been quarantined and requires investigation or an explicit decision before replaying.

| Property | Retry queue | DLQ |
|---|---|---|
| Purpose | Retry potentially self-healing failures | Quarantine errors needing intervention or out of budget |
| Processing schedule | By `nextAttemptAt`/backoff | No continuous automatic sending |
| Exit condition | Retry succeeds, retries exhausted, or moved to DLQ | Explicit decision to replay, suppress, or archive |
| Owner | Automated worker | Operations team or approved replay workflow |
| Retained info | Attempts, retry timestamp, error | Full delivery history, errors, audit, and resolution decision |

Do not use a DLQ as an infinite retry queue. If workers keep pulling from the DLQ and resending on a schedule, poison messages will loop and keep generating load. Replaying must be an explicit, conditional, and audited action.

## 8. Classifying errors in Java

Errors from the Slack adapter should be normalized before deciding between retry and DLQ. Do not let each worker compare exception strings differently.

Example enums and results:

```java
public enum DeliveryFailureKind {
    RATE_LIMITED,
    TRANSIENT,
    PERMANENT_AUTH,
    PERMANENT_PERMISSION,
    INVALID_PAYLOAD,
    INVALID_RECIPIENT,
    UNKNOWN_OUTCOME
}

public record DeliveryFailure(
    DeliveryFailureKind kind,
    String code,
    Integer httpStatus,
    Long retryAfterSeconds,
    String requestId,
    String safeMessage
) {}
```

`safeMessage` contains only sanitized information—never tokens, webhook URLs, or raw sensitive payloads. For the Web API, the adapter checks `ok` and `error`; for HTTP 429, it extracts `Retry-After` from response headers; for network errors, it classifies by request phase when the HTTP client provides that detail.

Decision policy can be modeled separately:

```java
public enum DeliveryAction {
    MARK_SENT,
    RETRY_AT,
    MOVE_TO_DLQ,
    MARK_UNKNOWN,
    SUPPRESS
}

public record DeliveryDecision(
    DeliveryAction action,
    java.time.Instant nextAttemptAt,
    String reasonCode
) {}
```

Example rule logic:

```java
public DeliveryDecision decide(
    DeliveryFailure failure,
    int attempt,
    java.time.Instant now
) {
    return switch (failure.kind()) {
        case RATE_LIMITED -> {
            Long retryAfter = failure.retryAfterSeconds();
            if (retryAfter == null || retryAfter < 0) {
                throw new IllegalStateException("HTTP 429 missing valid Retry-After");
            }
            yield new DeliveryDecision(
                DeliveryAction.RETRY_AT,
                now.plusSeconds(retryAfter),
                "SLACK_RATE_LIMIT"
            );
        }
        case TRANSIENT -> attempt < 5
            ? new DeliveryDecision(
                DeliveryAction.RETRY_AT,
                now.plusSeconds(backoffSeconds(attempt)),
                "TRANSIENT_RETRY"
            )
            : new DeliveryDecision(DeliveryAction.MOVE_TO_DLQ, null, "RETRY_EXHAUSTED");
        case PERMANENT_AUTH, PERMANENT_PERMISSION, INVALID_PAYLOAD, INVALID_RECIPIENT ->
            new DeliveryDecision(DeliveryAction.MOVE_TO_DLQ, null, failure.code());
        case UNKNOWN_OUTCOME ->
            new DeliveryDecision(DeliveryAction.MARK_UNKNOWN, null, "OUTCOME_UNCERTAIN");
    };
}

private long backoffSeconds(int attempt) {
    return Math.min(300, 1L << Math.min(attempt, 8));
}
```

This is a simple classification example omitting jitter and delivery age limits. For HTTP 429, the adapter must read `Retry-After`; if the header is missing or invalid, log an adapter error and apply a clearly defined fallback policy rather than silently guessing a wait time. Backoff for transient errors should include jitter. For `UNKNOWN_OUTCOME`, do not use standard retries until evaluating whether Slack may already have created the message.

## 9. Persisting delivery state per recipient

One event may go to multiple channels or workspaces. If all targets are combined into a single delivery, one failing channel can cause the system to resend to channels that already succeeded.

Create a separate delivery per recipient:

| event_id | delivery_id | recipient | status |
|---|---|---|---|
| `evt-901` | `del-901-a` | `payments-on-call` | `SENT` |
| `evt-901` | `del-901-b` | `support-on-call` | `DEAD_LETTERED` |
| `evt-901` | `del-901-c` | `engineering-digest` | `RETRY_WAIT` |

When replaying `del-901-b`, only that target is resent. `del-901-a` is not resent because it already succeeded. Unique delivery IDs enable per-target auditing; `event_id` links deliveries from the same business source.

If the recipient mapping changed after the failed attempt, explicitly decide whether replay uses the old channel ID or resolves the recipient key to the new channel. This is a routing decision affecting recipients. Do not automatically switch to a new channel simply because the current mapping changed; record the old target and require confirmation if changing targets could leak information or shift ownership.

## 10. Quarantining invalid payloads and version management

Payloads can become invalid after changes to formatters, Block Kit schemas, or source data. The DLQ should retain the versions that produced the payload so developers can reproduce the failure.

Metadata to persist:

- `schemaVersion`: event/payload structure.
- `formatterVersion`: formatter or template version.
- `payloadHash`: hash of serialized content.
- `createdAt`: when the payload was created.
- `validationErrors`: list of sanitized validation error codes.
- `sourceEventRef`: reference to the original event if a new payload needs to be built.

There are two ways to handle payload fixes:

1. **Replay original payload:** reuse the saved snapshot. Appropriate only when the payload was already valid and the prior failure was in infrastructure or permissions that have since been fixed.
2. **Rebuild from original event:** run the new formatter version to produce a fixed payload. Record the new version, new hash, and link to the original delivery.

Do not silently overwrite the original payload in the DLQ. Keep the initial snapshot for auditing and comparison. When rebuilding, create a new replay record referencing the original delivery, recording reason, actor, and formatter version. Validate the new content before sending, especially if the event is old or recipient mappings changed.

## 11. Preconditions required before replaying

Replaying is not simply clicking a "resend" button. Before replaying, verify:

1. **Root cause resolved:** valid token, right scopes, bot has channel access, or formatter fixed.
2. **Valid payload:** JSON/Block Kit passes validation, matches schema version, and contains no secrets.
3. **Event still relevant:** ticket/incident is still open or notification still has value; if expired, suppress it.
4. **Recipient still accurate:** workspace and channel verified; if target changed, explicit approval exists.
5. **No prior successful delivery:** check status and ambiguous outcomes to reduce duplicate risk.
6. **Available send budget:** replay still passes through rate limiters, queues, and concurrency policies like new deliveries.
7. **Audit trail:** record requester, approver if needed, timestamp, reason, and replay ID.
8. **Bounded scope:** replay in small batches with ability to pause, never creating automatic DLQ loops.

Do not replay a payload merely because a code fix was deployed. Determine whether the old delivery is still accurate from a business perspective. A "deployment in progress" alert replayed many minutes after the deployment already finished creates confusion.

## 12. Idempotency and duplicate send risk

Slack `chat.postMessage` should not be assumed idempotent merely because the application puts `eventId` in content or metadata. If Slack created the message and the response was lost, a retry can create a second message. Database idempotency keys prevent creating duplicate internal deliveries for the same event/recipient, but do not guarantee Slack creates only one message.

Measures to reduce duplicates:

- Create a unique key on `(event_id, workspace_key, recipient_key, notification_type)` per business rules.
- Use `IN_FLIGHT` state with leases to avoid two workers sending one delivery simultaneously.
- Save response `channel` and `ts` immediately upon confirmation of success.
- On post-send timeout, transition to `UNKNOWN` and reconcile before replaying.
- Where business rules allow, use a single root message and `chat.update` for status updates instead of sending multiple new messages.
- Keep a separate `replay_id` to distinguish replays from the original delivery.

If message existence cannot be verified, operators must decide whether to accept duplicate risk or skip the replay. The decision should weigh alert criticality and the consequences of missing a message versus duplicating it.

## 13. Designing a replay service in Spring

The replay service should create a new audited replay request rather than letting users edit a DLQ record directly and erase history. Example models:

```java
public record ReplayRequest(
    String deadLetterId,
    String requestedBy,
    String reason,
    boolean rebuildPayload,
    String approvedRecipientKey
) {}

public record ReplayRecord(
    String replayId,
    String originalDeliveryId,
    String newDeliveryId,
    String requestedBy,
    String reason,
    java.time.Instant requestedAt,
    String status
) {}
```

The service must verify requester permissions, DLQ status, replay preconditions, and approved recipient. It then creates a new delivery or replay attempt linked to the original delivery, saves an audit record, and publishes to the queue via the outbox.

Example service flow:

```java
@Service
public class SlackDeadLetterReplayService {
    private final DeadLetterRepository deadLetters;
    private final DeliveryRepository deliveries;
    private final ReplayAuditRepository audits;
    private final PayloadValidator validator;
    private final OutboxPublisher outbox;

    public ReplayRecord replay(ReplayRequest request) {
        DeadLetterRecord dead = deadLetters.findRequired(request.deadLetterId());
        validateReplayPermission(request.requestedBy(), dead);
        validateStillRelevant(dead);

        SlackDelivery delivery = rebuildOrCopy(request, dead);
        validator.validate(delivery);
        validateRecipient(request, dead, delivery);

        ReplayRecord replay = audits.create(request, dead, delivery);
        deliveries.savePendingReplay(delivery, replay.replayId());
        outbox.publishDelivery(delivery.deliveryId());
        return replay;
    }

    private void validateReplayPermission(String actor, DeadLetterRecord dead) {
        // Check operational role/permissions and workspace scope.
    }

    private void validateStillRelevant(DeadLetterRecord dead) {
        // Check TTL, incident/ticket status, and suppression policy.
    }

    private SlackDelivery rebuildOrCopy(ReplayRequest request, DeadLetterRecord dead) {
        // Copy snapshot or rebuild from original event; do not mutate old snapshot.
        return null;
    }

    private void validateRecipient(
        ReplayRequest request,
        DeadLetterRecord dead,
        SlackDelivery delivery
    ) {
        // Verify old destination or approved new destination.
    }
}
```

Internal methods in the example are placeholders illustrating control steps. Never hold a database transaction open while calling Slack. Creating the replay audit, new delivery, and outbox event should run in a short transaction; workers send after the transaction commits.

## 14. Replays must go through the same sending pipeline

Do not fire a separate direct HTTP call from the DLQ UI. Replayed deliveries should re-enter the standard pipeline so they still pass through:

- Recipient allowlist and workspace mapping.
- Payload/schema validation and content policy checks.
- Distributed rate limiter per workspace/method/channel.
- Queue and concurrency limits.
- Timeouts, retries, error classification, and subsequent DLQ handling.
- Saving `channel`, `ts`, permalink, or required metadata.
- Metrics and auditing.

If replays bypass the rate limiter, a large replay batch can cause a burst and trigger HTTP 429s from Slack. If replays skip validation, invalid payloads return immediately to the DLQ. If replays skip recipient checks, data may be sent to a channel that is no longer appropriate.

Replays must also bound batch sizes and rates. For example, an operator selects 20 deliveries in the same error group, the system shows a preview, and upon confirmation creates replay requests queued at normal pace. Never provide an unbounded "replay all" button for large DLQs.

## 15. DLQ retention, archiving, and access control

A DLQ can contain payloads, customer IDs, internal links, and error details. It must be protected at the same level as the original notification data.

- Grant payload read access only to operations/engineering groups needing to investigate.
- Separate permission to view metadata from permission to view full content.
- Encrypt sensitive payloads and never store secrets in records.
- Set retention per data type and organizational policy.
- Archive or delete expired records on an audited schedule.
- Log all payload views, replays, suppressions, exports, or deletes if required by internal controls.
- Do not retain DLQs indefinitely without a capacity plan.

When retention expires, minimal metadata may be retained for audit per policy while sensitive payloads are deleted. Do not delete records actively under investigation or with pending replays. Before deleting, verify state and links to tickets/incidents.

## 16. DLQ monitoring and alerting

A DLQ must be observed as part of delivery reliability, not treated merely as an error bin.

Useful metrics:

- New deliveries entering the DLQ by error class and method.
- Current DLQ size and age of the oldest record.
- Ratio of DLQ deliveries to total deliveries.
- Average retry count and retry success rate.
- Count of unreconciled `UNKNOWN` deliveries.
- Count of requested, succeeded, failed, and rejected replays.
- Deliveries suppressed due to expiration.
- Retry backlog and latency from event creation to send.

Alerts should reflect impact. One malformed payload in a test environment does not need paging; multiple production alerts entering the DLQ due to `invalid_auth` or `missing_scope` should notify the integration owners immediately. Use low-cardinality labels like workspace tier, method, and error class; do not use event ID, channel ID, or raw message as metric labels.

Structured logs should include `deliveryId`, `eventId`, `deadLetterId`, `errorCode`, `attemptCount`, `workspaceKey`, `recipientKey`, and `replayId` when present. Never log bot tokens, webhook URLs, raw Authorization headers, or unfiltered payloads.

## 17. Testing retries, DLQs, and replays

Tests must prove that errors of each category route to the right path and that replays never bypass controls.

**Error classification tests:** simulate 429, 5xx, `missing_scope`, `not_in_channel`, `invalid_blocks`, pre-send timeout, and post-send timeout. Verify each gets the right action.

**Bounded retry tests:** verify attempt counts and delivery age never exceed policy; exhausting budget creates a DLQ record exactly once.

**Payload quarantine tests:** schema-invalid payloads do not call Slack; the DLQ record preserves schema version, formatter version, payload hash, and validation errors.

**Atomic state transition tests:** simulate crashes when moving from queue to DLQ. Confirm no delivery is lost and no duplicate DLQ records are created for the same quarantine event.

**`UNKNOWN` tests:** simulate timeouts after a request may have been sent; verify the system does not auto-replay it like a routine network error.

**Replay tests:** unauthorized users are rejected; payloads must validate; recipients must be verified; replays are audited and pass through standard limiters/queues.

**Fan-out tests:** when one event sends to multiple recipients, one delivery moving to the DLQ does not resend deliveries already marked `SENT`.

**Retention tests:** expired records are archived/deleted per policy; records actively being replayed or investigated are not deleted inadvertently.

| Scenario | Expected result |
|---|---|
| HTTP 429 with `Retry-After` | Retry scheduled after Slack's requested timestamp |
| HTTP 5xx exhausting retries | Delivery moved to DLQ |
| `missing_scope` | Automatic retries stop and delivery is quarantined |
| Invalid Block Kit payload | Slack is not called; validation errors saved in DLQ |
| Timeout after request may have been sent | `UNKNOWN` state, awaiting reconciliation |
| One recipient fails in fan-out | Only that delivery is quarantined |
| Replay with unverified channel mapping | Replay rejected |
| Replay rebuilt payload | New formatter version/hash saved and linked to original delivery |
| Large batch replay | Constrained by batch/concurrency/rate policy |
| Worker crashes while moving to DLQ | No lost record, no uncontrolled duplicate record |

## 18. End-to-end example: alert payload rejected by Slack

Suppose the application receives `PaymentFailed` and builds Block Kit, but the formatter puts more elements into `section.fields` than allowed. The pre-send validator detects the error and assigns `PAYLOAD_SCHEMA_INVALID`; the delivery is saved to the DLQ without calling Slack. The record retains `eventId`, recipient key, schema version, formatter version, payload hash, and validation errors.

Engineering fixes the formatter to display only key fields and move remaining details to a detail page link. They rebuild a new payload from the original event, run validation, and verify recipient `payments-on-call` is still valid. An authorized operator requests a replay with a reason and change ticket ID. The system creates a new replay ID, persists an audit record and new delivery, and publishes via the outbox.

The worker picks up the replay delivery, checks the workspace/channel rate limiter, calls `chat.postMessage`, and receives `ok: true`, `channel`, and `ts`. The new delivery transitions to `SENT`; the original DLQ record retains error history and is marked resolved. If Slack returns `invalid_blocks` again, the new delivery is quarantined with the new error; the system never enters an automatic replay loop.

In another case, `chat.postMessage` times out after the request may have reached Slack. The delivery moves to `UNKNOWN`, not immediately replayed. Operations reconciles using available data or decides based on duplicate-risk tolerance policy. This keeps clear boundaries between "definitely not sent", "successfully sent", and "unknown whether Slack created the message."

A DLQ is effective only when paired with bounded retries, durable delivery state, error classification, and audited replays. With this design, a Java/Spring system can isolate poison payloads, keep the main queue flowing, recover after fixing root causes, and limit duplicates or stale alerts.
