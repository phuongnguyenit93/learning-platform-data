# Client-Side and Server-Side Service Discovery

> **Topic:** Software Design Architecture System Architecture Microservices  
> **Knowledge Branch:** Discovery and Routing  
> **Objective:** Understand how one service finds a healthy, serving instance of another service; distinguish client-side service discovery from server-side service discovery; design registries, DNS, load balancing, health checks, routing, and failover suited to the deployment environment.

## 1. Why Must Distributed Architectures Perform Service Discovery?

In a single-process application, module A calls module B via a known function or interface. In a multi-process architecture, the Ordering service needs to call Pricing or Inventory over the network. However, the actual address of each instance is not fixed: containers restart, pods are recreated, autoscalers add or remove replicas, nodes fail, canary environments open, and deployment regions may switch.

For example, Pricing has three instances:

~~~text
pricing-1  10.20.1.14:8080
pricing-2  10.20.2.51:8080
pricing-3  10.20.3.76:8080

Ordering needs to call "pricing" — do not hard-code an IP in code.
~~~

**Service discovery** is the mechanism that turns a service's **logical identity**, such as `pricing`, into one or more usable **runtime endpoints**. It answers: “Which instances can currently receive requests for this service?” The system must then also decide **which instance is chosen**, **when it is considered unhealthy**, **which network path to use**, and **how to handle stale addresses**.

The discovery problem is not just storing an IP list. In real operations, it is closely tied to service registration, health/readiness, endpoint lifecycle, load balancing, routing policy, security identity, connection pooling, and observability.

### Learning Objectives

Learners can:

- Distinguish logical service name, service instance, service registry, DNS, endpoint, and network load balancer.
- Describe the request call sequence in **client-side discovery** and **server-side discovery**.
- Identify the responsibilities of the caller, registry, proxy/gateway, and orchestration platform.
- Choose a model based on client capabilities, system scale, programming languages, and operational requirements.
- Design the register → ready → serve → drain → deregister lifecycle and prevent calling failed instances.
- Explain how DNS/Kubernetes Service/EndpointSlice, service mesh, gateway, and load balancing work together.
- Handle stale endpoints, DNS caching, connection reuse, retry storms, circuit breaking, zone affinity, and canary routing.
- Outline a rollout plan, measurement, failure testing, and rollback-capable migration.

## 2. Foundational Concepts

| Concept | Practical Meaning | Example |
| --- | --- | --- |
| **Logical service name** | Stable name representing a capability | pricing, inventory, payment |
| **Service instance** | A specific running copy of the service | pricing pod 10.20.1.14:8080 |
| **Endpoint** | Address and port routed to, sometimes including protocol/metadata | HTTPS 10.20.2.51:8443 |
| **Service registry** | Source of truth for instances and status/tags | A service catalog with registration and leases |
| **Registration** | Adding an instance to the discoverable list | pricing-2 registers its endpoint |
| **Discovery query/watch** | Looking up or watching updates to the instance list | resolve("pricing") |
| **Load balancer** | Selects a target among eligible endpoints | round-robin, least requests |
| **Health check** | Determines whether an instance can operate; distinguish liveness/readiness | GET /ready |
| **Service DNS** | Resolves a service name into an address or address list via DNS | pricing.svc.cluster.local |
| **Proxy/gateway** | Intermediary that receives requests and finds/selects a target | L7 reverse proxy, ingress, sidecar |
| **Routing policy** | Rules for picking instance, version, zone, tenant, or region | 10% traffic to canary |
| **Service identity** | Security identity of a workload, not necessarily an IP | mTLS certificate/workload identity |

A **registry** can feed data to a client library or to a proxy. **Load balancing** can occur at the client, at a proxy, or in a network component. **DNS** is just a name-resolution mechanism and does not by itself enforce all balancing, retry, health, and version policies.

### 2.1. Do not equate a service name with an IP

A service name expresses stable meaning aligned with organizational structure or business domain; an IP/port is a point-in-time runtime detail. Configuration should generally hold a **logical destination** or stable DNS name, not a hard-coded list of instances.

Example:

~~~text
Intent in code:
    pricing.quote(order)

Details that may change beneath infrastructure:
    https://10.20.1.14:8443
    https://10.20.2.51:8443
    https://10.20.3.76:8443
~~~

Even with a registry, the caller must still know Pricing's **API contract**: endpoints, schema, authentication, timeouts, version, and error semantics. Discovery solves **where** to find it, not the API contract of **what** it does.

### 2.2. Control plane and data plane

A useful perspective:

- **Control plane:** receives registrations, health, configuration, topology, endpoint discovery, and routing policies.
- **Data plane:** actually forwards requests/responses and data between services.

If the control plane temporarily stops operating, a well-designed system can still serve requests using configuration/endpoints already synchronized within a reasonable window, though topology, policy, or certificate updates may be delayed. Nothing is guaranteed unconditionally: behavior when the registry is unavailable depends on cache, lease, and infrastructure design.

## 3. What Is Client-Side Service Discovery?

In **client-side discovery**, the calling application (or a library/proxy logically inside the client-side scope) retrieves the instance list and **selects the target itself** to send the request. The calling system is responsible for load balancing, typically coordinating with health results, zones, and retry rules.

### 3.1. Request sequence

~~~text
              (1) register/heartbeat
[Pricing instance A] -------------------+
[Pricing instance B] -------------------+--> [Service Registry]
[Pricing instance C] -------------------+
                                              ^
                                              | (2) resolve / watch pricing
                                              |
[Ordering service] ---- discovery client -----+
       |
       | (3) list: A, B, C
       | (4) select B per load-balancing policy
       +----------------------------------> [Pricing B]
       <---------------------------------- response
~~~

A typical flow:

1. Pricing instances are registered when ready to accept traffic.
2. The registry or endpoint management system reflects status/metadata.
3. Ordering queries the registry or receives an update stream of Pricing instances.
4. The load-balancing client inside Ordering filters eligible endpoints and picks one.
5. Ordering establishes/sends the request directly to that endpoint.
6. When an instance fails, Ordering may temporarily exclude it, select another target, or return an error per deadline/retry policy.

Querying the registry on **every request** is not mandatory. Libraries usually maintain a cache and receive updates via polling/watch to prevent the registry from becoming a bottleneck.

