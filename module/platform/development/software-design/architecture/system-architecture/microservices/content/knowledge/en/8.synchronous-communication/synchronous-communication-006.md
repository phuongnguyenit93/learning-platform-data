# Connection Management, Connection Pools, and Client Reuse in Microservices

> **Context:** Software Design Architecture → System Architecture → Microservices → Synchronous Communication.
>
> **Goal:** Understand HTTP/gRPC connection lifecycles, avoid repeatedly creating new clients, design connection pools with appropriate limits, combine deadlines and concurrency controls, handle connection failures, and observe and performance-test across the entire system.

## 1. Why Care About Connections?

In a microservices system, a REST or gRPC call from Order to Inventory looks like a function call, yet actually traverses the network, proxies/load balancers, and finite resources.

~~~text
Client
  |
  v
API Gateway
  |
  v
Order Service
  |
  +-- HTTP/gRPC client ---> connection pool ---> Inventory Service
                                                        |
                                                        v
                                                  Inventory DB
~~~

Each new connection may require DNS resolution, socket allocation, a TCP handshake, a TLS handshake, and memory buffers. When created too frequently, this cost is paid on every request. Even if downstream business logic is fast, the caller can still suffer high transport latency.

Conversely, an oversized pool does not give downstream more processing capacity. When Order dispatches too many concurrent requests, Inventory can exhaust worker threads or database connections; requests slow down further, triggering timeouts and retry storms.

**Core principle:** reuse connections to minimize setup overhead while bounding concurrency, queues, and execution time to protect both sides.

### 1.1. Goals to Achieve Together

- **Performance:** reduce socket/TCP/TLS setup costs and new-connection latency.
- **Resource management:** bound connections, in-flight calls, pending requests, buffers, and threads.
- **Resilience:** when downstream slows down, requests are throttled or rejected cleanly instead of exhausting cluster resources.
- **Observability:** track metrics for active, idle, pending, acquire latency, retries, timeouts, and closed connections.
- **Operational independence:** each upstream has tailored deadlines, retry policies, and concurrency budgets.

## 2. Distinguishing HTTP Client, Connection, Pool, and Request

| Concept | Role | What Not to Confuse |
| --- | --- | --- |
| HTTP client | Object managing transport, TLS, proxies, codecs, policies, and pooling | One client does not equal one TCP connection |
| Connection | TCP/TLS transport channel to an endpoint/hop | Can close or change unexpectedly outside client control |
| Keep-alive | Keeps a connection open for subsequent requests | Does not guarantee the socket lives forever |
| Connection pool | Allocates and reuses connections within bounds | Not all pools share identical semantics |
| Active connection | Connection currently in use at measurement time | With HTTP/2, one connection can carry many streams |
| Idle connection | Free connection believed valid by the client | May have been closed while idle by an LB/NAT |
| Pending acquire | Request waiting for a pool slot | Waiting can consume most of the deadline |
| In-flight request | Request started and not yet finished | Can exceed socket count under multiplexing |
| gRPC channel | Object managing connections and transport across RPCs | No new channel needed per call |
| Concurrency limiter | Bounds operations executing simultaneously | Complements rather than replaces a connection pool |

The biggest difference in capacity math is that **connection count does not necessarily equal concurrent request count**, especially with HTTP/2 or gRPC. A pool is a transport limit; a bulkhead/concurrency limiter bounds business workload.

## 3. Lifecycle of a Synchronous Request

~~~text
Order receives request
     |
     v
Check remaining deadline
     |
     v
Acquire permit from concurrency limiter
     |
     v
Wait for pool acquire, if needed
     |
     +-- Existing valid connection -> reuse
     |
     +-- No connection available -> DNS/connect/TLS
     |
     v
Send request to Inventory
     |
     v
Receive response headers and body
     |
     v
Deserialize or stream payload
     |
     v
Release stream/response resources
     |
     v
Return connection to pool if reusable
     |
     v
Release permit and finish call
~~~

Libraries may alter the exact order, and not every request opens a new connection. Also note resources can span multiple hops: client → sidecar, sidecar → upstream proxy, proxy → Inventory. When diagnosing bottlenecks, identify which pool is actually throttling.

### 3.1. New Connection Setup Cost

A new HTTPS connection may require:

1. Resolving target addresses via DNS/service discovery.
2. Opening a TCP socket and completing the TCP handshake.
3. Performing the TLS handshake and verifying certificates.
4. Negotiating HTTP version if applicable.
5. Being accepted and allocated resources by the reverse proxy/server.
6. Sending the request and awaiting the application response.

