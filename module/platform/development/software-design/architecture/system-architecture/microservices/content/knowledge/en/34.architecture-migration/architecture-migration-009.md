# Criteria for Cutover, Rollback, and Decommissioning Legacy Components

**Knowledge Area:** Architecture Modernization in Software Design, System Architecture, and Microservices.

An architecture migration project does not end when the new service is running, the new release is deployed, or traffic shifts to the new system. It finishes only when the organization has sufficient evidence to **cut over cleanly, sustain stable operations, roll back or roll forward when needed, and safely decommission legacy components**. Without clear criteria, two systems can coexist for years, data can be written in two places, operations teams must maintain two sets of pipelines, or a single rollback can accidentally lose post-cutover transactions.

These decisions are tightly connected yet distinct:
- **Cutover:** transferring responsibility for serving a business flow or traffic slice to the new target.
- **Rollback:** reverting to a prior state/version when a change causes failures, within the limits where data and contracts remain compatible.
- **Roll-forward:** fixing forward on the new system to recover when reverting is unsafe or infeasible.
- **Decommission:** shutting down, deleting, or reclaiming legacy components once proven to carry zero active responsibilities.
- **Retirement:** ending the lifecycle of a capability, API, dataset, or system per support, retention, and compliance policies.

This lesson establishes decision criteria grounded in **user impact, data correctness, SLOs, compatibility, recoverability, security, ownership, and operational cost**. The concepts apply to monolith-to-microservices transitions, database replacements, message broker swaps, API version transitions, cloud migrations, runtime platform changes, and legacy system replacements.

## 1. What Does "Migration Complete" Mean?

A new system can deploy cleanly yet remain unready to replace the old system. Distinguish these states:

| State | Meaning | Required evidence |
|---|---|---|
| Built | New artifact produced | Build, scans, provenance |
| Deployed | New component running | Readiness, version, config |
| Integrated | Dependencies connected | Contract/integration tests |
| Serving test traffic | Receiving test traffic | Synthetic tests, test journeys |
| Serving canary | Receiving controlled live traffic | SLIs by version/cohort |
| Primary | Holding primary responsibility | Clear routing/source of truth |
| Stable | Passed verification window | SLOs, data checks, incident review |
| Legacy read-only | Old component accepts no new writes | Write privileges locked and audited |
| Decommissioned | Old infrastructure safely shut down | Dependency inventory, backups, audits |

**Deployed does not equal production-ready; serving traffic does not equal transferred source of truth; transferred source of truth does not mean old data can be deleted.**

Every project should define entry and exit criteria for each state upfront. If a team uses only a single "done" label, critical decisions like stopping dual-writes, locking old APIs, or dropping databases end up made by gut feel.

## 2. Separating Four Decisions Often Lumped Together

### 2.1. Cutover

Cutover shifts where traffic lands or where core business execution occurs. It can happen:
- All at once for all traffic.
- By traffic percentage or canary cohort.
- By tenant, region, transaction type, or client version.
- Capability by capability in a Strangler migration.
- Table by table or record group when source of truth is controlled.

Cutover needs **start conditions, continuation conditions, stop thresholds, an owner, and a recovery plan**.

### 2.2. Rollback

Rollback reverts applications, routing, configs, or components to a prior state. Yet it does not automatically undo:
- Transactions written to the new database.
- Events emitted to a broker.
- Emails/SMS already sent.
- Payments captured.
- Data transformed to a new schema.
- Clients that received and cached new payloads.

Therefore rollback must answer: **what side effects already occurred, and does the old system understand them?**

### 2.3. Roll-Forward

Once data or contracts have moved to a new state, reverting may cause loss. Roll-forward fixes forward on the new system via hotfixes, feature flags, adapters, or restoring capabilities within the new version.

Criteria for choosing roll-forward over rollback must exist before an incident hits. Never debate this for the first time while production is down.

### 2.4. Decommission

Turning off legacy carries its own risks. A server receiving zero HTTP traffic may still serve:
- Monthly batch jobs.
- End-of-period reconciliation.
- Old clients invisible on current dashboards.
- Regulatory or audit reporting.
- Historical event replays.
- Backup restores.
- Legacy DNS or certificates.
- Partner integrations.

**Zero traffic for a few hours is not proof of zero remaining consumers.**

## 3. Setting Success Criteria Before Starting Migration

A migration plan should capture at least:

1. **Business outcome:** which capabilities must keep working and what state counts as success.
2. **Scope:** services, endpoints, events, tenants, regions, data, and clients included.
3. **Source of truth:** which system holds final authority for each data type.
4. **Compatibility window:** which producer/consumer versions or schemas must coexist.
5. **SLIs/SLOs:** success rates, latencies, freshness, correctness, and availability.
6. **Data integrity:** invariants, reconciliation, and ways to catch missing/duplicate/corrupt records.
7. **Security:** identities, permissions, encryption, audits, retention, and compliance.
8. **Recovery:** rollback/roll-forward, RTO/RPO, backups, and authorized decision-makers.
9. **Ownership:** incident commander, service owner, data owner, platform/security contacts.
10. **Decommission conditions:** proof old consumers stopped, data archived properly, dependencies reclaimed.
11. **Cost boundaries:** dual-run expenses, legacy retention duration, and sunset dates.
12. **Approval authority:** who signs off on stage promotions by risk level.

Goals must be measurable. "The new system works well" is too vague. Better: "Transaction completion rate for the canary cohort meets the approved SLO, duplicate payment rates do not rise, p95 latency stays within budget, and reconciliation shows zero unexplained drift over the verification window."

Never apply one generic number to all projects; tailor targets to specific critical journeys and data risks.

## 4. Defining Migration Scope and Responsibility Boundaries

Before picking a cutover date, build an inventory:

| Component | Questions to answer |
|---|---|
| API/route | Which clients call it? Are there caches/CDNs/gateways? |
| Event/topic/queue | Who publishes/consumes? What are retention and replay rules? |
| Database/table | Who reads/writes? Are there triggers, views, procedures, CDC? |
| Batch/scheduler | Which jobs run hourly/daily/monthly? |
| File/object storage | Are there legacy imports/exports or old references? |
| Identity/secrets | Which service accounts, certificates, and keys remain active? |
| Network/DNS | Which routes, firewalls, NATs, and private endpoints are still needed? |
| Monitoring | Which alerts/dashboards tie to legacy? |
| Backup/DR | Do restore procedures depend on the old system? |
| External partners | Are there external consumers or slow-updating clients? |

