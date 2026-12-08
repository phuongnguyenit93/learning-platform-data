# Service Mesh: Capabilities, Costs, and Adoption Criteria

> **Principle:** A service mesh is an infrastructure layer that manages communication between workloads or microservices, commonly providing workload identity, mTLS, routing, access policies, resilience, and telemetry. It is not a mandatory part of microservices architecture, nor does it replace bounded context design, data ownership, API contracts, or business error handling. Adoption decisions should rest on real needs, measurable benefits, and long-term operational cost.

This lesson belongs to **Discovery and Routing** under **Software Design, System Architecture, Microservices**. It centers on the question: *what does a service mesh provide, how does it add complexity to the system, and when is adopting it justified?*

## 1. Learning Objectives

After this lesson, you can:

1. Explain service mesh, data plane, control plane, workload identity, and how requests flow through proxies.
2. Distinguish a service mesh from Kubernetes Service/DNS, ingress, API gateways, CNI, NetworkPolicy, and in-app resilience libraries.
3. Recognize typical capabilities: advanced discovery, traffic splitting, mTLS, authorization, timeouts, retries, observability, and egress policies.
4. Identify limitations: a mesh does not create distributed transactions, exactly-once delivery, semantic API compatibility, or business authorization.
5. Compare sidecar and sidecarless/ambient modes; recognize conditions for L4 vs. L7 policies.
6. Estimate CPU, RAM, latency, configuration, telemetry, operational costs, and blast radius during failures.
7. Design a pilot with baselines, SLOs, failure testing, and a rollback plan.
8. Decide whether to adopt a mesh or keep existing tools based on evidence.

## 2. The Problem Leading to a Service Mesh

A system has these services:

~~~text
Client -> API Gateway -> Ordering
                           |--> Pricing
                           |--> Inventory
                           +--> Payment
Catalog -> Search
Fulfillment -> Shipping
~~~

Services share several cross-cutting concerns:

- How does Ordering find Pricing's current endpoints as pods are created and destroyed?
- How do two workloads prove their identities and encrypt internal traffic?
- Which services may call Inventory, on which ports/endpoints?
- How do we route 5% of traffic to a new Pricing version during a canary?
- Where are timeouts, retries, circuit breakers, and load balancing standardized?
- How do we measure latency, error rates, and traffic between services?
- Can policies be applied across many services without modifying every application?

At small scale, Kubernetes Service + DNS, REST/gRPC clients with timeouts, NetworkPolicy, and OpenTelemetry are often sufficient. At larger scale, many teams and languages may implement TLS, retries, metrics, and routing differently, making governance hard. A mesh provides a **shared communication policy enforcement layer** to address part of these problems.

**What not to do:** conclude “having many containers means we must use a service mesh”. Service count is a scale signal, not proof that a specific feature is needed.

## 3. What Is a Service Mesh?

A service mesh is an infrastructure layer that controls, secures, and observes traffic between workloads. Two central concepts:

**Data plane** is the component handling live traffic: sidecar proxies beside workloads, node-level proxies, or another data path depending on the product. The data plane can perform mTLS, routing, load balancing, L4/L7 policies, and telemetry within supported limits.

**Control plane** supplies configurations, endpoints, certificates/identities, and policies to the data plane. The control plane normally does not sit in the path of every request between two apps; it configures proxies so proxies handle traffic.

~~~text
                   +-------------------------+
                   |   Mesh Control Plane    |
                   | endpoints / policies    |
                   | identity / certificates |
                   +------------+------------+
                                |
                        distributes configs
                         /               \
                        v                 v
+----------------------------+   +----------------------------+
| Workload A Pod             |   | Workload B Pod             |
| [Application A]            |   | [Application B]            |
|         |                  |   |         ^                  |
|    [Proxy A] ====== mTLS ====== [Proxy B]                  |
+----------------------------+   +----------------------------+
~~~

Applications still work with business contracts. For instance, Ordering requests ReserveStock, and Inventory decides whether stock reservation succeeds or is rejected. A mesh can ensure connection identity, encryption, and timeouts; it **does not decide** whether enough stock exists.

### 3.1. Not all traffic automatically passes through the mesh

Verify which workloads are enrolled in the mesh and which traffic is captured by proxies:

- Are namespaces or pods injected/enrolled in the mesh?
- Are any workloads using `hostNetwork` or special connection paths?
- To what extent are TCP, HTTP, gRPC, database, UDP, and custom protocols supported?
- Are there ingress/egress gateways, sidecar bypasses, or exception policies?
- Does the app already perform its own TLS so the proxy only sees encrypted bytes?
- Do NetworkPolicy/CNI allow legitimate flows through?

