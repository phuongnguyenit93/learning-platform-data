# Separating Data Ownership and Reducing Shared Database Access in Microservices

> **Topic:** Software Design Architecture → System Architecture → Microservices → Architecture Modernization.
>
> **Goal:** Transition from a model where multiple services read/write a shared database or schema to a model where **each bounded context holds clear ownership over its authoritative data**. The transition must occur safely through phases of inventorying, assigning owners, building interfaces, copying data, syncing changes, shifting write authority, migrating consumers, and revoking old access. This is an architectural and operational change process, not merely moving tables to another database.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why multiple microservices directly accessing the same database creates coupling across schemas, transactions, releases, security, and ownership.
2. Distinguish **shared physical database clusters**, shared databases, shared schemas, shared tables, and shared credentials; recognize coupling severity in each case.
3. Determine the authoritative owner by domain, operation, and field; distinguish data owners from service owners, database custodians, and consumers.
4. Thoroughly inventory readers, writers, jobs, reports, triggers, stored procedures, ETL/CDC pipelines, and operational tools accessing legacy data.
5. Design a database-per-service or dedicated schema-ownership target without assuming every service needs a separate database host.
6. Choose APIs, domain events, CDC, outbox, read models, or data products to replace cross-boundary SQL access.
7. Plan migrations with backfills, incremental sync, validation, shadow reads, write cutover, reconciliation, and rollbacks.
8. Avoid non-atomic dual-writes, dual authoritative writers, side-effecting event replays, and unenforced cross-database foreign keys.
9. Progressively restrict access using least privilege, database roles, audits, and runtime tests to uncover lingering consumers.
10. Manage consistency, freshness, data deletion, backups/restores, schema evolution, and incidents during coexistence.
11. Build runbooks and checklists to migrate domain by domain with controlled blast radius.

Table names, services, SQL, and thresholds in this lesson are examples. Verify against your database engine, transaction model, traffic, regulatory requirements, RTO/RPO, and organizational capability.

## 2. The Problem with Shared Databases

An early system may use a single PostgreSQL database:

~~~text
                    Shared PostgreSQL
                 ┌───────────────────────┐
                 │ customers             │
                 │ orders                │
                 │ payments              │
                 │ inventory             │
                 │ products              │
                 └───────────────────────┘
                    ▲       ▲       ▲
                    │       │       │
                 Customer  Order  Payment
                  Service Service Service
~~~

This model can work well in a monolith or early stages. Once services split, problems appear if services retain direct access to other domains' tables:

- Order Service reads and updates `customers.email`.
- Payment Service edits `orders.payment_status`.
- Reporting Worker runs direct JOINs across orders, payments, and inventory.
- A batch job adjusts inventory outside Inventory Service.
- DBAs run data-fix scripts without domain owner confirmation.
- Every service shares a single broad-privilege database account.

Service boundaries then exist only at the process and repository levels. **Data decision-making remains shared**, so a Customer schema change can break Order or Reporting without touching code in those services.

### 2.1. Common Consequences

| Issue | How it manifests | Consequence |
| --- | --- | --- |
| Schema coupling | Other services read internal columns directly | Migrations require multi-team coordination |
| Multiple writers | Multiple services update the same records | Lost updates, broken invariants |
| Release coupling | Services must deploy simultaneously | Reduced independent release capability |
| Hidden dependencies | Jobs/BI queries use undocumented tables | Migrations cause unexpected outages |
| Security overreach | Runtime credentials hold excessive permissions | Huge blast radius and leak risk |
| Transaction coupling | One transaction spans multi-domain tables | Hard to split processes and ownership |
| Data semantics drift | Consumers interpret statuses inconsistently | Inconsistent data |
| Operational contention | One service's queries degrade another service | Hard to allocate capacity and isolate root causes |
| Unclear accountability | Unclear who is permitted to mutate data | Prolonged incidents, risky corrections |

### 2.2. A Shared Physical Database Is Not Automatically Wrong

Sharing a **physical database cluster** can be an efficient operational choice if:

- Each domain has its own database/schema and role.
- Write privileges are restricted to the owner.
- Consumers use contracts instead of reading internal tables.
- Migrations and backups have clear owners.
- Appropriate capacity isolation exists.
- Sharing a cluster does not violate security or availability requirements.

What must be reduced is **data coupling and cross-domain writes**, not necessarily the count of database hosts.

## 3. Distinguishing Levels of "Shared Database"

| Model | Description | Coupling risk |
| --- | --- | --- |
| Shared cluster | Multiple databases/schemas share one physical cluster | Shared CPU, memory, I/O, maintenance, and failure domain |
| Shared database, separate schemas | Domains use separate schemas within one database | Permissions can separate, yet transaction/connection/maintenance boundaries remain shared |
| Shared schema, separate tables | Services have own tables in the same schema | Easy to create cross-relationships and grants |
| Shared tables, separate services | Multiple services read/write the same tables | High ownership coupling |
| Shared credentials | Multiple services use one account | Hard to restrict and audit access |
| Cross-domain SQL | Services query another domain's tables directly | Coupled to internal schemas and semantics |
| Shared read model | A projection designed for multiple consumers | Viable if owner, contract, and freshness are clear |
| Shared data warehouse | Domains export data for analytics | Suitable for analysis if kept off transactional write paths |

### 3.1. Database-per-Service Is an Ownership Principle

Database-per-service means each service has a **logical datastore under the control of its service/domain**, and other services do not directly access that internal storage.

It does not require:

- Every service having its own dedicated VM/database server.
- Every service using a different database engine.
- Never sharing data.
- Prohibiting a shared data warehouse.
- Every cross-domain query being a synchronous HTTP call.

What is mandatory is clarifying **who may write authoritative data, who controls the schema, and which contracts consumers use to receive data**.

### 3.2. Choosing Isolation Levels by Risk

Some domains can share a PostgreSQL cluster with separate databases. Sensitive workloads may need dedicated clusters, accounts, encryption keys, or regions. Base decisions on isolation, scaling, security, compliance, recovery, and cost.

## 4. Defining Ownership Before Moving Tables

Do not start by picking a table and copying it. Understand data semantics first.

E-commerce example:

| Data | Authoritative owner | Rationale |
| --- | --- | --- |
| Current customer profile | Customer | Verification rules, profile updates |
| Order lifecycle state | Order | Order state machine and invariants |
| Payment authorization/refund | Payment | Ledger and payment transactions |
| Inventory stock/reservations | Inventory | Reservations, releases, reconciliation |
| Product catalog | Catalog | Product content and attributes |
| Promotional selling prices | Pricing | Pricing rules and validity windows |
| Shipment/tracking | Fulfillment | Carriers and delivery states |

One table may hold data with different owners. For example, `orders` contains `customer_email`, yet that does not mean Order owns Customer's current email. That column may be a **transaction-time snapshot**.

### 4.1. Ownership by Semantics and Point in Time

Distinguish:

- `customer.email`: current email managed by Customer/Identity.
- `order.shipping_address_snapshot`: address frozen for an order at checkout, owned by Order.
- `shipment.delivery_address`: active delivery instructions managed by Fulfillment during its workflow.
- `payment.status`: authoritative payment status.
- `order.payment_state`: Order's aggregated state derived from Payment results per contract.

Two fields sharing a name or both storing an email can carry different meanings, owners, and retention rules.

### 4.2. One Domain Can Own Multiple Data Assets

The Order domain may own:

- Operational order database.
- Outbox events.
- Read model serving the Order API.
- Snapshots for auditing.
- Archives for reconciliation.

These assets have distinct lifecycles yet all require clear owners.

## 5. Inventorying All Legacy Database Access

This is often the most labor-intensive step. A single code grep is insufficient because jobs, BI, stored procedures, ad-hoc scripts, and external consumers exist.

### 5.1. Finding Readers

Record every component:

- Direct `SELECT`s from another domain's tables.
- Multi-domain `JOIN`s.
- Views/materialized views.
- Stored procedures/functions.
- Triggers invoking cross-domain logic.
- Search indexing.
- Cache warm-ups.
- Reporting/BI queries.
- CDC/ETL/ELT pipelines.
- Data science notebooks or exports.
- Admin consoles and support scripts.
- Daily/monthly/quarterly batch jobs.

