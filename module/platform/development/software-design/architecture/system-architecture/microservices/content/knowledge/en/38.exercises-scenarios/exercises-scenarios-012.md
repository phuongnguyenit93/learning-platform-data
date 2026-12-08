# Checklist for Boundaries, Data, Releases, and Operability

## 1. Objective and How to Use

A microservices system can run many independent services and still fail as a product if domain boundaries are blurry, data ownership overlaps, API/event contracts break compatibility, or release processes fail to control cross-service impact. A design with clean diagrams is still not production-ready without backups, alerts, runbooks, owners, and recovery capabilities.

This checklist helps teams evaluate an architecture design or change across four pillars:

1. **Boundaries:** do services/domains have clear ownership and responsibilities?
2. **Data:** who owns data, and how are consistency and lifecycle protected?
3. **Releases:** can changes be deployed, observed, halted, and rolled back safely?
4. **Operability:** can the system be monitored, debugged during incidents, and recovered within committed targets?

Use this checklist for new-service architecture reviews, major domain/API/event/database/deployment changes, production launch readiness, incident investigations, game-day/DR drill prep, migrations, or technical-debt audits.

This is not a form where every line must be checked for every workload. A small batch job does not need the same controls as a Payment Ledger. Mark **N/A** with justification, record owners and evidence for key decisions, and classify residual risks.

## 2. Evaluation Rules

Every item requires an explicit status and concrete evidence.

| Status | Meaning | Action |
|---|---|---|
| Pass | Evidence proves requirement is met | Link artifact/PR/report and verification date |
| Partial | Partially addressed with remaining gaps | Log gap, owner, deadline, and mitigation |
| Fail | Unmet or unacceptable risk | Block corresponding gate or obtain formal risk decision |
| N/A | Not applicable to this workload | Document justification and approver |
| Unknown | Insufficient data to conclude | Do not treat as Pass; assign owner to verify |

A ticked checkbox is not evidence. Checking "backup enabled" does not prove you can restore. Real evidence is the latest restore drill report, measured completion time, reconciled data, and remediated findings.

### 2.1. Severity Levels

- **Critical:** violations risk data loss, unauthorized access, incorrect financial/business transactions, major outages, or legal non-compliance.
- **Important:** degrades scalability, maintainability, observability, or recovery speed.
- **Contextual:** valuable depending on workload type, scale, or roadmap.

Never use Pass counts to mask a Critical Fail. A service passing 95% of items while missing authorization on a sensitive endpoint is not production-ready.

### 2.2. Scope and Assumptions

Before starting a review, record:

- Service/capability name and domain owner.
- Environment, region(s), and workload type.
- Design and operations owners.
- Data classification and criticality tier.
- Internal and external dependencies.
- Traffic, throughput, and growth assumptions.
- SLO, RPO, RTO, and retention targets.
- Change under evaluation and impact scope.

If background context is missing, mark `Unknown` and verify. Never guess load figures, data permissions, or recovery capabilities.

## 3. Overview of the Four Review Areas

~~~mermaid
flowchart TD
    A[Architecture change or new service] --> B[1. Boundaries and ownership]
    B --> C[2. Data and contracts]
    C --> D[3. Release and change safety]
    D --> E[4. Operations and recovery]
    E --> F{Critical gaps remain?}
    F -->|Yes| G[Block or approve explicit risk mitigation]
    F -->|No| H[Readiness decision and evidence]
    H --> I[Observe after launch]
~~~

All four areas interlock. Poor service boundaries blur data ownership. Blurry ownership complicates migrations and rollbacks. Hard-to-rollback releases raise the bar for observability and recovery. Review their interactions rather than ticking lines in isolation.

## 4. Checklist A — Domain Boundaries and Service Ownership

### 4.1. Domain Responsibility

- [ ] Service has a business purpose expressible in one or two sentences.
- [ ] A domain owner is accountable for business rules.
- [ ] Service boundaries and out-of-scope responsibilities are explicitly documented.
- [ ] Domain terminology has consistent definitions within the bounded context.
- [ ] Every business invariant has an authoritative enforcement point.
- [ ] No two services claim ownership over the same business state.
- [ ] Boundaries reflect rates of change and ownership, not merely database table groupings.
- [ ] Cross-domain workflows are defined via explicit contracts/workflows.
- [ ] Concrete justification exists for a separate service instead of an in-app module.
- [ ] Concrete justification exists if multiple domains share one deployment.

**Expected evidence:** context map, domain glossary, service catalog, dependency map, boundary ADRs, and invariant inventory.

### 4.2. Data Ownership

- [ ] Every business dataset has one authoritative owner.
- [ ] Other services access data via controlled APIs/events/replicas rather than mutating the owner's database directly.
- [ ] Any shared database enforces explicit boundaries, schema ownership, and write permissions.
- [ ] Read models, caches, and search indexes are explicitly treated as derived data.
- [ ] Rebuilding or restoring derived data from authoritative sources is possible.
- [ ] Explicit rules govern discrepancies between sources of truth and projections.
- [ ] Manual corrections require audit trails, owners, and provenance.
- [ ] No service depends on unpublished internal tables as an implicit contract.
- [ ] Field removals/changes are coordinated with consumers.
- [ ] Data lifecycles and retention have owners.

A database server may be shared for operational efficiency without allowing domains to edit each other's tables. Physical colocation and logical ownership are separate decisions.

### 4.3. Dependencies and Coupling

