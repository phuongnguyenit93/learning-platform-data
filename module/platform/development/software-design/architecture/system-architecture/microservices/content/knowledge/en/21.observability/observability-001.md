# Distinguishing Logs, Metrics, and Distributed Traces in Microservices

In microservices, a simple operation such as "placing an order" may traverse the API Gateway, Order Service, Inventory Service, Payment Service, a message broker, and Notification Service. When users report slow or failed requests, operations teams must answer several questions: how severely is the system affected, which step is slow, and what happened during a specific request?

The three core types of observability data are **logs**, **metrics**, and **distributed traces**. They complement one another:

- **Metrics:** trends and magnitude — how many requests are arriving, when errors started rising, how p95 latency is changing, and which service is nearing resource exhaustion.
- **Traces:** journey and relationships — which services/spans a request passed through, how much time was spent in each step, and which dependency became the bottleneck.
- **Logs:** event details — what state, decision, exception, or business event a service recorded at a specific point in time.

No single telemetry type completely replaces the other two. Effective system observability allows starting from a high-level signal, narrowing down to anomalous requests, and finding enough detail to resolve incidents.

## 1. What Is Observability and How Does It Differ from Monitoring?

**Monitoring** typically answers predefined questions: is CPU above threshold, is the API still running, is the error rate increasing? **Observability** focuses on the ability to infer a system's internal state from the signals it emits, even when questions arise in unforeseen situations.

For example:

- Monitoring triggers an alert: the order placement error rate increased over 5 minutes.
- Metrics show that errors are concentrated on the order creation endpoint in a specific deployment region.
- Traces show that most failing requests are slow at the Inventory Service call.
- Logs with the corresponding trace ID record a database wait timeout or an inventory reservation rejected by business rules.

Observability is not about "collecting as much data as possible." Signals must be built with appropriate **semantics, scope, correlation, reliability, and retention** so that investigations are repeatable.

An important technical requirement: standardize service identity, environment, deployment version, operation names, and rules for attaching trace ID, span ID, or correlation ID. Without shared context, the three data stores easily become three disconnected systems.

## 2. At a Glance: How Logs, Metrics, and Traces Differ

| Perspective | Logs | Metrics | Distributed Traces |
| --- | --- | --- | --- |
| Basic unit | A single event record | A numeric value with a timestamp and label set | A trace consisting of spans related to one execution flow |
| Strongest question | What happened right here? | How much, how often, and how is the condition changing? | Where did this request go, and which step took time? |
| Example | "Failed to reserve stock because inventory is exhausted" | Error rate, requests/s, CPU, p95 latency | Gateway → Order → Inventory → DB |
| Context | Message, severity, fields, error code, trace ID | Metric name, unit, labels, value | Trace ID, span ID, parent/link, duration, attributes, events |
| Best-fit analysis | Finding specific events and causes | Dashboards, SLI/SLO, trends, and alerts | Path analysis, critical path, dependencies, waterfall |
| Common cost/risk | High volume, sensitive data in messages | Label cardinality explosion | High span volume, sampling misses requests |
| Limitations | Hard to infer the big picture if logs are missing or unstandardized | Cannot see full per-request details | Not every span is stored; lacks business semantics if instrumentation is poor |

A practical rule of thumb: **metrics tell you there is a problem and how big the impact is; traces help isolate the path; logs describe specific events to explain and resolve it**. In practice, you can start from logs or traces depending on the initial signal—no rigid sequence is mandatory.

## 3. Logs: Records of Events and Decisions

A log is an event recorded by an application or infrastructure component at a point in time. Logs are useful when the information to preserve cannot be fully represented by a single number.

Example in Order Service:

~~~json
{
  "timestamp": "2026-11-12T02:10:15.421Z",
  "level": "WARN",
  "service": "order-service",
  "environment": "production",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "event": "inventory_reservation_failed",
  "order_ref": "safe-non-sensitive-reference",
  "dependency": "inventory-service",
  "error_code": "RESERVATION_TIMEOUT",
  "elapsed_ms": 210,
  "message": "Inventory reservation did not complete within deadline"
}
~~~

This is **structured logging**: a record with stable, machine-parseable fields. It is more useful than concatenating all data into an arbitrary text string because you can filter by `service`, `error_code`, `trace_id`, and time range.

Commonly useful fields:

- Consistent timestamp (prefer UTC with appropriate precision); environment, service name, instance/host when needed.
- Severity: TRACE/DEBUG/INFO/WARN/ERROR according to team conventions.
- **Stable** event name or error code, independent of message wording.
- Trace ID, span ID; request/correlation ID if the architecture has its own identifiers.
- Dependency name, operation, outcome, elapsed time, and retry count when genuinely relevant.
- Release version, deployment region, and access-controlled tenant identifier if needed for investigation.

