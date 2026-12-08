# Deadline Propagation Across Call Chains

## 1. The Problem in Synchronous Communication

In a microservices architecture, a single request typically traverses multiple components before returning a result:

~~~text
Client
   |
API Gateway
   |
Checkout Service
   |
   +--> Pricing Service
   |
   +--> Inventory Service
   |
   +--> Payment Service
~~~

Every network call consumes transmission time, connection acquisition wait, thread scheduling, database reads/writes, and business processing. If each service configures its own independent timeout, those timeouts do not automatically compose into an end-to-end time limit. The Gateway may have already returned an error to the user while Checkout and Payment continue processing, consuming resources or even completing side-effecting operations.

**Deadline propagation** means carrying the time limit of a logical request across downstream sub-calls. Each hop calculates the remaining time and sets an appropriate timeout for subsequent work. No hop may arbitrarily grant extra time beyond the limit it received.

Lesson objectives:

- Distinguish timeout, deadline, time budget, cancellation, and SLO.
- Design deadline propagation across HTTP and gRPC calls.
- Calculate remaining time for sequential chains, parallel fan-out, and retries.
- Avoid continuing futile work once the deadline has expired.
- Safely handle operations that committed before the caller timed out.
- Observe and test deadline propagation in practice.

**Core principle:** a deadline indicates **the caller has no more time to wait**; it does not prove that server work definitely failed or rolled back.

## 2. Distinguishing Timeout, Deadline, and Related Concepts

| Concept | Meaning | Example |
|---|---|---|
| **Timeout** | Maximum wait duration for one specific operation, measured from when it starts | Wait at most 500 ms for Inventory response |
| **Deadline** | Absolute point in time by which the request must finish per contract | Request must finish before 10:00:01.500 UTC |
| **Remaining time / time budget** | Time left until the deadline at the current moment | 270 ms left to call Payment |
| **Cancellation** | Best-effort signal to stop work that is no longer needed | Caller closes connection, cancels child calls |
| **Latency SLO** | Statistical service latency target over a measurement window | p95 under 600 ms over 30 days |

A timeout is relative to **that single wait**. A deadline is a shared limit across **the entire logical request**. A system can use both: the deadline protects end-to-end duration, while per-dependency timeouts cap individual slow calls.

**An SLO is not a per-request deadline.** For example, a p95 target under 500 ms does not mean every request must be aborted at 500 ms. Deadlines must be chosen based on product behavior, user experience, resource cost, latency distribution, and load policies.

### 2.1. Why Per-Hop Timeouts Accumulate

Suppose Checkout calls three services sequentially, each with a 1,000 ms timeout:

~~~text
Checkout initial processing:  200 ms
Pricing near timeout:         950 ms
Inventory near timeout:       950 ms
Payment near timeout:         950 ms
Response assembly:            100 ms
----------------------------------
Total time:                 3,150 ms
~~~

No single call violated its 1-second timeout, yet the request took over 3 seconds. If the Gateway only waited 1,500 ms, it already returned an error before Checkout finished.

In production, this causes growing queues, occupied thread/connection pools, surging retries, cascading failures, and wasted execution for callers that are no longer waiting.

### 2.2. Deadlines Share One Common Point in Time

~~~text
Request start:       10:00:00.000 UTC
Deadline:            10:00:01.200 UTC

Gateway calls A:     10:00:00.200 UTC   => 1,000 ms left
A prepares to call B:10:00:00.720 UTC   =>   480 ms left
B prepares to call C:10:00:01.020 UTC   =>   180 ms left
~~~

When B calls C, C cannot be granted another 1-second timeout for the same request. If 50 ms must be reserved for B and A to finish replying, C has at most about 130 ms. If C cannot do useful work within that budget, skip the call or return an error per policy.

## 3. Time Budget Formula

Notation:

- **D**: effective deadline timestamp.
- **now**: current timestamp, compared on a consistent clock basis.
- **R**: remaining time.
- **M**: safety margin reserved to aggregate results, release resources, and send the response.
- **H**: maximum timeout configured for the dependency.
- **T_child**: timeout applied to the child call.

~~~text
R = max(0, D - now)

T_child = min(H, max(0, R - M))
~~~

