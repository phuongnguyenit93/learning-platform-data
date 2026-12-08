# Choosing Virtual Machines, Containers, Managed Platforms, or Serverless

**Scope:** Service deployment in system architecture and microservices. The models compared include virtual machines (VM), containers, managed platforms (PaaS), managed Kubernetes, serverless containers, and serverless functions (Function as a Service – FaaS).

An application can work properly on a developer's machine yet fail in production because the server runs out of memory, lacks a way to scale, causes service disruption during deployment, exposes secret configurations, or lacks a recovery plan. **Choosing the application runtime model** directly impacts reliability, release velocity, cost, data safety, and operational effort.

There is no single default choice that fits every system. A Java API with steady traffic, a nightly batch job, a continuous queue consumer, and an event-driven image processor all have different characteristics. The same organization can use multiple deployment models, as long as each choice solves a specific problem and the team has the capability to operate it.

Lesson objective: understand what is managed at each layer, select a model based on workload characteristics and business requirements, quantify key trade-offs, and establish a verifiable deployment path that can evolve as the system grows.

## 1. Mental Model: An Application Runs on a Chain of Responsibilities

Every service requires underlying infrastructure layers: hardware, operating system, runtime, networking, storage, configuration, deployment scheduling, observability, and recovery. The primary difference between models is **who is responsible for those layers and where customization boundaries lie**.

~~~text
Business application + data + API contract
                 |
       Runtime / process / container
                 |
   OS + networking + storage + security
                 |
     Machines + datacenter + failure domains
                 |
     Deployment + monitoring + recovery
~~~

- **Virtual machines:** the deployer typically manages the guest OS, patches, runtime, service manager, operations, and most workload configurations; the infrastructure provider manages the physical host and hypervisor.
- **Containers:** the application is packaged together with most userspace dependencies into an image. A container still needs somewhere to run and an orchestration mechanism; **a container is a packaging format and process isolation mechanism, not a complete operational platform on its own**.
- **Managed platforms:** users submit code or an image and declare resources and policies; the platform takes over running, deployment scheduling, load balancing, or scaling depending on the service.
- **Serverless:** users focus on code/image, trigger configuration, and budgets; the provider proactively provisions execution based on an event or request model. Serverless does not mean there are no servers, nor does it guarantee zero cost at low load.

It is essential to distinguish between **packaging format** and **operational service**. An application packaged with Docker can run on a VM, on Kubernetes, on a PaaS, or on serverless containers. Two systems that both use containers can still have vastly different levels of operational responsibility.

## 2. Four Common Option Groups

| Model | Deployment Approach | Who Bears More Responsibility | Initially Suitable When |
|---|---|---|---|
| **VM / IaaS** | Install app/runtime or run containers on a VM; use systemd, load balancer, autoscaling group | Team manages OS, patches, configuration, and process lifecycle | OS control is needed, special dependencies exist, workload is steady, or migrating from legacy systems |
| **Self-managed containers** | Build images, run via Docker/Compose or a team-managed orchestrator | Team manages hosts, scheduler, networking, backups, logs, HA | Strong operational capability and high customization requirements |
| **Managed platform / PaaS / managed orchestrator** | Submit code/image + declare resources; platform operates shared layers | Provider manages more layers; team still manages app, data, and policies | Need to reduce operational overhead, speed up releases, long-running serving workloads |
| **Serverless function or serverless container** | Event-driven function or request-handling container; provisioned per platform characteristics | Provider manages compute allocation, underlying runtime, scaling | Short/event-driven tasks, spiky traffic, stateless APIs fitting service limits |

**Managed Kubernetes** is not equivalent to a simple PaaS: the provider may manage the control plane, but users still have to design Deployments, Services, ingress, RBAC, network policies, resources, rollouts, observability, and sometimes nodes. For anything labeled "managed," you must ask specifically **which components the platform actually manages**.

**Serverless containers** can run a full HTTP application and scale automatically based on requests, whereas **FaaS** executes individual handlers per event. Both options may be called serverless, yet they differ significantly in timeouts, concurrency, initialization, background work support, and pricing models.

## 3. Start from the Workload, Not from Product Names

Before picking a technology, write down the characteristics of the service.

**Workload description template:**

~~~yaml
service: checkout-api
kind: synchronous-http
runtime: java-21
traffic:
  baselineRps: 20
  peakRps: 200
  dailyPattern: business-hours
latency:
  p95TargetMs: 300
  hardDeadlineMs: 3000
availability:
  target: "per approved SLO"
state:
  requestHandling: stateless
  persistentStore: external-database
dependencies:
  - payment-api
  - message-broker
constraints:
  dataResidency: region-approved
  privateConnectivity: required
  maintenanceWindow: limited
team:
  operationalCapacity: small
~~~

These fields are descriptive examples, not a deployment manifest. You also need to examine CPU, RAM, disk I/O, network, startup time, user sessions, bursty traffic patterns, GPU/device requirements, continuous execution needs, background tasks, backup plans, and team skills.

An API serving 20 RPS where each request holds a DB connection for 5 seconds is very different from an API serving 200 RPS in 10 ms. **RPS alone is not enough to choose a platform or size resources.** You must measure sustainable throughput, concurrency, latency, memory consumption, and downstream resources.

### 3.1. Typical Workload Groups

| Workload | Characteristics to Consider | Viable Deployment Directions to Test |
|---|---|---|
| Stateless HTTP API | RPS, latency, startup, DB connections, scale-out | VM + LB, PaaS, managed container, serverless container |
| Long-lived WebSocket/streaming | Long-held connections, affinity, idle timeout, platform limits | VM, container platforms supporting long connections; verify per-service limits |
| Continuous Kafka/RabbitMQ consumer | Persistent connections, partitions, consumer groups, backpressure | VM, container service, managed Kubernetes; some compatible event-driven platforms |
| Cron or short batch job | Execution duration, schedule, retry capability, concurrency | Managed job, scheduled container, FaaS if time/resources fit |
| AI/image tasks needing GPU | GPU, execution time, disk/cache, idle wait cost | GPU VM, GPU-enabled managed job/container; specialized serverless if supported |
| State-intensive database | Durability, backup, replication, IOPS, recovery | Managed database service or specialized stateful architecture |
| Legacy/OS-dependent application | Specific kernel/packages/binaries, static IP | VM or custom image on a supported platform |
| Bursty webhook traffic | Bursts, cold starts, deadlines, idempotency | Serverless function/container or autoscaling PaaS |
| Jobs lasting minutes to hours | Execution time, retries, checkpoints | Job runner, container worker, VM; check FaaS duration caps |

You need to determine whether the workload **can be stopped and restarted at arbitrary times**. A process holding critical state in RAM or relying exclusively on local disk is very difficult to scale or migrate safely, regardless of whether it runs on a VM or Kubernetes.

## 4. VMs: High Control Paired with Operational Responsibility

Virtual machines provide a guest operating system and configurable compute resources. For example, a Spring Boot service can be installed as a JAR, run under a dedicated account, supervised by systemd, and placed behind a load balancer.