### 3.2. What responsibilities does the caller bear?

In this model, the caller or SDK must properly handle:

- Resolving the logical service name to endpoints.
- Caching the list, setting refresh intervals, and handling stale caches.
- Choosing an endpoint by algorithm, metadata, zone, or appropriate version.
- Creating connections and reusing connection pools properly.
- Setting reasonable timeouts, deadlines, and retries when endpoints fail.
- Propagating TLS, authentication, and tracing info.
- Managing circuit breaker/outlier state if the system uses them.
- Tracking metrics per logical service and per selected endpoint.

Consequently, client-side discovery provides high control but can make **multi-language SDKs** complex. If each team writes a different endpoint selection algorithm, system-wide policies easily become inconsistent.

### 3.3. Advantages

- **Eliminates an extra proxy hop** when the caller actually sends directly to the chosen instance.
- **Active target selection:** the application can use request info, affinity, zone, or workload type.
- **Smart client-side balancing:** combines local stats, circuit breakers, and concurrency limits.
- **Well-suited for long-lived connections/gRPC** if the client understands multiple endpoints and actively distributes streams/connections.
- **Does not require a shared LB as a common data-plane bottleneck**, though the registry/control plane remains a shared component.

### 3.4. Disadvantages and trade-offs

- Every client library must support discovery, caching, updates, and balancing algorithms.
- Logic can diverge across Java, Go, Node.js, Python, and mobile clients.
- Clients need access to the registry or an endpoint source; access rights and availability of that source must be protected.
- Changing routing strategies may require updating SDKs or broadly distributing configs.
- During rapid topology changes, stale caches easily cause some clients to call departed endpoints.
- Hard to enforce central policies across all callers without an independent enforcement mechanism.

**Best suited** when callers are controlled by the organization, a solid SDK/platform layer exists, flexible routing is needed, and reducing dependency on a shared L7 proxy tier is desired.

## 4. What Is Server-Side Service Discovery?

In **server-side discovery**, the client only knows a **stable address** for the service, such as a load balancer, gateway, or virtual IP. An infrastructure component receives the request, retrieves/receives the backend list, and **selects the instance**. “Server-side” in this terminology denotes intermediary-mediated backend selection; it does not necessarily mean the target application servers discover each other themselves.

### 4.1. Request sequence

~~~text
[Pricing instances] ---- registration/health ----> [Registry / Endpoints]
                                                       |
                                                       | backend list
                                                       v
[Ordering] ---> [pricing.internal / proxy / LB] ---> [Pricing B]
                 ^ stable address                 backend selected
                 |
                 +-- client doesn't need IP of each Pricing instance
~~~

A request passes through these steps:

1. Ordering sends to Pricing's logical address or stable DNS name.
2. The proxy/LB receives the request and holds info on eligible backends.
3. The proxy/LB chooses a target per policy: round-robin, least requests, weights, zone, health...
4. The proxy forwards and manages the connection to the backend.
5. When a backend leaves the system, the proxy updates its pool, stops new routing to it, and may drain connections.
6. The caller receives the response per the standard API contract.

### 4.2. Advantages

- Simpler callers; standard HTTP/gRPC clients can be used.
- Centralized policy: health, canary, traffic splitting, retries, or rate limits if supported by the proxy.
- Useful when many programming languages, partners, and hard-to-manage clients exist.
- Provides a central place for logging, metrics, TLS termination, or access control as needed.
- Backends can change with little or no client code changes.

### 4.3. Disadvantages and trade-offs

- Adds a proxy/virtual service layer that must be operated, monitored, and made HA.
- Depending on the load balancing layer, may add latency, bandwidth consumption, and intermediate resource usage.
- A poorly configured proxy/data plane can become a bottleneck or amplify errors.
- Some intelligent decisions based on caller business context are hard to put in a proxy without appropriate contracts/metadata.
- Connection reuse can skew traffic if the LB only balances at the connection level rather than request level.
- Canary, sticky sessions, tenant affinity, and policies across multiple proxy layers can conflict if not aligned.

A proxy is not necessarily a **single point of failure**: it can run multiple replicas, route via other load-balancing infrastructure, or operate distributedly. However, real topology and failover must be proven, not assumed just because “there is an LB so it's always safe”.

## 5. Direct Comparison of the Two Models

| Aspect | Client-side discovery | Server-side discovery |
| --- | --- | --- |
| Who fetches/receives the instance list? | Caller's client library/SDK | Proxy, LB, or routing infrastructure |
| Who selects the instance? | Caller | Intermediate layer |
| Address caller typically invokes | A specific endpoint after resolution | Service's stable name/address |
| Application complexity | Higher; SDK needs discovery logic | Lower; app usually only knows service URL |
| Infrastructure complexity | Registry/control plane; client policies | Proxy/LB, backend health, routing config |
| Caller-context routing | Flexible if SDK supports it | Depends on metadata reachable by the LB |
| Centralized policy governance | Needs unified SDK/config | Usually more straightforward |
| Performance | Can omit a proxy hop | May add a hop; some L4/VIP mechanisms are very efficient |
| Multi-language client support | Requires SDK per runtime | Easy to use with standard clients |
| Failover | Client must detect and re-select | Proxy re-selects backend, caller still needs timeout |
| Typical example | SDK queries/watches registry then connects to pod IP | Reverse proxy/gateway/Kubernetes Service VIP |
| Risks | Stale cache, divergent policies, registry access | Bottleneck, proxy failure, stale backend config |

This table describes two **endpoint selection patterns**, not absolute product labels. Many systems combine both: the app calls a stable DNS name, a local proxy beside the app finds and chooses an instance, and the data plane forwards the request.

### Decision questions

- Are all clients fully within the development organization's control?
- How many languages or runtimes require an SDK?
- Are there routing requirements by zone, version, tenant, workload, or access permissions?
- Do you want canary and policy changes without redeploying clients?
- What is the registry/control plane's availability and caching mechanism?
- Is a proxy hop significant within the latency budget?
- How many long-lived connections use each endpoint?
- Who is on-call when routing or the backend list goes wrong?

## 6. Service Registry: Who Registers, Keeps, and Removes Instances?

