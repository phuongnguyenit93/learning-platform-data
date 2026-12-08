# Managing Timeouts and Graceful Degradation at the Edge

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** API Gateway

## 1. Problem: The Edge Must Not Turn a Minor Incident into a System-Wide Outage

In a microservices system, **the edge** is where external requests enter: API Gateway, reverse proxy, ingress, or Backend for Frontend (BFF). This layer typically handles routing, authentication, rate limiting, connection management, context propagation, and sometimes data aggregation across services.

What looks like a simple client request can fan out across multiple backend branches:

```text
Mobile / Browser
      |
      | GET /home
      v
API Gateway / BFF
      |
      +---> ProfileService          (required)
      +---> OrderService            (required)
      +---> RecommendationService   (optional)
      '---> PromotionService        (optional)
      |
      v
Home Page Response
```

Suppose `RecommendationService` takes 8 seconds while profile and orders take 200 ms. If the gateway waits on every branch or retries endlessly, users lose the entire home page because of a non-essential recommendations widget.

Conversely, if the gateway cuts timeouts too aggressively or replaces every failed lookup with default values, it could display **wrong balances, wrong payment statuses, or wrong access permissions**. A fast system that returns business falsehoods is not reliable.

The problem has two tightly coupled goals:

1. **Intentional timeout management:** each request and branch operates under a finite time budget; wait only for what is needed, and cancel or halt new work once the deadline expires.
2. **Controlled graceful degradation:** when a dependency fails, preserve capabilities that remain **semantically valid, safe, and transparent**, instead of letting an optional branch crash the whole user journey.

Core principle:

> The edge must protect **time budgets, resources, and response contracts**. Fallbacks are valid only when replacement data is semantically meaningful and authorized.

## 2. API Gateway, BFF, and Backend: Who Is Responsible for What?

Not every resilience mechanism belongs in the gateway.

| Component | Appropriate Responsibilities | What It Should Not Do |
| --- | --- | --- |
| API Gateway / ingress | Routing, connection timeouts, load limits, initial auth, deadlines, proxy errors, telemetry, policy-driven caching | Guess business states or decide payment outcomes |
| BFF / API composition | Aggregating UI data; classifying required/optional branches; building partial responses per contract | Duplicate every domain service's business rules |
| Backend service | Protecting invariants, business validation, idempotency, transactions, authoritative decisions | Rely on the gateway to ensure data correctness |
| Client | Setting overall UX timeouts, rendering loading/error states, safe retries, offering refresh actions | Interpret a timeout as "the operation definitely never ran" |
| Network / proxy infra | Connections, service discovery, balancing, transport retries within safe bounds | Guarantee exactly-once business side effects |

For example, the gateway may observe that **`PaymentService` did not respond within the deadline**. It must not conclude "payment failed" or "payment succeeded"; that is an **undetermined state** if the request might have reached Payment and executed.

By contrast, a BFF may decide a product recommendations widget is optional and render the home page without it, because the UI contract explicitly defines how missing widgets appear.

Separating responsibilities puts fallbacks in the right layer and prevents building a gateway that is both fragile and hard to release independently.

## 3. Five Easily Confused Timing Concepts

### 3.1. Connection Timeout

Limits the time to establish a connection to a downstream, covering steps defined by the client library. It does not necessarily include DNS, TLS, and the entire request identically across all stacks. Read the exact configuration semantics of your HTTP client or proxy.

When a connection cannot open in time, failing fast prevents tying up resources indefinitely.

### 3.2. Read / Response Timeout

Limits waiting for a response or reading data per transport rules. Some proxies implement an **idle timeout between incoming bytes**, not a cap on total response duration. Thus, `read_timeout=3s` does not always guarantee the whole request finishes within 3 seconds.

### 3.3. Request Timeout

A bound applied to a specific call. In some HTTP clients, request timeout spans multiple phases of the call; in other proxies, multiple timers must be combined. Never assume identically named timeouts share identical semantics across tools.

### 3.4. End-to-End Deadline

A **deadline** is an absolute point in time by which the entire journey must finish, e.g., "before 14:30:05.300 UTC." Every downstream hop must know how much useful time remains.

```text
Client deadline: T = 1000 ms

  Edge auth/routing    80 ms
  BFF orchestration    50 ms
  Downstream calls    650 ms
  Response/transport  120 ms
  Reserve             100 ms
                     --------
  Total              1000 ms
```

These numbers only illustrate **budget allocation**. Actual times must be measured under real latency and load in each environment.

### 3.5. Business Timeout / Job Processing Limit

A report-export request may have a 1-second HTTP deadline to **accept the job**, while the job itself runs for minutes. A payment transaction may return `PENDING` after an HTTP timeout and reconcile asynchronously with a partner. Never mechanically tie a business lifecycle's lifespan to a short network socket timeout.

**Distinction:** A connection timeout says "I stopped waiting"; it never proves "the target task stopped" or "the transaction did not commit."

## 4. Time Budget Model: Avoiding Stacked Timeouts Across Layers

Consider this flow:

```text
Client
  | deadline 1200 ms
  v
Gateway
  | calls BFF
  v
BFF
  |---> OrderService
  '---> PaymentService
```

A dangerous configuration:

- Gateway waits 1200 ms on BFF.
- BFF waits 1200 ms on each service.
- OrderService queries the database with a 1200 ms timeout.
- On timeout, every layer adds multiple retries.

A user request may have long expired while downstream branches continue holding threads, connections, and transactions. Useless in-flight work accumulates, inflating tail latency and causing cascading overload.