- [ ] Synchronous dependencies are documented.
- [ ] Asynchronous dependencies and event consumers are documented.
- [ ] No cyclic dependencies prevent independent deployment or startup.
- [ ] Critical paths avoid unbounded fan-out.
- [ ] Timeouts, retries, circuit breakers, and bulkheads are deliberately configured.
- [ ] Services have no hidden deployment-order coupling across repositories.
- [ ] Shared libraries do not embed business rules that erode domain ownership.
- [ ] Dependency versions and compatibility policies are defined.
- [ ] Fallback plans exist when dependencies slow down, error, or go unavailable.
- [ ] Blast radius is traceable when a dependency changes.

### 4.4. Team Ownership and Lifecycle

- [ ] Owning team and contact/on-call rotation are assigned.
- [ ] Repository, CI/CD pipelines, and deployment owners exist.
- [ ] Runbooks and dashboards are maintained by the owner.
- [ ] Lifecycle stage is tracked: active, deprecated, replacement, or retired.
- [ ] Ownership handoff plan exists when teams reorganize.
- [ ] Zero orphaned critical services exist.
- [ ] Service catalog accurately lists dependencies, tier, and data classification.
- [ ] Retirement criteria exist for legacy services, endpoints, and events.

### 4.5. Boundary Review Questions

1. If this service goes down, which capabilities degrade or halt?
2. Who has authority to decide its business states?
3. Can another service alter this data without calling the owner?
4. Can this service deploy independently? If not, where is the coupling?
5. If a team dissolves, can ownership transfer cleanly?
6. Does this service merely proxy requests without adding a meaningful boundary?
7. Does a single domain change force multiple teams to edit concurrently?
8. Do current boundaries match how the business actually evolves?

## 5. Checklist B — APIs, Events, and Contracts

### 5.1. API Contracts

- [ ] Endpoints, methods, and resources have clear semantics.
- [ ] Request/response schemas define versioning or compatibility rules.
- [ ] Error codes and retryability are explicitly specified.
- [ ] Pagination, sorting, filtering, and result limits are bounded.
- [ ] Timeout budgets fit end-to-end workflows.
- [ ] Authentication and authorization are enforced server-side.
- [ ] Tenant boundaries are enforced on all queries and mutations.
- [ ] Idempotency is defined for retryable operations.
- [ ] Rate limits/quotas have owners and defined breach behaviors.
- [ ] APIs avoid leaking unnecessary internal fields.
- [ ] PII and sensitive fields are classified.
- [ ] Contract tests or consumer compatibility checks exist.

### 5.2. Event Contracts

- [ ] Commands, domain events, and integration events are distinguished.
- [ ] Events describe past facts, not uncompleted requests.
- [ ] Events include event ID, aggregate/entity key, and schema version.
- [ ] Ordering/sequence semantics are appropriate.
- [ ] Occurred time and recorded time are included where analysis requires.
- [ ] Correlation/causation metadata supports workflow tracing.
- [ ] Payloads omit secrets and unnecessary sensitive data.
- [ ] Schema evolution follows backward/forward compatibility policies.
- [ ] Consumers handle duplicates and retries safely.
- [ ] Unknown event versions are quarantined/alerted rather than silently dropped.
- [ ] Retention, compaction, and archival policies are published.
- [ ] Event consumers have owners and freshness expectations.

### 5.3. Compatibility and Deprecation

- [ ] Producers and consumers can roll out safely in defined sequences.
- [ ] Breaking changes have versioned migration paths.
- [ ] Old consumers are tested against new payloads.
- [ ] New consumers are tested against historical payloads.
- [ ] Consumers are inventoried before removing fields/events.
- [ ] Deprecation windows are announced and usage is measured.
- [ ] Rollback plans address incompatible consumers.
- [ ] Contract changes carry release notes and owners.

### 5.4. Failure Semantics

- [ ] Documented whether requests can time out after server commit.
- [ ] Client retries never create duplicate business operations.
- [ ] Event delivery semantics, ordering, and retention are understood.
- [ ] Dead-letter/quarantine queues have triage and replay workflows.
- [ ] Poison messages cannot block entire partitions/workflows indefinitely.
- [ ] Backpressure and consumer lag have bounds and alerts.
- [ ] Policies exist for late events and out-of-order updates.
- [ ] Compensation is defined for non-atomic workflows.

## 6. Checklist C — Data and Consistency

### 6.1. Data Model and Invariants

- [ ] Entity/aggregate boundaries align with protected invariants.
- [ ] Unique constraints and foreign keys are used appropriately.
- [ ] Transaction boundaries do not exceed what the engine guarantees.
- [ ] Concurrent updates use optimistic or pessimistic locking strategies.
- [ ] Invalid state transitions are rejected on the write path.
- [ ] Financial values use decimals/minor units with explicit currency.
- [ ] Timezone, timestamp, and business date semantics are consistent.
- [ ] Soft-delete vs. hard-delete semantics are clearly defined.
- [ ] Historical corrections preserve audit trails without destructive overwrites.
- [ ] Data ownership is never violated by cross-service writes.

### 6.2. Consistency Model

- [ ] Each use case specifies strong, read-your-writes, or eventual consistency.
- [ ] Read models have freshness targets.
- [ ] Stale reads are handled appropriately in UIs/APIs.
- [ ] Critical transactions never depend on potentially lagging projections.
- [ ] Consumers enforce idempotency and deduplication.
- [ ] Version/sequence checks stop older events from overwriting newer states.
- [ ] Sagas/process managers define timeouts, retries, and compensation.
- [ ] Stuck workflows can be detected and intervened upon.
- [ ] Cross-region consistency and conflict resolution are defined.
- [ ] Critical data has scheduled reconciliation.