**A cluster having a mesh installed does not mean every connection is encrypted, observed, or controlled by the mesh.** Verify the actual data path.

## 4. With Mesh vs. Without Mesh: Shift in Responsibilities

Without a mesh, a Spring Boot app typically embeds HTTP clients, DNS, timeouts/retries, TLS, and telemetry SDKs:

~~~text
[Ordering Application]
   |- Pricing HTTP client
   |- TLS/client authentication
   |- timeout / retry policies
   |- metrics / tracing
   |- business workflow
   +-> [Inventory Service]
~~~

With a mesh:

~~~text
[Ordering Application]
   |- domain/API contract
   |- workflow, idempotency
   |- application metrics / tracing
   +-> [Mesh data plane]
       |- identity / transport mTLS
       |- route / load balancing
       |- selected traffic policies
       |- transport telemetry
       +-> [Inventory Service]
~~~

Some concerns move to the infrastructure layer, yet the application must still understand:

- Did a timeout succeed on the server or remain undetermined?
- Is it safe to retry a payment creation operation?
- When Inventory returns out of stock, what state does Order move to?
- Can a stale price be used if Pricing is unavailable?
- Who owns the data and transaction invariants?

**Moving communication policies does not mean delegating business decisions to the mesh.**

## 5. Commonly Provided Capabilities

| Category | What a Service Mesh Can Provide | What to Verify |
| --- | --- | --- |
| Discovery and endpoint routing | Endpoint lists, load balancing, subset routing | Kubernetes Service/DNS already covers many basics |
| Traffic shaping | Weighted routing, canary, header-based rules when L7 is supported | Target versions must still be API/data compatible |
| mTLS | Workload authentication and connection encryption | Does not cover bypass paths or external partners outside trust domain |
| Authorization | Policies by source/dest identity, namespace, port/path when L7 present | Does not replace user, tenant, or resource authorization |
| Resilience | Timeouts, retries, outlier detection, circuit breaking per product | Does not understand idempotency or business failures |
| Telemetry | Request metrics, latency, errors, topology, access logs | Does not replace domain metrics and application tracing |
| Egress | Outbound policies, control via egress gateway | Does not automatically manage TLS/auth to external providers |
| Multi-cluster | Cross-cluster connectivity/trust/routing per product support | Network partitions, CA/trust domains, and operational complexity |
| Traffic security | Securing communication within mesh scope | Does not replace whole-system security or encryption at rest |

This table describes **typical capabilities**, not a promise that any specific product supports all of them. Decide based on tool version, data-plane mode, and workload compatibility.

## 6. Service Discovery: What Does a Mesh Add to Kubernetes Service/DNS?

Kubernetes already provides Services, EndpointSlices, and DNS so applications call a service name without knowing individual pod IPs:

~~~text
Ordering
  |
  v
pricing.commerce.svc.cluster.local
  |
  v
Kubernetes Service -> Pricing Pod A / Pod B / Pod C
~~~

A mesh can consume the same endpoint data to enforce finer-grained policies:

~~~text
Ordering -> Mesh route
              |-- 90% -> Pricing v1 endpoints
              +-- 10% -> Pricing v2 endpoints
~~~

Incremental benefits can include:
- Version-based traffic splitting.
- Routing by HTTP attributes/headers when the data plane understands L7.
- Advanced load balancing models or locality.
- Unified timeout/retry policies and source/destination latency metrics.
- Centralized configuration instead of editing routing logic in applications.

**Do not install a mesh solely for DNS service discovery** if Kubernetes already suffices. Identify specific unresolved discovery/routing needs first.

## 7. Canary and Traffic Splitting

Suppose Catalog v2 introduces a new ranking algorithm. A mesh can route a portion of traffic:

~~~text
Incoming product queries
      |
      v
Catalog routing policy
      |---- 95% ---> Catalog v1
      +----- 5% ---> Catalog v2
~~~

However, 5% of **requests** does not necessarily equal 5% of users. One user may hit both versions across requests without session affinity or appropriate user-based routing.

Before a canary:

1. v1/v2 contracts can handle both requests and responses during the rolling window.
2. Database migrations follow expand–migrate–contract.
3. Data written by v2 does not break rollback to v1.
4. Version-tagged metrics cover technical errors and business outcomes.
5. A rollback route has been tested.
6. Stateful operations and session durability are analyzed.

**A mesh helps shift traffic; it does not verify business compatibility for you.**

### 7.1. Mirroring/shadow traffic

Some meshes support mirroring requests to a new version without returning the new version's response to clients. Never blindly mirror operations with side effects: charging money, creating orders, reserving stock, or sending emails. Even for reads, consider access rights, sensitive data, and doubled load.

