# Task Ownership, Leases, and Preventing Concurrent Worker Processing

In a Slack notification system running across multiple Java/Spring instances, multiple workers can read the same queue simultaneously and observe the same pending task. Without an ownership coordination mechanism, two workers might send the same alert, update the same message, or overwrite each other's outcomes. When a worker hangs or crashes abruptly, the system also needs a way to reclaim ownership so another worker can resume.

In `SUPPORT_NOTIFICATION_SLACK`, each delivery task needs at most one owner at a time, an ownership expiration time (lease), and ownership verification before renewing or persisting outcomes. Leases allow recovery when workers die; fencing tokens stop stale workers from writing data after ownership has transferred to a new worker. These mechanisms must be combined with idempotent handling and orchestration of Slack side effects, because Slack has no built-in awareness of application leases.

## 1. The problem when multiple workers process concurrently

Suppose three replicas of a Spring Boot application run a scheduled dispatcher. Each replica queries notification jobs with `status = 'PENDING'`. If they read the same list before updating status, the same job can be sent multiple times.

Common failure modes include:

- **Duplicate sends:** two workers call `chat.postMessage` for the same `eventId`, producing two identical messages in the channel.
- **Status overwrites:** worker A runs slowly, worker B finishes and writes `SENT`, and then A writes `RETRY_WAIT` based on an older outcome.
- **Lost ownership without knowing:** a worker pauses for a long time, its lease expires, another worker picks up the job, and the old worker resumes unaware that ownership moved.
- **Long-held locks:** a worker opens a transaction and holds row locks while waiting on Slack HTTP calls, degrading throughput and causing database contention.
- **Stuck jobs:** a worker dies mid-processing, leaving status as `PROCESSING` with no mechanism for another worker to take over.

These problems cannot be solved with `synchronized` or in-memory locks inside a single JVM. Those locks are not shared across replicas and vanish on process restart. A shared coordination source is required—typically a database or a message broker supporting visibility timeouts/consumer ownership.

## 2. Core concepts: owner, lease, and fencing token

| Concept | Meaning | Purpose |
| --- | --- | --- |
| `workerId` | Identifier of the worker instance or process | Observe which worker is running |
| `leaseOwner` / `claimId` | Unique identifier for a single job-claim acquisition | Verify the exact active claim holding ownership |
| `leaseUntil` | Timestamp when ownership expires | Allow reclaiming jobs when a worker stops renewing |
| `fencingToken` | Monotonically increasing number incremented on every reclaim | Distinguish newer owners from stale claims |
| `attempts` | Number of times the job has been claimed for processing | Cap retries and spot repeatedly failing jobs |
| `heartbeat` | Operation extending the lease while the worker remains active | Retain ownership during long-running work |

`workerId` must not be the sole condition for verifying ownership. A single process can handle many jobs, or the same job can be reclaimed by the very same process after a timeout. Generate a fresh `claimId` (such as a UUID) for every job acquisition and enforce it alongside `fencingToken` in every renewal and completion operation.

A lease grants time-bounded processing ownership, not a permanent lock. The worker must prove it still holds the lease via heartbeats or conditional updates. Once a lease expires, another worker may claim the job. Fencing tokens distinguish old ownership from new ownership even if a stale worker suddenly wakes up.

## 3. Notification job state model

A minimal state machine can consist of:

```text
PENDING -> PROCESSING -> SENT
                  |    -> RETRY_WAIT -> PROCESSING
                  |    -> DEAD
                  |    -> UNKNOWN
```

State meanings:

| Status | Meaning |
| --- | --- |
| `PENDING` | New job, not yet claimed by a worker |
| `PROCESSING` | An active claim currently holds a lease and processes the job |
| `RETRY_WAIT` | Retryable error; waiting until `nextAttemptAt` |
| `SENT` | Slack accepted the request based on API response evidence |
| `UNKNOWN` | Uncertain whether Slack processed the request, e.g., timeout after sending |
| `DEAD` | Exhausted attempts or hit an error needing manual intervention |

Only reprocessable statuses (`PENDING`, `RETRY_WAIT`) or `PROCESSING` rows with expired leases are eligible for claiming. Never reclaim `SENT` or `DEAD` jobs as normal work. `UNKNOWN` requires an explicit policy: reconcile, accept duplicate risk, or route to a manual review queue.

