# CQRS When Read and Write Needs Have Different Structures

> **Principle:** CQRS (Command Query Responsibility Segregation) separates the responsibility of **handling state-changing commands** from the responsibility of **querying data**. The write model is designed around invariants and business rules; the read model is designed around the shapes needed by users, reports, or clients. CQRS is worth considering when the two needs differ markedly, yet it **does not automatically require two databases, two microservices, a message broker, or event sourcing**.

This lesson belongs to the **Cross-Service Queries** area of microservices architecture. Its goal is to show how to build read views across multiple bounded contexts without breaking data ownership, triggering hundreds of synchronous calls for a single screen, or sacrificing command correctness.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish commands, queries, write models, read models, projections, and sources of truth.
2. Explain when traditional CRUD suffices and when CQRS reduces coupling or query load.
3. Distinguish code-level CQRS from CQRS using a separate read store.
4. Design an Order example: the write side protects order state, while the read side serves lists and dashboards.
5. Organize projection updates using events and a transactional outbox.
6. Handle eventual consistency, read-after-write gaps, retries, deduplication, out-of-order events, and rebuilds.
7. Identify differences among CQRS, event sourcing, database replicas, CDC, and API composition.
8. Build illustrative APIs/handlers in Java/Spring Boot and evaluate operational costs before adopting.

## 2. The Problem: Reads and Writes Have Different Goals

In an e-commerce platform, **placing an order** must uphold rules such as:
- Never confirming a canceled order.
- Accepting only valid quotes under policy.
- Never substituting estimated inventory data for formal stock reservations.
- Never processing the same payment request twice.
- Recording Order state transitions under proper transactions and versions.

Meanwhile, the **Order History** screen wants to display:
- Order ID, creation time, composite status, and locked total amount.
- Product names/images, shipping tracking, and payment status.
- Filtering by customer, status, date, plus pagination and sorting.
- A long list page that responds quickly with few round-trips.
- Data served by a projection instead of JOINing every system.

A model built to handle commands and enforce invariants typically differs in shape from a read view optimized for filtering and display.

### 2.1. Using One Model for Everything

~~~text
POST /orders ------+
GET /orders/{id} --+--> OrderEntity + ORM --> SQL database
GET /dashboard ----+
~~~

For small CRUD applications with few specialized queries, a single model is simple and effective. There is no mandatory reason to split just because a DDD talk mentions CQRS.

When screens begin requiring fields and aggregations far removed from the write aggregate, forcing one business entity across all APIs can cause:
- Bloated entities with excessive associations solely to serve UI.
- N+1 database queries or remote N+1 calls.
- Heavy queries competing with write transactions for resources.
- Every UI change dragging along domain model changes.
- Leaking JPA entities or internal schemas to consumers.
- Cross-context queries reaching directly into each other's tables.

### 2.2. Separating Under CQRS

~~~text
POST /orders
    |
    v
[Order Command Handler] -> [Order Write Model] -> [Order Write DB]
                                                     |
                                           event / outbox / CDC
                                                     |
                                                     v
                                            [Projection Builder]
                                                     |
                                                     v
                                                 [Read Store]
                                                     |
                       GET /my-orders ---------------+
                       GET /dashboard ---------------+
~~~

The write side owns business decisions; the read side answers queries per contract. Depending on need, the read store may be the same database, a SQL view/projection, a read replica, or a separate database/index.

## 3. Vocabulary and Conceptual Boundaries

### 3.1. Command

A **Command** requests an action that may mutate state, such as:
- `PlaceOrder`
- `ConfirmOrder`
- `CancelOrder`
- `ReserveStock`
- `CapturePayment`

Commands can be accepted, rejected by business rules, or yield an unknown outcome on timeout. The command handler must check business conditions within its owning context. An HTTP 200 from a proxy does not guarantee every cross-service transaction committed.

### 3.2. Query

A **Query** requests data without mutating business state, for example:
- `GetOrderDetail`
- `ListMyOrders`
- `SearchOrders`
- `GetDailySales`
- `GetShipmentOverview`

A query may write logs/metrics or update technical caches, but should never accidentally charge money, create orders, or trigger state transitions as a side effect of reading.

### 3.3. Write Model

The write model expresses rules, invariants, state machines, aggregates, and transactions. It prioritizes **consistency and correctness** of decisions. Data may be normalized to minimize conflicting writes.

### 3.4. Read Model

The read model is a shape optimized for queries: DTOs, SQL views, denormalized tables, materialized views, search indexes, caches, or dashboard projections. It is designed around access patterns, pagination, filters, and response-time targets.

**A derived read model is not the default source of truth.** If Payment owns transaction states, an `OrderView` projection has no authority to transition Payment from `PENDING` to `CAPTURED`.

