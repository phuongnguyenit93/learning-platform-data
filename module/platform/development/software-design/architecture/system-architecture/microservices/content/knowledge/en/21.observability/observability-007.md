# Controlling Cardinality, Sampling, and Storage Cost

> **Topic:** Software Architecture · Microservices · Observability  
> **Focus:** Designing metrics, logs, and distributed traces that remain informative enough to detect and investigate incidents without overloading the observability platform with exploding time series, event volumes, and storage bills.

## 1. Why Must Observability Data Also Be Designed?

A microservices architecture involves many Pods, services, and inter-service calls. Every request can emit:

- **Metrics** covering traffic, errors, latency, or resource usage.
- One or more **structured logs** across services.
- A **distributed trace** containing spans spanning Gateway, Order, Inventory, Payment, and databases.
- Additional **events** for auditing or analytics.

If you default to storing every metric dimension, every log, and every span indefinitely, observability data can grow faster than business traffic. Common consequences include excessive active series in Prometheus, OTel Collectors exhausting RAM, sluggish dashboards, growing remote-write backlogs, bloated trace storage, or ingest/retention bills blowing past budget.

Conversely, cutting data indiscriminately can blind you to rare errors, prevent tracing a failed transaction, or leave you unable to prove SLA/SLO compliance.

**Principle:** Observability is a data product with its own budget, schemas, lifecycles, and service levels. Actively decide **which granularity must be kept**, **which data can be sampled**, and **which data needs longer retention**.

## 2. Comparing the Three Telemetry Types and How Costs Arise

| Telemetry Type | Primary Unit | Primary Volume Drivers | Major Risk |
|---|---|---|---|
| **Metrics** | Time series = metric name + label set, with samples over time | Active series count, scrape interval, buckets, instance count, churn | Cardinality explosion, RAM/index/query overhead |
| **Logs** | An event with timestamp, severity, message, attributes | Events/sec × average size, stack traces, debug spam | High ingest/storage, expensive indexing and search |
| **Traces** | A trace of spans, each with attributes/events | Requests/sec × spans/request × bytes/span × retention fraction | Excessive span storage, collector/backend cost |
| **Profiles (if used)** | CPU/heap samples, stack profiles | Profiling frequency and profile size | CPU overhead, sensitive source/stack details |

Metrics handle **trends and alerts**, logs capture **event details**, and traces reveal **execution paths and timing**. They complement each other; never stuff per-request details into metric labels to replace logs or traces.

For example, to answer "what percentage of checkouts are failing?", a counter keyed by service/route/status works cleanly. To answer "why did order `ORD-1001` fail?", use `traceId`, correlated logs, and access-controlled business records—never create a metric label **`order_id=ORD-1001`**.

## 3. What Is Cardinality?

**Label cardinality** is the number of distinct values a label takes. **Metric cardinality** is the number of distinct label combinations actually emitted, each producing an independent time series.

Example:

~~~text
http_requests_total{
  service="order",
  route="/orders/{id}",
  method="GET",
  status_class="2xx",
  environment="prod"
}
~~~

If those labels take 10 services, 20 routes, 4 methods, 5 status classes, and 3 environments, the **theoretical upper bound** is:

~~~text
10 × 20 × 4 × 5 × 3 = 12,000 series
~~~

Actual counts may be lower because not every combination occurs, yet every new label multiplies the total. Adding **`instance`** with 30 values pushes the theoretical ceiling to 360,000 series. Adding **`user_id`** across 200,000 users creates massive explosion risk.

**Cardinality is not request count.** A million requests hitting the same label tuple still increment a counter inside one series. Conversely, a single new request carrying a fresh **`request_id`** creates a brand-new series if `request_id` is used as a label.

### Cardinality and Churn Are Twin Risks

- **Active series:** series currently receiving samples; drives memory, samples/s, evaluation cost, and query latency.
- **Series churn:** label combinations created and abandoned rapidly, such as Pod names, container IDs, or ephemeral task IDs; increases series creation/deletion and index/WAL metadata overhead even when point-in-time active series appear moderate.
- **Historical cardinality:** total distinct series existing across a query or retention window; drives index size and long-range query cost.

Thus a dashboard tracking only active series can miss a service churning through millions of short-lived series per day.

## 4. Common Explosion-Prone Labels

| Label | Suitable as a Metric Label? | Reason |
|---|---|---|
| **`service`**, **`environment`**, **`region`** | Usually yes | Controlled, bounded set of values |
| **`http.method`** | Yes, when normalized | Finite set of methods |
| **Route template**: `/orders/{id}` | Yes, when route list is managed | Does not grow with each order |
| **Status class**: `2xx`/`4xx`/`5xx` | Yes | Small fixed value set |
| **`operation`**: `checkout`/`create_order` | Yes, with clear taxonomy | Bounded business operations |
| **`tenant_tier`**: `free`/`pro`/`enterprise` | Yes if small set | Cohort analysis without one series per tenant |
| **`tenant_id`** | Usually avoid | Can number in thousands or grow unboundedly |
| **`user_id`**, **`order_id`**, **`session_id`**, **`trace_id`** | **No** | Nearly every user or request produces a new value |
| **Full URL/path**: `/orders/12345` | **No** | IDs in paths turn every entity into a separate series |
| **Exception message**, **SQL text** | **No** | Dynamic strings that may contain sensitive data |
| **`ip_address`**, **`email`**, **JWT/token** | **No** | High cardinality plus privacy and security risks |
| **Pod name** | Only when truly needed | High Pod counts and churn; keep mostly in infra metrics |

