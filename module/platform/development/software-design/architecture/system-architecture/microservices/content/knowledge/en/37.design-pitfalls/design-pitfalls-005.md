# Sharing Databases and Ignoring Ownership

> **Topic:** Software Design · System Architecture · Microservices  
> **Knowledge area:** Design Pitfalls  
> **Objective:** Understand why having multiple microservices write to and directly depend on a shared database erodes domain boundaries, increases coupling, introduces security risks, and makes service changes difficult; learn how to design clear data ownership and transition safely.

## 1. What Is a Shared Database?

In a microservices architecture, a shared database can take several forms:

- Multiple services access the same database and read/write the same tables.
- Each service has its own code repository yet shares a single schema with no ownership rules.
- Service A queries or updates business tables belonging to Service B directly in the database.
- One team alters a column, index, constraint, or stored procedure, breaking another service.
- Services share a single database user with read/write access across the entire schema.
- One service writes data while others rely on database triggers or direct queries to detect changes.

Example:

~~~text
Order Service --------+
Payment Service ------+----> Shared Shop Database
Inventory Service ----+        |
Reporting Service ----+        +--> orders
                               +--> payments
                               +--> inventory
                               +--> customers
~~~

The concern is not simply that physical databases live on the same server. The problem arises when **multiple services share authority over each other's data structure, state, and interpretation**.

A single PostgreSQL cluster can serve multiple services while preserving ownership if each domain has its own schema, role, migration authority, and access policy. Conversely, giving every service its own connection string while still mutating each other's tables remains a shared database architecturally.

**Database-per-service is a rule about data ownership and access boundaries.** It does not necessarily mandate a separate physical database server for every service.

## 2. Why Do Shared Databases Appear So Often?

Initial reasons are often reasonable:

- The project is small, and a single database is easy to provision and back up.
- The team wants to avoid the cost of multiple database instances.
- Several services need to join data and prefer querying directly.
- A legacy application was split into services while keeping the original schema intact.
- The team wants to ship fast before bounded contexts are defined.
- Reporting needs to query across multiple business tables.
- Certain operations need transactions spanning multiple parts of the application.

Early on, a shared database reduces operational work. As services and teams grow, seemingly convenient shortcuts create hidden coupling:

1. A service cannot alter its schema without identifying every consumer.
2. One team can accidentally break another team's queries.
3. Data permissions are broader than necessary.
4. The database becomes a performance and release bottleneck.
5. Domains become locked into a single data model.
6. Accountability is unclear when data is wrong.
7. Separating services later becomes a major data migration project.

**A shared database often begins as a cost-saving convenience and turns into blurred ownership boundaries.**

## 3. Database-per-Service Does Not Mean Every Service Runs Its Own Database Server

Distinguish the isolation levels:

| Level | Organization | Ownership implication |
|---|---|---|
| **One cluster, one shared schema** | Services share schemas and tables | Ownership easily blurs unless permissions are strictly scoped |
| **One cluster, separate schemas** | Each domain has its own schema and role | Logical ownership is possible if access is controlled |
| **One cluster, separate databases** | Each service/domain has its own database in one engine cluster | Clearer boundaries, though infrastructure and failure domain remain shared |
| **Separate clusters** | Each service or domain runs its own cluster | Stronger isolation; higher cost and operational effort |
| **Separate managed databases** | Each domain uses an independent managed instance/service | Separates scaling, security, and lifecycle more cleanly |

A balanced middle ground:

~~~text
PostgreSQL Cluster
  |
  +-- order_db
  |     +-- order role
  |     +-- order schema/migrations
  |
  +-- payment_db
  |     +-- payment role
  |     +-- payment schema/migrations
  |
  +-- inventory_db
        +-- inventory role
        +-- inventory schema/migrations
~~~

Databases still share CPU, memory, storage, and the cluster's failure domain. If one workload exhausts connections or I/O, others can suffer. Still, access permissions and migration ownership are already far clearer.

**Separate logical ownership first; separate physical infrastructure as needed.** Do not spin up a dedicated cluster for every service before cost and isolation needs justify it.

## 4. Core Principle: One Source of Truth per Business Fact

A domain service must hold authority over the data belonging to its business capability.

Example:

| Fact | Domain owner | Other services should use |
|---|---|---|
| Order lifecycle, order items | Order | Order API or events/read model |
| Payment attempts, captures, refunds | Payment | Payment API/events |
| Inventory reservations, stock adjustments | Inventory | Inventory API/events |
| Customer identity/profile | Customer | Customer API or projection |
| Shipment lifecycle | Fulfillment | Fulfillment API/events |
| Search index | Search/derived-data owner | Rebuilt from published sources |

Order may store a payment reference and a status projection to display during checkout. Still, the Payment domain owns the ledger, provider transaction IDs, and refund rules.

Likewise, Inventory publishes available stock per contract; Order must never update the `reservation` table directly to force an order to confirmed.

