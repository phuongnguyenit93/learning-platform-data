# Trace Context Propagation Across HTTP, RPC, and Messages

A request in a microservices system rarely runs inside a single process. It may travel from an API Gateway to a service over HTTP, call another service over gRPC, and then publish an event to Kafka or RabbitMQ for a worker to process. Each component can emit logs and spans, but if **trace context** is not passed across network and asynchronous boundaries, observability data splits into disconnected fragments.

**Trace context propagation** is the mechanism for passing execution-chain identification from sender to receiver. The receiver uses that information to create spans causally linked to upstream work, allowing the trace to show the end-to-end path.

This lesson focuses on modeling and propagating context consistently across **HTTP, RPC, and message brokers**, including cases where a message is processed long after the initial request has finished.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish traces, spans, span context, baggage, correlation IDs, and transport metadata.
2. Explain the difference between **creating a span** and **propagating span context**.
3. Describe `inject` on the sender side and `extract` on the receiver side for HTTP, RPC, and message headers.
4. Use the W3C Trace Context format and understand the purpose of `traceparent`, `tracestate`, and `baggage`.
5. Choose **parent–child** relationships or **span links** appropriately for synchronous paths, single messages, batches, and fan-in.
6. Identify where context is lost across executors, reactive pipelines, retries, gateways, proxies, and queues.
7. Verify trace continuity using real requests, a trace viewer, and logs carrying trace IDs.

## 2. Why Creating Spans in Each Service Is Not Enough

Consider an e-commerce system:

~~~text
Client
  |
  | HTTP POST /orders
  v
API Gateway
  |
  | HTTP
  v
Order Service
  | \
  |  \ gRPC CheckStock
  |   v
  |  Inventory Service
  |
  | publish "OrderCreated"
  v
Message Broker
  |
  | deliver (possibly seconds later)
  v
Notification Worker
  |
  | HTTP
  v
Email Provider
~~~

If every component starts a brand-new trace, the tracing UI shows four disconnected traces:

~~~text
Trace A: Gateway -> Order Service
Trace B: Inventory Service
Trace C: Broker producer
Trace D: Notification Worker -> Email Provider
~~~

They may share the same business order ID, yet execution relationships cannot be inferred directly from trace structure. When propagation works, steps can be linked like this:

~~~text
Trace T
  Gateway SERVER span
    Order Service SERVER span
      Inventory gRPC CLIENT span
        Inventory gRPC SERVER span
      OrderCreated PRODUCER span
        Notification CONSUMER span
          Email HTTP CLIENT span
~~~

This diagram illustrates **consumer as child of producer** when there is a single message and clear causal relationship. For independent async workflows, multiple sources, or batches, a more accurate model may be a **separate trace with a span link** pointing to the message's span context. Related work does not strictly have to share a single `traceId` to be connected: distinct traces can still be linked via span links and business keys.

Key point: propagation carries **context to build relationships**, while collectors/exporters transport **telemetry data** to the observability backend. These two responsibilities are independent.

## 3. Core Concepts

| Concept | Role | Example |
|---|---|---|
| **Trace** | Structure describing related operations in an execution flow. | Creating an order and publishing an event. |
| **Trace ID** | 128-bit identifier for a trace; spans in the same trace share the same trace ID. | `4bf92f3577b34da6a3ce929d0e0e4736` |
| **Span** | Unit of work with name, timing, attributes, status, and relationships. | `POST /orders`, `grpc.Inventory/CheckStock`. |
| **Span ID** | 64-bit identifier for a span within a trace. | `00f067aa0ba902b7` |
| **Parent span** | The span from which the current span originates in a parent–child model. | A service `SERVER` span is a child of an HTTP `CLIENT` span. |
| **Span context** | Information sufficient to reference a span across process boundaries: trace ID, span ID, flags, and trace state. | Context extracted from HTTP headers. |
| **Propagation** | Writing context into a carrier on the sender side and restoring it on the receiver side. | Headers, gRPC metadata, message headers. |
| **Baggage** | Key–value metadata propagated with a request; not equivalent to span attributes. | `deployment.region=apac` when permitted. |
| **Span link** | Reference from the current span to another span context without forcing a parent relationship. | A batch worker processing 10 messages from multiple traces. |
| **Correlation ID** | Application-level linking identifier; can coexist with tracing. | `orderId`, `requestId`. |