~~~text
Client
  |
Load Balancer / Reverse Proxy
  |
  +-- VM A: OS + JDK + Checkout JAR
  |
  +-- VM B: OS + JDK + Checkout JAR
  |
  +-- VM C: OS + JDK + Checkout JAR
           |
       Managed Database
~~~

**Strengths:**

- Full control over selecting the OS, native libraries, agents, permitted kernel configurations, and process management.
- Useful for systems with specialized constraints or when migrating an application originally built for traditional servers.
- Can optimize costs for steady workloads on reserved/committed instances, depending on compute purchasing models.
- Easy to attach familiar infrastructure components such as systemd, reverse proxies, log collectors, or backup agents.

**Operational Costs and Risks:**

- Must manage OS/JDK patching, library updates, VM image standardization, least-privilege accounts, and secret management.
- Must design HA, load balancing, autoscaling, failed VM replacement, backups, health checks, and monitoring.
- Resizing VMs may require replacement/restart; scaling out requires load balancing and handling session state.
- Deploying directly onto a currently serving VM can cause service interruption on restart. Zero/minimal downtime requires multiple instances and rolling or blue/green procedures.
- "Manual installation" easily causes configuration drift and makes it hard to track which version is running.

### 4.1. Example systemd Service Unit for Spring Boot

Assuming the artifact is located at **/opt/checkout/checkout.jar**, has a dedicated system user, and secret configurations are securely provisioned.

~~~ini
[Unit]
Description=Checkout Service
After=network-online.target
Wants=network-online.target

[Service]
User=checkout
Group=checkout
WorkingDirectory=/opt/checkout
EnvironmentFile=-/etc/checkout/checkout.env
ExecStart=/usr/bin/java -jar /opt/checkout/checkout.jar
Restart=on-failure
RestartSec=5
SuccessExitStatus=143
TimeoutStopSec=40

[Install]
WantedBy=multi-user.target
~~~

This example shows the OS managing the process and restarting it when the process fails. It **does not automatically guarantee** HA, resource limits, directory security, logging, firewalls, TLS, rolling deployments, or credential control. The environment file must have restricted read permissions; a secret manager or dedicated secret-injection mechanism is usually more appropriate for production.

If there is only a single VM, a host zone failure, OS patch, or restart operation can bring the entire service down. High availability must come from a multi-instance architecture, independent failure domains, and recovery testing.

### 4.2. When Are VMs Still a Reasonable Choice?

VMs remain suitable if the team already has reliable automation infrastructure, the application has specific OS requirements, traffic is relatively steady, upgrade windows are acceptable, and total cost is lower than alternatives after **factoring in operational effort**. Not every system needs a complex orchestrator.

## 5. Containers: Consistent Packaging That Still Needs an Operational Home

A container image describes the filesystem/runtime and how to launch the application. With Docker, teams can build a single image, test it in CI, and run that exact image across multiple environments.

~~~text
Source code
   |
   v
Build JAR + tests
   |
   v
Build OCI image
   |
   v
Registry (version/digest)
   |
   +-- VM running containers
   +-- PaaS platform accepting images
   +-- Managed container service
   +-- Kubernetes cluster
   +-- Serverless container platform
~~~

**Benefits:**

- Images reduce discrepancies caused by "dev machine has library A, server has library B".
- Artifacts have versions/digests and security scanning workflows.
- Easy to spin up new replicas if the application is stateless and dependencies are externally managed.
- Well-suited for CI/CD, immutable deployments, and separating build from runtime.

**Limitations:**

- A container is not a full VM; it typically shares the host kernel. Isolation depends on the runtime, user namespaces, permissions, security profiles, and host configuration.
- A uniform image does not replace networking, storage, secret distribution, LBs, autoscaling, health probes, and monitoring.
- Docker Compose can run multiple services, but on its own it does not provide all the guarantees of a multi-node orchestration environment.
- When an image is a production artifact, avoid mutable tags like `latest` in critical deployments; pin an immutable digest or version so you know the exact binary running.

### 5.1. Illustrative Dockerfile for a Java 21 Application

Suppose the pipeline has built an executable JAR named **checkout.jar** in the image build context:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
RUN groupadd --system appgroup && \
    useradd --system --gid appgroup --home-dir /app appuser

COPY --chown=appuser:appgroup checkout.jar /app/checkout.jar

USER appuser
EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/checkout.jar"]
~~~

This Dockerfile illustrates selecting a Java runtime, copying the JAR, and running as a non-root user. In production, you also need to pin base images by digest, scan for vulnerabilities, restrict filesystem permissions, drop unnecessary capabilities, configure JVM memory sizing for containers, and never bake secrets into the image.

**EXPOSE 8080** only provides metadata about the intended port; it does not publish the port to the Internet. The platform decides the actual networking, ingress, and publishing configuration.

A JVM image still has startup time and heap/thread overhead. When scaling rapidly, you must measure startup, cache effectiveness, and the number of DB connections opened by each new replica.

### 5.2. Immutable Images and Separated Configuration

Avoid building a separate image per password or per environment whenever possible. Use a single tested artifact that receives configuration through the platform's mechanisms:

~~~text
checkout-service:1.8.2 (fixed image digest)
   |
   +-- staging: staging endpoints and quotas
   +-- production: production endpoints and quotas
   |
   +-- secrets referenced by workload identity
~~~

Critical configuration should be versioned and validated; secrets require a dedicated source. For changes requiring a restart, the platform needs controlled rolling deployments. When configuration changes at runtime, the application must have a genuine hot-reload mechanism rather than assuming changing an environment variable updates a running process automatically.

## 6. Managed Platforms and PaaS: Get a Running Service, Reduce Platform Engineering Effort

A PaaS/managed application platform typically offers a contract such as "provide code or an image, declare CPU/RAM, ports, instance count, networking, and environment; the platform deploys, monitors status, and can scale." Specific services can vary significantly.

Common categories:

- **Source/buildpack-based PaaS:** accepts source code or artifacts and builds the application using supported runtimes.
- **Managed container service:** accepts an image and provides task/service scheduling, logging, networking, and configurable scaling.
- **Serverless container:** accepts an image or source and provisions instances per request/event; can scale down very low or to zero depending on service/configuration.
- **Managed Kubernetes:** the provider operates the control plane and some foundational services, while the team still owns most Kubernetes configurations and workload deployment flows.
- **Managed batch/job:** executes finite-duration jobs with retries/schedules under a dedicated contract.

Examples of technologies you may encounter in real-world environments include Google Cloud Run, Azure Container Apps, AWS App Runner, or other managed container services; Kubernetes is commonly offered via GKE, EKS, AKS, or equivalent infrastructure. Product names serve as examples of solution families, **not a guarantee of identical features**. Request duration caps, scaling rules, billing, private networking, storage, and CPU/GPU types must be verified against the specific product and configuration.

### 6.1. What the Team Must Still Manage

Even when the platform provisions machines automatically, the application team must still:

1. Write safe applications with timeouts and error handling.
2. Choose resource sizing, concurrency limits, and min/max instances.
3. Design databases, caches, queues, and network permissions.
4. Manage secrets, IAM/RBAC, and TLS for the layers they own.
5. Define appropriate readiness/liveness or health behaviors.
6. Set up alerts, SLOs, dashboards, tracing, and logs that do not leak sensitive data.
7. Test rollouts, rollbacks, and recovery when dependencies fail.
8. Monitor costs and quotas of managed services.

"Managed" means responsibilities are **shared and delineated**, not that the provider absorbs all application or data incidents.

## 7. Kubernetes: Orchestration Power and Complexity Costs

Kubernetes is a container orchestration platform. It describes **desired state**: how many Pods are needed, which images, what configurations, health checks, and networking. Controllers continuously work to reconcile actual state toward desired state.

~~~mermaid
flowchart TB
    CICD["CI/CD publishes image"] --> API["Kubernetes API"]
    API --> DEP["Deployment"]
    DEP --> P1["Pod A"]
    DEP --> P2["Pod B"]
    DEP --> P3["Pod C"]
    SVC["Service"] --> P1
    SVC --> P2
    SVC --> P3
    ING["Ingress/Gateway"] --> SVC
    HPA["Horizontal Pod Autoscaler"] --> DEP
~~~

**Kubernetes is useful when:**
- There are many services with similar operational rules and a capable platform team.
- Granular configuration of scheduling, rollouts, sidecars, policies, autoscaling, or distributed topologies is needed.
- Workers, APIs, and jobs need to be operated under a unified orchestration layer.
- The system has networking, fault-domain, and operational integration requirements beyond simpler platforms.

**Costs to accept:**
- Concepts such as namespaces, RBAC, Services, Ingress/Gateway, CNI, CSI, resource requests/limits, HPA, PDB, node pools, and admission policies.
- Need to observe and secure the control plane, worker nodes, registry, secrets, backup/restore, and GitOps/IaC.
- Misconfiguring a liveness probe or autoscaler can trigger restart loops, spike DB load, or exhaust nodes.
- Even a managed control plane requires people who understand workload operations, cluster limits, and upgrading dependent components.

Do not choose Kubernetes simply because of the word "microservices." A small team with three simple APIs can often ship faster and with lower risk on a managed container platform. Conversely, many services with specialized scheduling needs can justify it.

### 7.1. Illustrative Deployment and Service

A minimal example for a Spring Boot application with actuator health endpoints enabled and appropriate access configured:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
spec:
  selector:
    app: checkout-api
  ports:
    - port: 80
      targetPort: 8080
~~~

**Execution note:** the digest string `REPLACE_WITH_REAL_DIGEST` is a placeholder and cannot be deployed as-is. Actuator probe configuration depends on the application; Spring Boot may need probes explicitly enabled and corresponding paths configured. CPU/RAM values are illustrative assumptions and must be tuned via realistic load testing. This example omits secrets, service accounts, network policies, ingress, anti-affinity, topology spread, PodDisruptionBudget, HPA, and securityContext.

**Startup probe** gives the JVM time to start before liveness begins evaluating. **Readiness probe** determines whether a Pod is eligible to receive traffic; it should not blindly depend on an external system that would cause all Pods to be pulled from the load balancer simultaneously during a brief outage. **Liveness probe** should detect genuinely stuck processes, avoiding restarts simply because a dependent database is slow.

### 7.2. HPA and Practical Scalability

HPA can use CPU, memory, or custom metrics via appropriate components. As Pods scale up, each Pod's database connection pool can also increase the total number of connections. Therefore:

~~~text
maxReplicas × maxDbConnectionsPerReplica
       <= DB connection budget allocated to the service
~~~

This is a constraint to examine, not the sole formula for configuring HPA. When nodes lack resources, HPA creating new Pods does not guarantee those Pods get scheduled; node scaling or buffer capacity must exist in the infrastructure.

Do not add replicas to fix a bottlenecked DB query if the bottleneck is in the database. Scaling out the API tier can put even higher load on downstream dependencies.

## 8. Serverless: Event-Driven Provisioning, Each Platform with Its Own Contract

**FaaS** typically provides a handler that receives an event and returns a result. **Serverless containers** typically receive requests over HTTP or events and run a container process with controlled concurrency. Both models can reduce server management, but execution limits require special attention.

Example image processing flow:

~~~mermaid
flowchart LR
    U["User uploads image"] --> S[("Object Storage")]
    S --> E["New image event"]
    E --> F["Function/Serverless Worker"]
    F --> O[("Save processed image")]
    F --> Q[("Notification Queue")]
~~~

**Suitable for:**
- Short event-driven tasks, webhooks, file processing, fan-out without local state requirements.
- Highly variable traffic with long idle periods and compatible scaling behavior.
- Teams wanting to reduce infrastructure on-call overhead while accepting product limits.
- Independent tasks that are easy to retry and decompose into idempotent steps.

**Must Measure and Verify:**
- **Cold start:** time to provision instance/runtime, load classes/JIT/initialize dependencies, establish connections.
- **Concurrency:** requests per instance, maximum instances, scaling latency.
- **Maximum execution time:** each service has different timeouts, request lifetimes, and background execution policies.
- **Memory/CPU:** how resources are allocated and billed, `/tmp` limits, whether GPUs are available.
- **Network:** VPC/private network connectivity, egress, static IP addresses, DNS, NAT, and associated costs.
- **Storage:** local filesystem may be ephemeral; durable data must live in an appropriate external store.
- **Long-lived connections:** WebSockets, streaming, continuous consumers, and scheduled tasks may exceed the model.
- **Wait time / queued events:** when scaling lags or quotas are hit, are requests queued, rejected, or retried, and under what mechanics?
- **Account/region limits:** quotas are real constraints; "auto-scale" does not mean infinite scale.
- **Testability:** does the local environment accurately reproduce triggers, IAM, and failure semantics?

Never claim "serverless is always cheaper" or "FaaS is always slow with Java." Measure startup time, minimum instance settings, memory, concurrency, and the pricing model of the exact service you plan to use.

### 8.1. Specifics for Spring Boot and the JVM

A Spring Boot application can run inside a serverless container if the platform supports HTTP processes. For FaaS, however, appropriate handlers/adapters and lifecycle integration are sometimes needed. JVM cold starts can be affected by class loading, autoconfiguration, JIT, DB connections at startup, and artifact size.

Platform-dependent improvements include:
- Reduce unnecessary dependency initialization; avoid heavy downstream connections at startup unless strictly required.
- Use health/startup readiness aligned with actual startup duration.
- Evaluate snapshots, optimized runtimes, or native images in supported ecosystems.
- Consider **minimum warm instances** when p99 latency targets are strict; however, account for the cost of keeping instances warm.
- Cap connection pools according to actual concurrency and DB capacity to avoid opening too many connections during rapid scale-out.
- Handle shutdown and timeouts, ensuring work state is durably persisted before the runtime terminates.

Choose GraalVM native image only when startup time and memory footprint are genuine problems worth solving; native builds carry trade-offs in build time, reflection/configuration, library compatibility, and debugging. Test on your specific workload.

