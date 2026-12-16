# Correlation ID from Business Event to Each Slack Call

When a business event generates multiple Slack notifications, finding the root cause of a failure is not straightforward if logs only record “Slack send failed”. A single event may be fanned out to multiple channels, each delivery may have multiple retries, and each Slack call may have its own outcome. A correlation ID connects those steps into a traceable flow: from the originating event, through the queue and worker, to each Web API or Incoming Webhook call.

In a Java/Spring application, create a stable correlation ID for a business flow, persist it alongside the event and delivery, propagate it through the message broker or outbox, and include it in logs at every layer. Each delivery and each attempt still needs its own ID; trace ID/span ID serve real-time observability; Slack request ID helps correlate with Slack's side. These IDs complement each other rather than replacing one another.

```mermaid
flowchart TD
    A[Business event] --> B[Create correlation_id]
    B --> C[Persist event + outbox]
    C --> D[Fan-out deliveries]
    D --> E[delivery_id A]
    D --> F[delivery_id B]
    E --> G[Worker attempt 1 / span]
    G --> H[Slack API call]
    H --> I[slack_request_id]
    G --> J[Retry attempt 2 / new span]
    J --> K[Slack API call]
    K --> L[Structured logs + trace]
    F --> M[Other recipient worker]
    M --> N[Structured logs + trace]
```

## 1. What problem does a Correlation ID solve?

Suppose the payment system emits a `PaymentFailed` event for transaction `PAY-4821`. The notification service creates three deliveries: the `payments-on-call` channel, the `support-on-call` channel, and a direct message to the operations team. The first delivery succeeds, the second delivery receives HTTP 429 and retries, and the third delivery fails because the destination has not been configured.

If you only search logs by the method name `chat.postMessage`, you will see many requests from many different events. If you search by `delivery_id`, you only see a single recipient. A shared correlation ID groups all three deliveries and their attempts together to answer:

- Which business event generated the notification?
- When was the event ingested and persisted to the outbox?
- Which recipients were selected?
- Which delivery succeeded, retried, went to the DLQ, or has an unknown outcome?
- How long did each Slack call take and what error did it return?
- Did Slack return a request ID to assist investigation?

A correlation ID is a tracing identifier for a business flow. It does not by itself guarantee idempotency, authenticate the sender, or replace a primary key in the database. Those goals require separate mechanisms.

## 2. Distinguishing ID types

A notification system should use multiple IDs with clear scopes. Using a single ID for everything destroys the ability to distinguish events, deliveries, and execution attempts.

| ID | Scope | Stable across retries? | Purpose |
|---|---|---:|---|
| `correlation_id` | The entire business flow and related deliveries | Yes | Find all logs/traces belonging to the same flow |
| `event_id` | A recorded business event | Yes | Deduplicate events and link to the originating source |
| `delivery_id` | A specific destination of an event | Yes | Track each workspace/recipient/channel individually |
| `attempt_id` | A single send execution | No | Distinguish each retry or re-invocation |
| `trace_id` | A distributed trace | Usually kept within the same trace; may change when a new trace starts | Connect spans by timing and parent-child relationship |
| `span_id` | An operation within a trace | No | Identify a step such as resolving recipient or calling Slack |
| `slack_request_id` | An HTTP request processed by Slack | May differ per request | Correlate a request with Slack logs/support |

For example, an event has `correlation_id=cor-91` and `event_id=evt-4821`. The event is sent to two recipients, creating `delivery_id=del-a` and `delivery_id=del-b`. Delivery `del-a` succeeds on `attempt_id=att-a1`; delivery `del-b` has two attempts `att-b1`, `att-b2`. All three attempts keep the same correlation ID and corresponding delivery ID, while each attempt has its own ID.

Do not use `trace_id` as a business correlation ID. A flow can span many minutes or hours, pass through queues, survive worker restarts, or be replayed later. Traces may be split into multiple traces to control duration and sampling; the correlation ID still links steps belonging to the same event or business workflow.

## 3. Generating a correlation ID at the ingestion boundary

Generate the correlation ID once when the business event is accepted. If the event arrives from an internal service that already has a trusted correlation ID, you can preserve it to connect the flow across services. Otherwise, generate a new ID using a UUID or ULID.

