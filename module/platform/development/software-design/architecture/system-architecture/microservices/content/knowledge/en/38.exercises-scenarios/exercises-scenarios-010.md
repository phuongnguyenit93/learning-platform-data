# Planning the Extraction of a Capability From a Legacy System

## Learning Objectives

After this lesson, learners will be able to:

1. Establish compelling business and technical reasons to extract a capability from a legacy system.
2. Survey business flows, dependencies, data, transactions, traffic, and ownership before selecting boundaries.
3. Distinguish splitting modules in code from splitting services at runtime, data ownership, and deployment.
4. Scope an extractable capability that can operate independently with an incremental migration path.
5. Design target architectures, API/event contracts, and anti-corruption layers so legacy and new services coexist.
6. Plan backfills, CDC/outbox sync, cutovers, reconciliation, and handling in-flight data during migration.
7. Apply the strangler pattern, branch by abstraction, shadow traffic, canaries, and expand–migrate–contract.
8. Define rollback criteria accounting for new writes, emitted events, and schema changes.
9. Assign ownership across the legacy team, new service team, platform, SRE, QA, and product.
10. Measure outcomes via lead time, latency, error rate, data correctness, operational load, and total cost.
11. Define stop criteria, go-ahead gates, and when to retire legacy execution paths.

Extracting a capability from a legacy system is not moving a source folder into another repository. It changes **business workflows, data, integration contracts, operations, and ownership**. A solid plan clarifies why extraction is needed, what is extracted, in what order, how data accuracy is verified, and how to roll back safely if a stage fails.

## 1. Problem: Extracting a Capability From a Legacy System

Suppose a retail platform runs on a large Spring Boot application managing products, pricing, orders, customers, payments, and support. Modules share a single database, and several teams query each other's tables directly. As storefront traffic grows, Catalog/Search strains the database, and product feature releases must wait for the entire application's release train.

The business wants to extract **Product Catalog and Search** into an independent service to:
- Handle heavy read loads and scale independently.
- Tune search indexes/caches for its workload.
- Let the Catalog team release changes independently.
- Establish clear ownership for product queries and search behavior.
- Offload read traffic from the legacy transactional database.

However, Catalog data currently lives inside the legacy app's database. Checkout still needs valid prices and product metadata. Support has a dashboard reading product tables. A nightly batch job updates prices. Creating Catalog Service and flipping traffic immediately risks stale reads, dropped updates, or checkout using wrong prices.

The challenge to solve is: **transferring capability ownership incrementally while the existing system keeps serving the business**.

### Current-State Diagram

~~~text
                    Storefront / Mobile
                            |
                            v
                 Legacy Commerce Application
                 +----------------------------+
                 | Catalog module             |
                 | Search query               |
                 | Order / Checkout           |
                 | Pricing                    |
                 | Support                    |
                 +-------------+--------------+
                               |
                               v
                      Shared Legacy DB
                      - products
                      - prices
                      - orders
                      - customers
                      - ...
                               ^
                               |
                    Batch jobs / Reports
~~~

### Planned Target-State Diagram

~~~text
                 Storefront / Mobile
                         |
                         v
                    API Gateway
                         |
             +-----------+-----------+
             |                       |
             v                       v
       Catalog Service        Legacy Commerce App
       Catalog DB             Order / Checkout
       Search Index                 |
       Cache                        |
             ^                      |
             |                      |
       Product Events <--- Outbox / CDC
             ^
             |
       Legacy DB (transition phase)
~~~

Initially, the legacy app remains the authoritative source; Catalog Service builds a read model from events/CDC. Once write authority transfers safely, Catalog Service becomes the owner of product data. Do not assume reads and writes must migrate at the same time.

## 2. Establish the Reason to Extract Before Designing Services

An extraction proposal must pinpoint current pain and target outcomes. Valid drivers include:

- **Release coupling:** Catalog changes must wait on full legacy app releases.
- **Scaling mismatch:** Catalog read volume vastly exceeds other capabilities.
- **Reliability boundaries:** search/indexing should degrade without halting order placement.
- **Security/data ownership:** a team requires isolated control over data or access permissions.
- **Technology fit:** search workloads need an index/engine distinct from the transactional DB.
- **Team ownership:** the Catalog team can own code through production operations.
- **Product velocity:** Catalog changes frequently and release wait costs are measurable.

Do not extract merely because:
- A module has many classes or lines of code.
- You want another box on an architecture diagram.
- A new framework is trendy.
- Each team wants its own repo without clear domain ownership.
- The database is slow, yet queries, indexes, and capacity haven't been investigated.
- You hope to fix code coupling by turning it into network calls.

### Writing a Problem Statement

Sample template:

~~~text
Current state:
  Catalog reads directly from the legacy app's shared database.
  Product read traffic is growing fast and contending with transactions.