Even a "seemingly small" label becomes dangerous when populated from untrusted input. For example, if clients send **`X-Feature-Name`** and a service copies it verbatim into a metric label, one client can create unbounded series.

**Strategy:** Permit values only from a known set, map unknown values to **`unknown`/`other`**, or drop the dimension from metrics and query details in logs/traces instead.

## 5. Route Templates Instead of Raw Paths

**Avoid:**

~~~text
http_server_requests_total{uri="/orders/100001",status="200"} 1
http_server_requests_total{uri="/orders/100002",status="200"} 1
http_server_requests_total{uri="/orders/100003",status="200"} 1
~~~

Three orders already produced three distinct series. With millions of orders, series count scales with business IDs.

**Prefer:**

~~~text
http_server_requests_total{route="/orders/{id}",method="GET",status_class="2xx"} 3
~~~

Here **`route`** is the router/framework pattern rather than the concrete URL path. When no route matches, assign **`unmatched`** or a fixed fallback group instead of falling back to the raw path.

Order IDs needed for lookups belong in access-controlled access logs or trace attributes—not metric labels. Equally, never embed IDs in metric names such as **`http_orders_100001_requests_total`**.

## 6. Setting a Cardinality Budget Before Instrumenting

Do not wait for the TSDB to tip over before deleting metrics. For each metric family, estimate:

~~~text
Estimated series ≤ ∏ distinct values for each label
                  × number of buckets or sub-series if histogram
                  × number of publishers (instances/targets if applicable)
~~~

This is an **upper bound**, not a guaranteed exact count, since correlated labels yield fewer realized combinations. Yet it catches unreasonable dimensions before shipping.

Example for a classic latency histogram:

~~~text
service:       8 values
route:        12 values
method:        4 values
status_class:  5 values
instance:     10 values
le buckets:   12 boundaries including +Inf
~~~

Upper bound for bucket series alone:

~~~text
8 × 12 × 4 × 5 × 10 × 12 = 230,400 bucket series
~~~

Classic histograms also emit **`_sum`** and **`_count`** per label combination, raising total series even higher. Not every route serves every method or status, yet the math shows how rapidly buckets and instances multiply series.

Setting **series budgets** per team/service/metric and **org-level quotas** works better than a single unowned global cap. Budgets can cover:

- Maximum active series per workload.
- Maximum new series creation rate and churn rate.
- Maximum unique values for high-risk labels.
- Samples/second and ingest bytes/second.
- Maximum histogram buckets on critical metric groups.
- Cost attribution by environment, tenant, team, or product.

### Short Metric Design Review

Before adding a label, answer: **Do we need to group or alert by this dimension? What is its maximum value count? Who controls its values? Does it grow with requests, users, or orders? Is there a lower-cardinality variant?**

If you cannot answer clearly, keep the label out of metrics until evidence proves it is needed.

## 7. Microservices Metrics: Fewer Dimensions, Still Sufficient for SLOs

Start from essential signal groups:

**RED** for request-serving services:

- **Rate:** total requests or requests/second.
- **Errors:** failure count/ratio by meaningful category.
- **Duration:** latency distribution, including p50/p95/p99 where histograms have sufficient data.

**USE** for resources:

- **Utilization:** CPU, memory, connection pool utilization.
- **Saturation:** thread pool/queue backlogs, pending requests, DB pool waits.
- **Errors:** socket errors, timeouts, abnormal allocation/GC, dropped messages.

Commonly useful labels: **`service`**, **`deployment_environment`**, **`region`**, **`route_template`**, **`method`**, **`status_class`**. Avoid "all dimensions everywhere": JVM GC metrics do not need an HTTP route label.

One metric should measure **one concept**. Attaching 20 labels "just in case we filter later" increases cost across every series even when nobody uses them for decisions.

## 8. Histograms: The Cost of Buckets vs. Accuracy

Histograms enable quantile estimation and multi-instance aggregation. However, a **classic histogram** creates one time series per bucket boundary (**`le`**) plus **`_count`** and **`_sum`** series.

Illustrative example:

~~~text
checkout_duration_seconds_bucket{service="order",le="0.1"} 120
checkout_duration_seconds_bucket{service="order",le="0.3"} 310
checkout_duration_seconds_bucket{service="order",le="1.0"} 490
checkout_duration_seconds_bucket{service="order",le="+Inf"} 500
checkout_duration_seconds_sum{service="order"} 97.4
checkout_duration_seconds_count{service="order"} 500
~~~

