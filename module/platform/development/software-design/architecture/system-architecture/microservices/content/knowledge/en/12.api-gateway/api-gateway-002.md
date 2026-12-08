# Centralizing Authentication, Routing, and Rate Limiting at the API Gateway in Microservices

## Learning Objectives

In a Microservices system, services such as Order, Inventory, Payment, Catalog, Customer, and Notification may run across multiple processes, hosts, namespaces, or clusters. If every mobile app, browser, and partner accesses each service directly, every client must know the addresses, contracts, authentication mechanisms, quotas, API versions, and error-handling behavior of many backends. This increases coupling, makes consistent policy enforcement difficult, and expands the attack surface.

An **API Gateway** is a logical entry point for API calls within a defined scope. The gateway receives requests, verifies boundary conditions, locates the appropriate upstream, applies traffic policies, and forwards requests to the backend. It centralizes **cross-cutting** responsibilities without replacing microservices' ownership of business logic.

This lesson focuses on three responsibilities:

1. **Centralizing authentication (boundary authentication):** Checking who is calling, whether identity proof is valid, and whether the token or credential matches the environment and API.
2. **Routing:** Selecting the appropriate logical service and running endpoint based on hostname, path, method, headers, version, tenant, or trusted metadata.
3. **Rate limiting / traffic control:** Protecting the system against misuse, excessive client requests, bots, or overload; maintaining fairness and meeting SLOs within available capacity.

After this lesson, the learner can:

- Distinguish an API Gateway from a **load balancer, ingress/reverse proxy, WAF, service discovery, and service mesh**.
- Trace a request path through **DNS/TLS → gateway → authentication → route → upstream → response**.
- Explain **authentication, authorization, OAuth 2.0, OpenID Connect, JWT, API keys, mTLS, and identity propagation**, and where each layer should be enforced.
- Distinguish centralized token validation from **resource/business-attribute-based authorization** at the backend.
- Design routing by host/path, version, canary, tenant, and service discovery, understanding the risks of exposing internal services or routing to the wrong environment.
- Choose traffic limits by **IP, user, API key, tenant, route, and global capacity**; explain token bucket, sliding window, concurrency limits, admission control, and backpressure.
- Interpret and design **401, 403, 404, 429, 503** responses, `Retry-After`, and non-misleading error contracts.
- Structure the gateway so it does not become a bottleneck, a single point of failure, or a dumping ground for business logic.
- Write a test matrix for routing, authentication, quotas, failover, auditing, and SLO observation.
- Articulate an architectural decision using an ADR with trade-offs among security, latency, operations, and independent evolution.

**Scope:** This lesson is part of the **API Gateway** group under Software Design / System Architecture / Microservices. Example URLs, identifiers, requests, and configurations illustrate principles. Real contracts depend on your architecture, identity provider, security policies, and gateway technology.

---

## 1. What Problems Does an API Gateway Solve?

Suppose a commerce application has six services:

~~~text
Catalog Service      → product information and search
Order Service        → order lifecycle
Inventory Service    → stock reservation, inventory
Payment Service      → payment requests and results
Customer Service     → customer profiles
Notification Service → sending notifications
~~~

Without a proper entry point, a web application might have to call six separate addresses directly; each address requires CORS, TLS, auth, logging, and error handling. Mobile clients would also need to know infrastructure or endpoint changes. When Inventory moves from IP A to IP B, or Order transitions from v1 to v2, changes easily ripple out to clients.

A common option:

~~~mermaid
flowchart LR
    C["Web / Mobile / Partner"] --> E["DNS / TLS / Edge"]
    E --> G["API Gateway"]
    G -->|"/api/products"| CAT["Catalog"]
    G -->|"/api/orders"| ORD["Order"]
    G -->|"/api/customers"| CUS["Customer"]
    G -->|"/api/payments"| PAY["Payment"]
    ORD --> INV["Inventory"]
    ORD --> NOT["Notification"]
~~~

The gateway can expose a relatively stable public interface:

~~~text
https://api.example.test/api/products
https://api.example.test/api/orders
https://api.example.test/api/customers
https://api.example.test/api/payments
~~~

**Key takeaway:** Clients call a public contract; the gateway selects the logical service and routes via discovery/load balancing, instead of clients needing to know each backend's Pod IP or hostname.

### 1.1. Tasks Appropriate to Centralize

- Terminating or forwarding TLS according to the designed trust model.
- Verifying identity information at the edge: token signature, issuer, audience, expiration, scheme.
- Preliminary policies: API keys, API-level scopes, denylists when needed.
- Routing host/path/method to the corresponding logical service.
- Limiting request rates, bursts, payload sizes, and partially limiting concurrent requests.
- Assigning request IDs, correlation IDs, and emitting shared metrics/tracing.
- Enforcing CORS and request/response headers per policy.
- Enforcing timeouts, request size limits, and connection/idle limits.
- Simple transformations at the boundary when clearly justified.
- Supporting canary/weighted rollouts and API version migrations.
- Selective caching for safe **GET** requests per cache contract.

### 1.2. Tasks That Should Not Be Moved Entirely into the Gateway

- Pricing, discount, tax, or refund calculation rules;
- Deciding which orders can be cancelled;
- Checking inventory inside transactions owned by Inventory;
- Permissions to view/edit **a specific order** based on Order data unavailable at the gateway;
- Saga state machines, compensations, or payment reconciliation;
- Directly writing to domain services' databases;
- Processing financial transactions solely through routes/filters;
- Duplicating business models and internal schemas of all services.

**The gateway should be a policy and traffic-distribution layer**, not a "super service" owning every business rule.

## 2. Distinguishing Gateway, Ingress, LB, Reverse Proxy, WAF, and Mesh

Terms often overlap because one product may fulfill multiple roles.

| Component | Primary Responsibility | Key Distinction |
|---|---|---|
| **API Gateway** | Public/API entry, auth, routing, quotas, API policies | Focuses on **API contracts**, callers/tenants, endpoints, and cross-cutting policies |
| **Reverse proxy** | Accepts requests and forwards to upstreams | Foundational technical capability; may be a component inside a gateway |
| **Load balancer** | Distributes traffic across instances | Operates at L4 or L7; does not necessarily understand user identity or API quotas |
| **Ingress** | Mechanism configuring traffic entering a cluster (platform-dependent) | Implemented via controller/proxy; does not automatically imply full API management |
| **WAF** | Inspects/filters application-layer attack patterns | Complementary defense; does not make business authorization decisions |
| **Service discovery** | Maps logical services to active endpoints | Does not verify users or own API contracts |
| **Service mesh** | Policies and traffic management between workloads | Focuses on service-to-service; does not replace a public API gateway |
| **BFF (Backend For Frontend)** | API optimized for one client type, may aggregate data | Contains intentional composition/presentation logic, unlike a cross-cutting gateway |
| **Identity Provider** | Login, token issuance, or identity provisioning | The gateway **verifies** credentials; it does not always authenticate passwords directly |

In real deployments, a reverse proxy can be configured as an API Gateway; an ingress controller can integrate auth and rate-limiting filters; a mesh can handle ingress/egress gateways. What matters are **responsibilities, policy enforcement points, and trust boundaries**, not a component's marketing name.

### 2.1. A Gateway Is Not Just a Load Balancer

An LB can distribute requests across pods Order-1, Order-2, or Order-3; the gateway decides that `POST /api/orders` belongs to the Order Service and what token/scope/quota it requires. After selecting the logical service, the data plane may still use an LB to pick an instance.

### 2.2. A Gateway Does Not Replace an IdP

OpenID Connect / OAuth 2.0 often involves an IdP / authorization server. The gateway usually receives an already-issued token, validates it, and forwards the request. Do not build login screens and password stores inside the gateway if the system already has an IdP fulfilling that role.

### 2.3. A Gateway Does Not Equal Public Internet Ingress

An organization may have:

- **Public gateway:** Receives requests from browsers/mobile/partners.
- **Internal gateway:** Manages APIs shared across multiple domains or network segments.
- **Partner gateway:** Dedicated contracts and quotas for partners.
- **Regional gateway:** Coordinates traffic within a region.
- **Dedicated mobile/web BFFs:** Transforms data to optimize each client's experience.

Do not create multiple gateways unless needed. Multiplying entry points multiplies configs, secrets, policies, and deployment coordination.

## 3. How Does a Request Flow Through a Gateway?