**A service can store a copy or projection of another domain's data, provided it knows where that copy came from, how it updates, and holds no authority to write back to the source.**

## 5. Types of Coupling Created by Shared Databases

### 5.1. Schema coupling

Service A adds a column, changes a data type, or renames a table, breaking Service B's queries.

### 5.2. Query coupling

Service B relies on joins across Service A's internal tables. Table layout becomes an undocumented API.

### 5.3. Transaction coupling

A single request needs a transaction spanning tables across multiple domains. Teams cannot change one part without understanding the entire transaction.

### 5.4. Deployment coupling

One service's migrations must run before or after another's in an implicit order, forcing coordinated releases.

### 5.5. Security coupling

A service needs a few fields yet holds credentials allowing reads across the whole database. A breach in one service exposes multiple domains.

### 5.6. Performance coupling

An analytics query or batch job in one service consumes connections, I/O, locks, and CPU, slowing transactional services.

### 5.7. Operational coupling

A database outage, maintenance window, or failover affects all services simultaneously regardless of differing criticality.

### 5.8. Semantic coupling

Services share a column while interpreting its meaning differently. For example, `PAID` may be read as authorized, captured, or settled.

These forms of coupling undermine independent change—one of the primary benefits of microservices.

## 6. Why Direct Cross-Database Joins Are a Dangerous Boundary

Suppose Order Service needs the customer's name:

~~~sql
SELECT
    o.order_id,
    o.total_amount,
    c.full_name
FROM orders o
JOIN customers c
  ON c.customer_id = o.customer_id
WHERE o.order_id = :order_id;
~~~

The query works today. Yet Order now depends on:

- The `customers` table name.
- The `customer_id` column name and type.
- Customer deletion/soft-hide rules.
- PII access permissions.
- How the Customer domain formats names.
- Customer's migrations and indexes.
- Whether the semantics require current profile data or point-in-time order data.

If Customer splits its single table into multiple tables or moves databases, Order breaks too.

Alternatives:

- Call Customer API when fresh data is needed and fits latency budgets.
- Store a snapshot of needed fields at transaction time, such as invoice recipient name.
- Maintain a read model/projection updated via events.
- Use a data warehouse for cross-domain analytical queries.

The right choice depends on freshness, latency, consistency, and data permissions. Not every field justifies a per-request API call.

**Querying another service's internal tables turns the database schema into an implicit API lacking versioning and compatibility policies.**

## 7. Data Ownership Must Cover Writes, Migrations, and Semantics

Ownership is more than a team name in a service catalog.

An owner is accountable for:

- Business definitions of every field and status.
- Authority to create, update, delete, or adjust data.
- Schema migrations and backward compatibility.
- Constraints, indexes, and data retention.
- Data quality, auditing, and source of truth.
- Contracts published to consumers.
- Availability and freshness SLOs.
- Backup/restore and reconciliation.
- Communicating breaking changes and deprecations.
- Incident handling and remediation.

Other services can request changes via contracted APIs/commands or events. The owner decides whether the operation satisfies domain rules.

Example:

~~~text
Order Service
    |
    | Request inventory reservation
    v
Inventory API
    |
    +--> Check available quantity
    +--> Validate warehouse and SKU
    +--> Apply reservation policy
    +--> Write inventory transaction
    +--> Publish ReservationCreated
~~~

Order does not need direct `UPDATE` access to inventory tables. Inventory retains authority to enforce its invariants and audit trail.

## 8. Shared Database Users Are a Common Security Flaw

A single database account shared across services usually carries overly broad permissions:

~~~text
order-api       \
payment-api      \
inventory-api     +----> db_admin
reporting-api    /
batch-worker    /
~~~

If any service is compromised, an attacker can read or alter data across other domains.

Separate identities:

- Runtime role per service/domain.
- Dedicated migration role, used only inside controlled pipelines.
- Read-only role for approved tasks.
- Backup role with minimal needed privileges and restricted deletion.
- Operator/admin role with controls, MFA, and auditing.
- Per-environment credentials and workload identities where supported.

PostgreSQL permissions example:

~~~sql
-- Illustrative example: Order runtime role.
CREATE ROLE order_runtime LOGIN;
GRANT CONNECT ON DATABASE order_db TO order_runtime;
GRANT USAGE ON SCHEMA order_data TO order_runtime;
GRANT SELECT, INSERT, UPDATE
ON ALL TABLES IN SCHEMA order_data
TO order_runtime;

-- Do not grant privileges on payment_data or inventory_data.
~~~

This is conceptual. Real setups must configure default privileges for future objects, sequence permissions, schema ownership, role inheritance, and credential lifecycles according to your engine version and design.

**Never use superuser credentials for application runtimes.** Runtime and migration privileges must stay separate so an application bug cannot alter schemas or access unrelated domains.

## 9. Read Access Also Requires Ownership

