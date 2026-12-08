# Environment- and Version-Based Configuration Management

## 1. Objectives

In a multi-service system, the same codebase is typically deployed across local, development, test, staging, and production; sometimes each environment also spans multiple regions, clusters, and concurrently running application versions. Each service needs appropriate values for connections, timeouts, resource limits, retry policies, topics, enabled features, and secret references. Without a clear contract and change history for these values, even a single timeout edit can disrupt the entire ordering or payment flow.

**Environment- and version-based configuration management** is the design of how configuration is defined, distributed, validated, tracked, and restored so you can answer: which instance is running which value, where it came from, who approved it, which code version it is compatible with, and how to roll back.

After this lesson, you will be able to:

1. Distinguish application configuration, deployment configuration, secrets, feature flags, and business data.
2. Design a configuration contract with types, defaults, scope, override rules, and validity checks.
3. Relate an application release to its config revision, schema version, and secret version.
4. Build a pipeline to validate, promote, roll out, and roll back configuration across multiple environments.
5. Operate static/dynamic configuration, manage secrets, detect configuration drift, and investigate incidents.

Running examples use Order Service, Payment Service, Inventory Service, API Gateway, and a message broker with Java/Spring Boot and Kubernetes. Values, URLs, and versions in the examples are illustrative only.

## 2. Right Data Type, Right Place to Manage

| Type | Examples | Appropriate Management Place | Control Points |
|---|---|---|---|
| Application configuration | Timeouts, connection pools, max retries, log levels | Non-secret files, Git/config service | Types, scope, safety, compatibility |
| Environment configuration | Upstream DNS, topic names, region, namespace | Overlays or deploy parameters | Isolation across dev/staging/prod |
| Infrastructure configuration | Replicas, resource limits, Ingress, NetworkPolicy | IaC/GitOps manifests | Review, policy, deploy history |
| Secrets | API keys, passwords, private keys, signing keys | Secret manager or equivalent | Read permissions, security, rotation, audit |
| Feature flags | New checkout for 5% of traffic, kill switch | Flag service/dynamic config with access control | Scope, owner, expiry, rollback |
| Business data | Order prices, inventory levels, customer profiles | Database and domain service | Authorization, transactions, audit |
| Runtime state | Circuit breaker state, open connection count | Memory/metrics/appropriate state store | Observability, consistency, lifecycle |

**Secrets are not ordinary configuration.** Although passed as parameters into a service, secrets have distinct read policies, lifetimes, and rotation lifecycles. Never store secret values in repositories or plaintext configuration files of a release.

**Feature flags do not replace API contracts.** A flag may enable alternative logic, but producers and consumers must still understand data and messages created during the rollout window.

**Business data should not become environment variables.** Selling prices, contract terms, or per-customer limits must be managed under domain rules with authorization and auditing, avoiding service restarts whenever data changes.

## 3. Choosing Environments and Boundaries

| Environment | Purpose | Data and Permissions | How Changes Are Made |
|---|---|---|---|
| Local | Developing/debugging individual services | Dummy data, sandboxes, low privileges | Sample file + uncommitted local overrides |
| Development | Frequent integration | Dev-specific secrets, test services | Fast changes, still revisioned |
| CI/Test | Reproducible test execution | Fixtures, test credentials | Reproducible and pinned configuration |
| Staging/Preprod | Near-production verification | Test/sanitized data, isolated permissions | Review, smoke/integration/trial rollouts |
| Production | Serving real users | Production credentials and data | Policy, approval, canary, audit, rollback |

Environments must be isolated by **credentials, IAM roles, network policies, and data permissions**, not just naming. If staging accidentally points to a production database or PSP, changing configuration filenames alone will not protect the data.

Configuration does not have only an `environment` axis. It can depend on service, region, cluster/cell, tenant, version, and release cohort. For example:

~~~text
payment-service
├── common
├── development
├── staging
└── production
    ├── apac
    │   ├── cell-a
    │   └── cell-b
    └── eu
        └── cell-a
~~~

Use shared base configuration and override only the values that genuinely differ. Avoid duplicating entire files for every combination when most values overlap, yet also avoid stacking too many override layers that prevent operators from determining the final value.

## 4. Per-Service Configuration Contracts

Each service should publish a verifiable parameter catalog:

| Key | Type and Unit | Illustrative Value | Policy |
|---|---|---|---|
| `payment.connect-timeout-ms` | Integer, milliseconds | 800 | Between 100 and 30000 |
| `payment.read-timeout-ms` | Integer, milliseconds | 3000 | Between 100 and 60000 |
| `payment.max-retries` | Integer | 2 | Between 0 and 5, retry by error type |
| `payment.provider-base-url` | HTTPS URL | None | Required; host/region allowlist |
| `payment.idempotency-enabled` | Boolean | true | Cannot be disabled in production |
| `order.event-topic` | String | None | Required; environment-matching topic |
| `inventory.reserve-ttl-seconds` | Integer, seconds | 900 | Aligned with order lifecycle |
| `observability.log-level` | Enum | INFO | Production DEBUG must be time-bounded |

Beyond type and units, document owner, business description, sensitivity, reload method, rollback capability, compatibility conditions, and blast radius.

### 4.1. Required or Default?

- **Safe defaults:** reasonable timeouts and pool sizes that do not elevate privileges.
- **Required/fail fast:** payment hosts, issuers/audiences, tenant policies, mandatory topics. Missing or invalid values must halt startup or block traffic.
- **Non-overridable invariants:** mandatory authorization, idempotency for payment capture, audit log protection.
- **Derived:** values looked up from service discovery or trusted metadata rather than manually copied.
- **Secret references:** configuration keys pointing to a secret identifier rather than containing the secret payload.

Specify the exact meaning of `0`, `null`, and empty strings. For instance, `timeout=0` may mean immediate or infinite depending on the library; a contract must eliminate that ambiguity.

### 4.2. Cross-Key Constraints

Single-field validation is not enough. If the API Gateway timeout is 4 seconds, the Order deadline is 3.5 seconds, but Payment read timeout is 10 seconds with three retries, the service will exhaust its time budget before completing. Check **end-to-end time budgets**, total connections as replicas scale, database quotas, environment-appropriate hosts, and schema compatibility.

A safety rule must be enforced by code, tests, or deployment policies. Simply writing "never disable auth in production" in a README creates no real protection.

## 5. Source Rules and Precedence Order

The same key can appear in source code, `application-prod.yaml`, env vars, Helm values, Kubernetes ConfigMaps, and a config service. Without defined precedence, two engineers may inspect two different sources and assume the system runs the same value.

An **example project policy** might be:

~~~text
common non-secret defaults
   ↓ overridden by
environment configuration
   ↓ overridden by
region / deployment-cell configuration
   ↓ overridden by
approved release-specific values
   ↓ overridden on permitted keys by
dynamic config / feature flags
~~~

This is a project-chosen precedence, **not the built-in default order of Spring Boot, Helm, or Kubernetes**. Each tool has its own rules; when combining multiple tools, verify the actual effective order.

Example:

| Key | Common | Staging | Prod | Prod/APAC | Effective Prod/APAC |
|---|---|---|---|---|---|
| `payment.read-timeout-ms` | 3000 | 4000 | 2500 | 2800 | 2800 |
| `payment.max-retries` | 2 | 1 | 2 | — | 2 |
| `observability.log-level` | INFO | DEBUG | INFO | — | INFO |
| `order.event-topic` | Required | stg.order.placed | prod.order.placed | prod.apac.order.placed | prod.apac.order.placed |

A dash ("—") indicates no override. Secrets are distributed via a separate lifecycle.

### 5.1. Choosing a Single Source of Truth

If a parameter can be edited simultaneously via GitOps, a runtime dashboard, and `kubectl edit`, the system easily drifts. You need to:

1. Specify the authoritative source for each key category.
2. Restrict where edits are allowed and who is authorized to make them.
3. Ensure every change has a revision, owner, and audit trail.
4. Provide visibility into the **secret-masked effective config** along with each value's source.
5. Time-bound emergency overrides and reconcile them back to the authoritative source after the incident.

## 6. Repository Organization

Monorepo example:

~~~text
repo/
├── services/
│   ├── order-service/
│   │   ├── src/main/resources/application.yaml
│   │   └── src/main/java/.../OrderProperties.java
│   ├── payment-service/
│   │   ├── src/main/resources/application.yaml
│   │   └── src/main/java/.../PaymentProperties.java
│   └── inventory-service/
├── deploy/
│   ├── base/
│   │   ├── order/
│   │   └── payment/
│   └── overlays/
│       ├── dev/
│       ├── staging/
│       └── prod/
│           ├── apac/
│           └── eu/
└── docs/
    ├── configuration-contract.md
    ├── environment-matrix.md
    └── runbooks/config-rollback.md