### 5.2. Finding Writers

Especially critical:

- `INSERT`/`UPDATE`/`DELETE`.
- Upserts and bulk loads.
- Side-effecting stored procedures.
- Triggers mutating other tables.
- ORM cascades across relationships.
- Migration scripts.
- Scheduled jobs.
- Admin tools and manual SQL.
- External system imports.
- CDC consumers performing write-backs.
- Services using shared credentials on rarely executed code paths.

### 5.3. Inventorying Privileges and Accounts

Catalog:

- Database users/roles.
- Schema/table/sequence/function grants.
- Connection strings and secret references.
- Kubernetes/cloud service accounts.
- CI migration credentials.
- DBA/admin accounts.
- Read-only BI accounts.
- Credential rotation and ownership.

A granted privilege does not prove a service actually uses it; a query absent from traces does not prove a service never reads a table. Combine static code/config inspection, audit logs, query statistics, and runtime observation.

### 5.4. Reader/Writer Matrix

Example:

| Consumer | Dataset/table | Read/Write | Operation | Frequency | Current owner | Target |
| --- | --- | --- | --- | --- | --- | --- |
| Order Service | customers | Read | Validate customer | Every checkout | Customer | Customer API/projection |
| Order Service | orders | Write | Create/update order | High | Order | Keep in Order DB |
| Payment Service | orders | Read + Write | Update payment_status | High | Ambiguous | Payment API/event; Order updates state |
| Reporting Worker | orders/payments | Read | Revenue report | Hourly | Analytics | Curated data product |
| Support Script | customers | Write | Manual correction | Rare | Customer | Owner-controlled correction API |
| Legacy Batch | inventory | Write | Reconcile stock | Nightly | Inventory | Inventory import/reconcile interface |

Every row with an unknown owner or semantics must be logged as an **ownership gap** to resolve before cutover.

## 6. Measuring Current Dependency Levels

Risk can be assessed via:

- Number of readers/writers per table.
- Number of domains holding write access.
- Number of cross-schema JOINs.
- Number of side-effecting stored procedures/triggers.
- Share of ownerless accesses.
- Number of deploys requiring coordination when schemas change.
- Frequency of direct queries bypassing APIs/events.
- Share of consumers with clear contracts/versions.
- Access observability and auditing coverage.
- Difficulty of backfill/replay/restore.

There is no universal threshold such as "split if there are 3+ readers." A table with 20 read-only readers behind a stable contract can be lower risk than a table with 2 writers lacking clear authority.

### 6.1. Query Coupling vs. Business Coupling

A JOIN between Order and Customer reflects a data-reading need; directly querying the Customer schema is **implementation coupling**. It can be replaced by APIs or read models while preserving the business relationship.

### 6.2. Pre-Migration Baseline

Collect:

- Query volume/latency per consumer if the database supports it.
- Lock contention and transaction durations.
- Error rates and timeouts.
- Connection counts and pool usage.
- Data freshness/replication lag.
- Deploy incidents and resolution times.
- Cluster and storage costs.
- Data quality/reconciliation mismatches.

Baselines verify whether migration genuinely reduced coupling or merely added overhead.

## 7. Target Architecture: Domain-Owned Data

Reference target:

~~~text
                 API Gateway / Clients
                          │
             ┌────────────┼────────────┐
             ▼            ▼            ▼
       Customer API   Order API   Payment API
             │            │            │
             ▼            ▼            ▼
        Customer DB    Order DB    Payment DB
             │            │            │
             └─────── Event Broker ────┘
                         │
                 ┌───────┼───────────┐
                 ▼       ▼           ▼
            Notification Fulfillment Analytics
             Projection  Projection  Warehouse
~~~

Principles:

1. Each domain/service holds write authority over its authoritative state.
2. Consumers never query a producer's internal storage directly.
3. Consumers use appropriate APIs, events, CDC contracts, or read models.
4. Snapshots and projections carry their own semantics rather than posing as systems of record (SoRs).
5. Cross-domain workflows use sagas/compensation or appropriate orchestration.
6. Every data flow has an owner, security, retention, and observability.
7. Shared infrastructure may remain in use if permissions and failure boundaries fit.

### 7.1. Physical Separation Can Evolve

Initial phase:

~~~text
PostgreSQL Cluster
  ├── customer_db / customer_role
  ├── order_db / order_role
  └── payment_db / payment_role
~~~

Later, if Payment requires separate isolation or scaling, `payment_db` can move to another cluster without changing consumer contracts. **Logical ownership first, physical relocation later** usually reduces risk.

## 8. Which Mechanism Replaces Cross-Domain SQL Access?

No single mechanism fits every access pattern.

| Need | Suitable mechanism | Trade-off |
| --- | --- | --- |
| Verify current value before a decision | Owner API/gRPC | Runtime latency/availability coupling |
| React to a change that occurred | Domain event | Eventual consistency, duplicates/ordering |
| Near-real-time copy from legacy | Managed CDC | Schema coupling and pipeline operations |
| Multi-domain UI queries | Read model/API composition | Projection lag and rebuilds |
| Large historical reports | Warehouse/data product | Never use as a transactional write path |
| Low-churn reference lookups | Cache/projection | Staleness and invalidation |
| Single-domain transactions | Domain-owned DB transaction | Cannot span cross-service transactions |
| Multi-domain workflows | Saga/orchestration | Compensation and intermediate states |

### 8.1. Owner API

Order checking if a Customer is active can call Customer API:

~~~text
Order Service
   │ GET /customers/{customerId}/eligibility
   ▼
Customer Service
   │
   ▼
Customer DB
~~~

Pros: owner retains business rules and decision authority. Cons: Order depends on Customer's latency/availability on its critical path.

Define timeouts, auth scopes, rate limits, bounded retries, and fallbacks. Never blindly retry side-effecting operations.

### 8.2. Domain Events

Customer changes an address and emits `CustomerAddressChanged`. Order or Notification can update projections if their purpose is valid. Events represent business facts that occurred, rather than exposing internal table and column names.

### 8.3. CDC

Change Data Capture reads change logs from legacy DBs to sync data during migration or feed analytics. CDC is useful for replication/backfills, yet **does not create clear ownership on its own** and should not turn raw table logs into uncontrolled public business APIs.

### 8.4. Read Models

If a screen needs Customer name, Order status, and Payment summary, a projection can aggregate them. Projections have their own owner, contract, freshness SLO, and rebuild strategy. Consumers read the projection instead of JOINing internal DBs directly.

## 9. Overall Migration Process

A safe migration generally proceeds through these phases:

~~~text
Discover
   ↓
Assign ownership
   ↓
Define target contract/schema
   ↓
Create new owner storage and write path
   ↓
Backfill historical data
   ↓
Replicate ongoing changes
   ↓
Validate / shadow read / reconcile
   ↓
Cut over authoritative writes
   ↓
Move consumers to APIs/events/read models
   ↓
Revoke legacy access
   ↓
Retire old schema and update documentation
~~~

Not every step happens only once. Migrations can be partitioned by table, operation, tenant, region, or consumer group. Yet you must know precisely **who the authoritative writer is at any point in time**.

### 9.1. A Migration Needs Tracked Statuses and Owners

Example:

| Workstream | Owner | Exit condition |
| --- | --- | --- |
| Inventory readers/writers | Domain + DBA | Complete access list with evidence |
| Target schema | Owning team | Schema/constraints approved |
| Backfill | Data/platform | Record counts/checksums reconciled |
| Change replication | Producer/DBA | Lag within target and replay tests pass |
| Write cutover | Domain owner | Single authoritative writer |
| Consumer migration | Consumer teams | Zero remaining direct DB reads |
| Access removal | Security/DBA | Legacy grants revoked and verified |
| Legacy retirement | Architecture/owner | Zero dependencies, backup/retention clear |

## 10. Step 1: Identify Ownership Gaps and Cutover Scope

Before creating a new database, answer:

- Which tables belong to which domain?
- Which owner controls each create/update/delete operation?
- Which fields are snapshots, projections, or authoritative?
- Do existing transactions write to multiple domains together?
- Are there cross-domain triggers/stored procedures?
- Are there infrequently scheduled batch jobs?
- Are there external consumers or BI queries?
- When data conflicts, which source holds authority?
- Who is responsible for corrections and deletions?

**Do not move tables mechanically by service name.** Legacy tables often mix multiple bounded contexts; separate semantics and ownership before finalizing new schemas.

### 10.1. Ownership Gap Example

An `orders` table has fields:

~~~text
id
customer_id
customer_email
payment_status
inventory_reserved
order_status
shipment_tracking
~~~

Ownership can be clarified as:

- `order_status`: Order.
- `payment_status`: Payment is the source of payment truth; Order keeps a summary state updated via events/commands.
- `inventory_reserved`: Inventory owns reservations; Order keeps a reference/outcome snapshot.
- `shipment_tracking`: Fulfillment owns tracking; Order holds a UI projection.
- `customer_email`: snapshot if frozen at checkout, or dropped if merely a purposeless copy.

One table may split across multiple data assets. Columns do not have to move verbatim into a single new database.

## 11. Step 2: Design the New Schema and Invariants

Each owning service must define:

- Entities/aggregates and keys.
- Constraints and unique indexes.
- Transaction boundaries.
- State transitions.
- Retention/archival.
- Encryption/classification.
- Backup/restore and RTO/RPO.
- Migration/versioning strategy.
- Read/write APIs or events.
- Idempotency/reconciliation.

Example Order DB:

~~~sql
CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    order_status VARCHAR(32) NOT NULL,
    currency CHAR(3) NOT NULL,
    total_minor_units BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    CHECK (total_minor_units >= 0)
);
~~~

This schema is illustrative only. Business constraints such as valid statuses, currencies, and idempotency uniqueness must be fully specified by the domain.

### 11.1. Choosing Canonical IDs

When splitting databases, avoid regenerating IDs in ways that break consumer reconciliation. Keep legacy IDs or establish explicit mappings:

~~~text
legacy_customer_pk → customer_id
legacy_order_pk    → order_id
~~~

IDs must be stable, clearly scoped/tenanted, and avoid using sensitive values as public identifiers.

### 11.2. Do Not Copy Every Column Just for Compatibility

Some legacy columns:

- Are no longer used.
- Are derived values that can be recomputed.
- Are copies with incorrect semantics.
- Contain unnecessary PII.
- Exist solely for convenient JOINs.
- Represent state owned by another service.

Migration is an opportunity to separate **business data to retain** from **technical artifacts to discard**, governed by owners and retention policies.

## 12. Step 3: Build an Owner-Controlled Write Path

Before migrating consumers, establish an interface authorized to update the new data.

Example Inventory Service:

~~~text
POST /reservations
POST /reservations/{id}/release
GET  /reservations/{id}
~~~

Or appropriate command/event contracts.

The owner service enforces:

- Validation and domain invariants.
- Authorization.
- Local transactions.
- Concurrency control.
- Idempotency.
- Auditing.
- Emitting events/outbox.
- Metrics/logs/traces.

Consumers only send commands or use read interfaces. Never grant direct write access to the new DB to all legacy services, as that merely relocates shared DB coupling.

### 12.1. Anti-Corruption Layer

During transition, legacy schemas may differ from the new domain model. An adapter/anti-corruption layer maps semantics:

~~~text
Legacy order_status = "P"
          │
          ▼
Legacy Adapter
          │
          ▼
New Order State = PAYMENT_PENDING
~~~

The adapter isolates legacy column names, enums, null semantics, and quirks from the new domain. Never let every consumer interpret legacy values independently.

### 12.2. Define Contracts Before Migrating Consumers

Contracts must specify:

- Operation and version.
- Inputs/outputs, types, units, nullability.
- Authorization and tenant scope.
- Error semantics.
- Idempotency.
- Timeout/retry behavior.
- Data freshness.
- Compatibility/deprecation.
- Owner/on-call.

## 13. Step 4: Backfill Historical Data

Backfilling copies existing data from legacy storage into the new owner's storage.

### 13.1. Basic Approach

~~~text
Legacy DB
   │ consistent snapshot / bounded export
   ▼
Transform + validate
   │
   ▼
New domain DB
   │
   ▼
Counts / checksums / business reconciliation
~~~

Decisions required:

- Does the snapshot have transaction consistency?
- Are new writes occurring during export?
- Can records mutate while being copied?
- How are deletes/soft deletes handled?
- Must historical versions be preserved?
- Are partitions/batches needed to throttle load?
- Are there duplicate, orphan, or anomalous null records?
- Can backfills rerun idempotently?

### 13.2. Copying by Stable Keys

Partition by ID ranges or creation time while guarding against concurrent updates. Never assume auto-increment IDs reflect exact commit order across all systems.

### 13.3. Checkpointed Backfills

Record:

- Processed ranges/partitions.
- Source watermark or snapshot ID.
- Records read/written.
- Records rejected/quarantined.
- Checksums/aggregate totals.
- Start/end timestamps.
- Errors and retry counts.

Checkpoints must allow resuming without duplicate side effects or skipped records.

### 13.4. Versioned Transformations

If legacy status `P` maps to `PAYMENT_PENDING`, record the mapping version and rule. If transformations change mid-backfill, you may need to know which records used old vs. new logic.

### 13.5. Never Backfill by Arbitrarily Calling Business APIs Millions of Times

Bulk migrations usually require dedicated import paths with validation, rate limits, audits, and idempotency. Business APIs may trigger unwanted emails, payments, or side effects. If an API is used, it must provide an owner-approved import mode.

## 14. Step 5: Sync Ongoing Changes During Backfill

While historical data copies, records continue being created, updated, and deleted. A one-time snapshot quickly goes stale.

Approaches:

### 14.1. Log-Based CDC

~~~text
Legacy DB transaction log
       │
       ▼
CDC connector
       │ ordered changes + offsets
       ▼
Migration stream
       │ transform/dedupe
       ▼
New owner DB
~~~

CDC streams `INSERT`/`UPDATE`/`DELETE` from the old source. Understand engine semantics, transaction boundaries, primary keys, snapshot phases, log retention, offsets, and schema changes.

### 14.2. Outbox/Domain Events

If the legacy application can be modified, emit events from a transactional outbox describing business changes. This usually yields a cleaner contract than inferring intent from row-level updates.

### 14.3. Timestamp Polling

Polling by `updated_at` or sequence watermarks works in simple systems, yet risks missing changes from clock skew, precision limits, late commits, or updates that fail to bump timestamps. Use overlap windows, stable cursors, and reconciliation.

### 14.4. Dual-Read and Shadow Read

Selected requests read from both old and new sources while returning only one source to users. Compare:

- Record existence.
- Status/enum semantics.
- Amounts/units.
- Null handling.
- Versions/timestamps.
- Ordering.
- Authorization/tenant scope.

Shadow reads must create zero side effects. Avoid calling side-effecting APIs twice or exceeding load budgets.

### 14.5. CDC Is Not a Business Event

CDC shows which column changed, not necessarily **why**. For example, `status` moving from A to B might stem from cancellation, timeout reconciliation, or an admin correction. Business consumers should rely on domain events/contracts to understand semantics.

## 15. Step 6: Validate Data Before Cutover

Never cut over simply because a backfill job reported "success." Validate across multiple layers:

| Check | Example | Catches |
| --- | --- | --- |
| Record counts | Counts by tenant/status/date | Missing or extra records |
| Key coverage | Source IDs exist in target | Skipped keys |
| Checksums | Hashes by partition/record | Corrupt payloads |
| Aggregates | Sum of amounts, quantities, balances | Transformation bugs |
| State distribution | Counts by enum/status | Mapping errors |
| Referential checks | Reference IDs exist per contract | Orphan references |
| Freshness | Lag from source commit to target apply | Slow synchronization |
| Sample validation | Cross-check representative business records | Semantic errors |
| Concurrency tests | Concurrent updates/retries | Lost updates/races |
| Access tests | Consumers using new roles | Missing/excess permissions |