A span typically has a `SpanKind` such as `SERVER`, `CLIENT`, `PRODUCER`, `CONSUMER`, or `INTERNAL`. Span kind describes role rather than creating relationships automatically: relationships come from propagated context and how spans are created.

### How Does Trace Context Differ from Log Context?

- Trace context identifies traces/spans and carries data for propagation.
- Logging context such as SLF4J MDC helps include `trace_id` and `span_id` on each log line.
- MDC is merely process-local log storage; **copying MDC to another thread does not replace trace context propagation**.
- A business correlation ID can outlive a single trace—for example, `orderId` connecting workflows that run on different days—acting as a complementary investigation key.

## 4. General Model: Inject, Transport, Extract, and Create Span

Regardless of transport, a directed call involves four steps:

~~~text
Sender
  1. Have a current Context containing a valid SpanContext.
  2. Create a CLIENT or PRODUCER span for the send (if appropriate).
  3. INJECT the active context into the carrier.
  4. Send the HTTP request / RPC / message.

Transport
  5. Carry the headers/metadata to the destination.

Receiver
  6. EXTRACT context from the carrier.
  7. Create a SERVER or CONSUMER span, choosing parent or link per semantics.
  8. Activate the span's context while executing business logic.
  9. End the span, record errors/status, and export telemetry if configured.
~~~

**Inject** means writing context fields into a carrier, such as HTTP headers or record headers. **Extract** means reading those fields, validating them, and constructing a context usable as a parent or link for new work.

Practical rules:

- On the sender side, inject **after the span representing the outbound call is active**; do not inject a stale parent context if you want to represent the hop accurately.
- On the receiver side, extract before creating the `SERVER`/`CONSUMER` span and keep the extracted context scoped to execution.
- Instrumentation libraries can handle this automatically via interceptors/middleware. Do not layer manual inject/extract logic onto the same point without understanding existing mechanisms, or you risk duplicate spans or wrong parents.
- Ending a span or invoking an exporter does not automatically send context to the next service; propagation must still be configured explicitly.

## 5. The W3C Trace Context Standard

The standard format for HTTP trace context is **W3C Trace Context**, with two primary fields:

- `traceparent`: contains format version, trace ID, sender span ID, and trace flags.
- `tracestate`: carries vendor- or tracing-system-specific state for interoperability; may be absent.

Example HTTP request:

~~~http
GET /inventory/items/42 HTTP/1.1
Host: inventory.internal
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: acme=route1
~~~

Structure of `traceparent` version `00`:

~~~text
00 - 4bf92f3577b34da6a3ce929d0e0e4736 - 00f067aa0ba902b7 - 01
│                 │                         │              │
│                 │                         │              └─ trace flags
│                 │                         └──────────────── sender span ID
│                 └────────────────────────────────────────── trace ID (16 bytes)
└──────────────────────────────────────────────────────────── version
~~~

- `00` is the format version, not a system ID.
- Trace ID consists of 32 hex characters (128-bit); invalid if all zeros.
- Parent ID in the header consists of 16 hex characters (64-bit); invalid if all zeros. It represents the sender span used by the receiver as a **remote parent**.
- Trace flags consist of 2 hex characters; low bit `01` indicates the `sampled` flag. The sampled flag **does not guarantee** span data was ultimately exported or stored in the backend.
- `tracestate` is not a place for arbitrary business data; its format and size are constrained by the standard.

Fields on the wire change per hop: **trace ID stays the same** when continuing a trace via parent–child, whereas **parent ID changes** to the span of each outbound hop. Therefore, do not copy an inbound `traceparent` verbatim to every downstream call when creating new `CLIENT` spans.

### Baggage Is a Separate Field

W3C Baggage uses the `baggage` header, for example:

~~~http
baggage: rollout.group=canary,region=apac
~~~

Baggage allows carrying small amounts of application-level context across hops, but it can spread widely and reach third parties if instrumentation is uncontrolled. Baggage does **not automatically** become span attributes and is not a secure channel. Never put access tokens, cookies, personal data, payment details, message bodies, or customer data into baggage. Bound keys, sizes, propagation scope, and trust at ingress.

## 6. Propagation Over HTTP

A synchronous request typically crosses three layers: inbound HTTP server, application, and outbound HTTP client.

### 6.1. At the HTTP Server

Middleware or server instrumentation should:

1. Read valid `traceparent`/`tracestate` from incoming headers (if present).
2. Create a `SERVER` span with the extracted remote parent; if no valid context exists, start a new trace.
3. Activate the span for the request scope; spans in handlers, repositories, and downstream clients become children when inheriting context properly.
4. Record HTTP status, errors, and duration; end the span when request processing completes.

Do not use incoming `traceId` as proof of user identity. Callers can forge or modify these headers; treat them as untrusted observability data per gateway policy.

### 6.2. At the HTTP Client

Before an outbound call:

1. Create a `CLIENT` span, or let HTTP instrumentation do so.
2. Inject the `CLIENT` span's context into request headers.
3. Execute the network call.
4. Record status, exceptions, and duration; end the span whether the call succeeds or fails.

The receiver creates a new `SERVER` span whose parent is the sender's `CLIENT` span. Both spans share the same trace ID when continuing a trace.

~~~text
Order Service
  SERVER span: POST /orders
    CLIENT span: GET /inventory  --------- HTTP headers -------->
                                                 Inventory Service
                                                   SERVER span: GET /inventory
                                                     INTERNAL span: queryStock
~~~

### 6.3. Which Intermediaries Must Be Observed?

- **API Gateway, CDN, ingress, load balancer:** may create their own `SERVER`/`CLIENT` spans, start new traces, or filter headers.
- **Proxies and service meshes:** verify forwarding of `traceparent` and `tracestate`; route timeouts/retries may spawn multiple downstream attempts.
- **Different HTTP clients:** WebClient, RestClient, Feign, Java `HttpClient`, and OkHttp have different instrumentation hooks; configure once in a centralized place.
- **Gateways to external services:** decide whether to propagate trace headers based on trust and privacy policies. Trace context can leak internal topology metadata; never forward internal baggage externally by default.

A failed request should still produce a complete trace; propagation and error handling are separate responsibilities. Attach error status/exceptions to spans rather than losing context when an exception is thrown.

## 7. Propagation Over RPC, Especially gRPC

RPCs are procedure calls between services, yet tracing still requires **inject on client → metadata transport → extract on server**. In gRPC, the standard carrier is metadata, and interceptors are usually the right place for propagation:

~~~text
Order Service
  gRPC client interceptor
     -> create CLIENT span
     -> inject context into gRPC metadata
     -> call CheckStock(request)
                 |
                 v
         Inventory gRPC server interceptor
           -> extract context from metadata
           -> create SERVER span with remote parent
           -> activate context
           -> run handler
~~~

Logically, W3C fields appear as text metadata keys like `traceparent` and `tracestate` when both sides agree on the propagator. Some stacks support custom formats; never assume every gRPC client/server or tracing library defaults to the same format. **Propagator compatibility must be verified on both sides.**

Key considerations:

- gRPC metadata has strict key, encoding, and size rules; never dump arbitrary HTTP request headers blindly into RPC metadata.
- gRPC deadlines and trace context are separate concepts. Trace propagation does not propagate business deadlines, nor vice versa.
- Unary RPCs have a single request/response, fitting `CLIENT`–`SERVER` easily. Streaming RPCs send many messages over one stream; decide which span wraps the stream and whether per-message spans/events are needed without creating unbounded spans.
- Retries in gRPC clients or meshes can produce multiple attempts. Instrumentation should distinguish the logical RPC from individual attempts if retry analysis is required.
- Server interceptors must activate and close scopes safely so request A's context does not leak to request B on reused threads.

Do not write custom interceptors when a Java agent or framework instrumentation already creates accurate spans; verify tracing through a real RPC call first.

## 8. Propagation Over Message Brokers

Messaging differs from HTTP/RPC because **producer and consumer do not necessarily run concurrently**. A broker may store messages for minutes, redeliver them, fan out to multiple consumers, or batch them. Even so, each message can carry span context in metadata:

~~~text
Order Service
  PRODUCER span: publish OrderCreated
     ├─ payload: {orderId, ...}
     └─ headers:
          traceparent = ...
          tracestate  = ...
          baggage     = ... (if permitted)
                    |
                    v
               Kafka / RabbitMQ
                    |
                    v
Notification Worker
  extract(headers)
  CONSUMER span: process OrderCreated
    INTERNAL span: render template
    CLIENT span: send email
~~~

**Do not embed trace context inside the business payload if the broker already supports metadata headers** and both producer and consumer support them. Payloads should follow business schemas; tracing metadata has a different lifecycle and policy than business data.

### 8.1. What Does the Producer Do?