Legacy systems often harbor dependencies outside main source repositories: cron jobs, ETL, reports, ops scripts, manual accounts, and partners. Combine multiple inventory sources: code searches, access logs, database audits, message metadata, scheduler catalogs, cloud resource tags, and owner interviews.

Every dependency needs an **owner and evidence**, not just a box on a diagram.

## 5. Classifying Changes by Reversibility

Not all cutovers share identical rollback feasibility. Classify upfront:

| Change type | Example | Reversibility |
|---|---|---|
| Stateless/config | Routes or feature flags | Usually high if old config remains valid |
| Application version | Deploying a new image | High if schemas/side effects stay compatible |
| Additive schema | Adding an optional column | Usually possible to keep schema and roll back code |
| Data transformation | Unit conversions or record normalization | Needs backups, mappings, and reverse/forward plans |
| Source-of-truth switch | Changing who decides order state | High risk; requires fencing and reconciliation |
| External side effects | Payment capture, emails, shipments | Cannot be fully reversed |
| Destructive cleanup | Dropping tables, deleting buckets/keys | Irrecoverable if backups are missing |
| Contract removal | Dropping old API/event versions | Safe only once every consumer has migrated |

A helpful principle: **execute reversible changes early; defer destructive or irreversible changes until backed by strong evidence and dedicated recovery plans.**

For example, add new columns early; drop old columns last. Deploy code able to read both schemas first; drop legacy read support only once no data/consumers require it.

## 6. Phased Migration Design

A general roadmap:

~~~mermaid
flowchart LR
    A["Inventory and baseline"] --> B["Expand compatibility"]
    B --> C["Migrate data and consumers"]
    C --> D["Shadow / canary"]
    D --> E["Controlled cutover"]
    E --> F["Observe and reconcile"]
    F --> G{"Meets stability criteria?"}
    G -->|Not yet| H["Rollback or roll-forward"]
    H --> F
    G -->|Yes| I["Legacy read-only"]
    I --> J["Decommission"]
~~~

Not every project requires every step. Yet migrating data or switching sources of truth usually spans multiple deployments.

### Phase 1 — Baseline

- Record current traffic, errors, latency, throughput, and business outcomes.
- Capture record counts, invariants, and data freshness.
- Inventory clients, consumers, jobs, integrations, and privileges.
- Measure costs, capacity, backups, and recovery times.
- Finalize success criteria and rollback thresholds.

### Phase 2 — Expand

- Add new endpoints/fields/schemas compatibly.
- Upgrade readers to understand both old and new data.
- Provision permissions and telemetry for the new system.
- Prepare routes/feature flags without shifting all traffic yet.
- Test rollbacks both before and after new data exists.

### Phase 3 — Migrate

- Backfill data in batches.
- Shift consumers/clients by cohort.
- Run shadow reads or output comparisons.
- Monitor lag, duplicates, missing records, and conflicts.
- Allow only one authoritative writer per aggregate/record.

### Phase 4 — Cutover

- Shift a slice of traffic first.
- Verify SLIs and data correctness.
- Increase traffic in planned increments.
- Keep abort switches and on-call owners ready.
- Record exact timestamps, versions, configs, and cohorts.

### Phase 5 — Stabilize

- Maintain a verification window long enough to cover business cycles.
- Run independent reconciliation.
- Verify batches, reports, refunds, retries, and replays.
- Review error budgets, incidents, and support tickets.
- Confirm the new source of truth.

### Phase 6 — Retire

- Block new writes to legacy.
- Observe read-only usage and remaining consumers.
- Archive data per retention rules.
- Revoke secrets, IAM, routes, and infrastructure.
- Verify backups/restores no longer depend on systems being deleted.
- Close the migration with evidence and owner sign-off.

## 7. Expand–Migrate–Contract for Version Coexistence

When changing APIs or schemas, never deploy a new producer assuming all consumers upgrade instantly.

~~~text
EXPAND
  Add new capability, preserve old contract
       |
       v
MIGRATE
  Upgrade consumers, shift traffic/data, verify
       |
       v
VERIFY
  Prove old path is no longer used
       |
       v
CONTRACT
  Remove old endpoint/field/schema
~~~

Example replacing `shipping_note` with `delivery_instruction`:
1. Add the new column while retaining the old column.
2. New code reads both with explicit precedence rules.
3. Shift writes per the chosen strategy and check consistency.
4. Backfill old data.
5. Migrate consumers one by one to the new column.
6. Monitor old column usage via queries/audits.
7. Drop the old column only after rollback and retention windows close.

If two fields differ semantically, never pretend they are equivalent simply because both are strings. Contracts must define business meaning and conversion rules.

## 8. Establishing Source of Truth During Transition

One of the largest risks is **both systems believing they hold final write authority**.

Specify for each data type:
- Which system creates new records?
- Which system modifies state?
- Who assigns IDs and versions?
- Which event proves commit?
- Is the other system a replica, projection, or adapter?
- Are conflicts resolved by version, timestamp, or business rules?
- When systems disagree, which source wins and who decides?

Example:
- Pre-cutover: Legacy Orders is primary writer.
- During backfill: New Orders receives copies and builds read models.
- During shadow: New Orders computes results without emitting side effects.
- Post-cutover: New Orders is primary writer for migrated cohorts; legacy is read-only.
- Rollback: legacy must not resume writing unless it has received all new changes.

**Source of truth must be defined per aggregate or data domain**, not vaguely stated as "the new database is primary."

### 8.1. Fencing to Prevent Two Concurrent Writers

Mechanisms:
- Writer leases with monotonically increasing fencing tokens.
- DB privileges restricted to one writer per phase.
- Versioned and audited routing/feature flags.
- Optimistic locking or version columns.
- Idempotency keys and deduplication.
- Transactional outbox tying events to commits.
- A control plane recording current epoch/owner.

A single boolean config can fail when old and new instances run concurrently, caches diverge, or an old worker lingers. Enforce mechanisms rejecting stale writers once ownership moves.

## 9. Shadow Traffic: Comparing Before Handing Over Serving Authority

Shadowing sends copies of requests or inputs to the new system to compare results **without letting the shadow system trigger side effects**.

~~~mermaid
flowchart LR
    C["Client request"] --> L["Legacy primary"]
    C -. "shadow copy" .-> N["New system"]
    L --> R["Response to client"]
    L --> O["Observed result"]
    N --> X["Comparison pipeline"]
    O --> X
~~~

Use shadowing to:
- Compare responses by business fields.
- Compare pricing, eligibility, and routing outputs.
- Inspect latency and resource profiles.
- Uncover missing data or semantic mismatches.
- Evaluate behavior on authorized real traffic.

