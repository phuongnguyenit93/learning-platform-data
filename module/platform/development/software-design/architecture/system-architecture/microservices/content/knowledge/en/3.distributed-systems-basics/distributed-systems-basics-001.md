# Latency, Packet Loss, and Network Reliability Limits

## 1. Why Does the Network Change How Microservices Are Designed?

In a monolithic application, many components communicate via function calls within the same process. When split into microservices, a business call becomes communication over the network: resolving the service address, establishing a connection, authenticating, transmitting data, waiting for the receiving side to process, and receiving a response. Each step can be slow, fail, or become overloaded.

**The network has latency, can lose packets, can drop connections, and does not give the application an absolute guarantee that a request was processed exactly once.** This is a property that must be anticipated from design time, not a rare exception to handle only after deployment.

For example, Order Service calls Inventory Service to reserve two items for an order. Inventory records the reservation, but the response packet is lost, causing Order to time out. If Order automatically retries with a new reservation ID, Inventory may reserve the stock twice. If Order immediately marks the order as failed, the two services may have inconsistent state. What needs to be solved includes both network issues and **business correctness after failure**.

This lesson explains:

- How **latency** forms and accumulates across services.
- How **packet loss** affects TCP, HTTP, gRPC, and response time.
- Why a **timeout does not prove the server has not processed** the request.
- How to use **deadlines, retries, backoff, idempotency, circuit breakers, bulkheads**, and recovery strategies.
- How to measure and verify reliability using metrics, tracing, load testing, and fault injection.

## 2. Distinguishing Latency, Bandwidth, and Throughput

**Latency** is the time required to complete an operation from the start measurement point to the end measurement point. For an API, it is typically the time from when the client sends the request until it receives the full response or gets the result according to the measurement convention.

**Bandwidth** is the data transmission capacity of a link per unit of time, typically expressed in bits per second. **Throughput** is the actual amount of data or number of operations completed within that time. High theoretical bandwidth does not automatically produce low latency.

For example: sending a request with a small payload over an inter-region network link can take significant time due to distance and handshake round trips even with abundant bandwidth. Conversely, an endpoint located close to the client can still be slow if its thread pool or connection pool is saturated.

Three components of network latency are commonly referenced:

| Component | Nature | What Increases It |
| --- | --- | --- |
| Propagation delay | Time for a signal to travel across distance | Long routes, different geographic regions |
| Transmission delay | Time to push the bits of a packet onto the link | Large packets, low link speed |
| Queueing delay | Time a packet/request waits for resources to serve it | Congestion, bursts, full pools |

In addition, there is processing at network devices, serialization/deserialization, encryption, database operations, and business logic. Evaluating a request end-to-end requires looking at the entire path, not just ping metrics.

### 2.1. Round-Trip Time (RTT)

**RTT** is the round-trip time of one exchange between two points, depending on the measurement method and protocol. Protocols requiring acknowledgments or handshakes can incur additional RTT overhead. When two services are far apart, a chain of multiple synchronous calls can accumulate significant latency even if each endpoint processes very quickly.

Do not use a fixed RTT value for every cloud, region, or environment. Measure from the **actual caller location**, over the **actual connection path**, under meaningful load conditions.

### 2.2. Response Time Model of an API

It can be conceptualized as:

~~~text
API end-to-end latency =
    queue/wait at client
  + DNS resolution (if needed)
  + connection/TLS setup (if not reused)
  + request transfer
  + proxy/gateway waiting
  + server queueing and processing
  + downstream dependency latency
  + response transfer
  + client-side processing
~~~

This is a conceptual diagram. In practice, some phases run in parallel, some are cached, and each measurement tool may place boundaries differently. You should not take numbers from multiple tools and add them mechanically when they overlap.

## 3. Latency in a Microservices Call Chain

Suppose an ordering flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant I as Inventory Service
    participant P as Payment Service
    C->>O: Create order
    O->>I: Reserve stock
    I-->>O: Reservation ID
    O->>P: Process payment
    P-->>O: Result
    O-->>C: Order status
~~~

If Order must wait for Inventory before calling Payment, the wait times of both dependencies usually contribute to the total request time. Adding network calls can increase latency and add failure points. If Payment uses an external payment provider, external latency also affects Order's response.

**Two dependency patterns:**

- **Sequential calls:** B must complete before C. Response time is affected by the entire chain.
- **Parallel fan-out:** B and C can be called concurrently. Total wait time usually depends on the slowest branch; if all must succeed, risk also depends on all branches.

An illustrative probability example: if each independent call has a 1% probability of exceeding a threshold and a request must wait for 20 calls, the probability of at least one slow call is approximately 1 − 0.99^20 = 18.2%. Real failures may be correlated due to shared databases, proxies, or networks; do not use this hypothetical calculation in place of measurement.

### 3.1. Tail Latency

Average latency can hide very slow requests. Systems commonly measure percentiles:

| Metric | Meaning |
| --- | --- |
| p50 | 50% of observations have latency not exceeding this threshold |
| p95 | 95% of observations do not exceed this threshold |
| p99 | 99% of observations do not exceed this threshold |
| p99.9 | Used to monitor the far tail when enough samples are available |

For example, an API has a p50 of 40 ms but a p99 of 1,800 ms: most requests appear fast, yet a group of users still waits a long time. Root causes must be investigated through traces, pool waits, database locks, runtime pauses, congestion, or slow dependencies.

**You cannot add the p99 of each service and treat it as the p99 of the entire request.** The percentile of a sum depends on the joint distribution, correlation between steps, and coordination pattern. Measure end-to-end latency alongside individual dependency spans.

### 3.2. Reducing Network Round Trips

Several ways to reduce latency consistent with business requirements:

1. Avoid splitting services too finely such that one use case must call many services just to read an aggregate.
2. Limit unnecessary sequential synchronous calls; call truly independent dependencies in parallel.
3. Consolidate appropriate queries into a single API on the service that owns the data instead of many small requests.
4. Use bounded read models or caches with appropriate refresh policies where suitable.
5. Reuse connections and avoid unnecessary repeated DNS lookups/handshakes.
6. Use messaging/background processing when work does not need to finish before returning a response.

However, asynchronous processing changes semantics: a **"accepted for processing"** response differs from **"business operation completed successfully"**. Do not improve latency metrics by reporting completion early when the system has not actually finished.

## 4. What Is Packet Loss?

**Packet loss** occurs when a data packet fails to reach its destination or is dropped on a link or at a processing device. Common causes include:

- Full router/switch or kernel buffers during congestion.
- Wireless interference, weak signal, or roaming between access points.
- Faulty physical links or unstable network hardware.
- Firewalls, load balancers, NAT, or routing configurations affecting traffic.
- Mismatched MTU or fragmentation/path issues causing errors.
- Overloaded receiver or intermediate devices.
- Route changes or brief disconnections.

**Packet loss at the network layer does not equate to a completely lost HTTP request.** Many transport protocols have retransmission mechanisms. What the application observes may be increased latency, timeouts, connection resets, interrupted streams, or incomplete responses.

Conversely, an HTTP 504 is not enough to conclude packet loss: the server may be waiting on a database, thread pool, queue, or third-party API.

### 4.1. How Does TCP Handle Packet Loss?

TCP provides an **ordered** byte stream and uses sequence numbers, acknowledgments, retransmission, and flow/congestion control to recover from some losses while the connection remains alive. When a segment is lost, the sender can retransmit. The application usually observes **slowness** rather than seeing individual lost packets.

TCP still has limits:

- Connections can be reset, closed, or permanently interrupted.
- Writing data to a socket does not prove the receiving application has processed or committed it.
- A missing byte segment can force subsequent arriving data to wait to preserve order (head-of-line blocking).
- Congestion control can reduce sending rate when congestion is detected.

HTTP/2 multiplexes multiple streams over a single TCP connection, so when TCP is missing data, a loss at the TCP layer can simultaneously affect streams sharing that connection. HTTP/3 uses QUIC over UDP with a different stream multiplexing approach to reduce some forms of inter-stream blocking; this **does not make HTTP/3 immune to packet loss or network errors**.

### 4.2. UDP and QUIC

UDP is a datagram protocol that does not inherently provide retransmission and ordering guarantees like TCP. Applications can build recovery mechanisms at a higher layer or tolerate losing some packets for real-time use cases.

QUIC runs over UDP but provides many mechanisms for reliability, security, flow control, and congestion control itself. Therefore, "using UDP" alone does not indicate an application's level of reliability.

For microservices, it is important to distinguish **transport reliability** from **business correctness**: TCP/QUIC cannot replace mechanisms ensuring that an order creation, stock reservation, or payment command is not executed twice due to retries.

## 5. Partial Failure: Failures Affecting Only Part of the System

In a distributed system, one service may remain healthy while another is unreachable. Several failure modes:

| Scenario | What the Client Observes | What Remains Unknown |
| --- | --- | --- |
| DNS returns no result | Cannot resolve service address | Whether the target service is running |
| Connect timeout | Could not establish connection in time | Whether target is dead, route blocked, or overloaded |
| Connection refused | Connection rejected | Whether cause is app, port, proxy, or policy |
| TLS handshake error | Could not establish encrypted session | What issue exists with cert, identity, or protocol |
| Read/request timeout | No result within the time limit | Whether the server processed the request |
| Connection reset | Part of connection closed abnormally | Whether the server committed data beforehand |
| HTTP 503 | Endpoint temporarily unavailable | Which retries are safe per contract |
| HTTP 429 | Rate limit exceeded or throttled | Appropriate time and rate to retry |
| Late/duplicate message | Consumer receives event at unexpected time | Whether the event already caused a side effect |

**A timeout is a state where the caller does not yet know the outcome within the time limit, not proof that the receiver did not execute it.** This distinction is especially critical for operations with side effects.

