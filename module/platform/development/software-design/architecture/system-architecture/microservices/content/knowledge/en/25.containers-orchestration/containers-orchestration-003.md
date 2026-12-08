# Pods, Workloads, Services, and Routing in Kubernetes

> **Topic:** Software Design · System Architecture · Microservices  
> **Knowledge Area:** Containers and Orchestration  
> **Objective:** Understand how Kubernetes turns containers into self-healing applications, maintains multiple replicas, provides stable network identities, and routes internal and external cluster traffic. Learn how to read manifests, trace request paths, choose the right workload type, and diagnose why a Service cannot reach its Pods.

## 1. The Problem Kubernetes Solves

Suppose a Java/Spring application consists of **Order API**, **Payment API**, **Inventory API**, and a **notification worker**. Each component is packaged as a container image. Running one container on a single machine is straightforward, yet production systems raise harder questions:

- If a container crashes, what recreates it?
- If a node fails, can the application be rescheduled onto another node?
- When scaling from 2 to 8 replicas, what address do clients call?
- When a Pod is deleted and replaced by a new Pod with a different IP, what updates the traffic destination?
- If a Pod's process is running but has not connected to its database yet, should requests be routed to it?
- Should internal APIs, public Internet endpoints, and background workers all use the same workload abstraction?
- How do you update an image without bringing down the entire system?

Kubernetes provides abstractions and controllers for these problems:

- **Pod:** The smallest deployable and schedulable unit, housing one or more containers that share certain resources.
- **Workload controller:** Maintains desired state, creates or replaces Pods, manages rollouts, or runs jobs to completion.
- **Service:** Provides a stable network identity and access mechanism for a set of backends, typically Pods matched by labels.
- **EndpointSlice:** Describes the actual network endpoints backing a Service.
- **DNS, data plane, Ingress/Gateway:** Enable service discovery and route traffic to the right backends as needed.

**Core Principle:** Never treat a Pod IP address as a contract between microservices. **Workload controllers maintain Pod count and lifecycle; Services provide a stable entry point in front of changing Pods.**

## 2. Overview of a Kubernetes Cluster

~~~text
                           +----------------------------+
                           | Kubernetes Control Plane   |
                           | API Server                 |
                           | Scheduler                  |
                           | Controller Managers        |
                           | etcd                       |
                           +-------------+--------------+
                                         |
                         Desired state / observed state
                                         |
                     +-------------------+-------------------+
                     |                                       |
              Worker Node A                           Worker Node B
              +-------------------+                   +-------------------+
              | kubelet / runtime |                   | kubelet / runtime |
              | network components|                   | network components|
              |                   |                   |                   |
              | Pod order-api-1   |                   | Pod order-api-2   |
              |  +------------+   |                   |  +------------+   |
              |  | Java app   |   |                   |  | Java app   |   |
              |  +------------+   |                   |  +------------+   |
              |                   |                   |                   |
              | Pod worker-1      |                   | Pod payment-api-1 |
              +-------------------+                   +-------------------+
                     ^                                       ^
                     +-------------------+-------------------+
                                         |
                            Service + endpoint discovery
                                         |
                                Other clients/Services
~~~

The **Control Plane** stores and reconciles desired state: the API Server accepts resource definitions, controllers continuously compare actual state against desired state, the scheduler assigns unscheduled Pods to nodes, and etcd persists cluster state.

**Worker nodes** run Pods using kubelet and a container runtime, paired with cluster-configured networking. Networking components may include `kube-proxy`, a CNI plugin, and/or an eBPF data plane depending on cluster setup.

Kubernetes operates primarily via **reconciliation loops**: declare a desire for three replicas, and controllers continuously drive the cluster toward that state. Running `kubectl apply` does not mean containers are immediately ready to serve traffic.

When troubleshooting incidents, separate three layers:

1. **Desired state:** What do the manifests and resources in the Kubernetes API specify?
2. **Actual state:** What state are the Pods, containers, and nodes actually in?
3. **Traffic state:** Which endpoints are ready, and do DNS and routing deliver requests to those backends?

## 3. What Is a Pod?

A **Pod** is the smallest unit scheduled onto a node as a single group by the Kubernetes scheduler. A Pod can contain one application container or multiple tightly coupled containers.

Inside the same Pod, containers:

- Share a **network namespace**: they share a single Pod IP, communicate via `localhost`, and cannot bind conflicting ports/protocols on the same address.
- Can share declared **volumes** mounted into each container.
- Share a Pod-level lifecycle, though individual containers can be restarted independently per restart policy.
- Do not automatically share every namespace or filesystem; understand resource isolation and `securityContext` settings.

Example Pod containing a Java app and a telemetry sidecar:

~~~text
Pod: order-api-78d4d9c6cb-abc12
  Pod IP: 10.42.3.17
  |
  +-- Container A: order-api
  |      listens on 0.0.0.0:8080
  |
  +-- Container B: telemetry-agent
  |      sends data to collector
  |
  +-- Volume: shared-config
~~~

**A Pod is not synonymous with a single container.** A Pod can include init containers, application containers, and supported sidecars depending on Kubernetes version and configuration. Do not cram independent microservices into a single Pod just to call each other over `localhost`: doing so tightly couples their placement, scaling, deployments, and failure domains.

### 3.1. A Pod IP Is Not a Permanent Identity

A replacement Pod normally receives a **new IP**. Container restarts within the same Pod can preserve the Pod IP, whereas **Pod recreation** creates a brand-new object. IPs also change when Pods are evicted, recreated by controllers, or moved after node failures.

Therefore:

- Never hardcode Pod IPs in client configs as durable endpoints.
- Never assume a restarted Pod keeps its old IP address.
- Never use Pod names or IPs in place of business identities or transaction data.
- Use Services or designed discovery mechanisms to locate backends.
- If stable per-replica network identities are needed for stateful replicas, consider **StatefulSet + headless Service** and understand persistence implications.

### 3.2. Pods Are Ephemeral; Design Data Persistence Separately

Container writable layers and Pod-scoped volumes can be lost when a Pod is replaced. `emptyDir` lives as long as the Pod and vanishes once the Pod is deleted, even though it survives individual container restarts within that Pod.

If Order API stores orders solely on a Pod's local filesystem, replacing the Pod loses data. Use an external database or suitable persistent storage; never equate Kubernetes workload replication with business data replication.

## 4. A Basic Pod Manifest

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: order-api-demo
  namespace: shop
  labels:
    app: order-api
    tier: backend
