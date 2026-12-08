# Distinguishing External Traffic from Internal Traffic in Microservices

## 1. Introduction: Two Paths Into the Same System

When a customer opens an online store and places an order, the browser sends a request to a public address such as `https://api.shop.example/orders`. The request traverses network-edge components before reaching the Ordering Service. Ordering Service then calls Inventory, Pricing, and Payment Services, or publishes events to a broker for Notification Service.

All of these connections use the network, yet they differ greatly in caller origin, trust scope, security requirements, routing, and fault tolerance.

- **Inbound external traffic (north–south ingress)**: browsers, mobile apps, partners, or clients outside the managed network zone reaching the system's public endpoints.
- **Internal lateral traffic (east–west)**: services, workers, database clients, and infrastructure components within a service environment communicating with one another.
- **Outbound external traffic (north–south egress)**: services calling payment gateways, shipping carriers, email providers, or third-party APIs.

The terms north–south and east–west are architectural boundary metaphors, **not geographic directions**. A single user request can traverse all three types during processing.

### Learning Objectives

After this lesson, you can:

1. Explain north–south, east–west, ingress, egress, and trust boundaries.
2. Distinguish Public DNS, Load Balancers, Ingress Controllers, API Gateways, Service Discovery, Kubernetes Services, BFFs, and Service Meshes.
3. Diagram request paths from client to internal API, service to service, and service to external provider.
4. Design public/internal endpoints without accidentally exposing data or admin operations.
5. Distinguish user identity, service identity, authentication, and authorization.
6. Apply timeouts, retries, rate limits, observability, and network access policies at the right boundary.
7. Experiment with routing in Kubernetes using ClusterIP, Ingress, and NetworkPolicy.
8. Spot flawed assumptions like “the internal network is trusted by default” or “gRPC is east–west while HTTP is north–south”.

## 2. Defining Traffic Types Clearly

### 2.1. North–south: crossing the system boundary

A user calls a public API:

~~~text
Internet / browser / mobile
             |
             v
       Public DNS
             |
             v
      Edge LB / WAF
             |
             v
        API Gateway
             |
             v
       Order Service
~~~

This is **north–south inbound** traffic. Callers can be anywhere, using devices and software we do not control. The boundary must enforce authentication, authorization, rate limiting, request validation, and input/output data controls.

Another example: Payments Service calls a payment API provided by an external organization over HTTPS. Traffic leaves **outside the boundary** and is therefore treated as egress. Even though it originates from an internal service, the external destination has its own trust, secret, timeout, idempotency, and monitoring requirements.

### 2.2. East–west: between workloads or services

~~~text
Ordering Service ---> Inventory Service
        |
        +-----------> Pricing Service
        |
        +-----------> Payment Service
        |
        +-----------> Message Broker
~~~

This is **east–west** traffic when components reside within a service environment managed under the same internal model. Protocols can be HTTP/JSON, gRPC, TCP, AMQP, Kafka protocol, or database connections.

East–west does not have to stay on a single machine. It can span multiple nodes, availability zones, VPCs, or clusters if topology and trust policies permit. When crossing administrative zones, document the additional trust boundaries.

### 2.3. Ingress, egress, and relative perspective

**Ingress** means traffic entering the boundary under consideration. In Kubernetes, Ingress is also the name of a resource declaring HTTP/HTTPS routing rules to a Service; the two meanings are related but not identical.

**Egress** means traffic leaving the boundary under consideration. There can be egress from a pod to an internal database, or from an entire cluster to the Internet; exact classification depends on the chosen boundary.

For example, a request from namespace `shop` to namespace `finance` is internal at the cluster level yet crosses an organizational/namespace boundary between two teams. Always ask “external to what?” instead of merely slapping on public or private labels.

## 3. Quick Comparison Table

| Criterion | External Client Inbound | Internal Communication |
| --- | --- | --- |
| Typical callers | Browsers, mobile, partners, public API clients | Services, jobs, workers, internal platform |
| Entry point | Public domain, Edge, Ingress, API Gateway | Internal DNS, Service Discovery, service VIP, mesh |
| Caller trust/control | Limited, clients may be untrusted | Org-managed, yet still potentially compromised |
| Identity | User tokens, sessions, API keys, client credentials | Workload identity, mTLS, service tokens, delegated user context |
| Access control | User/tenant/resource/operation | Service-to-service permissions and domain authorization |
| Rate limits | By IP, API key, user, tenant, endpoint | By caller service, concurrency, and dependency quota |
| Resilience | Public timeouts/responses, idempotency, UX | Deadlines, retry budgets, circuit breakers, bulkheads |
| Observability | Edge request rate, WAF, auth, 4xx/5xx, p95 | RPC metrics, dependency spans, broker lag, connection pools |
| Primary risks | Abuse, data leaks, bypass, brute force | Lateral movement, cascading failures, circular dependencies |
| Contract changes | Must support multi-version clients/partners | Compatibility between independently deployed producers/consumers |