- Create a `PRODUCER` span for the publish action (or rely on built-in instrumentation).
- Inject context when constructing the message while the `PRODUCER` span is active.
- Write trace context into **each record/message's headers**.
- End the producer span at the milestone matching the send contract (e.g., broker acknowledgment), without waiting for consumer processing to finish.
- On send retries, manage broker idempotency and avoid mistaking each send attempt for a new business event.

In Kafka, headers attach to each record. In RabbitMQ/AMQP, application headers reside in message properties. Concrete APIs differ, but the semantic steps are identical.

### 8.2. What Does the Consumer Do?

- Read headers **from the specific message being processed**.
- Extract context and choose parent or link for the `CONSUMER`/processing span.
- Activate context during processing, including outbound HTTP/RPC calls and downstream `PRODUCER` spans.
- Record exceptions, retries, rejections/dead-lettering, and end the span before releasing the scope.
- Acknowledge the message according to business and broker requirements; ack does not automatically mean trace completion.

If a message lacks headers or has invalid context, the consumer still processes it according to business logic, typically starting a new trace and emitting a metric for lost propagation.

### 8.3. Redelivery and Retries

A redelivered message is not an HTTP request re-executed from scratch. Two consumption attempts may share:

- The same message ID and the same producer trace context.
- Two separate `CONSUMER` spans, each representing one delivery/processing attempt.
- Different receipt times, retry reasons, and success statuses.

Never use trace IDs for duplicate suppression. Idempotency and deduplication require business/message IDs paired with durable processing state. Traces provide observability, not data correctness.

## 9. Choosing Parent–Child vs. Span Link

These two relationship types are the most frequently misused in message-driven systems.

### Parent–Child

Use when an operation directly continues the work of **one unambiguous parent context**.

Examples: HTTP client → HTTP server; gRPC client → gRPC server; single producer message → consumer process when you choose to stitch traces and there is a single source.

~~~text
Trace 1
  create order
    publish order-created
      consume order-created
        send email
~~~

Advantage: the trace UI displays the execution chain within a single trace, making linear analysis convenient. Consider trace length and retention/sampling limits if messages are processed much later.

### Span Link

Use when there are **multiple causes**, when work starts as an independent trace, or when picking a single upstream parent would be misleading.

Example of a batch consumer processing three messages from three producers:

~~~text
Trace A: Producer A ----\
Trace B: Producer B -----+----> Trace D: batch processing span
Trace C: Producer C ----/                (3 links)
~~~

A span has **one parent** but can have **many links**. Choosing Producer A as the parent of the entire batch obscures the fact that B and C also caused the batch. Links represent all relationships accurately without forcing separate traces into one tree.

Comparison:

| Case | Suggested Relationship | Reason |
|---|---|---|
| HTTP request calling another service | Parent–child | Synchronous call with a clear remote parent. |
| Unary gRPC call | Parent–child | One RPC request corresponds to one parent. |
| Consumer processing a single message | Parent–child **or** link per instrumentation strategy | Direct relationship; weigh async trace stitching strategy. |
| Batch of multiple messages | Links to each message context | Multiple causes produced a single batch. |
| New workflow triggered by an event hours earlier | New trace + link is usually appropriate | Independent observability lifecycle while preserving causality. |
| One HTTP request publishing multiple events | Each `PRODUCER` span has the current parent | Multiple branches originating from one task. |
| Retry processing the same message | Separate attempt spans; source context may be linked | Separates attempts while preserving root cause. |

**There is no absolute rule that every consumer must be a child of its producer.** Choose based on semantic conventions, instrumentation in use, and what you need to observe. For batches, create links **at span creation time** so samplers can consider link metadata when making sampling decisions if supported.

## 10. Java/OpenTelemetry: Transport-Independent Inject and Extract

OpenTelemetry Java provides APIs for `Context`, `Span`, and `TextMapPropagator`. The example below uses a `Map<String, String>` as an illustrative carrier; for real HTTP/gRPC/message brokers, provide adapters reading/writing transport headers/metadata.

The example assumes the project has configured an OpenTelemetry SDK and propagator (via Java agent or application configuration). Without an SDK configured, the API runs as a no-op and produces no observable traces.

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapPropagator;

import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

public final class MessageTracePropagation {
    private static final OpenTelemetry OTEL =
            GlobalOpenTelemetry.get();

    private static final Tracer TRACER =
            OTEL.getTracer("example.message-worker");