spec:
  containers:
    - name: order-api
      image: registry.example.com/shop/order-api:1.4.2
      ports:
        - name: http
          containerPort: 8080
      resources:
        requests:
          cpu: "100m"
          memory: "256Mi"
        limits:
          memory: "512Mi"
~~~

This manifest is illustrative; the `shop` namespace must exist, and the registry/image must be accessible. `containerPort` documents the port the application intends to listen on; **it does not create a Service** or expose the port to the Internet.

Avoid creating **bare Pods** directly for production APIs that require self-healing. If a bare Pod is deleted or its node fails, there is no workload controller maintaining replicas like a Deployment does.

**Rule of thumb:** Learn Pods to understand the execution unit; use appropriate controllers to manage Pods in real applications.

## 5. Labels, Selectors, and Annotations

Kubernetes needs a way to group and locate Pods belonging to a workload.

**Labels** are key/value pairs for categorizing and selecting objects. **Selectors** match objects based on labels.

Example:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: order-api
    app.kubernetes.io/part-of: shop
    app.kubernetes.io/component: backend
    environment: production
~~~

A Service with selector:

~~~yaml
selector:
  app.kubernetes.io/name: order-api
~~~

matches Pods carrying that label **within the same namespace**, not by checking whether the Pod name contains `"order-api"`. If the selector mismatches, the Service exists without any backends.

**Annotations** store non-identifying metadata—such as config checksums, observability links, build SHAs, or controller hints—not meant for label selection.

Key notes:

- Use stable labels for **app/component**; never use request IDs or business IDs as workload selection labels.
- Consider scope/version labels when running multi-revision canary deployments.
- Modifying labels on a Pod or selector can immediately pull Pods into or out of a Service without code changes.
- A selectorless Service can point to externally managed endpoints; understand the trust boundaries before using one.

## 6. What Is a Workload?

A **workload** is an application or task running on Kubernetes; lifecycle controllers include **Deployment**, **StatefulSet**, **DaemonSet**, **Job**, and **CronJob**. They do not replace Pods—they **create, manage, or organize Pods** in distinct ways.

| Workload | When to Use | Key Characteristics |
|---|---|---|
| **Deployment** | Web APIs, stateless backends, interchangeable replicas | Manages ReplicaSets, rolling updates, rollbacks, scaling |
| **ReplicaSet** | Maintains a fixed count of matching Pod replicas | Typically managed by Deployment; rarely created directly |
| **StatefulSet** | Databases, brokers, or members needing per-replica identity | Ordered Pod identities, stable DNS with headless Service, PVC templates |
| **DaemonSet** | Agents required on eligible nodes | Typically one Pod per qualifying node: log, metrics, or network agents |
| **Job** | Finite tasks running to completion | Tracks success/failure, retries, and parallelism |
| **CronJob** | Scheduled finite tasks | Creates Jobs on a schedule; requires concurrency and missed-schedule controls |
| **Bare Pod** | Demos, ad-hoc debugging, rare cases | No higher-level controller guaranteeing rollouts or desired replicas |

Choose a workload based on **lifecycle semantics**, not programming language. A Java app uses a Deployment if serving continuous HTTP traffic, or a Job if running a periodic migration and exiting.

### 6.1. Workload Controllers Are Not the Scheduler

The Deployment controller manages Pod templates and replica counts. The **Scheduler** assigns unscheduled Pods to eligible nodes based on requests, node constraints, taints/tolerations, affinity, and policies.

If Pods sit in **Pending**, scaling replicas up or recreating the Deployment will not help if the cluster lacks CPU/storage or no node satisfies scheduling constraints.

## 7. Deployment, ReplicaSet, and Rolling Updates

Deployments are standard for stateless microservices such as Order API:

~~~text
Deployment order-api
      |
      +-- ReplicaSet revision A (image 1.4.1)
      |      +-- Pod A1
      |      +-- Pod A2
      |
      +-- ReplicaSet revision B (image 1.4.2)
             +-- Pod B1
             +-- Pod B2
~~~

When the image or Pod template changes, the Deployment coordinates creating new replicas and scaling down old ones per its strategy. **ReplicaSet** is the intermediate controller maintaining Pod counts for each template revision.

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop
spec:
  replicas: 3
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: order-api
          image: registry.example.com/shop/order-api:1.4.2
          ports:
            - containerPort: 8080
              name: http
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              memory: 512Mi
~~~

**Note on example:** Actuator paths must be enabled and configured in Spring Boot. `replicas: 3` expresses desired count, not a guarantee that three Pods become ready if nodes lack capacity, image pulls fail, or the app crashes. `maxUnavailable: 0` can stall a rollout indefinitely if new Pods fail readiness—usually safer than losing capacity, provided you have rollout timeouts, alerts, and cluster headroom.

### 7.1. What Makes a Rolling Update Safe?

- New Pods are created from the updated Pod template.
- The scheduler places Pods onto suitable nodes.
- Kubelet pulls images, mounts volumes, configures networking, and starts containers.
- The application boots, and the readiness probe signals traffic readiness.
- Endpoints update in EndpointSlices and data-plane routing.
- Old Pods terminate according to rollout strategy constraints.

You cannot claim **zero downtime** solely from `strategy: RollingUpdate`. You also need accurate readiness probes, graceful shutdown, sufficient capacity/replicas, in-flight connection draining, and bounded client retries.

### 7.2. Rollbacks in Deployment

You can revert to a previous revision's Pod template within `revisionHistoryLimit`. **Rolling back an image does not automatically undo database migrations or newly written data.** For schema evolution, use an **expand–migrate–contract** strategy so both versions coexist safely during transitions.

## 8. StatefulSet: When Replicas Need Stable Identity

Deployments suit interchangeable, equivalent Pods. **StatefulSet** fits workloads where each Pod requires a stable identity and dedicated storage.

Example database/broker cluster:

~~~text
StatefulSet: catalog-db
   |
   +-- catalog-db-0 -> PVC data-catalog-db-0
   +-- catalog-db-1 -> PVC data-catalog-db-1
   +-- catalog-db-2 -> PVC data-catalog-db-2
~~~

Characteristics:

- Ordered, predictable Pod names (`-0`, `-1`, `-2`).
- Typically paired with a **headless Service** and `spec.serviceName` to give each replica a stable DNS hostname.
- Supports `volumeClaimTemplates` so each replica gets its own PersistentVolumeClaim.
- Ordered creation, deletion, and update semantics per StatefulSet policy.

**StatefulSet does not automatically provide data replication, leader election, quorum, backups, or consistency.** Those remain the responsibility of the database/broker itself or a dedicated operator. StatefulSet also does not preserve Pod IPs across recreations; it provides stable **DNS/ordinal identities**.

