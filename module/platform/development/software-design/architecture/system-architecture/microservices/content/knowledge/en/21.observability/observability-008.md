# Monitoring Queue Lag, Projection Lag, and Saga Progress

> **Topic:** Software Design / Software Architecture / System Architecture / Microservices  
> **Knowledge Area:** Observability  
> **Objective:** Learn how to detect delayed asynchronous work, measure read-model projection freshness, and identify stalled sagas; combine metrics, logs, traces, and durable state to investigate and recover safely.

## 1. Why API Success Does Not Mean the Workflow Is Complete

In microservices, an order API may simply confirm receipt of a command and commit source records. Remaining work runs asynchronously via an outbox, message broker, consumers, and one or more sagas. An HTTP `202` or `200` at one step does not prove screens show updated data, payments settled, or inventory was reserved.

~~~text
Client
  |
  | POST /orders
  v
Order API
  |
  | Transaction: Order + Outbox
  v
Order DB
  |
  +-- Outbox Relay --> Broker / Queue
                         |
             +-----------+-------------+
             |                         |
             v                         v
      Order Projection          Saga Coordinator
             |                         |
             v                         +--> Reserve Inventory
        Read Model                     +--> Authorize Payment
             |                         +--> Confirm Order
             v                         \--> Compensate on error
        GET /orders/{id}
~~~

Suppose `OrderCreated` commits, yet the outbox relay stops publishing events. The broker queue shows zero lag because **events never reached the broker**. Users querying the Order Read Model see stale data, while the saga stalls waiting for an event to advance. Looking solely at CPU, HTTP statuses, or broker queue counts misses the failure completely.

A healthy asynchronous flow must answer three independent questions:

- **Queue:** how many messages are waiting, how long have they waited, and how fast are consumers draining them?
- **Projection:** how recently were source changes reflected in the read model, and are projections complete and accurate?
- **Saga:** what state is each business workflow in, has it made valid transitions, and will it finish before its deadline?

These three progress indicators can diverge. An empty queue does not guarantee an accurate read model; a fresh projection does not guarantee Payment succeeded; a saga emitting continuous heartbeats does not mean business work is advancing.

## 2. Concepts to Distinguish

| Concept | Meaning | Typical Unit / Signal |
|---|---|---|
| Queue backlog | Messages queued or awaiting completion acknowledgment per convention | messages |
| Consumer offset lag | Distance between partition end offset and consumer group committed offset | records/offsets |
| Queue waiting time | Time from broker acceptance until a consumer starts processing | ms, seconds |
| Processing time | Time spent executing business logic for one message | ms, seconds |
| Oldest pending age | Age of the oldest unfinished message | seconds, minutes |
| Outbox publication lag | Time from source transaction commit to outbox event publish | ms, seconds |
| Projection lag | Delay from source change until reflected/visible in the read model | seconds |
| Projection checkpoint | Last event position or version durably applied | offset, version, sequence |
| Saga progress | Durably persisted workflow state and transition history | state, version, transition |
| Saga age / step age | Elapsed time since the saga or current step started | seconds, minutes |
| Saga terminal duration | Time from saga start to a terminal state | seconds, minutes |

The single word "lag" can refer to vastly different units. A dashboard showing `lag = 200` without stating 200 messages, 200 ms, or 200 versions invites misinterpretation. Metric names, descriptions, units, and completion boundaries must be standardized between development and operations.

## 3. Marking Timestamps Along an Event's Path

An event passes through distinct milestones:

~~~text
T0  Source transaction committed
T1  Outbox relay published event
T2  Broker accepted message
T3  Consumer started handling message
T4  Projection/business side effect committed
T5  Broker acknowledgment/checkpoint committed
T6  Read API/cache/index shows the new state
T7  Saga reaches a terminal state, if applicable
~~~

From these timestamps:

- Outbox delay = `T1 − T0`.
- Broker queue wait = `T3 − T2`.
- Consumer processing duration = `T4 − T3`.
- Checkpoint/ack delay = `T5 − T4`.
- Projection end-to-end visibility delay = `T6 − T0`.
- Saga terminal duration = `T7 − saga.startedAt`.

Do not mechanically sum intervals when branches run in parallel or caches/indexes update asynchronously. Specify clearly that `T4` means **durably committed**—not merely calling a save method—and `T6` means users or target APIs actually observe the new data.

**Clocks are also an observability dependency.** Measure intra-process durations using monotonic clocks whenever possible. Cross-service comparisons need reliable timestamps and time synchronization. If source and consumer clocks drift, calculated latencies can turn negative or artificially high. Whenever clamping negative values to `0` to keep histograms valid, also count clock-skew anomalies so measurement defects are never hidden.

