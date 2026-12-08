# Database per Service: Logical Data Isolation Does Not Mean Separate Physical Servers

> **Context:** Software Design Architecture → System Architecture → Microservices → Data Ownership.
>
> **Learning objective:** accurately explain the Database per Service pattern, distinguish data ownership boundaries from physical deployment isolation levels, choose an appropriate isolation level, prevent services from accessing each other's private data, understand cross-service transaction/query costs, and follow a roadmap from a shared-database system.

## 1. The problem to solve

A system split into multiple microservices where all services read, modify, and mutate the same tables **usually lacks true independent data boundaries**.

Suppose an e-commerce system has:

- **Order Service:** handles the order lifecycle and order statuses.
- **Inventory Service:** manages stock quantities, holds, and reservation releases.
- **Payment Service:** confirms payments, refunds, and reconciliation.
- **Catalog Service:** describes and publishes product information.

If Order accesses `inventory.reservations` directly and decrements stock itself, reservation rules leak into Order. Schema design changes in Inventory can break Order; multiple services can also mutate data in uncontrolled orders.

~~~text
             HIGH-COUPLING DESIGN

Order Service ----------+
Inventory Service ------+----> Shared database
Payment Service --------+       orders
Catalog Service --------+       reservations
                                payments
                                products

Multiple services can SELECT/UPDATE one another's tables.
~~~

In the **Database per Service** pattern, each service owns a **protected logical data store** containing the data and persistence rules over which that service has decision authority. Other services interact via **public APIs, commands, or integration events**, rather than querying or modifying internal data directly.

~~~text
          DATA OWNERSHIP BOUNDARIES

Order Service    ---> Order data owner
Inventory Service---> Inventory data owner
Payment Service  ---> Payment data owner
Catalog Service  ---> Catalog data owner

Order ---- ReserveStock command ----> Inventory
Order <--- ReservationConfirmed event - Inventory

No direct UPDATE privilege on Inventory's reservation table
from the Order application account.
~~~

**Key takeaway:** "per service" describes **data ownership, access permissions, and change lifecycle**, not a requirement that every service have an independent physical server.

## 2. What does Database per Service actually require?

A pragmatic understanding of the pattern:

1. **Each kind of data has a clear owner.** The owner defines schema, semantics, constraints, and update rules.
2. **Only the owner has write authority for authoritative data** within that scope. Consumers do not update another service's internal tables directly.
3. **Internal tables are not treated as public contracts.** Services communicate via published, versioned APIs/events.
4. **The owner's schema and migrations can evolve independently** within committed contract boundaries.
5. **Local transactions only protect data inside the authoritative boundary.** Workflows across services must handle partial success, idempotency, and uncertain outcomes.
6. **Access boundaries must be enforced**, not merely relied on as a convention that "this team shouldn't touch that table."

To achieve these goals, data for multiple services can run on the same database server/instance as long as the system establishes **enforceable logical isolation and access boundaries**.

### 2.1. Three questions that must be separated

**Question 1 — Who owns the data?** For example, Inventory owns reservations and sellable stock. The decision "may a unit of stock be held?" belongs to Inventory.

**Question 2 — How is direct access prevented?** You can use separate schemas with database roles/permissions, separate databases on the same DBMS instance, or separate instances.

**Question 3 — Where are physical resources deployed?** They may sit on the same VM, the same managed DB instance/cluster, different nodes, a dedicated cluster, or an independent managed service.

A team can answer questions 1 and 2 well without needing to invest in full physical isolation for question 3 right away.

## 3. Distinguishing isolation levels

### 3.1. Level 0 — Shared database and shared tables

~~~text
One DB instance
  └── application_db
        ├── orders       <- both Order and Payment modify
        ├── reservations <- both Order and Inventory modify
        └── payments     <- Order, Payment, Billing all read/modify
~~~

At this level, services directly know each other's internal schemas. Data may remain consistent if all changes are tightly coordinated, but independent deployment is weak; schema changes easily trigger lockstep changes.

Do not treat this as genuine Database per Service merely because each service has its own connection string or runs in a separate Docker container.

### 3.2. Level 1 — One database, separate schema per service

~~~text
                SAME DATABASE INSTANCE
                         |
                    application_db
                         |
         +---------------+----------------+
         |               |                |
     order_data      inventory_data    payment_data
         |               |                |
    orders table     stock_balance     payments table
    order_lines      reservations      payment_attempts
         |               |                |
    order_app role  inventory_app role  payment_app role

Each role only holds necessary privileges inside its own schema.
~~~

Advantages:

- Saves infrastructure effort, backup infrastructure, and resources while the system is small.
- Easy to use a shared DBMS and existing migration tooling.
- Can create real data boundaries if **database privileges are properly separated**.
- Easy transition from a monolith to a modular monolith or services with clear ownership.

Limitations:

- CPU, RAM, disk I/O, connection limits, logs/WAL, backup windows, and physical failure modes remain shared.
- Superuser/DB admin privileges, instance settings, and upgrades affect multiple services.
- A heavy query bug in one service can impact others (noisy neighbor).
- Same engine/version; hard to tune configuration per workload.
- If services are granted cross-schema read/write access, separate schemas are **just a naming convention**, not real isolation.

Some DBMSs define "schema" differently; do not assume PostgreSQL schema/permission mechanics apply verbatim to MySQL, SQL Server, or non-relational datastores.

### 3.3. Level 2 — Separate database on the same DBMS instance/server

~~~text
                SHARED DBMS INSTANCE
                        |
             +----------+----------+
             |          |          |
         order_db   inventory_db  payment_db
             |          |          |
         order_app  inventory_app payment_app
~~~

Here each service has its own database, but the databases run on one DBMS server or managed instance. This often provides clearer metadata and privilege boundaries than schemas within a single database, depending on the DBMS. Each service can have separate migrations, object names, and credentials.

**Yet hardware and operational resources remain shared.** Different database names do not mean CPU, memory, disk, backup storage, network, and failure domains are separated.

For example, PostgreSQL by default does not allow a standard SQL query to directly `JOIN` tables in another database over the same connection. However, mechanisms such as foreign data wrappers, `dblink`, or integration layers can still open links when permitted. Architecture must explicitly mandate **no access to each other's internal data**, rather than relying on direct querying being harder.

