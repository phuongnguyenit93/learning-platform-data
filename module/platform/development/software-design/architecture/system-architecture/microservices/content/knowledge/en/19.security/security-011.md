# Audit Logging and Incident Response for Exposed Credentials in Microservices

> **Topic:** Software Design Architecture → System Architecture → Microservices → Security.
>
> **Lesson:** Design reliable audit logging to establish **who did what, to which resource, when, and with what outcome**, while preparing workflows to **detect, revoke, replace, investigate, and recover** when passwords, API keys, access tokens, signing keys, or other credentials are exposed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish audit logs, application logs, distributed traces, and metrics; select security events to record at each microservice boundary.
2. Design consistent audit event schemas capturing actor, action, target, outcome, timestamps, origin, and correlation IDs without leaking secrets.
3. Explain integrity, searchability, access control, retention, and failure-handling requirements for logging systems.
4. Recognize common credential leak paths: source code, CI/CD, configs, logs, requests, container images, and workstations.
5. Build runbooks to revoke/rotate credentials, assess blast radius, investigate suspicious activity, and verify safe system recovery.
6. Test both the **audit trail** and the **response workflow**, including cases where attackers attempt using credentials before revocation takes effect.

Examples assume a system comprising an API Gateway, Identity Provider (IdP), business services, a message broker, databases, a secrets manager, and a centralized observability platform. No single configuration fits every organization: credential scopes, token technologies, retention periods, and data-handling policies must be tailored to the actual system.

## 2. Why Do Microservices Need Audit Logs?

Consider an order flow:

~~~text
Web/Mobile
    │
    ▼
API Gateway ── validate bearer token ──► Identity Provider / JWKS
    │
    ├──► Order Service ──► Inventory Service ──► Inventory DB
    │         │
    │         └──────────► Payment Service ──► Payment Provider
    │
    └──► Admin Service ───► IAM / Secrets Manager

Audit events from Gateway, IdP, and each service
              │
              ▼
          Audit Pipeline
              │
              ▼
      Protection/monitoring/search
~~~

A single user request can touch five services and three data stores. If a payment transaction is altered without authorization, Gateway logs alone are insufficient:

- Gateway knows which account sent the request and whether the token was valid.
- Order Service knows who requested modifying which order, which permissions were checked, and the modification result.
- Payment Service knows whether a refund command executed or was denied.
- IAM/IdP knows which tokens/credentials were minted, refreshed, revoked, or used from an unusual location.
- Secrets Manager knows which workloads accessed which secrets.

An **audit trail** is an evidentiary chain linking related events to answer investigative questions. It supports incident forensics, accountability, anomaly detection, and proving that critical controls operated.

If each service logs only `"request completed"` without recording actor, target, and authorization decisions, reconstructing what happened after credential theft becomes nearly impossible.

## 3. Distinguishing Observability Data Types

| Type | Primary Question | Example | Limitations |
| --- | --- | --- | --- |
| **Application log** | What is code executing or failing on? | `"Inventory HTTP 503"`, stack trace | May lack actor or security decisions |
| **Distributed trace** | Which services did the request traverse and how long did it take? | `traceId`, `spanId`, latency | Often sampled; not a complete audit record |
| **Metric** | Are rates, ratios, or latencies abnormal? | auth failures/min, revoke count | Aggregated data cannot trace individual actions |
| **Audit log** | Which subject acted on which resource, allowed or denied, with what outcome? | admin changed user role | Requires completeness, integrity, and restricted access |
| **Security alert** | When must humans or automation respond? | one token used from two unusual regions | Derived inference; prone to false positives |

Never rely on distributed tracing as your sole audit system: sampling can drop the exact critical request. Likewise, a dashboard of total login failures cannot replace proof of which user was targeted, in which tenant, and at what time.

**Separate two event classes:**

- **Intent/decision:** who requested the action, and whether the system allowed or denied authorization.
- **Outcome/effect:** whether execution actually succeeded, failed, or ended in an unknown state.

For instance, `"refund requested"` differs from `"refund settled"`. Logging one event at task start and treating it as completed creates misleading trails.

## 4. Threat Model: What Does Credential Exposure Lead To?

A **credential** is a secret or proof used by systems to verify identity/access rights. Common types:

| Credential | Example | Exposure Risk |
| --- | --- | --- |
| API key | Key calling Payment Provider | Quota abuse, API access, or initiating transactions within key scope |
| Service account key | Cloud access key, JSON private key | Cloud resource access under the account's IAM permissions |
| DB password | JDBC username/password | Reading, modifying, deleting data, or pivoting via DB |
| OAuth access token | Short-lived Bearer token | Calling APIs as the subject until expiry or invalidation |
| OAuth refresh token | Token minting new access tokens | Sustaining long-term access unless properly revoked |
| Session cookie | Web session cookie | Session hijacking while valid without extra binding controls |
| JWT signing key | Issuer private key or HMAC secret | Forging arbitrary tokens within matching trust and algorithms |
| mTLS client private key | Workload private key | Impersonating mTLS client while cert and trust chain remain valid |
| SSH key | Private key for host/bastion access | Accessing hosts or repositories within key permissions |
| CI/CD deploy token | Artifact deployment token | Altering software, images, or infrastructure if permitted |

Real impact depends on **scope, permissions, usage constraints, lifetime, revocability, and which systems trust that credential**. Never equate an expired read-only access token with an issuer's root signing key.

Common leak paths: commits to repositories, pull requests, build logs, stdout environment dumps, message queue payloads, logged HTTP headers/query strings, stack traces, config copies, support tickets, screenshots, compromised workstations, and published artifacts.

### 4.1. Trust Boundaries in Microservices

**External → Gateway:** validate TLS, authn, tokens, rate limits. Never log raw `Authorization` headers.

**Gateway → Service:** services must verify identity origin or protected tokens/identity context. Client-sent headers like `X-User-Id` are not identity proof unless controlled by the gateway and protected in transit.

**Service → Service:** typically uses workload identity, mTLS, or audience/scope-bounded tokens. Never assume all internal services are unconditionally trusted.

**Service → Secrets Manager / DB:** grant least privilege and audit secret reads/rotations. Never let one service freely read all credentials.

**Service → Audit Pipeline:** protect ingestion paths, publisher identity, durability, and read access. An attacker compromising a service must never gain rights to alter or delete stored audit history.

## 5. Which Events Must Be Audited?

