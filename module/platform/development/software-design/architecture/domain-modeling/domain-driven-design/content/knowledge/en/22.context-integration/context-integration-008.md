# Deciding Which Information to Sync and Acceptable Latency

When Bounded Contexts exchange data, a key design decision is **which information needs to move to another context, when it should move, and how stale a consumer can tolerate that data being**. Syncing too much tightly couples contexts together and forces processing large volumes of data. Syncing too little or too slowly can cause business decisions to rely on outdated facts.

Domain-Driven Design (DDD) encourages each Bounded Context to own the model and data it is responsible for. Consumers may keep copies for reading, yet copies do not automatically become authoritative sources. When designing synchronization, distinguish reference data, point-in-time transaction snapshots, and data that must be freshly confirmed at decision time.

This lesson helps answer four questions:

1. Which context is the authoritative source for each piece of information?
2. Which attributes does the consumer truly need and for what purpose?
3. How fresh must the information be at the moment of use?
4. How does the system behave when data arrives late, duplicated, out of order, or fails to arrive?

## 1. Syncing Data Does Not Mean Sharing Ownership

Suppose an e-commerce system has these contexts:

- **Customer Context** owns customer profiles, contact details, and membership tiers.
- **Catalog Context** owns product details, descriptions, and categories.
- **Pricing Context** owns price lists, promotions, and pricing rules.
- **Inventory Context** owns sellable stock quantities, reservations, and warehouse locations.
- **Order Context** owns orders and snapshots of terms accepted at order placement.

Order Context may need customer, product, pricing, and inventory data. That does not mean Order Context is allowed to edit customer profiles, change catalog prices, or deduct stock directly. It only needs the data or decision outcomes from the corresponding owning context to fulfill its use case.

~~~mermaid
flowchart LR
    Customer[Customer Context] -->|Customer profile event| Order[Order Context]
    Catalog[Catalog Context] -->|Product description event| Order
    Pricing[Pricing Context] -->|Price quote| Order
    Inventory[Inventory Context] <-->|Reservation command/result| Order
    Order -->|Order placed event| Billing[Billing Context]
~~~

This diagram illustrates possible flows. Actual relationships must be defined by business rules, especially regarding who owns decisions and data. Not every arrow requires continuous data replication.

### Identify the Authoritative Source per Attribute

Do not merely ask "which context owns Customer?"—ask specifically "which context decides whether an email is verified?", "which context owns the shipping address selected for an order?", or "which context confirms available credit?"

| Information | Typical Authoritative Source | What Consumers May Store |
|---|---|---|
| Customer name and contact profile | Customer Context | Read copy for display or search |
| Email verification status | Customer/Identity Context per system split | Latest status with timestamp or version |
| Product description and images | Catalog Context | Projection for product listings |
| Active selling price | Pricing Context | Time-bounded cache or confirmed quote |
| Approved price on an order | Order Context after placement | Immutable transaction snapshot |
| Reservable inventory | Inventory Context | Reference projection; reservation decisions stay with Inventory |
| Order status | Order Context | Status copy for Billing, Shipping, or UI |
| Captured payment amount | Payment Context | Published payment facts; consumers never modify the ledger |

The authoritative source can vary by bounded context and workflow. For instance, Customer Context owns a customer's default profile address, yet when a customer picks a shipping address for an order, Order Context stores a snapshot of the confirmed address for that order. If the customer later changes their profile address, already-placed orders should not change automatically.

### Do Not Create Two Write Sources for the Same Fact

If both Order Context and Customer Context are allowed to edit the same customer email, the system lacks a clear arbiter when the two values diverge. A consumer copy should be updated from the authoritative source or marked as a point-in-time snapshot.

A practical rule:

- A business attribute has one owner responsible for write decisions.
- Consumers keep copies only for clearly defined purposes.
- If a consumer needs to request a change, it sends a command or calls the owner's contract.
- Never use ad-hoc bidirectional sync merely to "keep things looking identical."

## 2. Start from Use Cases, Not a List of Tables

The same information may require different freshness levels depending on the use case.

For example, inventory quantities:

- The catalog listing page needs an approximate count for browsing.
- The shopping cart may need a low-stock warning.
- Order confirmation needs to know whether sufficient stock can actually be reserved.
- End-of-day reporting can tolerate much older data.

You cannot assign one universal SLA to "inventory" while ignoring usage context.

### Identify the Decision Supported by the Data

For each piece of information to sync, write the statement:

> The consumer uses information X to make decision Y at time Z. If the information is older than threshold T, what is the business consequence?

Example:

> Order Context uses address verification status to decide whether generating a shipping label is permitted. If the status is stale, the order could ship to an address that is no longer valid.

This question clarifies whether a periodically updated copy suffices or fresh confirmation from the authoritative source is needed.

### Classify by Impact of Stale Data

| Scenario | Impact of Stale Data | Typical Suitable Design |
|---|---|---|
| Product name on catalog page | Usually display-only impact | Asynchronously updated projection/cache |
| Product view counts | Reporting may lag | Batch or stream aggregation |
| Displayed price in search results | May briefly show outdated price | Timestamped projection; confirm quote at checkout |
| Locked price inside an order | Must never drift with current prices | Snapshot in Order |
| Displayed inventory count | Briefly inaccurate | Near-real-time projection with advisory stock indicator |
| Reserving stock on order placement | Risks overselling if relying on a copy | Command to Inventory for atomic reservation |
| Credit limit on transaction approval | Financial risk | Authoritative check or reservation/ledger mechanism |
| Analytical revenue figures | Rarely needs immediate sync | Asynchronous pipeline and reconciliation |

This table outlines common design directions. Business risk tolerance and regulatory requirements determine the final choice.

## 3. Freshness and Latency Are Related but Distinct Concepts

### Latency: How Long Does Information Take to Reach the Consumer?

Latency is the elapsed time from a milestone at the producer to an observation point at the consumer. Clarify the exact milestones:

- Time the business event occurred.
- Time the producer recorded or committed the event.
- Time the event was published.
- Time the consumer received it.
- Time the projection finished updating and became readable.

For example, a product price changes at 10:00. The producer commits at 10:00:01, outbox relay publishes at 10:00:02, consumer receives at 10:00:03, and projection updates at 10:00:04. End-to-end propagation latency to the projection is roughly 3 seconds from commit.

### Freshness: How Old Is the Data the Consumer Is Actually Using?

Freshness describes the recency of data at the moment the consumer acts on it. A projection updated 2 seconds ago may still be stale if the producer already made a newer change whose event is stuck.

A straightforward definition:

**Staleness = decision time − source effective time**

Where:

- **Decision time** is when the consumer uses the data to decide.
- **Source effective time** is when the version of data being used took effect at the source by business convention.

If a consumer requires data no older than 10 seconds, staleness must not exceed 10 seconds at decision time. Measuring message transit time across a broker alone is insufficient; you must verify whether projections are keeping up with the source.

### Distinguish Timestamps Inside Events

An envelope might record:

~~~json
{
  "eventId": "evt-100",
  "occurredAt": "2026-11-18T10:00:00Z",
  "recordedAt": "2026-11-18T10:00:01Z",
  "publishedAt": "2026-11-18T10:00:02Z"
}
~~~

- **occurredAt**: when the business event happened.
- **recordedAt**: when the producer recorded or committed the event.
- **publishedAt**: when the relay or producer sent the message onto the integration channel.

Consumers can add `receivedAt` and `processedAt` in their own telemetry. Never treat message receipt time as business occurrence time.

Clocks across machines can drift. When measuring latency across multiple services, synchronize system clocks and rely primarily on aggregate sequences/versions to determine change order. Timestamps aid observability, yet are not always sufficient to arbitrate ordering.

## 4. Defining a Freshness Budget per Use Case

A **freshness budget** is the maximum staleness the business tolerates for a piece of information in a specific decision. Budgets should derive from the business impact of stale data, not solely from broker throughput.

Illustrative examples:

| Use Case | Information | Illustrative Freshness Budget | Handling When Budget Exceeded |
|---|---|---:|---|
| Product search page | Descriptions, images | 5 minutes | Continue displaying and update in background |
| Product detail page | Reference price | 30 seconds | Display last-updated timestamp; reconfirm at checkout |
| Checkout | Price quote | Per quote validity window | Request a new quote if expired |
| Checkout | Inventory | Never rely on stale projection to hold stock | Send reserve command to Inventory |
| Operations dashboard | Order status | 1 minute | Display indicator that data is updating |
| Financial reports | Settled transactions | Per close and reconciliation schedule | Mark period incomplete; never treat provisional data as final |

Numbers are illustrative only to frame discussion. Business teams must confirm real budgets based on product type, risk, customer SLAs, and financial obligations.

### Separate Target Latency from Maximum Freshness

Two separate targets can be set:

- **Propagation SLO:** e.g., 99% of events update projections within 5 seconds of producer commit.
- **Decision freshness limit:** data must not exceed 30 seconds old when displaying reference prices.

These two numbers do not have to be equal. A system might normally update in 2 seconds yet suffer a 10-minute stale projection during a broker outage. Consumers must know the limit and behavior when that limit is breached.

Measure percentiles like p50, p95, and p99 instead of averages alone. A 2-second average can hide a tail of events delayed by several minutes.

### End-to-End Latency Budget

Total latency accumulates across stages:

**L_total = L_commit-to-outbox + L_relay + L_broker + L_consumer + L_projection**

This breakdown aids observability. In reality, retries, batch windows, network latency, and backpressure also contribute. With a 5-second budget, you cannot allocate all 5 seconds to the broker while ignoring consumer processing time.

## 5. Choosing Synchronous vs. Asynchronous

### Synchronous Request/Response

The consumer calls the provider and waits for the result before proceeding.

~~~mermaid
sequenceDiagram
    participant O as Order Context
    participant P as Pricing Context
    O->>P: RequestPriceQuote(product, quantity)
    P-->>O: PriceQuote + validUntil
    O->>O: Validate quote and create order
~~~

Fits when:

- The use case needs an authoritative answer right at decision time.
- The outcome cannot be safely inferred from a stale copy.
- Provider latency and availability meet the call flow's requirements.
- Synchronous dependencies are bounded with clear timeouts.

Risks:

- A slow provider slows down the consumer.
- A failing provider can block use-case completion.
- Calling multiple providers sequentially or in parallel creates fan-out and raises failure probability.
- If the provider performs side effects, retries can duplicate actions without idempotency.

API calls require timeouts, bounded retries, circuit breakers, or risk-appropriate fallbacks. Fallbacks are not always permitted: if credit limits cannot be verified, the system may have to reject or route to manual handling rather than defaulting to approval.

### Asynchronous Events/Messages

The producer records an event; consumers process it later.

~~~mermaid
sequenceDiagram
    participant C as Catalog Context
    participant B as Broker
    participant S as Search Context
    C->>C: Commit product change
    C->>B: Publish ProductUpdated
    B-->>S: Deliver event
    S->>S: Update search projection
~~~

Fits when:

- Consumers only need to update copies or react after the event.
- Eventual consistency is acceptable.
- Uptime and load should be decoupled across contexts.
- Consumers need independent processing, retries, or horizontal scaling.

Risks:

- Data does not update immediately.
- Messages can arrive duplicated or out of order.
- Consumers can stall and accumulate backlogs.
- Dead-letter handling, replay, and reconciliation require monitoring.

### Combining Both Approaches

A single use case often uses both:

1. Checkout calls Pricing to obtain a valid quote.
2. Checkout sends a command to Inventory to reserve stock.
3. Order Context persists the order and snapshot of approved prices.
4. After commit, `OrderPlaced` is emitted via an outbox.
5. Billing and Shipping update their processes asynchronously.

Use synchronous communication where decisions need immediate confirmation; use asynchronous communication for reactions that can complete later. This is a common split, not a rigid rule.

## 6. Classifying Data Before Syncing

### Reference Data

Reference data identifies or interprets concepts, such as country catalogs, product categories, or unit-of-measure codes. It can sync on a schedule or via change events.

Define:

- Which codes are stable and in what scope they apply.
- Who manages adding, renaming, or retiring codes.
- How consumers handle unknown new codes.
- Whether localized display labels or translations are needed.

