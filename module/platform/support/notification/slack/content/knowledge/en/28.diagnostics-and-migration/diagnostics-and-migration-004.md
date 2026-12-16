# Duplicate messages caused by retries, concurrent workers, or lost delivery results

A Slack alert can appear twice even when the system generated only one business event. The cause usually lies in one of three areas: the same event was received again, multiple workers processed the same delivery concurrently, or Slack accepted the message but the application lost the response before persisting the result. These three scenarios look identical in the channel yet require different fixes.

With `SUPPORT_NOTIFICATION_SLACK` on Java/Spring, identify notifications and deliveries with stable keys, write send requests to an outbox inside the business transaction, claim jobs atomically, and record every attempt. When a network outcome is indeterminate, transition the delivery to `UNKNOWN` for reconciliation; never assume a timeout means Slack did not create the message. You cannot claim exactly-once delivery between the application database and Slack when the external API does not provide a guaranteed idempotency mechanism for posting.

## 1. Distinguish the three sources of duplicate messages

Before changing retry logic, identify which layer produced the duplicate:

| Source | What is repeated? | Typical symptoms | What to inspect |
|---|---|---|---|
| Event redelivery | Same input event is processed multiple times | Same `event_id` produces multiple notifications | Event receipt, deduplication, and outbox-creation transaction |
| Concurrent workers | Two workers claim the same delivery | Two nearly simultaneous requests for the same notification | Atomic claim, lease, lock token, and batch scheduler |
| Lost delivery result | Slack accepted the message, but the app failed to persist the response | Attempt times out/crashes and a retry posts a second message | Network traces, attempt state, post-send DB commit, and `UNKNOWN` workflow |

Additionally, duplicates can arise when business logic emits two separate notifications for the same incident, a user double-clicks a button, an operator runs a manual replay, or two destination mappings point to the same channel. Do not lump all of these into "Slack sent duplicates"; compare notification ID, delivery ID, destination, attempt ID, and send timestamps.

One notification can legitimately be sent to multiple destinations. Therefore, idempotency generally must be enforced at the level of **delivery to a specific destination**, not solely at the overall notification level.

## 2. Understand the limits of exactly-once delivery

Posting to Slack is a side effect on a system outside the database. The application and Slack do not participate in a shared distributed transaction with atomic commit/rollback. There is an irreducible window that database transactions alone cannot eliminate:

1. The worker sends the request to Slack.
2. Slack creates the message and returns success.
3. The process crashes or the connection drops before the result is written to the database.
4. Upon restart, the database still shows the delivery as unconfirmed.
5. The worker retries and can create a second message.

If you mark `SENT` before calling Slack, the application can drop notifications when the process crashes before sending. If you only mark `SENT` after receiving the response, the application can send duplicates when the response is lost. This is the classic trade-off between at-most-once and at-least-once in a side-effect integration without a shared transaction.

| Strategy | Advantage | Risk |
|---|---|---|
| At-most-once: never retry ambiguous outcomes | Minimizes duplicate sends | May lose alerts if Slack never received the request |
| At-least-once: retry ambiguous outcomes | Increases likelihood the message eventually arrives | May produce duplicate messages |
| `UNKNOWN` + reconciliation | Defers the decision until further evidence is gathered | Increases complexity and may require operational intervention |

For critical alerts, it is usually best to record ambiguous outcomes as `UNKNOWN`, attempt reconciliation first, and then apply an explicit policy if indeterminacy remains. Do not label this mechanism "exactly-once." Rely on Slack-side idempotency only when the method documentation and current contract explicitly guarantee that behavior; never assume an optional payload field automatically prevents duplicates.

## 3. Separate event, notification, delivery, and attempt

Each layer needs its own ID and lifecycle:

- **Event:** the incoming event, such as an incident transitioning to `OPEN`; the Slack Events API may supply `event_id`.
- **Notification:** the business content to communicate, e.g., "incident INC-1042 just opened."
- **Delivery:** one dispatch of a notification to a specific destination, e.g., workspace A / `#alerts`.
- **Attempt:** one actual transport invocation by a worker to execute a delivery.

For example, one notification sent to two channels creates two deliveries; each delivery can have multiple attempts:

~~~text
Event EVT-81
  Notification NOTIF-42
    Delivery DEL-42-A -> #alerts (workspace A)
      Attempt 1 -> timeout -> UNKNOWN
      Attempt 2 -> accepted (only after reconciliation/policy)
    Delivery DEL-42-B -> #support (workspace B)
      Attempt 1 -> accepted