A registry is a data source of **instances permitted to receive requests**. Not every platform uses a standalone registry: an orchestrator can manage endpoints itself and expose discovery via DNS/API.

### 6.1. Self-registration

The application registers itself with the registry at startup, renews leases/heartbeats, and actively deregisters on shutdown.

~~~text
Instance starts
    |
    v
Load config, connect dependencies
    |
    v
Register instance/lease
    |
    v
Heartbeat / renew lease
    |
    v
Drain / deregister on shutdown
~~~

**Pros:** the application can easily register business metadata or custom readiness.

**Trade-offs:** application code must understand the registry, heartbeats, leases, and deregistration. When a process is hard-killed, the deregister call may not run; the registry needs TTL/health or an independent failure detection mechanism.

Key point: **do not advertise readiness too early**. A process listening on a port does not mean it has loaded config, initialized connections, and is eligible to serve.

### 6.2. Third-party registration

Deployment infrastructure/orchestrator/agent observes instances and updates the registry. The application only needs to provide standard liveness/readiness or metadata.

~~~text
Deploy controller / node agent / orchestrator
        |
        +--> observe instance lifecycle
        +--> evaluate readiness
        +--> update endpoint registry
                          |
                          v
                  Consumers / proxies
~~~

The advantage is reduced application coupling to the registry, well-suited for polyglot environments. In return, the platform layer must be operated properly, have a clear source of truth, and monitor update delays.

### 6.3. What should a discovery registry store?

Typically at minimum:

- Logical service name and namespace/environment.
- Instance ID stable across a single run's lifecycle.
- Endpoint address, port, protocol.
- Availability/readiness or lease information.
- Metadata needed for routing: version, zone, region, capability, weight.
- Update timestamp and TTL if lease-based.
- Permissions for registering, modifying, and querying.

Do not treat a registry as an arbitrary directory where any application can overwrite another's endpoints. Authentication, authorization, and change auditing are required.

### 6.4. Consistency and update latency

Endpoint lists may **not be instantaneously consistent** across the registry, client caches, DNS caches, and proxies. An instance may already be removed from the registry while a caller still holds an old connection or cached address.

Therefore, discovery does not replace timeouts, retries, readiness, and graceful shutdown. Components must tolerate calling an endpoint that has just become unavailable for a brief window.

## 7. Health Checks, Readiness, Liveness, and Graceful Shutdown

This is the part most easily overlooked in service discovery.

### 7.1. Liveness vs. readiness

- **Liveness:** Is the process alive in the sense required for self-recovery/restart?
- **Readiness:** Can the process accept **new requests** yet?
- **Startup condition:** Has the process completed its required initialization phase?

An application that is running but waiting for required connections, still warming caches, or draining may be **alive but not ready**. Liveness that is too “sensitive” to transient dependencies easily causes mass restarts during an incident. Readiness also needs to align with real flows: if all pods remove themselves from endpoints when one shared dependency fails, it can worsen the situation.

### 7.2. Bringing an instance into traffic

~~~text
STARTING
   |
   | load config, secrets, app, local state
   v
READY
   |
   | advertised by registry / endpoints
   v
SERVING
   |
   | preStop / shutdown signal / planned rollout
   v
DRAINING
   |
   | stop new traffic, finish in-flight requests
   v
STOPPED
~~~

During a rolling update, new instances should reach readiness before completely replacing old instances. When terminating an instance, readiness should generally be withdrawn or registration stopped **before** closing in-flight connections, waiting an appropriate propagation/draining interval before exiting completely.

Exact ordering depends on the runtime, proxy, network, and platform. There is no single default drain duration right for all workloads, especially with long-lived HTTP streaming, WebSocket, or gRPC.

### 7.3. Stale discovery must be treated as a normal error

Even with good health checks, there is still a window where:

1. An instance starts failing.
2. The health check has not detected it yet.
3. The registry/proxy/client still treats the endpoint as ready.
4. New requests keep arriving and failing.

Deadlines, connection timeouts, bounded retries, circuit breakers, and/or outlier detection are needed as appropriate. These mechanisms **complement**, not replace, service discovery.

## 8. Load Balancing After Discovery

Discovery finds the endpoint set; **load balancing** decides the target for each connection or request.

### 8.1. Common policies

| Policy | Idea | When useful | Watch-outs |
| --- | --- | --- | --- |
| Round-robin | Pick sequentially | Backends are relatively uniform | Does not account for differing request weights |
| Random | Pick randomly | Simple, many similar backends | Statistical variance |
| Least connections / least requests | Pick target with least active load | Request durations vary | Must understand the metric and balancing level |
| Weighted | Distribute traffic by weight | Heterogeneous capacity, canary | Weight changes must be controlled |
| Consistent hashing | Same key tends to hit same target group | Cache locality, affinity | Skew/hot keys and remapping on topology changes |
| Zone-aware/locality | Prefer same zone/region | Reduce cross-zone latency/cost | Must not break failover capability |
| Adaptive/outlier-aware | Use latency, error, load signals | Complex systems, large scale | Bad policy can cause oscillation or amplify failures |

No algorithm is optimal for every workload. A very fast read request and a 30-second job should not be judged evenly distributed just by looking at the same “connection count” metric.

### 8.2. Load balancing at connection level or request level?

With TCP/L4 LBs, the backend decision may occur when **establishing the connection**. One HTTP/2 or gRPC connection can carry many requests/streams to the same backend, causing uneven distribution even if initial connection counts were balanced.

L7 proxies can decide per request depending on protocol/configuration. Client-side LBs must also understand connection pools keeping multiple connections or multiplexing requests over one channel. Do not evaluate load balancing solely by saying “there are three pods yet the first pod is super hot” while ignoring connection reuse and sticky affinity.

### 8.3. Timeouts and retries must not violate correctness

If a request fails on endpoint A, retrying B can reduce errors, yet:

- The original request might **have already executed** even though the caller timed out.
- Repeating a payment, reservation, or email command can cause duplicate side effects.
- Retrying at both client and proxy simultaneously can multiply attempts.
- When many backends are overloaded, retries can create a storm.

Use **idempotency keys**, retry budgets, end-to-end deadline propagation, backoff/jitter when appropriate, and policies against auto-retrying unsafe operations lacking protection.

## 9. DNS-Based Discovery