### 5.1. Example of an Indeterminate State

~~~text
T0: Order sends POST /payments with paymentId=P-8421
T1: Payment receives request and checks idempotency
T2: Payment persistently records result or calls provider
T3: Connection is lost before response reaches Order
T4: Order times out
~~~

At T4, Order has no basis to conclude the payment was not processed. If it sends a new request with a different paymentId, it risks creating two transactions. If it treats the timeout as a final failure, the order screen may disagree with the actual payment outcome.

A sound design has a **stable operationId/paymentId**, persists state durably, handles duplicate requests, and provides status lookup APIs, authenticated callbacks, or reconciliation mechanisms to determine the final outcome.

## 6. Timeouts: Do Not Wait Indefinitely

A **timeout** places a wait limit on an operation or communication phase. It prevents threads, sockets, connections, or queues from being held indefinitely when a dependency is slow.

Common timeouts include:

- **Connect timeout:** time waiting to establish a connection.
- **TLS handshake timeout:** time waiting to negotiate the encrypted session.
- **Read/socket timeout:** time waiting to read data; semantics depend on the library.
- **Request/response timeout:** time waiting for a request's result.
- **Connection pool acquisition timeout:** time waiting to obtain an available connection from the pool.
- **Overall deadline:** final cutoff time for the entire operation, including dependencies and retries.

Configuration names vary across HTTP clients, gRPC, reverse proxies, and frameworks. Read the actual contract: some read timeouts count time between reads rather than necessarily bounding the total request duration.

### 6.1. Overly Long Timeouts Cause Cascading Failures

Suppose Order Service has 100 worker threads. When Payment becomes slow, all threads may be held for 20 seconds waiting for responses. New requests begin queueing, connection pools exhaust, and other endpoints slow down as well. Even if CPU is not maxed out, the application can become nearly unresponsive.

Timeouts help release resources or return an appropriate status. However, overly short timeouts reject valid requests and can trigger excessive retries that worsen the situation. Choose values using **latency metrics, business deadlines, and operation risk**.

### 6.2. Setting a Latency Budget

Suppose the response target for an order creation API is 1,100 ms under defined conditions. An illustrative budget:

| Step | Budget |
| --- | ---: |
| Gateway + authentication | 80 ms |
| Logic and data at Order | 130 ms |
| Inventory | 250 ms |
| Payment | 450 ms |
| Network/serialization variance and reserve | 190 ms |
| **Total** | **1,100 ms** |

These numbers are illustrative; they must be verified under real load and product SLOs. If three dependencies are sequential and each has a 1,100 ms timeout, total time can far exceed the client's limit. Use a **shared deadline**, allocate budgets sensibly, and propagate the remaining deadline when the protocol supports it.

### 6.3. Deadlines and Cancellation

A deadline is the final point in time when a result is still useful. A service calling downstream dependencies should compute the **remaining** time rather than starting a fresh full timeout. If the overall deadline is about to expire, it can decline to dispatch work that cannot finish in time.

Cancellation can help reduce wasted work, but it **is not a transaction rollback**. The server may have already committed before learning the client stopped waiting, or may have already called an external system. Correctness after cancellation still requires business state, idempotency, and reconciliation.

## 7. Retries: Use Conditionally, Do Not Retry Forever

**Retries** can overcome transient errors such as brief connection drops, 503s, or certain read failures. However, retries also increase load, generate duplicate requests, and prolong outages.

A retry policy needs to answer:

1. Which errors are considered transient and **eligible for retry**?
2. Does the operation have side effects? Is there true **idempotency**?
3. What is the maximum number of attempts?
4. How long to wait between attempts, and are backoff and jitter used?
5. Does total retry time stay within the overall deadline?
6. Have proxies/SDKs/gateways already retried, avoiding multiple layers retrying simultaneously?
7. When receiving 429 or `Retry-After`, how should rate limiting be respected?
8. When the outcome remains ambiguous, how is status queried or marked pending?

### 7.1. Retry Storms and Retry Amplification

If an upstream call to a downstream fails and 1,000 clients retry immediately at once, the recovering downstream receives a burst of traffic and easily overloads again.

If the Gateway allows up to 3 attempts and Order Service also allows up to 3 attempts to Inventory, one request can result in **9 calls to Inventory** in the worst case, not counting SDK retries. One failing component can multiply total traffic severalfold. Assign retries at the appropriate layer and enforce a shared retry budget.

### 7.2. Exponential Backoff and Jitter

~~~text
delay(attempt) = min(maxDelay, baseDelay × 2^(attempt - 1))
wait = random(0, delay(attempt))   // e.g. full jitter
~~~

Backoff increases the delay between attempts; jitter prevents many clients from retrying in lockstep. The formula illustrates the principle and does not mean you should always retry after every error type. Limiting total attempts, deadline, and cost is mandatory in real implementations.

### 7.3. Error Handling Table by Semantics

