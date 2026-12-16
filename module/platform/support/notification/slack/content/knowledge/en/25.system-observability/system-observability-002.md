# Measuring Pending, Sent, Failed, Expired, and Deduplicated Notifications

A Slack notification system needs to tell operators how many notifications are waiting, how many have been accepted by Slack, how many send attempts failed, which notifications expired, and how many duplicate events were blocked. Tracking only HTTP statuses or individual request logs makes it hard to answer the more important questions: what state has a business notification reached, and is the queue backing up?

In Java/Spring, measure the lifecycle of a **logical notification** separately from each **send attempt**. A notification may be sent multiple times due to retries, but it counts as only one successful notification when Slack confirms receipt of the message. The durable queue/database holds the authoritative state; Micrometer and Prometheus provide near-real-time operational metrics to detect trends and trigger alerts.

## 1. Distinguishing a notification from a send attempt

A business event such as **payment-failed-204** may create one notification. The worker sends it the first time, encounters a timeout, schedules a retry, sends it again, and receives a success response. In that situation:

- There is **1 logical notification**.
- There are **2 send attempts**.
- There is **1 scheduled retry**.
- There is **1 notification confirmed by Slack**.
- The timeout attempt should not be recorded as a terminal failure while the job is still waiting to retry.

If all requests are summed as notification counts, dashboards will report misleading numbers when retries increase. Conversely, if only terminal notifications are counted, operators will not see requests failing repeatedly before jobs are dead-lettered.

| Concept | When is it counted? | Example |
|---|---|---|
| Logical notification | A valid notification request is created | A payment alert |
| Send attempt | Each time a worker actually calls Slack | First attempt and retry |
| Retry scheduled | An attempt fails transiently and is rescheduled | HTTP 429 or timeout |
| Sent/accepted | Slack confirms the request succeeded | Webhook returns **200** and **ok**; Web API returns **ok: true** |
| Terminal failure | The notification has exhausted retries or hit a non-recoverable error | Invalid payload, missing scope, max attempts reached |
| Expired | The notification passed its useful window and is not sent | A stale status alert that is no longer useful |
| Deduplicated | A duplicate event/request is blocked before creating more work | Same idempotency key already exists |

A success response only confirms that Slack accepted the message. It does not prove that recipients read, understood, or acted on the notification. Do not name a metric **read_by_user** if the application has no reliable read signal.

## 2. Defining a measurable lifecycle and states

A notification queue can use the following states:

| State | Meaning | Related metric |
|---|---|---|
| **PENDING** | Created, waiting for a worker | Queue pending |
| **PROCESSING** | Claimed by a worker and actively sending | Processing/in-flight |
| **RETRY_WAIT** | Previous attempt failed transiently, waiting for retry time | Retry backlog |
| **SENT** | Slack confirmed receipt of the message | Sent total |
| **FAILED** | Terminal failure, requires fix or manual handling | Terminal failure total |
| **EXPIRED** | Passed its useful deadline and will not be sent | Expired total |

**DEDUPLICATED** is typically the outcome of an enqueue operation or duplicate event ingestion, not necessarily a state of an already created notification. You can store a receipt/audit record if needed for investigation, while the dedupe metric should be incremented where the application actually detects and blocks the duplicate.

State transitions must be conditional and atomic. For example, only one worker may transition **PENDING** to **PROCESSING**; only one terminal result may transition **PROCESSING** to **SENT**, **FAILED**, or **EXPIRED**. This prevents multiple workers from incrementing counters for the same notification.

## 3. Minimal metric set

A baseline metric set should answer the five core questions:

| Metric | Type | What does it measure? |
|---|---|---|
| **slack_notifications_pending** | Gauge | Notifications waiting, including **PENDING** and **RETRY_WAIT** |
| **slack_notifications_sent_total** | Counter | Logical notifications confirmed by Slack |
| **slack_notifications_failed_total** | Counter | Logical notifications ending in **FAILED** |
| **slack_notifications_expired_total** | Counter | Notifications that expired before being sent successfully |
| **slack_notifications_deduplicated_total** | Counter | Duplicate enqueues/events blocked |

Additional operational metrics to include:

| Metric | Type | Purpose |
|---|---|---|
| **slack_notifications_processing** | Gauge | Jobs currently being processed by workers |
| **slack_notification_send_attempts_total** | Counter | Calls to Slack, broken down by attempt outcome |
| **slack_notification_retries_scheduled_total** | Counter | Retries scheduled |
| **slack_notification_queue_oldest_age_seconds** | Gauge | Age of the oldest waiting notification |
| **slack_notification_queue_wait_seconds** | Timer/Histogram | Time from enqueue to first attempt or delivery result |
| **slack_notification_send_duration_seconds** | Timer/Histogram | Time for a Slack send request to complete |
| **slack_notification_terminal_duration_seconds** | Timer/Histogram | Time from notification creation to terminal state |
| **slack_notification_unknown_total** | Counter | Attempts with an undetermined outcome, e.g., timeout after the request may have reached Slack |

Counters fit cumulative event totals; Gauges fit current values that can go up or down. Timers/Histograms help observe latency distributions and percentiles. Do not use a Counter to represent waiting jobs because that count must decrease when workers finish work.

## 4. Defining each number precisely

Metric names are only useful when every instance agrees on when to increment or decrement them.

### Pending

**pending** is the number of logical notifications not yet in a terminal state. It can be defined as:

**pending = count(PENDING) + count(RETRY_WAIT)**

If you want to know the backlog eligible to run immediately, also measure **eligible_pending** with **available_at <= now**. Retry jobs whose scheduled time has not arrived still count toward total backlog but cannot yet be sent by workers.

Do not include **PROCESSING** in pending if your dashboard already has a separate metric for in-flight jobs. If combined, document the definition clearly to avoid double counting.

### Sent

Increment **sent_total** once when a notification transitions to **SENT** after a confirmed response:

- Incoming Webhook: successful HTTP status and body **ok**.
- Web API: valid response with **ok: true**.

Do not increment the counter when a task is first submitted to an executor, when the SDK returns a Future, or when a worker starts the request.

### Failed

**failed_total** increments only when a notification reaches the terminal **FAILED** state, such as an unrecoverable payload error, revoked credentials, or exhausted retry policy. A timed-out attempt that gets scheduled for retry is not a terminal failure.

To track individual failures, use **send_attempts_total** with outcomes like **timeout**, **rate_limited**, **permanent_error**, or **success**.

### Expired

**expired_total** increments when a notification passes **expires_at** and the worker decides not to send it. For example, an “in progress” alert for a ticket may no longer be valuable after the ticket has closed.

A job with an in-flight request when **expires_at** arrives cannot be assumed not to have been sent. Specify clearly: expiry only prevents claiming a new attempt; an already-sent request must still have its response processed or be recorded as unknown.

### Deduplicated

**deduplicated_total** increments when the system receives a request whose idempotency key already exists and decides not to create another notification. This is the count of detected duplicates, not the number of notifications removed from the queue after sending.

Define the key by event/business action. With the Events API you can use **event_id** scoped to the app/installation. With internal events, use a stable event ID or appropriate business key. Do not use a standalone timestamp as the key because multiple events can occur in the same second.

## 5. Measuring attempts and error outcomes separately

Each time a worker calls Slack, it should record exactly one attempt outcome. Errors can be normalized to a small set of values:

| Outcome | Example | Meaning |
|---|---|---|
| **success** | Webhook **200 ok**, Web API **ok: true** | Confirmed by Slack |
| **rate_limited** | HTTP 429 | Wait according to **Retry-After** |
| **timeout** | Client timed out | Outcome may be unknown |
| **network_error** | DNS, TLS, or dropped connection | Retryable according to policy |
| **server_error** | HTTP 5xx | Transient error |
| **permanent_error** | Invalid payload, missing scope, invalid channel | Fix configuration/content or terminate |
| **unknown** | Unclassified response | Retain diagnostics and handle cautiously |

Include a low-cardinality **error_category** such as **payload**, **auth**, **permission**, **destination**, **rate_limit**, **network**, **server**, and **unknown**. Do not put raw response bodies or exception messages in metric labels.

One notification can have multiple failed attempts and one successful attempt. Therefore, dashboards should display side by side:

- Terminal succeeded/failed notification counts.
- Total attempts and attempt success rate.
- Jobs currently retrying and average retry count.

