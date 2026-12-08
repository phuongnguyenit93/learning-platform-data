# Network Policies, Access Control, and Workload Isolation

**Topic:** Containers and orchestration in system architecture, microservices, and Kubernetes.

When multiple microservices share a Kubernetes cluster, they share underlying networking, nodes, and parts of the control plane. Any Pod can communicate over the network with other Pods unless restrictive policies are enforced. An application might hold a Kubernetes identity authorized to act against the API server, or an overly permissive container might read host resources or unrelated secrets. Simply "running each service in its own container" does not establish real security boundaries.

**`NetworkPolicy`** controls allowed network flows by Pod, namespace, and port where supported. **RBAC** limits actions against resources via the Kubernetes API. **`ServiceAccount` and workload identity** identify processes. **`SecurityContext`, Pod Security Standards, quotas, and admission policies** restrict privileges and resource consumption. For tenants with differing trust levels, dedicated node pools or separate clusters may also be required.

This lesson demonstrates how to combine these layers around **default deny, least privilege, trust-boundary separation, and testing both allowed and blocked paths**.

## 1. Trust Boundary Model in a Cluster

~~~mermaid
flowchart TB
    U["Users"] --> GW["Ingress / API Gateway"]
    subgraph N1["Namespace frontend"]
      FE["frontend Pod"]
    end
    subgraph N2["Namespace commerce"]
      API["checkout Pod"]
      WK["order-worker Pod"]
    end
    subgraph N3["Namespace payments"]
      PAY["payment-api Pod"]
    end
    subgraph N4["Namespace data"]
      DB["database / DB proxy"]
    end
    GW --> FE
    FE --> API
    API --> PAY
    API --> DB
    WK --> DB
    CTRL["Kubernetes API Server"] -.-> API
    CTRL -.-> WK
~~~

This architecture requires two independent authorization planes:

1. **Network-path permissions:** On which ports may `frontend` call `checkout`? Can `checkout` reach Payment and the DB? Can `order-worker` talk directly to `frontend`?
2. **Control-plane permissions:** Can a workload read Secrets, modify Deployments, create Pods, or list objects in other namespaces?

Allowing TCP `8080` from `frontend` to `checkout` **grants no permission to modify Deployments**. Granting Kubernetes API read access to a ConfigMap **grants no permission to send HTTP calls to arbitrary Pods**. Both mechanisms are independent and complementary.

Practical security goals:

- Compromising `frontend` does not allow unrestricted access to the DB, payment systems, or `kube-apiserver`.
- A buggy consumer Pod flooding traffic cannot take down unrelated namespaces.
- Workloads see only the Kubernetes resources they strictly need, never administrative credentials.
- Nodes forbid arbitrary privileged containers, host filesystem mounts, or runtime socket access.
- Network and API permissions are versioned in Git, audited on change, and automatically tested.

## 2. Distinguishing Defense Layers

| Layer | Typical Mechanisms | What It Protects | What It Does Not Solve Directly |
|---|---|---|---|
| **Network perimeter** | Firewalls, security groups, private endpoints, LBs | External ingress to cluster and egress to external networks | Per-resource Kubernetes API permissions |
| **Pod network** | `NetworkPolicy` and enforcing CNI | Pod-to-Pod / Pod-to-destination network connectivity | HTTP paths, business semantics, end-user identity |
| **Kubernetes API** | Authentication, RBAC, admission | Who can get/list/create/update/delete API objects | Application-layer access over service ports |
| **Workload identity** | `ServiceAccount`, projected tokens, cloud workload identity | Pod identity when calling control plane or external services | Network path restrictions without network policies |
| **Runtime privileges** | `SecurityContext`, seccomp, capabilities, AppArmor/SELinux (where supported) | Process/container privileges against host kernel and filesystem | Application-level payload validation |
| **Pod policies** | Pod Security Admission, policy engines | Blocks overly privileged or non-compliant Pods | Proving application data cannot leak |
| **Resources** | `ResourceQuota`, `LimitRange`, requests/limits | Mitigates CPU, RAM, and object-count exhaustion | Data access authorization |
| **Application path** | TLS/mTLS, JWT, OAuth, business ACLs | Request authentication and authorization in app logic | Kernel privilege restrictions |
| **Infrastructure isolation** | Node pools, sandboxed runtimes, separate clusters | Reduces shared host/kernel blast radius | Replaces application or network controls |

No single manifest covers every row. Defense in depth layers multiple controls, each verified independently.

## 3. Start with a Threat Model

Before writing policies, map assets, identities, entry paths, and blast radius if an identity is compromised.

**Assets:** Payment details, customer records, credentials, Secrets, Kubernetes API server, internal services, databases, image registries, and audit logs.

**Threat actors / vectors:** External attackers, a compromised service, leaked CI/CD credentials, untrusted tenants, malicious images, overly privileged operators, or compromised dependencies.

**Entry points:** Ingresses, east-west service calls, webhooks, Kubernetes API, admission webhooks, admin ports, cloud metadata services, DNS, Internet egress, and DB/broker connections.

Threat scenarios:

| Hypothetical Incident | Impact Without Isolation | Required Controls |
|---|---|---|
| `frontend` suffers remote code execution | Scans internal network, probes DB | Ingress/egress `NetworkPolicy`, app auth, DB auth |
| Container escapes / exploited | Reads host filesystem, grabs runtime socket | Non-root, no `privileged`, drop capabilities, forbid arbitrary `hostPath` |
| `ServiceAccount` token leaks | Creates Pods, reads Secrets, or edits Deployments if RBAC is broad | Minimal Roles, short-lived tokens, disable automount when unneeded |
| Developer has edit access in another team's namespace | Swaps workloads or exfiltrates secrets | Namespace-scoped RBAC, role bindings aligned to ownership |
| Worker sends abnormal traffic spike | Saturates DB and neighboring services | Egress policies, quotas, rate limits, connection caps, alerts |
| Tenant runs untrusted code | Probes container boundaries or starves host | Node/cluster isolation, sandboxes, strict admission policies |
| New rule blocks DNS | Pods fail service resolution, requests time out | Explicit minimal DNS policy and integration tests |
| Attacker can edit namespace labels | Relabels namespace to impersonate a trusted peer | RBAC/admission protecting security-critical labels |

That final threat is critical: if a `NetworkPolicy` trusts a namespace label like `trust=payments`, permission to modify that label must be tightly locked down. Security-relevant labels must never be tenant-modifiable.

## 4. How `NetworkPolicy` Actually Works

