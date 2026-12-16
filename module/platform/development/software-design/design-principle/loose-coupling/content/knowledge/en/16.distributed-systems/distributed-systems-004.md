# Data Coupling When Services Access the Same Schema

A system can be split into multiple services yet still share a single database or access the tables of the same schema. This organization often emerges as an application grows, when multiple teams develop functional areas concurrently, or when a system is broken into services incrementally. Services may have separate processes, APIs, and deployment schedules, yet if they read and write the same data tables, they remain tightly coupled at the data layer.

A change to a column, data type, foreign-key relationship, or the meaning of a field can break multiple services simultaneously. One service may write data that another assumes has a different meaning; a migration may require synchronized deployments across multiple application versions; a direct query may bypass business rules of the service owning the data.

**Data coupling occurs when components depend on each other's data structures, representations, or data semantics.** When multiple services access the same schema, service boundaries at the deployment layer no longer align with data ownership. This lesson helps identify these coupling forms, understand their impact on change and deployment, establish table ownership and data rules, and choose appropriate ways to reduce dependencies.

## 1. Independent Services, Shared Data

A service is generally considered independent when it can be developed, deployed, and operated relatively autonomously. However, that independence is constrained when multiple services depend on the same physical schema and mutate data within it.

For example, an e-commerce system has:

- Order Service managing orders.
- Payment Service managing payments.
- Inventory Service managing stock.
- Shipping Service managing fulfillment and delivery.

The services may expose separate APIs while sharing one database:

~~~mermaid
flowchart TD
    O["Order Service"]
    P["Payment Service"]
    I["Inventory Service"]
    S["Shipping Service"]
    DB[("Shared Database / Schema")]
    O --> DB
    P --> DB
    I --> DB
    S --> DB
~~~

If Order Service reads the `payments` table to decide whether an order is paid, Payment Service directly writes the `order_status` column in `orders`, and Shipping Service joins `orders` with `payment_transactions`, the services share a storage model. They depend on each other's structure and interpretation of data.

### 1.1. Sharing a Server Is Not Necessarily Sharing Ownership

Multiple schemas can reside on the same database server while maintaining clear ownership boundaries. Conversely, multiple services can connect via different connection strings yet still modify the same table.

What matters is not just the number of databases or servers. Examine:

- which service determines the structure and meaning of a table;
- which service is allowed to write data;
- which services only read through published contracts;
- who is responsible for migrations;
- who protects invariants tied to the data;
- which consumers must coordinate on a schema change.

A shared physical database can be a sensible transitional step, yet logical ownership still needs to be defined.

### 1.2. Service Boundaries vs. Data Boundaries

Service boundaries describe responsibilities and communication between components. Data boundaries determine who has authority to create, modify, and protect data.

If service boundaries are split while data boundaries are not, a system may look like microservices in form while operating like a monolith at the database layer. A team modifying a schema may need multiple other teams to coordinate, making independent deployment difficult.

## 2. Forms of Coupling When Accessing the Same Schema

Data coupling can appear even when services do not import each other's source code.

### 2.1. Table Structure Coupling

One service directly queries columns of tables created by another service:

~~~sql
SELECT o.order_id, o.status, p.captured_at
FROM orders o
JOIN payments p ON p.order_id = o.order_id
WHERE o.customer_id = :customer_id;
~~~

This query depends on:

- the table names `orders` and `payments`;
- column names and types;
- the joining key `order_id`;
- how payment status is stored;
- the meaning of `captured_at`.

If Payment Service changes its table layout or normalizes transactions, queries in Order or Reporting can break.

### 2.2. Data Semantics Coupling

Two services may read the same `status` column yet interpret it differently:

- Order Service treats `paid` as payment confirmation received.
- Payment Service treats `paid` as funds captured and reconciled.
- Reporting treats `paid` as authorized.

The data type remains a string and the schema is unchanged, yet the meaning differs. This is semantic coupling; it is often harder to detect than column-name errors.

### 2.3. Cross-Service Write Coupling

One service writes into a table belonging to another service's responsibility:

~~~sql
UPDATE orders
SET status = 'confirmed'
WHERE order_id = :order_id;
~~~

