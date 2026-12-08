# Distinguishing API Gateway, Ingress, Load Balancer, and Service Mesh

## 1. Goal and Context

A microservices application may involve an API Gateway, Kubernetes Ingress, load balancers, and a service mesh all at once. Each of these components can forward HTTP traffic, check backend health, balance load, or apply certain security policies. That overlap naturally raises the question: **how do their responsibilities differ, can they replace one another, and when should they be combined?**

This is a question of **network and operational responsibility boundaries**, not merely product selection. One architecture may let a single component cover multiple roles; another separates roles due to distinct security, scale, or team ownership requirements. There is no rule saying "every microservices system needs all four components."

Lesson objectives:

- Understand the core role and responsibility scope of each component.
- Distinguish **north–south** traffic (clients entering/leaving the system) from **east–west** traffic (communication between services).
- Recognize that an API Gateway focuses on API contracts and consumer experience; ingress focuses on cluster workload entry; load balancers focus on traffic distribution; and a service mesh focuses on service-to-service communication.
- Identify overlapping capabilities: TLS, routing, health checks, authentication, rate limiting, retries, and observability.
- Design request paths without excessive hops or conflicting policies.
- Select fitting architectures for small apps, public API systems, and multi-cluster microservices environments.

Throughout the examples, we use a commerce system with **Checkout**, **Catalog**, **Inventory**, **Payment**, and **Notification** services. Sample domains, addresses, thresholds, and configs should be replaced with real values in production.

## 2. Quick Comparison of the Four Roles

| Component | Core Question | Typical Responsibilities | Common Scope |
|---|---|---|---|
| **Load balancer (LB)** | Among multiple healthy backends, where should traffic go? | Distributing connections/requests, health checks, failover, sometimes TLS termination | Network L4 or application L7; edge and internal |
| **Ingress** | How does external traffic enter workloads inside a cluster? | HTTP(S) entry point, host/path routing, TLS, exposing Services | Primarily north–south into Kubernetes |
| **API Gateway** | Which capabilities can API consumers access under what contracts and policies? | API routing, authN/authZ integration, quotas, throttling, versioning, request transformation, aggregation | API-facing edge; public, partner, or internal |
| **Service mesh** | How do workloads communicate securely and reliably with one another? | mTLS, service identity, traffic policies, telemetry, retries/timeouts where appropriate | Primarily east–west between workloads; can support ingress/egress |

**Do not treat this table as mutually exclusive feature lists.** An API Gateway can load-balance; an ingress controller is often an L7 reverse proxy/LB; a service mesh includes gateways for external traffic. The clearest distinction lies in **intent, policy ownership, and the level of interface managed**.

Examples:

- When you only need to split 10,000 requests across four healthy instances, the focus is **load balancing**.
- When you need to route `api.example.com/orders` to Kubernetes Service `orders-api`, the focus is **ingress**.
- When you need to authenticate partner apps, enforce API-key quotas, maintain v1/v2 contracts, and aggregate data, the focus is an **API Gateway**.
- When Checkout calls Inventory and needs workload identity, mTLS, telemetry, and uniform timeout policies, the focus is a **service mesh**.

## 3. North–South and East–West: Looking at the Request Path

### 3.1. North–South Traffic

Traffic crossing the system boundary between external clients and internal services, typically traversing DNS, CDN, WAF, LB, gateway, or ingress.

~~~text
Browser / Mobile / Partner
           |
         DNS/CDN
           |
      External LB
           |
   Edge/API Gateway
           |
   Kubernetes ingress
           |
       Checkout
~~~

This path is **one possibility**, not mandatory. In practice, an edge gateway can serve directly as the ingress, or an ingress controller may cover all gateway needs, eliminating extra hops.

### 3.2. East–West Traffic

Communication between workloads inside the system:

~~~text
Checkout  ---> Inventory
    |
    +----> Pricing
    |
    +----> Payment
~~~

These calls can use service discovery, Kubernetes Services, DNS, direct RPC, mesh proxies, or ambient data planes. A service mesh enforces consistent policies across workload communication. Not all east–west calls should pass through a central gateway; doing so creates bottlenecks and single points of failure.

### 3.3. Overlapping Boundaries

A **mesh ingress gateway** is still a north–south entry point. An **API Gateway** can run inside Kubernetes exposed via a `LoadBalancer` Service. An **Ingress controller** can integrate OAuth or rate limiting if supported.

Therefore, ask first:

1. Who owns protecting **API contracts and consumers**?
2. Who owns bringing traffic into the **application cluster**?
3. Who owns distributing traffic across **instances**?
4. Who owns consistent **service-to-service** policies?
5. Which roles are already well covered, and which remain missing?

## 4. Load Balancer: Distributing Traffic