## 9. Conditional Comparison: Control, Scaling, Cost, and Operations

There is no universal ranking. The table below reflects **common tendencies**, not performance benchmarks or pricing from a specific vendor.

| Criterion | VM | Container + Self-Managed Orchestration | Managed Platform | FaaS / Serverless Container |
|---|---|---|---|---|
| OS/runtime tunability | High | Depends on host and cluster permissions | Medium to low | Within platform limits |
| Host/scheduler operational effort | High | High | Low to medium | Generally low |
| Reproducible runtime builds | Requires image standardization/automation | Strong via immutable images | Strong via artifact/deploy revisions | Strong via function/image revisions |
| Scaling with traffic spikes | Requires autoscaling/LB | Requires orchestrator/autoscaler | Depends on managed features | Often convenient if workload fits |
| Scale to zero | Not built-in | Requires additional solution | Product-dependent | Available in many services, configuration-dependent |
| Initialization latency on scale | Boot VM or container | Boot/schedule container | Platform-dependent | May experience cold starts |
| Continuous long-running workloads | Suitable | Suitable | Usually suitable | Must distinguish container service vs. function |
| Custom networking/storage control | High | High if owning cluster | Provider-dependent | Many specific restrictions |
| Prominent cost drivers | VM uptime, disk, LB, staffing | Nodes/cluster + network + operations | Compute/service + requests + network | Invocations, CPU/memory-duration, min instances, requests |
| Portability | OS/tooling-dependent | OCI images widely supported, manifests differ | APIs/features may create lock-in | Events/handlers, IAM, and runtime limits may create lock-in |

Instead of asking "Is VM or serverless better?", ask: **under projected load and committed SLOs, which option yields acceptable total cost and risk given the team's capabilities?**

## 10. Pragmatic Decision Tree

~~~text
Does the service depend on special kernel/OS/drivers or specialized hardware?
    |
    +-- Yes --> Start with a VM or a container platform supporting those permissions/resources.
    |
    +-- No
         |
         +-- Need very long-lived connections or continuous processes?
         |       |
         |       +-- Yes --> Managed container/service, Kubernetes, or VM.
         |       |
         |       +-- No
         |            |
         |            +-- Event-driven, short tasks with long idle periods?
         |            |      |
         |            |      +-- Yes --> Try FaaS or serverless job/container.
         |            |      |
         |            |      +-- No --> Try managed HTTP container/PaaS.
         |
         +-- Many workloads needing custom scheduling/policies and a platform team?
                |
                +-- Yes --> Evaluate managed Kubernetes.
                +-- No --> Prefer operationally simpler platforms.
~~~

This tree only **shortlists candidates**. Afterward, run load tests, verify networking/security, resilience, and calculate total cost. For example, serverless may fit short events but fail private networking constraints; in that case, a VPC-connected managed container service may be more appropriate.

## 11. Stateless, Stateful, and the Storage Problem

A **stateless service** means long-lived state does not depend exclusively on a single running instance. Any instance can be replaced without losing business data.

~~~text
Client -> Load Balancer -> Replica A / Replica B / Replica C
                                   |
                          Shared DB + Cache + Broker
~~~

To facilitate scaling and rolling deployments:

- Do not write critical business files to the ephemeral filesystem of a Pod/function.
- Use durable databases or object storage with backups.
- Store login sessions in an appropriate token/session store rather than solely in one replica's RAM.
- Jobs must persist checkpoints and processing state if they can be interrupted.
- Local caches may be lost when instances are replaced; they must be performance optimizations, not the single source of truth.
- Applications must handle graceful shutdown, in-flight requests, and unacknowledged messages.

**Stateful workloads** like databases, brokers, or storage require durability, quorum, replica placement, backup/restore, and split-brain handling. Kubernetes offers StatefulSets/PersistentVolumes, but declaring resources alone does not replace consistency and data recovery design. In many cases, managed databases/brokers are more suitable than self-operating core stateful systems on the same application cluster.

Deciding to "run databases on Kubernetes" is an independent decision from "running API applications on Kubernetes," requiring evaluation of storage operational maturity and recovery standards.

## 12. Latency Constraints and Startup Time

**Request latency** includes accept wait time, queueing, processing, network, and downstream calls. In serverless or aggressive autoscaling environments, instance startup time may also apply.

~~~text
Response time =
  wait to be accepted
  + (runtime initialization if needed)
  + wait for resources/DB
  + business processing
  + data transmission
~~~

Suppose the target is p95 = 200 ms. If cold starts add seconds to a large enough fraction of requests, the target cannot be met merely by optimizing logic inside the handler. Options include keeping a baseline of warm instances, switching to continuously running managed containers, reducing startup time, or adjusting toward an async architecture.

**Always measure p95/p99**, not just averages. A system can have 99% fast requests while 1% are slow due to scaling, networking, or JVM GC. Latency also depends on:
- Proximity of the application to DBs and external services.
- Connection pool size and connections created during scaling.
- CPU throttling, memory limits, and GC pauses.
- LB/retry mechanics and network hop counts.
- Provider fault domains or regions.

Setting a minimum instance count to meet SLOs is a valid engineering choice, though it changes the serverless cost model. Re-evaluate the break-even point.

## 13. Scaling Up/Down and Protecting Downstream Resources

Scaling goes in two directions:

- **Vertical scaling:** increasing CPU/RAM/IOPS for a single instance. Bounded by machine sizes, cost, and sometimes downtime.
- **Horizontal scaling:** increasing the number of processing instances. Requires stateless apps or well-partitioned state, load balancing, and resilient dependencies.
- **Event-driven scaling:** adjusting consumer/worker counts based on queue depth, oldest message age, or lag; must avoid overwhelming the broker/DB.

A critical budgeting rule:

~~~text
Maximum open DB connections
  = max replicas × connections per replica
    + connections from jobs, admin tools, other services
~~~

If a database allows at most 300 application connections and each instance holds 40, autoscaling from 4 to 12 replicas can request up to 480 connections from this service alone. Compute scaling succeeds while the data layer fails. You must manage pools, proxies, total limits, and backpressure.

**Autoscaling does not magically fix bottlenecks.** Adding replicas when the DB is already overloaded can cause timeouts to spike rapidly. Concurrency limits, rate limiting, and load shedding remain necessary.

### 13.1. Choosing Scaling Signals

| Workload | Suggested Metric | What to Verify |
|---|---|---|
| CPU-bound API | CPU utilization, RPS/replica | Does CPU reflect actual load? |
| I/O-bound API | In-flight requests, latency, pool wait | Low CPU does not mean spare capacity |
| Queue worker | Queue age, backlog/replica, lag | Is there enough time to process before deadline? |
| Function | Invocation rate, concurrent executions, throttles | Is it hitting quotas or cold starts? |
| Batch job | Pending job count, completion time | Is it bottlenecking shared storage/DB? |

Configure **min/max** bounds, cooldowns, missing-metric behavior, and dampening mechanisms when load fluctuates continuously.

## 14. Cost: Accounting for Compute, Network, Storage, and Staffing