Many teams restrict writes while ignoring the risks of broad read access to sensitive data.

For instance, Reporting may need aggregate revenue without needing card metadata or home addresses. Instead of granting `SELECT` on all Payment tables:

- Publish approved datasets.
- Mask or tokenize sensitive fields.
- Grant views with column-level access.
- Use aggregate/event contracts.
- Scope access by tenant and intended purpose.
- Audit privileged queries.

Being able to read a database does not authorize using that data for every purpose. Data classification, retention, and privacy policies still apply to projections and exports.

## 10. Migration Coupling: One Column Rename Can Break Many Teams

Suppose Payment renames a column:

~~~text
Before:
  payments.status

After:
  payments.payment_state
~~~

If Order, Reporting, and Support Dashboard query the table directly, the migration breaks multiple consumers at once.

A safer transition:

1. Add the new column to the schema.
2. Update the owner service to write/read compatibly during transition.
3. Expose the updated API/view/event contract.
4. Migrate consumers batch by batch.
5. Measure usage of the legacy field.
6. Confirm zero remaining consumers.
7. Drop the legacy field per deprecation policy.

This is the expand–migrate–contract pattern. It requires a compatibility window long enough for live consumer versions.

When consumers query tables directly, tracking who still uses a column is difficult. Moving to managed contracts makes usage and version adoption observable.

## 11. Database Migration Ownership

Each schema needs one team authorized to change it. Model:

~~~text
Database cluster
  |
  +-- order_db
  |     owner: order-domain
  |     migrations: order repository
  |
  +-- payment_db
  |     owner: payment-domain
  |     migrations: payment repository
  |
  +-- inventory_db
        owner: inventory-domain
        migrations: inventory repository
~~~

Rules:

- Every schema has a migration owner.
- Runtime services do not run DDL autonomously.
- Migrations are versioned inside the owning repository.
- Pipelines verify ordering and backward compatibility.
- Use expand–migrate–contract for rolling deployments.
- Keep backup/restore strategies ready before destructive changes.
- Control lock duration and production impact.
- Never allow external teams to alter an owner's schema just to fix an ad-hoc query.

When sharing a database cluster, the platform team can manage engine upgrades, backups, and capacity while domain teams manage their domain schemas. Document this split in the ownership model.

## 12. Cross-Domain Transactions and the Temptation of Shared Databases

A common argument for a shared database is needing ACID transactions across multiple tables.

Example:

~~~text
BEGIN
  INSERT order
  UPDATE inventory
  INSERT payment
COMMIT
~~~

Putting all three tables in one database makes the transaction look simple, yet it mixes three domains with distinct state machines and owners.

Ask:

- Is this truly a single invariant that must commit atomically?
- Do these facts belong to the same bounded context?
- Are external side effects involved?
- Are intermediate states acceptable?
- Can reservations, sagas, or an outbox handle coordination?
- Does the workflow need a domain orchestration owner?

With independent Order, Inventory, and Payment domains, a workflow can be:

~~~text
Create Order (PENDING)
      |
      v
Reserve Inventory
      |
      v
Authorize Payment
      |
      v
Confirm Order
      |
      +--> On failure: release reservation / compensate
~~~

This is a saga or multi-step workflow with compensating actions. It is more complex than a local transaction, yet preserves ownership and lets each domain enforce its own rules.

Not every distributed transaction demands a heavy saga; orchestration or choreography can fit depending on the workflow. What matters is designing intermediate states, timeouts, retries, idempotency, and compensation explicitly.

## 13. Transactional Outbox Instead of Reading Each Other's Tables

When a service needs to announce state changes, consumers should not poll or query source tables directly.

A common pattern:

~~~text
Order DB transaction
  |
  +--> INSERT orders
  +--> INSERT outbox_events
  |
  +--> COMMIT
          |
          v
      Outbox relay / CDC
          |
          v
      Message broker
          |
          +--> Inventory consumer
          +--> Notification consumer
          +--> Reporting consumer
~~~

The outbox record commits in the same transaction as the business mutation. A relay publishes events under the chosen delivery semantics. Consumers process idempotently and maintain their own projections.

Benefits:

- Consumers never read internal tables.
- Producers control event semantics.
- Delivery lag and retries are observable.
- Consumers do not deploy alongside database migrations.
- Data ownership becomes clearer.

An outbox alone does not guarantee end-to-end exactly-once processing. Publishes can repeat, so consumers must deduplicate or be idempotent; event contracts need event IDs, aggregate IDs/versions, and schema evolution policies.

## 14. Read Models and Controlled Data Replication

A consumer needing data across domains can build a read model:

~~~text
Order events --------+
Payment events ------+--> Projection builder --> Customer Order View
Shipment events -----+                         |
Customer events -----+                         v
                                               Query API
~~~

The read model is owned by the consuming team or an appropriate domain, backed by clear upstream contracts.

