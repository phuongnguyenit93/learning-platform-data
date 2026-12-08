# Incremental Steps to Phasing Out a Shared Database in Legacy Systems

## 1. Problem: why does a shared database hinder microservices?

Many systems begin as a monolith or a cluster of apps sharing one relational database. Over time, teams spin up new services yet keep querying the same tables, schemas, or database accounts. On the network, processes are split; in data and change coupling, they remain tightly bound.

Example:

~~~text
                    LEGACY DATABASE
                 +----------------------+
                 | customers            |
                 | orders               |
                 | order_items          |
                 | inventory            |
                 | payments             |
                 +----------------------+
                   ^         ^       ^
                   |         |       |
              Checkout   Inventory  Billing
              Service    Service    Service
                 \_________ | ______/
                         Direct SQL
~~~

When Checkout, Inventory, and Billing all directly read and write those tables, a schema or business-rule change forces multiple services to deploy together. One service can mutate another service's table while bypassing invariant checks. Table locks, connection-pool exhaustion, or migration faults ripple far beyond expectations.

**The immediate goal is not spinning up a separate database instance per service.** The first goal is establishing **clear data ownership and write authority**:

> Every critical business dataset must have one component responsible for how it changes. Other components interact via governed contracts instead of mutating the owner's tables directly.

In many environments, early stages can stay on the same database server while isolating schemas, accounts, permissions, and contracts. Once logical coupling shrinks, physical storage separation follows when deployment, scaling, or isolation benefits justify it.

This lesson outlines an **incremental, verifiable, milestone-pausable roadmap** suited for legacy systems that must keep serving live users throughout the transition.

## 2. Learning outcomes

- Identify data dependency patterns in legacy systems and prioritize decoupling order.
- Inventory tables, columns, queries, batch jobs, stored procedures, reports, and consuming applications.
- Distinguish **Database per Service** ownership from "one database server per service."
- Plan transitions from shared databases to **single writer** plus API/event/read-model access.
- Execute migrations via **expand–migrate–contract**, backfills, CDC, transactional outbox, and reconciliation.
- Handle compatible schema changes, cross-service transactions, out-of-order events, and temporary sync lag.
- Execute cutovers, rollbacks, and observability without assuming dual-writes are safe.
- Transition cross-service SQL joins, reports, and batch jobs to proper data architectures.
- Define evidence-based completion criteria rather than merely counting separated databases.

## 3. Understanding shared databases and data ownership

### 3.1. Common intermediate states

| State | Characteristics | Key risks |
|---|---|---|
| **Shared database, shared tables** | Multiple apps read/write the same tables | Invariants bypassed, broad migration impact |
| **Shared database, separate schemas** | Services hold schemas, cross-queries may remain | SQL and transaction coupling |
| **Single writer, shared readers** | One writer; others read tables directly | Readers stay coupled to internal schemas |
| **Single owner, contract-based access** | External callers use APIs/events, zero table queries | Requires contract governance, availability, consistency design |
| **Independent persistence** | Owner manages dedicated storage, backups, migrations, grants | Demands operational and integration investment |

These are not five mandatory sequential steps for every table. A table used by one module can split directly; a heavily shared table with complex transactions needs phased extraction.

### 3.2. Database per service is an ownership principle

In microservices, Database per Service states that **a service owns and controls its data; other services cannot freely access its internal storage**.

It does **not automatically** require:

- A dedicated physical server or cluster per service.
- One microservice per JPA entity.
- Different database engines per service.
- Banning replication or consumer-owned derived data.
- Eliminating SQL joins within a single service boundary.

You can start with separate schemas, roles, and enforced privileges as long as cross-ownership access paths are governed. Physical separation is a subsequent operational step, not a prerequisite to improve domain boundaries.

### 3.3. Hidden dependencies

Do not inspect only the main code repositories. A shared database may also be touched by:

- Legacy web apps, batch workers, CLI tools.
- Stored procedures, triggers, and scheduled DB jobs.
- BI/reporting, ETL, dashboards, data exports.
- Admin scripts, data-fix utilities, cron jobs, manual migrations.
- Third-party integrations, CRM, ERP, internal tools.
- Cache syncers, Elasticsearch, search indexers.
- Shared database accounts reused across deployments.
- Test fixtures and seeding tools.

Missing these means revoking privileges can break a monthly job even though online traffic stays green.

## 4. Start by mapping data and access flows

### 4.1. Inventorying tables and consumers

Sample survey table:

| Table | Business concept | Written by | Read by | Key invariant | Proposed owner |
|---|---|---|---|---|---|
| `customers` | Customer | Legacy app, CRM sync | Checkout, Billing, Support | Valid customer status and identity | Customer |
| `orders` | Order | Checkout, batch import | Billing, Fulfillment, BI | Valid order lifecycle | Checkout |
| `order_items` | Order | Checkout | Catalog, BI | Order totals match line items | Checkout |
| `stock_balances` | Inventory | Inventory, legacy batch | Checkout, ERP | No holds/sales beyond available supply | Inventory |
| `payments` | Payment | Payment, reconciliation job | Checkout, Billing, BI | No double-charging one transaction | Payment |

All rows above are **illustrative**. Actual ownership must be verified with domain experts and live production telemetry.

Also capture in the inventory:

- Database/schema/table/column names, data sensitivity, table size.
- Consuming service and **operation type** (`SELECT`, `INSERT`, `UPDATE`, `DELETE`, `DDL`).
- Query patterns, frequency, peak throughput, latency, transaction boundaries.
- Joined tables; dependent foreign keys, triggers, views, stored procedures.
- Deployment/backup/restore processes and accountable operators.
- Source data vs. derived data; how it reconstructs if lost.
- Business priority and change risk level.

### 4.2. Gather evidence from multiple sources

Combine:

1. **Source code / static search:** table names, ORM mappings, raw SQL, repositories, stored procedures.
2. **Database audit/query logs:** which accounts touch which tables, when, and how.
3. **Application traces:** correlating SQL queries to HTTP requests, jobs, and business flows.
4. **DB permissions:** identifying overly broad accounts even if rarely exercised.
5. **CI/CD and migration history:** who alters schemas and which releases require lockstep deploys.
6. **Interviews with ops/business teams:** uncovering reports, scripts, or batch jobs outside main repos.

