# Measuring Throughput, Latency, and Resource Utilization in Microservices

## 1. Context: Measure Before Scaling

Microservices scalability is not proven by the number of services, number of pods, or whether autoscaling is enabled. A system is only scalable when it can handle additional workload within acceptable service quality limits and cost. To determine that limit, you must simultaneously measure **throughput**, **latency**, and **resource utilization along with saturation**.

For example, `catalog-service` increases from 100 to 250 requests/second, yet p99 latency jumps from 180 ms to 4 seconds and the database connection pool is exhausted. Looking only at throughput, a team might assume the system is scaling effectively. Looking only at CPU, the team might miss database or queue bottlenecks. Looking only at average latency, the team misses the subset of users experiencing severe slowness.

All three groups of measurements must be placed in the same context: **load type**, **deployment version**, **environment scope**, **time window**, **instrumentation accuracy**, and **error level**.

After this lesson, learners will be able to:
1. Define metrics and measurement units suitable for synchronous APIs, message processing, and batch workers.
2. Distinguish throughput, latency, concurrency, utilization, saturation, and error rate.
3. Design instrumentation, dashboards, and quantile queries over histogram data.
4. Use measurements to locate bottlenecks in services, networks, databases, caches, and message brokers.
5. Execute controlled load tests and interpret throughput–latency–resource curves.
6. Select autoscaling signals, SLOs, and alerts aligned with user experience.

## 2. The Three Pillars and Associated Measurements

| Group | Quantity | Common Units | Key Question |
| --- | --- | --- | --- |
| Throughput | Completed requests | req/s, req/min | How many requests does the system serve per second? |
| Throughput | Completed tasks or messages | jobs/s, messages/s | How many work units do workers consume? |
| Throughput | Data transferred | bytes/s, MiB/s | How many bytes do network or storage transfer? |
| Latency | Response time | ms, s | How long does one request take from the measured vantage point? |
| Latency | Queue waiting time | ms, s | How long does a task wait before execution begins? |
| Latency | Percentiles | p50, p95, p99 | What percentage of requests are served within threshold? |
| Resource | CPU | CPU cores, % quota | How much CPU time is the workload consuming? |
| Resource | RAM/heap | MiB, % limit | How much memory and heap are in use? |
| Resource | Connections and threads | active/max, pending | Do pools or executors still have capacity to accept work? |
| Resource | Disk/network I/O | IOPS, bytes/s, queue depth | Is the data path congested? |
| Saturation | Queue length, lag, throttling | item count, ms, % | Has demand exceeded processing capacity? |
| Reliability | Error rate | % or errors/s | How much work is failing? |

Do not interpret a single metric in isolation. Rising throughput can accompany rising errors. Low CPU can indicate a service blocked on I/O rather than plenty of spare useful processing capacity.

**Utilization** describes the amount of resource used relative to provisioned capacity or quota. **Saturation** describes waiting pressure, contention, or throttling when demand approaches or exceeds serving capacity. The two concepts are related but not identical: high CPU utilization does not necessarily mean queueing; low CPU utilization can still exhibit queueing due to an exhausted connection pool.

## 3. Define Measurement Goals Before Choosing Tools

Before enabling metrics broadly, determine:
- **Unit of work:** HTTP request, RPC, checkout transaction, event, job, or byte?
- **Start/end boundaries:** from client send to response receipt, from gateway to service, from message creation to successful processing?
- **Success criteria:** HTTP 2xx does not always equal business success; retries and duplicates can distort counts.
- **Breakdown dimensions:** service, operation/route, environment, version, region, availability zone, instance, consumer group.
- **Observation window:** 1 minute, 5 minutes, 1 hour, peak hour, or full day?
- **Latency budget:** e.g., checkout p95 below a threshold based on product SLO; thresholds must be established by the system.
- **Target load and growth plan:** current req/s, expected increase, and burst duration?

Every figure must state its scope. Saying "latency is 200 ms" lacks context: latency of which route, measured where, at which percentile, over what window, and whether failed and timed-out requests are included?

In microservices, measure both **externally observed product metrics** and **internal serving capacity metrics**. A system can keep internal throughput steady by failing fast with errors; from the customer's perspective, the outcome is still failure.

## 4. Measuring Throughput

### 4.1. Definition

Throughput is the number of work units completed per unit of time:

**Throughput = completed work items / observation duration**

If a service completes 18,000 valid requests in 3 minutes, average throughput is 18,000 / 180 = **100 req/s**. This is the 3-minute window average, and does not show per-second peaks.

Distinguish between:
- **Arrival rate (offered load):** requests/tasks arriving at the system per second.
- **Completion rate:** requests/tasks finished per second.
- **Successful throughput:** business-valid completions per second.
- **Accepted throughput:** items admitted for processing, possibly not yet completed.

When arrival rate consistently exceeds completion rate, queues or in-flight work tend to grow. In some situations the system intentionally rejects excess load via HTTP 429 or backpressure; completion rate may then drop while protecting the rest of the system.

### 4.2. Counting the Right Units

For synchronous HTTP, request counters typically increment upon completion with method, route, and status. Breakdowns can include:
- Total requests/s to the gateway.
- Requests/s per service or operation.
- Business-successful requests/s.
- 4xx, 5xx, timed-out, and canceled requests.
- Retry rate: one user action can generate multiple HTTP requests.
- Request size/response size if load varies with data volume.

