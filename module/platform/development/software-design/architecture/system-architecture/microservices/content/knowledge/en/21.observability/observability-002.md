# Structured Logging and Consistent Request Identity

> **Context:** Software Design Architecture → System Architecture → Microservices → Observability. This guide covers designing structured logging and correlation ID / request ID mechanisms to trace a request across multiple services, asynchronous flows, and message brokers; linking logs with distributed traces; protecting sensitive data; and keeping observability costs reasonable.

## 1. Why Ordinary Logs Are Not Enough for Microservices

In a monolithic application, an error can often be found in a single log file. In microservices, an "order placement" operation may travel sequentially through an API Gateway, Order Service, Inventory Service, Payment Service, Kafka, and Notification Service. Each service runs multiple replicas, handles thousands of concurrent requests, deploys independently, and may emit logs to different systems.

Example of disconnected log lines:

~~~text
12:00:01 request received
12:00:01 calling payment
12:00:02 timeout
12:00:02 retry attempt
12:00:03 request completed
~~~

These lines do not tell you which request the retry belonged to, which replica produced the error, whether it belonged to the same transaction as "request completed," or whether logs in the next service are related. Stitching logs purely by timestamp breaks down quickly under concurrency, clock skew, queues, and retries.

Two capabilities must work together:

1. **Structured logging:** every log event is written under a consistent schema, usually one JSON object per line. Fields such as `timestamp`, `severity`, `service`, `event`, `request_id`, `trace_id`, and `outcome` have explicit data types and meanings, enabling automated filtering and aggregation.
2. **Consistent request/correlation identity:** an identifier generated or accepted under policy at ingress, then propagated across hops belonging to the same request. Operators can filter logs by the same ID to reconstruct the execution path.

These are distinct but complementary capabilities. Having JSON logs without IDs still makes cross-service correlation hard; having a request ID while each service names the field differently or emits free-form text still makes searching difficult.

**Goal:** When a request fails, operations teams can start from an ID returned to the client or from `trace_id`, locate the exact related events, identify the bottleneck and error type, and verify the business outcome—without logging into every container or guessing by minute and second.

## 2. The Three Observability Signals and the Role of Logs

Observability typically uses three signal types:

| Signal | Questions It Answers Best | Examples |
| --- | --- | --- |
| Metrics | How many errors, and how are latency and rates trending? | HTTP 5xx rate, p99 latency, queue depth |
| Logs | Exactly what event occurred, and in what context? | `payment authorization failed`, provider error code |
| Traces | Which spans/services did the request traverse, and where was it slow? | Gateway 15 ms → Order 120 ms → Payment 450 ms |

A well-designed system lets you pivot from an alert metric → exemplar/trace → related logs. For instance, metrics show p99 for `POST /orders` rising; traces show Payment Service is slow; logs on that span contain the standardized reason code and controlled retry details.

**Do not use logs to replace all metrics:** emitting multiple logs per request makes frequency counting expensive and slow. **Do not use traces to replace all audit events:** sampling can drop traces of transactions that must be recorded. And **audit logs** have distinct integrity, access control, and retention requirements—never mix them with routine debug logs.

## 3. Defining Each Identifier Clearly

| Identifier | Meaning | Typical Lifecycle |
| --- | --- | --- |
| `request_id` | Identifies a single request processed across hops; may be shown to the client | From edge until the request completes |
| `correlation_id` | Groups activities belonging to one logical process; may span multiple requests/messages | A workflow, job, saga, or processing session |
| `trace_id` | Identifies a distributed trace in the tracing system | Multiple spans within one trace |
| `span_id` | Identifies a unit of work within a trace | One span in a service |
| `parent_span_id` | Parent–child relationship between spans | Individual trace segments |
| `message_id` | Identifies a specific message/envelope | One message in a broker |
| `causation_id` | The event or message that directly triggered the current event | Each step in an event chain |
| `job_id` | Identifies an accepted asynchronous job | Until job completion/expiration |
| `business_id` | Order ID, payment ID, shipment ID, etc. | Lifecycle of the business entity |

**Do not conflate all IDs.** One order may trigger multiple requests and multiple traces; one HTTP request may produce multiple messages; a redelivered message may produce multiple execution spans. If a system has only a single field named `"id"`, readers will easily miscorrelate events.

Common conventions:

- **`request_id`:** preserved across services handling the same request, for support and log queries.
- **`trace_id`:** generated/propagated by the tracing system per standard; kept separate from `request_id`. When `trace_id` exists, each log can attach the current `trace_id` and `span_id`.
- **`correlation_id`:** follows a long-running business workflow, explicitly designed when an initial request spawns jobs or events. If no separate workflow exists, a system may initialize it from `request_id` as long as it defines when branches split or new requests are created.
- **`business_id`:** used as an auxiliary field where permitted; do not rely on it instead of a request ID because one order can undergo many operations and retries.

**A request ID is not an authentication token.** It grants no privileges, does not verify client identity, and does not authorize viewing data merely because a caller knows `request_id`. Support IDs exposed to customers must contain no PII and be safe if disclosed without leaking resources.

## 4. Designing a Unified Log Schema

An ideal log event is a single JSON object per line with consistent baseline fields:

~~~json
{
  "timestamp": "2026-11-12T02:17:31.841Z",
  "severity": "INFO",
  "service.name": "order-service",
  "service.version": "1.8.0",
  "deployment.environment": "production",
  "event.name": "http.server.request.completed",
  "message": "Request completed",
  "request_id": "7d2d33db-1235-4ed7-890a-15d0f74a52f2",
  "trace_id": "5b8aa5a0a3d9497db2d2d6af63a9f11e",
  "span_id": "014b4b5c6d7e8f90",
  "http.request.method": "POST",
  "http.route": "/orders/{orderId}/pay",
  "http.response.status_code": 202,
  "duration_ms": 84,
  "outcome": "accepted"
}
~~~