Specify:

- Which fields come from which sources.
- Freshness objectives and watermarks.
- Handling for late, duplicate, or out-of-order events.
- Rebuild/backfill and schema versions.
- Reconciliation with sources of truth.
- Access permissions and data minimization.
- Who owns fixing broken projections.

Copies can lag within an acceptable window. When a workflow needs authoritative financial or reservation decisions, query or delegate to the authoritative domain according to contract.

**A read model is not a second source of truth.** It is a purpose-built projection that is rebuildable and governed by freshness rules.

## 15. CQRS: Separating Write and Read Models Without Breaking Ownership

CQRS helps when the write model needs strict invariants while the read model serves queries aggregating multiple sources.

~~~text
Commands
   |
   v
Domain write model
   |
   +--> Own database
   +--> Outbox/events
              |
              v
         Read projections
              |
              v
            Queries
~~~

The write model owns state and validity decisions. The read model serves consumer queries.

CQRS does not mandate event sourcing or separate database servers. At small scale, one database with dedicated read views can suffice, provided ownership and write paths stay clear.

Do not adopt CQRS merely to avoid a SQL join. Weigh the added pipeline complexity, eventual consistency, backfills, monitoring, and data lifecycle costs.

## 16. Reporting and Analytics Should Not Arbitrarily Query OLTP Tables

Running reporting queries directly on transactional tables can cause:

- Full table scans and locks hurting API performance.
- Queries coupled to internal schemas.
- PII accessed beyond intended scope.
- Join logic duplicated across dashboards.
- Inconsistent results when tables update at different times.
- Lack of clear freshness or data lineage.

Alternatives:

- Dedicated reporting read replicas where suitable.
- CDC pipelines feeding a data warehouse.
- Domain events feeding analytical models.
- Published views with explicit owners and contracts.
- Scheduled snapshots/exports.

A read replica is still a copy of the database; if consumers depend directly on internal schemas, schema coupling persists. Define explicit contracts for datasets, views, or warehouse models.

## 17. Shared Databases and Performance Coupling

A shared database creates resource contention:

~~~text
Shared DB
  |
  +-- Order API: short OLTP transactions
  +-- Payment API: critical ledger writes
  +-- Reporting: long analytical scans
  +-- Batch jobs: large updates
~~~

A long-running report can consume CPU, I/O, memory, locks, or connections, driving up payment and order latency.

Mitigations:

- Bound connection pools per service.
- Offload analytical workloads to read replicas or a warehouse.
- Enforce query timeouts and resource governance.
- Apply proper indexing and partitioning.
- Avoid long-running transactions.
- Schedule batch jobs during suitable windows.
- Monitor locks, IOPS, CPU, replication lag, and connection saturation.
- Split clusters once isolation requirements justify it.

Still, resource tuning does not replace ownership. Two services with separate connection pools that still write to each other's tables remain coupled in schema and semantics.

## 18. Shared Databases Increase Blast Radius

A single incident can impact multiple domains:

- A broken migration prevents both Order and Payment from starting.
- A database failover disconnects all services at once.
- Compromised credentials expose multiple domains.
- A bad query locks shared tables.
- A batch delete wipes data belonging to multiple services.
- A schema change breaks multiple consumers.
- Exhausted quota or full storage halts writes system-wide.

Reduce blast radius with:

- Separate schemas and database roles.
- Quotas and connection limits.
- Workload isolation.
- Clear backup and restore ownership.
- Controlled maintenance/deployment windows.
- Separating database clusters by criticality.
- Independent failure domains where needed.

If Payment has higher criticality than Reporting, sharing a cluster may still be acceptable only with strict capacity isolation, backup policies, access boundaries, and recovery priorities.

## 19. Shared Databases and Testing

When tests across services share a database or schema:

- Tests depend on data left by other tests.
- Cleanup routines delete another team's test data.
- Migration ordering becomes brittle.
- Integration tests become slow and flaky.
- Parallel test execution becomes difficult.
- Test fixtures couple to the global schema.

Improvements:

- Dedicated databases/schemas per service or test suite.
- Ephemeral databases for integration tests where appropriate.
- Versioned migration fixtures.
- Contract tests for APIs and events.
- Synthetic test data and tenant isolation.
- Never use production PII in test environments without protective policies.
- Test migrations across both upgrade paths and compatibility windows.

A service may run integration tests against shared database engine infrastructure, but tests must clearly isolate the data and schema it owns.

## 20. Cases Where Sharing Database Infrastructure Still Makes Sense

Not all physical sharing is an anti-pattern. Reasonable cases include:

- Multiple isolated databases on one managed cluster to optimize cost.
- Separate schemas with strict ownership and distinct roles.
- A modular monolith where modules share a bounded context and owner.
- A read-only analytics user querying approved published views.
- A shared database platform managing engine, backups, monitoring, and patching.
- A small transitional system with a clear ownership roadmap.