In some systems, "database" has semantics close to "schema"; verify on the DBMS in use.

### 3.4. Level 3 — Separate instance or cluster per service

~~~text
Order Service     -> Order DB instance/cluster
Inventory Service -> Inventory DB instance/cluster
Payment Service   -> Payment DB instance/cluster
~~~

Advantages:

- Better resource and failure domain isolation.
- Independent sizing, engine versions, maintenance windows, and scaling.
- Easier to apply backup/restore, network policies, and encryption tailored to sensitivity.
- Prevents a heavy Inventory query from exhausting the Order database's connection pool.

Trade-offs:

- More instances/clusters, metrics, alerts, backups, certificates, secret rotations, and incident runbooks.
- Higher infrastructure, operational, and administrative costs.
- Cross-service transaction and query problems remain; putting databases on separate machines **does not create** proper business contracts.
- If two services still share broad-privilege accounts or call each other directly to read raw tables, physical isolation does not guarantee application independence.

A separate instance can run on a managed cloud DB or virtualized infrastructure. It does not have to be a dedicated bare-metal physical machine per service.

### 3.5. Level 4 — Dedicated physical infrastructure/clusters

A service may have dedicated nodes, VPC/network segments, storage, backup systems, or deployment environments. This level may be needed for strict security, regulatory, throughput, high-sensitivity data, or failure isolation requirements.

That is an **infrastructure and risk-partitioning decision**, not a baseline prerequisite for Database per Service. Provisioning dedicated physical machines for every microservice is usually too expensive and hard to operate without real justification.

### 3.6. Isolation level comparison table

| Option | Logical ownership | Enforceable privilege isolation | CPU/I/O isolation | Independent DB upgrade/maintenance | Cost |
| --- | --- | --- | --- | --- | --- |
| Single DB, shared tables | Often ambiguous | Low | None | Low | Low |
| Single DB, schema per service | Yes, if ownership is enforced | Can be good with separate roles | None | Low | Low |
| Database per service on shared instance | Can be good | Can be good | None | Instance still shared | Low–medium |
| Instance/cluster per service | Can be good | Stronger at infrastructure level | Higher | Higher | Medium–high |
| Dedicated physical infrastructure | Can be good | Can be very high | Very high if properly configured | High | Highest |

"Can be" is the key phrase: **no infrastructure option automatically creates good data ownership** if applications still know about and update another service's internal data.

## 4. Database per Service is an ownership pattern, not just deployment

Suppose Order and Inventory have separate databases, yet every time an order is placed, Order sends direct SQL to `inventory_db` to update reservations. Topologically, they are in two different databases. In terms of domain ownership, Order is still controlling Inventory's data.

Conversely, suppose Order and Inventory have separate schemas in the same `application_db`, each service has its own role, and they communicate strictly via APIs/events. Even while sharing a DBMS server, **business and data access boundaries remain clear**.

### 4.1. Signs of genuine ownership

- Inventory is the sole authority to confirm a successful reservation.
- Order does not read or `UPDATE` internal reservation tables directly.
- Payment is the sole authority to determine valid authorize/capture/refund transactions.
- Catalog can change product storage structures without requiring Order to redeploy.
- All schema changes can be rolled out by the owner within compatible contracts.
- Other services may keep read copies, but must not mistake copies for the authoritative data source.

### 4.2. Direct read access can also create coupling

Some teams only forbid `UPDATE` while allowing all services to `SELECT` from each other's tables. This reduces unauthorized data modification, but **does not create change independence**:

- Dropping/renaming an Inventory column can break Order.
- Consumers can observe transient states of internal transactions.
- Inventory's data model becomes an unofficial public contract.
- Direct queries can put uncontrolled load on the owner's database.
- Broad read permissions create security and audit risks.

There may be cases requiring direct data access for migration, analytics, or controlled operations. However, classify those as **exceptions with a clear owner, expiration date, and permissions**, not the default business integration mechanism.

## 5. PostgreSQL example: schema per service

Suppose an organization wants to start with a single PostgreSQL instance and one application database while separating Order/Inventory/Payment responsibilities.

~~~text
postgres instance
  application_db
    schema order_data
      orders
      order_lines
    schema inventory_data
      stock_balance
      reservations
    schema payment_data
      payments
      payment_attempts
~~~

In principle, the Order application only has permissions on `order_data` tables; Inventory only on `inventory_data`; and similarly for Payment.

### 5.1. Example creating roles/schemas

Illustrative SQL:

~~~sql
-- Role used to own the schema, not used for application traffic.
CREATE ROLE order_owner NOLOGIN;

-- Login role used by Order Service.
-- Credential provisioning must be managed by secret management.
CREATE ROLE order_app LOGIN;

CREATE SCHEMA order_data AUTHORIZATION order_owner;

-- Allow Order to access required objects.
GRANT USAGE ON SCHEMA order_data TO order_app;

-- Execute after tables have been created by migrations.
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA order_data
TO order_app;
~~~

In practice, you must also address permissions on sequences, default privileges for future tables, migration ownership, database connection privileges, `search_path`, extensions, and default privileges on other schemas. The example above is not a complete hardening configuration.

**Do not grant superuser, admin, or write permissions across all schemas to application services** just so every SQL query "works." Especially do not share one all-powerful database account across all services.

### 5.2. Granting rules

| Role | Typical privileges | Should NOT have |
| --- | --- | --- |
| `order_app` | DML on `order_data` and truly needed technical privileges | `UPDATE` on `reservations`/`payments` tables |
| `inventory_app` | DML on `inventory_data` | `UPDATE` on `orders` or `payments` |
| `payment_app` | DML on `payment_data` | `SELECT` on unnecessary Order personal data |
| `order_migrator` | DDL within `order` schema/objects | DDL on `inventory_data` |
| `db_operator` | Controlled and audited operational privileges | Use as application runtime account |

Each service can use two credential sets: minimal runtime credentials and migration credentials with DDL privileges within its owned scope. Migration credentials should not appear in regular application traffic.

### 5.3. Example testing cross-boundary permissions

A staging test can verify that the `order_app` account cannot modify `inventory_data`:

~~~sql
-- Connect as order_app and run a non-production test without altering production data.
SELECT *
FROM inventory_data.reservations;
~~~

