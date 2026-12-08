# Data Belongs to the Service That Owns the Business Capability in Microservices

> **Topic:** Software Design Architecture → System Architecture → Microservices → Data Ownership.  
> **Objective:** Understand the principle that a service owns data according to its business capability, identify the authoritative data source, protect invariants and write authority, design data sharing via API/event/read model, handle cross-service consistency, and build a roadmap to migrate from a shared database to clear ownership.

## 1. Why is data ownership a core issue?

Microservices are not just about splitting an application into multiple processes, containers, or repositories. An important goal is creating boundaries that can **make decisions, change, deploy, and operate relatively independently** by business capability.

If Ordering, Inventory, and Payment are deployed as three services, yet all three read and write the `orders`, `stock`, and `transactions` tables of a shared database, the business rules remain scattered:

- Ordering can mark an order `CONFIRMED` before Payment actually confirms it.
- Inventory can have its stock directly decremented by another application, bypassing reservation logic.
- Payment can have its `paid=true` flag modified without an actual provider transaction.
- A schema change affects multiple services at once.
- Database bugs or migrations prevent multiple teams from releasing independently.
- It is impossible to answer who is responsible when data becomes inconsistent.

**Core principle:** Whichever service owns a business capability and the decision rules for that capability is the authoritative source for the data required to protect those decisions.

For example:

~~~text
Catalog Service         Pricing Service
  owns product content    owns price rules / quotations
          |                       |
          +----------+------------+
                     |
                Ordering Service
                owns order lifecycle
                     |
          +----------+-----------+
          |                      |
     Inventory Service       Payment Service
     owns reservations       owns payment outcomes
          |                      |
     Inventory data          Payment ledger
~~~

Ordering must **not** modify stock quantity or payment transactions simply because it needs to complete an order. It requests the `ReserveStock` or `AuthorizePayment` capability, or receives outcome confirmation events published by the right service.

What matters is **business decision-making authority**, not merely database names, table names, or deployment locations.

## 2. Precisely defining "data ownership"

There are at least four layers of ownership:

| Layer | Content | Question |
|---|---|---|
| **Business ownership** | Who defines the meaning and rules of the data? | Who decides whether a reservation is still valid? |
| **Authoritative write ownership** | Who is allowed to create/modify/delete authoritative state? | Who is allowed to transition a Payment to `CAPTURED`? |
| **Schema/contract ownership** | Who evolves models, migrations, APIs, and events? | Who has the authority to change the payment schema? |
| **Operational ownership** | Who operates, monitors, recovers, and reconciles? | Who handles it when the ledger is wrong? |

One team may own multiple services; one service may encompass multiple aggregates. "One team = one service = one database server" is not always appropriate.

### Authoritative data source (source of truth)

**Authoritative data** is data written and controlled by the owner service according to domain invariants. For example, the current list price is determined by Pricing, not a cached copy in Checkout.

**Derived/replicated data** is a copy serving reads or computation: search indexes, analytical warehouses, dashboards, order summary projections. A copy may have a different operational owner, but it does not automatically become authority to modify source business state.

**Local data** is private data supporting implementation: caches, inbox/outbox, job state, database indexes, technical metadata. Other consumers should not depend on this structure.

### Data ownership does not mean data secrecy

The principle is not "only the owner service may read every byte." Other services can be provided data via controlled APIs, events, snapshots, or projections. The most important boundary is **who is allowed to change authoritative data and who defines its semantics**.

Reads may also be restricted due to permissions, load, security, data residency, or coupling. However, having a read replica/read model does not violate ownership as long as it does not create another competing authoritative write source.

## 3. Setting boundaries by business capability

A capability describes **what the organization can do**, not "which tables exist." E-commerce example:

| Capability | Owner service | Authoritative data | Key rules |
|---|---|---|---|
| Catalog management | Catalog | Product definition, publication state | Whether a product can be displayed/sold |
| Pricing | Pricing | Price rules, quotes, discounts | Which price a customer gets at what time |
| Inventory management | Inventory | Stock buckets, reservations | Do not allocate beyond sellable quantity |
| Ordering | Ordering | Orders, order lifecycle, item snapshots | When an order is submitted/cancelled/confirmed |
| Payment | Payment | Payment intents, captures, refunds | Do not process the same transaction twice |
| Fulfillment | Fulfillment | Shipment plans, tracking state | Whether goods are shipped or can be adjusted |
| Identity | Identity | Accounts, credentials, identity status | Authenticate principals and account status |

If a data table contains fields belonging to multiple capabilities, that is a signal to **define ownership at the field/aggregate level**, not assign it by table name.

For example, a `products` table in a monolith might contain `name`, `description`, `listedPrice`, `availableQuantity`, and `supplierCode`. After splitting boundaries:

- Catalog owns `name`/`description`/publication.
- Pricing owns current price/discount rules.
- Inventory owns available quantity/reservation.
- Procurement may own supplier relationships.

Do not try to hand the entire `products` table to one service and let every other service update its own columns in the same table. Design models and authoritative update paths instead.

## 4. Bounded Context and domain language

In Domain-Driven Design, a bounded context is where a model and domain language have consistent meaning. A single word can have different meanings in different contexts:

- "Customer" in Sales: the person placing an order.
- "Customer" in Billing: the party responsible for payment.
- "Customer" in Support: the subject requesting support.
- "Account" in Identity: login identity.
- "Account" in Ledger: the account recording balances.

Trying to use one shared `Customer`/`Account` class across every service prevents contexts from evolving independently. Instead, each context owns its model and communicates via well-defined contracts.

### Boundaries do not necessarily correspond to one process

A bounded context may be deployed as one large service, multiple modules within a monolith, or several services if justified. Ownership is a domain principle; deployment topology is a deliberate architectural choice.

For organizations that lack distributed operations maturity, a **modular monolith with clear ownership/module boundaries** can be better than dozens of microservices with ambiguous data ownership. Split deployments only when the benefits of independence and the consistency model outweigh network, observability, and distributed transaction costs.

## 5. Whoever protects the invariant should own the data

An **invariant** is a business condition that must not be broken within the scope of an authoritative decision.

Inventory examples:

- A reservation must not allocate beyond available stock according to policy.
- A reservation must have an order reference and a valid status.
- A release must not "double-increase" stock upon receiving a duplicate.
- Contention between two orders must be resolved via transaction/concurrency policy.

Ordering may need to know "is there enough stock?", but the canonical answer must come from Inventory—not from Ordering running `SELECT` on stock and then `UPDATE` on quantity itself.

If Ordering writes `stock.quantity` directly:

~~~text
Ordering reads stock.available = 5
Another order reserves 4 units concurrently
Ordering writes stock.available = 2
--> Lost update or incorrect reservation
~~~