Key conditions:

1. Every dataset has an owner.
2. Runtime roles follow least privilege.
3. Schema migrations have an accountable owner.
4. External services never mutate internal tables directly.
5. Consumers rely on APIs, events, or published data contracts.
6. Performance and failure isolation are measured.
7. A split roadmap exists as workload or criticality grows.

**Sharing a database server can be an infrastructure decision. Sharing write authority across domains is an architectural flaw.**

## 21. Spotting the Shared Database Anti-Pattern in Practice

Warning signs worth investigating:

- Repositories of multiple services query the same tables.
- Service A's migrations live in Service B's repository.
- Multiple database accounts hold owner/superuser privileges.
- Shared stored procedures are called and modified by multiple domains.
- One team cannot release while waiting for another team's migration.
- Database incidents routinely impact multiple domains.
- Tables contain columns spanning multiple bounded contexts.
- Services query the database directly to read another domain's data.
- Database triggers synchronize changes across services without contracts.
- No catalog identifies table/schema owners.
- It is impossible to tell which consumers rely on a column.
- A reporting query slows production APIs.
- Restoring one domain requires restoring the entire database.
- No audit identifies which service modified a record.

A single sign does not prove you must split the database immediately. Evaluate ownership, criticality, workload, and actual coupling.

## 22. Process for Inventorying Current Ownership

Start with an inventory table:

| Dataset/Table | Domain | Writer | Readers | Owner | Classification |
|---|---|---|---|---|---|
| `orders` | Order | Order API | Order, Reporting | Order team | Internal |
| `payment_ledger` | Payment | Payment API | Payment, Finance projection | Payment team | Restricted |
| `inventory_reservations` | Inventory | Inventory API | Inventory, Order projection | Inventory team | Internal |
| `customer_profiles` | Customer | Customer API | Customer, approved consumers | Customer team | Personal data |
| `search_documents` | Search | Search indexer | Search API | Search team | Derived |

This is illustrative. During a real inventory, identify:

- All schemas, tables, views, and procedures.
- Which service principals hold read/write grants.
- Query patterns and application dependencies.
- Migration history and owning repositories.
- Data lineage and event producers/consumers.
- Retention, backup, and restore dependencies.
- PII/financial classifications.
- Peak query volume and resource usage.

Gather evidence from database catalogs, query logs, IAM grants, code search, and deployment metadata. Never infer ownership from table names alone.

## 23. Classifying Access Permissions by Ownership

Reference permission matrix:

| Role | Typical permissions |
|---|---|
| Order runtime | DML on order schema per use cases |
| Payment runtime | DML on payment schema per domain rules |
| Reporting runtime | `SELECT` on published datasets/views |
| Migration pipeline | DDL as schema owner, restricted to release paths |
| Backup agent | Read/backup per policy, no arbitrary delete permissions |
| Operator | Time-bounded, audited support access |
| Local developer | Synthetic/test databases, no automatic production access |

Considerations:

- Role inheritance can accidentally grant overly broad permissions.
- Default privileges on newly created objects.
- Sequence permissions and stored procedures.
- Views may execute with owner privileges depending on engine settings.
- Row-level security must be tested against owner/bypass roles.
- Connection pooling must preserve proper database identity/tenant context.
- Secrets rotation and auditing.
- Break-glass emergency access must expire automatically.

**Separate schemas provide no real isolation if every service connects with the same admin credential.**

## 24. Strategy for Transitioning from a Shared Database to Clear Ownership

You do not need to split everything at once. Roadmap:

1. **Inventory:** identify tables, writers, readers, dependencies, and owners.
2. **Boundaries:** define which domain owns each fact and invariant.
3. **Stop new coupling:** ban new cross-domain writes; require owner approval for exceptions.
4. **Separate permissions:** create dedicated roles and narrow grants per domain.
5. **Publish contracts:** create APIs, events, or views for consumers.
6. **Move writes:** route write paths through the domain owner.
7. **Build projections:** migrate consumers to read models or events.
8. **Migrate schemas/data:** run verified backfill and incremental synchronization.
9. **Cut over:** establish a single write authority at a clear moment.
10. **Remove legacy access:** revoke direct read/write permissions once usage hits zero.
11. **Separate infrastructure:** move databases to separate clusters if needed.
12. **Observe:** verify SLOs, lag, query costs, and prevent regression.

Step 3 is vital: allowing new cross-domain writes while separating turns the migration into a moving target.

## 25. Strangler Pattern for Data Ownership

Migrate one table or capability at a time behind a facade:

~~~text
Consumers
   |
   v
Published Data/API Boundary
   |
   +---- legacy path ----> Shared Database
   |
   +---- new path ------> Domain-owned Database
~~~

Initially, the facade can read from the shared database. Once the domain owner takes over writes, the facade switches to the new API or projection.

Specify clearly:

- Which table is the source of truth in each phase.
- Who is allowed to write in each phase.
- How changes synchronize.
- When consumers migrate.
- How reconciliation runs before cutover.
- How to roll back if the target fails.
- When legacy permissions are revoked.

Never allow the facade to leave both paths writable indefinitely. It is strictly a transition mechanism.

## 26. Data Migration: Snapshots, Backfills, and Change Capture

Typical workflow:

~~~text
Legacy shared table
       |
       +--> consistent snapshot
       |
       +--> CDC/change log
                 |
                 v
           New domain database
                 |
                 v
          Backfill historical rows
                 |
                 v
          Apply incremental changes
                 |
                 v
          Reconcile keys and values
                 |
                 v
          Controlled write cutover
~~~

Prerequisites:

- Stable primary keys and tenant scope.
- Clear mapping for IDs, enums, nulls, and units.
- Engine-consistent snapshots.
- CDC checkpoints and ordering semantics.
- Idempotent imports/upserts.
- Handling for deletes and tombstones.
- Reconciliation of counts, keyed values, and business invariants.
- A cutover window with a write freeze or proven synchronization mechanism.
- Backups and rollback/compensation plans.
- Procedure to retire old writers.

Never validate a migration by row count alone. A table can match row counts while amounts, tenant mappings, or statuses are wrong.

## 27. Avoiding Dual Writes When Splitting Databases

A dangerous pattern:

~~~text
Order API
   |
   +--> write shared database
   |
   +--> write new order database
~~~

If the first write succeeds and the second fails, the two stores diverge. Retries can create duplicates. If ordered inversely, legacy consumers read stale or unsynchronized data.

Safer options depending on the scenario:

- Transactional outbox at the authoritative source with consumers updating the target.
- CDC from the legacy database to the new database.
- A single write authority with other systems acting as read-only projections.
- Durable change logs with checkpointed replay.
- Domain commands shifting write paths after cutover.
- Audited reconciliation and repair during the transition.

If dual writes are unavoidable, enforce idempotency, failure recovery, reconciliation, monitoring, and an explicit end date. Never treat two SQL calls inside one application method as atomic when they target two independent databases.

## 28. Handling Deletes and Historical Data

When migrating data, understand:

- Does CDC capture hard deletes?
- What are the semantics of soft deletes?
- How long are tombstones retained?
- Were any records deleted under privacy requests?
- Could historical snapshots resurrect deleted records?
- Do consumers need to know an entity was deleted?
- Are there legal holds or retention obligations?
- Can IDs ever be reused?

If the target loads an older snapshot without receiving delete events, it can resurrect records that should stay gone.

**Deletion is part of the data contract.** Inserts and updates are not the only changes requiring synchronization.

## 29. Transaction Boundaries After Separating Ownership

Once each domain owns its own database, transactions guarantee atomicity only within that boundary. Cross-domain workflows need explicit models:

- **Saga orchestration:** a coordinator drives steps and compensations.
- **Choreography:** services react to events per contract.
- **Reservation/hold:** a domain creates a temporary state with expiry to protect resources.
- **Idempotent commands:** retries do not create duplicate side effects.
- **Reconciliation:** detects and repairs mismatched final states.
- **Outbox/inbox:** maintains durability between databases and brokers.

Inventory reservation example:

~~~text
Order Created (PENDING)
      |
      v
Inventory Reserve
      |
      +--> RESERVED
      |       |
      |       v
      |    Payment succeeds
      |       |
      |       v
      |    Order confirmed
      |
      +--> REJECTED / timeout
              |
              v
         Order cancelled or retry policy
~~~

Reservations have clear expiries and state transitions. Order never directly updates a `reserved` column in Inventory's database.

## 30. Reporting Needs Cross-Domain Data Without Source Ownership

A data warehouse can ingest data from multiple domains:

~~~text
Order events ----+
Payment events --+--> Raw/Staging --> Curated warehouse --> BI
Inventory events-+
Customer events -+
~~~

The warehouse team can own transformations and analytical models, while domain owners retain ownership of source meanings. Establish contracts covering:

- Schema and semantic definitions.
- Freshness/watermarks.
- Deletion and correction events.
- Data classification.
- Lineage and source references.
- Reconciliation.
- Consumer access and retention.

Never let a BI dashboard patch source data just to make metrics line up. Discrepancies must be fixed at the proper domain owner or transformation owner.

## 31. When Is a Shared Database Still Acceptable?

Acceptable if:

- Modules belong to the same bounded context and owner.
- The application is effectively a modular monolith.
- Independent deploy/scale/security isolation is not yet needed.
- Schema ownership and migration processes are clear.
- Runtime access is restricted.
- Shared resource impact is measured and accepted.
- A roadmap exists to evolve as scale grows.

For example, a modular monolith with Order, Pricing, and Tax modules sharing one database transaction can be a good design if module boundaries are enforced and one team owns the whole.

