# Centralized Configuration Distribution and Minimizing Startup Dependencies

> **Context:** Software Architecture · Microservices · Configuration and Secrets  
> **Objective:** Design consistent configuration distribution across multiple services while controlling risks when the Config Server, Secret Manager, or network is unavailable at application startup.

## 1. Why Can Centralized Management Create Startup Dependencies?

Consider an e-commerce system composed of **Order Service**, **Payment Service**, **Inventory Service**, and **Notification Service**. Each service needs environment-specific configuration: connection URLs, timeouts, retry limits, topic names, business thresholds, feature flags, certificates, and secrets.

When values are set manually inside each container, operators struggle to see which version is running, who changed what, and why two instances behave differently. **Centralized configuration management** unifies the data source, access control, change tracking, validation, and version distribution.

However, if every Pod must connect to the Config Server before creating its application context, **the Config Server becomes a hard startup dependency**. If a node fails or the cluster autoscales while the Config Server is down, new Pods may fail to start even though existing Pods continue running fine with previously loaded configuration.

> **Key distinction:** Even though the Config Server is not on the per-request serving path, it can still dictate **the ability to start and replace instances**. That is a resilience risk that testing requests only while the system is already up will miss.

The architectural goal is **centralized governance** without forcing every application to depend directly on a remote configuration endpoint during every operational phase.

## 2. Classifying Configuration Before Choosing a Distribution Mechanism

Not all values should be treated as the same kind of data.

| Category | Examples | Characteristics | Distribution Direction |
|---|---|---|---|
| **Stable deployment config** | Service name, region, port, platform endpoints | Changes infrequently per release | Deployment manifests, env, versioned files |
| **Behavioral config** | HTTP timeouts, retry budgets, batch sizes | Can alter business behavior | Schema-validated config repository with rollout |
| **Feature flags** | Enable new checkout flow for 10% of customers | Changes frequently, per cohort | Flag SDK/service with cache and fallback |
| **Secrets** | Database passwords, API credentials, private keys | Sensitive, governed by read permissions and rotation | Secret Manager or protected secret provisioning |
| **Security policies** | Trusted issuer/audience, MFA requirements, denylist | Missing/wrong values create vulnerabilities | Authenticated source, validation, fail-closed |
| **Dynamic service discovery** | Healthy Order API instances | Changes with topology | DNS, service discovery, mesh |
| **Business data** | Inventory levels, order prices, payment state | Transactional source of truth | Databases/domain services, never Config Server |

**Regular configuration is not the same as secrets.** Timeouts can live in a Git repository; passwords and private keys need dedicated management. Encrypting a secret in Git is insufficient without defining decryption permissions, key locations, rotation history, and revocation.

**Configuration is also not business data.** Never use a Config Server in place of an Order Database simply because values change over time.

## 3. Architectural Roles: Control Plane and Data Plane

~~~text
             +-------------------------------+
             | Approved config source        |
             | Git / policy repository       |
             +---------------+---------------+
                             |
                             v
             +-------------------------------+
             | Config control plane          |
             | review, validate, version     |
             | authorize, publish, audit     |
             +------+----------------+-------+
                    |                |
          config snapshots      secret references
                    |                |
                    v                v
          +----------------+  +------------------+
          | Config API /   |  | Secret Manager   |
          | GitOps / agent |  | issuance/rotation|
          +-------+--------+  +--------+---------+
                  |                    |
            push/pull/inject      trusted identity
                  |                    |
             +----+--------------------+-----+
             |          |                   |
             v          v                   v
          Order       Payment            Inventory
          Service     Service            Service
          active      active             active
          snapshot    snapshot           snapshot
             |          |                   |
             +----------+-------------------+
                       data plane
~~~