### 6.3. Database Migrations

- [ ] Migrations are versioned and stored in source control.
- [ ] Migrations have been tested on representative data scales.
- [ ] Locking, index builds, and query plans are evaluated.
- [ ] Expand–migrate–contract is used where backward compatibility is needed.
- [ ] Backfills support batch sizes, throttling, checkpoints, and resumption.
- [ ] Migrations include appropriate backup/recovery plans.
- [ ] Destructive changes require risk-policy approval.
- [ ] Rollback/roll-forward strategies are documented.
- [ ] Old and new application versions coexist cleanly during rollout windows.
- [ ] Data integrity is verified before and after migrations.

### 6.4. Data Lifecycle and Privacy

- [ ] Data classifications are assigned.
- [ ] Data minimization is enforced.
- [ ] Retention periods have owners and rationales.
- [ ] Deletions/corrections propagate to replicas, caches, search indexes, and archives per policy.
- [ ] Backup restores do not resurrect erased data without applying deletion ledgers.
- [ ] Encryption at rest and in transit is configured.
- [ ] Key rotation and access auditing follow defined procedures.
- [ ] Data residency and cross-border transfers are evaluated.
- [ ] Sensitive data never leaks into logs, traces, or metrics.
- [ ] Non-production data is sanitized or access-restricted.

### 6.5. Backup and Restore

- [ ] Backup cadence aligns with RPO.
- [ ] Backups are encrypted and access-restricted.
- [ ] Backups reside outside the protected failure domain.
- [ ] Restore procedures are documented.
- [ ] Restores have been tested end-to-end, not just backup job status checks.
- [ ] Integrity/checksum verification and reconciliation follow restores.
- [ ] Backup retention satisfies business/legal obligations.
- [ ] Backup failures have owners and escalation paths.
- [ ] Restore times are measured and fit RTO.
- [ ] Restore dependencies (keys, schemas, images, configs) are also protected.

## 7. Checklist D — Security and Trust Boundaries

### 7.1. Identity and Access

- [ ] Every workload has a distinct identity.
- [ ] Least privilege is enforced.
- [ ] Shared admin credentials are never used at runtime.
- [ ] Human access and machine access are separated.
- [ ] Secrets live in a secret manager, never committed to source control.
- [ ] Tokens and credentials enforce rotation and expiration.
- [ ] Service-to-service authentication is verified.
- [ ] Authorization checks both resource ownership and tenant scope.
- [ ] Privileged operations require appropriate approvals and auditing.
- [ ] Break-glass access enforces TTLs, MFA, logging, and post-incident review.

### 7.2. Network and Workload Isolation

- [ ] Ingress and egress are restricted to required paths.
- [ ] Databases and brokers are never publicly exposed without approved justification.
- [ ] Network policies/segmentation are tested.
- [ ] Sensitive workloads receive appropriate isolation.
- [ ] TLS/mTLS matches the threat model.
- [ ] Containers do not run privileged or as root without approved justification.
- [ ] Images come from trusted registries and pin digests where needed.
- [ ] Runtime security/auditing has coverage.
- [ ] Egress to external providers is allowlisted or monitored.
- [ ] Debug/admin endpoints are never exposed publicly.

### 7.3. Supply Chain and Dependencies

- [ ] Dependency versions are managed.
- [ ] Secret scanning, SCA, and image scanning run in CI.
- [ ] SBOM/provenance is generated where required.
- [ ] Build/deploy credentials are isolated from untrusted pull requests.
- [ ] Artifacts are immutable and traceable to commits/builds.
- [ ] Critical vulnerabilities have remediation/exception policies.
- [ ] Base images update on a defined lifecycle.
- [ ] CI workflow permissions follow least privilege.
- [ ] Policy changes receive separate review.
- [ ] Third-party integrations undergo threat/risk reviews.

## 8. Checklist E — Safe Releases and Change Management

### 8.1. Builds and Artifacts

- [ ] Builds are reproducible or carry sufficient provenance for traceability.
- [ ] Unit/integration/contract test coverage matches risk.
- [ ] Security/dependency/secret scans pass policy.
- [ ] Artifacts have immutable versions/digests.
- [ ] Build metadata links to commits and pipeline identities.
- [ ] Uncontrolled mutable tags are never deployed.
- [ ] Migration, config, and artifact versions link in release records.
- [ ] License/compliance checks run where needed.

### 8.2. Release Plans

- [ ] Changes have explicit owners and scopes.
- [ ] Risk classification is assigned.
- [ ] Dependencies and deployment ordering are documented.
- [ ] Rollout strategy is selected: rolling, canary, blue-green, or staged.
- [ ] Initial blast radius is bounded.
- [ ] Feature flags/kill switches have owners and safe defaults.
- [ ] Maintenance windows are scheduled when warranted.
- [ ] Rollback/fix-forward plans account for schemas and side effects.
- [ ] Runbooks and communications are updated if operational behavior shifts.
- [ ] Explicit stop/abort criteria are defined.

### 8.3. Progressive Delivery