### 3.1. When Should You Log?

Log at boundaries with investigative value: receipt/completion of important operations, unusual business decisions, state transitions, retries executed, timeouts, exceptions, fallbacks, transactions with uncertain outcomes, and access denials requiring audit. You can log INFO for notable milestones, WARN for recoverable issues, and ERROR for failures affecting outcomes or requiring action.

Avoid logging an INFO line on every loop iteration, every getter access, or every high-frequency internal operation; doing so increases cost, obscures useful signals, and degrades performance.

**Distinguish application logs from audit logs.** Application logs serve operations and often vary in detail by configuration. Audit logs serve traceability of who did what, when, to which object, and with what outcome; they typically require integrity protection, access policies, and separate retention periods. Do not assume application logs can replace an audit trail.

### 3.2. Structured Logging and Avoiding Sensitive Data

Do not log passwords, access tokens, `Authorization` headers, session cookies, private keys, card numbers, unnecessary personally identifiable information, sensitive request/response bodies, or SQL containing secrets. HTTP errors sometimes accidentally log URL query strings or payloads; apply masking/redaction policies right at the log-generation point and in the collection pipeline.

Logs may contain user-supplied data. When rendering in a search UI, safely handle newlines, control characters, log forging, or misleading content. A trace ID is a correlation identifier, **not proof that the caller is authorized**.

### 3.3. Why Relying Only on Logs Is Usually Not Enough

- You may have to query millions of records just to spot a small shift in error rate.
- A cross-service request creates logs in many places; missing trace IDs or time sync makes manual stitching difficult.
- Logs can be lost when an application crashes, buffers are not flushed, pipelines back up, or systems shed load.
- You cannot easily compute accurate latency percentiles if logs are unstructured or incomplete.
- Free-form log messages change during refactoring, breaking dashboards and query rules built on wording.

Therefore, logs are best suited for capturing **meaningful events**, while metrics and traces provide the other perspectives.

## 4. Metrics: Measuring Health and Change Over Time

A metric is a numeric value measured by a system at points in time or over time intervals. Metrics can be collected from applications, runtimes, databases, queues, the OS, and infrastructure.

Examples:

~~~text
http_requests_total{service="order",route="/orders",method="POST",status_class="5xx"} 93
http_request_duration_seconds_bucket{service="order",route="/orders",le="0.25"} 18247
jvm_memory_used_bytes{service="order",area="heap"} 378535936
queue_messages_ready{service="notification"} 421
~~~

These names and labels are **illustrative examples only**; each framework/exporter may name them differently. The values above must be interpreted together with metric type, unit, labels, and collection time.

### 4.1. Basic Metric Types

**Counter:** a monotonically increasing cumulative total over the lifetime of a process, such as request count, error count, retry count, or completed jobs. In monitoring systems, you typically view the rate of increase over an interval because counters reset when a process restarts.

**Gauge:** a value that can go up or down, such as active connections, queue depth, memory in use, or active workers.

**Histogram:** counts observations falling into buckets, commonly used for latency or payload size. You can compute the ratio below a threshold and estimate percentiles from compatible histograms.

**Summary or other distribution types:** provide statistics depending on the measurement system. Client-side quantiles cannot always be directly aggregated across instances; understand the capabilities and limitations of the data type before aggregating.

Units must be explicit: seconds versus milliseconds, bytes versus kilobytes, cumulative counter versus rate. Changing units without updating conventions produces misleading charts.

### 4.2. The Four Golden Signals and Two Common Models

For API-serving services, you can start with the **four golden signals**:

1. **Latency:** time taken to serve a request; distinguish successful and failed requests where meaningful.
2. **Traffic:** demand volume such as requests/s, messages/s, or transactions/s.
3. **Errors:** rate of operations failing to meet the service's success contract.
4. **Saturation:** how close a resource or queue is to its limit, such as thread pools, CPU, connection pools, or queue depth.

The **RED** model for services/requests: *Rate, Errors, Duration*. The **USE** model for resources: *Utilization, Saturation, Errors*. These are starting frameworks and do not replace business metrics.

For example, checkout may have a high HTTP 200 rate while payments stuck in `PENDING` are rising: looking only at request rate and HTTP error rate is insufficient; you need business outcome metrics such as `checkout_completed_total`, `payment_pending_total`, and pending task age.

### 4.3. Metric Labels and the Cardinality Trap

A time series is identified by **metric name + label value combination**. If you attach `user_id`, `order_id`, `trace_id`, or URL paths containing specific IDs to a metric, the number of time series can grow with every user or request.

What not to do:

~~~text
request_total{user_id="u-928821",order_id="o-123456789",path="/orders/123456789"} 1
~~~

A better approach:

~~~text
request_total{service="order",route="/orders/{id}",method="GET",status_class="2xx"} 18200
~~~

Labels are generally safer when they have a bounded set of values: `service`, `environment`, `route template`, `method`, `status class`, `dependency`, `outcome`. However, the **product of value counts across all labels** can still be large; evaluate overall cardinality.

Trace IDs or specific business IDs are suitable for finding logs/traces of a single request, but usually unsuitable as metric labels. When measuring per tenant with a very large tenant count, consider controlled groupings or other aggregation techniques.

### 4.4. Reading Metrics Correctly

- A total request counter increases naturally; to evaluate traffic, use `rate` or `delta` with reset handling.
- p95 latency means roughly 95% of observations do not exceed the estimated percentile threshold within the window and dataset under examination; it does not mean "95% of requests are as fast as the average."
- Averages can hide distribution tails; inspect p50, p95, p99, or threshold attainment rate depending on the SLI.
- Do not take a simple average of per-instance p95 values and call it the system-wide p95. When compatible histogram buckets exist, aggregate the buckets first and then compute the percentile.
- A zero error rate across only a few requests carries different confidence and priority than a zero error rate across millions of requests.
- Metrics aggregated across successes can hide a failing segment: group appropriately by route, region, release, and dependency while keeping cardinality under control.

### 4.5. Illustrative PromQL Queries

If an exporter provides counters and histograms named as shown below, you can compute the request rate:

~~~promql
sum by (service, route) (
  rate(http_requests_total[5m])
)
~~~

Compute the server error ratio, assuming the metric uses the `status_class` label as in the example:

~~~promql
sum(rate(http_requests_total{service="order",status_class="5xx"}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{service="order"}[5m])),
  1e-9
)
~~~

Estimate p95 latency by route when histogram buckets are available:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket{service="order"}[5m])
  )
)
~~~

This is a syntax pattern for **traditional Prometheus-style histogram buckets**, not a query that applies verbatim to every histogram type or exporter. Buckets must be compatible and aggregations must preserve the `le` label. Window size, missing-data handling, and error definitions must match actual traffic.

## 5. Distributed Traces: Following the Journey of a Request

A **trace** represents the path of a logical execution flow. A trace typically consists of multiple **spans**. Each span represents an operation with start/end timestamps, duration, attributes, and relationships to other spans.

- **Trace ID:** identifies a trace, linking spans across multiple services.
- **Span ID:** identifies a specific span.
- **Parent span ID:** indicates which span directly invoked or encloses the current span in a parent–child relationship.
- **Span attributes:** structured context such as `service.name`, HTTP method, route template, `db.system`, and messaging operation.
- **Span events/status:** key milestones and outcomes, with errors or exceptions recorded appropriately.

A checkout trace might look like this:

~~~text
Trace: checkout request (total 780 ms)

API Gateway: POST /orders                  [============================] 780 ms
  Order Service: createOrder                  [=========================] 720 ms
    Inventory Client: reserve                 [=========]               240 ms
      Inventory Service: reserve                [=======]               205 ms
        Inventory DB: update                     [=====]                150 ms
    Payment Client: authorize                                [========] 280 ms
      Payment Service: authorize                                [=====] 215 ms
    Order DB: save                                                [===] 90 ms
  Response mapping                                                         20 ms
~~~

These numbers are illustrative only and are not meant to represent exact fidelity of a real waterfall. A real trace may include **parallel** spans, network overhead, uninstrumented work, and wait time between steps.

Traces help investigate questions like "Is this 200 ms on the client or server?", "Did retries cause Payment to be called multiple times?", "Is Inventory DB the bottleneck or queuing before the call?", and "Did a new release increase cross-service call counts?".

### 5.1. How Does Trace Context Travel Across Services?

To link spans across multiple services, components must **propagate context**, not merely create local spans. For HTTP, the W3C Trace Context standard defines the `traceparent` header and optionally `tracestate`. An illustrative `traceparent`:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

An instrumented HTTP client injects trace context into outbound requests; the server extracts the context to create a child span. Within the same process, context must cross thread pools, asynchronous callbacks, or the corresponding execution context.

Do not generate a new trace ID at **every service** and expect tracing to stitch them automatically. If context is not propagated to the next service, the trace breaks into disconnected fragments.

Do not confuse trace context with authentication mechanisms: **`traceparent` is not an authorization token**. At the Internet boundary, enforce trust boundaries, header limits, and policies for accepting/propagating external context; never use a client-supplied trace ID as proof of identity.

### 5.2. Tracing with Message Brokers and Asynchronous Tasks

In microservices, flows are not limited to direct HTTP requests. Order Service may publish `OrderCreated` via Kafka/RabbitMQ, and Notification Service processes it seconds later.