Example:

```java
import java.util.UUID;

public final class CorrelationIds {
    private CorrelationIds() {}

    public static String create() {
        return "cor-" + UUID.randomUUID();
    }
}
```

If accepting an `X-Correlation-ID` header from upstream, validate its length, character set, and format before accepting it. Do not allow arbitrarily long strings or control characters that could corrupt logs. For requests arriving from the Internet, do not treat a client-supplied correlation ID as proof of identity or authorization. You can generate a new internal ID and store the external ID as a sanitized reference field.

Do not generate a new correlation ID at every layer. If ingress creates `cor-91`, the outbox publisher, worker, and Slack adapter must receive that same ID. If each service generates a new ID, the trace chain is broken.

## 4. Placing the ID in the event and delivery models

The correlation ID must be explicit data on the event or delivery, not just stored in the current thread's MDC. MDC only supports logging within a single execution context; it does not automatically cross databases, brokers, or process restarts.

Example event and delivery:

```java
public record NotificationEvent(
    String eventId,
    String correlationId,
    String tenantId,
    String eventType,
    Instant occurredAt,
    String payloadRef
) {}

public record SlackDelivery(
    String deliveryId,
    String eventId,
    String correlationId,
    String workspaceKey,
    String recipientKey,
    String channelId,
    String transport,
    int attempt
) {}
```

`tenantId`, `workspaceKey`, and `recipientKey` are routing metadata; they must not contain tokens or webhook URLs. Sensitive payloads should be stored securely and referenced via `payloadRef`. `correlationId` is copied from the event to every delivery created from that event.

When an event fans out to multiple channels, each delivery has its own ID while sharing the same correlation ID and event ID. Do not create a single delivery and keep changing its channel, because that makes it hard to distinguish outcomes per recipient.

## 5. Propagating the ID through the database outbox and message broker

When an event goes through an outbox, persist the correlation ID together with the event and job in the same transaction. When the publisher moves the job to the broker, place the correlation ID in a message header or metadata field. The consumer reads the ID back and attaches it to its processing context.

Minimal schema example:

```sql
CREATE TABLE notification_event (
    event_id        VARCHAR(80) PRIMARY KEY,
    correlation_id  VARCHAR(80) NOT NULL,
    tenant_id       VARCHAR(80) NOT NULL,
    event_type      VARCHAR(120) NOT NULL,
    occurred_at     TIMESTAMP NOT NULL,
    payload_ref     VARCHAR(300) NOT NULL
);

CREATE TABLE slack_delivery (
    delivery_id     VARCHAR(80) PRIMARY KEY,
    event_id        VARCHAR(80) NOT NULL,
    correlation_id  VARCHAR(80) NOT NULL,
    workspace_key   VARCHAR(100) NOT NULL,
    recipient_key   VARCHAR(120) NOT NULL,
    status          VARCHAR(30) NOT NULL,
    attempt_count   INTEGER NOT NULL DEFAULT 0
);
```

This is an illustrative schema; add foreign keys, indexes, unique keys according to deduplication rules, and timestamp/status columns appropriate for the actual database. You can index `correlation_id` to look up the entire flow, while weighing table size and workload. There is no need to make the correlation ID the primary key when events and deliveries already have their own IDs.

With a broker, you can use message headers such as `correlation-id`, `event-id`, and `delivery-id`. Header names are an internal convention; keep them consistent between producer and consumer. If the broker supports header propagation, avoid serializing the ID in multiple formats or overwriting it with a new value.

## 6. Distinguishing correlation ID from W3C Trace Context

The correlation ID links work by business flow. W3C Trace Context (`traceparent` and optionally `tracestate`) carries distributed tracing context so OpenTelemetry can connect spans across services.

An example `traceparent` header looks like:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Do not manually parse or construct `traceparent` with string manipulation in business application code. Use the OpenTelemetry propagator or framework instrumentation to inject/extract context. Keep in mind:

- `correlation_id` is retained in the business event and delivery.
- `traceparent`/`tracestate` are passed in message headers or metadata to continue the trace.
- `trace_id` and `span_id` are obtained from the tracing SDK, not generated manually as replacements.
- When queue delays are long or work is replayed, you can start a new trace and use a span link to the original context rather than keeping a single trace open indefinitely.
- If the trace context is missing or invalid, you can still trace via the correlation ID.

