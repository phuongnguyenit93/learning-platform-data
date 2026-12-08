# Distinguishing Vertical and Horizontal Scaling in Microservices

In a Microservices architecture, a service running steadily at 100 requests/second may start experiencing increased latency when traffic rises to 500 requests/second. At that point, the first question is usually: **should we allocate more CPU/RAM to each instance, or create more instances to distribute the load?** These two approaches correspond to **vertical scaling** and **horizontal scaling**.

Both can increase system capacity, but their effects on software, infrastructure, availability, cost, and data differ significantly. A stateless HTTP service can easily be replicated; a single-writer database or a worker holding local locks cannot simply increase replica counts while ignoring consistency.

This lesson belongs to the **Scalability** group in Microservices architecture. The content focuses on how to distinguish, measure, and choose a scaling strategy, along with common deployment scenarios using Java/Spring Boot applications and Kubernetes.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain scaling up/down and scaling out/in with concrete examples.
- Compare resource limits, availability, throughput, latency, cost, and complexity of both approaches.
- Recognize why replicating instances does not automatically make a system process requests faster.
- Analyze bottlenecks across CPU, memory, connection pools, databases, queues, and third-party limits.
- Understand the conditions for a Microservice to support horizontal scaling: statelessness, routing, sessions, idempotency, and state ownership.
- Approximate the required replica count from measured throughput and capacity headroom.
- Understand the roles of Kubernetes HPA, Cluster Autoscaler/node autoscaling, VPA, and demand-based metrics.
- Plan load tests, verify scaling capability, and handle scale-in safely.

## 2. Core Concepts

### 2.1. Vertical Scaling

**Vertical scaling** is increasing or decreasing resources allocated to **a single processing unit**: upgrading CPU, RAM, I/O limits, disk capacity/performance, or provisioning a more powerful VM configuration.

~~~text
BEFORE (scale up)
+-----------------------+
| Order Service: Pod A  |
| 1 vCPU, 2 GiB RAM     |
+-----------------------+

AFTER
+-----------------------+
| Order Service: Pod A  |
| 4 vCPU, 8 GiB RAM     |
+-----------------------+
~~~

Common terms:

- **Scale up:** increase resources for an instance.
- **Scale down:** decrease resources for an instance.

In virtual machine environments, scaling up may require changing the instance type and restarting. With Kubernetes, changing resource requests/limits typically results in replacing the Pod with a Pod using the new configuration; in-place resizing depends on the Kubernetes version, cluster configuration, and runtime support. Do not assume all CPU/RAM changes happen without disruption.

**Example:** PostgreSQL lacks RAM to keep its working set in cache. Increasing the database server's RAM can reduce disk reads and improve query latency when the actual cause is memory pressure.

### 2.2. Horizontal Scaling

**Horizontal scaling** is increasing or decreasing **the number of processing units** serving the same workload: adding Pods/VMs/service instances, workers, consumers, or independent processing partitions.

~~~text
BEFORE (scale out)
             +---------------------+
Request ---> | Order Service: A    |
             | 1 vCPU, 2 GiB RAM   |
             +---------------------+

AFTER
             +-----------------------+
Request ---> | Load Balancer         |
             +-----------+-----------+
                         |
             +-----------+------------+
             |           |            |
             v           v            v
        +--------+  +--------+   +--------+
        | Pod A  |  | Pod B  |   | Pod C  |
        | 1 CPU  |  | 1 CPU  |   | 1 CPU  |
        +--------+  +--------+   +--------+
~~~

Common terms:

- **Scale out:** add instances.
- **Scale in:** remove instances.

A service with 3 Pods does not automatically achieve 3 times the throughput of 1 Pod. Actual capacity also depends on load balancing, databases, caches, networking, contention, cold starts, and dependency limits.

### 2.3. Scaling Differs from Optimization

Scaling adds resources or processing units. **Optimization** improves the efficiency of using existing resources: fixing queries, reducing network calls, adding caching in the right place, batching I/O, removing unnecessary locks, optimizing algorithms, or reducing payload size. A service missing an index where every request scans millions of rows may remain slow even if many Pods are added.

In practice, both are usually combined: measure the bottleneck → optimize obvious waste → determine each instance's load threshold → design a safe scaling approach.

## 3. Quick Comparison of the Two Approaches

| Criterion | Vertical scaling | Horizontal scaling |
|---|---|---|
| Primary action | Increase CPU/RAM/I/O for an instance | Increase number of instances/partitions |
| Unit changed | Size of one machine/Pod | Number of machines/Pods/workers |
| Application complexity | Often lower if workload is unchanged | Must handle routing, state, concurrency |
| Limits | Host/VM configuration ceiling, software, and cost | Dependency, data, and coordination ceilings |
| Availability | A single large instance can still be a single point of failure | Multiple instances can improve fault tolerance if placed independently |
| Deployment impact | May require restart/migration | Can add replicas without disruption if readiness and shutdown are proper |
| Scaling under fluctuating load | Usually slower, depending on infrastructure | Well-suited to metric-based autoscaling |
| Cost characteristics | Larger machines can be more expensive in tiers | Incurs instance, load balancer, and network costs |
| Stateful data | Can be simpler in the short term | Must design consistency, partitioning, replication |
| Typical fit | Single-node databases, memory-bound workloads | Stateless APIs, independent workers, partition-based consumers |