## 8. Security: mTLS and Workload Identity

mTLS lets both ends of a connection mutually authenticate and encrypt transport within the mesh. Identities typically tie to workload/service account/trust domain, sometimes following SPIFFE or equivalent models.

~~~text
Ordering workload identity
         |
      mTLS channel
         |
Inventory workload identity
         |
  policy: allow Ordering -> Inventory
~~~

Distinguish:
- **User identity:** who the end user is.
- **Workload identity:** which process/service is calling.
- **Business subject:** merchant/tenant/order governed by business rules.

A mesh can prove Ordering is permitted to call Inventory; it cannot prove Ordering is allowed to modify every merchant's reservation. Authorization by `orderId`, tenant, warehouse, or user role must still be enforced in the business domain.

### 8.1. STRICT vs. PERMISSIVE during migration

Some policy models allow a permissive phase so workloads outside the mesh can still communicate before enforcing strict mTLS. Before switching, inventory all traffic sources, including health probes, jobs, legacy clients, and services in other namespaces.

Enabling STRICT before verifying all legitimate callers causes outages. Test both permitted paths and paths that must be denied.

### 8.2. Certificates and identity lifecycle

You must operate issuance, rotation, expiry, clock synchronization, and trust bundles. If certificates expire or root CAs rotate out of order, many workloads fail handshakes simultaneously.

Maintain certificate expiry dashboards, owners, alerts, and incident drills. Never treat mTLS as a switch you flip once and forget.

## 9. L4 vs. L7: Which Policies Apply Where?

**L4** concerns addresses, ports, transport, and connections; it can support transport-level mTLS/identity.

**L7** understands application protocol contents like HTTP method, host, path, headers, or gRPC method names, provided the proxy can decrypt and parse them.

Examples:
- Allowing Ordering to connect to Inventory on port 8080: connection-level policy may suffice.
- Allowing Ordering to call `POST /reservations` while blocking `DELETE /stock`: requires HTTP-aware policy.
- Routing `GET /products` by canary header: requires L7 HTTP routing.

If workloads use a custom TCP protocol or end-to-end TLS the mesh does not terminate, proxies may only see L4. Never write HTTP-path policies assuming they always take effect.

## 10. Resilience: Timeouts, Retries, and Circuit Breaking

A mesh can centralize traffic policies, yet **network failures and business errors must be separated**.

### 10.1. Timeout does not mean the operation failed

Ordering calls Inventory `ReserveStock`. Inventory commits, and the response is lost. The proxy or client times out. If retried with a new `commandId`, Inventory may reserve stock a second time.

The application needs a stable idempotency key, and Inventory needs deduplication/unique constraints or an equivalent mechanism. Proxies do not know two POSTs represent the same business intent.

### 10.2. Retry amplification

If the app retries three times and the mesh also retries three times:

~~~text
App attempt 1 -> Mesh attempt 1,2,3
App attempt 2 -> Mesh attempt 1,2,3
App attempt 3 -> Mesh attempt 1,2,3

Possible downstream attempts: 9
~~~

During outages, this pushes downstreams deeper into overload. Assign clear retry ownership, limit attempts, enforce deadlines, use backoff/jitter, and retry only genuinely recoverable errors.

Do not apply blanket retries to payment, refund, or state-mutation POSTs without verifying an idempotent contract.

### 10.3. End-to-end deadlines

Suppose a client waits only 800 ms:

~~~text
Client deadline:       800 ms
Auth/Gateway budget:   100 ms
Ordering local work:   150 ms
Downstream budget:     400 ms
Response and margin:   150 ms
~~~

This is a conceptual example, not a standard config. Mesh timeouts must fit remaining budgets rather than giving every hop a 3-second timeout and blowing the client deadline.

### 10.4. Circuit breakers and outlier detection

Proxies can limit connections to failing endpoints or steer traffic away from abnormal ones. Yet business rejections like HTTP 4xx differ from transport failures/5xx. Overly sensitive policies can eject healthy endpoints simply because an API legitimately returns “out of stock” frequently.

Fallbacks belong to business logic. When Pricing fails to respond, never automatically return “price 0” or confirm an order with an unvalidated quote just to lower technical errors.

## 11. Observability: Metrics and Tracing

A mesh can provide request rates, latencies, error rates, traffic topology, access logs, and communication spans. This is a major advantage when multiple languages or teams use diverse clients.

Metrics of interest:
- How many RPS is Service A sending to Service B?
- What is p95/p99 request latency between two workloads?
- What are 5xx/timeout/transient error rates?
- How is traffic split across versions?
- Are any proxies hitting saturation or connection failures?

