# CQRS and Event Sourcing as Optional Complements Based on Need

## 1. Purpose and Context

An application typically serves two distinct types of workloads. The write path protects business rules, validates state, and handles contention; the read path requires fast queries, multi-dimensional filtering, and shapes tailored to UI screens. A normalized relational model can excel at transactions yet prove awkward for every query pattern. Conversely, a document optimized for search is not necessarily suited for enforcing transactions and invariants.

**CQRS (Command Query Responsibility Segregation)** separates the responsibility for handling state-changing commands from serving queries. **Event Sourcing** stores change history as immutable events so state can be reconstructed by applying them in valid order.

These two ideas can be combined, though they do not have to be used together:

- CQRS can operate over a single relational database with distinct command and query models inside one application.
- Event Sourcing can exist without separate read databases or dedicated query services.
- Both can be combined when full business history, multiple read models, and data reconstruction are required.
- Neither needs to be used if CRUD with a relational database already meets requirements well.

This lesson belongs to the **Architectural Relationships** group. The goal is to treat these as architectural options with specific benefits, costs, and applicability conditions—not defaults for every microservice.

After this lesson, you will be able to:

1. Distinguish Command, Query, CQRS, Event Sourcing, Domain Event, and Event Log.
2. Design a write model protecting invariants and read models optimized for queries.
3. Understand eventual consistency, projection lag, and read-your-writes.
4. Distinguish an event store from a message broker, transactional outbox, and audit log.
5. Design aggregate streams, event identity, sequencing, concurrency, and idempotency.
6. Build projections, snapshots, replay mechanisms, and handle schema evolution.
7. Identify data, privacy, operational, and disaster recovery risks.
8. Choose CQRS alone, Event Sourcing alone, both combined, or traditional CRUD.
9. Plan an incremental migration rather than a full system rewrite.

The running example is an e-commerce platform covering Order, Payment, Inventory, Search, and Reporting. Java, SQL, JSON, and broker snippets are illustrative and should be adapted to real domains and technologies.

## 2. Two Types of Demand: Writes and Reads

A write request expresses intent to change state:

- Create an order.
- Cancel an order.
- Confirm payment.
- Reserve stock.
- Change a shipping address.

A read request retrieves information without mutating state:

- Look up orders by customer.
- View monthly revenue totals.
- Filter orders by status, region, and date.
- View an inventory dashboard.
- Search products by keyword.

In simple CRUD, the same model and database handle both. This makes sense when scale and complexity are moderate. As read demands grow, normalized tables may require heavy joins, indexes, and complex queries. As write demands grow, adding dashboard-specific fields can bloat transactional models and introduce coupling.

CQRS draws a sharper boundary:

~~~text
Command side                         Query side
------------                         ----------
CreateOrder                          SearchOrders
CancelOrder                          GetOrderSummary
CapturePayment                       GetRevenueByDay
ReserveInventory                     ListAvailableStock
Validate invariants                  Optimize read shape
Update write state                   Serve read models
~~~

Commands and Queries are not merely different endpoints. They have **distinct purposes, data models, and processing rules**.

## 3. What Is CQRS?

CQRS separates the command execution model from the query serving model.

### 3.1. Command

A command expresses an intent to change state:

~~~json
{
  "commandId": "cmd-1042",
  "type": "CancelOrder",
  "orderId": "ord-9001",
  "reason": "CUSTOMER_REQUEST",
  "expectedVersion": 7
}
~~~

A command typically has a clear business objective; it can be rejected due to invariants or current state; it may require authorization and optimistic concurrency; on success, it updates state and may emit domain events. A command is not yet an event that has occurred.

For instance, `CancelOrder` is a request. Only after the domain verifies the order can be cancelled does the system emit `OrderCancelled`.

### 3.2. Query

A query requests data without altering domain state:

~~~json
{
  "type": "SearchOrders",
  "customerId": "customer-17",
  "status": ["PAID", "FULFILLING"],
  "page": 1,
  "pageSize": 20
}
~~~

Queries may read from projections, use denormalized documents, return aggregated data, caches, or search indexes, and optimize independently for latency, pagination, and filtering. Queries may record cache metrics, though they must never modify business facts.

### 3.3. CQRS Does Not Imply Microservices

CQRS can be applied inside a monolith:

~~~text
Application
  ├─ Command handlers
  ├─ Domain model
  ├─ Query handlers
  └─ One relational database
~~~

Or split across deployments:

~~~text
Command API -> Write model -> Database
Query API   -> Read model  -> Search/SQL/Cache
~~~

Splitting deployments adds network, consistency, and operational overhead. Do not create two separate services just to claim the system uses CQRS.

## 4. Write Models Protect Invariants

The write model must enforce critical domain rules. For Order:

- Do not pay for a cancelled order.
- Do not complete an order unless inventory has been reserved.
- Do not cancel after shipment, except through a separate return flow.
- Do not change currency after capturing funds.
- Do not apply the same logical payment capture twice.

These rules must live inside the authoritative domain model and transaction boundary, never relying on a potentially lagging read model.

Pseudocode example:

~~~java
public Order cancel(CancelReason reason, long expectedVersion) {
    if (version != expectedVersion) {
        throw new ConcurrentModificationException();
    }
    if (status == OrderStatus.SHIPPED ||
        status == OrderStatus.CANCELLED) {
        throw new InvalidOrderTransitionException(status);
    }

    status = OrderStatus.CANCELLED;
    version++;
    return this;
}
~~~

This is illustrative. Production requires explicit transactions, authorization, idempotency keys, auditing, and side-effect handling. A read model showing a Cancel button does not guarantee the command will succeed; the write model must still check authoritative state.

## 5. Read Models Optimized per Access Pattern

An Order domain model might be normalized into `orders`, `order_items`, `payments`, `shipments`, `customers`, and `addresses`. Yet an order history screen may need a single combined document:

~~~json
{
  "orderId": "ord-9001",
  "customerName": "Example Customer",
  "createdAt": "2026-11-12T09:30:00Z",
  "status": "FULFILLING",
  "total": {
    "amountMinor": 1250000,
    "currency": "VND"
  },
  "itemCount": 3,
  "paymentStatus": "CAPTURED",
  "shipmentStatus": "PACKING"
}
~~~

Read models can reside in PostgreSQL views, Elasticsearch/OpenSearch, Redis, document databases, or data warehouses. One domain may feed multiple projections: customer order history, operations dashboard, daily finance revenue, search index, and inventory availability.

Each projection needs an owner, schema, rebuild strategy, and freshness target. Avoid forcing one read model to satisfy every query.

### 5.1. Denormalization Carries an Update Obligation

Read models may duplicate customer display names or payment statuses for fast queries. When sources change, projections must update. Define which events update which fields, how late events are handled, whether historical values at order time are preserved, the rebuild source, and acceptable staleness.

## 6. Basic CQRS Flow

~~~mermaid
flowchart LR
    U[Client] --> C[Command API]
    C --> H[Command Handler]
    H --> D[Domain Model]
    D --> W[(Write Store)]
    W --> E[Outbox / Domain Events]
    E --> P[Projection Handler]
    P --> R[(Read Store)]
    U --> Q[Query API]
    Q --> R
~~~

Sequence:

1. Client sends a command.
2. Command handler validates and invokes domain logic.
3. Write store commits state.
4. Events are reliably published after commit.
5. Projection handler updates the read store.
6. Query API reads from the read store.

Event emission and projection updates can be asynchronous. A command response does not necessarily mean the read model has updated.

### 6.1. CQRS with the Same Database

~~~text
Command handler -> normalized write tables
Query handler   -> read-optimized views/materialized views
~~~

This is valid CQRS when command and query models separate responsibilities. It lowers consistency overhead compared to two datastores, though locking, view refreshes, and workload contention can still occur.

### 6.2. CQRS with Two Datastores

When read and write workloads diverge significantly, use a write store for transactions, constraints, and aggregate state, and a read store for search, denormalized documents, and reporting. Events/outboxes propagate changes while projection consumers sync read models.

The benefit is independent optimization; costs include eventual consistency, duplicated data, replays, and operational overhead.

## 7. Eventual Consistency and User Experience

If a command commits at 10:00:00 and the projection processes at 10:00:02, queries during those two seconds may return stale data.

This is **eventual consistency**: assuming no further updates and healthy pipelines, read models eventually converge to the source. Not every use case tolerates the same delay.

| Use Case | Typical Consistency Needed |
|---|---|
| Revenue dashboard | Seconds/minutes delay acceptable |
| Product search | Small propagation delay acceptable |
| Viewing order immediately after creation | Read-your-writes or command response |
| Checking balance to authorize payment | Authoritative source |
| Stock check to prevent oversell | Command verifies authoritative source |
| Daily analytics | Eventual with watermarks |
| Fraud/risk status | Per policy and risk tolerance |

### 7.1. Read-Your-Writes

After placing an order, users expect to see it immediately. Options include returning a summary in the command response, querying the write store on the immediate follow-up request, returning a version/position token and waiting until the projection catches up, using session affinity/read-your-writes tokens, or displaying a time-bounded "syncing" state.

Avoid routing every query to the write database, as that forfeits read scaling and reintroduces coupling.

### 7.2. Projection Lag Must Be Measured

Track source event position, last applied position, oldest unapplied event age, processing errors, time from command commit to read visibility, backlog/throughput, and rebuild progress. When queries return stale data, distinguish normal lag, failing consumers, quarantined events, and lost source events.

## 8. CQRS Does Not Require Event Sourcing

Write state can live in a relational database with events published via an outbox:

~~~text
Command
  -> SQL transaction updates orders
  -> insert outbox row
  -> commit
  -> publisher sends OrderUpdated
  -> read projector updates search document
~~~

The write database remains the source of truth. Events merely signal changes to synchronize projections. This pattern provides many CQRS benefits without managing an event store as the primary database. It suits cases needing multiple read models without reconstructing all historical states from scratch.

## 9. What Is Event Sourcing?

Event Sourcing stores the **sequence of occurred events** as the source of truth for an aggregate. Current state is computed by applying events in valid order.