| Result | Handling Approach |
| --- | --- |
| Brief connection error before request is sent | May retry per policy and budget |
| Timeout after sending payment POST | Ambiguous state: look up operation; replay safely only per idempotency contract |
| HTTP 503 | May retry with limits if dependency allows |
| HTTP 429 | Reduce load, honor `Retry-After`, do not amplify synchronized retries |
| HTTP 400 due to invalid request | Fix data, do not retry same payload |
| HTTP 401/403 | Handle authentication/authorization, avoid retry loops |
| HTTP 409 due to business conflict | Resolve conflict per contract |
| Misconfigured DNS | Fix configuration; aggressive retries will not help |
| Broker redelivers same event | Consumer needs deduplication/idempotency |

Do not infer retry policy solely from HTTP status; you must know whether the server has already processed side effects and understand endpoint semantics.

## 8. Idempotency: Resolving Duplicate Effects Under Network Uncertainty

**Idempotency** at the business layer means multiple executions of the same identified request do not multiply unintended effects. A retried payment command must not create another charge.

Example API:

~~~http
POST /v1/payments
Content-Type: application/json
Idempotency-Key: order-8421-payment-1

{
  "paymentId": "P-8421",
  "orderId": "8421",
  "amount": 250000,
  "currency": "VND"
}
~~~

An idempotency key does not work by itself if the server merely receives the header and ignores it. The Payment side needs mechanisms to:

- Maintain durable operation identification with a clear key scope.
- Check and lock to prevent two concurrent duplicate requests from becoming two transactions.
- Store status and results that can be returned for repeated requests.
- Detect the same key with a different payload; return conflict per contract.
- Define key retention TTL and behavior while an operation is still in progress.
- Protect internal transactions, coordinate with third-party providers, and reconcile on failure.

An appropriate state after a network timeout can be **PENDING_CONFIRMATION**. The system continues querying, processing authenticated callbacks, or running reconciliation rather than guessing that the request failed.

### 8.1. Difference Between Transport Guarantees and Business Guarantees

TCP delivers bytes reliably within the bounds of a connection, but does not prove the server committed the order. An HTTP 200 may confirm receipt per contract, yet background work may still be incomplete. A broker has its own delivery semantics, yet side effects in a database or external API can still be duplicated when a consumer retries.

The phrase "exactly once" must specify its **scope of guarantee**. Achieving a non-duplicated business effect usually requires an operation ID, transactions/data constraints, deduplication, and state recovery mechanisms; you cannot simply pick a transport protocol and assume it handles this.

## 9. Reliability Patterns: Containing Cascading Failures

The mechanisms below solve different problems:

| Mechanism | Role | Limitation |
| --- | --- | --- |
| Timeout | Prevents unbounded waiting | Does not determine business effect after failure |
| Deadline propagation | Avoids resetting time budgets across hops | Does not auto-rollback committed work |
| Retry budget | Caps retry count and cost | Does not fix permanent misconfigurations |
| Circuit breaker | Temporarily stops calling heavily failing dependencies | Does not replace timeouts or idempotency |
| Bulkhead | Isolates threads/connections/concurrency per group | Requires proper sizing |
| Bounded queue | Prevents queued work from growing unbounded | Must have rejection/backpressure behavior |
| Rate limiting | Limits requests by capacity/quota | Needs priority and fairness rules |
| Load shedding | Drops lower-priority work under overload | Must not drop critical work uncontrollably |
| Graceful degradation | Continues critical functions when auxiliary parts fail | Must not corrupt business consistency |
| Cache/read model | Reduces some synchronous calls | Must manage stale data and invalidation |

### 9.1. Circuit Breaker

A circuit breaker typically monitors errors/latency over a window, temporarily halts sending requests when a dependency repeatedly fails, and later allows a small number of probe requests to check recovery. This prevents upstream services from wasting resources and reduces load on a struggling downstream.

A circuit breaker cannot determine whether an order was created or a payment succeeded. For operations with side effects, intermediate states and reconciliation are still required after failure.

### 9.2. Bulkhead and Concurrency Limits

If Order shares a single pool for Catalog, Inventory, and Payment, when Payment slows down it can exhaust all connections and impact other operations. Separating pools/limiters by dependency isolates faults.

Limits must be sized according to capacity, wait times, and bursts. By Little's law, in a stable system, the average number of concurrent requests is approximately **throughput per second multiplied by time spent in the system**. For example, 100 requests/second and 0.2 seconds correspond to about 20 concurrent requests on average, though averages alone are insufficient for sizing pools under peak load or high tail latency.

### 9.3. Graceful Degradation

A slow Recommendation Service does not have to fail checkout; the UI can hide product recommendations or fall back to an approved alternative list. However, a payment confirmation call cannot be replaced with a "fake success" result just to keep the UI smooth.

**Classify mandatory capabilities versus degradable capabilities** by business rules before choosing fallbacks.

## 10. Synchronous and Asynchronous Communication Under Faulty Networks

