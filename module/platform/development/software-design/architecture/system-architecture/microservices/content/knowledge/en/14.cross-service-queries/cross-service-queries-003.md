# Dedicated Read Models and Event-Driven Projections

## 1. The Problem: One Screen Needs Data from Many Services

In an e-commerce system built with Microservices, a customer opens the **Order Details** screen. The screen must display:

- Order ID, order date, line items, and locked prices.
- Product names and thumbnails.
- Payment and refund status.
- Reserved quantities and warehouse fulfillment status.
- Tracking code, carrier, and delivery progress.
- Status of confirmation notifications sent to the customer.

This data may span multiple Bounded Contexts: Ordering, Catalog, Payments, Inventory, Fulfillment, and Notifications. Each context has its own data ownership, schema, and deployment cycle. If the screen calls six services in sequence on every query, response times and availability may depend too heavily on synchronous calls.

One solution is to build a **dedicated read model** or **projection**: a data structure organized around the read requirements of a specific screen, query, or report. A read model can be updated from **events** published by the source contexts.

Core idea:

> The **write model** preserves correctness and business invariants within the owning context; the **read model** stores a query-optimized representation that can tolerate a controlled lag behind the source.

This lesson belongs to **Cross-Service Queries**. The goal is not to force every system into Event Sourcing or complex CQRS, but to understand when separated read data helps reduce fan-out, reduce synchronous coupling, and provide a stable query API.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish domain/write models, read models, projections, materialized views, caches, and event logs.
2. Explain why reading data from multiple Microservices via synchronous aggregation can run into problems.
3. Design projections from published domain events with clear contracts.
4. Understand CQRS as separating read–write models/responsibilities, not automatically equivalent to Event Sourcing.
5. Design idempotent, out-of-order, duplicate, retry, and replay event handling.
6. Define boundaries of strong consistency versus **eventual consistency** across contexts.
7. Plan zero-downtime projection bootstrapping, backfilling, rebuilding, and version cutovers.
8. Write SQL/Java examples for projection updates and read APIs.
9. Monitor projection lag, handle errors, and protect access permissions on aggregated data.
10. Analyze trade-offs among direct queries, API composition, caches, CQRS projections, and search stores.

## 2. Concepts Frequently Confused

### 2.1. Write Model

The **write model** is the part of the business model that handles commands, enforces invariants, and mutates state owned by a context.

For example, Ordering owns:

- Orders are placed by customers with valid permissions.
- Line-item prices are locked at order placement time.
- An order may transition states only according to permitted rules.
- Order cancellation may be restricted once shipped.
- State transitions must handle concurrent updates.

Ordering may store the Order aggregate in a transactional database. Payments owns Payment Attempts and transaction outcomes; Inventory owns Stock Reservations. An order-detail screen's read model must not be used as the authority to decide whether to capture payment or deduct stock.

### 2.2. Read Model

A **read model** is data optimized for a read use case: order details, a customer's order list, a shipping operations console, a dashboard, or search.

Example read record:

~~~json
{
  "orderId": "ORD-1001",
  "customerId": "CUS-17",
  "orderStatus": "FULFILLING",
  "paymentStatus": "SUCCEEDED",
  "shipmentStatus": "IN_TRANSIT",
  "items": [
    {"sku": "BOOK-01", "name": "Book A", "quantity": 2}
  ],
  "totalAmountMinor": 500000,
  "currency": "VND",
  "lastProjectedAt": "2026-11-11T10:03:00Z"
}
~~~

Some fields come from Ordering, others from Payments or Shipping. Read models may reside in PostgreSQL, Elasticsearch/OpenSearch, a document database, a key–value store, or an analytical store depending on the query.

A read model is allowed to **partially duplicate source data** for querying, provided you clearly distinguish:

- Which record is the **authoritative source of truth**?
- Up to which event has this read copy been updated?
- How much lag behind the source is acceptable?
- When data is lost or drifts, from where is it repaired?
- Who is authorized to read each aggregated attribute?

### 2.3. Projection

A **projection** is the process of applying changes, usually events, to create or update a read model. For example:

~~~text
OrderPlaced          -> create order detail record
PaymentSucceeded     -> update paymentStatus
ShipmentCreated      -> attach tracking record
ShipmentDelivered    -> update shipmentStatus
OrderCancelled       -> update composite status
~~~

The term "projection" is also used for the resulting representation. In this lesson, we distinguish the **projection handler** (the updater program) from the **projection store/read model** (the output data).

### 2.4. Materialized View

A **materialized view** is a precomputed query result stored on disk instead of recomputed on every read. An event-driven projection can be seen as an application-level materialized view. However, a database materialized view can be refreshed via SQL queries without a message broker. Do not conflate the two mechanisms.

### 2.5. Cache

A **cache** temporarily stores results or data to speed up reads; it may use TTLs/eviction. A read model can also be queried very fast, but typically has an **explicit lifecycle and build responsibility**: consuming events, checkpointing, tracking sync progress, and rebuilding. An evicted cache entry is typically repopulated on read; a projection can be rebuilt from historical streams or snapshots/backfills.

Not every read model has strong durability and not every cache is ephemeral; distinguish them by **architectural role**, not storage engine alone.

### 2.6. Event Sourcing

In **Event Sourcing**, the sequence of domain events is the stored source of truth by design, and write-model state is derived from that sequence. **Event Sourcing is not required** to build projections: a conventional system storing Orders in PostgreSQL and emitting `OrderPlaced`/`OrderStatusChanged` via a Transactional Outbox can still build event-driven read models.

### 2.7. CQRS

**Command Query Responsibility Segregation (CQRS)** separates the command-handling model/flow from the query-handling model/flow. CQRS has multiple levels:

- Separating command and query handlers inside the same application sharing one database.
- Separating read tables/schemas from domain schemas in the same database.
- Using a separate read database updated via events or CDC.
- Fully separating write and read services with independent scaling and operations.

Using CQRS does not automatically mandate Kafka, Elasticsearch, multiple databases, and Event Sourcing.

## 3. Why Not Always Query Multiple Microservices Directly?

There are three typical options for the Order Details screen.

### Option A: Synchronous API Composition

~~~mermaid
flowchart LR
    U[Client] --> B[BFF / Query API]
    B --> O[Ordering]
    B --> P[Payments]
    B --> S[Shipping]
    B --> C[Catalog]
    B --> I[Inventory]
~~~

The BFF calls multiple services, merges responses, and replies to the client. This is easy to start with, needs no projection pipeline, and can serve relatively fresh data.

However, it can introduce:

- **Fan-out:** one request calls many dependencies.
- **Latency:** sequential calls sum up; parallel calls must handle partial failures.
- **Availability:** one slow or failing service slows or breaks the whole page.
- **Over-fetching/N+1:** a 100-order list screen can trigger hundreds of RPCs.
- **Contract coupling:** the BFF must know many internal APIs, so upstream changes ripple into queries.
- **Peak load:** dashboard reads put heavy load on transactional databases.

