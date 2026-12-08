# DNS, Service Registries, and Endpoint Updates

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Group:** Discovery and Routing

## 1. Why Is Service Discovery a Distributed Architecture Problem?

In an application running on a single machine, modules can call one another through interfaces and functions. When decomposed into microservices, one service must know the **network address and connection method** to send requests to another service. This address must not be assumed immutable: an instance can be created, destroyed, restarted, moved across nodes, assigned a new IP, or replaced by a new version.

Consider an ordering system:

    Browser
       |
       v
    API Gateway
       |
       +----> Ordering
       |          |
       |          +----> Inventory
       |          '---> Payment
       |
       '---> Catalog

If Ordering is configured to call Inventory at `10.2.4.17:8080`, what happens when the Inventory container is replaced and gets IP `10.2.8.21`? Manually editing config files on every autoscaling event or deployment destroys scalability and independent operability.

Instead of depending on a fixed IP, Ordering should know the **logical identity** of the capability to call, such as `inventory`, `inventory.default.svc.cluster.local`, or a conventionally published service name. The discovery and routing layer is responsible for translating that logical name into a destination capable of receiving requests at the appropriate time.

This raises three distinct questions:

1. **Discovery:** which endpoints currently exist for the target service?
2. **Routing / load balancing:** which endpoint should a specific request go to?
3. **Endpoint lifecycle:** when an endpoint joins, leaves, or becomes unhealthy, how do clients and proxies learn to update?

**DNS, service registries, and endpoint updates are mechanisms solving different parts of these three questions.** No single mechanism on its own guarantees every request succeeds.

## 2. From Logical Name to Runtime Endpoint

Several concepts need to be separated:

| Term | Meaning | Example |
| --- | --- | --- |
| Service identity | Logical name of the invoked capability | `inventory`, `payments` |
| Instance | A running process/replica of the service | Inventory pod A, pod B |
| Endpoint | Specific network point capable of accepting connections | `10.2.8.21:8080` |
| DNS record | Record mapping a name to addresses/names or services | A, AAAA, CNAME, SRV |
| Service registry | Catalog of services/instances and related metadata | Inventory has 3 healthy instances |
| Load balancer | Component selecting the receiver or distributing traffic | Proxy, gateway, client balancer |
| Health/readiness | Signal about request-handling capability | Should the instance enter the serving endpoint set yet? |
| Control plane | Part managing and distributing configuration/discovery | Registry controller, discovery API, mesh control plane |
| Data plane | Component actually forwarding/sending traffic | Client socket, proxy, load balancer |

A logical name may map to **a stable virtual address** (VIP), or to **a dynamic endpoint list**. Both approaches provide the same “call service by name” experience, yet require endpoint updates at different layers.

### 2.1. Two typical paths

**Case A: logical name → virtual address → backend**

    Ordering
       |
       | DNS: inventory.service -> 10.96.20.30
       v
    10.96.20.30 (Service VIP)
       |
       | Load balancing layer selects instance
       +----> Inventory A (10.2.8.21)
       +----> Inventory B (10.2.9.15)
       '---> Inventory C (10.2.9.37)

The client does not need to continuously learn every Pod IP. The routing layer behind the virtual address updates the backend set.

**Case B: logical name → endpoint list → selected at client**

    Ordering
       |
       | Query/Watch registry: inventory
       v
    Registry
       |
       '---> [10.2.8.21:8080, 10.2.9.15:8080]
                          |
                          v
                 Client-side load balancer
                          |
                          v
                 Selected Inventory instance

The client or its library watches the endpoint list and picks an instance itself to send requests.

Key distinction: **whether the client sees backend IPs or not**, and **where backend selection happens**—at the client, proxy, or network infrastructure.

## 3. What Does DNS Solve?

The **Domain Name System (DNS)** maps names to resource records. For service calls, common record types include:

- **A:** name → IPv4 address.
- **AAAA:** name → IPv6 address.
- **CNAME:** name → another name; requires further resolution to find an address.
- **SRV:** service/protocol name → target, port, along with priority/weight details per SRV rules.
- **TXT:** holds structured text data used by systems; not a universal health/routing format.

Example:

    inventory.internal.example A 10.0.10.5
    inventory.internal.example A 10.0.10.6

A client querying `inventory.internal.example` may receive multiple addresses. However, **multiple A records do not automatically mean fair load distribution or removal of failed endpoints**. Address selection, caching, connection reuse, and failover depend on the resolver, application libraries, and infrastructure policies.

### 3.1. DNS and TCP/HTTP are two distinct steps

An interaction sequence may look like:

    1. Client needs to call inventory.internal.example
    2. Resolver returns an address
    3. Client establishes or reuses a TCP/QUIC connection to the address
    4. Sends HTTP/gRPC requests over the connection
    5. Receives results and keeps/closes connection per policy