The Inventory owner can enforce atomic compare-and-set, locks, serialization per stock bucket, or a reservation ledger to protect the invariant.

### A calculation does not determine ownership

Ordering may display `totalAmount`, but who decides discount/tax rules? If Pricing defines the quotation, Ordering can store the accepted **quote snapshot** at order creation time to preserve historical consistency. This snapshot is authoritative data about **the finalized order**, not a replacement for Pricing's ownership of **current pricing rules**.

Distinguish between "the authoritative source for current prices" and "the authoritative source for the finalized price on an order." The same numeric value can belong to different business facts.

## 6. Distinguishing Authoritative, Snapshot, Projection, and Cache

| Data form | Characteristics | What can it be used for? | What should it NOT be used for? |
|---|---|---|---|
| Authoritative state | Committed business decisions | Accepting/rejecting commands, protecting invariants | Allowing other services to write directly |
| Immutable snapshot | Value locked at a business milestone | Displaying order history, invoices | Replacing current list price |
| Read projection | Aggregated view from events/APIs | Dashboards, search, reporting | Making decisions requiring absolute latest state without a consistency contract |
| Cache | Temporary data with TTL/invalidation | Speeding up reads and reducing load | Replacing the source of truth when staleness causes business errors |
| Analytical copy | Serving BI/warehouse | Trend analysis | Direct writes to fix business transactions |
| Reconciliation record | Evidence verifying distributed outcomes | Handling payment unknown, incidents | Acting as an uncontrolled source for domain fixes |

A projection can be **the authoritative source for analytics' own computed outputs**, but it is not the owner of the source transaction. Ownership is defined by **business assertions**, not merely physical storage.

## 7. Data-per-service is an access boundary, not necessarily one DB machine per service

The "database per service" principle is commonly understood as each service having its own data, and other services not accessing internal schemas/tables as a public contract.

There are multiple ways to deploy this:

1. **Dedicated DB instance:** strong operational and access isolation, but high cost.
2. **Dedicated database on the same server/cluster:** separates logical ownership, still shares a failure domain.
3. **Dedicated schema in the same database:** may fit early stages if SQL/DDL privileges are isolated.
4. **Dedicated tables with separate roles:** weaker isolation, requires strict permission and migration control.
5. **Shared physical platform across tenants/services:** acceptable when isolation, quotas, monitoring, and responsibilities are clear.

You do not need one database server/container for every small service. The critical requirement is that service A **does not write to and does not depend directly on B's private schema**. If physical infrastructure is shared, coupling in capacity, backup, restore, security, and availability must be acknowledged.

### Access privilege principle

~~~text
ordering_db_role:
  read/write ordering-owned schema
  no direct write on payment or inventory schema

inventory_db_role:
  read/write inventory-owned schema
  no direct write on ordering or payment schema

payment_db_role:
  read/write payment-owned schema
  no direct write on others
~~~

Cross-schema read-only access can also create strong coupling when multiple consumers run complex queries. If needed, treat it as a transitional arrangement with an owner and removal date—do not turn it into a permanent implicit API.

## 8. One table should not have multiple write owners

Anti-pattern example:

~~~text
Database: commerce
Table: orders

Ordering Service:
  UPDATE orders.status
Payment Service:
  UPDATE orders.paid
Shipping Service:
  UPDATE orders.shipped
Support Service:
  UPDATE orders.cancelled
~~~

Each service thinks it only modifies its "own column." However, a business invariant can span multiple columns. A single row can end up `shipped=true`, `cancelled=true`, or `paid=false` depending on timing.

A better approach:

~~~text
Ordering owns:
  order lifecycle state

Payment owns:
  payment intent / capture / refund state

Fulfillment owns:
  shipment state

Ordering projection/view:
  order status + payment summary + shipment summary
  read-only from owners' events/contracts
~~~

Ordering can display the combined status for the UI, but the source of truth for payment and shipment remains with their respective owners.

### What if two services both "need to modify" the same data?

This is a signal to ask:

- Do they actually share the same business responsibility?
- Is part of the data just a view/projection of another owner?
- Should the behavior be expressed as a command to the owner?
- Does the invariant need to sit in a single transaction within the same boundary?
- Is the service boundary too granular, causing a distributed monolith?

Do not solve this by granting superuser privileges on a shared database.

## 9. Command APIs are the write gate across boundaries

When a service needs to change another owner's data, it **requests behavior**, rather than sending storage manipulation instructions.

What not to do:

~~~text
Ordering:
  UPDATE inventory.stock SET available = available - 2
  UPDATE payments SET authorized = true
~~~

Instead:

~~~http
POST /inventory-reservations
Idempotency-Key: order-O101-reserve-v1
Content-Type: application/json

{
  "orderId": "O101",
  "items": [
    {"sku": "BOOK-12", "quantity": 2}
  ]
}
~~~

Inventory checks stock and policy, writes the reservation within its transaction, and returns the outcome. Ordering does not know about Inventory's table locks, hold algorithms, or internal stock levels.

Payment exposes an API:

~~~http
POST /payment-authorizations
Idempotency-Key: order-O101-auth-v1
Content-Type: application/json

{
  "orderId": "O101",
  "quoteId": "quote-19",
  "amount": {
    "value": "850000.00",
    "currency": "VND"
  }
}
~~~

Payment verifies idempotency, provider contracts, and authorization state, and persists the transaction reference. Ordering cannot write `authorized=true` itself to "help" Payment.

Endpoint choices must follow semantics: resource creation, command, or async workflow. **Data ownership and behavior ownership go together.**

## 10. Read APIs: sharing data while keeping decision authority with the owner

Consumers commonly need to read:

- Checkout needs price and availability.
- Mobile app needs order details, payment status, and shipment tracking.
- Support needs order history and refund status.
- Reporting needs data across multiple domains.

Options:

| Read approach | Benefits | Risks / Trade-offs |
|---|---|---|
| **Synchronous owner API** | Data close to authoritative source, clear contract | Network latency, cascading failure |
| **API composition/BFF** | Single response tailored to UI needs | Fan-out, timeouts, coupling on the read path |
| **Read model from events** | Fast reads, reduced runtime RPCs | Eventual consistency, replay, schema evolution |
| **Cache** | Speed and load reduction | Stale data, invalidation, stampede |
| **Data warehouse/ETL** | Broad analytics, isolated read load | Data freshness, governance, PII |
| **Precomputed snapshot** | Stable historical point-in-time reads | Does not represent current state |

There is no single fixed answer. What matters is that the client knows **how fresh the data is**, which fields are projections, and which actions require confirmation from the owner before execution.

### API composition does not turn the gateway into an owner

A BFF can call Ordering, Payment, and Shipping to assemble an `OrderDetails` screen. The BFF only composes the representation; it does not decide on its own whether payment is captured or an order can be refunded when those rules belong to other services.

