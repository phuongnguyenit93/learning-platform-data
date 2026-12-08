# Designing Projections for Multi-Service Composite Screens

> **Topic:** Software Design Architecture → System Architecture → Microservices → Exercises and Scenarios.
>
> **Problem:** A screen must display aggregated information across multiple domains such as Customer, Order, Payment, Inventory, and Fulfillment. How do you deliver data quickly, queryably, and freshly enough while preserving business ownership in the source services?
>
> **Core Idea:** Design a **read model / projection** tailored to the screen's reading patterns. Source services continue owning authoritative state; the projection receives data via APIs, domain events, or managed pipelines, transforms it into an optimal read structure, and serves the UI through a query interface. A projection is derived data with explicit freshness, lineage, versioning, ownership, and rebuild procedures.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Translate composite screen requirements into use cases, fields, filters, sorting, pagination, and freshness expectations.
2. Identify the authoritative source for every field and distinguish source data, snapshots, projections, caches, and derived data.
3. Compare API composition/BFF against materialized read models, CQRS, and hybrid designs.
4. Choose projection grain and keys so each record accurately represents one business entity at a defined point in time.
5. Design data contracts and multi-service event ingestion without letting the query service write back into domain databases.
6. Handle duplicate events, out-of-order arrivals, partial updates, version gaps, tombstones, and replays.
7. Define consistency models, freshness SLOs, read-your-writes, and how to display stale or incomplete data.
8. Design schemas, indexes, query APIs, pagination, and caching aligned with real screen workloads.
9. Enforce tenant isolation, authorization, PII protection, purpose limitation, and auditing in composite read models.
10. Backfill, rebuild, reconcile, and operate projections across source schema changes, broker lag, or consumer errors.
11. Test correctness, performance, failure modes, and data quality of read models.
12. Roll out incrementally, measure effectiveness, and select designs suited to system scale.

Services, fields, SQL, JSON, and metrics in this lesson are illustrative examples. Establish exact semantics, SLAs, classification, and technologies according to your real system.

## 2. Context: One Screen Aggregating Multiple Domains

Suppose an order administration screen must display:

- Order ID, creation time, order status, and total amount.
- Customer name and permitted contact information.
- Payment status, captured amount, and refunds.
- Inventory reservation status and item count.
- Fulfillment status, carrier, and tracking reference.
- Filters by date, status, customer, tenant, and region.
- Sorting by timestamp, total amount, or last updated state.
- Pagination across thousands or millions of orders.

Data spans multiple services:

~~~text
                   Admin UI
                      │
                      ▼
               Order Summary API
                      │
        ┌─────────────┼──────────────┐
        ▼             ▼              ▼
   Customer       Payment        Fulfillment
    Service        Service         Service
        │             │              │
   Customer DB    Payment DB     Shipment DB
        ▲             ▲              ▲
        └─────────────┼──────────────┘
                      │
                 Order Service
                      │
                   Order DB
~~~

If the UI calls all five services for every table row, the screen becomes slow, triggers fan-out network storms, and couples availability to every upstream service. If a query service directly `JOIN`s upstream databases, it breaks data ownership and couples itself to internal schemas.

A dedicated read model aggregates data tailored for display:

~~~text
Customer Events ─────┐
Order Events ────────┤
Payment Events ──────┼──► Projection Processor
Inventory Events ────┤            │
Fulfillment Events ──┘            ▼
                              Read Model DB
                                   │
                                   ▼
                              Summary API
                                   │
                                   ▼
                                 Admin UI
~~~

The UI reads a contract optimized for the screen. Each source service retains authority over its own domain data.

## 3. Define the Problem Before Choosing Technology

Do not start by asking "Kafka or Redis?" Describe the exact reading requirements first.

### 3.1. Screen Use Cases

| Use Case | Required Data | Behavior |
| --- | --- | --- |
| Order list | order ID, `createdAt`, order status, total | Sort, filter, paginate |
| Order detail | order lines, customer summary, payment, shipment | Open a single order |
| Payment filters | payment state, captured amount, refund state | Filter by status |
| Delivery tracking | carrier, tracking state, last update | Show progress |
| Quick reports | totals by date/status | Aggregate |
| Customer support | permitted contact info, status history | Role-based authorization |

A list screen and a detail screen may require two distinct read models. Avoid forcing one giant projection table to serve vastly different access patterns.

### 3.2. Document Data Requirements

For every field, specify:

- Display name and business meaning.
- Authoritative source/service.
- Units, timezone, enum semantics.
- Required or nullable?
- Snapshot at creation time or live current value?
- Updated via events or API pulls?
- Target freshness.
- Who is authorized to view it?
- Filter/sort/index requirements?
- Behavior if source deletes the record or revokes access?

### 3.3. Distinguish Operational vs. Analytical Screens

Operational screens typically require lookups by ID/tenant/status, relatively fresh data, pagination, drill-downs, low latency, and user/role authorization.

Analytical dashboards typically require massive aggregations, historical joins, time windows, complex transformations, and reporting cutoffs. An OLTP read model rarely suits a warehouse; conversely, a BI warehouse should not sit on the query path for operational tasks requiring current state if freshness is insufficient.

## 4. Choosing Projection Grain

**Grain** answers: what does one row in the read model represent?

Examples:

- One row per Order.
- One row per OrderLine.
- One row per Shipment.
- One row per Order and workflow state.
- One row per Order per reporting day.

For an order list, the grain might be **one summary row per `orderId` within a tenant**.

~~~text
order_summary
  tenant_id
  order_id
  created_at
  order_status
  customer_summary
  payment_summary
  fulfillment_summary
  total_amount
  currency
  projection_version
  updated_at
~~~

Never pick grain simply because a `JOIN` is convenient. Ask:

- Does the UI need one row per Order or per Shipment?
- Can an Order have multiple payments/refunds or multiple shipments?
- Could joining child rows duplicate order rows?
- Is state history needed, or only latest state?
- Can queries by tenant, date, and status run efficiently?

### 4.1. Entities With Multiple Child Records

If one Order has 3 shipments, directly joining Order to Shipment yields 3 rows. Then `COUNT(order_id)` skews and pagination duplicates or skips orders.

You can keep one summary row per order with `shipmentCount` and `latestShipmentStatus`; store shipment details in a child table; query details via a separate endpoint; or build a separate read model if shipment tracking has its own workload.

### 4.2. Grain Must Include Time Semantics

An order summary may show current state. An invoice report may need state at period close. An order snapshot preserves prices from checkout time. Never mix current state and historical snapshots in the same field without explicit documentation.

## 5. Identifying the Authoritative Source for Every Field

A projection has no right to redefine domain truth.

| Screen Field | Authoritative Source | Projection Stores |
| --- | --- | --- |
| `orderId` | Order | ID and tenant key |
| `orderStatus` | Order | Latest applied order status |
| `createdAt` | Order | Original timestamp, normalized timezone |
| `customerDisplayName` | Customer/Profile | Display snapshot or projection |
| `customerContact` | Customer/Identity | Permitted fields only, classified |
| `paymentStatus` | Payment | Payment status per contract |
| `capturedAmount` | Payment | Amount/currency per semantics |
| `refundSummary` | Payment/Refund | Aggregate per policy |
| `reservationStatus` | Inventory | Reservation status |
| `shipmentStatus` | Fulfillment | Latest state/version |
| `trackingReference` | Fulfillment | Display-permitted reference |
| `orderTotal` | Order/Pricing snapshot | Finalized value at order time |

