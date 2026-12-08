# Separating Analytical Queries from Online Transaction Flows in Microservices

## 1. The Problem: Reports Can Slow Down Transactions

In a microservices system, transactional services such as Order, Payment, Inventory, and Customer are typically optimized for online request handling: creating orders, reserving stock, processing payments, updating state, confirming to users, and responding fast. These operations must enforce business rules, manage transactions, prevent duplicate writes, and meet latency SLOs.

Analytical requirements, by contrast, look very different:

- Calculating total revenue by day, week, month, sales channel, and region.
- Analyzing conversion rates across multiple steps of the ordering funnel.
- Computing average inventory across warehouses, timestamps, and product groups.
- Computing cohorts, retention, customer lifetime value, or demand forecasts.
- Running queries spanning many tables, multiple services, and tens of millions of records.
- Exporting large datasets for dashboards, financial reports, or machine learning models.

Running those queries directly against transactional databases forces them to compete for CPU, I/O, memory, connection pools, locks, and buffer caches with critical user requests. A slow report does not merely slow down a dashboard—it can cause Checkout to time out or Payment to miss state updates.

**Core principle:**

> Analytical queries should have **separate read paths, data models, compute capacity, and resource bounds** from online transaction flows. Transactional services remain owners of business data; analytics consumes data published through governed contracts without becoming a direct write path into owners' tables.

"Separating" does not necessarily mean immediately building a massive data warehouse. It can start with a read model, a controlled read replica, or dedicated summary tables, depending on freshness requirements, volume, budget, and resource constraints.

### Learning Objectives

After this lesson, learners can:

1. Distinguish OLTP and OLAP characteristics and explain why mixing workloads indiscriminately fails.
2. Separate online transaction paths from analytics/query paths.
3. Choose among API composition, CQRS read projections, read replicas, event/CDC pipelines, warehouses, or lakehouses.
4. Preserve microservices data ownership even when analytics requires cross-domain JOINs.
5. Design idempotent ingestion handling duplicate, delayed, and out-of-order events, backfills, and reconciliation.
6. Define SLAs for data freshness, query latency, correctness, and report reproducibility.
7. Design resource isolation, concurrency limits, caching, workload governance, and observability.
8. Plan incremental migration of reporting queries currently hitting production OLTP databases.

## 2. Where Do OLTP and OLAP Differ?

**OLTP — Online Transaction Processing** targets short transactions reading/writing few records, requiring immediate invariant protection and transactional integrity.

**OLAP — Online Analytical Processing** targets scanning, filtering, grouping, aggregating, and combining large datasets to uncover trends or support decisions—typically read-heavy, wide, or spanning deep historical volumes.

| Dimension | OLTP | OLAP / Analytics |
| --- | --- | --- |
| Question | "Has order O-100 been paid?" | "What was revenue by region last quarter?" |
| Data breadth | One aggregate, a few rows by key | Many days/months, multiple sources and dimensions |
| Query pattern | Point lookups, inserts/updates, indexed filters | Scans, JOINs, GROUP BYs, window functions |
| Data model | Normalized around business rules and consistency | Denormalized, fact/dimension, columnar where suitable |
| Latency target | Low, stable; p95/p99 critical | Tiered by workload: interactive, batch, scheduled |
| Execution duration | Short | Can be long or resource-heavy |
| Concurrency | Many small concurrent requests | Fewer queries, heavy resources per query |
| Consistency | Invariants at commit, read-your-writes per contract | May be eventual or point-in-time snapshots |
| SLA | Transaction success, correctness, latency | Freshness, completeness, query latency, reproducibility |
| Failure impact | Lost orders or mischarged payments | Wrong/late reports, flawed decisions |
| Primary resources | Transaction logs, indexes, locks, connection pools | CPU scans, I/O, memory, shuffles, aggregations |

Modern databases can support both workloads within certain limits. Yet once analytical queries impact transactional objectives, **resource/workload isolation** becomes an architectural requirement, not merely SQL tuning.

### 2.1. Two Different Meanings of "Fast"

A `PlaceOrder` endpoint may have a sub-second deadline and high user concurrency. A revenue report may be permitted tens of seconds while requiring exact alignment to an accounting cutoff.

Therefore, never assign one blanket SLO like "all queries under 500 ms." Specify separately:

- OLTP request latency p95/p99 and error budget.
- Dashboard query latency p95 and concurrent query limits.
- Data freshness: delay from source event to report visibility.
- Data completeness: ratio of expected records successfully ingested.
- Reporting correctness: rules for refunds, cancellations, timezones, and currency.
- Analytics availability and degraded-mode plans when ingestion pipelines stall.

## 3. Why Can One Reporting Query Slow Down OLTP?

Consider a query on Order data:

```sql
-- Illustrates an analytical workload, not a query to run on hot OLTP.
SELECT
    DATE_TRUNC('day', created_at) AS order_day,
    country,
    COUNT(*) AS order_count,
    SUM(total_amount) AS gross_amount
FROM orders
WHERE created_at >= :start_time
  AND created_at < :end_time
GROUP BY DATE_TRUNC('day', created_at), country
ORDER BY order_day;
```

If the table holds many rows, the query scans or reads massive numbers of index/data pages, aggregates, and sorts. Even as read-only, it consumes:

- **I/O and buffer cache:** evicting hot pages used by OLTP from memory.
- **CPU and memory:** hashes, sorts, and aggregations compete with live requests.
- **Database connections:** long-running reports hold pool slots.
- **Storage bandwidth:** large scans interfere with transaction log flushes and writes.
- **Replica/network resources:** even on a replica sharing underlying storage/bandwidth, indirect contention still occurs.
- **Lock/transaction resources:** depending on the DB, long queries can pin snapshots, block vacuum/cleanup, or contend with DDL locks.
- **Query plan instability:** as data grows, plans shift and OLTP p99 turns unpredictable under shared resource saturation.

**Read-only does not mean zero cost.** A heavy `SELECT` can cripple transactional services without modifying a single row.

## 4. Three Data Paths to Separate

Communication flows can be partitioned into three paths:

1. **Command path (online writes):** users submit commands; owners enforce invariants and write transactional databases.
2. **Operational query path:** applications read data needed immediately for screens or operational decisions; typically strict freshness and low latency.
3. **Analytical query path:** dashboards and reports query aggregated, historical, or cross-domain data through read-optimized stores.

```mermaid
flowchart LR
    User["Web / Mobile"] --> Gateway["API Gateway"]
    Gateway --> Order["Order Service"]
    Order --> ODB[("Order OLTP DB")]
    Gateway --> Inventory["Inventory Service"]
    Inventory --> IDB[("Inventory OLTP DB")]
    ODB -. "Outbox / CDC / published events" .-> Pipeline["Data ingestion"]
    IDB -. "Outbox / CDC / published events" .-> Pipeline
    Pipeline --> Analytics[("Analytical store / Read model")]
    Dashboard["BI / Dashboard / Reporting API"] --> Analytics
```

**Key takeaway:** dashboards neither fan out across every live service to scan tables nor open direct connections to other services' private tables. Data ingestion is an intentional publication channel; the analytical store never writes back into authoritative tables.

### 4.1. Online Queries Are Not Always Analytical Queries

An "Order History" page displaying 20 recent orders is an operational query focused on UX, fast pagination, and relatively fresh data. Use Order's query API or a user-facing read projection.

A report showing "System-wide revenue across 100 dimensions over 24 months" is an analytical query. Do not force both onto the same endpoint simply because both run `SELECT`.

### 4.2. A Data Warehouse Is Not a Second Transactional Database

A warehouse can store derived copies of Order, Inventory, and Payment data, yet **must never become the decision authority for stock reservations or payment authorizations**.