**Total Cost of Ownership (TCO)** is not just CPU/RAM prices. A model needs to account for:

~~~text
TCO =
  running compute
  + storage / backups / registry / logs / metrics
  + load balancer / NAT / egress / cross-zone data transfer
  + supporting services / control plane / quotas
  + operational effort / security / upgrades / incident response
  + spare capacity for HA and disaster recovery
~~~

Billing units often differ:

- VM: instances by uptime, disk, and network; idle capacity still incurs compute charges.
- Self-managed container nodes: pay for nodes/cluster and supporting services even with few Pods running.
- PaaS/managed containers: may bill by allocated CPU/RAM, active time, minimum instances, requests, and networking.
- FaaS: typically bills invocations plus duration/resources, though min capacity, storage, egress, or private networking can drive costs up.

**Thought-experiment example, not a price quote:** An API running 24/7 with steady traffic can leverage stably provisioned VMs/containers. The same app receiving only 10 minutes of traffic per day might benefit from a request-based model if cold starts and time limits fit. However, if you need to keep an instance continuously warm and all traffic routes through an expensive NAT gateway, actual serverless cost may not be low.

### 14.1. Variable-Based Illustrative Problem

Let:

- **H** = hours in the billing period.
- **C_vm** = VM compute cost per hour.
- **C_fixed** = supporting infrastructure and redundancy costs for the VM option.
- **N** = total requests in the period.
- **D** = total processing duration converted to the platform's billing units.
- **C_req** = cost per request.
- **C_dur** = cost per duration/resource unit.
- **C_min** = cost of keeping minimum instances warm, networking, and other fixed items in the serverless option.

Then:

~~~text
Cost_VM ≈ H × C_vm + C_fixed
Cost_Serverless ≈ N × C_req + D × C_dur + C_min
~~~

These formulas are rough mental models: actual pricing depends on region, resource tiers, rounding intervals, free tiers, egress traffic, disks, reservations, concurrency, and enterprise agreements. Use them only to form hypotheses, then plug in measured load numbers and current provider pricing tables.

To decide, calculate **two scenarios**: normal and peak, plus a growth scenario and costs when a zone fails and load shifts. Never pick serverless based solely on one low-traffic day, or VMs based solely on the price of a single instance.

## 15. Reliability: A Deployment Model Does Not Create Fault Tolerance by Itself

Whether using VMs, containers, or serverless, systems still have external dependencies: databases, caches, message brokers, payment systems, DNS, or IAM. If a critical dependency fails, having many application replicas does not guarantee requests can be served.

Components of fault-tolerant design:

1. **Multiple failure domains:** replicas across different zones/nodes if SLOs and the platform support it.
2. **Health and readiness:** route traffic only to ready instances; distinguish alive from able to serve.
3. **Resource limits:** prevent one instance from consuming all memory/CPU or opening excessive connections.
4. **Timeouts, retry budgets, and circuit breakers:** protect downstreams; retries must use backoff and jitter.
5. **Idempotency:** safely handle retries, redeliveries, and duplicate events.
6. **Graceful shutdown:** stop accepting new work, complete in-flight work within deadlines, close connections.
7. **Backups and restore drills:** data recovery must be tested, not assumed just because snapshots exist.
8. **RPO/RTO:** define acceptable data loss and recovery time targets.
9. **SLOs and alerts:** base them on user-experienced outcomes, not just platform CPU.
10. **Canary/rollback:** limit the blast radius of a faulty build or configuration.

**Multi-zone** helps protect against certain infrastructure failures, but it will not fix a buggy code release pushed to all instances simultaneously or a breaking DB schema change. Application, data, and dependency recovery plans must be kept separate.

## 16. Version Rollout: Rolling, Blue/Green, and Canary

Rollout patterns can exist on many platforms, though automation levels and control surfaces vary.

| Strategy | How It Works | Benefits | What Must Be Prepared |
|---|---|---|---|
| **Recreate / stop-start** | Stop old version, then start new version | Simple | Potential downtime |
| **Rolling** | Gradually replace old replicas with new ones | Minimizes disruption | Cross-version compatibility, solid readiness |
| **Blue/green** | Maintain two environments/replica sets, switch routing | Fast cutover and fallback for stateless apps | Parallel running cost, data migrations |
| **Canary** | Direct a small fraction of traffic to the new version | Catch errors before broad expansion | Cohort routing, guardrails, isolated telemetry |
| **Feature flag** | Code is deployed, but behavior is toggled conditionally | Reduces risk for specific code paths | Flag governance, side-effect rollback |

A minimal pipeline:

~~~text
Build -> Unit/Integration Tests -> Image Scan
    -> Publish immutable artifact
    -> Deploy staging -> Smoke tests
    -> Deploy canary -> Check SLO/guardrails
    -> Progressive rollout
    -> Verify effective version
    -> Finish or rollback
~~~

Rolling back an application to a previous image does not automatically roll back DB schemas, emitted messages, or revoked secrets. When schema changes are needed, apply **expand → migrate → contract** and verify that application versions can coexist.

### 16.1. With Serverless Revisions

Some platforms support traffic splitting across revisions. In that case, canarying can be simple to orchestrate, but you still need to measure side effects and handle requests/jobs started on a faulty revision. For event-driven FaaS, event sources and retry policies can cause an event to run multiple times; rolling back a handler must account for new payloads already queued.

### 16.2. With Self-Managed VMs

Blue/green can be implemented at the load balancer or VM group level. Ensure the new group is genuinely healthy before shifting traffic; the old group should only be shut down after draining completes or a deadline passes. Record the image/AMI, JAR version, and configuration so recovery is evidence-based.

## 17. Post-Deployment Observability and Operations

Having a managed platform dashboard does not mean the system has adequate observability. You must know **which service, which version, where, why it failed, and how users are impacted**.

| Observability Layer | Suggested Data | Issues Detected |
|---|---|---|
| Traffic | RPS, concurrency, request size, 4xx/5xx rates | Load spikes, throttling, behavioral bugs |
| Experience | p50/p95/p99 latency, success rate, SLO burn | Service quality |
| Resources | CPU, RSS/heap, GC pauses, threads, disk, network | Throttling, OOM, resource exhaustion |
| Connections | DB pool in-use/wait, downstream timeouts, DNS | Dependency bottlenecks |
| Platform | Instance count, scale events, startup time, restart count | Scaling/scheduling/cold-start issues |
| Container | OOMKilled, readiness failures, image pull errors | Rollout and runtime issues |
| Queues | Lag, oldest message age, retries, DLQ | Slow workers or poison messages |
| Releases | Artifact digest, revision, config version | Drift, incomplete rollbacks |
| Cost | Cost by service/namespace/tenant | Abnormal cost spikes |

Consistently attach **service.name, environment, and version** to traces and logs while protecting sensitive data. With multiple replicas, observing by version and cohort exposes a failing canary even when cluster-wide metrics dilute the signal.

Keep a diagnostic path available when primary infrastructure fails: for example, metrics/log forwarding and lookup procedures that do not depend entirely on the failing application. Platform incidents can slow down centralized logging, so know which signals remain trustworthy.