If **R <= M**, do not start new downstream work. Distinguish "zero budget" from passing a zero timeout parameter: in some libraries, **0 means unlimited**, causing the opposite of the intended behavior. Execution should reject early before invoking the client.

The safety margin `M` is not arbitrary. It covers response writing, serialization, network return transit, brief commits, tracing/observability, and cleanup. Setting it too small causes expiration right as business work finishes; setting it too large prematurely aborts useful work.

### 3.1. Real-Time Budget Allocation Example

Suppose Gateway receives a 1,500 ms end-to-end deadline:

| Milestone | Elapsed | Remaining Budget |
|---|---:|---:|
| Gateway receives request | 0 ms | 1,500 ms |
| Auth at Gateway | 100 ms | 1,400 ms |
| Checkout input validation | 160 ms | 1,240 ms |
| Checkout prepares Inventory call | 40 ms | 1,200 ms |
| Response safety margin | 150 ms | At most 1,050 ms available |
| Inventory completes | 600 ms | 600 ms left since call start |
| Checkout finishes | 200 ms | ~400 ms left |

If the Inventory client policy caps calls at 800 ms, call with **`min(800, 1,050) = 800 ms`**. If only 250 ms remained at call time with a 70 ms reserve, the maximum timeout is 180 ms.

Do not assign rigid static budgets to each step while ignoring actual elapsed time. When an earlier step finishes early, later steps can use the remaining time within their own caps; when an earlier step runs slow, later steps must get shorter deadlines or be skipped.

## 4. Choosing Where the Root Deadline Is Set

Deadlines are typically established at a trusted boundary: API Gateway, ingress, or the service initiating a workflow. They must align with business goals and operation types.

Examples:

- UI query APIs may need short deadlines.
- Report exports can move to asynchronous execution, returning an accepted status promptly.
- Payment commands need an explicit HTTP wait deadline, plus a lookup path for outcomes after timeout.
- Long-running background jobs should have their own workflow deadlines rather than inheriting a 500 ms HTTP admission deadline.

External callers may request a shorter deadline, but must never be allowed to extend it arbitrarily. Clamp at ingress per server policy:

~~~text
effectiveDeadline = min(
    upstream-supplied deadline,
    maximum server-accepted deadline
)
~~~

If no deadline is provided, apply a default cap per operation type. Specify in the contract whether malformed, past, or excessively distant deadlines are rejected or clamped. **Never use untrusted header values to allocate unbounded resources.**

## 5. Propagating Deadlines Over HTTP

HTTP has no universal end-to-end deadline header automatically understood by all frameworks and reverse proxies. Teams can define an internal contract using a dedicated header.

### 5.1. Passing an Absolute Timestamp

Illustrative example:

~~~http
GET /internal/inventory/SKU-42 HTTP/1.1
X-Request-Deadline: 2026-11-11T10:00:01.500Z
X-Correlation-Id: req_74ac
Authorization: Bearer <token>
~~~

**`X-Request-Deadline` is an illustrative custom header**, not a universal standard recognized by every HTTP client. Contract documentation must specify:

- UTC RFC 3339/ISO 8601 format, timezone, and precision.
- Who is authorized to supply the header.
- How missing, malformed, or out-of-bounds headers are handled.
- Which deadline governs when ingress, proxies, and services have different caps.
- How deadlines narrow across hops and account for queue wait time.
- How **clock skew** across machines is handled.

At each hop, read the effective deadline, compute remaining time, and forward the same or an **earlier** deadline per policy. Never replace it with "now + default 1-second timeout", as doing so extends the request's lifetime.

### 5.2. Passing Remaining Duration

Some systems pass a relative duration, e.g.:

~~~http
X-Remaining-Budget-Ms: 420
~~~

This is also a custom header. Advantage: no direct wall-clock comparison across hosts. Disadvantage: if the receiver restarts the countdown when reading the header, network transit, queuing, proxy, and load balancer delays go uncounted, letting multi-hop chains run past the caller's deadline.

If choosing duration, define clear rules to subtract elapsed overhead, avoid resetting the budget at every hop, and account for transit/queue costs. Contracts requiring strict cross-host deadlines need clock synchronization or clear protocol-level deadline support; duration headers alone do not guarantee exact precision.