DNS primarily helps the client **find a destination to connect to**. Once a connection is open, not every HTTP request performs a fresh DNS lookup. Connection pooling, HTTP/2 multiplexing, and keep-alive can cause a client to keep sending many requests to the previously chosen backend even after DNS records change.

This explains a confusing symptom: “DNS already changed, yet traffic still goes to the old instance.” Inspect both **DNS caches and connection lifecycles**, not just the current `nslookup` output.

### 3.2. TTL is not an instantaneous IP switch

Each DNS record has a **TTL (Time To Live)** allowing caches to retain results for a set duration per specification. While the TTL is valid, resolvers can return the cached answer. Some resolvers and runtimes apply their own caching policies; environments may contain multiple cache layers, so the total time stale data stays in use does not necessarily match the single TTL set by an operator.

For example, a DNS record changes from `10.0.10.5` to `10.0.10.6`, yet:

- A recursive resolver still holds the old record per TTL.
- The client runtime may cache names or addresses.
- An HTTP connection pool keeps open connections to the old IP.
- A proxy loaded the upstream list earlier and has not refreshed yet.
- The client hits an error, retries, and picks the same connection/endpoint again.

**Lowering TTL is not enough to guarantee instant traffic cutover**. Short TTLs also carry costs: more DNS queries and greater dependence on resolver availability.

### 3.3. Negative caching and “not found” errors

When a name does not exist yet or lacks matching records, resolvers may cache negative answers (such as NXDOMAIN) per applicable rules. If a service is created right after a failed lookup, clients can continue receiving errors for a period. Check:

- Does the name exist in the right namespace/domain?
- Is the resolver returning NXDOMAIN, SERVFAIL, timeouts, or an address whose connection is refused?
- Is negative caching active in the resolver or runtime?
- Are DNS retries bounded with backoff?

Do not turn DNS resolution errors into infinite high-frequency retries: during an outage, that can overload DNS infrastructure.

## 4. What Does a Service Registry Provide Beyond DNS?

A **service registry** is a catalog of service instances, typically containing name, address, port, readiness status, zone/region, version, or routing metadata. Depending on implementation, a registry may let clients query, register, deregister, or receive change updates via watches/streams.

Logical record example:

```json
{
  "service": "inventory",
  "instances": [
    {
      "instanceId": "inv-a91",
      "address": "10.2.8.21",
      "port": 8080,
      "zone": "zone-a",
      "status": "READY",
      "version": "2026.11"
    },
    {
      "instanceId": "inv-b13",
      "address": "10.2.9.15",
      "port": 8080,
      "zone": "zone-b",
      "status": "READY",
      "version": "2026.11"
    }
  ]
}
```

The fields above are a **conceptual model**, not a universal schema across all registries. Some systems store health and metadata separately, some only track addresses, and others derive readiness from the orchestration platform.

### 4.1. Who updates the registry?

Two common models exist:

**Self-registration:** the application registers itself at startup, sends heartbeats or renews leases, and deregisters on controlled shutdown.

**Third-party registration:** an agent/controller/orchestrator observes instance lifecycles and updates the catalog. In Kubernetes environments, endpoint information is typically driven by workload state and service selectors rather than each app manually running a registration client.

The question to settle is not “which approach is more modern”, but **who has the most accurate information on endpoint state** and owns removing stale records when a process dies abruptly.

### 4.2. Liveness differs from readiness

- **Liveness:** does the process need to be restarted, per system health conditions?
- **Readiness:** is the process eligible to receive new traffic?
- **Startup:** does the application need startup time before other checks apply?

An instance that is alive yet has not finished loading config, warming caches, or is overloaded should not be marked ready. Conversely, a failing auxiliary dependency does not necessarily make the app unready for every endpoint type. Health check design must reflect **serving capability**, not merely “the process still has a PID”.

## 5. Three Common Discovery and Routing Models

### 5.1. Client-side discovery

The client or load-balancing library:

1. Queries the registry/DNS for the endpoint list.
2. Selects an endpoint using round-robin, random, least-loaded, or another policy.
3. Calls the endpoint directly.
4. Updates the list via watch, polling, TTL, or refresh mechanisms.

**Advantages:** can select backends by latency, locality, or metadata; no mandatory intermediate proxy for every call. **Trade-offs:** every client runtime must implement refresh, health, retries, connection lifecycles, and load-balancing policies; different languages may behave inconsistently.

Imagine a gRPC library aware of endpoint lists and balancing policies. Exact resolver and load-balancing details depend on client configuration; do not assume every gRPC client automatically knows your enterprise registry.

### 5.2. Server-side discovery

The client only knows a stable logical address, such as a proxy, load balancer, or VIP. The intermediate component maintains the backend list and selects an instance.

    Client -> LB/VIP -> Service instance

**Advantages:** simplifies clients; easy to apply centralized routing policies and observe traffic at the proxy. **Trade-offs:** increases responsibility and complexity in infrastructure, adding an intermediate hop or routing component that must be operated properly.