If this statement is executed by Payment Service, it is unilaterally deciding Order's state. Order confirmation rules may be bypassed: permission checks, inventory checks, cancellation rules, or valid state transitions.

Cross-writes blur ownership and force every service to understand everyone else's invariants.

### 2.4. Cross-Domain Foreign Key and Join Coupling

A shared schema can define foreign keys between tables of multiple services. This creates database-level coupling:

- migrating one table can be blocked by another table;
- deleting or changing identifiers in one domain affects another;
- transactions can span data from multiple services;
- splitting databases later becomes harder.

Foreign keys are useful for protecting integrity within a single ownership boundary. However, foreign keys across service boundaries should be reconsidered because they create physical dependencies and coupled lifecycles.

### 2.5. Trigger, View, and Stored Procedure Coupling

A service may rely on triggers or views created by another team. Even without reading base tables, it still depends on how database logic is implemented.

For example:

~~~sql
SELECT available_quantity
FROM inventory_availability_view
WHERE sku = :sku;
~~~

A view can act as a managed read contract, but only when the owner commits to its structure, semantics, and compatibility. If the view is purely an internal detail changeable at any time, consumers remain coupled.

### 2.6. Timing and Transaction Coupling

A service may assume that another service's changes are already committed as soon as a record or flag becomes visible. Assumptions about write order, transaction isolation, and data visibility timing are also a form of coupling.

If an application transaction updates both Order and Payment tables, the two domains are bound to the same storage unit and transaction management mechanism. When splitting services, distributed transactions cannot be preserved merely by moving each table into a separate database.

## 3. Why Do Shared Schemas Increase Ripple Effects?

When multiple services depend on a single schema, data changes have an impact scope wider than the code of the service making the change.

### 3.1. One Migration, Many Consumers

Suppose Payment Service changes an `amount` column from floating-point to an exact decimal type, or renames `transaction_id` to `provider_reference`.

Other components that may be affected:

- Order Service reading `amount` to display order totals.
- Reporting Service using `transaction_id` for reconciliation.
- Reconciliation Job joining the `payment_transactions` table.
- Data Export Job reading data to send to partners.

The Payment team cannot simply update its code and deploy if consumers still expect the old schema.

### 3.2. Deployments Must Be Sequenced

A schema change may require:

1. database migration;
2. deploying consumers able to read both old and new structures;
3. deploying producers writing the new structure;
4. backfilling historical data;
5. confirming all consumers have migrated;
6. dropping the old column or compatibility path.

If services must deploy simultaneously, independent deployability is diminished.

### 3.3. Seemingly Small Changes Can Break Multiple Teams

Changing types, adding `NOT NULL` constraints, changing defaults, or altering an enum's meaning can cause:

- runtime query failures;
- data parsing errors;
- new data rejected by old consumers;
- old consumers writing values that are no longer valid;
- migrations locking tables or slowing access;
- historical data becoming unreadable under the new schema.

### 3.4. Coordination Risk Grows with Consumer Count

A table accessed directly by many services creates an opaque set of consumers. A team may not realize an off-hours batch job or report reads an old column.

When dependencies are unpublished, impact assessment turns into searching codebases, inspecting query logs, and asking other teams. That is a sign data contracts are unmanaged.

## 4. Defining Data Ownership

Reducing coupling starts by identifying which service owns the data and the rules governing it.

### 4.1. Data Ownership

A service owns data when it is responsible for:

- defining internal meaning and schema;
- validating and protecting invariants;
- deciding valid write operations;
- managing lifecycle and migrations;
- publishing access interfaces for consumers;
- managing changes and compatibility.

For example:

| Data | Proposed Owner | Consumers That May Need It |
|---|---|---|
| Order status, line items | Order Service | Shipping, Reporting, Customer |
| Payment authorization, capture, refund | Payment Service | Order, Finance, Reporting |
| On-hand and reserved quantity | Inventory Service | Catalog, Checkout |
| Shipment and delivery status | Shipping Service | Order, Customer Notification |

Service names are illustrative. In a real system, ownership must reflect domain boundaries and operational responsibilities.

### 4.2. Single Write Owner, Multiple Consumers Reading via Contracts

A useful rule is that each dataset has one owner with write authority. Other services do not update the owner's tables directly.

