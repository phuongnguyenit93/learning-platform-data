# Logical Service Identity and Runtime Instance Address Resolution in Microservices

## Learning Objectives

In Microservices, an application should not hard-code the IP address or hostname of each running process. The Inventory service might run 3 replicas today, 8 replicas during peak hours, be restarted upon failure, and be deployed across multiple versions. Order still needs to call the right **Inventory capability** without modifying code or configuration every time an instance appears, disappears, or changes its address.

This lesson answers two distinct questions:

1. **Logical service identity:** When saying “Inventory”, “Payment”, or “Catalog”, which **service/capability** is the client referencing using a stable name?
2. **Instance endpoint resolution:** At the time of sending a request, how is that stable name mapped to a **specific address/connection path** of a process, Pod, VM, or proxy that is currently serving?

The two concepts are related but not interchangeable. A **logical name** expresses *who is being called*; a **runtime instance address** expresses *where to connect right now*. One logical service can have many instances; an instance can disappear at any time. Service discovery and routing systems serve to bridge these two layers.

After this lesson, learners can:

- Distinguish **service name/service ID**, **instance ID**, **endpoint**, **IP:port**, **DNS name**, **API route**, and **workload identity**.
- Explain why instance addresses should not be hard-coded in source code or between microservices.
- Describe **client-side discovery**, **server-side discovery**, **DNS-based discovery**, **registry-based discovery**, **orchestrator discovery**, and **service mesh**.
- Explain the process **register → health/readiness → publish endpoints → resolve → load balance → deregister**.
- Design service calls in Kubernetes using Service DNS, ClusterIP, EndpointSlice, and readiness without confusing a Service with a Pod.
- Recognize tricky scenarios: stale DNS, registry outages, instances no longer ready, connection pools holding old connections, rollouts, autoscaling, multi-zone, multi-cluster, and routing to the wrong version.
- Distinguish **address discovery** from **service identity authentication**: having an address does not mean the endpoint is trustworthy.
- Apply timeouts, retries, circuit breakers, outlier detection, observability, and resilience testing when the endpoint list changes.

**Context:** This content belongs to the **Discovery and Routing** group in Software Design / System Architecture / Microservices. Examples focus on Order calling Inventory and Payment. All illustrative addresses and domains are for explanation purposes, not real systems.

## 1. The Root Problem: One Logical Service, Many Running Instances

Suppose Order needs to check inventory status:

~~~text
Order Service  ── calls ──>  Inventory Service
~~~

In early development, a developer might configure:

~~~text
inventory.url = http://10.20.1.14:8080
~~~

However, the address `10.20.1.14:8080` may be the IP of **a specific process**, rather than the stable identity of Inventory. Common events include:

- Pod Inventory-1 is replaced by Pod Inventory-4 with a new IP.
- An Auto Scaling Group creates additional VMs.
- A rolling update Deployment runs old and new versions simultaneously.
- The scheduler moves a Pod to another node.
- An instance is no longer healthy; the load balancer must remove it from the list.
- Network topology changes when moving from staging → production.
- Inventory runs in two availability zones or two clusters.
- The application opens a long-lived TCP connection to one instance, while DNS has already updated to another address.

If Order directly knows the IP of each instance, every infrastructure change can force configuration updates, client restarts, or connection failures. That is **coupling to deployment location**.

A more suitable design:

~~~mermaid
flowchart LR
    O["Order Service"] -->|"Logical name: inventory"| D["Discovery / Service DNS"]
    D --> S["Endpoint set: Inventory"]
    S --> I1["Instance 1\n10.20.1.14:8080"]
    S --> I2["Instance 2\n10.20.1.27:8080"]
    S --> I3["Instance 3\n10.20.1.39:8080"]
~~~

Order relies on Inventory's contract. The discovery/routing mechanism decides which specific instance serves at the time of the request.

**This does not mean Order must always query the entire endpoint list itself.** With server-side discovery, Order only connects to a virtual service address or proxy; the proxy performs backend selection.

## 2. Key Vocabulary: Logical Name, Instance, Endpoint, Route, and Identity

| Term | Meaning | Illustrative Example |
|---|---|---|
| **Logical service** | A capability/unit with a stable contract | inventory |
| **Service name** | The name a client uses to find the service | inventory.commerce.svc.cluster.local |
| **Instance ID** | Identifier of a specific running instance within a lifecycle | inventory-pod-7d9c |
| **Endpoint** | Connectable address, including scheme/host/port or other protocol details | http://10.20.1.27:8080 |
| **Pod/VM/process** | Current execution environment | A Pod on a Kubernetes node |
| **Virtual IP (VIP)** | A stable address representing a set of backends | ClusterIP of a Kubernetes Service |
| **DNS record** | A record mapping a name to an address or another target | A/AAAA/SRV |
| **API route** | Rule for selecting an upstream by host/path/header | /api/inventory → inventory |
| **Registry** | Current data source about instances/endpoints | Eureka/Consul or control plane |
| **Load balancer** | Component that selects a backend from an endpoint set | L4/L7 proxy, client LB |
| **Workload identity** | Identity for authenticating/authorizing a workload | mTLS certificate bound to a service name |
| **Service account** | Permission identity within a platform | K8s ServiceAccount |
| **Namespace/environment** | Context distinguishing names and policies | commerce/prod |
| **Health/readiness** | Signal indicating whether an instance should receive traffic | ready=true, unhealthy=false |

A service name is **not necessarily** the name of a process, and a URL is **not necessarily** a security identity. DNS routes a request to an address, but it does not prove that the party at that address has the right to receive the data.

### 2.1. Logical identity differs from instance identity

**Logical service identity:** The stable unit that a consumer wants to interact with. For example, “Payment Service” is responsible for processing transactions. It can exist across many deployment generations.

**Instance identity:** A specific execution replica. An instance may have its own ID, IP, and port. When a pod is terminated and recreated, the new instance may change its ID and IP while the logical service remains Payment.

**Version/variant identity:** A service may run v1 and v2, canary, blue/green, or tenant-specific variants simultaneously. Those are routing/deployment attributes and do not necessarily create a completely separate bounded context.

### 2.2. Logical names should not depend on location

A logical name is usually useful when it can answer “what service is this?” without needing to know “which machine is it running on?”. For example:

~~~text
inventory
inventory.commerce.svc.cluster.local
payment.internal.example
~~~

A runtime instance address:

~~~text
10.20.1.27:8080
inventory-abc123.specific-node.internal:8080
[2001:db8::27]:8443
~~~

The DNS names above have varying degrees of stability depending on the system; just because a string is a hostname does not mean it always represents a logical service. Some hostnames designate a single specific instance.

### 2.3. API name, business capability, and network name are not the same thing

The business capability is “inventory management”. The service contract might include ReserveInventory, ReleaseReservation, GetAvailability. A network name like `inventory.commerce.svc.cluster.local` is just a way to reach the runtime.

A proper business boundary design must have clear ownership and contracts, even when the network identity is stable. Conversely, good DNS service discovery cannot fix Order directly reading Inventory's database table or both sharing business rules with unclear ownership.

## 3. Why Separate Service Identity from Runtime Address?