A simplified path:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant ID as Token issuer / JWKS
    participant S as Order Service
    C->>G: POST /api/orders + credential
    G->>G: Check TLS, route, request size
    G->>G: Verify token and boundary policies
    Note over G,ID: JWKS/keys can be cached and refreshed
    G->>G: Rate limit + admission control
    G->>S: Forward request + trusted identity context
    S->>S: Business authorization + processing
    S-->>G: 201 / 202 / business error
    G-->>C: Response per API contract
~~~

This is a conceptual diagram; filter ordering does not have to be identical across every gateway. Some checks may happen before route resolution; determining quota keys often requires verifying the caller first so self-declared headers are not trusted.

### 3.1. Dividing Work by Layer

**Network/edge:** Blocks invalid connections, handles TLS, limits request sizes and traffic sources.

**Gateway:** Verifies callers, selects routes, applies quotas, timeouts, and headers.

**Backend:** Checks business permissions and invariants, executes business logic, and writes to the authoritative data owner.

**Downstream:** Other services called by the backend per contract with their own authn/authz and policies depending on the trust model.

### 3.2. Why Not Allow Everything at the Gateway Alone?

The gateway knows a request targets `/orders/O-101` and the token contains subject `C-7` and scope `orders:read`. However, permission to view **order O-101** may depend on:

- Who owns the order?
- Which organization does the order belong to?
- Does the user have an authorized customer support role?
- Is the order in a viewable state?
- Are there sensitive data or contractual access policies?

The Order Service owns these facts, so it must enforce **object-level authorization** at the domain boundary. Validating a token and broad scopes at the gateway is not enough to conclude every order can be read.

## 4. Authentication and Authorization Are Two Different Steps

### 4.1. Authentication: Who Is Calling?

Authentication verifies evidence to bind a request to a trusted identity per policy.

Examples:

- A JWT access token signed by an IdP;
- An opaque bearer token verified via an appropriate mechanism;
- An API key identifying a client/application;
- mTLS proving the identity of a workload or certificate-holding partner;
- A session cookie backed by system-managed session state;
- An HMAC webhook signature with timestamp/nonce;
- Combined credentials when policies require more than one factor.

### 4.2. Authorization: What Is the Caller Allowed to Do?

Authorization decides whether a caller has permission to execute an **operation on a resource in the current context**.

Levels:

- **Endpoint-level:** Does the token have scope `orders:write` to call `POST /orders`?
- **Resource-level:** Is the user allowed to view `orderId` O-101?
- **Tenant-level:** Does the request match the right organization/tenant?
- **Attribute-based:** Are state, role, region, or sensitive-data conditions satisfied?
- **Service-to-service:** Is the Order workload permitted to call Payment Authorize?
- **Business invariant:** Can a `SHIPPED` order be cancelled under business rules?

### 4.3. Sensible Enforcement Boundaries

| Decision | Gateway | Service |
|---|---|---|
| Does the token have a valid signature? | Usually checked at the edge | May re-verify or trust verified identity over a trusted channel |
| Are issuer/audience/expiry valid? | Yes | Depends on zero-trust posture and sensitivity |
| Does the caller have the required public scope? | Can check early | Can also verify per policy |
| Does the order belong to the current user? | Usually lacks data | **Order must decide** |
| Does a refund exceed the limit? | Should not decide | **Payment/Refund domain decides** |
| Can the tenant call this route? | Can block coarsely | Domain still checks resource permissions |
| Can funds be transferred from account A? | Should not assume | Service owning the account/transaction |
| Did the client exceed its request quota? | Should limit at the edge | Service may have dependency-specific quotas |

**Centralized authentication does not eliminate service authorization.** A secure API avoids the fallacy of "passing the gateway grants full access."

## 5. Token-Based Authentication: OAuth 2.0, OIDC, and JWT

### 5.1. Roles of OAuth 2.0 and OpenID Connect

**OAuth 2.0** is an authorization framework that typically helps clients obtain access tokens to access protected resources. **OpenID Connect (OIDC)** adds an identity/login layer where an ID token conveys authentication details to the client.

An important distinction:

- **Access token:** Used to call resource servers/APIs according to audience/scope and token semantics.
- **ID token:** Used by clients to confirm a login event under OIDC; should not be used by default in place of an access token when calling backend APIs.

The gateway must accept credentials specifically intended for the API, not merely because a token happens to be formatted as a JWT.

### 5.2. What a Gateway Must Check on a JWT

For signed JWT access tokens, typically verify:

1. **Token structure** is valid and within size limits.
2. **Signing algorithm** is in a configured allowlist; do not trust the token's self-declared `alg`.
3. **Signature** is valid against a trusted key and the expected algorithm.
4. **Issuer (`iss`)** matches the configured authority.
5. **Audience (`aud`)** includes the target API/resource server.
6. **Expiration (`exp`)** has not passed; **not-before (`nbf`)** if present and applicable.
7. **Token type/usage** is appropriate if the issuer issues multiple token types.
8. **Scopes/claims** match API contract semantics; do not treat every claim as unrestricted permission.
9. **Key selection** via `kid`/JWKS is controlled, not fetched from an untrusted URL or key embedded in the token.
10. **Clock skew and key rotation** are handled within explicit bounds.
11. **Revocation/compromise policy** aligns with token type and lifetime.
12. **Identity propagation** uses only verified data; never trust external identity headers.

A JWT is a container for claims, not a **confidential encryption mechanism** by default. Standard JWT payloads can be decoded and read by anyone holding the token, even though the signature prevents tampering. Avoid embedding unnecessary sensitive data.

### 5.3. JWKS and Key Rotation

An IdP may publish public keys via a JWKS endpoint. The gateway caches keys and refreshes them per policy. When the issuer rotates keys:

- The gateway must fetch the new key fast enough to verify valid tokens;
- Avoid fetching JWKS on **every request**, which creates network dependencies and DDoS risks;
- Handle unknown `kid`, cache misses, and fetch rate limits;
- Never trust an arbitrary URI inside the token to download an unknown key;
- When JWKS/IdP is temporarily unavailable, define caching, freshness, and fail-open/fail-closed policies based on sensitivity.

**Real-world issue:** A gateway verifies signatures successfully but forgets to check `aud`. An access token issued for another API may then be wrongly accepted. Checking issuer and audience is foundational to the trust boundary.

### 5.4. Opaque Tokens

An access token can be an opaque string carrying no readable claims. The gateway or resource server must validate it via an IdP-supported mechanism (such as introspection) or a token validation service.

The advantage is easier centralized token status checking by design; the trade-off is a runtime dependency on the validation system. If caching is used, decide TTL and revocation impact.

Do not assume all access tokens are JWTs or that all tokens can be verified offline.

### 5.5. API Keys

API keys are convenient for identifying an application/partner and attaching quotas, but they do not inherently carry an **end user's** identity. Store keys securely, rotate them, restrict scopes, avoid logging keys, and revoke them if leaked.

API keys in query strings easily end up in logs, analytics, and referrers; choose a specified and protected transport channel. For sensitive endpoints, an API key alone may be insufficient for authentication/authorization.

### 5.6. mTLS and Service Identity

mTLS enables two workloads to mutually authenticate via certificates within a trust domain. The gateway can authenticate upstreams or calling services, but it must check certificate identity and authorization policies—not just "TLS handshake succeeded."

A partner connecting over mTLS may still require permissions tied to a business account and rate quotas; mTLS proves identity, not blanket permission for every operation.

## 6. Identity Headers: Be Especially Careful About Spoofing

Suppose the gateway verifies an access token and adds:

~~~http
X-Authenticated-User: C-7
X-Tenant-Id: TENANT-2
X-Caller-Scope: orders:read
~~~

If the backend trusts these headers and an Internet client can either send them directly or the gateway fails to strip them before adding its own, an attacker can **impersonate** another user.

### 6.1. Protection Principles

1. **Never expose the backend directly to the public** if it trusts gateway-generated identity headers.
2. The gateway must **strip/overwrite** caller-supplied identity headers, never "add only if absent."
3. The backend must verify requests arrive through a **trusted channel**, such as mTLS between gateway and backend, network policies, and proper access controls.
4. Do not allow other proxies to inject unverified identity claims.
5. Avoid generic headers like `X-User-Id` without a well-defined trust boundary.
6. When multiple gateways/proxies are chained, define which layer is authorized to produce and consume each identity header.
7. User/Tenant headers are only context; the backend must still check permissions on business resources.

### 6.2. Two Common Models

**Model A — Forward access token:** The gateway checks the token first; the backend also checks the token or validates according to the trust model. Preserves original claims easily, but requires validators/configs across many services and careful scope/audience handling.

**Model B — Token exchange / signed identity context:** The gateway exchanges external credentials for an internal token or authenticated context with narrow audience/scope. Reduces exposure of external tokens across services, but requires a token issuer/verifier and clear lifecycle.