Do not put an API in a StatefulSet just because it talks to PostgreSQL: stateless APIs still belong in Deployments, while PostgreSQL should be managed via an appropriate storage setup or operator.

## 9. DaemonSet, Job, and CronJob

### 9.1. DaemonSet

Used when an agent must run on each eligible node—such as log collectors, metrics agents, or CNI network agents.

~~~text
Node A -> telemetry-agent Pod
Node B -> telemetry-agent Pod
Node C -> telemetry-agent Pod
~~~

DaemonSet is not how you scale Order API for traffic. Scheduling rules, tolerations, and node selectors determine which nodes run the agent.

### 9.2. Job

Used for finite work: schema migrations, batch imports, report generation, or bounded data processing. Jobs track Pod completion/failure and support `backoffLimit`, `parallelism`, and `completions`.

Design for **idempotency**: a Job or Pod may execute more than once due to retries or node failures. Operations like transfers or emails require business keys and deduplication rather than assuming "Kubernetes runs it strictly once."

### 9.3. CronJob

CronJob creates Jobs on a schedule, such as daily reconciliation. Pay attention to `concurrencyPolicy` (`Allow`, `Forbid`, `Replace`), missed-start handling, and timezone behavior for your cluster version.

**CronJob is not an exactly-once transaction scheduler.** Sensitive jobs need business keys, deduplication, and checkpoints to handle delays, retries, or overlapping runs safely.

## 10. Service: A Stable Entry Point Before Ephemeral Pods

A Service typically provides a **DNS name**, a **ClusterIP**, or an exposed stable endpoint and maps it to matching backends.

~~~text
Order Client
    |
    | HTTP http://order-api.shop.svc.cluster.local:80
    v
Service: order-api
    |  ClusterIP: virtual service address
    |
    +----> Pod order-api-abc (10.42.1.7:8080)
    +----> Pod order-api-def (10.42.2.9:8080)
    +----> Pod order-api-ghi (10.42.3.5:8080)
~~~

When a Pod is replaced, the Service name remains unchanged. Endpoint discovery adds the new backend Pod and removes the old one, sparing clients from tracking individual Pod IPs.

A Service **does not create Pods**, **does not scale Deployments**, **does not validate application business logic**, and does not guarantee strict per-HTTP-request round-robin distribution—balancing often operates at the connection/flow level depending on the networking implementation.

### 10.1. Service Selectors and EndpointSlices

For selector-based Services, the control plane creates and maintains **EndpointSlice** objects listing backend endpoints, including addresses, ports, and `ready`/`serving`/`terminating` conditions depending on API version.

If a Service specifies:

~~~yaml
selector:
  app: order-api
~~~

while Pods carry:

~~~yaml
labels:
  app: orders-api
~~~

then **zero Pods match the selector**: the Service and DNS name exist, yet traffic has nowhere to go.

When debugging, trace **Service selector -> Pod labels -> EndpointSlice -> Pod readiness**; checking `kubectl get svc` alone is insufficient.

## 11. Service Ports: `port`, `targetPort`, and `nodePort`

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: order-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

- **`port: 80`:** The port clients connect to on the Service.
- **`targetPort: 8080`:** The port on backend Pods where the application listens; can be a port number or a named port from the Pod spec.
- **`nodePort`:** On `NodePort`/`LoadBalancer` Services, the mapped port exposed on cluster nodes.
- **`containerPort`:** Informational field on the Pod declaring the port the container intends to listen on; it does not start a server or configure NAT rules.

When a client calls `order-api:80`, the Service forwards to `PodIP:8080`. If the app actually listens on 9090 while `targetPort` is 8080, endpoints exist yet connections fail with connection refused or timeout.

**Common misconception:** Seeing port 8080 in a Dockerfile or `containerPort` and assuming the Service automatically discovers the right port. Verify the server binds the intended interface/port and matches the Service mapping.

## 12. Service Types and Use Cases

| Service Type | Purpose | Characteristics |
|---|---|---|
| **ClusterIP** | Internal cluster communication | Virtual internal IP; default Service type |
| **NodePort** | Exposes a port across cluster nodes | Accessible via `NodeIP:nodePort` if network/firewalls permit |
| **LoadBalancer** | Provisions an external/network load balancer via cloud integration | Often builds atop `NodePort` or direct LB routing depending on provider |
| **ExternalName** | Maps a Service name to an external DNS name | Primarily DNS CNAME mapping; no proxying or backend Pods like standard Services |
| **Headless Service** | Direct endpoint discovery or per-replica identity | `clusterIP: None`; DNS returns backend addresses rather than a single virtual ClusterIP |

### 12.1. ClusterIP

Ideal for Order API when called **internally** by Payment API or an internal Gateway. Using `ClusterIP` does not expose a public IP.

### 12.2. NodePort

Exposes e.g. port 30080 on nodes. Availability depends on firewalls, routes, and node networking. It provides no built-in TLS, WAF, authentication, or friendly DNS hostnames. Typically used as infrastructure plumbing, in labs, or under explicit access designs—not as a default public edge for every microservice.

### 12.3. LoadBalancer

On integrated cloud environments, `LoadBalancer` Services trigger external LB provisioning. **A manifest does not guarantee an LB is provisioned** if the cluster lacks a cloud controller or LB implementation—the external IP may stay pending.

### 12.4. ExternalName

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-payments
  namespace: shop
spec:
  type: ExternalName
  externalName: payments.legacy.example.com
~~~

Cluster DNS resolves the Service name to the external DNS name. **`ExternalName` is not an HTTP reverse proxy**: it does not rewrite `Host` headers or ensure the target's TLS certificate matches the Kubernetes Service name. Account for client behavior, SNI, and certificate validation.

### 12.5. Headless

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-db-headless
  namespace: shop
spec:
  clusterIP: None
  selector:
    app: catalog-db
  ports:
    - name: db
      port: 5432
~~~

Used for direct endpoint discovery or StatefulSet identities. Do not expect `kube-proxy` to maintain a load-balanced VIP like standard `ClusterIP`. Clients or libraries must handle endpoint selection and connections themselves.

## 13. Internal DNS and Cross-Namespace Service Calls

Cluster DNS typically provides records such as:

~~~text
order-api
order-api.shop
order-api.shop.svc
order-api.shop.svc.cluster.local
~~~

`cluster.local` is a common default cluster domain, though clusters can configure custom domains. Within the same namespace, `http://order-api` works via DNS search suffixes; across namespaces, use `order-api.shop` or the FQDN to avoid name collisions.