~~~

Do not use a single `notification_id` as the sole unique key across all destinations if the same notification must go to multiple places. Conversely, do not generate a new random ID on every retry; doing so turns each retry into a brand-new delivery and defeats deduplication.

## 4. Design stable idempotency keys

An idempotency key must represent a single business intent to send. It can be built from:

- Tenant or installation scope.
- Stable business event ID, not worker execution time.
- Notification/template type.
- Destination key.
- Occurrence/version if the same object legitimately undergoes multiple state transitions.

Examples:

~~~text
tenant-42:incident-1042:opened:operations
tenant-42:incident-1042:acknowledged:operations
tenant-42:incident-1042:opened:security
~~~

Processing the same `incident-1042:opened` event twice for destination `operations` must yield the same key. The `acknowledged` transition or the `security` destination represents a different send intent and requires a different key.

Never use the current timestamp or a fresh UUID generated per retry as the idempotency key. If a source event lacks a stable ID, generate a business event ID inside the event-creation transaction and preserve that ID across queues and retries.

### Unique constraints in the database

Example schema:

~~~sql
CREATE TABLE slack_delivery (
    tenant_id          UUID NOT NULL,
    delivery_id        UUID NOT NULL,
    notification_id    UUID NOT NULL,
    installation_id    UUID NOT NULL,
    destination_key    VARCHAR(120) NOT NULL,
    idempotency_key    VARCHAR(250) NOT NULL,
    status             VARCHAR(30) NOT NULL,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    attempt_id         UUID,
    lease_owner        VARCHAR(120),
    lease_token        UUID,
    lease_until        TIMESTAMP WITH TIME ZONE,
    next_attempt_at    TIMESTAMP WITH TIME ZONE,
    last_error_code    VARCHAR(120),
    slack_channel_id   VARCHAR(40),
    slack_message_ts   VARCHAR(40),
    accepted_at        TIMESTAMP WITH TIME ZONE,
    created_at         TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at         TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (tenant_id, delivery_id),
    UNIQUE (tenant_id, installation_id, destination_key, idempotency_key)
);
~~~

The unique constraint prevents the same send intent from being inserted twice within a tenant and destination scope. Choose the uniqueness scope to match your multi-tenant model; if `destination_key` alone cannot distinguish workspaces, include `installation_id` or `team_id`. Do not make the unique key overly broad so that two valid sends to two different channels collide.

When an insert hits a conflict, load the existing delivery and return its current status; do not create a new delivery simply because the event was received again.

## 5. Persist event receipt and outbox in the same transaction

When an incoming event mutates business state and requires a Slack alert, update business data, record the event receipt, and insert the outbox/delivery in the same database transaction. This prevents cases where business state commits while the notification request is lost due to a crash between operations.

Example flow:

1. Receive event and verify its origin.
2. Begin transaction.
3. Insert event receipt with unique `event_id`.
4. If the event already exists, finish duplicate handling without repeating side effects.
5. Update business state.
6. Insert notification and delivery with a stable idempotency key.
7. Commit.
8. Independent worker reads deliveries from the outbox.

Illustrative SQL:

~~~sql
INSERT INTO processed_event (tenant_id, source_event_id, processed_at)
VALUES (:tenant_id, :event_id, CURRENT_TIMESTAMP)
ON CONFLICT (tenant_id, source_event_id) DO NOTHING;
~~~

The application must check the affected row count. If no row was inserted because the event already exists, do not proceed to create notifications. Checking first and inserting in two separate statements without a unique constraint suffers from race conditions under concurrent requests.

Never call Slack inside an open business transaction. Network calls can be slow, retry, or time out, holding database locks for far too long. The outbox pattern lets business state commit quickly and handles delivery asynchronously.

## 6. Atomically claim deliveries so workers never send the same job

Two workers must never read the same `PENDING` record and both send it. Claiming must be an atomic operation in the database or in a queue with equivalent semantics.

A record can include these fields:

| Field | Purpose |
|---|---|
| `status` | `PENDING`, `IN_FLIGHT`, `RETRY_WAIT`, `ACCEPTED`, `UNKNOWN`... |
| `lease_owner` | Worker currently owning the active processing attempt |
| `lease_token` | Unique token/fencing value for this claim |
| `lease_until` | Expiration timestamp of ownership |
| `attempt_count` | Total number of actual Slack calls |
| `attempt_id` | Identifier for the current processing/send attempt |
| `last_error_code` | Most recent normalized error |

