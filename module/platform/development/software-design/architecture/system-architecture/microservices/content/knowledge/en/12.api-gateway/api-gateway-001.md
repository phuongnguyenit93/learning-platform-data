# API Gateway and Its Role at the System Boundary

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Group:** API Gateway  
> **Focus:** Designing, operating, and protecting the entry point of a distributed system when multiple client applications call multiple backend services.

## 1. Learning Objectives

After studying this lesson, the reader can:

- Explain what an **API Gateway** is, why a controlled boundary is needed, and what problems it solves in a Microservices architecture.
- Distinguish an API Gateway from a **reverse proxy**, **load balancer**, **ingress controller**, **WAF**, **BFF**, **service mesh**, and **identity provider**; understand how these components can coexist.
- Design responsibilities placed at the gateway: routing, boundary authentication, TLS, traffic policies, error formatting, observability, and controlled contract transformation.
- Properly separate **cross-cutting policies at the gateway** from **business rules/permissions at services**; avoid turning the gateway into a new monolith.
- Analyze timeouts, retries, rate limits, circuit breakers, backpressure, and cases where downstream services fail.
- Design a gateway running multiple replicas with health checks, safe routing, header protection, logs/traces, canary deployments, and rollback plans.
- Read Spring Cloud Gateway examples, and practice testing security, compatibility, and fault tolerance in an e-commerce system.

## 2. Problem: Clients Should Not Need to Know the Entire Internal Topology

A commerce platform has multiple capabilities: Catalog, Cart, Order, Payment, Inventory, Customer, and Notification. If web/mobile clients call each service directly:

~~~text
Mobile App
  |----> catalog-service.internal:8080
  |----> cart-service.internal:8080
  |----> order-service.internal:8080
  |----> payment-service.internal:8080
  +----> customer-service.internal:8080
~~~

Clients might have to know hosts/ports, each service's authentication method, different retry mechanisms, inconsistent error structures, and internal network changes. Every time a service is split or merged, there is a risk of breaking clients. Exposing internal services directly to the Internet also expands the attack surface.

A common structure is:

~~~text
                             Internet / Client
                                     |
                                 DNS / CDN
                                     |
                                WAF / DDoS
                                     |
                               Public Load Balancer
                                     |
                         +-----------+-----------+
                         |      API Gateway      |
                         |   (multiple replicas) |
                         +-----+------+-----+----+
                               |      |     |
                        +------+      |     +---------+
                        |             |               |
                   Catalog API     Order API       Payment API
                        |             |               |
                   Catalog DB      Order DB       Payment DB
~~~

The gateway provides a **logical entry point** with a manageable system of contracts and policies. External components such as a CDN, WAF, or public load balancer may be separate products or partially combined depending on the platform.

**Key point:** A gateway is not the component that owns all business logic; it is a component at the trust boundary that helps clients access published capabilities and enforces cross-cutting mechanisms consistently.

### 2.1. Does an API Gateway Solve Everything?

No. A gateway does not automatically fix bugs in the Order Service, does not guarantee Payment idempotency, and does not replace database ownership or saga workflows. Nor does it eliminate all security concerns: each service must check resource permissions and protect internal interactions according to the trust model.

An API Gateway is evaluated by its **value at the boundary**, not by how many business rules are moved into it.

## 3. What Does "System Boundary" Mean?

A boundary is where a request transitions from one zone with a given level of trust, control, and policy to the next zone.

- **Client → public edge:** Internet, mobile, browser, partners. Do not trust self-declared data from clients.
- **Public edge → gateway:** may apply network filtering, TLS, attack mitigation, and controlled forwarding.
- **Gateway → internal service:** requires explicit identity/authorization; do not automatically trust every header.
- **Service → service:** internal communication still needs appropriate authentication/authorization; mTLS and service identity can be used.
- **Service → database/third party:** each party has its own ownership and credential management.

Minimalist diagram:

~~~text
[Untrusted Client]
       |
       | HTTPS
       v
+---------------------+
| Edge Trust Boundary |
| API Gateway         |
+----------+----------+
           |
           | Authenticated, controlled call
           v
[Service Trust Boundary]
           |
           v
      Domain Owner
~~~

The word **internal** does not mean **trusted by default**. If an internal service has a dangerous endpoint, only checking a Bearer token at the gateway while skipping permission checks inside the service can allow that endpoint to be abused via internal paths, debug routes, or a compromised service.

### 3.1. A Gateway Is a *Logical* Entry Point, Not a Single Process

There can be multiple gateway replicas behind a load balancer, across multiple geographic regions, or multiple gateways dedicated to different client groups. What matters is the ability to enforce a consistent, observable set of policies with a safe update path.

## 4. Distinguishing API Gateway from Easily Confused Components

| Component | Primary Function | Relationship to API Gateway |
| --- | --- | --- |
| **Reverse proxy** | Receives requests and forwards them to upstreams; may modify headers/URL/TLS | A gateway typically acts as a reverse proxy while adding API policies |
| **Load balancer** | Distributes traffic across multiple backends/replicas | May sit in front of the gateway or inside the gateway's proxy layer |
| **Ingress controller** | Implements traffic routing rules into a Kubernetes cluster | May provide some or many gateway features, not always equivalent |
| **WAF** | Detects/blocks web attack patterns based on rules | Usually sits outside or integrates with the gateway; does not replace business authorization |
| **API Gateway** | Manages API entry points: routing, auth policy, traffic, observability, edge contract | Layer serving clients and API consumers |
| **BFF** (Backend for Frontend) | Adapter/composition optimized for the needs of one frontend type | May sit behind the gateway or act as a dedicated gateway for a client group |
| **Service mesh** | Manages service-to-service communication, identity, policy, and telemetry internally | Usually focuses on east–west; a gateway usually focuses on north–south |
| **Identity provider** | Handles login, issues credentials/tokens, manages identity | The gateway verifies credentials or delegates verification to this service |
| **API management** | Portal, catalog, subscription, lifecycle, analytics, developer onboarding | May accompany a gateway, but its governance scope is broader than a proxy runtime |