## 4. Queues: Tracking Count, Age, and Throughput

### 4.1. Offset Lag in Kafka

For each partition `p` of a consumer group, approximately:

~~~text
lag(p) = endOffset(p) − committedOffset(group, p)

totalLag = SUM(lag(p))
worstPartitionLag = MAX(lag(p))
~~~

Exact semantics depend on the offset-inspection tool and consumer commit behavior. Some consumers commit offsets upon receipt, others after processing; know what the checkpoint represents. In Kafka, committing an offset does not guarantee downstream database writes succeeded. Acking/committing before writing the projection can show `lag = 0` while losing updates on a crash.

**Never look solely at total lag.** If a topic has 12 partitions and 90% of backlog sits on partition 7, adding more workers will not help if one sequential consumer owns that partition. Check key skew, poison messages, hot DB rows, and per-partition processing times.

### 4.2. Backlog Count vs. Drain Time in Seconds

Suppose a queue holds 18,000 messages and consumers process 500 messages/second with no new arrivals:

~~~text
Ideal drain time = 18,000 / 500 = 36 seconds
~~~

If producers continue publishing 400 messages/second, net drain rate drops to 100 messages/second:

~~~text
Estimated drain time = 18,000 / (500 − 400) = 180 seconds
~~~

This steady-state estimate ignores retries, partition skew, DB bottlenecks, and load shifts. Whenever producer rate meets or exceeds successful consumer rate, the backlog cannot drain under current capacity.

A queue with 5 messages where the oldest has waited 20 minutes can be far worse than a queue with 10,000 messages that drains in seconds. Track **oldest pending age**, queue wait p95/p99, incoming rate, and successful processing rate alongside backlog count.

### 4.3. Technical Signals to Collect

| Logical Metric | Meaning |
|---|---|
| `incoming_messages_total` | Messages accepted by broker; query via rate |
| `successful_messages_total` | Events validly processed and committed |
| `delivery_attempts_total` | Consumer receive/processing attempts, including retries |
| `queue_backlog_messages` | Remaining queued work |
| `queue_oldest_pending_age_seconds` | Age of oldest unprocessed message |
| `queue_wait_seconds` | Distribution of broker wait times |
| `consumer_processing_seconds` | Distribution of handler execution times |
| `consumer_inflight_messages` | Messages currently in progress |
| `retry_attempts_total` | Retries grouped by error class |
| `dead_letter_messages` | Messages failing retry policy and sent to DLQ |
| `consumer_rebalance_total` | Frequency of partition reassignments |
| `checkpoint_commit_failures_total` | Errors persisting progress or acks |

Counting delivery attempts differs from counting **unique committed business events**. Retrying one message three times does not complete three business operations. Track unique events using event IDs, dedup markers, or durable transitions.

### 4.4. Easy-to-Misread Queue Signals

- **No new events:** `lag = 0` even if every consumer is dead. Pair with heartbeats or source activity signals to confirm pipeline liveness.
- **Unpublished outbox:** broker lag is `0`, yet source data is ahead of the read model.
- **Premature acks:** offsets advance before durable DB writes; charts look clean while correctness breaks.
- **Poison message:** one unparseable message retries forever, blocking every subsequent message on that partition.
- **Separate retry queues:** main queue lag drops while work moves to a retry queue; business work remains unfinished.
- **DLQ:** messages may count as "processed" at the broker layer while still requiring operator action or reconciliation to close the business workflow.
- **Key skew:** one hot partition piles up backlog while other partitions sit idle.
- **Backpressure:** broker lag looks small while producers block upstream before publishing; monitor upstream too.

## 5. Projections: Monitoring Freshness and Correctness

A projection builds a read-optimized view from events or authoritative records—for example, Order DB as the write source and Order Read Model serving lookup screens. Under CQRS, source and projection are often **eventually consistent**.

~~~text
Order DB (source of truth)
  |
  | OrderCreated v1
  | PaymentAuthorized v2
  | OrderConfirmed v3
  v
Outbox / Broker
  |
  v
Projection Consumer
  |
  +-- Validate event
  +-- Deduplicate
  +-- Apply in valid order
  +-- Store checkpoint
  v
Order Read Model
  |
  v
Read API + Cache / Search index
~~~

Four key observability dimensions:

1. **Freshness:** how current is read data compared to source updates?
2. **Progress:** up to which checkpoint/version has the projection applied?
3. **Completeness:** which events are missing, skipped, retrying, or in the DLQ?
4. **Correctness:** do projected states and fields match transition rules?

