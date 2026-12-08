# Prohibiting Direct Access to Another Service's Tables Through Design Constraints

## 1. Context: data ownership in Microservices

When splitting a system into microservices, what matters is not merely separating code into repositories or deploying multiple containers. **Each service must have clear ownership over the data it is responsible for**, including rules for creation, modification, deletion, invariant validation, and publishing data for others to consume.

For example, in an e-commerce system:

- **Catalog** owns products, categories, descriptions, and canonical attributes.
- **Inventory** owns available stock, reservations, and stock deduction/restoration rules.
- **Order** owns orders, order lines, status history, and snapshots at order placement.
- **Payment** owns payment attempts, authorization/refund statuses, and transaction trails.
- **Customer** owns profiles and customer information within its scope.

If Order can run direct SQL to ```UPDATE inventory.stock```, or Payment runs ```SELECT orders.order_line``` on its own to enforce business rules, microservice boundaries have been breached even if the applications use HTTP in other flows.

**Design principle:**

> A service may only read/write data it owns through a data access layer under its own control. Other services wanting to consume or modify that data must go through **the owner's public contract**: command/query APIs, domain events, governed published datasets, or a well-defined integration interface.

This is not merely a "convention not to do it." In real systems, it must become **verifiable constraints** across design, source code, database permissions, infrastructure, CI/CD, and operations.

### Lesson objectives

After this lesson, learners can:

1. Explain why cross-service table access creates **data coupling**, breaks deployment independence, and can violate invariants.
2. Distinguish **valid consumption of published data** from querying another service's internal tables directly.
3. Build clear ownership models, contracts, and data-access matrices.
4. Apply database-per-service or schema-per-service with isolated principals/roles.
5. Design least-privilege SQL permissions so services cannot directly read/write another service's tables.
6. Add code, architecture, review, static checks, and integration tests to CI/CD.
7. Migrate a system using a shared database and cross-service joins to APIs, events, or read projections.
8. Design exceptions for analytics, CDC, data migrations, and break-glass access without erasing domain boundaries.

## 2. Why is directly accessing another service's tables dangerous?

### 2.1. Breaking ownership of business invariants

Suppose Inventory enforces the rule **do not reserve more stock than is sellable**. An official `ReserveStock` operation must:

1. Check `reservationId` to guard against duplicate requests.
2. Verify available stock inside an appropriate transaction.
3. Create the reservation and update quantities using safe concurrency control.
4. Record an outbox event if downstream notification is needed.
5. Commit or roll back all changes atomically.

If Order bypasses the Inventory API and executes:

```sql
-- Anti-pattern: Order mutates a table owned by Inventory directly.
UPDATE inventory.stock
SET available = available - 2
WHERE sku = 'SKU-42';
```

then the transaction may skip creating a reservation, skip writing audit trails, skip emitting `StockReserved`, and fail to protect `available >= 2`. One shortcut breaks the invariant even when the official API is designed properly.

**Every write with business meaning must pass through the principal authorized to protect invariants.** Another service must not become a co-owner simply because its database account has broad privileges.

### 2.2. Schema coupling

Suppose Order reads ```inventory.stock.available``` and depends on column names or Inventory's normalization layout. When Inventory changes its schema:

- Renaming ```available``` into a value derived from balances + reservations.
- Splitting one table into several tables.
- Changing representations for currency, status, or effective timestamps.
- Adding reservation rules per warehouse/lot.

Order can break without any API contract change. Inventory is forced to delay migrations or deploy in lockstep with Order. **An internal database schema has inadvertently become an unversioned public API.**

### 2.3. Transaction and read-timing coupling

A cross-schema SQL `JOIN` within the same database may look convenient. Yet when services move to independent databases, that `JOIN` stops working. If two services mutate each other's tables in one transaction, separating databases pushes business invariants into unmanageable distributed transactions.

Moreover, reading tables directly does not guarantee full **business semantics**. For instance, ```status='PENDING'``` in Payment might mean "reconciling with gateway," not "failed." Reading raw data and inferring meaning easily leads to wrong decisions.

### 2.4. Security and operational risks

Over-privileged accounts expand the blast radius if a service suffers a vulnerability or credential leak:

- A bug in Order could delete Customer data.
- SQL injection in one service could read sensitive tables outside its domain.
- A database migration run by service A could lock or break B's schema.
- Audits can no longer distinguish which authorized actor mutated data.
- Teams can accidentally depend on read/write paths unmonitored by the owner.

**Least privilege and service-owned credentials** are technical safeguards against real damage, not merely code organization advice.

## 3. Defining proper boundaries: who owns the data?

### 3.1. Ownership by semantics, not by table name

A service can own **a copy of data with different semantics** from the original source.

Examples:

- Customer owns the current default address.
- Order owns the **deliveryAddressSnapshot** confirmed for each order.
- Catalog owns the current product name.
- Order owns **productNameAtPurchase** for displaying historical invoices.
- Payment owns the gateway authorization status.
- Order owns the order status derived from payment outcomes.

Values that look alike are not necessarily a shared record. Determining the owner rests on **who has authority to decide, update, and protect the data's invariants**.

### 3.2. Sample ownership table

| Data domain | Owner service | Who may write? | How do others use it? |
| --- | --- | --- | --- |
| Product, category | Catalog | Catalog | Catalog API; `ProductChanged` event; search projection |
| Stock balance, reservation | Inventory | Inventory | Reserve/Release commands; Availability query/events |
| Order, order lines | Order | Order | Order API; `OrderPlaced`/`Confirmed` events |
| Payment attempt, refund | Payment | Payment | Payment API; `PaymentAuthorized`/`Declined` events |
| Customer profile | Customer | Customer | Customer API; controlled minimal copies |
| Analytics aggregates | Reporting | Reporting pipeline | Read models, event projections, or governed datasets |

At service boundaries, **the data owner defines publishable reads and valid write behaviors**. Consumers must not unilaterally read source tables simply because the API lacks a needed endpoint yet.

### 3.3. Distinguishing ownership from physical placement

Several deployment models exist:

1. **Database-per-service:** each service has a dedicated database/cluster or logical database and dedicated credentials.
2. **Schema-per-service on one DB server:** each service has its own schema and role, granted privileges solely within its own schema.
3. **Shared database without privilege boundaries:** multiple services share credentials holding privileges across tables; this state requires remediation.
4. **Event-driven read models:** services store copies received from event contracts, without write access to another service's authoritative source.

Model 1 usually yields clearer protective walls, yet **a separate database server per service is not mandatory**. With model 2, separating schemas and roles provides solid guardrails for transition stages. If every service uses one superuser account or shared role, splitting schemas is merely naming organization, not enforcement.

