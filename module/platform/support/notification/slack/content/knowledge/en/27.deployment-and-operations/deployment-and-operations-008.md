# Handling Bad Payloads, Replay Conditions, and Operational Audit History

In a Slack notification system, not every failure can be solved by resending the request. Malformed payloads keep failing no matter how many retries run; expired events generate misleading alerts if replayed; and timeouts after Slack created a message produce duplicates if workers blindly resend. Operations teams also need visibility into who inspected a bad payload, who approved a replay, what data changed, and what the final outcome was.

For SUPPORT_NOTIFICATION_SLACK, design a workflow that classifies failures, quarantines invalid payloads, permits replays only under safe conditions, and records auditable operational history. This guide covers the payload pipeline, dead-letter queues, replay gates, operator permissions, audit history, and Java/Spring + PostgreSQL implementation patterns.

## 1. Classifying Bad Payloads Before Deciding Action

A Slack delivery error can originate at several layers. Separate data errors, configuration errors, transient errors, and uncertain outcomes because each requires a distinct response.

| Error Class | Examples | Handling Strategy |
|---|---|---|
| Invalid payload | Broken JSON, missing service or severity, wrong field type, message over size limit | Quarantine or dead-letter; fix data source, then revalidate |
| Schema-incompatible payload | Event uses a schema version unsupported by consumer | Preserve payload, record schema version, route to compatibility handler; never guess fields |
| Business error | Incident already closed, nonexistent route, invalid recipient | Reject or require data update; replay only after conditions change |
| Auth/permission error | Bot token revoked, missing scope, bot lacks channel access | Halt automatic retries; fix credentials or channel membership |
| Rate limit | Slack returns HTTP 429 and Retry-After | Schedule retry after the timestamp Slack specifies |
| Transient service error | HTTP 5xx, temporary DNS failure, retryable connection error | Backoff with jitter and bounded attempt limit |
| Unknown outcome | Request may have reached Slack but response was lost | Mark UNKNOWN and reconcile before replaying |
| Duplicate or stale event | Event ID already processed, timestamp outside freshness window | Deduplicate or mark stale; do not replay as a fresh alert |

Do not lump all failures into a generic FAILED status. With a single catch-all error code, operators cannot tell whether to fix a payload, grant a scope, wait out a rate limit, or reconcile a message that may already be posted.

## 2. Payload Ingestion and Validation Pipeline

Order validation steps so bad payloads never penetrate deep into the system:

1. Check size limits, content type, and encoding.
2. For HTTP requests from Slack, verify the request signature against raw bytes before parsing.
3. Parse JSON or form payloads; reject syntax errors.
4. Validate schema version, required fields, data types, and length bounds.
5. Normalize enum fields such as severity, event type, and environment.
6. Verify workspace/installation, service ownership, and routing configuration.
7. Check event ID, freshness, and idempotency.
8. Persist the event into a durable inbox with initial processing state.
9. Only after commit should you acknowledge the sender or enqueue worker tasks.

Example DTO using Bean Validation:

~~~java
public record NotificationEvent(
    @NotBlank @Size(max = 160)
    String eventId,
    @NotBlank @Size(max = 100)
    String service,
    @NotBlank @Pattern(regexp = "dev|staging|prod")
    String environment,
    @NotBlank @Size(max = 120)
    String eventType,
    @NotNull
    Severity severity,
    @NotBlank @Size(max = 3000)
    String summary,
    @Size(max = 12000)
    String details,
    @NotNull
    Integer schemaVersion
) {}
~~~

This DTO represents an internal application event. Slack Events API payloads follow their own envelope structure; never deserialize arbitrary Slack envelopes directly into this business DTO. Use an adapter to convert Slack payloads or upstream events into normalized notification events.

Bean Validation only checks structure and field bounds. Business rules—such as whether the service exists, whether the severity is allowed for that event type, whether the channel belongs to the workspace, and whether the event is fresh—must be enforced at the business validation layer.

## 3. Never Retry Structurally Invalid Payloads