Impact:
  p95 product queries breach SLO during peak hours.
  Catalog releases regularly wait on legacy releases.
  Scaling legacy replicas wastes money on low-load modules.

Goal:
  Extract product query/search into a capability with dedicated ownership
  and runtime, preserving checkout correctness without lost updates.

Scope:
  Product reads/search first; product write ownership transfers later
  once backfill, event propagation, and reconciliation meet exit gates.
~~~

A problem statement separates real business goals from preconceived solutions. If the bottleneck is simply a missing database index, service extraction may be the wrong remedy.

## 3. Check Whether Extraction Is Truly Necessary

Before starting, evaluate lower-cost alternatives:

1. Optimize queries, indexes, connection pools, and DB capacity.
2. Add caching or read replicas to the legacy application.
3. Run separate worker or read-profile processes from the same codebase/DB.
4. Modularize Catalog inside the legacy app behind a public interface.
5. Build a read model/search index within the existing application.
6. Extract Catalog Service as a separate runtime and data owner.

If a simpler option meets goals for a sufficient horizon, defer service extraction. If genuine release autonomy, security isolation, or independent scaling is required, the service boundary may be worth the investment.

### Decision Questions

- What share of total traffic belongs to this capability?
- Do metrics prove current scaling wastes resources or breaches SLOs?
- Are capability changes routinely blocked by shared releases?
- Do other capabilities need atomic transactions with it?
- Who will own the data post-extraction?
- Which consumers currently read the data directly?
- Can the new team operate the service and handle on-call?
- What is the 3-year TCO covering migration, runtime, and platform?
- Could modularization, caching, or read replicas solve it without extraction?

## 4. Discovery: Survey the Legacy System Before Changing Anything

Never design target boundaries solely from module names. Discover how the business runs in production, including undocumented dependencies.

### 4.1 Inventory Business Flows

Map relevant use cases:
- Creating products.
- Updating names, descriptions, attributes, and sellable statuses.
- Updating prices or promotions.
- Publishing/unpublishing products.
- Search, filtering, sorting, and pagination.
- Checkout reading product/price snapshots.
- Support looking up products.
- Batch imports/exports.
- Partner or marketplace synchronization.

For each use case, record actors, entry points, called modules/services, tables read/written, emitted events, and failure modes.

### 4.2 Build a Dependency Inventory

| Dependency | Questions to Answer | Evidence |
| --- | --- | --- |
| API callers | Who calls Catalog endpoints? | Access logs, gateway routes |
| Direct DB readers | Who queries product tables? | SQL logs, code search, DB credentials |
| Writers | Who mutates products/prices? | Repositories, jobs, admin tools |
| Batch jobs | Which jobs import/export or fix data? | Scheduler inventories |
| Event consumers | Who consumes product events? | Broker consumer groups/catalogs |
| Reports | Which dashboards query tables directly? | BI lineage, query audits |
| External systems | Which marketplaces/PIMs/vendors sync? | Integration registries |
| Caches/indexes | Which derived copies exist? | Redis, search engines, CDNs |
| Data retention | What policies apply to product data? | Data inventories/policies |
| Owners | Who is accountable? | Service catalogs/team mappings |

Pay special attention to callers bypassing official APIs: ad-hoc scripts, BI queries, cron jobs, admin UIs, export tools, and shared DB credentials.

### 4.3 Measure a Baseline

Capture pre-migration metrics:
- Request rates per endpoint/use case.
- p50/p95/p99 latencies and error rates.
- Query latency, lock waits, connection pools, and DB CPU/IO.
- Cache hit ratios and search query distributions.
- Release frequency and release waiting times.
- Counts of consumers/writers and changes requiring coordination.
- Incidents, MTTR, and data defect counts.
- Compute, DB, cache, and observability costs.
- Operational/on-call hours spent on this capability.

Never use a quiet day as a baseline for seasonal products. Choose a representative window covering peaks or campaigns.

## 5. Choosing Capability Boundaries

A capability needs clear business purpose and data ownership. For Catalog:

**In scope**
- Product identity.
- Product descriptions and attributes.
- Category/brand relationships.
- Publication status.
- Search documents and query behavior.
- Product read APIs.
- Product change events.

**Likely out of scope**
- Order line snapshots.
- Final checkout pricing if Pricing is a separate domain.
- Customer profiles.
- Inventory reservations.
- Payment transactions.
- Search analytics if owned by Data Platform.

### Distinguishing Product Data From Order Snapshots

When a customer places an order, Order must store product name, SKU, unit price, and currency at purchase time. That snapshot belongs to Order and must never mutate if Catalog later edits the product's name or price.

Catalog Service supplies current catalog data; Order retains ownership of its transaction snapshots. Never let Order query Catalog on every historical view and overwrite snapshot details.

### Signs of a Good Boundary