Consumers can:

- call public APIs or ports to request changes;
- receive integration events to learn facts that occurred;
- maintain dedicated read models for queries;
- use views or projections published and governed as contracts when justified.

Read access does not automatically grant write access. Nor should consumers assume they can alter columns merely because they hold `SELECT` privileges or because database credentials permit it.

### 4.3. Separating Database Privileges

A practical step is using separate database roles:

- Order Service's role only has write privileges on tables Order owns;
- Payment Service's role only has write privileges on tables Payment owns;
- consumers may hold read privileges via appropriate views or APIs;
- migration roles are managed separately and used only in deployment pipelines.

Database permissions help block accidental cross-writes. However, access permissions do not replace business contracts: a consumer with read access can still couple too deeply to a schema.

### 4.4. Schema Ownership vs. Physical Database Ownership

You can start by partitioning schemas or tables by owner within the same database server. The goal is to clarify who has change rights and who holds responsibility.

Longer term, if a service needs independent deployment and scaling, data can move to a separate database. Logical ownership should be established first so that physical separation does not require rewriting every rule.

## 5. Reading Another Service's Data: When Is It Acceptable?

Not every cross-service read access is immediately wrong. Reporting, search, or analytics needs often require combining data. Distinguish contracted reading from reading internal structures directly.

### 5.1. Direct Reads of Internal Tables

Risk is high when consumers:

- query unpublished tables or columns;
- join multiple internal tables of an owner;
- rely on normalization rules and foreign keys;
- use internal states to make write decisions;
- re-implement business logic from raw data.

These queries create hidden consumers. Owners struggle to know who depends on them and find it hard to change schemas safely.

### 5.2. Query APIs

An owner can expose query APIs based on needs:

~~~http
GET /payments/PAY-42/status
~~~

Response:

~~~json
{
  "payment_id": "PAY-42",
  "status": "captured",
  "captured_amount": {
    "amount": "125.50",
    "currency": "USD"
  },
  "version": 4
}
~~~

The API publishes a stable representation. The owner can change tables, indexes, or ORMs without forcing callers to change as long as the contract stays intact.

Query APIs incur network cost, latency, and unavailability risk. They fit when callers need authoritative information at decision time. Avoid calling synchronous APIs repeatedly on a screen or large report without evaluating caching, batching, and suitable query patterns.

### 5.3. Integration Events and Dedicated Read Models

If consumers need data for fast reads or aggregation, the owner can emit events. Consumers maintain their own projections:

~~~mermaid
flowchart LR
    P["Payment Service"]
    E[("PaymentCaptured / PaymentRefunded")]
    B["Message Broker"]
    R["Reporting Service"]
    DB[("Reporting Read Model")]
    P --> E --> B --> R --> DB
~~~

Reporting reads its own database. It does not directly join Payment tables. The read model schema belongs to Reporting, while the event is an input contract owned by Payment.

Read models typically involve eventual consistency. Consumers must accept lag or call an authoritative API when immediate decisions are needed.

### 5.4. Managed Views or Data Products

A view can serve as a read contract if:

- the owner publishes the schema and semantics;
- versioning and compatibility policies exist;
- consumers have read-only privileges;
- someone is accountable when changes occur;
- the view does not expose every internal table.

Similarly, an analytical data product can be exported through a warehouse or lakehouse with explicit schemas and SLAs. It suits reporting, but should not automatically serve as the source for transactional decisions unless freshness is guaranteed.

## 6. Writing to Another Service's Data: Why Is It More Dangerous?

Direct writes are typically more dangerous than reads because they can bypass the owner's invariants, authorization, and workflows.

### 6.1. Bypassing Business Rules

For example, Shipping Service updates:

~~~sql
UPDATE orders
SET status = 'shipped'
WHERE order_id = :order_id;
~~~

Order Service may need to verify:

- the order is confirmed;
- fulfillment has been prepared;
- the shipment belongs to the right order;
- the order has not been canceled;
- handover permissions and proof are valid.

If Shipping writes directly, these rules can be skipped.

### 6.2. Updating via the Owner's Command/API

Shipping can send:

~~~json
{
  "command_type": "RecordShipmentDispatched",
  "order_id": "ORD-42",
  "shipment_id": "SHIP-19",
  "dispatched_at": "2026-12-11T10:15:00Z"
}
~~~

Order Service validates the command, checks status and permissions, then updates its own data and emits `OrderShipmentDispatched` if the transition succeeds.

Command and event names should belong to the application contract. Never let callers pass table names, column names, or SQL.

### 6.3. Do Not Share Write Access Just for Performance

If a synchronous API introduces latency, consider:

- batch commands;
- contracted bulk endpoints;
- asynchronous events or commands;
- projections/read models;
- caches with clear invalidation policies;
- redesigning ownership boundaries.

Granting direct write access to consumers may save one call in the short term while increasing change costs and consistency risks over the long run.

## 7. Cross-Service Foreign Keys and Transactions

Foreign keys and database transactions are powerful tools within a single data boundary. When they link multiple services, they can create physical coupling that is difficult to untangle.

### 7.1. Cross-Service Foreign Keys

For example:

~~~sql
CREATE TABLE payments (
    payment_id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL,
    amount DECIMAL(18, 2) NOT NULL,
    CONSTRAINT fk_payment_order
        FOREIGN KEY (order_id) REFERENCES orders(order_id)
);
~~~

If Payment Service and Order Service have separate ownership yet the database forces `payments` to directly reference `orders`, migrations and data lifecycles of both services become bound together.

One option is storing `OrderId` as a typed reference in Payment data, verifying existence via contracts or business workflows at creation time. This shifts enforcement from a cross-database foreign key to the owner's logic and inter-service protocol.

Do not eliminate every foreign key in a shared-database application solely to imitate microservices. Within a module or bounded context sharing an owner, foreign keys remain very useful for protecting integrity. Avoid physical constraints across boundaries that require independent deployment.

### 7.2. Transactions Spanning Multiple Services

If a single transaction updates Order, Payment, and Inventory together, the three services effectively depend on a shared database transaction.

When separating databases:

- a local ACID transaction cannot be preserved across multiple independent databases;
- mid-flight failures can leave partial state;
- asynchronous workflows and compensating actions must be designed;
- pending states and unknown outcomes must be managed.

A multi-service transaction typically requires a saga or process manager rather than assuming everything can commit/rollback as one transaction.

### 7.3. Transaction Boundaries Belong to the Owner

The owner should control the transactions protecting its data invariants. Consumers request actions through APIs/commands; the owner decides how to read, lock, update, and commit.

Do not let callers open transactions on the owner's connection or manage another service's ORM session directly. That exposes storage details and couples the two services' lifecycles.

## 8. Schema Evolution with Multiple Consumers

Even with clear ownership, schemas still need to evolve. When multiple consumers depend on published data, changes must be managed like API changes.

### 8.1. Compatible Changes

Some changes can be low-risk if old consumers are unaffected:

- adding nullable columns;
- adding new internal tables;
- adding indexes;
- adding optional fields to views or events;
- adding new enum values if consumers handle unknown values.

However, compatibility depends on how consumers query and parse. A `SELECT *` query or an ORM model mapping an entire table can break even when simply adding a column.

### 8.2. Breaking Changes

Changes that commonly break consumers:

- deleting or renaming columns;
- changing types or precision;
- changing field meaning;
- adding `NOT NULL` without a default or backfill;
- changing enums and state representations;
- changing primary keys or relationships;
- changing when data is written;
- changing how aggregated fields are computed.

Changing semantics while keeping the same name and type can still break the contract.

### 8.3. Expand-Contract Migration

A common technique for rolling out schema changes compatibly across versions:

1. **Expand:** add the new column or structure while keeping the old one.
2. **Dual compatibility:** new application code reads both old and new structures; writes follow defined transition rules.
3. **Backfill:** migrate historical data to the new structure.
4. **Switch:** move consumers and producers to the new structure.
5. **Observe:** verify no valid consumers still use the old structure.
6. **Contract:** remove the old column or compatibility path in a later deployment.

~~~mermaid
flowchart LR
    A["Expand schema"]
    B["Deploy compatible code"]
    C["Backfill old data"]
    D["Switch consumers/writers"]
    E["Verify no old usage"]
    F["Contract old schema"]
    A --> B --> C --> D --> E --> F