A projection whose last offset equals the broker end offset can still be wrong if code skipped events or applied them out of order.

### 5.1. End-to-End Projection Freshness

A user-aligned metric:

~~~text
visibilityDelay(event)
  = time_when_read_API_returns_state_from_event
    − source_commit_time(event)
~~~

Illustrative example:

| Milestone | Timestamp |
|---|---:|
| Order DB commit | 12:00:00.000 |
| Outbox publish | 12:00:00.100 |
| Broker accepts | 12:00:00.120 |
| Projection consumer starts | 12:00:01.500 |
| Read Model commits | 12:00:01.620 |
| Cache invalidates / API sees new state | 12:00:01.900 |

Read-model commit lag is 1.62 seconds; API visibility lag is 1.90 seconds. Measuring only the consumer's 120 ms handler time misses most of the delay. Name metrics to distinguish **apply lag** from **visibility lag**.

When search indexes require refresh intervals or caches carry TTLs, `T6` matters more than when the DB write returned success.

### 5.2. Source Watermark vs. Projection Checkpoint

To tell whether a projection is behind, compare against a source reference:

~~~text
Source watermark:   newest committed source event/sequence
Applied checkpoint: newest safely applied event/sequence
Checkpoint gap:     difference within the same scope
~~~

Scope is critical: partitions, streams, shards, or aggregates have independent orderings. Never subtract versions across distinct aggregates as though they share a global sequence.

When the source emits no new events, the `last_applied` timestamp ages even though the projection is completely caught up. Alerting solely on `now − last_applied` produces false positives. Combine watermarks, meaningful heartbeats, and expected traffic to tell an **idle source** from a **stalled projection**.

### 5.3. Idempotency, Ordering, and Checkpoints

Events can arrive at-least-once. Consumers must handle duplicates safely—usually via event IDs or aggregate versions—and never regress a read model to an older state.

Keep projection writes and checkpoint updates in the same transaction when possible, or design explicit recovery when they span separate stores. Ack the broker only after the durable boundary. If a crash occurs after DB commit but before ack, redelivery must remain idempotent.

Never assume receiving `version = 5` guarantees `version = 4` already arrived. Depending on contract, buffer, retry, reconcile, or rebuild the aggregate from source.

### 5.4. Rebuilds, Replays, and Backfills

When rebuilding a projection from historical events, event timestamps may be months old; `now − event_timestamp` grows huge even while the replay runs smoothly.

Explicitly separate operating modes:

- **Live:** processing current traffic serving users.
- **Rebuild:** constructing a new read model from history.
- **Backfill:** patching or supplementing historical records.
- **Catch-up:** a new projection catching up to live state before cutover.

Track rebuild epoch, start/current/target checkpoints, remaining events, processing rate, mismatch counts, and when the new projection is eligible to serve live traffic. Never mix replay SLIs with live freshness SLIs.

## 6. Sagas: Tracking Stateful Progress

A saga coordinates local transactions across multiple services. In orchestration, a coordinator drives next steps; in choreography, services react to events. Either way, the system must know which workflows are running, which step completed, and how to recover.

Example order saga:

~~~text
CREATED
   |
   v
RESERVING_INVENTORY
   |
   v
WAITING_FOR_PAYMENT
   |                   \
   | success            \ failure / timeout
   v                     v
CONFIRMING_ORDER      COMPENSATING
   |                     |
   v                     +--> Release Inventory
COMPLETED                 +--> Void Payment Authorization (if needed)
                         |
                         +--> COMPENSATED
                         \--> MANUAL_INTERVENTION_REQUIRED
~~~

**Meaningful business state transitions differ from technical heartbeats.** A worker may keep logging "retrying" while the saga sits stuck in `WAITING_FOR_PAYMENT` for 30 minutes. An `AuthorizePayment sent` command only proves a message went out—not that Payment confirmed or committed any side effect.

### 6.1. Durable Saga Records

Conceptual schema:

~~~json
{
  "sagaId": "saga-7f24",
  "sagaType": "ORDER_PLACEMENT",
  "businessReference": "order-123",
  "state": "WAITING_FOR_PAYMENT",
  "stateVersion": 7,
  "startedAt": "2026-11-12T01:00:00Z",
  "stateEnteredAt": "2026-11-12T01:00:02Z",
  "lastTransitionAt": "2026-11-12T01:00:02Z",
  "deadlineAt": "2026-11-12T01:00:30Z",
  "retryCount": 1,
  "terminal": false,
  "lastErrorClass": null,
  "correlationId": "correlation-abc"
}
~~~

