# Connection Timeouts, Response Timeouts, and Receiver-Side Cancellation Limits

## 1. Context: A Synchronous Call Has Multiple Wait Phases

In a microservices architecture, a request may follow a chain like:

    User -> Gateway -> Order -> Inventory
                             -> Payment -> Payment Provider

Every leg can stall while waiting for a connection, waiting for resources, waiting for the service to process, or waiting for data to come back. If calls lack wait limits, one slow service can pin threads, connections, and memory in upstream services, causing cascading failures. Conversely, if timeouts are too short, the system can trigger false failures and unsafe retries.

**A timeout is the observer's wait limit, not proof that the receiver's business operation was cancelled or failed.** When a charge command times out, the payment provider may have succeeded while the reply has not yet reached the caller.

This lesson focuses on three decision areas:

- **Connection timeout:** When does the client stop trying to establish a new connection?
- **Response timeout:** How long does the client wait for a result from the receiving service, starting from which milestone, and does it include the body?
- **Receiver-side cancellation limits:** When the caller stops waiting or sends a cancel signal, which work at the receiver can actually stop, and which parts may continue or have already committed?

After this lesson, you will be able to map a request's timing timeline, apply end-to-end deadlines, configure stage-specific timeouts, handle retries and unknown outcomes, and design responsible cancellation on the receiving service.

## 2. What Phases Does an HTTP Request Go Through?

A typical synchronous request can include the following phases:

    (A) Wait to acquire a connection from the pool
           |
    (B) DNS resolution / endpoint selection
           |
    (C) Establish TCP connection
           |
    (D) TLS handshake (if HTTPS)
           |
    (E) Send HTTP headers and request body
           |
    (F) Server queuing / dispatching / processing
           |
    (G) Client receives response headers
           |
    (H) Client reads response body
           |
    (I) Client decodes and processes result

This is a mental model, not an immutable sequence across every protocol. HTTP/2 can multiplex multiple streams over one connection; DNS may be cached; clients may reuse existing connections; HTTP proxies or service meshes introduce extra hops.

A common mistake is assuming a timeout for phase C also covers A, B, D, E, F, G, and H. It usually does not.

### 2.1. Pool Connection Acquisition Wait

When all connections in the pool are busy, a request may sit in a queue before creating a new connection or reusing an available one.

Some libraries call this connection request timeout, pending acquire timeout, or pool acquisition timeout. It differs from **connect timeout**. Bounding only TCP connect leaves callers stuck indefinitely waiting on the pool.

Metrics to track: active connections, idle connections, pending requests, acquire latency, and acquire timeout counts.

### 2.2. DNS Timeout

Clients must resolve hostnames into IP addresses. This may be handled by the OS, a custom resolver, or the networking library. Never assume connect timeout covers the entire DNS lookup. To govern total call duration, maintain an appropriate overall budget and understand how your stack's resolver behaves.

### 2.3. TCP Connection Timeout

Limits the time to establish a new TCP connection to the endpoint or proxy. With pooled/reused connections, a new request may skip TCP connect altogether. Thus, connect timeout is not total request wait time.

With proxies, load balancers, or multiple IP addresses, a connection failure also does not prove the target application never processed the request; check the client's address-failover and resend behavior.

### 2.4. TLS Handshake Timeout

HTTPS requires a TLS handshake after TCP connects. Libraries may expose a separate handshake limit. A 300 ms connect timeout does not automatically force the entire TLS handshake to finish within 300 ms.

### 2.5. Request Write Timeout

Sending large request bodies, uploading files, or slow network links can stall the client during writes. A write timeout or overall deadline may be needed. If an upload aborts mid-way, the receiver may have received partial data; the contract must specify how incomplete payloads are handled and whether resending is safe.

### 2.6. Response or Read Timeout

Naming **varies across libraries**:
- Some APIs measure from when the request was sent until the first response bytes arrive.
- Some treat read timeout as maximum idle silence between consecutive reads.
- Some measure until the entire body arrives.
- Some expose a call-level request timeout; even this does not guarantee the receiver stops all work.

A server trickling one chunk every 500 ms might never trip a 1-second idle read timeout, even if the full body takes minutes. If the product requires callers not to wait past 3 seconds, enforce a dedicated **overall deadline**.

In design docs, explicitly document when each timeout starts, what event stops it, which library/version enforces it, and how streaming responses are handled.

## 3. Distinguishing Timeouts from Deadlines

A **timeout** is typically the allowed wait duration for one stage or one call. A **deadline** is the end timestamp or maximum budget for the entire request from the caller's perspective.