If a code has been used in historical transactions, never delete or repurpose that code with a different meaning.

### Master/Reference Profile Data

Profile data such as names, contact addresses, or customer tiers generally has one owning context. Consumers can keep projections for fast reads, while recognizing projections may lag and fetching fresh data when decisions demand it.

Do not broadcast every profile field to every context. Scope by purpose and access permissions. Protect personal data, share only needed attributes, and maintain update/deletion workflows matching retention policies.

### Transaction Snapshots

Snapshots are values preserved as of the moment a transaction is confirmed. Examples:

- Sold product names and SKUs.
- Approved unit prices and currencies.
- Selected shipping addresses.
- Applied tax rates or discount terms.
- Legal names or confirmed billing details.

A snapshot does not mean copying the entire source profile. Store only values required to explain the transaction later. When the source changes, historical snapshots do not automatically update.

### Operational State

Operational state changes frequently and can affect operational decisions—such as inventory levels, reservation statuses, remaining limits, or shipment progress.

For this data, clarify whether consumers need a copy for observation or an authoritative decision. An inventory projection can power display, yet stock reservation still needs atomic processing by Inventory.

### Analytical Data

Analytical data is typically aggregated across contexts. Pipelines may use event streams, CDC, or batch ETL. Acceptable latency depends on the business question: operational dashboards may need near real-time data, whereas financial reports finalize only after reconciliation.

Do not treat incomplete analytical figures as settled accounting totals. Indicate data periods, refresh timestamps, and pipeline completion status.

## 7. Choosing an Appropriate Sync Mechanism

| Mechanism | How It Works | Best When | Watchouts |
|---|---|---|---|
| API request/response | Consumer queries provider | Need fresh or authoritative answers | Timeouts, availability, fan-out |
| Domain/Integration Event | Producer emits events after change | Consumers need to react or update projections | Duplicates, ordering, eventual consistency |
| Polling | Consumer periodically checks for changes | Source lacks push support or traffic is low | Latency tied to poll interval; repeated queries |
| Change Data Capture (CDC) | Reads changes from database logs | Technical data sync or data pipelines | Coupled to schema/storage; lacks domain semantics |
| Batch/ETL | Transfers data in batches | Reporting, reconciliation, rarely changing reference data | Staleness windows and job monitoring required |
| Shared database | Multiple contexts access one data store | Only under explicitly accepted architectural constraints | Easily erodes ownership and creates schema coupling |

### APIs Should Not Become the Way Everything Is Read

If every Order Context request calls Customer, Catalog, Pricing, Inventory, Tax, and Shipping just to render a screen, a single slow dependency slows the entire screen. Consider projections/read models or dedicated composite APIs with clear responsibilities.

Still, a projection is only a copy. When confirming prices or reserving stock, use cases still call the authoritative owner.

### Events Do Not Mean Syncing Every Field

An event like `ProductUpdated` does not have to carry the entire `Product`. Specific events such as `ProductDescriptionChanged`, `ProductDiscontinued`, or `ProductCategoryAssigned` can be emitted instead. Consumers receive only what they need and build local projections.

If a consumer needs full current state upon receiving an event, it can use the event as a change signal to call a read API, or consume a deliberately designed snapshot event. The choice depends on volume, latency, and availability.

### CDC Is a Technical Mechanism, Not a Domain Contract Replacement

CDC captures row changes from database logs and forwards them elsewhere. It works well for data warehouses or technical replication, yet a row update does not inherently express business meaning.

For instance, one transaction might update three tables for a single order placement. Consumers reading individual row changes could observe intermediate states or couple to internal schemas. When other contexts need to understand "an order was placed," an integration event with explicit semantics is usually far better suited.

## 8. Designing Controlled Projections and Copies

A consumer can maintain its own read model:

~~~text
Catalog Context
    |
    | ProductPublished / ProductDescriptionChanged
    v
Search Context
    |
    v
SearchProductProjection
  - productId
  - displayName
  - category
  - thumbnail
  - sourceVersion
  - updatedAt
~~~

The projection is optimized for Search Context's queries. It has no authority to modify the catalog. If events are lost or consumers fail, the projection can be rebuilt from snapshots/APIs or from event history if retained appropriately.