## 18. Security and Shared Responsibility

Changing deployment models **does not eliminate application security responsibilities**.

### 18.1. Layers to Control

- **Workload identity:** VM roles, service accounts, or function identities; never embed long-lived credentials in source/images.
- **Least privilege:** APIs should only read required secrets and DB access; workers should have different permissions from APIs if their responsibilities differ.
- **Network:** private endpoints, firewalls/security groups, network policies, ingress and egress; do not assume all internal services are inherently trustworthy.
- **TLS:** verify server certificates, encrypt data in transit; protect keys and rotate them.
- **Image/supply chain:** scan dependencies/base images, pin artifacts, restrict registry permissions, track SBOMs when needed.
- **Runtime:** run non-root when possible, read-only filesystems where appropriate, drop capabilities, apply seccomp/platform profiles.
- **Secrets:** provision via a secret manager, rotate, and revoke; never log secrets or bake them into container images.
- **Audit:** who deployed, changed configs, modified permissions, accessed production, and rolled back.
- **Backup:** encrypt, restrict access, test restores, and purge data per retention policy.

### 18.2. Differences in Responsibility

On VMs, the team manages guest OS patching and many network ports. On Kubernetes, the team must secure namespaces/RBAC and workloads even when the control plane is managed. In serverless, the team typically does not patch hosts, yet remains responsible for **source code, IAM, data, packages, triggers, timeout configurations, and secrets**.

A function with permission to read every bucket is still dangerous if its handler is exploited. A container running as non-root is still unsafe if its service account has permission to drop every database.

## 19. Private Connectivity, Data Residency, and Network Costs

Network feasibility can decide the platform before CPU or compute pricing even enters the picture.

Example requirements:
- APIs may only connect to the DB over private IPs.
- Data must not leave an approved region.
- A partner system only permits allowlisted egress IPs.
- Services require long-lived TCP connections to a broker.
- Logs and backups must reside in a specific geographic region.

You must explicitly verify whether the platform supports private ingress, outbound VPCs, NAT, private links, static egress IPs, required protocols, and cross-region routing. Serverless functions may require VPC connectors/adapters, which can increase latency, cold starts, or cost.

**Being in the same region** does not guarantee being in the same zone; **being in the same cloud** does not guarantee free data transfer. Egress, NAT, inter-zone, and private connectivity charges can alter TCO comparisons.

Placing an API close to users but far from the database can increase overall latency. Compute placement decisions must align with data locality, compliance policies, and dependency topology.

## 20. Java/Spring Boot: Specific Deployment Criteria

A Java/Spring Boot application requires considering:

1. **JDK version:** the runtime must match compiled bytecode; images/VMs must include a compatible JDK/JRE.
2. **Heap and container memory:** heap is only part of RSS; metaspace, thread stacks, direct buffers, and native allocations also consume memory.
3. **Startup time:** affects rolling deploys, readiness, and serverless cold starts.
4. **Garbage collection:** impacts p99 latency; must be measured under real-environment CPU/RAM limits.
5. **Connection pools:** each replica has its own pool; total connections grow with scale-out.
6. **Actuator health/probes:** distinguish startup, readiness, and liveness; do not expose sensitive endpoints to the Internet.
7. **Graceful shutdown:** allow in-flight requests to finish within budget and close consumers/connections properly.
8. **Config/secrets:** separate configuration from artifacts, avoiding unsafe bean refresh lifecycles.
9. **Tracing/logging:** propagate trace context across HTTP and message brokers.
10. **JAR vs. native image:** trade-offs between build time, startup, footprint, debuggability, and compatibility.

### 20.1. Sizing JVM Resources from Measurements

Suppose a replica uses:
- Actual heap around 550 MiB.
- Metaspace + native/threads/direct buffers totaling around 200 MiB at peak.
- Load/GC headroom buffer around 200 MiB.

A 600 MiB memory limit risks OOM even if heap stays below 600 MiB. Set limits based on **actual peak RSS** and load profiling; avoid treating `Xmx` as total process memory. Similarly, overly low CPU limits can slow JVM startup/JIT and delay autoscaler reactions.

The figures above are educational examples, not default Spring Boot configurations.

### 20.2. Practical Health Checks

- **Startup:** has the application completed necessary initialization?
- **Readiness:** can it accept new work? For instance, if mandatory configuration hasn't loaded yet, it shouldn't accept traffic.
- **Liveness:** can the process still recover? Avoid infinite restarts just because a DB temporarily drops connections.

Platforms may name these signals differently, but the goal remains protecting traffic and preventing restart loops.

## 21. Producers/Consumers and Cron Jobs: Do Not Use the Same Deployment Pattern for Everything

A microservices system has synchronous APIs and asynchronous workers. Using a single shared deployment means scaling the API for high RPS also spawns more consumers than needed, increasing DB connections or triggering consumer group rebalances.

Designs should separate:

~~~text
Checkout HTTP API
  - scales on requests/concurrency
  - HTTP deadlines
  - multi-zone replicas

Order event consumer
  - scales on partitions/lag/age
  - retries and idempotency
  - consumer groups and graceful rebalance

Nightly reconciliation job
  - runs on schedule
  - uses checkpoints
  - deduplication locks if required by business rules
~~~

On Kubernetes, you can use Deployments for APIs/workers and Jobs/CronJobs for finite tasks. Managed platforms typically distinguish between services and jobs. FaaS fits if trigger sources, execution duration, and retry semantics align.

**Never use a short-lived HTTP function to run prolonged background work if the platform does not guarantee continued CPU allocation after the response is sent.** Offload long tasks via reliable queues/job runners, persist state, and return results asynchronously when the API contract permits.

For Kafka consumers, maximum useful scale is bounded by partition count for a given consumer group; exceeding partition counts leaves idle consumers. Scaling replicas triggers rebalances, so test disruption duration, offset commits, and reprocessing.

## 22. Migrating Between Models: Avoid Tightly Coupling Business Logic to the Platform

A common evolutionary path:

~~~text
Single VM + JAR
    |
    v
VMs with load balancer + automation
    |
    v
Container image + managed container service
    |
    +----> Managed Kubernetes as orchestration needs grow
    |
    +----> Serverless containers for suitable APIs
    |
    +----> FaaS/job runners for certain event-driven tasks
~~~

This does not mean every system must follow this sequence. Some applications are best started on serverless; others remain on VMs long-term due to OS constraints.

To reduce migration friction:

- Separate business code from platform runtime adapters.
- Use external databases/queues/storage with clear contracts; avoid relying on durable local filesystems.
- Configure from environment and secret managers rather than hardcoding internal IPs.
- Maintain reproducible Dockerfiles or build artifacts; never patch binaries directly on servers.
- Implement platform-independent health checks, graceful shutdown, and logs/metrics.
- Define CI/CD, IaC, rollbacks, and resource policies as versioned configuration code.
- Avoid tying core business logic to single-vendor proprietary services if portability requirements are genuinely high; however, do not reject beneficial managed services purely out of hypothetical lock-in fears.