Never check one day of logs and declare "nobody uses this table." Cover month-end/quarter-end cycles, manual ops, peak seasons, and infrequent jobs.

### 4.3. Dependency graph

~~~text
             +-------------------+
             | customers table   |
             +-------------------+
                  ^  ^   ^  ^
                  |  |   |  |
              CRM  |   |  Billing
                   |   |
                Checkout  Support UI

             +-------------------+
             | stock_balances    |
             +-------------------+
                  ^         ^
                  |         |
              Inventory   Legacy job

             +-------------------+
             | orders            |
             +-------------------+
                 ^         ^
                 |         |
              Checkout   Fulfillment
~~~

Distinguish **write** paths from **read** paths. Multi-writer tables usually take top priority because invariant corruption risk is highest. Yet heavy direct read paths can also block schema changes later.

## 5. Define business boundaries, never split by table name

One table does not have to map to one service; multiple tables frequently belong inside one aggregate or bounded context.

Examples:

- **`Order`** and **`OrderLine`** belong together in Checkout.
- **`PaymentAttempt`** and **`Refund`** belong to Payment.
- **`StockBalance`** and **`InventoryReservation`** jointly protect Inventory invariants.
- **`CustomerProfile`** differs from **`BillingAccount`** even when both reference `customerId`.

When deciding ownership, ask:

1. Who holds business accountability for this data?
2. Who authorizes valid states and transitions?
3. Which invariants must commit atomically?
4. Which changes typically happen together?
5. Who can deploy, test, monitor, and recover independently?
6. May consumers hold read-model copies of this data?
7. Who arbitrates source of truth if copies diverge?

**Sharing a database does not prove shared bounded context.** Conversely, physically splitting two tables that need one local transaction without clear business justification adds needless distributed complexity.

## 6. Prioritize eliminating multi-writers first

A table directly written by multiple apps raises hard questions:

- Do all apps enforce identical validation and invariants?
- Is any writer bypassing optimistic locking, business states, or audits?
- Do triggers cause hidden side effects?
- Can one writer overwrite newer edits with stale snapshots?
- Who owns resolving concurrent update races?

**Single writer** means one authorized service or module controls **business mutations** over that data. It does not exclude replicas, backups, governed ops jobs, or internal DB maintenance.

Transition flow:

~~~text
Before:
  Checkout ---- UPDATE stock_balances ----+
  Legacy Job -- UPDATE stock_balances ----+--> Shared DB
  Inventory --- UPDATE stock_balances ----+

After single-writer phase:
  Checkout ---- ReserveInventory command --+
  Legacy Job -- ReconcileStock command ----+--> Inventory Service
  Inventory -------------------------------+--> stock_balances
~~~

Crucially, every write path passes through unified domain rules rather than merely renaming DB users. If the legacy job genuinely performs inventory adjustments, expose a dedicated audited, idempotent, authorized `Adjust`/`Reconcile` operation rather than faking reservation calls.

### 6.1. Writer-reduction workflow

1. Catalog every active writer, including batch/admin scripts.
2. Specify invariants and state controllers.
3. Build official APIs/commands at the data owner.
4. Shift each legacy writer onto the new interface via feature flags or adapters.
5. Monitor results, errors, and performance.
6. Revoke illegitimate `UPDATE`/`INSERT`/`DELETE` grants.
7. Maintain auditing on special data-repair paths.
8. Once all non-owner writers stop, verify zero bypass paths remain.

Database permissions serve as the **boundary enforcement layer**. If another service keeps `UPDATE` rights across the whole schema, a future refactor can silently revive shared-database coupling.

## 7. Multi-phase roadmap without a "big bang"

A practical plan:

| Phase | Goal | Core changes | Exit criteria to advance |
|---|---|---|---|
| **0. Measure baseline** | Know who reads/writes what | Inventory queries, grants, txns, schemas | Consumer map and key invariants documented |
| **1. Stop new coupling** | Halt shared-DB sprawl | Architecture rules, reviews, cross-access alerts | Zero unregistered new writers/readers |
| **2. Single writer** | Owner-only mutations | Commands/APIs, legacy adapters, revoke writes | Invariants and write paths stable |
| **3. Separate reads** | Uncouple consumers from schemas | Query APIs, events, read models, reporting pipelines | Freshness and reconciliation plans working |
| **4. Logical isolation** | Owner controls schema/roles/migrations | Dedicated schemas, grants, migration ownership | Zero mandatory cross-schema SQL |
| **5. Move storage if needed** | Physical independence | Backfills, CDC/outbox, shadow read/write cutover | Reconciliation passes and rollback ready |
| **6. Clean up legacy** | Retire old tables and grants | Contract, drop post-retention with evidence | Zero valid consumers impacted |

Phases can overlap across domains. Large systems should pick **one vertical business slice** first instead of migrating all tables simultaneously.

### Why extract slice by slice?

- Small blast radius.
- Real before/after comparison on a live flow.
- Each phase yields a valid intermediate state.
- Opportunity to refine contracts before many consumers bind.
- Preserves rollback safety at key milestones.
- Gives operations time to learn new failure modes.

## 8. Phase 0: measure a baseline before changing anything

Before shifting ownership, record current metrics:

- API p50/p95/p99 latency on critical paths.
- Error, timeout, deadlock, and transaction-conflict rates.
- Schema migration frequency and coordinated multi-app deploy counts.
- Query load and connection-pool usage per consumer.
- DB recovery durations, backup/restore speeds, RPO/RTO baselines.
- Write volume per writer on critical tables.
- Number of cross-read/written tables and reports using direct joins.
- Invariants exposed to uncontrolled write paths.

The objective is not optimizing a single metric. Separating data can add network hops while slashing change coupling, schema risk, and blast radius. Define guardrails to protect correctness and SLOs.

**Illustrative target:** "After three release cycles, zero direct writers to inventory remain outside Inventory Service; all stock-sync events are idempotent; checkout p95 stays within SLO." Never treat illustrative numbers as universal standards.