## 4. Designing public contracts instead of shared tables

### 4.1. Command APIs for write operations

If Order needs to hold stock, it sends a **business command** to Inventory rather than running `UPDATE` directly on stock tables.

```http
POST /reservations
Idempotency-Key: reservation-R-123
Content-Type: application/json

{
  "reservationId": "R-123",
  "orderId": "O-456",
  "sku": "SKU-42",
  "quantity": 2
}
```

Inventory enforces invariants, runs its transaction, and records the reservation. The response carries business meanings like `RESERVED`, `OUT_OF_STOCK`, `ALREADY_RESERVED`, or `PROCESSING`, per contract.

Command APIs help:

- Hide table structures, exposing only valid capabilities.
- Let the owner service enforce authorization and validation.
- Apply one invariant-protection mechanism across REST, message consumers, and batches.
- Allow internal storage schemas to change while keeping contracts stable.
- Trace `requestId`, business operation, and version.

### 4.2. Query APIs when fresh, authoritative data is required

If Order needs to check current reservation status to answer a user, Inventory can provide:

```http
GET /reservations/R-123
```

The response should express **supported semantics** rather than exposing raw DB rows. For example:

```json
{
  "reservationId": "R-123",
  "status": "RESERVED",
  "quantity": 2,
  "version": 7
}
```

When data must be fresh at decision time, a query API or a command checked inside the owner is more appropriate than a stale read projection. However, **reading state in one call and writing decisions in another service** can create a TOCTOU race; final invariants must be checked at the owner upon commit.

### 4.3. Domain events for asynchronous reactions

For example, Inventory publishes ```StockReserved``` after its local transaction commits; Order consumes it to advance the workflow.

```json
{
  "eventId": "evt-789",
  "eventType": "StockReserved",
  "schemaVersion": 1,
  "reservationId": "R-123",
  "orderId": "O-456",
  "sku": "SKU-42",
  "quantity": 2,
  "occurredAt": "2026-01-15T10:30:00Z"
}
```

Consumers need idempotency and handling for duplicate or out-of-order events. Events should state what **has occurred**, rather than publishing entire row schemas as immutable contracts.

### 4.4. Read projections and snapshots

When a screen displays Orders, Products, and Shipments together, synchronously calling three services for every row raises latency. You can:

- Use API composition/BFF to fetch from owners.
- Store **point-in-time snapshots** (e.g., product name at purchase) owned by Order.
- Build a dedicated **read projection** for queries fed by public events.
- Create a search index or analytics store with dedicated data permissions and governance.

Projections are **derived data** and must never silently become a new write source for the owner. Track update lag, replay/backfill mechanisms, and stale-data visibility.

## 5. Right and wrong diagrams

### 5.1. Anti-pattern: reading/writing across each other's tables

```mermaid
flowchart LR
    O["Order Service"] --> ODB[("orders schema")]
    I["Inventory Service"] --> IDB[("inventory schema")]
    O -. "Direct SELECT / UPDATE" .-> IDB
    I -. "Direct JOIN / UPDATE" .-> ODB
```

Even when services deploy independently, they have **cross-boundary data coupling**. One internal DB change can break the rest.

### 5.2. Clear data boundaries

```mermaid
flowchart LR
    O["Order Service"] --> ODB[("orders schema / DB")]
    I["Inventory Service"] --> IDB[("inventory schema / DB")]
    O -->|"ReserveStock command"| I
    I -. "StockReserved event" .-> O
    I -. "InventoryPublicEvent" .-> P["Read projection"]
    Q["Reporting / Query API"] --> P
```

In the second diagram:

- Order holds database credentials only for Order data.
- Inventory holds credentials only for Inventory data.
- Order must use the Inventory contract to modify reservations.
- Reporting does not read live Inventory tables directly, using projections or controlled published datasets instead.

Note: a clean diagram is insufficient if Order's credential still holds `UPDATE` privileges on Inventory tables. **Boundaries must be verified with real permissions.**

## 6. Defense in depth: multiple layers of constraints

No single mechanism protects every situation. Design should include these layers:

| Layer | Constraint | What it prevents |
| --- | --- | --- |
| Domain design | Documented owners, aggregates, invariants, contracts | Confused data responsibilities and write paths |
| Code architecture | Package/module dependency rules, separate repositories/adapters | Code calling internal APIs or crossing DAO boundaries |
| Database permissions | Per-service roles, least privilege, schema grants | Direct cross-service `SELECT`/`INSERT`/`UPDATE`/`DELETE` |
| Network/IAM | Segmentation, identity, and secret isolation | Services connecting to unowned DBs |
| Contracts | Versioned REST/gRPC/event schemas | Consumers binding to internal table layouts |
| CI/CD | Static checks, privilege tests, migration gates | New violations slipping into builds/releases |
| Observability | Access audits, denied queries, dependency maps | Undetected violations and blind investigations |
| Governance | Ownership registry, ADRs, time-bound exceptions | "Temporary shortcuts" hardening into permanent coupling |

**Database permissions** form a strong barrier against direct SQL access; **architectural tests** give early warnings at build time; **contract design** provides legitimate paths to meet business needs.

## 7. Database-per-service: clear physical boundaries

An isolated data architecture:

```mermaid
flowchart TB
    O["Order Service - orders_app identity"] --> ODB[("Orders DB")]
    I["Inventory Service - inventory_app identity"] --> IDB[("Inventory DB")]
    O -->|"ReserveStock API"| I
    I -. "Events" .-> O
    O -. "No DB access" .-> IDB
```

Advantages:

- Each service has its own database endpoint and principal.
- Inventory migrations do not touch permissions on Order tables.
- Storage engines can be tailored per domain when genuinely needed.
- Backup, restore, scaling, and isolation settings become clearer per service.
- One service's credentials do not implicitly read/write another's data.

Trade-offs:

- More databases/clusters raise operational, backup, migration, monitoring, and secrets overhead.
- Cross-domain `JOIN`s can no longer run directly.
- Cross-database transactions must be redesigned as business workflows rather than a single local ACID transaction.
- Reporting requires derived data paths or a data platform.

**The goal is not "give every service a dedicated PostgreSQL server at all costs."** The goal is ownership, isolation, and independent changeability; physical infrastructure can be shared when permissions and risks are properly managed.

## 8. Schema-per-service: starting by separating schemas and roles

When multiple services share one PostgreSQL database, you can keep the same cluster while enforcing:

- ```orders``` schema for Order.
- ```inventory``` schema for Inventory.
- Runtime role ```orders_app``` reading/writing only required Order tables.
- Runtime role ```inventory_app``` reading/writing only required Inventory tables.
- Migration/DDL roles **separate** from runtime roles, granted via controlled pipelines.
- No shared all-powerful application role, and no `SUPERUSER`/`BYPASSRLS` for runtime accounts.
- Avoid ```GRANT SELECT ON ALL TABLES IN SCHEMA public TO PUBLIC``` and clean up overly broad legacy provisioning grants.

### 8.1. Privilege principles

In PostgreSQL, permissions span multiple layers: `CONNECT` on databases, `USAGE` on schemas, table/sequence/function grants, role memberships, and existing defaults. A role can inherit privileges **indirectly via role membership or `PUBLIC`**.

Therefore, do not look at a single direct `REVOKE` command and assume isolation holds. Verify **effective privileges** by opening an actual session with the service role.

### 8.2. Illustrative PostgreSQL SQL template

The following example illustrates setting up **separate application accounts and schema isolation** inside a database managed by an admin-controlled owner/migration role. Execute with an appropriately privileged admin role; inspect current grants/ownership before applying to real systems.

```sql
-- Run by DBA/provisioning automation with sufficient privileges.
-- Example database: commerce.
-- Credentials and passwords are managed in secret manager/IAM;
-- DO NOT embed passwords in source code or migrations.

CREATE ROLE orders_app LOGIN;
CREATE ROLE inventory_app LOGIN;

CREATE SCHEMA IF NOT EXISTS orders;
CREATE SCHEMA IF NOT EXISTS inventory;

-- Grant USAGE only on the required schema.
GRANT USAGE ON SCHEMA orders TO orders_app;
GRANT USAGE ON SCHEMA inventory TO inventory_app;

-- Runtime privileges on tables owned by each service.
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA orders TO orders_app;

GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA inventory TO inventory_app;

-- If services use sequences; grant only minimal necessary privileges.
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA orders
TO orders_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA inventory
TO inventory_app;

-- Revoke accidental direct grants (only part of the setup).
REVOKE ALL ON SCHEMA inventory FROM orders_app;
REVOKE ALL ON ALL TABLES IN SCHEMA inventory FROM orders_app;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA inventory FROM orders_app;

REVOKE ALL ON SCHEMA orders FROM inventory_app;
REVOKE ALL ON ALL TABLES IN SCHEMA orders FROM inventory_app;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA orders FROM inventory_app;
```

**Important points before executing:**

1. ```CREATE ROLE ... LOGIN``` does not configure passwords or specific auth mechanisms; use infrastructure-managed credentials. Roles may already exist, so provisioning must be environment-idempotent.
2. ```GRANT ON ALL TABLES``` applies to existing tables at execution time and does not automatically grant privileges on future tables.
3. If ```orders_app``` owns a table, or receives privileges via role membership or `PUBLIC`, revoking a direct grant may **not** remove effective access.
4. Determine who holds `CREATE` rights on schemas and use dedicated migration roles. Normal runtime roles do not need `CREATE`/`ALTER`/`DROP`.
5. The ```public``` schema and legacy grants may expose objects to many roles; audit and clean them up before trusting isolation.
6. If the database contains ```SECURITY DEFINER``` functions, views running with owner privileges, FDWs, or proxies with broad credentials, treat them as additional data access paths to control.
7. Do not run `REVOKE` in production without knowing which legacy apps still depend on those privileges; it could cause outages. Execute alongside a migration plan and privilege testing.

### 8.3. Default privileges for new tables

If future tables are created by a dedicated DDL role such as ```orders_ddl```, configure default privileges **for objects created by that role**:

```sql
-- Run as orders_ddl (or an appropriately privileged management role).
ALTER DEFAULT PRIVILEGES FOR ROLE orders_ddl
IN SCHEMA orders
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO orders_app;

ALTER DEFAULT PRIVILEGES FOR ROLE orders_ddl
IN SCHEMA orders
GRANT USAGE, SELECT ON SEQUENCES TO orders_app;
```

Note: default privileges apply per **object creator role** and declared scope; if migrations run under another role, these rules will not trigger. Migration pipelines must clarify object ownership and confirm effective grants on each release.

### 8.4. Verifying a role cannot read outside tables

A test running on an actual ```orders_app``` connection:

```sql
-- Connect as orders_app, NOT DBA/superuser.
SELECT * FROM orders.order_header LIMIT 1;

-- Must be denied if boundaries are configured properly:
SELECT * FROM inventory.stock LIMIT 1;

-- Must be denied:
UPDATE inventory.stock
SET available = 0
WHERE sku = 'SKU-42';
```

This is a privilege verification example—**do not run destructive `UPDATE` queries in production**. Use test databases, rolled-back transactions, and proper fixtures; tests can also inspect privilege metadata instead of issuing destructive SQL.

Beyond runtime probes, PostgreSQL provides functions such as:

```sql
SELECT
  has_schema_privilege('orders_app', 'inventory', 'USAGE')
    AS can_use_inventory_schema,
  has_table_privilege('orders_app', 'inventory.stock', 'SELECT')
    AS can_select_inventory_stock,
  has_table_privilege('orders_app', 'inventory.stock', 'UPDATE')
    AS can_update_inventory_stock;
```

Expected values for cross-service access are `false` when the table exists and isolation policy applies. Check grants inherited via membership/`PUBLIC`, database owners, object owners, and indirect paths—not just these three columns.

## 9. Do not overlook credentials and connection pools

Role-based isolation fails if:

- Every service uses a single ```db_admin``` account in environment variables.
- Teams share the same connection string for "configuration convenience."
- App runtime runs under the migration/DDL role.
- A connection pool/proxy in front of the DB logs in as one all-powerful role instead of per-service identities.
- Inventory secrets sit inside Order configs or CI jobs.
- Sidecars or scheduled jobs carry shared credentials unmanaged as distinct access principals.

Good design:

1. A separate **runtime principal** per service and environment.
2. A separate higher-privilege **migration/DDL principal**, usable only by trusted pipelines.
3. Secret management/IAM and rotation; never commit credentials to Git.
4. Restrict network/identity connections where supported by DB architecture and infrastructure.
5. Audit DB username, client application name, and workload identity.
6. Never use production service accounts in local development/testing.
7. Configure connection proxies to preserve identity or user mapping rather than collapsing traffic into superuser.

If a proxy pool is mandatory, verify how it forwards or impersonates identities so **the database still enforces proper permissions**. Client-side restrictions mean little if the proxy executes everything as superuser.

## 10. Controls at the network and infrastructure layers

### 10.1. Separate DB endpoints

When Order and Inventory have distinct database endpoints, use firewalls/security groups or network policies so Order connects only to Order DB and Inventory only to Inventory DB.

A model:

```mermaid
flowchart LR
    O["Order workload identity"] -->|"Allowed"| ODB[("Orders DB")]
    I["Inventory workload identity"] -->|"Allowed"| IDB[("Inventory DB")]
    O -. "Denied by network/IAM" .-> IDB
    I -. "Denied by network/IAM" .-> ODB
```

This is a supplementary guardrail. **Network segmentation does not replace database permissions** when a shared endpoint serves multiple schemas/tenants: letting Order reach the shared PostgreSQL port does not mean Order may read every schema inside.

### 10.2. Kubernetes NetworkPolicy

In a Kubernetes cluster, Order's egress policy can restrict TCP traffic strictly to allowed DB endpoints, DNS, and required public services. However:

- `NetworkPolicy` enforcement depends on CNI/network plugin capabilities; verify the implementation.
- Kubernetes policies do not configure SQL permissions.
- If every service uses the same database host/port, IP/port blocking **cannot distinguish schemas**.
- External managed DBs, NAT, service meshes, and DNS require thoughtful design.
- Overly broad rules such as allowing egress across an entire namespace defeat the goal.

Use **network policies to restrict connectivity paths** and **roles/privileges to restrict objects inside the DB**.

### 10.3. Cloud IAM and identity

For databases supporting IAM authentication or workload identity, map each service identity to a scoped database role. Ensure DB administration and migration paths have distinct identities. Never default to sharing one IAM role across all workloads.

Control plane permissions must also be separated: who can rotate secrets, edit DB IAM policies, switch service accounts, or run migrations? If any pipeline can grant itself full DB access, runtime boundaries are easily bypassed.

## 11. Code controls: repositories and adapters know only their own data

### 11.1. Ports and Adapters / Layered Architecture

Inside the Order service, structure the codebase like:

```text
order-service/
  src/main/java/com/example/order/
    domain/
      Order.java
      OrderLine.java
    application/
      port/in/PlaceOrderUseCase.java
      port/out/OrderRepositoryPort.java
      port/out/InventoryReservationPort.java
      PlaceOrderService.java
    adapter/in/web/
      OrderController.java
    adapter/out/persistence/
      OrderJpaAdapter.java
    adapter/out/inventory/
      InventoryHttpAdapter.java
    config/
      Wiring.java
```

**`OrderRepositoryPort`** is the contract for storing Order-owned data. **`InventoryReservationPort`** is a port calling Inventory's public business capability—not an interface letting Order touch ```inventory.stock```.

Port example:

```java
package com.example.order.application.port.out;

public interface InventoryReservationPort {
    ReservationResult reserve(
        String reservationId,
        String orderId,
        String sku,
        int quantity
    );
}
```

An HTTP adapter may implement it:

```java
package com.example.order.adapter.out.inventory;

public final class InventoryHttpAdapter
        implements InventoryReservationPort {
    private final InventoryClient client;

    public InventoryHttpAdapter(InventoryClient client) {
        this.client = client;
    }

    @Override
    public ReservationResult reserve(
            String reservationId,
            String orderId,
            String sku,
            int quantity) {
        return client.reserve(
            reservationId, orderId, sku, quantity);
    }
}
```

```InventoryClient``` is a client for the public API; its implementation requires timeouts, idempotency keys, error classification, and contract tests. It is **not** a JDBC client connecting to the Inventory database.

### 11.2. Avoid shared entity libraries across services

If Order imports JPA entity ```InventoryStockEntity``` from a shared library, that entity brings schema assumptions along and can force services to coordinate table migrations.

Instead:

- Use versioned API/event DTOs defined and governed as **public contracts**.
- Keep JPA entities, repositories, and migration scripts **private** inside the owner service.
- Do not create shared "common database models" used directly by all services.
- Share only genuinely generic, stable utilities if helpful; never put domain ownership into a common module.

A public contract can be OpenAPI/gRPC proto/event schema. It needs clear semantics and a versioning policy, not raw serialization of internal tables.

### 11.3. Package-private and module boundaries

In Java, visibility (`package-private`), modules, Maven/Gradle dependencies, and architecture tests restrict invalid imports. They catch code coupling at build time.

However, **separating source packages cannot stop a raw SQL string from executing over an over-privileged credential**. Code architecture must therefore be paired with database permissions.

## 12. Automated checks in CI/CD

### 12.1. Dependency checks

Pipelines can forbid:

- Order modules depending on package ```com.example.inventory.persistence..```.
- Directly importing Inventory JPA entities/repositories.
- Using shared schema-migration JARs lacking a single clear owner.
- Writing SQL referencing the Inventory schema in Order source or migrations, except explicitly governed entries.
- Opening database connections to another service from runtime configuration.

Illustrative ArchUnit example:

```java
@AnalyzeClasses(packages = "com.example.order")
class OrderArchitectureTest {

    @ArchTest
    static final ArchRule noInventoryPersistenceDependency =
        noClasses()
            .that().resideInAPackage("com.example.order..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "com.example.inventory.persistence..",
                "com.example.inventory.adapter.out.persistence.."
            );
}
```

This rule detects **compile-time dependencies**, not all SQL strings or reflection. Add static scanning and runtime authorization tests as well.

### 12.2. Static SQL checks

CI can include static checks:

- An allowlist of schemas/tables each service may use.
- Scanning SQL migrations, jOOQ generated sources, native queries, and repository annotations.
- Failing builds when a service references qualified names of unauthorized schemas.
- Mandatory deliberate review for dynamic SQL, stored procedures, views, or FDWs.
- Allowing overrides only with justification and expiration dates.

Do not simply run ```grep "inventory."``` and assume every violation is caught. Queries can use unqualified table names, `search_path`, aliases, views, stored procedures, dynamic SQL, or metadata. Static checks provide **early warning**, while database permissions act as the final barrier.

### 12.3. Integration tests using the service runtime role

Create a test database fixture with at least two schemas and two roles. When running Order integration tests:

1. Connect as ```orders_app```, not a DBA role.
2. Verify Order use cases succeed with proper privileges on Order tables.
3. Verify direct access to Inventory tables is rejected.
4. Run concurrency tests for critical invariants.
5. Verify runtime roles cannot `CREATE`/`ALTER`/`DROP` unowned tables or schemas unless needed.
6. Verify migrations run via a dedicated DDL role without requiring runtime privilege escalation.
7. Verify privileges on newly created tables/sequences post-migration.

These are **negative security tests**: the build passes only when permitted behaviors succeed and forbidden behaviors fail.

### 12.4. Migration gates

When a PR adds a table, the pipeline needs to know:

- Which owner service owns the table?
- Which schema does it live in?
- Which role executes the migration?
- Are new runtime grants minimal and sufficient?
- Does it accidentally add foreign keys/`JOIN`s requiring cross-service transactions?
- Must any public API/event contract be updated?
- Is any other application role granted direct cross-boundary access?