Synchronous communication (REST/gRPC request-response) fits when an immediate result is required, the operation is short, and failures can be handled within the deadline. Asynchronous communication (messages/events) fits when work can take longer, needs temporal decoupling, absorbs bursts, or serves multiple independent consumers.

For example, sending a confirmation email does not need to sit on the critical path of a payment request. Once the order is confirmed, the system can record an event and let Notification process it later. However, messages can be delayed, lost under certain configurations, redelivered, or stuck; asynchronous communication does not eliminate operational and recovery needs.

### 10.1. Transactional Outbox

If the database commits an order but the process crashes before publishing the event, the system may fail to notify or update downstream services. **Transactional Outbox** writes business data and an outbox event record **within the same local transaction**, after which a publisher reliably dispatches and retries sending it.

~~~text
Order Transaction:
  UPDATE orders SET status = 'CONFIRMED'
  INSERT INTO outbox(event_id, event_type, payload)
  COMMIT

Publisher:
  read outbox -> send to broker -> record publish status

Consumer:
  receive event -> deduplicate event_id -> handle idempotently
~~~

The publisher may re-send if an acknowledgment is lost, so consumers still need duplicate protection. Outbox solves part of the **dual write** problem; it does not make an entire multi-service workflow an atomic transaction.

### 10.2. Sagas for Multi-Service Workflows

If Order successfully reserves stock but Payment fails, a compensating action such as releasing the reservation is needed. A **Saga** coordinates multiple local transactions with forward/compensating logic. It can use a coordinator (orchestration) or event-driven interaction among components (choreography).

Each step needs an operation ID, timeout, safe retries, idempotency, and state tracking. Compensation does not mean physically rolling back every external effect, such as refunds or already-sent emails.

## 11. Observing Latency, Loss, and Failures in Production

Measure **from both the caller and receiver sides**, across the actual path and environment. A minimal set of metrics:

| Group | Example Metrics | Meaning |
| --- | --- | --- |
| Request | RPS, p50/p95/p99, error rate, status | Load level and API experience |
| Client dependency | Connect timeout, read timeout, pool wait, retry attempt | Where the service is waiting |
| Network | RTT, retransmission, packet drop, connection reset | Signals of link issues or congestion |
| Gateway/proxy | Upstream latency, queue time, 502/503/504 | Issues at routing boundaries |
| Runtime | CPU, memory, GC pause, thread/connection pool | Internal application bottlenecks |
| Database | Slow queries, lock wait, connection saturation | Data tier bottlenecks |
| Broker | Queue lag, consumer backlog, redelivery | Whether async work is piling up |
| Business | Overdue pending payments, unreconciled orders, expired reservations | Whether failures impact business outcomes |

**TCP retransmissions alone do not prove packet loss on a specific link is the sole cause.** Combine signals from NICs, kernel, network, proxies, and traces. Ping/ICMP alone is also insufficient to declare an HTTP API healthy because ICMP and TCP/TLS may traverse different policies or processing paths.

### 11.1. Distributed Tracing

A trace connects a request across services and dependencies:

~~~text
traceId=abc123
POST /orders                  845 ms
  Order validation             20 ms
  Inventory reserve           120 ms
    Inventory DB               38 ms
  Payment authorize           650 ms
    External payment provider 610 ms
  Order persist                30 ms
~~~

This example shows the Payment provider accounts for most of the duration. Adding more Order instances may not improve latency. If a client-side span is much larger than the server-side span, inspect proxies, network, queues, or uninstrumented parts; do not draw conclusions from a single trace alone.

Traces should be paired with **correlation IDs**, structured logs, and metrics. Do not record payment cards, tokens, passwords, or unnecessary sensitive data in spans/logs.

### 11.2. Segmenting Telemetry Data

Overall average latency can hide failures occurring only in a single region or endpoint. Segment data by API route, release version, region, peak load, request type, payload size, retry attempts, and dependency.

Also measure end-to-end user experience, because data-center metrics do not fully reflect mobile networks, DNS, CDNs, or client devices.

## 12. Distinguishing Network Bottlenecks from Application Bottlenecks

| Symptom | Hypothesis to Test | How to Verify |
| --- | --- | --- |
| High p99, low CPU | Pool wait, database lock, external API | Tracing, query logs, pool metrics |
| New requests slow, existing-connection requests fast | DNS, TCP/TLS handshake | Per-phase timing, connection reuse |
| Only one region slow | Locality, routing, or regional service | Compare results across regions |
| Timeouts spike during bursts | Queueing, saturation, retry storm | RPS, pool wait, queue depth |
| Many connection resets | Proxy idle timeout, network, process restart | Load balancer logs, TCP metrics |
| Errors after deploy | Config, DNS, TLS, retry/pool changes | Compare versions, change timeline |
| Client times out but server logs success | Lost/slow response or misaligned deadlines | TraceId + operationId + commit status |
| Broker lag grows | Slow consumer, poison message, insufficient throughput | Consumer lag, processing time |