Connection reuse reduces how often this setup cost is paid; HTTP/2 also multiplexes multiple requests over one TCP connection. However, servers or proxies can proactively close connections due to idle timeouts, max age, or rollouts. Never assume pooled connections always remain alive.

## 4. Keep-Alive and Connection Lifetimes

Keep-alive lets a client keep a connection ready for reuse after a request finishes instead of closing it immediately. In HTTP/1.1, persistent connections eliminate TCP/TLS handshakes across sequential requests. In HTTP/2, a connection can serve concurrent streams as well.

### 4.1. Why Can Idle Sockets Fail?

- The server closes idle connections to conserve resources.
- A load balancer or NAT drops state after an idle period.
- A pod/backend is replaced, terminating connections to a draining endpoint.
- Network resets or timeouts desynchronize state between peers.
- TLS/certificate rotation or proxy reconfiguration requires fresh connections.

A stale connection may only be detected when the next request begins writing data. Clients need max idle/max lifetime policies and transport error handling.

### 4.2. Max Idle Time vs. Max Life Time

**Max idle time** is how long a connection sits unused before eviction by pool policy. Too short causes excessive handshakes; longer than the LB idle timeout risks reusing a socket already closed by the LB.

**Max life time** is the maximum age since connection creation. Even if actively used, a connection may be replaced upon reaching this age. It aids endpoint rotation, avoids pinning indefinitely to old backends, and prevents overly aged sockets. Setting it too short creates connection churn.

Eviction timing depends on implementation: pools may close connections upon return or during background sweeps rather than aborting an in-flight request the instant it hits the age limit.

## 5. HTTP/1.1 Pooling vs. HTTP/2 Multiplexing

### 5.1. HTTP/1.1

In typical HTTP/1.1 usage without pipelining, one connection serves one request/response exchange at a time. Achieving concurrency to the same upstream requires multiple connections:

~~~text
Order HTTP/1.1 pool
  Connection 1 -> request A
  Connection 2 -> request B
  Connection 3 -> request C
  Connection 4 -> idle, reusable
~~~

When requests exceed available connections, callers wait to acquire, open new connections up to the cap, or fail once capacity is exhausted.

### 5.2. HTTP/2

HTTP/2 multiplexes multiple streams over a single TCP connection:

~~~text
One HTTP/2 connection
  stream 1 -> GET /products/A
  stream 3 -> GET /products/B
  stream 5 -> POST /reservations
  stream 7 -> GET /products/C
~~~

This dramatically lowers TCP socket counts, though concurrency is not infinite. Stream limits, HTTP/2 flow control, connection congestion, body read speeds, and server capacity still apply.

A single TCP connection carrying many streams can also become a hotspot. If the connection drops or resets, many requests fail together. With an L4 load balancer, long-lived connections can pin traffic to one backend and skew load. Therefore, measure **active streams, in-flight calls, and backend utilization**, not just socket counts.

### 5.3. Implications for Pool Sizing

A setting like `maxConnections=100` does not mean the same thing across protocols. In HTTP/1.1, it approximates concurrent requests holding sockets. In HTTP/2, many requests share one connection; stream limits and bulkheads become the primary concurrency levers.

Verify the actual transport at each hop: a client may negotiate HTTP/2 with the gateway while the gateway talks HTTP/1.1 to the backend.

## 6. gRPC and Reusing `ManagedChannel`

gRPC Java typically runs over HTTP/2. `ManagedChannel` manages transport across many RPCs, and client stubs are created from an existing channel. Never create a new channel per call unless a specific isolation requirement demands it.

~~~java
import io.grpc.ManagedChannel;
import io.grpc.ManagedChannelBuilder;
import java.util.concurrent.TimeUnit;

public final class InventoryGrpcGateway implements AutoCloseable {

    private final ManagedChannel channel;
    private final InventoryGrpc.InventoryBlockingStub stub;

    public InventoryGrpcGateway(String target) {
        channel = ManagedChannelBuilder
            .forTarget(target)
            .useTransportSecurity()
            .build();

        stub = InventoryGrpc.newBlockingStub(channel);
    }

    public ReserveReply reserve(ReserveRequest request) {
        return stub
            .withDeadlineAfter(800, TimeUnit.MILLISECONDS)
            .reserve(request);
    }

    @Override
    public void close() throws InterruptedException {
        channel.shutdown();
        if (!channel.awaitTermination(5, TimeUnit.SECONDS)) {
            channel.shutdownNow();
        }
    }
}
~~~