Do not put an arbitrary correlation ID into `traceparent`. The two formats serve different purposes and have different structures.

## 7. Propagating trace context across a queue with OpenTelemetry

In Java, OpenTelemetry's `TextMapPropagator` can inject the current context into a carrier before publishing a message and extract the context when the consumer receives the message. The correlation ID is still passed separately in message metadata.

Producer example:

```java
Map<String, String> headers = new HashMap<>();
headers.put("correlation-id", delivery.correlationId());
headers.put("event-id", delivery.eventId());
headers.put("delivery-id", delivery.deliveryId());

TextMapPropagator propagator = GlobalOpenTelemetry.getPropagators()
    .getTextMapPropagator();
propagator.inject(Context.current(), headers, Map::put);

broker.publish(delivery, headers);
```

Consumer example:

```java
Context extracted = GlobalOpenTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(Context.root(), headers, Map::get);

try (Scope scope = extracted.makeCurrent()) {
    String correlationId = headers.get("correlation-id");
    deliveryWorker.process(delivery, correlationId);
}
```

`broker`, `headers`, and `deliveryWorker` are internal abstractions. In production, validate that headers exist and are valid, and do not allow arbitrary message headers to override an authenticated tenant/workspace context. If no trace context is present, start a new trace for the worker while still preserving the persisted correlation ID.

Some brokers/clients have automatic OpenTelemetry instrumentation that injects/extracts context. If automatic instrumentation is enabled, do not inject twice via two different mechanisms. Choose one consistent propagation approach and verify actual traces in your observability backend.

## 8. Putting correlation ID into MDC for structured logging

SLF4J MDC allows attaching fields to logs on the current thread. When a worker receives a delivery, put the correlation ID, event ID, and delivery ID into MDC for the processing scope, then clear/restore the context afterward.

Example:

```java
public void process(SlackDelivery delivery) {
    Map<String, String> previous = MDC.getCopyOfContextMap();
    try {
        MDC.put("correlation_id", delivery.correlationId());
        MDC.put("event_id", delivery.eventId());
        MDC.put("delivery_id", delivery.deliveryId());

        deliveryHandler.handle(delivery);
    } finally {
        if (previous == null) {
            MDC.clear();
        } else {
            MDC.setContextMap(previous);
        }
    }
}
```

You must restore MDC in `finally`. Thread pools reuse threads; if you only call `put` without clearing, logs for the next job can carry the correlation ID of the previous job. Do not put full payloads or tokens into MDC.

## 9. Propagating MDC across `ThreadPoolTaskExecutor`

`MDC` is backed by thread-local context. When submitting a task to another thread, context is not automatically copied across every executor. With Spring's `ThreadPoolTaskExecutor`, you can use a `TaskDecorator` to copy MDC at submission time and restore the worker's context after execution.

```java
@Bean
public ThreadPoolTaskExecutor notificationExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(200);
    executor.setThreadNamePrefix("slack-notify-");
    executor.setTaskDecorator(task -> {
        Map<String, String> submitted = MDC.getCopyOfContextMap();
        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (submitted == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(submitted);
                }
                task.run();
            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    });
    executor.initialize();
    return executor;
}
```

This only handles MDC within the same process. If a task is persisted to a database/broker and runs after an application restart, the old MDC no longer exists; the worker must restore context from the correlation ID persisted on the delivery. With Reactor/WebFlux, use Reactor Context and appropriate tracing integration instead of relying solely on thread-local MDC.

## 10. Creating a span for each Slack call

Each meaningful operation should have its own span, such as `slack.resolve_destination`, `slack.rate_limit.acquire`, and `slack.chat.postMessage`. A retry is a new execution, so create a new span for that attempt. Correlation ID and delivery ID remain unchanged.

Example of manually creating a span around the adapter:

```java
Tracer tracer = GlobalOpenTelemetry.getTracer("support-notification-slack");

public SlackSendResult postMessage(SlackDelivery delivery, String text) {
    Span span = tracer.spanBuilder("slack.chat.postMessage").startSpan();
    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("slack.method", "chat.postMessage");
        span.setAttribute("slack.transport", "web_api");
        span.setAttribute("notification.delivery_id", delivery.deliveryId());

        return methodsClientFor(delivery).chatPostMessage(request -> request
            .channel(delivery.channelId())
            .text(text)
        ).isOk()
            ? SlackSendResult.sent()
            : SlackSendResult.failed("SLACK_API_ERROR");
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
```

The example above omits response handling details; a real adapter needs to preserve error code, HTTP status, and request ID when available. Do not record bot tokens, webhook URLs, Authorization headers, or raw message text as span attributes. If the SDK/client already has OpenTelemetry instrumentation, avoid creating duplicate spans for the same HTTP request; you can wrap the automatic HTTP span with a business-level span.

## 11. Recording the Slack request ID

Slack may return a request identifier in an HTTP response header, typically `X-Slack-Req-Id`. This is an ID issued by Slack for that specific request and is useful when investigating errors or working with Slack support.

Persist the request ID alongside the attempt record when the adapter can read response headers. Do not confuse it with `correlation_id`, `event_id`, or message timestamp (`ts`). A retry will have a different request ID if Slack receives a new request.

The Slack Java SDK may abstract away the HTTP response. How you access headers depends on the SDK version and HTTP transport. If the SDK does not expose headers via the response model, you can configure a supported interceptor/transport hook to capture the header; do not modify SDK internals or try to infer a request ID from the response body. If the header cannot be obtained, explicitly record that the request ID is absent rather than fabricating a placeholder value.

Attempt record example:

```java
public record SlackCallAttempt(
    String attemptId,
    String correlationId,
    String eventId,
    String deliveryId,
    int attemptNumber,
    String method,
    Integer httpStatus,
    String slackRequestId,
    String slackErrorCode,
    Instant startedAt,
    Instant finishedAt
) {}
```

The attempt record must not contain tokens or message content. Store `slackRequestId` as diagnostic metadata; do not use it as an idempotency key.

## 12. An end-to-end correlation flow

Example of an ingested payment event:

```text
correlation_id = cor-91
event_id       = evt-4821
```

After fan-out:

```text
delivery_id = del-payments
delivery_id = del-support
```

Delivery `del-payments` succeeds on the first attempt. Delivery `del-support` receives 429 and retries:

| Field | Attempt 1 | Attempt 2 |
|---|---|---|
| `correlation_id` | `cor-91` | `cor-91` |
| `event_id` | `evt-4821` | `evt-4821` |
| `delivery_id` | `del-support` | `del-support` |
| `attempt_id` | `att-support-1` | `att-support-2` |
| `trace_id` | `trace-A` | `trace-B` if retry starts a new trace |
| `slack_request_id` | `req-slack-1` if available | `req-slack-2` if available |
| Result | HTTP 429 | `ok: true` |

When looking up `cor-91`, operators see both recipients. When looking up `del-support`, they see both attempts and the retry reason. When asking Slack about the first attempt, use request ID `req-slack-1` if the header was captured.

## 13. Correlation ID in structured logs

Logs should use dedicated fields instead of concatenating IDs into message text. JSON log example:

```json
{
  "timestamp": "2026-12-13T10:15:02.145Z",
  "level": "INFO",
  "service": "support-notification-slack",
  "event": "slack_delivery_sent",
  "correlation_id": "cor-91",
  "event_id": "evt-4821",
  "delivery_id": "del-support",
  "attempt_id": "att-support-2",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "workspace_key": "production",
  "recipient_key": "support-on-call",
  "slack_method": "chat.postMessage",
  "slack_request_id": "req-slack-2",
  "result": "SUCCESS"
}
```

The values in the example are illustrative. Use consistent field types across services, workers, and adapters. `correlation_id` should appear in logs for event ingestion, delivery creation, attempt start, attempt completion, and retry/DLQ handling.

Do not log access tokens, webhook URLs, Signing Secrets, App-Level Tokens, Authorization headers, or raw payloads. Message text may contain personal data or private content; only log payload hashes, event types, or approved metadata. Channel IDs and user IDs must also comply with your organization's data policies.

## 14. Finding the full flow in logs and traces