In PostgreSQL, a batch can be claimed via `FOR UPDATE SKIP LOCKED` inside a short transaction:

~~~sql
WITH candidates AS (
    SELECT tenant_id, delivery_id
    FROM slack_delivery
    WHERE status IN ('PENDING', 'RETRY_WAIT')
      AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
      AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP)
    ORDER BY COALESCE(next_attempt_at, created_at), created_at
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE slack_delivery d
SET status = 'IN_FLIGHT',
    lease_owner = :worker_id,
    lease_token = gen_random_uuid(),
    lease_until = CURRENT_TIMESTAMP + INTERVAL '45 seconds',
    attempt_count = attempt_count + 1,
    attempt_id = gen_random_uuid(),
    updated_at = CURRENT_TIMESTAMP
FROM candidates c
WHERE d.tenant_id = c.tenant_id
  AND d.delivery_id = c.delivery_id
RETURNING d.*;
~~~

This is a PostgreSQL example; `gen_random_uuid()` and interval syntax may need adjustment for your version/schema. Commit the transaction immediately after claiming, then call Slack. Never hold row locks across network calls.

For other databases, use an appropriate atomic claim mechanism such as a conditional update checking affected row count, or queue visibility timeouts. Only one worker may transition a delivery from an eligible state to `IN_FLIGHT`.

## 7. Leases, heartbeats, and fencing tokens

Leases allow recovery when a worker crashes mid-processing. Once a lease expires, another worker can reclaim the delivery. However, a lease alone does not guarantee two concurrent requests cannot happen:

- Worker A claims a job and pauses longer than the lease duration.
- The lease expires and worker B claims the same job.
- Worker A resumes while B is actively sending.

To mitigate this risk:

- Set HTTP timeouts shorter than the lease duration.
- Renew the lease during prolonged work while ownership still holds.
- Bind `attempt_id`/`lease_token` to the claim.
- When persisting results, use a conditional update requiring the token to still match.
- If lease renewal fails, the worker must not initiate new outbound requests.
- Cap batch sizes so workers do not hold leases on queued, unstarted jobs.

A fencing token prevents a stale worker from overwriting a newer worker's database state. However, it cannot recall an HTTP request the stale worker already sent to Slack. Once a request leaves the process, the database cannot force Slack to ignore it merely because a lease token expired. That is why proper timeouts, heartbeats, the `UNKNOWN` state, and reconciliation remain necessary.

### Reclaiming expired leases

An `IN_FLIGHT` job whose lease expired must not be reset directly back to `PENDING`. The worker may have already sent the request before crashing, leaving the true state ambiguous. A reaper can transition expired leases to `UNKNOWN`:

~~~sql
UPDATE slack_delivery
SET status = 'UNKNOWN',
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE status = 'IN_FLIGHT'
  AND lease_until < CURRENT_TIMESTAMP;
~~~

This is an illustrative recovery step; in multi-worker systems, coordinate with attempt history and transactions/locking so the reaper does not mutate a record while a worker is renewing its lease. Afterwards, reconciliation or the `UNKNOWN` handling policy determines whether to close as `ACCEPTED`, escalate to `MANUAL_REVIEW`, or permit retry. Auto-retry only when there is evidence the request was never sent or when business policy accepts duplicate risk.

## 8. Only the worker owning the attempt may persist the result

After sending, the worker updates the delivery conditionally on `attempt_id` and expected status:

~~~sql
UPDATE slack_delivery
SET status = 'ACCEPTED',
    slack_channel_id = :channel_id,
    slack_message_ts = :message_ts,
    accepted_at = CURRENT_TIMESTAMP,
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND delivery_id = :delivery_id
  AND status = 'IN_FLIGHT'
  AND attempt_id = :attempt_id;
~~~

If the updated row count is 0, the worker no longer owns the attempt or the state has changed. Do not overwrite a newer attempt's state. Record the stale completion in attempt history for investigation.

Note: this condition protects database state, not whether Slack already received the old request. If an old attempt returns success after the lease was reassigned, reconcile against the new attempt and do not send yet another copy.

## 9. Distinguish safe retries from ambiguous outcomes

Not all timeouts carry the same meaning:

| Situation | Could Slack have created the message? | Handling approach |
|---|---|---|
| Payload validation fails before sending | No | Fix data; do not retry stale payload |
| DNS/connect failure before connection transmits request | Typically no | Bounded retry |
| Clear HTTP 429 response received | Request was rate-limited | Schedule per `Retry-After` |
| HTTP 5xx after request was sent | Possibly unclear | Per method contract; consider `UNKNOWN` if outcome is indeterminate |
| Read timeout after sending request body | Yes | Transition to `UNKNOWN` and reconcile before replay |
| Slack returns explicit `ok=false` | Method was rejected | Classify error code; do not treat as success |
| Slack returns `ok=true`, process crashes before DB commit | Yes | Reconcile; do not treat a `PENDING` record as proof nothing was sent |

For Web API `chat.postMessage`, a successful response typically returns `channel` and message timestamp (`ts`). Persist both alongside the delivery ID immediately upon receiving the response. If the response is lost, the application lacks that timestamp and must reconcile against message history if permitted.

Incoming Webhooks usually return only body `ok`, providing neither channel ID nor message timestamp. Consequently, reconciling a webhook send whose response was lost is much harder; destination metadata tells you which channel the URL points to, not whether a specific message was created.

## 10. Use the `UNKNOWN` state instead of blind retries

A delivery state machine can consist of:

| State | Meaning | Typical transitions |
|---|---|---|
| `PENDING` | Written to outbox, not yet claimed | `IN_FLIGHT` |
| `IN_FLIGHT` | Worker is executing an attempt with a lease | `ACCEPTED`, `RETRY_WAIT`, `UNKNOWN`, `FAILED` |
| `RETRY_WAIT` | Eligible for retry after a timestamp | `IN_FLIGHT`, `EXPIRED`, `DEAD_LETTER` |
| `ACCEPTED` | Slack confirmed the method/webhook accepted the message | Terminal state for the delivery |
| `UNKNOWN` | Slack may have received the request, but the app does not know the outcome | `ACCEPTED`, `RETRY_WAIT` per policy, `MANUAL_REVIEW` |
| `FAILED_PERMANENT` | Error cannot self-heal via retry | Fix config/payload and trigger new action |
| `EXPIRED` | Notification passed its useful deadline | Do not send automatically |
| `DEAD_LETTER` | Requires operator intervention | Controlled replay or close |

When a timeout occurs after the request started sending, record the attempt as `UNKNOWN` and transition the delivery to `UNKNOWN`. Record:

- Attempt ID and worker ID.
- Send start timestamp and timeout timestamp.
- Transport, API method, and destination.
- Redacted request correlation/reference.
- Timeout phase if the HTTP client distinguishes connect/write/read timeouts.
- Lease token/version and DB state at the time of failure.

Never automatically reset `UNKNOWN` to `PENDING` solely because the lease expired. Lease expiration only indicates the worker no longer holds the claim; it does not prove Slack did not create the message.

## 11. Reconcile messages before replaying

If using the Web API with appropriate conversation-reading permissions, you can reconcile by inspecting recent messages in the channel/thread around the attempt time. Include a stable correlation marker in the message content or Block Kit context to distinguish the application's notification.

A marker should:

- Contain no tokens, personal data, or secrets.
- Derive from a stable notification/delivery reference.
- Be short enough not to clutter the message.
- Be generated deterministically across retries and replays.

Example context block at the end of a message:

~~~java
ContextBlock context = ContextBlock.builder()
    .elements(List.of(
        MarkdownTextObject.builder()
            .text("Reference: NTF-7K2P")
            .build()
    ))
    .build();
~~~

`NTF-7K2P` is a synthetic reference. If you do not want to display a reference to users, evaluate Slack method metadata features and their queryability; do not assume hidden metadata appears in every API response or is searchable.

Reconciliation workflow:

1. Select the exact workspace and channel stored for the delivery.
2. Define the time window from attempt start through timeout.
3. Read message history or thread replies using appropriate APIs and scopes.
4. Filter for messages sent by the bot/app matching the marker and time window.
5. If exactly one message is found, save channel/ts and transition to `ACCEPTED`.
6. If multiple messages are found, record a duplicate incident and do not send more.
7. If none are found, verify whether the API had sufficient scopes, pagination, and time bounds before deciding to replay.