~~~text
OrderCreated
ItemAdded
PaymentAuthorized
InventoryReserved
OrderCompleted
~~~

Instead of storing only the current row:

~~~json
{
  "orderId": "ord-9001",
  "status": "COMPLETED",
  "totalMinor": 1250000
}
~~~

an event-sourced model stores business-meaningful history:

~~~json
[
  {"type": "OrderCreated", "sequence": 1, "items": 3},
  {"type": "PaymentAuthorized", "sequence": 2, "paymentIntent": "pay-100"},
  {"type": "InventoryReserved", "sequence": 3, "reservation": "res-77"},
  {"type": "OrderCompleted", "sequence": 4}
]
~~~

This is a simplified illustration; real events need domain-appropriate metadata, versions, identities, and payloads.

### 9.1. Events Describe Facts

Distinguish:

- Command: `CapturePayment` — request to capture funds.
- Event: `PaymentCaptured` — confirmation that funds were captured.
- Query: `GetPaymentStatus` — status lookup.
- Projection: Payment Summary — derived view of data.

Events should be emitted once what they describe has actually happened per contract. Never name an unconfirmed command as a success event.

### 9.2. Immutable Events

Normally, historical events are not edited directly. When business corrections are needed, append correction/compensation events with provenance. This preserves auditability and state explainability over time.

Immutability does not mean keeping PII indefinitely. Retention, deletion, encryption, and crypto-erasure must be designed into the event store.

## 10. Event Store vs. Message Broker

| Component | Role | Typical Capabilities Needed |
|---|---|---|
| Event Store | Stores historical streams per aggregate | Append, read stream, version/concurrency, snapshots |
| Message Broker | Distributes messages to consumers | Topics/queues, partitions, consumer groups, retention |
| Transactional Outbox | Writes events within DB transactions | Ensures state and publication stay atomic |
| Audit Log | Records actions/actors for compliance | Integrity, access control, retention |
| CDC Log | Reflects DB transaction changes | LSN/offset, schema mapping, snapshots |

A Kafka topic with 7-day retention is not automatically a 7-year business-history event store. Compaction may keep only the latest record per key while losing prior transitions. Dedicated event stores support stream reads and per-aggregate optimistic concurrency.

If using a broker as event history, verify retention, compaction, ordering, archiving, replay semantics, schema compatibility, and backup/restore.

## 11. Aggregate Streams and Consistency Boundaries

In Event Sourcing, an aggregate is typically the unit with its own invariants and stream.

~~~text
orders/ord-9001:
  version 1 OrderCreated
  version 2 ItemAdded
  version 3 PaymentAuthorized
  version 4 InventoryReserved
  version 5 OrderCompleted
~~~

A command loads the stream (or snapshot + subsequent events), reconstructs state, validates invariants, and appends new events at the expected version.

### 11.1. Aggregates Should Not Be Too Large

Oversized aggregates serialize every change on a single stream, causing contention. Undersized aggregates force invariants across multiple streams, making transactional consistency hard to guarantee. Choose boundaries by consistency needs and ownership; do not merge Order, Customer, Payment, and Inventory into one aggregate just because they participate in checkout.

### 11.2. Cross-Aggregate Workflows

Checkout spans Order, Payment, and Inventory. Typically, no global event-store transaction covers all of them. Use a saga or process manager:

~~~mermaid
flowchart TD
    A[OrderCreated] --> B[Request Payment Authorization]
    B --> C{Payment authorized?}
    C -->|Yes| D[Request Inventory Reservation]
    C -->|No| E[OrderPaymentFailed]
    D --> F{Inventory reserved?}
    F -->|Yes| G[OrderReady]
    F -->|No| H[Request Payment Void]
    H --> I[OrderCompensated]
~~~

Each domain owns its own stream. The process manager tracks correlation and issues commands to the next step. Compensation is a new business action, not deleting prior events.

## 12. Concurrency and Optimistic Locking

Two commands might load an aggregate at version 10 and both attempt to append version 11. Only one should succeed.

~~~text
append(
  stream = "orders/ord-9001",
  expectedVersion = 10,
  events = [OrderCancelled]
)
~~~

If the stream has already reached version 11, the store rejects the append; the command handler must reload and re-evaluate.

### 12.1. Do Not Blindly Retry Every Conflict

Conflicts may reflect benign races or mutually exclusive intents—such as `CancelOrder` and `CompleteOrder` arriving together. Blind retries could let one command succeed on an invalid state. Domain validation must re-run.

### 12.2. Idempotent Commands

Clients may resend commands after timeouts even when the server committed. Use idempotency keys/command IDs and store outcomes per contract. Event ID deduplication is a separate layer; logical payment operations need their own business identities.

## 13. Transactional Outbox Without Event Sourcing

When the write store is a relational DB, a common hazard is dual writes:

~~~text
1. UPDATE orders
2. PUBLISH OrderUpdated to broker
~~~

If the DB commits but publishing fails, projections go stale. If publishing succeeds and the DB rolls back, consumers receive events without backing state.