DNS is a common way for applications to call a stable service name instead of a specific IP.

~~~text
Ordering:
    https://pricing.internal

DNS:
    pricing.internal -> 10.40.0.12

Network/LB:
    10.40.0.12 -> Pricing instances
~~~

There are two important variants:

1. DNS returns a **virtual IP/load balancer** address. The client connects to the stable address, infrastructure selects the backend: leans toward server-side balancing.
2. DNS returns **multiple instance addresses**. The client/runtime receives the address set and chooses/connects: closer to client-side endpoint selection, depending on actual resolver and library behavior.

### 9.1. Tricky aspects of DNS

- **TTL and caching:** resolvers, OS, JVM, libraries, and proxies may cache differently.
- **Record updates:** a DNS change does not mean every client switches immediately.
- **Open connections:** DNS changes, yet connection pools may keep using old endpoints.
- **Multiple A/AAAA records:** do not assume every client will distribute requests evenly or handle errors well.
- **Negative caching:** not-found results may be temporarily cached.
- **SRV/service-specific metadata:** can represent port/priority in some models, though not all clients support it.
- **Security:** DNS spoofing, record modification permissions, and resolver trustworthiness must be evaluated per environment.

DNS is very useful for reducing coupling, but good load balancing and failover require knowing **actual HTTP/gRPC client behavior**, not just inspecting DNS records.

### 9.2. Java and DNS caching example

A Java HTTP client maintaining a connection pool typically resolves names when creating new connections; subsequent requests may reuse a connection without performing a new DNS lookup. If an old pod is deleted, requests over stale connections can fail before the pool updates.

When troubleshooting “DNS changed but traffic still goes to the old backend”, check:

- DNS caching in the client/JVM and resolver.
- Lifetime/idle timeout of pooled connections.
- Health checks and failed connection detection.
- Graceful shutdown and propagation delay.
- Retry counts, request idempotency, and logs of the actual selected endpoint.

Do not blindly set an extremely low DNS TTL without measuring impact on resolvers and DNS infrastructure; a low TTL also does not force open connections to switch targets.

## 10. Kubernetes: Service, EndpointSlice, and Headless Service

Kubernetes provides building blocks so applications usually do not need to deploy their own separate registry.

### 10.1. Standard Service and virtual IP

A Service selects a group of pods/endpoints per configuration and provides a stable DNS name. Depending on networking mode, traffic to the Service IP is distributed to backends by the cluster's data-plane components (such as kube-proxy, IPVS/eBPF mechanisms, or equivalent solutions).

~~~text
[Ordering Pod]
      |
      | HTTP https://pricing.default.svc.cluster.local
      v
[Kubernetes Service DNS/ClusterIP]
      |
      +--------> [Pricing Pod 1]
      +--------> [Pricing Pod 2]
      +--------> [Pricing Pod 3]
      ^
      |
  endpoint/readiness state
  maintained by controller
~~~

From application code's perspective, the client uses **a service name**; infrastructure handles backend selection. This is usually a practical example of server-side service discovery/balancing at the network layer. However, the term “server-side” does not mean traffic necessarily passes through a central HTTP proxy; in a cluster it may be a NAT/L4 dataplane.

### 10.2. EndpointSlice and readiness

Cluster-managed endpoint objects reflect backend addresses alongside relevant conditions. When a pod changes readiness state, the endpoint controller/data plane updates traffic paths.

This **does not completely eliminate race conditions** when a pod is about to stop. Proper readiness probes and draining procedures are needed to reduce errors during rolling deploys, node failures, or autoscaling.

### 10.3. Headless Service

A headless Service does not provide a typical load-balancing ClusterIP; DNS can return the corresponding pod/endpoint addresses directly. The application or library receives the target set and decides how to connect. This pattern suits systems needing awareness of specific instances, such as clustered databases or clients with custom balancing logic.

~~~text
Client resolver:
    pricing-headless.default.svc.cluster.local
        |
        +--> 10.20.1.14
        +--> 10.20.2.51
        +--> 10.20.3.76

Client/lib decides which target to connect to.
~~~

Do not choose headless simply to “optimize performance”. You must have matching strategies for DNS updates, endpoint failures, load distribution, and connection pooling.

### 10.4. Ingress/Gateway differs from internal service discovery

**Ingress/Gateway API/L7 gateways** typically receive external traffic or handle complex HTTP routing; **Service** provides a stable way to route to in-cluster workloads. Some gateways are also used for east–west traffic, but API entry points and internal discovery layers must be distinguished.

A system may use a Gateway for public clients, Kubernetes Services for internal traffic, and optionally a service mesh for mTLS/tracing policies. You do not need to route all internal communication through an API gateway just because you have many microservices.

## 11. Service Mesh and Blended-Boundary Cases

A service mesh typically provides a proxy/data plane and a control plane to distribute endpoints and policies. The application calls a service name or a local proxy; the proxy decides the upstream instance, retries, mTLS, and telemetry depending on configuration.

~~~text
[Ordering App]
      |
      v
[Local data-plane proxy]
      |
      | endpoint discovery/routing policy from control plane
      v
[Remote data-plane proxy / Pricing App]
~~~

Here, the question “client-side or server-side?” is not strictly binary:

- **From application code's perspective:** the app does not select the backend itself, resembling server-side abstraction.
- **From the data plane's perspective:** the proxy beside the client directly picks an upstream from the distributed list, which is **proxy-side discovery/load balancing**.
- **From the platform's perspective:** the control plane supplies topology/policies, while the data plane enforces them.

Therefore, describe **who decides the endpoint and at which layer**, rather than forcing every mesh deployment into a single simplistic label.

### 11.1. When does a mesh provide value?

- Many services/languages require unified mTLS and identity policies.
- Desire to observe traffic and adjust routing without modifying every client.
- Need canary, fault injection, retries, or traffic splitting with consistent rules.
- The platform team has the capacity to monitor and upgrade proxies/control plane.

### 11.2. Costs that must not be overlooked

- Increases the number of components and configurations to operate.
- Easy to duplicate retries/circuit breakers between SDKs and proxies.
- Incurs CPU/memory overhead, latency, and connection behavior changes.
- Misconfigured policies can have a wide blast radius.
- Tracing and errors introduce another layer to inspect.
- Certificate rotation, identity, and sidecar lifecycles must be managed.