Yet proxies typically do not know:
- How many orders reached `CONFIRMED` per policy?
- Was a payment captured or merely authorized?
- Did reservation fail due to out-of-stock or corrupt data?
- Is a Saga currently compensating?

Supplement with application metrics, structured logs, distributed tracing, and correlation IDs. For async queue workflows, meshes cannot stitch the full business chain unless the app propagates causation/event identifiers.

### 11.1. Observability costs

Access logs can record massive volumes and risk exposing sensitive data if unfiltered. High-cardinality metric labels and 100% trace sampling can rapidly inflate storage bills. Set policies for sampling, retention, label cardinality, PII/secret masking, and dashboard ownership.

## 12. Sidecar vs. Sidecarless/Ambient

### 12.1. Sidecar

~~~text
Pod A: App A + Proxy A
Pod B: App B + Proxy B

App A -> Proxy A -> Network -> Proxy B -> App B
~~~

Pros:
- Enforcement close to the application.
- Rich L4/L7 policy support.
- Per-workload telemetry is convenient.

Costs:
- Proxy consumes CPU/RAM in every pod.
- Startup, shutdown, and readiness become more complex.
- Certificates and proxy config follow pod lifecycles.
- Injection or proxy failures can block app pod connectivity.
- Many small workloads multiply proxy counts.

### 12.2. Sidecarless/ambient

Some architectures use a shared node-level data path for L4 and an optional waypoint/L7 proxy when fine-grained HTTP policies are required:

~~~text
Workloads
   |
   v
Node-level secure tunnel (L4)
   |
   +----> optional L7 waypoint
   |
   v
Destination workload
~~~

This can cut per-pod sidecar overhead, yet it is not free. Measure resource usage of node-level components, waypoints, control plane, and blast radius when a shared component fails. L7 features may be unavailable if only L4 is enabled.

**Never compare with slogans like “sidecarless is always lighter”.** Compare based on workloads, policy configurations, failure domains, and actual costs.

## 13. Distinguishing from Other Components

| Component | Primary Role | Relationship to Mesh |
| --- | --- | --- |
| Kubernetes Service/DNS | Service names and endpoints | Often sufficient for basic discovery |
| Ingress/Gateway | External traffic entering the cluster | Mesh focuses on east-west; integrates as needed |
| API Gateway | Public API, client auth, rate limits, BFF, developer policies | Overlaps some features, usually different scope |
| CNI/NetworkPolicy | Network connectivity and L3/L4 segmentation | Complements security/connectivity; not a full mesh itself |
| App resilience library | In-code timeouts/retries/bulkheads/circuit breakers | Used instead of or alongside mesh; avoid conflicting policies |
| OpenTelemetry SDK/collector | Traces, metrics, logs from applications | Needed to understand workflows/domains beyond proxies |
| Contract testing | Ensures API/message version compatibility | Mesh does not replace this work |
| Service mesh | Workload traffic, identity, policy, telemetry | Adds a platform layer with operational overhead |

Not every system needs every component. Map existing capabilities to avoid configuring two places to control routes, retries, or authorization in conflicting ways.

## 14. Resource and Latency Costs

### 14.1. Sidecar overhead scaled by pod count

A **hypothetical** calculation strictly for illustration:

~~~text
200 pods with sidecars
Each sidecar reserves on average:
  Memory: 80 MiB
  CPU:    50 millicores

Total requested memory: 200 * 80 MiB = 16,000 MiB (~15.6 GiB)
Total requested CPU:    200 * 50m    = 10 CPU cores
~~~

80 MiB and 50m **are not benchmarks or sizing recommendations**; real usage depends on traffic, route counts, proxy implementation, certificates, logs, L7 filters, and configs. Separate CPU/RAM requests from actual usage. Never use these illustrative numbers to size production without measuring.

### 14.2. Request latency

Proxies can add TLS, serialization/parsing, filter, routing, and telemetry overhead. Measure impact via:
- End-to-end p50/p95/p99.
- RPS, payload sizes, HTTP/1.1, HTTP/2, gRPC, or TCP.
- Same-node, cross-node, and cross-zone traffic.
- Connection reuse, CPU throttling, memory pressure.
- mTLS, L4/L7 policies, and access logs enabled vs. disabled.
- Hop counts and fan-out on critical workflows.

There is no rule that “a mesh always adds exactly X ms”. Smart routing can sometimes avoid slow endpoints and improve overall quality, yet user SLOs must still be measured.

### 14.3. Control plane and configuration