- **Source of truth:** where owners approve each key, schema, and target environment.
- **Control plane:** responsible for versioning, policy checks, read/write authorization, auditing, and distribution.
- **Consumers:** each service verifies the source, schema, version, and constraints of configuration before applying it.
- **Active snapshot:** the verified set of values currently in use by the service. Business requests should read from an in-memory or local runtime snapshot instead of repeatedly querying the Config Server.
- **Secret plane:** issues secrets based on workload identity, lifetimes, and permissions. It can operate independently of the general config store.

Centralized management centralizes **governance** of a configuration source; it does not require **runtime lookups** to be centralized. A service can receive validated configuration from the deployment pipeline and keep serving even during a Config Server outage.

## 4. Common Distribution Models

| Model | How It Works | Advantages | Limitations |
|---|---|---|---|
| **Build/deploy-time injection** | Pipeline/controller prepares files, env, manifests, or volumes before Pod boot | Startup does not require remote config calls; rollback ties cleanly to releases | Changes typically require rollout/restart |
| **Pull at startup** | Application calls Config Server to build property sources | Unified governance, profile-based config | Config Server and network become boot dependencies |
| **Periodic pull** | Client polls or long-polls for versions | Supports runtime updates | Needs caching, TTLs, stale handling, and poll-storm protection |
| **Push/event-driven** | Publisher notifies of new versions; consumer fetches and applies | Fast updates, reduces polling | Lost/duplicate/reordered events; requires resync |
| **Sidecar/agent** | Agent fetches config and exposes snapshot via local file/socket | Decouples distribution from the app | Agent still must bootstrap, verify, and cache properly |
| **Kubernetes ConfigMap/Secret** | Kubernetes injects env vars or mounts files | Orchestration integration | Env vars do not auto-update; file updates do not auto-reload apps |
| **Feature flag SDK** | SDK loads evaluation rules and maintains a cache | Supports cohorts, rollouts, and kill switches | Offline defaults and consistency must be designed |

Choose mechanisms based on **change frequency**, **sensitivity**, **distribution latency**, **consistency requirements**, **stale-config tolerance**, and **startup SLOs**.

A single system can combine mechanisms: versioned ConfigMaps for timeouts, a Secret Manager for credentials, DNS/mesh for service discovery, and a flag SDK for feature rollouts.

## 5. Bootstrap Dependencies and Dependency Cycles

An application needs a minimal set of values to reach the configuration store: Config Server URL, environment, CA/trust bundle, workload identity, connection timeouts, and potentially credentials.

If those values exist only inside the Config Server itself, a dependency cycle emerges:

~~~text
App must know URL + identity to reach Config Server
                         |
                         v
URL + identity can only be downloaded from Config Server
                         |
                         v
Cannot bootstrap deterministically
~~~

You need a small, stable **bootstrap root** supplied by an independent trusted source: deployment metadata, internal DNS, workload identity, trust bundles, infrastructure-provisioned volumes, or equivalent. Avoid long chains like **app → service discovery → config service → secret service → another app** where every link must succeed at startup.

Example illustrating application-defined bootstrap configuration:

~~~yaml
app:
  bootstrap:
    environment: prod
    config-endpoint: https://config.internal.example
    connection-timeout: 2s
    read-timeout: 3s
~~~

The **`app.bootstrap.*`** properties are illustrative and are not natively interpreted by Spring Boot. Application code or a bootstrap library must handle them.

A solid bootstrap root answers: **which service and environment configuration am I connecting to, under what identity, and how do I verify the server is a trusted source?**

## 6. Classifying Dependencies: Required vs. Temporarily Missing?

### 6.1. Hard Dependencies: Cannot Serve Without Them

Examples:

- The application must verify JWTs but lacks a trusted issuer/audience.
- Valid credentials are unavailable to perform database write transactions.
- A mandatory payment provider address is missing from the checkout path.
- Incorrect tenant/region config could write data into the wrong region.
- A required schema version needed to interpret data is missing.

When a hard dependency is missing, the service must **fail closed** for the affected functionality: never accept arbitrary tokens, never skip TLS verification, and never guess the wrong environment. Depending on architecture, the process can abort boot or start up with **`readiness = false`** / the corresponding feature disabled.