Suppose Gateway has a 2,000 ms budget for a Checkout request:

    Gateway: 2000 ms remaining
        |
        v
    Order: 1850 ms remaining
        |
        +--> Inventory: 1200 ms remaining
        |
        +--> Payment: 700 ms remaining
                  |
                  +--> Provider: 400 ms remaining

These numbers are illustrative. Each hop must compute **remaining budget**, never granting a fresh 2 seconds from scratch.

If Order calls Inventory for up to 2 seconds, then Payment for up to 2 seconds, then Notification for up to 2 seconds, total time can exceed 6 seconds even though Gateway stopped waiting at 3 seconds. Downstream services may still burn CPU and connections.

### 3.1. Propagating Deadlines Across Services

One implementation approach:
1. The entry point determines the deadline within trusted system bounds.
2. Each service tracks elapsed time locally using a monotonic clock.
3. When calling downstream, pass remaining budget or an absolute deadline per agreed protocol.
4. The receiver takes the minimum of the caller-supplied limit and **the receiver's own cap**.
5. Before starting resource-heavy work, the service checks whether enough budget remains for a meaningful step.
6. When expired, the service stops safely abortable work or transitions to a contracted asynchronous state.

Absolute deadline timestamps transmitted across hosts must account for clock skew. Avoid relying solely on an adjustable system wall clock to measure elapsed time; prefer a monotonic clock within the process. Even with protocols offering built-in deadline propagation like gRPC, verify how the framework and each service behave when deadlines expire.

### 3.2. HTTP Deadlines Are Not Business Lifecycles

An HTTP request may deserve at most one second of waiting, while charging money or exporting a report can take longer. In such cases, the right solution is usually **durably recording the intent, returning an `operationId`, and processing asynchronously**, rather than holding an HTTP connection open for minutes.

If the system stays synchronous, specify the state entered when the deadline expires with an unknown side-effect outcome.

## 4. Timeline: Timeout Does Not Mean Failure

Suppose Order calls Payment with an 800 ms timeout:

    T=0 ms       Order sends ChargePayment
    T=150 ms     Payment receives request, records paymentAttempt
    T=300 ms     Payment asks provider to capture funds
    T=800 ms     Order times out and stops waiting
    T=1000 ms    Provider captures funds successfully
    T=1080 ms    Payment writes CAPTURED to DB
    T=1150 ms    Payment sends response, but connection is gone

Upon timing out, Order **cannot conclude** the charge did not happen. If Order issues a new `ChargePayment` with a different idempotency key, the user may be charged twice.

Cases to distinguish:
- Request definitely never reached anywhere capable of producing side effects.
- Request may have been sent, unknown whether receiver started.
- Receiver recorded intent and is awaiting final outcome.
- Receiver committed, but response was lost.
- Receiver called an external system with unknown outcome.
- Receiver completed part of a workflow, requiring compensation.

Only specific cases provide strong enough evidence that sending a brand-new request is safe. The general solution is a **stable idempotency key** plus status lookup capability.

## 5. Limits of Receiver-Side Cancellation

Closing an HTTP connection, cancelling a `Future`, or disposing a reactive subscription usually only guarantees **the caller stops waiting** within that API's scope. There is no general guarantee that:
- The receiver's thread stops immediately.
- Database transactions roll back.
- External provider calls are recalled.
- Messages published to a broker are deleted.
- Committed effects are undone.

### 5.1. Why Can the Server Keep Running?

A servlet controller may be in a CPU computation loop without touching the socket, unaware the client closed the connection. HTTP/2 provides stream reset/cancellation signals, yet the application must actively wire up handling for them. A Reactor subscriber can cancel upstream, while blocking library calls, native drivers, or external APIs continue running.

Failing to send an HTTP response does not mean the request handler failed to persist data.

### 5.2. Lifecycle Stages and Cancellation Handling

| Stage | Handling Strategy |
|---|---|
| Work not yet started | Check deadline/cancel token and refuse to start |
| Side-effect-free computation | Poll cancellation periodically and stop at a safe point |
| Waiting on downstream | Cancel subscription/call if driver supports it, release resources |
| Read-only query | May issue statement cancellation if the database supports it |
| Inside uncommitted write transaction | Decide rollback vs. completion per integrity rules |
| Data already committed | Record valid outcome; serve lookups, emit required events |
| Command already sent to provider | Do not assume cancellation; query status or reconcile |
| Job/message already emitted | Do not treat HTTP cancellation as cancelling the dispatched job/message |