## 11. Sharing data via domain events

An event expresses a **business fact that has occurred**:

~~~text
OrderSubmitted
StockReserved
PaymentAuthorized
ShipmentDelivered
RefundCompleted
~~~

Ordering emits `OrderSubmitted` after persisting the transition. Inventory handles the appropriate event or command. Reporting builds a projection updated from events.

Event example:

~~~json
{
  "eventId": "evt-2947",
  "eventType": "OrderSubmitted",
  "eventVersion": 2,
  "aggregateId": "O101",
  "aggregateVersion": 4,
  "occurredAt": "2026-11-11T08:30:00Z",
  "correlationId": "checkout-8ed2",
  "payload": {
    "orderId": "O101",
    "customerReference": "C923",
    "amount": {
      "value": "850000.00",
      "currency": "VND"
    }
  }
}
~~~

An event contract must describe:

- Which fact has been durably recorded, and who is the owner?
- What minimum payload do consumers genuinely need?
- What do event ID and version mean?
- Is per-aggregate ordering guaranteed?
- Can consumers receive duplicates, late, or out-of-order events?
- How are compatible schema changes made?
- How is replicated personal data retracted/erased or corrected?
- Is replay safe with respect to side effects?

**Do not use events as a dump of every database column.** Broadcasting raw CDC records with internal column names across the organization inadvertently turns private schemas into public contracts.

## 12. Do not confuse domain events with commands

- **Command:** requests a service to do something; can succeed or be rejected. Example: `ReserveStock`.
- **Event:** notifies that a business event has occurred. Example: `StockReserved`.
- **Query:** asks for data. Example: `GetReservation`.

Different actions imply different ownership.

For example, `"UpdateStockNow"` sent through a broker is still a command even though it is not sent over HTTP. It has an owner receiving the instruction and deciding whether it is valid. A `"StockReserved"` event should not require other consumers to adjust source stock themselves as a hidden command.

When a service needs behavior owned by another service, use a command contract. When a service wants to notify independent consumers of a recorded change, use an event. Do not use "publish an event" as a workaround to bypass data ownership.

## 13. Choosing the granularity of published data

An event containing only IDs forces consumers to call the owner's API back to fetch all data. If many consumers call simultaneously, fan-out and load can spike. Conversely, an event containing every field increases coupling, data exposure risks, and storage cost.

Balance this with these questions:

1. Which fields does the consumer need to fulfill its responsibility?
2. Are those fields semantically stable?
3. Is the data sensitive or subject to policy-driven deletion/correction?
4. Does the consumer need a point-in-time snapshot at the event or the current value?
5. How much schema evolution can the producer sustain?
6. If a consumer misses an event, can it rebuild from the owner?
7. Are there authorization/tenancy constraints when publishing to multiple teams?

For example, `OrderSubmitted` for Billing needs the finalized total, currency, and `orderId`; Recommendation does not necessarily need permission to see the shipping address or payment instrument.

**Data minimization** reduces coupling, cost, exposure surface, and synchronization burden.

## 14. Eventual consistency is a consequence that requires a contract

When Payment updates its status and emits `PaymentAuthorized`, Ordering or the `OrderSummary` projection may not receive the event immediately.

~~~text
Payment DB:
  payment = AUTHORIZED at T0

Broker:
  event pending between T0 and T1

Ordering projection:
  payment = PENDING until T1
~~~

This is not necessarily a bug. It is **eventual consistency** provided the system has mechanisms ensuring the outcome will be delivered and processed under defined conditions.

You must publish:

- **Freshness:** acceptable lag for projections.
- **Completion semantics:** an `ACCEPTED` response differs from a `COMPLETED` business action.
- **Monotonicity:** can a projection regress in state due to an older message?
- **Read-your-writes:** after sending a command, does the client need to see the result immediately or track via operation ID?
- **Recovery:** how are lost/delayed/duplicate messages handled?
- **SLO:** what percentage of changes are reflected within how many seconds?

For instance, product search can tolerate updates delayed by a few seconds, but decisions to capture payment or allocate stock should not rely on a stale cache not confirmed by the owner.

### UX needs to represent intermediate states

If an API has only accepted a request:

~~~http
HTTP/1.1 202 Accepted
Location: /operations/op-330
Content-Type: application/json

{
  "operationId": "op-330",
  "status": "PENDING",
  "statusUrl": "/operations/op-330"
}
~~~

The client polls or tracks until a result arrives. Do not call it "payment succeeded" merely upon publishing a command or event.

## 15. Local transactions vs. cross-service workflows

Within one service, an ACID transaction can update owned aggregates and data.

Inventory transaction example:

~~~text
BEGIN
  Validate stock bucket and reservation request
  Atomically reserve eligible quantity
  Insert reservation
  Insert outbox event
COMMIT
~~~

If Ordering needs both Inventory and Payment to succeed, there is no single automatic local transaction covering three independent databases.

You can build a workflow:

~~~text
OrderSubmitted
      |
      v
ReserveStock by Inventory
      |
      +---- rejected ---> OrderRejected
      |
      v
AuthorizePayment by Payment
      |
      +---- rejected ---> ReleaseReservation + OrderRejected
      |
      v
OrderConfirmed
~~~

A **Saga** is a way to organize local transactions and compensating actions—not a distributed ACID transaction that automatically rolls back every side effect.

Design points to address:

- Who is the owner of the overall workflow?
- Which step has authority to change data in which domain?
- Which step can fail, time out, or yield an unknown outcome?
- Does compensation truly reverse the impact or is it a new business action?
- Are idempotency and operation IDs enforced across steps?
- When a workflow gets stuck, who reconciles it and how does the user learn the outcome?

Not sharing a database makes cross-service transactions explicit, which also demands serious **consistency and recovery** design.

## 16. Transactional Outbox: writing source data and events together

A producer can run into the dual-write problem:

~~~text
1. Ordering UPDATE order.status = SUBMITTED; COMMIT
2. Ordering publish OrderSubmitted
3. Broker unavailable -> event not published
~~~

Ordering changed state, but consumers do not know. Reversing the order to publish before `COMMIT` can also leave an event published even if the transaction rolls back.

**Transactional outbox** records the event intent and domain state in the same DB transaction:

~~~sql
BEGIN;

UPDATE orders
SET status = 'SUBMITTED', version = version + 1
WHERE id = 'O101'
  AND status = 'DRAFT';

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload, created_at
) VALUES (
    'evt-2947', 'O101', 'OrderSubmitted', '{...}', CURRENT_TIMESTAMP
);

COMMIT;
~~~

This is illustrative; production requires checking affected rows, transaction isolation, idempotency, and real payload structure.

A dispatcher reads the outbox and publishes to the broker, retrying on error. If publishing succeeds but the dispatcher crashes before marking as published, the event can appear twice. Consumers must be idempotent.

