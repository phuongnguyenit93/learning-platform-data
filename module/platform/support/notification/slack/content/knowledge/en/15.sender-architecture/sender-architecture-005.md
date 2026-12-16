# Pending, Sending, Sent, Failed, and Expired States

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application should not fire every alert directly in the business flow and forget the result. Slack can be slow, impose rate limits, reject permissions, or be temporarily unavailable. A reliable sender must persist the state of each notification to know which ones are pending, currently being processed by a worker, successfully delivered, failed, or expired.

A state model lets workers retry under control, lets operations look up failure causes, and prevents the system from sending stale alerts that no longer hold value. Database states reflect the application-managed delivery workflow; they are not Slack-provided message states.

## The five primary states

| Status | Meaning | May it continue sending? |
| --- | --- | --- |
| `PENDING` | Notification saved and waiting for its turn or retry time | Yes, once `next_attempt_at` arrives and before expiration |
| `SENDING` | A worker has acquired processing ownership and is calling Incoming Webhook or Slack Web API | Only the worker owning the send attempt may update the result |
| `SENT` | Slack confirmed accepting the notification; application saved the delivery result | Do not resend automatically |
| `FAILED` | Non-retryable error, or maximum attempts exhausted per policy | Do not auto-resend; requires configuration fix or controlled replay |
| `EXPIRED` | Delivery deadline passed before a new send attempt started | Do not send anymore; notification lost business value per policy |

`PENDING` and `SENDING` are active states. `SENT`, `FAILED`, and `EXPIRED` are terminal states for a delivery record. A transient error does not necessarily put a notification into `FAILED`: if retries remain, the worker returns the record to `PENDING` with the next retry timestamp.

## Lifecycle and state transitions

Typical flow:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Save notification
    PENDING --> SENDING: Worker claims
    PENDING --> EXPIRED: Expired before sending
    SENDING --> SENT: Slack confirms success
    SENDING --> PENDING: Transient error, retries left and not expired
    SENDING --> FAILED: Permanent error or retries exhausted
    SENDING --> EXPIRED: Attempt ended, deadline passed