These two ratios answer different questions. The attempt failure rate may be high while the final notification success rate remains healthy if retries are recovering from transient errors.

## 6. Attaching metrics at state transition points

Record metrics in the service that owns the notification lifecycle, rather than scattering counter increments arbitrarily across controllers, renderers, and Slack adapters.

Sample send flow:

1. **Enqueue:** insert the notification or detect a duplicate idempotency key.
2. **Claim:** transition the job to **PROCESSING** and update pending/processing gauges.
3. **Attempt start:** increment attempt count and start the timer.
4. **Attempt result:** increment the outcome counter and record duration.
5. **Retry:** if transient error, transition to **RETRY_WAIT** and increment retries scheduled.
6. **Success:** if confirmed by Slack, transition to **SENT** and increment sent total.
7. **Permanent failure:** transition to **FAILED** and increment failed total.
8. **Expiry:** un-sent job past deadline, transition to **EXPIRED** and increment expired total.

State update operations must check the compare-and-set/transaction result. Increment terminal counters only if the transition actually moved the state from non-terminal to terminal. If a retrying worker updates a record that is already **SENT**, do not increment **sent_total** a second time.

## 7. Instrumentation example with Micrometer

Spring Boot Actuator typically integrates Micrometer and provides **MeterRegistry**. The following example shows how to register counters, timers, and gauges. Tags are chosen from enums or fixed value sets:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicLong;

@Component
public class SlackNotificationMetrics {
    private final MeterRegistry registry;
    private final AtomicLong pending = new AtomicLong();
    private final AtomicLong processing = new AtomicLong();
    private final AtomicLong oldestPendingAgeSeconds = new AtomicLong();

    public SlackNotificationMetrics(MeterRegistry registry) {
        this.registry = registry;

        Gauge.builder(
                "slack.notifications.pending",
                pending,
                AtomicLong::get)
            .description("Logical notifications waiting to be sent")
            .register(registry);

        Gauge.builder(
                "slack.notifications.processing",
                processing,
                AtomicLong::get)
            .description("Notifications currently claimed by workers")
            .register(registry);

        Gauge.builder(
                "slack.notification.queue.oldest.age.seconds",
                oldestPendingAgeSeconds,
                AtomicLong::get)
            .description("Age in seconds of the oldest non-terminal queued notification")
            .register(registry);
    }

    public void recordDeduplicated() {
        registry.counter("slack.notifications.deduplicated").increment();
    }

    public void recordSent() {
        registry.counter("slack.notifications.sent").increment();
    }

    public void recordExpired() {
        registry.counter("slack.notifications.expired").increment();
    }

    public void recordTerminalFailure(String category) {
        registry.counter(
            "slack.notifications.failed",
            "category",
            safeCategory(category)
        ).increment();
    }

    public Timer.Sample startAttempt() {
        return Timer.start(registry);
    }

    public void recordAttempt(
            Timer.Sample sample,
            String outcome,
            String errorCategory) {

        Timer timer = Timer.builder("slack.notification.send.duration")
            .tag("outcome", safeOutcome(outcome))
            .tag("error_category", safeCategory(errorCategory))
            .register(registry);
        sample.stop(timer);

        registry.counter(
            "slack.notification.send.attempts",
            "outcome",
            safeOutcome(outcome),
            "error_category",
            safeCategory(errorCategory)
        ).increment();
    }

    public void updateQueueSnapshot(
            long pendingCount,
            long processingCount,
            long oldestAgeSeconds) {
        pending.set(Math.max(0, pendingCount));
        processing.set(Math.max(0, processingCount));
        oldestPendingAgeSeconds.set(Math.max(0, oldestAgeSeconds));
    }

    private String safeOutcome(String value) {
        if (value == null) {
            return "unknown";
        }
        return switch (value) {
            case "success", "rate_limited", "timeout", "network_error",
                 "server_error", "permanent_error", "unknown" -> value;
            default -> "unknown";
        };
    }

    private String safeCategory(String value) {
        if (value == null) {
            return "unknown";
        }
        return switch (value) {
            case "payload", "auth", "permission", "destination",
                 "rate_limit", "network", "server", "unknown" -> value;
            default -> "unknown";
        };
    }
}
~~~