### 5.1. Aggregated Fields Can Have a Derived Owner

For instance, `paymentSummaryStatus` on screen might aggregate multiple payment attempts. Payment Service still owns each payment transaction; the projection processor owns the screen aggregation rule under a published contract.

### 5.2. Do Not Infer Business Status From Multiple Booleans

If the UI infers "Completed" whenever `payment=success`, `inventory=reserved`, and `shipment=created`, it breaks when an order is cancelled or awaiting refund. Domain owners should emit states with clear semantics, or aggregation rules must be formally approved and tested.

### 5.3. Record Provenance

For critical fields, keep metadata like source version, source event time, or applied version for debugging and reconciliation. Not all provenance metadata needs to be exposed in public API responses.

## 6. Two Primary Approaches: API Composition vs. Materialized Read Model

### 6.1. API Composition / BFF

A BFF or query API calls multiple owner APIs and merges responses:

~~~text
UI
 │
 ▼
Order Summary BFF
 ├──► Order API
 ├──► Customer API
 ├──► Payment API
 └──► Fulfillment API
 │
 ▼
Combined Response
~~~

Pros:
- No need to maintain derived data copies.
- Fetches fresh data directly from owners.
- Presentation logic lives close to UI/API.
- Minimal projection and rebuild pipelines.

Cons:
- Every request depends on multiple upstream services.
- Latency and tail latency compound.
- Fan-out generates high request volumes.
- Partial failures must be handled.
- Cross-source pagination, filtering, and sorting are very difficult.
- Upstream rate limits and availability directly impact UI.

Best when sources are few, traffic is moderate, data must be live, and query patterns are simple.

### 6.2. Materialized Read Model / Projection

A processor updates a read store from events or pipelines:

~~~text
Owner Services
    │ events / CDC / snapshots
    ▼
Projection Processor
    │ transform + deduplicate + version
    ▼
Read Model Store
    │ indexed query
    ▼
Summary API
    │
    ▼
UI
~~~

Pros:
- Single-store query with fast, predictable latency.
- Optimized for screen-specific access patterns.
- Minimal runtime coupling to upstream services.
- Supports efficient filtering, sorting, and pagination.
- Enables partial availability with explicit freshness contracts.

Cons:
- Eventual consistency.
- Must manage duplicates, ordering, and replays.
- Adds storage, pipelines, and observability.
- Requires backfill/rebuild and reconciliation.
- Creates additional copies of sensitive data to protect.

Best when screens are read-heavy, aggregate many sources, require flexible querying, and tolerate defined freshness bounds.

### 6.3. Hybrid

Use projections for lists and query owner APIs when opening details:

~~~text
Order List UI ──► Order Summary Read Model
Order Detail UI ──► Order Detail BFF
                       ├──► Order API
                       ├──► Payment API
                       └──► Fulfillment API
~~~

Lists tolerate a few seconds of lag; sensitive actions or final state checks query owners directly. This is often a balanced choice.

## 7. Decision Matrix

| Criterion | API Composition | Materialized Projection | Hybrid |
| --- | --- | --- | --- |
| Freshness | Live at call time | Subject to pipeline lag | Per use case |
| Runtime dependencies | Many upstreams | Primarily read store | Combined |
| Large list latency | Hard to optimize | Easy to index/optimize | Strong if split sensibly |
| Cross-domain filter/sort | Complex | Designed upfront | Partial |
| Operational overhead | BFF + upstream clients | Processor + store + replay | Both |
| Failure behavior | Partial upstream failures | Stale/lagging projection | Screen-level fallback |
| Rebuild | No projection | Required | For projection parts |
| Data copies | Fewer | More | Selective |
| Best fit | Few sources, simple queries | Read-heavy, many sources | Diverse product use cases |

No approach wins universally. Base decisions on traffic, latency budgets, freshness, data classification, and operational readiness.

## 8. Designing the Projection Architecture

Reference architecture:

~~~text
       Customer Service          Payment Service
              │                         │
        CustomerUpdated            PaymentUpdated
              │                         │
              └──────────┬──────────────┘
                         │
       Order Service     │      Fulfillment Service
              │         │              │
        OrderUpdated    │        ShipmentUpdated
              │         │              │
              └─────────┴──────────────┘
                         │
                    Event Broker
                         │
                  Projection Consumer
                         │
               ┌─────────┴─────────┐
               │                   │
          Inbox/Dedup          Projection Logic
                                   │
                                   ▼
                            Read Model DB
                                   │
                              Summary API
                                   │
                                   ▼
                                   UI
~~~

Responsibilities:

- **Producer/domain owner:** emits semantically accurate events after state changes persist durably.
- **Broker:** transports messages per delivery/retention guarantees.
- **Projection consumer:** validates schemas, deduplicates, checks versions, transforms.
- **Read model store:** holds query-optimized data.
- **Summary API:** enforces authorization, filtering, pagination, and response contracts.
- **UI:** surfaces freshness/partial states and adheres to query contracts.

The projection processor must never become a writer to Order DB, Payment DB, or Customer DB.

## 9. Choosing Events vs. CDC as the Projection Source

### 9.1. Domain Events

Examples: `OrderConfirmed`, `PaymentCaptured`, `ShipmentDispatched`. Pros: clear business semantics and loose coupling to physical schemas.

Owners publish event types/versions, aggregate IDs/versions, event IDs, occurred timestamps, correlation/causation IDs, payload fields/units, compatibility policies, and retention/replay policies.

### 9.2. CDC

CDC streams row-level changes from database logs. Useful when legacy services lack domain events or during backfill/incremental replication.

Cons:
- Row changes do not always reflect clear business facts.
- Couples to physical tables/schemas.
- Requires managing DDL changes and connector upgrades.
- Delete/tombstone and transaction-ordering semantics must be explicit.
- Risks leaking internal fields or unnecessary PII.

CDC works well as a migration bridge; avoid making raw table changes a permanent public domain contract.

### 9.3. Snapshot APIs and Batch Exports

You can load initial snapshots from owner APIs or batch exports, then stream incremental events. Always capture a snapshot watermark so you know which deltas occurred after the snapshot. Never pull snapshots and stream events independently without a join point, or changes will be missed or duplicated.

### 9.4. Choose Sources Based on Ownership

Never query another service's database directly just because it feels easier. If a service lacks needed APIs/events, collaborate with the owner to expose controlled contracts/exports, or document a time-boxed compatibility path.

## 10. Designing Event Contracts for Projections

Example event:

~~~json
{
  "eventId": "evt-10001",
  "eventType": "PaymentStatusChanged",
  "schemaVersion": 2,
  "aggregateType": "Payment",
  "aggregateId": "pay-123",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-12T03:15:00Z",
  "correlationId": "checkout-456",
  "data": {
    "orderId": "ord-789",
    "status": "CAPTURED",
    "amountMinorUnits": 250000,
    "currency": "VND"
  }
}
~~~

### 10.1. Event ID

Identifies a specific event for delivery deduplication. Never use `orderId` as `eventId`, since one order emits multiple events.

### 10.2. Aggregate ID and Version

Identifies the entity and prevents stale events from regressing projection state. Versions must increment per owner contract; projection consumers should not invent sequence numbers when source order matters.