Values above are illustrative only. The **`http.route`** field should be a stable route template rather than an actual URL containing user IDs. Under W3C/OTel, `trace_id` is typically represented as 32 hex characters and `span_id` as 16 hex characters. When a field has no value yet, omit it or use `null` per schema—**never fabricate fake `trace_id` values**.

### 4.1. Recommended Baseline Fields

| Field | Type | Purpose |
| --- | --- | --- |
| `timestamp` | ISO 8601 UTC string or standard collector timestamp | Ordering and comparing events |
| `severity` | Enum DEBUG/INFO/WARN/ERROR | Selecting importance level |
| `service.name` | Stable string | Identifying the emitting service |
| `service.version` | Defined string or digest | Correlating with releases |
| `deployment.environment` | String | Separating staging, production |
| `event.name` | Structured, low-churn string | Categorizing events independently of wording |
| `message` | Short string | Human-readable explanation |
| `request_id` | Validated string | Grouping logs by request |
| `trace_id`, `span_id` | String in tracer format | Linking to distributed tracing |
| `http.route` / `messaging.destination.name` | String | Finding the relevant endpoint or topic |
| `outcome` | Enum accepted/succeeded/failed/rejected… | Consistent result queries |
| `duration_ms` | Non-negative number | Latency analysis |
| `error.type` / `error.code` | Stable string | Grouping errors independently of message text |

Optional fields include `region`, `k8s.namespace.name`, `k8s.pod.name`, instance ID, `retry_attempt`, `dependency.name`, `queue_wait_ms`, `message_id`, `job_id`, `correlation_id`, `causation_id`, and `payload_size_bytes`. Add them only when they genuinely aid investigation or operations.

Use **real data types**: status codes as numbers, durations as numbers (or histograms in metrics), `retry_attempt` as a number, `outcome` as an enum string; do not store every value as a string merely for logger convenience.

### 4.2. Naming Conventions and Schema Versioning

Adopt standardized attributes from **OpenTelemetry Semantic Conventions** where appropriate, such as `service.name`, `http.request.method`, and `http.route`. If your system uses `camelCase` or `snake_case` for business fields, pick one convention and enforce mapping at the collector. Do not let Order Service emit `requestId`, Payment Service emit `correlationId`, and Gateway emit `req_id` for the same concept.

When renaming fields or changing types, account for existing dashboards, alerts, detectors, queries, and pipelines. You can add **`schema_version`** if multiple systems consume logs as a data contract. During migration, emit both old and new fields for a bounded period, update consumers, and then phase out the old ones.

## 5. Log Events as Data, Not Sentences to Parse

Compare:

~~~text
INFO Payment failed for order 8381, error 502 from gateway after 3 retries
~~~

With a structured event:

~~~json
{
  "severity": "ERROR",
  "event.name": "payment.authorization.failed",
  "message": "Payment authorization failed",
  "order_id": "ord_8381",
  "dependency.name": "payment-provider",
  "http.response.status_code": 502,
  "retry_attempt": 3,
  "error.code": "UPSTREAM_BAD_GATEWAY",
  "outcome": "failed",
  "request_id": "b6e33821-fbc1-4bac-a353-9966e90b45e3"
}
~~~

An event name is a **bounded category**, not a string containing IDs or arbitrary text. Examples: `payment.authorization.failed`, `order.created`, `inventory.reservation.rejected`, `http.server.request.completed`. **Never embed user IDs or order IDs in `event.name`**, as that explodes the number of event types and breaks aggregation.

Keep `message` short and avoid relying on punctuation or wording for parsing. To find root causes, query by `event.name`, `error.code`, `outcome`, `service.name`, and `trace_id`/`request_id`, rather than regexes on free-form text. Apply log levels consistently, for example:

- **ERROR:** an operation/transaction failed or the service failed its obligation; include `error.type`/`code` and an actionable reason.
- **WARN:** a recoverable abnormal condition: retries nearing budget, degraded dependency, queue above threshold; avoid emitting WARN continuously for every transient connection blip.
- **INFO:** significant operational events, lifecycle milestones, sampled request summaries, and SLO-relevant decisions.
- **DEBUG:** detailed investigative info, enabled only for controlled windows, containing no sensitive data.
- **TRACE:** very granular technical detail, never broadly enabled in production without strict quotas and TTLs.

Do not log ERROR at every hop for the same exception across Gateway, Order, and Payment so that one root failure looks like 10 errors. Each layer should log **only valuable new context**; the layer ultimately responsible records the outcome, while tracing preserves the path.

## 6. Request ID Lifecycle and Gateway Responsibility

A simple, consistent flow:

~~~text
Client
   |
   |  HTTP request
   v
Gateway / edge  -- generates new request_id (or accepts per policy)
   |
   |  X-Request-Id: req-...
   v
Order Service   -- preserves trusted request_id
   |
   +--> Inventory Service -- preserves request_id
   |
   +--> Payment Service   -- preserves request_id
   |
   v
Gateway         -- returns X-Request-Id to client
~~~

**Define the trust boundary.** The `X-Request-Id` header is a common convention, not a standard with guarantees of authenticity or uniqueness. Internet clients can send arbitrary strings, duplicate IDs, control characters, newlines, or hundreds of KB. Therefore:

1. A public gateway should **generate its own canonical request ID**, or enforce strict validation/normalization on client-supplied values. A safe and simple operational approach is not to trust inbound public IDs and to record the client-supplied value in a separate field if truly needed.
2. Strip or overwrite internal headers when traffic enters from untrusted zones. Downstream services only accept request IDs provided by the gateway or mTLS-authenticated upstream callers.
3. Enforce format and length limits before placing an ID into logs, response headers, or trace attributes.
4. Propagate **the same canonical value** across all hops handling that request; do not regenerate it at each service.
5. Return `request_id` in the response header so support has an investigation starting point; optionally include it in schema-compliant error bodies.
6. If a request bypasses the gateway, the entrypoint service must have a fallback to generate a new ID.

