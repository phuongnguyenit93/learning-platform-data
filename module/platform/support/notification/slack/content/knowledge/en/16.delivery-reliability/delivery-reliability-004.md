# Limits of Local Deduplication When Delivery Outcomes Are Not Yet Persisted

## Local deduplication does not prove Slack did not receive the message

A Slack sender in a Java/Spring application often uses an event ID, `ConcurrentHashMap`, locks, or a `sending` flag to avoid processing the same event multiple times. These mechanisms are useful when two threads in the same process receive the same event. However, they do not solve the hardest scenario: Slack has already created the message, but the application has not yet saved the delivery outcome in the database.

Suppose the application receives a `ticket.escalated` event, calls `chat.postMessage`, and Slack posts the alert. Immediately afterward, the connection times out or the process crashes before saving `channel` and `ts`. Upon restart, the database may still show the send as in progress or incomplete. If the worker resends immediately, the channel may display two alerts for the same event.

This issue stems from two independent systems participating in one operation:

- The application's database stores the send intent, state, and outcome.
- Slack executes the external side effect of creating a message.

There is no shared ACID transaction covering both the database and the Slack Web API. Therefore, in-memory deduplication or merely setting a flag before calling Slack cannot by itself guarantee exactly-once delivery.

```mermaid
sequenceDiagram
    participant W as Java/Spring Worker
    participant DB as Database
    participant S as Slack API
    W->>DB: Write status SENDING
    DB-->>W: Commit succeeds
    W->>S: chat.postMessage
    S-->>W: Post message and return ok=true
    Note over W,DB: Process stops or DB fails before saving result
    W->>DB: Fails to save channel and ts
    Note over DB: Record remains SENDING or outcome is unknown
    W->>S: Recovery worker may resend
    S-->>W: Risk of creating duplicate message
```

## The failure window between Slack and the database

Let us divide a send attempt into milestones to identify what is known and what is unknown.

| Milestone | What happened | How to interpret state |
|---|---|---|
| 1. Persist send intent | Database saved the event and delivery record | Work can be recovered after restart |
| 2. Claim work | Worker marks `SENDING` or acquires a lease | One worker is responsible for processing |
| 3. Send request | Worker starts calling Slack | Cannot yet conclude Slack created the message |
| 4. Slack accepts | Slack creates the message and may return `ok=true` | External side effect has occurred |
| 5. Persist outcome | Database commits `SENT`, `channel`, and `ts` | Application knows which message was created |

The risk lies between milestone 3 and milestone 5. There are several variants:

- **Error before the request leaves the client:** if definitely not sent, a retry can be scheduled.
- **Slack returns `ok=false`:** the application has clear feedback that the method did not succeed; classify the error code to fix permissions, destination, payload, or retry appropriately.
- **Slack returns `ok=true`, database commit succeeds:** record `SENT` and store `channel`/`ts`.
- **Slack returns `ok=true`, but database fails to record outcome:** the message already exists, while local state does not reflect it.
- **Timeout or connection reset:** the application does not know whether Slack received the request, processed it, or lost the response.
- **Process stops while status is `SENDING`:** when the lease expires, the system cannot infer that the request was not sent. The previous worker may have finished sending before stopping.

Do not turn every expired `SENDING` record into `PENDING` and resend immediately. An old record may represent a side effect already completed in Slack. Transition it to a state requiring reconciliation, typically `UNKNOWN`, and apply a recovery policy.

### `UNKNOWN` differs from `FAILED`

`FAILED` should be used when the application has evidence that the operation did not succeed or cannot proceed without configuration fixes. `UNKNOWN` means it is not known whether the side effect occurred.

For example, `missing_scope` or `not_in_channel` in an `ok=false` response is an error with a clear cause. A timeout after the request was sent is an unknown outcome. The two cases should not share the same retry branch.

## Limits of `ConcurrentHashMap` and in-JVM locks

A common deduplication approach is storing event IDs in a map:

```java
private final Set<String> inFlight = ConcurrentHashMap.newKeySet();

public void sendOnce(SupportAlert alert) {
    if (!inFlight.add(alert.eventId())) {
        return;
    }

    try {
        slackGateway.send(alert);
    } finally {
        inFlight.remove(alert.eventId());
    }
}
```

This snippet only illustrates locking in-flight processing within a single JVM. It has several limitations:

1. **State lost on restart:** the map lives in memory; when the process restarts, all recorded event IDs vanish.
2. **Not shared across instances:** two pods or two JVMs have two independent maps and can both send the same event.
3. **Does not persist delivery outcomes:** `finally` removes the key whether Slack succeeded or failed; the map cannot help recover `channel`, `ts`, or status after a crash.
4. **Does not handle the side-effect gap:** if Slack created the message but the process stopped before saving the result, the map has no data left to prove it.
5. **Can falsely block or skip events:** if keys are kept too long, a valid new event might be treated as a duplicate; if removed too early, duplicate requests can run concurrently.

Maps with TTLs or local caches share the same scope and durability limits. They are suitable for reducing load or contention within a single instance, but should only serve as an optimization layer. Do not use them as the source of truth for delivery state.

### Distributed locks do not create exactly-once either

Redis locks or database advisory locks can prevent multiple workers from claiming the same delivery at the same time. However, a lock only controls execution rights for a period of time; it does not turn a Slack call and a database update into an atomic transaction.

For example, worker A acquires a lease and calls Slack. The request takes longer than the lease duration. Worker B sees the lease expire and reclaims it. Both can send the message if worker A is still running or the first request already reached Slack. Fencing tokens can prevent the stale worker from overwriting the new worker's database state, but cannot recall an HTTP request that already reached Slack.

Therefore, locks must be paired with bounded leases, atomic claims, and `UNKNOWN` handling. Whether using Redis, database locks, or queue consumer groups, the gap between an external side effect and persisting the outcome still exists.

## Distinguishing event deduplication from side-effect deduplication

These two goals are often confused:

| Goal | Mechanism that helps | Limitation |
|---|---|---|
| Do not create multiple delivery records for the same event | Unique constraint on business key | Does not stop a worker from calling Slack multiple times from one record |
| Do not let two workers process the same delivery concurrently | Atomic claim, lease, or lock | Does not resolve crashes after Slack already created the message |
| Do not resend after `SENT` is saved | Read durable state before sending | If `SENT` failed to save, the gap remains |
| Do not create two messages in Slack | Provider-guaranteed API idempotency or reliable reconciliation | Cannot be inferred from local event IDs or locks alone |

A good unique key can include `workspace_id`, `event_id`, notification kind, and destination. This key prevents the same event from accidentally creating multiple delivery records. However, if a worker reads one record and calls Slack twice, the unique constraint still sees only one record; it does not prevent Slack from creating two messages.

Do not treat text content as an idempotency key. Two different events can produce identical text; an updated event may produce different text while remaining the same delivery. Use a stable event ID from the source system and explicitly include the version or notification kind in the key.

## Persisting deliveries durably before calling Slack

For alerts that must survive restarts, store the send intent in the database using a transactional outbox or a durable delivery table. Writing to the outbox should occur in the same transaction as the source business change to avoid committing business state without saving the send event.

An illustrative schema:

```sql
CREATE TABLE slack_delivery (
    id                 UUID PRIMARY KEY,
    workspace_id       VARCHAR(64) NOT NULL,
    event_id           VARCHAR(128) NOT NULL,
    notification_kind  VARCHAR(64) NOT NULL,
    destination_key    VARCHAR(64) NOT NULL,
    status             VARCHAR(24) NOT NULL,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    lease_owner        VARCHAR(128),
    lease_until        TIMESTAMP,
    next_attempt_at    TIMESTAMP,
    slack_channel_id   VARCHAR(64),
    slack_message_ts   VARCHAR(32),
    last_error_code    VARCHAR(128),
    created_at         TIMESTAMP NOT NULL,
    updated_at         TIMESTAMP NOT NULL,
    UNIQUE (workspace_id, event_id, notification_kind, destination_key)
);
```

This is a conceptual schema; UUID types, timestamps, unique constraint syntax, and null handling must be adjusted to the database. `destination_key` is the internal configuration key for the target, while `slack_channel_id` stores the actual Slack ID after send confirmation.

States should clearly represent the lifecycle:

| State | Meaning |
|---|---|
| `PENDING` | Delivery saved, ready to be claimed by a worker |
| `SENDING` | Worker claimed and is executing the send attempt |
| `SENT` | Slack confirmed `ok=true` and the outcome is durably persisted |
| `RETRY_WAIT` | Error classified as retryable, waiting until `next_attempt_at` |
| `FAILED_PERMANENT` | Permissions, configuration, or payload must be fixed before proceeding |
| `UNKNOWN` | Unknown whether Slack performed the side effect |

Do not hold a database transaction open while calling Slack. The worker should claim the delivery in a short transaction, commit the lease, call Slack outside the transaction, and then open another transaction to save the outcome. This avoids holding database locks during network waits, while still requiring handling for process crashes after the API call and before the transaction recording `SENT`.

### Claiming work atomically

Workers must claim work with a conditional database operation, not by reading `PENDING` and updating in two unlocked statements. You can use `UPDATE ... WHERE status = 'PENDING'` and check the updated row count, or `SELECT ... FOR UPDATE SKIP LOCKED` depending on the database.

Illustrative claim example:

```sql
UPDATE slack_delivery
SET status = 'SENDING',
    lease_owner = :worker_id,
    lease_until = :lease_until,
    attempt_count = attempt_count + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :delivery_id
  AND status IN ('PENDING', 'RETRY_WAIT')
  AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP);
```

Only the worker receiving `rows_updated = 1` proceeds to send. In a multi-worker system, you can add expired-lease conditions, fencing/version checks, or database-appropriate claim queries to prevent two workers from owning the same delivery.

An expired lease does not prove the previous worker did not send. A recovery process should transition overdue `SENDING` deliveries to `UNKNOWN` or a reconciliation-needed state, rather than automatically resetting them straight back to `PENDING`.

## Why transactional outbox still does not guarantee exactly-once to Slack

Transactional outbox solves an important problem: the business event and the send intent are saved in the same database transaction. If the application stops before the worker processes it, the outbox row remains and a worker can continue after restart.

However, outbox typically provides **at-least-once** semantics for external calls:

1. Worker reads the outbox and sends a request to Slack.
2. Slack creates the message.
3. Worker crashes before marking the outbox as `SENT`.
4. After restart, the outbox is still incomplete, so the worker may resend.

Outbox reduces the risk of losing events and provides a place to manage retries; it does not eliminate the failure window between Slack and the database. An exactly-once side effect requires a receiver-side idempotency contract or a sufficiently reliable reconciliation mechanism to determine the message was already created.

### Reconciliation after `UNKNOWN`

If Slack may have received the request but the application failed to save `ts`, a reconciliation process is needed before deciding to resend:

- Use the expected workspace and channel to narrow the search scope.
- Use a stable, non-sensitive correlation reference tied to the source event. It can be placed in visible content or metadata if the API method and app configuration support it.
- Match author, time window, destination, notification kind, and reference; do not match by text alone because multiple messages can look alike.
- If the exact message is found with sufficient confidence, save `channel` and `ts`, and transition the delivery to `SENT`.
- If not found, consider data propagation delay, read permissions, rate limits, and the possibility that the API did not return full history before deciding to retry.
- If unable to verify, keep `UNKNOWN` or escalate to operational policy to decide between risk of alert loss and risk of duplicate send.

Reading history or searching messages requires appropriate OAuth scopes, membership, and permissions. Data may not appear immediately, and API limits can slow reconciliation. Thus, reconciliation reduces risk but should not be described as an absolute guarantee if the data source lacks the necessary consistency contract.

Incoming Webhooks typically return a simple `ok` response and do not provide `channel`/`ts` like `chat.postMessage`. That makes matching a timed-out webhook request to a specific message harder. If you need to update, delete, or reconcile messages by timestamp, consider the Web API and persisting the success response.

## Choosing a policy: at-most-once or at-least-once

When the outcome cannot be determined with certainty, the system must choose how to handle it based on notification criticality.

| Policy | How `UNKNOWN` is handled | Trade-off |
|---|---|---|
| At-most-once | Do not resend when it is unknown whether the previous request succeeded | Reduces duplicate risk, but alerts may be lost if Slack never received the request |
| At-least-once | Resend after timeout or lease expiration | Reduces alert-loss risk, but can create duplicate messages |
| Effectively-once | Use durable outbox, business keys, reconciliation, and downstream duplicate handling | Greatly reduces duplicate probability, yet still depends on reconciliation capability and API contracts |