`InventoryGrpc`, `ReserveReply`, and `ReserveRequest` illustrate a generated Protobuf contract. In applications, manage the channel via DI/application lifecycle and attach an appropriate deadline to every RPC.

Channel reuse alone does not prevent overload; gRPC still faces HTTP/2 stream limits, backpressure, and deadlines. Adding channels may help after measuring a concrete bottleneck, but never create a channel per RPC by default.

## 7. Anti-Pattern: Instantiating a Client per Request

Illustrative bad practice under high request volume:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public String getStock(String sku) throws Exception {
    HttpClient client = HttpClient.newHttpClient();

    HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.internal/items/" + sku))
        .GET()
        .build();

    return client.send(
        request, HttpResponse.BodyHandlers.ofString()
    ).body();
}
~~~

The design flaw is creating a brand-new transport scope every time. Connections are not shared across calls as intended, causing handshake churn and making TLS, timeouts, logging, tracing, and shutdown harder to govern.

Constructing the object does not always open TCP immediately; the heavy cost hits when the request connects. Repeated instantiation defeats intentional connection pooling.

## 8. Pattern: Long-Lived Clients in Java

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class InventoryGateway {

    private final HttpClient client;

    public InventoryGateway() {
        client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .version(HttpClient.Version.HTTP_2)
            .build();
    }

    public String getStock(String sku) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://inventory.internal/items/" + sku))
            .timeout(Duration.ofSeconds(2))
            .GET()
            .build();

        return client.send(
            request, HttpResponse.BodyHandlers.ofString()
        ).body();
    }
}
~~~

`InventoryGateway` can be registered as a singleton bean in a DI container. Each call builds its own `HttpRequest` while sharing the configured `HttpClient`. The JDK HTTP client manages connection reuse internally; its standard API does not expose every pool-sizing knob found in Apache HttpClient or Reactor Netty.

To bound in-flight calls, add a semaphore/bulkhead or a library with concurrency controls. Never assume setting HTTP/2 or `connectTimeout` alone protects the backend.

### 8.1. Separate Request-Scoped Context from Singletons

Never store mutable tokens, correlation IDs, tenant IDs, or per-user headers in fields of a shared client/gateway. Shared clients should hold largely immutable transport settings; authentication, deadlines, tracing context, and bodies belong to individual calls.

## 9. Bounding Concurrency with a Semaphore

Java example enforcing a concurrency limit independent of connection count:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BoundedInventoryGateway {
    private final HttpClient client = HttpClient.newHttpClient();
    private final Semaphore permits = new Semaphore(50);

    public String get(String sku) throws Exception {
        if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException("Inventory capacity exhausted");
        }

        try {
            HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://inventory.internal/items/" + sku))
                .timeout(Duration.ofSeconds(2))
                .GET()
                .build();

            return client.send(
                request, HttpResponse.BodyHandlers.ofString()
            ).body();
        } finally {
            permits.release();
        }
    }
}
~~~

This snippet illustrates permit acquisition and `finally` release; it omits error normalization, metrics, URI encoding, retries, cancellation, and overall deadlines, which real services must add. When no permit is available within the wait budget, return a busy error or transition to pending state per contract.

**This cap is especially critical with HTTP/2**: one socket can carry many streams, so counting sockets alone will not protect the backend.

## 10. Spring `WebClient` and Reactor Netty `ConnectionProvider`

A Spring application can configure its connection pool and `WebClient` once as beans:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class InventoryClientConfig {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryProvider() {
        return ConnectionProvider.builder("inventory-pool")
            .maxConnections(100)
            .pendingAcquireMaxCount(120)
            .pendingAcquireTimeout(Duration.ofMillis(250))
            .maxIdleTime(Duration.ofSeconds(30))
            .maxLifeTime(Duration.ofMinutes(5))
            .evictInBackground(Duration.ofSeconds(30))
            .build();
    }

    @Bean
    WebClient inventoryWebClient(
        ConnectionProvider inventoryProvider
    ) {
        HttpClient netty = HttpClient.create(inventoryProvider)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
            .responseTimeout(Duration.ofSeconds(2))
            .keepAlive(true);

        return WebClient.builder()
            .baseUrl("https://inventory.internal")
            .clientConnector(
                new ReactorClientHttpConnector(netty)
            )
            .build();
    }
}
~~~