Random UUIDs (UUID v4) are a practical choice; other standard ID generators also work if they meet entropy, length, and safety requirements. Never derive request IDs solely from timestamps, IP addresses, or emails, as they can collide and leak data.

**Distinguish tracing IDs from idempotency keys.** An `Idempotency-Key` ensures retrying an operation does not duplicate business side effects, whereas `request_id` describes one pass through the system. Multiple HTTP retries can carry **the same idempotency key with different `request_id` values**, which is the expected behavior.

## 7. Recommended HTTP Propagation Contract

Document the inter-service contract:

| Component | Header/Field | Rule |
| --- | --- | --- |
| Internal correlation | `X-Request-Id` | Single consistent key, validated, length-bounded |
| Distributed tracing | `traceparent`, `tracestate` | Per W3C Trace Context, managed by tracing library |
| Business workflow | `X-Correlation-Id` if needed | Only with an explicit contract and trust policy |
| User-facing support | `X-Request-Id` in response | Provided by customer when reporting errors |
| Queue/message | Envelope headers | Preserve `request_id`, trace context, and causation per policy |

An illustrative request:

~~~http
POST /orders/ord_823/pay HTTP/1.1
Host: orders.internal
X-Request-Id: 146ef21d-dc7a-41e4-8d65-25fbb7d5c1c9
traceparent: 00-5b8aa5a0a3d9497db2d2d6af63a9f11e-014b4b5c6d7e8f90-01
Content-Type: application/json

{"paymentMethodRef":"pm_test_ref"}
~~~

When Order Service calls Payment Service, it forwards `request_id` from the active context and lets tracing instrumentation inject a valid `traceparent` for the current span. Do not copy a fixed `span_id` to every outbound call; instrumentation creates a child span per operation. If an application does not participate in distributed tracing, propagating `X-Request-Id` still enables per-request log queries, though without a span tree or critical path analysis.

**Do not manually construct `traceparent` byte-by-byte via string concatenation.** Use the OpenTelemetry SDK/instrumentation or a compatible tracing library, adhering to trace context rules, sampled flags, and trust boundaries.

## 8. Java Spring Boot Servlet Example: Creating/Preserving `request_id` and Cleaning MDC

In Spring MVC/Servlet applications, SLF4J's **MDC (Mapped Diagnostic Context)** lets loggers read context values bound to the execution thread. The filter below preserves a valid request ID forwarded from a trusted upstream, or generates a UUID if missing or malformed.

~~~java
package example.observability;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class RequestIdFilter extends OncePerRequestFilter {
    public static final String HEADER = "X-Request-Id";

    private static final Pattern VALID_ID =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws ServletException, IOException {

        // In production, the public gateway must replace untrusted
        // client-provided X-Request-Id before forwarding.
        String incoming = request.getHeader(HEADER);
        String requestId = incoming != null &&
            VALID_ID.matcher(incoming).matches()
                ? incoming
                : UUID.randomUUID().toString();

        response.setHeader(HEADER, requestId);

        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("request_id", requestId)) {
            chain.doFilter(request, response);
        }
    }
}
~~~

**Critical condition:** The example above trusts a well-formed inbound value. Therefore it is appropriate when traffic arrives through a trusted gateway configured to **overwrite inbound client IDs**. If a service is directly public, never treat a "regex-matching" string as trusted; generate the ID server-side at the edge and store any client-supplied ID separately if needed. For service-to-service traffic with multiple entrypoints, use uniform mesh/gateway middleware, identity verification, and per-trust-zone policies.

Never treat a request ID as proof that a request is valid or authorized. In environments with proxies, load balancers, and service meshes, agree on which layer generates the ID, which layers only propagate it, and which layer echoes the header. If multiple header names exist (`X-Correlation-ID`, `X-Request-ID`, `request-id`), declare explicit mappings rather than letting each service pick its own key.

**Cleaning MDC is mandatory.** Servlet threads are reused by thread pools; without cleanup in `finally`/try-with-resources, stale IDs can leak into logs of subsequent requests and corrupt queries. With async servlet dispatch, context must be restored on continuation threads; the filter above only illustrates a synchronous execution flow.

## 9. Emitting Structured Events with Java and SLF4J

SLF4J 2 provides a fluent API that attaches key–value pairs when the logging backend supports structured fields:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class OrderController {
    private static final Logger log =
        LoggerFactory.getLogger(OrderController.class);

    public void onPaymentAccepted(
        String orderId,
        int statusCode,
        long elapsedMs
    ) {
        log.atInfo()
           .addKeyValue("event.name", "payment.request.accepted")
           .addKeyValue("order_id", orderId)
           .addKeyValue("http.response.status_code", statusCode)
           .addKeyValue("duration_ms", elapsedMs)
           .addKeyValue("outcome", "accepted")
           .log("Payment request accepted");
    }
}
~~~

**Note:** Calling `addKeyValue` alone does not guarantee stdout is JSON. You must configure the **logging backend/encoder** to actually serialize structured fields and MDC into JSON. Encoders, configuration formats, and option names vary across Spring Boot/Logback/Log4j2 versions; check the exact framework version in use before writing configuration. A plain text pattern may render key–value pairs into a string without producing valid JSON.

Illustrative desired JSON output:

~~~json
{
  "timestamp": "2026-11-12T02:17:31.841Z",
  "severity": "INFO",
  "service.name": "order-service",
  "event.name": "payment.request.accepted",
  "message": "Payment request accepted",
  "request_id": "146ef21d-dc7a-41e4-8d65-25fbb7d5c1c9",
  "order_id": "ord_823",
  "http.response.status_code": 202,
  "duration_ms": 84,
  "outcome": "accepted"
}
~~~

In deployments, all services should share a versioned logging configuration library or observability starter with a unified field set and contract tests. Services do not have to share the same language; a Go or Node.js service can emit the exact same JSON schema understood by the aggregator.

### 9.1. Handling Exceptions

