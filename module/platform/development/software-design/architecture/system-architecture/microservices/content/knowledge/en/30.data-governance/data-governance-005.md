# Separating Analytics and Data Platforms from Transactional Databases

## 1. Objective

An e-commerce application uses a transactional database to create orders, update inventory, process payments, and query current state. At the same time, the business wants annual revenue reports, purchase behavior analysis, marketing campaign comparisons, and predictive model training.

If both transactional queries and analytical queries run against the same production database, the system easily hits resource contention: aggregate queries scanning millions of rows drive up I/O, CPU, memory, transaction hold times, and latency for user-critical requests.

**Separating analytics and data platforms from transactional databases** is the architectural pattern of keeping an **OLTP** system dedicated to transactions while moving necessary data to **OLAP** components for analysis, without forcing heavy analytical queries to compete directly with transactions.

The goal is not merely speeding up reports. A proper architecture must protect **data integrity, business ownership, transaction reliability, data freshness, security, and operability**.

After this lesson, readers will be able to:

- Distinguish OLTP and OLAP requirements across queries, data models, latency, consistency, and workloads.
- Explain why running heavy reports directly on transactional databases introduces risk.
- Compare read replicas, batch ETL, CDC, transactional outboxes, and event streaming.
- Design pipelines moving data from transactional systems to warehouses, lakehouses, and analytics serving layers.
- Understand delivery semantics: at-least-once delivery, deduplication, idempotency, ordering, snapshots, and replay.
- Choose freshness, data quality SLIs/SLOs, and reconciliation instead of assuming instant consistency.
- Design data contracts, schema evolution, lineage, access controls, and personal data policies.
- Set service ownership boundaries so analytical stores never become shortcuts bypassing business logic.
- Build safe testing, monitoring, recovery, and backfill procedures.

## 2. Example: Checkout Slows Down Because of Revenue Reports

Suppose a system stores `orders`, `order_items`, `payments`, `refunds`, and `inventory` tables in PostgreSQL powering the Checkout application.

Daytime requests:

~~~text
POST /orders               -> INSERT orders, order_items
POST /payments/authorize   -> UPDATE payment state
GET /orders/{id}           -> SELECT by key and tenant
POST /inventory/reserve    -> UPDATE inventory inside transaction
~~~

An analytical report running concurrently:

~~~sql
SELECT date_trunc('month', o.created_at) AS month,
       SUM(oi.quantity * oi.unit_price) AS gross_sales
FROM orders o
JOIN order_items oi ON oi.order_id = o.id
WHERE o.created_at >= TIMESTAMP '2025-01-01'
GROUP BY date_trunc('month', o.created_at)
ORDER BY month;
~~~

As data grows, the report scans many data pages, consuming database CPU, memory, I/O, and buffer cache. It can also contend with critical transactions, especially when adding joins, temp files, locks, or long-running queries.

The impact is not always a reporting SQL statement directly locking an INSERT. Even when an MVCC database allows many SELECTs and WRITEs to coexist, **resource contention** can still spike checkout p95/p99; long transactions can also disrupt vacuum/cleanup mechanisms or replication lag depending on the DBMS.

High-level solution:

~~~text
Checkout / Payment / Inventory
          |
          v
Transactional Database (OLTP) -----> Change stream / ETL
         source of truth                      |
                                              v
                                     Data platform (OLAP)
                                              |
                                   +----------+----------+
                                   |          |          |
                               Dashboard    BI/SQL    ML/Forecast
~~~

Reports no longer scan the transactional database directly. Analytical data may lag by seconds or minutes under published contracts; actions requiring immediate financial accuracy still read from the appropriately owned source of truth.

## 3. Distinguishing OLTP and OLAP

| Attribute | OLTP — Transactional | OLAP — Analytical |
|---|---|---|
| Purpose | Read/write current business state | Discover trends, aggregates, history |
| Query unit | One order, one payment, one user | Millions of events/orders over a time range |
| Operation style | Short CRUD, ACID transactions | Scans, joins, aggregations, window functions |
| Target latency | Typically milliseconds to low seconds | Depends on BI; seconds to minutes or batch |
| Consistency | Business rules require accuracy | Controlled eventual consistency is acceptable |
| Storage optimization | Indexes for point lookups/updates | Columnar, partitioning, aggregates, history |
| Schema changes | Tied to service contracts | Tied to data models and backward compatibility |
| Ownership | Service owns data and behavior | Data platform manages copies for analysis |
| Failure handling | Transaction commit/rollback | Replay, dedup, backfill, reconciliation |
| Load profile | Interactive, high-volume, short requests | Ad hoc queries, wide reads, heavy resources |

There is no rule saying "OLTP may never aggregate" or "OLAP may never update." The core issue is **isolating workloads with different characteristics and SLOs** so they do not degrade one another.

Small aggregations requiring immediate consistency can still live inside the transactional service via materialized counters or a dedicated read model with an explicit contract. Not every business question needs to pass through the warehouse.

## 4. Critical Boundary: Source of Truth vs. Analytical Copies

A design must clearly identify the **system of record** for every business entity:

- Order Service owns the order lifecycle.
- Payment Service owns payment status.
- Inventory Service owns stock reservation and deduction logic.
- Customer Service owns customer profiles and access rules.
- Analytics Platform builds copies/interpretations serving analytical questions.

Analytical copies **must not be treated as authoritative sources for strongly constrained business decisions** without an explicit authorizing contract. For example, Payment Service should not ask the warehouse "was this order paid?" when deciding real-time refunds. Warehouse data may be delayed, filtered, or mid-backfill.

This establishes an architectural boundary:

~~~text
Command: "Cancel order 123" 
    -> Order Service API/command
    -> Validate state, permissions, invariants
    -> Order Service's transactional DB

Query: "This month's revenue by region?"
    -> Analytics API / BI dataset
    -> Warehouse/lakehouse
    -> Reports with explicit data freshness
~~~

In some CQRS systems, application read models may also be built from event streams. Still, the **command side** must validate critical invariants according to the designed consistency model rather than blindly relying on a lagging projection.

## 5. Target Architecture Diagram

A typical architecture:

~~~text
       +-------------------------+
       |  API / Business Service |
       +------------+------------+
                    |
                    v
       +-------------------------+
       |  OLTP Database          |
       |  orders / payments      |
       +------------+------------+
                    |
            transaction log
                    |
                    v
       +-------------------------+
       | CDC Connector / Outbox  |
       +------------+------------+
                    |
                    v
       +-------------------------+
       | Event Broker / Stream   |
       | topic, partition, retry |
       +------------+------------+
                    |
          +---------+------------+
          |                      |
          v                      v
 +-----------------+    +------------------------+
 | Raw/Landing     |    | Operational Read Model |
 | Object Storage  |    | Search/near-real-time  |
 +--------+--------+    +------------------------+
          |
          v
 +------------------------------+
 | Data Processing / Validation |
 | Dedup, normalize, enrich     |
 +---------------+--------------+
                 |
                 v
 +------------------------------+
 | Warehouse / Lakehouse / OLAP |
 | Facts, dimensions, snapshots |
 +---------------+--------------+
                 |
          +------+-------+-----------------+
          |              |                 |
          v              v                 v
      BI Reports     Analytics API      ML/Forecast