If policy mandates no cross-schema access, this query must be denied by permissions even though the table exists. When writing permission tests, execute them in an appropriate test environment with synthetic data to avoid leaking real data.

Do not rely solely on verifying that Order "doesn't have that SQL query in source code." Tomorrow a change or injection bug could introduce a new access path; **database privileges are an independent layer of defense**.

### 5.4. Separate schemas do not protect against shared-instance failures

If all three schemas share a PostgreSQL instance, a heavy query or a transaction holding unreasonable locks/resources in Inventory can consume instance CPU, I/O, or connection limits, affecting Order and Payment. Likewise, a full disk or instance failover affects every schema.

Therefore, distinguish:

- **Logical isolation:** who can read/write which objects.
- **Resource isolation:** who consumes CPU, memory, disk I/O, connections.
- **Failure isolation:** which services are impacted when one component fails.
- **Administrative isolation:** who upgrades versions, backs up, restores, and changes configuration.
- **Security isolation:** credentials, encryption keys, network, audits, admin rights.

Schema per service primarily solves **ownership and logical privileges**, and does not automatically provide all remaining isolation dimensions.

## 6. Example: separate databases on the same DBMS instance

~~~text
Managed DB instance: commerce-db-instance
    |
    +-- orders_db
    |     +-- orders
    |     +-- order_lines
    |
    +-- inventory_db
    |     +-- stock_balance
    |     +-- reservations
    |
    +-- payments_db
          +-- payment_attempts
          +-- refunds
~~~

Applications have connection strings and credentials dedicated to their own database. Each service owns its own migrations and tables. These databases may still share the same compute instance, storage, network quota, backup facility, and maintenance window.

**Do not call this "a separate database server per microservice,"** since one instance can still host many databases. Even if infrastructure uses a multi-node cluster, separate databases do not automatically reside on separate nodes/storage.

### 6.1. Why choose a shared instance?

- System load is still low and you want to avoid provisioning many small managed DB instances.
- Operations lacks staffing to manage dozens of separate clusters.
- Data shares similar backup/availability requirements.
- You want to enforce data ownership before optimizing physical isolation.
- You need to evolve from a monolith module by module without massive infrastructure churn.

### 6.2. When to upgrade to a dedicated instance?

- One service's workload saturates CPU/I/O or connection limits on the shared instance.
- Payment holds sensitive data requiring stricter security/audit controls.
- A service needs distinct RPO/RTO, replication topology, engine version, or maintenance window.
- Restoring one database could disrupt another service's workload.
- Data volume or query patterns differ drastically, e.g., time-series/analytical vs. OLTP.
- Measured SLOs justify isolating incidents, blast radius, or performance.

These are verifiable reasons. **Do not split physically just to put more database icons on an architecture diagram.**

## 7. Multi-model databases and polyglot persistence

Database per Service allows each service to consider an appropriate storage type, but it does not mandate a different engine for every service.

Example:

| Service | Primary need | A potentially suitable choice |
| --- | --- | --- |
| Order | Transactions and queries by order status | Relational OLTP |
| Inventory | Atomic reservations, invariant control | Relational OLTP or datastore with suitable atomic ops |
| Catalog | Flexible product data, filtering | Relational/document + search projection |
| Recommendation | Recommendation links or vector retrieval | Suitable search/vector tool |
| Analytics | Large aggregations, reporting queries | Data warehouse/OLAP |
| Notification | Delivery schedules and processing status | Relational + queue/broker |

Do not default to picking a new datastore technology just because "microservices need polyglot." Every additional engine adds a system requiring backups, observability, patching, security, and knowledgeable operators.

**Principle:** choose engines based on invariants, latency, scale, transaction/replication capabilities, and operational cost—not by microservice count.

## 8. Data ownership vs. data location

A record may have multiple copies in a system, yet only one context has authority to determine its authoritative value.

For example, Catalog owns current product descriptions. Order needs to preserve the name, price, and tax applied at purchase time for order history. Thus Order can store `ProductSnapshot` inside `order_data`.

~~~text
Catalog (source of truth for current product description)
      |
      +-- ProductPublished/ProductUpdated event
      |
      v
Order (stores immutable PurchasedItemSnapshot at order placement)
      |
      v
Order history independent of current Catalog description
~~~

Product name data may appear in both Catalog and Order, but that does not mean both share authority to edit the "current product." Order owns the order snapshot; Catalog owns the current description.

### 8.1. Shared identifiers do not mean shared tables

Multiple contexts use `customerId` or `productId` as references. This is reasonable if the identifier is a stable contract. However, Order does not need to import `CustomerEntity` or directly `JOIN` Customer tables to inspect all internal states.

### 8.2. Snapshots and caches need a freshness policy

A service holding a read copy of another service's data must clarify:

- Which business decision uses the copy?
- How much staleness is acceptable?
- Who publishes updates?
- If events are delayed or lost, how is it detected?
- Is there a rebuild/read-model backfill mechanism?
- If a decision requires the latest data, must the owner be queried before committing?

Do not use a stale stock cache to confirm reservations when the invariant requires exact quantities, unless the design uses quotas/escrow or proper ownership semantics.

## 9. Why not directly JOIN tables of two services?

In a monolith, a SQL `JOIN` across `orders` and `inventory` tables is convenient. Once boundaries are split, letting Order connect directly to Inventory's database to `JOIN` creates **data coupling**, especially if queries use Inventory's internal table/column names.

~~~text
Avoid in application flows:

Order Service
    -> SELECT ... FROM order_data.orders o
       JOIN inventory_data.reservations r ON ...
~~~

The query might be valid SQL inside a shared database, yet it violates ownership if Order does not own `inventory_data`. A schema change in Inventory becomes a breaking change for Order without passing through an API contract.

### 9.1. API composition

For queries needing reasonably fresh current data, an API composition layer can call multiple services and merge results:

~~~text
Order Detail API
   |
   +-- Order Service: order snapshot/status
   |
   +-- Inventory Service: publishable reservation status
   |
   +-- Payment Service: publishable payment status
   |
   v
Combined response for UI
~~~

Advantage: preserves clear ownership. Trade-off: additional network calls, latency, partial failures, and risk of N+1 requests. Requires batching, caching, timeout budgets, and graceful degradation.