An HTTP 504 can originate from a backend stalling on a DB query rather than packet loss. Conversely, a service reporting "healthy" on its health check endpoint may still fail to answer business requests in time. Multiple data sources must be combined.

### 12.1. Liveness, Readiness, and Business Health

- **Liveness:** whether the process is alive according to check criteria.
- **Readiness:** whether the instance can accept the kind of traffic the system routes to it.
- **Dependency health:** whether dependent systems are reachable from the service's perspective.
- **Business health:** whether critical workflows are completing and reconciling.

Do not tie readiness rigidly to every external dependency, because a failing secondary service could remove all instances from routing and widen an outage. Identify which dependencies are truly mandatory for the traffic being served.

## 13. Defining SLIs, SLOs, and Error Budgets

An **SLI** is a quality measurement indicator, such as request success rate or p95 latency. An **SLO** is the target for that indicator over a defined time window and calculation method. An **SLA** is a formal agreement-level commitment, which may include specific terms.

An illustrative target:

~~~text
Over a 30-day window:
- 99.9% of valid GET /products requests are served successfully.
- 95% of valid requests complete within 300 ms,
  measured at the agreed ingress point.
~~~

These are **hypothetical numbers for learning**, not default targets to apply blindly. A project must define which requests belong in the sample, whether client errors are excluded, measurement points, load levels, customer segments, maintenance handling, and statistical windows.

An **error budget** is the permissible SLO deviation within the period; as the budget nears exhaustion, the team may prioritize reducing operational risk. Clear SLOs ground architectural, timeout, caching, and redundancy decisions in measurable requirements.

For payments, add business metrics: overdue pending transactions, reconciliation rate, and prevented duplicate executions. HTTP statuses or CPU alone cannot represent business correctness.

## 14. Timeout Example in Java

An example using the JDK HTTP client in a Java application. Its purpose is to illustrate connection timeout and request timeout; it is not a complete production client.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public class InventoryClient {
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(300))
        .build();

    public String getAvailability(URI endpoint)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(endpoint)
            .timeout(Duration.ofMillis(800))
            .GET()
            .build();

        try {
            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString()
            );
            if (response.statusCode() == 200) {
                return response.body();
            }
            throw new IOException(
                "Inventory status: " + response.statusCode()
            );
        } catch (HttpTimeoutException ex) {
            // Client did not receive result within the deadline.
            // Do not assert that the service did not process it.
            throw new IOException("Inventory timed out", ex);
        }
    }
}
~~~

**Usage notes:**

- The URI must come from trusted configuration; do not allow untrusted input to control outbound endpoints.
- Production code needs authentication, tracing, an explicit retry policy, and response schema management.
- For POST requests with side effects, add an idempotency identifier enforced by the receiving service.
- Do not automatically retry all HTTP errors.
- The HTTP client should be reused with a clear lifecycle rather than created per request.
- Callers must handle `InterruptedException` according to contract without swallowing interrupts.
- Outbound API timeouts must align with the overall deadline, and cancellation does not guarantee rollback.

### 14.1. Pseudocode Pattern for Deadline-Aware Retries

~~~text
function callWithPolicy(operationId, overallDeadline):
    for attempt in 1..MAX_ATTEMPTS:
        remaining = overallDeadline - now()
        if remaining <= 0:
            return UNKNOWN_OR_TIMED_OUT

        result = send(
            operationId = operationId,
            timeout = min(PER_ATTEMPT_TIMEOUT, remaining)
        )

        if result is SUCCESS:
            return SUCCESS

        if result is FINAL_BUSINESS_ERROR:
            return result

        if result is AMBIGUOUS_SIDE_EFFECT:
            return QUERY_STATUS_OR_MARK_PENDING

        if result is NOT_RETRYABLE:
            return result

        if attempt == MAX_ATTEMPTS:
            return RETRY_EXHAUSTED

        wait = backoffWithJitter(attempt)
        if wait >= overallDeadline - now():
            return RETRY_EXHAUSTED
        sleep(wait)

    return RETRY_EXHAUSTED
~~~

Pseudocode only illustrates the principle. Depending on libraries and contracts, you must manage system-wide retry budgets, connection pools, cancellation, logging, security, and concrete business states.

## 15. Testing the System Under Imperfect Network Conditions

A system that only works when every dependency responds immediately is not reliable enough. Controlled testing is required in permitted environments.

### 15.1. Load Testing for Latency

1. Define SLOs and a representative workload: read/write ratio, payload size, cache state, and data volume.
2. Ramp up load across levels rather than testing only a single isolated request.
3. Collect p50, p95, p99, throughput, error rate, concurrency, and queue time.
4. Instrument thread pool, connection pool, database, broker, and downstream metrics.
5. Identify specific bottlenecks, optimize, and re-measure under identical conditions.
6. Test bursts and recovery phases, not just steady state.

A missed p95 does not automatically prove microservices are needed. The issue could be database queries, transaction locks, caching, network round trips, or pool configuration.