Transactional outbox writes domain and outbox rows in the same DB transaction:

~~~sql
BEGIN;

UPDATE orders
SET status = 'PAID', version = version + 1
WHERE order_id = :orderId;

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload
) VALUES (
    :eventId, :orderId, 'OrderPaid', :payload
);

COMMIT;
~~~

A publisher reads the outbox and sends to the broker, then marks rows published or tracks offsets. Publishers can resend if they crash between publishing and marking, so consumers must still be idempotent.

An outbox enables event-driven projections without moving an entire domain to Event Sourcing.

## 14. Projectors and Read Models

A projector consumes events and updates a read model:

~~~text
OrderCreated
OrderPaid
OrderShipped
     |
     v
OrderHistoryProjector
     |
     v
customer_order_history
~~~

One domain can have many independent projectors: Search, Customer History, Revenue Aggregation, Operations Dashboard, and Notification Preferences.

Each projection needs an owner, purpose, supported event types/schema versions, idempotency/ordering behavior, checkpoints/offsets, rebuild strategy, freshness SLO, deletion policy, validation, and monitoring.

### 14.1. Projections Are Not the Source of Truth

If a search index shows an order as `PAID` while the Payment domain confirms `FAILED`, resolve the discrepancy from the authoritative source. Never fix a payment by patching a search document. Projections can be rebuilt; domain state requires formal correction processes.

### 14.2. Multiple Projections May Differ

Finance projections calculate net revenue; operations projections list orders awaiting fulfillment; customer projections hide internal fields. Each has different schemas, latencies, and access controls. Avoid creating one universal read-model table.

## 15. Replay and Snapshots

A key benefit of Event Sourcing is rebuilding state or projections from event history. Replay requires:

- Complete, intact event history.
- Old schemas that can be decoded/upcast.
- Deterministic reducers.
- Duplicate event handling.
- Sequence/ordering checks.
- Suppressing external side effects such as charging cards or sending emails.
- Isolated rebuild targets.
- Checkpoints for resumability.
- Validation prior to cutover.

### 15.1. Snapshots

If an aggregate accumulates millions of events, a snapshot stores state at a version so only newer events need loading:

~~~text
Snapshot at aggregate version 10,000
  + events 10,001 ... 10,250
  = current aggregate state
~~~

A snapshot is a computation cache, not a replacement for event history as the source of truth. If a snapshot is corrupted or projector semantics change, you may need to rebuild from history or another verified snapshot.

### 15.2. Replaying a New Projection

You can run projector v2 against a shadow read store, read event history, catch up to a high watermark, validate, and swap the read pointer. Replay paths need dedicated consumer groups/jobs, quotas, and restricted permissions; never reset offsets on live consumers that trigger external side effects.

## 16. Schema Evolution and Upcasting

Events outlive individual code versions:

- `OrderCreated v1` includes customer ID and items.
- v2 adds currency.
- v3 adds tax breakdown and shipping method.

New projectors must read older versions:

~~~text
Stored Event v1/v2/v3
       |
       v
Version-specific deserializer
       |
       v
Upcaster to canonical event
       |
       v
Projection reducer
~~~

Java pseudocode:

~~~java
CanonicalOrderCreated normalize(EventEnvelope event) {
    return switch (event.version()) {
        case 1 -> upcastV1(event.payload());
        case 2 -> upcastV2(event.payload());
        case 3 -> decodeV3(event.payload());
        default -> throw new UnsupportedEventVersionException(event.version());
    };
}
~~~

If v1 lacked currency and no reliable historical source exists, do not guess using today's currency. Mark it as unable to reconstruct accurately or pull from a provenance-backed reference.

### 16.1. Upcasting vs. Editing Original Events

Upcasters transform on read while leaving original history intact. Correction events represent audited revisions to facts. Modifying historical events in place breaks integrity, signatures, and audit trails; perform event-store migrations only with thorough plans and evidence.

## 17. CQRS and Event Sourcing Across Multiple Services

Microservices can use event-driven communication without Event Sourcing. For instance, Order uses SQL and an outbox to emit `OrderCreated`; Payment uses SQL, receives commands, and emits `PaymentAuthorized`.

If one domain uses Event Sourcing, other services can still consume its integration events and maintain their own DBs. Never share an event store across multiple services; each domain retains its own ownership and invariants.

### 17.1. Domain Events vs. Integration Events

- **Domain event:** internal domain fact, possibly containing details specific to the domain model.
- **Integration event:** stable, intentionally designed contract published for other systems.
- **Event store record:** historical record used to reconstruct an aggregate.
- **Broker message:** distribution envelope subject to retries, duplicates, and expiry.

Do not publish every internal event externally. Public contracts require PII control, schema evolution, versioning, and compatibility.

### 17.2. Contract Translation

Integration events can be mapped from domain events via a publisher or anti-corruption layer. This prevents consumers from coupling to internal aggregate structures. If the domain model evolves, the integration contract can remain stable.

## 18. When to Use CQRS

CQRS helps when read workloads diverge markedly from write workloads, multiple screens/reports need distinct data shapes, read scaling must be independent, complex query joins benefit from pre-materialization, or the write model must strictly protect invariants while read models optimize UX.

