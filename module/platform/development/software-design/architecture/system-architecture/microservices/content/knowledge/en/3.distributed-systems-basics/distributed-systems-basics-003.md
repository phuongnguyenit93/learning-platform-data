# Distinguishing a Logical Service from Multiple Running Instances

## 1. The Problem: One Service Name Can Appear Many Times

In microservices architecture, we often say "Order Service processes orders", "Payment Service confirms payments", or "Inventory Service checks stock". These names describe **services by business responsibility**. Yet in real deployments, a single service may have **one, three, ten, or many processes running concurrently**.

These are two different levels:

- **Logical service:** a functional unit with clear responsibilities, communication contracts, and data boundaries; for example, Order Service managing the order lifecycle.
- **Service instance:** a specific running execution of that service at a point in time; for example, a Java process running Order Service inside a container on a host, with its own network address and identity.

An Order Service with three instances is still **one logical service**, not three distinct business microservices. Conversely, Order, Payment, and Inventory are **three separate logical services**, even if each currently runs only one instance.

This lesson helps you read system diagrams accurately, understand scaling and fault tolerance, and avoid storing business state inside an arbitrary instance where data can be lost or diverge as instance counts change.

## 2. Visual Illustration

Suppose an e-commerce website calls an API to retrieve order `ORD-1001`. In system design diagrams, we might draw a single box labeled "Order Service". In live infrastructure, a load balancer can distribute requests across three instances.

~~~mermaid
flowchart TB
    C[Web / Mobile Client] --> G[API Gateway / Load Balancer]
    G --> S[Order Service - logical name]
    S -. deployed as .-> A[Order Instance A<br/>10.0.1.11:8080]
    S -. deployed as .-> B[Order Instance B<br/>10.0.1.12:8080]
    S -. deployed as .-> D[Order Instance C<br/>10.0.1.13:8080]
    A --> DB[(Order Database)]
    B --> DB
    D --> DB
~~~

**The diagram is a conceptual model.** On an actual network path, a Gateway or router can pick an instance directly; requests do not necessarily pass through an intermediary "Order Service" program. The "Order Service - logical name" box represents the group of instances jointly providing the service contract.

When reading the diagram:

1. The client needs the **capability to create or read orders**, without needing to know which machine is running.
2. The router holds a list of endpoints for instances ready to accept traffic.
3. A specific request is forwarded to **one** suitable instance; the next request may go to a different instance.
4. All three instances execute Order Service logic and access the shared designed order data source.
5. When instance B becomes unable to serve, A and C can continue handling new requests if underlying infrastructure and dependencies remain operational.

The figure **does not imply** that every instance must connect directly to a single database machine. The database may have leaders, replicas, proxies, or a distributed cluster; the key point is that instances share **Order Service's business data ownership boundary**.

## 3. Table Distinguishing Easily Confused Concepts

| Term | Nature | Example | Synonymous with Microservice? |
| --- | --- | --- | --- |
| Logical service | Business capability and communication contract | Order Service | This is the service architecture level |
| Codebase / module | Source code building the service | Order repository or module | One codebase can produce many running instances |
| Artifact / image | Deployable packaged build | Image `order-service:1.4.0` | A release package, not yet an instance |
| Deployment | Declaration of desired version and replica count | Deployment `order-service`, `replicas=3` | Manages running copies of a workload |
| Instance | A live running execution | Order at `10.0.1.12:8080` | A running execution of the service |
| Container | Execution environment packaging a process | JVM container `order-service` | Often holds one app instance, though not strictly 1-to-1 |
| Pod (Kubernetes) | Scheduling unit containing one or more containers | Pod `order-service-abc` | A pod can contain an app container plus sidecars |
| Endpoint | Routable address to a serving entity | IP:port of pod or host | A technical connection endpoint |
| Kubernetes Service | Network object providing stable address and selecting backends | `order-service.default.svc` | A discovery/routing mechanism, not a business boundary |
| Replica | A desired or actual running copy in a workload | `replicas=3` | Relates to instance count, not logical service count |

These terms relate to one another, yet there is no rule that **process = container = pod = deployment = logical service**. One pod can run multiple containers; one logical service can have multiple deployments or concurrent versions; one process can host multiple application components. When designing, state explicitly which level you mean.

## 4. Concrete Example: Order Service with Three Instances

Order Service defines illustrative APIs:

~~~http
POST /orders
GET /orders/{orderId}
POST /orders/{orderId}/cancel
~~~