The control plane handles endpoint, policy, certificate, topology, and config updates. Under heavy pod churn, numerous routes, and complex policies, CPU/memory, config convergence, and network overhead can be substantial. Design HA, proper config scoping, and alerts.

### 14.4. Telemetry storage

Proxy metrics/logs/traces can raise observability bills; label cardinality and log retention must be bounded. A system might save on app instrumentation code while incurring higher storage/alerting and operational costs.

## 15. Operational and Organizational Costs

A real platform owner must take responsibility for:
- Installing, upgrading, and maintaining compatibility across mesh, Kubernetes/CNI, and gateways.
- Certificate issuance, rotation, expiry, and trust domains.
- Policy-as-code, reviews, canaries, and rollbacks.
- Proxy injection/enrollment, readiness, startup/shutdown.
- Routing, TLS errors, mesh telemetry, and incident response.
- Capacity control, control-plane HA, and incident runbooks.
- Guiding app teams on timeouts/retries/idempotency and app responsibilities.
- Policy auditing, config permissions, and deprecation schedules.

One bad policy rule can affect dozens of services. One bad route rule can send traffic to an incompatible release. One bad retry policy can amplify load system-wide. **Centralizing policy in a mesh also centralizes blast radius without governance.**

### 15.1. Debugging adds another component

Without mesh:

~~~text
Client -> App
~~~

With mesh:

~~~text
Client -> Proxy A -> Network -> Proxy B -> App
             |                     |
        TLS/routing          authorization
        timeout              health/telemetry
~~~

When a request fails, distinguish:
- Was 403 from mesh policy or application authorization?
- Was 503 from missing endpoints, proxy failure, TLS handshake, or app unavailability?
- Is slowness in L7 filters, connection pools, network, or the database?
- Are both mesh and app retrying simultaneously?
- Has the sidecar proxy received the new config yet?

Operations needs visibility into data-plane configs, identity, policies, and metrics, not only app logs.

## 16. What Does a Mesh Not Solve?

**Does not design bounded contexts:** 30 services split by controller still form a tightly coupled architecture, mesh or not.

**Does not replace data ownership:** two services writing the same table still require proper ownership decomposition.

**Does not create cross-database ACID transactions:** Ordering, Inventory, and Payment still need Sagas/process managers, compensation, and reconciliation for long workflows.

**Does not guarantee exactly-once business effects:** proxy retries can create duplicate requests; Payment/Inventory must remain idempotent.

**Does not replace API version management:** canary routing does not make old consumers understand breaking schemas/semantics.

**Does not replace object-level authorization:** workload mTLS does not know which user is allowed to view a specific Order.

**Does not fix slow databases:** an 800 ms SQL query does not get faster by traversing Envoy or another proxy.

**Does not guarantee business tracing:** transport telemetry cannot tell if a payment was captured or only authorized.

**Does not provide complete compliance:** encryption at rest, secret management, audits, vulnerability management, and regulatory compliance remain separate work.

**Does not erase distributed systems costs:** network failures, contract versioning, and data drift still require sound design.

## 17. When Is a Mesh Worth Considering?

### 17.1. Many teams and languages

If each team manages mTLS, retries, routing, and telemetry independently, auditing policies and fixing bugs uniformly becomes difficult. A mesh can establish a shared foundation if a capable platform team exists.

### 17.2. Clear workload identity/mTLS requirements

When security requires authenticating source/destination workloads, encrypting east-west traffic, and enforcing unified access policies, a mesh is a strong candidate alongside other security/networking solutions.

### 17.3. Frequent, recurring canary/traffic policies

If many services require traffic splitting, locality routing, or complex L7 policies, a mesh avoids having every team build custom proxies/routing. Still test contract compatibility across all versions.

### 17.4. Hard-to-observe cross-service incidents

When source-destination metrics, service topology, or transport-level latency visibility are lacking, mesh telemetry helps substantially; app instrumentation for business events is still needed.

### 17.5. Operational capability exists

The platform team needs CI/CD, config-as-code, alerting, certificate management, rollbacks, and safe rollout procedures. Putting a mesh atop weak operations makes outages harder to resolve.

## 18. When Should You Hold Off?

- **Small applications** with just a few services where DNS/discovery, HTTP clients, and metrics already work well.
- **No concrete problem** in security/telemetry/routing needing resolution.
- **Unclear business boundaries**, with services sharing databases and deploying in lockstep.
- **No clear owner** for the control plane and certificate lifecycle.
- **Workloads highly sensitive to latency or memory** with no budget for proxy overhead.
- **Expecting automatic reliability:** retries and circuit breakers do not understand business semantics.
- **Overlapping capabilities** with existing gateways, CNIs, SDKs, or tools without a consolidation plan.
- **Lack of measurement:** no baseline to tell whether the mesh helps or hurts.