For P1 alerts or incidents requiring on-call awareness, an organization may prefer at-least-once and accept handling duplicates via correlation IDs or versioned content. For less critical notifications, at-most-once may be chosen to avoid channel noise. The decision must be codified as a policy per notification type, not left to individual workers.

Do not claim exactly-once just because you have `ConcurrentHashMap`, Redis locks, unique constraints, or a transactional outbox. If the Slack method does not guarantee idempotency for a specific request key, resending can still create a new side effect.

## Handling Slack responses by category

A reliable sender must distinguish explicit responses from unknown outcomes:

| Outcome | State to save | Handling |
|---|---|---|
| `chat.postMessage` returns `ok=true`, DB commits | `SENT` | Save `channel` and `ts`; do not resend a completed delivery |
| JSON `ok=false` due to `missing_scope`, `not_in_channel`, `channel_not_found` | `FAILED_PERMANENT` or awaiting-configuration state | Fix permissions/destination; do not retry unchanged payload |
| HTTP 429 with `Retry-After` | `RETRY_WAIT` | Wait for the duration Slack requested, then perform bounded retry |
| HTTP 5xx after request was sent | `UNKNOWN` or retry state with reconciliation | Assess likelihood Slack already processed it before retrying |
| Timeout or connection reset after sending | `UNKNOWN` | Reconcile or apply the chosen at-most/at-least-once policy |
| Error definitely before request was sent | `RETRY_WAIT` | Retry with backoff and limits |
| Slack returns `ok=true` but DB commit fails | `UNKNOWN` during recovery | Check for saved outcome if commit actually succeeded; otherwise reconcile Slack before resending |

For HTTP 429, honor `Retry-After` and do not block the worker with `Thread.sleep()`. For auth or payload errors, fix the root cause before resending. For timeouts and 5xx errors, do not assume Slack has not created the message.

## Java/Spring example handling unknown states

The gateway should return a meaningful outcome rather than just a `boolean`:

```java
public sealed interface SlackSendOutcome {
    record Sent(String channelId, String messageTs)
        implements SlackSendOutcome {}

    record Retryable(Instant retryAt, String errorCode)
        implements SlackSendOutcome {}

    record PermanentFailure(String errorCode)
        implements SlackSendOutcome {}

    record Unknown(String attemptId, String reason)
        implements SlackSendOutcome {}
}
```

Worker example:

```java
public void process(Delivery delivery) {
    Claim claim = repository.claim(delivery.id(), workerId);
    if (!claim.acquired()) {
        return;
    }

    String attemptId = UUID.randomUUID().toString();
    try {
        ChatPostMessageResponse response = slackGateway.post(delivery);

        if (response.isOk()) {
            repository.markSent(
                delivery.id(), claim.leaseToken(),
                response.getChannel(), response.getTs(), attemptId
            );
        } else {
            repository.recordApiFailure(
                delivery.id(), claim.leaseToken(), response.getError(), attemptId
            );
        }
    } catch (IOException e) {
        repository.markUnknown(
            delivery.id(), claim.leaseToken(), attemptId, "IO_OUTCOME_UNKNOWN"
        );
    }
}
```

This is a simplified state-flow example. In production, catch and classify `SlackApiException`, handle HTTP 429/`Retry-After`, database write failures, and response parsing errors. If the database is also failing, `markUnknown` may fail; leases and overdue `SENDING` states must be transitioned to `UNKNOWN` by the recovery job. `leaseToken` or a fencing version prevents an old worker from overwriting a new worker's outcome, but does not prevent Slack from having already received the old request.

Do not hold a database transaction open across `slackGateway.post`. Claiming and recording the outcome should be separate short transactions. If `markSent` encounters a database connection error, query the record by delivery ID before attempting to resend to check whether the previous commit actually failed or only its acknowledgement was lost.

## Placing correlation references to support reconciliation

A correlation reference should remain stable across all attempts of the same delivery, e.g., `evt-7f2a...`. This reference is not a token, contains no personal data, and grants no access. It can be stored in the database and attached to the message in a way consistent with content policies.

If placed in text, choose an unobtrusive location such as a context block or a small reference line. If using message metadata, verify the Slack method, schema, and metadata access permissions per current documentation. Do not assume all message search tools can query metadata.

