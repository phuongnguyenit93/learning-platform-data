# Rotating Secrets, Certificates, and Connection Details

## 1. Why Is Rotation an Architectural Requirement in Microservices?

A microservice typically connects to many systems: databases, caches, message brokers, identity providers, third-party APIs, and internal services. These connections rely on passwords, API keys, OAuth client secrets, private keys, TLS certificates, tokens, or workload identities. Beyond secrets, applications require endpoints, hostnames, ports, truststores, and connection properties.

**Rotation** is the process of replacing an active version of a credential, key, certificate, or connection configuration with a new version, migrating consumers to the new version, and ceasing acceptance of the old version. Rotation happens periodically or urgently when credentials leak, permissions are revoked, expirations approach, providers change, or infrastructure is replaced.

A seemingly simple change can cause an outage:

- The database password changed, while running instances still use the old value.
- A new TLS certificate was deployed, while clients do not yet trust the new CA.
- The Identity Provider signed JWTs with a new key, while verifying services still cache old public keys.
- DNS points to a new database, while connection pools still hold TCP sessions to the old host.
- Secret Manager updated to a new version, while JVM environment variables are loaded only at startup.
- A weekly batch job still relies on the old key and breaks only after that key is revoked.

**Goal of good rotation:** reduce the window during which old credentials can be abused, preserve correct permissions, and maintain service availability within committed SLOs.

After this lesson, you will be able to inventory secrets, choose transitions with or without overlap windows, handle reloads for connection pools/TLS/JWKS, design monitoring and recovery, and distinguish scheduled rotation from credential compromise response.

## 2. Classifying What Needs Rotation

| Category | Examples | Special Considerations |
| --- | --- | --- |
| Access passwords/secrets | PostgreSQL password, Redis ACL secret | Consumers must use the new version when opening new connections |
| API keys | Payment provider keys, webhook sender keys | Providers may support only one key or multiple concurrent keys |
| OAuth client credentials | Client secret, `private_key_jwt`, mTLS client cert | Depends on the IdP's client registration policies |
| TLS leaf certificates | Ingress or service HTTPS certs | SANs, chains, private keys, expiry, and reload behavior |
| Root/intermediate CAs | Client/service-mesh trust bundles | Must coordinate trust on both sides before cutover |
| Signing keys | JWT issuer keys, webhook HMAC keys | Verifiers must know the new key; old keys need an expiration window |
| Encryption keys | KMS keys, data-encryption keys | Historical data may still need old keys for decryption |
| Workload identities | Short-lived service certs/tokens | Automated renewal tied to trust domains and identities |
| Connection configuration | DB hostnames, broker endpoints, DNS, ports | DNS caches, pools, ACLs, TLS hostnames, and data migration |

**Public certificates are not secrets**, though their corresponding private keys are secrets. **Endpoints are not necessarily secrets**, yet changing an endpoint can be as disruptive as rotating credentials because clients retain open connections or fail hostname verification.

Renewal, rotation, and revocation are distinct:

- **Renewal:** extending the lifetime of a credential/certificate, sometimes keeping the same key material.
- **Rotation:** transitioning to a new version, key, or identity.
- **Revocation:** invalidating an older version before or at expiration; can break unmigrated consumers.

Never apply one generic procedure while ignoring these differences.

## 3. Inventory, Ownership, and Dependency Boundaries

Before rotating, know who owns each credential, where it is issued, and who consumes it.

```text
Checkout Service
     |
     +--> PostgreSQL: db username/password + JDBC URL
     +--> Kafka: SASL credential + CA trust
     +--> Payment Provider: API key
     +--> Identity Provider: JWKS public key cache
     +--> Orders Service: mTLS certificate
```

For each dependency, a minimal inventory should record:

| Attribute | Details |
| --- | --- |
| Credential ID/version | Identifier containing no secret value; state (`active`/`retiring`) |
| Owner | Team responsible for issuance, permissions, revocation, and approval |
| Consumers | Service instances, workers, cron jobs, DR, environments, partners |
| Storage | Secret Manager, Vault, mounted secret file, KMS, workload identity |
| Access scope | Principal, role, tenant, allowed endpoints, ACLs |
| Expiry/TTL | Expiration, next rotation timestamp, grace period |
| Distribution | SDK fetch, volume, environment variable, agent, sidecar |
| Reload | Hot reload, close/recreate pool, rolling restart |
| Overlap | Does the provider accept old and new concurrently? |
| Evidence | Audit/metrics proving consumers switched to the new version |
| Recovery | Safe halt steps; how to reissue if old was revoked |