- [ ] Canaries define explicit cohorts/traffic scopes.
- [ ] Pre/post baselines exist for comparison.
- [ ] Health checks go beyond bare process liveness.
- [ ] SLOs and business metrics are monitored.
- [ ] Error-budget burn or guardrails define thresholds.
- [ ] Rollouts halt automatically or manually when metrics breach thresholds.
- [ ] Automated rollback is enabled only when rollback is proven safe.
- [ ] Data integrity and side effects are verified.
- [ ] Traffic ramps incrementally.
- [ ] On-call engineers know how to pause/roll back.

### 8.4. Database and Contract Releases

- [ ] Old and new app versions share schema compatibility during deploys.
- [ ] Event producers and consumers pass compatibility tests.
- [ ] Migrations do not break running consumers.
- [ ] Backfills enforce rate limits and expose progress.
- [ ] Destructive contract/schema removals wait until after deprecation.
- [ ] App rollbacks do not break against newer schemas.
- [ ] Event replays do not trigger external side effects.
- [ ] Read/write cutover targets are coordinated.

### 8.5. Change Governance

- [ ] Standard changes have clear pre-approved criteria.
- [ ] High-risk changes route to designated owners/reviewers.
- [ ] Approvals bind to specific commits, artifacts, and plans.
- [ ] Exceptions record scope, rationale, expiry, and compensating controls.
- [ ] Emergency changes carry incident IDs and post-facto audits.
- [ ] Policy engines are tested and rolled out like software.
- [ ] Audit records show who changed what, when, and the outcome.
- [ ] Post-deploy verification has an assigned owner.

## 9. Checklist F — Reliability and Performance

### 9.1. SLOs and Error Budgets

- [ ] Services/capabilities define user-relevant SLIs/SLOs.
- [ ] Availability, latency, correctness, and freshness are covered.
- [ ] SLOs specify measurement windows and authoritative sources.
- [ ] Error budget policies trigger concrete actions.
- [ ] SLOs tie to business journeys, not just health endpoints.
- [ ] Service errors are distinguished from dependency errors.
- [ ] Dashboards and alerts have owners.
- [ ] SLOs are reviewed as traffic or product behavior evolves.

### 9.2. Resilience Patterns

- [ ] Timeouts are configured at every hop.
- [ ] Deadline propagation stays within end-to-end budgets.
- [ ] Retries are bounded with backoff and jitter.
- [ ] Non-idempotent operations are never retried blindly.
- [ ] Circuit breakers define thresholds and recovery probes.
- [ ] Bulkheads isolate critical resources.
- [ ] Queues/backpressure enforce capacity bounds.
- [ ] Rate limiting protects downstream systems.
- [ ] Graceful degradation paths are defined.
- [ ] Fallbacks never present stale/unverified data as authoritative.

### 9.3. Capacity and Performance

- [ ] Traffic assumptions and peak profiles are documented.
- [ ] Load tests use representative data and traffic shapes.
- [ ] CPU/memory requests and limits are tuned.
- [ ] Autoscaling metrics and stabilization windows are tested.
- [ ] DB connection pools stay within database capacity.
- [ ] Queue throughput and consumer lag have capacity budgets.
- [ ] Hot partitions/keys are evaluated.
- [ ] Cache hit ratios and eviction behaviors are measured.
- [ ] Network egress and connection limits are checked.
- [ ] Capacity remains sufficient after losing a node or zone.

### 9.4. Correctness and Business Invariants

- [ ] Retries cannot duplicate charges, reservations, or fulfillments.
- [ ] System prevents overselling or losing paid orders.
- [ ] State transitions remain valid.
- [ ] Financial amounts, currencies, and rounding are verified.
- [ ] Scheduled reconciliation checks against ledgers/providers.
- [ ] Out-of-order and late events are handled.
- [ ] Idempotency records have sufficient retention.
- [ ] Stuck workflows trigger alerts and support manual recovery.
- [ ] Business metrics are verified post-rollout.
- [ ] Post-incident data integrity checks are executed.

## 10. Checklist G — Observability and Day-to-Day Operations

### 10.1. Logs

- [ ] Logs are structured with correlation fields.
- [ ] Secrets, credentials, card data, and unnecessary PII are excluded.
- [ ] Log levels match environments.
- [ ] Error logs carry context and actionable remediation clues.
- [ ] Retention and archival policies exist.
- [ ] Log volume and cost are monitored.
- [ ] Sampling/deduplication preserves required audit evidence.
- [ ] Workflows can be traced across services.

### 10.2. Metrics

- [ ] RED metrics (Rate, Errors, Duration) cover request services.
- [ ] USE metrics (Utilization, Saturation, Errors) cover resources.
- [ ] Queue age/lag, retries, DLQs, and processing rates are tracked.
- [ ] Business outcomes and workflow completions are measured.
- [ ] Projection freshness/read-model lag is tracked where applicable.
- [ ] Dependency health and connection pools are monitored.
- [ ] Metric cardinality is bounded.
- [ ] Metric labels exclude raw user/order IDs.
- [ ] Dashboards have owners and periodic reviews.
- [ ] Alert thresholds map to SLOs or concrete actions.

### 10.3. Tracing

- [ ] Trace context propagates across synchronous calls.
- [ ] Async correlation propagates via message headers.
- [ ] Sampling strategies balance traffic cost and incident diagnostics.
- [ ] Span names and attributes follow conventions.
- [ ] Sensitive data is excluded from span attributes.
- [ ] Trace retention and access are controlled.
- [ ] Critical paths and dependency latencies are inspectable.
- [ ] Sampling biases are understood if traces inform analytics.

### 10.4. Alert Quality

