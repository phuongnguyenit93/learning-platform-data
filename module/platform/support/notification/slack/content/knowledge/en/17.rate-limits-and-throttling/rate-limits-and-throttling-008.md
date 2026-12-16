# Backpressure When Event Generation Exceeds Send Capacity

An application can generate Slack notifications faster than Slack allows receiving them or faster than the sender can process them. If you keep accepting every event and pushing it into an unbounded queue, backlogs grow continuously, send latency stretches out, memory or database storage runs out, and critical alerts may arrive after they have lost their value. Backpressure is the mechanism for adjusting intake and processing rates to the system's actual capacity.

In a Java/Spring application, backpressure must coordinate producers, the outbox or message broker, schedulers, rate limiters, and Slack-sending workers. The system must know when to slow down producers, pause consumers, reject new events, coalesce repeated notices, or drop expired notifications. The goal is to keep queues bounded, protect critical alerts, and recover smoothly when load subsides.

```mermaid
flowchart TD
    A[Event generated] --> B[Admission control]
    B -->|Accepted| C[Outbox / durable queue]
    B -->|Overloaded| D[Backpressure policy]
    D --> E[Slow down producer]
    D --> F[Coalesce / digest]
    D --> G[Reject / suppress with reason]
    C --> H[Scheduler and rate limiter]
    H --> I[Slack sender workers]
    I --> J[Slack API / Webhook]
    J --> K[Delivery result]
    K -->|Success| L[ACK and update status]
    K -->|429 / transient error| M[Cooldown and scheduled retry]
    M --> C
    H --> N[Queue depth, age, throughput]
    N --> B
```

## 1. What Is Backpressure?

Backpressure is a signal from downstream processing components to regulate the rate at which work enters the system. When the sender can only deliver a bounded number of notifications per second, producers cannot keep creating deliveries indefinitely without a throttling policy.

In a Slack pipeline, speed can be constrained by several factors:

- Slack rate limits per method, workspace, or channel.
- Response times of the Slack API or upload service.
- Number of workers and connection pool size permitted concurrently.
- Read/write capacity of the outbox, database, or message broker.
- Priority policies, useful lifetimes, and queue capacity.
- 429s, 5xx errors, or network issues reducing effective throughput.

Backpressure is not synonymous with rate limiting. A rate limiter controls outgoing request rate per a policy. Backpressure regulates both incoming workload and queued work so processing capacity is not exceeded. A sender with a proper rate limiter can still become overloaded if producers emit events far faster than the limiter allows.

## 2. Recognizing When the System Is Overloaded

Let:

- `λ` (lambda): rate at which new deliveries are created, in deliveries/second.
- `μ` (mu): rate at which the sender successfully processes or finishes deliveries per policy, in deliveries/second.
- `B`: number of deliveries waiting in the queue.

If `λ` exceeds `μ` over an interval, the backlog grows roughly by the difference between the two rates:

\[
\frac{dB}{dt} \approx \lambda - \mu \quad \text{when } \lambda > \mu
\]

If average incoming load stays higher than processing capacity, the queue will grow forever. Adding threads or replicas will not solve the bottleneck if `μ` is capped by a shared Slack quota.

For example, the application produces 120 deliveries/second while the sender only handles 60 deliveries/second. Over 5 minutes, the backlog grows by roughly:

\[
(120 - 60) \times 300 = 18,000\text{ deliveries}
\]

When load drops back to 20 deliveries/second and the sender still handles 60 deliveries/second, the net drain rate is 40 deliveries/second. Draining those 18,000 deliveries, assuming no further incidents, takes roughly:

\[
\frac{18,000}{60 - 20} = 450\text{ seconds}
\]

That is 7 minutes and 30 seconds after the load spike ends. If the sender only handles 20 deliveries/second while producers keep generating 20 deliveries/second, the backlog does not shrink.

Signals to watch:

- Queue depth rises continuously across multiple measurement intervals.
- Age of the oldest delivery climbs even while workers remain active.
- Enqueue rate exceeds dequeue or completion rate.
- HTTP 429 rates rise or cooldown durations lengthen.
- Counts of expired, coalesced, or rejected deliveries increase.
- Database outbox, broker storage, or executor queues approach capacity limits.
- End-to-end latency from event creation to Slack acceptance breaches SLOs.

