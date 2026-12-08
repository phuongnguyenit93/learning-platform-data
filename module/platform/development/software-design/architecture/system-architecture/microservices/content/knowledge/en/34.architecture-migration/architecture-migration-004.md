# Strangler Fig and Gradually Shifting Traffic to the New Implementation

## 1. Objectives

Long-lived systems often contain critical business logic, years of accumulated data, hard-to-replace integrations, and familiar operational processes. When modernizing, rewriting the entire system and switching traffic all at once carries huge risks: broad change scope, difficulty testing every scenario, potential data desynchronization, complex rollbacks, and the burden of maintaining two nearly complete systems for a long time.

The **Strangler Fig Pattern** is an incremental architecture transformation strategy. An orchestration or routing layer stands in front of the existing system, and business capabilities are gradually migrated to new implementations one by one. The old part continues serving unmigrated flows; the new part takes over qualified flows. Once a capability is replaced, the old path for that capability is narrowed and then retired.

The name is inspired by the strangler fig tree: the new tree grows around the host tree, gradually taking over its role. In software architecture, the idea is **controlled replacement through small steps, each observable and recoverable**, rather than placing the entire system into a single large cutover.

This lesson belongs to Architecture Modernization and focuses on Strangler Fig and gradually shifting traffic to the new implementation. After studying it, you will be able to:

- Recognize when Strangler Fig fits and when to choose a modular monolith, replatforming, or another replacement approach.
- Identify seams, bounded contexts, and business capabilities separable from legacy.
- Design a facade/routing layer to direct each request to either the old or new system.
- Distinguish traffic shifting by route, tenant, cohort, feature flag, percentage, and shadow traffic.
- Control data, transactions, events, caches, and consistency while two implementations coexist.
- Design rollouts, canaries, rollbacks, reconciliation, and phase-transition criteria.
- Monitor both technical metrics and business correctness to determine whether the new implementation is safe.
- Manage legacy dependencies and avoid creating an extra permanent architectural layer.
- Plan the removal of legacy code, infrastructure, data, and costs after cutover.

## 2. Why Not Rewrite Everything and Switch All at Once?

A big-bang rewrite typically suffers from:

- Inability to catalog all legacy behaviors, especially edge cases appearing only in production.
- Long development of the new system without feedback from real traffic.
- Continued business and data changes in legacy during the rewrite, widening the gap between the two systems.
- Maintaining both implementations while only one receives traffic.
- At cutover, defects impacting multiple domains simultaneously.
- Difficult rollbacks if schemas, events, or data changed incompatibly.
- Difficulty isolating which part of the rewrite caused a regression.
- Delayed cutover because teams cannot prove parity across the entire system.

Strangler Fig shrinks the size of each change. For instance, an e-commerce application might migrate incrementally:

~~~text
Step 0: All requests -> Legacy application

Step 1: Product catalog -> New Catalog Service
        Orders, payments, inventory -> Legacy

Step 2: Inventory -> New Inventory Service
        Orders, payments -> Legacy

Step 3: Order query/read model -> New Order Query Service
        Order commands, payments -> Legacy

Step 4: Payment orchestration -> New Payment Service
        Legacy holds only remaining unmigrated capabilities

Step 5: Remove legacy modules with no remaining responsibilities
~~~

These steps are illustrative only. Sequencing must follow coupling, risk, data separability, business value, and operational capacity. Do not automatically migrate the smallest-code module first.

**Each slice must produce a verifiable working state**, not half a feature unable to serve users.

## 3. Core Components of Strangler Fig

A typical architecture includes:

1. **Legacy system:** existing system continuing to serve unmigrated capabilities.
2. **Strangler facade / routing layer:** stable entry point deciding whether requests go to legacy or the new implementation.
3. **New services/modules:** capabilities rebuilt along appropriate boundaries.
4. **Data migration/replication path:** syncing, transforming, or owning data across systems.
5. **Observability:** metrics, traces, logs, business SLIs, and rollout markers.
6. **Feature flags / routing policy:** controlling the scope of shifted traffic.
7. **Rollback/mitigation path:** ways to revert to the old path or limit impact when the new part fails.
8. **Decommission plan:** plan to retire legacy code, DBs, queues, credentials, jobs, and infrastructure.

Conceptual diagram:

~~~text
                  Clients
                     |
                     v
            +-------------------+
            | Gateway / Facade  |
            | Routing decisions |
            +---------+---------+
                      |
             +--------+--------+
             |                 |
             v                 v
       Legacy System       New Service
       old capability      migrated capability
             |                 |
             +--------+--------+
                      |
             Data / Event / Integration
                      |
                      v
             Observability & Control
~~~

Not every request needs a brand-new gateway. If the system already has an API Gateway, reverse proxy, BFF, or suitable modular monolith boundary, routing can be added there. Introducing a separate proxy is worthwhile only when it establishes a genuine control boundary.

## 4. Choosing the Right Seam to Split

A **seam** is a boundary where implementation can be swapped without changing all callers. A good seam usually has:

- Clear input/output contracts.
- Relatively focused business responsibility.
- Minimal direct dependency on another module's internal state.
- Definable data ownership.
- Measurable success/failure.
- Ability to shift traffic in small scopes.
- Ability to roll back or handle written data.
- Enough value to justify operational overhead.

Examples:

- A Catalog read API may split relatively easily if data ownership and search contracts are clear.
- Payment authorization involves financial side effects, idempotency, and complex reconciliation; it typically requires more careful design.
- A dashboard screen querying 12 tables across multiple modules is not a good seam if it directly accesses every module's internal database.
- A shared pricing class used by multiple use cases may need extraction into a domain capability before moving to a service.

### 4.1. Do Not Choose Seams Based Solely on Folders or Tables

Legacy code is often layered technically: controller, service, DAO, utils. Moving an entire DAO folder into a new service does not automatically create a bounded context. Look for **business capabilities and ownership**: who decides state, who protects invariants, and who is permitted to write data.

### 4.2. Bounded Contexts and Modular Monoliths

Strangler Fig can lead to microservices, though not mandatorily. The new part can be an independent module in the same deployment or a separate service.

If a capability requires tight transactions with legacy and lacks a safe data-splitting approach yet, establish module boundaries inside the same codebase first. A modular monolith is a sensible intermediate step in many cases.

### 4.3. Evaluating Seam Readiness

A decision table:

| Criterion | Question |
|---|---|
| Domain cohesion | Does the capability have one clear responsibility? |
| Data ownership | Who is the source of truth and who may write? |
| Contract | Can APIs/events be defined and versioned? |
| Dependencies | Does it call internal tables or code of other modules directly? |
| Transactions | Are there invariants requiring cross-boundary transactions? |
| Traffic control | Can a specific subset of requests be routed? |
| Observability | Can the new and old parts be measured separately? |
| Rollback | Can traffic revert to old without corrupting data? |
| Operational readiness | Can the team staff on-call and operate the new service? |
| Business value | Which concrete problem does extraction solve? |

If many questions lack answers, clarify boundaries before writing a new service.

## 5. Role of the Facade and Routing Layer

The facade is the coordination point shielding clients from knowing which implementation handles a capability. It can live at:

- An API Gateway/reverse proxy.
- A Backend for Frontend (BFF).
- An application facade inside legacy.
- Service mesh/ingress routing.
- A dedicated adapter for a capability.