~~~

Files inside a service describe **capabilities and safe defaults**; manifests/overlays describe **deployment environments**. The secret manager holds real secrets. One service must not arbitrarily own or modify another service's internal configuration.

In multi-repository setups, the equivalent model can live in a dedicated deployment repository. What matters is ownership, version traceability, and promotion workflow, not exact folder names.

## 7. Java/Spring Boot: Typed Configuration

### 7.1. Non-Secret Configuration Example

~~~yaml
spring:
  application:
    name: payment-service

payment:
  connect-timeout-ms: 800
  read-timeout-ms: 3000
  max-retries: 2
  idempotency-enabled: true

management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

Do not hardcode PSP credentials in this file; `provider-base-url` is supplied via a validated environment/manifest, while the API key is obtained via a secret reference.

### 7.2. Binding to Typed Objects with Validation

Example using Spring Boot and Jakarta Bean Validation:

~~~java
package example.payment.config;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "payment")
public record PaymentProperties(
    @Min(100) @Max(30000) int connectTimeoutMs,
    @Min(100) @Max(60000) int readTimeoutMs,
    @Min(0) @Max(5) int maxRetries,
    boolean idempotencyEnabled,
    @NotBlank String providerBaseUrl
) {}
~~~

~~~java
package example.payment;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class PaymentApplication {
    public static void main(String[] args) {
        SpringApplication.run(PaymentApplication.class, args);
    }
}
~~~

The corresponding validation dependency is required. `@NotBlank` only rejects empty strings—it **does not prove the URL uses HTTPS or a valid host**; add custom validators or policies for endpoints and environments.

Environment variable example:

~~~text
PAYMENT_CONNECT_TIMEOUT_MS=800
PAYMENT_READ_TIMEOUT_MS=3000
PAYMENT_MAX_RETRIES=2
PAYMENT_IDEMPOTENCY_ENABLED=true
PAYMENT_PROVIDER_BASE_URL=https://payments-sandbox.example.invalid
~~~

Spring Boot supports relaxed binding, but you must run smoke tests against your actual framework version and deployment environment to verify name mapping and precedence. In particular, avoid silently falling back to defaults when an environment variable is misspelled.

### 7.3. Startup Validation and Readiness

Service startup should follow this sequence:

~~~text
Load config
  -> bind typed object
  -> check required/ranges
  -> check security invariants
  -> check critical dependency configuration
  -> initialize clients
  -> expose readiness when ready
~~~

If required configuration is invalid, fail startup early. For transient dependency issues, consider keeping readiness `false` with bounded retries rather than failing fast in every case and sacrificing resilience.

## 8. Code Version, Configuration Version, and Release Records

A deployment should distinguish:

| Concept | Example | Question It Answers |
|---|---|---|
| Application version | `payment-service 2.7.3` | Which code logic is running? |
| Image digest | `sha256:...` | Which exact artifact was deployed? |
| Config revision | `git:6f1a2bc` | Which non-secret config set was applied? |
| Config schema version | `4` | Which keys does this code version understand? |
| Secret reference version | `psp-api-key:v9` | Which secret version is being referenced? |
| Feature flag revision | `flags:834` | Which rollout rules are active? |
| Deployment generation | `184` | Which rollout batch does this instance belong to? |

Maintain a **release record** for debugging and rollbacks. Example:

~~~yaml
release:
  service: payment-service
  appVersion: "2.7.3"
  imageDigest: "sha256:EXAMPLE_REPLACE_WITH_REAL_DIGEST"
  configRevision: "git:6f1a2bc"
  configSchemaVersion: 4
  secretReferenceVersion: "psp-api-key:v9"
  environment: "prod-apac"
  deploymentGeneration: 184
  rollout: "canary"
~~~

This is illustrative metadata and contains no real secrets. When deploying, pin a valid digest rather than relying solely on mutable image tags such as `latest`.

### 8.1. Compatibility Between Code Versions and Config

