# Building REST APIs and HTTP Clients with Explicit Timeouts

## 1. Context: Reliable APIs Must Know When to Stop Waiting

In a Java/Spring system, a REST API typically receives a request, validates data, executes business logic, calls a database or other services, and returns an HTTP response. An endpoint may run well when every dependency is healthy, yet hang or hold resources indefinitely when a database, payment provider, or downstream service responds slowly.

A common mistake is configuring a timeout only at the gateway or setting only a read timeout on an HTTP client. In reality, a request can wait across multiple stages:
- Waiting to acquire a connection from the pool.
- Resolving DNS and establishing a TCP connection.
- Performing the TLS handshake.
- Sending the request.
- Waiting for response headers.
- Reading the response body.
- Waiting on retries or executing subsequent downstream steps.

If any stage lacks an appropriate bound, threads, connections, memory, or request slots can be held for a long time. When many requests wait simultaneously, the service can exhaust its thread pool or connection pool, impacting even requests that could otherwise finish quickly.

**Explicit timeout** means setting clear time limits on operations that can wait, based on the latency budget of the business flow. Timeouts help a service stop waiting on a dependency for too long, release resources, and execute controlled failure behavior.

Timeouts do not automatically make dependencies faster, do not guarantee the server has not performed a side effect, and do not replace retries, circuit breakers, idempotency, or graceful degradation. A sound design must combine clear API contracts with per-hop timeouts and an overall deadline.

After this lesson, learners can:
1. Design consistent REST resources, HTTP methods, status codes, and error responses.
2. Build Spring Boot controllers with validation, DTOs, and exception handling.
3. Distinguish connect, connection-pool acquisition, response/read, write, and end-to-end timeouts.
4. Configure explicit timeouts for RestClient, WebClient, and JDK HttpClient.
5. Allocate deadlines across multiple services to avoid unbounded request waiting.
6. Combine timeouts with bounded retries, idempotency, circuit breakers, and bulkheads.
7. Test timeouts and observe latency, timeout rates, and pool pressure in production.

## 2. REST APIs Are Resource Contracts

A REST API should represent resources and business states using URIs and HTTP semantics. Example of an order management API:

~~~text
GET    /api/v1/orders/{orderId}
POST   /api/v1/orders
PUT    /api/v1/orders/{orderId}
PATCH  /api/v1/orders/{orderId}
DELETE /api/v1/orders/{orderId}
GET    /api/v1/orders?status=PAID&page=0&size=20
~~~

The URI should identify the resource, while the HTTP method expresses the action. Avoid designing every operation as POST with verb names like /getOrder, /updateOrder, /deleteOrder unless there is a contract or compatibility reason.

A well-designed REST API must standardize:
- Resource naming and URI hierarchy.
- Request/response schemas.
- HTTP methods and semantics.
- Status codes.
- Validation and error model.
- Authentication/authorization.
- Pagination, filtering, and sorting.
- Idempotency and concurrency.
- Versioning and compatibility.
- Timeouts/deadlines and behavior when dependencies fail.

### 2.1. Choosing HTTP Methods by Semantics

| Method | Purpose | Idempotent by HTTP Semantics? | Example |
| --- | --- | --- | --- |
| GET | Read representation | Yes | Fetch order details |
| HEAD | Read metadata headers | Yes | Check resource |
| POST | Create or execute command | Not by default | Create an order |
| PUT | Replace representation at URI | Yes | Replace full address |
| PATCH | Partial modification | Not by default; depends on patch semantics | Update notes |
| DELETE | Delete or request deletion | Yes by semantics | Cancel resource if contract allows |

Idempotent means sending the same request multiple times has the same intended state effect as once; it does not mean the response must be identical or the server writes no logs. POST can be designed to be idempotent using an idempotency key, especially for order creation or payments.

### 2.2. Common Status Codes

| Code | Common Meaning | When to Use |
| --- | --- | --- |
| 200 OK | Success with response body | Reading or updating with representation |
| 201 Created | Resource created successfully | Can include Location |
| 202 Accepted | Accepted for asynchronous processing | Business completion not yet asserted |
| 204 No Content | Success without body | DELETE or update without returning representation |
| 400 Bad Request | Syntactically invalid/bad request | Malformed JSON, invalid parameters |
| 401 Unauthorized | Not validly authenticated | Missing or invalid token |
| 403 Forbidden | Authenticated but lacking permission | Not permitted to perform action |
| 404 Not Found | Not found or existence must not be disclosed | Resource does not exist per contract |
| 409 Conflict | State conflict | Duplicate, optimistic locking conflict |
| 422 Unprocessable Content | Syntactically valid but violates processing rules | Business validation if API chooses these semantics |
| 429 Too Many Requests | Rate limited | Rate limit or quota exceeded |
| 500 Internal Server Error | Unexpected server error | Unmapped specific exception |
| 502 Bad Gateway | Gateway received invalid response from upstream | Proxy/gateway |
| 503 Service Unavailable | Temporarily unable to serve | Overload, maintenance, dependency unavailable |
| 504 Gateway Timeout | Gateway did not receive timely upstream response | Timeout at gateway |

Do not return 200 for every outcome and bury error codes in the body when clients need HTTP semantics for retries, caching, monitoring, or error handling. Likewise, do not use 500 for every validation or authorization failure.

## 3. Designing Request and Response DTOs

Do not expose JPA entities directly as API contracts. Entities reflect the persistence model; DTOs reflect the public contract. Returning entities can accidentally alter the API when database mappings change, leak internal fields, or cause JSON circular references.

DTO example:

~~~java
public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderLineRequest> lines,
    @NotBlank String currency
) {}

public record OrderLineRequest(
    @NotBlank String productId,
    @Positive int quantity
) {}

public record OrderResponse(
    String orderId,
    String status,
    BigDecimal totalAmount,
    String currency,
    Instant createdAt
) {}
~~~

Controllers must apply appropriate validation:

~~~java
@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final OrderApplicationService orderService;

    public OrderController(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderResponse created = orderService.create(request);
        URI location = URI.create("/api/v1/orders/" + created.orderId());
        return ResponseEntity.created(location).body(created);
    }

    @GetMapping("/{orderId}")
    public OrderResponse get(@PathVariable String orderId) {
        return orderService.get(orderId);
    }
}
~~~

Imports and domain types are omitted to focus on structure. In a real application, clearly define DTO validation, authorization in the application/service layer, and mapping between domain models and responses.

### 3.1. Syntactic Validation vs. Business Validation

Syntactic validation can check:
- Required fields.
- Length, format, and data types.
- Positive quantities.
- Non-empty lists.
- Valid date/time formats.

Business validation can check:
- Customer is active.
- Product is sellable.
- Quantity does not exceed limits.
- Order can transition from its current state to the requested state.
- Currency is supported.

Do not force all validation into annotations. Conditions requiring business state queries or spanning multiple components belong in the application/domain service with clear transaction semantics.

### 3.2. Pagination, Filtering, and Sorting

List APIs should cap page sizes and use stable sorting rules:

~~~http
GET /api/v1/orders?status=PAID&page=0&size=20&sort=createdAt,desc
~~~

You should:
- Set a default and maximum page size.
- Allowlist sortable fields; never concatenate client-supplied field names directly into SQL.
- Have a stable tie-breaker order, such as createdAt plus orderId.
- Consider cursor pagination for large datasets or continuously changing data.
- Enforce authorization and tenant scope before returning counts/results.
- Prevent unbounded page sizes from causing heavy load.

Pagination is not just a UI detail; it affects query plans, memory, response size, and latency.

## 4. Consistent Error Responses with Problem Details

Clients need to understand errors without relying on stack traces or internal exception names. Spring Framework supports Problem Details per RFC 9457 in modern versions. A response can contain:
- type: error category or explanatory documentation.
- title: short summary title.
- status: HTTP status.
- detail: client-safe details.
- instance: URI of the request that errored.
- extension fields: errorCode, fieldErrors, correlationId.

Example:

~~~json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Request validation failed",
  "status": 400,
  "detail": "One or more fields are invalid.",
  "instance": "/api/v1/orders",
  "errorCode": "ORDER_REQUEST_INVALID",
  "fieldErrors": [
    {
      "field": "lines[0].quantity",
      "code": "must-be-positive"
    }
  ],
  "correlationId": "01JEXAMPLE"
}
~~~

Never return SQL, stack traces, internal hosts, secrets, or another tenant's data in error bodies. Correlation IDs help clients/support correlate with logs/traces, but should not be used as high-cardinality metric labels.

### 4.1. Centralized Exception Handling

Spring Boot example:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ProblemDetail handleNotFound(
            OrderNotFoundException exception,
            HttpServletRequest request) {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        problem.setTitle("Order not found");
        problem.setDetail("The requested order does not exist.");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("errorCode", "ORDER_NOT_FOUND");
        return problem;
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ProblemDetail handleValidation(
            MethodArgumentNotValidException exception,
            HttpServletRequest request) {
        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setTitle("Request validation failed");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("errorCode", "REQUEST_INVALID");
        return problem;
    }
}
~~~

This is an abbreviated example. Add handlers for domain errors, conflicts, authentication/authorization, malformed JSON, upstream timeouts, and unexpected errors. Do not expose raw exception messages if they might contain sensitive data.

### 4.2. Timeouts in the Response Contract

If a service calls a dependency and hits a timeout, choose the appropriate status based on role:
- API directly depends on upstream and cannot complete: typically 503 or 504 depending on contract and gateway position.
- API receives an async command and has persisted a durable job: can return 202 and an operation resource.
- Client request times out while waiting: the client may not know whether the server committed or not.

Do not turn every timeout into 500. Distinguish internal timeouts, upstream timeouts, caller cancellations, and expired deadlines. Stable error codes help clients handle failures without parsing text.

## 5. Timeouts Are Several Distinct Limits

An HTTP call has multiple stages. Library terminology varies, so read the semantics of the specific client and version in use.

| Timeout | What It Limits | Risk If Omitted |
| --- | --- | --- |
| Pool acquisition | Time waiting to borrow a connection from the pool | Requests queue indefinitely when pool is exhausted |
| Connect | Time to establish TCP connection | Long waits when host/network is unreachable |
| TLS handshake | Time to complete TLS if exposed separately by client | Secure connections hang during handshake |
| Response/header | Time waiting for response or headers from server | Waiting too long for upstream to respond |
| Read/socket | Interval waiting for next data from socket | Body stream can stall midway |
| Write | Time sending request/body | Uploads or socket writes stall |
| Request/call deadline | Overall time limit for one call per client semantics | Individual stages are bounded, yet total remains too long |
| End-to-end deadline | Budget for the entire business request across services | Each hop waits within its limit, yet total violates SLO |

Not every client exposes a separate setting for every timeout type. Some libraries use response timeout, socket timeout, or call timeout with different semantics. Check actual version docs and APIs—never copy a configuration to another library assuming equivalence.

### 5.1. Connect Timeout

Connect timeout limits connection establishment time. It does not limit how long the server takes to process the request after the connection succeeds.

Example:
- Service A opens a connection to B.
- TCP connect finishes in 20 ms.
- B accepts the request but processes for 10 seconds.
- A 300 ms connect timeout does not stop A from waiting 10 seconds for the response.

### 5.2. Pool Acquisition Timeout

HTTP clients typically reuse connections. When all connections in the pool are busy, a new request waits until one becomes free. This is a separate queue.

If the pool maxes at 50 connections and 50 requests are all held by upstream for 5 seconds, the 51st request can stall waiting for the pool even while network and upstream are functioning. Set a pending/acquire timeout and bound concurrency.

### 5.3. Response/Read Timeout

Response timeout typically bounds waiting for the response or intervals between data, depending on the client. Socket read timeout can be an inactivity interval without receiving bytes; if the server trickles a little data steadily, total stream duration can still be long.

For streaming responses or large file downloads, understand the semantics between idle timeout and total deadline. A 1-second timeout per read does not necessarily cap the entire download at 1 second.

