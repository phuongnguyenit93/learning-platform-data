# Resource Requests, CPU, and Memory Limits in Containers and Microservices

A microservice can run smoothly on a developer laptop, pass every unit test, and still fail in Kubernetes: Pods remain unscheduled, latency spikes under load, containers repeatedly get OOMKilled, or the autoscaler scales too late. These issues often stem from choosing **resource requests** and **resource limits** that do not match how the application actually consumes CPU and memory.

In Kubernetes, requests and limits answer two distinct sets of questions for the cluster:

- **Requests:** How much capacity should the scheduler reserve for a workload when placing it on a node, and how should CPU be weighted under contention?
- **Limits:** What is the maximum CPU or memory a container is allowed to consume under the corresponding enforcement mechanism?

Requests and limits directly impact scheduling, Pod density, latency, stability, OOM events, cost, and autoscaling. Setting them too low starves the application; setting them too high can leave nodes unable to fit other Pods even when actual utilization is low.

This lesson focuses on containerized microservices—especially Java 21 / Spring Boot on Kubernetes—along with techniques for measuring, configuring, and troubleshooting in production.

## 1. High-Level Model: From HTTP Request to Machine Resources

A typical microservices system:

~~~text
Client
  |
  v
Ingress / API Gateway
  |
  +----> Order Service (Deployment; multiple Pods)
  |          |
  |          +----> PostgreSQL
  |          +----> Payment Service
  |          +----> Broker
  |
  +----> Catalog Service (Deployment; multiple Pods)
                 |
                 +----> Cache / Search

Kubernetes cluster
  |
  +-- Node A: gateway Pod, order Pod, catalog Pod
  +-- Node B: order Pod, payment Pod
  +-- Node C: catalog Pod, worker Pod
~~~

Each Pod can contain an application container plus one or more auxiliary containers such as proxies or sidecars. Pod sizing must account for **every participating container**, not just the main Java process.

There are three distinct layers:

1. **Kubernetes scheduler:** Uses requests and other constraints to decide which node can host a Pod.
2. **Kubelet + container runtime + kernel:** Uses cgroups and resource policies to enforce limits, collect metrics, and react to node pressure.
3. **Application inside the container:** The JVM, thread pools, connection pools, caches, and request handlers determine actual resource demand.

Kubernetes does not inherently know how much heap, how many threads, or how many connections an order request requires. Architects must measure and declare appropriate resources, then validate them under realistic load.

## 2. Requests and Limits: Precise Distinctions

Two common resource fields on a container:

~~~yaml
resources:
  requests:
    cpu: "250m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
~~~

For this container:

- **CPU request = 250m:** The scheduler accounts for 0.25 CPU; under CPU contention, requests also influence CPU share weights depending on kernel/runtime mechanics.
- **CPU limit = 1:** Caps CPU consumption via CPU time quotas, equivalent to roughly one CPU core on average per quota period. During traffic bursts, the container may experience throttling.
- **Memory request = 512Mi:** The scheduler accounts for roughly 512 MiB when selecting a node. This does not preallocate 512 MiB of physical RAM to the app.
- **Memory limit = 1Gi:** Enforces a ~1 GiB memory cap via kernel/cgroup memory accounting. If memory usage exceeds the cap and cannot be reclaimed, the process may be OOM-killed.

| Property | Scheduling Impact | Primary Runtime Mechanism | When Insufficient |
| --- | --- | --- | --- |
| CPU request | Yes | Share weight during CPU contention | Can run slowly under contention |
| CPU limit | Usually does not directly dictate placement | CFS quota / CPU bandwidth control depending on environment | CPU throttling; usually not killed for hitting CPU limit |
| Memory request | Yes | Baseline for memory pressure and eviction policies | Subject to eviction evaluation when node runs low on RAM |
| Memory limit | Does not replace memory request for node sizing | Memory cgroup constraint | Can be OOMKilled if additional memory cannot be allocated |

**A request is not an absolute guarantee of latency or idle CPU availability at all times.** It is an input to scheduling and resource-sharing policy. If multiple Pods on a node burst past their requests simultaneously, they still compete heavily.

**A limit is not a target utilization.** Frequently hitting the CPU limit suggests revising sizing or concurrency; memory hovering near its limit suggests reducing footprint, fixing memory leaks, or increasing the budget.

## 3. Reading CPU and Memory Units

### 3.1. CPU: Cores and Millicores

Kubernetes expresses CPU in units equivalent to core counts:

| Value | Meaning |
| --- | --- |
| 100m | 0.1 CPU |
| 250m | 0.25 CPU |
| 500m | 0.5 CPU |
| 1000m or 1 | 1 CPU |
| 2000m or 2 | 2 CPUs |

The **m** stands for milli, meaning one thousandth of a CPU. A 500m CPU request does not mean the kernel pins the container to a dedicated half physical core; it is a declaration for scheduling and sharing. Containers may run across multiple cores depending on environment CPU affinity and throttling policies.

Across different node types, one logical "CPU core" does not necessarily deliver identical absolute performance; CPU generation, clock speed, NUMA topology, and node load all affect latency.

### 3.2. Memory: MiB, GiB, and Notation

| Value | Scale |
| --- | --- |
| 128Mi | 128 mebibytes |
| 512Mi | 512 MiB |
| 1024Mi | 1 GiB |
| 1Gi | 1 gibibyte |
| 2Gi | 2 GiB |

**Mi/Gi** are base-1024 units: 1 GiB = 1024 MiB = 1,073,741,824 bytes. **M/G** are base-1000 units and are not identical. Note especially that lowercase **m** means millicores for CPU; specifying memory with `m` yields a vastly different value than intended.

Adopt readable conventions such as `100m/250m/500m/1` for CPU and `256Mi/512Mi/1Gi/2Gi` for memory, and inspect the actual applied YAML.

## 4. How Does the Scheduler Use Requests to Place Pods?