**Cancellation is a cooperative request at safe checkpoints, not distributed rollback.**

### 5.3. Cooperative Cancellation

For long computations, applications can check explicitly:

~~~java
// Pseudocode: RequestContext is application-defined.
Report generate(RequestContext context, List<Item> items) {
    context.throwIfDeadlineExceeded();

    Report result = new Report();
    for (Item item : items) {
        context.throwIfDeadlineExceeded();
        result.add(calculate(item));
    }

    return result;
}
~~~

Once a step has created a valid business effect, never throw an exception arbitrarily and pretend nothing happened. The system needs a state machine and business completion or compensation logic.

## 6. How Far Does Cancellation Go in Java?

### 6.1. Thread Interrupts

Java supports an interrupt flag, yet threads are not forcibly killed just because the flag is set. Many blocking operations respond to interrupts, whereas CPU loops or uncooperative libraries keep running.

~~~java
try {
    performInterruptibleWork();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new OperationCancelledException("Interrupted", ex);
}
~~~

Restoring the interrupt flag is good practice when the current layer does not fully handle interruption. Nevertheless, interruption is not a protocol for undoing database transactions or external APIs.

### 6.2. `CompletableFuture.cancel`

`CompletableFuture.cancel(true)` does not guarantee the executing computation thread is interrupted. The future can enter the cancelled state while the underlying task or remote call keeps running. Understand the executor and task beneath it, pass explicit cancellation tokens where appropriate, and never treat `cancelled` as absence of side effects.

### 6.3. Reactor and WebFlux

Reactor `timeout` can emit a timeout error and cancel the upstream subscription. However, subscription cancellation has its own scope; blocking code segments, I/O drivers, or committed writes may not stop.

When using WebFlux, verify:
- Does the cancellation signal actually propagate to outbound HTTP calls?
- Does the driver halt I/O or merely stop observing results?
- Do separately spawned background tasks receive the signal?
- Does an already-committed database write still need to finish emitting its event?

### 6.4. Spring MVC and Servlet Async

Async request timeouts can fire a Servlet lifecycle event, yet work running on a thread pool still needs an explicit cancellation mechanism. In synchronous MVC controllers, a Gateway timeout does not automatically halt the Java method.

Never infer from a server timeout property name that every controller has a hard execution cutoff unless the framework and exact configuration genuinely enforce it.

## 7. Client Timeout Examples with Java 21

Java `HttpClient` provides connection and request configuration:

~~~java
HttpClient httpClient = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(300))
    .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://inventory.example/reservations"))
    .timeout(Duration.ofMillis(900))
    .header("Content-Type", "application/json")
    .header("Idempotency-Key", "order-123-reserve-1")
    .POST(HttpRequest.BodyPublishers.ofString(
        "{\"orderId\":\"ord-123\",\"sku\":\"SKU-7\",\"quantity\":1}"))
    .build();

try {
    HttpResponse<String> response = httpClient.send(
        request,
        HttpResponse.BodyHandlers.ofString()
    );
    handleResponse(response);
} catch (HttpConnectTimeoutException ex) {
    // Failed to establish connection within configured limit.
} catch (HttpTimeoutException ex) {
    // Call exceeded wait limit per client API.
    // Must handle unknown state if command has side effects.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Caller stopped waiting; receiver may still be processing.
}
~~~

Production code must add imports and handle `IOException` properly. Connections may be reused; `connectTimeout` does not replace an overall deadline. Verify the exact scope of `request.timeout` over response headers and body in your JDK version, proxy setup, and `BodyHandler`. Nor does it prove the receiver stopped working.

### 7.1. Spring WebClient and Reactor Netty Example

~~~java
HttpClient netty = HttpClient.create()
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 300)
    .responseTimeout(Duration.ofMillis(700));

WebClient webClient = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(netty))
    .baseUrl("https://inventory.example")
    .build();

Mono<ReservationResult> result = webClient.post()
    .uri("/reservations")
    .header("Idempotency-Key", requestKey)
    .bodyValue(command)
    .retrieve()
    .bodyToMono(ReservationResult.class)
    .timeout(Duration.ofMillis(900));
~~~

Here:
- `CONNECT_TIMEOUT_MILLIS` governs Netty TCP connect.
- `responseTimeout` governs a form of Reactor Netty response wait.
- `Mono.timeout` sets a publisher/subscription-level wait limit.

Having three settings does not mean total call time equals their sum. Consider DNS, pooling, TLS, payload writes, response streaming, and exact library-version semantics. When the subscription times out, remote side effects can still continue.

