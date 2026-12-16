# Measuring Queue Time, API Duration, and End-to-End Latency

## 1. Why measure each stage of a notification?

A notification passes through several steps before Slack accepts the message: the event is created, written to the outbox, waits for a worker, gets claimed, waits for a sender, calls the Slack API, receives a response, and saves the delivery result. If only total time is measured, operations knows a notification was slow, but cannot tell whether the delay occurred in the queue, in the worker, or in the Slack API.

For `SUPPORT_NOTIFICATION_SLACK`, at least three separate durations should be measured:

- **Queue wait:** time the delivery sits waiting before a worker begins processing it.
- **API duration:** time from when the sender starts calling Slack until the call result is received.
- **End-to-end latency:** time from when the business event occurred until Slack confirms acceptance of the message.

These three metrics answer three different questions. High queue wait typically indicates insufficient worker capacity, a backlog, or constrained concurrency. High API duration may involve the network, Slack, the HTTP client, or the SDK's internal queue. End-to-end latency reflects the overall experience and is the right metric for evaluating notification SLOs.

## 2. Mapping the journey of a delivery

Before creating metrics, align on the timestamps and terminology:

```mermaid
flowchart LR
    A[Business event] -->|occurred_at| B[Outbox / inbox persisted]
    B -->|enqueued_at| C[Waiting queue]
    C -->|claimed_at| D[Worker claimed]
    D -->|send_started_at| E[Slack API call]
    E -->|response_received_at| F[Slack acknowledgement]
    F -->|persisted_at| G[Delivery result saved]
```

| Timestamp | Meaning |
|---|---|
| `event_occurred_at` | When the business event actually occurred at the source |
| `received_at` | When the notification service received the event |
| `enqueued_at` | When the delivery was written to the durable queue |
| `claimed_at` | When a worker successfully claimed the delivery |
| `send_started_at` | When the sender began calling Slack |
| `response_received_at` | When the application received the response or error from the client |
| `persisted_at` | When the delivery result was durably saved |

Do not overload a single `created_at` column for all of these meanings. When each stage has its own timestamp, you can compute latencies, pinpoint bottlenecks, and reconcile deliveries when retried.

## 3. Defining queue wait accurately

Queue wait for the first processing attempt is calculated as:

\[
T_{queue} = claimed\_at - enqueued\_at
\]

This interval measures how long a ready delivery sat before being claimed by a worker. If you also want to measure how long a worker held a claim before starting to send, measure separately:

\[
T_{dispatch} = send\_started\_at - claimed\_at
\]

These two intervals separate queue backlog from delays inside the worker. For example, low queue wait paired with high dispatch wait can point to a busy worker thread pool, a concurrency-limiting semaphore, or slow payload preparation logic.

For retries, include `next_attempt_at` or `ready_at` per attempt. Then:

\[
T_{attempt\_queue} = claimed\_at - ready\_at
\]

Do not lump backoff duration into queue wait if the goal is to know whether workers are keeping up with the backlog. Measure retry delay separately to distinguish intentional waiting from waiting caused by insufficient capacity.

## 4. Defining API duration

API duration is the time from when the client begins executing a Slack call until the client receives the result:

\[
T_{api} = response\_received\_at - send\_started\_at
\]

With the synchronous `MethodsClient`, this interval typically includes request preparation in the SDK, network round trip, Slack processing time, and reading the response. Measured tightly around the method call, it is not purely network time.

With `AsyncMethodsClient`, be especially careful: the time from creating the `CompletableFuture` until the future completes can include time the request spent in the SDK's internal queue before the HTTP request was sent. Therefore, name the metric clearly, such as `slack.sdk.call.duration`, or instrument the HTTP client separately if you need pure network request duration.

Do not name a metric that includes SDK queueing `slack.http.network.duration`. The metric name must accurately reflect its actual start and end points.

## 5. Defining end-to-end latency

For immediate notifications, end-to-end latency from the business event to Slack's acknowledgement is:

\[
T_{e2e} = response\_received\_at - event\_occurred\_at
\]

If the business source and the notification service do not share the same clock, this value can be skewed by clock drift. Therefore, also track internal latencies whose start point lies within the same system:

\[
T_{service} = response\_received\_at - received\_at
\]

And the time from when the delivery was written to the outbox until acknowledgement:

\[
T_{delivery} = response\_received\_at - enqueued\_at
\]

When reporting SLOs, state the definition explicitly. `T_e2e` measures time from the business perspective; `T_service` measures notification service performance; `T_delivery` measures the delivery journey after persistence to the queue.

A successful acknowledgement from the Slack API means Slack accepted the send operation. It does not prove channel members received a push notification or read the message. Do not name an end-to-end metric `user_read_latency` if the system has no separate read/ack signal.

## 6. Using clocks for the right purpose

There are two types of clocks to distinguish:

| Clock type | Use for | Do not use for |
|---|---|---|
| Wall clock (`Instant`, UTC timestamp, DB timestamp) | Storing event timestamps, auditing, comparing across processes | Measuring short elapsed times in the same process if the clock may be adjusted |
| Monotonic clock (`System.nanoTime()`) | Measuring durations within the same JVM | Storing business timestamps or comparing across two JVMs |

`Instant.now()` can shift due to time synchronization or OS clock adjustments. `System.nanoTime()` is designed to measure elapsed time, but its value has no meaning as a UTC timestamp and cannot be compared across machines.

Recommendations:

- Store business timestamps as UTC `Instant` or `TIMESTAMPTZ`.
- Measure API duration and worker execution using `System.nanoTime()` or Micrometer `Timer`.
- Measure queue wait via durable timestamps; prefer a single clock source, such as database timestamps for `enqueued_at` and `claimed_at`.
- Synchronize host clocks with NTP or an equivalent mechanism when comparing timestamps across systems.
- Monitor clock offset and alert when drift exceeds operational thresholds.

Do not subtract two `System.nanoTime()` values generated on two different JVMs. Do not store `nanoTime` in the database for another worker to use.

## 7. Persisting timestamps in the delivery record

An illustrative schema:

```sql
CREATE TABLE slack_delivery (
    delivery_id          UUID PRIMARY KEY,
    event_id             VARCHAR(160) NOT NULL,
    destination_key      VARCHAR(120) NOT NULL,
    transport            VARCHAR(24) NOT NULL,
    status               VARCHAR(32) NOT NULL,
    event_occurred_at    TIMESTAMPTZ,
    received_at          TIMESTAMPTZ NOT NULL,
    enqueued_at          TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    ready_at             TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    claimed_at           TIMESTAMPTZ,
    send_started_at      TIMESTAMPTZ,
    response_received_at TIMESTAMPTZ,
    persisted_at         TIMESTAMPTZ,
    next_attempt_at      TIMESTAMPTZ,
    attempt_count        INTEGER NOT NULL DEFAULT 0,
    slack_channel_id     VARCHAR(80),
    slack_message_ts     VARCHAR(40),
    last_error_code      VARCHAR(120)
);

CREATE INDEX ix_slack_delivery_ready
    ON slack_delivery (status, ready_at);
```

This is an illustrative schema; adapt it to your existing outbox/attempt model. With multiple attempts, store timestamps for each attempt in a `slack_delivery_attempt` table instead of overwriting the previous attempt's `send_started_at` and `response_received_at`.

`event_occurred_at` can be null if the event source does not provide a reliable timestamp. Do not copy `received_at` into `event_occurred_at` and report it as true business latency; if the source timestamp is unavailable, use `T_service` or `T_delivery`.

## 8. Recording consistent timestamps across concurrent workers

When multiple replicas claim deliveries concurrently, using the database as the timestamp source for persisted/claim milestones reduces clock skew between nodes.

PostgreSQL example:

```sql
UPDATE slack_delivery
SET status = 'PROCESSING',
    claimed_at = clock_timestamp(),
    attempt_count = attempt_count + 1
WHERE delivery_id = :delivery_id
  AND status IN ('PENDING', 'RETRY_WAIT')
  AND ready_at <= clock_timestamp()
RETURNING claimed_at, enqueued_at, ready_at;
```

In a real claim query, combine transactions and locking/leases to ensure only one worker claims a delivery at a time. The SQL snippet only illustrates obtaining timestamps from the database; it does not replace an atomic claim mechanism.