For event-driven services, separate:
- **Published messages/s:** message production rate.
- **Consumed messages/s:** message reception rate.
- **Successfully processed messages/s:** completed processing rate.
- **Failed/retried messages/s:** failure and reprocessing rate.
- **Duplicate/deduplicated messages:** recognized duplicate deliveries.
- **Consumer lag/backlog:** unprocessed work remaining.

Do not treat handler invocation counts as successful business transactions when handlers involve retries, acks, and duplicate delivery.

### 4.3. Counters, Rates, and Time Windows

A counter is a monotonically increasing value that may reset on process restart. To express req/s, metric systems typically compute **rate** over a time range. For example, in Prometheus:

~~~promql
sum(
  rate(http_server_requests_seconds_count{
    job="catalog-service"
  }[5m])
)
~~~

The query above is an example depending on actual metric names exposed by the exporter/Micrometer. It computes the 5-minute average rate of observed requests, not an exact millisecond-level instantaneous value.

To break down by HTTP route:

~~~promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{
    job="catalog-service"
  }[5m])
)
~~~

With Prometheus data, path labels should be **route templates** like `/products/{id}`, not raw URLs containing product IDs. Putting individual IDs into metric labels creates very high cardinality.

In multi-instance systems, sum the rates of individual counters first. Do not sum raw counters and then take the rate across restarts, as counter resets may be obscured. For per-region or per-environment measurements, filter or group by those labels to avoid mixing unrelated data.

### 4.4. Bursts, Useful Throughput, and Limits

An average throughput of 100 req/s can hide a 1,000 req/s spike lasting a few seconds. Inspect short-window rates, concurrent connections, and queue depth as well. However, overly short windows are noisy due to scrape intervals or sparse traffic. Choose a window matching system reaction time.

At saturation, increasing offered load may leave completion throughput nearly flat while latency and errors surge. This curve provides clearer evidence of capacity limits than CPU alone.

## 5. Measuring Latency

### 5.1. Latency Has Multiple Definitions

**Client-observed latency** includes the client's full wait for the result, affected by DNS, connection setup, TLS, network, proxies, and server. **Server-side request duration** is measured from when the server begins handling at the instrumentation point until response completion. **Dependency latency** is the time spent calling a database, cache, or other service. **Queue waiting time** is the time a task waits before a worker starts executing it.

These numbers are not interchangeable:

~~~text
Client sends request
  → DNS / connect / TLS
  → Gateway / load balancer
  → Service receives request
  → Wait for thread/connection/queue
  → Business processing
  → Database or downstream RPC
  → Serialize and send response
  → Network back to client
Client receives response
~~~

Measuring at the gateway captures more layers of user experience than measuring inside a controller. Measuring inside a controller or repository remains useful for root-cause analysis, but does not reflect total user wait time.

For message processing, measure at least **time in queue**, **processing duration**, and **end-to-end event age**. A worker processing each event in 30 ms while backlog makes events wait 12 minutes does not meet real-time requirements.

### 5.2. Averages, Percentiles, and Distribution Tails

Suppose out of 100 requests, 95 complete in 100 ms and 5 take 4,000 ms. Average latency is:

**(95 × 100 + 5 × 4,000) / 100 = 295 ms.**

The average conceals the small group experiencing severe latency. Examine:
- **p50:** median, 50% of measurements do not exceed this value.
- **p90/p95:** level not exceeded by 90%/95% of measurements.
- **p99:** level not exceeded by 99% of measurements, useful for tracking tail latency.
- **Max:** helpful for debugging, though noisy and sensitive to window and sample size.

Do not compare p99 of 30 requests with p99 of 3 million requests as estimates of equal reliability. Percentiles with small sample sizes are highly unstable; always display **sample count** alongside the time window.

### 5.3. Histograms and Quantiles

Histograms store observation counts in buckets (typically labeled **le** for upper bound), total sample count, and total duration sum. This allows combining instances to estimate percentiles:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="catalog-service",
      uri="/products/{id}"
    }[5m])
  )
)
~~~

This example applies to **classic Prometheus histograms** with durations in seconds. Labels must reflect the actual exporter. If using native histograms, syntax and aggregation differ; choose the appropriate data type. The resulting p95 is **an estimate from bucket distributions**, not an exact percentile of raw samples.

To track by route while preserving grouping:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{
      job="catalog-service"
    }[5m])
  )
)
~~~

**Do not average per-instance p95 or p99 values** to get service-wide p95. Quantiles do not aggregate that way. Aggregate histogram buckets first and then compute the quantile, or compute from raw samples if available.

**Bucket boundaries must align with SLOs.** If a service has a 300 ms latency threshold, include a bucket at or near this threshold to compute compliance ratio. For example, a histogram with only 1 s and 5 s buckets lacks resolution for a 300 ms policy.

### 5.4. Calculating the Ratio of Requests Within Threshold

With a classic histogram having bucket `le="0.3"` (300 ms), the ratio of requests at or below 300 ms is:

~~~promql
sum(rate(http_server_requests_seconds_bucket{
  job="catalog-service",
  le="0.3"
}[5m]))
/
sum(rate(http_server_requests_seconds_count{
  job="catalog-service"
}[5m]))
~~~