Increasing bucket boundaries from 8 to 30 while keeping labels fixed scales bucket series nearly linearly. Place buckets **around SLO thresholds** and key latency ranges rather than spacing them densely everywhere. Some backends support **native histograms** or other distribution formats that optimize series/storage in specific scenarios; verify exporter, backend, and query compatibility before switching.

**Never record latency per `user_id` or `order_id`.** To investigate a slow transaction, traces supply detail without exploding metric series.

Illustrative PromQL for a classic histogram (exact names depend on instrumentation):

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Apply **`rate`** to counter buckets before aggregating, and preserve **`le`** when computing classic histogram quantiles. The p95 output is an **estimate from buckets** whose accuracy depends on boundary placement and sample counts. Never compute service p95 by averaging per-instance p95 values.

## 9. Instrumentation Guardrails in Spring Boot

In Spring Boot, Micrometer routes metrics to Actuator, OpenTelemetry, or Prometheus depending on configuration. Populate tags from **normalized** values.

Illustrative example:

~~~java
enum CheckoutOutcome { SUCCESS, VALIDATION_ERROR, PROVIDER_ERROR, TIMEOUT }

void recordCheckout(MeterRegistry registry, CheckoutOutcome result) {
    Counter.builder("checkout_attempts")
        .description("Number of checkout attempts grouped by bounded outcome")
        .tag("outcome", result.name())
        .register(registry)
        .increment();
}
~~~

The **`outcome`** tag has only four values defined in the enum. In Prometheus, naming/export conventions may append **`_total`** to counters depending on exporter rules.

**Avoid:**

~~~java
Counter.builder("checkout_attempts")
    .tag("order_id", command.orderId().toString())
    .tag("customer_email", command.email())
    .register(registry)
    .increment();
~~~

Since both tags change per transaction, the registry creates unbounded meters/series and leaks personal information.

You can use **`MeterFilter.maximumAllowableTags`** (per your Micrometer version) to cap tag values as a **safety net**:

~~~java
registry.config().meterFilter(
    MeterFilter.maximumAllowableTags(
        "http.server.requests",
        "uri",
        100,
        MeterFilter.deny()
    )
);
~~~

This is an **illustrative pattern**—verify meter/tag names against your actual Micrometer version. Guardrails drop meters exceeding the cap, creating partial blind spots; always **normalize routes at the source first**, and track guardrail violations rather than treating filters as root-cause fixes.

## 10. Avoiding Cardinality from Infrastructure Metadata

Kubernetes and service meshes often attach labels such as **`pod`**, **`container_id`**, **`node`**, **`namespace`**, and **`revision`** to metrics. While helpful for infrastructure debugging, they can explode series whenever deployments spin up new Pods.

Recommended boundaries:

- **Application/SLO metrics:** prefer aggregating by **`service`**, **`region`**, **`environment`**, **`route`**. Avoid requiring pod/container IDs on business queries.
- **Pod/node operational metrics:** retain pod/node where needed for capacity and scheduling, with shorter TTLs and curated metrics.
- **Long-term metrics:** use recording rules to generate low-label aggregates; keep long retention only for trend, capacity, and SLO data.
- **Churn metrics:** track new series created over time, fluctuating targets, and scrape/remote-write sample rates.
- **Ephemeral batch jobs:** never attach task UUIDs or job run UUIDs to metrics. Use bounded `job_type`, `queue_name`, or `worker_pool`, leaving individual runs to traces and logs.

When modifying labels via sidecars, discovery, or relabeling, check downstream dashboards and alerts; stripping instance/pod across the entire pipeline can blind Pod-level debugging.

## 11. What Is Sampling and Where Should You Not Sample?

**Sampling** stores or processes only a subset of data under a policy to reduce volume or overhead. Each telemetry type has distinct constraints:

| Signal | Common Strategy | Warning |
|---|---|---|
| **Metrics counters** | Keep full counters; trim labels and aggregate | Randomly dropping samples breaks rates, histograms, and alerts unless designed and scaled carefully |
| **Metric time-series resolution** | Downsample stored data or lower scrape frequency selectively | Reduces resolution and loses brief spikes; does not fix high cardinality |
| **Traces** | Head-based, parent-based, tail-based, adaptive sampling | Low rates miss rare errors or bias latency distributions |
| **Logs** | Severity filtering, rate limiting, keyed probabilistic sampling | Never randomly sample audit/security/business-critical events |
| **Profiles** | Periodic statistical sampling per profiler | Account for overhead and workload accuracy |

A counter metric aggregated by service and route has stable cost and huge SLO value. **Never mechanically apply log/trace sampling to metrics.**

Prefer retention and aggregation adjustments first, then sample where appropriate. Keep complete denominators so error rates remain accurate even when traces keep only a subset.

## 12. Head-Based Sampling for Distributed Traces

**Head sampling** decides whether to keep a trace at request start before the outcome is known:

~~~text
New request → sampler decides sampled=true/false
            → propagated via trace context
            → downstream services honor decision per policy
            → collector/backend receives retained spans