When a Pod is created, the scheduler evaluates CPU/memory **requests** alongside node selectors, affinity, taints/tolerations, topology constraints, and other rules. A node is eligible if its scheduler-tracked allocatable resources can satisfy the Pod's requests.

Illustrative example:

~~~text
Node allocatable:
  CPU:       4 cores
  Memory:    8 GiB

Existing Pods' allocated requests:
  CPU:       3.2 cores
  Memory:    6 GiB

New Pod requests:
  CPU:       1 core
  Memory:    1 GiB

Remaining CPU for requests = 0.8 cores < 1 core
=> New Pod may remain Pending/Unschedulable on this node
   even if actual observed CPU usage is very low.
~~~

Crucially, **node allocatable** is less than total physical CPU/RAM. A portion is reserved for the OS, kubelet, container runtime, and node-level eviction thresholds. Total requests are compared against allocatable capacity and other scheduling rules.

If a Pod is Pending due to `Insufficient cpu` or `Insufficient memory`, increasing container limits will not help the scheduler place it. You must examine requests, node capacity, node autoscaling, or workload distribution. If no compatible node has sufficient resources, the Pod waits.

### 4.1. What Is Overcommit?

Kubernetes typically allows the sum of **limits** on a node to exceed node allocatable capacity, since not all containers hit their limits simultaneously. This form of overcommit is useful for variable workloads.

~~~text
Node allocatable:       8 GiB RAM
Total memory requests:  6 GiB
Total memory limits:   12 GiB
~~~

The node can fit these Pods based on requests, but if they approach their limits simultaneously, aggregate demand exceeds physical RAM. Under node memory pressure, kubelet and the kernel trigger memory reclaim, eviction, or OOM kills. Therefore, overcommit requires load data, safety margins, and eviction policies—not merely hoping services never peak together.

### 4.2. Multi-Container Pods

For a Pod with an application container and a sidecar, requests/limits sum across concurrently running containers. With init containers, Kubernetes computes effective resource requirements considering init phases versus steady-state containers rather than naively summing all containers across time if they do not run concurrently.

For basic sizing, if an app requests 500Mi and a sidecar requests 100Mi, the Pod needs at least ~600Mi for those concurrent containers before accounting for Pod overhead or special rules. Never size a Pod based solely on the JVM heap.

## 5. CPU Requests: Fairness Under Contention

CPU is a compressible, time-shared resource. A container with modest CPU needs may stay nearly idle, then briefly consume substantial CPU for a few milliseconds during a traffic burst before returning to idle.

Under CPU contention, requests govern the CPU share weights assigned to containers by the runtime/kernel:

~~~text
CPU-saturated node

Service A requests 500m
Service B requests 250m

When both workloads compete for CPU,
Service A receives a higher CPU share weight than B.
This illustrates the principle, not a guaranteed exact
CPU ratio or absolute response time.
~~~

Setting CPU requests too low can expose a service to severe latency degradation when neighboring workloads spike. Setting CPU requests too high makes scheduling harder and lowers node utilization density.

For latency-sensitive HTTP services, measure not only average CPU usage but also burst demand, p95/p99 latency, executor queues, CPU throttling, and co-located noisy neighbors.

## 6. CPU Limits and Throttling

In typical Kubernetes setups using Linux cgroups, a **CPU limit** is enforced via periodic CPU time quotas. Once a container consumes its quota for the current period, the kernel can pause its CPU execution until the next period begins. This is **CPU throttling**.

Suppose a JVM runs multiple threads concurrently:

~~~text
CPU limit: 500m (0.5 CPU average)

During a traffic spike:
  Multiple requests arrive simultaneously
  JVM thread pool + GC need CPU
  Threads exhaust quota early in the period
  => threads wait until the next quota period

Consequences:
  Throughput is capped
  p95/p99 latency rises
  Upstream timeouts may occur
~~~

Hitting a CPU limit **typically does not kill the process** like memory OOM does. The service stays alive and readiness may keep returning OK, while slow responses cause user timeouts. Poorly tuned liveness probes can worsen the incident if probes time out under throttling.

Metrics to check during investigation:

- Per-container/Pod CPU usage vs. requests and limits.
- CPU throttled time and throttled periods from cgroup or monitoring metrics.
- Per-endpoint latency and timeout rates.
- Runnable thread count, GC pauses, queue depth, and connection wait times.
- Correlation with rollouts, traffic spikes, or limit changes.

**Do not draw conclusions from a single throttled-periods metric alone:** correlate throttled duration, CPU utilization, actual latency, and traffic load. Short-burst workloads may report nonzero throttling without meaningfully impacting SLOs.

### 6.1. When Should You Set a CPU Limit?

This depends on platform policy, workload type, and resource isolation goals:

- CPU limits prevent one container from consuming CPU far beyond its budget, protecting node fairness.
- Overly tight limits can inflate tail latency, especially in multi-threaded JVMs or during GC.
- Some platforms consider omitting CPU limits on latency-critical services while still enforcing CPU requests, namespace quotas, and load controls. This requires cluster policy approval and usage monitoring.
- For batch workers, CPU limits are useful when slower completion is acceptable to shield neighboring services.

There is no single universal CPU limit rule for every microservice. Measure under load and align with multi-tenant policies.

## 7. Memory Requests and Limits: Different Properties from CPU

Memory is non-compressible in the same immediate way as CPU time. Once a program allocates memory, the runtime must retain live data, free it, or face memory pressure.

**Memory requests** drive scheduling and resource management policies; **memory limits** set the enforcement ceiling for the container. A container requesting 512Mi with a 1Gi limit can use above 512Mi when the node has spare capacity. However, if cgroup-accounted memory hits the limit and cannot be reclaimed, the kernel may kill the process.

Example:

~~~text
Order Service:
  Memory request = 512Mi
  Memory limit   = 1Gi