Prefer logging structured errors where the handling decision and outcome occur:

~~~java
try {
    paymentClient.authorize(command);
} catch (PaymentTimeoutException ex) {
    log.atWarn()
       .addKeyValue("event.name", "payment.authorization.timeout")
       .addKeyValue("dependency.name", "payment-provider")
       .addKeyValue("error.type", "PaymentTimeoutException")
       .addKeyValue("retryable", true)
       .log("Payment authorization timed out");
    throw ex;
}
~~~

If an exception is rethrown, upper layers should only log again if they add new information (e.g., request ended with 503), avoiding duplicate stack traces. For unexpected errors, log stack traces at the appropriate responsible boundary while redacting sensitive values from exceptions and messages. Avoid logging raw HTTP bodies, `Authorization` headers, cookies, or card data.

### 9.2. Completion Events and Lifecycle

You can log a **request summary** at the end of a request (method, route template, status, duration, `request_id`, `trace_id`) along with important domain events. Avoid logging INFO on entry to every class and exit of every private method. On high-volume requests, logging start + finish + every downstream call can multiply log volume tenfold or more.

**Duration fields:** measure elapsed time with a monotonic clock such as `System.nanoTime()` and convert to milliseconds; never subtract two wall-clock timestamps that NTP adjustments may shift. Log timestamps themselves still use UTC wall-clock time for ordering events.

## 10. Distributed Tracing: Linking Logs with `trace_id` and `span_id`

Structured logging explains individual events; distributed tracing reveals parent–child relationships and the critical path across microservices. Use the **W3C Trace Context** standard (`traceparent`/`tracestate` headers) and compatible SDKs/instrumentation.

~~~text
trace_id = T
  |
  +-- Gateway server span G
        |
        +-- Order Service server span O
              |
              +-- Inventory client/server spans I1/I2
              |
              +-- Payment client/server spans P1/P2
                    |
                    +-- Database span D
~~~

Each span has its **own `span_id`**, while spans in the same trace share `trace_id`. When logging inside an active span, instrumentation can inject `trace_id` and `span_id`. In the log viewer, operators filter by `trace_id`; from the tracing UI, they can jump to logs matching a specific span.

**Request ID and trace ID may differ and should remain distinct fields.** A public request has a gateway-generated `request_id` and a `trace_id` created or accepted by the tracing SDK under trace context policy. If a system chooses to use `trace_id` as its correlation ID, it must evaluate cases where no trace is created, trace sampling, client retries, and async workflows; do not merge the two IDs without an explicit contract.

### 10.1. Sampling Does Not Mean Dropping Logs

A system sampling 10% of traces does not mean 90% of requests lose `request_id` in logs. You can generate `request_id` for every request, log summaries within budget, retain error logs, and sample traces by policy. Logging and trace sampling rules should be independent yet compatible so investigators do not see IDs with no way to locate linked context.

### 10.2. Baggage Is Not a Dump for Arbitrary Data

OpenTelemetry Baggage lets you propagate contextual key–value pairs across services, but baggage can leak to external systems, bloat header sizes, and expose data. Never put access tokens, emails, physical addresses, medical data, payment details, or full user profiles into baggage. For workflow IDs that must propagate, decide between dedicated headers or baggage under a clear trust policy; never use baggage as an authorization context.

## 11. Propagation Across Multiple Communication Patterns

### 11.1. HTTP REST

In outbound clients, read `request_id` from the established request context; inject `X-Request-Id` and let the tracer inject trace context. Keep the same `request_id` across retries within the same request execution. On inbound services, validate the header, bind it to the request context, and clear it upon completion. Do not rely on an old thread-local surviving thread switches.

### 11.2. gRPC

gRPC supports metadata. Create server/client interceptors to read, validate, and inject request IDs; tracing has corresponding interceptors/instrumentation. Use valid lowercase metadata keys such as `x-request-id`. For streaming RPCs, a stream may live for a long time; you may need a stream-level ID plus per-item message IDs rather than treating every message on the stream as one business operation.

### 11.3. Kafka, RabbitMQ, and Async Messaging

With message brokers, there is no longer a synchronous end-to-end HTTP request. When publishing an event, choose appropriate metadata fields:

~~~json
{
  "message_id": "msg_7b42",
  "event_name": "order.payment.requested",
  "correlation_id": "workflow_c938",
  "causation_id": "evt_7612",
  "origin_request_id": "146ef21d-dc7a-41e4-8d65-25fbb7d5c1c9",
  "trace_context": "in message headers",
  "event_version": 1
}
~~~

Typically, place `traceparent`, `correlation_id`, `causation_id`, and `message_id` in **message headers/envelopes** per contract so business payloads do not depend on observability mechanisms. The JSON example above is conceptual; actual trace context is injected into broker headers by a standard propagator rather than a placeholder string.

When a consumer receives a message:

1. Read and validate metadata; do not blindly trust messages from external sources.
2. Extract `message_id`/`correlation_id`/`origin_request_id`; set up context for the current execution.
3. Create or continue spans per messaging semantics. With multiple producers or links, use span links where appropriate to avoid false parent–child hierarchies.
4. Log received/processing/completed or failed events with the same `correlation_id` and `message_id`.
5. Clear context after each message, especially when a worker processes messages sequentially.
6. If emitting a new message, generate a **new `message_id`** and point **`causation_id`** to the triggering event/message.

A message reprocessed after a crash may keep `message_id` and `correlation_id` while receiving a new **`retry_attempt`**, consumer execution ID, and span. Avoid assigning a different `message_id` on every retry if it is merely redelivery of the same envelope; if a broker or retry topic creates a copy, record `original_message_id` to link the two.

### 11.4. Scheduled Jobs and Batch Processing

Scheduled tasks may have no parent HTTP request. Workers generate a **`job_id`** and **`execution_id`** per run and preserve `correlation_id` per workflow when emitting messages. Never reuse a leaked "most recent request" ID from MDC. When a batch processes 10,000 records, one `job_id` covers the batch while record-level operations get distinct identifiers to avoid indistinguishable log floods.