Do not adopt a mesh just to avoid configuring a URL. Choose the lightest infrastructure layer that meets real needs.

## 12. End-to-End Example: Ordering Calling Pricing and Inventory

Suppose an e-commerce system has:

- **Ordering:** accepts and manages orders.
- **Pricing:** quotes prices and computes totals.
- **Inventory:** checks or reserves stock.
- **Gateway/BFF:** receives requests from web/mobile.

For simplicity, consider two read/check calls to Pricing and Inventory in one interaction. If distributed transactions must be created, business rules and sagas must be designed separately; discovery does not solve data consistency.

### 12.1. Option A — client-side discovery

~~~text
Browser --> Gateway --> Ordering
                          |
                          +--> Registry: resolve("pricing")
                          |        |
                          |        +--> pricing-A, pricing-B, pricing-C
                          |
                          +--> select pricing-B --> Pricing B
                          |
                          +--> Registry/cache: resolve("inventory")
                                   |
                                   +--> inventory-A, inventory-B
                          |
                          +--> select inventory-A --> Inventory A
~~~

Ordering uses a discovery SDK and load balancer. When Pricing B fails to respond, the SDK marks it failed or updates the list, considering another endpoint per timeout/retry policy. Ordering must still handle Pricing errors properly: it must not assume a price is valid on its own.

### 12.2. Option B — server-side discovery

~~~text
Browser --> Gateway --> Ordering
                          |
                          +--> pricing.internal --> Pricing LB --> Pricing B
                          |
                          +--> inventory.internal --> Inventory LB --> Inventory A

LB/backend discovery is responsible for picking an instance.
Ordering only calls logical service addresses.
~~~

Ordering needs no knowledge of individual instances. Changing replica counts or shifting to a canary version mainly resides in platform/proxy configuration. Yet if Pricing LB fails, Ordering must still have timeouts/business fallbacks or return an error; a stable name cannot be assumed to guarantee absolute availability.

### 12.3. Option C — Kubernetes Service

~~~text
Order pod
   |
   +-- https://pricing:8443 ---> Service ClusterIP
   |                                      |
   |                                  Pricing Pods
   |
   +-- https://inventory:8443 -> Service ClusterIP
                                          |
                                      Inventory Pods
~~~

Application code only knows logical service names; the platform maintains endpoint lists; readiness and the network data plane handle most discovery/routing. If sophisticated L7 header-based canary, mTLS, or weighted routing is needed, a gateway/mesh can be added within the right scope.

### 12.4. What all three options require

- API contracts, versions, and inter-service identity/trust.
- Timeouts and deadlines aligned with the end-to-end latency budget.
- Readiness states so unready instances are not routed traffic.
- Controlled retries and idempotency for actions with side effects.
- Distributed tracing, metrics, and logs recording logical/instance destinations.
- Safe endpoint switching, rolling updates, and draining.
- Dependency-unavailable scenarios and appropriate user handling.

## 13. Infrastructure-Agnostic Java/Spring Design Example

### 13.1. Business code does not need to know IPs

~~~java
public interface PricingClient {
    Quote calculateQuote(QuoteRequest request);
}

public final class CheckoutApplication {
    private final PricingClient pricingClient;

    public CheckoutApplication(PricingClient pricingClient) {
        this.pricingClient = pricingClient;
    }

    public CheckoutPreview preview(Cart cart) {
        Quote quote = pricingClient.calculateQuote(
            new QuoteRequest(cart.items()));
        return CheckoutPreview.from(cart, quote);
    }
}
~~~

The application depends on a domain-meaningful interface. An infrastructure adapter decides how to execute the HTTP call and find the endpoint. This enables swapping discovery strategies without modifying core business logic.

### 13.2. Client-side discovery adapter — pseudocode

~~~java
public final class RegistryAwarePricingClient implements PricingClient {
    private final DiscoveryClient discovery;
    private final EndpointPicker picker;
    private final HttpTransport transport;

    @Override
    public Quote calculateQuote(QuoteRequest request) {
        // Discovery returns a snapshot that may be stale.
        List<Endpoint> endpoints = discovery.resolve("pricing");
        Endpoint selected = picker.chooseHealthyCandidate(endpoints);
        if (selected == null) {
            throw new UpstreamUnavailableException("pricing");
        }

        // Transport applies TLS, deadline, telemetry, error mapping.
        return transport.post(
            selected.url("/v1/quotes"), request, Quote.class);
    }
}
~~~

This is **illustrative pseudocode**, not a real SDK with these exact methods. A real system must handle caching, watches, pools, retries, endpoint health, authorization, concurrency, and empty-list conditions. A single resolve-and-pick call must not be considered sufficient for production.

### 13.3. Server-side discovery adapter — pseudocode

~~~java
public final class StableAddressPricingClient implements PricingClient {
    private final HttpTransport transport;
    private final URI serviceBaseUri; // https://pricing.internal

    @Override
    public Quote calculateQuote(QuoteRequest request) {
        return transport.post(
            serviceBaseUri.resolve("/v1/quotes"),
            request,
            Quote.class);
    }
}
~~~

The transport does not choose backend IPs itself. DNS/LB/proxy/infrastructure resolves the actual target. Connection pools, per-request deadlines, and status/error mapping must still be managed.

### 13.4. Environment-specific configuration

~~~yaml
# Illustrative example, not the syntax of a specific product.
clients:
  pricing:
    logicalName: pricing
    baseUrl: https://pricing.internal
    timeoutMs: 800
    maxAttempts: 1
~~~

Do not copy timeout values or retry counts from examples into production; measure latency, operation semantics, and total time budgets. Any retries at the LB/mesh tier must be accounted for alongside application retries.

### 13.5. Testing swapping discovery adapters

Tests can include:

- **Unit tests:** mock `PricingClient` to verify business rules without depending on a registry.
- **Contract tests:** verify requests/responses match the API version.
- **Integration tests:** run the adapter against a test registry/proxy with instances starting and stopping.
- **Failure tests:** temporary registry disconnect; endpoint timeouts; service scaling from 3 down to 1 replica.
- **Latency tests:** measure end-to-end requests with realistic connection reuse and routing policies.