- Business rules can be specified and tested independently.
- One team can own changes and operations.
- Write ownership of the dataset can be transferred cleanly.
- Consumers can use APIs/events instead of internal tables.
- Consistency requirements can be explicitly defined.
- Cross-boundary calls and transactions are not overly chatty.
- Separate SLOs and failure behaviors can be defined.

If Catalog constantly needs synchronous single-transaction updates alongside Order and Inventory, re-evaluate the boundary or invariant split before extracting.

## 6. Defining Target Ownership and Source of Truth

Throughout migration, specify who holds the authoritative source at each stage:

| Stage | Product Write Owner | Product Read Source | Notes |
| --- | --- | --- | --- |
| Current state | Legacy app | Legacy DB | Catalog not yet extracted |
| Read model build | Legacy app | Legacy DB + shadow service | New service not serving live traffic |
| Read cutover | Legacy app | Catalog Service projection | Projection meets freshness SLA |
| Write transition | One designated owner | Catalog Service/legacy adapter | Never allow two independent writers |
| Complete | Catalog Service | Catalog Service | Legacy tables/paths retired |

**Never allow two systems to act as long-term sources of truth.** If both legacy and Catalog Service accept independent product updates without conflict resolution, data diverges with no clear winner.

Define explicitly:
- Write owner per phase.
- Who is authorized to mutate records.
- Stable product IDs and uniqueness rules.
- Event versions/sequences.
- Concurrent update handling.
- Write-ownership handoff procedure.
- Recovery plan if cutover fails.

## 7. Designing Target Contracts Before Splitting Code

Catalog Service must publish versioned API and event contracts.

Example API:

~~~http
GET /catalog/products/{productId}
GET /catalog/products?query=keyboard&category=accessories
GET /catalog/categories/{categoryId}
~~~

Illustrative response:

~~~json
{
  "productId": "prd-1024",
  "sku": "KB-1024",
  "name": "Mechanical Keyboard",
  "status": "PUBLISHED",
  "attributes": {
    "layout": "ANSI",
    "switchType": "linear"
  },
  "catalogVersion": 18,
  "updatedAt": "2026-11-12T03:00:00Z"
}
~~~

Contracts must specify:
- Required/optional fields and enums.
- Pagination, sorting, and filtering semantics.
- Search freshness and eventual consistency.
- Authorization/tenant visibility.
- Error codes and retry behavior.
- Cache headers and freshness.
- Rate limits, timeouts, and SLOs.
- Product versions and stale-data detection.

### Event Contracts

The legacy app can emit `ProductCreated`, `ProductUpdated`, `ProductPublished`, and `ProductUnpublished` via outbox/CDC. Example:

~~~json
{
  "eventId": "evt-901",
  "eventType": "ProductUpdated",
  "schemaVersion": 1,
  "productId": "prd-1024",
  "aggregateVersion": 18,
  "occurredAt": "2026-11-12T03:00:00Z",
  "changedFields": ["name", "attributes"]
}
~~~

Payloads can carry snapshots or references depending on consumer needs, avoiding unnecessary sensitive data. Events carry IDs, aggregate versions, and clear semantics so consumers handle duplicates and out-of-order delivery.

## 8. Introduce an Interface Seam Before Splitting the Runtime

If legacy code accesses `ProductRepository` directly from many places, first introduce a capability-owned interface.

~~~text
Before:
  Order ----> ProductRepository
  Support --> ProductRepository
  Web ------> ProductRepository
  Batch ----> ProductRepository

After:
  Order ----> CatalogQueryPort
  Support --> CatalogQueryPort
  Web ------> CatalogQueryPort
  Batch ----> CatalogAdminPort
                     |
                     v
             Legacy Catalog Module
~~~

Java example:

~~~java
public interface CatalogQueryPort {
    ProductView findById(String productId);
    ProductPage search(ProductSearchCriteria criteria);
}
~~~

Callers depend on published interfaces and DTOs, not JPA entities or internal repositories. Initially, the implementation still reads the legacy database. This is **branch by abstraction**: create the seam first, then swap implementations.

Once Catalog Service is ready, add a `RemoteCatalogAdapter` and switch via configuration/feature flags. Callers keep their domain logic intact, though they must handle new network semantics like timeouts, errors, and stale responses.

## 9. Strangler Pattern: Shifting Traffic in Thin Slices

The Strangler pattern shifts one endpoint or use case at a time from legacy to the new service.

~~~text
Initial phase:
  Client ---> Legacy App ---> Legacy Catalog

Transition phase:
  Client ---> Gateway/Facade
                  |                         |        --> Catalog Service
                  |
                  +----------> Legacy App (other capabilities)

Final phase:
  Client ---> Catalog Service
         --> Legacy App (Order, Customer, Support)
~~~