Do not apply a single row of the table as an absolute rule. For example, increasing the CPU limit does not help if the application can only use one core due to a lock or sequential algorithm. Conversely, replicating read-replica databases can be useful even though a database is a stateful component, provided the read/write architecture is designed appropriately.

## 4. Distinguishing Scale Up from Scale Out Through Examples

### 4.1. Independent Request-Processing API

Order API is a Java/Spring Boot service that reads data from a database and returns JSON. Suppose CPU usage for JSON/logic processing is high, requests are independent, and instances do not keep local sessions.

- Vertical: change from 1 vCPU/2 GiB to 4 vCPU/8 GiB per Pod.
- Horizontal: keep 1 vCPU/2 GiB but increase from 2 Pods to 8 Pods.
- Hybrid: slightly increase each Pod's resources to avoid GC/CPU throttling, then scale Pod count based on load.

Metrics to measure: throughput meeting SLO, p95/p99 latency, CPU, memory, connection count, and load balancing effectiveness.

### 4.2. Write Database

A PostgreSQL primary handling writes has shared state. Adding identical PostgreSQL Pods does not make those instances automatically become a unified write database.

- Vertical: increase CPU, RAM, and IOPS for the primary if pressure is on machine resources.
- Horizontal for reads: add read replicas and route read-only queries appropriately, noting replication lag.
- Horizontal for writes: partition/shard or use a distributed database architecture, handling key distribution, transactions, and consistency.
- Optimization: add indexes, fix queries, batch writes, partition tables, improve connection pooling.

The database is often the bottleneck determining the scaling effectiveness of the API tier. If every new Pod increases the number of connections to the primary, the bottleneck can worsen.

### 4.3. Message-Processing Worker

A consumer processing simulated emails or thumbnail-generation tasks from a queue:

- Vertical: add CPU/RAM to the worker if tasks are heavy or run concurrently within one process.
- Horizontal: add workers if each message is independent and the queue supports distribution.
- With Kafka, the number of consumers that can effectively process in parallel within one consumer group is bounded by **the number of partitions assigned** to the group. Having 20 consumers with only 6 partitions does not mean 20 consumers are assigned partitions to process on that topic simultaneously.
- For tasks with side effects, adding workers requires idempotency, retries, dead-letter handling, and concurrency limits.

### 4.4. Service with Local Session

A WebSocket system or an application storing shopping carts in the current process's RAM may work with 1 instance, but is unsafe when adding multiple replicas.

To scale out, you must examine connection routing, session affinity, shared session stores, events when an instance is removed, and reconnection capability. **Sticky sessions** mitigate some symptoms, but still require state transfer and recovery solutions when a Pod dies.

## 5. Why Cannot Vertical Scaling Grow Infinitely?

### 5.1. Physical and Machine-Type Limits

Machines/VMs have maximum available configurations, with bounded RAM, bandwidth, and IOPS. In the cloud, higher tiers often increase cost in steps and sometimes require downtime or migration.

### 5.2. Software Limits

A program serialized by a central lock cannot utilize 64 cores. A connection pool allowing only 10 active connections can leave CPU idle while requests wait. A service depending on a third-party API capped at 100 requests/second cannot exceed that limit with CPU alone.

**Amdahl's Law** describes the speedup limit when only part of the work can be parallelized. If the serial fraction is s, the maximum speedup with N ideal parallel units is approximated by:

~~~text
Speedup(N) = 1 / [s + (1-s)/N]
~~~

For example, if 20% of the time cannot be parallelized, as N becomes very large, the maximum speedup under this model approaches 5x. This is an intuitive model, not a replacement for benchmarks; for independent requests, load distribution and the source of serial portions differ from adding cores within a single request.

### 5.3. Single Point of Failure Risk

If running only a single large instance, it can still go down due to process, OS, host, or infrastructure zone failures. Vertical scaling alone does not guarantee high availability. Multiple large instances, multi-AZ deployments, and failover mechanisms can be used if the system needs fault tolerance.

## 6. Why Does Horizontal Scaling Also Have a Ceiling?

Replicating a service only helps when most of the work can be **distributed independently** and shared systems still have sufficient capacity.

Common bottlenecks:

1. **Database primary:** all API Pods write to a single primary with limited write capacity.
2. **Total connection pool:** 30 connections per Pod × 20 Pods = 600 connections; the database may overload even while each Pod is still idle.
3. **Cache hot key:** many Pods read/write the same key, overloading a cache node or lock.
4. **Downstream rate limit:** a payment provider limits requests; adding Pods only produces more 429s.
5. **Partition count:** Kafka workers cannot scale a consumer group effectively beyond the number of partitions.
6. **Distributed lock:** every request must hold a distributed lock, keeping effective parallelism low.
7. **Network and load balancer:** bandwidth, connection tracking, NAT, and service mesh sidecars are additional limits.
8. **Queue/backlog not caused by worker shortage:** poison message errors or a broken dependency are not solved by scaling out.
9. **Node resources:** HPA requests more Pods, but the cluster lacks CPU/RAM to schedule them.
10. **Stateful data:** fan-out requests may read different states across replicas.

Therefore, the statement "adding replicas scales capacity linearly" is only approximately true while a measurable set of conditions remains satisfied.

## 7. How Do Scale Up and Scale Out Affect Latency?

### 7.1. Throughput and Latency