A hard dependency on **configuration data** does not necessarily require calling a **remote Config Server** at boot: a pipeline-provisioned, validated snapshot can serve as a valid source.

### 6.2. Soft Dependencies: Safe Fallbacks Exist

Examples: logging levels, UI flags, sampling rates, tested default HTTP timeouts, or batch sizes for non-critical background jobs.

If the remote source is unreachable, the service can use a **tested default** or a policy-compliant **last-known-good snapshot (LKG)**, record a degraded state, and schedule subsequent updates.

**Never treat a setting as optional merely to get the Pod into `Running` state.** Fallback values must make business sense, be time-bounded, and preserve safety guarantees.

### 6.3. Readiness Reflects Actual Serving Capability

An instance can have **`liveness = UP`** while **`readiness = DOWN`**. Liveness asks whether the process is alive; readiness asks whether it is fit to receive traffic.

For example, Notification Service failing to fetch a new email UI flag can still send emails using its current template if policy allows. Conversely, Payment Service lacking the key to verify caller identities must not accept payment requests as if everything were normal.

## 7. Designing to Avoid Remote Dependencies on Every Boot

Several measures can be combined:

1. **Pre-provision configuration in the release:** the pipeline fetches, validates, and packages/attaches the appropriate snapshot before creating Pods.
2. **Keep active configuration local:** business requests read a validated local snapshot without depending on the Config Server on the request path.
3. **Decouple runtime refresh from startup:** non-critical config refreshes run after boot or via a dedicated agent; fetch timeouts do not automatically kill the process.
4. **Guard hard dependencies with readiness:** missing or invalid mandatory configuration prevents serving traffic.
5. **Bound bootstrap deadlines:** remote fetches need explicit timeouts and bounded retries with backoff and jitter.
6. **Apply distinct policies per key group:** logging has different fallback rules than secrets, authentication, and financial policies.
7. **Preserve scaling capability:** new Pods need a path to obtain a valid snapshot when the remote source is unavailable.

For instance, if the Config Server goes down, 12 existing Pods with valid configuration in RAM will continue serving requests per policy. However, if a node fails, replacement Pods **do not inherit that RAM snapshot**. Your design must provide a valid local artifact/volume/cache for **cold starts**, or accept that new Pods stay not-ready until the mandatory source recovers.

## 8. Last-Known-Good Snapshots and Their Limits

An **LKG** is a snapshot previously fetched from a trusted source that **passed validation** before activation. It reduces reliance on the configuration service during connectivity losses.

A well-formed LKG includes metadata:

~~~json
{
  "service": "order-service",
  "environment": "prod",
  "region": "ap-southeast-1",
  "configVersion": "order-prod-v17",
  "schemaVersion": 3,
  "generatedAt": "2026-11-12T00:30:00Z",
  "values": {
    "paymentTimeoutMs": 1500,
    "paymentMaxAttempts": 2,
    "inventoryTimeoutMs": 800
  }
}
~~~

Fields that must be verified:

- **Correct service/environment/tenant/region:** never apply staging config to production or another tenant.
- **Compatibility with the binary version:** schema v2 may not satisfy code requiring schema v3.
- **Within TTL/max staleness:** staleness limits must fit each key category rather than using one global TTL for everything.
- **Integrity and origin:** verify hashes, signatures, or threat-model-appropriate protections; trusting a filename alone leaves files vulnerable to tampering.
- **No expired or revoked secrets:** secret leases and revocations remain binding even if a snapshot file persists on disk.
- **Storage accessible to new Pods:** in-memory state of old Pods does not help new Pod cold starts; provisioned artifacts, volumes, or agents are needed.

**LKG is not a universal default for secrets and security policies.** If a credential is revoked or policy mandates a newer version by a deadline, continuing with an older version can be unsafe; fail closed or disable the affected feature.

### Atomic Snapshot Activation

Flow:

~~~text
Download snapshot version N
          |
          v