Example call from Payment Service in namespace `billing`:

~~~text
http://order-api.shop.svc.cluster.local:80/orders/ORD-1001
~~~

Notes:

- DNS resolution of a Service **does not imply all backend Pods are ready**.
- For headless Services, DNS may return multiple endpoint IPs; client connection logic must handle this appropriately.
- JVM and client DNS caches have their own TTLs—pay close attention to cache lifetimes and long-lived connections when connecting directly to Pod IPs via headless Services.
- If another namespace has a Service with the same short name, unqualified calls can hit the wrong destination.
- **`ServiceAccount` is not `Service`:** A `ServiceAccount` provides workload identity for Kubernetes API or auth integrations; it does not create a DNS endpoint for calling APIs.

## 14. Internal Routing Flow When Calling a ClusterIP

A typical flow:

~~~text
Payment Pod
    |
    | DNS lookup: order-api.shop.svc.cluster.local
    v
Cluster DNS (e.g., CoreDNS)
    |
    | returns ClusterIP of order-api
    v
Payment Pod connects to Service IP:80
    |
    v
Service data plane on node/network
    | reads EndpointSlice/backend info
    v
Selected healthy Order Pod at PodIP:8080
    |
    v
Order API returns response on active connection
~~~

Implementation notes:

- Some clusters use `kube-proxy` with node-level forwarding rules; others use **CNI/eBPF-based service routing** or equivalent data planes.
- `Service`/`EndpointSlice` are API abstractions; actual packet paths vary by cluster implementation.
- **Load balancing is generally L4/flow-based**, offering no guarantee of uniform per-HTTP-request distribution. HTTP keep-alive can pin many consecutive requests to a single Pod over one connection.
- Do not assume Services route by **HTTP path**, JWT claims, or gRPC method; those belong to L7 proxies, Ingress, Gateway API, or service meshes.

**Rule of thumb:** "Which Pod gets this connection?" is handled by Service/data-plane routing; "Should `/payments` and `/orders` go to different services?" requires an HTTP routing layer.

## 15. Readiness Determines Whether a Backend Receives Traffic

A Pod with a running process is not necessarily ready to serve. **Readiness probes** tell Kubernetes when to include a Pod in a Service's ready endpoints per controller/network behavior.

Spring Boot example:

~~~yaml
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  initialDelaySeconds: 5
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
~~~

When readiness fails, the Pod keeps running yet is generally **excluded as a ready endpoint for new Service connections**. Endpoint and data-plane propagation is not instantaneous across all components; applications must still implement graceful shutdown and in-flight handling.

**Good readiness:** Accurately reflects whether the application can fulfill its current serving contract. **Poor readiness:** Returns `true` as soon as the JVM boots before config loads, required dependencies initialize, or migrations finish.

Avoid turning readiness into synchronous remote pings to **every** auxiliary service if a minor outage would pull all replicas out of rotation simultaneously. Test dependencies actually required on the serving path.

## 16. Distinguishing Startup, Liveness, and Readiness Probes

| Probe | Question | On Failure |
|---|---|---|
| **startupProbe** | Has the app completed initial startup? | May restart container past threshold; delays liveness and readiness during startup |
| **livenessProbe** | Is the process stuck/broken and needing a restart? | Kubelet may restart container per restart policy |
| **readinessProbe** | Can it receive traffic right now? | Pod is marked not-ready, affecting Service routing |

Example:

~~~yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: http
  periodSeconds: 5
  failureThreshold: 24

livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: http
  periodSeconds: 10
  timeoutSeconds: 2

readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
~~~

Here, `http` references the named container port. Paths depend on Spring Boot Actuator configuration and do not exist automatically on arbitrary apps. Tune timings around normal startup duration, GC pauses, recoverability, and SLOs.

An anti-pattern is **liveness synchronously calling the database, Config Server, and three upstream services**. During transient downstream failures, Kubernetes restarts all containers simultaneously and compounds load. Downstream outages should normally affect readiness or graceful degradation rather than triggering restart loops.

## 17. Routing from the Internet: Ingress and Gateway API

**Services** provide endpoint/L4 abstractions. Routing by **hostname**, **HTTP path**, TLS termination, and edge policies typically uses an **Ingress controller** or a **Gateway API** implementation.

Example user request:

~~~text
https://shop.example.com/orders/1001
             |
             v
   Cloud Load Balancer / Edge
             |
             v
   Ingress Controller / Gateway
             |
     host + path routing, TLS
             |
             +---- /orders   -> order-api Service/Endpoints
             |
             +---- /payments -> payment-api Service/Endpoints
                             |
                             v
                            Pods
~~~

**An Ingress resource is only a rule declaration.** A matching **Ingress controller** must be running to enforce routing. **Gateway API** introduces resources like `GatewayClass`, `Gateway`, `HTTPRoute`, and `ReferenceGrant` for cleaner separation of infrastructure roles, listeners, and routes; it likewise requires a controller implementation.

Do not assert that all traffic strictly traverses **LB -> Ingress -> Service VIP -> Pod**. Some controllers read endpoints and forward directly to Pod IPs, while others route via ClusterIP. **Kubernetes configuration contracts** do not mandate one universal packet path across all controllers.

### 17.1. Ingress Example

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-public
  namespace: shop
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - shop.example.com
      secretName: shop-tls
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /orders
            pathType: Prefix
            backend:
              service:
                name: order-api
                port:
                  number: 80
~~~

This manifest only works if the cluster has a controller for `ingressClassName: nginx` (or equivalent), a valid TLS cert in `shop-tls`, public DNS pointing to the edge, and open networking. **Ingress does not strip/rewrite `/orders` by default**; either the backend handles `/orders` or the controller must be explicitly configured to rewrite paths.

Add authentication, authorization, rate limiting, WAF, or mTLS per system requirements. **An Ingress resource does not automatically supply all edge security controls.**

### 17.2. Gateway API

In multi-team setups, **Gateway API** separates ownership cleanly:

- **`GatewayClass`:** Defines the gateway controller type.
- **`Gateway`:** Listeners and entry points managed by the infrastructure team.
- **`HTTPRoute`:** Hostname/path/header match rules and backend references managed by application teams within permissions.
- **`ReferenceGrant`:** Explicitly authorizes cross-namespace references where required by the API.

Check supported features and API versions for your chosen controller; do not assume every filter or capability is universally implemented.

## 18. Combined Manifest: Namespace, Deployment, Service, Ingress