~~~

Pros: reduces overhead early, makes budgets predictable, keeps sampling consistent across services. Cons: cannot foresee which traces will fail or run slowly.

A 10% probabilistic strategy gives each trace roughly a 0.1 chance of being kept per the sampler's algorithm—**not an exact 10% guarantee in every small slice**. With only 5 errors in a day, 10% sampling may capture zero error traces.

In distributed systems, **propagate W3C Trace Context** or compatible headers across HTTP and messaging. Services should not arbitrarily override sampling decisions mid-trace unless the architecture explicitly supports partial traces.

**Parent-based sampling** typically preserves the parent's decision to prevent services from sampling inconsistently. At untrusted external boundaries, apply trust-boundary rules so an Internet client cannot force unbounded trace storage by sending `sampled=true`.

## 13. Tail-Based Sampling to Retain Error and Slow Traces

**Tail sampling** waits until all or most spans of a trace arrive before deciding whether to keep it, using final outcomes such as errors, latency, or controlled attributes.

Example policy:

~~~text
Keep 100% of traces with 5xx or error status
Keep 100% of traces exceeding SLO latency threshold
Keep 100% of key business flows within budget
Keep 5% random sample of fast, successful traces
Cap throughput and enforce over-budget policies
~~~

Benefits: dramatically improves odds of having traces for rare failures while cutting volume from routine successes.

Trade-offs:

- Collectors must buffer spans in memory long enough to decide, raising RAM/CPU usage and export latency.
- If spans from one trace hit different collectors without consistent `traceId` routing, samplers miss full traces.
- Very long traces or late spans may trigger premature decisions before completion.
- Collector overload or restarts can drop buffered traces without proper sizing and recovery.
- A "keep all errors" rule can still overload collectors during major outages producing millions of errors.

**Tail sampling is a conditional trade-off**, not a guarantee of keeping 100% of errors in every failure mode.

## 14. Example OpenTelemetry Sampling Policy

A reference architecture:

~~~text
Service SDKs
  | head sampling + trace-context propagation
  v
Local OTel Collector / Agent
  | batching, resource limits, safe attribute normalization
  v
Trace-aware routing layer
  | group spans by trace ID
  v
Tail-sampling collectors
  | error/latency/business policies + probabilistic baseline
  v
Trace backend
  | retention + access control + storage tiers
~~~

Design steps:

1. Define **sampling order**: aggressive head sampling at the SDK cannot be undone later by a tail sampler.
2. Select traces to retain around **SLOs and incident workflows**, not just a single percentage.
3. Tune **decision wait**, buffered trace limits, and resource caps to match throughput and trace duration.
4. Ensure all spans of a trace route to the same tail-sampling shard when required.
5. Configure **overload fallbacks**: explicit drop policies, alerts, backpressure, or priority preservation for critical flows.
6. Measure traces/spans **received, sampled, exported, and dropped**, especially during major outages.

Processor and policy syntax depends on your OpenTelemetry Collector version and distribution. The steps above describe a **design pattern**, not copy-paste production YAML.

## 15. Sampling Must Align with Statistical Purpose

### 15.1. What Remains Accurate?

When **metrics** still count every request, rates and error ratios from metrics are unaffected by trace sampling. However, using **sampled traces** to compute system-wide error rates introduces sampling bias unless corrected.

Example out of 10,000 requests:

~~~text
9,900 successful requests
100 error requests (true error rate = 1%)

Sampling policy keeps:
  5% successes = 495 traces
  100% errors = 100 traces

Retained traces: 595
Error trace ratio in backend = 100 / 595 ≈ 16.8%
~~~

**16.8% is not the true error rate.** Error-biased tail sampling skews the trace sample. SLO dashboards should rely on full-count metric counters or properly probability-weighted analytics.

### 15.2. Rare Events Can Vanish

If a bug occurs 10 times and random sampling keeps 5%, the expected number of captured error traces is 0.5; the probability of missing all 10 is:

~~~text
P(miss all 10) = (1 - 0.05)^10 ≈ 59.9%
~~~

Prioritize error traces, rare flows, or temporarily boost sampling during incidents within budget limits. **Low-rate head sampling** shows broad traffic patterns yet often lacks evidence for rare failures.

### 15.3. Do Not Confuse Request Count with Span Count

A single trace may contain 50 spans. Keeping 10% of traces does not equal storing 10% of spans or 10% of bytes if longer traces tend to fail and get retained disproportionately. Track **mean/quantile spans per retained trace** and bytes/span for your workload.

## 16. Selective Log Sampling

Logs differ from traces because each log is an individual event carrying severity and business meaning.

Suggested policies:

- **ERROR and critical security events:** prioritize retention per policy, with controlled rate limiting so repeating errors do not saturate the pipeline—never silently drop without counters.
- **WARN:** retain if operationally actionable; aggregate/deduplicate repeated warnings.
- **INFO:** retain major lifecycle events; trim redundant per-request success logs since metrics and traces cover aggregates.
- **DEBUG/TRACE levels:** enable only with time limits for authorized services, instances, or tenants; auto-expire and cap volume.
- **Audit/compliance events:** route through a dedicated pipeline with integrity, retention, and access controls; **never randomly sample** mandatory records.