Principles:
- Migrate one clearly observable use case or endpoint at a time.
- Maintain compatible response semantics during migration.
- Never transfer write ownership before data synchronization is proven.
- Gate traffic exposure via feature flags or routing rules.
- Verify metrics before ramping percentages.
- Remove old paths only after consumers and data are reconciled.

Gateways can route traffic, but should not accumulate Catalog business logic. Any adapter/facade must have an owner and a retirement deadline.

## 10. Data Strategy: Backfill, CDC, and Outbox

This is usually the riskiest stage of extraction. Catalog Service needs initial baseline data plus every change occurring during backfill.

### 10.1 Snapshot Backfill

A job reads product records from Legacy DB and writes them into Catalog DB/search index. It needs:
- Stable keys.
- Checkpoints for resuming after failures.
- Bounded batch sizes and rate limits.
- Idempotent upserts.
- Versions/timestamps preventing older backfill rows from overwriting newer updates.
- Metrics for rows read/written/errored.
- Count and checksum reconciliation.

Never load entire large tables into memory or run a single massive transaction.

### 10.2 Change Data Capture (CDC)

CDC tails the legacy DB transaction log/change stream to capture changes occurring after the snapshot point. Specify:
- Snapshot start position/LSN/binlog offset.
- Per-aggregate event ordering.
- Schema evolution handling.
- Duplicate delivery handling.
- Connector lag and transaction-log retention.
- Delete/tombstone semantics.
- Replay capability on consumer errors.

Typical sequence:
1. Establish snapshot boundary `T0` and capture its CDC offset.
2. Start CDC so no changes after `T0` are missed.
3. Backfill snapshot data as of `T0`.
4. Replay CDC from the recorded offset using version-aware upserts.
5. Monitor lag until projection reaches near real-time.
6. Reconcile data and resolve mismatches.

Without tying the snapshot to a precise CDC offset, updates can be skipped or applied out of order.

### 10.3 Transactional Outbox

When the legacy app controls all write paths, a transactional outbox commits product updates and outbox events in one transaction:

~~~text
Legacy transaction:
  UPDATE product
  INSERT outbox_event
  COMMIT
       |
       v
Outbox relay / CDC
       |
       v
Message broker
       |
       v
Catalog projection consumer
~~~

Outbox eliminates the window where DB commits and broker publishing fails. Relays can still emit duplicates on crash before marking published; consumers must remain idempotent.

If legacy batches/scripts write directly to DB tables bypassing the app, CDC captures those mutations better than app-level outbox. Verify connector capabilities and semantics before choosing.

## 11. Avoiding Unsafe Dual-Writes

A common anti-pattern:

~~~text
Legacy App:
  1. Write Legacy DB
  2. Call Catalog API to write Catalog DB
~~~

If step 1 succeeds and step 2 times out, the databases diverge. Retries can duplicate writes or overwrite newer edits. No automatic ACID transaction spans both DBs.

Safer options:
- Keep legacy as the sole writer while Catalog consumes events/projections initially.
- Transfer write ownership cleanly to Catalog; legacy calls the new API.
- Use outbox/CDC for unidirectional sync.
- If temporary dual-write is unavoidable, enforce idempotency, versioning, reconciliation, conflict rules, and a strict sunset date.

**Never leave bidirectional dual-writes running indefinitely.** They are costly transitional states requiring explicit termination criteria.

## 12. Cutting Over Read Traffic Safely

Once backfill and CDC run stably, shift read traffic incrementally:
1. Shadow reads: legacy serves the live response while the new service receives mirrored read requests in the background without affecting clients.
2. Compare: diff critical fields/records, logging mismatches without unnecessary PII.
3. Canary: route a small percentage of traffic or a pilot tenant cohort.
4. Ramp-up: increase share as latency, errors, and data correctness pass gates.
5. Full read cutover: Catalog Service serves queries within scope.
6. Retire old reads: stop legacy callers from querying product tables directly.

Never mirror live writes or trigger side effects in the new service during shadow testing unless isolated and idempotent. Shadow traffic should strictly be read-only or isolated to test data.

### Comparing Results

Compare:
- Product IDs and SKUs.
- Publication statuses.
- Category/attribute mappings.
- Search ordering where deterministic semantics apply.
- Tenant/market visibility.
- Prices or price references if in scope.
- Pagination and counts.
- Deleted/unpublished product behavior.

Search ranking may intentionally differ under a new search engine; define business equivalence criteria rather than demanding byte-for-byte identity where behavior intentionally improves.

## 13. Transferring Write Ownership

Read cutover and write cutover are separate decisions. Before transferring writes:
- Catalog Service has complete data and healthy CDC ingestion.
- All admin UIs, batch imports, and integration writers are inventoried.
- Create/update/publish API/command contracts exist.
- Authorization and auditing are implemented.
- Versioning/optimistic locking or conflict policies are defined.
- Cutover windows and rollback strategies are ready.
- Legacy code can no longer act as an independent writer post-handoff.