The inventory must include infrequent batch jobs, standby instances, partner integrations, and un-upgraded replicas. A secret removed from current configs may still linger in active connections, caches, or un-restarted workers.

## 4. Lifecycle and Version Transition Strategies

A clean lifecycle has four states:

```text
STAGED   → ACTIVE   → RETIRING   → REVOKED
issued     in use     overlap      rejected
```

When a provider supports two concurrent credentials, **expand → switch → contract** is far less disruptive than an instant cutover:

1. **Prepare:** issue the new credential with least privilege, store it securely in Secret Manager/PKI, and validate structure/expiry.
2. **Expand:** configure the verifier/server to accept both old and new during a bounded transition window.
3. **Canary:** move a subset of consumers to new; verify new connection creation and real business operations.
4. **Switch:** roll out all consumers, drain old pools/sessions, and monitor errors and version usage.
5. **Contract:** revoke old once no relevant consumers still require it.
6. **Post-check:** verify old is rejected, new continues working, and inventory/audits are updated.

```text
Old accepted  ─────────────────┐
New accepted       ──────────────────────────────>
                 ^          ^            ^
              publish    canary+rollout  revoke old
```

**Overlap windows must not stretch indefinitely.** Overlap enables safe transitions, yet also means both credentials could be abused if compromised.

If the provider allows only one active key, true overlap does not exist. Plan a coordinated cutover, verify simultaneous update capability, config propagation speed, permitted downtime, and recovery procedures. Never assume two credentials can always coexist.

## 5. Rotating Database Passwords and Active Connections

Suppose Orders Service connects to PostgreSQL as `orders_app_v1`. If the server changes the password before all consumers update, already-authenticated connections may stay alive while **new connections** using the old password fail. Connection pools can mask the issue until autoscaling, restarts, or connection drops occur.

### Safe Approach When the DB Allows Two Principals

1. Create `orders_app_v2` with exact least-privilege permissions.
2. Store the new credential in Secret Manager—never in repositories.
3. Verify new connections and required read/write permissions from a canary.
4. Roll out instances using v2, confirm readiness, and shift traffic.
5. Allow v1 instances to finish in-flight requests and close/drain pools.
6. Monitor v1 sessions, background jobs, and infrequent consumers.
7. Revoke `orders_app_v1` once no longer needed.

Illustrative SQL showing role separation without real passwords:

```sql
CREATE ROLE orders_app_v2 LOGIN;

-- Grant the business role per least-privilege policy.
GRANT orders_application_role TO orders_app_v2;
```

Exact syntax and privilege models vary by DBMS. Verify schema, table, sequence, default privilege, row-level security, and connection limit grants; never clone an admin role for convenience.

### If the DB Only Supports Changing Passwords on the Same Principal

Zero-downtime capability depends on the DBMS: some support dual passwords or grace periods, while others do not. Without overlap, design a cutover tailored to your environment, potentially requiring a brief maintenance window. Never assume a database accepts old passwords after a change without checking.

### Connection Pools and Java

HikariCP and other pools hold long-lived connections; updating a secret in a store does not automatically change passwords inside existing pools. Answer:

- Does the pool open new connections using a live credential supplier or a fixed value read at startup?
- Is true `DataSource` reload actually supported?
- When replacing a `DataSource`, how are in-flight transactions drained?
- Will connection timeouts, idle/max lifetimes, and retries cause reconnect storms during backend transitions?

In many Spring Boot systems, a **rolling restart** with readiness checks and draining is more predictable than swapping a live `DataSource` in place. Use hot reloads only after verifying pool and library lifecycles.

## 6. API Keys and OAuth Client Secrets

API keys can be bound to accounts, API scopes, IP allowlists, quotas, or specific merchants. A newly issued key does not automatically inherit identical permissions or quotas.

Workflow:
- If supported by the provider, create a second key and keep both old and new enabled.
- Distribute the new key via the secret store; have a canary use it for safe operations.
- Monitor `401`/`403` errors, rate limits, callbacks, and actual business functionality.
- Roll out across consumers and track which key/version still receives traffic.
- Disable the old key and confirm it is rejected.