These values are **examples**. Do not copy them verbatim into production without load testing and verifying semantics in your exact Reactor Netty version. Specifically verify whether `maxConnections` is scoped per pool key/route, HTTP/1.1 vs. HTTP/2 behavior, and which underlying connection resources are managed.

A gateway injecting the configured bean:

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class InventoryWebGateway {
    private final WebClient client;

    public InventoryWebGateway(WebClient client) {
        this.client = client;
    }

    public Mono<InventoryDto> getInventory(String sku) {
        return client.get()
            .uri("/items/{sku}", sku)
            .retrieve()
            .bodyToMono(InventoryDto.class)
            .timeout(Duration.ofSeconds(3));
    }
}
~~~

`InventoryDto` is a hypothetical DTO from Inventory's contract. Adding `timeout` on the `Publisher` does not replace connect/acquire/response policies or workflow deadlines; it serves as an extra guardrail.

### 10.1. Never Block the Event Loop

Reactive Netty uses event loops; running `Thread.sleep`, blocking JDBC calls, or long blocking operations on an event-loop thread lets a handful of threads stall many connections. Offload blocking work onto appropriate schedulers/executors or adopt a request-thread/virtual-thread architecture aligned with your application, still enforcing concurrency limits.

### 10.2. Dispose Providers at Shutdown

Never dispose a provider after every request; bind it to the application context lifecycle. During graceful shutdown, stop admitting new traffic, drain in-flight requests within a bounded window, and then dispose the connection provider/channel/client via its lifecycle API.

## 11. Apache HttpClient: Max Total and Max Per Route

With Apache HttpClient 5, the connection manager enforces global and per-route limits:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;

public final class ApacheClientFactory {

    public static CloseableHttpClient create() {
        PoolingHttpClientConnectionManager manager =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(200)
                .setMaxConnPerRoute(40)
                .build();

        return HttpClients.custom()
            .setConnectionManager(manager)
            .evictExpiredConnections()
            .build();
    }
}
~~~

This example sets 200 total connections and at most 40 per route, while omitting full TLS, request/response timeouts, and instrumentation. In production, keep `CloseableHttpClient` long-lived, close it on shutdown, and verify exact APIs for your library version.

If total capacity is 100 connections while max per route is only 20, one upstream can queue waiting for connections even with idle global capacity. Do not treat `maxTotal` and `maxPerRoute` as interchangeable.

## 12. Pool Sizing Based on Load and Little's Law

A useful steady-state approximation is:

\[
L = \lambda W
\]

Where `L` is average concurrent work in the system, `lambda` is throughput in requests/second, and `W` is mean time in the system in seconds.

Example:

- Inventory receives an average of 500 requests/second from Order.
- Mean call duration is 120 ms = 0.12 seconds.
- Estimated mean in-flight calls: `500 × 0.12 = 60`.

The number 60 **is not automatically the right `maxConnections` value**, because HTTP version, bursts, pod counts, proxies, pool wait times, and downstream capacity also factor in. Nor can you multiply p95 latency by RPS and call that p95 concurrency; Little's Law applies to averages under appropriate steady-state conditions.

If response latency rises from 120 ms to 2 seconds while arrival rate stays at 500/s, concurrency needed to sustain that rate rises toward 1,000. That is why in-flight caps and backpressure are essential—not blindly raising the pool to 1,000.

### 12.1. Pod Counts Multiply Cluster-Wide Load

Suppose each Order pod permits 100 in-flight calls to Inventory, and there are 30 pods. Offered cluster-wide concurrency can reach ~3,000, excluding other callers. Autoscaling more Order pods can amplify pressure on Inventory instead of fixing Inventory's bottleneck.

Design limits considering replica counts and cluster-wide capacity, backed by server-side rate/concurrency limiters as the last line of defense.

### 12.2. Sizing Process

1. Measure real RPS, mean/p95/p99 latency, and concurrency.
2. Measure downstream capacity before CPU, DB pools, or queues saturate.
3. Choose max in-flight/pool limits with burst headroom that still stay within downstream budget.
4. Set finite pending queues and acquire timeouts shorter than remaining deadlines.
5. Load-test steady load, bursts, timeouts, slow backends, and rolling deployments.
6. Observe rejection rates, retries, and recovery time.
7. Tune from measurements rather than copying another system's numbers.

## 13. Pending Queues, Backpressure, and Fail-Fast

Suppose an HTTP/1.1 pool allows 40 connections and at most 80 queued requests. When 200 requests arrive almost simultaneously:

~~~text
200 incoming calls
    |
    +-- 40 active calls
    |
    +-- 80 waiting for pool acquire
    |
    +-- 80 rejected / failed early
~~~

In practice, queues can exist in application executors, Reactor subscribers, connection pools, Envoy sidecars, load balancers, or servers. Stacked queues across layers inflate total wait time far beyond expectations.

**Backpressure** controls incoming work when capacity is exhausted. For low-latency APIs, long waits are futile. Depending on the contract, return 429/503 or accept into `PENDING` state if business rules allow.

Setting `pendingAcquireMaxCount` to unlimited so you "never drop a request" causes requests to expire inside the queue, bloats RAM, and triggers retries when callers time out waiting.

## 14. Timeouts Must Be Separated by Phase

A call spends time across:

~~~text
Acquire limiter permit
  -> Acquire pool slot
  -> DNS (if needed)
  -> TCP connect (if new connection)
  -> TLS handshake
  -> Send request
  -> Wait response headers
  -> Read response body
  -> Deserialize / business processing
~~~

Libraries define connect, read, and response timeouts differently. Never assume one `readTimeout` guards the entire path.

### 14.1. Pool Acquisition Timeout

Bounds how long a request waits for a connection or pool slot. Frequent timeouts point to an undersized pool, connection leaks, or a slow downstream. Raise pool size only if the backend has genuine headroom.

### 14.2. Connect Timeout

Bounds establishing a new TCP connection per client semantics. When reusing an existing socket, connect timeout does not bound response wait, nor does it necessarily cover DNS, TLS, or pool wait.

### 14.3. TLS Handshake Timeout

Some libraries allow configuring this separately. Never "fix" certificate/identity errors by disabling hostname verification or skipping certificate validation.

### 14.4. Response/Read Timeout

Can bound waiting for response start or idle gaps between reads, depending on the library. For streaming endpoints, "no bytes for 10 seconds" differs from "entire body must finish downloading in 10 seconds".

### 14.5. End-to-End Deadline

The total budget for a request from caller entry to final reply. If Gateway has a 1,500 ms deadline and Order already spent 900 ms, a subsequent Payment call must not perform three 2-second retries. Track remaining time and bound each step accordingly.

Illustrative budget breakdown:

| Step | Budget |
| --- | ---: |
| Gateway/auth/routing | 100 ms |
| Order local logic | 100 ms |
| Inventory | 350 ms |
| Payment | 600 ms |
| Serialize/response | 100 ms |
| Safety margin | 250 ms |
| **Total** | **1500 ms** |

These numbers are hypothetical to illustrate budgeting, not universal SLOs. Actual timings vary; the key rule is that hops must not multiply the budget.

## 15. Timeouts Do Not Prove an Operation Never Executed

A side-effecting request can be interrupted:

1. Before reaching the server.
2. While streaming the request body.
3. After the server committed, before sending the response.
4. After the server sent the response, dropped in transit.

The client only observes a timeout or reset and cannot tell whether execution finished. For example, Payment captured funds while Order lost the reply:

~~~text
Order                              Payment
  | POST /charge                    |
  | Idempotency-Key: order-731-pay  |
  |-------------------------------->|
  |                                 | commit succeeded
  |             [response lost]     |
  X                                 |
  | retry with same idempotency key |
  |-------------------------------->|
  |                                 | return recorded result
  |<--------------------------------|
~~~

Idempotency keys must represent one business intent and be stored durably per contract. Retrying with a fresh key risks a second transaction. When uncertain, provide status lookup APIs or reconciliation.

## 16. Retries and Retry Storms

A slow downstream triggers caller retries; multi-layer retries amplify traffic. If Gateway, Order, and Inventory client each retry independently, one user request spawns many deep-layer calls.

Requirements:

- Designate which layer retries and which error types are retryable.
- Cap attempts and total time within the overall deadline.
- Use exponential backoff and jitter where appropriate.
- Enforce a retry budget or cap on the fraction of retried requests.
- Honor `Retry-After` if provided and within budget.
- Retry only operations with idempotent semantics or valid idempotency keys.
- Distinguish business rejections from recoverable system faults.
- Track retry attempts per original request.

Pool size does not prevent retry storms. On the contrary, large pools push retries down to the backend faster, worsening overload.

## 17. DNS, Load Balancers, and Service Meshes

Connection reuse helps performance, yet can leave clients holding sockets to old backends after DNS or endpoint discovery updates. Rolling deployments, failovers, and backend scaling require deliberate connection lifecycle policies.

### 17.1. L4 and L7 Differ

