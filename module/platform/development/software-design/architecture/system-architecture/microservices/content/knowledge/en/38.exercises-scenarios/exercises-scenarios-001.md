# Decomposing an E-Commerce System and Defending Boundary Choices

Microservices architecture design often begins with a seemingly simple question: which services should an e-commerce system be split into? One might look at the feature list and create a Catalog Service, Cart Service, Order Service, Payment Service, and Inventory Service. However, reasonable names do not prove that those boundaries are good. One service might be too large while another is too small; two services might modify the same data, require simultaneous deployment, or call each other synchronously across multiple steps. In that case, the system has multiple deployments without true independence.

This exercise presents an e-commerce scenario and asks the learner to **decompose the system based on domain, value stream, data, consistency, team ownership, and operational requirements; then defend each choice with evidence and trade-offs**. The goal is not to find a single diagram that fits every store. The goal is to articulate why the chosen boundaries fit the context, which risks are accepted, and when a decision needs to be revisited.

This lesson belongs to the **Exercises and Scenarios** section in Software Design, Architecture, System Architecture, and Microservices.

## 1. Learning Outcomes

After completing this exercise, you will be able to:

- Identify capabilities and bounded contexts of an e-commerce platform from business requirements.
- Distinguish between module, bounded context, service, database ownership, and deployment boundary.
- Draw a context map, dependency graph, and critical transaction flows.
- Propose a just-right list of services and explain the rationale for merging or splitting each capability.
- Determine the source of truth for catalog, pricing, inventory, orders, payments, and shipping.
- Design synchronous and asynchronous contracts between services.
- Analyze consistency, transaction boundaries, sagas, and compensation.
- Evaluate scalability, fault isolation, security, data residency, and observability.
- Compare a Microservices approach against a modular monolith and a layered architecture.
- Write an Architecture Decision Record (ADR) to capture the choice, alternatives, and consequences.
- Defend an architecture against critiques using requirements, data, assumptions, and trade-offs rather than citing technology trends.

## 2. System Context

An enterprise operates an online retail platform serving individual consumers and some business customers. Customers can browse products, search, add items to a cart, apply discount codes, pay, track deliveries, and request returns.

The current system is a large backend application with a single relational database. Several business groups are developed independently but still share database tables. During major sales campaigns, search and reporting increase database load, slowing down checkout. Changes to pricing or promotion rules frequently require coordination across multiple teams. The enterprise wants to evolve the architecture to improve independent deployability, workload-based scaling, and fault isolation.

### 2.1. Existing Business Capabilities

- Managing products, categories, attributes, images, and content.
- Keyword search, filtering, recommendations, and ranking.
- Managing list prices, segment-based pricing, promotions, and coupons.
- Managing shopping carts for logged-in and guest customers.
- Creating orders, capturing item/price snapshots, and orchestrating checkout.
- Managing stock quantities by warehouse, reservations, and stock release.
- Authorization, capture, void, and refund across one or more payment providers.
- Managing fulfillment, packing, shipping, tracking, and delivery.
- Sending email, SMS, and push notifications.
- Managing accounts, addresses, identity, and access control.
- Handling order cancellations, exchanges/returns, refunds, and disputes.
- Reporting on revenue, inventory, behavior, and campaign effectiveness.

### 2.2. Initial Constraints and Assumptions

To make the problem concrete, use the following assumptions. These are simulated figures for the exercise; in a real project, they must be replaced by actual measurements and policies.

| Attribute | Assumption |
|---|---|
| Users | 2 million registered accounts |
| Normal daily concurrency | 20,000 sessions |
| Campaign peak | 100,000 sessions |
| Read/write traffic | Read-heavy, approximately 8:1 |
| Catalog | 1.5 million SKUs, multiple variants |
| Warehouses | 8 physical warehouses and several dropship partners |
| Payment | Two providers, with timeouts and asynchronous callbacks |
| Regions | Serves multiple provinces/cities; plans to expand to new markets |
| Checkout availability | Higher priority than real-time reporting |
| Search | Can tolerate indexing lag of a few seconds |
| Inventory | Must not confirm sales exceeding available quantity per policy |
| Pricing | Created orders must retain price and currency snapshots |
| Reporting | Can lag by several minutes; does not need to run on the transactional database |
| Teams | Four product teams, one platform team, and an operations/security team |

These numbers should not be treated as an automatic justification for using Microservices. They merely establish context for discussing peak load, read/write patterns, consistency, and organizational capability.

## 3. Clarifying Requirements Before Drawing Services

Before splitting services, classify requirements into four groups.

### 3.1. Functional Requirements

Behaviors the system must support:

- Customers search for products by keyword and filters.
- View product details and applicable prices.
- Create, update, and delete shopping carts.
- Check sellable availability and reserve stock.
- Create orders with product/price snapshots.
- Pay, track status, and handle callbacks.
- Cancel orders, refund, and process returns.
- Track shipments and receive notifications.
- Staff manage catalog, pricing, inventory, and orders.
- Staff view reports and perform reconciliation.

### 3.2. Quality Attributes

Quality requirements that need quantification or scenario descriptions:

| Attribute | Questions to Clarify |
|---|---|
| Availability | Can checkout accept a PENDING state when a dependency is temporarily failing? |
| Latency | What are the p95/p99 targets for search, product detail, and checkout? |
| Scalability | Which components experience traffic spikes during campaigns? |
| Consistency | What level of consistency do pricing, inventory, payment, and order require? |
| Security | How are payment data, accounts, and addresses protected? |
| Resilience | Does one payment provider outage halt all checkouts? |
| Maintainability | Can a team modify one capability without deploying the entire system? |
| Observability | Can an order be traced across multiple services? |
| Recovery | What are the RTO/RPO targets for order, payment, and inventory? |
| Compliance | Where are personal data and payment data stored, and for how long? |

### 3.3. Constraints

Explicitly state things that cannot be arbitrarily changed:

- Payment providers require callback signature verification.
- Raw card data must not be stored without appropriate compliance scope.
- Inventory must be reserved with a time limit and released when checkout fails.
- Confirmed orders must preserve the accepted price snapshot.
- Refund operations must have an audit trail.
- The existing system must continue serving traffic during migration.
- Teams do not yet have on-call capacity for too many new runtimes/databases.

### 3.4. Assumptions to Verify

Clearly distinguish fact, assumption, and decision:

- Fact: the current system has one primary database.
- Assumption: the search index can lag by a few seconds.
- Decision: checkout does not query the search index to confirm price or inventory.
- Open question: may a customer place an order when the primary warehouse is unavailable but another warehouse has stock?
- Open question: after how long does a payment authorization expire?
- Open question: when is funds capture performed — at order placement, shipment dispatch, or delivery?

A well-defended architecture starts by clarifying unknowns rather than turning assumptions into formal requirements.

## 4. Domain Analysis and Capability Map

One way to begin is by decomposing by business capability, not by technology names or database tables.

~~~text
E-commerce
  |
  +-- Discover products
  |     +-- Catalog
  |     +-- Search
  |     +-- Recommendation
  |
  +-- Decide what to buy
  |     +-- Pricing
  |     +-- Promotion
  |     +-- Cart
  |
  +-- Purchase
  |     +-- Checkout / Order
  |     +-- Inventory reservation
  |     +-- Payment
  |
  +-- Deliver
  |     +-- Fulfillment
  |     +-- Shipping
  |     +-- Notification
  |
  +-- Support customer
  |     +-- Identity / Customer
  |     +-- Return / Refund
  |     +-- Customer support
  |
  +-- Operate business
        +-- Reporting / Analytics
        +-- Reconciliation
        +-- Administration
~~~

A capability map describes what the organization does. It is not yet a list of Microservices. One capability may belong to a single bounded context or be part of a larger context; one service may implement multiple related capabilities.

### 4.1. Using Event Storming to Explore the Domain

An Event Storming workshop can focus on the "customer buys a product" flow:

~~~text
ProductViewed
  -> ItemAddedToCart
  -> CartCheckedOut
  -> PriceCalculated
  -> InventoryReserved
  -> PaymentAuthorized
  -> OrderConfirmed
  -> ShipmentCreated
  -> ShipmentDelivered
~~~

Then add error branches:

~~~text
InventoryReservationRejected
PaymentDeclined
PaymentResultUnknown
ReservationExpired
PaymentVoided
OrderCancelled
RefundRequested
RefundCompleted
ShipmentFailed
ReturnReceived
~~~

Each event should represent a business occurrence that has already happened. Commands such as `ReserveInventory` or `AuthorizePayment` are requests for action, not successful events. Distinguishing the two gives contracts clear semantics.

### 4.2. Questions When Identifying Bounded Contexts

- Which terms mean different things to different groups?
- Which rules change together?
- Which data has a natural business owner?
- Which transactions must be atomic within the same context?
- Which capabilities have distinct SLOs, scaling profiles, or security requirements?
- Which groups often have to coordinate to change a single rule?
- Can a context provide a stable contract to consumers?

Do not start with "one service per table." The existing database schema often reflects implementation history rather than domain boundaries.

## 5. Proposed Bounded Contexts

An initial decomposition might include:

| Bounded Context | Primary Responsibility | Source-of-Truth Data |
|---|---|---|
| Catalog | Products, variants, categories, content | Product, category, attributes |
| Search | Search indexing and querying | Search projection; not the catalog source |
| Pricing | Applicable price, price list, currency | Price rules and price lists |
| Promotion | Coupons, campaigns, discount eligibility | Campaign, coupon, redemption |
| Cart | Shopping cart, item selection, cart lifecycle | Cart state |
| Order/Checkout | Order, snapshot, checkout workflow | Order, saga state |
| Inventory | Stock, warehouse, reservation | Stock ledger/reservations |
| Payment | Authorization, capture, void, refund | Payment operations |
| Fulfillment | Pick/pack, shipment request, fulfillment status | Fulfillment task |
| Shipping | Carrier integration, label, tracking | Shipment/tracking reference |
| Identity/Customer | Principal, profile, address, consent | Identity/customer profile |
| Notification | Delivery preferences and message status | Notification jobs/status |
| Returns | Return request, inspection, refund decision | Return case |
| Analytics | Reporting projections and aggregates | Derived analytical data |

These are **candidate contexts**; not all of them must become independent deployments. Pricing and Promotion can be combined initially if the same team owns them and their rules and data do not yet require independence. Search is typically a read model built from Catalog/Pricing, not necessarily an independent source of truth for products.

## 6. From Bounded Context to Service Boundary

Only after identifying contexts should you evaluate which contexts require independent deployment.

### 6.1. Criteria for Splitting a Service

A context is a strong candidate when it exhibits multiple factors:

- Has its own domain model and invariants.
- Has a clear owner and source-of-truth data.
- Changes at a different cadence from other contexts.
- Has distinct scaling, SLO, or security requirements.
- Has a contract that can be kept compatible.
- Can be deployed and operated independently.
- Benefits of independence outweigh network, observability, and consistency overhead.

### 6.2. Criteria for Keeping Together or Starting as a Module

- Two capabilities always change together.
- A critical transaction must remain atomic and does not yet have a reasonable saga design.
- They share a tightly coupled business model.
- There is not yet a team/owner capable of operating it separately.
- Load and SLOs do not differ significantly.
- Splitting only introduces extra RPCs or databases without reducing coupling.

### 6.3. Candidate Service Map

~~~text
                    API Gateway / BFF
                            |
          +-----------------+------------------+
          |                 |                  |
          v                 v                  v
      Catalog API       Search API          Cart API
          |                 ^                  |
          v                 |                  |
      Catalog DB      Search Index             |
                            ^                  |
                            |                  |
                    Catalog/Pricing events     |
                                               v
                                         Order Service
                                          /    |    \
                                         /     |     \
                                        v      v      v
                                  Inventory  Payment Fulfillment
                                     |          |         |
                                     v          v         v
                                  Stock DB   Payment DB  Shipment flow
~~~

This diagram is a proposal for debate, not a proven optimal design. The next step is to clarify data flows, ownership, and dependencies.

## 7. Defending Each Boundary with Concrete Rationale

A boundary should be explained using four questions:

1. **Capability:** which business responsibility does the service own?
2. **Ownership:** which data and decisions belong to the service?
3. **Independence:** which change, scaling, or recovery needs to be independent?
4. **Contract:** through which APIs/events do other services interact with it?

Examples:

