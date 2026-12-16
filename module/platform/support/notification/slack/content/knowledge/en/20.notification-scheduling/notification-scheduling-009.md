# Managing Duplicate Schedules After Retries or Multi-Instance Scheduling

When a Slack notification system runs across multiple instances or must retry messages after transient errors, the same scheduled slot can be processed multiple times. If every retry creates a new schedule record, or each pod runs its own scheduler without shared claiming, recipients can receive multiple identical messages.

The durable approach is to separate four concepts: **recurring schedule**, **occurrence of a due schedule**, **delivery to each destination**, and **send attempt**. An occurrence is created only once via a database unique constraint. Each delivery can have multiple attempts, yet retries continue on that same delivery. Multiple instances coordinate work via transactions, row locks, or leases; the Slack API is called only after claiming the work and committing the claim state.

In the `SUPPORT_NOTIFICATION_SLACK` module, this model helps Java/Spring applications avoid duplicate sends during retries, restarts, autoscaling, or multiple pods running `@Scheduled`. This lesson also covers handling misfires, time zones, daylight saving time (DST), expired leases, and practical limits of exactly-once guarantees when sending to Slack.

## 1. Distinguishing Schedule, Occurrence, Delivery, and Attempt

These four entities have distinct lifecycles:

| Entity | Example | Role |
|---|---|---|
| Schedule | Send operations report daily at 08:00 | Recurrence rule and configuration |
| Occurrence | Run of the schedule on 2026-12-13 at 08:00 | One specific due run |
| Delivery | Send that occurrence to channel `OPS_REPORTS` | One specific target destination |
| Attempt | Second `chat.postMessage` call for the delivery | One send try to the provider |

Example: a schedule sends a daily report to two channels. The schedule creates one occurrence for that day. The occurrence creates two deliveries: one for `OPS_REPORTS`, one for `TEAM_SUPPORT`. If the first delivery encounters HTTP 429 and retries three times, it remains the exact same delivery with three attempts. Never create a new occurrence for each retry.

~~~mermaid
flowchart TD
    S[Schedule definition] --> O[One occurrence for a scheduled time]
    O --> D1[Delivery to OPS_REPORTS]
    O --> D2[Delivery to TEAM_SUPPORT]
    D1 --> A1[Attempt 1: HTTP 429]
    D1 --> A2[Attempt 2: accepted]
    D2 --> B1[Attempt 1: accepted]
~~~

If all four concepts are collapsed into a single `scheduled_notification` table, the system easily confuses a recurring run with a retry send. Retries can then create a new schedule, alter `next_run_at`, or resend for the same cycle.

Keep a stable identifier for each occurrence and delivery. Every retry of the same delivery must keep that same identifier; only `attempt_no`, status, and next retry timestamp change.

## 2. Why Can Multiple Instances Create Duplicate Schedules?

In Spring, a `@Scheduled` method runs on every application instance. If a deployment has four pods, each pod runs its own scheduler. A single cron expression does not mean only one pod executes.

For example:

- Pod A runs the report schedule at 08:00 and creates an occurrence.
- Pod B also runs the schedule at 08:00 and creates an identical occurrence.
- Pod C restarts, sees the schedule is still due because `next_run_at` has not updated yet, and creates another occurrence.
- A sending worker hits a transient failure, and its retry handler creates a new scheduled job instead of updating the existing delivery.

Common root causes:

| Cause | Consequence |
|---|---|
| `@Scheduled` runs on every replica | Multiple instances materialize the same schedule slot |
| Missing unique constraint for occurrences | Two transactions can insert identical records together |
| Updating `next_run_at` separated from inserting occurrence | A crash between the two operations causes schedules to be recreated or skipped |
| Retries create new occurrences | One schedule cycle yields multiple records and multiple messages |
| Lease expires while the old worker is still running | A new worker may send the same delivery |
| Unbounded catch-up scheduling | After downtime, many past cycles fire in a burst |
| Time zone or DST changes without explicit rules | A local clock slot can be skipped or executed twice |

This cannot all be solved with a `static` variable, `synchronized`, or `AtomicBoolean`. Those mechanisms only coordinate threads within a single JVM. Each pod has its own heap and locks.

## 3. Creating Stable Occurrence Keys