### 3.1. Elasticity

When Inventory scales from 2 to 10 replicas, Order should not need to know the exact 8 new addresses. Discovery must add the new endpoints that are **eligible to receive traffic** into the selection pool.

### 3.2. Self-healing

An instance crashes; the orchestrator creates a new replica. Discovery/routing needs to stop selecting the unavailable instance and update the list. If the client keeps old addresses in its cache for too long, failures will still occur even after the system has created a new instance.

### 3.3. Rolling deployment

When Inventory transitions from v1 to v2, there will be a period where multiple versions coexist. Routing can keep traffic on ready versions, send a portion to canary, or stop sending to draining instances.

### 3.4. Multi-environment and multi-region

The logical name “inventory” can have the same meaning in dev, staging, and production, but the actual endpoints differ. Names must be scoped by environment/namespace/cluster when needed to avoid connecting to the wrong environment.

### 3.5. Routing policies can change independently

The system can switch from round-robin to least-request, locality-aware, weighted canary, or failover. The client does not need to change business code if the discovery/routing contract stays the same.

**Conclusion:** A stable service identity reduces coupling to topology. However, it does not eliminate network failures, contract coupling, or the need for timeouts, retries, and idempotency.

## 4. What Process Is Service Discovery?

A simple lifecycle:

~~~mermaid
sequenceDiagram
    participant I as Inventory Instance
    participant R as Registry / Control plane
    participant O as Order Client
    participant LB as Load Balancer
    I->>R: Register instance + metadata
    I->>R: Health/readiness update
    O->>R: Resolve inventory
    R-->>O: Endpoint set / service address
    O->>LB: Request Inventory operation
    LB->>I: Select ready instance
    I-->>LB: Result
    LB-->>O: Result
    Note over R,I: When instance stops: deregister/expire
~~~

This diagram only illustrates general responsibilities. In client-side load balancing, Order may select an instance directly without an intermediate LB. In a common Kubernetes Service, the client resolves a DNS name to a **Service VIP**, while the dataplane layer selects a backend Pod. In a service mesh, a sidecar/gateway may receive the endpoint set from the control plane.

### 4.1. What information a registry can store

- Service name, namespace, environment, version;
- Instance ID, IP/hostname, port, protocol;
- Health/readiness/registration state;
- Zone/region/node/cluster;
- Routing metadata such as canary tag or capacity class;
- TTL/lease and last-updated timestamp;
- Platform-specific security/trust domain attributes.

Do not use a registry as a shared business database. It describes **where and how to connect**, and has no authority to decide Order or Payment business rules.

### 4.2. Register, deregister, lease, and heartbeat

An instance can register at startup, update heartbeats, and then deregister on shutdown. When a process crashes without deregistering in time, a lease/TTL or health check helps the system detect that the endpoint is no longer valid.

**An active heartbeat does not mean the instance can process requests.** A process may still be alive while its DB connection pool is exhausted. Readiness/serving health needs to reflect whether the instance should receive new traffic. The balance between checks that are too strict and too lenient has a real impact on availability.

### 4.3. Transitioning from “registered” to “receiving traffic”

More accurately, it looks like:

~~~text
STARTING
  -> RUNNING but not READY
  -> READY + published as a serving endpoint
  -> DRAINING / UNREADY
  -> DEREGISTERED
  -> STOPPED
~~~

A service should not receive traffic before establishing minimum dependencies and completing initialization. On shutdown, it needs to stop accepting new requests and allow a suitable grace period for in-flight requests. Draining does not guarantee every request completes; callers still need to handle errors.

## 5. Two Common Architectures: Client-Side and Server-Side Discovery

### 5.1. Client-side discovery

The client actively queries the registry/DNS/endpoint provider, receives a list of instances, and selects an endpoint:

~~~mermaid
flowchart LR
    O["Order Client + LB"] -->|"Resolve inventory"| R[("Service Registry")]
    R -->|"I-1, I-2, I-3"| O
    O -->|"Select I-2"| I2["Inventory Instance 2"]
~~~

**Advantages:**

- The client can select a backend based on locality, load, or circuit state.
- Eliminates a proxy layer on the data path when connecting directly.
- Can leverage dynamic information about endpoint health and version.

**Limitations:**

- Every client language/runtime needs discovery and load-balancing logic.
- Clients may hold a stale endpoint cache.
- Configuration, retries, timeouts, auth, and policies can easily diverge across SDKs.
- If the registry fails or updates arrive late, clients must have last-known-good, expiry, and fallback strategies.

Conceptual example: a client SDK fetches endpoints from the registry and picks an instance using round-robin. That does not mean every application needs to write its own load balancer.

### 5.2. Server-side discovery

The client calls a **stable address of a proxy/load balancer/virtual service**. The intermediate component retrieves and maintains the backend list, then selects an instance:

~~~mermaid
flowchart LR
    O["Order"] -->|"inventory.service:80"| LB["Service VIP / L4-L7 Proxy"]
    R[("Registry / Endpoints")] --> LB
    LB --> I1["Inventory Pod 1"]
    LB --> I2["Inventory Pod 2"]
    LB --> I3["Inventory Pod 3"]
~~~

**Advantages:**

- The client only needs to know a single logical endpoint, keeping code simple.
- Backend selection policies are more centralized.
- Easier to apply TLS termination, observability, rate limiting, or consistent platform-wide routing.

**Limitations:**

- Adds a data-plane hop or network dependency.
- The proxy/LB must be operated, scaled, and made HA.
- Policies may not leverage context that only the client knows.
- When control-plane config updates slowly, the proxy may continue routing to endpoints that are no longer suitable.

### 5.3. Neither option is universally better

| Criterion | Client-side | Server-side |
|---|---|---|
| Who selects the instance | SDK/client | Proxy, LB, or platform dataplane |
| App responsibility | Higher | Usually lower |
| Centralized traffic policy | Requires coordinating libraries/configs | Easier to apply at proxy/platform |
| Extra network hop | Possibly none | Possibly present, depending on layer |
| Endpoint cache | Managed by client | Managed by dataplane |
| Multi-language | Multiple SDKs | Client is relatively simple |
| Health/locality control | Client must understand it | LB or mesh can manage it |
| Example | gRPC SDK with appropriate resolver | Kubernetes Service, ingress/gateway |

**Choose based on the existing ecosystem**, SLO requirements, security, operational maturity, and ability to keep policies consistent. Both can be combined: a client resolves a DNS service and a downstream proxy selects the Pod.

## 6. DNS-Based Discovery

DNS is one of the most common mechanisms for decoupling names from addresses.

### 6.1. Distinguishing DNS records from service contracts

A DNS name can point to the IP of a virtual service or to multiple specific IPs. DNS does not know the ReserveInventory contract, does not guarantee backends are healthy, and does not enforce business authorization. It only provides the records needed for the connection step.

Record types:

- **A:** Name → IPv4 address.
- **AAAA:** Name → IPv6 address.
- **CNAME:** Alias to another DNS name (which is then resolved further).
- **SRV:** Can represent service/port/priority/weight according to DNS rules.
- **TXT:** Text metadata; not inherently a source of valid endpoints for clients.