A **load balancer** receives traffic and picks one backend from a pool of eligible targets, aiming for even distribution, availability, and efficient resource usage.

### 4.1. Layer 4 vs. Layer 7

| Type | Information Used to Pick Backends | Typical Capabilities | Limitations to Note |
|---|---|---|---|
| **L4 (TCP/UDP)** | IP addresses, ports, connections, transport attributes | Connection forwarding, TCP/UDP stream balancing, high throughput | Does not natively inspect URLs, HTTP headers, or JSON |
| **L7 (HTTP/gRPC)** | Host, path, method, headers, cookies, HTTP state | API routing, stickiness, TLS termination, HTTP inspection/control | Adds application-layer parsing and protocol awareness |

L4 vs. L7 depends on goals. An L7 LB may share capabilities with an ingress or API gateway, yet does not automatically provide full API contract lifecycle, developer portals, subscriptions, or tenant policies.

### 4.2. Common Algorithms

- **Round-robin:** rotates across backends; fits roughly equal backend capacity.
- **Least connections / least outstanding requests:** favors backends with fewer active connections/requests depending on algorithm.
- **Weighted balancing:** assigns weights by capacity or canary rollout.
- **Consistent hashing:** maps keys like session/tenant relatively stably to backends; understand rebalancing impacts on topology changes.
- **Latency/health-aware:** considers health, delay, or load if supported by the platform.

No single algorithm is always best. Weighted round-robin does not guarantee 5% of **users** hit a canary: it sends roughly 5% of **requests**. Keeping a fixed user cohort requires stickiness or deterministic assignment.

### 4.3. Health Checks and Failover

A load balancer should send requests only to eligible backends. Distinguish health checks:

- **Liveness:** is the process still running?
- **Readiness:** is the instance ready to receive traffic?
- **Dependency health:** does it have connections/access to core data stores required for operations?

An instance may pass health checks yet fail business operations because its database pool is exhausted. Conversely, deep health checks can trigger cascading failures if a minor dependency blips. Match check depth to resilience design.

### 4.4. What a Load Balancer Does Not Replace

A plain LB does not by default handle:

- Product-based API subscriptions/quotas.
- Partner API contract lifecycle management.
- Tenant and business authorization.
- Service-to-service mTLS with distinct workload identities.
- Idempotency when calling Payment.
- End-to-end workflow data consistency.

An LB product may bundle some of these features; evaluate **actual requirement fit**, not marketing labels.

## 5. Ingress: Cluster Application Entry Point

In Kubernetes, **Ingress** is an API resource describing how external HTTP(S) traffic routes to Kubernetes Services. The **Ingress controller** reads Ingress resources and configures the data plane/proxy serving traffic.

### 5.1. An Ingress Resource Does Not Process Requests by Itself

~~~text
Kubernetes Ingress resource
  host: api.example.com
  /orders -> orders-service
  /catalog -> catalog-service
             |
             v
Ingress controller
  (e.g., NGINX-, HAProxy-, or Envoy-based controller)
             |
             v
Running reverse proxy / data plane
             |
             v
Kubernetes Service -> Pods
~~~

**Declaring Ingress YAML alone does not make traffic flow** without a matching Ingress controller, public IP provisioning, DNS/TLS setup, and healthy Service/Pod targets.

### 5.2. Kubernetes Ingress Example

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: commerce-ingress
  namespace: commerce
spec:
  ingressClassName: example-controller
  tls:
    - hosts:
        - api.example.com
      secretName: api-example-tls
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /orders
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 8080
          - path: /catalog
            pathType: Prefix
            backend:
              service:
                name: catalog-api
                port:
                  number: 8080
~~~

This is an **illustrative config**. `ingressClassName` must match a deployed controller; Services, TLS Secrets, DNS, and networking must be properly configured. Annotations and extensions vary by controller—never assume features from Controller A exist in Controller B.

Standard Ingress focuses on host/path routing and TLS. It does not natively provide full enterprise API management. If you need OAuth2, partner app quotas, transformations, or a developer portal, verify whether your controller integrates them or deploy a dedicated API Gateway.

### 5.3. Ingress vs. Kubernetes Service Type `LoadBalancer`

They are not synonymous:

- **Service type `LoadBalancer`:** typically requests an infra endpoint/load balancer to expose **a single Service**, with details depending on cloud/controller. It does not natively manage complex HTTP host/path rules.
- **Ingress:** defines HTTP(S) routing to **multiple Services**, usually handled by an ingress controller exposed via one endpoint or `LoadBalancer` Service.
- **`ClusterIP` Service:** provides a stable internal access point to a Pod set, supporting Kubernetes/network-level load distribution.

A simple app exposing one TCP service may only need a `LoadBalancer` Service, no Ingress. A cluster with 20 web services typically uses one ingress controller across many hosts/paths.

