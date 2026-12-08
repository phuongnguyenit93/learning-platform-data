# Traffic, Errors, Latency, and Saturation Metrics in Microservices

> **Topic:** Software Design Architecture → System Architecture → Microservices → Observability.
>
> **Focus:** The four essential observability signals — **Traffic, Errors, Latency, Saturation** — distinguish whether a system is busy, slow, broken, or nearing capacity limits. This lesson explains the business and technical meaning of each signal, how to measure per service and end-to-end across a request chain, how to build dashboards and alerts, and how to troubleshoot incidents with evidence.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define traffic, error rate, latency, and saturation precisely with appropriate numerators, denominators, units, and time windows.
2. Distinguish **per-service metrics** from **end-to-end user experience** in a microservices architecture.
3. Choose safe counters, histograms, gauges, and labels to capture the four signals across HTTP/gRPC, message queues, databases, and workers.
4. Interpret p50/p95/p99, error ratio, in-flight requests, queue depth, and concurrency to locate bottlenecks.
5. Write and explain illustrative PromQL queries for requests/second, error ratio, latency percentiles, and connection pool utilization.
6. Connect metrics to **SLIs/SLOs/error budgets**, design low-noise alerts, and drill down via logs and traces.
7. Design a load test or failure scenario to verify observability accurately reflects real behavior.

Threshold values and metric names in examples are **illustrative**. Tune them to each system's workload, HTTP library, Micrometer/OpenTelemetry exporter, latency budget, and actual SLOs.

## 2. Why Do These Four Signals Matter?

A microservices system often comprises multiple independent components:

~~~text
                       ┌──────────────────────┐
Clients ──► Gateway ──►│ Order Service        │
                       │                      ├──► Inventory Service ──► DB
                       └──────────┬───────────┘
                                  │
                                  ├──────────────► Payment Service ──► Provider
                                  │
                                  └──► Message Broker ──► Notification Worker
~~~

If customers report "unable to place an order," checking Order Service CPU alone cannot pinpoint the cause. The Gateway may be receiving more traffic than before; Payment may be returning errors; Inventory may be succeeding slowly; or queue workers may be saturated.

The four signals answer four distinct questions:

| Signal | Question | Example |
| --- | --- | --- |
| **Traffic** | How much work is arriving or being processed? | 500 requests/second into Order |
| **Errors** | How much work is failing to achieve the expected outcome? | 5% of checkout requests fail |
| **Latency** | How long does a unit of work take? | p95 checkout = 1.8 seconds |
| **Saturation** | How much resource or processing headroom remains? | DB pool at 95% connections, queue backing up |

Together, these are known in SRE practice as the **Four Golden Signals**. Reading them together reveals patterns: rising traffic can drive up saturation, push up latency, and eventually spike error rates.

**Not every relationship is linear.** A failing external dependency can cause 5xx errors even when CPU and memory remain low. A rate-limited service can return `429` very quickly, keeping p95 latency of accepted requests looking good while users still experience failures. Conversely, rising queue depth can warn of trouble earlier than error rate.

## 3. Setting Measurement Boundaries: External vs. Internal

### 3.1. User Experience vs. Service Health

Consider **`POST /checkout`**. Customers care whether the request completes and how long it takes. Internally, multiple calls happen:

~~~text
User → Gateway [35 ms]
            → Order [25 ms]
                ├── Inventory [140 ms]
                ├── Payment   [800 ms]
                └── DB commit [40 ms]
         → Response
~~~

If calls are sequential with no extra wait time, end-to-end latency approximates the sum of components. When there are parallel calls, retries, queues, serialization, network hops, and scheduling, you cannot simply add per-service p95 values to derive checkout p95.

**Two measurement layers must be kept distinct:**

- **External (black-box):** measured at the Gateway, edge, client, or via synthetic probes. This reflects behavior users actually observe.
- **Internal (white-box):** measured per service, dependency client, thread pool, queue, DB, and runtime. This diagnoses root causes.

A dashboard may show **high checkout p99**; linked traces may reveal many requests waiting on Payment connections. Metrics show the **magnitude and timing** of an issue; traces reveal the **path** of individual requests; logs provide **specific event context**.

### 3.2. Clarifying the Unit of Work

Depending on protocol, "one request" could be:

- One user HTTP/gRPC request.
- One downstream HTTP call made by a client.
- One message received by a consumer.
- One completed job.
- One committed transaction.
- One record processed in a batch.

Never mix different units into the same denominator. For instance, if a checkout retries Inventory three times, **one user request** generates **four downstream attempts**. Traffic and error rates differ at those two layers.

## 4. Traffic — Measuring Demand and Processing Throughput

### 4.1. What Is Traffic?

Traffic describes the rate at which work arrives or is processed over an interval. For HTTP, measure **requests per second (RPS)**; for queues, use **messages/second**; for batches, use **items/second**.

For example, over a 5-minute window:

[
\mathrm{RPS} = \frac{\text{requests in window}}{\text{seconds in window}}
]

Receiving 90,000 requests in 300 seconds yields an average traffic of 300 RPS. However, a 2,000 RPS spike lasting 10 seconds can be smoothed away by a 5-minute average.

A **cumulative counter** is the common metric type for total requests since process startup. Query systems apply `rate(...[5m])` to compute average per-second rates while handling counter resets on process restarts.

### 4.2. Useful Ways to Slice Traffic

| Dimension | Example | Purpose |
| --- | --- | --- |
| Service | `order-service` vs `payment-service` | Which service carries more demand |
| Operation/route template | `/orders/{id}`, `/checkout` | Which endpoint is growing |
| HTTP method | GET, POST | Distinguish reads vs. writes where meaningful |
| Environment/region/zone | `production`, `region-a` | Spot region-specific anomalies |
| Outcome | `success`, `error`, `throttled` | Separate served vs. rejected traffic |
| Caller/consumer class | `gateway`, `trusted-batch` | Identify demand source via controlled labels |

**Never place per-request, user, session, or order IDs into metric labels.** Every distinct label value creates a new time series; combinatorial growth overloads TSDBs and drives up costs.

### 4.3. Offered, Admitted, and Completed Traffic

To diagnose thoroughly, distinguish:

1. **Offered/requested traffic:** requests or messages entering the system boundary.
2. **Admitted traffic:** requests permitted into processing after rate limiting, authentication, or queue admission.
3. **Completed traffic:** requests reaching a defined outcome.
4. **Rejected/dropped traffic:** requests turned away due to limits, overload, timeouts, or policy.

If Gateway receives 1,000 RPS while Order only processes 600 RPS, internal throughput looks normal while 400 RPS are blocked. Looking only at Order traffic underestimates true demand and user impact.

### 4.4. Traffic for Event-Driven Services

For Kafka/RabbitMQ or similar queues, track at least:

- **Publish rate:** messages/second emitted by producers.
- **Consume rate:** messages/second successfully processed by consumers.
- **Attempt/retry rate:** processing attempts, which can exceed unique message count.
- **Lag/backlog:** pending volume; for offset-based systems, records behind the end offset.
- **Message age:** time a message waits before processing starts.
- **Dead-letter count/rate:** messages routed to a DLQ.
- **Duplicate/idempotency rate:** duplicate messages received without causing duplicate side effects.

**Message received** is not **message successfully processed**. A consumer reading rapidly and repeatedly failing/requeuing is not keeping up with business work.

### 4.5. Rising Traffic: Good or Bad?

Rising traffic can reflect product growth, batch runs, retry storms, bots, or error loops. Read it alongside errors, latency, and saturation.

Examples:

| Scenario | Traffic | Errors | Latency | Saturation |
| --- | --- | --- | --- | --- |
| Organic growth within headroom | Up | Steadily low | Steady | Slight rise |
| System approaching congestion | Up | May not rise yet | p95/p99 up | Queues/pools climb sharply |
| Retry storm | Downstream attempts spike | High | High | Downstream near full |
| Effective rate limiting | Gateway demand up; admitted capped | `429` may rise | Admitted latency stays steady | Kept within limits |

Traffic alone says neither good nor bad without context and an appropriate denominator.

## 5. Errors — Measuring Unmet Expectations

### 5.1. Defining Error Rate

A baseline error ratio:

[
\mathrm{ErrorRatio} =
\frac{\text{failed requests}}{\text{eligible requests}}
]

For example, 200 failed requests out of 10,000 eligible requests:

[
\frac{200}{10{,}000} \times 100\% = 2\%
]

Define **eligible request** and **failed** before calculating. Otherwise, two teams can publish the same metric name `error_rate` while measuring completely different things.

### 5.2. HTTP Status Does Not Equal Full Business Outcome

| Result | Common Handling | Questions to Clarify |
| --- | --- | --- |
| 2xx | Protocol success | Did the payload fulfill the intended outcome? |
| 3xx | Designed redirect | Are there loops or UI disruptions? |
| 400 | Invalid input | Did the user/caller send bad data? |
| 401/403 | Missing authn or authz | Authn/authz outage or expected denial? |
| 404 | Resource not found | Normal lookup miss or routing bug? |
| 408/499/client disconnect | Incomplete from which side? | Client closed connection, gateway timeout, or server? |
| 429 | Rate limited | Intentional protection or users impacted? |
| 500/502/503/504 | Server/downstream error | Counted in which availability SLI? |
| 200 with `status=FAILED` | HTTP ok, business failure | Should this count against the product SLI? |

Standard practice tracks **5xx ratio** as a vital operational signal, yet it is insufficient for every SLI. For example, checkout returning HTTP 200 with `paymentRejectedDueToSystemError` still fails the user experience. Conversely, HTTP 404 when looking up a non-existent SKU can be a completely valid result.

**Separate error categories** so dashboards do not conflate them:

- **Server/system failures:** unhandled exceptions, timeouts, dependency unavailable.
- **Client validation/authorization failures:** invalid requests or missing permissions.
- **Throttling/overload:** rejections due to capacity or quota limits.
- **Business outcomes:** out of stock, insufficient funds, invalid order state.
- **Degraded/partial success:** stale cache responses, skipped optional features, estimated results.

Which events count as "bad" in an SLI depends on the **user contract**. Never exclude an error class from an SLI merely to make charts look greener.

### 5.3. Error Budgets and SLOs

Suppose a service has an SLO:

> Over 30 days, at least 99.9% of eligible checkout requests complete successfully.

The allowed fraction of unmet requests is:

[
\mathrm{ErrorBudgetFraction} = 1 - 0.999 = 0.001 = 0.1\%
]

With 1,000,000 eligible requests in the window, the budget is **1,000 bad requests**. This is a **request-based SLO**; do not convert it into "43.2 minutes of downtime" unless the SLO is explicitly defined as a time-based ratio.

Define:

- **SLI:** ratio of eligible checkout requests finishing with the right business outcome.
- **SLO:** target threshold for that SLI over 30 days.
- **Error budget:** allowable bad behavior before breaching the SLO.
- **Burn rate:** rate of budget consumption relative to uniform consumption over the period.

A **10×** burn rate means the budget is depleting ten times faster than the average sustainable pace during that measurement window; it does not automatically mean the entire budget is exhausted without checking remaining time and prior consumption.

### 5.4. How Retries Skew Error Readings

One user request calls Payment three times: two timeouts, third succeeds.

- **User-facing attempts:** one request may ultimately count as successful.
- **Payment dependency attempts:** three calls, two failures, one success.
- **Saturation:** downstream received three times the work of the original request.

Therefore measure `user_request_total`, `dependency_attempt_total`, `retry_total`, and `final_outcome_total` separately. Naming all of them "requests" and summing them misstates both error rate and traffic.

Retrying write operations requires idempotency: a timeout does not prove the downstream did not commit.

### 5.5. Fallbacks and Partial Success

A Circuit Breaker opens and Order returns cached "likely in stock" with HTTP 200. For a browsing screen, that may be degraded success. For **reserving stock**, it is not completion.

Maintain metrics like `fallback_total`, `degraded_response_total`, `business_failure_total`, and business-flow SLIs. **A dashboard showing `5xx = 0` does not prove users are receiving correct service.**

### 5.6. Errors in Asynchronous Processing

For queue consumers, pair `processing_failure_total` with `processing_attempt_total` and `processed_success_total`. A message that fails and retries five times generates five error attempts, yet represents one unfinished business job.

Typically also track **time to complete**, ratio completed before deadline, **DLQ messages**, stuck job counts, and oldest message age. The SLI unit may be a **unique job** rather than raw attempts.

## 6. Latency — Measuring Time, Especially at the Tail

### 6.1. Where Does Latency Start and End?

Define start and end points explicitly:

- **Client-perceived latency:** from when the client sends the request until it receives the response/usable content.
- **Gateway latency:** from Gateway receipt until Gateway sends the response.
- **Server processing latency:** from framework receipt until the handler completes.
- **Downstream client latency:** from when a service calls a dependency until a result or exception returns.
- **Queue wait time:** time a message waits before a consumer starts processing it.
- **Execution time:** time a worker spends executing the business operation.

A checkout trace may show 150 ms of networking/queuing and 700 ms inside Payment; measuring only the Order handler or only DB queries misses what users actually wait for.

### 6.2. Averages vs. Percentiles

Suppose 100 requests: 95 take 100 ms; 5 take 5,000 ms.

Average:
[
\frac{95\times100 + 5\times5000}{100} = 345\mathrm{\ ms}
]

The number 345 ms hides the fact that **5% of customers waited 5 seconds**. Inspect the distribution:

- **p50:** roughly 50% of requests have latency less than or equal to this value.
- **p90/p95:** reflects most user experience, especially approaching the tail.
- **p99:** captures the slowest tail; requires sufficient sample counts and bucket resolution.
- **Max:** a single extreme request; highly sensitive to outliers.
- **Mean:** useful for capacity math or total work, but masks tails.