### 4.1. Decreasing Remaining Deadlines

If a request starts at `T0` with a 1200 ms budget, the final deadline is `T0 + 1200 ms`. Once the gateway spends 90 ms, the BFF must not receive a fresh 1200 ms; it has at most ~1110 ms left, minus a buffer for network transit and response serialization.

Conceptual rule:

```text
remaining = endToEndDeadline - now

childBudget = min(
    remaining - safetyBuffer,
    downstreamPolicyMax
)

if childBudget <= 0:
    failFast("DEADLINE_EXCEEDED")
```

Use a **monotonic clock** to measure elapsed time within a process wherever possible. When propagating absolute deadlines across machines, account for clock skew and standard time formats; alternatively, pass remaining time per protocol conventions. gRPC supports deadline propagation natively; HTTP can use a dedicated internal header, with strict rules on who may set and cap values.

### 4.2. Reserve Budget for the Response

Do not allocate 100% of the deadline to downstreams. The gateway/BFF still needs time for serialization, compression, writing the response, proxying, TLS, and network transit. If a downstream finishes right as the deadline expires, the client still misses a useful response.

### 4.3. Align Timeouts with Real SLOs

A downstream with a 400 ms p99 does not mean a 400 ms timeout drops only 1% of requests: latency distributions shift with load, region, and payload size. Define end-to-end SLOs, traffic profiles, and error budgets, measuring both healthy and degraded behavior to pick thresholds.

Too **short** a timeout triggers false timeouts, retries, and wasted load. Too **long** a timeout piles up waiting requests and slows recovery. No single default fits every endpoint.

## 5. Timeouts Across Layers Must Be Consistent

Example `GET /dashboard` journey:

| Layer | Illustrative Policy | Role |
| --- | --- | --- |
| Client | 1500 ms deadline | User experience |
| Edge | Max ~1300 ms processing | Leaves network transit margin |
| BFF | Remaining deadline from edge | Coordinates branches |
| OrderService | 600 ms cap | Required branch |
| Recommendation | 250 ms cap | Optional branch |
| DB query | Matching statement/query timeout | Stops holding resources after request expires |

These values are not production defaults. They show the need for **one shared budget** and per-dependency caps.

If the gateway times out at 500 ms while the BFF keeps calling backends for 5 seconds, abandoned requests keep consuming capacity. Conversely, if the gateway allows 10 seconds while clients disconnect after 1 second, cancellation propagation is needed to halt unneeded work.

### 5.1. Request Cancellation Does Not Mean Rollback

Even when a client closes the socket and a proxy cancels upstream, the backend may have:

- Not yet received the request.
- Received it without starting work.
- Currently mid-transaction.
- Already committed and started writing the response.
- Enqueued the work onto a job queue.

Therefore, a `TimeoutException` never proves an operation did not run. Especially for payment, order, and refund POSTs, clients need **idempotency keys, queryable status, and reconciliation**.

## 6. Classify Dependencies Before Designing Degradation

An aggregated response is not a flat bag of equally important fields.

| Dependency Class | Example | Appropriate Policy |
| --- | --- | --- |
| Required for correctness | `OrderService` in `GET /orders/{id}` | If unavailable, return a clear error; never fabricate an order |
| Required for sensitive decisions | Payment/Inventory during confirmation or refund | Never approve actions while status is unknown |
| Optional for display | Product recommendations, marketing banners | Hide widget or mark section unavailable |
| Cacheable | Product titles/images with acceptable freshness | Serve bounded stale cache and disclose freshness |
| Deferrable | Emails, analytics, report generation | Return accepted/pending status; process via worker |
| Static fallback eligible | Static content, verified display config | Use fallback copy if policy allows |
| Never degrade to false safety | Access permissions, balances, payment capture | Fail closed or return `UNKNOWN` per contract |

Classification must tie to the **use case**, not merely the service name. Payment may be optional on an order overview page, yet strictly required when releasing funds. A cached order status may suffice for a read screen, yet be unsafe for deciding a cancellation if state changed.

**Degrade only when semantics remain accurate.** Otherwise, returning a clear error or undetermined status is the right behavior.

## 7. Partial Responses: Keep Useful Data Without Lying

A BFF fetches home page data from Profile, Orders, and Recommendations. If Recommendations times out, the response can be:

```json
{
  "profile": {
    "id": "cust-42",
    "displayName": "Customer"
  },
  "recentOrders": [
    { "orderId": "ord-91", "status": "CONFIRMED" }
  ],
  "recommendations": {
    "status": "UNAVAILABLE",
    "items": [],
    "reasonCode": "UPSTREAM_TIMEOUT"
  },
  "partial": true,
  "requestId": "req-18"
}
```

Condition: the endpoint contract **explicitly permits** `recommendations` to be missing. `items: []` must be read alongside `status: UNAVAILABLE`; returning an empty array alone could mislead clients into displaying "No recommendations available" instead of "Unable to load recommendations."

Representation options:

- Each section carries `status` and `data`.
- Top-level `degradedComponents` list.
- `partial: true` flag plus missing component descriptors.
- Headers or internal metadata indicating cache origin and freshness.

Whichever option is chosen needs **consistent schemas and semantics**; never let individual endpoints invent ad-hoc field names.

### 7.1. Choosing an HTTP Status Code for Partial Responses

No single universal HTTP status applies to every "partially aggregated" payload. When an endpoint contract explicitly allows optional sections, **`200 OK` with partial metadata** makes sense because the contract was fulfilled.