Neither model is universally right. Choose based on zero-trust posture, sensitivity, IdP architecture, operability, and audit requirements.

### 6.3. X-Forwarded-For / Forwarded

Gateways typically manage client IP chains in headers like `Forwarded` or `X-Forwarded-For`. If IPs are used for rate limiting or auditing, define the **trusted proxy chain**. Never trust IP values injected by an Internet client, as an attacker can spoof a different IP per request to evade quotas.

### 6.4. Avoid Turning the Gateway into a Confused Deputy

The gateway has permission to call backends, while callers do not necessarily have permission to invoke every backend function. If the gateway uses a high-privilege credential to call all services without carrying caller identity and permission context, a misconfigured route can bypass authorization.

Separate **gateway permission to call upstream** from **end-user/partner permission to request an operation**, especially for Payment, Admin, or sensitive data.

## 7. Routing: From Public API to Logical Service

A gateway can route based on multiple signals:

- **Host:** `api.example.test` vs. `partner.example.test`;
- **Path:** `/api/orders/**` to Order, `/api/products/**` to Catalog;
- **HTTP method:** GET and POST can have different policies;
- **API version:** `/v1` or version headers per contract;
- **Verified headers:** e.g., cohort/canary or tenant extracted from token;
- **Geography/region:** only when aligned with data policies;
- **Traffic weight:** canary/blue-green;
- **API product/quota tier:** partners or app groups with distinct policies.

### 7.1. Illustrative Route Table

| Public route | Method | Auth policy | Logical upstream | Rate policy |
|---|---|---|---|---|
| `/api/products/**` | GET | May be public for certain data | catalog | 100 req/s/IP, bounded burst |
| `/api/orders` | POST | User access token + scope | order | 10 req/min/user + global |
| `/api/orders/{id}` | GET | Valid token; resource permission in Order | order | 100 req/min/user |
| `/api/payments/**` | POST | Matching token + high security requirements | payment | Per-user/tenant + concurrency |
| `/api/partner/orders` | POST | Partner credentials | order-partner-adapter | Per-partner contract |
| `/api/admin/**` | ALL | Admin authentication | admin | Strict policy and audit |

**Rate values are illustrative only**, not default recommendations. Actual limits require measuring capacity, cost, and expectations for each route.

### 7.2. Precedence and Route Conflicts

Suppose the gateway has:

~~~text
/api/orders/**
/api/orders/admin/**
/api/**
~~~

If route matching precedence is unclear, a broader route can capture admin requests and bypass strict policies. You must:

- Define explicit specificity/priority;
- Test route matching for every method/path;
- Enforce a default **deny if no valid route matches**;
- Prevent fallback routes from accidentally proxying to all internal services;
- Avoid overly broad regexes that are easy to bypass;
- Standardize handling of path encoding, case sensitivity, and slashes;
- Validate every gateway config version before deployment.

**Route matching is not authorization.** A request matching `/api/admin` does not mean the caller has admin rights; proper policy guards are required.

### 7.3. Hostname and Path Rewriting

The gateway may receive `/api/orders/O-101` and rewrite it to `/orders/O-101` for the backend. However, inconsistent rewriting can cause:

- Backends generating broken redirect links;
- Signature/canonical request mismatches because the path changed;
- Clients seeing 404 even when the external route exists;
- Wrong cache keys when two paths map to the same resource;
- Services misreading `Host`/`X-Forwarded-Prefix`.

Rewriting is part of the API contract. Document public paths, upstream paths, host forwarding, trailing slashes, query handling, and encoding semantics.

### 7.4. Service Discovery Behind Routes

Routes should point to **logical services**, not hard-coded Pod IPs:

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway"]
    G -->|"/api/orders"| S["Service DNS / Registry"]
    S --> L["LB / Service VIP"]
    L --> O1["Order Pod 1"]
    L --> O2["Order Pod 2"]
~~~

When Order scales from 2 to 8 Pods, the gateway does not need to change public routes. Discovery and the data plane update the endpoint set. Still, the gateway may hold old connections or cache DNS, so manage TTLs, pool lifecycles, and draining.

### 7.5. Routing to Incompatible Versions

During a rollout, v1 and v2 run side by side. The gateway can send 5% of traffic to canary v2. However, if v2 breaks compatibility with old clients, weighted routing alone will not fix it. Proper API versioning, contract tests, and migration plans are required.

## 8. Canary, Blue-Green, and Tenant-Aware Routing

### 8.1. Weighted Canary

Example:

~~~text
order-v1  → 95% requests
order-v2  →  5% requests
~~~

Weights are distribution targets, not a strict guarantee of 5% on small sample sizes. Sticky connections, retries, per-route traffic, or L4 load balancing can shift observed ratios away from configured weights.

Monitor canary error rates, p95/p99 latency, business metrics, and response compatibility—not just HTTP 200/500 counts.

### 8.2. Tenant Routing

Some systems route by tenant to dedicated regions/clusters. Tenant ID must come from **authenticated identity** or a trusted mapping, never a self-declared `X-Tenant-Id` header.

Mistakes can be severe:

- A user in tenant A gets routed to tenant B's data;
- A tenant with region-A residency requirements has requests routed to region B;
- Shared caches lack tenant isolation;
- A fallback rule when tenant mapping fails routes to the wrong default backend.

**Tenant routing does not replace tenant isolation in the backend/database.** Backends must enforce domain authorization along every path.

### 8.3. Blue-Green and Rollback

The gateway can shift traffic between a blue deployment and a new deployment. Routing rollback shifts traffic fast, but **does not automatically roll back** DB migrations, event schemas, or committed side effects. Apply expand–migrate–contract, compatibility windows, and business error handling plans.

### 8.4. Shadow Traffic

Some proxies can mirror a copy of requests to an experimental backend. This is useful for measuring read-only behavior, but dangerous if **Payment, Order creation, or Email** executes side effects. Never mirror state-mutating requests unless side effects are guaranteed harmless and explicitly permitted.

## 9. Rate Limiting at the API Gateway

Rate limiting prevents callers from sending requests faster than policy allows. Goals may include:

- Protecting CPU, memory, connection pools, and backend capacity;
- Preventing one customer from starving others;
- Curbing bots/scraping and abusive behavior;
- Enforcing contractual API quotas;
- Protecting expensive routes;
- Reducing retry storm risks;
- Stabilizing latency/SLOs under high load.

**Rate limiting is not a defense against all DDoS attacks** and does not replace a WAF, anti-bot protection, CDN/edge capacity, or network mitigation. Floods of connections can saturate resources before requests even reach gateway quota filters.

### 9.1. Choosing Rate-Limit Keys

| Key | Advantage | Risk |
|---|---|---|
| Source IP | Useful for public unauthenticated endpoints | Shared NAT IPs, proxy chains, IPv6 rotation, spoofed forwarded headers |
| Authenticated user ID | Per-user fairness | One user with many clients, compromised accounts |
| API key / client ID | Useful for partners/applications | One key shared by many users; requires rotation |
| Tenant / organization | Protects resources per customer | Noisy user within the same tenant; differing workload costs |
| Route / API operation | Separates heavy/light operations | Route cardinality and config complexity |
| Global capacity | Keeps overall backend within capacity | Needs fairness so small tenants aren't starved |
| User + route | Granular quotas | Increases bucket count and state overhead |
| Credential + IP | Helps abuse control | Risks accidentally blocking legitimate users behind NAT |

Systems typically combine **multiple limits**: e.g., public IP limits before auth, user/tenant limits after auth, and global concurrency limits near upstreams.

### 9.2. Verification Order and Quota Keys

An unauthenticated request must not self-declare a user ID or tenant ID to gain privileged quotas. The gateway must verify identity before applying claim-based quotas, while optionally applying very early network-source limits to defend against pre-auth floods.

Two-tier design:

~~~text
Layer 1: Edge/IP coarse limits, payload size, connection controls
   ↓
Layer 2: Credential verification
   ↓
Layer 3: Per-client/per-user/per-tenant limits
   ↓
Layer 4: Route cost/concurrency limits
   ↓
Backend
~~~

Every layer must define its trust source and coordinate to avoid unexpected double-counting.

## 10. Rate Limiting Algorithms

### 10.1. Fixed Window

For example, 100 requests per minute per user. Each minute window has a counter.

**Pros:** Easy to implement and monitor.  
**Cons:** Sending 100 requests at the end of one minute and 100 at the start of the next produces a 200-request burst in a very short period without exceeding 100 in either minute.

Suitable for coarse quotas; may not adequately protect a dependency with low burst tolerance.

### 10.2. Sliding Window

Counts or estimates requests over the trailing 60 seconds rather than separate calendar windows.

**Pros:** Smooths boundary bursts and enforces quotas more evenly.  
**Cons:** Requires state or approximation algorithms with associated cost. Exact sliding logs consume more memory than approximate counters.

### 10.3. Token Bucket

A bucket has:

- A refill rate of **r tokens/second**;
- A maximum capacity of **B tokens**;
- Each request consumes tokens according to its cost;
- Insufficient tokens result in rejection or delay per policy.

For example, **r = 20 req/s, B = 40** at 1 token/request: a caller can burst up to roughly 40 requests when full, then sustain 20/s on average. Bucket size must align with downstream burst capacity.

Pseudocode:

~~~text
state:
    refillRate = 20 tokens/s
    capacity = 40 tokens
    tokens = 40
    lastUpdated = monotonicNow()

onRequest(cost):
    elapsed = max(0, monotonicNow() - lastUpdated)
    tokens = min(capacity, tokens + elapsed * refillRate)
    lastUpdated = monotonicNow()

    if tokens >= cost:
        tokens -= cost
        admit()
    else:
        rejectOrDelayAccordingToContract()
~~~

This illustrates the concept, not production code. With multiple gateway replicas, you must decide on per-instance vs. global state, atomicity, and clock behavior.

### 10.4. Leaky Bucket / Traffic Shaping

A bounded buffer can smooth outbound traffic to a steady pace. Useful when upstreams/providers cannot tolerate high bursts.

Drawback: queued requests suffer increased latency, tie up connections, or become useless once deadlines expire. **Never create unbounded queues at the gateway** to pretend traffic isn't being dropped.

### 10.5. Concurrency Limiting

Instead of counting requests/s, limits the number of in-flight requests to a backend. For example, Payment only allows 20 concurrent authorizations based on real capacity.

**Rate and concurrency differ:** If 20 requests take 100 ms, far more req/s can be served than if each takes 5 seconds. When a dependency slows down, concurrency fills up quickly, and the gateway needs admission control/timeouts instead of holding thousands of requests in memory.

### 10.6. Cost-Weighted Quotas

Not all operations cost the same:

- Cached `GET /products`: light;
- Multi-filter search: moderate;
- `POST /reports/export`: heavy;
- Multipart upload: consumes bandwidth/storage;
- Payment authorization: involves external quotas/risk;
- Deep GraphQL queries: can trigger N+1 backend calls.

One request can be charged multiple cost units depending on operation type. Pure request-count quotas may fail to protect a backend if one route is hundreds of times heavier than another.

### 10.7. Adaptive Rate Limiting

The system can reduce intake when upstream p95 latency climbs, 429/503s spike, queue age exceeds SLO, or pools saturate, and gradually ramp back up upon recovery.

Requires:

- **Hysteresis** to avoid rapid oscillation;
- Ensuring the controller does not raise limits merely due to a backlog when the dependency is saturated;
- A fallback policy when metrics are missing;
- Safe minimum/maximum bounds;
- Clear public throttling signals to clients.

A poorly tuned adaptive controller can oscillate overload worse than the original traffic spike.

## 11. Distributed Rate Limiting Across Multiple Gateway Replicas

An API Gateway typically runs multiple replicas for scale and HA. With 5 replicas, if each independently allows 100 req/s, total throughput can reach roughly 500 req/s, aside from uneven distribution. If the contract promises 100 req/s **system-wide**, a global quota mechanism or cross-node budget allocation is needed.

### 11.1. State Models

| Model | Advantages | Trade-offs |
|---|---|---|
| Local counter/token bucket | Fast, few dependencies | Cannot guarantee global limits as replicas change |
| Shared datastore (e.g., Redis) | Centralizes quotas per key, evenly enforced | Adds latency/dependency; needs atomic ops and HA |
| Distributed quota service | Dedicated policy engine, can serve multiple gateways | Adds control/data-path dependency and ops complexity |
| Token leasing / per-instance allocation | Fewer calls to shared state | Can overshoot/undershoot quota and skew under uneven load |
| Edge/CDN + gateway limits | Stops some abuse early | Two layers need consistent configs/keys to avoid false positives |

### 11.2. Quota Atomicity and Consistency

If two gateway nodes read a counter and increment it non-atomically, quotas can be exceeded. With Redis or another datastore, use **atomic** operations or distributed algorithms with clear semantics.

Do not assume Redis guarantees exact quotas during network partitions or failovers. Define acceptable error margins, latency budgets, synchronization behavior, and store-unavailability policies.

### 11.3. Fail-Open vs. Fail-Closed

When the quota store fails, what should the gateway do?

- **Fail-open:** Allow requests through with a fallback safeguard; preserves availability but risks exceeding quotas and causing overload.
- **Fail-closed:** Reject requests when quotas cannot be verified; protects the system but reduces availability even for valid clients.
- **Degraded mode:** Apply conservative local limits, simple protective thresholds, or restrict to a subset of endpoints.

The choice depends on the route. Lightweight public reads may use a different fallback than payments, token issuance, or bulk uploads. Document it in an ADR and test failover.

### 11.4. Key Cardinality and State Cost

Rate limiting by IP + user + tenant + route can create huge numbers of buckets. TTL/counter cleanup and memory pressure matter. Prevent untrusted clients from generating unbounded keys via arbitrary headers. Normalize key names and cap their length.

## 12. 429 and 503: Responses When the System Cannot Accept More Traffic

### 12.1. 429 Too Many Requests

Typically appropriate when a caller exceeds a rate/quota policy.

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 30

{
  "code": "RATE_LIMITED",
  "message": "Request rate exceeds the allowed quota",
  "retryAfterSeconds": 30,
  "correlationId": "req-7fc1"
}
~~~

**`Retry-After`** can be a delay in seconds or an HTTP-date per protocol. Clients need to understand limiting rules and apply backoff/jitter instead of retrying immediately. When providing rate-limit headers, keep format and semantics consistent, and do not promise an exact reset time if the algorithm cannot guarantee it.

### 12.2. 503 Service Unavailable

Appropriate when the backend or gateway lacks capacity or is under maintenance, rather than the caller exceeding a personal quota.

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Retry-After: 10

{
  "code": "UPSTREAM_OVERLOADED",
  "message": "Service is temporarily unavailable",
  "correlationId": "req-a18b"
}
~~~

Do not use 429 to mask all runtime failures, and do not use 503 for authorization errors. Keep status semantics consistent with the API contract.

### 12.3. 401 and 403

- **401 Unauthorized:** Indicates valid authentication is required and the token is missing, invalid, or expired; may include `WWW-Authenticate` per scheme.
- **403 Forbidden:** The caller is authenticated or the request is understood, but lacks permission per policy—though security design may intentionally mask the resource with 404 in some cases.
- **404 Not Found:** Route or resource does not exist or is intentionally concealed; do not use casually to hide misconfigurations.
- **400 Bad Request:** Malformed payload/headers, distinct from authentication failures.
- **502/504:** Gateway received an invalid upstream response or timed out along the request path per semantics.

**Distinguish auth errors from rate errors:** An invalid token should not become 429 unless the request also trips an early abuse-protection rule. Backend errors should not be converted by the gateway into 401, which triggers endless token-refresh loops in clients.

### 12.4. Error Contract

Services can use a uniform error format for public APIs: machine-readable code, suitable message, `correlationId`, and publicly safe input-validation details. Never expose stack traces, internal hostnames, database details, access tokens, or sensitive information in responses.

## 13. Rate Limiting Is Not Complete Backpressure

A gateway can cap intake, but downstream layers still need protection:

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway admission"]
    G --> O["Order"]
    O --> B[("Outbox / Broker")]
    B --> P["Payment Worker"]
    P --> X["Payment Provider"]
    X -. "429 / slow" .-> P
    P -. "queue age / saturation" .-> G
~~~

When Payment slows down, `POST /orders` might keep returning 202 and piling work into an unbounded queue. Fixed gateway rate limiting alone may not preserve **completion SLOs**.

Combine:

- **Gateway:** Rate limits, global admissions, per-tenant fairness;
- **Backend:** Business quotas and capacity-aware admission;
- **Broker:** Queue depth/oldest age, retention, publisher throttling;
- **Consumer:** Bounded in-flight, concurrency, delayed retry;
- **External provider:** Respect `Retry-After`, idempotency;
- **Workflow:** `PENDING`/`REVIEW_REQUIRED`/`COMPENSATING` states and failure reconciliation;
- **Observability:** End-to-end completion time, not just gateway p95.

The API Gateway must recognize when "accepting more requests" cannot be fulfilled as promised, even if the gateway itself still has spare CPU.

## 14. Timeouts, Retries, Circuit Breakers, and the Gateway

### 14.1. Overall Deadline

The gateway must bound upstream wait times and respect the request's budget. For example, if a public request has a 2,000 ms deadline and the gateway spends 200 ms on auth/quota/routing, the backend should not be granted a fresh 2 seconds that holds the client past its SLO.

Deadline/timeout context can be propagated via trusted headers or gRPC metadata per contract. User-supplied headers must never extend deadlines beyond server policy.

### 14.2. Retry Policy at the Gateway

Gateways sometimes retry **idempotent reads** on backend connection failures. However, if `POST /orders` may have committed and the response was lost, retrying without clear idempotency keys/semantics can create duplicate orders.

Principles:

1. Retry only well-defined transient errors.
2. Enforce a **retry budget** and max attempts;
3. Reuse the exact same idempotency key for the logical operation;
4. Do not retry once the deadline has expired;
5. Apply backoff + jitter where appropriate;
6. Prevent client, gateway, SDK, and service from multiplying retries uncoordinatedly;
7. Record attempt counts and selected backends in traces;
8. For payments/side effects with unknown outcomes, query/reconcile instead of blindly retrying with a new key.

### 14.3. Circuit Breaker and Outlier Detection

The gateway can temporarily avoid a failing upstream or fail fast when a backend is overloaded. However, if all Order pods share a downed database, ejecting all endpoints merely makes the gateway return "no healthy upstream"; it does not fix the DB outage.

Monitor **backend-level errors/latency** and **service-level SLOs**, avoiding feedback loops that cause oscillation. Do not treat caller-caused 4xx errors as evidence of an unhealthy backend.

### 14.4. Timeouts Do Not Equal Rollbacks

If the client times out at the gateway after Payment has committed, the gateway must not default to returning "payment definitely failed" as a business status. When an operation outcome is unknown, idempotency, status queries, or reconciliation are required. API errors should represent uncertainty honestly per contract.

## 15. Caching, Compression, CORS, and Request Transformation

A gateway can do more than auth/routing/rate limiting, but each capability adds coupling and risk.

### 15.1. Caching

`GET /catalog/products` can be cached by TTL and invalidation policy. Caching must account for:

- URL/query/headers forming the cache key;
- User/tenant context and authorization;
- Public vs. private data;
- Acceptable staleness;
- `Cache-Control` and HTTP semantics;
- Interaction with rate limits (requests still reach the gateway on upstream cache hits);
- Never caching payment results or sensitive order data by default.

**Wrongly keyed tenant caches** can leak data across customers even when routing and tokens are valid.

### 15.2. Compression and Payload Size

Compression saves bandwidth at the cost of CPU. Gateways should limit actual body size and guard against decompression bombs, rather than trusting client-supplied `Content-Length` alone. Large uploads require streaming, body limits, and appropriate auth/quotas.

### 15.3. CORS

CORS is a browser policy controlling JavaScript cross-origin access; it **does not replace authentication/authorization** and does not stop non-browser HTTP clients like curl or mobile/server tools. Never configure wildcard origins alongside credentials carelessly.

When the gateway handles `OPTIONS` preflight requests, keep routes and policies consistent so preflight or CORS errors aren't mistaken for backend outages.

### 15.4. Request Transformation

Gateways can normalize headers, rewrite paths, or inject correlation IDs. Heavy business data mapping, merging N backend responses, and owning workflow state generally belong in a BFF/composition service or a clearly owned domain service.

**Principle:** Place logic in the gateway only when it is cross-cutting and backed by appropriate release and compatibility-testing policies.

## 16. API Gateway and Backend For Frontend

A mobile app may need a compact response while a web app needs many fields. If the gateway starts calling Catalog, Order, Payment, and Recommendation to assemble screen-specific responses, it is acting as a **BFF / composition layer**.

That is not always wrong, but ownership must be separated:

~~~mermaid
flowchart TD
    W["Web Client"] --> G["API Gateway"]
    M["Mobile Client"] --> G
    G --> BW["Web BFF"]
    G --> BM["Mobile BFF"]
    BW --> O["Order"]
    BW --> C["Catalog"]
    BM --> O
    BM --> C
~~~

- Gateway: authentication, routing, quotas, TLS/cross-cutting policies.
- BFF: client-tailored composition and presentation.
- Domain services: business rules and sources of truth.

If the gateway still performs minor composition by design, bound it tightly and avoid turning every UI tweak into a company-wide gateway change.

## 17. Single Point of Failure and HA for API Gateways

The gateway is a logical entry point, not a **single physical process**. If only one gateway instance runs and crashes, all public APIs can go down even while backends remain healthy.

### 17.1. Common HA Model

~~~mermaid
flowchart TB
    C["Clients"] --> EDGE["DNS / Edge LB"]
    EDGE --> G1["Gateway Replica A"]
    EDGE --> G2["Gateway Replica B"]
    EDGE --> G3["Gateway Replica C"]
    G1 --> ORD["Order"]
    G2 --> ORD
    G3 --> ORD
    G1 --> CAT["Catalog"]
    G2 --> CAT
    G3 --> CAT
    CONF[("Config / Policy source")] -.-> G1
    CONF -.-> G2
    CONF -.-> G3
~~~

Distinguish the **data plane** serving requests from the **control/config plane** distributing routes/policies. A temporary config-plane outage should not necessarily halt a data plane holding a valid config, though stale configs become risky when backends change.

### 17.2. Gateway HA Is More Than Multiple Replicas

It also requires:

- HA load balancers/edge;
- Certificate and secret rotation;
- Distributed quota backends or sound fallbacks;
- Safe config rollout mechanisms;
- Health/readiness checks and graceful draining;
- Spare capacity when a replica/zone fails;
- Monitoring bottlenecks in CPU, memory, TLS, connection pools, and policy stores;
- Runbooks for misconfigured routes or auth policies;
- Config rollback strategies measured in minutes.

A **shared quota store** can become a common point of failure even with three gateway replicas. An identity validation endpoint can also trigger cascading failures if called on every request.

### 17.3. Scale-Out and Connection Behavior

TCP-level load balancers distribute connections, not individual requests. HTTP/2 or long-lived connections can skew load across replicas. Monitor connection counts and request counts per gateway replica, not just Pod counts.

### 17.4. Rolling Config Updates

A single route/auth/quota change can affect the entire public API. Never push untested configs to 100% of gateway instances. Steps:

1. Validate syntax/schema and target references;
2. Run policy tests in CI;
3. Canary a portion of gateway traffic/config;
4. Watch auth denials, 4xx/5xx, latency, and rate-limited counts;
5. Roll back quickly on error;
6. Avoid leaving two conflicting policy versions active on the same public contract for long.

## 18. Policy-as-Code, Route Ownership, and Governance

In multi-team organizations, each service owns its business contract, while the gateway is a shared entry point. If every team freely edits a single gateway file without controls, route conflicts or overly permissive rules grow likely.

### 18.1. Ownership Split

| Decision | Suggested Owner |
|---|---|
| Public API naming/version standards | API governance + domain owners |
| Routes to logical services | Domain owner proposes; platform/gateway validates and enforces |
| Token issuer/audience validation | Security/identity + platform |
| Required scopes on endpoints | API/domain owner and security |
| Resource-level authorization | **Domain owner** |
| Per-tenant quotas / product contracts | API platform / product owner |
| Global overload limits | SRE/platform + capacity owners |
| TLS / certificates / secrets | Platform/security |
| Error schemas and tracing | API standards + service teams |
| Canary / rollback | Domain owner with platform release process |
| Incident response | Gateway on-call and corresponding upstream on-call |

### 18.2. Policies Should Be Testable

A gateway configuration should have automated tests covering:

- Path/method routing;
- Public vs. protected endpoints;
- Issuer/audience/token errors;
- Scope/tenant denials;
- Rate-limit keys and quotas;
- Header sanitization;
- CORS;
- Backend timeouts/retries;
- Version migrations;
- No broad default routes exposing private services.

Policy-as-code enables review and change tracking, though a config repo alone does not prove correctness. Staging/canary validation, security reviews, and observability are still necessary.

### 18.3. Avoiding Release Coupling

Deploying a new internal microservice version should not require editing the gateway if the public contract is unchanged. Conversely, public API changes require coordination and compatibility strategies. Prefer stable routes targeting logical services rather than Pod IPs or ephemeral deployment names.

## 19. Multi-Tenant Protection and Fairness

A SaaS platform serves multiple tenants:

~~~text
TENANT-A: 20 users, moderate load
TENANT-B: 2,000 users, large batch jobs
TENANT-C: 5 users, critical payments
~~~

With only a global quota, TENANT-B can consume most capacity, degrading latency for TENANT-C. The gateway can enforce:

- Per-tenant requests/s;
- Per-user requests/s within a tenant;
- Global route cost/concurrency limits;
- Reservations for critical workloads;
- Weighted fairness by published service plan;
- Separate backend queues or pools if needed.

Do not rely solely on gateway tenant quotas to stop noisy neighbors at the DB. If one tenant sends very expensive queries, 10 req/s can load the system more than 100 req/s from another tenant. Measure per-operation cost and enforce resource isolation at the service/data layer.

### 19.1. Tenant ID Must Be Authenticated

Never trust a client-set `X-Tenant-Id: TENANT-C` to borrow another customer's quota. Verified tokens can supply tenant context, while backends must verify that the accessed data actually belongs to that tenant.

### 19.2. User Permissions Within a Tenant

A valid token for TENANT-A does not grant read access to every order in TENANT-A. Domain authorization distinguishes admins, staff, buyers, and resource owners. The gateway enforces boundary policies, not business permission systems.

### 19.3. Fair Quotas Under Shared NAT

Overly tight public-IP limits can block thousands of legitimate users behind a NAT or corporate proxy. Apply coarse IP limits for anonymous abuse; after authentication, rely on user/tenant/client IDs for primary fairness. When using IPs, trust only proxy chains explicitly configured as trusted.

## 20. A Conceptual Gateway Configuration

Technologies such as NGINX, Envoy, Kong, Spring Cloud Gateway, or cloud services each have their own syntax. The following is **pseudoconfiguration** illustrating separation of concerns, not meant to be run verbatim:

~~~yaml
gateway:
  publicHost: api.example.test

  authentication:
    acceptedSchemes:
      - bearer-access-token
    trustedIssuer: https://identity.example.test
    audience: commerce-api
    jwks:
      cache: enabled
      refreshOnUnknownKeyId: bounded
    stripUntrustedIdentityHeaders: true

  defaults:
    tlsRequired: true
    requestBodyMaxBytes: 1048576
    requestTimeoutMs: 2500
    rejectUnmatchedRoutes: true
    correlationId: generated-if-absent-and-sanitized

  routes:
    - id: catalog-read
      match:
        path: /api/products/**
        methods: [GET]
      upstreamService: catalog
      access: public-read
      limits:
        ip:
          ratePerSecond: 100
          burst: 200

    - id: create-order
      match:
        path: /api/orders
        methods: [POST]
      upstreamService: order
      access:
        requiredScope: orders:write
      limits:
        user:
          perMinute: 10
        tenant:
          perMinute: 1000
        globalConcurrency: 100

    - id: payment-operations
      match:
        path: /api/payments/**
        methods: [POST]
      upstreamService: payment
      access:
        requiredScope: payments:write
      limits:
        user:
          perMinute: 5
        tenant:
          perMinute: 100
      retries:
        automaticForNonIdempotentRequests: false

  upstreamSecurity:
    verifyServiceIdentity: true
    trustedNetworkPath: required

  observability:
    logRequestId: true
    recordRouteLatency: true
    recordRateLimitedCount: true
    redactSecrets: true
~~~

### 20.1. Meaning of the Configuration

- Public entry point enforces TLS, request size, and deadlines;
- Authentication checks tokens against issuer/audience;
- Untrusted identity headers are stripped;
- Distinct routes exist for public GETs, Order POSTs, and Payment POSTs;
- Quotas match each route and identity key;
- Non-idempotent Payment POSTs are not automatically retried;
- Upstream service identities are verified;
- Logs/metrics support investigation.

### 20.2. What the Pseudoconfig Does Not Solve

- Permission to view a specific Order still resides in Order;
- Idempotency keys and state machines belong to business services;
- Sources of truth for Tenants, User permissions, and subscriptions need clear owners;
- Which datastore/quota service backs the distributed limiter;
- Key rotation, JWKS failures, TLS policies;
- Cost-based rate limits for expensive operations;
- Circuit breakers/health discovery and rollouts;
- WAF/CDN DDoS mitigation in front of the gateway.

Do not mistake an illustrative config for a production-hardened deployment.

## 21. Walkthrough of a Complete Request

Suppose user `C-7` wants to create an order:

~~~http
POST /api/orders
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: checkout-C7-cart42-v1

{
  "customerId": "C-7",
  "items": [{"sku": "SKU-8", "quantity": 2}]
}
~~~

Processing path:

1. Edge terminates TLS and applies baseline network/security policies.
2. Gateway matches route `POST /api/orders`.
3. Gateway validates access token for issuer/audience/expiry/signature.
4. Gateway checks scope `orders:write` and identifies user/tenant.
5. Gateway uses **trusted identity** as the quota key, checking user (10 req/min) and tenant limits.
6. Gateway verifies available upstream capacity/concurrency for Order.
7. Gateway strips client-sent identity headers and forwards verified context over a trusted channel.
8. Order verifies **whether `customerId` C-7 belongs to or is authorized for the caller**, validates payload and business invariants.
9. Order writes a `PENDING` record and outbox entry in a transaction if processed asynchronously.
10. Order returns a response per contract; the gateway relays it to the client, preserving semantics.

Example result:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/orders/O-101

{
  "orderId": "O-101",
  "status": "PENDING",
  "statusUrl": "/api/orders/O-101",
  "correlationId": "req-d77f"
}
~~~

The gateway must not conclude `OrderConfirmed` merely because the backend returned 202. This marks **accepted**, not the final result after Inventory/Payment.

### 21.1. If the Token Is Expired

The gateway returns 401 per scheme/contract without forwarding to Order. The client uses its valid refresh flow per authorization design rather than infinitely retrying the broken token.

### 21.2. If the Token Is Valid but Lacks Scope

The gateway may return 403. If the gateway lets it pass because route policy is coarse, Order must still enforce its API/business permissions. Avoid returning 401 for every error, which causes refresh-token loops.

### 21.3. If the User Exceeds Quota

The gateway returns 429 with `Retry-After` per policy without calling Order. The client throttles automatic retries and shows appropriate UI feedback.

### 21.4. If the Order Backend Is Slow

The gateway enforces its overall deadline and returns an appropriate gateway error if no result arrives. However, if Order already committed `PENDING`, the client retries with the same idempotency key and polls operation status—never blindly creating a new order after a timeout.

## 22. Difference Between Rate Limiting and Anti-Abuse Authentication

A bot sends 10,000 requests/second using a stolen valid token. Authentication **succeeds** because the token is technically valid. Rate limiting can reduce load, but additional controls are needed:

- Anomaly pattern detection;
- Token revocation / short-lived tokens per policy;
- Per-user/per-client quotas;
- Device/risk signals if supported;
- IP/network reputation per policy;
- Auditing and incident response;
- Step-up authentication for sensitive operations.

Conversely, rate limiting does not make a forged token valid. Each layer has its own purpose and must be tested independently.

### 22.1. Preventing Brute-Force and Enumeration

Login, password reset, OTP verification, and account lookup endpoints are heavily targeted. Quotas can be applied by account, IP, device, and risk context. However, overly strict per-account rate limits can be exploited by attackers to lock out legitimate users (denial of service). Design fair limits and responses that avoid revealing whether an account exists unnecessarily.

### 22.2. Avoiding Sensitive Differences in Errors

If `GET /users/email@example.test` returns 404 for nonexistent accounts and 403 for existing accounts without permission, responses can enable enumeration. Align security semantics to the use case rather than collapsing everything into 500.

## 23. Observability for the API Gateway

To confirm the gateway protects and routes accurately, measure at least three dimensions: **traffic and performance**, **security policies**, and **upstream health**.

### 23.1. Technical Metrics

| Metric | Purpose |
|---|---|
| Requests/s by route/method | Understand incoming load and API paths |
| Gateway latency p50/p95/p99 | Latency at the gateway, excluding downstream work if measured separately |
| Upstream latency p95/p99 | Separate gateway overhead from backend slowness |
| 2xx/4xx/5xx by route | Detect API, auth, quota, and upstream failures |
| Authentication failures | Invalid/expired/issuer/audience mismatches by category without logging tokens |
| Authorization denials | Scope/endpoint policies and permission failures |
| Rate-limited count | 429 frequency by route/tier and false positive rates |
| Upstream connect/reset/timeout | Distinguish network vs. application errors |
| Retry count and attempts/request | Detect amplification |
| Connection pool / concurrency | Diagnose saturation |
| Routing distribution | Canary/zone/region backend traffic |
| Config rollout version | Correlate incidents with policy changes |
| JWKS / quota store availability | Are shared dependencies affecting requests? |
| Cache hit ratio (if used) | Cache effectiveness and upstream impact |
| Request/response sizes | Bandwidth quotas and payload abuse |

### 23.2. Structured Logs

Example:

~~~text
timestamp=2026-11-11T12:00:00Z
correlationId=req-a12
routeId=create-order
method=POST
pathTemplate=/api/orders
principalType=user
tenantKeyHash=t-9bd
authDecision=ALLOW
quotaDecision=ALLOW
upstreamService=order
upstreamStatus=202
gatewayLatencyMs=13
upstreamLatencyMs=84
attempts=1
~~~

Never log raw access tokens, cookies, API keys, payment card data, or unnecessary PII. Avoid raw `userId`/`tenantId` as high-cardinality metric labels; protected identifiers can appear in logs/traces for investigation while metrics aggregate by route/tier.

### 23.3. Distributed Tracing

Traces should show spans:

~~~text
Client
  → Gateway: authenticate
  → Gateway: rate limit
  → Gateway: route
  → Order: create order
  → Order: persist PENDING/outbox
~~~

If Order subsequently sends an async command to Inventory, trace/correlation must continue via message context or appropriate span links; the gateway seeing only the initial request does not prove the entire workflow succeeded.

### 23.4. Layered SLOs

**Gateway SLO:** Requests are routed and policies enforced properly; edge overhead and entry-point availability.

**Service SLO:** Order/Payment process business logic accurately and timely.

**Business completion SLO:** From client order creation to `CONFIRMED`/`REJECTED` per commitment.

If the gateway returns 202 in 30 ms while Payment has a huge backlog, good gateway performance does not equal a good ordering experience.

## 24. Security and Policy Testing for API Gateways

### 24.1. Authentication Cases

1. No token on a protected route;
2. Expired token;
3. Not-yet-valid token (`nbf`);
4. Wrong issuer token;
5. Wrong audience token even with a valid signature;
6. Token using a disallowed algorithm;
7. Unknown `kid` or refreshing JWKS cache;
8. Revoked token under the supported model;
9. Invalid or rotated API key;
10. mTLS identity outside the allowlist;
11. Spoofed identity headers sent by the client;
12. Access token swapped with an ID token used out of context.

### 24.2. Authorization Cases

1. User with `orders:read` scope calls `POST /orders`;
2. User with `orders:read` scope calls `GET` on someone else's order;
3. Tenant A tries using Tenant B's identifiers;
4. Service account authorized for Catalog tries calling Payment;
5. Anonymous caller hits a public route;
6. Admin route accidentally matched by a broader route rule;
7. Backend called directly, bypassing the gateway;
8. Gateway passing overly broad internal credentials for an unprivileged caller.

### 24.3. Routing Cases

1. `GET /api/products/123` reaches Catalog;
2. `POST /api/orders` reaches Order;
3. `/api/orders/admin` reaches only the guarded admin route;
4. Unusual path encoding or slashes do not bypass policies;
5. Nonexistent routes return 404/deny per contract;
6. Unmatched headers/hosts are not routed to a sensitive default service;
7. Canary weights and response contracts hold;
8. Route rollback does not excessively break in-flight requests;
9. Service discovery updates during Pod churn;
10. Tenant routing does not cross environments/regions outside policy.

### 24.4. Rate Limiting Cases

1. Short burst within token bucket capacity;
2. Sustained requests exceeding refill rate;
3. Same user calling from multiple IPs;
4. Multiple users behind a shared NAT;
5. Two gateway replicas processing the same rate-limit key;
6. Redis/quota store outage and failover;
7. `Retry-After` returned with accurate semantics;
8. Interaction between per-user, per-tenant, and global limits;
9. Heavy route respecting concurrency limits;
10. Bot randomizing `X-Forwarded-For` to evade IP quotas;
11. Requests near deadline expiration are not queued indefinitely;
12. Quota config changes/rollbacks do not grant unintended double allowances.

### 24.5. Reliability Cases

1. Gateway replica crashes mid-request;
2. Slow quota store raises p99 latency;
3. JWKS fetch fails with cached vs. expired keys;
4. Order backend returns 503;
5. Payment backend times out after commit;
6. Backend deployment leaves stale connections to old endpoints;
7. DNS resolution failure;
8. All backends unready;
9. An availability zone goes down;
10. High load with both client and gateway retries;
11. Large request body / decompression bomb;
12. Misconfigured gateway routing 10% of traffic wrongly.

Each case needs an **expected outcome**, the client-facing error, and metrics/traces proving no policy bypass occurred.

## 25. Lab Exercise: Designing an API Gateway for E-Commerce

**Context:** Services include Catalog, Order, Inventory, Payment, Customer, and Notification. Web/mobile call public APIs; partners call dedicated endpoints. An Identity Provider issues access tokens. The system runs multiple replicas and experiences peak-hour traffic bursts.

### Step 1 — Design the Boundary

Draw client → gateway → domain services. Separate public and internal traffic. State explicitly whether Inventory/Payment are exposed publicly. If the gateway is the sole entry point, specify how backends verify requests genuinely crossed the trusted boundary.

**Deliverable:** Trust boundary and API exposure diagram.

### Step 2 — Build the Route Table

Include at minimum:

- `GET /api/products/**` → Catalog;
- `POST /api/orders` → Order;
- `GET /api/orders/{id}` → Order;
- `POST /api/payments/**` → Payment (or through Order per contract);
- `GET/PATCH /api/customers/me` → Customer;
- `/api/partner/**` → partner-facing adapter.

Specify methods, authentication, scopes, upstream services, and timeouts. Avoid overlapping routes without explicit priority.

**Deliverable:** Route table with precedence and fallback behavior.

### Step 3 — Design Authentication

Assume IdP-signed JWT tokens. List the fields the gateway must verify; describe JWKS caching/key rotation. Distinguish access tokens from ID tokens. Decide whether backends receive forwarded tokens or internal identity contexts and why.

**Deliverable:** Authentication flow and policy for unknown issuers/audiences.

### Step 4 — Authorization

Clarify:

- `orders:write` scope checked at the gateway;
- User editing only their own order checked at Order;
- Payment refunds checked against Payment policies;
- Tenant ID derived from trusted sources;
- Backends do not trust self-declared `X-User-Id`.

**Deliverable:** Endpoint-level and resource-level authorization matrix.

### Step 5 — Choose Rate Policies

Define three limit tiers:

1. Anonymous GETs by IP;
2. Authenticated POSTs by user and tenant;
3. Global concurrency matched to downstream capacity.

Describe token buckets with refill rates and bursts; define 429 on quota exceedance and 503 on upstream overload per contract. Determine global limiter state across three gateway replicas.

**Deliverable:** Policy table and fail-open/fail-closed decision when the quota store fails.

### Step 6 — Design Failure Handling

Simulate:

- Expired user token;
- Missing scope;
- Spoofed identity header;
- Misrouted request from overlapping paths;
- Valid token reading another user's order;
- Payment timeout after side effect;
- Redis quota store outage;
- Gateway replica restart;
- Order scaling changing Pod IPs.

**Deliverable:** Error/status table, retry plan, and idempotency handling.

### Step 7 — Load Testing

Drive 100, 500, and 1,000 requests/s with varied Catalog/Order/Payment mixes. Measure gateway CPU, p95/p99, upstream saturation, rate-limited counts, and completion SLOs. Look beyond 429 counts; test false positives for users sharing a NAT.

**Deliverable:** Capacity baseline and overload protection points.

### Step 8 — Write an ADR

Compare:

- Letting clients call multiple services directly;
- Using one gateway for all public APIs;
- Using gateway + client-specific BFFs and regional entry points only when truly needed.

Document business benefits, security, latency overhead, failure modes, policy operations, ownership, and revisit triggers.

**Deliverable:** A reviewable ADR, not just a deployment diagram.

## 26. Architectural Decisions to Record in an ADR

A usable template:

~~~text
Title: Public API Gateway for Commerce Services

Context:
- Client groups and public contracts:
- Domain services and owners:
- Identity Provider and token format:
- Latency/SLO and traffic profile:
- API risk/threat assumptions:
- Multi-tenant/partner requirements:

Decision:
- Gateway deployment model:
- DNS/TLS/edge entry:
- Route ownership and versioning:
- Authentication scheme and issuer/audience policy:
- Identity propagation to services:
- Authorization split between gateway and service:
- Rate-limit keys, algorithms and quota:
- Distributed limiter consistency/failure behavior:
- Timeout, retry and circuit breaker:
- Observability, audit and privacy:
- HA/canary/rollback strategy:

Alternatives:
- No shared gateway:
- Ingress/reverse proxy only:
- Gateway plus BFF:
- Cloud-managed vs self-hosted gateway:

Consequences:
- Positive:
- Negative:
- Operational costs:
- Security risks and mitigations:
- Metrics to validate success:
- Conditions to revisit the decision:
~~~

A useful ADR states explicitly **which option was accepted** and which options were deliberately rejected. Do not pick a technology first and write reasons afterward to match it.

## 27. Common Misconceptions

**1. "Once past the Gateway, backends don't need permission checks."**  
False. The gateway checks identity and coarse policies; backends must enforce resource permissions and owned invariants.

**2. "A valid JWT signature is enough."**  
False. Issuer, audience, expiration, algorithm, and policies are required; access tokens meant for another API must not be accepted.

**3. "The Gateway must handle login/passwords directly."**  
Not by default. An IdP/authorization server specializes in identity; the gateway typically validates already-issued credentials.

**4. "API Gateway and load balancer are the same."**  
Not quite. Load balancing selects backend instances; a gateway also enforces API policies and route contracts.

**5. "A Gateway must always have a single IP/process."**  
False. A logical entry point can be served by multiple replicas via an HA edge/LB.

**6. "IP limits alone guarantee fairness."**  
False. NATs, multi-account users, bots, and varying operation costs make IP-only quotas insufficient.

**7. "429 means the backend is failing."**  
Not necessarily. 429 usually indicates quota/rate limiting; 503 usually indicates unavailability/overload per contract.

**8. "Enabling rate limits solves DDoS."**  
False. DDoS can saturate the network/edge before reaching the gateway; multi-layer defense is required.

**9. "All retries should be configured at the gateway."**  
False. Retries must respect semantics and idempotency; POSTs with side effects cannot be retried blindly.

**10. "Getting 202 from Order means the order succeeded."**  
False. 202 usually means accepted; final status is decided by the business workflow.

**11. "mTLS alone handles user authorization."**  
False. mTLS proves workload identity; user/resource authorization is a separate step.

**12. "The Gateway is the right place for all shared logic."**  
False. Overlapping domain rules belong in their proper bounded contexts; technical sharing does not equal business commonality.

**13. "All private services can share a self-declared auth header."**  
False. Verify header provenance and trust boundaries to prevent spoofing and confused-deputy attacks.

**14. "A shared route prefix won't cause bugs."**  
False. Path overlaps, method matching, encoding, and route priorities can accidentally expose wrong APIs.

**15. "Adding gateway replicas solves every bottleneck."**  
False. Quota stores, IdPs, upstream DBs, and external providers can still be bottlenecks.

**16. "A 5% canary route is safe for all POSTs."**  
False. Compatibility, idempotency, and business error tracking are required; shadow traffic with side effects is even more dangerous.

**17. "The Gateway should log as much as possible."**  
False. Tokens, cookies, payment data, and PII can leak; apply redaction and audit access controls.

**18. "CORS protects APIs from all invalid callers."**  
False. CORS is a browser-enforced control; it does not replace auth or block CLI/server clients.

**19. "Per-tenant quotas at the gateway guarantee data isolation."**  
False. Backends and databases must still enforce strict data boundaries.

**20. "Configs that pass CI don't need canary/rollback."**  
False. Syntactically valid configs can still hold broken routes or security policies and cause widespread outages.

## 28. Review Questions

1. What benefits does an API Gateway provide compared to web/mobile calling each service directly?
2. How do a gateway, reverse proxy, load balancer, ingress, WAF, and service mesh differ?
3. When should BFF logic be separated from the gateway?
4. How does authentication differ from authorization?
5. Why must a token with a valid signature but the wrong audience still be rejected?
6. How do access tokens and ID tokens differ in intended use?
7. What operational risks come with JWKS caching and key rotation?
8. Why should client-sent `X-Authenticated-User` values never be trusted?
9. When a backend is accessed directly bypassing the gateway, which controls can be bypassed?
10. Why is the `orders:read` scope insufficient to read someone else's Order?
11. What route-overlap risks arise when routing by hostname/path/header?
12. How does a gateway support canary/blue-green rollouts, and why does contract compatibility still matter?
13. Does an API Gateway need to know every Pod's IP?
14. How does a token bucket differ from a fixed window in handling bursts?
15. What does a concurrency limiter protect against differently from a requests-per-second limiter?
16. With five gateway replicas, how can a per-instance 100/s rate limit break a global limit?
17. When a Redis quota store fails, what are the pros/cons of fail-open vs. fail-closed?
18. When should an API return 429 vs. 503?
19. Why shouldn't `Retry-After` cause millions of clients to retry simultaneously?
20. If the gateway retries `POST Payment` after a timeout, what consequences can occur?
21. Gateway p95 is low, yet orders take 10 minutes to confirm; which KPI is being missed?
22. Does rate limiting replace a WAF and edge anti-DDoS protection?
23. When many users share a NAT, how can IP-based quotas cause false positives?
24. Why must tenant headers come from verified identity?
25. Which identifiers should a gateway log, and what must never be logged?
26. Do CORS rules protect an API from non-browser HTTP clients?
27. Why is a single-process gateway an HA risk?
28. When issuer/JWKS is unavailable, what fail-behavior options exist?
29. How do you distinguish gateway authentication errors from upstream authorization errors?
30. Why can enabling gateway caching leak data across tenants if the cache key is wrong?
31. How can an admin route sharing a prefix with a public route lead to a bypass?
32. When service discovery returns stale endpoints, what errors must the gateway handle?
33. What rollout and rollback strategy should be used for a gateway policy change?
34. When can GET requests be cached, and why shouldn't Payment POSTs be arbitrarily retried or mirrored?
35. Which metrics would you measure to prove a gateway adds value without becoming a bottleneck?

## 29. Implementation Checklist

- [ ] Public API contracts are defined, along with which services must not be called directly.
- [ ] The gateway is a logical entry point with HA, not dependent on a single process.
- [ ] Route map specifies clear host/path/method, explicit priority, and default deny.
- [ ] Upstreams point to logical services/discovery, not hard-coded instance IPs.
- [ ] Version/canary/rollback processes preserve contracts.
- [ ] Tokens are verified for signature, issuer, audience, time, and appropriate usage.
- [ ] JWKS/key rotation and IdP-failure policies are designed.
- [ ] Access tokens and ID tokens are never conflated.
- [ ] Untrusted identity headers are stripped/overwritten at the edge.
- [ ] Gateway–backend communication uses a trusted channel and appropriate workload authentication.
- [ ] Backends still enforce resource-level and tenant-level authorization.
- [ ] Per-IP coarse, per-user, per-tenant, route-cost, and global limits are evaluated.
- [ ] Distributed quotas have clear semantics and failure policies.
- [ ] 401, 403, 404, 429, 503 are used meaningfully; errors leak no internal details.
- [ ] `Retry-After` is designed to avoid retry storms.
- [ ] Rate limiting coordinates with backend admission control/backpressure when needed.
- [ ] Timeouts, retries, circuit breakers, and idempotency prevent duplicate side effects.
- [ ] CORS, payload limits, cache keys, and response headers match the trust model.
- [ ] Business rules, payment states, or direct DB writes are kept out of the gateway.
- [ ] Gateway/upstream metrics, structured logs, traces, and secret redaction are in place.
- [ ] Tests cover route overlaps, header spoofing, wrong issuer/audience, and data isolation.
- [ ] Tests cover bursts, multi-replica global quotas, quota store outages, and upstream timeouts.
- [ ] Canary/rollback exists for gateway configurations with clear ownership/approvals.
- [ ] SLOs are measured at the gateway, backends, and end-to-end business outcomes.
- [ ] ADRs record trade-offs, operating costs, threat models, and revisit conditions.

**Conclusion:** An API Gateway provides a consistent place to **verify boundary identity, route public APIs to logical services, and enforce traffic limits by policy**. It reduces client coupling, centralizes defenses, and improves operations. However, a gateway cannot replace **service-level business authorization, idempotency, consistency, recovery mechanisms, or downstream capacity protection**. Sound design clearly separates responsibilities, keeps policies testable, deploys the gateway with HA, and monitors user outcomes across the entire system.
