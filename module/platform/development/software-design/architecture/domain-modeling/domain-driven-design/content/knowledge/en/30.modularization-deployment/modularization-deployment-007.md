# Data Management and Gradual Context Extraction Roadmap

As a system evolves from a monolithic application into multiple bounded contexts or more independent services, one of the hardest parts is data. Code can be split into packages or modules relatively quickly, yet data is often tightly tied to many use cases: multiple modules read the same table, one transaction updates multiple data groups, reports join across business areas, and foreign keys connect tables belonging to different areas of responsibility.

In Domain-Driven Design (DDD), each bounded context owns its model and rules. That ownership must be reflected in how the system reads, writes, changes, and publishes data. If Sales, Inventory, and Billing directly write to each other's tables, renaming packages or deploying multiple services has not created real boundaries.

Data extraction does not have to start by spinning up a separate database server for every context. A team can proceed step by step: identify owners, isolate write paths, establish contracts, separate schemas or access permissions, migrate historical data, replicate ongoing changes, and only cut over to independent storage if needed. The roadmap must preserve business correctness, traceability, and recovery options throughout the transition.

This lesson explains how to manage data by bounded context, recognize shared databases and shared schemas, choose suitable isolation levels, design contracts and read models, migrate data in phases, use outbox or change data capture when needed, control dual writes, handle cutover and rollback, and verify when a context is truly data-independent.

## 1. Data ownership is the foundation of boundaries

A bounded context should be the authority for changing data belonging to its model. Other contexts may need information, yet they should receive it through published contracts rather than modifying internal tables directly.

For example, in an e-commerce system:

- Sales owns orders, order lines, commercial status, and price snapshots at placement time.
- Inventory owns available quantities, reservations, and hold policies.
- Billing owns invoices, payment authorizations, captures, and refunds.
- Shipping owns shipments, delivery windows, and handover status.
- Identity owns login accounts, credentials, and access permissions.

Contexts may all refer to a customer or an order, yet each context needs data serving its own responsibilities. Billing may need payer details when issuing an invoice; Shipping needs the confirmed delivery address; Sales needs buyer details and commercial terms. Not every context needs to read the same Customer or Order table.

### 1.1. Data ownership is not just who created the table

A context genuinely owns data when it decides:

- The meaning of fields and states.
- Validation rules on creation or change.
- Allowed behaviors.
- How data is stored and migrated.
- How information is published to consumers.
- How historical data and schema changes are handled.

If a module has its own table yet another module updates it directly, ownership is still shared. If a context only has read access via a view without authority to decide semantics, it is not truly the owner either.

### 1.2. One data source can have multiple copies

Ownership does not mean only one physical copy may exist. Other contexts can hold projections or snapshots serving their own needs. What matters is defining the source of truth, who has write authority, and which contract updates the copies.

For example, Sales owns Order. Shipping may store a shipment request containing an order reference, item list, and delivery address at request time. That copy serves shipping; Shipping does not become the owner of the order.

## 2. Bounded Contexts, modules, services, and databases have distinct boundaries

Do not assume one bounded context always corresponds to one database server or one microservice. These are decisions at different levels:

| Concept | Primary boundary | Question |
| --- | --- | --- |
| Bounded Context | Business model and language | Who owns the concepts and rules? |
| Application module | Code organization and dependencies | Which code is allowed to depend on which code? |
| Deployable service | Deployment and operational unit | Which components can release/scale independently? |
| Database/schema | Storage and data access permissions | Who may write and read which storage structures? |

A modular monolith can have multiple bounded contexts, multiple code modules, and one physical database. That can still be a good design if ownership and dependencies are controlled. Conversely, splitting into multiple microservices while all write to a single schema can produce a distributed monolith.

### 2.1. Splitting deployment before splitting ownership can worsen problems

If Sales and Billing directly update the same Order table, splitting them into two services turns in-process dependencies into network or shared-database dependencies. Connection errors, distributed transactions, and deployment ordering issues appear while ownership remains unclear.

Usually it is better to clarify boundaries and contracts first, isolate write authority next, and only then decide on splitting deployment or storage.

## 3. Common levels of data sharing

There are multiple isolation levels. You do not need to jump straight from a shared schema to separate database servers if needs do not demand it.