RSS/cgroup memory grows due to:
  Java heap
  Direct ByteBuffers
  Metaspace, Code Cache
  Thread stacks
  Native allocations
  Accounted mapped files / page cache
  Other runtime structures

If total cgroup-charged memory exceeds the limit
and reclaim is insufficient:
  => OOM kill may occur.
~~~

**A memory request is not a simple soft limit** and does not guarantee a process exclusive physical RAM. Memory limits, node pressure, Pod priority, QoS class, and reclaim/eviction mechanics interact to determine outcomes.

### 7.1. Container `OOMKilled` vs. Java `OutOfMemoryError`

These two symptoms may relate, but are not synonymous:

**Java `OutOfMemoryError`:** The JVM detects it cannot satisfy an allocation within a JVM region or constraint—such as `Java heap space` or `unable to create native thread`. The process may continue or exit depending on the error and JVM flags.

**Container `OOMKilled`:** The kernel/cgroup kills the process due to memory limits or system-wide memory pressure; Kubernetes may report `OOMKilled` as the last termination reason. The JVM often lacks time to write a heap dump or stack trace because it is terminated at the OS level.

Exit code 137 usually corresponds to SIGKILL and frequently accompanies OOM kills, yet **exit code 137 alone is not conclusive proof**. Combine termination reason, Kubernetes events, cgroup/node metrics, and timestamps.

### 7.2. Eviction Due to Node Pressure

If a node runs short of RAM, kubelet may evict Pods to restore node health. This differs from an individual container exceeding its own memory limit.

Distinguish clearly:

- **`OOMKilled`:** Typically indicates a process/container killed by the kernel due to memory limits or OOM pressure.
- **`Evicted`:** The Pod was removed from the node by kubelet due to node resource pressure (e.g., memory pressure) per eviction policy.
- **`Unschedulable`/`Pending`:** The Pod has not been placed on a node because requests or constraints cannot be satisfied.
- **`CrashLoopBackOff`:** Repeated startup failures; inspect the underlying termination reason.

Do not lump all of these under "out of RAM"—each has distinct causes and remediations.

## 8. QoS Classes: Guaranteed, Burstable, and BestEffort

Kubernetes classifies Pods into **Quality of Service (QoS)** classes based on CPU and memory requests and limits:

| QoS | General Condition | Operational Meaning |
| --- | --- | --- |
| Guaranteed | Every relevant container specifies CPU and memory requests and limits, with each request equal to its limit | Relatively higher protection priority in certain resource-pressure eviction decisions |
| Burstable | Some requests/limits are set, but Guaranteed criteria are not met | Allows flexible bursting; usage above requests can affect eviction under node pressure |
| BestEffort | No CPU or memory requests or limits specified | Most vulnerable when nodes experience resource scarcity |

QoS is not an absolute contract ensuring a Guaranteed Pod can never be OOM-killed or evicted. A Guaranteed container can still exceed its own memory limit, and nodes can hit other constraints or conditions.

Eviction selection also considers Pod priority, actual usage relative to requests, current pressure type, and cluster policies. Do not treat QoS as an immutable universal ordering.

**Note on defaulting:** Under some setups, if you specify a limit without a request, Kubernetes or admission webhooks (e.g., `LimitRange`) may default the request to match the limit. Consequently, actual QoS and scheduling can differ from assumptions made from the raw YAML. Explicitly declare requests and limits as intended and verify the post-admission PodSpec when needed.

## 9. Deployment Example for Java / Spring Boot

This is an illustrative Deployment configuration for Order Service running Java 21 / Spring Boot. The CPU and memory values **are not default production recommendations**; measure under real load and environments.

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
        - name: order-service
          image: registry.example.com/order-service:1.4.2
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          env:
            - name: JAVA_TOOL_OPTIONS
              value: >-
                -XX:MaxRAMPercentage=60.0
                -XX:InitialRAMPercentage=25.0
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
~~~

Key points to understand:

1. **Three replicas** help distribute load and improve availability, provided each replica can schedule across nodes with suitable topology constraints.
2. A 250m CPU request drives scheduling and share weighting; a CPU limit of `1` may cap CPU bursts.
3. The 1Gi memory limit must cover **the entire JVM process footprint and all cgroup-charged memory**, not just Java heap.
4. `JAVA_TOOL_OPTIONS` sets heap bounds as percentages of container memory visible to the JVM. `60%` is purely illustrative to reserve headroom for native memory and other regions; measure before finalizing.
5. Startup/readiness/liveness probes are only valid if the application exposes the corresponding Spring Boot Actuator health probes.
6. With multiple containers or sidecars, declare resources for **every container** and evaluate total Pod demand.
7. For slow-starting services, `startupProbe` prevents premature liveness restarts; probes do not replace proper CPU/RAM sizing.

Never point liveness at an endpoint that checks every downstream dependency; when a database slows down, all Pods may restart simultaneously and cascade the outage.

## 10. Java Heap Is Not Total Container Memory

This is a frequent cause of `OOMKilled` in Java microservices.

JVM memory spans several regions:

| Component | Examples | Fully Included in `-Xmx`? |
| --- | --- | --- |
| Java heap | Objects, in-heap caches, request data | Yes |
| Metaspace | Class metadata | No |
| Code cache | JIT-compiled code | No |
| Thread stacks | Worker/application thread stacks | No |
| Direct/off-heap buffers | NIO, Netty, certain drivers/clients | No |
| Native libraries | SSL, compression, JNI, native allocators | No |
| GC/native bookkeeping | Runtime structures | No |
| Memory-mapped files/page cache | Portion of cgroup-charged memory depending on kernel/cgroup | No |

Suppose the memory limit is 1Gi. Setting `-Xmx1g` leaves no room for off-heap JVM memory, putting the container at high risk of `OOMKilled`. Even when the heap is not full, surging off-heap allocations can trigger an OOM kill.

An illustrative memory budget:

~~~text
Container memory limit:          1024 MiB
Max Java heap:                    600 MiB
Metaspace + code cache:           130 MiB
Threads + native + direct:        190 MiB
Buffer for spikes / overhead:     104 MiB
                                ----------
Total illustrative budget:       1024 MiB
~~~

These numbers only illustrate how components add up—not a universal formula. Different workloads allocate differently: WebFlux/Netty uses direct buffers, MVC uses many thread stacks, batch jobs allocate large objects, Jackson creates temporary buffers, and JDBC pools retain buffers and connections.

### 10.1. JVM Container Awareness

Modern JDK releases, including Java 21, detect container limits in supported environments and cgroup setups. Still, **verify actual runtime behavior** rather than assuming a JDK upgrade fixes all heap or worker-thread settings.

Commonly used options:

- **`-Xmx` / `-Xms`:** Set absolute maximum and initial heap sizes.
- **`-XX:MaxRAMPercentage`:** Computes max heap as a percentage of the memory budget detected by the JVM.
- **`-XX:InitialRAMPercentage`:** Adjusts initial heap size when using percentage mode.
- **`-XX:ActiveProcessorCount`:** Overrides the logical CPU count detected by the JVM in specific, measured scenarios.

Avoid combining conflicting options and guessing precedence. Confirm effective JVM flags using diagnostic commands in test or authorized production environments.

Example command in a Java container:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

To inspect native memory, consider **Native Memory Tracking (NMT)** and `jcmd` in appropriate environments, keeping in mind that NMT adds overhead and does not track every native allocation from third-party libraries. Heap dumps can also contain sensitive data, so enforce strict storage and cleanup controls.

### 10.2. Thread and Connection Pools Impact RAM and CPU

Increasing thread pool sizes "to go faster" does not automatically increase throughput. Every thread consumes stack memory and overhead; too many runnable threads increase context switching and CPU contention.

Suppose Order Service has:

~~~text
HTTP worker threads:       200
Database pool:              50
Background consumers:       32
CPU request:              250m
CPU limit:                  1
Memory limit:             1Gi
~~~

This setup can spawn hundreds of tasks competing for a single CPU core and driving high allocations while the DB pool becomes the bottleneck. You cannot validate safety from average CPU utilization alone.

Coordinate request concurrency limits, thread pools, connection pools, queue lengths, retries, and downstream limits. Scaling out Pods also increases **total database connections**; if HPA adds replicas without accounting for the DB connection budget, the bottleneck shifts from CPU to the database.

## 11. Setting Requests Based on Usage Data

Start by profiling a service under representative load:

- CPU usage over time: idle, normal, peak hours, batch jobs, deployment/startup.
- Memory working set, RSS/cgroup usage, heap used/committed, GC, off-heap, thread counts.
- Request rate, concurrency, throughput, p50/p95/p99 latency, error/timeout rates.
- CPU throttling, restarts/OOMs, connection pool queues, consumer lag.
- Variance across releases, payload sizes, tenants, and traffic patterns.

**Do not set requests using full-day average CPU while ignoring latency sensitivity.** A service might stay idle 90% of the time yet require short bursts to meet SLOs.

A systematic sizing workflow:

1. Define SLO targets and expected load for **a single replica**.
2. Run load tests including steady load, spikes, large payloads, and soak periods long enough to observe GC/memory stabilization.
3. Measure container, Pod, and application metrics rather than reading only node dashboards.
4. Choose a CPU request that enables reliable scheduling and curbs contention at target load.
5. Choose a memory request based on sustainable footprint and safety margin against node pressure.
6. Choose a memory limit with sufficient headroom above real peak, balancing node protection and cost.
7. Decide on CPU limits based on cluster policy and measured throttling impact.
8. Revalidate when enabling HPA, increasing Pod density, or updating the JVM/workload.

Requests represent a capacity commitment at the scheduler level, so avoid setting them artificially low to "pack more Pods" while expecting uncontended-node SLOs.

## 12. Sizing Example from Load and Replica Budgets

Suppose Order Service has these targets:

~~~text
Expected peak traffic:         600 requests/second
Initial replica count:           6
Average traffic/replica:       100 requests/second
Example SLO: p95 < 300 ms
~~~

A load test reveals:

| Load / Replica | Avg CPU | Memory Working Set | p95 Latency | Conclusion |
| --- | ---: | ---: | ---: | --- |
| 40 req/s | 180m | 340Mi | 90 ms | Headroom available |
| 80 req/s | 420m | 470Mi | 160 ms | Within SLO |
| 100 req/s | 620m | 560Mi | 250 ms | Approaching threshold |
| 125 req/s | 900m | 650Mi | 520 ms | Violates SLO |

These figures are **purely illustrative** to demonstrate the reasoning.

If targeting 100 req/s per replica, setting a 100m CPU request simply because idle usage is low is unfounded—consider scheduling when multiple Pods hit load together. A 600Mi memory limit is also too close to the 560Mi working set measured at 100 req/s and risks OOM when traffic or request payloads fluctuate. Requests and limits must be chosen alongside HPA thresholds, minimum replicas, headroom, and cost.

A simple estimation formula:

~~~text
Traffic per replica ≈ Total service traffic / Effective replicas

Replicas needed for throughput:
  ceil(Peak traffic / Sustainable throughput per replica)

Add headroom for:
  - Unready Pods
  - Pods being replaced during rollouts
  - Node loss / eviction
  - Uneven traffic distribution
  - Dependency load
~~~

The formula alone does not guarantee latency: measured throughput must stay inside the SLO-compliant zone, and database, network, lock, or broker bottlenecks can prevent linear horizontal scaling.

## 13. How Horizontal Pod Autoscaler (HPA) Uses Requests

**HPA** adjusts replica counts from metrics. For CPU utilization, the percentage is typically computed as **CPU usage divided by CPU request**, not CPU limit.

Example:

~~~text
CPU request / Pod: 500m
Average CPU usage: 300m

