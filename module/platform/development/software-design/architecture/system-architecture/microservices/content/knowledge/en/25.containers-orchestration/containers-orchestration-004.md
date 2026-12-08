# Configuration, Secrets, and Service Accounts

In a containerized microservices system, the same image may be deployed across development, staging, and production with different databases, dependency endpoints, resource quotas, and access permissions. Putting all settings into source code or baking them into the image forces rebuilds for every environment change, exposes sensitive credentials, and makes revoking access difficult.

Three elements must be designed separately yet work closely together:

- **Configuration:** Parameters that vary by environment, such as internal URLs, timeouts, feature flags, and log levels.
- **Secrets:** Sensitive data such as passwords, API keys, certificates, or signing keys; who can retrieve, use, and rotate them must be tightly controlled.
- **Service accounts / workload identity:** A workload's identity, used to prove who it is and request least-privilege access when calling the Kubernetes API, cloud APIs, or external systems.

This lesson uses Kubernetes as the primary orchestration example while explaining principles applicable to Docker Compose, other container platforms, and secret managers. Illustrative tool names and configurations should be adapted to your running cluster and version.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish among configuration, secrets, identity, permissions, and authentication tokens.
2. Design an immutable image usable across multiple environments without embedding sensitive data.
3. Choose among ConfigMaps, Secrets, environment variables, and volumes based on application behavior.
4. Understand how Kubernetes `ServiceAccount`, `Role`, `RoleBinding`, and workload identity mechanisms interact.
5. Enforce **least privilege**: each service holds only the permissions it genuinely needs, scoped to the right namespace or resources.
6. Provision secrets through centralized secret management, limit lifetimes, and rotate or revoke them without unnecessary downtime.
7. Know when configuration changes take effect in running Pods and when a new rollout is required.
8. Verify configuration correctness, permissions, and post-rotation state without printing sensitive values.
9. Define clear responsibility boundaries among CI/CD, cluster platform, application, secret manager, and service owners.

## 2. Three Distinct Layers: Values, Secrets, and Identities

Suppose `order-service` needs the addresses of `inventory-service` and `payment-service`, downstream call timeouts, a message broker topic name, database credentials, read access to cloud object storage, and permission to query a ConfigMap via the Kubernetes API. Do not bundle all of these into a single `application-prod.yml` containing endpoints, passwords, and cloud keys and copy it into the image.

| Data / Capability | Nature | Appropriate Provisioning |
|---|---|---|
| `INVENTORY_BASE_URL` | Non-secret configuration | ConfigMap or controlled config service |
| `PAYMENT_TIMEOUT_MS` | Non-secret configuration | ConfigMap, environment variable, or deployment config |
| `DB_PASSWORD` | Secret with independent lifecycle | Secret synced from a secret manager or equivalent secret provider |
| Object storage read permission | Permission bound to workload identity | Workload identity federated with cloud IAM |
| Permission to `get` a ConfigMap | Kubernetes API permission | `ServiceAccount` + `Role`/`RoleBinding` scoped to the specific resource |
| Private registry image credentials | Credentials for nodes to pull images | `imagePullSecrets` or platform registry identity mechanism |
| Ingress TLS key | TLS termination secret | TLS Secret or certificate manager per ingress design |
| Client access token | External request authentication credential | Security middleware and auth protocols; never put in ConfigMaps or baggage |

**An account name does not grant permissions by itself.** A `ServiceAccount` is an identity in Kubernetes; RBAC defines what Kubernetes API actions it may perform. Cloud storage permissions come from cloud IAM paired with a workload identity federation link. A Secret holds sensitive data; by itself, it is not a permission grant.

## 3. The "Build Once, Configure at Runtime" Principle

A container image should hold application code, runtime, dependencies, and non-secret resources required to execute. Values that vary by environment are injected at deploy time or runtime:

~~~text
Source code
   |
   v
CI: build, test, scan
   |
   v
Immutable image
  order-service@sha256:<digest>
   |
   +------------------------+-------------------------+
   |                        |                         |
   v                        v                         v
Development              Staging                  Production
  Config DEV              Config STG               Config PROD
  Secret DEV              Secret STG               Secret PROD
  Identity DEV            Identity STG             Identity PROD
   |                        |                         |
   v                        v                         v
Containers with identical image bytes, differing configs and permissions
~~~

Benefits:

- Know the exact code version running in every environment.
- No need to rebuild images when endpoints, timeouts, or credentials change.
- Each environment isolates its own secrets and permissions, reducing cross-environment exposure.
- Secrets can be rotated or revoked on an independent security lifecycle.
- Application and configuration change histories stay cleanly auditable.

Distinguish **startup configuration** from **dynamic configuration**. If a service reads a value only at startup, updating the config store does not change the value inside running processes. Dynamic updates require explicit refresh logic, validation, and safe fallback if refresh fails.

## 4. Provisioning Flow for Configs, Secrets, and Permissions

~~~text
Git / CI / GitOps
  | build image, validate manifests, authorize deployment
  v
