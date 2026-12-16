# Recovering Backlogs After Downtime Without Triggering Notification Storms

## Controlled Replay Instead of Replaying the Entire Queue

When the notification service or Slack API experiences an outage, undelivered items accumulate in the queue. Once systems come back online, if every worker grabs the backlog and fires at once, the app can trigger massive bursts, hit HTTP 429s, amplify retries, and keep stressing both Slack and the database. Some older notifications may no longer even be useful because tickets changed state or incidents were already resolved.

Backlog recovery must answer two distinct questions: **which deliveries are still worth sending**, and **what replay rate is safe**. Not every queued event should be replayed verbatim. For state alerts, stale transitions can be coalesced into the latest state; for auditable or action-requiring events, history must be preserved and processed per policy.

In the SUPPORT_NOTIFICATION_SLACK module, recovery workflows must maintain durability, idempotency, required ordering, and Slack workspace/channel limits. The goal is to return the system to steady state without causing a second alert storm after downtime.

~~~mermaid
flowchart TD
    A[Slack/API or service recovers] --> B[Keep dispatcher in recovery mode]
    B --> C[Reconcile UNKNOWN deliveries]
    C --> D[Classify backlog by age and business type]
    D --> E[Deduplicate, coalesce, or expire per policy]
    E --> F[Queue by workspace/channel/priority]
    F --> G[Distributed limiter and slow start]
    G --> H[Drain in small batches]
    H --> I[Monitor queue age, 429s, and accepted rate]
    I --> J{System stable?}
    J -->|No| G
    J -->|Yes| K[Return to normal operating rate]
~~~

## Classifying the Backlog Before Replaying

A queue often holds diverse notifications with different value and lifetimes. Before replaying, classify items by event type, priority, delivery age, source entity state, and whether a newer snapshot supersedes them.

| Delivery Group | Recommended Recovery Action | Reason |
|---|---|---|
| Still-active Critical alerts | Send early via priority lane while obeying limiters | On-call staff need current status |
| Superseded state alerts | Coalesce to latest state or mark superseded | Emitting every stale state adds noise and confusion |
| Independent transactional/audit events | Keep individual events and replay in business order | Each event carries distinct meaning and audit value |
| Overdue digests or periodic reports | Generate a fresh digest or skip per approved policy | Stale reports may no longer hold value |
| SLA-expired deliveries | Mark EXPIRED/SUPPRESSED with reason | Never emit late alerts as though they were fresh |
| UNKNOWN outcome deliveries | Reconcile before retrying | Slack may have posted the message despite lost response |
| Permanently failed deliveries | Move to DLQ or require config fix | Retries cannot fix permission, payload, or channel errors |

### Distinguishing Historical Events from State Notifications

A historical event describes something that occurred, such as a completed payment or recorded approval. A state notification describes current status, such as a queue holding 500 jobs or a ticket currently In Progress.

During prolonged downtime, one entity may emit several consecutive state events—for instance, transitioning from DEGRADED to DOWN to RECOVERED. Once systems recover, firing all three alerts in sequence can mislead the channel into thinking the service is still DOWN. Replace them with a single recovery notice showing the outage window and a timeline link.

Conversely, never merge independent audit events just because they belong to the same ticket. Ticket reassignment, assignee pickup, and ticket closure are three distinct actions when workflows require an audit trail. Coalescing rules must be defined by notification type, not merely text content.

### Maximum Age Policies

Each notification type needs a maximum age or expiry policy. For example, an operational reminder may remain useful for only 15 minutes, whereas an audit event may need replay even hours or days later. Exact thresholds are internal policies, not limits imposed by Slack.

When a delivery exceeds its maximum age:

- Never delete records silently.
- Mark EXPIRED or SUPPRESSED with reason, timestamp, and policy version.
- Optionally emit a summary digest reporting skipped counts and the affected time window.
- Retain source events according to the business system's retention rules.
- Allow operators to query or run controlled replays when business reasons justify it.

## Recovery-Ready Delivery State Model

An explicit state machine prevents recovery workers from re-sending every incomplete record. Use a state set such as:

| State | Meaning | Recovery Action |
|---|---|---|
| PENDING | Never attempted yet | Evaluate eligibility, then enqueue |
| IN_FLIGHT | Currently held by a worker | Wait for lease expiry or verify worker stopped |
| RETRY_WAIT | Waiting for retry timestamp | Pick up only once `next_attempt_at` arrives |
| UNKNOWN | Unsure if Slack applied side effect | Reconcile before re-sending |
| ACCEPTED | Slack confirmed request success | Never replay as a new delivery |
| SUPERSEDED | Replaced by a newer state | Do not send; link to superseding delivery |
| EXPIRED | Past useful lifetime | Do not auto-send; keep reason |
| SUPPRESSED | Intentionally merged/skipped by policy | Record policy and summary reference |
| DLQ | Exceeded retry budget or needs intervention | Operator fixes root cause, then controlled replay |

Never immediately turn every expired IN_FLIGHT row back into PENDING. A worker may have already delivered the request to Slack without persisting the response. Move those cases to UNKNOWN and reconcile first to prevent duplicate messages.

### Leases and Delivery Ownership

When a worker claims a delivery, persist a worker/lease token and lease expiry. If the worker crashes, a recovery worker may reclaim only after lease expiration. However, lease expiration does not prove Slack never received the request; the side-effect state may still be UNKNOWN.

Claim transactions can use row locks or compare-and-set. In PostgreSQL, `SELECT ... FOR UPDATE SKIP LOCKED` lets multiple workers grab batches without colliding; adapt to your database. Never hold transactions or row locks open while calling Slack over the network.

## Estimating Drain Rate and Recovery Time

Let:

- `B`: number of eligible waiting deliveries.
- `λ`: arrival rate of new deliveries during recovery (messages/second).
- `μ`: safe sustainable Slack accepted rate (messages/second).
- `T`: backlog drain time.

If new traffic continues arriving during recovery and `μ > λ`, theoretical drain time is roughly:

\[
T = \frac{B}{\mu - \lambda}
\]

If new sources stopped, `T` is roughly `B / μ`. If `μ ≤ λ`, the backlog cannot shrink; reduce input, coalesce, pause low-priority notifications, or expand capacity within Slack quota limits.

For example, suppose 9,000 eligible deliveries wait after downtime while new events arrive at 5 messages/second. After enforcing channel pacing and workspace/method quotas, the safe accepted rate is set to 20 messages/second. Net drain speed is 15 messages/second:

\[
T = \frac{9000}{20 - 5} = 600\ seconds
\]

This ideal model yields roughly 10 minutes. Real recovery takes longer due to 429s, timeouts, bad payloads, DB contention, hot channels, and reconciliation work. Base calculations on measured accepted throughput rather than executor dequeue counts.

### Calculating Per Channel and Per Workspace

A system-wide aggregate throughput can hide hot channels. Estimate backlog and drain speed per channel, then check whether aggregate requests fit within workspace/method quotas.

| Bucket | Backlog | Arrival Rate | Target Accepted Rate | Net Drain Rate |
|---|---:|---:|---:|---:|
| Workspace Support / critical channel | 1,800 | 1.0/s | 0.8/s | -0.2/s |
| Workspace Support / on-call channel | 900 | 0.2/s | 0.7/s | 0.5/s |
| Workspace Support / digest channel | 3,000 | 0.5/s | 0.5/s | 0/s |

This example shows the critical channel cannot drain when arrival exceeds target pacing. You must coalesce or shed events for that channel; speeding up other channels cannot compensate. The digest channel also makes zero drain progress when accepted rate equals arrival rate.

## Phased Recovery Procedure

### Phase 1: Confirm System and Dependencies Are Stable

Before opening the dispatcher, verify:

- Slack Web API or Incoming Webhook endpoints are reachable with stable TLS/DNS.
- Tokens remain valid with required scopes and the app is still installed in target workspaces.
- Bot membership remains intact in target channels.
- Destination mappings point to the right workspace/channel, not mistakenly to staging or production.
- Databases, queue brokers, Redis limiters, and secret stores are healthy.
- Server clocks are synchronized so leases, expirations, and retry times are accurate.
- Configuration errors that caused downtime are fixed rather than merely restarting the service.

Keep the dispatcher paused or in recovery-only mode during verification. Turning on all workers immediately when pods report healthy while credentials or Slack APIs are still broken only triggers another retry wave.

### Phase 2: Reconcile UNKNOWN Deliveries

For every UNKNOWN delivery, inspect stored evidence and query resources where APIs/permissions allow. For example, messages may be matched via an internal correlation marker in metadata if supported by the method and app; files can be reconciled via received file IDs; and scheduled messages can be checked via appropriate list methods.

There is no universal idempotency guarantee across all Slack send methods. If you cannot definitively determine whether Slack created the message, keep UNKNOWN and apply the business-approved at-most-once or at-least-once policy. Never retry blindly just because the response was lost.