~~~

In a multi-service system, the owner must know which consumers still use the old structure. Without a consumer inventory or access telemetry, safe deletion cannot be confirmed.

### 8.4. Multi-Step Changes Require a Transition Contract

If old consumers only understand the old column while new producers only write the new column, deploying in the wrong order can lose data or cause errors. Clearly specify:

- which application versions can read which structures;
- which versions write which fields;
- whether dual-write is used and how data drift is prevented;
- whether backfills can safely be rerun;
- when writing to the old column stops;
- what conditions permit dropping the column.

Dual-write carries the risk of two copies falling out of sync. If it must be used, establish an authoritative source, a reconciliation mechanism, and an end date.

## 9. Options for Reducing Data Coupling

No single option fits every system. Choose based on access patterns, data freshness, volume, and required deployment independence.

### 9.1. Dedicated Database per Service

Each service owns its own database or schema, disallowing other services from reading/writing internal tables.

Pros:

- clear data ownership;
- narrow migration scope;
- storage technologies can differ;
- reduces cross-service queries and transactions.

Trade-offs:

- requires APIs or events to share data;
- combined queries become more complex;
- eventual consistency appears in some flows;
- operating backups, monitoring, and migrations across many databases takes more effort.

A dedicated database does not necessarily mean a separate physical server. What matters is enforcing access boundaries and ownership.

### 9.2. Owner's API

Consumers call APIs to read or request changes. This fits when authoritative data or immediate business outcomes are needed.

Pros:

- owner controls validation and invariants;
- storage schema is hidden;
- errors and access rights are contracted;
- internal database can change.

Trade-offs:

- network latency and unavailability risk;
- requires API versioning;
- querying many records may need batching or dedicated query APIs.

### 9.3. Integration Events and Projections

The owner emits events when data changes; consumers build dedicated read models.

Pros:

- reduces synchronous queries between services;
- consumers optimize data for their needs;
- owner does not expose internal tables;
- consumers can keep reading when the owner is temporarily unavailable, if the projection is up to date.

Trade-offs:

- data has lag;
- requires idempotency and out-of-order event handling;
- event schemas must be managed;
- requires mechanisms to rebuild or reconcile projections.

### 9.4. Read Replicas or Data Warehouses

A read replica or data warehouse can serve reporting, analytics, and aggregate queries.

Conditions:

- read-only purpose and freshness are published;
- consumers do not use the replica as a write target;
- analytical schemas have owners and versions;
- sensitive data is controlled;
- lagged metrics are not mistaken for authoritative transactional state.

Read replicas offload the primary database, yet do not automatically solve coupling if consumers still query internal schemas directly. Replicas require data contracts and ownership.

### 9.5. Controlled Shared Schema as a Transitional Step

If databases cannot be separated immediately, risk can be reduced by:

- assigning an owner to every table;
- forbidding other services from writing to unowned tables;
- publishing read views or APIs with stable schemas;
- managing migrations through the owner;
- tracking consumers and direct queries;
- banning `SELECT *` in consumers;
- versioning read contracts;
- separating database roles and migration privileges;
- having a plan to remove direct access consumer by consumer.

This is a gradual improvement. It does not by itself achieve full deployment independence while consumers still depend on a shared schema.

## 10. Avoiding Data-Sharing Practices That Create Hidden Coupling

Some practices look convenient yet make boundaries hard to defend.

### 10.1. Shared ORM Models

Multiple services import the same package containing ORM entities. When one team changes a field, relationship, or annotation, every service must update the package and may have to deploy synchronously.

Instead of sharing ORM models:

- keep storage models internal to the owner;
- publish separate DTOs or contract schemas;
- translate ORM models to public types at adapters;
- let consumers define their own read models.

### 10.2. Shared Database Utilities with Write Access to All Tables

A shared `DatabaseHelper` library can let every service access any table. It obscures ownership and makes dependency auditing difficult.

Scope credentials, repositories, and APIs by owner. Shared connection libraries should only provide technical mechanics, not broad business privileges.

### 10.3. Consumers Treating Column Names as APIs

If a team claims `orders.payment_status` is a contract because multiple services read it, verify who published and committed to maintaining that field. An internal column does not automatically become an API just because it is widely used.