### 7.2. Do Not Pick One Timeout for Every Dependency

A product recommendation service may run with a tight budget and fallback. A payment charge may require an `operationId` flow because outcomes can be indeterminate. A large report should become a background job. An upload needs distinct write timeouts, idle read timeouts, and total duration limits.

Configure timeouts by **operation criticality and SLO**, grounded in observed p95/p99 latency, fault tolerance, resource usage, and the cost of ambiguous outcomes.

## 8. Receiver-Side and Database Timeouts

Settings commonly called "server timeouts" can refer to:
- Time waiting to receive request headers/body.
- Keep-alive or idle connection timeout.
- Servlet async request timeout.
- Transaction timeout.
- Query/statement timeout.
- Lock wait timeout.
- Application-enforced business operation execution limits.

These are distinct bounds. A 5-second keep-alive timeout does not mean every HTTP handler aborts after 5 seconds.

### 8.1. JDBC and Database Query Cancellation

Some drivers/datastores support query timeouts or statement cancellation requests. This can free resources, but verify:
- Does the driver actually support and enforce it?
- Does the timeout cover a single statement or the entire transaction?
- If cancelled during `COMMIT`, how is final state confirmed?
- Do connections or locks linger after the error?
- Could transaction retries re-execute side effects?

Never assume a query timeout guarantees the transaction rolled back. Especially near `COMMIT`, the caller may not know the true outcome.

### 8.2. Local Transactions and the Outbox

Example of Order transitioning to `CONFIRMED`:

~~~text
BEGIN
  verify state and business evidence
  UPDATE orders SET status = CONFIRMED, version = version + 1
  INSERT INTO outbox (eventId, type, payload)
COMMIT
~~~

Even if the HTTP client timed out, the transaction can still commit. Once committed, a publisher must still emit the event written in the outbox; never delete it just because the caller stopped waiting. When commit status is unclear, use source-of-truth queries or reconciliation.

### 8.3. Avoid Holding DB Locks While Waiting on External Services

A dangerous pattern:

~~~text
BEGIN transaction
  SELECT order FOR UPDATE
  call payment provider (could wait 10 seconds)
  UPDATE order
COMMIT
~~~

The thread holds a database lock across unpredictable network waits, causing lock contention, deadlocks, and elevated tail latency. Split this into a transaction persisting `PENDING`, an idempotent provider call, and a transaction recording the result. Splitting requires a state machine and reconciliation rather than assuming ACID transactions span HTTP.

## 9. Retries After Timeouts Must Be Designed Around Semantics

Retries can improve resilience to transient faults, yet can also multiply load and create duplicate side effects.

If Gateway retries up to 3 times, Order retries 3 times, and Payment retries the provider 3 times, one initial request can cause **27 deep-layer attempts** in the worst case. This illustrates amplification math, not a prediction for a specific system.

### 9.1. Retrying by Operation Type

| Operation | Approach |
|---|---|
| Safe data GET | Can apply bounded retries within the deadline |
| `operationId` lookup | Can poll/backoff per contract |
| Idempotent write with stable key | Can retry when the owner enforces deduplication |
| Side-effecting POST without key | Never retry blindly after timeout |
| Charge/Refund | Retry only per Payment/provider contract, paired with status lookup |
| Streaming/upload | Must know whether resume is supported or restart is required |
| Long-running task | Use `operationId` and dedicated controls; avoid holding HTTP open |

### 9.2. Backoff and Jitter

When retries are appropriate, include:
- Bounded attempt count.
- Exponential backoff or equivalent policy with jitter.
- Never resetting the overall deadline on retries.
- Reusing the exact same idempotency key for the same intent.
- Retrying only errors classified as transient.
- A retry budget or circuit breaker when downstream is overloaded.
- Logging attempt number and final outcome per logical operation.

If one attempt needs at least 500 ms while only 50 ms remain on the deadline, do not start another attempt only to trigger another timeout. Still, if intent was durably persisted, the server workflow may need to complete or reconcile.

## 10. Circuit Breakers, Bulkheads, and Overload

Timeouts bound **one wait**. Circuit breakers pause calls to a failing dependency; bulkheads isolate concurrent work; rate limiting caps admission rate.

They complement each other:

    Caller
      |
      +-- Check deadline
      +-- Rate / concurrency limit
      +-- Circuit breaker
      +-- Transport timeout
      +-- Downstream