Cluster API / Deployment Controller
  |
  +--> ConfigMap (non-secret settings)
  |
  +--> Secret reference <--- Secret manager / operator / CSI
  |
  +--> ServiceAccount + RBAC
  |
  v
Kubelet creates Pod on node
  |
  +--> Inject env vars or mount volumes
  |
  +--> Issue identity token with policy-defined audience/expiration
  |
  v
Order Service container
  |
  +--> Read config to control behavior
  |
  +--> Read secret to authenticate to DB/providers
  |
  +--> Use workload identity to exchange tokens for cloud services
  |
  +--> Call Kubernetes API only if explicitly authorized
~~~

Not every branch is needed for every workload. For instance, a web service calling downstream HTTP APIs using issuer-provided tokens likely **needs zero Kubernetes API permissions** and should not mount a ServiceAccount API token.

### Responsibility Boundaries

| Role / Component | Primary Responsibility |
|---|---|
| Developer / service owner | Define config keys, data types, defaults, semantics, missing-value handling, and reload behavior |
| Platform team | Provide namespaces, Pod policies, networking, admission controls, secret integrations, identity mappings |
| Security / IAM owner | Grant permissions, protect secrets, enforce token lifetimes, access conditions, and auditing |
| CI/CD or GitOps | Version manifests, deploy artifacts to target environments, record change history |
| Kubelet / runtime | Create containers, apply Pod specs, mount secrets and tokens per declaration |
| Application | Validate configs, use credentials properly, never log secrets, handle rotation |
| Observability team | Monitor config/permission errors without capturing secret values in logs, traces, or metrics |

## 5. ConfigMap: Non-Secret Configuration

A Kubernetes `ConfigMap` stores key–value data or config files suited for endpoints, feature flags, and operational parameters **that do not require secrecy**.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config-v1
  namespace: orders
data:
  INVENTORY_BASE_URL: "http://inventory.orders.svc.cluster.local:8080"
  PAYMENT_TIMEOUT_MS: "300"
  ORDER_EVENTS_TOPIC: "order-events"
  LOG_LEVEL_ROOT: "INFO"
~~~

Ways to inject into containers:

1. **`env.valueFrom.configMapKeyRef`:** Maps individual keys to environment variables.
2. **`envFrom.configMapRef`:** Exposes all valid keys as environment variables.
3. **ConfigMap volume:** Mounts keys as files, suited for apps reading configuration files.
4. **Kubernetes API:** Application queries ConfigMaps directly when genuinely needed, requiring matching RBAC permissions.

Referencing individual keys makes exact dependencies explicit. `envFrom` is convenient but widens the config surface, risks name collisions, and can inject unneeded keys into the process.

**Never use ConfigMaps to store passwords, API keys, or private keys.** Anyone with read access to ConfigMaps can inspect their values; they are not secret vaults. ConfigMaps are also unsuited for large data payloads or replacing dedicated configuration systems with schemas and approval workflows.

### 5.1. Per-Environment Configuration

~~~text
orders-dev:
  INVENTORY_BASE_URL = http://inventory.dev.svc...
  PAYMENT_TIMEOUT_MS = 1000

orders-staging:
  INVENTORY_BASE_URL = http://inventory.staging.svc...
  PAYMENT_TIMEOUT_MS = 500

orders-production:
  INVENTORY_BASE_URL = http://inventory.orders.svc...
  PAYMENT_TIMEOUT_MS = 300
~~~

These values are illustrative; timeouts must reflect deadlines, downstream capacity, and SLOs. Never copy production endpoints into development where test traffic could mutate live data.

Maintain a formal configuration contract: key name, type, valid range, default, source, sensitivity classification, and missing-key behavior. Avoid letting hundreds of unowned keys proliferate.

## 6. Secret: Sensitive Values with Independent Lifecycles

A Kubernetes `Secret` object holds sensitive data such as credentials, certificates, or tokens. Many Secret manifests encode byte payloads in **base64** under `data`.

**Base64 is not security encryption.** Anyone permitted to read the Secret object can decode the plaintext value. Protecting Secrets relies on API/RBAC controls, etcd encryption at rest, backup security, node security, memory protections, distribution controls, and workload permissions.

Kubernetes does not automatically become a full secret manager simply because an object is named `Secret`. For access workflows, automated rotation, versioning, auditing, or short-lived credentials, integrate a cloud secret manager, Vault, or equivalent system.

### 6.1. Ways to Supply Secrets to Pods

- **Environment variables via `secretKeyRef`:** Simple for libraries reading env vars; updating the Secret object does not update env vars inside running processes.
- **Secret volume:** Mounts values as files, handy for certificates and file-based configs; kubelet syncs changes over time, though the app must reload them.
- **CSI Secrets Store integration:** Mounts secrets directly from external stores via provider drivers; verify actual sync and rotation mechanics.
- **Secret synchronization operator:** A controller reads an external secret store and creates/updates Kubernetes Secrets; syncing increases the number of copies, so assess the threat model.
- **Runtime retrieval:** The application uses workload identity to fetch short-lived secrets directly from the secret store and caches safely; the app must handle timeouts, refreshes, and store outages.