### 6.2. DNS resolution lifecycle

~~~text
Order wants to call http://inventory.commerce.svc.cluster.local
   ↓
Resolver looks up DNS record
   ↓
Receives a VIP address or a set of IPs
   ↓
Client opens connection to selected address
   ↓
Dataplane or client decides the backend
   ↓
Inventory instance processes request
~~~

Depending on the environment, DNS names may be cached in the OS, process, DNS proxy, or HTTP library. **A DNS update does not automatically switch an already-open TCP connection**. A connection pool can hold a connection to the old endpoint until the connection is closed/timed out/recycled.

### 6.3. TTL and stale addresses

DNS TTL guides how long a record is cached, but actual behavior can differ by resolver, runtime, and caching policy. A TTL that is too long slows updates when instances change; a TTL that is too short increases query volume and load on DNS without guaranteeing clients immediately use new endpoints.

When designing:

1. Identify which layers cache DNS and the actual cache duration.
2. Monitor for **stale addresses** during rollouts, scale-downs, and failovers.
3. Configure connection pooling and lifetimes appropriately.
4. Retry via another endpoint when the contract permits.
5. Do not assume “changing DNS switches all connections immediately”.
6. Ensure resolution failures have clear timeouts and error handling.

### 6.4. DNS round-robin is not complete load balancing

A DNS name returning multiple A records can help distribute connections. However, DNS resolution and record ordering do not guarantee fairness, load awareness, instantaneous readiness, or fast failover. Some clients may pick the first IP, cache it for a long time, or reuse a single connection.

If advanced traffic policies are needed, use a client LB, reverse proxy, or service mesh. When using multi-IP DNS, understand the actual behavior of the client SDK.

## 7. Kubernetes: Service as the Logical Layer, Pods as Running Instances

A very typical example: Inventory runs in the `commerce` namespace, and a Deployment creates a group of Pods.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory
  namespace: commerce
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
          image: example.registry/inventory:v1
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: commerce
spec:
  selector:
    app: inventory
  ports:
    - name: http
      port: 80
      targetPort: 8080
  type: ClusterIP
~~~

This is an illustrative configuration. In practice, resource requests/limits, security context, termination behavior, and other settings may be required.

### 7.1. Logical name and DNS path

Service name: **inventory**. In the `commerce` namespace, the full DNS name is typically structured as:

~~~text
inventory.commerce.svc.cluster.local
~~~

The cluster domain suffix can be customized; `cluster.local` is just a common example.

From an Order Pod in the same namespace, the client can use:

~~~text
http://inventory:80
~~~

From another namespace, an explicit namespace-qualified name can be used, such as:

~~~text
http://inventory.commerce.svc.cluster.local:80
~~~

Do not hard-code Pod IPs or assume every environment uses the same cluster domain. Runtime values can be injected via configuration, while the service contract stays stable.

### 7.2. Service, ClusterIP, and endpoint pods

A **Kubernetes Service** is an API resource describing how to access a group of backends matching a selector and configuration. With a standard ClusterIP Service, the system provides a virtual IP for clients to call; the dataplane (e.g., kube-proxy or an alternative mechanism) forwards traffic to eligible endpoints.

A **Pod IP** is the specific address of the current Pod. A Pod can be replaced during deployment, restart, scaling, or node failure. Order should not persistently remember specific Pod IPs.

An **EndpointSlice** is a resource describing endpoints associated with a Service, including addresses and serving conditions. Endpoint availability is tied to readiness and terminating status according to Kubernetes/platform rules. Specific dataplane mechanisms may vary by cluster, so do not infer a single LB algorithm solely from the Service type.

~~~mermaid
flowchart TD
    O["Order Pod"] -->|"DNS: inventory.commerce.svc.cluster.local"| DNS["Cluster DNS"]
    DNS -->|"Service VIP"| VIP["Inventory Service / ClusterIP"]
    VIP --> DP["Cluster Data Plane"]
    EP["EndpointSlice / ready endpoints"] -.-> DP
    DP --> P1["Inventory Pod A"]
    DP --> P2["Inventory Pod B"]
    DP --> P3["Inventory Pod C"]
~~~

### 7.3. Readiness and liveness are not the same

**Readiness:** Whether the Pod is ready to receive new traffic. When readiness fails, the Pod is normally removed from the Service's active serving endpoint set according to the corresponding mechanism.

**Liveness:** Does the container need to be restarted because it is no longer making progress? An overly sensitive probe can cause restart loops and worsen availability.

**Startup probe:** Can protect a long startup phase so liveness/readiness probes do not react prematurely before the app finishes starting up.

Avoid tying readiness too tightly to every downstream service: when a shared database or dependency fails, all Pods becoming unready together can leave the Service with no endpoints to serve even functions that could still operate. Readiness should reflect **the ability to serve traffic according to contract**, not just process existence or an overly broad aggregate check.

### 7.4. Headless Service differs from ClusterIP

A Service configured with:

~~~yaml
spec:
  clusterIP: None
~~~

is a **headless Service**. With appropriate configuration, DNS can directly return Pod/endpoint addresses instead of a ClusterIP VIP. A common use case is systems that need to manage peer discovery themselves or perform client-side LB. Specific DNS and record behavior depends on Service/Pod/EndpointSlice and configuration.

**Headless does not mean no discovery**; it shifts part of the endpoint selection responsibility to the client or application protocol.

### 7.5. Kubernetes Service does not automatically manage API contracts

A Service name and selector do not replace versioning, idempotency, auth, or business boundaries. If v1 and v2 sit behind the same Service, the contracts of both versions must be compatible with the clients routed to them, or there must be explicit routing policies.

Separating Service names into `inventory-v1` and `inventory-v2` can be useful when specific version control is needed, but version names should not become a reason to force all consumers to update simultaneously on every deployment.

## 8. Dedicated Service Registry

Beyond Kubernetes DNS, systems running on VMs, across multiple datacenters, or in hybrid environments may use registries such as Consul, Eureka, or another control plane. Common functions include:

- Services register one or more endpoints;
- Clients or LBs query the list;
- Health checks/heartbeats maintain instance information;
- Lease expiry/deregistration removes invalid instances;
- Metadata such as zone, version, and protocol support routing;
- Watch/long poll/notifications help update the endpoint set over time.

### 8.1. Self-registration

Each instance registers its own address and metadata at startup:

~~~mermaid
sequenceDiagram
    participant I as Inventory instance
    participant R as Registry
    I->>R: Register(name, instanceId, host, port, zone)
    loop Heartbeat / lease
        I->>R: Renew lease / health
    end
    I->>R: Deregister on graceful shutdown
~~~

**Pros:** The instance actively provides accurate information about its port and metadata.  
**Risks:** If the process crashes without deregistering, leases or health detection must exist. If the wrong address is registered (localhost, non-routable IP, wrong NAT), clients may receive unreachable endpoints.

### 8.2. Third-party registration

An orchestrator/platform agent observes running instances and updates the registry on their behalf. The application does not need to know the registry protocol.

**Pros:** Reduces discovery library code in apps, fitting well with orchestrated platforms.  
**Risks:** The agent/controller may update slowly or drift between desired and actual state. Monitoring and reconciliation are required.