Utilization vs. request = 300 / 500 = 60%
~~~

If the HPA `targetAverageUtilization` is 70%, this state alone will not necessarily trigger a scale-up on that CPU metric. If usage climbs to 450m, utilization reaches 90% and HPA may request more replicas, subject to tolerance, stabilization windows, scaling policies, and HPA conditions.

Illustrative HPA configuration:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-service
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-service
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
~~~

This requires a working metrics pipeline (e.g., `metrics-server` for resource metrics), matching Deployment selectors/replicas, and valid CPU requests. If any Pods or containers lack CPU requests, CPU utilization calculations may break or fail to reflect the desired metric. Explicitly declare requests on measured containers.

### 13.1. Misconfigured CPU Requests Distort HPA Behavior

Suppose a service consumes a constant 300m CPU:

| CPU Request | Observed HPA CPU Utilization |
| --- | ---: |
| 200m | 150% |
| 500m | 60% |
| 1000m | 30% |

Actual CPU usage is identical, yet the utilization percentage differs drastically. Setting the request too low can cause HPA to over-scale; setting it too high can make HPA sluggish. Changing a CPU request simultaneously alters the **meaning of autoscaling thresholds**, so re-benchmark HPA after every request adjustment.

### 13.2. HPA Is Not Enough for Every Workload

Low CPU does not mean a service is unblocked:

- Consumers waiting on a message broker with high queue lag.
- HTTP services waiting on DB connections: low CPU, high latency.
- I/O-bound tasks with thousands of requests stalled on network calls.
- Downstream resource caps where adding replicas only generates more connections and retries.
- Memory growth from leaks: horizontal scaling masks symptoms without fixing the leak.

For event-driven workers, scale on queue depth, consumer lag, or arrival rate using appropriate metrics. For HTTP, consider request concurrency and latency alongside upstream/downstream limits. HPA executes formulas strictly against **the chosen signal**; it cannot infer business demand on its own.

## 14. Vertical Scaling, VPA, and Node Autoscaling

There are three levels of capacity adjustment:

1. **Container tuning:** Adjusting requests/limits, JVM heap, pools, and concurrency.
2. **Horizontal Pod Autoscaler:** Scaling Pod replica counts up or down.
3. **Node/cluster autoscaler:** Adding or removing nodes to fit Pods.

**Vertical Pod Autoscaler (VPA)** recommends or updates resource requests depending on deployment mode; whether changes cause Pod restarts or in-place resizing depends on environment and Kubernetes capabilities. Avoid letting VPA and HPA simultaneously control CPU utilization without careful design, as each modifies the other's input signal.

A node autoscaler helps when Pods are **unschedulable** due to insufficient resources, provided node pools, cloud quotas, and scaling headroom allow it. It does not solve CPU throttling when Pods are already scheduled but per-Pod CPU limits are too tight.

An example sequence:

~~~text
Traffic rises
  -> HPA requests 10 Pods instead of 6
  -> Scheduler lacks allocatable CPU/memory
  -> New Pods enter Pending
  -> Node autoscaler provisions new nodes if eligible
  -> New Pods schedule and become Ready
  -> Traffic shifts to new replicas
~~~

This entire chain incurs latency. Thus `minReplicas`, startup time, `PodDisruptionBudget`, readiness, and headroom—not just HPA `maxReplicas`—govern spike resilience.

## 15. LimitRange, ResourceQuota, and Namespace Policies

In multi-team clusters, an unbounded container can monopolize node resources, while a workload with oversized requests can exhaust a namespace's budget.

Two common governance controls:

**LimitRange:** Sets `default`, `defaultRequest`, `min`/`max`, or limit-to-request ratios for containers/Pods in a namespace, depending on type and config. It injects defaults when Pods omit resource declarations.

**ResourceQuota:** Caps aggregate requests/limits, Pod/object counts, or other resources within a namespace.

Illustrative `LimitRange`:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: service-defaults
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "256Mi"
      default:
        cpu: "1"
        memory: "1Gi"
      min:
        cpu: "50m"
        memory: "128Mi"
      max:
        cpu: "2"
        memory: "4Gi"
~~~

This is an example policy, not a universal namespace default. For Pods without resource specs, admission can inject defaults that alter scheduling and QoS; inspect the admitted manifest.

Example namespace total quota:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
spec:
  hard:
    requests.cpu: "12"
    requests.memory: "24Gi"
    limits.cpu: "24"
    limits.memory: "48Gi"
    pods: "60"
~~~

Quotas govern allocation capacity, not immediate physical RAM/CPU reservation for running apps. Once a quota is exhausted, new Pods are rejected at admission even if nodes have free space.

## 16. Microservice Resources Extend Beyond CPU and RAM

CPU and memory are vital, yet other limits can also cause outages:

- **Ephemeral storage:** Log files, temporary caches, downloads, container writable layers; configure separate requests/limits when needed.
- **Network bandwidth and connection counts:** Governed by plugins, nodes, Services, and gateways—not by CPU/memory requests.
- **File descriptors:** Open sockets/connections and files.
- **Threads/executors and DB pools:** Finite pools that can saturate even while CPU sits idle.
- **Broker consumer concurrency, partitions, and queues:** Dictate asynchronous processing throughput.
- **GPUs/extended resources:** Require corresponding resource declarations when used.
- **Pod overhead, daemon/system reservations:** Affect node allocatable capacity and Pod density.

If a service times out due to DB connection exhaustion, raising the memory limit will not fix it. Diagnose the true bottleneck and adjust the right knob.

## 17. Probes and Lifecycle Ties to Sizing

Kubernetes supports three probes:

| Probe | Question | Effect |
| --- | --- | --- |
| Startup | Has the app finished initializing enough to begin regular checks? | Delays liveness/readiness during startup |
| Readiness | Is the Pod currently ready to receive traffic? | Pod is removed from ready endpoints if failing |
| Liveness | Is the process stuck in a state requiring a restart? | Kubelet may restart the container |