Verify source + integrity + service/environment binding
          |
          v
Parse + schema validation + cross-field constraints
          |
          v
Build immutable in-memory configuration object
          |
          v
Atomic swap (activeVersion = N)
          |
          v
Audit + metrics, retain prior version for permitted rollback
~~~

If the new snapshot fails at any step, **never apply it partially**: retain the full prior valid snapshot and report the status. Prevent a request from reading v17 timeouts alongside v18 retry budgets caused by updating individual fields separately.

## 9. Versioning, Rollouts, and Consistency

Configuration has two consistency layers:

- **Intra-instance:** related keys must be read from the same snapshot.
- **Inter-instance:** multiple Pods may run different versions during a rolling update.

For logging or certain timeouts, **eventual consistency** may be acceptable. For transaction fees, message encodings, partition mappings, or security policies, mixed versions can corrupt data.

Define a **compatibility window**:

- New binaries must understand older valid configs during rollout, or deploy only once new config is provisioned.
- New configurations must remain compatible with older instances still serving traffic.
- Breaking contract changes should use **expand → migrate → contract**, versioned protocols, or gated rollouts.
- Long-running workflows may need to **pin `configVersion`** so behavior does not shift mid-flight.

For example, checkout calculates fees under tariff v7 when creating an order; final settlement should not switch to tariff v8 just because a runtime refresh occurred mid-transaction. That may be a **business policy version** persisted on the transaction rather than a simple dynamic config key.

Never assume a publisher can update multiple microservices **atomically**. The system should tolerate an observable **mixed-version interval**.

## 10. Spring Boot and Spring Cloud Config

With Spring Boot 3 and a compatible Spring Cloud version, a Config Client can load configuration from a Config Server via **Config Data import**.

Example for Order Service with remote config as a required dependency:

~~~yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:https://config.internal.example"
  cloud:
    config:
      label: release-2026-11-12
~~~

If remote config is an optional source **and the application already has sufficient defaults or a local snapshot**, you can use:

~~~yaml
spring:
  config:
    import: "optional:configserver:https://config.internal.example"
~~~

**Understand the exact limits of `optional:` import:**

- It **does not automatically provide an LKG cache**.
- It **does not verify schemas, compatibility, or tenant binding** on behalf of application logic.
- It **does not turn every remote value into an optional property**. Required properties must still be validated.
- It **does not automatically guarantee runtime refresh** for already-instantiated beans.
- Actual retry, fail-fast, and timeout behavior depends on the Spring Boot/Spring Cloud version, dependencies, and configuration. Verify against your target stack.

If required configuration is absent, the application should fail startup or report not-ready per policy rather than silently using dangerous defaults.

### 10.1. Validation During Configuration Binding

Design an immutable properties object:

~~~java
@ConfigurationProperties(prefix = "payment")
@Validated
public record PaymentProperties(
    @NotNull Duration timeout,
    @Min(1) @Max(3) int maxAttempts,
    @NotNull URI providerUrl
) {}
~~~

The application must enable **`@ConfigurationProperties`** registration, include the appropriate validation dependency, and implement cross-field checks. For example, total retry duration must stay below the business deadline, the provider URL must belong to the right environment, and timeouts must be positive.

A syntactically valid config with **`payment.maxAttempts = 99`** can still overload the system. Validation should exist at both the **publisher** and the **consumer**, because the consumer ultimately enforces runtime behavior.

### 10.2. Avoid Calling the Config Server on the Request Path

Pattern to avoid:

~~~java
@GetMapping("/orders/{id}")
OrderDto getOrder(@PathVariable UUID id) {
    int timeout = configServer.fetch("payment.timeout");
    return orderService.load(id, timeout);
}
~~~

Every request now depends on the latency and availability of the control plane. Replace this with a validated **active configuration snapshot** in memory; run fetching and refreshing on a separate flow.

## 11. Kubernetes ConfigMaps and Secrets: Essential Behaviors

**Injecting via environment variables:**