For OAuth client secrets, the Client ID may remain unchanged while the secret rotates; overlap/rotation details are dictated by the IdP. When clients authenticate with `private_key_jwt` or mTLS, rotation involves signing keys or client certificates rather than secret strings.

When providers do not support dual keys, map every consumer thoroughly and coordinate cutover. Never pass new credentials through CI logs, tickets, emails, shell history, or URL parameters for convenience during transition.

## 7. TLS Certificate Rotation: Leaf Certs vs. CA Rotation

TLS connections depend on:
- Server certificate and private key.
- Client truststore/CA bundle.
- Hostname/SAN metadata and supported algorithms.
- For mTLS, client certificates and server-side truststores as well.

### Rotating Leaf Certificates While Keeping the Same CA

If the CA stays the same and clients already trust the chain, you can typically issue a new leaf certificate and reload ingress/servers:

```text
Trusted CA
    ├── old leaf (expires soon)
    └── new leaf (valid, correct SAN)
```

Verify: SAN matches real hostnames, full chain is served, private key matches the certificate, key usage/EKU are valid, expiry is accurate, and TLS configuration is intact. For Java services managing their own `SSLContext`, never assume processes re-read certificate files on disk automatically; you may need to recreate client/server contexts or perform a rolling restart.

Clients holding open TLS connections may continue using pre-cutover sessions. Explicitly test **new connection handshakes**, not just requests over existing pooled connections.

### Rotating Root or Intermediate CAs

Transitioning trust roots requires two-sided coordination:

```text
Step 1: Client trusts Old CA
Step 2: Client trusts Old CA + New CA
Step 3: Server presents certificate chain from New CA
Step 4: Client trusts New CA only
Step 5: Retire Old CA
```

If the server switches in Step 3 before clients finish Step 2, `unknown_ca` errors occur. When using certificate pinning, deploy new or backup pins prior to cutover. Never disable certificate or hostname verification to "work around" CA transition errors.

Monitor `tls_handshake_failures`, `certificate_expiry_seconds`, non-sensitive serial/issuer audit fields, and handshake results from clients across every region and network.

## 8. mTLS, Workload Certificates, and Automated Rotation

In a service mesh, workload identities receive short-lived certificates with automated renewal. This reduces reliance on static passwords while introducing operational responsibilities:

- The CA/issuer and agent remain available to renew before expiry.
- Workloads receive the right service/namespace/trust-domain identity.
- Peers receive updated trust bundles early enough.
- Service-to-service policies still enforce authorization by workload identity.
- Behavior is defined when certificates expire or the control plane is temporarily unreachable.
- Compromised workloads are not mitigated solely by waiting for certificates to expire if risk is high.

For example, `spiffe://prod.example/ns/orders/sa/orders-service` identifies the workload. It **does not replace** end-user authorization on invoices, accounts, or business data.

If TLS terminates at a sidecar, the service mesh can own the certificate lifecycle. If the Java application terminates TLS itself, engineers must verify how keystores/truststores reload and how connections close and reopen under the new certificate version.

## 9. Signing Key Rotation for JWTs and JWKS

Rotating signing keys adds a time dimension: existing tokens may **not have expired yet**, so consumers must still verify signatures from the old key during the validity window.

For asymmetrically signed JWTs, Identity Providers typically publish public keys via JWKS, and token headers carry `kid` to select the key. Typical scheduled workflow:

1. Publish the `NEW` public key in JWKS alongside `OLD`.
2. Wait for or force resource servers to refresh caches and verify using the new key.
3. Switch the issuer to sign new JWTs with `NEW` and the corresponding `kid`.
4. Wait until tokens signed by `OLD` expire, accounting for clock skew and cache TTLs.
5. Remove `OLD` from JWKS per policy.

```text
JWKS:       [OLD] → [OLD, NEW] ──────────→ [NEW]
JWT signer:  OLD ──────────────→ NEW ─────────>
Consumer:   refresh keys, verify both during overlap
```

Classic failure: issuer signs with `NEW` before verifiers can fetch `NEW`, triggering mass `401`s. Symmetric failure: removing `OLD` from JWKS too early rejects still-unexpired tokens.

Never trust arbitrary URLs or algorithms self-declared inside a token to fetch keys. Verifiers must pin expected issuer, audience, allowed algorithms, and trusted JWKS endpoints. If a private signing key is compromised, tokens signed with it may need immediate invalidation rather than keeping a long overlap for convenience.