A warehouse lagging by a few minutes still serves daily revenue reports well, yet must not approve stock reservations where commit-time inventory invariants apply.

## 5. How to Recognize When Workloads Must Be Separated

Common warning signs:

- Hourly dashboards spike OLTP CPU and degrade checkout p99.
- Queries perform multi-table JOINs, full-history `GROUP BY`/`ORDER BY`, or export millions of rows.
- Reporting queries require data from multiple bounded contexts.
- Transactional schemas accumulate analytics-only indexes, increasing write amplification.
- BI teams request direct `SELECT` access across multiple services' production DBs.
- Hundreds of users run nearly identical reporting queries repeatedly.
- Query runtimes and ETL lag lack dedicated SLOs; OLTP engineers get paged for reports.
- Application autoscaling does not help because DB scans/connection pools bottleneck.
- Backfills or reconciliation jobs trigger production query timeouts.
- Internal Order schema changes break reporting jobs even though service contracts stayed intact.

Evaluate using traces, execution plans, DB metrics, and business criticality. A lightweight, well-indexed, low-traffic query does not immediately warrant a whole data platform; however, **heavy analytics must never hold unbounded claims on transactional resources**.

## 6. Main Architectural Options

### 6.1. API Composition for Small UI Queries

A BFF/query service calls APIs on Order, Customer, and Catalog and merges responses for a screen.

```mermaid
flowchart LR
    UI["Order History UI"] --> BFF["Query BFF"]
    BFF --> O["Order Query API"]
    BFF --> C["Catalog Query API"]
    BFF --> S["Shipping Query API"]
```

**Suitable when:**

- Result sets are small, paginated, and sources need high freshness.
- Owners provide valid batch query APIs.
- Fan-out and latency budgets are controlled.
- Full historical scans are unnecessary.

**Limitations:** availability depends on all participating services; N+1 calls arise easily if every row calls multiple APIs. Never use API composition to pull millions of orders and aggregate inside a user HTTP request.

### 6.2. CQRS Read Models / Materialized Projections

Separates the **write** (command) model from the **read** (query) model. Owners persist via local transactions; projections update from published events or change streams.

```mermaid
flowchart LR
    Client["Client command"] --> Owner["Order Service"]
    Owner --> OLTP[("Order DB")]
    OLTP -. "Outbox / CDC" .-> Consumer["Projection builder"]
    Consumer --> ReadDB[("Order summary read DB")]
    ReadAPI["Order Summary Query API"] --> ReadDB
```

Read models denormalize data to serve UIs or near-real-time dashboards quickly via dedicated tables, search indexes, or query-optimized stores.

**Fits:** operational reports, keyed aggregations, and UIs needing fields across owners while tolerating declared lag.

**Trade-offs:** eventual consistency, duplicate/out-of-order handling, versioning, replay, backfills, rebuilds, and deletion handling.

### 6.3. Read Replicas

Route read-heavy workloads to a replica of the OLTP database:

```mermaid
flowchart LR
    Write["Online writes"] --> Primary[("Primary OLTP DB")]
    Primary -. "Replication" .-> Replica[("Read replica")]
    Reporting["Limited reporting queries"] --> Replica
```

Read replicas reduce direct contention on the primary and support queries matching OLTP schemas.

**Yet a read replica is not a warehouse:**

- Schemas remain transactional/normalized; large scans remain expensive.
- Replicas have replication lag and no automatic read-after-write guarantee.
- Some engines suffer replay conflicts, blocked cleanup, or shared storage/network saturation from long queries.
- Shared infrastructure means the primary is not completely immune to side effects.
- Consumers remain coupled to the owner's physical schema if writing raw SQL against the replica.
- Does not solve cross-database/cross-service JOINs automatically.

Read replicas work well as a **bounded transitional step** or for operational reads, not as the default for large-scale analytics.

### 6.4. Data Warehouses

A data warehouse ingests multi-source data, standardizes semantics, and builds fact/dimension or summary tables optimized for queries. Columnar/distributed engines excel at wide row scans and `GROUP BY`s.

```mermaid
flowchart TB
    Order[("Order OLTP")] --> Ingest["Batch / CDC / Outbox ingestion"]
    Payment[("Payment OLTP")] --> Ingest
    Inventory[("Inventory OLTP")] --> Ingest
    Ingest --> Raw["Landing / Raw zone"]
    Raw --> Transform["Validate / Transform"]
    Transform --> Curated[("Curated warehouse tables")]
    Curated --> BI["BI / Dashboards"]
    Curated --> Analyst["Analytical SQL / ML features"]
```

**Fits:** multi-dimensional reporting, deep history, cross-context JOINs, batch processing, and high-concurrency BI.

**Trade-offs:** pipeline/compute/storage costs, data governance, schema evolution, freshness lag, and reconciliation needs.

### 6.5. Lakehouses or Data Lakes

Suitable for storing massive raw/historical datasets across varied formats serving both SQL analytics and machine learning. Architectures combine object storage, table formats, catalogs, transformations, and query engines.

Do not pick a lakehouse for the buzzword: the goal remains **isolating analytical load from OLTP** while governing contracts, freshness, accuracy, and access control. At modest scale, a managed warehouse or a few read models may suffice.

### 6.6. Summary Tables / Precomputation / Caching

If a dashboard only needs "today's hourly revenue" or "pending orders per store," maintain incrementally updated summary tables. Queries read a handful of rows rather than scanning millions.

Effective when workloads are narrow and dimensions bounded; requires defining update semantics, corrections, late events, and rebuilds. Caching query results lowers repeated query cost without replacing underlying data.

## 7. Comparing Options by Requirements

| Option | Data Freshness | Load on OLTP | Cross-Service Aggregation | Operational Complexity |
| --- | --- | --- | --- | --- |
| Direct OLTP query | Usually very fresh | Potentially severe | Breeds bad cross-DB coupling | Low initially, climbs with load |
| API composition | Per APIs and call times | Increases API/read calls | Good for small sets | Moderate |
| Read replica | Bounded by replication lag | Reduces primary load, non-zero impact | Limited, schema-coupled | Low to moderate |
| CQRS / read projection | Bounded by event/CDC lag | Usually low after setup | Strong for targeted queries | Moderate |
| Warehouse | Batch or near-real-time per pipeline | Cleanly isolates compute/query | Very strong | Moderate to high |
| Lakehouse / data lake | Per ingestion/processing | Isolated from OLTP when designed right | Very strong, incl. history/ML | Can be high |
| Aggregate cache | Per refresh/incremental updates | Low on cache hit | Cache-model dependent | Depends on freshness management |

Terms like "fresh" or "low" are relative. A stalled streaming pipeline can lag behind a well-run batch job; a read replica on undersized shared hardware may fail to isolate resources.

## 8. Data Ownership Must Still Be Preserved

In microservices, Order owns order state; Payment owns payment attempts; Inventory owns stock balances. Analytics combines their data yet **never becomes an authoritative writer for those domains**.

A warehouse table named `fact_order_payment` combines fields from two sources. That table is a **derived analytical data product**, not a replacement for Order DB and Payment DB.

### 8.1. Data Contracts Between Owners and Pipelines

Each owner should publish via one of these governed forms:

- Domain events with explicit schemas, versions, and semantics.
- Curated contracted exports/snapshots.
- Managed CDC feeds via platform connectors with schema mappings and permissions.
- Query/aggregation APIs designed specifically for reading.
- Masked/minimized datasets tailored for analytics.

Consumers should never `SELECT`/`UPDATE` an owner's internal tables using superuser credentials merely for cross-domain reporting.

### 8.2. CDC Does Not Automatically Eliminate Schema Coupling