### 9.2. CQRS / read models / materialized views

For dashboards or frequent aggregate queries, build a dedicated read model from public events:

~~~text
OrderConfirmed event ------+
                           |
PaymentCaptured event -----+----> Reporting Projection
                           |             |
StockReserved event -------+             v
                                   reporting_read_model
~~~

The projection has its own query-optimized schema. It does not become an authoritative decision point replacing Order/Payment/Inventory.

You need event IDs, versions, idempotent consumers, replay/backfill, lag metrics, and reconciliation. When a read model lags, dashboards can display a last-updated timestamp or a staleness indicator.

### 9.3. Data warehouse / analytics

Cross-domain reporting and analytical pipelines can ingest data via events/CDC or governed pipelines, rather than having business services query across production tables in real time.

With CDC, remember it is still a **data contract**: select which changes are published, manage schema compatibility, classify sensitive data, and define lifecycle and recovery. Do not automatically grant consumers read access to every internal table just because "CDC is easier than an API."

### 9.4. Do not turn every JOIN into hundreds of HTTP calls

A design where every Order line item calls Catalog and Inventory individually can suffer from the N+1 network problem. Use immutable snapshots, batch endpoints, read models, or redesign display responsibilities. The goal is to **replace hidden schema coupling with stable contracts**, not replace one SQL `JOIN` with an uncontrolled cascade of REST calls.

## 10. Transaction boundaries: a critical consequence of Database per Service

In a local database, a transaction can update multiple tables and roll back atomically. When data is owned by different services, an Order SQL transaction **does not automatically guarantee** that Inventory and Payment commit simultaneously.

Checkout example:

~~~text
1. Order creates PENDING order.
2. Inventory reserves stock.
3. Payment authorizes/captures per policy.
4. Order transitions to CONFIRMED.
5. Notification sends confirmation event.
~~~

What can happen:

- Inventory reserves stock, but Payment declines.
- Payment succeeds, but the response is lost.
- Order commits, but the Notification event is not yet published.
- One service is offline when the next step begins.
- Messages are delivered redundantly or out of order.

Database per Service makes these boundaries visible. It is not the sole cause of partial failures; **networks and distinct transaction scopes inherently introduce those possibilities**.

### 10.1. Do not implicitly stretch a transaction across services

A problematic implementation opens an Order DB transaction, holds locks, and calls Inventory and Payment over HTTP inside that transaction. When downstream slows down, Order holds DB connections/locks for a long time and can exhaust pools.

~~~text
Avoid:

BEGIN ORDER TRANSACTION
  INSERT order
  HTTP -> Inventory reserve (waiting)
  HTTP -> Payment capture (waiting)
COMMIT ORDER TRANSACTION
~~~

This does not yield atomicity across three databases. It only prolongs the local transaction and adds failure coupling.

### 10.2. Keep local invariants inside the owner

Inventory must protect the invariant "confirmed reservations do not exceed reservable quantity" inside Inventory's transaction or atomic mechanism. Order sends `ReserveStock` and receives the result; it does not compute stock by mutating Inventory tables directly.

~~~text
Order                            Inventory
  | ReserveStock(sku, qty, key)      |
  |--------------------------------->|
  |                                  | local transaction
  |                                  | check + hold stock
  |                                  | commit
  |<---------------------------------|
  | RESERVED / OUT_OF_STOCK / UNKNOWN |
~~~

This lets Inventory change its schema or algorithm without Order accessing those internals.

### 10.3. Sagas and state machines for cross-domain workflows

A long-running flow can be managed with Saga orchestration or choreography, depending on complexity.

~~~text
ORDER_PENDING
    |
    v
STOCK_RESERVED
    |
    +-- Payment succeeded --> ORDER_CONFIRMED
    |
    +-- Payment failed -----> RELEASE_RESERVATION
                                 |
                                 v
                            ORDER_FAILED
~~~

A Saga is not a cross-service ACID transaction. It models a sequence of steps, intermediate states, and compensations, enabling deliberate handling of partial failures. Compensations like refunding or releasing a reservation are **new business operations**, not rolling back history as if it never happened.

### 10.4. Transactional outbox and eventual consistency

When a service updates its own database and must emit an integration event, there is a risk that DB commit succeeds while broker publishing fails. Transactional Outbox solves this by writing business data and an outbox record **in the same local transaction**. A dispatcher later forwards events to the broker.

~~~text
Order DB transaction
   +-- update order status
   +-- insert outbox event
COMMIT

Outbox dispatcher -> Message broker -> Consumer
~~~

The dispatcher can publish duplicates, so consumers need idempotency/deduplication. Outbox solves DB-scoped atomicity and more reliable event delivery—it does not create one atomic transaction across all services.

## 11. Ownership and high-sensitivity data

Payment and Identity often contain data needing stricter access policies than Catalog. Isolation levels should be selected based on **data classification and threat model**.

Define:

- Encryption in transit and at rest; who manages keys?
- Which roles/service accounts may read sensitive fields?
- Who is authorized to run migrations/restores/snapshots?
- Network isolation between database endpoints and application pods.
- Secret rotation, credential scope, and auditing.
- Policies for retention, deletion, subject-access requests, and replicated data.
- Do logs, events, read models, or backups contain sensitive data?

If Payment uses a dedicated instance yet its events broadcast full card/payment payloads to every consumer, physical isolation does not solve data minimization. Integration contracts must limit data to what is required.

### 11.1. Least privilege

Each application role should receive minimal privileges scoped to the exact schema/database and operations required. A database migration role may hold DDL privileges, but must not be used for runtime requests. Services must not receive admin privileges for "maintenance convenience."

### 11.2. Network segmentation complements DB permissions

Network policies reduce unwanted connectivity paths, but **do not replace database permissions**. A misconfigured service or overly broad login credential can still cause damage without permission boundaries. Defensive layers should reinforce one another.

## 12. Resource isolation and noisy neighbors

When multiple databases share one DBMS instance, they can share:

- CPU cores and scheduler.
- RAM/buffer cache.
- Storage throughput, IOPS, and disk latency.
- Connection/session limits.
- WAL/transaction logs, replication bandwidth.
- Backup/maintenance windows.
- Failover/switchover procedures.
- Network throughput and egress.