## 12. MDC and Context Loss in Asynchronous Processing

**MDC is thread-local in many logging implementations.** When using `CompletableFuture`, `ExecutorService`, `@Async`, Reactor, coroutines, or callbacks, switching threads can cause `request_id` and `trace_id` to vanish or cross-contaminate.

Example of the problem:

~~~java
MDC.put("request_id", requestId);
CompletableFuture.runAsync(() -> {
    // Do not assume MDC from the caller thread is still present here.
    log.info("Async work started");
});
~~~

In thread-based applications, you can wrap an `Executor` explicitly:

~~~java
import org.slf4j.MDC;
import java.util.Map;
import java.util.concurrent.Executor;

public final class MdcContextExecutor implements Executor {
    private final Executor delegate;

    public MdcContextExecutor(Executor delegate) {
        this.delegate = delegate;
    }

    @Override
    public void execute(Runnable command) {
        Map<String, String> captured = MDC.getCopyOfContextMap();

        delegate.execute(() -> {
            Map<String, String> old = MDC.getCopyOfContextMap();
            try {
                if (captured == null) MDC.clear();
                else MDC.setContextMap(captured);

                command.run();
            } finally {
                if (old == null) MDC.clear();
                else MDC.setContextMap(old);
            }
        });
    }
}
~~~

This wrapper demonstrates **copying the MDC map**; it does not automatically propagate OpenTelemetry tracing context, security context, or transaction context. In systems with tracing, prefer framework/instrumentation-supported context propagation mechanisms (such as context propagation libraries or task decorators), avoiding conflicting ad-hoc wrappers.

**Never copy credentials or personal data into MDC.** An MDC map may be captured and held in a queue longer than the request itself; keep only minimal IDs and metadata.

In Spring WebFlux/Reactor, execution frequently switches threads. Use **Reactor Context** or framework-integrated context propagation rather than relying on a fixed `ThreadLocal`. Test across `publishOn`/`subscribeOn`, retries, timeouts, `merge`/`flatMap`, and request completion to ensure IDs are neither lost nor mixed between concurrent requests.

## 13. Retries, Timeouts, Fan-Out, and Causality

A request may be retried by the client, gateway, or service. In these cases:

- **Retry within the same inbound request:** preserve `request_id`, add `retry_attempt`; tracing can create a new span per attempt.
- **Client sends a new HTTP request after timeout:** usually generates a new `request_id` for the new arrival. To correlate attempts of the same business action, use an idempotency key and appropriate `business_id`, or a rule-governed `correlation_id`.
- **Fan-out to multiple downstreams:** each branch keeps `request_id`; each outbound call gets its own span. If two branches log the same event type, trace/span IDs distinguish them.
- **Fan-in from multiple messages:** do not force two independent traces under a single parent; use span links, job/workflow `correlation_id`, and causation metadata.
- **Timeouts:** a client stopping its wait does not mean the downstream stopped processing. Logs should distinguish caller timeout, downstream completion, and post-timeout business outcome.

Example log of retry attempts:

~~~json
{
  "event.name": "payment.provider.call.failed",
  "request_id": "146ef21d-dc7a-41e4-8d65-25fbb7d5c1c9",
  "retry_attempt": 2,
  "max_attempts": 3,
  "error.code": "UPSTREAM_TIMEOUT",
  "dependency.name": "payment-provider",
  "duration_ms": 250,
  "outcome": "retrying"
}
~~~

Logging `retry_attempt` helps detect retry storms, but never put the attempt number inside `event.name`. If a message moves through a retry topic, preserve `original_message_id` and `correlation_id` so investigations stay intact; avoid treating a redelivery as a new business transaction before idempotency is verified.

## 14. Privacy and Security in Logs

Logs are frequently copied to collectors, object storage, SIEMs, and broadly accessible dashboards. Therefore, **never putting sensitive data into logs in the first place** is safer than relying solely on backend redaction.

Never log:

- Passwords, access tokens, refresh tokens, API keys, `Authorization`, `Cookie`, `Set-Cookie`.
- Full request/response bodies for payments, identity documents, health records, or account details.
- Payment card details, CVVs, private keys, or certificate private material.
- Connection URLs containing passwords, query strings with tokens, DSNs, or exception messages containing credentials.
- Emails, phone numbers, physical addresses, or IP addresses unless required and backed by clear privacy policy basis.
- Internal sessions or IDs that can serve as bearer credentials.

**Allowlist over denylist:** explicitly define which fields each event is allowed to contain. For instance, `payment.authorization.failed` only needs `error.code`, `provider.name`, `attempt`, `duration`, and an approved order reference; never log transaction bodies.

**Defense-in-depth redaction:** application code filters first; logging encoders/collectors apply additional policies to catch mistakes; storage enforces access control, encryption, retention, and auditing. Never rely on a single regex to catch every secret inside exceptions or multiline stack traces.

**Header injection:** if an untrusted `request_id` contains newlines or control characters, it can break log lines, forge fields, or corrupt JSON. Validate against a character allowlist, bound length, and ensure proper JSON escaping via the serializer. Copying raw headers verbatim into logs also lets attackers create unbounded key cardinality.

**Correlation IDs can be indirectly sensitive:** even without PII, looking up a correlation ID can reconstruct a user's journey. Restrict log query permissions, enforce retention, and never grant log access based solely on possessing an ID.

## 15. The Log Pipeline from Application to Search

A common Kubernetes architecture:

~~~text
Application replicas
   |
   | stdout/stderr: 1 JSON object per line
   v
Node agent / OpenTelemetry Collector / Fluent Bit
   |
   | parse, enrich metadata, redact, batch, retry
   v
Log backend / SIEM / data lake
   |
   +-- Search by request_id / trace_id / event.name
   +-- Dashboards / alerts / incident investigation