Transaction-log CDC cuts read pressure, supports near-real-time sync, and captures `INSERT`/`UPDATE`/`DELETE`s. Yet if downstreams depend verbatim on internal tables and columns, owner migrations break pipelines.

A publication contract needs:

1. Documented owner and data consumers.
2. Governed field names, types, semantics, and versions.
3. Defined primary keys, event identity, update/delete rules, and ordering.
4. Compatibility, rollout, and replay policies.
5. Sensitive-data limits and retention bounds.
6. Monitoring and reconciliation across schema changes.

CDC is a **transport mechanism for data mutations**; data contracts and modeling turn those mutations into reliable analytical data.

### 8.3. Reporting Services Must Not Issue Write Commands

BI must never hold DB write credentials to transactional tables or invoke hidden mutating query endpoints. Analytics is read-only; operational actions triggered from a dashboard (e.g., "approve refund") must route through the owner's **public command API** with dedicated authentication, authorization, and auditing.

## 9. E-Commerce Architecture Example: Checkout Unblocked by Reports

Suppose the system contains:

- Order Service creating/canceling/confirming orders.
- Payment Service handling payments/refunds.
- Inventory Service handling reservations and stock adjustments.
- Customer Service owning customer profiles.
- Reporting API serving operational dashboards.
- Analytics Warehouse computing GMV, net revenue, conversion, and cohorts.

```mermaid
flowchart TB
    UI["Customer checkout"] --> Gateway["API Gateway"]
    Gateway --> Order["Order Service"]
    Order --> ODB[("Order OLTP DB")]
    Order -->|"ReserveStock"| Inventory["Inventory Service"]
    Inventory --> IDB[("Inventory OLTP DB")]
    Order -->|"AuthorizePayment"| Payment["Payment Service"]
    Payment --> PDB[("Payment OLTP DB")]
    ODB -. "Outbox/CDC" .-> Bus["Ingestion / Stream"]
    IDB -. "Outbox/CDC" .-> Bus
    PDB -. "Outbox/CDC" .-> Bus
    Bus --> Projection[("Operational reporting read model")]
    Bus --> Warehouse[("Analytical warehouse")]
    OpsUI["Ops dashboard"] --> Reporting["Reporting API"]
    Reporting --> Projection
    BI["Business Intelligence"] --> Warehouse
```

Checkout optimizes request latency, invariants, and transaction integrity. Analytics receives data post-commit from pipelines with independent freshness SLAs.

If the warehouse stops processing for 15 minutes, **checkout must keep serving** as long as transactional dependencies are healthy. Upon recovery, ingestion catches up/replays while reports mark data as lagging.

### 9.1. Ambiguous Terms Must Be Defined Precisely

"Today's revenue" can mean several things:

- Gross Merchandise Value (GMV) of created orders before cancellations/refunds.
- Total successfully captured payments.
- Recognized revenue under accounting rules.
- Net revenue after refunds/chargebacks under specific cutoff rules.
- Business locale timezone vs. UTC, order creation date vs. capture date.

Separating the analytics store from OLTP does not automatically resolve **semantic correctness**. Metric owners and matching event/table definitions are essential.

## 10. Designing Ingestion: Batch, Events, and CDC

### 10.1. Batch Exports

Owners periodically export snapshots/deltas to staging or object storage for pipeline loading into the warehouse.

**Pros:** simple operations, predictable cost, easy reconciliation at cutoffs, good for daily dashboards.

**Trade-offs:** scheduled freshness, requires watermarks/checkpoints to prevent gaps, can add load if scanning primaries heavily.

Ways to reduce impact:

- Incremental extraction using controlled change sequences/`updated_at`, never non-unique timestamps alone.
- Keyset pagination, capped batch sizes/concurrency, and off-peak scheduling where helpful.
- Read from owner-supported replicas/exports rather than scanning hot primaries.
- Record consistent snapshot boundaries, metadata, and completeness markers.
- Separate historical backfills from incremental workloads.

### 10.2. Event-Driven Ingestion

Owners emit domain events like `OrderPlaced`, `OrderConfirmed`, `OrderCancelled`, `PaymentCaptured`, `RefundIssued`. Consumers update projections or warehouse staging.

**Pros:** lower latency than scheduled batches when healthy; events carry explicit business meaning.

**Trade-offs:** consumers need idempotency, out-of-order handling, schema versioning, replay, and completeness tracking. Event streams not designed to convey full state may omit attributes needed for historical analytics.

### 10.3. CDC Ingestion

Connectors read database change streams and push row changes to streams/landing zones. CDC captures mutations unmodeled by domain events, yet requires governing operation semantics, deletes, snapshots, and schema migrations.

**Pros:** eliminates polling/full-table scans; suited for building near-real-time replicas/pipelines.

**Trade-offs:** schema coupling, log retention limits, connector failovers, snapshot consistency, duplicate events, replication privileges, upstream backpressure, and sensitive columns in change logs.

### 10.4. Hybrid: Backfill + Incremental

A common pattern:

1. Establish an initial boundary (snapshot boundary).
2. Load the historical snapshot into staging.
3. Consume CDC/events from the recorded checkpoint onward without dropping changes between snapshot and stream.
4. Apply records by key/version idempotently.
5. Reconcile totals/row counts at the milestone.
6. Cut dashboards over to the new read store once validated.
7. Continuously monitor completeness/freshness and maintain replay capability.

Define the exact handoff mechanism between snapshot and stream for your stack; **never** simply run a full export and start CDC from "latest" arbitrarily, as mutations occurring during export will be lost.

## 11. Transactional Outbox for Reliable Publication

If Order commits state and crashes before publishing an event, reporting misses the mutation. Publishing before DB commit then rolling back leaves phantom events in reporting.

**Transactional outbox** persists business state and the message-publishing intent inside the same local transaction:

```mermaid
sequenceDiagram
    participant App as Order Service
    participant DB as Order OLTP DB
    participant Relay as Outbox Relay
    participant Stream as Stream / Broker
    participant Store as Analytical Read Store
    App->>DB: BEGIN
    App->>DB: Save Order CONFIRMED
    App->>DB: Insert outbox(OrderConfirmed)
    App->>DB: COMMIT
    Relay->>DB: Read pending outbox
    Relay->>Stream: Publish event
    Stream-->>Relay: Ack
    Relay->>DB: Save publish progress
    Stream->>Store: Deliver event for ingestion
```

This closes the commit-vs-publish gap in the owner. Still, the relay may republish if it crashes after broker ack before marking sent. Therefore, **at-least-once ingestion** and idempotent projections remain essential.

### 11.1. Analytics Pipeline Invariants

A dashboard must never double revenue because `PaymentCaptured` was processed twice. For every event enforce:

- Stable `eventId` and, where appropriate, `aggregateId + version`.
- Processed-event markers per consumer or idempotent upserts by business key.
- State-machine logic for cancellations, refunds, and corrections.
- Monotonic/version guards preventing older events from overwriting newer state.
- Lineage metadata: source, schema version, ingest time, checkpoint.

Never assume "the broker guarantees message delivery" equals "reports are always accurate."

## 12. Data Layering: Raw, Curated, Serving

Layering pipelines into three zones aids recovery:

### 12.1. Raw / Landing Zone

Retains published source payloads (compliant with PII policies) plus replay metadata: event ID, source, schema version, event time, ingest time, partition/offset, or checkpoint.

The raw zone need not live forever; govern retention, deletion, encryption, and processing purpose.

### 12.2. Curated / Standardized Zone

Maps multi-owner inputs into shared analytical schemas, cleans types, normalizes currencies/timezones, resolves versions, deduplicates, and standardizes business semantics.

