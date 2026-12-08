# Propagating Observability Context and Measuring Per-Service Metrics

> **Context:** Software Design Architecture → System Architecture → Microservices → Java and Spring. This document guides propagating observability context across a request or message through multiple Java/Spring microservices, correlating traces, logs, and metrics, and designing per-service metrics to measure reliability, performance, and user impact. Key focus areas include W3C Trace Context, OpenTelemetry, Micrometer Observation/Tracing, MDC, HTTP, Kafka/RabbitMQ, asynchronous execution, metric cardinality, histograms, SLIs/SLOs, security, and propagation testing.

## 1. Why Propagate Observability Context?

A single user action often traverses multiple processes:

~~~text
Browser
   |
   v
API Gateway
   |
   v
Order Service
   |             \
   v              v
Inventory       Pricing
   |              |
   +-------> Order DB
                  |
                  v
              Outbox
                  |
                  v
                Kafka
                  |
             +----+----+
             v         v
        Notification  Fulfillment
~~~

When a user reports "ordering is slow," each service may have its own logs and dashboards. Without a way to link operations together, engineers have to search by timestamps, endpoints, and message text; clocks across machines can drift, many requests happen concurrently, and the same error can emit hundreds of identical log lines.

**Observability context** is the set of metadata that stitches related operations into a traceable story. Key fields typically include:

- `trace_id`: identifies a single trace across services.
- `span_id`: identifies a specific operation within the trace.
- `parent_span_id`: parent relationship of the span, if present.
- `trace_flags` and `tracestate`: control/vendor information per trace context standards.
- `baggage`: properties propagated with the context when an explicit need exists.
- `correlation_id` or `request_id`: business/application correlation ID per dedicated contract.
- `service.name`, `service.version`, `deployment.environment`: runtime identity.
- `tenant`, `region`, `route`, `operation`: controlled analytical dimensions.

Context helps answer three questions:

1. **Where did this request go?** Traces and spans show relationships across gateways, services, databases, and messages.
2. **What happened at each step?** Logs carry trace/span identifiers and meaningful events.
3. **Is the issue widespread?** Aggregated metrics by service, route, outcome, and dependency reveal frequency, latency, saturation, and SLOs.

Do not cram all data into one telemetry signal. Traces show one request's execution path; logs record discrete events; metrics reveal aggregate trends and serve as the best alert source. They complement one another.

## 2. Distinguishing Trace Context, Correlation IDs, and Business Context

Related concepts are frequently conflated:

| Type | Purpose | Example | Lifecycle |
| --- | --- | --- | --- |
| Trace context | Connects spans along an execution path | trace ID, span ID, trace flags | One trace or branch of work |
| Correlation ID | Links requests/events across a workflow per app convention | `checkout-flow-123` | May span multiple traces |
| Request ID | Identifies a single request at a boundary | `req-789` | One request |
| Business ID | References a business entity | `order-456` | Lifecycle of the order |
| Baggage | Propagates context properties between processes | `tenant-tier=gold` | Per propagation policy |
| User/session context | Request principal information | user/session reference | Per security/session policy |

A workflow lasting minutes or hours may generate multiple separate traces: order creation request, payment processing event, provider callback, and reconciliation. In such cases, `correlation_id` or `order_id` can link traces within permitted scopes; there is no need to keep one trace open for the entire workflow.

**Never use trace ID as a business ID.** Traces can be sampled, change when starting a new async root trace, or be absent in some systems. Business IDs have distinct business semantics and access policies.

**Never use correlation ID as authentication proof.** Callers can supply arbitrary correlation values; they only link activities and confer no data access permissions.

## 3. Trace Model: Trace, Span, Parent, and Link

A trace is a graph of spans describing related operations. For synchronous requests, the relationship is typically a parent-child tree:

~~~text
Trace: 4bf92f...
|
+-- SERVER span: API Gateway
    |
    +-- CLIENT span: Order HTTP call
        |
        +-- SERVER span: Order Service
            |
            +-- CLIENT span: Inventory
            |    +-- SERVER span: Inventory
            |
            +-- CLIENT span: Pricing
            |    +-- SERVER span: Pricing
            |
            +-- CLIENT span: PostgreSQL query
~~~

A span should have:
- A name describing the operation, free of dynamic IDs.
- Start/end timestamps.
- Span kind: INTERNAL, SERVER, CLIENT, PRODUCER, or CONSUMER.
- Parent or span links where appropriate.
- Attributes with controlled cardinality and privacy.
- Events for key milestones.
- Appropriate status/error information.

Do not create a span for every line of code or getter. Overly granular spans bloat traces, complicate queries, and waste storage. Instrument meaningful boundaries: inbound/outbound HTTP, databases, brokers, scheduled jobs, and key business operations.

### 3.1. Parent-Child vs. Span Links

Synchronous HTTP calls typically make the client span the parent of the receiver's server span via propagated context. Message processing may run after the producer has finished; depending on semantics, the consumer can continue the parent context or use a **span link** to reference one or more prior messages/traces.

Span links are useful when:
- A batch consumer processes multiple messages from multiple traces.
- A job aggregates data from multiple workflows.
- An async operation is triggered by multiple causes.
- A consumer reprocesses a message long afterward or from a DLQ.

Do not force every asynchronous activity into an artificial parent-child tree. Relationships should reflect actual causality.

## 4. W3C Trace Context: traceparent and tracestate

W3C Trace Context standardizes propagating context over HTTP and compatible systems.

A `traceparent` header generally looks like:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Components:
- Version: `00` in the example.
- Trace ID: 32 hex characters, not all zeros.
- Parent ID: 16 hex characters, not all zeros.
- Trace flags: byte encoding flags, e.g., sampled bit.

`tracestate` can carry tracing-vendor-specific state in standard format:

~~~http
tracestate: vendor1=value1,vendor2=value2
~~~

Important rules:
- Use standard instrumentation/libraries to inject and extract; never parse/build headers manually via string manipulation.
- Validate incoming context and follow the standard's version/format rules.
- Never trust trace context from a client as an identity or permission.
- Do not let user-controlled headers bloat size or cardinality unboundedly.
- Consider trust boundaries: internal traces can continue, yet decide whether to accept parent contexts from the public internet or start a new trace and link back.
- Keep propagation consistent across proxies/gateways and services.

Trace flags are technical metadata, not an SLO or request reliability level. Sampling decisions may be overridden by internal policies; never treat `sampled=1` as a guarantee every backend retains the trace.

## 5. Baggage: Propagate Sparingly and Intentionally

Baggage consists of key/value pairs propagated alongside context across services. Example:

~~~http
baggage: tenant-tier=gold,region=ap-southeast
~~~

Baggage can support:
- Distinguishing tenant tiers for latency analysis.
- Attaching authorized experiment cohorts.
- Carrying a non-sensitive workflow code.
- Propagating limited routing/diagnostic properties.

However, baggage can be copied across many boundaries, logs, or traces. Therefore:

- Never put access tokens, cookies, emails, phone numbers, card numbers, passwords, or PII in baggage.
- Never put large payloads, ID lists, or arbitrary data into baggage.
- Enforce key allowlists, size limits, and TTLs/lifecycles.
- Verify sources and strip unauthorized keys at ingress.
- Never use baggage in place of auth claims or tenant authorization.
- Avoid putting high-cardinality values into metric labels even when present in context.
- Propagate only to downstreams that need it; do not spray every attribute to every vendor.

If tenant breakdown is needed, consider bounded tiers/segments instead of raw tenant IDs. When investigating a specific tenant, use access-controlled logs/traces or dedicated queries.

## 6. OpenTelemetry and Micrometer in the Java/Spring Ecosystem

Two ecosystems are commonly encountered:

- **OpenTelemetry (OTel):** vendor-neutral API/SDK and semantic conventions to generate, propagate, and export traces/metrics/logs.
- **Micrometer:** observation facade and metrics ecosystem native to Spring; Micrometer Observation can produce observations, metrics, and tracing bridges depending on configuration.

In Spring Boot, you can choose:
1. Spring Boot Actuator + Micrometer Observation/Tracing.
2. OpenTelemetry Java Agent for automatic instrumentation across many libraries.
3. OTel SDK/manual instrumentation for custom logic.
4. Combining the agent and manual instrumentation when boundaries are clearly defined to avoid duplicate spans.

**Choose one consistent instrumentation path per library.** If both an agent and a library self-instrument the same HTTP client without coordination, traces can show nested duplicate spans or duplicate metrics.

### 6.1. Spring Boot Configuration Concepts

Illustrative configuration:

~~~yaml
spring:
  application:
    name: order-service

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  tracing:
    sampling:
      probability: 0.10
  metrics:
    tags:
      application: order-service
~~~

This is a conceptual example; property names, exporters, and dependency modules depend on your Spring Boot/Micrometer versions. Include Actuator, the appropriate registry/exporter, and endpoint exposure controls per security policy. Never expose all management endpoints publicly.

`probability: 0.10` is an illustrative sampling rate for normal traces. For diagnostic needs, collector tail sampling can prioritize error/slow traces, factoring in memory buffering and resource budgets. Never assume 10% sampling retains every error trace.

### 6.2. Service Identity and Resource Attributes

Every process needs a stable identity:

- `service.name`: service name, e.g., `order-service`.
- `service.version`: version or release identifier.
- `deployment.environment.name`: deployment environment.
- `service.namespace`: group/domain if applicable.
- `cloud.region`, `k8s.namespace.name`, `k8s.pod.name`: resource context per instrumentation conventions.
- `host.name` or container attributes if needed for investigation.

Never set `service.name` to a URL, request ID, or per-request dynamic value. Resource attributes describe the process/deployment; span attributes describe the specific operation.

Example environment variables for the OpenTelemetry SDK/Agent:

~~~text
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.version=1.8.0,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability:4317
OTEL_PROPAGATORS=tracecontext,baggage
~~~

Endpoints and protocols must match the collector. Never put exporter credentials in plaintext manifests; use appropriate workload identities/secret managers.

## 7. Propagating Context Over HTTP in Spring

For synchronous HTTP, client instrumentation normally:
1. Retrieves current context from the active execution.
2. Creates a client span.
3. Injects `traceparent`/`tracestate` into the outbound request.
4. Server extracts context and creates a server span.
5. Upon response completion, ends the span and records status/latency.

Use an HTTP client with properly configured observation/tracing instrumentation. Target behavior example:

~~~text
Incoming request
  trace_id = abc
  server span = s1
      |
      +-- outbound Inventory request
             trace_id = abc
             client span = s2
             traceparent parent-id = s2
                    |
                    v
             Inventory server span = s3
             parent span = s2
~~~

### 7.1. Spring RestClient

Spring Framework provides `RestClient` for synchronous HTTP. Depending on Spring Boot version and client builders, observation may be auto-configured or require an application-context-managed builder. Illustrative example:

~~~java
@Configuration
class HttpClientConfiguration {
    @Bean
    RestClient inventoryRestClient(RestClient.Builder builder) {
        return builder
            .baseUrl("http://inventory-service")
            .build();
    }
}
~~~

Using Spring Boot's auto-configured `RestClient.Builder` applies customizers/observations per version and dependencies. Calling `new RestClient.Builder()` directly or building clients outside the container can bypass configured instrumentation and propagation.

Never set `traceparent` manually by reading MDC and attaching headers; MDC is only a log presentation layer and may lack full context. Use the client/framework's tracing propagation.

### 7.2. Spring WebClient and Reactor

`WebClient` is commonly paired with Reactor. Reactor `Context` differs from simple `ThreadLocal`:
- A pipeline can hop threads across schedulers.
- Callbacks can execute on different threads.
- MDC is not automatically accurate unless context propagation is integrated.
- Use instrumentation and context propagation supporting the reactive stack.

Bean example:

~~~java
@Configuration
class WebClientConfiguration {
    @Bean
    WebClient inventoryWebClient(WebClient.Builder builder) {
        return builder
            .baseUrl("http://inventory-service")
            .build();
    }
}
~~~

Use the Spring Boot-managed builder to receive customizers/observations. With Reactor, avoid calling `MDC.get("traceId")` inside a callback assuming it always belongs to the current request. Context can be restored via Micrometer Context Propagation/Reactor integration depending on version.

### 7.3. Gateways and Proxies

Gateways must:
- Preserve/propagate context per trust policy.
- Avoid starting a brand-new trace on every hop if distributed tracing should stay intact.
- Avoid stripping headers via overzealous allowlist/strip rules.
- Avoid forwarding sensitive baggage or untrusted headers.
- Create dedicated spans for auth, routing, or policies when diagnostically valuable.
- Avoid logging full headers containing tokens.

If a gateway terminates and starts a new trace at a security boundary, define link/correlation conventions so operations can still connect workflows without trusting external parent headers.

## 8. Propagating Context Over Kafka and Message Brokers

HTTP context propagation does not automatically apply to all brokers. Message producers must inject context into headers; consumers extract context and create consumer spans via instrumentation or propagation conventions.

~~~text
Order Service
  SERVER span
      |
      +-- PRODUCER span
             |
             +-- Kafka headers:
                    traceparent
                    tracestate
                    baggage (if allowlisted)
                         |
                         v
                      Topic
                         |
                         v
                  Consumer Service
                    CONSUMER span
                         |
                         +-- DB transaction
                         +-- business effect
~~~

Requirements:
- Header names/encodings follow a consistent convention.
- Producers and consumers use compatible propagators.
- Never serialize `ThreadLocal` or Java context objects into messages.
- Consumers start a new context if messages lack context or have malformed context.
- For batches, a single consumer span may link to multiple producer contexts.
- DLQ/retry topics must keep needed metadata without carrying sensitive baggage.
- Replays days later should start a new trace and link to the source message/trace rather than extending an expired trace lifecycle.

### 8.1. Kafka Headers

A message can carry:

~~~text
headers:
  traceparent: 00-<trace-id>-<span-id>-01
  tracestate: <vendor-state>
  correlation-id: checkout-flow-123
  event-id: evt-456
~~~

The names `correlation-id` and `event-id` are application contract examples. Use `traceparent`/`tracestate` per W3C. Never put raw user data into headers merely for search convenience.