This only applies when the bucket set actually includes 0.3 and the time series share the exact same scope. This is an observation-window ratio; handle zero-sample cases when building alerts or dashboards. Latency compliance may need to exclude or separately classify failed requests; align with the SLI definition.

### 5.5. Timeouts and Canceled Requests

A common instrumentation mistake is recording timer duration only on successful requests. Timeouts, client cancellations, retries, and exceptions are omitted from histograms, making the latency dashboard look best when production is failing heavily.

Instrumentation design must:
- Record duration for all observable outcomes using an `outcome` label.
- Count timeouts, cancellations, and retries as separate categories.
- Clearly define where the timer stops when the server cannot tell if the client received the response.
- Not rely solely on server-side metrics to measure requests blocked at the gateway or network.
- Combine external probes to observe end-to-end experience.

## 6. Relationship Between Throughput, Concurrency, and Latency

**Concurrency** is the number of work items currently being processed or inside the system at a given instant. It differs from throughput: 100 concurrent requests does not mean 100 requests/second.

In a stable system, with consistent units and measurement boundaries, Little's Law gives:

**L = λ × W**

Where:
- **L:** average number of work items in the system.
- **λ:** average completion rate when the system is in steady state.
- **W:** average residence time of a work item within the same boundary.

For example, `catalog-service` serves an average of 120 req/s with an average residence time of 0.15 s: average concurrent requests processing/waiting within this boundary is roughly **18**. If 120 req/s holds while W rises to 0.8 s, L rises to roughly **96**. This signals a need to investigate queues, dependencies, or slow processing.

Do not substitute p95 for **average W** in Little's formula. Nor should you apply the formula mechanically during overload when queues grow unboundedly or measured data excludes failed requests.

### 6.1. Queueing Behavior and Inflection Points

When demand approaches capacity, wait times typically grow rapidly and become volatile even while throughput stops rising proportionally. In workloads with high variability, queueing effects can appear well before CPU reaches 100%.

Example:
- Load 50 req/s: p95 100 ms, CPU 30%, low errors.
- Load 120 req/s: p95 180 ms, CPU 70%, low errors.
- Load 150 req/s: p95 900 ms, CPU 85%, thread pool pending growing.
- Load 180 req/s: successful throughput only 155 req/s, p95 several seconds, rising timeouts.

These values are illustrative, not default service limits. The critical signal is **successful throughput plateauing** while queues, latency, or errors surge.

## 7. Measuring Resource Utilization and Saturation

### 7.1. CPU: Cores, Quotas, and Throttling

CPU can be measured in CPU seconds/s, equivalent to the number of cores being used. For example, a service consuming 0.7 CPU seconds per second uses roughly **0.7 cores** in that window.

Illustrative query from container metrics:

~~~promql
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="production",
    container="catalog"
  }[5m])
)
~~~

The result approximates CPU cores consumed per pod, not a percentage unless divided by appropriate capacity or limit. In Kubernetes, CPU request, CPU limit, and scheduler effects mean different things:
- **Request:** resource used for scheduling decisions and certain sharing mechanisms.
- **Limit:** resource ceiling that can trigger CFS throttling.
- **Usage:** actual CPU consumed.
- **Throttling:** time/periods during which the workload is constrained despite runnable demand.

CPU at 60% of limit does not automatically mean 40% useful capacity remains; the bottleneck may be a single thread, a lock, or cgroup throttling. Monitor container CPU usage, busy threads, run queues, and latency together.

### 7.2. Memory: Heap, RSS, Working Set, and OOM

In Java applications:
- **JVM heap used:** heap space currently occupied by objects.
- **Heap committed/max:** memory committed by the JVM and configured ceiling, which may differ from container memory limit.
- **Non-heap/direct/native memory:** metaspace, thread stacks, direct buffers, native libraries.
- **Container working set/RSS:** OS view of active memory, not identical to heap.
- **GC pauses and allocation rate:** indicators of allocation/collection pressure.
- **OOMKilled/restarts:** signal that limits were hit or memory faults occurred.

A service at 50% heap but with memory working set near the limit can still be OOM-killed due to native allocations, direct buffers, large thread counts, or other memory regions. Conversely, high heap used alone does not prove a memory leak: examine post-GC trends over time and profile when needed.

Measure heap, non-heap, container memory, restarts, GC pauses, allocation rate, and throughput together to determine whether adding memory actually improves processing capacity.

### 7.3. Databases and Connection Pools

Microservices can be constrained by connection pools even when CPU is low. Useful metrics:
- Active connections, idle connections, max connections.
- Pending acquire requests, acquire wait time.
- Query latency p95/p99, waiting query count.
- Database CPU, I/O, lock waits, slow queries, connection cap.
- Transaction duration and deadlock/retry rates.

For example, a pool capped at 20 connections has 20 active, pending acquires climb continuously, API p95 spikes, yet app CPU is only 25%. Increasing replicas can create **higher total connection contention against the database**, worsening the issue. Optimize queries, indexes, transaction length, pool sizing, and database capacity before blindly scaling the service.

### 7.4. Thread Pools and Executors

For blocking servers or worker executors:
- Active threads / configured max.
- Queue depth / queue capacity.
- Task wait time, rejection count.
- Task execution time.
- Lock contention and blocked threads.