During reconciliation, matching `event_id` alone is insufficient if the same event intentionally sends multiple notification types. The reconciliation key should include workspace, channel, event ID, notification kind, and version. If a single message cannot be uniquely identified, do not automatically pick the nearest message and mark `SENT`.

## Reducing the impact of duplicates at the business level

When policy chooses at-least-once, duplicates can still occur. Their impact can be reduced by:

- Using stable titles and references so recipients recognize messages belonging to the same event.
- Updating an existing message with `chat.update` once `channel`/`ts` are saved, instead of always creating a new message for every status update.
- Placing subsequent updates in the same thread using `thread_ts` of the root message.
- Avoiding `@here` or `@channel` mentions on every retry; broad mentions can trigger repeated push notifications.
- Categorizing alert types and severities; only retry critical alerts per policy.
- Monitoring duplicate rates and `UNKNOWN` delivery counts to tune timeouts, leases, and reconciliation workflows.

`chat.update` cannot be used if the application does not yet know the timestamp of the created message. This is why the response must be saved immediately upon receipt and reconciliation is needed when the save step is interrupted.

## Test matrix for deduplication limits

Tests must reproduce interruption points between the Slack side effect and local persistence, not just two concurrent calls inside one JVM.

| Scenario | Expected result |
|---|---|
| Two threads process the same event in one JVM | Local guard can reduce concurrent execution; database remains the durable source of truth |
| Two instances claim the same delivery | Only one atomic claim succeeds |
| Restart while delivery is still `PENDING` | Another worker can resume processing |
| Restart while delivery is `SENDING` and before/around calling Slack | Transition to `UNKNOWN`/reconcile; do not infer solely from lease |
| Slack creates message, but response is lost | Record `UNKNOWN`; reconcile before deciding to retry |
| Slack returns `ok=true`, DB commits `SENT` | Subsequent run sees `SENT` and does not resend |
| Slack returns `ok=true`, DB save fails | Do not assume send failed; recover via reconciliation or chosen policy |
| DB commit succeeds, but client loses acknowledgement | Re-read record by delivery ID before calling Slack again |
| Lease expires while old request is still running | New worker must not treat expired lease as proof the old request caused no side effect |
| Slack returns `ok=false` due to permissions | Do not auto-retry with the same token/target |
| Slack returns HTTP 429 | Honor `Retry-After` and schedule retry |
| At-most-once configured for notification type | `UNKNOWN` is not auto-resent; metric emitted for potential loss |
| At-least-once configured for critical alert | Retry per policy; duplicates identifiable via correlation reference |

Use test hooks or a fake gateway to simulate Slack having created the message while the worker throws an exception before saving `SENT`. For integration tests, use a staging workspace and test messages; do not intentionally generate duplicates in production channels.

## Deduplication design checklist

- [ ] Stable event ID and delivery key including workspace, notification kind, and target.
- [ ] Send intent persisted durably before worker processing.
- [ ] Unique constraint prevents creating duplicate delivery records.
- [ ] Workers claim via atomic operations and bounded leases.
- [ ] Do not treat `ConcurrentHashMap` or local locks as the source of truth.
- [ ] Do not treat Redis locks or leases as an exactly-once side-effect guarantee.
- [ ] Persist `SENT`, `channel`, and `ts` immediately after an `ok=true` response.
- [ ] Distinguish `FAILED` from `UNKNOWN`.
- [ ] Recovery workers do not automatically resend all overdue `SENDING` records.
- [ ] Reconciliation via correlation reference is available where feasible.
- [ ] At-most-once or at-least-once policy selected per alert type.
- [ ] Honor `Retry-After`; do not retry permission errors or unchanged invalid payloads.
- [ ] Metrics exist for duplicates, `UNKNOWN`, expired leases, and outcome persistence errors.
- [ ] Do not log tokens, webhook URLs, or sensitive data in references/logs.

## Conclusion

Local deduplication only reduces concurrent processing within a single process; it does not survive restarts, coordinate across instances, or bridge the gap after Slack creates a message before the database persists the outcome. Unique constraints and transactional outbox protect the send intent, while locks and leases coordinate workers; none of these mechanisms by themselves guarantee exactly-once Slack side effects. Persist deliveries durably, distinguish `SENT`, `FAILED`, and `UNKNOWN`, reconcile using correlation references where possible, and explicitly choose at-most-once or at-least-once according to notification criticality.
