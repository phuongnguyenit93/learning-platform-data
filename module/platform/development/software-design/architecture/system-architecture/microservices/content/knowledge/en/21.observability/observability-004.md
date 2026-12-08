# Analyzing Traces, Spans, and Request Critical Paths

## 1. Objectives

When a system moves from a monolith to Microservices, a single request may traverse an API Gateway, multiple services, caches, databases, message brokers, and external providers. If a user complains that checkout takes 3 seconds, individual service logs rarely provide the full answer: where were those 3 seconds spent, which service was waiting on which, were there retries, and optimizing which component will actually reduce end-to-end latency?

**Distributed tracing** tracks the execution flow of an operation across process and infrastructure boundaries. A **trace** describes the overall journey, a **span** represents a unit of work within that journey, and the **critical path** is the chain of dependencies that prevents the request from finishing earlier.

This lesson helps you:

- Read trace IDs, span IDs, parent spans, span kinds, durations, attributes, events, statuses, and links.
- Interpret waterfall timelines, call trees, and parallel calls.
- Distinguish total request duration from the duration of an RPC, database query, or queue wait.
- Identify the true blocking path (critical path) instead of blindly picking the longest span.
- Recognize retry storms, N+1 queries, excessive fan-out, queue lag, connection pool waits, lock contention, and instrumentation gaps.
- Analyze traces involving timeouts, propagated errors, sampling, clock skew, and asynchronous tasks.
- Correlate traces with logs, metrics, and SLOs to prioritize optimizations and verify impact.

The running example is a `POST /checkout` request, from the moment the user confirms the cart until the system creates the order.

## 2. What Is a Trace?

A **trace** is a collection of linked spans describing an operation, typically identified by a shared **trace ID**. A trace can span multiple services and include both successful and failed spans. A trace does not necessarily represent a single call: it can capture multiple RPCs, queries, and business processing steps.

Example architecture:

~~~text
Client
  |
  v
API Gateway --> Checkout Service
                    |
                    +----> User Service ----> PostgreSQL
                    |
                    +----> Inventory Service -> Cache -> Database
                    |
                    +----> Pricing Service ---> Cache
                    |
                    v
               Payment Service ---> Provider API
                    |
                    v
               Order Service -----> Database
                    |
                    v
                 HTTP 201
~~~

When every component propagates trace context properly, operators can look up one trace ID and inspect related operations instead of manually hunting through separate logs.

A trace ID is **not** an authentication token, nor does it prove the caller is authorized to view any resource. Access to observability data must be managed separately.

## 3. What Is a Span?

A **span** is a unit of work with a start time and an end time. Examples:

- Inbound HTTP request `POST /checkout`: `SERVER` span.
- Checkout Service calling Payment Service: `CLIENT` span.
- Payment Service receiving and handling the call: `SERVER` span.
- Pricing Service computing prices: `INTERNAL` span.
- Producer publishing a message to a queue: `PRODUCER` span.
- Consumer receiving and processing a message: `CONSUMER` span.

A span record typically contains:

| Field | Meaning | Example |
|---|---|---|
| `trace_id` | Trace identifier | `4bf92f...e4736` |
| `span_id` | Span identifier within the trace | `00f067...7b` |
| `parent_span_id` | Parent span, if any | `9ca88...21` |
| `name` | Stable operation name | `POST /checkout` |
| `kind` | `SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER` | `SERVER` |
| `start/end` | Execution timestamps | `10:00:00.100 → 10:00:00.350` |
| `duration` | `end - start` | `250 ms` |
| `attributes` | Structured attributes | `http.request.method`, `service.name` |
| `events` | Events occurring within the span | `retry.scheduled` |
| `status` | Status per tracing API | `UNSET`, `OK`, `ERROR` |
| `links` | References to span contexts outside parent–child | message source, fan-in |

### Parent and Child Spans

~~~text
checkout.request [SERVER]
  |
  +-- user.fetch [CLIENT]
  |     +-- user.fetch [SERVER]
  |            +-- db.get_user [CLIENT]
  |
  +-- payment.authorize [CLIENT]
        +-- payment.authorize [SERVER]
               +-- provider.charge [CLIENT]
~~~

A single RPC typically has a `CLIENT` span on the caller and a `SERVER` span on the callee. These are two perspectives on the same interaction, not evidence that a request was sent twice.

The parent–child relationship usually reflects **execution context**. It does not always imply the parent waits for the child to finish; in async workflows, a parent span may end after scheduling a child task.

