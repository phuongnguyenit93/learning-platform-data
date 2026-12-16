# Grouping, Debouncing, and Digesting Notifications to Reduce Noise

A Java/Spring service can emit hundreds of identical events within seconds: repeated health-check failures, an API failing across many requests, or multiple nodes reporting the same database outage. Sending every event as a separate Slack message quickly floods the channel, makes it hard for on-call responders to spot the main issue, and risks burying critical alerts.

For the `SUPPORT_NOTIFICATION_SLACK` system, notification volume should be controlled before calling Slack using three techniques with distinct purposes: **deduplication** eliminates duplicate events, **debounce/grouping** combines nearby related events into a group, and **digest** sends periodic summaries over fixed time windows. Proper design reduces message volume while preserving event counts, timestamps, severity, and traceability.

## 1. Distinguishing Deduplication, Grouping, Debounce, and Digest

These terms are related but not synonymous:

| Technique | How it works | When appropriate |
| --- | --- | --- |
| Deduplication | Identifies the exact same already-processed event via `eventId` or fingerprint and avoids counting/sending it again as a new event | Producer retries the same event or the same alert is re-emitted |
| Grouping | Combines multiple related events under a key such as service, environment, error type, or incident | Many errors from the same source needing one shared alert |
| Debounce | Waits for a quiet period after the latest event; each new event can push the send time out, typically with a maximum wait cap | A rapid burst of errors that settles down, where notifying once stabilized is sufficient |
| Digest | Collects events across a fixed window and sends one summary on a schedule or when the window closes | Periodic reports, high-volume low-severity alerts, or grouped statistics |

Example: a monitor emits 80 `database.connection_lost` events in 20 seconds. Deduplication drops replays carrying the same `eventId`. Grouping buckets the remaining events under `database + prod + connection_lost`. Debounce waits 10 seconds with no new events before sending. A digest can summarize all `WARN` alert groups over the last 5 minutes into a periodic message.

Do not substitute one technique for all others. Deduplication guards against repeated events; grouping decides which events are related; debounce decides when to emit after a burst subsides; digesting decides how to report multiple events periodically.

## 2. Choosing Meaningful Group Keys

The group key determines which events belong in the same notification. An overly broad key merges unrelated problems; an overly narrow key barely reduces message count.

A key typically combines:

- `service`: the service owning the event, e.g., `payment-api`.
- `environment`: `prod`, `staging`, or `dev`.
- `eventType` or `errorFamily`: normalized error category, e.g., `database.connection_lost`.
- `resourceKey`: affected resource or dependency, if it helps distinguish incidents.
- `routeKey`: target group or destination channel resolved by the routing policy.

Example group key:

```text
payment-api|prod|database.connection_lost|primary-db|payments-oncall
```

Do not include per-request changing values such as `requestId`, exact timestamps, or full stack traces in the group key. If every event has a different request ID, the group splits into many tiny groups and loses its effect. You can keep a few sample request IDs in the digest body for investigation.

Do not merge events of different severities if doing so lowers visibility. A safe option is to include severity in the group key, or define a rule that promotes the group's severity when a more severe event arrives. For example, a group currently at `WARN` must be escalated to `CRITICAL` immediately when a critical event arrives, without waiting out the normal debounce period.

## 3. Deduplication with Event IDs and Fingerprints

Every business event should carry a stable `eventId`. If a producer resends the same event due to a retry, the system records it only once using a unique constraint in the database. Never generate a new event ID for each retry of the same event.

Example table tracking seen events:

```sql
CREATE TABLE notification_event_dedup (
    event_id VARCHAR(160) PRIMARY KEY,
    group_key VARCHAR(500) NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
```

When receiving an event, attempt to insert `event_id`. Only increment the group's counter when the insert succeeds. If the event ID already exists, treat it as a replay and do not increment the count again.

If the source does not supply a stable ID, you can generate a fingerprint from stable attributes such as `service + environment + eventType + resourceKey + normalizedError`. Choose an appropriate deduplication window. Fingerprints do not replace event IDs perfectly: two genuinely distinct events with the same fingerprint can be mistakenly merged. Therefore, use fingerprints only when business semantics permit, and always preserve first/last seen timestamps along with counts.