| Level | Organization | Independence level |
| --- | --- | --- |
| 1. Shared tables, shared writes | Multiple modules read and write the same tables | Very low |
| 2. Shared database, clear ownership | Each context has an owner; others do not write owner's tables | Better, though infrastructure is still shared |
| 3. Separate schemas in the same database | Each context has its own schema and permissions | Clearer logical isolation |
| 4. Separate databases on the same cluster/server | Each context has its own database, backups, and permissions | Database-level storage isolation |
| 5. Independent database/service | Each context operates its own storage and deployment | High independence, higher distributed cost |

### 3.1. A shared database can be a sensible intermediate step

A single database server can host sales, inventory, and billing schemas. Contexts still share CPU, disk, and some operational limits, yet write authority and migrations can be separated.

This is a useful step to eliminate cross-context writes before incurring the operational cost of multiple databases. However, if the application still directly joins across another context's schema in every query, data coupling remains.

### 3.2. Database per service is an ownership principle, not necessarily a separate server

The database-per-service pattern emphasizes dedicated storage under the service's control. Early on, that storage can be a separate database or schema on a shared database cluster. What matters is that other services cannot directly access internal tables and the owning service can evolve its schema according to its own needs.

When scaling, security, availability, or lifecycle requirements diverge, you can move to a separate database instance or storage engine.

## 4. Identifying data coupling in the current system

Before extracting data, understand how the system currently depends on it. Do not look only at table diagrams; trace read paths, write paths, and transactions.

Signs to investigate:

- Multiple modules insert/update/delete the same table.
- One repository is injected across multiple bounded contexts.
- SQL joins tables directly across multiple business areas.
- Stored procedures implement business rules for multiple contexts.
- Triggers update data in another schema.
- Foreign keys link tables with different owners.
- One transaction updates Order, Inventory, and Payment simultaneously.
- Batch jobs or reports write into operational tables.
- ETL or manual scripts edit data directly.

### 4.1. Mapping data access

For each table or aggregate, document:

- Intended owning context.
- Readers.
- Writers.
- Related use cases and transactions.
- Dependent triggers, procedures, views, and jobs.
- Reports or external integrations using the data.
- Criticality and access frequency.

A simple table:

| Table | Intended owner | Readers | Writers | Issue |
| --- | --- | --- | --- | --- |
| orders | Sales | Sales, Shipping, Billing, Reporting | Sales, Billing | Billing directly updates order status |
| stock_items | Inventory | Inventory, Sales, Reporting | Inventory, Sales | Sales directly decrements stock |
| payments | Billing | Billing, Sales, Reporting | Billing | Sales updates payment status |
| shipments | Shipping | Shipping, Sales, Support | Shipping | Sales writes tracking status |

The table above is just an example. Reads may be served through contracts or projections; direct writes into owner data are usually issues to resolve.

### 4.2. Use logs and query telemetry to uncover hidden dependencies

Source code can miss dynamic SQL, stored procedures, ETL, dashboards, or operational tasks. Query logs, audit logs, database activity, and telemetry help uncover real consumers. Observe long enough to cover daily, monthly, or period-end jobs.

### 4.3. Do not alter data before knowing who uses it

A table that appears to have only one consumer might be used by financial reports or external partners. Before migrating schemas or dropping columns, check periodic jobs and integrations outside the codebase.

## 5. Choosing the source of truth for each concept

Every piece of business-meaningful data needs a defined source of truth. A system may hold multiple copies, yet there should not be multiple places independently deciding the canonical value of the same concept.

Example:

| Concept | Source of truth | Valid copies |
| --- | --- | --- |
| Commercial status of Order | Sales | Order summary for Reporting; shipment reference for Shipping |
| Available stock quantity | Inventory | Stock projection for Sales UI |
| Payment status | Billing | Payment summary in Sales |
| Delivery status | Shipping | Delivery summary for Sales/Support |
| Login identity | Identity | User reference or claims needed by contexts |

### 5.1. Snapshots differ from synchronized copies

A snapshot is data captured at a specific point in time to preserve historical meaning. For example, an invoice stores the customer's billing name and address when issued. Later changes to the customer's profile should not alter past invoices.

A synchronized copy is data updated to reflect the latest state from the owner. For example, Sales keeps a payment status projection for display. Snapshots and projections serve different purposes; never overwrite historical snapshots as if they were live caches.

### 5.2. Define semantics and timing

A column named status can mean different things across contexts. Sales OrderStatus is not necessarily equal to Shipping DeliveryStatus. Contracts must state which workflow a status belongs to, when it is confirmed, and how it can transition.

## 6. Preventing cross-context writes

One of the most important steps is ensuring only the owner modifies its business data.

For example, Sales should not execute:

~~~sql
UPDATE inventory.stock_items
SET available_quantity = available_quantity - 2
WHERE product_id = :productId;
~~~