### 5.3. Do Not Confuse Trace Context with Deadlines

The W3C Trace Context **`traceparent`** header carries trace/span identification, not deadlines. **Correlation ID**, **trace ID**, **deadline**, and **idempotency key** play distinct roles. Propagate, validate, and observe each per its own contract; avoid stuffing unrelated values into headers designed for other purposes.

## 6. How Does gRPC Support Deadlines?

gRPC has a built-in deadline mechanism exposed through client APIs and the **`DEADLINE_EXCEEDED`** status. Depending on language, version, and configuration, propagation to child calls may be handled by context/interceptors. Never assume every runtime automatically preserves deadlines across all async boundaries or new threads.

Java stub call example:

~~~java
import java.util.concurrent.TimeUnit;

// remainingMillis must come from the accepted deadline.
if (remainingMillis <= 0L) {
    throw new IllegalStateException("Request deadline exceeded");
}

InventoryReply result = inventoryStub
    .withDeadlineAfter(remainingMillis, TimeUnit.MILLISECONDS)
    .checkInventory(request);
~~~

When an end-to-end time limit applies, every child gRPC call must be bounded by the remaining budget at invocation time. Use **`io.grpc.Context`** and `Deadline` where appropriate, and test that context propagates across executors, callbacks, and nested calls.

A client's deadline can expire before the server receives a cancellation signal. **`DEADLINE_EXCEEDED` does not prove the server task produced no side effects.**

## 7. Using a Monotonic Clock Inside a Process

There are two separate needs:

1. **Absolute timestamps on the wire and in logs:** typically UTC timestamps, e.g., **`Instant`**.
2. **Local elapsed and remaining time:** use a monotonic clock such as **`System.nanoTime()`**, avoiding jumps when the system wall clock adjusts forward or backward.

Upon receiving an absolute deadline, the server compares it against current time, applies configured bounds, and converts it into a local budget. From there, measure elapsed time using the monotonic clock. This does not remove clock skew between hosts, but prevents bugs from wall-clock adjustments mid-request on the same host.

### 7.1. Java Example: `RequestBudget`

~~~java
import java.time.Duration;

public final class RequestBudget {
    private final long startNanos;
    private final long allowedNanos;

    public RequestBudget(Duration allowed) {
        if (allowed.isZero() || allowed.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        // Before calling, clamp Duration so toNanos() cannot overflow.
        this.allowedNanos = allowed.toNanos();
        this.startNanos = System.nanoTime();
    }

    public Duration remaining() {
        long elapsed = Math.max(0L, System.nanoTime() - startNanos);
        long left = Math.max(0L, allowedNanos - elapsed);
        return Duration.ofNanos(left);
    }

    public Duration childTimeout(Duration cap, Duration reserve) {
        long available = remaining().toNanos() - reserve.toNanos();
        long bounded = Math.min(cap.toNanos(), available);

        if (bounded <= 0L) {
            throw new DeadlineExceededException("No time left for child");
        }
        return Duration.ofNanos(bounded);
    }

    public static final class DeadlineExceededException
            extends RuntimeException {
        public DeadlineExceededException(String message) {
            super(message);
        }
    }
}
~~~

This snippet illustrates local budget tracking; callers must enforce positive durations, bound values against overflow, and implement cancellation/error responses separately. It **does not propagate** deadlines across the network by itself.

### 7.2. Converting an HTTP Deadline into `RequestBudget`

~~~java
import java.time.Duration;
import java.time.Instant;

Instant requested = Instant.parse(deadlineHeader);
Instant receivedAt = Instant.now();

Duration remaining = Duration.between(receivedAt, requested);
Duration serverMaximum = Duration.ofSeconds(2);

if (remaining.isZero() || remaining.isNegative()) {
    throw new RequestBudget.DeadlineExceededException(
        "Request already expired"
    );
}

Duration accepted = remaining.compareTo(serverMaximum) < 0
    ? remaining
    : serverMaximum;

RequestBudget budget = new RequestBudget(accepted);
~~~

When forwarding an absolute deadline downstream, pass the **accepted effective deadline**, calculated so it is never later than the upstream deadline. Never send a new absolute deadline derived from a default timeout and inadvertently extend the time limit.

## 8. Java HTTP Clients Must Bound Child Calls

Example using **`java.net.http.HttpClient`** in Java 21:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.Instant;

public final class InventoryClient {
    private final HttpClient client;