### 15.2. Targeted Fault Injection

Scenarios worth testing:

- Inject latency and jitter into Inventory Service.
- Simulate packet loss and dropped connections for a period.
- Have Payment complete processing while dropping the response to the client.
- Have a dependency return 429/503 briefly.
- Induce DNS/connect/TLS failures on the specific test path.
- Deliver messages delayed, duplicated, or out of order.
- Throttle bandwidth or increase queueing on a link.
- Restart a consumer while processing events and measure recovery.

Each test needs a clear environment scope, test data, stop conditions, and owner. Never disrupt production or real financial flows outside approved procedures.

### 15.3. Success Criteria

Beyond API return values, verify:

- No request consumes resources beyond allowed limits.
- Inventory failures do not bring down capabilities independent of Inventory.
- No duplicate stock reservations or duplicate charges occur due to retries.
- Pending workflows eventually complete or enter reconciliation.
- Queues recover without triggering a retry storm.
- Metrics and traces are sufficient to pinpoint root causes.
- Clients receive honest business states rather than fake successes.

## 16. Practical Example: Order Calling Inventory on an Unstable Network

Suppose Order Service needs to reserve an SKU for order 8421. Choose a contract with an operation identifier:

~~~http
POST /v1/reservations
Content-Type: application/json
Idempotency-Key: reserve-order-8421

{
  "orderId": "8421",
  "items": [{"sku": "BK-01", "quantity": 2}]
}
~~~

Inventory Service processes once per operation ID, storing the state and reservation ID. It returns success, out-of-stock, conflict, or in-progress status according to the API contract.

If Order receives a success response, it continues the workflow. If Inventory reports out-of-stock, it handles the business error. If a connection timeout occurs after sending the request, Order **does not immediately create a new reservation**. It can query by `orderId` or retry with the same key when allowed by the idempotency contract, within the deadline and retry budget. If still unknown, keep the state **RESERVATION_PENDING_CONFIRMATION** for a reconciliation worker.

If Payment subsequently fails, the system sends a release-reservation operation following the same principles: stable identifier, idempotency, bounded retries, and recovery mechanism. A network failure must not violate invariants on reserved quantities.

## 17. When to Process Asynchronously to Avoid Blocking Users?

If order confirmation requires an actual payment result, you cannot simply accept the request and claim payment succeeded. However, tasks like sending emails, generating PDF invoices, syncing analytics, or updating search indexes can be moved off the critical path when business rules allow.

Example:

~~~mermaid
flowchart LR
    U["User"] --> O["Order API"]
    O --> DB[("Order DB")]
    O --> OB[("Outbox")]
    OB --> B[("Broker")]
    B --> N["Notification"]
    B --> A["Analytics"]
~~~

Order returns a response with accurate semantics reflecting the committed state. Notification and Analytics process later. Monitor message lag, dead letters, redeliveries, and duplicate handling. Having a broker does not replace monitoring business state.

## 18. Investigation Process When Microservices Suddenly Slow Down

**Step 1 — Confirm symptoms:** Which API routes are slow, is p95 or p99 rising, which regions are affected, and when did it start?

**Step 2 — Determine scope:** Are independent endpoints failing too? Were there recent releases, traffic shifts, or infrastructure changes around that time?

**Step 3 — Read traces:** Is time spent in client connect, gateway, queueing, service processing, database, or external APIs?

**Step 4 — Cross-check network:** Do RTT, resets, retransmissions, packet drops, or DNS/TLS errors correlate? Do not conclude from a single metric.

**Step 5 — Inspect resources:** Are thread pools, connection pools, CPU, memory, DB locks, queue lag, or retry rates saturated?

**Step 6 — Protect the system:** Limit concurrent calls, maintain sensible timeouts, curb excessive retries, shed low-priority traffic, and preserve valid business state.

**Step 7 — Recover business state:** Reconcile pending orders/payments, release valid expired reservations, and handle delayed or duplicate events.

**Step 8 — Document lessons:** Update runbooks, dashboards, fault tests, and API contracts if needed.

Do not address every latency spike by raising timeouts or adding containers. Those two changes may help or worsen the issue depending on the actual bottleneck.

## 19. Common Pitfalls

1. **Assuming the internal network is always fast and never fails.** Every communication path still experiences queues, route changes, restarts, and resource exhaustion.
2. **Setting huge timeouts to hide slow requests.** This holds resources longer and can trigger cascading failures.
3. **Measuring only average latency.** Tail latency often heavily affects a subset of users.
4. **Unlimited retries or retrying at multiple layers.** Traffic multiplies right when a dependency is weak.
5. **Retrying POST requests with side effects without idempotency.** Timeouts can occur after the server has committed.
6. **Believing TCP eliminates all duplicate operations.** TCP protects a byte stream within a connection's lifetime; it does not enforce API semantics.
7. **Treating timeouts as final business failures.** Timeouts are sometimes indeterminate states requiring lookup and reconciliation.
8. **Using a circuit breaker as a cure-all.** It neither fixes data nor rolls back committed work.
9. **Splitting into too many services just to scale.** More round trips and new dependencies can increase latency and availability risk.
10. **Assuming event-driven systems are inherently more reliable.** Brokers have queue lag, redelivery, ordering, and failure modes of their own.
11. **Failing to test lost responses after commit.** This is a dangerous scenario for money and inventory.
12. **Using HTTP 200 as the sole measure.** A workflow can return 200 while stuck in pending, losing events, or holding wrong state.