An occurrence needs a key identifying its logical run. A common approach combines the schedule ID with the resolved run timestamp:

- `schedule_id`: schedule identifier.
- `scheduled_for`: target time the occurrence is scheduled to run, stored as a UTC instant.
- `occurrence_key`: unique key formed from the schedule and schedule slot.

If a schedule runs at most once per instant, `schedule_id + scheduled_for` can serve as the unique key. If a schedule has versions or special DST policies, the key should reflect that policy.

For example:

~~~text
schedule_id = sched-ops-daily
scheduled_for = 2026-12-13T01:00:00Z
occurrence_key = sched-ops-daily:2026-12-13T01:00:00Z
~~~

Do not use the time the worker actually started processing as the occurrence key. If two pods start a few milliseconds apart, they will produce two different keys even though they are processing the same schedule slot.

The key must represent the **intended scheduled time**, not execution time or retry time. Retries never create a new occurrence key.

## 4. Designing the Schema for Schedules and Deliveries

A data model can consist of the following tables. The SQL below uses PostgreSQL-like syntax; adjust ID, JSON, and timestamp types to match your project's database.

~~~sql
CREATE TABLE notification_schedule (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    timezone_id VARCHAR(80) NOT NULL,
    recurrence_spec VARCHAR(200) NOT NULL,
    next_fire_at TIMESTAMPTZ NOT NULL,
    misfire_policy VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE notification_occurrence (
    id UUID PRIMARY KEY,
    schedule_id UUID NOT NULL REFERENCES notification_schedule(id),
    occurrence_key VARCHAR(220) NOT NULL,
    scheduled_for TIMESTAMPTZ NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    UNIQUE (schedule_id, occurrence_key)
);

CREATE TABLE notification_delivery (
    id UUID PRIMARY KEY,
    occurrence_id UUID NOT NULL REFERENCES notification_occurrence(id),
    destination_key VARCHAR(120) NOT NULL,
    status VARCHAR(24) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    lease_owner VARCHAR(120),
    lease_until TIMESTAMPTZ,
    claim_version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    UNIQUE (occurrence_id, destination_key)
);

CREATE TABLE notification_delivery_attempt (
    id UUID PRIMARY KEY,
    delivery_id UUID NOT NULL REFERENCES notification_delivery(id),
    attempt_no INTEGER NOT NULL,
    outcome VARCHAR(24),
    provider_error_code VARCHAR(160),
    http_status INTEGER,
    retry_after_seconds INTEGER,
    attempt_state VARCHAR(24) NOT NULL,
    claimed_at TIMESTAMPTZ NOT NULL,
    request_started_at TIMESTAMPTZ,
    response_received_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    UNIQUE (delivery_id, attempt_no)
);
~~~

Purpose of the unique constraints:

- `UNIQUE (schedule_id, occurrence_key)` prevents a schedule slot from generating multiple occurrences.
- `UNIQUE (occurrence_id, destination_key)` prevents an occurrence from generating duplicate deliveries to the same destination.
- `UNIQUE (delivery_id, attempt_no)` prevents recording duplicate entries for the same attempt number.

If a destination must receive two distinct notification types within the same occurrence, include the notification type or route variant in the delivery key. Never drop a unique constraint merely to accommodate an unmodeled business case.

The attempt table retains the history of every Slack call. Never overwrite an earlier error when a retry succeeds; details from the initial failure remain vital for diagnostics and measuring rate limit ratios.

## 5. Materializing Schedules in a Single Transaction

The scheduler should not send messages directly. Its job is to find due schedules, durably create occurrences, and advance the next run time. Separate workers pick up deliveries and call Slack.

Across multiple instances, pods can poll the schedule table concurrently. Database row locks ensure each transaction takes a disjoint batch of schedules. PostgreSQL example:

~~~sql
BEGIN;

SELECT id, timezone_id, recurrence_spec, next_fire_at, misfire_policy, version
FROM notification_schedule
WHERE enabled = TRUE
  AND next_fire_at <= CURRENT_TIMESTAMP
ORDER BY next_fire_at
FOR UPDATE SKIP LOCKED
LIMIT 50;

-- Application calculates due occurrences while holding these row locks.
-- Insert occurrences and delivery rows with conflict-safe unique keys.
-- Advance next_fire_at and increment version.

COMMIT;
~~~

Inside one transaction:

1. Claim due schedules using `FOR UPDATE SKIP LOCKED`.
2. Compute occurrences to materialize per recurrence rule and misfire policy.
3. Insert occurrences using the unique key.
4. Insert deliveries for each destination using the unique key.
5. Update `next_fire_at`, `version`, and `updated_at`.
6. Commit.

Inserting occurrences must be idempotent on re-execution. PostgreSQL example:

~~~sql
INSERT INTO notification_occurrence (
    id, schedule_id, occurrence_key, scheduled_for, status, created_at
)
VALUES (
    :id, :schedule_id, :occurrence_key, :scheduled_for, 'PENDING', CURRENT_TIMESTAMP
)
ON CONFLICT (schedule_id, occurrence_key) DO NOTHING;
~~~

Similarly, inserting deliveries uses `ON CONFLICT (occurrence_id, destination_key) DO NOTHING`. Unique constraints act as the final safeguard even if a bug or another code path bypasses row locking.

The crucial point is that inserting the occurrence and advancing `next_fire_at` occur in the same transaction. If the transaction rolls back, both roll back together. If the process dies after commit, the occurrence persists and workers can continue processing after the application restarts.

Never call the Slack API inside the materialization transaction. HTTP calls can be slow or time out; holding row locks during them reduces throughput and causes unnecessary contention.

## 6. Integrating with Spring `@Scheduled`

A `@Scheduled` method can run on every replica, with each invocation performing only database-safe materialization work:

~~~java
@Component
public class NotificationSchedulePoller {
    private final ScheduleMaterializer materializer;
    private final Clock clock;

    public NotificationSchedulePoller(
            ScheduleMaterializer materializer,
            Clock clock) {
        this.materializer = materializer;
        this.clock = clock;
    }

    @Scheduled(fixedDelayString = "${notification.scheduler.poll-delay:5000}")
    public void poll() {
        materializer.materializeDueSchedules(clock.instant(), 50);
    }
}
~~~

The transactional materializer method:

~~~java
@Service
public class ScheduleMaterializer {
    private final NotificationScheduleRepository schedules;
    private final OccurrenceRepository occurrences;
    private final DeliveryRepository deliveries;
    private final RecurrencePlanner planner;

    @Transactional
    public void materializeDueSchedules(Instant now, int batchSize) {
        List<NotificationSchedule> due =
                schedules.lockDueSchedules(now, batchSize);

        for (NotificationSchedule schedule : due) {
            PlannedOccurrences plan = planner.plan(schedule, now);

            for (Instant scheduledFor : plan.dueInstants()) {
                String key = schedule.id() + ":" + scheduledFor;
                UUID occurrenceId = occurrences.insertIfAbsent(
                        schedule.id(), key, scheduledFor);

                deliveries.insertTargetsIfAbsent(
                        occurrenceId, schedule.destinationKeys());
            }

            schedules.advance(
                    schedule.id(),
                    plan.nextFireAt(),
                    schedule.version());
        }
    }
}
~~~

Repository methods shown are illustrative internal APIs. `lockDueSchedules` must actually lock rows within the transaction; `insertIfAbsent` must rely on the unique constraint and always return the ID of the existing or newly inserted occurrence. `insertTargetsIfAbsent` can then reconcile any missing delivery rows; unique keys ensure no duplicate deliveries are created.

`version` supports optimistic concurrency when updating schedules. Even when using row locks throughout the transaction, `version` remains helpful if another flow edits the schedule or updates via a path that does not hold that lock.

## 7. Claiming Deliveries so Multiple Workers Share Load

Once occurrences and deliveries are created, multiple workers can pick up pending deliveries. Each worker must claim a record in a short transaction before calling Slack.

A PostgreSQL claim statement can use a CTE:

~~~sql
WITH candidates AS (
    SELECT id
    FROM notification_delivery
    WHERE status IN ('PENDING', 'RETRY')
      AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
      AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP)
    ORDER BY COALESCE(next_attempt_at, created_at), created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 25
)
UPDATE notification_delivery d
SET status = 'SENDING',
    lease_owner = :worker_id,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '60 seconds',
    claim_version = claim_version + 1,
    updated_at = CURRENT_TIMESTAMP