    public InventoryClient(HttpClient client) {
        this.client = client;
    }

    public String fetch(
            String sku,
            RequestBudget budget,
            Instant effectiveDeadline
    ) throws Exception {
        Duration timeout = budget.childTimeout(
            Duration.ofMillis(800),  // Dependency cap
            Duration.ofMillis(50)    // Reserve for caller response
        );

        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create("https://inventory.internal/v1/stock/" + sku))
            .header("X-Request-Deadline", effectiveDeadline.toString())
            .timeout(timeout)
            .GET()
            .build();

        HttpResponse<String> res = client.send(
            req,
            HttpResponse.BodyHandlers.ofString()
        );

        if (res.statusCode() != 200) {
            throw new IllegalStateException(
                "Inventory returned " + res.statusCode()
            );
        }
        return res.body();
    }
}
~~~

Implementation notes:

- Addressing, security, URL encoding, and error types are simplified here to focus on deadlines.
- **`timeout`** bounds the Inventory call, while **`effectiveDeadline`** continues downstream via the internal header.
- Recompute **`remaining`** before every subsequent call or retry.
- If remaining time is too short, reject before building the request.
- A client timeout does not automatically force the remote server to roll back.

In Spring Boot, the same principles apply via **`RestClient`**, **`WebClient`**, OpenFeign, or gRPC using appropriate timeout/interceptor configurations. Check every layer: connect timeout, response timeout, read timeout, connection pool acquisition timeout, and overall operation deadline do not necessarily share the same scope.

## 9. Propagating Deadlines Through Internal Service Steps

A request can spend significant time waiting before any network call occurs:

- Executor or thread pool queues.
- HTTP client connection pools.
- JDBC/ORM connection pools.
- Database locks, transactions, or SQL queries.
- Rate limiters, semaphores, or bulkheads.
- Heavy CPU work and serialization.

If you only set an RPC timeout while ignoring **pool wait** or **queue wait**, requests still exceed deadlines. Before starting an expensive step, check remaining budget and fail early if exhausted. Configure corresponding timeouts at the DB, HTTP client, and concurrency-limiter layers.

~~~java
Duration remaining = budget.remaining();

if (remaining.isZero() || remaining.isNegative()) {
    throw new RequestBudget.DeadlineExceededException(
        "Deadline elapsed before database call"
    );
}

// Configure query/lock timeout per remaining time and JDBC driver capabilities.
// After the query finishes, recheck before the next downstream call.
~~~

Not every JDBC driver immediately cancels queries on timeout, and not every cancellation releases locks instantly. Test against your real database, driver, and transaction manager.

### 9.1. Losing Context Across Thread Switches

If a service stores the deadline in a **`ThreadLocal`**, switching to an executor, `CompletableFuture`, or reactive stream can lose it. Subsequent calls may fall back to long default timeouts, stretching the request past its budget.

Solutions:

- Pass **`RequestBudget`** explicitly where sensible.
- Use the framework's official context, such as Reactor Context or gRPC Context.
- Configure outbound client filters/interceptors to read remaining budget.
- Test context propagation across callbacks, async handoffs, and fan-outs.
- Emit metrics to detect unexpectedly missing deadlines at internal hops.

## 10. Fan-Out: Concurrent Calls Sharing One Deadline

Checkout may call Pricing and Inventory **in parallel**:

~~~text
               +---> Pricing ------+
Checkout ------|                   +---> Assemble response
               +---> Inventory ---+
~~~

Each branch receives a maximum duration derived from the **same shared deadline**, minus safety margin and per-dependency cap. End-to-end fan-out duration is typically governed by the slowest branch plus aggregation overhead; never sum individual timeouts to estimate parallel duration.

Example:

~~~text
Remaining at fan-out: 700 ms
Reserve for aggregation and response: 80 ms

Pricing cap:   300 ms => timeout <= 300 ms
Inventory cap: 600 ms => timeout <= 600 ms
~~~

If Inventory takes more than 600 ms, Checkout must not grant extra wait time merely because Pricing returned quickly. Define success criteria explicitly:

1. **All-or-nothing:** missing any required result fails the request.
2. **Fallback:** use cache or defaults only when business rules allow; document freshness and tolerance limits.
3. **Partial response:** use only if the API supports partial result statuses.
4. **Quorum:** apply when business logic has true quorum semantics, never arbitrarily for payments or stock invariants.

When slow branches are no longer needed, cancel them if the library supports it. Cancellation is best-effort; the remote branch may have already finished or triggered side effects.

## 11. Retries Always Consume the Same Budget

If the first attempt times out after 500 ms, the next attempt must not receive another full 500 ms just because that is the dependency's default timeout. Before **each attempt**, compute remaining time, subtracting reserve and any backoff delay.

| Milestone | Remaining | Action |
|---|---:|---|
| Before attempt 1 | 900 ms | Grant up to 550 ms |
| Attempt 1 times out | 350 ms | Check whether error is retryable |
| Backoff with jitter | 100 ms | 250 ms left |
| Response reserve | 100 ms | At most 150 ms left |
| Attempt 2 needs >= 300 ms to be useful | 150 ms | Do not retry; terminate cleanly |

These numbers are illustrative; actual dependency duration is not always predictable in advance. Retry decisions must consider observed outcomes, failure modes, idempotency, remaining budget, and retry policies.

### 11.1. Multi-Layer Retry Amplification

If Gateway retries 3 times, Checkout retries 3 times, and Inventory retries 3 times, the deepest dependency can receive exponentially multiplied attempts. Designate the retry-owning layer, cap end-to-end attempts, and monitor retry amplification.

Deadlines bound retry duration, but **do not replace** retry budgets, rate limiting, circuit breakers, or load shedding.

### 11.2. Hedging Requires Policy

Hedged requests issue overlapping attempts to reduce tail latency. This increases load and can duplicate side effects. Use hedging only for safe or strictly idempotent operations, bound concurrency, and ensure all attempts share the root deadline.

## 12. Deadline Expiration and Side Effects: The Biggest Risk

Consider a payment example:

~~~text
t =   0 ms: Checkout sends authorize command
t = 480 ms: Payment commits authorization
t = 500 ms: Checkout times out, response not yet received
t = 520 ms: Payment tries to reply, but connection is closed
~~~

Checkout **cannot conclude the authorization failed**. A timeout only means the caller ran out of wait time; the business outcome is currently undetermined to the caller.

Contracts for side-effecting operations must include:

- **Idempotency key:** identifies the same logical operation across retries.
- **Key scope and retention:** by caller, operation, and storage duration.
- **Queryable state:** payment/command ID, operation status, or reconciliation endpoint.
- **Intermediate state:** `PENDING`/`UNKNOWN` while outcome is unverified.
- **Reconciliation policy:** when to poll, safely retry, or escalate.
- **Compensation:** if a succeeded operation must be undone, define an explicit business workflow.

Never infer rollback from cancellation. Operations past their commit point or already dispatched to a third party continue even if the caller leaves. To complete them reliably, delegate responsibility to a workflow with its own deadline and observability.

### 12.1. Cancellation Is a Best-Effort Stop Signal

**Deadline** is a time limit. **Cancellation** is a signal attempting to halt work. Both may occur together, yet they are not equivalent.

When a caller disconnects, the framework may cancel the stream/call. The server should check cancellation tokens/contexts at safe checkpoints, skip unstarted work, and release resources. However, if a transaction or side effect has already committed, finish transitioning to a consistent state—never promise "cancellation equals no data change".

### 12.2. Synchronous and Asynchronous Are Separate Lifecycles

An API accepting an export job may return HTTP **`202 Accepted`** within 300 ms while the job runs for 10 minutes. The HTTP request deadline governs the **admission phase**, whereas the job has its own lifecycle, timeout, retry, dead-letter, and SLO.

~~~http
POST /exports
HTTP/1.1

-> 202 Accepted
Location: /exports/jobs/job-123
~~~

Never copy a 300 ms HTTP deadline onto a 10-minute job and expire it before it starts. For async messages, clearly specify whether a deadline/TTL applies to **delivery time**, **processing start**, **completion**, or **data freshness**.