## 4. Distinguishing Time Types

**Wall-clock duration** of a span is end time minus start time. That is not synonymous with CPU time. A long span may spend most of its time waiting on sockets, database connections, network, locks, or schedulers.

**Inclusive time** is the full duration of a span, including any child spans running inside it. **Exclusive/self time** in tracing tools usually refers to the time not covered by observed child spans; exact calculations vary by tool and overlap behavior.

**Queue wait** is the time a unit of work sits in a queue before a consumer starts executing it. **Service time** is the processing duration once served; boundaries and instrumentation must be clear enough to separate the two.

Example of a 600 ms parent with two parallel children:

~~~text
Parent:    [========================================] 600 ms
Child A:        [======================]             300 ms
Child B:           [==========================]       350 ms
~~~

If you add 300 + 350 = 650 ms and subtract from the 600 ms parent, you get a negative self time. That is wrong because the children overlap. To find parent time outside children, take the **union of child intervals** and measure the non-overlapping segments. Even the remaining time is not necessarily CPU: it could be uninstrumented work.

**Common mistake:** summing the durations of a parent and all its children as if they were sequential steps. That double-counts nested and overlapping spans.

## 5. Reading a Waterfall Timeline

A waterfall chart displays spans as horizontal bars along a shared time axis.

~~~text
ms         0      200      400      600      800     1000
           |--------|--------|--------|--------|--------|
checkout   [============================================]
auth         [===]
cart.read      [======]
inventory           [======================]
pricing             [=======]
profile             [==========]
payment                                    [============]
save.order                                               [==]
~~~

Bars starting further to the right began later. Bars starting at the same time and overlapping may represent parallel calls. A parent bar extending beyond its child bars may reflect overhead, business logic, or uninstrumented wait time.

Read a waterfall in order:

1. Select the **root span** and inspect duration, endpoint, service, and status.
2. Identify the main branches: which steps are sequential, and which run in parallel.
3. Inspect long spans near request completion and transitions between phases.
4. Check child errors, retries, wait times, and gaps.
5. Open attributes and events to see why a span stretched.
6. Compare against a fast trace on the same endpoint around the same time.
7. Cross-check metrics and logs before concluding the root cause.

Some tools order waterfall rows by call tree rather than strictly by start time. Always read timestamps and durations when visual bars make ordering unclear.

## 6. Critical Path: The Core Concept

The **critical path** is the chain of dependent work that determines when the request finishes. Shortening a step on this path can reduce total latency; shortening a step off this path while another branch still blocks will not change total latency.

The critical path is not simply:

- The single longest span in the trace.
- The sum of all span durations.
- The branch with the most spans.
- The longest parent–child chain if overlap and waiting relationships are ignored.

In distributed systems, you must understand **timing**, **dependency relationships**, **synchronization points**, and **wait intervals**.

### 6.1. Sequential Chain

~~~text
Validate        100 ms
Read cart       150 ms
Calculate       200 ms
Payment         650 ms
Persist order   100 ms
Response         50 ms
----------------------
Total         1,250 ms
~~~

If all six steps are strictly sequential with no overlap and no extra overhead, total time is 1,250 ms. Reducing Payment from 650 to 350 ms can lower latency to 950 ms.

In this case, the entire chain is the critical path.

### 6.2. Parallel Fan-Out / Fan-In

Suppose Inventory, Pricing, and Profile calls start at the same time. Payment runs only after **all three results** arrive.

~~~text
           +---- Inventory: 700 ms ----+
Checkout --+---- Pricing:   250 ms ----+--> Join --> Payment: 400 ms
           +---- Profile:   450 ms ----+
                                                 --> Save: 100 ms
~~~

Assuming no overhead:

~~~text
Total = max(700, 250, 450) + 400 + 100
      = 1,200 ms
~~~

Inventory is the critical branch in the parallel phase. Cutting Pricing from 250 to 50 ms does not improve total request time. Cutting Inventory from 700 to 400 ms makes Profile (450 ms) the new critical branch; total drops to about 950 ms.

**Bottleneck shifting after optimization** is normal. You cannot keep optimizing one branch forever without re-measuring the critical path.

### 6.3. Joins Do Not Always Wait for Everything

A system may need only the first successful response, a 2/3 quorum, or treat certain branches as optional.

~~~text
Replica A: 250 ms
Replica B: 600 ms
Replica C: 900 ms
~~~