~~~

Not every system needs every box. A small project can start with batch ETL to a warehouse. A system needing near-real-time analytics and multiple consumers may require CDC + broker + stream processing.

What matters is that **the way data leaves OLTP does not endanger transactions**, and how copies are verified and recovered is clear.

## 6. Choosing How to Extract Data from OLTP

There are multiple mechanisms; no single formula fits all.

| Approach | Typical Freshness | Pros | Limitations / Risks |
|---|---|---|---|
| Direct OLTP query | Near real-time | Simple initially | Load contention and coupling |
| Read replica | Replication lag | Isolates read load | Lag, same OLTP schema, OLAP queries can still be heavy |
| Batch ETL/ELT | Minutes/hours/days | Easier to control and recover | Lower freshness, extract queries can still be heavy |
| CDC from transaction log | Seconds to minutes depending on pipeline | Captures changes with little table polling | Managing snapshots, WAL/binlog, schemas, retention |
| Transactional outbox + relay | Seconds to minutes depending on relay | Ties business events to transactions | Outbox cleanup, retries, idempotency |
| Direct domain events | Design-dependent | Multiple consumers, clear semantics | Dual-write hazards without transaction coordination |
| Streaming + materialized views | Controlled near real-time | Fast aggregations, incremental | Operating state, ordering, reprocessing |

The latencies above are typical ranges, **not guarantees**. CDC can lag for hours if a broker/connector stalls or during a large snapshot; batches can run multiple times per minute if budgets allow.

### 6.1. Start from SLOs, not from tools

The question "how fresh must the report be?" drives much of the architecture:

- Daily closed financial reports: batch may suffice.
- Operational sales dashboard updating within 5 minutes: micro-batch or CDC fits well.
- Fraud detection within a few hundred milliseconds: needs a dedicated pipeline/decision system; never assume a warehouse meets that latency/consistency.
- Product search with multi-second indexing lag: event-driven projections/search indexes fit well.
- Checking balance or stock when committing a transaction: query the source service under its consistency contract, never a BI store.

## 7. Read Replicas: Helpful, Yet Not an Analytics Platform

A read replica copies data from the primary database to another instance to serve read queries.

~~~text
OLTP Primary (writes)
       |
       +----> Replica A (application reads)
       |
       +----> Replica B (report queries)
~~~

Benefits:

- Offloads some SELECT CPU/I/O from the primary.
- Can reduce reporting workload impact on write requests.
- Minimal initial changes to the application data model.
- Sometimes serves as an interim stage before building a data platform.

Limitations:

- Replicas keep the transactional table layout, unoptimized for wide scans/aggregates.
- Replication lag means data is not instantaneously consistent.
- Long-running queries contend on the replica or impact the primary depending on the replication mechanism.
- Replication, networking, and storage still consume resources and cost.
- Many reporting queries require reshaping multiple tables, calling for an analytical data model.
- Config glitches, failovers, or replica catch-up can destabilize reports.
- Sharing a replica between critical application reads and reports keeps workload contention alive.

If using a replica for extraction, verify consistent snapshot reads, replication delay, retention, and primary impact. **Read replicas reduce read load within limits, but do not substitute for a warehouse/lakehouse and data governance.**

## 8. Batch ETL and ELT

### 8.1. ETL

Extract data from source, Transform before loading, Load into destination store.

~~~text
OLTP -> Extract -> Clean/Transform -> Warehouse
~~~

Suitable when:

- Hourly/daily batch runs are acceptable.
- Cleansing and validation are required before data appears in the target.
- Data volume and source count are manageable.
- Near-real-time change events are not required.

### 8.2. ELT

Extract and Load governed raw data into the analytics platform, then Transform there.

~~~text
OLTP -> Extract -> Raw/Staging -> Transform in Warehouse
~~~

Benefits include retaining raw records for replay, supporting diverse analyses, and leveraging OLAP engines for transformations. However, the raw zone must enforce access controls, PII governance, retention, and lineage; "dumping all raw data into a data lake" is not inherently safe.

### 8.3. Incremental batch extraction

Avoid full-table scans every night when only a fraction of data changed. A simple pattern extracts incrementally by `updated_at` or ID.

Example:

~~~sql
SELECT id, customer_id, status, total_amount, updated_at
FROM orders
WHERE updated_at >= :last_watermark
  AND updated_at < :this_watermark;
~~~

Know the risks:

- `updated_at` must update reliably on every meaningful change.
- Concurrent transactions sharing timestamps, clock skew, or late commits can cause watermarks to skip rows.
- Deletes do not appear in queries unless soft deletes or a separate tracking mechanism exist.
- Late-arriving changes require overlap windows and deduplication.
- Extract queries can still load OLTP if indexes are missing or polling is too frequent.

When high accuracy and replayability matter, CDC is usually worth considering over polling `updated_at`.

### 8.4. Consistent snapshots

If you extract `orders` and `order_items` in two separate queries at different times, the dataset can capture a state that never existed—for example, a newly inserted order whose `order_items` were not read or were updated mid-batch.

Use appropriate transaction isolation/snapshots, supported snapshot exports, or incremental pipelines reconciled at a consistent boundary. Never hold transaction snapshots open too long on OLTP if doing so impairs vacuum/cleanup or resources.

## 9. Change Data Capture (CDC)

**CDC** captures INSERT/UPDATE/DELETE changes from a source, typically reading database transaction logs like WAL or binlog rather than repeatedly running full-table SELECTs.

Conceptual flow:

~~~text
Order Service transaction
       |
       v
OLTP commit
       |
       v
WAL / binlog
       |
       v
CDC connector
       |
       v
Change records -> Broker -> Consumers -> Analytics
~~~

Change records typically contain operation type, before/after fields, source table, transaction metadata, and log position depending on tooling.

Illustrative example:

~~~json
{
  "source": "order-db",
  "table": "orders",
  "operation": "UPDATE",
  "primary_key": 90021,
  "before": {
    "status": "CREATED"
  },
  "after": {
    "status": "PAID"
  },
  "commit_timestamp": "2026-11-12T07:20:05Z",
  "source_position": "example-log-position"
}
~~~

The fields above are sample data, not a universal CDC schema across all connectors. Some systems omit full before-images or timestamps; inspect the contract of your chosen connector.

### 9.1. Strengths

- Tracks changes incrementally.
- Avoids repeatedly scanning large tables.
- Captures deletes and updates more reliably than many polling patterns.
- Can feed multiple consumers.
- Raw change records can be stored for replay/backfill or appropriate auditing.

### 9.2. Operational risks

- A connector paused too long can lose its read position if transaction logs expire.
- Retaining WAL/binlogs too long can fill primary storage.
- Schema changes can break connectors or sinks.
- Initial snapshots and subsequent streams must stitch cleanly to prevent gaps or duplicates.
- Multi-table transactions require understanding ordering and commit boundaries.
- Physical schema changes do not automatically convey business semantics.
- Delete events and personal data must be propagated properly at sinks.

Measure connector lag, log retention, queue backlogs, processed/dropped record counts, and recovery speed—not just whether a process status reads `RUNNING`.

## 10. CDC Does Not Equal Domain Events