Shadow requests must never:
- Capture payments twice.
- Create duplicate real orders.
- Send duplicate emails/SMS.
- Create duplicate shipments.
- Write audit events as real transactions.
- Mutate inventory.

Provide dry-run modes or mocked external side effects, separate identities, and sensitive-data filters. Shadowing is not harmless if the new service holds write access.

## 10. Canary and Progressive Delivery

Canary shifts a slice of traffic to the new system, gradually expanding as metrics pass thresholds.

Example progression:
- 0%: shadow and tests only.
- 1%: internal cohort/test tenants.
- 5%: small representative traffic.
- 25%: expanded scope.
- 50%: load and distribution validation.
- 100%: primary cutover if all criteria pass.

Percentages are illustrative. For financial transactions or side-effecting data, base cohorts and steps on threat/risk analysis. Never increment strictly on a timer if metrics fall short.

Each step needs:
- Minimum sample size.
- Version- and cohort-scoped SLOs/SLIs.
- Comparison against control/baseline.
- Observation window covering the full business flow.
- Stop thresholds and an owner empowered to halt.
- Side-effect, duplicate, and data-correctness checks.
- Capacity to serve both systems during dual-run.

Canaries can miss rare bugs, month-end jobs, or edge-case tenants. Combine with synthetic checks, reconciliation, and representative data tests.

## 11. Choosing Metrics for Cutover Decisions

Criteria should span multiple dimensions:

| Group | Example metrics | Decision condition |
|---|---|---|
| Availability | Good request ratio, SLI uptime | Meets approved SLO |
| Latency | p95/p99, timeouts, queue age | Within budget |
| Correctness | Mismatches, missing/duplicate records, invalid states | Unexplained drift within threshold |
| Freshness | Replication lag, event age, data delay | Within business deadlines |
| Capacity | CPU/RAM, DB pools, queue throughput | Headroom for peaks/failures |
| Security | Auth failures, permission audits, policies | Zero unresolved violations |
| Business | Checkout/payment completion, reconciliation | Accurate business outcomes |
| Operations | Alerts, runbooks, rollback readiness | Owners and recovery paths ready |
| Support | Tickets/complaints, manual workarounds | No abnormal negative trend |
| Cost | Dual-run, resource utilization | Within approved budget |

There is no universal numeric threshold across all systems. Zero mismatches may be mandatory for financial balances; brief lag may be contracted for search eventual consistency. Every metric requires a **definition, data source, window, minimum sample, and accountable owner**.

## 12. Defining Data Correctness Before Comparing

Identical responses do not prove both systems hold identical data. Define invariants:

- Each order has one stable ID.
- Total amount = line items + taxes/fees - discounts per rules.
- Payment captures never exceed authorized amounts.
- One business message never produces duplicate side effects.
- Every status transition follows the valid state machine.
- Foreign-key or aggregate relationships hold.
- Committed records are never lost across restarts/replays.
- Sensitive data enforces right access controls and retention.

Checks:
- Counts by status, date, tenant, and region.
- Aggregate totals controlling units/rounding.
- Hashes/checksums by partition or record key.
- Anti-joins finding missing records.
- Duplicate keys and idempotency conflicts.
- Version/sequence gaps.
- Reconciliation against independent authoritative sources.

For monetary data, never compare floating-point totals; enforce decimal, currency, rounding, and capture-time rules. Small discrepancies can indicate serious bugs.

## 13. Data Migration: Pre-, Mid-, and Post-Cutover Checks

A data migration plan needs:

1. **Schema mapping:** source/target fields, types, nullability, defaults, and semantics.
2. **Inventory:** record counts, storage sizes, partitions, retention, and history.
3. **Transformations:** normalization, timezone, currency, encoding, and ID rules.
4. **Backfill:** batch sizes, rate limits, checkpoints, and resume support.
5. **Incremental sync:** CDC, outbox, events, or controlled dual-writes.
6. **Validation:** counts, checksums, invariants, and sampled deep checks.
7. **Cutover:** writer ownership, freeze windows if needed, and lag thresholds.
8. **Reconciliation:** comparing data generated during transition.
9. **Recovery:** backups, replays, reverse mappings, or roll-forward.
10. **Retention:** retaining the old source as long as audits/rollbacks require.

Never run a full-table `UPDATE` without testing on a representative snapshot, measuring locks/replication lag, and defining resume points. Backfills need checkpoints so interrupted jobs never duplicate side effects.

### 13.1. Backfills and Incremental Changes

If a snapshot runs at T0 while users keep changing data, copying the snapshot alone is insufficient. Options:
- Take a snapshot then apply change logs/CDC from T0.
- Use outbox events with reliable offsets/sequences.
- Briefly pause writes during an approved window.
- Migrate partition by partition/tenant by tenant with writer fencing.

Know **exact start and end points of the change stream**. Otherwise changes between snapshot time and cutover get dropped.

## 14. Dual-Write: Use Only with a Consistency Strategy

Dual-writing writes the same mutation to two systems. While helpful for migration, it brings failure modes:
- Writing A succeeds, B fails.
- B succeeds, A times out despite actually committing.
- Retries duplicate records.
- Both systems receive events out of order.
- One system applies a different transformation.
- Code rolls back after new data was already written.
- One side goes stale silently without alerts.

If dual-write is required, provide:
- One authoritative deciding source and reconciliation rules.
- Idempotency keys/versions.
- Outbox or appropriate transactions.
- Bounded retries and DLQs.
- Divergence/lag monitoring.
- Replay and repair procedures.
- Explicit exit criteria to stop dual-write.
- Mechanisms preventing dual concurrent writers.

**Dual-write is not an automatic distributed transaction.** Across two separate databases, local transactions cannot ensure atomic commits on both. Prefer one writer syncing replicas asynchronously, or business-appropriate sagas/workflows.

## 15. Database Cutover: Concrete Criteria

Pre-writer-switch checklist:

- Backfill finished and validation passed.
- CDC/outbox lag below approved threshold.
- New consumers handle required history.
- Old and new schemas remain compatible across the rollback window.
- Connection pools, capacity, and indexes ready.
- Backups/restores tested on equivalent data.
- Read/write permissions verified.
- Fencing blocks legacy writers.
- Idempotency and retries prevent duplicates.
- Reconciliation jobs have owners.
- Runbooks and incident contacts available.
- Cutover owner and decision timestamp recorded.