### Store Freshness Markers in Projections

A projection can store:

- `sourceVersion`: latest source version applied.
- `sourceUpdatedAt`: effective timestamp at the source.
- `processedAt`: timestamp when the consumer updated the projection.
- `eventId`: last applied event if needed for tracing.

These fields help answer "from which source version and when was the displayed data updated?" They do not replace version/sequence mechanisms for ordering.

### Do Not Rely Solely on Receipt Time for Ordering

Two events can arrive out of order due to retries or partitions. If Product version 12 arrives before version 11, the consumer must not overwrite newer projection state with older data.

~~~java
public void apply(ProductUpdated event) {
    ProductProjection current = repository.find(event.productId())
            .orElse(null);

    if (current != null && event.aggregateVersion() <= current.sourceVersion()) {
        return; // Skip stale or already-applied event.
    }

    repository.save(ProductProjection.from(event));
}
~~~

This snippet assumes versions increase monotonically per Product and the check-and-update executes atomically. If multiple consumers process the same product concurrently, use optimistic locking or database conditional upserts to prevent read-then-write races.

## 9. Snapshots and Reference Data Must Be Distinguished

A placed order typically needs snapshots of locked prices, product descriptions, or confirmed shipping addresses. Storing only `ProductId` and querying the current catalog on every view would cause old invoices to show updated prices or names that do not match the original purchase.

| Need | Store ID | Store Snapshot | Query Source on Read |
|---|---:|---:|---:|
| Know which source product was ordered | Yes | Optional | No |
| Display product name at purchase time | Optional | Yes | No |
| Display product's latest description | Yes | No | Yes, or use projection |
| Recalculate current price for a new quote | Yes | Never use old snapshot as current price | Fetch new quote |
| Explain locked price in an old order | Yes | Yes | No need to alter snapshot |
| Know current product availability status | Yes | Old snapshot insufficient | Yes, or projection with freshness |

Do not snapshot everything merely to avoid API calls. Snapshots carry storage, maintenance, and data protection costs. Store snapshots when the business must preserve facts as of a transaction moment.

## 10. Eventual Consistency and Explaining It to the Business

When one context updates and another receives the change later, the system sits in a temporarily inconsistent state. This is **eventual consistency**: once no further changes occur and messages process successfully, copies converge toward source state.

Eventual consistency does not mean "data fixes itself automatically." The system must:

- Ensure changes are durably recorded for replay.
- Retry on transient errors.
- Monitor backlogs and processing durations.
- Handle duplicate messages safely.
- Detect missed or out-of-order events.
- Maintain reconciliation and projection repair workflows.

### Example: Order Status and Payment Status

Order Context emits `OrderPlaced`. Billing receives the event seconds later and creates an invoice. During that window, the Order is `PLACED` while Billing does not yet have an invoice.

This is not necessarily a bug if the business accepts the lag. The UI can display "Generating invoice." If customers must download an invoice immediately, that requirement may dictate synchronous execution or returning an explicit pending state.

### Intermediate States Must Be Modeled

Rather than assuming every operation finishes instantaneously, states can include:

- `PENDING`: requested, result not yet available.
- `PROCESSING`: consumer is actively processing.
- `CONFIRMED`: outcome confirmed.
- `REJECTED`: rejected.
- `FAILED_RETRYABLE`: error eligible for retry.
- `FAILED_FINAL`: unrecoverable error.

State names and counts should reflect business concepts. Keep technical consumer retry details from leaking into the domain model if they belong solely to operational mechanics.

## 11. Deciding When Data Exceeds Its Freshness Budget

Consumers need explicit behavior when data becomes too stale. Options include:

| Strategy | Description | When Suitable |
|---|---|---|
| Continue with stale data | Proceed while surfacing data timestamp | Reference content, dashboards |
| Refresh before use | Call authoritative source for latest data | Price quotes, verification status |
| Reject/defer decision | Reject or transition to pending | High-risk decisions lacking confirmation |
| Use a reservation/lease | Owner grants temporary time-bound rights | Inventory, quotas, contended resources |
| Manual review | Route to an authorized operator | High risk or source outage |