- **Throughput:** work completed per second, e.g., requests/second or messages/second.
- **Latency:** time from receiving to returning a result, typically focusing on p95/p99.
- **Concurrency:** number of requests currently being processed or waiting simultaneously.
- **Utilization:** proportion of a resource in use according to a specific measurement sample.

At low load, a Pod might respond in 20 ms. As load approaches capacity, requests begin queuing and p95 rises sharply; CPU does not need to hit exactly 100% for queueing to occur.

Vertical scaling can shorten the compute portion of CPU-bound requests or increase concurrent request processing via more cores. Horizontal scaling can distribute requests across more Pods and reduce per-Pod queuing. If latency is mainly spent waiting on a saturated database or downstream service, neither may help.

### 7.2. Little's Law

In a stable system, the average relationship is:

~~~text
L = λ × W

L : average number of requests/work items in the system
λ : average completion rate (items/second)
W : average time an item spends in the system (seconds)
~~~

If the system completes 200 requests/second and each request takes an average of 0.1 seconds end-to-end, the average number of concurrent requests in the system is approximately 20.

This **does not directly tell you that you need 20 threads or 20 Pods**. You need to know how much CPU a request uses, how much time is spent waiting, concurrency limits, load distribution, and dependencies. Little's Law helps validate the correlation between throughput, latency, and in-flight work.

### 7.3. Observing the Saturation Point

Benchmarks should produce a throughput–latency curve as load increases, rather than only looking at "maximum RPS". Keep an SLO, such as p95 latency below 200 ms and error rate below 0.5%. The capacity used for sizing is **sustainable throughput while still meeting SLO**, not peak RPS when timeouts are rampant.

## 8. Approximating Required Replica Count

Suppose a load test proves one Order Service Pod handles **80 requests/second** steadily while meeting SLO. Peak forecast is 240 requests/second; we want to operate at at most 75% of measured capacity for headroom.

~~~text
Replica_required
  = ceil(Peak_RPS / (Pod_sustainable_RPS × Target_load))

  = ceil(240 / (80 × 0.75))
  = ceil(4)
  = 4 Pods
~~~

This assumption is useful for an initial estimate, but must be verified:

- Was the measured capacity based on the same workload, endpoint mix, and payload sizes?
- Does the system meet SLO when running **4 Pods simultaneously**?
- Can the database and downstream services withstand 240 requests/second total?
- Are Pods distributed across nodes/zones for fault tolerance?
- During a rolling deployment or loss of one Pod, is remaining capacity still sufficient?
- Is the autoscaler's time to spin up new Pods shorter than the traffic ramp-up time?

If you must continue serving 240 RPS when one of the four Pods is lost, only 3 × 80 × 0.75 = 180 RPS remains under the assumption; you need to increase Pod count, adjust the load budget, or refine the redundancy strategy. Do not treat the number 4 as an HA conclusion without evaluating replica loss.

### 8.1. Capacity Planning with Multiple Endpoints

A lightweight GET /catalog request may take 5 ms of CPU, while POST /checkout may take 50 ms of CPU and multiple queries. Total RPS does not accurately reflect demand if the request mix changes.

Load test according to the *workload mix*: endpoint ratios, payloads, tenants, cache hit/miss rates, third-party call durations, and burst patterns. Single-Pod sizing must be based on a representative workload, supplemented by stress tests for heavy flows.

## 9. Statelessness Makes Scale Out Easier

A **stateless service** in practical terms means an instance can process a valid request without needing exclusive session data stored in another instance's RAM. Durable business data still resides in databases/caches/object storage or properly shared systems.

Example to avoid:

~~~java
@RestController
class CartController {
    private final Map<String, Cart> carts = new ConcurrentHashMap<>();

    @PostMapping("/cart/{userId}")
    void add(@PathVariable String userId, @RequestBody Item item) {
        carts.computeIfAbsent(userId, key -> new Cart()).add(item);
    }
}
~~~

If Pods store carts independently, a subsequent request from the same user reaching another Pod will not see the previous cart. A thread-safe Map only solves sharing between threads within one JVM, **not data sharing across Pods**.

A better approach is using a repository/store designed for shared state; the service instance processes the request and reads/writes state through that interface. Transactions, concurrency, and cart retention TTL must be designed appropriately.

### 9.1. Easily Forgotten State

- Sessions/tokens should not depend on a specific Pod if requests must be freely routable.
- Local in-memory caches must have invalidation/TTL mechanisms and must not be the single source of truth.
- Schedulers running in every Pod may trigger jobs N times unless using distributed locks or an appropriate scheduler/worker architecture.
- In-progress large uploads must support resumability or external temporary storage when a Pod is terminated.
- Long-lived WebSocket/gRPC streams must handle reconnection and graceful shutdown during scale-in.
- Unique IDs and idempotency keys must be designed system-wide; in-memory counters per Pod are insufficient.

## 10. Load Balancer and Service Discovery During Scale Out

When instance counts change, clients need a mechanism to select live instances eligible to receive requests:

~~~text
Client
  |
  v
API Gateway / Load Balancer
  |
  +--> Service A, Pod 1 (READY)
  +--> Service A, Pod 2 (READY)
  +--> Service A, Pod 3 (NOT READY: receives no traffic)
~~~

Distinguish between:

- **Liveness:** is the process still functioning well enough not to need a restart?
- **Readiness:** has the instance finished initializing and can it serve requests?
- **Startup:** does the application need extra time for initial startup?
- **Graceful termination:** the Pod stops accepting new requests, finishes in-flight tasks or cancels safely before exiting.