| Boundary | Reason to Split | Required Evidence | Risks/Costs |
|---|---|---|---|
| Search from Catalog | Search is read-heavy; index can be stale | Query volume, indexing lag, scaling profile | Projection consistency and reindexing |
| Inventory from Order | Stock invariants, reservation concurrency | Oversell incidents, warehouse rules | Saga and reservation lifecycle |
| Payment from Order | PCI/security, provider integration, payment lifecycle | Audit, gateway behavior, refund workflow | Unknown outcomes/reconciliation |
| Fulfillment from Order | Pick/pack has its own lifecycle | Shipment workflow, carrier integration | Order/fulfillment consistency |
| Notification from Checkout | Delivery can be asynchronous | Retry/backlog, provider quotas | Eventual delivery |
| Pricing from Catalog | Prices/campaigns change on a separate policy cadence | Pricing rules, promotion cadence | Price snapshots and rule coordination |

Never write "easier to scale" without identifying which component needs scaling and which metrics prove it. Never write "better security" if services still share credentials and databases.

## 8. Designing the Catalog and Search Boundary

Catalog owns authoritative product information: SKU, name, description, attributes, category, and sellable status. Search serves keyword queries, filters, and relevance ranking. The search index is a projection that can be rebuilt from the authoritative source.

### 8.1. Contract

Catalog emits events when products change:

~~~json
{
  "eventId": "evt-catalog-001",
  "eventType": "ProductPublished",
  "schemaVersion": 1,
  "occurredAt": "2026-11-12T04:00:00Z",
  "aggregateId": "SKU-1001",
  "payload": {
    "sku": "SKU-1001",
    "name": "Wireless Headphones",
    "categoryId": "audio",
    "attributes": {
      "brand": "Example",
      "color": "black"
    }
  }
}
~~~

The Search consumer updates the index. If an event arrives late, search results may not yet reflect the new product; product detail pages still read Catalog to confirm exact status and details.

### 8.2. Why Is Search Not a Source of Truth?

- The search index can be deleted and rebuilt.
- Indexing has lag.
- Mapping/analysis rules can change across versions.
- Some fields are omitted or normalized for querying.
- Query relevance is not a Catalog business rule.

If search returns a discontinued SKU, the add-to-cart/checkout step must verify against the authoritative source.

## 9. Designing the Pricing, Promotion, and Cart Boundary

Pricing calculates applicable prices by customer segment, region, currency, and time. Promotion determines campaign/coupon eligibility. Cart holds customer selections, but should not be the place that decides final pricing.

One way to divide responsibilities:

- Catalog provides product identity and basic attributes.
- Pricing provides quotes or price calculations.
- Promotion provides eligibility/discount decisions, which may be called by Pricing or coordinated via contract.
- Cart holds SKUs, quantities, and user selections.
- Checkout requests price recalculation at order placement and persists a snapshot.

### 9.1. Quote and Snapshot

Prices in a cart may change before checkout. Therefore, Cart may display quoted prices and quote expiration if needed, but Order must persist the accepted snapshot at order creation time:

~~~json
{
  "sku": "SKU-1001",
  "quantity": 2,
  "unitPriceMinor": 1250000,
  "currency": "VND",
  "discountMinor": 100000,
  "priceVersion": "price-2026-11-12-07"
}
~~~

Values are illustrative. The snapshot must retain enough information to explain the total amount later: unit price, discount, taxes/fees per policy, currency, rule version or reference, and calculation timestamp.

### 9.2. Questions to Defend the Boundary

- Is Promotion an independent context or just a module inside Pricing?
- Does coupon redemption need to be atomic with the order, or can coupons be reserved beforehand?
- Does a campaign have a system-wide usage limit?
- Is the price locked when added to the cart or when creating the order?
- When a campaign changes between quote and checkout, how is the customer handled?

If independence is not yet required, starting with a combined Pricing/Promotion module reduces distributed transactions. Split later when rules, ownership, and scaling profiles diverge sufficiently.

## 10. Should Cart and Order Be One Service?

Cart and Order are closely related but have different lifecycles.

**Cart**:
- Changes frequently.
- Can exist with incomplete data.
- Can belong to a guest session.
- Can expire or be abandoned.
- Requires fast operations, optimized read/write, and cart merging.

**Order**:
- Is a transaction record after customer confirmation.
- Requires snapshots of items, prices, and necessary customer details.
- Has lifecycle, audit, and retention requirements.
- Must not be arbitrarily mutated after confirmation.
- Triggers inventory, payment, and fulfillment workflows.

Both capabilities can start in the same deployment, but they require separate models and state transitions. When change cadence, SLOs, or ownership diverge, deployments can be split.

### 10.1. Cart-to-Order Handoff

Checkout sends the cart version or confirmed contents; Order creates an immutable snapshot according to business rules. After order creation succeeds, the cart can be marked checked out or cleared per policy. If duplicate requests arrive due to client retries, an idempotency key must prevent creating two orders.

Order Service should not directly query Cart DB, nor should Cart mutate Order DB. Use contracts and define the point of ownership transfer.

## 11. Order and Inventory: A Critical Boundary

Order is the source of truth for order status. Inventory is the source of truth for stock and reservations. The two services must coordinate without sharing tables.

### 11.1. Reservation Instead of Stock Check Only

A "check available" followed by "decrement" has a race condition: two concurrent checkouts both see 1 item remaining and both place orders. Inventory needs an atomic reserve operation:

~~~text
available = 1

Request A: reserve 1 -> success
Request B: reserve 1 -> rejected

Do not do:
A: check available -> 1
B: check available -> 1
A: decrement
B: decrement
~~~

A reservation has an ID, order reference, expiry, and state. When Payment declines or the workflow is cancelled, Order sends a release command. When the order proceeds to fulfillment, the reservation can be committed/consumed according to policy.

### 11.2. Do Not Hold Transactions Across Services

Order must not open a database transaction, call Inventory over HTTP, and wait for Payment. Each service commits local state; a saga coordinates the steps. If strong consistency is needed for a SKU's quantity, the invariant must be protected inside Inventory via conditional updates, locking, or an appropriate concurrency mechanism.

### 11.3. Saga Example

~~~text
Create Order PENDING
       |
       v
Reserve Inventory
       |
       +---- reject ----> Cancel Order
       |
       v
Authorize Payment
       |
       +---- decline ---> Release Reservation ---> Cancel
       |
       +---- unknown --> Reconcile Payment
       |
       v
Confirm Order
       |
       v
Publish OrderConfirmed
~~~