There is no rule saying "you must use every single component." A small system can use a reverse proxy with the needed policies; a large system can use multiple layers with clear ownership.

### 4.1. North–South and East–West

- **North–south traffic:** requests entering/leaving the system, e.g., mobile → gateway → Order.
- **East–west traffic:** communication between internal services, e.g., Order → Inventory.

An API Gateway is typically used for north–south traffic. You should not force all Order → Inventory calls to loop back through the public gateway just because the architecture has a gateway. Internal communication can use service discovery, an internal mesh, gRPC, or messaging depending on the contract.

### 4.2. A Gateway Is Different from "One Service Calling Everything"

A gateway should perform protocol/policy-level tasks or intentional contract transformations. If it becomes the place executing all inventory reservation rules, price calculation, payment decisions, and order commits, the gateway has turned into a business orchestration monolith.

Decision points must be clear:

- **Gateway:** should the request enter the boundary, and where should it be routed?
- **Order:** is the order request valid, and how do order states transition?
- **Inventory:** can stock be reserved, and does it violate inventory invariants?
- **Payment:** has the transaction been captured, and can it be refunded?
- **Identity/Auth:** are the credentials and identity trustworthy?

## 5. Appropriate Responsibilities for an API Gateway

### 5.1. Routing

The gateway receives a public URL and forwards it to the right upstream according to configuration.

~~~text
GET  /api/catalog/products  → Catalog Service
GET  /api/orders/ord-1001   → Order Service
POST /api/payments          → Payment Service
GET  /api/me                → Customer Service
~~~

Clients only need the public domain and contract. If behind the scenes the Order Service scales from one to three replicas or changes its internal DNS name, the mobile app does not necessarily need an update.

Routing can be based on:

- Path: `/api/orders/**`.
- HTTP method.
- Host or API subdomain.
- Published version/capability.
- Tenant/region if determined from a trusted source.
- Weight/canary during rollouts.
- Readiness and service discovery to select an available upstream.

Do not route based on a client-supplied header that could allow bypassing tenant limits or reaching internal admin endpoints.

### 5.2. TLS Termination and Secure Forwarding

The gateway can terminate TLS connections from clients and establish new connections to upstreams. Clear decisions are needed on:

- At which layer does TLS terminate?
- Are edge → gateway and gateway → service encrypted/authenticated as required?
- How are certificate lifecycle, rotation, and ciphers managed?
- Are the Host header, `X-Forwarded-*`, and `Forwarded` chain protected?
- Who are the trusted proxies? Can clients directly send headers used to determine request origin?

Accepting client-supplied `X-Forwarded-For` or `X-User-Id` as a source of truth can lead to rate-limit bypasses, user spoofing, or inaccurate audits.

### 5.3. Authentication at the Boundary

The gateway typically:

1. Reads credentials from the request, such as a Bearer token.
2. Verifies the token against issuer, audience, signature, expiry, and applicable policies.
3. Enforces coarse-grained scope/role requirements for the route.
4. Strips untrusted identity headers injected by the client.
5. Propagates the authenticated context to services via a trusted mechanism, or forwards the original token per contract.

A validly signed JWT does **not** automatically grant read access to every Order. The service still needs to verify whether `orderId` belongs to the user/tenant. The gateway does not necessarily have the domain data to make this fine-grained decision.

### 5.4. Traffic and Resource Protection

Policies that can be placed at the gateway:

- Rate limiting and quotas by principal, client app, or tenant.
- Request body and header size limits.
- URL length, connection count, and concurrent request limits.
- Timeouts appropriate to the API type.
- Load shedding when upstreams are overloaded.
- Traffic routing and canary weights.
- Blocking requests that violate the contract at a general level.
- CORS policies for browsers when appropriate.

These policies reduce duplicated infrastructure logic across services. However, each service still needs to validate its own business constraints, specific payloads, security policies, and capability-specific quotas.

### 5.5. Observability, Logging, and Trace Propagation

The gateway is a good place to record:

- Request method, route ID, response status.
- Total duration and upstream duration.
- Count of requests blocked due to auth, rate limit, or body size.
- Retries, timeouts, and connection errors.
- Standard correlation/request ID and trace context.
- Gateway version, route policy, and selected upstream service.

Do not log raw Authorization tokens, session cookies, card numbers, or sensitive data in access logs. Do not use `userId` or `orderId` as high-cardinality metric labels unless the metrics infrastructure is designed for it.

### 5.6. Partial HTTP Contract Standardization

The gateway can add common response headers, unify trace IDs, standardize certain infrastructure errors, limit payloads, manage route versions, or rewrite paths. However, **it should not silently alter business meaning**, such as turning `PaymentFailed` into HTTP 200 with `"success": true` just to make frontend handling easier.

## 6. Responsibilities That Should NOT Be Placed in an API Gateway

| Task | Why It Should Not Be a Primary Gateway Responsibility |
| --- | --- |
| Calculating prices, discounts, and taxes | Domain rules belong to Pricing/Order and change with business needs |
| Deciding whether stock can be reserved | Inventory invariants belong to Inventory |
| Recording payment status | Payment owns gateway transactions and reconciliation |
| Deciding refunds or order cancellations | Requires understanding business invariants and state machines |
| Deep ownership checks on every object | Domain services hold the data for ABAC/record authorization |
| Cross-service transactions | The gateway should not be a default coordinator; workflows need dedicated owners |
| Storing long-lived business session state | Gateway replicas must be scalable/restartable; critical state belongs in an appropriate store |
| Masking all upstream errors as success responses | Loses semantics, causing clients to retry or handle states wrongly |
| Reading/writing multiple service DBs directly | Breaks data ownership and turns the gateway into a coupling point |

There may be cases where a gateway performs light aggregation or a dedicated BFF performs orchestration. Even then, **API composition** must be clearly separated from a **business transaction coordinator** and have an appropriate owner.

## 7. Real Request Flow: GET Order

Example client call:

~~~http
GET /api/orders/ord-1001 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
traceparent: 00-0123456789abcdef0123456789abcdef-0123456789abcdef-01
~~~