    private static final TextMapPropagator PROPAGATOR =
            OTEL.getPropagators().getTextMapPropagator();

    private static final TextMapGetter<Map<String, String>> GETTER =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(Map<String, String> carrier) {
                    return carrier.keySet();
                }

                @Override
                public String get(Map<String, String> carrier, String key) {
                    if (carrier == null) {
                        return null;
                    }
                    for (Map.Entry<String, String> entry : carrier.entrySet()) {
                        if (entry.getKey().equalsIgnoreCase(key)) {
                            return entry.getValue();
                        }
                    }
                    return null;
                }
            };

    // Call after the producer span has been made current.
    public static Map<String, String> headersForPublish() {
        Map<String, String> headers = new HashMap<>();
        PROPAGATOR.inject(Context.current(), headers, Map::put);
        return headers;
    }

    // Call within the scope of receiving/handling a specific message.
    public static void processMessage(
            Map<String, String> receivedHeaders,
            Runnable businessHandler) {

        Context remoteParent = PROPAGATOR.extract(
                Context.root(),
                receivedHeaders,
                GETTER
        );

        Span consumerSpan = TRACER.spanBuilder("message.process")
                .setSpanKind(SpanKind.CONSUMER)
                .setParent(remoteParent)
                .startSpan();

        // Use remoteParent.with(span) to preserve other extracted context items.
        try (Scope scope = remoteParent.with(consumerSpan).makeCurrent()) {
            businessHandler.run();
        } catch (RuntimeException ex) {
            consumerSpan.recordException(ex);
            consumerSpan.setStatus(StatusCode.ERROR);
            throw ex;
        } finally {
            consumerSpan.end();
        }
    }
}
~~~

To show the full producer flow, the call sequence should be:

~~~java
Span producerSpan = TRACER.spanBuilder("order-created.publish")
        .setSpanKind(SpanKind.PRODUCER)
        .startSpan();

try (Scope scope = producerSpan.makeCurrent()) {
    Map<String, String> headers = headersForPublish();
    // brokerClient.publish(payload, headers);
} finally {
    producerSpan.end();
}
~~~

In this abbreviated producer snippet, `TRACER` and `headersForPublish` are declared in the illustrative class above; in real code, call them through the class or keep them in the same scope. For async send APIs, tie span ending to completion of the send operation; the snippet intentionally illustrates only the **span → inject → publish** order.

Design points to remember:

- `Context.root()` prevents accidentally inheriting an unrelated active context left on the consumer thread.
- `setParent(remoteParent)` sets the parent span from incoming headers. If no valid remote span exists, instrumentation may start a new trace per policy.
- `remoteParent.with(consumerSpan).makeCurrent()` places the consumer span into the extracted context, preserving relevant context entries such as baggage.
- `Scope` must be closed via `try-with-resources`, especially in thread pools.
- `TextMapPropagator` fits text carriers; binary gRPC metadata, byte-array message headers, or custom transports may require different adapters/codecs.
- If a workflow wants a **new trace + link** instead of parent–child, build a root span per the API and attach a `SpanLink` using the extracted context at span creation; do not use `setParent` verbatim.

The example omits exporter, sampler, authentication, and broker adapter setup. In Spring Boot applications, you can rely on auto-instrumentation and add business spans where needed; the most important step is verifying context crosses real boundaries.

## 11. Context Across Thread Pools and In-Service Async Processing

Network propagation may work while context is still lost **before sending** if execution switches threads.

Example:

~~~java
// Risk: the task will run later on a different thread.
executor.submit(() -> callInventory());
~~~

Many systems store the current context in thread-local storage or an equivalent mechanism. Tasks in an executor do not automatically share the request thread's active span. If `callInventory()` starts a `CLIENT` span from an empty context, it may start a brand-new trace.

Illustrative pattern with OpenTelemetry Context:

~~~java
Context captured = Context.current();

executor.submit(() -> {
    try (Scope ignored = captured.makeCurrent()) {
        callInventory();
    }
});
~~~

Some libraries provide `Context.taskWrapping(executor)` or executor instrumentation to capture/restore context automatically. Pick one consistent approach; avoid double-wrapping when auto-instrumentation already handles it.

In Reactor/WebFlux, Kotlin coroutines, or reactive streams, threads can change frequently; never assume a thread-local survives an entire pipeline. Use framework-appropriate context propagation integrations and test across `publishOn`, `subscribeOn`, callbacks, and scheduled tasks.