With Spring Kafka, tracing can be handled by Micrometer Observation or OTel instrumentation depending on version/config. Enable observations on templates/listeners when supported and verify actual traces; never assume manually constructed `KafkaTemplate` instances receive the same instrumentation as auto-configured beans.

### 8.2. RabbitMQ and Message Metadata

With RabbitMQ, propagation usually travels in message headers/properties. Establish producer/consumer conventions and ensure retries/dead-lettering preserve appropriate context. For republished messages, create a new span and link/propagate context per semantics rather than copying an old span ID verbatim.

**Never use message bodies to hold tracing metadata** when broker headers/properties suffice. The body is a business contract; observability metadata needs an independent lifecycle.

## 9. Context Propagation Across Thread Pools and Async Execution

A common bug in Java:

~~~java
executor.submit(() -> {
    log.info("Processing order");
});
~~~

When a task executes on another thread pool, the request thread's `ThreadLocal` is absent. Consequences:
- Logs miss trace/span IDs.
- Child spans become unintended roots.
- Previous task context leaks if cleanup fails.
- One request's MDC leaks into another request when worker threads are reused.

Solutions:
- Use instrumented executors or context-aware wrappers.
- Use Micrometer Context Propagation or the OpenTelemetry Context API.
- Capture context at submission time and restore it within the task scope.
- Always restore/clear context after task completion.
- For CompletableFuture/Reactor, verify propagation across every executor/scheduler.
- Never blindly copy all request ThreadLocals to another thread.

Illustrative target with a Spring-managed executor:

~~~java
@Bean
ThreadPoolTaskExecutor applicationExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(32);
    executor.setQueueCapacity(200);
    executor.setThreadNamePrefix("app-");
    executor.initialize();
    return executor;
}
~~~

This bean only creates an executor; **it does not guarantee context propagates**. Configure a task decorator/context propagation mechanism appropriate for your Spring/Micrometer version and test trace IDs inside tasks running on worker threads. Avoid writing custom decorators that copy only MDC while ignoring OpenTelemetry Context.

### 9.1. Scheduled Jobs

A scheduled job usually has no active parent request. Create a root span per run, adding bounded attributes such as job name, schedule type, and execution ID. If a job is triggered by an event, link to the originating trace/message context per semantics.

Never store an old trace context in a singleton field and reuse it across runs. Each execution needs its own context and must close its span in a `finally`/scope block.

## 10. MDC: Linking Logs to Traces

Mapped Diagnostic Context (MDC) lets logging frameworks attach fields like `trace_id` and `span_id` to every log record. A log might appear as:

~~~json
{
  "timestamp": "2026-11-12T03:15:00Z",
  "level": "INFO",
  "service": "order-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "Order validation completed",
  "order_state": "PENDING"
}
~~~

Typical implementation:
- Use a Micrometer Tracing bridge or OTel logging instrumentation.
- Configure patterns/JSON encoders to emit trace/span IDs.
- Ensure MDC is set/restored cleanly across thread boundaries.
- Keep field names consistent across services and the log backend.
- Redact sensitive data prior to export.

Illustrative Logback pattern:

~~~xml
<pattern>%d{ISO8601} %-5level [%thread] trace=%X{traceId:-} span=%X{spanId:-} %logger - %msg%n</pattern>
~~~

Exact MDC key names depend on the bridge/instrumentation and configuration. Verify actual output; never assume every stack uses identical `traceId` and `spanId` keys.

### 10.1. MDC Is Not a Context Propagation API

MDC is a log-rendering layer typically backed by thread-locals. It is not the source of truth for tracing context. To create child spans or inject headers, use the tracing library's current context. Copying MDC strings across threads can make logs appear linked while leaving the trace graph broken.

### 10.2. Do Not Log Business Identifiers Indiscriminately

You can include `order_id` in logs/traces if policy permits and access controls apply; never add it to metric labels. For PII or tenant IDs, prefer tokenized/pseudonymous values and bounded retention. Trace backends can also hold sensitive data if span attributes are added carelessly.

## 11. Measuring Per-Service Metrics: RED and USE

A foundational metric set for an HTTP service:

**RED**
- **Rate:** requests/operations per second.
- **Errors:** error count and rate per definition.
- **Duration:** latency distribution, especially p50/p95/p99.

**USE**
- **Utilization:** usage of CPU, memory, connection pools, worker threads.
- **Saturation:** queue depth, pending requests, pool waits, throttling.
- **Errors:** resource or subsystem errors.

RED fits request-driven services; USE locates where resources saturate. Workers/message consumers also need throughput, oldest message age, lag, retries, DLQs, and processing duration.

| Metric Group | Example | Used For |
| --- | --- | --- |
| Request rate | `http.server.requests` | Traffic by service/route |
| Error rate | `http.server.requests` with outcome/status | SLIs and alerts |
| Duration | HTTP duration histogram | p95/p99, latency budgets |
| Dependency | Client request duration/errors | Finding downstream bottlenecks |
| JVM | Heap, GC pauses, threads | Runtime health |
| Pool | Active/idle/pending DB connections | Queueing and saturation |
| Messaging | Records received/processed, lag, DLQ | Consumer health |
| Cache | Hit/miss/eviction/load duration | Cache effectiveness |
| Business | Orders accepted, payment outcomes | Business SLIs |
| Runtime | CPU throttling, restarts, readiness | Platform interaction |

Metric names depend on Micrometer registries and instrumentation versions. Do not treat illustrative names as immutable contracts; standardize names and units in organizational observability conventions.

## 12. Metric Dimensions: Service, Route, Outcome, and Dependency

Metrics must allow slicing without creating unbounded series. Useful dimensions typically include:

- `service`: stable service name.
- `environment`: production/staging/dev.
- `region`: deployment region.
- `route`: route template such as `/orders/{id}`.
- `method`: HTTP method.
- `status` or `outcome`: success/client_error/server_error.
- `dependency`: bounded dependency name.
- `operation`: normalized operation name.
- `version`: useful in rollout analysis if active versions are bounded.

Avoid:
- Raw URLs containing order IDs.
- `user_id`, `session_id`, `trace_id`, `span_id`.
- Exception messages or SQL queries as labels.
- Unbounded tenant IDs.
- Dynamic hostnames, random pod IDs, or request payload values as dimensions when cardinality explodes.

For instance, `/orders/123456` must be normalized to `/orders/{id}`. If a metric label retains individual order IDs, every order spawns a new time series, exhausting backend memory and slowing queries.

**Keep high-cardinality context in access-controlled traces/logs; keep metric labels bounded.**

## 13. Counters, Gauges, Timers, and Histograms

### Counter

Counts monotonically increasing events: requests, processed messages, retries. Never decrement counters while a process is alive; metrics systems handle resets across process restarts per counter semantics.

### Gauge

Instantaneous measurements: queue depth, active connections, in-flight requests, cache entries. Gauges can rise or fall.

### Timer/Histogram

Measures duration distributions; used to compute percentiles from histograms or backend support. Never export only averages if SLOs rely on tail latency.

### Distribution Summary

Measures distributions of values such as payload sizes, batch sizes, or item counts. Choose appropriate units and buckets to avoid mismeasurement.