A reasonable flow:

~~~text
Client
  |
  | GET /api/orders/ord-1001
  v
Edge / WAF / Load Balancer
  |
  v
API Gateway
  |-- TLS / route matching
  |-- Authentication / coarse policy
  |-- Rate/size limits
  |-- Establish request deadline and trace context
  |
  | GET /orders/ord-1001
  v
Order Service
  |-- Fine-grained permission check for orderId
  |-- Query order data
  |-- Apply domain read semantics
  v
Gateway -> Client
~~~

If the token is valid but the user does not own `ord-1001`, Order must deny the request per contract. If Order is slow, the gateway handles the deadline and propagates an appropriate error signal rather than turning a timeout into fake Order data.

### 7.1. Possible Response Contract

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
X-Request-Id: req-example-31

{
  "id": "ord-1001",
  "status": "CONFIRMED"
}
~~~

`Cache-Control` here is just an example policy for sensitive order data. Do not apply the same header to every endpoint: public Catalog responses can be cached, whereas profiles/Orders require stricter policies.

### 7.2. Call Path When Upstream Fails

~~~text
Client → Gateway → Order Service
                   (timeout)
         ↓
Gateway returns well-defined timeout/error response
         ↓
Client decides retry/status lookup according to operation contract
~~~

For a safe GET, retrying within bounded limits may be appropriate. For a POST placing an order, the provider might already have committed before the response was lost. The gateway **must not blindly retry** an operation with side effects merely because a timeout occurred.

## 8. Gateway and Authentication/Authorization

### 8.1. Authentication vs. Authorization

- **Authentication (AuthN):** Who is sending the request? Are the credentials valid and issued by a trusted authority?
- **Authorization (AuthZ):** Is this principal allowed to perform the action on the specific resource?

The gateway can handle AuthN and part of route-level AuthZ, such as requiring the `orders:read` scope on an endpoint. The Order Service still has to check which user/tenant is allowed to view which order.

### 8.2. Bearer Token Pattern

~~~text
Client obtains access token from Identity Provider
       |
       v
Gateway validates token:
  signature, issuer, audience, expiry, scopes
       |
       v
Order validates object-level authorization:
  order.ownerId == principal.customerId
       |
       v
Business response
~~~

Some systems let each service verify the original token itself; others use token exchange or identity forwarded by the gateway over a strongly authenticated channel. Whichever approach is chosen, the **trust boundary** must be consistent to prevent spoofing.

### 8.3. How Dangerous Is Header Spoofing?

Anti-pattern:

~~~http
GET /api/orders/ord-secret HTTP/1.1
X-User-Id: admin
X-Tenant-Id: tenant-high-value
~~~

If the gateway trusts and forwards `X-User-Id` verbatim as the caller's identity, a client can impersonate another user. Client-sent identity headers must never be used as proof of authentication.

A good design requires:

1. Stripping/overwriting privileged identity headers from untrusted requests.
2. Verifying credentials at the appropriate point.
3. Propagating identity over an authenticated channel with explicit policies.
4. Services accepting trusted identity only from authorized sources.
5. Preventing requests from bypassing the gateway to hit unprotected internal endpoints.

### 8.4. Service-to-Service Authentication

Running inside the same VPC or Kubernetes namespace should not be treated as sufficient trust. You can use mTLS, workload identity, OAuth2 client credentials, or an appropriate mechanism to prove which service is calling. A gateway does not replace east–west protection when services call each other directly.

### 8.5. CORS and CSRF Are Not the Same Problem

**CORS** is a browser policy controlling whether one origin can read a response from another origin. CORS is **not** a user authentication mechanism and does not block non-browser clients.

**CSRF** concerns browsers automatically attaching credentials such as cookies to state-changing requests. If a gateway or BFF uses cookie-based auth, proper CSRF protection is required; enabling CORS does not solve CSRF. If Bearer tokens are actively sent by JavaScript, CSRF considerations differ, but XSS and token theft must still be managed.

## 9. Routing, Service Discovery, and API Versioning

### 9.1. Routing by Public URI

A route can be defined as:

~~~text
Host: api.example.test
Path: /api/orders/**
Method: GET, POST (per contract)
Upstream: order-service
Rewrite: strip /api
~~~

For a `GET /api/orders/123` request, the upstream can receive `GET /orders/123`. The gateway must preserve query parameters and required headers while protecting sensitive headers according to policy.

Do not rely on overly complex rewrite rules that accidentally allow clients to reach internal endpoints such as `/actuator`, `/admin`, or `/debug`.

### 9.2. Service Discovery

A backend service can have multiple replicas that change continuously. The gateway discovers healthy upstreams from DNS, Kubernetes Services, a registry, or a proxy control plane.

~~~text
Order Service:
  - order-a:8080
  - order-b:8080
  - order-c:8080

Gateway route /api/orders/** → logical order-service
~~~

The gateway needs to track readiness/destination health and connect safely. There is no reason to hardcode every Pod IP in the mobile app.

### 9.3. API Versioning

Clients generally care about the **public API contract**, not how many internal services exist behind it. The gateway can:

- Route `/v1/orders` to a compatibility layer.
- Route `/v2/orders` to the new provider.
- Read media types or version headers per contract.
- Keep older versions available during their support window.
- Collect usage metrics and announce deprecations.

The gateway should not silently alter the meaning of enums/fields or operations and assume route versioning alone is enough. Domain services still need proper semantics and migration plans.

### 9.4. Canary Traffic

~~~text
/api/orders/**
     |
     +---- 95% → order-v1
     |
     +----  5% → order-v2
~~~

The percentages here are illustrative only. If a multi-request transaction needs consistency with one version, routing may require sticky policies or cross-version contract compatibility. Unverified client-supplied routing conditions must never be used to access experimental builds or sensitive environments.

## 10. Should an API Gateway Aggregate Data?

A Dashboard screen might need Catalog, Order, and Loyalty data. There are two approaches:

**Approach A – Client calls multiple endpoints through the gateway:**

~~~text
Client → Gateway → Catalog
Client → Gateway → Order
Client → Gateway → Loyalty
~~~

**Approach B – Dedicated BFF/aggregation:**

~~~text
Client → Gateway → Dashboard BFF
                       |--> Catalog
                       |--> Order
                       +--> Loyalty
~~~

A BFF can merge responses tailored to frontend needs and avoid multiple client round trips. However, each dependent call increases latency and the chance of partial failure.

### 10.1. When Is Aggregation at the Gateway Acceptable?

Lightweight compositions with no complex domain invariants, clear ownership, and reasonable SLOs can live in an edge/BFF layer—for example, combining a display profile with the count of undelivered orders.

Do not pack in logic for:

- Computing actual payment charges.
- Coordinating multi-step order placement transactions.
- Mutating data across bounded contexts.
- Requiring every service to succeed to render a screen when only part of the data is truly required.

### 10.2. Handling Partial Responses

If Dashboard calls three services and Loyalty is unavailable, returning the rest with an unavailable field may be fine if the product contract allows it. For a payment command, however, returning an undefined "partial success" is dangerous.

The BFF/gateway must explicitly declare **which data is required**, **which data is optional**, **deadlines**, and **how missing data is represented**.

## 11. Rate Limiting, Quotas, and Upstream Protection

### 11.1. Distinguishing Types of Limits

- **Rate limit:** number of requests within a time window, e.g., 100 requests/minute per client.
- **Quota:** daily/monthly or contractual usage budget.
- **Concurrency limit:** number of requests processed simultaneously.
- **Connection limit:** number of concurrent connections.
- **Payload limit:** body/header size or records per page.
- **Cost budget:** number of tokens, queries, or resource units allowed.

Policies can coexist. Rate limiting alone does not prevent a single request from downloading huge payloads or holding a connection open for minutes.

### 11.2. Rate Limiter Keys Must Be Trustworthy

Examples of limiting by:

- Anonymous IP at the edge, accounting for NAT/shared proxies.
- Authenticated principal.
- Verified client application or API key.
- Valid tenant and actual plan.
- High-cost route or operation type.

Do not trust a client-sent `tenantId` if it has not been verified. Do not treat an arbitrary `X-Forwarded-For` as the real IP; only process proxy chains from trusted hops.

### 11.3. Single Replica or Cluster-Wide?

Suppose the system-wide limit is 100 requests/minute. If each gateway replica keeps its own in-memory counter, three replicas could allow more than the intended threshold depending on how requests are distributed.

Options:

- A shared limiter/counter with atomic updates.
- Rate limiting at the edge or gateway control/data plane with cluster-wide semantics.
- Local limiters used solely for per-process self-protection, not advertised as a tenant quota.

A shared limiter like Redis can become a common dependency; its unavailability policy must be defined: **fail-open** or **fail-closed** depending on risk. For sensitive APIs or APIs under attack, fail-open may be unacceptable; for non-sensitive read APIs, fail-closed could cause an outage. The decision must be explicit.

### 11.4. Response When Rate-Limited

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "title": "Too many requests",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED"
}
~~~

This is an example contract; `Retry-After` can be expressed in seconds or an HTTP-date per HTTP semantics. Do not promise the client will definitely be accepted after 30 seconds if other quotas or concurrency limits apply.

### 11.5. Prioritize Protecting the Real Bottleneck Resource

If a third-party Payment gateway only allows 50 requests/s, rate limiting at the public gateway can reduce load, but the Payment Service still needs queues, a retry budget, idempotency, and reconciliation. The gateway lacks enough information to know whether a request was rejected before dispatch or a payment was processed by the partner after a timeout.

## 12. Timeouts, Retries, Circuit Breakers, and Backpressure

A service with multiple downstreams cannot simply use a "default timeout" for every endpoint. You must budget the deadline for the entire flow.

### 12.1. Deadline Budget

Suppose a user journey has a P95 SLO of around 1 second. The gateway hop has overhead, Order has a DB read, and an external service might be slow. If the gateway times out at 10 seconds, Order times out at 10 seconds, and each client also retries, hanging requests can pile up rapidly.

One guideline:

~~~text
Client deadline
  |
Gateway budget: ingress + auth + routing + upstream
  |
Order budget: business processing + DB
  |
Nested dependency budget (if any)
~~~

Specific numbers must be based on measurement; each layer needs to know the remaining deadline rather than repeatedly starting fresh long timeouts that cause total duration to exceed the client threshold.

### 12.2. Be Careful with Retries

- Idempotent GETs with no side effects are typically candidates for bounded retries.
- PUT has idempotent semantics by contract, though implementation side effects still need checking.
- POST for payments or order placement may have committed before the response timed out.
- Retrying at the gateway, SDK, and service layers simultaneously can amplify load: 3 retries at each layer can multiply downstream requests for one logical operation.

The gateway should only retry when the **operation is proven safe to retry** by contract. Operations with side effects need idempotency keys, operation status lookup, and appropriate retry limits; sometimes not retrying at the gateway is the right choice.

### 12.3. Circuit Breaker

When a dependency repeatedly returns errors or is slow, a circuit breaker can temporarily stop new requests from going through to avoid wasting resources, then test recovery in a controlled manner.

~~~text
CLOSED  → allows requests through, measures errors
   |
   | exceeds trip condition
   v
OPEN    → fails fast per policy
   |
   | after wait interval
   v
HALF_OPEN → tests a limited number of requests
   |
   +---- success → CLOSED
   +---- failure → OPEN
~~~

A circuit breaker does not replace timeouts or bulkheads. If a service has only one shared backend, tripping the entire route can cause a broad outage; appropriate route, instance, and failure classifications must be defined.

### 12.4. Backpressure and Concurrency Limits

When an upstream is slow, concurrent waiting requests can grow until threads, connection pools, or RAM are exhausted. The gateway can apply concurrency limits, short queues, 503/429 responses, or load shedding per contract.

Avoid unbounded queues at the gateway, as they merely turn overload into long latency and loss of control. Monitor waiting request counts and wait times.

### 12.5. Distinguishing HTTP Errors

- **400/422:** malformed request or failed validation; usually do not retry identically.
- **401/403:** missing identity/permissions; do not retry blindly.
- **404:** resource does not exist or is hidden for security.
- **409:** business conflict; client may need to refresh/modify the request.
- **429:** rate/quota exceeded; apply backoff policy.
- **502:** bad gateway / invalid upstream response.
- **503:** temporarily unavailable, e.g., due to overload/maintenance.
- **504:** gateway timeout waiting for upstream.

Status codes must reflect actual system failures, not be assigned arbitrarily. Do not assume every 5xx is safe to retry, especially for mutations.

## 13. Protocol and Large Data Issues

### 13.1. Payload Limits

The gateway can limit request body/header sizes to prevent resource exhaustion. Services still need domain validation on line item counts, currency units, file sizes, and content types.

For large uploads, object storage and time-limited signed URLs can let clients upload directly without proxying the entire file through the gateway multiple times, while permissions and checksums must be verified by design.

### 13.2. Pagination

An API returning millions of records in one response can exhaust RAM and trigger timeouts at the gateway and client. The gateway is usually **not the place to decide business pagination logic**; the provider owns the query and defines limit, offset/cursor, sort order, and page stability.

The gateway can enforce a global or route-specific max page size per contract. Never silently alter a client's `pageSize` without publishing it, as the client might mistakenly assume all data was returned.

### 13.3. Streaming

A gateway can proxy WebSocket, Server-Sent Events, HTTP chunked streaming, or gRPC streaming if the chosen technology supports it. Check:

- Does it buffer the entire response or stream incrementally?
- Are read/idle timeouts suitable for long-lived connections?
- How are connection limits and backpressure handled?
- When the client disconnects, is the upstream request cancelled?
- Is authentication checked at setup and throughout the session per policy?
- Does the gateway strip headers/trailers or protocol framing?
- When the gateway restarts, how do clients reconnect and resume?

A gateway configured to buffer entire responses can negate streaming benefits and spike memory. Do not assume all gateways support streaming identically; verify with your specific product version.

### 13.4. WebSocket Does Not Mean Session Data Lives Forever in the Gateway

A specific WebSocket connection is bound to a gateway replica while open. Ephemeral connection data may reside in-process; business state that must survive recovery belongs in an appropriate store. When the gateway restarts, clients can reconnect and resume via cursor/sequence if supported by the contract.

## 14. Caching at the Boundary

Caching can offload Catalog or public content, but resources must be classified.

**Potentially suitable:**

- Public product catalogs with defined TTL/ETag.
- Infrequently changing metadata with no private data.
- GET responses with clear cache keys and an invalidation strategy.

**Should not be cached indiscriminately:**

- Payment details, sessions, tokens.
- Responses containing tenant/user data where the cache key lacks identity.
- Order data requiring immediate business freshness.
- POST results with side effects that lack idempotency design.

If a response is cached by URL without separating by Authorization/tenant, one customer could receive another customer's data. Avoid caching private data in shared caches unless policy and keying are demonstrably safe.

### 14.1. Cache-Control and ETag

`ETag`/`If-None-Match` and `Cache-Control` enable conditional caching per HTTP standards; however, the gateway must respect `Vary`, authorization, and related headers. Do not force all responses to be publicly cacheable just to boost throughput.

## 15. BFF – Backend for Frontend

A shared API Gateway can serve as the entry point for web, mobile, and partners, but response needs differ:

- Mobile needs compact data suited to bandwidth and screen size.
- Web needs rich data slices for dashboards.
- Partners need stable contracts, quotas, and contractual error handling.

A model can be used:

~~~text
          API Gateway
          /    |     \
       Web    Mobile  Partner
       BFF     BFF     API adapter
        |       |          |
        +-------+----------+
                |
           Domain Services
~~~

A BFF is the logical place for composition/presentation mapping tied to a client class; the shared gateway enforces edge policies. Depending on scale, the two roles may be combined, but avoid a gateway stuffed with `if/else` branches for every UI and business rule.

### 15.1. When Is a Separate BFF Unnecessary?

If clients share the same needs, the API is simple, and operating an extra runtime adds high cost, one gateway with existing services may suffice. Do not split out a BFF just because the architecture name sounds appealing.

## 16. Spring Cloud Gateway Configuration Example

The following example uses common Spring Cloud Gateway WebFlux syntax. **Property and dependency details may vary across Spring Boot/Spring Cloud generations**, so consult documentation for your exact version before deploying. The goal is to understand route and policy structure, not to provide a complete production manifest.

### 16.1. Route Configuration in YAML

~~~yaml
spring:
  cloud:
    gateway:
      routes:
        - id: catalog-api
          uri: http://catalog-service:8080
          predicates:
            - Path=/api/catalog/**
          filters:
            - StripPrefix=1
        - id: order-api
          uri: http://order-service:8080
          predicates:
            - Path=/api/orders/**
          filters:
            - StripPrefix=1
        - id: payment-api
          uri: http://payment-service:8080
          predicates:
            - Path=/api/payments/**
          filters:
            - StripPrefix=1
~~~

With `StripPrefix=1`, the path `/api/orders/ord-1001` is rewritten to `/orders/ord-1001`. The upstreams here are sample DNS/host names for a deployment environment; they can be replaced with supported service discovery addresses.

**Note:** the configuration above only handles routing. It lacks authentication, TLS, route authorization, rate limiting, deadlines, observability, health checks, logging protection, or HA. Do not treat it as ready for Internet exposure.

### 16.2. A Coarse-Grained Route Protection Layer

An API Gateway using Spring Security as an OAuth2 Resource Server can verify access tokens and enforce route access. Illustrative Java example:

~~~java
@Configuration
@EnableWebFluxSecurity
public class GatewaySecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http) {

        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/actuator/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/catalog/**").permitAll()
                .pathMatchers("/api/orders/**").authenticated()
                .pathMatchers("/api/payments/**").authenticated()
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

This is a directional pattern for apps using Bearer tokens; it requires appropriate Spring Security dependencies, issuer/audience validation, TLS, CSRF configuration suited to the credential model, and testing actual route access. For browser sessions/cookies, **do not disable CSRF casually**. For APIs with fine-grained permissions, Order/Payment must still perform their own authorization.

### 16.3. Permissions at the Gateway and at Services

Suppose the gateway requires a token for `/api/orders/**`. The service has logic:

~~~java
@GetMapping("/orders/{orderId}")
public OrderView getOrder(
        @PathVariable String orderId,
        Authentication authentication) {

    String principalId = authentication.getName();

    // Query must consider tenant/customer ownership per the real model.
    return orderApplicationService.findAccessibleOrder(
        principalId, orderId);
}
~~~

If Order does not check resource permissions, user A could guess user B's `orderId`. The gateway does not know ownership of every order and should not be turned into a place that queries the Order DB to decide.

### 16.4. Propagating Correlation IDs

The gateway can generate or normalize a request ID and propagate W3C trace context using the configured observability library. Do not rely solely on a client-sent `X-Request-Id` for auditing/authorization; if accepted, limit its length, characters, and trust level.

Example of a safe gateway log line:

~~~text
route=order-api method=GET status=200
duration_ms=74 upstream=order-service
trace_id=0123456789abcdef... request_id=req-71
~~~

Avoid logging raw `Authorization` headers or payment/card details. For distributed tracing, create separate spans for the gateway and upstream rather than inventing new trace IDs at every tier, which breaks trace correlation.

## 17. Designing the Gateway Not to Become a Single Point of Failure

A gateway is a **logical centralization point**, but it should not be a single physical container.

~~~text
             Public Load Balancer
             /        |         \
          Gateway A Gateway B Gateway C
             \        |         /
               Internal Services
~~~

Replicas need:

- Synchronized configuration or controlled rollouts.
- Appropriate readiness/liveness probes.
- Autoscaling based on CPU, connections, throughput, and actual saturation.
- Resource limits, connection pools, and backpressure.
- Out-of-process state storage if policies require cluster-wide counters.
- Connection draining during deployments.
- Configuration release, rollback, and change auditing mechanisms.
- Multiple availability zones/regions if product requirements demand them.
- No reliance on a manual secret/key installed only on replica A.

### 17.1. Stateless Gateway at the Session Level

Avoid storing login state or workflow sessions solely in one gateway replica's RAM. Use per-request verified tokens or a shared session store with appropriate policies.

Local caches for public keys, route configs, or optimization data can be valid when backed by TTL/rotation and a source of truth. A local rate limiter is not automatically a cluster-wide quota.

### 17.2. Shared Dependencies Can Still Be a Common Point of Failure

Three gateway replicas may all depend on one Redis rate-limiter or one identity service. When this dependency fails, all three can stop serving traffic if the fail policy is inappropriate. Gateway HA must evaluate the **entire dependency graph**, not just replica count.

### 17.3. Graceful Shutdown

During a rolling deployment:

1. The old gateway is marked not to accept new requests.
2. The load balancer stops routing new connections to it.
3. In-flight connections/requests drain within a deadline.
4. WebSocket/streaming connections have a reconnect strategy if dropped.
5. The new gateway is ready with compatible policies.
6. Metrics monitor error/timeout rates during the version switch window.

Zero downtime is not guaranteed simply by setting `replicas=3`. You must test draining, rollback, route configs, and dependency failover.

## 18. Changing Routes and Contracts Without Breaking Clients

For example, an application initially has:

~~~text
/api/v1/orders/** → monolith Order module
~~~

After extracting the service:

~~~text
/api/v1/orders/** → new Order Service
~~~

The gateway can preserve the public endpoint, reducing client impact. However, if the underlying contract changes in JSON shape, enums, completion timing, or status codes, changing the upstream route alone is not enough.

### 18.1. Strangler Migration

A roadmap:

- **Step 1:** document the public contract currently in use.
- **Step 2:** deploy the new Order Service supporting the contract and data handling with clear ownership.
- **Step 3:** test the new route with synthetic traffic or safe read-only shadow traffic.
- **Step 4:** canary a subset of requests with rollback capability.
- **Step 5:** measure errors, latency, business discrepancies, and verify state migration.
- **Step 6:** ramp up traffic once criteria are met, then decommission the old route in a controlled way.

**Do not mirror a live payment capture or order-creation command with side effects to two providers** just to compare results. Shadow traffic must be safely bounded (read-only, fake sandbox, or true no-op dry-run) and reviewed for privacy.

### 18.2. When Route Rollback Does Not Equal Data Rollback

If the new service has already written Orders to a new database, simply switching the route back to the old monolith can cause clients to "not see orders" or create duplicate writes. The migration plan must specify write ownership, data synchronization, conflict detection, and how to roll back both traffic and business state.

## 19. API Gateway and Partial Failures in Distributed Systems

### 19.1. One Slow Upstream Must Not Stall the Entire Gateway

Suppose Payment Service is slow, while Catalog is healthy. If the gateway shares a single pool/threads and every Payment request holds resources indefinitely, Catalog can be impacted.

Measures:

- Per-route timeouts.
- Reasonable max in-flight requests and connection pools.
- Bulkheads or resource isolation for expensive routes.
- Circuit breakers for dependencies with matching failure characteristics.
- Standardized error responses with trace IDs.
- Observability pinpointing which upstream route causes saturation.

### 19.2. Avoiding Retry Storms

If the gateway has a 3-second timeout and retries 3 times, the client SDK also retries 3 times, and the service calling downstream also retries, one logical operation can generate many requests. Under high load, extra retries can prevent recovery.

Coordinate retry budgets across layers, use jitter/backoff when appropriate, retry only safe requests, and record actual attempt counts. For mutations, idempotency must be enforced by the business owner.

### 19.3. The Gateway Should Not "Hide" Unknown Outcomes

Example:

~~~text
Client → Gateway → Payment
                        |
                        +-- Payment commits successfully
                        |
                        X response lost
Gateway sees timeout
~~~

The gateway must not say "payment failed" as a final result merely because it timed out. The response should represent an undetermined outcome per contract, and clients should have an `operationId` lookup or Payment Service reconciliation.

### 19.4. Fallback Paths Must Preserve Security

When the gateway or identity provider fails, do not "temporarily disable auth" just to keep traffic flowing. Security fallback policies must be designed upfront: you may serve cached public catalog data, but must reject sensitive operations if there is no reliable way to verify identity.

## 20. Monitoring Gateway Operations and SLOs

Key metrics:

| Category | Metrics | Why |
| --- | --- | --- |
| Availability | Request success rate per contract, edge errors | Know whether the gateway is serving the entry point |
| Latency | Total P50/P95/P99 and gateway overhead | Separate gateway slowness from upstream slowness |
| Routing | Upstream selection, `route_not_found`, backend unavailable | Detect misconfigurations |
| Authentication | 401/403, JWT validation errors, key rotation failures | Detect inconsistent policies/issuers/configs |
| Rate limiting | Allowed/denied, limiter store latency, per-route limits | Understand load and avoid false positives |
| Reliability | Timeouts, retry counts, circuit-breaker state | Detect slow/failing dependencies |
| Capacity | Connections, active requests, thread/event-loop lag, CPU/memory | Assess scaling headroom and bottlenecks |
| Security | WAF blocks, suspicious patterns, header rejections | Investigate abuse per policy |
| Deploy | Version, rollout/canary status, config change errors | Correlate incidents with recent changes |

### 20.1. Distinguishing Gateway Errors from Upstream Errors

An HTTP 503 returned at the gateway might mean no healthy upstream exists; a 503 from the Order Service might mean Order itself is overloaded. Logs/traces should distinguish:

- Did the gateway generate the response or forward it?
- Which route?
- Which upstream was chosen?
- Did a timeout or connection failure occur?
- Were retries performed?
- Did the client or gateway actively close the connection?

Do not use raw 5xx rate alone to conclude "the gateway is broken" when the true fault is in a downstream service.

### 20.2. Tracing Across Boundaries

When a client sends `traceparent`, the gateway can continue the trace per standard; if absent, it can start a new trace per policy. Gateway spans capture edge processing; Order spans capture handlers/DB. Correlation reveals time spent in each layer.

Protect sampling, PII masking, and log access permissions. Do not put session tokens in baggage or trace attributes.

## 21. Table of Common Design Mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Gateway holds all business logic | Tight coupling/centralized deploys, breaks ownership | Move business rules to appropriate service owners/BFFs |
| Authorization checked only at gateway | Internal bypass, IDOR/BOLA | Services check object-level permissions and trusted identity |
| Trusting client-sent `X-User-Id` | Identity spoofing | Strip headers and build a proper trust chain |
| Blindly retrying Payment POST | Double charge | Operation ID, idempotency, reconciliation |
| Local rate limit advertised as cluster quota | Limit exceeded when scaling | Shared limiter or semantically accurate policy |
| Single-replica gateway | SPOF during restarts/incidents | Multiple replicas, LB, draining, capacity tests |
| Overly broad wildcard routes | Exposes admin/debug endpoints | Deny by default, route allowlist, path testing |
| Buffering all streams | High RAM usage, loses real-time behavior | Streaming-capable proxy and backpressure |
| Caching user data by URL alone | Cross-tenant data leak | Proper cache keys/security policies, `no-store` where needed |
| Very long timeouts | Connection exhaustion and cascading delays | Deadline budgets, tuned timeouts, load shedding |
| Independent retries at every layer | Retry storm | Shared retry budget and operation classification |
| Heavy schema rewriting | Client contract coupled to gateway | Clear versioning and owned mappings |
| Logging sensitive tokens/cookies/bodies | Credential/PII leakage | Masking, sampling, logging policy |
| Not measuring gateway overhead | Hard to find bottlenecks | Metrics and distributed tracing |
| Changing routes without migrating data ownership | Lost/duplicate orders on rollback | Migration/reconciliation and runbook |

## 22. Pre-Production Gateway Design Checklist

### 22.1. Contracts and Responsibilities

- [ ] Public APIs and consumers are identified.
- [ ] Clear boundary between gateway responsibilities and domain services.
- [ ] Routes, methods, versions, and upstreams are explicitly documented.
- [ ] Internal/admin/debug endpoints are not exposed via wildcard routes.
- [ ] Public contracts and deprecation policies are independent of internal service structure.
- [ ] Body/header/error transformations do not alter business semantics.

### 22.2. Security

- [ ] TLS and trust chains across hops are defined.
- [ ] Gateway validates credentials by issuer/audience/expiry/signature/policy appropriately.
- [ ] Services still check resource permissions and business invariants.
- [ ] Identity headers from untrusted sources are stripped/overwritten.
- [ ] No bypass paths exist to access unprotected internal data directly.
- [ ] CORS/CSRF are designed for the actual browser/cookie model.
- [ ] Secrets and private keys have rotation mechanisms and access controls.
- [ ] Access logs contain no credentials or sensitive data.

### 22.3. Reliability and Performance

- [ ] Per-route timeouts and deadlines are justified.
- [ ] Retries apply only to safe operations; mutations use idempotency.
- [ ] Rate limits/quotas have clear scope, trusted keys, and multi-replica semantics.
- [ ] Backpressure, connection/concurrency/payload limits are in place.
- [ ] Circuit breakers/fallbacks do not mask unknown outcomes.
- [ ] Caching has privacy policies and invalidation strategies.
- [ ] Streaming/WebSockets have reasonable idle timeouts and reconnect support.
- [ ] Gateway has multiple replicas, draining, readiness probes, and rollback plans.
- [ ] Shared dependencies have failure/overload plans.

### 22.4. Operations and Evolution

- [ ] Routes/configs are change-managed with an audit history.
- [ ] Dashboards exist per route/upstream/instance.
- [ ] Trace propagation and request correlation are in place.
- [ ] Canary/mixed-version tests exist for route changes.
- [ ] Runbooks exist for anomalous 401s, 429s, 502/503/504s, and upstream outages.
- [ ] Stop/halt criteria for rollouts and data recovery plans exist if needed.
- [ ] On-call owners are assigned for the gateway and each domain service.

## 23. Hands-on Exercises

### Exercise 1 – Separating Gateway and Service Responsibilities

A team wants to put all of the following into the Gateway:

1. Verify JWT.
2. Check whether `orderId` belongs to the user by querying the Order DB.
3. Rate limit by tenant.
4. Calculate sales prices and taxes.
5. Route `/api/orders` to Order.
6. Write `PaymentAttempt` to the Payment DB.
7. Generate request ID.
8. Check payload size.
9. Emit the `OrderConfirmed` event.

**Task:** classify each into gateway, business service, or needs further discussion. Explain why decisions involving invariants and data ownership should not live in a proxy.

**Hint:** (1), (3), (5), (7), (8) typically belong at the gateway per policy; (2), (4), (6), (9) need domain owners. Checking tenant at the edge does not replace ownership checks in Order.

### Exercise 2 – Diagnosing Random 401s

The gateway has three replicas. After rotating the JWT signing key, some requests return 401 while others succeed. Failures depend on which gateway replica handles the request.

**Task:** propose hypotheses and an investigation plan.

**Hint:** compare trust configs, JWKS/caches, key rotation timing, issuer/audience, clock skew, route versions, and per-instance metrics. Do not start by disabling token signature verification.

### Exercise 3 – Multi-Replica Rate Limiting

A business requirement limits each API key to 120 requests/minute system-wide. The gateway has 4 replicas, each using its own in-memory counter.

**Task:** explain why the current setup fails to enforce the quota, propose a shared mechanism, and define a policy when the rate limiter store fails.

**Hint:** cluster-wide semantics, authenticated keys, atomic updates, and fail-open/fail-closed decisions based on sensitivity are required.

### Exercise 4 – Gateway Timeout After Payment Commit

`POST /payments` to the Payment Service committed the transaction, but the response was lost. The gateway timed out and automatically retried the POST with a different operation ID.

**Task:** identify the mistake, its consequences, and redesign the contract.

**Hint:** a timeout does not prove payment failed. Use an idempotency key/operation ID preserved across retries, status lookup, and payment gateway reconciliation.

### Exercise 5 – Splitting a Monolith via Strangler Pattern

A monolith serves `/api/v1/orders`. The team built a new Order Service and wants the gateway to gradually shift traffic to it.

**Task:** plan contract, routing, data ownership, canary, monitoring, and rollback.

**Hint:** live POST shadowing can cause duplicate side effects. Separate write ownership, verify data, and plan migration before switching traffic.

### Exercise 6 – Streaming Through the Gateway

An endpoint streams SSE report generation progress; the gateway is buffering the entire response until completion and timing out after 30 seconds.

**Task:** explain the symptom and decide on buffering/idle timeout, connection limits, and reconnect/resume behavior.

**Hint:** inspect proxy streaming support, data flushing, heartbeats, cancellation propagation, and how clients recover state using `jobId`/cursor.

### Exercise 7 – Designing a Minimal Gateway

Given three services—Catalog, Order, Payment—and two client types—Web/Mobile.

**Task:** draw the boundary diagram, route table, auth policies, rate limits, timeouts, error mapping, and minimal telemetry. State explicitly what remains in Order/Payment.

**Hint:** do not force adding a BFF, mesh, or WAF without matching requirements; favor a minimal architecture with clear responsibilities and operability.

## 24. Architecture Decision Record (ADR) Template

~~~markdown
# ADR: API Gateway at Public Boundary

## Context
- Which clients are accessing the system?
- Which public endpoints currently exist?
- Which internal services are directly exposed?
- Which security/routing/latency issues need to be solved?

## Decision
- Gateway product/runtime:
- TLS termination location:
- Route ownership:
- Authentication strategy:
- Coarse authorization:
- Identity propagation:
- Service-level authorization:
- Rate limiting/quota:
- Timeout, retry, circuit breaker:
- Log/metrics/tracing:
- HA/rollback:

## Alternatives
- Simple reverse proxy:
- Ingress controller with policies:
- Managed API gateway:
- Self-hosted gateway:
- Client-specific BFFs:
- No gateway at this stage:

## Consequences
- Benefits:
- Cost of an extra network hop:
- Operational cost:
- Shared dependencies:
- Security risks:
- Migration and rollback risks:

## Validation
- Mixed-version routing tests:
- Header spoofing and auth tests:
- Rate-limit concurrency tests:
- Upstream outage and timeout tests:
- Long connection/streaming tests:
- Dashboards/alerts:
- Rollout halt criteria:
~~~

An ADR makes clear that a gateway is an architectural decision with benefits, costs, and limits. Using an API Gateway simply because "Microservices require one" is insufficient justification; prove the need from clients, trust boundaries, traffic control, and operations.

## 25. Takeaways

**An API Gateway is the system's managed entry point, not a central owner of all business logic.** It provides a logical place to route public APIs, verify credentials at the edge, limit traffic, apply protocol policies, and provide cross-service telemetry. It reduces client coupling to internal topology, while adding a hop and a component that must be secured, scaled, and operated.

Four key principles:

1. **Centralize cross-cutting policies, not all business logic.** Pricing, payments, inventory, order ownership, and state transitions remain in domain services.
2. **Protect the entire trust chain.** The gateway must strip spoofed identity headers, while services must still verify resource permissions and prevent bypasses.
3. **Treat distributed failures seriously.** A timeout does not guarantee an operation failed; retries, rate limits, circuit breakers, and fallbacks must respect semantics.
4. **Be operable and safe to change.** Multiple replicas, managed configuration, metrics, traces, canaries, rollbacks, and dependency failure plans must be designed from the start.

Self-evaluation question for an API Gateway: **"If the gateway is replaced, a downstream is slow, a client uses an invalid token, or a public route accidentally points to a new service, will the system still preserve its security boundaries, business correctness, and root-cause diagnosability?"** The answer must rely on contracts and tests, not merely boxes on a diagram.