Unbounded queues may keep visible throughput steady initially, but build backlogs and memory pressure. Bounded queues, admission control, and backpressure help surface errors early and protect already-admitted requests.

### 7.5. Message Brokers

For Kafka or similar brokers, monitor producer rate, consumer processing rate, lag per partition/consumer group, retries, rebalances, batch sizes, and wait times. Lag grows when inbound exceeds processing capacity over sustained periods.

Do not treat lag measured in "message count" and message age as equivalent: 1,000 tiny messages may be easier to process than 50 large ones; true latency should be measured from when an event was written/created to completion, with proper clock and timestamp management.

### 7.6. Disk, Network, and External Dependencies

Other bottlenecks include:
- Disk IOPS, throughput, latency, queue depth, available space.
- Network throughput, TCP retransmissions, connection errors.
- DNS/connect/TLS times for outbound calls.
- Rate limiting, 429s, quotas from external services.
- Cache hit ratio and cache-miss latency.
- Service mesh/proxy CPU, queues, and timeouts.

If an API is slow due to an upstream quota, scaling out pods may simply increase rejected requests. Distinguish between a service lacking processing capacity and an external dependency throttling traffic.

## 8. From RED and USE to a Useful Dashboard

Two complementary methodologies:

**RED** (Rate, Errors, Duration): focuses on request-serving services. Measures request rate, errors, and duration distribution by service/route.

**USE** (Utilization, Saturation, Errors): focuses on resources. Measures utilization, queueing pressure, and resource errors across CPU, RAM, network, disk, connection pools, and thread pools.

A per-microservice dashboard can be organized as:

| Panel Group | Recommended Charts |
| --- | --- |
| Experience/SLI | Request rate, success rate, p50/p95/p99, SLO compliance |
| Traffic | Requests/s by route, method, region, version; request size |
| Errors | 5xx/s, timeouts/s, rejected/s, retry rate, business errors |
| CPU | Cores used, requests/limits, throttling, restarts |
| Memory/GC | Heap, working set, GC pauses, allocation, OOMs |
| Dependencies | Database query latency, pool pending, outbound RPCs, cache hits |
| Asynchronous | Message arrival/process rates, consumer lag, event age |
| Release | Deploy timestamps, image digests, config revisions, canary ratio |

Every panel must clearly display **environment**, **service**, **version**, **region**, time range, and units. Avoid showing p99 without sample counts or plotting dual axes with different units unlabeled.

**A dashboard is for triage**, not necessarily a replacement for deep diagnostic views. Once an inflection point is spotted, switch to traces, database performance views, or profilers to confirm root cause.

## 9. Instrumentation in Java/Spring Boot Applications

With Spring Boot, Micrometer and Actuator are common choices for exporting metrics. Adding a registry (such as Prometheus), exposing internal endpoints, and configuring collectors must follow each environment's security policies.

Illustrative configuration snippet:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: catalog-service
~~~

Add the actuator and corresponding registry dependencies as structured in your project, and secure the endpoint; do not expose the Prometheus actuator endpoint publicly to the internet by default.

For HTTP servers, Micrometer can provide duration metrics by route/status. Application metric names may use dots, and when exported to Prometheus are normalized to its naming conventions and units, such as series ending in `_seconds_count` or `_seconds_bucket`. Always **inspect actual exported metrics** before copying PromQL into dashboards.

### 9.1. Timing a Business Operation

Example measuring a specific processing path using Micrometer `Timer.Sample`:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class PriceLookupService {
    private final MeterRegistry registry;
    private final PricingClient pricingClient;

    public PriceLookupService(MeterRegistry registry, PricingClient pricingClient) {
        this.registry = registry;
        this.pricingClient = pricingClient;
    }

    public Price lookup(String productId) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            return pricingClient.fetchPrice(productId);
        } catch (RuntimeException ex) {
            outcome = "failure";
            Counter.builder("catalog.price_lookup.errors")
                .tag("reason", "dependency_error")
                .register(registry)
                .increment();
            throw ex;
        } finally {
            Timer.builder("catalog.price_lookup.duration")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry);
            sample.stop(registry.timer(
                "catalog.price_lookup.duration",
                "outcome", outcome
            ));
        }
    }
}
~~~

This snippet illustrates starting and stopping a sample across all outcomes; `PricingClient` and `Price` are hypothetical classes the project provides. In real implementations, **declare histogram configuration on the corresponding meter** rather than registering a `Timer.builder` unused for stopping as in the example. A cleaner, more consistent approach is holding a `Timer` or using a `MeterFilter`/distribution configuration at the registry level and calling `sample.stop` on that configured meter. This avoids the misconception that calling a separate builder mutates the timer of the same name on the next line.

Alternative `finally` block if histogram settings are configured via `MeterFilter`:

~~~java
finally {
    Timer timer = registry.timer(
        "catalog.price_lookup.duration",
        "outcome", outcome
    );
    sample.stop(timer);
}
~~~

Be careful not to use `productId` as a metric tag. Every ID creates a new series and can overwhelm the time-series database. If you need to trace by `productId`, use logs/traces with appropriate security policies.

### 9.2. Low-Cardinality Tags

Tags should keep a bounded set of values, for example:
- `service`, `environment`, `region`, `version`.
- `method`, `route template`, `outcome`, `status code`/status class.
- `dependency name`, `operation type`, `consumer group` (if managed).