~~~text
HTTP POST /orders
   └── Order Service: persist order
       └── Producer: publish OrderCreated
             ... broker / queue / delay ...
                 Consumer: handle OrderCreated
                   └── Notification: send
~~~

When supported by tooling, the producer puts trace context into **message headers**; the consumer extracts the context and creates an appropriate span. For batches, fan-in/fan-out, or scheduled consumers, **span links** may be more appropriate than forcing an artificial parent; not every async task must fit into a single parent–child tree.

Also observe **queueing delay**, processing time, retry count, DLQ, consumer lag, and ack status. Looking only at HTTP latency misses time spent sitting in queues.

### 5.3. Sampling and What Traces Cannot Assert

Storing every span in a large system can be costly in resources and money. Common strategies include:

- **Head-based sampling:** decides whether to sample near the start of the trace; cost is usually easier to control, but rare error requests can be missed.
- **Tail-based sampling:** inspects the trace outcome/characteristics before deciding to keep it, prioritizing slow or failing traces, at the cost of buffering, processors, and resources.
- **Policy sampling:** retains important traces by error, latency, route, or business criteria while sampling a fraction of normal traffic.

With sampled traces, **do not treat the number of observed traces as the actual request count** unless you understand the sampling policy. Independently measured metrics are the appropriate source for overall rate/error rate. Absence of a trace in storage does not prove a request never occurred.

Tracing depends on instrumentation. A missing span can result from missing instrumentation, lost context, or sampling—not necessarily because the service skipped the operation.

## 6. Three Signals on the Same Incident: Checkout Example

Suppose at 09:00 the system is healthy; at 09:10 a new version of Inventory Service is deployed; at 09:13 users start reporting slow checkouts.

**Metrics detect the issue:**

~~~text
checkout_requests_total rate: nearly unchanged
checkout_errors_total rate: spiked in one region
checkout_duration p95: rose from 320 ms to about 2.1 s
inventory_client_timeout_total: increased
inventory_database_connection_active: near pool limit
~~~

This reveals the **scope and timing** of the incident, though not enough to confirm the root cause.

**Traces isolate the bottleneck:**

~~~text
gateway POST /checkout                2130 ms
  order.validate                       25 ms
  inventory.reserve                  1800 ms
    inventory.db.acquire_connection  1420 ms
    inventory.db.update               280 ms
  order.map_error                      10 ms
~~~

The trace shows most of the time was spent waiting to acquire a connection in Inventory, refuting the guess that "the database query is running slow."

**Logs explain the details:**

~~~json
{
  "level": "WARN",
  "service": "inventory-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "event": "db_pool_acquire_timeout",
  "pool": "inventory-writer",
  "wait_ms": 1400,
  "error_code": "DB_POOL_EXHAUSTED"
}
~~~

Connecting all three data types gives the investigation team evidence to inspect connection pool changes, long-running transactions, and concurrent query volume introduced by the recent deployment. Relying on a single "timeout" log alone could easily lead to the wrong conclusion that the network failed or the Inventory server died.

## 7. Designing Correlation Across Logs, Metrics, and Traces

The goal is to go from a dashboard to a specific trace, and then to the logs of the relevant spans without guessing by timestamp.

### 7.1. Shared Identity and Metadata

Fields commonly carried across the pipeline:

| Field | Purpose | Notes |
| --- | --- | --- |
| service.name | Identifies the telemetry-emitting service | Standardize naming across logs, metrics, and traces |
| deployment.environment | Separates production/staging | Never mix SLO results across environments |
| service.version / release | Correlates with deployments | Enables before/after rollout comparison |
| trace_id | Links logs to the request trace | Avoid using as a metric label |
| span_id | Links logs to an operation within a trace | Not a security identifier |
| route template | Aggregates metrics by capability | Use `/orders/{id}`, avoid URLs with real IDs |
| dependency / outcome | Identifies which boundary failed | Standardize error codes, statuses, and fallbacks |

Resource attributes and semantic conventions in the telemetry ecosystem help keep field names consistent; tools and versions vary, so establish concrete export conventions within your project.

### 7.2. Correlation ID vs. Trace ID

A **Correlation ID / request ID** can be application-defined to track a business request or cross-system interaction. A **Trace ID** belongs to distributed tracing. They sometimes overlap in synchronous HTTP, but should not be assumed identical by default.

For example, an order may span multiple requests, retries, or async traces. A business order ID links business operations under security policies; a trace ID links spans within an execution flow; a correlation ID may represent a broader workflow. If a business identifier is sensitive, consider masking, query permissions, and retention.

### 7.3. Clocks and Time

Machines must synchronize time adequately using a reliable time service. Skewed log timestamps can make events appear out of order; span durations should generally be measured using a clock appropriate for elapsed intervals within a process. Only conclude cross-service ordering after accounting for clock skew and async processing behavior.