## 6. Kubernetes Gateway API and the Term "Gateway"

The word **Gateway** in Kubernetes Gateway API is easily confused with the product concept **API Gateway**. The two can intersect, yet are not identical.

Kubernetes **Gateway API** defines resources like `GatewayClass`, `Gateway`, and `HTTPRoute`, enabling clearer role separation for traffic, listeners, and routing than traditional Ingress in many scenarios.

Illustrative `HTTPRoute`:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-route
  namespace: commerce
spec:
  parentRefs:
    - name: public-gateway
      namespace: platform
  hostnames:
    - api.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /v1/orders
      backendRefs:
        - name: orders-api
          port: 8080
~~~

Running this requires a matching `Gateway`/`GatewayClass`, a supporting controller, configured listeners, route-attachment permissions from the `commerce` namespace, backend Services, and related policies. Do not treat `HTTPRoute` alone as provisioning full infrastructure.

**Key distinctions:**

- **Gateway API:** Kubernetes networking/traffic resource specification.
- **API Gateway:** role or product managing API consumers and contracts—typically auth, quotas, versioning, policies, and analytics.
- A controller implementing Gateway API may also offer advanced API Gateway capabilities.
- Adopting Gateway API does not automatically provide a developer portal, subscriptions, tenant authorization, or API product lifecycle.

## 7. API Gateway: Policy and API Contract Gatekeeper

An **API Gateway** sits between API consumers and backend capabilities. It provides a governed API facade, conceals internal topology, and enforces shared policies consistently.

### 7.1. Common Responsibilities

1. **API intake:** hostnames, TLS termination, routing by operation/path/version or client.
2. **Authentication:** OIDC/OAuth2, API keys, and mTLS integration for matching clients.
3. **Access policies:** verifying boundary scopes/claims and querying authorization services when needed.
4. **Rate limiting, quotas, and throttling:** per client, application, tenant, route, or API product.
5. **Request/response transformation:** format conversion, headers, version adapters, or error normalization when needed.
6. **API versioning and lifecycle:** running v1/v2 side-by-side, deprecation policies, protecting legacy consumers.
7. **API aggregation / BFF:** combining multiple service responses for client UX, within bounded complexity.
8. **Boundary observability:** request volume, latency, status, consumer/API analytics, trace propagation.
9. **Edge policies:** payload caps, CORS, WAF integration, IP restrictions, or schema validation per platform.
10. **API discovery / documentation:** some products offer catalogs, developer portals, API keys, and partner onboarding.

Not every API Gateway includes all features; check your product and configuration. Conversely, having a feature available does not mean turning everything on.

### 7.2. Gateway Role Example

~~~text
Mobile App                 Partner Client
     |                            |
     +------------+---------------+
                  |
            API Gateway
                  |
        AuthN, quota, API version
                  |
       +----------+----------+
       |          |          |
    Catalog     Checkout   Customer
       |          |          |
     Data and business logic owned per service
~~~

Examples:

- Mobile uses an OIDC token to call `GET /v1/products`.
- Partners hold a 100 requests/second quota on specific APIs.
- Legacy clients keep calling `/v1/orders` during a transition window.
- Gateway selects contract-compatible backend pools and captures analytics.

Still, **the gateway must not be the sole enforcer of business permissions**. Checkout must still verify whether the caller/tenant is allowed to view an order or trigger payment. A route misconfiguration or internal call path must never unlock unauthorized data access.

### 7.3. Gateways Can Act as BFFs, Yet Should Not Hold Domain Logic

**Backend for Frontend (BFF)** is an API layer tailored to one client class (mobile/web), such as bundling cart, promotions, and stock into one response.

~~~text
Mobile client
    |
Mobile BFF / API layer
    |
    +--> Cart
    +--> Pricing
    +--> Inventory
~~~

A BFF may sit behind the API Gateway or deploy as its own service. Never turn gateway config into a place handling transactions, verifying balances, computing complex taxes, or owning business state. Those rules and invariants belong in domain-owning services.

When a gateway endpoint calls multiple backends sequentially, monitor **end-to-end latency, deadline propagation, partial failures, and timeouts**. Aggregation helps clients, yet increases coupling and bottleneck risks.

### 7.4. When Is an API Gateway Unnecessary?

With one internal web app, a few routes, one consumer class, and edge policies already covered by an ingress controller, adding a separate API Gateway may simply add hops, latency, cost, and another config surface. Base decisions on real API management needs, not "microservices must have a gateway."

## 8. Service Mesh: Governing Service-to-Service Communication

A **service mesh** manages workload-to-workload communication via shared policies, usually split into a **data plane** (proxies or traffic-handling layer) and a **control plane** (distributing configs, identity, policies, and topology).