In the server-side option, test LB/proxy behavior separately. In the client-side option, test the discovery SDK, cache invalidation, and selection policy.

## 14. When Endpoints Change: Typical Failure Scenarios

### 14.1. Instance disappears yet remains in cache

**Symptom:** after autoscaling down, a portion of requests hit old IPs and get connect timeouts/resets.

**Possible causes:** slow registry updates, DNS TTL/caching, connection pools holding connections, incomplete drain, or clients not handling endpoint failures.

**Remediation:** readiness/deregister before killing; cache refresh/watch; connection failure handling; safe retries; measure propagation time; reduce keep-alive duration if backed by evidence. Do not just raise timeouts.

### 14.2. Registry outage

**Client-side:** clients with caches can continue calling known endpoints for a while; new instances are hard to discover, and old instances may be called too long.

**Server-side:** proxies holding a backend list can continue operating, though they cannot update new endpoints or health metadata if the control plane is disrupted.

Design should clarify **fail-open/fail-closed** behavior per scenario, maximum acceptable staleness, behavior when no endpoints exist, and signals alerting operators that the registry is failing. Do not let instances fall back to an arbitrary unverified list when the registry fails.

### 14.3. Scale-out yet traffic piles onto old pods

**Possible causes:** L4 LB balances by connection, clients use a few long-lived connections, sticky routing, or HTTP/2/gRPC multiplexing. New pods are READY yet receive few requests.

**Investigation:** request count/active connections per pod, client connection pool behavior, L4/L7 mode, weights, readiness, and DNS records.

**Remediation:** adjust balancing level, connections, request-balancing policies, or connection distribution appropriately; do not assume adding replicas automatically yields linear throughput scaling.

### 14.4. Retry storm when upstream is overloaded

**Symptom:** rising latency, many 503s/timeouts, upstream traffic multiple times higher than original requests.

**Causes:** caller, gateway, and mesh retrying together; unhealthy instances repeatedly re-routed to; health thresholds causing flapping.

**Mitigation:** retry budgets, path-wide attempt limits, backoff/jitter for eligible operations, admission control, circuit breakers, and graceful degradation. For payments or writes, verify idempotency.

### 14.5. “Same region yet cross-region detour” incident

When endpoint lists lack zone/locality tags or preference policies are misconfigured, clients may make cross-region calls even when local backends are healthy. Network costs and latency rise; if a strict “same-zone only” policy is set, failover may break when that zone fails.

Understand locality definitions, fault-tolerance requirements, per-zone capacity, and conditional failover.

### 14.6. Canary receives too much or too little traffic

A 10% weight on an LB does not necessarily translate to exactly 10% of requests at every moment, especially with sticky sessions, connection-level distribution, multiple proxy layers, and low traffic volume. Measure **actual traffic at the backend and per user/request class**; do not just check that `weight: 10` is written in config.

## 15. Discovery Does Not Replace Business Policy Routing

Endpoint discovery, load balancing, and business decisions are separate layers:

- **Discovery:** which instances are currently available to serve?
- **Load balancing:** which instance should this request go to?
- **Traffic management:** which version, zone, canary, or production?
- **Authorization:** is the caller allowed to invoke this capability?
- **Business routing:** which tenant, warehouse, or account does the order belong to? Does it need routing based on data ownership?

For example, an Order for tenant A may only be processed in storage region A due to data regulations. If requests are randomly round-robined across all regions, that may violate rules even if all endpoints are healthy. Tenant/shard/region routing requires its own model and clear contract.

**Do not use a registry as a business authorization system.** The registry can hold metadata supporting routing, yet permission checks, data placement, and business correctness must still be enforced at the appropriate layer.

### Shard-aware and stateful services

Stateful services cannot always route to any arbitrary instance. A database cluster has primary/replicas, a stream processor has partition ownership, and a session store has sharding rules.

Client-side discovery can help because the client holds the routing key; a server-side proxy can also enforce key-based routing if configured. Distinguish “many identical instances” from “nodes owning different data”.

## 16. Multi-Region, Failover, and Disaster Recovery

### 16.1. Regional discovery

A common structure:

~~~text
Ordering in region-A
      |
      +--> Pricing region-A (preferred)
      |
      +--> Pricing region-B (failover, when permitted)
~~~

Must determine:

- Is processing tenant data in another region allowed?
- Latency, consistency, and data replication constraints.
- Failover based on instance health or whole-region health?
- Will shifting to the standby region overload that region?
- Does changing routing require approval/an operational switch?
- Is there a failback mechanism to the primary region that avoids oscillation?

Discovery only supplies endpoints; a **DR plan** must cover data, capacity, permissions, verification, and drills. You cannot declare multi-region readiness merely because a DNS name can point to another region.

### 16.2. Global load balancing

External internet clients may traverse geo-DNS, global traffic managers, or edge LBs. From there traffic enters a regional gateway and reaches internal Services. Each layer decides using different data: geography, latency, health, tenancy, version, and network reachability.

Map out the *request journey* clearly to avoid three layers of retries and conflicting region-selection policies.

## 17. Service Identity, TLS, and Security

When IP addresses constantly change, **IP is not a reliable security identity**. The system needs to know which caller is connecting and which server is actually providing the authorized capability.

### 17.1. Principles

- Use appropriate TLS to protect transport.
- Verify server identity upon connecting, not merely that TCP connected to an IP.
- For zero-trust models or sensitive internal communication, use mTLS/workload identity.
- The registry must control who can register or modify endpoints.
- Do not trust registration metadata self-published by an unauthenticated workload.
- Authorize service calls by identity/role rather than only by network or IP.
- Protect secrets, credentials, and certificate rotation lifecycles.
- Account for SSRF risks if endpoint discovery allows injecting out-of-scope URLs.

### 17.2. TLS with client-side discovery

A client may connect directly to an instance IP while verifying identity via logical service name/certificate. Design SNI and certificate SAN/trust policies accordingly; do not disable certificate verification simply because hostname and IP differ.

### 17.3. TLS with server-side proxies

There may be client → proxy TLS and proxy → backend TLS; termination or end-to-end encryption models must be defined. If a proxy can decrypt traffic, it must align with trust boundaries and data requirements. Do not treat “HTTPS outside the gateway” as proof that every internal hop is protected.

## 18. Observability: Knowing Where Requests Actually Went