Post-cutover:
- Monitor write success, transaction latency, locks, and replication lag.
- Compare counts, totals, and state transitions.
- Verify scheduled jobs.
- Never delete the old database simply because the new app wrote cleanly for a few hours.

## 16. Migrating Message Brokers or Event Schemas

When swapping brokers or schema registries, assess:
- Which producers publish?
- Which consumer groups read?
- Can offsets/checkpoints map across?
- How much retention remains on old topics?
- Are unprocessed messages or DLQs sitting in old queues?
- Are ordering and partition keys preserved?
- Are consumers idempotent?
- Is replay from the old source needed?
- Can historical schema versions still deserialize?
- Are new ACLs, TLS, certificates, and network routes ready?

A new broker can receive new traffic while **old messages sit on the old broker**. Before decommissioning, drain or migrate messages, clear DLQs, confirm consumer lag = 0 per definition, and preserve retention evidence.

Do not just check that consumer processes look healthy. Verify final business events were processed without offset gaps or poison messages.

## 17. API Cutover and Legacy Clients

An API may be called by:
- Web/mobile clients.
- Partner integrations.
- Batch jobs.
- Internal services.
- Ops scripts.
- CDNs/caches.
- Rarely active legacy clients.

When shifting endpoints:
1. Inventory access logs by client/version/credential.
2. Publish API contracts and deprecation policies.
3. Deploy consumers supporting both old and new endpoints when needed.
4. Use observable gateway routing or adapters.
5. Canary by tenant/client cohort.
6. Monitor old endpoint usage and auth/timeout errors.
7. Send notices via agreed support channels.
8. Progressively block old clients after published deadlines and criteria.
9. Provide upgrade assistance or clear upgrade-required errors.

One day with zero requests is insufficient; clients may run monthly, quarterly, or only when specific customers trigger seasonal workflows.

## 18. Defining Rollback Triggers Before Cutover

Rollback triggers must be observable and impact-tied, such as:
- Critical journey success rate drops below threshold across the verification window.
- p99 latency persistently exceeds budgets and causes timeouts.
- Data mismatches or duplicates breach zero-tolerance policies.
- Replication lag exceeds RPO.
- Authorization/security policies fail.
- Queue age/backlog misses deadlines.
- An unrecoverable failure mode exceeds RTO.
- Error budget burn hits defined paging thresholds.
- Insufficient capacity to continue rollout safely.

Avoid vague criteria like "if things look off." Equally, do not trigger rollbacks solely on high CPU if user journeys meet SLOs and no defined risk trips.

Each trigger needs:
- Source metric/query.
- Observation window.
- Minimum sample size.
- Decision owner.
- Action to halt rollout.
- Rollback vs. roll-forward conditions.
- Evidence logged in the timeline.

## 19. Rollback Is Not Always the Safe Choice

Before rolling back, verify:

| Question | If the answer is no |
|---|---|
| Can the old version read new data? | Do not blindly roll back writers/readers |
| Can old consumers process new messages? | Keep new adapters/readers or replay with translation |
| Can external side effects be undone? | Reconcile/compensate; never repeat actions |
| Are DB schemas still compatible? | May need roll-forward or recovery migrations |
| Does flipping a feature flag revert state? | Turning off flags is insufficient if data mutated |
| Are old secrets/configs still valid and safe? | Reissue or choose alternatives |
| Does route/DNS rollback carry propagation delays? | Account for TTLs and connection caches |
| Does backup restore meet RTO/RPO? | Never treat restore as an instant button |

A process rollback that corrupts data or drops new transactions is not a successful recovery.

### 19.1. Deciding Rollback vs. Roll-Forward

~~~mermaid
flowchart TD
    A["Regression detected post-cutover"] --> B{"User/data impact?"}
    B -->|No| C["Pause rollout, investigate"]
    B -->|Yes| D{"Old version compatible with current data and side effects?"}
    D -->|Yes| E["Controlled rollback"]
    D -->|No| F{"Safe mitigation on new version?"}
    F -->|Yes| G["Roll-forward / disable capability"]
    F -->|No| H["Incident command: isolate and execute DR recovery"]
    E --> I["Reconcile and verify SLOs"]
    G --> I
    H --> I
~~~

This is a general decision model; real incidents factor in severity, RTO, approval authorities, and regulatory obligations.

## 20. Roll-Forward: Pre-Stage Fixes for the New Target

When rollback is unsafe, prepare:
- Feature flags disabling new logic while keeping new schema readers active.
- Adapters translating payloads back to old semantics.
- Fast, verified build/deploy paths for hotfixes.
- Traffic shifting toward healthy zones/instances.
- Rate limits/backpressure protecting the data tier.
- Compensation workflows for side effects.
- Reconciliation to pinpoint bad records.
- Runbooks and incident commanders empowered to decide.

Roll-forward does not mean "keep deploying and hope." It requires bounding blast radius, controlling data, and verifying SLOs as a true recovery strategy.

## 21. RTO, RPO, and the Rollback Window

**RTO (Recovery Time Objective)** is the target duration to restore a service/process after an incident. **RPO (Recovery Point Objective)** is the maximum acceptable data loss, typically measured as a time window.

Example:
- RTO = 60 minutes.
- RPO = 5 minutes.
- Switching routes takes 30 minutes.
- Latest backup is 20 minutes before the incident.

Even if routing rolls back in 2 minutes, losing 20 minutes of data violates the RPO. **Restoring availability and restoring data are two distinct conditions.**

Rollback windows must account for:
- When old schemas stop reading new data.
- When new messages begin publishing.
- When irreversible external side effects fire.
- Event/backup retention.
- Time needed to sync data back to legacy.
- Ability to rebuild from the source of truth.

Once the rollback window closes, runbooks must explicitly switch to **roll-forward/DR**. Never leave on-call staff believing they can revert at any time.

## 22. Cutover by Percentage, Tenant, or Region

Safer than all-at-once:
- Internal tenants first.
- Lower-risk or representative regions.
- Deterministic cohorts via stable hashing.
- Low-side-effect request types first.
- Read paths before write paths.
- Capability by capability under Strangler pattern.

When splitting cohorts, keep routing sticky so one customer never bounces between incompatible data sources. If orders for one tenant split across two systems, prevent ID and source-of-truth collisions.

Each cohort needs:
- Selection criteria.
- Traffic share.
- SLOs and data metrics.
- Expansion conditions.
- Stop conditions.
- Owner.
- Expiration date.
- Rules for moving the cohort back if rolling back.

## 23. Verification Windows Must Cover Business Cycles