- [ ] Alerts specify severity and owner.
- [ ] Alerts reflect user or business impact.
- [ ] Alerts link to runbooks/actions.
- [ ] Avoid alerts firing on metric noise without clear action.
- [ ] Deduplication/grouping prevents alert storms.
- [ ] Off-hours paging targets issues needing immediate response.
- [ ] Escalation paths trigger if owners do not respond.
- [ ] Alerts are tested/drilled.
- [ ] False positives and missed incidents are reviewed.
- [ ] Alert routing updates when ownership changes.

## 11. Checklist H — Incident Response and Recovery

### 11.1. Incident Readiness

- [ ] Service owner and incident contacts are listed.
- [ ] Severity and impact definitions are clear.
- [ ] Runbooks cover top failure modes.
- [ ] Safe kill switches exist for features, traffic, and consumers.
- [ ] Emergency access procedures are prepared.
- [ ] Stakeholder communication paths are defined.
- [ ] Logs/metrics/traces suffice to determine blast radius.
- [ ] Evidence preservation procedures exist where needed.
- [ ] Processes distinguish symptoms from root causes.
- [ ] Post-incident reviews track follow-up actions.

### 11.2. RPO and RTO

- [ ] Business owners approve RPO.
- [ ] RTO is measured in restore/DR drills.
- [ ] Backups/replication satisfy RPO.
- [ ] Restore dependencies are inventoried.
- [ ] DNS, certificates, secrets, IAM, and networking have recovery plans.
- [ ] Event histories, archives, and snapshots are covered.
- [ ] Derived data has rebuild strategies.
- [ ] Cross-region failovers define consistency/conflict plans.
- [ ] Failback procedures exist once the primary region recovers.
- [ ] Failover/failback decision authority is assigned.

### 11.3. Disaster Recovery Drills

- [ ] Scenarios and success criteria are defined upfront.
- [ ] Drills use representative environments and data volumes.
- [ ] Times to detect, diagnose, restore, validate, and cut over are measured.
- [ ] Integrity and business invariants are verified post-restore.
- [ ] Deletion/privacy records are verified not to resurrect.
- [ ] Downstream consumers and external integrations are checked.
- [ ] Manual steps and hidden dependencies are documented.
- [ ] Drills are executed by someone other than the runbook author.
- [ ] Findings receive owners and deadlines.
- [ ] Drills repeat after major changes.

### 11.4. Backups Do Not Equal Recovery

A green backup job only proves the job reported completion. It does not prove the backup is readable, decryption keys still work, schemas remain compatible, restoration finishes within RTO, or restored data is consistent.

Readiness requires actual restore and reconciliation evidence. For event-sourced systems, verify history coverage and upcasters. For traditional databases, verify PITR, transaction logs, and dependencies. For search/caches/read models, determine whether rebuilding or restoring is appropriate.

## 12. Checklist I — Cost, Capacity, and Operational Efficiency

- [ ] Resources carry owner, team, and cost-center tags.
- [ ] Direct and shared costs are separated.
- [ ] Usage drivers align with CPU, memory, storage, network, and observability.
- [ ] Idle capacity and resilience headroom have owners.
- [ ] Cost per request/journey is tracked where meaningful.
- [ ] Retries and failures are not hidden from unit economics.
- [ ] Budgets, forecasts, and anomaly alerts have owners.
- [ ] Logs/traces/metrics retention policies exist.
- [ ] Autoscaling avoids churn and chronic overprovisioning.
- [ ] Optimizations are measured before/after under identical workload profiles.
- [ ] SLOs, security, and privacy are never sacrificed just to trim bills.
- [ ] Allocated, marginal, and avoidable costs are distinguished.

## 13. Checklist J — Developer Experience and Maintainability

- [ ] Service templates/golden paths ship with safe defaults.
- [ ] Local development setup is clearly documented.
- [ ] CI tests run within reasonable durations.
- [ ] Developers understand and can resolve policy failures.
- [ ] API/event contracts are documented.
- [ ] Dependency upgrades have owners and cadences.
- [ ] Code ownership and review rules are explicit.
- [ ] Repetitive manual workflows are safely automated where possible.
- [ ] Developers do not need broad production access for routine work.
- [ ] Onboarding does not depend heavily on tribal knowledge.
- [ ] Runbooks and ADRs are easy to locate.
- [ ] Technical debt has owners and remediation plans.

Safe operational processes that are overly painful create pressure to bypass controls. Developer experience is part of control design: the safe path must be clear, fast, and informative.

## 14. Pre-Production Readiness Gates

Never sum scores across all items and auto-launch. Use four gates with explicit owners.

### Gate 1 — Boundary Readiness

- [ ] Domain/service owner assigned.
- [ ] Data ownership and dependency map clear.
- [ ] Critical invariants enforced authoritatively.
- [ ] API/event contracts have compatibility rules.
- [ ] Blast radius evaluated.

### Gate 2 — Data and Security Readiness

- [ ] Data classification, privacy, and retention approved.
- [ ] Access control and workload identities working.
- [ ] Backup/restore satisfies RPO/RTO.
- [ ] Migration/replay plans exist.
- [ ] Financial/business correctness verified where applicable.

### Gate 3 — Release Readiness

- [ ] Build, tests, scans, and artifact provenance meet policy.
- [ ] Rollout, canary, and abort criteria clear.
- [ ] Rollback/fix-forward compatible with schemas and side effects.
- [ ] Feature flags and emergency controls have owners.
- [ ] Release evidence ties to specific artifacts.

### Gate 4 — Operations Readiness