### 3.5. Projection

Projection is the process of computing and updating a read view from source data, commonly via domain events, change streams, or controlled export APIs. Projectors often must handle duplicate, delayed, out-of-order events, and older schema versions.

## 4. CQRS Is Not a Fixed Topology

| Option | Components | Advantages | Trade-offs |
| --- | --- | --- | --- |
| Command/query handlers in one app | Same process, same DB | Clear responsibilities, minimal infra | Reads/writes may contend on DB |
| Dedicated SQL/DTO queries | Same DB, read-optimized queries | Reduces ORM loading and N+1 | Read store does not scale independently |
| Read replica | Write primary, read replica | Offloads read traffic | Replica lag, failover/consistency |
| Separate read projection | Write DB → events/outbox → read store | Independent read schema, indexes, scaling | Eventual consistency, consumers/rebuilds |
| Search projection | Write DB → events → search engine | Text search, ranking, filtering | Index lag, schema/index migrations |
| Analytics projection | Events/CDC → warehouse | Multi-dimensional/historical aggregations | Freshness, reconciliation, data costs |

CQRS is a **separation of responsibilities**; adding databases and brokers is a **deployment decision**. Do not let diagram templates dictate technology choices.

## 5. Running Example: Order History Screen

Customers need to view a list of orders showing locked total amount, payment status, and shipping status. Data sources span bounded contexts:

| Data | Owner | Notes |
| --- | --- | --- |
| Order ID, line items, locked total, Order status | Ordering | Transaction price snapshot must not mutate when current prices change |
| Current catalog info | Catalog | Current name/image differs from purchase-time snapshot |
| Payment captured/refunded | Payment | Payment is the authoritative source for collection status |
| Shipment dispatched/delivered | Fulfillment | Shipping status differs from Order lifecycle |
| Return request | Returns | Return rules belong to Returns |

An API composition approach:

~~~text
Browser -> BFF -> Ordering
              -> Payment
              -> Fulfillment
              -> Catalog
              -> Assemble response
~~~

For a single order, this can make sense. However, if the screen lists 100 orders and calls multiple small APIs per order, hundreds of synchronous RPCs can fire.

A read projection is another option:

~~~text
Ordering   -- OrderConfirmed --------+
Payment    -- PaymentCaptured -------+--> OrderView Projector
Fulfillment-- ShipmentDispatched ----+         |
Catalog    -- ProductPublished ------+         v
                                         OrderView DB
                                             |
                                             v
                                         GET /my-orders
~~~

The projection might store:

~~~json
{
  "orderId": "O-1001",
  "customerId": "C-77",
  "createdAt": "2026-11-11T09:00:00Z",
  "orderStatus": "CONFIRMED",
  "currency": "VND",
  "totalMinorUnits": 390000,
  "paymentStatus": "CAPTURED",
  "shippingStatus": "PACKED",
  "projectionUpdatedAt": "2026-11-11T09:00:02Z",
  "lines": [
    {
      "sku": "SKU-9",
      "productTitleAtPurchase": "Cotton T-Shirt",
      "quantity": 2,
      "unitPriceMinorUnits": 195000
    }
  ]
}
~~~

Values are illustrative. Currency contracts must specify minor units, rounding policies, and the relationship between currency and amounts.

### 5.1. Why Does Order Store a Price Snapshot?

Catalog/Pricing can change prices tomorrow. An order agreed to by the customer must reflect prices at transaction time. Never recompute historical orders in a read view using current catalog prices.

### 5.2. Why Not Record a Payment by Editing OrderView?

`OrderView` is a read projection. If an administrator wants to issue a refund, they must send `RefundPayment` to the Payment owner. Payment validates permissions and invariants, records the state, and emits an event to update views. Editing the read store to look refunded corrupts the real source of truth.

## 6. Write Side: Invariant Boundaries

A `PlaceOrder` command may flow through:

~~~text
POST /orders
     |
     v
Validate request and identity
     |
     v
PlaceOrder Command Handler
     |
     v
Order Aggregate
  - enforce state transitions
  - validate accepted quote
  - validate invariant
     |
     v
Local transaction
  - insert/update Order
  - insert outbox message
     |
     v
Return committed Order state
~~~

When a step genuinely requires confirmation from Inventory/Payment, you may need RPCs or multi-step workflows with `PENDING` states. Never treat Spring's `@Transactional` as a distributed transaction spanning HTTP calls to other services.

### 6.1. Concurrency on the Write Side

Suppose `CancelOrder` and `ConfirmOrder` arrive concurrently. Optimistic locking with versions can be used:

~~~sql
UPDATE orders
SET status = 'CONFIRMED', version = version + 1
WHERE id = 'O-1001'
  AND status = 'PENDING'
  AND version = 7;
~~~

If zero rows update, the write handler must inspect the latest state/version and return a conflict or appropriate business outcome. Never rely on a potentially lagging `OrderView` to check write preconditions.

### 6.2. Commands Named After Business Intent

Names like `PlaceOrder`/`CancelOrder` clarify rules and preconditions. A generic `UpdateOrderStatus(status)` allowing any status easily bypasses the state machine. CQRS shines when separating how we **decide** from how we **read for display**.

## 7. Query Side: Optimizing Real Queries

A customer order-list query:

~~~text
GET /my-orders?status=CONFIRMED&pageSize=20
    |
    v
OrderReadQueryHandler
    |
    v
SELECT order_id, created_at, status,
       total_minor_units, currency,
       payment_status, shipping_status
FROM order_views
WHERE customer_id = :customerId
  AND status = :status
ORDER BY created_at DESC, order_id DESC
LIMIT :limit;
~~~

An index can be designed:

~~~sql
CREATE INDEX idx_order_views_customer_status_created
ON order_views (
  customer_id,
  status,
  created_at DESC,
  order_id DESC
);
~~~

Real queries should enforce pagination, page-size limits, authorization, keyset cursors for large datasets, and execution plans verified via `EXPLAIN`/metrics.

**Do not load full JPA entities with all associations** when an endpoint only needs a list DTO. The read side can use JDBC/jOOQ/SQL projections suited to the workload while the write side uses aggregates/JPA if appropriate.

### 7.1. A Read Model Does Not Need All Data

Avoid creating an `"everything_view"` table holding every field from every context. Design focused views such as `OrderListItem`, `OrderDetailView`, and `DailySalesSummary`. More replicas and indexes increase update and cleanup costs.

## 8. Syncing Write → Read: The Dual-Write Problem

A naive design:

~~~text
1. Commit Order to Ordering DB.
2. Publish OrderConfirmed to broker.
~~~

If the DB commit succeeds and the broker publish fails, the Order exists while the read store misses the message. Publishing first and rolling back the DB afterward causes projections to show events that never committed.

### 8.1. Transactional Outbox

Write state and an outbox record within the same local transaction:

~~~sql
BEGIN;

UPDATE orders
SET status='CONFIRMED'
WHERE id='O-1001';

INSERT INTO outbox (
  event_id, aggregate_id, event_type,
  event_version, payload, created_at
) VALUES (
  'evt-1001', 'O-1001', 'OrderConfirmed', 1,
  '{"orderId":"O-1001","status":"CONFIRMED"}',
  CURRENT_TIMESTAMP
);

COMMIT;
~~~

A publisher reads the outbox, emits to the broker, and checkpoints/marks sent. If publishing succeeds but the publisher crashes before marking sent, the event may be republished. **Outbox prevents losing the intent to emit an event, but does not guarantee single delivery.**

Consumers require idempotent processing.

### 8.2. Events Are Not CRUD Row Changes

Emit `OrderConfirmed` when an Order is confirmed under Ordering's definition—not merely an `EntityUpdated` dump containing the whole JPA entity. Consumers should understand event intent and version semantics rather than coupling to internal table structures.

## 9. Idempotent Projectors and Duplicate Events

In many brokers, messages can be redelivered if a consumer finishes processing yet the ACK is lost. If a `PaymentCaptured` event is counted toward revenue twice, dashboards are wrong even while the broker works as designed.

A local-transaction pattern:

~~~text
Begin transaction in Read DB
  if processed_events contains (consumerName, eventId):
      no-op
  else:
      validate schema and state/version
      apply projection update
      insert processed_events(consumerName, eventId)
Commit
ACK broker message
~~~

The processed-event key must have a unique constraint, and projection update + marking processed must run in **the same read-side transaction**. In production, prevent race conditions via atomic insert-if-absent/unique keys rather than separate check-then-write queries.

### 9.1. Event Ordering

`OrderConfirmed` version 9 may arrive after `OrderCancelled` version 10. If the projector blindly overwrites each time, the view can show `CONFIRMED` even though the Order is `CANCELLED`.

Store `sourceVersion`/sequence in the projection:

~~~text
Incoming event v10:
  current sourceVersion = 9
  apply v10 and set sourceVersion = 10

Incoming event v9 delayed:
  current sourceVersion = 10
  reject/ignore stale update
~~~

However, if events are **deltas** (+10, -4), you cannot always drop a delayed event without losing part of the sum. Define policies ensuring complete ordered processing or rebuilds from snapshots.

Message brokers guarantee ordering only within specific scopes (e.g., partition key), not globally across all consumers during replays and retries.