Without readiness, an autoscaler may add many Pods while the load balancer sends traffic before the app finishes loading config, warming caches, or establishing database connections. During scale-in, killing a Pod mid-transaction/stream can cause errors.

Using a load balancer does not mean requests are distributed perfectly: long-lived connections, HTTP/2 multiplexing, session affinity, and hash routing can create uneven load across Pods.

## 11. Vertical Scaling in Kubernetes

Each container can declare **resource requests** and **limits**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      containers:
        - name: app
          image: example/order-service:1.0.0
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

This is a deployment example; the image must be replaced with an actual artifact. Meaning:

- **CPU request 500m:** the scheduler uses this level to place the Pod on a node and as the denominator for HPA CPU utilization.
- **CPU limit 1:** the container can be CPU-throttled when exceeding the enforced limit.
- **Memory request 512Mi:** requested level used for scheduling and resource management policies.
- **Memory limit 1Gi:** exceeding the limit can cause the container to be OOM-killed.

Increasing each Pod's requests/limits is one way to change resources vertically. However, raising the CPU limit from 1 to 2 does not help if nodes lack capacity, and raising memory just to avoid OOM may mask a memory leak if the root cause is not investigated.

### 11.1. CPU Request, CPU Limit, and the JVM

In Java, container memory limits must account for Java heap, metaspace, thread stacks, native/direct buffers, and other overhead. Setting -Xmx equal to the entire memory limit may leave no room for off-heap memory. Check the JDK version and container awareness mechanism in use, and monitor RSS, GC, heap usage, and container OOM events.

If p99 rises due to GC pressure, determine whether adding RAM significantly helps; if p99 rises due to long connection pool waits, increasing heap will not fix the root cause.

### 11.2. VPA — Vertical Pod Autoscaler

Vertical Pod Autoscaler can recommend or adjust CPU/RAM settings based on observed usage depending on its deployment mode. Some modes recreate Pods to update resources; in-place updates depend on Kubernetes version and cluster configuration.

VPA suits workloads whose requests are hard to determine or whose resource needs change over time, though disruptions must be considered. If HPA and VPA simultaneously control based on the same CPU utilization/requests, they can interact unpredictably. Define clear metric scopes and controllers before enabling both.

## 12. Horizontal Scaling in Kubernetes with HPA

**Horizontal Pod Autoscaler (HPA)** adjusts the replica count of a target workload based on metrics. Example HPA based on CPU utilization:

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
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
~~~

This is an illustrative example requiring a metrics pipeline and appropriate cluster permissions. With a 60% target, CPU utilization is measured against container **CPU requests**; without suitable requests, utilization metrics may not behave as intended.

If a Pod has a 500m CPU request, a 60% target corresponds to roughly 300m average CPU usage per Pod over the sampling window. This is **not** a guarantee that the Pod always stays below 300m, nor does it guarantee SLO for every workload.

HPA can compute desired replicas approximately via the relationship:

~~~text
DesiredReplicas
  ≈ ceil(CurrentReplicas × CurrentMetric / DesiredMetric)
~~~

The actual HPA algorithm also handles tolerance, missing metrics, unready Pods, stabilization, and scaling policies; do not model the controller with a single formula.

### 12.1. HPA Scales Pods, Not Nodes

If HPA wants 12 Pods but nodes only have resources for 8 Pods, some Pods will stay Pending. **Node/Cluster Autoscaler** (or an equivalent node provisioning solution) must add nodes; new nodes also take time to initialize. HPA, the scheduler, and node autoscaling are distinct control layers.

### 12.2. Is CPU the Right Metric?

For CPU-bound services, CPU utilization may reflect demand. However, the following workloads need different metrics:

- APIs waiting on database I/O: low CPU despite high p95 latency.
- Queue workers: need backlog, processing rate, and message age.
- Gateways holding many long-lived connections: need active connections/concurrency metrics.
- HTTP services hitting downstream rate limits: CPU does not reflect ability to increase throughput.

HPA can use custom/external metrics via adapters. KEDA is often used to scale worker/event-driven workloads on queue or event-source signals; thresholds and limits must still match dependency capacity.

## 13. Autoscaling on Queues and Backlogs

Suppose a worker steadily processes 10 messages/second. The queue currently has 3,000 messages, requiring this backlog to be cleared in 60 seconds assuming no new messages arrive.

Purely theoretical worker estimate:

~~~text
Required throughput = 3,000 / 60 = 50 msg/s
Worker capacity     = 10 msg/s
Workers             = ceil(50 / 10) = 5
~~~

However, if 20 new msg/second arrive continuously over those 60 seconds, the system needs about 70 msg/second total capacity to both clear the backlog and keep pace with incoming traffic: at least 7 workers under the ideal model. Headroom is required for retries, load distribution, and dependency latency.

Signals to monitor:

- **Queue depth:** number of messages waiting to be processed.
- **Oldest message age:** how long the oldest message has been waiting; often reflects SLO more clearly than depth.
- **Arrival rate:** new messages/second.
- **Service rate:** completed messages/second per worker.
- **Failure/retry/dead-letter:** whether failures are rising due to downstream errors.

If a Kafka consumer group only has 4 partitions, scaling to 8 consumer Pods will not give all 8 Pods partitions to work on. If downstream limits traffic to 30 requests/second, scaling up to 20 workers can worsen rate limiting.