Webhook HMAC secret rotation likewise requires supporting both old and new verifiers during transition if the provider supports it. Compare signatures using constant-time operations, cap the number of keys tried, and never log raw secrets.

## 10. Encryption Key Rotation and Historical Data

New passwords work for new connections, whereas **a new encryption key cannot automatically decrypt older ciphertext**.

With envelope encryption:

```text
KMS Key Encryption Key (KEK)
       |
       +-- wraps Data Encryption Key (DEK)
                     |
                     +-- DEK encrypts data
```

When rotating a KEK, older versions may still be needed to unwrap older DEKs. If an old key must be destroyed, rewrap DEKs or re-encrypt protected data—including backups, snapshots, and DR copies where applicable. Store key ID/version metadata alongside ciphertext so readers know which key decrypts it.

Switching an active KMS alias **does not mean** historical data has been re-encrypted. Deleting a key version still needed for decryption can render data unrecoverable. Key rotation requires its own data recovery plan and verification steps beyond checking that the running app stays up.

## 11. Changing Hostnames, Ports, and Connection Endpoints

Changing a database primary or broker endpoint also affects rotation:

```text
old-db.internal:5432 → new-db.internal:5432
                  |
                  +--> DNS cache
                  +--> JDBC URL / pool
                  +--> NetworkPolicy / firewall
                  +--> TLS hostname / SAN
                  +--> DB users / roles / data replication
```

Items to verify:

- **DNS TTL/caching:** updating DNS records does not ensure every JVM, proxy, and SDK resolves the new IP immediately.
- **Connection pools:** existing connections remain pinned to the old IP and require draining/reconnecting.
- **TLS:** the new endpoint's certificate must match the hostname requested by clients.
- **Networking:** routes and ACLs to the new address are provisioned before cutover.
- **Credentials:** the target database or broker has matching principals and grants.
- **Data:** replication, transactions, and failover state are safe.
- **Rollback:** reverting to the old primary risks split-brain or lost writes after cutover.

For Kafka, `bootstrap.servers` only provides initial metadata; clients subsequently connect to brokers' `advertised.listeners`. Updating only the bootstrap hostname is sometimes insufficient.

When timelines and architecture permit, separate endpoint changes from credential rotations into distinct changes to simplify fault isolation.

## 12. Delivering New Secrets to Microservices

| Mechanism | Characteristics | Caveats |
| --- | --- | --- |
| Secret Manager SDK | IAM, auditing, versioning, on-demand fetch | Cache TTLs, networking, quotas, and bootstrap |
| Mounted file / CSI | Updates file contents without rebuilding images | App must reload; watch atomic updates and file permissions |
| Environment variables | Easy setup for legacy apps | Running processes generally do not pick up new values |
| Vault/sidecar agent | Agent renews and writes credentials | Agent availability, file ownership, app reload |
| Short-lived workload identity | Minimizes static passwords | Renewal, clock skew, token caching, trust boundaries |

Never store secrets in Git, Docker images, static build artifacts, or logs. On Kubernetes, `Secret` holds sensitive data yet still requires RBAC, encryption at rest, and proper auditing. Environment variables sourced from Kubernetes Secrets reflect values at container start; mounted volumes can update asynchronously, though apps must re-read them. `subPath` mounts follow different update semantics.

Example of Spring Boot receiving credentials at startup:

```yaml
spring:
  datasource:
    url: REPLACE_WITH_ENV_ORDERS_DB_URL
    username: REPLACE_WITH_ENV_ORDERS_DB_USER
    password: REPLACE_WITH_ENV_ORDERS_DB_PASSWORD
```

These placeholders illustrate **values supplied from a secret store or environment**, not literal YAML to deploy verbatim. How properties map from environment variables and get injected depends on your deployment mechanism.

Updating a value in Secret Manager does not automatically cause Spring beans or HikariCP to switch versions unless the app supports reloading. For most applications, triggering a rollout pinned to an explicit secret version is the most predictable option.

## 13. Rolling Deployment, Readiness, and New Connections

A workload update workflow:

```text
New secret version available
              |
              v
Canary pod starts with NEW
              |
              v
Connect to dependency + exercise safe operation
              |
              v
Readiness passes → receive traffic
              |
              v
Progressive rollout of remaining replicas
              |
              v
Old replicas drain → close old pools
              |
              v
Old credential usage reaches zero
```