### 5.3. Service mesh / sidecar / ambient data plane

A service mesh can distribute discovery and routing policies via a **control plane**, while proxies or data-plane components forward traffic. Some models place sidecars beside workloads, while others use different data-plane topologies. They can support mutual TLS, traffic splitting, retries, and telemetry, yet do not inherently eliminate all network errors.

What to understand: a service does not have to query a registry itself; it can call a logical name and let a **configured proxy** pick the endpoint. When debugging, know which service resolver, which proxy, and which control plane serve as the update source.

## 6. Service Discovery in Kubernetes

In Kubernetes, a **Service** creates a stable logical address for a set of Pods, while **EndpointSlice** is a mechanism storing and distributing endpoint information for routing. **CoreDNS** or the cluster-configured DNS server resolves Service names.

Simple manifest example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: inventory
  template:
    metadata:
      labels:
        app: inventory
    spec:
      containers:
        - name: inventory
          image: example.test/inventory:1.4.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
          terminationGracePeriodSeconds: 30
---
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: shop
spec:
  selector:
    app: inventory
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
  type: ClusterIP
```

In this example, an in-cluster client can call:

    http://inventory.shop.svc.cluster.local

The full DNS name follows the namespace and default cluster domain; a specific cluster's domain may be configured differently. For clients in the same namespace, the short name `inventory` is usually resolved via search domains; do not assume short names behave identically from every namespace or from outside the cluster.

**ClusterIP addresses are not Pod IPs.** Service DNS typically returns a VIP, while routing from the VIP to backend Pods may be implemented by kube-proxy or an alternative data-plane technology depending on the cluster. When Pods are replaced, the VIP usually stays the same; backend endpoints are updated based on Kubernetes resource state.

### 6.1. EndpointSlice represents the backend set

To inspect selected endpoints for a Service:

```bash
kubectl get svc inventory -n shop
kubectl get endpointslice -n shop -l kubernetes.io/service-name=inventory
kubectl describe endpointslice -n shop -l kubernetes.io/service-name=inventory
```

EndpointSlices can contain addresses, ports, endpoint conditions such as ready/serving/terminating, and topology information. How the data plane acts on these conditions depends on the cluster version and configuration.

A Service can exist and resolve DNS normally **yet have zero ready backends**. In that case, the issue is not name resolution: inspect selectors, Pod labels, readiness, and EndpointSlices.

### 6.2. Headless Service: DNS returns endpoint info directly

A Service with `clusterIP: None` is headless. In this model, DNS can return the corresponding endpoint addresses directly rather than a VIP. Conceptual example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-headless
  namespace: shop
spec:
  clusterIP: None
  selector:
    app: inventory
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

This is useful for applications needing to identify individual instances (such as certain stateful cluster models) or clients capable of selecting endpoints. However, it also makes the client more dependent on the endpoint list, DNS refresh behavior, and connection reuse.

**Do not treat headless Services as automatically better for all microservices.** For typical HTTP applications, ClusterIP is usually simpler and reduces discovery obligations on the client.

### 6.3. Kubernetes does not eliminate the network lifecycle

Even when calling through Service DNS:

- Running but unready Pods may be excluded from receiving traffic.
- EndpointSlices take time to update and propagate to the data plane.
- Old connections may persist as Pods start terminating.
- Clients can receive connection resets when nodes or Pods disappear.
- Cluster DNS or the routing layer can fail independently of the application.

Therefore, discovery, readiness, graceful shutdown, timeouts, retries, and network observability remain necessary.

## 7. Endpoint Lifecycle: From Appearance to Removal from Traffic

Let's trace an instance `Inventory-B` entering the system:

    CREATED -> STARTING -> NOT_READY -> READY
                                       |
                                       v
                              Added to routing set
                                       |
                                       v
                                SERVING REQUESTS
                                       |
                                       v
                       DRAINING / TERMINATING
                                       |
                                       v
                      No longer accepts new requests
                                       |
                                       v
                                 TERMINATED

This is a **conceptual sequence**. Registries, Kubernetes, and load balancers may represent states differently and are not strictly synchronous.

### 7.1. When a new instance appears

1. The orchestrator or deployment system creates the process.
2. The application loads config, opens listeners, and initializes required resources.
3. Readiness/health controls determine when the instance can accept traffic.
4. The registry or EndpointSlice is updated.
5. Clients/proxies/data plane receive the change via watch, polling, or refresh.
6. Traffic begins shifting to the new instance.

Do not put an instance into rotation too early, before config is loaded or it is ready. At the same time, do not tie readiness infinitely to all external services so a minor outage removes the entire system from traffic.

### 7.2. When an instance prepares to stop

A desired graceful shutdown sequence:

1. The instance is marked no longer accepting new requests.
2. Service discovery/routing is updated and begins excluding the endpoint from new selections.
3. The serving component stops accepting new work sessions per policy.
4. In-flight requests are allowed to finish within a grace period.
5. Connections and resources are closed in a controlled manner.
6. After the deadline, the process exits.

**You cannot assume step 2 takes effect instantaneously on all clients.** Infrastructure needs propagation time; some clients hold caches or old connections. Thus, draining should tolerate a transition window, and clients must have reasonable error-handling policies.

### 7.3. Graceful termination in Kubernetes

Kubernetes typically starts Pod termination with a grace period, sends the appropriate termination signal to the process, and updates Pod/endpoint status via its mechanisms. The application must catch the signal and stop processing new requests within framework capabilities.

For HTTP/gRPC, consider:

- Do long-running requests need time to finish?
- How are keep-alive connections or HTTP/2 streams closed?
- Are there long polling, WebSocket, or server streaming connections?
- Are there in-flight messages or transactions needing commit/rollback?
- If the client times out after an operation with side effects has already run, how is the outcome verified?

`terminationGracePeriodSeconds` is a **time budget for terminating the Pod**, not a guarantee every request can finish. Each application must actively manage shutdown. PreStop hooks can help in some cases but do not replace a drain policy; hooks also consume part of the grace period.

## 8. Rolling Updates, Autoscaling, and Endpoint Set Changes

Deploying a new version can cause the endpoint set to change continuously:

    T0: inventory-v1-A, inventory-v1-B
    T1: inventory-v1-A, inventory-v1-B, inventory-v2-C (not ready)
    T2: inventory-v1-A, inventory-v1-B, inventory-v2-C (ready)
    T3: inventory-v1-B, inventory-v2-C, inventory-v2-D
    T4: inventory-v2-C, inventory-v2-D

During T1–T4, clients may talk to **different service versions**. Hence API contracts must remain compatible during the rollout window; discovery only decides where to send traffic and does not make two versions automatically compatible.

### 8.1. Scaling instances up and down

On scale-out, new endpoints are added after becoming ready. On scale-in, some endpoints are removed from the routing set and processes stop per policy. With rapid, continuous autoscaling, the endpoint list churns heavily; client-side discovery and proxies must update reliably.

Issues to examine:

- Does a sudden spike cause newly created backends to receive traffic before they are ready?
- Do connection pools hold too many connections to older endpoints?
- Is capacity added during scale-out concentrated onto a single instance?
- Does scale-in drop instances handling critical requests too quickly?
- Does the system need rate limits on scaling up/down replicas to prevent oscillation?

### 8.2. Canary and traffic splitting

When v1/v2 coexist, you sometimes want only 5% of requests going to v2. DNS round-robin is not a reliable way to ensure exactly **5% of HTTP requests**, due to caching, connection reuse, and uneven distribution. Weighted distribution usually requires a gateway/load balancer/service mesh or a client balancer with request-level routing capability.

Beyond weights, you may need sticky sessions, header-based routing, locality, or tenant-based routing. These policies must be treated as a **routing contract**, not merely DNS record edits.

## 9. DNS Cache and Connection Pool: Two Easily Overlooked State Layers

A Java application may involve:

    Java application
       |
       | HTTP client + connection pool
       |
       | DNS resolution / JVM / OS / local resolver
       v
    Service address
       |
       | TCP/TLS connections reused across requests
       v
    Destination

When inspecting DNS, understand that caches may exist in the JVM, networking library, operating system, local DNS cache, and recursive resolver. Java or HTTP client caching policies also depend on runtime version and security settings; do not apply one generic default TTL to every application.

### 9.1. A common failure mode

1. Client queries the service name and connects to IP A.
2. Operators change the DNS record to IP B.
3. Client DNS cache expires, yet the HTTP client keeps an open connection to A.
4. Subsequent requests keep using the old connection until it closes or pool policy evicts it.

**DNS record TTL and connection lifetime are two separate parameters.** Reducing stickiness to old endpoints may require connection lifetime policies, idle timeouts, health checks, retrying on a different endpoint, or switching to a VIP/proxy mechanism when suitable.

### 9.2. Do not blindly force DNS lookups on every request

Forcing clients to bypass caching and resolve on every call can increase latency, DNS load, and forfeit connection reuse benefits. Choose based on endpoint-switching needs, runtime DNS behavior, and routing infrastructure.

With a stable ClusterIP, clients normally do not need to know when a Pod changes IP. With headless or client-side balancing, refreshing the endpoint list becomes a much bigger responsibility.

## 10. Service Registry: Freshness, Watches, and Leases

Not every registry has strictly consistent information at every instant. When a network partitions or an agent disconnects, stale records or undelivered updates may exist.

### 10.1. Polling and watch

**Polling:** the client queries the endpoint list periodically. Easy to understand, yet introduces change-detection latency, generates steady registry load, and can cause synchronized request bursts if all clients poll together.

**Watch/stream:** the client subscribes to change notifications. Reduces update latency in healthy conditions, yet requires handling reconnects, lost events, versions or cursors, and fetching a fresh snapshot when unsure all deltas arrived.

A client can apply:

    startup:
      endpoints = registry.fetchSnapshot()
      subscribeWatch(fromVersion)

    onWatchEvent:
      if version contiguous:
          applyDelta()
      else:
          endpoints = registry.fetchSnapshot()

    onDisconnect:
      backoff + jitter
      reconnect
      reconcileSnapshot()

Pseudocode illustrating consistency management thinking; real APIs depend on the specific registry product.

### 10.2. Leases and heartbeats do not equal readiness

An instance still sending heartbeats may be blocked and unable to process business requests. An instance that stopped heartbeating may merely have lost connectivity to the registry while still serving existing clients. Distinguish:

- Process liveness.
- Traffic-serving readiness.
- Reachability from clients/proxies.
- Registration status in the registry.
- Overload state of the endpoint itself.

Deleting an endpoint upon lease expiration detects loss of contact, yet thresholds, jitter, and network partition impact must be accounted for to avoid dropping large numbers of healthy endpoints from the routing set.

## 11. Health Checking and Endpoint Selection

Suppose a registry lists three instances, yet one is slow or returning 5xx. There are at least two protections:

1. **Active:** readiness/health checks detect instances that should not receive new traffic.
2. **Passive:** clients/proxies observe errors and latency to temporarily avoid unhealthy endpoints per policy.

A health check only verifies what it checks. A `/health` endpoint returning 200 does not prove every business API works properly. Conversely, if a health check depends on an optional external service, it can pull instances out of traffic even while they can still serve most functions.

### 11.1. Load balancing is more than round-robin

Policies may include:

| Selection Method | Characteristics | Risks/Conditions |
| --- | --- | --- |
| Round-robin | Cycles through the endpoint list | Does not reflect actual load or varying latency |
| Random | Picks randomly | Distribution balances only probabilistically |
| Weighted | Weighted by capacity/version | Needs accurate weights and real observation |
| Least connections / in-flight | Prefers targets with fewer active requests | May not reflect request complexity |
| Locality-aware | Prefers nearby zone/region | Must have fallback if nearby region fails |
| Consistent hashing | Keeps some stability mapping keys to endpoints | Needs policies for lost/changed endpoints |
| Sticky session | Tries to keep a client on the same backend | Easily causes load skew or local-state dependence |

No single policy fits all workloads. Stateless services may benefit from simple selection; stateful apps must understand data partitioning and routing keys. Having multiple endpoints does not replace state or transaction design.

### 11.2. Retries must avoid amplifying failures

When an endpoint fails, retrying another instance can recover some transient errors. However:

- Do not retry infinitely.
- Do not blindly retry operations with side effects, such as charging money, without idempotency.
- Do not let gateway/client/proxy layers all retry multiple times simultaneously.
- Use overall deadlines, backoff with jitter, and an appropriate retry budget.
- When the whole service is overloaded, retries can worsen the situation.
- Picking another endpoint must genuinely change the path; retrying over the same broken connection may not help.

**Discovery tells you where you can call; reliability still depends on transport, business contracts, and recovery mechanisms.**

## 12. Distinguishing DNS Errors, Discovery Errors, and Backend Errors

A generic error message like “cannot connect to service” is not enough to decide which layer needs fixing.

| Symptom | Possible Cause | Evidence to Inspect |
| --- | --- | --- |
| NXDOMAIN | Wrong name, namespace/domain, missing record, or negative cache | DNS query, search suffix, active records |
| SERVFAIL / DNS timeout | Resolver/DNS control failure or network to resolver | DNS metrics, timeouts, resolver logs |
| DNS returns IP yet connection refused | No listener, wrong port, policy, backend stopped | Endpoint port, process listener, service mapping |
| DNS returns VIP yet no backend | Wrong selector, Pod not ready, or empty endpoint set | Service/EndpointSlice/readiness |
| Requests hit wrong version | Wrong routing weight/header/rollout | Proxy route config, traces, version labels |
| Some requests return 5xx | Unhealthy backend, misrouting, connection failure | Per-endpoint errors, logs, traces |
| Errors only after rolling update | Endpoint propagation, draining, keep-alive, API compatibility | Deploy timeline, Pod events, connection resets |
| Slow after scale-out | Insufficient warmup, uneven load distribution, or pool waiting | p95/p99, warmup, pool, load balancing metrics |
| Client still calls old Pod/IP | DNS cache, stale registry, connection reuse, or static config | Resolver cache, pool, watch state |

Do not conclude “DNS bug” just because one `nslookup` returned an old IP. `nslookup` typically observes the tool's resolver path at that moment, which may differ completely from how a Java application or proxy reuses existing connections.

## 13. Case Study: Migrating Inventory to a New Version Without Disrupting Checkout

Suppose an e-commerce system has:

    Checkout -> Ordering -> Inventory

Inventory runs three instances and is rolling out v2 via rolling update. The goal is for Checkout not to depend on a specific IP, new instances only receive traffic when ready, and old instances have time to finish in-flight requests.

### 13.1. Initial assumptions

- `Inventory` maintains a stable API contract while v1/v2 coexist.
- Ordering calls a logical name rather than Pod IPs stored in config.
- The data-plane layer routes to ready backends.
- The HTTP client has finite timeouts and clearly configured connection pooling.
- Stock reservation uses a request identifier to avoid duplicate holds if retried after timeout.

### 13.2. Deployment sequence

1. Create new Inventory v2 Pods.
2. Wait for the v2 app to initialize and pass readiness.
3. Endpoint controller updates the endpoint set.
4. Routing layer receives updated endpoints and starts sending traffic to v2.
5. Remove v1 from the list accepting new requests per rollout policy.
6. Allow v1 to finish existing in-flight requests during the grace period.
7. Terminate v1, monitoring connection errors and business state.
8. If errors appear in v2, roll back or reduce traffic per platform mechanism, without expecting every client to switch targets instantaneously.

### 13.3. What to measure

| Milestone | Observation |
| --- | --- |
| Adding v2 | Time from Pod ready to receiving first requests |
| Draining v1 | Time from start of draining to last request |
| Transition | Count of connection resets, timeouts, retries, and 5xx |
| Quality | p50/p95/p99 latency split by v1/v2 |
| Consistency | Any duplicate reservations or ambiguous outcomes? |
| Discovery | EndpointSlice/registry updates and clients/proxies actually receiving new endpoints |
| Load | Are newly created backends flooded before warmup? |

A rollout is only considered “non-disruptive per SLA” when **errors and business correctness** meet predefined thresholds, not merely because Pod counts stay at desired replicas.

## 14. Java Example: Calling a Logical Name Instead of a Specific IP

An example using the Java HTTP Client to express calling by service identity:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class InventoryClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public String getAvailability(String sku) throws Exception {
        // Base URL is configured, e.g.:
        // http://inventory.shop.svc.cluster.local
        String baseUrl = System.getenv("INVENTORY_BASE_URL");
        if (baseUrl == null || baseUrl.isBlank()) {
            throw new IllegalStateException("INVENTORY_BASE_URL is required");
        }

        URI uri = URI.create(baseUrl + "/availability?sku=" +
                java.net.URLEncoder.encode(
                    sku, java.nio.charset.StandardCharsets.UTF_8));

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "Inventory status=" + response.statusCode());
        }
        return response.body();
    }
}
```