## 4. Quiet-Period Debouncing

Debouncing delays sending until no new events arrive for a quiet period. For example, with `quietPeriod = 10 seconds`: the first event opens a group; each subsequent event updates `lastSeenAt` and pushes `flushAt` out by 10 seconds. Once 10 seconds pass with no new events, the group becomes eligible to send.

```mermaid
sequenceDiagram
    participant E as Event producer
    participant A as Accumulator
    participant D as Dispatcher
    E->>A: Event A at t=0
    A->>A: flushAt = t=5
    E->>A: Event B at t=3
    A->>A: Push flushAt = t=8
    E->>A: Event C at t=7
    A->>A: Push flushAt = t=12
    Note over A,D: No new events for 5 seconds
    D->>A: Claim group at t=12
    A-->>D: Merged snapshot A, B, C
```

In this example, event B arrives before A's quiet period expires, so the send timestamp is pushed out. Event C resets the send timestamp again; the group is flushed only after 5 seconds with no new events.

### Preventing Infinite Debounce Delays

If events keep arriving every few seconds, trailing-edge debouncing may never send. Add a `maxWait` (maximum wait time from the first event) to guarantee the group is emitted even if the event stream has not stopped.

Example:

- `quietPeriod = 10 seconds`.
- `maxWait = 60 seconds`.
- `flushAt = min(lastSeenAt + quietPeriod, windowStartedAt + maxWait)`.

Once a group hits `maxWait`, send the current summary and open a new window for subsequent events. Never let an active stream hold back alerts indefinitely.

Debouncing works well for brief bursts. For `CRITICAL` alerts, do not wait for a normal quiet period; send immediately per policy and optionally update the same incident afterward.

## 5. Time-Window Digesting

Digests collect events over a fixed interval, such as every 5 minutes or every hour. Unlike debouncing, the window close time is predetermined and is not pushed out by new events.

Example 5-minute digest for `WARN` alerts:

```text
From 10:00 to 10:05
- payment-api: 24 timeout errors (3 endpoints affected)
- inventory-api: 8 database retries
- deployment: 2 slow health-check warnings

Total: 34 events across 3 groups.
```

Digests are helpful when recipients care more about trends and counts than reacting to individual events. You can choose tumbling windows (10:00–10:05, 10:05–10:10) or sliding windows (the past 5 minutes at each run). Tumbling windows are easy to explain and avoid double-counting across windows; sliding windows are useful for dashboards but require care when sending so the same event is not repeated across multiple digests.

Do not put every severity into periodic digests. `ERROR` may need near-real-time delivery; `CRITICAL` usually must bypass digests and debounces. Digests should be reserved for deferrable information or follow-up summaries after immediate alerts.

## 6. Combining Policies by Severity

A practical policy can combine techniques:

| Severity | Recommended handling | Example |
| --- | --- | --- |
| `INFO` | Periodic digest, or drop if not actionable | Hourly summary of successful deployments |
| `WARN` | Grouping + debounce or short digest | Transient timeouts on the same service |
| `ERROR` | Fingerprint grouping, short debounce with `maxWait`; update thread as group grows | Ongoing production API errors |
| `CRITICAL` | Send immediately, bypassing digest/debounce; later update or merge repeated details | Production database disconnected or service outage |

When a debouncing group receives a higher-severity event, promote the severity and trigger an immediate flush if policy requires it. Never let a `CRITICAL` event be held back simply because the group was initially opened by a `WARN`.

Beyond severity, define exceptions by event type. For example, `deployment.completed` can be digested, whereas `deployment.failed` needs near-real-time delivery. Rules should be configured centrally alongside routing policies rather than scattered across listeners.

## 7. Persisting Accumulators Durably

Do not keep debounce state solely in a JVM `ConcurrentHashMap` or in-memory timer if the application runs multiple replicas or must recover across restarts. When a process dies, in-memory counters and flush schedules vanish; two replicas could also create two independent groups for the same group key.

An accumulator table might store:

```sql
CREATE TABLE notification_group_window (
    id UUID PRIMARY KEY,
    group_key VARCHAR(500) NOT NULL,
    window_started_at TIMESTAMPTZ NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    flush_at TIMESTAMPTZ NOT NULL,
    max_flush_at TIMESTAMPTZ NOT NULL,
    event_count BIGINT NOT NULL DEFAULT 0,
    severity VARCHAR(24) NOT NULL,
    sample_events JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(24) NOT NULL DEFAULT 'OPEN',
    lease_owner UUID,
    lease_until TIMESTAMPTZ,
    fencing_token BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_notification_group_due
    ON notification_group_window (status, flush_at);

CREATE UNIQUE INDEX uq_notification_group_open
    ON notification_group_window (group_key)
    WHERE status = 'OPEN';
```

Each window has its own ID. An appropriate unique constraint on `group_key` for the open generation lets multiple instances update the same accumulator safely. When a window transitions to `FLUSHING`, new events should enter the next generation instead of mutating the snapshot being sent. Generation separation ensures workers send a stable snapshot while new events continue to be collected.

When recording an event, execute within a transaction:

1. Insert `eventId` into the dedup table; stop if duplicate.
2. Find and lock the current `OPEN` accumulator for the group key, or create a new generation.
3. Increment `event_count`, update `last_seen_at`, severity, and sample events.
4. For debouncing, set `flush_at = min(now + quietPeriod, max_flush_at)`.
5. Commit the transaction.

Keep sample lists bounded, such as 5–10 representative events, while storing the full total count. Never store unbounded stack traces or sensitive payloads in JSONB.

## 8. Claiming and Flushing Groups Without Duplicates

The dispatcher periodically claims groups whose `flush_at` is due using short transactions. With PostgreSQL, `FOR UPDATE SKIP LOCKED` lets multiple workers divide groups among themselves:

```sql
WITH due AS (
    SELECT id
    FROM notification_group_window
    WHERE (
        status = 'OPEN'
        AND flush_at <= clock_timestamp()
    ) OR (
        status = 'FLUSHING'
        AND lease_until < clock_timestamp()
    )
    ORDER BY flush_at
    FOR UPDATE SKIP LOCKED
    LIMIT 50
)
UPDATE notification_group_window AS g
SET status = 'FLUSHING',
    lease_owner = gen_random_uuid(),
    lease_until = clock_timestamp() + INTERVAL '60 seconds',
    fencing_token = g.fencing_token + 1
FROM due
WHERE g.id = due.id
RETURNING g.*;
```

After claiming, commit the transaction before calling Slack. Never hold row locks while waiting on HTTP. The worker renders a snapshot from the accumulator and sends one message via `chat.postMessage`, or updates the incident's original message via `chat.update` if the group represents an existing incident.

When recording the outcome, only the current claim is allowed to finalize the generation:

```sql
UPDATE notification_group_window
SET status = 'SENT',
    lease_owner = NULL,
    lease_until = NULL
WHERE id = :window_id
  AND status = 'FLUSHING'
  AND lease_owner = :claim_id
  AND fencing_token = :fencing_token
  AND lease_until > clock_timestamp();
```

If the statement updates 0 rows, the worker lost its lease or a newer claim took over; do not overwrite status using the stale claim. The partial unique index guarantees at most one `OPEN` generation per group key; event-recording transactions must lock or insert a new generation once the prior generation has moved to `FLUSHING`.

After sending succeeds, record status `SENT`, `channel`, `ts`, and send timestamp. If the request times out, the outcome may be uncertain; do not unconditionally create a new message since Slack may already have received the request. Use event/window IDs to reconcile and apply the appropriate duplicate-handling policy.

Lease expiration allows another worker to take over if a process dies. Complete/retry operations must check claim ID or version so a stale worker cannot overwrite a newer worker's result. Because Slack does not check custom fencing tokens, serialize publishing per group/window key and read the latest snapshot before sending.

## 9. Rendering Readable Summaries in Slack

A good digest should answer: how many events occurred, which groups were affected, during what time range, what was the highest severity, and what should recipients do next.

Example text content:

```text
*Production Alert Summary — 10:00 to 10:05 UTC*
*34 events across 3 groups*

• *payment-api* — 24 timeout errors, 3 endpoints affected
• *inventory-api* — 8 database retries
• *deployment* — 2 slow health-check warnings

Highest severity: WARN
Details: https://monitoring.example.com/alerts
```