No single method fits every case. Choose based on application libraries, rotation frequency, reload support, permission boundaries, operational overhead, and resilience if the secret store is unreachable.

### 6.2. Never Commit Raw Secrets to Git

Example command creating a Secret from a local file (illustrative only):

~~~bash
kubectl -n orders create secret generic orders-db-credentials \
  --from-file=password=./db-password.txt
~~~

Use dummy local files only in learning labs. Production Secrets must flow through approved secret-provisioning pipelines. Never commit password files, YAML containing raw `data` or `stringData`, or leak them in PRs, CI artifacts, logs, or chat. Avoid passing passwords via `--from-literal=password=actual-secret` where shell history or process listings could record them.

Kubernetes Secret types include `Opaque`, `kubernetes.io/tls`, and `kubernetes.io/dockerconfigjson`, each serving specific purposes. Never pack all services' credentials into one giant Secret, and never reuse registry credentials as database credentials.

## 7. ServiceAccount: Pod Identity

A `ServiceAccount` provides an identity for workloads interacting with the Kubernetes API. A Pod specifies one via `spec.serviceAccountName`; if omitted, Kubernetes defaults to the `default` ServiceAccount in that namespace.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: orders
automountServiceAccountToken: false
~~~

`automountServiceAccountToken: false` explicitly **disables automatic mounting of the Kubernetes API token** when the workload does not need it. You can also set this at the Pod spec level to enforce scope. If an app needs to call the Kubernetes API or use projected tokens for workload identity, design token provisioning deliberately.

**A `ServiceAccount` does not possess Kubernetes API permissions by virtue of its name.** RBAC determines whether it can `get`, `list`, `watch`, `create`, or `delete` specific resources.

### 7.1. Avoid Sharing the `default` Account

~~~text
namespace: orders
  ServiceAccount/orders-api
  ServiceAccount/orders-consumer
  ServiceAccount/orders-migration
  ServiceAccount/default
~~~

An HTTP API may need no Kubernetes API token; a consumer may only need broker credentials; a migration job may briefly need elevated database privileges. Sharing a single broad-privilege ServiceAccount lets a compromise in one Pod compromise neighboring workloads.

## 8. RBAC: Which Permissions on Which Resources?

Core RBAC objects:

- **`Role`:** Permission set scoped to namespaced resources within a single namespace.
- **`ClusterRole`:** Permission set usable cluster-wide or bound within a namespace depending on resource type.
- **`RoleBinding`:** Binds a `Role` or `ClusterRole` to subjects within a namespace.
- **`ClusterRoleBinding`:** Binds permissions cluster-wide.
- **`ServiceAccount`:** Subject representing a workload receiving bound permissions.

Example job needing **read access to a single ConfigMap** via the Kubernetes API:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-config-watcher
  namespace: orders
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-orders-runtime-config
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-runtime"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-watcher-reads-runtime
  namespace: orders
subjects:
  - kind: ServiceAccount
    name: orders-config-watcher
    namespace: orders
roleRef:
  kind: Role
  name: read-orders-runtime-config
  apiGroup: rbac.authorization.k8s.io
~~~

Deliberately tight scope: `get` only (no create/update/delete); only ConfigMap `orders-runtime`; only namespace `orders`; no `get/list/watch secrets`, `pods/exec`, or `cluster-admin`.

If `list`/`watch` is needed, verify how the API enforces `resourceNames` and field selectors; a `get` rule does not automatically permit all watch patterns.

**Applications reading ConfigMaps or Secrets via env vars or volume mounts do not need RBAC `get` permissions on those objects.** Kubelet and controllers handle mounting per Pod spec. Granting `get secrets` to every ServiceAccount just to use `secretKeyRef` is a severe least-privilege violation.

## 9. Workload Identity and Cloud IAM

Microservices often access cloud object storage, managed databases, queues, secret managers, or KMS. An older practice stored long-lived cloud access keys inside Kubernetes Secrets mounted into Pods. Long-lived static credentials are easy to leak and hard to revoke.

**Workload identity** lets a workload prove its identity and obtain short-lived tokens/credentials from a trusted provider. Depending on the platform, a Kubernetes ServiceAccount federates with cloud IAM via OIDC or platform Pod identity mechanisms.

~~~text
Pod: order-service
   |
   v
Kubernetes ServiceAccount/orders-api
   |
   | workload identity token (scoped audience and expiration)
   v
Identity provider / cloud token service
   |
   | verifies issuer, subject, audience, trust policy
   v
Cloud IAM role/service identity
   |
   | issues short-lived token with scoped permissions
   v
Object Storage / Secret Manager
~~~

Keep these distinctions clear:

1. Kubernetes RBAC governs the **Kubernetes API**.
2. Cloud IAM governs **cloud resources**.
3. A `ServiceAccount` can anchor federated identity, but grants no cloud permissions on its own.
4. Annotations, admission webhooks, projected tokens, and trust policies vary across cloud providers.
5. Changing Kubernetes RBAC does not automatically change cloud IAM permissions, and vice versa.

If `orders-api` only needs to read objects under prefix `reports/orders/`, do not grant read/write on the entire bucket. If it needs one secret in the secret manager, do not grant permission to list all secrets. Development, staging, and production must use distinct identities.