### 8.3. Registry outage

A registry is a **control-plane dependency**, yet not every in-flight request must call the registry directly. Clients/proxies can continue using **last-known-good endpoints** for a bounded duration.

You must define:

- When the registry is unreachable, does the client use cache and for how long is it retained?
- When all cached endpoints fail, does it fail fast?
- When the registry returns an empty list, is “no instances available” distinguished from “query failed”?
- When the registry recovers, how is the endpoint set updated?
- When the registry supplies an old dead endpoint, how does the client detect and exclude it?
- How is “split brain” of endpoint information across zones/clusters avoided?

Do not treat the registry as an absolute source of truth about real-time health at the exact moment each packet passes. Registry state, dataplane state, and actual process state can diverge for a period of time.

## 9. Combining Discovery with Load Balancing

Discovery answers **which endpoints can be used**. Load balancing answers **which endpoint to choose for the current request/connection**. The two steps may reside in the same library or in different components.

### Common backend selection policies

| Policy | Idea | When to consider |
|---|---|---|
| Round-robin | Cycle through backends | Backends have comparable capacity and request cost |
| Random | Pick randomly | Simple, can distribute fairly well at sufficient volume |
| Least-connections/least-requests | Prefer backends with fewer active requests | Request duration varies; requires useful metrics/estimates |
| Weighted | Backends receive traffic by weight | Canary, machines with different capacities |
| Locality-aware | Prefer endpoints in the same zone/region | Reduce latency and cross-zone traffic, needs failover |
| Consistent hashing | Try to map the same key to a relatively stable endpoint set | Cache affinity, watch out for membership changes |
| Priority/failover | Use primary group, fail over to backup group | Multi-zone/region, control cross-region risks |
| Outlier-aware | Temporarily eject continuously failing backends | Limit impact of broken instances, avoid ejecting too many |

**Sticky sessions** are sometimes needed for systems with local state, but in microservices consider keeping state in an appropriate store rather than relying on a single process living forever. Consistent hashing also does not replace durable storage when instances change.

### Beware of connection-level load balancing

Load balancing at the TCP layer can distribute **connections** rather than individual HTTP requests. A single long-lived HTTP/2 connection can carry many requests and cause skewed distribution even with multiple backends. When analyzing throughput, know whether the LB actually decides at L4, L7, or client-side.

## 10. Instance Lifecycle: From Startup to Shutdown

### 10.1. Startup

An Inventory process starting up typically needs to:

1. Load valid configuration and secrets;
2. Open listeners/network ports;
3. Initialize dependencies needed for core traffic;
4. Check readiness status;
5. Be added to the endpoint set by the registry/orchestrator;
6. Begin receiving traffic.

Do not rely solely on “process running” or “port 8080 open” if the application cannot yet process requests properly.

### 10.2. Scale-out

The orchestrator creates new instances. Before becoming ready, an instance may need to warm caches, complete appropriate migrations, or load models. Once ready, the endpoint appears. The LB starts sending traffic to it without requiring an Order redeploy.

### 10.3. Scale-in and graceful shutdown

A plan for reducing replicas typically needs:

1. Mark the instance **unready/draining**;
2. Give the control plane/dataplane time to update the endpoint set;
3. Stop accepting new work where possible;
4. Complete or hand off in-flight requests/jobs according to policy;
5. Close connections and deregister;
6. Let the process exit.

There may be a race window: a proxy/client selected the endpoint before readiness changed, or still holds an old connection. Hence callers need safe retries and idempotency for important side effects.

### 10.4. Rolling deployment

During a rollout, v1 and v2 may coexist behind a single logical name:

~~~mermaid
sequenceDiagram
    participant O as Order
    participant D as Discovery/Dataplane
    participant V1 as Inventory v1
    participant V2 as Inventory v2
    Note over D,V1: Start of rollout: v1 ready
    O->>D: ReserveInventory
    D->>V1: Route via endpoint set
    V1-->>O: Result
    Note over D,V2: v2 starts up then becomes ready
    O->>D: ReserveInventory
    D->>V2: Select v2 when eligible
    V2-->>O: Result
    Note over D,V1: v1 draining/removed
~~~

**Key condition:** v1/v2 must satisfy the contract versions that clients may call, or there must be separate routing rules. Discovery only decides where to send traffic; it does not make two incompatible API versions compatible.

## 11. Combining Logical Names with Versions and Traffic Routing

A logical service may have deployments:

~~~text
inventory-v1
inventory-v2-canary
inventory-v2-stable
~~~

Depending on the system, these are deployment/label names or upstream route names, not necessarily three independent business services.

Common routing approaches:

- **Weighted canary:** 5% of traffic to v2, the rest to v1;
- **Header-based:** Send requests carrying a test header to canary;
- **User/tenant cohort:** A designated group of users experiences the new version;
- **Blue/green:** Shift traffic between two backend groups as planned;
- **Shadow/mirror:** Send a copy of requests for observation, strictly controlling side effects.

### Limits to state clearly

- Weighted routing typically applies per request or per connection depending on proxy/LB; it does not guarantee exactly 5% in very small samples.
- Sticky sessions can make observed proportions differ from configured weights.
- Shadowing a payment command can be dangerous if the receiver executes side effects; only mirror traffic with safety mechanisms in place.
- A ready v2 endpoint does not mean it satisfies a new business contract; compatibility tests are needed.
- Rolling back code does not automatically roll back database schemas or already-executed side effects.

Do not put logic like “if IP is 10.20.1.27 then it is v2” inside Order. Version/cohort routing must rely on managed metadata and policies.

## 12. Service Mesh: Decoupling Routing Policy from the Application

In a service mesh environment, an application can send requests to a logical name, while a **sidecar or node-level proxy/dataplane** handles discovery, mTLS, retry policies, traffic splitting, metrics, and partial fault isolation.

~~~mermaid
flowchart LR
    O["Order App"] --> OP["Outbound Proxy"]
    CP[("Mesh Control Plane")] -. "endpoint discovery + routing policy" .-> OP
    CP -. "policy" .-> IP
    OP --> IP["Inbound Proxy"]
    IP --> I["Inventory App"]
~~~

### Potential benefits

- Consistent traffic/security policies across multiple languages.
- Applications avoid writing discovery and load-balancing code themselves.
- Central points for measuring latency/errors, certificate identity, and routing.
- Canary/failover can be adjusted via platform configuration.

### Costs and limitations

- Adds dataplane proxy/resource overhead and operational complexity.
- A misconfigured policy can have a wide blast radius.
- Mesh-level retries are not automatically safe for commands with side effects.
- Not all meshes use sidecars; some use ambient/node-level dataplanes or gateways.
- A mesh does not replace the application's responsibility for idempotency, consistency, and business state.

### Control plane and data plane

**Control plane:** Distributes service endpoints, policies, and configuration.  
**Data plane:** Actually forwards traffic and selects backends.

When the control plane temporarily fails, the dataplane may continue serving with received configuration, depending on implementation and lifecycle. However, if configuration becomes too stale or backends churn heavily, stale endpoints will still cause errors. Do not claim “the mesh has no single point of failure” just because proxies are distributed; evaluate the control plane, CA, DNS, and gateways as well.