Avoid:
- `userId`, `productId`, `orderId`.
- Full URLs with query strings.
- `requestId`, `traceId` in metric labels.
- Unnormalized exception messages.
- Unbounded tenant IDs.

High-cardinality metrics inflate storage costs, slow queries, and can cause telemetry loss right during an incident.

### 9.3. Using Traces to Explain Latency

An end-to-end trace might show:
- API Gateway: 20 ms.
- `order-service`: total handling 400 ms.
- `inventory-service`: outbound call 260 ms.
- Inventory database: query 220 ms.
- Serialization and network: remainder.

Spans can be nested; **do not blindly sum all durations**, because parent duration usually already includes children. Traces reveal the critical path, wait points, retries, and downstream bottlenecks. Metrics show trends and scale; traces show the structure of a single execution.

Sampling can cause traces not to fully represent all requests, especially rare tail latency. Do not compute percentiles from a small number of arbitrarily sampled traces and treat them as service-wide latency. Use metric histograms as the primary statistical signal and traces for investigation.

## 10. Reference PromQL Queries

These examples assume classic Prometheus histogram metrics exported by the app with labels like `job`, `uri`, `status`. Replace metric/label names with actual observed data. Each query must select the same environment and instance set under evaluation.

**Total catalog requests/s:**

~~~promql
sum(rate(http_server_requests_seconds_count{
  job="catalog-service"
}[5m]))
~~~

**HTTP 5xx error ratio:**

~~~promql
sum(rate(http_server_requests_seconds_count{
  job="catalog-service",
  status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    job="catalog-service"
  }[5m])),
  0.000001
)
~~~

**p95 latency by operation:**

~~~promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{
      job="catalog-service"
    }[5m])
  )
)
~~~

**Average request duration (seconds) service-wide:**

~~~promql
sum(rate(http_server_requests_seconds_sum{
  job="catalog-service"
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    job="catalog-service"
  }[5m])),
  0.000001
)
~~~

**JVM heap used (bytes), summed across memory pools:**

~~~promql
sum by (job) (
  jvm_memory_used_bytes{
    job="catalog-service",
    area="heap"
  }
)
~~~

**CPU cores per pod:**

~~~promql
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="production",
    container="catalog"
  }[5m])
)
~~~

**Note when building dashboards:** The division query uses `clamp_min` to avoid division by zero when there are no requests, though the result can then be mistaken for a data-backed ratio. Production dashboards should add a minimum request-count condition or display an "insufficient samples" state instead of treating zero-traffic periods as a good SLI.

Kubernetes/container metrics may come from cAdvisor/kubelet, metrics-server, or collectors depending on the cluster. Cluster label configurations do not automatically match every example. The PromQL section illustrates transformations and statistical meaning, not a substitute for inspecting actual series.

## 11. Measuring End-to-End Across Multiple Services

An order placement journey might look like:

~~~text
Client → API Gateway → order-service → inventory-service → database
                       |
                       +→ payment-service → external payment gateway
                       |
                       +→ message broker → notification-service
~~~

There are at least four slices:
1. **Client-side:** time the user waits to place the order; includes gateway and network.
2. **Order API:** request duration until the order-accepted response is returned; notification may not have sent yet.
3. **Dependencies:** time in inventory, payment, and database; inspect call rates, timeouts/retries.
4. **Async completion:** time from event publication until notification is successfully processed.

If Order API returns 202 Accepted after 30 ms while the downstream job takes 15 minutes, good API latency does not prove the business requirement completed on time. Measure **business completion latency** from acceptance to terminal state.

When defining SLOs, distinguish:
- **Synchronous SLI:** duration and outcome of synchronous requests.
- **Asynchronous SLI:** work age, deadline completion rate, and backlog.
- **Business SLI:** completed orders, confirmed payments, consistent inventory.

Avoid double-counting a transaction when retries or compensating transactions occur. Link metrics with traces/logs via service, version, environment, and correlation identifiers in observability tools, without putting full correlation IDs into metric labels.

## 12. Collecting and Maintaining Measurement Reliability

An observability pipeline may include app metric export → collector/scraper → time-series database → dashboard/alerts. Every layer has risks:

- Overly sparse scrape intervals miss short spikes.
- Exporter restarts reset counters; querying raw counters yields false conclusions.
- Clock skew distorts span timestamps or event age.
- Overloaded collectors drop metrics or traces.
- Unconditional or biased sampling skews tail latency.
- High cardinality increases ingestion/cost and slows queries.
- Inconsistent labels cause aggregations to mix different services or environments.
- Metrics recorded only on success paths omit timeouts and exceptions.
- Broadly exposed endpoints may leak internal information.

Instrumentation rollout process:
1. Define metric names, types, units, and tags.
2. Define start/end boundaries for each measurement and error handling.
3. Record metrics reflecting actual runtime behavior.
4. Validate exported series in non-production.
5. Build dashboards with proper windows and aggregations.
6. Create alerts aligned with SLOs and impact, not arbitrary thresholds.
7. Measure instrumentation and collector overhead.
8. Monitor the health of the observability pipeline itself.

Maintain backward compatibility when renaming metrics, as dashboards and alerts may depend on old names. Histogram buckets and labels are also part of the observability contract to manage during changes.