Build a risk-driven **event catalog** rather than turning every debug log into an audit entry.

### 5.1. Authentication and Sessions

- Successful/failed logins, account lock/unlock, MFA success/failure, MFA changes or disabling.
- Token/session creation, renewal, revocation; logouts; password resets; recovery info changes.
- API key creation/rotation, new client permission grants.
- Workload identity logins, privileged service account usage, "break-glass" account usage.

Never log passwords, OTPs, reset tokens, access tokens, refresh tokens, session cookies, or recovery codes; log only event identifiers and **non-loginable IDs/fingerprints**.

### 5.2. Authorization and Privilege Changes

- Denied access to sensitive resources; successful privileged actions.
- Creation, modification, or deletion of roles, policies, group memberships, or service-account permissions.
- Admin role grants/revocations, cross-tenant permission edits, delegation settings.
- Secret/credential creation, updates, or disabling; trust policy, signing key, and security config changes.

An authz decision should capture **actor**, **action**, **target**, **decision**, and **applicable policy/rule**. Avoid logging full policy contents or resources if they hold personal data.

### 5.3. Sensitive Business Events

- Refund approvals, fund transfers, limit adjustments, beneficiary updates.
- Payment instrument changes, order ownership or critical order-state changes.
- Bulk data exports, sensitive report downloads, retention-limit edits.
- Reads or edits on resources under strict traceability rules.

When an async action runs via a queue, audit at **request receipt**, **execution**, and **final outcome** using distinct events sharing the same correlation/operation ID.

### 5.4. Infrastructure and Administrative Events

- Secret reads, versioning, disabling, or deletion.
- Deployments altering identities/roles, logging configs, or disabling auditing.
- Log-access permissions and log exports; retention edits or archive deletions.
- Anomalous access detections, network policy changes, emergency access activations.

The goal is not maximizing line volume—it is ensuring **actions altering risk or authority leave trustworthy evidence**.

## 6. Designing Structured Audit Events

Illustrative business-level event:

~~~json
{
  "schemaVersion": "1.0",
  "eventId": "8b1e8da0-62f3-4d5b-b979-bacec47235bf",
  "occurredAt": "2026-11-12T02:04:05.123Z",
  "recordedAt": "2026-11-12T02:04:05.150Z",
  "service": "order-service",
  "environment": "production",
  "tenantId": "tenant-42",
  "eventType": "order.approve",
  "actor": {
    "type": "USER",
    "id": "user-173",
    "authenticationMethod": "OIDC",
    "clientId": "web-portal"
  },
  "target": {
    "type": "ORDER",
    "id": "order-987"
  },
  "action": "APPROVE",
  "decision": "ALLOW",
  "outcome": "SUCCESS",
  "reasonCode": "ORDER_POLICY_ALLOWED",
  "traceId": "e7f04a9edfe0193b2aa86e610ad0c948",
  "requestId": "req-1042",
  "operationId": "op-930",
  "source": {
    "ip": "198.51.100.24",
    "userAgentClass": "WEB"
  }
}
~~~

Data is illustrative. The IP above is from documentation ranges; in production systems, storing IPs, user agents, or subject IDs must comply with purpose limitation, data policies, and defined retention windows.

**Meaning of key fields:**

| Field | Role |
| --- | --- |
| `schemaVersion` | Enables controlled evolution of event structure |
| `eventId` | Unique identifier for deduplication and gap detection |
| `occurredAt` / `recordedAt` | Separates when the action happened from when the log pipeline ingested it |
| `service`, `environment`, `tenantId` | Identifies scope and emitting source |
| `eventType`, `action` | Structured, cross-service consistent action identifiers |
| `actor` | Executing entity; distinguishes USER, SERVICE, SYSTEM, ADMIN |
| `target` | Affected resource, minimized to what investigation requires |
| `decision` | Authorization outcome: ALLOW / DENY / NOT_EVALUATED |
| `outcome` | Execution result: SUCCESS / FAILURE / PENDING / UNKNOWN |
| `reasonCode` | Stable reason code simplifying queries and alerts |
| `traceId`, `requestId`, `operationId` | Links synchronous, asynchronous, and business chains |
| `source` | Request origin context after authentication/normalization |

**Not every field always has a value.** A scheduled job has no human user; a request rejected before authentication has no verified actor. Use `actor.type=ANONYMOUS` with trusted source metadata rather than inventing an arbitrary user.

**Never equate `decision=ALLOW` with `outcome=SUCCESS`.** An authorized request can still fail on a DB timeout. Separating the two axes makes investigations far sharper.

### 6.1. Subject, Initiator, and Service Identity

When an Admin calls Order via Gateway and Order calls Inventory, multiple identities exist:

- **Initiator:** the admin initiating the action.
- **Authenticated caller:** workload `order-service` calling Inventory.
- **Delegated subject:** the user on whose behalf Order validly acts.

Inventory audit events should record verified relationships when genuinely needed: `actor.type=SERVICE`, `actor.id=order-service`, `onBehalfOf=user-173`. Never copy a user header blindly without verifying authenticity and delegation rights.

### 6.2. Time and Ordering

Use standardized UTC timestamps such as ISO 8601 with `Z`. Synchronize clocks across hosts and containers; record both occurrence time and ingestion time. Distributed systems **do not guarantee** events arrive in chronological order.

To reconstruct entity order, combine `operationId`, transaction/stream sequence or version numbers, timestamps, and causal context. Never rely solely on millisecond clocks across separate nodes.

## 7. Cross-Service Correlation

Consider an admin changing a role, triggering an event and cache update:

~~~text
Gateway          IAM Service              Event Bus            Audit Sink
   │ POST role      │                         │                      │
   ├────────────────►│                         │                      │
   │ req-77         │                         │                      │
   │ trace-abc      ├─ audit: role.change     │                      │
   │                ├─────────────────────────►│                      │
   │                │                         ├─────────────────────►│
   │                │                         │                      │
   │                └─ domain: role.updated ──►│                      │
   │◄─ 200/202      │                         │                      │
~~~

Each service generates its own `eventId` while propagating `traceId` or `operationId` to link events. Over message queues, propagate correlation IDs in schema-standardized headers; consumers start new spans while preserving causal links.

**Rules:**