Do not adopt CQRS merely because an app has `GET` and `POST` endpoints; every app reads and writes. Nor do you need a separate read database if SQL queries and indexes already perform adequately.

## 19. When to Use Event Sourcing

Event Sourcing may fit when:

- Business history is central to the product or compliance audits.
- Explaining why current state exists is required.
- Multiple projections consume the same historical stream.
- Replay/backfill/rebuild occurs frequently.
- Domain transitions are meaningful and event models are stable.
- The team has the operational skill to run event stores, schema evolution, and replays.

Do not adopt it solely to get an audit log. Database audit trails, append-only ledgers, or CDC can fulfill audit needs with lower complexity.

### 19.1. Signals It Is a Poor Fit

- Simple domains where CRUD suffices.
- History is unneeded or can live in a separate audit log.
- Team lacks maturity in event schemas, ordering, and replay.
- Data deletion/retention conflicts with immutable event histories.
- Multi-aggregate transactions need strong consistency without a clear design.
- RTO targets disallow long rebuilds without adequate snapshots/backups.
- Business value does not justify operational cost.

## 20. Selection Matrix

| Need | Traditional CRUD | CQRS | Event Sourcing | CQRS + ES Combined |
|---|---|---|---|---|
| Simple CRUD | Very suitable | Likely overkill | Usually overkill | Overkill |
| Multiple read shapes | May need joins/views | Suitable | Not required | Suitable |
| Divergent read/write scale | Read replicas may suffice | Suitable | Does not solve alone | Suitable |
| Full business history | Separate audit trail | Not automatic | Suitable | Suitable |
| Replaying projections | From DB/CDC/outbox | Possible | Suitable if history suffices | Suitable |
| Strong transaction invariants | RDBMS fits well | Write side enforces invariants | Aggregate stream concurrency | Requires aggregate design |
| Many projections | CDC/outbox | Suitable | Very suitable | Very suitable |
| Operational simplicity | Usually best | More complex | More complex | Highest complexity |
| Audit/explainability | Separate audit log | Not automatic | Event history | History + read models |

This table is a guide, not a rigid rule. A system can sensibly use CRUD for Catalog, CQRS for Search, and Event Sourcing for a Ledger.

## 21. API Design and Command Handling

A command endpoint might look like:

~~~http
POST /orders/ord-9001/cancel
Idempotency-Key: cancel-ord-9001-2026-11-12

{
  "reason": "CUSTOMER_REQUEST",
  "expectedVersion": 7
}
~~~

Response:

~~~http
202 Accepted

{
  "commandId": "cmd-1042",
  "orderId": "ord-9001",
  "accepted": true,
  "resultVersion": 8,
  "status": "CANCEL_REQUESTED"
}
~~~

`202 Accepted` indicates the request was accepted for processing per contract; it does not imply all side effects have completed. If a command processes synchronously and commits its transaction, a more definitive status can be returned. APIs must document idempotency, error mappings, and consistency expectations.

### 21.1. Query API

~~~http
GET /customers/customer-17/orders?status=PAID&page=1&pageSize=20
~~~

If projections lag, responses may include a watermark/version or freshness metadata when needed by the product. Avoid exposing internal offsets unless useful to clients.

### 21.2. Server-Side Command Validation

A read model may display an available action, yet it is not an authorization source. Command handlers must still verify tenant scope, permissions, current state, limits, and business rules. Never trust that a client read valid state seconds earlier.

## 22. Event Identity, Ordering, and Idempotency

An event envelope should carry metadata:

~~~json
{
  "eventId": "evt-1042",
  "aggregateType": "Order",
  "aggregateId": "ord-9001",
  "aggregateVersion": 8,
  "eventType": "OrderCancelled",
  "eventVersion": 2,
  "occurredAt": "2026-11-12T09:45:00Z",
  "correlationId": "checkout-9001",
  "causationId": "cmd-1042",
  "payload": {
    "reason": "CUSTOMER_REQUEST"
  }
}
~~~

These fields identify the event, aggregate, version, schema, and causal chain. Never rely on timestamps for ordering due to clock skew and late arrivals.

### 22.1. Idempotent Projectors

Projectors must tolerate re-delivery without corrupting state. Use a processed-event inbox with unique event IDs, version guards, or upserts keyed by aggregate sequence.

For additive projections (revenue), deduplicate before summing. For latest-state projections, sequence guards prevent stale events from overwriting newer state. Event ID dedup does not replace business uniqueness such as PSP transaction IDs.

### 22.2. Poison Events

Events that fail decoding or violate invariants require quarantine, bounded retries, or partition halting per policy. Never silently skip them and report the projection healthy. Audit reasons, event identities, and resolutions while protecting sensitive payloads.

## 23. Separating Event Sourcing from External Side Effects

Replaying `PaymentCaptured` to update reports makes sense. Replaying a capture-payment command could charge customers again.

~~~text
Live command:
  validate
  -> domain decision
  -> external side effect if authorized
  -> append/persist outcome event