FROM candidates c
WHERE d.id = c.id
RETURNING d.*;
~~~

The claim transaction commits before the worker calls Slack. `worker_id` should identify the instance and process clearly enough for investigation; `claim_version` increments on every claim to form an internal fencing version.

After calling Slack, the worker updates the outcome conditionally:

~~~sql
UPDATE notification_delivery
SET status = :new_status,
    next_attempt_at = :next_attempt_at,
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :delivery_id
  AND lease_owner = :worker_id
  AND claim_version = :claim_version;
~~~

If zero rows are updated, the worker no longer owns the current claim. It must not overwrite the state of a newer worker. Note: this fencing version protects database updates; Slack does not receive that version, so it cannot stop an in-flight older request from creating an external message.

Never hold the claim transaction open while calling Slack. Short transactions allow other workers to keep claiming other deliveries.

## 8. Retries Must Continue on the Same Delivery

This is the core rule for avoiding duplicate schedules: a retry is a new attempt on the same delivery, not a new occurrence and not a new schedule.

For example:

- The schedule creates occurrence `O-20261213-0800`.
- The occurrence creates delivery `D-OPS-REPORTS`.
- Attempt 1 receives HTTP 429 from Slack.
- The worker sets `next_attempt_at` on the delivery to the time after `Retry-After`, increments `attempt_count`, and records attempt 1.
- When that time arrives, a worker re-claims the exact same `D-OPS-REPORTS` and creates attempt 2.
- If attempt 2 succeeds, the delivery transitions to `SENT`; the occurrence completes once required destinations have reached final outcomes.