Instances A, B, and C run compatible versions of the application, offering equivalent API contracts. However, each instance maintains its own operational state:

| Property | Instance A | Instance B | Instance C |
| --- | --- | --- | --- |
| Logical service | Order Service | Order Service | Order Service |
| Initial app version | 1.4.0 | 1.4.0 | 1.4.0 |
| Example endpoint | `10.0.1.11:8080` | `10.0.1.12:8080` | `10.0.1.13:8080` |
| Instance ID | `order-a` | `order-b` | `order-c` |
| JVM heap and thread pools | Separate | Separate | Separate |
| Local in-memory cache | Separate | Separate | Separate |
| Connections to data infra | Separate connection pool | Separate connection pool | Separate connection pool |
| Order data `ORD-1001` | Read/written via Order's data source | Same | Same |

Two users calling `GET /orders/ORD-1001` may be routed to two different instances. The business result must reflect **the same order** from the authoritative data source, regardless of which instance address handles the call.

Suppose:

- 10:00:00 — create-order request hits instance A; A persists `ORD-1001` successfully.
- 10:00:01 — read-order request hits instance C; C queries Order Database and returns `ORD-1001`.
- 10:00:02 — instance A stops; the next request hits instance B.
- 10:00:03 — instance B can still read `ORD-1001` from the shared data source.

If `ORD-1001` were stored only in an in-memory `Map` inside A, C and B would not see that data. This is a classic bug caused by carrying single-process assumptions into a multi-instance system.

**Key distinction to remember:** same code and same responsibility do not mean same RAM, same local counters, same sockets, same threads, or same failure process.

## 5. Which Instance Does a Request Route To?

An HTTP request calling a logical name like `api.shop.example/orders` typically passes through a routing layer: DNS, ingress, API Gateway, reverse proxy, or load balancer. That layer selects one of the currently available backends.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant G as Gateway / LB
    participant R as Registry / Endpoint Discovery
    participant A as Order A
    participant B as Order B
    participant D as Order DB

    G->>R: Fetch ready backends (or pre-updated list)
    R-->>G: A, B
    U->>G: GET /orders/ORD-1001
    G->>B: Forward request
    B->>D: SELECT order ORD-1001
    D-->>B: Order data
    B-->>G: 200 OK
    G-->>U: 200 OK
~~~

The endpoint list can be managed dynamically. Load balancers may use round-robin, least-connections, weighted routing, or other algorithms. There is **no guarantee** that requests from the same user always hit the same instance unless the system deliberately configures affinity/sticky routing.

For instance, a sequence of requests:

~~~text
Request 1: GET /orders/1001  -> Order A
Request 2: GET /orders/1001  -> Order C
Request 3: POST /orders      -> Order B
Request 4: GET /orders/1002  -> Order A
~~~

This sequence merely illustrates distribution possibilities; it is not a mandatory round-robin schedule. Actual routing also depends on connection reuse, algorithms, health, and network policies.

### Two Common Backend Selection Patterns

**Server-side load balancing:** Clients call a stable address; a proxy, Gateway, ingress, or platform Service picks the instance. For example, a client calls Order Service via an internal DNS name.

**Client-side load balancing:** Clients or SDKs obtain the endpoint list from service discovery and select an instance themselves. This appears in some Java/Spring stacks, though it is not the default for every system.

Both solve the problem of mapping "logical service name → active serving instance endpoint". Choosing between them depends on platform, observability, security, operations, and failure-handling needs.

## 6. Service Discovery: Stable Names and Dynamic Lists

With only one instance, you might temporarily hardcode a fixed address. As you scale to multiple instances, IPs/ports can change because:

- Pods are recreated after failures or deployments.
- Autoscalers increase or decrease replica counts.
- Workloads move across hosts.
- A new version runs alongside an old version.
- An instance is not yet ready or has begun shutting down.

**Service Discovery** helps callers find current valid endpoints. Three models to distinguish:

1. **Static configuration:** IPs/hosts are declared manually; simple, but struggles to keep up with automated changes.
2. **Dedicated registry:** instances or the platform register, renew leases, and deregister; clients/proxies query the registry and apply health policies.
3. **Orchestration platforms like Kubernetes:** Deployments create/maintain pods, Services select matching pods via labels and provide a stable DNS name, and cluster EndpointSlices/routing update available backends.

For example, in Kubernetes, a calling service might use:

~~~text
http://order-service.default.svc.cluster.local
~~~