Standard Kubernetes `NetworkPolicy` declares **allowed** connections by Pod labels, namespaces, IP blocks, and ports. Key fields:

- **`metadata.namespace`:** Namespace where the policy lives.
- **`spec.podSelector`:** Target Pods **in that namespace** governed by the policy. Empty `{}` selects every Pod in the namespace.
- **`policyTypes`:** `Ingress`, `Egress`, or both.
- **`ingress`:** Allowed incoming flows by `from` peers and `ports`.
- **`egress`:** Allowed outgoing flows by `to` peers and `ports`.

For a `NetworkPolicy` to take effect, **the cluster's CNI plugin must implement and enforce NetworkPolicies**. Creating the object via the API without CNI enforcement leaves traffic completely unfiltered.

### 4.1. Default Behavior Without `NetworkPolicy`

In standard Pod networking, **a Pod is unisolated in a given direction if no policy selects it for that direction**. Consequently, without policies, Pod-to-Pod traffic across the cluster is typically open.

Once at least one policy selects a Pod for **`Ingress`**, that Pod accepts only ingress traffic explicitly permitted by matching policies. Likewise, selecting a Pod for **`Egress`** restricts its outbound connections to matching egress rules.

**Policies are additive:** multiple policies selecting the same Pod combine as a union of allowed flows. Standard `NetworkPolicy` has no "later allow overrides earlier deny" ordering and no explicit firewall deny rules. One overly broad allow policy silently punches holes in protections assumed from other policies.

### 4.2. Bidirectional Flows When Both Ends Are Isolated

When Pod A calls Pod B:

- **A's egress** must allow the outbound flow (if A is egress-isolated).
- **B's ingress** must allow the inbound flow (if B is ingress-isolated).

When both sides enforce policies, **both boundaries must permit the flow**. Adding an ingress allow on B alone fails if A enforces default-deny egress.

Depending on your network implementation, traffic to node IPs, Service VIPs, NATed flows, and host processes can behave differently. Test directly against your active CNI rather than assuming uniform packet handling from YAML alone.

## 5. Step One: Per-Namespace Default Deny

Platforms commonly start with **default deny** and explicitly add mapped, tested allow rules.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress-egress
  namespace: commerce
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

This selects every Pod in `commerce` and isolates both ingress and egress. Without complementary allow policies, standard Pod traffic is blocked in both directions.

**Prepare before enabling:**

1. Inventory real traffic flows: HTTP clients, DNS, DBs, brokers, payment APIs, metrics, and control/management tools.
2. Author minimal allow policies and test in staging first.
3. Verify your CNI enforces `NetworkPolicy` and understand host/node traffic exceptions.
4. Monitor DNS failures, timeouts, readiness probes, consumer lag, and error rates.
5. Keep a fast recovery path ready if critical flows break.

Never enable default deny on a production namespace without mapping all outbound dependencies first. Blocking DNS or service-mesh control planes frequently disguises itself as "application failures."

### 5.1. Does Default Deny Affect Services or Ingress Controllers?

Policies select **Pods**, not Service or Ingress objects directly. Traffic entering a Service still requires network permission to reach backing Pods. Ingress controllers in other namespaces carry their own labels/identities and must be explicitly allowed as sources.

Target IPs and ports seen at policy enforcement points may shift due to Service NAT, `kube-proxy`/eBPF, and CNI behavior. Test `ipBlock` rules on real traffic paths rather than guessing which IP survives NAT.

## 6. Allow Ingress: Only `frontend` Calls `checkout`

Assume:

- `frontend` runs in namespace `frontend` with Pod label `app: web`.
- `checkout` runs in namespace `commerce` with Pod label `app: checkout-api`.
- `checkout` listens on TCP `8080`.

Policy in `commerce`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-allow-web
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: checkout-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: frontend
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
~~~

Meaning: `checkout` Pods accept TCP `8080` connections from Pods labeled `app=web` **inside namespace `frontend`**; other ingress flows require separate allow rules once `checkout` is ingress-isolated.

### 6.1. `AND` vs. `OR` in Peer Selectors

Above, `namespaceSelector` and `podSelector` appear inside **the same list item** under `from`, creating an **`AND`** condition: the source Pod must reside in the selected namespace **and** carry `app=web`.

If written as two separate list items:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: frontend
  - podSelector:
      matchLabels:
        app: web
~~~

the two items act as **`OR`**: allowing any Pod in `frontend` **or** any Pod labeled `app=web` **in the policy's own namespace**—far broader than intended!

Additionally, a standalone `podSelector` peer matches only within the `NetworkPolicy`'s namespace, never across namespaces. Cross-namespace Pod matching requires combining `namespaceSelector` and `podSelector` in one item as shown first.

**Lesson:** Valid YAML does not prove intended isolation. Write negative tests proving a Pod labeled `app=web` in another namespace is denied.

### 6.2. Do Not Forget Source Egress

If namespace `frontend` enforces default-deny egress, add a matching egress allow rule from `web` to `checkout` on TCP `8080`. Checkout's ingress policy never opens Frontend's outbound path. Connectivity succeeds only when both ends agree.

## 7. Allow Egress: `checkout` Calls Only `payment`

Suppose Payment API runs in namespace `payments` with Pods labeled `app: payment-api` listening on TCP `8080`. This policy grants egress to Payment only:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-to-payment
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: checkout-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: payments
          podSelector:
            matchLabels:
              app: payment-api
      ports:
        - protocol: TCP
          port: 8080
~~~

Once `checkout` is egress-isolated, this allows TCP `8080` to the selected Payment Pods. It **does not** permit DNS, databases, or external APIs—every required outbound flow must be explicitly declared.

If `payments` also enforces default-deny ingress, add a complementary ingress allow policy in `payments` permitting `checkout` from `commerce`. Separate policies reflect clear boundary ownership: callers authorize outbound paths, receivers authorize inbound paths.

### 7.1. Egress to Databases Outside the Cluster

For databases with known static IPs or CIDRs, `NetworkPolicy` supports `ipBlock` and ports. Remember **`ipBlock` matches IPs/CIDRs, not DNS names**, and Service/NAT behavior depends on implementation.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-to-database
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: checkout-api
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 10.42.8.0/24
      ports:
        - protocol: TCP
          port: 5432
~~~

`10.42.8.0/24` is illustrative; substitute the approved range. Overly broad CIDRs permit unintended targets, while DB failover can shift IPs—plan policy updates and failover tests. With managed database private endpoints, verify routing/NAT paths and the actual destination IP observed by the CNI.