One transition sequence:
1. Freeze or restrict writes briefly if business permits.
2. Drain CDC lag to zero/target.
3. Run final data reconciliation.
4. Repoint writer endpoints/admin tools to Catalog Service.
5. Record authoritative write owner and generation/epoch.
6. Monitor write success, event lag, and mismatches.
7. Revoke legacy app write privileges on old tables.
8. Reopen business flows and verify downstream consumers.

If writes cannot be paused, use a sequence/epoch fencing protocol so only one valid writer is active at any instant—never rely solely on wall-clock timing or unsynchronized feature flags.

## 14. Managing API Consumers and Direct Database Access

Before retiring legacy tables, migrate every consumer:
- Storefront/mobile.
- Checkout/Order.
- Support dashboards.
- Admin portals.
- Batch imports/exports.
- Reporting/BI.
- Marketplace integrations.
- Scheduled jobs.
- Data pipelines.

Internal consumers can adopt versioned client libraries or updated contracts. External/mobile consumers need support windows and deprecation notices.

Direct DB access is the hardest dependency to uncover. Actions:
- Inspect DB query logs/audits.
- Assign distinct database roles per application.
- Track connection identities.
- Progressively revoke read privileges on old tables after callers migrate.
- Offer temporary read-only compatibility views if necessary.
- Assign an owner and expiration date to every exception.

Never drop a table solely because a repo code search shows zero references; external batch jobs or BI queries may live outside the repository.

## 15. Schema and API Compatibility Across Coexisting Versions

During rolling deployments, old and new versions of the legacy app and Catalog Service coexist. Apply expand–migrate–contract:

**Expand**
- Add new endpoints/events/schemas.
- Retain legacy fields/routes.
- Support reading both formats where needed.

**Migrate**
- Migrate callers incrementally.
- Backfill data.
- Monitor usage and compatibility.
- Follow up on lagging clients/workers.

**Contract**
- Remove old paths only once consumer inventories and telemetry prove zero usage.
- Stop writing/reading legacy fields.
- Drop legacy schemas/tables/adapters only after rollback windows pass.

Never alter a field's meaning while keeping its name/version. Significant semantic shifts require a new contract version or event type.

## 16. Defining Consistency and Freshness

If Catalog Service serves a read model updated via CDC/events, define explicit freshness targets:
- Within how many seconds must product edits appear in search?
- Must unpublishing hide a product from the storefront nearly immediately?
- Where must checkout confirm authoritative current prices?
- Can support tolerate several seconds of lag?
- When event lag exceeds thresholds, should queries fall back to legacy?

Illustrative policy:
- Product descriptions/search: eventual consistency within a short window.
- Publication status: tighter freshness so unpublished products stop selling promptly.
- Checkout pricing: confirm from Pricing/authoritative source, never from a stale search index.
- Order snapshots: retain price/name captured at transaction time.

Fallback to legacy can be useful, provided it does not overload the shared DB if the new service is down. Enforce rate limits, caching, and explicit degraded behavior.

## 17. Handling Errors and Unknown Outcomes

Scenarios to design for:
- Catalog Service goes down while legacy stays running.
- Broker/CDC connector lags.
- Consumers receive duplicate events.
- Stale event versions arrive after newer versions.
- Backfill job aborts mid-batch.
- Search index is lost or needs rebuilding.
- Post-cutover reconciliation detects mismatches.
- Legacy app still harbors an unmigrated writer.
- Catalog DB restores from an older snapshot.

Each scenario needs an owner, metrics, runbook, and recovery procedure.

### Idempotent Projection Consumers

Consumers persist `aggregateVersion` and apply only newer events:

~~~text
if incoming.aggregateVersion <= stored.aggregateVersion:
    ignore as duplicate or stale
else:
    apply change
    store incoming.aggregateVersion
~~~

Data and version updates must commit atomically in Catalog DB. External side effects require separate outbox/work items and idempotency. Avoid cross-service clock timestamps when source-assigned versions/sequences exist.

## 18. Rollback: Accounting for New Writes

Rollback is not merely flipping a routing flag back to legacy. Assess feasibility at every stage:

| Stage | What Rollback Can Do | Risks to Manage |
| --- | --- | --- |
| Interface refactor | Switch back to local adapter | Keep behavior equivalent |
| Backfill | Stop job, resume later | Never delete source data |
| Shadow read | Disable shadow traffic | Zero write side effects |
| Canary read | Route back to legacy | Verify legacy still has fresh data and capacity |
| Full read cutover | Route back if source stayed synced | Legacy may have stopped receiving updates |
| Write ownership transfer | Reverse writer or sync back | Must not lose new writes |
| Legacy table retirement | Simple rollback impossible | Requires backups/restores and forward-fix plans |

Before transferring write ownership, verify:
- Can changes written in Catalog DB sync back to legacy?
- Can events replay to rebuild data?
- Which version/epoch holds write authority?
- Which user-confirmed updates have occurred?
- When is forward-fixing safer than rolling back?