## 13. User-Facing Logical Identifiers and Ingress Differ from Service-to-Service

An external internet client usually does not call a Pod IP or `inventory.commerce.svc.cluster.local`. Instead:

~~~text
https://api.example.test/orders
           ↓
API Gateway / Ingress
           ↓
Order Service
           ↓
Inventory Service (internal discovery)
~~~

Distinguish:

- **Public route:** Public domain and path for clients, e.g., `api.example.test/orders`.
- **API gateway/ingress:** Entry point managing auth, routing, rate limits, and public contracts.
- **Internal service name:** Logical address Order uses to call Inventory.
- **Runtime endpoint:** Specific Pod/VM handling the request.

A public URL does not necessarily map 1:1 to a microservice. A gateway can serve a composite API aggregated from multiple backends; multiple URLs can route to the same service.

### Do not confuse host/path routing with discovery

An ingress rule “/inventory → Inventory Service” is a **routing rule**. Discovery needs to supply the endpoints behind Inventory for the route to actually work. Both layers may reside in the same controller, but they solve different problems.

## 14. Service Name and Security Identity Are Not Synonymous

A client resolves the name “payment” to the address `10.20.1.9`. That **does not prove** the process at `10.20.1.9` is legitimately Payment authorized to receive sensitive information.

Separate:

1. **Naming:** Which logical service does the client want to call?
2. **Resolution:** Which endpoints does that name map to?
3. **Authentication:** Can the endpoint prove a trusted identity?
4. **Authorization:** Does the caller have permission to perform the operation?
5. **Policy:** Where must traffic flow, how is it encrypted and audited?

### 14.1. DNS is not identity authentication

DNS provides name-to-address mapping; risks include misconfiguration, bad caches, spoofed routing, or compromised DNS/network. TLS/mTLS with proper certificate validation and trust policies is needed, especially for sensitive data.

### 14.2. Workload identity and mTLS

A common model is assigning an identity to a workload, such as a service account or an attested identity. With mTLS, both parties mutually authenticate based on certificates/SANs and trust domains, and authorization policies then determine whether Order is allowed to call ReserveInventory.

Illustrative identity example:

~~~text
spiffe://example.test/ns/commerce/sa/inventory
spiffe://example.test/ns/commerce/sa/order
~~~

This is a **workload identifier** within a trust domain, distinct from the network name `inventory.commerce.svc.cluster.local`. A workload can move across nodes/IPs while keeping its identity policy; certificate issuance/rotation and enforcement must be implemented properly.

**Avoid:** Checking only “is the hostname/IP in a private subnet” and treating that as sufficient access authorization. A private network does not replace authentication and authorization.

### 14.3. DNS rebinding, SSRF, and untrusted destinations

If an application allows users to input arbitrary URLs and the server resolves and calls them, that creates a **Server-Side Request Forgery (SSRF)** risk surface. Maintain an allowlist of hostnames/service identities, validate schemes/ports, control redirects, apply egress policies, and verify resolved addresses do not exceed allowed ranges.

Do not build dynamic discovery by trusting a user-supplied service name string directly when it could grant access to internal services outside their authorization.

## 15. Multi-Zone and Multi-Region: One Logical Service Can Have Multiple Endpoint Sets

Within a region, a service can run across multiple availability zones. You need to balance latency, cross-zone costs, fault domains, and capacity.

Example:

~~~text
Inventory logical service
   ├── Region A
   │    ├── Zone A1: 3 instances
   │    └── Zone A2: 2 instances
   └── Region B
        ├── Zone B1: 4 instances
        └── Zone B2: 2 instances
~~~

### 15.1. Locality-aware routing

Preferring endpoints in the zone closest to the caller can reduce latency and egress costs. However, if that zone fails, routing must have a policy to fail over to another zone/region when permitted.

### 15.2. Failover is not just picking another IP

When switching Payment to another region:

- Is transaction data available at the standby location yet?
- Are there replication lags, conflicts, or shared idempotency keys?
- An operation committed in Region A, but the response was lost; does Region B know?
- Are certificates/trust and authorization compatible?
- Are there legal/data-location or residency restrictions?

**Discovery enables finding endpoints; it does not solve multi-region data consistency.** Automatically failing over an operation with side effects without reconciliation can cause duplicate transactions.

### 15.3. Multi-cluster

The name `inventory` in Cluster X does not automatically resolve `inventory` in Cluster Y. You need federation, cross-cluster DNS, gateways, multi-cluster service mesh, or an explicitly designed routing mechanism. You must decide how to scope service identities by cluster/region/environment to avoid hitting the wrong environment.

## 16. Handling Errors When Endpoints Change

### 16.1. Old endpoint has disappeared

A client may call an old IP because DNS cache or endpoint cache has not updated yet. The result may be connection refused, timeout, or reset. Needed:

- Connection and overall request timeouts;
- Refresh/re-resolve endpoints upon valid signals;
- Retry to another endpoint with a bounded **budget**;
- Only retry operations with safe semantics/idempotency;
- Do not loop endlessly on the same failing IP.

### 16.2. Instance is alive but not ready

The health registry may have just updated, while the client still holds a connection to the old instance. The app needs to handle contract errors or draining status rather than assuming discovery eliminates 100% of request failures.

### 16.3. Empty endpoint set

A logical service may temporarily have no healthy backends. The client should return a dependency unavailable error or degrade according to contract, rather than sending traffic to an arbitrary endpoint. If a fallback exists, define what data is used and what staleness is acceptable.

### 16.4. Registry/DNS failures

Distinguish:

- **Resolve** failure: cannot obtain an address;
- **Connect** failure: has an address but cannot connect;
- **Application** failure: backend received and processed the request but returned an error;
- **Ambiguous outcome**: may have committed, response did not arrive.

Each type requires different measures. Retrying a payment POST cannot be decided solely from a “timeout”. Idempotency keys and status-check APIs or reconciliation are required.

### 16.5. Connection pools and long-lived streams

A long-lived HTTP/2 or gRPC connection can keep sending many requests to one backend after the endpoint set has changed. Techniques such as max connection lifetime, graceful GOAWAY/draining, pool rotation, and appropriate load balancing can help shift traffic. Do not simply tweak DNS TTL and expect all streams to switch backends automatically.

## 17. Timeouts, Retries, and Load Balancing Must Coordinate

An endpoint failure often triggers retries. However, retries across multiple layers can turn a minor error into a traffic storm:

~~~text
Client 3 attempts
  × Gateway 3 attempts
  × Service SDK 3 attempts
  = up to 27 attempts for one logical request
~~~

Do not let every layer retry independently with unrelated budgets. A sound approach requires:

- An overall deadline propagated and decremented by elapsed time;
- Retrying only when errors are transient and the operation is safe to repeat;
- Exponential backoff + jitter, with bounded count and total duration;
- Choosing a different endpoint after a network failure when warranted;
- Circuit breakers/outlier detection to avoid repeatedly failing backends;
- Not ejecting all endpoints just because a shared dependency is failing;
- Observing retry rates and refused/timeout/reset counts by backend and version.