24 hours online does not prove monthly flows work. Examples:
- End-of-day settlement.
- Beginning-of-month invoicing.
- Periodic payroll runs.
- Reconciliation after partner file arrivals.
- Quarterly backup restore drills.
- Legacy mobile clients opening the app every few weeks.

Stabilization windows must span **critical cycles within migration scope**, or execute representative drills/tests for infrequent cycles.

Use:
- Minimum elapsed time.
- Minimum business transaction counts.
- At least one representative batch run.
- Reconciliation across all cohorts/partitions.
- Zero legacy consumers observed in telemetry across the support window.
- Zero unexplained errors on critical journeys.

Never enforce a rigid "7 days" for every migration. A real-time API might gather sufficient samples in hours; a settlement system obtains full evidence only after month-end close.

## 24. Legacy Version Support Windows and Deprecation

Before retiring old APIs, events, or schemas:
- Announce deprecated versions and planned sunset dates.
- Identify consumer owners.
- Measure usage by version, credential, tenant, and route.
- Send notices/warnings through appropriate channels.
- Provide migration guides and examples.
- Support external clients per contracts.
- Define exception extension rules.
- Handle historical data and replays.
- Set support end dates only once prerequisites pass.

**Never delete an API simply because request volume is low** if a partner or seasonal critical process relies on it. Interpret usage telemetry in light of business cycles and support agreements.

## 25. Decommission Checklist: Proving Zero Remaining Dependencies

Before shutting down legacy, verify:

**Traffic and clients**
- Zero legitimate production routes/traffic remain.
- Old clients upgraded or notified.
- CDNs, DNS, webhooks, and partner endpoints switched.
- Batches/scripts/schedulers no longer call legacy.

**Data**
- New source of truth confirmed.
- Backfills, CDC, and reconciliation complete.
- DLQs, replays, historical events, and audits handled.
- Backups/retention satisfy policy.
- Restores have zero dependency on servers being deleted.
- Data owner approves deletion or archival.

**Security and identity**
- Zero credentials/service accounts still in use.
- Certificates, keys, and secrets rotated/revoked properly.
- Firewalls, security groups, IAM, and network routes reclaimed.
- Audit evidence preserved.
- No scheduled-job accounts missed.

**Operations**
- Alerts, dashboards, runbooks, and on-call ownership transferred.
- Monitoring no longer fires false alerts on old components.
- Resource inventories and cost tags updated.
- Incident recovery has zero dependency on legacy.
- Platform/DB/security owners signed off on their scope.

**Governance**
- Retention/legal holds reviewed.
- Support contracts and notice obligations fulfilled.
- Decommission decision records owner, date, and evidence.
- Contingency plan ready if hidden dependencies appear post-shutdown.

## 26. Decommission Layer by Layer, Never Delete All at Once

A generally safe sequence:

1. Shift traffic and lock new features on legacy.
2. Put legacy into read-only or maintenance mode.
3. Monitor access logs and audits across a representative window.
4. Migrate remaining batches, reports, replays, and consumers.
5. Export/archive data per retention and access rules.
6. Revoke writer credentials.
7. Remove old routes, schedulers, and integrations.
8. Stop processes/instances.
9. Retain snapshots/backups per policy.
10. Delete resources past retention and free of legal holds.
11. Revoke DNS, certificates, secrets, and pipelines.
12. Update catalogs, CMDBs, runbooks, and cost allocations.

Long-term snapshots or archives can remain without keeping an entire compute stack running 24/7. However, archives need owners, read/restore procedures, encryption, and budgeted storage costs.

## 27. Read-Only Does Not Equal Decommissioned

Setting legacy read-only is a valuable control step:
- Deny new writes at both application and database privilege layers.
- Audit rejected write attempts.
- Retain read access for reports or reconciliation within allowed timelines.
- Monitor lingering read clients.
- Inspect jobs failing because they still attempt writes.
- Confirm no triggers/procedures silently mutate data.

Do not merely hide UI buttons or disable gateway endpoints while service accounts retain DB write privileges. Enforce locks at the true execution layer.

If consumers read legacy during an archival period, set SLOs, owners, and end dates; never leave an unmanaged component running indefinitely.

## 28. Handling Historical Data and Legal Retention

Shutting down an application does not authorize deleting all data. You may need to retain:
- Financial transactions and audits.
- Contract records.
- Consent histories.
- Dispute-resolution data.
- Events for replays or investigations.
- Backups within committed retention.

Distinguish:
- **Hot operational data:** actively used by the new system.
- **Archive:** infrequently accessed yet required to be kept.
- **Backup:** point-in-time recovery copies within retention.
- **Legal hold:** data locked from deletion by legal obligations.
- **Data deletion:** erasure under privacy/retention policies.

Archives require:
- A data owner.
- Schemas and formats readable in the future.
- Encryption/key lifecycles.
- Access audits.
- Retention and deletion dates.
- Tested restore procedures.
- Integrity verification capability.

Never leave a production server running forever out of fear of losing historical data when safe archival exists; equally, never delete archives while retention obligations remain.

## 29. DNS, Caches, and Routing Can Prolong Cutover

When changing DNS or endpoints:
- Resolvers honor differing TTLs.
- CDNs/proxies may cache routes or responses.
- Connection pools hold open old connections.
- Mobile clients may hardcode endpoints in older builds.
- Some consumers cache DNS longer than TTL.
- Webhooks/partners take time to update.

Therefore, cutovers must measure **actual traffic hitting old vs. new systems**, not merely verify DNS record updates.

Mitigations:
- Use gateway routing for centralized control whenever possible.
- Lower TTLs prior to cutover windows if policies allow.
- Monitor connection draining and active requests.
- Keep old endpoints as adapters/redirects during support windows.
- Never slam firewalls shut the instant DNS updates.
- Track client versions and traffic origins.

Never leave both systems open for writes just because DNS caching lags. Design routing transitions and source-of-truth ownership together.

## 30. Feature Flags and Kill Switches in Cutover

Feature flags decouple code deployment from behavior activation. They help:
- Enable capabilities by cohort.
- Halt buggy features while keeping services running.
- Shift traffic by segment.
- Run shadow/read comparisons.
- Expand progressively once SLOs pass.

Requirements:
- Owner, purpose, and expiration date.
- Safe default values if the flag service is unreachable.
- Synchronization rules and change audits.
- Metrics broken down by flag/cohort state.
- Verification of side effects already triggered.
- Confirmation that disabling the flag genuinely stops the new behavior.

A flag does not erase emitted events, reverse captured payments, or revert new data to an old schema. If data changed, adapters/reconciliation or roll-forward are required.