API Composition remains suitable when dependencies are few, high freshness is required, read volume is modest, and projection complexity is unwarranted.

### Option B: Querying Service Databases Directly

~~~text
Read API -> JOIN order_db + payment_db + shipping_db
~~~

At first glance this cuts HTTP requests, but it usually breaks data ownership boundaries:

- Consumers depend on another context's internal tables and schemas.
- A team may change its database without notifying API consumers.
- Database read privileges tend to become overly broad.
- Cross-database transactions and consistency are not automatically guaranteed.
- Distributed queries can be expensive, hard to tune, and disconnected from business contracts.

A formally designed data warehouse or analytics pipeline may read replicated data under dedicated governance. What to avoid is **business services arbitrarily JOINing private tables owned by other teams** to serve runtime APIs.

### Option C: Dedicated Read Model Updated from Events

~~~mermaid
flowchart TB
    O[Ordering] --> E[(Event Broker)]
    P[Payments] --> E
    S[Shipping] --> E
    C[Catalog] --> E
    E --> W[Order Read Projector]
    W --> R[(Order Read Store)]
    U[Client] --> A[Order Query API]
    A --> R
~~~

The client read path only queries the prepared read store. Source services become more insulated from query load. In return, the system must handle **projection lag, event delivery, schema evolution, recovery, and security**.

### Comparing Options

| Criterion | API Composition | Event-Driven Read Model | Direct Private DB Query |
| --- | --- | --- | --- |
| Initial build time | Usually lower | Usually higher | Looks fast but high coupling |
| Data freshness | Near current per source | Pipeline lag | Depends on transactions/snapshots and design |
| Per-request fan-out | Yes | Usually no | No API hops, but data coupling |
| Read-time source dependency | High | Lower | Coupled to source schema/DB |
| Load on transactional DBs | Can increase | Can be isolated | Can be very high |
| Handling source failures | Partial response/fallback | Serve stale snapshot per freshness policy | Queries fail/fragment |
| Operational complexity | API/dependency composition | Event pipeline, replay, lag, DLQ | Schema coupling and DB permissions |
| Multi-context consistency | Not automatically guaranteed | Eventual consistency | Not automatically guaranteed |
| Search/aggregation capability | Depends on APIs | Tailored to use case | Easily breeds complex queries |

**Choose based on SLOs and use cases**, not because "Microservices require CQRS."

## 4. Designing Read Models from User Questions

Start from real queries, not from databases or broker topic names.

Example APIs to serve:

1. `GET /orders/ORD-1001`: details of one order.
2. `GET /customers/CUS-17/orders?page=...`: a customer's order list.
3. `GET /shipments/late`: overdue shipments.
4. `GET /operations/dashboard`: status summary.
5. `GET /orders/search?keyword=...`: search by SKU or tracking code.

Each query has different sorting, filtering, freshness, and access requirements. **Multiple projections** can be built from the same event stream:

~~~text
OrderDetailProjection  -> by orderId
CustomerOrdersView     -> by customerId + createdAt
ShipmentTrackingView   -> by shipmentId
OperationsDashboard    -> aggregate counters
OrderSearchIndex       -> full-text search
~~~

Do not cram every read purpose into one giant table. An order-list projection usually needs indexes on `customerId` and `createdAt`; full-text search may need a search engine; a dashboard may need summary tables.

### Example Read Model Schema