A database change tells you `orders.status` changed from `CREATED` to `PAID`. It does not automatically tell you **why** it changed, which business contract completed, whether idempotency applied, or which higher-level transaction was involved.

Compare:

~~~text
CDC row change:
  orders.status: CREATED -> PAID

Domain event:
  PaymentCaptured
  orderId=90021
  paymentId=50771
  amount=125000
  currency=VND
  occurredAt=...
  schemaVersion=2
~~~

Domain events carry business semantics published by the owning service, making them easier for consumers to model. However, publishing events directly alongside a database transaction introduces the **dual-write** problem.

If a service commits the DB and then fails to publish the event, the warehouse may never learn of the change. If it publishes before commit and the transaction rolls back, consumers receive an event contradicting committed state.

This is why you should distinguish two activities:

- Capturing physical schema data changes via CDC.
- Reliably publishing business events, typically via an outbox or equivalent coordination mechanism.

## 11. Transactional Outbox: Avoiding Dual-Write

**Transactional outbox** persists both business state and the event to publish inside **the same database transaction**.

~~~text
Order Service
  |
  | DB transaction:
  |   UPDATE orders
  |   INSERT outbox_events
  |
  v
COMMIT
  |
  v
Outbox relay / CDC
  |
  v
Broker topic
  |
  v
Analytics consumer
~~~

When the transaction commits, both order state and outbox event persist together; if it rolls back, both roll back. A relay reads the outbox via CDC or polling and emits events to the broker.

This solves **lost events caused by non-atomic dual writes** on the producer side. However, it **does not automatically guarantee end-to-end exactly-once delivery**: the relay can publish an event and crash before recording publication, causing redelivery. Consumers still must be idempotent.

### 11.1. Outbox schema example

~~~sql
CREATE TABLE outbox_events (
    event_id          UUID PRIMARY KEY,
    aggregate_type    VARCHAR(100) NOT NULL,
    aggregate_id      VARCHAR(100) NOT NULL,
    event_type        VARCHAR(100) NOT NULL,
    schema_version    INTEGER NOT NULL,
    payload_json      JSONB NOT NULL,
    occurred_at       TIMESTAMPTZ NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_outbox_aggregate
    ON outbox_events (aggregate_type, aggregate_id, occurred_at);
~~~

The DDL above is a PostgreSQL example. In production, account for retention/cleanup strategy, indexing, partitioning, PII, payload size, throughput, and relay schemas. Do not index every column merely for query convenience; outbox tables can incur heavy write volume.

### 11.2. Writing business state and event in the same transaction

Java/Spring pseudocode:

~~~java
@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public OrderApplicationService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public void markPaid(UUID orderId, UUID paymentId) {
        Order order = orders.findByIdForUpdate(orderId);
        order.markPaid(paymentId);
        orders.save(order);

        OutboxEvent event = OutboxEvent.of(
            UUID.randomUUID(),
            "Order",
            orderId.toString(),
            "OrderPaid",
            1,
            OrderPaidPayload.from(order, paymentId)
        );
        outbox.save(event);
    }
}
~~~

Types and methods in this example are domain-specific placeholders that must be implemented appropriately for your Spring/JPA setup. The key point is that **both database operations execute inside the same transaction**. The relay sits outside this HTTP transaction and publishes after commit.

If payments involve complex states, `markPaid` must enforce domain idempotency and invariants; do not rely solely on the outbox to prevent duplicate payments.

### 11.3. Polling relays vs. CDC relays

**Polling relays** typically SELECT unsent events in batches, lock/claim rows, publish, and mark status. Handle crashes, multiple workers, retries, and avoid holding DB transactions open across slow network calls.

**CDC relays** read outbox INSERTs from the transaction log and emit to the broker. This eliminates table polling at the cost of operating CDC connectors and log retention.

Whichever option you choose, `event_id` must remain stable across retries so consumers recognize duplicates. Clean up outbox rows only once data is safely retained per pipeline policy—never delete blindly right after one successful publish.

## 12. At-Least-Once Delivery, Duplicates, and Idempotency

In distributed pipelines, consumers can see the same event more than once:

~~~text
Consumer receives event E1
    |
    v
Write to analytics table succeeds
    |
    v
Crash before committing offset/ack
    |
    v
Broker redelivers E1
~~~

If the consumer simply runs an INSERT adding revenue on every delivery, a single order gets counted twice.

**At-least-once** is the prevailing practical model: events are not dropped under proper retries, yet duplicates can occur. Choose one of these strategies:

- Upsert keyed on business primary key and source version.
- Deduplicate on recorded `event_id`.
- Merge using CDC log position or sequence number.
- Compute aggregates from merged table state rather than blindly summing raw events.
- Coordinate offset checkpoints with transactional sinks where supported by the platform.

### 12.1. Processed events table example

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

A consumer recording the marker and result inside the same target database transaction can detect duplicates before applying side effects. If the sink is a warehouse without multi-statement transactions in the same sense, use MERGE/append+dedup or platform-verified sink transaction semantics.

**Never claim end-to-end exactly-once** merely because a broker or stream processor advertises "exactly-once processing." Account for source, broker, state store, sink, external calls, and reprocessing semantics.

### 12.2. Idempotent upsert

Suppose `analytics_current_orders` tracks a monotonically increasing source version per order. The consumer updates only when the incoming event has a newer version:

~~~sql
INSERT INTO analytics_current_orders
    (order_id, status, total_amount, source_version, updated_at)
VALUES
    (:order_id, :status, :amount, :version, :updated_at)
ON CONFLICT (order_id) DO UPDATE
SET status = EXCLUDED.status,
    total_amount = EXCLUDED.total_amount,
    source_version = EXCLUDED.source_version,
    updated_at = EXCLUDED.updated_at
WHERE analytics_current_orders.source_version
    < EXCLUDED.source_version;
~~~

This syntax illustrates PostgreSQL serving as a read model; warehouses vary in MERGE/upsert syntax. Use a source version that is **monotonic per aggregate** and properly managed. Wall-clock timestamps cannot always substitute for sequences/versions due to late arrivals and clock skew.

## 13. Ordering, Partitions, and Late-Arriving Events

An order can emit events:

~~~text
OrderCreated  -> OrderPaid -> OrderCancelled -> RefundIssued
       v1            v2            v3              v4
~~~

If events reach the consumer in order v1, v3, v2, v4, applying states strictly in arrival order can revert an order back to `PAID` after it was `CANCELLED`.

Mitigations:

- Use `aggregate_id` as the partition key to preserve per-key order within a partition when broker/producer semantics allow.
- Attach a source version or sequence number per aggregate.
- Apply events only if newer than the currently stored version.
- Handle gaps (receiving v4 before v3) when invariants require full sequences.
- Separate event-time from processing-time in analytical windows.
- Support late arrivals and retractions in statistical computations.
- Design backfills/replays so they never overwrite newer state.

Ordering within a single Kafka partition does not create global ordering across partitions, databases, or services. If a report depends on ordering between Payment and Order from two services, design explicit join/correlation models and clear semantics rather than relying purely on timestamps.

## 14. Initial Snapshots and Transitioning to Continuous CDC

When initially building a data warehouse, you must load millions of historical rows and seamlessly continue ingesting live changes. Gaps and duplicates easily arise here:

~~~text
T0: start snapshot of 100M orders
T1: user updates order A
T2: snapshot reads order A
T3: CDC stream emits change for order A
~~~

Without an algorithm coordinating snapshots with log positions, sinks can overwrite newer changes with stale versions, double-count, or drop updates.

A controlled process:

1. Establish a consistent snapshot point or connector low/high watermarks.
2. Record log positions/tokens required to resume the stream.
3. Copy initial data in load-throttled batches.
4. Keep capturing changes while the snapshot runs.
5. Merge snapshot and CDC events by primary key/version/position.
6. Verify counts, checksums, and key invariants.
7. Cut official reports over to the new pipeline only after reconciliation passes criteria.
8. Monitor freshness and gaps post-cutover.

Exact steps depend on the CDC tool and database; many connectors implement consistent initial snapshot semantics natively. Never hand-roll a naive snapshot algorithm based on `updated_at` and assume zero data loss.

## 15. Safe Backfills and Replays

**Backfill** populates missing historical data or recomputes a dataset after fixing logic.

**Replay** reprocesses a sequence of changes/events from an earlier position or time range.

Both are vital in data platforms. When fixing a revenue calculation rule, updating only from today onward leaves last year's numbers computed under the old definition.

A solid backfill plan specifies:

- Exact time range, tables, keys, and business semantics.
- Whether source data still exists within retention windows.
- Dedicated target partitions or staging datasets for recomputation.
- Versioned transformation logic and target schemas.
- Resource/cost caps and pause/resume controls.
- Deduplication/idempotency across reruns.
- Comparing row counts, monetary totals, sample records, and invariants before cutover.
- A rollback plan for the **data projection** (distinct from rolling back service code).
- Dataset labeling ("backfill in progress") to avoid misleading users.
- Auditing who triggered it, when, with which logic, and completion evidence.

Never drop a production analytics table and recompute in place while dashboards query it. Build the new dataset version, validate it, and perform an **atomic swap / alias switch** if the engine supports doing so safely.

## 16. Selecting Target Platforms: Warehouse, Lake, Lakehouse, and Specialized Stores

### 16.1. Data warehouse

Typically optimized for SQL analytical queries, reporting, aggregations, and BI. Often provides columnar storage, parallel execution engines, and workload/query isolation.

Well suited for monthly revenue, cohort analysis, funnels, finance, dashboards, and data marts. Account for query cost, partitioning/clustering, data modeling, and access controls.

### 16.2. Data lake

Stores raw or semi-structured data in object storage, convenient for preserving history, diverse formats, and multiple processing engines. However, "a bucket of JSON files" is not a well-governed data platform. You still need catalogs, schemas, partitioning, access policies, retention, quality checks, and version management.

### 16.3. Lakehouse

Combines object storage with a table format/metadata layer supporting governed table operations—typically including snapshots, schema evolution, or transaction semantics depending on the platform. Useful when serving both SQL analytics and ML/data science workloads.

### 16.4. Columnar/real-time OLAP stores

Systems specialized for fast aggregations over fresh streams suit near-real-time dashboards. The trade-off is operating ingestion, indexing, aggregation rollups, and engine-specific query constraints.

### 16.5. Search indexes serve a different goal

Search engines ingest projections for product full-text search or filtering, and are generally ill-suited for multi-dimensional/complex financial analytics. Search indexes are typically **read models** with their own freshness and rebuild semantics.

An organization can use multiple targets, yet avoid wiring every service into ten storage engines without clear ownership, lineage, and contracts.

## 17. Data Modeling for Analytics

Transactional schemas are typically normalized to prevent update anomalies—separating `orders`, `order_items`, `payments`, and `refunds`. Analytical schemas are often modeled as **facts and dimensions** optimized for analytical queries.

Star schema example:

~~~text
             dim_customer
                  |
                  v
dim_date ---- fact_order_items ---- dim_product
                  |
                  v
             dim_channel
~~~

**Facts** hold measurements and foreign keys such as `quantity`, `unit_price`, `discount`, `net_amount`. **Dimensions** provide descriptive attributes such as product, channel, date, and customer segment.

The key decision is defining the **grain**: what does one fact row represent?

- One order?
- One line item in an order?
- One payment attempt?
- One refund event?
- One product view?

If `fact_order_items` has line-item grain, summing `SUM(order_total)` joined from the order multiplies revenue by item count. Measure at the exact grain with consistent business definitions.

### 17.1. Revenue is not just `SUM(order.total)`

Multiple distinct concepts exist:

- Gross merchandise value (GMV).
- Net sales after discounts and refunds.
- Recognized revenue per accounting policy.
- Payment captured vs. settlement.
- Taxes, shipping fees, and currency conversion.
- Order created, paid, fulfilled, or cancelled.
- Attributing revenue by event timestamp vs. accounting posting date.

An analytics table that runs queries blazingly fast yet uses the wrong revenue definition is still poor-quality data. Data contracts must define metrics and accountable owners.

### 17.2. Slowly Changing Dimensions (SCD)

If a customer moves regions or a product changes categories, historical reports need to know whether to use **current** attributes or attributes **at transaction time**.

SCD Type 1 overwrites with the new value; Type 2 preserves version history with `valid_from`/`valid_to` and surrogate keys. Pick the model driven by business questions rather than defaulting every column to Type 2.

## 18. Data Governance Aligned with Microservices Ownership

In microservices, data ownership prevents services from sharing writes to one DB or reading each other's internal tables directly. The analytics platform is a **contracted data consumer**, never a service authorized to write back into order transactions.

Example:

~~~text
Order Service owns:
  orders state transitions
  order totals and invariants
  OrderCreated/OrderPaid/OrderCancelled events

Payment Service owns:
  authorization, capture, refund transitions
  PaymentAuthorized/PaymentCaptured/RefundIssued events

Analytics owns:
  normalized facts, historical snapshots, reports
  data lineage, data quality rules, marts
~~~

You can capture data via CDC from internal databases, yet frequent physical schema changes tightly couple the data platform to services. In such cases, prefer domain events or versioned CDC contracts defining exactly what data is exported.

**Never grant analytics jobs direct write access to OLTP.** Every business mutation must flow through the owning service or an explicitly designed governance workflow.

### 18.1. Data products and data contracts

A data source can be managed as a data product specifying:

- Name, domain, owner, and contact.
- Schema, version, and compatibility rules.
- Field, key, and unit semantics.
- Grain, primary key, event types, and dedup keys.
- Nullability, late arrivals, and delete handling.
- Freshness, availability, and quality SLOs.
- Update cadence and backfill/replay behavior.
- PII classification, permissions, retention, and usage restrictions.
- Changelog and deprecation policy.

Minor changes in a physical database can break downstream pipelines even when the application runs fine. Data contracts coordinate service producers and data consumers prior to deployment.

## 19. Schema Evolution Without Breaking Consumers

Event version 1 example:

~~~json
{
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "orderId": "90021",
  "amount": 125000,
  "currency": "VND"
}
~~~

Version 2 adds an optional field:

~~~json
{
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "orderId": "90021",
  "amount": 125000,
  "currency": "VND",
  "paymentMethod": "CARD"
}
~~~

If older consumers ignore added fields and apply sensible defaults, the change can be backward-compatible. However, changing `amount` from VND to cents or altering event meaning is a breaking change even if the numeric type stays identical.