### 15.1. Record Counts Alone Are Insufficient

Both tables may hold 1 million rows while amounts or statuses are completely wrong. Reconcile business invariants and partitioned aggregates.

### 15.2. Checksums Need Semantics

Whole-row hashes can diverge due to timezones, JSON key ordering, numeric formatting, or generated columns. Canonicalize before hashing and specify which fields are checked.

### 15.3. Checking Consistency While the Source Still Writes

If the source mutates during reconciliation, counts/aggregates can temporarily drift. Use snapshots/watermarks and establish sync points for fair comparison.

### 15.4. Mismatches Need Thresholds and Owners

Every mismatch type needs severity, a quarantine/retry/correction path, and an accountable decision-maker. Never patch the authoritative source just to force numbers to match.

## 16. Step 7: Transferring Write Authority (Write Cutover)

This is the most sensitive step because it decides **who holds authority to mutate state**.

A simple cutover:

~~~text
Before:
  Order Service ───────► Legacy shared orders table
  Payment Service ────► Legacy shared orders table

After:
  Order Service ───────► Order DB (authoritative)
  Payment Service ─────► Payment API/event
  Order state changes ─► Order-owned write path
~~~

### 16.1. Single-Writer Principle

At any given moment, an operation/state must have one designated authoritative writer. If legacy and the new service both accept writes without coordination, you risk:

- Lost updates.
- Last-write-wins overwriting newer states.
- Inconsistent sequences/versions.
- Out-of-order events.
- Reconciliation unable to determine which copy is right.

### 16.2. Choosing a Cutover Strategy

- **Big bang:** switch all traffic at once; simpler post-cutover state yet large blast radius.
- **Canary by tenant/key/region:** migrate an identifiable slice; requires partitioning and preventing split writes for one entity.
- **Operation-by-operation:** migrate commands/routes individually, e.g., creates first, updates second; requires compatibility and clear state ownership.
- **Strangler routing:** gateway/router directs operations between legacy and owner service during coexistence.
- **Read cutover first, write cutover later:** useful with shadow/compare reads; does not eliminate write races alone.

Choices depend on partitionability, consistency, and rollback needs. Traffic-percentage canaries are not always safe: the same order/customer could be written via two different paths.

### 16.3. Brief Write Freeze

Some systems can pause writes briefly to drain deltas and switch writers. Suitable when brief downtime is acceptable and requests can buffer. Measure duration, notify stakeholders, prepare queues/replays, and maintain a runbook.

### 16.4. Fencing and Versioning

If the legacy writer could still run, block it from writing once authority transfers:

- Revoke database grants.
- Disable old code paths/feature flags.
- Rotate credentials.
- Use write versions/fencing tokens.
- Enforce routing policies.
- Audit to confirm zero remaining writes.

Changing config in one service while forgetting a batch job with its own credentials breaks the single-writer guarantee.

## 17. Why Dual-Write Is Usually Dangerous

A naive implementation:

~~~java
legacyRepository.save(order);
newRepository.save(order);
~~~

If the first succeeds and the second fails, the two stores diverge. If retried, duplicates occur. Independent DB commits have no cross-system atomicity.

### 17.1. When Dual-Write Might Be Acceptable

Only with explicit safeguards:

- One authoritative write and asynchronous replication.
- Transactional outbox/CDC.
- Idempotent consumers and reconciliation.
- Versioning/ordering.
- Monitoring lag and DLQs.
- A sunset plan for the secondary path.
- Never letting both sides decide state independently.

### 17.2. Shadow Writes

Trial writes to the new DB in staging/canary must never serve as authoritative state. Ensure zero external side effects (payments, emails, business events) and clean up trial data safely.

### 17.3. Never Default to "Last Write Wins"

If two writers update Order state differently, a newer timestamp is not necessarily the valid business decision. Enforce domain owners, versions/optimistic locking, or state transition rules.

## 18. Step 8: Migrating Consumers Off Direct SQL

Once the write owner is stable, migrate readers.

### 18.1. Migrating Consumers to Owner APIs

Fits when current values or business validation are needed. APIs need pagination, filtering, auth, rate limits, and latency budgets when consumers query many records.

Never create one endpoint dumping the entire database schema for all consumers; design operations around business needs.

### 18.2. Migrating to Domain Events

Fits when consumers react to changes, build projections, or run async workflows. Requires schema versions, ordering/idempotency, and lag SLOs.

### 18.3. Building Shared Read Models for Multi-Consumer Needs

An admin screen needing JOINs across domains can use a BFF/query service/materialized view. The read model's owner manages transformations, freshness, and rebuilds. Never let a read model become a new shared write path.

### 18.4. Analytics via Warehouses/Data Products

BI needs heavy queries, historical joins, and aggregates. Never force owner APIs to serve ad-hoc analytics straight off OLTP databases. Export/CDC into a warehouse with lineage, classification, and access controls.

### 18.5. Temporary Legacy Access Cases

A compatibility view or read replica may remain during migration, provided it has:

- An owner and consumer list.
- Read-only grants.
- Purpose and expiration date.
- Access dashboards.
- A replacement plan.
- Revocation criteria.

"Temporary" without an end date usually becomes permanent coupling.

## 19. Foreign Keys and Referential Integrity After Splitting

In a shared DB, the `Order` table might hold a direct FK to `Customer`. After splitting:

~~~text
Order DB                   Customer DB
---------                  -----------
orders.customer_id  ─────► customers.id
~~~

Two independent databases can no longer enforce physical cross-DB foreign keys directly.

### 19.1. Reference IDs

Order stores `customer_id` as a reference. At order creation, Order validates via Customer API or receives a trusted contracted command/event.

### 19.2. Deletion Semantics

If a Customer is deleted, how are historical Orders handled? Options include:

- Pseudonymizing snapshots.
- Retaining reference tombstones.
- Retaining required records per legal obligations.
- Blocking new transactions.
- Preserving order history integrity.

Decisions belong to business/privacy policies; never cascade-delete blindly across databases.

### 19.3. Reconciliation

Periodically check reference IDs, orphan references, and anomalous states. Checking does not mean every service must make per-row API calls on every read path.

## 20. Cross-Domain Transactions and Sagas

Previously, a single SQL transaction might run:

~~~sql
BEGIN;
UPDATE inventory SET quantity = quantity - 1 WHERE sku = 'SKU-1';
INSERT INTO orders (...);
INSERT INTO payments (...);
COMMIT;
~~~

Once split into Inventory, Order, and Payment databases, no local transaction spans them all. Design a workflow instead.

### 20.1. Illustrative Saga

~~~text
1. Order created in PENDING state
2. Inventory reserves stock
3. Payment authorizes charge
4. Order confirms
5. Fulfillment accepts shipment
~~~

If Payment fails, Order asks Inventory to release the reservation. If a timeout leaves payment uncertain, enter `UNKNOWN`/`PENDING` and reconcile—never assume failure automatically.

### 20.2. Compensation

Compensation executes a neutralizing business action:

- Release reservation.
- Void authorization.
- Cancel pending order.
- Issue a refund rather than deleting a captured payment.

Not every side effect is reversible. Sent emails, dispatched shipments, or settled funds require dedicated handling.

### 20.3. Idempotency

Every command carries a business-scoped idempotency key durably persisted by the owner. When callers time out and retry against another instance, the owner recognizes the already-processed request.

### 20.4. Outbox/Inbox

Outbox ensures state updates and event records commit in one DB transaction. Inbox/dedup stops consumers from applying side effects twice. Both require unique keys, retries, and observability.

## 21. Schema Changes During Coexistence

During migration, legacy and new services may run simultaneously. Prevent one service from reading an old field after the owner changed its semantics.

### 21.1. Expand–Migrate–Contract

1. **Expand:** add new schemas/APIs/events while still supporting legacy consumers.
2. **Deploy compatibility:** adapters or consumers understand both formats.
3. **Backfill:** migrate historical data.
4. **Dual observe:** shadow read/compare and watch mismatches.
5. **Cut over:** shift reads/writes per plan.
6. **Deprecate:** announce deprecation and monitor remaining direct accesses.
7. **Contract:** remove old schemas/fields once zero consumers remain.
8. **Revoke:** revoke credentials/grants and verify.