1. Generate a request ID at ingress if missing, bounding length/characters rather than blindly trusting client-supplied IDs.
2. Never put tokens, full emails, or private info into correlation IDs.
3. Avoid deriving `actor` from message payloads lacking trusted signatures, permissions, and verified origin.
4. Every event reflects the emitting service's **local outcome**, never asserting that remote services finished.
5. On retries, each attempt may emit its own event; use idempotency keys / operation IDs to avoid mistaking retries for separate transactions.

## 8. Audit Collection and Storage Architecture

Typical architecture:

~~~text
Gateway / IdP / Order / Payment / IAM / Secrets Manager
                  │ structured events
                  ▼
          Local queue / outbox
                  │
                  ▼
     Event streaming / log collector
                  │ validation + redaction
                  ▼
        Immutable / tamper-evident store
                  │
         ┌────────┴────────┐
         ▼                 ▼
     Search index       SIEM / Alerts
         │                 │
         ▼                 ▼
   Audit investigator   Incident response
~~~

Exact vendor technologies vary. What matters are data durability, trusted provenance, access controls, and anomaly detection.

### 8.1. Emitting Events at the Exact Decision Point

The Gateway is well placed to log authn results, blocked requests, source IPs, and rate limits. Yet the **business service** knows whether an action actually mutated data and satisfied business rules. Emit audits where the decision or commit occurs.

For example, Admin Service returns `202 Accepted` for an API key revocation request—that is `REQUEST_ACCEPTED`. Once IAM confirms revocation succeeded, emit `CREDENTIAL_REVOKED`. If the job fails, emit `REVOCATION_FAILED` rather than overwriting the prior event.

### 8.2. Avoiding "Transaction Committed Without Audit"

Writing to the DB first and pushing an audit event over HTTP afterward leaves a gap:

~~~text
DB commit succeeds → process crashes → audit event never sent
~~~

For critical actions, a **transactional outbox** writes business state and the audit outbox row in the **same transaction**:

~~~sql
BEGIN;

UPDATE account_role
SET role = 'REVIEWER', version = version + 1
WHERE account_id = :account_id;

INSERT INTO audit_outbox (
    event_id, event_type, payload_json, created_at
) VALUES (
    :event_id, 'account.role_changed', :sanitized_event, CURRENT_TIMESTAMP
);

COMMIT;
~~~

A separate worker reads the outbox and forwards events to the audit pipeline with retries and `event_id` deduplication. This prevents **committed data with missing audit records**, though it does not by itself provide end-to-end exactly-once delivery. Consumers must tolerate replays and deduplicate.

For actions where auditability is mandatory, you may need to **fail closed** if durable evidence cannot be persisted. For lower-risk paths, you can allow processing to proceed when collectors temporarily drop while buffering durably. Codify this trade-off between availability and compliance as an explicit policy.

### 8.3. Distinguishing the Audit Store from the Search Index

Search indexes accelerate queries yet can be deleted, edited, or rebuilt. Maintain durable primary storage with write/delete restrictions (e.g., object storage with retention/immutability locks, append-only pipelines, or equivalent controls).

Do not treat TLS or encryption at rest as sufficient **tamper protection**: both protect data confidentiality, yet an actor with write/delete rights can still alter records if storage policies permit it.

## 9. Integrity and Chain of Evidence

Audit logs are credible only when investigators have grounds to trust their origin and completeness:

- **Authenticated emitters:** publishers use workload identities or dedicated auth; never allow clients to spoof arbitrary service names.
- **Loss prevention:** buffers, retries, dead-letter queues, event-lag metrics, rejected-event counts, and recovery procedures.
- **Storage protection:** separate append, search, export, and admin/delete permissions.
- **Tamper resistance:** persist on systems supporting append-only / immutable retention where appropriate.
- **Access trails:** also audit analysts querying, inspecting, or exporting sensitive logs.
- **Integrity checks:** use digests, signatures, HMACs, or hash chains to detect tampering within design bounds.
- **Trustworthy timestamps:** sync clocks, log ingest delays, and flag unverified origins.

Example hash chain:

~~~text
h(1) = H(event-1 || trusted-anchor)
h(2) = H(event-2 || h(1))
h(3) = H(event-3 || h(2))
~~~

Altering `event-2` without updating downstream entries breaks chain verification. However, **a hash chain alone is not enough** if an attacker holds permissions to rewrite history, hashes, and the anchor. Protect or sign anchors in a separate-privilege system/key, storing verification checkpoints outside compromised data paths.

Maintain a **chain of custody** for incident evidence: who exported, when, exact query, scope, storage location, checksum, and recipient. Preserve originals or verified exports; analyze copies.

## 10. Protecting Sensitive Data Inside Audit Logs

A classic mistake: implementing security auditing while logging raw `Authorization: Bearer ...` headers or passwords, turning the log platform into a credential treasure trove.

**Never log directly:**

- Passwords, OTPs, reset tokens, refresh tokens, access tokens, session cookies, CSRF tokens.
- Private keys, client secrets, API keys, database passwords, secret-manager responses.
- Full request/response bodies for logins, payments, token exchanges, or password resets.
- Connection URLs with embedded passwords; query strings containing credentials.
- Stack traces, debug dumps, or env dumps containing secrets or sensitive data.

**What to log instead?**

- Issuer-assigned **credential identifiers**, provided the identifier itself cannot authenticate.
- A controlled one-way derived fingerprint, such as a keyed HMAC over the token/credential for duplicate correlation—never storing the HMAC key alongside the logs.
- Resource IDs, event types, outcomes, reason codes, and normalized issuer/audience/scopes if permitted.
- Claims or metadata only after **verifying signature, audience, issuer, and expiry**. Never trust decoded unverified JWT payloads.

**Fingerprint protection note:** Plain SHA-256 hashes of low-entropy secrets such as guessable passwords can be brute-forced. Use keyed HMACs for pseudonymous correlation when needed; never assume plain hashes protect weak secrets. Never treat fingerprints as substitute credentials.

### 10.1. Allowlist-Based Redaction

Prefer **logging only explicitly allowlisted fields** under a controlled schema. Blacklist masking across arbitrary request objects easily misses new fields, nested keys, or alternate field names.

When logging HTTP metadata:

~~~text
ALLOW:    method, route template, status, latency, traceId
EVALUATE: policy-compliant source IP, categorized user-agent
FORBID:   Authorization, Cookie, Set-Cookie, X-API-Key,
          raw query string, login bodies, arbitrary headers
~~~