Mesh implementations may run a **sidecar proxy** beside each Pod, or sidecarless designs such as node-level proxies / ambient data planes depending on the product. Never equate a service mesh strictly with "every Pod must have an Envoy sidecar."

### 8.1. Typical Capabilities

- **Workload identity and mTLS:** authenticating workload identities and encrypting service-to-service traffic.
- **Traffic policies:** subset/release routing, timeouts, retries, outlier detection, circuit breaking, or load balancing where supported.
- **Observability:** HTTP/gRPC telemetry, metrics, tracing integration, and service topology graphs.
- **Authorization policies:** allowing/denying workload A from calling workload B using verified identities and attributes.
- **East–west canaries:** shifting traffic across backend versions.
- **Egress controls:** governing outbound traffic leaving the system to external dependencies, depending on deployment.

Although a mesh standardizes many policies, it **does not replace domain authorization**. mTLS proving "caller is workload Checkout" does not permit "Checkout accessing another tenant's order." Business-level authorization must still reside in the authoritative service.

### 8.2. Traffic Flow Through a Mesh

~~~text
Checkout application
        |
   Local data plane
        |
    mTLS + policy
        |
   Remote data plane
        |
Inventory application
~~~

The mesh discovers destinations and handles workload identity without requiring apps to implement mTLS per service pair. Yet applications still must handle **idempotency, transactions, business errors, `UNKNOWN` post-timeout states, and business permissions**.

### 8.3. Control Plane and Data Plane

- **Control plane:** defines policies, compiles configs, issues certificates/identities, or integrates with identity infrastructure per mesh design.
- **Data plane:** executes connections, routing, mTLS, selected retries/timeouts, and emits telemetry.

The control plane need not sit on the live per-request path. In many designs, the data plane keeps running with its last known config if the control plane temporarily drops. Still, verify exact continuity, certificate-renewal bounds, and endpoint-update behavior for your specific product and failure modes.

### 8.4. Mesh and Ingress Can Intersect

Many meshes provide an **ingress gateway** for external traffic and/or an **egress gateway** for outbound traffic. A mesh ingress gateway can terminate external TLS, initiate internal mTLS, or apply identity policies. That does not automatically turn every mesh setup into a complete **API management portal**.

If a mesh ingress gateway already covers required rate limits, auth, and routing, a separate API Gateway may be redundant. Conversely, APIs serving thousands of partners often benefit from a dedicated API Gateway in front of the mesh for API lifecycle and consumer management.

## 9. Security Responsibilities: Which Layer Checks What?

Security often fails when multiple layers exist and each assumes another layer checked.

| Requirement | Typical Appropriate Layer | What Should Never Be Assumed |
|---|---|---|
| TLS from client to edge | CDN/LB/Ingress/API Gateway depending on topology | External TLS automatically encrypts internal hops |
| OAuth/OIDC token verification | API Gateway and/or backend | Valid token signature alone grants read access to all data |
| Application API keys/quotas | API Gateway | API keys prove end-user identity |
| Service-to-service mTLS | Service mesh or equivalent app/infra layer | mTLS alone enforces business authorization |
| Tenant/order ownership | Data-owning backend service | Valid route alone implies authorized access |
| WAF / bot filtering | Edge/CDN/WAF integration | WAF replaces input validation and business rules |
| CORS | Edge/Gateway/backend per web contract | CORS acts as a server authorization mechanism |
| Rate limiting | Gateway, mesh, backend by protection scope | One rate-limit layer protects every bottleneck |

### 9.1. Edge Trust Chain

When passing internal headers such as `X-User-Id`, `X-Tenant-Id`, or `X-Authenticated-Principal`:

1. Edge must **strip or reject spoofed headers** from clients.
2. Internal context must derive from verified tokens or authenticated identities.
3. Transport to backends must be trustworthy: mTLS, network policies, signed contexts, or token propagation.
4. Backends still enforce business permissions and tenant isolation.
5. Across multiple gateways/ingresses, designate a **single authoritative layer** permitted to mint trusted identity headers.

Never trust client-supplied `X-Forwarded-For`, `X-Forwarded-Proto`, or similar headers without defining a **trusted proxy chain**. These matter for auditing, URL generation, HTTPS redirects, and IP rate limiting.

### 9.2. TLS Termination and Internal Encryption

Topologies vary:

~~~text
Client --TLS--> Edge Gateway --TLS/mTLS--> Service
~~~

Or:

~~~text
Client --TLS--> LB/Ingress --internal HTTP--> Pod
~~~

The second setup may fit risk-assessed environments, yet **lacks end-to-end encryption to the Pod**. Document how every hop is secured, who owns certificates, rotation schedules, and network segmentation policies.

Chaining multiple proxies multiplies TLS termination points, places sensitive payloads may be logged, and risks losing client identity context. Document real data flows instead of vaguely claiming "HTTPS is enabled."