- [ ] SLOs, dashboards, alerts, and on-call routes active.
- [ ] Runbooks and incident response rehearsed.
- [ ] Capacity and dependency failure modes tested.
- [ ] DR/recovery strategy evidenced.
- [ ] Ownership handed off to operations/on-call team.

<badge color="warning">No-go condition</badge> If Critical Fails remain around unauthorized access, data loss, duplicate financial side effects, tenant isolation, destructive migrations, or inability to recover critical data, resolve them before launch or obtain an explicit risk sign-off from authorized leadership. Never override severe risks with high Pass counts.

## 15. Finding Record Template

Each finding needs enough detail to drive action:

| Field | Content |
|---|---|
| Finding ID | Unique identifier |
| Category | Boundary / Data / Release / Operations |
| Requirement | Related checklist item |
| Status | Pass / Partial / Fail / N/A / Unknown |
| Evidence | Links to PRs, tests, dashboards, runbooks, restore reports |
| Impact | Users, data, availability, security, cost |
| Severity | Critical / High / Medium / Low |
| Owner | Accountable team/person |
| Mitigation | Interim risk reduction action |
| Due date | Target resolution date |
| Decision | Block / Accept risk / Defer / N/A |
| Approver | Authorized approver for the risk tier |
| Review date | Next review date |

Example:

~~~text
Finding: DATA-014
Category: Data and Recovery
Requirement: Restore test completed
Status: Partial
Impact: Order history could exceed RTO after regional loss
Evidence: Backup job dashboard only; no full restore drill
Severity: High
Owner: Order Platform
Mitigation: Restore latest snapshot into isolated environment
Due date: Before production launch
Decision: Block readiness gate until evidence exists
~~~

This is an illustrative example. Evidence must link to real artifacts rather than merely stating "checked."

## 16. Risks Often Missed Between Teams

### 16.1. Clean Service Boundaries, Broken Data Boundaries

Service A has clear ownership, yet Service B still has write access to A's tables. When A updates its schema, B breaks outside any contract. Audit DB permissions, dependency scans, and access logs—not just architecture diagrams.

### 16.2. Clean API Contracts, Missing Workflow Idempotency

A client times out after server commit and resends the request. Without idempotency keys or business uniqueness, the system creates two orders or double-captures. Test crash windows and retries.

### 16.3. Successful Deployment, Stale Read Models

Pod `Ready` and HTTP `200` do not prove projections caught up on events. Monitor lag, business outcomes, and reconciliation.

### 16.4. Code Rolls Back, Data Cannot

A migration dropped a field or changed semantics. The older binary cannot read the newer schema. Use expand–migrate–contract and prepare roll-forward/restore paths.

### 16.5. Monitoring Exists, Nobody Gets Alerts

Alerts without owners or with misconfigured on-call routing remain blind spots. Verify notification delivery, escalation, and live on-call coverage.

### 16.6. Backups Exist, Keys or Identities Are Gone

Backups are encrypted while keys rotated/deleted; restore roles lack permissions; container images or schema versions vanished. Recovery inventories must preserve keys, IAM, artifacts, and dependencies.

### 16.7. Security Policies Trigger Outages

Faulty admission rules can block scale-outs or recovery actions. Policy engines need staging environments, audit modes, rollbacks, and audited break-glass paths.

### 16.8. Cost Optimizations Erode Resilience

Shrinking node pools saves money until a zone failure leaves insufficient capacity. Pair cost reviews with capacity/SLO reviews.

## 17. Practice Scenario — Splitting Order and Payment

A team wants to split Payment from Order because their release cadences differ.

**Boundaries**
- Which service owns payment intents, authorization, capture, and refunds?
- May Order modify payment tables directly?
- What are the domain events and integration contracts?
- Who owns the checkout process manager/saga?

**Data**
- Is the payment ledger authoritative?
- Which idempotency/business keys prevent duplicate captures?
- Is there reconciliation with the PSP?
- Where are PII and payment tokens stored?

**Releases**
- Is there a backward-compatible contract rollout?
- Can Payment and Order deploy independently?
- Does historical data migration have checkpoints and reconciliation?
- Are canaries and rollback/compensation ready?

**Operations**
- Are dashboards tracking payment outcomes and unknown states?
- Do alerts fire on unreconciled captures?
- Is on-call ownership clear?
- Have ledger RPO/RTO been tested?

Review outcomes must prove the new boundary reduces coupling rather than merely adding network hops and distributed transactions.

## 18. Practice Scenario — Changing an Event Schema

Order Service wants to add `currency` and rename a field in an event used by many consumers.

1. Who owns the schema and compatibility policy?
2. Who are all current consumers?
3. Do new fields need defaults or historical semantics?
4. Are versioning or upcasters needed?
5. In what order can producers and consumers roll out?
6. Can old event history still be decoded by new code?
7. Are tests running against both old and new payloads?
8. Are unknown versions quarantined and alerted?
9. Is there a deprecation plan for the old field?
10. Can the producer roll back without breaking consumers?

Never delete the old field immediately upon deploying the new producer; wait for consumer inventories and usage evidence.

## 19. Practice Scenario — Unverified Backups

A service runs daily backups with green job dashboards, yet nobody has tested a restore. Business targets RPO 15 minutes and RTO 60 minutes.

- Does daily backup cadence even meet a 15-minute RPO?
- Are transaction logs/PITR enabled?
- How long does a full data restore take?
- Are encryption keys and IAM available in the standby region?
- Do schema migrations run cleanly on restored backups?
- Should downstream projections be rebuilt or restored?
- How are record counts and business invariants validated?
- Who authorizes failover and failback?