## 13. Designing Load Tests to Evaluate Scalability

A load test aims to answer: at what offered load does the system begin missing its SLO, because of which resource or dependency, and does changing capacity improve it?

### 13.1. Load Models

**Closed workload:** a fixed number of virtual users send requests, typically starting the next iteration after the previous finishes. When latency rises, request generation rate drops automatically. Without recognizing this property, tests can hide saturation.

**Open workload:** load arrives at a preset rate, largely independent of response speed; suited for testing capacity against specific arrival rates and exposing backlogs, provided the load generator has enough capacity and measurement records events accurately.

Choose a model reflecting real behavior, or run both to observe differences. Common test profiles include:
- **Baseline:** everyday operating rate.
- **Ramp-up:** gradual increase toward target load.
- **Stress:** pushing beyond capacity to find breaking points and protective mechanisms.
- **Spike:** sudden short-term surge.
- **Soak:** sustained load over many hours to reveal leaks, GC issues, and pool exhaustion.
- **Recovery:** dropping load and checking whether queues, latency, and memory recover.

### 13.2. Before Running Tests

Lock down environment, image digest, config revision, database size, dataset, dependency versions, and topology. Verify test data does not trigger side effects outside the test environment; confirm the load generator, network, and collectors have sufficient capacity to measure.

Run a warm-up if measuring steady state, especially for Java apps with JIT, caches, and connection pools. Reports must state whether warm-up is excluded from results, and never compare runs directly if traffic mixes differ.

### 13.3. k6 Example: Holding Target Arrival Rate

~~~javascript
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    catalog_steady: {
      executor: "constant-arrival-rate",
      rate: 80,
      timeUnit: "1s",
      duration: "5m",
      preAllocatedVUs: 100,
      maxVUs: 300
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<500"]
  }
};

export default function () {
  const response = http.get(
    __ENV.BASE_URL + "/api/products/sample-product",
    { tags: { operation: "product_lookup" } }
  );
  check(response, {
    "request returned 200": (r) => r.status === 200
  });
}
~~~

This example assumes environment variable `BASE_URL` points to an **authorized test/staging endpoint**, and `sample-product` is an existing fixture. The thresholds of 1% errors, 500 ms p95, and 80 req/s arrival rate are illustrative; replace them with real SLOs and capacity targets. Do not run load scripts against production without an approved plan and operational authority.

**Reading the results:** k6 may indicate iterations could not be scheduled at the desired rate if VUs are insufficient or the load generator saturates. Check requested rate vs. actual rate, dropped iterations, load-generator CPU/network, and error rates. If the generator cannot emit the load, results cannot prove the backend handles it well.

k6's `http_req_duration` reflects specific parts of the HTTP request phase; it does not equal full browser rendering or end-to-end business transactions. When user experience measurement is needed, combine synthetic/browser telemetry or RUM.

### 13.4. What Should a Test Run Record?

At minimum:
- Objective, workload model, and traffic mix.
- Image digest, config revision, data volume, replica count, CPU/memory requests/limits.
- Timestamps and duration of each load phase.
- Offered load, completed throughput, successful throughput, error rate.
- Client and server p50/p95/p99 latencies.
- CPU cores/quota/throttling, memory/GC, DB pool, broker lag, network.
- Scaling events, deployments, restarts, abnormal GC.
- Conclusion on where SLO violations begin and root-cause evidence.

Do not save only a final dashboard screenshot. Results are valuable when enough details are retained to reproduce the experiment and compare future changes.

## 14. Example Analysis: A Service Beginning to Saturate

Suppose a `catalog-service` test keeps pods fixed at 3, with data and config unchanged:

| Offered load | Successful throughput | p95 latency | Error rate | CPU / pod | Pool pending |
| --- | --- | --- | --- | --- | --- |
| 60 req/s | 60 req/s | 90 ms | 0.1% | 28% | 0 |
| 120 req/s | 119 req/s | 130 ms | 0.3% | 52% | 0 |
| 180 req/s | 176 req/s | 240 ms | 0.8% | 73% | 2 |
| 220 req/s | 195 req/s | 900 ms | 8.0% | 78% | 40 |
| 260 req/s | 197 req/s | 2,300 ms | 18.0% | 80% | 105 |

*All figures above are illustrative and do not represent a real system.*

From the table we observe:
- At 60–180 req/s, throughput tracks offered load closely and latency rises moderately.
- From 220 req/s onward, successful throughput nearly stalls while p95 and errors surge.
- Rapidly rising pool pending signals a need to examine database queries, pool size, and wait times.
- CPU around 80% indicates pressure, but is **not yet sufficient proof** that CPU is the primary bottleneck.

Investigation steps:
1. Compare traces to determine whether latency is in the handler, database, or downstream calls.
2. Inspect connection acquire waits, query times, locks, and transaction scope.
3. Check whether request mix changed with load.
4. Check timeouts, retry amplification, and how failed requests are counted.
5. Optimize the bottleneck and rerun the exact scenario; if more replicas are needed, check total database connection cap.

If target p95 is 300 ms and max error rate is 1%, empirical capacity of this setup can only be reported up to the **observed compliant load**, e.g., 180 req/s in this scenario. Do not claim stable 200 req/s capacity just because peak successful throughput hit 197 req/s in one run.