## 10. Where Do Version, Region, and Canary Routing Belong?

Routing duties can be distributed cleanly:

- **API version routing:** typically tied to client contracts at the API Gateway / edge router.
- **Region routing:** typically combines DNS/global LB, gateway, and **data residency policies**.
- **Release canaries:** can run at ingress controller, API Gateway, or mesh, provided releases stay contract-compatible.
- **Stable tenant/user cohorts:** require trusted identity and deterministic assignment; weighted request routing does not stabilize user cohorts on its own.
- **Instance load balancing:** typically handled by LBs, Kubernetes Services, ingress, or mesh data planes within the selected backend pool.

A request can flow through ordered decisions:

~~~text
Authenticated request
       |
API contract version
       |
Allowed region / data residency
       |
Stable cohort / release eligibility
       |
Healthy backend pool
       |
Load balancing among instances
~~~

Once an upper layer selects a backend pool, lower layers must never silently fail over to another region just for latency/health if doing so violates data residency. Publish explicit **precedence, fallback, and fail-closed rules**.

## 11. Retries, Timeouts, and Circuit Breakers: Avoiding Policy Conflicts

API Gateways, ingress controllers, meshes, and HTTP clients can all configure retries and timeouts. Enabling retries at every layer multiplies attempts uncontrollably.

Example:

~~~text
Gateway: up to 3 attempts
Mesh:    up to 3 attempts
Client:  up to 3 attempts

Under adverse conditions, one logical operation can
amplify into many repeated downstream calls.
~~~

This is especially dangerous for POSTs creating Orders, reserving stock, charging payments, or sending emails. **Timeouts never prove side effects did not occur.** Maintain idempotency keys, queryable status, and reconciliation when outcomes are unclear.

Sound policy:

1. Assign a **retry owner layer** per operation type.
2. Distinguish read-only/idempotent calls from side-effecting writes.
3. Propagate **end-to-end deadlines** and compute remaining budgets per hop.
4. Retry only recoverable errors; never blindly retry validation or business conflicts.
5. Bound attempt counts with exponential backoff, jitter, and total load caps.
6. Document which proxies may retry and which strictly timeout/fail fast.
7. Verify exact status codes, methods, streaming bodies, and connection resets each proxy retries.
8. Ensure circuit-breaker fallbacks never violate business invariants.

**Overlapping layers are not always wrong**: a gateway can curb edge overload, a mesh can shield downstreams with circuit breaking, and services can enforce business admission control. What matters is that policies **complement rather than conflict or amplify failures**.

## 12. Example Architecture for an Online Store

Assume Shop runs:

- **Public API** serving web/mobile and partners.
- **Catalog** with heavy read traffic.
- **Checkout** processing orders.
- **Inventory** and **Payment** as internal services.
- Multiple Pods per service on Kubernetes.

A possible architecture:

~~~text
                     Public Internet
                           |
                       DNS / CDN
                           |
                   External Load Balancer
                           |
                API Gateway / Edge Proxy
             (authn, quota, API versioning)
                           |
                Kubernetes workload entry
              (Ingress only if a separate layer is needed)
                           |
                    Checkout Pods
                           |
                Service-to-service mesh
                    /            \
              Inventory        Payment
                 Pods            Pods
~~~

This is not a mandate to deploy every layer. If the API Gateway runs inside Kubernetes, public endpoints can point directly to Gateway Pods via a `LoadBalancer` Service or Gateway API controller—making **a separate Ingress unnecessary**. Alternatively, an enhanced ingress controller might handle all API needs without a separate gateway product.

### 12.1. `GET /v1/products` Request

1. Client resolves DNS and connects to the public endpoint.
2. LB/edge picks a healthy entry point.
3. API Gateway authenticates if required, checks quotas, and routes v1.
4. Ingress or gateway forwards the request to Catalog Service.
5. Internal LB picks a healthy Catalog Pod.
6. Catalog responds; edge layers record metrics and enforce cache contracts.

This read request skips unrelated domain services. If public content caches at a CDN, ensure accurate cache keys, TTLs, and invalidation.

### 12.2. `POST /v1/orders` Request

1. Gateway authenticates consumer, checks payload limits/quotas, propagates trace/deadline.
2. Checkout verifies order-creation rights, idempotency key, and business invariants.
3. Checkout invokes Inventory/Payment via service discovery and traffic policies.
4. Mesh can enforce mTLS, telemetry, and timeouts on east–west calls.
5. Checkout owns workflow state and handles `PENDING`/`UNKNOWN` on downstream timeouts.
6. Gateway relays the contracted outcome without guessing whether payment committed.

**Clear boundaries:** Gateway guards the API entrance, mesh guards workload communication, and Checkout/Payment guard business decisions and data.