L4 balancers distribute per TCP connection. One long-lived HTTP/2 connection carrying many streams can pin to a single backend and skew traffic. L7 proxies can balance per HTTP request/stream, though actual configuration must be verified.

### 17.2. Service Meshes Introduce Extra Pools

~~~text
Order application
    |
    v
Local sidecar pool
    |
    v
Mesh / network proxy
    |
    v
Inventory sidecar pool
    |
    v
Inventory application
~~~

With Envoy or another mesh, the application pool is not the only pool. Proxies have their own connection limits and retry policies distinct from application timeouts. Audit combined retry amplification across layers and avoid two places concurrently retrying non-idempotent calls.

### 17.3. Graceful Connection Draining

During backend replacement, readiness/draining should allow in-flight requests to finish within bounds. HTTP/2 sends `GOAWAY` to stop accepting new streams. Clients must handle reconnections, resets, and ambiguous outcomes. Test rolling deployments explicitly, as systems tested only against healthy backends miss lifecycle bugs.

## 18. Connection Leaks and Streaming Responses

Responses with large or streaming bodies hold connections until reading finishes. If consumers fail to close streams on exceptions or when abandoning bodies, active connections stay maxed out while pending acquires climb.

Warning signs:

- Active connections never return to baseline after traffic bursts.
- Idle connections sit near zero even at low throughput.
- Pending acquires climb and acquire timeouts occur frequently.
- File descriptors or open sockets stay abnormally high.
- Server latency is normal while callers wait long on the pool.

Prevention:

- Always consume or close response bodies per client API rules.
- Use `try-with-resources` where applicable.
- Cancel streaming subscriptions and release resources on caller cancellation.
- Set deadlines on operations that are not intentionally long-lived streams.
- Use tracing and metrics to identify which requests hold connections.
- Test deserialization failures, client cancellations, and abnormal server stream closures.

Not every long-lived active connection is a leak: a legitimate stream can run long. Compare against expected request types and lifecycles.

## 19. Security and Credential Management

Singleton clients enable reuse, yet must never hold per-request security state in shared fields.

- Expiring tokens must be fetched/refreshed per scope rather than cached indefinitely.
- Never share mutable `Authorization` headers across users or tenants.
- Client certificate rotation under mTLS may require fresh connections; define lifecycle policies.
- Never disable TLS verification to force reconnects to succeed.
- Shared logging/interceptor libraries must redact tokens, PII, and payment details.
- If traffic classes carry distinct TLS identities, isolate transports appropriately and bound pool counts.

Trace IDs, correlation IDs, and auth identities must travel per request, never in global mutable fields on a shared client.

## 20. Bulkheads, Circuit Breakers, and Rate Limiting

Connection pools manage transport, not full fault-tolerance policy.

**Bulkhead:** prevents one dependency from consuming all service resources. For example, Order might grant 80 permits for Inventory, 30 for Payment, and 20 for Recommendation; tune numbers by measurement rather than guesswork.

**Circuit breaker:** after sufficient qualifying failures, temporarily stops sending requests to avoid worsening downstream strain. A 400 validation error must not trip the circuit like a 503 unavailable error. When open, UI/APIs must report accurate states.

**Rate limit:** caps requests/second. **Concurrency limit:** caps active requests in flight. A service at 100 RPS with 10 ms mean latency averages ~1 in-flight call; if latency spikes to 2 seconds, sustaining that rate requires ~200 in-flight calls. Hence rate limits do not replace concurrency limits.

**Load shedding:** rejects work that cannot be safely served under overload instead of stuffing every request into huge pending queues. If background execution is valid, admit into `PENDING`/`ACCEPTED` explicitly without claiming `CONFIRMED`.

## 21. Never Hold Transactions/Locks During Network Calls

Pattern to avoid by default:

~~~text
BEGIN ORDER_DB_TRANSACTION
  lock Order row
  call Inventory HTTP, wait...
  call Payment HTTP, wait...
  call Notification HTTP, wait...
COMMIT
~~~

Holding database connections/locks across unpredictable network waits starves DB pools, stretches transactions, and triggers cascading failures. Multi-service workflows generally favor short local transactions, state machines, idempotent commands, outboxes, and reconciliation. If an invariant truly demands atomic transactions, revisit service ownership/boundaries before introducing complex distributed transactions.

## 22. Essential Metrics and Tracing