If the new service accepted writes and legacy is out of sync, routing back to legacy serves stale data and risks data loss. Never create a fake rollback switch that discards committed writes.

## 19. SLOs and Observability During Migration

Monitor the new service, legacy app, and end-to-end user journeys:

| Metric | Meaning |
| --- | --- |
| `catalog_request_rate` | Read/write throughput |
| `catalog_latency_p95`/`p99` | API latency |
| `catalog_error_rate` | Errors by endpoint/status |
| `cdc_lag_seconds` | Sync delay from legacy |
| `projection_events_processed` | Consumer throughput |
| `projection_failures_total` | Event application errors |
| `projection_duplicate_total` | Duplicate events |
| `product_reconciliation_mismatch` | Mismatched records/fields |
| `search_index_freshness` | Search index lag |
| `legacy_product_reads` | Callers still hitting legacy paths |
| `legacy_product_writes` | Unmigrated writers |
| `cutover_traffic_ratio` | Share of traffic on new service |
| `fallback_rate` | Rate of fallbacks to legacy |
| `migration_backfill_remaining` | Remaining unmigrated records |

Avoid high-cardinality product/customer IDs in metric labels. Use access-controlled logs/traces with correlation IDs and minimal payloads for drilldowns.

### Business Metrics

- Search query success rate.
- Product detail conversion rate.
- Checkout price mismatches.
- Orders impacted by stale product visibility.
- Percentage of product updates indexed within SLA.
- Failed admin operations.
- Support tickets caused by unsynchronized data.

Catalog's SLO does not replace Checkout's SLO. If Catalog p95 looks great while Checkout charges stale prices, the migration still failed the business.

## 20. Security, Privacy, and Data Governance

Extracting a service reshapes data access boundaries:
- Catalog Service needs its own service identity and scoped read/write permissions.
- Legacy app must not retain broad admin privileges indefinitely.
- APIs require authorization by tenant/market/role.
- Event payloads must carry only needed fields.
- Secrets, certificates, and DB credentials need separate lifecycles.
- Audit who creates, edits, or publishes products.
- Exclude unnecessary sensitive payloads from logs/traces.
- Backup, retention, and deletion policies must cover Catalog DB, search indexes, caches, and event streams.
- Update incident and access-review procedures.

If Catalog includes vendor- or partner-owned data, check licensing, retention, and redistribution rights before replicating it into new stores.

## 21. Independent Build, Test, and Deployment

The new service needs:
- Explicit repo/module boundaries and owners.
- Defined build tools/wrappers, Java toolchains, and dependency versions.
- Unit, component, integration, and contract tests.
- Container images and artifact provenance.
- Dedicated CI pipelines.
- Environment-specific configs and secrets.
- Health/readiness probes.
- Resource requests/limits and autoscaling policies.
- Deployment and rollback pipelines.
- Dashboards, alerts, runbooks, and on-call coverage.

The legacy app must also be updated to:
- Emit events/outbox or support CDC.
- Call the new interface/adapter.
- Stop direct data access post-cutover.
- Run compatibility tests while both systems coexist.

Independent builds do not guarantee independent deploys. API/event contracts must stay compatible across versions and release orders.

## 22. Phased Test Plan

| Phase | Testing Focus |
| --- | --- |
| Discovery | Trace use cases, SQL/query inventory, writer inventory |
| Interface extraction | Unit/component tests preserving existing behavior |
| Contract design | Schema validation, provider/consumer contract tests |
| Backfill | Row counts, checksums, required fields, referential mapping |
| CDC | Ordering, duplicates, retries, lag, deletes/tombstones |
| Shadow read | Response and business field comparisons |
| Canary | Latency, errors, freshness, business outcomes |
| Write cutover | Idempotency, optimistic locking, writer exclusivity |
| Rollback drill | Routing, data sync, replays, consistency |
| Retirement | Zero legacy callers/writers, migration/backup checks |

Include edge cases:
- Products without categories.
- Products unpublished mid-search.
- Price changes mid-checkout.
- Duplicate `ProductUpdated` events.
- Out-of-order events.
- Records deleted during backfill.
- High CDC lag.
- Search index rebuild from historical events.
- Consumers still on legacy APIs.

Never rely on fixed `sleep` delays to assume projections synced. Poll explicit postconditions with deadlines and report exact failing records/partitions.

## 23. Responsibility Assignment

| Role | Responsibility |
| --- | --- |
| Legacy team | Map write paths, emit outbox/CDC, migrate callers, retire legacy code |
| Capability team | Design Catalog contracts, data models, service, migration consumers, operations |
| Platform team | CI/CD, secrets, service discovery, observability, brokers, deployment templates |
| Data/Analytics | Inventory BI/ETL consumers, lineage, migrate downstream read models |
| QA | Test plans, data diffs, contracts, canaries, regressions |
| SRE | SLOs, capacity, rollouts, alerts, incidents, rollback drills |
| Product owner | Scope, use-case priority, maintenance windows, business acceptance |
| Security/Data owner | Access control, data classification, audits, retention, policies |