```

State transition rules:

- Creating a notification in the database starts it in `PENDING`.
- Workers only claim `PENDING` records whose `next_attempt_at` has arrived and have not expired.
- The worker transitions to `SENDING` before calling Slack, recording the attempt and lease.
- If Slack confirms success, store `SENT`, send timestamp, and `ts` if returned by the API.
- If the error is retryable, compute `next_attempt_at` and transition back to `PENDING`.
- If the error is non-retryable or attempts are exhausted, transition to `FAILED` and store a sanitized error code.
- If the deadline arrives before starting a new send attempt, transition to `EXPIRED`.

If a request started before the deadline and Slack confirms success after the deadline, still record `SENT`: Slack actually accepted the notification. `EXPIRED` means the application decided not to start another send attempt because the deadline elapsed; never use it to mask an uncertain delivery outcome.

## Distinguishing transient and permanent errors

Retry decisions depend on the root cause of an error, not merely whether an exception occurred:

| Error or signal | Classification | Action and next state |
| --- | --- | --- |
| HTTP `429` from Slack | Transient, rate-limited | Read `Retry-After`; if next attempt falls before deadline, set `PENDING` |
| HTTP `5xx` | Typically transient | Backoff with jitter; set `PENDING` if attempts remain |
| Timeout or network error | Transient, but outcome may be unknown | Mark outcome unknown and reconcile/apply duplicate policy before retrying |
| `invalid_payload`, `no_text` | Data error | Fix payload; typically transition to `FAILED` |
| `missing_scope` | Permission/configuration error | Grant scope and reinstall app; do not retry continuously |
| `channel_not_found`, `not_in_channel` | Route or membership error | Verify channel ID, workspace, and membership; do not retry blindly |
| `invalid_auth`, `token_revoked` | Invalid credential | Stop sending for that installation, fix OAuth/secret; transition to `FAILED` or hold per policy |
| Exhausted attempts | Retry budget depleted | Transition to `FAILED` and emit operational signal |
| Deadline elapsed before next attempt | No longer valuable to send | Transition to `EXPIRED` |

With the Web API, Slack responses often carry `ok=false` and `error` for business-level error classification. With Incoming Webhooks, inspect both HTTP status and response body—for example, only HTTP `200` with body `ok` counts as success. Network errors or timeouts can occur after Slack already accepted the request; it cannot be assumed with certainty that the message was not posted.

## Data to store per notification

A notification table can include the following columns:

| Column | Meaning |
| --- | --- |
| `id` | Internal ID of the notification |
| `deduplication_key` | Business key preventing duplicate records for the same event |
| `status` | One of `PENDING`, `SENDING`, `SENT`, `FAILED`, `EXPIRED` |
| `route_key` | Selected logical destination, e.g., `production-critical` |
| `team_id`, `channel_id` | Verified target workspace and conversation |
| `payload` | Prepared content to send, excluding credentials |
| `attempt_count`, `max_attempts` | Attempts made and retry limit |
| `next_attempt_at` | Earliest time next attempt is permitted |
| `expires_at` | Final deadline for starting a new send attempt |
| `locked_by`, `locked_until`, `attempt_id` | Lease info for coordinating multiple workers |
| `sent_at`, `slack_message_ts` | Success timestamp and Slack message timestamp if available |
| `last_error_code`, `last_error_at` | Most recent failure cause, stripped of sensitive data |
| `created_at`, `updated_at` | Record creation and update timestamps |

Abbreviated PostgreSQL DDL example:

```sql
CREATE TABLE slack_notification (
    id UUID PRIMARY KEY,
    deduplication_key VARCHAR(200) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    route_key VARCHAR(100) NOT NULL,
    team_id VARCHAR(80),
    channel_id VARCHAR(80),
    payload JSONB NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 5,
    next_attempt_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    locked_by VARCHAR(120),
    locked_until TIMESTAMPTZ,
    attempt_id UUID,
    sent_at TIMESTAMPTZ,
    slack_message_ts VARCHAR(40),
    last_error_code VARCHAR(120),
    last_error_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    CHECK (status IN ('PENDING', 'SENDING', 'SENT', 'FAILED', 'EXPIRED'))
);
```

This DDL is a starting template. Depending on the system, individual attempts can be separated into a `slack_notification_attempt` table storing attempt IDs, start/end times, HTTP statuses, error codes, and latency. Never store bot tokens, Incoming Webhook URLs, or signing secrets in the payload or notification table.

## Persisting notifications before sending

If business logic updates the database and immediately calls Slack, the business data might commit while the application crashes before sending. The transactional outbox pattern closes that gap:

1. Within the same business transaction, save the business change and a notification/outbox record in `PENDING` status.
2. Commit the transaction.
3. A background worker reads due records and claims each one.
4. The worker sends via Slack and updates the status.

This ensures events requiring notification are never lost merely because a process stops between the transaction and the send call. Do not hold a database transaction open while waiting for an HTTP call to Slack; network calls should occur after the worker claims and commits its lease.

Example of saving an outbox record in Spring:

```java
@Transactional
public void recordIncident(Incident incident) {
    incidentRepository.save(incident);

    SlackNotification notification = SlackNotification.pending(
        UUID.randomUUID(),
        "incident:" + incident.getId() + ":opened",
        "production-critical",
        incident.toSlackPayload(),
        clock.instant().plus(Duration.ofMinutes(30)));

    notificationRepository.save(notification);
}
```

`SlackNotification.pending(...)` is an internal factory. A unique `deduplication_key` prevents the same business event from producing multiple records due to repeated requests. If an incident has multiple updates to deliver, each event type/version needs a distinct key, such as `incidentId + eventType + version`.

## Claiming records safely with multiple workers

Multiple application instances may run the dispatcher concurrently. If each worker simply reads `PENDING` and then updates, two workers can pick the same notification and send duplicates. An atomic claim operation using transactions, row locks, or optimistic locking is required.

PostgreSQL example using `FOR UPDATE SKIP LOCKED` to claim one due record:

```sql
WITH candidate AS (
    SELECT id
    FROM slack_notification
    WHERE status = 'PENDING'
      AND next_attempt_at <= now()
      AND expires_at > now()
    ORDER BY next_attempt_at, created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE slack_notification n
SET status = 'SENDING',
    attempt_count = attempt_count + 1,
    locked_by = :worker_id,
    locked_until = now() + interval '90 seconds',
    attempt_id = :attempt_id,
    updated_at = now()
FROM candidate
WHERE n.id = candidate.id
RETURNING n.*;
```

Run the claim inside a short transaction and commit before calling Slack. `locked_until` must exceed the send request timeout plus a safety margin. For long-running tasks, the worker must renew the lease. When writing the result, check both `id` and `attempt_id` (or version) so a stale worker cannot overwrite a newer attempt's outcome.

Before claiming, a cleanup task can move `PENDING` records past `expires_at` to `EXPIRED`. The `expires_at > now()` condition in the claim query also guarantees workers never start a new send attempt for an expired record.

## Worker sending and updating state

The worker executes steps in order:

1. Claim a notification and transition it to `SENDING`.
2. Perform final validation on deadline, route, installation, and payload.
3. Call the Slack adapter synchronously or asynchronously according to application architecture.
4. On success, update to `SENT`, `sent_at`, and `slack_message_ts`.
5. On transient failure, compute the next retry timestamp and return to `PENDING`.
6. On permanent failure or exhausted retry budget, update to `FAILED`.

Abbreviated logic example:

```java
public void deliver(ClaimedNotification item) {
    try {
        DeliveryReceipt receipt = slackSender.send(item.routeKey(), item.payload());

        notificationRepository.markSent(
            item.id(),
            item.attemptId(),
            clock.instant(),
            receipt.messageTs());
    } catch (SlackRateLimitedException e) {
        scheduleRetry(item, e.retryAfter());
    } catch (SlackTemporaryException e) {
        scheduleRetry(item, backoff.nextDelay(item.attemptCount()));
    } catch (SlackPermanentException e) {
        notificationRepository.markFailed(
            item.id(), item.attemptId(), sanitize(e.code()));
    }
}
```

`slackSender`, `backoff`, and repository methods are internal components. In real implementations, catch transport errors, SDK exceptions, and `ok=false` responses alike; never let an unclassified exception strand a record in `SENDING`. Updates must verify the current `attempt_id` so a worker that lost its lease cannot overwrite newer state.

## Retries and expiration deadlines

When an error is retryable, the worker computes `next_attempt_at` using exponential backoff with jitter or Slack's `Retry-After`. Basic formula example:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^{n-1}) + jitter
\]

For HTTP `429`, `Retry-After` is the wait duration requested by Slack; never retry earlier than that time. For retryable `5xx` or network errors, use bounded backoff with jitter so workers do not all hammer Slack simultaneously after an outage.

Before returning a transient failure to `PENDING`, check:

- `attempt_count` is still below `max_attempts`.
- `next_attempt_at` falls before `expires_at`.
- Route and credentials remain valid, or a proper configuration-wait mechanism exists.

If the retry budget is exhausted, move to `FAILED`. If the next attempt cannot start before the deadline, move to `EXPIRED` per business policy. Do not keep records in `PENDING` forever once they lose value, as doing so bloats the queue and obscures true operational status.

For example, a build-succeeded alert might expire after 30 minutes because the information is no longer useful; a production incident alert may have a longer TTL or be configured not to expire. TTLs must reflect the business value of each notification rather than applying one uniform value across all alert types.

## Handling worker crashes while in `SENDING`

A worker can crash after claiming but before sending, or after Slack received the message but before the database was updated. The lease (`locked_until`) detects abandoned `SENDING` records, yet it does not prove whether the Slack request was sent.

When a lease expires:

- If there is evidence the request never started, the record can return to `PENDING` or move to `EXPIRED` depending on the deadline.
- If it is known Slack rejected the request before creating a message, classify the error and retry per policy.
- If the outcome is unknown due to a timeout or crash after sending, record `OUTCOME_UNKNOWN` in attempt/error metadata and reconcile before resending.

If a system chooses to automatically reset all expired leases to `PENDING`, it is accepting at-least-once delivery and duplicate risk. Neither the Slack Web API nor Incoming Webhooks provide a general idempotency key guaranteeing an alert appears strictly once. Communicate this trade-off clearly to stakeholders, include a correlation ID in messages, and have duplicate detection/reconciliation mechanisms.

Never mark `SENT` simply because a request was dispatched; require a successful response or other confirmation evidence. Nor should an unknown-outcome request be marked `EXPIRED` just to close the record. Depending on the system's state model, you can keep `SENDING` during reconciliation or move to `FAILED` with code `OUTCOME_UNKNOWN` to require manual review.

## State observability and operations

Operational dashboards or logs should surface:

- Number of `PENDING` records and age of the oldest waiting record.
- Number of `SENDING` records alongside expired leases.
- Rates of `SENT`, `FAILED`, and `EXPIRED` by route key and alert type.
- Average retry count and errors for `429`, `5xx`, `missing_scope`, `not_in_channel`, and revoked tokens.
- Latency from notification creation to Slack confirmation.
- Count of `OUTCOME_UNKNOWN` results needing reconciliation.

Logs should contain notification ID, correlation ID, route key, attempt ID, prior/new status, and sanitized error code. Never log bot tokens, Incoming Webhook URLs, or payloads containing sensitive data. Metric labels must stay low-cardinality; never use notification ID as a metric label.

Operational actions such as manual retries, replaying `FAILED` records, or extending TTLs must be audited. When replaying, create a new attempt and record the operator and reason; never edit past attempt history to pretend the first attempt never happened.

## Testing the state machine

Test state transitions with unit tests and repository integration tests. Key scenarios:

| Scenario | Expected outcome |
| --- | --- |
| Create new notification | Status is `PENDING` with deadline and retry policy |
| Worker claims due record | Transitions to `SENDING`, increments attempt, sets lease |
| Slack confirms success | Transitions to `SENT`, saves `sent_at` and `ts` if present |
| Slack returns HTTP `429` | Returns to `PENDING` with `next_attempt_at` per `Retry-After` |
| Transient error with retry budget left | Returns to `PENDING` with backoff and jitter |
| Permanent payload or permission error | Transitions to `FAILED`, does not retry continuously |
| `max_attempts` exhausted | Transitions to `FAILED` |
| Deadline passes before next attempt | Transitions to `EXPIRED`, worker does not claim |
| Worker crashes before calling Slack | Lease expires and record recovers per policy |
| Worker crashes after Slack receives request | Marks unknown outcome and reconciles/applies duplicate policy |
| Two workers poll simultaneously | Only one worker claims the same record |
| Stale worker responds after losing lease | Old `attempt_id` cannot overwrite newer attempt |
| Same event written twice | Unique deduplication key prevents creating two notifications |

Use a fake clock in unit tests to verify deadlines and backoff without waiting in real time. Repository tests against PostgreSQL or a compatible database must verify `FOR UPDATE SKIP LOCKED`, concurrent claims, and transaction boundaries. Integration tests with a test Slack workspace confirm the sender returns proper receipts and classifies real responses.

## Design principles

- Persist notifications before sending; use a transactional outbox when notifications are tied to business transactions.
- Use `PENDING`, `SENDING`, `SENT`, `FAILED`, and `EXPIRED` with disciplined state transitions.
- Claim only due, unexpired records; use locks/leases to coordinate multiple workers.
- Retry transient errors per `Retry-After` or jittered backoff; do not blindly retry configuration errors.
- Align deadlines with business value; expired notifications must not start new send attempts.
- Store attempts, correlation IDs, routes, and error codes; never store or log credentials.
- Distinguish `SENT` from dispatched requests with unknown outcomes; never claim exactly-once delivery.
- Audit replay operations and ensure stale workers cannot overwrite newer state.

Managing notification lifecycles through explicit states enables a Java/Spring Slack sender to operate reliably amidst multiple workers, rate limits, network errors, and deadlines. When status, retry budgets, leases, and expiration deadlines are persisted consistently, operations teams know which alerts reached Slack, which require attention, and which should no longer be sent.