~~~

**Application:** emits structured logs to stdout/stderr rather than having each Pod write local files without a collection strategy. **Collector:** enriches service/namespace/pod metadata, parses JSON, normalizes timestamps/schemas, redacts sensitive data, and routes events. **Backend:** handles storage, selective indexing, retention, access control, querying, and trace linking.

Avoid having applications ship logs directly to the backend while a node agent also scrapes stdout unless deduplication is configured; otherwise every log is duplicated. When integrity-critical logs require delivery guarantees, define those guarantees explicitly; standard observability pipelines may drop logs during network partitions or full buffers and do not provide exactly-once delivery by default.

Key signals to monitor within the log pipeline itself:

- **Dropped logs:** collector/input queues overloaded or storage rejecting records.
- **Parse errors:** applications emitting multiline output or invalid JSON.
- **Ingest lag:** event timestamps lagging far behind ingestion timestamps.
- **Queue/buffer usage:** collectors running low on disk or memory.
- **Redaction failures:** credential patterns or non-allowlisted fields detected.
- **Indexing failures:** mapping conflicts when the same field is emitted as a number in one place and a string in another.
- **Clock sync:** NTP/UTC consistency for ordering events across nodes.

## 16. Bounding Log Volume, Sampling, and Cost

A request spanning 12 service hops where each service logs 5 INFO lines at 3,000 requests/second generates **180,000 log records/second**, excluding retries and async messages. At 1 KB/record, raw volume is roughly 180 MB/second before compression and replication. Good logging design establishes a budget rather than assuming "more is always better."

Practical controls:

1. Prefer **one useful request summary log** at boundaries; add domain events at key decisions and omit repetitive "entered method X" logs.
2. Apply INFO/DEBUG sampling by route or request for high-volume successful traffic, while keeping full metrics and an appropriate policy for rare errors.
3. Log WARN/ERROR selectively so a single failure does not emit full stack traces at every hop.
4. Rate-limit repetitive events such as dependency connection failures; record an aggregated `occurrence_count` where useful.
5. Cap field lengths and event sizes; never serialize large bodies, unbounded stack traces, or deep object graphs.
6. Keep trace sampling and log sampling independent while ensuring failing requests remain investigable within retention and policy.
7. Set retention by sensitivity, investigative value, and cost; audit/security logs typically follow different policies than debug logs.
8. Test log backend unavailability; applications must never hang requests because a logger or network sink is slow.

**Do not turn logs into metrics via high-cardinality labels.** `request_id`, `trace_id`, `user_id`, and `order_id` belong in log search and tracing, **never directly as metric labels**. Metrics should use bounded dimensions like `service`, `route template`, and finite `outcome`/`error.code` values to prevent time-series explosion.

## 17. Timestamps and Event Ordering

When tracing a request across multiple machines, timestamp ordering may not be exact due to clock drift, asynchronous buffering, and delayed ingestion. Follow these practices:

- Use UTC and ISO 8601 with consistent precision; enable host time synchronization.
- Distinguish event timestamp (when the application emitted the log) from ingestion timestamp (when the backend received it).
- Compute durations using a monotonic clock within the process rather than subtracting wall-clock timestamps for latency.
- Use **trace relationships** and `causation_id` to determine causality when events occur close together in time.
- Record `retry_attempt`, sequence numbers, or message offsets when ordering within a partition matters.
- Never assume Kafka offsets across different partitions imply a global order.

When logs are batched, an event with timestamp `12:00:01` might arrive at the backend at `12:00:15`; that can reflect pipeline delay rather than a 14-second business operation.

## 18. End-to-End Incident Investigation Example

Suppose a customer receives HTTP 503 during payment. The API returns:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
X-Request-Id: 146ef21d-dc7a-41e4-8d65-25fbb7d5c1c9

{
  "type": "https://errors.example.test/unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "requestId": "146ef21d-dc7a-41e4-8d65-25fbb7d5c1c9"
}
~~~

The error URL and ID above are illustrative only, not a real endpoint. An investigation flow:

1. Using the client-supplied `request_id`, query all logs across a reasonable time window and relevant services. Inspect `service.name`, `service.version`, `region`, `deployment`, and `event.name`.
2. Find the entrypoint summary to verify the route template, status 503, and duration.
3. Filter `payment.provider.call.failed`, `retry_attempt`, and `error.code` events to determine the cause without reading sensitive payloads.
4. Retrieve the request's `trace_id` and open the distributed trace. Confirm whether the bottleneck is network, payment provider, queue, or pool.
5. Cross-check dependency metrics: p99 latency, failure rate, connection saturation, circuit breaker state, and retries.
6. Check release/config change events around the same time: did an endpoint or timeout change?
7. Verify the business status in the system of record using `business_id` and proper authorization, since HTTP 503 does not prove the transaction failed completely.
8. Record the incident timeline using timestamps, error codes, `request_id`/`trace_id`, and conclusions; never copy secrets or personal data into tickets.

A conceptual query:

~~~text
service.name IN ("gateway", "order-service", "payment-service")
AND request_id = "146ef21d-dc7a-41e4-8d65-25fbb7d5c1c9"
ORDER BY timestamp ASC
~~~

Exact syntax depends on Elasticsearch/OpenSearch, Loki, Datadog, Splunk, or your chosen backend. Do not treat the snippet above as universal syntax across systems.

## 19. Testing Request ID Consistency

### 19.1. API Entrypoint Tests

Scenarios to verify:

- Request without `X-Request-Id` → gateway generates a canonical ID; response returns that exact ID.
- Request with a valid header from a trusted upstream → service preserves and logs the same ID.
- Public request supplying an arbitrary ID → gateway overwrites or handles it per published trust policy.
- Oversized header or one with newlines/control or invalid characters → never passed verbatim into logs/responses.
- Concurrent requests → logs for request A never carry request B's ID.
- Request throws an exception or times out → MDC is cleared in `finally`; subsequent requests are not contaminated.
- Async task switches threads → ID propagates explicitly, neither disappearing nor mixing contexts.
- 4xx/5xx responses also return `request_id` so support can trace failures.