The example below ties together core concepts:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: order-api
        component: http-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: order-api
          image: registry.example.com/shop/order-api:1.4.2
          ports:
            - name: http
              containerPort: 8080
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
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              memory: 512Mi
---
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: order-api
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-public
  namespace: shop
spec:
  ingressClassName: nginx
  tls:
    - hosts: [shop.example.com]
      secretName: shop-tls
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /orders
            pathType: Prefix
            backend:
              service:
                name: order-api
                port:
                  name: http
~~~

**Reading the flow:**

1. Deployment targets three Pods labeled `app=order-api`.
2. Service in `shop` selects those Pods; internal clients call `order-api.shop.svc` on port `80`.
3. `targetPort: http` resolves to the container port named `http` (`8080`).
4. Ingress routes host `shop.example.com` and path prefix `/orders` to the Service.
5. The readiness probe governs when Pods become eligible to receive traffic.
6. When Deployment replaces Pods, the Service identity stays constant while endpoint lists update.

Operational prerequisites: the image exists and can be pulled, namespace/controllers are configured, the Spring app listens on 8080 with valid health endpoints, and TLS/DNS/Ingress controller are provisioned. Manifests alone do not conjure cluster infrastructure.

## 19. Applying and Inspecting Manifests with `kubectl`

Assuming `kubeconfig` points to the target cluster and `shop.yaml` holds the manifest above:

~~~bash
kubectl apply -f shop.yaml

kubectl get deployments -n shop
kubectl get replicasets -n shop
kubectl get pods -n shop -l app=order-api -o wide
kubectl get services -n shop
kubectl get ingress -n shop

kubectl rollout status deployment/order-api -n shop
~~~

To inspect Service/Endpoint relationships:

~~~bash
kubectl describe service order-api -n shop
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=order-api
kubectl describe endpointslices -n shop \
  -l kubernetes.io/service-name=order-api
~~~

**Commands are learning examples:** verify cluster context and permissions before applying to real environments. `describe endpointslices` with a label selector works on compatible `kubectl` versions; if unsupported, run `kubectl get endpointslices -o yaml` in the namespace and filter by Service name.

Inspect Pod status and events:

~~~bash
kubectl describe pod <pod-name> -n shop
kubectl logs deployment/order-api -n shop --tail=100
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
~~~

To test locally in an authorized environment:

~~~bash
kubectl port-forward service/order-api 8080:80 -n shop
# In another terminal:
curl -i http://localhost:8080/orders/1001
~~~

**`port-forward` is a temporary debugging tunnel**, not a production exposure strategy or proof that Ingress/LB routing works.

## 20. In-Cluster DNS and Traffic Diagnostics

A debug Pod equipped with DNS/HTTP tools, deployed with a trusted image under proper RBAC policies, can test:

~~~bash
# Run these commands inside the debug Pod:
nslookup order-api.shop.svc.cluster.local
curl -v --max-time 5 http://order-api.shop.svc.cluster.local:80/actuator/health
~~~

If DNS fails to resolve:

- Are the namespace and Service name spelled correctly?
- Are cluster DNS Pods and Services healthy?
- Does the debug Pod have unusual `dnsPolicy` or `resolv.conf` settings?
- Is an egress `NetworkPolicy` blocking UDP/TCP traffic to the DNS service?

If DNS returns a ClusterIP yet `curl` times out:

- Does the Service selector have ready endpoints?
- Is the container actually listening on `targetPort` on the right interface?
- Is the Pod in `CrashLoopBackOff` or failing readiness?
- Is a `NetworkPolicy` blocking cross-namespace traffic?
- Are Pod-to-Pod networking and the CNI plugin healthy?
- Does the application require TLS, authentication, or another protocol?

**Layer-by-layer diagnosis** avoids fixing the wrong layer. An HTTP 403 means traffic reached the responder and points to authorization/policy—not DNS. A Gateway 503 can stem from zero healthy upstreams, routing rules, or backend timeouts; inspect Gateway logs/metrics and Service endpoints directly.

## 21. `NetworkPolicy` Is Not Service Routing

Services provide **stable destinations**, whereas **`NetworkPolicy`** specifies **permitted** Pod/IP traffic flows when enforced by the CNI.

Conceptual model:

~~~text
Gateway Pod ----- allowed -----> Order API Pods
Billing Pod ----- allowed -----> Order API Pods
Unknown Pod ----- denied ------> Order API Pods
~~~

A `NetworkPolicy` selects target Pods via `podSelector` and restricts ingress/egress by labels, namespaces, IP blocks, or ports. Enforcement requires a **network plugin supporting `NetworkPolicy`**; creating the API resource on an unsupported CNI provides no actual isolation.

### 21.1. Example: Restricting API Access to Allowed Clients

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-api-ingress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: trusted-client
      ports:
        - protocol: TCP
          port: 8080
~~~

This policy allows traffic to Order Pods only from Pods labeled `role=trusted-client` **in the same `shop` namespace**. It **does not automatically allow an Ingress controller in another namespace**, may block health/monitoring scrapers, and does not restrict egress unless egress rules are declared. Do not copy it to production without mapping all legitimate traffic sources.

**`NetworkPolicy` does not perform HTTP-layer authentication or authorization.** A Pod permitted to open a TCP socket to Order API must still present valid tokens and pass scope/ownership checks inside the app.

### 21.2. Default Deny and Egress

When applying **default-deny ingress/egress**, explicitly allow DNS, API/DB endpoints, monitoring, and necessary egress. Misconfigured rules can leave Pods Ready while unable to reach downstreams, or cause readiness failures. Account for actual Ingress controller Pods/namespaces when writing rules for edge-to-backend traffic.

Never assume Kubernetes provides full network isolation out of the box without policies and a supporting CNI. In many clusters, **having no NetworkPolicy** permits relatively open Pod-to-Pod communication across the cluster network.

## 22. L4 vs. L7 Routing: Placing Responsibilities Correctly

| Layer / Component | Primary Inspection | Appropriate Responsibilities |
|---|---|---|
| **Cluster DNS** | Service name | Resolve `order-api.shop.svc` to Service address |
| **Service + data plane** | IP, port, protocol, backend set | Forward connections to ready Pod endpoints |
| **Ingress / Gateway `HTTPRoute`** | Host, path, headers, supported HTTP attributes | Route `shop.example.com/orders` to Order API |
| **Service mesh** | Workload identity, proxy, traffic policy | mTLS, timeouts, version-based traffic splitting |
| **Application** | JWT claims, user, tenant, order ownership, business rules | Authenticate and decide whether a user can view an order |