Standard `NetworkPolicy` is not built for domain rules like "allow only `api.example.com`." FQDN-based egress requires CNI extensions, egress proxies/gateways, or cloud firewalls, with capabilities varying by product.

## 8. DNS: The Most Commonly Forgotten Infrastructure Flow

Enabling default-deny egress often breaks name resolution because Pods can no longer reach CoreDNS or cluster resolvers. HTTP calls, DB connections, and cloud SDKs all fail even when destination TCP rules exist.

Verify **where cluster DNS actually runs**—its namespace, Pod labels, ports/protocols, and whether `NodeLocal DNSCache` is present. Sample rule when CoreDNS lives in `kube-system` with label `k8s-app: kube-dns`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: commerce
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

**Conditional example:** CoreDNS labels, namespaces, and resolver topology vary across clusters. `NodeLocal DNSCache` runs differently and may bypass Pod-selector rules. Verify DNS mechanics on your actual cluster.

Allow and test both UDP `53` and TCP `53` when apps or resolvers use both. DNS can succeed while HTTPS to the resolved target stays blocked, so test resolution and connection separately.

### 8.1. DNS Does Not Grant Application Access

Resolvers may return IPs for external hostnames while egress rules still block the TCP handshake. Allowing DNS **does not** allow arbitrary outbound connections. Conversely, if workloads can reach an unrestricted shared proxy, secure the proxy and its policies to prevent egress bypasses.

## 9. RBAC: Controlling Actions on the Kubernetes API

RBAC (**Role-Based Access Control**) governs identities and permissions for Kubernetes API server calls.

Core objects:

- **`Role`:** Permission set scoped within a single namespace for namespaced resources.
- **`ClusterRole`:** Permission set usable cluster-wide or bound per namespace.
- **`RoleBinding`:** Grants a `Role` or `ClusterRole` to subjects within one namespace.
- **`ClusterRoleBinding`:** Grants a `ClusterRole` cluster-wide.
- **`Subject`:** User, Group, or `ServiceAccount`.
- **`ServiceAccount`:** Identity normally attached to workloads inside a namespace.

Verbs include `get`, `list`, `watch`, `create`, `update`, `patch`, and `delete`, alongside special verbs and subresources. Scope permissions by `apiGroup`, `resource`, `subresource`, `namespace`, and `resourceNames` where appropriate.

RBAC does not inspect HTTP requests hitting your app on port `8080`. It authorizes Kubernetes API operations—such as a Pod reading a ConfigMap or CI updating a Deployment.

### 9.1. Distinguishing Read vs. Write Permissions

Allowing `get` on one named ConfigMap does not allow `list` across all ConfigMaps. Allowing `update deployments` lets an actor change container images and Pod identities within allowed scopes. Allowing `create pods` can escalate privileges if Pods can reference privileged ServiceAccounts or sensitive mounts.

Never evaluate RBAC solely by line count; analyze **what combined permissions allow an actor to achieve**.

Tightly restrict sensitive privileges such as editing roles/bindings, granting permissions, `impersonate`, `pods/exec`, creating ServiceAccount tokens, and accessing Secrets. Assign clear owners and controls.

## 10. `ServiceAccount`: Dedicated Per-Workload Identity

When a Pod calls the Kubernetes API or federated workload identity systems, assign a dedicated `ServiceAccount` tailored to its role rather than sharing the namespace `default` account.

Example:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-runtime
  namespace: commerce
automountServiceAccountToken: false
~~~

Setting `automountServiceAccountToken: false` makes sense when a Pod never calls the Kubernetes API; regular HTTP microservices run fine without mounted tokens. When API calls are genuinely needed, enable token provisioning intentionally, bind minimal Roles, and prefer short-lived projected tokens.

Note: `automountServiceAccountToken` can be set on either the `ServiceAccount` or the Pod spec; know Kubernetes precedence rules. Never leave token mounting enabled merely because "every Pod needs a ServiceAccount"—Pods retain their `ServiceAccount` identity even without mounting an API token.

In cloud clusters, workload identity maps Kubernetes ServiceAccounts to cloud IAM identities. Mapping annotations, audiences, tokens, IAM policies, and revocation vary by provider; test live cloud permissions directly, since Kubernetes RBAC **never replaces** cloud IAM on object storage, queues, or managed DBs.

## 11. Minimal RBAC: Reading a Single ConfigMap Only When Truly Needed