A job table can store the following fields:

```sql
CREATE TABLE notification_job (
    id UUID PRIMARY KEY,
    event_id VARCHAR(160) NOT NULL UNIQUE,
    channel_id VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 8,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    lease_owner UUID,
    lease_until TIMESTAMPTZ,
    fencing_token BIGINT NOT NULL DEFAULT 0,
    worker_id VARCHAR(120),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at TIMESTAMPTZ,
    slack_message_ts VARCHAR(40),
    last_error TEXT
);

CREATE INDEX idx_notification_job_claim
    ON notification_job (status, next_attempt_at, created_at);
```

A unique `event_id` prevents creating multiple jobs for the same business event. `lease_owner` is the UUID of the specific claim; `worker_id` is purely diagnostic. `fencing_token` increments each time ownership is reassigned. In PostgreSQL, use `TIMESTAMPTZ` for timezone-safe lease comparisons.

## 4. Atomic job claiming with `FOR UPDATE SKIP LOCKED`

When multiple workers poll a PostgreSQL database, batches can be claimed via `FOR UPDATE SKIP LOCKED`. The query locks selected rows within a short transaction; other workers skip locked rows and pick different jobs.

Example batch claim:

```sql
WITH candidates AS (
    SELECT id
    FROM notification_job
    WHERE (
        status IN ('PENDING', 'RETRY_WAIT')
        AND next_attempt_at <= clock_timestamp()
    ) OR (
        status = 'PROCESSING'
        AND lease_until < clock_timestamp()
    )
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE notification_job AS job
SET status = 'PROCESSING',
    lease_owner = gen_random_uuid(),
    lease_until = clock_timestamp() + (:lease_seconds * INTERVAL '1 second'),
    fencing_token = job.fencing_token + 1,
    worker_id = :worker_id,
    attempts = job.attempts + 1,
    updated_at = clock_timestamp()
FROM candidates
WHERE job.id = candidates.id
RETURNING job.*;
```

The claim transaction should commit immediately after receiving the rows. Once committed, the worker has its own `lease_owner`, `lease_until`, and `fencing_token` to proceed. Never hold transactions or row locks open across Slack HTTP calls.

`gen_random_uuid()` is available in modern PostgreSQL setups with suitable extensions/configuration. If unavailable in your environment, generate claim UUIDs in the application and pass them into SQL. In batch claims, each job needs its own claim ID; never share one claim ID across every row in a batch.

Reclaiming `PROCESSING` jobs is valid only after the lease has expired. Use the database clock (`clock_timestamp()`) for comparisons and extensions to avoid clock skew across worker hosts. PostgreSQL's `CURRENT_TIMESTAMP` stays fixed at transaction start; while fine for short transactions, actual wall-clock database time is better suited for heartbeats and leases.

## 5. Lifecycle of worker processing

A worker should process a job in these steps:

1. Open a short transaction, claim the job, and receive `claimId`, `fencingToken`, and `leaseUntil`.
2. Commit the claim transaction to release row locks.
3. Validate the payload, build the message, and execute work outside database transactions.
4. During long-running work, send heartbeats to renew the lease conditioned on owner and fencing token.
5. Once an outcome is received, update status via compare-and-set only if the claim remains valid.
6. If the update affects 0 rows, ownership was lost; abandon further state writes and do not attempt to reclaim using the stale claim.

```mermaid
sequenceDiagram
    participant W1 as Worker A
    participant DB as Shared database
    participant W2 as Worker B
    W1->>DB: Claim job, token=7, lease
    DB-->>W1: PROCESSING
    W1->>DB: Commit claim
    Note over W1: Process outside transaction
    W1->>DB: Heartbeat token=7
    DB-->>W1: Lease renewed
    Note over W1,DB: If heartbeat stops and lease expires
    W2->>DB: Claim expired-lease job
    DB-->>W2: PROCESSING, token=8
    W1->>DB: Complete token=7
    DB-->>W1: 0 rows; ownership lost
    W2->>DB: Complete token=8
    DB-->>W2: 1 row; SENT
```