Backup job status never proves RTO/RPO compliance. Run timed drills verifying data correctness.

## 20. Practice Scenario — Hazardous Rollbacks

A release changes a schema field from `amount` to `amount_minor_units`, and new app instances begin writing new semantics. Twenty minutes later, errors spike and the team wants to roll back to the older image.

- Can the old app read the new schema?
- Can newly written data convert backward without losing precision?
- Was there dual-read/dual-write or a compatibility window?
- Can rollout pause and fix forward instead?
- Is there a safe migration rollback?
- Must payment/financial invariants be reconciled?
- Who decides rollback vs. roll-forward?

Never assume redeploying the previous container image is always a valid rollback.

## 21. Practice Scenario — Post-Campaign Projection Lag

Search and Customer History projections lag 20 minutes during a major campaign while the command path stays healthy.

- What are queue lag, oldest event age, and throughput?
- Are there hot partitions or consumer rebalances?
- Which user journeys suffer from stale read models?
- Can consumer capacity scale without overloading the DB?
- Are retries/DLQs worsening the backlog?
- Is there a read-your-writes fallback for fresh orders?
- Which search/filter features can degrade safely?
- Is there a replay/recovery plan if consumers dropped events?
- When must campaigns pause or traffic be throttled?

Never scale consumers blindly; identify the bottleneck and protect live dependencies.

## 22. Practice Scenario — High Costs With Unclear Ownership

Cluster costs jump 35%. Billing tags specify only `environment`, lacking `service`/`team`. Platform says product teams own it; product teams say the cluster is shared.

- Do a service catalog and owner metadata exist?
- Is per-workload CPU/memory/storage/network telemetry captured?
- Are direct, shared, and unallocated cost pools separated?
- Are idle headroom and system overhead separated?
- Are cost drivers and confidence levels documented?
- Is cost per business journey measurable?
- Do dispute workflows and owner remediation exist?
- Are baselines/forecasts aligned with growth?

Start by restoring cost visibility and ownership. Never allocate bills via arbitrary percentages merely to zero out the invoice.

## 23. Practice Scenario — New Service Depending on Five Other Services

A new service must call Customer, Pricing, Inventory, Payment, and Notification in one request.

- Do all five calls really need to be synchronous?
- Does the critical path blow the latency budget?
- Should a Notification failure fail checkout?
- Can non-immediate steps move to event-driven workflows?
- Could timeouts/retries cause retry amplification?
- Are bulkheads and circuit breakers in place?
- Who owns the saga/workflow?
- Does correlation/tracing span all services?
- Do contract tests and compatibility plans exist?
- Are graceful degradation and compensation defined?

The goal is reducing runtime coupling, not just removing lines on a diagram.

## 24. Practice Scenario — Multi-Region Disaster Recovery

The primary region is completely lost. The standby region has 8 minutes of replication lag; business RPO is 5 minutes.

- Has current RPO breached target?
- Which authoritative source determines which transactions committed?
- Are there dual-writer/split-brain risks?
- Is conflict resolution defined for aggregate versions?
- Are secrets, keys, certificates, and IAM ready?
- Do event archives/snapshots have full coverage?
- Do DNS/failover and external providers function?
- Is reconciliation ready for payments/orders?
- Who approves failover and failback?
- Does the business accept degraded operation?

When replication lag exceeds RPO, report data-loss exposure transparently and act via incident/business processes—never claim compliance by redefining the metric.

## 25. Go / Conditional Go / No-Go Decision Matrix

| Decision | Conditions |
|---|---|
| **Go** | Zero unresolved Critical/High gaps; owners, evidence, rollout, and operations ready |
| **Conditional Go** | Narrow-scope gaps remain with concrete mitigations, owners, expiries/deadlines, and approver; no mandatory controls violated |
| **No-Go** | Critical gaps present, unsafe data/permissions/side effects, missing required rollback/recovery, or no accountable owner |

Conditional Go must specify launch conditions, traffic/tenant/region scope, risk owner, approver, compensating controls, expiry/review date, abort/rollback triggers, and full remediation plans. Never use Conditional Go to grant indefinite exceptions.

## 26. Sample Architecture Readiness Record

~~~yaml
review:
  id: "ARR-2026-0403"
  subject: "order-workflow"
  environment: "production"
  owner_team: "team-order"
  reviewer: "architecture-review"
  reviewed_at: "2026-11-12"

scope:
  domains:
    - order
    - payment
    - inventory
  regions:
    - apac
  data_classification: "confidential"
  criticality: "tier-1"

targets:
  availability_slo: "99.9%"
  rpo: "5m"
  rto: "60m"

gates:
  boundaries: "pass"
  data_security: "partial"
  release: "pass"
  operations: "pass"

findings:
  - id: "DATA-014"
    severity: "high"
    status: "open"
    owner: "team-order"
    due: "before-launch"
    mitigation: "restore drill in isolated environment"

decision:
  result: "conditional-go"
  approver: "accountable-risk-owner"
  expires_at: "2026-11-20"
~~~

Illustrative structure, not a universal schema. Real systems must define storage locations, edit permissions, audit histories, allowed values, and automated expiry checks.

## 27. Running an Effective Architecture Review

### Before the Review