Micrometer example:

~~~java
@Component
class OrderMetrics {
    private final Counter acceptedOrders;
    private final Timer validationTimer;

    OrderMetrics(MeterRegistry registry) {
        this.acceptedOrders = Counter.builder("orders.accepted")
            .description("Number of accepted orders")
            .register(registry);

        this.validationTimer = Timer.builder("orders.validation")
            .description("Order validation duration")
            .publishPercentileHistogram()
            .register(registry);
    }

    void recordAccepted() {
        acceptedOrders.increment();
    }

    <T> T measureValidation(Supplier<T> operation) {
        return validationTimer.record(operation);
    }
}
~~~

Illustrative example; import `MeterRegistry`, `Counter`, `Timer`, `Supplier`, pick buckets/percentiles per registry, and avoid registering meters repeatedly per request. Never add dynamic tags like order ID.

**Histograms are generally suited to aggregating latency across replicas** better than standalone client-side percentiles, because bucket counts can be summed before estimating quantiles. Client-side percentiles cannot be accurately merged across instances.

## 14. Measuring HTTP Servers and Clients per Service

A service should measure both inbound and outbound traffic:

**Inbound/server**
- Request count and duration.
- Status/outcome.
- Active/in-flight requests.
- Payload size when valuable.
- Route template.
- Authentication/authorization outcomes with bounded dimensions.

**Outbound/client**
- Request count/duration by dependency.
- Timeouts/cancellations/errors.
- Retry attempts.
- Connection pool waits.
- Circuit breaker states.
- Response code classes.
- Remaining deadline when diagnostically helpful.

Example dashboard table:

| Service | Inbound p95 | 5xx Rate | Outbound Dependency | Dependency p95 | Retry Rate |
| --- | ---: | ---: | --- | ---: | ---: |
| order-service | 240 ms | 0.2% | inventory-service | 110 ms | 0.1% |
| order-service | 240 ms | 0.2% | pricing-service | 180 ms | 0.4% |
| payment-service | 390 ms | 0.5% | payment-provider | 310 ms | 1.2% |

Numbers are illustrative. Never deduce Order's p95 by summing dependency p95s; trace critical paths and end-to-end SLIs reveal actual impact.

### 14.1. Service-Level vs. Journey-Level SLIs

Service-level SLIs measure a single component's reliability. Journey-level SLIs measure user outcomes across multiple components.

Example:
- Order API success rate may be 99.95%.
- Payment API success rate may be 99.9%.
- Yet checkout success may be lower due to Inventory, client validation, duplicate requests, or asynchronous states.

Each service-owning team owns its service SLOs and collaborates with journey owners to understand end-to-end impact. Never claim checkout meets its SLO simply because individual APIs return lots of HTTP 200s.

## 15. Histogram Buckets and Percentiles

For latency SLOs, buckets should place boundaries around target thresholds. Example 300 ms target:

~~~text
0.005s, 0.01s, 0.025s, 0.05s,
0.1s, 0.15s, 0.2s, 0.25s, 0.3s,
0.4s, 0.5s, 0.75s, 1s, +Inf
~~~

Choose buckets matching real distributions and consistent units. Buckets that are too coarse near the SLO threshold make compliance hard to estimate; too many buckets inflate series/storage. Never blindly copy a generic bucket set without inspecting latency profiles.

Illustrative PromQL:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

Metric names vary by registry/exporter. With native histograms, queries differ. `histogram_quantile` estimates quantiles from buckets; accuracy depends on bucket boundaries and distribution.

The fraction of requests completing within 300 ms can use the `le="0.3"` bucket if the histogram has an exact boundary and proper population/filters. Never compute p95 by averaging per-pod p95 values.

## 16. Exemplars: Linking Metric Samples to Traces

Exemplars attach a trace ID to an observation in a histogram so engineers can jump from a metric spike directly to a representative trace. Useful when:
- p99 rises and you need to inspect a slow request.
- Error rates spike on a route.
- Moving from aggregate dashboards to concrete traces.
- Avoiding putting trace IDs into metric labels.

Exemplars typically require:
- Registry/backend support.
- Active trace context and appropriate sampling.
- Properly configured collectors/exporters.
- Grafana/metrics UIs or backends capable of linking exemplars to traces.
- Trace retention spanning the metric inspection window.

Exemplars do not store every trace ID; they store representative sample links. Never turn trace IDs into metric labels, which triggers cardinality explosions.

## 17. Logs, Metrics, and Traces Must Share Semantics

If service A logs `dependency=inventory`, service B logs `target=stock`, and dashboards filter `remote_service=inventory-service`, correlation breaks down.

Standardize:
- `service.name` and `service.version`.
- `deployment.environment.name`.
- HTTP route/method/status conventions.
- Error code taxonomy.
- Dependency/service names.
- Operation names.
- Trace/span identifiers in logs.
- Units and metric naming.
- Tenant classification and data redaction.
- Business event/correlation identifiers.

Metric names may differ between Micrometer and OTel semantic conventions, so document clear mappings. Avoid creating multiple differently named metrics measuring the exact same thing.

A shared convention for errors:
- `error.type`: bounded error category.
- `error.code`: standardized internal code.
- `outcome`: success/failure/timeout/cancelled.
- `exception.type`: class name where appropriate.
- Stack traces: access-controlled logs, never metric labels.

## 18. Sampling and Tail Sampling

Sampling cuts costs while affecting visibility.

### Head Sampling

Decided at the start of a trace before knowing the final outcome. Advantage: low resource overhead and consistency; drawback: can miss rare very slow or failing requests.

### Tail Sampling

Collectors buffer traces briefly, wait for spans to arrive, and select based on:
- Errors present.
- Duration exceeding threshold.
- Critical routes.
- Heavy retries.
- Authorized tenant tiers or operations.
- A random baseline percentage of successes.

Tail sampling demands memory, buffering, and timeouts; late spans or collector restarts can leave traces incomplete. Size collectors for throughput, spans/trace, decision wait, and worker count.

Never enable tail sampling without understanding trace routing: all spans of a trace must reach the same decision point or use proper routing. Splitting a trace across uncoordinated collectors can keep one fragment and drop the rest.

### 18.1. Sampling and SLOs

Trace sampling must never alter metric counts or SLIs. Metrics must record 100% of traffic per semantics; traces can be sampled. Computing error rates solely from sampled traces skews SLOs unless a rigorous statistical method is intentionally designed.

## 19. Propagating Context Across Boundaries and Trust Zones

A request can travel from the internet into a gateway, through internal services, and out to external providers. Not every boundary should forward every context item.

| Boundary | Trace Context | Baggage | Correlation/Business ID |
| --- | --- | --- | --- |
| Browser → public gateway | Per policy; validate or start new trace | Usually strictly filtered | Server-controlled Request ID; business ID per contract |
| Gateway → internal service | Propagate W3C context | Allowlist | Preserve valid correlation |
| Service → trusted internal API | Propagate | Needed keys only | Per workflow |
| Service → external provider | Only if provider is authorized | Usually do not send | Provider reference per contract |
| Producer → broker | Inject headers | Small allowlist | Event/workflow IDs |
| Broker → consumer | Extract/validate | Filter | Preserve event/correlation IDs |
| DLQ/replay | Can start new trace/link old | Strip unneeded data | Preserve event ID and replay ID |