## 13. How Should Errors Be Returned?

There is no single standard HTTP status covering every "deadline exceeded" scenario in an application. Distinguish client-side, gateway, and business-service timeouts.

| Protocol / Layer | Scenario | Common Representation |
|---|---|---|
| gRPC | Request exceeded deadline | `DEADLINE_EXCEEDED` |
| gRPC | Caller cancelled request | `CANCELLED` |
| HTTP gateway | Gateway timed out waiting on upstream | `504 Gateway Timeout` |
| HTTP service | Temporarily unavailable/overloaded | `503 Service Unavailable` when appropriate |
| HTTP client | Timeout waiting for request | Local exception/timeout; may have no HTTP response |
| Proxy log | Client closed connection | Some proxies log `499` (non-standard HTTP status) |

Every operation must publish error codes, retry conditions, how to query state, and whether timeouts may accompany committed side effects. If a server rejects **right at ingress** because the supplied deadline is too short, standardize an appropriate internal error code instead of returning 504 for every case.

## 14. Clock Skew and Multi-Host Deadlines

When propagating absolute timestamps, host clocks must be reasonably synchronized. A host running 200 ms fast may abort requests prematurely; a host running slow may allow work past the deadline.

Requirements:

1. Synchronize clocks using organizational infrastructure and monitor drift.
2. Define acceptable tolerance for tight deadlines near the current time.
3. Use a monotonic clock to measure elapsed time within one process.
4. Add sensible guard bands for network/queue delays and response latency.
5. Reject or handle overly distant, malformed-timezone, or unparseable deadlines.
6. Do not assume relative duration headers eliminate transit latency issues.

Both clock skew and network delays affect actual deadlines. Test deadline propagation end-to-end rather than only unit-testing a timestamp conversion helper.

## 15. Proxies, Pools, and Other Timeouts

A call chain can involve multiple limits:

~~~text
Client request timeout
     |
Gateway / load balancer timeout
     |
Ingress / service mesh timeout
     |
Service request deadline
     |
Connection pool acquire timeout
     |
HTTP client connect / response timeout
     |
Database lock / query timeout
~~~

Configurations must align in intent. If Gateway cuts off at 800 ms while the service allows downstream 2 seconds, deadline propagation fails to protect resources. If an HTTP client starts measuring response timeout only **after acquiring a connection**, 500 ms waiting on the pool plus 700 ms processing exceeds a 1-second deadline.

Not all timeouts must share identical numbers. Understand **which phase each covers**, and ensure all wait times fit inside the shared request budget.

Never configure unbounded thread/connection queues just because downstream timeouts exist. Under overload, early load shedding beats queuing requests past their deadlines.

## 16. Observing Deadlines in Tracing and Metrics

Distributed tracing reveals the entire call chain:

~~~text
Trace: order placement request

Gateway       [ 100 ms ]
Checkout      [           280 ms            ]
  Pricing     [  110 ms  ]
  Inventory   [       250 ms      ]
  Payment     [          timeout 300 ms      ]
~~~

Internal span attributes can record:

- **`request.deadline.utc`:** effective deadline at ingress.
- **`request.remaining_ms_at_start`:** budget when the span began.
- **`rpc.effective_timeout_ms`:** actual timeout granted to the attempt.
- **`rpc.retry_attempt`:** retry attempt number.
- **`rpc.queue_wait_ms`:** time spent waiting in queues/pools.
- **`request.deadline_exceeded`:** whether terminated by deadline expiration.
- **`request.cancel_requested`:** whether cancellation was requested.

These are **custom example attribute names**, not all official OpenTelemetry semantic conventions. Never record bearer tokens, payment details, or PII in traces.

Metrics worth tracking:

| Metric | Diagnostic Value |
|---|---|
| End-to-end latency p50/p95/p99 | Actual latency experienced by users |
| Deadline exceeded rate | Share of requests exceeding limits |
| Remaining budget by hop | Which hop consumes most of the budget |
| Timeout and retry counts | Slow dependencies, retry storms |
| Queue/pool wait | Time lost before execution starts |
| Cancellation handling | Whether unnecessary work stops |
| Work completing after caller timeout | Detects orphaned work |
| Unknown side-effect outcomes | Volume of transactions needing reconciliation |
| SLO/error budget burn | Impact on operational quality |