### 9.1. Short-Lived Tokens and Audience

Projected ServiceAccount tokens can specify a target audience and bounded lifetime:

~~~yaml
volumes:
  - name: workload-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            audience: "identity.example.internal"
            expirationSeconds: 3600
containers:
  - name: orders-api
    volumeMounts:
      - name: workload-token
        mountPath: /var/run/workload-identity
        readOnly: true
~~~

This is an abbreviated snippet inside a Pod `spec`. The `audience` must match the verifier; a projected token grants neither Kubernetes nor cloud permissions by itself. Never copy tokens into logs, baggage headers, or messages. SDKs must reload rotated tokens; short lifetimes reduce blast radius but do not replace IAM policies, `NetworkPolicy`, or access monitoring.

## 10. Implementation Example: Order Service

Suppose `order-service` runs in namespace `orders`, needing the Inventory URL, Payment timeout, and platform-provided DB credentials. It does not call the Kubernetes API.

### 10.1. Namespace and ConfigMap

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orders
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config-v1
  namespace: orders
data:
  INVENTORY_BASE_URL: "http://inventory.orders.svc.cluster.local:8080"
  PAYMENT_TIMEOUT_MS: "300"
  ORDER_EVENTS_TOPIC: "order-events"
~~~

### 10.2. Dedicated ServiceAccount

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: orders
automountServiceAccountToken: false
~~~

Because the app does not call the Kubernetes API, no RoleBinding to read Secrets or ConfigMaps is granted. Pods still receive referenced Secrets per spec as long as the deployer holds deployment authority and kubelet mounts them as designed.

### 10.3. Platform-Provided Secret

Assume secret management created `orders-db-credentials` in namespace `orders` with key `password`. Production may use a secret sync controller or external secret store; never put real credentials in Deployment files.

~~~text
Kubernetes Secret:
  name      = orders-db-credentials
  namespace = orders
  key       = password

The value never appears in Git, docs, CI stdout,
or application logs.
~~~

### 10.4. Deployment Referencing Explicit Keys

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      containers:
        - name: api
          image: registry.example.invalid/orders-api@sha256:<verified-digest>
          ports:
            - containerPort: 8080
          env:
            - name: INVENTORY_BASE_URL
              valueFrom:
                configMapKeyRef:
                  name: orders-config-v1
                  key: INVENTORY_BASE_URL
            - name: PAYMENT_TIMEOUT_MS
              valueFrom:
                configMapKeyRef:
                  name: orders-config-v1
                  key: PAYMENT_TIMEOUT_MS
            - name: ORDER_EVENTS_TOPIC
              valueFrom:
                configMapKeyRef:
                  name: orders-config-v1
                  key: ORDER_EVENTS_TOPIC
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: password
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 5
          resources:
            requests:
              cpu: "100m"
              memory: "256Mi"
            limits:
              memory: "512Mi"
~~~

This manifest is illustrative; replace the placeholder image digest, add `securityContext`, tune resources, apply cluster policies, and verify Actuator readiness endpoints are enabled. Never deploy with literal `<verified-digest>`.

Design intent: every key is explicitly mapped; DB credentials stay isolated from the image and ConfigMap; the Pod uses a dedicated identity without mounting an unnecessary API token. If using projected-token workload identity, align token settings with the provider and Pod spec.

## 11. Env Vars vs. Volumes: Choosing by Update Behavior

| Criterion | Environment Variables | Mounted Files / Volumes |
|---|---|---|
| Best suited for | Small keys, startup-only configs | Certificates, file-based keys, multi-line configs |
| How read | `System.getenv` or config binding | File I/O / keystore loading |
| Updates while Pod is running | **Does not update** env inside running processes | ConfigMap/Secret volumes update after sync delay |
| App reload | Requires Pod restart / new rollout | Does not reload unless the app explicitly watches/reloads |
| Exposure surface | Process environment | Filesystem and container file permissions |
| File mode control | N/A | `defaultMode`, UID/GID, mount options, `fsGroup` |
| Sharing across containers | Configured per container | Configured per `volumeMount` on each container |

Notes:

- Kubernetes propagates ConfigMap/Secret volume updates eventually; updates are not instantaneous.
- Files mounted using `subPath` **do not receive automatic updates** like regular volume mounts.
- Environment variable changes require a new Pod or rollout to pick up updated Secret/ConfigMap values.
- An updated file on disk does not cause TLS clients, connection pools, or SDKs to reload automatically; verify app behavior.
- For high-impact configuration changes, versioned rollouts with health checks are often safer and easier to audit than silent in-place swaps.

## 12. Version and Validate Configuration Changes

Non-secret config edits can still cause outages. Lowering `PAYMENT_TIMEOUT_MS` from `800` to `100` can trigger timeouts and retry storms; changing an endpoint URL can route traffic to the wrong dependency.

Design practices:

1. Define every key's name, data type, units, valid range, and semantics.
2. Provide defaults only when missing values remain safe.
3. Fail fast on missing required keys or malformed values.
4. Establish clear precedence across env vars, files, config servers, and CLI args.
5. Record config revisions and authors without logging secret values.
6. Roll out high-impact config updates via canary or rolling deployments.
7. Maintain config rollback procedures and verify apps actually loaded the reverted version.
8. Monitor SLOs, dependencies, timeouts, and error rates after config changes.

Spring Boot example:

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

@Validated
@ConfigurationProperties(prefix = "orders")
public record OrdersProperties(
        @NotBlank String inventoryBaseUrl,
        @Min(50) @Max(30000) int paymentTimeoutMs
) {}
~~~

Ensure `@ConfigurationProperties` scanning/enabling and Jakarta validation dependencies are active. Properties bind from `orders.inventory-base-url` and `orders.payment-timeout-ms`; verify exact environment variable binding rules for your framework version. Never expose secrets in `toString()` if a properties class holds credentials.

## 13. Rotating Secrets Safely

Secrets expire, leak, or require rotation by policy or ownership changes. Rotation requires coordinating two timelines: **when applications adopt the new value** and **when backends stop accepting the old value**.

Example database credential rotation:

~~~text
T0:   Application uses credential A
T1:   Provision least-privilege credential B
T2:   Secret manager/cluster delivers B to workload
T3:   Rollout/reload so active clients adopt B
T4:   Verify all replicas and jobs are using B
T5:   Revoke credential A
T6:   Verify zero remaining access using A
~~~

If a backend permits only a single active password at a time, use two temporary dual accounts with matching privileges, short-lived tokens, or a backend-supported rotation sequence. Never assume every database supports two concurrent credentials on one user.

### Easily Forgotten Places

- Connection pools holding long-lived sessions authenticated with A.
- Pods reading env vars that have not rolled out yet to pick up B.
- TLS certificate files updated on disk while HTTP clients fail to reload.
- Cloud SDKs caching tokens until expiration.
- Infrequently running broker consumers or scheduled jobs still using A.
- Secondary regions or clusters not yet rolled out.
- Canaries running B while background workers still run A.

A `Ready` Service does not prove rotation succeeded. Verify live dependency authentication and check the state of jobs and consumers. Never write raw credentials to release records; log only secret references or version identifiers per policy.

### Rollbacks During Rotation

An image rollback may still need to stay compatible with the newer secret version. Never re-enable a compromised or revoked credential solely to make an older image work. For irreversible rotations, plan to roll forward while keeping active versions aligned with valid transition-window credentials.

## 14. Encryption, Backups, and Access Boundaries

Protecting Secrets spans multiple layers:

- **At rest in cluster:** Encrypt sensitive data in API server/etcd storage per policy; protect etcd backups equally.
- **At rest externally:** Secret managers enforce encryption, auditing, and resource-scoped access.
- **In transit:** Enforce TLS and authentication for Kubernetes API and secret manager communication.
- **In memory:** Values reside in process memory; prevent uncontrolled logging and core/heap dumps.
- **On node:** Kubelet materializes data for Pods; node or runtime compromise exposes running workloads.
- **In telemetry:** Never log env dumps, secret files, authorization headers, projected tokens, or URLs embedding credentials.
- **Across backups:** Secrets can persist inside snapshots, restores, and log archives; enforce retention controls.

Encryption in etcd does not substitute for Pod creation controls, RBAC, admission policies, or node hardening. A principal allowed to create Pods in a namespace can potentially mount Secrets in that namespace even without direct `get secret` API permissions unless additional restrictions block it.

## 15. Pod Creation Privileges Can Indirectly Expose Secrets

A common privilege flaw: blocking `get secrets` while allowing developers to create arbitrary Pods inside a namespace holding sensitive Secrets.

When auditing privileges, check:

- Who can create or modify Deployments, StatefulSets, Jobs, and Pods?
- Who can change a workload's `serviceAccountName`?
- Who can run `exec`, launch ephemeral debug containers, view logs, or inspect Pod filesystems?
- Who can configure secret references or projected tokens?
- Who can attach a ServiceAccount federated with broad cloud IAM roles?
- Do admission policies restrict allowed Secret references and ServiceAccounts per workload?

Least privilege covers **workload deployment rights**, not just direct Secret reads. Namespaces organize resources but do not form a complete security boundary on their own; multi-tenant security requires node isolation, network policies, IAM, and admission controls.

## 16. `imagePullSecrets` vs. Application Secrets

To pull images from a private registry:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-image-example
  namespace: orders
spec:
  imagePullSecrets:
    - name: registry-pull
  containers:
    - name: api
      image: registry.example.invalid/orders-api:1.2.3
~~~

`imagePullSecrets` allow kubelet and the container runtime to authenticate with the registry—they are not application DB passwords. Some platforms provide native node/registry identity, eliminating per-namespace Docker-config Secrets.

Never grant registry push rights to a runtime that only needs pull access. Separate registry, database, broker, and cloud API credentials so a compromise in one place does not unlock every system.

## 17. Verifying RBAC After Deployment

Verification commands:

~~~bash
# Check which ServiceAccount a Deployment uses
kubectl -n orders get deployment orders-api -o yaml