Block Kit can be used to organize headers, sections, fields, and a button to open a dashboard. Top-level `text` should still summarize the main message so notification previews and screen readers understand the digest.

When a group has too many events, do not dump the entire list into a single message. Keep the total count and a few representative samples, then link to dashboards/logs for details. Slack limits message sizes and block counts; the application should enforce its own content limits below API thresholds to avoid oversized payloads.

If using `chat.update` to refresh an open digest, store `channelId` and `messageTs`. If posting a new periodic digest, use `chat.postMessage` and persist the window ID so retries do not create unintended duplicate summaries.

## 10. Debounce and Digest in Java/Spring

Do not create a separate `ScheduledFuture` per event when traffic is high or multiple replicas run. In-JVM timers are hard to coordinate across instances and are lost on restart. Let the database store `flush_at`; a scheduled dispatcher simply queries due windows.

A business interface can separate recording from publishing:

```java
public interface NotificationAggregator {
    void record(NotificationEvent event);
}

public interface NotificationDigestPublisher {
    void publish(DueNotificationGroup group);
}
```

The service records events and updates accumulators within a transaction:

```java
@Service
public class SlackNotificationAggregator implements NotificationAggregator {
    private final NotificationGroupRepository groups;
    private final EventDedupRepository dedup;
    private final RoutingPolicy routing;

    public SlackNotificationAggregator(
        NotificationGroupRepository groups,
        EventDedupRepository dedup,
        RoutingPolicy routing
    ) {
        this.groups = groups;
        this.dedup = dedup;
        this.routing = routing;
    }

    @Transactional
    public void record(NotificationEvent event) {
        if (!dedup.insertIfAbsent(event.eventId())) {
            return; // Event was already recorded earlier.
        }

        Route route = routing.resolve(event);
        if (event.severity() == Severity.CRITICAL) {
            groups.enqueueImmediate(event, route);
            return;
        }

        GroupKey key = GroupKey.from(event, route);
        groups.accumulate(
            key,
            event,
            Duration.ofSeconds(10),
            Duration.ofMinutes(1)
        );
    }
}
```

Repository methods are abstractions that must be implemented with appropriate atomic/locking statements; this illustrative example is not a complete implementation. The `CRITICAL` branch must enter the immediate-send flow backed by an outbox/dispatcher, rather than calling Slack directly inside the accumulator transaction.

Scheduled dispatcher:

```java
@Component
public class NotificationDigestScheduler {
    private final NotificationGroupRepository groups;
    private final NotificationDigestPublisher publisher;

    @Scheduled(fixedDelayString = "${notification.digest.poll-delay:1000}")
    public void flushDueGroups() {
        List<DueNotificationGroup> due = groups.claimDue(50);
        for (DueNotificationGroup group : due) {
            publisher.publish(group);
        }
    }
}
```

In multi-instance environments, `claimDue` must use locking/leases and transition group states atomically as shown earlier. `publisher` sends outside the transaction, then updates the result guarded by claim/version. The poll interval setting does not replace debouncing: eligibility time is still governed by `flush_at`.

## 11. Preventing Lost Events at Flush Boundaries

A common race condition: the dispatcher claims a group to send right as a new event arrives. If the new event is added to the claimed snapshot, the worker may send the stale version and mark the entire group sent, losing the new event. Conversely, if the worker finishes sending and then a new event updates the same row, the system could resend the entire group and double-count.

The solution is window/generation separation:

1. An `OPEN` group accepts new events and updates `flush_at`.
2. When due, a transaction transitions that generation to `FLUSHING` and freezes the snapshot.
3. New events with the same group key create or update the next `OPEN` generation.
4. The worker sends the `FLUSHING` snapshot and marks it `SENT` by that generation's ID/version.
5. The next generation flushes independently when due.

With this approach, every event belongs to a specific generation and cannot mutate a snapshot after it is claimed. The unique constraint on `eventId` prevents an event from entering two generations. If you want to group generations into the same Slack thread, store `rootMessageTs` per incident/group key while keeping distinct IDs for each batch.

## 12. Content Limits and Noise Control