Guidelines:

1. Version schemas and maintain changelogs.
2. Add optional fields before consumers depend on them.
3. Never delete or repurpose fields while older consumers run.
4. Emit a distinct event type if semantics shift significantly.
5. Contract-test producers and consumers.
6. Monitor schema compatibility inside pipelines.
7. Specify how historical backfills read across multiple versions.
8. Avoid relying on field order or raw SQL positional columns.

Schema registries enforce syntactic compatibility rules, yet **cannot automatically detect semantic breaks** like changing currency scales or state definitions.

## 20. Freshness: How Delayed Is the Data?

An analytical dataset can be accurate yet staler than viewers assume. Publish latency explicitly:

~~~text
T0: Order committed in OLTP
T1: CDC reads transaction log
T2: Event reaches broker
T3: Transformation completes
T4: Warehouse table updated
T5: Dashboard refreshes
~~~

Latency components:

- Source capture delay = T1 - T0.
- Transport/queue delay = T2 - T1.
- Processing delay = T3 - T2.
- Load/commit delay = T4 - T3.
- Presentation delay = T5 - T4.
- End-to-end freshness = T5 - T0 per displayed data definition.

Never confuse **event time**, **commit time**, **ingestion time**, **processing time**, and **dashboard refresh time**. Each timestamp carries distinct semantics; clock skew can produce misleading deltas.

### 20.1. Freshness SLO

Illustrative SLO:

~~~text
99% of OrderPaid events appear in the analytics dataset
within 5 minutes of commit, measured over a 7-day window.
~~~

A proper SLO specifies:

- The eligible event set.
- The source timestamp used as start time.
- Which sink and point counts as "visible."
- How duplicates, late arrivals, and replays are counted.
- How measurements handle missing telemetry/source events.
- Error budgets or allowed overdue event counts.

A dashboard labeled "Realtime" when data actually refreshes every 30 minutes misleads users. Display **last successful sync**, **data as-of time**, and pipeline health.

### 20.2. Fresh is not enough

A stream can update quickly while silently dropping deletes or double-counting duplicates. Freshness must accompany completeness and correctness. Data arriving in 10 seconds while missing 5% of orders is less trustworthy than complete data arriving in 5 minutes when accurate financial numbers are required.

## 21. Data Quality: Enforcing Invariants and Reconciliation

**Data quality** covers multiple dimensions:

| Dimension | Question |
|---|---|
| Completeness | Did all records/events within scope arrive? |
| Uniqueness | Were any orders or events counted twice? |
| Validity | Are statuses, currencies, and amounts valid? |
| Consistency | Do orders, payments, and refunds align with business logic? |
| Timeliness | Does freshness meet the SLO? |
| Referential integrity | Do facts link to valid dimensions/keys? |
| Accuracy | Do outputs reflect business truth? |
| Lineage | Can data be traced to its source and transforms? |

Sample checks:

~~~sql
-- Check for duplicate event_id in staging
SELECT event_id, COUNT(*) AS cnt
FROM staging_order_events
GROUP BY event_id
HAVING COUNT(*) > 1;

-- Check for negative amounts outside allowed states
SELECT order_id, total_amount
FROM analytics_current_orders
WHERE total_amount < 0;

-- Check for duplicate business keys if grain is one row per order item
SELECT order_id, item_id, COUNT(*) AS cnt
FROM fact_order_items
GROUP BY order_id, item_id
HAVING COUNT(*) > 1;
~~~

These queries are illustrative; for refunds or credits, negative numbers may be valid if defined in the data model. Never turn generic checks into false alerts across every domain.

### 21.1. Reconciling against the transactional source

Reconciliation techniques:

- Row counts grouped by commit time windows.
- Monetary totals grouped by currency and status.
- Partition checksums.
- Record counts by primary key and version.
- Cross-entity invariants across Order/Payment/Refund.
- Record sampling, explicitly checking nulls, late events, and deletes.
- Deltas within approved tolerance thresholds.

For example, if analytics runs with up to 5 minutes of eventual consistency, comparing both sides at `NOW()` normally yields false mismatches. Pick a **consistent watermark/cutoff** and reconcile only data past the freshness window.

Never automatically overwrite OLTP data from the warehouse when spotting a mismatch. Investigate the source of truth and pipeline, then remediate through properly authorized workflows.

## 22. Deletes, Corrections, and Erasure Rights

Analytical pipelines excel at appending data yet frequently forget **deleting or correcting** source records.

Common cases:

- Orders cancelled or refunded days later.
- Values adjusted via formal correction workflows.
- Customers updating profile details.
- Data retention expiring.
- Personal data erasure requests under applicable policy/law.
- Erroneously stored data requiring redaction.

With append-only raw events, deleting a row in OLTP does not automatically purge raw files, downstream tables, caches, extracts, and backups. Manage deletion propagation or policy-aligned access/recovery controls.

Solutions combine tombstones/delete events, deletion ledgers, processing jobs, and verification records. Account for backups, immutable retention, and legal mandates before promising total erasure within a short timeframe.

### 22.1. Auditability and data correction

When adjusting financial figures, systems generally should not silently overwrite history. Preserve correction/adjustment events and compute metrics per accounting rules. Reported numbers must trace back to source transactions and transformation logic.

## 23. Data Security and Access Control

Separating OLAP from OLTP **does not automatically make data safer**. Warehouses aggregate sensitive data from many services, increasing blast radius if compromised.

Controls to consider:

- Least-privilege service accounts for CDC, ETL, brokers, and sinks.
- Platform-level encryption in transit and at rest.
- Network segmentation, private connectivity, and secret management.
- Row/column-level security or dataset/tenant access scoping.
- Separating permissions across analysts, BI users, ML workflows, and pipeline operators.
- Masking/tokenization/pseudonymization of sensitive fields where appropriate.
- Never copying passwords, access tokens, or full payment card numbers into analytics.
- Data classification, retention, and deletion enforcement.
- Auditing data reads and exports.
- Governing customer data inside notebooks and ad hoc exports.
- Controlling permissions on external data shares and BI dashboards.
- Enforcing cross-border / regional data residency policies where applicable.

### 23.1. Multi-tenant analytics

If a warehouse holds multiple tenants' data, enforce verifiable tenant scoping during ingestion, transformation, and querying/APIs. Never trust client-supplied `tenant_id` blindly.

For internal BI, row-level policies enforce access boundaries. For customer-facing analytics APIs, enforce authorization in the owning service and test for BOLA/tenant isolation—never rely solely on table names or SQL query parameters as the sole barrier.

### 23.2. Do not ship unnecessary data

Most reports do not need birthdates, full street addresses, tokens, or full sensitive change histories. Collect minimum data for approved purposes, contract only required fields, and avoid dumping PII columns into raw zones "just in case we need them later."

## 24. Data Lineage, Catalogs, and Auditability

When a "net revenue" dashboard shifts unexpectedly, you must answer:

- Which services, tables, and events fed the data?
- Which CDC connector captured it?
- Which topics/queues and pipelines transported it?
- Which transformation version built the fact table?
- Which data quality tests ran?
- Which partition and as-of timestamp is the dashboard displaying?
- Which schemas changed prior to the shift?
- Did any backfill/replay rewrite history?