If the response already has sufficient data from Replica A at 250 ms and remaining requests are properly cancelled, a 900 ms Replica C does not necessarily govern user latency. With a 2/3 quorum, completion depends on the second successful result and per-branch failures.

Raw span trees often omit join policies. Accurate analysis requires knowing business logic or emitting events marking "sufficient results received to proceed."

## 7. Step-by-Step Process for Finding the Critical Path from a Trace

### Step 1 — Define Request Scope

Record the root operation, route, service, version, environment, trace ID, start/end, duration, and outcome. If the root span is absent due to sampling/drops or an uninstrumented client, use auxiliary data to understand observability boundaries.

### Step 2 — Segment Processing Phases

Break the request into phases such as validate, read, fan-out, join, payment, persist, and response. Identify segments with clear start/end markers.

### Step 3 — Locate Wait Points

Inspect when the next phase begins. If Payment starts only after Inventory finishes, verify whether Checkout waited for all responses or just one. Identify which span or event actually **unblocks** the next step.

### Step 4 — Trace Backward from Request Completion

Walk backward from response end to the final work item that had to finish. At each join point, pick the branch whose completion determined when execution resumed. Continue back to root start. The resulting chain is a critical-path candidate.

### Step 5 — Avoid Double-Counting

If a parent span encloses child spans, do not add the parent duration onto the path. Break real time into local work, child work, waiting, and overhead; if data is insufficient, state explicitly that it is an estimate.

### Step 6 — Explain Long Durations

An 800 ms span might consist of 500 ms waiting on a DB pool, 100 ms executing SQL, and 200 ms network/serialization. Use attributes/events, metrics, logs, and child spans to drill deeper.

### Step 7 — Estimate Gains

If two parallel branches finish at 700 and 600 ms, speeding up the first saves at most 100 ms before the second becomes critical, holding everything else constant.

### Step 8 — Validate Across Multiple Requests

A single trace may reflect a cache miss, cold start, degraded instance, or transient anomaly. Inspect distributions across fast/slow requests, error/success outcomes, deployment versions, and regions before making changes.

## 8. Worked Example: A 1,800 ms Checkout

Given trace data:

| Span | Start (ms) | End (ms) | Duration (ms) | Role |
|---|---:|---:|---:|---|
| `checkout.request` | 0 | 1800 | 1800 | Root |
| `authenticate` | 20 | 100 | 80 | Local |
| `cart.read` | 120 | 280 | 160 | DB |
| `inventory.reserve` | 300 | 1050 | 750 | RPC |
| `price.calculate` | 300 | 520 | 220 | Parallel RPC |
| `shipping.quote` | 300 | 680 | 380 | Parallel RPC |
| `payment.authorize` | 1080 | 1640 | 560 | Post-join |
| `order.save` | 1660 | 1750 | 90 | Transaction |
| `response.encode` | 1750 | 1800 | 50 | Local |

Inventory/Pricing/Shipping run concurrently after `cart.read`. Payment starts after all three finish. Since Inventory finishes last, the critical path runs through:

~~~text
authenticate -> cart.read -> inventory.reserve
             -> payment.authorize -> order.save -> response.encode
~~~

The sum of durations on this path is 80 + 160 + 750 + 560 + 90 + 50 = 1,690 ms. There are **110 ms of gaps** in intervals 0–20, 100–120, 280–300, 1050–1080, and 1640–1660. These must be accounted for by overhead, scheduling, missing instrumentation, or other work—never ignore 110 ms merely because no child span exists.

Optimizing Shipping from 380 down to 100 ms leaves the total near 1,800 ms because Inventory is unchanged. Optimizing Inventory from 750 down to 300 ms makes Shipping (380 ms) the blocking branch; Payment can start around 710 ms instead of 1080 ms, bringing total duration close to 1,430 ms if everything else stays constant.

This shows how **end-to-end improvement potential** differs from the milliseconds shaved off a single component.

## 9. Reading `CLIENT` and `SERVER` Spans of an RPC

Suppose:

~~~text
Service A CLIENT span: [=======================] 400 ms
Service B SERVER span:    [=================]     300 ms
~~~

A `CLIENT` span may include connection acquisition, DNS/TLS, middleware, sending the request, waiting for the response, reading/deserializing, and retries. A `SERVER` span typically measures processing inside the receiving service, depending on instrumentation.

If `CLIENT` is 800 ms while `SERVER` is only 50 ms, do not automatically conclude the network took 750 ms. Possible causes include:

- Waiting on a connection pool before sending the request.
- Multiple retries wrapped inside a single `CLIENT` span covering all attempts.
- A proxy or load balancer queuing the request.
- Large request/response payloads causing serialization or streaming delays.
- Clock skew between hosts.
- The server span missing part of its processing time.
- Context propagation issues putting spans into separate traces.
- The client still waiting on a callback after the server already sent a response.

Inspect per-attempt timelines, pool acquisition times, proxy metrics, and logs on both ends before diagnosing.

## 10. Performance Patterns to Recognize

### 10.1. N+1 Queries

~~~text
orders.list
  db.list_orders        24 ms
  db.get_customer_1      8 ms
  db.get_customer_2      7 ms
  db.get_customer_3      9 ms
  ...
  db.get_customer_100    9 ms
~~~

Signature: many similar queries repeated per record. Individual queries are fast, yet cumulative latency is high. Consider batch fetching, purposeful JOINs, prefetching, DataLoader, or revising API boundaries. Check query plans and DB traffic as well to avoid overly wide JOINs.

### 10.2. Retries and Backoff

~~~text
inventory.attempt_1   120 ms --> 503
retry.wait            200 ms
inventory.attempt_2   140 ms --> 503
retry.wait            400 ms
inventory.attempt_3   130 ms --> 200
~~~

A parent span stretches due to repeated attempts and wait intervals. Add `retry.scheduled` events (`attempt`, `delay`) to explain gaps. Check bounded retries, jitter, deadlines, idempotency, and multi-layer retries when call amplification appears.

### 10.3. Connection Pool Wait

~~~text
db.acquire_connection   450 ms
db.query                 30 ms
~~~

Do not focus on tuning a 30 ms query when the request spent 450 ms waiting on the pool. Inspect pool active/idle/waiters, long-lived transactions, concurrency, and DB saturation.

### 10.4. Database Lock Contention

~~~text
db.update_order  800 ms
  lock.wait      700 ms
  statement       80 ms
~~~

If tracing does not instrument lock waits, use DB wait events, slow query logs, execution plans, or transaction metrics to pinpoint the cause.

### 10.5. Excessive Fan-Out

One request concurrently calls 80 dependencies. Summed child durations may reach tens of seconds while the root stays under one second because of overlap. The real risks are connection pool exhaustion, memory, CPU, queues, quotas, and higher failure probability. Check concurrency limits, batching, and result aggregation contracts.

### 10.6. Queue Lag

~~~text
message.produce        15 ms
queue.wait          8000 ms
message.consume      200 ms
~~~

HTTP may return `202` after 15 ms, yet users wait over 8 seconds to see results. Measure **business completion latency**, backlog, and message age as well—not only inbound HTTP latency.

### 10.7. Cold Starts and Cache Misses

Some slow traces appear on fresh instances right after deploy due to TLS setup, DB pool warmup, cache misses, or class loading. Compare by instance, version, and `cache.hit` to distinguish persistent system slowness from brief cold starts.

### 10.8. Instrumentation Gaps

A parent span takes 900 ms while its children account for only a tiny slice. Do not jump to blaming local CPU: it may be lock waits, GC, async tasks, scheduler delays, or missing instrumentation. Add a few meaningful business spans or events and re-measure.

## 11. Attributes, Events, Status, and Exceptions

A span has analytical value when it provides actionable context:

~~~text
Span payment.authorize
  attributes:
    payment.provider = provider-a
    retry.max_attempts = 3
    operation.type = authorization
  events:
    100 ms: provider.timeout
    120 ms: retry.scheduled (delay_ms=250)
    370 ms: retry.attempt (attempt=2)
    700 ms: provider.response (outcome=success)
~~~

Attributes store structured metadata; events mark points in time inside a span; exceptions can be recorded via instrumentation APIs; status provides high-level classification.

In OpenTelemetry, status is typically `UNSET`, `OK`, or `ERROR`. **`UNSET` does not automatically mean an error.** A failing child does not necessarily make the root fail if the application falls back or succeeds on retry. Conversely, a request failing outside instrumented boundaries may not be flagged properly. Always cross-check the final outcome.

Useful attributes include `service.name`, `service.version`, deployment environment, normalized HTTP route, `db.system`, `db.operation`, messaging destination, `error.type`, retry attempt, and `cache.hit`. Exact names depend on the semantic conventions in use; never hardcode assumptions across library versions.

Use stable span names:

~~~text
Good: GET /orders/{id}
Poor: GET /orders/123456789
~~~

Never use raw URLs containing PII or tokens as span names. Do not create spans for every line of code or hundreds of tiny operations unless they serve an operational goal.

## 12. Propagation: Stitching Traces Across Services

For spans across multiple services to belong to one trace, **trace context** must be propagated across network and asynchronous boundaries. Over HTTP, W3C Trace Context commonly uses `traceparent` and `tracestate`.

Example `traceparent`:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

It contains version, trace ID, parent span ID, and trace flags. This is tracing metadata, not a security credential.

Conceptual flow:

~~~text
Checkout Service:
  create CLIENT span
  inject trace context into request
             |
             v
Inventory Service:
  extract trace context
  create SERVER span linked to same trace
  create INTERNAL/CLIENT spans for sub-steps
~~~

If a service forgets to inject or extract, traces split into multiple roots/traces. With asynchronous executors or reactive pipelines, context can be lost across thread switches unless the runtime propagates it. Verify framework instrumentation and close scopes properly.

**Do not treat external trace context as trusted for security.** You may need to sanitize headers, limit header size, restrict baggage, and decide whether to continue or start a fresh trace at trust boundaries.

## 13. Async, Queues, Events, and Span Links

In messaging, a `PRODUCER` span typically records sending a message; a `CONSUMER` span records processing it. When a consumer processes a batch from multiple independent messages, picking a single parent distorts causality. **Span links** reference multiple span contexts without imposing an inaccurate parent–child relationship.

Example:

~~~text
Trace A: order.created PRODUCER ----\
                                     \ links
                                      >-- batch.process CONSUMER
                                     /
Trace B: order.updated PRODUCER ----/
~~~

On replay/redelivery, do not treat repeated deliveries of the same event as independent business actions. Attach message ID and attempt/redelivery state per security policy, and enforce idempotency in consumers.

If a saga spans several days, keeping a single root span open for days is rarely effective. Use multiple shorter traces linked via business correlation ID, job ID, and span links, while measuring business completion latency with dedicated metrics.

## 14. Sampling and Partial Traces

Not every request has its trace stored.

| Policy | How It Works | Impact |
|---|---|---|
| Always-on | Collect every trace | High ingestion and storage cost |
| Head-based | Decides sampling near request start | May miss rare errors or p99 |
| Parent-based | Follows sampling decision from parent | Keeps decisions consistent across branches |
| Tail-based | Waits for sufficient span data before deciding | Can prioritize errors/slow traces; requires buffering |
| Rule-based | Selects by endpoint, error, or business group | Biased if used directly to infer error rates |

**Never count the error ratio among tail-sampled traces and call it the system-wide error rate.** That sample may keep most errors while keeping only a small fraction of successes. Use properly instrumented counter/histogram metrics for SLIs/SLOs; use traces to diagnose specific cases.

Distinguish these causes:

- **Sampling:** the trace was not selected for storage.
- **Drop:** spans were lost due to SDK/collector queues, exporters, or quotas.
- **Broken propagation:** components created unlinked trace IDs.
- **Ingestion delay:** spans arrived late at the backend and may appear later.
- **Missing instrumentation:** code ran without creating spans.

When a trace appears "not to have called a dependency," you cannot be certain it was skipped without checking telemetry completeness.

## 15. Clock Skew and Cross-Host Timestamps

Spans across different machines use different clocks. Poor clock synchronization can make a `SERVER` span appear to start "before" the `CLIENT` sent the request, or a parent appear to end before its child in recorded data.

When encountering impossible timestamps:

1. Check whether the spans share the same host/clock domain.
2. Check NTP/time synchronization and system clock jumps.
3. Rely on causal relationships (request send/receive) and context rather than raw clock numbers alone.
4. Check whether your tracing tool applies clock-skew correction.
5. For single-operation durations internally, prefer monotonic clocks when supported by the SDK/runtime.

Critical path analysis depends on accurate wait relationships. A clean-looking waterfall built from skewed clocks can still mislead.

## 16. Dependency Graph Analysis

When work is modeled as a DAG (directed acyclic graph) where each node is a **task with its own duration** and edges represent completion dependencies, the critical path corresponds to the longest path on the DAG.

Example:

~~~text
                 +-- B: 300 ms --+
A: 100 ms -------+                +--> D: 200 ms
                 +-- C: 500 ms --+
~~~

B and C start after A; D waits for both B and C:

~~~text
earliestFinish(A) = 100
earliestFinish(B) = 100 + 300 = 400
earliestFinish(C) = 100 + 500 = 600
earliestFinish(D) = max(400,600) + 200 = 800
critical path = A -> C -> D
~~~

Formula:

~~~text
EF(v) = duration(v) + max(EF(u) for u predecessor of v)
EF(v) = duration(v) if v has no predecessors
~~~

Traverse in topological order, track the predecessor with the maximum `EF`, and backtrack from the terminal node.

**Do not apply this formula directly to a raw parent–child span tree**, because parents enclose children; treating parent duration as a separate node double-counts time. First decompose traces into non-overlapping work/wait intervals or a properly instrumented dependency DAG.

For example, a 620 ms parent contains 50 ms local compute, two parallel RPCs of 300/500 ms, and 70 ms local compute. The critical path may be 50 + 500 + 70 = 620 ms—do not add another 620 ms for the parent.

Without exact knowledge of join policies, scheduling, or dependency states, treat the result as a **conditional estimate**. Add instrumentation at fork/join milestones to reach firmer conclusions.

## 17. Connecting Traces, Metrics, and Logs

The three observability signals reinforce each other:

| Signal | Best-Answered Questions |
|---|---|
| Metrics | How slow or error-prone is the system, and are trends breaching SLOs? |
| Traces | Where did a specific request go, whom did it wait on, and which step failed? |
| Logs | When an error occurred, what detailed events, error codes, and diagnostic context were recorded? |

Investigation workflow:

~~~text
Alert: p95 /checkout rises
  |
  v
Metrics: confirm route, time, version, traffic, error rate
  |
  v
Pick an exemplar or relevant slow trace
  |
  v
Trace: inspect waterfall, critical path, retries, queue/DB waits
  |
  v
Logs + dependency metrics: confirm root cause
  |
  v
Fix -> re-measure SLIs and traces after deployment
~~~

Logs should carry `trace_id` and `span_id` whenever a span is active, enabling seamless pivoting between logs and traces. **Exemplars** can link a metric observation (such as a latency histogram bucket) to a representative trace; implementation details vary by platform.

A single very slow trace does not prove system-wide p95 degraded; use metric dashboards to measure the distribution and traces to explain the mechanism.

## 18. Java Example with the OpenTelemetry API

Auto-instrumentation creates spans for HTTP, JDBC, messaging, and many frameworks. For notable business steps like reserving inventory, you can add a manual `INTERNAL` span.