Distinguish:
- **Liveness:** process is alive; does not prove all credentials have updated.
- **Readiness:** instance is fit to accept requests; should verify critical connections safely without overloading backends.
- **Synthetic test/canary:** verifies **opening new connections** and running a real business operation, not just receiving HTTP 200 from a health endpoint.

Avoid rolling out all replicas simultaneously, which can cause hundreds of pools to reconnect at once; pace rollouts with concurrency limits and backoff/jitter on reconnects. For long-running transactions, configure `preStop`/graceful drain timeouts instead of tearing down pools the instant a Pod leaves the load balancer.

## 14. Metrics, Auditing, and Completion Evidence

Monitor at least the following non-sensitive dimensions by dependency, service, and credential version:

| Metric | Meaning |
| --- | --- |
| `credential_age_days` / `rotation_last_success` | Credential age and timestamp of last successful rotation |
| `certificate_expiry_seconds` | Time remaining before certificate expiration |
| `auth_failures_total` | DB auth, SASL, OAuth `401`/`403`, and credential rejections |
| `tls_handshake_failures_total` | CA, hostname, or certificate mismatches |
| `new_connections_total` | Confirms new connections are created after rotation |
| `connection_pool_active` / `pending` | Pool saturation and reconnect storms |
| `old_credential_usage` | Consumers still not migrated to the new version |
| `rotation_phase_failures_total` | Failures in prepare, canary, switch, or revoke phases |
| `request_error_rate` and `p95_latency` | Impact on end users |

Metric names are illustrative; real implementations may vary. Never put passwords, private keys, bearer tokens, or connection strings with secrets into metric labels, spans, or logs. If recording key IDs or certificate serials for version tracking, control label cardinality and telemetry access.

**Rotation is complete only when:** all required consumers open new connections with the new credential, real functionality passes, old credential usage stays zero over a sufficient observation window, the old credential is disabled, and negative testing confirms the old credential is rejected. Seeing `"new version created"` in the secret store is not enough.

## 15. Rollback vs. Incident Response

### Scheduled Rotation

During the overlap window, if the canary fails, halt rollout and temporarily revert to the old credential while it remains safe. Once revoked, "re-enabling old" may violate policy or be impossible; issue a fresh valid version instead of resurrecting a destroyed secret.

### Compromised Secret or Private Key

When compromise is evidenced:
1. Scope the credential, consumers, permissions, and potential unauthorized access.
2. Prioritize shrinking the window in which the old credential can be abused: emergency-revoke/disable if risk demands, even at the cost of controlled disruption.
3. Issue a new secret/key from a trusted environment and redistribute to consumers.
4. Inspect access audits, anomalous operations, and any privilege/persistence changes.
5. Hunt for leaked copies in Git history, CI logs, tickets, backups, container layers, and crash dumps.
6. Document blast radius, recovery steps, and preventive updates.

If a JWT signing key is compromised, tokens signed with the old key may no longer be trustworthy; prepare invalidation, forced re-login, or extra verification. If an encryption key is compromised, evaluate and re-encrypt affected data as needed; merely generating a new key does not protect ciphertext already copied.

**Data rollback warning:** after switching database primaries, pointing connections back to the old primary can lose transactions written to the new primary. Restoring connectivity and restoring consistency are separate problems.

## 16. Common Failure Modes

| Symptom | Common Root Cause | Prevention |
| --- | --- | --- |
| Service fails only after restart | Existing connections survived; new password not loaded | Canary tests fresh startup and new connections |
| `401` after JWT signing key change | JWKS cache lacks new public key | Publish new key before switching signer |
| Valid unexpired tokens rejected | Old key removed too early | Factor in token TTL, skew, and cache TTLs |
| TLS handshake `unknown_ca` | Clients lack new root CA | Dual trust before server cutover |
| TLS hostname mismatch | New endpoint has wrong SAN | Validate certificates against actual hostnames |
| Pools exhaust after deploy | Simultaneous reconnects or rejected new credentials | Progressive rollout and pool sizing |
| Batch job breaks a week later | Infrequent consumer omitted from inventory | Inventory all consumers and run periodic checks |
| Data lost after KMS key change | Old key destroyed before rewrapping ciphertext | Retain decryption keys for historical data |
| Secret file updates but app uses old value | No reload contract | Verified hot reload or rolling restart |
| Kafka client fails to reach new brokers | Wrong `advertised.listeners` or ACLs | Validate bootstrap and broker endpoints |
| New secret leaks in logs | Debug dumps or config printers include credentials | Redaction, access controls, proper secret handling |