Sales does not own inventory invariants. It should send a ReserveStock command to Inventory or emit an event for Inventory to handle according to the chosen integration model.

Similarly:

- Sales does not update Payment status directly.
- Billing does not modify Order status in Sales's tables.
- Shipping does not alter inventory counts.
- Reporting does not write back into operational tables to fix figures.

### 6.1. Separating database permissions

You can create separate database users or roles for each context. The Sales user only has write permissions on the sales schema and restricted read permissions on required views/contracts. The Inventory user cannot update sales tables.

Database permissions do not replace domain modeling, yet they provide a useful guardrail: if a developer accidentally writes a cross-context SQL write, the database rejects it.

### 6.2. Controlling migration ownership

Each context should own migration scripts for its own schema. Do not let one module's migration arbitrarily alter another module's internal tables. Cross-context changes must be agreed through contracts and coordinated plans.

### 6.3. Do not share internal repositories

Other contexts should not import internal JPA repositories or entities just because they live in the same codebase. Publish query contracts, application ports, or integration events. Consumers translate external data into their own models via adapters/ACLs.

## 7. Reading data from other contexts

There are several ways to read data across contexts. The choice depends on data freshness, query volume, independence level, and operational needs.

| Approach | Characteristics | Best suited when |
| --- | --- | --- |
| Owner's Query API | Consumer calls owner to fetch info | Relatively fresh data is needed and call volume is manageable |
| Integration event + local projection | Consumer maintains a copy updated from events | Fast reads, high query volume, or eventual consistency is acceptable |
| Snapshot in business transaction | Stores info at the time the action occurs | Historical meaning must be preserved |
| Controlled shared read view | Owner publishes a view or read contract | Transition phases or shared deployment environments |
| Direct table access | Consumer queries owner's internal tables | Usually creates coupling; only as a tightly governed exception |

### 7.1. Query API

Sales can query Inventory regarding stock availability. However, a query returning "5 items left" does not guarantee those 5 items remain available when the order command arrives later. When a guarantee is needed, Sales must send ReserveStock and wait for the outcome; queries only provide advisory information.

### 7.2. Local projections

Sales can consume InventoryChanged or StockReservation events to update a UI projection. This projection may lag and should not be treated as the final authority for reservations.

### 7.3. Avoid cross-database joins as a contract

If Reporting needs to combine Sales, Billing, and Shipping, build a reporting model or data warehouse from published contracts. Directly joining operational tables couples reports to internal schemas and blocks storage separation.

## 8. Data contracts between Bounded Contexts

A data contract should clearly specify:

- Meaning of the message or query.
- Producer/owner and consumers.
- Business IDs and correlation.
- Required, optional, and nullable fields.
- Currency, time, and measurement units.
- Status semantics.
- Version and compatibility rules.
- Handling duplicate, late, or out-of-order messages.
- Sensitive data and retention policies.

Example OrderPlaced integration event:

~~~json
{
  "eventId": "evt-901",
  "eventType": "sales.order-placed.v1",
  "occurredAt": "2026-11-18T03:00:00Z",
  "orderId": "ord-501",
  "buyerReference": "buyer-81",
  "currency": "VND",
  "lines": [
    {
      "productReference": "sku-101",
      "quantity": 2
    }
  ],
  "shippingAddress": {
    "recipient": "Nguyen Van A",
    "postalCode": "700000"
  }
}
~~~

This is an illustrative payload; personal data should be minimized by purpose and data protection policy. Shipping receives only fields required for delivery, not the entire Sales Order aggregate.

### 8.1. Contracts should not expose database schemas

Do not expose table names, internal columns, or ORM entities as integration contracts. If the producer changes how data is stored while published meaning stays intact, consumers should not need to change.

### 8.2. Versioning and contract evolution

Adding optional fields can be compatible if consumers ignore unknown fields and producers provide sensible defaults. Renaming fields, changing types, or altering semantics are usually breaking changes. Use versioning, deprecation, and contract tests per an agreed strategy.

### 8.3. Contracts can be query interfaces or event schemas

Not every interaction requires events. Some data needs synchronous queries; some facts need asynchronous publication. Choose based on business requirements rather than forcing a message broker solely because contexts are being split.

## 9. Gradual extraction roadmap from a Shared Database

Data extraction should proceed in verifiable steps. A general roadmap:

~~~mermaid
flowchart TD
    A[Shared tables and cross-context writes] --> B[Identify data owners]
    B --> C[Define contracts and stop new cross-writes]
    C --> D[Isolate schemas and permissions]
    D --> E[Create target storage and schema]
    E --> F[Backfill historical data]
    F --> G[Replicate ongoing changes]
    G --> H[Reconcile and validate]
    H --> I[Cut over reads and writes]
    I --> J[Observe and retire old access]
~~~

Steps may overlap as planned, yet identifying owners and validating data before cutover must never be skipped.

### 9.1. Step 1: Pick one context and one data slice

Do not split the entire database at once. Choose a context with clear ownership, fewer cross-writes, or one easy to isolate first. Identify which aggregates/tables are in migration scope.

### 9.2. Step 2: Block new dependencies

Before moving data, add architecture rules, database permissions, or code review rules so new cross-context writes do not appear. If dependencies keep growing during migration, scope will keep shifting.

### 9.3. Step 3: Publish contracts

Define the queries/APIs/events consumers need. Replace direct repository/table accesses with adapters or contracts. You can start with an implementation reading the old database to preserve current behavior.

### 9.4. Step 4: Separate schemas or storage

Create the new schema or target database. Establish the owner of migration scripts, ID strategy, indexes, constraints, retention, and backups.

### 9.5. Step 5: Backfill historical data

Copy existing data in rerunnable batches. Record watermarks/checkpoints, record counts, and errors. Never assume a single copy command will always complete cleanly.

### 9.6. Step 6: Replicate changes occurring during backfill

While copying history, source data can continue changing. A mechanism to capture new changes is needed, such as outbox, CDC, or a controlled freeze window. Otherwise, the target may miss or overwrite updates made after the initial snapshot.

### 9.7. Step 7: Reconcile

Compare counts, keys, checksums, or business metrics between source and target. Verify critical relationships and states, not just total row counts.

### 9.8. Step 8: Controlled cutover

Shift read or write traffic as planned. Use feature flags, routing, or a maintenance window. Monitor errors, latency, lag, and discrepancies after switching.

### 9.9. Step 9: Retire old access

Only after confirming all consumers have switched, revoke old write permissions, remove transitional adapters, and schedule deletion of old data per policy. Keep backups and reconciliation evidence according to operational requirements.

## 10. Backfilling historical data

Backfill is the process of moving existing data into new storage or read models. It must be resumable after failures and avoid overloading the source system.

A backfill process should define:

- Scope of tables/aggregates and snapshot point in time.
- Stable pagination keys.
- Batch size and rate limits.
- Checkpoints/watermarks.
- Rules for transforming schemas and legacy data.
- Handling invalid records or missing references.
- Counts and checksums for reconciliation.
- How to rerun safely.

### 10.1. Idempotent backfill

If a batch reruns, it should not create duplicates or overwrite newer data. Use upserts by business ID, version, or migration key, while clearly defining which source wins if both source and target changed.

### 10.2. Preserve identities

If consumers already store Order ID or Payment ID, migrations usually need to preserve business identities so references do not break. If ID formats change, maintain a mapping and a compatibility window for older consumers.

### 10.3. Handling invalid data

Legacy data may violate new invariants. Do not silently drop records or invent defaults. Classify them:

- Data to repair through rule-based migration.
- Data to keep as legacy and handle specially.
- Duplicate data requiring merge decisions.
- Data missing references requiring reconciliation.
- Unmigratable data to report to an accountable owner.

## 11. Replicating changes during transition

Backfill only copies state at a single point in time. If the source system continues receiving writes, changes occurring after the snapshot must be forwarded.

Common mechanisms:

| Mechanism | How it works | Pros | Notes |
|---|---|---|---|
| Transactional Outbox | Writes data change and event in one transaction; publisher forwards event | Tied to business intent with clear semantics | Requires inbox/idempotency on consumers |
| Change Data Capture (CDC) | Reads transaction logs/database change streams | Captures changes at the database layer | Consumers must interpret schemas/semantics; requires offset management |
| Application dual write | Application writes both source and target | Easy to picture initially | One side can succeed while the other fails |
| Scheduled delta sync | Periodic job finds records modified after watermark | Simple for some systems | Introduces lag; must handle updates/deletes and ordering |
| Freeze window | Temporarily pauses writes during cutover | Easy to achieve consistent snapshot | Impacts operations and needs clear scheduling |

### 11.1. Outbox when changes carry business meaning

If Sales needs to publish OrderPlaced, the application can persist Order and the outbox event in one transaction. A publisher sends the event after commit. Consumers like Inventory or Shipping update their own data per contract.