Worker A may still be running after Worker B reclaims the job. Fencing tokens ensure A's completion update cannot alter the record assigned to B.

## 6. Conditional lease renewal via heartbeats

If a job can take longer than the initial lease, the worker needs periodic heartbeats. For instance, a 60-second lease might be renewed every 15–20 seconds. Actual intervals depend on processing duration, HTTP timeouts, and potential JVM pauses.

Example renewal SQL:

```sql
UPDATE notification_job
SET lease_until = clock_timestamp() + INTERVAL '60 seconds',
    updated_at = clock_timestamp()
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :claim_id
  AND fencing_token = :fencing_token
  AND lease_until > clock_timestamp();
```

If the statement updates one row, the lease is extended. If 0 rows are updated, the job no longer belongs to this claim, the lease expired, or the state already transitioned. The worker must abort side effects if possible, and at minimum never write outcomes using the old claim.

Do not allow a worker to renew an expired lease simply because no other worker appears to have reclaimed it yet. Once a lease expires, old ownership is invalid; another transaction may already be claiming the job. Resuming must go through a fresh claim acquiring a new fencing token.

Heartbeats should run independently of threads that can block on long HTTP calls. Set HTTP timeouts shorter than the lease, or renew leases while requests are in flight. Avoid spawning an unbounded heartbeat thread per job; use a properly sized scheduler/executor and monitor heartbeat failures.

## 7. Fencing tokens prevent stale workers from overwriting

Lease expiration does not automatically terminate threads or JVMs. An old worker might pause during GC, lose database connectivity, or hang on an HTTP call, then resume after another worker takes over. Checking only `workerId` could let the stale worker overwrite the newer worker's state.

A fencing token is an integer incremented on every claim. For example:

- Worker A claims the job with token `7`.
- Worker A's lease expires.
- Worker B claims the same job and receives token `8`.
- Any update from A carrying token `7` is rejected because the current token is `8`.

Use the same conditions on completion:

```sql
UPDATE notification_job
SET status = 'SENT',
    sent_at = clock_timestamp(),
    slack_message_ts = :message_ts,
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = clock_timestamp()
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :claim_id
  AND fencing_token = :fencing_token
  AND lease_until > clock_timestamp();
```

If `rowCount = 1`, the current claim still holds write ownership. If `rowCount = 0`, the worker lost ownership or the lease expired; never mark the job `SENT` with an unconditional update.

Fencing tokens must be checked at the target resource receiving the operation. A database can check its own token. An external system is protected only if it also accepts and rejects stale tokens. The Slack Web API does not accept custom fencing tokens on `chat.postMessage` or `chat.update`, so tokens alone cannot stop an old HTTP request that already left the application from arriving late at Slack. This is a critical limitation that must be addressed in the delivery architecture.

## 8. Decoupling job ownership from Slack side effects

Leases and fencing tokens protect notification job updates in the database. They cannot recall an already-sent Slack request. For example, Worker A holds lease token 7, sends `chat.update`, and pauses; its lease expires, Worker B acquires token 8 and updates the message to `SENT`; A's delayed request may reach Slack last and overwrite newer content with an older snapshot.

To mitigate this:

- **Serialize by message key:** route all operations for the same `channelId + messageTs` or `taskId` through a single dispatcher/partition at a time.
- **Read latest snapshot before publishing:** do not send stale in-memory payloads; re-read current state and skip events with versions lower than `lastPublishedVersion`.
- **Use a stable parent message:** for progress updates, prefer `chat.update` on a single root message rather than posting separate messages for each update.
- **Preserve outbox order:** store `taskVersion` or `eventSequence`, publish in order, and prevent older updates from overtaking newer ones on retries.
- **Do not assume event IDs automatically deduplicate Slack:** event IDs assist application tracing, yet Slack does not automatically deduplicate every `chat.postMessage` merely because payloads share an ID.

With `chat.postMessage`, timeouts leave the application uncertain whether Slack created the message; retries risk duplicates. Store event IDs, `UNKNOWN` status, and attempt history for reconciliation. With `chat.update`, retrying with the latest snapshot usually replaces the same message with the same content, though late-arriving stale requests can still overwrite; hence serialized publishing remains necessary.