### 21.2. Never Change Semantics While Keeping the Same Field Name

For example, `status` previously meant "request received" and post-migration means "settled." Schemas still parse while business data breaks. Versioning requires explicit semantics, not just names and types.

### 21.3. Old Consumers and Replays

Old events may replay months later. New consumers must handle historical schema versions and semantics, or have a dedicated migration/reprocessing plan.

## 22. Security: Reducing Access via Least Privilege

Separating ownership while letting every service share an admin credential provides no security boundary.

### 22.1. Per-Service Database Roles

PostgreSQL example:

~~~sql
CREATE ROLE order_app LOGIN;
GRANT CONNECT ON DATABASE order_db TO order_app;
GRANT USAGE ON SCHEMA order TO order_app;
GRANT SELECT, INSERT, UPDATE ON TABLE order.orders TO order_app;
GRANT USAGE, SELECT ON SEQUENCE order.order_id_seq TO order_app;
~~~

This is illustrative; real privileges must match minimal required operations. Omit `DELETE` if unnecessary, never grant schema ownership to runtime roles, and check privileges on functions/views/sequences.

### 22.2. Read-Only Migration Window

A consumer may receive temporary read access during transition, provided:

- Dedicated, non-shared role.
- Scoped by schema/table.
- Explicit expiration/owner.
- Access auditing.
- Zero write permissions.
- Query monitoring to confirm usage stops.
- Revocation post-cutover.

### 22.3. Break-Glass Access

DBAs/admins may need emergency access. Break-glass accounts require approval/audits, time limits, justification, and post-use review. Never use them for application runtime.

### 22.4. Secret Management

Each service gets its own identity/secrets. When shifting DB endpoints, avoid hardcoding passwords in repositories or copying admin credentials across workloads. Plan rotation/revocation of old credentials.

## 23. Observability for the Migration Process

Migrations can run for weeks. Maintain dedicated dashboards:

| Group | Metric | Meaning |
| --- | --- | --- |
| Backfill | Records scanned/copied/rejected | Progress and quality |
| CDC | Source offset, replication lag, errors | Delta synchronization |
| Validation | Count/checksum/aggregate mismatches | Data correctness |
| Shadow reads | Mismatch ratio by field/operation | Old vs. new divergence |
| Write paths | Writes by owner/legacy | Who is actually writing |
| Consumer migration | Direct DB query count | Coupling reduction |
| Security | Grants, principals, denied attempts | Remaining access paths |
| Application | Latency, errors, SLO burn | User impact |
| Database | CPU, IOPS, locks, connections | Load from copying/dual observation |
| Recovery | Replay/DLQ/reconciliation backlog | Ability to handle discrepancies |

### 23.1. Correlation

Every migration record/operation needs a migration run ID, batch ID, source key, target key, source version/watermark, and status. Avoid logging raw PII.

### 23.2. Alerting

Alert when:

- CDC lag exceeds thresholds.
- Outbox age rises.
- Backfills stall.
- Mismatch rates rise.
- Legacy writes appear after write cutover.
- Consumers access deprecated tables.
- New DB saturates or connections fail.
- Application SLOs degrade post-cutover.
- Data deletion/retention workflows stall.

### 23.3. Measuring Remaining Direct Access

Query audits/stats reveal table accesses, yet connection identities must map back to services/owners. Shared accounts obscure this, so separate roles early.

## 24. Example Migration Scenario: Splitting Order Service Off a Shared Database

### 24.1. Current State

~~~text
Shared DB
  ├── customers
  ├── orders
  ├── order_lines
  ├── payments
  └── inventory

Order Service:
  - writes orders/order_lines
  - reads customers
  - reads payments
  - updates inventory.reserved
Reporting:
  - JOINs all 5 tables
Payment Service:
  - writes payments
  - updates orders.payment_status
~~~

Problem: Payment writes Order state; Order writes Inventory; Reporting depends on DDL across all domains.

### 24.2. Target Ownership

~~~text
Customer DB: customers
Order DB: orders, order_lines, order snapshots
Payment DB: payment transactions/refunds
Inventory DB: stock/reservations

Order Service owns order lifecycle
Payment Service owns payment lifecycle
Inventory Service owns stock/reservation lifecycle
Customer Service owns current customer profile
Analytics owns reporting projections
~~~

### 24.3. New Flow

~~~text
Checkout
   │
   ▼
Order Service ──► Inventory.reserve()
   │
   ├────────────► Payment.authorize()
   │
   ▼
Order DB + Outbox
   │
   ▼
Order events ──► Fulfillment / Notification / Analytics
~~~

Order no longer directly updates inventory/payment tables. Payment publishes results per contract; Order handles its own state transitions.

### 24.4. Migration Phases

1. Inventory readers/writers and stored procedures.
2. Create Order DB/schema, roles, and migrations.
3. Expose Order-owned APIs/events.
4. Backfill `orders`/`order_lines` and snapshots.
5. CDC or outbox sync for ongoing changes.
6. Shadow reads and reconciliation.
7. Switch Order writes to Order DB.
8. Move Payment off direct `UPDATE orders.payment_status` to APIs/events.
9. Move Reporting to curated warehouse datasets.
10. Revoke old grants and retire legacy tables after observation.

### 24.5. Completion Criteria

- Single authoritative writer for Order state.
- Zero remaining consumers directly accessing Order tables.
- API/event contracts have owners/versions.
- Reconciliation mismatches within approved thresholds.
- Backups/restores and RTO/RPO verified.
- User SLOs within budget.
- Rollback window closed via evidenced decision.
- Legacy schemas/roles safely revoked.

## 25. Detailed Cutover Strategies

### 25.1. Cutover by Tenant

Shift one tenant to the new owner DB while other tenants remain on legacy. Requires consistent tenant routing, tenant migration states, and ensuring no tenant has writers on both sides.

Fits when data partitions cleanly by tenant and traffic can be isolated. Watch out for cross-tenant reports, shared entities, and quotas.

### 25.2. Cutover by ID Range

Shift certain customer/order ID ranges. All operations must route consistently by the same mapping; cross-range references must be handled. Avoid ID-range cutover if business operations frequently span entities across ranges.

### 25.3. Cutover by Operation

For example, shift `GET` reads first while `POST` remains legacy; later shift `POST`. Safe only if read/write semantics and replication prevent stale reads from corrupting decisions.

### 25.4. Cutover by Domain

Migrate the entire Inventory domain and all related consumers. Cleaner boundary, yet may require broad coordination.

### 25.5. Choosing an Approach

Evaluate:

- Can it partition consistently?
- Are there many cross-domain transactions?
- Can routing roll back without creating two writers?
- Acceptable downtime window?
- Data volume and CDC lag?
- Which consumers cannot upgrade quickly?
- Are there non-idempotent side effects?
- Observability and orchestration capacity?

## 26. Rollback: Must Be Designed Before Cutover

A common mistake is assuming "if something breaks, point the connection string back to the old DB." Once the new DB accepts writes, the old DB goes stale; blind rollback loses data.

### 26.1. Rollback Before Write Cutover

If write authority has not moved, you can typically halt migration, keep legacy authoritative, and clean up new data per plan.

### 26.2. Rollback After Write Cutover

Requires a pre-designed option:

- New DB replays/replicates changes back to legacy under control.
- Write freeze and delta reconciliation before switching back.
- Reverse CDC with clear semantics and a single writer.
- Forward-fix instead of rolling back the data plane.
- Compensation/reconciliation if external side effects occurred.

**Never assume reverse replication is simply symmetrical to forward migration.** Schemas and semantics may differ.

### 26.3. Rollback Decision Gate

Define upfront:

- SLO/error thresholds.
- Mismatch thresholds.
- Data-loss tolerance/RPO.
- Authorized decision-makers.
- Whether still inside the rollback window.
- Writes that already occurred and sync direction.
- External side effects already emitted.
- Stop/resume conditions for migration.

### 26.4. Data Recovery