The example above illustrates **not hard-coding Pod IPs**, using finite connect and request timeouts. It is not yet a production-ready client: it lacks response schemas, typed errors, auth, tracing, rate limits, circuit breakers, idempotency policies, retry budgets, or request cancellation when a business deadline expires.

In a Kubernetes environment with a ClusterIP Service, `INVENTORY_BASE_URL` can be the Service DNS name. When Pods change, the logical URL does not change. If using a client-side registry, endpoint selection should be handled by a dedicated library/adapter rather than picking an arbitrary address and splicing it into a URL manually.

### 14.1. Why not use a manual IP variable?

A variable such as `INVENTORY_IP=10.2.8.21` binds the application to a single instance. Pod replacement, scaling, or failover creates manual config update work. Use an appropriate public hostname or Service name and manage resolution/routing at the right layer.

### 14.2. Configuration is more than just a URL

A service client also needs values derived from dependency characteristics:

- Connect duration and request deadline.
- Maximum concurrency and connection pool size.
- Retryable operation types, attempt counts, and backoff.
- Authentication/mTLS method and trusted server identity name.
- Log/trace rules to identify which endpoint was chosen.
- Policies for handling error responses or incompatible API versions.

Changing service discovery does not replace this contract.

## 15. DNS and Service Names in Multi-Region or Multi-Cluster Environments