A percentile is a position in a **distribution**, not the percentage of time a service was healthy. `p95 = 800 ms` means roughly 95% of sampled observations did not exceed 800 ms under the measurement system's estimation method.

### 6.3. Histograms and How They Differ from Summaries

A **histogram** counts observations falling into latency buckets such as `le=0.1s`, `le=0.25s`, `le=0.5s`, `le=1s`, `+Inf`. By summing buckets across appropriate labels, Prometheus can estimate p95 across multiple replicas.

A **summary** provides client-calculated quantiles, which **cannot be summed or averaged** to compute a service-wide quantile. For multi-replica dashboards, histograms are generally far more practical.

Configure buckets close to SLO thresholds. If your goal is 95% under 400 ms but your only buckets are 0.1s and 10s, quantile estimation is too coarse to measure the 400 ms boundary accurately.

### 6.4. Latency of Successes vs. Failures

Do not measure only successful requests. A timeout may burn 3 seconds before failing; recording latency only for successes can make p95 **drop** during severe outages.

Track:

- Overall latency across all eligible attempts.
- Latency split by `outcome` (`success`, `failure`, `timeout`, `rejected`) using bounded labels.
- End-to-end latency of user operations.
- Dependency latency for root-cause isolation.

Avoid misreading fast failures: requests rejected immediately by a Circuit Breaker have ultra-low latency, which does not mean the downstream is healthy.

### 6.5. Never Add p95 Across Services

A request passes through Order, Inventory, and Payment. Each service having p95 < 200 ms does not guarantee end-to-end p95 < 600 ms:

- Slow behavior in service A and service B may affect **different requests**.
- Parallelism, queuing, network, timeouts, and retries alter the combined distribution.
- Percentiles are not linearly additive like means in general.

To know checkout p95, **measure checkout directly at its boundary**. Use traces to find which components consume time inside slow requests.

### 6.6. Threshold-Based Latency SLOs

Example:

> 99% of eligible `GET /catalog` requests complete within 300 ms over 28 days.

The SLI can be expressed as:

[
\mathrm{GoodLatencyRatio} =
\frac{\#\{\text{eligible requests with duration}\leq300\mathrm{ms}\}}
{\#\{\text{eligible requests}\}}
]

This "good events" definition aligns directly with user expectations. If success is also required, state explicitly whether the SLI is `successful AND fast` or separate availability and latency SLIs. Never merge definitions silently.

## 7. Saturation — How Much Capacity Remains Before Congestion?

### 7.1. What Is Saturation?

Saturation measures how close a resource or processing component is to its **available limit**. 80% CPU can be useful, yet many bottlenecks are not CPU:

- Thread or worker pools nearly full.
- DB connection pools out of idle connections.
- HTTP client connection pools waiting for leases.
- Queue backlogs growing faster than drain rates.
- Blocked event loops.
- Memory pressure or GC pauses.
- Disk I/O, network bandwidth, kernel file descriptors.
- Container CPU throttling or memory limits.
- Downstream concurrency quotas or provider rate limits.

**There is no single universal "saturation %" for an entire service.** Identify the genuinely scarce resources and measure utilization, pending work, and wait times.

### 7.2. Utilization vs. Queueing

If a thread pool has 100 workers and 95 are busy, utilization is 95%. Yet if tasks are tiny and queues are not growing, the service may still meet its SLO. Conversely, a DB connection pool at 60% utilization can still stall if DB lock contention drives query latency up.

Helpful paired metrics:

| Resource | Utilization Measure | Waiting / Exhaustion Signal |
| --- | --- | --- |
| Thread pool | Active / max threads | Queue size, rejected tasks |
| DB pool | Active / max connections | Pending threads, acquire latency |
| CPU | CPU utilization/throttling | Run queue, CPU pressure, request latency |
| Memory/GC | Heap used, RSS, GC pressure | Allocation failures, pause time, OOM |
| Message consumer | Active consumers, processing rate | Backlog, lag, oldest message age |
| Disk/network | IOPS/bandwidth used | I/O wait, retransmits, timeouts |
| Remote provider | In-flight calls, quota used | `429`, rejected requests, queueing |

**Saturation is a capacity concept**, not just a host metric. A service with plenty of free memory can stall completely when all 20 DB connections are occupied.

### 7.3. Little's Law — Why Concurrency Rises with Latency

In a stable system where arrival and completion rates are roughly equal:

[
L = \lambda W
]

Where:

- `L`: average number of items currently inside the system.
- `λ`: average completion rate, e.g., requests/second.
- `W`: average time spent in the system, in seconds.

For example, if Order serves 300 RPS with an average latency of 0.2 seconds inside the boundary:

[
L = 300 \times 0.2 = 60\text{ concurrent requests on average}
]

If a slow dependency increases latency to 0.8 seconds while throughput remains 300 RPS, expected concurrency rises to about **240**. A pool capped at 100 connections or 100 workers will start queuing and rejecting, triggering timeouts.

This law describes averages under steady state; do not use it to predict short-term peaks, systems with retries, backpressure, or imbalanced arrival/completion rates.

### 7.4. Rising Backlog Signals Capacity Deficit

Suppose Notification Worker receives 1,000 messages/minute while completing only 700 messages/minute. If the trend persists, backlog grows by roughly 300 messages/minute.

Queue depth is a snapshot; **backlog rate of change**, **oldest message age**, **consumer processing rate**, and **processing time** indicate deadline risk.

A queue with 50,000 messages is not necessarily alarming if jobs take milliseconds and deadlines are distant. A queue with just 500 messages can be critical if work must finish in 10 seconds and consumers are stalled.

### 7.5. Leading Indicators Before Errors

Saturation often rises **before** error rates. Example:

~~~text
Traffic rises
   ↓
DB pool active connections rise
   ↓
Pending requests waiting for connections rise
   ↓
p95/p99 latency rises
   ↓
Timeouts and HTTP 5xx rise
~~~

Catching pending connections and rising latency gives operators time to scale, shed load, or fix slow queries before customers face widespread errors.

However, saturation does not always precede errors: bad DNS, expired certificates, or misconfigurations cause immediate failures while resources sit idle.

## 8. Relating the Four Signals Through Scenarios

| Scenario | Traffic | Errors | Latency | Saturation | Priority Interpretation |
| --- | --- | --- | --- | --- | --- |
| Marketing campaign | Up | Low | Steady | Up | Demand rising within available headroom |
| DB pool starved | May be steady | May rise later | Tail up | Pending pool up | Connection/DB bottleneck |
| Payment Provider outage | Normal | 5xx/timeouts up | May be high | CPU not necessarily high | Dependency failure |
| Retry storm | Downstream attempts up | High | High | Pools/queues strained | Retries themselves amplify load |
| Gateway rate limiting | Offered up, admitted capped | `429` up | Admitted stays fast | Downstream protected | Demand exceeds policy |
| Worker lost broker connection | Publish keeps rising | Consumer errors or delivery fails | Message age up | Lag up | Async processing stalled |
| Cache ineffective | External traffic flat | May rise | DB/client latency up | DB QPS/pool up | Cache misses shift load downstream |
| Process restart | Counters reset | May cause brief spike | May shift | Remaining replicas absorb load | Watch rate resets and traffic redistribution |

Each row is a **diagnostic hypothesis**. Always confirm with logs, traces, and dependency metrics rather than guessing from chart shapes alone.

## 9. Choosing the Right Metric Type

### 9.1. Counter

Counters only increase during a process lifetime, commonly used for:

- `http_requests_total`
- `dependency_requests_total`
- `retry_attempts_total`
- `processed_messages_total`
- `failed_jobs_total`

Query `rate` or `increase` on counters—never read cumulative totals as RPS. Counters reset when processes restart; query engines must apply reset-aware functions like `rate`.

### 9.2. Histogram / Timer

Histograms record observation distributions such as:

- HTTP server request duration.
- HTTP client/dependency request duration.
- Queue wait duration.
- DB connection acquire latency.
- Job processing duration.

Micrometer `Timer` typically tracks **count and total time**, and exports buckets for percentile calculation when histograms are enabled. Enabling histograms across high-cardinality labels is expensive; reserve them for critical metrics and SLO boundaries.

### 9.3. Gauge

Gauges reflect instantaneous state:

- Active connections.
- In-flight requests.
- Current queue length.
- Consumer lag.
- CPU/memory usage.
- Thread pool active count.

Gauges go up and down and disappear if a process dies; never apply `rate(gauge)` to infer completed work unless the metric has explicit rate semantics.

### 9.4. Collection Availability (`up`)

`up=1` typically only means Prometheus scraped the target successfully. It **does not prove** user checkouts succeed, business responses are accurate, or databases are healthy.

If an exporter disappears, dashboards may stop showing new errors. Maintain dedicated alerts for **missing monitoring data** using `absent()` or scrape health checks. Never mistake "no visible errors" for "no errors" when collection is broken.

## 10. Metric Labels: Utility vs. Cardinality Risk

A time series is uniquely identified by metric name + label set. Example:

~~~text
http_server_requests_seconds_count{
  job="order-service",
  method="POST",
  uri="/orders/{id}",
  status="201"
}
~~~

**Good labels:**

- `service`, `environment`, `region`, `operation`.
- HTTP method and **route template**, e.g., `/orders/{id}`.
- Status code or status class; bounded outcome categories.
- Controlled dependency names.
- Queue/topic/consumer group when bounded and intentional.

**Labels to avoid:**

- `userId`, `email`, `orderId`, `traceId`, `requestId`.
- Raw paths with real IDs such as `/orders/987654`.
- Full URLs, query strings, raw exception messages, SQL statements.
- Arbitrary headers or tokens.
- Unbounded tenant/customer IDs without explicit series-count and access-control design.

Suppose a metric has 10 services × 10 routes × 5 statuses × 3 regions × 100,000 users. That single metric could produce **150 million label combinations**—and histogram buckets multiply that further. Therefore, **traces and logs store detailed IDs; metrics use bounded label sets**.

**Security reminder:** never place personal data or secrets into metric labels, exemplars, or tags in raw form. Look up individual requests through access-controlled trace/log systems.

## 11. Metrics Collection Architecture

A reference architecture:

~~~text
                        ┌──────────────────────────────┐
Client / Synthetic ────►│ Gateway + Edge Measurements  │
                        └──────────────┬───────────────┘
                                       │
     ┌─────────────────────────────────┴─────────────────────────┐
     │                                                           │
     ▼                                                           ▼
Order Service                                              Other Services
  ├─ HTTP server metrics                                    ├─ request metrics
  ├─ HTTP client metrics                                    ├─ dependency metrics
  ├─ JVM / thread / pools                                   └─ runtime resource data
  └─ trace context
     │
     ├────► Inventory / DB metrics
     ├────► Payment / provider metrics
     └────► Message producer / consumer metrics
                         │
                         ▼
           Metrics endpoint / OTLP exporter
                         │
                         ▼
           Collector / Scrape infrastructure
                         │
                         ▼
                  Time-series backend
                         │
                   ┌─────┴──────┐
                   ▼            ▼
                Dashboard   Alert rules
                   │            │
                   └──► Logs / traces for diagnosis
~~~

Typical responsibilities:

- **Instrumentation:** HTTP/gRPC middleware, Micrometer, OpenTelemetry, JVM, DB pools, queue clients.
- **Collection:** Prometheus scraping, OpenTelemetry Collector, or agents.
- **Storage/query:** time-series databases with tuned retention and query capacity.
- **Presentation/alerting:** Grafana/dashboards, rule engines, incident workflows.
- **Correlation:** logs and distributed traces carry trace/span IDs to jump from aggregate signals to individual requests.

Metrics do not replace traces or logs, yet they are the primary gateway for spotting which service or operation is shifting at scale.

### 11.1. Picking Measurement Points to Avoid Double-Counting

For an HTTP request from client → Gateway → Order:

- Gateway counts **external requests**.
- Order counts **service inbound requests**.
- Order's dependency client counts **outbound attempts**.
- Inventory counts **service inbound attempts**.

Never sum these counters and call the result "user requests." Each metric sits at a different boundary. On system-wide dashboards, pick **one canonical boundary per SLI**—for instance, Gateway for end-to-end requests or Order for business transactions.

### 11.2. Tracing and Sampling

You can inspect traces of slow requests to explain why p99 climbed, yet traces are usually sampled. **Never derive exact RPS or error rates solely from sampled traces** unless using validated sampling-adjusted estimation. Full-traffic counter and histogram metrics are the proper basis for SLIs.

## 12. PromQL Examples for the Four Signals

This section uses common metrics from **Spring Boot + Micrometer + Prometheus registry**. In many Micrometer versions, the HTTP server `Timer` meter `http.server.requests` exports as `http_server_requests_seconds_count`, `_sum`, and `_bucket` when histograms are enabled. Check `/actuator/prometheus` on your actual application for exact names and labels, as versions, exporters, and conventions vary.

Assume `job="order-service"`, `uri` is a route template, and `status` is an HTTP code. Do not treat the queries below as guaranteed metric names across every stack.

### 12.1. Traffic — RPS by Route

~~~promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job="order-service",
    uri!~"/actuator.*"
  }[5m])
)
~~~

- `rate(...[5m])` computes per-second rate of the counter over 5 minutes.
- `sum by (uri)` aggregates across instances/pods per route.
- `uri` must be a route template, not a raw URL with entity IDs.
- For service-wide traffic, drop `by (uri)` and filter to the appropriate request class.

To catch sudden 1-minute spikes, `rate(...[1m])` can be used at the cost of higher noise. At low traffic, short windows yield unstable rates.

### 12.2. Errors — HTTP 5xx Ratio