## 13. Comparing Architectural Options

| Context | Sensible Starting Option | What to Watch |
|---|---|---|
| One internal web app, few endpoints | LB/Ingress or a capable reverse proxy | TLS, routing, health checks, appropriate auth |
| Multiple services, single team, few consumers | Ingress/controller + backend services | Do you actually need API management or a mesh? |
| Public API for mobile/partners | API Gateway + public endpoint controls | OAuth/API keys, quotas, versioning, analytics, abuse defense |
| Many teams and east–west dependencies | Mesh **if** mTLS/policy/telemetry benefits outweigh cost | Control plane, certificates, proxy overhead, debugging |
| Multi-region with residency constraints | Global LB + tenant/data routing + regional entry points | Data ownership, replication, failover, split-brain |
| Systems needing multi-version canaries | Gateway/Ingress/Mesh where policy lives | Version compatibility, sticky cohorts, data rollbacks |
| Non-HTTP TCP workloads | L4 LB or protocol-aware gateway | HTTP Ingress may not fit |

**Principle of minimalism:** start from actual requirements and topology. Add components only when they solve proven problems and the team can operate them. Every extra proxy adds latency, failure modes, config, cost, certificates, and debugging complexity.

## 14. Detailed Responsibility Comparison Table

| Capability | Load Balancer | Ingress/Controller | API Gateway | Service Mesh |
|---|---|---|---|---|
| Instance load distribution | Core | Usually present | Usually present | Usually present |
| HTTP host/path routing | L7 LB may support | Core | Core | Data-plane dependent |
| Public API products, subscriptions | Not core | Not default | Core when paired with API management | Not core |
| Per-consumer API keys/quotas | Product-dependent | Controller-dependent | Commonly supported | Usually needs integration |
| Edge AuthN/AuthZ | Product-dependent | Controller-dependent | Common focus | Mesh ingress/policy can support |
| East–west workload identity/mTLS | Not core | Not core | Not core | Common focus |
| Canary / weighted traffic | Many L7 LBs support | Controller-dependent | Gateway-dependent | Mesh-dependent |
| Service-to-service retries/timeouts | L7-dependent | Controller-dependent | Edge only | Commonly policy-driven |
| API aggregation / BFF | Not core | Not default | Possible | Not core |
| Traffic telemetry / tracing | Basic level | Basic level | At API boundary | Between workloads |
| Data residency / business authZ | Needs extra policy | Needs extra policy | Integratable | Requires service/domain ownership |

This table reflects **typical roles**, not exhaustive feature matrices. When picking products, verify real capabilities, protocol support, licensing limits, operational burden, and security requirements.

## 15. Common Architectural Mistakes

### 15.1. "Having Kubernetes Ingress Gives Us a Full API Gateway"

Ingress routes by host/path, whereas an API product may need lifecycle management, token policies, quotas, consumer analytics, and versioning. These come from advanced controllers or dedicated gateways, not basic Ingress YAML.

### 15.2. "An API Gateway Replaces a Service Mesh"

A gateway at the API edge does not provide mTLS or workload identity between Checkout and Payment on direct internal calls bypassing the gateway. Evaluate service-to-service security and traffic needs separately.

### 15.3. "A Service Mesh Is a Load Balancer, So We Don't Need an LB"

A mesh balances internal traffic, yet systems still need mechanisms to expose public endpoints and balance incoming external connections into the data plane. Never conflate north–south and east–west needs.

### 15.4. "Every Service Must Have Its Own API Gateway"

One central gateway for everything can bottleneck, yet giving every service its own gateway isn't automatically better. Choose shared edges, domain gateways, or BFFs by team/domain boundaries. Normal service-to-service calls should not detour through a central public gateway unnecessarily.

### 15.5. "More Proxies Mean Stronger Security"

Four chained proxies expand attack surfaces, credential storage points, TLS configs, logging complexity, and latency. Security stems from **sound policies, clear trust boundaries, and testing**—not hop count.

### 15.6. "Authenticated at the Gateway Means Backends Need No Auth Checks"

False for multi-tenancy, order ownership, or financial operations. Gateways check tokens/scopes while backends enforce object-level business permissions.

### 15.7. "Enabling Retries Everywhere Improves Reliability"

Stacked retries inflate load and repeat side effects. Establish retry owners, deadlines, and idempotency.

### 15.8. "Microservices Always Require a Service Mesh"

Smaller systems can use app/proxy mTLS, built-in service discovery, and existing observability. A mesh pays off at scales needing uniform cross-team policies, yet brings deployment and debugging overhead.

### 15.9. "Load Balancers Guarantee Every Request Succeeds"

LBs route around unhealthy backends and spread load; they cannot fix business bugs, bad data, database outages, code errors, or downed external dependencies.