## 15. Measuring Horizontal Scaling Effectiveness

**Horizontal scaling** adds or removes instances. A basic experiment holds workload and config constant, varying only replica count:

| Replicas | Offered load | Successful throughput | p95 | Total CPU | DB connections |
| --- | --- | --- | --- | --- | --- |
| 1 | 100 req/s | 95 req/s | 480 ms | 0.9 core | 12 |
| 2 | 100 req/s | 100 req/s | 180 ms | 1.1 core | 22 |
| 4 | 100 req/s | 100 req/s | 150 ms | 1.4 core | 38 |

This is illustrative. Adding instances improves latency at the same load, but does not increase throughput while offered load remains 100 req/s. To measure how much capacity increases, raise offered load for each configuration and find the highest load still meeting SLO.

You can use **scale efficiency** based on SLO-compliant capacity:

**E = (capacity_N / capacity_1) / N**

If 1 replica handles 100 req/s and 4 replicas handle 320 req/s at the same SLO threshold, relative scaling efficiency is (320/100)/4 = **0.80**. This is an approximate comparison; keep dataset, dependency limits, and workload equivalent. If the database becomes a shared bottleneck, efficiency drops as replicas are added.

Even a stateless service can encounter scaling barriers from:
- Database write locks or connection caps.
- Cache hot keys, cold caches after scaling.
- Broker partition counts or consumer group limits.
- Third-party API rate limits.
- Distributed locks and synchronous transactions.
- Centralized queues or coordinators.

Therefore, measure both the service **and** shared resources when evaluating scalability.

## 16. Autoscaling: Choosing the Right Signal and Window

HPA/KEDA or other autoscalers can scale on CPU, memory, request rate, concurrency, queue depth, or consumer lag. A useful metric must correlate clearly with capacity demand and be stably measurable.

**CPU-based:** reasonable for CPU-bound workloads, but can react poorly when apps wait on databases. CPU utilization must also be understood relative to CPU requests/limits, not confused with node %.

**Request rate per replica:** helpful when per-request cost is relatively uniform. If request mix varies widely, break down by operation or supplement with latency/error metrics.

**In-flight requests/concurrency:** closely tracks concurrent demand, suited to some gateways/servers, though requiring bounded threads, pools, memory, and proper instrumentation.

**Queue length/consumer lag:** typically useful for async workers, but requires estimating processing rate, work age, throughput, and broker limits.

An intuitive formula for proportional control is:

**desiredReplicas ≈ ceil(currentReplicas × currentMetric / targetMetric)**

This is just the basic proportionality principle; real algorithms include stabilization windows, tolerance, min/max replicas, metric history, scale-up/down policies, and startup delays. Do not treat this formula as the entirety of Kubernetes HPA behavior.

Autoscaling risks:
1. Scaling too late: requests time out before new pods are ready.
2. Scaling causes a stampede: many pods open database connections simultaneously, overloading the DB.
3. Oscillating scaling: short-window metrics or cache warm-ups cause repeated scale-up/down.
4. Scaling on meaningless metrics: high memory from caching is not necessarily a load signal needing more pods.
5. Exhausting quota/cluster capacity: the autoscaler wants more pods, but none can be scheduled.
6. Unscalable shared dependencies: pods increase while database or third-party quotas stay flat.

Autoscaling design should pair with queues/backpressure, readiness, startup times, resource limits, headroom, max capacity caps, and alerts when scaling fails to meet targets.

## 17. SLOs, Error Budgets, and Alerting

An **SLI (Service Level Indicator)** is an observed metric such as the ratio of requests meeting criteria or latency. An **SLO (Service Level Objective)** is a quantitative target on an SLI over a window. An **Error budget** is the permissible margin of deviation under the SLO.

Illustrative example for a product-view API:
- Availability SLI: proportion of valid requests answered according to success criteria.
- Latency SLI: proportion of valid requests completed within 300 ms, measured at the gateway.
- SLO: 99.9% of requests meet the availability criteria over 30 days.
- Separate SLOs can exist for latency, without conflating them with availability.

With 1,000,000 valid requests in a period and a 99.9% success target, the request-count error budget is **1,000 requests**. This is illustrative based on request counting; actual error budgets depend on SLI definitions, request types, and exclusion policies.

Alerts should be based on:
- Error budget burn rate across multiple windows.
- p95/p99 breaching SLO thresholds with sufficient sample count.
- Successful throughput dropping while arrival rate stays steady.
- Queue/lag growing alongside work age approaching deadlines.
- Pool pending, CPU throttling, memory/OOMs, or restarts impacting users.

Do not page on-call solely because CPU hit 80% for 30 seconds if the service remains healthy and the workload is designed for high CPU utilization. Use capacity-forecast alerts or tickets for long-term trends; reserve paging for user-impacting signals requiring immediate response.