~~~promql
sum(
  rate(http_server_requests_seconds_count{
    job="order-service",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum(
    rate(http_server_requests_seconds_count{
      job="order-service"
    }[5m])
  ),
  1e-9
)
~~~

The query yields a ratio from 0 to 1, which can be multiplied by 100 for percentages.

**Denominator warning:** `clamp_min` prevents division by zero, yet it does not make a **zero-traffic interval** a meaningful error ratio. Alert rules must handle low traffic/absence explicitly and exclude out-of-scope routes. Numerator and denominator must share identical filters for service, route, method, and eligible traffic.

If policy treats `429`, `499`, or business failures as SLI errors, define and measure them explicitly. The 5xx query above measures **server-error ratio** only.

### 12.3. Latency — p95 from a Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{
      job="order-service",
      uri!~"/actuator.*"
    }[5m])
  )
)
~~~

- `histogram_quantile(0.95, ...)` **estimates** p95 from buckets.
- `le` is the bucket upper bound label; preserve `le` when aggregating classic histograms.
- `sum by (le,uri)` combines instances before computing the percentile.
- Results are in **seconds** for `_seconds_bucket` histograms.
- This query works only if histogram buckets are exported; having `_count` without `_bucket` is insufficient.

With Prometheus/OpenTelemetry native histograms, syntax and types differ. Never average per-pod p95 values to represent service-wide p95.

### 12.4. Latency SLI — Ratio Completing Within Threshold

Assuming a histogram has a `le="0.5"` bucket:

~~~promql
sum(rate(http_server_requests_seconds_bucket{
  job="order-service",
  uri="/checkout",
  le="0.5"
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    job="order-service",
    uri="/checkout"
  }[5m])),
  1e-9
)
~~~

This computes the fraction of measured checkout requests completing in **≤ 0.5 seconds** per the bucket; it does not automatically exclude failed requests. If the SLI means "successful within 0.5 seconds," filter by outcome/status or use a dedicated instrumented metric ensuring identical eligibility in numerator and denominator.

### 12.5. Saturation — Connection Pool

If HikariCP exposes gauges:

~~~promql
100 *
hikaricp_connections_active{pool="order-db"}
/
clamp_min(
  hikaricp_connections_max{pool="order-db"},
  1
)
~~~

This yields percentage of active vs. max connections for **a single pool**. With multiple instances, inspect per pool + instance rather than `sum(active)/max(max)` when evaluating cluster capacity. Pair with pending connections, acquire timeouts, and acquisition latency to distinguish a usefully busy pool from a congested one.

**HikariCP metric names and labels can vary** across Actuator, registry, and client setups. Verify against the live export endpoint rather than guessing.

### 12.6. Saturation — Queue Consumer

Assuming the system exports `queue_messages_ready` and `queue_oldest_message_age_seconds`:

~~~promql
queue_messages_ready{queue="notifications"}
~~~

~~~promql
queue_oldest_message_age_seconds{queue="notifications"}
~~~

These metric names are **illustrative examples requiring instrumentation or mapping from a broker exporter**. You cannot infer processing delay from queue length alone without knowing processing rate, concurrency, and message age.

## 13. Spring Boot, Micrometer, and OpenTelemetry

### 13.1. Leveraging Built-In Metrics

In Spring Boot, Actuator and Micrometer support HTTP servers, JVM, system, connection pools, and many client libraries. When exposing Prometheus metrics, applications configure the corresponding registry and endpoint.

Illustrative properties:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms,300ms,500ms,1s,2s
~~~

Notes:

- Endpoint and exporter configuration must match your Spring Boot/Actuator/Micrometer version.
- `percentiles-histogram` exports distribution buckets when supported by the registry.
- `slo` adds buckets at key latency thresholds.
- Protect metrics endpoints via internal networks, authentication, and infrastructure controls; never expose all metadata publicly by default.
- Avoid blindly enabling histograms on high-cardinality metrics.

This configuration is illustrative; verify emitted meter names and buckets on the live endpoint after deployment.

### 13.2. Timing a Specific Dependency with `Timer`

Suppose Order calls Inventory through a timeout-configured client. To measure duration, outcome, and actual downstream attempts:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class InventoryGateway {
    private final InventoryClient client;
    private final MeterRegistry registry;

    public InventoryGateway(InventoryClient client, MeterRegistry registry) {
        this.client = client;
        this.registry = registry;
    }

    public StockView getStock(String sku) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return client.getStock(sku);
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            Timer timer = Timer.builder("dependency.client.duration")
                    .description("Latency of Inventory client attempts")
                    .tag("dependency", "inventory")
                    .tag("operation", "get_stock")
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry);
            sample.stop(timer);
        }
    }
}
~~~

`InventoryClient` and `StockView` are illustrative business types. In production, **error classification** must follow the contract: a `404` "SKU not found" might be an expected outcome, while `503`/timeout should be flagged as infrastructure failure. An adapter can map exceptions to a stable outcome enum before recording metrics.

**Never place `sku`, exception messages, or raw URLs** in tags. Repeatedly calling `Timer.builder(...).register(registry)` with bounded tags usually returns the cached meter, though on hot paths consider pre-registering or relying on framework instrumentation.

When automatic HTTP client instrumentation is active, avoid adding redundant metrics with unclear boundaries. Keep automatic metrics for HTTP attempts and a separate metric for the **business operation** only when those boundaries truly differ.

### 13.3. Measuring In-Flight Work

Some metrics require a **gauge** of in-flight work, such as concurrent requests to Inventory:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicInteger;

public final class InventoryInFlight {
    private final AtomicInteger active = new AtomicInteger();

    public InventoryInFlight(MeterRegistry registry) {
        registry.gauge(
                "inventory.inflight.requests",
                active
        );
    }

    public void begin() {
        active.incrementAndGet();
    }

    public void end() {
        active.decrementAndGet();
    }
}
~~~

In real instrumentation, call `begin()` before the call and `end()` in `finally`, including on exceptions, cancellations, and timeouts. Keep the `AtomicInteger` instance referenced for the meter's lifetime; never instantiate a new gauge per request.

An in-flight gauge alone only shows current concurrency; combine it with throughput and request duration to detect queueing or pool limits.

### 13.4. Trace Context to Connect Metrics with Requests

Across services, use W3C Trace Context/OpenTelemetry or equivalent propagation. A consistent `traceId` lets you jump to slow traces when dashboards show rising latency.

However, `traceId` is **not a metric label**. When supported by your backend, **exemplars** can attach sampled trace IDs to histogram observations safely. This lets operators pivot from a histogram directly to a trace without creating a time series per request.

### 13.5. Metric Semantics and Versioning

OpenTelemetry/Micrometer semantic conventions evolve across versions. HTTP metrics may change names, units, or attribute keys on upgrades. During upgrades, verify:

- Old vs. new metric names.
- Label keys: `uri` vs. `http.route`, `status` vs. `http.response.status_code`.
- Classic vs. native histograms and bucket boundaries.
- Units: seconds, milliseconds, or bytes.
- Filters excluding internal/health routes.
- Whether dashboards, recording rules, and alerts still receive data.