~~~yaml
env:
  - name: PAYMENT_TIMEOUT_MS
    valueFrom:
      configMapKeyRef:
        name: order-service-config
        key: paymentTimeoutMs
~~~

Values are passed to the process at startup. **Modifying a ConfigMap does not update environment variables in already running processes.** A restart/rollout or another runtime config mechanism is needed.

**Mounting as file volumes:** ConfigMap/Secret contents may be updated by Kubernetes after a delay, but the application must **actively re-read and safely apply them**. Mount styles such as **`subPath`** have different update semantics; never assume a changed file automatically refreshes Spring beans.

**Secrets:** Base64 encoding in a Kubernetes Secret **is not security encryption**. Enforce RBAC, etcd/API access controls, encryption at rest, auditing, and logging policies. If using External Secrets Operator or a CSI driver, understand how secret backend or controller outages affect **provisioning** and **rotation**.

**Versioned immutable ConfigMaps:** instead of mutating a key under a static name, pipelines can create ConfigMaps with a version/hash suffix and update deployment references during rollouts. This makes it obvious which Pod runs which configuration and ties rollbacks cleanly to releases.

## 12. Secrets and the Limits of Caching

A Secret Manager solves a different problem from a general Config Server: managing **sensitive data**, workload identities, ACLs, leases, rotation, auditing, and revocation.

An application retrieving payment credentials should:

1. Use **workload identity** or an appropriate machine-authentication mechanism instead of hardcoding bootstrap tokens in images.
2. Have read access only to secrets for its authorized service, environment, and tenant.
3. Never place credentials in query strings, logs, metric tags, or exception text.
4. Store credentials in memory or protected storage while minimizing copies.
5. Support **rotation**: update connection pools and clients on schedule, using overlap when supported by the provider.
6. Define behavior when the secret backend is down or when a secret lease expires/is revoked.
7. Never fall back to default credentials, disable TLS, or bypass authentication just because a fetch failed.

Secrets can have **short leases** or be revoked mid-run. An LKG snapshot for timeouts may remain valid while an old secret in the same snapshot has expired. Therefore, retention, TTL, and fallback policies for **secrets** must remain separate from **non-sensitive configuration**.

## 13. Runtime Refresh: Load and Verify Before Applying

If a service must change configuration without restarting, distinguish **receiving a new-version event** from **accepting that version**.

~~~mermaid
flowchart TD
  A["Publisher publishes configVersion N"] --> B["Polling or notification"]
  B --> C["Consumer downloads snapshot N"]
  C --> D["Verify source, schema, compatibility"]
  D --> E{"Is snapshot valid?"}
  E -->|Yes| F["Atomic activation N"]
  F --> G["Record activeVersion + metrics"]
  E -->|No| H["Keep old snapshot + alert"]
~~~

Requirements:

- **Idempotent:** duplicate notifications cause no repeated side effects.
- **Ordered:** receiving event v6 after v7 must not trigger an unintended downgrade.
- **Resync-capable:** a dropped event cannot leave an instance stuck forever; periodically reconcile versions against the source.
- **Atomic apply:** related keys share the same snapshot.
- **Pre-commit validation:** types, ranges, schemas, and compatibility.
- **Controlled rollback:** revert to an approved version without letting stale notifications trigger accidental rollbacks.
- **Resource rebuild plan:** changing database connections, truststores, or consumer configurations may require recreating clients or restarting rather than flipping a variable in RAM.

Some settings can update on the next request; others should be **pinned per transaction/workflow**. No single refresh mechanism is safe for every property class.

## 14. Treating Configuration Changes Like Software Changes

A YAML change can cause as major an outage as a code change—for example, setting timeout to 0, increasing retries 50x, enabling a flag for all users, or pointing to the wrong production endpoint.

A pipeline should include:

~~~text
Propose + owner review
        |
        v
Schema / policy / secret scan
        |
        v
Type + range + cross-field validation
        |
        v
Compatibility check with service binary
        |
        v