### 10.3. Occurred Time and Applied Time

`occurredAt` records when the event happened at the source. `appliedAt` records when the projection committed it. Their difference measures freshness, accounting for clock skew.

### 10.4. Snapshot Events vs. Delta Events

- **Snapshot/full-state event:** carries complete source-owned fields to replace that portion of the projection. Simplifies versioning and rebuilds, at the cost of larger payloads.
- **Delta event:** describes only changes. Requires sequence/gap handling and accurate state transitions.

Never apply snapshot skipping logic to deltas. For example, `PaymentAmountAdjusted(+1000)` cannot be ignored merely because a later event has a higher version if totals sum all deltas.

### 10.5. Minimal Payloads

If the projection needs only a display name, avoid shipping the entire Customer profile. Minimize raw emails, phones, addresses, and sensitive fields. Use references or authorized projections where appropriate.

## 11. Designing the Read Model Schema

An order-list summary table:

~~~sql
CREATE TABLE order_summary (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    order_status VARCHAR(32) NOT NULL,
    customer_id UUID,
    customer_display_name TEXT,
    payment_status VARCHAR(32),
    captured_minor_units BIGINT,
    currency CHAR(3),
    fulfillment_status VARCHAR(32),
    latest_tracking_reference TEXT,
    item_count INTEGER,
    total_minor_units BIGINT NOT NULL,
    order_version BIGINT,
    customer_version BIGINT,
    payment_version BIGINT,
    fulfillment_version BIGINT,
    projection_updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);
~~~

Illustrative schema; choose types and fields according to your database, privacy policies, and query workloads.

### 11.1. Why Track Separate Versions per Source?

Order version 12 cannot be compared directly to Customer version 8. Each source maintains its own sequence. The projection stores `order_version`, `customer_version`, `payment_version`, and `fulfillment_version` separately.

### 11.2. Projection Metadata

You can also store:
- `last_order_event_at`
- `last_payment_event_at`
- `last_fulfillment_event_at`
- `projection_updated_at`
- `projection_schema_version`
- `source_watermark` or pipeline offset

Not all operational metadata belongs in UI responses; retain enough for troubleshooting and operations.

### 11.3. Split Child Tables When Cardinalities Differ

If an order has multiple shipments or payment attempts, create:
- `order_summary`: one row/order.
- `order_payment_summary`: one row/order or payment aggregate.
- `order_shipments`: one row/shipment.
- `order_lines`: one row/order line.

Avoid stuffing unbounded lists into JSON columns if the UI filters/sorts on elements or data grows large. JSON works well for small, bounded display snapshots.

## 12. Indexing and Query Optimization

List screens typically filter by tenant, date, and status, and sort by `createdAt`.

Examples:

~~~sql
CREATE INDEX idx_order_summary_tenant_created
ON order_summary (tenant_id, created_at DESC, order_id);

CREATE INDEX idx_order_summary_tenant_status_created
ON order_summary (tenant_id, order_status, created_at DESC, order_id);

CREATE INDEX idx_order_summary_tenant_payment_created
ON order_summary (tenant_id, payment_status, created_at DESC, order_id);
~~~

### 12.1. Index by Access Pattern

Do not index every column. Every index slows down writes, adds storage, and can throttle projection updates. Use query plans and production-like workloads to guide index selection.

### 12.2. Stable Pagination

Offset pagination is simple, but large offsets degrade performance and shifting rows between pages cause duplicates or gaps.

Keyset pagination can use `(created_at, order_id)` as a cursor:

~~~sql
SELECT order_id, created_at, order_status, total_minor_units
FROM order_summary
WHERE tenant_id = :tenant_id
  AND (created_at, order_id) < (:cursor_time, :cursor_id)
ORDER BY created_at DESC, order_id DESC
LIMIT :page_size;
~~~

Ensure matching indexes and opaque/signed cursors if clients should not tamper with cursor values.

### 12.3. Sorting by Rapidly Changing Fields

If sorting by `paymentStatus` or `fulfillmentStatus`, add supporting indexes or a specialized query model. Never sort entire result sets in application memory.

### 12.4. Filter Semantics

Specify whether `createdAt` uses UTC or tenant timezone, whether amounts are minor units or decimals, and which intermediate statuses filters include. Fast queries with wrong semantics are still bugs.

## 13. API Contract for the Screen

Example query:

~~~http
GET /admin/order-summaries?status=PAYMENT_PENDING&from=2026-11-01T00:00:00Z&limit=50
Authorization: Bearer <token>
~~~

Illustrative response:

~~~json
{
  "items": [
    {
      "orderId": "ord-789",
      "createdAt": "2026-11-12T03:15:00Z",
      "orderStatus": "PENDING",
      "customer": {
        "id": "cus-123",
        "displayName": "Nguyen Van A"
      },
      "payment": {
        "status": "AUTHORIZED",
        "capturedMinorUnits": 250000,
        "currency": "VND"
      },
      "fulfillment": {
        "status": "NOT_STARTED"
      },
      "freshness": {
        "updatedAt": "2026-11-12T03:15:04Z",
        "state": "CURRENT_WITHIN_TARGET"
      }
    }
  ],
  "nextCursor": "opaque-cursor",
  "generatedAt": "2026-11-12T03:15:05Z"
}
~~~

Illustrative response; define exact status names and semantics in your API contract.

### 13.1. The API Must Document Data Sources and Guarantees

You do not need to expose internal database/topic names, but you must publish fields and semantics, freshness expectations, null/unknown behaviors, pagination/filter/sort rules, authorization, error/partial-result behavior, and versioning/deprecation policies.

### 13.2. Do Not Return Raw Event Payloads

The UI needs a stable view model. Event schemas serve integration; query APIs serve screen consumers. Those two contracts can evolve independently.

### 13.3. Version the API Independently of the Projection Schema

You can refactor storage schemas while preserving the response contract. API versions only need bumping when public response semantics or compatibility break.

## 14. Updating Projections: Full Replacement vs. Partial Merge

### 14.1. Full Snapshot

Events include all fields owned by that source:

~~~text
OrderSnapshot v12:
  status = CONFIRMED
  total = 250000
  currency = VND
  createdAt = ...
~~~

Consumer updates the Order-owned columns of the projection. Simplifies versioning and rebuilds, though payloads are larger.

### 14.2. Partial/Delta Events

Events include only changes:

~~~text
OrderStatusChanged v13:
  previous = PENDING
  current = CONFIRMED
~~~

Payloads are small, but consumers must understand transitions, preserve existing state, and detect gaps.

### 14.3. Partial Merges Must Respect Source Ownership

A Payment event must update only payment-related columns; never overwrite `order_status` or `customer_display_name` with `null` because the payload lacked those fields.

Avoid ORM whole-entity saves built from partial events, which risk nulling out columns owned by other domains.

### 14.4. Version-Conditional Upserts

Conceptual example:

~~~sql
UPDATE order_summary
SET payment_status = :status,
    captured_minor_units = :captured_minor_units,
    payment_version = :incoming_version,
    projection_updated_at = now()
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND COALESCE(payment_version, 0) < :incoming_version;
~~~

If zero rows update, distinguish between a missing row, a duplicate/stale event, or a mismatched key. Use proper upserts/transactions and full concurrency handling.

## 15. Idempotency and Duplicate Events

Brokers can redeliver events if consumers crash after committing the read model but before acknowledging.