If Checkout Service calls the Kubernetes API to read ConfigMap `checkout-public-config`, grant a tightly scoped Role:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-config-reader
  namespace: commerce
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-checkout-config
  namespace: commerce
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["checkout-public-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-config-reader-binding
  namespace: commerce
subjects:
  - kind: ServiceAccount
    name: checkout-config-reader
    namespace: commerce
roleRef:
  kind: Role
  name: read-checkout-config
  apiGroup: rbac.authorization.k8s.io
~~~

This grants `checkout-config-reader` `get` access solely to that named ConfigMap in `commerce`. It grants no access to Secrets, listing all ConfigMaps, editing Deployments, or reading other namespaces.

**Do not copy this blindly:** if Checkout reads ConfigMaps via mounted volumes or env vars without calling the Kubernetes API, it **needs zero RBAC `get` permissions**. Avoid granting spare Roles "just in case."

If `watch` or `list` with `resourceNames` is required, verify API server field-selector interactions carefully; the example uses `get` for clarity.

### 11.1. Verifying Effective Permissions

Illustrative commands when holding `kubectl` access and impersonation rights:

~~~bash
kubectl auth can-i get configmaps \
  --resource-name checkout-public-config \
  --namespace commerce \
  --as system:serviceaccount:commerce:checkout-config-reader

kubectl auth can-i list secrets \
  --namespace commerce \
  --as system:serviceaccount:commerce:checkout-config-reader

kubectl auth can-i update deployments \
  --namespace commerce \
  --as system:serviceaccount:commerce:checkout-config-reader
~~~

Expected: `get` on the target ConfigMap is allowed; `list secrets` and `update deployments` are denied. `kubectl auth can-i` queries Kubernetes API authorization; `--as` requires caller impersonation rights, so missing impersonation access proves nothing about the target ServiceAccount.

For thorough verification, run live tests under the workload's actual identity and inspect API audit logs. Never run tests as `cluster-admin` to claim an app has least privilege.

## 12. Namespaces: Policy Scope, Not a Virtual Machine

Namespaces group objects under shared names and policies. They organize teams, environments, and tenants, yet **namespaces do not create isolated kernels or dedicated nodes**.

Pods in namespace A and namespace B can land on the same node, share the host kernel, and contend for node resources. Without `NetworkPolicy`, traffic flows freely between them. With an overly broad `ClusterRoleBinding`, a ServiceAccount in one namespace can mutate objects across others.

A complete namespace baseline combines:

1. Dedicated per-workload ServiceAccounts.
2. Namespace-scoped RBAC aligned to ownership.
3. Default-deny plus explicit allow NetworkPolicies.
4. `ResourceQuota`, `LimitRange`, and tuned requests/limits.
5. Pod Security Admission or equivalent admission policies.
6. Per-environment identities and secret controls.
7. Protected namespace and policy labels.
8. Audits, metrics, and clear namespace ownership.

For high-security multi-tenancy or untrusted code, add **node isolation, runtime sandboxes, and cluster isolation** instead of assuming namespaces alone isolate untrusted workloads.

## 13. Process and Container Isolation with `SecurityContext`

Pods restrict OS-level process privileges via `securityContext`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: commerce
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      serviceAccountName: checkout-runtime
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: checkout
          image: registry.example.com/checkout@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              memory: "1Gi"
~~~

Key protections illustrated:

- **`runAsNonRoot` / `runAsUser`:** Prevents running as root UID 0.
- **`allowPrivilegeEscalation: false`:** Blocks certain privilege escalations via `execve`; complementary, not standalone.
- **`readOnlyRootFilesystem`:** Prevents modifying container image files; supply explicit writable mounts for temp data.
- **`capabilities.drop: ["ALL"]`:** Strips Linux capabilities; re-add only strictly proven needs.
- **`seccompProfile: RuntimeDefault`:** Applies the runtime's default syscall filter.
- **`automountServiceAccountToken: false`:** Minimizes API token exposure when unnecessary.
- **`requests` / `limits`:** Guides scheduling and runtime resource caps, distinct from data authorization.

Replace the placeholder digest before deploying. Ensure UID `10001` can read the JAR, truststores, and configs. If the JVM/framework writes temp files, mount a bounded `emptyDir` at the required temp path instead of disabling `readOnlyRootFilesystem`.

`SecurityContext` never replaces base image patching, dependency scanning, host kernel hardening, or cloud IAM scoping. A non-root container holding an overly privileged cloud token can still exfiltrate object storage.

## 14. Pod Security Standards and Admission Control

Kubernetes defines three Pod Security Standard profiles:

- **Privileged:** Unrestricted baseline.
- **Baseline:** Prevents known privilege escalations while supporting common apps.
- **Restricted:** Enforces strict hardening for low-privilege workloads.

Pod Security Admission applies levels per namespace in `enforce`, `audit`, and `warn` modes. Example labels enforcing `restricted`:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: commerce
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

Verify cluster version support and permissions first. Existing workloads may need manifest, runtime, volume, and user adjustments before complying with `restricted`; never flip `enforce: restricted` abruptly on unverified namespaces.

**Admission** evaluates objects at creation/update time. It is not runtime EDR and does not continuously police running syscalls afterward. Alongside Pod Security Admission, policy engines like Gatekeeper or Kyverno can require:

- Images sourced from approved registries pinned by digest.
- No `privileged`, `hostNetwork`, `hostPID`, or `hostIPC` without explicit exemptions.
- No arbitrary `hostPath` or container runtime socket mounts.
- Mandatory resource requests/limits and non-root runtime identities.
- Restrictions on `default` ServiceAccount usage or token automounting.
- Required `owner`, `team`, and `environment` labels.
- Blocking mutable image tags in sensitive environments.

Test custom policies against real apps so they do not accidentally block emergency recovery, autoscalers, or cluster system Pods.

## 15. Host Namespaces, `hostPath`, and `privileged` Containers

Certain flags severely weaken container isolation:

| Capability | Risk | Policy Guidance |
|---|---|---|
| **`privileged` container** | Removes nearly all standard isolation barriers | Block on app workloads; tightly scope infra exceptions |
| **`hostNetwork`** | Shares node networking, bypassing normal Pod NetworkPolicy views | Never grant by default to apps |
| **`hostPID` / `hostIPC`** | Exposes host processes and IPC namespaces | Block unless strictly justified |
| **`hostPath`** | Mounts node paths into containers | Restrict heavily; guard runtime sockets and host keys |
| **`hostPort`** | Binds ports directly on nodes | Manage port conflicts and exposed attack surface |
| **Docker / containerd socket** | Allows controlling containers/nodes via daemon API | Never mount into standard apps |
| **`CAP_SYS_ADMIN` and broad capabilities** | Permits sensitive kernel operations | Drop all capabilities; approve narrow exceptions only |
| **Root user + writable rootfs** | Expands post-exploit impact | Enforce non-root and read-only rootfs where feasible |

System workloads like CNIs, node agents, and CSI drivers genuinely need elevated rights—isolate them in dedicated namespaces, ServiceAccounts, image controls, node rules, and documented exceptions. Never copy a system DaemonSet's privileges into a payment microservice.

**Never rely on `NetworkPolicy` alone to isolate `hostNetwork` Pods or host processes.** Enforcement in those cases varies by CNI; protect host boundaries with dedicated controls.

## 16. `ResourceQuota` and `LimitRange`: Resource Isolation Is Security Too

A noisy or compromised tenant might never read another tenant's data yet exhaust CPU, RAM, or Pod quotas, denying service across the cluster.

Namespace `ResourceQuota` example:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: commerce-budget
  namespace: commerce
spec:
  hard:
    requests.cpu: "8"
    requests.memory: "16Gi"
    limits.cpu: "16"
    limits.memory: "32Gi"
    pods: "80"
    services: "30"
    persistentvolumeclaims: "20"
~~~

Namespace `LimitRange` setting defaults and bounds:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: commerce-container-limits
  namespace: commerce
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
        memory: "64Mi"
      max:
        memory: "4Gi"
~~~

Figures are illustrative; base them on load tests, node sizes, and production needs. Overly low quotas block rolling-update surge Pods; oversized requests prevent scheduling; overly low memory limits trigger JVM OOMs across metaspace, direct buffers, and thread stacks.

**Quotas cap namespace allocations**, yet do not guarantee strict fairness on disk I/O, network bandwidth, or shared databases. Pair with QoS classes, worker concurrency caps, storage policies, network throttling, or dedicated nodes/clusters as risk dictates.

## 17. Node and Cluster Isolation Across Trust Tiers

Within one organization, namespaces and RBAC may suffice when internal teams run trusted code. When hosting arbitrary user code or untrusted partners, evaluate stronger boundaries:

1. **Dedicated node pools:** Avoid sharing host kernels with sensitive workloads using taints/tolerations, node affinity, and controlled Pod placement.
2. **Sandboxed runtimes:** Use gVisor or Kata Containers where supported, benchmarking overhead and compatibility.
3. **Separate clusters:** Isolate control planes, networking, and operational blast radius at higher management, upgrade, and observability cost.
4. **Separate cloud accounts/projects:** Isolate cloud IAM, quotas, and billing boundaries.
5. **Separate network segments / VPCs:** Restrict routing and egress alongside cloud firewalls.

**Taints and tolerations are not an independent security boundary.** Anyone permitted to edit Pod specs can add tolerations or node selectors unless admission policies and RBAC block them.

**Separate clusters do not automatically make things safe** if they share admin credentials, unvetted registries, or wide-open peering. Align boundaries from CI/CD through data planes.

## 18. Multi-Tenant Access Control Architecture

Suppose a platform hosts `tenant-a` and `tenant-b`, each running event-processing workloads:

~~~text
Cluster
  |
  +-- namespace: tenant-a
  |     ServiceAccount: a-worker
  |     NetworkPolicy: only a-db-proxy + DNS
  |     ResourceQuota: A budget
  |     Pod Security: Restricted
  |
  +-- namespace: tenant-b
  |     ServiceAccount: b-worker
  |     NetworkPolicy: only b-db-proxy + DNS
  |     ResourceQuota: B budget
  |     Pod Security: Restricted
  |
  +-- namespace: platform-system
        Control components managed separately
~~~

Key guarantees:

- Tenant A cannot read or edit Tenant B's Pods, Secrets, or RoleBindings.
- Tenant A cannot alter namespace labels to spoof trusted peers.
- Worker A can reach only Data Endpoint A under `NetworkPolicy` and database authentication.
- Each tenant holds bounded CPU/RAM and external resource quotas.
- Deploy accounts can create only admission-compliant workloads.
- Audits trace actions by tenant, ServiceAccount, namespace, and operation without logging secrets.
- Compromising Tenant A leaves Tenant B protected across API, network, data, and compute layers.

If tenants run arbitrary untrusted code or face elevated threats, add node/cluster isolation and runtime sandboxes. **Namespaces organize policies; they are not hardware VM isolation.**

## 19. Deployment Privileges: CI/CD Does Not Need `cluster-admin`

Deployment pipelines typically update Deployment images or apply namespace manifests. Never grant `cluster-admin` merely to run `kubectl apply`.

Scoping deployments cleanly:

- Build pipelines only push images to registries.
- Deploy pipelines hold environment-specific identities scoped to approved Deployments, Services, and ConfigMaps.
- Platform provisioning tools manage namespaces, Roles, ResourceQuotas, and baseline policies under review.
- Reviewers/operators hold read-only access to status, logs, and metrics as approved.
- NetworkPolicy, RBAC, and admission edits require review by boundary owners.
- Emergency access uses time-limited, audited break-glass procedures.

**Never let pipelines create arbitrary RoleBindings to higher privileges** or swap `serviceAccountName` on sensitive Pods to escalate rights. Kubernetes RBAC includes escalation protections, yet complete permission chains must still be audited rather than relying on a single built-in check.

### 19.1. Watch Subresource Permissions

Permissions that look "auxiliary" often carry full compromise risk:

- **`pods/exec`:** Runs commands inside containers, accessing process memory, configs, and mounted secrets.
- **`pods/attach`:** Attaches directly to running container streams.
- **`pods/log`:** Reveals secrets if apps log sensitive data.
- **`serviceaccounts/token`:** Mints tokens for ServiceAccounts within granted scopes.
- **`secrets`:** Reads sensitive Secret payloads in the namespace.
- **`deployments/scale`:** Alters replica counts, risking outages or saturation.
- **`roles`/`rolebindings` and `clusterroles`/`clusterrolebindings`:** Alters permission boundaries.

Evaluate permissions by what actions they enable, not how harmless their names sound.

## 20. Encrypting and Securing Service-to-Service Traffic

`NetworkPolicy` governs which flows are allowed at the network layer, yet **does not encrypt payloads or authenticate callers**.

Permitted Pods may still need TLS/mTLS to protect data in transit and verify peer identity:

- Application-level TLS with client hostname and certificate verification.
- Service mesh mTLS and L7 authorization policies where operationally warranted.
- Gateways / API proxies enforcing caller identity and rate limits.
- Platform-issued workload identities and short-lived certificates.
- JWT/claims validation and business authorization inside services.

Never assume "we have mTLS, so we don't need `NetworkPolicy`": mTLS secures transport authentication and encryption, whereas `NetworkPolicy` shrinks reachable ports and attack paths before packets ever reach the application.

Likewise, an allow `NetworkPolicy` between two namespaces never proves a caller may invoke `POST /refund`. Business authorization belongs to applications and gateways based on verified identities and roles.

## 21. Policies for Cluster-Boundary Traffic

**Internet ingress:** Usually traverses load balancers, ingress controllers, or API gateways. Lock down public edges with gateways and firewalls; target backend Pods with `NetworkPolicy` permitting only actual ingress sources and ports.

**Internet egress:** Often needs proxies or egress gateways enforcing domain policies, identity, auditing, and DLP. IP/port NetworkPolicies cannot replace HTTP-aware controls when URL or API granularity is required.

**Cloud metadata services:** Workloads may try querying node/cloud metadata endpoints unless blocked or isolated. Verify metadata-service restrictions, workload identity setups, and network routes.

**Kubernetes API server:** Regular Pods may reach API endpoints via Service VIPs or host routes. Do not rely solely on `NetworkPolicy` to block API server access across all setups; pair disabled token automounting with minimal RBAC and cluster API network controls.

**Node/host traffic:** Kubelet probes, `hostNetwork` Pods, and node-local paths are handled differently across CNIs—test directly on your target cluster.

## 22. Safe `NetworkPolicy` Rollout Process

### Step 1 — Map Traffic Flows

Document every `source -> destination` with namespace, Pod labels, protocol, port, purpose, and owner:

| Source | Destination | Protocol / Port | Purpose | Owner |
|---|---|---|---|---|
| `frontend/web` | `commerce/checkout-api` | TCP `8080` | Order placement | Commerce team |
| `commerce/checkout-api` | `payments/payment-api` | TCP `8080` | Payment processing | Commerce/Payments |
| `commerce/order-worker` | `data/order-db-proxy` | TCP `5432` | Order persistence | Commerce/Data |
| `commerce/*` | CoreDNS | UDP/TCP `53` | Name resolution | Platform |
| `ingress-controller` | `frontend/web` | TCP `8080` | External traffic | Platform/Frontend |
| `observability` agent | metrics endpoints | Configured TCP | Metrics scraping | Platform |

Names and ports are illustrative. Include service mesh control planes, sidecars, log collectors, and webhooks alongside core business traffic.

### Step 2 — Verify Enforcement

Confirm which CNI runs and whether `NetworkPolicy` enforces ingress, egress, IPv4/IPv6, `hostNetwork`, and Service NAT paths. Use a controlled pair of test Pods to prove denied connections truly fail before enforcing in production.

### Step 3 — Standardize Labels

Adopt consistent namespace names and Pod labels (`app.kubernetes.io/name`, `environment`, `team`, trust tier). Protect security-significant labels from arbitrary user edits.

### Step 4 — Apply Minimal Allows Before Default Deny

In staging, deploy allow rules and verify allowed flows. Enable default deny per namespace and run negative connectivity tests. Roll out to production incrementally by namespace/workload with a tested rollback plan.

### Step 5 — Monitor Systems and SLOs

Watch checkout success rate, latency, DNS errors, TCP connect timeouts, consumer lag, DB connections, and CNI drop logs. A `200 OK` from `kubectl apply` proves nothing; live telemetry must stay healthy.

### Step 6 — Manage Policies via GitOps / IaC

Version manifests, require boundary-owner reviews, and run policy-as-code CI checks. Restrict manual production edits; if an emergency hotfix is applied, reconcile it back into source control promptly.

### Step 7 — Review Periodically

New endpoints, renamed namespaces, or modified labels silently break or widen old rules. Re-audit network and RBAC rules alongside service changes and automated tests.

## 23. Testing `NetworkPolicy`: Cover Both Allowed and Denied Paths

An effective infrastructure test matrix:

| Test Case | Source | Destination | Expected |
|---|---|---|---|
| Right namespace and label | `frontend/web` | `commerce/checkout-api:8080` | ALLOW |
| Wrong namespace, same label | `attacker/web` | `commerce/checkout-api:8080` | DENY |
| Right namespace, wrong label | `frontend/random` | `commerce/checkout-api:8080` | DENY |
| Right source, wrong port | `frontend/web` | `commerce/checkout-api:9090` | DENY |
| Checkout calls Payment | `commerce/checkout-api` | `payments/payment-api:8080` | ALLOW if both ends permit |
| Checkout calls another Pod | `commerce/checkout-api` | `payments/admin:8080` | DENY |
| Checkout calls unapproved DB | `commerce/checkout-api` | IP outside approved CIDR | DENY |
| Live DNS lookup | `commerce/checkout-api` | cluster resolver:`53` | ALLOW per policy |
| Unrelated Pod | `commerce/untrusted` | API server if blocked by policy/network | Verify per enforcement design |

**Never use a `cluster-admin` or `hostNetwork` debug Pod** to stand in for a standard application Pod. Identity, namespace, labels, network mode, and runtime all alter behavior.

Sample authorized connectivity checks:

~~~bash
# Run from a test Pod matching the target workload's network profile.
kubectl -n commerce exec checkout-test -- \
  sh -c 'nc -z -w 3 payment-api.payments.svc.cluster.local 8080'

# Probe an endpoint expected to be blocked.
kubectl -n commerce exec checkout-test -- \
  sh -c 'nc -z -w 3 internal-admin.payments.svc.cluster.local 8080'
~~~

Pod and service names are illustrative; the test image needs `nc`, and `exec` access must stay tightly controlled. A failed probe can stem from DNS, unready Pods, wrong ports, or `NetworkPolicy`—correlate DNS, connectivity, logs, and EndpointSlices to pinpoint the cause.

**Observe actual ALLOW/DENY behavior on live connections** rather than trusting API resource creation alone.

## 24. Testing RBAC and API Permissions

Test your permission matrix like an API contract:

| Identity | Action | Expected |
|---|---|---|
| `checkout-config-reader` | `get configmaps/checkout-public-config` in `commerce` | ALLOW |
| `checkout-config-reader` | `list secrets` in `commerce` | DENY |
| `checkout-config-reader` | `update deployments` in `commerce` | DENY |
| `checkout-config-reader` | `get configmap` in `payments` | DENY |
| `deploy-bot-commerce` | update approved Deployment image | ALLOW per designed role |
| `deploy-bot-commerce` | create `ClusterRoleBinding` admin | DENY |
| `tenant-a-service` | read Tenant B Secret | DENY |
| `operator-readonly` | view scoped status | ALLOW; `exec` and secrets restricted |

Combine `kubectl auth can-i`, live API tests using real ServiceAccounts, and API audit logs. Keep in mind impersonation results depend on tester privileges; never cite admin results as workload proof.

In CI, flag unexpected wildcards (`resources: ["*"]`, `verbs: ["*"]`, `apiGroups: ["*"]`) in Roles or Bindings. Managed platform components may justify exceptions under explicit review.

## 25. Testing Runtime Privileges and Admission

Look beyond checking whether `runAsNonRoot` appears in YAML. Test that:

1. Normal Pods comply with `Restricted` and boot cleanly.
2. Pods specifying `privileged: true` or `hostPID: true` are rejected by admission in restricted namespaces.
3. Pods requesting unauthorized `hostPath` or runtime sockets are rejected.
4. Containers run non-root without unneeded Linux capabilities.
5. With `readOnlyRootFilesystem`, apps still write to declared temp mounts.
6. Apps lacking API needs receive no mounted ServiceAccount token.
7. Images hold zero secrets and come from traceable, approved artifacts.
8. CPU/memory limits do not cause OOMs or restarts under tested load.
9. Infrastructure exceptions are narrowly scoped and audited.
10. Tenants cannot modify labels or node selectors to escape isolation.

Verify **actual runtime enforcement**, not just YAML presence. If admission blocks a valid Pod, fix the workload or grant a narrowly scoped exception—never disable policies cluster-wide in production as a shortcut.

## 26. Monitoring and Troubleshooting Policy Incidents

Strict `NetworkPolicy` and RBAC setups require clear telemetry to tell **legitimate security blocks** apart from **misconfigurations breaking valid flows**.

### 26.1. Key Signals to Monitor

- Kubernetes API `403 Forbidden` counts broken down by principal, verb, resource, namespace, and timestamp.
- CNI policy drop/deny events where exported by the plugin.
- DNS lookup failures, TCP connect timeouts, and connection refused counts.
- HTTP 5xx rates, p95/p99 latency, request timeouts, and queue lag after policy edits.
- Pod admission rejections, quota-induced Pending Pods, `OOMKilled`, and `CrashLoopBackOff`.
- Audit events on edits to Roles, Bindings, namespace labels, and NetworkPolicies.
- ServiceAccount token usage, cloud IAM denials, and anomalous egress spikes.
- Active exceptions for `privileged`, `hostPath`, and sensitive node pools.

Avoid unbounded user/tenant labels in metrics, redact secrets from logs/audits, and correlate policy deployment timestamps with error spikes.

### 26.2. Diagnosing When `checkout` Cannot Reach `payment`

Structured diagnostic tree:

~~~text
Checkout request timeout
    |
    +-- Does DNS resolve payment-api?
    |     |
    |     +-- No -> check CoreDNS, DNS egress, and DNS policy
    |
    +-- Does Service/Endpoint have Ready Pods?
    |     |
    |     +-- No -> check readiness, Deployment, Pod health
    |
    +-- Does TCP reach Pod/Service?
    |     |
    |     +-- No -> check source egress, destination ingress,
    |               port/protocol, CNI, Service NAT
    |
    +-- TCP succeeds yet HTTP returns 401/403?
    |     |
    |     +-- Yes -> check TLS/mTLS, JWT, application authz
    |
    +-- HTTP works yet Kubernetes API returns Forbidden?
          |
          +-- Check ServiceAccount/RBAC for API action
~~~

**Never fix network failures by granting `cluster-admin`.** Network paths and API permissions are distinct layers; widening RBAC will not unblock a `NetworkPolicy` drop. Likewise, never delete namespace-wide default deny simply because one health check failed before identifying the exact missing flow.

### 26.3. Controlled Policy Rollback

If a new policy breaks production:

1. Halt policy rollout to remaining namespaces.
2. Identify the newly applied policy version and failing flows.
3. Apply a targeted fix or revert to the last known-good manifest via authorized channels.
4. Confirm CNI enforcement updates and affected connections recover.
5. Verify SLOs, DNS/timeout errors, and unintended drops.
6. Reconcile emergency changes back into GitOps/IaC with audit trail and root-cause notes.

Never "recover" by leaving all ingress/egress permanently wide open when a scoped fix suffices. Time-bound and audit all break-glass overrides.

## 27. Behavior Varies Across CNIs and Platforms

Implementations differ across:

- Coverage of standard `NetworkPolicy` and extended CRDs.
- Observability for packet drops, flow logs, and DNS proxies.
- Handling of `hostNetwork`, node-local traffic, Service VIPs, and NAT.
- FQDN egress, L7 HTTP/gRPC rules, identity-based policies, and vendor deny rules.
- IPv6, dual-stack, eBPF behavior, and version-specific semantics.
- Interactions with service meshes or cloud security groups.

Never copy proprietary Cilium, Calico, or vendor CRDs into another cluster without verifying APIs and versions. Standard `networking.k8s.io/v1` `NetworkPolicy` is the portable baseline; advanced features must be matched and tested against the specific platform.

In particular, some CNIs support explicit **deny policies** with priority rules—never assume standard Kubernetes `NetworkPolicy` shares those deny semantics.

## 28. Comprehensive Scenario: E-Commerce Platform

System components:

- **`frontend/web`:** Serves web UI.
- **`commerce/checkout-api`:** Handles order checkout.
- **`commerce/order-worker`:** Processes order events.
- **`payments/payment-api`:** Confirms payments.
- **`data/order-db-proxy`:** Mediates DB connections.
- **`platform/monitoring`:** Collects metrics.

**Target permissions:**

| Workload | Network Ingress | Network Egress | Kubernetes API |
|---|---|---|---|
| `frontend/web` | Approved gateway sources only | `checkout-api` and required infra | Typically no API token needed |
| `commerce/checkout-api` | `frontend/web` TCP `8080` | Payment, DB proxy, DNS, required telemetry | No permission to edit workloads |
| `commerce/order-worker` | No business ingress unless needed | Broker, DB proxy, DNS | Typically no API token needed |
| `payments/payment-api` | `checkout-api` on contract port | DB / approved payment providers | No permission to edit namespace |
| `data/order-db-proxy` | Approved Checkout/workers only | DB backend | Separate infra rights if needed |
| `platform/monitoring` | Scrape/push contract only | Metric endpoints or collectors | Minimal read-only for discovery if needed |

**Design:**

1. Enable default deny in every namespace once allow rules are mapped.
2. Assign each workload a dedicated `ServiceAccount` with token automount disabled unless needed.
3. Run Pods non-root with seccomp profiles, dropped capabilities, and resource bounds.
4. Enforce `Pod Security: Restricted` in `commerce` once compliant.
5. Limit deploy bots to updating `commerce` workloads; forbid creating `cluster-admin` RoleBindings.
6. Protect namespace labels used in allow rules from unauthorized modification.
7. Alert on denied flows, API `Forbidden` errors, Payment reachability, DNS errors, and checkout SLOs.
8. Canary-test both allowed `frontend -> checkout` and denied `attacker -> checkout` paths.
9. When Payment changes ports or labels, update policies and apps together in a tested rollout.

**Compromise walkthrough:** An exploit in `frontend` yields shell execution inside its Pod. The attacker can still attempt connections along the permitted `frontend -> checkout` path—hence `checkout` must enforce authentication and business authorization. However, the attacker is blocked from touching the DB directly or abusing `kube-apiserver` with broad privileges. This **contains blast radius** rather than claiming the app is unexploitable.

## 29. Policy Design Workflow for a New Microservice

Practical checklist:

1. **Identify owner and trust level:** Internal service, partner service, or untrusted tenant code?
2. **Map the network graph:** Ingress, egress, protocols, ports, DNS, control plane, telemetry, and event sources.
3. **Define namespaces and labels:** Lock down labels referenced by security policies.
4. **Provision `ServiceAccount`:** Does it call the Kubernetes API? If not, disable token automount.
5. **Author RBAC:** Grant exact verbs on exact resources and namespaces; avoid wildcards.
6. **Configure `SecurityContext`:** Non-root, minimal capabilities, seccomp, restricted mounts/host flags.
7. **Set resource budgets:** Requests/limits, `ResourceQuota`, `LimitRange`, and downstream caps.
8. **Enable default deny:** Pair with mapped allow rules covering both ingress and egress.
9. **Test behavior:** Verify allow/deny paths, DNS, TLS/mTLS, API Forbidden responses, admission blocks, and live traffic.
10. **Roll out safely:** Canary, SLO guardrails, rollback plan, and policy audits.
11. **Review regularly:** Revalidate when endpoints, labels, namespaces, or ServiceAccounts change.
12. **Escalate isolation when needed:** Use dedicated node pools, sandboxes, or clusters for high-risk or untrusted workloads.

Deliver an **owned permission and flow matrix** backed by manifests and automated verification tests—long YAML files alone cannot replace clear trust-boundary decisions.

## 30. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating `NetworkPolicy` on an unenforcing CNI | Traffic passes unhindered despite policy YAML | Verify real CNI enforcement on cluster |
| Restricting ingress only | Compromised Pods freely exfiltrate outbound | Enforce egress policies and downstream ACLs |
| Forgetting DNS after default deny | Apps fail all service name lookups | Explicitly allow the cluster's actual DNS resolver |
| Misreading `AND`/`OR` in `from`/`to` | Opens access far wider than intended | Test wrong-namespace and wrong-label rejections |
| Overly broad egress CIDRs | Permits unintended external/internal destinations | Narrow CIDRs and monitor live paths |
| Treating `NetworkPolicy` as an L7 firewall | Cannot block HTTP paths or unauthorized users | Add app authz, mTLS, and gateways |
| Reusing `default` ServiceAccount everywhere | Hard to revoke or audit individual services | Dedicated per-workload identities |
| Leaving API token automount enabled unnecessarily | Widens blast radius if Pod is exploited | Disable automount; enable only when needed |
| Granting `cluster-admin` to fix network errors | Exposes full cluster takeover risk | Diagnose networking and RBAC independently |
| Roles with wildcard verbs/resources | Single compromised identity holds sweeping control | Scope exact verbs and resources |
| Treating namespaces as kernel isolation | Untrusted tenants share host kernels | Use node pools, sandboxes, or separate clusters |
| Running containers `privileged` for convenience | Bypasses core container isolation | Apply `SecurityContext` and narrow exceptions |
| Allowing arbitrary `hostPath` / runtime sockets | Enables host node compromise | Block via admission and use proper storage |
| Omitting `ResourceQuota` | One team starves shared cluster resources | Enforce per-namespace budgets and monitoring |
| Checking only "`kubectl apply` succeeded" | No proof policies actually block bad flows | Run positive and negative connectivity tests |
| Letting tenants edit trust labels | Tenants spoof allowed peer namespaces | Protect trust labels via RBAC + admission |
| Ignoring Service/NAT/`hostNetwork` nuances | Policies behave unexpectedly in practice | Test on real CNI and live traffic paths |
| Rolling back by opening all ports permanently | Leaves long-lived security holes | Restore tight rules with audited, time-bound exceptions |

## 31. Practice Exercises

**Exercise A — Designing `NetworkPolicy`:** Frontend in namespace `public` calls an API in `commerce` on port `8080`. Another Pod labeled `app=web` in namespace `attacker` must be blocked. Write an ingress rule matching both namespace **and** Pod, and design two tests verifying allow and deny.

**Exercise B — Testing egress:** Checkout may call only Payment, DB proxy, and DNS. List ports/protocols and write egress policies. If Checkout accesses a Service VIP or managed DB, explain what CNI/NAT behaviors must be verified.

**Exercise C — API permissions:** A consumer reads from Kafka, writes to a DB, and never calls the Kubernetes API. Does it need `get/list` on Pods or Secrets? Design its `ServiceAccount`, automount setting, and minimal RBAC. If a sidecar needs Kubernetes API discovery, how would you isolate its permissions?

**Exercise D — Multi-tenancy:** Tenants A and B run untrusted code. Compare namespace-only isolation, dedicated node pools, sandboxed runtimes, and separate clusters across risk, data sensitivity, and operational cost.

**Exercise E — DNS outage:** After enabling default deny, apps throw `UnknownHostException`. Outline a diagnostic order distinguishing DNS egress blocks, wrong resolver labels, bad service names, and target network blocks.

**Exercise F — Container hardening:** A Java Deployment runs as root, mounts `hostPath`, and automounts ServiceAccount tokens. Rewrite a hardened `securityContext`, list writable paths needed at runtime, and describe readiness verification afterward.

**Exercise G — Deploy permissions:** A deploy bot may update Deployments in `commerce` but must not read Secrets in `payments` or create `ClusterRoleBindings`. Write an RBAC matrix and `can-i` checks, and explain the escalation risk if the bot can create Pods referencing sensitive ServiceAccounts.

**Exercise H — Incident drill:** Assume a web Pod suffers RCE and attempts direct DB access, Secret reads, Payment API calls, and Internet exfiltration. Identify which layer blocks each step, which layer still enforces business authz, and what logs/metrics to inspect.

**Exercise I — Quotas:** Two namespaces share nodes while one tenant launches hundreds of Java workers. Design `ResourceQuota`, `LimitRange`, max replicas, and DB connection quotas, explaining why CPU/RAM quotas alone do not eliminate all noisy-neighbor effects.

**Exercise J — Reading YAML:** Compare one peer entry combining `namespaceSelector` and `podSelector` against two separate peer entries. Build a truth table of allowed Pod/namespace pairs and design tests proving the boundary.

## 32. Summary

- **`NetworkPolicy`** restricts Pod traffic where supported by Kubernetes and the CNI; verify enforcement actively on your cluster.
- **Default deny + minimal allow** limits lateral movement, provided DNS, gateways, DBs, brokers, and telemetry are mapped.
- **Policies are additive**, multiple peer entries are `OR`, and `namespaceSelector` + `podSelector` in one peer combine as `AND`.
- **RBAC** governs Kubernetes API access; it does not filter application HTTP/TCP traffic or replace business authorization.
- **Dedicated ServiceAccounts, disabled token automounting, least privilege, and auditing** contain workload compromise.
- **`SecurityContext`, Pod Security, admission policies, and quotas** protect process privileges and compute budgets beyond NetworkPolicies.
- **Namespaces partition policies cleanly yet are not hardware isolation.** Untrusted tenants may need dedicated node pools, sandboxes, or clusters.
- **Encryption/mTLS and application authorization** remain essential even over permitted network flows.
- **Test both positive and negative cases**, measure live traffic, protect trust labels, version policies, and keep controlled rollbacks ready.

A secure container cluster is measured not by how many manifests exist, but by **proving each workload holds strictly the network paths, API permissions, runtime privileges, and resources required for its role**. When defense layers align and undergo live testing, a flaw in one service stays contained instead of cascading across the system.