### 7.4. Consistency in Context Propagation

Common places where trace context gets lost:

- Custom executors/thread pools that do not propagate execution context.
- `CompletableFuture`, callbacks, scheduled tasks, or reactive pipelines lacking proper instrumentation.
- Heterogeneous HTTP clients not covered by auto-instrumentation.
- Message producers/consumers ignoring headers.
- Proxies/gateways stripping or altering context headers.
- Retries or fallbacks creating operations outside the original span without linking.

Do not force all state into a shared `ThreadLocal`; in asynchronous/reactive execution, context must be propagated using the framework's proper mechanism.

## 8. Telemetry Collection Architecture in Microservices

A reference pipeline:

~~~text
                          +--> Metrics backend --> Dashboards / alerts
Application services -----|
  - structured logs       +--> Log backend -----> Search / retention
  - counters/histograms   |
  - instrumented spans    +--> Trace backend ---> Service map / waterfall
           |
   SDK / agents / exporters
           |
      OpenTelemetry Collector
      (receivers, processors, exporters)
           |
  Filtering / batching / sampling /
  resource metadata / redaction
~~~

This diagram shows a logical architecture. In real deployments, logs may flow through stdout/a separate agent, metrics may be scraped by Prometheus, traces may be sent via OTLP, and Collectors may run in multiple instances. You do not need to force every signal through a single transport if reliability, cost, or tooling goals differ.

**OpenTelemetry (OTel)** provides an ecosystem of APIs, SDKs, instrumentation, and collection protocols that reduces lock-in to a specific backend. OTel does not automatically generate business answers: teams still must name operations, choose labels, restrict sensitive data, and define SLIs/SLOs.

### 8.1. Layer Responsibilities

**Application/instrumentation:** defines meaningful events and operations, captures HTTP client/server, DB, and message broker interactions, and emits logs with correlation context.

**Collector/agent:** receives, filters, batches, enriches metadata, routes, and exports data; requires proper memory limits, queues, retries, and sampling configuration.

**Backend:** handles storage, indexing, querying, retention, access control, and dashboards.

**Alerting/on-call:** turns signals into actionable alerts with clear ownership and runbooks.

The telemetry pipeline itself is part of the distributed system: it can back up, drop data, retry, or go down. Monitor **the pipeline itself**, such as queue depth, drop rate, export failures, and ingestion lag.

### 8.2. Collecting Without Impacting the Business Path

Instrumentation must bound its overhead. Avoid sending logs or spans synchronously over the network on each request's critical path. Use batching, backpressure, sampling, rate limiting, and sensible drop policies; be clear about trade-offs between telemetry completeness and service stability.

A payment operation must never be treated as successful merely because a trace was emitted; conversely, collector failures must not halt saving valid transactions. Mandatory audit events have separate durability requirements and must be designed independently of "best-effort" application logging.

## 9. Implementation in Java / Spring Boot

In the Spring Boot ecosystem, **Micrometer** is commonly used to emit metrics, while **Micrometer Observation** can create observation points that coordinate metrics and tracing when the corresponding handlers are configured. OpenTelemetry SDK/agent/instrumentation may be used for tracing and export depending on configuration. Exact dependencies and metric names depend on versions and runtimes; verify against the documentation and configuration of the running system.

### 9.1. Example: Business Instrumentation with Observation

Example using a business operation with a stable name and low-cardinality tags:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public final class CheckoutService {
    private final ObservationRegistry observations;
    private final OrderProcessor processor;

    public CheckoutService(
        ObservationRegistry observations,
        OrderProcessor processor
    ) {
        this.observations = observations;
        this.processor = processor;
    }

    public CheckoutResult place(CheckoutCommand command) {
        return Observation
            .createNotStarted("checkout.place", observations)
            .lowCardinalityKeyValue("channel", "web")
            .observe(() -> processor.process(command));
    }
}
~~~

Here, `OrderProcessor` and the business records are illustrative components provided by the application. `Observation` wraps the operation to be tracked. With proper configuration, the operation can contribute metrics and trace data; **do not assume declaring `ObservationRegistry` alone provides a complete pipeline/exporter**.

Avoid passing customer ID, order ID, email, or token as low-cardinality keys. If you need to locate a specific order, use access-controlled logs/traces or permitted correlation IDs.

### 9.2. Example: Dedicated Metric for Business Outcomes