### Phase 3: Filter and Normalize the Backlog

Run a policy engine over the backlog to:

1. Exclude ACCEPTED, SUPERSEDED, EXPIRED, and SUPPRESSED deliveries from auto-send.
2. Reconcile UNKNOWNs.
3. Admit only due PENDING and RETRY_WAIT deliveries as eligible.
4. Coalesce state events sharing the same business key into the latest snapshot.
5. Keep audit or independent-action events separate.
6. Move permanent failures to the DLQ with error codes and remediation details.

Filtering must emit counts: how many deliveries were replayed, coalesced, superseded, expired, dead-lettered, and awaiting reconciliation. Operators need clear visibility into what will not be sent before starting recovery.

### Phase 4: Slow Start and Stepwise Ramp-Up

Start at a small fraction of target throughput—for example, 10% of verified accepted rate—observe for an interval, and step up if queues, 429s, latency, and errors stay below thresholds. That fraction is an internal rollout strategy, not a Slack limit.

Ramp up in controlled increments:

- Change only one limiter or concurrency group per step so root causes remain clear.
- Keep distributed limiters shared across all replicas.
- Apply jitter to worker startup and retry times so pods do not wake simultaneously.
- Bound batch sizes and prefetch counts so brokers do not over-allocate work to individual workers.
- Never allow Critical priority to bypass limiters.
- Halt ramp-up if 429s, queue age, latency, or persistence errors spike abnormally.

### Phase 5: Drain the Backlog and Return to Normal Operations

Once accepted rate stabilizes and the backlog shrinks as projected, raise speed incrementally to normal operating levels. Keep monitoring until queue age and eligible counts return to baseline.

After draining completes:

- Confirm zero orphaned leases or unresolved UNKNOWNs remain.
- Verify DLQ entries and EXPIRED/SUPPRESSED deliveries have complete summaries/audits.
- Turn off recovery-only mode and restore normal scheduler cadence.
- Record the downtime window plus replayed, coalesced, expired, and deduplicated counts.
- Update capacity plans or policies if backlog draining exceeded SLOs.

## Throttling Multiple Workspaces and Channels During Recovery

### Limiters Must Be Shared Across Replicas

An in-memory JVM limiter multiplies limits by pod count. If 5 replicas each permit one message/second/channel, aggregate rate hits 5 messages/second/channel. Use Redis or a central dispatcher to share permits at the exact scope.

Usually at least two throttling layers are required:

1. Channel pacing for message posting to each channel.
2. Workspace/method rate limiters per current Slack quotas.

Slack provides general guidance of roughly one message per second for posting to a channel, which serves as a planning baseline; burst tolerance and method rate limits can vary. Verify current Slack documentation and always obey HTTP 429 and Retry-After. Never turn a guidance baseline into an assumption that every method or transport shares identical quotas.

### Shared Cooldowns on 429

When any request receives HTTP 429, read Retry-After and apply cooldown to the matching bucket. Every worker sharing that bucket must observe the same retry boundary; never defer only the single delivery that hit 429.

During recovery, prevent thousands of requests from scheduling onto the exact instant cooldown ends. Add positive jitter after Retry-After if policy permits, but never retry earlier than Slack requested. Jitter spreads load after cooldown—it never shortens mandatory wait times.

### Fairness and Priority

A heavily backlogged channel must not starve all others. Use weighted round-robin across workspaces/channels and priority lanes within each bucket. The goal is letting Critical alerts move first while keeping other channels progressing.

Example policy:

| Priority | Recovery Behavior |
|---|---|
| P0 Critical | High priority, deduplicated per incident, sent when valid permits allow |
| P1 High | Drained after P0, preserving per-ticket/incident order if needed |
| P2 Normal | Coalesce status notifications and share turns fairly across channels |
| P3 Digest | Sent in batches or on summary schedules; may be deferred longer |

Priority only dictates selection order. It never grants permission to bypass channel pacing, workspace quotas, Retry-After, or channel permissions.

## Retries, Jitter, and Retry Budgets

### Never Retry Every Error the Same Way

| Error | Recovery Policy |
|---|---|
| HTTP 429 | Obey Retry-After and shared bucket cooldown |
| HTTP 5xx | Exponential backoff with jitter, bounded attempts; evaluate side effects if response lost |
| Timeout/connection reset | Mark UNKNOWN if request may have reached Slack; reconcile before retrying |
| HTTP 200 with ok=false (missing scope/membership) | Permanent/configuration error; fix permissions, then controlled replay |
| invalid_blocks or msg_too_long | Fix formatter/payload; do not retry the identical payload |
| invalid_auth or token_revoked | Halt sends for that installation, request reauthorization |
| Channel archived or not found | Fix destination/policy; never auto-reroute to another channel |