Fields vary by platform, yet at minimum include saga identity, saga type, state, transition version/sequence, start time, last transition time, deadline, terminal outcome, and recovery/reconciliation references. Keep PII and secrets out of records and logs.

### 6.2. Three Levels of Progress

| Level | Question | Evidence |
|---|---|---|
| Infrastructure progress | Is the consumer/coordinator alive? | Heartbeats, poll counts, process health |
| Workflow progress | Did the saga advance validly? | Durable transition, incremented `stateVersion` |
| Business completion | Did the final outcome succeed cleanly? | Completed, rejected, compensated, or manual action |

Never infer business completion from infrastructure progress. A workflow can keep retrying indefinitely without making any meaningful state progress.

### 6.3. Stuck Sagas, Deadlines, and Terminal States

Key durations:

~~~text
sagaAge = now − startedAt
stepAge = now − stateEnteredAt
timeSinceTransition = now − lastTransitionAt
timeToDeadline = deadlineAt − now
terminalDuration = terminalAt − startedAt
~~~

A saga might legitimately wait 20 minutes for a third-party callback, whereas an internal DB step should take seconds. Configure timeouts and alerts by `sagaType` and `state`—never apply one global threshold to every step.

Terminal states must be defined unambiguously:

- **COMPLETED:** business flow succeeded.
- **REJECTED/FAILED:** unsuccessful termination with consequences handled per contract.
- **COMPENSATED:** intermediate reversible side effects were undone.
- **MANUAL_INTERVENTION_REQUIRED:** requires tracked human resolution with an owner and SLA.

Never mark fake terminal states merely to shrink active saga counts. While compensation awaits confirmation, keep it in an active compensating state and monitor it separately.

### 6.4. Concurrency Races and Late Events

Two workers may receive a callback and a timeout simultaneously; use optimistic locking, compare-and-set/version checks, or transactions so only one valid transition commits.

A `PaymentAuthorized` callback arriving after a saga moved to `COMPENSATING` must not silently flip the state back to `COMPLETED`. Define policies for reconciliation, late callbacks, and compensation based on actual committed side effects. For payments, avoid blind retries after timeouts until you verify whether the third party already executed the charge.

## 7. Connecting Metrics, Logs, Traces, and Durable State

| Source | Strengths | Limitations |
|---|---|---|
| Metrics | Trends, dashboards, alerts, throughput, distributions | Does not store per-event or per-saga detail |
| Distributed traces | Cross-service path and wait intervals | Sampling, retention; async can split traces |
| Structured logs | Per-event/step/error diagnostics | Storage cost, potential data exposure |
| Durable state / checkpoints | Authoritative progress for replay or resume | Requires transaction, schema, and access design |
| Reconciliation | Catches divergence between source, read models, and side effects | Can be costly and non-instantaneous |

Never use traces as the sole source of truth for multi-hour sagas. Traces expire or get sampled out; sagas need persisted state and explicit recovery rules.

### 7.1. Correlation and Causation

An event envelope may include:

~~~json
{
  "eventId": "evt-b81",
  "eventType": "OrderConfirmed",
  "aggregateId": "order-123",
  "aggregateVersion": 3,
  "sourceCommittedAt": "2026-11-12T01:00:00Z",
  "correlationId": "request-456",
  "causationId": "evt-previous",
  "sagaId": "saga-7f24",
  "schemaVersion": 1
}
~~~

- **`eventId`:** enables deduplication and identifies a specific event.
- **`correlationId`:** links steps sharing a business request/workflow context.
- **`causationId`:** points to the immediate event/command that triggered this event.
- **`sagaId`:** links to the workflow state machine.
- **`aggregateVersion`:** determines ordering within an aggregate's scope.

Propagate trace context in message headers to create publish/consume spans or links. For long-running async workflows, span links usually express causality better than keeping a parent span open for hours. Never place access tokens, PII, or sensitive payloads in trace baggage or span attributes.

### 7.2. Structured Logging

Example of a useful transition log:

~~~json
{
  "event": "saga_state_transition",
  "sagaType": "ORDER_PLACEMENT",
  "sagaId": "saga-7f24",
  "fromState": "RESERVING_INVENTORY",
  "toState": "WAITING_FOR_PAYMENT",
  "stateVersion": 7,
  "correlationId": "request-456",
  "outcome": "committed"
}
~~~

Logs should distinguish attempted, committed, and rejected transitions. Never log tokens, passwords, payment card details, private event payloads, or unnecessary customer info. Enforce retention, access control, and redaction policies.

## 8. Minimal Metric Set