## 9. Phase 1: block new shared-DB dependencies

If teams keep adding direct `SELECT`/`UPDATE` queries on shared tables while migrating, architectural debt grows faster than you pay it down.

Controls:

1. Publish a **data ownership catalog**: which domain owns each table/schema.
2. Ban new services from reusing broad-privilege DB accounts.
3. Add PR/code review gates flagging cross-context SQL.
4. Issue separate roles scoped strictly to actual needs.
5. Put migrations under owner-controlled pipelines so no other service alters owner schemas.
6. Bound exceptions with expiration dates, approvers, and removal plans.
7. Track remaining direct queries in a **compatibility backlog**.

**Legacy compatibility views** can cushion transitions, yet views do not form clean boundaries if consumers bind to internal column names and semantics. Attach explicit owners and sunset dates to any view.

### 9.1. Database dependency rules

~~~text
ALLOWED:
  Checkout -> Checkout-owned Orders data
  Billing  -> Checkout's OrderSummary API
  Analytics <- Designed events or read models

TEMPORARY ONLY:
  Billing -> read-only Orders compatibility view,
             with owner, docs, and sunset date

PROHIBITED LONG-TERM:
  Billing -> UPDATE orders.status
  Checkout -> directly UPDATE inventory.quantity
~~~

Cross-table `SELECT`s are less immediately destructive than multi-writers, yet still leak contracts through schemas.

## 10. Phase 2: centralize write paths at the data owner

Example legacy shared `inventory` table.

### 10.1. Initial state