A system can span multiple zones, regions, or Kubernetes clusters. In such cases, “Inventory” is not always a single set of endpoints reachable over the same network.

Distinguish:

- **Locality:** prefer same-zone endpoints to reduce latency/cost when appropriate.
- **Failover:** when a zone stops serving, route to another region if data and permissions allow.
- **Traffic policy:** new versions, customer cohorts, or markets may need separate routing.
- **Data residency:** sensitive data may not be permitted to leave a region.
- **Network reachability:** a Pod IP may only be routable inside its cluster and unreachable directly from another cluster.
- **DNS namespace:** internal cluster service names can collide across two environments and are not globally unique identifiers.

Do not assume `inventory.shop.svc.cluster.local` in cluster A can automatically reach cluster B. Multi-cluster setups usually require specifically designed networking and discovery/ingress solutions, while protecting cross-boundary auth, policies, and observability.

### 15.1. Limits of DNS-based failover

DNS can return multiple addresses or switch targets depending on the system, yet failover speed is constrained by caching and connection reuse. For systems requiring rapid traffic cutover, health-aware load balancers, gateways, or a true routing layer may be necessary rather than just updating DNS records and waiting for TTL.

Automated failover must also consider data: does the service in region B have sufficient data and consistent state to process an operation from region A? Successfully routing to a place lacking the right data can still cause a business failure.