This table highlights typical differences, not rigid rules. A partner may use mTLS on a public API, and an internal service still needs user authorization to read a specific order.

## 4. Overview Diagram

~~~mermaid
flowchart TB
    U[Browser / Mobile / Partner] --> E[Public DNS / CDN / WAF / LB]
    E --> G[API Gateway / BFF]
    G --> O[Ordering Service]
    G --> C[Catalog Service]
    O --> I[Inventory Service]
    O --> P[Payment Service]
    O --> B[(Message Broker)]
    B --> N[Notifications Worker]
    P --> X[Egress Proxy / Egress Policy]
    X --> PSP[External Payment Provider]
~~~

In this diagram:

- U → E → G is north–south inbound.
- G → O/C and O → I/P/B are internal requests or messages inside the backend zone.
- B → N is event delivery between broker and consumer.
- P → X → PSP is north–south outbound.

The gateway is usually just one part of the path. It **does not replace** protections in downstream services, nor does it decide business invariants like whether an order can be canceled or an amount refunded.

## 5. Tracing an Order Placement Request

Suppose a customer places ORD-1001:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Customer
    participant G as Public Gateway
    participant O as Ordering
    participant I as Inventory
    participant P as Payments
    participant X as External PSP

    U->>G: HTTPS POST /orders
    G->>G: Verify credential + route + rate limit
    G->>O: Internal createOrder
    O->>O: Verify resource authorization
    O->>O: Persist Order pending
    O->>I: ReserveStock(requestId, orderId)
    I-->>O: Reservation result
    O->>P: StartPayment(operationId, orderId)
    P->>X: HTTPS payment request
    X-->>P: Provider result or timeout
    P-->>O: Payment state or pending
    O-->>G: Order response
    G-->>U: HTTP response
~~~

Differences across hops:

1. **User → Gateway** requires client authentication and public API policies.
2. **Gateway → Ordering** requires a trust chain: the backend must verify the caller is allowed to forward requests, never trusting headers set by external callers.
3. **Ordering → Inventory** is workload-identity communication requiring deadlines, idempotency, and ReserveStock permissions.
4. **Payments → Provider** requires TLS verification, safeguarding provider credentials, idempotency keys, and reconciliation if outcomes are unclear.
5. **Provider → Webhook handler** afterward is another north–south inbound flow, requiring webhook authentication independent of browser sessions.

In practice, payment flows may be asynchronous, returning 202 Accepted and orchestrating via Saga; this diagram illustrates boundaries without requiring holding the HTTP request open until the PSP returns a final result.

## 6. Public Endpoints Are Not Pod Addresses

Example:

~~~text
External:
https://api.shop.example/orders

Internal:
http://order-service.shop.svc.cluster.local:8080
~~~

The public address may route to a Gateway and then to one or more Order instances. The internal address may be provided by a Kubernetes Service forwarding to ready Order pods. These are **two distinct network contracts** even though both serve ordering capabilities.

A `.cluster.local` name is not a firewall. If another pod has network reachability to Order Service, it can attempt to call the API; workload authentication and application-layer authorization are still required.

Conversely, a hostname that looks like `internal-api.example.com` can still become public if DNS, load balancers, or firewalls are misconfigured. Never infer reachability from a domain name alone.

### Why not hard-code Pod IPs?

Pods restart, reschedule, undergo rolling deploys, or scale. IPs and instance counts change while logical service names stay stable. Service Discovery and internal load balancing hide endpoint lists from consumers so Ordering never needs updates when Inventory pod IPs change.

## 7. How Do DNS, Load Balancers, Ingress, and Gateways Differ?

### DNS

DNS maps names to addresses or endpoints. Public DNS and internal DNS have different scopes and resolution rules. DNS **does not authenticate** users or decide authorization to call `POST /orders`.

### Load Balancer

LBs distribute connections or HTTP requests across ready backends. An LB can operate at Layer 4/TCP or Layer 7/HTTP; routing, TLS termination, and health checks vary by type.

### Kubernetes Ingress and Ingress Controller

An Ingress resource declares HTTP/HTTPS host/path rules targeting Kubernetes Services. The Ingress Controller is the implementation enforcing those rules. Writing an Ingress file without a configured controller is usually insufficient to establish an entry path.