For `/users/12345/reset?token=...`, log route template `/users/{id}/reset`, never the raw URL. Never rely on a log collector to strip secrets printed to stdout—an intermediate buffer may already capture raw text.

### 10.2. Retention and Access Control

Define clearly:

1. Which event types are stored and for what purpose.
2. How long logs stay **active searchable** vs. **archived**.
3. Who may query, export, manage retention, or place legal holds under approved workflows.
4. Which fields must be pseudonymized, minimized, redacted, or deleted per privacy regulations.
5. How expired records are deleted on schedule under audit.

Do not pick a single retention number for every industry and jurisdiction. "Immutable" archives must remain compatible with privacy obligations and lawful deletion requests.

## 11. When Is a Credential Considered Exposed?

**Exposure** does not require proof of abuse. Whenever a live credential appears where unauthorized people can read it, treat it as a **potential compromise** even before anomalous requests appear.

Detection sources:

- Secret scanning across repositories, PRs, branches, tags, artifacts, and container images.
- CI/CD detecting env vars or credentials echoed to console output.
- Log pipelines matching Bearer/API-key patterns or sensitive fields.
- Credential providers alerting on suspected public key leaks.
- SIEM detecting unusual clients/IPs, geographic anomalies, or rate spikes.
- Bursts of 401/403 responses followed by successful calls.
- Users reporting unfamiliar account/session activity.
- Investigations of compromised workstations or workloads.

Secret-detection tools must avoid storing **raw secrets in alerts**. Emit `credentialType`, fingerprint/ID, detection source, sanitized path/line reference, sensitivity, and owner.

### 11.1. First Triage Questions

- What type of credential is it? Is it still active? What scopes and permissions does it hold?
- Does it belong to **production**, staging, test, or a personal account?
- Where did it leak—public repo, internal repo, log collector, ticket, chat, workstation, or unknown?
- Who could read or copy it? Can the earliest exposure timestamp be bounded?
- Is there evidence of unusual usage after that timestamp?
- Can it be **revoked immediately**? Which services break upon revocation?
- Which evidence must be preserved before mutating state or scrubbing public leaks?
- Are there signs the **issuer/signing key** or credential pipeline was compromised, widening impact beyond one key?

In emergencies, **never delay revoking dangerous credentials** solely to finish triage. One person can capture minimal metadata, event IDs, and evidence while another executes containment.

## 12. Classifying Severity by Privilege and Scope

| Scenario | Initial Assessment | Response Priority |
| --- | --- | --- |
| Dummy/fake secret never valid | Low, once verified | Confirm dummy status and fix leak path |
| Read-only expired sandbox key | Typically lower | Check permissions/logs, clean exposure |
| Production API key reading sensitive data | High depending on dataset | Revoke/rotate, investigate data reads |
| Production service account with write/delete rights | High | Revoke immediately, narrow scope, investigate mutations |
| Privileged refresh token / session | High | Revoke all related sessions/grants |
| IdP token signing key, cloud root/admin key | Very high / critical | Cross-system incident coordination, evaluate trust scope |

This table is a guide only. Final severity depends on **exploitability, impact, exposure duration, access scope, and behavioral evidence**. Never downgrade severity merely because "no unusual access was logged"—logs may be incomplete, delayed, or have blind spots.

## 13. Seven-Phase Runbook for Exposed Credentials

### Phase 1 — Detection and Incident Activation

Record incident ID, detection time, reporter, credential owner, environment, affected services, initial priority, and incident commander.

Open an access-controlled coordination channel. **Never paste real credentials into chat or tickets.** Reference IDs, fingerprints, and restricted evidence vaults instead.

Assign minimum roles: incident commander, IAM/secrets operator, service owner, forensics investigator, and communications lead if needed.

### Phase 2 — Scoping and Evidence Preservation

Collect safely:

- Leak source: commit hash, PR, build/job ID, log stream, object/artifact ID, or ticket reference.
- Credential ID, issuer, principal, scopes, permissions, creation/expiry dates, and linked resources.
- Audit events from last known legitimate use through present, plus a prior baseline window.
- Source IPs, workloads, user-agent classes, request IDs, operation IDs, and read/written targets.
- Events minting new credentials, altering IAM, escalating privileges, disabling logging, exporting data, or unexpected deployments.

Restrict sensitive evidence to authorized investigators. Record export hashes/checksums, timestamps, and sources. Missing fields or log gaps must be **explicitly documented as evidence limitations**.

### Phase 3 — Block Credential Usage

Prioritize the fastest effective action:

1. Disable or revoke the key/token/session at the **issuer/provider** where supported.
2. If immediate revocation is unsupported, strip permissions, lock the principal, kill sessions, or block traffic at the appropriate layer.
3. For bearer tokens lacking per-token revocation, use denylists, bump session/token epochs, rotate signing keys, or wait out TTL **only when residual risk is explicitly accepted**.
4. For keys distributed across places, hunt down every copy, alias, version, and consumer.
5. If issuer compromise is suspected, stop trusting or rotate related trust configs—do not merely swap one client credential.

**Never wait to clean up a repository before revoking.** Deleting a file, rewriting a commit, or disabling a link only slows future spread; someone may already hold a copy.

### Phase 4 — Replace and Distribute New Credentials

Mint replacement credentials via issuer/secrets manager with **least privilege**, right TTLs, and explicit owners. Distribute via secrets manager, workload identity, or secret pipelines—never commit new secrets to repositories.

Identify every real consumer:

- Deployments, replicas, background jobs, cron tasks, queue workers.
- CI/CD runners, workflows, integration tests, external vendors.
- Connection pools and apps caching secrets in memory.
- All regions, clusters, and environments sharing the credential.

Roll out along the dependency graph to minimize disruption; however, when dangerous keys are actively abused, **early invalidation** outweighs compatibility. Require explicit approval if temporarily running old and new keys in parallel.

### Phase 5 — Investigate and Eliminate Root Cause

- Trace the commit, log statement, CI/config step, upload tool, or event that exposed the secret.
- Check all copies: Git history, forks, caches, artifact registries, image layers, log sinks, backups, tickets, and messages.
- Fix code or pipelines so secrets are never emitted again.
- Clean up or restrict public artifacts per process, while **never confusing cleanup with revocation**.
- If logs captured secrets, treat affected log indices, exports, and backups as compromised assets requiring isolation, access tightening, and retention cleanup.
- Check for lateral movement: exposed keys may have minted new credentials, raised privileges, or edited policies.