If divergence occurs, preserve snapshots/logs, determine the authoritative source per record/operation, and reconcile. Never overwrite one side wholesale assuming "the new database is probably right."

## 27. Pitfalls of CDC and Replication

CDC is powerful yet requires careful management:

- Insufficient log retention causing connectors to lose offsets.
- Races between initial snapshots and streaming phases.
- Schema changes breaking connectors.
- Transaction ordering and partitioning.
- Delete/tombstone semantics.
- Large transactions or DDL.
- Duplicate delivery and consumer replays.
- Copying PII into out-of-scope systems.
- Over-privileged CDC accounts.
- Downstream backpressure.
- Recovery after connector outages.

### 27.1. Never Assume Exactly-Once

Many pipelines provide at-least-once or engine-specific guarantees. Consumers need deduplication/idempotency and offset management. Document real connector and broker guarantees in migration designs.

### 27.2. Row-Level CDC Does Not Replace Business Events

If consumers need to know "Payment was captured," do not rely on reading `payments.status` from CDC without contract semantics. Domain events are usually far more suitable.

### 27.3. Do Not Extend CDC Forever to Mimic a Shared DB

CDC helps migrations and analytics, yet if every service subscribes directly to each other's table changes, coupling merely shifts from SQL to row-level schemas. Establish domain contracts and owners.

## 28. Reducing Cross-Service Reads Without Slowing Down the UI

A frequent question: without direct JOINs, how do we render screens showing Order, Customer, and Payment?

### 28.1. API Composition

A BFF/query service calls owner APIs and merges results. Fits when fan-out is small, latency budgets suffice, and fresh data is needed.

Risks: multi-service request dependency, partial failures, and N+1 queries. Use parallelism, deadlines, caching, and graceful degradation.

### 28.2. Materialized Read Models

Consumers subscribe to events and update projections:

~~~text
CustomerUpdated ──┐
OrderUpdated ─────┼──► CustomerOrderView
PaymentUpdated ───┘
~~~

UI queries read a screen-optimized model. The projection owner manages lag/freshness, rebuilds, and correctness. Never use it to update authoritative Order/Payment state.

### 28.3. CQRS

Commands hit domain owners; queries can use read models. CQRS optimizes read workloads yet adds eventual consistency and projection lifecycles. Use it when read/write needs diverge meaningfully, not just to multiply components.

### 28.4. Caching

Caches lower latency yet are not authoritative sources. Enforce TTLs, invalidation, versioning, tenant isolation, and fallbacks. On cache misses, prevent stampedes that overload the owner DB.

## 29. Reducing Shared Database Access via Security Boundaries

Once consumers move to contracts, revoke legacy access. Otherwise SQL paths remain open and tend to get reused.

### 29.1. Dedicated Database Principals

Each service uses its own credentials/roles. Avoid a single `app_user` with full-schema permissions. Separate runtime roles from migration/admin roles.

### 29.2. Permission Audits

- List roles/grants.
- Map credentials to workloads.
- Inspect active sessions/query history.
- Classify privileges to keep.
- Revoke obsolete grants.
- Monitor denied attempts post-cutover.

### 29.3. Revoke Consumer by Consumer

Do not revoke everything at once if valid legacy paths remain. Roll out revocations per owner/consumer, watch for errors, and keep time-bounded restoration procedures if hidden dependencies surface.

### 29.4. Credential Rotation

When retiring shared credentials, rotate secrets and update workloads. Remove old secrets from runtimes, CI, vaults, and scripts once verified unused.

## 30. Stored Procedures, Triggers, and Views

Database logic often hides dependencies.

### 30.1. Stored Procedures

A procedure may read multi-domain tables, mutate state, and export data externally. You must:

- Inventory dependencies.
- Identify business owners.
- Identify callers/services.
- Check transaction boundaries.
- Move logic into owner services if needed.
- Keep temporary procedure adapters if migration requires them.

### 30.2. Triggers

Triggers updating other tables automatically when a row changes can break the single-writer model even when app code never touches them. Inspect trigger definitions and side effects before cutover.

### 30.3. Views/Materialized Views

Cross-schema views can still constitute direct schema coupling. Replace them with read models/data products or maintain contracted, owned views during transition.

### 30.4. Do Not Port Stored Procedures by Copying SQL Line by Line

Understand semantics, transactions, locking, isolation, and error behavior. A procedure may enforce a business invariant that belongs in the domain layer.

## 31. Batch Jobs, BI, and Out-of-Band Consumers

Service maps built from HTTP traces miss many readers.

Example:

~~~text
Legacy DB
  ├── Order API
  ├── Nightly Billing Job
  ├── Finance BI Dashboard
  ├── CSV export for partner
  ├── Data Science notebook
  └── Support repair script
~~~

Migration might keep Order API running smoothly while breaking Finance reports at month-end close.

### 31.1. Job Inventory

Record owners, schedules, queries, datasets, purposes, outputs, failure alerts, and retention. Monthly/quarterly jobs require at least one confirmation cycle or source/config evidence.

### 31.2. BI Consumers

Route data to warehouses/curated datasets with explicit semantic definitions. Never grant dozens of analysts direct access to OLTP owner databases.

### 31.3. External Partners

API/file exports may be public or contractual commitments. Enforce versioning, deprecation notices, security, data minimization, and downstream checks before schema changes.

## 32. Managing Sensitive Data During Migration

Copying data can expand PII exposure if new schemas pull unnecessary fields.

Enforce:

- Dataset/field-level data classification.
- Purpose and legal basis where applicable.
- Least privilege for migration accounts.
- Encryption in transit/at rest.
- Secured temporary files/staging.
- Masking/pseudonymization in non-production.
- Audits of exports and data movements.
- Retention limits on temporary snapshots.
- Deletion/backup policies.
- Never log raw secrets/PII.

### 32.1. Access to Copy Does Not Equal Permission to Use

A consumer authorized to read Customer IDs for order linkage is not automatically authorized to read emails/phones. Migrations must never widen data access beyond owner/security-approved purposes.

### 32.2. Data Residency

If a new domain lives in a different region, verify whether data is permitted to move, back up, and replicate there. Physical migration can cross regulatory boundaries.

## 33. Capacity, Performance, and Cost

Splitting databases reduces contention yet adds overhead:

- More connection pools.
- More backups/snapshots.
- More replication pipelines.
- More DB instances or schema resources.
- Event broker throughput and storage.
- Read-model/warehouse compute.
- Cross-zone/network traffic.
- Observability storage/cardinality.

### 33.1. Measure Before and After

| Metric | Shared DB baseline | Post-migration target |
| --- | --- | --- |
| Query latency by domain | Measure p50/p95/p99 | Compare equivalently |
| Lock contention | By table/transaction | By owner store |
| Connection usage | By principal/service | By DB/role |
| Schema deployment coupling | Coordinated consumers count | Contract migrations count |
| Data lag | Baseline if replicas exist | Event/CDC freshness |
| Incident blast radius | Impacted domains count | New partitioning |
| Cost | Cluster/storage/ops | Total DB + broker + projections |
| Operational toil | Manual jobs/grants | Migration/reconciliation toil |

### 33.2. Do Not Physically Scale Out Too Early

A shared cluster with separate databases/schemas/roles can satisfy initial isolation. Establish logical ownership and eliminate direct accesses first, then split clusters when clear scaling, security, or failure-domain reasons emerge.

### 33.3. Connection Storms

If 30 replicas of each microservice open 50-connection pools, potential connections reach 1,500. Budget pools across total replicas, use proxies/poolers, and size DB capacity. Splitting databases does not automatically eliminate connection limits.

## 34. Runbook: Detecting Consumers Still Accessing the Old DB

**Step 1 — Identify the principal:** query/audit logs show which user/role is accessing.

**Step 2 — Map to workload:** secret references, deployments, CI jobs, or batch owners.

**Step 3 — Identify access type:** read, write, stored procedure, view, trigger, or migration tool.

**Step 4 — Confirm purpose:** business use, analytics, support, batch, or ownerless access.

**Step 5 — Find replacement:** API, event, projection, warehouse, or owner-operated correction tool.