Outbox avoids committing the database and failing to publish the message before recording it. Still, the publisher can resend; consumers still need idempotency.

### 11.2. CDC when data transformation is needed at the storage layer

CDC reads transaction logs to forward inserts/updates/deletes to a target. It helps synchronize existing tables when every code path cannot yet be updated to emit domain events.

CDC reflects database changes rather than providing business semantics automatically. Updating a status column does not explain why the status changed or which rule ran. When consumers need business meaning, integration events are usually better.

### 11.3. Dual writes must be tightly controlled

If an application writes to the old database and then writes to the new database, one write can succeed while the other fails. No standard ACID transaction spans two independent databases. Retries can create duplicates or overwrite out of order.

If forced to use dual writes briefly, require operation IDs, idempotency, reconciliation, drift monitoring, and rules defining the source of truth. Never treat dual write as a reliable default sync mechanism.

## 12. Expand–Migrate–Contract for schemas and ownership

A safe way to change schemas while multiple application versions run concurrently is Expand–Migrate–Contract.

For example, the orders table originally lives in a shared schema; the team wants to transfer ownership to the Sales schema and alter column structure.

### 12.1. Expand

- Create the new schema or table in the target.
- Add new columns/indexes/constraints while old code can still run.
- Deploy adapters capable of reading the old source or target behind a feature flag.
- If needed, write outbox or CDC to sync changes.
- Keep the old schema during the transition.

### 12.2. Migrate

- Backfill historical data.
- Continuously sync deltas.
- Gradually shift read paths to the target.
- Reconcile data and business metrics.
- Shift write ownership at a controlled point in time or per partition.
- Monitor any remaining writes hitting the old source.

### 12.3. Contract

- Verify no consumers read/write the old schema.
- Revoke old access permissions.
- Stop transitional replication.
- Remove old adapters and schemas after a safety window.
- Update operational documentation and ownership records.

### 12.4. Separate read and write cutovers if needed

You can switch reads first to validate target data, then switch writes when ready. Yet you must prevent reading from the target before it has received enough updates. When reads and writes move at different times, the consistency model must be published and tested.

## 13. Cutover and rollback plans

Cutover is the moment a read/write flow switches to the new source. This is a high-risk step because the system begins producing data that may no longer be reflected in the old source.

Before cutover:

- Define exact entry criteria.
- Have snapshots/backups with verified restore capability.
- Ensure backfill and delta sync have caught up to the watermark.
- Reconcile counts, checksums, and business metrics.
- Have dashboards for latency, error rates, replication lag, and write failures.
- Assign an accountable person to make go/no-go or rollback calls.
- Clearly define the source of truth at every point in time.

### 13.1. Rollback before and after new writes occur

Rollback is easier before the target receives exclusive writes. Once the target has accepted new writes, reverting to the old source can lose data or create split-brain if both sides accept writes.

Therefore, the rollback plan must specify:

- Under what conditions traffic can revert to the old source?
- How will writes that occurred on the target be synced back?
- Must writes be frozen before rolling back?
- Can outbox/CDC replay in reverse, or is a separate compensating migration needed?
- Who verifies the data is reconciled?

Do not promise a one-button rollback if new data has been written to target storage without reverse replication or a reconciliation plan.

### 13.2. Roll-forward is sometimes safer than rollback

If the new schema has already received data and no reliable reverse sync exists, fixing the fault on the target and moving forward may be safer. This decision must weigh backups, data characteristics, and recovery capability.

### 13.3. Use feature flags deliberately

Feature flags help shift a slice of traffic or tenants to the target. Avoid states where one request reads source A while writing source B without clear semantics. Flags must have owners, expiration dates, and switch logs.

## 14. Managing foreign keys and cross-context relationships

Foreign keys are great tools for protecting referential integrity within a single schema/database. Yet foreign keys across bounded contexts can lock them to the same storage and migration order.

When separating data:

- Foreign keys internal to a context should generally be kept.
- References to other contexts can become external IDs.
- Consumers must handle cases where a reference does not exist yet or the other context has not synced.
- When existence must be guaranteed, use contracts/commands or suitable workflows rather than cross-storage foreign keys.

For example, Sales stores customerId as a reference. When Customer belongs to Identity/Customer context in separate storage, Sales cannot place a database foreign key to the customer table. Sales can store the external ID and verify necessary details through a contract when creating orders.

### 14.1. External IDs do not guarantee the object still exists

When using reference IDs, an object in another context may be closed, anonymized, or deleted per policy. Consumers must define semantics: historical snapshot, live status, or references that may no longer resolve.