Rewriting Git history can disrupt collaborators and fails to erase external clones/forks. Perform it only by deliberate operational decision after revocation, evidence preservation, and owner alignment.

### Phase 6 — Verify Recovery and Heightened Monitoring

Verify behaviorally:

- Old credential is rejected on **real call paths**; where supported, verify revoked state independently at the provider.
- New credential works within minimal required scopes only.
- All services, queue workers, background jobs, and integrations updated; error rates and latencies returned to normal.
- No job emits or logs old or new credentials.
- No sessions/tokens remain active outside defined policy.
- Suspicious actions during the exposure window are reviewed, with data/resource remediation initiated.
- Alerts watching for old key usage, auth failures, privilege edits, and data exports remain active.

**Operationally rotating a key does not prove the incident is contained.** Verify downstream privileges created and actions attackers may have run while the key remained live.

### Phase 7 — Incident Closure and Continuous Improvement

Document timeline, root cause, blast radius, impacted data/resources, containment steps, readback/revocation proof, remaining uncertainties, and follow-up owners.

Update scanners, IAM policies, log redaction, rotation automation, secret inventories, and tabletop drills. Conduct blameless postmortems focused on systemic fixes rather than blaming individuals without evidence.

**Closure criteria:** old credential unusable, leak vector closed, consumers running on new identities, blast-radius investigation meets organizational standards, monitoring stable, and required notifications/approvals completed.

## 14. Revocation/Rotation Strategies by Credential Type

### 14.1. Static API Keys

**Challenge:** often copied across multiple apps/configs, long-lived, with unclear callers.

**Actions:**

1. Identify key ID, owner, permissions, environment, and consumers.
2. Disable/revoke the old key at the API provider; verify actual API enforcement rather than a UI-only toggle.
3. Mint a least-privilege new key, store in secrets manager, and update consumers.
4. Monitor requests still sending the old key and 401/403 spikes on legitimate apps.
5. If a dual-key overlap window is permitted, document strict expiry, conditions, and risk.

Never treat "edited one line in source" as complete remediation: older deployments or artifacts may still carry the key.

### 14.2. OAuth/OIDC Access Tokens and Refresh Tokens

**Access tokens** may be server-looked-up opaque tokens or self-contained JWTs. Revocation mechanics differ:

- Opaque tokens can be blocked at the token store / introspection endpoint.
- Self-contained JWTs may remain accepted by services until `exp` if verifiers check only signatures without session state.
- Refresh tokens typically require revocation at the authorization server; inspect token families/rotation and reuse detection where supported.
- On session compromise, invalidate sessions, token families, or subject sessions matching risk scope.
- After revocation, test against **actual verifiers**, because caches, introspection, and policies vary across services.

**Never equate deleting a browser token with server-side revocation.** Never store raw access tokens for comparison; use verified token IDs/`jti` or non-loginable fingerprints.

### 14.3. JWT Signing Keys, JWKS, and Trust Stores

This incident differs fundamentally from losing one token: if a private signing key leaks, attackers can mint forged tokens across any trusted issuer/algorithm/audience combination.

Required steps:

1. Identify every app trusting that issuer and `kid`.
2. Generate a new signing key in KMS/HSM or appropriate key management.
3. Update public keys/JWKS/trust configs, accounting for caches and old-key grace periods.
4. Distrust signatures from the compromised key; if old tokens must temporarily survive, enforce forgery mitigations under explicit risk acceptance.
5. Audit all tokens issued during the suspect window and resulting behavior.
6. Test verification paths, clock skew, key IDs, algorithm pinning, and fallback behavior.

Never trust an arbitrary `kid` or JWKS URL inside an unverified token to fetch keys. Verifiers must pin issuer, algorithms, and trust policies.

### 14.4. Database Passwords

When DB credentials leak, examine both data and live connections:

- Rotate account passwords, certificates, or DB identities as supported.
- Update pools/secret references and restart or refresh connection pools cleanly.
- Audit queries, schema changes, data exports, roles, and newly created accounts.
- If the account was over-privileged, narrow permissions after validating app dependencies.
- Check lingering connections after password change: rotating passwords does not necessarily terminate already-open sessions/connections.

In high-severity leaks, kill live sessions and restrict network access or lock the account before full rollout.

### 14.5. mTLS Private Keys and Workload Identities

If a workload's private key leaks:

- Revoke the certificate where supported and push trust/CRL/OCSP/CA policy updates.
- Mint a fresh keypair/certificate via trusted issuance; roll out deployments or sidecars.
- Check old-cert acceptance windows, TTLs, open connections, and identity mappings.
- Audit whether the workload identity was impersonated to call sensitive APIs.
- If the CA or issuer itself was compromised, expand response to trust anchors.

Short certificate lifetimes bound exposure windows, yet do not replace incident response while certs stay valid.

### 14.6. Cloud IAM / Access Keys

- Disable/delete compromised access keys or sessions via provider controls.
- Inspect cloud audit logs for logins, API calls, resource creation, policy edits, new access keys, rogue service accounts, and data exports.
- Analyze effective permissions across policies, role assumptions, resource policies, and conditions.
- Hunt for temporary workloads and long-lived persistence backdoors left by attackers.
- Migrate to short-lived workload identities/roles where supported, reducing static keys.

Never inspect only the original account. Keys allowed to create new principals frequently leave **persistence** surviving key revocation.

## 15. Investigating Blast Radius Using Audit Logs

Goal: answer **was the exposed credential used without authorization, for what, during which window, and with what actual results?**

Hypothetical example using `credentialRef` as a protected ID or fingerprint, never the raw secret:

~~~sql
SELECT
    occurred_at,
    service,
    actor_id,
    action,
    target_type,
    target_id,
    outcome,
    request_id,
    source_ip
FROM security_audit_events
WHERE credential_ref = :compromised_credential_ref
  AND occurred_at BETWEEN :window_start AND :window_end
ORDER BY occurred_at, event_id;
~~~

Then pivot from request/operation IDs to downstream services and **data mutations** if any. If a credential served multiple clients, segment by identity, environment, origin, and behavior.

### 15.1. Investigation Question Checklist