| Logical Metric | Type | Appropriate Breakdown Labels |
|---|---|---|
| `outbox_pending_messages` | Gauge | `producer`, `environment` |
| `outbox_oldest_pending_age_seconds` | Gauge | `producer` |
| `queue_backlog_messages` | Gauge | `queue`, `consumer_group` |
| `queue_worst_partition_lag` | Gauge | `topic`, `consumer_group` |
| `queue_oldest_pending_age_seconds` | Gauge | `queue`, `consumer_group` |
| `queue_wait_seconds` | Histogram | `consumer_type` |
| `consumer_processing_seconds` | Histogram | `consumer_type`, `result` |
| `consumer_processed_total` | Counter | `consumer_type`, `result` |
| `consumer_retry_attempts_total` | Counter | `consumer_type`, `error_class` |
| `dead_letter_messages` | Gauge/Counter per semantics | `queue`, `error_class` |
| `projection_checkpoint_gap` | Gauge | `projection`, `shard` |
| `projection_visibility_delay_seconds` | Histogram | `projection`, `operation_class` |
| `projection_reconciliation_mismatch` | Gauge/Counter | `projection`, `environment` |
| `saga_active` | Gauge | `saga_type`, `state` |
| `saga_transition_total` | Counter | `saga_type`, `from_state`, `to_state` |
| `saga_step_age_seconds` | Gauge/Histogram per method | `saga_type`, `state` |
| `saga_terminal_duration_seconds` | Histogram | `saga_type`, `outcome` |
| `saga_compensation_failures_total` | Counter | `saga_type`, `step` |

Gauges reflect current levels, counters track cumulative events, and histograms capture distributions for p95/p99. Align names, units, and update semantics with your telemetry stack to avoid ambiguity.

**Cardinality matters:** keep labels to bounded sets such as `service`, `environment`, `queue`, `saga_type`, `state`, `result`, or `error_class`. Never put `orderId`, `eventId`, `sagaId`, `userId`, `traceId`, raw URLs, or emails into metric labels—series explode and sensitive data leaks. Keep detailed IDs in access-controlled logs, traces, and queries.

### 8.1. Interpreting Progress Correctly

If `processed_total` rises while lag also rises, consumers are working yet **slower than producers**. If `processed_total` stalls while source watermark and oldest age climb, the pipeline has stopped advancing. Rising active saga counts with steady terminal rates may simply reflect higher incoming traffic; inspect oldest age and step age alongside counts.

For per-partition metrics, avoid unbounded dynamic IDs; partition IDs are bounded per topic, though topics with thousands of partitions still require series-budget checks.

## 9. Java/Micrometer Example: Measuring After Commit

A clean pattern measures queue wait upon receipt, processing duration inside the handler, and records `"success"` only after the read model commits and the checkpoint persists per contract.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class OrderProjectionConsumer {
    private final MeterRegistry metrics;
    private final Clock clock;
    private final ProjectionStore projectionStore;

    public OrderProjectionConsumer(
            MeterRegistry metrics,
            Clock clock,
            ProjectionStore projectionStore
    ) {
        this.metrics = metrics;
        this.clock = clock;
        this.projectionStore = projectionStore;
    }

    public void handle(OrderEvent event, Ack ack) {
        Instant started = clock.instant();
        Duration wait = Duration.between(
                event.brokerAcceptedAt(), started
        );

        // Never use eventId or orderId as metric labels.
        metrics.timer(
                "async.queue.wait",
                "consumer", "order_projection"
        ).record(wait.isNegative() ? Duration.ZERO : wait);

        Timer.Sample sample = Timer.start(metrics);
        String outcome = "failure";

        try {
            // Transaction must handle duplicates and checkpoints
            // within the appropriate durability boundary.
            projectionStore.applyIdempotentlyAndCommit(event);
            ack.acknowledge(); // Only after durable commit.
            outcome = "success";
        } finally {
            sample.stop(metrics.timer(
                    "async.processing",
                    "consumer", "order_projection",
                    "outcome", outcome
            ));
            metrics.counter(
                    "async.processed",
                    "consumer", "order_projection",
                    "outcome", outcome
            ).increment();
        }
    }
}
~~~

`OrderEvent`, `ProjectionStore`, and `Ack` are illustrative interfaces explaining the pattern rather than built-in Spring APIs. Production implementations must handle the dual-resource window where DB commit succeeds and the process crashes before ack: events will be redelivered, so consumers must remain idempotent.

Also evaluate reliability of `brokerAcceptedAt` and `Clock`. Cross-host clock skew distorts queue wait times. For in-process processing duration, Micrometer `Timer` uses the library's monotonic timing source.