Suppose you want to count checkouts by outcome with a fixed label set:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public final class CheckoutMetrics {
    private final Counter completed;
    private final Counter rejected;
    private final Counter pending;

    public CheckoutMetrics(MeterRegistry registry) {
        completed = Counter.builder("checkout_result_total")
            .tag("outcome", "completed")
            .register(registry);
        rejected = Counter.builder("checkout_result_total")
            .tag("outcome", "rejected")
            .register(registry);
        pending = Counter.builder("checkout_result_total")
            .tag("outcome", "pending")
            .register(registry);
    }

    public void record(String outcome) {
        switch (outcome) {
            case "completed" -> completed.increment();
            case "rejected" -> rejected.increment();
            case "pending" -> pending.increment();
            default -> throw new IllegalArgumentException("Unknown outcome");
        }
    }
}
~~~

This metric captures **business outcomes**, not a replacement for HTTP status code counts. An HTTP `202` response may carry a `PENDING` checkout; the application must measure and explain that state separately.

### 9.3. Logs with Trace Context

Many tracing solutions inject trace ID / span ID into MDC or logger context. When configured, structured logs automatically include fields for lookup. If you add MDC manually in a synchronous block, always clean up prior state:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

final class PaymentAttemptLogger {
    private static final Logger LOG =
        LoggerFactory.getLogger(PaymentAttemptLogger.class);

    void logTimeout(String safeCorrelationId, long elapsedMs) {
        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("correlation_id", safeCorrelationId)) {
            LOG.warn(
                "event=payment_timeout elapsed_ms={}",
                elapsedMs
            );
        }
    }
}
~~~

This example only illustrates MDC scoping and an operational event; it **does not create a distributed trace by itself**. With thread pools or reactive execution, `ThreadLocal`-based MDC may not cross callbacks automatically; integrate using the framework's context propagation mechanism. Never put payment payloads or credentials into MDC or log messages.

### 9.4. Automatic vs. Manual Instrumentation

Auto-instrumentation typically covers HTTP servers/clients, JDBC, some messaging frameworks, and runtime internals, with detail depending on the tool. Manual instrumentation adds operation names, business events, and boundaries that automatic tools do not understand.

Do not create a span for every line of code. Spans should represent operations meaningful enough to reveal bottlenecks or dependencies: calling a service, handling a command, significant DB access, publishing/consuming a message, or executing a key workflow step.

## 10. From Business Requirements to Dashboards and SLOs

Dashboards are only useful if they answer questions about user experience and operational capacity. An overview page for Order Service might include:

| Dashboard Panel | Signals | Actions Supported |
| --- | --- | --- |
| Request rate | Requests/s by route | Detect load spikes or traffic drops |
| Error rate | Error ratio by SLI, route, region | Assess user impact |
| Latency | p50, p95, p99 or ratio below threshold | Locate performance degradation |
| Saturation | DB connections, thread pools, CPU, queues | Detect resource exhaustion |
| Dependency | Errors/timeouts/latency calling Inventory, Payment | Isolate failing dependencies |
| Business | Rate of completed, pending, failed orders | Measure real outcomes instead of HTTP alone |
| Release | Version and deployment timestamps | Correlate anomalies with rollouts |

### 10.1. SLI, SLO, and Error Budget

An **SLI (Service Level Indicator)** is a quality measurement from the service/user perspective—for example, the percentage of valid checkouts completing within 2 seconds. An **SLO (Service Level Objective)** is the quality target over a window—for example, an internally committed percentage; the **error budget** is the allowable deviation under that target.

Definitions must specify:

- Which events belong in the denominator: all requests, or only valid/eligible requests?
- Does success mean HTTP status, business outcome, or async completion?
- Where does timing start and end?
- Do legitimate business rejections (out of stock, invalid input) count as system errors?
- Do regions, customer tiers, and features share the same SLO?
- How are measurement windows, missing data, sampling, and ingestion lag handled?

For example, an out-of-stock error under normal contract terms may be a valid business outcome rather than a system incident; a Payment Service timeout leaving an indeterminate state can still fail the user even if the API returned `202`. Never define SLOs solely on HTTP codes while ignoring business behavior.

### 10.2. Impact-Based Alerting

Avoid paging on a brief CPU spike when users are unaffected while missing a prolonged checkout failure. Alerts should prioritize **SLO burn rate, error rate, latency, backlog, and business completion rate** with tuned observation windows and thresholds; infrastructure alerts serve as root-cause hints or overload prevention.

A good alert provides service, environment, region, time window, charts, trace/log entry points, and a runbook. Do not force on-call engineers to start investigating from a contextless error string.

## 11. Incident Investigation Workflow Using All Three Signals

Suppose a customer reports "placed an order at 10:30 and the app just kept spinning."