**Outbox does not automatically guarantee ordered publication if multiple dispatchers run concurrently without coordination**; sequence/`aggregateVersion` is needed when business logic depends on ordering.

## 17. Inbox, idempotency, and external side effects

A consumer can process an event and crash before ACKing:

~~~text
Consumer receives StockReserved
Consumer commits local DB
Consumer crashes before ACK/offset commit
Broker redelivers StockReserved
~~~

If the consumer does not deduplicate, a command or side effect may execute twice.

An inbox table:

~~~sql
CREATE TABLE processed_messages (
  consumer_name VARCHAR(100) NOT NULL,
  message_id VARCHAR(150) NOT NULL,
  processed_at TIMESTAMP NOT NULL,
  PRIMARY KEY (consumer_name, message_id)
);
~~~

**Important:** the processed marker and internal state change must be in the same transaction, or use a clear durable processing state/recovery protocol. Do not commit the processed marker before the domain mutation; a crash will cause redelivery to be skipped even though the business work never completed.

Business idempotency may require a key distinct from `messageId`: two different message IDs can still represent a single `ReserveStock` intent for the same order. A unique business operation ID is required.

### Payment timeout can result in an unknown outcome

Ordering sends `Payment.authorize`; the provider processes it, but the response is lost. Ordering must not conclude it definitely failed and create another authorization. The Payment owner needs a stable idempotency key, lookup/reconciliation, an `UNKNOWN`/`PENDING` state, and a reliable final outcome.

A local DB transaction and inbox do not automatically yield exactly-once side effects across an external provider.

## 18. Identifiers across bounded contexts

A resource often has an internal ID that other services reference.

Example:

~~~text
Order:
  id = O101
  customerReference = C923
  paymentReference = P702
  reservationReference = R490
~~~

Ordering can keep **opaque references** for coordination, but it must not rely on internal primary key formats or directly join Payment tables.

Some principles:

- Publish stable public IDs or business references where needed.
- Do not use raw database row IDs if they are tied to implementation and prone to change or information leakage.
- Having an ID does not imply access permission; the owner service checks authorization/tenancy.
- When the owner merges/splits resources, provide a mapping/migration contract.
- Avoid foreign keys across service databases as a mandatory assumption when deploying independently.
- For historical snapshots, decide whether to store an ID or a copy of fields that must remain immutable.
- Do not use email or phone number as a primary cross-service key when an opaque ID is more appropriate.

Cross-context association is a **business reference**, not shared ownership.

## 19. A piece of data can have multiple meanings over time

Example of three price concepts:

1. **Current list price:** Pricing is the authoritative source.
2. **Quoted price:** Pricing issues a quote with conditions, currency, and expiry.
3. **Accepted order price:** Ordering stores a snapshot at submission time.

When Pricing changes the list price tomorrow, it should not automatically alter yesterday's accepted order price. The two prices can differ without being a data inconsistency.

Similarly:

- Catalog owns the current product name.
- Ordering keeps `productNameSnapshot` for historical invoices/orders.
- Search stores a projection for querying.
- Reporting stores time-indexed analytics data.

**Intentional, semantically defined** data duplication does not violate single authority. The bug is having **multiple writers competing over the same fact** without ownership rules.

## 20. The "Who owns Customer?" dispute

A common mistake is creating a Customer Service and forcing every workflow to use every Customer field there.

Ask clearly:

- Does Identity own login status/credentials?
- Does CRM own marketing preferences/lead status?
- Does Billing own billing profile, tax identity, or payer relationship?
- Does Support own support cases/contact interactions?
- Does a customer-facing profile owner own display name/avatar?

One giant `Customer` entity often gets edited by multiple teams. It can be split across bounded contexts and linked via IDs/contracts.

For example, even an address field has multiple meanings:

- Current `DeliveryAddress` in Customer Profile.
- `AddressSnapshot` on a finalized Order.
- Valid `BillingAddress` on an invoice.
- `ShipmentDestination` determined by Fulfillment at a shipping milestone.

Do not force all copies to stay continuously synchronized to the same value if the business requires an immutable history.

## 21. Shared database is a coupling anti-pattern, not just a security issue

When multiple services access private tables together:

- **Schema coupling:** changing a column/index can silently break consumers.
- **Deployment coupling:** migrations require coordinating all services.
- **Transaction coupling:** a "fast" operation in service A causes locks in service B.
- **Capacity coupling:** reporting queries slow down checkout.
- **Security coupling:** granting broader SQL privileges than necessary.
- **Failure coupling:** a single DB outage takes down multiple capabilities.
- **Ownership ambiguity:** unclear who has authority to decide and recover data.
- **Observability gap:** errors appear in a consumer while the root cause lies in an update from another service.

A shared physical DB may be necessary early on, but **shared writes** should be prevented via schemas/roles and clear contracts, and direct reads gradually migrated to APIs/projections.

Not all shared infrastructure is an anti-pattern. A shared storage platform with logical isolation and separated permissions can be a sensible operational decision. The biggest problem is **others depending on private structures and mutating state without going through the owner**.

## 22. Managing schemas and independent migrations

A service should control migrations of the schema it owns. To avoid breaking consumers:

1. Do not expose internal tables/columns directly as a contract.
2. Use separate public DTO/API/event schemas.
3. Make contract changes additive whenever possible.
4. Use compatibility rules, consumer contract tests, and a deprecation policy.
5. Decouple storage migrations from consumer migrations when necessary.
6. Track consumers still using old versions.
7. Do not remove old fields/endpoints/events while unmigrated dependencies remain.

### Expand-and-contract

An illustrative roadmap:

~~~text
Phase A - Expand:
  Add new nullable field or replacement representation
  Keep old behavior working
  Start dual-read or controlled compatibility layer

Phase B - Migrate:
  Backfill data
  Update service owner and consumers
  Compare old/new outputs
  Monitor errors and data drift

Phase C - Contract:
  Stop using old representation
  Remove legacy write path
  Retire old field/API after consumer migration
~~~

"Dual-write" requires great caution: two places receiving writes concurrently can diverge. When parallel operation is needed during migration, pick a single authoritative writer and design replication/outbox/CDC unidirectionally with reconciliation.

## 23. Extracting data from a Monolith or Shared Database

When migrating a legacy system, do not change ownership of all tables in a single day. Practical process:

**Step 1 — Inventory:** List tables, columns, read/write call sites, and business invariants. Identify who creates data and who modifies it.

**Step 2 — Pick a capability:** For instance, Reservation is a candidate with clear boundaries and policies. Establish the new Inventory service as owner of the reservation lifecycle.

**Step 3 — Establish one primary writer:** Gradually route all writes through the Inventory API/use case; block direct writes from the legacy application once an equivalent path exists.