Alert when timeouts rise alongside queue depth or retry rates. Counting timeouts without measuring post-timeout side effects can mask serious transactional bugs.

## 17. Common Mistakes

**Mistake 1: Every service hardcodes a 1-second timeout.** Result: deadlines reset, total latency adds up. Fix: propagate deadlines and compute remaining time before every hop.

**Mistake 2: Propagating deadlines only in HTTP headers.** Internal code still waits unboundedly on connection pools, locks, or DBs. Fix: apply remaining budget to queues, pools, DBs, and child calls.

**Mistake 3: Using wall clocks for elapsed time.** OS clock adjustments distort budgets unexpectedly. Fix: convert to a local budget tracked via a monotonic clock.

**Mistake 4: Giving each retry a full timeout.** Multiplies total request duration. Fix: retries consume only remaining budget and stay bounded by attempt limits.

**Mistake 5: Conflating cancellation with rollback.** Caller times out while Payment already succeeded. Fix: idempotency, `UNKNOWN`/`PENDING` states, and reconciliation.

**Mistake 6: Losing context across thread switches.** HTTP filter deadlines vanish across `CompletableFuture` or queues. Fix: explicit context propagation and async handoff tests.

**Mistake 7: Copying HTTP deadlines onto background jobs.** Long jobs abort erroneously or quietly extend requests. Fix: separate admission API deadlines from workflow lifecycles.

**Mistake 8: Using absolute timestamps while ignoring clock skew.** Different hosts evaluate deadlines inconsistently. Fix: time synchronization infrastructure and guard-band policies.

**Mistake 9: Passing durations without subtracting transit time.** Multiple hops restart countdowns and exceed limits. Fix: define semantics, decrement budgets properly, and test over real networks.

**Mistake 10: Picking overly tight deadlines just for a pretty p95.** Requests get aborted before finishing, spiking error rates. Fix: measure latency distributions, align targets with product needs, and monitor both latency and success rate.

## 18. Designing Deadline Propagation Tests

| Scenario | Setup | Expected Observation |
|---|---|---|
| Ample deadline | Downstream replies fast | Succeeds; deadline does not increase at later hops |
| Expired at ingress | Send a past timestamp | Rejects early without calling dependencies |
| Very little time left | Inject queue wait | Does not open new RPCs when budget is insufficient |
| Sequential calls | Hop A spends 300 ms before calling B | B receives less budget than A |
| Fan-out | One branch is very slow | Fan-in stops at deadline and cancels unneeded branches where supported |
| Retries | Attempt 1 consumes most of the budget | Attempt 2 does not reset timeout |
| Async handoff | Switch executor/thread | Deadline remains intact in context |
| Connection pool wait | Exhaust pool | Pool wait time counts against budget |
| Clock skew | Simulate host clock offset | System handles or flags skew per policy |
| Client disconnect | Close connection mid-flight | No new futile work is started |
| Commit then lost response | Payment commits before timeout | Retry is safe; no duplicate side effect |
| 202-accepted job | Client times out after admission | Job follows its own lifecycle and deadline |

### 18.1. Testing That Deadlines Never Reset

Ingress sets a 1,000 ms deadline. Hop A waits 350 ms before calling B. B must receive at most ~650 ms (minus any reserve), never a fresh 1,000 ms timeout. Use a fake clock or controllable server for deterministic tests.

### 18.2. Testing Timeout After Commit

Server persists a reservation and simulates dropping the response. Client retries with the same idempotency key within the validity window. Verify only **one** reservation exists and the client can query its status. This tests business correctness, not just timeout exceptions.

### 18.3. Testing Overload and Pools

Constrain connection/thread pools and generate enough load to form queues. Measure early rejections, queue depth, resource hold times, p99 latency, and retries. The goal is preventing expired requests from piling up, not merely observing client-side timeouts.

## 19. Deadline Contract Template

~~~markdown
# Deadline Contract: <Caller> -> <Callee>

Business & operation type:
- Read / write, idempotent or not:
- Can side effects persist after timeout:
- Who owns the outcome and status lookup mechanism:

Ingress:
- Default deadline/timeout:
- Maximum server-accepted deadline:
- Who is allowed to supply a deadline:
- Handling of missing/invalid/expired deadlines:

Propagation:
- HTTP/gRPC protocol:
- Header/metadata name, format, unit, timezone:
- Clock skew and guard band:
- Remaining budget calculation:
- Reserve for aggregation/response:

Execution layers:
- Connection pool / queue / DB budget:
- Max timeout per dependency:
- Retry, backoff, attempt count:
- Fan-out, partial results, and fallbacks:
- Cancellation and execution boundaries:

On expiration:
- Error/status:
- Idempotency key and retention:
- Lookup/reconciliation after unknown outcome:
- Background workflow if applicable:

Operations:
- SLIs/SLOs and error budget:
- Metrics/traces/alerts:
- Multi-hop, retry, post-commit timeout tests:
- Owner, review date:
~~~

Keep this contract aligned with Gateway, service mesh, HTTP client, DB driver, and service configs. A sound specification on paper fails if a proxy enforces a shorter timeout than promised.

## 20. Practical Exercise

Suppose a ticketing system has a **1,800 ms** deadline from the Gateway. Gateway spends 120 ms; Booking Service spends 230 ms on validation and internal logic; a 150 ms reserve is needed to reply. Booking calls **`SeatAvailability`** and then **`PaymentAuthorization`** sequentially. `SeatAvailability` has a configured max timeout of 700 ms; `PaymentAuthorization` has a max of 900 ms.

1. Calculate remaining budget right before Booking calls `SeatAvailability`.
2. Calculate the maximum timeout for `SeatAvailability` after subtracting the reserve.
3. If `SeatAvailability` actually takes 520 ms, how much budget remains before `PaymentAuthorization`? What is the maximum Payment timeout?
4. If Payment commits the authorization while Booking times out, can we conclude the payment failed? Design idempotency and status lookup.
5. If switching `SeatAvailability` and `PaymentAuthorization` to run in parallel, what business precondition must be proven first? How do fan-in and cancellation change?
6. Name two tests verifying deadlines do not reset across hops and retries.

**Calculation hint** (ignoring other network overhead for simplicity):

~~~text
Initial:                               1,800 ms
After Gateway 120 ms:                  1,680 ms
After Booking 230 ms:                  1,450 ms

Timeout SeatAvailability
  = min(700, 1450 - 150)               = 700 ms

SeatAvailability actual 520 ms:
Remaining before Payment               = 930 ms

Timeout PaymentAuthorization
  = min(900, 930 - 150)                = 780 ms
~~~

All numbers in this exercise are hypothetical for practice, not default production timeouts.

## 21. Pre-Implementation Checklist

- [ ] Root deadline is established at ingress from a trusted policy.
- [ ] End-to-end deadline, per-hop timeout, connect/read timeout, and SLO are clearly distinguished.
- [ ] Every hop propagates an equal or earlier deadline than inherited.
- [ ] HTTP headers/gRPC metadata have explicit format, unit, and policy.
- [ ] Missing, invalid, expired, or overly distant values are handled consistently.
- [ ] Clock skew is managed; local elapsed time uses a monotonic clock.
- [ ] Queues, pools, DBs, RPCs, and retries all check remaining budget.
- [ ] Retries never reset the budget; end-to-end attempt counts are capped.
- [ ] Fan-out defines budget, fan-in, and cancellation behavior.
- [ ] Side-effecting operations have idempotency, state tracking, and reconciliation.
- [ ] Async workflows have independent deadlines and SLOs.
- [ ] Proxy/gateway timeouts align with service contracts.
- [ ] Metrics/traces expose timeouts, remaining budget, retries, queues, and orphaned work.
- [ ] Tests cover multi-hop chains, clock skew, post-commit timeouts, and overload.

## 22. Key Takeaways

**Deadline propagation ensures a request maintains one consistent time limit as it traverses multiple microservices.** Each hop may spend only the remaining budget and must account for time lost in networks, queues, pools, DBs, retries, and local processing. Deadline expiration never means side effects rolled back; safe operation requires idempotency, queryable state, and bounded cancellation. A strong design combines explicit deadlines with metrics, tracing, fault testing, and load shedding to protect both user experience and system resources.