Record `send_started_at` right before calling Slack. Record `response_received_at` when the client finishes or throws an exception. Then write the outcome to attempt history. Do not hold a database transaction open across the network call.

## 9. Measuring queue wait with Micrometer

Micrometer `Timer` is suitable for recording durations. Example of a small metrics class:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

public class SlackDeliveryMetrics {
    private final MeterRegistry registry;

    public SlackDeliveryMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordQueueWait(Duration duration, String transport) {
        Timer.builder("slack.delivery.queue.wait")
            .description("Time from delivery ready to worker claim")
            .tag("transport", transport)
            .publishPercentileHistogram()
            .register(registry)
            .record(duration);
    }

    public void recordDispatchWait(Duration duration, String workerPool) {
        Timer.builder("slack.delivery.dispatch.wait")
            .description("Time from worker claim to sender start")
            .tag("worker_pool", workerPool)
            .publishPercentileHistogram()
            .register(registry)
            .record(duration);
    }
}
```

Call `recordQueueWait` after a successful claim with `duration = Duration.between(readyAt, claimedAt)`. Use `readyAt` rather than `enqueuedAt` for per-attempt metrics when a delivery has been scheduled for retry.

The `transport` tag should only take a finite set of values such as `web_api` or `incoming_webhook`. Do not use `delivery_id`, `event_id`, channel ID, or user ID as tags, as they create very high cardinality.

## 10. Measuring API duration for synchronous calls

Example with `MethodsClient`:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public class TimedSlackGateway {
    private final MethodsClient methods;
    private final MeterRegistry registry;

    public TimedSlackGateway(MethodsClient methods, MeterRegistry registry) {
        this.methods = methods;
        this.registry = registry;
    }

    public ChatPostMessageResponse post(String channelId, String text) throws Exception {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "exception";
        try {
            ChatPostMessageResponse response = methods.chatPostMessage(request -> request
                .channel(channelId)
                .text(text));
            outcome = response.isOk() ? "success" : "api_error";
            return response;
        } finally {
            Timer timer = Timer.builder("slack.api.call.duration")
                .description("Elapsed time for a Slack Web API SDK call")
                .tag("method", "chat.postMessage")
                .tag("transport", "web_api")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry);
            sample.stop(timer);
        }
    }
}
```

`outcome` is restricted to a small set of values such as `success`, `api_error`, `exception`. Do not put raw Slack error strings into tags. If you need to analyze error codes, record normalized codes in logs or a counter with a controlled value set.

The timer above measures the entire method call duration from the application's perspective. It may include serialization, SDK overhead, connection pool wait, and network round trip; do not interpret it as pure processing time on Slack's side.

## 11. Measuring completion time of `AsyncMethodsClient`

With `AsyncMethodsClient`, do not stop the timer immediately upon receiving the `CompletableFuture`. Stop it when the future completes:

```java
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.CompletableFuture;

public CompletableFuture<ChatPostMessageResponse> postAsync(
        AsyncMethodsClient methods,
        MeterRegistry registry,
        String channelId,
        String text) {

    Timer.Sample sample = Timer.start(registry);
    CompletableFuture<ChatPostMessageResponse> future = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text));

    return future.whenComplete((response, failure) -> {
        String outcome = failure != null || response == null
            ? "exception"
            : response.isOk() ? "success" : "api_error";

        Timer timer = Timer.builder("slack.sdk.call.duration")
            .description("Elapsed time from async SDK submission until future completion")
            .tag("method", "chat.postMessage")
            .tag("transport", "web_api")
            .tag("outcome", outcome)
            .publishPercentileHistogram()
            .register(registry);
        sample.stop(timer);
    });
}
```

With the async SDK, this interval can include time spent in the SDK queue before the request is dispatched and time waiting on 429 retries if the SDK handles rate limits internally before completing the future. If you need to separate internal SDK queue time from HTTP time, instrument at the HTTP client layer or use hooks/instrumentation supported by the SDK; do not infer both intervals from a single future duration.

## 12. Measuring end-to-end latency

When a delivery is confirmed by Slack, compute durations from the persisted timestamps:

```java
import java.time.Duration;
import java.time.Instant;

public record DeliveryTiming(
    Duration queueWait,
    Duration dispatchWait,
    Duration apiDuration,
    Duration endToEndLatency
) {
    public static DeliveryTiming from(
            Instant eventOccurredAt,
            Instant enqueuedAt,
            Instant claimedAt,
            Instant sendStartedAt,
            Instant responseReceivedAt) {

        return new DeliveryTiming(
            Duration.between(enqueuedAt, claimedAt),
            Duration.between(claimedAt, sendStartedAt),
            Duration.between(sendStartedAt, responseReceivedAt),
            eventOccurredAt == null
                ? null
                : Duration.between(eventOccurredAt, responseReceivedAt)
        );
    }
}
```

This snippet assumes timestamps have been validated and follow the same UTC convention. In real applications, handle nulls, negative values from clock skew, and invalid timestamps. If `eventOccurredAt` is unreliable, do not record `endToEndLatency` as a valid measurement; use service latency instead.

Only record end-to-end latency for results verified according to the transport. If the API returns `ok: false`, times out, or enters `UNKNOWN`, record the corresponding outcome and measure time-to-failure/unknown separately. If you only measure successes, track the failure rate alongside it to avoid a latency dashboard that looks artificially fast because slow requests timed out.

## 13. Measuring latency of Incoming Webhooks vs. Web API

The two transports have different response contracts, yet can share the same duration concepts:

| Transport | Success endpoint | Result to persist |
|---|---|---|
| Web API `chat.postMessage` | JSON response with `ok: true` and valid message reference | `channel`, `ts`, HTTP status, duration |
| Incoming Webhooks | HTTP 200 and text body `ok` | HTTP status, body outcome, duration; typically no `ts` |

Measure timers separately by transport for comparison. Do not lump webhooks and Web API together if you need to pinpoint transport-specific issues. However, keep the same units (milliseconds or seconds) and the same start/end definitions so dashboards can compare them fairly.

For webhooks, an `ok` response confirms Slack accepted the webhook request. It does not provide a message timestamp like the Web API. If you need to measure when the message actually appears in the channel, you need a separate event stream or reconciliation process; do not fabricate `ts` from the response time.

## 14. Distinguishing latency for scheduled messages

`chat.scheduleMessage` has two distinct intervals:

- **Schedule API duration:** time spent calling the API for Slack to accept the schedule and return `scheduled_message_id`.
- **Scheduled posting lateness:** offset between when the message is actually posted and the requested `post_at`.

Do not treat the wait time until `post_at` as worker queue wait. Once Slack accepts the schedule, waiting until the post time happens inside Slack's scheduling system.

If you capture the message `ts` after Slack posts the scheduled message, you can compute the delay relative to `post_at`. Slack `ts` is a string of Unix seconds with a fractional part; parse it using `BigDecimal` or an appropriate decimal type rather than `double`, which can lose precision. Clearly document that this is observed lateness based on the message timestamp, not API call duration.

## 15. Measuring retry delay and total wait time

Retries cause a single delivery to have multiple Slack calls. If you only store the duration of the final attempt, the system will underestimate how long users waited.

Track separately:

- `attempt_count`: total number of attempts.
- `retry_delay`: time from failed attempt until `next_attempt_at`.
- `retry_queue_wait`: time from `ready_at` of the next attempt until claimed by a worker.
- `attempt_api_duration`: duration of each Slack call.
- `delivery_total_age`: age of the delivery from `enqueued_at` to the current time or completion.
- `end_to_end_latency`: from event occurrence to final successful acknowledgement.

Example:

| Stage | Duration |
|---|---:|
| Initial queue wait | 2 seconds |
| First API call receives 429 | 300 ms |
| Retry-After | 30 seconds |
| Second queue wait | 1 second |
| Second API call succeeds | 450 ms |
| Total from enqueue to success | Around 32 seconds |

These numbers are illustrative. If a dashboard only displays the final `450 ms`, operators may assume notifications are fast while recipients actually waited over half a minute.

## 16. Metric names and low-cardinality tags

A baseline metric set:

| Metric | Type | Meaning |
|---|---|---|
| `slack.delivery.queue.wait` | Timer | Time from delivery ready to worker claim |
| `slack.delivery.ingress.lag` | Timer | Time from event occurrence to notification service receipt |
| `slack.delivery.dispatch.wait` | Timer | Time from worker claim to sender start |
| `slack.sdk.call.duration` | Timer | Time from SDK submission to completion |
| `slack.api.http.duration` | Timer | HTTP round trip if instrumented directly |
| `slack.delivery.end.to.end` | Timer | Event occurrence to Slack acknowledgement |
| `slack.delivery.retry.delay` | Timer | Scheduled backoff duration |
| `slack.delivery.attempts` | Counter | Attempt count by outcome/transport |
| `slack.delivery.queue.depth` | Gauge | Waiting deliveries count |
| `slack.delivery.queue.oldest.age` | Gauge | Age of the oldest waiting delivery |
| `slack.delivery.failures` | Counter | Failed deliveries by normalized error group |

Tags should have a bounded set of values:

- `transport`: `web_api`, `incoming_webhook`.
- `method`: `chat.postMessage`, `chat.scheduleMessage`, or normalized method name.
- `outcome`: `success`, `api_error`, `rate_limited`, `timeout`, `exception`.
- `environment`: `dev`, `staging`, `prod`.
- `worker_pool`: a fixed set of pool names.

Do not use `event_id`, `delivery_id`, `channel_id`, `user_id`, URLs, exception messages, or unbounded tenant IDs as metric tags. Those values belong in controlled logs or trace attributes. High-cardinality tags can inflate Prometheus/TSDB storage and degrade performance.

## 17. Histograms, percentiles, and SLOs

Latency usually has a skewed distribution: most requests are fast, while a few are very slow. Averages (mean) can hide tail latency. Track histograms and percentiles such as p50, p95, and p99.

How to read them:

| Metric | Meaning |
|---|---|
| p50 | Half of requests are faster than or equal to this value |
| p95 | 95% of requests are faster than or equal to this value |
| p99 | 99% of requests are faster than or equal to this value; useful for detecting tail latency |
| Max | Slowest request in the window; sensitive to outliers |

Do not base SLOs solely on an average. For example, an internal SLO might require 95% of alert-type notifications to be accepted by Slack within 10 seconds of the service receiving the event. This is an illustrative target, not a guarantee from Slack. Real SLOs must reflect criticality, load, and operational capacity.

Separate SLOs by notification type when urgency differs. Incident alerts and weekly reports do not necessarily share the same latency target. Also track success rate, `UNKNOWN` rate, queue age, and backlog so you do not optimize latency only for successful messages.

## 18. Configuring Timers and histograms in Micrometer

Micrometer can export histograms for Timers:

```java
Timer.builder("slack.delivery.end.to.end")
    .description("Time from business event occurrence to Slack acknowledgement")
    .tag("transport", "web_api")
    .tag("notification_type", "alert")
    .publishPercentileHistogram()
    .register(meterRegistry)
    .record(duration);
```

`notification_type` is only appropriate as a tag if it is an enum with a small value set, such as `alert`, `task_result`, `report`, `state_change`. Do not use dynamic template names or tenant/customer IDs as tags.

With Prometheus, histograms are exported as buckets and quantiles can be computed at the query layer. Configure buckets tailored to your desired SLOs; avoid creating excessive buckets without a specific operational question. During rollout, inspect the metrics endpoint and verify that the timer increments count and sum after test sends.

## 19. Tracking queue depth and oldest age

Queue depth shows how many deliveries are waiting. However, depth alone is not enough: 100 fresh deliveries may be less alarming than 5 deliveries that have been waiting far too long.

Track together:

- **Queue depth:** count of `PENDING` or `RETRY_WAIT` deliveries eligible to send.
- **Oldest age:** time from the earliest `ready_at` to now.
- **Enqueue rate:** rate at which deliveries are added to the queue.
- **Completion rate:** rate at which workers finish deliveries.
- **In-flight count:** count of deliveries currently `PROCESSING`.
- **Dead-letter count:** count of deliveries that exhausted retries or need intervention.

If the enqueue rate consistently exceeds the completion rate, the backlog will grow. If queue depth is low while oldest age is high, a delivery may be stuck due to a lease issue, broken route, or workers failing to claim it.