CPU throttling can slow health responses, and long GC pauses can cause probe timeouts. If liveness is overly aggressive, an overloaded service gets restarted repeatedly, pushing its traffic onto remaining Pods and amplifying the failure.

Guidelines:

1. Liveness should not depend on a flaky downstream service unless that failure truly proves the local process must restart.
2. Readiness reflects local serving capability; carefully evaluate DB/broker checks so you do not strip all endpoints simultaneously.
3. Startup probes accommodate JVM warm-up and migrations within a bounded window.
4. During rolling updates, align readiness, `maxSurge`/`maxUnavailable`, and node headroom to prevent capacity drops.
5. When a Pod enters termination, ensure graceful shutdown covers in-flight requests and active consumers.

Test probes under high load, active GC, and dependency outages. A health endpoint returning `200` does not prove a service has sufficient CPU or meets latency SLOs.

## 18. Diagnosing Pods Pending Due to Requests

Symptom: A Deployment asks for 6 replicas, yet only 4 Pods are Running and 2 are Pending.

Reference diagnostic commands:

~~~bash
kubectl get pods -n shop
kubectl describe pod order-service-xxxx -n shop
kubectl get nodes
kubectl describe node worker-node-1
kubectl top nodes
~~~

Pod, node, and namespace names are examples; substitute actual values when operating.

If events report `Insufficient cpu` or `Insufficient memory`:

- Compare the new Pod's requests and the sum of scheduler-allocated requests on nodes.
- Compare against node `Allocatable`, not just current CPU/memory usage.
- Check node affinity, tolerations, topology spread, and node pool constraints.
- Check namespace `ResourceQuota` and `LimitRange` if Pods are rejected.
- Consider adding node capacity, adjusting placement, or tuning requests based on measurements.
- Do not slash requests merely to get Pods Running at the cost of CPU starvation under contention.

A Pod requesting more than any node in its pool can provide needs a larger node type or workload redesign if it does not actually need that footprint.

## 19. Diagnosing Container `OOMKilled`

Symptom: Order Service restarts repeatedly; last termination reason shows `OOMKilled`, and latency spikes around high-load periods.

Reference commands:

~~~bash
kubectl get pods -n shop
kubectl describe pod order-service-xxxx -n shop
kubectl logs order-service-xxxx -n shop --previous
kubectl top pod order-service-xxxx -n shop --containers
~~~

`kubectl top` shows a live snapshot; **it does not replace memory history**. After a container has been killed, a snapshot may no longer reveal the pre-crash peak.

Analysis steps:

1. Record timestamps, restart counts, termination reason, exit code, and memory limit.
2. Inspect working set/RSS, cgroup usage, heap used/committed, GC, and off-heap trends leading up to the kill.
3. Identify the triggering load: large requests, growing caches, batch jobs, thread spikes, direct buffers, JSON parsing, or memory leaks.
4. Check `-Xmx`/`MaxRAMPercentage` and native memory headroom; never set heap equal to the memory limit.
5. Review liveness/restart policies and duplicate work replayed after restarts.
6. Reproduce via controlled load or soak tests before blindly raising limits.
7. If raising the memory limit is warranted, re-evaluate requests, node allocatable capacity, HPA, quotas, and cost.

If metrics show stable Java heap while container memory climbs continuously, investigate native memory, direct buffers, thread stacks, or page cache rather than tuning only `-Xmx`.

**Never keep raising limits indefinitely to mask a memory leak.** More RAM only delays the crash while wasting resources and leaving the root cause unfixed.

## 20. Diagnosing CPU Throttling and Tail Latency

Symptom: Requests per second rise slightly, average CPU stays well below one core, yet p99 latency jumps sharply and throttling dashboards show frequent CPU quota enforcement.

Investigation steps:

1. Inspect CPU request, CPU limit, usage, and throttled time/periods during the incident window.
2. Compare latency at identical request rates and concurrency before and after limit changes.
3. Check whether HPA has scaled, whether enough replicas are Ready, and whether nodes face CPU contention.
4. Distinguish genuine CPU starvation from DB/network/lock waits or GC pauses.
5. If the CPU limit is the bottleneck, test raising or removing the limit per policy in a controlled benchmark environment.
6. If the application itself consumes excessive CPU, profile it and optimize algorithms, serialization, caching, or concurrency.
7. Monitor post-change metrics: latency, throughput, CPU, throttling, node saturation, and cost.

A service using 400m CPU against a 500m limit can still throttle heavily during sub-second bursts; minute-level averages hide sub-period quota behavior.

## 21. Rolling Deployments and Resource Budgets

When deploying a new version, Kubernetes may spin up extra Pods before terminating old ones. This preserves availability but requires temporary spare capacity.

Example:

~~~text
Deployment:
  replicas = 10
  maxSurge = 2
  maxUnavailable = 0

During rollout, temporarily required:
  12 Pods running or starting

If each Pod requests:
  500m CPU + 1Gi memory

The 2 surge Pods alone require an extra:
  1 CPU core request + 2Gi memory request
~~~

If nodes lack room for surge Pods and cannot autoscale, rollouts stall. HPA may also scale replicas upward mid-rollout, further increasing capacity demand.

Size resources for **steady state, deploy surge, single-node loss, autoscaling spikes, and failover**. Capacity that barely covers today's steady state may block safe deployments tomorrow.

## 22. Impact on Microservices Reliability

Resource limits affect more than a single container. When Order Service throttles or OOMs:

~~~text
Order Service overloaded
      |
      v
Request timeouts
      |
      v
Gateway or client retries
      |
      v
Increased traffic hits Order Service
      |
      v
Higher CPU / memory / DB connection contention
      |
      v
Failures cascade to Payment, Inventory, or database
~~~

To prevent amplification:

- Enforce appropriate inter-service **timeouts and deadlines**.
- Use **bounded retries** solely for safe/idempotent operations.
- Apply **circuit breakers, bulkheads, rate limits, and load shedding** around dependencies.
- Set **concurrency limits** on both apps and consumers.
- Use **backpressure** or bounded queues instead of accepting unbounded work.
- Configure **HPA** on valid demand signals backed by node capacity.
- Use **readiness** so traffic only reaches capable Pods.
- Alert on **user-facing SLOs**, not merely `Running` status.

Good resource configuration works alongside fault-tolerant design. Tuning CPU limits alone will not cure a retry storm.

## 23. Optimizing Cluster Cost and Efficiency

Requests drive Pod density, required node count, and reserved slack. Limits govern burst headroom and isolation.

Three sizing pitfalls to avoid:

**Overprovisioning:** Every Pod requests 4 CPUs and 8Gi when typical usage is 100m and 400Mi. The scheduler provisions excessive nodes whose allocated capacity sits mostly idle.

**Underprovisioning:** Every Pod requests 50m and 128Mi while load reaches 700m and 700Mi. The scheduler packs too many Pods onto one node, triggering CPU contention and memory pressure.

**Overly tight limits:** Memory limits set right at normal usage or CPU limits below the burst needed to hit SLOs. Users experience high latency or container kills even while spare capacity exists elsewhere.

Optimize for **cost per SLO-compliant request or completed transaction**, not average CPU utilization alone. Lowering requests may shrink node bills while increasing timeouts, retries, and failed transactions. Adding replicas may cut latency while inflating database and connection overhead.

## 24. Practical Rules for Java 21 / Spring Boot

### 24.1. Leave Headroom in the Heap Budget

With a 1Gi memory limit, `MaxRAMPercentage=60.0` is a reasonable starting point for testing; verify actual heap, native memory, GC, and peak RSS. Apps heavy on Netty direct buffers or large thread pools may require a lower ratio.

### 24.2. Measure GC Before Tuning

Frequent GC can stem from an undersized heap, high allocation rates, long-lived objects, or CPU starvation. Growing the heap can reduce GC frequency at the cost of a larger memory footprint and higher infrastructure spend without always improving latency.

### 24.3. Bound Concurrency to Match Resources

Do not configure thousands of HTTP threads on a container with tiny CPU requests and memory limits and expect stable latency. Even in reactive apps, fewer threads do not automatically mean low memory if thousands of in-flight tasks and buffers accumulate.

### 24.4. Measure Off-Heap and Library Footprints

Drivers, gRPC, Netty, compression, TLS, and JNI can consume substantial native memory. When a heap dump fails to explain total memory usage, examine container metrics and native memory tracking rather than blaming "inaccurate Kubernetes reporting."

### 24.5. Verify Runtime Resource Awareness

JDK version, cgroup v1/v2, container runtime, and CPU configuration affect how the JVM detects CPU counts and RAM limits. Measure inside the target runtime environment; never benchmark on a local laptop host and apply those figures blindly to Kubernetes.

### 24.6. Plan for OOM Behavior

When a process is OOMKilled, writing a heap dump to local ephemeral storage can fail or exacerbate storage pressure. Establish clear diagnostic data, security, and storage policies. In production incidents, prioritize existing telemetry, safe sampling/profiling, and isolated reproduction environments.

## 25. Resource Requests and Limits for Message Workers

Message consumers have different load profiles from HTTP request services:

- Consumers often process messages in batches.
- Throughput depends on partition/queue counts, prefetch, concurrency, and downstream systems.
- A single oversized message can cause a sharp memory spike.
- Queue lag can climb while CPU remains low if workers block on DB or API calls.
- Over-scaling replicas can trigger lock contention, DB connection exhaustion, or partition contention.

Example event-processing worker:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "2"
    memory: "1536Mi"
~~~

These numbers are illustrative. Measure messages/sec, p95 processing time, peak heap/off-heap per message, in-flight message counts, consumer lag, retries, DLQ rates, and total connections. If a workload can tolerate slower execution without missing SLOs, modest CPU throttling may be acceptable; if queues must drain rapidly, limits and concurrency must align.

Never increase consumer concurrency solely because messages remain in the broker; verify downstream resource capacity and tolerance first.

## 26. When Changing Requests or Limits

Modifying resources can trigger PodSpec changes and rollouts or environment-specific resize workflows. Never assume changes apply instantaneously to live processes. When deploying via GitOps/Helm, confirm the updated config **was actually applied** and running/new Pods carry the expected requests/limits.

Change checklist:

1. Document the symptoms, affected SLOs, and metric evidence.
2. State the proposed values and hypothesis (e.g., raise requests to curb contention, raise memory limit for headroom, or cap concurrency instead of adding CPU).
3. Verify `ResourceQuota`, `LimitRange`, node allocatable capacity, HPA thresholds, and replica counts.
4. Check JVM heap/off-heap settings and sidecar containers.
5. Run representative load tests and observe partial rollouts.
6. Roll out safely while watching Pending status, Readiness, OOMs, throttling, and latency.
7. Record before/after values, author, and rationale.
8. Observe across several load cycles, then update baselines, alerts, and cost budgets.

For major changes, canary a subset of Pods to compare cohorts under identical load and config. Keep in mind that load balancing is rarely uniform across Pods, so compare per-cohort metrics normalized by actual request rate and concurrency.

## 27. Case Study: CPU Throttling or OOM?

A Java 21 Order Service runs 4 replicas on Kubernetes:

~~~yaml
resources:
  requests:
    cpu: "100m"
    memory: "256Mi"
  limits:
    cpu: "500m"
    memory: "768Mi"
~~~

During peak hours:

- Average CPU usage is ~440m per Pod.
- p99 latency jumps from 250 ms to 1.8 s.
- CPU throttled time spikes sharply.
- Memory working set climbs from 420Mi to 700Mi.
- One Pod restarts with reason `OOMKilled`.
- CPU-based HPA scales replicas to 8, yet two Pods remain Pending because nodes lack allocatable memory requests under current constraints.
- Database connections near exhaustion after replicas scale up.