**Portability is a matter of degree.** OCI images move easily across hosts, yet networking, IAM, storage, triggers, autoscalers, and logging still differ. Choose what to abstract based on the realistic likelihood of migrating and the maintenance cost of those abstractions.

## 23. Scenario A: Ordering System with Steady Traffic

**Context:** A Checkout API handles continuous traffic all day, makes frequent DB and Payment Service calls, and has a tight p95 SLO. The team has Java skills and minimal dedicated infrastructure staff.

**Candidates:** Multi-replica VMs behind an LB; managed container/PaaS; managed Kubernetes; serverless containers with minimum warm instances.

**Evaluation:**
- VMs can make sense if the company already has solid automation, monitoring, and OS patching workflows.
- Managed containers/PaaS cut host operational load and fit small teams; DB pools and timeouts still require bounds.
- Kubernetes provides deep orchestration but may add unnecessary complexity relative to actual needs.
- Serverless containers can work if startup time, warm-instance cost, private networking, and concurrency satisfy the SLO.

**How to decide:** benchmark the exact same image with traffic simulating production load, measuring p95/p99, connection pools, cost, and recovery time after killing an instance. Document operational differences, not just peak RPS.

### 23.1. Initial Verification Test

~~~text
Load test:
  20 RPS baseline for 30 minutes
  200 RPS peak for 10 minutes
  1 deliberate kill of 1 instance
  1 induced slowdown on Payment Service
  measure p95/p99, error rate, CPU/RSS,
          DB pool wait, startup, scale lag

Acceptance:
  within approved SLOs, retry budgets,
  DB connection budgets, and recovery times
~~~

These figures are scenario examples; actual thresholds must reflect business objectives.

## 24. Scenario B: Bursty Event-Driven Image Processing

**Context:** Some days see only 100 images, while promotional campaigns bring 100,000 images within a few hours. Each image processes in under a minute, tasks are independent, and outputs are saved to object storage.

**Candidates:** Always-on VM workers, containerized job/queue consumers, serverless functions, or managed event-driven workers.

**Advantages for serverless:** low traffic incurs no idle worker fleet; bursts can fan out by event if quotas and downstreams tolerate it.

**Safeguards required:**
- Events may be delivered more than once; each image needs an idempotency key.
- Cap concurrency to avoid overwhelming object storage, metadata DBs, and ML services.
- Size timeouts, memory, and `/tmp` based on real file sizes.
- Control retry costs, malformed/malicious file failures, and DLQs.
- Use checkpoints or task splitting if processing exceeds function duration caps.
- Test large bursts and quotas; do not assume infinite automatic scaling.

A serverless platform can cut operational toil, yet load throttling and data safety still require deliberate design.

## 25. Scenario C: Continuously Running Kafka Consumer

**Context:** Inventory Service runs a Kafka consumer group 24/7 where per-partition ordering must be preserved. Each event updates inventory in the DB.

**Initial candidates:** managed container service, Kubernetes Deployment, or well-operated VMs; an event-driven serverless platform is only suitable if its connectors/triggers and semantics align clearly.

**Constraints:**
- Consumers maintain persistent connections and protocol heartbeats.
- Useful replica count correlates with partition count.
- Scaling/restarts trigger rebalances and possible redelivery.
- Offset commits must align with DB write boundaries.
- Events may duplicate; handlers must be idempotent.
- DB connections and consumer throughput must be bounded.
- Monitor lag, queue age, retries, DLQs, and graceful shutdown.

With 6 partitions and 30 replicas in the same group, many replicas sit idle with zero partitions. Adding Pods will not boost throughput when the DB is the bottleneck. A good deployment model lets you manage the consumer lifecycle and observe it accurately, not merely start containers.

## 26. Scenario D: Application with Special OS Dependencies

**Context:** An analytics system requires a native library supported only on a specific Linux distribution and demands strictly controlled GPU drivers.

If a PaaS does not offer that runtime, VMs or a managed GPU container platform supporting custom drivers may be more appropriate. Check:
- Compatibility across kernel, drivers, and libraries.
- Reproducible patching and image-release mechanisms.
- GPU allocation across workloads, memory, and quotas.
- Device security and container privileges.
- Compute cost while GPUs sit idle.
- Recovery when a GPU node fails and replacement provisioning time.

"Containerizable" does not imply every serverless container platform grants access to required GPUs/drivers. Verify workload support with the target product before investing in migration.

## 27. Design Evidence Before Deciding

A proof of concept should answer clear questions:

| Category | How to Verify | Decision Criterion |
|---|---|---|
| Compatibility | Run real artifacts and dependencies | Mandatory capabilities work |
| Latency | Load test at baseline/peak/burst | p95/p99 within SLO |
| Scaling | Scale from min to max, measure lag | Reaches throughput before deadline |
| Recovery | Kill replicas, simulate zone loss if possible | Self-recovers within RTO |
| Downstreams | Slow down DB/APIs, test backpressure | No retry storms triggered |
| Security | Verify IAM, networking, secrets, registry | Least privilege, no data leaks |
| Deployment | Canary, rollback, version drift | Contracts intact and traceable |
| Operations | Drill logs/alerts, on-call, patching | Team can diagnose issues effectively |
| TCO | Use measured resource/traffic data and ops cost | Fits budget across scenarios |
| Constraints | Region, data residency, policies | Satisfies mandatory requirements |

You do not need to build full production for a PoC, but you must use the **same workload pattern**, realistic serializers/networks/DBs, and measurable acceptance criteria. A fast hello-world function does not prove a DB-backed Spring Boot API will achieve the same p99.

## 28. Architecture Decision Record (ADR) Template

After the PoC, document the decision so newcomers understand the context:

~~~markdown
# ADR: Checkout API Deployment Model

## Context
- Java 21 / Spring Boot API
- Steady traffic, defined p95 SLO
- Small platform team, requires private DB networking
- Supports rolling deployments and scale-out

## Options Considered
1. VM + load balancer
2. Managed container/PaaS
3. Managed Kubernetes
4. Serverless container

## Criteria
- Meet SLOs at baseline, peak, and single-replica failure
- Ensure private connectivity and least privilege
- Support canary, rollback, and observability
- Cost aligned with real load and operational capacity

## Decision
- [Record chosen option after measurements]
- [Record resource sizing, failure domains, and limits]

## Consequences
- [What becomes simpler]
- [Accepted costs and constraints]
- [Conditions triggering re-evaluation of this decision]
~~~

In this lesson, bracketed items are **learning-template** placeholders; actual decisions are filled in only after gathering evidence. An ADR should never become promotional material for a platform; record all considered options and future conditions that would trigger a revisit.

## 29. Pre-Promotion Testing Plan Across Environments

A new deployment plan must verify both application and infrastructure layers:

### 29.1. Functional Tests
- APIs/consumers execute business logic accurately and uphold contracts.
- Databases, brokers, caches, and external APIs connect over intended network paths.
- Environment variables and secrets are injected properly and never logged.
- Timezone, locale, encoding, and filesystem behaviors are correct.