Queue depth gauges should read from performant repository/queue metrics rather than running heavy count queries on every scrape. You can update cached gauges periodically or use broker-native metrics. Ensure metrics do not double-count `PROCESSING` deliveries in the waiting queue.

## 20. Tracing a notification across services

Metrics reveal overall distributions; distributed tracing helps locate where a specific delivery is slowing down.

A trace may include spans such as:

```mermaid
flowchart TD
    A[Business event span] --> B[Persist outbox span]
    B --> C[Worker claim span]
    C --> D[Render message span]
    D --> E[Slack API client span]
    E --> F[Persist delivery result span]
```

Useful attributes:

- `messaging.system = slack`.
- `slack.method = chat.postMessage`.
- `slack.transport = web_api` or `incoming_webhook`.
- `notification.type = alert` or a normalized type.
- `delivery.attempt = 2` when tracking retries in traces.
- `slack.outcome = success`, `api_error`, `rate_limited`, or `unknown`.

Do not place tokens, webhook URLs, raw message text, emails, or customer data into span attributes. Use `trace_id`/`span_id` in logs for correlation. Do not use trace IDs as metric tags.

When handing work across a queue, propagate trace context with message/outbox metadata or start a new trace linked to the source trace. Do not assume an HTTP request's thread-local context automatically survives in another worker.

## 21. Correlation ID and structured logging

A helpful log event can include:

```json
{
  "event": "slack_delivery_completed",
  "event_id": "evt-123",
  "delivery_id": "dly-456",
  "attempt": 2,
  "destination_key": "support-alerts",
  "transport": "web_api",
  "method": "chat.postMessage",
  "queue_wait_ms": 820,
  "api_duration_ms": 415,
  "end_to_end_ms": 4930,
  "outcome": "success",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

This is an illustrative example. `event_id` and `delivery_id` can appear in controlled logs for tracing, but should not be used as metric labels. Do not log raw payloads, authorization headers, bot tokens, or Incoming Webhook URLs.

Keep field names and units consistent. If `queue_wait_ms` is in milliseconds, every service must use the same unit; avoid having one service log milliseconds and another log seconds in the same field.

## 22. Analyzing common failure patterns

| Observation | Possible cause | Investigation path |
|---|---|---|
| Queue wait rises, API duration steady | Insufficient worker capacity, growing backlog, low concurrency | Enqueue/completion rate, worker pool, queue depth |
| Queue wait low, API duration rises | Slow Slack/network, exhausted connection pool, SDK queue | HTTP client metrics, SDK behavior, 429, timeout |
| Dispatch wait rises | Worker claimed job but no sender thread picked it up | Thread pool, semaphore, CPU, payload rendering |
| API duration low but end-to-end high | Event arrived late at service or large queue wait | Source event time, ingress lag, queue timestamps |
| p50 healthy but p99 bad | A subset of requests hitting retries, timeouts, or specific destinations | Histograms by transport/method/outcome, sample traces |
| Queue depth rises and oldest age rises | System receives faster than it processes | Capacity, rate limits, worker throughput |
| 429 rises alongside retry delay | Sending above rate limits | `Retry-After`, per-channel throughput, concurrency |
| API succeeds but delivery persistence slow | Database or transaction bottleneck | DB pool, lock waits, commit duration |

Do not conclude Slack is slow solely from high API duration. Client-side measurements can include local queueing, connection pools, and response handling. Use traces or HTTP instrumentation to narrow down the cause.

## 23. Alerting on latency and backlog

Operational alerts should pair latency with impact signals:

- p95 queue wait exceeds threshold across multiple consecutive windows.
- Oldest pending delivery exceeds business deadline.
- End-to-end SLO burn rate increases.
- Queue depth rises while completion rate drops.
- HTTP 429 or timeout rate spikes abnormally.
- `UNKNOWN` delivery count rises.
- Workers stop sending heartbeats or in-flight deliveries are held too long.

Do not alert just because a single p99 sample spiked for one minute without backlog or SLO impact. Use appropriate time windows, thresholds, and sustained durations to avoid alert noise.

Every alert should have a dashboard, runbook, and owner. If the Slack sender itself is failing, you need an independent observation channel such as application logs, Prometheus/Alertmanager, or another incident system; do not rely solely on Slack to report that Slack cannot send.

## 24. Testing measurements and timestamps

Tests should not only assert that a metric exists; they must verify exact start and end points:

1. Create a delivery, delay worker claim by 2 seconds, and verify queue wait is approximately that delay.
2. Increase payload preparation time after claim and verify dispatch wait increases while queue wait does not.
3. Use a mock Slack server delaying responses to verify API duration increases.
4. With `AsyncMethodsClient`, induce internal queueing and verify the SDK call duration metric includes that wait time.
5. Simulate HTTP 429 and retry backoff; verify retry delay is measured separately.
6. Verify end-to-end latency from a valid event timestamp to Slack acknowledgement.
7. When event timestamp is missing or clock skew is negative, do not record negative durations as valid data.
8. Verify retries create multiple attempts but only one logical delivery.
9. Verify queue depth and oldest age do not double-count `PROCESSING` state.
10. Check that metric tags do not contain event ID, delivery ID, channel ID, or user ID.
11. Verify trace context propagates through the outbox/worker.
12. Check that logs contain correlation IDs without tokens, webhook URLs, or sensitive message payloads.

Use `MockWebServer`, WireMock, or a fake gateway to control response timing. For time-based tests, inject a `Clock` for wall-clock logic and an elapsed-time abstraction for deterministic testing; avoid long `Thread.sleep` calls in unit tests.

## 25. Spring Boot Actuator and Prometheus configuration example

With Spring Boot Actuator and the Micrometer Prometheus registry, you can expose a metrics endpoint for Prometheus to scrape:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: when_authorized
  metrics:
    tags:
      application: support-notification-slack
```