Staging / synthetic tests
        |
        v
Publish immutable configVersion
        |
        v
Canary by instance/region/tenant
        |
        v
Observe metrics, progressive rollout or rollback
~~~

Audit trails must record: who changed it, why, ticket/change ID, service/env, prior/new versions, applied timestamp, and validation results. Never expose plaintext secrets in diffs or logs.

For high-risk changes, roll out first to a small subset of instances or a single region. **Blast radius** must align with ownership boundaries: Notification Service configuration must not implicitly change Payment Service unless governed by an explicit shared contract.

## 15. Failure Modes During Startup and Recovery

| Failure | Common Symptom | Appropriate Handling |
|---|---|---|
| Config Server unreachable | New Pods fail to complete boot | Explicit deadline, valid local snapshot or not-ready, no infinite retries |
| Config Server returns 5xx | Hundreds of Pods retry simultaneously | Backoff + jitter, concurrency limits, prevent retry storms |
| Config returns 200 with invalid data | Boot failure or wrong behavior | Schema validation, reject activation, keep prior version |
| Config targets wrong environment | Prod uses staging endpoint | Validate service/env/tenant/region binding |
| Snapshot stale beyond policy | Expired rules in use | Disable feature / fail closed, alert |
| Secret Manager unavailable | New Pods cannot obtain credentials | Pre-provisioned valid secrets or refuse traffic |
| Secret revoked | Connection/auth failures | Refresh/rotate per policy; never cache indefinitely |
| Out-of-order config events | Older version overwrites newer | Enforce ordering and explicit rollbacks |
| Old and new Pods run different versions | Temporary behavioral differences | Mixed-version compatibility window and telemetry |
| Cluster restart during remote outage | Mass cold-start failure | Pre-provisioned snapshots, safe rolling updates |
| Config controller fails | Files stop refreshing | Retain valid active snapshot, alert on staleness |
| Global key misconfigured | Multiple services fail at once | Namespacing, ownership, ACLs, and canaries |

**A central configuration outage does not necessarily mean existing applications must shut down.** That is why active snapshots and staleness policies exist. Conversely, **an expired secret or revoked security policy must never be used indefinitely just to preserve availability**.

## 16. Liveness, Readiness, and Startup Probes

When deploying on Kubernetes, distinguish:

- **Startup probe:** has basic application initialization finished? It can provide sufficient time for valid startup, but does not replace explicit deadlines.
- **Liveness probe:** is the process still functioning or does it need a restart? Never query a remote Config Server in liveness checks, or Config Server latency turns into restart loops.
- **Readiness probe:** is the instance fit to serve requests under its current contract? It can reflect missing required config, critical connections, or expired keys.

Avoid coupling overall liveness to an auxiliary config service. If feature flag refresh fails, an instance can remain healthy and serve with a valid snapshot; emitting a degraded status/metric is more appropriate.

For a payment endpoint missing a trusted issuer or mandatory secret, readiness must report **unsafe to accept traffic**, even if the JVM still responds to HTTP health checks.

## 17. Mitigating Thundering Herds When Many Pods Boot

If 300 Pods request config and secrets simultaneously after an autoscale event or node restart, the Config Server and Secret Manager can overload, prolonging the outage.

Mitigations:

- **Exponential backoff + jitter** and bounded overall deadlines.
- Respect **`Retry-After`/`429`** responses if provided.
- Limit concurrency on clients and controllers; avoid deploying/restarting all replicas simultaneously.
- Pre-stage versioned configuration artifacts before rollout when appropriate.
- Use local agents/caches with proper integrity and TTL controls.
- Maintain sufficient old instances during rolling deployments; tune **`maxUnavailable`/`maxSurge`** per SLOs.
- Monitor bootstrap latency and the number of instances awaiting configuration.

Backoff alone does not fix an architectural bottleneck if **every Pod requires a successful remote fetch**. It only reduces load and aids recovery once the Config Server returns.