Compensation can release a reservation or void an authorization. Not every side effect is fully reversible; if capture or delivery has already occurred, a separate refund/return workflow is required.

## 12. Why Is Payment an Independent Context?

Payment typically has distinct lifecycle, security, and audit requirements:

- Authorization, capture, void, refund.
- Idempotency and duplicate transaction prevention.
- Callback/webhook signature verification.
- Provider reconciliation.
- Timeouts with unknown outcomes.
- Tokenization and payment method reference management.
- Data access controls and audit trail.
- Multi-provider integration and routing by payment method.

Payment Service owns transaction states and external references. Order only stores `paymentId`, amount snapshot, and the outcomes needed for the order workflow.

### 12.1. A Timeout Is Not a Decline

If the gateway authorized the transaction but the response was lost, Payment must represent `UNKNOWN` or `RECONCILIATION_REQUIRED`. Retrying with a new key can create a duplicate charge. Order stays in a processing state and does not assume failure until the outcome is verified.

### 12.2. Separating Payment From Order Does Not Mean Calling Payment Everywhere

Other business services should interact via the Payment API or appropriate contracts. Do not let every team integrate directly with gateways, because when a provider changes protocols or security policies, multiple services would need simultaneous updates.

## 13. Fulfillment, Shipping, and Returns

Fulfillment starts once an order is approved for execution. It can manage pick/pack, warehouse allocation, packing, and creating shipment requests. Shipping manages carriers, labels, tracking, and transit status. Returns manages return requests, receipt, inspection, and refund decisions.

At small scale, you can start with a Fulfillment context containing shipping integration. Split Shipping when carrier integrations, tracking volume, SLAs, and ownership diverge sufficiently. Returns can reside within Order/Support initially, but once it has distinct inspection, restocking, and refund rules, it can become its own bounded context.

### 13.1. Why Not Merge All Post-Purchase Flows Into Order?

Order needs to know the overall transaction status. However, shipments, returns, and refunds each have their own lifecycles and events. Stuffing all rules into Order makes the aggregate oversized, forces multiple teams to modify it concurrently, and complicates operations. Order can retain references/aggregated status while each context owns its own details.

## 14. Identity and Customer Data

Identity is responsible for principals, authentication, credentials, and token lifecycles. Customer context can manage profiles, addresses, consent, and preferences. These two parts may share a provider or be split depending on security and domain needs.

Some data, such as the shipping address, must be snapshotted into the order at confirmation time so later profile edits do not alter historical transaction records. Order stores only the required data and complies with retention/privacy policies.

Do not use email or phone number as an internal key across services when a stable `customerId` can be used. Access control must be enforced at each boundary; an API gateway does not replace business-level authorization inside services.

## 15. Notification and Analytics

Notification is a retryable delivery workload with provider quotas and its own delivery states. Checkout must not wait for email delivery to finish before confirming an order. Order emits an event; Notification creates a job and processes it asynchronously.

Analytics requires aggregation queries and large data scans; heavy reporting must not run against the transactional databases of Order or Inventory. It can ingest events/CDC, build a warehouse/read model, and accept published latency.

### 15.1. Reporting Is Not the Transactional Source of Truth

If revenue reports lag by a few minutes, that is an acceptable trade-off under the assumptions. For financial reconciliation, the authoritative transaction source and reconciliation process must be used; never rely on an eventually consistent dashboard as the final basis for refunds.

## 16. Context Map and Dependency Direction

A context map can describe provider/consumer relationships:

~~~text
Catalog ---------> Search Projection
   |
   v
Pricing <-------- Promotion
   |
   v
Cart -----------> Order/Checkout
                       |
               +-------+-------+
               |               |
               v               v
           Inventory         Payment
               |               |
               +-------+-------+
                       |
                       v
                  Fulfillment
                       |
                       v
                    Shipping

Order / Payment / Fulfillment
             |
             v
        Notification
             |
             v
          Customer

Domain Events / CDC
        |
        v
    Analytics
~~~

The diagram should be refined based on actual business flows. For example, Promotion may be called by Pricing, or both capabilities may reside in the same context. Search consumes projections from Catalog and Pricing; Analytics consumes data from multiple sources. Every arrow should specify API/event, owner, consistency, and failure behavior.

### 16.1. Avoiding Circular Dependencies

If Catalog calls Pricing, Pricing calls Promotion, and Promotion calls Catalog within the same request, a cycle easily forms. Consider:
- Which data needs to be snapshotted into the quote?
- Can events be published to update projections?
- Can a rule be moved to its proper bounded context?
- Is an orchestration use case needed instead of three services calling each other in a circle?

Cyclic dependency graphs are not always wrong, but synchronous cycles on the critical path hinder deployment, debugging, and recovery.

## 17. Designing Inter-Service Contracts

Each service should publish contracts tailored to consumer needs, rather than exposing database entities.

### 17.1. API Contract

Example Inventory API:

~~~http
POST /api/v1/reservations
Idempotency-Key: reserve-order-9001
Content-Type: application/json

{
  "reservationId": "res-order-9001",
  "orderId": "order-9001",
  "items": [
    {"sku": "SKU-001", "quantity": 2}
  ],
  "expiresAt": "2026-11-12T04:15:00Z"
}
~~~

Response:

~~~json
{
  "reservationId": "res-order-9001",
  "status": "RESERVED",
  "expiresAt": "2026-11-12T04:15:00Z"
}
~~~

Contracts must define validation, error codes, timeout expectations, idempotency, authorization, versioning, and expiry semantics.

### 17.2. Event Contract

`OrderConfirmed` might look like:

~~~json
{
  "eventId": "evt-order-9001",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-12T04:10:00Z",
  "aggregateId": "order-9001",
  "correlationId": "checkout-9001",
  "payload": {
    "orderId": "order-9001",
    "customerId": "customer-100",
    "totalMinor": 2500000,
    "currency": "VND"
  }
}
~~~

Events should carry only the data consumers need and are permitted to use. Do not serialize entire JPA entities or unnecessary personal data.

### 17.3. Versioning and Compatibility

- Add optional fields with clear semantics.
- Older consumers must handle unknown fields per schema policy.
- Do not change the meaning of existing fields while keeping the same version.
- Breaking changes require a migration plan or a new version.
- Contract tests must run on both provider and consumer sides.
- Deprecations must have a timeline and telemetry confirming consumers have migrated.

## 18. Choosing Synchronous vs. Asynchronous Communication