A heavy Catalog analytics query running on a shared instance can spike Inventory transaction latency. Inventory might also hold many connections, starving Order of DB sessions.

### 12.1. Measures when sharing an instance

- Per-service connection pools with explicit max sizes so aggregate connections never exceed DB limits.
- Query timeouts, statement timeouts, and long-transaction limits as supported by the engine.
- Indexing, query plan monitoring, and slow-query alerting.
- Separating read replicas or analytical workloads where appropriate.
- Resource quotas/workload groups if supported by engine and infrastructure.
- Alerts for CPU, I/O, memory, lock waits, storage utilization, and connection saturation.
- Capacity planning when scaling pods: each pod holds its own DB pool.
- An escalation mechanism to move services with divergent load profiles onto dedicated instances.

If a shared DB instance has a limit of 1,000 connections and you run 30 Inventory pods with max pool 40, Inventory alone could open up to 1,200 connections under load; evaluate the entire fleet, not just a single pod.

### 12.2. Does a separate instance mean complete isolation?

Not absolutely. Two instances can still share a cloud region, availability zone, network, storage service, or control plane, creating common-mode failures. Isolation must be assessed against real fault domains, not just diagrams with two DB icons.

## 13. Backup, restore, and data recovery

Database per Service clarifies backup/restore ownership, though many separate databases can raise operational overhead.

### 13.1. RPO and RTO

- **RPO (Recovery Point Objective):** maximum tolerable data loss measured in time.
- **RTO (Recovery Time Objective):** target time to restore service operation.

Order, Payment, and Analytics can have different needs. Putting everything on one shared instance subjects backup/restore and failover to shared constraints.

### 13.2. Restoring only one service

When Order restores to a past snapshot while Payment remains at present time, workflows can enter diverged states:

~~~text
Payment: captured transaction T
Order: restored to before T was recorded
~~~

Restoring one separate database **does not automatically restore cross-service consistency**. You need reconciliation, event replay, audit logs, and rules to establish the authoritative source for each decision.

### 13.3. Logical restore vs. physical restore

With schema per service, restoring a single schema can be trickier than restoring an entire instance, depending on DBMS and backup tools. With separate databases/instances, recovery independence improves, though you still must account for WAL/transaction logs, snapshot granularity, and event dependencies.

Rehearse restores and reconciliation; do not merely verify that backup jobs report success.

## 14. Schema migrations should not force lockstep deployments

A major benefit of data ownership is that the owner can change its internal schema without consumers changing code as long as public contracts remain intact.

For example, Inventory wants to move from a simple `stock_balance` table to a `stock_ledger` + `reservation` model. If Order calls the `ReserveStock` API, changes happen internally. If Order runs `SELECT` directly on `stock_balance`, migrations break coupling.

### 14.1. Expand → migrate → contract

Common workflow:

1. **Expand:** add new schema fields/tables/indexes while old versions continue working.
2. **Migrate:** migrate data; code supports reading/writing compatibly.
3. **Contract:** once old versions are retired, remove legacy structures.

Adapt to each engine and migration type. Some `ALTER TABLE` statements lock tables or consume heavy resources; separating owners manages coordination risk, though operational concerns remain.

### 14.2. Migration identity and DDL privileges

The application runtime role should not necessarily hold `ALTER`/`DROP` privileges on the schema. Use a managed migration account with scoped privileges and release controls. An Order pipeline must not arbitrarily alter Inventory schemas.

### 14.3. External contracts must stay stable

Renaming `inventory.reserved_qty` should not force Order code changes. However, changing the meaning of `ReserveStock` or outcome statuses **is a contract change**, requiring versioning, migration, and consumer tests. Logical data isolation does not permit providers to silently change API semantics.

## 15. Does every single service truly need its own database?

Not every service holds persistent state:

- An API Gateway can be largely stateless.
- A notification service may need a queue and a delivery status table.
- A pure computation service may need no database at all.
- A projection/search service may own an index without being a source of truth.
- Multiple modules within one bounded context can deploy together and share one owner-managed database.

Database per Service does not mean **every process must buy a separate DB instance** or every class/module gets a schema. The unit should follow **data ownership and business capability autonomy**.

### 15.1. Avoid per-table nanoservices

Splitting `OrderTableService`, `OrderLineTableService`, and `OrderStatusTableService` simply to put one table per "database per service" fragments order creation. Every invariant of the order aggregate would require coordinating across network calls.

If tables jointly protect an invariant, change for the same reason, and update in the same transaction, they usually belong within the same owner or aggregate boundary. Do not slice one domain entity into multiple microservices just to maintain a 1:1 ratio of "services and DBs."

## 16. Trade-offs vs. the Shared Database Pattern

| Criterion | Shared DB and shared tables | Ownership-based Database per Service |
| --- | --- | --- |
| Cross-domain JOIN queries | Easy within one SQL query | Requires API composition/projections/analytics |
| Multi-table transactions | Atomic inside one DB | Within owner only; cross-service needs workflows |
| Schema changes | Many consumers impacted | Owner evolves internal schema more independently |
| Data ownership | Easily ambiguous | Clear with strong permissions and contracts |
| Independent deployment | Can suffer coordinated deploys | Independent when contracts stay compatible |
| Initial operational simplicity | Often simpler | Adds permissions, migrations, and integration |
| Communication latency | Local JOINs/transactions fast | Can add network hops and eventual consistency |
| Fault isolation | Shared DB shares failure domain | Depends on physical deployment level |
| Engine choice per workload | Restricted | More flexible when justified |
| Total cost | Low in small systems; coupling grows with scale | Higher upfront investment; lower coupling when well designed |

There is no absolute winner. A modular monolith with clean module boundaries and a shared database can outperform premature microservices in early stages. Choosing microservices means accepting distributed coordination costs in exchange for independent change, scale, ownership, or resilience.

## 17. Roadmap from shared database to Database per Service

Suppose a system currently has `commerce_db` containing `orders`, `customers`, `inventory`, `payments`, and reporting tables queried together by multiple services.

### Step 1 — Draw a data ownership map

List every table/aggregate and ask:

- Who owns the business rules?
- Who currently writes?
- Which consumers read directly and why?
- Which JOINs/transactions cross prospective ownership boundaries?
- Are there sensitive data or regulatory requirements?
- Which recent schema changes broke which services?