Maintain dashboard provisioning or smoke tests checking **metric presence and semantics** after deployment so healthy services do not silently produce blank charts.

## 14. Designing SLIs/SLOs for Microservices

### 14.1. From User Journeys to SLIs

Do not pick an SLO merely because a metric happens to exist. Start from user journeys.

Example for an ordering platform:

| User Journey | SLI Definition | Measurement Boundary |
| --- | --- | --- |
| Browse catalog | Ratio of GETs returning valid data within 300 ms | Gateway or client |
| Place order | Ratio of valid checkouts confirmed within 2 seconds | Gateway + business outcome |
| Send confirmation email | Ratio of jobs sent within 60 seconds | Worker completion + enqueue time |
| Lookup order | Ratio of order reads succeeding within 500 ms | Edge/API operation |

An operation may have separate **availability SLOs** and **latency SLOs**. Error budgets and operational actions should tie directly to those SLIs rather than an unrelated aggregate 5xx percentage.

### 14.2. Defining Numerator and Denominator

Example checkout SLI:

~~~text
Eligible:
  - valid POST /checkout requests reaching the measured boundary
Good:
  - business checkout succeeded
  - completed before 2-second deadline
Bad:
  - eligible requests that timed out, returned 5xx,
    or failed business outcome due to system error
Excluded per contract:
  - classified test/synthetic traffic
  - well-defined validation failures from bad input
~~~

If policy chooses not to exclude certain cases, document that explicitly. SLIs must be queryable from real telemetry—not merely written in docs.

### 14.3. Error-Budget Burn Alerts

Suppose a 99.9% 30-day SLO gives a 0.1% budget fraction. If a recent window sees a 1% bad-event ratio, the burn rate is:

[
\mathrm{BurnRate} = \frac{1\%}{0.1\%} = 10
]

This means budget is burning 10× faster than the average sustainable pace. Reliable alerts use **multi-window** checks to confirm both sustained long-window impact and active short-window burning.

Guidelines:

- **Fast and severe:** high bad-event ratio over minutes affecting real users; respond urgently.
- **Slow and persistent:** lower bad-event ratio continuing for hours; can still exhaust substantial budget.
- **Very low traffic:** 1 failed request yields 100%; account for sample counts and real impact to avoid noisy paging.

Do not copy one burn-rate threshold blindly across different SLO windows and severities.

## 15. Operational Dashboards: What to Check First?

A service dashboard can be organized into four rows:

**Row A — User-perceived experience:**

- External RPS by user journey.
- Request success/bad ratio and bad request count.
- p50/p95/p99 end-to-end latency.
- Good-events ratio vs. SLO; error-budget trend.

**Row B — Active service behavior:**

- Inbound requests by route/method/status class.
- Outbound dependency latency/error/attempt rates.
- In-flight requests, rejected/throttled requests, retries, circuit-breaker states.
- Deploy/feature-flag annotations to correlate change timestamps.

**Row C — Capacity and saturation:**

- CPU and throttling, memory/GC.
- Thread pool active/queue/rejections.
- DB active/pending/acquire timeouts.
- Broker publish/consume rates, consumer lag, oldest message age.

**Row D — Diagnostics:**

- Services/dependencies with rising errors.
- Links to slow/error traces and correlated logs.
- Deployment events, autoscaling, external provider errors.

A system-wide dashboard should guide the eye from edge SLOs down to services and dependencies. **Do not fill the top row with dozens of CPU charts** when the primary operational question is whether customers can complete core workflows.

### 15.1. Choosing the Right Aggregation

| Metric | Across Multiple Replicas | Common Mistake |
| --- | --- | --- |
| RPS | `sum(rate(counter))` | Averaging per-pod RPS and calling it total traffic |
| Failure ratio | Sum failed / sum eligible | Averaging error ratios of busy and idle pods |
| Histogram latency | Sum bucket rates then `histogram_quantile` | Averaging per-pod p95 values |
| CPU utilization | Per pod, max/top and weighted as needed | Cluster-wide average hiding a hot pod |
| DB pool saturation | Per pool/instance, max or distribution | Summing active while dividing by one pool's max |
| Queue lag | Per queue/partition/group as appropriate | Summing away a single stalled partition |
| Restarts | Counter `increase` per replica | Mistaking counter resets for drops |

These aggregation choices determine whether dashboards **surface or hide localized failures**.

## 16. Alerting: Actionable Signals, Not Just Red Numbers

Every alert should answer:

1. **What is wrong?** Which SLI is burning, which dependency is failing, or which resource is nearing exhaustion.
2. **Who is affected?** User journey, service, region, or permitted tenant class.
3. **How severe is it?** Error budget burn, bad requests, traffic, and duration.
4. **What should on-call check first?** Dashboards, trace/log links, dependencies, recent deploys.
5. **Are there self-healing or load-shedding actions?** Rate limits, scaling, rollbacks, or restarts where appropriate.

Example alert set:

| Name | Signal | Suggested Priority |
| --- | --- | --- |
| High Checkout SLO burn | Multi-window bad-event ratio exceeding budget pace | Page on-call |
| Sustained high Checkout p99 | Tail latency degrading user experience | Depends on traffic/SLO |
| Payment dependency 5xx spike | Downstream attempt errors | Analyze alongside user impact |
| Sustained DB pool pending | Saturation + waiting | Early bottleneck investigation |
| Queue oldest age past deadline | Async job delayed | Page if business SLA requires |
| Scrape/ingest data loss | Monitoring untrustworthy | Dedicated observability alert |

**Do not page merely because CPU hit 80% for 2 minutes** if that is normal and requires no action. Equally, do not wait for HTTP error rates to spike before alerting when queue age already violates business deadlines.

### 16.1. Low Traffic and Missing Data

Easy traps:

- **0 errors / 0 requests** does not produce a meaningful error rate.
- Missing samples from a dead exporter differ from a counter sitting at `0`.
- 1 error / 1 request = 100%, yet absolute impact may be tiny.
- Long-term SLOs can still erode even with low sample counts in short windows.

Alerts must check minimum eligible counts, data completeness, SLO thresholds, and absence detection. Never silently treat `missing` as `success`.

## 17. Diagnosing Incidents Through the Four Signals

### 17.1. Scenario A: Traffic Surges and CPU Saturates

**Observations:**

- Order traffic jumps from 200 to 900 RPS.
- CPU usage and throttling rise.
- p95 latency rises from 150 ms to 1.2 seconds.
- 5xx errors rise a few minutes later.

**Interpretation:** capacity exhaustion is likely; confirm whether CPU is truly the bottleneck or merely rising with load.

**Next steps:** check HPA/replica count, CPU limits/throttling, request queues, CPU profiles, heavy endpoints, scaling lag, and rate limits. Scaling helps if CPU is the local bottleneck, but will not help if a shared DB is the real constraint.