## 18. Common Measurement Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Looking only at average latency | Hides tail latency | Inspect p50/p95/p99 and counts |
| Summing or averaging p99s | Percentiles are not additive | Merge histograms then compute quantiles |
| Counting only HTTP 2xx | Misses errors, timeouts, incomplete tasks | Count arrivals, completions, failures, retries |
| Using RPM while reading as RPS | Off by 60x | Label units on every panel |
| Counting messages received as succeeded | Retries/duplicates inflate effectiveness | Define successful processing separately |
| Using CPU % without clear denominator | Confuses node, request, and container limit | Record CPU cores/quota and throttling |
| Monitoring only heap | Misses direct memory and native allocations | Measure container memory and JVM memory |
| Computing p99 from too few samples | Highly noisy values | Display sample count and window |
| Using full URLs/user IDs as labels | Cardinality explosion | Use route templates and bounded labels |
| Excluding timed-out requests from timers | Failing system shows great latency charts | Instrument all outcomes |
| Load generator fails to reach rate | Misjudges capacity | Measure offered/actual rate and dropped iterations |
| Adding pods when database is saturated | Increases pressure on bottleneck | Measure dependencies and test controlled changes |
| Comparing tests with different workloads | Cannot isolate optimization impact | Fix scenario, data, config, and window |
| Ignoring version/environment labels | Mixes before/after and staging/prod | Tag releases and consistent scopes |

## 19. Step-by-Step Practical Workflow

A team evaluating whether `catalog-service` can meet its growth plan should follow:

**Step 1 — Lock down SLOs and workload.** Determine how many req/s the product must serve at peak, popular routes, payload distributions, and latency/error thresholds.

**Step 2 — Ensure accurate instrumentation.** Enable request counters, duration histograms, outcome labels, traces, CPU/memory, GC, DB pool, queues, and network metrics. Verify actual exports and dashboards by service/environment/version.

**Step 3 — Measure baseline.** Run current load long enough, recording artifact digest, dataset, replica count, and p50/p95/p99, success throughput, error rate, and resource utilization.

**Step 4 — Increase offered load.** Run ramp-up then steady state at each step. Track successful throughput alongside latency, errors, queues, pools, and CPU. Mark where SLO violations start.

**Step 5 — Isolate the bottleneck.** Using traces and resource metrics: CPU-bound, GC/memory, connection pool, query/locks, network, broker lag, or external quota. Avoid concluding from a single chart.

**Step 6 — Test controlled changes.** Options include adding replicas, optimizing queries, adding indexes, tuning threads/pools, caching, reducing fan-out, or moving work async. Change one primary variable at a time to observe its effect.

**Step 7 — Re-compare.** Run the same workload and dataset; evaluate SLO-compliant capacity, cost, stability, errors, and recovery time when load drops.

**Step 8 — Connect to operations.** Turn results into capacity baselines, autoscaling policies, alerts, dashboards, runbooks, and scheduled test plans before major changes.

## 20. Applied Exercise

A system comprises `api-gateway`, `order-service`, `inventory-service`, and `payment-service`. As load increases, users report slow checkout. An illustrative dashboard shows:

| Load Step | Arrival | Success throughput | Checkout p95 | Order CPU | Pending DB acquire | Payment p95 |
| --- | --- | --- | --- | --- | --- | --- |
| A | 80 req/s | 79 req/s | 220 ms | 35% | 0 | 100 ms |
| B | 140 req/s | 137 req/s | 450 ms | 48% | 15 | 110 ms |
| C | 190 req/s | 152 req/s | 2,400 ms | 53% | 90 | 120 ms |

Questions:
1. From the data above, does successful throughput scale proportionally with arrival rate at every step?
2. Why should you not yet conclude `order-service` is CPU-bottlenecked?
3. Which measurements prove or disprove the hypothesis of DB connection pool saturation?
4. If `order-service` processes 100 req/s with an average residence time of 250 ms in steady state, roughly what is the average concurrency within the measured boundary?
5. Write an illustrative PromQL query for p95 latency by route; explain why you do not average per-instance p95s.
6. When scaling from 2 to 4 replicas, which database metrics might degrade even if application CPU drops?
7. Propose a ramp-up load test and the list of evidence to retain for before/after optimization comparison.
8. If checkout API returns 202 after 30 ms while the order-completion event waits 10 minutes, which SLI needs to be added?
9. Choose canary stop conditions when a new release raises p99, yet sample counts for a rare route are still too small.
10. Distinguish event processing time, event age, and consumer lag in a queueing system.

Hint for question 4: by Little's Law, L = 100 × 0.25 = **25 average work items** inside the measured boundary, assuming a stable system and consistent measurements.

A complete practical plan must identify **what users are experiencing**, **which service and dependency cause it**, **which metrics demonstrate capacity limits**, and **whether changes improved outcomes under identical test conditions**.

## 21. Key Takeaways

- **Throughput** measures work completed per unit time; distinguish offered load, completion rate, and successful throughput.
- **Latency** is a distribution of wait times; p95/p99 and counts reveal tail latency better than a single average.
- **Utilization and saturation** are related but distinct; queues, throttling, connection pools, and lag often explain bottlenecks that CPU alone cannot show.
- **Metrics, traces, and logs** complement each other: metrics show trends, traces show critical paths, and logs provide event context.
- **Measure by service, route, environment, version, and time window**; use bounded-cardinality tags.
- **Never sum percentiles**; for classic histograms, aggregate buckets first and then apply `histogram_quantile`.
- **Load tests must measure the load generator too**, using representative workloads and reproducible experimental conditions.
- **Scaling only helps when the actual bottleneck is relieved**; adding pods can overload shared resources.
- **SLOs tie measurements to user experience**, turning data into release, alerting, optimization, or scaling decisions.