Special reminders:

- **Capture context at scheduling time**, not when the task later starts running.
- **Close scopes** even if the task throws an exception, times out, or is cancelled.
- **Never store `Context` in a singleton** shared across requests; that easily mixes traces from two customers.
- **Do not only copy MDC**—MDC puts IDs in logs but does not set the proper parent for outbound spans.
- **Do not artificially stitch traces** for background jobs that happen to run on the same thread; there must be real causal context.

## 12. Tracing When a Request Emits an Event and Returns

An HTTP request may return `202 Accepted` after writing a message to a broker. A consumer processes it 30 seconds or several minutes later.

~~~text
T=0 ms:    POST /exports
T=75 ms:   HTTP returns 202 + jobId
T=4 s:     Consumer receives message
T=25 s:    Export finishes and writes to object storage
~~~

With parent–child, the consumer span can start after the parent HTTP span has ended; **a child span does not have to fall strictly inside its parent span's duration** to have a causal relationship. However, the trace backend UI, sampling, and retention must support late-arriving spans.

For very long-running processing or workflows with many independent jobs/retries, creating a separate trace for the job and linking to the message producer often reflects the lifecycle better. For end-to-end investigation, include controlled `jobId` or `orderId` in logs/attributes and support querying by business key.

**Business data** such as order ID and message ID are the source of truth for work semantics; **`trace_id`** is strictly an observability key. Never use trace context as the sole durable record to reconstruct workflow state or enforce idempotency.

## 13. Fan-Out, Fan-In, and Batch Processing

### Fan-Out: One Request Calling Multiple Downstreams

~~~text
Order Service SERVER span
  |---- Inventory CLIENT span -> Inventory SERVER span
  |---- Pricing CLIENT span   -> Pricing SERVER span
  └---- Fraud CLIENT span     -> Fraud SERVER span
~~~

The three calls may run in parallel. They share the same trace ID, while each `CLIENT` span has its own span ID and each receiver creates a `SERVER` span with the corresponding remote parent. Timeline ordering and parent relationships pinpoint the slow branch without manually stitching logs.

### Fan-Out: One Event to Multiple Subscribers

~~~text
PRODUCER span: OrderCreated
  |---- Email CONSUMER span
  |---- Analytics CONSUMER span
  └---- Loyalty CONSUMER span
~~~

Each subscriber runs independently and can choose parent–child or links per policy; never share **one `CONSUMER` span** across separate processes. If consumers are independent and long-running, links are often clearer.

### Fan-In: Aggregating Multiple Messages into a Batch

~~~text
Producer of A ----\
Producer of B -----+--> Batch process span
Producer of C ----/        link(A), link(B), link(C)
~~~

The system must distinguish:

- How many records are in the batch.
- Which trace each record originated from.
- Whether the batch span is a root span or a child of a worker scheduler span.
- How many links are retained within SDK/backend limits.
- On partial failure, which records are retried and which succeeded.

When using default instrumentation, check each library's semantics rather than guessing from span names. A batch-processing span may have a completely different parent/link structure than a single-record consumer.

## 14. Sampling and Propagation: Why Spans May Still Be Missing

A trace may appear incomplete in the UI even when headers are propagated properly.

**Head-based sampling** decides early whether to sample, usually based on context metadata; downstreams typically respect the sampled flag, requiring a consistent policy. **Tail-based sampling** decides after the collector observes more spans and can retain traces with errors or high latency depending on configuration.

Common reasons for missing traces/spans:

1. **Propagation failure:** receiver failed to extract, or a proxy/broker stripped carriers.
2. **Span not created:** library has not instrumented the HTTP/gRPC/broker client/server in use.
3. **Context lost across thread/reactive boundary:** outbound spans start a new trace.
4. **Sampling drop:** one or more spans were not recorded or exported.
5. **Exporter/collector failure:** full buffers, overload, network disruption, or backend rejection.
6. **Late-arriving spans:** consumer ran after the request, so the backend/UI has not yet received all spans.
7. **Misread relationships:** separate traces are connected via links, while the UI view only displays parent–child.

Do not assume propagation is broken merely because a span is missing in a sampled trace. Verify carriers in a safe test environment, inspect active/extracted span context, and check collector configuration before rewriting middleware.

## 15. Security, Privacy, and Trust Boundaries