That name is **not** the address of a fixed JVM. It is a network name pointing to a Kubernetes Service; cluster networking routes traffic to backends matching the selector and readiness state.

Also distinguish DNS names, logical service names, Deployment names, and container image names: they may match for operational convenience, yet they are distinct types of entities.

## 7. Scaling Instance Count Does Not Change Business Boundaries

Suppose Order Service receives increased traffic. One way to scale horizontally is changing the instance count:

~~~text
Before peak:  Order Service -> 1 instance
During peak:  Order Service -> 4 instances
After peak:   Order Service -> 2 instances
~~~

This is **horizontal scaling** (scale out / scale in). We adjust the **processing capacity of the same logical service**, without splitting Order's responsibilities into separate services.

By contrast, **vertical scaling** increases CPU/RAM for existing instances. Both approaches can be combined, each with different trade-offs.

Adding instances can improve:

- The number of requests handled concurrently.
- Resilience via replacing a failed instance.
- Ability to roll out updates incrementally while keeping the service available.

However, adding replicas **does not automatically** double throughput. If all instances depend on an overloaded database, a rate-limited payment gateway, contended locks, or a congested shared queue, the bottleneck remains. Total connection pool size can also surge: 10 instances × 20 connections each can open 200 database connections, before counting other components.

### Separating Two Types of Metrics

**Logical service-level metrics:** overall error rate, overall p95/p99 latency, request rate, Order API SLOs, order creation success rate.

**Instance-level metrics:** CPU, heap, GC, thread pools, active requests, connection pools, restart count, and readiness status of each individual instance.

A service's aggregate error rate may spike because **one specific instance** has a memory leak. Conversely, all instances slowing down together may point to a **shared dependency** like a database or broker.

## 8. Health Checks and Instance Lifecycle

"Process is running" does not mean "instance is ready to serve requests". Understand the three check types commonly used in container orchestration:

| Check | Question | Typical Effect |
| --- | --- | --- |
| Startup probe | Is the app starting up within the allowed time? | Prevents slow startup from being prematurely treated as liveness failure |
| Readiness probe | Can this instance serve new traffic right now? | Keeps unready backends out of traffic-receiving endpoints |
| Liveness probe | Is the application still alive at the liveness check level? | Can trigger restarting a wedged instance |

In Kubernetes, a liveness failure can trigger a container restart, whereas a readiness failure typically removes the pod from traffic-receiving endpoints without necessarily restarting it. Avoid turning liveness into a heavy external-dependency check; a flaky database could cause all pods to restart continuously and worsen an outage.

Example when deploying a new version:

1. The platform starts Order instance D with the new image.
2. D starts its JVM, loads config, connects to required dependencies, and receives no traffic until ready.
3. Readiness succeeds; the load balancer adds D to the backend pool.
4. Old instance A begins shutting down; the system stops routing new requests to A and gives in-flight requests time to finish.
5. A terminates; remaining instances continue serving.

Actual execution also depends on rolling-update strategy, termination grace period, connection draining, and health check settings. Ensure old and new versions remain compatible while coexisting during rollout.

## 9. Shared Data and Local State

An instance may keep temporary in-memory data for performance, but you must be clear whether that data is the **business source of truth**.

### 9.1. What Typically Lives at the Instance Level

- Heap, stack, threads, open sockets.
- In-process caches, connection pools, non-synchronized counters.
- Temporary files, local logs, in-flight request context.
- Instance identifier, hostname/pod name, PID.

These can vanish when a process restarts or a node is replaced. Another instance cannot automatically see this data.

### 9.2. What Needs a Consistent Service-Wide Source

- Orders, payments, inventory, and shipment statuses.
- Idempotency rules to prevent duplicate orders/charges.
- Scheduled jobs that must not run redundantly by accident.
- User sessions when users traverse multiple instances.
- Long-lived business state and audit/reconciliation data.

Solutions depend on data characteristics: a service-owned database, appropriate distributed cache, shared storage, message broker, or coordination mechanism. **Stateless instance** does not mean "the application has no state"; it means state that must persist across requests/instances does not depend solely on one process's local memory.

### Incorrect Example: A `static` Variable Holding Orders

~~~java
// Example NOT suitable for multiple instances:
private static final Map<String, Order> ORDERS = new ConcurrentHashMap<>();

public void save(Order order) {
    ORDERS.put(order.id(), order);
}
~~~

A writes `ORD-1001` into A's `ORDERS`; B has its own `Map` and cannot read it. `ConcurrentHashMap` only makes concurrent thread access safe **within a single JVM**; it does not make data distributed.