Do not create `O-20261213-0800-retry-1`. Do not add an extra slot to `next_fire_at`. Never call the recurrence planner to create a new schedule merely because a delivery failed.

Retry decision table:

| Attempt Result | Delivery Handling |
|---|---|
| Slack `ok=true` | `SENT`, save channel/ts if available |
| HTTP 429 | `RETRY`, set `next_attempt_at` per `Retry-After` |
| Network error certain the request was never sent | `RETRY` with bounded backoff |
| `missing_scope`, `invalid_auth`, `channel_not_found` | `FAILED` or `BLOCKED`, wait for configuration/permission fix |
| Timeout after the request may have reached Slack | `RECONCILE`, do not blindly retry |
| Max attempts exhausted or past deadline | `FAILED` or move to dead-letter workflow |

Retry update example:

~~~sql
UPDATE notification_delivery
SET status = 'RETRY',
    attempt_count = attempt_count + 1,
    next_attempt_at = :retry_at,
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :delivery_id
  AND lease_owner = :worker_id
  AND claim_version = :claim_version;
~~~

The attempt record should be inserted in the same transaction updating the delivery. Ensure `attempt_no` increments per delivery and the unique constraint prevents two workers from recording the same attempt. If a worker loses ownership before saving the outcome, log the attempt details appropriately and route the delivery to reconciliation rather than overwriting newer state.

## 9. Why Are Locks or Leases Insufficient to Guarantee Exactly-Once Delivery?

Distributed locks help instances coordinate claiming work. Yet a lock cannot make Slack and the database commit inside a single transaction.

Dangerous scenario:

1. Worker A claims the delivery.
2. A sends `chat.postMessage`.
3. Slack creates the message and sends the response.
4. A crashes before saving `SENT`.
5. The lease expires.
6. Worker B picks up the delivery again and sends a second time.

Slack can receive two messages even though the database contains only one delivery row. Unique constraints cannot prevent side effects that have already occurred at the provider.

Another scenario: A pauses longer than its lease, B acquires a new lease, and A resumes running after waking up. `claim_version` stops A from overwriting B's database state; it does not stop the Slack request A already issued.

Therefore:

- Leases should be longer than expected request timeouts and use heartbeats for long-running tasks.
- Workers must verify they still own the claim before starting the send if there is a delay between claim and send.
- When a lease expires in `SENDING` state, default to `RECONCILE` if it is unknown whether the request was sent.
- Never automatically turn every lease-expired `SENDING` row back into `PENDING`.
- Persist attempt states like `CLAIMED`, `REQUEST_STARTED`, and `RESPONSE_RECEIVED` to distinguish crashes before versus after calling the provider.
- If a Slack method offers no idempotency key for that operation, do not claim the system provides exactly-once delivery.