### Retry vs. load balancing

A load balancer selects a backend for **each attempt/request**. A retry creates a **new attempt** after a failure. The two behaviors can combine, but they are not the same thing.

### Hedged requests

Some systems send an extra parallel request if the first attempt is slow, then use whichever result arrives first. This can improve tail latency for **idempotent queries**, but increases load and risks duplicate side effects. Do not apply hedging automatically to AuthorizePayment or ReserveInventory without special semantics guaranteeing safety.

## 18. Readiness, Health, and Outlier Detection

Three distinct concepts:

**Liveness:** Is the process alive/making enough progress not to require a restart?

**Readiness:** Is the instance currently eligible to receive new traffic per contract?

**Outlier detection:** A proxy/client observes a backend experiencing abnormal errors or latency and temporarily reduces/blocks traffic to that backend.

There can be multiple signal sources. The registry/control plane supplies the endpoint list; the dataplane can still use local observations to avoid a failing instance that the registry has not updated yet.

### Avoiding total pool ejection disasters

If all Inventory instances return 503 because a shared DB is in an outage, an overly sensitive policy could temporarily eject all backends. This does not fix the root cause and can make recovery harder. Set ejection percentage limits, alerts, sensible fallbacks, and distinguish application 4xx errors from backend failures.

### Should health checks call the database?

A health probe can check an essential dependency, but if all Pods fail readiness when the DB slows down temporarily, the service may lose all endpoints. Sometimes that is the right behavior because no Pod can serve; other times **degradation** is needed for read-only/cached operations. The decision must be based on contract and request scope, rather than a single probe serving conflicting needs.

## 19. Java Example: Calling a Logical Service Instead of an Instance IP

### 19.1. HTTP client with a stable base URI

Example of a Java application using an environment-provided service DNS name:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class InventoryClient {
    private final URI baseUri;
    private final HttpClient client;

    public InventoryClient(String serviceBaseUrl) {
        this.baseUri = URI.create(serviceBaseUrl);
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build();
    }

    public String getAvailability(String sku) throws Exception {
        URI target = baseUri.resolve("/inventory/availability?sku=" +
                java.net.URLEncoder.encode(
                        sku, java.nio.charset.StandardCharsets.UTF_8));

        HttpRequest request = HttpRequest.newBuilder(target)
                .GET()
                .timeout(Duration.ofSeconds(2))
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Inventory HTTP status " + response.statusCode());
        }
        return response.body();
    }
}
~~~

Configuration when running in the `commerce` namespace:

~~~text
INVENTORY_BASE_URL=http://inventory.commerce.svc.cluster.local:80
~~~

**Key point:** The client does not need to know which Pod serves the request. The logical service and contract are stably configured; the DNS/Service/dataplane layers handle mapping to runtime endpoints.

**Limitations of the example:** This is a minimal illustration, lacking structured error handling, auth, tracing, JSON mapping, overall deadline propagation, or retry policy. When using HTTPS/mTLS, certificate/trust and hostname identity must be properly managed. Do not copy into production without these elements.

### 19.2. Do not create a new client per request unnecessarily

Connection pooling and reuse generally reduce latency, TLS handshakes, and resource costs. However, pools need size limits, stale connection handling, and proper lifecycles so rollouts do not keep sending traffic indefinitely to draining instances.

### 19.3. Service base URL is configuration, not a hard-coded IP

An application can use environment config or a service catalog:

~~~text
inventory.baseUrl = http://inventory.commerce.svc.cluster.local
payment.baseUrl   = http://payment.commerce.svc.cluster.local
~~~

When moving from Kubernetes to VMs or multi-cluster, the logical endpoint in configuration can change, while business code calling `InventoryPort`/`PaymentPort` interfaces remains unchanged.

### 19.4. Port/adapter helps hide transport

~~~java
public interface InventoryPort {
    ReservationResult reserve(
            String orderId,
            String sku,
            int quantity,
            String idempotencyKey);
}
~~~

The application service depends on this interface rather than a specific instance URL. An HTTP/gRPC adapter implements the interface and uses discovery at the transport layer. This design supports testing and reduces transport coupling, while still keeping the business contract consistent.

## 20. Example Application with Client-Side Discovery

Suppose the registry returns:

~~~json
{
  "service": "inventory",
  "version": "v2",
  "endpoints": [
    {"instanceId": "inv-a", "host": "10.20.1.11", "port": 8080, "zone": "a", "ready": true},
    {"instanceId": "inv-b", "host": "10.20.1.12", "port": 8080, "zone": "b", "ready": true}
  ]
}
~~~

A client resolver can use this endpoint set to select a backend. Pseudocode:

~~~text
resolve(serviceName):
    endpoints = endpointCache.get(serviceName)
    if endpoints stale:
        endpoints = registry.refresh(serviceName)
    return endpoints filtered by readiness and routing policy

invoke(serviceName, request, deadline):
    candidates = resolve(serviceName)
    selected = loadBalancer.choose(candidates)
    response = transport.call(selected, request, remainingDeadline)
    if transient failure and retry budget remains and operation is safe:
        maybe refresh endpoints
        choose an appropriate next candidate
        retry with same logical operation ID
    return result or documented failure
~~~

Mistakes to avoid:

- Treating `ready` status from the registry as an absolute guarantee the endpoint is healthy.
- Refreshing the registry on **every request** without reason, creating a control-plane dependency on the data path.
- Retrying with a new idempotency key for the same command.
- Caching endpoints forever.
- Automatically sending sensitive commands to another zone/region without checking data and policies.
- Trusting every endpoint returned by an untrusted registry without verifying identity.

## 21. Summary Diagram: Order Calling Inventory During Scale and Rollout

~~~mermaid
sequenceDiagram
    participant O as Order
    participant D as Service DNS
    participant LB as Inventory Service / Proxy
    participant I1 as Inventory v1
    participant I2 as Inventory v2
    participant CP as Orchestrator / Discovery
    CP->>CP: Create Inventory v2
    CP->>I2: Readiness probe
    I2-->>CP: READY
    CP->>LB: Endpoint set adds v2
    O->>D: Resolve inventory
    D-->>O: Service address
    O->>LB: ReserveInventory(orderId)
    LB->>I2: Route request
    I2-->>LB: Reservation result
    LB-->>O: Result
    CP->>I1: Draining
    CP->>LB: Remove I1 from ready endpoints
    Note over O,LB: Client still calls the same logical name
~~~

Lessons:

1. The logical name `inventory` does not change.
2. Instance IDs, IPs, and versions can change.
3. The orchestrator/registry updates membership.
4. DNS and the dataplane may have different caching/propagation mechanisms.
5. Clients need to handle errors during endpoint churn.
6. When v1/v2 coexist, contract compatibility is a requirement separate from discovery.

## 22. Observing and Diagnosing Discovery/Routing

If Order fails when calling Inventory, you need to know which layer the problem belongs to:

| Layer | Suggested Metrics/Logs | Diagnostic Question |
|---|---|---|
| DNS | Resolve success/failure, query latency, TTL/cache behavior | Can the name be resolved? |
| Registry/control plane | Registered instances, watch lag, lease expiries | Is the endpoint set updating in time? |
| Service/EndpointSlice | Ready endpoints, endpoint churn | Does the Service have ready backends? |
| Dataplane/LB | Upstream resets, no healthy upstream, selection distribution | Is the request routed to the right backend? |
| Network | TCP connect, TLS handshake, packet loss | Is the connection path working? |
| Application | HTTP/gRPC codes, latency, exceptions | Backend received request, what error occurred? |
| Version routing | Traffic split, canary errors, contract mismatch | Is it routing to the wrong version or cohort? |
| Connection pooling | Active connections, long-lived sessions, stale hosts | Is the client holding old connections? |
| Authorization | mTLS identity, 401/403, policy deny | Are identity and permissions valid? |
| Reliability | Retry attempts, circuit state, timeout budget | Are recovery policies making things worse? |

### Illustrative structured logs

~~~text
traceId=abc123
callerService=order
targetLogicalService=inventory
resolvedName=inventory.commerce.svc.cluster.local
selectedEndpoint=10.20.1.27:8080
instanceId=inv-b
zone=b
attempt=1
connectLatencyMs=15
httpStatus=503
errorClass=UPSTREAM_UNAVAILABLE
~~~

In production, limit sensitive data/PII in logs; endpoint IPs and workload identities may require access policies. Service-to-service traces should link spans and indicate the chosen route, without creating high-cardinality metrics by attaching `instanceId`/`userId` to every time series.

### Two perspectives to separate

- **Service-level SLO:** What percentage of Order calls to Inventory succeed?
- **Instance-level diagnostics:** Which Pod is failing, and is it isolated to a specific zone/version?

A service with a good SLO can still have a failing instance that has been failed over; a service with all Pods running can still fail due to DNS/proxy/auth.

## 23. Common Anti-Patterns

**1. Hard-coding an instance's IP:port.** When scaling/restarting, the client goes stale. Use a service name + discovery.

**2. Equating a DNS name with a trusted workload identity.** DNS returns an address, not authorization. Use TLS/mTLS and proper authz.

**3. Using a Pod IP or container name outside its lifecycle scope.** Pods can be replaced. A Service/VIP/registry is a more stable layer for callers.

**4. Assuming a DNS TTL change switches all TCP connections immediately.** Pools/HTTP2/gRPC can hold long-lived connections; manage lifecycle and draining.

**5. Returning all running instances without checking readiness.** May route to instances still starting up or draining.

**6. Tying readiness too tightly to every secondary dependency.** Can drop all backends just because an optional feature fails that isn't needed for all requests.

**7. Selecting endpoints from a cache with no expiry.** The registry changes, yet the client keeps calling dead IPs. Refresh, detect failures, and bound staleness.

**8. Having clients query the registry directly on every request.** Increases control-plane dependency and latency; use an appropriate cache/watch strategy.

**9. Treating the registry as 100% proof an instance can handle requests.** Health signals have race conditions and propagation delays.

**10. Retrying every request when an instance fails.** Causes duplicate side effects for POST/Payment without idempotency; set budgets.

**11. Increasing replicas without increasing backend capacity.** Discovery adds endpoints, yet they all contend on the same DB or external quota.

**12. Using one unscoped service name across staging/prod.** Risks calling the wrong environment, breaking isolation and data.

**13. Encoding version routing in business code via instance IP or hostname.** Use metadata/traffic policies and contract versioning.

**14. Forgetting graceful shutdown.** Endpoints are terminated while in-flight operations remain; draining, timeouts, and safe retries are needed.

**15. Auto-routing across regions without considering state.** Network failover does not mean data/payment state is consistent.

**16. Monitoring only 5xx without endpoint-level context.** Cannot tell DNS failures, no healthy upstream, TLS, or application errors apart.

**17. Adding an LB proxy and removing all error handling from the app.** Proxies do not eliminate timeouts, ambiguous commits, idempotency, or business compensation.

**18. Treating a Kubernetes Service as a bounded context.** A Service is a networking object, not proof of domain ownership.

## 24. Decision Tree for Choosing Discovery/Routing

~~~mermaid
flowchart TD
    A["Client needs to call a logical service"] --> B{"Running on an orchestrator with Service DNS/LB?"}
    B -- "Yes" --> C["Prefer stable service name and native service routing"]
    B -- "No" --> D{"Registry / platform discovery available?"}
    D -- "Yes" --> E["Client-side or proxy-side resolver"]
    D -- "No" --> F["Define suitable discovery or use managed LB/DNS"]
    C --> G{"Need canary, locality, mTLS, advanced policies?"}
    E --> G
    F --> G
    G -- "Yes" --> H["Appropriate gateway / mesh / LB policy"]
    G -- "Not yet" --> I["Keep solution simple, measure SLO"]
    H --> J["Readiness, endpoint lifecycle, retry, auth, metrics"]
    I --> J
~~~

A service mesh is not necessary when Kubernetes Service meets all requirements. A separate registry is not necessary when the platform already manages endpoints. Prefer **one clear discovery path with minimal overlapping layers and strong debuggability**.

### Short ADR template

~~~text
Context:
- Number of services/replicas and runtime environment:
- Existing orchestrator system:
- Need for scaling, rollouts, multi-zone:
- Network/auth/trust requirements:

Options:
A. Native Service DNS + ClusterIP
B. Registry + client-side load balancing
C. Proxy/gateway/service mesh routing

Decision:
- Logical service name:
- Scope (namespace/environment/region):
- Endpoint owner/discovery source:
- Load balancing policy:
- Readiness/draining:
- Authentication/authorization:
- Timeout/retry/idempotency:
- Observability:
- Failure fallback:
- Re-evaluation conditions:
~~~

## 25. Practice Exercise 1: Detecting Hard-Coded Instances

**Context:** An Order service calls Inventory at `http://10.20.1.14:8080`. Inventory has 3 replicas, undergoes frequent rolling deploys, and scales on weekends.

**Requirements:**

1. Explain why a hard-coded IP causes errors when a Pod is replaced.
2. Define an appropriate service name and namespace/environment scope.
3. Draw the service discovery path from Order to Inventory.
4. Design readiness for Inventory.
5. List needed changes in app configuration, HTTP client, and tests.
6. Explain what happens to open connections when a Pod is terminated.
7. Design a rollout test without changing Order code.

**Expected outcome:** Order calls a stable logical name; deployments can swap instances; new requests route to eligible endpoints; callers still handle network errors safely.

## 26. Practice Exercise 2: Configuring a Kubernetes Service

Given an Inventory Deployment with 3 replicas in the `commerce` namespace on port 8080.

**Tasks:**

1. Write a ClusterIP Service manifest with port 80 and targetPort 8080.
2. Choose selector `app=inventory` matching the Pod labels.
3. Add a suitable `readinessProbe` for endpoint `/health/ready`.
4. From an Order Pod in the `commerce` namespace, describe calling `http://inventory`.
5. From the `billing` namespace, describe the more fully qualified name.
6. When an Inventory Pod is not ready, explain how Service endpoint membership changes.
7. When a Pod is recreated with a new IP, explain why Order does not need to change its URL.
8. When DNS still resolves the Service but there are no ready endpoints, describe possible errors and how callers should handle them.