If business requirements demand zero side effects from expired-lease workers, a single serialized sender component close to the Slack adapter—or downstream support for true fencing/idempotency—is required. Database leases alone cannot provide absolute guarantees for external systems that do not participate in the fencing protocol.

## 9. Error handling, retries, and dead-lettering

When a worker fails, only the current owner may move the job to retry or dead-letter states:

```sql
UPDATE notification_job
SET status = CASE
        WHEN attempts >= max_attempts THEN 'DEAD'
        ELSE 'RETRY_WAIT'
    END,
    next_attempt_at = :next_attempt_at,
    last_error = :safe_error,
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = clock_timestamp()
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :claim_id
  AND fencing_token = :fencing_token
  AND lease_until > clock_timestamp();
```

`next_attempt_at` should be computed by error type:

| Error | Handling |
| --- | --- |
| HTTP 429 | Honor `Retry-After`; do not reclaim before that time |
| HTTP 5xx or transient network error | Bounded exponential backoff with jitter |
| `missing_scope`, `invalid_auth` | Stop automatic retries or cap very low; require credential/scope fix |
| `channel_not_found`, `not_in_channel` | Verify route and membership; do not retry continuously on broken config |
| Invalid payload | Move to `DEAD` or data-repair state |
| Timeout after sending | Mark `UNKNOWN` or retry per policy accounting for duplicate risk |

When a worker dies, the lease expires and the job can be reclaimed. Increment `attempts` on every claim so repeated worker crashes count against the cap. Jobs exhausting attempts move to `DEAD` and require dashboards or controlled replay workflows after fixing the root cause.

Never store tokens, webhook URLs, or full sensitive payloads in `last_error`. Log Slack error codes, HTTP statuses, event IDs, claim IDs, and fencing tokens for investigation.

## 10. Integrating with a Spring Boot worker

A Spring dispatcher can use `@Scheduled` for polling, even though all replicas run the scheduler concurrently. That works safely as long as database claims are atomic and workers always verify ownership via claim ID/token.

Illustrative code skeleton:

```java
@Component
public class NotificationDispatcher {
    private final NotificationJobRepository jobs;
    private final SlackNotificationAdapter slack;
    private final String workerId = UUID.randomUUID().toString();

    @Scheduled(fixedDelayString = "${notification.poll-delay:1000}")
    public void poll() {
        List<ClaimedJob> batch = jobs.claimBatch(workerId, 20, 60);

        for (ClaimedJob job : batch) {
            process(job);
        }
    }

    private void process(ClaimedJob job) {
        if (!jobs.renewLease(job)) {
            return;
        }

        try {
            SlackSendResult result = slack.send(job.toNotification());
            boolean completed = jobs.markSentIfOwned(job, result.messageTs());
            if (!completed) {
                // Claim is no longer valid; do not write status with stale owner.
                log.warn("Lost notification job ownership: {}", job.id());
            }
        } catch (RetryableSlackException ex) {
            jobs.scheduleRetryIfOwned(job, retryAt(ex), safeCode(ex));
        } catch (NonRetryableSlackException ex) {
            jobs.markDeadIfOwned(job, safeCode(ex));
        }
    }
}
```

The repository methods in this example must execute conditional SQL for claim, heartbeat, and completion as shown in earlier sections. `workerId` is generated once per instance, while `ClaimedJob` must hold the unique `claimId` and `fencingToken` of that claim. Never treat `renewLease(job)` as a formality and proceed to call Slack if renewal fails; when a heartbeat fails, the worker must stop before initiating side effects.

This abbreviated `process` method assumes the send finishes within the current lease. For long or multi-step jobs, run periodic heartbeats during processing and abort if renewal fails; a single `renewLease` before sending does not replace continuous heartbeats.

In production implementations, avoid processing large batches sequentially if early leases might expire before reaching the last job. Pick appropriate batch sizes, use bounded concurrency, or claim per job. Even when running concurrently, preserve ordering per message key for jobs updating the same Slack message.

## 11. Lease duration and heartbeat strategy

A lease that is too short causes frequent premature reclaims under heavy load; a lease that is too long slows recovery when a worker crashes. Choose durations based on normal processing time, HTTP timeouts, and heartbeat intervals.

A practical starting point:

- Slack HTTP timeouts stay shorter than the lease duration.
- Heartbeats run at roughly one-third of the lease duration, with small jitter.
- Leases are renewed during long work and only while owner/token remain valid.
- If heartbeats fail or the database is unreachable long enough, the worker stops accepting new work and avoids starting new side effects.
- Graceful shutdown stops claiming new jobs and gives in-flight jobs a bounded window to complete; any unfinished ones let leases expire for another worker to take over.

Do not rely on local container clocks to determine leases. Use the database clock inside claim, heartbeat, and completion conditions. Host clocks should be synchronized at the infrastructure level, yet centralizing lease comparisons in the database minimizes cross-worker drift.

## 12. Testing concurrency and worker crashes

Tests must prove that one job never holds two valid claims simultaneously and that a stale worker cannot update state after losing its lease.

| Scenario | Expected outcome |
| --- | --- |
| Two workers claim simultaneously | Each job goes to at most one worker; the other skips locked rows |
| Worker A holds lease while Worker B polls | B cannot claim the job before lease expiration |
| Worker A dies while `PROCESSING` | After `leaseUntil`, Worker B can reclaim with a higher fencing token |
| Worker A resumes after B claimed | Heartbeats/completions with old token update 0 rows |
| Worker A renews with valid owner/token before expiry | Lease is extended |
| Worker A heartbeats after lease expired | Cannot renew using the stale claim |
| Worker A sends to Slack then loses lease before DB write | Cannot mark outcome with old owner; duplicate/UNKNOWN policy handled |
| Worker encounters 429 | Job transitions to `RETRY_WAIT` per `Retry-After` |
| Job exceeds `max_attempts` | Transitions to `DEAD` with safe error info |
| Two jobs update the same root message | Publisher serializes by message key, never sending older snapshot after newer one |
| Graceful shutdown | Worker stops claiming new work and releases or lets leases expire cleanly |

Use real PostgreSQL or Testcontainers to test `FOR UPDATE SKIP LOCKED`, transaction isolation, and row counts. Mock repositories cannot prove database lock contention behavior. Use barriers/latches in integration tests to force two workers to claim concurrently, then simulate a worker pausing past its lease and resuming.

## 13. Metrics and operations

Monitor ownership and leases to detect slow workers or stuck jobs:

- Counts of `PENDING`, `PROCESSING`, `RETRY_WAIT`, `UNKNOWN`, and `DEAD` jobs.
- Expired lease counts and job reclaim counts.
- Average/p95/p99 processing duration and heartbeat failure counts.
- Count of updates rejected due to stale fencing tokens.
- Jobs exceeding `max_attempts` and age of oldest unsent job.
- Rates of Slack 429s, 5xxs, scope errors, and channel errors.
- Detected duplicate rate or jobs transitioning to `UNKNOWN`.

Logs should include `jobId`, `eventId`, `workerId`, `claimId`, `fencingToken`, `attempt`, and `leaseUntil`. Never log tokens or webhook URLs. When expired-lease alerts spike, check JVM pauses/GC, HTTP latency, database latency, heartbeat schedulers, and batch sizes.

## 14. Principles to apply

- Use a database or broker as the shared coordinator; never use in-memory locks to coordinate across replicas.
- Claim jobs atomically in short transactions, then commit before calling Slack.
- Issue a distinct `claimId` per acquisition and increment `fencingToken` on every claim.
- Renew leases via conditional heartbeats; if a heartbeat fails, treat ownership as lost.
- Every completion/retry/dead-letter update must verify status, claim ID, fencing token, and active lease.
- Use the database clock for lease comparisons and configure fitting HTTP timeouts.
- Never hold row locks during Slack calls.
- Understand that fencing tokens protect the database; Slack does not validate these tokens, so side effects need serialized publishers and idempotency/reconciliation policies.
- Cap retries, honor `Retry-After`, and route unrecoverable failures to dead-letter handling.
- Test concurrency against a real database and monitor leases, heartbeats, reclaims, and stale workers.

When each claim has a clear owner, expiration deadline, and fencing token, multiple workers can share a queue without overwriting one another's job states. Leases enable crash recovery; conditional updates protect database state from stale workers; serialized publishers keep Slack side effects under control in multi-replica environments.