Example of **rate limiting duplicate logs**:

~~~text
Within 60 seconds, 100,000 identical "provider timeout" errors occur:
  keep initial detailed logs with correlation
  aggregate counts by error category
  retain a few representative samples and record dropped-log counts
  keep metrics counting every single failure
~~~

Avoid blindly "dropping 99.9% of ERROR logs," which can discard new distinct failures. Normalize **`error_class`** and rate-limit per controlled key, preserving initial/distinct events plus counters of suppressed records.

### Structured Logs

Example:

~~~json
{
  "time": "2026-11-12T08:00:00Z",
  "severity": "ERROR",
  "service": "payment",
  "environment": "prod",
  "trace_id": "example-trace-id",
  "span_id": "example-span-id",
  "error_type": "PROVIDER_TIMEOUT",
  "message": "payment provider request timed out"
}
~~~

Trace IDs in logs locate exact requests; **`trace_id` must not become a Prometheus metric label**. Never put bearer tokens, passwords, unnecessary PII, or request/response bodies into logs.

## 17. Log Indexing: Storage and Search Are Separate Costs

Log bills are not just bytes in object storage. Many backends charge separately for:

- **Ingestion and parsing** to extract structured fields.
- **Indexing** (full-text or per-field), scaling with distinct values.
- **Hot storage** for fast interactive search.
- **Queries** scanning huge volumes, especially unscoped queries missing service/time filters.
- **Replicas, backups, network egress**, and data protection.

Fields like **`trace_id`**, **`order_id`**, and **`user_id`** may need to be searchable in logs, yet **field searchability** does not require turning them into metric labels or infinitely indexed labels in every backend. Some systems distinguish indexed labels from payload fields; align policies with your backend's storage model.

Prioritize stable fields in log schemas: **`service`**, **`severity`**, **`environment`**, **`timestamp`**, **`error_type`**, **`trace_id`**. Index frequently queried fields within budget, leaving rare fields in payload or lower-cost storage tiers.

## 18. Retention: What to Keep and for How Long?

Retention policies should reflect actual operational and compliance needs rather than keeping all telemetry in hot storage for 90 days by default.

Illustrative policy (**adjust to your SLOs and regulations**):

| Data Type | Hot Tier | Warm / Aggregate | Long-Term |
|---|---|---|---|
| High-resolution service metrics | 7–15 days | Recording rules / multi-week downsampling | Daily/monthly aggregates for capacity/SLOs |
| Per-Pod infrastructure metrics | 3–7 days | Aggregated by service/node pool | Only essential trend data |
| Sampled success traces | 3–7 days | Shorter retention possible | Usually no long-term per-trace retention |
| Error / high-latency traces | 7–30 days | Per incident needs | Selective retention for major incidents |
| INFO/DEBUG logs | 1–7 days | Depends on investigative value | Usually expired early |
| ERROR logs | 7–30 days | Controlled archival if needed | Per forensic requirements |
| Audit / security records | Per org/legal policy | Access-restricted integrity storage | Often completely separate from general telemetry |

**Retention is not just reducing day counts.** You can:

1. Keep high-resolution metrics short-term.
2. Build aggregates/downsamples by service and region for long-term trends.
3. Move older logs to slower, cheaper tiers when occasional lookup is still needed.
4. Retain key incident traces deliberately rather than keeping all success traces.
5. Delete data on schedule according to lifecycle, privacy, and legal policies.

Consider SLO reporting: if you must prove latency/error rates over 90 days, retain SLO-compatible aggregates—never store only daily average p95s, since averaging quantiles cannot reconstruct accurate long-window quantiles.

## 19. Basic Cost Modeling

Costs typically break down as:

~~~text
Total observability cost
≈ ingest charges
+ hot/warm/cold storage
+ index/cardinality overhead
+ query/compute
+ network/replication
+ operational overhead
~~~

There is no universal "$/GB" across backends. Platforms may bill by **active series**, **samples**, **ingested bytes**, **indexed bytes**, **retention**, span counts, or query usage. Model costs using your actual stack's pricing.

### 19.1. Estimating Metric Samples

~~~text
daily_samples ≈ active_series × (86,400 / scrape_interval_seconds)
~~~

Example: 50,000 active series scraped every 30 seconds:

~~~text
50,000 × (86,400 / 30) = 144,000,000 samples/day
~~~

Multiplying series count by 5 via an unnecessary label multiplies daily samples roughly by 5 (assuming steady scraping). **Increasing scrape interval from 30s to 60s cuts time samples**, yet does not fix RAM/index pressure from high cardinality and loses visibility into brief spikes.

Note: this formula assumes steady scraping and omits series churn, missed scrapes, native histogram encoding, metadata, indexes, WAL, replicas, and backend internals. Never multiply by a guessed bytes/sample constant to forecast bills without empirical measurement.