### 9.1. Counting Saga Transitions After Persisting State

~~~java
void recordCommittedTransition(
        MeterRegistry registry,
        SagaType type,
        SagaState from,
        SagaState to
) {
    registry.counter(
            "saga.transitions",
            "type", type.metricName(),
            "from", from.metricName(),
            "to", to.metricName()
    ).increment();
}
~~~

Invoke only after a durable state transition commits. If transition events can be reprocessed and double-count metrics, enforce deduplication or define the counter explicitly as counting attempts. For exact completed saga counts, reconcile against durable terminal states.

### 9.2. Querying Overdue Active Sagas

Conceptual SQL example:

~~~sql
SELECT saga_type,
       state,
       COUNT(*) AS active_count,
       MAX(EXTRACT(EPOCH FROM
           (CURRENT_TIMESTAMP - state_entered_at)))
           AS oldest_step_age_seconds
FROM saga_instance
WHERE terminal = FALSE
GROUP BY saga_type, state;
~~~

On very large tables, never execute full-table scans on every metric scrape. Use indexes on state/time, summary tables, batched scans, or materialized counters with suitable consistency. Use aggregated counts for alerting, while reading individual saga records and side effects before executing recovery actions.

## 10. User-Outcome SLIs and SLOs

An **SLI** measures quality; an **SLO** sets a target on that SLI. Choose metrics reflecting user experience and business correctness rather than merely picking easy-to-emit counters.

### 10.1. Projection SLI

Example:

~~~text
freshnessSuccessRatio
  = eligible source changes visible via Read API within <= 5 seconds
    / total eligible source changes
~~~

Illustrative SLO: "99% of `OrderCreated`/`OrderConfirmed` updates are reflected in the Order Read API within 5 seconds over a rolling 28-day window." Adjust thresholds for product needs, live vs. rebuild mode, and clock accuracy.

### 10.2. Queue Processing SLI

~~~text
processingWithinBudgetRatio
  = distinct valid events committed successfully within <= 10 seconds of broker accept
    / distinct valid events received and mature enough to evaluate
~~~

Never count messages routed to a DLQ as business success until their side effects are resolved. Define the denominator over mature cohorts so stuck events are never dropped from statistics.

### 10.3. Saga Terminal SLI

~~~text
terminalWithinBudgetRatio
  = eligible sagas reaching a valid terminal state within <= 30 seconds
    / total sagas started and mature enough to evaluate
~~~

Do not compute duration solely over completed sagas: permanently hung sagas vanish from completed sets and cause **survivorship bias**. Separate "valid technical termination per contract" from "business success." A properly `REJECTED` saga is a valid termination, whereas order placement success is a distinct business SLI.

### 10.4. Actionable Alerts

- Both queue oldest age and backlog rising for several minutes: distinguish dead consumers, slow processing, and producer spikes.
- Pending outbox rising while broker lag stays `0`: check the outbox relay publisher.
- Projection source watermark advancing while applied checkpoint stalls or visibility p99 breaches SLO: inspect consumers, DB, and caches.
- Active sagas sitting in a state past deadline: inspect step state and side effects—never blindly replay.
- Compensation failures or manual intervention backlogs rising: escalate for business investigation.
- Config or release version change coinciding with rising lag: check retries, concurrency, timeouts, and schema compatibility.

Tune thresholds, windows, and burn rates to traffic volume to avoid paging on brief spikes. Under low or silent traffic, combine heartbeats/synthetic events with reliable source watermarks.

## 11. Recommended Dashboard Layout

A workflow-level dashboard can organize into four sections:

**Section 1 — Ingestion & Outbox:** source commit rate, outbox pending count/oldest age, publish failures, broker accept rate, config revision.

**Section 2 — Queue & Consumer:** incoming rate, processing success/error rate, total lag, worst partition lag, oldest pending age, processing p95/p99, retries, DLQs, rebalances.

**Section 3 — Projection:** source watermark, applied checkpoint, checkpoint gap, visibility p95/p99, live/rebuild mode, reconciliation mismatches, cache/index refresh lag.

**Section 4 — Saga:** started/terminal rates, active counts by state, step age, overdue counts, compensation rate/failures, dependency errors, and access-controlled lookup links by `sagaId`.

Filter by `environment`, `region`, `service`, and `workflow_type`. In multi-tenant platforms, group by tier or approved key tenants rather than creating one label per tenant.

Dashboards should link to logs and traces via `correlationId`; operators can inspect `sagaId` or `orderId` inside access-controlled lookup tools without turning them into metric label series.

## 12. Runbook: When Users Report "My Order Is Still Processing"