### 14.2. Avoid distributed foreign keys

Do not try to emulate foreign keys across two databases with synchronous queries on every read. That creates coupling and adds latency. Decide where snapshots are needed, where owner queries are needed, and where asynchronous handling fits.

## 15. Transactions and consistency after splitting data

In one database, a single transaction can update many tables at once. Once data is separated across storage units, no simple ACID transaction spans them all.

The team must determine:

- Which invariants must be protected immediately within one aggregate/context?
- Which actions can be processed asynchronously?
- When a step fails, is compensation required?
- How much data lag can consumers tolerate?
- Which intermediate states must be displayed?
- Which workflows need a Process Manager/Saga?

### 15.1. Keep invariants inside the owner

Inventory must protect reservations and stock quantities inside Inventory's transactions. Sales cannot guarantee stock by reading quantities first and decrementing in another database. It sends a ReserveStock command; Inventory returns a confirmed outcome.

### 15.2. Use eventual consistency intentionally

Sales may receive PaymentAuthorized after Billing commits. While waiting, the order can sit in AWAITING_PAYMENT. This is a modeled business state, not an error if the workflow permits it.

Do not let the UI or reports assume every projection updates instantaneously after an asynchronous command.

### 15.3. Sagas and compensation

If a workflow spans multiple contexts and requires compensating actions, a Process Manager/Saga can coordinate. For example, if reservation succeeds but payment is declined, ask Inventory to release the reservation. Compensation is new behavior, not rolling back an old transaction.

## 16. Reporting, analytics, and aggregated data

A common reason multiple contexts read one another's tables is reporting. Dashboards want to join Order, Payment, Shipment, and Customer in one query.

A more sustainable solution is creating read models dedicated to reporting:

- Receive integration events or extracts from owners.
- Store projections suited to analytical needs.
- Allow joins/aggregations inside the reporting store.
- Define lag and update cadence.
- Never use the reporting store as a write source for operational business flows.

### 16.1. Operational queries differ from analytical queries

Operational queries serve interactive actions or screens needing relatively fresh data. Analytical queries serve historical aggregations, trend analysis, and heavy reports. The two workloads may need different storage and optimizations.

### 16.2. Do not turn reporting into a bounded context owning everything

Reporting can own its projections and analytical models, yet it does not own core rules of Sales, Billing, or Inventory. It should not write analytical outputs back into source aggregates.

### 16.3. Define snapshots and data cutoffs

Reports need to clarify whether data represents live state or a point-in-time snapshot. For example, daily revenue might be calculated at capture time, invoice issuance, or order placement. These are business semantics that must be agreed upon.

## 17. Data migration and model changes

When extracting a context, the new schema may differ from the old schema. An old table may contain columns belonging to multiple concepts or states that were overloaded.

Migrations should distinguish:

- **Schema migration:** altering tables, columns, indexes, constraints.
- **Data migration:** transforming values and data structures.
- **Domain migration:** changing how business concepts are interpreted.
- **Ownership migration:** transferring write authority and data responsibility to another context.

### 17.1. Semantic conversions must be reviewed

For instance, an old status column holds NEW, PAID, DONE. After extraction, Sales has OrderStatus, Billing has PaymentStatus, and Shipping has ShipmentStatus. Do not copy the old status column verbatim to all three contexts. Analyze history to map each fact into the right model.

### 17.2. Store mappings when IDs or semantics change

If IDs must change, maintain a mapping table or time-bounded resolution contract. Preserve traceability from old IDs to new IDs to support logs, audits, partners, and historical references.

### 17.3. Migrations must be verifiable and rerunnable

Scripts should use checkpoints, log record counts, and check preconditions and postconditions. Avoid non-idempotent scripts that duplicate data or overwrite updated records on reruns.

## 18. Independent deployment and schema management

When a context is extracted into a deployable service, it must manage its own schemas and migrations.

Useful principles:

- Each service has its own migration history.
- Only the owning service runs migrations on its schema.
- Migrations must be compatible with rolling deployments when required.
- Never use startup migrations to alter another context's schema.
- Maintain backups, restores, and test migrations in an equivalent environment.
- Monitor migration duration, locks, and impact on traffic.

### 18.1. Expand–Migrate–Contract in rolling deployments

When old and new code run simultaneously, the schema must support both during the transition. For example, add the new column first, deploy code reading/writing compatibly, backfill, switch code to the new column, and only then drop the old column.

### 18.2. Large migrations must be broken down