| Change | Risk | Strategy |
|---|---|---|
| Adding an optional key with a safe default | Generally low | Test both old and new versions |
| Adding a required key | New code may fail to start | Distribute config and release in the proper order |
| Renaming a key | Old and new code do not understand the same key | Support both during a transition period |
| Changing units from seconds to milliseconds | Values off by 1000x | Introduce a new key with explicit migration |
| Changing a key's semantics while keeping its name | Subtle, hard-to-detect bugs | Bump version/schema; avoid reusing keys |
| Changing event topics or schemas | Producers and consumers lose compatibility | Dual-read/dual-publish or expand-migrate-contract |
| Revoking an old secret version | Old pods still using it lose access | Multi-phase rotation |
| Enabling a flag for logic using a new schema | New data may be unreadable by old app | Verify rollback and created data |

During a rolling deployment, **two code versions can run simultaneously**. The pipeline must verify configuration not only against the new app, but also ensure old app pods remain healthy until the rollout completes.

### 8.2. Expand → Migrate → Contract

Suppose v1 uses `payment.provider-url` and v2 uses `payment.provider-base-url`:

1. **Expand:** transitional code supports both old and new names with clear precedence rules; manifests include both if needed.
2. **Migrate:** roll out all pods to the version supporting the new name and verify effective values.
3. **Contract:** once no old instances or jobs remain, remove the old name and its validation.
4. **Rollback:** if reverting to v1 is required, ensure configuration supporting v1 remains valid for the allowed window.

Apply this same pattern to event schemas, endpoints, and data whenever a configuration change entails a service contract change.

## 9. Kubernetes: ConfigMaps, Secret References, and Rollouts

A ConfigMap holds non-secret configuration. Example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: payment-config-v4
  namespace: payment-staging
  labels:
    app: payment-service
data:
  PAYMENT_CONNECT_TIMEOUT_MS: "800"
  PAYMENT_READ_TIMEOUT_MS: "3000"
  PAYMENT_MAX_RETRIES: "2"
  PAYMENT_IDEMPOTENCY_ENABLED: "true"
  PAYMENT_PROVIDER_BASE_URL: "https://payments-sandbox.example.invalid"
~~~

Deployment fragment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-service
  namespace: payment-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payment-service
  template:
    metadata:
      labels:
        app: payment-service
      annotations:
        config.example/revision: "git-6f1a2bc"
    spec:
      containers:
        - name: payment
          image: registry.example.invalid/payment-service@sha256:EXAMPLE_DIGEST
          envFrom:
            - configMapRef:
                name: payment-config-v4
          env:
            - name: PSP_API_KEY
              valueFrom:
                secretKeyRef:
                  name: payment-psp-credential
                  key: api-key
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
~~~

Image paths, digests, and hostnames are placeholders. This fragment focuses on configuration; a production deployment also requires security contexts, resources, policies, liveness probes, trust configuration, observability, and other deployment details.

### 9.1. Commonly Misunderstood Details

- With **env vars**, values are injected into the container at startup; editing a ConfigMap does not automatically change existing env vars. A restart/rollout is required for changes to take effect.
- With **volume-mounted ConfigMaps**, kubelet can update files after a delay; the application still must re-read or reload them. `subPath` mounts do not receive updates through the standard mechanism.
- **Kubernetes Secrets are not secured by base64 alone.** You need RBAC permissions, etcd protection / encryption at rest per environment, and a secret manager where appropriate.
- You can version ConfigMap names or update a Pod template checksum annotation to trigger an observable rollout. When using checksums, never leak secret values into metadata.
- If GitOps manages resources, direct edits via `kubectl edit` may be overwritten by the controller. Define a single source of truth and a clear break-glass process.
- Split ConfigMaps by service/responsibility so changing Payment does not trigger unintended rollouts for Order and Inventory.

### 9.2. Helm/Kustomize Overlays

The base holds common resources, while overlays override only environment- and region-specific values. In CI, render the final manifest and inspect the **effective diff**, because changing a single Helm variable can produce widespread Kubernetes changes not obvious from looking only at templates.

With GitOps, track the desired revision, the revision synced by the controller, and the revision actually applied by the process. These three states can diverge during a rollout or when a config reload fails.

## 10. Secrets and Secret Versions

Instead of storing API keys in Git, the repository holds **references** and the secret manager holds the values.

~~~text
Approved config in Git
    └── secret reference: prod/payment/psp-api-key
                     |
                     v
          Workload identity + policy
                     |
                     v
           Secret Manager / audit
                     |
                     v
             Payment Service
~~~

Principles:

1. Never commit tokens, passwords, private keys, signing keys, or credentials to repositories, images, templates, or build logs.
2. Payment's identity reads only the secrets Payment needs; Notification and Inventory have no access, and staging never uses production secrets.
3. Scope secrets by service, environment, purpose, and region when needed; avoid over-privileged credentials shared across every service.
4. Audit the actor/workload, secret reference, action, and timestamp; never log the secret **value**.
5. Establish rotation, revocation, recovery mechanisms, and an incident response plan for leaked secrets. Deleting a secret in a newer commit does not revoke a leaked secret.
6. Guard against leaks through exceptions, debug endpoints, traces, metric labels, command history, backups, and CI configs.

### 10.1. Secret Delivery Mechanisms

| Mechanism | Strengths | Limitations |
|---|---|---|
| Environment variable | Simple integration | Requires restart to change; easily leaked via improper dumps/debugging |
| Mounted secret file | Separated from env; well suited for certificates/key files | Requires file permissions, refresh/reload, and update latency awareness |
| Secret manager SDK calls | Explicit versioning, auditing, identity, and rotation | Must handle network errors, caching, startup, and latency |
| Sidecar/agent/external-secret controller | Decouples distribution logic from the app | Adds operational components; requires permission and sync checks |

No single option is optimal for every system. Choose based on secret lifecycle, application requirements, and threat model.

### 10.2. Non-Disruptive Rotation Example

Suppose the PSP allows two API keys to be active concurrently:

1. Create a new secret version and verify read permissions for the right workload.
2. Update the version reference or refresh logic for Payment.
3. Perform a progressive rollout, confirming all instances and background jobs use the new key.
4. Monitor authentication error rates, PSP call success, and payment outcomes.
5. Revoke the old key once no consumers remain, including standby regions.
6. Record the audit trail and close out the runbook.

If the PSP allows only one active key, a dedicated cutover strategy is needed; never assume overlap is supported.

## 11. Static Config, Dynamic Config, and Reloading

Every key must have a contract specifying **when changes take effect**:

| Category | Examples | Typically Appropriate Mechanism |
|---|---|---|
| Startup-only | Identity issuer, database URL, partition layout | Restart/rolling deploy |
| Restart-required | Pool size, thread count, client wiring | Reinitialize resources via rollout |
| Dynamic-safe | Time-bounded log level, rate-limit thresholds, feature flags | Config service with schema, audit, rollback |
| Security-critical | Auth bypass, disabling audit, changing allowlists | Disallow arbitrary overrides or enforce strict policy |
| Secret rotation | Credentials, certificates | Dedicated refresh, connection and expiry checks |

### 11.1. Why Per-Key Reloading Can Be Dangerous

Suppose configuration requires the pair `retry.max-attempts=3` and `retry.total-budget-ms=1000`. If updates arrive key by key, the service may temporarily operate with an unreviewed combination. For related keys, load an **intact configuration snapshot**, validate everything together, and swap configuration atomically for new requests.

~~~text
onConfigRevision(revision):
    candidate = loadFullSnapshot(revision)
    validateSchema(candidate)
    validateCrossKeyInvariants(candidate)
    validateSecurityPolicy(candidate)
    if candidate is valid:
        publishAtomically(candidate, revision)
        emitConfigApplied(revision)
    else:
        keepLastKnownGood()
        emitConfigRejected(revision, sanitizedReason)
~~~

Explicitly define last-known-good behavior, TTL, and handling when the config service is unreachable. For payments and identity operations, fallback may need to fail closed depending on business and security invariants.

### 11.2. Dynamic Config Can Diverge Across Replicas

With polling or push, pod A might use revision 14 while pod B uses 13. Is that acceptable? If a config change affects event schemas or pricing algorithms, running two versions side by side can yield conflicting outcomes. Depending on risk, choose one-shot generation, staged rollout, traffic quiescing, sticky cohorts, or restart-only updates.

Always record the applied revision on each process, not just "the config service published the revision."

## 12. Feature Flags: Rolling Out Behavior with Explicit Scope

A feature flag can enable a new checkout flow for 5% of customers, a pilot tenant, or a region. Conceptual example:

~~~yaml
feature: checkout-v2
owner: order-team
environment: production
default: false
rollout:
  mode: percentage
  percentage: 5
  stableBucketKey: customer-id
safety:
  killSwitch: true
  expiresAfter: "2026-12-31"
~~~

Exact syntax depends on the flag platform. Key considerations:

- Safe defaults, with the same user assigned to a stable cohort.
- Owner and expiration date; flags whose rollout is complete must be cleaned up to reduce code branches.
- Audit who changed the flag and for which environment, region, or cohort.
- Compatibility across old/new services, schemas, and data during the rollout window.
- A kill switch tested before an incident, never used to bypass authorization or mandatory logging.
- Per-cohort/revision metrics to distinguish code bugs, flag issues, and backend dependency failures.

## 13. Configuration Change Pipeline

~~~mermaid
flowchart TD
    A[Config change in Git] --> B[Pull request and owner review]
    B --> C[Syntax, schema, secret and policy scans]
    C --> D[Render final manifest and diff]
    D --> E[Compatibility and smoke tests]
    E --> F[Deploy dev and staging]
    F --> G[Observe end-to-end behavior]
    G --> H[Approve specific revision]
    H --> I[Canary or rolling production]
    I --> J{Health and invariants hold?}
    J -->|Yes| K[Record release and effective revision]
    J -->|No| L[Stop rollout and rollback]
~~~

### 13.1. Before Merge

**Static validation:** parse YAML/JSON, check schema/required/ranges, duplicate keys, URL schemes, secret scanning, environment names, permission policies, and verify endpoints do not mix staging and prod.

**Rendered validation:** render Helm/Kustomize; inspect final values, resources, Secret/ConfigMap references, selectors, and policies—not just template diffs.

**Compatibility validation:** verify config schema against both the image about to be deployed and older images still running during rolling updates; check API/event topics and timeout budgets across services.

**Security validation:** forbid disabling security invariants, ensure no real secrets appear in artifacts/logs, and verify read permissions by workload and environment.

**Operational validation:** verify owner, change ID, canary plan, metrics, and rollback plan; validate immediately in staging where the environment closely mirrors production.

### 13.2. Promotion Does Not Mean Copying Environments

Promote the same tested artifact where appropriate, while each environment keeps its **own** endpoints and secrets. Never copy a staging `.env` straight into production. Release records must clearly specify the image/config version pair for each environment.

Example:

| Service | Code Version | Schema Version | Staging Config | Production Config |
|---|---|---:|---|---|
| Order | 2.4.0 | 3 | git:a81... | git:b14... |
| Payment | 2.7.3 | 4 | git:de2... | git:6f1... |
| Inventory | 1.9.1 | 2 | git:cb7... | git:d08... |

Different config revisions across environments are normal. What must be verified are policies, contracts, and the ability to explain every material difference.

## 14. Configuration Must Account for Cross-Service Impact

Timeouts, retries, and concurrency are often tuned per service in isolation, yet they stack within a single request. Illustrative budget:

~~~text
Client deadline:                     8,000 ms
API Gateway timeout:                7,500 ms
Order local work:                   1,000 ms
Payment call budget:                3,000 ms
Inventory reservation:              2,000 ms
Network/serialization/other:        1,500 ms
~~~

If Payment retries 3 times with a 3-second timeout each, it can exceed the entire end-to-end deadline. You need deadline propagation, bounded backoff, and differentiation between idempotent and non-idempotent requests. The same logic applies to:

- Connection pools across multiple replicas vs. DB max connections.
- Quotas and rate limits across the Gateway, services, and PSP.
- Topic names, group IDs, DLQs, retention, and schemas across environments and versions.
- Regions and DNS during failover; whether credentials in the failover region are authorized.
- Cache TTLs and invalidation when keys or config schemas change.

Never accept a config value merely because the service boots; validate invariants along the end-to-end path.

## 15. Multi-Region, Cell, and Tenant Configuration

For multi-region systems, classify settings into:

- **System-wide:** security policies, shared contracts, schema versions.
- **Per-region:** endpoints, data residency locations, latency bounds, zones, data replicas, regional secrets.
- **Per-cluster/cell:** namespaces, service discovery, quotas, deployment generation.
- **Per-service:** timeouts, broker topics, pools, dependencies, and credentials.
- **Per-tenant:** permissions, quotas, or business customizations; typically stored in a domain policy store with authorization rather than creating countless manual ConfigMaps.

A global change applied simultaneously across the entire fleet can cause a global outage. When the blast radius is large, use staged rollouts per region/cell, compare metrics, and expand only when criteria hold.

Tenant configuration requires validation, auditing, and account-level bounds; never trust a client-supplied `tenantId` for policy decisions.

## 16. Effective Config, Auditing, and Drift Detection