If Payment slows to 30 seconds, 200 Order threads can get pinned even if Payment eventually replies. At 20 requests/second, the intuition of arrival rate × duration shows concurrent requests can exceed 200 very quickly. Proper timeouts and concurrency caps protect the system, alongside fixing why Payment slowed down.

**Fallbacks are valid only when the substitute result makes business sense.** A recommendation timeout can omit recommendations; a dashboard timeout can show a cached snapshot with a timestamp. A Payment timeout must never guess "paid" or "unpaid"; an Inventory timeout must never assume "stock reserved".

## 11. Idempotency and the `UNKNOWN` State

For side-effecting commands, **business intent identity** must be decoupled from a single network call.

Example:

    Intent: Charge order ord-123, amount 500000 VND
    Idempotency-Key: charge-ord-123-attempt-1

If the caller times out, retries for the same intent use the **same key** and same payload per Payment's published rules.

The owning service must define:
- Key scope by tenant, caller, command type, and resource.
- What result is returned for same key / same payload.
- How same key / different payload is rejected.
- Key retention TTL and post-expiration behavior.
- How concurrent requests with the same key are deduplicated via constraints/transactions.
- Whether external providers support idempotency or require reconciliation.

### 11.1. A Contract with `operationId`

~~~http
POST /payments/operations
Idempotency-Key: charge-ord-123-attempt-1
Content-Type: application/json

{
  "orderId": "ord-123",
  "amountMinor": 500000,
  "currency": "VND"
}
~~~

Server can return:

~~~http
HTTP/1.1 202 Accepted
Location: /payments/operations/pay-op-77
Content-Type: application/json

{
  "operationId": "pay-op-77",
  "status": "PROCESSING"
}
~~~

State transitions can follow:

    ACCEPTED -> PROCESSING -> CAPTURED
                    |
                    +-------> FAILED
                    |
                    +-------> NEEDS_RECONCILIATION

If the initial POST timed out, the caller can query status using `operationId` or the idempotency key per contract. Never create a new charge with a fresh key merely because no reply arrived.

### 11.2. Cancelling a Payment Is Not a Refund

An HTTP cancel or `Future` cancel does not mean a captured charge was refunded. Once a provider has captured funds, the system may need an explicit Refund operation per Payment rules, with its own authorization, amount, and idempotency.

## 12. Cancelling Long-Running Work as a Business Operation

A report export job may run for minutes. Instead of keeping HTTP open continuously:

1. `POST /exports` records the job and returns an `operationId`.
2. A worker executes incrementally within separate resource bounds.
3. `GET /exports/{id}` returns status.
4. `POST /exports/{id}/cancel` requests cancellation.
5. The worker checks the cancel flag at safe checkpoints.
6. The server records `CANCELLED` if stopped cleanly, or returns `COMPLETED` if already finished.

Distinguish:
- **`CANCEL_REQUESTED`:** Request arrived.
- **`CANCELLING`:** Executing stop steps and cleanup.
- **`CANCELLED`:** Stopped per contract.
- **`COMPLETED`:** Valid result already produced; may no longer be cancellable.
- **`FAILED`:** Work errored; side-effect status must be confirmed separately.

Job cancellation may require cleaning temp files, releasing reservations, or compensating. Never simply delete the job record and assume all effects vanished.

## 13. Proxies, Gateways, and HTTP Statuses

A request can be bounded across multiple layers:

    Browser
       |
    CDN / Load balancer
       |
    API Gateway
       |
    Service A / HTTP client
       |
    Service B / Database

If Gateway times out before Service A, users may receive **`504 Gateway Timeout`** while A keeps processing. If A enforces a tighter wait limit, it can return a controlled error before Gateway cuts off, though it must still manage unknown business state.

Common codes:
- **`408 Request Timeout`:** Usually relates to the server not receiving the full request from the client in time; not a general code for downstream timeouts.
- **`504 Gateway Timeout`:** Gateway/proxy did not receive an upstream response in time.
- **`503 Service Unavailable`:** Service temporarily unable to serve, e.g., overload or maintenance.
- **`502 Bad Gateway`:** Gateway received an invalid upstream response or communication error.
- **`499`:** Non-standard log code used by some proxies when the client closes the connection; not a standard HTTP status for applications to emit.

Actual mappings depend on proxy/framework behavior. HTTP status alone cannot determine transaction state at the receiver.

### 13.1. Idle Timeouts in Streaming

SSE, HTTP streaming, or large file transfers must distinguish idle silence between data chunks from total duration limits. Heartbeats can keep connections from appearing idle at intermediary layers without completing business work. Streaming APIs need policies for slow consumers, backpressure, and stream closure.