No service-count threshold automatically dictates “mesh required”. Some small systems with strict security needs justify one; many large systems run fine with other tools.

## 19. Evaluating Alternatives

**Option A — Keep Kubernetes Service/DNS + application libraries:** fits simple needs, teams following standard SDKs, and no complex traffic policies. Use OpenTelemetry, suitable TLS, network policies, and controlled client resilience.

**Option B — Scope mesh to one namespace/workload group:** fits high-need sensitive areas or pilots. Verify communication between meshed and unmeshed workloads.

**Option C — Broad mesh adoption:** viable when cross-cutting identity/routing/telemetry demands are large, platform ownership exists, and a pilot succeeded. Evaluate blast radius of shared configs.

**Option D — Sidecarless/ambient or L4-only path:** suits goals centered on identity/mTLS while minimizing per-pod overhead, though L7 waypoints, failure domains, and total cost must be verified.

**A good decision picks the lowest complexity that solves proven requirements.**

## 20. Istio Example: Canary Traffic Splitting

The following example is **illustrative** for a mesh using Istio CRDs. Before real use, verify API/versions supported by your cluster, workload labels, namespaces, and enrollment setup.

~~~yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: catalog-subsets
  namespace: commerce
spec:
  host: catalog.commerce.svc.cluster.local
  subsets:
    - name: v1
      labels:
        version: v1
    - name: v2
      labels:
        version: v2
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: catalog-routing
  namespace: commerce
spec:
  hosts:
    - catalog.commerce.svc.cluster.local
  http:
    - route:
        - destination:
            host: catalog.commerce.svc.cluster.local
            subset: v1
          weight: 95
        - destination:
            host: catalog.commerce.svc.cluster.local
            subset: v2
          weight: 5
~~~

Prerequisites:
- Both Catalog v1 and v2 are selected by the Kubernetes Service.
- Pods carry matching `version` labels.
- The request's data plane enforces this L7 policy.
- Both versions are API- and database-compatible during rollout.
- Canary metrics and a tested rollback route exist.

Do not use traffic splitting as an excuse to skip version compatibility checks. If Catalog v2 writes data v1 cannot read, rolling back the route will not restore the system.

## 21. Istio Example: mTLS and AuthorizationPolicy Concept

A policy requiring mTLS for the Inventory workload by selector:

~~~yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: inventory-mtls
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: inventory
  mtls:
    mode: STRICT
~~~

An illustrative rule allowing traffic only from the Ordering service account:

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: inventory-allow-ordering
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: inventory
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/commerce/sa/ordering
~~~

These examples express **policy intent** only, omitting operational exceptions, health probes, ports/paths, and real trust domains. In production, verify workload identities, selectors, default policies, L4/L7 protocols, out-of-mesh traffic, and rollback safety. Never turn on STRICT across a namespace with non-meshed callers still active without a migration plan.

## 22. Spring Boot Still Needs Business Handling and Timeouts

The Ordering service can define a domain port:

~~~java
package example.ordering.application;

public interface ReservationPort {
    ReservationDecision reserve(
            String orderId,
            String sku,
            int quantity,
            String commandId);
}

public record ReservationDecision(
        String reservationId,
        boolean accepted,
        String reason) {}
~~~

HTTP adapter:

~~~java
package example.ordering.infrastructure.inventory;

import example.ordering.application.*;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
class InventoryHttpAdapter implements ReservationPort {
    private final RestClient client;

    InventoryHttpAdapter(RestClient.Builder builder) {
        this.client = builder
                .baseUrl("http://inventory.commerce.svc.cluster.local")
                .build();
    }

    @Override
    public ReservationDecision reserve(
            String orderId, String sku, int quantity, String commandId) {
        return client.post()
                .uri("/internal/reservations")
                .header("Idempotency-Key", commandId)
                .body(new ReserveRequest(orderId, sku, quantity))
                .retrieve()
                .body(ReservationDecision.class);
    }
}

record ReserveRequest(String orderId, String sku, int quantity) {}
~~~

This code illustrates layering, not a complete production implementation. Using an `http` URL inside the app may be acceptable when a verified mesh proxy enforces mTLS on the data path; never assume all traffic is encrypted merely because a mesh exists. The HTTP client still needs timeouts, TLS/auth on appropriate legs, error handling, and telemetry.

The `Idempotency-Key` header only works if Inventory actually persists and checks the stable key. A timeout can happen after Inventory commits; Ordering must query the status or hold an undetermined state rather than creating a fresh reservation.