Start with a domain that has clear ownership and invariants, such as Inventory reservations.

### Step 2 — Choose data boundaries by domain

Group data by bounded context/business capability, not by splitting individual CRUD tables. `Order` and `OrderLine` can share an aggregate; `StockBalance` and `Reservation` belong under the same owner if they guard a shared invariant.

### Step 3 — Publish APIs/events first

Replace consumers running direct `SELECT` on Inventory tables with query APIs, batch APIs, or suitable read models. Replace direct `UPDATE` paths with `ReserveStock`/`ReleaseStock` commands carrying outcome contracts and idempotency.

You do not need to move databases to separate servers immediately. **First eliminate dependencies on internal schemas.**

### Step 4 — Separate roles and logical schemas/databases

Create per-service runtime/migration roles and narrow cross-service privileges. Once consumers move to contracts, revoke direct read/write permissions on owner tables.

Test in staging first with a rollback plan; if legacy consumers still rely on direct privileges, an abrupt `REVOKE` can cause downtime.

### Step 5 — Migrate data if needed

If separating into dedicated databases:

1. Provision target databases/instances and configure security/backups.
2. Backfill data via consistent snapshots or appropriate migration tooling.
3. Sync ongoing changes during transition with auditing/watermarks/CDC as needed.
4. Run data checks and invariant verification.
5. Switch authoritative writer ownership under a safe cutover plan.
6. Verify readers, rollback strategy, and in-flight events/operations.
7. Remove legacy paths only after confirming zero remaining dependent consumers.

Do not assume direct "dual write" to two databases is safe. If one write succeeds and the other fails, divergent state must be resolved. Use outbox/CDC/controlled cutover or proper protocols rather than uncoordinated double writes.

### Step 6 — Migrate aggregated queries

Dashboards that previously joined multiple tables can switch to reporting projections or a data warehouse. Specify freshness and rebuild mechanisms instead of letting services directly read each other's separate databases again.

### Step 7 — Measure and physically isolate based on evidence

Keep databases on a shared instance while capacity and risk remain acceptable. Move Inventory/Payment to dedicated instances when SLOs, security, throughput, RPO/RTO, or noisy neighbors provide concrete justification.

## 18. Worked example: Checkout with Order, Inventory, and Payment

### 18.1. Owned data structures

~~~text
Order Service
  order_data
    orders
    order_lines
    order_outbox

Inventory Service
  inventory_data
    stock_balance
    reservations
    inventory_outbox

Payment Service
  payment_data
    payment_attempts
    refunds
    payment_outbox
~~~

These schemas can live inside one PostgreSQL `application_db` on a shared instance. Each service account may write only its own schema. Later, Payment can move to a separate database/instance without changing business contracts.

### 18.2. Processing flow

~~~text
Client -> Order: PlaceOrder(key=K)
              |
              v
          Order PENDING
              |
              v
          Inventory.reserve(orderId,sku,qty,key)
              |
       +------+------+
       |             |
    RESERVED      OUT_OF_STOCK
       |             |
       v             v
  Payment.authorize  Order FAILED
       |
  +----+---------+
  |              |
SUCCESS       FAILED / UNKNOWN
  |              |
  v              v
CONFIRMED    COMPENSATE / RECONCILE
~~~

Order does not need to know the internal tables inside Inventory or Payment; it must know the **business state contract and failure behaviors**.

### 18.3. Invariants to preserve

- Inventory does not reserve beyond sellable stock per policy.
- Payment does not double-charge the same transaction intent.
- Order does not report `CONFIRMED` without evidence that prerequisites succeeded.
- When Order transitions state, corresponding events are not unrecoverably lost.
- When releasing a reservation or refunding is needed, compensation is idempotent and trackable.

Invariants are protected inside each owner and coordinated via workflows—not by Order directly modifying tables belonging to the other two services.

### 18.4. When Payment times out

Payment may have authorized successfully while the response was lost. Order must mark an uncertain state, query by `paymentId`/idempotency key, or await verification events—rather than assuming `"FAILED"` and charging again under a new key.

This is a practical consequence of data boundaries and network failures: Database per Service cannot turn a timeout into a guaranteed transaction result.

## 19. When may a service keep a copy of another service's data?

A consumer may need fast queries or resilience when a producer is temporarily unreachable. It may maintain its own read model if:

- The authoritative source is clearly identified.
- Data is replicated via APIs/events/CDC under an explicit contract.
- Acceptable freshness/staleness is published.
- Event ordering/versioning/idempotency and a rebuild path exist.
- Sensitive data erasure/masking and retention synchronization rules exist.
- The consumer does not confuse the read model with authority to write to the source.
- Decisions needing strong consistency still go to the owner or use an appropriate authorization mechanism.

For example, Recommendation stores `ProductDisplayProjection` to recommend items. It must not edit `ProductCatalog` tables or become the official pricing authority.

### 19.1. Read replicas differ from distributed multi-master

Allowing any service to mutate the same data object and merge after network recovery is a vastly different concurrency/consistency choice. If true multi-master is required, it demands conflict resolution, invariants, and tailored data models—it is never an implicit consequence of Database per Service.

## 20. Testing data boundaries

Meaningful tests check more than whether an API returns 200; they verify ownership and failure behavior.

### 20.1. Database privilege tests

- `order_app` cannot `SELECT`/`UPDATE` private `inventory_data` tables under configured policy.
- `inventory_app` cannot modify `orders`/`payment_attempts`.
- Runtime accounts lack unnecessary DDL privileges.
- Each service's migration pipeline alters only its owned schema/database.
- No all-powerful shared credentials are copied into deployments.

### 20.2. Independent release tests

- Renaming an internal column in Inventory requires no rebuild/redeploy of Order when public contracts remain unchanged.
- Run consumer/provider contract tests across mixed API versions.
- Expand/migrate/contract migrations do not break older running pods.
- Rolling back Inventory does not require rolling back Order due to direct schema coupling.

### 20.3. Transaction and network failure tests

- Inventory commits a reservation, then the response is lost.
- Payment succeeds, then the event is delivered twice.
- The broker temporarily goes down after an Order DB commit.
- Order receives out-of-order and duplicate events.
- Saga compensation fails, retries idempotently, and triggers alerts.
- One service loses its database while unrelated services continue operating within independent scopes.