## 14. When to Keep Synchronous vs. Switch to Asynchronous?

Keep calls synchronous when:
- The caller genuinely needs the result before continuing.
- Processing time is short with a latency distribution fitting the budget.
- On timeout, outcomes can be handled safely.
- It does not create an overly deep synchronous dependency chain.

Move to asynchronous operations when:
- Work routinely exceeds user-acceptable deadlines.
- External side effects cannot be cancelled via HTTP.
- Multi-step retries, reconciliation, or compensation are needed.
- Users can accept an ID and track status later.
- Holding connections open puts heavy pressure on threads and pools.

**Switching to async does not automatically make business logic correct.** You still need state machines, idempotency, message ordering, outbox, retries, and monitoring. The benefit is decoupling HTTP wait times from job lifecycles.

## 15. Observability: Measure Each Stage Instead of One "Timeout" Metric

Useful signals:

| Metric / Trace Event | What It Reveals |
|---|---|
| Pool acquire wait and pending count | Are connections exhausted? |
| DNS lookup latency | Are hostnames resolving quickly? |
| TCP connect attempts/timeouts | Are new connections failing? |
| TLS handshake failures/latency | Are issues in security/certs/network? |
| Request write duration | Are uploads stalling? |
| Time to response headers | How slow is server routing/processing? |
| Response body read/idle time | Is the stream hanging or reading slowly? |
| End-to-end request duration | Are deadlines/SLOs being met? |
| Remaining deadline by hop | Which layer consumes most budget? |
| Server queue time/processing time | Is work waiting on threads or resources? |
| Caller timeout and server observed cancel | Are cancellation signals observed? |
| Work completed after caller left | Are side effects continuing past timeouts? |
| Retry attempts/amplification | Are retries adding overload? |
| Idempotency hits/conflicts | Is deduplication working? |
| Unknown outcomes and reconciliation backlog | How many operations have undetermined status? |
| DB lock wait/query timeout | Is the datastore bottlenecked? |

### 15.1. Distinguish Trace IDs from Idempotency Keys

Trace IDs correlate spans across a call chain; network retries can create separate spans. Idempotency keys identify **the same business intent** and must stay stable across retries. Using a fresh trace ID as a fresh idempotency key on every retry breaks deduplication.

### 15.2. Sample Trace

    Trace checkout-42
      Gateway                     0..1000ms
        Order                    10..980ms
          Inventory              50..260ms
          Payment               300..960ms
            Provider            400..>1000ms
        Order client timeout    960ms

Payment may finish after Order's initial call trace ends. Use `operationId`/correlation IDs to link delayed outcomes and audits.

### 15.3. Avoid Misleading Metric Names

A metric named `cancelled_requests_total` might only count **callers that stopped waiting**. Separate:
- Cancellation requested.
- Receiver observed cancellation.
- Work stopped before side effect.
- Operation completed after cancellation.
- Compensation requested/completed.

Never lump all of those into "cancelled successfully".

## 16. Testing Timeouts, Cancellation, and Business Outcomes

Do not only test that `HttpTimeoutException` is thrown; verify receiver-side state.

| Scenario | What Must Be Verified |
|---|---|
| Pool full, cannot acquire connection | Acquire timeout fires and resources are released |
| Slow DNS | Overall deadline is respected per design scope |
| TCP unreachable | Connect timeout distinguished from HTTP errors |
| Slow TLS handshake | Appropriate handshake limit enforced |
| Server delays headers | Client expires per configured semantics |
| Trickled response body | Idle timeout differs from overall deadline |
| Gateway expires before service | Server may continue; state remains queryable |
| Client closes socket during CPU work | Task detects cancel at cooperative points and stops safely |
| Timeout right before `COMMIT` | Do not assume rollback; verify data |
| Timeout right after `COMMIT` | Idempotent retry creates no new effect |
| Provider captures money with late reply | Caller uses `UNKNOWN`/`PENDING` and queries rather than charging again |
| Two concurrent retries with same key | Exactly one business effect |
| Consumer receives duplicate event | No duplicate side effects at consumer |
| Task cancelled mid-way | Cleanup/compensation matches exact state |
| Sustained timeouts | Threads, pools, memory, and subscriptions do not leak |

Use mock HTTP servers to deliberately delay headers/bodies, fault-injecting proxies, and real datastores to test transactions. For Payment, use sandboxes or simulated providers. Concurrency tests must use real concurrency; sequential unit tests do not prove race-condition deduplication.

### 16.1. A High-Value Test Scenario