## 16. Securing Discovery and Routing

A service name is not proof of server identity. Even after resolving the right DNS name, a client must still verify:

- Is the connection encrypted and is the server properly authenticated?
- With TLS, does the certificate match the expected name/identity?
- With mTLS, are both client and server authenticated by identity/service account?
- Is there authorization per operation and data object?
- Can the registry or control plane have endpoints modified arbitrarily?
- Can an untrusted actor register a new endpoint and receive traffic?

If the service catalog is modified without authorization, clients can be diverted to rogue endpoints. Hence registries and control planes require access control, change auditing, and connection protection. Do not assume an address inside an internal network is inherently safe.

### 16.1. Service identity independent of IP

In systems using workload- or certificate-based identity, services can be authenticated via controlled-issuance identifiers, independent of constantly changing IPs. This is a key principle: **a network address answers “where to go?”, while identity answers “is this the right party authorized to communicate?”**.

Do not disable hostname verification just to make mTLS/TLS “work” after an endpoint changes IP. Instead, configure names/identities and certificates using supported mechanisms.

## 17. Observability: Seeing Resolution, Routing, and Business Outcomes

A single overall API 5xx chart is usually insufficient to pinpoint where in the discovery path an error occurred. Evidence must be collected at each layer.

### 17.1. DNS metrics