### Better Approach

~~~java
@Service
public class OrderApplicationService {
    private final OrderRepository orderRepository;

    public OrderApplicationService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional
    public Order create(CreateOrderCommand command) {
        Order order = Order.from(command);
        return orderRepository.save(order);
    }

    @Transactional(readOnly = true)
    public Order get(String orderId) {
        return orderRepository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
~~~

This snippet is a **structural example**: the repository interface, constructor, command, domain model, and exception must be defined to run. The key point is that instances use a durable data access layer and appropriate local transactions. When multiple instances update the same order concurrently, add **concurrency control** such as optimistic locking/versioning or conditional updates to prevent lost updates.

## 10. Multiple Instances Expose Previously Hidden Bugs

### 10.1. Counting Orders in a Local Variable

If A has `counter=10` and B has `counter=8`, you cannot read one instance's variable and treat it as "total service orders" without aggregation design. Telemetry metrics should be collected per instance and aggregated by labels; business counts require an authoritative source.

### 10.2. Using In-Process Locks to Protect Shared Resources

~~~java
synchronized void reserveStock(String sku) {
    // ... modify stock ...
}
~~~

The `synchronized` keyword only protects threads sharing **the same monitor inside one JVM**. Across A and B, two calls can execute concurrently on two separate monitors. The invariant "never oversell available stock" must be enforced at the appropriate data boundary: database transactions, optimistic locks, atomic updates, serialized actors/queues, or equivalent mechanisms.

### 10.3. Retrying Payment After Timeout

The original request may have been processed on A, with the response lost. The retry may land on B. If idempotency was only recorded in A's RAM, B may charge a second time.

You need an idempotency key with **shared scope and shared storage** tied to the business operation; Payment Service must also use or reconcile idempotency at the external payment gateway.

### 10.4. Storing Login Sessions in One Instance's RAM

Login hits A, the next request hits C, and C cannot find the session. Appropriate remedies include instance-independent authentication mechanisms or a shared session store. Sticky sessions can mask symptoms briefly, but fail when A dies or during scale-in.

### 10.5. Cron Jobs Triggering in Every Replica

If every instance runs a "send nightly report" schedule, deploying four replicas can send four copies. Use a dedicated job owner, distributed leases/locks with proper fencing, a centralized scheduler, or idempotent operations. Never assume "one logical service" means "one scheduled process".

### 10.6. Multiple Consumers Reading a Broker

Multiple consumer instances can join the same **consumer group**, sharing partitions/messages per broker mechanics. Adding instances does not mean every instance receives a separate copy of every event; nor does it increase throughput if there are too few partitions. Consumers must still guard against duplicates and preserve ordering by business key when needed.

### 10.7. Inconsistent Caches Across Instances

A updates its local cache for `ORD-1001`, while B still holds stale data. Options include appropriate TTLs, invalidation events, distributed caching, or not caching freshness-sensitive data. Never treat a local cache as the business source of truth.

## 11. What Happens When an Instance Fails?

Suppose Order has instances A/B/C and the router detects B is no longer healthy.

~~~mermaid
flowchart LR
    CL[Client] --> LB[Gateway / LB]
    LB --> A[Order A - ready]
    LB -. removed from route .-> B[Order B - failed]
    LB --> C[Order C - ready]
    A --> DB[(Order DB)]
    C --> DB
~~~

**New** requests can be routed to A or C. However, requests **already in flight on B** may lose connections, return 502/503/504, or have already committed their result before the response was lost.

This scenario highlights two distinct goals:

1. **Availability:** healthy instances remain to accept traffic.
2. **Correctness:** retries or continued processing must not create two orders, deduct stock twice, or charge twice.

Load balancing and health checks support availability; durable storage, local transactions, idempotency, events/outbox, and reconciliation support correctness. Having multiple instances does not automatically eliminate shared points of failure: databases, brokers, DNS, load balancers, or infrastructure zones can still fail.

### Example of a Safe Retry

1. Client sends `POST /orders` with `Idempotency-Key=checkout-abc`.
2. A saves `ORD-1001` and the idempotency key to durable storage, then loses connection before responding.
3. Client retries the same request and key; this time it reaches C.
4. C looks up the idempotency key and returns the result linked to `ORD-1001` without creating `ORD-1002`.
5. Client continues querying the status of `ORD-1001`.

This mechanism requires proper unique constraints/transactions so two instances cannot both win a race condition. A separate "check if key exists" followed by "insert" without concurrency control can still produce duplicates.

## 12. Illustrative Kubernetes Deployment

The example below expresses **one logical service with three replicas**. Images and health endpoints are illustrative and must be replaced with real artifacts when testing. The minimal configuration separates a Deployment managing pods from a Service selecting backends.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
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
          image: registry.example.com/order-service:1.4.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 20
            periodSeconds: 20
---
apiVersion: v1
kind: Service
metadata:
  name: order-service
spec:
  selector:
    app: order-service
  ports:
    - port: 80
      targetPort: 8080
~~~

Here:

- **`replicas: 3`** asks the orchestrator to maintain three pods for the Deployment.
- **`selector/matchLabels`** ensures the Deployment manages the right set of pods.
- **Service `selector`** selects pods carrying the label `app=order-service`.
- **`port 80 / targetPort 8080`** lets clients call port 80 on the Service while the application listens on port 8080 inside the container.
- **`readinessProbe`** determines when a pod can enter the serving endpoint pool.
- **`livenessProbe`** checks whether the app container is alive.

In Spring Boot, `/actuator/health/readiness` and `/actuator/health/liveness` work only when Actuator and corresponding health probes are enabled and exposed appropriately. The manifest omits Secrets, resource limits, security contexts, pod disruption budgets, and full production configuration.

### Viewing Running Instance Counts and Identities

Example observation commands in the current namespace:

~~~bash
kubectl get deployment order-service
kubectl get pods -l app=order-service -o wide
kubectl get service order-service
kubectl get endpointslice -l kubernetes.io/service-name=order-service
~~~

Conceptually, you expect **one Deployment**, **one Service object**, and roughly **three ready pods** once stabilized. During rollouts or faults, actual and ready pod counts may differ from desired values.

Trying a replica change:

~~~bash
kubectl scale deployment order-service --replicas=5
kubectl get pods -l app=order-service
~~~

You change the workload's replica count; you do not create five separate Order business services. Note that scaling modifies the cluster, so run it only in authorized test environments.

## 13. Communication Between Logical Services

Order Service may need to call Payment Service. Suppose:

~~~text
Order Service  ->  Payment Service
3 instances       2 instances
~~~

There is no rule that "Order A only calls Payment A" or "both must have equal replica counts". A request from Order B may be routed to Payment A, and the next request to Payment B. Each service has its own scale, SLO targets, and lifecycle.

~~~mermaid
flowchart LR
    OA[Order A] --> PR[Payment service address]
    OB[Order B] --> PR
    OC[Order C] --> PR
    PR --> PA[Payment A]
    PR --> PB[Payment B]
~~~

What matters in cross-service calls is the **contract**. Payment instances must all honor the protocol version the caller expects; during rolling deployments two software versions may run simultaneously. Therefore, favor backward-compatible API changes, or coordinate schema/event version migrations when compatibility cannot be preserved.

When Payment A fails, Order B may retry via Payment B; however, for **payment creation**, retrying is safe only with idempotency and prior outcome verification. Never assume an operation failed merely because a connection timed out.

## 14. Monitoring Logical Services and Instances at the Right Level

When the system slows down, the initial question may be "Is Order Service failing?". Pinpointing root cause requires drilling down to the instance level:

| Observation Layer | Useful Information | What It Detects |
| --- | --- | --- |
| Logical service | `service.name=order-service`, traffic, error rate, latency | Degree of user impact |
| Deployment / version | image version, rollout timestamps, desired/ready replicas | Whether errors started after a release |
| Instance | `instance.id`/pod name, node, CPU, heap, GC, thread pool | Whether one specific running instance is abnormal |
| Request / trace | `traceId`, `spanId`, `requestId`, safe `orderId` | Which instances and dependencies a request traversed |
| Dependency | DB connections, queue lag, downstream timeouts | Whether the issue stems from shared resources |

Illustrative log lines:

~~~text
service=order-service instance=order-a traceId=t-001 orderId=ORD-1001 status=200
service=order-service instance=order-c traceId=t-002 orderId=ORD-1001 status=200
service=order-service instance=order-b traceId=t-003 orderId=ORD-1002 status=503
~~~

Filtering solely by `service=order-service` reveals the group's aggregate error rate. Grouping by `instance` highlights that B is causing most 503s. If A, B, and C all fail on database calls, the culprit is likely a shared dependency.

The **`service.name`** identifier should remain stable across deployments for aggregation; **`instance.id`** must distinguish running copies for debugging. After a restart, a new pod or process may receive a new identifier. Never use an IP address as a business identifier for an order.

## 15. Common Conceptual Mistakes

**"I created three pods, so I have three microservices."** If all three run the Order API and share a single bounded context, you have three instances of **one** microservice.

**"Every instance must have its own database."** Data ownership boundaries belong at the **logical service** level. Giving each instance an independent database without synchronization/sharding causes the same order to appear inconsistently. Distributed systems may use database shards/replicas, which is a separate data-architecture concern.

**"Just adding replicas will fix errors."** Replicas add application-tier capacity, not relief for saturated downstream dependencies or logic bugs replicated across every instance.

**"A client's requests always stay on the same server because it keeps a connection open."** This depends on proxies, connection reuse, HTTP versions, load balancing, and session affinity. Business correctness must never rely on that implicit assumption.

**"Readiness and liveness are the same."** Readiness answers whether to send new traffic; liveness detects wedged states requiring restart. Misconfiguring them can cause mass restarts.

**"I used `synchronized`, so there are no race conditions."** `synchronized` locks only within a single JVM. Multiple instances require concurrency control at shared resources.

**"Restarting an instance cannot lose data."** Data survives only if written to durable storage or appropriate mechanisms. Process memory, temporary files, and in-flight requests can be lost.

**"A Kubernetes Service is a process running business logic."** A Kubernetes Service is typically a stable routing object pointing to backend pods; Order processing code runs inside the app containers.

## 16. Reasoning Exercises

### Exercise A — Counting Entities Accurately

A system has:

- Order Service: 4 pods running the same Order API.
- Payment Service: 2 pods running the same Payment API.
- Inventory Service: 3 pods running the same Inventory API.

Questions: How many logical services are there? How many application pods are described? If Order scales from 4 to 8 pods, how many logical services are there?

**Hint:** Count **business responsibilities/contracts** for logical services; count **running copies** for pods. Initially there are **3 logical services and 9 application pods**; scaling Order to 8 pods leaves **3 logical services** and **13 application pods** total (assuming other groups stay unchanged and one pod corresponds to one app instance here).

### Exercise B — Disappearing Data

A receives a POST to create an order and stores it in a local `HashMap`. B receives a GET for that order moments later and returns 404. Identify the root cause and architectural fix.

**Hint:** Two JVMs do not share a `HashMap`. Persist orders in an authoritative data source owned by Order Service; consider transactions, cache consistency, and idempotency.

### Exercise C — A Pod Fails

Order has three instances A/B/C. B fails; the Gateway stops routing new requests to B. Are all requests already running on B guaranteed to succeed? If `POST /orders` already committed but its response was lost, how must retries work?

**Hint:** Health routing handles only new requests. Use stored idempotency keys and shared concurrency control so retries do not create duplicate orders.

### Exercise D — Replicas Increase, Performance Does Not

Order scales from 2 to 10 instances, yet p95 latency keeps climbing and the database hits its connection limit. Which metrics should be observed? Under what conditions can reducing pool size, optimizing queries, caching, limiting concurrency, or scaling the database help?

**Hint:** Measure request rate, p95 latency, DB pool usage, query latency, lock contention, and total connection count. Never evaluate performance solely by pod count.

### Exercise E — Nightly Scheduled Job

Order runs a daily summary-email cron job. When scaled from one to four instances, emails are sent four times. Propose a mechanism ensuring the logical task executes once per policy or handles duplicates safely.

**Hint:** Move scheduling to a single-owner scheduler component, or use distributed leases and daily/entity-scoped idempotency keys. Handle mid-execution worker crashes as well.

## 17. Quick Check

1. How many instances can a single logical service name point to?
2. Do two instances running the same image share Java `static` variables?
3. How do a Kubernetes Deployment, Pod, and Service object differ?
4. Why can a readiness failure reduce traffic-receiving backends without deleting the logical service?
5. When increasing replicas, which shared resources can become bottlenecks?
6. Why is storing idempotency keys in one instance's RAM unsafe for retries?
7. Which two parts of the routing problem do service discovery and load balancers solve?
8. Which metrics belong with `service.name`, and which need `instance.id`?

You have mastered this topic when you can explain that **a logical service defines "who owns the responsibility and what contract it offers", while an instance defines "which concrete execution is serving right now"**. Designing a service to run across multiple instances requires explicit handling of routing, state management, mid-flight failures, version compatibility, shared data, and observability.