Every activity needs one accountable owner. Confirm concrete deliverables and dates across teams—never equate "we sent a notice" with consumer readiness.

## 24. Sample Extraction Roadmap

Timelines below are illustrative. Advance phases only when exit criteria pass.

~~~text
Phase 0 — Discovery and baseline
  - Map use cases, callers, writers, data and SLO
  - Confirm capability boundary and business case

Phase 1 — Modularize the seam
  - Create Catalog public interface
  - Move callers away from direct repository access
  - Add architecture and contract tests

Phase 2 — Build the new service
  - Catalog API, DB, search index, CI/CD and observability
  - Keep legacy as the only writer

Phase 3 — Backfill and synchronize
  - Snapshot + CDC/outbox
  - Version-aware projection and reconciliation

Phase 4 — Shadow and canary reads
  - Compare results
  - Ramp traffic with freshness/error gates

Phase 5 — Transfer write ownership
  - Move admin/batch writers
  - Enforce one writer owner
  - Reconcile and monitor

Phase 6 — Retire legacy path
  - Remove direct reads/writes
  - Drop old schema only after dependency and rollback review
  - Update runbooks and service catalog
~~~

Avoid locking hard deadlines for every phase before knowing data volumes, consumer counts, and CDC behavior. Estimate after discovery, buffer for partner/batch consumers, and set explicit stop criteria.

## 25. Phase Exit Criteria

**Discovery complete**
- All major writers/readers identified.
- Baselines and problem statement documented.
- Target owners, boundaries, and risk register defined.
- Scope and success metrics approved.

**Interface extraction complete**
- Callers use public interfaces.
- Zero new dependencies on internal persistence.
- Tests verify preserved behavior.
- Local and remote adapters ready behind the seam.

**Backfill complete**
- All in-scope records processed.
- Count/checksum/field reconciliation meets thresholds.
- CDC offsets and lag tracked.
- No updates/deletes lost during backfill.

**Read cutover complete**
- Canary and full traffic meet SLOs.
- Data freshness within targets.
- Business mismatches within acceptable bounds.
- Fallback/rollback paths tested.

**Write transfer complete**
- Single authoritative writer owner enforced.
- All admin/batch/integration writers migrated.
- Zero uncontrolled dual-writes.
- Reconciliation and auditing active.

**Legacy retirement complete**
- Zero authorized readers/writers on legacy paths.
- Consumer inventory verified.
- Backup/restore and rollback dependencies addressed.
- Legacy code, roles, and schemas retired cleanly.

## 26. Common Risks and Mitigations

| Risk | Consequence | Mitigation |
| --- | --- | --- |
| Missed direct DB reader | Caller breaks after table drop | Query audits, role inventories, deprecation |
| Snapshot/CDC gap | Lost updates | Anchor snapshot boundary to CDC offset |
| Duplicate events | Repeated projections or side effects | Idempotency and aggregate versions |
| Out-of-order events | Old data overwrites newer state | Version-aware consumers |
| Divergent dual-writes | Two conflicting sources of truth | Single writer owner, outbox/CDC |
| Premature cutover | Search/reads return stale data | Shadow runs, canaries, freshness gates |
| Legacy lacks new writes | Rollback serves stale data | Data sync / forward-fix plans |
| Hidden consumers | Broken BI/batch/partner flows | Consumer inventories and telemetry |
| Backfill DB overload | Hurts live transactions | Batching, rate limits, off-peak scheduling |
| Altered search ranking | Unexpected UX/analytics shifts | Golden datasets and acceptance criteria |
| New team lacks ops readiness | Prolonged incidents | Runbooks, on-call readiness |
| Scope creep | Endless migration | Keep capability scope tight, change control |

## 27. TCO and Benefits to Measure

Extraction incurs costs:
- Domain and dependency analysis.
- Building the new service and data store.
- Backfills, CDC/outbox, brokers, and schema registries.
- API clients, contract tests, and consumer migrations.
- CI/CD, image registries, secrets, and security.
- Logs, metrics, traces, dashboards, and alerts.
- On-call, runbooks, incidents, and backups/restores.
- Dual-run operations, legacy maintenance, and cleanup.

Potential benefits:
- Shorter Catalog release wait times.
- Scaling search/reads without replicating the entire legacy app.
- Lower DB contention and better p95 latency.
- Clearer ownership.
- Smaller blast radius for search/index outages.
- Faster iteration and experimentation.

