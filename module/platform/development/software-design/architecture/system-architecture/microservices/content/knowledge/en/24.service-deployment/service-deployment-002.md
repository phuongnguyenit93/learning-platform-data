# Multiple Instances, Multiple Availability Zones, and Load Distribution in Microservices

> **Topic:** Software Design Architecture → System Architecture → Microservices → Service Deployment.
>
> **Focus:** How to serve an API using multiple instances, distribute them across Availability Zones (AZs), route traffic to healthy instances, and preserve operational capacity when a Pod, node, or an entire AZ fails.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish between instance, replica, Pod, node, cluster, AZ, and Region, and clearly state which fault domain each protects against.
2. Design a multi-replica service across multiple nodes and multiple AZs to eliminate single points of failure.
3. Understand the request path through DNS, regional load balancers, ingress/gateways, service discovery, and backend selection mechanisms.
4. Choose among round-robin, weighted routing, least connections, least outstanding requests, and session affinity based on traffic characteristics.
5. Design readiness, liveness, and startup probes, graceful shutdown, and connection draining.
6. Calculate spare capacity for a single-AZ loss scenario and distinguish theoretical capacity from SLO-compliant capacity.
7. Illustrate Deployments, Services, topology spread constraints, PodDisruptionBudgets, and HPA in Kubernetes.
8. Identify remaining single points of failure across databases, brokers, caches, identity, configuration, and networking.
9. Establish dashboards, alerts, failover testing, and operational runbooks to prove a service actually maintains availability.

Numbers and configurations in this lesson are illustrative examples. They must be validated against real traffic, dependency graphs, quotas, and actual platform capabilities.

## 2. Why Is a Single Instance Not Enough?

Suppose the Order Service has only a single JVM process:

~~~text
Client → API Gateway → Order Service #1 → Order Database
                         │
                         └→ Inventory Service
~~~

If this process crashes, hits OOM, restarts during a deployment, or its host loses network connectivity, every request depending on it can fail. Moving to three instances:

~~~text
Client → Load Balancer ─┬→ Order #1
                        ├→ Order #2
                        └→ Order #3
~~~

If #1 goes down, the LB can remove it from the healthy backend pool; #2 and #3 continue serving new requests. However, if all three reside on the **same node**, a node crash takes down the entire service. If all three nodes reside in the **same AZ**, losing that AZ still impacts every instance.

Therefore, distinguish two goals:

- **Scale-out:** increasing processing capacity or throughput via multiple replicas.
- **High availability:** preventing replicas from failing simultaneously and shifting traffic to healthy replicas during faults.

Adding replicas can serve both goals, but only when replicas are properly placed, dependencies are protected, and sufficient spare capacity is maintained.

## 3. Terminology and Fault Domains

| Term | Meaning | What It Does Not Guarantee on Its Own |
| --- | --- | --- |
| **Instance** | A running process/copy of a service | Not necessarily on a separate machine |
| **Replica** | A copy serving the same contract, usually deployed from the same image | Not guaranteed independent across nodes/AZs |
| **Container** | Packaging and runtime unit for software | Does not represent a dedicated machine |
| **Pod** | Kubernetes scheduling unit consisting of one or more containers | May share a node with many other Pods |
| **Node** | VM/physical machine running workloads | May reside in the same AZ as other nodes |
| **Availability Zone** | Infrastructure domain within a Region designed for fault isolation | Does not eliminate all shared region-wide faults |
| **Region** | Broader deployment area, typically containing multiple AZs | Does not replicate to other regions by default |
| **Load Balancer** | Component distributing connections/requests across backends | Does not know business success unless instrumented |
| **Service discovery** | Mechanism to locate currently available endpoints | Does not replace real request health/timeouts |

Fault domain diagram:

~~~text
Region R
├── AZ-A
│   ├── Node A1 ── Order Pod 1
│   └── Node A2 ── Order Pod 2
├── AZ-B
│   ├── Node B1 ── Order Pod 3
│   └── Node B2 ── Order Pod 4
└── AZ-C
    ├── Node C1 ── Order Pod 5
    └── Node C2 ── Order Pod 6
~~~

A failure in Pod 1 affects only that Pod. Node A1 dying takes down Pods on that node. An AZ-A outage can take down all nodes/Pods in AZ-A. If the database or identity provider relies on a single endpoint dependent on AZ-A, Pods in B/C may still fail to serve business operations.

**Multi-AZ is a technique to reduce infrastructure blast radius**, not a guarantee that all failures are independent.

## 4. Reference Architecture: Multiple Replicas Across Three AZs

~~~text
                         Client / Mobile / Web
                                  │
                           DNS / Edge / WAF
                                  │
                          Regional L7 Load Balancer
                                  │
                   ┌──────────────┼──────────────┐
                   │              │              │
                 AZ-A           AZ-B           AZ-C
                   │              │              │
                 Ingress        Ingress        Ingress
                   │              │              │
               Order Pods      Order Pods     Order Pods
                 A1..A4         B1..B4         C1..C4
                   └──────────────┼──────────────┘
                                  │
                         Database / Broker
                         Multi-AZ topology
                                  │
                             Monitoring
~~~

A normal request may traverse these steps:

1. Client resolves the domain and connects to the LB endpoint.
2. LB accepts the connection or request and selects an upstream.
3. Ingress/Gateway authenticates and routes to Order.
4. Service discovery provides the list of eligible Order Pods.
5. Internal LB or client selects a Ready Pod.
6. Pod executes business logic, calling the database and other services.
7. System emits metrics, logs, and traces at required boundaries.

If Pod A1 fails, the endpoint list updates and new traffic shifts to other Pods. If AZ-A dies, the ingress path must still have backends in B/C; mandatory dependencies must also continue operating or fail over within the time budget.

### 4.1. How Many AZs Are Needed?

Two AZs may suffice for certain workloads and platforms, while three AZs are typically convenient for distributing capacity, maintaining quorum in specific components, and absorbing the loss of one fault domain. The right AZ count depends on database/broker design, load scale, cost, and RTO/RPO targets.

Never assume a broker cluster retains quorum simply because "there are three AZs"; verify actual placement and replication settings.

## 5. Are Multiple Replicas Truly Stateless?

Running the same code across multiple instances works easiest when any instance can handle any valid request without relying on state confined to a single process.

| State | Risk If Stored Only in Pod | Common Solution |
| --- | --- | --- |
| HTTP session | Pod switch logs user out or loses state | Stateless tokens or shared session store |
| Shopping cart | Pod crash loses cart | DB or distributed cache with clear TTL and consistency |
| Idempotency key | Retry to another Pod creates duplicate transactions | Durable store with unique constraint |
| In-progress file upload | Pod replacement loses file | Object storage and resumable uploads |
| Running job | Pod crash loses job or duplicates run | Queue, checkpoints, leases, idempotent jobs |
| Cron task | Every replica triggers once → multiplied side effects | Dedicated scheduler, leader election, or locked jobs |
| Local cache | New Pod lacks data, increasing DB load | TTL, warm-up, cache stampede protection |

**Being stateless at the HTTP layer does not mean the overall system has no state.** State managed in DBs/caches/event stores still needs a multi-AZ strategy and concurrency protection.

### 5.1. Session Affinity Does Not Replace Shared State

Sticky sessions send a client back to the same backend. This can improve cache locality, yet it can overload one Pod and bind users to it. When that Pod/zone fails, clients must still fail over to another backend, so critical state must remain recoverable.

### 5.2. Do Not Use Pod-Local Locks for System-Wide Business Logic

If each replica uses a `synchronized` block or in-memory mutex, it only guards concurrency within **one process**. To prevent two replicas from creating duplicate payments or running an exclusive job concurrently, use constraints/transactions, distributed leases with fencing, or equivalent mechanisms.

## 6. Load Balancing Happens at Multiple Layers

### 6.1. DNS and Global Routing

DNS can route clients to a region or endpoint; some services support weighted/failover/latency routing. However, DNS is often cached by resolvers and clients. **TTL does not guarantee every client switches to a new endpoint instantaneously**; existing connections continue using old addresses.

DNS generally handles region/entry-point selection. Individual Pod health is typically managed at LB/service discovery layers closer to the Pods.

### 6.2. L4 Load Balancer

L4 operates on TCP/UDP streams based on connection metadata. It suits protocols not requiring HTTP-aware proxies or TLS termination (pass-through). Some L4 LBs balance **per connection**, causing uneven request distribution for apps with long-lived connections or HTTP/2/gRPC multiplexing.

### 6.3. L7 Load Balancer

L7 understands HTTP/gRPC requests well enough to route by host, path, headers, version, apply weights, or support canarying. It can measure HTTP status/latency at the ingress boundary and enforce appropriate timeout/retry policies.

In return, L7 adds processing overhead, TLS/security configuration, and proxy availability requirements of its own.

### 6.4. Internal Load Balancing

Order calling Inventory may go through a Kubernetes Service IP/DNS, client-side balancer, sidecar proxy, or service mesh. These layers differ in endpoint selection, backend-list caching, connection reuse, timeouts, and retries.

~~~text
               ┌── Inventory Pod 1 / AZ-A
Order Pod ─────┼── Inventory Pod 2 / AZ-B
               └── Inventory Pod 3 / AZ-C
~~~

You must know at **which layer** requests are balanced. External traffic might split evenly across three zones while Order→Inventory still concentrates on one zone due to long-lived client connections.

## 7. Backend Selection Algorithms

### 7.1. Round-Robin

~~~text
Req 1 → Pod A
Req 2 → Pod B
Req 3 → Pod C
Req 4 → Pod A
~~~

Simple when backends are uniform and per-request work is similar. However, equal request counts do not equate to equal CPU or DB cost.

### 7.2. Weighted Routing

For example, Canary V2 receives 10% of traffic while V1 receives 90%, or an AZ with higher capacity receives higher weight. Clarify whether weights apply per **backend group** or per **endpoint**.

Never use weighted routing to force a weak AZ to take traffic beyond its capacity simply to "balance evenly."

### 7.3. Least Connections

Selects the backend with the fewest active connections. Suitable for certain long-lived connection workloads, though it misrepresents load when individual HTTP/2 connections carry varying numbers of RPCs.

### 7.4. Least Outstanding Requests

Selects the backend with the fewest currently executing requests. Useful when request durations vary unevenly, though the proxy needs accurate telemetry and configuration to prevent oscillation.

### 7.5. Latency-Aware / EWMA