Typical responsibilities:

- Identify route/capability.
- Determine tenant, cohort, or feature flag.
- Choose legacy or new implementation.
- Keep external contracts stable.
- Attach version/route decisions to logs and traces.
- Apply appropriate timeouts, rate limits, and retry policies.
- Provide a kill switch or fallback routing to the old path.
- Never accidentally send the same side-effecting request to both backends.

### 5.1. Keeping External Contracts Stable

For example, clients still call:

~~~http
GET /api/catalog/items/sku-123
~~~

During transition:

~~~text
Request
   |
   v
Facade
   |
   +-- flag OFF / unmigrated ---------> Legacy Catalog Module
   |
   +-- flag ON / eligible cohort -----> New Catalog Service
~~~

Clients do not need to change URLs simply because the backend shifted. This minimizes the number of teams needing coordination and allows independent backend migration.

### 5.2. The Facade Should Not Absorb All Domain Logic

The facade should handle routing decisions, appropriate cross-cutting checks, and contract preservation. If it starts calculating prices, updating order states, managing inventory, and holding all legacy rules, the facade becomes a new monolith.

Business invariants belong in the service/module owning the business capability. The facade must never become a layer that bypasses data boundaries.

## 6. Routing Strategies

### 6.1. Route- or Endpoint-Based Routing

Move an entire group of APIs to the new implementation:

~~~text
GET /catalog/**       -> New Catalog
POST /orders/**       -> Legacy Orders
GET /reports/**       -> Legacy Reports
~~~

Pros: easy to understand, easy to observe, minimal cohort computation. Cons: routes may not correspond to complete capabilities; read and command APIs might split across backends unless carefully designed.

### 6.2. Tenant/Customer Cohort Routing

A subset of tenants shifts to the new implementation:

~~~text
tenant A, B, C -> New
tenant D, E    -> Legacy
~~~

Suitable when limiting blast radius and measuring per customer group. Ensure all requests within a single business workflow route consistently. If an order command hits legacy while an immediate order read hits an unsynchronized new projection, users may see stale state.

### 6.3. Feature-Flag Routing

A flag enables the new capability for a target group:

~~~text
catalog.new-read-path = true for internal users
catalog.new-read-path = false for everyone else
~~~

Manage flag lifecycles: owner, purpose, default, allowed values, audits, expiry, and rollback. Migration flags must not remain permanently after cutover finishes.

### 6.4. Percentage-Based Routing

Traffic splits by ratio:

~~~text
0% new   -> 100% legacy
1% new   -> 99% legacy
5% new   -> 95% legacy
25% new  -> 75% legacy
50% new  -> 50% legacy
100% new -> 0% legacy
~~~

Useful for evaluating capacity and behavior under real load, though **percentages do not guarantee representative samples**. Low traffic, tenant skew, differing route mixes, or a few large customers can distort results.

### 6.5. Version/Capability-Based Routing

Routing can use API version, client capability, or operation type. Maintain backward compatibility and avoid forcing clients to understand internal migration details.

### 6.6. Deterministic Routing

For tenants/customers, use stable hashing on a key so a tenant consistently hits one backend during rollout:

~~~text
bucket = hash(tenant_id) mod 100

if bucket < new_traffic_percent:
    route to new
else:
    route to legacy
~~~

Do not use per-request random routing when workflows need consistency. Hash keys must be stable, with clear salt/version policies, and must never log raw PII into logs/metrics.

## 7. Percentage Rollout and Canary Are Not Identical

Canary is typically a technique to release a new version to a small slice of traffic to observe errors, latency, capacity, and correctness. Strangler Fig is a strategy to gradually shift **ownership of a capability from an old system to a new system**.

Canaries can be used to execute steps within Strangler Fig, yet the two concepts are not synonymous:

- Canarying a version of the same service does not necessarily alter architectural ownership.
- Strangler may shift individual routes/tenants/commands/queries across many releases.
- Strangler requires data-ownership and legacy-retirement plans, not merely observing a single deploy.

A migration might run a canary release for New Catalog, keep the new path as primary, and then continue strangling the next capability.

## 8. Shadow Traffic: Observing Without Duplicating Side Effects

Shadow traffic (dark launch) sends a copy of requests to the new implementation to compare results, while **only one implementation is permitted to produce authoritative side effects**.

~~~text
Client Request
      |
      v
  Facade / Proxy
      |
      +----> Legacy (authoritative response) ---> Client
      |
      +----> New (shadow, no external side effects)
                         |
                         v
                  Compare / Observe
~~~

Shadowing is useful to:

- Evaluate latency and resource usage.
- Compare response shapes and returned data.
- Uncover missed business rules.
- Verify behavior against real traffic distributions.
- Find edge cases absent from test fixtures.

### 8.1. What Must Be Protected

Never duplicate payments, emails, order creations, inventory reservations, webhooks, or any side effects simply because shadow requests hit the new service.

Safeguards:

- Read-only or sandbox mode.
- Adapters mocking external side effects.
- Controlled skipping of commit/write paths.
- Masked/anonymized data when needed.
- Payload and rate caps.
- Shadow markers so traces/logs stay separate.
- Prevent shadow traffic from affecting user-facing metrics or billing.
- Prevent shadow responses from becoming primary responses before the official route is enabled.

If the new implementation must write to a DB to evaluate transaction behavior, use a dedicated shadow environment with appropriate data; never generate side effects in production.

### 8.2. Comparing Responses

Response comparison must normalize unstable fields like timestamps, generated IDs, non-guaranteed ordering, or internal metadata. Compare result semantics, not byte-for-byte JSON.

Example:

~~~text
Legacy:
  price = 100000
  available = true
  displayName = "Book A"

New:
  price = 100000
  available = true
  displayName = "Book A"

Normalized comparison: MATCH
~~~

When mismatches occur, classify them:

- Logic bug in the new implementation.
- Known legacy bug/behavior intended to be fixed.
- Out-of-sync data.
- Valid difference due to the new contract.
- Non-deterministic fields.
- Normalization/comparison bug.

Never assume legacy is unconditionally right; migration can be an opportunity to fix longstanding business bugs, provided domain owners decide and contracts stay explicit.

## 9. Data Ownership Is the Hardest Problem

When legacy and new operate concurrently, the most critical question is rarely HTTP routing—it is **who holds authority to write true state**.

For example, a new Order Service is built while legacy can still update the `orders` table. If both write directly to the same table, problems emerge:

- Divergent validation rules.
- Divergent transaction boundaries.
- One system unaware of versions/states created by the other.
- Lost updates or overwriting newer states.
- Incomplete audit trails.
- A bug in the new service leaving legacy unable to recover data.

Define for each entity/capability:

| Data | Current-phase owner | Target direction |
|---|---|---|
| Catalog product state | Legacy Catalog | New Catalog |
| Order lifecycle | Legacy Orders | New Order Service |
| Payment state | Old payment module | New Payment Service |
| Inventory reservation | Legacy Inventory | New Inventory |
| Analytics projection | Analytics platform | Read-only derived data |

During migration, owners may shift step by step, yet there must be **one authoritative source of truth** for every state transition. Both sides maintaining authoritative copies for the same field usually indicates unclear boundaries.

## 10. Data Transition Models

### 10.1. Legacy Is Owner, New Reads Projection

Legacy continues writing the data source. CDC/events/ETL replicate copies to the new service for reads or shadowing.

~~~text
Legacy DB (source of truth)
       |
       +---- CDC/event ----> New read model
       |
       +-------------------> Legacy writes
~~~

Pros: low starting risk, no changes to command paths. Cons: new still depends on legacy freshness and schemas/contracts; cannot own the lifecycle yet.

Fits migrating queries first, when new read models can be built independently.

### 10.2. New Is Owner, Legacy Reads Projection

After a capability cuts over, the new service handles commands and publishes changes back to legacy if old components still need reads:

~~~text
Client -> Facade -> New Service -> New DB (source of truth)
                                |
                                +---- events/CDC ----> Legacy projection
~~~

Legacy must no longer write authoritative state for migrated capabilities. Old modules must call the new owner's API/commands or read a read-only projection with a freshness contract.

### 10.3. Dual-Read

Both systems can be queried for comparison or fallback. Clearly define which response is returned and when. Querying legacy then new synchronously on every request increases latency and failure surface; do not make dual-read a permanent default.

### 10.4. Dual-Write

Having one business operation write directly to both databases is the most error-prone approach without transaction coordination. One side can commit while the other fails; retries create duplicates; both sides apply differing rules.

Do not use dual-write just to "keep data identical." Prefer a single authoritative write path publishing events/outbox/CDC to read projections. If a phase genuinely requires dual-write, verify consistency, idempotency, reconciliation, retries, ownership, and rollback designs thoroughly.

## 11. Transactional Outbox and Event Propagation

When the new service owns commands, it can persist state and outbox events in the same transaction:

~~~text
New Order Service transaction
   |
   +-- update orders
   +-- insert outbox event
   |
  COMMIT
   |
   v
CDC / Outbox Relay
   |
   v
Broker
   |
   +--> Legacy compatibility projection
   +--> Search/read model
   +--> Analytics
~~~

Outbox avoids situations where DB commit succeeds while event publishing fails. However, the relay may redeliver after crashes; consumers must be idempotent.

Events should carry:

- Stable `eventId`.
- `eventType` and `schemaVersion`.
- `aggregateId` and `aggregateVersion`.
- `occurredAt`/source position with clear semantics.
- Trace/correlation context.
- Minimal necessary payload.
- Data classification and retention rules.

Do not stuff entire entities or PII into events just to save consumers an API call. Event contracts are a public part of the domain boundary and require compatibility governance.

### 11.1. Consumer Idempotency

Consumers can store processed event IDs, upsert by aggregate version, or use appropriate sink transactions. Never assume broker exactly-once covers external databases and side effects.

### 11.2. Ordering

If `OrderCreated`, `OrderPaid`, and `OrderCancelled` require order preservation, partition by aggregate ID or use version sequences to detect out-of-order events. Global ordering across multiple partitions/services is generally unavailable.

## 12. Migrate Read Path First, Write Path Later?

A common rollout pattern extracts query/read paths first because they usually carry fewer side effects, though it is not a universal rule.

Example:

1. Build New Catalog read model from legacy data.
2. Shadow GET requests, comparing outputs and latency.
3. Shift one cohort of GETs to new.
4. Monitor freshness, correctness, errors, and fallback.
5. Once the read path stabilizes, migrate command/write paths under a separate ownership plan.
6. Update consumers and dependent business flows.
7. Remove legacy code for that capability.

### 12.1. Why Read Paths Might Still Be Non-Trivial

- Read models lack sufficient freshness for screens needing immediate state.
- Legacy APIs carry implicit authorization or tenant scoping.
- An old query joins multiple modules the new service does not yet own.
- Clients rely on undocumented fields/ordering.
- The same endpoint both reads and mutates state.
- Read-after-write requires strong consistency.

If a new query reads a lagging projection, decide the behavior: wait for projection, return pending state, read from the owner, or use a read-your-writes token. Never hide eventual consistency by pretending new data is real-time.

### 12.2. Command Paths Need Separate Plans

Side-effecting commands must specify:

- When authoritative writer authority transfers.
- Idempotency keys and duplicate handling.
- In-flight requests/transactions during routing switches.
- State versions and conflict resolution.
- Outbox/event propagation.
- Compensation if a workflow step fails.
- Reconciliation for written data.
- Rollback behavior once new has accepted commands and altered state.

## 13. Percentage Routing: More Than Tweaking One Number

Example policy:

~~~text
Migration: catalog-read-v2
Owner: catalog-team
Default route: legacy
Cohort key: tenant_id
Allowed new percentage: 0, 1, 5, 10, 25, 50, 100
Min sample per stage: policy-specific
Guardrails:
  business success >= agreed threshold
  p95 latency within SLO
  error rate below threshold
  data freshness within contract
Rollback:
  route to legacy, preserve new data for investigation
~~~

This is an illustrative policy structure. Every threshold must derive from baselines, traffic volumes, risk tiers, and business outcomes.

### 13.1. Why Not Jump Straight from 1% to 100%?

A tiny traffic slice may miss:

- Tenants with massive data volumes.
- Infrequent requests such as refunds, cancellations, or bulk imports.
- Peak traffic and bursts.
- Regions with distinct networks/dependencies.
- Old states/historical edge cases.
- Rare permission and feature combinations.

Rollouts need sufficient time/samples to exercise risky cohorts, rather than waiting a few minutes and auto-incrementing.

### 13.2. Stable Cohorts and Fairness

With tenant hashing, a few large tenants might accidentally land in the initial 1%. Inspect distribution by request volume, size, plan, region, and business criticality. You can start with internal tenants, test tenants, or representative groups, then expand.

Never use raw PII as routing keys or metric/log values. Use privacy-compliant identifiers and managed deterministic hashing.

## 14. Canary Guardrails and Stop Criteria

Each stage needs explicit **go / hold / rollback** criteria.

| Signal | Example guardrail | Interpretation |
|---|---|---|
| Request success | Not below baseline beyond agreed margin | Separate client/dependency errors |
| Business success | Order/catalog action completes properly | Do not look only at HTTP 2xx |
| Latency | p95/p99 within budget | Compare identical traffic cohorts |
| Dependencies | DB/provider errors and saturation | Detect downstream overload |
| Data correctness | Mismatches within tolerance | Requires clear cutoff/semantics |
| Freshness | Projection lag within SLO | Crucial for read paths |
| Capacity | CPU/memory/pool/queue headroom | Avoid shifting load to undersized systems |
| Security | Authorization failures do not spike abnormally | Catch routing bypassing policies |
| Cost | Cost/transaction stays reasonable | Avoid shifting traffic at excessive overhead |

A policy should specify:

- Stage duration or minimum sample count.
- Which signals are reliable enough to evaluate.
- Hold thresholds for further investigation.
- Automatic or manual rollback thresholds.
- Who holds decision authority.
- Actions when metrics data drops out.
- Runbook and kill switch.
- Post-rollback procedures.

Do not apply a fixed error percentage to every service. A single payment correctness mismatch may require immediate halt, whereas a minor latency delta on an internal read API may need more samples to confirm.

## 15. Shadow Comparison and Data Parity

During shadowing, responses may differ because:

- Legacy has an existing bug.
- New applies updated business rules.
- Data replication lag.
- Rounding, timezone, or currency conversions.
- Null/default semantics.
- Non-guaranteed ordering.
- Differing permissions or tenant scopes.
- Differing timestamps/generated IDs.
- One side returning stale cache.

Build **normalization and classification** rather than counting every difference as a bug. For financial data, compare monetary values by currency, scale, and business definition—never by floats or display strings.

### 15.1. Parity Tests

Verify across layers:

1. Schema/contract parity: fields, status codes, pagination, error semantics.
2. Functional parity: use-case outcomes given identical inputs/state.
3. Data parity: keys/versions/aggregates at the same cutoff.
4. Authorization parity: identical principals allowed/denied identically.
5. Operational parity: timeouts, retries, idempotency, failure behavior.
6. Performance parity: latency/throughput/cost under identical load.

Not every legacy behavior must be preserved. Intentional differences must be approved and recorded in migration decisions.

## 16. Rollback Is Not Simply Routing Back to Legacy

For read-only operations, reverting routing to legacy can be relatively straightforward if legacy data remains fresh enough.

For commands migrated to new that have already committed state, rollback is more complex:

~~~text
Traffic -> New Service
New DB commits command
Event -> Legacy projection delayed
New Service later fails
Operator routes traffic back to Legacy
Legacy may not yet contain latest state
~~~

If legacy is unaware of changes committed in new, routing back can show users stale state or overwrite data.

### 16.1. Rollback Categories

- **Traffic rollback:** route requests back to the old implementation.
- **Code rollback:** revert artifacts/feature flags.
- **Data rollback:** undo or compensate data, not always possible.
- **Schema rollback:** usually relies on expand/contract and compatibility.
- **Business compensation:** execute compensating business actions, e.g., refunds/reversals per contract.
- **Operational fallback:** switch to degraded mode, queue commands, or read-only mode.

Every migration must specify which rollbacks are feasible, which are not, and under what conditions.

### 16.2. Keeping Legacy Synchronized During the Rollback Window

To allow routing commands back to legacy after new takes traffic, a projection/event stream from new back to legacy may be needed. Yet projections can lag and may not suffice for legacy to resume processing commands safely.

Options:

- Keep legacy as owner until cutover stabilizes.
- Migrate read paths first.
- Restrict new command scope to an isolatable cohort.
- Sync state and verify consistency before permitting command rollbacks.
- When rollback is impossible, use pre-designed forward-fix or compensation procedures.

Never claim "we have a kill switch" equals having rollback if new data is incompatible with the old system.

## 17. Database/Schema Migrations During Coexistence

Legacy and new often run multiple versions concurrently. Schemas must tolerate:

- Legacy v1 running.
- New v2 deploying.
- Batch/CDC reading.
- Unmigrated background jobs.
- Rollback to old code.

**Expand-and-contract** strategy:

1. Expand: add nullable or compatible columns/tables/indexes.
2. Deploy code capable of reading both old and new schemas.
3. Dual-read or controlled backfill if needed.
4. Shift traffic and data ownership.
5. Confirm no consumers still depend on the old structure.
6. Contract: drop old columns/tables/logic in a separate release.

Example:

~~~text
Release A: add new_status while keeping old_status
Release B: legacy/new can read both
Backfill: copy old_status -> new_status
Release C: new service uses new_status as owner
Observe: no remaining consumers reading old_status
Release D: drop old_status after rollback window expires
~~~

Never drop columns as soon as new code deploys successfully. Reports, batches, admin tools, or old service instances may still be reading them.

### 17.1. Schema Ownership

Once a new service owns a domain, gradually transfer schema governance to it. Other services must not directly access the new owner's private tables; use published APIs/events or projections.

During transition, if both legacy and new write to the same table, enforce clear write ownership by entity/partition/time window and test race conditions. Avoid having both write to the same row on a "first-come" basis.

## 18. Data Migration and Backfill

Before the new service serves traffic, data must suffice to handle requests:

- Initial snapshot from legacy.
- Required historical backfill.
- Incremental changes during backfill.
- Mapping of IDs and reference keys.
- Defaults/null semantics.
- Timezone/currency/enum conversions.
- Deletes, tombstones, and corrections.
- Data quality checks and reconciliation.

### 18.1. Snapshot + CDC Flow

~~~text
T0: establish snapshot cutoff/log position
T1: start copying history in batches
T2: capture ongoing changes in transaction log
T3: load snapshot into new data store
T4: apply CDC by position/version
T5: reconcile counts, totals, and invariants
T6: verify lag within SLO
T7: permit shadow or initial traffic stage
~~~

Follow the semantics of your specific CDC tool/database. Never stitch snapshots and log streams by timestamp alone if gaps or out-of-order replays could occur.

### 18.2. Reconciliation

Verify:

- Row counts by partition/status/time window.
- Unique business keys.
- Totals by currency and status.
- Order/payment/refund relationships.
- Valid state transitions.
- Sample records from both happy paths and edge cases.
- Deleted/archived records.
- Event lag and duplicate counts.
- Legitimate differences due to eventual consistency.

Use identical cutoffs/watermarks and business metric definitions. Comparing live totals across two systems while CDC lags generates false mismatches.

### 18.3. Safe Backfills

Backfills should have:

- Job ID and source/target versions.
- Data scope, batch size, and checkpoints.
- Rate limits protecting OLTP and sinks.
- Retries/idempotency.
- Error quarantine.
- Pause/resume capability.
- Progress and ETA reporting.
- Data quality gates.
- Dataset staging/atomic swaps if needed.
- Audits and execution permissions.

Never run unbounded full-table scans on primary databases just to finish migration quickly. If supported read replicas or snapshot exports exist, evaluate load and lag first.

## 19. Caches and Search Indexes During Migration

Legacy may have its own cache keys, invalidation rules, and search indexes. The new service cannot assume it can reuse legacy caches if semantics differ.

Check:

- Cache key namespaces/versions.
- TTLs and stale-data tolerances.
- Invalidation sources/owners.
- Warm-up and cold-start behavior.
- Cache stampedes.
- Search index mappings/analyzers.
- Eventual consistency of projections.
- Cutover and rollback of caches/indexes.
- Tenant/security boundaries.
- Handling deleted data or permission changes.

A common pitfall is the new service reading the same Redis key while parsing values under a new schema, causing deserialization errors or returning wrong data. Use versioned key namespaces when needed and plan old-key cleanup.

For search, build the new index alongside, run shadow queries comparing relevance/filters, then swap aliases/routing when ready. Never overwrite the old index before having a rebuild/rollback path.

## 20. Legacy Strangler Facades Can Become Bottlenecks

A facade helps coordinate routing, yet if every request passes through a single central proxy service, it can become:

- A single point of failure.
- A latency/throughput bottleneck.
- A dumping ground for excessive domain logic.
- A place holding unruly feature flags.
- A new coupling layer every team must wait on.
- A source of broken auth/tenant routing.

Ensure:

- Multiple replicas with adequate capacity.
- Stateless routing policies or HA state stores.
- Reasonable timeouts/connection pooling.
- Defined fail-safe default routes.
- Metrics on route decisions and routing errors.
- Versioned policies/configs.
- Avoid remote flag lookups per request if they create a critical dependency; use appropriate caches/snapshots.
- Never allow clients to select target backends via untrusted headers.
- Plan to shrink/remove the facade once migration completes.

If an existing Gateway already supports routing/flags, reusing it avoids an extra hop and operational component. Check whether it supports domain/tenant decisions, audits, and needed rollbacks.

## 21. Authentication, Authorization, and Identity Across Both Systems

As traffic moves from legacy to new, security behavior must stay equivalent or improve:

- Consistent issuer/audience/scope contracts.
- Never trust client-supplied headers.
- Forward end-user identity verifiably.
- Separate service-to-service identity from user identity.
- Resource/tenant authorization enforced at the owner.
- Audit trails and trace context.
- Secret rotation and certificate trust.
- CORS, CSRF, and rate limiting if frontend/browser-facing.
- Error behavior that does not leak existence of sensitive data.

A gateway may authenticate tokens, yet the new service must still authorize resource access. Shadow traffic must avoid side effects and never send sensitive payloads into unauthorized environments.

### 21.1. Access Control Parity

In shadow comparisons, do not compare only authorized-user responses. Also test:

- Users outside the tenant.
- Read-only users.
- Scoped admin users.
- Deleted or reassigned resources.
- Expired tokens or wrong audiences.
- Service identities lacking permissions.

A successful migration must never turn legacy's 403 into new's 200.

## 22. Observability by Migration Stage

Dashboards showing only combined latency of legacy and new are insufficient. Break down by:

- Service/implementation version.
- Route decision (legacy/new/shadow).
- Rollout stage and cohort.
- Region/zone.
- Request type/business outcome.
- Data freshness/version.
- Dependency latency.
- Error classes/retry attempts.
- Rollback/flag events.

Example metric dimensions with controlled cardinality:

~~~text
migration_requests_total{
  capability="catalog-read",
  target="new",
  stage="5",
  outcome="success"
}

migration_route_decisions_total{
  capability="catalog-read",
  target="legacy",
  reason="flag_off"
}
~~~

Never attach `tenant_id`, `user_id`, `order_id`, or raw dynamic paths as metric labels. Investigation details belong in access-controlled logs/traces.

### 22.1. Stage-by-Stage Dashboards

A migration dashboard should answer:

1. How much traffic hits legacy/new/shadow?
2. Is any cohort receiving unexpected traffic skew?
3. What is the success rate by business outcome?
4. What are p95/p99 latencies along identical routes and cohorts?
5. Are there data parity mismatches, projection lags, or duplicates?
6. Which dependencies are saturating?
7. Do authorization/error patterns differ from legacy?
8. Have rollbacks/kill switches been tested?
9. Does the new service have capacity for the next stage increase?
10. Is legacy traffic genuinely dropping, or are hidden consumers still calling it directly?

### 22.2. Tracing Route Decisions

A span/event can record:

~~~text
migration.capability = catalog-read
migration.target = new
migration.stage = 25
migration.reason = tenant-cohort
service.version = 2.0.0
~~~

These are illustrative attributes. Avoid putting sensitive tenant/user values into spans. Route decisions link errors to stages and verify where traffic actually went.

## 23. Business Metrics Matter More Than HTTP 200s

A system can return 200 while failing business logic:

- Orders created twice.
- Inventory reserved twice.
- Payment authorizations unlinked from orders.
- Lost refunds.
- Catalog returning stale prices.
- Users viewing another tenant's data.
- Search indexes out of date.
- New commands committing without emitting projection events.

Example SLIs:

| Capability | Business SLI |
|---|---|
| Catalog | Ratio of queries returning accurate items/permissions/prices |
| Inventory | Reservation success rate without overselling |
| Orders | Valid order state transition rate without duplicates |
| Payment | Payment/order reconciliation match rate |
| Search | Ratio of queries matching contract filters/relevance |
| Reporting | Freshness and completeness at cutoff |
| Notification | Rate delivered to right recipients without duplicates |
| Workflow | Completion rate within deadline |

Especially for payments, inventory, and orders, reconcile before and after every stage. Never increase traffic simply because new p95 is lower if business correctness remains unproven.

## 24. Error Handling and Fallback

A facade might fall back from new to legacy when new errors out, yet this is not always safe.

For instance, catalog GETs may fall back to legacy on error if data is compatible. However, if a payment creation POST times out after committing in new, retrying against legacy could create a second payment.

Before allowing fallback, determine:

- Is the operation a read or a command?
- Does the request carry an idempotency key?
- Could new have committed a side effect?
- Is there an operation-status lookup?
- Does legacy hold the latest data/version?
- Will retries/fallbacks amplify traffic?
- Are response semantics compatible?
- Can clients accept uncertain results or poll?

### 24.1. Fallback by Operation Type

| Operation | Fallback feasible? | Conditions |
|---|---|---|
| Read-only GET | Usually easier | Fresh legacy data, identical authorization |
| Search | Possible | Compatible index/schema and query semantics |
| Create order | High risk | Idempotency, clear authoritative writer |
| Payment authorize | Extreme caution | Idempotency, status lookup, reconciliation |
| Inventory reserve | High risk | Reservation owner/consistency |
| Async export | Possible | Non-duplicating job identity and state |
| Profile update | Depends | Single writer and state synchronization |

Never build automatic retries/fallbacks solely on HTTP 500. You must know whether the operation might already have committed.

## 25. Managing Feature Flags and Routing Policies

A migration flag should carry metadata:

- Name and capability.
- Owner/team.
- Purpose and scope.
- Per-environment defaults.
- Cohort/routing rules.
- Rollout stages.
- Guardrails.
- Kill-switch behavior.
- Audit/change history.
- Expiry/removal date.
- Authorized modifiers.

### 25.1. Avoiding Flag Debt

A flag left at 100% for six months without removal leaves dual code paths, bloated test matrices, and uncertainty over whether legacy code is still used.

Once 100% traffic has migrated and criteria stabilize:

1. Verify zero hidden callers.
2. Delete the legacy routing branch.
3. Delete obsolete flags and configs.
4. Update tests/docs/catalogs.
5. Monitor post-removal.
6. Revoke old credentials/secrets/routes if applicable.

Migration flags have a finite lifecycle; never let them become permanent configuration.

## 26. Phased Cutover Plan

Sample workflow:

### Phase 0 — Assessment and Baseline

- Identify capability and domain owner.
- List callers, routes, jobs, tables, events, and reports.
- Measure traffic mix, latency, errors, business outcomes.
- Document legacy behaviors and undocumented contracts.
- Finalize source of truth, seam, and rollback constraints.
- Choose a slice with controllable blast radius.

### Phase 1 — Build New Implementation

- Create API/event contracts.
- Build the service/module and data model.
- Bake in auth, observability, SLOs, and runbooks from the start.
- Build parity, edge-case, and contract-compatibility tests.
- Define capacity and deployment strategy.

### Phase 2 — Prepare Data

- Initial snapshot/backfill.
- CDC/event synchronization if needed.
- Idempotency and ordering.
- Reconciliation at identical cutoffs.
- Verify freshness and deletion semantics.
- Define when new can serve reads/commands.

### Phase 3 — Shadow

- Send controlled request copies.
- Prevent side effects.
- Compare normalized responses.
- Monitor latency, capacity, security, and mismatches.
- Fix bugs before new becomes authoritative.

### Phase 4 — Small Canary

- Enable an appropriate cohort/route/tenant.
- Keep legacy for the remainder.
- Monitor business SLIs and technical guardrails.
- Maintain on-call staffing and stop criteria.
- Do not advance stages if samples are insufficient or data parity fails.

### Phase 5 — Gradual Expansion

- Advance stages per policy.
- Exercise varied cohorts/regions/edge cases.
- Reconcile state and event lag.
- Keep dependency owners updated.
- Review capacity and cost as new absorbs more load.

### Phase 6 — Cutover

- Shift 100% of the capability's traffic.
- Designate new as authoritative owner.
- Block old write paths.
- Maintain defined observation windows and rollback plans.
- Verify all callers/jobs/reports migrated.

### Phase 7 — Decommission

- Remove old routes/flags/adapters.
- Delete legacy modules/tables/queues when safe.
- Revoke old credentials and privileges.
- Stop obsolete jobs, alerts, and dashboards.
- Reclaim compute/storage.
- Update architecture diagrams, catalogs, and runbooks.
- Measure post-migration costs and operational burden.

Phases can repeat across capabilities; you do not need to wait for the entire application to finish before retiring safely replaced modules.

## 27. Testing Migration

### 27.1. Contract Tests

Verify new APIs/events remain compatible with existing callers and consumers. Test success cases, validation, authorization, error codes, pagination, ordering, nulls/defaults, and version compatibility.

### 27.2. Characterization Tests

For poorly understood legacy behavior, record observed outputs from representative inputs as a baseline. Not all old behaviors are correct; mark behaviors to preserve vs. bugs intentionally approved to fix.

### 27.3. Golden Dataset / Differential Tests

Using a controlled dataset, execute both legacy and new and compare results against business rules. Datasets need edge cases: old states, nulls, duplicates, timezone boundaries, currencies, deleted records, tenant isolation, and long histories.

### 27.4. Shadow Tests

Verify shadow mode produces no side effects, stays within load limits, leaks no sensitive data to unauthorized environments, and can be disabled instantly.

### 27.5. Failure Tests

Simulate:

- New service timeouts or 5xx.
- Legacy timeouts.
- Data projection lag.
- Broker unavailability.
- Duplicate/out-of-order events.
- Database pool exhaustion.
- Feature-flag service disconnects.
- Misconfigured gateway routing.
- Pod restarts during active requests.
- Regional network partitions.

Verify fallbacks, timeouts, retries, alerts, and recovery behave as intended.

### 27.6. Load and Soak Tests

1% canary traffic may look light, yet 100% traffic on new can overload pools/DBs/providers. Test representative peaks, bursts, long-running soak runs, cold caches, and autoscaling. Do not extrapolate 100% capacity linearly if dependencies or shared contention exist.

## 28. Common Migration Mistakes

### 28.1. Missing Hidden Callers

A cron job, admin tool, or legacy integration keeps calling the legacy endpoint/database post-cutover. Result: legacy cannot shut down or states diverge.

Mitigation: inventory access logs, DB clients, job schedules, network flows, API consumers, and service catalogs; use time-bound deprecation signals.

### 28.2. Facade Routes HTTP While Batches Still Read Old DB

A capability seems migrated while reports/ETL still query legacy tables. Map all consumers, not just APIs.

### 28.3. Two Systems Writing Authoritative State

Causes races, lost updates, and complex reconciliation. Designate one owner per state/partition/time and transfer authority deliberately.

### 28.4. Unrepresentative Percentage Traffic

Small cohorts hold little data or consist solely of internal users. Advance traffic by sample counts, segment coverage, and risk—not just wall-clock time.

### 28.5. Shadow Causing Side Effects

Produces duplicate payments or emails. Shadow must be read-only/sandboxed/side-effect disabled and tested.

### 28.6. Rollback Relies Solely on a Routing Flag

New wrote data unknown to legacy. Plan data compatibility, projection lag, idempotency, and compensation.

### 28.7. Uncommunicated Eventual Consistency

Users see stale order statuses after writes. Provide read-your-writes strategies, consistency tokens, or route reads to the owner.

### 28.8. Legacy Never Removed

Teams leave facades, adapters, tables, jobs, and feature flags forever. Assign a decommission owner, deadline, acceptance criteria, and cleanup budget.

### 28.9. Splitting Services Before Understanding the Domain

The new service becomes a remote wrapper around the legacy DB; network calls increase while coupling stays unchanged. Establish real domain ownership and data boundaries.

### 28.10. Ignoring Correctness Monitoring

Dashboards show only latency/error rates while duplicate orders or missing refunds accumulate. Business reconciliation must act as a guardrail.

## 29. Example: Migrating Catalog from Legacy Monolith to a New Service

### 29.1. Current State

~~~text
Legacy Monolith
  - ProductController
  - ProductService
  - ProductRepository
  - product tables
  - category tables
  - image metadata
  - price rules (partial)
~~~

Other monolith functions still need product data. Clients call `/api/products`. The team wants to move catalog queries and product management to Catalog Service.

### 29.2. Choosing Boundaries

Catalog Service owns product metadata, categories, and publish/unpublish lifecycles. Pricing and Inventory remain owned by other services/modules. Catalog never writes stock prices into Inventory's DB.

Contract:

~~~text
GET  /catalog/items/{sku}
GET  /catalog/items?category=...
POST /catalog/items
PATCH /catalog/items/{sku}
POST /catalog/items/{sku}/publish
~~~

Commands enforce authorization and auditing. Search queries can use a separate projection/index.

### 29.3. Data Preparation

- Backfill products/categories from legacy.
- Create ID/SKU mappings.
- Set up CDC or outbox for changes during sync.
- Select writer cutover timestamp.
- Reconcile counts, SKU uniqueness, published statuses, category relationships.
- Verify image metadata and references.

### 29.4. Shadow Reads

Gateway returns legacy responses while sending shadow GETs to new. Normalization ignores differing generated timestamps. Compare statuses, product attributes, permissions, category memberships, and latency.

### 29.5. Canary

Enable a 1% cohort for GETs. Watch p95, errors, mismatches, cache hits, data freshness, and authorization. After hitting sample/guardrail targets, increase to 5%, 25%, 50%, 100%.

### 29.6. Transferring Write Ownership

Before accepting POST/PATCH in new:

- Stop legacy writers or route commands to the new owner.
- Handle in-flight writes and sequences/versions.
- Sync legacy consumers via events/projections if still needed.
- Verify idempotency, optimistic concurrency, and audits.
- Confirm all admin tools/cron jobs migrated.

### 29.7. Decommission

- Block direct legacy product writes.
- Migrate batch jobs and reports.
- Delete legacy product controllers/repositories/tables after a safety window.
- Revoke old DB credentials and permissions.
- Remove obsolete routes/flags and dashboards.
- Update the service catalog and dependency diagrams.

Do not migrate Pricing or Inventory simply because they share the Product screen. Each capability needs its own seam, owner, and migration plan.

## 30. Example Routing Facade in Spring Boot

A minimal facade can use an interface to select implementations. This illustrates logic only, not a production-ready feature-flag framework.

~~~java
public interface CatalogReader {
    CatalogItem getBySku(String sku);
}
~~~

Legacy adapter:

~~~java
@Component("legacyCatalogReader")
public class LegacyCatalogReader implements CatalogReader {
    private final LegacyProductRepository repository;

    public LegacyCatalogReader(LegacyProductRepository repository) {
        this.repository = repository;
    }

    @Override
    public CatalogItem getBySku(String sku) {
        return repository.findBySku(sku)
                .map(CatalogItem::fromLegacy)
                .orElseThrow(ProductNotFoundException::new);
    }
}
~~~

New adapter:

~~~java
@Component("newCatalogReader")
public class NewCatalogReader implements CatalogReader {
    private final CatalogClient client;

    public NewCatalogReader(CatalogClient client) {
        this.client = client;
    }

    @Override
    public CatalogItem getBySku(String sku) {
        return client.getBySku(sku);
    }
}
~~~

Facade selecting the target:

~~~java
@Service
public class CatalogFacade {
    private final CatalogReader legacy;
    private final CatalogReader modern;
    private final MigrationPolicy policy;

    public CatalogFacade(
            @Qualifier("legacyCatalogReader") CatalogReader legacy,
            @Qualifier("newCatalogReader") CatalogReader modern,
            MigrationPolicy policy) {
        this.legacy = legacy;
        this.modern = modern;
        this.policy = policy;
    }

    public CatalogItem getBySku(String sku, String tenantKey) {
        if (policy.useNewCatalog(tenantKey)) {
            return modern.getBySku(sku);
        }
        return legacy.getBySku(sku);
    }
}
~~~

`MigrationPolicy` must back onto a config/flag provider with deterministic cohort assignment, audits, and safe defaults. `tenantKey` must originate from authenticated identity, never arbitrarily from client query parameters/headers. Sample code omits metrics, timeouts, exception mapping, and tracing; real implementations must include those cross-cutting concerns.

### 30.1. Do Not Blindly Fall Back

Avoid writing:

~~~text
try new
catch any error -> legacy
~~~

That hides bugs in new, unpredictably spikes legacy load, and creates duplicate side effects if requests already committed. Fallbacks must depend on operation type, error class, commit uncertainty, and data consistency.

## 31. Routing Strategies at Gateway/Ingress

A gateway can route by path:

~~~yaml
# Pseudocode-like example: exact syntax depends on gateway/controller.
routes:
  - match: /api/catalog/**
    destination: catalog-service
  - match: /api/orders/**
    destination: legacy-monolith
~~~

For canary percentages or tenant cohorts, use actual capabilities of your gateway/controller/service mesh or a controlled routing service. Do not assume the YAML above is a standard Kubernetes resource.

Check:

- Sticky/deterministic cohorts.
- Header trust boundaries.
- Path rewrites and forwarded headers.
- Authentication/authorization propagation.
- Timeout/retry policies at gateway and downstream.
- Connection pooling and HTTP protocols.
- Routing config rollout/rollback.
- Metrics per destination.
- Gateway availability/capacity.
- Behavior when the flag provider is unavailable.

A client-supplied header like `X-Route-To: new` must never dictate routing directly to internal backends. Routing policies must be authenticated and audited.

## 32. Controlling Blast Radius and Capacity

A new service may be functionally correct yet unable to sustain production load:

- Inappropriate CPU/memory requests.
- Undersized or oversized DB pools.
- Cold caches and stampedes.
- Low provider quotas.
- Slow autoscaling reactions.
- Insufficient node capacity.
- Trace/log sampling overhead.
- Downstream services untested for capacity.

When increasing stages, evaluate **total load**: how much legacy load drops, how much new load rises, and how shared dependencies shift. If new and legacy share a DB/provider, lowering load on one process does not reduce total dependency load.

Keep maximum stage traffic below tested capacity with headroom for bursts and rollouts. Never use 100% production traffic as your first load test.

## 33. When Is Legacy Considered Replaced?

Not merely when 100% of API traffic hits new. A capability can be decommissioned only when:

- No legitimate callers hit the old path.
- No jobs/crons/batches/admin tools still depend on it.
- New is the clear owner of state transitions.
- Data is migrated and reconciliation passes criteria.
- Events/consumers/downstream dependencies have migrated.
- Reporting/analytics and audits use the new source.
- No unresolved rollback requirements remain.
- Runbooks, alerts, dashboards, and catalogs are updated.
- Old security/DB credentials can be revoked.
- Old infrastructure and costs are accounted for.
- Domain owners and platform/operations confirm readiness.

Use access logs/DB audits/network telemetry to prove the legacy path saw zero usage over a suitable window. Never rely on "the team thinks nobody calls it anymore."

### 33.1. Legacy Decommission Checklist

- [ ] Disable old routing/flags.
- [ ] Phase out old APIs/endpoints with warnings to remaining callers.
- [ ] Stop old scheduled jobs and batch consumers.
- [ ] Transfer database ownership/migrations.
- [ ] Back up/archive data per retention policies.
- [ ] Revoke old service accounts, DB users, secrets, and certificates.
- [ ] Delete old queues/topics when retention/replay policies allow.
- [ ] Remove obsolete code, tests, configs, dashboards, and alerts.
- [ ] Release compute/storage/load balancers.
- [ ] Update architecture diagrams and service catalogs.
- [ ] Confirm cost reductions and operational ownership.
- [ ] Monitor post-shutdown with a plan for hidden dependencies.

## 34. Measuring Migration Program Success

Do not measure only the count of new microservices or shifted traffic percentages. Meaningful metrics:

| Category | Metric |
|---|---|
| Delivery | Lead time per capability, number of halted rollouts |
| Reliability | Error rates, SLO attainment, incident rates |
| Performance | p95/p99, throughput, resource cost per transaction |
| Correctness | Parity mismatches, duplicate/missing records, reconciliation |
| Data | CDC lag, projection freshness, backfill completion |
| Operations | MTTR/mitigation time, on-call load, runbook usage |
| Architecture | Remaining legacy dependencies, direct DB access |
| Decommission | Legacy compute/storage/credentials reclaimed |
| Developer experience | Ease of deploying, testing, and operating |
| Business value | New capabilities, faster change delivery, reduced risk |

A migration increasing service count while increasing errors, costs, and on-call burden has not succeeded. Compare against initial goals: independent scaling, faster changes, reduced legacy risk, improved reliability, or enabling new capabilities.

## 35. Runbook for a Traffic-Shifting Stage

Before the stage:

1. Verify change ticket, owner, and on-call engineer.
2. Verify version, config, routing policy, and current stage.
3. Check baseline metrics, data freshness, parity, and capacity.
4. Verify rollback routes and kill switches.
5. Check whether dependencies have ongoing incidents.
6. Agree on go/hold/rollback criteria.
7. Confirm business/synthetic test transactions.

During the stage:

1. Increase cohort per policy.
2. Verify actual traffic distribution, not just desired percentage.
3. Monitor errors, latency, business outcomes, data lag, and dependencies.
4. Inspect representative traces from both new and legacy.
5. Do not alter unrelated configs at the same time.
6. Record stage markers and decisions.
7. Stop advancing if samples are insufficient or guardrails fail.

When problems occur:

1. Confirm impact and scope.
2. Hold rollout or trigger kill switch.
3. Pick mitigation by operation type.
4. Check commit uncertainty, in-flight work, and data projections.
5. Route back to legacy only if the old path remains authoritative/sufficiently fresh and rollback is safe.
6. If routing back is unsafe, execute pre-designed forward-fixes or business compensation.
7. Confirm business SLIs recover.
8. Record timeline, preserve traces/logs, and open an incident review.

After the stage:

1. Save results, sample sizes, and cohorts.
2. Reconcile data at cutoff.
3. Update migration dashboards and risk registers.
4. Decide to advance, hold, or roll back.
5. Resolve mismatches before raising percentages.

## 36. Practical Exercises

### Exercise 1 — Choosing a Seam

A monolith contains Catalog, Pricing, Orders, and Payments. Catalog has its own API and its product data is not written directly by other modules; Pricing reads product data and has independent logic.

**Question:** Should Product/Pricing/Orders/Payments all migrate simultaneously?

**Answer:** There is no reason to migrate all at once. You can pick the Catalog read path as the first slice if contracts and freshness are clear, then evaluate Pricing separately. Orders/Payments carry side effects and invariants needing separate migration plans.

### Exercise 2 — Percentage Routing

A gateway sends 5% of requests to the new service, yet all 5% come from one large tenant. Can we conclude the new service was tested on representative traffic?

**Answer:** No. Inspect tenant distribution, route mix, payloads, and cohorts. Choose deterministic cohorts and expand across segments with diverse traits.

### Exercise 3 — Shadow Side Effects

A `POST /payments/authorize` endpoint is shadowed to the new implementation. Both legacy and new call the provider.

**Question:** What is the risk?

**Answer:** Two payment authorizations could occur. Shadowing must avoid side effects or use provider sandboxes/mocks and isolated data; only one side is authoritative.

### Exercise 4 — Rollback After New Has Written

New Order Service created 500 orders, while events to the legacy projection lag by 10 minutes. New fails and the team routes all traffic back to legacy.

**Question:** Is this safe?

**Answer:** Not conclusively. Legacy may not yet see the 500 newly created orders; routing back can allow duplicates or overwrite state. Wait for/recover the projection, query the new owner, or use forward-fix/compensation. Rollback policies must be designed upfront.

### Exercise 5 — Dual-Write

Legacy and new both update product stock across two DBs. One write succeeds in new but times out in legacy.

**Question:** Why is retrying both insufficient?

**Answer:** You do not know which write committed; retries can double-write or diverge state. Use one authoritative writer, idempotency/versioning, and event projections/reconciliation. Avoid uncoordinated direct dual-writes.

### Exercise 6 — Read-Your-Writes

A user updates a catalog item via the new service and immediately sends a GET that routes to a legacy projection.

**Question:** What might the user see?

**Answer:** Stale values due to projection lag. Use consistent owner routing, read-your-writes tokens/versions, or read directly from the new owner when appropriate.

### Exercise 7 — Canary Guardrail

The new service shows lower p95 than legacy, yet business success drops 0.5% because some SKUs are not found.

**Question:** Should traffic increase from 25% to 50%?

**Answer:** No. The correctness guardrail failed; hold/roll back and investigate data, mappings, and contracts. Latency never compensates for wrong business outcomes.

### Exercise 8 — Decommission

Seven days post-cutover, legacy API access logs show zero requests. Can legacy DBs/tables be deleted immediately?

**Answer:** Not necessarily. Check batch jobs, direct DB clients, reporting, scheduled jobs, retention, backups, and business cycles occurring less frequently than every 7 days. Use multiple evidence sources and a decommission plan.

### Exercise 9 — Facade Failure

The facade's flag provider suffers an outage. Should the system route all requests to new?

**Answer:** Follow the safe default designed for that capability and consistency model. Never assume new is safe by default; use cached policy snapshots, route to legacy, reject/hold, or enter degraded mode depending on data ownership and operation type. Decisions must be tested beforehand.

### Exercise 10 — Distinguishing Strangler from Canary

A team deploys v2 of the same Catalog Service as a 10% canary while keeping the exact same database/schema and ownership.

**Question:** Is this Strangler Fig?

**Answer:** That is a version canary release. It becomes a Strangler step only if capability/ownership is incrementally migrating off a legacy implementation under a migration plan. The two techniques combine well yet are not synonymous.

## 37. Pre-Migration Checklist for a Capability

### Boundaries and Contracts

- [ ] Capability has a clear domain owner and seam.
- [ ] Callers, jobs, reports, and hidden dependencies are inventoried.
- [ ] API/event contracts, error semantics, and version compatibility are defined.
- [ ] Authn/authz and tenant isolation parity are verified.
- [ ] Invariants and transaction boundaries are understood.
- [ ] Services are not split solely by folders or tables.

### Data and Consistency

- [ ] Source of truth and writer owner are clear at every phase.
- [ ] Snapshot/backfill/CDC/outbox strategies are validated.
- [ ] Idempotency, ordering, duplicates, and late events have policies.
- [ ] Read-your-writes/eventual consistency are handled.
- [ ] Reconciliation uses consistent cutoffs and business definitions.
- [ ] Schema migrations stay compatible with legacy/new during rollout.
- [ ] Deletes, corrections, and retention are handled.

### Traffic and Operations

- [ ] Facade/routing policies have an owner, audit trail, and kill switch.
- [ ] Cohorts/percentages are deterministic when workflows require it.
- [ ] Shadow mode creates zero side effects.
- [ ] Canaries have sample criteria, durations, guardrails, and stop conditions.
- [ ] Dashboards separate legacy/new/shadow and rollout stages.
- [ ] Business correctness SLIs are tracked alongside technical latency/errors.
- [ ] Capacity testing covers the next traffic stage.
- [ ] Operation-specific fallbacks/rollbacks are tested.
- [ ] On-call staff, runbooks, and incident escalation are ready.

### Cutover and Retirement

- [ ] New properly holds ownership of the capability.
- [ ] Legacy writers/callers are blocked or migrated.
- [ ] Hidden consumers are verified across multiple sources.
- [ ] Rollback windows and data constraints are finalized.
- [ ] Decommission owner, criteria, and timeline exist.
- [ ] Old credentials, tables, jobs, routes, and infrastructure are safely revoked.
- [ ] Catalogs, diagrams, docs, and alerts are updated.
- [ ] Migration outcomes are measured against reliability, cost, and business value.

## 38. Key Takeaways

Strangler Fig is a capability-by-capability architectural transformation strategy. A facade or routing layer keeps external contracts stable while individual routes/tenants/cohorts gradually shift from legacy to new implementations. Shadow traffic, canaries, and feature flags aid observation and control, yet do not replace defining domain boundaries and data ownership.

**Data determines migration safety.** Every state needs a clear source of truth, a single authoritative writer per phase, semantic events/CDC/outbox, idempotency, ordering, backfills, and reconciliation. Uncontrolled dual-writes and blind fallbacks can cause severe failures even when routing appears simple.

Staged traffic shifting requires technical and business guardrails, sufficient samples, version/cohort observability, and rollback plans reflecting both code and data. Once new accepts commands and commits state, routing back to legacy may be unsafe; forward-fixes or compensation may be needed.

Migration finishes only once callers, jobs, data consumers, and ownership have transferred, legacy holds no remaining responsibilities, and old code/infrastructure/credentials are decommissioned with evidence.

**Core principle: break modernization into small business slices with one clear data owner, shift traffic under measurable conditions, protect correctness at every stage, and retire legacy only after proving zero remaining dependencies.**