### Exponential Backoff with Jitter

For transient errors without Retry-After, use exponential backoff with full jitter:

\[
d_n = U(0, \min(d_{max}, d_0 \times 2^n))
\]

Where `d0` is initial delay, `dmax` is the cap, `n` is retry attempt number, and `U` is a uniform distribution from 0 to the bound. Jitter prevents workers from retrying in lockstep when services recover. Configure `d0`/`dmax` based on SLOs and error types.

When Slack returns Retry-After, the retry timestamp must be no earlier than that deadline. You can add positive jitter past the deadline to spread load; never take the minimum of backoff and Retry-After in a way that triggers early retries.

### Retry Budgets and DLQ

Each delivery needs a retry budget by error class and maximum processing age. Once exhausted, route to a DLQ or manual-intervention state instead of looping forever.

DLQ records should store delivery ID, workspace/destination, event ID, attempt count, sanitized error code, last error timestamp, and policy version. Omit bot tokens, webhook URLs, or unnecessary sensitive payloads.

DLQ replays must be audited operations: operators specify scope, reason, timestamp, and applied policy. Never auto-replay the entire DLQ on every restart.

## Deduplication, Coalescing, and Ordering Preservation

### Idempotency Keys

Construct idempotency keys from the business event and notification type, e.g.:

~~~text
workspace_id + event_id + destination_key + notification_type
~~~

A unique constraint prevents creating duplicate delivery records for the same intent. However, it does not guarantee exactly-once between the database and Slack. If Slack created the message before the app lost the response prior to saving `ts`, reconciliation is required.

### Latest-State Coalescing

For status notifications, use a business key like service ID or ticket ID to retain a single unsent delivery, updating its payload to the newest state and recording aggregated source event IDs. Maintain an internal audit trail showing which events a digest represents.

Never mutate an already ACCEPTED delivery as if it had never been sent. To modify a sent message, perform an explicit update operation using the message identifier and required permissions, recording a separate attempt.

### Preserving Order

Some workflows require ordering, such as an incident-open message appearing before an owner-update reply. Partition queues by business key or thread root so each key processes sequentially while distinct keys run in parallel.

When coalescing, inspect event sequence/version numbers. Never let a delayed older event overwrite a newer state. If source events carry aggregate versions or sequence numbers, only apply updates with a version greater than the last processed state.

## Recovery Schema and Dispatcher Example

A delivery record can store fields supporting replay:

~~~sql
CREATE TABLE slack_delivery (
    id                  UUID PRIMARY KEY,
    workspace_id        VARCHAR(64) NOT NULL,
    destination_key     VARCHAR(128) NOT NULL,
    event_id            VARCHAR(128) NOT NULL,
    notification_type   VARCHAR(64) NOT NULL,
    priority             VARCHAR(16) NOT NULL,
    status               VARCHAR(24) NOT NULL,
    created_at           TIMESTAMP NOT NULL,
    expires_at           TIMESTAMP,
    next_attempt_at      TIMESTAMP,
    attempt_count        INTEGER NOT NULL DEFAULT 0,
    lease_until          TIMESTAMP,
    superseded_by        UUID,
    last_error_code      VARCHAR(128),
    UNIQUE (workspace_id, event_id, destination_key, notification_type)
);
~~~

Schemas are illustrative; adjust types and unique keys for your database and domain. Attempts/evidence can live in a separate table per Slack call. Never keep access tokens or capability URLs in delivery rows.

### Eligibility Policy

~~~java
public enum RecoveryDecision {
    SEND,
    COALESCE,
    SUPERSEDE,
    EXPIRE,
    RECONCILE,
    DEAD_LETTER
}

public interface RecoveryPolicy {
    RecoveryDecision decide(Delivery delivery, Instant now);
}
~~~

Policies should evaluate notification type, priority, expiresAt, source state/version, and delivery status—not merely message age or text.

### Small-Batch Dispatcher