Do not default to **`206 Partial Content`** for a missing widget: 206 is tied to HTTP byte-range requests. **`207 Multi-Status`** belongs to WebDAV and is not a standard BFF default either. If a missing branch was required and breaks the contract, return an appropriate error status.

### 7.2. Never Return Partial Success Unconditionally on Critical Transactional Endpoints

If an endpoint means "confirm stock availability and payment capture," missing Payment or Inventory leaves the action **unqualified for confirmation**. Never return `200 { "confirmed": true, "payment": null }` just to satisfy the UI. Transition to `PENDING` or fail with a controlled reason per business design.

## 8. Fallbacks: Selecting by Data Trustworthiness

A fallback is a contingency behavior when the primary path cannot complete within policy.

| Fallback | Example | Preconditions |
| --- | --- | --- |
| Drop optional feature | Hide product recommendations | UI understands section is unavailable |
| Serve cache | Show cached product info | Valid TTL, staleness, and access checks |
| Read replica / projection | Read Orders projection | Published lag; never used for strict invariants |
| Static fallback config | Last verified banners or static copy | Validated data with no security impact |
| Work queue | Accept export request and return job ID | Durably persisted job with status polling |
| Region failover | Route to prepared standby region | Verified data, permissions, quotas, and failover |
| Structured error | 503/504 or valid domain error | No semantically valid substitute exists |

A `stale-if-error` cache fits public catalog descriptions well. It is unacceptable for final checkout prices, reservable inventory counts, or authorization permissions.

### 8.1. Stale Data Does Not Equal Wrong Data in Every Context

A transaction history view might accept a few seconds of projection lag if clearly labeled; a funds-transfer API does not. You can expose:

```json
{
  "accountSummary": {
    "data": {"displayBalance": "1200000", "currency": "VND"},
    "source": "CACHE",
    "asOf": "2026-11-11T08:58:00Z",
    "stale": true
  }
}
```

**This is a display-only example**, not advice to approve transfers from stale balances. Always isolate cache keys by tenant/user, enforce authorization, and prevent cross-user data leaks.

### 8.2. Fallbacks Must Never Fabricate Data

A dangerous bug:

```java
try {
    return paymentClient.getStatus(paymentId);
} catch (TimeoutException ex) {
    return PaymentStatus.PAID; // WRONG: Outcome is unknown.
}
```

Without proof Payment captured funds, a sound fallback is `UNKNOWN`, an explicit error code, or polling the authoritative source. Keeping the UI "green" never outweighs transactional correctness.

## 9. Which HTTP Error Should a Gateway Return?

In practice, examine the failure point, contract, gateway type, and proxying mode. Common guidelines:

| Situation | Typical Status to Consider | Notes |
| --- | --- | --- |
| Client exceeds policy rate limit | **429 Too Many Requests** | May include `Retry-After` when useful |
| Gateway cannot serve due to overload or dependency outage | **503 Service Unavailable** | Temporary condition; immediate recovery not guaranteed |
| Gateway exceeds deadline waiting for upstream | **504 Gateway Timeout** | Gateway/proxy intermediary did not receive response in time |
| Gateway receives invalid response or comm error from upstream | **502 Bad Gateway** | Context-dependent; not for business rejections |
| Client unauthenticated | **401 Unauthorized** per HTTP semantics | Never fall back past auth |
| Client authenticated but unauthorized | **403 Forbidden** | Never flip to 200 or serve someone else's cache |
| Client requests missing resource | **404 Not Found** | Subject to information-disclosure policy |
| Conflicting business state | **409 Conflict** where appropriate | Do not treat every 409 as a retryable network glitch |
| Work accepted for async processing | **202 Accepted** | Does not mean completed |

Status codes do not replace **application-level error codes**, such as `UPSTREAM_TIMEOUT`, `DEPENDENCY_UNAVAILABLE`, `REQUEST_DEADLINE_EXCEEDED`, or `PAYMENT_RESULT_UNKNOWN`.

Some gateways/logs record **`499`** when a client closes the connection early, but 499 is not a standard HTTP status for servers to emit as a public contract. Separate internal observability codes from actual client-facing responses.

### 9.1. Standardized Error Sample

```json
{
  "type": "https://api.example.test/problems/upstream-timeout",
  "title": "Service temporarily unresponsive",
  "status": 504,
  "detail": "Unable to complete the request within the allowed time.",
  "code": "UPSTREAM_TIMEOUT",
  "requestId": "req-1828",
  "retryable": true
}
```

This follows **Problem Details for HTTP APIs**; extensions like `code`, `requestId`, and `retryable` must be defined in the contract. `retryable: true` does not authorize infinite retries or replaying non-idempotent side effects—ideally only expose `retryable` for safely designed operations.

For payment endpoints, an **`UNKNOWN`** outcome should guide clients to poll status by ID/idempotency key rather than prompting "try paying again."

## 10. Circuit Breakers: Fail Fast When Downstreams Are Unhealthy

A **circuit breaker** monitors downstream calls and throttles new calls when error rates or slow-call ratios cross policy thresholds.

```text
                errors / slow calls exceed threshold
    CLOSED --------------------------------> OPEN
      ^                                       |
      |                                       | wait interval elapses
      |                                       v
      '------------- HALF_OPEN <------------'
               test limited probe calls
```

- **CLOSED:** permits normal traffic while tracking failures/latency.
- **OPEN:** fails fast on new calls, relieving load on an unhealthy dependency.
- **HALF_OPEN:** admits a small probe set; closes on recovery, re-opens on failure per policy.

A circuit breaker is **not** a per-request timer. A call can hang even while the breaker is `CLOSED` if transport timeouts are absent. Conversely, an `OPEN` breaker needs a contract-compliant fallback or error response.