Minimal structured Java example:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class InventoryApplicationService {
    private final Tracer tracer;
    private final InventoryClient inventoryClient;

    public InventoryApplicationService(
            Tracer tracer,
            InventoryClient inventoryClient
    ) {
        this.tracer = tracer;
        this.inventoryClient = inventoryClient;
    }

    public ReservationResult reserve(String orderId) {
        Span span = tracer.spanBuilder("inventory.reserve-business")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("business.operation", "reserve");
            ReservationResult result = inventoryClient.reserve(orderId);
            span.addEvent("inventory.reservation.completed");
            return result;
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR, "reservation failed");
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

Here `InventoryClient` and `ReservationResult` are application types to be defined. `Tracer` must be supplied by the configured instrumentation/SDK. If the HTTP client is auto-instrumented, its outbound `CLIENT` span will automatically become a child of the current span.

Do not arbitrarily attach `orderId` or full payloads as span attributes. Those values may contain personal data or inflate cardinality and cost. Prefer operation names, business category codes, and approved attributes.

### 18.1. Context Propagation Across Thread Pools

A thread pool does not automatically carry context onto tasks. With the OpenTelemetry API, capture context and attach it inside the task:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context parentContext = Context.current();
executor.submit(() -> {
    try (Scope outer = parentContext.makeCurrent()) {
        Span span = tracer.spanBuilder("pricing.calculate").startSpan();
        try (Scope inner = span.makeCurrent()) {
            pricing.calculate();
        } finally {
            span.end();
        }
    }
});
~~~

This is a conceptual example requiring `executor`, `tracer`, `pricing`, and imports. When a framework provides context-aware executors or automatic instrumentation, prefer that standard mechanism to reduce cross-task trace contamination. Verify using real traces, especially in reactive runtimes.

### 18.2. Events for Business Milestones

A long span should record milestones useful for analysis:

~~~text
checkout.process
  event cart.loaded
  event fanout.started
  event pricing.finished
  event inventory.finished
  event dependencies.ready
  event payment.authorized
  event order.committed
~~~

The `dependencies.ready` event makes the join point explicit instead of forcing guesswork from waterfall bar alignments.

Do not turn every statement into a span or event; overly dense instrumentation harms performance, cardinality, and cost.

## 19. Interpreting Errors, Timeouts, and Cancellation

An error in a trace may be the **root cause**, a **propagated consequence**, or an **unsuccessful retry attempt inside an ultimately successful request**.

Example:

~~~text
checkout.request              ERROR
  payment.authorize CLIENT    ERROR, timeout
    payment.authorize SERVER  OK, processed successfully
  retry.wait                  200 ms
  payment.authorize CLIENT    ERROR, duplicate/conflict
~~~

The server may have committed the transaction while the response was lost on the wire. Retrying a payment command requires an idempotency key and status reconciliation—never interpret a timeout as proof the server did nothing.

If a client cancels a request, the backend may keep executing for a while unless cancellation is propagated. Traces should reflect cancellation accurately, while metrics track abandoned tasks, held connections, and side effects.

HTTP 4xx responses should not automatically be flagged as infrastructure errors: invalid client input may be an expected response. Error classification rules must align with SLI metrics and semantic conventions.

## 20. Incident Workflow When p99 Spikes

Suppose at 14:00, `/checkout` p99 rises from 1.2 seconds to 3.5 seconds while error rate barely moves.

**Step 1: Scope the incident.** Select environment, endpoint, traffic, service version, region, and recent deploy times; inspect p50/p95/p99, CPU, memory, saturation, and queue depth.

**Step 2: Pick representative traces.** Grab a few fast traces before 14:00 and slow traces afterward. Group by instance, cache hit/miss, user flow, and success/failure.

**Step 3: Find the critical path.** Identify which phase blocks the response: inventory, payment, database, or queue. Watch for gaps and retries.

**Step 4: Confirm with dependency metrics.** For example, if traces show `db.acquire_connection` jumped by 1,200 ms, check pool active/idle/waiters, DB queries, transaction durations, and saturation.

**Step 5: Fix the root cause.** It might be transactions holding connections too long, N+1 queries, a concurrency surge, or misconfigured pools. Do not blindly raise pool size: the database may already be overloaded.

**Step 6: Re-measure.** Compare SLIs, trace distributions, and dependency metrics after the change under similar load. If Payment becomes the new critical branch, that shows the bottleneck shifted—not that the previous optimization failed.

These steps turn tracing into a decision-making tool rather than passive chart viewing.

## 21. Sampling and Trace Search During Investigation

In tracing UIs such as Jaeger, Tempo, or similar tools, the typical workflow is:

1. Select the time range where metrics turned anomalous.
2. Filter by service, route, environment, status, and duration where available.
3. Open relevant slow traces and inspect the root span and waterfall.
4. Inspect span details, attributes, events, errors, and span links.
5. Compare against fast traces for the same endpoint, version, and conditions.
6. Cross-check logs, dependency metrics, and instrumentation coverage.

If no traces appear, check sampling/retention, exporters/collectors, ingestion delay, access permissions, and propagation. **Absence of a trace does not mean the request never ran.**

For massive traces, start from the root, major branches, the first error, fan-outs, and gaps; there is no need to read every span sequentially.

## 22. Protecting Sensitive Data in Tracing

Traces travel through agents, collectors, backend storage, and UIs accessible to many people. Avoid collecting sensitive data:

- Never put access tokens, cookies, passwords, API keys, card PANs, PII, or raw request bodies into spans.
- Normalize HTTP routes; avoid raw URLs with IDs or sensitive query parameters in span names.
- Control baggage because it can propagate across many services.
- Limit attribute lengths, event/link counts, and total spans per trace.
- Enforce access control, transport encryption, retention, and auditing for observability systems.
- Use SDK/collector filtering when necessary, but prefer stripping sensitive data **at the source**.
- Monitor exporter failures, dropped spans, collector queues, and sampling rates.
- Design observability pipelines so backend trace overload never stalls business traffic.

Avoid embedding user IDs or order IDs directly in span names. Where specific correlation is required, use access-controlled mechanisms aligned with data policies.

## 23. Verifying Instrumentation

Test cases should focus on core observability behaviors:

| Scenario | Expected Behavior |
|---|---|
| A calls B over HTTP | Trace context propagates; `CLIENT`/`SERVER` spans link properly |
| One request makes two parallel RPCs | Spans overlap appropriately with the right parent |
| Request submits a task to an executor | Async span retains the right context |
| Message producer → consumer | Parent/link/correlation matches the chosen model |
| Batch aggregates multiple messages | No single wrong parent assigned to the entire batch |
| Dependency times out and retries | Attempts, errors, and backoff waits are visible if instrumented |
| Child fails but fallback succeeds | Root span reflects the final outcome |
| Prior request context in a thread pool | No trace context leaks to the next request |
| Request contains tokens/PII | No sensitive values recorded in spans/events |
| Collector backs up | Metrics report drops and export failures |
| Multiple services/hosts | Timestamps/causality are inspectable; clock skew detectable |
| Synchronous and background workflows | HTTP latency and completion latency measured separately |

You can use an in-memory exporter or test span processor from the OpenTelemetry library to assert span count, trace ID, parent ID, kind, status, and events. Structural span tests complement, rather than replace, load testing and production latency analysis.

## 24. Checklist for Analyzing a Slow Trace

- [ ] Are root operation, service, version, environment, start/end, and latency clear?
- [ ] Have sequential, parallel, queue, and async phases been identified?
- [ ] Have join points and the branch actually blocking the request been located?
- [ ] Were parent/child durations and overlapping spans excluded from double-counting?
- [ ] Have gaps, self time, and possible missing instrumentation been examined?
- [ ] Have retries, timeouts, cancellation, connection pools, and DB locks been checked?
- [ ] Were span attributes, events, status, and exceptions interpreted per contract?
- [ ] Was trace context verified across all relevant boundaries?
- [ ] Were sampling, partial traces, ingestion delay, and clock skew considered?
- [ ] Were multiple similar traces compared rather than one outlier?
- [ ] Were metrics and logs cross-checked to confirm the root cause?
- [ ] Was end-to-end gain estimated for optimizing the chosen segment?
- [ ] Were SLIs and the critical path re-measured after the change?

## 25. Practice Exercise

An endpoint `/recommendations` runs three engines after 40 ms of preparation:

~~~text
T=0 ms: request starts.
T=40 ms: parallel calls are sent.
Engine A: responds at T=480 ms.
Engine B: responds at T=630 ms.
Engine C: responds at T=390 ms.
Combine: 90 ms after all three results arrive.
Render: 30 ms after combine.
~~~

**Question 1:** Ignoring other overhead, when does the request finish?

**Answer:** `max(480, 630, 390) + 90 + 30 =` **750 ms**. Engine milestones are absolute timestamps from `T=0`, not durations measured from `T=40`.

**Question 2:** Which branch is critical before Combine?

**Answer:** Engine B, because it finishes last at `T=630`.

**Question 3:** If Engine A becomes 200 ms faster, does total latency change?

**Answer:** No, because Engine B still blocks the join point.

**Question 4:** If Engine B becomes 250 ms faster, what is the new total latency?

**Answer:** Engine B responds at 380 ms, while Engine A still takes until 480 ms; total is `480 + 90 + 30 =` **600 ms**.

**Question 5:** If only any two engines' results are required, can you still take `max` of all three?

**Answer:** No. You must model the second completion milestone, failures/quorum, cancellation of redundant branches, and result-quality targets.

**Question 6:** If Engine B's span is missing because it was dropped, can you conclude Engine A is critical?

**Answer:** No; you need a complete trace or auxiliary data to verify all blocking work.

**Question 7:** If the parent `combine` span is 690 ms long with overlapping children inside, can you add 690 ms to all child spans?

**Answer:** No; the parent already encloses child time. You must analyze the timeline and dependency relationships.

## 26. Key Takeaways

**Traces** show a request's path, while **spans** show units of work with timestamps and context. **Waterfalls** reveal overlapping activities, yet only dependency relationships and synchronization points reveal the **critical path**.

A long span does not automatically mean slow CPU; it could be network, queues, locks, pools, retries, GC, or missing instrumentation. Summing all span durations does not equal request duration when spans nest or run in parallel. Sampling and lost context can yield incomplete traces, and cross-host clocks can distort timestamps.

Metrics quantify scale; traces reveal specific journeys; logs and dependency metrics confirm root causes. After every optimization, re-measure because the latency-dominating branch can shift.

**The question to answer when inspecting a slow trace is not simply "Which span is longest?", but "Which piece of work is preventing the request from finishing, why is it taking so long, and how much end-to-end latency will shortening it actually save?"**