### 13.1. Scale-to-Zero

Some event-driven workers can scale replicas down to 0 when idle and trigger when events arrive. This saves cost, but introduces startup latency, requires ensuring triggers are not lost, and requires distinguishing workloads that tolerate cold starts from those with strict latency SLOs. Critical synchronous APIs are usually unsuitable for scale-to-zero if requests must respond quickly.

## 14. Data and Consistency During Scale Out

Horizontal scaling increases concurrency, so prior assumptions that "only one process writes" may no longer hold.

### 14.1. Race Conditions

Two instances simultaneously process an inventory update:

~~~text
Current stock = 1

Pod A reads stock = 1
Pod B reads stock = 1
Pod A decrements to 0
Pod B decrements to 0

=> Both orders may believe the item was reserved
~~~

Simply adding Pods does not produce correctness. Use transactions/locking or optimistic concurrency with version checks; conditional atomic updates in the database can be used:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'SKU-01' AND quantity >= 1;
~~~

After this statement, the application must check the updated row count to decide whether the order succeeded or is out of stock. When multiple operations span services, appropriate mechanisms such as saga, idempotency, outbox, or compensation are needed; you cannot implicitly rely on a single local database transaction.

### 14.2. Idempotency

During retries or Pod changes, the same request may be processed multiple times. Operations with side effects need an idempotency key or deduplication mechanism with an appropriate data scope. Storing deduplication state in each Pod's memory will not protect the entire system.

### 14.3. Cache and Session

Local caches on each Pod can speed up reads but are typically copies; they require TTL, invalidation, and update strategies. Shared caches reduce divergence across Pods but can become bottlenecks and create hot keys. Sessions should be explicitly modeled with appropriate tokens or a highly available session store if server-side state is needed.

## 15. Scaling Out Databases vs. Scaling Out APIs

Stateless APIs replicate relatively easily because requests can go to multiple copies. Databases are responsible for maintaining a consistent dataset and usually have stricter write constraints.

### 15.1. Read Replicas

~~~text
                +------------------+
Write requests ->| Primary Database |
                +--------+---------+
                         |
               Replication
                 /       \
                v         v
          +----------+ +----------+
Read ---> | Replica1 | | Replica2 | <--- Read
          +----------+ +----------+
~~~

Read replicas help distribute read load if the application knows which requests tolerate stale data. Queries requiring immediate reads after writes (*read-your-writes*) may need to hit the primary or use an appropriate consistency mechanism.

### 15.2. Sharding

Sharding splits data by a shard key such as tenantId or customerId to distribute both storage and writes. In return:

- A balanced shard key must be chosen; a hot tenant can overload a shard.
- Cross-shard transactions/queries are more complex.
- Rebalancing data can be resource-intensive.
- Backup, restore, migration, and observability must operate per shard.

Do not shard prematurely just because the API has many Pods. Only consider it when there is evidence that database tuning, read replicas, and query optimization cannot meet demand.

### 15.3. Connection Budget

Suppose each Pod has a max pool of 30 connections. Scaling from 3 Pods to 20 Pods raises total potential connections from 90 to 600. If the database cannot support that many connections, the system may suffer increased "too many connections" errors. Set pool sizes according to a total budget, consider centralized connection pooling, and monitor active/idle/waiting connections.

## 16. Availability and Fault Tolerance

Horizontal scaling can improve high availability when replicas are placed across independent failure domains. Three Pods on the same node do not protect against that node going down. Similarly, three Pods in the same availability zone do not necessarily survive a zone-wide outage.

Common measures:

- Run multiple minimum replicas for critical services.
- Use topology spread constraints or pod anti-affinity appropriately.
- Configure a PodDisruptionBudget to limit voluntary simultaneous Pod disruptions.
- Configure readiness, startup, and liveness probes to match application characteristics.
- Implement graceful shutdown and connection draining to reduce errors during scale-in.
- Verify that downstream services also have HA plans, not just the API tier.

Vertical scaling combined with HA remains feasible when using multiple large VMs, replication/failover, or managed databases. Thus, **vertical and horizontal scaling are not absolute opposites**; they address different resource and structural dimensions.

## 17. Cost: More Than Just Provisioned CPU/RAM

To compare costs, calculate *total cost per useful work*:

~~~text
Operating cost
= Compute + Memory + Storage + Network + Managed services
  + Load balancer + Observability + Operational overhead
~~~

One 8-vCPU VM may be cheaper or more expensive than eight 1-vCPU VMs depending on cloud pricing, disk, network, purchase commitments, and operational costs. Horizontal scaling adds network traffic, sidecars, log streams, connection pools, and load on dependencies. Vertical scaling can reduce multi-instance overhead, but hits machine-type ceilings and wastes money during low load.

### 17.1. Illustrative Calculation Example

Suppose both approaches have been proven to meet the same SLO and capacity:

| Approach | Configuration | Total CPU | Total RAM | Characteristics |
|---|---|---|---|---|
| Vertical | 2 Pods × 4 vCPU/8 GiB | 8 vCPU | 16 GiB | Fewer Pods, each Pod larger |
| Horizontal | 8 Pods × 1 vCPU/2 GiB | 8 vCPU | 16 GiB | More Pods, flexible load distribution |

The same total CPU/RAM does not mean equal throughput, latency, or price. Larger Pods may achieve better cache locality; smaller Pods may incur higher overhead or spread more easily across nodes. Actual benchmarks and pricing tables are the evidence.