Not finding a message does not always prove no message was created: history calls may lack scopes, pagination may be incomplete, the message may be in a thread, or the message may have been deleted. With Incoming Webhooks, because responses lack message references, reconciliation is harder. Without strong evidence, remain in `UNKNOWN` or move to `MANUAL_REVIEW` depending on alert criticality.

## 12. Reduce duplicates by updating a known message

When the business workflow updates the status of the same incident, each transition does not necessarily require a new message. Once you have `channel_id` and `message_ts` from the Web API, you can use `chat.update` to update the root message:

- Create one root message when the incident is first opened.
- Store the returned channel and timestamp.
- When status changes, update that same message via `chat.update`.
- Use thread replies for events requiring separate chronological records.

Updating the same message reduces top-level channel noise and keeps current status easy to find. However, updates and replies still require handling ambiguous outcomes; do not assume all Slack operations have built-in idempotency guarantees. Incoming Webhooks do not return `ts`, so when message lifecycle management is required, the Web API is generally more suitable.

Do not overwrite old messages if audit requirements demand a separate record for each transition. Choose root updates or thread history based on operational and traceability needs.

## 13. Prevent duplicates from Slack events and interactions

The Events API can retry when Slack does not receive a timely acknowledgement. Use `event_id` as the event receipt key and acknowledge already-processed duplicates without re-executing side effects.

For buttons/actions:

- Extract the verified actor and action reference from the verified payload.
- Build a command with an idempotency key tied to the business object and action.
- Check current state inside a transaction before mutating it.
- Use conditional updates/unique constraints so two concurrent clicks cannot execute the action twice.
- Acknowledge promptly once the command is durably persisted.
- Do not send two follow-up messages if the same interaction is retried.

Example conditional incident update:

~~~sql
UPDATE incident
SET status = 'ACKNOWLEDGED',
    assignee_user_id = :actor_user_id,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND incident_id = :incident_id
  AND status = 'OPEN'
  AND assignee_user_id IS NULL;
~~~

Check the updated row count. If it is 0, the incident was already claimed or its state changed; return an appropriate response instead of repeating side effects.

## 14. Record attempt history and metrics

Do not keep only `attempt_count` on the delivery row. A dedicated attempt table shows exactly which requests were sent, by which worker, and whether outcomes were ambiguous:

~~~sql
CREATE TABLE slack_delivery_attempt (
    tenant_id          UUID NOT NULL,
    delivery_id        UUID NOT NULL,
    attempt_id         UUID NOT NULL,
    worker_id          VARCHAR(120) NOT NULL,
    started_at         TIMESTAMP WITH TIME ZONE NOT NULL,
    completed_at       TIMESTAMP WITH TIME ZONE,
    outcome            VARCHAR(30) NOT NULL,
    http_status        INTEGER,
    slack_error_code   VARCHAR(120),
    retry_after_sec    INTEGER,
    channel_id         VARCHAR(40),
    message_ts         VARCHAR(40),
    PRIMARY KEY (tenant_id, attempt_id)
);
~~~

Do not store tokens, webhook URLs, or sensitive payloads in attempt history. You can store a payload hash and template version to identify what a worker sent without storing raw sensitive content.

Recommended metrics:

| Metric | Meaning |
|---|---|
| `slack_delivery_duplicate_suppressed_total` | Duplicate inserts/commands blocked by unique constraints |
| `slack_delivery_concurrent_claim_conflict_total` | Times a worker could not claim a job because another worker owned it |
| `slack_delivery_unknown_total` | Attempts with ambiguous outcomes |
| `slack_delivery_reconciliation_total` | Reconciliation runs and found/inconclusive outcomes |
| `slack_delivery_stale_completion_total` | Stale workers attempting to write outcomes after losing a lease |
| `slack_delivery_retry_total` | Retry attempts by reason |
| `slack_delivery_duplicate_detected_total` | Duplicates confirmed via message history or audit |

Keep metric tags low-cardinality, such as transport, method, outcome, and error category. Use controlled logs/tracing to look up specific notification IDs, delivery IDs, attempt IDs, and tenants.

## 15. Test duplicates and lost responses

Tests must reproduce race and crash windows rather than only asserting the sender is called once on the happy path:

1. **Duplicate event:** deliver the same `event_id` twice; only one notification/delivery is created.
2. **Concurrent event:** two requests process the same event concurrently; unique constraint allows only one outbox entry.
3. **Multiple destinations:** one notification routed to two valid destinations creates exactly two deliveries.
4. **Duplicate retry:** the same delivery scheduled multiple times retains the same delivery ID and idempotency key.
5. **Concurrent workers:** two workers claim concurrently; only one receives a valid lease.
6. **Lease expiry:** worker A's lease expires, worker B claims; A's stale completion does not overwrite B's state.
7. **Slow request:** HTTP timeout and lease/heartbeat prevent two workers from intentionally sending concurrently.
8. **Slack success, DB failure:** simulate Slack accepting followed by an error before DB commit; delivery transitions to `UNKNOWN` and follows reconciliation policy.
9. **Read timeout:** do not mark definitively failed; record an ambiguous attempt outcome.
10. **Connect failure:** when proven the request was never sent, retry per policy.
11. **429:** read `Retry-After`, preserve the same delivery ID, and do not create an early retry message.
12. **API rejection:** `ok=false` does not transition to `ACCEPTED`.
13. **Reconciliation finds one:** store channel/ts and close `UNKNOWN` as `ACCEPTED`.
14. **Reconciliation finds multiple:** flag duplicate and do not replay.
15. **Reconciliation inconclusive:** remain `UNKNOWN` or `MANUAL_REVIEW`, do not blind-retry.
16. **Webhook ambiguity:** do not assume an `ok` body provides a message timestamp for reconciliation.
17. **Manual replay:** audited, validates idempotency and useful deadline.
18. **Interaction double-click:** two actions do not assign an incident twice.

To test concurrent workers, use two threads/workers and a real test database or containerized database supporting row locking. Mocked repositories do not prove `FOR UPDATE SKIP LOCKED` or unique constraints behave properly under races.

## 16. Runbook when duplicate messages appear in a channel

When an alert appears multiple times:

1. Collect the marker/reference in the messages, channel, workspace, and timestamps.
2. Look up the delivery ID, notification ID, and full related attempt history.
3. Compare `event_id` and idempotency key to check whether the event was processed twice.
4. Inspect worker ID, attempt ID, lease expiry, and claim timestamps.
5. Correlate HTTP request/response logs, timeout phase, and DB commit logs.
6. Determine whether the duplicate came from event replay, concurrent claims, ambiguous timeouts, or manual replay.
7. Pause retries/replays for the affected scope if there is still risk of creating additional messages.
8. If message references exist, consider updating/deleting surplus messages per policy and granted permissions; record an audit log.
9. Fix the unique key, claim logic, lease, timeout, or reconciliation depending on the cause.
10. Run race/crash-window tests before resuming workers.

Never bulk-delete delivery records or reset `attempt_count` just to make a queue run again. Preserve history to trace which requests reached Slack and avoid repeating side effects.

## 17. Anti-duplication checklist

- Event, notification, delivery, and attempt each have distinct IDs.
- Idempotency keys are stable across retries and appropriately scoped to tenant/destination.
- The database enforces unique constraints protecting concurrent inserts.
- Event receipt, business changes, and outbox rows commit in the same transaction.
- Workers claim jobs atomically using verified locks/leases or queue semantics.
- Leases have sensible heartbeats/timeouts and `attempt_id` fences DB updates.
- Network calls execute outside database transactions.
- Only the attempt holding ownership can write the outcome.
- Timeouts after sending are classified as `UNKNOWN` rather than definitively `FAILED`.
- `UNKNOWN` deliveries are reconciled before replay whenever possible.
- Web API stores `channel`/`ts` on success; webhooks are understood to lack message references.
- Retries honor 429/`Retry-After` and never mint a new delivery ID.
- Interaction double-clicks and event retries are guarded at the business layer.
- Attempt history, metrics, and audits suffice to trace duplicate sources.
- Manual replays check current status, idempotency, useful deadline, and permissions.
- Tests cover concurrent workers, crashes after Slack success, stale leases, and reconciliation.

Duplicate Slack messages are usually a symptom of failing to distinguish duplicate events, concurrent worker claims, and ambiguous send outcomes. Use an outbox with idempotency keys to stop duplicate deliveries from being created, atomic claims with leases/fencing to coordinate workers, and attempt history for investigation. When Slack may have received a request whose response was lost, transition to `UNKNOWN` and reconcile before deciding to replay. This approach minimizes duplicates and keeps delivery state truthful without promising exactly-once guarantees beyond what the external API supports.
