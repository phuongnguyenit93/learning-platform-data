# Secret Management and Per-Service Read Permissions

In a microservices architecture, each service holds distinct sensitive data: database connection passwords, payment provider API keys, external service access tokens, JWT signing keys, or certificate private keys. If all services read from one secret store using a single broad-privilege account, compromising one service can expose the secrets of many others.

**Secret management and per-service read permissions** means designing secret lifecycles and access policies so that each workload can retrieve only the exact secrets required for its function, in the right environment, at the right time, and through a verified identity. Permissions must be enforced by the secret store and infrastructure layer—not merely by naming conventions in source code.

For example, Payment Worker may read the payment gateway API key and Payment's dedicated database credentials; Notification Worker may read only the email-sending token. Running in the same Kubernetes cluster does not mean two services may read each other's secrets.

## 1. Learning Outcomes

After this lesson, learners will be able to:

- Distinguish secrets from ordinary configuration and identify the protection boundary of each.
- Design **service identities** and read permissions following **least privilege** and **default deny**.
- Describe how workloads retrieve secrets from a secret manager using short-lived identities without needing a shared master password to "unlock" the secret store.
- Choose how to deliver secrets to applications at runtime, understanding the risks of environment variables, file mounts, APIs, and caches.
- Design provisioning, inventory, rotation, revocation, and incident response for leaked secrets.
- Verify granted permissions, auditing, and service behavior when secrets expire or become unreachable.

## 2. How Do Secrets Differ from Ordinary Configuration?

Not every configuration value is a secret. Classify values by the impact if an unauthorized party reads them.

| Category | Examples | Desired Management Approach |
|---|---|---|
| Public or non-sensitive config | Service name, timeout, topic name, HTTP port | Version control, config repository, or deployment config |
| Restricted internal config | Internal hostname, admin feature flag, internal routing | Restrict read visibility by environment and role |
| Credential secrets | Database password, API key, OAuth client secret, service token | Secret manager, least privilege, auditing, rotation |
| Cryptographic material secrets | Private key, symmetric key, signing key | KMS/HSM or controlled secret store; avoid exporting keys if in-place signing/decryption is supported |
| Certificates and public material | Public certificate, public key | Can often be distributed publicly; integrity and issuing source still require verification |

**Key principle:** A Base64-encoded string is merely re-encoded data, not cryptographically encrypted data. Kubernetes Secrets store `data` fields as Base64 in manifests/APIs and still require RBAC, Pod-creation restrictions, encryption at rest, and transport encryption. Never treat converting plaintext files to Base64 as solving security.

Never store secrets in repositories, commit history, Docker images, Java resources packaged inside JARs, deployment templates, tickets, logs, or screenshots. Removing a secret in a later commit does not erase it from Git history; any committed secret must be considered for revocation and replacement.

## 3. Risks When All Services Share One Set of Secrets

Suppose Order, Payment, and Notification share a single `"microservices-admin"` account to read all production secrets:

~~~text
Order Service ---------|
Payment Service -------|----> shared-admin credential ----> Secret Store
Notification Service --|             read permission: prod/*
~~~

This design introduces several risks:

1. **Expanded blast radius:** a credential leak in Notification can expose Payment's payment keys.
2. **Lack of accountability:** audits record only `"microservices-admin"`, making it hard to tell which service actually read the secret.
3. **Broad outage on revocation:** rotating one shared credential can break all three services at once.
4. **Environment boundary violations:** a broad rule like `prod/*` can be misused across staging or other environments.
5. **Painful rotation operations:** multiple services must deploy and update together, increasing the risk of out-of-sync states.
6. **Lateral movement:** one service can fetch another service's secrets and impersonate it toward downstream systems.

A better design:

~~~text
Order Service        -- identity/order-prod --> Order secrets only
Payment Service      -- identity/payment-prod -> Payment secrets only
Notification Service -- identity/notify-prod --> Notification secrets only
                                                  |
                                                  v
                                     Secret Manager + Policy Engine
                                                  |
                                                  v
                                          Audit / Rotation
~~~

Identity and permission boundaries must hold even when workloads share the same node, cluster, or network. An endpoint name or service name self-reported in a request does not prove workload identity.

## 4. Service Identity: Who Is Requesting Secret Access?

**Service identity** is verifiable proof of a running workload. Depending on the platform, it may be based on:

- A Kubernetes ServiceAccount paired with a projected service account token carrying explicit issuer, audience, and expiration.
- Cloud-provider workload identity, where a Pod/VM/workload exchanges runtime proof for a short-lived access token.
- Identity issued by a service mesh or machine-identity system, such as mTLS certificates carrying workload identity.
- Distinct identities assigned to CI/CD jobs, batch jobs, or rotation controllers—never shared with the service's runtime identity.

For example, workloads of the same application may need different identities:

| Workload | Logical Identity | Reason for Separation |
|---|---|---|
| `order-api` | `prod/order-api` | Reads only credentials for creating/querying orders |
| `payment-worker` | `prod/payment-worker` | Reads payment gateway keys |
| `notification-worker` | `prod/notification-worker` | Reads email provider tokens |
| `payment-rotator` | `prod/payment-rotator` | Authorized to create, verify, and switch key versions |
| `payment-deployer` | `ci/payment-deployer` | Deploys the app; does not automatically gain read access to payment key values |

Names in the table are **illustrative labels**, not mandatory formats of any specific secret manager product.

Upon receiving a read request, the secret store must verify multiple trust attributes rather than trusting a self-declared string:

- **Who issued the identity?** Does the token have a valid issuer, valid signature, expected audience, and unexpired lifetime?
- **Which workload?** Do ServiceAccount, namespace, cluster, project, workload type, and environment match policy?
- **What operation?** Read values only, or create, update, delete, view metadata, or list?
- **Which resource?** The exact path or ID of the permitted secret and version?
- **Under what conditions?** Do time constraints, execution origin, environment tags, or extra conditions pass?

Avoid static store-wide bootstrap API keys when the platform supports workload identity federation. Short-lived tokens and runtime-attested authentication reduce the impact of stolen tokens, though strict authorization policies and revocation remain essential.

## 5. Least Privilege, Default Deny, and Per-Secret Authorization

**Least privilege:** each service receives only the permissions genuinely required to perform its business function.

**Default deny:** without an explicit allow policy, read requests are denied. A new service does not inherit access merely by deploying into the same namespace.

**Separation of duties:** runtime services normally only read; creating versions, rotating secrets, or deleting secrets is performed by a separate operational role.

Example permission matrix for an e-commerce system:

| Principal | `prod/order/db-credential` | `prod/payment/gateway-key` | `prod/notify/email-token` | Secret Admin Rights |
|---|---|---|---|---|
| `order-api` | Read | Deny | Deny | Deny |
| `payment-worker` | Deny | Read | Deny | Deny |
| `notification-worker` | Deny | Deny | Read | Deny |
| `payment-rotator` | Deny | Write/rotate scoped to Payment | Deny | Limited permissions on Payment secrets |
| `security-auditor` | Metadata/audit per policy | Metadata/audit per policy | Metadata/audit per policy | Cannot view payloads by default |

If Order and Payment share a database, prefer separate accounts and credentials with tailored SQL privileges instead of sharing a database admin password. When sharing a secret is unavoidable, document dependent services, owners, rotation plans, and architectural justification. Sharing must never be the default.

Note that **`list`** can expose secret names and structure; **`get`/`read`** reveals payloads; **`write`/`update`** alters application behavior; **`delete`** can break availability. Never lump them all into a single "access" permission.

A conceptual policy example—**not syntax for any specific product**:

~~~yaml
principal:
  environment: production
  service: payment-worker
  workload_identity: verified-runtime-identity

allow:
  - operation: read_secret_value
    resources:
      - prod/payment/gateway-api-key
      - prod/payment/processor-db-credential

deny_by_default: true
conditions:
  token_audience: secret-manager
  token_not_expired: true

audit:
  record_principal: true
  record_resource: true
  record_decision: true
  record_secret_value: false
~~~

This policy must be **enforced by the secret management system**. Code that merely validates an input string before calling the secret manager with an admin account creates no real security boundary: the service still possesses credentials capable of reading out-of-scope data.

## 6. Organizing Namespaces, Paths, and Ownership

Consistent naming helps write precise policies and clarifies accountability:

~~~text
<environment>/<domain>/<service>/<purpose>

dev/payment/payment-worker/gateway-token
staging/payment/payment-worker/gateway-token
prod/payment/payment-worker/gateway-token
prod/order/order-api/database-credential
prod/notify/notification-worker/email-token
~~~

These paths are logical examples. Real products may use resource names, projects, folders, key vaults, secret versions, or ARNs/URIs according to their conventions.

Each secret should carry governance metadata independent of its secret value:

| Metadata | Example | Purpose |
|---|---|---|
| Owner | Payment Platform Team | Identifies who owns the lifecycle |
| Environment | `prod` | Prevents cross-environment reads |
| Consumer identities | `payment-worker` | Determines authorized reading identities |
| Purpose | Gateway authentication | Prevents reusing secrets for unintended purposes |
| Rotation policy | Per provider-supported mechanism | Defines how and when to rotate |
| Version / state | `active`, `previous`, `revoked` | Enables safe version transitions |
| Expiration | When credentials have lifetimes | Alerts and handles before expiration |
| Incident contact | On-call operations team | Enables timely revocation if leaks are suspected |

Never place secret values into widely readable metadata, labels, or annotations.

Avoid broad wildcard rules like `"prod/*"` for runtime services. Explicit policies on one or a few specific secrets are easier to audit and prevent unintended privilege expansion as new services are added.

## 7. Secret Access Flow from Service to Secret Manager

A common design:

~~~text
(1) Workload starts on trusted platform
             |
             v
(2) Receives time-bounded workload identity proof
             |
             v
(3) Exchanges proof with authentication system
             |
             v
(4) Receives short-lived token bound to service permissions
             |
             v
(5) Sends request to read declared secret
             |
             v
(6) Secret Manager authenticates and evaluates policy
             |
       +-----+-----+
       |           |
       v           v
    ALLOW         DENY
    returns value returns nothing
       |           |
       +-----+-----+
             v
(7) Records audit metadata (no payload logged)
             |
             v
(8) Service uses secret only within needed scope
~~~

Critical checkpoints:

1. **No self-asserted identity:** API clients must never send `"service=payment"` and be trusted at face value. Identity must be verified by tokens/certificates and platform bindings.
2. **Separate token acquisition from secret reading:** holding a valid token does not grant access to every resource; the secret manager still enforces policy on every request.
3. **TLS in transit:** connections to the secret manager must be encrypted, verifying server certificates and restricting trusted endpoints.
4. **Never log secret payloads:** log only error codes, permitted requested resource identifiers, principal identity, and trace IDs.
5. **Limit lifetimes:** tokens and credentials should be short-lived where suitable, with renewal and revocation mechanisms.
6. **Permission errors are real failures:** if a service receives `403`/permission denied, never fall back to an admin account or a secret copied into a config file.

## 8. Choosing How to Deliver Secrets to Applications

The same secret manager can deliver secrets through multiple mechanisms, each creating different boundaries and operational costs.

| Mechanism | Advantages | Limitations / Conditions to Watch |
|---|---|---|
| App calls Secret Manager API/SDK | Per-workload auth; traceable reads; supports versioning and refresh | Must handle caching, timeouts, transient errors, and API call volume |
| Mounted read-only secret file | App reads from stable path; integrates easily with cert/keystore libraries | File permissions, content updates, container snapshots, and refresh must be designed |
| Passed via environment variables | Simple for startup config | Values can leak via debug, crash dumps, or process inspection; changes usually require restart |
| Agent/sidecar secret sync | Reduces access logic in app; can auto-refresh files | Sidecar/agent also needs identity and policy; adds operational component requiring sync and error handling |
| Dynamic per-session credentials | Short TTLs and isolated database privileges | Requires backend support for session issuance/revocation and app renewal logic |

**No mechanism is "automatically secure" merely by choosing an API, mount, or env var.** Evaluate who can access the process, Pod, host, deployment manifest, logs, telemetry, and secret store, and verify the runtime genuinely uses the intended identity.

In a Spring Boot app, non-sensitive config such as timeouts, logical endpoint names, and feature flags can flow through regular config. Secrets should be retrieved through a dedicated adapter, such as an interface:

~~~java
public interface SecretResolver {
    SecretValue read(String logicalSecretName);
}
~~~

The application calls by **fixed logical name** like `"payment-gateway-api-token"`; the adapter attaches runtime identity and maps to the right resource for the current environment. `SecretValue` here is an illustrative type; actual implementations depend on the SDK and how sensitive data is retained or cleared in memory.

Never let callers pass arbitrary secret paths from user requests. If an endpoint accepts any path and reads it using the service's permissions, the application becomes a **confused deputy** leaking data even when the secret manager restricts the service to a scoped prefix.

## 9. Kubernetes: ServiceAccounts, Secrets, and Permission Boundaries

In Kubernetes, distinguish three layers:

1. **Workload identity:** the `ServiceAccount` used by the Pod, which can federate with an external secret manager via workload identity.
2. **Kubernetes `Secret` object:** the resource holding data exposed to Pods via mounts/env, protected by RBAC and storage controls.
3. **Kubernetes API permissions:** `Role`/`ClusterRole` and `RoleBinding`/`ClusterRoleBinding` controlling who can access `Secret` objects via the API.

These three concepts are related but distinct. For example, a Pod configured to mount a `Secret` does not need a `ServiceAccount` authorized to call the Kubernetes API to `get` that `Secret`. Kubelet handles mounting for the Pod; granting API `get`/`list` Secret permissions to the application expands the attack surface unnecessarily.

Illustrative manifest **focused solely on attaching a ServiceAccount and mounting a specific Secret**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-worker
  namespace: payment-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payment-worker
  template:
    metadata:
      labels:
        app: payment-worker
    spec:
      serviceAccountName: payment-worker-sa
      containers:
        - name: payment-worker
          image: example.invalid/payment-worker:1.0
          volumeMounts:
            - name: payment-credentials
              mountPath: /run/secrets/payment
              readOnly: true
      volumes:
        - name: payment-credentials
          secret:
            secretName: payment-worker-credentials
~~~

This example assumes the namespace, `ServiceAccount`, and `Secret` object already exist. The image path is illustrative, not a runnable image. **Never put secret values inside a Deployment manifest.**

Notes when using Kubernetes Secrets:

- Use dedicated namespaces and access policies per workload and environment. Namespaces are helpful administrative boundaries, yet insufficient if users can create or edit Pods to mount Secrets in that namespace.
- Enable encryption at rest for secrets in the control-plane datastore and enforce least-privilege RBAC for users, controllers, and service accounts.
- Never grant `get`/`list`/`watch` on Secrets via the Kubernetes API to every service account by default.
- Control who can inspect Pod specs, `exec` into containers, read mounted files, and access nodes; indirect read access can still expose secrets.
- When mounted Secrets update, applications may need file-watching logic and client reloads. Secrets injected as env vars do not auto-update inside running processes.
- If using the Secrets Store CSI Driver or an equivalent integration, verify sync behavior, identity permissions, and refresh frequency against your system's documentation.

**Architectural question to answer:** do secrets originate in Kubernetes, in a dedicated secret store, or get synced from elsewhere? Maintain one clear authoritative lifecycle to avoid version drift between copies.

## 10. Read Permissions Must Bind Service, Environment, and Operation

A policy easily fails if it relies only on service name and ignores execution context. Saying "`payment-worker` can read `payment-key`" leaves unclear whether **dev** `payment-worker` can read **prod** keys.

Bind at least the following dimensions where supported:

- **Service:** logical workload identity verified via cryptographic authentication rather than self-sent headers.
- **Environment:** dev/staging/prod must have isolated permissions and resources.
- **Deployment boundary:** namespace, cluster, cloud account/project, or trust domain.
- **Operation:** read value, read metadata, list, create version, switch version, delete.
- **Resource:** specific secret ID or intentionally narrow prefix; avoid broad wildcards.
- **Time/lifetime:** tokens and credentials remain valid only as long as needed.

Illustrative permission test matrix:

| Request | Expected Result | Rationale |
|---|---|---|
| `payment-worker/prod` reads `prod/payment/gateway-api-key` | Allow | Correct identity, environment, and resource |
| `notification-worker/prod` reads `prod/payment/gateway-api-key` | Deny | Unauthorized cross-service access |
| `payment-worker/staging` reads `prod/payment/gateway-api-key` | Deny | Wrong environment |
| `payment-worker/prod` deletes `prod/payment/gateway-api-key` | Deny | Runtime only needs read |
| `payment-worker/prod` lists all `prod/*` | Deny | No need to enumerate entire store |
| `payment-rotator/prod` adds version of Payment secret | Allow within narrow scope | Dedicated rotation role |
| Token with wrong audience or expired reads any secret | Deny | Identity fails authentication checks |

Never test only the happy path. **Denied** test cases prove permission boundaries are truly enforced.

## 11. Lifecycle Management: Create, Read, Rotate, and Revoke

A secret has a lifecycle, not a static value created once.

### 11.1. Creation and Provisioning

Define the owner, purpose, environment, consuming identities, expiration, issuing source, and allowed operations. Secrets should be created inside the proper store by an authorized workflow, and the service granted read access afterward. Never pass secret values over chat or paste them into tickets to "hand them over."

### 11.2. Usage and Observability

The service authenticates via workload identity and reads its authorized secret. The store logs request metadata and the allow/deny decision; the application holds the value only as long as needed. Never log payloads or place secrets into trace attributes, metric labels, or exception messages.

### 11.3. Non-Disruptive Rotation

A sample workflow when two concurrent credentials/versions are supported:

1. Create a new version while keeping the old version valid during a controlled transition window.
2. Verify the new version in an appropriate environment or canary.
3. Have services load the new version and refresh connection pools/clients if required.
4. Monitor authentication success rates, connection errors, and audits of old-version reads.
5. Once all consumers have migrated and the safety window closes, revoke the old version.
6. Confirm no consumers still rely on the old version; update metadata and rotation schedules.

Not every backend supports two concurrently valid versions. For systems allowing only one active password, rotation needs another strategy: alternating two accounts, dynamic credentials, or scheduled maintenance windows. Never assume values can always be swapped without coordinating with the application.

### 11.4. Revocation and Deletion

When a service is decommissioned or credentials are suspected of exposure, revoke access at the origin, invalidate tokens/secrets at the issuer, switch applications to new credentials, and hunt for lingering copies. Deleting an entry in the secret manager does not necessarily invalidate credentials at target systems—for example, a third-party API key remains usable until revoked at that provider.

### 11.5. Periodic Reviews

Reconcile existing secrets against running workloads, owners, and active permissions. Strip permissions from retired services and verify new services do not inherit overly broad policies. Automate detection of ownerless secrets, approaching expirations, or secrets unread for extended periods.

## 12. Tricky Details: Caching, TTL, and Version Synchronization

Reading secrets on every request adds latency and creates a tight runtime availability dependency on the secret manager. Consequently, many systems cache secrets in-process or via an agent. Caching must be explicitly designed:

- **Cache scope:** strictly inside the authorized process/service; never place secrets in a shared cache readable by other services.
- **TTL:** lifetime aligned with rotation capabilities and credential exposure limits.
- **Refresh:** proactive refresh or version-change-triggered refresh, avoiding synchronized refresh storms across all instances.
- **Failure policy:** when the secret manager is temporarily unreachable, use cached values only while valid and policy-permitted; never indefinitely extend revoked credentials.
- **Atomic replacement:** when loading a new secret, clients or connection pools must transition safely without mixing old and new keys/versions mid-transaction unpredictably.
- **Rollback:** define when reverting to a prior credential is possible; if the old credential was revoked, rolling back the binary must still work with the new credential.

With short-lived tokens, distinguish **the lifetime of the token used to read the secret**, **the lifetime of the secret itself**, and **the lifetime of active connections using the secret**. All three can differ. Revoking database credentials may not immediately terminate existing open connections; check your database and connection pool semantics.

Never promise "instant rotation" if caches, un-refreshed file mounts, or startup-only processes remain. Measure end-to-end propagation latency and factor it into your plan.

## 13. Handling Secret Store or Identity Provider Outages

Proper secret management introduces an infrastructure dependency. Design how services behave when that dependency fails.

**Service fails to fetch a required secret at startup:** ideally fail startup or report unready with a sanitized error code, rather than booting "successfully" and failing obscurely on the first request.

**Running app hits temporary secret manager timeouts:** continue using valid cached secrets within policy limits, retry with bounded backoff and jitter, raise alerts, and keep business traffic stable if security contracts permit. Once the cache expires or revocation is signaled, prioritize rejecting operations requiring the secret over using forbidden values.

**Identity token expires:** the application or agent must renew tokens properly. Never fall back to a broader-privilege service account when refresh fails.

**Receiving `403`/Access Denied:** inspect policies, workload identity, environment, and resource names; do not retry aggressively since this usually indicates a permission or config error rather than a transient fault.

**New secret version is bad:** recover via the designed rotation workflow if the prior version is still accepted. When rolling back, base decisions on actual feasibility and never broaden permissions to bypass errors.

**Leaked secret:** treat as a high-priority security incident; record timestamp and scope, revoke credentials at the issuer, issue a new version, inspect access logs, and tighten overly broad policies. Never place the leaked value itself into investigation logs.

## 14. Auditing: Proving Who Read What, When, and Whether Allowed

Secret manager audit logs must answer:

- Which identity made the request?
- Which resource was requested, from which workload/environment?
- Was the operation read, list, write, rotate, or delete?
- Was the decision allow or deny?
- When did the request occur, and which request ID was associated?
- Is there anomalous behavior compared to baseline activity?

Illustrative audit record containing **metadata only**:

~~~json
{
  "timestamp": "2026-11-12T02:00:00Z",
  "principal": "prod/payment-worker",
  "operation": "read_secret_value",
  "resource": "prod/payment/gateway-api-key",
  "decision": "allow",
  "requestId": "example-request-001"
}
~~~

Never add `secretValue`, `Authorization` headers, or access tokens to audit records.

Alert-worthy signals:

1. A service suddenly reads numerous secrets outside its normal baseline.
2. Spikes in `deny` decisions on paths outside an identity's scope.
3. A staging service attempting to read production secrets.
4. Repeated attempts using invalid or expired tokens.
5. Secrets nearing expiration with no sign that consumers have transitioned versions.
6. A runtime identity requesting unauthorized administrative operations.

Audit logs are themselves sensitive data because they reveal service topology and resources. Restrict viewing to authorized personnel with proper retention and log-integrity protections.

## 15. Comparing Architectural Options

| Option | When to Use | What Must Be Protected |
|---|---|---|
| Centralized secret manager + workload identity | Many services/environments needing consistent auditing and rotation | Per-service policies, environment boundaries, availability dependencies |
| Direct Kubernetes Secrets | Small scope or environments with strong existing governance | RBAC, Pod-creation rights, encryption at rest, node access |
| Secret manager + CSI/agent mount | Apps requiring files without convenient SDK integration | Agent identity, file permissions, refresh, version sync |
| Short-lived dynamic credentials | Databases and backends supporting per-session grants | Leases, renewal/revocation, open connections, expired-token handling |
| KMS/HSM in-place key operations | Signing/decryption keys needing protection against private-key export | Cryptographic operation permissions, rate limits, auditing |

Choose based on threat model, deployment topology, identity platform, and rotation needs; do not add new infrastructure merely because it is called a "secret manager." Regardless of choice, the goal remains separate workload identities, minimal permissions, and observable lifecycles.

## 16. End-to-End Design Scenario

A system has three flows:

~~~text
Client -> Order API -> Order Database
                  |
                  +--> Payment Worker -> Payment Provider
                  |
                  +--> Notification Worker -> Email Provider
~~~

### 16.1. Inventory Secret Needs

| Service | Secrets Needed | Not Needed |
|---|---|---|
| Order API | `order-db-credential` | `payment-gateway-key`, `email-token` |
| Payment Worker | `payment-gateway-key` and Payment's own DB credentials if any | `order-db-credential`, `email-token` |
| Notification Worker | `email-provider-token` | `order-db-credential`, `payment-gateway-key` |

Scope each connection by business privilege: Order API only accesses Order schemas/tables; Payment Worker only receives privileges needed to execute payments and persist its own state.

### 16.2. Authorization

Create three separate runtime principals. Allow policies grant read access only to a fixed list of resources per service. Grant no store-wide `list` and no `write`/`rotate` to runtimes. Payment's rotation operator account can manage Payment secrets without implicitly reading Notification secrets.

### 16.3. Runtime Delivery

Each workload receives its own identity. When needed, clients read secrets via an adapter. The API/agent returns values only when identity and policies match. Declare environment-specific logical paths without packaging secret payloads inside JARs.

### 16.4. Payment Gateway Rotation

Operations issues a new key from the provider, stores a new secret version, rolls Payment Worker onto the new version, and verifies test transactions. Once every instance uses the new key, revoke the old key in both the secret manager and the provider. Order API and Notification Worker require no restarts because neither depends on that secret.

### 16.5. Simulating a Denied Access Case

Have Notification Worker attempt to read the Payment key using Notification's own identity. Expected result: the secret manager denies access, returns no payload, and logs a `deny` audit event. This directly proves cross-service isolation.

### 16.6. Handling Expired Versions

Start Payment Worker when the gateway credential has been invalidated. Expected result: the workload refuses to process payments with an invalid token, emits clear operational signals, does not grab another service's token, and resumes serving only after receiving a valid credential.

## 17. Common Design Mistakes

**One role for all microservices.** Easy to configure initially, yet turns a small breach into total secret exposure. Isolate identities and secret lists per service.

**Letting runtime services create and delete secrets.** Services typically only need read access; broad admin rights magnify damage if code or tokens are compromised. Separate provisioning/rotation permissions.

**Enforcing access only by path checks in code.** A compromised app can query the secret store directly with its credentials. The secret store itself must enforce policies based on verified identity.

**Sharing secrets across dev, staging, and production.** Attackers can pivot from weakly protected environments into production. Isolate credentials and trust boundaries per environment.

**Treating Kubernetes Secrets as full encryption.** Base64 is not encryption; alongside encryption at rest, enforce RBAC, Pod-creation controls, node hardening, transport security, and rotation.

**Injecting secrets into env vars assuming nobody can read them.** Evaluate debug access, process inspection, crash dumps, logs, and runtime admin tools. File mounts or APIs may be easier to constrain in some cases.

**Rotating secrets without managing consumers.** New keys sit in the store while running processes keep old values. Design refresh mechanics, measure propagation times, and revoke only once dependencies have migrated.

**Granting wildcards for convenience.** As new secrets are added, old services unexpectedly gain access. Keep resource scopes tight and review policy changes like code changes.

**Skipping audits and negative tests.** Verifying Payment can read Payment's key is insufficient; verify Notification cannot read it and staging cannot read prod.

**Logging payloads when troubleshooting errors.** `403`s and timeouts can be debugged via request IDs, metadata, and policy status without printing secret values.

## 18. Hands-On Exercise: Designing Per-Service Read Policies

A demo system has four workloads:

- `catalog-api`: serves product catalogs; calls no external systems requiring secrets.
- `order-api`: reads credentials for Order Database.
- `payment-worker`: reads the Payment Provider API key.
- `notification-worker`: reads the SMTP token.

The system has two environments: `staging` and `production`.

**Exercise tasks:**

1. Build a `principal × secret × operation` matrix granting minimal read access only. `catalog-api` receives no secret permissions if unneeded.
2. Design resource naming to keep `staging` and `production` separated. Explain how the secret store verifies the environment rather than trusting caller-declared names.
3. Write conceptual default-deny policies. Define a separate principal for creating and rotating secrets.
4. Trace the flow from workload identity to the secret manager and how services receive secrets at runtime.
5. Propose at least four allow/deny test cases: service reading its own secret, another service reading it by mistake, staging reading prod, and runtime trying to delete a secret.
6. Define the gateway key rotation workflow when the provider allows two concurrent keys during a transition window.
7. Describe when applications may continue using valid cached secrets vs. when they must halt operations requiring the secret.

A sound solution ensures Payment Worker has no path to read SMTP tokens or Order credentials; write/rotate permissions belong to a separate role; deny decisions are enforced by the secret manager with audit metadata. Specific TTLs, refresh intervals, and implementation details depend on the chosen platform.

## 19. Conclusion

Secret management in microservices is a problem of **identity, authorization, and lifecycle**, not simply hiding configuration strings elsewhere. Each service needs a verifiable runtime identity, least-privilege read access to the exact secrets and environments it requires, delivery mechanisms that avoid leaking payloads, and measurable rotation and revocation procedures.

When Order, Payment, and Notification have isolated permission boundaries, a bug or breach in Notification cannot easily become a path to steal Payment's keys. That isolation must be proven through source-level policies, negative access tests, and audit trails—and maintained as services, environments, and credentials evolve.