### 17.2. Scenario B: Steady Traffic, Rising Latency, Low CPU

**Observations:** RPS unchanged; checkout p99 jumps 8×; Order pod CPU stays low; DB pool pending rises.

**Interpretation:** requests are waiting on resources, network, or dependencies. Low CPU does not mean the service is idle.

**Next steps:** inspect traces for DB acquire/query or Payment client spans; check DB lock contention, slow queries, pool settings, retries, and timeouts.

### 17.3. Scenario C: Immediate Errors, Low Saturation

**Observations:** right after deployment, `403` or `500` spikes; CPU 20%, memory flat; latency short.

**Interpretation:** likely an auth policy, token audience, certificate, routing, or config bug—not capacity exhaustion.

**Next steps:** compare configs, deploy timestamps, exception classes, logs, and traces. Distinguish legitimate policy `403`s from broken user flows. Follow rollback procedures if the deploy introduced a regression.

### 17.4. Scenario D: Steady HTTP 200 While Business Degrades

**Observations:** `5xx ≈ 0`; checkout returns `200`; fallback cache spikes; inventory reservations are unconfirmed.

**Interpretation:** technical availability fails to reflect business correctness.

**Next steps:** inspect business outcomes, degraded-response metrics, and OPEN dependencies; update SLIs to count what users actually need.

### 17.5. Scenario E: Queue Lag Grows While API Looks Healthy

**Observations:** API returns `202` quickly with zero 5xx. Notification worker slows down; message age exceeds 10 minutes.

**Interpretation:** async work is unfinished and invisible in synchronous HTTP latency.

**Next steps:** check publish/consume rates, per-partition consumer lag, worker concurrency, retries/DLQ, broker health, processing duration, and business deadlines. SLIs must measure **enqueue-to-completion**.

### 17.6. Scenario F: Good p95, Bad p99

**Observations:** `p95 = 180 ms`, `p99 = 5 seconds`; only a fraction of requests stall.

**Interpretation:** possible hot partition, GC pauses, intermittent DB pool exhaustion, background tasks, or dependency tail latency.

**Next steps:** inspect histogram buckets, max waits, traces of slow requests, and percentiles by route and instance. Never raise global timeouts merely to hide errors; longer timeouts hold resources even longer.

## 18. A Systematic Bottleneck-Finding Method

When users report "the service is slow," follow a structured sequence:

**Step 1 — Confirm impact:** start time, user journey, region, request count, bad-event ratio, and SLO.

**Step 2 — Pick the boundary:** did edge latency rise or only one service? If edge looks healthy while workers lag, inspect async workflows.

**Step 3 — Read traffic:** is there a spike, traffic-mix shift, retries, crawlers, or batch jobs? Never inspect only total RPS; a heavy route can surge while total RPS looks flat.

**Step 4 — Read errors:** which errors, at which boundary, how many, and are there fallbacks or partial successes? Separate client, business, and system failures.

**Step 5 — Read latency:** did p50/p95/p99 climb? Are there timeouts? By which route, dependency, and instance? Use traces to isolate slow spans.

**Step 6 — Read saturation:** which resource is near its limit? Inspect queues/pending/concurrency alongside utilization. Low CPU does not rule out DB or I/O saturation.

**Step 7 — Correlate timelines:** recent deploys, schema migrations, autoscaling, dependency outages, config changes, or rising cache misses.

**Step 8 — Intervene conditionally:** scale, shed load, enable backpressure, rollback, trim retries, tune queries, or restore dependencies based on evidence. Re-check all four signals and SLOs afterward to confirm recovery.

Avoid changing multiple variables at once when isolating root cause; simultaneous changes obscure individual effects.

## 19. Designing Experiments to Validate the Four Signals

A test environment includes:

- Gateway receiving requests.
- Order Service calling Inventory Service.
- Inventory supporting normal mode, injected latency, and controlled errors.
- Prometheus/Grafana or an equivalent metrics stack.
- Tracing with `trace_id` propagated across both services.
- A bounded load generator (e.g., k6, Gatling, or similar).

### 19.1. Test Scenarios

| Phase | Adjustment | Expected Observation |
| --- | --- | --- |
| Baseline | 50 RPS, Inventory 50 ms, 0% errors | Steady traffic; low errors; steady p95; pool headroom |
| Traffic burst | Ramp to 200 RPS briefly | Inbound RPS rises; saturation shifts with capacity |
| Slow dependency | Inventory adds 1.5 s to 20% of requests | p95/p99 rise; in-flight/pending may climb |
| Error injection | Inventory returns 503 on 10% of requests | 5xx/dependency failure ratio rises |
| Retry enabled | Bounded retries for eligible errors | Downstream attempt traffic rises; watch load |
| Pool constrained | Shrink connection/thread pool in test env | Pending queues, acquire latency, or rejections rise |
| Recovery | Restore baseline latency/errors | Errors/latency drop, backlogs drain |

**What to verify:** dashboards reflect changes at the right boundary. When injecting 503s, failed calls must show up on Inventory or Order client; if the client masks 503 as success, business-layer metrics must catch it.

### 19.2. An Illustrative Result Set

Suppose the test run captures three states:

| Metric | Baseline | Slow Inventory | Failing Inventory |
| --- | ---: | ---: | ---: |
| External RPS | 100 | 100 | 100 |
| Checkout 5xx ratio | 0.1% | 2% | 35% |
| Checkout p95 | 220 ms | 1,800 ms | 2,000 ms |
| Order CPU | 30% | 28% | 25% |
| Inventory client in-flight | 12 | 85 | 90 |
| DB pool pending | 0 | 22 | 0 |

These illustrative numbers show that **latency and in-flight counts can surge while CPU stays flat**. During failure mode, errors may fail fast or time out depending on fault injection, so latency does not always move in lockstep with error rate.

### 19.3. Verifying Instrumentation Quality

Do not stop at glancing at a dashboard. Verify technically:

- Counters increment per actual attempt without double-counting from proxies or retries.
- Histograms have buckets matching SLO thresholds and consistent units.
- Outcome metrics distinguish `success`/`failure`/`timeout`/`rejected` where required.
- Route labels use templates with zero user or request IDs.
- Counter resets after restarts do not produce fake spikes in `rate`.
- Killing a service or blocking its metrics endpoint triggers a missing-telemetry alert.
- Queue message age and lag are measured on the exact consumer group and partition.
- Dashboards aggregate across replicas using mathematically valid operations.
- Event-level outcomes can be reconciled via test clients, logs, and traces where needed.

This is **observability verification** in a test harness—distinct from guessing from a single chart line.

## 20. Common Anti-Patterns in Microservices

**1. Measuring only CPU/memory.** A low-CPU service can still stall on DB connections, network I/O, or waiting threads.

**2. Measuring only p50 or average latency.** Tail behavior can degrade user segments while averages stay green.

**3. Averaging per-pod p95 values.** Percentiles cannot be averaged; aggregate distributions or measure at a shared boundary.