An investigation workflow can start from an alert or a `delivery_id`:

1. Search logs by `correlation_id` to retrieve the entire event and all deliveries.
2. Filter by `delivery_id` to inspect a single recipient's history.
3. Filter by `attempt_id` to pinpoint a specific Slack call.
4. Open `trace_id` to view timing for recipient resolution, rate limiter, HTTP request, and retry scheduling.
5. Use `slack_request_id` when correlating with Slack logs/support.
6. Check delivery status in the database/outbox/DLQ to determine the durable outcome.

Logs and traces complement each other. Traces show relationships and timing between spans; logs contain detailed context for each event; the database stores the final business state. Do not rely solely on traces because sampling may drop some traces or retention may be shorter than delivery history.

## 15. Correlation ID is not a metric label

Do not put `correlation_id`, `event_id`, `delivery_id`, `attempt_id`, `slack_request_id`, user IDs, or channel IDs as Prometheus metric labels. Each event can generate a new value; unbounded cardinality wastes memory, CPU, and time-series storage.

Metrics should use labels with a bounded set of values:

- `slack_method`: `chat.postMessage`, `chat.update`, `conversations.history`.
- `transport`: `web_api`, `incoming_webhook`.
- `result`: `success`, `rate_limited`, `permanent_error`, `timeout`.
- `error_class`: normalized error group.
- `priority`: `critical`, `high`, `normal`, `low`.
- `workspace_tier`: internal tier group if applicable.

Metric examples:

```text
slack_delivery_attempts_total{transport="web_api",method="chat.postMessage",result="success"}
slack_delivery_duration_seconds{transport="web_api",method="chat.postMessage"}
slack_delivery_retries_total{reason="rate_limited"}
```

When you need to query a specific event, use the log/trace backend or delivery database instead of metric labels. You can attach exemplars from metrics to traces if your telemetry stack supports it, but do not turn correlation IDs into time-series labels.

## 16. Correlation ID in retries, DLQ, and replay

A retry does not start a new business flow. Keep the correlation ID, event ID, and delivery ID unchanged; create a new attempt ID for each execution. When moving to a DLQ, store those IDs along with error code, attempt count, and timestamps. When replaying, keep the link to the original correlation ID to trace the full history, while creating a new replay ID or delivery attempt according to your data model.

If a replay creates a new delivery because the recipient or payload changed, do not overwrite the old delivery. Store `replay_of_delivery_id` or an equivalent relationship. The correlation ID can remain the same if the replay still belongs to the same business workflow; if it is a completely new business request, generate a new correlation ID and store a reference to the original flow.

For DLQ entries, logs should include `correlation_id`, `delivery_id`, the last `attempt_id`, `dead_letter_id`, and error class. Do not log full payloads or secrets. Operators can search by correlation ID to see the source event, retry history, and replay actions.

## 17. Integrating with Spring and Micrometer Tracing

Spring Boot can integrate Micrometer Tracing and an OpenTelemetry bridge to create traces/spans and inject trace context into logs. Depending on your Spring Boot version, dependencies and configuration may vary. Use one unified tracing bridge and avoid configuring multiple independent tracers simultaneously.

Implementation guidelines:

- Create the business correlation ID in the ingress service and persist it on the event.
- Use Micrometer/OpenTelemetry for trace ID/span ID; do not set these values manually.
- Propagate W3C trace context across the broker if instrumentation supports it.
- Put the correlation ID into MDC via a filter/interceptor or explicit scope.
- Use `TaskDecorator` for executors within the same JVM if MDC needs to be copied.
- For durable jobs, restore the correlation ID from the message/database rather than relying on an old MDC.
- Attach spans to each meaningful step, especially Slack API calls and retries.

If using `@Async`, verify that the actual executor has a `TaskDecorator` and context propagation configured. If using Reactor, use Reactor Context and reactive instrumentation. If using a broker, verify with an end-to-end test that traces continue across the consumer; do not assume every client propagates automatically.

## 18. Security and privacy of IDs

A correlation ID is typically not a secret, yet it can still become data linking actions or customers. Apply these principles:

- Use random IDs; do not embed emails, customer names, channel names, or business content.
- Do not use a correlation ID to grant access to records or allow users to view logs.
- Enforce tenant authorization before returning query results for a correlation ID.
- Do not allow callers to pick arbitrary IDs to access another tenant's flows.
- Set retention policies for logs, traces, and attempt history according to policy.
- Avoid exposing correlation IDs in public URLs or Slack messages when unnecessary.
- Do not log secrets alongside a correlation ID; an ID does not make sensitive payloads safe.

If a correlation ID is passed from upstream, you can keep a separate `external_correlation_id` after validation while generating an internal ID at the trust boundary. This prevents collisions or ID spoofing from external callers.

## 19. Testing end-to-end correlation

Tests should not only verify that an ID appears in a single log line; they must confirm it survives fan-out, queues, retries, and adapters.

**Ingress tests:**

- An event without a correlation ID is assigned a new ID.
- An event from upstream with a valid ID is preserved according to policy.
- Overly long IDs or IDs containing control characters are rejected or sanitized.
- Event and outbox persist the same correlation ID in a single transaction.

**Fan-out tests:**

- One event creates multiple deliveries with the same correlation ID and event ID.
- Each delivery has its own delivery ID.
- Workspace/recipient context does not leak across deliveries.

**Async propagation tests:**

- Queue messages contain the correlation ID and trace context.
- Consumers restore the correct correlation ID after a restart.
- MDC is restored/cleared after a task so context does not leak to the next task.
- Trace context is extracted and creates appropriate child spans or links.

**Retry/Slack adapter tests:**

- Each attempt has a new attempt ID while correlation/delivery IDs remain unchanged.
- HTTP 429 logs error class and `Retry-After` along with the correlation ID.
- The Slack request ID response header is saved if captured by the adapter.
- Timeouts produce an `UNKNOWN` state and remain queryable by correlation ID.
- Tokens, webhook URLs, and raw payloads do not appear in logs.

**Observability tests:**

- All events/deliveries/attempts can be found with a single correlation ID.
- Metrics do not use high-cardinality IDs as labels.
- Traces and logs contain consistent fields and can be linked together.

| Scenario | Expected result |
|---|---|
| An event fans out to three channels | One correlation ID, three delivery IDs |
| A delivery retries twice | One delivery ID, three distinct attempt IDs if executed three times |
| Worker restarts and resumes processing | Correlation ID is restored from the durable message |
| Slack returns 429 | Retry log carries the same correlation ID and delivery ID |
| Slack response includes a request ID | Request ID is saved on the corresponding attempt |
| Two tasks share a thread pool | One task's MDC does not leak into the other task |
| Invalid correlation ID from client | Not used directly as an access key |
| Metrics emitted for many events | Cardinality remains controlled |

## 20. Summary example: tracing a payment alert

The payment system emits `PaymentFailed` for transaction `PAY-4821`. Ingress creates `correlation_id=cor-91`, `event_id=evt-4821`, and persists the event and outbox in the same transaction. The publisher sends the job to the broker with the correlation ID and W3C trace context.

The worker reads the job, extracts the trace context, and fans out into deliveries `del-payments` and `del-support`. Both deliveries keep `cor-91` and `evt-4821`. The payments worker calls `chat.postMessage` successfully. The support worker calls Slack, receives HTTP 429, records attempt `att-support-1` along with the Slack request ID if available, and schedules a retry.

When the retry runs, the worker creates a new span and `attempt_id=att-support-2`, while keeping `correlation_id=cor-91` and `delivery_id=del-support`. Slack returns `ok: true`; the support delivery is marked `SENT`. The delivery record preserves the history of both attempts, and logs can be queried together via `cor-91`.

If an operator needs to investigate, they search by correlation ID to see the source event and both recipients. They open the trace to inspect processing times, filter by delivery ID to see the retry history, and use the Slack request ID from the first attempt if they need to cross-check with Slack. There is no need to search by message content or put IDs into metric labels.

A correlation ID delivers value when generated once, persisted durably, and propagated across every asynchronous boundary. Combining it with event ID, delivery ID, attempt ID, trace/span ID, and Slack request ID enables Java/Spring applications to trace both the business flow and individual requests, even across multi-channel fan-out, retries, worker restarts, or DLQ replays.