| Group | Metrics to Have | Meaning |
| --- | --- | --- |
| Pool | `active`, `idle`, `max`, `pending` | Measure pressure or underutilization |
| Acquire | wait duration, timeout count | Requests stalling before sending |
| Connection | created/closed rate, age, resets | Detect churn and stale sockets |
| Latency | p50, p95, p99 end-to-end and per dependency | Measure actual user/caller experience |
| Transport | connect errors, TLS errors, `GOAWAY` | Isolate network/protocol issues |
| Concurrency | current in-flight, rejected count | Verify limiters actually protect |
| Retries | attempts per original request | Detect traffic amplification |
| Downstream | CPU, DB pool, queues, saturation | Avoid enlarging pools when backend is overloaded |
| Network | backend skew, DNS changes, LB drains | Spot routing anomalies |

Each library exposes metrics differently. Reactor Netty, Apache HttpClient, gRPC, and service meshes have distinct instrumentation points. Never assume every client emits every metric out of the box. Avoid high-cardinality metric labels like `requestId`, dynamic SKUs, full URLs, tokens, or user IDs.

### 22.1. Interpreting Symptoms

- Active at max, pending climbing, server responding fast: check pool sizing, response leaks, or traffic bursts.
- Active high, server p99/CPU/DB pool also high: downstream is overloaded; enlarging the pool may worsen it.
- High connection created/closed rate: inspect client lifecycle, idle timeouts, or proxy resets.
- Resets mostly after long idle periods: check stale connections and LB/NAT idle timeouts.
- Low socket count while HTTP/2 stream queues grow: check stream/concurrency limits.
- Retry requests growing faster than original RPS: investigate retry storms and multi-layer retries.
- Only a few pods failing: inspect DNS, backend skew, local networking, and rollouts.

## 23. Testing and Fault Injection

### 23.1. Testing Client Reuse

Send sequential and concurrent bursts through one client, measuring connection creation and reuse. Test initial warm-up, post-idle calls, backend restarts, and rolling deploys.

### 23.2. Testing Saturation

Drive bursts exceeding max active and pending queues. Verify limiters hold their configured caps, pending queues remain bounded, acquire timeouts trigger accurately, and the system recovers once load drops. Vary pod counts to validate cluster-wide limits.

### 23.3. Testing Leaks

Simulate streaming bodies, mid-stream cancellations, deserialization errors, and callback exceptions. Measure active/idle/pending counts, file descriptors, and connection ages. Verify proper cleanup on error paths.

### 23.4. Testing Deadlines

Simulate slow connects, slow TLS handshakes, delayed response headers, trickled bodies, and congested pool acquires. Verify overall deadlines are respected and retries stop once budget expires.

### 23.5. Testing Side Effects

Simulate the server committing a reservation or payment before dropping the reply. Client retries with the same idempotency key must not create a second transaction. Verify `UNKNOWN`/`PENDING` states and reconciliation.

### 23.6. Recording Evidence

Document test topology, load levels, instance counts, connection settings, p95/p99 latencies, pool pending depths, error/retry counts, downstream saturation, and recovery times. Run fault injection only in authorized environments with business data protected.

## 24. Case Study: Slow Inventory During a Flash Sale

Suppose Order runs 20 pods, each maintaining a pool to Inventory, normally serving 500 cluster-wide RPS. During a flash sale, traffic surges and Inventory's database slows from 100 ms to 1.5 seconds.

**Dangerous reaction:** raise max connections 10x, set pending queues to unlimited, and retry every timeout. Result: Inventory receives far more calls than its capacity, Order exhausts memory/threads, and recovery stalls.

**Controlled reaction:**

1. Cap in-flight calls based on Inventory capacity and Order pod count.
2. Enforce finite pending queues and acquire timeouts.
3. Propagate deadlines from Gateway across hops; stop retrying past budget.
4. Separate GETs tolerating degraded reads from reserve commands requiring strict invariants.
5. Retry reservations with stable idempotency keys; query/reconcile unknown outcomes.
6. Isolate Payment with a dedicated bulkhead so Inventory failures do not starve payments.
7. Watch dashboards tracking active/idle/pending, retry budgets, and recovery times.
8. Shed load cleanly when capacity runs out; return accurate error or pending states per contract.

The goal is not faking success during overload, but protecting correctness and enabling controlled degradation and recovery.

## 25. Common Mistakes

### Mistake 1 — Creating a Client/Channel per Request

Destroys reuse and causes connection churn. Scope transport objects to the application or an appropriate long-lived lifecycle.

### Mistake 2 — Unbounded Pools

Does not add backend capacity; can exhaust sockets, file descriptors, and CPU on both sides.