- Query volume and resolution latency grouped by name/record type.
- Rates of NXDOMAIN, SERVFAIL, timeouts, and retries.
- Cache hit/miss if supported by the resolver/client.
- Size or load of DNS servers/resolvers.
- Discrepancies between DNS returning an address and actual connectivity to that address.

Do not log full query names if they risk containing sensitive data; apply cardinality limits and data policies to metrics.

### 17.2. Registry/discovery metrics

- Count of published instances and ready instances.
- Lag from health change until registry/proxy/client updates.
- Watch disconnects/reconnects, time since last update, refresh error counts.
- Number of stale endpoints or endpoints receiving traffic after leaving the set.
- Registration/lease expiration counts and abnormal churn.
- Control plane inability to distribute snapshots/deltas.

### 17.3. Routing and connection metrics

- Traffic and latency distribution by service, version, zone, and endpoint.
- Connect timeouts, connection resets, TLS handshake errors, pool wait times.
- Retry rate, retry-success, and retry-exhausted counts.
- In-flight request counts per instance.
- Open circuit breakers, endpoint ejections, and overload states.
- End-to-end p50/p95/p99 alongside per-route error rates.
- Requests interrupted during rolling updates or draining.

**Distributed tracing** can record service dependencies, logical destinations, routes/versions, and durations on each span. Raw IPs do not need to be put in every trace if that causes cardinality issues or exposes topology; use permitted metadata sufficient for diagnostics.

## 18. Ordered Discovery Incident Diagnosis Workflow

When Ordering reports “cannot call Inventory”, inspect layer by layer instead of randomly tweaking config.

**Step 1 — Identity:** Which logical name and port is Ordering calling? Is the namespace, domain, URL scheme, or API path wrong?

**Step 2 — DNS:** What does that name resolve to from inside Ordering's own environment? Is it NXDOMAIN, SERVFAIL, timeout, or a valid address?

**Step 3 — Registry/EndpointSlice:** Are any endpoints ready? Are selectors, labels, health, or leases correct? Did the list change after a deploy?

**Step 4 — Routing:** Did the client/proxy receive the updated endpoint set? Is it routing to the right version, zone, and port?

**Step 5 — Network/transport:** Does TCP/TLS connect? Is it reset, refused, timed out, or blocked by policy? Is a connection pool holding stale connections?

**Step 6 — Service behavior:** Did the backend process the request and return the right status? Is it overloaded or waiting on a database/downstream?

**Step 7 — Business effect:** If a timeout occurred after an operation with side effects, did it already succeed? Are there idempotency keys and a status lookup path?

**Step 8 — Timeline:** Correlate deploy/scale timestamps, readiness, endpoint updates, route updates, and errors. Many incidents appear only during a few seconds of transition.

This workflow separates “cannot resolve name” from “resolved yet routed wrong” and “routed right yet failed business logic”.

## 19. Architecture Exercise: Choosing DNS or Registry?

A platform has four components:

1. **Catalog:** stateless HTTP API deployed via Kubernetes Deployment and Service.
2. **Pricing:** service running on a group of VMs, with varying instance count and a health-aware registry.
3. **Analytics ingestion:** workers consuming messages from a broker, needing no HTTP endpoint for consumers to actively call.
4. **Inventory:** gRPC service with many instances, some requests preferring same-zone, needing deadlines and latency monitoring.