If a public client sends a `traceparent`, the system may continue or reset the trace per trust policy. Crucially, never allow clients to control sampling, baggage, or service identity beyond bounds.

External providers may echo headers or log them. Propagate context outward only when contracts and privacy/security reviews allow it.

## 20. Measuring Metrics for Message Consumers and Workers

HTTP metrics do not adequately reflect a worker. Consider tracking:

- `messages_received_total`
- `messages_processed_total`
- `messages_failed_total`
- `messages_retried_total`
- `messages_dead_lettered_total`
- Processing duration histogram.
- Consumer lag or oldest message age.
- In-flight messages.
- Batch size.
- Commit/ACK latency.
- Rebalance count/duration.
- Handler concurrency and queue depth.

Use bounded dimensions: service, topic/queue, consumer group, outcome, controlled event types. Never put message IDs or customer IDs into metric labels.

**Zero lag does not prove a consumer is healthy:** the consumer might receive zero messages because producers stopped sending, or offsets reset skipping data. Combine throughput, oldest age, business completion, and synthetic events.

### 20.1. Context for Message Processing

Consumer logs should contain:
- Active trace ID.
- Consumer span ID.
- Event ID/correlation ID per contract.
- Topic/partition/offset or queue name within cardinality bounds.
- Processing outcome and duration.
- Bounded retry attempt.
- Schema version.

Never log full message bodies. For batches, log batch ID/count and selective per-record errors while protecting PII.

## 21. Business Metrics: Measuring Outcomes, Not Just HTTP

Business services should add meaningful metrics:
- Orders accepted/rejected.
- Payment authorization/capture outcomes.
- Inventory reservations accepted/released.
- Outbox publish successes/pending counts.
- Reconciliation pending/failed counts.
- Workflow completion duration.
- Saga compensation counts.
- Idempotency duplicate detections.

For instance, define `orders.accepted` precisely: was the order durably persisted or merely validated at the request boundary? Name and describe metrics accurately to prevent misinterpretation.

Never use order ID as a tag. To analyze a specific order, query access-controlled traces/logs via order reference. Business metrics need owners, units, outcome semantics, and rules for duplicates/replays.

## 22. Java/Spring: Custom Observations for Business Operations

Micrometer Observation creates a single observation bridging both metrics and tracing handlers depending on configuration. Conceptual example:

~~~java
@Service
class OrderApplicationService {
    private final ObservationRegistry observationRegistry;
    private final OrderRepository repository;

    OrderApplicationService(
        ObservationRegistry observationRegistry,
        OrderRepository repository
    ) {
        this.observationRegistry = observationRegistry;
        this.repository = repository;
    }

    Order create(CreateOrder command) {
        return Observation.createNotStarted(
                "order.create",
                observationRegistry
            )
            .lowCardinalityKeyValue("operation", "create")
            .observe(() -> repository.save(command.toOrder()));
    }
}
~~~

Import the required packages and configure ObservationRegistry/handlers per Spring Boot version. Use stable operation names; `operation=create` has low cardinality. Never add `orderId` as a low-cardinality key. If order ID belongs in traces, use attributes/logs with privacy reviews and retention bounds.

Observations generate metrics and spans through registered handlers. If only a metrics handler is wired without a tracing handler, spans will not appear automatically. Verify export and sampling settings.

### 22.1. Low-Cardinality vs. High-Cardinality Values

Micrometer Observation separates low-cardinality key-values safe for metrics from high-cardinality values typically suited only for tracing. Use the right API per version semantics:
- `lowCardinalityKeyValue`: service operation, bounded outcome, dependency class.
- `highCardinalityKeyValue`: identifiers for traces, when policy allows.

Never attach dynamic values to low-cardinality tags. Likewise, never assume high-cardinality values are always harmless: traces/logs still incur cost, privacy, and access concerns.

## 23. Context Propagation with CompletableFuture

When spawning async tasks, capture context at submission time and propagate it through a context-propagating executor. With Micrometer Context Propagation, Spring supports mechanisms such as `ContextSnapshot`/task decorators depending on version and configuration. Semantic pseudocode:

~~~text
Request thread:
  current trace context = T
  submit task with captured context T
       |
       v
Worker thread:
  restore context T
  create child span
  execute operation
  close scope and restore previous context
~~~

Never leave scopes open across threads or close scopes on a different thread unless the API supports it. Never write ad-hoc code copying global `ThreadLocal`s. Use official framework integrations and test context on real executors.

Tests should verify:
- Task logs carry the expected trace ID.
- Task spans form proper children/links.
- Afterward, the worker thread retains no stale context.
- When tasks fail/cancel, scopes still close.
- Two concurrent requests never mix MDC/contexts.

## 24. Context Propagation in Reactor

Reactor binds `Context` to subscriptions; execution can hop threads. Micrometer Context Propagation and Reactor integration bridge context with ThreadLocals/MDC when configured. Depending on Spring Boot/Reactor versions, automatic propagation mechanics vary.

Principles:
- Use Spring Boot-managed instrumentation.
- Never read MDC manually to pass traces.
- Watch `publishOn`, `subscribeOn`, callbacks, and custom schedulers.
- Close spans on terminal signals (success/error/cancel).
- Never store `ContextView` or trace scopes in singleton fields.
- Verify context in reactive chains after thread switches.
- Test cancellations so spans do not leak open or work run unboundedly.

A good test places `publishOn(Schedulers.parallel())`, logs/observes before and after the boundary, and verifies trace continuity without cross-talk between two concurrent subscriptions.

## 25. Propagating Context Through Spring Kafka

With Spring Kafka, configure producer/consumer observations consistently. Conceptual configuration:

~~~yaml
spring:
  kafka:
    bootstrap-servers: kafka:9092

management:
  observations:
    annotations:
      enabled: true
~~~

This property is not a universal switch ensuring every producer/listener is traced; enabling observations for `KafkaTemplate` and listener containers depends on Spring Kafka/Spring Boot versions and bean wiring. Check your exact version, configure `setObservationEnabled` where supported, and verify actual header propagation.

A producer/consumer test should verify:
1. Producer inside an active trace creates a producer span.
2. Message headers contain trace context per propagator.
3. Consumer extracts context and creates a consumer span/link.
4. Retries/DLQs retain appropriate event/correlation IDs.
5. Consumer processing duration and outcomes are measured.
6. Duplicate deliveries do not double-count business metrics defined around unique business effects.
7. Context never leaks across listener threads.

Never hardcode vendor-specific headers when W3C standards apply; if custom headers exist, document compatibility and rationale.

## 26. Naming Conventions for Spans and Metrics

Operation names should be stable, meaningful, and free of dynamic values:

| Avoid | Prefer |
| --- | --- |
| `GET /orders/12345` | `GET /orders/{id}` |
| `load-user-9988` | `user.profile.load` |
| `kafka-record-evt-abc` | `kafka.process` |
| `sql-select-order-123` | `db.query` or matching semantic convention |
| `payment-provider-host-17` | `payment.authorize` |
| `order.create.customer-42` | `order.create` |