# Check whether orders-api can read Secrets via Kubernetes API
# Caller needs impersonate permission to use --as
kubectl auth can-i get secrets \
  --as=system:serviceaccount:orders:orders-api \
  -n orders

# Check whether watcher can read the target ConfigMap
kubectl auth can-i get configmaps/orders-runtime \
  --as=system:serviceaccount:orders:orders-config-watcher \
  -n orders
~~~

Expected result: `orders-api` is denied reading Secrets via the Kubernetes API; `orders-config-watcher` can read only its granted ConfigMap. If `--as` fails because the tester lacks impersonation rights, you cannot conclude anything about the ServiceAccount's permissions. Kubernetes RBAC also does not reflect cloud IAM or indirect Secret mounting via Pod creation rights.

Never run `kubectl get secret -o yaml` in CI logs just to check existence; output contains easily decoded base64 data. Verify existence via authorized metadata checks or references instead.

## 18. Knowing Which Configuration Version Is Actually Running

Common operational trap:

~~~text
ConfigMap updated at 10:00
  |
  v
Old Pod still runs with env loaded at 09:00
  |
  v
Operator checks new ConfigMap and assumes app picked it up
~~~

Mitigations:

1. Version ConfigMap names or append content hashes, e.g., `orders-config-v2`.
2. Update the Pod template to reference the new name, triggering a rolling update.
3. Record non-secret config revisions/checksums in release metadata.
4. Log only non-sensitive startup metadata: config version, environment, and build ID.
5. For Secrets, log reference/version IDs if policy allows—never raw values or guessable hashes.
6. Monitor Pod status and runtime health to confirm the new revision is active.

Never assume updating a ConfigMap or Secret object in the cluster means every Pod has reloaded it. Tie health/revision reporting to the running application, not cluster object timestamps.

## 19. Docker Compose and Development Environments

Outside Kubernetes, Docker Compose supports `environment`, `env_file`, `secrets`, and `configs` depending on mode. Local example:

~~~yaml
services:
  orders:
    image: orders-api:local
    environment:
      ORDERS_INVENTORY_BASE_URL: "http://inventory:8080"
      ORDERS_PAYMENT_TIMEOUT_MS: "800"
    # Test credentials are supplied through a separate dev mechanism.
    # Never commit production tokens or passwords into Compose files.
~~~

`env_file` and `.env` are convenient, yet **do not protect secrets automatically**. If files contain credentials, restrict file permissions, keep them out of Git, never echo them in CI logs, and use synthetic test data. Never issue production credentials for local debugging, which widens exposure onto developer laptops.

## 20. Secrets Do Not Replace Service-to-Service Authentication

Suppose Order calls Payment. You could share a static long-lived API key from a Secret, or use workload identity to obtain short-lived tokens scoped by audience and claims. The second pattern generally reduces risk when supported by infrastructure and APIs.

~~~text
Order Pod
  -> valid workload identity
  -> token issuer issues short-lived token
  -> Payment API verifies signature and enforces permissions
~~~

The receiving server must validate signature, issuer, audience, expiration, and authorization claims. Never treat a Kubernetes ServiceAccount JWT as a universal bearer credential for every downstream: each API must explicitly accept its designated issuer and audience.

Distinguish clearly:

- **Authentication:** Workload proves who it is.
- **Authorization:** Workload is allowed to perform an action on a resource.
- **Secret:** May support authentication, yet does not define authorization policy.
- **Policy:** Governs who may request tokens, scopes, conditions, and lifetimes.

Even inside the same cluster, do not assume internal networking is a complete security boundary; mTLS, mesh policies, and application-level authorization may still be required.

## 21. Separating Build, Deploy, and Runtime Identities

Pipelines normally need three distinct permission sets:

- **Build identity:** Read source, run tests, build images, push to registry.
- **Deploy identity:** Create/update manifests and Deployments in the target environment.
- **Runtime identity:** Pod accesses allowed Kubernetes APIs, cloud resources, or dependencies.

~~~text
CI Build Runner
  | push immutable image
  v
Registry
  | digest
  v
GitOps Deployment Controller
  | apply allowed manifests
  v
Kubernetes API
  | create/update Pods
  v
Runtime ServiceAccount
  | cloud IAM/API permissions
  v
Application dependencies
~~~

A builder pushing to the registry needs no read access to production DB Secrets. A runtime Pod reading object storage needs no permission to update Deployments. A deploy identity modifying namespace manifests needs no direct access to business data.

### Recommended CI/CD Gates

- Manifests contain no raw secrets, tokens, or private keys.
- ConfigMaps hold only non-secret fields matching schema contracts.
- Deployments do not rely on an overly permissive `default` ServiceAccount.
- `automountServiceAccountToken` matches actual workload need.
- Roles/ClusterRoles avoid unjustified wildcard resources or verbs.
- No unnecessary `cluster-admin` or `secrets list` grants.
- Admission controls enforce allowed ServiceAccounts, image registries, and Secret references.
- Image digests and config revisions match tested artifacts.
- Secret references exist without printing secret payloads in logs.
- Readiness checks and rollout/rollback plans handle bad configs safely.
- Dev, staging, and prod identities and secrets remain strictly isolated.