Answer:

- For Catalog, why might Service DNS and VIP suffice without writing a new client registry?
- For Pricing, what refresh and operational trade-offs exist between client-side discovery and a server-side load balancer?
- For Analytics ingestion, do consumers actually need DNS of each worker, or just the broker/topic address and consumer group?
- For Inventory, is a zone-aware endpoint selection policy needed, or is a single hostname returning A records enough? How should fallback be handled when the local zone is unavailable?
- When a Pricing VM fails before its lease expires, what risk does the system face?
- If Inventory is processing long requests during scale-in, what must draining account for?
- If a service's DNS changes yet a Java client still calls the old address, which layers must be checked?
- Which metrics prove endpoint update latency and error rates during rollout meet targets?

**Hint:** Not every service needs a standalone registry. Where reliable discovery and routing layers already exist, leverage them; only consider additional mechanisms where instance-level and complex metadata routing requirements demand them.

## 20. Common Misconceptions

1. **“Having DNS automatically balances load and removes dead backends.”** DNS provides records; endpoint selection and health policies require proper mechanisms.
2. **“A 5-second TTL means no requests hit the old IP after exactly 5 seconds.”** Multi-layer caches and open connections can persist much longer.
3. **“A service registry always reflects real-time state instantaneously.”** Updates have latency, disconnects, and stale entries.
4. **“Liveness 200 means the Pod is ready for all requests.”** Liveness and readiness serve different purposes.
5. **“Kubernetes Service DNS always returns Pod IPs.”** ClusterIP Services typically return a VIP; headless Services follow the direct-endpoint model.
6. **“Once a Pod is removed from EndpointSlice, all old connections are done.”** Traffic and connection draining require separate handling.
7. **“A rolling update succeeding in replica count means zero errors.”** Measure request failures, latency, and business outcomes.
8. **“Service discovery makes API versions automatically compatible.”** Coexisting v1/v2 still require contract evolution.
9. **“Retrying connection errors is always safe.”** Side effects may already have executed; idempotency and deadlines are needed.
10. **“Adding a service mesh eliminates networking errors.”** A mesh adds policy/observability capabilities yet still has control-plane/data-plane failure modes.
11. **“Just changing DNS completes regional failover.”** Consistency, connectivity, data policies, and access rights must also be checked.
12. **“Internal hostnames suffice to guarantee identity.”** Proper TLS/mTLS and authorization are required.

## 21. Service Discovery Design Checklist

Before putting a service into production, explicitly document:

- **Identity:** which logical name, namespace/domain, port, and protocol are published?
- **Deployment:** do instances run on Kubernetes, VMs, a container platform, or elsewhere?
- **Discovery source:** DNS, registry, Kubernetes Service, gateway, or mesh?
- **Ownership:** who registers/deregisters endpoints, and who manages health?
- **Readiness:** which conditions indicate the service can receive traffic?
- **Endpoint update:** do clients/proxies receive changes via TTL, polling, watch, or data plane?
- **Connection lifecycle:** timeouts, keep-alive, pool TTL, graceful drain?
- **Routing policy:** round-robin, weighted, locality, canary, session affinity?
- **Failure semantics:** when no endpoints remain, what error is returned, how are retries handled, is there a fallback?
- **Security:** DNS/registry access controls, server identity, TLS/mTLS, authz?
- **Version overlap:** are contracts compatible during rolling updates?
- **Observability:** are resolution failures, stale endpoints, propagation delay, connection resets, and p99 measured?
- **Recovery:** when DNS/registry/control plane fails, how long can clients safely use cached data?
- **Testing:** have scale-out, scale-in, rolling updates, resolver loss, and stale connections been simulated?

This checklist does not force every service to use the same technology. Its purpose is to **make a request's path explicit and clarify how that path changes when the operational environment changes**.

## 22. Conclusion

**DNS** translates service names into address or routing records per DNS semantics. A **service registry** manages instance lists and metadata/health per the platform's model. **Load balancers/proxies/clients** pick the endpoint for a specific request. **Endpoint updates** synchronize instances joining, leaving, and going out of service across routing components.

A reliable microservices architecture does more than just “call by hostname”. It requires understanding endpoint lifecycles, TTLs and caches, connection reuse, readiness, graceful shutdown, propagation delay, failover, routing policies, ownership, and observability. With Kubernetes, Service/EndpointSlice covers much of discovery; in other environments, an appropriate registry or proxy may be needed. Choose the simplest mechanism that meets dynamic change and reliability requirements, then verify it through real rollouts and failure testing.

Final takeaway: **The logical name must remain stable for consumers, while the underlying endpoint set can change continuously.** Good discovery design hides that churn from business code without hiding the failure states the system must detect and recover from.