- Proposers share scope, diagrams, ADRs, and concrete changes.
- Service owners provide catalogs, dependencies, and on-call details.
- Data owners provide classification, consistency, retention, and migration plans.
- SREs provide SLOs, capacity, recovery metrics, and runbooks.
- Security/Compliance join according to risk scope.
- Reviewers read ahead and prepare evidence-based questions.

### During the Review

1. Confirm business goals and scope.
2. Examine boundaries/ownership before diving into implementation details.
3. Trace data flows from commands through storage, events, projections, and consumers.
4. Walk through rollout and failure scenarios.
5. Verify RPO/RTO, observability, and incident ownership.
6. Classify findings and make gate decisions.
7. Lock owners, deadlines, approvers, and missing evidence.

### After the Review

- Persist decisions and rationales.
- Track findings in an issue tracker with assigned owners.
- Update ADRs/service catalogs if boundaries shifted.
- Verify Conditional Go items prior to expiration.
- Monitor post-launch metrics and incidents.
- Re-review when scope, data classification, or architecture changes materially.

Reviews must never degrade into debates over tech preferences. Tie every requirement back to invariants, risks, SLOs, lifecycles, or operational costs.

## 28. Anti-Patterns When Using Checklists

1. Marking `Pass` without evidence.
2. Treating `Unknown` as `Pass`.
3. Applying identical checklists/thresholds to every workload.
4. Overriding Critical Fails with aggregate scores.
5. Assigning findings to individuals instead of owning teams.
6. Logging "fix later" without deadlines.
7. Reviewing design once and skipping major subsequent changes.
8. Checking CI gates while ignoring runtime/production access.
9. Treating Pod `Ready` as proof business workflows work.
10. Treating green backup jobs as proof of restorability.
11. Configuring alerts without on-call routes/runbooks.
12. Rolling back code without checking schema/data compatibility.
13. Omitting async consumers and background jobs from blast radius.
14. Ignoring privacy deletions across archives and projections.
15. Combining cost, reliability, and security into opaque composite scores.
16. Abusing `N/A` to dodge difficult controls.
17. Granting Conditional Go without expiration dates.
18. Failing to update service catalogs after ownership transfers.
19. Failing to re-run checklists after migrations or regional expansions.
20. Proliferating overlapping checklists so teams lose track of the canonical standard.

## 29. Lightweight Checklist for Small Changes

For low-risk bug fixes or configuration changes:

- [ ] Owner and service scope are clear.
- [ ] Permissions and data access do not expand.
- [ ] API/event/schema compatibility is preserved.
- [ ] Tests and policy checks pass.
- [ ] Artifact/config versions are recorded.
- [ ] Rollout includes health and business checks.
- [ ] Pause/rollback actions are ready.
- [ ] Dashboards, alerts, and on-call remain accurate.
- [ ] Retention, backup, and security controls are unchanged.
- [ ] Release evidence is preserved.

If a change touches destructive database migrations, payment logic, IAM, public exposure, data residency, or high-blast-radius shared platforms, escalate to the full risk-based review.

## 30. Condensed Pre-Production Launch Checklist

- [ ] Business owner and service owner assigned.
- [ ] Domain boundaries and data ownership clear.
- [ ] API/event contracts verified compatible.
- [ ] Authentication, authorization, and tenant isolation tested.
- [ ] Data classification, privacy, and retention approved.
- [ ] Backup/restore and RPO/RTO evidenced.
- [ ] Builds, tests, scans, and immutable artifacts pass policy.
- [ ] Migrations and rollout plans tested.
- [ ] Canaries, stop criteria, and rollback/fix-forward clear.
- [ ] SLOs, dashboards, alerts, and on-call ready.
- [ ] Runbooks and incident response rehearsed.
- [ ] Capacity, dependency failures, and DR evaluated.
- [ ] Critical findings closed or backed by valid risk decisions.
- [ ] Authorized approver signs off on readiness.

## 31. Post-Review Improvement Metrics

| Metric | Meaning |
|---|---|
| Critical findings before launch | Severe risks caught before hitting production |
| Escaped defects | Boundary/data/release defects discovered post-launch |
| Conditional Go age | How long open conditions linger unresolved |
| Restore drill pass rate | Actual recovery readiness |
| SLO attainment | User-facing reliability post-launch |
| Change failure rate | Share of changes causing rollbacks/incidents |
| Mean time to detect | Detection speed |
| Mean time to restore | Recovery speed |
| Contract break incidents | Incidents caused by compatibility breaks |
| Unknown ownership spend | Costs lacking an accountable owner |
| Alert actionability | Share of alerts driving useful action |
| Repeated findings | Gaps recurring across services |

Never artificially drive finding counts down by relaxing review rigor. Rising initial findings often reflect improved visibility.

## 32. Core Takeaways

A production-ready microservices architecture must answer four questions:

- **Boundaries:** who owns capabilities, invariants, and data?
- **Data:** how are sources of truth, consistency, privacy, migrations, and recovery protected?
- **Releases:** how are changes verified, blast-radius-bounded, halted, and rolled back?
- **Operations:** who receives alerts, handles incidents, and recovers within RPO/RTO?

Use this checklist for evidence-driven conversations. Mark `Pass` only when pointing to specific tests, contracts, dashboards, runbooks, restore reports, or formal decisions. Turn `Unknown`/`Partial` items into owned, time-bound actions. Apply risk-based judgment instead of demanding identical rigor across unequal workloads.

**Readiness is not the number of checked boxes. Readiness is proving a service has clear boundaries and owners, protected data, safely releasable changes, and an operations team equipped to detect, mitigate, and recover when things go wrong.**