Lineage graph:

~~~text
Payment DB / PaymentCaptured
             |
             v
outbox / CDC -> payment-events-v2
             |
             v
raw_payment_events
             |
             v
stg_payments_deduped
             |
             v
fact_payments ---------> mart_daily_revenue
                                 |
                                 v
                        BI Revenue Dashboard
~~~

Lineage reveals the blast radius of source bugs or transform changes: if `payment.currency` changes semantics, you can immediately list affected downstream datasets and reports.

Catalogs should record owners, descriptions, schemas, sample queries, classifications, freshness, SLOs, and doc links. You do not need a massive catalog tool on day one; what matters is discoverable, maintained metadata.

## 25. Workload Isolation and Resource Governance

Even inside a warehouse, critical dashboards and unbounded ad hoc queries can contend for resources.

Safeguards:

- Separate compute/workload groups where supported by the platform.
- Query timeouts, concurrency caps, and admission control.
- Query quotas and cost budgets per team.
- Partition pruning, clustering, and materialized aggregates.
- Caching aligned with freshness requirements.
- Separate production and experimental datasets.
- Role-based privileges for creating tables and running heavy queries.
- Monitoring top expensive queries and bytes scanned.
- Scheduling backfills during appropriate windows.
- Running schema/quality checks before exposing new datasets to BI.

The objective is **isolating transactional workloads from analytics AND isolating analytical workloads from each other**. Separating databases does not eliminate capacity planning and governance.

### 25.1. Partitioning and clustering

Large event tables can be partitioned by `event_date` or `commit_date`, guided by common queries and data skew. When queries frequently filter by `tenant_id`, `order_id`, `region`, or event time, clustering/indexing lets engines skip irrelevant data.

However, overly small or excessive partitions create metadata and management overhead. Tune for actual query profiles rather than partitioning on every column.

## 26. Streaming Data and Windowed Aggregations

A dashboard updating sales every minute can use stream processing:

~~~text
OrderPaid events
       |
       v
Validate + dedupe
       |
       v
Window aggregate (1 min / 5 min)
       |
       v
Realtime OLAP / dashboard
~~~

Distinguish:

- **Event time:** when the business event actually happened.
- **Processing time:** when the stream processor handled the event.
- **Watermark:** signal bounding how long the engine waits for late data per its semantics.
- **Late events:** events arriving after the expected window closes.
- **Retractions/updates:** adjusting aggregates when late data or corrections arrive.
- **Window types:** tumbling, sliding, session.

If a payment is refunded the next day, prior-day sales may need adjustment per business definitions. Stream aggregations alone do not resolve revenue recognition or refund attribution rules.

At high scale, state size, checkpoint duration, backpressure, and processing lag are mandatory operational metrics.

## 27. Data Pipeline Observability

A pipeline process simply showing `RUNNING` does not prove data is trustworthy.

Key metrics:

| Group | Indicators |
|---|---|
| Source | CDC source position, WAL/log lag, snapshot progress |
| Transport | Broker throughput, queue depth, consumer lag, retries |
| Processing | Records/sec, duration, exceptions, restarts, checkpoints |
| Sink | Batch write latency, failed writes, insert/merge counts |
| Freshness | Source-commit-to-sink visibility lag, data as-of time |
| Quality | Duplicate keys, missing required fields, mismatched sums |
| Completeness | Expected vs. received record counts by watermark |
| Schema | Deserialization failures, incompatible schema events |
| Recovery | Replay duration, backlog drain rate, DLQ age |
| Resource | CPU/memory, I/O, storage, cost per TB/partition |
| Security | Access violations, unexpected exports, PII scan failures |

### 27.1. User-facing alerts

Examples:

~~~text
Critical:
  99% of OrderPaid events must appear in dataset
  within 5 minutes; SLI breached across multiple windows.

Warning:
  CDC connector lag > 2 minutes for 10 minutes.
  Broker consumer lag increasing.

Data quality:
  Reconciliation between Order DB and fact_orders
  at closed cutoff diverged beyond tolerance.
~~~

Concrete thresholds depend on SLOs, pipeline behavior, and baselines. A 2-minute connector lag is benign for daily reports, yet critical for a 1-minute dashboard.

### 27.2. Cross-pipeline tracing

Propagate correlation IDs from source events across processing stages, log `event_id` and source positions, and link spans/traces during batch runs. Avoid keeping a single root span open for days across batch jobs; emit short stage-scoped traces linked via job ID, run ID, and lineage.

## 28. Failure Modes: Separated Data Can Still Break

### 28.1. CDC connector stops reading

Impact: stale warehouse, growing WAL/binlog retention, eventual log truncation forcing a full resnapshot.

Response: alert on lag and disk usage, resume from saved position if still valid, never drop replication slots or reset offsets blindly, and reconcile post-recovery.

### 28.2. Large broker backlog

Impact: commit-to-report latency climbs; consumers risk falling past topic retention.

Response: inspect arrival vs. processing rates, partition skew, consumer saturation, hot keys, and sink throughput. Never scale consumers blindly beyond partition counts or downstream quotas.

### 28.3. Incompatible schema change

Impact: records pile into DLQ, transforms fail, partitions stop updating.

Response: halt rollout, triage versions, restore contract compatibility or hotfix processors, and replay from an appropriate checkpoint after testing.

### 28.4. Duplicate events double revenue

Impact: dashboards show wrong numbers with zero technical pipeline errors.

Response: fix grain/key definitions, make replay logic idempotent, build corrected datasets in staging, reconcile, and swap. Never manually add/subtract production report numbers without addressing root causes.

### 28.5. Late refunds omitted from historical data

Impact: prior month revenue stays wrong after refunds occur.

Response: align event-time modeling and correction semantics, define windows/retention, run tested backfills, and version metrics.

### 28.6. Data warehouse outage

If transactional apps do not synchronously depend on the warehouse, Checkout keeps operating—a primary benefit of decoupling. Pipelines buffer/retry within retention bounds while dashboards display stale notices and outage banners.

If Checkout calls the warehouse for real-time stock checks, the architecture inadvertently introduced a synchronous dependency and lost isolation.

### 28.7. Backfills exhaust budget or compute

A peak-hour backfill scanning full datasets can starve BI dashboards or blow budgets. Enforce resource quotas, concurrency caps, checkpoints, cost estimates, and pause capabilities.

### 28.8. Sensitive data enters the raw zone

Privacy incidents cannot be fixed merely by hiding dashboard columns. Identify all downstream copies, halt ingestion of the field, audit access, enforce retention/deletion, and coordinate with security/legal workflows.

## 29. Connecting Pipelines to Incident Management and SLOs

When analytical reports are wrong or stale, follow an incident process comparable to application outages:

1. Assess data-consumer impact: which reports, decisions, and regions.
2. Isolate source, connector, stream, transformation, or sink.
3. Find the timestamp when freshness/completeness first diverged.
4. Correlate with deployments, config edits, schema updates, or backfills.
5. Mitigate impact: pause publishing broken datasets, show stale banners, or fail over to stable snapshots.
6. Recover pipelines from valid checkpoints/offsets.
7. Reconcile data and verify freshness/quality.
8. Reprocess history if necessary, preserving evidence and timelines.
9. Run a postmortem and corrective actions for significant incidents.