Retries only help when the cause can resolve on its own. Unclosed JSON braces, out-of-enum severities, or invalid channel IDs will not fix themselves a few seconds later.

Handling rules:

- Parse/schema failures: transition to INVALID or DEAD_LETTER, preserving payload and validation codes.
- Missing route or recipient: transition to NEEDS_CONFIGURATION; reprocess only after mappings are fixed.
- Token/scope errors: transition to AUTH_BLOCKED and require credential/permission fixes.
- HTTP 429: RETRY_WAIT per Retry-After.
- HTTP 5xx: bounded retries via exponential backoff and jitter.
- Timeout after the request may have been sent: UNKNOWN; never treat as automatically safe to retry.
- Duplicate event: return duplicate/no-op outcome per idempotency policy.

Do not group all 4xx errors together when the API provides specific error codes. Token errors and channel errors need different actions. Likewise, HTTP 2xx alone does not prove Web API success if the JSON body has `ok=false`.

## 4. Dead-Letter Queue and Quarantine

A dead-letter queue (DLQ) holds events that cannot proceed through normal retries. Quarantine isolates payloads needing security or data review. Both can share a storage table provided they carry distinct reason codes and clear access controls.

Route a payload to the DLQ when:

- It exhausts its retry budget for transient errors.
- Its schema is unsupported or validation fails.
- Configuration errors cannot auto-recover.
- Delivery outcome is unknown and needs operator reconciliation.
- The event is stale or passed its business expiration.

Avoid storing sensitive payloads in plaintext unnecessarily. Store an encrypted raw payload, a redacted copy, a raw body hash, and allowlisted fields sufficient for investigation. When original payloads must be retained, encrypt at rest, restrict read access, and enforce retention limits.

Example DLQ table:

~~~sql
CREATE TABLE notification_dead_letter (
    id UUID PRIMARY KEY,
    event_id VARCHAR(160),
    workspace_id VARCHAR(80),
    service_name VARCHAR(100),
    payload_schema_version INTEGER,
    payload_hash VARCHAR(128) NOT NULL,
    payload_ciphertext BYTEA,
    sanitized_payload JSONB,
    failure_category VARCHAR(40) NOT NULL,
    failure_code VARCHAR(120) NOT NULL,
    failure_detail TEXT,
    first_failed_at TIMESTAMPTZ NOT NULL,
    last_failed_at TIMESTAMPTZ NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(32) NOT NULL DEFAULT 'OPEN',
    next_review_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_notification_dlq_open
    ON notification_dead_letter (status, last_failed_at);
~~~

`payload_hash` allows comparing records without reading raw payloads. `sanitized_payload` contains only allowlisted fields, stripping tokens, secret URLs, personal data, and unnecessary text. Never store Authorization headers, bot tokens, app tokens, signing secrets, or Incoming Webhook URLs.

The DLQ is not a scratchpad where operators freely edit JSON and click send. Every edit must create a new payload version/hash and record who edited it, why, and which fields changed.

## 5. Processing and Replay State Machine

A clear state machine aligns workers and operators on the meaning of every record:

~~~text
RECEIVED -> VALIDATING -> READY -> SENDING -> SENT
                 |          |        |        |
                 v          v        v        v
             INVALID     RETRY_WAIT UNKNOWN  FAILED
                 |                   |
                 v                   v
             DEAD_LETTER        RECONCILING
                                     |
                         +-----------+-----------+
                         v           v           v
                       SENT      RETRY_WAIT  MANUAL_REVIEW

DEAD_LETTER -> REPLAY_REQUESTED -> VALIDATING -> READY
~~~

| State | Meaning |
|---|---|
| RECEIVED | Event received and persisted |
| VALIDATING | Schema and business validation in progress |
| READY | Valid payload ready for delivery |
| SENDING | Claimed by worker and calling Slack |
| SENT | Slack confirmed success and result persisted |
| RETRY_WAIT | Eligible to retry at scheduled timestamp |
| INVALID | Payload or business preconditions invalid |
| DEAD_LETTER | Isolated for operator review |
| UNKNOWN | Request may have created a message, response unreceived |
| RECONCILING | Gathering evidence to determine outcome |
| MANUAL_REVIEW | Requires operator decision |
| REPLAY_REQUESTED | Operator requested replay; awaiting validation and worker |

Never transition UNKNOWN straight to READY just because a worker lease expired. Lease expiry only shows the prior worker lost ownership; it does not prove Slack did not post the message.

## 6. Safety Gates Before Replaying

Replaying recreates a processing attempt from a stored event. Before allowing it, verify at minimum:

- **Root cause resolved:** payload fixed, route configured, tokens/scopes restored, or dependency back up.
- **Valid schema:** current payload passes the exact validator applied to fresh events.
- **Valid workspace and recipient:** installation, channel, service owner, and routing policy remain valid.
- **Event still valuable:** event has not expired, incident is still open, or notification remains relevant.
- **No prior side effects:** delivery status and reconciliation checked; UNKNOWN outcomes obey dedicated policy.
- **Idempotency preserved:** the same event never creates two unintended business side effects.
- **Rate limits respected:** target buckets are clear of cooldowns and jobs remain within deadlines.
- **Authorized operator:** requester holds permission to replay that event category.
- **Reason and audit recorded:** persist reason, actor, payload hash, before/after state, and replay ID.

A schema-valid event can still be unsafe to replay. For example, a database-disconnected alert from 30 minutes ago misleads users if the database already recovered. Conversely, a payment-failure report may remain actionable well past a short delay. Freshness must follow business semantics and severity rather than a single blanket TTL.

## 7. Replay After Definite Failure vs. Replay After UNKNOWN

This distinction is critical:

| Previous Attempt Situation | Evidence | Replay Condition |
|---|---|---|
| Validation failed before sending to Slack | Zero outbound attempts created | Fix payload or config, revalidate, then replay |
| HTTP 429 | Slack explicitly returned rate limit | Wait past Retry-After; retry on the same notification job |
| HTTP 5xx with response | Slack returned server error | Retry per backoff and budget |
| Connection error before sending request, with transport evidence | Request never reached server | Safe to retry |
| Timeout/connection reset after sending body | Unsure if Slack created message | Reconcile first; if undetermined, manual review or approved at-least-once policy |
| Slack returned ok=true but DB failed to save SENT | Slack confirmed, local commit failed | Reconcile from response/attempt log; do not immediately post a new message |
| Event already SENT | Channel and ts or success confirmation stored | Never replay as a new message; only emit an intentional follow-up action |

Never treat "message not found via search" as absolute proof Slack never received the request. Read permissions, eventual consistency, search windows, and rendered text differences can make reconciliation incomplete.

## 8. Idempotency During Replay

Keep the original event ID intact across all retries. Each processing turn can receive its own attempt ID, but never mint a new event ID merely to bypass unique constraints.

Separate three identifiers:

- **source_event_id:** identifier of the original event from the source system.
- **notification_id:** identifier of the notification intent within the Slack integration.
- **attempt_id/replay_id:** identifier of a single send attempt or an operator replay request.

A unique constraint on source_event_id or notification_id prevents spawning duplicate delivery intents on event redelivery. attempt_id tracks attempt history. replay_id links operational intervention back to the original event.

Example:

~~~sql
CREATE TABLE notification_delivery (
    id UUID PRIMARY KEY,
    source_event_id VARCHAR(160) NOT NULL,
    notification_key VARCHAR(200) NOT NULL UNIQUE,
    workspace_id VARCHAR(80) NOT NULL,
    channel_id VARCHAR(80) NOT NULL,
    status VARCHAR(32) NOT NULL,
    expires_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE notification_replay_request (
    id UUID PRIMARY KEY,
    delivery_id UUID NOT NULL REFERENCES notification_delivery(id),
    replay_number INTEGER NOT NULL,
    operator_request_key VARCHAR(160) NOT NULL UNIQUE,
    requested_by VARCHAR(120) NOT NULL,
    reason TEXT NOT NULL,
    source_payload_hash VARCHAR(128) NOT NULL,
    corrected_payload_hash VARCHAR(128),
    status VARCHAR(32) NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    completed_at TIMESTAMPTZ,
    UNIQUE (delivery_id, replay_number)
);
~~~

If an event caused no prior side effect and merely failed validation, create a new replay request linked to the original delivery/event. If the event is already SENT, replay must not automatically create a new notification. If business logic genuinely requires emitting a new update, create a separate notification with its own reason and correlation link to the original event—that is a distinct business action, not a technical retry.

## 9. Correcting Bad Payloads While Preserving Original Evidence

Never overwrite the original payload in place. The correction workflow should:

1. Read the redacted payload or decrypt per operator permissions.
2. Record the original payload hash.
3. Produce a new corrected payload or reproducible transformation version.
4. Run schema and business validators on the new payload.
5. Persist the corrected payload hash and schema version.
6. Record the actor, reason, and modified fields.
7. Only allow creating a replay request after validation passes.

Example transformations include normalizing legacy severity aliases to internal enums or mapping service aliases to canonical service names. Never let operators arbitrarily alter content—such as swapping channels, downgrading severity, or erasing error details—outside governed rules.

Never let an operator edit a Slack-signed payload and assume the signature remains valid. Request signatures verify only the raw payload from Slack. Once converted into an internal event, every transformation needs its own provenance, version, and audit record.

## 10. Operational APIs for Inspecting and Replaying DLQ Items

Never expose replay endpoints publicly to general users. Build dedicated administrative APIs with authentication, role authorization, and auditing:

~~~text
GET  /ops/notifications/dead-letters/{id}
POST /ops/notifications/dead-letters/{id}/validate
POST /ops/notifications/dead-letters/{id}/replay
POST /ops/notifications/dead-letters/{id}/suppress
GET  /ops/notifications/{id}/history
~~~

Recommended behavior:

- GET detail returns only the redacted payload and necessary metadata.
- validate executes schema, route, freshness, permission, and delivery-state checks without calling Slack.
- replay requires a reason, an operator idempotency key, and optionally secondary approval depending on severity.
- suppress marks an event as no longer needing processing and must record a reason.
- history reads only the audit log for the notification ID or DLQ ID.

Replay endpoints must never accept an arbitrary Slack channel ID to send to. They accept only an internal DLQ/delivery ID; the backend loads the record, verifies permissions, and resolves the route from current policy. If an operator wants to change routes, that must go through a separately audited configuration change.

## 11. Conditional Replay Service in Java/Spring

Example service separating validation and enqueueing from calling Slack:

~~~java
@Service
public class NotificationReplayService {
    private final DeadLetterRepository deadLetters;
    private final NotificationValidator validator;
    private final ReplayRepository replays;
    private final NotificationOutbox outbox;
    private final OperatorAuthorization authorization;
    private final AuditWriter audit;

    @Transactional
    public ReplayResult requestReplay(
        UUID deadLetterId,
        Operator actor,
        String reason,
        String operatorRequestKey
    ) {
        authorization.requireCanReplay(actor);
        if (reason == null || reason.isBlank()) {
            throw new IllegalArgumentException("Replay reason is required");
        }

        ReplayRequest previous = replays.findByOperatorRequestKey(operatorRequestKey)
            .orElse(null);
        if (previous != null) {
            return ReplayResult.existing(previous.id(), previous.status());
        }

        DeadLetter item = deadLetters.findForUpdate(deadLetterId)
            .orElseThrow(DeadLetterNotFoundException::new);

        // Recheck after acquiring the row lock: another request may have committed while this one waited.
        ReplayRequest committedWhileWaiting = replays.findByOperatorRequestKey(operatorRequestKey)
            .orElse(null);
        if (committedWhileWaiting != null) {
            return ReplayResult.existing(
                committedWhileWaiting.id(), committedWhileWaiting.status()
            );
        }

        ReplayEligibility eligibility = validator.checkReplayEligibility(item);
        if (!eligibility.allowed()) {
            audit.recordReplayRejected(actor, item, reason, eligibility.code());
            return ReplayResult.rejected(eligibility.code());
        }

        if (!deadLetters.markReplayRequestedIfEligible(item.id(), item.version())) {
            throw new ReplayStateConflictException();
        }

        ReplayRequest replay = replays.createIfAbsent(
            item.id(), actor.id(), reason, operatorRequestKey,
            item.payloadHash()
        );

        if (replay.isAlreadyCreated()) {
            return ReplayResult.existing(replay.id(), replay.status());
        }

        outbox.enqueueReplay(replay.id());
        audit.recordReplayRequested(actor, item, replay, reason);
        return ReplayResult.queued(replay.id());
    }
}
~~~

This is an architectural skeleton; repositories must implement row locking/compare-and-set and unique constraints on `operatorRequestKey`. The transaction only persists the replay request, outbox item, and audit entry; workers revalidate the snapshot and call Slack outside the transaction. Never call the Slack Web API inside a transaction holding a DLQ row lock.

Validation when the operator clicks replay does not replace worker-side validation. Routing configs or incident states can change in between; workers must recheck mutable preconditions right before sending.

## 12. Operator Authorization and Approvals

Permission to view a payload does not imply permission to replay it. Separate roles:

| Role | Recommended Permissions |
|---|---|
| Observer | View statuses and redacted metadata |
| Support Operator | View permitted details, validate, request replay for standard notifications |
| Service Owner | Approve replays for their owned service or update routes within ownership scope |
| Incident Commander | Authorize replays/escalations for critical incidents per runbook |
| Security/Administrator | Inspect audits and handle payloads suspected of malicious data per security procedures |

For CRITICAL alerts, security notices, or actions that ping broad channels, require secondary approval. Do not require multi-party approvals for every minor event if doing so creates operational bottlenecks; base requirements on severity, blast radius, and action type.

Enforce authorization server-side on every API call. Never trust roles or service names supplied by clients. Record the real principal, active role set at execution time, and policy version used for the decision.

## 13. Append-Only Operational Audit History

Audit history must answer:

- Who viewed, validated, edited, replayed, suppressed, or closed the DLQ item?
- When did the action occur and through which UI/API?
- What was the operational reason?
- What were the payload hashes before and after changes?
- Which policy/validator version was applied?
- Which replay request originated from the original event?
- Was the final outcome SENT, FAILED, UNKNOWN, or rejected?

Do not merely overwrite a single `last_modified_by` column on the DLQ row. Insert a dedicated record for every action to preserve full history.

~~~sql
CREATE TABLE notification_operations_audit (
    id UUID PRIMARY KEY,
    aggregate_type VARCHAR(40) NOT NULL,
    aggregate_id UUID NOT NULL,
    action VARCHAR(60) NOT NULL,
    actor_id VARCHAR(120) NOT NULL,
    actor_role VARCHAR(80),
    reason TEXT,
    before_status VARCHAR(32),
    after_status VARCHAR(32),
    source_payload_hash VARCHAR(128),
    result_payload_hash VARCHAR(128),
    replay_id UUID,
    policy_version VARCHAR(80),
    correlation_id VARCHAR(160),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX idx_notification_ops_audit_aggregate
    ON notification_operations_audit (aggregate_type, aggregate_id, occurred_at);
~~~

Append-only means the application only inserts audit records; it never updates or deletes existing rows during normal operations. Restrict database role privileges so the service has INSERT/SELECT only, keeping retention or purging under separate administrative processes. For strict compliance, export audits to immutable storage or use hash-chaining/tamper-evident logs.

Never write raw tokens, webhook URLs, signing secrets, response_urls, or sensitive payloads into metadata. Store hashes, IDs, and reason codes; for detailed inspection, link back to access-controlled encrypted payloads.

## 14. Persisting Audits and State Transitions in One Transaction

An accepted replay operation should insert the replay request, outbox entry, and audit record inside the same database transaction. That prevents states where a replay is enqueued without an audit trail, or an audit claims replay succeeded while no outbox item was persisted.

~~~text
BEGIN
  lock DLQ row
  validate current state and operator permission
  insert replay request
  insert outbox event
  insert audit: REPLAY_REQUESTED
COMMIT

worker:
  claim outbox event
  revalidate payload and route
  call Slack outside transaction
  persist delivery outcome and audit result
~~~

Never hold transactions open during Slack API calls. Remote calls can time out or get rate-limited; long transactions hold locks and cause contention. Workers persist outcomes after responses return, or transition to UNKNOWN if uncertain.

Auditing rejected requests is equally valuable. If an operator attempts to replay an already SENT or expired event, recording `REPLAY_REJECTED` with its reason code helps teams trace why the action did not execute.

## 15. Concurrency Control and Preventing Duplicate Replay Commands

An operator may double-click a replay button or two operators may act on the same DLQ item concurrently. Combine command idempotency keys with optimistic locking:

- Every UI submission supplies a stable `operatorRequestKey`.
- A unique constraint prevents creating two replay requests for the same key.
- Lock the DLQ row or check version so only one command mutates state at a time.
- Inspect current status inside the transaction; never trust stale status loaded earlier in the UI.
- Write an audit entry for the initial request; duplicate commands return the existing replay request.
- Workers use outbox IDs/claim tokens so the same replay command is never processed twice simultaneously.

Compare-and-set example:

~~~sql
UPDATE notification_dead_letter
SET status = 'REPLAY_REQUESTED',
    version = version + 1
WHERE id = :id
  AND status IN ('OPEN', 'READY_FOR_REPLAY')
  AND version = :expected_version;
~~~

If the update touches 0 rows, state changed or the command is stale. Re-read and return an appropriate conflict error. Never blindly retry by incrementing versions until the update succeeds; doing so risks bypassing SENT or SUPPRESSED states.

## 16. Expiration Policies and Replaying Old Events

Event freshness must reflect notification meaning:

- Point-in-time status alerts like high CPU or brief disconnects can lose value within minutes.
- Payment results or audit events may need retention and replay over much longer periods.
- Reminders may remain useful while an incident is open, yet should never fire after resolution.
- Deployment notifications might need replay to update release records, but should not fire as fresh alerts once the release finished.

Each event type needs its own TTL or freshness policy. Before replaying, check event timestamp, incident state, current service state, and target purpose. You can turn a stale alert into a current-state summary instead of replaying the outdated error notice verbatim.

Never alter original timestamps to make stale events appear fresh. Store original `occurred_at` and `replay_requested_at` separately. When emitting a new follow-up notice, label it clearly as a current update and link it to the original event.

## 17. Operating on Payloads with Sensitive or Suspicious Data

Failed payloads can hold access tokens, customer info, signed URLs, stack traces, or data unfit for Slack channels. DLQ workflows must:

- Redact secrets and personal data before rendering in consoles.
- Restrict which operators can view decrypted payloads.
- Audit payload viewing or export operations when required by policy.
- Never paste raw payloads directly into Slack when asking for support.
- Never execute URLs, commands, templates, or expressions embedded in payloads.
- Scan/inspect file attachments if the system handles files.
- Apply retention and purge policies to raw payloads, redacted copies, and audit references.

If a payload shows signs of attack, quarantine it and escalate to Security; never replay merely because schema validation passed. Schema validation does not prove content safety.

## 18. Testing DLQ, Replay, and Audit Workflows

Tests should cover both accepted and rejected decisions:

| Scenario | Expected Outcome |
|---|---|
| Unparseable JSON | Quarantine/DLQ; zero Slack calls |
| Missing required field or invalid schema | INVALID; validation code saved |
| Unsupported schema version | Payload preserved and routed to needs-upgrade/manual review |
| Nonexistent route | NEEDS_CONFIGURATION; no continuous retries |
| Bad token/scope | AUTH_BLOCKED; requires credential fix |
| HTTP 429 | RETRY_WAIT per Retry-After |
| HTTP 5xx | Bounded backoff |
| Timeout after Slack may have received | UNKNOWN; requires reconciliation/policy |
| Event already SENT | Replay rejected or requires a new follow-up notification |
| Event past freshness window | Replay rejected or converted to summary per policy |
| Edited payload | New hash, validator rerun, audit records before/after payload hashes |
| Unauthorized operator | 403 and REPLAY_REJECTED audit |
| Operator clicks replay twice | One replay request; second returns existing request |
| Two operators replay concurrently | Only one command wins compare-and-set |
| Worker crashes after enqueue | Outbox continues; replay request not lost |
| Successful replay | Attempt, Slack response reference, and outcome audit persisted |
| Replay still fails | DLQ state updated while retaining full attempt history |
| Payload contains token/secret | UI/logs display only redacted version |

Unit tests use fake Clocks for freshness/TTL checks and validators for schemas. Integration tests with PostgreSQL/Testcontainers verify unique constraints, row locks, outbox items, and audit writes in the same transaction. Concurrency tests execute two concurrent transactions attempting to replay the same item to confirm only one request is created. Crash tests verify outbox recovery resumes after worker restarts.

## 19. Operational Metrics and Dashboards

Dashboards should capture both failure volume and processing throughput:

- Received, valid, invalid, and dead-lettered payload counts by service/event type.
- Open DLQ count, oldest item age, and failure category breakdown.
- Created, rejected, succeeded, and failed replay request counts.
- Replay success rate by failure code and schema version.
- UNKNOWN job count and mean time to reconciliation.
- Replays blocked due to stale events, duplicates, or insufficient permissions.
- Time from DLQ creation to resolution.
- Operational actions broken down by actor/role and action type.
- Outbox backlog, worker lease expirations, and worker takeovers.

Alert on rapid DLQ growth, oldest item exceeding SLA, repeated replay failures on the same failure code, or stalled CRITICAL replays. Never place payloads, event IDs, or high-cardinality actor IDs into metric labels; rely on structured logs and audit queries for deep investigations.

## 20. Sample Operational Runbook

When an alert fails to send due to an incorrect channel mapping:

1. Worker classifies the failure as NEEDS_CONFIGURATION instead of retrying infinitely.
2. DLQ saves payload hash, workspace, service, intended channel, and failure code.
3. Operator views the redacted payload and confirms the service owner.
4. Service owner fixes the routing mapping in managed configuration.
5. Operator runs validate; the system verifies schema, workspace, channel access, and freshness.
6. Operator enters a reason and submits a replay request.
7. Transaction persists the replay request, outbox entry, and audit record.
8. Worker reads the updated config, claims the replay, and calls Slack outside the transaction.
9. If Slack returns ok=true, save SENT, channel/ts, and outcome audit.
10. If timed out, record UNKNOWN and route to reconciliation; do not automatically post another message.

If the original payload had a broken schema, create a corrected payload version and save before/after hashes. If the event is too old, operators should suppress it or publish a current summary rather than replaying a stale alert.

## 21. Guiding Principles

- Classify invalid payloads, configuration errors, transient errors, and UNKNOWNs separately.
- Never retry structurally invalid payloads or unresolved permission failures.
- Quarantine unprocessable payloads in a DLQ; store redacted/encrypted data plus hashes for comparison.
- Replay only when the root cause is resolved, schema/route/permissions are valid, and the event retains value.
- Reconcile UNKNOWNs before replaying; never treat lease expiry as proof a request never reached Slack.
- Keep source event IDs and notification IDs stable; separate attempt IDs and replay IDs for auditing.
- Never mutate original payloads; create corrected versions and log before/after hashes.
- Protect ops APIs with RBAC, mandatory reasons, and impact-based approvals.
- Persist replay requests, outbox entries, and audit records in one transaction; call Slack outside the transaction.
- Use unique keys, compare-and-set, and worker claims to prevent duplicate or concurrent replays.
- Keep append-only audits tracking actor, role, reason, state transitions, payload hashes, policy versions, and results.
- Monitor DLQ backlogs, replay outcomes, UNKNOWN age, and audit activity.

A safe replay workflow must prove why an event needed resending, what condition was fixed, and who takes responsibility for the decision. By combining validation, DLQs, idempotency, freshness policies, RBAC, and append-only audits, Java/Spring applications can recover failed payloads in a controlled way without creating duplicate notifications or losing operational accountability.