Some LBs favor backends responding faster according to smoothed metrics. Evaluate the effects of outliers, cold caches, noisy neighbors, and feedback loops: a fast Pod sent too much traffic can quickly become slow.

### 7.6. Consistent Hashing or Session Affinity

Maps a stable key to a backend to increase cache hits/locality. Useful for certain workloads, yet it can create **hot keys** or imbalance. When a backend dies or endpoints change, keys must remap safely.

**Practical choice:** start with protocol-appropriate request/connection distribution and measure RPS, in-flight count, latency, CPU, and pending connections; introduce affinity/weights only with evidence of need.

## 8. HTTP/2, gRPC, and WebSockets Complicate Distribution

A gRPC client may hold a single long-lived TCP connection carrying thousands of RPCs. If an L4 LB picks a backend once per connection, all those RPCs can pile onto the same Pod.

~~~text
gRPC Client
    │ 1 HTTP/2 connection
    ▼
Inventory Pod A
    ├─ RPC 1
    ├─ RPC 2
    ├─ RPC 3
    └─ RPC 1000
~~~

You can balance per RPC at L7 or use appropriate gRPC client-side load balancing policies. Do not judge fairness by **TCP connection count** when the goal is balancing RPC volume or workload weight.

WebSockets and streaming also pose drain and reconnect challenges: connections dropped when a Pod dies do not automatically transfer state to another Pod. Applications require resume/reconnect protocols, durable checkpoints, or state stores when seamless user experience is expected.

## 9. Readiness, Liveness, and Startup Probes

The three health check types answer distinct questions:

| Check | Question | Typical Effect |
| --- | --- | --- |
| Startup | Has the container finished required initialization? | Gives slow-starting apps time before liveness runs |
| Readiness | Should this instance receive new requests? | Excludes non-Ready Pods from eligible endpoints |
| Liveness | Is the process stuck to the point of needing a restart? | Kubelet may restart the container |

**Dangerous mistake:** having liveness check all external dependencies. During a shared DB outage, all Pods may fail liveness and restart repeatedly, amplifying load right when the system needs to recover.

Readiness may depend on essential conditions, but you must separate **mandatory dependencies** from **secondary features with fallbacks**. An unavailable reference cache shouldn't necessarily mark the entire service NotReady if the app still fulfills its contract safely.

### 9.1. Spring Boot Actuator

With Spring Boot Actuator, common endpoints are:

~~~text
/actuator/health/liveness
/actuator/health/readiness
~~~

They must be enabled and verified against your exact version/configuration. If the management server runs on a separate port from the HTTP server, healthy probe endpoints do not guarantee the user-facing request path works. Health checks never replace request error ratios or user-facing SLOs.

### 9.2. Health Propagation Is Not Instantaneous

A Pod transitions to NotReady, then controllers update endpoints; kube-proxy, ingress, or service meshes continue syncing. During a brief window, clients or existing connections may still send requests to the Pod. Therefore, graceful shutdown and controlled timeouts/retries remain essential.

## 10. Graceful Shutdown and Connection Draining

During rolling updates or node drains, Pods serving active requests need time to finish:

~~~text
SIGTERM / termination begins
      ↓
Mark as not accepting new work
      ↓
Readiness and endpoint list update
      ↓
LB stops routing new requests
      ↓
Finish or hand off in-flight work
      ↓
Close connections/flush state, process exits
~~~

Steps may overlap depending on the controller, LB, application, and existing connections. Do not treat a fixed sleep duration as proof that connections have drained.

Configure:

- `terminationGracePeriodSeconds` matched to actual request/job durations.
- Properly configured HTTP server graceful shutdown.
- Consumer mechanisms to stop pulling new jobs and ack/nack/requeue per contract.
- Appropriate LB draining/connection timeouts.
- Durable job state and idempotency across Pods.
- Metrics for 5xx/connection resets and in-flight requests during rollouts.

**If requests have side effects:** a process dying after DB commit but before sending the response can trigger client retries; protect with idempotency rather than assuming the request never executed.

## 11. Sizing Replicas to Survive Losing One AZ

Suppose there are three AZs and peak demand is 1,500 requests/second. Load tests show **one Order Pod handles 300 RPS** right before headroom thins out. Operational policy targets running at 70% of that capacity after failover.

### 11.1. 3 Pods per AZ

~~~text
AZ-A: 3 pods
AZ-B: 3 pods
AZ-C: 3 pods
Total: 9 pods
Losing AZ-A leaves 6 pods
Safe throughput = 6 × 300 × 0.70 = 1,260 RPS
~~~

1,260 RPS is below the 1,500 RPS peak. This configuration is **under-provisioned** for an AZ failure unless load shedding or sufficiently fast scaling kicks in.

### 11.2. 4 Pods per AZ

~~~text
AZ-A: 4 pods
AZ-B: 4 pods
AZ-C: 4 pods
Total: 12 pods
Losing AZ-A leaves 8 pods
Safe throughput = 8 × 300 × 0.70 = 1,680 RPS
~~~

Under these application-tier assumptions, there is 180 RPS of headroom after losing an AZ. However, if the DB only sustains 1,100 transactions/second, adding Pods alone cannot guarantee 1,500 checkout RPS.

### 11.3. Preliminary Formula

With N replicas distributed fairly evenly across three AZs:

~~~text
remaining_replicas ≈ N - ceil(N/3)
safe_capacity ≈ remaining_replicas × capacity_per_replica × target_utilization
~~~

If replicas are distributed **unevenly**, subtract the capacity of the largest AZ rather than assuming `ceil(N/3)`.

For instance, with 10 Pods split A=6, B=2, C=2, losing A leaves only 4 Pods—you cannot assume `10 - ceil(10/3) = 6` remaining capacity.

### 11.4. Specify the Failure Unit Explicitly

"N+1" can mean many things. State the exact target:

- Survive losing **one Pod**.
- Survive losing **one Node**.
- Survive losing **one AZ**.
- Survive **database leader** failure.
- Survive losing **one Region**.

Redundancy for one Pod is not equivalent to redundancy for an AZ holding many Pods and potentially critical dependencies.

## 12. Kubernetes: Spreading Replicas Across Multiple AZs

Example Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  replicas: 12
  selector:
    matchLabels:
      app: order-service
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: order-service
    spec:
      terminationGracePeriodSeconds: 40
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: order-service
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: order-service
      containers:
        - name: order-service
          image: registry.example.org/order-service:1.4.2
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "300m"
              memory: "512Mi"
            limits:
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
~~~

Key points to note:

1. `replicas: 12` is the desired count; Pods may be Pending, NotReady, or Terminating.
2. `topologySpreadConstraints` by AZ bounds skew when the scheduler has eligible choices.
3. `maxSkew: 1` follows scheduler logic; worker nodes must have the `topology.kubernetes.io/zone` label.
4. `DoNotSchedule` enforces a hard constraint, which may leave new Pods Pending when an AZ is unavailable.
5. `ScheduleAnyway` by hostname prefers spreading across nodes without blocking scheduling during tight capacity.
6. CPU/memory requests and limits must match actual profiling; overly low memory limits risk OOM.
7. Health paths depend on actual Actuator/app config and do not exist by default on every app.
8. Do not infer from YAML alone that 4 Ready Pods are guaranteed in each AZ; outcomes still depend on node capacity, taints, quotas, other affinities, and infrastructure faults.

### 12.1. Side Effects of Hard Topology Constraints

When AZ-A dies, the scheduler may refuse to place replacement Pods in AZ-B/C due to strict balance rules. The system runs on 8 Ready Pods while 4 replacement Pods sit Pending. This is not necessarily a Kubernetes bug; it is the direct consequence of the policy you chose.

Decide in advance:

- Allow temporary imbalance during an incident?
- Enforce hard spread and provision enough buffer capacity to serve with remaining replicas?
- Provide a controlled operational procedure to relax constraints?
- When the AZ returns, can Pods rebalance without disrupting the service?

Overly strict spread rules can impede automated recovery during an AZ outage.

### 12.2. Kubernetes Service

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: order-service
spec:
  type: ClusterIP
  selector:
    app: order-service
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

A Service provides an internal endpoint for clients calling Order; the endpoint list reflects labels and readiness. It does not inherently guarantee global routing, TLS policies, or business transaction success.

### 12.3. PodDisruptionBudget

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-service-pdb
spec:
  minAvailable: 8
  selector:
    matchLabels:
      app: order-service
~~~

PDB regulates **voluntary disruptions** via the eviction API in supported scenarios such as maintenance/node drains. It cannot stop AZ failures, node crashes, forced kills, or application bugs. An overly strict PDB can also block cluster maintenance.

### 12.4. Rolling Update

`maxSurge: 2` allows spawning extra new Pods during rollout; `maxUnavailable: 1` caps unavailable Pods per Deployment semantics. Node headroom must exist for surge Pods, and readiness must genuinely reflect app readiness before old Pods are replaced.

## 13. Autoscaling and Headroom

Horizontal Pod Autoscaler (HPA) adjusts replica counts based on CPU or custom metrics. Example:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-service-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-service
  minReplicas: 12
  maxReplicas: 36
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
~~~

This is an illustrative configuration. CPU-based HPA compares usage against resource requests, so misconfigured requests produce flawed scaling decisions. A service waiting on a database can show low CPU while throughput is saturated; CPU HPA will not resolve that bottleneck.

### 13.1. Scaling Pods Differs from Scaling Nodes

When HPA bumps desired replicas from 12 to 24:

- Worker nodes need sufficient CPU/memory.
- Pod IP addresses and quotas must be available.
- Registry/image pull and boot times take effect.
- Topology constraints must be satisfiable.
- New Pods must become Ready before receiving traffic.

If node pools lack capacity, Pods stay Pending and real capacity never increases. Cluster Autoscaler or node provisioners can add nodes, but that takes time; do not rely on it as the sole safeguard for peak traffic right after an AZ goes down.

### 13.2. Queue-Based Autoscaling

Asynchronous workers can scale on queue depth/lag/oldest message age via custom metrics or KEDA. However, if a downstream DB allows only 100 connections, scaling workers from 10 to 1,000 can worsen matters.

Pair scaling with concurrency limits, dependency capacity, DLQs, and job deadlines.

### 13.3. Provisioned Headroom vs. Elastic Recovery

Two approaches exist:

- **Provisioned headroom:** enough replicas and infrastructure already running to absorb failures immediately.
- **Elastic recovery:** relying on autoscalers and node provisioning after a failure occurs.