## 20. Inter-Microservice API Design Checklist

Before putting a network call into a critical flow, answer:

- [ ] Is a synchronous call necessary, or can asynchronous processing be used?
- [ ] Does the endpoint have finite **deadlines** and timeouts at necessary phases?
- [ ] Do the combined dependency timeouts fit within the client's deadline?
- [ ] Does the client bound concurrency, pool wait, and queue length?
- [ ] How are business errors distinguished from network errors and indeterminate states?
- [ ] Are retries applied only to permitted cases, with attempt/budget/backoff/jitter limits?
- [ ] Is there a risk of multiple layers retrying and amplifying load?
- [ ] Do POSTs with side effects use operation IDs and server-enforced idempotency?
- [ ] When a response is lost, is there a way to query/reconcile state?
- [ ] Can failing dependencies be isolated via bulkheads, circuit breakers, or degradation?
- [ ] Does the API emit metrics, trace context, and correlation IDs without leaking secrets?
- [ ] Are p95/p99 measured from the right vantage points under appropriate load conditions?
- [ ] Have packet loss, connect/reset, timeout after commit, redelivery, and recovery been tested?
- [ ] Can money, order, and inventory state be accurately recovered after partial failures?

Checklists help surface risks; not every mechanism must be added to every endpoint. Choose safeguards proportional to quality requirements and cost.

## 21. Practice Exercises

### Exercise 1 — Timeout During Stock Reservation

Order sends a reserve request to Inventory. Inventory commits to its DB, but the response is lost and Order times out after 500 ms.

Explain the possible states, how to avoid reserving stock twice, how to design status lookup, and when to transition to a state requiring reconciliation.

### Exercise 2 — Building a Latency Budget

A homepage aggregation API needs data from Profile, Order, and Recommendation. The user-facing p95 target is 600 ms under agreed load. Compare sequential vs. parallel calls, allocate budgets to the services, and decide whether Recommendation can be skipped on failure.

### Exercise 3 — Retry Amplification

Gateway retries Order up to three times. Order retries Payment up to three times. Calculate the maximum number of Payment attempts possible from a single request, explain why this configuration is dangerous when Payment is overloaded, and propose a retry budget.

### Exercise 4 — Distinguishing Packet Loss from DB Contention

The system observes p99 jumping from 200 ms to 2,000 ms. Network RTT is nearly unchanged, while DB lock wait and connection pool wait rise sharply. Propose an investigation sequence and identify which evidence refutes packet loss as the primary cause.

### Exercise 5 — Designing a Network Fault Test

Outline a fault-injection test for the scenario where Payment commits successfully and then the client loses connection. Define test data, simulation method, metrics, expected business outcome, and stop conditions. Do not use real financial transactions.

## 22. Self-Check Questions

1. How do propagation delay, transmission delay, and queueing delay differ?
2. Why does increasing bandwidth not necessarily reduce RTT?
3. During parallel fan-out across many services, how can tail latency be amplified?
4. What transport-layer reactions does packet loss over TCP typically trigger?
5. Why does a timeout not prove a request was not processed by the server?
6. How does a connect timeout differ from a read timeout and an overall deadline?
7. Why does summing the p95 of multiple services not yield the p95 of the whole request?
8. How does a retry storm form, and how does backoff with jitter help?
9. How do client-sent idempotency keys relate to server-side deduplication logic?
10. Can an HTTP retry duplicate business effects even though TCP performs retransmission?
11. How does a circuit breaker differ from a bulkhead and load shedding?
12. When should a dependency degrade instead of failing the entire request?
13. What failure class does Transactional Outbox address, and what limitations remain?
14. Which metrics help distinguish network, proxy, thread pool, and database bottlenecks?
15. Why must pending order/payment counts be monitored alongside HTTP error rates?

## 23. Conclusion

**Latency, packet loss, and partial failures are normal conditions in distributed systems.** When splitting software into microservices, we trade some in-process calls for network communication, so waiting times, resource limits, failure possibilities, and state recovery must be designed in from the start.

A reliable system does more than reduce p95/p99 through network tuning. It must also know **what happened to business state when responses are lost**, provide safe retry mechanisms, idempotency, reconciliation, observability, and recovery after failure. Choices around timeouts, retries, circuit breakers, async messaging, and service boundaries should be grounded in measurements and concrete quality requirements rather than expecting the network to behave flawlessly.