Projection:
  read historical event
  -> pure reducer
  -> update derived view
  -> checkpoint
  -> no outbound command
~~~

Use a dedicated workload identity for replays without PSP/email/shipping credentials, restrict network egress, and do not subscribe to command topics. Do not rely solely on a replay flag inside a handler that triggers side effects.

## 24. Transaction Boundaries and Sagas

Event Sourcing does not provide free global transactions. If the Order stream appends successfully while the Payment stream fails, a workflow must manage incomplete state.

A saga/process manager can track correlation IDs, dispatch follow-up commands on matching events, persist process state/checkpoints, perform bounded retries, trigger compensations, and support timeouts and manual intervention.

For example, payment is captured, then inventory reservation fails. The system requests a refund/void based on provider state. A refund is itself a new action that can fail; it must be tracked to a terminal outcome and reconciled with the ledger. Compensation does not erase prior side effects.

## 25. Snapshots and Event Retention

Long event streams can slow aggregate loading. Snapshots store state at version N, then only events after N are loaded.

Verify that snapshots have checksums/schema/projector versions, match current reducers, clearly distinguish last-applied vs. next-to-read cutoffs, retain full post-cutoff event history, have tested independent snapshot backups, reflect deletion/correction events, and fall back to history replay if corrupted.

Retention is a domain, legal, and privacy decision. Never store raw personal data indefinitely just for Event Sourcing convenience. Apply data minimization, encryption, deletion/tombstones, or crypto-erasure; replays must never resurrect legitimately deleted data.

## 26. Operational Complexity and Observability

CQRS/ES expands the number of components requiring monitoring:

| Component | Metrics / Health to Monitor |
|---|---|
| Command API | Latency, rejections, validation failures |
| Event store | Append/read latency, storage, backups |
| Event publisher | Outbox age, publish failures, duplicates |
| Broker | Lag, partition skew, retention, disk |
| Projector | Processing rate, errors, checkpoint age |
| Read store | Write errors, query latency, stale data |
| Snapshot job | Duration, coverage, checksums, failures |
| Saga/process manager | Stuck workflows, retries, compensation age |
| Schema registry/upcasters | Decode failures, unsupported versions |

A system with a green Command API can still fail users if projections lag by hours. SLOs should separate write availability, read freshness, and workflow completion.

### 26.1. Alert on Business Impact

- Order paid, yet read model does not update within SLA.
- Projection lag causes customer portal to show stale statuses.
- Event store fails appends, halting command writes.
- Sagas stuck in payment/inventory compensation.
- New event schema unsupported by consumers.
- Replay misses catch-up ETA or accumulates quarantined events.

CPU/broker lag are diagnostic evidence; alerts should state the affected capability and business impact.

## 27. Disaster Recovery and Rebuilding

CQRS read models can generally be rebuilt from write sources/events if history is complete. Distinguish that the event store is the domain source of truth, a broker only holds bounded history, outboxes may have been pruned, read databases have separate backups, projections may carry bugs from old logic, and archives/snapshots might fail restoration.

Rebuild runbook:

1. Identify the authoritative source and history range.
2. Verify retention/archives/snapshots.
3. Provision a shadow target.
4. Run a controlled, idempotent projector version.
5. Monitor checkpoints, lag, and quarantine.
6. Catch up to live events.
7. Reconcile counts, states, financial invariants, and privacy deletions.
8. Cut over the read pointer.
9. Retain a rollback target and monitor post-cutover.

Never reset live consumer offsets or re-run side-effecting handlers to rebuild a read model.

## 28. Security and Privacy

Event histories can hold more sensitive data than current read models. Required controls:

- Access controls scoped by domain/stream and purpose.
- Encryption at rest and in transit.
- No secrets, tokens, or payment card data in events.
- PII minimization/tokenization.
- Retention/deletion policies applied across archives, snapshots, and projections.
- Auditing of production access and replays.
- Separate workload identities for projectors/replays.
- Tenant isolation when reading streams and building projections.
- Data residency checks during cross-region replication.
- Protection of event schemas and signing keys.

A read model might mask sensitive fields while the event stream still contains them. Evaluate event-store access independently rather than inheriting API read permissions.

## 29. CQRS Without Event Sourcing

Example of Order using PostgreSQL as the source of truth:

1. Command handler validates and updates `orders`.
2. Same transaction inserts an outbox event.
3. Publisher emits integration events.
4. Search projector builds indexes.
5. Finance projector aggregates revenue.
6. Customer projector maintains order history.
7. Query APIs read appropriate projections.
8. If event history retention is insufficient, use DB backups/CDC to rebuild latest-state views.

Benefits: simple write model, SQL transactions/constraints, independent read models, no infinite event history required. Limitation: full historical states cannot be reconstructed from a short-lived outbox; archive events if reporting needs long history.

This is often the right step when the primary need is query optimization and multiple read models.

## 30. Event Sourcing with Simple CQRS

A ledger domain can store an event stream as the source of truth and expose a read API computed via snapshots + events. Multiple read databases or separate query services may not be necessary yet.