A contract requires an owner, schema, semantics, versioning, and a deprecation process.

### 10.4. Cross-Schema Joins to Avoid APIs

Joins can be very convenient for reporting yet tie consumers to multiple domains' structures. If the need is reporting, consider managed data products or projections. If the need is transactional decisions, call the authoritative owner.

### 10.5. Using Triggers to Update Another Service's Data

Triggers can silently execute side effects when a table changes. Application developers struggle to see the full chain of effects and test cross-service rules.

If change notifications are needed, use an outbox or an observable, contracted event mechanism. Triggers can still be useful for local invariants within an owner's scope.

## 11. Comprehensive Example: Separating Order and Payment Ownership

Suppose both services initially share tables:

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    total DECIMAL(18, 2) NOT NULL,
    payment_status VARCHAR(30) NOT NULL,
    payment_reference VARCHAR(100)
);

CREATE TABLE payments (
    payment_id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL,
    provider_status VARCHAR(40) NOT NULL,
    amount DECIMAL(18, 2) NOT NULL
);
~~~

Order Service updates `payment_status`; Payment Service updates `orders.status`; Reporting joins both tables; a reconciliation job reads `provider_status`. Both services know each other's schemas and states.

### 11.1. Identify Owners

- Order Service owns `orders.status`, `total`, and order lifecycle rules.
- Payment Service owns the payment lifecycle, provider references, and capture/refund statuses.
- Reporting owns the reporting read model.

Order Service should not write to `payments`; Payment Service should not write to `orders.status`.

### 11.2. Hand Off Through Contracts

Payment Service emits an integration event:

~~~json
{
  "event_type": "PaymentCaptured",
  "schema_version": 1,
  "event_id": "evt-pay-42",
  "payment_id": "PAY-42",
  "order_id": "ORD-42",
  "amount": {
    "amount": "125.50",
    "currency": "USD"
  },
  "captured_at": "2026-12-11T10:15:00Z"
}
~~~

Order Service receives the event, verifies the payment matches the order and that the current transition permits confirmation. If valid, Order updates its own state and emits `OrderConfirmed`.

Reporting consumes both events and updates its dedicated projection. It no longer needs to directly join internal transaction tables.

### 11.3. Data Flow After Separation

~~~mermaid
flowchart TD
    P["Payment Service"]
    PD[("Payment Database")]
    E1[("PaymentCaptured")]
    B["Broker"]
    O["Order Service"]
    OD[("Order Database")]
    E2[("OrderConfirmed")]
    R["Reporting Service"]
    RD[("Reporting Read Model")]
    P --> PD
    P --> E1
    E1 --> B
    B --> O
    O --> OD
    O --> E2
    E2 --> B
    B --> R
    E1 --> R
    R --> RD
~~~

Each service writes the data it owns. Communication happens via contracted events. Reporting combines data in its own read model.

### 11.4. What Changes Regarding Consistency

Previously, a single database transaction could update both tables at once. After separation, `PaymentCaptured` can arrive late or be redelivered. Order needs:

- an awaiting-payment state;
- an idempotent event handler;
- amount and `order_id` validation;
- transition guards;
- versioning to prevent overwrites;
- procedures to handle invalid or late events.

In return, Payment and Order can evolve internal schemas more independently. The system accepts communication lag and must handle eventual consistency.

## 12. Plan for Migrating Away from a Shared Schema

Splitting a schema used by multiple services must proceed step by step. Do not revoke direct access before knowing which consumers still depend on it.

### 12.1. Audit Dependencies

Inventory:

- services and batch jobs accessing each table;
- `SELECT`, `INSERT`, `UPDATE`, and `DELETE` queries;
- views, triggers, stored procedures, and foreign keys;
- shared ORM models or schema packages;
- transactions spanning multiple domains;
- reports, exports, and operational tools;
- fields used as implicit contracts.

Use query logs, tracing, code search, and conversations with owners. Do not rely solely on a list of known services; scheduled jobs or manual scripts can be hidden consumers.

### 12.2. Assign Owners and Access Policies

For each table or dataset, define:

- owner;
- write permissions;
- read permissions;
- published read contract;
- migration owner;
- consumers and their criticality;
- deadlines or roadmap to remove direct access.