### 10.1. Scope Breakers by Dependency and Operation Type

If a gateway fronts Catalog, Payment, and Recommendation, never share one breaker such that Recommendation errors block Payment. Isolate breakers per downstream, and even per critical operation when warranted.

Do not count all 4xx responses as dependency failures: a client-caused 400 does not mean the service is unhealthy. Separate transient/recoverable faults from client business errors and misconfigurations.

### 10.2. Avoid Thundering Probes Across Multiple Instances

If dozens of gateway instances enter `HALF_OPEN` simultaneously, probe traffic can re-overload the upstream. Probe caps, jitter, and rate limits dampen restart synchronization. Monitor how many circuits are `OPEN`/`HALF_OPEN`, not only request success rates.

## 11. Bulkheads: Keep One Branch from Consuming All Resources

A **bulkhead** isolates resource pools across call groups. Suppose a BFF shares a 20-worker executor. If 20 slow Recommendation requests occupy every worker, even a healthy `OrderService` cannot be called. Per-dependency bulkheads cap in-flight concurrency.

```text
BFF / Gateway
  |
  +--> Orders:          max 30 in-flight
  +--> Payment:         max 12 in-flight
  '--> Recommendations: max 10 in-flight
```

Numbers are illustrative, not defaults. Isolation mechanisms include semaphores, bounded executors, connection pools, or bounded queues depending on the stack. **Rate limits** (requests per interval) differ from **concurrency limits** (active in-flight calls)—pick the right tool for the bottleneck.

### 11.1. Reject Clearly Under Overload Instead of Queuing Indefinitely

With unbounded internal queues, a gateway keeps accepting requests faster than it drains them, inflating memory, queue wait times, and timeouts. Near capacity, enforce admission control, bounded queues, and explicit rejections/metrics instead of accepting everything only to time out.

### 11.2. Compute Limits Cluster-Wide

A 20-permit semaphore **per replica** does not equal 20 permits system-wide. Across 8 gateway replicas, total concurrency hitting a downstream can be much higher. Coordinate upstream quotas, autoscaling, connection pools, and replica counts.

## 12. Retries: Useful Only with Budgets and Clear Justification

Retries smooth transient hiccups: reset connections, a pod draining from a load balancer, or brief 503s. Yet retries also **amplify traffic**.

Suppose three layers—gateway → BFF → service client—each try up to three times (1 initial + 2 retries). In the worst case, one initial request can multiply into (3 × 3 × 3 = 27) attempts hitting the final downstream if every tier nests retries. This can push an overloaded dependency deeper into failure.

### 12.1. Controlled Retry Rules

1. Designate **one primary retry owner** for an operation to avoid nested retries.
2. Retry only failures classified as transient and recoverable.
3. Cap attempt counts and use exponential backoff with jitter.
4. Respect end-to-end deadlines; never retry once time budget is gone.
5. Enforce a **retry budget** bounding the ratio of retry traffic.
6. Verify idempotency before retrying operations with side effects.
7. Track attempt counts, reasons, and outcomes—not only eventual success rates.

### 12.2. Never Retry Sensitive Operations Blindly

```text
Client --> Gateway --> PaymentService
                    |
                    | processed, committed
                    |
           response lost / timeout
                    |
                    v
                Client sees error
```

If the gateway retries a payment POST with a fresh transaction ID, customers can be double-charged. A safer design passes a **stable idempotency key**, has `PaymentService` persist outcomes by key, and offers a status lookup API when responses are lost.

Even for HTTP methods conventionally labeled idempotent, verify that actual implementations and proxies preserve idempotency. Retrying does not make an unsafe operation idempotent.

### 12.3. Hedged Requests Are Not a Default

Issuing duplicate concurrent calls to multiple replicas and taking the first response (hedging) can cut tail latency on safe reads. However, it raises load, risks duplicate side effects, and worsens saturation during overloads. Never enable hedging globally at a gateway without measurements, replica caps, and strict operation filtering.

## 13. Edge Fallbacks vs. Domain Fallbacks

An API Gateway knows an endpoint is unreachable, but only the domain owner can decide:

- Should checkout proceed when inventory status is "unknown"?
- Can a user leave checkout while Payment is `PENDING`?
- Can an expired promotion use stale cache?
- When authentication fails because the identity provider is down, may existing sessions continue, and within what bounds?

### 13.1. Fail-Open vs. Fail-Closed

- **Fail-open:** when a control fails, permit the action to proceed. Acceptable only when explicitly assessed and approved for non-sensitive components.
- **Fail-closed:** when security or authorization checks cannot be verified, deny access rather than guessing.

Never automatically "fail-open for high availability" on authentication, authorization, fraud checks, or fund transfers. Those paths must prioritize protecting assets and data under risk policies set by domain and security owners.

For instance, a failing ad banner can be skipped. A failing permission check for viewing another customer's profile must never fall back to an unchecked cache.

## 14. API Composition: Parallelize, Yet Bound Branch Count

A BFF can fire independent calls concurrently to save time, while enforcing deadlines and concurrency limits:

```text
                       +--> Profile (required, 300 ms)
Client --> Gateway ---> +--> Orders  (required, 500 ms) ---> Combine
                       +--> Promo   (optional, 150 ms)
                       '--> Recs    (optional, 220 ms)
```

Sequential calls of 150 ms + 280 ms + 100 ms + 210 ms total ~740 ms before overhead. If independent and run in parallel, ideal latency tracks the slowest branch (~280 ms) plus overhead. However, concurrent outbound in-flight volume increases, requiring per-request and per-dependency bounds.