Micrometer metric names use dots; the Prometheus registry translates them to match Prometheus naming conventions. The example above is only the instrumentation layer. The queue service must call these methods after the corresponding transaction/state transition succeeds.

Do not call **recordTerminalFailure** for every exception. Call it only when the notification actually transitions to **FAILED**. For retryable errors, record only the attempt outcome and retry scheduled.

## 8. Safely updating gauges from the queue

Gauges reflect current values, so they can be populated from a database or broker snapshot. Avoid running a heavy SQL query every time Prometheus scrapes the metrics endpoint.

One implementation approach:

- A scheduled task running periodically, e.g., every 10–30 seconds.
- Query job counts by status and **available_at** timestamp.
- Compute the age of the oldest non-terminal job.
- Update the **AtomicLong** instances held steadily in the metrics bean.
- Set a timeout and monitor failures of the snapshot task.

If the snapshot query fails, do not silently reset gauges to 0, or dashboards will falsely show an empty queue. Retain the last known value and expose an additional metric such as **slack.notification.queue.snapshot.success** or the last refresh timestamp so operators know when data is stale.

Conceptual SQL query example:

~~~sql
SELECT
    SUM(CASE WHEN status IN ('PENDING', 'RETRY_WAIT') THEN 1 ELSE 0 END)
        AS pending_count,
    SUM(CASE WHEN status = 'PROCESSING' THEN 1 ELSE 0 END)
        AS processing_count,
    MIN(CASE
        WHEN status IN ('PENDING', 'RETRY_WAIT') THEN created_at
        ELSE NULL
    END) AS oldest_pending_created_at
FROM notification_outbox;
~~~

Table and column names depend on your schema. If there are multiple workspaces or queue partitions, you can group by a bounded, operationally meaningful dimension. Avoid loading full payloads into memory just to count jobs.

### Multi-instance considerations

If every pod queries a single global queue database and each pod exposes the same pending value, Prometheus will scrape the same number multiple times. Applying **sum** across pods will multiply the backlog by the replica count.

Choose one of these approaches:

- Run a dedicated metrics exporter/collector for the global queue.
- Allow only a single leader to publish global gauges.
- Use the **max** aggregation across replicas that reflect the same global snapshot.
- If each pod manages its own partition, expose per-partition gauges and sum non-overlapping partitions.

You must know whether a gauge is global or per-instance before writing PromQL. Attempt counters are usually per-instance and can be summed across instances; global gauges repeated on every pod must not be summed.

## 9. Counting deduplication accurately at enqueue time

Deduplication should rely on a durable unique constraint rather than an in-memory cache alone. For example:

~~~sql
CREATE UNIQUE INDEX uq_notification_event
ON notification_outbox (app_id, event_id);
~~~

At enqueue time:

1. Generate a stable event ID/idempotency key.
2. Attempt to insert the notification inside a transaction.
3. If the insert succeeds, record the new notification.
4. If the unique constraint for that exact key is violated, treat it as a duplicate and do not create a new job.
5. Increment **deduplicated_total** once for that duplicate receipt.

Distinguish duplicates caused by Slack retries from duplicates caused by a business producer emitting the same event twice if needed for investigation. You can use **dedupe_source** with a small value set such as **slack_retry**, **business_event**, or **consumer_redelivery**.

Do not increment the dedupe counter just because two messages have identical text. Two alerts with different event IDs can have identical content and both be valid. Deduplication is based on the identity of the event/action, not text comparison.

## 10. Measuring expiry and handling expired jobs

Notifications often have an **expires_at** or **max_age**. Workers check expiry before claiming or right before starting the request:

- If the job has expired and has not been sent, transition it to **EXPIRED**.
- If the job is still valid, claim and send it.
- If the job already has an in-flight request when it expires, you cannot conclude Slack did not receive it; process the response and record the actual state.

Only one worker may transition a job to **EXPIRED** via a transaction/conditional update. If multiple workers observe that **expires_at** has passed, only the first transition increments the counter. Remaining workers read the terminal state and skip it.

You can add **expired_reason** with bounded values such as **ttl_elapsed**, **superseded**, or **business_cancelled**. Do not use arbitrary exception messages as labels. The expired metric increments when the state is committed, not every time a scheduler spots a stale job.