### 12.3. Create Replacement Contracts

Choose APIs, integration events, read models, or data products as needed. Define schemas, semantics, versions, SLAs, and errors.

Do not build a generic API returning raw rows just to replace SQL queries. Contracts should reflect consumer needs.

### 12.4. Migrate Consumers Incrementally

A roadmap:

1. Create the new API or event.
2. Consumers start reading the new contract.
3. Compare new and old results during transition if needed.
4. Move business decisions to the owner.
5. Revoke direct access from consumers.
6. Monitor remaining queries and address missed consumers.
7. Remove old views, columns, or access paths when safe.

### 12.5. Migrating Data and Maintaining Consistency

When moving data to a new database:

- define the authoritative source at each stage;
- use snapshots and change data capture (CDC) when suitable;
- short-term dual-write may be needed, but data drift must be controlled;
- run reconciliation to detect discrepancies;
- define cutover timing and rollback capability;
- verify backups, restores, and access permissions.

CDC can assist migrations or projection building, yet it does not automatically create business contracts. Consumers should not depend directly on database change logs as if they were domain events if schemas and semantics are unmanaged.

### 12.6. Remove Old Access Paths

Remove direct read/write access only when:

- all consumers have been identified;
- critical consumers have migrated;
- telemetry shows zero legacy access over an appropriate window;
- scheduled jobs and operational tasks have been checked;
- the owner can support the new contract;
- recovery and reconciliation procedures are verified.

## 13. Trade-Offs and Limits

Reducing data coupling does not mean every query must go over HTTP or every table must sit on a separate server.

### 13.1. API Costs

APIs add latency, retries, authentication, versioning, and unavailability risk. If a page needs hundreds of small queries, a per-record API design may not fit. Query APIs, batching, or projections may be necessary.

### 13.2. Eventual Consistency

Events and read models reduce synchronous dependencies, yet consumer data can lag. Do not use lagged projections to decide operations requiring authoritative data at write time.

### 13.3. Operational Overhead

More databases, brokers, consumers, and projections increase monitoring, backup, schema management, and error-handling demands. Splitting services requires benefits commensurate with the costs.

### 13.4. A Shared Database Can Fit Some Stages

A modular monolith or transitioning system can share a physical database. What matters is:

- modules have clear table ownership;
- no cross-writes;
- cross-module access goes through internal APIs or query contracts;
- migrations are governed;
- dependencies can be verified;
- sharing a database is never assumed to grant unrestricted access.

A shared database server with governed schemas and ownership can serve as an intermediate step. It still has limits on deployment independence if modules depend on shared transactions or physical schemas.

## 14. Testing and Observing Data Coupling

Data boundaries must be protected with tests and telemetry, not just documentation.

### 14.1. Architecture Tests

Verify modules do not import ORM models or internal repositories of other modules. For separate services, verify packages or API clients do not access internal schemas.

### 14.2. Database Permission Tests

Confirm each service's role only holds write privileges on tables belonging to its owner. This can be verified via integration tests or deployment configuration checks.

### 14.3. Contract Tests

Verify APIs or events:

- required fields and types;
- units and meanings;
- errors and statuses;
- versions and compatibility;
- sensitive data is not exposed.

### 14.4. Migration Tests

Verify:

- migrations can run against realistic data close to production scale;
- old and new application versions are compatible during transition;
- backfills are re-runnable;
- rollbacks or recovery plans are defined;
- locks and migration duration do not cause disruption beyond limits.

### 14.5. Tracking Hidden Consumers

Observe:

- queries by database role;
- accessed tables and columns;
- endpoints or events consumers are using;
- schema and parsing errors;
- consumer versions;
- remaining direct accesses after publishing new contracts.

Telemetry confirms actual removal of dependencies rather than relying on assumptions that nobody uses an old column anymore.

## 15. Common Mistakes

### 15.1. Treating Multiple Services as Separated Data

Separating processes and repositories does not mean data ownership is separated. If every service modifies the same tables, coupling remains.

### 15.2. Sharing ORM Entities Across Services

Shared entities turn internal schemas into implicit contracts and force multiple teams to upgrade together. Publish DTOs/schemas per need and keep ORM models inside the owner.