**Note:** Actual deployment is not required if no cluster is available. You can demonstrate via diagrams and simulated lifecycle tests.

## 27. Practice Exercise 3: Registry and Client-Side LB

Suppose the registry returns:

~~~text
inventory:
  - 10.0.0.11:8080, zone-a, ready
  - 10.0.0.12:8080, zone-a, ready
  - 10.0.1.11:8080, zone-b, ready
~~~

Design a resolver/client LB that:

- Fetches the endpoint set by logical service name;
- Caches with appropriate expiry and refresh;
- Prefers zone-a when Order runs in zone-a;
- Fails over to zone-b when both zone-a endpoints fail;
- Does not blindly retry non-idempotent commands;
- Measures selected backend, connection errors, retries, and resolve duration;
- Handles registry timeouts while cached endpoints remain usable;
- Handles all endpoints returning errors;
- Ensures endpoints pass identity verification when using TLS/mTLS.

Draw a sequence diagram for a first successful request and a request requiring failover.

## 28. Practice Exercise 4: Rollout and Stale Client Cache

**Scenario:** Inventory v1 has Pod IP `10.1.0.5`; a gRPC client holds a long-lived connection. The Deployment replaces v1 with v2 at `10.1.0.9`. DNS/Service has updated, but the client still encounters resets on the old connection.

**Analysis:**

1. Why does a DNS update not necessarily move an existing connection?
2. Name the places where endpoints may be cached: OS, runtime, client SDK, proxy.
3. Distinguish connection errors from errors where the backend already committed but the response was lost.
4. Propose connection draining, max age, retry budget, and idempotency.
5. Which metrics prove traffic has shifted to v2?
6. How do you verify v1/v2 contract compatibility?
7. When v2 is rolled back, what might happen to in-flight requests?

**Output:** A short runbook with detection criteria, impact mitigation, and recovery verification.

## 29. Practice Exercise 5: Separating Discovery and Authorization

**Scenario:** Order resolves the name `payment` to an endpoint in a private subnet. Another service can also reach that subnet but does not have permission to create charges.

Explain:

1. Why “being inside an internal network” is not enough?
2. How to authenticate Payment's true workload identity?
3. How Payment verifies the caller is Order and has permission for AuthorizePayment?
4. What must be done regarding certificate rotation, trust domains, and deny policies?
5. If a service name resolves to the wrong endpoint, how can TLS/mTLS detect the wrong identity?
6. How to prevent an arbitrary user-supplied internal endpoint from becoming SSRF?

**Output:** A diagram separating naming, resolution, authentication, authorization, and policy enforcement.

## 30. Review Questions

1. How does a logical service differ from an instance ID and an endpoint?
2. Why can one service have many Pod IPs while having only one logical name?
3. What problem does service discovery solve that an API contract does not solve on its own?
4. How do client-side discovery and server-side discovery differ regarding who selects the backend?
5. How can DNS A/AAAA, CNAME, and SRV records participate in resolution?
6. Why is DNS TTL not enough to guarantee requests switch immediately to a new Pod?
7. In Kubernetes, how does a ClusterIP Service differ from a Pod IP?
8. How do EndpointSlice and readiness relate to the set of served backends?
9. What additional responsibilities does a headless Service shift onto the client?
10. Why might a Pod that is Running but not Ready not receive traffic?
11. How do liveness probes and readiness probes differ in objective?
12. Why does registry self-registration need leases/heartbeats when an instance crashes?
13. Does a registry outage always fail all current requests? Why?
14. When the endpoint cache is stale, what should the client do besides infinite retries?
15. How does an endpoint returning 503 due to a shared DB outage differ from a crashed Pod?
16. What effect do request-level vs. connection-level load balancing have on HTTP/2 streams?
17. When using a 5% canary, what causes observed proportions not to equal exactly 5%?
18. Why does service discovery not automatically solve schema compatibility between v1 and v2?
19. When scaling from 3 to 10 replicas, does Order need to change endpoint code/config?
20. During scale-in, why is unready/draining needed before shutdown?
21. Is a logical service name synonymous with an authenticated security identity?
22. What does mTLS solve that DNS/registries do not solve?
23. How must multi-zone routing handle a local zone failure?
24. Why can multi-region failover be dangerous for payment side effects?
25. When Order calls Payment and times out, why can't it immediately switch endpoints and retry with a new payment ID?
26. What policies can a service mesh provide, and why does it not replace business error handling?
27. Distinguish control plane and data plane in a service mesh or routing system.
28. If Service DNS resolves properly yet returns “no healthy upstream”, which components must be checked?
29. If backend selection distributes traffic unevenly, which metrics and connection traits should be inspected?
30. If all Pods are healthy yet the caller gets 403, is this likely a discovery error or an authorization/policy error?
31. Why does hard-coding version names in the client sometimes increase release coupling?
32. When is native Kubernetes Service sufficient, and when should a dedicated registry/mesh be considered?
33. How does a public gateway differ from internal service DNS?
34. How do you verify a client does not accidentally call staging while running in production?
35. Which tests prove address resolution tolerates instance churn?

## 31. Checklist for Designing Discovery and Routing

- [ ] Logical service names express capabilities/contracts, not an IP or single instance's name.
- [ ] Service names are scoped by environment/namespace/cluster/region as needed.
- [ ] Each instance has its own runtime endpoint and clear lifecycle.
- [ ] Applications do not hard-code volatile Pod/VM IP lists.
- [ ] There is one clear discovery source (DNS, registry, orchestrator/control plane).
- [ ] Client-side or server-side resolution is chosen with rationale and ownership.
- [ ] Readiness and deregistration reflect the ability to accept new traffic.
- [ ] Graceful shutdown/draining is in place to reduce errors on scale-in/rollout.
- [ ] Clients understand DNS/registry caching, TTLs, and connection pooling.
- [ ] It is never assumed that DNS changes close all old connections.
- [ ] Timeouts, retry budgets, and ambiguous-outcome handling are bounded and defined.
- [ ] Commands with side effects use idempotency and reconciliation when needed.
- [ ] Load balancing policies match request cost, locality, and capacity.
- [ ] Version/canary routing is applied without breaking contracts.
- [ ] Observability covers DNS, registry, LB/proxy, network, and application layers.
- [ ] Empty endpoint sets and stale caches can be detected.
- [ ] Multi-zone/region failover accounts for consistency and security.
- [ ] Service names are not treated as authentication; authn/authz are enforced separately.
- [ ] Policies prevent unauthorized requests to internal endpoints.
- [ ] Tested against Pod crashes, rollouts, scaling, registry/DNS outages, and long-lived connections.
- [ ] An ADR documents the discovery choice and re-evaluation conditions.

**Conclusion:** Logical service identity is how you keep **what the client wants to call** stable despite changing infrastructure. Runtime instance address resolution is how you map that name to an **eligible endpoint set** and select a backend for the request. DNS, registries, Kubernetes Services, load balancers, and service meshes provide variants of this mechanism; they reduce location coupling and support scaling/rollouts/failover, but they do not replace compatible contracts, identity authentication, timeouts, idempotency, or distributed error handling.