## 31. Observability and Decision Timelines

For every stage transition, record:
- Change ID/incident ID.
- Version/artifact digest.
- Config/feature flag revision.
- Traffic cohort and percentage.
- Start/end timestamps.
- SLIs and sample sizes.
- Data validation results.
- Decision-maker/owner.
- Rationale to continue/hold/roll back.
- Post-change outcomes.

Migration dashboards should show:
- Legacy vs. new request volumes.
- Success/error/latency by version.
- Business completion and duplicate rates.
- Data lag, mismatches, missing/extra records.
- Queue age/DLQs.
- CPU/RAM/DB connections.
- Alerts/incidents.
- Traffic routing state.
- Current writer/source of truth.
- Open decommission dependencies.

Keep traceable evidence. A green screenshot alone cannot prove a financial cutover was safe; retain exact queries, samples, audits, and timestamps.

## 32. Security Checks During Transition

Dual-run phases expand attack surfaces as two systems, extra credentials, and multiple routes coexist. Enforce:
- Dedicated identities for migration jobs.
- Least privilege for reads/writes and backfills.
- Encryption in transit/at rest.
- Planned secret/certificate rotation.
- Never copy PII into unauthorized environments.
- Mask/tokenize test data.
- Audit writer switches and break-glass privileges.
- Verify webhook/API auth on the new target.
- Delete old credentials once zero consumers are verified.
- Protect logs, traces, dumps, and archives.

Never share one admin credential across legacy and new for convenience. Temporary privileges need expirations and audits. An older, less-maintained system still holding sensitive data becomes a growing risk if left unpatched.

## 33. Testing Rollbacks Before You Need Them

An untested runbook does not prove recoverability. Before major cutovers, rehearse:
- Deploying the new version and rolling back code.
- Rolling back after schemas have expanded.
- Handling new messages still sitting in brokers.
- Reconciling data after write authority shifted.
- Failing over DBs and verifying RPO.
- Routing traffic back to legacy across DNS/caches/connection pools.
- Rolling forward when rollback is incompatible.
- Restoring from backups or archives.
- Revoking secrets without breaking recovery paths.

Record actual timings, failure conditions, and executors. If rollback requires one specific DBA, an expired credential, or an ownerless script, treat it as a blocker prior to high-blast-radius migrations.

## 34. Sample Cutover Runbook

~~~markdown
# Runbook: Cutover Checkout to Orders v2

## Owners and Scope
- Incident commander:
- Service owner:
- Data owner:
- Security/platform contact:
- Cohort/region:
- Change ID:

## Pre-flight
1. Confirm baseline SLOs and traffic.
2. Check compatibility matrix.
3. Verify backfill and replication lag.
4. Check backup/restore evidence.
5. Verify writer fencing and idempotency.
6. Confirm alerts, dashboards, on-call coverage, and operator access.

## Execution
1. Enable shadow mode and compare results.
2. Shift small cohort.
3. Monitor SLIs, data mismatches, and duplicates.
4. Increase traffic per approved thresholds.
5. Record revisions, timestamps, and decisions.

## Stop Conditions
- SLOs breach thresholds.
- Data correctness mismatches breach policy.
- Replication lag exceeds RPO.
- Security/authorization violations.
- Insufficient capacity or unverified source of truth.

## Recovery
- Halt rollout.
- Choose rollback vs. roll-forward per compatibility.
- Never re-enable old writers without syncing data.
- Reconcile side effects and transactions.
- Verify SLOs/data correctness.

## Completion
- Sufficient verification window passed.
- Owners confirm primary status.
- Legacy switched to read-only per plan.
~~~

Real runbooks must fill in concrete commands, dashboard links, thresholds, and org owners. Never leave critical fields blank before execution.

## 35. Example SQL to Check Missing and Duplicate Records

Suppose both systems hold an orders table keyed by `order_id`. Anti-joins detect records existing on only one side:

~~~sql
-- Records present in legacy yet missing in new system
SELECT l.order_id
FROM legacy_orders l
LEFT JOIN new_orders n ON n.order_id = l.order_id
WHERE n.order_id IS NULL;

-- Records present in new system yet missing in legacy
SELECT n.order_id
FROM new_orders n
LEFT JOIN legacy_orders l ON l.order_id = n.order_id
WHERE l.order_id IS NULL;

-- Check duplicate keys at target
SELECT order_id, COUNT(*) AS copies
FROM new_orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

These queries are illustrative. On large datasets, apply partitions/time windows, indexes, and snapshot/transaction consistency so concurrent writes do not skew results. Never run heavy queries on production without estimating load.

Beyond counts, compare **business invariants** such as amounts, currencies, statuses, versions, `createdAt`, and tenants. Records sharing an `order_id` with differing amounts or statuses remain mismatches.

## 36. Java: Modeling Cutover Decisions

A migration coordinator can model explicit states instead of scattered booleans:

~~~java
enum MigrationPhase {
    PREPARED,
    SHADOW,
    CANARY,
    PRIMARY,
    STABILIZING,
    LEGACY_READ_ONLY,
    DECOMMISSIONED
}

enum RecoveryChoice {
    STOP,
    ROLLBACK,
    ROLL_FORWARD,
    DISASTER_RECOVERY
}

record CutoverEvidence(
    boolean contractCompatible,
    boolean dataValidated,
    boolean sourceOfTruthKnown,
    boolean rollbackTested,
    boolean securityApproved,
    boolean sloHealthy,
    boolean sufficientSample
) {
    boolean canStartCanary() {
        return contractCompatible
            && dataValidated
            && sourceOfTruthKnown
            && rollbackTested
            && securityApproved;
    }

    boolean canPromoteToPrimary() {
        return canStartCanary()
            && sloHealthy
            && sufficientSample;
    }
}
~~~

This is illustrative logic, not a substitute for approval workflows or policy engines. Real systems must source evidence from verified pipelines/metrics/audits rather than accepting arbitrary user-supplied booleans.

### 36.1. Unit Tests

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CutoverEvidenceTest {
    @Test
    void canaryRequiresCompatibilityAndRecoveryReadiness() {
        var evidence = new CutoverEvidence(
            true, true, true, false, true, true, true
        );
        assertFalse(evidence.canStartCanary());
    }

    @Test
    void primaryRequiresHealthySloAndEnoughSamples() {
        var evidence = new CutoverEvidence(
            true, true, true, true, true, false, true
        );
        assertTrue(evidence.canStartCanary());
        assertFalse(evidence.canPromoteToPrimary());
    }

    @Test
    void promotionRequiresEveryGate() {
        var evidence = new CutoverEvidence(
            true, true, true, true, true, true, true
        );
        assertTrue(evidence.canPromoteToPrimary());
    }
}
~~~