## 22. Handling Missing Configurations and Permission Errors

| Scenario | Symptom | Investigation Path |
|---|---|---|
| Wrong ConfigMap/Secret name or key | Pod fails container creation, often `CreateContainerConfigError` | Namespace, object name, and exact key |
| Config value has invalid type | Application fails startup | Validation messages naming key and expected type |
| Secret updated but env unchanged | Old Pods keep using old credentials | Rollout/restart or explicit reload strategy |
| Missing RBAC | `403 Forbidden` from Kubernetes API | Subject, namespace, verb, resource, API group |
| Cloud IAM misconfigured | Access denied from cloud service | Issuer, subject, audience, IAM policy scope |
| Token expired | Auth failures after running for some time | SDK token refresh and projected token rotation |
| Wrong Secret file permissions | App cannot read cert/key file | File mode, UID/GID, mount path |
| Wrong namespace | Pod cannot see Secret | Provision object in the workload's namespace |
| App crash/restart | `CrashLoopBackOff` | Redacted logs, config validation, dependencies |
| Secret manager unavailable | Refresh timeouts or slow startup | Timeouts, caching, bounded retries, recovery path |

Logs should look like:

~~~text
Failed to start orders-api:
config ORDERS_PAYMENT_TIMEOUT_MS must be 50..30000
secret reference orders-db-credentials/password unavailable
identity exchange failed: category=AUDIENCE_MISMATCH
~~~

Never log `DB_PASSWORD=...`, raw JDBC URLs containing passwords, JWTs, or full environment dumps. Secret/key names must also follow internal disclosure policies, though they are far safer than raw secret values.

## 23. Hardening Pods Even After Secrets Are Mounted

Ultimately, the running process must access its secrets; an attacker able to inspect process memory or files can read them. Mitigations to limit impact:

- Run containers as non-root users whenever compatible.
- Drop Linux capabilities and restrict filesystem writes.
- Use `readOnlyRootFilesystem` where supported by the app.
- Restrict `exec`, debug, and ephemeral containers via RBAC.
- Never mount Secrets into sidecars that do not need them.
- Mount Secrets only into the specific container that requires them.
- Restrict egress traffic with `NetworkPolicy` if supported by the CNI.
- Use workload identity with narrow resource scopes and short-lived tokens.
- Protect heap/core dumps and traces that may capture credentials.
- Use admission policies to forbid workloads from attaching privileged ServiceAccounts.

Containers inside a multi-container Pod share configured resources. Never assume a Secret mounted in one container is completely invisible to sibling containers if the Pod or node is compromised; evaluate your concrete threat model.

## 24. Testing in a Realistic Runtime Environment

Syntactically valid manifests do not prove the app receives the right configs/secrets or holds minimal permissions.

### 24.1. Configuration

- New Pods start cleanly with all required keys present.
- Missing critical keys fail clearly rather than falling back to unsafe defaults.
- Invalid types or out-of-range values are rejected before serving traffic.
- Staging cannot accidentally point at production endpoints.
- Env-based ConfigMap updates require a rollout to apply new values.
- Volume updates trigger expected app reloads within sync delays.
- Config store outages do not cause apps to skip critical validation.

### 24.2. Secrets

- App retrieves credentials via the designated reference.
- Zero raw secrets appear in image layers, Git manifests, CI logs, crash logs, traces, or metrics.
- Missing or revoked secrets produce safe, categorized errors.
- Post-rotation, every replica and job uses the new version.
- Revoking old credentials does not break infrequently running workers.
- Env, volume, and `subPath` behave as designed.
- Secret manager outages hit bounded timeouts and recover cleanly.

### 24.3. Identities and Permissions

- Pods run with their assigned ServiceAccounts.
- Apps not calling the Kubernetes API hold zero API permissions.
- Workloads read/write only authorized cloud resources.
- **Unauthorized** actions are genuinely denied.
- Invalid token audiences or subjects are rejected.
- Staging ServiceAccounts cannot access production resources.
- Pod-creation rights cannot bypass Secret or ServiceAccount policies.
- Expiring tokens refresh seamlessly when required by integrations.

Use synthetic credentials and test resources. Never attempt to read production Secrets or print secret values into logs to "prove" access works.

## 25. Case Study

System:

~~~text
Gateway
  |
  v
Order Service
  | \
  |  +--> Inventory Service (HTTP)
  |
  +-----> Payment Provider (external HTTPS)
  |
  +-----> PostgreSQL
  |
  +-----> Kafka: OrderCreated
             |
             v
       Notification Worker
~~~

Requirements:

1. Order needs Inventory endpoint, Payment timeout, Kafka topic name, and PostgreSQL password.
2. Notification Worker needs email-sending credentials.
3. An invoice job archives PDFs to cloud object storage.
4. One immutable image runs across dev, staging, and prod.
5. Payment credentials must rotate without cluster downtime.
6. HTTP services do not call the Kubernetes API.
7. The team wants visibility into the active config revision on each Pod.

**Questions:**