### 14.1. Avoid `allOf` Treating Every Branch as Equally Critical

If an optional branch times out, do not abort the entire response when required branches succeeded. Conversely, never downgrade a failed required call to optional just to return 200.

A structured plan:

1. Identify required branches from the contract upfront.
2. Assign deadlines and per-branch budgets.
3. Dispatch in parallel within concurrency caps.
4. On optional failure, record the reason and assemble a partial response.
5. On required failure, fail fast or surface an undetermined business state.
6. Cancel or halt wasted downstream work once the deadline expires, as supported by client/transport.
7. Emit telemetry per branch and partial-response flag.

### 14.2. If Fan-Out Is Excessive, Revisit the Design

Do not just add threads. Instead:

- Replace N+1 calls with bulk APIs.
- Use read projections / CQRS for composite screens.
- Cache display data under defined freshness policies.
- Reduce fields fetched by default.
- Split non-critical widgets to lazy-load on the client.
- Move non-immediate post-processing to queues/jobs.

The aim is to **shrink required dependencies on the critical path**, not paper over chatty architectures with timeouts.

## 15. Using HTTP 202 and Job Status for Clean Degradation

Tasks like generating reports or exporting analytics outlast how long users want to hold open an HTTP socket. Instead of setting a 5-minute gateway timeout:

```http
POST /report-exports
Content-Type: application/json

{"period":"2026-10"}
```

Response:

```http
HTTP/1.1 202 Accepted
Location: /report-exports/job-91
Content-Type: application/json

{"jobId":"job-91","status":"PENDING"}
```

The client can poll:

```http
GET /report-exports/job-91
```

and receive `PENDING`, `RUNNING`, `COMPLETED`, or `FAILED` per contract. Once complete, output is fetched via an authorized, expiring download link.

**202 only guarantees the request was accepted per contract**, not that the job will definitely succeed. Systems need durable job storage, status queries, idempotency on resubmission, job quotas, retries, and error tracking.

This shifts **long business processing** off **short HTTP timeouts**, rather than hiding required failures.

## 16. Gateway Configuration Examples: Not All Timeouts Are Alike

Many gateways expose similarly named settings:

```text
connect timeout
read/response timeout
send/write timeout
idle timeout
request processing timeout
upstream timeout
retry attempts / retry budget
max pending requests / connections
circuit breaker / outlier detection
```

Exact names and behaviors vary across NGINX, Envoy, Spring Cloud Gateway, ingress controllers, API management platforms, and specific versions. Never copy numbers blindly between platforms without verifying semantics.

Conceptual NGINX reverse proxy example:

```nginx
location /api/catalog/ {
    proxy_pass http://catalog_upstream;

    proxy_connect_timeout 1s;
    proxy_read_timeout    3s;
    proxy_send_timeout    3s;
}
```

Values are illustrative. **`proxy_read_timeout` typically bounds idle gaps between consecutive reads from the upstream**, not the total response deadline; `proxy_send_timeout` similarly governs gaps between writes. Enforcing an **end-to-end journey deadline** requires appropriate total request timeouts, client behavior, and deadline propagation to backends.

Also verify:

- What response does the gateway return when no upstream exists or upstreams stall?
- Are retries enabled by default, and do they retry POSTs?
- Does the proxy buffer requests/responses automatically?
- If the upstream fails after response headers have started streaming to the client, can the HTTP status still change?
- Are streaming, WebSocket, SSE, or gRPC routes given distinct timeout semantics?
- Do config changes apply uniformly across all routes, tenants, and zones?

Not all requests should share a uniform timeout. Fast lookup APIs, file downloads, large uploads, long-lived streams, and async commands have **distinct timing contracts**.

## 17. Java/BFF Example: Propagating Deadlines and Contracted Fallbacks

The following pseudocode highlights **decision flow**, independent of any specific framework:

```java
Summary getHomeSummary(Request req) {
    Deadline deadline = Deadline.afterMillis(1200);

    Future<Profile> profile = boundedCall(
        () -> profileClient.getProfile(
            req.userId(), deadline.childMaxMillis(450)));

    Future<List<Order>> orders = boundedCall(
        () -> orderClient.recentOrders(
            req.userId(), deadline.childMaxMillis(650)));

    Future<List<Product>> recs = boundedCall(
        () -> recommendationClient.forUser(
            req.userId(), deadline.childMaxMillis(250)));

    // Profile/Orders are required per contract.
    Profile p = awaitRequired(profile, deadline);
    List<Order> o = awaitRequired(orders, deadline);

    // Recommendations are allowed to degrade.
    Optional<List<Product>> r = awaitOptional(recs, deadline);

    return Summary.builder()
        .profile(p)
        .recentOrders(o)
        .recommendations(r.orElse(List.of()))
        .recommendationsStatus(
            r.isPresent() ? "AVAILABLE" : "UNAVAILABLE")
        .partial(r.isEmpty())
        .build();
}
```

Here `Deadline`, `boundedCall`, `awaitRequired`, and `awaitOptional` are **hypothetical abstractions**; this snippet is not meant to compile verbatim. In real implementations:

- `boundedCall` must bound in-flight calls and queues without spawning unbounded threads.
- `childMaxMillis` must never grant more budget than remains.
- HTTP clients must configure matching transport connect/request/response timeouts.
- Cancelling a `Future` does not automatically stop the network call or roll back a transaction.
- `awaitOptional` must distinguish timeouts, 403 unauthorized, and schema errors rather than collapsing every failure into an empty list.
- Never let optional branches keep waiting past the deadline simply because required branches finished early.
- Response contracts must surface partial state so clients do not misinterpret missing data.