## 10. Eventual Consistency: Write Confirmed, View Still Lagging

Example:

~~~text
10:00:00.000  POST /orders commits Order O-1001
10:00:00.100  Browser GET /my-orders
10:00:01.200  Read projection receives OrderPlaced
10:00:01.300  GET /my-orders includes O-1001
~~~

This 1.2-second gap is illustrative. Without UI planning, users assume their order vanished and resubmit.

### 10.1. Read-Your-Writes Strategies

**Return command results:** `POST` returns `orderId`, committed status, and immediate display fields; clients do not wait for the projection to confirm creation.

**Read directly from owner in special cases:** `GET /orders/{id}` queries the authoritative write-side API immediately after writes, while `GET /my-orders` queries the read projection.

**Version/read barrier:** the command returns `aggregateVersion`/commit marker; the query waits for the projection to reach at least that version within a bounded timeout, reporting updating status if exceeded.

**Optimistic UI/PENDING:** show "order is processing" until `CONFIRMED`; refresh afterward via polling, SSE, or WebSockets.

**Command idempotency:** retrying `PlaceOrder` with the same idempotency key must not create a duplicate order. This is a write-side responsibility, not something the read store fixes.

### 10.2. Different Stale Windows by Use Case

| Use Case | How Much Eventual Consistency Fits? |
| --- | --- |
| Marketing dashboard | Often seconds/minutes of lag if freshness timestamp is shown |
| Search index | Lag acceptable per publish/unpublish rules |
| Customer order list | Short lag acceptable if UX has a read-after-write strategy |
| Confirming available stock | Must check Inventory owner, never rely blindly on projection |
| Capture/refund decisions | Payment owner must confirm; projection serves display only |
| Financial reports | Requires watermarks, reconciliation, and period close per business rules |

Never say broadly "the read model may be eventually consistent." Specify the acceptable stale window **for each decision** a consumer makes.

## 11. CQRS Is Not Event Sourcing

These two patterns are often paired but are not synonymous.

**CQRS** separates read and write responsibilities. The write DB can store current-state tables just like a normal CRUD system.

**Event Sourcing** uses domain event history as the source of truth to reconstruct aggregate state.

~~~text
CQRS without Event Sourcing:
  Commands -> Write DB (current Order state)
                    |
                 Outbox events
                    |
                 Read projection

CQRS with Event Sourcing:
  Commands -> Event Store as source of truth
                    |
              Replay events
                    |
            Aggregate state / read projections
~~~

A system storing orders in PostgreSQL and emitting `OrderConfirmed` via an outbox **does not automatically become event sourcing**. Event sourcing carries distinct costs around event evolution, snapshots, rebuilds, audits, compliance, and migrations.

### 11.1. CDC Is Not Event Sourcing

Change Data Capture reads row/log-level database changes. It can transport outbox events or sync read stores. Yet a CDC "row updated" event is not automatically a meaningful domain event. CDC designs must address ownership, schema changes, retention, reprocessing, and privacy.

## 12. CQRS in a Modular Monolith

CQRS can begin with package organization:

~~~text
commerce/
  ordering/
    command/
      PlaceOrderHandler
      CancelOrderHandler
    query/
      FindMyOrdersHandler
      FindOrderDetailHandler
    domain/
      Order
      OrderPolicy
    infrastructure/
      OrderRepository
      OrderReadRepository
  inventory/
  pricing/
~~~

A single Spring Boot JAR can still run the entire system. Command/query handlers have clear interfaces sharing database transactions where appropriate. Without evidence of independent read scaling or slow queries, this is usually lower cost than separate event-driven projections.

CQRS **does not require extracting the query service into a separate process**, nor must a bounded context deploy separate read/write services.

## 13. Java/Spring Boot: Illustrative Command Handler

Use commands to express business intent:

~~~java
package example.ordering.application;

import java.util.List;
import java.util.UUID;

public record PlaceOrderCommand(
        UUID customerId,
        List<OrderLineInput> lines,
        String idempotencyKey) {}

public record OrderLineInput(String sku, int quantity) {}

public record PlaceOrderResult(
        UUID orderId,
        String status,
        long version) {}
~~~

Conceptual handler:

~~~java
package example.ordering.application;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlaceOrderHandler {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public PlaceOrderHandler(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public PlaceOrderResult handle(PlaceOrderCommand command) {
        // Authorization, quote validation, and idempotency must
        // follow contract rules in production code.
        var order = Order.place(
                command.customerId(), command.lines());

        orders.save(order);
        outbox.save(order.toOrderPlacedEvent());

        return new PlaceOrderResult(
                order.id(), order.status().name(), order.version());
    }
}
~~~

This example omits full definitions of `Order`, repositories, security, transaction ID generation, and quote validation. It illustrates **writing state + outbox in the same local transaction**. If Order needs Inventory/Payment, network calls are not part of that local transaction merely because of `@Transactional`.

### 13.1. Semantically Accurate Command HTTP Responses

~~~text
201 Created:
  orderId = O-1001
  status = CONFIRMED
  meaning: Order resource created and eligible for confirmation

202 Accepted:
  operationId = OP-1001
  orderStatus = PENDING
  meaning: request accepted, workflow still in progress
~~~

An Order resource can be created with status `PENDING` and return 201 if the contract defines "resource created" that way. However, never report "payment succeeded" when only enqueuing a message.

## 14. Java/Spring Boot: Query Handler

Read DTO:

~~~java
package example.ordering.query;

import java.time.Instant;
import java.util.UUID;

public record OrderListItem(
        UUID orderId,
        Instant createdAt,
        String status,
        String paymentStatus,
        String shippingStatus,
        long totalMinorUnits,
        String currency) {}
~~~

Query handler:

~~~java
package example.ordering.query;

import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class FindMyOrdersHandler {
    private final OrderReadRepository views;

    public FindMyOrdersHandler(OrderReadRepository views) {
        this.views = views;
    }

    public List<OrderListItem> handle(
            UUID authenticatedCustomerId, int requestedLimit) {
        int limit = Math.max(1, Math.min(requestedLimit, 100));
        return views.findRecentByCustomer(authenticatedCustomerId, limit);
    }
}
~~~

The query endpoint must extract `authenticatedCustomerId` from a verified security context/token rather than trusting an arbitrary client-supplied `customerId`. Denormalized read models must still enforce tenant authorization and personal data protection.

## 15. Spring Boot: Illustrative Projector

Contract event:

~~~java
package example.contracts.ordering;

import java.time.Instant;
import java.util.UUID;

public record OrderPlacedEvent(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        String status,
        long orderVersion,
        Instant occurredAt,
        int schemaVersion) {}
~~~

Read-model updater:

~~~java
package example.ordering.readmodel;

import example.contracts.ordering.OrderPlacedEvent;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPlacedProjector {
    private final ProcessedEventRepository processed;
    private final OrderViewRepository views;

    public OrderPlacedProjector(
            ProcessedEventRepository processed,
            OrderViewRepository views) {
        this.processed = processed;
        this.views = views;
    }

    @Transactional
    public void apply(OrderPlacedEvent event) {
        // insertIfAbsent relies on UNIQUE(consumer_name, event_id).
        if (!processed.insertIfAbsent("order-view", event.eventId())) {
            return;
        }

        // Implementation must prevent overwriting newer versions
        // with older or out-of-order messages.
        views.upsertIfNewer(
                event.orderId(), event.customerId(),
                event.status(), event.orderVersion());
    }
}
~~~

This is an illustrative design, not a complete consumer. To be safe:
- Dedup record and projection update must commit in the same read-DB transaction.
- Broker ACK occurs after transaction commit.
- If the process crashes before ACK, the event is redelivered; dedup skips it.
- Upsert must handle versions, event types, missing gaps, and race conditions.
- Unparseable new event versions require DLQ/alerts and recovery.
- Never send emails or charge money when replaying projections.

## 16. Read Model Schemas and Indexes

Write schema can be normalized:

~~~text
orders(order_id, customer_id, status, version, created_at)
order_lines(order_id, sku, quantity, accepted_unit_price)
order_transitions(order_id, from_state, to_state, occurred_at)
~~~

Read schema serving one screen:

~~~text
order_views(
  tenant_id,
  order_id,
  customer_id,
  created_at,
  status,
  payment_status,
  shipping_status,
  total_minor_units,
  currency,
  source_order_version,
  projection_updated_at
)
~~~

Indexes tailored to queries:

~~~sql
CREATE INDEX idx_order_views_lookup
ON order_views(
  tenant_id,
  customer_id,
  status,
  created_at DESC,
  order_id DESC
);
~~~

A read model may denormalize for fast queries, yet must exclude unauthorized data, manage lifecycle/retention, and handle stale updates. For large lists, evaluate keyset pagination, composite indexes, and actual query plans before adding new storage engines.

## 17. API Composition or Projection?

**API composition** calls owners at query time:

~~~text
Frontend -> BFF
               |-> Ordering GET Order
               |-> Payment GET Payment
               +-> Shipping GET Tracking
             -> Assemble response
~~~

Pros: fewer moving parts, relatively fresh data, sensible for a few sources and low request volume. Cons: synchronous fan-out, availability coupling, tail latency, and remote N+1 on long lists.

**CQRS projection** pre-updates read data:

~~~text
Ordering, Payment, Shipping -> Events -> Read Projector
                                         |
                                         v
                                     OrderView DB
                                         |
                                         v
                                    GET /my-orders
~~~

Pros: queries read a single properly indexed store, read scaling is easy, avoids multi-service calls per request. Cons: eventual consistency, event schema/versioning, lag, replay, dedup, rebuilds, and data privacy.

| Need | Usually Sensible Starting Point |
| --- | --- |
| View one Order needing latest state | Query owner or composition |
| View 100 Orders across sources, repeated frequently | Projection or batch API |
| Daily summary dashboard tolerating lag | Projection/materialized view |
| Update payment status | Command to Payment owner |
| Full-text search across millions of products | Search projection/index if justified |
| Small CRUD forms, fast queries | Shared DB + query DTO/indexes |

There is no rule forcing one communication model across the entire system.

## 18. Rebuilding Read Projections

A read model may need rebuilding when:
- Adding fields to the view.
- Fixing a projector bug that corrupted historical numbers.
- Migrating databases or search engines.
- Adopting a new event schema.
- Data drifts after outages or bad message handling.

Process:
1. Define v2 schema/projection without deleting live v1 prematurely.
2. Identify bootstrap sources: event history, snapshots, owner exports, or CDC.
3. Backfill in batches and record watermarks/versions.
4. Catch up on events emitted during the backfill.
5. Reconcile record counts, totals, statuses, tenant scopes, and source versions.
6. Cut read traffic over via feature flag/canary.
7. Monitor errors, stale lag, and business outcomes.
8. Retire v1 only after proving v2 accuracy and confirming no remaining consumers need v1.

### 18.1. Event Retention May Be Insufficient

If the broker retains only 7 days of events while the read store needs 3 years of history, wiping the read store and replaying the broker will **lose historical data**. Maintain snapshots/historical event storage or governed exports. Never claim a read model is rebuildable until proving recovery sources are complete.

### 18.2. Replays Must Not Trigger Side Effects

A projector replays `OrderConfirmed` to build `OrderView`; it must not re-send confirmation emails, charge cards, or reserve stock. Side-effecting business consumers require separate idempotency and processing boundaries.

## 19. Versioning Events and Query Contracts

An `OrderPlaced` v1 event lacks `currency`, while v2 includes `currency`. A v2 consumer may encounter v1 messages in broker backlogs, replays, or rolling producers. Provide adapters/fallbacks with accurate semantics—never guess currency without basis.

Similarly, a v2 `OrderConfirmed` changing meaning to "request merely received" breaks old consumers even if JSON parses cleanly. Introduce a new event type or controlled migration path instead of silently shifting business semantics.

Read APIs also carry contract versions: adding fields can remain compatible if clients ignore unknown fields, whereas changing currency units, timezones, or enum meanings requires breaking-change evaluation. CQRS does not eliminate API compatibility management.

## 20. Observability and Reconciliation

Key metrics when CQRS uses a separate read store:

- **Write command latency/error rate** and business rejection rate.
- **Query latency p50/p95/p99** and request throughput.
- **Time-based projection lag**, from event commit to view update.
- **Consumer backlog** and message processing rate.
- **Outbox records past age threshold** or publisher failures.
- **Parse errors, DLQ counts, missing-event gaps**, and deduplicated duplicates.
- **Reconciliation mismatches** between sources of truth and projections.
- **Read store CPU/IO, index cost, storage growth**, and rebuild duration.
- **Authentication/authorization failures** on the read path.

Illustrative SLOs:

~~~text
GET /my-orders p95 <= 250 ms
Projection freshness p99 <= 5 seconds
Missing event count after reconciliation = 0
Write invariants violated = 0
~~~

Numbers are illustrative, not universal CQRS thresholds. Dashboards may tolerate minute-level lag, while a screen showing a newly placed order needs a read-after-write strategy.

### 20.1. Zero Queue Lag Is Not Enough

An event dropped due to a publisher bug leaves zero broker backlog while the read store stays wrong. Monitor outbox age and reconcile against source data—not consumer lag alone.

## 21. Typical Failure Modes

**Write succeeds, read not visible yet:** use command responses, authoritative reads, version barriers, or `PENDING` states; monitor lag.

**Outbox publisher failure:** persist events durably in the outbox, retry per policy, and alert on aged backlogs.

**Event delivered twice:** deduplicate `eventId` in the same read-store transaction; never double-count metrics.

**Out-of-order events:** use `aggregateVersion`, proper partition keys, gap handling, or snapshots/rebuilds.

**Unparseable events:** schema evolution, compatibility tests, DLQs, and replay runbooks; never silently drop messages.

**Read store unavailable:** return appropriate errors or bounded fallbacks; avoid dumping all read traffic onto the write DB and harming commands.

**Corrupted projection:** reconcile, isolate bugs, and rebuild from authoritative sources. Never "hand-edit" read views and assume truth is restored.

**Cross-tenant data leak in read model:** enforce `tenant_id` and permissions on every query, protect sensitive fields, audit, and run security tests.

**Command timeout after processing:** use idempotency keys/`operationId` and status queries; a timeout does not mean the command failed.

## 22. Security and Personal Data

Projections replicate data, potentially expanding the risk surface:
- Does the read view genuinely need full names, addresses, and phone numbers?
- Is `tenant`/`merchant` scope present in schemas and every query?
- Is data encrypted in transit and at rest as required?
- When users update or request deletion of info, which projections must update?
- Could event replays restore data that should have been erased?
- Do access logs/traces accidentally capture PII?
- Who owns backups, retention, and read-store access rights?

Read-only does not mean "zero risk." Query services must uphold the same data access controls as write owners.

## 23. Controlled Adoption Roadmap

### Step 1 — Identify a Clear Query Pain Point

For example, `GET /my-orders` has high p95 due to 300 internal RPCs when rendering 100 orders. Gather traces/metrics before proposing event-driven projections.

### Step 2 — Try Simpler Solutions First

Tune SQL/indexes, query DTOs, batch APIs, bounded API composition, caching, or read replicas if appropriate. If SLOs are met, no separate read store is needed.

### Step 3 — Clarify Bounded Contexts and Data Owners

Order, Payment, and Fulfillment define distinct state meanings and mutation rights. Pick event contracts that publish business facts without leaking JPA schemas.

### Step 4 — Design the Read Model and Freshness

Store only needed fields, tenant scope, indexes, `sourceVersion`, and `updatedAt`. Document stale windows and read-after-write UX.

### Step 5 — Build Outbox and Projector

Enforce unique `eventId`, idempotency, version/order checks, retries/DLQs, schema evolution, and telemetry. Prevent projectors from executing business side effects during replays.

### Step 6 — Backfill and Reconcile

Build view v2, catch up on events emitted during backfill, compare statuses/totals/record counts with owners, and resolve mismatches.

### Step 7 — Shift Read Traffic

Use feature flags/canaries on the query endpoint. Measure latency, errors, lag, business outputs, and read/write load. Keep a capacity-safe read-path rollback plan.

### Step 8 — Decide Whether to Expand

Keep CQRS where latency, load, or independent evolution benefits outweigh operational costs. Do not roll out CQRS across every module merely because the first pilot succeeded.

## 24. Misconceptions to Avoid

**"CQRS requires two DBs."** No. Separating command/query handlers within one database is still CQRS.

**"CQRS means event sourcing."** No. The write side can store current state and emit outbox events to sync projections.

**"Using CQRS is always faster."** No. Projections, brokers, and duplication add overhead; for small CRUD apps it can be slower and more complex.

**"The read store is always synced immediately."** Not with async projections. You must design UX, freshness SLOs, and reconciliation.

**"The read model can be written directly for faster updates."** Not if it projects another authoritative source. Commands belong to the owner.

**"Kafka guarantees exactly-once for all business operations."** No. Idempotency and proper transaction boundaries remain necessary.

**"Once an event hits the broker, nothing can be lost."** Dual writes after DB commit can drop events; outbox or reliable sync is required.

**"Any incoming event can overwrite the view."** No. Out-of-order events can regress state.

**"With a read projection, owner APIs are unnecessary."** No. Business decisions and authoritative queries may still require calling owners.

**"Projections hold read-only data so they don't need authorization."** Wrong. They are copies of potentially sensitive, multi-tenant data.

## 25. Exercises and Solution Hints

### Exercise 1 — Small CRUD Application

An admin tool has 5 tables, 20 users, and simple queries. Should we introduce Kafka + MongoDB to separate reads and writes?

**Hint:** No evidence justifies it. Keep one database with query DTOs/indexes and separate handlers only as needed; do not add infrastructure purely to follow a pattern.

### Exercise 2 — Remote N+1 in Order History

A 100-order page calls Catalog, Payment, and Shipping per order, causing 300 RPCs. What options exist?

**Hint:** Try batch APIs or BFF composition first; if queries repeat heavily and short staleness is allowed, design an `OrderView` projection fed by owner events.

### Exercise 3 — POST Followed by GET Missing the Order

The command commits, yet the read view lags by 2 seconds and the customer resubmits.

**Hint:** Return `orderId`/status from `POST`, use a read-after-write path or `PENDING` UX, and enforce idempotency on `PlaceOrder`.

### Exercise 4 — Event Lost After DB Commit

Order state changed, yet the read store never updated because the broker was unavailable.

**Hint:** Transactional outbox, publisher retries, backlog monitoring, and idempotent consumers.

### Exercise 5 — Analytics Doubles Revenue

A `PaymentCaptured` event is received twice. Why, and how do you fix it?

**Hint:** At-least-once delivery/retries can duplicate messages. Record unique processed event IDs within the read-store transaction, reconcile, and ensure safe replay.

### Exercise 6 — Event Version 10 Arrives Before Version 9

The projection ends up showing the stale state. How to handle?

**Hint:** Track source version, ordering keys, gap handling, and never overwrite newer state with older events.

### Exercise 7 — Admin Edits Read Table Directly

A staff member updates `OrderView.paymentStatus` to `CAPTURED` and assumes money was collected.

**Hint:** Violates ownership. `CapturePayment` is a command to Payment; Payment verifies/commits and emits an event to update the read view.

### Exercise 8 — CQRS and Event Sourcing

The write side stores an `orders` table in PostgreSQL and emits `OrderConfirmed` via outbox to a read store. Is this event sourcing?

**Hint:** No; the source of truth remains current state in the `orders` table. It is CQRS with an event-driven projection.

### Exercise 9 — Insufficient Retention for Rebuild

The broker keeps 7 days of events; the dashboard needs 3 years of data. Can you drop the read DB and replay the topic for full recovery?

**Hint:** No. You need historical event storage, snapshots, or governed exports from owners plus catch-up.

### Exercise 10 — Multi-Tenant Permission Bug

A read projection holds orders for multiple merchants; `GET` filters by status while forgetting `tenantId`. Impact?

**Hint:** Cross-tenant data leak. The read side must enforce identity/tenant scope with security tests, audits, and retention controls.

### Exercise 11 — Read Store Lagging Long

A dashboard shows stale revenue despite HTTP 200 while consumer backlog climbs. Should it stay silent?

**Hint:** No. Display the latest data timestamp, show a lag warning past thresholds, and investigate/reconcile the backlog.

### Exercise 12 — Reserving Stock from a Projection

The read view shows 5 items left; two customers concurrently order 4 each. Can both be confirmed solely from the read view?

**Hint:** No. The Inventory write owner must execute atomic reservations and return accepted/rejected, as projections can be stale.

## 26. CQRS Evaluation Checklist

### Domain and Scope
- [ ] Reads and writes genuinely have different access patterns or models.
- [ ] Commands go to owners enforcing invariants.
- [ ] Queries produce no business side effects.
- [ ] Read views never act as unauthorized write sources.
- [ ] Compared against CRUD, query DTOs/indexes, and batching first.

### Consistency and Data
- [ ] Chose shared DB vs. separate read store based on evidence.
- [ ] Async paths define stale windows and read-your-writes strategies.
- [ ] Outbox or reliable post-commit event publishing is in place.
- [ ] Projectors are idempotent and handle out-of-order/version checks.
- [ ] Event schemas/versioning are governed.
- [ ] Backfill, replay, retention, and rebuild plans exist.
- [ ] Reconciliation against sources of truth is scheduled.

### API and Operations
- [ ] Command responses distinguish accepted from confirmed.
- [ ] Query DTOs, indexes, and pagination fit screens.
- [ ] Metrics cover projection lag, DLQs, errors, and outbox backlog.
- [ ] Query p95/p99 and write SLOs are defined.
- [ ] Incident runbooks and capacity-safe read rollbacks exist.
- [ ] Auth, tenant, and PII controls apply to every read copy.
- [ ] Benefits outweigh broker/store/operational costs.

## 27. Key Takeaways

1. **CQRS separates command and query responsibilities; it does not mandate separate databases or microservices.**
2. **The write model prioritizes invariants and correctness; the read model prioritizes query shape and read performance.**
3. **Read projections are derived data**, never replacing bounded contexts' sources of truth.
4. **Adopt event-driven read stores only when read needs genuinely diverge**, such as large aggregated lists, high fan-out, or independent read scaling.
5. **Eventual consistency must be designed and communicated explicitly**, especially for read-after-write, payment status, and inventory.
6. **Outbox, deduplication, versioning, and reconciliation** matter more than simply pushing events onto a broker.
7. **CQRS differs from event sourcing** and can live cleanly inside a modular monolith.
8. **Never neglect read-model security:** tenant isolation, PII protection, retention, and deletion still apply.
9. **Measure outcomes by latency, throughput, lag, data accuracy, and cost**, not service or database counts.
10. **Enough architecture is good architecture:** query DTOs/indexes or batch APIs may solve the problem without adding brokers and separate projections.