**Step 4 — Protect consistency:** Design idempotency, versioning, transactions, outbox, and reconciliation.

**Step 5 — Initial data copy:** Backfill into the new storage using a versioned mapping, recording watermarks/offsets.

**Step 6 — Sync changes:** Use controlled events/CDC during the transition; monitor lag and drift. CDC from a private schema is a temporary bridge and should not automatically become a permanent public event contract.

**Step 7 — Migrate reads:** Consumers switch to the new API/projection, optionally running shadow-reads to compare before cutover.

**Step 8 — Shift traffic:** Feature flags/canary, gradually ramp down the old path, with a rollback plan.

**Step 9 — Decommission legacy paths:** Revoke SQL grants and remove old write paths after verifying no consumers remain.

**Step 10 — Operate:** Finalize owner, SLOs, backup/restore, privacy policy, and runbooks.

### Strangler migration

A routing layer (facade) can be placed in front of business operations to migrate one capability at a time from the Monolith to new services. The ultimate goal is not a permanent facade, but **a single authoritative write path and stable contracts**.

## 24. Backfill, CDC, and data drift risks during migration

Suppose backfilling 10 million reservations takes several hours. During copying, the monolith continues modifying reservations.

An approach must handle:

~~~text
T0: Start initial snapshot/backfill
T1: New writes continue in legacy DB
T2: Snapshot finishes
T3: Apply CDC changes after chosen consistent point
T4: Validate counts, versions, business invariants
T5: Cut over authoritative write
~~~

Common pitfalls:

- Backfill overwrites newer state with an older snapshot.
- Missing or duplicated CDC events.
- Timestamps used instead of transaction order, causing record drift.
- Both new service and monolith write during the cutover window.
- Some consumers still quietly read the legacy DB.
- Referential data across boundaries lacks mapping.
- Old and new code use different ID formats simultaneously.
- Rollback shifts writes back to the monolith while new data was already created in the new service.

You need **versions/sequences/watermarks and reconciliation**, not just row-count comparisons. Identical row counts can still hide wrong content.

When rollback is needed, define the authoritative source at each moment in time; do not run bidirectional replication without an explicit conflict policy.

## 25. Data contracts for safe multi-team data consumption

A data contract is more than a JSON schema or OpenAPI spec. It should include:

| Attribute | Example |
|---|---|
| Owner | Payment team |
| Business meaning | `PaymentCaptured` means the provider confirmed capture |
| Identity | `paymentId`/`operationId` |
| Schema | `amount` decimal string, ISO `currency` code, `occurredAt` |
| Invariants | No two captures for the same idempotent intent |
| Freshness | Projection updates within published SLO |
| Ordering | Per-payment `aggregateVersion` |
| Delivery semantics | At-least-once; consumer must be idempotent |
| Retention | Per data and business policy |
| Access control | Which consumers are authorized to receive which fields |
| Privacy | PII classification and erasure/masking mechanism |
| Versioning | Additive fields, deprecation window |
| Failure/recovery | Replay, DLQ, reconciliation |
| Observability | Event lag, delivery gaps, business completion |
| Contacts | Owner/on-call and escalation path |

If service A publishes data for B, an agreement on semantics is required. Do not let B infer from a field named `paid=true` that goods can ship when Payment has not yet completed business settlement.

## 26. Relationship between API version and DB schema version

A private database schema can change continuously as the owner refactors. Public contracts should not be forced to change every time a column is renamed.

Example:

~~~text
Private DB v12:
  payment_state = "CAPTURED"

Private DB v13:
  status_code = 40
  captured_at = ...

Public API:
  status = "CAPTURED"
  capturedAt = "..."
~~~

If public semantics remain unchanged, consumers do not need to know about underlying migrations. When a change genuinely alters business meaning or expected responses, version and announce it appropriately.

A service should not share an ORM entity package as a "common model" across all services if doing so turns private model changes into breaking changes. Shared libraries may contain universal formats, error conventions, tracing, and authentication; domain schemas need clear owners and contracts.

## 27. Data access permissions and multi-tenancy

Having a data owner does not mean every technically valid request is authorized to read it.

For example, the Payment owner might return payment status without exposing payment method details to every consumer. Every API or event must define:

- Actor/workload identity of the calling service.
- Tenant/organization scope.
- Permissions on the resource and action.
- Field-level access/need-to-know when sensitive data is present.
- Auditing requirements for important reads/writes.
- Appropriate encryption in transit and at rest.
- Retention, data residency, and lifecycle deletion.

**Do not trust a free-form `tenantId` from a JSON payload in place of authentication.** The owner service must bind tenant context to identity/authorization. Multi-tenant read models also require partitioning and authorization filtering; aggregating events from multiple services does not automatically provide proper isolation.

## 28. Data deletion and privacy in systems with multiple copies

A customer requests deletion or correction of personal data. The data may already exist in:

- Authoritative account/profile store.
- Order snapshots retained under business obligations.
- Search indexes, caches, analytics warehouses.
- Logs, backups, message topics, and DLQs.
- Read models of other services.

Deleting only from a source database leaves copies intact. You need a **data lifecycle contract** covering:

1. Which data may be deleted/anonymized, and which must be retained under legal or business obligations?
2. Which owner initiates the erasure decision and verifies authorization?
3. Which downstream systems hold copies?
4. Is there a dedicated event/command such as `PersonalDataErasureRequested` or a projection tombstone?
5. How do consumers execute deletion/anonymization idempotently and report completion?
6. Within what timeframe are caches, search, and analytics updated?
7. How are backups, immutable logs, and retention handled per policy?
8. How do you prove a request completed without storing extra unnecessary PII?

Do not automatically claim "deleted everywhere" just because an API returned 200. Specific regulations depend on jurisdiction and organizational policy; design must coordinate with privacy/security teams.

## 29. Avoiding distributed joins on the hot path

An `OrderDetails` page needs Order, Payment, and Shipment.

If the UI calls three services directly, it may encounter:

~~~text
Browser
  |--> Ordering
  |--> Payment
  |--> Fulfillment
~~~

Display latency and reliability depend on all calls. A BFF can aggregate them, yet still creates fan-out. At high traffic, build a read model:

~~~text
Ordering ------ OrderChanged -----\
Payment ------- PaymentChanged ----> OrderSummaryProjection
Fulfillment --- ShipmentChanged --/
                                      |
                                      v
                                 GET /order-summary
~~~

A projection may be owned by a read/query service, but it **has no authority to originate `PaymentCaptured` or `ShipmentDelivered`**. Original owners still decide.

Measure projection lag, missing events, duplicates, ordering, and rebuilds. If the UI needs very fresh state for a money-transfer action, call the owner or use operation status rather than trusting a stale read model.

## 30. CQRS does not mean "two sources of truth"