### 17.1. Java `CompletableFuture` Does Not Enforce End-to-End Deadlines Alone

`CompletableFuture.orTimeout(...)` completes the future exceptionally on timeout, yet does not stop an underlying blocking HTTP request. Blocking clients inside executors can stay pinned on threads. Configure transport-level client timeouts and cancellation/connection-close hooks where supported.

### 17.2. Reactive and Virtual Threads Still Need Bounds

Reactive/non-blocking I/O or Java virtual threads cut thread-holding overhead under heavy I/O, yet **do not expand upstream capacity infinitely**. You still need concurrency limits, bounded queues/backpressure, deadlines, rate limits, and load shedding under downstream saturation.

## 18. Failure Modes: Waiting Too Long, Retry Storms, and Cascading Failures

A small slowdown can amplify:

```text
Payment slows down
    |
    v
Gateway waits longer
    |
    v
In-flight requests climb
    |
    v
Thread/connection pools saturate
    |
    v
Other routes slow down too
    |
    v
Clients time out and retry
    |
    v
Extra load hits Payment and Gateway
```

This is a classic **cascading failure**. How to break the loop:

1. Enforce finite timeouts and deadlines.
2. Bound in-flight requests and queues.
3. Isolate critical dependencies/routes with bulkheads.
4. Use circuit breakers with accurate error classification.
5. Keep retries finite, budgeted, and never stacked across tiers.
6. Use partial responses/fallbacks only when contracts permit.
7. Shed load at the edge via admission control and rate limits.
8. Monitor tail latency and saturation, not only average latency.
9. Offload slow work out of synchronous request paths when needed.
10. Protect transactional operations with idempotency and status polling.

**Recovery usually starts by stopping useless new work**, rather than retrying harder to force every request to succeed.

## 19. Sizing Example: Fan-Out and Resource Cost

Suppose a gateway serves 400 requests/second to a composite endpoint, each making 4 downstream calls:

```text
Outbound calls/second = 400 × 4 = 1,600
```