### API Gateway

A Gateway is an architectural role at the public/API boundary, potentially providing authentication, quotas, rate limiting, request validation, routing, logging, transformation, versioning, TLS policy, and abuse controls. Not every Gateway supports every feature.

### Backend for Frontend (BFF)

A BFF tailors an interface to web/mobile needs—for example, a checkout endpoint aggregating Catalog, Pricing, and Ordering. A BFF may sit behind or act as a Gateway. Avoid storing cross-service business state inside a BFF just for convenience.

### Service Discovery / Kubernetes Service

Discovery reports which backends currently exist for a logical service. A Kubernetes Service can provide a stable DNS name and select pods via selectors/EndpointSlices. One Kubernetes Service does not automatically equal one business microservice; a logical service can span multiple Deployments or Service objects.

### Service Mesh

A mesh can provide a data plane and policies for internal traffic: mTLS, workload identity, retries, routing, telemetry, and authorization depending on the product. Meshes focus primarily on east–west traffic yet may also include ingress/egress gateways. They do not replace domain authorization.

### Egress Gateway

Used to manage traffic from workloads to external destinations: defining allowed targets, observability, proxy/TLS configs, and access policies. Not mandatory for every system, yet helpful when integrating with many external providers.

## 8. North–South Routing: Host, Path, and Version

A public gateway might route:

~~~text
api.shop.example/api/orders/*   -> Ordering backend
api.shop.example/api/products/* -> Catalog backend
admin.shop.example/*            -> Admin boundary
hooks.shop.example/payments/*   -> Payment webhook handler
~~~

Keep in mind:

- Admin routes require proper auth and network policies; the name `admin` does not make them safe.
- Provider webhooks authenticate differently from browser tokens.
- Version routing must keep public contracts compatible with older clients.
- Browser-supplied headers are not sufficient evidence for privileged routing.
- Gateways should standardize public errors without leaking stack traces, service hostnames, tokens, or internal info in responses.

Never expose internal debug endpoints publicly by adding a convenient rule. An unexpected route can bypass auth or rate-limit policies enforced on the main Gateway.

## 9. East–West Routing and Internal Load Balancing

An internal service may call:

~~~text
inventory-service.shop.svc.cluster.local
payments-service.shop.svc.cluster.local
~~~

Resolvers, Services, proxies, or client load balancers select the backend. Common approaches:

- **Server-side balancing:** client calls a stable proxy, Service VIP, or LB; the network layer chooses an instance.
- **Client-side balancing:** client retrieves the endpoint list from discovery and applies policies like round-robin, depending on library/infrastructure.
- **Mesh balancing:** a managed proxy/data plane routes based on policies and endpoint health.

Do not assume a hostname guarantees even request distribution. gRPC multiplexes HTTP/2 streams over long-lived connections; if that connection binds to one backend via certain LB mechanisms, adding pods will not rebalance traffic automatically. Inspect connection distribution and actual policies.

### Readiness vs. liveness

- **Readiness:** is the backend ready to accept new requests?
- **Liveness:** is the process in a state requiring restart?
- **Startup:** gives slow-starting apps reasonable time before liveness checks kick in.

When an instance fails, load balancers can steer new requests to another instance. However, a request already committed on the failed instance may have lost its response; correctness relies on transactions, idempotency, and reconciliation.

## 10. HTTP, gRPC, and Messaging Can All Be East–West

| Protocol/Integration | Example | Concerns |
| --- | --- | --- |
| HTTP/JSON | Ordering GET Pricing Quote | Contract, timeout, auth, version |
| gRPC | Ordering calls Inventory.ReserveStock | Protobuf, deadline, workload identity, stream lifecycle |
| Message broker | OrderPlaced consumed by Notifications | Message key, redelivery, offset, idempotency |
| Database connection | Order Service queries Order DB | Network, credentials, locks, resource ownership |
| Cache | Service connects to Redis | TTL, HA, data privacy, consistency |
| Object storage | Service fetches invoices | Private endpoint or outbound boundary |
| Provider HTTPS | Payments calls PSP | Egress policy, secrets, timeout, reconciliation |

Protocol **does not dictate** north–south vs. east–west. An HTTP API between two internal services is east–west; a gRPC interface exposed to external partners via a gateway can be north–south.

A Kafka broker might live in another network or cloud: classify based on real topology and trust boundaries, not just because it is called an “internal broker”.

## 11. Securing Public Traffic

When an API is exposed externally, clients may intentionally send malformed inputs, exceed quotas, or try reading other users' resources. Defense layers typically include:

1. TLS for public connections and certificate lifecycle management.
2. Authentication of user/session/token or API client identity.
3. Authorization by user, role, tenant, and individual resource.
4. Rate limits/quotas by account, API key, endpoint, and risk level.
5. Limits on request size, connection counts, and timeouts.
6. Input validation, content types, JSON schemas, and field limits.
7. CORS policies for browsers; CORS is not authorization.
8. CSRF protection if cookie auth is used for state-changing operations.
9. WAF/bot protection when the threat model calls for it.
10. Logging/metrics/tracing that mask credentials and sensitive data.

For example, a valid JWT on `POST /orders` is not enough. Ordering must check that the user is permitted to place orders for the target customer/tenant, lock/verify quoted prices, and prevent duplicate creation on retries.

**Gateway authentication does not exempt domain services from authorization checks.** If internal paths reach the service or a caller is compromised, trusting a self-asserted `X-User-Id` header leads to data exposure.

## 12. Securing East–West Traffic and Zero Default Trust

“Same VPC” or “same Kubernetes cluster” does not prove a caller is permitted to invoke every operation. Workloads can be exploited, misconfigured, or abused for lateral movement.

Evaluate these layers:

- **Network segmentation:** NetworkPolicy, security groups, firewalls/ACLs, service endpoints.
- **Workload identity:** ServiceAccounts, workload certificates, verifiable service tokens.
- **Transport security:** TLS or mTLS where appropriate.
- **Service authorization:** only Ordering may call ReserveStock; only authorized roles may refund.
- **Domain authorization:** which tenant/user owns the Order, and is the operation valid in the current state?
- **Secret isolation:** least-privilege credentials per workload, never sharing one high-privilege API token across all services.
- **Audit:** who invoked sensitive operations and what happened.
- **Observability:** detecting internal auth failures, anomalous traffic, and lateral movement.

### Network authentication and business authorization differ

~~~text
Network:        May Ordering open TCP 8443 to Payments?
Identity:       Is the caller genuinely workload ordering-service?
Service policy: Is Ordering allowed to invoke CreatePayment?
Domain:         Is this amount valid and authorized to execute?
~~~

These four checks must be evaluated separately. mTLS attests workload identity (when configured properly), yet cannot tell you which tenant owns `orderId`.

## 13. Propagating User Identity Across Services

When the Gateway receives user CUS-17's token, two identities matter:

- **End-user identity:** user/tenant/roles verified at the boundary.
- **Workload identity:** the service making the call, e.g., `api-gateway` or `ordering-service`.

A service calling another service “on behalf of the user” needs a trusted **delegation** mechanism: token exchange, signed claims, scoped token propagation with matching audience/scopes, or platform policy. Never assume every service should pass around raw browser tokens like a master key.

Example:

~~~text
User CUS-17 -> Gateway -> Ordering -> Payments

Gateway verifies user token.
Ordering verifies user is permitted to create order.
Payments verifies calling service has permission to create payment.
Payments confirms payment reference belongs to a valid operation.
~~~

Client-supplied headers like `X-User-Id` or `X-Tenant-Id` are untrusted inputs without explicit verification and anti-spoofing. When the gateway forwards verified context, sanitize external headers and maintain a trust boundary between gateway and backend.

## 14. Egress: Outbound Calls to Third Parties

Payment Service calls a PSP, Shipping Service calls a carrier, Notifications calls an email provider. These calls leave self-managed infrastructure.

~~~mermaid
flowchart LR
    P[Payments] --> E[Egress policy / proxy]
    E --> X[PSP API]
    S[Shipping] --> E
    E --> C[Carrier API]
    N[Notifications] --> E
    E --> M[Email API]
~~~

Controls to consider:

- Destination allowlists by domain/IP/port where feasible.
- TLS validation and protection of certificates/trust stores.
- Provider secrets, API keys, token rotation, scopes.
- Provider quotas, rate limits, and billing.
- Timeouts, retry policies, circuit breakers, backoff.
- Idempotency for charges/refunds and side-effecting commands.
- Reconciliation when the provider processed the request yet the client lost the response.
- Data minimization and PII sharing policies.
- Logging, metrics, and alerts on anomalous egress.

### SSRF and untrusted destinations

If a service fetches client-supplied URLs, attackers can pass URLs targeting internal metadata endpoints, admin APIs, or other services—an SSRF risk. Enforce verified destination allowlists, redirect/DNS resolution controls, egress restrictions, and least privilege. A simple hostname regex check is insufficient.

## 15. Inbound Webhooks: Different from Browser Requests

Payments often involve both directions:

~~~text
Payments -> PSP HTTPS API          : outbound egress
PSP -> Webhook Gateway -> Payments : inbound ingress
~~~

Webhooks come from an external provider, **carry no customer browser session**, and require a dedicated trust model:

1. Expose a dedicated webhook endpoint appropriate for the provider.
2. Verify signatures, timestamps, secrets/certificates, or provider-mandated validation.
3. Prevent replays and enforce idempotency via `eventId`/provider transaction ID.
4. Persist payment attempt/correlation in durable storage.
5. Verify provider outcomes before transitioning business state.
6. Never log credentials or sensitive payment payloads.
7. Return appropriate acknowledgments, backed by retry/reconciliation mechanisms.

Even after a customer closes their browser or their session expires, webhooks must still update Payment/Order state per business rules—proof that business state must never depend on browser sessions.

## 16. Timeouts and Deadlines: Do Not Multiply Wait Times Across Hops

A synchronous chain:

~~~text
Browser -> Gateway -> Ordering -> Inventory -> Payments
~~~

If the browser only waits 2 seconds while the gateway waits 5 seconds on Ordering and Ordering waits 10 seconds on each dependency, massive work continues long after the client gave up.

Principles:

- Maintain an end-to-end budget derived from the public API SLO.
- Each hop uses only a portion of remaining time, accounting for network/queue/processing overhead.
- Propagate deadlines where supported by frameworks.
- Cancel unneeded work when safe, without treating cancellation as rollback.
- For long workflows, use `PENDING` states/Sagas instead of holding HTTP requests open.
- If an operation committed yet its response was lost, provide status lookup/reconciliation.

Illustrative example:

~~~text
Public request budget: 2000 ms
Gateway validation:   ~100 ms
Ordering DB work:     ~150 ms
Inventory RPC budget: 400 ms
Remaining time:       for other logic, queue/network/response
External payment:     move async if safe confirmation doesn't fit budget
~~~

These are hypothetical numbers illustrating time budgeting, not production defaults.

### What does 504 mean?

A Gateway returning HTTP 504 because an upstream timed out **does not prove** the Order was not created or Payment was not executed. Retrying `POST /orders` must use a stable idempotency key. For PSPs, a timeout must be treated as **unknown outcome** until checked against financial records.

## 17. Different Retry Policies by Operation

### GET and read operations

An idempotent GET can undergo bounded retries after certain transient errors, using overall deadlines, backoff, and jitter. Still check security errors, validation failures, and business state.

### Commands with side effects

For `CreateOrder`, `ReserveStock`, `ChargePayment`, and `RefundPayment`, retries can duplicate side effects. Required:

- Stable idempotency key per operation.
- Key scoping (tenant, caller, operation type) and payload fingerprinting.
- Atomic persistence/unique constraints so multiple instances cannot execute twice.
- Post-timeout result lookup capability.
- Reconciliation and compensation when operations already executed.
- Key expiry policies aligned with retry lifecycles.

### Retry storms

If the gateway retries 3 times, Ordering retries 3 times, and the Inventory client retries 3 times, attempts multiply unexpectedly. Assign retry responsibility to a specific layer, enforce overall retry budgets, use circuit breakers/concurrency limits, and never retry business errors like insufficient stock.

## 18. Rate Limiting: Edge vs. Internal Differences

### Public rate limiting

An API Gateway typically throttles by API key, user, tenant, route, device, or IP as appropriate. For example, Login needs brute-force protection distinct from `GET /catalog`. Relying purely on IP can block users behind shared NAT or fail against distributed attacks.

### Internal throttling

Between services, limits by caller/workload, concurrent RPCs, queue length, downstream quotas, and retry budgets often matter more than IP. For example, Payments has finite concurrency capacity; Ordering must apply backpressure instead of flooding retries.

Rate limiting protects resources yet **does not replace** domain validation, idempotency, or authorization.

## 19. Designing a Public Gateway Instead of Exposing Every Microservice

If 12 domain services each have their own public LoadBalancer, the organization must manage 12 public doors, leading to inconsistent auth, quotas, logging, TLS, and deprecation.

A common approach:

~~~text
Public Clients
      |
      v
API Gateway / BFF
      |
      +----> Ordering (internal)
      +----> Catalog  (internal)
      +----> Identity (internal)

Ordering -> Inventory (internal discovery)
Ordering -> Payments  (internal discovery)
~~~

The Gateway owns the public API boundary. Internal services expose contract-scoped endpoints without exposing pod IPs or service DNS externally.

This **does not** mean internal service-to-service requests must loop out through the public API Gateway. Having Ordering call Inventory via a public hostname and back into the cluster adds latency, edge dependencies, wrong policies, and wasted cost. Pick an appropriate east–west path.

Exception: a service may expose a direct public API for partner/streaming/latency reasons, yet that boundary must still have full policies and ownership. Never treat “fewer gateways” as an excuse to drop security.

## 20. Kubernetes Example: Private Order Service and Public Gateway

The following manifest illustrates an internal Ordering Service via `ClusterIP` and a Gateway Service also using `ClusterIP` routed through a public `Ingress`. This is an example, not a complete production manifest.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      containers:
        - name: order-app
          image: registry.example.com/order-service:1.0.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: order-service
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: order-service
  ports:
    - port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: api-gateway
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: api-gateway
  ports:
    - port: 80
      targetPort: 8080
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: public-api
  namespace: shop
spec:
  tls:
    - hosts:
        - api.shop.example
      secretName: api-shop-tls
  rules:
    - host: api.shop.example
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api-gateway
                port:
                  number: 80
~~~

Prerequisites for the example to work: an `api-gateway` Deployment with matching labels exists; an Ingress controller is installed and configured; DNS, TLS Secret, gateway routes, readiness endpoints, and actual security are operational. Namespace `shop` must exist. Domains and images are placeholders.

### Key takeaways

- `order-service` has no public Ingress in the manifest.
- `api-gateway` is exposed via Ingress while its own Kubernetes Service remains `ClusterIP`.
- The Gateway can call `order-service.shop.svc.cluster.local`.
- `ClusterIP` alone does not ensure only the Gateway can call Order. Network policies and authorization are required.
- An Ingress resource requires a working Ingress controller and consistent policies.

### Inspection commands

~~~bash
kubectl -n shop get deployments
kubectl -n shop get services
kubectl -n shop get ingress
kubectl -n shop get pods -l app=order-service -o wide
kubectl -n shop get endpointslices -l kubernetes.io/service-name=order-service
~~~

Run these in an authorized environment; never assume permission to run commands against production.

## 21. NetworkPolicy: Allowing Only Permitted Callers Into Order

Suppose Gateway is a same-namespace workload labeled `app=api-gateway`. The policy below illustrates restricting ingress to Order pods on the application port:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-allow-gateway
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: order-service
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: api-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

Meaning:

1. Selects pods matching `app=order-service`.
2. Sets ingress policy for the selected pod group.
3. Allows sources labeled `app=api-gateway` **in the same namespace**.
4. Restricts allowed access to TCP 8080 per rule.

Notes:

- The network plugin/CNI must support `NetworkPolicy`.
- A pod can match multiple NetworkPolicies whose allow rules are additive; inspect all policies.
- This policy does not restrict egress yet.
- Pod labels are not security credentials if users can freely create/edit pods with those labels.
- If other services need to call Order, they require appropriate rules/paths.
- Careless default-deny policies can block DNS, health probes, monitoring, or essential traffic.
- Netpol does not check permission to view ORD-1001 or call admin endpoints; that belongs to service/domain auth.

## 22. Observing North–South and East–West Layer by Layer

Elevated checkout p95 latency might originate in Gateway, Ordering, Inventory, DB, or PSP. One edge latency chart is insufficient to pinpoint the cause.

| Layer | Signals | Question |
| --- | --- | --- |
| Public Edge | request rate, p95/p99, HTTP 4xx/5xx, WAF/429 | Where are clients experiencing issues? |
| Gateway/BFF | route latency, auth failures, backend 502/503/504 | Is routing or a backend failing? |
| Domain Services | method latency, error rate, concurrency | Which service is slow or overloaded? |
| East–west RPC | peer, deadline, retries, circuit breakers | Is a dependency failing or is client retrying too much? |
| Broker | consumer lag, redelivery, DLQ, publish errors | Are events backed up or duplicated? |
| Database | connection pool, locks, query latency | Is the bottleneck at the data store? |
| Egress | provider HTTP/TLS/DNS failures, timeouts | Is the third party available? |
| Business Workflow | order PENDING, payment UNKNOWN, compensation | Did the business outcome finish or just the network call? |

### Distributed Tracing

Propagate trace context from the public gateway across internal RPCs. Each hop records a span with `service.name`, peer, operation, and duration. For long-running events/Sagas, `correlationId`/`orderId` can link separate traces.

Never use `traceId` as an idempotency key. And never put JWTs, session cookies, API secrets, or payment tokens into trace attributes or logs.

### Metric labels

Good labels typically include: `service`, `method`, `status`, `environment`, `caller-service`. Avoid placing `orderId`, `userId`, or `requestId` into metric labels due to extreme cardinality; those IDs belong in controlled logs/traces.

## 23. Cascading Failures and Fault-Tolerance Limits

A system with multiple Order replicas can still fail from shared dependencies:

- Public Gateway unavailable.
- Misconfigured DNS/Resolver or disconnected registry.
- Unbalanced internal LB/gRPC connections.
- Database connection limits exhausted.
- Inventory overloaded causing cascading timeouts.
- External provider returning 429 or 503.
- Expired mesh certificates/identities.
- A new NetworkPolicy blocking required traffic.

### One instance stops

When Order A dies, the load balancer can remove A from the ready pool; Order B/C serve new requests. Yet requests processed on A may have committed before losing the response. Retries require idempotency and outcome lookup.

### Inventory unavailable

Ordering cannot simply skip reservation if business rules require hard stock holds. Options include returning `PENDING`, rejecting checkout, or backorder/preorder flows if rules permit. Circuit breakers protect resources; they do not decide business policies.

### Payment Provider timeout

If the PSP captured funds yet the response was lost, Payments must look up the provider transaction ID or reconcile. Never turn an egress timeout into a final `PaymentFailed` without verifying.

## 24. Multiple VPCs, Clusters, and Regions

When services run across clusters, “internal” becomes relative:

~~~text
Region A / Cluster A: Ordering, Inventory
Region B / Cluster B: Catalog, Reporting
External: Browser -> Global Gateway -> Region A
External: Payments -> PSP
~~~

Determine:

- Does cross-cluster traffic traverse private links, mesh federation, or public endpoints?
- Are workload identities/certificates trusted across clusters?
- How do Service Discovery and DNS failover pick backends?
- Are permissions of services calling from region A to region B restricted?
- Do data residency/tenant isolation rules allow transferring that data?
- How do cross-region latency and split-brain affect transactions?
- On failover, do idempotency and Order state remain consistent?

A private network link does not automatically provide sufficient authorization. Architects must document real network and trust boundaries.

## 25. Common Design Mistakes

**1. Exposing every service via a public LoadBalancer.** Creates too many public entry points, inconsistent policies, and larger attack surfaces. Limit entry points by purpose.

**2. Calling internal services via public hostnames needlessly.** Adds latency, edge dependencies, and policy risks. Use internal discovery where appropriate.

**3. Trusting `X-User-Id` headers from browsers.** Any caller can spoof them. Verify credentials at the boundary and protect forwarded user context.

**4. Checking auth only at the Gateway.** Another internal caller could bypass it. Backends must still enforce resource- and operation-level authorization.

**5. Treating private DNS as a firewall.** DNS names only locate endpoints; protect them with network segmentation, identity, and domain policies.

**6. Sharing one secret across all services.** One compromised workload can impersonate every service. Use least-privilege credentials and rotation.

**7. Unrestricted egress.** Increases SSRF and exfiltration risks. Control destinations and audit appropriately.

**8. Retrying POST after 504 without idempotency.** Can create duplicate orders or charges.

**9. Monitoring only public requests.** Blind to east–west and provider bottlenecks. Use dependency tracing/metrics.

**10. Assuming internal endpoints need no versioning.** Internal consumers can deploy independently at different times too.

**11. Conflating authn and authz.** Authenticating a workload does not prove permission to act on every order/tenant.

**12. Treating browser cancellation as rollback.** Committed transactions and provider side effects do not vanish when a connection closes.

## 26. Process for Designing Each Traffic Path

Use this decision table for every caller–callee pair:

| Question | Example Entry |
| --- | --- |
| Caller | Browser, Gateway, Ordering, Provider |
| Target | Public API, Inventory, PSP |
| Boundary | North–south ingress, east–west, north–south egress |
| Address | `api.shop.example`, `inventory-service` DNS |
| Route | Edge LB/Ingress, Service Discovery, mesh/egress |
| Authentication | User token, workload identity, provider signature |
| Authorization | Tenant, operation, resource, calling service |
| Data | Order reference, PII, payment state |
| Reliability | Deadline, retry, idempotency, reconciliation |
| Capacity | Quotas, concurrency, rate limits, backpressure |
| Observability | Logs, metrics, traces, owner/on-call |
| Change control | API version, rollout, consumer compatibility |

Sample flow specification:

~~~yaml
name: ordering-to-inventory
classification: east-west
source: ordering-service
target: inventory-service.shop.svc.cluster.local
protocol: grpc-or-http
authentication: workload-identity
authorization: reserve-stock
deadline: within-checkout-budget
idempotency: reservation-operation-id
failureHandling: pending-or-reject-by-business-policy
observability: trace-and-rpc-metrics
owner: ordering-and-inventory-teams
~~~

This YAML is an illustrative design document only, not executable configuration for a specific product.

## 27. Case Exercises

### Exercise A — Network path classification

Given these endpoints:

~~~text
https://api.shop.example/orders
http://inventory-service.shop.svc.cluster.local:8080
https://psp.example/charge
http://redis.shop.svc.cluster.local:6379
https://admin.shop.example/reports
~~~

Classify public API, internal service, external provider, internal infrastructure, and admin boundary. Why is looking at hostnames alone insufficient to conclude whether an address is truly public or private?

### Exercise B — A bypassed Gateway

A caller connects directly to Order Service, bypassing the Gateway, and reads another tenant's orders. Propose defensive layers: network exposure, workload auth, domain authorization, logging, and route inventory.

### Exercise C — 504 after Order commits

Gateway times out; Ordering already persisted ORD-1001. The user submits `POST /orders` again. Design the idempotency key, unique constraint, response, and status-lookup API.

### Exercise D — Compromised workload

Notifications Service is compromised and attempts to call `RefundPayment`. List defensive layers: network policy, caller identity, service authorization, domain operation checks, and secret management.

### Exercise E — Webhook arrives after logout

Browser closes, session expires, and the PSP sends `PaymentSucceeded`. Describe the inbound endpoint, signature verification, idempotent processing, and how Payment/Order business state updates independently of the browser.

### Exercise F — Uneven gRPC traffic

Inventory scales from 1 to 5 pods; an Order client holds one long-lived HTTP/2 connection and traffic mainly hits one pod. Explain the cause and the role of gRPC-aware LB/client-side discovery.

### Exercise G — Cross-cluster

Cluster A calls a service in Cluster B over a private link. Can mTLS, authz, and auditing be skipped because “it's the same company”? Analyze threat model, identity, and data isolation.

### Exercise H — Egress restricted to PSP

Payment Service needs to call one PSP domain. Design destination controls, TLS validation, credential rotation, and safe DNS/redirect handling to mitigate SSRF.

### Exercise I — Elevated latency

Public checkout p95 climbs while Gateway CPU looks normal. Traces show Inventory deadlines and PSP timeouts. Pick dashboards separating edge, internal RPC, and provider latency, then explain how to contain cascading failures.

## 28. Self-Check Questions

1. By what criteria are north–south and east–west distinguished?
2. Which category does an HTTP request from Ordering to Inventory inside the same cluster belong to?
3. Is Payments calling a PSP ingress or egress from the system's perspective?
4. Does DNS automatically authenticate caller permissions?
5. Does a Kubernetes ClusterIP Service automatically block all other pods?
6. How does an API Gateway differ from a BFF and a domain service?
7. Can an Ingress resource route traffic on its own without a configured controller?
8. How does workload identity differ from end-user identity?
9. Does mTLS replace checking whether a user is permitted to view an Order?
10. Why does NetworkPolicy not replace authorization?
11. When the Gateway returns 504, why can't you conclude the Order wasn't created?
12. Why can retries across multiple layers cause a retry storm?
13. Can internal communication use gRPC even when the public API is HTTP/JSON?
14. When scaling replicas, why might gRPC over long-lived connections fail to spread traffic evenly?
15. How do inbound webhooks differ from browser requests regarding identity and security?
16. What risks do egress allowlists mitigate?
17. Is CORS an access-control mechanism for viewing data?
18. When calling services across two clusters, what extra trust boundaries must be identified?
19. Which metrics/tracing help pinpoint east–west bottlenecks?
20. When should a long workflow move to events/Sagas instead of waiting on synchronous RPC?

## 29. Summary

**North–south ingress** is traffic from external clients or partners crossing the boundary into the system; it typically traverses DNS, edge, Ingress, and an API Gateway and is subject to public API policies. **East–west** is communication between internal workloads, typically via discovery, internal load balancing, RPC, and messaging; it still needs network segmentation, workload identity, authorization, and fault handling. **North–south egress** is traffic leaving services toward third parties, requiring destination policies, TLS, secret management, timeouts, and reconciliation.

Never equate “internal” with “trusted”, and never force every microservice call through the public gateway. Define caller–target–boundary–contract for every path, then apply matching routing, security, and observability policies. Such design helps a Microservices system scale and tolerate faults while safeguarding business correctness.