Altering large columns, rewriting millions of rows, or adding constraints can cause locking. You may need batched backfills, online/concurrent index creation if supported by the database, and validating constraints once data is clean.

There is no single migration syntax across all databases; verify the actual engine's behavior.

## 19. Security and data access permissions

With multiple contexts, access permissions should reflect ownership and least privilege.

- Services only have write permissions to storage they own.
- Consumers only read required contracts or projections.
- Service credentials differ by environment and role.
- Personal/financial data is published strictly by purpose.
- Logs, events, and outboxes omit unnecessary secrets or sensitive payloads.
- Backups and data copies also follow retention/access policies.
- Manual operational access requires auditing.

Splitting databases while sharing a single credential that can write every schema severely undermines isolation. Manage both application identities and storage permissions.

## 20. Observation and reconciliation after extraction

After cutover, verify not only that the service runs, but that data and business behavior remain accurate.

Useful metrics and logs:

- Source/target record counts by type.
- Replication lag or outbox backlog.
- Message failure rates and dead-letter counts.
- Remaining cross-context writes.
- Rate of queries still hitting the old schema.
- Unresolved reference errors.
- Discrepancies in totals, quantities, or business statuses.
- Latency and error rates before/after cutover.

### 20.1. Business-level reconciliation

Counts and checksums are necessary but insufficient. You may need to compare:

- Total orders by day and status.
- Total monetary amounts by currency.
- Active reservation counts.
- Captured/refunded payments.
- Uncompleted shipments.
- Relationships across orders, payments, and shipments.

Reconciliation checks must use the same business definitions and cutoff timestamps. Otherwise, two systems can show differing figures simply from using different recording timestamps.

### 20.2. Have a process for handling mismatches

When discrepancies appear, do not patch the database with ad-hoc SQL. Identify the owner, root cause, source data, audited correction method, and whether compensating events must be emitted.

## 21. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Assuming every bounded context needs its own database server immediately | Increases operational cost and distributed complexity | Separate ownership first, storage as needed |
| Extracting services while still writing shared tables | Distributed monolith and schema coupling | Isolate write authority and publish contracts |
| Splitting schemas yet joining directly at will | Consumers depend on internal structure | Use APIs, events, or read models |
| Failing to map all readers/writers | Misses batch jobs, reports, or partners | Use source search, query telemetry, and inventories |
| Dual writing without idempotency | Two stores drift apart | Outbox/CDC, operation IDs, and reconciliation |
| One-time backfill followed by immediate cutover | Loses changes made during copying | Snapshots, delta sync, and watermarks |
| Comparing row counts only | Misses semantic or relational errors | Reconcile keys, checksums, and business metrics |
| Using CDC directly as domain events | Consumers receive technical changes lacking semantics | Translate into suitable contracts when needed |
| Keeping cross-database foreign keys as before | Creates hard-to-maintain operational coupling | External IDs and contract consistency |
| Treating snapshots as live caches | Mutates history unintentionally | Distinguish snapshots from projections |
| No rollback plan after cutover | No recovery path when failures occur | Plan rollback/roll-forward beforehand |
| Both stores accepting uncontrolled writes | Split-brain and data loss | Designate source of truth at each stage |
| One module running schema migrations for another | Unclear schema ownership | Separate migration histories and permissions |
| Failing to check periodic consumers | Month-end jobs break after dropping schema | Observe across full business cycles |

## 22. Process for designing a data extraction roadmap

When separating a bounded context from a shared database or reducing data coupling, follow these steps:

### Step 1: Identify the context and data in scope

Finalize the bounded context, aggregates, tables, events, and related historical data. Confirm ownership with domain experts and engineering teams.

### Step 2: Map all readers and writers

Find code, SQL, procedures, triggers, reports, ETLs, jobs, and external integrations. Distinguish reads, writes, and transactional dependencies.

### Step 3: Establish sources of truth

For each concept, designate the owner and distinguish current state, snapshots, caches, and projections. Document semantics and timing.

### Step 4: Design contracts to replace direct access

Select query APIs, commands, integration events, or projections. Define versioning, idempotency, ordering, and consistency.

### Step 5: Prevent new cross-context writes

Replace direct repositories/SQL with contracts. Add database permissions and architecture tests to prevent dependencies from returning.

### Step 6: Choose storage isolation level

Decide between separate schemas, separate databases in the same cluster, or independent storage. Weigh backups, security, scale, latency, and operations.

### Step 7: Prepare migrations

Design the target schema, data transformations, ID mappings, backfills, checkpoints, and legacy data handling.