Keep ownership metadata or ADRs close to source code so reviewers have clear grounds. Never let a "one-off temporary grant" linger forever in IaC/migrations.

## 13. Cross-service JOINs: what replaces them?

Suppose an Order History page displays order ID, product name, quantity, and shipment status. Previously a query ran:

```sql
-- Anti-pattern when each schema is a separate domain.
SELECT o.order_id, p.name, oi.quantity, s.status
FROM orders.order_header o
JOIN orders.order_item oi ON oi.order_id = o.order_id
JOIN catalog.product p ON p.id = oi.product_id
JOIN fulfillment.shipment s ON s.order_id = o.order_id;
```

This query couples Order directly to the Catalog and Fulfillment schemas. Alternatives:

### 13.1. Snapshot at transaction creation time

Order stores ```product_name_at_purchase```, ```unit_price_at_purchase```, and currency on order items. This is **data owned by Order**, because historical invoices must reflect the name/price locked at purchase rather than shifting whenever Catalog changes.

Advantage: avoids calling Catalog to render history and accurately reflects purchase-time semantics.

Limitation: unsuitable if the UI wants **current** product status (e.g., whether it is still for sale) without an update feed.

### 13.2. API composition or BFF

A query service/BFF calls Order API, Catalog API, and Fulfillment API, merging DTOs for the screen. Each service retains ownership.

Advantage: data can be near real-time without full replication.

Trade-offs: fan-out, latency, and end-to-end availability; apply batch endpoints, caching, and appropriate timeouts. Do not turn the BFF into a writer mutating service databases directly.

### 13.3. Materialized read projection

Create ```order_history_view``` in a separate read store consuming events from Order, Catalog, and Fulfillment via public contracts.

Advantage: fast queries without multiple synchronous hops.

Trade-offs: eventual consistency, replay, backfill, schema evolution, and event-ordering issues. A read projection **does not own source data** and is updated only from published data.

### 13.4. Governed analytical dataset

A data warehouse or lakehouse can ingest data from services under security and ownership policies for reporting/BI. This is an **analytical system** with separate SLAs and permissions—not a way for Order to read Inventory schemas directly inside order-processing transactions.

Distinguish operational paths from analytical paths: aggregate reports can tolerate delayed data; stock-hold or payment decisions typically require tighter invariants and freshness.

## 14. Is CDC a valid exception?

**Change Data Capture (CDC)** reads a change stream from an owner database to build projections or synchronize data. However, a consumer service running `SELECT`/`UPDATE` directly against another owner's tables does not become valid just by calling it "CDC."

CDC requires these constraints:

1. **The owner actively publishes the stream** or published dataset under a clear contract.
2. Replication/logical decoding privileges are granted only to governed connectors/pipelines, not arbitrary services.
3. Consumers rely on a published data schema or stable mapping layer rather than treating physical table layouts as permanent APIs.
4. When the owner alters schemas, compatibility, versioning, and consumer migration mechanisms exist.
5. Controls cover PII, sensitive data, retention, reprocessing, auditing, and deletion.
6. Projections built from CDC must never bypass command APIs to change authoritative data.
7. Published data sources have explicit purpose and accountability—never expose the entire database log indiscriminately.

With raw CDC tightly tied to table schemas, coupling still exists. If an organization chooses it for performance or legacy migration, **acknowledge and govern that coupling** rather than claiming full independence.

## 15. Designing transactions after banning cross-service writes

A common objection is:

> "Currently Order updates both Order and Inventory tables in one transaction. If we forbid that, how do we keep orders and stock matched?"

The answer starts from **business invariants**, not from trying to keep a cross-domain SQL transaction alive at all costs.

### 15.1. Local transactions per owner

Order creates a `Pending` Order and writes an outbox event in Order's local transaction. Inventory receives `ReserveStock` and commits the reservation in Inventory's local transaction. Order updates its state based on the result/event.

```mermaid
sequenceDiagram
    participant U as Client
    participant O as Order
    participant ODB as Order DB
    participant I as Inventory
    participant IDB as Inventory DB
    U->>O: PlaceOrder(orderId, requestId)
    O->>ODB: Local transaction: Pending + outbox
    ODB-->>O: Commit
    O-->>U: 202 Accepted / Pending
    O->>I: ReserveStock(reservationId)
    I->>IDB: Local transaction: stock + reservation + outbox
    IDB-->>I: Commit
    I-->>O: StockReserved event/result
    O->>ODB: Local transaction: Pending -> Confirmed
```

This is an illustrative approach. If a synchronous response is required, the design may await `ReserveStock` within a bounded timeout, but **never keep the Order DB transaction open across network calls** absent extreme, tightly controlled justification.

### 15.2. Safeguards to enforce

- Inventory protects the invariant against over-reserving under concurrency.
- Order enforces valid order states and guards against duplicate creation per request ID.
- Communications implement idempotency, timeouts, retry budgets, and unknown-outcome handling.
- When Inventory reserves stock but Order fails, support retries or controlled reservation release.
- Reconcile stuck `Pending` states.
- Use outbox/inbox when durable message emission and consumption are needed.
- Never equate Saga compensation with absolute SQL rollback.

**Not every invariant should be split.** If a dataset truly requires atomic decisions, cannot be compensated, and lacks a suitable protocol, consider keeping it inside a single owner/service boundary rather than over-fragmenting.

## 16. Data contracts must carry versions and semantics

A public API/event should clearly define:

- Business intent, not just field names.
- Schema and validation.
- Meaning of statuses and valid state transitions.
- Consistency model: immediate, read-after-write, or eventual consistency.
- Idempotency/duplicate/retry semantics.
- Authorization and access scope.
- Backward/forward compatibility.
- Owner responsibilities upon change.
- SLA/SLO and query limits.
- Retention, privacy, and data deletion policies where relevant.

For example, ```InventoryAvailabilityChanged``` should specify whether "available" already deducts active holds, aggregate version, warehouse, and effective timestamp. Otherwise consumers can misinterpret data even without reading tables directly.

### 16.1. Contract-first reduces pressure to "ask for DB access"

When owners fail to expose needed queries or events, teams turn to shortcuts. Instead of granting table `SELECT`, put the need into the contract backlog:

1. Consumer describes the business decision or UI screen requiring the data.
2. Owner confirms publishable fields and required consistency.
3. Choose query API, event, snapshot, or read projection.
4. Define schema/version and run contract tests.
5. Measure latency/traffic costs and tune batching/caching.
6. Only afterward deny or revoke legacy direct SQL privileges.