Command Query Responsibility Segregation separates the write-handling model from the read-serving model when their requirements differ.

~~~text
Command:
  POST /orders/{id}/submit
  -> Ordering aggregate transaction
  -> Outbox event

Query:
  GET /order-summaries/{id}
  -> Read projection updated from events
~~~

The Ordering command model accepts or rejects transitions. The read projection can be rebuilt, cached, or reshaped in schema for UI needs, but other consumers should not treat it as an authoritative place to write status.

CQRS can be used within the same application/database or across separate services; **Microservices do not require CQRS**, and not every read requires a materialized view.

## 31. Reference data and shared data

Some data seems to lack an obvious owner: currency lists, country codes, timezones, product taxonomies, tax categories, or feature configuration.

Ask:

- Is there a real business capability governing changes?
- Is the data a relatively immutable global standard or internal configuration?
- Who approves new values?
- Must any consumer react immediately when a value changes?
- Does releasing a shared library couple deployments?

For example, country codes can come from a versioned standard/shared package; however, **tax rules** should not be treated as an ownerless shared lookup table when the Finance/Tax domain is responsible for determining applicable values.

Shared data is not inherently forbidden; **ambiguous shared ownership** is what is dangerous. If multiple contexts need the same reference dataset, assign an explicit owner or stewardship/contract.

## 32. Organizational ownership and change authorization

A service catalog should record:

~~~text
Service: Inventory
Business capability: Stock availability and reservation
Owner team: Inventory Domain Team
Data owner:
  - StockBucket
  - StockReservation
Private storage:
  - inventory schema / database
Authoritative commands:
  - ReserveStock
  - ReleaseReservation
Public queries:
  - GetAvailability
  - GetReservation
Events:
  - StockReserved
  - ReservationRejected
  - StockReleased
Invariants:
  - No over-reservation under configured policy
Consistency:
  - Local transaction strong
  - Downstream read models eventually consistent
Security:
  - Workload authentication + tenant-aware authorization
SLO:
  - Reservation outcome completion and availability
Recovery:
  - Idempotency, outbox, reconciliation
Consumers:
  - Ordering, Fulfillment, Analytics
Contract owner / on-call:
  - Inventory Team
~~~

Recording ownership helps route changes and incidents. A platform team may provide database/broker infrastructure without becoming the owner of business meaning inside each table. Data engineering may own warehouse pipelines without automatically having permission to modify source transactions.

## 33. Who is allowed to perform migrations, restores, and data repairs?

Ownership should be reflected in operational procedures:

- Database migrations belong to the owner or an authorized pipeline, with review and a rollback plan.
- Do not let other teams modify private schemas directly as a "quick fix" for a bug.
- Data repairs must go through owner-approved commands/tools that enforce invariants and auditing.
- Restores must account for time ranges and impact on downstream events/read models.
- Backfills require checkpoints/versions and idempotency.
- Production break-glass access, if any, must be short-lived, justified, audited, and post-reviewed.
- If canonical data is repaired, decide whether to emit correction events or rebuild projections.
- When a source owner suffers an outage, read caches may support display, but commands requiring correctness must be handled per contract—do not let another service write on its behalf.

A raw SQL `UPDATE` in production can bypass validation, event publication, and audit trails. In systems with multiple projections, that is an easy way to create unexplainable drift.

## 34. Observing consistency and data drift

A system with sources and multiple projections needs metrics, not just CPU dashboards.

| Metric/signal | Why it matters |
|---|---|
| Owner API success/error rate | Ability of the authoritative source to serve |
| Outbox backlog and oldest age | Events not yet published in time |
| Broker consumer lag | Projections/consumers updating slowly |
| Projection freshness age | Are users seeing overly stale data? |
| Duplicate/stale event count | Redelivery or ordered publication issues |
| Sequence gaps | Missing required events |
| Reconciliation mismatches | Source/projection divergence |
| Unknown external outcome backlog | Unresolved payments/bookings |
| Schema compatibility errors | Producer/consumer changing out of sync |
| Cross-service synchronous dependencies | Runtime coupling level |
| Unauthorized direct DB accesses | Ownership boundary violations |
| Data deletion completion age | Pending privacy requests |
| Query load by consumer | A read consumer overloading the source |
| Business invariant violation | Actual bugs inside the domain |

SLO examples:

~~~text
99.9% of valid StockReservation commands
reach a confirmed outcome (reserved/rejected)
within <= 3 seconds, measured over a 30-day window.

99% of OrderSummary projections update
within <= 10 seconds from when the owner event is recorded.
~~~

These thresholds are illustrative. Base choices on business deadlines, baselines, and actual load.

A 20-second projection lag may be acceptable for a dashboard, but it cannot be used as proof allowing immediate payment capture if the contract requires an up-to-date check.

## 35. Contract testing and cross-service data verification

Tests must prove no one bypasses ownership:

1. **Domain invariant test:** Inventory does not over-reserve beyond stock.
2. **Authorization test:** Ordering cannot access private payment tables using its credentials.
3. **API contract test:** `ReserveStock` requests/responses/errors match the specification.
4. **Event compatibility test:** older consumers tolerate valid new event fields.
5. **Outbox crash test:** DB commits then dispatcher crashes; events still get published, and consumers are idempotent.
6. **Inbox duplicate test:** the same event arriving twice does not multiply side effects.
7. **Projection lag test:** reading UI/APIs handle unupdated state properly.
8. **Sequence gap test:** event v10 arriving before v9 does not regress state.
9. **Migration shadow-read:** old/new versions compared across key samples and edge cases.
10. **Cutover dual-write prevention:** only one authoritative writer is active.
11. **Data repair test:** fixing the source produces proper correction events/rebuilds.
12. **Tenant isolation test:** a consumer cannot view/modify another tenant's data.
13. **Deletion propagation test:** data slated for erasure is processed across replicas per policy.
14. **Unknown payment outcome test:** timeout after a provider side effect does not create a duplicate capture.
15. **Recovery test:** restoring an owner DB includes a reconciliation plan with event logs and projections.

**Reconciling storage bytes or identical row counts is not enough** to prove business semantics are intact. Verify state, invariants, and side effects in critical scenarios.

## 36. Common anti-patterns

### 36.1. Shared tables across multiple services

Ordering and Payment both update `orders.paid`; unclear who the owner is, breaking business invariants.

**Improvement:** Payment publishes payment outcomes; Ordering updates its lifecycle based on the contract.

### 36.2. A service acting purely as a CRUD wrapper over a table

The service exposes `setStatus`, `updateColumn`, `fetchRow` endpoints, while business rules live in clients.

**Improvement:** organize around commands/behaviors controlled by the owner service.

### 36.3. Data access library sharing private ORM entities

Every service imports the same models and queries the database directly, forcing coordinated deployments for schema changes.