### 15.10. "Kubernetes Gateway API Is an API Gateway Product"

Gateway API is a Kubernetes networking resource model and routing spec. API Gateway products may implement it, yet it does not inherently deliver full API management.

## 16. Essential Operational Perspectives

### 16.1. End-to-End Observability

Measure at minimum:

- **Client-visible latency p50/p95/p99:** time from edge arrival to response.
- **HTTP/gRPC status rates:** 2xx/4xx/5xx and timeout rates.
- **Routing decisions:** chosen backend pools, versions, regions, cohorts.
- **LB active connections / queues / backend health:** spot capacity exhaustion.
- **Gateway auth/rate-limit failures:** distinguish attacks, misconfigs, and false-positive blocks.
- **Mesh upstream errors/retries/mTLS failures:** surface internal comm faults.
- **Service errors/latency:** separate proxy overhead from business processing.
- **Trace context:** link requests across tiers with sensible sampling.
- **SLOs/error budgets:** guide rollout pauses or rollbacks.

Never use user IDs, emails, or tokens as high-cardinality metric labels. Protect detailed logs/traces for authorized investigation.

### 16.2. Preventing Single Points of Failure

An API Gateway, ingress controller, or mesh gateway becomes an SPOF if deployed as one replica or inside one zone. Design redundancy, health checks, and load-driven autoscaling. For mesh control planes, verify behavior when configs stop updating or certificates cannot rotate.

### 16.3. Unified Configuration Governance

Every policy needs a clear **owner**:

| Policy | Suggested Owner | Enforcement Point |
|---|---|---|
| Public API versions and quotas | API/platform team | API Gateway |
| Cluster host/path routing | Platform/Kubernetes team | Ingress / Gateway API |
| Cloud L4/L7 public endpoints | Infrastructure/platform | LB / DNS |
| Workload identity / mTLS | Security/platform | Mesh and identity provider |
| Business authorization | Domain/service team | Service code/policy |
| Payment retry / idempotency | Payment/Checkout domain team | Client contract and service |
| Cross-region data policy | Security/data architecture | Router + data layer |

This table illustrates one division of responsibility. Prevent two independent teams from editing the same rule class without coordination.

### 16.4. Controlled Change Management

Routing and security configs are software. Version-control, peer-review, lint/test, promote across environments, audit, and keep rollback plans ready. A single mistyped route rule can send traffic to incompatible backends or leak data across tenants.

## 17. Phased Adoption Roadmap

### Phase A — Simply Exposing an App

A new internal app with three HTTP endpoints, one team, and few consumers. Start with DNS + LB/Ingress, TLS, readiness probes, logs/metrics, and suitable authentication. Skip a mesh until large-scale mTLS/policy needs appear.

### Phase B — Serving Diverse API Consumers

Once mobile/partners require versioning, quotas, onboarding, and consistent policies, evaluate an API Gateway or matching ingress/controller features. Define API contracts before choosing a product.

### Phase C — Many Service-to-Service Dependencies

When multiple teams must manage east–west mTLS, telemetry, timeouts, access policies, and canaries, evaluate a service mesh. Pilot on one service group and measure CPU/memory cost, latency, debugging complexity, and policy gains before rolling out broadly.

### Phase D — Multi-Region / Compliance

Add global routing, data residency, and regional failover anchored in data ownership. LBs/gateways merely steer paths; replication, primary ownership, RPO/RTO, and consistency must be solved in data and workflow layers.

## 18. Scenario Exercise 1: Which Layer Should You Pick?

**Context:** A company runs an internal admin app on Kubernetes with three HTTP backends. All endpoints share one OIDC provider. There are no partner APIs and no subscription/quota management. Backends rarely call each other.

Answer:

1. Do you need a dedicated API Gateway, or is an ingress controller with auth integration sufficient?
2. Is a service mesh needed from day one? What concrete benefits would justify its cost?
3. What roles do a public LB and an ingress controller play here?
4. When a backend scales from 2 Pods to 8 Pods, which component distributes traffic?
5. Which two metrics would you monitor to confirm the setup meets requirements?

**Hint:** start minimal, separate authentication from authorization, enforce TLS, readiness, and observability. Never add a layer just because its name sounds "standard microservices."

## 19. Scenario Exercise 2: Multi-Service Payment System

**Context:** A system exposes partner APIs backed by Checkout, Inventory, and Payment, requiring per-application quotas. Internal services require mTLS. The team wants retries enabled at the gateway, ingress controller, mesh, and Payment client.

Questions:

1. Which responsibilities fit the API Gateway, ingress/LB, mesh, and Payment code?
2. What dangerous failure can four-layer retries cause on payments?
3. When Checkout times out yet Payment already recorded authorization, how should status be represented and reconciled?
4. Where must workload identity and business permissions be verified?
5. If the Service Mesh control plane fails, what policy should the data plane follow?
6. Which three metrics distinguish edge failures, east–west failures, and Payment domain failures?
7. If the API Gateway runs inside the same cluster behind a `LoadBalancer` Service, is an intermediate ingress controller strictly required?

**Hint:** assign one retry owner, idempotency keys, deadline propagation, queryable transaction state, backend authorization, mTLS, and fail-closed rules where required.

## 20. Practice: Reading Two Diagrams and Spotting Redundancy

**Diagram A:**

~~~text
Internet -> Cloud LB -> Kubernetes Ingress -> Orders Service
~~~

**Diagram B:**

~~~text
Internet -> Cloud LB -> API Gateway -> Ingress Controller
         -> Mesh Ingress Gateway -> Orders Service
         -> Sidecar -> Inventory Sidecar -> Inventory
~~~

Build a table for every hop:

- Where does traffic enter from and forward to?
- Does it translate protocols or terminate TLS?
- Does it authenticate or mint a new identity?
- Does it enforce a distinct policy not already handled upstream?
- Can hops be removed or merged while still meeting requirements?
- If this hop fails, how are requests affected?
- Which trace and log fields must cross this hop?

**Do not assume Diagram B is always wrong:** an org might intentionally place an API Gateway for partner management at the edge and a mesh for east–west traffic. However, stacking two ingresses/gateways both doing host/path routing without distinct policies often signals accidental complexity.

## 21. Sample ADR for Network/API Architecture Decisions

~~~markdown
# ADR: API Gateway, Ingress, Load Balancer, and Service Mesh

## Context
- Client types: internal / mobile / partner:
- Number of services, teams, and deployment environments:
- Traffic types: HTTP, gRPC, TCP, events:
- Latency, availability, security, and compliance SLOs:
- API management requirements:
- East-west mTLS and policy requirements:

## Options
1. LB + Ingress only
2. API Gateway acting as combined entry point
3. Ingress + Service Mesh
4. API Gateway + Mesh (dedicated Ingress only if needed)
5. Consolidated multi-role solution

## Comparison
- Protecting API contracts and consumers:
- Public entry/routing:
- Service discovery / load balancing:
- Workload identity / mTLS:
- Domain authorization:
- Retry/deadline ownership:
- Observability:
- Latency and hop count:
- Operational complexity and cost:
- Failover/rollback and blast radius:

## Decision
- Actual request-path diagram:
- Roles and owners for each layer:
- Prohibited overlapping policies:
- Assumptions and risks:
- Pilot/measurement criteria:
- Review date:
~~~

Use the ADR to document **why choices were made**, not just product names. Two teams both running Kubernetes may rightly pick different network architectures because their API consumers, data constraints, and ops teams differ.

## 22. Pre-Production Checklist

- [ ] North–south and east–west diagrams reflect actual traffic paths.
- [ ] Clear understanding of which component handles public intake, service discovery, and LB.
- [ ] Distinction is clear among Ingress resources, ingress controllers, and `LoadBalancer` Services.
- [ ] Kubernetes Gateway API is not confused with full API Gateway product capabilities.
- [ ] API Gateway has an explicit justification: contracts, quotas, identity, versioning, or aggregation.
- [ ] Service mesh has an explicit justification: east–west workload identity/mTLS, traffic policies, telemetry.
- [ ] TLS termination, certificates, trusted proxy chains, and identity propagation are documented.
- [ ] Backends still enforce domain authorization and tenant ownership.
- [ ] Duplicate retries across layers are disabled unless governed by a coordinated plan.
- [ ] Deadlines and idempotency protect operations with side effects.
- [ ] Canaries/backends preserve contract compatibility; rollbacks do not corrupt data state.
- [ ] Health checks, readiness, capacity, autoscaling, and failover are tested.
- [ ] Metrics/logs/traces pinpoint failures across edge, ingress, mesh, and domain layers.
- [ ] Policies are version-controlled, owned, tested, and rollback-capable.
- [ ] Per-hop cost and latency are measured; layers adding no distinct value are removed.
- [ ] Region/data-residency plans match data topology in multi-region setups.

## 23. Takeaways

**Load balancers** distribute traffic across backends. **Ingress** defines and controls application entry inside a Kubernetes cluster. **API Gateways** govern the consumer-facing API surface, contracts, authentication, and edge policies. **Service meshes** manage workload-to-workload communication—especially mTLS, identity, traffic policies, and telemetry.

These concepts are **not mutually exclusive**: one proxy or controller can fulfill multiple roles. A sound architecture does not maximize component counts—it establishes clear **responsibility boundaries**, protects data and APIs, avoids conflicting policies, maintains end-to-end observability, and keeps operational costs sustainable.