If a notification is superseded by a newer state, you can use **EXPIRED** or **CANCELLED** depending on your business model. Keep metrics separate if you need to distinguish TTL expiration from active cancellation; do not lump both together and call them timeouts.

## 11. Measuring retries and separating transient errors from terminal failures

A notification can pass through the sequence:

~~~text
PENDING
  -> PROCESSING
  -> RETRY_WAIT (timeout)
  -> PROCESSING
  -> RETRY_WAIT (429)
  -> PROCESSING
  -> SENT
~~~

In the sequence above:

- **send_attempts_total** increments 3 times.
- **retries_scheduled_total** increments 2 times.
- **sent_total** increments 1 time.
- **failed_total** does not increment.
- **pending** increases/decreases according to waiting and claimed states.

Only if the final attempt exhausts retries and transitions to **FAILED** does **failed_total** increment. You can track **attempts_per_notification** by persisting the attempt count on the record and recording a histogram when the job finishes.

For HTTP 429, record the **rate_limited** outcome, save **Retry-After** into the retry schedule, and track rate-limit counts by workspace/method using bounded dimensions. Do not create labels from URLs, arbitrary channel IDs, or tokens.

## 12. Preventing double-counted counters when workers retry updates

In-JVM metrics are observational state, not a transactional store. If a worker commits **SENT** and the process crashes before incrementing the counter, the database is accurate while the counter may be short by one. Conversely, if the counter is incremented before commit and the transaction rolls back, the counter may overcount.

To prevent logical discrepancies:

- Perform state transitions with conditional updates or transactions.
- Emit metrics only after confirming the transition succeeded.
- Increment terminal counters only when the old state was non-terminal and the new state is terminal.
- For workloads requiring exact audit numbers, write transitions to an event/audit table in the same transaction and aggregate metrics from that table.

Do not try to use a Prometheus Counter as a source of financial truth or exact reporting. Counters can reset on process restarts and drift slightly if a process stops between commit and instrumentation. The database/outbox audit is the source of truth; metrics serve rapid operational visibility.

If durable statistics updates are required, use a transactional outbox for state transitions and a consumer that updates aggregates. That consumer also needs idempotency by transition ID to avoid double-counting during replays.

## 13. Avoiding high cardinality and data leaks via labels

Prometheus creates a time series for every combination of metric name and label values. Adding event ID, user ID, channel ID, or webhook URL as labels can cause series counts to grow per notification and overload the metrics system.

Use bounded labels:

- **result**: success, retryable_error, permanent_error, unknown.
- **error_category**: payload, auth, permission, destination, rate_limit, network, server, unknown.
- **transport**: incoming_webhook, web_api.
- **destination_type**: channel, thread, dm.
- **priority**: critical, high, normal, low.
- **environment**: dev, staging, production.

Avoid these labels:

- Event ID, notification ID, attempt ID.
- User ID, email, arbitrary channel ID.
- Raw workspace names or high-volume tenant identifiers.
- Raw Slack error bodies or exception text.
- Webhook URLs, tokens, or any secret.

When investigating a specific event, use structured logs or traces with a sanitized correlation ID. Metrics answer aggregate trends; logs/traces answer per-request details.

## 14. PromQL examples for dashboards

The queries below assume the metrics have been exported in the corresponding Prometheus format. Actual names may differ according to your registry's naming conventions.

### Current pending

~~~promql
sum(slack_notifications_pending)
~~~

Only use **sum** when each time series represents a non-overlapping partition or per-instance queue. If all pods export the same global snapshot, use **max(...)** or a single exporter to avoid multiplying the count.

### Successful send rate

~~~promql
sum(rate(slack_notifications_sent_total[5m]))
~~~

This is the rate of logical notifications confirmed by Slack per second over a five-minute window.

### Terminal failure rate

~~~promql
sum(rate(slack_notifications_failed_total[5m]))
~~~

If you need to break down by error category:

~~~promql
sum by (category) (
  rate(slack_notifications_failed_total[5m])
)
~~~

### Attempt error ratio

~~~promql
sum(rate(slack_notification_send_attempts_total{outcome!="success"}[5m]))
/
clamp_min(
  sum(rate(slack_notification_send_attempts_total[5m])),
  1e-9
)
~~~