A shared database becomes an anti-pattern when independent domains **read/write each other's internal tables and cannot evolve independently**.

## 32. Decision Matrix: Split or Keep Shared?

| Criterion | Can keep shared | Should separate ownership/database |
|---|---|---|
| Domain | Same bounded context | Different domains |
| Team | Same owner/lifecycle | Multiple teams with distinct responsibilities |
| Writes | One owning module | Multiple services writing |
| Transactions | Same internal invariants | Frequent cross-domain transactions |
| Security | Same classification/trust | Differing privileges or sensitive data |
| Scaling | Similar workloads | One workload degrades another |
| Releases | Shared release unit acceptable | Migrations/releases continually block each other |
| Failure domain | Shared failure acceptable | Needs separate isolation/DR |
| Data access | Clear module APIs | Cross-querying internal tables |
| Cost | Shared cluster saves cost with headroom | High contention/incident cost |

There is no absolute score. A single security or compliance requirement may force separation despite higher cost. Conversely, sharing a cluster may still work well if logical ownership and isolation are verified.

## 33. Example: Order and Payment

A shared schema:

~~~text
shop_db
  orders
  order_items
  payments
  payment_attempts
  refunds
  customers
~~~

Order API can `UPDATE payments.status`; Payment API can `UPDATE orders.status`. Reporting joins everything.

Problems:

- Unclear who decides final states.
- A Payment migration can break Order.
- Order can bypass refund/chargeback semantics.
- Credentials allow tampering with the ledger.
- Hard to audit who set `PAID`.
- A SQL transaction can mask an external provider side effect that already happened.

Clearer design:

~~~text
Order database
  orders
  order_items
  payment_reference
       |
       | API / events
       v
Payment database
  payment_attempts
  ledger_entries
  refunds
  provider_references
~~~

Order owns order lifecycle. Payment owns monetary transactions. Payment publishes events like `PaymentCaptured` or `PaymentRefunded` per contract; Order updates its projection/state through valid domain handlers.

When Order needs to display payment status, it can store a projection and update timestamp. When deciding a refund, it must invoke the Payment domain.

## 34. Example: Customer Data and Business Snapshots

A placed order must preserve the buyer's name and address at purchase time for invoicing and delivery. The customer's current profile may change later.

If Order always joins directly to the Customer table, historical invoices may display the new address instead of the address at transaction time.

Design approach:

- Customer service owns the live current profile.
- Order stores a snapshot of required fields at order placement per contract.
- The snapshot records appropriate source/version/timestamp metadata.
- Sensitive fields are protected and retained per policy.
- Subsequent profile updates do not mutate historical documents.

This demonstrates how **deliberate data duplication can be correct** when semantics are clear: the snapshot represents truth at order time, not a live mirror of the customer profile.

## 35. Example: Decoupling Shared Reporting Queries

A revenue report currently queries `orders` and `payments` directly on the OLTP database:

~~~sql
SELECT
    DATE(o.created_at) AS order_day,
    SUM(p.captured_amount_minor) AS captured_total
FROM orders o
JOIN payments p
  ON p.order_id = o.order_id
WHERE p.status = 'CAPTURED'
GROUP BY DATE(o.created_at);
~~~

Running this continuously on the transactional database hurts latency and couples Reporting to two domains' internal schemas.

Alternative approach:

1. Payment emits settlement/capture events.
2. Order emits order lifecycle events.
3. The warehouse ingests data per contract.
4. Transformations apply business rules and reconciliation.
5. Dashboards read curated datasets.
6. Domain owners confirm semantics; Finance confirms revenue rules.

Analytical queries still run, but on a system designed for analytical workloads with dedicated freshness and data-quality SLOs.

## 36. Testing Ownership Transitions

Verification should cover:

### Schemas and permissions

- Order's runtime role cannot write to payment tables.
- Payment's runtime role cannot write to order tables.
- Migration roles hold strictly scoped privileges.
- Views/roles do not inadvertently widen access.
- Tenant isolation remains intact.

### Data migration

- Row counts and keyed records match within scope.
- Amounts, currencies, statuses, and timestamps preserve semantics.
- Deletes/tombstones are handled.
- CDC introduces no gaps or uncontrolled duplicates.
- Backfill restarts remain idempotent.
- Cutover maintains a single write authority.

### Application behavior

- APIs/events remain compatible.
- Retries do not create duplicate side effects.
- Outbox/inbox and consumer offsets work properly.
- Cross-domain workflows handle timeouts and compensation.
- Read models meet freshness SLOs.

### Performance/resilience

- Query load does not overload sources.
- Connection pools are bounded.
- Database failover and restore are tested.
- Consumer backlogs can catch up.
- One domain failure does not trigger out-of-scope outages.

## 37. Runbook When a Service Writes to Another Domain's Database