For instance, Payment emits `AUTHORIZE_OK` while reporting measures `captured_amount`; authorization does not mean funds were captured. The curated zone expresses transaction types and states faithfully.

### 12.3. Serving / Marts

Models data for specific query classes:

- Order, payment, and refund fact tables.
- Product, channel, customer segment, and region dimensions.
- Daily sales summaries per tenant/timezone.
- Operational order dashboard projections.
- Restricted-access fraud/finance marts.

Avoid forcing production dashboards to run complex joins directly on raw changelogs when stable metrics can be precomputed.

## 13. Dimensional Modeling and Business Keys

Data warehouses typically model:

- **Facts:** measurable events/units, e.g., payment captured amounts, order lines, shipment deliveries.
- **Dimensions:** attributes for grouping/filtering, e.g., product category, region, channel, date.
- **Grain:** precisely what one fact row represents.

### 13.1. Define Grain Before Summing

Suppose `fact_payment_capture` has grain = **one successful capture transaction** identified by `capture_id`, while `fact_order_line` has grain = **one finalized order line**.

Joining one capture to multiple order lines and summing capture amount per line multiplies totals falsely.

Bad example:

```sql
-- Illustrates double counting caused by a one-to-many JOIN.
SELECT SUM(p.capture_amount)
FROM fact_payment_capture p
JOIN fact_order_line l ON l.order_id = p.order_id;
```

A 100-unit capture on a three-line order sums to 300 under a naive JOIN. Align grain and allocation rules:

- Aggregate payments per order before joining.
- Keep separate fact tables per metric.
- Use bridge/allocation tables under business-approved rules.
- Use distinct business keys where appropriate—but never abuse `SUM(DISTINCT amount)`, as two distinct transactions can share identical amounts.

### 13.2. Slowly Changing Dimensions (SCD)

A product moves from category A to B. "Historical revenue by category at purchase time" differs from "historical revenue by current category."

Store snapshot attributes on facts or maintain effective-dated dimensions (SCD Type 2) when point-in-time analytics are required.

Pick explicit semantics:

- Category at transaction time.
- Current category.
- Product hierarchy at report cutoff date.

**Never blindly JOIN against the current catalog table** and claim it produces an accurate historical report.

## 14. Event Time, Ingestion Time, and Daily Reporting

Distributed architectures involve multiple timestamps:

- **`occurredAt` / event time:** when the business event actually occurred per owner.
- **`committedAt`:** when the source committed the change.
- **`publishedAt`:** when the producer/relay emitted to the broker.
- **`ingestedAt` / processing time:** when the pipeline processed it.
- **`reportedAt` / cutoff:** data cutoff or report generation time.

Suppose `PaymentCaptured` occurs at 23:58 on June 30, yet arrives in the pipeline at 00:03 on July 1. Grouping by `ingestedAt` shifts June's transaction into July even though business rules group by capture time.

Define:

1. Timezone governing business dates.
2. Authoritative timestamp source.
3. Maximum lateness window for late-arriving events.
4. Watermarks and windows allowed to mutate published figures.
5. Policy for adjusting closed accounting periods.
6. Recording report table versions and cutoff timestamps.

Never erase the distinction between "not yet arrived" and "none." Dashboards should show **`asOf` timestamps** or freshness indicators, especially for financial or operational decisions.

## 15. Ensuring Completeness, Deduplication, and Ordering

### 15.1. At-Least-Once and Idempotent Upserts

Ingestion may deliver the same event multiple times. Use `eventId` or business keys/versions to prevent double-counting. For keyed state tables:

```sql
-- Illustrative SQL showing how PostgreSQL can support a read model.
INSERT INTO order_projection (
    order_id, status, version, updated_at
)
VALUES (
    :order_id, :status, :version, :updated_at
)
ON CONFLICT (order_id)
DO UPDATE SET
    status = EXCLUDED.status,
    version = EXCLUDED.version,
    updated_at = EXCLUDED.updated_at
WHERE order_projection.version < EXCLUDED.version;
```

This prevents **older events from overwriting newer state** when aggregate versions increase monotonically. However, it does not cover every fact-event accounting model or replace unique `eventId` tracking when events represent additive deltas. Choose upsert/append/dedup strategies by data grain.

### 15.2. Late and Out-of-Order Events

If `OrderConfirmed(version=5)` arrives before `OrderCreated(version=1)`, consumers must buffer, create placeholders, or apply events with version/order guards—never let `version=1` revert `version=5`.

For payment/refund facts, event arrival order may differ from business timing; separate event time, commit sequence, and accounting cutoff rules.

### 15.3. Deletes, Soft Deletes, and Right to Erasure

CDC must handle `DELETE`s and tombstones accurately. When data owners erase or mask personal data under policy or valid requests, analytical datasets must know where to purge or anonymize records.

A historical fact table may retain anonymized numeric totals while purging personal identifiers. Retention and purpose differ between OLTP and analytics; enforce data governance instead of copying everything forever.

### 15.4. Reconciliation

Do not just check whether pipelines are `RUNNING`. Reconcile quantitatively:

- Committed orders per day/tenant at sources.
- Total payment captures/refunds at business cutoffs.
- Unique business keys and deduplicated event counts.
- Ingested record counts by checkpoint.
- Transactions missing facts or dimensions requiring investigation.
- Discrepancies across systems by valid terminal states.

**Reconciliation must use identical definitions and cutoffs.** Comparing "Order created" against "Payment captured" without accounting for pending or canceled orders triggers false alarms.

## 16. Resource Isolation: More Than Changing a Database URL

### 16.1. Compute Isolation

Running the warehouse on separate compute keeps OLAP scans from stealing OLTP CPU. On engines supporting workload groups/virtual warehouses, isolate BI users from heavy batch ETL so huge jobs do not stall interactive dashboards.

### 16.2. Storage Isolation

Replicating data to analytical storage keeps large scans out of OLTP primary indexes and buffer caches. However, ingestion/replication still reads source logs/changes; monitor WAL retention, replication slots, network, and connector lag.

### 16.3. Connection Isolation

Never share connection pools between long reporting queries and short transactions. If using a read replica initially, dedicate separate DB principals and pools for reporting with strict statement timeouts, concurrency caps, and memory limits—and block ad-hoc reporting queries from reaching the primary.

### 16.4. Capacity and Quotas

Enforce limits per client/tenant/reporting workload:

- Max concurrent queries.
- Query timeouts and memory/spill quotas.
- Data scanned / compute budgets.
- Export/download rate limits.
- Pagination and max row limits in APIs.
- Scheduled job priorities and admission control.
- Precomputation/caching for popular dashboards.

The goal is not blocking analysts, but preventing a single dashboard or report from **exhausting resources for transactions or the entire analytics platform**.

### 16.5. Independent Fault Isolation

When the analytical pipeline fails, online checkout and payment must keep working. Avoid reverse dependencies where `Order.confirm` calls the warehouse for a number and blocks. Keep authoritative checks in domain owners or local transactions.

## 17. Read Replicas: Using Them Within Their Limits

Read replicas are often a low-friction initial step to offload reports from the primary. Still, evaluate **whether they deliver the isolation required**.

### 17.1. Conditional Benefits

- Reduces direct query contention on the primary.
- Preserves existing SQL/schemas during migration.
- Easy to enforce read-only principals and stricter query timeouts.
- Serves some operational read queries when replication lag is acceptable.

### 17.2. Things to Check

- Replica lag under peak transaction volume.
- If the replica drops, do dashboards fail over to the primary? **Never auto-failover heavy workloads** to the primary.
- Do long queries block WAL replay, vacuuming, or storage cleanup in your DB engine?
- Do data access policies permit BI querying the replica directly?
- Is data single-owner, or are consumers JOINing across domains?
- Are query durations, scan sizes, connections, and sensitive fields restricted?
- Can heavy write throughput cause replica lag to grow unbounded?
- If primary and replica share storage/network quotas, how much physical isolation truly exists?