This is the ratio of unsuccessful attempts, including errors that will be retried. It is not the terminal failure ratio of logical notifications.

### Notification expiry and duplicates

~~~promql
sum(increase(slack_notifications_expired_total[1h]))
~~~

~~~promql
sum(increase(slack_notifications_deduplicated_total[1h]))
~~~

### Age of the oldest waiting job

~~~promql
max(slack_notification_queue_oldest_age_seconds)
~~~

Display both pending count and oldest age on dashboards. A queue with 1,000 newly created jobs may be less concerning than a queue with only 10 jobs that have been waiting for hours.

## 15. Designing dashboards around operational questions

A useful dashboard can be divided into four areas:

| Area | Charts/values | Question |
|---|---|---|
| Backlog | Pending, processing, oldest age, eligible pending | Is a backlog building up? |
| Delivery | Sent rate, terminal failure rate, send latency | Is Slack accepting messages steadily? |
| Retry/errors | Attempt outcomes, 429, timeout, error category, retries scheduled | Why are workers retrying? |
| Data quality | Expired, deduplicated, unknown delivery | Are there stale, duplicate, or undetermined notifications? |

Include filters for environment, transport, priority, and destination type. Keep the number of options controlled so dashboards stay readable and do not introduce unnecessary label cardinality.

Add a top error categories table and trends over time. If **pending** rises alongside **rate_limited**, the send rate may be exceeding Slack limits. If **pending** rises while attempts stay low, workers may be failing to claim jobs. If **expired** rises, notifications are staying in the queue longer than their useful lifetime.

## 16. Alerting based on backlog and final outcomes

Do not alert merely on a single counter increment. Combine counts, backlog age, and sustained duration:

| Example condition | Meaning | Response |
|---|---|---|
| Oldest pending age exceeds 5 minutes continuously | Queue has stale waiting jobs | Check workers, rate limits, and broker/database |
| Pending rises continuously for 10 minutes | Throughput is below enqueue rate | Identify the bottleneck before scaling workers |
| Terminal failure rate exceeds threshold | Many notifications are ending in failure | Triage auth, payload, destination, and network |
| HTTP 429 spikes sharply | Sending above rate limits | Lower concurrency and respect Retry-After |
| Expired spikes abruptly | Alerts arriving late or TTL too short | Check queue age, retry policy, and expiry rules |
| Duplicates spike abruptly | Producer/retry may be looping | Check event IDs, consumer redelivery, and upstream |
| Unknown deliveries increase | Many requests timing out after possible receipt | Reconcile before redriving to avoid duplicate messages |

Thresholds like 5 minutes and 10 minutes are examples only. Choose thresholds based on urgency, internal SLAs, event generation rate, and how long recipients still have time to act.

## 17. Defining SLIs/SLOs for notifications

If you need to measure service quality, define SLIs around logical notifications and business deadlines. For example:

**Delivery-within-deadline ratio** = notifications confirmed by Slack before deadline / total eligible notifications in the period.

Do not include deduplicated notifications in the denominator if they are retry events for an existing notification. Define clear rules for handling **EXPIRED**, **CANCELLED**, and **FAILED**:

- If a notification expired due to queue slowness, it can count as an SLO miss.
- If actively cancelled because business state changed, it can be excluded from the denominator per policy.
- If a configuration error prevented sending, it typically still counts as a miss.
- If the result is **UNKNOWN**, apply a dedicated rule and reconcile before drawing conclusions.

Store **created_at**, **sent_at**, **expires_at**, and outcome timestamps in the database to calculate SLIs accurately. Prometheus counters can track trends, while formal SLO reports should query the durable data source.

## 18. Investigation workflow when metrics look abnormal

### Pending increases while send attempts do not

Check whether workers are running, whether leases are held indefinitely, whether consumers are reading the queue, and whether schedulers are stopped. Inspect **processing** and oldest age to see which stage jobs are stuck in.

### Attempts increase while sent does not

Group outcomes to see if errors cluster around 429, timeout, auth, permission, or payload. If 429 is rising, reduce concurrency per workspace/method and check retry schedules. If auth or permission errors are rising, fix installations/scopes rather than adding more workers.

### Failed increases while attempt errors are low