Grouping events does not mean sending a giant message. Enforce bounds:

- Maximum number of sample events displayed in a digest.
- Character limits on summaries and individual fields.
- Maximum number of groups in a single message; if exceeded, split into multiple messages or send only high-priority groups.
- Digest frequency limits per channel/workspace.
- Maximum messages per incident within a time window.
- Retention period for accumulator and dedup records.

When hitting limits, preserve total counts and the highest-value samples, and note how many events were truncated. Never trim highest severity, first/last timestamps, or links to details. For continuously repeating notices, update the same parent message instead of creating a new message per batch.

If Slack returns HTTP 429, honor `Retry-After` and preserve the pending snapshot. Do not create a new digest for the same generation while the previous send attempt has an uncertain outcome. Application-level frequency limits should work alongside Slack's rate limits; grouping does not replace a rate limiter.

## 13. Testing Deduplication, Debounce, and Digest

Tests should verify both aggregated numbers and send timing:

| Scenario | Expected outcome |
| --- | --- |
| Same `eventId` sent twice | Count increments only once |
| Two events with same group key inside quiet period | Merged into the same generation |
| New event arrives before `flush_at` | Debounce pushes `flush_at` forward |
| Events arrive continuously | `maxWait` still forces the group to flush |
| `CRITICAL` arrives in a `WARN` group | Severity is promoted and critical alert bypasses debounce per policy |
| Digest tumbling window closes | One summary covering the exact time window |
| Process restarts before flush | Durable accumulator is still sent by a worker after restart |
| Two dispatchers claim simultaneously | Only one worker owns each generation |
| Event arrives while generation is `FLUSHING` | Event enters the new generation and is not lost from the in-flight snapshot |
| Slack times out after possible post | Handled as `UNKNOWN` with duplicate risk; not blindly re-flushed |
| Digest exceeds payload limits | Content is truncated/split per policy |
| Slack returns 429 | Batch is preserved and waits per `Retry-After` |

In unit tests, use a fake `Clock` to test quiet periods, max waits, and window boundaries. Use a real database or Testcontainers to test transactions, unique event IDs, upserts, and `SKIP LOCKED`. Mock the Slack API to confirm each generation produces requests only per policy. Test race conditions with two workers and barriers to force an event to arrive right as the dispatcher transitions a group to `FLUSHING`.

## 14. Metrics and Operations

Track the following metrics to evaluate whether grouping reduces noise while retaining signal:

- Total incoming events and deduplicated event counts.
- Number of groups/generations created and actual Slack messages sent.
- Compression ratio: incoming events divided by messages sent.
- Latency from first/last event to digest send time.
- Groups hitting `maxWait`, overdue unflushed groups, and age of the oldest `OPEN` group.
- Events with promoted severity or bypassing debounce/digest.
- Samples truncated due to payload limits.
- Slack 429 counts, retries, and generations transitioning to `UNKNOWN`/`DEAD`.

Alert if `CRITICAL` events enter a digest, an accumulator gets stuck in `FLUSHING`, or the oldest due group breaches SLA. Logs should include normalized `groupKey`, generation ID, event count, window start/end, route, and Slack message ID; do not log sensitive payloads or tokens.

## 15. Application Principles

- Use stable event IDs to deduplicate before incrementing counters.
- Choose group keys by service, environment, error family, and route; avoid keying by individual request IDs or timestamps.
- Use debouncing for brief bursts, and always set `maxWait` so delays cannot be infinite.
- Use digests for deferrable alerts and periodic reports; do not hold `CRITICAL` alerts in digests.
- Persist accumulators durably to coordinate multiple replicas and recover across restarts.
- Separate generations on flush so new events never mutate an in-flight snapshot.
- Claim batches atomically, call Slack outside transactions, and handle timeouts/429s per reliability policy.
- Cap sample counts, message sizes, and per-channel frequency.
- Measure compression ratio, latency, truncated events, and bypassed alerts to evaluate quality.

Deduplication eliminates replays, grouping merges related events, debouncing waits for bursts to settle, and digesting creates periodic summaries. Combining these techniques with durable storage, explicit generations, and severity exceptions allows a Java/Spring application to cut Slack message volume while preserving critical alerts and diagnosability.