Trace context arriving over the network is **sender-supplied data**, not authentication.

- Never use `traceId`, `spanId`, `baggage`, or `tracestate` to grant permissions, authenticate requests, or identify a trusted tenant.
- At ingress, decide whether to accept incoming trace context or start a new trace per policy; safely handle malformed, oversized, or excessive header fields.
- Never put secrets, personal data, access tokens, cookies, request bodies, or payment info into baggage or trace attributes.
- When crossing organizational boundaries, audit metadata forwarding: you may need to strip baggage, filter `tracestate`, or start a fresh trace while keeping an appropriate internal link.
- Enforce limits on header size and attribute/link counts; avoid relying on high-cardinality keys as metric labels.
- Never log all incoming headers when debugging propagation in production, as headers often contain sensitive credentials.
- If tenant-level observability is required, use normalized/anonymized attributes under policy rather than trusting tenant values from unauthenticated headers.

The purpose of propagation is to reveal causal relationships without turning the telemetry system into an arbitrary data bus between services.

## 16. Rollout Strategy on Spring Boot / Microservices

A controlled rollout plan:

**Step 1 — Pick a common standard.** Standardize on W3C Trace Context for text headers; define when baggage is propagated and exceptions at external boundaries.

**Step 2 — Choose the instrumentation stack.** For Java/Spring Boot, evaluate the OpenTelemetry Java agent or built-in observability/instrumentation. Every service must configure exporters, resource attributes, and meaningful service names. Avoid duplicate spans from running overlapping instrumentation layers.

**Step 3 — Hook inbound paths.** Server instrumentation must extract context at HTTP controllers and gRPC servers; consumers must extract metadata from every message.

**Step 4 — Hook outbound paths.** HTTP/gRPC client instrumentation must inject context; broker producers must inject into record/message headers. Do not instrument only controllers and forget outbound clients.

**Step 5 — Handle async boundaries.** Executors, scheduled tasks, reactive frameworks, callbacks, and message workers must capture/restore context by design.

**Step 6 — Define parent/link rules for messaging.** Document single messages, batches, redelivery, long-running workflows, and fan-in. Ensure traces do not cross unintended business boundaries.

**Step 7 — Add correlation.** Logs include `trace_id`/`span_id`; useful business attributes such as `messaging.message.id` or `order.id` follow project conventions/policies. Do not assume every illustrative name is a mandatory OpenTelemetry semantic convention.

**Step 8 — Test on a live running system.** Send a request across at least one HTTP hop, one RPC hop, one message producer, and one consumer; verify the relationships rendered in the UI.

## 17. Designing Propagation Tests

| Scenario | What to Observe |
|---|---|
| HTTP A calls HTTP B | Trace ID is continuous; B's `SERVER` span links cleanly to A's `CLIENT` span. |
| HTTP B calls gRPC C | gRPC metadata carries context; C creates a `SERVER` span from the remote parent. |
| Producer sends one message | Record headers carry trace context without mixing in sensitive business data. |
| Consumer processes one message | Processing span has parent or link to the exact message context per chosen strategy. |
| Two messages from two traces form a batch | Batch span holds links to both contexts rather than falsely parenting to one message. |
| Message without context | Consumer still runs, starts a new trace if needed, and emits diagnostic metrics/logs. |
| Malformed/oversized context | Handler does not crash; validation and trust boundaries apply. |
| Request offloads to an executor | Spans created inside the task connect to the original request; scope is closed. |
| Retry or redelivery | Individual attempts, message ID, and processing outcomes are distinguishable. |
| Sampled trace or collector outage | Application keeps working; sampling/export loss is distinguishable from propagation failure. |
| Message arrives minutes later | Spans/links still show causality or backend limits are clearly understood. |

Run a practical end-to-end test:

1. Create a request with a unique test business ID.
2. Route through Gateway → Order (HTTP) → Inventory (gRPC).
3. Have Order publish an event to the broker, then have the worker consume it.
4. From the trace viewer, open the request's root span and verify HTTP `SERVER`, RPC `CLIENT`/`SERVER`, `PRODUCER`, and `CONSUMER` spans.
5. If the consumer is in a separate trace, verify the link from its processing span to the producer's span context.
6. Cross-check logs in every service by `trace_id` and business ID—do not only check that text appears in logs.
7. Inject errors/latency in Inventory or the consumer to confirm failing spans still link back to the right origin.