### 19.2. Estimating Logs

~~~text
daily_log_bytes ≈ events_per_day × average_event_bytes
retained_bytes ≈ daily_log_bytes × retention_days × effective_overhead_factor
~~~

Suppose 20 million log events/day at 1 KB/event average:

~~~text
20,000,000 × 1 KB ≈ 20 GB/day (decimal units)
7 days ≈ 140 GB raw log payload before indexing, replicas, and compression
~~~

If a debug flag adds 5 KB of log payload per request, ingest jumps sharply even when request rates stay flat. Measure the full size distribution rather than relying solely on average message size.

### 19.3. Estimating Traces

~~~text
daily_trace_bytes
≈ requests_per_day × spans_per_request × bytes_per_span × retention_fraction
~~~

Example: 1 million requests/day, 15 spans/request average, 800 bytes/span:

~~~text
100% traces: 1,000,000 × 15 × 800 = 12 GB/day
10% traces: roughly 1.2 GB/day if sampled uniformly with constant size
~~~

Error-biased tail sampling retains longer-than-average traces, so **keeping 10% of traces does not guarantee 10% of bytes**. These figures reflect raw payloads before backend indexing, compression, replication, and network overhead.

### 19.4. Measure Total Cost at Every Stage

A pipeline can drop bytes **before backend ingest** while still burning CPU and network at emitters or collectors. Measure:

- Bytes/events/spans emitted by SDKs/services.
- Bytes/events/spans received by collectors.
- Volume filtered/sampled/dropped and reasons.
- Bytes shipped to backends per team/service.
- Stored bytes, index bytes, retention, and query usage.
- Collector CPU/RAM/network and remote-write backlogs.

**Cutting at the source** and **cutting post-ingest** affect billing differently. Backends may charge before or after pipeline processors depending on contract terms.

## 20. Prioritizing Optimizations by Diagnostic Value

When budgets are exceeded, do not slice every signal blindly by the same percentage. Follow a principled order:

1. **Fix uncontrolled label cardinality:** raw paths, `user_id`, `request_id`, dynamic UUIDs.
2. **Eliminate duplicate instrumentation** across SDKs, agents, and service meshes when all three emit identical signals.
3. **Scope metrics cleanly:** RED by route/service, resource metrics by node/pool—avoid every dimension on every metric.
4. **Tune histograms:** keep buckets near SLO thresholds; evaluate native histograms if supported.
5. **Trim noisy logs:** repetitive chatter, redundant INFO success logs, oversized payloads.
6. **Value-based trace sampling:** retain errors/slow paths plus a bounded baseline of successes.
7. **Tier older data to cheaper storage** and shorten high-resolution retention based on investigative needs.
8. **Enforce quotas by team/service/tenant** so one workload cannot cause shared cost spikes or outages.
9. **Optimize queries and indexes**, avoiding unscoped full-system dashboard scans.
10. **Re-measure** ingestion, active series, churn, coverage, and cost after every change.

Balance **diagnostic power** against **cost**. Never turn off core SLO signals simply because they carry more volume than decorative vanity metrics.

## 21. A Controlled Observability Architecture for Microservices

~~~text
                     +----------------+
                     | API Gateway    |
                     +-------+--------+
                             |
                       trace context
                             |
                  +----------v-----------+
                  | Order / Payment API  |
                  | metrics + logs +     |
                  | instrumented spans   |
                  +----------+-----------+
                             |
                +------------+--------------+
                |                           |
                v                           v
        Metrics pipeline             OTel collector agents
        scrape/receive               batch, redaction, limits
        bounded labels                      |
                |                    trace/log pipelines
                v                           |
        Aggregation/recording         sampling/filtering
        rules / retention                    |
                |                           |
                v                           v
        TSDB + alerts                Trace + log backends
                |                           |
                +-------------+-------------+
                              |
                       Dashboards, SLOs,
                       incident workflow
~~~

**At services:** instrument meaningful signals, enforce safe schemas and tags, propagate trace context, restrict PII.

**At collectors/ingestion:** enforce memory limits, batching, filtering, sampling, routing, drop alerts, and team/tenant quotas. Collectors must not be the sole store for mandatory audit data.

**At backends:** protect ingestion and queries, maintain tiered retention, index policies, recording rules, and per-owner cost tracking.

**In operations:** use metrics to detect impact and scope, exemplars/`traceId` or logs to drill down, and retain enough evidence for post-incident reviews.

## 22. Correlation and Exemplars: Drilling Down Without Adding Cardinality

Instead of putting request IDs in metric labels, use **correlation** across the three telemetry types:

1. Dashboards plot error rate by service and route using low-cardinality labels.
2. Where supported, **exemplars** attach a representative `trace_id` to metric/histogram observations without adding a time-series label per request.
3. Pivot from an exemplar or `trace_id`-tagged log directly to the distributed trace.
4. Trace spans provide curated attributes for request, dependency, version, and error details.

Example:

~~~text
metric:   request_latency_seconds_bucket{service="payment",route="/charge",le="1.0"}
exemplar: trace_id=abc123...  (controlled representative)
trace:    Gateway -> Order -> Payment -> Provider
log:      error_type=PROVIDER_TIMEOUT, trace_id=abc123...
~~~

Not every request produces an exemplar or retained trace; if sampling dropped the trace, an exemplar link may point to an absent trace. Align exemplar sampling and trace sampling policies.

**`trace_id` is a search/correlation key, not an SLO grouping dimension.** In systems handling sensitive data, links must still respect log/trace access controls.

## 23. Recording Rules, Downsampling, and SLO Reporting

**Recording rules** precompute aggregate time series from higher-dimensional raw metrics. Illustrative PromQL:

~~~promql
sum by (service, route, status_class) (
  rate(http_server_requests_total[5m])
)
~~~

To reduce cardinality on long-term dashboards, aggregate away **`instance`** or **`pod`**, keeping only **`service`**, **`region`**, and **`route`**. Keep these distinctions clear:

- A **recording rule** creates new aggregate series; it does not automatically delete raw series. Storing both long-term increases cost.
- **Downsampling** lowers sample resolution; brief spikes disappear.
- **Histogram aggregation** must preserve buckets or sufficient distribution summaries. Never average per-Pod p95 values to derive service p95.
- **SLO error rates** must use full counters with explicit failed numerators and eligible denominators.
- With long-term storage, set separate retention policies for raw vs. aggregated data so discrepancy root-cause checks remain possible.

Alerts must remain actionable. Including **`user_id`** in alert rules spawns separate alerts per user for the same outage; alert by service/route/region and investigate via traces/logs.

## 24. Multi-Tenant Quotas and Cost Accountability

In multi-team organizations sharing an observability backend, a single service emitting unbounded `request_id` labels can degrade dashboards and alerts for everyone.

Enforce limits:

- **Per-tenant/per-team active series caps**, ingestion rates, and series churn thresholds.
- **Logs/traces bytes ingested per minute**, allowing controlled incident bursts without unlimited growth.
- **Max attributes/labels per event**, max payload size, and truncation limits on huge stack traces/messages.
- **Query timeouts, concurrency limits, and budgets** so runaway dashboards never starve alert evaluations.
- **Tiered retention by severity**, clear ownership, and per-service showback/chargeback.
- **Circuit breakers or backpressure policies** when collectors or backends saturate.

When quotas trip, emit **dropped-data counters and owner alerts**. Silent drops create dashboards that look "healthy" solely because telemetry is being discarded.

Maintain separate policies for **mandatory audit/security records**. Never use probabilistic sampling to bypass storage budgets or violate compliance retention rules.

## 25. Monitoring the Observability Pipeline Itself

The telemetry pipeline is itself a distributed system requiring its own health indicators:

| Component | Signals to Monitor |
|---|---|
| **Application SDK** | Export errors, dropped spans/logs, exporter queue size |
| **Collector** | Received/accepted/refused/dropped items, CPU/RAM, queue utilization, send failures |
| **Scraper/TSDB** | Scrape duration/failures, active series, samples ingested, WAL/compaction, query latency |
| **Remote write** | Backlog, retries, failed samples, egress |
| **Log backend** | Ingested bytes, index growth, query latency, retention processing |
| **Trace backend** | Spans/traces ingested, tail-sampling decisions, storage usage, trace lookup success |
| **Cost** | Cost/service/day, cost per million requests, budget variance |

For example, when an exporter queue fills up during a network outage, **fresh metrics may go incomplete** while real production errors continue. Dashboards should surface **telemetry coverage/quality** indicators; never conclude "0 errors" if targets are failing scrapes.

Configure alerts for **loss of observability**: missing scrape targets, stale data, rising trace drops, or nearly full collector queues. Keep these alerts independent of any single backend whose outage could silence the alert itself.

## 26. Illustrative Incident Scenario: Label Explosion in Order API

A code change adds order ID to a metric:

~~~text
order_processing_duration_seconds{
  service="order",
  order_id="ORD-1001",
  status="success"
}
~~~

As traffic grows, every order creates a new series. TSDB memory, ingestion, and index size surge, and application pods accumulate thousands of meters. Dashboards and alerts slow to a crawl while **actual business error metrics have not risen**.

**Incident response steps:**

1. Identify the exploding metric family and label via TSDB stats or scoped queries by metric/service.
2. Locate the offending instrumentation change and stop emitting new series at the source.
3. Replace **`order_id`** with bounded dimensions such as **`operation=checkout`** and **`result=success/failure`**.
4. Keep `order_id` safely in access-controlled logs/traces linked via `traceId`.
5. Apply emergency relabeling/filtering before ingestion if immediate containment is needed, noting dashboard impact for dropped metrics.
6. Monitor active series/churn and ingestion stabilization; historical series clear only as retention expires them from indexes.
7. Add CI guardrails and cardinality budgets to prevent recurrence.

**Warning:** Scaling TSDB CPU/RAM without fixing per-request labels keeps costs scaling linearly with order volume and risks another observability outage.