~~~java
public void recoverBatch(int batchSize) {
    Instant now = clock.instant();
    List<Delivery> batch = repository.claimEligibleBatch(batchSize, now);

    for (Delivery delivery : batch) {
        RecoveryDecision decision = recoveryPolicy.decide(delivery, now);
        switch (decision) {
            case SEND -> dispatcher.enqueueForRateLimitedSend(delivery.id());
            case COALESCE -> coalescer.mergeIntoCurrentSnapshot(delivery.id());
            case SUPERSEDE -> repository.markSuperseded(delivery.id());
            case EXPIRE -> repository.markExpired(delivery.id());
            case RECONCILE -> reconciliation.enqueue(delivery.id());
            case DEAD_LETTER -> deadLetterService.move(delivery.id());
        }
    }
}
~~~

This is an illustrative skeleton. Claims must be atomic with leases; enqueuing into the send queue must be durable. Never hold database transactions open while calling Slack. The dispatcher subsequently sends via distributed limiters scoped to workspace/method and channel.

## Java/Spring: Recovery Mode and Slow Start

Dispatchers can be configured across modes:

~~~yaml
slack:
  recovery:
    mode: PAUSED
    batch-size: 50
    initial-rate-factor: 0.10
    max-in-flight: 4
    max-delivery-age-seconds: 900
    enable-coalescing: true
~~~

These values are purely internal examples. PAUSED halts dispatching; RECOVERY caps batch sizes and rates; NORMAL applies standard operational policies. Never let the app raise rates unboundedly simply because queue depth is high.

A simple state machine:

~~~java
public enum DispatcherMode {
    PAUSED,
    RECOVERY,
    NORMAL
}

public boolean mayDispatch(DispatcherMode mode) {
    return mode == DispatcherMode.RECOVERY || mode == DispatcherMode.NORMAL;
}
~~~

Add controlled config refreshes, mode-change audits, per-mode metrics, and automatic fallback to PAUSED if 429s/latency/queue age cross thresholds.

### Never Sleep Workers When Limiters Deny

When the limiter says it is not yet time, record `nextAttemptAt` and return the delivery to the scheduler. Never call `Thread.sleep` inside workers or hold connections/leases longer than necessary. When `Retry-After` updates, reschedule deliveries in the affected bucket.

### Coordinating Multiple Replicas

Recovery modes and rates must not be configured independently per pod. Use centralized configuration or a database/Redis control record so all replicas observe identical modes, rate factors, and cooldowns. If one pod runs NORMAL while others run RECOVERY, aggregate traffic can exceed targets.

## Observing Recovery and Ramp-Up Criteria

Track these metrics:

| Metric | Meaning | Warning Signs |
|---|---|---|
| `slack_backlog_eligible` | Count of deliveries still eligible to send | Flat even when accepted rate is high |
| `slack_backlog_oldest_age_seconds` | Age of oldest eligible delivery | Rising steadily or breaching SLO |
| `slack_recovery_accepted_total` | Deliveries accepted by Slack during recovery | Far lower than attempt rate |
| `slack_recovery_attempt_total` | Total requests, including retries | Spiking without matching accepted growth |
| `slack_rate_limited_total` | HTTP 429 count | Spikes after each rate step-up |
| `slack_unknown_delivery_total` | Deliveries with uncertain outcomes | Not shrinking after reconciliation |
| `slack_coalesced_total` | Merged deliveries | Sudden spike warrants policy review |
| `slack_expired_total` | Expired deliveries | Reflects long downtime or overly tight SLOs |
| `slack_dlq_depth` | Deliveries in DLQ | Growing steadily or unaddressed |
| `slack_recovery_drain_eta_seconds` | Estimated drain duration | Exceeds operational targets |

Never put workspace IDs, channel IDs, or delivery IDs into high-cardinality metric labels. Use structured logs or traces for per-delivery debugging; metrics should use bounded labels like priority, transport, method, decision, and result.

### Ramp-Up Criteria

Increase the rate factor only when:

- Accepted throughput has remained steady across the observation window.
- HTTP 429s show no abnormal spikes and all Retry-After headers are respected.
- Queue oldest age decreases as projected.
- Database, broker, and Redis limiters show zero saturation.
- UNKNOWNs are being reconciled or governed by clear policy.
- Zero duplicate spikes or ordering errors appear.
- Lower-priority channels continue making progress.

If any criterion fails, hold steady or throttle back. When 429s climb, slow down the throttled bucket specifically rather than shutting down an entire workspace unnecessarily.

## Post-Downtime Recovery Runbook