Unit tests verify gate logic; they do not verify migrated data, live SLOs, or security permissions. Those require integration and operational verification.

## 37. Migrating a Monolith to Microservices via the Strangler Pattern

In a Strangler migration, the new system replaces capabilities one by one:
- Gateways/proxies route selected paths to new services.
- The monolith continues serving unmigrated parts.
- Data ownership splits domain by domain.
- Consumer/API contracts stay compatible during coexistence.
- Legacy modules are deleted only after traffic, data, and dependencies shift.

Example sequence:
1. Extract Catalog read APIs first due to fewer side effects.
2. Shadow-compare outputs and canary by route.
3. Shift read traffic.
4. Shift writes once source of truth and migrations are ready.
5. Extract Order lifecycle.
6. Shift Payment after completing security, idempotency, and reconciliation.
7. Decommission old modules capability by capability.

Never split the entire database or every route simultaneously. Small shifts with narrow blast radii build learning and rollback confidence.

## 38. Platform or Cloud Provider Migrations

Beyond code/data, address:
- IAM identities and policies.
- Network topologies, IP allowlists, private links.
- KMS/encryption keys and secrets.
- DNS, certificates, and load balancing.
- Storage consistency and object versioning.
- Backup formats and restore compatibility.
- Monitoring, audits, and incident integrations.
- Quotas, regional availability, and provider limits.

Cutover criteria must check **more than successful requests**, including:
- Data durability and checksums.
- Access controls and encryption.
- Backups/restores on the new platform.
- Regional latencies.
- Egress/cross-region costs.
- DR/failover.
- Data portability if another move becomes necessary.

Never delete old accounts/clusters before backups, audits, and retention obligations move. Some cloud resources carry irreversible deletion or retention windows.

## 39. Database Engine Migrations

When migrating PostgreSQL to another engine or managed variant, examine:
- SQL dialects and behaviors.
- Isolation levels, locking, and transactions.
- Sequences/identities and defaults.
- Timezones, collations, Unicode, and decimals.
- Indexes, query plans, and execution semantics.
- Stored procedures/triggers/functions.
- CDC/replication behaviors.
- Backup/restore formats.
- Connection pooling and failover.
- Engine-specific extensions or features.

A passing test suite does not guarantee all production queries behave identically. Run query inventories, representative workloads, shadow reads, data checks, and performance tests.

Database engine rollbacks can be extremely hard if new data wrote with incompatible semantics. Keep a **migration window** and define when to roll forward instead of reverting engines.

## 40. Event Broker Migrations

When migrating Kafka clusters or queue providers:
- Inventory producers/consumer groups.
- Map topics/queues, partitions, and retention.
- Define offset/checkpoint mappings.
- Check ordering, keys, retries, and DLQs.
- Sync messages emitted during transition.
- Compare consumer lag and business completion.
- Test replays safely.
- Keep the old broker readable until required retention expires.
- Revoke ACLs/secrets once the final consumer leaves.

Temporary bridges/replication help, yet bridges also need idempotency, monitoring, and loop prevention. Never run bidirectional bridges without loop prevention and message identity designs.

## 41. Decommissioning a Legacy Component: Measuring Both Cost and Benefit

Keeping legacy incurs:
- VMs/DBs/licenses and networking.
- Security patches/updates.
- Backups/retention.
- On-call, alerts, and incidents.
- Specialized skills/tribal knowledge.
- Risks from end-of-life runtimes.
- Confusion over source of truth and ownership.

Shutting down too early risks:
- Losing historical data.
- Breaking periodic reports/batches.
- Losing post-migration recovery options.
- Losing audit evidence.
- Failing to handle legacy clients or disputes.

A decommission decision must weigh:
- Cost of running legacy during the wait period.
- Cost of archival and restores.
- Risk of leaving the old system running.
- Risk of deleting it and recovery feasibility.
- Legal/contractual deadlines.
- Post-shutdown support capability.

The goal is **removing responsibilities that genuinely ended**, not merely stopping one VM while leaving orphaned credentials, DNS, and databases behind.

## 42. Distinguishing Application, Data, and Business Rollbacks

A rollback plan can span layers:

| Layer | Example action | Limitation |
|---|---|---|
| Traffic | Route back to legacy | DNS/cache/connection delays |
| Application | Deploy prior image | May fail reading new schemas |
| Config/flags | Disable feature | Does not undo triggered side effects |
| Database | Restore snapshot or reverse migrate | May lose post-snapshot transactions |
| Events | Replay or transform | Duplicates/ordering/schema compatibility |
| Business state | Refund/compensate/reconcile | Cannot always undo real-world actions |
| Identity/network | Restore routes/credentials | Can reopen security exposures |

Never write a one-line runbook saying "rollback deployment." Specify which layer recovers, what data was produced, and who approves business-impacting actions.

## 43. Decision Governance on Cutover Day

Before execution day:
- Change record and scope are clear.
- Coordinator, technical owner, and data owner confirm readiness.
- Runbooks and rollbacks rehearsed.
- Sufficient on-call staffing during the window.
- External dependencies ready.
- Status channel and communication rules set.
- Unrelated changes frozen if needed.
- Backups/restores and break-glass permissions verified.

During cutover:
- One coordinator authorizes next steps.
- Record timestamps, revisions, cohorts, and metrics.
- Never execute off-runbook actions without evaluating blast radius.
- Stop when stop conditions trip.
- Never advance traffic merely because scheduled time ran out.

Post-cutover:
- Confirm SLOs, business outcomes, and data integrity.
- Record keep/rollback/roll-forward decisions.
- Monitor tickets and incidents.
- Update the source-of-truth registry.
- Retain legacy for the agreed window.
- Proceed to decommission once evidenced.

## 44. Cutover and Decommission Anti-Patterns