During an incident, saying “Ordering called Pricing and failed” is insufficient. You must distinguish resolution errors, backend selection errors, network/TLS errors, timeouts, and business errors from Pricing.

### 18.1. Key metrics

| Group | Metrics to Track | Meaning |
| --- | --- | --- |
| Registry | registration count, lease failures, watch/poll latency | Is the endpoint source being updated? |
| Discovery client | resolve success, empty result, cache age, stale endpoint | Does the caller have a valid list? |
| Proxy/LB | healthy backend count, upstream errors, connection resets | Is the data plane routing to healthy targets? |
| Request | p50/p95/p99, error rate, retry attempts, timeout | Overall experience and generated load |
| Backend | traffic/CPU/memory/active requests per instance | Is load balanced and within capacity? |
| Lifecycle | pod readiness changes, drain duration, failed rollouts | Are instance changes dropping requests? |
| Locality | cross-zone traffic, region failover count | Cost and latency of region selection |
| Security | TLS handshake failures, denied calls, cert expiry | Identity or permission incidents |

### 18.2. Tracing

A sound trace may include:

~~~text
span: Browser -> Gateway
span: Gateway -> Ordering
span: Ordering -> Pricing (logical target)
  attributes:
    service.name = pricing
    net.peer.name = pricing.internal
    selected.endpoint = pricing-B
    retry.attempt = 1
span: Pricing quote calculation
~~~

Attribute names depend on the telemetry standard in use; the example illustrates traceable information rather than a mandatory schema. Do not attach high-cardinality labels to every metric if it drives high cost; endpoint/instance IDs may fit better in traces/logs while keeping cardinality in check.

### 18.3. Useful alerts

- Healthy endpoint count of a critical service drops below minimum threshold.
- Discovery resolve failures or empty responses spike.
- Backend selection failures despite endpoints existing in the registry.
- Retry rate surges relative to original requests.
- p99 latency increases specifically during rolling deployments.
- Abnormal cross-zone traffic or canary exceeding configured weight.
- A group of instances repeatedly flipping ready/unready (flapping).

Alerts should have owners and runbooks, avoiding hundreds of duplicate alerts when a single shared dependency fails.

## 19. Step-by-Step Design and Implementation Process

### Step 1 — Identify current topology

Draw the real request path:

~~~text
Client --> Edge Gateway --> BFF --> Ordering --> Pricing
                                  \--> Inventory
~~~

Note logical targets, resolution points, load balancing points, auth/TLS checks, retry layers, and stateful data components. If Kubernetes Services, an API gateway, or a mesh already exist, do not build a new registry without proving what functionality is missing.

### Step 2 — Define SLOs and constraints

- End-to-end request SLOs and latency budget.
- Replica counts, churn frequency, autoscaling bursts.
- Languages/runtimes that must be supported.
- Zones/regions and data residency.
- Network policies and registration/lookup permissions.
- Need for canary, traffic shifting, or sticky routing.
- Operational capacity of the team/platform.

### Step 3 — Choose a model per layer

An example decision table:

| Context | Option to Evaluate | Prerequisites |
| --- | --- | --- |
| Many HTTP services in one Kubernetes cluster | Service DNS + ClusterIP | Readiness, network policy, timeouts |
| Unified internal SDK, complex routing | Client-side discovery | Standard registry/SDK, cache/watch, telemetry |
| Many diverse clients needing shared policies | Proxy/server-side discovery | HA, capacity, and observability for proxy |
| Polyglot microservices with mTLS/complex routing | Service mesh or proxy layer | Mesh operational capability and consistent policies |
| Stateful/sharded systems | Discovery with ownership metadata | Key routing, consistency, and rebalancing |
| Public internet traffic | Edge/global LB + gateway | Rate limits, TLS, auth, and regional failover |

These are **candidates**, not rigid technology recipes.

### Step 4 — Design instance lifecycle

Clearly specify:

1. Instance starts up and passes readiness checks.
2. Registered/advertised under the logical service name.
3. Callers/proxies receive the new endpoint and begin distributing load.
4. When unhealthy or preparing to shut down, the endpoint is removed from the pool receiving new requests.
5. In-flight connections/requests drain within allowed bounds.
6. Instance stops, deregisters, or lease expires.
7. Residual traffic is handled via controlled timeouts/failover.

### Step 5 — Design resilience

- Per-request deadlines and retry budgets.
- Idempotency for commands with side effects.
- Circuit breakers or load-shedding by error type.
- Connection pool and DNS cache lifecycles.
- Behavior when the registry/control plane is unavailable.
- Routing behavior when a service temporarily lacks healthy endpoints.
- Cross-zone limits or locality-based failover.
- Points where traffic could loop or trigger storms.

### Step 6 — Run a pilot

Pick a low-risk dependency, using a feature flag or routing config that can revert to the old setup. Measure:

- p95/p99 and error rates before/after.
- Request distribution across individual instances.
- Time until a new instance begins receiving traffic.
- Failed requests during rolling restarts.
- Correctness of auth/TLS and identity.
- Debugging difficulty when proxies/registries fail.

### Step 7 — Fault testing and runbook completion

Use safely scoped tests:

- Kill an instance while it is receiving traffic.
- Mark unready and measure how long until traffic stops hitting the instance.
- Start an extra replica under load.
- Temporarily halt the registry/control plane or simulate query timeouts.
- Inject backend latency/503s to test retry storms.
- Shift canary weights and observe distribution.
- Establish long-lived HTTP/2/gRPC connections and perform a rollout.
- Simulate a zone becoming unreachable.
- Expire or rotate certificates in a controlled scenario.

Document results with evidence, update runbooks, and expand only after critical failure scenarios have owners and mitigations.