Projection updates must be idempotent:
- Versioned full snapshots apply only when incoming version exceeds stored version.
- Delta events require inbox/deduplication by event ID inside the same transaction as the projection update.
- Additive aggregations (e.g., summing amounts) require unique event records or idempotency keys.
- External side effects must not run inside projection handlers unnecessarily.

Illustrative inbox table:

~~~sql
CREATE TABLE projection_inbox (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Inside one local transaction:

1. Insert inbox key.
2. If duplicate, exit cleanly.
3. Validate source version.
4. Update projection.
5. Commit.
6. Ack message.

If inbox insertion and projection update are not atomic, crashes can drop events or apply them twice.

## 16. Out-of-Order Events and Version Gaps

Suppose Customer emits version 15, followed later by version 14 due to retries. Applying `v14` reverts the customer's name to an old value.

### 16.1. Latest-State Snapshots

For full snapshots, consumers only apply versions higher than the stored version.

### 16.2. Delta Events

For deltas, version 15 may depend on version 14. When gaps appear:
- Buffer/retry within bounds.
- Fetch a snapshot from the owner.
- Rebuild the missing projection portion.
- Route to a reconciliation queue.
- Alert if gaps persist too long.

### 16.3. Per-Aggregate Versioning

Never compare Order version with Payment version. Each source owns its version namespace. The projection stores versions per source/aggregate.

### 16.4. Key-Based Ordering

If the broker supports partition keys, use aggregate ID so events for the same entity route in partition order. Still retain version checks, because producer retries, multiple publishers, or consumer concurrency introduce edge cases.

## 17. Joining Data When Events Arrive Asynchronously

An Order event may arrive before its Customer event. The projection must decide whether to create a row immediately or wait for prerequisites.

### 17.1. Creating Partial Rows

Create an Order summary with Customer details pending:

~~~text
Order: present
Customer: PENDING_ENRICHMENT
Payment: UNKNOWN
Fulfillment: NOT_STARTED
~~~

The UI displays appropriate placeholders while enrichment arrives shortly after.

### 17.2. Buffering Prerequisites

If a field is mandatory for business queries, temporarily buffer events or wait for snapshots—but never block messages indefinitely if an upstream event fails to arrive.

### 17.3. Fetch on Miss

The projection processor can call the owner API for a snapshot when encountering an unknown reference. Enforce rate limits, retries, circuit breakers, and guard against fan-out storms when many events simultaneously miss prerequisites.

### 17.4. Do Not Assume Cross-Topic Arrival Order

Order, Customer, and Payment topics have no global ordering. Correlation IDs link workflows without guaranteeing cross-topic arrival order.

## 18. Aggregated Statuses and Semantics

The screen may require a combined "Processing Status" badge. Define it explicitly:

| Order | Payment | Inventory | Fulfillment | Display Summary |
| --- | --- | --- | --- | --- |
| `PENDING` | `UNKNOWN` | `UNKNOWN` | `NOT_STARTED` | Receiving order |
| `PENDING` | `AUTHORIZED` | `RESERVED` | `NOT_STARTED` | Confirming order |
| `CONFIRMED` | `CAPTURED` | `RESERVED` | `READY` | Ready to ship |
| `CONFIRMED` | `CAPTURED` | `RESERVED` | `DISPATCHED` | In transit |
| `CANCELLED` | `REFUNDED` | `RELEASED` | `NOT_STARTED` | Cancelled |
| `CONFIRMED` | `CAPTURED` | `RESERVED` | `DELIVERED` | Delivered |

Illustrative table. Actual mappings must reflect business state machines and cover exceptions such as payment captured while cancellation is pending, partial shipments, or partial refunds.

### 18.1. Avoid Bloated Combined Enums

Combining 5 status dimensions into one enum produces hundreds of combinations that break schemas and UIs. Prefer returning independent domain statuses alongside a well-governed `attentionState` or `workflowSummary`.

### 18.2. Distinguish Unknown, Pending, and Failed

- **Unknown:** projection does not yet know status, or source has not reported.
- **Pending:** business workflow is in progress.
- **Failed:** owner confirmed operation failed.
- **Stale:** projection has not received sufficiently recent updates.
- **Unavailable:** unable to reach source/failing.

Never collapse all of these into `null` or "Unknown."

### 18.3. Summary Rules Need an Owner

If Summary API computes aggregated states, one team must own the rule semantics and versioning. Never let frontend, reporting, and API compute three conflicting interpretations.

## 19. Freshness and Consistency Contracts

A projection cannot claim to be "real-time" without measurement.

Illustrative targets:

- 99% of Order events applied within 5 seconds.
- 99% of Payment events within 10 seconds.
- 99% of Shipment updates within 30 seconds.
- Critical mismatches detected within 2 minutes.
- Projection may lag at most 5 minutes before the UI displays a warning.

Select thresholds based on use cases, broker throughput, owner SLOs, and business risk.

### 19.1. Measuring Source-to-Projection Lag

Compute:

`projectionAppliedAt - sourceOccurredAt`

or use reliable commit timestamps/watermarks, accounting for clock skew, event buffering, and batch processing.

### 19.2. Per-Source Freshness

A single row might have fresh Order data alongside stale Shipment data. Expose freshness per section/source or an overall freshness state per policy.

### 19.3. Read-Your-Writes

Right after a user updates a field, the projection may not reflect it yet. Options:

- Mutation response returns the authoritative state.
- UI performs optimistic updates and reconciles afterward.
- Query API accepts a `minimumVersion`/consistency token.
- Read directly from the owner API for a short window.
- Display "updating" until the projection catches up to the expected version.

### 19.4. Never Promise Strong Consistency From Async Projections

If a user needs final payment verification before shipping, query the Payment owner or use an operation with strong consistency guarantees. Never make irreversible decisions based on a lagging projection.

## 20. Partial Failures and Degraded UI

A composite screen can stay operational during an upstream outage using previously projected data, provided the UI indicates what is stale.

Example:

~~~json
{
  "orderStatus": {
    "value": "CONFIRMED",
    "freshness": "CURRENT"
  },
  "paymentStatus": {
    "value": "CAPTURED",
    "freshness": "CURRENT"
  },
  "fulfillmentStatus": {
    "value": "DISPATCHED",
    "freshness": "STALE",
    "lastUpdatedAt": "2026-11-12T02:50:00Z"
  }
}
~~~

### 20.1. Degraded States

- Projection store healthy, event pipeline lagging: return data with freshness metadata.
- Source has never sent data: display `NOT_AVAILABLE` or `PENDING_ENRICHMENT`.
- Source deleted per policy: display anonymized or unavailable state.
- Projection API unreachable: return an appropriate error; never serve undated caches as fresh data.

### 20.2. Never Mask Partial Data

If Payment has not arrived yet, do not infer `NOT_PAID` from a `null` field. Distinguish "data not yet received" from "Payment owner confirmed unpaid."

### 20.3. Stale-While-Revalidate

Serving the latest cached/projected copy while refreshing in the background is valid if the business allows it. Responses must include update timestamps and stale indicators. Never use this for financial/inventory decisions requiring stricter freshness.

## 21. API Composition When Multiple Live Calls Are Still Needed

If using a BFF, avoid sequential calls across upstream APIs.

### 21.1. Parallel Fan-Out

Issuing independent calls concurrently within a shared deadline cuts latency versus sequential calls, while requiring bounded concurrency and request caps.

### 21.2. Deadline Budgets

If the screen has a 500 ms budget, do not grant every upstream a 500 ms timeout and sum them. Partition budgets by criticality and reserve time for serialization/response.

### 21.3. Partial Results

Classify sources as critical vs. optional. For example, Order core is required; Customer display name may fall back; shipment tracking may be omitted or shown stale.

### 21.4. N+1 Requests

Never call Payment API once per row in an order list. Use batch endpoints, bulk queries, or projections. Owner APIs can provide authorized, quota-controlled batch operations.

### 21.5. Circuit Breakers and Caching

BFFs need timeouts, bounded retries, circuit breakers, and smart caching. Caches do not replace owner truth; TTLs and invalidation need clear semantics.

## 22. Security, Tenant Isolation, and Privacy

A composite read model concentrates sensitive data from multiple domains, creating a larger blast radius than individual projections.

### 22.1. Authorization at the Query Boundary

Summary API must enforce user identity and roles, tenant scope, permissions to view Order/Payment/Customer, regional or organizational scopes, field-level restrictions, and purpose of use per policy.

Never rely on hiding UI columns for data protection. Enforce authorization server-side.

### 22.2. Tenant Keys in Every Query

In multi-tenant systems, primary keys, indexes, and queries must include tenant scope. Every lookup, cursor, cache key, and projection update must preserve tenant boundaries. Never query by `orderId` alone if IDs can be guessed or collide across tenants.

### 22.3. Field-Level Data Minimization

Support screens may need display names and masked contacts, not raw street addresses, full card data, or identity documents. Ingest only fields with explicit purpose.

### 22.4. Retention and Deletion Propagation

If Customer contact info is deleted/anonymized, the projection must process tombstones or deletion workflows and purge related caches/exports. A projection is a data copy and falls under data inventories and retention policies.

### 22.5. Auditing

Audit sensitive accesses, large exports, and administrative searches per policy. Never log raw PII/tokens or put `customerId`/`orderId` into high-cardinality metric labels.

## 23. Caching and Invalidation

Multiple layers may exist:

~~~text
UI cache
   ↓
API/CDN cache
   ↓
Read Model DB
   ↓
Projection pipeline
   ↓
Domain sources
~~~

Distinguish API response caches, query result caches, in-app object caches, materialized projections, and browser state.

### 23.1. Semantic TTLs

Order status and Payment status need shorter TTLs than static product metadata. Do not apply one uniform TTL across all fields.

### 23.2. Event-Driven Invalidation

Invalidate caches when projection versions advance. Event invalidation must be idempotent and tolerate late events; versioned cache tokens are often safer than blind key deletes.

### 23.3. Cache Keys

Include tenant, user/role scope if responses vary by permissions, filters, sorting, and cursors. Never share cached PII responses across principals with different access rights.

### 23.4. Cache Stampedes

When keys expire simultaneously, concurrent requests flood the DB. Mitigate with request coalescing, jittered TTLs, or stale-while-revalidate where policy allows.

## 24. Rebuilding and Backfilling Projections

Projections must support rebuilding when schemas change, consumer bugs corrupt data, read stores lose data, new fields are added, events need reprocessing, or sources emit historical corrections.

### 24.1. Rebuild Sources

Use domain event histories, owner bulk snapshot APIs, CDC snapshots + log streams, curated warehouse snapshots where semantics match, or snapshot + incremental events.

Never assume broker retention suffices for every rebuild. Know where authoritative history lives.

### 24.2. Snapshot + Watermark

Example process:

1. Take source snapshot at watermark `W`.
2. Load snapshot into the new projection generation.
3. Read events strictly after `W`.
4. Apply with version/ordering/idempotency checks.
5. Reconcile counts and aggregates.
6. Route read traffic to the new generation.
7. Retire the old generation after an observation window.

If the snapshot does not align consistently with `W`, changes may be missed or double-applied. Verify connector/owner snapshot guarantees.

### 24.3. Blue-Green Projections

Maintain two generations:

~~~text
Projection v1 (active) ──► Summary API
Projection v2 (building)
          │
          ├── snapshot + replay
          ├── validate
          └── cutover
~~~

Minimizes downtime during large schema rebuilds, while requiring control over storage costs, dual processing, and atomic routing cutovers.

### 24.4. Replays Must Not Trigger Side Effects

Projection consumers should update only read models. If replays also send emails, charge cards, or trigger workflows, rebuilds cause catastrophic side effects. Isolate projection processing from business side-effect handlers.

## 25. Reconciliation and Data Quality

A projection can silently drift even when consumers throw no errors—for instance, mapping `REFUNDED` to `CAPTURED`, or skipping a source event.

### 25.1. Domain-Level Checks

- Order counts/status totals match Order source.
- Payment amounts/currency totals match Payment source per semantics.
- Latest shipment states/versions match Fulfillment.
- Customer projections contain only permitted records.
- References respect tenant scoping.
- No orphaned projection rows exist outside policy.

### 25.2. Avoid Naive Byte Comparisons

Timezone normalization, decimal scaling, enum mappings, and snapshot semantics can alter surface formatting while remaining semantically valid. Reconciliation must canonicalize per contract.

### 25.3. Mismatch Workflow

1. Detect mismatch and record source keys/versions.
2. Classify as missing, duplicate, stale, mapping bug, or legitimate snapshot difference.
3. Identify the authoritative owner.
4. Rebuild/correct the projection via owner-approved paths.
5. Verify downstream queries and user-visible behavior.
6. Record audits, metrics, and root causes.

### 25.4. Reconciliation Never Writes Back to Sources

The projection team must never modify Order/Payment DBs to match read tables. If the source is wrong, the owner fixes it; if the projection is wrong, rebuild/correct the projection.

## 26. Observability and SLOs for Read Models

Essential metrics:

| Category | Metric | Purpose |
| --- | --- | --- |
| Ingestion | Events received/second | Throughput |
| Delivery | Broker lag, oldest event age | Delivery delay |
| Processing | Processing duration, error rate | Consumer health |
| Dedup | Duplicate count | Delivery behavior |
| Ordering | Version gaps/stale events dropped | Event sequence |
| Projection | Applied source version/timestamp | Freshness |
| Quality | Reconciliation mismatch count/age | Correctness |
| Query | p50/p95/p99 latency | UI performance |
| Query | Error/timeout rate | Availability |
| Database | Connections, CPU, locks, I/O | Capacity |
| Security | Denied accesses, tenant mismatches | Protection |
| Lifecycle | Rebuild duration, backlog | Recovery |

### 26.1. End-to-End Freshness SLO

Measure from source commit/event occurrence to projection application. Broker lag alone misses slow consumer processing or DB writes.

### 26.2. Query SLO

For example, p95 under 300 ms for common list filters; validate against production-like traffic, dataset sizes, and authorization checks.

### 26.3. Business SLIs

Track the percentage of screens displaying accurate summaries for eligible orders, completeness of required fields, and time from source change to screen reflection.

### 26.4. Traceability

Propagate trace/correlation metadata from source events through projection updates. Record source service, event type/version, and projection generation. Never use high-cardinality IDs as metric dimensions.

## 27. Testing Projections

### 27.1. Contract Tests

- Producer event schemas match expectations.
- Consumers decode supported versions.
- Unknown enums/nulls/optional fields handled safely.
- Unit/currency/timezone semantics preserved.
- Event types and ownership verified.

### 27.2. Projection Unit Tests

- Field-by-field mapping per source.
- Full snapshots vs. deltas.
- Summary aggregation rules.
- Null vs. unknown vs. stale.
- Duplicate/version handling.
- Tombstones/deletions.
- Multi-tenant isolation.

### 27.3. Integration Tests

- Inbox + projection update in a single transaction.
- Outbox/event ingestion.
- Broker redeliveries.
- DB upserts/concurrent updates.
- Replays/backfills.
- Generation rebuilds/cutovers.
- Query pagination/filtering/sorting.

### 27.4. Performance Tests

- Realistic datasets.
- Cardinality and data skew.
- Concurrent UI users.
- Filter combinations.
- Large tenants/noisy neighbors.
- Query plans/index selectivity.
- Event bursts and backlog catch-up.
- DB connection limits.

### 27.5. Failure Tests

- Late Customer events.
- Duplicate Payment events.
- Out-of-order Shipment events.
- Unavailable sources.
- Unavailable projection DB.
- Consumer crash between commit and ack.
- Schema incompatibilities.
- Tenant deletions.
- Rebuilds during traffic spikes.

A test asserting HTTP 200 proves nothing about projection correctness.

## 28. Designing BFF and Projections Together

A hybrid architecture might separate:

- Order Summary Projection: lists and filters.
- Order Detail BFF: fetches fresh details from owners upon opening an order.
- Owner APIs: sensitive business mutations.
- Analytics Warehouse: historical reporting.

~~~text
                         Admin UI
                            │
              ┌─────────────┴─────────────┐
              ▼                           ▼
      Order Summary API             Order Detail BFF
              │                    ┌──────┼───────┐
              ▼                    ▼      ▼       ▼
       Summary Read DB           Order  Payment Fulfillment
              ▲
              │
       Projection Processor
              ▲
              │
      Domain Events / CDC
~~~

The list avoids calling five APIs per row. When opening details, the BFF queries owner APIs in parallel within a deadline and renders partial sections if an upstream fails.

### 28.1. BFF Ownership

The BFF owns presentation composition and frontend response shapes. It does not own authoritative payment/order rules. Business rules belong with domain owners or a clearly designated service.

### 28.2. Avoid Turning the BFF Into a Distributed Monolith

If a BFF holds state-transition logic, updates domain DBs, and requires coordinated deployments with every upstream, it has overstepped composition. Keep the BFF thin on business authority and protected by contract tests.

## 29. Common Design Mistakes to Avoid

**1. Calling all services per row.** Creates N+1 requests, high latency, and rate-limit pressure.

**2. Directly `JOIN`ing service databases.** Breaks schema/data ownership and couples queries to internal implementations.

**3. One projection for every screen.** Divergent grains and query patterns bloat schemas, hurt indexing, and confuse consumers.

**4. Unclear grain.** One-to-many joins duplicate rows, breaking pagination and aggregates.

**5. Treating projections as authoritative.** Stale copies must never decide payments, inventory, or order transitions.

**6. Omitting source versions.** Older events overwrite newer state.

**7. Overwriting full rows on partial events.** Missing payload fields null out other domains' data.

**8. Skipping deduplication.** Redeliveries double-apply amounts, counts, or transitions.

**9. Undefined freshness.** UI cannot tell how stale data is, misleading users.

**10. Ambiguous nulls.** Conflating missing data, not applicable, hidden, unknown, and source errors.

**11. Ad-hoc summary status inference.** Teams compute conflicting statuses independently.

**12. Lacking rebuild paths.** Projection bugs force manual row-by-row patching.

**13. Rebuilds triggering side effects.** Event replays resend emails or re-trigger workflows.

**14. Omitting tenant scopes in caches/indexes.** Leaks cross-tenant data.

**15. Copying unnecessary PII.** Turns every projection into an expanded compliance/deletion liability.

**16. Ignoring query/index costs.** Fast projection writes lead to slow queries, or over-indexing stalls ingestion.

**17. Measuring only broker lag.** Slow consumer writes or projection transforms still delay freshness.

**18. Lacking reconciliation.** Projections drift silently for long periods.

**19. Forcing the frontend to join business logic.** Business rules duplicate across clients.

**20. Calling projections "real-time" without SLOs.** No deadline or freshness evidence exists to back the claim.

## 30. Runbook: Screen Displays Stale Status

1. Identify `orderId`, `tenant`, and stale field.
2. Check authoritative source state/version at the owner.
3. Locate corresponding source event and occurrence/commit timestamps.
4. Check outbox/publisher or CDC offsets.
5. Check broker lag, partitions, and message retention.
6. Check projection consumer errors/retries/DLQ.
7. Check inbox/dedup and applied source versions.
8. Check projection DB commits, caches, and API response caches.
9. Classify cause: undelivered event, skipped event, version gap, mapping bug, or stale cache.
10. Replay/rebuild/correct projection per runbook without touching owner data.
11. Verify UI and freshness SLO.
12. Record incident evidence, owner, and corrective actions.

## 31. Runbook: Projection Missing Partial Data

Example: Order exists, Customer summary is blank.

1. Verify Customer ID and tenant reference.
2. Check Customer source record and field-sharing permissions.
3. Check whether Customer event was emitted/published.
4. Check consumer receipt and schema version.
5. Check projection row creation/updates against source version.
6. Classify as missing, intentionally hidden, deleted, or pending enrichment.
7. Fetch snapshot via owner API within rate limits if needed.
8. Backfill/replay idempotently if events were lost.
9. Verify privacy/authorization before displaying.
10. Update partial status and freshness metadata.
11. Reconcile similar records to bound blast radius.
12. Add alerts/tests for earlier detection.

## 32. Runbook: Rebuilding a Projection

1. Identify rebuild reason and new generation/schema version.
2. Identify authoritative sources and snapshot/watermark.
3. Estimate data volume, throughput, storage, and load budgets.
4. Provision new read-model generation with target indexes.
5. Run checkpointed snapshot backfill.
6. Replay incremental events past watermark.
7. Validate counts, aggregates, versions, and samples.
8. Run shadow queries and compare response semantics.
9. Cut over API routing to the new generation per plan.
10. Monitor latency, freshness, errors, and mismatches.
11. Retain old generation during the rollback window.
12. Retire old generation per retention/security policy.

Never run a heavy rebuild concurrently with peak live traffic if DB capacity cannot absorb it; throttle or use replicas/snapshots appropriately.

## 33. Code Example: Projection Handler

Java pseudocode illustrating an Order snapshot handler:

~~~java
public final class OrderSnapshotHandler {
    private final InboxRepository inbox;
    private final OrderSummaryRepository summaries;

    public void handle(OrderSnapshotChanged event) {
        if (!inbox.tryRecord("order-summary", event.eventId())) {
            return;
        }

        summaries.applyOrderSnapshotIfNewer(
            event.tenantId(),
            event.orderId(),
            event.aggregateVersion(),
            event.orderStatus(),
            event.totalMinorUnits(),
            event.currency(),
            event.createdAt()
        );
    }
}
~~~

In real implementations, `tryRecord` and `applyOrderSnapshotIfNewer` must run in the same local transaction so inbox and projection updates are atomic. If the handler crashes pre-commit, the broker redelivers; if post-commit pre-ack, inbox deduplicates.

### 33.1. Do Not Let Order Events Overwrite Payment Fields

The Order handler updates only Order-owned fields. The Payment handler updates Payment-owned fields. Since multiple handlers update the same projection row, enforce transactional/concurrency controls to avoid lost updates.

### 33.2. Safe Partial Updates

Repositories should expose source-scoped methods like `applyPaymentSnapshotIfNewer`, rather than saving whole entities reconstructed from partial events.

### 33.3. Version Guards

Version guards must execute atomically in the database. Reading a version in application memory and then running an unguarded update races across concurrent workers.

## 34. SQL Example: Versioned Payment Section Update

Illustrative PostgreSQL implementation:

~~~sql
UPDATE order_summary
SET payment_status = :payment_status,
    captured_minor_units = :captured_minor_units,
    payment_version = :incoming_version,
    projection_updated_at = now()
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND COALESCE(payment_version, 0) < :incoming_version;
~~~

If no Order summary row exists yet, buffer the event as pending or insert a skeleton row with missing-source status. Handle concurrent upserts and foreign references per policy.

Avoid `COALESCE(version, 0)` if versions can be negative or follow different numbering; this example assumes positive version numbers.

## 35. Schema Example for Source Freshness

Update state can be tracked per source:

~~~sql
CREATE TABLE projection_source_state (
    tenant_id UUID NOT NULL,
    entity_id UUID NOT NULL,
    source_name VARCHAR(50) NOT NULL,
    source_version BIGINT,
    source_event_at TIMESTAMPTZ,
    applied_at TIMESTAMPTZ NOT NULL,
    freshness_state VARCHAR(24) NOT NULL,
    PRIMARY KEY (tenant_id, entity_id, source_name)
);
~~~

This table pinpoints which section is stale. Alternatively, use metadata columns on the main table or pipeline watermarks depending on scale. Do not introduce extra tables without matching query/operational needs.

## 36. Data Deletion and Tombstones

When orders are cancelled/deleted or customers request erasure, projections must follow domain semantics:

- `OrderCancelled` does not necessarily delete the order summary.
- `OrderDeleted` may delete the row or retain a tombstone.
- Customer profile deletion may pseudonymize display fields while preserving order history per policy.
- Searches/caches/exports may need deletion or expiration.
- Backups and event logs follow separate retention rules.

### 36.1. Tombstones

Tombstones inform consumers that an entity was deleted/anonymized, preventing older events from recreating the projection. Keep versions on tombstones so stale snapshots cannot resurrect deleted records.

### 36.2. Privacy Workflows

Deletion requests should track completion/exceptions across every downstream consumer. "Deleted in Customer DB" does not prove summary projections and caches have complied.

## 37. Security in the Query API

### 37.1. Server-Side Tenant Filtering

Never trust a `tenantId` passed freely by a client without authorization. Extract tenant scope from verified identity/auth contexts or explicitly check permissions.

### 37.2. Field-Level Visibility

One projection may store fields filtered at response serialization time based on user roles, though storing data still demands purpose/access controls. For highly sensitive fields, consider excluding them from projections altogether.

### 37.3. Exports

Bulk exports carry higher exposure risk than single-page queries. Enforce authorization, auditing, rate limits, masking, and export file retention.

### 37.4. Query Abuse

Cap page sizes, restrict expensive filter/sort combinations and leading-wildcard searches. Always use prepared statements/parameter binding; never concatenate SQL from inputs.

### 37.5. Cache Privacy

Cache keys and policies must include tenant/role/field scopes. Never serve a shared cached response across principals with differing visibility rights.

## 38. Ownership and Operations

A read model needs a clear owner even when source data originates across multiple services.

| Role | Responsibility |
| --- | --- |
| Domain producer owner | Semantics, event/API contracts, authoritative state |
| Projection owner | Transformations, schemas, freshness, rebuilds, data quality |
| Platform team | Brokers, runtimes, DB platforms, secrets/observability tooling |
| API/BFF owner | Query contracts, auth, pagination, response latency |
| Security/privacy | Classification, access policies, deletion/retention guidance |
| UI team | Rendering states, partial data, user interactions |
| On-call | Alert triage, runbooks, escalations |

One person/team must be accountable for projection outcomes and SLOs. Source teams owning raw domains does not mean nobody owns the composite read model.

### 38.1. Service Catalog

Document projection purpose and consumers, grain/keys, sources/contracts, owner/on-call, freshness SLOs, data classification/retention, rebuild procedures, dashboards/runbooks, and API version/deprecation status.

### 38.2. Change Management

When a producer changes schemas, identify affected projection consumers beforehand. Contract tests and dependency catalogs catch breaking changes prior to deployment.

## 39. Phased Implementation Plan

### Phase 1 — Discovery

- List screens and use cases.
- Specify fields, filters, sorting, and pagination.
- Document source owners and semantics.
- Measure traffic, latency, and freshness requirements.
- Classify sensitive data.

### Phase 2 — Design

- Choose API composition, projection, or hybrid.
- Lock grain, keys, and schemas.
- Define contracts/events.
- Set consistency/freshness SLOs.
- Design authorization and retention.
- Record ADRs and ownership.

### Phase 3 — Build

- Implement processor, inbox/dedup, and version guards.
- Create read-model schemas/indexes.
- Build query APIs and pagination.
- Add observability and reconciliation.
- Write tests.

### Phase 4 — Backfill and Shadow

- Capture snapshots and watermarks.
- Backfill historical records.
- Stream incremental events.
- Compare query outputs against sources or API composition.
- Verify performance and data quality.
- Never let shadow runs perform authoritative writes.

### Phase 5 — Cutover

- Enable canary users/tenants or routes.
- Monitor SLOs, freshness, and mismatches.
- Roll out UI behind feature flags.
- Maintain explicit fallbacks if projections lag or misbehave.
- Expand traffic once exit criteria pass.

### Phase 6 — Operate

- Monitor lag and data quality.
- Run periodic reconciliation.
- Test rebuilds/restores.
- Review privacy/retention compliance.
- Keep catalogs and contracts updated.

## 40. Example Acceptance Criteria

Thresholds below are illustrative; teams must establish real baselines and targets:

| Criterion | Example Target |
| --- | --- |
| Query latency | p95 under 300 ms for common filters |
| API availability | Matches admin screen SLO |
| Order freshness | 99% updates under 5 seconds |
| Payment freshness | 99% updates under 10 seconds |
| Missing required fields | Below owner-approved threshold |
| Tenant isolation | Zero cross-tenant results in security tests |
| Duplicate events | Zero business-result alteration |
| Out-of-order events | Zero projection version regressions |
| Rebuilds | Complete within defined RTO |
| Reconciliation | Critical mismatches detected and resolved within deadline |
| Privacy | Deletion/retention tests pass |
| Pagination | No duplicate/missing rows under cursor contract |

Do not accept merely because "the screen renders data." Prove data correctness, security, freshness, recovery, and performance.

## 41. Scenario Exercises

### Exercise A — Choosing API Composition vs. Projection

An admin list shows 100 orders/page from Order, Customer, Payment, and Shipment. Each page load currently triggers 401 requests.

**Question:** Which option fits best?

**Guidance:** A list projection or batch APIs eliminate N+1 requests. If read-heavy and bounded freshness is acceptable, a materialized view works well. Detail screens can use a BFF calling owners.

### Exercise B — One Order With Multiple Shipments

Joining orders to shipments produces 3 rows for one order and breaks pagination with duplicates.

**Question:** How do you fix the grain?

**Guidance:** Keep one summary row per order with latest shipment/count; use a child table or detail endpoint for individual shipments. Never paginate over an ungrouped one-to-many join.

### Exercise C — Late Payment Event

Order projection is fresh, while `paymentStatus` is 20 minutes stale.

**Question:** Should it display `FAILED`?

**Guidance:** No. Display stale/unknown with timestamp; investigate lag/consumers/DLQ. Never infer state from missing events.

### Exercise D — Regressing Event Version

Projection already applied Payment version 12, then receives version 11.

**Question:** How should this be handled?

**Guidance:** For snapshots, ignore older versions; for deltas, resolve sequence gaps/replays per contract. Track versions per Payment aggregate, never comparing against Order versions.

### Exercise E — Customer Deleted

Customer source emits a deletion event; order history must be retained per policy.

**Question:** Should the projection delete the entire order summary?

**Guidance:** Not automatically. Handle customer fields per privacy/retention policies, retain order state if legally/operationally required, tombstone, and audit downstream.

### Exercise F — Wrong Amount in Read Model

Payment source stores amounts in minor units; projection interprets them as major decimal units.

**Question:** Which checks catch this?

**Guidance:** Explicit unit/currency/precision contracts, data quality aggregates, and reconciliation. Never compare raw numbers without unit semantics.

### Exercise G — Projection Rebuild Resends Emails

Consumer shares a handler with the notification workflow. Replaying 2 months of events re-sends emails.

**Question:** What went wrong?

**Guidance:** Separate pure projection logic from side-effect handlers. Rebuilds must be idempotent and never trigger business actions.

### Exercise H — Cache Leaks Cross-Tenant Data

Two tenants share identical filters/query strings, and the response cache lacks tenant scoping.

**Question:** How do you fix it?

**Guidance:** Enforce tenant authorization in the API, include tenant scope in cache keys, add cross-tenant security tests, and audit.

### Exercise I — Projection API Too Stale

The UI needs to confirm Payment is captured before allowing shipment release.

**Question:** Should it rely on the summary projection?

**Guidance:** Never rely on a stale projection for authoritative decisions. Call the Payment/Order owner per contract or execute a workflow command confirming state.

### Exercise J — Source Lacks Events

Legacy Customer Service has only a DB and nightly exports.

**Question:** Can you still build a projection?

**Guidance:** Yes, via owner-approved snapshots/batches/CDC with watermarks; document freshness expectations, plan future event migration, and avoid uncontrolled direct schema queries.

### Exercise K — Bloated Summary Enum

The UI wants one `status` field combining Order, Payment, Inventory, and Shipment.

**Question:** Should you enumerate every combination?

**Guidance:** Usually no. Keep per-domain statuses alongside a single well-owned summary rule; clearly represent `unknown`/`stale`/`pending`.

### Exercise L — Projection and Source Both Write

Projection service directly updates Order DB when it detects a mismatch.

**Question:** Why is this dangerous?

**Guidance:** Breaks data ownership and bypasses state machines/audits. Projection owners fix projections; source owners fix authoritative data via commands/APIs.

## 42. Read Model Design Checklist

### Screen Needs

- [ ] Use cases, fields, filters, sorting, and pagination listed.
- [ ] Row grain explicitly defined.
- [ ] One-to-many relationships deliberately handled.
- [ ] Operational vs. analytical needs distinguished.
- [ ] Freshness and latency expectations locked.

### Ownership and Data Contracts

- [ ] Authoritative source identified per field.
- [ ] Current state, snapshots, and projections distinguished.
- [ ] Event/API contracts versioned with clear semantics.
- [ ] Amount, currency, timezone, null, and enum rules defined.
- [ ] Source versions/watermarks persisted adequately.
- [ ] Projection has an owner and data lineage.

### Ingestion and Correctness

- [ ] Outbox/CDC/batch guarantees understood.
- [ ] Inbox/dedup and idempotency enforced.
- [ ] Ordering/version gap handling designed.
- [ ] Partial updates never overwrite other sources' fields.
- [ ] Tombstone/deletion handling implemented.
- [ ] Reconciliation and correction workflows defined.
- [ ] Rebuilds/backfills have checkpoints and watermarks.

### Query and UI

- [ ] Indexes align with query access patterns.
- [ ] Pagination is stable.
- [ ] API enforces auth, tenant scope, and limits.
- [ ] Partial/stale/unknown states clearly rendered.
- [ ] Cache keys and TTLs fit semantics.
- [ ] Sensitive fields minimized.

### Operations

- [ ] Freshness, query SLOs, and business SLIs defined.
- [ ] Broker lag, retries, DLQs, and applied versions monitored.
- [ ] Database capacity/locks/connections tracked.
- [ ] Traces/correlation propagated through projections.
- [ ] Runbooks cover stale/missing/rebuild scenarios.
- [ ] Backup/restore and retention configured.
- [ ] Security/access reviews and deletion propagation verified.

## 43. Architecture Review Questions

1. Which decisions does the screen support, and who uses it?
2. What entity/grain does each row represent?
3. What is the authoritative source for every field?
4. Which fields are historical snapshots rather than current state?
5. Would API composition trigger fan-out/N+1 issues?
6. Is a materialized projection truly warranted, and what query benefit does it bring?
7. Do source events provide sufficient semantics and versions?
8. Which watermark connects snapshot/backfill to incremental streams?
9. How are duplicates, out-of-order arrivals, and partial updates handled?
10. What are the per-source and overall freshness SLOs?
11. Do users need read-your-writes or live Payment state?
12. How are partial failures represented?
13. Where does the query API enforce tenant/role/field authorization?
14. Which PII is copied, and how are retention and deletion enforced?
15. Can the projection rebuild without triggering side effects?
16. Which business invariants does reconciliation verify?
17. Who is on-call and accountable for data quality?
18. How are query performance and pipeline lag measured in production?

## 44. Summary

A composite screen spanning multiple services requires a read model shaped around **the questions users need answered**, not a verbatim clone of every upstream database. API composition fits when sources are few, live data is needed, and queries are simple. Materialized projections fit read-heavy screens aggregating many domains that need fast queries and stable filtering/sorting/pagination. Hybrid architectures combine list projections with owner APIs for details or sensitive decisions.

A reliable read model requires:

1. **Clear grain and semantics:** knowing what each row represents and where every field comes from.
2. **Proper ownership:** domain services retain authoritative state; projections own only derived data and published presentation rules.
3. **Safe ingestion:** contracts, versions, idempotency, ordering, and snapshots/watermarks.
4. **Bounded consistency:** freshness SLOs, stale/unknown states, read-your-writes, and reconciliation.
5. **Optimized queries:** schemas/indexes, pagination, caching, and tenant-scoped authorization.
6. **Operability:** observability, rebuilds, backfills, deletions, runbooks, and explicit ownership.

Never let frontends join raw services ad-hoc or turn projections into a second source of truth. Build a stable read contract tailored to the use case, transparent about freshness, and rebuildable from authoritative sources. That way, screens deliver fast, consistent experiences within committed business guarantees while microservices preserve clean data ownership.