### Mistake 3 — Setting Only Connect Timeout

Fails to guard pool acquisition, response waiting, body reading, or retries. Enforce an overall deadline.

### Mistake 4 — Failing to Close Response Bodies/Streams

Pins connections and causes pool exhaustion. Clean up resources per client API.

### Mistake 5 — One Shared Pool for All Upstreams Without Bulkheads

A single slow dependency can consume all concurrency and starve critical dependencies.

### Mistake 6 — Increasing Connection Count Because HTTP/2 Uses One Socket

One connection multiplexes many streams. Monitor stream limits and in-flight calls, not just sockets.

### Mistake 7 — Ignoring LBs, DNS, and Rollouts

Long-lived connections stick to old backends; configure appropriate idle/max lifetimes and draining.

### Mistake 8 — Retrying Every POST After Timeout

The server may have committed; require idempotency keys or handle ambiguous states.

### Mistake 9 — One Unbounded Pool per Tenant

Pools and connections grow linearly with tenant count. If isolation is needed, enforce global capacity and eviction policies.

### Mistake 10 — Testing Only When Backends Are Healthy

Pool failures emerge when downstreams stall, networks reset, or deployments roll out. Test those conditions explicitly.

## 26. Design Checklist

1. Where is the client/channel created and when is it closed?
2. What actual protocol runs on each hop: HTTP/1.1, HTTP/2, or gRPC?
3. Is pool max scoped per host, route, or entire manager?
4. Is there a concurrency limiter independent of connection count?
5. Are pending queues and acquire timeouts bounded?
6. Are connect, TLS, response timeouts, and overall deadlines separated?
7. Does the retry policy specify idempotency, attempts, and total budget?
8. Are pod counts, autoscaling, and backend capacity factored in?
9. Are response bodies and streaming resources closed/cancelled properly?
10. Have LB/NAT idle timeouts, DNS refreshes, and graceful draining been tested?
11. Are TLS/mTLS and per-request identities handled safely?
12. Are active/idle/pending, acquire latency, and retry metrics available?
13. Have bursts, slow backends, and lost responses after commit been tested?
14. When capacity is exhausted, what status does the API return to users?
15. Is there a recovery/rollback plan when changing pool configs?

## 27. Self-Check Questions

1. Why does reusing `HttpClient` reduce connection churn?
2. How does a connection pool differ from a concurrency limiter?
3. Over HTTP/2, how many requests can one connection serve, and where are the limits?
4. Why should a gRPC `ManagedChannel` be long-lived?
5. Active connections are at max and pending is rising: what are three possible root causes?
6. How do unclosed response streams impact a connection pool?
7. At 400 RPS and 150 ms mean duration, roughly how many requests are in flight on average?
8. If each pod caps calls at 100 and there are 30 pods, what is the theoretical peak concurrency hitting downstream?
9. Why cannot a connect timeout replace an end-to-end deadline?
10. Why does a payment timeout not prove the payment failed?
11. With an L4 LB, how can a long-lived HTTP/2 connection cause load skew?
12. What problems do connection idle timeout and maximum lifetime solve?
13. Do virtual threads eliminate the need to bound connections and downstream load?
14. If Inventory slows down 10x, how can raising `maxConnections` backfire?
15. Which metrics distinguish a connection leak from genuine backend overload?

## 28. Summary

- **Reuse long-lived clients/channels** rather than creating new transport instances per request.
- **Connection reuse reduces TCP/TLS overhead**, though connections can still be closed by LBs, NATs, servers, or rollouts.
- **HTTP/1.1 and HTTP/2 utilize connections differently**; bounding sockets does not equal bounding requests.
- **Pools and concurrency must be bounded intentionally** based on throughput, latency, pod counts, and downstream capacity.
- **Pending acquisition must be finite** and must not wait past remaining deadlines.
- **Timeouts are configured per phase and overall deadline**, never granting a fresh budget per retry.
- **Retries must be semantically safe**, using idempotency keys and reconciliation for side effects.
- **Monitor active/idle/pending, churn, retries, and downstream saturation** to locate real bottlenecks.
- **Test under network faults, slow backends, and deployments**, not just healthy links.
- **Never use connection pools to hide overly long synchronous call chains** or hold DB transactions across network waits.

Final question: **when Inventory suddenly slows down tenfold, does Order cap call volume, respect deadlines, release connections cleanly, and recover without amplifying failures into a retry storm?** A sound design answers with concrete configs, measurements, and tests.