Never mark a pipeline "green" just because the consumer restarted. Verify all required partitions caught up and numbers reconcile. **Data SLOs are part of product reliability**, especially for decision-making reports.

## 30. End-to-End Example: Order Service to Revenue Dashboard

Practical requirements:

- Checkout continues writing Orders within API SLOs.
- Revenue dashboard reflects new data within 5 minutes.
- Revenue never double-counts when events redeliver.
- Cancellations/refunds reflect agreed business rules.
- Analytics adds no heavy query load onto the primary DB.
- Analytics team has no write privileges on `orders` transactional data.

### 30.1. Flow design

~~~text
Client -> Checkout -> Order Service
                          |
                   OLTP transaction
                     |          |
                     v          v
                    orders    outbox_events
                                  |
                               CDC/relay
                                  |
                                  v
                              Event Broker
                                  |
                           +------+------+
                           |             |
                           v             v
                       Raw events   Revenue processor
                                         |
                                  Validate + dedupe
                                         |
                                  Fact order/payment
                                         |
                                  Revenue mart
                                         |
                                        BI
~~~

### 30.2. Event contract

`OrderPaid` event example:

~~~json
{
  "eventId": "e3b0-example",
  "eventType": "OrderPaid",
  "eventVersion": 1,
  "aggregateId": "order-90021",
  "aggregateVersion": 3,
  "occurredAt": "2026-11-12T07:10:00Z",
  "tenantId": "tenant-example",
  "payload": {
    "orderId": "order-90021",
    "currency": "VND",
    "paidAmountMinor": 125000,
    "paymentId": "payment-50771"
  }
}
~~~

This data is illustrative; amount representation requires an explicit contract on minor units and currencies rather than assuming all currencies share decimal places. Data contracts must state when events emit and whether they signify "authorized," "captured," or "settled."

### 30.3. Deduplication and state handling

Consumer:

1. Receives event with `eventId` and `aggregateVersion`.
2. Validates schema and source authorization.
3. Deduplicates `eventId` within consumer scope.
4. Prevents applying older versions over newer known state.
5. Persists raw events per policy without leaking PII.
6. Updates staged state or fact tables via MERGE/upsert.
7. Commits checkpoint/ack after durable sink write per semantics.
8. Emits freshness/completeness metrics.
9. Routes unrecoverable events to DLQ/quarantine and alerts.

### 30.4. Computing revenue

Do not blindly sum every `OrderPaid` into revenue when refunds, cancellations, or recognition rules alter totals. Build a fact model incorporating payment/settlement/refund states or events, aligning metric definitions with finance owners.

Dashboard presentation example:

~~~text
Dataset: mart_net_sales_daily
Business definition: captured_amount - refunded_amount
Currency handling: per currency; conversion per separate policy
Timezone: reported in Asia/Ho_Chi_Minh
Data as of: 2026-11-12 14:15 ICT
Freshness SLO: 99% of source events visible within 5 minutes
Quality status: last reconciliation PASS
~~~

Timezone and dates above illustrate communication clarity. Converting UTC to reporting timezones must remain consistent, particularly around day/month boundaries and multi-timezone transactions.

### 30.5. Post-cutover verification

- Run parallel OLTP aggregate queries over a narrow window against warehouse queries at the same cutoff, with safe load limits.
- Reconcile counts and totals by currency/status.
- Test creation, cancellation, and refunds in staging.
- Test duplicate relay delivery, consumer restarts, and out-of-order arrivals.
- Test warehouse outage followed by recovery/catch-up.
- Confirm Checkout p95 does not spike during backfills.
- Confirm dashboards display freshness and never silently return stale numbers.
- Once criteria pass, switch BI to the new dataset and retire heavy reports on OLTP.

## 31. Phased Migration Plan

You do not need a "big bang" cutover for every report at once. Move in phases:

### Phase 0 — Discovery

- Inventory reports and queries hitting OLTP directly.
- Measure top resource-heavy queries and impact on transaction p95/p99.
- Document business definitions, owners, freshness needs, and classifications.
- Prioritize high-impact yet cleanly separable workloads.
- Choose data paths driven by real needs rather than locking into tools first.

### Phase 1 — Pick one small, measurable slice

For example, daily revenue from `OrderPaid`/`RefundIssued`, with a 15-minute SLO and daily reconciliation. Design source contracts, raw/staging layers, transforms, marts, and monitoring.

### Phase 2 — Build pipeline and backfill

- Grant minimal source permissions.
- Select CDC/outbox/batch.
- Take a cutoff-aligned initial snapshot.
- Implement idempotent transformations.
- Add quality tests and lineage.
- Record watermarks and build dashboards.

### Phase 3 — Shadow run

Run legacy OLTP reports and the new pipeline in parallel under controlled conditions. Reconcile at cutoffs and evaluate latency, cost, and freshness. Never cut over based on a single matching row count.

### Phase 4 — BI cutover

Point datasets or analytics APIs to the new platform; expose data-as-of markers and safe fallback options. Remove direct reporting access/jobs from the primary DB per plan.

### Phase 5 — Expand by domain

Onboard Payment, Inventory, Customer, and Product incrementally under data contracts rather than ingesting raw schemas across services without ownership. Standardize replays, alerts, catalogs, and governance.

### Phase 6 — Cost and lifecycle governance

Review query profiles, retention, cold storage, partitioning, materializations, resource quotas, and cleanup. Prevent data lakes from turning into unbounded dumping grounds.

## 32. Architectural Questions Before Picking Tools

- What latency does each report need, and how much staleness is tolerable?
- Which transactions must remain completely isolated from analytics loads?
- Who is the source of truth and data owner?
- Does analytics need before-images, deletes, and historical corrections?
- What are the events/sec volume, table counts, and schema churn?
- Are stable transaction-log/CDC connectors available for current databases?
- Are domain event semantics needed, or is row-level CDC sufficient?
- Can an outbox be stored inside the same transaction as business writes?
- How frequent are replays/backfills, and how long is retention?
- Does the warehouse/lakehouse need SQL, ML, real-time, or archival support?
- Can at-least-once delivery, idempotency, ordering, and missing events be tested?
- Are business definitions of revenue/orders/refunds unambiguous?
- Are cross-region/data residency or row-level security controls required?
- How will freshness, completeness, and correctness be measured?
- If the warehouse fails, do core transactions keep working?
- Which team owns pipeline on-call, alerts, and schema changes?
- How are compute, storage, egress, and backfill costs controlled?

Without answers to these questions, a diagram filled with shiny tools can still become a source of recurring incidents.

## 33. Practice Exercises

### Exercise 1 — Propose a minimal architecture

An app processes 50,000 orders/day; BI needs hourly dashboards and daily summary reports. Reports running JOINs on the primary DB are raising checkout p95.

**Question:** Must you immediately deploy Kafka, CDC, stream processing, and a lakehouse?

**Hint:** No. Start with incremental batch ETL or an appropriately isolated replica feeding a warehouse, throttling source load while meeting SLO freshness and reconciliation. Add streaming complexity only when near-real-time needs, scale, or consumer fan-out demand it.

### Exercise 2 — Dual-write failure