### 20.4. Resource isolation tests

- How does a heavy Catalog query affect Order when sharing an instance?
- Are database connection limits exceeded during pod autoscaling?
- How many services are simultaneously impacted by a shared-instance failover?
- When moving Inventory to a separate instance, do SLOs/backups/restores improve as expected?
- Does backing up and restoring one DB break alignment with external event streams?

## 21. Monitoring and operational accountability

A service should have an owner for both its data and related incidents. Suggested metrics:

| Category | Signals | Question |
| --- | --- | --- |
| Database access | Audit logs, denied cross-schema accesses | Is a consumer breaching boundaries? |
| Query | p95/p99 duration, slow queries, lock waits | Are internal rules/queries causing contention? |
| Connections | Active, idle, waiting, max, per-pod | Is autoscaling exhausting DB sessions? |
| Capacity | CPU, RAM, IOPS, disk throughput | Is there a noisy neighbor on the shared instance? |
| Reliability | DB failover, error rate, lag | How many owners does a single incident hit? |
| Migration | Failed migrations, long locks | Are releases truly independent? |
| Events | Outbox backlog, consumer lag, duplicate rate | Are cross-service projections converging? |
| Workflow | Aged `PENDING` items, reconciliation drift | Are partial failures getting resolved? |
| Backup | Last successful backup, restore drills, RPO/RTO | Can reliable state be recovered? |
| Security | Secret age, permission changes, abnormal reads | Is least privilege maintained? |

Split metrics by service, database, schema, and instance whenever possible. When three services share an instance, an instance-wide CPU alert must help pinpoint which workload drives the load and which owner collaborates on remediation.

## 22. Choosing an isolation level based on criteria

Build a checklist for each service:

| Question | If answered "yes" | Decision impact |
| --- | --- | --- |
| Does sensitive data need dedicated isolation? | Payment/Identity may require tight boundaries | Consider dedicated instance/network/keys |
| Are there strict SLOs/latency targets? | Inventory gates checkout | Consider capacity and failure isolation |
| Does workload differ heavily from others? | Search/analytics can be heavy | Separate workload/engine or instance |
| Are strong transactions needed across internal tables? | Reservation + stock | Keep under one owner; do not split by table |
| Does internal schema change frequently? | Inventory evolves rapidly | At minimum enforce logical ownership and contracts |
| Are dozens of consumers joining the tables? | High data coupling | Prioritize API/read-model migration |
| Does a platform team run many DBs? | Strong automation exists | Splitting instances/clusters is easier |
| Is budget tightly constrained? | Small system, low load yet | Start with logical schemas/databases on a shared instance |
| Do RPO/RTO requirements differ? | Payment needs specialized recovery | Consider independent backup/replication |

Do not simply score "schema" or "instance" as universally best. Decisions must balance **business invariants, risk level, operational capability, cost, and growth roadmap**.

## 23. Common misconceptions

### Misconception 1 — "Database per Service requires one physical server per service"

False. The fundamental boundary is logical data ownership and access control. Multiple schemas/databases can coexist on one DBMS instance. Dedicated servers/clusters are an advanced infrastructure isolation tier, not the definition of the pattern.

### Misconception 2 — "Separate schemas are enough, even if every service has superuser"

False. If every service can read/write all schemas, isolation is purely honor-based and easily broken. Least privilege and clear migration ownership are mandatory.

### Misconception 3 — "Separate databases guarantee independent deployment"

Not automatically. If service A still queries internal tables of service B via privileged accounts, or A/B share JPA entities, change coupling remains high. You need API/event contracts and migration compatibility.

### Misconception 4 — "No data may ever be copied between services"

False. Read models, snapshots, caches, and reporting projections may be essential. What matters is **who holds write authority**, acceptable staleness, and synchronization mechanisms.

### Misconception 5 — "Microservices require one service = one different database engine"

False. Multiple services can all use PostgreSQL. Polyglot persistence pays off only when technical and operational requirements genuinely justify it.

### Misconception 6 — "Every service means every table should be separated"

False. Tables sharing invariants and transaction boundaries usually belong under one owner. Splitting by CRUD entity creates nanoservices, chatty communication, and unnecessary distributed transactions.

### Misconception 7 — "Eliminating table JOINs is enough for low coupling"

Not enough. Replacing a JOIN with 100 sequential HTTP calls introduces severe temporal coupling. Use batch APIs, read models, snapshots, and clear contracts.

### Misconception 8 — "Outbox makes the entire workflow transaction atomic"

False. Outbox helps atomically record business state and pending events within one database; downstream service steps still run later and can fail, duplicate, or lag.

### Misconception 9 — "Separating instances stops all cascading failures"

False. Services still depend on networks, brokers, auth, gateways, and downstreams. Multiple instances may also share a cloud region/control plane. Measure actual fault domains and dependency graphs.

### Misconception 10 — "A service can freely use consumer-cached data to commit critical decisions"

Avoid this. Caches can be stale. Decisions over stock, balances, permissions, or official prices require consistency/invariants enforced by the owner per business policy.

### Misconception 11 — "Database per Service means avoiding all team coordination"

False. Teams still coordinate on public contracts, event semantics, versioning, SLOs, related migrations, and workflows. The goal is eliminating **unnecessary coordination** when changing internal schemas or rules.

### Misconception 12 — "Creating a separate database automatically yields independent backup/restore"

Not necessarily. A shared instance can share snapshots/failovers; restoring Order to the past while Payment stays in the present requires reconciliation. Rehearse architecture-wide restores.

## 24. Practice exercise: designing data boundaries for a ticketing system

A ticketing system includes:

- Show Catalog storing shows, venues, seat maps.
- Seat Reservation holding seats for 5 minutes and preventing double-selling.
- Payment processing payments with a gateway.
- Ticket Issuance generating ticket codes after payment.
- Notification sending emails.
- Analytics aggregating revenue and seats sold.

### Exercise 1 — Choose owners

Group data by owner, specifying who may write seat reservation status, payment status, QR tickets, and email delivery history. Mark which tables must update atomically within one bounded context.

### Exercise 2 — Choose isolation level

With a team of 5 engineers and low database load, compare one PostgreSQL instance with per-service schemas against six separate database instances. Justify based on cost, access privileges, backups, and scalability.