**Step 6 — Migrate and observe:** shadow compare, contract tests, SLOs, and data correctness.

**Step 7 — Revoke grants:** per specific consumer after owner sign-off.

**Step 8 — Monitor denied attempts:** distinguish missed dependencies from credential misuse.

**Step 9 — Update inventory:** consumer, owner, contract, and expiration.

Never revoke a shared role before identifying every dependent workload; separate principals first so revocation is surgical.

## 35. Runbook: Divergence Between New Source and Legacy

1. Pause/cap cutover per decision gates if mismatches harm correctness.
2. Identify operation, record key, tenant, and source watermark.
3. Identify who was the authoritative writer when the record changed.
4. Collect transaction/audit logs, CDC offsets, outbox IDs, and versions.
5. Classify mismatches: missing records, duplicates, stale data, wrong transforms, concurrent updates, or deletions.
6. Never blindly overwrite; the owner decides the right record by business semantics.
7. Reconcile via tested correction commands, replays, or backfills.
8. Verify downstream projections and business invariants.
9. Restore traffic once SLIs and mismatches return within thresholds.
10. Document root cause, scope, action owners, and update migration safeguards.

## 36. Runbook: Cutover Causes Application Errors

**Symptom:** error rates spike after shifting Order to the new DB.

1. Check user-facing SLIs and scope by region/tenant/version.
2. Check DB connections/auth/permissions.
3. Check schema migrations and data mappings.
4. Inspect latency, locks, indexes, and pool saturation.
5. Check API/event contracts and serialization.
6. Verify read-after-write and consistency behavior.
7. Check whether routing allowed mixed writers.
8. Decide rollback vs. forward-fix based on data state.
9. If rolling back, sync/reconcile writes that occurred.
10. Check for duplicate/missing side effects, queue backlogs, and audits.

Never switch connection strings back to the old DB before knowing which writes the new DB already accepted.

## 37. Migration via the Strangler Pattern

Strangler pattern enables incremental replacement of legacy features:

~~~text
                    Router / Gateway
                     │           │
            legacy operations   migrated operations
                     │           │
                     ▼           ▼
                Legacy App   New Owner Service
                     │           │
                Legacy DB    New Domain DB
                     │           │
                     └─ controlled replication
~~~

### 37.1. Phases

1. Place a routing boundary in front of legacy code.
2. Pick a clearly scoped operation.
3. Build the owner service and target schema.
4. Backfill/sync data.
5. Run shadow reads and verify.
6. Shift the operation to the new service.
7. Keep adapters for legacy clients during deprecation.
8. Migrate consumers and retire legacy code/tables.

### 37.2. One Operation at a Time

For example, split `GET /orders/{id}` first to read from Order DB while writes remain legacy. Safe only when data sync and freshness are controlled. Then move creates/updates with a single-writer cutover.

### 37.3. Keep Business Logic Out of the Router

Gateways/routers should route by operation/tenant/version; domain validation and data ownership stay in owner services. If the router starts mutating Order/Payment data, ownership fragments again.

## 38. Testing Migration

### 38.1. Unit/Domain Tests

- Owner invariants.
- State transitions.
- Legacy-to-new mappings.
- Idempotency/version handling.
- Authorization decisions.

### 38.2. Migration Tests

- Snapshot consistency.
- Backfill resume/checkpoints.
- CDC offsets/replays.
- Deletes/tombstones.
- Schema evolution.
- Count/checksum/aggregate reconciliation.
- Large datasets and throttling.

### 38.3. Integration Tests

- New service DB grants.
- API/event contracts.
- Outbox/inbox.
- Read-model updates.
- Cross-service workflows and compensation.
- Legacy adapters.

### 38.4. Cutover Rehearsal

In a representative environment:

1. Run backfill.
2. Run incremental sync.
3. Simulate continuous traffic and writes.
4. Run shadow comparisons.
5. Execute cutover.
6. Verify user SLIs and data invariants.
7. Execute rollback rehearsal.
8. Measure timings and record discrepancies.

### 38.5. Production Verification

- Canary/limited tenant.
- Error rates and p95/p99.
- CDC/outbox lag.
- Mismatch rates.
- Legacy writes.
- Permission denied errors.
- DB saturation.
- Reconciliation and business outcomes.

Never treat migration tests on dozens of rows as sufficient proof for billions of rows or high-concurrency transactions.

## 39. Example SQL Queries to Inventory Privileges and Schemas

The queries below are suggestions for PostgreSQL; catalogs/permissions differ in MySQL, SQL Server, Oracle, and managed databases.

### 39.1. List Business Tables

~~~sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_type = 'BASE TABLE'
  AND table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name;
~~~

### 39.2. List Columns

~~~sql
SELECT table_schema, table_name, column_name,
       data_type, is_nullable
FROM information_schema.columns
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name, ordinal_position;
~~~

### 39.3. List Table Privileges

~~~sql
SELECT grantee, table_schema, table_name,
       privilege_type
FROM information_schema.role_table_grants
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name, grantee, privilege_type;
~~~

### 39.4. Foreign Key Relationships

~~~sql
SELECT
    tc.table_schema,
    tc.table_name,
    kcu.column_name,
    ccu.table_schema AS foreign_table_schema,
    ccu.table_name AS foreign_table_name,
    ccu.column_name AS foreign_column_name
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu
  ON tc.constraint_name = kcu.constraint_name
 AND tc.table_schema = kcu.table_schema
JOIN information_schema.constraint_column_usage ccu
  ON ccu.constraint_name = tc.constraint_name
 AND ccu.constraint_schema = tc.table_schema
WHERE tc.constraint_type = 'FOREIGN KEY';
~~~

These queries aid structural and privilege inventorying, yet **do not identify business owners or actual consumers**. Cross-check source code, credentials, query logs, jobs, and confirmations from domain owners.

## 40. Java Example: Owner API Replacing Direct Repository Access

### 40.1. Before Separation

~~~java
public final class OrderService {
    private final JdbcTemplate jdbc;

    public Customer loadCustomer(String customerId) {
        return jdbc.queryForObject(
            "select id, email, status from customers where id = ?",
            customerRowMapper,
            customerId
        );
    }
}
~~~

Order Service directly depends on Customer's table and semantics.

### 40.2. After Separation

~~~java
public interface CustomerEligibilityPort {
    CustomerEligibility getEligibility(String customerId);
}

public final class OrderService {
    private final CustomerEligibilityPort customers;

    public OrderService(CustomerEligibilityPort customers) {
        this.customers = customers;
    }

    public void validateCheckout(String customerId) {
        CustomerEligibility eligibility =
            customers.getEligibility(customerId);

        if (!eligibility.canPlaceOrder()) {
            throw new CheckoutNotAllowedException();
        }
    }
}
~~~

Adapters implement the port via an HTTP/gRPC client or suitable local projection. The service no longer knows Customer's DB schema.

### 40.3. Contracts Must Stay Stable

`CustomerEligibility` should express the business capability Order needs, not return the entire Customer entity with every field. Include timeouts, authorization, versioning, and adapter tests.

## 41. Java Example: Consumer Handling Events Idempotently

~~~java
public final class PaymentAuthorizedHandler {
    private final ProcessedEventRepository processed;
    private final OrderRepository orders;

    public void handle(PaymentAuthorized event) {
        if (processed.exists(event.eventId())) {
            return;
        }

        orders.markPaymentAuthorized(
            event.orderId(),
            event.paymentId(),
            event.aggregateVersion()
        );

        processed.record(event.eventId());
    }
}
~~~

This snippet is illustrative. In a real implementation, the dedup check, Order update, and processed-event insert must happen in **one local transaction** or an equivalent-semantics protocol. Recording processed before updating Order risks skipping events on crash; updating Order before recording processed risks re-applying duplicates.

Add unique constraints, optimistic versioning, and retry policies to handle races among multiple consumers.

## 42. Data Ownership and Analytics

Not every cross-domain query must become a synchronous API.

~~~text
Customer SoR ──events/CDC──┐
Order SoR ─────events/CDC──┼──► Analytics Warehouse
Payment SoR ───events/CDC──┤
Inventory SoR ─events/CDC──┘
~~~