Every instance should expose **secret-stripped** metadata so operators can answer: "Which revision is this Pod running?"

~~~json
{
  "service": "payment-service",
  "environment": "prod-apac",
  "appVersion": "2.7.3",
  "imageRevision": "sha256:EXAMPLE",
  "configSchemaVersion": 4,
  "configRevision": "git:6f1a2bc",
  "featureFlagRevision": "flags:834",
  "secretReferenceVersion": "psp-key:v9",
  "configStatus": "APPLIED"
}
~~~

Avoid exposing raw secrets or sensitive values; if hashing config, hash only normalized non-secret configuration. Hashing low-entropy secrets can leak clues about their values.

Distinguish:

- **Desired revision:** the approved revision in Git or the config service.
- **Synced revision:** the revision received by the deployment controller.
- **Applied revision:** the revision actually used by the running process.
- **Effective configuration:** final values after precedence and runtime flags, with sensitive fields masked.

Drift occurs when these states diverge due to incomplete rollouts, stale pods, manual edits, failed refreshes, or lingering dynamic overrides.

Alert when: replicas in the same release run unexpected differing revisions; a staging endpoint appears in prod; a secret version nears expiration; an override exceeds its TTL; config is repeatedly overwritten by GitOps; or error rates spike right after a change.

Log `config_requested`, `config_validated`, `config_applied`, `config_rejected`, and `config_rolled_back` events with revision, actor, timestamp, and sanitized reasons. Never use secret values, raw tokens, or unbounded tenant IDs as metric labels.

## 17. Controlled Rollout and Rollback

### 17.1. Runbook: Changing Payment Timeout in Production

1. Record the change ID, objective, service owner, and blast radius.
2. Recalculate checkout deadlines and retry budgets; verify PSP quotas.
3. Update the source of truth via PR, review, and static validation.
4. Render the effective configuration diff and identify related parameters.
5. Deploy to staging with network-fault / PSP-timeout tests.
6. Promote the specific revision and canary a subset of the fleet, per region/cell if needed.
7. Monitor p95/p99 latency, timeout rates, payment error rates, retry counts, queue depth, and business metrics.
8. If thresholds are breached, halt the rollout and roll back to a verified safe release/config revision.
9. Confirm **processes have actually applied the prior revision** and no failing pods remain; record the audit trail.

### 17.2. Why Config Rollback Alone May Not Undo Impact

If a change wrote data to a different database, emitted messages with a new schema, triggered a migration, revoked an old secret, or caused side effects at a PSP, merely reverting a Git commit will not restore the prior state. You need a forward-fix plan, dual-read/write, reconciliation, or controlled reverse migration.

High-impact changes must therefore document: whether they are reversible, rollback conditions, modified data, affected dependencies, and how to verify system safety after rollback.

## 18. Incident Scenario: Production Mistakenly Calls PSP Sandbox

Suppose after a deploy, Payment Service returns errors during checkout while staging works fine. Investigation steps:

1. Scope the incident: new vs. old pods, one region vs. all regions, one payment method vs. all.
2. Inspect image digest, config revision, secret ref version, feature flag revision, and deployment generation.
3. Compare secret-masked effective config: provider URL, issuer/audience, timeouts, and network egress.
4. Check startup validation, readiness, 401/403 responses from the PSP, audit evidence, and runtime config.
5. Halt the canary and roll back to a valid revision; ensure prod endpoints never point to sandbox.
6. Confirm all replicas run the intended revision; reconcile transactions in ambiguous states to prevent duplicate charges.
7. Add policies blocking sandbox hosts in production and compatibility tests if missing.

| Symptom | Hypotheses to Check |
|---|---|
| Only new pods fail | Different config revision, secret injection, or startup |
| Only one region fails | DNS, egress, regional endpoint/credentials |
| PSP returns 401/403 | Wrong/expired secret, identity, or permissions |
| High timeouts, normal auth | Retry budget, DNS/TLS, saturation, endpoint |
| Broker backlog grows | Topic, consumer group, retries, polling, concurrency |
| Git reverted but errors persist | Pods not restarted, dynamic override, revoked secret |

## 19. Common Mistakes

**One shared `.env` file across all environments.** Easy to copy wrong credentials and lacks auditing. Use `.env.example` with variable names and dummy values only, environment-specific secrets, and rules prohibiting committing local files.