Span names describe the operation; attributes describe bounded specific dimensions. Never embed raw SQL, URLs with query parameters, or exception messages into span names.

Metric names need:
- Clear units (seconds, bytes, items).
- Type semantics (counter, gauge, histogram).
- Descriptions.
- No name collisions with different meanings.
- Owners and dashboard/alert consumers.
- Deprecation/versioning rules.

Renaming metrics or labels can break dashboards and alerts; treat observability schema changes with the same rigor as API contract reviews.

## 27. Error Recording and Exception Semantics

Not every exception represents a system failure:
- Validation failures from bad input are client errors.
- Business rejections like out-of-stock are valid business outcomes.
- Dependency timeouts are technical failures.
- Client-disconnect cancellations may not be server defects.
- Successful retries still signal degraded dependencies.

Trace statuses and metric outcomes should reflect semantics:
- `success`
- `client_error`
- `business_rejected`
- `server_error`
- `timeout`
- `cancelled`
- `retry_exhausted`

Do not record every exception as span status ERROR when it is an expected business outcome. Conversely, never swallow exceptions and mark success merely to lower error rates.

Stack traces belong in logs when needed, never in metric labels. Error types/codes must maintain bounded cardinality.

## 28. Per-Service SLIs/SLOs and Dashboards

A service can define SLIs:

- Request success rate by route/outcome.
- Latency distribution by endpoint.
- Dependency availability/latency.
- Message processing success and oldest age.
- Data correctness/business invariants.
- Saturation: thread pools, DB pools, queues, CPU throttling.

Examples:
- Order API: 99.9% of valid requests processed per contract over a 28-day window.
- 95% of create-order acknowledgements under 300 ms.
- 99% of critical events processed within 2 minutes.
- Zero duplicate payment effects across reconciled transactions.

Numbers are illustrative. SLOs require clear populations, event definitions, windows, and owners. Never conflate HTTP acknowledgement with business completion in async workflows.

A service dashboard should include:
1. Inbound RED.
2. Outbound dependency latency/errors.
3. JVM/resource/pool/queue saturation.
4. Trace examples/exemplars.
5. Business metrics.
6. SLOs/error budgets.
7. Release/version and region.
8. Alert states and runbook links.

## 29. Actionable, Impact-Based Alerts

Alerts should page only when on-call action is needed:
- Rapid SLO burn rate on user journeys.
- Service error rate/latency breaching impactful guardrails.
- Consumer oldest message age threatening business deadlines.
- DB pool pending waits/lock waits causing request failures.
- Telemetry pipelines dropping critical data.
- Cardinality/ingestion anomalies threatening observability backends.

Never page for every trace error or every Pod restart. Use tickets/dashboards for non-urgent signals. Alerts should link to dashboards, trace/log queries, service owners, runbooks, and environments.

If the metrics pipeline fails, maintain an independent signal detecting telemetry gaps. Never let "no data" look like "no errors."

## 30. Security and Privacy of Observability Context

Traces/logs/metrics can contain sensitive data. Ensure:
- Never log tokens, passwords, cookies, payment card data, or secrets.
- Never put PII into baggage.
- Restrict business IDs in traces/logs per access policy.
- Redact before exporting outside process/trust zones.
- Enforce access control by team/tenant/environment.
- Maintain clear retention and deletion policies.
- Audit queries accessing sensitive telemetry.
- Never expose Actuator/Prometheus endpoints on public ingress.
- Bound header and baggage sizes.
- Guard against header injection/forged context.
- Never use trace IDs or correlation IDs to authorize requests.
- Ensure sampling does not accidentally drop mandatory audit events.

Metrics are often shared more broadly than traces/logs because they lack detailed payloads; still, label values can reveal tenants or internal deployments. Classify data before opening dashboards to wider audiences.

## 31. Controlling Cost and Cardinality

Telemetry cost grows with:
- Request rate × spans/request × sampling.
- Logs/request × bytes × retention.
- Active metric series × scrape rate × retention.
- Baggage/span attributes and indexing.
- Collector buffering/tail sampling.
- Cross-region exports and query usage.

Controls:
1. Keep metric labels bounded.
2. Use route templates.
3. Sample normal traces proportionally while prioritizing errors/slow requests.
4. Eliminate duplicate spans/instrumentation.
5. Use structured logs and avoid endless repeated stack traces.
6. Set retention purposefully.
7. Batch/compress OTLP exports.
8. Set collector queue/CPU/memory limits.
9. Set quotas and anomaly alerts.
10. Measure dropped telemetry, not just ingestion cost.

**Do not slash telemetry to the point of flying blind during incidents.** Keep core SLO metrics and error counters at 100%; trace sampling is a separate trade-off. During incidents, enable timeboxed diagnostic detail per service/route and revert to policy afterward.

## 32. OpenTelemetry Collector: Processing and Export

A collector pipeline might include:

~~~text
OTel SDK / Java Agent
        |
        | OTLP
        v
OpenTelemetry Collector
        |
        +--> memory limiter
        +--> attributes/redaction processor
        +--> batch processor
        +--> tail sampling (if used)
        |
        +--> trace backend
        +--> metrics backend
        +--> log backend
~~~

Actual processors/exporters depend on collector distribution and backends. Include:
- Memory limiter to prevent collector OOMs.
- Bounded queues and retry policies.
- Batching to reduce network overhead.
- Redaction/drop processors for sensitive attributes.
- Policy-driven sampling.
- Collector health/self-telemetry.
- Exporter timeouts and backpressure.
- HA/scaling with trace-ID affinity if using tail sampling.

Collector outages must never block business requests. SDKs/exporters need timeouts and bounded queues/drop behavior; monitor metrics for dropped spans/logs.

## 33. Testing Context Propagation

Propagation is integration behavior and must be tested at real boundaries.

### HTTP Tests

- Send a request with a valid `traceparent` into the service.
- Verify the server span carries the expected trace ID.
- Verify outbound requests to stubs carry the same trace ID and proper parent span.
- Test missing/malformed headers; service creates a new context per policy.
- Test baggage allowlists and size caps.
- Test client timeouts/cancellations; spans end properly.

### Async Tests

- Submit tasks via executors and verify trace/MDC propagation.
- Run two requests concurrently to detect context leaks.
- Test exceptions/cancellations and cleanup.
- With Reactor, test across `publishOn`/`subscribeOn`.
- With scheduled jobs, verify new root spans.

### Messaging Tests

- Producer injects headers.
- Consumer extracts context.
- Retries/DLQs retain event IDs/correlations per contract.
- Batches link multiple parent contexts with proper semantics.
- Replays create new traces/link old ones when needed.
- No duplicate business effects.

### Metrics Tests

- Meters have correct names, units, and descriptions.
- Tags contain only bounded values.
- Counters increment accurately per business semantics.
- Timers/histograms record durations on success and failure per policy.
- No dynamic meter registration per request.
- No metric series keyed by trace/order/user IDs.

A unit test asserting only MDC strings does not prove distributed traces connect; test outbound headers or exported spans.

## 34. Example Trace Verification Using a Test Exporter