Do not look at queue depth alone. A queue of 5,000 fresh events may be less risky than a queue of 500 events waiting for hours. Queue age and backlog growth trends usually show user impact much more clearly.

## 3. Bounded Queues and the Capacity Problem

A bounded queue is a foundational safeguard. Without a bound, traffic spikes can turn into memory pressure, storage exhaustion, or unbounded delays with no clear stopping point.

Queue capacity should be based on:

- Expected burst size to absorb.
- Actual maximum processing rate of the sender.
- Maximum wait time for which notifications remain useful.
- Storage capacity available for the outbox/broker.
- Fraction of events that can be coalesced, digested, or dropped under overload.
- Priority and zero-loss requirements for each notification type.

If peak arrival rate is `λ_peak`, send capacity is `μ`, and the burst lasts `T` seconds, approximate generated backlog is:

\[
B_{burst} = \max(0, \lambda_{peak} - \mu) \times T
\]

This is an initial estimate before factoring in retries, multi-recipient fan-out, variable processing times, or pre-existing backlog. Use measured production data and add an appropriate safety margin.

Approximate wait latency when the queue holds `B` deliveries and the sender processes `μ` deliveries/second, assuming no new arrivals cut in ahead, is:

\[
W_{queue} \approx \frac{B}{\mu}
\]

If new events keep arriving at rate `λ` below `μ`, the net drain rate is `μ - λ`; approximate drain time is `B/(μ-λ)`. When `λ` is greater than or equal to `μ`, you cannot expect the queue to drain on its own.

Do not set queue capacity arbitrarily huge just to avoid rejections. An enormous queue can make notifications wait so long they become worthless, while masking overload detection. Choose limits based on both storage and maximum delivery age.

## 4. Distinguishing In-Memory Queues from Durable Queues

In-memory queues suit short-lived work that can be regenerated and does not require guaranteed delivery. They are unsuitable as the sole store for critical alerts because a process restart or kill loses unprocessed items.

| Queue type | Strengths | Limitations and usage |
|---|---|---|
| `ThreadPoolTaskExecutor` with bounded queue | Simple, throttles tasks within one JVM | Non-durable; use only as a worker execution queue or for regenerable tasks |
| Database outbox | Persisted atomically with business transactions | Needs indexes, cleanup, claim/lease, and polling-rate control |
| Message broker | Supports buffering, consumer pause, prefetch, and worker distribution | Needs retention, ACK, retry, and DLQ setup specific to the broker |
| Redis queue/stream | Low latency and supports worker coordination | Needs persistence, retention, consumer recovery, and memory limits |

For auditable notifications, write deliveries to the outbox or broker before telling the producer that the system accepted responsibility for delivery. The JVM executor should only run workers pulling from the durable source; if the executor rejects a task, the delivery must remain pending so another worker can pick it up.

Do not ACK the broker or mark the outbox complete just because a task was submitted to an executor. Update status only according to actual send outcomes and system semantics. If a Slack request times out after potentially being sent, record `UNKNOWN` for reconciliation instead of assuming definitive failure.

## 5. Backpressure Strategies

No single strategy fits every event. Choose responses based on deferrability, criticality, and loss-tolerance requirements.

| Strategy | How it works | When appropriate |
|---|---|---|
| Slow down producer | Reduce event emission rate or tell callers to retry later | Producers can adjust their rate |
| Pause consumer | Stop pulling new messages from broker and drain existing backlog | Async flows backed by a broker supporting pause/resume |
| Bounded queue + reject | Refuse new intake when queue is full | Work that callers or sources can retry |
| Coalescing | Merge multiple events for the same subject into the latest state | Repeated events or state-only updates |
| Digest/batching | Combine multiple items into one periodic summary | Low-urgency, deferrable information |
| Sampling | Keep only a subset of repeated events by rule | Telemetry or very high-frequency events |
| TTL/suppress | Drop events past their useful lifetime | Stale state that is no longer actionable |
| Priority scheduling | Reserve capacity for critical alerts | Multiple severity levels |

Multiple strategies can be combined. For example, pause consumers when queues pass a high watermark, coalesce repeated alerts during overload, and still reserve capacity for critical alerts.