Measure before vs. after:
- Product query and checkout p95/p99.
- DB CPU/IO/connection contention.
- Cost per product query or completed checkout.
- Deployment lead time and coordinated release ratio.
- Error rates, incident counts, and MTTR.
- CDC lag, reconciliation mismatches, and fallback rates.
- On-call hours and maintenance effort.

Do not equate reduced elapsed calendar days directly with engineering hours saved. Translate into financial savings only where labor or business outcomes are demonstrably impacted.

## 28. Pre-Extraction Checklist

- [ ] Problem statement captures current impact and measurable goals.
- [ ] Legacy tuning, modularization, caching, and read replicas evaluated as alternatives.
- [ ] Capability boundaries align with business rules and ownership.
- [ ] API callers, direct DB readers/writers, batches, BI, and partners inventoried.
- [ ] Traffic, latency, error, cost, and release baselines captured.
- [ ] Data inventory, source of truth, and stable identifiers established.
- [ ] Target architecture and versioned contracts defined.
- [ ] Consistency and freshness policies defined.
- [ ] Snapshot/backfill/CDC/outbox strategy defined.
- [ ] Idempotency, versioning, retries, and reconciliation designed.
- [ ] Separate cutover plans for read and write ownership.
- [ ] Canaries, shadow comparisons, and cutover gates ready.
- [ ] Rollback/forward-fix plans account for new writes.
- [ ] CI/CD, security, SLOs, capacity, on-call, and runbooks ready.
- [ ] Owners assigned for every phase and consumer migration.
- [ ] TCO, success criteria, and stop criteria documented.
- [ ] Plan to retire legacy paths and revoke old permissions.

## 29. Practical Exercise

A legacy Spring Boot application manages products, orders, customers, and payments in one shared database. Product search drives most read traffic. Storefront, Checkout, Support dashboard, batch imports, and BI reports all read product data, with several callers hitting tables directly. The team wants to extract Product Catalog into a standalone Catalog Service with its own database and search index.

Draft an extraction plan covering:

1. Problem statement and justification; compare against at least two lower-change alternatives.
2. Current-state and phased target-architecture diagrams.
3. Bounded context, in-scope/out-of-scope boundaries, and ownership.
4. Inventory of API callers, direct DB readers/writers, batch jobs, BI, and external systems.
5. Data model and source-of-truth matrix before, during, and after cutover.
6. OpenAPI/event contracts for `ProductCreated`, `ProductUpdated`, and `ProductUnpublished`.
7. Creating an interface seam inside the legacy app before swapping in a remote adapter.
8. Snapshot + CDC/outbox backfill strategy, offset boundaries, and version-aware consumers.
9. Shadow reads, canaries, reconciliation, and traffic ramp gates.
10. Write-ownership handoff procedure, preventing dual-writes, and concurrent edit handling.
11. Rollback scenarios once Catalog Service has already accepted writes.
12. SLOs, metrics, alerts, security, and on-call readiness.
13. Roadmap with owners, deliverables, exit criteria, and a risk register.
14. TCO and success metrics to decide whether to continue or halt extraction.

### Incident Scenario to Analyze

During a 20% canary rollout:
- CDC lag climbs to 90 seconds.
- A batch import is still writing directly to the legacy DB.
- The search index displays several unpublished products.
- Catalog Service p95 is 35% faster than legacy, yet checkout detects stale displayed prices.
- The legacy team wants to roll traffic back to the monolith.

Explain:
- Should you roll back immediately? Which conditions decide?
- How do you determine whether the batch import caused missed updates?
- Can Catalog search results be used as final checkout prices?
- How should events/CDC, freshness gates, or source-of-truth rules be fixed?
- How do you ensure rolling back loses no recent updates?
- Who holds authority to decide and communicate with product/business?

### Self-Assessment Criteria

| Criterion | Evidence |
| --- | --- |
| Extraction rationale | Baselines and problem statement |
| Boundaries | Capability scope, owners, data ownership |
| Discovery | Caller/writer/dependency inventories |
| Data correctness | Snapshots/CDC/versions/reconciliation |
| Compatibility | API/event contracts and consumer migration plans |
| Migration | Phases, canaries, cutovers, and rollbacks |
| Operations | SLOs, metrics, security, on-call |
| Economics | TCO, benefits, and stop criteria |

## Conclusion

Extracting a capability from a legacy system is an incremental transfer of ownership and data flow, not just standing up another app. Start with a problem statement, baseline, and discovery; choose a clean capability boundary; introduce interfaces and contracts; build the new service; backfill and synchronize data; cut over reads and writes through explicit gates; and only then retire the legacy path.

A safe extraction always clarifies who owns the source of truth at every phase, how duplicate and out-of-order events are handled, how data is reconciled, and what happens on rollback. Success is measured by business outcomes, SLOs, release autonomy, and TCO. If those indicators fail to improve, revisit boundaries or halt expansion rather than continuing an extraction simply because an initial plan was approved.