## 27. Incident Scenario: Trace Sampling Drops Rare Errors

Payment Service hits an error on 0.01% of requests. The system uses 1% head sampling. During investigation, metric dashboards show the errors, yet the trace backend holds zero matching error traces.

Analysis:

- Metric counters still capture all errors accurately when instrumented properly.
- 1% head sampling gives each failing trace only a tiny chance of retention.
- At request start, the head sampler cannot know an error will occur later.
- Tail sampling retaining error/slow traces helps, provided collector capacity and trace-aware routing are sized properly.
- Error logs carrying `traceId` do not guarantee the trace was retained; keep a fallback investigation plan using structured logs and audit trails.

Remediation options include raising sampling on critical payment flows, deploying tail sampling with resource guardrails, preserving structured error events, and tracking **the percentage of error traces retained**. Never compute error rates from error-biased sampled traces.

## 28. Testing and Auditing Telemetry Budgets

| Test Scenario | Expected Outcome |
|---|---|
| Send 100,000 distinct order IDs | Application metric time-series count does not grow with `order_id` |
| Request `/orders/{id}` with thousands of URLs | All aggregate under the route template |
| Send arbitrary header with random strings | Header values never appear as metric labels |
| Scale from 5 to 50 Pods | Cost scales cleanly across bounded targets with no runaway labels |
| 1,000 Pods rotate names during rollout | Churn stays monitored and per-Pod retention remains bounded |
| Enable 20 histogram buckets across 100 routes | Realized cardinality matches budget estimates closely |
| SDK 10% head sampling | Distribution and cross-service trace continuity verify cleanly |
| Tail sampler keeps error traces | Error coverage rises while collectors stay within memory caps |
| Tail sampler misses partial spans | Incomplete-trace signals fire rather than silently treating traces as whole |
| Enable incident debug logging | Time-boxed, rate-limited, and ingest bytes tracked |
| Service emits 5 KB body per request | Redaction/size guards block leaks and cost spikes |
| Log/trace backend hits quota | Dropped records are counted and alerted |
| Metrics backend misses scrapes | Dashboards indicate missing data rather than displaying false zeros |
| High-resolution retention expires | Long-term aggregates continue serving designed reports |
| Multi-tenant workload spikes 10× | Quotas, budgets, and showback isolate the impact |
| Audit event occurs | Probabilistic sampling never drops mandatory compliance records |

Test under **normal load**, **traffic bursts**, **mass failures**, **rollouts**, **collector restarts**, and **backend outages**. Measuring usage only on a quiet day hides whether observability survives real incidents.

## 29. Production Design Checklist

1. **Does every metric have a clear purpose?** Does it power an alert, SLO, capacity check, or investigation?
2. **Are all label values bounded?** Are `user_id`, `order_id`, raw URLs, `trace_id`, and arbitrary inputs excluded?
3. **Was a series budget calculated?** Did it account for method/status/instance and histogram buckets?
4. **Is series churn monitored?** Especially around Pods, jobs, and task IDs?
5. **Are SLO metrics counted completely?** Avoid inferring error rates from biased trace samples.
6. **Do traces use head or tail sampling?** Are error/slow retention and outage collector protection defined?
7. **Is trace context propagated properly?** Are untrusted external sampling headers governed by policy?
8. **Do logs enforce severity tiers?** Are rate limiting, redaction, and audit separation in place?
9. **Are payloads, attributes, and indexes controlled?** No default body or PII capture.
10. **Is hot/warm/cold retention defined?** Does it match SLOs and investigative needs?
11. **Is there a measured cost model?** Samples, active series, ingest bytes, stored bytes, queries, replicas?
12. **Are per-owner/team/tenant quotas enforced?** Do violations trigger clear notifications?
13. **Is the observability pipeline itself monitored?** Do you know how much telemetry is dropped or sampled?
14. **Is there an incident process for temporary sampling boosts?** With TTLs, approvals, and auditing?
15. **Have cardinality explosions and collector/backend overloads been tested?** Can bad instrumentation be rolled back quickly?

## 30. Conclusion

**Cardinality, sampling, and retention are three distinct control levers:**

- **Cardinality control** keeps series counts manageable through bounded labels, normalized routes, and churn limits.
- **Sampling** trims trace/log volume selectively while accounting for statistical bias, rare-event loss, and collector limits.
- **Retention, aggregation, and storage tiers** govern what remains queryable over weeks/months and control storage and query costs.

Good observability does not require collecting everything. It preserves **enough evidence to detect incidents, measure scope, isolate causes, and evaluate SLOs**, while enforcing clear limits so observability never becomes a source of outages or runaway bills.

**Self-check questions:** *If users and orders grow 100× while services and routes stay constant, will your metrics cost grow nearly 100×? If a rare failure occurs, will your sampling policy capture the needed evidence? If collectors overload, who is alerted that telemetry is being dropped?*

Answering those three questions with deliberate design, configuration, and real measurements is the foundation of sustainable observability in microservices.