### 29.2. Performance Tests
- Startup/cold start and readiness.
- Baseline/peak/burst load, p95/p99, error rates.
- CPU/memory/GC and resource limits.
- DB connections, thread pools, and downstream timeouts.
- Scale-out/scale-in, connection retention, and task handling during drain.

### 29.3. Resilience Tests
- Abruptly terminate an instance or Pod.
- Execute rolling restarts and deployment rollbacks.
- Introduce latency into the database or broker; measure retries/throttling.
- Simulate temporary loss of config/secret manager access.
- Replay messages, handle duplicates, and inspect DLQs.
- Restore from backups and measure RPO/RTO for durable data.

### 29.4. Security and Operational Tests
- Workload identity holds no out-of-scope permissions.
- Network exposes only required inbound/outbound paths.
- Logs/traces contain no tokens, PII, or secret messages.
- Runtime/images have a security update process.
- CI/CD deploys via a scoped, least-privilege identity.
- Monitor costs, quotas, and resource alerts.
- Drill version tracing and rollbacks under incident pressure.

Do not write tests that merely mirror the manifest without verifying behavior. Prioritize tests whose results could change decisions: actual rollout downtime, DB behavior under scale, p99 cold starts, and recovery on node loss.

## 30. Common Misconceptions

1. **"Using containers means no server management."** Containers still need hosts, networking, storage, secure runtimes, and orchestration.
2. **"Kubernetes is always mandatory for microservices."** It is one orchestration choice carrying learning and operational costs; system needs dictate the fit.
3. **"Managed means no DevOps needed."** Teams remain responsible for deployment policies, IAM, data, metrics, SLOs, secrets, and application failure response.
4. **"Serverless always scales infinitely."** Quotas, downstreams, cold starts, max concurrency, and rate limits impose real ceilings.
5. **"Serverless is always cheap at low request volumes."** Min instances, NAT, logs, egress, and execution duration can shift costs significantly.
6. **"VMs have no place in modern systems."** VMs with strong automation, HA, and monitoring remain a valid choice.
7. **"One image runs everywhere, so migration is free."** Networking, IAM, storage, and ingress still differ across environments.
8. **"Adding replicas makes the system faster."** If the DB or broker is bottlenecked, more replicas can worsen performance.
9. **"Have liveness call the DB just to be safe."** When the DB fails, all instances may restart pointlessly.
10. **"Running multiple instances means HA is achieved."** If they share one node/zone, the same bad secret, or a single-point-of-failure DB, the blast radius remains huge.
11. **"Rolling back the image is a complete recovery."** DB migrations, emitted messages, and side effects still need separate handling.
12. **"Compare TCO using CPU prices alone."** You must include storage, logs, networking, on-call, patching, and redundancy.
13. **"In serverless, process lifecycle doesn't matter."** Cold starts, shutdowns, timeouts, concurrent invocations, and retries still determine correctness.
14. **"If the config works locally, production will behave the same."** Test under production-like resources, traffic, and networking.
15. **"Platform dashboards provide enough observability."** You must measure business outcomes, deployed versions, dependencies, and SLOs.

## 31. Practice Exercises

**Exercise 1 — Steady-load API:** A Spring Boot API runs continuously with 80 RPS average, 500 RPS peak, p95 target under 250 ms, and a private DB. Propose two deployment options and compare startup time, DB connections, HA, TCO, and operational effort. Identify which test outcome would make you switch choices.

**Exercise 2 — Event-driven function:** A system receives webhooks for 30 minutes daily, each job taking 200 ms and occasionally accessing a database. Evaluate serverless functions vs. managed containers, covering cold starts, DB connection counts, retries, and the cost of keeping warm instances.

**Exercise 3 — File-processing worker:** A video transcoding job can run for 45 minutes and uses heavy temporary disk. Identify limits to verify before considering FaaS; propose a managed job/container or VM option when checkpointing and GPUs are needed.

**Exercise 4 — DB capacity:** You have 4 replicas, each with a pool of 30 connections. Autoscaling can spin up 20 replicas within minutes, while the DB grants only 300 connections to this service. Calculate nominal connection budgets and explain how to design pools, `maxReplicas`, proxies, and admission limits to avoid overwhelming the DB.

**Exercise 5 — Migrating VMs to containers:** A JAR runs on two VMs via systemd. Plan creating an immutable image, separating config/secrets, health probes, CI/CD, canarying, rollbacks, and downtime measurement. Which operational capabilities do not appear automatically just by adding a Dockerfile?

**Exercise 6 — Choosing Kubernetes:** An organization has 5 stateless APIs, 2 Kafka consumers, 1 scheduled job, and a 2-person platform team. Compare a managed container platform against managed Kubernetes in operational effort, scheduling needs, scaling, and recovery. State concrete conditions under which Kubernetes becomes worthwhile.

**Exercise 7 — Rolling deployment incident:** After a deploy, readiness passes, yet checkout error rates climb due to an incompatible DB schema. Describe actions to halt the rollout, handle traffic, decide on code/data rollback, and add guardrails for next time.

**Exercise 8 — Cost modeling:** Using simulated data for uptime hours, request volume, execution duration, egress, NAT, storage, and on-call effort, calculate TCO across VMs, managed containers, and serverless. Plot the break-even point by traffic volume and explain why peak RPS alone is insufficient.

**Exercise 9 — Fault domains:** An API has 3 replicas, all placed in the same zone. When that zone goes down, what happens? Redesign placement, database topology, and dependencies to hit the desired RTO.

**Exercise 10 — Architecture summary:** Pick a real service and write an ADR using the template above. Include measured data or clearly labeled assumptions, acceptance conditions, reasons for rejecting alternatives, operational boundaries, and triggers for revisiting the architecture.

## 32. Key Takeaways

- **VMs, containers, managed platforms, and serverless differ primarily in responsibility boundaries and operational contracts.** Containers are a packaging format that can run across diverse infrastructure types.
- **Choose based on workloads, SLOs, data, networking, security, team capability, and TCO**—never on hype or microservice counts.
- **Serverless fits many event-driven workloads**, provided you verify timeouts, cold starts, concurrency, quotas, state, and warm-instance costs.
- **Managed platforms reduce infrastructure burden**, yet teams still manage permissions, configuration, resilience, DB connections, observability, and rollouts.
- **Kubernetes brings orchestration power**, worthwhile when requirements and operational capacity match; it is not automatically best for small teams.
- **VMs remain sensible** when OS/dependency control is required, solid automation exists, or steady loads align favorably on cost.
- **Compute scaling must respect downstream budgets:** DB pools, brokers, external APIs, and backpressure.
- **Deployment success means SLOs, security, and recovery hold up under real conditions**; "Pod Running" or "Function deployed" alone proves nothing about correctness.
- **Decisions require evidence** from load tests, chaos/failure drills, network permissions, cost calculations, and an ADR with review conditions.

A solid deployment architecture lets a service meet today's needs, survive instance failures, ship new versions safely, and switch platforms when underlying constraints genuinely shift. Technology choices are tools to fulfill that contract—not ends in themselves.