### 17.2. Cost Rules

- Identify minimum and peak usage; avoid provisioning for peak 24/7 if traffic fluctuates heavily.
- Choose minReplicas for HA/cold start and maxReplicas to cap costs and protect downstream services.
- Include logging, tracing, egress, and database connections when increasing replicas.
- For unpredictable bursts, maintain headroom and sufficiently fast node provisioning.
- For steady loads, an appropriate fixed resource allocation can be simpler and cheaper than complex autoscaling.

## 18. When to Prioritize Each Strategy?

### 18.1. Usually Prioritize Vertical When

- The workload is hard to distribute and an instance is confirmed to be constrained by CPU/RAM/I/O.
- A database primary, in-memory index, or task needing a large working set runs better on a stronger machine.
- Upgrading specs does not hit infrastructure ceilings and costs are reasonable.
- Existing software cannot easily run multiple instances, needing a short-term fix during redesign.
- Independent HA is already in place; scaling up does not create a single point of failure.

### 18.2. Usually Prioritize Horizontal When

- Requests/tasks are relatively independent, and shared data is managed externally.
- The system must handle load rising/falling by hour, campaign, or season.
- Service availability must be maintained when an instance/node fails.
- Replica provisioning time is short and load balancing works well.
- Dependencies have enough capacity or corresponding scaling strategies.

### 18.3. Combining Both

A common design:

~~~text
                 +----------------------+
Users ---------->| Gateway / LB         |
                 +-----------+----------+
                             |
                  Horizontal scale
                 /      |       \
                v       v        v
             API Pod  API Pod  API Pod
                 \      |       /
                  \     |      /
                   v    v     v
               +-----------------+
               | Database Primary|
               | Vertical tuning |
               +-----------------+
                          |
                      Read replicas
~~~

APIs scale out because requests are independent; the database primary is tuned for CPU/RAM/I/O, accompanied by read replicas for read volume. This does not automatically guarantee infinite capacity, but usually reflects each tier's characteristics accurately.

## 19. Observability Practices Before Deciding to Scale

A minimal Microservice dashboard should include:

| Group | Metrics | Meaning |
|---|---|---|
| Golden signals | Rate, error, duration, saturation | Demand and actual user experience |
| CPU | CPU usage, throttling, request/limit | Is CPU the bottleneck? |
| Memory | Working set/RSS, GC, OOM, heap | Is there memory pressure or a leak? |
| Server | Active requests, threads, queue, connection pools | Where are requests waiting? |
| Database | QPS, latency, locks, IOPS, pool wait | Shared persistence bottleneck |
| Messaging | Backlog, age, consumer lag, retry | Need more workers or fix a dependency? |
| Pod/Node | Pending Pods, node utilization, restarts | Can HPA actually scale? |
| Business | Orders completed, payments approved | Does adding resources improve outcomes? |

### 19.1. Analyzing a Scenario

Symptom: Checkout API p95 increases from 100 ms to 1,200 ms as RPS increases. CPU is only 35%; JVM heap is stable. The database pool exhausts all 30 connections, connection wait time rises, and queries on the order table are locked.

Practical conclusion: prioritize analyzing queries/transactions and pools/databases before scaling out the API. Adding Pods can increase total connections and lock contention. Vertically scaling API CPU is unlikely to solve it.

If instead CPU is continuously throttled, database latency is stable, and per-Pod throughput increases when adding CPU, either vertical scaling or scaling out may help; compare via benchmarks and cost.

## 20. Load Testing to Verify Scaling Direction

Choose measurements with the same environment and workload mix:

1. **Baseline:** measure one Pod with its current config across load levels.
2. **Vertical experiment:** keep Pod count fixed, step up CPU/RAM.
3. **Horizontal experiment:** keep Pod config fixed, step up replicas.
4. **Hybrid experiment:** test several practical combinations.
5. **Failure experiment:** delete a Pod/node or slow down a dependency to verify what requirements the system still meets.
6. **Scale-in experiment:** reduce replicas during active requests/queues to evaluate graceful shutdown and lost work.

Keep conditions as uniform as possible: code/image digest, database size, cache warm-up, request types, network, logging policy, and measurement duration. Record the load level at which SLO is no longer met.

### 20.1. Example Experiment Plan

| Case | Pods | CPU per Pod | Total CPU | Goal |
|---|---:|---:|---:|---|
| Baseline | 2 | 1 vCPU | 2 vCPU | Current capacity |
| Vertical A | 2 | 2 vCPU | 4 vCPU | Benefit of adding cores |
| Vertical B | 2 | 4 vCPU | 8 vCPU | Check scale-up limits |
| Horizontal A | 4 | 1 vCPU | 4 vCPU | Replication efficiency |
| Horizontal B | 8 | 1 vCPU | 8 vCPU | Linearity and dependencies |
| Hybrid | 4 | 2 vCPU | 8 vCPU | Latency/cost optimization |

Do not fill fake results into the table. After each case, record actual throughput, p50/p95/p99 latency, errors, CPU throttling, memory, DB latency, and corresponding total cost.

### 20.2. Avoiding Measurement Errors

- Do not compare cold-cache cases with warm-cache cases without noting it.
- Do not use the load generator's target RPS instead of the RPS the system actually completes.
- If the load generator itself saturates CPU/network, system measurement results may be invalid.
- Do not ignore timeouts and 5xx responses when computing successful throughput.
- Include warm-up and steady-state measurement phases, especially with JVM JIT.
- Tests with side effects need isolated data and cleanup; do not corrupt shared environment data.