### 17.3. Critical Operational Rule

> **If the read replica becomes unavailable, never redirect heavy dashboards back to the primary just to keep reports green.**

Primary fallbacks require explicit evaluation under strict low-load limits and transactional SLOs—never as a default. For non-critical reports, serving cached data with freshness warnings or failing cleanly is far safer.

## 18. Designing a Reporting API

Even with a dedicated analytical read store, expose a clean API protecting both system and users:

```http
GET /reports/orders/daily?from=2026-01-01&to=2026-01-31&region=VN
```

Illustrative response:

```json
{
  "metric": "confirmed_orders",
  "region": "VN",
  "from": "2026-01-01",
  "to": "2026-01-31",
  "timezone": "Asia/Ho_Chi_Minh",
  "asOf": "2026-02-01T02:00:00Z",
  "freshnessSeconds": 180,
  "rows": [
    {"date": "2026-01-01", "count": 412},
    {"date": "2026-01-02", "count": 438}
  ]
}
```

These are **illustrative values**, not real figures. `asOf` and `freshnessSeconds` clarify how up to date the report is.

### 18.1. What the API Contract Should Define

- Metric names and exact formulas.
- Allowed date ranges, filters, and group-by dimensions.
- Timezone and cutoff rules.
- Read model / source dataset version.
- Maximum query cost and pagination / async export policy.
- Cache TTL and freshness targets.
- Tenant/role permission scopes.
- Status representation when data is incomplete.
- Synchronous response vs. asynchronous report job boundaries.

### 18.2. Heavy Reports Should Run Asynchronously

If a query can take minutes, never hold an HTTP connection and app thread open waiting.

API pattern:

```http
POST /report-jobs
Content-Type: application/json

{"reportType":"monthly_revenue","month":"2026-01","region":"VN"}
```

```http
202 Accepted
Location: /report-jobs/JOB-42
```