## 18. Real-World Scenario: Config Server Goes Down Mid-Rollout

Order Service has 8 Pods running **`configVersion=v17`**. The team rolls out a new image, and the Config Server loses connectivity for 20 minutes.

### Design A: Always Fetch Remotely at Boot

~~~text
Config Server DOWN
        |
        v
New Pods cannot fetch config
        |
        v
Startup fails or readiness stays down
        |
        v
Rollout stalls; capacity drops if too many old Pods were replaced
~~~

Meanwhile, old Pods could have continued serving with v17 in RAM. If all Pods are deleted or nodes drain simultaneously, resilience collapses despite zero business-code bugs.

### Design B: Pre-Provisioned Config Artifact

~~~text
Pipeline verifies config v18 compatible with image-42
        |
        v
Deploy reference: image-42 + immutable config v18
        |
        v
New Pods read pre-provisioned local snapshot
        |
        v
Parse/verify/validate → activeVersion=v18
        |
        v
Ready once critical dependencies succeed
        |
        v
Remote refresh fails → keep v18 while policy permits
~~~

In Design B, **v18 must already exist and be provisioned before the outage**. A local cache sitting inside old Pods' RAM does not help new Pods. If the new binary requires schema 4 while the artifact is schema 3, it must refuse to run rather than force an incompatible version.

### Design C: Optional Remote Import with Defaults

Safe only if defaults/snapshots are validated and no mandatory keys are missing. If an authentication issuer is missing and the app accepts any JWT just to finish booting, availability is bought by breaking security.

**Scenario takeaway:** New Pod startup resilience must be designed and tested explicitly. Existing Pod survival does not prove cold starts can survive a Config Server outage.

## 19. Observability: Which Version Is Each Instance Running?

An instance should be able to answer:

- What are **`activeConfigVersion`**, **`schemaVersion`**, source, and activation timestamp?
- Is it running a **live snapshot**, **deployment artifact**, or **LKG**?
- When was the last successful fetch and validation?
- Which config groups are **stale, missing, expired, or incompatible**?
- Which new revision was rejected and why?
- Is configuration status causing the instance to be not-ready or disabling any features?
- Is there unexpected version skew across replicas beyond the allowed window?

Illustrative custom metrics:

~~~text
config_active_version_info{service,environment,version} 1
config_refresh_success_total{service} ...
config_refresh_failure_total{service,reason} ...
config_snapshot_age_seconds{service} ...
config_validation_failure_total{service,group} ...
config_bootstrap_duration_seconds{service} ...
config_fallback_total{service,source} ...
config_stale_instances{service,environment} ...
~~~

These are **illustrative metric names**, not built-in defaults from Spring or Kubernetes. Never put secrets, tokens, credential URLs, or sensitive values in logs or metrics. Avoid high-cardinality labels.

Alert on **staleness past deadline**, mass Pod startup failures, high bootstrap latency, prolonged mixed versions, or integrity failures. A single refresh failure while the active snapshot remains valid may warrant a lower-severity alert.

## 20. Fault-Injection Test Scenarios

| Scenario | Expected Behavior |
|---|---|
| Config Server down while existing Pods serve traffic | Pods retain valid active snapshot per policy |
| Config Server down when new Pods boot | Boot from pre-provisioned snapshot or report not-ready/fail clearly |
| Remote returns YAML missing required key | Validation rejects; never silently falls back to dangerous value |
| Remote returns wrong schema or out-of-range key | Reject snapshot with zero partial application |
| Valid format snapshot for wrong service/env | Reject via identity binding check |
| Local cache stale past TTL | Fail closed or disable affected feature |
| Secret lease expired or revoked | Stop using once outside policy |
| Notification v9 arrives before v8 | Never downgrade to v8 outside explicit rollback |
| Duplicate events for same version | Activation is idempotent |
| ConfigMap changes when injected via env | Running process unchanged without restart |
| File volume updates | App updates active snapshot only after verification/validation |
| Two Pods run different versions | System honors compatibility window |
| 200 Pods boot simultaneously while remote is slow | Jitter/backoff/concurrency limits curb storm |
| New config incompatible with old binary | Canary/compatibility gate blocks rollout |
| Timeout changes mid-long workflow | Workflow uses consistent snapshot or pins version |
| Gateway/config source returns another tenant's token/secret | Consumer rejects; audited at trust boundary |