- **Timeline:** when was the credential created, earliest possible exposure, last use, and effective revocation time?
- **Origin:** unusual IPs/regions/workloads/clients? Do proxies/NATs obscure true origin?
- **Authorization:** DENYs followed quickly by ALLOWs? Any IAM, role, group, or policy changes?
- **Resources:** data exports, privileged API calls, object deletions/edits, or new credentials created?
- **Impact:** did writes commit? Are queued messages or pending jobs still waiting? Are rollbacks/compensations needed?
- **Audit integrity:** log gaps, collector disconnects, logging config edits, clock skew, or duplicate events?
- **Evidence confidence:** which findings have direct evidence vs. remaining hypotheses?

### 15.2. Avoid Over-Inferring from IP or Geolocation

Public IPs may belong to VPNs, NATs, proxies, or cloud egress pools. IP geolocation is imprecise and `User-Agent` strings are trivially spoofed. An unfamiliar IP is a **signal**—correlate it with sessions, credential IDs, actions, resources, and historical baselines.

Likewise, finding zero matching requests in a search index **does not prove** zero abuse if pipelines dropped logs, retention expired, an API lacked instrumentation, or searches missed the right region/cluster.

## 16. Incident Walkthrough: Service API Key Committed to a Repository

Suppose a developer accidentally commits Notification Service's production API key to a publicly viewable repository. A scanner catches it 7 minutes later.

### 16.1. Detection

The scanner event should contain:

~~~json
{
  "eventType": "credential.exposure_detected",
  "incidentId": "INC-2026-104",
  "credentialType": "PROVIDER_API_KEY",
  "credentialRef": "key-fingerprint-7e1",
  "sourceType": "GIT_REPOSITORY",
  "sourceRef": "commit:a1b2c3d",
  "environment": "production",
  "status": "OPEN"
}
~~~

Never send the API key to SIEM, email, or tickets. If the provider assigns a key ID, track using that ID.

### 16.2. Containment and Rotation

**T0:** open incident, assign owner, confirm key is active and check notification-sending permissions.

**T0 + a few minutes (illustrative, not an SLA):** disable the key at the provider; confirm disabled status via API/provider; store new secret in secrets manager; deploy updated consumers.

**Post-containment:** query requests matching the key ID/fingerprint, unusual send spikes, sources/IPs, messages outside normal patterns, and consumed quota. Check cloud build logs, image layers, caches, pull requests, and all mirrors.

**Post-remediation:** add pre-commit/CI secret scanning rules, purge key from configs/code, block printing secrets in logs, migrate to runtime secret retrieval, and verify all deployments.

### 16.3. What Constitutes Evidence of Completion?

- Provider disabled the old key; requests using the old key fail on controlled integration paths.
- Updated consumers run cleanly without referencing the old key.
- Audits bound the exposure window and review all suspicious requests and actions.
- Root cause placing the key into source and every copy location are remediated.
- Secret scanning and behavioral monitoring are added and verified.

**Deleting the commit on main alone does not meet completion criteria**, as Git history, forks, and build artifacts may still retain copies.

## 17. Incident Walkthrough: Access Token Appears in HTTP Access Logs

Suppose the frontend sends `GET /download?access_token=...`; a reverse proxy logs the full query string and ships logs to a platform readable by many staff.

**Required response:**

1. Stop placing bearer tokens in URLs immediately; switch to secure channels per design, typically protected headers.
2. Revoke affected tokens/sessions if still active and supported by the issuer; revoke token families if needed.
3. Scope exact timeframes and logs containing tokens, plus all exports, mirrors, backups, and readers.
4. Restrict permissions, quarantine, or remediate tainted logs under evidence and retention workflows. Never copy raw token lines into new investigation tools.
5. Audit log queries, log exports, and API calls made while tokens remained valid.
6. Update logging middleware to record route templates and safe metadata; add automated tests verifying tokens never hit logs.

**A secret written into audit logs can trigger a second security incident targeting the audit logs themselves.** Allowlist policies and redaction tests must therefore exist from day one.

## 18. Incident Walkthrough: Identity Provider JWT Signing Key Compromised

This typically carries a wide blast radius:

- Attackers can mint seemingly valid tokens whenever verifiers accept signatures under the compromised key.
- Revoking individual known JWTs **is insufficient** if attackers can keep signing fresh tokens.
- Rotate trust keys and inspect every token-verifying service, JWKS caches, issuer configs, and tokens potentially minted outside issuance logs.
- Audits should compare token issuance logs against requests accepted by services, hunting for `jti` values never issued or anomalous claims—noting that absent issuance logs may not be conclusive if alternate issuance paths exist.
- Coordinate issuers, consuming apps, security operations, and operations to avoid split states where some services still trust the old key while others reject it.

**Recovery criteria:** verifiers run updated trust configs, signatures from the old key are rejected per incident policy, legitimate clients operate normally, and traces of forged-token use during the suspect window are investigated.

## 19. Implementing an Audit Publisher in Java / Spring Boot

In Java services, place auditing at **application and business-decision boundaries**, rather than only logging inside HTTP filters.

Example minimal model using allowlisted fields and a publisher delivering events to a durable audit channel:

~~~java
import java.time.Instant;
import java.util.UUID;

public record AuditEvent(
        String schemaVersion,
        UUID eventId,
        Instant occurredAt,
        String service,
        String environment,
        String eventType,
        String actorType,
        String actorId,
        String targetType,
        String targetId,
        String decision,
        String outcome,
        String reasonCode,
        String traceId,
        String operationId) {

    public static AuditEvent create(
            String service,
            String environment,
            String eventType,
            String actorType,
            String actorId,
            String targetType,
            String targetId,
            String decision,
            String outcome,
            String reasonCode,
            String traceId,
            String operationId) {

        return new AuditEvent(
                "1.0",
                UUID.randomUUID(),
                Instant.now(),
                service,
                environment,
                eventType,
                actorType,
                actorId,
                targetType,
                targetId,
                decision,
                outcome,
                reasonCode,
                traceId,
                operationId);
    }
}
~~~

Business service invokes the publisher after the decision:

~~~java
public interface AuditPublisher {
    // For critical operations, implementations must persist durably
    // in the same transaction or per chosen durability policy.
    void publish(AuditEvent event);
}

public final class RoleService {
    private final RoleRepository roles;
    private final AuthorizationPolicy policy;
    private final AuditPublisher audit;

    public RoleService(
            RoleRepository roles,
            AuthorizationPolicy policy,
            AuditPublisher audit) {
        this.roles = roles;
        this.policy = policy;
        this.audit = audit;
    }