You can use an OTel SDK test exporter or in-memory span exporter in integration tests to capture spans. Concept:

~~~text
Arrange:
  - OTel test SDK + in-memory exporter
  - Real HTTP server/service or test slice
  - Downstream stub
Act:
  - Send inbound request with trace context
  - Service calls downstream
Assert:
  - Server span and client span exist
  - trace_id is consistent
  - Parent relationship is accurate
  - Status/error attributes match
  - Spans have ended
Cleanup:
  - Shutdown SDK/exporter
  - Reset stub and context
~~~

Exact exporter APIs depend on OTel SDK version. With Spring Boot/Micrometer bridges, pick matching test configurations; avoid initializing two global SDK providers in the same JVM. Shut down test providers after runs to prevent leaking threads/export queues.

## 35. Prometheus and Micrometer: Querying Metrics

Request rate example:

~~~promql
sum by (service, route) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

Error ratio example:

~~~promql
sum by (service, route) (
  rate(http_server_requests_seconds_count{status=~"5.."}[5m])
)
/
clamp_min(
  sum by (service, route) (
    rate(http_server_requests_seconds_count[5m])
  ),
  1
)
~~~

Histogram p95 example:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, route) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

Metric/label names vary across Micrometer registries, exporters, and versions. Inspect `/actuator/prometheus` in a protected environment to confirm actual names. If counts follow OpenTelemetry naming or another histogram format, adjust queries for your backend.

Never use `avg(p95_per_pod)` as a service-wide p95. With classic histograms, sum bucket counts first before computing quantiles. Error ratios need consistent denominators and clear inclusion/exclusion of outcomes per SLI.

## 36. Troubleshooting: Broken Traces Across Services

Symptom: Gateway shows a trace, yet Order or Inventory starts a new trace.

Check:
1. Does the gateway inject `traceparent` outbound?
2. Does the receiving service extract with the matching propagator?
3. Did an ingress/proxy strip or rename the header?
4. Is the HTTP client instrumented, or constructed manually outside Spring context?
5. Was context dropped at an executor/reactive boundary?
6. Are an agent and manual SDK conflicting or duplicating instrumentation?
7. Did sampling drop certain spans, making traces look broken?
8. Did the collector receive all spans and agree on trace ID?
9. Does an external boundary intentionally start a new root trace?
10. Are broker headers injected/restored properly?

Distinguish **context propagation failure** from **sampling/export loss**: if outbound headers are correct yet spans disappear, look at instrumentation/exporters/backends.

## 37. Troubleshooting: Logs Missing Trace IDs or Mixed MDC

Common causes:
- Logging pattern prints the wrong MDC keys.
- Bridge/instrumentation is not configured.
- Async tasks do not propagate context.
- ThreadLocals are not cleaned up.
- Reactor thread switches lack a context bridge.
- Log appenders initialize before logging context is ready.
- Multiple tracing providers or conflicting bridges exist.
- A filter clears MDC manually without restoring prior values.

Verification:
- Send two concurrent requests with distinct trace IDs.
- Log at request entry, after outbound calls, inside executors, and on exit.
- Verify each log line matches the right trace.
- After task completion, run a contextless task and confirm no old IDs remain.
- Compare log fields against exported spans.

Do not patch this by sprinkling `MDC.put("traceId", ...)` across controllers; that breeds inconsistent state. Use bridges with clean lifecycles and test them.

## 38. Troubleshooting: Unexpected Metric Cardinality Spikes

Symptoms:
- Active series jump sharply after a release.
- Prometheus memory/query latency climbs.
- Metrics backend rejects samples or hits quotas.
- Dashboards show many near-identical series.

Investigate:
- List newly introduced labels.
- Look for raw paths, user/tenant/order IDs, exception messages, or dynamic values.
- Inspect tag providers/custom Observation conventions.
- Check route normalization.
- Compare before/after service versions.
- Identify which metric spawns the most series.
- Audit which dashboards/queries rely on which labels.

Mitigate:
- Remove dynamic labels and replace with bounded classifications.
- Move identifiers to access-controlled logs/traces.
- Bound error code taxonomies.
- Use route templates.
- Establish cardinality budgets and alerts.
- Add CI tests guarding metric tags.

Do not merely delete series in the backend while faulty instrumentation keeps emitting them.

## 39. Troubleshooting: Traces Have Too Many Spans or Duplicate Spans

Causes:
- Java Agent and manual instrumentation both wrap the HTTP client.
- Spring Observation and custom aspects both emit spans for the same operation.
- Retries create multiple spans whose names cannot distinguish attempts.
- Overly verbose logging/SQL instrumentation.
- Instrumenting controllers, services, and repositories needlessly on one business flow.

Fixes:
- Assign clear instrumentation ownership per library.
- Add custom spans only at genuine business boundaries.
- Record retry attempts via bounded attributes/events.
- Do not instrument getters/utilities.
- Disable duplicate instrumentation explicitly in configuration.
- Test trace topology after changes.

Duplicate spans do not merely cost money; they mislead responders about timings and dependency graphs.

## 40. Versioning and Semantic Conventions

OpenTelemetry semantic conventions evolve across versions; Spring Boot, Micrometer, OTel Agent, and exporters also follow separate upgrade cycles.

Management:
- Pin agent/SDK/bridge/exporter versions.
- Read release notes and migration guides before upgrading.
- Avoid arbitrarily renaming spans/metrics within one release.
- Prepare dashboard/alert migration plans.
- Keep resource attributes stable.
- Record instrumentation version when helpful for investigations.
- Test context propagation and metric names before rollouts.
- Allow temporary compatibility while multiple versions coexist.

Changing metric names or labels can break SLO queries. Treat observability schemas as operational interfaces needing compatibility.

## 41. Observability for Multi-Region and Multi-Tenant Systems

In multi-region setups:
- Propagate trace context across region boundaries where permitted.
- Record the service's region as a resource attribute.
- Measure network latency and cross-region calls.
- Watch for clock skew and exporter delays.
- Distinguish service versions/regions during rollouts.
- Control telemetry egress and data residency.

In multi-tenant setups:
- Never put raw tenant IDs into metric labels if cardinality is high.
- Bounded tenant tiers/plans can be used instead.
- Per-tenant traces/logs require access controls.
- Never let baggage govern tenant access privileges.
- Measure fairness and noisy neighbors via aggregate metrics.
- Sampling policies can prioritize cohorts/tiers per policy without compromising privacy.

A trace crossing two regions does not authorize exporting trace data to a backend in a third region. Residency and retention apply to telemetry just like other operational data.

## 42. Context for Request Retries and Hedged Requests

A retried request can create multiple attempts:
- Each outbound attempt should have its own span or clear event.
- Keep the workflow's trace context.
- Record retry attempt numbers via low-cardinality attributes.
- Record error types and backoff durations.
- Do not create a brand-new trace per attempt unless semantics require it.
- Never retry past deadlines or retry budgets.
- For hedged requests, link attempts and mark winning/cancelled attempts.

Metrics must distinguish logical requests from physical attempts. Counting every attempt as a user request distorts request rates and error ratios. Separate boundary `requests` from outbound `client_attempts`.