### Exercise 3 — Handle cross-domain queries

An admin screen needs revenue per show and seats sold. Should Analytics `JOIN` Payment and Seat Reservation tables directly? Propose a read model/event pipeline, freshness policy, and rebuild mechanism.

### Exercise 4 — Network failure

Payment succeeded, but Ticket Issuance has not received the event. Describe `PENDING`/`UNKNOWN` states, idempotency, outbox, retries, and reconciliation so tickets are neither issued twice nor lost.

### Exercise 5 — Access privilege test

Create separate user roles in staging; verify that Notification's runtime role cannot `UPDATE` Payment tables, and Payment's runtime role cannot `SELECT` all identity data in Catalog/Identity when unnecessary.

### Exercise 6 — Scaling scenario

A popular show spikes Seat Reservation load 20x while other schemas remain normal. Specify which metrics to collect before deciding to move Seat Reservation to a dedicated instance/cluster.

## 25. Concise ADR template

~~~markdown
# ADR: Order / Inventory / Payment Data Boundaries

Context:
- The system currently runs on one PostgreSQL instance.
- Multiple services read or modify shared tables.
- Stronger ownership and independent deployment are needed, though load is not yet high.

Decision:
- Each bounded context owns a dedicated schema inside `application_db`.
- Runtime roles hold minimal privileges inside their own schemas.
- No direct `SELECT`/`UPDATE` on private tables of other services.
- API/event contracts replace cross-schema access.
- Keep a shared DB instance in the initial phase.

Costs/trade-offs accepted:
- Shared CPU/I/O/connection limits, shared backup/failover.
- Cross-service queries require API composition/read models.
- Multi-service workflows require state machines/outbox/idempotency.

Conditions to revisit splitting instances:
- Evidence of noisy neighbor, SLO, or security isolation issues.
- Significantly different RPO/RTO and maintenance needs.
- Different engines/workloads or genuine independent scaling needs.

Validation:
- Permission tests, contract tests, integration fault tests.
- Latency, connections, query load, and event lag metrics.
- Restore drills and post-incident reconciliation.
~~~

An ADR helps separate **what is being committed (logical ownership)** from **what is not yet committed (dedicated servers/clusters)**, preventing stakeholders from reading different meanings into the same database diagram.

## 26. Pre-adoption checklist

1. Which service owns each authoritative dataset?
2. Which tables must share a transactional boundary to protect invariants?
3. Do other services read or write internal tables directly?
4. Do permissions and roles actually block cross-boundary access?
5. Are published API/event contracts available for integration needs?
6. When an API times out after commit, are idempotency and status lookup supported?
7. Is there a Saga/state machine for cross-domain workflows?
8. Is there an outbox or equivalent reliable mechanism for post-commit events?
9. Do read models/caches have freshness, replay, and reconciliation?
10. Do schema migrations support expand/migrate/contract and independent releases?
11. Does a shared instance have sufficient CPU/I/O/connection headroom as pods scale?
12. Has a risk assessment covered noisy neighbors and shared failure domains?
13. Have per-service backup/restore drills been rehearsed alongside event replay?
14. Does security/data classification require separate instances/networks/keys?
15. Is the cost of separate databases/clusters justified by real needs?
16. Are there clear owners and runbooks for metrics, alerts, backups, and incidents?

## 27. Self-check questions

1. Does "Database per Service" refer to data ownership boundaries or mandatory hardware separation? Explain.
2. One PostgreSQL instance holds three schemas, each with an isolated runtime role unable to cross-access. What is isolated, and what remains shared?
3. One instance hosts three databases. Why does that not equate to three independent failure domains?
4. If Order only has `SELECT` on Inventory tables without `UPDATE`, what coupling still exists?
5. Why can having one microservice per table increase distributed transaction complexity?
6. If Inventory has its own database yet Order still uses direct SQL to update reservations, has data ownership been achieved?
7. When a dashboard needs data joining Order and Payment, what options replace direct `JOIN`s?
8. How do API composition and reporting projections trade off latency and freshness differently?
9. Is a Saga equivalent to an ACID transaction across Order, Inventory, and Payment?
10. What problem does outbox solve, and why do consumers still need idempotency?
11. When schemas are separated while sharing CPU/I/O, what causes noisy-neighbor effects?
12. Why should a runtime account not hold DDL or superuser privileges?
13. Why can restoring Order alone require reconciliation with current Payment state?
14. When does moving Inventory from a shared instance to a dedicated instance make sense?
15. Why is polyglot persistence an option rather than an obligation for every microservice?
16. If product names appear in both Catalog and an Order snapshot, does that violate data ownership?
17. Why should renaming a private column in Inventory not force Order to deploy, and what contract achieves that?
18. What turns logical isolation into a technical guarantee rather than a verbal agreement?

## 28. Summary and application principles

- **Database per Service is first and foremost data ownership and logical isolation**: one service owns the model, rules, and authoritative write path.
- **A separate physical server, VM, container, or managed instance per service is not mandatory.** Schema per service or database per service on a shared DBMS instance can be valid steps if permissions and contracts enforce real boundaries.
- **Isolation levels are not equivalent**: separating logical schemas/databases does not separate CPU, I/O, backups, upgrades, failovers, and common-mode failures.
- **Do not let consumers treat private tables as implicit public APIs**; use command/query APIs, public events, snapshots, or read models with explicit semantics.
- **Strong transactions require clear owners.** Multi-service operations require designing for partial failures, state machines/Sagas, idempotency, outbox, and reconciliation.
- **Copying data for reads does not mean multiple owners.** Identify the authoritative source and freshness guarantees.
- **Independent deployment comes from compatible contracts and migrations**, not merely from the number of database instances.
- **Physically separate based on evidence** of load, security, RPO/RTO, isolation, backup, or SLOs—not by intuition.
- **Verify through permission tests, contract tests, fault tests, metrics, and restore drills**, not just infrastructure diagrams.

**Final litmus question:** *If Inventory rewrites its entire internal schema tomorrow while preserving the published `ReserveStock` behavior, will Order keep running without code changes and without direct access to Inventory tables?* If yes, data ownership boundaries are working—regardless of whether the two services currently share or sit on separate database servers.