Designs must state acceptable wait times. For payment APIs with strict latency targets, provisioned headroom is usually essential. For batch jobs without immediate completion requirements, waiting to scale may be acceptable.

## 14. Data and Dependencies Can Be Shared Points of Failure

A three-AZ Order deployment still relies on:

~~~text
Order replicas in AZ-A/B/C
        │
        ├─ Order Database
        ├─ Inventory Service / Inventory DB
        ├─ Payment Provider
        ├─ Cache / Session Store
        ├─ Message Broker
        ├─ Identity Provider / JWKS
        └─ DNS / Secrets / Config
~~~

### 14.1. Primary Database

Many databases use a single primary writer and a standby in another AZ. When the AZ hosting the writer dies, the system must detect the fault, elect/promote a writer, update connection paths, and handle in-flight transactions.

Determine:

- Expected RTO during writer failover.
- Synchronous vs. asynchronous replication.
- RPO and potential loss of recent writes.
- How split-brain or dual-writer scenarios are prevented.
- Whether connection pools reconnect/re-resolve endpoints properly.
- Whether retried writes are idempotent.
- Replication lag on read replicas.

**A multi-AZ database does not imply zero downtime or RPO=0** across all configurations.

### 14.2. Message Broker

Brokers like Kafka/RabbitMQ require proper distribution of replicas/partitions/quorum. If all replicas of a partition sit in the same AZ, losing that AZ can impact partition data or availability even in a multi-node cluster.

Verify producer acks, consumer offsets, retries, leader election, rebalances, lag, duplicate delivery, and DLQs. A consumer crashing after processing but before acking can trigger event redelivery, so downstream handlers need idempotency.

### 14.3. Cache and Sessions

When an AZ is lost, cache nodes in that AZ can disappear. Requests shifting to B/C increase cache misses and drive heavier query load to the DB.

Implement rate limits, cache warming, cache stampede protection, TTL/invalidation strategies, and state designs independent of any single Pod.

### 14.4. Secrets, IAM, Certificates, and Config

All Pods often share a signing key, JWKS endpoint, cloud IAM policy, or config release. An expired credential or bad configuration can break every zone simultaneously. That is a **correlated failure**, not an independent AZ fault.

Key rotation, workload identity, config rollouts, and security verification must account for all replicas and zones.

## 15. Zone-Local Routing and Cross-Zone Load Balancing

Some infrastructures prefer calling internal services within the same AZ to reduce latency and inter-AZ data transfer costs.

~~~text
Order AZ-A → Inventory AZ-A (preferred)
    │
    └── Inventory AZ-A unhealthy → Inventory AZ-B/C (fallback)
~~~

**Benefits of locality:** fewer network hops, potential data transfer savings, and lower p95 under normal conditions.

**Risks:** if local endpoints are enforced without fallback, losing Inventory AZ-A breaks Order AZ-A even though Inventory B/C are healthy.

Cross-zone LB lets you tap capacity in other AZs, but you must evaluate costs, latency, provider policies, and downstream impacts. Never assume this feature is enabled or free by default.

### 15.1. Measuring Actual Distribution

Track RPS, outstanding requests, latency, and utilization by **Pod and zone**. If three AZs each run four Pods yet AZ-A takes 80% of RPS, look for session affinity, long-lived clients, routing policies, or differing backend eligibility.

### 15.2. Returning a Zone After an Outage

When a recovered AZ comes back, its Pods may start simultaneously with cold caches and immediately open DB connections. Avoid slamming 100% of its share of traffic back immediately. Ramp traffic gradually based on readiness, observed latency, error ratios, and DB/broker capacity.

## 16. Retry Storms and Cascading Failures When an AZ Fails

Suppose 1,000 RPS is split evenly across three AZs. One AZ fails, shifting requests to the remaining two AZs. Simultaneously, upstream clients retry timed-out requests twice. Downstream traffic can **surge sharply** right when capacity is reduced.

Protective mechanisms:

1. **Timeouts:** bound connect and response waits to user deadlines.
2. **Bounded retries:** only for transient errors and safe/idempotent operations.
3. **Exponential backoff with jitter:** prevent all clients from retrying in lockstep.
4. **Retry budgets:** cap retry volume relative to original requests.
5. **Circuit Breakers:** fail fast on degraded dependencies and probe recovery sparingly.
6. **Bulkheads:** isolate concurrency/pools per dependency.
7. **Rate limiting and load shedding:** reject excess load cleanly instead of letting the whole system time out.
8. **Backpressure:** signal upstreams to slow down or wait when protocols permit.
9. **Idempotency keys:** prevent duplicate transactions when clients fail over from Pod A to Pod B.

**Never retry indefinitely** on 429/503 responses or non-idempotent side-effecting commands. An HTTP timeout does not prove the server never executed the transaction.

### 16.1. Per-Instance Circuit Breakers

Each Pod typically maintains its own breaker state. When a failed dependency recovers, many Pods may transition from OPEN to HALF_OPEN together, sending more probe traffic than expected. Limit concurrency across layers or coordinate recovery to prevent thundering herds.

## 17. Rolling Deployment, Canary, and Blue-Green Across Multiple AZs

### 17.1. Rolling Update

Workflow:

~~~text
V1 running across three AZs
    ↓
Create batch of V2 Pods
    ↓
V2 passes startup/readiness
    ↓