Ensuring **the legitimate path is capable and ergonomic** is essential so enforcement does not obstruct delivery.

## 17. Migration process from a shared database to clear ownership

A legacy system may hold numerous cross-schema queries; an immediate `REVOKE` will cause outages. Migrate incrementally.

### Phase 1: Map the current state

Gather scoped inventory:

- Applications/service accounts currently connecting.
- Which tables are read/written by which services.
- Cross-schema `JOIN` queries and stored procedures.
- Batch jobs/BI scripts holding cross-domain permissions.
- Shared ORM entities/repositories.
- Multi-domain transactions enforcing hard invariants.
- Shared credentials/secrets and migration pipelines.

Sources include database audit/query logs, connection metadata, source code, ORM mappings, application metrics, and owner interviews. Watch for **rare paths** like month-end jobs, backfills, and manual data fixes.

### Phase 2: Establish owners and contracts

Build an ownership matrix per table/aggregate group. For shared data, decide:

- Which service is the authoritative writer?
- Do others need current data or historical snapshots?
- Which read/write paths should be separated first?
- Do any invariants compel two modules to share an owner?
- Can interactions move to APIs, events, or read models?

Document major decisions with ADRs. Do not merely rename schemas while keeping the same shared `UPDATE` rights.

### Phase 3: Separate write paths first

Prioritize **eliminating cross-service writes**, as they directly break invariants. Move updates/deletes to owner-controlled command APIs. When two services must coordinate, design state machines, outbox, and compensation where appropriate.

Ensure there are **no dual authoritative writers**. If dual-write is needed during migration, define the source of truth, replay/idempotency, and transition phases so two sources never make independent decisions.

### Phase 4: Separate read paths

Move `SELECT`/`JOIN` queries to query APIs, batch APIs, snapshots, or projections. For hot reads, measure load and freshness requirements before choosing. Avoid turning every read into synchronous calls if that creates N+1 patterns, high latency, or tight availability coupling.

### Phase 5: Separate runtime credentials

Create dedicated ```orders_app```, ```inventory_app```, and migration roles with least privilege. Run staging with future-state permissions and integration tests.

Do not use admin credentials in tests, as that masks permission bugs. Check for grants via `PUBLIC`, role memberships, views, functions, and proxy credentials.

### Phase 6: Revoke legacy privileges incrementally

In controlled stages:

1. Observe live cross-access after code changes.
2. Alert if legacy queries still appear.
3. Enforce blocking in staging, then canary/small groups with a rollback plan.
4. `REVOKE` out-of-ownership grants after dependencies are resolved.
5. Run negative permission tests and watch error logs.
6. Expand rollout steadily; do not leave old accounts with full privileges indefinitely.

Rollback procedures must **restore service behavior** without quietly weakening boundaries indefinitely. If a temporary exception is unavoidable, record an owner, deadline, and removal plan.

### Phase 7: Move to physical databases if beneficial

Once schema/role isolation and code contracts stabilize, consider separating physical databases to optimize isolation, backups, scaling, and independent deployments.

**Splitting databases too early**, while code still relies on cross-schema joins, turns a relatively localized refactor into a risky migration.

## 18. Governed exceptions: reporting, support, backfill, and break-glass

Do not interpret the principle as "nobody outside the owner service may ever touch data under any circumstance." **Governed operational principals** need access for distinct purposes, outside normal runtime business logic of another service.

### 18.1. Analytics and data platforms

Data pipelines may be granted read access to permitted published datasets for reporting, obeying data classification, masking, retention, and auditing. Prefer access via CDC/public exports or owner-controlled read replicas/projections.

Key rule: **Order runtime** must never borrow analytics credentials to `SELECT` Inventory tables. Analytics accounts must be monitored, scoped to approved datasets, and never used as transactional shortcuts.

### 18.2. Support and troubleshooting

Operations engineers may need to inspect system state during incidents. Use:

- Read-only diagnostic roles scoped to actual needs.
- Just-in-time access with approval for sensitive data.
- Query auditing and environment boundaries.
- Support tools/APIs masking PII where appropriate.
- Never use production admin credentials in daily automation.

### 18.3. Backfill and migration

A migration may need to read legacy sources across domains or run CDC to populate a new model. This must be **a bounded job with an approved scope**, featuring idempotency, checkpoints, reconciliation, and a stop plan.

Never let a migration script turn into a permanent service holding broad cross-domain privileges without ownership.

### 18.4. Break-glass

When critical incidents require emergency access, enforce:

- An emergency principal separate from service runtime accounts.
- Approval, logging, and time limits.
- Tracking who accessed what and what changed.
- Privilege revocation immediately post-incident.
- Post-incident review to address root causes.

**Governed operational exceptions do not justify service A directly depending on service B's tables** in routine production flows.

## 19. Sample data-access matrix for a system

| Caller / principal | orders tables | inventory tables | payment tables | Permitted contract |
| --- | --- | --- | --- | --- |
| `orders_app` | Read/Write within Order scope | **Deny** | **Deny** | Inventory API, Payment API/events |
| `inventory_app` | **Deny** | Read/Write within Inventory scope | **Deny** | Appropriate Order command/event contracts |
| `payment_app` | **Deny** | **Deny** | Read/Write within Payment scope | Payment gateway, Order events |
| `reporting_pipeline` | Read approved published data | Read approved published data | Read classified/approved data | CDC/export/warehouse; no OLTP writes |
| `ddl_migration_orders` | Approved Order DDL | **Deny** | **Deny** | Governed migrations |
| `admin_breakglass` | Per approved scope | Per approved scope | Per approved scope | Audited, time-bound, controlled |

In practice, privileges do not have to be blanket Read/Write on every internal table. Grants can be scoped per table, view, or stored procedure where appropriate. Yet the **service-boundary rule** remains: a service's runtime principal cannot directly manipulate authoritative data owned by another service.

### 19.1. Documenting data owners

A concise manifest example:

```yaml
data_domains:
  orders:
    owner_service: order-service
    runtime_role: orders_app
    schema: orders
    authoritative_tables:
      - order_header
      - order_item
    contracts:
      commands: [PlaceOrder, CancelOrder]
      queries: [GetOrder, ListOrders]
      events: [OrderPlaced, OrderConfirmed]
    cross_domain_direct_sql: prohibited

  inventory:
    owner_service: inventory-service
    runtime_role: inventory_app
    schema: inventory
    authoritative_tables:
      - stock
      - stock_reservation
    contracts:
      commands: [ReserveStock, ReleaseReservation]
      queries: [GetReservation, GetAvailability]
      events: [StockReserved, ReservationReleased]
    cross_domain_direct_sql: prohibited
```