### 15.3. Allowing Consumers to Write Owner Tables

Cross-writes bypass invariants and blur accountability. Use commands/APIs or event workflows so the owner controls transitions.

### 15.4. Treating Read Replicas as a Complete Decoupling Solution

Replicas reduce load but do not hide schemas if consumers still query internal tables directly. Read contracts and ownership remain necessary.

### 15.5. Using CDC Directly as Business Events Without Mapping

CDC reflects storage data changes. It may include technical updates, ordering, and database-dependent structures. When consumers need business facts, map and publish integration events with clear semantics.

### 15.6. Dropping Foreign Keys Without Replacing Guarantees

Removing cross-service FKs reduces physical coupling, yet you must define how references are validated, orphaned data is handled, and lifecycle deletions occur. Never drop integrity guarantees without a replacement mechanism.

### 15.7. Splitting Databases Before Defining Ownership

If data ownership is unclear, physical separation can turn the problem into overlapping APIs. Establish ownership and contracts first.

### 15.8. Prolonged Dual-Write

Writing in two places for extended periods risks data drift and ambiguity over the authoritative source. Dual-write requires a time limit, reconciliation, and an end plan.

### 15.9. Using Events for Every Query

Events fit change notifications, not always replacing authoritative queries. Choose APIs, projections, or events based on freshness needs and consumer decisions.

## 16. Process for Reviewing a Shared Schema

When assessing a system where multiple services access the same schema:

1. **Map access:** identify services, jobs, and tools reading/writing each table.
2. **Assign owners:** assign responsibility for schemas, invariants, migrations, and support per dataset.
3. **Classify access:** reads, writes, joins, FKs, triggers, views, stored procedures, and cross-domain transactions.
4. **Find implicit contracts:** columns, enums, defaults, units, and states relied on by consumers.
5. **Assess impact:** determine which consumers must change as the schema evolves.
6. **Choose replacement contracts:** APIs, events, projections, managed views, or data products.
7. **Block cross-writes:** use database privileges and architecture rules to enforce owners.
8. **Plan migration:** expand-contract, backfill, cutover, reconciliation, and deprecation.
9. **Test:** contract, permission, migration, architecture, and integration tests.
10. **Monitor:** confirm old consumers have stopped accessing structures before deleting them.

## 17. Review Checklist

Before accepting a shared data design, ask:

- [ ] Does every table or dataset have a clear owner?
- [ ] Does only the owner hold write and schema-change privileges?
- [ ] Do consumers read through published contracts?
- [ ] Are there direct queries against internal tables or columns?
- [ ] Are there joins, foreign keys, or transactions crossing service boundaries?
- [ ] Are field meanings, units, and statuses defined?
- [ ] Can migrations deploy while services are running multiple versions?
- [ ] Is there a consumer inventory and deprecation process?
- [ ] Do read models have dedicated owners and clear eventual consistency bounds?
- [ ] Are APIs or events versioned and contract-tested?
- [ ] Do database permissions block cross-writes?
- [ ] Have scheduled jobs, reports, and hidden consumers been checked?
- [ ] Is there a backfill, reconciliation, and cutover plan if splitting data?
- [ ] Have operational costs been weighed against independence benefits?

## 18. Key Takeaways

- Multiple services accessing one schema can create coupling even when deployed in separate processes.
- Dependencies can lie in table structures, field meanings, cross-writes, foreign keys, views, triggers, and transactions.
- An authoritative owner should govern data schemas, invariants, migrations, and write permissions.
- Consumers read through contracted APIs, integration events, projections, or data products; never treat internal tables as implicit APIs.
- Writing directly into another service's tables blurs ownership and can bypass business rules.
- Schema evolution requires versioning, expand-contract, backfills, consumer inventories, and paths to retire old structures.
- Dedicated databases, APIs, events, and read models carry trade-offs in latency, consistency, and operations.
- A shared schema can serve as a transitional step if owners, access rights, and contracts are clearly governed.

When data ownership and access contracts are explicitly defined, services can change internal storage structures with far fewer ripple effects. Service separation then reflects both business responsibilities and data control, rather than merely splitting processes while still sharing a single storage model.