Analytics/Finance can own curated data products:

- Revenue by day/currency.
- Refund reconciliation.
- Inventory turnover.
- Customer cohorts.
- Fulfillment SLAs.

Domain services retain ownership of operational truth. Data teams manage transformations, lineage, freshness, quality, and access to curated assets.

Never use the warehouse as a source to write back Order or Payment states for operational requests.

## 43. Retention, Deletion, and Backups After Splitting

Splitting DBs increases the number of locations to govern:

- Backups/snapshots.
- WAL/binlog/archives.
- CDC topics.
- Outbox/inbox.
- Event retention.
- Read models/search indexes.
- Caches.
- Warehouses/exports.
- Logs/traces.
- Temporary migration files.

Data maps must track where PII resides, who has access, retention, deletion procedures, and backup expiration. Deletion requests need audited propagation workflows handling legal exceptions.

### 43.1. Restoring Post-Cutover

If Order DB restores to an older snapshot, event consumers may have progressed further ahead. Define checkpoints, replay strategies, deduplication, and reconciliation so states do not regress or trigger duplicate side effects.

### 43.2. Per-Domain RPO/RTO

Order, Payment, and Inventory may have different requirements. Separating ownership does not automatically guarantee each DB meets its RPO/RTO. Test restores and failovers independently for every data asset.

## 44. Case Scenarios

### Scenario A — Multiple Writers

Order Service and Payment Service both `UPDATE orders.payment_status`.

**Question:** Is moving the table to Order DB enough?

**Hint:** Not yet. Clarify that Payment owns payment state and Order owns the order lifecycle. Payment emits results per contract; Order performs its own state transitions. Single authoritative writer for Order state.

### Scenario B — Backfilling While Writes Occur

Copying 10 million rows to the new DB takes 3 hours; the source keeps receiving updates.

**Question:** How do you avoid missing changes during those 3 hours?

**Hint:** Consistent snapshot/watermark plus incremental CDC/outbox, checkpointed replay, and pre-cutover reconciliation.

### Scenario C — Dual-Write Divergence

The application writes to the legacy DB successfully, yet times out writing to the new DB.

**Question:** Should both commands be retried infinitely?

**Hint:** No. Use a single authoritative write path, outbox/CDC, or idempotent protocols; apply bounded retries, monitor lag, and reconcile.

### Scenario D — Old Consumer Still Reading Tables

Order moved DBs, yet Finance runs a query on month-end and fails.

**Question:** What step was missed?

**Hint:** Inventorying batch/BI consumers too, migrating them to curated data products, and verifying across at least one relevant cycle before revoking/retiring.

### Scenario E — Missing Foreign Key

Order DB holds `customer_id`, yet the Customer is deleted.

**Question:** Should Orders be cascade-deleted?

**Hint:** Never automatically. Define snapshots, retention/legal policies, and historical semantics. Use owner APIs/tombstones/reconciliation as needed.

### Scenario F — Shadow Read Mismatch

New DB returns `10000` minor units while legacy returns `100.00` decimal; the system flags a mismatch.

**Question:** How should they be compared?

**Hint:** Canonicalize units/currency/precision before comparing; semantics matter more than raw bytes.

### Scenario G — CDC Lacks Business Meaning

CDC shows `payment.status` changed from `PENDING` to `SUCCESS`.

**Question:** Can a consumer emit a `PaymentCaptured` event on its own?

**Hint:** Only if the domain owner confirms the mapping/transaction semantics. A row update might be a technical state or reconciliation fix; domain events must reflect business facts.

### Scenario H — Post-Cutover Rollback

New DB accepted 50,000 writes; legacy DB is stale.

**Question:** Is simply switching the connection string back to legacy safe?

**Hint:** No. Reverse sync/replay or forward-fix and reconciliation are required; maintain a single writer and account for side effects.

### Scenario I — Shared Physical Cluster

Customer and Order use two separate databases on one PostgreSQL cluster with separate roles and zero direct reads.

**Question:** Does this violate database-per-service?

**Hint:** Not necessarily. Logical ownership and access boundaries are separated; physical clusters can be shared if capacity, security, and failure isolation remain acceptable.

### Scenario J — API Fan-Out Instead of JOIN

A UI needs Customer, Order, and Payment; BFF calls 3 APIs and p99 doubles.

**Question:** Should we revert to cross-service direct SQL?

**Hint:** Not immediately. Consider API composition, parallel calls, deadlines, caches, or an owned materialized read model. Optimize latency while preserving data ownership.

## 45. Pre-Migration Checklist

### Discovery and Ownership

- [ ] Bounded contexts and authoritative owners assigned per data asset/operation.
- [ ] Readers, writers, batch jobs, BI, views, procedures, triggers, and exports listed.
- [ ] Credentials/database roles mapped to specific services/workloads.
- [ ] Current state, snapshots, projections, and caches distinguished.
- [ ] Data classification, retention, deletion, and residency specified.
- [ ] Baselines for queries, locks, latency, connections, and incidents recorded.

### Target Design

- [ ] Owner controls write paths and domain invariants.
- [ ] Schemas/keys/constraints and migration strategies defined.
- [ ] API/event/data contracts have versions, owners, and semantics.
- [ ] Consumers have fit-for-purpose read strategies: APIs, events, projections, or warehouse.
- [ ] Cross-domain workflows have sagas/compensation/idempotency where needed.
- [ ] Backups/restores, RTO/RPO, and access policies designed.
- [ ] Physical isolation matches risk and cost.

### Data Movement

- [ ] Backfills have snapshots/watermarks and checkpoints.
- [ ] Incremental changes captured via CDC/outbox or reliable mechanisms.
- [ ] Versioned transformations and clear delete/tombstone semantics.
- [ ] Consumers handle duplicates/out-of-order messages.
- [ ] Count/checksum/aggregate/reference reconciliation.
- [ ] Shadow reads cause zero side effects and avoid overload.
- [ ] Quarantine/correction paths for mismatches.

### Cutover and Rollback

- [ ] Single-writer plan per operation/entity.
- [ ] Consistent route/tenant/partition mappings.
- [ ] All old writers (including jobs/scripts) controlled.
- [ ] Clear cutover thresholds, owners, and decision gates.
- [ ] Rollbacks never point to stale sources.
- [ ] Reverse sync/replay/forward-fix strategies rehearsed.
- [ ] SLO, lag, and mismatch dashboards active.

### Completion and Retirement

- [ ] Consumers migrated to new contracts.
- [ ] Direct SQL access verified stopped.
- [ ] Old credentials/grants revoked per consumer.
- [ ] No hidden batch/BI/partner dependencies remain.
- [ ] Legacy schemas archived/retired per retention policy.
- [ ] Service catalogs, data maps, runbooks, and owners updated.
- [ ] Security/access audits completed.
- [ ] Reconciliation and production SLOs meet closure criteria.

## 46. Summary

Separating data ownership is not as simple as moving tables from database A to database B. It means **redefining who holds authority over business state, who is allowed to write, which contracts consumers use to receive data, and how correctness is guaranteed throughout the transition**.

A pragmatic roadmap:

1. **Inventory accesses:** find all readers/writers, including jobs, BI, procedures, and manual tools.
2. **Establish ownership:** designate authoritative owners by semantics and operation; distinguish snapshots/projections.
3. **Build new write paths:** schemas, APIs/events, security, and observability controlled by the owner.
4. **Migrate in sync:** backfills, CDC/outbox, shadow reads, and reconciliation.
5. **Shift write authority:** enforce single writers, versioning, fencing, and data-aware rollbacks.
6. **Migrate consumers:** APIs, events, read models, or data products suited to needs.
7. **Remove old coupling:** revoke direct DB grants, eliminate dependent jobs/schemas, and update maps.

The desired outcome is that each service can evolve and operate its domain's data with clear accountability, while consumers continue receiving needed data via governed interfaces. **Reducing shared database access succeeds when write authority, schemas, and data lifecycles truly have owners, old dependencies are eliminated with evidence, and the system preserves correctness, SLOs, and recoverability throughout the migration.**