## 23. What Happens When the Mesh Fails?

### 23.1. Control plane unavailable

Some data planes can continue using already-received configs while the control plane is down. However, new proxies, new endpoints, config updates, and certificate rotations may be impacted. Exact behavior depends on implementation, with no universal guarantee.

Test:
- Existing connections.
- New connections to existing endpoints.
- Pods starting while the control plane is unavailable.
- Certificates nearing expiration.
- Unpropagated route/policy updates.
- Config rollback while the control plane is still impaired.

### 23.2. Sidecar or node-level data plane failure

The app may stay alive while all proxied connections fail. You need readiness, startup/shutdown ordering, graceful draining, liveness, and telemetry distinguishing proxy errors from app errors.

In sidecarless models, a node-level component failure can affect multiple workloads on the same node. Concentrating resources shifts the **failure domain** and must be tested.

### 23.3. Misconfigured policy

A bad `AuthorizationPolicy` can reject every caller. A bad route can send 100% of traffic to a broken release. A bad retry policy can trigger a retry storm. Enforce GitOps/config review, policy-edit permissions, small-blast-radius testing, and clear revert procedures.

### 23.4. Certificate lifecycle failure

Clock skew, botched CA rotation, or expired certificates can cause widespread handshake failures. Maintain alerts, runbooks, and diagnostics for trust chains, identities, and certificates.

## 24. Multi-Cluster and Egress

Multi-cluster setups involve DNS/naming, network reachability, trust domains/CAs, service identities, locality, failover, traffic costs, data residency, and network partition handling. A mesh can assist with parts of this, yet does not turn an application into a data-safe multi-region system.

Egress to payment gateways, email providers, or partner APIs requires separate TLS/auth, API keys, secrets, rate limits, egress allowlists, and auditing. Internal mTLS does not extend automatically to external partners outside your trust domain. Having an egress gateway does not prove all outbound traffic is controlled if bypasses exist.

## 25. Pilot: Evidence-Based Adoption

### Step 1 — Define objectives and baseline

Example goals:
- 100% of traffic between selected workloads uses identity/mTLS, verified by tests.
- Shorter cross-service incident investigation times.
- Enable canaries without editing routing code in each service.
- Keep p95/p99 and CPU/RAM overhead within set budgets.

Capture baselines before installing the mesh: latency, RPS, error rates, throughput, CPU/RAM, connections, existing metrics, and operational time.

### Step 2 — Pick a small, low-risk scope

Choose a namespace/service pair with clear request flows, minimal side effects, and easy rollback. Do not start with payment-capture flows if the platform team lacks proxy-debugging experience.

### Step 3 — Map the data path

Document inbound/outbound flows, external dependencies, ports, protocols, workload identities, service accounts, and bypassed traffic. Verify mesh policies apply along the intended path.

### Step 4 — Apply minimal configuration

Start with telemetry and essential policies; do not enable broad automatic retries. Test safe mTLS migration when legacy workloads exist. Never add rules just because the tool offers them.

### Step 5 — Test failure modes

Test mTLS allow/deny, misconfigured policies, certificate rotation, pod restarts, proxy crashes, control-plane outages, request timeouts, canary rollbacks, and out-of-mesh traffic. Verify side-effecting operations are not duplicated.

### Step 6 — Measure load and cost

Compare p95/p99, error rates, CPU/RAM, connection pools, telemetry costs, failover behavior, and incident operations on the same workload. Isolate version metrics so changes from load or app releases are not conflated.

### Step 7 — Decide to expand or stop

If the mesh meets objectives, overhead stays within limits, the platform team can operate it, and rollback is safe, expand group by group. If benefits are unclear or complexity is excessive, keeping a meshless architecture is a completely sound outcome.

## 26. Practice Scenarios

### Scenario 1 — Few services

A system has four Spring Boot services, working DNS/Service discovery, tracing, and timeouts. Does it need a mesh?

**Hint:** Insufficient evidence. Ask what specific problem is unmet: workload mTLS, security governance, canaries, or missing telemetry. If existing tools meet SLOs, do not add a mesh.

### Scenario 2 — Many teams, inconsistent policies

An organization has 80 services, 12 teams, and three languages; each team configures TLS/retries independently, making security auditing hard. Can a mesh help?

**Hint:** Worth considering for standardizing workload identity, mTLS, and policies. Requires a platform owner, pilot, baseline, and comparison against alternatives.

### Scenario 3 — Canary miscalculates prices

Pricing v2 changes amounts from whole currency units to multi-currency minor units, which Ordering v1 does not understand. The mesh shifts 10% of requests to v2 and causes wrong pricing.