The occurrence's correlation ID can be added to message metadata or appropriate content to support search and reconciliation. Correlation IDs help identify messages belonging to the same event; they do not cause Slack to automatically deduplicate duplicate requests.

## 10. Handling Retries for HTTP 429 and Transient Errors

Slack may return HTTP 429 with a `Retry-After` header. Workers must persist the retry time and send no earlier than that timestamp.

Calculation:

~~~java
Instant retryAt = clock.instant()
        .plusSeconds(retryAfterSeconds)
        .plus(jitterDuration);
~~~

`jitterDuration` may only add wait time and must never make the retry earlier than `Retry-After`. For transient errors without the header, bounded exponential backoff can be used:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^{n-1}) + jitter
\]

Limit the number of attempts, total retry duration, and business deadline. A daily report may tolerate longer retries than an urgent incident alert.

Do not retry permanent errors like revoked tokens or invalid payloads. Do not retry timeouts with undetermined outcomes without a reconciliation decision.

If multiple deliveries for the same workspace/channel are rate-limited, coordinate with a workspace- and channel-scoped limiter as covered in the rate limiting lesson. Each delivery has its own `next_attempt_at`, yet the limiter must still govern aggregate throughput so multiple workers do not all burst right when cooldown ends.

## 11. Expired Leases and the Recovery Workflow

Workers can die after claiming. A periodic reaper job finds `SENDING` deliveries whose `lease_until` has passed.

Do not blindly reset all of them to `PENDING`. Inspect the attempt state:

| Latest Attempt State | Action on Lease Expiration |
|---|---|
| Request not started yet, only claimed | Can return to `RETRY`/`PENDING` |
| Marked `REQUEST_STARTED`, no response | `RECONCILE` because the provider may have received it |
| Accepted response saved, delivery not yet updated | Recover from attempt record and finalize `SENT` |
| Retryable error response saved | Set `RETRY` per computed timestamp |
| Permanent error saved | `FAILED` or `BLOCKED` |

To enable this, attempts need `attempt_state` values such as `CLAIMED`, `REQUEST_STARTED`, `RESPONSE_RECEIVED`, or `COMPLETED`, along with timestamps `claimed_at`, `request_started_at`, `response_received_at`, and `completed_at`. `outcome` can remain `NULL` until a provider result arrives. Record `REQUEST_STARTED` immediately before sending the request, while noting that crashing between recording the mark and actually sending can still yield a more conservative state than strictly needed. That is a safe trade-off to avoid duplicate sends.

The reaper must use conditional updates checking lease/version. If the old worker just finished or renewed its lease, the reaper must not alter the newer record.

## 12. Catch-Up Scheduling After Downtime: Misfire Policies

When an application is down for a period, multiple schedule slots may have passed. The system needs explicit rules for missed slots:

| Policy | Behavior | Suitable When |
|---|---|---|
| `CATCH_UP_ALL` | Materialize occurrences for every missed slot, batch-limited | Every cycle has independent business value |
| `COALESCE` | Merge multiple missed slots into one consolidated occurrence | Reports or statuses can be aggregated |
| `SKIP_MISSED` | Discard overdue slots, advance to the next future run | Stale-time notifications are no longer useful |
| `CATCH_UP_LATEST` | Run only the single most recent missed slot | Latest state matters, per-cycle history does not |

Never let the scheduler materialize thousands of occurrences at once after extended downtime. Cap catch-up occurrences per cycle, enforce a maximum slot age, and pace the delivery queue.

Misfire policies govern materializing missed occurrences. They do not change how an already-created delivery is retried. Delivery retries continue on the same record even when the schedule advances to the next cycle.

## 13. Time Zones and Daylight Saving Time

A daily 08:00 schedule follows local wall-clock time, not a fixed 24-hour interval. Adding 24 hours to the previous instant causes the local time to shift when DST starts or ends.

Store all of the following:

- `timezone_id`, e.g., `Asia/Ho_Chi_Minh` or `America/New_York`.
- The recurrence rule in local time.
- `scheduled_for` as a UTC instant after time zone resolution.
- The policy for handling non-existent or duplicate local times during DST transitions.