Check if jobs are transitioning to **FAILED** due to business rules, expiry policies, or max retry limits. Verify that terminal transitions are counted only once.

### Expired increases

Compare queue age against TTL. Check if jobs are retrying for too long, workers lack capacity, or misconfigured destinations are leaving jobs waiting for fixes. Review TTLs per notification type; incident alerts and periodic reports do not necessarily share the same expiration window.

### Deduplicated increases

Check for producers emitting duplicate events, Slack retrying due to slow endpoint responses, broker redeliveries, or consumers committing offsets at the wrong time. Deduplication may simply be the safeguard working as intended; treat it as an error only when the rate spikes abnormally or the same business event is being generated repeatedly at the source.

## 19. Testing metrics and states

Test the service and repository using an appropriate test database or test container; use Micrometer's **SimpleMeterRegistry** for metric unit tests:

1. A new enqueue increments pending by exactly one.
2. Enqueueing the same idempotency key creates no new job and increments dedupe by one.
3. Claiming a job decrements pending and increments processing.
4. A successful Slack response increments sent by exactly one.
5. An attempt timeout followed by a retry does not increment terminal failed.
6. Scheduling a retry increments the retry counter and moves the job to **RETRY_WAIT**.
7. Exhausting attempts increments failed by exactly one.
8. A job past **expires_at** transitions to **EXPIRED** and increments expired by exactly one.
9. Two workers completing the same job concurrently do not increment sent/failed twice.
10. A worker crash between commit and metric update does not corrupt database state; durable reporting remains queryable from the audit trail.
11. Outcomes/error categories outside the allowlist map to **unknown**.
12. No event ID, user ID, channel ID, or secret appears in metric labels.
13. Snapshot query failures do not falsely reset the pending gauge to 0.
14. Multiple pods exposing global gauges are not multiplied by replica count.
15. Duration histograms accurately capture attempt and logical delivery durations.

Unit test example for a counter:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SlackNotificationMetricsTest {
    @Test
    void recordsDeduplicationOncePerDuplicateDecision() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        SlackNotificationMetrics metrics =
            new SlackNotificationMetrics(registry);

        metrics.recordDeduplicated();

        assertEquals(
            1.0,
            registry.get("slack.notifications.deduplicated")
                .counter()
                .count()
        );
    }
}
~~~

This test verifies the counter instrumentation. State transition tests should invoke the real service/repository to prove that a notification has only one terminal outcome even when multiple workers compete.

## 20. Slack notification metrics checklist

- [ ] Separate logical notifications from send attempts.
- [ ] Pending gauge counts **PENDING** and **RETRY_WAIT** according to the published definition.
- [ ] Sent counter increments only after Slack's confirmation response.
- [ ] Failed counter increments only when a notification is terminal.
- [ ] Expired counter increments only when the transition to **EXPIRED** is committed.
- [ ] Deduplicated counter increments at the point where a duplicate idempotency key is blocked.
- [ ] Attempt outcomes and scheduled retries are measured separately.
- [ ] Oldest pending age and latency histograms are included.
- [ ] Error categories and outcomes use finite label sets.
- [ ] No IDs, emails, URLs, tokens, or raw exceptions are used as metric labels.
- [ ] Global gauges are not summed repeatedly across multiple pods.
- [ ] Snapshot errors do not turn gauges into false zeros.
- [ ] State transitions are protected by transactions/conditional updates.
- [ ] Database/audit is the source of truth for exact reporting.
- [ ] Dashboards cover backlog, delivery, retry/errors, expiry, and dedupe.
- [ ] Alerts combine queue age, enqueue rate, and delivery outcomes.
- [ ] Duplicate, expiry, retry, and competing-worker cases are tested.

Accurately measuring the notification lifecycle helps distinguish a slow queue, Slack rejecting requests, stale notifications, and blocked duplicate events. Use durable state as the source of truth, Micrometer/Prometheus for observing trends, and define counters at the exact point of state transitions. Separating logical notifications from send attempts ensures dashboards reflect both delivery quality and worker health.

## References

- [Micrometer: Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html)
- [Micrometer: Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
- [Micrometer: Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Spring Boot Actuator metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Prometheus: Metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus: Naming and labels](https://prometheus.io/docs/practices/naming/)