**Hint:** This is a semantic contract compatibility failure. Apply expand–migrate–contract, API versioning, or capability gates before splitting traffic.

### Scenario 4 — Retries duplicate reservations

Inventory reserved stock yet the response was lost. The mesh retried POST, Inventory lacked deduplication, and deducted stock twice.

**Hint:** Do not enable blind retries. Design stable idempotency keys, unique constraints/deduplicated transactions, status lookups, and reconciliation.

### Scenario 5 — Partial mTLS

A batch job outside the mesh still calls Inventory in plaintext. Dashboards report mTLS is enabled on the mesh.

**Hint:** Inspect enrollment, bypass paths, strict policies, and network policies; never treat a dashboard as whole-system protection proof.

### Scenario 6 — Worse p99

Sidecars are added to many small pods; p50 barely moves, yet p99 spikes under peak load.

**Hint:** Measure CPU throttling, memory, proxy filters, mTLS, logs, connection reuse, node saturation, and evaluate sidecarless if appropriate. Compare against real baselines.

### Scenario 7 — Wrong authorization scope

The mesh allows Ordering to call Inventory, yet merchant A can read merchant B's reservations.

**Hint:** The mesh primarily checks workload identity. Inventory must enforce authorization by tenant, merchant, `orderId`, and domain context.

### Scenario 8 — Control plane down

Existing proxies still run, yet new pods fail to receive configs/certificates.

**Hint:** Data planes may use cached configs while new proxies need enrollment/control plane depending on implementation. Ensure HA, runbooks, telemetry, and incident drills.

### Scenario 9 — Egress to payment provider

The Payment team thinks mTLS inside the mesh automatically protects APIs to an external partner outside the cluster.

**Hint:** No. Configure egress, TLS to the partner, auth credentials, outbound restrictions, auditing, and idempotency.

### Scenario 10 — Sidecarless

A system has many small pods needing ubiquitous mTLS while only a few services need L7 policies.

**Hint:** Consider node-level L4 dataplanes and selective L7 waypoints if tooling supports them. Measure overhead and failure domains rather than treating sidecarless as zero cost.

## 27. Adoption Decision Checklist

### Need
- [ ] A concrete problem exists beyond wanting to use new technology.
- [ ] Need unified workload identity/mTLS, traffic policies, or telemetry at sufficient scale.
- [ ] Compared against DNS, API gateways, CNI, NetworkPolicy, client resilience, and OpenTelemetry.
- [ ] Baselines and measurable goals exist.

### Architecture
- [ ] Known which workloads/namespaces join the mesh and the actual data path.
- [ ] Known enforcement points for L4, L7, ingress/egress, and bypass paths.
- [ ] Contract compatibility ensured for canaries/rolling updates.
- [ ] Applications still handle business state, idempotency, transactions, and authorization.
- [ ] Retries, timeouts, and circuit breaking have clear owners.

### Operations
- [ ] Platform owner, security reviewer, on-call rotation, and runbooks exist.
- [ ] GitOps/config review, policy canaries, and rollback methods exist.
- [ ] Certificate, trust domain, rotation, and expiry management in place.
- [ ] Tested proxy/control-plane outages and pod lifecycles.
- [ ] Measured p95/p99, CPU, RAM, and telemetry costs under load.
- [ ] Alerts and diagnostics cover policy/TLS/routing failures.

### Effectiveness
- [ ] Pilot proved benefits tied to the initial problems.
- [ ] Did not push tail latency/error rates past budgets.
- [ ] Operational overhead and failure blast radius are acceptable.
- [ ] Exit criteria defined to expand, pause, or remove the mesh if unsuitable.

## 28. Key Takeaways

1. **A mesh is a communication management layer, not a business logic layer.**
2. **Data plane handles traffic; control plane distributes policies, endpoints, and identities.**
3. **mTLS, traffic routing, policies, and telemetry** are common benefits, depending on implementation and data path.
4. **Kubernetes Service/DNS already handles basic discovery**; you do not need a mesh just to call services by name.
5. **A mesh does not guarantee distributed transactions, exactly-once delivery, semantic compatibility, or user authorization.**
6. **Bad retries can duplicate side effects**; idempotency still belongs to the owning business service.
7. **Sidecar, sidecarless, and ambient all carry costs**, with differing CPU/RAM footprints and failure domains.
8. **Operational costs are significant:** control planes, certificates, policies, proxies, telemetry, and troubleshooting.
9. **Base adoption on evidence and measurable pilots**, not container counts or hype.
10. **Complexity must be proportional to requirements.** A microservices architecture can be completely sound without a service mesh.