### Step 8: Choose delta sync mechanism

Choose outbox, CDC, scheduled sync, or a freeze window. Avoid arbitrary dual writes; clarify the source of truth at every phase.

### Step 9: Backfill and reconcile

Run in batches, verify counts/checksums/relationships and business metrics. Resolve mismatches before cutover.

### Step 10: Controlled cutover

Shift reads/writes via feature flags or deployment windows. Monitor lag, errors, latency, and cross-accesses.

### Step 11: Conditional rollback or roll-forward

Determine upfront how to handle new writes, freezes, reverse sync, or compensating migrations. Do not rely on a simple traffic switch once data has diverged.

### Step 12: Revoke old paths and confirm ownership

Revoke permissions, retire old consumers, and remove old adapters/schemas once safe. Confirm the new context independently manages migrations, backups, observability, and contracts.

## 23. Criteria for completing context extraction

Do not judge extraction complete merely because the new service runs or the new database holds data. Use these criteria:

- Owner and source of truth are defined.
- Only the owner has write authority over business data.
- Consumers do not depend on internal schemas.
- Read/write/event contracts are documented and tested.
- Backfill and delta sync have been reconciled.
- IDs and historical references still resolve per defined semantics.
- Cross-context transactions have been replaced with suitable workflows/consistency.
- Backup, restore, migration, and rollback/roll-forward plans exist.
- Metrics exist for lag, errors, mismatches, and cross-accesses.
- No unapproved legacy readers/writers remain.
- Operational procedures and access permissions are updated.

If any of these conditions remain unmet, treat the state as a transition phase rather than declaring the context fully independent.

## 24. Practical principles

When managing data and gradually extracting bounded contexts, teams should remember:

- **Establish ownership before splitting storage.** Ownership is a business and architectural decision.
- **One source of truth per concept.** Copies for reading need clear semantics.
- **A shared database is not automatically wrong.** What matters is write authority and dependencies.
- **Prevent cross-context writes.** Other contexts send commands or consume contracts.
- **Never use internal schemas as integration contracts.** Publish versioned DTOs, query APIs, or events.
- **Distinguish snapshots, caches, and projections.** They have different timing and update rules.
- **Extract in small slices.** Backfills, delta sync, reconciliation, and cutover need checkpoints.
- **Prefer controlled outbox/CDC when sync is required.** Dual writes always require partial-failure handling and reconciliation.
- **Do not assume cross-storage foreign keys persist.** Use external IDs and appropriate validation workflows.
- **Choose consistency according to the business.** Protect invariants at the owner; cross-context flows may need Sagas.
- **Plan rollback before cutover.** Once the target takes new writes, rollback may require reverse sync or roll-forward.
- **Reconcile by business semantics.** Row counts do not prove data correctness.
- **Manage migrations and permissions separately.** Each context owns its schema and data lifecycle.
- **Split infrastructure only with justification.** Independent databases/services bring autonomy while raising operational costs.

Managing data by bounded context is the journey of moving ownership from ambiguous to explicit. A context needs authority over its model, invariants, schema, and data publication; other contexts consume information via contracts or projections. You can begin inside a shared database by isolating write paths and dependencies, then split schemas/storage in phases. Backfill, delta sync, reconciliation, cutover, and rollback must be designed as integral parts of the roadmap so extracting a context never loses data or corrupts business semantics.

## 25. Self-check questions

1. Why is data ownership part of a Bounded Context boundary?
2. Distinguish Bounded Context, application module, deployable service, and database/schema.
3. Why can a shared database be acceptable in a modular monolith?
4. What signs indicate a system has cross-context writes or data coupling?
5. Distinguish source of truth, snapshot, cache, and read projection.
6. When should you use a query API, integration event, or local projection to read another context's data?
7. Why should Sales not decrement stock directly using SQL?
8. What risks do checkpoints, idempotency, and delta sync mitigate during backfills?
9. Compare Transactional Outbox, CDC, dual writes, and scheduled delta sync.
10. How does Expand–Migrate–Contract help deploy schema changes during rolling deployments?
11. Why are cross-database foreign keys usually replaced by external IDs and contracts?
12. When does a cross-context workflow require eventual consistency, a Process Manager, or compensation?
13. Why is rollback after the target receives new writes more complex than rollback before cutover?
14. Which business metrics should be reconciled after migrating data?
15. Pick a bounded context in your system, map readers/writers, identify the source of truth, and design a data extraction roadmap including backfill, delta sync, cutover, and rollback.