Clients poll or receive notifications when complete; output files reside behind access controls and TTLs. Jobs need idempotency, cancellation, retries, quotas, auditing, and explicit states (`QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `EXPIRED`).

Never run heavy report jobs on OLTP worker pools merely because those threads exist.

## 19. SQL Example: Building a Dedicated Summary Table

Suppose the warehouse/serving store has `fact_order` with one row per authoritative `orderId` in the analytics model and normalized status values.

```sql
-- Illustrative daily/region serving summary table.
CREATE TABLE daily_order_summary (
    business_date DATE NOT NULL,
    region_code VARCHAR(20) NOT NULL,
    confirmed_orders BIGINT NOT NULL,
    gross_amount NUMERIC(20, 2) NOT NULL,
    refreshed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (business_date, region_code)
);
```

A batch refresh can aggregate from the fact table:

```sql
-- PostgreSQL-oriented pseudocode SQL.
INSERT INTO daily_order_summary (
    business_date,
    region_code,
    confirmed_orders,
    gross_amount,
    refreshed_at
)
SELECT
    DATE(confirmed_at AT TIME ZONE 'Asia/Ho_Chi_Minh'),
    region_code,
    COUNT(*),
    COALESCE(SUM(total_amount), 0),
    CURRENT_TIMESTAMP
FROM fact_order
WHERE status = 'CONFIRMED'
  AND confirmed_at >= :start_utc
  AND confirmed_at < :end_utc
GROUP BY
    DATE(confirmed_at AT TIME ZONE 'Asia/Ho_Chi_Minh'),
    region_code
ON CONFLICT (business_date, region_code)
DO UPDATE SET
    confirmed_orders = EXCLUDED.confirmed_orders,
    gross_amount = EXCLUDED.gross_amount,
    refreshed_at = EXCLUDED.refreshed_at;
```

In production, verify DB/session timezones, cutoffs, input snapshots, and refresh boundaries. Never mix UTC `WHERE` bounds with local-date grouping without checking edge boundaries. Refresh all dates exposed to late events/corrections; if a date drops to zero matching rows, explicitly delete or zero out stale rows rather than upserting only active groups.

### 19.1. Aggregate Update Patterns

**Recompute window:** recompute entire mutable days/windows and replace results. Simple for corrections and backfills on moderate windows.

**Incremental delta:** each event increments/decrements totals. More efficient, yet demands strict idempotency—especially when refunds, cancellations, or transitions redeliver.

**Hybrid:** incremental updates for near-real-time views paired with periodic batch reconciliation to fix drift and finalize numbers.

Choose based on data volume, late arrivals, accuracy requirements, and compute cost. Never increment aggregate revenue on every `OrderConfirmed` under at-least-once delivery without deduplication.

## 20. Java Example: Using Only the Dedicated Read Store in Reporting Service

When Reporting API receives dashboard queries, its repository points strictly to the analytical read store:

```java
public record DailyOrderMetric(
    LocalDate businessDate,
    String regionCode,
    long confirmedOrders,
    BigDecimal grossAmount
) {}

public interface DailyOrderReportPort {
    List<DailyOrderMetric> getDailyOrders(
        LocalDate fromInclusive,
        LocalDate toExclusive,
        String regionCode
    );
}

@Service
public class DailyOrderReportService {
    private final DailyOrderReportPort reports;

    public DailyOrderReportService(DailyOrderReportPort reports) {
        this.reports = reports;
    }

    public List<DailyOrderMetric> execute(
            LocalDate from,
            LocalDate to,
            String region) {
        if (from == null || to == null ||
                !from.isBefore(to)) {
            throw new IllegalArgumentException("Invalid date range");
        }
        if (ChronoUnit.DAYS.between(from, to) > 90) {
            throw new IllegalArgumentException(
                "Use asynchronous export for large ranges");
        }
        return reports.getDailyOrders(from, to, region);
    }
}
```

This illustrates separation of concerns, omitting imports, auth, controllers, DB adapters, and production safeguards. Real systems add input validation, tenant authorization, timeouts, pagination/quotas, query-plan/index reviews, and freshness metadata.

### 20.1. What Not to Do

Inside `OrderService`, never add `getMonthlyRevenueByJoiningAllTables()` scanning the same `DataSource` serving `PlaceOrder`. Nor should `ReportingService` use Order production DB credentials to read internal tables directly when ownership policy forbids it.

The reporting adapter should connect strictly to **the read-optimized store or lawfully published datasets** using a least-privilege read-only principal.

## 21. Event Ingestion Scenario: Java/Spring Pseudocode

A consumer receives `OrderConfirmed` and updates the read projection:

```java
public record OrderConfirmedEvent(
    String eventId,
    String orderId,
    long orderVersion,
    BigDecimal total,
    Instant confirmedAt,
    String regionCode
) {}

public interface ProcessedEventPort {
    // Unique key: consumerName + eventId, within the same local transaction.
    boolean markIfFirst(String consumerName, String eventId);
}

public interface OrderProjectionPort {
    // Upsert with version guard, preserving latest aggregate state.
    void upsertConfirmed(OrderConfirmedEvent event);
}

@Service
public class OrderProjectionHandler {
    private static final String CONSUMER = "order-reporting";
    private final ProcessedEventPort processed;
    private final OrderProjectionPort projections;

    public OrderProjectionHandler(
            ProcessedEventPort processed,
            OrderProjectionPort projections) {
        this.processed = processed;
        this.projections = projections;
    }

    @Transactional
    public void handle(OrderConfirmedEvent event) {
        if (!processed.markIfFirst(CONSUMER, event.eventId())) {
            return;  // Duplicate delivery; effect already committed.
        }
        projections.upsertConfirmed(event);
    }
}
```

Ensure both ports share the local transaction, `processed_event` enforces a unique constraint, and the projection enforces version guards. Framework listeners must ack messages only after the transaction commits. With batch/parallel processing, never commit offsets past failed records.

**Note:** an Order-state projection differs from aggregated revenue facts. If `PaymentCaptured` and `RefundIssued` govern monetary metrics, never compute net revenue from `OrderConfirmed` alone. The business semantic model dictates the source of truth.

### 21.1. Common Bugs in Projection Consumers

- Checking processed status with `SELECT` lacking a unique constraint.
- Marking messages processed in a separate transaction and crashing before upserting.
- Letting older event versions overwrite newer state.
- Adding monetary sums on redelivered events.
- Ignoring deletes/tombstones or refund flows.
- Lacking a backfill/replay path.
- Ignoring schema versions and crashing on owner deploys.
- Acking before durable commits, losing read-store updates.

## 22. Near-Real-Time Data: "Real-Time" Must Be Defined Precisely

A "near-real-time" dashboard may allow 5 seconds, 30 seconds, or 5 minutes of lag depending on the use case. Define freshness SLOs:

- **Data freshness latency:** time from source commit until the record is queryable in the read store.
- **End-to-end ingestion lag:** per-hop delay across outbox, broker, transformation, and warehouse load.
- **Completeness at cutoff:** whether all records belonging to a committed milestone arrived.
- **Alert thresholds:** when freshness breaches bounds, display warnings or provisional indicators.
- **Recovery objective:** how fast the pipeline catches up after an outage.

Never equate a 100 ms API response with fresh data. A fast query reading yesterday's refreshed table still serves **stale data**.

### 22.1. Watermarks

A watermark states the timestamp/sequence through which the pipeline believes most prior data has been processed under defined rules. As late events arrive, permitted windows update accordingly.

Reporting architectures should distinguish:

- **Provisional results:** numbers still subject to late-event adjustments.
- **Finalized results:** locked per accounting rules; later corrections follow audited adjustment workflows.
- **Missing/stale:** pipeline lagging; never silently present as official numbers.

### 22.2. When Direct Synchronous Calls Are Needed

Operations checking credit limits, inventory, or access permissions at commit time must not rely on a lagging analytical store. Call the authoritative owner or let the owner execute the command.

Analytics supplies insights, recommendations, and alerts—it **never replaces transaction-level invariants** where errors carry serious consequences.

## 23. Caching and Precomputation for Dashboards

Many users often view the same dashboard metrics. Re-running massive warehouse queries on every page load wastes compute unnecessarily.

Optimization options:

- Query result caches keyed by tenant/metric/filter/cutoff.
- Materialized views with scheduled refreshes.
- Incrementally maintained aggregates aligned to valid fact grain.
- Asynchronous report generation for heavy requests.
- Pagination and bounded dimensions.
- Push updates for near-real-time dashboards where useful.

### 23.1. Cache Keys Must Carry Semantics

A solid cache key includes `metricVersion`, `tenantId`, date range, timezone, filters, and source snapshot/`asOf`. Omitting timezone mixes daily buckets; omitting tenant authorization risks cross-customer data leaks.

### 23.2. Cache Invalidation

When source data updates, caches can:

- Expire via TTL.
- Invalidate when projection versions advance.
- Refresh on a schedule.
- Serve annotated stale snapshots during outages.
- Recompute upon corrections/backfills.

Never use caching as an excuse to avoid defining freshness. Caching lowers query cost, yet can increase staleness.

## 24. Security and Governance of Analytical Data

Separating an analytical store creates **additional data copies**, expanding rather than shrinking the security perimeter.

### 24.1. Least Privilege

- OLTP runtimes access only their own owner data.
- Ingestion connectors receive read/export privileges strictly for published datasets.
- Reporting APIs read only required serving tables.
- Analysts access only role-appropriate datasets/columns.
- PII/financial fields use masking/tokenization and auditing where required.
- Production warehouse credentials are never shared broadly across developers.

### 24.2. Tenant Isolation

In multi-tenant systems:

- Every dataset carries a `tenant`/partition key or equivalent policy.
- Reporting API queries bind `tenant` from verified identity, never unvalidated query params.
- Enforce row-level/column-level security in the analytical engine where supported.
- Public/shared aggregate dashboards must prevent leaking small customer cohorts.
- Exports and share links enforce expirations and access checks.

### 24.3. Lineage and Auditing

Every key KPI must be traceable end-to-end:

**Dashboard metric → serving table → curated transformation → raw event/export → source owner → business definition.**

Without lineage, when Finance and Growth revenue numbers diverge, diagnosing timezone, refund semantics, duplicate events, or missing ingestion becomes nearly impossible.

### 24.4. Data Deletion and Retention

When owners erase or anonymize personal data, analytics must follow corresponding policies. Track every copy across warehouses, caches, exports, backups, and downstream marts. Audit/compliance records may carry separate retention obligations; deletions must comply with applicable laws and policies.

## 25. Monitoring: Two Independent SLO Groups

### 25.1. Online Transaction SLOs

| Metric | Objective |
| --- | --- |
| Checkout p95/p99 latency | Protect user experience and deadlines |
| Payment success/error rate | Aligned to business semantics |
| OLTP CPU/I/O/connection utilization | Detect saturation early |
| Transaction lock waits / deadlocks | Prevent contention |
| API queue depth / rejected requests | Shed overload safely |
| Database write latency | Monitor journal/commit latency |
| Impact during BI peak load | Verify workload isolation |

### 25.2. Analytical Pipeline SLOs

| Metric | Meaning |
| --- | --- |
| Outbox oldest age | Unpublished intents piling up |
| CDC/source lag | Pipeline trailing the source |
| Broker consumer lag | Event processing backlog |
| Transform/load failures | Standardization or warehouse write faults |
| Freshness by dataset | Data delay versus SLO |
| Completeness at cutoff | Whether expected records arrived |
| Duplicate / late events | Deduplication and restatement needs |
| Query p95/p99 / scanned bytes | Dashboard quality and compute cost |
| Concurrency / queue wait | Analytical resource contention |
| Warehouse compute spend | Cost attribution by team/report |
| Reconciliation differences | Variance against authoritative sources |
| DLQ age / replay backlog | Unprocessed failed events |
| Data quality failures | Null keys, invalid statuses, schema mismatches |

A pipeline with zero HTTP errors yet a 6-hour warehouse lag is still a **freshness outage**. Conversely, temporary dashboard errors need not page transactional on-call; route alerts and runbooks independently.

### 25.3. Monitoring Upstream Pressure on Sources

When enabling CDC or batch extracts, monitor:

- WAL/transaction log retention and disk growth.
- Source CPU/I/O/network utilization.
- Snapshot extraction concurrency.
- OLTP query latency during ingestion/backfills.
- Read replica lag or load.
- Connector retries/backoff and checkpoint failures.

Isolating OLAP compute does not mean ingestion applies zero pressure to OLTP. The goal is to **bound and measure that pressure**.

## 26. Testing Fault Isolation and Data Accuracy

### 26.1. Workload Isolation Tests

1. Measure baseline checkout p95/p99 with no heavy reports running.
2. Run large aggregation/scan reports on the analytics store.
3. Compare OLTP latency, errors, and saturation against baseline.
4. Ramp concurrent reporting queries to quota limits.
5. Verify dashboards throttle/queue before OLTP degrades.
6. Simulate OLAP outage: confirm checkout continues normally.
7. Test ingestion catch-up: confirm recovery does not spike source load past budgets.

Validate against measured SLOs—never assume "the dashboard runs on another server" guarantees isolation.

### 26.2. Duplicate and Replay Tests

- Publish the same `OrderConfirmed` event twice.
- Crash the consumer after read-model commit before ack.
- Replay an entire partition or snapshot.
- Verify facts/aggregates do not inflate.
- Confirm older event versions do not overwrite newer state.

### 26.3. Late Events and Corrections Tests

- `PaymentCaptured` arrives late the next day.
- `OrderCancelled` arrives after `OrderConfirmed` was already counted.
- `RefundIssued` arrives after period close.
- Product category changes mid-period.
- Event schema increments version.

Results must match metric definitions and cutoffs. A "recognized revenue" dashboard must not erase historical order counts merely because a current dimension changed.

### 26.4. Backfill with Incremental Pipeline Tests

- Capture stream checkpoints per procedure.
- Load historical snapshots.
- Inject concurrent updates throughout backfill.
- Verify zero missing or duplicate records across the handoff seam.
- Reconcile counts and sums at cutoff.
- Deliberately fail the job and resume from checkpoint.
- Confirm replays never create duplicate facts.

### 26.5. Security Tests

- Reporting role cannot `UPDATE` OLTP tables.
- Tenant A analyst cannot read tenant B facts.
- Raw exports leak no secrets, tokens, or unauthorized PII.
- Audit logs record accesses and exports.
- Deletions/corrections propagate to downstream datasets per policy.

## 27. Migration Roadmap from OLTP Reporting

### Phase 1: Map Existing Queries

Inventory heavy reporting/export queries hitting the primary:

- Which queries scan the most rows or run longest?
- Who runs them, when, and how often?
- Which tables/domain owners are touched?
- What freshness is truly needed?
- Which queries duplicate definitions and can consolidate metrics?
- Which reports are online operational vs. historical analytical?

Inspect query logs, traces, execution plans, and interview stakeholders—code search alone misses dynamic BI queries.

### Phase 2: Define SLOs and Data Contracts

For each report, specify:

- Grain and metric formulas.
- Date/timezone rules, authoritative sources, and business states.
- Freshness targets and cutoffs.
- Data access permissions.
- Query latency/cost budgets.
- Owners and correction workflows.

### Phase 3: Stop Increasing Coupling

Halt granting direct production DB `SELECT` access to BI. Establish a contract/export intake process. Add statement timeouts and concurrency limits on existing reporting accounts to shield checkout during migration.

### Phase 4: Pick the First Vertical Slice

Migrate one heavy, easily verifiable report—e.g., daily confirmed orders. Build the dedicated read store/warehouse table and ingestion. Keep the old query temporarily as a baseline during controlled comparison.

### Phase 5: Build Ingestion and Materialized Datasets

Implement snapshot/backfills, incremental streams, dedup/versioning, freshness metrics, data models, and transformations. Ensure replay/rebuild paths exist for schema or logic updates.

### Phase 6: Reconcile and Shadow-Run

Compare old and new outputs at identical cutoffs:

- Row counts and distinct business keys.
- Sums by currency, region, and status.
- Pending, canceled, and refunded edge cases.
- Late arrivals and corrections.
- Query latency, cost, and OLTP impact.

Distinguish discrepancies caused by **metric logic differences** from **missing pipeline data**.

### Phase 7: Cut Over Dashboards Safely

Route reporting traffic to the new Reporting API/read store; monitor freshness and errors. Keep feature flags/rollbacks ready, yet **never auto-fall back heavy queries to the OLTP primary**.

### Phase 8: Revoke Direct Query Privileges

Once stable, revoke direct cross-service/BI privileges on internal tables, separate DB principals, and update ownership docs. Time-box and audit any remaining reporting exceptions rather than leaving blanket access open forever.

### Phase 9: Optimize and Expand

Measure monthly query workloads, adding preaggregations, partitioning, clustering/indexes, caching, or workload queues based on evidence. Migrate iteratively by data product rather than attempting a big-bang rewrite.

## 28. Architecture Across Maturity Levels

### 28.1. Small Scale: Service + Read-Only Summary

- Owners keep transactions in OLTP.
- Scheduled jobs populate denormalized summary tables in a separate database or governed read store.
- Dashboards read summaries instead of scanning OLTP.
- Refreshes run on schedule and carry `asOf`.

**Fits:** few sources, simple reports, hourly/daily freshness sufficient.

### 28.2. Medium Scale: Outbox/CDC + CQRS

- Owners emit events or CDC feeds.
- Consumers maintain read projections for tailored views.
- Reporting APIs add caching, pagination, and auth.
- Lag metrics, replay, and reconciliation are in place.
- Heavy analytical scans move off operational projections.

**Fits:** multiple services, near-real-time dashboards, dedicated pipeline operations.

### 28.3. Large Scale: Warehouse/Lakehouse + Semantic Layer

- Governed data publications across bounded contexts.
- Separated raw/curated/marts layers; clear fact/dimension grains.
- Semantic layer standardizes metric definitions.
- Batch + streaming ingestion, data quality checks, lineage, and access policies.
- Dedicated compute pools/quotas for BI, data science, and exports.
- Historical backfills, point-in-time reproducibility, and reconciliation.

**Fits:** complex multi-domain analytics, many teams, deep history, audit requirements.

Do not treat the large-scale tier as an automatic destination. The right architecture meets SLOs and ownership needs at proportional cost.

## 29. Anti-Patterns to Avoid

### 29.1. Running Multi-Year `GROUP BY`s on Production Primary

Reports saturate resources and inflate checkout p99. Fix: offload to a read store/warehouse, precompute, and bound concurrent queries.

### 29.2. Sharing Connection Pools Between Reporting and Transactions

Long reports exhaust pools, starving online APIs. Fix: separate `DataSource`/roles/pools and resource limits; separate compute/storage for heavy queries.

### 29.3. Exposing All Tables on a Read Replica to Every Team

Relieves the primary somewhat while creating schema coupling, security exposure, and missing contracts. Fix: publish governed data contracts/datasets with least-privilege roles.

### 29.4. Using the Warehouse as Source of Truth for Payments or Inventory

Warehouses lag and store derived views. Fix: enforce invariants in owners via local transactions; analytics informs reads/evaluations only.

### 29.5. Equating Event Time with Ingest Time

Late events land in wrong days, skewing historical metrics. Fix: define timezones, business cutoffs, event time, late-arrival policies, and restatements.

### 29.6. Incrementing Aggregates Without Deduplication

At-least-once delivery inflates counts and revenue. Fix: `eventId`/business keys, versioned local transactions/upserts, and reconciliation.

### 29.7. Leaving Fact Grain Undefined

Joining Payment to OrderLine multiplies revenue. Fix: define fact grain, distinct business keys, and reviewed metric models.

### 29.8. Claiming "Real-Time" Without Freshness SLOs

Dashboards render fast using hours-old data. Fix: expose `asOf`, ingestion lag, completeness, stale warnings, and runbooks.

### 29.9. Running Backfills Against the Primary at Peak Traffic

Historical batch jobs time out user transactions. Fix: read replicas/exports, throttling, scheduling, checkpoints, and dedicated resources.

### 29.10. Failing Over Warehouse Queries Back to OLTP

During analytics outages, heavy queries flood the primary and take down checkout. Fix: degraded analytics modes, cached snapshots, or controlled fail-fast; enable fallbacks only under verified budgets.

### 29.11. Copying All Data Without Minimization

Unnecessarily replicates PII, raising risk and cost. Fix: ingest only needed fields, mask, and enforce retention, lineage, and deletion policies.

### 29.12. Owner Code Releases Breaking Dashboards

Pipelines couple to raw physical schemas without compatibility guards. Fix: versioned contracts, schema migration plans, contract tests, and replays.

### 29.13. Failing to Distinguish Provisional vs. Finalized Reports

Late refunds/corrections silently mutate published numbers. Fix: `asOf`/cutoffs, data versions, auditing, and period-close adjustment rules.

### 29.14. Unbounded Reporting APIs

A user selects a 10-year range across 100 dimensions synchronously. Fix: validated filters, scan/row/concurrency caps, async report jobs, and quotas.

### 29.15. Green Pipelines Out of Sync with Sources

Consumers stay healthy while silently dropping events due to mapping bugs. Fix: completeness/reconciliation, schema-error alerts, DLQ visibility, and data quality checks.

## 30. Template for Designing a Report

| Question | Details to Document |
| --- | --- |
| Use case name | e.g., Daily Net Revenue |
| Audience | Finance, Growth, Ops, or customer dashboard |
| Grain | One capture/refund, one order, or one order line |
| Metric definition | Captured minus refunds per cutoff |
| Sources | Payment events + Order dimensions via contracts |
| Data owners | Payment/Order retain authoritative state |
| Query serving | Warehouse mart / CQRS projection / API |
| Freshness | e.g., under 5 minutes or daily close |
| Correctness | Currency, timezone, refunds, chargebacks |
| Late/corrections | Recompute window or adjustment journal |
| Isolation | Never query OLTP primary; dedicated compute |
| Authorization | Tenant/role/PII restrictions |
| Retry/replay | Idempotent ingestion, checkpoints/backfills |
| Tests | Reconciliation, duplicates, late events, failures |
| Monitoring | Lag, completeness, query latency, cost |
| Stale behavior | Stale indicator, degraded/blocked exports |
| Owners | Business metric owner + technical pipeline owner |

Sample ADR:

```markdown
# ADR: Separate reporting from Order OLTP

## Context
Monthly analytics scans Order OLTP tables and affects checkout p99.
The dashboard combines Order, Payment and Customer data.

## Decision
- Order remains authoritative for order state.
- Payment remains authoritative for captures/refunds.
- Owners publish versioned events/exports.
- Ingestion builds curated analytical facts and daily marts.
- Reporting API reads the analytical store only.
- No cross-service SQL read/write from runtime services.
- Large exports run asynchronously with quotas.
- Freshness/asOf are visible; reconciliation is scheduled.

## Consequences
- New pipelines, costs, lag monitoring and backfill.
- Report results may be eventually consistent within SLO.
- Checkout is protected from heavy analytical scans.
- Business metric semantics must be documented.

## Validation
- OLTP p95/p99 under BI load.
- Source-to-report completeness at cutoff.
- Duplicate/replay/late-event tests.
- Access control and isolation tests.
```

## 31. Practical Exercises

### Exercise 1 — Query Classification

Classify:

1. `GET /orders/O-123` for a buyer viewing their order.
2. Top 20 highest-revenue products over the past 12 months.
3. Checking `stock.available` before reserving inventory.
4. Count of today's Pending orders per warehouse, refreshed every minute.
5. Exporting 5 million rows for churn analysis.

For each, choose authoritative service query, operational read projection, warehouse, or async export, and explain why querying production OLTP by default is unsafe.

**Hints:** (1) Order operational query; (3) Inventory invariant check; (2) OLAP; (4) projection; (5) batch analytical export.

### Exercise 2 — Doubled Revenue

The warehouse has one `100.00` capture for Order A, and Order A has 4 order lines. A SQL query joins `fact_payment_capture` to `fact_order_line` and sums `capture_amount`, returning `400.00`.

Identify the grain error, show how to pre-aggregate properly before joining, and propose appropriate fact/metric tables, including how multiple captures or refunds per order affect the model.

### Exercise 3 — Late Events and Timezones

`PaymentCaptured` occurs at 23:58 on Dec 31 in `Asia/Ho_Chi_Minh`, yet the broker delivers it to the warehouse on Jan 1. The dashboard groups revenue by processing date.

Explain the skew and how to apply event time, cutoffs, and correction policies—including arrivals after period close.

### Exercise 4 — Duplicate Outbox Relay

Order Service commits `OrderConfirmed` + outbox. The relay publishes successfully and crashes before marking sent; the event republishes.

Design the read-model consumer so `confirmed_order_count` is never incremented twice, specifying `eventId`, aggregate version, and transaction boundaries.

### Exercise 5 — Read Replica Outage

Reporting uses a read replica. The replica fails while Finance runs month-end reports, and the team wants to auto-redirect queries to the primary.

Assess risks to checkout, propose stale caches or async retries, and outline strict guardrails if a bounded fallback were ever required. List minimum metrics/guardrails.

### Exercise 6 — Incremental Migration

An `orders` table has 50 million rows with hundreds of updates per second. You must backfill an analytical store without dropping concurrent updates.

Describe the snapshot boundary, CDC checkpoint, idempotent upsert, reconciliation, and how to prevent gaps at the snapshot-to-stream handoff.

## 32. Project Adoption Checklist

- [ ] Classified queries into OLTP operational vs. OLAP analytical.
- [ ] Identified owners for every data source and business metric.
- [ ] No large scans or aggregations hit transactional OLTP primaries.
- [ ] Reporting/BI holds no write credentials or direct SQL access to other services' private tables.
- [ ] Dedicated read store, projection, warehouse, or isolation strategy is in place.
- [ ] Read replicas (if used) enforce lag/timeout/concurrency policies with no heavy primary failover.
- [ ] Data contracts, versioning, and ownership exist for events/exports/CDC.
- [ ] Ingestion supports checkpoints, deduplication, version guards, and replay/backfills.
- [ ] Snapshot-to-stream handoffs lose no records.
- [ ] Fact grain and revenue/order/refund/currency definitions are aligned.
- [ ] Timezones, event time, ingest time, cutoffs, and late-arrival policies are specified.
- [ ] Missing/lagging data exposes `asOf`, freshness indicators, and warnings.
- [ ] Numbers are reconciled against authoritative sources at identical cutoffs.
- [ ] Reporting APIs enforce auth, tenant isolation, query quotas, and pagination.
- [ ] Heavy exports/report jobs run asynchronously with independent state and timeouts.
- [ ] Analytics compute, storage, and connections are isolated from transaction paths.
- [ ] Dashboards use caching or preaggregation where suitable.
- [ ] Tested that BI load does not degrade checkout p95/p99.
- [ ] Tested duplicates, replays, late events, deletes, and corrections.
- [ ] Pipelines expose lag, completeness, DLQ, and cost metrics.
- [ ] Security, PII, retention, lineage, and auditing apply to analytical copies.
- [ ] Runbooks cover source, ingestion, warehouse, and query API failures.
- [ ] Migrations include shadow-running, reconciliation, cutover, and safe rollbacks.
- [ ] Analytical read models are never used to enforce write-time invariants.
- [ ] Ownership and freshness expectations are documented in ADRs.

## 33. Conclusion

**Separating analytical queries from online transaction flows** protects both performance and data boundaries in microservices architectures. OLTP must process short transactions, enforce invariants, and deliver predictable responses; OLAP must aggregate history across many dimensions and bounded contexts. The two workloads differ in goals, data models, latency profiles, and resource needs.

Solutions span from simple to sophisticated: bounded read replicas, summary tables, CQRS projections, event/CDC pipelines, data warehouses, or lakehouses. Regardless of choice, **owners retain authoritative data**, publications follow governed contracts, pipelines enforce idempotency/replay/reconciliation, and dashboards declare explicit freshness and correctness SLOs.

Good architecture does more than speed up reports. It ensures **a heavy aggregation, a backfill job, or a warehouse outage never takes down checkout and payments**, while report readers know where numbers came from, as of when they were closed, and how far they can be trusted.