    public void changeRole(
            String actorId,
            String userId,
            String newRole,
            String traceId,
            String operationId) {

        if (!policy.canChangeRole(actorId, userId, newRole)) {
            audit.publish(AuditEvent.create(
                    "iam-service", "production",
                    "account.role_change",
                    "USER", actorId,
                    "ACCOUNT", userId,
                    "DENY", "FAILURE",
                    "INSUFFICIENT_PERMISSION",
                    traceId, operationId));
            throw new AccessDeniedException("Forbidden");
        }

        roles.changeRole(userId, newRole);

        audit.publish(AuditEvent.create(
                "iam-service", "production",
                "account.role_change",
                "USER", actorId,
                "ACCOUNT", userId,
                "ALLOW", "SUCCESS",
                "ROLE_UPDATED",
                traceId, operationId));
    }
}
~~~

**This illustrates API boundaries**, not a complete implementation: `RoleRepository`, `AuthorizationPolicy`, `AccessDeniedException`, and transaction wiring depend on the application.

Critically: when auditing is mandatory, `roles.changeRole` and audit persistence **must share a transaction** via an outbox or equivalent. If the publisher above dispatches asynchronously after DB commit without durable persistence, a crash drops the audit record. For `DENY` events without DB writes, an independent audit path works provided failure policy when the sink is down is defined.

Never allow developers to write `audit.publish(new Event(..., requestHeaders.toString()))`: event schemas must not accept arbitrary header/body blobs.

### 19.1. Deriving Actor from Verified Sources

In Spring Security services, derive `actor` from authenticated `SecurityContext` or verified identity context, explicitly handling service principals. Never pull `actorId` directly from API payloads where clients can submit any user ID.

For role changes, distinguish the **actor performing the change** from the **target account**, logging denied attempts too. Events recording only `userId` without clarifying actor vs. target hinder investigations.

### 19.2. MDC/Trace Context Is Not an Authorization Truth Source

`MDC` or OpenTelemetry contexts conveniently carry `traceId`, `spanId`, and `requestId`; however, MDC is logging context propagation, not an authorization source.

In async executors, message consumers, or Reactor, explicit propagation is needed so events do not lose trace IDs or pick up another request's ID. Write multi-threaded/async tests ensuring concurrent requests never overwrite context.

## 20. Early Alerting and Detection from Audit Events

Practical detection rules:

| Signal | Suggested Condition | Action |
| --- | --- | --- |
| Revoked token still attempted | Request matches disabled `credentialRef` | Investigate client holding stale token or active abuse |
| Sudden privilege escalation | Service account grants admin role off-schedule | Fire high-priority alert and check approval |
| Secret accessed by unknown workload | Secrets Manager logs actor outside allowlist | Inspect workload credentials |
| Burst of auth failures then success | Suspicious pattern per principal/source | Investigate origin and session |
| Newly issued key used from odd region/app | Behavior diverges from baseline | Verify creator and scope |
| Unusual bulk data export | Request count or size exceeds baseline | Verify authorization and business purpose |
| Silent audit pipeline | Active service emits zero events | Check collector, SDK, or audit configs |
| Log retention/policy modified | Admin edits audit store settings | Alert and confirm approved change |

Establish per-workload and per-tenant baselines to reduce false positives. A workload spanning two regions simultaneously may be normal; an admin on VPN likewise. Never auto-lock broad accounts solely on an unvetted heuristic.

Track **audit coverage**: mandatory event types actively emitted, lag between `occurredAt` and `recordedAt`, schema-invalid event rates, backlog, DLQ counts, and silent services.

## 21. Access Control Design and Investigation Workflows

Audit systems contain sensitive behavioral records; balance **user privacy** with **evidence preservation**.

- Restrict read access to authorized security analysts or owners, scoped by tenant, environment, and case.
- Exporting raw events requires dedicated permissions and its own audit trail.
- Application operators should not hold default rights to delete or alter immutable archives.
- Encryption-key administrators should not easily edit/delete all audit evidence unilaterally without approval.
- Emergency access is time-bounded, justified, and reviewed afterward.
- Dashboards show minimized summaries; deep queries require case references and elevated rights.
- Incident reports use sanitized events without secrets or unnecessary personal data.

Support legitimate data-deletion/redaction requests while preserving evidentiary integrity per policy. Never claim "audit logs can never be deleted" when privacy laws and retention limits require scheduled deletion.

## 22. Testing Audit Trails and Incident Response Drills

### 22.1. Technical Test Matrix

| Test Case | Stimulus | Expected Outcome |
| --- | --- | --- |
| Authentication success | Valid login | Event captures right actor, issuer/authn method, zero tokens |
| Authentication denied | Unauthorized request | `DENY` event carries `reasonCode` and target |
| Business action success | Permitted role change | Event separates actor and target, `SUCCESS` logged post-commit |
| Business action failure | DB fails during role change | No false `SUCCESS`; records appropriate failure/unknown |
| Async workflow | Request across queue and consumer | Events linked by operation ID reflecting each stage |
| Secret in request | `Authorization`/API key header | Raw credential absent from logs, traces, audit queues |
| Outbox retry | Collector goes down then recovers | Events redelivered and deduplicated via `eventId` |
| Source identity | Client injects `X-User-Id` | Never records spoofed unverified actor |
| Tampering/retention | Attempt edit/delete via app role | Blocked or detected by integrity checks |
| Lost audit pipeline | Sink unavailable | Fail-open/fail-closed matches policy; backlog alert fires |
| Credential revoke | Revoke test key | Old key rejected; new key works in narrow scope |
| Leak detection | Plant fake test secret in fixture | Alert carries fingerprint/reference, zero raw secret |

Use **synthetic test secrets only**. Never deliberately commit production credentials into repositories, logs, or scanners for testing.

### 22.2. Tabletop Drills

Scenario: an admin refresh token is discovered in internal build logs at 14:00, having been exposed since 10:00. Operations must coordinate:

1. Who acts as incident commander? Who holds permissions to revoke sessions and kill the token family?
2. Which logs may hold copies of the token, who can read them, and were any exported?
3. If the refresh token minted access tokens, how are still-valid access tokens invalidated?
4. Which actions between 10:00 and 14:00 require review: privilege edits, data exports, new keys?
5. What evidence proves containment and confirms all services enforce updated policy?
6. If IdP/Secrets Manager suffers an outage, what contingency reduces risk while protecting critical services?