| Scenario | Suggested Communication | Rationale |
|---|---|---|
| Product detail needs fast response | HTTP/gRPC | Synchronous query with clear latency |
| Search query | HTTP | Must return results directly |
| Add to cart | HTTP | Client needs operation feedback |
| Reserve inventory | HTTP or command/reply | Depends on latency and workflow |
| Payment authorization | HTTP with timeout/idempotency or async command | Gateway can be slow or return unknown outcome |
| OrderConfirmed notification | Event | Does not block checkout |
| Search indexing | Event | Projection can lag |
| Analytics ingestion | Event/CDC/batch | Isolates analytical read workload |
| Shipment tracking updates | Webhook/event | Updates arrive asynchronously |

Do not pick a broker simply because Microservices "must be event-driven." Messaging introduces schema, ordering, replay, DLQ, and observability costs. HTTP also has timeout, retry, and temporal coupling costs. Choose based on semantics.

## 19. Data Ownership and Consistency

A fundamental rule: **every piece of business data has one authoritative owner**. Other services may keep caches, snapshots, or read models, but must recognize that data as a copy.

| Data | Source of Truth | Copies/Consumers May Hold |
|---|---|---|
| Product details | Catalog | Search index, product cache |
| Price rules | Pricing | Quote snapshot, cache |
| Coupon eligibility/redemption | Promotion | Checkout result/reference |
| Cart | Cart | Controlled client cache |
| Order state | Order | Customer order read model |
| Stock/reservation | Inventory | TTL-bound availability cache |
| Payment transaction | Payment/provider reconciliation | Order payment summary |
| Shipment tracking | Shipping/carrier integration | Order tracking projection |
| Notification status | Notification | Support read model |
| Analytics aggregates | Analytics pipeline | Dashboard/cache |

### 19.1. Where Is Strong Consistency Needed?

Maintain strong consistency within a bounded context where invariants must be atomic:

- Do not reserve beyond available quantity.
- Do not create two payment operations with the same idempotency key.
- Do not confirm an order before workflow conditions are met.
- Do not apply a coupon beyond its limit if the rule requires an atomic quota.

### 19.2. Where Is Eventual Consistency Acceptable?

Eventual consistency can be accepted for:

- Search index updates after product changes.
- Analytics dashboards.
- Notification delivery status.
- Order tracking projections.
- Customer activity feeds.

Maximum lag must be defined based on user experience and operations. "Eventual" does not mean unbounded time or lacking backlog detection.

## 20. Saga and Compensation for Checkout

A workflow might proceed as:

1. Create Order `PENDING`.
2. Reserve Inventory.
3. Authorize Payment.
4. Confirm Order.
5. Emit `OrderConfirmed`.
6. Fulfillment receives execution request.

If Payment declines, release the reservation and cancel the order. If Payment times out, the `UNKNOWN` state requires reconciliation. If authorization succeeds but order confirmation fails, void the authorization. If capture has occurred, a refund may be required per policy.

### 20.1. Choosing Orchestration or Choreography

**Orchestration**: An Order/Saga coordinator manages sequencing, timeouts, retries, and compensation. Workflow state is easy to inspect, though the coordinator takes on extra responsibility.

**Choreography**: Services react to each other's events. Reduces central coordination, though workflows can become hard to trace with many events/consumers and error branches.

For checkout involving financial steps and critical reservations, orchestration is typically easier to reason about. However, choreography can be used for notifications, search indexing, and analytics since those consumers do not determine checkout outcomes.

### 20.2. Outbox and Inbox

Transactional outbox writes business state and event intent in the same local transaction; a relay publishes after commit. Consumers use inbox/deduplication or idempotent handling to tolerate duplicate delivery.

Never assume a broker guarantees end-to-end exactly-once delivery. Every side effect requires idempotency and replay handling.

## 21. Non-Functional Design: Scale and Isolation

Identify workload profiles:

- Search: read-heavy, CPU/IO for indexing and ranking.
- Catalog admin: fewer writes, needs product state consistency.
- Cart: many small operations, data can be ephemeral/TTL-based.
- Checkout: latency-sensitive, many dependencies, requires correctness.
- Inventory: contention on hot SKUs, transaction concurrency.
- Payment: provider-dependent, timeouts, and audit.
- Analytics: heavy scans/aggregations, can be batched.
- Notification: bursty, queue-backed, provider quotas.

Design independent scaling from evidence. Do not scale services individually just because they are separate services.

### 21.1. Noisy Neighbors and Hot Keys

A best-selling SKU can create contention in Inventory. A campaign can spike Pricing/Promotion load. An enterprise tenant can generate heavy reports. Needed controls:
- Workload-based quotas/concurrency limits.
- Appropriate caching/read replicas.
- Partitioning or sharding when justified by measurements.
- Queues and bounded worker pools.
- Rate limiting and backpressure.
- Dashboards by service, SKU cohort, or tenant tier where cardinality permits.

### 21.2. Blast Radius

A Search failure should not prevent checkout from creating orders if the customer already has the SKU or accesses product details via another path and required data remains available. A Notification failure must not roll back payment. An Analytics query must not saturate the Order DB. These isolation requirements must be tested.

## 22. Security Boundaries

Protect according to data owner and trust boundaries:

- The gateway authenticates requests, but services still enforce appropriate authorization.
- Service-to-service identities have least-privilege audience/scopes.
- Payment holds provider credentials and sensitive transaction data.
- Inventory permits only authorized callers to reserve/release.
- Order verifies customer/tenant permissions before displaying orders.
- Event broker enforces ACLs by producer/consumer.
- Webhooks must verify signatures, timestamps, and prevent replay.
- Secrets must never appear in source code, logs, or event payloads.
- PII has retention, masking, and deletion policies.
- Audit logs record critical actions such as capture, void, refund, and stock adjustments.

Splitting services only improves security when credentials, network access, authorization, and data are also isolated. Multiple services sharing one privileged database user may provide no real security boundary improvement.

## 23. Team Ownership and Conway's Law

A good service boundary requires someone owning the capability, contracts, data, and production behavior.

Example organization:

| Team | Owned Capabilities | Operational Responsibility |
|---|---|---|
| Discovery | Catalog, Search | Product publication, search indexing |
| Commerce | Cart, Pricing/Promotion | Quote and cart workflow |
| Checkout | Order, saga coordination | Order lifecycle, checkout SLO |
| Supply | Inventory, Fulfillment | Reservation, warehouse flow |
| Payments | Payment, reconciliation | Provider integration, audit/refund |
| Platform | Runtime, CI/CD, observability | Paved road and shared platform |