This is illustrative metadata. Do not leave manifests as paper-only artifacts; wire them to code ownership, CI tests, and permission provisioning where possible.

## 20. Diagnosing commonly overlooked shortcuts

### 20.1. Shared reads through views

A service cannot `SELECT` Inventory tables directly, yet it can `SELECT` a view in its own schema created by an admin, which reads Inventory tables with owner privileges. Fundamentally, this remains **indirect access** and coupling to Inventory's schema.

If a view is an owner-approved **public data contract** with versioning, ownership, and change control, it can act as a governed interface. If it blindly mirrors internal tables, it violates independence.

### 20.2. Stored procedures and SECURITY DEFINER

A function/procedure executing with owner privileges can allow a runtime role to mutate tables on which that role lacks direct `UPDATE` grants. Audit callable routines, especially `SECURITY DEFINER`, `EXECUTE` privileges, and safe `search_path` settings.

Do not confuse "`SELECT inventory.stock` is denied" with "no path exists to mutate stock."

### 20.3. Shared database migration libraries

Two services both depend on one JAR containing all JPA entities/migrations; changing one table forces both to bump versions and deploy together. This is code/deployment coupling even when credentials are split.

Separate migrations by data owner; separate public contract artifacts from persistence models.

### 20.4. Direct DB access in batch jobs

A scheduled job inside the Order repository uses an admin account to query Inventory at month-end. Because it runs rarely, it is easily missed. It remains a cross-service read/write path requiring mapping and migration.

### 20.5. Joins via foreign data wrappers or federated queries

Foreign data wrappers, cross-database links, or federated engines make a service "look like" it selects local tables while actually reading another service's schema. Judge by **ownership and contracts**, not SQL syntax or tooling.

### 20.6. An owner's read replica is not automatically a public interface

A dedicated replica for analytics can protect OLTP load, yet if Order queries raw Inventory tables on that replica, Order still couples to internal schemas and raw semantics.

Read replicas partially solve load or availability, **not coupling**. You still need published interfaces, data contracts, or governed read models.

### 20.7. Syncing via shared caches

If Order writes directly to Redis keys that Inventory uses as a source of truth, swapping PostgreSQL for Redis does not fix boundaries. Cache keys are also data with owners, TTLs, consistency, and schemas/versions.

### 20.8. "Read-only is harmless"

Directly reading another service's tables does not corrupt data immediately like `UPDATE`, yet it creates schema coupling, security exposure, and potential workload/locking/latency impacts. If reads drive business decisions using stale data or missing semantics, consequences can be severe.

## 21. Practical scenario: Order and Inventory still sharing a database

### 21.1. Initial state

The application has one PostgreSQL cluster and two schemas, yet shares a single ```commerce_user``` credential with `SELECT`/`UPDATE` across both.

Order places an order in one transaction:

```sql
BEGIN;

INSERT INTO orders.order_header(order_id, status)
VALUES ('O-100', 'PENDING');

UPDATE inventory.stock
SET available = available - 1
WHERE sku = 'SKU-9';

UPDATE orders.order_header
SET status = 'CONFIRMED'
WHERE order_id = 'O-100';

COMMIT;
```

Problems:

- Order protects/fails to protect stock invariants on its own terms.
- No stock reservation with a consistent ID is created.
- No Inventory domain event/audit is recorded when policy requires it.
- Inventory cannot evolve its schema independently.
- Leaking one credential exposes both domains.

### 21.2. Proposed migration steps

1. Inventory exposes `ReserveStock(reservationId, orderId, sku, quantity)`.
2. Inventory validates invariants and writes stock + reservation + outbox in a local transaction.
3. Order shifts to creating `Pending` orders and issuing commands or calling the command API.
4. Inventory returns results or emits `StockReserved`/`Rejected` per contract.
5. Order transitions state idempotently on incoming messages/results.
6. Reconcile `Pending` orders and expired reservations.
7. Once stable, remove all SQL referencing ```inventory.*``` from Order.
8. Restrict ```orders_app``` privileges strictly to ```orders```; test that Order cannot `SELECT`/`UPDATE` Inventory.
9. Revoke legacy credentials, rotate secrets, and add CI rules preventing regression.

### 21.3. Expected outcomes

- Every business decision has one owner.
- Inventory schemas are no longer compile-time/SQL dependencies of Order.
- Restructuring the stock table no longer forces Order deployments.
- Timeout/redelivery scenarios follow explicit protocols instead of cross-domain SQL transactions.
- Detecting and blocking cross-domain SQL is automated.
- Audits show which service executed a command and why.

### 21.4. Trade-offs to state openly

The new design may add network round trips, `Pending` states, and outbox/retry/reconciliation complexity. This is **the cost of cleanly separating transaction boundaries**. If the business genuinely requires an uncompensable atomic commit, revisit domain boundaries; never claim services are independent solely because REST APIs exist.

## 22. Negative testing: forbidden access must fail deliberately

A test suite should ask not only "does `ReserveStock` return 200?" but also:

- Can Order connected as ```orders_app``` `SELECT` ```inventory.stock```? **No.**
- Can Order `INSERT`/`UPDATE`/`DELETE` ```inventory.stock```? **No.**
- Can Order `CREATE` views/functions inside Inventory's schema? **No.**
- Can Inventory access ```orders.order_header```? **No**, unless via a governed public contract.
- Does a leaked secret expose only its minimum required privileges? **Yes.**
- Is the migration role separated from the runtime role? **Yes.**
- Does a newly created Inventory table accidentally grant access to Order? **No.**
- Is any service bypassing privileges via FDWs/views/shared proxy credentials? **No.**
- Is cross-schema SQL in Order repositories caught by CI or rejected by the runtime DB? **Yes.**

### 22.1. Integration test pseudocode sample

```text
test("orders_app cannot access inventory schema"):
    connect as orders_app to test DB
    assert query("SELECT 1 FROM orders.order_header LIMIT 1")
        is allowed

    assert query("SELECT 1 FROM inventory.stock LIMIT 1")
        fails with permission denied

    assert execute("UPDATE inventory.stock SET available=0 ...")
        fails with permission denied

test("inventory_app owns inventory data access"):
    connect as inventory_app
    assert inventory local use cases can commit
    assert any direct orders table query is denied

test("no accidental grants after migration"):
    apply migration using orders_ddl
    login as inventory_app
    assert newly created orders table is inaccessible
```

Destructive tests must run strictly on **fixture databases** or safely rolled-back transactions; never try updating production tables to "verify" denial. SQL privilege metadata checks are helpful, but combine them with tests running under actual roles.

## 23. Definition of done for a data boundary

A service can be considered isolated at design and runtime when it meets these criteria:

1. **Owner:** authoritative data has a clear responsible service and team.
2. **Write path:** no other service directly runs `INSERT`/`UPDATE`/`DELETE` on owner data.
3. **Read path:** consumers do not `SELECT` internal tables; all read needs are met via contracts or governed published data.
4. **Credentials:** dedicated runtime principals, free of superuser/admin or cross-service shared roles.
5. **Privileges:** effective permissions restricted strictly to required schemas/tables/functions/sequences.
6. **Deployment:** migrations belong to the owner and cannot break another service's schema.
7. **Contracts:** APIs/events/exports are versioned, with documented semantics and consistency.
8. **CI:** enforces code architecture checks, static SQL checks, and negative permission tests.
9. **Observability:** denied accesses, role misuse, and dependency violations are logged and alerted.
10. **Migration/exceptions:** legacy paths and exceptions have owners, deadlines, and removal plans.

You do not need every item finished simultaneously before starting; prioritize **cross-domain writes threatening invariants**, then address shared reads and privilege hardening.

## 24. Short ADR template for banning cross-service SQL

```markdown
# ADR: Service-owned data access

## Context
Order and Inventory share PostgreSQL, with SQL queries accessing
each other's tables causing schema/transaction coupling.

## Decision
- Inventory is the sole owner of stock and reservations.
- Order does not SELECT/INSERT/UPDATE/DELETE Inventory tables.
- Order sends ReserveStock/ReleaseReservation via public contracts.
- Inventory publishes StockReserved/Rejected; Order consumes idempotently.
- Runtime uses orders_app and inventory_app with separated privileges.
- Separate migration roles; CI checks cross-schema SQL and grants.

## Consequences
- Increases network calls and requires Pending/retry/reconciliation handling.
- Enables more independent Inventory schema evolution.
- Requires contract/versioning and cross-service integration tests.
- Can no longer maintain a cross-domain SQL transaction the old way.

## Validation
- Negative permission tests.
- Contract/integration tests.
- Tracing cross-service call counts, duplicates, Pending age.
- Audits confirming zero out-of-owner SQL remains.

## Exceptions
- Only approved data migration/reporting jobs,
  with dedicated identities, auditing, and expiration dates.
```

## 25. Applied exercises

### Exercise 1 — Finding ownership violations

Given three services:

- Catalog owns `product`.
- Order owns `order_header` and `order_item`.
- Payment owns `payment_attempt`.

Order's code contains three operations:

1. ```SELECT * FROM catalog.product WHERE id = ?```.
2. ```INSERT INTO orders.order_header ...```.
3. ```POST /payments/authorize``` with a stable `paymentAttemptId`.

Identify which operation violates data boundaries, why, and propose replacement APIs/snapshots/read models. Consider the case where Order needs the **product name at order placement** separately from the current name.

**Hint:** operation (1) directly depends on Catalog's table; (2) is valid inside owner Order; (3) is valid if Payment exposes a public command handling retries/idempotency.

### Exercise 2 — Permission tests

A system uses PostgreSQL schemas `orders` and `inventory`. Both services use a single full-privilege role.

Propose:

- Runtime roles, migration roles, and schema grants.
- How to audit privileges inherited via `PUBLIC`/membership.
- Negative integration tests.
- A migration strategy that avoids sudden downtime for running services.

**Hint:** create separate roles first, switch code and secrets, test thoroughly, and then `REVOKE` legacy grants in an observed rollout.

### Exercise 3 — Report requiring a three-domain JOIN

An Order History screen needs product name, order status, and delivery status.

Compare:

- Query API composition.
- Product-name snapshot at order placement.
- Materialized read projection from events.

Specify data freshness, latency, operational cost, and failure modes for each option. **Do not default to cross-schema `JOIN`s inside runtime Order.**

### Exercise 4 — External reporting account

The data platform requests `SELECT` on all production tables for one shared account, which is then shared across teams.

Identify risks of data exposure, blast radius, coarse auditing, and schema coupling. Propose governed published datasets, purpose-scoped read-only accounts, masking, retention, and time-bound granting.

## 26. Pre-deployment checklist

- [ ] Every bounded context and authoritative dataset has a designated owner.
- [ ] Zero cross-service write paths via direct SQL.
- [ ] Zero runtime business service reads into another service's internal tables.
- [ ] Read/write needs are satisfied through contracted APIs, events, snapshots, or projections.
- [ ] Dedicated runtime DB identities per service and environment, avoiding superuser/DDL rights.
- [ ] Effective grants across schemas, tables, sequences, functions, views, and role memberships audited.
- [ ] Legacy `PUBLIC`/shared grants cleaned up under a plan.
- [ ] Migration roles separated from runtime; new tables do not auto-grant access to other services.
- [ ] Credentials, connection pools/proxies, and secret management preserve identity isolation.
- [ ] Network/IAM policies restrict connectivity without conflating network isolation with SQL object privileges.
- [ ] CI blocks dependencies on another service's persistence packages/entities.
- [ ] Static SQL/ORM/migration checks flag cross-schema references.
- [ ] Negative integration tests verify disallowed SQL fails.
- [ ] Contracts define versions, semantics, consistency, auth, and owners.
- [ ] Idempotency, local transactions, and outbox/sagas exist where cross-service writes are separated.
- [ ] Read projections govern freshness, replay, backfill, and deletion.
- [ ] Analytics/CDC/migrations/support use dedicated, approved, audited principals.
- [ ] Break-glass access is time-bound, logged, and post-incident reviewed.
- [ ] Metrics/audits track denied accesses and remaining legacy paths.
- [ ] Changes roll out incrementally with rollback/recovery designed.
- [ ] Cases requiring two responsibilities under one owner to guard hard invariants have been evaluated.

## 27. Conclusion

**Data ownership is an architectural boundary that must hold at runtime, not just on service diagrams.** If Order can directly query and modify Inventory tables, the system still shares implementation schemas, write authority, and transaction risks even when deployed as two microservices.

Good design rests on three connected pillars:

1. **One owner for authoritative data and invariants.**
2. **Valid communication paths** via command/query APIs, domain events, or governed published data products.
3. **Verifiable preventive constraints** through per-service credentials, least privilege, network/IAM, code architecture rules, CI tests, and auditing.

For legacy systems sharing a database, migrate in sensible order: establish ownership, split cross-domain writes, replace shared reads with public contracts/projections, apply separate runtime roles, revoke legacy grants, and keep negative tests active. Never start with a blind `REVOKE` causing downtime; nor delay enforcement indefinitely because "everyone agreed not to cross-query."

**A service genuinely owns its data when it is the sole authority to decide and modify that data in business flows, and all other services interact through contracts whose underlying implementation the owner can change without breaking consumers.**