1. Identify the actual principal, query, table, and operation.
2. Confirm which service owns the data and related business invariants.
3. Identify consumers/queries relying on the current schema.
4. Assess security impact and modified data.
5. Pause or restrict the write path if ongoing harm exists, following incident policy.
6. Capture audit evidence and transaction IDs.
7. Move the operation to the domain owner's API/command.
8. If data repair is needed, use an approved correction workflow.
9. Narrow grants and credentials after confirming no legitimate dependencies remain.
10. Add tests/policies to prevent recurrence.
11. Update the catalog, contracts, and runbooks.
12. Reconcile affected data and close the incident with evidence.

Do not abruptly revoke production permissions before understanding dependencies and having a mitigation plan; however, unusually broad grants must be assessed under security incident policy.

## 38. Anti-Patterns to Avoid

**1. One admin database user for every service.** One leaked credential compromises every domain.

**2. Multiple services writing to the same table.** No single owner controls invariants and final state.

**3. Directly querying another service's tables.** Internal schemas become implicit APIs.

**4. Shared stored procedures containing multi-domain business logic.** Ownership and versioning become murky.

**5. Database triggers syncing domains without contracts.** Side effects become hard to observe and test.

**6. Shared schemas without a migration owner.** One change can break multiple services.

**7. Merging transactions solely to avoid sagas.** Blurs domain boundaries and external side effects.

**8. Using a read replica while still relying on internal schemas.** Offloads primary load without fixing coupling.

**9. Running full-scan reporting on OLTP.** Analytical workloads cause contention.

**10. Dual writes without outbox/reconciliation.** Databases diverge on partial failures.

**11. Validating migrations with row counts alone.** Misses corrupted values, units, or tenant mappings.

**12. Granting broad read access because "reads are safe."** PII and financial data remain exposed.

**13. Treating a cluster as an ownership boundary.** Shared infrastructure does not mean shared data.

**14. Separate connection strings while still editing each other's tables.** Credential names do not create ownership.

**15. Moving schemas without moving migration history.** Obscures which version is authoritative.

**16. Leaving legacy writers running indefinitely.** Blocks finalizing migrations and revoking permissions.

**17. Resurrecting deleted records from old snapshots.** Violates tombstone and privacy deletion policies.

**18. Skipping post-cutover reconciliation.** Silent discrepancies linger undetected.

## 39. Data Ownership Design Checklist

1. Does every dataset/table have a documented domain owner?
2. Does every important field have documented semantics and a source of truth?
3. Which services are permitted to write, and why?
4. Do runtime roles follow least privilege?
5. Are migration roles separated from runtime roles?
6. Do other services access data via contracts or published projections?
7. Are cross-domain writes prevented or explicitly approved?
8. Does read access have data classification and stated purpose?
9. Do schema changes have an owner, compatibility window, and deprecation policy?
10. Do transaction boundaries match bounded contexts?
11. Are outbox/inbox or appropriate delivery mechanisms in place?
12. Do consumers enforce idempotency and handle duplicate/late events?
13. Do read models have freshness SLOs and lineage?
14. Are reporting workloads isolated from OLTP where needed?
15. Is database resource contention monitored?
16. Can backup/restore execute according to domain criticality?
17. Do migrations use snapshots, CDC, checkpoints, and reconciliation?
18. Is there a single clear write authority during cutover?
19. Are deletes/tombstones and privacy lifecycles preserved?
20. Are privileged reads/writes and data corrections audited?
21. Does the service catalog track owners, consumers, and data dependencies?
22. Do tests prove services do not write into other domains?
23. Do incident runbooks define who decides and who executes repairs?
24. Are boundaries reviewed when workload, team, or security boundaries shift?

## 40. Conclusion

**Sharing a database becomes a design pitfall when microservices access and mutate each other's domain data without clear ownership.** The result is tight coupling across schemas, transactions, security, performance, and releases, negating many of the benefits sought by splitting services.

A sustainable design requires:

- **One owner per source of truth:** the owner defines semantics, write permissions, migrations, and corrections.
- **Clear access boundaries:** services communicate through APIs, commands, events, or published read models.
- **Least privilege:** separate runtime, migration, reporting, backup, and operator identities.
- **Domain-aligned transactions:** use local ACID within a bounded context; use sagas/outbox/idempotency when workflows genuinely span domains.
- **Controlled migrations:** inventory, snapshot/CDC, backfill, reconciliation, cutover, and revoking legacy access.
- **Intentional infrastructure sharing:** one cluster can host multiple databases if logical ownership and isolation are enforced.

**Self-check question:** *If Order Service can directly `UPDATE payment_ledger` and Payment Service can modify `orders.status`, when a transaction enters a bad state or gets written twice, who holds authority to decide the correct data, which service is responsible for fixing it, and which consumers might break on the next migration?*

When the answers are backed by **data ownership, permissions, contracts, migration history, and audit evidence**, a system can share database infrastructure while preserving domain boundaries and data control.