This is only one organizational option. For smaller teams, Discovery and Commerce can be merged, or Order/Checkout kept with one team. There is no need for one team per service.

### 23.1. Protecting Boundaries Through Ownership

- Who decides schemas and APIs?
- Who is on-call when a service fails?
- Who has release authority?
- Who handles breaking changes?
- Who is accountable for SLOs?
- Through which channel do consumers get support?
- During cross-service incidents, who coordinates?

A service without an owner or without staff able to operate it may be a candidate to keep in a modular monolith or reassign to a capable team.

## 24. Architectural Options to Compare

Do not compare only different Microservices diagrams. Include less distributed alternatives in the analysis.

### Option A — Modular Monolith

A single deployment containing Catalog, Pricing, Cart, Order, Inventory, Payment, and Fulfillment modules with clear module interfaces and data ownership. A physical database/schema can be shared while logically separating access permissions.

**Pros:** simple internal transactions, easier debugging, low deployment overhead, suitable for small teams.

**Cons:** per-module scaling and releases are constrained by a shared deployment; runtime failures can have wide impact; ownership can erode if module boundaries are not enforced.

### Option B — Domain-Oriented Microservices

Bounded contexts have separate services, databases, and contracts; cross-service workflows use APIs, events, and sagas.

**Pros:** scaling, deployment, and recovery per capability; clear ownership when aligned with team structure.

**Cons:** network failures, eventual consistency, contract evolution, distributed tracing, and more complex platform and on-call operations.

### Option C — Technical-Layer Split

For example, one frontend service, one backend service, one database service, and one integrations service.

**Pros:** may fit technology-specialized teams at small scale.

**Cons:** every business change crosses multiple layers/teams; backend or database becomes a bottleneck; boundaries do not necessarily reflect the domain.

### Option D — Workload-Based Hybrid

Keep most business logic in one or a few modular services; split out Search, Payment, Inventory, or Analytics where clear independence requirements exist.

**Pros:** pay distributed-system costs only where measurable benefits exist.

**Cons:** requires managing boundaries between internal modules and external services; architecture can become complex without consistent conventions.

### 24.1. Comparison Matrix

| Criterion | Modular Monolith | Domain Microservices | Technical-Layer Services | Hybrid |
|---|---|---|---|---|
| Deployment independence | Lower | High with good contracts | Often low per feature | Per extracted capability |
| Internal transactions | Simple | Local transactions + saga | Can be difficult | Combined |
| Operations | Fewer components | Many components | High cross-layer dependency | Moderate |
| Independent scaling | Limited | Good per service | Poor alignment with workload | Selective |
| Ownership | Easy to centralize | Clear if teams align | Prone to multi-team handoffs | Can be clear |
| Best fit | Small team, evolving domain | Multiple independent capabilities | Certain specialized orgs | Incremental evolution |

No single column wins every criterion. The choice must align with identified constraints and goals.

## 25. Proposing a Target Option

Given the exercise assumptions, a target architecture could be:

- **Catalog** owns the product master and emits change events.
- **Search** maintains an independent, rebuildable index/projection.
- **Pricing/Promotion** can start as a shared context or module; split only when rules/ownership/scale demand it.
- **Cart** holds user state and passes confirmed contents to checkout.
- **Order/Checkout** owns order snapshots and sagas.
- **Inventory** owns warehouse stock and reservations.
- **Payment** owns the payment lifecycle and provider integrations.
- **Fulfillment/Shipping** can share a context initially; split by carrier/workload when needed.
- **Notification** consumes events and handles delivery independently.
- **Analytics** consumes events/CDC and builds read models/warehouse tables.
- **Identity/Customer** has appropriate ownership and security boundaries; do not let arbitrary services query profile tables directly.

This is a baseline for discussion. Not everything needs to be extracted at once. A roadmap might keep Cart, Pricing, and Promotion in a modular commerce service while extracting Search, Payment, and Inventory first due to clearer differences in workload, security, and consistency.

## 26. Defending Decisions with ADRs

An ADR should state context, decision, alternatives, consequences, and evidence.

~~~markdown
# ADR-001: Extract Inventory as a Bounded Service

## Context
Inventory has reservation concurrency and warehouse-specific rules.
Checkout peak load can contend on hot SKU stock.
Order currently accesses stock tables directly.

## Decision
Inventory owns stock and reservations.
Order sends ReserveInventory commands via contract.
Inventory emits ReservationReserved/Rejected events.
Other services are prohibited from writing directly to the Inventory database.

## Alternatives
A. Keep stock inside the Order module.
B. Extract Inventory service.
C. Use a managed inventory platform.

## Rationale
Data ownership and concurrency boundaries reside within Inventory.
Extraction enables protecting stock invariants and scaling independently.

## Consequences
Checkout requires sagas, idempotency, and compensation.
Reservation expiry and backlogs must be monitored.
Adds network failure modes and deployment cost.

## Review triggers
Peak traffic increases, reservation contention changes,
or the team lacks capacity to operate the service.
~~~

This is an illustrative ADR template. A real ADR should attach contention metrics, incident data, workload profiles, SLOs, and operational costs.

### 26.1. Argument Structure for Any Boundary

The following table can be used:

| Argument Element | Question to Answer |
|---|---|
| Problem | What is currently causing pain? |
| Domain | Which capabilities and invariants belong to the service? |
| Data | Who is the source of truth? |
| Change | Which changes need to be independent? |
| Runtime | Are there distinct scaling or recovery needs? |
| Contract | How do consumers call or receive data? |
| Alternatives | Could it stay a module or use a managed service? |
| Cost | How much do extra deployments, DBs, on-call, and observability cost? |
| Risk | What are the consistency, availability, security, and migration risks? |
| Evidence | Which metrics, tests, or incidents support the decision? |
| Revisit | Which conditions would trigger revisiting the decision? |

## 27. Common Critiques and How to Respond

### Critique 1: "Why not keep a monolith? Microservices are too complex."

The response should acknowledge that distributed complexity is real. Only split when there is a demonstrable need for independent scaling, release, ownership, security, or fault isolation. If evidence is insufficient, a modular monolith is reasonable. Specify which capabilities genuinely need extraction first.