## 6. Slowing Down Producers and Admission Control

Admission control decides whether an incoming event enters the delivery pipeline. Decisions should happen before creating resource-intensive deliveries.

An event can be classified by:

- Severity: critical, high, normal, or informational.
- Category: incident transition, repeated alert, audit, digest, or progress update.
- Target recipient/workspace/channel.
- Useful lifetime (`expiresAt`).
- Eligibility to merge with other events.
- Zero-loss or bounded-latency requirements.

For synchronous APIs, if the system has not durably persisted the event and is overloaded, return HTTP `429 Too Many Requests` or `503 Service Unavailable` with `Retry-After` so callers back off and retry. Return HTTP `202 Accepted` only once the event is durably persisted and the application has genuinely taken responsibility for processing it later.

Never return `202` just because an event entered an in-memory executor queue. If the process crashes immediately after the response, the caller assumes success while the event is lost. With an outbox, commit the event/outbox row inside the transaction before returning `202`.

Example response when unable to accept more work:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 15
Content-Type: application/json

{
  "code": "NOTIFICATION_CAPACITY_EXCEEDED",
  "message": "Notification system is overloaded. Please retry later."
}
```

`Retry-After` in this example is an internal API policy. Do not confuse it with the header Slack returns when Slack rate-limits outbound requests. When callers retry, use an idempotency key so duplicate deliveries are not created for the same event.

## 7. Pausing and Resuming Broker Consumers

With a message broker, consumers can slow message intake or pause temporarily when downstream lacks capacity. This keeps backlog in the broker instead of pulling it into application memory.

Common throttling controls:

- Lower prefetch or maximum in-flight messages.
- Reduce listener container concurrency.
- Pause partitions/consumers when internal queues cross thresholds.
- Resume when backlog falls below a lower threshold.
- ACK only after the delivery is durably persisted or processed per chosen semantics.

Use two separate thresholds to avoid rapid oscillation:

| State | Example threshold | Action |
|---|---|---|
| Normal | Backlog under 60% capacity | Receive and process under normal policy |
| High watermark | Backlog reaches 80% capacity | Pause or throttle consumer intake |
| Low watermark | Backlog drops below 50% capacity | Resume gradually |
| Critical | Backlog reaches 95% or storage nearly full | Halt non-essential intake and fire operational alert |

These percentages are examples only. Choose thresholds based on capacity, queue age, and drain time. The gap between high and low watermarks provides hysteresis, preventing the system from flapping around a single threshold.

Example consumer-control pseudocode:

```java
public void evaluateIntake(QueueSnapshot snapshot) {
    if (snapshot.depthRatio() >= 0.80 || snapshot.oldestAge().toMinutes() >= 5) {
        consumerController.pause();
        return;
    }

    if (snapshot.depthRatio() <= 0.50 && snapshot.oldestAge().toMinutes() < 2) {
        consumerController.resumeGradually();
    }
}
```

This is illustrative logic; `QueueSnapshot` and `consumerController` are internal abstractions. With Kafka, RabbitMQ, or another broker, use the exact pause/resume APIs and ACK semantics of that client/container. Do not let individual workers toggle pause/resume independently; have one controller act on an aggregated snapshot.

## 8. Bounded Executors and Full-Queue Handling

In Spring, `ThreadPoolTaskExecutor` requires a finite queue capacity. When the queue is full and all threads are busy, the executor must reject tasks under an explicit policy.

Example configuration:

```java
@Configuration
public class NotificationExecutorConfig {
    @Bean("notificationExecutor")
    public ThreadPoolTaskExecutor notificationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("notification-");
        executor.setRejectedExecutionHandler(new ThreadPoolExecutor.AbortPolicy());
        executor.initialize();
        return executor;
    }
}
```

`AbortPolicy` makes task rejection explicit via an exception. If the job is already in the outbox, the worker scheduler can pick it up again later; never mark a delivery complete merely because the producer called `execute`. If the event only existed in memory, either return an error to the caller or persist it durably before submission.

`CallerRunsPolicy` can exert backpressure by forcing the submitting thread to run the task. However, if submission happens on an HTTP request thread, that request can be blocked while calling Slack, exhausting web server threads. Use it only when producer threads are permitted to run synchronous work with strict timeouts and without stalling another critical pool.

Never use an unbounded queue like `new LinkedBlockingQueue<>()` for a notification sender. Under sustained overload, an unbounded queue only delays out-of-memory failures while inflating notification age.

## 9. Coalescing: Merging Repeated Events into the Latest State

Many systems emit hundreds of identical events for the same target. For example, a service emits a "high queue lag" alert every second for 10 minutes. Sending every event creates 600 messages, whereas on-call responders usually only need current status and when it started.

Coalescing groups events by business key, such as:

```text
workspaceKey + serviceName + environment + alertType + recipientKey
```

When a new event with the same key arrives within the coalescing window, update the pending record instead of creating another message. The final payload can contain:

- Latest status.
- First-seen timestamp and most recent update timestamp.
- Occurrence count or merged event count.
- Peak/minimum metric values if meaningful.
- Link to dashboards or detailed logs.

Do not coalesce every event type. Major state transitions such as "payment failed" followed by "payment recovered" may both need to be preserved, because keeping only the latest state would erase needed history. Coalesce only when semantics allow and retain enough context for responders to understand what happened.

Example coalescing record:

| Field | Illustrative value |
|---|---|
| `coalesce_key` | `prod:checkout:queue-lag:ops` |
| `first_seen_at` | `10:00:00` |
| `last_seen_at` | `10:09:59` |
| `occurrence_count` | `600` |
| `latest_value` | `12,500 queued jobs` |
| `max_value` | `18,200 queued jobs` |
| `status` | `OPEN` |

When the coalescing window closes or severity requires immediate delivery, the formatter produces a single summary notification. Afterward, the record either opens a new window or updates the original message via the Web API if business rules and scopes allow.

## 10. Digest, Batching, and Sampling

Digests aggregate low-urgency items into one message periodically or upon reaching a count threshold. For instance, instead of sending every "job finished" event, the system can send a 5-minute report showing succeeded jobs, failed jobs, and IDs needing attention.

Batching reduces message count, though it must stay within Block Kit and text-length limits. If lists grow too long, paginate or move details to a dashboard. A digest must specify the time range, total event count, and selection rules; never silently drop critical failure events.

Sampling is appropriate only for events whose density can be reduced without losing critical signal, such as repetitive telemetry or debug info. Never sample critical alerts or events requiring complete audit trails. When sampling, record dropped event counts and the sampling rate so operators understand Slack does not show every raw event.

| Event category | Overload policy |
|---|---|
| Critical incident | Keep separate, high priority; do not coalesce if important state transitions would be lost |
| Repeated high severity | Group by incident/service and retain occurrence count |
| Normal operational alert | Coalesce or digest in short windows |
| Informational event | Digest or sample per policy |
| Debug/telemetry | Sample or suppress when queues cross thresholds |
| Expired event | Suppress with reason code and audit trail |

## 11. Priority and Fairness Across Channels

One noisy channel can generate high event volume and consume the entire sender capacity. A single global FIFO queue risks forcing alerts for other channels to wait behind a wall of low-importance notices.

Partition queues by workspace, channel, or priority, then use a fair scheduler:

- Reserve a slice of capacity for critical/high so urgent information is not drowned out.
- Use weighted round-robin across recipient groups.
- Cap concurrent deliveries per channel.
- Prevent one tenant/workspace from monopolizing the worker pool.
- Use bounded age-based promotion for normal events that have waited long.
- Enforce Slack rate limits before sending; priority must never bypass quotas.

For example, an internal allocation might dedicate 50% of send turns to critical/high, 35% to normal, and 15% to digest/informational. This is an internal policy, not a Slack quota. If the critical tier has no work, the scheduler can lend idle capacity to other tiers; when critical work arrives, it takes priority on the next turn while still respecting limiters.

Prevent starvation: if normal items always have lower priority and critical events keep arriving, normal items might never be sent. Set maximum wait times, age promotion, or minimum guaranteed shares for lower-priority tiers. For expired events, suppress them rather than sending stale alerts merely to satisfy fairness.

## 12. Backpressure per Workspace and Channel

Do not apply one shared queue or threshold across all workspaces if their traffic and quotas differ. Each delivery should carry `workspaceKey`, `recipientKey`, `channelId`, method/transport, priority, and expiry.

The scheduler can measure backlog across multiple dimensions:

- Workspace: detect if one workspace is consuming capacity.
- Channel: keep one hot channel from slowing down others.
- Priority: protect critical alerts.
- Method/transport: distinguish `chat.postMessage`, read methods, Incoming Webhooks, and file uploads.
- Age: prioritize still-valid deliveries that have waited longest.

Rate limiters and backpressure must work together. The limiter decides whether a request may be sent right now; backpressure decides whether to accept more deliveries, pause producers, or shift events into digests. When the limiter denies a permit, do not hold the worker in `Thread.sleep`; store `nextAttemptAt` and return the worker to the pool.

On HTTP 429, update cooldowns for the exact scope Slack enforced and read `Retry-After`. Do not assume every channel in the workspace is simultaneously blocked if response/policy indicates a narrower scope; when scope cannot be determined, choose conservative throttling per sender policy.

## 13. TTL and Suppressing Expired Notifications

Not every event should be sent after waiting too long. A "worker starting" notice is useless after the worker is already healthy; a "deployment in progress" alert is stale once the deployment has finished.

Each notification type can set `expiresAt` or `maxAge`. Before sending, workers check whether the event is still valid. If expired:

1. Transition the delivery to `SUPPRESSED` or equivalent status.
2. Record a reason code such as `EXPIRED_BEFORE_SEND`.
3. Increment expired-event metrics.
4. Do not call Slack and do not retry.

Do not suppress an incident solely because the queue was slow if the incident remains open and on-call needs to know. TTLs must align with business semantics, severity, and escalation workflows. For critical alerts, consider sending a summary of current status rather than replaying every old event.

Example delivery envelope:

```java
public record NotificationDelivery(
    String deliveryId,
    String eventId,
    String workspaceKey,
    String recipientKey,
    String channelId,
    String priority,
    java.time.Instant createdAt,
    java.time.Instant expiresAt,
    String coalesceKey
) {}
```

The envelope carries metadata for scheduler decisions. Never include tokens or webhook URLs inside deliveries. Secrets are resolved at the sender for authenticated workspaces/recipients.

## 14. Admission Policy in Java/Spring

Separate event admission decisions from Slack-sending code. A policy can return `ACCEPT`, `COALESCE`, `DEFER`, `REJECT`, or `SUPPRESS`.

Example model:

```java
public enum AdmissionAction {
    ACCEPT,
    COALESCE,
    DEFER,
    REJECT,
    SUPPRESS
}