Test **cold starts**, **warm restarts**, **rollouts**, **network partitions**, **prolonged outages**, and **secret rotations**. Testing only an already-running Pod during a Config Server outage is insufficient.

## 21. Anti-Patterns to Avoid

**1. Calling Config Server on every request.** Turns the control plane into a data-plane dependency; use a local active snapshot.

**2. Treating all values as equally critical.** Timeouts have different fallback semantics than credentials or security issuers; use distinct policies.

**3. Assuming valid YAML means valid configuration.** Validate schemas, ranges, cross-field rules, environments, integrity, and compatibility.

**4. Refreshing individual keys piecemeal.** Leads to half-old, half-new state; use atomic snapshots.

**5. Enabling `optional` imports without designing defaults.** Pods may boot with broken behavior; optional does not replace validation.

**6. Caching secrets indefinitely.** Credentials expire or get revoked; honor leases and rotations.

**7. Not tying versions to runtime.** Impossible to know which instance runs which config or which change triggered an incident.

**8. Using global keys without namespaces or owners.** Expands blast radius across services and environments.

**9. Assuming ConfigMap volume updates auto-refresh Spring beans.** The application needs genuine reload/activation mechanics.

**10. Testing only while running.** Misses startup dependencies during deploys, autoscaling, or cluster-wide restarts.

## 22. Architecture Selection Checklist

Before distributing a new key, answer:

1. **Who owns the key?** Which service, team, environment, tenant, and approver?
2. **Is this config, a secret, discovery, or business data?** Choose the right source of truth.
3. **Is it required at boot?** If missing, does the process halt, stay not-ready, or disable a feature?
4. **Is there a safe default or LKG?** What are the staleness limits and how is source integrity verified?
5. **Where do new Pods get data if the Config Server is down?** Do not rely on old Pods' RAM.
6. **Is runtime refresh actually needed?** If not, versioned deploys + rollouts may be simpler.
7. **What are the consistency bounds?** Are mixed versions acceptable during rollout?
8. **Are there cross-field or cross-service constraints?** Are compatibility tests in place?
9. **Does the secret have a lease/rotation/revocation?** How does fallback differ from non-sensitive config?
10. **How are sources and payloads authenticated?** Identity, ACLs, trust chain, integrity.
11. **Can it be rolled back?** Is the older snapshot still permitted and compatible?
12. **How do we know the config is active?** Versioning, audit, metrics, readiness, and alerts.
13. **What if 200 Pods boot simultaneously?** Deadlines, jitter, caching/provisioning, and capacity.
14. **Have we tested cold starts while the control plane is unavailable?** Not just steady-state requests.

## 23. Conclusion and Self-Check Question

**Centralized configuration should centralize governance and the source of truth, not necessarily every runtime read.** To minimize startup dependencies, services need clear bootstrap roots, hard/soft dependency classification, validated local snapshots, staleness limits, version checks, and readiness policies.

A resilient solution typically has three layers:

- **Control plane:** review, validate, version, audit, and distribute configs/secrets with access control.
- **Startup/runtime:** load compatible snapshots, verify and activate atomically; keep request paths independent of the Config Server where appropriate.
- **Recovery:** cold-start new Pods, handle rollouts/rollbacks, enforce staleness, rotate secrets, and handle source outages under clear policies.

**Decisive question:** *If the Config Server loses connectivity at the exact moment all Pods must be replaced, which configuration version will new instances load, from which trusted source, and how will they prove it is still valid?*

A design that answers this question per configuration category significantly lowers the risk of a Config Server outage bringing down the entire microservices architecture.