## 21. Scale-In Is Not Simply Deleting Pods

When the autoscaler reduces replicas, the system must avoid losing in-progress work.

For HTTP APIs:

- Remove the Pod from the ready list before stopping service.
- Give in-flight requests bounded time to finish.
- Configure terminationGracePeriodSeconds based on request duration, connections, and shutdown logic.
- Ensure clients safely retry idempotent operations or supply idempotency keys.

For workers:

- Stop accepting new messages.
- Finish the task or record an appropriate checkpoint/offset before exiting.
- Do not commit offsets before side effects are guaranteed if doing so would lose messages.
- Account for at-least-once delivery and duplicate handling when workers restart.

For WebSockets/streams:

- Signal clients to reconnect/drain when possible.
- Avoid abruptly cutting long sessions if the application guarantees completion.

HPA typically scales down replicas when metrics drop; a low metric at measurement time does not mean all background tasks have ended. Measure active jobs, in-flight requests, and backlog appropriately.

## 22. Autoscaling Can Cause Oscillation

If load changes rapidly, the system may repeatedly add and remove replicas (*flapping*):

~~~text
Load rises -> HPA scales out -> Pods warming
Load drops -> HPA scales in  -> Pods terminating
Load rises again -> Insufficient Pods -> latency spike -> scale out ...
~~~

To reduce oscillation:

- Choose appropriate stabilization windows and scaleDown policies.
- Use metrics that reflect real demand without excessive noise.
- Ensure Pod startup/readiness is accurate and measure cold start times.
- Set minReplicas high enough for baseline load and HA, and maxReplicas within database capacity.
- Consider schedule/event-based forecasting if hourly or campaign loads are predictable.
- Monitor Pod and node autoscaling together to avoid prolonged Pending Pods.

Autoscaling is a control loop with delay; it cannot react instantaneously to every spike. Maintain capacity headroom and load-protection tools such as backpressure, queues, rate limiting, or intentional load shedding.

## 23. Scale and Resilience Must Go Together

A system can scale out aggressively yet lose reliability by generating massive concurrent retries when a dependency fails. For example, 50 Pods each retrying 3 times against Payment Service can turn 1,000 initial requests into many thousands of calls causing further congestion.

Mechanisms that must work together:

- **Timeouts:** bound wait times to avoid holding resources indefinitely.
- **Bounded retry + jitter:** reduce retry storms; only retry when safe.
- **Circuit breakers:** stop adding pressure to a failing dependency.
- **Bulkheads:** isolate resource pools so one failing feature does not stall the entire service.
- **Backpressure:** signal producers when consumers cannot keep up.
- **Rate limits:** enforce caps at entry points or quota-limited dependencies.
- **Idempotency:** prevent duplicate side effects during retries or replica changes.

Adding replicas should be viewed as increasing **controlled processing capacity**, not a license to send unlimited traffic to dependent systems.

## 24. Design Scenario: Fivefold Traffic Surge

**Problem:** An ordering system runs 2 Order Service Pods, each 1 vCPU/2 GiB, with a PostgreSQL primary and Redis. During a flash sale, load increases fivefold. p95 latency breaches SLO, API CPU is 90%, database CPU is 40%, database pool wait is low, and Redis hit rate is stable.

Approach:

1. Confirm metrics were captured at peak and errors are not primarily downstream.
2. Benchmark one Pod to determine SLO-compliant throughput.
3. Test increasing CPU per Pod to 2 vCPU; measure improvement and memory/GC impact.
4. Test increasing Pods to 4, 6, 8 at 1 vCPU; measure throughput, p95, DB connections, and network.
5. If scaling out is effective, configure HPA with an appropriate target metric, minReplicas ensuring HA, and maxReplicas within DB budget.
6. Enable node autoscaling if needed; verify Pods can actually be scheduled.
7. Test deleting a Pod under high load to verify readiness/draining and request correctness.
8. Decide configuration based on SLO-compliant throughput, fault tolerance, cost, and spike responsiveness.

If load tests show throughput barely rises when adding Pods because the database starts bottlenecking, change the conclusion: scale/optimize the database or reduce synchronous write load first. **Scaling strategies must follow observed bottlenecks, not team habits.**

## 25. Frequently Asked Questions

### 25.1. Do Microservices Require Horizontal Scaling?

No. A Microservice can run as a single instance when load is small or when stateful workloads are hard to replicate. However, separating services allows each service to be scaled independently if architecture and operations support it.

### 25.2. Is Horizontal Scaling Always Cheaper Than Vertical Scaling?

No. Cost-effectiveness depends on machine sizes, utilization, node costs, networking, sidecars, logs, load balancers, and how autoscaling utilizes off-peak hours. Use matching benchmarks and SLOs before comparing.

### 25.3. Does Increasing Pod Count Reduce Single-Request Latency?

Not necessarily. If latency is mainly waiting on an unchanged downstream service, adding Pods does not make that individual request faster. Horizontal scaling mainly distributes load/concurrency, reducing queue wait at a saturated tier. Vertical scaling can reduce CPU-bound processing time if the app can utilize the added resources.

### 25.4. Are Kubernetes HPA and Cluster Autoscaler the Same?