### Critique 2: "Why not split every feature into its own service?"

One service per feature creates excessive network calls, databases, and team overhead. Rules that change together should stay close together. Cite bounded context criteria and change coupling to justify this.

### Critique 3: "Why isn't Inventory inside Order? Placing an order must deduct stock."

Order coordinates checkout; Inventory owns stock invariants and reservations. Both domains coordinate via a saga; ownership does not mean one domain must manage the entire workflow. Merge them only if scale and consistency requirements show the distributed boundary is not worth its cost.

### Critique 4: "Search could just read directly from the Catalog database for speed."

Direct reads couple schemas and load. The search index is a read model; use projections or appropriate APIs. If low latency is needed, optimize indexing/caching and measure freshness rather than bypassing data ownership.

### Critique 5: "Why doesn't Payment update the Order DB directly after a callback?"

Payment owns transaction states; Order owns order states. The callback updates Payment, which then emits an event or sends the result via contract. If Payment writes to Order DB, ownership and transaction boundaries break, complicating migrations and incidents.

### Critique 6: "Does splitting into many services automatically make the system more secure?"

Not automatically. Security requires workload identities, authorization, least privilege, secret isolation, and auditing. If all services share a single credential/database user, boundaries exist only on paper.

### Critique 7: "Can we retry every network error?"

No. Timeouts after side effects can yield an `UNKNOWN` outcome. You need idempotency keys, query/reconciliation, bounded retries, and compensation. Blind retries can cause duplicate payments or overselling.

### Critique 8: "Does a new service really reduce cost?"

Bring TCO into the argument: compute, DB, pipelines, monitoring, on-call, security patching, hiring, and migration. If a service offers no measurable benefit, keeping it as a module may be better.

## 28. Migration Plan From the Current System

Avoid a big-bang rewrite. Use the Strangler pattern to migrate one capability at a time.

### Phase 1 — Inventory and Protect Module Boundaries

- Build a dependency map of the monolith.
- Identify tables and rules owned by each domain.
- Separate packages/modules and forbid cross-repository database access.
- Add characterization tests and business flow tests.
- Measure baseline latency, errors, and DB load.

### Phase 2 — Extract Read-Heavy Projections

- Build the Search index from Catalog events/CDC.
- Route search queries to the Search API.
- Monitor indexing lag and rebuild procedures.
- Offload search/reporting queries from the transactional database.

### Phase 3 — Extract Payment or Inventory by Risk Profile

- Choose capabilities with distinct ownership, security, or concurrency needs.
- Design contracts and idempotency.
- Use adapters/facades inside the monolith where needed.
- Migrate data incrementally.
- Use canary traffic and perform reconciliation.

### Phase 4 — Migrate the Order/Checkout Workflow

- Separate order state and saga state.
- Implement outbox/inbox.
- Execute inventory reservation and payment authorization via contracts.
- Test compensation and `UNKNOWN` states.
- Shift traffic by cohort.

### Phase 5 — Extract Remaining Capabilities Based on Evidence

- Fulfillment/Shipping once lifecycles and workloads diverge enough.
- Notification as an asynchronous consumer.
- Analytics into a pipeline/warehouse.
- Pricing/Promotion once domain and ownership are clear.

### 28.1. Data Migration Rules

- Maintain a single source of truth at every phase.
- Never allow two services to write the same data without an explicit protocol.
- Use backfill, CDC, or checkpointed event replay.
- Verify counts, checksums, and business invariants.
- Cut over reads before writes where appropriate.
- Use dual-read/compare within safe bounds.
- Maintain cutover, rollback plans, and old-data retention windows.
- Remove old access paths after verification.

## 29. Testing the Chosen Architecture

A diagram does not prove a system works. Tests are required:

### 29.1. Domain Tests

- Order snapshots preserve correct price/currency.
- Inventory never reserves beyond available stock.
- Coupons never exceed quota rules.
- Payment operations never process duplicate idempotency keys.
- Order state never regresses when stale events arrive.

### 29.2. Contract Tests

- Search consumer reads `ProductPublished`.
- Order calls Inventory with valid requests.
- Payment callbacks/events match schema and signature semantics.
- Fulfillment receives `OrderConfirmed`.
- Old consumers handle new schemas per compatibility policy.

### 29.3. Workflow Tests

- Happy-path checkout.
- Inventory rejection.
- Payment decline.
- Payment timeout when provider already authorized.
- Duplicate callbacks/events.
- Reservation expiry.
- Broker downtime/outbox backlog.
- Compensation retry failure.
- Order Service restart mid-saga.

### 29.4. Non-Functional Tests

- Load-test search and checkout independently.
- Hot SKU contention.
- Slow payment provider.
- Notification backlog does not slow down checkout.
- Analytics queries do not saturate the transactional database.
- Failure of one service does not halt independent capabilities.
- Database restore and event replay can be executed successfully.

## 30. Observability and Operations

An order must carry a correlation ID across all steps:

~~~text
API Gateway
   |
   v
Order / Saga
   |----> Inventory reservation
   |----> Payment authorization
   |----> Order confirmation
   |----> Fulfillment
   |----> Notification
~~~

Metrics to monitor:

| Context | Metrics |
|---|---|
| Catalog | publish rate, update errors |
| Search | query latency, indexing lag, zero-result rate |
| Pricing/Promotion | quote latency, calculation errors, coupon rejection |
| Cart | active carts, update errors, expiry |
| Order | creation success, pending age, saga duration |
| Inventory | reserve success/reject, hot SKU contention, expiry |
| Payment | authorize/decline/unknown, provider latency, refund backlog |
| Fulfillment | pick/pack time, task backlog |
| Shipping | label errors, tracking freshness |
| Notification | queue age, provider failures, delivery status |
| Analytics | ingestion lag, freshness, job duration |

Do not include high-cardinality labels like `orderId`, `customerId`, or `SKU` in every metric. Use traces/logs with appropriate access control and retention for detailed querying.

## 31. Architecture Review Defense Checklist

### Context and Requirements

- [ ] Business capabilities and purchasing flows are described.
- [ ] Facts, assumptions, constraints, and open questions are distinguished.
- [ ] Quality attributes have concrete scenarios and measurable targets.
- [ ] Peak workloads and data consistency requirements are documented.

### Domain and Ownership