~~~sql
-- Illustrative example, NOT a complete production schema.
CREATE TABLE stock_balances (
    sku TEXT PRIMARY KEY,
    available_quantity INTEGER NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

Checkout reads and deducts directly:

~~~sql
SELECT available_quantity
FROM stock_balances
WHERE sku = 'SKU-42';

-- After several other steps...
UPDATE stock_balances
SET available_quantity = available_quantity - 2
WHERE sku = 'SKU-42';
~~~

Two concurrent requests reading the same quantity, or one app bypassing invariants, can oversell. Merely putting an API in front does not cure races; **the owner must enforce atomic invariants**.

### 10.2. Designing Inventory commands

Minimal contract:

~~~http
POST /internal/v1/reservations
Authorization: Bearer <service-token>
Idempotency-Key: ord-947-line-1
Content-Type: application/json

{
  "orderId": "ord-947",
  "sku": "SKU-42",
  "quantity": 2
}
~~~

Inventory is responsible for:

- Authenticating callers and authorizing operations.
- Validating SKUs and quantity rules.
- Protecting stock invariants.
- Persisting reservations with stable identifiers.
- Recording idempotency keys against duplicate retries.
- Returning business errors like `STOCK_NOT_AVAILABLE`.
- Publishing status and expiry/confirm/release semantics per contract.

Checkout **stops** updating `stock_balances`, though it keeps `orderId` and display snapshots.

### 10.3. Atomic updates inside the owner database

Illustrative PostgreSQL example:

~~~sql
UPDATE stock_balances
SET available_quantity = available_quantity - :quantity,
    updated_at = NOW()
WHERE sku = :sku
  AND available_quantity >= :quantity;
~~~

Proceed to insert the reservation inside the local transaction only if `updated_rows = 1`. Model **sellable stock, active holds, releases, and expirations** coherently; this `UPDATE` illustrates just one part of the invariant.

When stock deduction and reservation creation belong together, commit both—along with idempotency records—inside the **same local transaction** to prevent stock deductions lacking reservations or vice versa.

### 10.4. Never turn APIs into remote SQL

An API like:

~~~http
POST /inventory/sql
{
  "query": "UPDATE stock_balances SET ..."
}
~~~

is not ownership separation—it simply tunnels table mutations over HTTP. APIs must express **business behaviors** (`Reserve`, `Release`, `Adjust`, `Reconcile`), not arbitrary CRUD on internal schemas.

## 11. Phase 3: replace direct reads with contracts

Consumers rarely need every column of an owner's table. Three common patterns:

### 11.1. Synchronous Query APIs

~~~text
Billing ---> Checkout API: GET /orders/{id}/summary
~~~

Fits when consumers need fresh data, traffic is moderate, and synchronous availability/latency coupling is acceptable.

Specify:

- Inputs, outputs, pagination/filtering.
- Tenant-aware authentication and authorization.
- Rate limits, timeouts, caching, retries.
- Data freshness and error semantics.
- Contract versions and backward compatibility.

**Avoid "chatty APIs":** replacing one SQL `JOIN` with 300 small per-item requests spikes latency and load. Design operations around **use cases** or batch queries rather than mimicking row-by-row `SELECT`s.

### 11.2. Event-driven derived data

~~~text
Checkout DB
     |
Transactional Outbox / Event Publisher
     |
     v
OrderCreated / OrderUpdated
     |
     +----> Billing Read Model
     +----> Fulfillment Read Model
     +----> Analytics
~~~

Consumers keep copies of **required fields**, eliminating synchronous calls. In return, design:

- Event identities/versions and schemas.
- At-least-once delivery, deduplication, ordering.
- Initial backfills/snapshots.
- Lag bounds and consistency windows.
- Deletion, correction, and replay handling.
- Omission of unnecessary sensitive fields.

**Consumer copies never become the source of truth.** If Payment displays a copied order amount, Checkout still owns order amount definitions; Payment relies solely on contracted snapshots.

### 11.3. Read models / CQRS / reporting stores

Multi-context aggregations typically suit:

- Read models built for specific screens or workflows.
- Search indexes or analytical warehouses.
- Materialized projections updated from events.
- Governed CDC/ETL pipelines with explicit contracts.

Reports joining Customer, Order, and Payment can use a **data product/reporting mart** rather than letting BI run joins across operational service databases. Financial reports need explicit reconciliation rules and cutoffs.

### 11.4. Choosing a read strategy

| Need | Suitable option | Trade-offs |
|---|---|---|
| Checking authoritative status before a business decision | Owner Query API | Synchronous dependency, latency |
| Read-heavy UI tolerating seconds of lag | Local read model | Eventual consistency, backfills |
| Complex searching | Search projection | Index sync, lag/rebuilds |
| Historical reporting and multi-domain joins | Warehouse/data mart | Pipeline lag, data governance |
| Urgent legacy query replacement | Temporary compatibility view | Preserves schema coupling |

## 12. Phase 4: separate schemas and database privileges

A strong intermediate milestone uses **one PostgreSQL cluster with separate schemas**:

~~~text
PostgreSQL instance
  |
  +-- checkout_schema
  |     orders
  |     order_items
  |
  +-- inventory_schema
  |     stock_balances
  |     reservations
  |
  +-- payment_schema
        payment_attempts
        refunds
~~~

Each service gets:

- Its own database role.
- `SELECT`/`INSERT`/`UPDATE`/`DELETE` privileges scoped strictly to its own schema as needed.
- Zero DML rights on other schemas, barring documented temporary exceptions.
- A single owner migration pipeline for its schema.
- Isolated secrets and audits.
- Backups/restores tailored to data requirements.

Illustrative PostgreSQL privilege setup:

~~~sql
CREATE ROLE checkout_app LOGIN PASSWORD '<managed-secret>';
CREATE ROLE inventory_app LOGIN PASSWORD '<managed-secret>';

CREATE SCHEMA IF NOT EXISTS checkout_schema;
CREATE SCHEMA IF NOT EXISTS inventory_schema;

REVOKE ALL ON SCHEMA inventory_schema FROM PUBLIC;
GRANT USAGE ON SCHEMA inventory_schema TO inventory_app;

GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA inventory_schema
TO inventory_app;

-- Once all consumers have migrated:
REVOKE ALL ON ALL TABLES IN SCHEMA inventory_schema
FROM checkout_app;
~~~

Notes:

- This is not a complete production script: also address `CONNECT`, schema owners, sequences, default privileges, extensions, role inheritance, triggers/functions, and migration credentials.
- Never hardcode real passwords; use a secret manager.
- Effective permissions can arrive via role memberships or database grants; audit thoroughly before declaring isolation.
- Never revoke privileges abruptly without mapping every consumer; rely on telemetry and cutover plans.
- Services sharing one DB server still share failure and resource blast radius.

## 13. Phase 5: migrate storage only when genuinely beneficial

Once single ownership and contracts stabilize, moving a bounded context into a dedicated database is far easier because no external writers remain.

Example:

~~~text
Before migration:
  Inventory Service ---> shared_db.inventory_schema

After migration:
  Inventory Service ---> inventory_db

Other consumers ---> Inventory API / events
~~~

### 13.1. Expand – migrate – contract

**Expand:** provision new schemas, endpoints/adapters, event formats, and sync pipelines without breaking old paths.

**Migrate:** backfill data, stream post-snapshot changes, reconcile, and shift reads/writes incrementally.

**Contract:** drop old code, grants, and tables once zero consumers or rollback paths rely on them.

~~~text
Expand
  +-- create new database/tables
  +-- add change-streaming path
  +-- keep old path running

Migrate
  +-- snapshot + backfill
  +-- CDC/outbox syncs deltas
  +-- shadow compare
  +-- controlled read/write cutover

Contract
  +-- remove legacy direct SQL access
  +-- stop redundant sync
  +-- drop old schemas/tables per schedule and policy
~~~

Never delete source data prematurely. Retain verification periods, recovery options, and retention compliance post-cutover.

### 13.2. Snapshots and deltas

Common sequence:

1. Establish a consistent point in time on the source DB.
2. Copy owned snapshot data to the target.
3. Capture subsequent mutations via CDC or outbox/change logs from that exact point.
4. Apply deltas in proper order and idempotently.
5. Verify record counts, keys, versions, checksums, and invariants.
6. Shift traffic only when lag is minimal and consistency thresholds pass.

**Critical pitfall:** leave zero gap between snapshot point and delta start. Anchor explicitly on transaction IDs/LSNs/offsets or consistent watermarks supported by the stack. Taking a loose snapshot and starting CDC minutes later drops mutations.

### 13.3. Batched backfills

On large tables, iterate via **stable keys** or durable keyset pagination:

~~~sql
-- Example keyset pagination on indexed ID.
SELECT id, sku, available_quantity, version
FROM inventory_schema.stock_balances
WHERE id > :last_id
ORDER BY id
LIMIT :batch_size;
~~~

Write to target with version-guarded upserts:

~~~sql
INSERT INTO stock_balances (id, sku, available_quantity, version)
VALUES (:id, :sku, :quantity, :version)
ON CONFLICT (id)
DO UPDATE SET
  sku = EXCLUDED.sku,
  available_quantity = EXCLUDED.available_quantity,
  version = EXCLUDED.version
WHERE stock_balances.version < EXCLUDED.version;
~~~

Illustrative SQL must be adapted to avoid older snapshots overwriting newer writes and to handle deletes/tombstones cleanly. On tables undergoing continuous inserts, updates, and deletes, keyset backfills alone miss concurrent changes unless paired with change capture and cutoffs.

### 13.4. Handling deletions

A common mistake is syncing only `INSERT`s and `UPDATE`s, leaving deleted source rows lingering in the target. Design explicitly for:

- Hard deletes emitting change events/tombstones.
- Soft deletes carrying statuses and effective timestamps.
- Preventing replayed old events from resurrecting deleted rows.
- Propagating personal-data erasures to archives, backups, read models, and search indexes.

Matching row counts never proves equivalence if deletions or statuses diverge.

## 14. Why is direct dual-write dangerous?

A tempting shortcut:

~~~text
Inventory Service
      |
      +--> UPDATE shared_db.stock_balances
      |
      +--> UPDATE inventory_db.stock_balances
~~~

Two separate databases rarely share one local transaction. If source commits and target times out, databases diverge. Retrying both mutates the source twice. If one rolls back after an event emits, consumers act on phantom state.

Never assume "writing two DBs sequentially is safely synchronized." Better patterns depending on requirements:

1. **Single writer + CDC:** legacy source stays authoritative during transition while the new DB syncs from changelogs.
2. **Transactional outbox:** state and outbox commit together locally; relays update targets via idempotent consumers.
3. **Reconciled migration adapter:** if brief dual-writes cannot be avoided, explicitly define source of truth, conflict rules, retries, and audits.
4. **One-way cutover:** once target becomes authoritative, fence/stop legacy writers instead of running indefinite dual writes.

Distinguish **dual reads for comparison** (read-only) from **dual writes for mutation** (divergence risk). Shadow reads are generally safer while still requiring PII and load protection.

### 14.1. Transactional outbox

~~~text
Legacy/Owner Database transaction:
  UPDATE business_table
  INSERT outbox_event
  COMMIT
           |
           v
Outbox publisher
           |
          Broker
           |
        Consumer
           |
       Upsert target
~~~

Outbox reduces "commit succeeded without publishing" failures, yet publishers can still send duplicates. Consumers must use `eventId`, `aggregateId`/version, or business keys idempotently. Outbox does not bound eventual-consistency lag if brokers/relays slow down.

### 14.2. Change Data Capture (CDC)

CDC tails database logs to feed migration pipelines or read models without altering every legacy writer immediately. Trade-offs:

- Physical schemas leak if raw table events broadcast directly.
- Not every row change maps cleanly to business meaning.
- Requires managing snapshots, ordering, deletes, schema evolution, and lag.
- Must protect connectors, replication slots, log retention, and recovery.
- Adds DB load and exposes sensitive data paths.

CDC makes an effective **migration bridge**, yet rarely serves as an ideal permanent business event contract. Add a translation layer emitting stable semantic events.

## 15. Separate reads first or writes first?

No single sequence fits every domain.

### 15.1. Usually prioritize single writer

When multiple apps `UPDATE` a critical table, centralizing writes and invariants under one owner cuts data-corruption risk and lays groundwork for future storage separation.

### 15.2. Sometimes separating reads first is easier

When heavy reporting `SELECT`s choke transactional databases, routing reporting to a read replica/warehouse yields immediate relief without touching write flows. Acknowledge that **schema coupling persists** while reports still know internal table layouts.

### 15.3. Selection matrix

| Situation | Recommended first step | Rationale |
|---|---|---|
| Multiple writers on money/stock tables | Consolidate to single writer | Protect invariants |
| Reporting slowing transactional DB | Separate read/reporting pipelines | Relieve contention |
| Bounded context already clean, few links | Separate schemas and roles | Low cost, clear gain |
| Consumers joining across many tables | Build use-case APIs/read models | Reduce schema coupling |
| Cross-domain stored procedures | Untangle responsibilities and txns first | Cannot split mechanically by table name |
| Need isolated storage scale/restores | Split storage after contracts stabilize | Avoid migrating multi-writer tables |
| Legacy cannot change immediately | Temporary compatibility adapters/views | Enable gradual decoupling |

**Prioritize by risk and verifiability**, not by picking easy tables just to inflate progress metrics.

## 16. Cross-service transactions after splitting data

Shared databases previously updated Order, Inventory, and Payment in one SQL transaction. Once domains own separate databases, one ACID transaction is no longer viable.

Example:

~~~text
Before:
BEGIN;
  INSERT orders;
  UPDATE inventory;
  INSERT payment_record;
COMMIT;

After:
  Checkout -> create Order = PENDING
  Checkout -> send reserve-stock command
  Inventory -> create Reservation
  Checkout -> request PaymentAuthorization
  Payment -> record outcome
  Checkout -> confirm Order or compensate
~~~

You must design **workflows and consistency**, not merely swap connection strings.

### 16.1. Sagas and intermediate states

Illustrative flow:

~~~text
Order(PENDING)
   |
ReserveInventory
   +-- fail ------> Order(REJECTED)
   |
   v
PaymentAuthorize
   +-- fail ------> ReleaseReservation -> Order(REJECTED)
   |
   v
ConfirmOrder
   |
   v
Order(CONFIRMED)
~~~

Steps may be synchronous or asynchronous. Define:

- Who acts as **orchestrator**, or how choreography works?
- Idempotency keys per command and callback?
- What happens when requests time out despite succeeding remotely?
- Which compensations are valid and which effects are irreversible?
- After how long do stuck `PENDING` orders trigger reconciliation?
- How are duplicate or out-of-order events handled?
- What deadlines govern workflows continuing asynchronously after `202 Accepted`?

**Sagas do not replace local transactions.** Every service still guards local invariants inside local transactions. Never blindly trigger compensations when the prior step's outcome is unknown.

### 16.2. Do not fake transactions with arbitrary distributed locks

Splitting databases sometimes tempts teams into global distributed locks to mimic old single-DB transactions. This adds latency, failure points, and lease/fencing headaches. First clarify which invariants truly need synchronous protection and who owns them; adopt distributed locking only with clear necessity and fault-tolerant design.

## 17. Cross-database foreign keys, constraints, and joins

Once databases separate, foreign keys spanning independent stores cannot participate in one RDBMS transaction.

Example:

~~~text
checkout_db.orders.customer_id
         |
         | stores meaningful reference ID only
         v
customer_db.customers.id
~~~

Options:

- Checkout keeps `customerId` as a business reference and validates via API or contracted snapshot.
- Customer emits lifecycle events; Checkout keeps a minimal read model for checks/display when lag is tolerable.
- Order snapshots legally/operationally required fields (e.g., recipient name at checkout), separate from live profiles.
- When Customer deactivates/deletes, connected services follow clear policies for historical orders and privacy.

Never expect "eventual consistency to magically heal orphan references." Hard invariants belong inside one owner or explicit confirmation protocols.

### 17.1. UI join queries

Instead of Billing joining 5 Checkout/Customer tables directly:

1. API composition in a dedicated BFF/gateway (watch for N+1).
2. Owner Query APIs serving authorized batch/paginated views.
3. Event-driven read models combining multiple sources.
4. Warehouses for non-real-time historical reporting.

Specify **freshness, reliability, data permissions, and latency** contracts for every path. Never turn a 20 ms SQL join into 100 RPCs without measuring performance and failure modes.

## 18. Anti-corruption layer for legacy systems

Legacy modules may model tables completely differently from clean target domains. An **Anti-corruption layer (ACL)** translates between legacy layouts and new domain language without letting old column names leak everywhere.

~~~text
New Checkout Domain
       |
       v
Order Repository Port
       |
       +-- LegacyOrderAdapter -----> shared_db.orders
       |
       +-- NewOrderAdapter --------> checkout_db.orders
~~~

Use branch-by-abstraction and feature flags to shift use cases onto the new adapter. **Never** let both adapters write two sources independently without coordination. Pin down which adapter is authoritative when, how shadow comparisons run, and cutover mechanics.

### 18.1. Java interface sample

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

public final class LegacyOrderRepository implements OrderRepository {
    // Maps legacy schema into domain model.
    // During transition, legacy DB may remain authoritative.
}

public final class NewOrderRepository implements OrderRepository {
    // Persists to Checkout-owned schema.
}
~~~

Interfaces illustrate boundaries; implementations must address transactions, concurrency, security, and error mapping.

A **strangler pattern** routes business slices incrementally from legacy to new services. Traffic routing must pair with data-ownership migration; routing HTTP calls to new services while all services still `UPDATE` the shared DB misses the core issue.

## 19. Practical migration example: extracting Inventory from shared DB

Initial state:

~~~text
Legacy App ---- UPDATE stock_balances ----+
Checkout ------ UPDATE stock_balances ----+--> Shared DB
Inventory ----- UPDATE stock_balances ----+
ERP Job ------- UPDATE stock_balances ----+
~~~

### Stage A: verify and standardize invariants

- Inventory all writers/readers, stored procedures, and ERP batches.
- Define **available**, **reserved**, **committed**, and **released**.
- Design anti-oversell invariants and adjustment models.
- Agree who may invoke `StockAdjustment`, `Reserve`, `Release`, `Reconcile`.
- Specify errors, idempotency, auditing, and access permissions.

### Stage B: build Inventory command API

- Inventory implements `Reserve`/`Release`/`Adjust`.
- Checkout replaces direct `UPDATE`s with `Reserve` commands.
- Legacy app and ERP jobs migrate incrementally via suitable adapters.
- Measure business accuracy, latency, and duplicate commands.
- Log remaining unmigrated callers as deadline-bound exceptions.

### Stage C: single writer in shared DB

- Only Inventory Service writes to the inventory schema.
- Revoke write privileges from all other apps once verified.
- Existing readers keep working temporarily with explicit replacement plans.
- Inspect triggers and legacy jobs to rule out hidden writers.

### Stage D: separate readers

- Checkout relies on `Reserve` responses / Query APIs when authoritative checks are needed.
- Stock-display UIs consume event-driven projections with published freshness.
- BI/ERP consume contracted exports/events/feeds.
- Gradually revoke direct `SELECT` privileges on inventory tables.

### Stage E: migrate storage

- Provision `inventory_db` with target schemas.
- Sync state via snapshot + CDC/outbox from the authoritative source.
- Shadow-compare records, versions, available/reserved totals, and invariants.
- Cut over Inventory writes to the new DB using a controlled runbook.
- Cut over Inventory authoritative reads to the new DB.
- Lock/remove old source write paths only after clear verification.

### Stage F: contract and clean up

- Remove unused compatibility views/grants.
- Shut down redundant migration CDC connectors.
- Archive or drop old tables per retention and data policies.
- Hand migration, backup, and runbook ownership to Inventory's owner.
- Re-measure coordinated deploy frequency and service quality.

**Key insight:** this journey can span several releases, yet each stage delivers measurable coupling or risk reduction.

## 20. Read cutover, write cutover, and rollback are distinct

### 20.1. Shadow reads

The service reads the authoritative source and **additionally reads** the target for comparison while returning responses solely from the authoritative source. Measure:

- Record presence in both stores.
- Properly normalized values.
- Versions and `updatedAt`.
- Latency deltas.
- Business totals and invariants.
- Discrepancies explained by replication lag.

Restrict access and comparison logs on sensitive data. Never log raw financial payloads or PII purely for debugging.

### 20.2. Read cutover

Route a small percentage or cohort to target reads after shadow comparisons pass guardrails. If any read drives a write decision, clarify whether staleness is tolerable.

### 20.3. Write cutover

Write cutover is harder because **the source of truth switches**. You must:

1. Block old writers from mutating the cutover scope.
2. Lock a reconcilable delta/cutoff watermark.
3. Confirm the target applied all changes up to the cutoff.
4. Flip write authority via adapter/feature flag.
5. Enforce fencing, leases, or access controls preventing split-brain authoritative writers.
6. Monitor business invariants and failed/unknown operations.
7. Maintain a plan for handling new post-cutover data if rollback becomes necessary.

### 20.4. Rollback is not just flipping a connection string

Once the target accepts live writes, pointing the app back at the old source **loses writes committed on the target**. Runbooks must determine:

- Can reverse replication/reconciliation push new writes back?
- Can the source parse schemas/values written by the target?
- Which state marks the point of no safe rollback?
- Should writes pause briefly, export reverse deltas, or forward-fix instead of rolling back?
- Who holds authority to decide and announce downtime?

**Never promise a "one-click rollback"** without proving bidirectional consistency. For payments or stock, controlled forward-fixes are often safer than reverting connection strings.

## 21. Data reconciliation: row counts are not enough

Reconcile across multiple layers:

| Layer | Check | Why it is needed |
|---|---|---|
| Connectivity/coverage | Earliest/latest offsets, snapshot progress | Detects dropped change ranges |
| Record | Keys, versions, checksums on normalized fields | Spots per-row drift |
| Reference | `orderId`, `customerId`, stock reservation links | Catches orphans or bad mappings |
| Aggregate | Total quantities, monetary sums, order counts by status | Catches business-meaningful drift |
| Invariant | Non-negative stock per policy, zero double-charges | Guards correctness |
| Temporal | Lag, late updates, deletes/tombstones | Spots staleness or dropped deletes |
| Performance | p95 queries, CPU/IO/connection pools | Bounds production impact |
| Security | Cross-queries, roles/grants, tenant isolation | Proves boundaries hold |

Example **mismatch rate**:

~~~text
mismatch_rate =
  records or business keys with unexplained discrepancies
  / total reconciled records or business keys
~~~

Set thresholds per data criticality. A 0.01% discrepancy is unacceptable for financial balances, whereas minor non-critical read-model lag may stay within tolerances.

### 21.1. Live mutations skew naive comparisons

Reading source at 10:00:00 and target at 10:00:01 introduces legitimate mid-flight differences. Never trigger repairs on raw mismatch alerts alone. Align on versions, event offsets, snapshot cutoffs, or business timestamps to distinguish **replication lag** from **data loss**.

## 22. Metrics for tracking shared-DB reduction

Do not measure progress solely by separated database count.

| Metric | Desired direction |
|---|---|
| Number of **non-owner writers** on critical datasets | Drops to 0 |
| Number of **direct-read consumers** on another service's schema | Declines per plan |
| Schema changes forcing multi-service edits/deploys | Decreases |
| Share of changes requiring coordinated deploys | Decreases |
| Cross-domain SQL joins in critical transactions | Drops or replaced by proper contracts |
| Consumer lag and reconciliation mismatches | Stays within committed bounds |
| `UNKNOWN` transactions awaiting reconciliation | Monitored with automated recovery |
| p95/p99 latency on key business flows | Stays inside guardrails |
| Error rates, deadlocks, connection saturation | Does not regress past thresholds |
| Roles holding excessive write privileges | Shrinks to least privilege |
| MTTR and blast radius of DB incidents | Improves as isolation increases |
| Infra/observability/operational costs | Acceptable trade-offs |

An **ownership map** beats raw schema counts because it clarifies who holds change authority and which contracts consumers depend on.

## 23. Security, compliance, and data lifecycle

Splitting databases does not automatically solve privacy. Inspect the full lifecycle:

- Which consumers hold copies of personal data?
- Do APIs/events expose more data than needed?
- Which regions host new databases, and do they satisfy data residency?
- How are secrets, roles, and encryption keys managed?
- Do backups, archives, CDC logs, DLQs, and shadow environments contain PII?
- When customers request erasure/correction, how do copies and read models update?
- Does the new store emit audit trails for sensitive operations?
- Does retention still apply to legacy tables post-cutover?

Specifically, **re-backfilling from old archives** can resurrect records deleted on the target. Wire tombstones/deletion registries into pipelines and test post-erasure restores.

Never expose a read replica or CDC feed holding an entire `customer` table to a service needing only `customerId` and active flag. Scoping payloads to use cases is essential to clean ownership.

## 24. Common pitfalls and how to avoid them

### 24.1. Splitting DB instances while keeping cross-service joins

Federated queries, database links, or services holding credentials to every DB leave coupling intact despite physical moves.

**Fix:** define API/event contracts, tighten permissions, build read models where needed; restrict federated queries to governed reporting rather than transactional flows.

### 24.2. Weekend big-bang migration

Moving all tables and apps at once ruins rollback options, obscures mismatch sources, and routinely misses batch jobs.

**Fix:** extract by business capability/vertical slice with snapshot + delta, shadow comparisons, guardrails, and rollback checkpoints.

### 24.3. Treating dual-writers as "temporarily safe" indefinitely

Prolonged dual-writes blur truth and generate unhandled conflicts.

**Fix:** set hard single-writer dates, fencing, explicit authority, reconciliation, and bridge retirement deadlines.

### 24.4. Turning APIs into thin table proxies

Consumers keep issuing column-level `UPDATE`s over HTTP, leaving domain invariants scattered.

**Fix:** design business-meaningful APIs enforcing validation, idempotency, state transitions, and auditing.

### 24.5. Emitting whole internal entities in events

Every schema migration breaks consumers and leaks sensitive attributes.

**Fix:** emit semantic business events with versioning, minimal payloads, contract tests, and compatibility policies.

### 24.6. Using events while ignoring duplicates and ordering

Consumers overwrite newer states with stale events or double-execute side effects.

**Fix:** `eventId`, `aggregateVersion`, idempotent upserts/inboxes, partition keys, and gap/out-of-order handling.

### 24.7. Splitting tables that share an atomic invariant

Two newly split domains cannot uphold the original rule asynchronously.

**Fix:** keep atomic invariants inside one owner or build verified workflows/consistency protocols; never split mechanically.

### 24.8. New consumers lacking backfills

Events start from deployment day, leaving historical entities absent.

**Fix:** cutoff-aligned snapshot + delta, retention replays, archives, or source-of-truth reconciliation.

### 24.9. Measuring success by "zero exceptions"

Code runs without crashing while balances drift or read lag explodes.

**Fix:** business metrics, reconciliation, invariant tests, fault/chaos testing, and lag monitoring.

### 24.10. Revoking permissions prematurely

Month-end jobs or data-fix scripts fail when roles are stripped.

**Fix:** inventory across full business cycles, observe live access, assign exception owners, and communicate cutovers.

### 24.11. Never cleaning up compatibility layers

Years later, legacy tables, views, and bidirectional syncs still linger with nobody sure where truth resides.

**Fix:** attach owners, sunset dates, usage metrics, and deletion criteria to every bridge; treat cleanup as a required deliverable.

## 25. Runbook template for migrating a bounded context

~~~markdown
# Runbook: Migrate <domain> off shared database

## A. Context
- Business owner, technical owner, on-call:
- Source schema/database:
- Target schema/database:
- Tables and invariants:
- List of readers/writers, jobs, and reports:
- Goals, SLOs, RPO/RTO:
- Rationale for physical separation:

## B. Pre-migration prerequisites
- All write paths and authoritative source mapped:
- APIs/commands or adapters replacing direct writes:
- Consistent snapshot + delta/change capture ready:
- Schema contracts, data validation, and authorization ready:
- Dashboards/alerts and reconciliation pipelines active:
- Rollback or forward-fix plan documented:

## C. Expand
- Create target schemas and accounts:
- Deploy code compatible with both old/new paths:
- Prepare outbox/CDC and retention:
- Enable shadow reads without unintended shadow writes:

## D. Backfill
- Snapshot cutoff / transaction ID / offset:
- Chunk key / batch size / throttle:
- Retries / idempotency / checkpoints:
- Handling rows deleted or modified during copy:
- Progress and catch-up target:

## E. Verification
- Record counts/checksums at identical cutoff:
- Business aggregate totals:
- Invariants, orphan references, tombstones:
- Sensitive fields and tenant accuracy:
- p95/p99 / DB load / replication lag:
- Acceptable variances and explanations:

## F. Cutover
- Approver:
- Timestamp and policy version:
- Fencing old writers:
- Read/write cutover sequence:
- Tracking UNKNOWN business operations:
- Triggers forcing pause or rollback:

## G. Rollback / forward-fix
- Data created post-cutover:
- Safe reverse transition possible?
- Reverse delta/reconciliation if needed:
- Recovery steps and accountability:
- Irreversible states:

## H. Contract
- Revoke direct write/read permissions:
- Stop migration sync:
- Drop legacy views/tables post-retention:
- Update ownership catalog, docs, audits:
- Post-cutover verification date:
~~~

Runbooks must pair with checklists owned by real operators. Never merely write "roll back via feature flag" once live writes have mutated the new store.

## 26. Practice exercise: separating Order from a shared database

**Scenario:** A company runs PostgreSQL `shared_db` with:

- `customers`: written by `CustomerApp`; directly read by `Checkout` and `Billing`.
- `orders`: written by `Checkout`; directly read by `Billing`, `Fulfillment`, and `BI`.
- `order_items`: written by `Checkout`; joined with `orders` by `BI`.
- `stock_balances`: written by both `Checkout` and `Inventory`.
- `payments`: written by both `Payment Service` and a reconciliation batch.
- A legacy stored procedure updates `orders`, `stock_balances`, and `payments` inside one transaction.

The company wants to evolve toward microservices without disrupting customers. Someone proposes: "This weekend let's move each table to its own database and swap connection strings."

Complete the following:

1. Identify the **two highest risks** of splitting per table.
2. Assign bounded contexts/owners per dataset, explaining why `orders` and `order_items` belong under one owner.
3. For `stock_balances`, design a **single-writer** roadmap before moving physical databases.
4. Locate workflows relying on cross-domain transactions and propose suitable workflows, highlighting where idempotency is needed.
5. For BI, pick an alternative to direct shared-DB joins and specify acceptable data freshness.
6. Write a backfill + delta plan for `orders`, detailing how concurrent `UPDATE`/`DELETE` mutations are preserved.
7. Define three reconciliation metrics and three cutover guardrails.
8. State preconditions before revoking `SELECT`/`UPDATE` privileges from Billing, Checkout, and ERP jobs.
9. If the target has persisted 1,000 new orders post-cutover, why is pointing the connection string back to the old source unsafe as a rollback?
10. Design a way to confirm zero hidden consumers still query a compatibility view before dropping it.

### Reference guidance

- **Prioritize Inventory single-writer** to halt concurrent stock deductions across apps.
- **Checkout owns `Orders` and `OrderLines`**, exposing APIs/events for Fulfillment and Billing.
- **Payment owns transaction state**, with reconciliation batches calling audited interfaces/batch APIs.
- **BI consumes governed pipelines/read models**, avoiding direct joins on transactional schemas.
- **Cross-domain stored procedures** must transition to stateful workflows with explicit invariants and intermediate states.
- **Backfill uses snapshot + delta**, reconciling at a common cutoff before cutting traffic over.
- **Contracting** executes only after proving zero valid dependencies remain on legacy schemas.

This is a design exercise: valid answers vary by RPO/RTO, business rules, legacy modifiability, and existing data infrastructure.

## 27. Pre-extraction checklist

- [ ] Identified bounded contexts, owners, and key invariants.
- [ ] Mapped every read/write path, including batches, stored procedures, reports, and scripts.
- [ ] Recorded baseline SLOs, transactions, coupling, and recovery procedures.
- [ ] Blocked new uncontrolled direct SQL dependencies.
- [ ] Established **single writer** or explicit authoritative write rules.
- [ ] Routed write paths through authorized, validated, idempotent APIs/commands.
- [ ] Provided APIs/read models/events with freshness contracts for readers.
- [ ] Built snapshot + delta sync handling `UPDATE`, `DELETE`, and late changes.
- [ ] Made backfills/upserts idempotent with version guards and checkpoints.
- [ ] Designed cross-domain transactions using sagas/consistency models.
- [ ] Tested crashes, redeliveries, retries, post-commit timeouts, and concurrent writes.
- [ ] Enforced separate schemas/roles with plans to revoke cross-DML/SELECT grants.
- [ ] Tested API/event compatibility and schema migrations.
- [ ] Built reconciliation verifying records, aggregates, and invariants at aligned cutoffs.
- [ ] Kept shadow reads side-effect-free and protected sensitive data.
- [ ] Prepared cutover steps, guardrails, abort triggers, and data-aware rollback/forward-fix plans.
- [ ] Verified reporting, search, caches, and downstream jobs.
- [ ] Documented backup, restore, RPO/RTO, and on-call ownership.
- [ ] Scheduled post-cutover cleanup of compatibility layers, old tables, and unused grants.
- [ ] Avoided measuring success solely by "number of new databases created."

## 28. Conclusion

**Phasing out a shared database is a journey of untangling ownership and data dependencies, not a one-off act of moving tables onto separate servers.** A safe path starts by exposing every reader and writer, defining bounded contexts and invariants, stopping new coupling, consolidating writes into a **single writer**, replacing direct reads with APIs/events/read models, and only then splitting schemas or physical storage.

In migrations, the biggest risks are **losing updates between snapshots and deltas, split-brain authoritative writers, diverging dual writes, cross-domain transactions, duplicate events, and rollbacks destroying post-cutover writes**. Every step demands contracts, observability, reconciliation, guardrails, and clear accountability. A transition succeeds when it lets services evolve more independently **while preserving data correctness, security, and business experience**.