The benefit is full history and explainability. Costs still include event schema evolution, concurrency, snapshots, replay, retention, and operational tooling. Do not build distributed CQRS if read needs remain simple.

## 31. When to Combine Both?

Combining both adds value when domain history is critical, multiple read models share the same history, replay/backfill/rebuild is needed, read and write traffic differ markedly, the team can operate event stores, and event contracts have stable semantics.

~~~mermaid
flowchart LR
    C[Commands] --> H[Aggregate Handler]
    H --> E[(Event Store)]
    E --> P1[Search Projector]
    E --> P2[Customer History Projector]
    E --> P3[Finance Projector]
    P1 --> R1[(Search Index)]
    P2 --> R2[(Customer Read DB)]
    P3 --> R3[(Analytics Store)]
    Q1[Search Query] --> R1
    Q2[Customer Query] --> R2
    Q3[Finance Query] --> R3
~~~

Each projection has an independent lifecycle; the event store holds history. Projectors need versions, checkpoints, and replay policies.

## 32. Incremental Migration, Not Full Rewrites

### Phase 1 — Separate Query Handlers

Keep one DB, separate command/query code, and define query-specific DTOs. Measure query latency and coupling.

### Phase 2 — Create Read Projections

Use SQL views/materialized views or separate read tables. Define owners, refresh schedules, and consistency behavior.

### Phase 3 — Add an Outbox

Write events in the same domain DB transaction. Use a publisher and idempotent consumers. This creates event-driven integration without switching to Event Sourcing.

### Phase 4 — Split Datastores If Needed

Move search/reporting/read models to suitable datastores. Add lag monitoring and read-your-writes paths where required.

### Phase 5 — Pilot Event Sourcing Where Clearly Beneficial

Pick a ledger or workflow needing complete history. Design aggregate streams, event contracts, snapshots, upcasters, replays, and DR before going to production.

### Phase 6 — Expand Based on Evidence

Expand only if coupling drops or measured requirements demand it. Keep CRUD for domains that gain no benefit.

## 33. Case Study: Order Service Using CQRS Without Event Sourcing

### Context

Order Service uses PostgreSQL, and dashboard/search queries are growing heavy. Multiple consumers need order updates, yet the domain only requires current state and basic auditing.

### Design

- Keep `orders` and `order_items` as the write model.
- Command handlers enforce state transitions.
- Transactions write to the outbox.
- Publisher emits integration events.
- Search projector builds documents.
- Finance projector aggregates revenue.
- Customer projector builds order history.
- Query APIs read appropriate projections.
- If event retention is insufficient, use DB backups/CDC to rebuild latest-state views.

### Trade-offs

Achieves read scaling and query-specific models without a primary event store. However, arbitrary past states cannot be reconstructed from a short-lived outbox; archive events if reporting requires long history.

## 34. Case Study: Payment Ledger Using Event Sourcing

### Context

Payment must track every transition: authorization, capture, void, refund, chargeback, and correction. Auditing and reconciliation are top requirements.

### Design

- Payment intent is an aggregate with its own stream.
- Commands validate idempotency/business identity.
- Event store appends using expected version.
- External PSP calls are coordinated by a process manager, persisting outcome events upon confirmation.
- Finance projection computes ledger views.
- Operations projection surfaces pending/unknown outcomes.
- Reconciliation compares event history against PSP settlements.
- Snapshots reduce aggregate load times.
- Projection replays never re-call the PSP.

### Risks

PSP timeouts can leave unknown outcomes; never assume no charge occurred. Event history aids tracing, though it does not replace provider reconciliation and ledger controls. Refunds are new actions requiring their own commands rather than deleting capture events.

## 35. Common Mistakes

1. Assuming CQRS and Event Sourcing are a single technique.
2. Splitting read/write databases without genuine need.
3. Calling every HTTP GET/POST pair CQRS.
4. Using a short-retention event bus as a long-term event store.
5. Mixing commands and events under the same semantics/topics without distinction.
6. Letting query models enforce financial invariants.
7. Lacking read-your-writes and showing users stale states.
8. Not measuring projection lag.
9. Non-idempotent projectors where redelivery corrupts data.
10. Relying on timestamps to order aggregate changes.
11. Oversized aggregates causing contention.
12. Undersized aggregates making cross-stream invariants hard to guard.
13. Using Event Sourcing solely to obtain an audit log.
14. Editing historical events in place without provenance.
15. Missing upcasters for older event schemas.
16. Replays re-triggering payment/email/shipping side effects.
17. Missing snapshots/checkpoints causing missed RTOs.
18. Treating eventual consistency as acceptable for every use case.
19. One projection serving every query.
20. Lacking owners or rebuild strategies for read models.
21. Using Event Sourcing without event-store backup/restore.
22. Neglecting privacy deletions and resurrecting PII on replay.
23. Failing to distinguish domain events from integration events.
24. Creating sagas without timeouts, compensation, or manual recovery.
25. Automatically retrying conflicts without re-running domain validation.
26. Testing only happy paths while skipping duplicates, out-of-order, and crash cases.
27. Splitting microservices for "architectural purity" despite useless operational overhead.
28. Having no way to reconcile projections against authoritative sources.