No single fallback fits every data type. Displaying a slightly stale product name is generally acceptable; approving a credit transaction without verifying credit limits may be forbidden.

### Time-Bounded Quotes and Reservations

Instead of copying prices or stock and trusting a stale replica, the owner can grant a time-limited entitlement:

- Pricing issues a `PriceQuote` with `quoteId`, price, currency, and `validUntil`.
- Inventory issues a `StockReservation` with `reservationId`, quantity, and `expiresAt`.

The consumer can rely on the result within the committed window. Once expired, a fresh confirmation or new reservation/quote is required. This turns "how old is the copy?" into an explicit time-bounded contract.

## 12. Synchronization Does Not Guarantee Cross-Aggregate Consistency

A system may synchronize data rapidly yet still lack an atomic transaction across contexts. An event arriving within milliseconds is still asynchronous; the consumer can fail after the producer already committed.

When a workflow spans multiple steps—placing an order, reserving stock, capturing payment, shipping—design an explicit coordination flow:

~~~mermaid
flowchart TD
    A[Order Placed] --> B[Request Stock Reservation]
    B --> C{Inventory result}
    C -->|Reserved| D[Request Payment]
    C -->|Rejected| X[Cancel Order]
    D --> E{Payment result}
    E -->|Authorized| F[Confirm Order]
    E -->|Declined| G[Release Stock]
    G --> X
~~~

A Process Manager or Saga tracks progress and compensating actions. Reserving stock, capturing payment, and cancelling orders are decisions owned by separate contexts. Never assume a distributed transaction will commit everything together unless the architecture truly supports it and the business accepts the cost.

### Distinguish Consistency Requirements from Propagation Speed

If the business requires "never oversell inventory," what matters is atomic protection of the reservation inside Inventory. Making projections update in 100 ms does not replace reservation mechanics. High propagation speed does not automatically create a consistency guarantee.

Conversely, if the business only needs "search page shows approximate quantity," a projection updating every 10 seconds may suffice. Do not impose distributed locks or synchronous fan-out for a screen that does not need that guarantee.

## 13. Handling Duplicate, Out-of-Order, and Lost Messages

### Idempotency

Brokers can frequently deliver messages more than once. Consumers must ensure reprocessing the same event creates no additional side effects.

~~~java
@Transactional
public void handle(OrderPlaced event) {
    if (processedEventRepository.exists(event.eventId())) {
        return;
    }

    billingService.createInvoiceIfAbsent(event.orderId());
    processedEventRepository.record(event.eventId());
}
~~~

This snippet illustrates the concept. Checking processed status, creating the invoice, and recording the marker must be protected by appropriate transactions and unique constraints. If side effects occur in external systems, the target API needs an idempotency key or reconciliation; merely storing the event ID in a local DB cannot prevent duplicate external side effects.

### Ordering

If events for the same aggregate require ordering, use the aggregate ID as the partition key and carry `aggregateVersion`/sequence. Consumers must decide:

- Discard stale events?
- If an intermediate sequence is missing, wait, retry, or fetch a fresh snapshot?
- Can late events be processed independently?
- Is sequential processing per aggregate required?

Do not demand global ordering if the business only needs per-aggregate ordering.

### Outbox, Retries, and Dead-Lettering

Producers should persist aggregate changes and outbox records in the same transaction. A relay sends outbox entries to the broker with retries. Consumers hitting transient errors retry with backoff; messages failing past retry limits route to a dead-letter queue for investigation.

Dead-lettering is not the end of responsibility. Assign an owner, alerts, safe payload inspection tools, and a replay procedure after bug fixes. Before replaying, verify whether partial side effects have already occurred.

## 14. Reconciliation: Checking Whether Copies Converge

Event-driven synchronization needs an out-of-band way to spot drift. Reconciliation compares consumer data against the authoritative source or a trusted checkpoint.

Examples:

- Daily comparison of orders placed in Order Context against invoices created in Billing.
- Checking whether Catalog projections have `sourceVersion` lagging behind current versions for too long.
- Reconciling expired reservations where Orders remain pending.
- Detecting messages sitting in dead-letter queues past SLAs.

Reconciliation can run via APIs, batch exports, CDC, or reconciliation reports. Findings should classify:

- Missing records at the consumer.
- Consumer data older than the source.
- Data mismatched in semantics or mapping.
- Duplicate-processed events.
- Business workflows legitimately sitting in intermediate states.

Not every discrepancy is an error. An Order placed seconds ago without a Billing invoice yet may be a valid pending state within allowed processing latency. Reconciliation must understand states and freshness budgets to avoid false alarms.

## 15. Observing Freshness and Latency in Operations

To verify whether sync meets commitments, track:

| Metric | Meaning |
|---|---|
| Event propagation latency | Time from producer commit to consumer completion |
| Projection freshness age | Age of the latest source data applied |
| Consumer lag/backlog | Unprocessed messages or time consumer trails behind |
| Retry count | Number of retry attempts |
| Dead-letter count | Events unprocessable automatically |
| Reconciliation mismatch | Count of mismatched records or totals |
| Outbox oldest age | Age of oldest unsent outbox record |

Attach correlation IDs, event IDs, aggregate IDs, and source versions to traces/logs per data policies. Avoid logging payloads with personal data or secrets merely for debugging convenience.

Configure alerts against business thresholds—such as reference price projections lagging past budget, or invoices uncreated past SLA. Do not alert solely on high broker CPU; a healthy broker does not guarantee data convergence.

## 16. End-to-End Design Example: Ordering with Pricing and Inventory

### Business Requirements

A customer orders 2 products. The system must:

- Use prices valid at checkout time.
- Never sell beyond reservable quantities.
- Store approved prices and descriptions on the order.
- Inform Billing and Shipping that the order was placed.
- Let downstream contexts process asynchronously after Order commits.

### Proposed Flow

1. Search projection displays products, reference prices, and near-real-time inventory.
2. At checkout, Order application service asks Pricing for a fresh quote.
3. Order sends a `ReserveStock` command to Inventory.
4. Inventory checks and holds stock within its own transaction, returning a reservation ID and expiry.
5. Order builds the aggregate with `ProductId`, name snapshot, price quote, reservation reference, and selected shipping address.
6. Order places the order, saving the aggregate and outbox record in one transaction.
7. Relay publishes the `OrderPlaced` integration event.
8. Billing creates an invoice; Shipping begins fulfillment preparation.
9. If a later step fails, a Process Manager/Saga applies compensating policies such as releasing the reservation or issuing a refund.

~~~mermaid
sequenceDiagram
    actor Buyer as Customer
    participant O as Order Context
    participant P as Pricing Context
    participant I as Inventory Context
    participant DB as Order Database
    participant B as Broker
    participant F as Billing/Shipping

    Buyer->>O: Checkout
    O->>P: Request price quote
    P-->>O: Quote + validUntil
    O->>I: ReserveStock
    I-->>O: ReservationId + expiresAt
    O->>O: Build order with snapshots
    O->>DB: Save Order + Outbox
    DB-->>O: Commit
    DB->>B: Outbox relay publishes OrderPlaced
    B-->>F: Deliver integration event
    F->>F: Process independently
~~~

This flow does not create a single transaction across Pricing, Inventory, Order, Billing, and Shipping. Each context protects its own decisions and owned data. The end-to-end process coordinates via quotes, reservations, events, and compensating actions.

### Freshness Decisions per Piece of Information

| Information | Step Used | Assurance Mechanism |
|---|---|---|
| Product name and images | Search/details view | Lag-tolerant projection |
| Reference price | Pre-checkout | Projection showing last-updated time |
| Approved price | Checkout | Valid quote and snapshot on Order |
| Reference stock count | Product browsing | Near-real-time projection |
| Reserved quantity | Checkout | Inventory confirms reservation |
| Selected delivery address | Order placement | Snapshot on Order |
| Invoice status | Post-order | Events from Billing and projection in Order/read model if needed |

This table shows how one domain can combine multiple sync strategies. Reference prices do not need identical guarantees to locked prices; displayed stock cannot replace reservations; historical addresses require snapshots to preserve transaction terms.

## 17. Process for Deciding What Information to Sync

For each attribute or event, follow this workflow:

1. **Identify the owner:** which context holds authority to create, modify, and confirm the fact?
2. **Identify consumers:** which contexts need the info and for which concrete use cases?
3. **Define purpose:** display, search, decision, snapshot, operations, or analytics?
4. **Minimize data:** which fields do consumers need; can an ID suffice or is a snapshot required?
5. **Assess stale-data impact:** what happens if data lags by 1 second, 30 seconds, or 10 minutes?
6. **Set freshness budgets:** specify limits and target compliance per use case.
7. **Select mechanism:** API, events, polling, CDC, or batch.
8. **Define budget-breach behavior:** continue, refresh, wait, reject, reserve, or manual review.
9. **Design for distributed failures:** retries, idempotency, ordering, outbox, dead-lettering, and reconciliation.
10. **Measure:** metrics, traces, alerts, and operational owners.

A sync decision record can capture:

| Field | Content to Document |
|---|---|
| Data item | Attribute or event name |
| Source owner | Authoritative Bounded Context |
| Consumer | Receiving context |
| Use case | Purpose of usage |
| Data shape | ID, snapshot, or projection fields |
| Mechanism | API, event, polling, CDC, batch |
| Freshness budget | Maximum tolerated staleness |
| Failure behavior | When stale, unavailable, or message fails |
| Reconciliation | How discrepancies are detected and repaired |
| Contract owner | Person/team owning the contract |

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Syncing every field of every context | Increases coupling, volume, and data risk | Transfer only data needed for use cases |
| Failing to define a source of truth | Multiple writers for the same fact | Assign an owner per attribute |
| Using stale projections for critical decisions | Approves transactions on outdated data | Call the owner or use reservations/quotes |
| Setting one SLA for the whole domain | Lag tolerance mismatches use cases | Set freshness budgets per decision |
| Measuring only broker latency | Ignores consumer lag and projection processing | Measure end-to-end until data is query-ready |
| Assuming event delivery is exactly-once | Side effects can duplicate | Idempotent consumers and reconciliation |
| Using timestamps for absolute ordering | Clock skew and late events corrupt state | Use aggregate versions/sequences |
| Using CDC as business events | Consumers couple to schemas and table changes | Publish semantic integration events |
| No dead-letter owner | Failed messages remain stuck indefinitely | Alerts, investigation, and controlled replay |
| No reconciliation | Projections drift silently over long periods | Reconcile per business rules and freshness budgets |
| Using synchronous fan-out for all data | Increases latency and lowers availability | Projections for reads; call owner only for confirmation |
| Snapshotting all source data | Duplicated data and higher protection burden | Snapshot only point-in-time transaction values |

## 19. Sync Review Checklist

- [ ] Every attribute has a clear source owner and write authority.
- [ ] Consumers and specific consuming use cases are identified.
- [ ] Reference data, snapshots, operational state, and analytical data are distinguished.
- [ ] Payloads contain only needed data, never dumping full aggregates.
- [ ] Freshness budgets are defined based on business consequences.
- [ ] Propagation latency is distinguished from freshness age.
- [ ] Synchronous vs. asynchronous is chosen per decision requirement.
- [ ] Stale data exceeding budgets has explicit handling behavior.
- [ ] Quotes/reservations carry IDs and expirations where needed.
- [ ] Producers persist outbox records in the same transaction when durable event emission is needed.
- [ ] Consumers are idempotent and handle out-of-order events.
- [ ] Retries, dead-letter queues, replay, and operational owners exist.
- [ ] Reconciliation detects persistent drift.
- [ ] Metrics measure end-to-end to the projection or point of use.
- [ ] Personal data is minimized and governed by retention policies.
- [ ] Pending/eventual consistency states are communicated clearly to business and users.

## Conclusion

Synchronization decisions must begin with data ownership and the use cases to support. Each context should remain the authoritative source for the facts it manages; consumers hold purposeful copies or snapshots. Freshness budgets should be set according to the consequences of stale data before selecting synchronous APIs, asynchronous events, polling, CDC, or batch. For critical decisions, fast projections cannot replace authoritative confirmation or atomic reservations. Outbox, idempotency, ordering, reconciliation, and end-to-end observability enable systems to handle real-world latency while keeping boundaries of responsibility clear.