## 17. Safe Workflow Automation

```text
Discover consumers + owner
             |
             v
Issue NEW with least privilege
             |
             v
Store NEW securely, record version
             |
             v
Enable overlap if supported
             |
             v
Canary + new-connection validation
             |
             v
Rollout consumers progressively
             |
             v
Observe OLD usage = 0
             |
             v
Revoke OLD, negative test
             |
             v
Audit + schedule next rotation
```

Automation requires these properties:
- **Idempotent:** re-runs do not spawn infinite credentials or revoke the active version.
- **Version-aware:** every step pins IDs/versions rather than blindly referencing `"latest"`.
- **Least privilege:** the controller holds only permissions needed to issue/revoke its assigned secret types.
- **Time-bound:** overlap windows have deadlines and alert when exceeded.
- **Recoverable:** halts safely during canary/rollout; never auto-revokes without verifying migration.
- **Concurrency-safe:** prevents two workflows from rotating the same principal uncoordinatedly.
- **Observable:** emits per-phase events, actors, and outcomes without logging secrets.
- **Failure-aware:** Secret Manager/CA outages have clear policies for running services and expiring credentials.

Each provider needs an adapter matching its semantics. Never force the exact same `"set password, restart all, revoke"` workflow onto DB credentials, CAs, and signing keys.

## 18. Practice Exercises

**Exercise 1 — Inventory.** Diagram Checkout calling PostgreSQL, Kafka, and Payment Provider. For each path, list owner, credential type, storage, consumers, TTL, and reload method. Include at least one infrequent cron/worker.

**Exercise 2 — Database credentials.** Design a rotation from `orders_app_v1` to `orders_app_v2` via rolling deployment. Specify canary criteria, HikariCP draining, how to identify old connections, and when to revoke v1.

**Exercise 3 — Root CA.** Half of the clients still trust only the old CA while the server plans to serve certs from a new CA. Order the steps for updating truststores, server certs, and retiring the old root. Specify real client handshake tests.

**Exercise 4 — JWT keys.** Tokens live up to 30 minutes and JWKS caches for 10 minutes. Build a timeline to publish the new key, switch the signer, wait for old tokens to expire, and remove the old key. Explain how the timeline changes if the old key is compromised.

**Exercise 5 — Endpoints.** The database moves to a new hostname. Analyze DNS/JVM caching, connection pools, TLS SANs, firewalls, replication, and rolling back without split-brain.

**Exercise 6 — Automation.** Design a `STAGED → ACTIVE → RETIRING → REVOKED` state machine and transition guards. Specify when automation must pause and page an operator instead of auto-revoking.

## 19. Takeaways

- **Rotation is a cross-component change**, spanning issuers/providers, secret stores, services, connection pools, and audits.
- **Expand → switch → contract** works only when old and new can be accepted concurrently; otherwise, plan an explicit cutover.
- **Leaf certificates, root CAs, JWT signing keys, and encryption keys have distinct lifecycles**; historical data in particular may require older keys for decryption.
- **DNS, TLS truststores, JWKS caches, JVM configs, and connection pools** can retain stale state after central configuration updates.
- **Verify new connections and fresh startups/canaries**, not merely surviving connections or secret store status.
- **Never revoke old credentials without sufficient migration evidence**, unless a security incident demands emergency revocation.
- **Never leak secrets** via Git, images, CI logs, diagnostics, telemetry, or deployment runbooks.

### Further Reading

- NIST SP 800-57 Part 1 — Recommendation for Key Management: https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final
- RFC 5280 — X.509 Certificate and CRL Profile: https://www.rfc-editor.org/rfc/rfc5280
- RFC 7517 — JSON Web Key (JWK): https://www.rfc-editor.org/rfc/rfc7517
- RFC 8725 — JSON Web Token Best Current Practices: https://www.rfc-editor.org/rfc/rfc8725
- Kubernetes Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- OWASP Secrets Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
- SPIFFE Concepts: https://spiffe.io/docs/latest/spiffe-about/overview/

Exact parameters and reload/revocation mechanics depend on your DBMS, Identity Provider, Secret Manager, service mesh, and runtime libraries. Verify against current implementation documentation before applying to production.