**Improvement:** publish separate DTO/event contracts; do not share implementation entities.

### 36.4. API Gateway becoming owner of all business rules

The gateway decides order paid, inventory reserved, refund allowed, and writes data for services.

**Improvement:** gateway handles routing/auth/rate limiting; domain decisions belong to owners.

### 36.5. Sending entire tables via events

Every column change produces huge event schemas, leaks PII, and couples consumers to private models.

**Improvement:** model events around business facts with minimal required data and versioning.

### 36.6. Allowing a "Replica" to write back to the source

Reporting edits warehouse data and expects the owner DB to auto-sync, causing bidirectional changes without a conflict policy.

**Improvement:** send commands to the owner or use a governed data repair process.

### 36.7. Fake distributed transactions via a few HTTP calls

Ordering writes `order=CONFIRMED`, Payment might fail, yet there is no workflow/compensation.

**Improvement:** state machine, Saga/process manager, idempotency, reconciliation.

### 36.8. Requiring all reads to synchronously call the owner

Instead of leveraging projections for reporting, every page/BI query fans out across production services.

**Improvement:** choose read models/caching matching freshness and permission requirements.

### 36.9. Splitting services by individual tiny entities

`ProductNameService`, `ProductStatusService`, and `ProductDescriptionService` split a single product lifecycle.

**Improvement:** group by capability/invariant; split only when boundaries are genuinely independent.

### 36.10. Lacking an ownership matrix

A field gets updated from multiple places; an incident takes days to trace the mutation source.

**Improvement:** data catalog, role grants, API contracts, auditing, owner/on-call.

## 37. Java/Spring Boot integration example

Suppose the Inventory service owns reservations. The application layer provides `ReserveStock` behavior rather than letting clients arbitrarily modify `availableQuantity`.

### API DTO and controller

~~~java
import java.util.List;

public record ReserveStockRequest(
        String orderId,
        List<ReservationItem> items
) {}

public record ReservationItem(
        String sku,
        int quantity
) {}

public record ReservationResponse(
        String reservationId,
        String orderId,
        String status
) {}
~~~

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/inventory-reservations")
public final class ReservationController {
    private final ReserveStockUseCase reserveStockUseCase;

    public ReservationController(ReserveStockUseCase reserveStockUseCase) {
        this.reserveStockUseCase = reserveStockUseCase;
    }