1. **Pause dispatch:** set PAUSED or RECOVERY-only mode to block startup bursts.
2. **Verify dependencies:** inspect Slack API, credentials, scopes, memberships, DB, broker, Redis, and secret store.
3. **Lock down the downtime window:** record start/end timestamps and affected event sources.
4. **Reconcile UNKNOWNs:** locate messages/files/schedules Slack already created where the app lacked saved evidence.
5. **Classify backlog:** group by workspace, channel, priority, age, notification type, and source version.
6. **Apply policies:** replay, coalesce, supersede, expire, or DLQ; persist reasons for every decision.
7. **Enable slow start:** begin at a low rate factor, small batches, and shared limiters.
8. **Observe:** monitor accepted/attempt rates, 429s, queue age, drain ETA, DLQ, and duplicates.
9. **Step up conditionally:** raise rates in steps only once stability criteria hold.
10. **Complete recovery:** confirm eligible backlog is back at baseline, UNKNOWNs are resolved, and mode returns to NORMAL.
11. **Post-incident report:** log counts of replayed, coalesced, superseded, expired, DLQ, prevented duplicates, and drain duration.

Never send an individual "recovered" message for every stale event when one digest suffices. A single recovery summary can cover the outage window, impact scope, current status, and an incident report link.

## Testing Recovery Without Loading Real Slack

Use WireMock or MockWebServer to test dispatchers, limiters, and retries. Mock servers can simulate successful responses, HTTP 429 with Retry-After, 5xx, timeouts, connection resets, and dropped responses after server receipt.

Key scenarios:

| Scenario | Expected Outcome |
|---|---|
| Multiple workers restart simultaneously | Jitter and distributed limiter prevent concurrent bursts |
| Backlog contains old state events | Coalescer keeps only the newest snapshot per policy |
| Independent audit events | Each event replays individually in required order |
| Delivery past expiresAt | Transitions to EXPIRED with saved reason |
| UNKNOWN delivery | Reconciliation runs before any retry |
| Slack returns 429 | Bucket cooldown shared; no worker retries early |
| Multiple channels in same workspace | Channel pacing and workspace/method quotas apply together |
| Large single-channel backlog | Fair scheduler still advances other channels |
| Retry budget exhausted | Delivery moves to DLQ; no infinite loop |
| Worker crashes after claiming | Lease expires; checked for UNKNOWN before reclaiming |
| DB fails after Slack accepts | Evidence persistence failure detected; no blind resend |
| Recovery mode switches to NORMAL | All replicas share identical config and limiter state |

Use fake Clocks to test expirations, leases, Retry-After, and drain ETAs—avoid long `Thread.sleep` calls. Load-test against mock servers first; run only limited staging smoke tests after recovery policies are verified. Never run heavy replay load tests against production workspaces.

## Pre-Release Checklist

- [ ] Policies classify historical events, state updates, digests, and expired notifications.
- [ ] Deliveries track explicit status, expiresAt, nextAttemptAt, attempt count, and leases.
- [ ] Expired IN_FLIGHT records transition to UNKNOWN when side effects are unclear rather than auto-replaying.
- [ ] UNKNOWNs reconcile before retrying.
- [ ] Backlog drain calculations account for arrival rate and accepted rate.
- [ ] Shared limiters cover channel and workspace/method scopes across all replicas.
- [ ] Slow start, batch size, max in-flight, and recovery mode are centrally configured.
- [ ] HTTP 429 applies Retry-After to the affected bucket.
- [ ] Transient retries use jitter and budgets; permanent errors never retry infinitely.
- [ ] Dedup/coalescing never drops independent audit events.
- [ ] Queue partitioning/fairness keeps all workspaces/channels moving.
- [ ] DLQ retains metadata and replay actions are audited.
- [ ] Metrics track queue age, eligible depth, accepted/attempt rates, 429s, UNKNOWNs, DLQ, and drain ETA.
- [ ] Runbooks cover pause, validate, reconcile, classify, slow start, and return to normal.
- [ ] Recovery tests run against mock servers; staging/production are never used as load-test targets.

## Conclusion

Recovering backlogs after downtime requires filtering deliveries by business value and draining at a rate Slack tolerates. Separate historical events from state notifications, enforce expirations, apply audited dedup/coalescing, and reconcile UNKNOWNs before retrying. Estimate drain ETA from backlog size, new arrival rates, and accepted throughput; throttle with distributed limiters across channels and workspaces/methods, obey Retry-After, and ramp up in steps. In Java/Spring, combine recovery modes, small batches, leases, retry budgets, DLQs, and queue-age metrics to keep recovery controlled. A clear runbook lets systems return to normal without turning old backlogs into fresh notification storms.