At the unit level, in-memory propagators/SDK test harnesses and map carriers can verify inject/extract. At the integration level, run at least one test across real network and broker transports (or equivalent testcontainers), since propagation frequently breaks in interceptors and adapters.

## 18. Diagnosing and Fixing Common Propagation Failures

### Failure 1: Every Service Appears as a Root Trace

**Symptom:** Gateway, Order, and Inventory each have different trace IDs with no parent/link relationship.

**Likely causes:** outbound failed to inject, server failed to extract, incompatible propagators, or middleware reset context. Test a short hop with a known carrier before inspecting the whole system.

### Failure 2: Trace Works Up to Order but Breaks at gRPC

**Likely causes:** only HTTP instrumentation is configured; gRPC interceptors are missing, use a different metadata format, or the RPC is invoked from a thread that lost context. Inspect the active context right before the gRPC call and the extracted context in handler tests.

### Failure 3: Trace Breaks at the Broker

**Likely causes:** producer injects into an application object instead of message headers; consumer drops headers during deserialization; batch processing fails to restore per-record context. Place adapters at record boundaries and choose parent vs. links intentionally.

### Failure 4: Two Unrelated Requests Merge Into One Trace

**Likely causes:** context stored in a singleton/static field, unclosed `Scope`, or shared mutable carrier across concurrent requests. Context must be scoped to each request/message, and scopes must be closed after every task.

### Failure 5: Logs Have `trace_id`, Yet the Trace UI Does Not Link Spans

**Likely causes:** MDC was copied without copying OpenTelemetry Context, or a shared correlation ID was sent while spans still have distinct trace IDs. Distinguish log metadata from an actual remote parent.

### Failure 6: Consumer Starts a New Trace Even Though Instrumentation Works

This is not always a bug. Check **span links**: a new trace properly linked to the producer may be the intended design for async/batch messages. Only change it if the desired causal link is missing.

### Failure 7: Context Exists, Yet Spans Are Missing

Check sampling, exporters, collectors, backend retention, and late-arriving spans. Propagation does not guarantee every span is stored.

## 19. Practice Exercise

A system has the following flow:

~~~text
POST /checkout
    |
    v
Checkout Service
    |-- gRPC -> Fraud Service
    |
    |-- publish PaymentRequested (message M1)
    v
Broker
    |
    v
Payment Worker
    |-- HTTP -> Payment Provider
    |-- publish PaymentCompleted (message M2)
    v
Reporting Consumer
~~~

Assume Checkout receives a valid `traceparent` from the Gateway, Fraud runs on a separate server, and Payment Worker processes M1 20 seconds later.

**Questions:**

1. Which carriers must context pass through?
2. If Fraud creates a new trace, which inject or extract point should you check first?
3. Must Payment Worker share the same trace ID as Checkout?
4. If Reporting Consumer processes a batch of M2 messages from 20 transactions, does parent–child or links express causality better?
5. Can `trace_id` replace an idempotency key for Payment Provider?
6. If logs have a request ID but spans are not linked in the trace viewer, which two context types must be distinguished?

**Self-check hints:**

- Carriers in order: incoming HTTP headers, gRPC metadata, headers of M1, outbound HTTP headers to Payment Provider (per trust policy), headers of M2, and batch metadata.
- For Fraud, check active context at the gRPC client and injection into metadata; then inspect server interceptor extraction and remote parent creation. Also check for thread switches.
- Payment Worker can continue the trace via parent–child, or start a new trace linked to M1's producer; the choice depends on your async tracing strategy.
- A batch of 20 messages has 20 causes; a batch processing span with links to each message context is usually clearer than picking one message as the parent.
- Trace ID does not guarantee per-transaction uniqueness or idempotency semantics; use a business-managed transaction key.
- Request/correlation IDs in logs differ from `SpanContext` propagated to establish parent/link relationships.

## 20. Key Takeaways

For traces to span microservices, every boundary must have **consistent ends**: the sender injects context into the carrier and the receiver extracts it before creating spans. For HTTP and unary RPC, parent–child relationships are usually direct. For single messages, batches, fan-in, and delayed workflows, explicitly choose parent–child or span links according to causality and lifecycle.

Propagation solves context linkage; overall observability quality also depends on instrumentation, scoping across async/thread boundaries, sampling, exporters, security policies, and tracing backend capabilities. When diagnosing issues, trace **trace ID, span ID, parent/links, and carriers at each hop** to pinpoint the exact break.