In DST-observing regions, a local time may not exist when clocks spring forward, or may occur twice when clocks fall back. The application must define a policy: skip the slot, shift to the next valid time, pick the first instant, or execute both instants. The occurrence key must stay consistent with the chosen policy.

For `Asia/Ho_Chi_Minh`, normal schedules have no DST under current rules, yet `ZoneId` should still be stored rather than hard-coding a `+07:00` offset. This keeps schedule configurations portable across regions and resilient to future time zone rule changes.

Do not store recurring schedules solely as cron strings and unvalidated time zones. Test DST transition days for every time zone the system supports.

## 14. When to Use ShedLock or Quartz?

Schedule-coordination libraries can be used instead of writing the entire claim mechanism from scratch, provided you understand exactly what they guarantee.

### ShedLock

ShedLock stores a lock in a database or shared store to restrict a task to running on one instance at a time. It fits scheduled pollers or short periodic jobs.

However, ShedLock does not automatically create unique occurrences, persist delivery history, or guarantee Slack receives only one message. If a task crashes or a lock expires, the job can run again. Unique constraints, transactions, and idempotency at the occurrence/delivery layers are still required.

`lockAtMostFor` must exceed the expected maximum runtime. If a task can run longer, consider an appropriate heartbeat/lease. Do not set lock durations so long that a failure halts scheduling for an extended period.

### Clustered Quartz with JDBC `JobStore`

Quartz can run clustered with a JDBC `JobStore` so multiple scheduler instances coordinate triggers and jobs through the database. It is useful when centralized management of triggers, misfires, and complex schedules is needed.

Even with Quartz, sending to Slack remains a side effect outside the database. Jobs can re-fire after recovery or timeouts. Consequently, occurrences/deliveries still need unique keys and attempt history. Never treat a clustered scheduler as an exactly-once mechanism for provider APIs.

### Choosing an Implementation

| Requirement | Option |
|---|---|
| Simple schedule polling with an existing database | `@Scheduled` + row lock + unique constraint |
| Want to limit one poller running at a time | ShedLock combined with unique occurrences |
| Complex schedules, triggers, and misfires needing central management | Clustered Quartz + JDBC `JobStore` |
| Workers handling high delivery volumes needing backpressure | Database outbox or message queue |
| Preventing duplicate occurrences/deliveries | Unique constraints and idempotent inserts in all cases |

Do not add a distributed lock if row locking and unique keys already solve the problem. An extra lock can complicate the system without adding real guarantees.

## 15. Editing or Disabling a Schedule When Occurrences Already Exist

When a user edits a cron expression, time zone, destination, or content, define how existing occurrences are affected:

- `PENDING` occurrences may be kept, cancelled, or updated per policy.
- `SENDING` deliveries should not be deleted; wait for outcomes or route to reconciliation.
- `RETRY` deliveries may proceed under the old config or be cancelled if schedule changes take immediate effect.
- `SENT` occurrences are historical and must not be recreated merely because the schedule was edited.
- Disabling a schedule stops creating future occurrences; it does not automatically delete already-materialized deliveries.

`schedule_version` or a snapshot of required attributes can be stored on the occurrence to trace which configuration produced the message. If an edit must trigger an immediate new send, create a new business event with its own idempotency key rather than reusing an old cycle's occurrence key.

## 16. Preserving Send Order Across Multiple Occurrences

If a schedule creates occurrences every minute while an earlier delivery is retrying, a later delivery may be sent first. This is acceptable when notifications are independent, yet can confuse status-update sequences.

When per-destination ordering is required:

- Partition the queue by workspace + destination key.
- Claim the next delivery only when no earlier delivery is pending or in flight.
- Persist `scheduled_for` and `sequence_no` for stable ordering.
- Do not let one failing destination block the entire workspace if other destinations are independent.
- Set wait timeouts and policies for skipping/quarantining stuck deliveries.

Global ordering across all channels is unnecessary. Ordering should be scoped by business boundary, such as per incident or per destination.

## 17. Testing Against Duplicate Schedules and Duplicate Retries

Single-JVM unit tests are insufficient to verify that multiple instances do not produce duplicates. Test with a real database or Testcontainers and multiple concurrent transactions/workers.

Key scenarios:

1. Two scheduler instances poll the same due schedule concurrently: only one occurrence exists for that `occurrence_key`.
2. Two transactions insert the same occurrence: the unique constraint admits one record; the other transaction handles the conflict safely.
3. One occurrence has two destinations: each destination gets exactly one delivery.
4. Retry three times: delivery ID and occurrence ID stay the same, attempt numbers increment sequentially.
5. Slack returns 429: `next_attempt_at` honors `Retry-After`, creating no new schedule or occurrence.
6. Worker crashes before calling Slack: expired lease recovers safely.
7. Worker crashes after sending the request but before saving response: delivery moves to `RECONCILE`, not blindly retried.
8. Lease expires and stale worker wakes up: `claim_version` prevents the stale worker from overwriting database state.
9. Reaper runs concurrently with a completing worker: conditional updates protect the newer state.
10. Materialization transaction rolls back: occurrence and `next_fire_at` roll back together.
11. Extended downtime: misfire policy creates occurrences per configuration and catch-up limits.
12. Schedule runs in a DST time zone: overlapping or non-existent slots follow policy.
13. Schedule is disabled: no future occurrences are created while existing deliveries follow policy.
14. Multiple pods process the queue: total attempts are never doubled due to claim races.
15. Timeout after Slack accepts: reconciliation detects the undetermined state.

Use a replaceable clock in tests to simulate time. Never use `Thread.sleep()` to test schedules; tests become slow and flaky. For SQL locks, use at least two independent connections/transactions to test real contention.

## 18. Monitoring and Operations

Tracking metrics helps detect duplicates or scheduler backlogs before recipients complain:

- Due schedules count and delayed schedules count.
- Occurrences materialized per poll.
- Occurrence insert conflict count.
- Deliveries by status: `PENDING`, `SENDING`, `RETRY`, `SENT`, `FAILED`, `RECONCILE`.
- Average attempts per delivery.
- Expired leases and claims rejected due to version mismatch.
- HTTP 429 count and wait durations by workspace/channel.
- Occurrences created per misfire policy.
- Deliveries sharing the same correlation ID detected in Slack during reconciliation.

Logs should include `schedule_id`, `occurrence_id`, `delivery_id`, `attempt_no`, `destination_key`, `worker_id`, and `claim_version`. Never log bot tokens, webhook URLs, or sensitive content. Correlation IDs allow tracing a message across retries and instances.

If duplicate messages are spotted, identify which layer duplicated: the schedule materialized two occurrences, one occurrence spawned two deliveries, or one delivery had multiple attempts where an earlier attempt was already accepted by Slack while its response was lost. Those three root causes require different fixes.

## 19. Pre-Deployment Checklist

- [ ] Separated schedule, occurrence, delivery, and attempt.
- [ ] Every occurrence has a stable key tied to its intended schedule slot.
- [ ] Database enforces a unique constraint on `(schedule_id, occurrence_key)`.
- [ ] Each destination has at most one delivery per occurrence per defined key.
- [ ] Inserting occurrences and advancing `next_fire_at` happen in the same transaction.
- [ ] Multiple scheduler instances use row locks or a shared claim mechanism.
- [ ] Workers claim deliveries in short transactions and commit before calling Slack.
- [ ] Delivery result updates are guarded by owner/version.
- [ ] Retries update the same delivery rather than creating a new occurrence.
- [ ] HTTP 429 honors `Retry-After`; permanent errors do not retry indefinitely.
- [ ] Timeouts that may have reached Slack route to reconciliation.
- [ ] Expired leases do not automatically turn every `SENDING` row back to `PENDING`.
- [ ] Misfire policy and catch-up limits are defined.
- [ ] Recurrence uses `ZoneId` and defines DST handling rules.
- [ ] ShedLock/Quartz, if used, are not treated as replacements for unique keys and idempotency.
- [ ] Multi-transaction, multi-instance, crash, and retry scenarios are tested.
- [ ] Logs and metrics contain enough IDs for traceability without leaking secrets.

A schedule should create only one occurrence per planned slot; each occurrence should create only one delivery per destination; a delivery may have multiple attempts while retaining the same identifier. Combining unique constraints, transactions, claims/leases, and reconciliation allows a Java/Spring application to withstand retries, restarts, and multiple instances while significantly reducing the risk of duplicate Slack messages.