### 5.4. Request/Call Timeout

Some clients support an overall deadline for a single HTTP exchange. This is a crucial layer to bound connect, send, and receive per library semantics. However, do not assume every request timeout API covers all body processing or callbacks; verify docs and test on the actual version.

### 5.5. End-to-End Deadline

A request from gateway through order-service, inventory-service, and payment-service consumes time across multiple hops. Propagate a deadline budget or remaining timeout so downstream services know how much time remains. If every service hardcodes 5 seconds, a multi-tier call chain can stretch far beyond the SLO.

## 6. Allocating the Time Budget

Suppose the client has a 3-second total timeout. The gateway reserves 200 ms for auth/routing and 2.8 seconds for the backend. order-service needs:
- 150 ms for local processing and queries.
- At most 700 ms for inventory.
- At most 900 ms for payment.
- 250 ms for saving the order and returning the response.
- Remaining margin for network, scheduling, and variance.

These are illustrative numbers; actual figures must be based on latency baselines, SLOs, workloads, and tail distributions.

Key principles:
- Downstream timeouts must be smaller than the caller's remaining deadline.
- A service's timeout should leave enough time to serialize responses and clean up.
- Do not add unbounded retries into the budget.
- Do not configure every hop with the same large timeout.
- Keep a safety margin for queueing, network, and scheduling.
- Inspect p95/p99, not just averages.

### 6.1. Layered Budget Example

~~~text
Mobile/client deadline:          3.0 s
  API gateway budget:            2.8 s
    order-service budget:        2.4 s
      inventory call:            0.6 s
      payment call:               0.9 s
      local work + DB:            0.5 s
      response/overhead reserve:  0.4 s
  gateway/client reserve:         0.2 s
~~~

Steps inside order-service can be sequential or parallel; if parallel, total budget calculation differs, yet fan-out and cancellation must still be controlled. Never sum parallel branch timeouts or assume the caller can wait longer than the deadline.

### 6.2. Deadline Propagation

You can pass an absolute deadline or remaining duration via request context/internal headers. When passing timestamps, machines must handle clock skew; when passing remaining duration, each hop must subtract elapsed time and never reset back to the initial value.

Internal headers are not trustworthy merely because they start with X. Gateways/service meshes should strip or overwrite client-supplied headers, then establish trusted context. Do not allow clients to extend deadlines past server policy limits.

### 6.3. Do Not Rely Only on Client Timeouts

If a client times out after 2 seconds, the server may still keep running and write to the database afterward. For caller-cancelled requests, the application should handle cancellation/interruption appropriately and decide whether the operation is allowed to continue.

For state-mutating commands:
- Check the idempotency key.
- Persist operation state and return 202 if appropriate.
- Never assume timeout implies transaction rollback.
- Provide a status lookup endpoint if the client does not know whether commit occurred.
- Use transactions and outboxes to keep side effects consistent.

## 7. Configuring HTTP Clients in Spring: Choosing the Right API

Common options:
- **RestClient:** modern synchronous API in Spring Framework 6.1+, suitable for blocking request/response.
- **WebClient:** reactive/non-blocking API, suitable for streaming and reactive stacks.
- **RestTemplate:** legacy synchronous API still present in many codebases; review framework roadmap and project standards.
- **JDK HttpClient:** Java's built-in HTTP client, usable via a request factory or directly.
- **Apache HttpClient 5 / Jetty client / Reactor Netty:** provide connection pooling and timeout controls per implementation.

Do not use WebClient simply because a system has multiple services. If an application uses Spring MVC and synchronous calls, RestClient can be simpler. Calling WebClient in a blocking manner inside a blocking application loses reactive benefits if not designed appropriately.

The Spring Boot/Spring Framework version determines available APIs. RestClient was introduced in Spring Framework 6.1; request factory and client connector configurations must match dependency versions. Before copying snippets, check the BOM and library versions in use.

## 8. RestClient with Apache HttpClient 5: Configuring Pool and Timeouts

The example below illustrates Spring Framework 6.1+ and Apache HttpClient 5. Method names and packages may vary across minor versions; use dependency versions managed by the Spring Boot BOM.

~~~java
@Configuration
public class PartnerHttpConfiguration {

    @Bean
    CloseableHttpClient partnerApacheClient() {
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
            .setConnectTimeout(Timeout.ofMilliseconds(300))
            .setSocketTimeout(Timeout.ofMilliseconds(900))
            .build();

        PoolingHttpClientConnectionManager connectionManager =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(30)
                .setDefaultConnectionConfig(connectionConfig)
                .build();

        RequestConfig requestConfig = RequestConfig.custom()
            .setConnectionRequestTimeout(Timeout.ofMilliseconds(150))
            .setResponseTimeout(Timeout.ofMilliseconds(900))
            .build();

        return HttpClients.custom()
            .setConnectionManager(connectionManager)
            .setDefaultRequestConfig(requestConfig)
            .evictExpiredConnections()
            .build();
    }

    @Bean
    RestClient partnerRestClient(CloseableHttpClient partnerApacheClient) {
        HttpComponentsClientHttpRequestFactory factory =
            new HttpComponentsClientHttpRequestFactory(partnerApacheClient);

        return RestClient.builder()
            .baseUrl("https://partner.example")
            .requestFactory(factory)
            .build();
    }
}
~~~

Main imports belong to Apache HttpClient 5 and Spring HTTP client. The example assumes the Apache HttpClient 5 dependency is declared. Verify constructors and timeout types against the project's exact Spring/HttpClient versions.

Meaning of the illustrative values:
- Connect 300 ms: limits connection establishment.
- Socket 900 ms: limits waiting for socket data per client semantics.
- Pool acquisition 150 ms: limits waiting for a connection from the pool.
- Response 900 ms: limits waiting for response per RequestConfig.
- Total pool 100, max 30 connections per route: limits connection concurrency.

These numbers are not production defaults. Choose them based on latency distribution, traffic, downstream capacity, and total deadline. If streaming response bodies, examine how socket timeout and response timeout interact in practice.

### 8.1. Calling APIs via RestClient