**Step 1 — Verify symptoms:** identify order type, affected user count, tenant, region, time window, and source status. Confirm whether the API's `202` means "accepted" or "completed" per contract.

**Step 2 — Check source and outbox:** did Order DB commit? Are outbox events pending? If pending rises, check the relay, serialization, broker permissions, or connectivity.

**Step 3 — Check the broker:** did events reach the topic/partition? What is consumer group lag? Inspect hot partitions and oldest age rather than total backlog alone.

**Step 4 — Check consumers and DLQs:** inspect successful throughput, processing p99, retry classes, poison events, rebalances, dependency latency, and checkpoints/acks. If messages hit a DLQ, ensure an owner resolves the business impact.

**Step 5 — Check the projection:** has the checkpoint applied the event? Is the read-model DB current? If the DB is fresh while the API returns stale data, inspect search indexes, cache invalidation, read replicas, and routing.

**Step 6 — Check the saga:** what is its durable state? Which step passed its deadline? Did Payment/Inventory side effects actually commit? Did callbacks arrive late or duplicated? Has compensation started and is it failing?

**Step 7 — Recover under control:** fix dependencies, shed load, quarantine poison events, tune bounded retry/backoff, redrive DLQs with deduplication, replay/rebuild projections, or reconcile sagas. For Payments and non-idempotent actions, check actual side effects and idempotency before retrying.

**Step 8 — Verify recovery:** backlog drains, projection catches up with accurate data, sagas terminate cleanly, overdue/compensation spikes clear, and no duplicate transactions occurred.

## 13. Commonly Misinterpreted Scenarios

| Symptom | Queue | Projection | Saga | Hypotheses to Check |
|---|---|---|---|---|
| Outbox relay died | Broker lag may be `0` | Read model stale | Missing events to advance | Pending outbox, publish failures |
| Projection consumer slow | Lag/oldest age rising | Freshness dropping | May be normal | DB writes, pool, partition skew |
| Cache not invalidated | Queue normal | API serves stale view | May be completed | Cache, search index, replica lag |
| One poison message | One partition stalled | Subset of aggregates stale | Some sagas stuck | Contract, retries, DLQ |
| Payment callback lost | Queue may be normal | May be current | `WAITING_PAYMENT` overdue | Callback routing, reconciliation |
| Compensation failing | Retries rising | Intermediate state | `COMPENSATING` prolonged | Side effects, idempotency |
| Projection rebuild | Huge lag vs. history | New read model not ready | Live sagas may be normal | Rebuild epoch and cutover |
| Clock skew | Negative/erratic durations | Skewed SLIs | Wrong age calculations | NTP, timestamp ownership |
| Consumer acks before commit | Low lag | Missing events | Long waits | Durability, ordering |

Treat this table as investigation leads rather than a 1:1 mapping from metrics to causes. Confirm with checkpoints, traces, and source records.

## 14. Testing Observability and Recovery

| Controlled Fault Injection | Expected Signals | Correctness to Verify |
|---|---|---|
| Pause consumer temporarily | Lag and oldest age rise; processed rate drops | Zero lost events after resume |
| Throttle consumer speed | Producer rate exceeds consumer rate | Backlog drains once capacity increases |
| Pause outbox relay | Outbox age rises; broker lag stays flat | Zero lost source events |
| Slow projection DB | Processing p99 and checkpoint gap rise | Read model remains consistent |
| Send duplicate events | Duplicate signal rises | Zero duplicate records or side effects |
| Reorder event versions | Version mismatch / buffering / retries | Aggregate state never regresses |
| Inject poison message | Bounded retries then DLQ | Partition is not blocked forever |
| Trigger rebuild | Separate replay progress metrics | Live freshness is not misreported |
| Drop payment callback | Saga step age exceeds deadline | Reconciliation/compensation triggers properly |
| Two workers race on one saga | Conflict/version signal | Only one valid transition commits |
| Introduce clock skew in test env | Negative-duration / clock-skew metric | SLOs are not artificially prettified |

Tests touching payments or real data must run in isolated environments or strictly approved scopes. Fault injection succeeds when telemetry surfaces the right symptoms, alerts fire appropriately, and recovery preserves data integrity.

## 15. Anti-Patterns to Avoid

**"Consumer lag = 0, so the system is definitely healthy."** Events may be stuck before the broker, sitting in retry/DLQ queues, or acked without committing the read model.

**"Use `lastProcessedAt` alone to detect staleness."** When no new events arrive, an old timestamp is normal. Compare against source watermarks and expected traffic.