## 20. Anti-Patterns and How to Avoid Them

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| Hard-coding service IP/port | Deployment changes break clients | Use logical service names and discovery |
| Client queries registry on every request | Registry becomes bottleneck, higher latency | Cache/watch per allowed semantics |
| Registry only, no health/readiness | Routes to unready instances | Readiness/lease/health and draining |
| Treating DNS updates as instant connection switches | Traffic continues to old endpoints | Manage resolvers, pools, and graceful shutdown |
| Each team writes its own discovery SDK | Inconsistent policies, hard to debug | Standard SDK/platform contract |
| Deploying single-replica proxy and calling it HA | New single point of failure | HA deployment and capacity testing |
| Balancing only by connection count on long-lived gRPC | Uneven traffic | Understand balancing level and connections |
| Retrying at app, gateway, and mesh simultaneously | Retry amplification, overload | Single end-to-end policy with retry budget |
| Blindly retrying payment POSTs | Duplicate side effects | Idempotency, deadlines, and proper semantics |
| Deleting pods before removing endpoints | Resets/5xx spikes during rollouts | Controlled readiness draining and preStop |
| Liveness checking all dependencies | Restart cascades when downstream fails | Distinguish liveness from readiness |
| Client trusts unverified registry metadata | Routing hijacks/SSRF, data leaks | ACLs, identity, and endpoint validation |
| Using load balancers to mask business bugs | Wrong results despite HTTP success | Separate infra resilience from business invariants |
| Not tracking the chosen endpoint | Routing incidents hard to investigate | Telemetry for logical target and selected instance |
| Routing all internal services via public API gateway | Extra hops, coupling, bottleneck | Choose appropriately scoped internal discovery |
| Configuring canary weights without measuring traffic | Actual split differs from expectation | Compare per-request backend metrics |
| Building custom registry when platform suffices | Higher ops cost and duplicate truth sources | Leverage managed platform mechanisms first |

## 21. Case Study A — Pricing Service in Kubernetes

**Context:** A Java application on Kubernetes. Ordering calls Pricing via a service DNS name. Pricing has four pods, each on port 8080. When deploying a new version, requests sometimes fail with connection resets; adding a fifth pod does not distribute requests evenly.

**Questions:**

1. Is the current discovery model closer to client-side or server-side? Why does it matter whether it is actually a ClusterIP or headless service?
2. How do you verify a pod is ready before receiving requests?
3. Why can a request still hit a terminating pod even though readiness just flipped to false?
4. If callers hold long-lived HTTP/2 connections, what can happen to load distribution?
5. Which metrics distinguish DNS cache, connection pool, LB, and pod readiness issues?
6. Design a drain/rolling update process to reduce 5xx errors.
7. If Pricing times out, which requests are safe to retry? What conditions are required for requests with side effects?

**One solution approach:**

With a Kubernetes ClusterIP Service and homogeneous pods, the app usually calls a stable service name while infrastructure picks the backend. Inspect EndpointSlice/readiness, termination grace period, pool behavior, and balancing level (connection vs. request). With a headless service, DNS can return pod IPs for the client to choose from; the caller then bears more responsibility. Endpoint removal has propagation delay, so draining and safe retries are essential.

## 22. Case Study B — Polyglot and Multi-Region

**Context:** A company has 45 services written in Java, Go, Python, and Node.js across two regions. All need authentication, weighted canary, and same-zone preferred routing. Currently each team has its own HTTP library; timeout/retry behavior is inconsistent.

**Questions:**

1. Pros/cons of requiring every team to implement client-side discovery against a shared registry?
2. If routing is moved down to a gateway or service mesh, what becomes centralized and what stays in application code?
3. Is a proxy hop genuinely a major performance issue? How should it be measured?
4. If the primary zone has no healthy endpoints while the standby region has services up, what conditions are required for failover?
5. What access permissions and data-leak risks arise when clients can view endpoints across both regions?
6. How to prevent retry amplification when policies exist in both SDKs and proxies?
7. Select an architectural option, stating assumptions, SLOs, risks, and conditions to revisit the decision.

**One solution approach:**

With multiple languages and unified policy needs, proxy/server-side discovery or a mesh can reduce duplicating logic across SDKs. However, applications must still handle business-level deadlines, idempotency, API contracts, and domain-correct fallbacks. Multi-region decisions must examine data residency, capacity, consistency, and permissions; never merely check whether endpoints are alive.

## 23. Checklist for Practical Service Discovery Design

**Problem and model**

- [ ] Every dependency has a clear logical service name and owner.
- [ ] Defined who updates the registry/endpoints and who selects the instance.
- [ ] Distinguished client-side, server-side, and proxy-side discovery per actual data path.
- [ ] Compared SDK, infrastructure, latency, and operational requirements.
- [ ] Decided endpoint selection rules: weights, zone, version, tenant/shard if needed.

**Reliability**

- [ ] Instances only receive traffic when ready per contract.
- [ ] Clear start, ready, drain, stop/deregister lifecycle exists.
- [ ] Measured propagation delay of endpoint/health updates.
- [ ] Handled empty lists, registry outages, stale caches, and DNS failures.
- [ ] Timeouts, retry budgets, circuit breakers, and operation-appropriate idempotency exist.
- [ ] Verified connection reuse, gRPC/HTTP2, and actual traffic distribution.

**Security and observability**

- [ ] Authentication and authorization for registering/querying endpoints.
- [ ] TLS/mTLS, identity, and secret rotation aligned with boundaries.
- [ ] Metrics exist for healthy backends, resolve errors, cache age, upstream 5xx, and retries.
- [ ] Traces/logs contain logical destination, selected backend, and attempt details.
- [ ] Runbooks exist for registry failure, proxy failure, flapping, and rollovers.

**Change operations**

- [ ] Canary routing and rollback plan to previous policy exist.
- [ ] Tested scale-out, scale-in, rolling restarts, and zone failures.
- [ ] Measure end-to-end SLOs, not just successful endpoint lookups.
- [ ] Architecture Decision Record (ADR) documents risks, owners, and review triggers.

## 24. Summary

**Service discovery** decouples stable service identities from instance addresses that change over time. With **client-side discovery**, the caller or its SDK finds and selects a backend. With **server-side discovery**, the caller sends to a stable address so a proxy/LB/infrastructure finds and selects an instance. Across DNS, Kubernetes, or service meshes, look at where endpoint selection actually executes to describe the model accurately rather than relying solely on product names.

The best choice is not the option with the fewest boxes on a diagram, but the one that lets the system **swap instances safely, balance load properly, tolerate failures predictably, stay secure, and remain observable** under real operating conditions. Registries, readiness, graceful draining, connection pooling, deadlines, retries, and identity together form a reliable call path; missing one piece can make discovery look “correct” while user requests still fail.