public record AdmissionDecision(
    AdmissionAction action,
    String reasonCode,
    java.time.Instant retryAt
) {}
```

An ingress service can enforce the policy before persisting deliveries:

```java
@Service
public class NotificationIngressService {
    private final AdmissionPolicy admissionPolicy;
    private final NotificationOutbox outbox;
    private final NotificationCoalescer coalescer;

    public AdmissionResult accept(NotificationEvent event) {
        AdmissionDecision decision = admissionPolicy.evaluate(event);

        return switch (decision.action()) {
            case ACCEPT -> {
                outbox.append(event);
                yield AdmissionResult.accepted(event.eventId());
            }
            case COALESCE -> {
                coalescer.merge(event);
                yield AdmissionResult.coalesced(event.eventId());
            }
            case DEFER -> AdmissionResult.deferred(decision.retryAt());
            case REJECT -> AdmissionResult.rejected(decision.reasonCode());
            case SUPPRESS -> {
                outbox.recordSuppressed(event, decision.reasonCode());
                yield AdmissionResult.suppressed(event.eventId());
            }
        };
    }
}
```

This is an architectural example; `AdmissionPolicy`, `NotificationOutbox`, `NotificationCoalescer`, and `AdmissionResult` are internal abstractions. In production, appending to the outbox and updating business state require appropriate transactions. If returning `accepted`, return it only after data is durably persisted.

Do not use `REJECT` for critical events whose producers lack retry or local persistence mechanisms. If safe rejection is impossible, persist to a reserve-capacity outbox/broker or follow a predefined degraded-mode procedure.

## 15. Adjusting Consumer Speed to Send Capacity

Workers should not pull messages faster than the limiter allows and leave thousands of futures waiting. Consumers can adjust intake based on:

- In-flight Slack requests.
- Permits currently available in the rate limiter.
- Queue age and backlog by priority.
- 429 rate and cooldown durations.
- API latency and network/5xx error counts.
- Internal queue and executor capacity.

If the limiter frequently denies permits, lower consumer concurrency or have the scheduler fetch only deliveries close to their send turn. If Slack responses slow down without rate limiting, cap concurrency and connection pools so too many concurrent requests are not opened. If 429s rise, do not scale workers to "push harder," because quotas do not increase with replica count.

You can use adaptive concurrency: slightly increase concurrent requests when latency and errors are low; reduce them when latency, 429s, or timeouts climb. Adjustments need min/max bounds, stabilization windows, and hysteresis to prevent oscillation. The rate limiter remains the hard boundary for request rate; adaptive concurrency only tunes active work in flight.

## 16. Recovering After Overload Subsides

When Slack or internal systems recover, do not release the entire backlog at once. A massive replay can trigger a new burst and immediately incur more 429s.

Recovery procedure should:

1. Confirm the root cause of the backlog has been resolved.
2. Check limiters, cooldowns, and recent Slack responses.
3. Resume consumers incrementally or ramp up concurrency gradually.
4. Keep workspace/channel rate limits enforced throughout draining.
5. Prioritize still-valid, high-severity events.
6. Coalesce/digest accumulated repetitive events.
7. Suppress expired events per policy.
8. Monitor queue age and drain ETA; halt ramp-up if 429s or latency rise again.

Do not change multiple variables at once—such as worker count, limiter rate, batch size, and priority weights—without observation. Adjust one controlled group at a time so you know which change helps or hurts.

## 17. Does Autoscaling Solve Backpressure?

Autoscaling helps when the bottleneck is CPU, formatting work, database queries, or an internal step that parallelizes cleanly. If the bottleneck is a per-workspace or per-channel Slack rate limit, adding replicas does not increase quota. New replicas simply share the same limit and can increase contention.

Identify the bottleneck before scaling:

| Symptom | Remediation |
|---|---|
| High CPU, growing queue, limiter still has permits | Can scale workers/replicas if storage and downstream have capacity |
| Many HTTP 429s, low CPU | Hold or lower concurrency; improve queue scheduling/coalescing |
| Slow database outbox | Tune indexes, batch claiming, connection pools, or storage capacity |
| High HTTP latency, many in-flight requests | Cap concurrency, set timeouts, and investigate downstream |
| One channel dominates backlog | Partition/fair-schedule and coalesce per channel |
| Many repeated events sharing the same key | Coalesce, digest, or deduplicate before creating deliveries |

Autoscalers can use queue age, backlog, and throughput, not just CPU. If queues grow due to Slack rate limits, scaling out can worsen things. Keep a shared distributed limiter across replicas and bound aggregate concurrency.

## 18. Monitoring and Alerting on Backpressure

To govern backpressure, measure both intake rate and completion rate.

Recommended metrics:

- `notifications_ingested_total`: total events received.
- `notifications_dispatched_total`: total deliveries picked up by workers.
- `notifications_sent_total`: total deliveries confirmed successful by Slack.
- `notifications_deferred_total`: events delayed due to capacity or rate limits.
- `notifications_rejected_total`: events rejected at admission control.
- `notifications_coalesced_total`: events merged.
- `notifications_suppressed_total`: events expired or dropped by policy.
- Queue depth and oldest message age per workspace/priority.
- Enqueue/dequeue rates and estimated drain ETA.
- HTTP 429, 5xx, timeout, and latency metrics per method/transport.
- Worker busy ratio, executor queue utilization, and broker in-flight counts.

Do not alert solely when queue depth crosses a fixed number. Alerts should combine depth, oldest delivery age, backlog trend, and drain time. For instance, high queue depth that is draining quickly may be less severe than a small queue whose oldest age keeps climbing.

Keep metric labels low-cardinality, such as workspace tier, priority, method, and transport. Never use event IDs, channel IDs, recipient IDs, or message text as labels. Per-delivery details belong in controlled logs/traces.

Example backpressure log:

```json
{
  "event": "notification_backpressure_activated",
  "workspaceKey": "production",
  "priority": "normal",
  "queueDepth": 8400,
  "queueCapacity": 10000,
  "oldestAgeSeconds": 312,
  "ingestRatePerSecond": 75,
  "sendRatePerSecond": 42,
  "action": "PAUSE_CONSUMER"
}
```

Values are illustrative only. Never log tokens, webhook URLs, upload URLs, or raw payloads.

## 19. Testing Backpressure and Overload

Tests must prove the system maintains resource bounds and preserves business behavior when event rates exceed send capacity.

**Burst test:** generate load above `μ` briefly; verify queues grow without exceeding capacity, workers stay healthy, and critical events are not dropped.

**Sustained overload test:** hold `λ > μ` long enough; verify producers are slowed/rejected or low-priority events are coalesced/suppressed per policy. Never let memory or storage grow without bound.

**Recovery test:** bring `λ` below `μ`; verify the queue drains and the scheduler avoids bursting while draining.

**Priority test:** build a large normal backlog then emit critical events; verify critical items process within policy bounds without breaking Slack rate limits.

**Coalescing test:** emit many events sharing a key; verify delivery count shrinks, occurrence counts match, and key state transitions are preserved.

**TTL test:** let a delivery wait past `expiresAt`; verify it is suppressed with a reason code and Slack is not called.

**Broker pause/resume test:** when queue crosses high watermark, consumers pause; when backlog falls below low watermark, they resume gradually.

**Executor saturation test:** fill the queue; verify rejected tasks are handled cleanly, durable deliveries remain for workers to pick up later, and no tasks vanish silently.

**Multi-instance test:** run multiple replicas; verify limiters and backpressure are shared and combined throughput does not breach Slack policies.

**Failure test:** slow down or disconnect Redis, database, or broker; verify the system enters a defined degraded mode instead of accepting unboundedly or losing events.

| Scenario | Expected outcome |
|---|---|
| `λ` below `μ` | Queue remains stable or shrinks |
| Brief burst with `λ > μ` | Queue grows within capacity and drains after burst |
| Sustained overload | Admission control/pause/coalesce activates |
| Queue hits high watermark | Producers/consumers are throttled |
| Queue drops below low watermark | Controlled resume without bursts |
| Critical event arrives during huge normal backlog | Critical is prioritized per policy |
| Normal event expires TTL | Suppressed and reason persisted |
| One channel emits a flood of events | Other channels still receive fair service |
| Multiple replicas send together | Shared rate limiter protects quotas |
| Slack returns 429 | Honors `Retry-After`, does not sleep worker threads |

## 20. End-to-End Example: Receiving Alerts Faster Than Send Capacity

Suppose a monitoring system generates 90 events/second during an outage, while the Slack sender can only complete 45 deliveries/second under current rate policies and response times. Producers write events to the outbox. Queue depth rises; oldest age starts approaching SLOs. The admission controller detects backlog crossing the high watermark and classifies events.

Critical incidents stay separate in the priority queue. Repeated "High CPU" alerts per service/environment are coalesced into a single record keeping first-seen time, last-seen time, occurrence count, and peak value. Informational events shift into a 5-minute digest. Consumers throttle down so they stop pulling extra messages into executors; workers continue sending per the rate limiter.

When Slack returns HTTP 429, the adapter reads `Retry-After`, updates the shared cooldown, and the scheduler defers deliveries within the rate-limited scope. Producers continue persisting critical events into the outbox within storage bounds; if storage approaches the critical threshold, the intake API returns `503` with `Retry-After` to retry-capable callers. Only events committed to the outbox receive `202 Accepted`.

When load drops to 15 events/second, the sender processes 45 deliveries/second and the backlog begins draining at a net rate of 30 deliveries/second. The scheduler prioritizes open incidents, sends digests for merged information, suppresses expired events, and gradually ramps consumer intake back up. Monitoring confirms queue age drops, 429s return to baseline, and backlog does not spike again.

Backpressure prevents an event spike from turning into an unbounded queue or a storm of requests violating Slack limits. With bounded queues, throttling signals to producers, capacity-aware workers, coalesced duplicates, and TTL suppression, a Java/Spring application can sustain reliable delivery even under sharp swings in input load.