## 43. Context and Sampling in High-Volume Systems

A balanced strategy can use:
- 100% core metrics by service/route/outcome.
- Structured logs for errors and key business transitions.
- Proportional sampling for normal traces.
- Tail sampling prioritizing errors, slow spans, and critical journeys.
- Separate pipelines and retention for audit/security events.
- Timeboxed diagnostic sampling per service during incidents.

These are examples, not mandatory ratios. Tune based on volume, cost, diagnostic needs, regulations, and collector capacity.

When a trace is sampled out, metrics must still record requests/errors/durations. Never rely on traces to notice an SLO breach.

## 44. Observability Readiness for New Production Services

Before a service is considered production-ready:
- Service name/version/environment resource attributes are accurate.
- Inbound/outbound HTTP spans work.
- Messaging producer/consumer context propagation is tested if used.
- Async executor/reactive context propagation is tested.
- Logs include trace/span IDs with secrets redacted.
- RED/USE and business metrics are defined.
- Metric labels are bounded and routes normalized.
- Histograms align with latency SLOs.
- Dashboards and alerts have owners/runbooks.
- Collector/exporter endpoints, TLS/identity, and retries/queues are configured.
- Sampling and retention policies are clear.
- Health/metrics endpoints are secured.
- Synthetic journeys and test exporters provide verification evidence.
- Dashboards monitor telemetry drops and cardinality spikes.
- Instrumentation upgrades/rollbacks are managed.

Observability should never be "tacked on after launch." Instrumentation belongs in service templates and CI checks.

## 45. Example Checklist for Reviewing a Real Trace

When inspecting a `POST /orders` trace, ask:

1. Are server spans present at the gateway and Order?
2. Do outbound Inventory/Pricing spans have the right parents?
3. Do span durations cover queue/pool waits or only service execution?
4. Are database span names/attributes safe, free of raw SQL/PII?
5. Are events recorded for retries/timeouts/circuit breakers where needed?
6. Is the trace free of duplicate spans from overlapping instrumentation?
7. Do span statuses accurately distinguish business rejections from technical failures?
8. Do consumer spans after Kafka carry proper parent/link relationships?
9. Do logs include the trace ID to jump straight to the trace?
10. Can metric exemplars jump to sample traces?
11. Does sampling preserve error/slow paths?
12. Does baggage contain only allowlisted attributes?

The goal is a trace that tells the operation's story cleanly without excessive noise.

## 46. Design and Implementation Checklist

- [ ] Distinguish trace context, correlation IDs, request IDs, and business identifiers.
- [ ] Use W3C Trace Context or compatible standard propagators.
- [ ] Define trust policies for contexts arriving from public boundaries.
- [ ] Enforce baggage allowlists, size limits, and zero secrets/PII.
- [ ] Keep service resource attributes (name/version/environment) stable.
- [ ] Avoid duplicate HTTP server/client instrumentation.
- [ ] Use properly managed builders/integrations for RestClient/WebClient.
- [ ] Inject context in Kafka/RabbitMQ producers and extract in consumers.
- [ ] Use proper parent/link semantics for batches/replays/DLQs.
- [ ] Propagate context across executors, CompletableFuture, and Reactor thread boundaries.
- [ ] Treat MDC strictly as a log layer, never as a tracing context API.
- [ ] Emit structured logs with trace/span IDs and redaction.
- [ ] Define RED/USE and business metrics with clear semantics.
- [ ] Bound labels; exclude request/user/order/trace IDs.
- [ ] Cover SLO thresholds in histogram buckets.
- [ ] Wire exemplars linking metrics to traces when backend supports them.
- [ ] Ensure sampling never skews SLIs/SLOs.
- [ ] Configure collector memory limits, queues/backpressure, and dropped-telemetry metrics.
- [ ] Build dashboards per service, dependency, and user journey.
- [ ] Create actionable alerts with owners/runbooks.
- [ ] Test context propagation, metric cardinality, and privacy in CI.
- [ ] Plan upgrades for instrumentation versions and semantic conventions.

## 47. Frequently Asked Questions

**Must the Trace ID stay identical across every service?**

Within a properly propagated distributed trace, the trace ID typically stays the same across related spans, while span IDs change per operation. Long-running workflows or replays can start new traces and link via correlation IDs or span links.

**Should we pass trace IDs in a custom HTTP header?**

Prefer W3C `traceparent`/`tracestate` and standard instrumentation. Custom headers can serve business correlation, yet should not replace distributed tracing protocols.

**Is MDC enough to propagate traces across CompletableFuture?**

No. MDC is primarily a thread-bound logging context. Use Micrometer/OTel context propagation to carry trace context; verify the MDC bridge so logs are neither missing IDs nor mixed up.

**Should we add order ID as a metric tag?**

No. That creates high cardinality. Use access-controlled traces/logs to inspect individual orders; metrics use routes, services, outcomes, and bounded dimensions.

**Does 10% sampling drop 90% of requests from SLO calculations?**

No, provided metrics record all traffic independently. Sampling applies to traces; never compute request success/latency SLOs solely from sampled traces without an explicit statistical methodology.

**Must a trace over Kafka keep the same parent span forever?**

Not necessarily. Consumers can continue the context or use span links, particularly for batches, replays, and long asynchronous workflows. Choose based on real causality and lifecycles.

**Why do logs show a trace ID while the trace backend shows no spans?**

Spans may be sampled out, exporters failing, collectors dropping data, backends filtering/expiring, or MDC populated manually without an active span. Check propagation, sampled flags, exporters, and collector metrics.

**Why does a single request produce multiple traces?**

Headers may be stripped, client instrumentation inactive, a service starting a new root span, or trust policies intentionally splitting traces. Retries/async workflows may also deliberately start new traces. Inspect outbound headers and parent relationships.

**Does a service's p95 metric equal the user journey's p95?**

No. Journeys span multiple services, parallel branches, networks, queues, and UIs. Measure end-to-end SLIs separately and use trace critical paths to diagnose root causes.

**Should we instrument every Java method?**

No. Instrument boundaries and valuable business operations. Excessive spans add noise and cost, obscuring critical paths.

**Is OpenTelemetry Agent or manual instrumentation better?**

The agent reduces boilerplate for common libraries; manual instrumentation shines for business operations and custom boundaries. They can combine provided duplicates are avoided and versions pinned.

**Can we send tenant IDs in baggage so every service filters by it?**

Only with clear justification, policies, and cardinality/privacy controls. Baggage is not an authorization mechanism. Usually pass verified tenant context via security/application contracts and expose only reduced-identifiability forms for observability.

**When should an async job start a new trace?**

When workflows decouple in time, replay, or fan in from multiple triggers. Use correlation IDs/business event IDs and span links to preserve causal history instead of holding one trace open indefinitely.

---

**Guiding Principle:** *Propagate observability context consistently across HTTP, brokers, and async boundaries using standards; use traces to understand individual executions, logs for contextual events, and metrics for distributions and per-service SLOs. Keep metric dimensions bounded, baggage safe, and MDC lifecycles clean, and test propagation at real boundaries so traces never break, logs never mix, and dashboards never suffer cardinality explosions.*