Order Service commits orders, then its request to publish `OrderPaid` to the broker times out. What happens in a design that publishes directly post-commit?

**Answer:** Transactional data persisted while the event may be lost or uncertain; reports risk missing the order. A transactional outbox writes order state and the outbox event in one DB transaction; a relay publishes post-commit, and consumers handle duplicates idempotently.

### Exercise 3 — Duplicate events

An `OrderPaid` event with `eventId=E100` is processed by a consumer, which crashes before acking so the broker redelivers `E100`. If every delivery adds 250,000 VND to revenue, what happens?

**Answer:** Revenue is double-counted by 250,000 VND. Use deduplication/idempotent updates—for example, atomically recording `event_id` with results where supported, or computing aggregates over MERGEd order/payment state tables.

### Exercise 4 — Out-of-order events

A consumer receives `OrderCancelled` version=5 before `OrderPaid` version=4. If it blindly applies whichever arrives last, what state results?

**Answer:** The order can erroneously revert to `PAID`. Enforce aggregate versions/ordering and policies for late or missing events aligned with business invariants.

### Exercise 5 — Freshness

An order commits at 14:00, CDC reads at 14:01, broker receives at 14:02, transform finishes at 14:03, warehouse commits at 14:05, dashboard refreshes at 14:10.

**Question:** What is the end-to-end freshness from commit to visible data?

**Answer:** 10 minutes (or 5 minutes if measured to warehouse visibility). Clearly define whether SLOs measure to the sink or to the UI.

### Exercise 6 — Reconciliation

Yesterday's warehouse order count is 200 rows lower than OLTP. Should you immediately reload the entire `orders` table?

**Answer:** Not yet. Check cutoffs/watermarks, timezones, status filters, late commits, soft deletes, CDC lag, duplicates, schema errors, and acceptable tolerance. Identify root cause first, then backfill the scoped gap idempotently.

### Exercise 7 — Privacy

The data team wants regional conversion analysis, while the source customer table contains emails, phone numbers, home addresses, and birthdates.

**Question:** Should you dump the entire table into the raw zone for convenience?

**Answer:** Not by default. Apply data minimization, classification, and access control; export only needed fields, or use pseudonymous IDs and appropriate dimensions. Any PII retained for valid purposes needs explicit retention, deletion, and access policies.

### Exercise 8 — Analytical store outage

The warehouse stops ingesting for 2 hours while Checkout stays healthy. Is this a good architectural outcome?

**Answer:** Checkout staying unaffected demonstrates proper isolation; however, data freshness SLOs may breach, requiring stale banners on dashboards plus pipeline catch-up and reconciliation. Manage backlogs, log retention, and recovery times.

## 34. Production Implementation Checklist

### Sources and contracts

- [ ] Every business dataset has a clear service owner / system of record.
- [ ] Analytics never writes back into OLTP outside authorized APIs/contracts.
- [ ] Heavy analytical queries never run directly on the primary critical path.
- [ ] Freshness SLOs are defined per data product.
- [ ] Batch/CDC/outbox choices fit actual requirements and operational capacity.
- [ ] Event/data contracts specify schema, version, semantics, keys, and owners.
- [ ] Strategies exist for updates, deletes, corrections, and late arrivals.
- [ ] Compatibility rules govern source schema evolution.

### Data reliability

- [ ] Initial snapshots and CDC streams coordinate log positions/cutoffs.
- [ ] Consumers implement deduplication/idempotency and ordering rules.
- [ ] Replay/backfill plans exist and are tested on staging datasets.
- [ ] Retention covers recovery windows for CDC, brokers, and raw events.
- [ ] DLQ/quarantine and event-repair workflows exist.
- [ ] Data quality tests cover completeness, uniqueness, validity, and consistency.
- [ ] Reconciliation checks against sources at appropriate cutoffs.
- [ ] Lineage traces from sources to reports.
- [ ] Staleness alerts fire and dashboards display last successful refresh.

### Security and operations

- [ ] CDC/ETL accounts hold least-privilege permissions.
- [ ] PII/secrets are not over-exported; data is classified.
- [ ] Encryption, row/column access controls, and audits are enforced.
- [ ] Deletion/retention propagation complies with applicable policies.
- [ ] Queries and backfills enforce resource limits and cost controls.
- [ ] Pipeline metrics track lag, errors, retries, throughput, and storage.
- [ ] On-call owners and runbooks exist for source/broker/sink outages.
- [ ] Warehouse outages do not degrade production transactions.
- [ ] Tested connector restarts, duplicates, schema changes, late events, and backlogs.
- [ ] Measured OLTP p95/p99 impact after workload separation.

## 35. Common Mistakes

1. **Using production OLTP as a data warehouse:** reports compete for CPU/I/O and degrade user transactions.
2. **Assuming read replicas solve all OLAP needs:** replicas retain OLTP schemas and suffer lag.
3. **Dual-writing DB and broker without safeguards:** events can be lost or duplicated.
4. **Confusing CDC records with business events:** lacks business semantics and contracts.
5. **Ignoring duplicate handling:** revenue or order counts double during replays.
6. **Ignoring out-of-order events:** stale states overwrite newer ones.
7. **Not coordinating snapshots with log streams:** leaves gaps or corruption after initial load.
8. **Skipping backfill design:** new business logic only works on data created from today onward.
9. **Treating timestamps as absolute ordering:** clock skew and commit timing break assumptions.
10. **Omitting freshness SLOs:** dashboards show stale data while users assume real-time.
11. **Monitoring only whether pipelines are `RUNNING`:** misses dropped records and silent corruption.
12. **Skipping source reconciliation:** silent divergence persists for months.
13. **Schema changes without contracts:** downstream pipelines crash on routine deploys.
14. **Ingesting raw PII uncontrollably:** expands privacy and compliance risk.
15. **Lacking a data catalog/lineage:** nobody knows which field or job broke a report.
16. **Modeling facts at the wrong grain:** JOINs multiply revenue counts.
17. **Omitting refunds/cancellations:** sales look accurate on order creation day but drift later.
18. **Warehouse outages crashing Checkout:** hidden synchronous coupling breaks isolation.
19. **No OLAP resource governance:** one ad hoc query slows every dashboard.
20. **Picking tools before SLOs and owners:** complex stacks fail to solve real needs.

## 36. Key Takeaways

**OLTP** handles transactions, enforces invariants, and manages business state owned by each service. **OLAP** serves scans, aggregates, reports, history, BI, and complex analyses. Separating the two protects application latency and reliability while letting analytics optimize independently.

Data movement options include batch ETL/ELT, read replicas, CDC, or transactional outboxes paired with brokers and stream processing. Choose based on freshness, consistency, change rates, cost, operability, and business semantics. CDC does not automatically create domain events; outboxes prevent producer dual-write losses, yet consumers must still tolerate duplicates and replays.

Analytical data typically operates under eventual consistency. Therefore, enforce **freshness SLOs, data quality checks, reconciliation, dedup/idempotency, schema contracts, lineage, security, and backfills**. A fast dashboard that drops orders or double-counts revenue is not a success.

**Core principle: keep transactional databases focused on business execution and correctness; stream data out through contracted, recoverable paths; run analytics on dedicated platforms; and continuously measure freshness, completeness, accuracy, and source impact.**