**Questions:**

1. Why can throttling and p99 spikes occur even while average CPU usage is below 500m?
2. Does the 256Mi memory request protect the Pod from `OOMKilled` at the 768Mi limit?
3. Does HPA compute CPU utilization against 100m or 500m?
4. Why did HPA request more replicas yet some Pods failed to reach Running?
5. How can adding replicas worsen database issues?
6. Which metrics and commands should you inspect before raising CPU or memory?
7. If max JVM heap is already 700Mi, should the 768Mi memory limit be kept?

**Solution guide:**

- Quota-based CPU limits throttle short bursts even when longer-term averages stay below the limit; correlate throttled time with latency.
- Memory requests govern scheduling; they do not prevent OOM kills at the memory limit.
- HPA CPU utilization uses the 100m request as its denominator, making 440m usage equal ~440% utilization in this example.
- Pods stay Pending due to insufficient scheduler-allocatable capacity, which HPA replica increases cannot solve on their own.
- More Pods multiply total DB connections; check connection budgets and pool sizing.
- Inspect `kubectl describe`, `logs --previous`, CPU/memory history, JVM heap/off-heap, cgroup metrics, HPA status, and node allocatable capacity.
- Heap near the limit leaves insufficient headroom for native memory; re-measure settings and adjust the heap/limit budget.

No single edit fixes every symptom. Address Pod sizing, replica count, DB connections, concurrency, CPU quota, and memory growth drivers together.

## 28. Common Design Mistakes

**"Low requests save CPU."** Low requests mainly let the scheduler pack more Pods and lower share weights; they do not reduce the CPU cycles your code actually needs.

**"A high limit means the scheduler reserves that capacity."** The scheduler evaluates requests when placing Pods; high limits do not create corresponding node capacity.

**"A 512Mi memory request prevents the Pod from using more than 512Mi."** If the limit is higher and the node has capacity, the container can exceed its request.

**"Hitting the CPU limit causes `OOMKilled`."** CPU and memory use different enforcement mechanisms; CPU hits trigger throttling, while memory exhaustion triggers OOM kills.

**"Setting `-Xmx` equal to the memory limit is optimal."** The JVM still needs native memory, thread stacks, metaspace, and runtime overhead.

**"Pod Running means the system has enough resources."** A Running Pod can still suffer CPU throttling, high latency, pool exhaustion, or imminent OOM.

**"HPA uses the CPU limit as its denominator."** HPA CPU utilization targets normally divide by the CPU request.

**"Adding replicas scales throughput infinitely."** Databases, networks, brokers, locks, and quotas become bottlenecks; workloads rarely scale linearly forever.

**"Guaranteed QoS means a Pod can never be killed."** Guaranteed improves certain eviction priorities, but does not disable memory limits or protect against app bugs.

**"Low average CPU charts mean there is no problem."** Bursts, throttling, p99 latency, and contention on other resources are hidden in averages.

**"On `OOMKilled`, immediately double RAM."** Distinguish memory leaks, off-heap growth, JVM tuning, oversized payloads, and node pressure; raising limits does not fix root causes.

**"Changing resources has no side effects elsewhere."** Changing requests alters scheduling, cost, and HPA math; changing limits impacts CPU throttling and peak memory headroom.

## 29. Adoption Workflow for a New Microservice

Before operating a containerized service, follow this sequence:

1. **Characterize the workload:** HTTP, gRPC, batch, or event consumer; what are throughput and latency SLOs?
2. **Measure a baseline:** Startup, idle, normal load, peak, and stress; collect CPU, memory, GC, threads/connections, and error rates.
3. **Set evidence-based initial requests:** Ensure the scheduler reserves capacity aligned with sustainable target load.
4. **Set policy-compliant limits:** Provide memory headroom; verify CPU limits do not break latency SLOs under load tests.
5. **Verify JVM sizing:** Ensure heap + native + direct + thread stacks fit inside the container budget.
6. **Review the full Pod:** Sidecars, init containers, Pod overhead, ephemeral storage, and lifecycle hooks.
7. **Configure probes:** Tune startup/readiness/liveness to match Java behavior and load thresholds.
8. **Configure autoscaling:** Align HPA targets, metrics, replica bounds, node capacity, and downstream budgets.
9. **Test failure modes:** Throttling, OOM, node scarcity, broker lag, GC storms, rollout surge, and single-node loss.
10. **Enable observability:** Monitor saturation, error rates, p95/p99, OOM/restarts, HPA decisions, Pending Pods, evictions, and CPU/memory trends.
11. **Roll out safely:** Verify effective runtime configuration and ensure neighboring services are not starved.
12. **Review periodically:** New features, JVM upgrades, traffic shifts, payload growth, and cost require re-sizing.

### Self-Check Questions

- Why is a 500m CPU request not the same as a 500m CPU limit?
- With a 1Gi memory limit, why can a 1Gi max Java heap trigger `OOMKilled`?
- Can a Pod stay Pending for `Insufficient memory` even when current node memory usage is low?
- Why can HPA scale differently after changing only the CPU request?
- Distinguish container `OOMKilled` from kubelet eviction due to node memory pressure.
- If a service has 200 threads, a 500m CPU limit, and a DB pool of 20, where can p99 latency bottlenecks occur?
- Why do rolling deployments require larger temporary resource budgets than steady state under certain rollout strategies?

---

**Key Takeaway:** In Kubernetes, **requests govern how workloads are accounted for during scheduling and shared under contention; limits enforce runtime boundaries**. CPU is throttled when quota runs out, while exceeding memory limits can trigger an OOM kill. For Java microservices, size based on **total memory footprint**, measured load, latency, concurrency, and autoscaling behavior. Proper sizing is proven by meeting SLOs under changing load—not merely by seeing Pods enter the `Running` state.