1. Classify each input into ConfigMap, Secret, or workload identity.
2. Which ServiceAccounts should be created for Order, Notification Worker, and the invoice job?
3. Does Order need `get secrets` permission just because it uses `secretKeyRef`?
4. When the DB Secret changes while Pods read it via env vars, what action is needed?
5. Should the invoice job use long-lived cloud keys or workload identity if supported?
6. How do you roll back an image without reusing a revoked credential?
7. What privileges must be audited for developers allowed to edit Deployments in the namespace?
8. If a config volume updated on disk yet the app has not reloaded it, can rollout be declared complete?

**Reference answers:**

- ConfigMap: Inventory URL, Payment timeout, Kafka topic, config version.
- Secret: PostgreSQL password and email provider key, isolated per workload and environment.
- Workload identity: dedicated identity for the invoice job bound to IAM allowing writes only to the target bucket/prefix.
- Each workload gets its own ServiceAccount rather than sharing a broad identity.
- Do not grant `get secrets` to a Pod merely to mount `secretKeyRef`.
- Env vars require rolling out/restarting Pods; rotation needs a safe overlap transition window.
- Rolling back code/config differs from rolling back secrets; never restore compromised/revoked credentials.
- Audit Pod create/patch permissions, ServiceAccount selection, `exec`, Secret references, and admission rules.
- Only consider config applied once runtime revision and health confirm it, not merely when the cluster object changes.

## 26. Common Mistakes

1. **Putting passwords in ConfigMaps or Git:** Move to a secret manager and references.
2. **Believing base64 is encryption:** Enforce RBAC, encryption at rest, auditing, and retention controls.
3. **Baking configs/credentials into images:** Breaks environment immutability; inject runtime inputs instead.
4. **Granting `get/list secrets` to every ServiceAccount:** Mounting Secrets does not require API read access.
5. **Using a broad `default` SA:** Create per-workload identities and constrain deploy privileges.
6. **Conflating Kubernetes RBAC with cloud IAM:** Verify and manage both independently.
7. **Auto-mounting API tokens on every Pod:** Disable automount unless required by the workload or integration.
8. **Assuming Secret updates instantly refresh apps:** Env vars never auto-refresh; mounted files require app reload logic.
9. **Using `subPath` and expecting auto-updating Secrets:** Account for the Kubernetes exception and restart when needed.
10. **Revoking old credentials too early:** Confirm all replicas and background jobs moved to the new version first.
11. **Treating namespaces as absolute isolation:** Check node isolation, admission policies, and cloud IAM.
12. **Logging environment vars or tokens while debugging:** Log only error categories and config versions.
13. **Sharing one cloud access key across all services:** Use dedicated, least-privilege workload identities.
14. **Never testing denied actions:** Narrow-looking YAML does not prove narrow runtime enforcement.
15. **Confusing `imagePullSecrets` with runtime credentials:** Registry and application credentials serve separate purposes.
16. **Editing production configs without history:** Version changes and roll out deliberately.

## 27. Rollout Process for a Microservices Project

**Step 1 — Inventory runtime inputs:** List endpoints, ports, timeouts, flags, DB credentials, certificates, brokers, and cloud resources, classifying sensitivity.

**Step 2 — Define a configuration contract:** Specify keys, types, defaults, valid ranges, reload/restart requirements, and missing-key behavior.

**Step 3 — Separate secrets from artifacts:** Images carry code; ConfigMaps hold non-secret config; secret managers/Secrets hold environment-scoped credentials.

**Step 4 — Design identities:** One ServiceAccount per workload; disable API token automount unless required; federate cloud access via workload identity.

**Step 5 — Enforce least privilege:** RBAC for Kubernetes API, IAM for cloud, dedicated roles for databases/brokers. Audit deploy and Pod-creation paths too.

**Step 6 — Plan rotation:** Define versioning/expiry, delivery mode (env/volume/runtime fetch), reload, overlap period, revocation, and recovery.

**Step 7 — Enforce CI/CD / GitOps checks:** Validate schemas, policies, image digests, and Secret references without leaking raw values in logs or Git.

**Step 8 — Test thoroughly:** Startup, health, access denials, token audiences, rotation, rollback, and telemetry redaction.

**Step 9 — Monitor operations:** Track release/config revisions safely, error categories, secret expiry alerts, and access anomalies.

**Step 10 — Prune stale permissions:** When removing a dependency, clean up unused config keys, Secret references, RBAC rules, IAM roles, and credentials.

## 28. Conclusion

Managing configuration, secrets, and service accounts in microservices requires coordinating **runtime inputs**, **credential lifecycles**, and **identity permissions**. ConfigMaps hold non-secret settings; Secrets and secret managers protect sensitive values; ServiceAccounts and workload identities identify workloads, while RBAC and IAM govern what they may do.

Sound architecture keeps images immutable, injects environment-appropriate inputs, enforces least privilege, verifies which config revision apps actually apply, and rehearses secret rotation and revocation. A `Running` Pod proves only that a process started; operational readiness requires verifying **the right configuration, the right Secret version, the right identity, and the right permission scope**.