Update runbooks and real owners after every tabletop. A runbook reading only "rotate key" without naming **who holds rotation rights, where to run it, and which consumers depend on it** fails in live incidents.

## 23. Common Mistakes

**1. Auditing full request bodies and headers.** Leaks secrets and PII; log only defined, sanitized fields.

**2. Auditing solely at the Gateway.** The Gateway does not know whether domain transactions committed, async jobs succeeded, or business decisions fired.

**3. Trusting client-sent `X-User-Id`.** Corrupts identity attribution; identities must cross verified authentication and trust boundaries.

**4. Logging `"success"` before transaction commit.** Audits claim completion when the DB rolled back; separate intent, acceptance, and outcome.

**5. Shipping logs best-effort without measuring loss.** Collectors go down, queues fill, or apps crash; enforce durability and metrics.

**6. Letting operators edit/delete audits freely.** Destroys evidentiary trust; separate duties, enforce immutable retention, and verify integrity.

**7. Removing secrets from source without revoking.** Exposed copies remain active.

**8. Rotating keys without locating all consumers.** Background jobs, old deployments, images, and external integrations keep using old keys or fail.

**9. Treating access tokens and signing keys identically.** Signing-key compromise hits an entire trust domain; revoking one token fixes nothing.

**10. Failing to audit derived privileges.** The old key is revoked while an attacker already minted new keys, edited roles, or exported data.

**11. Assuming "no anomalous logs" proves safety.** Audit audit completeness, latency, and blind spots first.

**12. Pasting raw secrets into incident tickets.** Accidentally widens leaks across email, chat, screenshots, and ticket trackers.

**13. Over-relying on IP addresses for abuse decisions.** VPNs/proxies/NATs prevent IPs from establishing identity.

**14. Never rehearsing permissions and emergency actions.** Discovering issuers, providers, owners, or revoke rights mid-incident slows containment.

## 24. Scenario Exercises

### Exercise A — Selecting Fields to Log

Payment Service processes refunds receiving `Authorization: Bearer <token>`, `paymentId`, `amount`, `currency`, and `reason`. Propose audit events for two cases: authorized admin refund and denied admin refund.

**Solution guide:** include `eventId`, timestamp, service, verified actor, target `paymentId`, action `REFUND`, decision `ALLOW`/`DENY`, outcome, `reasonCode`, `operationId`, and `traceId`. Log amount/reason only if required for auditing and permitted by data policy. Never store the bearer token.

### Exercise B — Token Found in Logs

A short-lived access token appeared in access logs 20 minutes ago and is now expired. Can you close the incident immediately because it expired?

**Solution guide:** insufficient. Check whether the token was used while live, what data could have been accessed, where log copies sit and who can read them, and the root cause logging the token; inspect related refresh tokens/sessions. Expiration limits future risk without erasing past impact.

### Exercise C — Post-Rotation Actions

A cloud access key allowed to create IAM principals leaked. The team disabled the key and systems are running smoothly again. What else must be checked?

**Solution guide:** search for newly created keys/accounts/roles, policy changes, resource edits, persistence mechanisms, network changes, and data accesses during the exposure window. Audit identities minted by the old key and remaining active privileges.

### Exercise D — Missing Audit After Commit

`RoleService` updates the DB and publishes an event to the message broker. When the broker is down, the service returns HTTP 200 with no audit record.

**Solution guide:** for actions requiring durable audits, persist an outbox event in the same transaction as the role update; pair with publisher retries and consumer deduplication. Define policy when outbox writes fail, and monitor backlogs and ingestion lag.

### Exercise E — Distinguishing Origin and Subject

Inventory Service receives requests from Order Service over mTLS carrying `X-User-Id: admin-1`. Why can Inventory not simply log `actor=admin-1`?

**Solution guide:** mTLS proves Order's workload identity, not `admin-1` or valid delegation. Inventory needs verified/delegated identity context or must record the calling service alongside trusted subject claims, avoiding spoofable client headers.

## 25. Production Implementation Checklist

### Audit Design

- [ ] Event catalog covers authn, authz, credential lifecycles, admin actions, and sensitive business mutations.
- [ ] Schema captures `eventId`, timestamps, actor, action, target, decision, outcome, reason, and correlation IDs.
- [ ] Actors derive from security context / trust chains; distinguishes calling workload and delegated user.
- [ ] `SUCCESS` events reflect actual commits; async tasks track clear states.
- [ ] Critical audits persist durably with outbox/retry/dedup where needed.
- [ ] Audit store enforces access controls, retention, encryption, and integrity checks.
- [ ] Metrics detect log loss, ingest delay, pipeline outages, and audit policy edits.
- [ ] No unnecessary secrets/PII logged; allowlists, masking, and leak tests enforced.

### Credential Exposure Response

- [ ] Credential inventory exists: owner, issuer, scope, consumers, expiry, and revocation method.
- [ ] Detectors cover source, CI/CD, logs, artifacts, and behavioral anomalies.
- [ ] Alerts omit raw secrets.
- [ ] Runbooks name on-call owners, revocation rights, rotation plans, and consumer impact.
- [ ] Team distinguishes API keys, access/refresh tokens, sessions, DB passwords, mTLS certs, and signing keys.
- [ ] Procedures cover evidence preservation, exposure-window forensics, and lateral-movement checks.
- [ ] Verify old credentials fail and new credentials operate strictly within narrow scopes.
- [ ] Confirm secrets are purged from repositories, images, CI logs, audit exports, and accessible backups.
- [ ] Post-containment monitoring, communications, and postmortems are established.
- [ ] Rehearsed at least one revoke/rotate drill with cross-service log verification.

## 26. Key Takeaways

In microservices, **audit logs are the cross-service record of security actions and decisions**, not debug logs with a user ID tacked on. Effective auditing emits events at true business boundaries, carries verified identities, correlates end-to-end flows, reports accurate outcomes, and prevents log loss or tampering—while strictly avoiding turning logs into a credential leak channel.

When credentials are exposed, the right workflow is **detect → scope → block/revoke → replace/rotate → investigate actions and leak vector → verify recovery → improve**. Cutting off spread and revoking authority must happen promptly; rewriting Git history or purging log lines is only part of remediation. The ultimate goal is proving old credentials no longer open doors, derived actions are accounted for, and evidence supports every incident conclusion.