~~~sql
CREATE TABLE order_read_model (
    order_id              VARCHAR(64) PRIMARY KEY,
    customer_id           VARCHAR(64) NOT NULL,
    order_status          VARCHAR(32) NOT NULL,
    payment_status        VARCHAR(32),
    shipment_status       VARCHAR(32),
    total_amount_minor    BIGINT NOT NULL,
    currency              CHAR(3) NOT NULL,
    line_items_json       JSONB NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL,
    last_projected_at     TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_order_read_customer_time
ON order_read_model (customer_id, created_at DESC);
~~~

This is a PostgreSQL example. Real systems must design nullability, retention, data types, and indexes for real queries. The read model holds aggregated data; do not use it to conclude "payment collected" for financial operations without verifying the payment source.

## 5. Source-of-Truth Map for Each Field

Before building a projection, map ownership:

| Read Model Attribute | Authoritative Context | Event/Data Source | Notes |
| --- | --- | --- | --- |
| `orderId`, `customerId`, `createdAt` | Ordering | `OrderPlaced` | Never take `customerId` from unverified client input |
| `items`, `quantity`, locked price | Ordering | `OrderPlaced`/`OrderRepriced` per policy | Order price snapshot, never auto-updated from Catalog |
| product name and thumbnail | Catalog or snapshot in Ordering | `ProductUpdated` or `OrderPlaced` | Decide whether to show purchase-time or current name |
| `paymentStatus` | Payments | `PaymentSucceeded`/`Failed`/`Refunded` | Payments is the financial source of truth |
| `reservationStatus` | Inventory | `StockReserved`/`Released`/`Rejected` | Inventory owns reservations |
| `shipmentStatus`, tracking | Fulfillment/Shipping | `ShipmentCreated`/`Delivered` | One Order may have multiple shipments |
| `notificationStatus` | Notifications | `NotificationDispatched`/`Failed` | Do not infer order success from email delivery |

Two points to clarify:

- **Snapshot or current value?** Product names on an invoice may need to remain as of order placement, while a product page shows the current name.
- **Data freshness:** a 30-second lag on shipping status may be acceptable; checking eligibility for a refund may require querying the authoritative source directly.

A read model does not gain write access back into context databases merely because it holds combined data.

## 6. Event Contracts as Inputs

A projection depends on messages published by source contexts. Rather than listening to arbitrary table row changes, establish stable event contracts in structure and semantics.

Example:

~~~json
{
  "eventId": "evt-order-100",
  "eventType": "OrderPlaced",
  "eventVersion": 1,
  "aggregateId": "ORD-1001",
  "aggregateVersion": 1,
  "occurredAt": "2026-11-11T10:00:00Z",
  "correlationId": "checkout-1001",
  "data": {
    "orderId": "ORD-1001",
    "customerId": "CUS-17",
    "totalAmountMinor": 500000,
    "currency": "VND",
    "items": [
      {"sku": "BOOK-01", "nameAtPurchase": "Book A", "quantity": 2}
    ]
  }
}
~~~

Another event:

~~~json
{
  "eventId": "evt-payment-200",
  "eventType": "PaymentSucceeded",
  "eventVersion": 1,
  "aggregateId": "PAY-101",
  "aggregateVersion": 3,
  "occurredAt": "2026-11-11T10:00:08Z",
  "correlationId": "checkout-1001",
  "data": {
    "orderId": "ORD-1001",
    "paymentId": "PAY-101",
    "capturedAmountMinor": 500000,
    "currency": "VND"
  }
}
~~~

Fields and values are illustrative; real systems must define precisely whether `paymentSucceeded` represents authorization, capture, or settlement and apply them consistently.

### Minimum Metadata to Consider

- `eventId`: detects duplicate deliveries of the same event.
- `eventType` and `eventVersion`: specify how to parse per contract.
- `aggregateId`: the source business entity.
- `aggregateVersion` or sequence: helps order changes within **a single source/aggregate**.
- `occurredAt`: recorded business time; insufficient to establish system-wide causal order.
- `correlationId`: links multiple events in one workflow.
- Schema ID if using a serializer/schema registry.
- Producer/context identity if origin control is needed.

Not every event needs every field above. What matters is that the projection has enough metadata to manage idempotency, semantics, and consistency as required.

## 7. Read Model Update Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Ordering
    participant OB as Outbox
    participant B as Event Broker
    participant P as Order Read Projector
    participant R as Read Database
    participant Q as Query API

    O->>O: Transaction creates Order
    O->>OB: Write OrderPlaced in same transaction
    OB-->>B: Publisher sends event
    B-->>P: Deliver OrderPlaced
    P->>R: Upsert Order row + processed event
    P-->>B: Ack/commit offset after DB commit
    Q->>R: GET order details
    R-->>Q: Projected snapshot
~~~

Failure modes exist at each step:

1. Order commits, event not yet published: the Outbox publisher can emit it later.
2. Event published, producer crashes before marking checkpoint: the event may be republished.
3. Projector commits to DB but crashes before ack: the same event may be redelivered.
4. Projector encounters an undecodable new schema: consumer may pause, retry, or route to exception handling.
5. Query arrives before event is applied: read model still reflects old state.
6. A source context fails: projection can continue serving the last snapshot with freshness warnings if policy permits.

Therefore, **do not build a system assuming every event arrives exactly once**.

## 8. Why Is Transactional Outbox Commonly Used?

Suppose Ordering handles `CreateOrder` with a database transaction and then publishes `OrderPlaced` to a broker:

~~~text
BEGIN
INSERT INTO orders ...
COMMIT

publish OrderPlaced to broker
~~~

If the process crashes between `COMMIT` and publish, the DB has the Order while the broker misses the event. Reversing the order—publish then `COMMIT`—lets consumers receive `OrderPlaced` even if the Order transaction rolls back.

**Transactional Outbox** stores the intent to emit an event in **the same local transaction** as the state mutation:

~~~sql
BEGIN;

INSERT INTO orders (order_id, customer_id, status, total_amount_minor)
VALUES ('ORD-1001', 'CUS-17', 'PENDING', 500000);

INSERT INTO outbox_events
    (event_id, aggregate_id, event_type, payload_json, created_at)
VALUES
    ('evt-order-100', 'ORD-1001', 'OrderPlaced',
     '{"orderId":"ORD-1001"}', CURRENT_TIMESTAMP);

COMMIT;
~~~

An outbox publisher or CDC adapter relays records from the outbox table to the broker. This is a minimal example; production requires adequate metadata, schemas, transaction boundaries, retries, cleanup, and monitoring.

**Outbox does not automatically guarantee exactly-once processing at consumers.** Events can still be republished or redelivered. Consumers/projectors still need duplicate-safe handling and checkpoint management.

## 9. Idempotency: Redelivered Events Must Not Multiply Effects

Suppose `PaymentSucceeded(evt-payment-200)` is delivered twice due to a consumer restart.

**Incorrect:**

~~~text
on PaymentSucceeded:
    totalPaid += capturedAmount
~~~

Without duplicate protection, two deliveries double `totalPaid`. Proper handling records processed `eventId`s or uses idempotent assignments/upserts keyed by source and version.

Supporting table:

~~~sql
CREATE TABLE projection_inbox (
    projector_name VARCHAR(64) NOT NULL,
    event_id       VARCHAR(128) NOT NULL,
    processed_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (projector_name, event_id)
);
~~~

Processing idea within a transaction:

~~~text
BEGIN
  INSERT (projector, eventId) into projection_inbox
  if duplicate key:
      confirm event was already applied, perform no further side effects
  if insert succeeds:
      APPLY projection update
COMMIT
ACK broker
~~~

**Inbox insert and projection update must share an appropriate transaction**; otherwise the system may record "event processed" without updating the projection. Across stores lacking shared transactions, design alternative idempotency/compensation mechanisms.

### Version-Guarded SQL Upsert Pattern

~~~sql
INSERT INTO order_payment_projection
    (order_id, payment_id, payment_status, source_version)
VALUES
    ('ORD-1001', 'PAY-101', 'SUCCEEDED', 3)
ON CONFLICT (order_id) DO UPDATE
SET payment_id = EXCLUDED.payment_id,
    payment_status = EXCLUDED.payment_status,
    source_version = EXCLUDED.source_version
WHERE order_payment_projection.source_version < EXCLUDED.source_version;
~~~

This example is **valid only if** a strictly monotonically increasing version exists for the order's payment state. If one Order has multiple Payment Attempts or refunds, a single `source_version` may be invalid. Model by `paymentId`/`attemptId`, `aggregateVersion`, or an explicit timeline instead.

## 10. Event Ordering: No Default Global Order

A projection consumes events from Ordering, Payments, Inventory, and Shipping. Even if each source preserves per-aggregate ordering, **there is no default guarantee that events across these sources arrive in system-wide business order**.

Example:

~~~text
Business occurrence time:
  OrderPlaced        10:00:00
  PaymentSucceeded   10:00:08
  ShipmentCreated    10:00:10

Arrival order at projector:
  PaymentSucceeded
  OrderPlaced
  ShipmentCreated
~~~

`PaymentSucceeded` can arrive before `OrderPlaced` because producers/brokers/consumers run on separate paths. If the projector simply runs an `UPDATE` on a nonexistent Order row and skips it, payment data can disappear from the read model.

### Handling Strategies

**A. Partial projection/upsert:** allow read records to start with incomplete fields and fill in gradually as events arrive.

**B. Pending events:** store events whose referenced aggregate does not yet exist in an inbox/pending queue and retry when preconditions are met.

**C. Split source projections:** maintain separate `PaymentProjection`, `OrderProjection`, and `ShipmentProjection` tables and join at query time or via a supplementary job. This reduces cross-context arrival-order coupling.

**D. Per-aggregate sequence/version:** use each source's version to reject stale updates, without deriving a shared global version.

**E. Reconciliation:** periodically compare stuck records or missing components against authoritative sources.

**F. Deterministic reducers:** design repeated update logic to converge to the same result across valid event sets when possible.

### Why Timestamps Are Not Enough

System clocks drift, events may be created before publication, and distinct sources share no total order. Comparing `occurredAt` between Payments and Shipping to decide which event is "newer" may violate semantics. Per-aggregate versions/sequences and domain state machines are generally far more reliable per state type.

## 11. Kafka Partitions and Message Keys

With Kafka, a partition provides log ordering **within that partition**. Choosing `orderId` as the message key routes events for **the same order from a given producer/topic** stably under the configured key–partition mapping.

~~~text
orders.events:
  key=ORD-1001 OrderPlaced(v1)
  key=ORD-1001 OrderConfirmed(v2)
  key=ORD-1001 OrderCancelled(v3)

payments.events:
  key=PAY-101 PaymentInitiated(v1)
  key=PAY-101 PaymentSucceeded(v2)
~~~

Different topics/partitions **have no global order**. Furthermore, changing partition counts, key strategies, producer concurrency, and retry policies can affect ordering assumptions. Consumers processing concurrently can also commit to the read store out of receipt order.

### Choosing Keys by Entity

- Order lifecycle events: typically `orderId`.
- Payment lifecycle events: may be `paymentId`.
- Shipment events: may be `shipmentId`.
- Customer profile events: may be `customerId`.

A projection aggregating by `orderId` must understand different native keys and cross-context relationships. **Do not force every event to key by `orderId`** if doing so distorts source ownership/modeling; design proper mapping and ordering logic instead.

### Consumer Groups and Partition Assignment

Within a consumer group, each partition is normally processed by one member at a time under the protocol's mechanics. During rebalances or restarts, messages may be redelivered; committing offsets too early can lose updates, while committing after DB commits can cause redeliveries. Idempotency is the core defense against redelivery.

## 12. Eventual Consistency: Read Data May Lag the Source

When Payments records `PaymentSucceeded` before the projector applies it, `GET /orders/ORD-1001` may return `paymentStatus=PENDING`. This is a manifestation of **eventual consistency**.

**Eventual consistency does not mean "no timing commitments needed."** Define:

- Typical update delay and p95/p99 targets.
- Which data tolerates lag and which must be verified before action.
- Which pending/loading states clients should display.
- Whether `lastUpdatedAt` or freshness indicators are exposed.
- When lag exceeds thresholds, whether the API serves stale snapshots with warnings or rejects certain operations.
- Whether read-your-writes or source fallbacks apply right after critical user actions.

### Read-Your-Writes

A customer who just placed an order receives `orderId` and `PENDING` status from the write API, yet querying the projection a second later may not find the record. Options:

1. **UI displays the command response** while awaiting projection convergence.
2. **Temporarily read from the source** on sensitive post-write endpoints.
3. **Wait for projection checkpoint/version** to reach a target watermark within a bounded timeout.
4. **Return 202/syncing** or "order is processing" with a polling endpoint.
5. **Update UI via push/events** if needed, still anchored in valid state sources.

Do not automatically treat "query does not show the order yet" as proof that the prior command failed. The message may still be in flight or the projector lagging.

### Example Response with Metadata

~~~json
{
  "orderId": "ORD-1001",
  "status": "PAYMENT_PENDING",
  "readModelVersion": 17,
  "lastProjectedAt": "2026-11-11T10:00:03Z",
  "synchronizationStatus": "UPDATING"
}
~~~

Fields are illustrative; the API must specify what `readModelVersion` counts. If data aggregates multiple sources, a single version integer cannot represent how far every source has updated.

## 13. Avoid Making Business Decisions from Lagging Projections

A dangerous bug:

~~~text
Order Read Model shows paymentStatus = PENDING
=> Payment Service decides to charge again.
~~~

Payment Service must reconcile payment attempts and provider transactions in its own authoritative store. A screen's read model may be lagging or missing events; using it as final grounds for financial actions causes double charges.

Similarly:

- Inventory does not allocate stock based on a dashboard projection.
- Ordering does not cancel an order solely because a search index lacks `ShipmentCreated`.
- Refund logic does not rely on read-model balances to compute obligations.
- Authorization must not be skipped because a projection lacks `tenantId` or `customerId`.

A projection can inform decisions, but invariants requiring fresh, consistent state must be enforced at the source context or via a suitable verification protocol.

## 14. Common Projection Deployment Patterns

### Pattern A: Dedicated Consumer

~~~text
Kafka topic -> order-read-projector -> PostgreSQL read schema
                                      -> Query API
~~~

The projector has its own deployment, consumer group, monitoring, and cadence. It scales with partitions, though adding more workers than partitions does not increase throughput within a single consumer group/topic.

### Pattern B: Read Service with Embedded Consumer

~~~text
Order Read Service:
  - event listener
  - read repository
  - query endpoints
~~~

Fits simpler use cases; ensure consumer lifecycle does not overload query APIs during traffic spikes. When consumer lag grows, split deployments or isolate resources.

### Pattern C: CDC and Materialized Views

Changes can come from an Outbox or database change data capture. CDC helps integrate legacy systems and reduces post-commit event loss risk. However, **raw CDC row changes do not automatically form semantically clean domain events**. An event like "order row updated column status=PAID" can leak internal schemas and force consumers to understand unpublished domain states.

### Pattern D: Managed Stream Processing

Kafka Streams, Flink, ksqlDB, or other stream processors can map, filter, join, window, aggregate, and manage state stores/checkpoints. This fits high volumes, event-time semantics, or complex stream joins. It does not remove the need to understand exactly-once scope, versioning, external side effects, and data permissions.

### Pattern E: Local Database Materialized Views

If reads and writes remain in the same context/database, a SQL materialized view, index, or summary table updated in the same transaction may suffice. Do not add a message broker just to display an order list.

## 15. Projection Storage Options

| Storage | Scenario | Notes |
| --- | --- | --- |
| PostgreSQL/MySQL | Filtered queries, small joins, pagination, transactional inbox | Indexes, concurrency, upserts, schema migrations |
| Document DB | Document-shaped aggregated read data | Partial field updates, partitioning, consistency |
| Elasticsearch/OpenSearch | Full-text search, multi-field filtering | Refresh lag, mappings, reindexing, source-of-truth |
| Redis | Fast key lookups, materialized cache | Persistence/eviction/TTL unfit for all read models |
| Columnar warehouse | Large analytical aggregations | Does not replace low-latency transactional APIs |
| Stream state store | Joins/aggregations in stream processing | Checkpoints, changelogs, state restore, scaling |
| Multiple stores | Order details in RDBMS + search in index | Sync, ownership, and operational cost |

Do not pick Elasticsearch for every read model just because events exist. Benchmark workloads, latency, consistency, and team operational readiness.

## 16. Multi-Part Projection Models to Prevent Lost Updates

If Ordering, Payments, and Shipping update **the same `order_read_model` row**, prevent one event handler from overwriting fields owned by another context.

Incorrect example:

~~~text
Payment handler:
  reads entire order_read_model row
  paymentStatus = SUCCEEDED
  writes entire row back

Shipping handler:
  reads old row before seeing payment update
  shipmentStatus = IN_TRANSIT
  writes entire row back

Result: paymentStatus is overwritten back to PENDING.
~~~

Solutions:

- Partial `UPDATE` modifying only columns owned by that event.
- Optimistic locking/versioning on document updates.
- Separate tables `order_core_projection`, `payment_projection`, `shipment_projection` joined at query time.
- Event-specific reducers ensuring valid state transitions.
- Database transactions/atomic updates.

### Example Table Split

~~~sql
CREATE TABLE order_core_projection (
    order_id VARCHAR(64) PRIMARY KEY,
    customer_id VARCHAR(64) NOT NULL,
    order_status VARCHAR(32) NOT NULL,
    source_version BIGINT NOT NULL
);

CREATE TABLE payment_projection (
    payment_id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL,
    payment_status VARCHAR(32) NOT NULL,
    source_version BIGINT NOT NULL
);

CREATE TABLE shipment_projection (
    shipment_id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL,
    shipment_status VARCHAR(32) NOT NULL,
    source_version BIGINT NOT NULL
);
~~~

The Query API can join read tables inside its own read database by `orderId`. This is the **projection's read store**, not a direct join across Ordering, Payments, and Shipping private databases. If one order can have multiple payment attempts or shipments, model that cardinality rather than storing a single status.

## 17. Java/Spring: Simple Projector Architecture

A Java application can separate layers:

~~~text
Broker Listener
    -> Deserialize + validate event schema
    -> Projection Application Service
    -> Idempotency / ordering checks
    -> Transaction update read DB + inbox
    -> Commit/ack after durable update

Query Controller
    -> Authorization
    -> Read Repository
    -> DTO / pagination / freshness response
~~~

Example domain event records:

~~~java
public record OrderPlacedEvent(
    String eventId,
    String orderId,
    long aggregateVersion,
    String customerId,
    long totalAmountMinor,
    String currency
) {}

public record PaymentSucceededEvent(
    String eventId,
    String orderId,
    String paymentId,
    long paymentVersion
) {}
~~~

Records illustrate only essential fields; real projects use versioned schema serializers, metadata, and proper validation.

### Transactional Projector Pattern

~~~java
@Service
public final class OrderReadProjector {
    private final ProcessedEventRepository processed;
    private final OrderReadRepository readRepository;

    public OrderReadProjector(
        ProcessedEventRepository processed,
        OrderReadRepository readRepository
    ) {
        this.processed = processed;
        this.readRepository = readRepository;
    }

    @Transactional
    public void onOrderPlaced(OrderPlacedEvent event) {
        // insertIfAbsent must be protected by a unique constraint
        // in the same transaction as the read model update.
        if (!processed.insertIfAbsent("order-detail", event.eventId())) {
            return;
        }

        readRepository.applyOrderPlaced(
            event.orderId(),
            event.customerId(),
            event.totalAmountMinor(),
            event.currency(),
            event.aggregateVersion()
        );
    }

    @Transactional
    public void onPaymentSucceeded(PaymentSucceededEvent event) {
        if (!processed.insertIfAbsent("order-detail", event.eventId())) {
            return;
        }

        readRepository.applyPaymentSucceeded(
            event.orderId(),
            event.paymentId(),
            event.paymentVersion()
        );
    }
}
~~~

Repository interfaces and race handling are omitted for brevity. Crucially, if `PaymentSucceeded` arrives before `OrderPlaced`, `applyPaymentSucceeded` must store temporary data, upsert separately, or route to pending events—never silently drop it.

### Illustrative Kafka Listener

~~~java
@Component
class OrderEventListener {
    private final OrderReadProjector projector;

    OrderEventListener(OrderReadProjector projector) {
        this.projector = projector;
    }

    @KafkaListener(
        topics = "orders.events",
        groupId = "order-read-projector"
    )
    public void onOrderPlaced(OrderPlacedEvent event) {
        projector.onOrderPlaced(event);
        // Ack/offset commit depends on container configuration.
        // Never commit offset before the transaction completes.
    }
}
~~~

This example is structural. Real systems must configure per-topic event-type deserializers/consumers, retries, offset commits, error handlers, DLQs, and transaction boundaries. With Spring Kafka, auto/manual ack and error-handler settings govern redelivery behavior; do not copy a sample class and assume exactly-once behavior.

## 18. Strategies to Prevent Old Events from Overwriting New Events

For events of the same Order, `aggregateVersion` can be used:

~~~text
OrderPlaced(orderId=ORD-1001, version=1)
OrderConfirmed(orderId=ORD-1001, version=2)
OrderCancelled(orderId=ORD-1001, version=3)
~~~

The projector stores the applied `source_version`. A redelivered `version=2` arriving after `version=3` must not revert the status back to `CONFIRMED`.

Conceptual SQL upsert:

~~~sql
INSERT INTO order_core_projection (
    order_id, customer_id, order_status, source_version
)
VALUES ('ORD-1001', 'CUS-17', 'CONFIRMED', 2)
ON CONFLICT (order_id) DO UPDATE
SET order_status = EXCLUDED.order_status,
    source_version = EXCLUDED.source_version
WHERE order_core_projection.source_version < EXCLUDED.source_version;
~~~

Note: this protects against **stale overwrites** only when `source_version` is accurate and later events contain sufficient state to build the projection. If `version=1` carries `customerId` while `version=2` lacks it, skipping `version=1` because `version=2` arrived first can leave the field missing permanently. You may need pending-event storage, sequential handling, or enriched events carrying snapshots.

Do not confuse Ordering's source version with Payments' version; two contexts share no common counter. Track versions per `paymentId` for payment aggregates and per `shipmentId` for shipment aggregates. Composite read models must handle this independence.

## 19. Rebuilding Projections: Fixing Bugs or Changing Read Schemas

A read model is a **reconstructible** representation, though reconstructibility depends on having sufficient valid source data. Rebuilds are needed when fixing projector bugs, adding fields, or changing indexes.

### Rebuild Sources

1. **Durable full event log:** replay from the beginning if all needed events remain within retention/archive and older schemas remain decodable.
2. **Snapshots plus subsequent events:** initialize from a versioned/watermarked snapshot and apply newer events.
3. **Source backfill API/export:** pull an authoritative source snapshot, then catch up on events emitted during backfill.
4. **CDC snapshot + stream:** use synchronized snapshot-plus-changelog mechanisms when supported by the platform.

Never assume "we have Kafka so we can always replay all history." Topics have retention, compaction, and schema evolution; older events may have expired or lack fields needed by a new projection.

### Rebuilding via Projection v2

A low-disruption strategy:

~~~text
Production Query API -> Read Model v1 (serving)
                              |
                              v
Event source / snapshots -> Projector v2 -> Read Model v2
                              |
                              v
                     Validate + catch up
                              |
                              v
                    Switch Query API to v2
                              |
                              v
                    Retire v1 after rollback window
~~~

Steps:

1. Create v2 schema/storage isolated from v1.
2. Determine the replay starting point or valid snapshot watermark.
3. Run projector v2 to backfill historical data while catching up on new events.
4. Reconcile record counts, critical totals, and sample records against sources.
5. Verify lag once v2 catches up to the required watermark.
6. Use a feature flag, alias, or routing rule to cut queries over to v2 safely.
7. Monitor after cutover while retaining v1 rollback capability for a reasonable window.
8. Retire v1 only after validation and deprecation checks pass.

**Do not perform destructive in-place rebuilds on live read model v1** if doing so risks downtime or serving incomplete data to users.

## 20. Snapshots and Backfills While Sources Continue Writing

Suppose you take an Order snapshot at 10:00 and start listening to events at 10:05. During those five minutes, new orders arrived and statuses changed. Without an appropriate checkpoint/offset, the projection will miss data.

A valid approach must define the **seam** between snapshot and event stream:

- Capture the broker/CDC position before or during the snapshot using a supported algorithm.
- Read data at a consistent snapshot or record each row's version.
- Apply events from an early enough position and deduplicate via `eventId`/version.
- Ensure events occurring during the snapshot scan are never missed.
- Run reconciliation checks on remaining discrepancies.

Details depend on the database, CDC tool, and broker. **There is no universal "dump table then start Kafka from latest" recipe safe for every system.**

### Backfilling via API

If a source denies direct database access, expose a cursor/snapshot-token export API with versions. For large datasets, apply rate limits/backpressure so backfilling does not degrade live business traffic. Export contracts must specify page consistency and how to catch up on concurrent changes.

## 21. Schema Evolution of Events and Read Models

An `OrderPlaced` event initially has `totalAmountMinor`; later it adds `discountBreakdown` or `shippingAddressRef`. These changes affect:

- Producer schemas.
- Serializers/deserializers and Schema Registry if used.
- Projectors v1/v2.
- Data migrations/backfills.
- Query API DTOs and consumers.
- Sensitive data policies.

A compatible path:

1. Add optional fields or new event types per business definitions.
2. Teach projectors to understand both old and new event schemas.
3. Test against historical event fixtures.
4. Update read schemas/indexes via controlled migrations.
5. Rebuild when new fields must be populated across historical records.
6. Update Query APIs compatibly for clients where needed.

**An event with the same JSON types whose business meaning changes** still breaks semantic compatibility. Changing `amountMinor` from whole units to percentage points is unsafe even though its type stays `long`.

### Projection Versions vs. Event Versions

- Event schema version: producer-published format/semantics.
- Aggregate version: change sequence of one source aggregate.
- Projection schema version: structure of the read table.
- Projector implementation version: reducer/handler logic.
- Query API version: contract exposed to consumers.
- Broker offset: message position within a partition.
- Read model freshness watermark: applied progress across sources.

Do not collapse all of these into a single version variable.

## 22. Lag and Watermarks: What Does "Synchronized" Mean?

A read model consumes events from multiple topics and partitions. You can measure:

- **Consumer lag:** unconsumed records by offset; zero lag does not guarantee correct business processing.
- **Processing latency:** time from consumer receipt to projection DB commit.
- **End-to-end event latency:** from event occurrence or publication to projection visibility.
- **Watermark/checkpoint:** applied progress per specific partition/source.
- **Pending events:** events awaiting missing related data before application.
- **Reconciliation gap:** records where projection differs from source after checks.

An average lag of 1 second can hide a partition stuck for 2 hours. Monitor p95/p99, max age, per-partition lag, and errors by event type. For a multi-source read model, "synchronized up to 10:00" requires a sharper definition than a single timestamp.

### Tying Observability to User Experience

If a user just paid and the screen remains `PENDING` past an acceptable threshold, display "Updating payment status" with refresh/notify actions. If the UI falsely reports failure and urges paying again when the source actually succeeded, that can cause severe business harm.

## 23. Retries, DLQs, and Poison Messages

A projector encounters different failure classes:

| Error Type | Example | Handling |
| --- | --- | --- |
| Transient DB error | PostgreSQL unavailable | Bounded retry/backoff; never ack before commit |
| Transient broker error | Broker/network reset | Consumer reconnect per policy |
| Unknown schema | Unsupported new event version | Quarantine/alert, deploy compatible consumer |
| Missing business data | Payment event before Order exists | Partial state/pending event, conditional retry |
| Projection invariant violation | Two orders colliding on key | Log incident and reconcile with source |
| Duplicate | Same `eventId` redelivered | Idempotent no-op |
| Out-of-order | Older event version arrives later | Version check/buffering per semantics |
| Poison message | Event repeatedly crashes consumer | DLQ/quarantine and investigate with producer owner |

A **DLQ (dead-letter queue)** does not fix a bad message. Store safe metadata for reprocessing: `eventId`, source topic/partition/offset, `schemaId`, error class, and timestamp. Enforce PII controls, retention, and access permissions on the DLQ.

### Avoid Acking When Projection Updates Fail

If a consumer acks/commits offsets before the read-store transaction completes, a crash can skip the message and leave missing projection data. Normally ensure durable writes precede the corresponding checkpoint/ack. Even with transactional broker integrations, understand the exact scope of guarantees.

### Do Not Retry Data Errors Indefinitely

A malformed schema will not heal itself after 10,000 retries. Hot retries can block an entire partition, inflate lag, and burn CPU. Classify transient vs. permanent errors, apply bounded retries, and route failures to tracked exception handling.

## 24. Partial Data: Screen Display When a Source Is Missing

A read model does not always have to wait for every context before creating a record:

~~~json
{
  "orderId": "ORD-1001",
  "orderStatus": "ACCEPTED",
  "paymentStatus": "PENDING",
  "shipmentStatus": null,
  "dataCompleteness": {
    "ordering": "CURRENT",
    "payments": "UPDATING",
    "shipping": "NOT_APPLICABLE"
  }
}
~~~

These statuses are illustrative representations. Distinguish:

- **UNKNOWN:** unknown or not yet synchronized.
- **NOT_APPLICABLE:** does not apply to this order.
- **PENDING:** business workflow awaiting a specific step.
- **FAILED:** authoritative source confirmed failure.
- **STALE:** data exists but exceeds freshness bounds.

Never default `paymentStatus=FAILED` just because `PaymentSucceeded` has not arrived yet. Never set `shipmentStatus=DELIVERED` without a shipment event. **Absence of an event is not proof an event never occurred.**

## 25. Privacy and Authorization in Aggregated Read Models

When a projection combines data from multiple contexts, it risks concentrating PII and fields with differing access rules.

For example:

- Ordering needs `customerId`.
- Notifications may need email or delivery address.
- Payments stores transaction info and provider references.
- Shipping holds recipient address, phone number, and tracking.
- Analytics may only need anonymized/aggregated data.

If `OrderReadModel` gathers all of those fields and exposes `GET /orders/{id}`, an authorization bug carries severe impact.

### Principles

1. **Data minimization:** replicate only fields needed for queries with explicit authorization.
2. **Resource authorization:** users/tenants read only permitted orders; never check authentication alone.
3. **Role-based views:** support agents may see different fields than customers; separate DTOs/endpoints as needed.
4. **Never log secrets:** tokens, full addresses, payment credentials, or sensitive PII must not appear in arbitrary logs.
5. **Encryption:** protect data in transit and at rest per threat model.
6. **Retention and deletion:** projections must honor deletion, anonymization, or expiration rules from sources.
7. **Audit:** track who read what data for which purpose per policy.
8. **Broker ACLs:** control who consumes events; schema access does not imply payload access.
9. **Rebuilds and backups:** deleted data must not be illegally resurrected when replaying history.
10. **Projection ownership:** the team owning the read model is responsible for access controls and reacting to new source fields.

**Fast queries are never an excuse to drop authorization.** A read-only projection can still leak sensitive data.

## 26. Deleted Data and Permission Changes: Special Challenges

Suppose a user requests data deletion under policy, or an employee loses permission to view a set of orders. If the projection retains old records untouched, the UI may keep exposing data.

Design for:

- Domain events such as `CustomerAnonymized`, `AccountClosed`, `AccessRevoked` where appropriate.
- Projection handlers that delete/anonymize fields rather than merely flipping a status.
- Policies for historical event archives, backups, and replays.
- Fresh authorization lookups against the permission owner when read-model lag is unacceptable.
- Auditing of deletions, rebuilds, and data boundaries.

Deleting a row from a read database **does not automatically purge** data from brokers, logs, snapshots, or backups. Coordinate with retention and data governance policies.

## 27. When a Read Model Is Not Fresh Enough for a Command

Suppose an agent clicks "Refund" on the OrderDetail screen. The read model displays `PaymentSucceeded`. You can use the read model as a **UI hint** to enable the Refund button, but the command must go to the Payments/Refund context to verify:

- Payment is valid and not already fully refunded.
- Refund amount does not exceed remaining refundable balance.
- Actor holds refund permission under tenant/role rules.
- Provider reference exists and responds safely.
- Concurrent actions do not create duplicate refunds.
- Idempotency keys and timeout reconciliation exist.

The displayed read model may be stale. The domain source owns the final decision and returns a valid error if preconditions changed. The UI must handle conflicts instead of forcing state overrides.

## 28. Optimizing Read Models for Queries

### Pagination and Sorting

Order lists typically paginate chronologically. Offset pagination can be inefficient or unstable under concurrent inserts; cursor/keyset pagination based on `createdAt + orderId` fits large datasets better.

~~~sql
SELECT order_id, customer_id, order_status,
       payment_status, created_at
FROM order_read_model
WHERE customer_id = 'CUS-17'
  AND (created_at, order_id) < ('2026-11-11T10:00:00Z', 'ORD-1001')
ORDER BY created_at DESC, order_id DESC
LIMIT 30;
~~~

Ensure matching indexes and tie-breaking for equal timestamps. This illustrative SQL assumes PostgreSQL and properly parsed timestamp formats.

### Search Indexes

For searching by product name or tracking code, project into a search engine with dedicated documents. Account for search index refresh lag and reindexing; never use search results to verify a committed transaction.

### Aggregations

A dashboard showing "orders awaiting payment" can maintain event-driven counters. However, increment/decrement counters are highly sensitive to duplicates and missing events. You may need an `eventId` ledger or periodic recalculation from a verifiable read store.

### Snapshots and Documents

An `OrderDetail` document embedding line items, payment summary, and shipments lets APIs read in one fetch. However, concurrent updates to parts of the document require atomic partial updates or optimistic locking to avoid overwriting stale state.

## 29. Common Anti-Patterns

### Anti-Pattern 1: Projecting from Private Tables Without Contracts

A BFF reads `order_db`, `payment_db`, and `shipping_db` directly. When source teams alter schemas, queries break. Fix with formal event/CDC contracts or official APIs.

### Anti-Pattern 2: Treating a Read Model as Source of Truth

Payment Service relies on `paymentStatus` in `OrderDetailProjection` to decide charges or refunds. Projections can lag and must never serve as authority for financial invariants.

### Anti-Pattern 3: No Idempotency

Redelivering `PaymentSucceeded` doubles `paidAmount`. Use an inbox/unique `eventId` in the same transaction or an idempotent reducer.

### Anti-Pattern 4: Acking Before DB Commit

The consumer crashes after acking but before writing; the event is lost. Order commit and ack steps properly.

### Anti-Pattern 5: Handling Only Ideal Event Ordering

`PaymentSucceeded` arrives before `OrderPlaced` and gets dropped. Use partial projections, pending events, or split source views.

### Anti-Pattern 6: Using Timestamps as Total Order

Comparing timestamps across services and dropping events with smaller timestamps. Clocks and networks do not guarantee causal ordering; use per-aggregate versions and semantics.

### Anti-Pattern 7: Dumping All PII into One View for Convenience

The projection becomes an unguarded store of sensitive data. Apply data minimization and resource authorization.

### Anti-Pattern 8: Assuming Infinite Kafka Retention

A rebuild is needed, yet early events have expired. Maintain snapshots, archives/backfills, or verified retention policies.

### Anti-Pattern 9: Upgrading Projectors and Schemas In-Place on Live Views

Mid-rebuild inconsistencies serve incomplete results. Use blue/green read models or safe migrations.

### Anti-Pattern 10: No Freshness Metrics

Dashboards stay up while event ingestion has been stalled for two hours. Track lag, max event age, and checkpoints—not only HTTP 200.

### Anti-Pattern 11: Sharing Versions Across Contexts

Payment `version=5` and Order `version=5` cannot be compared directly to determine which state is "newer." Track versions separately per source.

### Anti-Pattern 12: Replaying with Unintended Side Effects

Replaying events to rebuild a search index accidentally triggers confirmation emails or charges again. Separate rebuild projectors from command/side-effect consumers or provide safe replay modes.

## 30. Designing a Read Model from Scratch

### Step 1: Pick a Concrete Query

For example, the order detail page must respond within an agreed latency bound while tolerating `shipmentStatus` lag within a defined window. Specify queries, filters, sorting, pagination, and user permissions.

### Step 2: List Fields and Authoritative Sources

Tag each field as owned by Ordering, Payments, Inventory, Shipping, or Catalog; distinguish purchase-time snapshots from current values.

### Step 3: Decide Whether a Projection Is Needed

If the screen only needs two APIs at low QPS, API Composition may be simpler. If high fan-out, repeated queries, full-text search, or read scaling is needed, a projection pays off.

### Step 4: Design Event Contracts

Each event needs business meaning, producer, payload, identity, version, privacy, and ordering assumptions. Specify reliable publishing via Outbox/CDC or equivalent.

### Step 5: Design the Read Store

Select schemas for access patterns, indexes, and TTL/retention. Do not merely clone domain tables into another database and call it an optimized read model.

### Step 6: Design the Projector

Define:
- idempotency and inbox;
- transaction boundaries;
- early/late event handling;
- per-source aggregate versions;
- offset/ack after durable commit;
- retries, DLQs, and monitoring;
- schema evolution and unknown event types.

### Step 7: Design Bootstrap and Recovery

Which replay sources suffice? If insufficient, what snapshot/backfill APIs exist? Define watermarks and catch-up strategies before production launch.

### Step 8: Design APIs and UX for Eventual Consistency

`PENDING`, `UNKNOWN`, `STALE`, and `NOT_APPLICABLE` require clear semantics. Sensitive operations must call the authoritative source for verification.

### Step 9: Add Security and Governance

Enforce user/tenant/resource permissions; avoid unnecessary PII; document projection ownership and privacy policies.

### Step 10: Operate and Measure

Monitor event age, consumer lag, projection errors, DB latency, DLQs, and reconciliation discrepancies. Define separate SLOs for freshness and query latency.

## 31. Practical Checklist

| Item | Questions to Answer |
| --- | --- |
| Query consumer | Which screen/application uses the projection? |
| Read contract | What are the API/DTO and pagination/filter/sort rules? |
| Owner | Which team owns the projector, DB, and incidents? |
| Source facts | Which context owns each field? |
| Event contract | Which events update which fields, and at what schema versions? |
| Durability | Are events retained for replay, or are snapshots/backfills needed? |
| Idempotency | How are duplicate events safely ignored? |
| Ordering | Are per-aggregate versions/sequences present? |
| Partial updates | How are events handled if they arrive before related sources? |
| Concurrency | Can multiple handlers race when writing the same document? |
| Transactions | How do the read model and inbox commit together? |
| Consumer offsets | When are acks/commits performed? |
| Retry/DLQ | How are transient and permanent failures separated? |
| Freshness | What lag is acceptable, and at what threshold do alerts fire? |
| Read-your-writes | How do users immediately see their own recent writes? |
| Authorization | Who can view each record and field? |
| PII/Retention | What data must be masked, deleted, or expired? |
| Schema evolution | How do producers, projectors, and read schemas evolve? |
| Rebuild | Can projection v2 run in parallel and cut over safely? |
| Observability | Are lag, watermarks, errors, query latency, and reconciliation tracked? |

## 32. Practical Exercises

### Exercise A: Choosing API Composition vs. Projection

An admin page displays 200 orders, each needing payment and shipping status. Currently it calls Order Service once and then Payments and Shipping for every order, generating hundreds of internal requests.

Propose a read model supporting queries by `customerId`, status, and `createdAt`; analyze trade-offs across latency, freshness, operational cost, and API contracts.

### Exercise B: Handling Duplicates

A `PaymentSucceeded` event with `eventId=evt-200` is delivered twice. The read model currently adds to the total amount on each delivery. Design an inbox table and transaction preventing a second increment.

### Exercise C: Out-of-Order

The projector receives `PaymentSucceeded` for `ORD-1001` before `OrderPlaced`. Explain why an `UPDATE` finding no row can lose data, and design one solution using partial projection, pending events, or split payment views.

### Exercise D: Historical Replay

Read model v1 had a bug dropping shipments created last week. The Kafka topic retains messages for only 3 days. Design a backfill or snapshot plan, including how to handle new events emitted during backfill.

### Exercise E: Access Control

`OrderDetailProjection` contains shipping addresses. The API checks only whether the user is logged in. Why can user `CUS-99` view `CUS-17`'s order if they know `orderId`? Add customer/tenant authorization checks and field-visibility policies.

### Exercise F: Evolving Event Schemas

`OrderPlaced` adds a `currency` field while historical messages lack it. Which assumptions must be verified before defaulting to `VND`? How should the new projector read old and new events?

### Exercise G: Projector v2

Create a new projection optimized for full-text search without taking down the existing order-detail API. Present a dual-read-model architecture, backfill, catch-up, cutover, and rollback window.

### Exercise H: Scaling Consumers

A Kafka topic has 4 partitions; the projection's consumer group runs 8 instances, yet throughput fails to scale as expected. Explain partition-assignment limits and how to evaluate DB, batch-size, serialization, and consumer-processing bottlenecks.

### Exercise I: State Machine

`OrderCancelled(version=5)` is processed before `OrderConfirmed(version=4)`. Design a condition preventing state regression while explaining the risk of missing baseline fields if checking version alone.

### Exercise J: UX During Lag

A customer completes payment successfully, yet the read model shows `paymentStatus=PENDING` for 20 seconds. Design a "confirming" UX and safe status-lookup/notification flow that prevents prompting the customer to pay twice.

## 33. Self-Check Questions

1. How does a read model differ from a write model in responsibility and data organization?
2. Does projecting from events require Event Sourcing?
3. Does CQRS always require separate databases and services?
4. When is API Composition appropriate?
5. Why is directly JOINing private databases across multiple services usually dangerous?
6. When a producer commits to DB and crashes before publishing an event, what does Outbox solve?
7. Why does Outbox not replace an idempotent consumer?
8. Should Kafka offsets be acked before or after committing the projection?
9. Should a `PaymentSucceeded` event arriving twice add money twice?
10. Why is there no default global order between Ordering and Payments topics?
11. What does per-aggregate versioning protect, and what are its limits?
12. Can `occurredAt` from two services establish absolute causal ordering?
13. Does a `200 OK` query from a read model prove it is synchronized to the latest source state?
14. Does zero consumer lag guarantee the projection has no missing or wrong data?
15. Before rebuilding, why must you check event retention and historical schemas?
16. When deleting PII from a source, why must projections and event archives also be checked?
17. When a user just created an order and the read model does not show it yet, what should the UI do?
18. Should `paymentStatus` in a projection be used to authorize a refund?
19. Why must a projection have dedicated ownership and monitoring?
20. When is a local SQL materialized view sufficient without an event broker?

## 34. Conclusion

**Dedicated read models** allow applications to query data shaped around read needs instead of constantly fanning out across Microservices or reading private databases directly. **Event-driven projections** keep read models updated from business facts published by source contexts while each context retains ownership of its data and invariants.

In return, the system must explicitly design **eventual consistency, idempotency, out-of-order handling, source versioning, replay, bootstrapping, rebuilding, freshness SLOs, security, and authorization**. A read model is a read-serving copy—not a source of truth for payment, inventory, or business mutation decisions.

The right choice is not "every query needs CQRS," but rather: identify required user experiences and freshness, evaluate fan-out/dependencies, and choose just enough read–write separation to satisfy requirements. Done well, projections reduce read-time coupling, improve scalability, and deliver stable query paths while keeping business responsibilities in the right services.