1. **Confirm time and scope.** Inspect traffic, errors, latency, and pending checkout count over the relevant window; check whether many customers are affected or just one case.
2. **Segment.** Check routes, recent deployments, regions, and dependencies to see where the anomaly stands out.
3. **Find traces.** Use the trace ID from response/support context if available, or search for slow/error traces in the window; keep sampling limits in mind.
4. **Read the waterfall.** Separate client, server, DB, messaging, retries, and pool wait times; inspect error spans and attributes.
5. **Open related logs.** Filter by trace ID / span ID / service and time; inspect error codes, retry decisions, queue events, and business outcomes, ensuring proper access controls.
6. **Evaluate hypotheses.** Is a dependency slow, a pool saturated, DB locks held, a retry storm happening, a recent deploy faulty, or a payment result unconfirmed?
7. **Mitigate and re-measure.** After intervening, monitor completion rate, p95/p99, queues, error rate, and fallback volume; confirm recovery.
8. **Capture lessons.** Update dashboards, alerts, instrumentation, and runbooks wherever critical visibility was missing.

Do not conclude "resolved" merely because error logs stopped appearing. The log pipeline may have broken, or the service may have stopped receiving requests. Always cross-check traffic volume and user outcomes.

## 12. Examples of Commonly Confused Scenarios

### Scenario A: Sharp 5xx Spike Across Requests

**Metrics:** HTTP 5xx rate rises in Order Service; traffic has not dropped significantly.  
**Traces:** many traces show errors on the Inventory call.  
**Logs:** DB connection errors or exceptions related to reservation.

Interpretation: metrics confirm severity, traces pinpoint the step, and logs provide the details needed to form hypotheses and fix the bug.

### Scenario B: Latency Rises While HTTP 200 Remains High

**Metrics:** p99 checkout duration rises; connection pool usage is near maximum.  
**Traces:** DB connection acquisition spans dominate duration; the server still returns 200 after waiting.  
**Logs:** there may be no ERRORs; only slow-acquisition warnings if logged.

Interpretation: absence of ERROR logs does not mean the system is healthy. Metrics and traces catch performance degradation before it turns into outright errors.

### Scenario C: Users Do Not Receive Emails

**Metrics:** order success counts are normal, but notification queue lag and dead-letter count are rising.  
**Traces:** if context is propagated, async traces show consumer spans or span links to the producer.  
**Logs:** template rendering failures or categorized errors returned by the email provider.

Interpretation: the order-creation request did not necessarily fail; asynchronous work must be tracked through brokers and consumers.

### Scenario D: A Trace Cannot Be Found Despite a Customer Request ID

**Metrics:** confirm traffic and errors occurred during that period.  
**Traces:** the trace may not have been sampled, context headers may have been lost, or instrumentation may lack coverage.  
**Logs:** if another correlation ID exists, business events can be queried subject to access controls.

Interpretation: a missing trace does not prove the request did not happen; evaluate sampling and telemetry completeness.

### Scenario E: Application Is Broken While Dashboards Stay Green

**Metrics:** only liveness/CPU are measured, ignoring business outcomes and segments.  
**Traces:** may show fallbacks degrading functionality or workflows terminating early.  
**Logs:** record fallback events or rejections by business outcome.

Interpretation: a health endpoint returning 200 does not guarantee users receive full functionality. Add user-facing SLIs and metrics for degraded mode.

## 13. Cost, Retention, and Privacy

Telemetry is valuable, but it can become a cost driver and security risk if collected indiscriminately.

### 13.1. Cost by Signal

- **Logs:** record count, size, indexing, queries, retention; restrict DEBUG on hot paths and large payloads.
- **Metrics:** number of time series (cardinality), scrape interval, computation cost, and retention; high-cardinality labels cause sudden spikes.
- **Traces:** spans per request, attribute/event size, sampling rate, processing memory, and storage/query cost; spans per loop or per line of code are rarely useful.

You can use tiered retention, downsample older data, tune sampling, strip sensitive fields, and drop low-value data. Avoid cutting costs in ways that lose all evidence of rare but severe incidents.

### 13.2. Access Control and Data Boundaries

Logs and traces can contain sensitive assets or identifying information even without logging full request bodies: URLs, DB statements, HTTP attributes, exception text, messaging headers, and span events all require review.

Apply access control by service/team/environment, tenant isolation, masking/redaction, encryption in transit and at rest, access auditing, retention, policy-based deletion, and export restrictions. Do not treat the logging system as an unrestricted store of personal data.

**Trace IDs / correlation IDs are not secrets, yet they can expose relationships between events if left uncontrolled.** Do not put them into high-cardinality metric labels, and do not treat them as authorization to read customer data.

### 13.3. Pipeline Quality

Monitor ingestion rate, export failures, collector memory/queues, event-to-dashboard latency, and dropped telemetry rate. An empty dashboard may mean zero requests, an exporter failure, or a broken query. Build mechanisms to tell these apart.

## 14. Common Pitfalls