### 19.2. Multi-Service Integration Tests

Example test calling Gateway → Order → Payment and capturing events in a test collector:

~~~text
Given: POST /orders/{id}/pay
When: gateway generates request_id = R
Then:
  gateway log.request_id = R
  order log.request_id = R
  payment log.request_id = R
  response X-Request-Id = R
  trace_id (when enabled) links appropriate spans
  all log lines parse as JSON using agreed schema
~~~

With Kafka: after Order emits an event, headers/envelopes carry `origin_request_id` and `correlation_id` per contract; consumer logs preserve those IDs. On event replay, `message_id`/`correlation_id` still link the reprocessing while attempt/span may change.

### 19.3. Schema Tests

Validate log events using JSON Schema or contract tests for required fields:

~~~json
{
  "type": "object",
  "required": ["timestamp", "severity", "service.name", "event.name"],
  "properties": {
    "timestamp": {"type": "string", "format": "date-time"},
    "severity": {
      "type": "string",
      "enum": ["TRACE", "DEBUG", "INFO", "WARN", "ERROR"]
    },
    "service.name": {"type": "string", "minLength": 1},
    "event.name": {"type": "string", "minLength": 1},
    "request_id": {"type": "string", "maxLength": 64},
    "duration_ms": {"type": "number", "minimum": 0}
  }
}
~~~

This illustrative schema does not apply identically to every log type. Startup logs may lack `request_id`, whereas HTTP completion events should require it. Define a shared base schema plus per-`event.name` or category schemas to validate the relevant fields.

### 19.4. Security and Operational Tests

1. Inject fake secret/test token values into inbound headers/bodies and verify they never appear in logs or collector output.
2. Trigger exceptions containing fake credentials and verify redaction at both source and collector.
3. Generate traffic bursts; measure application latency when the log pipeline slows down, plus queue drops and backpressure.
4. Verify user permissions in the log backend; possessing a request ID must not grant data access.
5. Test multi-replica deployments and rolling releases; instances must preserve schema, service version, and correlation contracts.
6. Test log decoding after upgrading encoders/framework versions; ensure no unparseable multiline JSON is emitted.

## 20. Runbook When IDs Are Missing or Mismatched

**Symptom: Order logs have `request_id`, but Payment logs do not.**

Check whether the outbound client injects the header; whether a service mesh/proxy strips it; whether Payment's filter/interceptor runs before logging; whether async callbacks lose MDC; and whether Payment overwrites the ID.

**Symptom: Two concurrent requests share the same `request_id` in logs.**

Check whether the gateway accidentally reads an ID from a singleton or uncleared `ThreadLocal`; whether clients send a fixed request ID that the gateway trusts; whether worker threads leak MDC; or whether a global variable holds context.

**Symptom: A `trace_id` exists, yet no logs are found.**

Check whether the logger actually injects `trace_id`/`span_id` into JSON; whether a collector filter drops fields; whether no span was active at log time; whether the trace was sampled under a different policy than logs; or whether the query targets the wrong time window/environment.

**Symptom: Logs contain the request ID, but the response does not return it.**

Check whether a proxy strips response headers, whether an exception handler writes a response before the filter, and whether error paths bypass middleware. For streaming responses, headers may already be committed; set the ID before writing the body.

**Symptom: Log order by timestamp appears inverted.**

Check clock synchronization, event timestamp vs. ingestion timestamp, delayed batches, async queues, and retries. Use spans/`causation_id` to verify causality before assuming a race condition.

**Symptom: Log backend cost spikes unexpectedly.**

Check log level changes, new releases logging per-item/per-batch, repeated stack traces, collector retries, large JSON payloads, and high-cardinality indexing. Trim verbose logs, deduplicate, sample, and apply sensible quotas without dropping mandatory audit events.

## 21. Phased Rollout Guide

**Phase 1 — Define the contract:** finalize canonical `X-Request-Id` header, trust boundary rules, format/length limits, response echoing, field schema, service identity, and event naming.

**Phase 2 — Instrument the edge and one critical flow:** gateway generates canonical IDs; Order/Payment preserve and propagate them across outbound HTTP. Logging encoders emit JSON to stdout; key events include `request_id`.

**Phase 3 — Enable distributed tracing:** roll out W3C Trace Context and OpenTelemetry instrumentation for HTTP/DB; inject `trace_id` and `span_id` into log context to connect logs and traces.

**Phase 4 — Cover async paths:** define header/envelope contracts for Kafka/RabbitMQ/jobs and rules for `correlation_id`/`causation_id`/`message_id`; handle MDC or context propagation across worker pools.

**Phase 5 — Security and cost policies:** event allowlists, redaction, index mapping, retention, RBAC, sampling, ingest budgets; drill scenarios where the log backend is unavailable.

**Phase 6 — Testing and operations:** contract tests, concurrency tests, async tests, dashboards, alerts for collector dropped logs, and runbooks for querying by `request_id` and `trace_id`.

**Phase 7 — Cross-service standardization:** publish a versioned starter/library/instrumentation bundle, onboard remaining services, align `event.name` and `schema_version`, and document field migration guides.

A service emitting JSON without preserving IDs has not completed propagation; likewise, having header IDs without loggers automatically attaching them to events still leaves investigations broken.

## 22. Common Mistakes