~~~java
@Service
public class PartnerCatalogClient {
    private final RestClient restClient;

    public PartnerCatalogClient(
            @Qualifier("partnerRestClient") RestClient restClient) {
        this.restClient = restClient;
    }

    public PartnerProduct getProduct(String productId) {
        return restClient.get()
            .uri("/api/products/{id}", productId)
            .retrieve()
            .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new PartnerProductNotFoundException(productId);
                }
            )
            .body(PartnerProduct.class);
    }
}
~~~

Add corresponding DTOs, exceptions, and error mappings. For 4xx/5xx errors, RestClient throws exceptions via default status handlers; custom handlers standardize domain errors. Do not catch all exceptions and return null, as this loses timeout, protocol error, and business error information.

### 8.2. Connection Pools Are Finite Resources

Pools that are too small make requests wait longer; pools that are too large can overload upstream or exceed file descriptor/connection limits. Measure:
- Leased/active connections.
- Available/idle connections.
- Pending acquisitions.
- Acquisition latency and timeouts.
- Connection reuse/eviction.
- Connections per route/host.

Size maxConnPerRoute according to dependency capacity, not just application thread count. If upstream caps concurrency at 50 requests, a client pool of 500 creates no extra real capacity.

### 8.3. Idle Eviction and Connection Lifetime

Connections can be closed by load balancers or servers when idle. Clients need strategies to validate/evict stale connections, TTLs, or appropriate connection lifetimes. Do not set lifetimes arbitrarily low causing constant handshakes, nor hold connections forever regardless of intermediate infrastructure.

## 9. RestClient with JDK HttpClient

Java HttpClient supports connect timeout at the client level and request timeout at the HttpRequest level. Example:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(300))
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://partner.example/api/products/42"))
    .timeout(Duration.ofMillis(900))
    .header("Accept", "application/json")
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
~~~

Connect timeout bounds connection establishment; request timeout bounds request duration per JDK HttpClient semantics. It does not expose the full set of connection-pool acquisition knobs found in Apache's pool. If detailed pool limits, connection reuse policies, or socket-specific controls are needed, consider another client implementation.

JDK HttpClient has both synchronous and asynchronous APIs. With sendAsync, properly handle CompletionStage, cancellation, and exceptions. Never block event loops or shared thread pools with unbounded blocking operations.

## 10. WebClient with Reactor Netty: Timeouts and Connection Pools

WebClient fits reactive applications or when streaming/non-blocking I/O is needed. Reactor Netty lets you configure connection pools, connect timeouts, and response timeouts.

~~~java
@Configuration
public class PartnerWebClientConfiguration {

    @Bean
    WebClient partnerWebClient() {
        ConnectionProvider provider =
            ConnectionProvider.builder("partner-pool")
                .maxConnections(100)
                .pendingAcquireMaxCount(200)
                .pendingAcquireTimeout(Duration.ofMillis(150))
                .build();

        HttpClient httpClient = HttpClient.create(provider)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 300)
            .responseTimeout(Duration.ofMillis(900));

        return WebClient.builder()
            .baseUrl("https://partner.example")
            .clientConnector(new ReactorClientHttpConnector(httpClient))
            .build();
    }
}
~~~

This is an illustrative configuration for Reactor Netty. If separate idle read/write timeouts are needed, configure appropriate handlers while checking lifecycle and impact on connection reuse. Do not mechanically add ReadTimeoutHandler to every call without understanding whether it measures idle socket time or total duration.

### 10.1. Calling WebClient with an Overall Deadline

~~~java
public Mono<PartnerProduct> getProduct(String productId) {
    return webClient.get()
        .uri("/api/products/{id}", productId)
        .retrieve()
        .bodyToMono(PartnerProduct.class)
        .timeout(Duration.ofSeconds(1));
}
~~~

The timeout operator on the publisher limits wait time in the reactive chain and emits TimeoutException if exceeded. It does not replace connect/pool timeout configs and does not guarantee the server stopped processing side effects. Verify how cancellation propagates to the connector and downstream operations in your exact version.

### 10.2. Do Not Arbitrarily Mix Blocking and Reactive

A Spring MVC controller calling WebClient and blocking holds a servlet thread while waiting, so timeouts and pool/thread capacities still matter. A WebFlux controller making blocking JDBC calls on the event loop can stall the entire event loop.

Choose a synchronous or reactive model consistent with your stack. If integrating a blocking dependency inside a reactive flow, use an appropriate scheduler and bound concurrency; do not simply swap RestTemplate for WebClient and assume the service is now non-blocking.

## 11. Read Timeout, Response Timeout, and Total Timeout Differ

Suppose a server sends a response body one chunk every 500 ms for 30 seconds:
- A 1-second idle read timeout may never trigger because data keeps arriving within short intervals.
- A 2-second total call deadline limits the total waiting time per client semantics.
- A 3-second gateway timeout may cancel the caller-side request, while the server/upstream may keep running.
- Client disconnect may not stop a query or side effect already executing on the server.

For downloads/streaming:
- Set an idle timeout to detect stalled connections.
- Set a total deadline if the business operation has an overall limit.
- Support resume/range or chunking for large files.
- Limit size and throughput.
- Cancel streams/release resources when the caller cancels.

For long polling, server-sent events, or WebSockets, timeout policies differ from short request/response calls. Do not apply a few-second deadline when the protocol requires long-lived connections; instead configure heartbeats, idle timeouts, reconnects, and resource limits.

## 12. Timeouts for Databases and Other Dependencies

HTTP timeouts are insufficient if a service also calls:
- JDBC/databases.
- Redis/caches.
- Kafka producers/consumers.
- Object storage.
- External payment/email providers.
- DNS or identity providers.

For JDBC, control connection acquisition, statement/query timeout, transaction timeout, and pools. For Redis, configure connect/command timeouts and pool borrow timeouts. For Kafka, configure delivery timeout, request timeout, and consumer poll settings per goals. Exact property names depend on client/version.

Do not set a single timeout across all dependencies. Simple read queries, payment authorizations, and file exports have different latency profiles. Timeouts must align with operations and business priorities.