1. Send `ChargePayment` with key `K`.
2. Trigger a client timeout after the provider commits the charge but before the response reaches Order.
3. Verify Order records an undetermined outcome.
4. Resend with the same key `K`.
5. Confirm Payment does not create a second charge.
6. Poll `operationId`; final state is `CAPTURED` exactly once.
7. Confirm events/outbox and accounting systems receive the contract-compliant result.

This tests **business correctness under timeouts**, not merely HTTP library settings.

## 17. Example: A Safer Checkout Design

A common naive design:

    POST /checkout
      -> Order creates order
      -> Inventory reserves stock
      -> Payment calls provider (wait up to 30s)
      -> Notification sends email
      -> Return "Success"

If Gateway times out at 3 seconds, Order may still call Payment and send the email. When the user clicks retry, duplicate orders or duplicate charges can occur.

A state-driven design:

    Client -- POST /checkout, idempotencyKey --> Order
                                    |
                                    +-- Commit order=PENDING
                                    +-- Outbox / start workflow
    Client <-- 202 + orderId + status=PENDING

    Workflow:
      Order -> Inventory: ReserveStock(orderId, stable key)
      Inventory -> Order: Reserved / Rejected / Pending

      Order -> Payment: Charge(orderId, stable key)
      Payment -> Order: Captured / Failed / Pending

      Order: confirm final state per state machine
      Notification: consume OrderConfirmed, send email

This fits well when dependencies have high latency or uncertain outcomes. When business rules and SLOs permit fast synchronous replies, a synchronous path remains viable using the same idempotency, deadline, and state principles.

### 17.1. Inventory Timeout

Order must not conclude Inventory did not reserve stock. It queries the reservation by key, awaits an event, or enters a verification state. If the order is cancelled while a reservation exists, Order requests `ReleaseReservation`; Inventory must execute releases idempotently without adding stock back twice.

### 17.2. Payment Timeout

Order transitions to `PENDING_PAYMENT_VERIFICATION` or equivalent and continues checking Payment's result. Payment must manage idempotency with the provider rather than generating fresh retry keys recklessly.

### 17.3. User Requests Cancellation

If the workflow has not started payment, Order can cancel per policy. If the provider already captured funds, a cancel request triggers a refund rather than rollback. UI should distinguish `CANCEL_REQUESTED`, `CANCELLING`, `CANCELLED`, and `REFUND_PENDING` when required by business rules.

## 18. Common Misconceptions

**"A 1-second connect timeout means the whole HTTP call takes at most 1 second."** False; pool wait, DNS, TLS, request write, response wait, and processing also apply.

**"A 2-second read timeout means the response body always finishes in 2 seconds."** Not necessarily; many read timeouts measure silence gaps between reads.

**"If the caller timed out, the server stopped."** False; the server may still be executing CPU work, transactions, or provider calls.

**"`Future.cancel(true)` will interrupt and roll back everything."** False; Java cancellation depends on task cooperation and never undoes external I/O automatically.

**"Reactive timeout means every side effect is cancelled."** False; only the subscription and cancellation-aware sources react.

**"Gateway returning 504 means Payment failed."** False; 504 reflects the gateway's wait limit.

**"Dropping the connection cancels a committed transaction."** False; committed transactions remain valid and must be handled properly.

**"More retries always mean higher reliability."** False; retries can cause retry storms and duplicate transactions.

**"Raising timeouts to 60 seconds reduces incidents."** It can pin resources longer and worsen overload.

**"Having a circuit breaker eliminates the need for timeouts."** False; blocking new calls does not bound already-hanging calls.

**"Server timeout is a single generic parameter."** False; request receive, async execution, DB queries, transactions, and keep-alive all have distinct semantics.

**"Once headers arrive, the response is done downloading."** False; body streaming can stall or slow down independently.

## 19. Design Process for a Synchronous Call Path

### Step 1 — Identify the Operation's Effects

Is this a safe GET, idempotent command, side-effecting write, or long-running workflow? If side effects exist, can outcomes be queried by ID?

### Step 2 — Map the Hops

List Client, Gateway, services, proxies, connection pools, databases, and providers. Mark where requests start, where commits occur, and where callers receive replies.

### Step 3 — Choose the Overall Deadline

Base it on product goals and observed latency data. Reserve budget for serialization/response and avoid re-granting the full deadline at each hop.

### Step 4 — Configure Per-Stage Timeouts

Separate pool acquire, DNS, TCP connect, TLS, write, response/read, and body limits. Document exact semantics for the client library/version.

### Step 5 — Define Timeout Behavior