- [ ] Bounded contexts have clear language, rules, and owners.
- [ ] Every core dataset has one source of truth.
- [ ] Search/reporting projections are not confused with transactional data.
- [ ] Service boundaries are justified by domain/change/scale/security needs.
- [ ] Capabilities that should stay merged or remain modules have been evaluated.

### Communication and Consistency

- [ ] API/event contracts have owners and versions.
- [ ] Sync vs. async is chosen based on semantics and latency.
- [ ] Sagas have state, idempotency, compensation, and reconciliation.
- [ ] No cross-service database writes exist.
- [ ] Timeouts, retries, duplicates, and out-of-order messages are handled.
- [ ] Eventual consistency has explicit freshness expectations.

### Operations and Security

- [ ] SLOs, capacity, and blast radius are defined.
- [ ] Service identities, least privilege, secret isolation, and audits are in place.
- [ ] Tracing, logs, metrics, and runbooks exist.
- [ ] Backup/restore and data migration plans exist.
- [ ] Owning teams have deploy/on-call capability or a clear support model.

### Decision Rationale

- [ ] At least one alternative option has been analyzed.
- [ ] Benefits and costs are presented in a balanced manner.
- [ ] Key assumptions have supporting evidence or a measurement plan.
- [ ] ADRs record context, decision, alternatives, and consequences.
- [ ] Revisit triggers are defined for changes in load, team, or business.

## 32. Main Assignment: Submitting the Architecture Dossier

Learners must prepare a dossier suitable for review by another team.

### Deliverable 1 — Context Map

- Bounded contexts.
- Upstream/downstream relationships.
- Data and contract owners.
- Sync/async dependencies.

### Deliverable 2 — Service Decomposition

For each service/module, document:

- Responsibilities.
- Invariants.
- Data ownership.
- APIs/events.
- Scaling profile.
- SLOs.
- Team owner.
- Rationale for splitting or keeping together.

### Deliverable 3 — Workflow Design

Diagram at least three flows:

1. Search and product detail.
2. Checkout with inventory reservation and payment authorization.
3. Order cancellation/refund/return.

Each flow must illustrate success, timeout, retry, and compensation.

### Deliverable 4 — Architecture Decision Records

Write at least three ADRs:

- Should Inventory be split from Order?
- Is Search a separate service or a read model inside Catalog?
- Should Pricing and Promotion be combined or separate?

Each ADR must document at least one alternative and its consequences.

### Deliverable 5 — Migration Plan

- Order of capability extraction.
- Data synchronization approach.
- Cutover/rollback strategy.
- Tests and metrics.
- Risks and accountable owners.

### Deliverable 6 — Defense Presentation

Prepare a brief presentation covering:

1. Context and problem statement.
2. Domain boundaries.
3. Target diagram.
4. Two critical workflows.
5. Contested decisions.
6. Trade-offs and costs.
7. Migration plan.
8. Open risks and measurement plan.

## 33. Extended Defense Questions

1. If the company only has eight backend engineers, would you deploy twelve services immediately? Why or why not?
2. If the search index lags by 30 seconds, is checkout behavior affected?
3. If a SKU has one final unit in stock and two checkouts run concurrently, what does Inventory guarantee?
4. If a payment provider times out after authorizing, who owns reconciliation?
5. If Pricing and Promotion change together in 80% of PRs, should they be split into two services?
6. If Reporting needs complete order data, would you supply it via API, events, CDC, or a warehouse?
7. If a shipment has been delivered but Order Service has not yet received the event, which state is the source of truth?
8. If a customer changes their address after placing an order, which snapshot is preserved?
9. If a team lacks capacity to be on-call for a separate service, should boundaries change?
10. If traffic increases tenfold only on Search, which design scales it without scaling the checkout database?
11. If expanding to a new market with data residency requirements, which contexts must change?
12. If one service is compromised, what data and permissions could be accessed?
13. If the broker experiences a 20-minute outage, how can the outbox/backlog be recovered?
14. If the business moves from one warehouse to multiple warehouses, does the Inventory boundary still hold?
15. When should two previously split services be merged back together?

## 34. Sample Decision Defense Template

An architectural argument should follow this structure:

**Context:** describe the observed requirement or problem.

**Proposed Boundary:** state the capabilities, data, and invariants belonging to the service.

**Evidence:** workload metrics, incidents, change coupling, SLOs, or policies.

**Alternatives:** state a less distributed option and another alternative.

**Rationale:** explain the most important benefit in this context.

**Trade-offs:** explicitly note consistency, latency, cost, security, and operational overhead.

**Mitigation:** contracts, sagas, observability, automation, and migration plan.

**Revisit Triggers:** specify what changes would invalidate the decision.

Short argument example:

> We propose splitting Inventory from Order because reservations and stock availability have distinct invariants, contention concentrates on hot SKUs, and they must be protected from unrelated checkout load. Inventory will be the single source of truth for stock; Order sends reservation commands and observes outcomes via contract. Keeping them in the same module reduces network overhead and can still fit small teams, but currently it entangles stock and checkout ownership. Splitting the service introduces eventual consistency and requires sagas, idempotency, expiry, and reconciliation; we accept this cost to protect stock invariants and enable independent scaling. If workload or team ownership changes, the boundary will be reviewed.

This is an example of reasoning style, not the only valid answer. Another valid answer could keep Inventory in a modular monolith if it proves that transactions, team structure, and current scale do not yet warrant independent deployment.

## 35. Conclusion

Decomposing an e-commerce system is not an exercise in counting features and turning each into a Microservice. Start from **domains, capabilities, invariants, data ownership, and value streams**; only then decide which modules need independent deployment. Search may split because its read workload and projections differ from Catalog. Inventory may split because stock/reservations have distinct invariants and concurrency. Payment may split due to transaction lifecycles, provider integrations, and security. However, Pricing/Promotion, Cart/Checkout, or Fulfillment/Shipping may need to start together until evidence proves a need for independence.

A sound boundary choice must explain who owns the data, which contracts consumers use, how consistency works, what happens on failure, and which team is accountable. It must also compare against modular monolith or hybrid alternatives, account for operational costs, and provide a safe migration path.

When defending an architecture, present **evidence, assumptions, alternatives, benefits, and trade-offs**. Architectures evolve as traffic, domains, teams, or security requirements change. What matters is that today's decision has clear reasoning, is verifiable, and includes explicit triggers for revisiting it.