If downstreams average 0.15 seconds, steady-state average outbound concurrency (via Little's Law intuition) is roughly:

```text
1,600 × 0.15 = 240 in-flight calls
```

If downstreams degrade to 0.8 seconds while the arrival rate holds steady:

```text
1,600 × 0.8 = 1,280 in-flight calls
```

These numbers are **average estimates under illustrative assumptions**, not exact connection or executor sizes. Fan-out skews across services, HTTP/2 multiplexes streams, and multiple queues interact. Size real pools using p95/p99, replica counts, quotas, and load tests.

Still, this demonstrates the causal link between timeouts and concurrency: longer waits multiply active work in flight, while retries add fresh arrivals. Even a "read-only aggregator" BFF can act as a system-wide load amplifier.

## 20. Streaming, Downloads, and Long-Lived Connections: Never Share One Timeout

Not every response completes in 1–2 seconds:

- **File downloads:** transfer data over minutes; separate idle timeout from total timeout and support range/resume where suitable.
- **Server-Sent Events:** hold connections open for one-way pushes; require heartbeats/reconnects and connection caps.
- **WebSockets:** maintain dedicated keepalive/idle checks; handle disconnects and backpressure cleanly.
- **gRPC streaming:** uses deadlines, flow control, stream lifetimes, and cancellation; never apply unary RPC settings blindly.
- **Long polling:** intentionally parks each request for a window; the gateway must allow that wait while capping concurrent open connections.
- **Large uploads:** require size limits, idle timeouts, streaming pass-through, and safe temporary storage.

**Never raise timeouts gateway-wide just to save one streaming route.** Configure policies per route/operation and cap resources by traffic class.

## 21. Security During Graceful Degradation

Degrading functionality never means dropping mandatory security controls:

1. Never skip authentication just because the Identity Provider is slow, unless an explicitly evaluated and bounded policy authorizes it for specific request classes.
2. Never serve another user's cached response due to missing tenant/subject keys.
3. Never fall back to unencrypted backends or skip certificate validation on TLS errors.
4. Never approve transactions when fraud detection or quota checks fail to return a required verdict.
5. Never expose raw downstream errors containing tokens, connection strings, or PII.
6. Never allow external deadline/correlation headers to trigger overload or bypass internal resource caps.
7. Never log full sensitive payloads just to debug timeouts.
8. Protect retry triggers, circuit-breaker resets, and admin endpoints with strict access controls.

A gateway may **hide non-sensitive features** when dependencies fail, but must never "degrade security policies" into default access.

## 22. Observability and Metrics to Verify Policy Effectiveness

Do not watch gateway 5xx alone. Fallbacks can raise HTTP 200 rates while more data goes missing; looking solely at HTTP success rates blinds operators to degraded user experiences.

| Metric Group | Examples |
| --- | --- |
| End-to-end | Request rate, p50/p95/p99 latency, timeout rate, error rate by route |
| Downstream | Per-service latency, success/error rates, connect/read timeouts |
| Degradation | Partial-response rate, fallback rate, stale-cache rate, `component_unavailable` counts |
| Retry | Attempts/request, retry rate, retry success, retries exhausted, amplification factor |
| Circuit breaker | `OPEN`/`HALF_OPEN` transitions, breaker rejections |
| Bulkhead | In-flight count, permit utilization, queue wait, queue depth, rejections |
| Pool and network | Active connections, pool wait time, connection resets, TLS handshake errors |
| Client | Client cancellations, deadlines exceeded, allowed mobile/network context |
| Business | Delayed orders, `UNKNOWN` payment outcomes, duplicate operations, data drift |
| Saturation | CPU, memory, executor queues, downstream connection limits, quota usage |

### 22.1. Tracing a Request Across Multiple Services

A distributed trace should reveal:

```text
GET /home                       total 540 ms
  ├─ Gateway auth               35 ms
  ├─ BFF compose                470 ms
  │    ├─ ProfileService        110 ms  OK
  │    ├─ OrderService          420 ms  OK
  │    └─ Recommendation        250 ms  TIMEOUT -> fallback
  └─ Response write             35 ms
```

Numbers are illustrative. Traces reveal the critical path and which fallbacks fired. Record request/correlation IDs, remaining deadlines, routes, retry attempts, and outcomes, while controlling attribute sensitivity and cardinality.

### 22.2. SLOs Must Measure Partial Quality

Reporting "99.95% HTTP 200s" can still mean a broken product if 40% of home pages lack orders. Separate:

- **Full-success:** all required and optional data met experience goals.
- **Useful partial:** core data intact; optional parts degraded.
- **Hard failure:** contract could not be fulfilled.
- **Incorrect success:** HTTP 200 carrying wrong business data.

Status codes cannot substitute for correctness tracking. For valid partial modes, define dedicated SLOs on widget availability and recovery time.

## 23. Testing Timeouts and Controlled Graceful Degradation

Run tests in bounded environments without risking unplanned production impact.

### 23.1. Essential Test Scenarios

1. **Downstream slower than budget:** gateway/BFF aborts cleanly at deadline without leaking resources.
2. **Unreachable downstream:** emits proper error or fallback without triggering a retry storm.
3. **Optional dependency fails:** required sections remain intact; response declares partial state.
4. **Required dependency fails:** never invents fake data to return success.
5. **Failure after backend commit:** client gets undetermined state plus status polling/idempotency.
6. **Circuit breaker `OPEN`:** requests fail fast without spilling into healthy services.
7. **Full pool/queue:** rejects per policy instead of queuing unboundedly.
8. **Multi-layer retries:** total downstream attempts stay within configured limits.
9. **Stale cache:** carries freshness metadata without violating access controls or business freshness.
10. **Client cancels request:** verifies backends halt work where possible without corrupting state.
11. **Backend rolling updates:** brief connection resets do not cause sustained error spikes; only safe ops retry.
12. **SSE/WebSocket/downloads:** long-lived routes honor dedicated timeouts without starving standard HTTP routes.

### 23.2. Failure Injection and Latency Injection

Inject delays, 503s, connection resets, DNS failures, or cut off a downstream to observe behavior. For chaos experiments, define blast radius, safety limits, and abort criteria so tests do not trigger real outages.

Compare before and after: p99 latency, fallback rates, breaker states, retry counts, resource saturation, and business outcomes. A change that improves mean latency while worsening p99, error rates, or undetermined transactions may not be worth shipping.

## 24. Case Study: Keeping the Home Page Up When `RecommendationService` Goes Down

### 24.1. Requirements

A commerce app displays:

- Customer profile (required).
- Recent orders (required).
- Product recommendations (optional).
- Promotional banners (optional).

Target UX renders primary content within ~1 second normally. The system must never leak another customer's data or misreport order statuses.

### 24.2. Data Path Design

```text
Mobile
  |
  | GET /home
  v
Gateway: auth + route + deadline
  |
  v
HomeBFF (bounded concurrency)
  |
  +--> ProfileService --------- required
  +--> OrderService ----------- required
  +--> RecommendationService -- optional, short deadline
  '--> PromotionService ------- optional, cacheable if permitted
```

### 24.3. When `RecommendationService` Times Out

The BFF neither blocks indefinitely nor retries aggressively. It returns `recommendations.status=UNAVAILABLE`, letting the client hide the widget while preserving core data. Metrics increment `partial_response_count` and `recommendation_timeout_count`; traces mark the degraded branch.

### 24.4. When `OrderService` Times Out

Because orders are required, the BFF must not return 200 with an empty list pretending the customer has zero orders. Either return a structured error so the client shows "Unable to load orders," or—only if the contract explicitly splits profile from orders—return a declared partial view.

The right choice follows the explicit contract, never "graceful degradation means ignoring every failure."

### 24.5. When `ProfileService` Returns 403

Gateway/BFF must not fall back to an unauthorized cache. Authorization denials must enforce security policy. Circuit breakers and retries must never turn a 403 into a 200.

### 24.6. When the Gateway Loses Connectivity to All Downstreams

This is a hard failure or network outage. Return appropriate error codes and a request ID for investigation. Validly cached public content can still be served per policy, but never disguise personalized endpoints as freshly authenticated user data.

## 25. Case Study: Payment Timeout After Processing

### 25.1. Sequence of Events

```text
Client             Gateway          Payment
  | POST /pay         |                |
  |------------------>|---------------->
  |                   |          process/commit
  |                   |                |
  |                   |<--- response ---X  (packet lost)
  |<--- timeout ------|
  |
  | User sees no result yet
```

If the client or gateway treats the timeout as a confirmed failure and fires a fresh POST with a new ID, duplicate charges can occur.

### 25.2. More Reliable Design

- Client generates a stable `Idempotency-Key` for **one transaction intent**.
- Gateway forwards that key to Payment without minting a new key per attempt.
- Payment stores the outcome against the key atomically with business logic.
- On timeout, client queries `GET /payments/by-idempotency-key/...` or an equivalent secured status resource.
- If the outcome cannot be confirmed immediately, status stays `PENDING` or `UNKNOWN` per contract—never auto-set to `FAILED`.
- Retries run only within policy and Payment's deduplication guarantees, backed by payment-partner reconciliation when needed.

This shows that **a timeout represents communication uncertainty**, not simply latency. Fallbacks must uphold the invariant "never charge twice."

## 26. Pre-Production Configuration Checklist

### 26.1. Boundaries and Contracts

- Which endpoints are queries, commands, uploads, downloads, streams, or job initiations?
- Which downstreams are required, optional, cacheable, or deferrable?
- Do partial responses have clear schemas/semantics understood by clients?
- Are timeouts surfaced as `UNKNOWN` when business outcomes remain uncertain?
- Are idempotency keys enforced for side-effecting operations when clients/proxies retry?

### 26.2. Time and Resources

- Are end-to-end deadlines and budget propagation configured across tiers?
- Are the exact meanings of connect/read/write/request/idle timeouts verified for your stack?
- Is margin reserved for serialization and writing responses?
- Are concurrency, queues, connection pools, body sizes, and rate limits capped per route?
- Are stacked multi-layer retries prevented, and do retries respect deadlines?
- When clients cancel requests, is cancellation propagated to curb wasted work where feasible?

### 26.3. Fallbacks and Security

- Is every fallback approved by its domain owner and matched to freshness requirements?
- Do cache keys include tenant/user/authorization context where needed?
- Are fake `PAID`, `AVAILABLE`, or `AUTHORIZED` states prevented on network failures?
- Does the system fail closed when authorization cannot be verified?
- Do client-facing errors exclude sensitive internals and carry a request ID?

### 26.4. Observability and Operations

- Do metrics distinguish full success, partial success, and hard failures?
- Can timeouts be pinpointed across gateway, BFF, HTTP client, DB, and downstream?
- Are retry amplification, breaker state, queue waits, and rejections monitored?
- Do traces cover parallel branches and dependency names?
- Have load tests and failure injection exercised optional and required failures?
- Is there a rollback plan if timeout tuning raises real error rates?

## 27. Hands-On Exercise

An API Gateway exposes `GET /account-overview` combining:

| Source | Single Measured Latency | Criticality |
| --- | ---: | --- |
| Identity | 100 ms | Required authN/authZ |
| Profile | 130 ms | Required |
| Balance | 240 ms | Required to display authoritative balance |
| Offers | 700 ms | Optional |
| RecentActivity | 280 ms | Optional if contract permits |

The client sets a 900 ms deadline. The gateway incurs 70 ms auth/routing overhead and 100 ms expected serialization/transport time.

Analyze:

1. Theoretically, how much time budget remains for downstream branches before subtracting extra safety buffers?
2. If all branches ran sequentially, which limits would easily be exceeded?
3. If run in parallel, why could the 700 ms Offers branch still push the total response past budget?
4. Should empty offers be returned if Offers times out? What contract metadata prevents misinterpretation?
5. If Balance times out, should a 10-minute-old cached balance be used to authorize a funds transfer?
6. If Identity stops responding, why would failing open be dangerous?
7. If 1,000 clients retry simultaneously after a 504, which mechanisms stop a retry storm?
8. If a backend commits a POST yet the response is lost, why does a timeout not prove failure?
9. Which metrics separate gateway overload, pool queuing, and slow downstreams?
10. Propose a test verifying `RecentActivity` completely down while `Profile`/`Balance` stay healthy.

**Hint:** Simple subtraction leaves 900 − 70 − 100 = 730 ms before extra buffers. That is a **total budget ceiling**, not time to grant in full to every branch. Offers needs a tighter cap since it is non-core; Identity and Balance demand safe handling without "fake successes."

## 28. Misconceptions to Avoid

1. **"A timeout means the request definitely didn't run."** False; side effects may already have committed.
2. **"Setting read timeout caps total request time."** Not always; many transports use idle timeouts between reads.
3. **"More retries always boost reliability."** Can trigger amplification and cascading failures.
4. **"200 OK means complete data."** Only if the contract promises it; partial responses must be explicit.
5. **"Any error can fall back to cache."** False for permissions, payments, or strongly consistent data.
6. **"Circuit breakers replace timeouts."** False; breakers and timeouts guard different failure dimensions.
7. **"One gateway semaphore caps cluster-wide load."** False across multiple replicas.
8. **"The gateway must resolve all business errors."** No; domain owners define semantics and invariants.
9. **"Reactive/virtual threads eliminate the need for request caps."** False; downstreams still have finite capacity.
10. **"A global 30-second timeout works for every route."** Streams, jobs, queries, and transactions have different needs.
11. **"Cutting 5xx by returning defaults improves SLOs."** It merely hides failures and serves wrong data.
12. **"When a client cancels, all downstreams stop automatically."** Requires explicit cancellation support and propagation.

## 29. Conclusion

**Timeouts** cap waiting; **deadlines** tie time budgets across tiers; **bulkheads, admission control, and circuit breakers** contain blast radius; **controlled retries** help only when operations are safe and budget remains; **graceful degradation** preserves useful UX when non-critical parts fail.

At the edge, good design is more than picking `timeout=3000`. It is an explicit contract across clients, gateways/BFFs, and services defining what is required, what may degrade, when caches are valid, what may be retried, which actions require `UNKNOWN`, and what telemetry proves correct behavior.

The ultimate goal is **accurate responses within useful time and bounded fault tolerance**—not maximizing `200` counts or sweeping downstream failures under the rug.