**Hardcoding all configuration in code.** Minor parameter adjustments force rebuilds and impede promoting the same artifact. Separate variable values from logic while keeping validation and security invariants in the application.

**Uncontrolled layers of overrides.** YAML shows 3 seconds while the pod runs with 30 seconds. Publish precedence, limit sources, and expose masked effective revisions/values.

**Assuming editing a ConfigMap auto-reloads processes.** Env vars usually require a rollout; volumes require application reload logic. Verify applied revisions on each process.

**Committing base64-encoded Kubernetes Secrets.** Base64 is not secret encryption. Use a secret manager or proper protection, restrict access, and protect backups.

**Allowing startup when security keys are missing.** Risks falling back to staging/prod defaults or disabling critical controls. Fail fast on required keys.

**Rolling back code while forgetting config.** Old code may not understand a newer schema. Track artifact–config pairs and compatibility matrices.

**Sharing one credential across all microservices.** Compromising one service exposes all services. Scope access by workload, service, and environment with independent rotation.

**Manually editing production without updating Git.** Causes drift, leaves gaps in auditing, and gets overwritten by GitOps. Use time-bounded break-glass procedures and reconcile back to the authoritative source.

**Feature flags that live forever.** Multiplies untestable code combinations. Enforce owners, expiration dates, metrics, and cleanup.

## 20. Exercises

### Exercise A — Contract for Order Service

Key list: `ORDER_TOPIC`, `PAYMENT_URL`, `ORDER_RETRY_MAX`, `INVENTORY_TIMEOUT_MS`, `AUTH_ISSUER`, `AUTH_AUDIENCE`.

Create a table specifying type/unit, required/default, owner, scope, validation, and application mechanism. Identify keys requiring fail-fast behavior, security-related keys, and cross-service constraints.

### Exercise B — Three Environments

Design common + dev/staging/prod overlays for Payment. Diagram the source of each key, use separate secret references, propose tests preventing staging from connecting to production, and define override precedence.

### Exercise C — Schema Versioning and Rolling Deployment

Payment v1 uses `payment.provider-url`; v2 uses `payment.provider-base-url`. Outline expand–migrate–contract while both versions run concurrently, including how to roll back to v1 after a partial rollout.

### Exercise D — Configuration Drift

Two pods share the same image digest yet have timeouts of 3 seconds and 30 seconds respectively. Git specifies only 3 seconds. List how to inspect env vars, mounted files, generation, dynamic config, startup logs, checksum annotations, and restart times; propose alerts to catch this before an incident occurs.

### Exercise E — Secret Rotation

The PSP allows two API keys to be active concurrently for 24 hours. Lay out the sequence for generating the new key, distributing it, rolling out, verifying background jobs and DR regions, revoking the old key, and handling rollback if one region still uses the old version.

## 21. Production Readiness Checklist

- [ ] Non-secret config, secrets, feature flags, business data, and infrastructure are clearly classified.
- [ ] Every critical key has an owner, type/unit, scope, required/default status, validation, and apply mechanism.
- [ ] Dev/staging/prod use isolated identities, databases, endpoints, and secrets with policies preventing cross-environment mistakes.
- [ ] Precedence is deterministic and final effective values are tested.
- [ ] Every release records image digest, config revision, schema version, secret reference version, and generation.
- [ ] CI validates syntax, schema, security invariants, secret leaks, and rendered diffs.
- [ ] Rolling-deploy compatibility across old/new code, events/APIs, and config schemas is tested.
- [ ] Secrets enforce least privilege, rotation, and auditing, with zero leaks to Git/logs/metrics.
- [ ] Keys requiring restarts vs. reloadable keys are defined along with failed-update handling.
- [ ] Canary/rollback workflows exist and confirm applied revisions per instance.
- [ ] Dashboards and alerts cover configuration drift, expired overrides, and stale secret versions.
- [ ] Feature flags have owners, expiration dates, safe defaults, and removal plans.
- [ ] Failure scenarios—misconfiguration, rollback, and rotation of a critical secret—have been rehearsed.

## 22. Conclusion

Environment- and version-based configuration management is **managing the operational contract** between the application, deployment platform, and dependent services. A well-governed system knows which values are active, which source produced them, which versions are compatible, who is authorized to change them, when processes apply them, and how to return to a safe state. Git, ConfigMaps, Helm, and secret managers are tools; correctness is decided by schemas, access controls, end-to-end checks, release records, observability, and verifiable rollbacks.