Dependencies typically include Spring Boot Actuator and the Micrometer Prometheus registry matching your Spring Boot version. Protect `/actuator/prometheus` with network policies or authentication; do not expose internal metrics publicly if unnecessary.

When running, verify `/actuator/prometheus` includes `slack_*` metrics after the sender records data. Exported names may be normalized according to Prometheus rules. Configure scrape interval and retention to fit your needs, avoiding overly aggressive scrapes that add unnecessary load.

## 26. Suggested dashboard layout

A notification operations dashboard should include these rows:

| Panel | Data |
|---|---|
| Delivery volume | Deliveries enqueued and completed per minute |
| Queue health | Queue depth, oldest age, queue wait p50/p95/p99 |
| Worker health | Active workers, in-flight count, dispatch wait, heartbeat |
| Slack API | SDK/API duration p50/p95/p99 by transport and method |
| Outcomes | Success, API rejection, 429, timeout, unknown |
| Retry | Attempts per delivery, retry delay, retry backlog |
| End-to-end | p50/p95/p99 from event to acknowledgement |
| Persistence | Delivery result write time and DB errors |

Organize the dashboard around investigation questions: where is the backlog sitting, is the Slack API slow, are retries climbing, and how long are users waiting? Each panel should state its units and metric scope.

## 27. Implementation principles

Clearly define `enqueued_at`, `claimed_at`, `send_started_at`, and `response_received_at`; measure queue wait, dispatch wait, API duration, and end-to-end latency separately. Use UTC timestamps for history, a monotonic clock for elapsed time within one JVM, and the database clock for cross-worker milestones where appropriate. With the async SDK, remember that future duration can include SDK queue wait.

Export Timers/histograms with low-cardinality tags and monitor p95/p99, queue depth, oldest age, retries, and outcomes. Propagate trace context across workers, include correlation IDs in logs, and protect sensitive data. SLOs must state clear start/end boundaries and treat Slack acknowledgement only as send acceptance, not as user read confirmation. Finally, test measurements by controlling each stage and alert based on backlog and real impact.

## 28. References

- [Micrometer: Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — measuring durations, histograms, and percentiles.
- [Micrometer: Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html) — tracking queue depth and time-varying values.
- [Spring Boot: Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Micrometer and Actuator integration.
- [Spring Boot: Prometheus endpoint](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.export.prometheus) — exporting metrics for Prometheus.
- [OpenTelemetry: Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — passing trace context across process and queue boundaries.
- [Java `System.nanoTime`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()) — measuring elapsed time in the JVM.