For non-critical GETs, fallbacks may work. For side-effecting commands, use `UNKNOWN`/`PENDING`, idempotency keys, and status queries. Never assume timeout equals rollback.

### Step 6 — Define Cancellation Scope

Specify what stops cooperatively, what must finish after commit, and what needs compensation. For long business processes, expose dedicated cancel APIs.

### Step 7 — Retries and Overload Protection

One retry-owning layer, bounded attempts, backoff/jitter, same key for same intent, remaining deadline checks, plus circuit breakers and bulkheads where appropriate.

### Step 8 — Verify

Test faults before and after commit, slow response headers/bodies, cancellations, delayed provider results, concurrent retries, and resource cleanup. Measure on both caller and receiver.

## 20. Architecture Decision Record (ADR) Template

~~~text
ADR: Timeout, Deadline, and Cancellation for <operation>

Business goal / SLO:
Caller and receiver:
Hops (Gateway, proxies, services, DB, providers):
Operation type and side effects:
Operation ID / idempotency key:
Decision point and commit point:
Pool acquire timeout:
DNS / TCP connect / TLS handshake timeouts:
Request write / response headers / body read timeouts:
Overall deadline and cross-hop propagation:
Remaining deadline check before each step:
Concurrency limit / bulkhead / circuit breaker policy:
Retry owner, max attempts, backoff, retryable errors:
Business-valid fallbacks:
Behavior when request was not sent:
Behavior when sent with unknown outcome:
Behavior when receiver already committed:
Server-side cancellation signal and safe checkpoints:
Non-cancellable work and compensation workflow:
Status query / reconciliation:
Metrics, tracing, alerts, and cleanup:
Defined fault tests:
Risks and review date:
~~~

## 21. Lab Exercise: A Timed-Out Payment Capture

A store has `Gateway → Order → Payment → Provider`. Assumptions:
- Gateway sets an overall timeout of 2,000 ms.
- Order calls Payment with a 1,500 ms response timeout.
- Payment spends 200 ms locally and calls Provider, which can take 2,500 ms.
- Provider may capture payment successfully yet reply late.
- Order currently retries the same charge twice using a **new key** on each attempt.
- Payment's HTTP client sets a 500 ms TCP connect timeout with no pool acquire limit.
- Operations only has a `payment_error_total` metric.

**Tasks:**
1. Draw the timeline when Provider commits the charge at 1,800 ms and replies at 2,300 ms. What do Order and Gateway observe?
2. Distinguish the 500 ms connect timeout, pool acquire wait, and 1,500 ms response timeout.
3. Explain why retrying with a new key can double-charge. Propose an `operationId` and stable key.
4. Propose an overall deadline and remaining-budget propagation across services.
5. When Order closes the socket after 1,500 ms, is Spring MVC Payment guaranteed to stop? Why or why not?
6. If Provider already captured funds, is an HTTP cancel request equivalent to a refund?
7. Design states `PROCESSING`, `CAPTURED`, `FAILED`, and `NEEDS_RECONCILIATION`.
8. Add metrics for pool wait, connect, response, timeouts, observed cancellations, and work completing after caller timeout.
9. Write three tests: timeout before commit, timeout after provider commit, and two concurrent retries with the same key.
10. Propose when to return `202 + operationId` instead of holding HTTP open until Provider finishes.

**Approach hint:** When payment capture outcome is uncertain, Order should keep `PENDING_PAYMENT` or `NEEDS_VERIFICATION` and query Payment. Payment uses a stable `paymentAttemptId`/idempotency key with the provider; timeouts only halt waiting on the caller side. When operations can exceed deadlines, async processing preserves recoverable state and avoids holding connections too long.

## 22. Key Takeaways

1. Connection timeouts, pool waits, DNS, TLS, response timeouts, and overall deadlines are distinct mechanisms.
2. Document exact start/end points for every timeout in the library being used.
3. End-to-end deadlines bound wait budgets and prevent each hop from extending the request.
4. Caller wait expiration never proves the receiver stopped or rolled back.
5. Receiver-side cancellation has limits; threads, Futures, reactive streams, databases, and providers have different cancellation capabilities.
6. Committed side effects must be recorded, queryable, and reconciled even after the caller gives up.
7. Retries are safe only per business contract, using stable identity and idempotency.
8. Circuit breakers, bulkheads, and retry controls complement timeouts in preventing cascading failures.
9. Long-running work should use asynchronous operations with explicit states and cancel requests.
10. Tests must verify real receiver-side data and effects, not just client exceptions.