Do not delegate Order API authorization to a ClusterIP Service. A Service cannot enforce "Alice may only view Alice's orders."

To send a **5% canary split to version B**, a standard Service cannot conveniently perform weighted HTTP routing. Use Gateway API, a service mesh, or a progressive delivery controller with proper observability and rollback.

**Do not assume Kubernetes Services always round-robin.** Under HTTP keep-alive, requests can pile onto one Pod because backend selection typically binds at connection setup or depends on data-plane specifics.

## 23. End-to-End Request Path: Gateway -> Order -> Payment

Order creation from a browser:

~~~text
1. Browser -> https://shop.example.com/orders
2. External DNS/LB routes traffic to Ingress/Gateway controller
3. Controller matches hostname/path rule
4. Controller picks backend from Order Service/Endpoints
5. Order Pod receives HTTP request on port 8080
6. Order Pod calls Payment Service at payment-api.billing.svc:80
7. Payment Service routes to a ready Payment Pod
8. Payment Pod authorizes/processes transaction and replies
9. Order returns response to browser
~~~

Each layer has distinct failure modes:

- **External DNS:** Hostname does not resolve to the edge.
- **Ingress/Gateway:** Missing controller, unmatched rules, TLS failure, or no backends.
- **Service:** Mismatched selector, empty endpoints, wrong `targetPort`.
- **Pod:** Crash, not ready, wrong bind port/interface, OOM, missing config.
- **Network:** CNI, `NetworkPolicy`, mTLS, or firewall timeouts.
- **Application:** HTTP 401/403/5xx from authorization or business errors.
- **Downstream:** Payment unavailable, timeouts, retry storms.

Propagate `traceId`/correlation IDs across Gateway, Order, and Payment to trace requests, and emit service/route/status metrics to localize errors—without putting unbounded values like `traceId` or `orderId` into metric labels.

## 24. Scaling: Replica Count Is Not Request Throughput

Deployments scale via `spec.replicas` or a **HorizontalPodAutoscaler (HPA)** driven by supported metrics.

CPU-based HPA example:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-api
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-api
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
~~~

HPA CPU utilization relies on **CPU requests** and an active metrics pipeline (such as `metrics-server`). Missing requests or metrics prevent expected scaling. HPA reacts with inherent lag and does not replace queueing, backpressure, or capacity planning.

When scaling out:

1. HPA/controller updates desired replicas.
2. Deployment/ReplicaSet creates new Pods.
3. Scheduler requires sufficient node resources.
4. New Pods pull images, start up, and pass readiness.
5. Endpoint lists update; new traffic flows to new backends.

**Scale-out is not instantaneous.** If startup takes 90 seconds during a sudden spike, evaluate minimum replicas, resource requests, cluster autoscaling, and downstream capacity. Scaling Order API 10x without scaling DB pools or Payment API can overload downstreams.

### 24.1. HPA vs. Manual Scaling

When HPA manages replicas, manually editing `Deployment.spec.replicas` causes HPA to overwrite it on the next reconciliation. Establish clear ownership of replica counts in GitOps/CI pipelines to avoid controllers fighting each other.

### 24.2. PodDisruptionBudget

**PodDisruptionBudget (PDB)** caps how many Pods can be taken down simultaneously by certain **voluntary evictions**. It does not protect against node crashes, application bugs, or every deletion path. Combine replicas, readiness, topology spread, and rolling updates to minimize downtime.

## 25. Scheduling and Resource Management Affect Routing

When Pods stay **Pending**, Services cannot route traffic to them. Common causes:

- CPU/RAM requests exceed available node capacity.
- Overly restrictive node selectors or affinity rules.
- Node taints lacking matching tolerations.
- Unbound or unmountable PVCs.
- Unsatisfiable topology/zone spread constraints.

`resources.requests` guide scheduler placement; `limits` enforce runtime caps (exceeding memory limits can trigger `OOMKilled`). CPU throttling or memory pressure spikes latency, destabilizing readiness and liveness probes.

Do not place all Payment API replicas on a single node if node-failure resilience is required. Use well-designed `topologySpreadConstraints` or Pod anti-affinity balanced against scheduling feasibility in small clusters.

Kubernetes controllers drive cluster state within available capacity; they **cannot manufacture infinite compute**.

## 26. Graceful Shutdown and Traffic Draining

During Deployment rollouts, old Pods receive termination signals. If a Java process exits abruptly while processing a payment, clients see errors or trigger unsafe retries.

A typical safe shutdown sequence:

1. Pod enters termination; Kubernetes updates endpoint conditions accordingly.
2. Application or lifecycle hook stops accepting new work as far as controllable.
3. In-flight requests/connections complete or close cleanly within budget.
4. Consumers/workers finish checkpoints or release work safely.
5. Container exits before `terminationGracePeriodSeconds` expires; otherwise kubelet force-kills it.

Some apps use `preStop` hooks or Spring Boot graceful shutdown, yet adding `sleep 30` alone does not guarantee zero downtime. Account for endpoint propagation delay, keep-alive connections, LB target draining, readiness, request budgets, and client idempotency.

**Existing connections do not automatically migrate to another Pod** when an endpoint is removed. Retries on non-idempotent requests must carry idempotency keys or operation state to prevent duplicate orders or charges.

## 27. High Availability: Replicas Alone Do Not Guarantee HA

A 3-replica Deployment achieves real HA only if:

- Replicas spread across independent failure domains.
- Services have ready endpoints and working network paths.
- Critical dependencies (DBs, secret providers, configs) are not policy-violating single points of failure.
- Databases/stateful layers have appropriate backups, replication, and recovery.
- Rollouts never mark all 3 replicas unready simultaneously.
- Autoscaling and resource quotas cover peak demand.

If all three Pods land on one node, losing that node kills all three. If every Pod hits a single down database, 100 replicas cannot complete database transactions.

**Kubernetes provides orchestration primitives; application architecture remains responsible for availability, data consistency, and failure semantics.**

## 28. Security Boundaries: Namespace, RBAC, ServiceAccount, NetworkPolicy

Commonly confused concepts:

- **Namespace:** Logical scope for naming, quotas, policies, and organization. Does not provide complete network or tenant isolation on its own.
- **RBAC:** Controls who can call the Kubernetes API to read/modify Deployments, Secrets, Pods, etc. Does not control end-user access to Order API.
- **ServiceAccount:** Identity used by a workload when talking to the Kubernetes API or workload identity systems.
- **NetworkPolicy:** Permits/blocks Pod/IP network flows when enforced by the CNI.
- **Pod Security:** Standards/admission checks governing container privileges, host namespaces, seccomp, and capabilities.
- **Application authorization:** JWT/session/mTLS identities and business rules inside Order/Payment APIs.