| Mistake | Consequence | Better Approach |
| --- | --- | --- |
| Every service generates a new `request_id` | Cannot stitch a request across services | Generate only at entrypoint; downstream preserves trusted ID |
| Blindly trusting `X-Request-Id` from the Internet | Spoofing, collisions, log injection | Gateway normalizes/overwrites; validate length/charset |
| Using `order_id` as `request_id` | Cannot distinguish multiple requests on the same order | Keep `business_id` separate from `request_id` |
| Using one ID for request, span, and message | Broken relationships on fan-out and retry | Distinguish request/correlation/trace/span/message |
| Logging free-form text and parsing with regex | Brittle queries whenever wording changes | JSON fields with schema and `event.name` |
| Forgetting to clear MDC | Subsequent request logs carry stale IDs | `try`/`finally` or `putCloseable`; test concurrency |
| Assuming MDC automatically crosses `@Async`/Reactor | Lost IDs or cross-request contamination | Managed lifecycle context propagation |
| Concatenating `traceparent` strings manually | Malformed traces and broken parent links | Use tracing SDK/propagator |
| Logging full HTTP requests/responses | Secret/PII leaks, bloat, high cost | Field allowlists, redaction, compact events |
| Putting `request_id` in metric labels | Metric cardinality and cost explosion | Query IDs in logs/traces; keep metric labels bounded |
| Logging ERROR at every layer for one failure | Noisy incident counts, duplicate logs | Log at owner layer and add only new context elsewhere |
| Logging INFO on every method call | High log volume, low value | Request summary + meaningful domain events |
| Treating timestamps as causality | Misaligned logs under concurrency/async | Traces, `message_id`, `causation_id` |
| Omitting `service.version` | Hard to distinguish pre/post-deploy errors | Enrich service/version/digest in logger/collector |
| Ignoring log pipeline health | Blind spots during incidents | Monitor drops, parse errors, ingest lag |
| Treating IDs as bearer credentials | Unauthorized data access via ID knowledge | Keep authorization independent of correlation IDs |

## 23. Microservice Adoption Checklist

- [ ] Gateway has explicit responsibility for generating/normalizing `request_id` at the trust boundary.
- [ ] Every inbound request has a valid ID; responses return it where helpful for customer support.
- [ ] Outbound HTTP/gRPC calls propagate IDs consistently; W3C trace context is managed by instrumentation.
- [ ] Logs include UTC timestamps, severity, `service.name`, `event.name`, message, and typed context fields.
- [ ] `trace_id`/`span_id` are added to logs when a span is active; no fabricated values.
- [ ] Clear conventions exist for `correlation_id`, `message_id`, `causation_id`, `business_id`, and `job_id`.
- [ ] Key events include appropriate `outcome`, `error.code`, dependency, and duration.
- [ ] Loggers emit single-line JSON parsed cleanly by collectors—not key–value strings inside plain text.
- [ ] MDC/context is cleared after each request/message and propagated properly across async/worker pools/Reactor.
- [ ] Client-supplied request IDs are never treated as trusted; validation prevents log/header injection.
- [ ] Credentials, tokens, sensitive bodies, and large payloads are never logged; redaction and RBAC are configured.
- [ ] `request_id`/`trace_id` are used for searching logs/traces, never as metric labels.
- [ ] Policies for severity, sampling, retention, and log volume have clear owners and budgets.
- [ ] Collectors expose metrics for dropped records, parse errors, queue saturation, and ingest lag.
- [ ] Contract/integration tests span at least two services and one critical async flow.
- [ ] Runbooks support pivoting via `request_id` → `trace_id` → service/span → `error.code`.
- [ ] Log schema or header changes follow a cross-service compatibility/rollout strategy.
- [ ] Authorization operates independently of all observability identifiers.

## 24. Frequently Asked Questions

**Can `trace_id` replace `request_id`?**

Yes in a comprehensive tracing architecture, provided behavior is clearly defined when trace context is absent, during sampling, on client retries, and in async workflows. Many organizations keep both a customer-friendly `request_id` and a tracing-system `trace_id`. Two clearly defined fields usually make investigations smoother than overloading one field for multiple purposes.

**Does MDC automatically propagate across `CompletableFuture` or WebFlux?**

Do not assume so. MDC is typically thread-local, whereas `CompletableFuture` and reactive pipelines can switch threads. Use framework-supported context propagation or context-preserving wrappers, and thoroughly test cleanup and thread-switching behavior.

**Is JSON logging alone equivalent to distributed tracing?**

No. JSON structures individual records, whereas tracing provides traces, spans, and causal relationships among them. You can search JSON logs by `request_id` without traces; when analyzing critical paths and downstream latency, add tracing instrumentation.

**Should every request be logged at INFO?**

It depends on traffic, SLOs, cost, and investigative needs. For high-traffic APIs, multiple INFO logs per request can be prohibitively expensive; teams typically favor a controlled request summary, sampling for successes, full capture of important errors, and complete metrics. Mandatory audit events have separate retention and durability guarantees.

**If a client sends a valid `X-Request-Id`, should we keep it?**

Not automatically. Valid character syntax does not imply trustworthiness. Internet gateways may generate a new ID and record the validated client-provided ID in a separate field if needed. Services should only preserve values from upstream callers within a clearly defined trust boundary.

**When a Kafka message is reprocessed, does `request_id` stay the same?**

If message metadata carries `origin_request_id` and `correlation_id`, consumers usually preserve them to trace back to the source. Each retry execution can have a new span/attempt. `message_id` distinguishes a redelivered message from a new one; idempotency and offset commits are separate concerns not solved by log IDs alone.

**How do we log without leaking sensitive data?**

Design per-event field allowlists; never log sensitive bodies or headers; use JSON-escaping encoders, source and collector redaction, backend RBAC/encryption/retention, and test with synthetic secrets. Observability IDs must never act as access credentials.

**How do we verify correlation really works?**

Test a multi-hop request, checking IDs in responses and each service's logs; test concurrent requests; test async execution, retries, exceptions, and message redelivery. Observability readiness must verify the collector and tracing pipeline as well, not just application logic.

---

**Core principle:** *Every log event must be structured for machine search; every execution must carry well-defined identifiers; identifiers must propagate across the right boundaries and be cleaned up after the execution lifecycle. That turns a distributed-system request into a reconstructible, verifiable sequence of events without compromising privacy or service stability.*