**"Measure saga duration only on completed records."** Stuck sagas never finish and disappear from statistics, creating **survivorship bias**. Track active/overdue counts and step ages.

**"Logs alone suffice for saga progress."** Logs can be sampled, dropped, or expire. Only durable state enables recovering long-running workflows.

**"Moving a message to the DLQ means the job is done."** A DLQ is a technical error state; business compensation or customer notification may still be unresolved.

**"Adding more consumers always clears backlog."** Partition counts, hot keys, DB connection limits, or downstream saturation may be the true ceiling. Blind scaling can break dependencies.

**"Retries are harmless."** Retrying payments or side-effectful commands without knowing prior results causes duplicate charges. Enforce idempotency, state reconciliation, and strict retry rules.

**"Putting `orderId`/`sagaId` in metric labels helps debugging."** Cardinality explodes; use access-controlled logs and traces instead.

**"Queue latency and projection latency are the same number."** Projection latency also includes outbox publish delay, consumer execution, DB commits, and cache/index visibility.

## 16. Case Study Exercise

An Order system flows Gateway → Order API → Outbox → Kafka → Projection and Saga Coordinator. SLOs: 99% of Order changes visible in reads within 5 seconds; 99% of standard sagas reach a terminal state within 30 seconds.

At one observation point:

~~~text
Outbox oldest age:             0.2 seconds
Kafka total lag:             9,000 records
Worst partition lag:         7,000 records
Projection processing p99:      40 ms
Projection visibility p99:      22 seconds
Saga WAITING_PAYMENT:        1,100 active
Oldest WAITING_PAYMENT age:     95 seconds
Payment error rate:             rising
~~~

**Questions:**

1. Why is projection processing p99 only 40 ms while visibility p99 is 22 seconds?
2. Why is worst partition lag more informative here than total lag?
3. What does the low outbox age confirm, and what does it leave unconfirmed?
4. Does a high count of `WAITING_PAYMENT` sagas prove Payment failed? Which source of truth must you inspect?
5. Which alerts should protect the projection and saga SLOs?
6. How can the system recover without creating duplicate payments?

**Hints:** examine message age and wait times on the hot partition, compare source watermarks against applied checkpoints and cache visibility. For sagas, inspect durable transitions, Payment transaction statuses, timeouts, and callbacks. Tune concurrency only where bottlenecks permit, repair dependencies, and replay using idempotency/reconciliation—never automatically resend Payment commands solely because a timeout appeared.

## 17. Implementation Checklist

1. Define completion boundaries for every stage: broker accept, consumer start, DB commit, checkpoint, and API visibility.
2. Record timestamps and source watermarks, distinguishing idle sources from stalled pipelines.
3. Measure queue backlog, oldest age, wait time, processing time, arrival/success rates, and worst partition lag.
4. Cover outboxes, retry queues, DLQs, projection apply, and cache/index visibility.
5. Maintain checkpoints per stream/shard/aggregate; never assume global ordering.
6. Guarantee idempotency and handle duplicates, out-of-order arrivals, and crash recovery.
7. Persist saga state, `stateVersion`, `startedAt`, `stateEnteredAt`, deadlines, terminal outcomes, and transition history durably.
8. Monitor active sagas, overdue counts, time in state, terminal durations, and compensation failures.
9. Propagate `correlationId`, `causationId`, `eventId`, and `sagaId` safely across logs and traces.
10. Restrict metric labels to bounded cardinality; never place business IDs or PII in labels.
11. Define SLIs/SLOs around user-visible correctness and latency, not HTTP 200 alone.
12. Build actionable alerts and dashboards with direct links to investigative tools.
13. Test consumer pauses, poison events, duplicates, lost callbacks, and replay/rebuilds.
14. Write runbooks requiring side-effect checks before retrying critical transactions.
15. During recovery, verify backlog drain, read-model correctness, and terminal outcomes.

## 18. Core Takeaways

- **Queue lag** measures unprocessed work behind checkpoints; **projection lag** measures delay from source updates to readable views; **saga progress** measures durably persisted workflow state.
- No single metric suffices: combine **counts, ages, rates, checkpoints, errors, and true completion signals**.
- Measure projections from **source commit to API visibility**, distinguishing rebuilds from live mode and idle sources from stuck consumers.
- Sagas require durable state, deadlines, step ages, terminal/compensation outcomes, and safe recovery. A log saying "command sent" never proves the side effect succeeded.
- Metrics spot trends, traces and logs pinpoint causes, and checkpoints plus business state guarantee **evidence-based recovery**.
- Good observability must answer: **what is delayed, where is it stuck, which users are affected, and how can we recover without violating business correctness?**