| Anti-pattern | Consequence | Prevention |
|---|---|---|
| Shutting down old immediately after deploy | Misses business cycles, loses recovery path | Stabilization window and checklists |
| Two systems writing without fencing | Split-brain, duplicates, conflicts | Single authoritative writer |
| Shadow requests firing side effects | Duplicate payments/orders/emails | Dry-run and external adapters |
| Comparing HTTP responses alone | Corrupted data behind identical responses | Business invariants and reconciliation |
| Rolling back code without checking schemas | Old app crashes or loses data | Expand/contract, compatibility matrix |
| Ignoring old consumers due to low traffic | Breaks batches/seasonal clients | Support windows and inventories |
| Decommissioning immediately post-canary | Insufficient evidence | Full cohorts, business cycles, audits |
| Untested backup restores | Unproven RPO/RTO | Recovery drills |
| Deleting DBs before migrating reports | Lost data or broken reporting | Data owner sign-off |
| Keeping legacy forever | Rising costs and attack surface | Deadlines, owners, exit criteria |
| Disabling routes while leaving admin creds | Lingering access exposure | IAM/secret revocation |
| Omitting migration timelines | Impossible to audit/investigate | Change IDs, evidence, timestamps |
| Promoting canaries on a fixed clock | Traffic rises despite bad metrics | Evidence-gated promotions |
| Calling every incident a rollback | Misses roll-forward/compensation | Pre-built decision tree |
| Purging logs/traces post-cutover | Cannot investigate aftermath | Retention and archival policies |

## 45. Practical Exercises

**Exercise A — API cutover:** Legacy serves 100% traffic; the new service passed integration tests. Design a shadow plan, 1/5/25/50/100% canary, specifying minimum samples, SLIs, data checks, and stop conditions.

**Exercise B — Rollback after writing new data:** The new system accepted 20,000 orders and emitted v2 events. The old version only understands v1. Determine what can roll back, what must retain new readers, or when to roll forward.

**Exercise C — Database source of truth:** A migration backfilled 99.9% of data while CDC lag sits at 2 minutes. Define prerequisites before switching writers and fencing mechanisms to prevent dual writers.

**Exercise D — API decommission:** Access logs show zero requests for 10 days, yet clients may run monthly. Design support windows, partner inventories, notifications, and zero-consumer evidence.

**Exercise E — Event broker:** The new broker receives new messages while the old broker still holds 5,000 messages and 200 DLQ messages. Define drain, replay, validation, and cluster-shutdown criteria.

**Exercise F — RTO/RPO:** RTO 60 minutes, RPO 5 minutes. Application rollback takes 3 minutes, yet the latest backup is 30 minutes old. Analyze availability vs. data recovery and propose alternatives.

**Exercise G — Data correctness:** New Orders matches legacy row counts, yet several amounts and statuses differ. Write queries/invariants to isolate discrepancies, handle currency/rounding, and assign deciding owners.

**Exercise H — Shadow traffic:** Design shadowing for a Payment API without double-capturing, emailing, or recording real audit events. Explain provider mocking and PII protection.

**Exercise I — Source of truth:** Two services both believe they are the writer for `OrderStatus`. Propose fencing tokens, optimistic versions, idempotency, and reconciliation rules.

**Exercise J — Legacy database:** The old system is read-only, yet month-end reports still read it. Schedule decommissioning and archival, restore checks, and retention/legal holds.

**Exercise K — Rollback vs. roll-forward:** New schemas hold written data unreadable by old APIs. Build a decision tree and runbook to choose hotfixes/adapters/roll-forward while limiting impact.

**Exercise L — Cloud migration:** Migrate a service to a new cloud. Verify IAM, KMS, DNS, private networking, backups, costs, telemetry, failover, and deletion rights for old resources.

## 46. Pre-Traffic-Switch Checklist

- [ ] Scope and cohorts defined.
- [ ] Baseline SLIs/SLOs and business outcomes saved.
- [ ] Contracts/schemas compatible with active versions.
- [ ] Data backfills and incremental syncs meet criteria.
- [ ] Source of truth and writer fencing clear.
- [ ] Shadow/canary generates zero duplicate side effects.
- [ ] New capacity handles peak traffic and failure scenarios.
- [ ] IAM, secrets, TLS, networking, and audits verified.
- [ ] Dashboards, alerts, and runbooks active.
- [ ] Rollback and roll-forward rehearsed.
- [ ] RTO/RPO align with actual recovery paths.
- [ ] Incident commander, service owner, and data owner present.
- [ ] Stop conditions and decision authority clear.
- [ ] Reconciliation and business verification ready.
- [ ] Timestamp and change ID logged.

## 47. Pre-Decommission Checklist

- [ ] Production traffic shifted per scope.
- [ ] Clients/partners and periodic jobs inventoried.
- [ ] No writers or consumers still need legacy.
- [ ] Legacy set to read-only and verified by audit.
- [ ] New source of truth confirmed by data owner.
- [ ] Backfills, CDC, DLQs, and reconciliation completed.
- [ ] Event replay/retention resolved.
- [ ] Reports, batches, settlements, and month-end processes verified.
- [ ] Backups/archives meet retention and restore checks.
- [ ] Legal holds/privacy deletions handled.
- [ ] Credential, certificate, route, and IAM revocation planned.
- [ ] Alerts, dashboards, runbooks, and catalogs updated.
- [ ] Zero recovery paths depend on servers being deleted.
- [ ] Cost savings and archive costs documented.
- [ ] Decommission owner and approvals recorded.

## 48. Key Takeaways

- **Cutover, rollback, roll-forward, and decommission are four distinct decisions**, requiring separate criteria and owners.
- **Successful deployment does not prove successful migration.** SLOs, business correctness, data reconciliation, and appropriate verification windows are required.
- **Source of truth must be explicit per data type/aggregate**, backed by fencing to prevent concurrent dual writers.
- **Shadow traffic must disable side effects**, or it risks duplicate transactions, emails, or payments.
- **Canaries advance on evidence and sufficient samples**, never on fixed timers.
- **Rollbacks must account for data, events, and external effects**; when reverting is unsafe, use roll-forward/compensation.
- **RTO and RPO are separate requirements**; fast route switches do not guarantee zero data loss.
- **Expand–migrate–contract** lets old/new versions coexist and defers destructive changes to the end.
- **Decommissioning must prove zero remaining consumers, batches, reports, replays, or retention obligations.**
- **Read-only is a controlled phase**, not synonymous with retired or safe to delete.
- **Backups hold recovery value only when restores are tested** and data satisfies policy.
- **Permissions, secrets, routes, certificates, and audits** must be revoked/updated upon completion.
- **Dual-run costs require deadlines and owners**; leaving legacy indefinitely inflates expenses and attack surfaces.
- **Every migration step needs traceable evidence**, never a green status badge or verbal confirmation alone.

A successful architectural migration is not the moment the new system receives 100% of traffic. It is when the organization **knows precisely who owns the new data and behavior, can recover when thresholds fail, proves business cycles are stable, and shuts down legacy components without leaving hidden dependencies or obligations behind**.