Pods that do not call the Kubernetes API should typically set `automountServiceAccountToken: false` to limit token exposure unless another integration needs it. Example container hardening:

~~~yaml
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: order-api
      image: registry.example.com/shop/order-api:1.4.2
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

This is an **illustrative snippet** for a valid Pod spec; the image must support non-root execution and appropriate filesystem permissions. Do not copy blindly into Pods that need Kubernetes API tokens. Pair with least-privilege RBAC, `NetworkPolicy`, Secret management, image provenance, admission controls, TLS, and application authorization.

**An open Service port does not grant business-data authorization.** Never trust arbitrary client-supplied user identity headers without an authenticated trust boundary.

## 29. Common Pod States and Diagnostic Clues

| State / Signal | Investigation Hints |
|---|---|
| **Pending** | Unscheduled or awaiting mounts; check events, node capacity, PVCs, affinity |
| **ContainerCreating** | Kubelet setting up sandbox/volumes/images; check node, runtime, networking |
| **ImagePullBackOff** | Image pull failed or registry credentials invalid |
| **CrashLoopBackOff** | Repeated process exits; check previous logs and exit codes |
| **OOMKilled** | Exceeded memory limit or hit memory pressure; inspect limits, heap, metaspace |
| **Running but Not Ready** | Process runs yet readiness fails or app is not serving |
| **Stuck Terminating** | Check `preStop`, finalizers, graceful shutdown, volume/network detach |
| **Succeeded / Completed** | Normal for Jobs, unexpected for long-running APIs |
| **Service has no endpoints** | Mismatched selector, unready Pods, or controller/EndpointSlice issue |
| **Ingress 404 / 503** | Check host/path rules, controller logs, Service endpoints, backend health |

A Pod in phase **Running** with **READY 0/1** is a critical signal: never infer healthy Service routing from `Running` alone.

## 30. Step-by-Step Debugging When a Service Cannot Reach Pods

Instead of guessing randomly, work through this ordered checklist.

### Step 1: Verify Namespace and Names

~~~bash
kubectl get namespaces
kubectl get svc order-api -n shop -o wide
kubectl get deployment order-api -n shop
~~~

Common mistake: a client in namespace `billing` calls `order-api` and resolves a Service of the same name in `billing`, while the target lives in `shop`.

### Step 2: Verify Labels and Selectors

~~~bash
kubectl get svc order-api -n shop -o yaml
kubectl get pods -n shop -l app=order-api --show-labels
~~~

If the Service selects `app=order-api` while Pods carry `app=orders-api`, no endpoints match. Fix the source manifest so rollouts stay consistent rather than patching a Deployment-owned Pod by hand.

### Step 3: Inspect EndpointSlices

~~~bash
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=order-api -o wide
~~~

If no ready backend addresses appear, inspect Pod readiness and selectors. If endpoints exist with the wrong port, verify `targetPort` and container port names.

### Step 4: Check Pod Readiness, Events, and Logs

~~~bash
kubectl get pods -n shop -l app=order-api
kubectl describe deployment order-api -n shop
kubectl describe pod <pod-name> -n shop
kubectl logs <pod-name> -n shop --previous
~~~

`--previous` retrieves logs from an earlier container crash when available; not every Pod retains previous logs.

### Step 5: Check DNS, Network, and Application

From an authorized debug Pod, test `nslookup` and `curl` against the Service DNS name. If requests reach the app and return 401/403/5xx, inspect app security and dependency logs rather than tweaking `kube-proxy`.

### Step 6: Inspect Ingress/Controller for External-Only Failures

~~~bash
kubectl get ingress -n shop
kubectl describe ingress shop-public -n shop
~~~

Verify `IngressClass`/controller, public DNS, TLS secret, host/path rules, controller logs, and backend paths. Gateway controllers may route directly to endpoints, so check actual controller behavior.

### Step 7: Record Evidence

Capture Deployment/Pod names, namespace, Service selector, EndpointSlice state, readiness failures, image version, events, request paths, and `traceId`. Never paste tokens or Secrets into tickets.

## 31. Common Anti-Patterns

**1. Calling Pod IPs directly.** When Pods are replaced, clients break. Use Services or proper discovery.

**2. Creating bare Pods for production APIs.** No Deployment/StatefulSet/Job lifecycle management or self-healing.

**3. Using StatefulSet for every service just to get stable Pod names.** Adds unnecessary coupling; stateless APIs normally use Deployments.

**4. Assuming Services autoscale Pods.** Services select endpoints; Deployments and HPA control replica counts.

**5. Mismatched selectors and labels.** Service exists with zero backends; verify EndpointSlices.

**6. Confusing `port` and `targetPort`.** Service DNS/IP resolves, yet connections fail on the wrong backend port.

**7. Checking only `Pod Running`.** Pods can be Running yet unready. Distinguish startup, liveness, and readiness.

**8. Putting all downstream checks into liveness.** A brief downstream outage triggers a restart storm across the fleet.

**9. Expecting ClusterIP to route by HTTP path.** Services operate primarily at network/transport layers; use Ingress, Gateway API, or L7 proxies for host/path routing.

**10. Assuming `NetworkPolicy` exists and enforces automatically.** Requires manifests, a supporting CNI, and correct source/destination rules.

**11. Using `NodePort` as a default public API gateway.** Lacks TLS, rate limiting, auth, WAF, and edge policies.

**12. Placing all replicas on one node.** Losing that node takes down every replica; design topology spread and failure domains.

**13. Updating images without readiness or graceful shutdown.** Routes traffic to uninitialized Pods or cuts active requests on old Pods.

**14. Treating Pod volumes like durable databases.** Data can vanish on Pod replacement; use external persistence.

**15. Scaling APIs without checking DB/queue/connection budgets.** Overloads downstreams; implement backpressure and capacity planning.

**16. Applying blind HTTP retries to all `POST` requests.** Causes duplicate side effects; use idempotency keys where appropriate.

## 32. Practice Scenarios

### Scenario A: Two Pods Running Yet Clients Receive 503

A Deployment has `replicas: 2` and Service `order-api`, yet EndpointSlices show no ready backends.

Start by checking **readiness probes**, **selectors**, and **`targetPort`**. If readiness fails because the database is down, adding replicas will not help. If selectors mismatch, fix the Service or Deployment template at the source manifest.

### Scenario B: Timeouts Spike After Scaling Out