    @PostMapping
    public ResponseEntity<ReservationResponse> reserve(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody ReserveStockRequest body) {
        ReservationResponse response = reserveStockUseCase.execute(
                key, body.orderId(), body.items()
        );
        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
~~~

This is illustrative code, incomplete regarding authentication, authorization, validation, exception mapping, transactions, and replay scenarios. Production must decide whether replaying an old idempotency key returns HTTP 200 or 201 per contract.

### Use case owning the invariant

~~~java
public interface ReserveStockUseCase {
    ReservationResponse execute(
            String idempotencyKey,
            String orderId,
            List<ReservationItem> items
    );
}
~~~

Conceptual logic:

~~~text
reserveStock(key, orderId, items):
  authenticate and authorize caller
  validate items and business rules
  lookup stable business operation key
  if already applied:
      return existing reservation outcome

  BEGIN transaction
      lock or atomically update stock buckets
      verify allocation constraints
      insert reservation
      insert outbox StockReserved event
      record idempotency outcome
  COMMIT

  return reservation result
~~~

If Inventory uses multiple buckets or needs different atomicity, a specific transaction strategy may be required. What matters is that every write path to stock/reservations goes through the same domain policy.

### Ordering only calls the contract

~~~java
public interface InventoryPort {
    ReservationResponse reserveStock(
            String orderId,
            List<ReservationItem> items,
            String idempotencyKey
    );
}
~~~

Ordering uses an HTTP/gRPC/message adapter rather than importing Inventory's JPA repository to mutate the DB directly. Contract errors may return `OUT_OF_STOCK`, `INVALID_RESERVATION`, timeout, or `UNKNOWN_OUTCOME`. Ordering must interpret them according to its business workflow.

## 38. Practice exercise: analyzing a shared `products` table

Suppose a monolith has the table:

~~~sql
CREATE TABLE products (
  product_id VARCHAR(100) PRIMARY KEY,
  name VARCHAR(255),
  description TEXT,
  current_price DECIMAL(18,2),
  available_qty INT,
  supplier_id VARCHAR(100),
  published BOOLEAN
);
~~~

Four applications directly `UPDATE` the table:

- Catalog UI edits `name`, `description`, and `published`.
- Pricing job edits `current_price`.
- Inventory job edits `available_qty`.
- Procurement edits `supplier_id`.

**Requirement:** design ownership and a migration path.

### Solution

**Step 1 — Separate semantics:**

| Field | Suggested owner | Reason |
|---|---|---|
| `product_id` | Catalog issues identity/reference per contract | Product identification |
| `name`/`description`/`published` | Catalog | Content and publication state |
| `current_price` | Pricing | Current pricing rules |
| `available_qty` | Inventory | Sellable stock under reservations |
| `supplier_id` | Procurement/Sourcing | Supply relationship |

**Step 2 — Establish authority:** each fact has one authoritative write path. The legacy table may remain as a temporary projection, but do not allow four applications to continue writing independently to domain fields after cutover.

**Step 3 — Public contracts:** Catalog emits `ProductPublished`, Pricing exposes `GetQuote`/`PriceChanged`, Inventory exposes `ReserveStock`/`AvailabilityChanged`, and Procurement emits `SupplierAssignmentChanged` if consumers need it.

**Step 4 — Read path:** the product detail page uses a BFF or `ProductSearch` projection aggregating data with a freshness contract. At checkout when committing a transaction, ask the right owners for a quote and reservation.

**Step 5 — Migration:** create owner-scoped storage, backfill, controlled CDC, shadow reads, canary traffic, and revoke legacy SQL writes.

**Step 6 — Failure:** when Pricing is unavailable, the detail page may show a reference price with an appropriate label if the product allows it; do not finalize payment using a stale price if the contract requires a fresh quote. When Inventory is unavailable, do not decrement stock inside Catalog.

The desired outcome is not just four new databases, but **four capabilities with decision-making authority protected by stable contracts**.

## 39. Practice exercise: can copied data be modified?

Consider these cases:

**A. `OrderSummaryProjection` stores `status=CANCELLED`, while Ordering currently shows `CONFIRMED`.**  
The read model must not modify Ordering directly. It needs to inspect event ordering, the source of truth, and reconciliation. If the projection is stale/incorrect, rebuild or apply correction events per contract.

**B. Support needs to change the delivery address on an already-created order.**  
Do not directly edit Customer Profile or the Fulfillment DB. Identify the owner of the shipment destination at this stage and call a `ChangeDeliveryAddress` command with authorization/state policy checks.

**C. The payment provider confirms a refund after Ordering already returned `PENDING`.**  
The Payment owner updates refund state and publishes the outcome. Ordering or the UI projection consumes the event and transitions the combined status meaningfully.

**D. Analytics detects an order with an incorrect amount.**  
The warehouse must not modify the original transaction. Send a discrepancy/repair request to the Ordering/Pricing/Payment owners with auditing/reconciliation.

**E. A customer changes their name in their profile, yet old invoices keep the name at issuance time.**  
This is not necessarily an inconsistency. Historical snapshots have their own semantics and retention rules.

**F. A team wants to query another service's database directly to reduce latency.**  
Evaluate read APIs, projections, caching, batching, and query contracts. If temporary direct reads are used, document the owner, scope, permissions, removal deadline, and schema coupling assessment.

## 40. Data ownership design checklist

### Business boundary

- [ ] Every business capability has a clear owner.
- [ ] Every authoritative fact has one decision point and one canonical write path.
- [ ] Invariants are protected inside a sufficiently large boundary.
- [ ] Services are not split solely by table/entity names.
- [ ] Terms sharing the same name but differing in semantics are distinguished.
- [ ] Snapshots and sources of truth are modeled separately.

### Storage and write access

- [ ] Databases/schemas/roles separate write privileges by owner service.
- [ ] No other service directly `UPDATE`s private tables.
- [ ] Migrations are executed by the owner or an authorized pipeline.
- [ ] Data repairs are audited and preserve business invariants.
- [ ] Shared physical infrastructure has quotas, failure domains, and an operational owner.
- [ ] Backup/restore and schema evolution plans exist.

### API/event and consistency

- [ ] Cross-service changes go through the owner's commands/APIs.
- [ ] Events express business facts, not private table dumps.
- [ ] Contracts specify schema/version, identity, ordering, and security.
- [ ] Consumers are idempotent and tolerate duplicates and lag.
- [ ] Outbox/inbox are used when reliable handoff is required.
- [ ] Workflow state/compensation exists for cross-service transactions.
- [ ] Handling exists for external unknown outcomes.
- [ ] Projections have freshness contracts and reconciliation.
- [ ] Read paths do not devolve into uncontrolled N+1 synchronous dependencies.

### Governance and operations

- [ ] The service catalog documents owners, data categories, consumers, and on-call.
- [ ] PII/tenant isolation, retention, and deletion propagation are designed.
- [ ] Metrics exist for outbox lag, projection drift, duplicates/gaps, and completion SLOs.
- [ ] Contract tests and migration compatibility tests are executed.
- [ ] At cutover, only one authoritative writer remains active.
- [ ] Runbooks exist for data mismatches, replays, and restores.
- [ ] Data ownership is enforced in permissions, not just slides.
- [ ] Architectural decisions are recorded and re-evaluated when capabilities change.

## 41. ADR template: choosing a service owner for a dataset

~~~text
ADR: Ownership of Inventory Reservations

Context:
  Legacy orders table and stock table are written by multiple apps.
  Overselling and inconsistent cancellation occasionally occur.

Decision:
  Inventory capability owns stock bucket and reservation lifecycle.
  Inventory Service is the sole authoritative writer.
  Ordering can request ReserveStock/ReleaseReservation through API.
  Read consumers use GetAvailability or an event-driven projection.

Invariants:
  Allocations respect stock availability policy.
  Duplicate reservation commands do not allocate twice.
  Reservation release is idempotent.

Consistency:
  Inventory local transaction is atomic.
  Ordering-to-Inventory workflow is eventually consistent.
  Business state and pending transitions are explicit.

Contracts:
  Commands: ReserveStock, ReleaseReservation.
  Queries: GetReservation, GetAvailability.
  Events: StockReserved, ReservationRejected, StockReleased.

Failure:
  Timeout may have unknown outcome.
  Use idempotency and reconciliation.
  Retry bounded by business deadline.
  Compensation is managed by workflow owner.

Migration:
  Backfill, CDC bridge, shadow reads, controlled write cutover.
  Remove legacy SQL write grants after validation.

Security:
  Workload identity, tenant checks, least privilege.
  Minimize sensitive payloads.

Observability:
  Reservation completion SLO, outbox lag, reconciliation mismatches.

Owner:
  Inventory Domain Team

Rejected alternative:
  Shared table writes by Ordering, Payment and Inventory.
  Rejected due to invariant, deployment and schema coupling.
~~~

An ADR does not replace code, access permissions, and testing. It explains **why the boundary was chosen**, which assumptions hold, and what conditions should prompt the team to revisit it.

## 42. Interview and self-assessment questions

1. Why is database-per-service a matter of write authority and contracts rather than necessarily one database server per service?
2. If Pricing changes the current list price, should Ordering update prices on past orders? Why?
3. When is a read model allowed to serve queries instead of the owner API? How should freshness be specified?
4. Which failure does the transactional outbox solve, and which failures does it not solve?
5. Why can a consumer receiving the same event twice write incorrect data even when event ordering is correct?
6. If Customer Service "owns all customer data," what bounded-context risks can arise?
7. Why should raw CDC row changes not be used permanently as public domain events?
8. If Payment times out after provider capture, can Ordering write `payment=FAILED` on its own?
9. To migrate a shared database, why is a single authoritative writer needed at any point in time?
10. When deleting personal data, how should copies in caches, analytics, DLQs, and logs be handled?
11. A product holds stock across multiple warehouses. Should the inventory invariant sit at the SKU level or SKU-location level?
12. If Reporting detects a discrepancy, who is authorized to fix the source of truth and how?
13. Are there cases where merging two services into one boundary is better than a complex Saga?
14. If customer support needs to "change address" after an order has shipped, which context owns the action?
15. How can you verify that data ownership exists not only on diagrams but is actually enforced?

Good answers rely on **business invariants, semantics, authority, consistency, and failure handling**, not just repeating the slogan "one DB per service."

## 43. Conclusion

**Data belongs to the service that owns the business capability** means the service responsible for a business decision must control its authoritative data, invariants, and related write paths. Other services collaborate via contracted APIs, commands, events, or read models—not by directly mutating private tables as a coordination mechanism.

Not every copy is wrong. Order snapshots, caches, search indexes, and analytics projections serve distinct needs as long as the source of truth, semantics, freshness, access rights, and update processes are clear. When changes span multiple owners, design eventually consistent workflows, idempotency, outbox/inbox, compensation, and reconciliation instead of expecting multiple databases to form one transaction automatically.

The ultimate value of ownership is **correctness, independent evolvability, and transparent operational accountability**. Start from business capabilities and invariants, designate one authoritative writer, protect it with permissions and contracts, and use metrics and tests to verify data stays accurate under distributed failures, migrations, or replays.