## 36. Practice Exercises

### Exercise A — Choosing a Model

Catalog has simple CRUD, Search needs multi-dimensional filtering, and Finance needs a complete history of price changes. Choose a model per capability: CRUD, CQRS, Event Sourcing, or a combination. State the source of truth and retention.

### Exercise B — Read-Your-Writes

A client creates an Order successfully, yet the Customer History projection takes 3 seconds to update. Design a response/consistency token or query path so the user sees the order immediately without routing all reads to the write DB.

### Exercise C — Outbox Dual-Write

A service updates SQL successfully, yet broker publishing fails. Design the outbox transaction, publisher retries, and consumer idempotency. Describe the crash window between publishing and marking sent.

### Exercise D — Event Sequence Conflict

Two commands both load Order version 10; one is Cancel, one is Complete. Design expected-version appends and conflict handling so no invalid terminal state occurs.

### Exercise E — Safe Replay

Rebuild a Search index from 200 million historical events. Design the shadow index, snapshot/cutoff, consumer group, throttling, checkpoints, upcasters, delete events, validation, and alias cutover. Explain how email/payment side effects are prevented.

### Exercise F — Unknown Payment Outcome

A PSP receives a capture, yet the response times out; Payment Service does not know the outcome. Specify command/event states, reconciliation, and why blind capture retries are forbidden. Distinguish event history from the PSP ledger.

### Exercise G — Event Schema Evolution

`OrderCreated v1` lacks currency; v2 adds currency. Projection v3 needs reporting by currency. Identify historical sources that could support upcasting and when to mark data as having insufficient evidence.

### Exercise H — Saga Compensation

Payment is authorized, yet Inventory reservation fails. Design the process manager, void/refund commands, compensation outcomes, and stuck-workflow alerts. Explain why compensation does not erase prior events.

### Exercise I — Comparing TCO

CQRS + ES adds an event store, broker, projection workers, schema registry, monitoring, and on-call duties. Build a cost/benefit table against CRUD + outbox covering auditing, replay, read scaling, and RTO.

### Exercise J — Migration Roadmap

An Order monolith runs PostgreSQL and suffers slow reports. Design a roadmap splitting query handlers, read projections, and an outbox, considering Event Sourcing only if specific requirements warrant it.

## 37. Design and Operations Checklist

### Before Selecting a Model

- [ ] Clear requirements exist for read/write separation or event history.
- [ ] Current CRUD has been measured with evidence of inadequacy.
- [ ] Domain ownership and aggregate boundaries are defined.
- [ ] Invariants and consistency requirements are documented.
- [ ] Operational costs and complexity have been compared.
- [ ] Retention, privacy, and audit requirements are established.
- [ ] RPO/RTO and backup/replay strategies exist.

### When Implementing CQRS

- [ ] Command models enforce invariants and authorization.
- [ ] Query models are optimized for specific use cases.
- [ ] Read models have owners, schemas, and rebuild strategies.
- [ ] Event/outbox publication is reliable.
- [ ] Projections are idempotent and track lag.
- [ ] Read-your-writes is supported where UX requires it.
- [ ] Stale projections are never used for critical transaction decisions.
- [ ] Contract and integration tests protect consumers.

### When Implementing Event Sourcing

- [ ] Events represent facts that occurred, distinct from commands.
- [ ] Event identity, aggregate sequence, and schema version are explicit.
- [ ] Optimistic concurrency and idempotency are enforced.
- [ ] Event stores/archives have retention and backup/restore plans.
- [ ] Snapshots have cutoffs, checksums, and versions.
- [ ] Upcasters support all required event versions.
- [ ] Replays trigger no external side effects.
- [ ] Corrections/deletions/privacy are handled.
- [ ] Projections have checkpoints and reconciliation.
- [ ] Sagas have timeouts, compensation, and manual recovery.

### Operations

- [ ] Monitor command latency/rejections and event-store health.
- [ ] Monitor outbox age, broker lag, and projection freshness.
- [ ] Alert on user/business impact.
- [ ] Replays have quotas/throttles and auditing.
- [ ] DR drills measure RTO/RPO.
- [ ] Cutover/rollback procedures exist.
- [ ] Event schemas and projection lifecycles have owners.

## 38. Key Takeaways

**CQRS separates write and read responsibilities; Event Sourcing stores event history as the source of truth.** They are related yet distinct. CQRS works well with relational databases and transactional outboxes. Event Sourcing can work with a single simple read model. Combine both when business history, replay, and multiple read models deliver sufficient value.

Do not adopt a pattern because it is popular or because a system uses microservices. Start from invariants, query patterns, audit needs, consistency, data retention, and operational capacity. If CRUD satisfies requirements, keep it simple. If read workloads require independent optimization, add CQRS selectively. If business history is genuinely the source of truth needing traceability and reconstruction, consider Event Sourcing with event stores, schema evolution, snapshots, idempotency, and DR designed from the start.

A successful architecture ensures **commands are validated properly, read models stay fresh per contract, event history is trustworthy, and every projection can be operated, reconciled, and recovered**.