### 12.1. Timeouts and Transactions

If a database transaction stays open while making downstream HTTP calls, connections/locks can be held for a long time. Avoid opening a transaction and then calling a slow dependency whenever possible. Consider splitting steps, outbox/sagas, optimistic concurrency, and proper commit boundaries.

### 12.2. Cancellation Does Not Mean Rollback

Client timeouts can occur after the server has already committed. Database statement cancellation might not be delivered or stop execution in time. A payment provider might have authorized even though the client never received the response.

For commands with side effects, design:
- Unique idempotency keys per business operation.
- Transaction status lookups.
- Retrying with the same key rather than creating a new operation.
- Reconciliation with providers.
- Outboxes and state machines for multi-step flows.

## 13. Retries: Use Only with Sound Justification

A timeout signals that a call did not complete within its deadline. Retries can help with transient failures, yet they can also amplify load and create duplicate side effects.

A retry policy needs:
- An allowlist of retryable errors.
- Small retry count and total time cap.
- Exponential backoff.
- Jitter to prevent synchronized retry bursts.
- Per-service/operation retry budgets.
- Idempotency for write operations.
- Respect for Retry-After on 429/503 when appropriate.
- No retries on validation, auth, or unrecoverable 4xx errors.
- No retries once the deadline has expired.

Pseudocode example:

~~~text
deadline = now + 2 seconds
attempt = 0

while attempt < 2:
    remaining = deadline - now
    if remaining <= 0:
        fail with deadline exceeded

    call dependency with timeout <= remaining

    if success:
        return result

    if error is not retryable:
        fail

    if operation is not safe/idempotent:
        fail or query operation status

    delay = bounded exponential backoff + random jitter
    if delay >= remaining:
        fail

    wait delay
    attempt += 1
~~~

This illustrates the principle, not production code. Do not use Thread.sleep on servlet/event-loop threads; use an appropriate scheduler or resilience library. Ensure each attempt does not exceed the remaining deadline.

### 13.1. Retry Storms

Suppose a service receives 1,000 requests/second and each retries 3 times when a dependency slows down. Upstream may receive up to 4,000 requests/second right while its capacity is degraded. Multiple services in a call chain retrying together multiplies load exponentially.

Mitigations:
- Retry at one chosen layer, not every layer.
- Cap attempt counts and total retry budgets.
- Backoff with jitter.
- Circuit breakers when error thresholds are crossed.
- Bulkheads and admission control.
- Never retry requests past their deadline.
- Use idempotency keys for commands.

## 14. Circuit Breakers, Bulkheads, and Rate Limits

Timeouts bound a single call; circuit breakers prevent repeatedly calling a failing dependency. Bulkheads isolate resources per dependency or workload. Rate limits cap incoming request rates.

**Circuit breakers** typically have three states:
- Closed: permits calls while monitoring errors/latency.
- Open: temporarily blocks calls and returns errors/fallbacks quickly.
- Half-open: allows a limited number of probes to determine whether the dependency has recovered.

**Bulkheads** can limit concurrent calls or isolate thread pools/connection pools per dependency. If payment slows down, it should not consume all resources and take down catalog as well.

**Rate limits** protect both the service and downstream from bursts. Distinguish limits by user, tenant, API key, route, and global capacity.

Timeouts, breakers, and bulkheads complement one another:
- Timeouts stop calls from holding resources too long.
- Bulkheads keep one dependency from exhausting total capacity.
- Breakers shed calls to dependencies showing signs of failure.
- Rate limits control incoming load.
- Fallbacks allow degraded responses when business rules permit.

Never configure a fallback to return fabricated data or confirm a transaction as successful when the payment dependency has not verified it.

## 15. Security When Building REST APIs and HTTP Clients

### 15.1. Authentication and Authorization

- Validate tokens/certificates for issuer, audience, signature, and expiry.
- Check permissions on every resource/action.
- Verify tenant identity; never trust client-supplied headers.
- Do not let hard-to-guess IDs substitute for authorization.
- Restrict admin endpoints and Actuator.
- Do not leak the existence of cross-tenant resources via unintended error differences.

### 15.2. Inputs and Outputs

- Validate size, type, format, and content.
- Bound request bodies and multipart uploads.
- Prevent mass assignment using dedicated DTOs.
- Do not deserialize dangerous polymorphic types indiscriminately.
- Encode outputs appropriately for context.
- Cap page size, filter complexity, and sort allowlists.

### 15.3. HTTP Clients and SSRF

If a client accepts URLs from users or manipulable configuration, Server-Side Request Forgery risks arise. Disallow arbitrary requests to localhost, metadata endpoints, private networks, or internal admin services. Use host/scheme allowlists, proper DNS/IP validation, egress policies, and redirect validation.

Do not forward Authorization headers or cookies to other hosts simply because a client follows a redirect. Define explicit redirect and credential propagation policies.

### 15.4. Secrets and Logging

- Fetch credentials from a secret manager.
- Never hardcode tokens/passwords in source or committed YAML.
- Do not log Authorization, Cookie, payment data, or unnecessary PII.
- Redact headers/bodies in HTTP wire logging.
- Keep correlation IDs, but never log sensitive data alongside them.
- Rotate credentials and scope privileges per dependency.

## 16. Externalizing Timeout Configuration

Do not hardcode timeouts at every call site. Use configuration properties so values can be tuned per environment while still validating inputs and enforcing maximum bounds.

YAML example:

~~~yaml
clients:
  partner:
    base-url: https://partner.example
    connect-timeout: 300ms
    connection-request-timeout: 150ms
    response-timeout: 900ms
    total-timeout: 1200ms
    max-connections: 100
    max-connections-per-route: 30
~~~

Configuration properties example:

~~~java
@ConfigurationProperties(prefix = "clients.partner")
@Validated
public record PartnerClientProperties(
    URI baseUrl,
    @NotNull Duration connectTimeout,
    @NotNull Duration connectionRequestTimeout,
    @NotNull Duration responseTimeout,
    @NotNull Duration totalTimeout,
    @Min(1) int maxConnections,
    @Min(1) int maxConnectionsPerRoute
) {}
~~~