A Deployment scales from 2 to 10 Pods. Connections to PostgreSQL jump because each Pod has pool size 30: potential app connections rise from ~60 to ~300 before counting other processes.

**Scaling Kubernetes Pods does not scale the database.** Size connection pool budgets, watch saturation and request queues, and consider poolers/proxies or adjusted autoscale bounds.

### Scenario C: API Fails Only via Public Hostname

`kubectl port-forward svc/order-api` works, yet `https://shop.example.com/orders` returns 404.

This suggests the app and Service work along the debug path; inspect **Ingress host/path rules**, HTTP methods, TLS, path rewrites, controller logs, and DNS. `port-forward` does not test the public ingress path.

### Scenario D: All Pods Restart When Payment Service Goes Down

Order API's liveness probe calls Payment API, so when Payment fails, kubelet treats Order as unhealthy and restarts every Order Pod.

**Decouple process liveness from downstream availability.** Use readiness, degraded modes, and circuit breakers for serving dependencies; never restart local processes to fix an external outage.

### Scenario E: StatefulSet Has Three Pods Without Data Replication

Pods `db-0`, `db-1`, and `db-2` each have their own PVC, yet the database engine was never configured for replication or quorum.

StatefulSets provide **identity and lifecycle primitives**, not database replication. Deploy a proper operator or replication config, backups, and failover procedures.

### Scenario F: Worker Sends the Same Email Twice

A CronJob re-runs after a node failure and processes the same business event again. This is rarely a Kubernetes bug: scheduling and retries are effectively at-least-once in many scenarios. Implement **business-key deduplication/idempotency**, transactional records, and audits to prevent duplicate side effects.

## 33. CI/CD Verification and Rollout Testing

Before deploying, pipelines should:

1. Validate Kubernetes API schemas for Deployments, Services, Ingresses, Gateways, and NetworkPolicies.
2. Verify Service selectors match team-owned Pod template labels.
3. Verify `targetPort`, container port names, and application listening port configs.
4. Confirm health endpoints exist and accurately reflect readiness/liveness.
5. Scan container images, IaC policies, Secret references, and ServiceAccount permissions.
6. Verify resource requests/limits fit budgets and avoid unnecessary privileged modes.
7. Run integration tests against core dependencies and smoke tests through Services.
8. Deploy to staging and verify rollout status, EndpointSlices, and internal connectivity.
9. Test public hostnames, paths, and TLS through the real Ingress/Gateway implementation.
10. Simulate Pod termination/rollouts while in-flight requests are active.
11. Measure latency and error rates while scaling replicas up and down.
12. Test `NetworkPolicy` allow and deny rules for valid and unauthorized sources.
13. Verify rollback/roll-forward plans and backward-compatible migrations.

**Post-deploy**, monitor desired vs. available replicas, Pod restarts, OOMs, HPA decisions, ingress 4xx/5xx, service p95/p99 latency, network drops, and downstream saturation. Only trigger automated rollbacks on reliable signals to avoid endless rollout loops.

## 34. Quick Reference Table

| Question | First Place to Check |
|---|---|
| Which containers share a Pod and its network? | **Pod spec** |
| What maintains three Order API replicas? | **Deployment -> ReplicaSet** |
| What decides which node hosts a Pod? | **Scheduler**, node constraints |
| Need a stable internal hostname for an API? | **Service + DNS** |
| Which backends does a Service actually target? | **EndpointSlice**, selector, Pod readiness |
| Need Internet access by hostname/path? | **Ingress/Gateway + controller + edge LB** |
| Need one agent per node? | **DaemonSet** |
| Need to run a finite task? | **Job** |
| Need to run a scheduled task? | **CronJob** |
| Need per-replica stable identity and storage? | **StatefulSet + headless Service/PVC** |
| Need automatic scaling under load? | **HPA** + metrics and cluster capacity |
| Need to block unauthorized Pod-to-Pod traffic? | **NetworkPolicy + supporting CNI** |
| Need to control who modifies Kubernetes API objects? | **RBAC / ServiceAccount / admission** |
| Need to enforce which user can view an order? | **Application-level authorization** |
| Need to diagnose slow requests? | **Metrics + logs + distributed traces** |

## 35. Microservice Design Checklist

Before writing production manifests, answer:

1. Is the service a **long-lived HTTP API**, background worker, Job, CronJob, or stateful component?
2. Does it need maintained **replicas** and rolling updates—and which controller fits?
3. What state lives in the Pod, and what must persist externally?
4. Are Pod labels and Service selectors consistently versioned and reviewed?
5. Do clients need internal hostnames or public host/path routing?
6. Should it use `ClusterIP`, `LoadBalancer`, Ingress/Gateway, or headless discovery?
7. What port does the app listen on, and do **Service `port`/`targetPort`/`containerPort`** align?
8. Does readiness accurately reflect traffic-serving capability?
9. Does liveness avoid tight coupling to downstream services?
10. Are startup budgets and graceful termination suited to traffic and SLOs?
11. Are resource requests/limits and failure domains sufficient for HA?
12. Does HPA have the required metrics and CPU requests?
13. Are `NetworkPolicy`, mTLS, RBAC, Secrets, and application authorization boundaries clear?
14. If a Pod, node, or zone fails, how are requests and data handled?
15. If a rollout rolls back, are schemas and configs backward/forward compatible?
16. Can you trace **DNS -> Service -> EndpointSlice -> Pod -> app** with real commands and telemetry to pinpoint blocks?

## 36. Conclusion

Kubernetes structures microservices using abstractions with clear separation of concerns:

- **Pods** group co-located containers under a shared, typically ephemeral Pod network identity.
- **Workload controllers** turn replica counts, lifecycles, stateful identities, or schedules into running Pods.
- **Services** provide stable entry points across changing endpoints, while **EndpointSlices** track actual backends.
- **DNS, CNI/service routing, and Ingress/Gateway** steer connections and HTTP requests at the appropriate layers.
- **Readiness, probes, resource scheduling, NetworkPolicy, and observability** determine whether services operate safely through deploys, scaling, and failures.

**Final check question:** *When Order API has three Pods, one node loses power, and the Deployment recreates the lost Pod with a new IP, why can Payment Service continue calling `order-api.shop.svc` without manually updating a list of Pod IPs?*

The answer lies in the coordination between the **workload controller maintaining Pods**, the **Service holding a stable network identity**, **EndpointSlices updating backends**, and the **data plane routing to ready endpoints**. Understanding this chain is foundational to designing, deploying, and debugging Kubernetes microservices.