**"Logs alone are enough for observability."** Logs lack trend overviews and can be very expensive to analyze at scale. You need metrics for impact and tracing for path-level causality.

**"Metrics alone tell you the root cause."** Rising timeout rates only describe symptoms; traces and logs are still needed to distinguish network, DB pool, retry, code, or dependency issues.

**"Every span must be stored."** Collecting everything can cause excessive cost and overload. Design sampling around investigative needs and risk; keep metrics independent so the denominator is never lost.

**"One trace ID represents an order's entire lifetime."** A workflow can span multiple requests and messages. Use controlled business correlation and span links under an appropriate model rather than forcing an infinitely lived trace.

**"Put `orderId`/`userId` on every metric to make searching easy."** This creates massive cardinality. Use access-controlled traces and logs for per-case lookup.

**"Log the entire body to debug faster."** This can expose personal data, payment details, and credentials. Log only safe metadata, error codes, and the minimum operational context needed.

**"HTTP 200 means success."** HTTP 200/202 can mask users waiting on async work, lost optional features, or downstream failures. Measure business outcomes.

**"No error logs means no errors."** Dropped logs, service crashes, unlogged exceptions, or slow operations that do not throw can still cause incidents.

**"Every slow span is the root cause."** A long span may be the parent of many child spans or include wait time; examine the critical path, concurrency, and dependency data before concluding.

**"Alert on every metric."** Too many alerts cause noise. Choose alerts based on impact, clear actions, and calibrated thresholds.

## 15. Practice Exercise: Multi-Service Order Placement

A system processes requests as follows:

~~~text
Client -> Gateway -> Order -> Inventory -> DB
                    |
                    +--> Payment
                    |
                    +--> Broker -> Notification
~~~

During peak hours, support receives three reports: orders are slow to create, some orders remain stuck in processing, and confirmation emails arrive late.

Design a minimal observability setup:

1. **Metrics:** select metrics and labels for traffic, error rate, p95 latency, dependency timeouts, pending payments, queue lag, and completed orders. Eliminate excessive-cardinality labels.
2. **Traces:** identify key spans across Gateway, Order, Inventory, Payment, DB, and message producer/consumer; specify which boundaries require context propagation.
3. **Logs:** decide which events to log (e.g., `payment state UNKNOWN`, `inventory reserve failure`, `notification retry`), which fields are safe, and how to attach trace/correlation IDs.
4. **Dashboards/alerts:** distinguish user-experience signals from infrastructure signals, and identify which alerts require immediate on-call action.
5. **Investigation:** describe how to pivot from a latency alert to slow traces, find confirming logs, and verify recovery after a fix.
6. **Testing:** simulate slow Inventory, Payment timeout after accepting a command, stopped Notification consumer, and failing telemetry exporter; verify telemetry accurately reflects each condition.

**Suggested implementation direction:**

- Metrics for request rate/errors/latency by route and business state, plus connection pools and queue lag to surface bottlenecks.
- Traces covering HTTP calls, DB queries, and publish/consume operations; pass context in appropriate headers, using span links when a message ties to multiple processing flows.
- Structured logs retaining error code, service, `trace_id`/`span_id`, state, and duration, without tokens, card numbers, or sensitive payloads.
- Dashboards prioritizing order completion rate, payment pending rate, and notification delivery time; alert on real impact and SLOs.
- When the telemetry pipeline fails, provide dedicated exporter/collector signals to distinguish "missing data" from "service has no traffic."

## 16. Onboarding Process for a New Microservice

Before deploying to production, work through these steps sequentially:

1. **Identify critical behaviors:** APIs, consumers, background jobs, and user-impacting business outcomes.
2. **Define SLIs/metrics:** request/error/duration, business outcomes, queues, and relevant resources.
3. **Standardize logs:** event codes, severities, structured fields, sensitive-data policies, and correlation fields.
4. **Instrument traces:** inbound/outbound HTTP, DB, message brokers, and key business operations.
5. **Propagate context:** across HTTP, async executors, message headers, and runtime boundaries.
6. **Design the pipeline:** collectors/exporters, sampling, batching, retention, access control, and resource limits.
7. **Build dashboards and alerts:** grounded in user experience, SLOs, and dependencies; link to traces/logs where available.
8. **Test failure modes:** timeouts, retries, pool exhaustion, queue lag, lost context, and collector failures.
9. **Post-launch review:** trim noisy telemetry, close instrumentation gaps, and update runbooks.

---

**Core takeaway:** **Metrics** show health, trends, and impact; **traces** connect operations across distributed systems and reveal where time is spent; **logs** record events, decisions, and errors for investigation. The greatest value emerges when all three share service, time, and trace/correlation context—turning "something is wrong" into "where it happened, why it happened, and whether it has recovered."