This is an illustrative configuration model; enable configuration properties scanning/registration in Spring Boot and add validations such as positive timeouts, totalTimeout larger than appropriate stages, and per-route pool not exceeding total pool. Do not expose secrets via actuator configprops/env endpoints.

### 16.1. Do Not Let Environment Config Break Deadlines

Staging might use a 5-second timeout because test servers are slow while production uses 1 second; or an override might accidentally bump it to 60 seconds. Enforce maximum-limit policies, log non-sensitive config values at startup, and maintain dashboards/alerts tracking timeout configuration versions.

Changing a timeout is a behavior and capacity change. Review, test, and roll it out like a config change rather than treating it as just tweaking a number.

## 17. API Versioning and Backward Compatibility

A public API needs a versioning policy:
- URI versioning such as /api/v1/orders.
- Header/media type versioning if standardized by the organization.
- Backward-compatible additive changes.
- Deprecation and sunset notices.
- Consumer contract tests.
- Migration guides.

Not every new field is safe. Adding an enum value can break old consumers doing strict deserialization. Changing an optional field to required is a breaking change. Altering meaning/status transitions can break logic even if the JSON schema stays identical.

Versioning does not replace contract compatibility. Document which consumers use an API, deprecation schedules, and owners so old endpoints do not persist indefinitely.

## 18. Idempotency for POST and Command APIs

Timeouts leave the client uncertain whether the server finished processing. On order creation POSTs, clients might retry and create two orders if the server lacks idempotency.

One flow:
1. Client generates a unique idempotency key for a business intent.
2. Sends the key in a header.
3. Server stores the key alongside tenant, operation, and request fingerprint.
4. If the key was already processed with the same payload, return the stored result.
5. If the key matches but the payload differs, return conflict.
6. If the operation is in flight, return a processing status or wait within a bounded deadline.
7. The idempotency record TTL must cover the retry window and business obligations.

Example:

~~~http
POST /api/v1/orders
Idempotency-Key: 7a5b0a4d-...
Content-Type: application/json
~~~

Idempotency keys must be scoped properly to tenant/user/operation and stored durably. Storing only in local memory or volatile caches may not protect across failovers.

## 19. Observing REST APIs and HTTP Clients

A well-timed system needs to know where calls are slow and why. Measure:
- Request rate by route/method.
- Success/error rate by status and outcome.
- Server duration p50/p95/p99.
- Client dependency duration p50/p95/p99.
- Connect, pool acquire, and response timeout counts.
- Active/idle/pending connections.
- Retry attempts and retry exhaustion.
- Circuit breaker state/transitions.
- Cancellations/deadlines exceeded.
- Request/response sizes.
- Trace spans for downstream calls.
- Business completion rates.

### 19.1. Distinguishing Timeouts Across Layers

Metric names should indicate whether a timeout occurred at:
- Gateway/client deadline.
- Pool acquisition.
- TCP connect.
- TLS handshake if instrumentable.
- Response/read.
- Application deadline.
- Database statement/connection.
- Async message processing deadline.

If there is only one counter named http_timeout, incident responders will not know whether to investigate pools, network, or upstream.

### 19.2. Tracing

A checkout trace might show:
- Gateway: 40 ms.
- order-service local processing: 100 ms.
- inventory HTTP call: 700 ms.
- payment HTTP call: timeout after 900 ms.
- Order API returns 503 after 1.9 seconds total.

Spans should carry dependency name, operation, status, and timeout outcome. Do not record request bodies containing sensitive data in traces. Parent span duration includes child spans; do not sum nested durations into total latency.

### 19.3. Cardinality and Sensitive Data

Never use orderId, userId, tokens, raw URL queries, or exception messages as metric labels. Use route templates like /orders/{orderId}, status class, dependency, and outcome. Correlation IDs belong in access-controlled logs/traces rather than metric labels.

## 20. Testing Timeouts and REST Contracts

### 20.1. Controller Tests

Use MockMvc or WebTestClient depending on the stack to test:
- HTTP methods/routes.
- Request validation.
- Status codes.
- Response schemas.
- Problem Details.
- Authentication/authorization.
- Pagination/filtering behavior.
- Headers and content negotiation.

Illustrative MockMvc example:

~~~java
mockMvc.perform(post("/api/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {"customerId":"","lines":[],"currency":"VND"}
            """))
    .andExpect(status().isBadRequest())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_PROBLEM_JSON));
~~~

This snippet requires proper Spring test setup and exception handlers. Do not check status codes alone; verify errorCode/field errors per contract.

### 20.2. Client Timeout Tests

Use a mock HTTP server like WireMock or MockWebServer to simulate:
- Connection stalling or unreachable host.
- Slow response headers.
- Slow chunked body reads.
- Server returning 500/503/429.
- Exhausted connection pool.
- Server sending response then closing the socket.
- Redirects to another host.
- Request committing side effects while response is lost.

Verify:
- Call terminates within expected bounds.
- Exceptions/outcomes are mapped properly.
- Connections are released.
- Retry counts do not exceed policy.
- No duplicate side effects are created.
- Metrics/traces classify timeouts properly.
- Threads/pools do not leak after repeated test runs.

### 20.3. Do Not Test Only the Happy Path

A client timeout configured properly for a server delaying 10 seconds can still hang during pool acquisition or TLS handshake. Tests must cover all stages where the client implementation actually provides timeout controls.

### 20.4. Load Testing and Saturation

As concurrency increases, measure:
- Active threads and queues.
- Pool leased/pending counts.
- Timeout rates.
- p95/p99 latencies.
- Upstream concurrency.
- Retry amplification.
- Memory and GC.

If timeouts rise alongside pending acquisitions while connect/response latencies look normal, the pool may be too small or downstream is holding connections too long. If the pool has no pending waits yet response timeouts rise, investigate upstream/network.

## 21. Timeouts in Async and Message-Driven APIs

Not every operation should keep an HTTP request open until completion. For long-running work:
1. API authenticates and accepts the command.
2. Persists durable job/operation state.
3. Publishes an event via outbox or queue.
4. Returns 202 Accepted with an operation ID/Location.
5. Client polls or receives a webhook/event upon completion.
6. Operation has clear statuses, deadlines, retry policies, and terminal states.

Example:

~~~http
HTTP/1.1 202 Accepted
Location: /api/v1/operations/op-123
Retry-After: 2
Content-Type: application/json

{
  "operationId": "op-123",
  "status": "PENDING"
}
~~~

Clients can call GET on the operation resource. Avoid aggressive polling; support backoff, webhooks, or SSE when appropriate. Operation statuses must be protected by authorization and tenant scoping.

### 21.1. Consumer Timeouts

Workers also need limits:
- Max processing duration.
- Dependency call deadlines.
- Message visibility/lease/ack timeouts.
- Retry counts and DLQ.
- Idempotency/deduplication.
- Heartbeats/lease renewals for long jobs.
- Shutdown grace periods.

HTTP timeouts and consumer processing timeouts must coordinate so APIs do not return 202 while jobs loop endlessly or get acked before commit.

## 22. Handling Caller Cancellation and Server Shutdown

Callers can close connections or cancel requests. Applications must determine:
- Can downstream calls be cancelled?
- Can database statements be cancelled?
- If a command has committed, should outbox processing continue?
- Should an error be returned or operation state persisted?
- How are in-flight requests drained during pod shutdown?

During rolling deployments, the server should stop accepting new requests, wait for in-flight requests within a grace period, and then close connections/pools. If the shutdown timeout is too short, committing transactions may be interrupted; if too long, rollouts and recoveries slow down.

Never treat client cancellation as a guaranteed signal to roll back business state. Side effects require state machines and idempotency.

## 23. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting only connect timeout | Server can process indefinitely after connecting | Add response/call deadlines |
| Setting only read timeout | Pool acquisition or connect still stalls | Configure timeouts per stage |
| No pool acquisition timeout | Requests queue when pool saturates | Bound pending wait/count |
| Setting 5 seconds on every hop | Total call chain exceeds SLO | Propagate deadline/remaining budget |
| Infinite retries | Retry storms and resource exhaustion | Max attempts, backoff, jitter, budgets |
| Retrying non-idempotent POST | Duplicate orders/charges | Idempotency keys and status lookups |
| Assuming timeout = server rollback | Misjudging transaction state | Check operation state/reconcile |
| Blocking calls with WebClient arbitrarily | Pins threads and loses reactive benefits | Keep stack and thread model consistent |
| Using read timeout as total timeout | Streams can drag on indefinitely | Idle timeout + total deadline |
| Pool too large | Overloads upstream | Align pool with downstream capacity |
| Pool too small | Pending acquisitions and latency | Measure pool pressure, tune deliberately |
| Logging full HTTP wire data | Leaks tokens/PII | Redaction and selective logging |
| Catching all exceptions and returning null | Loses error classification | Map timeouts, upstream errors, domain errors separately |
| Not testing slow bodies | Timeouts work only on response headers | Test streaming/chunked responses |
| Assuming client cancel stops server | Side effects may still commit | Idempotency, cancellation, and reconciliation |

## 24. Process for Implementing Safe REST APIs and Clients

**Step 1 — Define the contract.** Lock down resources, methods, statuses, DTOs, validation, error models, auth, pagination, and versioning.

**Step 2 — Determine the latency budget.** Use SLOs and baselines to set caller deadlines, service budgets, and per-dependency timeouts.

**Step 3 — Choose the HTTP client.** RestClient for synchronous calls, WebClient for reactive/streaming, JDK/Apache/Reactor based on pooling and timeout needs.

**Step 4 — Configure pools and timeouts.** Set connect, pool acquisition, response/read, and total deadlines per library semantics; bound pools/concurrency.

**Step 5 — Build resilience policies.** Timeouts, bounded retries, idempotency, circuit breakers, bulkheads, rate limits, and valid fallbacks.

**Step 6 — Secure the API.** Authentication, authorization, validation, input limits, tenant scope, SSRF protection, and secret redaction.

**Step 7 — Instrument.** Measure API latency/errors, dependency latency, timeout stages, pool pending, retries, breakers, and business outcomes.

**Step 8 — Test.** Contract tests, controller tests, delayed responses, pool exhaustion, cancellation, duplicate side effects, and load tests.

**Step 9 — Roll out.** Test in staging with latency injection; roll out with observability; tune from evidence instead of inflating timeouts to hide bugs.

**Step 10 — Operate.** Runbooks for upstream timeouts, pool exhaustion, retry storms, open breakers, and dependency recovery.

## 25. End-to-End Example: order-service Calling inventory and payment

Suppose POST checkout has a 2.5-second deadline. order-service calls:
- inventory-service to reserve.
- payment-service to authorize.
- database to save the order and outbox.

Illustrative policy:
- Pool acquisition per dependency: max 100 ms.
- Connect: max 250 ms.
- Inventory response timeout: 500 ms.
- Payment response timeout: 800 ms.
- Local DB/application work: dedicated budget.
- Total order-service deadline: 2.2 seconds, leaving margin for gateway/client.

Calls may be sequential or partially parallel. If inventory reservation succeeds but payment times out, order-service must release the reservation or transition the saga to pending/reconciliation per contract. If the payment provider already authorized yet the response was lost, retries must use the idempotency key and support transaction lookups.

Do not return 201 Created merely because a request was sent to the payment provider. Accurately determine the order status and resource creation conditions. If processing continues asynchronously, returning 202 and an operation status may be more appropriate.

### 25.1. Example State Machine

~~~text
CREATED
  → INVENTORY_RESERVED
  → PAYMENT_PENDING
  → PAYMENT_AUTHORIZED
  → CONFIRMED

Failure branch:
  PAYMENT_PENDING → PAYMENT_UNKNOWN
  PAYMENT_UNKNOWN → RECONCILING
  RECONCILING → CONFIRMED or PAYMENT_FAILED
  PAYMENT_FAILED → INVENTORY_RELEASED
~~~

This is a conceptual state machine. The PAYMENT_UNKNOWN state is critical when timeouts leave the service unsure whether the provider processed the request. Do not mark FAILED immediately and send a new payment when the previous transaction might have succeeded.

## 26. Designing APIs for Operations That Can Lose Connectivity

For critical commands, consider returning an operation resource:
- POST /orders accepts the command and idempotency key.
- Responds 202 with an operation ID.
- GET /operations/{id} returns status.
- Once in a terminal state, the operation holds the result or a link to the resource.
- Clients retry POST with the same key when no response is received.
- The server stores the request fingerprint and result to respond consistently.

This avoids holding HTTP connections open long, though it requires durable state storage, cleanup/retention, authorization, and API lifecycle management. Do not use 202 just to avoid setting timeouts on a task that ought to complete synchronously in short order.

## 27. Pre-Production Review Checklist for APIs/Clients

### API Contract
- [ ] URIs represent resources clearly.
- [ ] HTTP methods and idempotency semantics are accurate.
- [ ] Status codes have consistent meanings.
- [ ] DTOs are separated from persistence entities.
- [ ] Syntactic and business validation are clear.
- [ ] Error responses do not leak internals.
- [ ] Pagination/filtering/sorting are bounded.
- [ ] Authentication/authorization/tenant scoping are enforced.
- [ ] OpenAPI or contracts are up to date.

### HTTP Client
- [ ] Connect timeout is configured.
- [ ] Pool acquisition timeout/count are configured if pooled.
- [ ] Response/read timeout is configured.
- [ ] Total call/deadline is defined per client semantics.
- [ ] Pool size aligns with downstream capacity.
- [ ] Retries have max attempts, backoff, jitter, and retry budgets.
- [ ] Write operations have idempotency.
- [ ] Circuit breakers/bulkheads are appropriate.
- [ ] Redirects, TLS, DNS, and credential forwarding are controlled.
- [ ] Cancellations and response body resources are released.

### Operations
- [ ] Timeout metrics broken down by stage/outcome.
- [ ] Dashboards for pool active/pending counts.
- [ ] Dependency call traces.
- [ ] Alerts based on user impact/SLO.
- [ ] Tested delayed headers/bodies and pool exhaustion.
- [ ] Runbooks include steps to identify dependencies and mitigate.
- [ ] Timeout configs have validation and version tracking.

## 28. Practical Exercise

A Spring Boot order-service exposes a POST /orders API. The handler calls pricing-service, inventory-service, and payment-service using a default HTTP client without timeouts. When payment-service slows down, order-service's thread pool fills with active threads, p99 request latency exceeds 8 seconds, and users click place order multiple times.

**Requirement A — REST contract:** design request/response DTOs, status codes, validation, error responses, and idempotency keys for POST /orders.

**Requirement B — Timeout map:** specify pool acquisition, connect, response/read, and total deadlines for each dependency. Explain the total budget and reserve for local work.

**Requirement C — Client implementation:** choose RestClient or WebClient appropriate to the current stack; configure connection pools, explicit timeouts, and environment properties.

**Requirement D — Failure semantics:** describe what happens when inventory reserve succeeds but payment times out; handle unknown states and reconciliation.

**Requirement E — Retry/resilience:** specify retryable errors, max attempts, backoff, jitter, breakers, bulkheads, and concurrency limits.

**Requirement F — Observability:** propose metrics and traces to distinguish pool exhaustion, connect timeouts, response timeouts, and downstream latency.

**Requirement G — Testing:** write tests for slow responses, slow body streams, exhausted pools, payment commit with lost response, and duplicate POSTs with the same idempotency key.

**Requirement H — Rollout:** propose how to deploy timeout changes in staging/canary, success criteria, and rollback triggers if error rates increase.

A strong solution must specify **which layer each timeout applies to**, **what the total deadline is**, **whether the operation might already have committed**, and **how retries are prevented from creating duplicate side effects**.

## 29. Self-Check Questions

1. What components does a REST API contract need besides URIs?
2. How does PUT differ from PATCH semantically?
3. Why can a POST timeout create duplicate transactions when the client retries?
4. Does 202 Accepted mean the business process is complete?
5. Does connect timeout limit server processing time for a request?
6. What scenario does pool acquisition timeout address?
7. How do read timeouts and total request deadlines differ for streaming responses?
8. Why shouldn't every hop share the same 5-second timeout?
9. How do you propagate remaining deadlines without resetting the budget?
10. When should RestClient be used vs. when is WebClient appropriate?
11. What timeout controls does JDK HttpClient provide in the example?
12. Why can calling block on WebClient still tie up servlet threads?
13. How does a circuit breaker differ from a timeout?
14. How can retries amplify an incident?
15. How should idempotency keys be scoped and stored?
16. Why does client cancellation not prove the server rolled back?
17. Which metrics detect pool exhaustion?
18. Why shouldn't full HTTP headers/bodies be logged?
19. When should an async operation resource be used instead of keeping a request open?
20. Why must timeout config changes be reviewed like capacity changes?

## 30. Key Takeaways

- A REST API is a resource contract encompassing URIs, methods, statuses, DTOs, validation, security, and error models.
- **Timeouts must be explicit across multiple stages**: pool wait, connect, response/read, and overall deadline, per HTTP client semantics.
- **End-to-end deadlines must be budgeted across the call chain**; each service uses only its remaining budget.
- RestClient suits synchronous calls in modern Spring; WebClient suits reactive/streaming; JDK/Apache/Reactor offer distinct timeout and pooling capabilities.
- Timeouts do not guarantee the server has not committed. Commands require idempotency, operation statuses, and reconciliation.
- Retries need limits, backoff, jitter, and retry budgets; combine with circuit breakers, bulkheads, and rate limits to protect downstream.
- Tests must cover pool exhaustion, slow responses/bodies, cancellations, and committed side effects with lost responses.
- Metrics/traces must distinguish timeout stages, dependencies, pool pressure, and business outcomes.
- A reliable system knows **when to wait, how long at most to wait, when to stop, and what to do when an operation's outcome is unknown**.