Add V2 to endpoint set
    ↓
Drain and replace V1 Pods
    ↓
Repeat until V2 reaches desired replicas
~~~

During deployment, preserve adequate capacity and monitor:

- Available replicas, NotReady/Pending Pods.
- 5xx errors, p95/p99 latency.
- Retries/connection resets during drain.
- Whether V1 and V2 are API/event/database-schema compatible.
- Whether the DB/broker handles temporary connection increases during `maxSurge`.

### 17.2. Canary

Route a small fraction of traffic to V2 to compare error/latency metrics against V1, then progressively expand or roll back per defined criteria. Running a canary in only one AZ can miss config/endpoint errors in other AZs; account for representativeness and sample size.

### 17.3. Blue-Green

Run two backend pools and switch traffic per plan. This allows relatively fast routing rollbacks, though application rollback **does not automatically revert data** if V2 introduced incompatible migrations or side effects.

### 17.4. Concurrent Version Compatibility

During rolling/canary deployments, requests may traverse mixed paths:

~~~text
Gateway V2 → Order V1 → Inventory V2
Gateway V1 → Order V2 → Inventory V1
~~~

Therefore, API contracts, event schemas, tokens, and database migrations must support mixed-version windows. Testing only the happy path on the new version in isolation is insufficient.

## 18. What Should a Multi-AZ Dashboard Monitor?

Recommended metric groups:

| Group | Metric | Purpose |
| --- | --- | --- |
| Traffic | RPS by AZ/Pod/route | See how much load backends receive |
| Errors | 5xx, timeouts, rejections, business failures | Measure client impact |
| Latency | p50/p95/p99 at edge and service | Catch tail spikes during failover |
| Saturation | CPU throttling, active threads, DB pool pending | Check remaining headroom |
| Placement | Desired/Ready/Available, Pods per AZ/node | Detect skewed distribution |
| Routing | Healthy endpoints, connection counts, cross-zone traffic | Verify LB shifts traffic properly |
| Scaling | HPA desired/current, Pending reasons, node provisioning | Identify blocked recovery |
| Data | DB writer availability, replication lag | Track data health and failover |
| Events | Broker quorum, consumer lag, DLQ | Monitor async processing |
| Resilience | Retry attempts, circuit state, fallback counts | Track request amplification and degradation |

### 18.1. Illustrative PromQL Queries

Assuming Micrometer/Prometheus exports `http_server_requests_seconds_count` and the pipeline adds an `availability_zone` label:

~~~promql
sum by (availability_zone) (
  rate(http_server_requests_seconds_count{
    job="order-service"
  }[5m])
)
~~~

HTTP 5xx ratio by zone:

~~~promql
sum by (availability_zone) (
  rate(http_server_requests_seconds_count{
    job="order-service",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (availability_zone) (
    rate(http_server_requests_seconds_count{
      job="order-service"
    }[5m])
  ),
  1e-9
)
~~~

Query by Pod:

~~~promql
sum by (pod) (
  rate(http_server_requests_seconds_count{
    job="order-service"
  }[5m])
)
~~~

Actual metric/label names depend on your stack. If `availability_zone` is absent, enrich it from Pod→Node→Zone metadata rather than guessing. Never put user IDs, request IDs, sessions, or URLs containing personal data into metric labels.

### 18.2. Look at User-Facing SLIs

Four Ready Pods across two zones do not prove checkouts are succeeding. Define SLIs such as:

> Proportion of valid checkout requests confirmed with correct business state within 2 seconds, measured at the edge or business boundary.

Track error-budget burn, not just process uptime. A green readiness endpoint while Payment is unavailable can still accompany widespread checkout failures.

### 18.3. Alerts

- An AZ has zero Ready Pods or zero successful requests.
- Available capacity drops below the threshold needed to survive an AZ failure.
- Pods stuck Pending due to topology/resource/quota constraints, preventing autoscaling.
- 5xx rates and p99 spike after a deployment or zone failure.
- DB writer failover takes too long or replication lag exceeds policy.
- Unusual spikes in retry attempts/fallbacks.
- Queue age/DLQ rises even though HTTP still returns 202.
- Cross-zone latency/cost exceeds targets.
- One zone receives the vast majority of traffic despite equal capacity.

Good alerts specify an owner, severity/impact, trigger condition, and a runbook link.

## 19. RTO, RPO, and Multi-AZ vs. Multi-Region

- **RTO:** target time to restore functionality.
- **RPO:** acceptable data loss window measured in time.

If the DB writer in AZ-A fails, a 10-second failover impacts RTO. If an asynchronous standby has not received the latest transactions, RPO is impacted. Surviving application Pods cannot solve either issue on their own.

**Multi-AZ** mitigates single-AZ failures. **Multi-region** additionally requires global routing, cross-region replication, conflict resolution, data residency, IAM, certificates, and failback. Never advertise three AZs in one Region as immune to Region-level outages.

Even when AZs are largely independent for hardware/infrastructure faults, **configuration bugs** or database corruption can propagate everywhere simultaneously. Never mechanically multiply AZ availability percentages to claim overall uptime.

## 20. Runbook: A Pod Fails

When an Order Pod loses readiness or crashes:

1. Check Pod/Node status and reasons such as `OOMKilled`, `CrashLoopBackOff`, or probe failures.
2. Inspect Ready backend counts and user-facing metrics.
3. Verify the LB stops routing new requests to the failed Pod after propagation.
4. Check whether a replacement Pod is scheduled and becomes Ready.
5. Check whether in-flight requests/jobs with side effects were lost, retried, or duplicated.
6. Inspect CPU/memory/GC, exceptions, and recent deployments to find root cause.
7. After remediation, monitor error ratio/p95 and stability over time—not just Pod Running count.

Never rely solely on adding replicas when all Pods are crashing from the same bug or an expired secret.

## 21. Runbook: An AZ Becomes Unavailable

### 21.1. Confirm the Incident

Typical signals:

- Multiple nodes in the same AZ transition to NotReady.
- Endpoint count or Ready Pods in that zone drop.
- Request/connection resets and timeouts climb.
- The two remaining zones absorb heavier traffic.
- HPA/cluster autoscaler raises desired counts while Pods stay Pending.
- Database/broker triggers primary/leader failover or experiences lag.

### 21.2. Action Steps

**Step 1 — Measure user impact:** request success ratio, p95/p99, failed request count, queue age, and start time.

**Step 2 — Check ingress/LB:** are healthy backends present in other zones? Verify target health, route weights, stale connections, and drain behavior.

**Step 3 — Check capacity:** Ready Pods × SLO-compliant capacity; CPU/threads/DB pool/queues. Is load shedding needed to protect remaining capacity?

**Step 4 — Check stateful services:** DB writer, replication, broker quorum, cache/session, secrets/identity. Never force writes if split-brain risk exists.

**Step 5 — Contain amplification:** watch retry counts, in-flight load, open circuits, 429/503s. Tune retries/rate limits/concurrency per pre-established runbook.

**Step 6 — Restore capacity:** scale up in healthy zones if quotas/nodes/constraints permit; do not merely bump desired replicas blindly.

**Step 7 — Verify functionality:** end-to-end checkout, idempotency, job backlog, DB lag, and error budget.

**Step 8 — When the AZ recovers:** ramp traffic gradually, allow caches to warm, and avoid simultaneous DB reconnect storms or uncontrolled broker rebalances.

**Step 9 — Document the incident:** timeline, actual RTO/RPO, capacity lost, and which procedures worked or failed.

### 21.3. Do Not Blindly Relax Constraints

If `DoNotSchedule` blocks new Pods because an AZ is gone, know whether incident policy permits relaxing it. Loosening constraints can pack all Pods onto one node or exhaust IPs/CPU. It is an operational decision grounded in capacity, not a routine config tweak.

## 22. Testing Fault Tolerance and Load Distribution

An HA design needs evidence from controlled tests, not just a three-AZ diagram.

| Test Case | Stimulus | What Must Be Proven |
| --- | --- | --- |
| Pod crash | Kill a Pod under traffic | Endpoint removed, other Pods serve |
| Node drain | Drain node via eviction | PDB and graceful shutdown preserve availability |
| Readiness failure | Force one Pod NotReady | New requests stop hitting failed backend after propagation |
| Rolling update | Deploy V2 under load | Capacity never drops excessively, mixed versions compatible |
| Traffic burst | Ramp RPS to peak | p95/5xx and saturation stay within targets |
| AZ failure | Isolate AZ-A in test environment | AZ-B/C hold sufficient capacity and routing |
| DB failover | Make primary writer unavailable | RTO/RPO met and app reconnects cleanly |
| Broker failure | Fail a node/leader | Quorum/consumers behave per contract |
| Long-lived stream | Stop Pod holding gRPC/WebSocket | Clients reconnect/resume properly |
| Cross-zone loss | Block intra-AZ or inter-AZ internal traffic | Fallback routing prevents failure spread |
| Retry amplification | Downstream returns 503/timeouts | Retries stay bounded and within capacity |
| Zone recovery | Bring AZ-A back online | Traffic ramps smoothly without thundering herd |

### 22.1. Load Test Scenario

Example with 1,500 RPS peak and 12 Pods across three AZs:

1. Sustain 1,500 RPS long enough to stabilize; record RPS, 5xx, p95/p99, CPU/pools.
2. Isolate AZ-A using safe test tooling.
3. Measure time until AZ-A endpoints leave the LB and requests lost during that window.
4. Observe whether the remaining 8 Pods handle 1,500 RPS within SLO.
5. Inspect DB/broker/cache under shifted load.
6. Restore AZ-A and watch cache warm-up, connection counts, and traffic redistribution.
7. Compare against error budget and RTO/RPO targets; document discrepancies.

Never claim "AZ-failure resilience" based solely on a few successful test requests or one green health check.

### 22.2. Avoid Impacting Other Environments

Fault injection should run only in authorized environments with bounded blast radius, kill switches, and active monitoring. Never terminate nodes or isolate networks outside test scope. In CI, mock backend groups representing AZs; real infrastructure tests require dedicated operational governance.

## 23. Reasoning Exercises

### Exercise A — Under-Provisioned Capacity

9 Pods split evenly across three AZs. Each Pod safely handles 200 RPS. Peak demand is 1,000 RPS.

**Question:** How much capacity remains if one AZ fails?  
**Answer:** 6 Pods × 200 = **1,200 RPS**. Under these assumptions the application tier suffices, though DB/ingress and failover latency still need verification.

### Exercise B — Skewed Distribution

10 Pods split A=6, B=2, C=2; each Pod safely serves 200 RPS. Peak is 1,000 RPS.

**Question:** How much remains if AZ-A fails?  
**Answer:** 4 Pods × 200 = **800 RPS**; short by 200 RPS. Thus, a total count of 10 Pods is meaningless without knowing placement.

### Exercise C — HPA Scales Up Without Ready Pods

HPA requests 20 replicas; only 12 Pods are Ready, and the rest stay Pending due to unsatisfied topology constraints.

**Question:** Does raising `maxReplicas` to 40 fix it?  
**Answer:** No. Check node capacity, zone availability, spread constraints, taints, quotas, and node autoscaling.

### Exercise D — L4 and gRPC

An L4 LB holds 10 connections per backend, yet one backend handles 75% of all RPCs.

**Question:** Why?  
**Answer:** RPCs multiplex over HTTP/2 connections. Equal connection counts do not equal equal request counts; inspect L7/gRPC balancing and measure in-flight RPCs.

### Exercise E — Sticky Sessions

Shopping carts live in Pod A's memory. When AZ-A dies, users route to Pod B and lose their carts.

**Question:** Where should the fix go?  
**Answer:** Critical state must be stored/reconstructed in a shared store with appropriate durability, or designed statelessly; session affinity is not failover.

### Exercise F — Duplicate Transaction on Retry

Client sends `POST /orders`; Pod A commits to DB but loses the connection before responding. Client retries via Pod B.

**Question:** What must be tested?  
**Answer:** Shared idempotency keys, unique/transaction constraints, and consistent responses on retry; test concurrent requests and indeterminate states.

### Exercise G — Multi-AZ App, Failing Database

Order has Pods in three AZs; DB primary is in AZ-A only and takes 40 seconds to fail over.

**Question:** What does this incident reveal?  
**Answer:** App replicas may stay healthy, yet the data plane cannot accept writes. Define RTO/RPO, test DB failover and connection recovery; adding Pods does not fix the database writer.

### Exercise H — Returning AZ Causes a Second Outage

Pods in AZ-A all become Ready; the system routes 40% of traffic back there. Cold caches saturate the DB connection pool.

**Question:** What should change?  
**Answer:** Warm-up-aware readiness, gradual traffic ramp-up, cache stampede protection, concurrency limits, and DB/latency monitoring during recovery.

## 24. Pre-Production Checklist

### Placement and Capacity

- [ ] Defined target failure domain: Pod, node, AZ, or region.
- [ ] Worker nodes/replicas are genuinely distributed across chosen AZs.
- [ ] Most Pods do not accidentally land on the same node or single AZ.
- [ ] Calculated remaining capacity after losing the AZ with the highest Pod/capacity count.
- [ ] Headroom and load shedding exist if scaling cannot keep pace.
- [ ] IP/CPU/memory/node and registry quotas suffice for rollouts/failovers.
- [ ] LBs implement protocol-appropriate health checks, routing, and draining.
- [ ] Verified cross-zone routing/fallback and associated cost/latency.

### Application

- [ ] Every replica handles requests without depending on another replica's in-memory state.
- [ ] Idempotency/transactions prevent duplicate side effects on Pod failover.
- [ ] Readiness, liveness, and startup probes serve distinct purposes and are properly tuned.
- [ ] Graceful shutdown finishes or requeues in-flight work cleanly.
- [ ] Rolling/canary deployments use SLI-driven rollbacks.
- [ ] HTTP/2/gRPC/WebSockets use appropriate load balancing and reconnect logic.
- [ ] Retries/timeouts/Circuit Breakers/Bulkheads prevent cascading load amplification.

### Dependencies

- [ ] Database topology, writer failover, and RTO/RPO are tested.
- [ ] Broker has replication/quorum, consumer retries, and idempotency.
- [ ] Cache/sessions have recovery plans for zone loss and cold starts.
- [ ] IAM/secrets/DNS/config do not introduce unrecognized single points of failure.
- [ ] Downstream quotas/capacity handle shifted failover traffic.

### Observability and Proof

- [ ] Dashboards track Traffic/Errors/Latency/Saturation per Pod and zone.
- [ ] Metrics cover Ready/Available, pending reasons, endpoint counts, and autoscaling.
- [ ] Monitoring tracks DB writer status, lag, queue age, retry amplification, and connection draining.
- [ ] SLIs measure real business requests, not merely health endpoints.
- [ ] Tested Pod loss, node drain, AZ loss, and DB/broker failover.
- [ ] Verified no out-of-contract data loss or duplication under retries.
- [ ] Incident and AZ-recovery runbooks exist with clear owners and exit criteria.

## 25. Conclusion

Running **multiple instances** helps a service scale and avoid relying on a single process. Spreading across **multiple Availability Zones** lowers the risk of simultaneous node/zone loss, while **load balancing** directs requests to available backends. These pieces must work together: **proper placement, accurate readiness/draining, durably managed state, failover-capable dependencies, and enough capacity after losing the largest fault domain**.

A system is only truly resilient to AZ loss after it has been tested under representative load, measuring routing cutover times, business request success rates, tail latency, resource saturation, and write consistency. Running Pod counts or a three-AZ diagram are only initial design conditions; **operational outcomes and test evidence** confirm real availability.