No. HPA adjusts workload replica counts; Cluster/Node Autoscaler adds or removes nodes to provide room for Pods. A system often needs both when load fluctuates beyond available node capacity.

### 25.5. Is CPU-Based HPA Enough for Kafka Workers?

Usually no. Backlog, consumer lag, message age, throughput, and partition count reflect processing demand better. CPU remains useful to detect saturation, but must be combined with event-source and downstream characteristics.

### 25.6. Should We Scale the Database First or the API First?

Check metrics. If API CPU is saturated and the DB has spare capacity, scaling the API usually makes sense. If the DB is bottlenecked on queries/locks/IO, adding API replicas can worsen errors. There is no fixed order for every system.

### 25.7. Can HPA and VPA Be Used on the Same Workload?

Valid coordinated configurations exist, but you must prevent both controllers from interfering on the same CPU/requests signal. Review versions, VPA modes, and how HPA reads metrics, then test in a safe environment first.

### 25.8. Why Does p95 Rise Even Though CPU Is Only 50%?

CPU is a time-averaged metric and can hide skewed load, single-thread contention, GC pauses, connection pools, locks, database slowness, networking, or one Pod receiving too many requests. Analyze traces, queues, and per-Pod/endpoint metrics.

## 26. Practical Exercises

### Exercise A — Choosing a Scaling Direction

Given the scenarios:

1. Stateless API at 95% CPU, database has spare capacity, traffic increases hourly.
2. PostgreSQL primary has high cache misses and disk reads are the bottleneck.
3. Kafka consumer group has 4 partitions, currently has 4 consumers, and backlog continues growing.
4. All 10 Pods time out calling a payment gateway capped at 100 requests/second.
5. Application stores sessions in each Pod's RAM; one instance works fine, but replicating drops user sessions.

For each scenario, note: the bottleneck, expected scaling direction, risks, and measurements needed to confirm. Hint: not every problem is solved by adding CPU or Pods; some require changing data design, partitions, rate limits, or session ownership.

### Exercise B — Calculating Replicas

One Pod steadily handles 120 requests/second at an SLO of p95 under 150 ms. Forecast peak is 540 requests/second. The team sets a max target load of 75% capacity per Pod.

~~~text
Required pods = ceil(540 / (120 × 0.75))
              = ceil(6)
              = 6 Pods
~~~

Self-check further: if one Pod stops working, can the remaining 5 Pods handle 540 RPS at the 75% target? No: 5 × 120 × 0.75 = 450 RPS. Determine the replica count or redundancy strategy needed to survive single-Pod loss, and verify via load testing.

### Exercise C — Measuring in a Temporary Environment

Build a demo API with one CPU-bound endpoint and one database-calling endpoint. Test sequentially:

- 1 Pod × 1 vCPU.
- 1 Pod × 2 vCPU.
- 2 Pods × 1 vCPU.
- 4 Pods × 1 vCPU.

Measure rate, p95/p99, errors, CPU throttling, and database wait. Compare at **the same load level** and then at **the maximum SLO-compliant load limit**. Explain why CPU-bound and DB-bound endpoints may respond differently when scaled.

## 27. Scaling Decision Checklist for a Microservice

- [ ] Defined SLOs and representative peak workloads, not just RPS counts.
- [ ] Captured baseline throughput, latency, errors, and resources per Pod.
- [ ] Identified primary bottleneck: CPU, memory, threads, database, broker, network, or downstream.
- [ ] Attempted obvious optimizations before provisioning larger resources.
- [ ] If scaling out, instances handle requests independently and hold no exclusive local state.
- [ ] Verified sessions, caches, schedulers, concurrency, and idempotency across Pods.
- [ ] Calculated total connection pools, rate limits, and dependency capacity.
- [ ] HPA uses an appropriate metric, with requests/metrics pipeline, min/max replicas, and stabilization.
- [ ] Cluster has sufficient node capacity or reliable node autoscaling.
- [ ] Readiness, graceful shutdown, and scale-in do not drop in-flight work.
- [ ] Pods are distributed across failure domains matching HA goals.
- [ ] Benchmarks compared vertical/horizontal/hybrid under identical conditions.
- [ ] Scaling improves throughput **while still meeting SLO**, not just increasing total CPU.
- [ ] Costs include nodes, network, load balancers, monitoring, and downstream services.
- [ ] Accounted for single-instance/node loss and load protection when autoscaling reacts slowly.
- [ ] Alerts exist for max replicas reached, Pending Pods, growing queue backlog, or dependency saturation.

## 28. Conclusion

**Vertical scaling** increases resources for one instance; **horizontal scaling** increases the number of instances to divide work. Vertical scaling is advantageous when a process needs more RAM/CPU/I/O and distribution is unnecessary or hard to implement. Horizontal scaling is particularly suited to stateless APIs and independent workers, while also supporting capacity adjustment and fault tolerance when replicas are properly deployed.

In Microservices, scaling decisions must stem from **load levels, dependency limits, data correctness, and SLOs**. An API with 20 replicas can still bottleneck on the database; a very large database can still cause downtime if it is a single point of failure; and a well-configured autoscaler will not help if Pods are not ready or queues are blocked by poison messages.

The practical approach is **measure → identify bottleneck → choose vertical/horizontal/hybrid → load test → verify scale-in/fault tolerance → monitor post-deployment**. By understanding the strengths and limits of each direction, teams can scale services to real demand while keeping latency, reliability, and cost under control.