**4. Recording latency only for successful requests.** Slow timeouts drop out of the sample, making dashboards look faster during outages.

**5. Summing request counters across Gateway and services.** One user request fans out into many service calls, inflating traffic counts.

**6. Conflating attempts with logical operations.** Retries raise downstream failure ratios while user-facing success differs.

**7. Treating HTTP 200 as absolute success.** Fallbacks and wrong business results still fail user goals.

**8. Treating 404/429 as always system errors or always harmless.** Meaning depends on API contracts and SLIs.

**9. Putting `userId`, `orderId`, or `traceId` in metric labels.** Causes cardinality explosion and potential data leaks.

**10. Using tiny rate windows on low-traffic services.** One error swings percentages wildly and triggers noisy alerts.

**11. Applying one universal saturation threshold to CPU, pools, and queues.** Different resources behave and saturate differently.

**12. Forgetting to monitor the monitoring.** When scrape targets vanish, blank or stale dashboards must never look like healthy systems.

**13. Mixing queue wait time with handler processing time.** Slow queues hide outside handler timers.

**14. Ignoring offered vs. admitted traffic.** Rate limiting keeps downstream happy while users get errors.

**15. Ignoring per-operation or per-dependency breakdowns.** One heavy route ruins service-wide p99; isolation requires operation-level detail.

**16. Raising timeouts to hide tail latency.** Longer timeouts increase saturation and push cascading failures downstream.

**17. Treating sampled traces as ground truth for error ratios.** Sampling biases and misses important requests.

**18. Failing to tie dashboards to SLOs and operational actions.** Pretty charts that cannot tell you when to act or who is hurt add little value.

## 21. Practice Exercises

### Exercise 1 — Compute Traffic and Failure Ratio

Over 5 minutes, Gateway receives 120,000 checkout requests. 100,000 valid requests reach Order; 1,000 valid requests fail from system errors; 19,000 are rejected for invalid input.

**Questions:** What is external RPS? What is the failure ratio among valid requests? Should the 19,000 validation failures count as SLO bad requests?

**Hints:**

- External RPS = `120,000 / 300 =` **400 RPS**.
- Failure ratio among valid requests = `1,000 / 100,000 =` **1%**.
- Whether validation failures enter the numerator/denominator depends on the **defined SLI**—never include or exclude them silently.

### Exercise 2 — Why Does Average Latency Mislead?

Out of 100 requests, 95 take 100 ms and 5 take 5,000 ms. Compute the average and explain why users still complain when the average is only a few hundred milliseconds.

**Solution:** Average is **345 ms**, yet 5% of requests wait around 5 seconds. Inspect histograms/tail percentiles and operation context.

### Exercise 3 — Inferring Saturation with Little's Law

A service handles 400 RPS with 250 ms mean latency. If latency rises to 1 second while throughput remains 400 RPS, how does average concurrency change?

**Solution:** Initially `L = 400 × 0.25 = 100`; afterward `L = 400 × 1 = 400`. If a pool caps concurrency at 150, queuing and rejections are likely. Evaluate steady-state assumptions, backpressure, and real resource limits.

### Exercise 4 — Counting Retry Attempts

A payment request makes 3 downstream attempts: attempt 1 times out, attempt 2 gets HTTP 503, attempt 3 succeeds. Describe user-facing availability, dependency error ratio, and total attempt count.

**Solution:** Depending on deadlines and idempotency, the user operation may succeed or time out. Downstream saw **3 attempts and 2 errors**; user success cannot be inferred from attempt metrics alone.

### Exercise 5 — Queue Dashboard Math

Producers enqueue 800 messages/minute while consumers finish 500 messages/minute; initial backlog is 5,000. Predict backlog after 10 minutes assuming constant rates and no drops/retries.

**Solution:** Backlog grows by `(800 − 500) × 10 = 3,000`, reaching **8,000 messages**. Also check oldest message age and deadlines; queue length alone does not define severity.

### Exercise 6 — Writing Operational Rules

A system has a 99.9% 30-day checkout SLO. Design an alert for sustained high burn rate and an early warning when DB pool pending rises before 5xx errors appear.

**Hints:** The first alert must use the exact checkout SLI bad-event ratio across long/short windows with a minimum request threshold. The second pairs pool pending/acquire latency with p95/p99 rather than CPU alone. Both need clear owners and investigation playbooks.

## 22. Production Observability Readiness Checklist

### Definitions and Instrumentation

- [ ] Key user journeys and user-facing measurement boundaries are listed.
- [ ] Traffic counts clear work units: requests, attempts, jobs, messages.
- [ ] Offered/admitted/completed/rejected traffic are separated where needed.
- [ ] Error ratios have matching numerators/denominators and separate technical, business, throttling, and degraded outcomes.
- [ ] Latency covers successes, timeouts, and failures per policy, with p95/p99 and SLO-aligned histogram buckets.
- [ ] Saturation covers real scarce resources: pools, queues, CPU/throttling, concurrency, memory/GC, broker lag.
- [ ] Service inbound requests and downstream outbound attempts are tracked separately.
- [ ] Labels have bounded cardinality and contain no credentials or per-request identifiers.

### Dashboards and Alerts

- [ ] Dashboards present all four signals over aligned time ranges by service/operation/region.
- [ ] Multi-replica aggregations are mathematically sound: summed rates, weighted error ratios, aggregated histograms.
- [ ] SLIs/SLOs define good, bad, eligible, window, and owner.
- [ ] Error-budget burn alerts reflect user impact and handle low traffic safely.
- [ ] Dedicated alerts detect dead metrics pipelines or missing scrape targets.
- [ ] Dashboards link to traces/logs and show deployment annotations for root-cause investigation.
- [ ] Runbooks exist for dependency failures, queue lag, and saturation.

### Verification

- [ ] Baseline, traffic burst, error injection, and slow dependency tests ran in a test environment.
- [ ] Counter resets, histogram buckets, and metric names were verified after restarts/upgrades.
- [ ] Blocked requests, retries, and fallbacks were verified not to inflate fake successes.
- [ ] Dashboards were checked to ensure hot replicas or partitions are not averaged out.
- [ ] Telemetry cost/cardinality, retention, and access control are monitored.

## 23. Key Takeaways

The four signals **Traffic – Errors – Latency – Saturation** provide a practical observability framework for microservices:

- **Traffic** measures incoming demand and served throughput.
- **Errors** measure work failing expected outcomes, requiring well-defined denominators and clear separation of technical vs. business failures.
- **Latency** measures processing duration and user experience—especially at p95/p99 tails—measured at proper boundaries with well-placed histogram buckets.
- **Saturation** measures how close resources and capacity are to exhaustion by pairing utilization with queues and wait times.

Combining all four signals along each user journey with SLIs/SLOs/error budgets and trace/log correlation lets operators distinguish **rising demand, failing dependencies, slow execution, and exhausted capacity**—and verify fixes with real numbers.
