# Identifying Cross-Service Query Requirements

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Cross-Service Queries

## 1. The Problem: One Business Screen, Multiple Data Sources

In a microservices architecture, each service should have clear responsibility for its own data and business rules. However, an end user does not interact with "services" the way developers partition them. They see **a single screen, a report, or a business action** and expect sufficient information to understand or make a decision.

For example, an "Order Details" screen needs:

- Order information and line items from Ordering.
- Payment status from Payment.
- Shipping information from Shipping.
- Product names and images from Catalog.
- Customer support details or delivery addresses according to appropriate access permissions.

When data resides across multiple services, the architectural question is not merely "which REST endpoint should we call?". First, you must **accurately identify the read requirement**: who needs it, for what purpose, which data is mandatory, what freshness is required, how fast the response must be, and whether the read result will be used to make a business decision.

An illustrative model:

```text
Browser / Mobile
      |
      | GET /order-overview/ORD-1042
      v
Order Overview / BFF
      |
      +-------> Ordering: order, order items
      +-------> Payment: payment state
      +-------> Shipping: tracking state
      '-------> Catalog: display information
      |
      v
A read model serving the UI
```

**Core tension:** data is owned along **business boundaries**, whereas read requirements are defined by **use cases**. These two ways of partitioning rarely align.

The goal of this lesson is to systematically identify cross-service read requirements before deciding on API composition, batch APIs, caching, read models, CQRS projections, search indexes, reporting stores, or other approaches.

## 2. Definition: What Is a Cross-Service Query?

A **cross-service query** is the need to retrieve information for a use case where the required data is owned by two or more independent services.

Examples:

1. **Order Overview:** displays order, payment, and shipping details.
2. **Product Search:** searches products with name, price, availability status, and filter criteria.
3. **Customer 360:** support agents need to view customer info, orders, and support tickets.
4. **Sales Dashboard:** aggregates order counts, successful payments, and refunds.
5. **Checkout:** requires certain information from Catalog, Pricing, Inventory, and Payment to determine the next step.

Not all of these examples should be handled the same way. An analytics screen can tolerate data delayed by several minutes; a payment confirmation action may require accuracy at the time of execution; a detail screen can tolerate a missing product image but must not fabricate a payment status.

### 2.1. Distinguishing "Reading" from "Coordinating State Changes"

An order read API can query three services and assemble a response. However, a "place order" API that must reserve inventory and confirm payment is not just a read composition problem. It is a state-changing workflow with invariants, transactions, or sagas depending on the design.

```text
GET /orders/{id}/overview
    -> query/aggregation for display

POST /orders/{id}/confirm
    -> command that must protect business invariants
```

Do not turn a critical command into "run several GETs and decide at the gateway" if the data can change between the check and the write.

### 2.2. Cross-Service Queries Do Not Mean Distributed SQL JOINs

If Ordering and Payment each have their own database, a direct JOIN across the two services' tables is not the default choice. Shared databases, cross-database JOINs, or reading another service's internal tables can create tight coupling to schemas, access permissions, migrations, and deployment lifecycles.

**Data ownership** does not disappear just because users need an aggregated screen. Data can be combined at the API layer or by building a dedicated read model without allowing other services to arbitrarily read from or write deep into internal storage structures.

## 3. When Do You Need to Identify This Requirement?

Common signs that appear in backlogs, UX designs, or code:

| Sign | Example | Question to Ask |
| --- | --- | --- |
| One screen combines multiple blocks | Order, payment, shipping | Which service owns each block? |
| API client calls multiple endpoints and joins them | Mobile calls 8 endpoints to render 1 page | Is a BFF/API composition needed? |
| UI has filters spanning multiple domains | Filter orders by payment status and delivery region | Where are filtering/sorting/pagination executed? |
| One endpoint calls the same service N times | Calls Catalog once per product | Can a bulk/batch API or projection be used? |
| Dashboard requires multi-source data | Revenue, cancellations, refunds | Are eventual consistency and a warehouse acceptable? |
| A service wants to read another service's database | SupportService JOINs Payment tables | Is there a public contract or read model? |
| Every request calls multiple services synchronously | A page waits on 6 downstreams | What is the critical path and bottleneck? |
| Displayed data mismatches after an update | Order is "PAID" but shipping has not updated | Is a consistent snapshot needed, or just per-source status display? |

If none of these signs appear, do not pre-build a complex "generic query engine." A single service can serve most independent operations; only use cases that genuinely require multiple sources need cross-service query design.

## 4. Start from the User's Question, Not from Endpoints

Take an example where a customer support agent asks:

> "Has order ORD-1042 been paid, and where is the package?"

Analyze the question instead of opening the IDE and adding `GET /everything`.

**Required output:**

```json
{
  "orderId": "ORD-1042",
  "orderStatus": "CONFIRMED",
  "payment": {
    "status": "CAPTURED",
    "asOf": "2026-11-11T09:00:00Z"
  },
  "shipment": {
    "status": "IN_TRANSIT",
    "trackingCode": "TRK-782",
    "asOf": "2026-11-11T08:58:00Z"
  }
}
```

The data above is illustrative only and does not describe a real order.

Design questions to answer:

- Who owns `orderStatus`, `payment.status`, and `shipment.status`?
- Must they be read at the same point in time, or can values from different timestamps be used?
- If ShippingService fails, can support still view the payment?
- If PaymentService fails, can we conclude the order is "unpaid"? **No**, if the actual status is unknown.
- Is latency required to be under 500 ms, 1 second, or can it wait a few seconds?
- Is the caller authorized to read the tracking code and customer information?
- Is this querying a single order or thousands of orders with filtering/sorting/pagination?

These questions determine the read model; technology names come later.

## 5. Six Dimensions for Classifying a Read Requirement

### 5.1. Purpose: Display, Analytics, or Decision-Making?

**Display:** data serving UX, which can often tolerate missing optional parts or reading from cache if freshness is clearly stated.

**Analytics:** queries spanning multiple domains, often over long time ranges with aggregations; can be offloaded to a warehouse/reporting store, batch jobs, or read projections.

**Decision-making:** data acts as a precondition for commands such as payment, granting access, or reserving stock. Here, reading a stale snapshot can cause errors. Invariant verification must remain at the authoritative service or appropriate business workflow.

Placing a query in the right category prevents using a dashboard cache to check actual inventory when a customer places an order.

### 5.2. Criticality of Each Data Piece

A result may consist of:

- **Required:** if missing, the response no longer satisfies the contract.
- **Optional:** if missing, a useful answer can still be returned and explicitly marked as partial.
- **Can-be-stale:** a stored value within clearly defined bounds is acceptable.
- **Can-load-later:** can be loaded separately after the main screen is rendered.

For example, product names in order history can come from a snapshot recorded at purchase time. Recommended images can be omitted when Catalog is slow. Payment collection status must not be fabricated as `PAID` or `UNPAID` when Payment does not respond.

### 5.3. Freshness

Express requirements in verifiable terms:

- "Latest value at the moment the user sends the request, according to the owner" is a strong requirement and may be difficult to guarantee absolutely in a distributed system.
- "Tolerates data delayed by at most 30 seconds" is a clearer condition for a projection.
- "Reports updated at end of day" may fit batch processing.
- "Product price at the exact time of order creation" is a **transaction-time snapshot**, distinct from the current price in Catalog.

**Freshness** does not mean **consistency**. A fast-updating read model does not necessarily guarantee reflecting changes from two sources within a single system-wide transaction.

### 5.4. Cardinality, Data Volume, and Filtering

Querying a single `orderId` is completely different from:

```text
List 100,000 orders
  where paymentStatus = CAPTURED
    and shippingRegion = NORTH
  order by confirmedAt desc
  limit 50 offset 1000
```

In the second scenario, filtering and sorting fields span multiple services. Fetching 50 orders first and then calling Payment/Shipping to filter afterward can produce incorrect pagination. You should consider **an integrated read model with appropriate indexes**, or a dedicated query service with defined data freshness rules.

Analyze:

- How large is the dataset and how does it grow?
- Are filtering/sorting applied before or after combining the data?
- Is pagination accurate and stable?
- Are there many-to-many joins or duplicate records?
- Are full-text search, statistics, aggregation, or group-by operations required?

### 5.5. Latency and Availability

A user-facing page must render quickly; an analytical report can run in the background. Requirements for p95/p99 latency and availability heavily influence whether to choose API composition or a projection.

If a request requires all four synchronous downstreams to be available simultaneously, the overall success probability can be lower than any individual branch. Assuming **independence** and a 0.99 success probability per branch:

```text
P(all 4 required calls succeed) = 0.99 ^ 4 ≈ 0.9606
```

This number only illustrates a simplified assumption; in reality, failures are correlated due to network, shared infrastructure, or load. Still, it shows that adding a required dependency to the critical path can lower the composite endpoint's availability.

### 5.6. Security, Tenancy, and Access Permissions

A data aggregation service must verify:

- Access permissions on each `orderId`, `customerId`, and `paymentId`.
- Which data is permitted to appear for a specific client/role.
- Whether caching per tenant/user is allowed.
- Whether PII, addresses, or transaction data must be masked.
- Whether querying multiple services risks leaking the existence of unauthorized resources.

**"Queryable" does not mean "authorized to display."** A query facade does not automatically gain access to all data merely because it sits at the aggregation layer.

## 6. Building a Data Ownership Map

Before designing endpoints, create a concise matrix:

| Required Data | Owning Service | Public Identifier | Required Freshness | Purpose |
| --- | --- | --- | --- | --- |
| Order and line items | Ordering | `orderId` | Current display or historical snapshot | Order detail |
| Payment status | Payment | `paymentId`/`orderId` via contract | As of query time | Collection status |
| Package and tracking code | Shipping | `shipmentId`/`orderId` | Short delay acceptable for display | Tracking |
| Product name/image | Catalog | `productId` | Snapshot/cache usable per use case | UX |
| Stock reservation state | Inventory | `sku`, `reservationId` | Decisions must consult owner | Command |
| Historical metrics | Reporting/Analytics | Batch key, date range | Per sync schedule | Dashboard |

This matrix clarifies two easily overlooked issues:

1. **Who has authority to determine the value?** A copy of `paymentStatus` in Ordering may only be a snapshot, not Payment's authoritative truth.
2. **Is there a stable public correlation key?** Joining on a `dbRowId` or internal foreign key from another service's database increases coupling. Use business identifiers defined in integration contracts.

### 6.1. Do Not Force Bounded Contexts to Share Entities

A customer in CRM and a buyer in Ordering may have different lifecycles, semantics, and data. A single `customerId` does not necessarily prove every record is one-to-one. Mapping, snapshots, or identity resolution rules may be needed.

A read model can create an **on-demand view**, but should not force services to synchronize database schemas or deploy a shared domain class.

## 7. When to Use Direct API Composition?

**API composition** is the approach of calling the services that hold the required data while a request is being processed and assembling the response.

Example:

```text
GET /orders/ORD-1042/overview
  |
  v
OrderOverviewBFF
  +---> Ordering.get(ORD-1042)
  +---> Payment.getByOrder(ORD-1042)
  '---> Shipping.getByOrder(ORD-1042)
  |
  v
Combine -> Response
```

**Usually suitable when:**

- Primarily querying a single entity or a small dataset.
- Relatively fresh information at request time is needed.
- The number of downstreams is small and deadlines can be managed.
- Calls have clear contracts and can execute in parallel when independent.
- Per-branch failures are defined as required/optional.
- There is not yet a compelling reason to incur the cost of a separate read projection.

**Less suitable when:**

- Each request must call hundreds of services/records.
- Cross-service filtering/sorting/pagination is required.
- Analytical queries are heavy and run frequently.
- Many screens repeatedly query the same data combination.
- Latency or availability of multiple downstreams fails to meet SLOs.

### 7.1. Approximating Latency

If three independent calls have illustrative latencies:

```text
Ordering:  100 ms
Payment:   180 ms
Shipping:  140 ms
```

Sequential: roughly `100 + 180 + 140 = 420 ms` excluding overhead.

Parallel: roughly `max(100, 180, 140) = 180 ms` plus scheduling, network, and data assembly.

This is a single observed duration; **it does not mean the aggregator's p99 equals the max p99 of the individual branches**. Tail latency must be measured end-to-end, as correlation, queuing, retries, and pool contention can alter the result.

### 7.2. Required and Optional Must Appear in the Contract

```json
{
  "order": {
    "id": "ORD-1042",
    "status": "CONFIRMED"
  },
  "payment": {
    "status": "CAPTURED",
    "dataStatus": "AVAILABLE"
  },
  "shipment": {
    "dataStatus": "UNAVAILABLE",
    "reasonCode": "UPSTREAM_TIMEOUT"
  },
  "partial": true
}
```

For a read screen, Shipping can be optional. If Payment is required, do not return a fake `CAPTURED` to avoid an error. A 200 partial response can be valid **if the endpoint contract defines it as a valid outcome**; never silently turn an unavailable data source into "order has no payment."

## 8. Identifying N+1 and Excessive Service Calls

A common problem:

```text
Ordering.listOrders(customerId) -> 50 orders
For each order:
    Payment.getByOrder(orderId)  -> 50 calls
    Shipping.getByOrder(orderId) -> 50 calls
```

A "50 recent orders" screen can generate 101 outbound calls (1 for the list, 50 payment, 50 shipment). At 200 client requests/second, the call volume escalates sharply. If retries or further fan-out occur at target services, load can amplify even more.

Signs of N+1:

- A loop over a list making HTTP/gRPC calls.
- Traces showing many identical spans differing only by ID.
- Remote calls per request proportional to the number of items on the page.
- A 10-item page is fast; a 100-item page is very slow.
- Downstreams receive spikes in concurrent requests when users load lists.

### 8.1. Reduce Calls Before Increasing Concurrency

Possible approaches:

- **Batch API:** `POST /payments/statuses:batch` accepts a list of order IDs and returns a mapping.
- **Business-use-case bulk endpoint:** The owner provides useful domain-level queries rather than only single-row lookups.
- **Read model:** maintain a projection for list screens.
- **Snapshot:** store certain display information at transaction time if the domain permits.
- **Lazy loading:** load less critical widgets only when needed.
- **Reasonable pagination:** limit initial record sets and payload size.

If a downstream does not support batching, bounded concurrency and deadlines can be used during a transition period, but that **does not eliminate the underlying N+1 nature**. A large thread pool is no substitute for proper query design.

### 8.2. Batch APIs Also Need Contracts

For a batch API, specify:

- Maximum IDs per batch.
- Whether request order is preserved or returned keyed by ID.
- How a nonexistent or unauthorized ID is represented.
- Whether one failing ID fails the whole batch or returns per-item partial results.
- Payload limits, deadlines, and deduplication.
- Whether it could be abused to query data across multiple tenants.

A batch endpoint must not inadvertently allow a client to submit hundreds of arbitrary IDs to bypass per-resource authorization checks.

## 9. When to Use a CQRS Read Model or Materialized Projection?

**CQRS (Command Query Responsibility Segregation)** separates the state-changing model from the query-serving model when the benefits outweigh the costs. In a cross-service context, a **read model/projection** can consolidate published fields from multiple sources into a structure optimized for reading.

```text
Ordering -- OrderConfirmed ---------+
                                    |
Payment  -- PaymentCaptured --------+--> Event consumers
                                    |       |
Shipping -- ShipmentDispatched -----+       v
                                   OrderOverviewProjection
                                           |
                                           v
                                     Query API / BFF
                                           |
                                           v
                                         Client
```

A read record might contain:

```json
{
  "orderId": "ORD-1042",
  "orderStatus": "CONFIRMED",
  "paymentStatus": "CAPTURED",
  "shipmentStatus": "IN_TRANSIT",
  "lastUpdatedAt": "2026-11-11T09:10:00Z"
}
```

**Usually suitable when:**

- Queries are very frequent and repeat the same data combination.
- Cross-domain filtering/sorting/pagination is required.
- Synchronous fan-out is too expensive or misses p95/p99 targets.
- Data converging after a published delay is acceptable.
- The team can operate event schemas, consumers, replay, reconciliation, and projection rebuilds.
- Read use cases have different lifecycles/scaling needs from writes.

**Trade-offs:** read models increase complexity due to data copies, lag, delayed/duplicate events, schema changes, and temporary inconsistencies. They do not exempt the system from protecting personal data or respecting source data ownership.

### 9.1. A Read Model Is Not Authoritative for All Decisions

If `paymentStatus=CAPTURED` in a projection lags by 5 seconds, it may be fine for a history page, but not necessarily sufficient for a refund command. Sensitive commands must query or delegate decisions to the invariant owner.

Clearly distinguish:

- **Authoritative state:** state owned by the source service.
- **Derived state:** copy used for reading.
- **Staleness:** time from source emission to projection update.
- **Repair strategy:** how to detect and fix projections that drift from the source.

### 9.2. Events Do Not Necessarily Carry Enough Data to Build a Projection

If an event only contains `orderId`, the consumer may need to call the source API for additional data. Many events arriving simultaneously can create event-triggered N+1 calls. You can choose **selective event-carried state transfer**, publishing stable business fields needed for projections without serializing the entire database entity.

Factors to balance:

- Small payloads and simple contracts.
- Additional query load on the source.
- Sensitive data and access permissions.
- Ability to accurately reconstruct history.
- Schema changes and consumer compatibility.

## 10. Challenges of a Cross-Service Projection

### 10.1. Duplicate Events

At-least-once delivery can cause an event to be processed more than once. If a consumer uses `PaymentCaptured` to add to total revenue or create a record, idempotency by `eventId` or an appropriate business key is required.

A state-overwriting projection may tolerate duplicates better than a counter increment, though late-arriving older events still require attention.

### 10.2. Out-of-Order Events

```text
OrderConfirmed (version 7)
OrderCancelled (version 8)
```

If a consumer receives version 8 before version 7, "overwriting with the latest-arriving event" can revert the projection back to CONFIRMED. If the domain publishes an aggregate version, the consumer can accept only newer events by convention; if versions are missing, another handling/reconciliation mechanism is needed.

Do not assume total ordering across topics/partitions/producers. Ordering across different domains like Payment and Shipping can be independent.

### 10.3. Missing Events

When a consumer is down too long, broker retention may expire. Or schema errors may send events to a DLQ, leaving the projection missing updates. You need the ability to:

- Observe consumer lag and DLQs.
- Replay from a still-valid offset.
- Rebuild the projection from source data/snapshots and retained events.
- Reconcile by business key to detect discrepancies.
- Mark the projection `STALE` or `DEGRADED` when freshness cannot be guaranteed.

### 10.4. Cross-Domain Data Synchronization Is Not a Global Transaction

Payment and Shipping may change at different times. A projection might process `PaymentCaptured` before `ShipmentDispatched`, or vice versa. An overview screen may display a combination of states updated at different timestamps.

Do not assume fields in a single projection row reflect an atomic system-wide transactional snapshot. If a use case requires a cross-domain invariant, model a workflow/orchestration or adjust ownership boundaries to produce a clearly finalized business state.

## 11. Caching, Snapshots, and Potentially Stale Data: Three Different Strategies

### 11.1. Query Cache

Temporarily store results from a source or query composition to reduce latency and load.

Caching is appropriate when:

- Information is read frequently and changes rarely.
- Tolerated staleness is defined.
- Cache keys protect tenant/user/permission boundaries.
- TTL, invalidation, and observability are in place.

**Risks:** cache stampede, stale data, cache poisoning, returning data with wrong permissions, and excessive memory footprint.

### 11.2. Business-Time Snapshot

An order should preserve amounts/unit prices/shipping addresses according to transaction snapshot rules. Always reading current Catalog prices for order history would display yesterday's order with today's price.

A snapshot is not a cache that needs continuous refreshing. It is **evidence of state at a business point in time** determined by the domain.

### 11.3. Materialized Read Model

This is a copy updated via events, designed CDC, or sync jobs to serve specific queries. It has its own lifecycle, schema, versioning, and rebuild mechanism; it is not merely a cache with a "10-minute TTL."

Comparison table:

| Mechanism | Used For | What Must Be Controlled |
| --- | --- | --- |
| Cache | Reducing load/latency for reloadable data | TTL, invalidation, permissions, cache stampede |
| Snapshot | Preserving accurate values at a business milestone | Point-in-time rules, provenance, invariants |
| Projection | Optimizing queries across multiple domains | Events/schemas, lag, replay, reconciliation |
| API composition | Fetching current data per request | Fan-out, timeouts, availability, partial results |

Mechanisms can be combined. For example, a BFF can use a projection for order lists, then call the authoritative service when a user initiates a sensitive action.

## 12. Filtering, Sorting, and Pagination Across Multiple Data Sources

This is a strong indicator that simply combining a few API responses may not be enough.

### 12.1. Why "Paginate First, Filter Later" Fails

Requirement:

> "Get the 20 most recent paid and delivered orders."

If Ordering returns the 20 newest orders and the BFF calls Payment/Shipping to filter them, perhaps only 3 orders match. Yet hundreds of older orders behind them also match. A "3 orders" response is not a true first page, and `totalCount` will usually be wrong.

Similarly, if sorting by `paidAt` which lives in Payment, fetching a page by Ordering's `createdAt` first and re-sorting will not produce the correct global order.

### 12.2. Options to Consider

1. **Properly indexed read projection:** contains `orderId`, `paidAt`, `deliveredAt`, `customerId`, and published filter keys; queries an optimized read model.
2. **Search index:** suited for multi-filter/full-text queries, while accepting update lag and planning for rebuilds.
3. **Analytics warehouse:** suited for large scan/aggregation reports, not necessarily for real-time request traffic.
4. **Dedicated query service:** takes responsibility for serving the use case with a stable contract and permitted read mechanisms, without directly querying other services' internal DBs.
5. **Composition on small sets:** if the caller already has a small, well-defined list and does not need total counts or global pagination, direct composition may be acceptable.

### 12.3. Keyset Pagination and Dynamic Data

When data changes continuously, offset pagination can duplicate or skip records across pages. Keyset/cursor pagination can mitigate some issues and improve performance, but when sorting/filtering across domains while a projection is updating, consistency policies, read watermarks, or cursor handling rules are still needed.

Do not take a cursor generated in Ordering and assume it defines ordering over Payment states unless both domains agree on the semantics.

## 13. Consistency of an Aggregated Screen

A screen combining data from multiple services is rarely a "point-in-time snapshot." Consider:

```text
T0: Order = CONFIRMED
T1: Payment = CAPTURED
T2: Shipping = IN_TRANSIT

Request starts near T1, calling services with varying latencies.
```

The response might contain `orderStatus=CONFIRMED`, `paymentStatus=CAPTURED`, `shippingStatus=CREATED`. This can be a valid state in an ongoing transition.

To interpret the result, determine:

- Is each field the "current value when the target service processed the request" or a snapshot?
- Is there metadata such as `asOf`, `lastUpdatedAt`, version, or watermark?
- Is **read-your-writes** required—meaning a user who just acted immediately sees their own update?
- Can PENDING be returned while data has not converged?
- Are there business invariants that must not be inferred from unsynchronized multi-service states?

### 13.1. Read-Your-Writes When Using Projections

After a user cancels an order, querying a projection may still show CONFIRMED briefly. Ways to handle this:

- Return `CANCELLATION_REQUESTED` or a result token from the command.
- Have the client hold an optimistic state labeled "processing" where appropriate.
- Have the BFF query Ordering directly for the recently modified order during a transition window.
- Use a version/watermark to wait for the projection to catch up **within a bounded deadline**.
- Clearly indicate delayed convergence if the deadline expires.

Do not attempt read-your-writes by waiting indefinitely or assuming a projection has updated without proof.

### 13.2. Consistent Snapshots Across Services Are a Different Requirement

If an audit report requires data as of book close, a dedicated watermark-based batch/snapshot mechanism or transaction boundary may be required. Calling multiple GETs synchronously within a few milliseconds does not guarantee a globally simultaneous snapshot.

## 14. Access Control and Cross-Service Information Protection

When aggregating data, permissions must be evaluated according to the use case and service boundaries.

### 14.1. Do Not Use a Privileged Service Account to Bypass Authorization

A BFF may call Payment using a machine identity. However, it must still ensure the user is authorized to view the payment corresponding to their order. A powerful service account does not prove the end user has access.

A combination may be needed:

- End-user identity / delegated claims.
- Resource-level authorization at the owner.
- Access token scopes/audiences.
- Verification of the relationship between `orderId` and `customerId`.
- Audit logs for sensitive data queries.

### 14.2. Cache Isolation

For personalized queries:

```text
Dangerous cache key:
  "order-overview:ORD-1042"

Cache key to consider:
  tenant + authorized subject / access policy
  + orderId + relevant representation version
```

User ID does not always need to be in every cache key; what matters is that the cache policy ensures data is never shared with an unauthorized subject and permission revocations are handled as required.

### 14.3. Projections Replicating Data Increase the Security Surface

A read projection containing names, emails, addresses, amounts, and delivery histories across bounded contexts can be more sensitive than any individual source. Classify PII, retention periods, encryption, masking, query access controls, admin privileges, backups, and handling of deletion/restriction requests.

Do not put entire entities onto a broker or warehouse just for convenient JOINs. Published fields must have clear justification and usage permissions.

## 15. Do API Gateway, BFF, and GraphQL Solve the Problem?

An **API Gateway** typically focuses on routing, auth, rate limiting, and edge policies. A **BFF** can provide an API tailored to a specific screen or client type. **GraphQL** lets clients declare the fields they need, but GraphQL itself does not solve data ownership, N+1, timeouts, or consistency.

Example:

```graphql
query OrderOverview($id: ID!) {
  order(id: $id) {
    id
    status
    payment { status }
    shipment { trackingCode status }
  }
}
```

If the `payment` and `shipment` resolvers call their respective services separately per order, GraphQL only changes the **API shape** while fan-out can remain massive. DataLoader/batching, caching, concurrency limits, and permission checks are still needed.

**Choose BFF or GraphQL when it fits the client experience and contract**, not out of an expectation that it turns a cross-service query into a consistent transaction.

### 15.1. Avoid Creating a "God Aggregator"

An aggregator can gradually become aware of every table, enum, and business rule across all domains. It then becomes a monolith coordinating every change, forcing every service to stay in lockstep with it.

To avoid this:

- The BFF owns the **presentation/query contract**, not Payment or Inventory invariants.
- Call meaningful public APIs, not raw tables directly.
- Use dedicated view DTOs with explicit mappings from contracts.
- Split endpoints by use case where sensible instead of building an unbounded `GET /all-data`.
- Keep authoritative calculation logic in the respective domain owner.

## 16. Case Study A: Order Detail Page

### 16.1. Identifying Requirements

A user views order `ORD-1042`. Core order info, payment status, and shipping are needed; product images are secondary.

Requirements table:

| Part | Owner | Required? | Freshness | Suggestion |
| --- | --- | --- | --- | --- |
| Order header/items | Ordering | Yes | Current/snapshot per contract | Call Ordering |
| Payment status | Payment | Yes for specific operations | Relatively fresh; must not fabricate | Call Payment or projection with clear rules |
| Shipping status | Shipping | Can be optional in view | Short delay acceptable | API/cache/projection |
| Product images | Catalog | No | Cacheable | Batch API/cache |

With a small number of downstreams, API composition in a BFF can be a reasonable starting point.

### 16.2. Illustrative Flow

```text
Client GET /orders/ORD-1042/overview
          |
          v
       OrderBFF
          |
          +-- call Ordering (required)
          +-- call Payment (required per contract)
          +-- call Shipping (optional)
          '-- call Catalog batch (optional)
          |
          +-- combine with deadline
          |
          v
       Response
```

Example response:

```json
{
  "order": {"id": "ORD-1042", "status": "CONFIRMED"},
  "payment": {"status": "CAPTURED", "available": true},
  "shipment": {"available": false, "reason": "TIMEOUT"},
  "productDisplay": {"available": true},
  "partial": true
}
```

The BFF does not treat `shipment.available=false` as "order not shipped"; it explicitly states shipping data is unavailable. The contract must specify when HTTP 200 with `partial=true` is allowed and when an error must be returned.

### 16.3. As Query Volume Grows

If 10 million daily views each call four services, measure QPS, latency, cache hit rates, downstream saturation, and how often requests actually need fresh data. Parts can be moved to projections/caching without changing the business meaning of the API.

## 17. Case Study B: Order List Screen with Cross-Domain Filters

Operations staff request:

> "Give me 50 orders placed this week, payment captured, delivery failed, sorted by payment capture time descending."

The information resides in Ordering, Payment, and Shipping. If Ordering fetches 50 orders and the BFF filters by Payment/Shipping, it may fail to find 50 matching results or compute the total count.

Here, a query model capable of filtering/sorting over synchronized fields is needed:

```text
Ordering event ----+
Payment event  ----+--> OperationsOrderIndex
Shipping event ----+       |
                           v
               GET /operations/orders
                 ?payment=CAPTURED
                 &delivery=FAILED
                 &sort=-paidAt
                 &limit=50
```

Define the index lag target, lag detection, and update/rebuild mechanisms. If operations staff initiate a refund from a selected record, that action must be revalidated by Payment/Ordering according to their invariants.

**Signals for choosing a projection:** filtering/sorting/pagination depend on multiple sources, results must be accurate at scale, and queries repeat frequently.

## 18. Case Study C: Checkout and Pre-Command Reads

A customer placing an order needs to know the price and whether stock can be reserved. The client may read:

```text
Catalog: product name
Pricing: display price
Inventory: availability indicator
```

However, "in stock" on the screen may be stale by the time the customer clicks confirm. Therefore, the BFF must not decide stock reservation solely based on that prior read.

A sensible flow:

1. Client displays an estimated preview of price and stock.
2. On confirmation, send a **command** with an idempotency key.
3. Pricing/Inventory owners perform authoritative checks within their domains.
4. The Ordering workflow coordinates the outcome, returning `CONFIRMED`, `PENDING`, or rejection per business rules.
5. Client reads the final status per contract.

**Cross-service reads to assist user decisions are different from guaranteeing that a business decision has been preserved.** Do not turn two GET + POST calls into an imaginary transaction.

## 19. Case Study D: Revenue Reporting and Large Datasets

A finance dashboard needs to aggregate confirmed orders, captured payments, refunds, and fees. If opening the dashboard calls Ordering, Payment, and Refund across millions of records every time, it creates heavy load and struggles to meet latency targets.

A possible solution:

- Producers emit defined integration events with meaningful business amounts and timestamps.
- A reporting pipeline ingests, deduplicates, tracks watermarks, and aggregates.
- A warehouse/OLAP store serves queries by date, region, product, or market.
- Data reconciliation and period-closing policies are in place.

**Do not automatically equate `OrderConfirmed` with collected revenue.** Payment capture, refunds, and accounting recognition may differ. Even properly typed event schemas require domain semantics to compute KPIs accurately.

Reports may require "as of end of day" data rather than "whatever every source returned at request time." This is a different consistency need from an order detail page.

## 20. Choosing an Approach by Query Characteristics

| Characteristic | API Composition | Cache / Snapshot | Read Projection / CQRS | Analytics Store |
| --- | --- | --- | --- | --- |
| Single-ID query across a few sources | Often suitable | Can assist | May not be needed yet | Usually too heavy |
| Requires near-request-time source data | Beneficial if sources meet SLOs | Depends on freshness | Depends on lag | Usually unsuitable |
| Multiple cross-domain filters/sorts | Easily complex / breaks pagination | Limited | Suitable | Suitable for statistics |
| Frequent, repeated reads | Expensive fan-out | Beneficial | Beneficial | Workload-dependent |
| High-volume analytical queries | Usually unsuitable | Limited | Possible | Usually suitable |
| Can tolerate eventual consistency | Not required | Yes | Yes | Yes |
| Operational cost | Relatively low initially | Requires invalidation | Requires events, replay, reconciliation | Requires pipelines, governance |
| Partial-result capability | Natural per contract | Per source | Requires lag/freshness status | Per update cycle |
| Runtime downstream availability coupling | High when all branches required | Can be reduced | Can be reduced | Decoupled from online read path |

This table is not a "technology selection law." A system can use projections for lists, API composition for detail pages, snapshots for order history, and a warehouse for dashboards. **Do not pick a single approach for every query.**

## 21. Sketching a Bounded Aggregator BFF

Pseudo-Java example focusing on design thinking:

```java
OrderOverview getOverview(String orderId, RequestContext ctx) {
    authorizeOrderRead(ctx.user(), orderId);

    Deadline deadline = ctx.deadline();

    CompletableFuture<Order> order = boundedAsync(
        "ordering",
        () -> orderClient.get(orderId, deadline.child(350))
    );

    CompletableFuture<PaymentView> payment = boundedAsync(
        "payment",
        () -> paymentClient.getByOrder(orderId, deadline.child(350))
    );

    CompletableFuture<ShipmentView> shipping = boundedAsync(
        "shipping",
        () -> shippingClient.getByOrder(orderId, deadline.child(200))
    );

    // Two core branches; errors are handled per contract.
    Order o = awaitRequired(order, deadline);
    PaymentView p = awaitRequired(payment, deadline);

    // Optional branch: errors can produce a partial response.
    Optional<ShipmentView> s = awaitOptional(shipping, deadline);

    return OrderOverview.from(o, p, s);
}
```

`Deadline`, `boundedAsync`, `awaitRequired`, and `awaitOptional` are illustrative abstractions, not a built-in library or complete code. Real implementations must bound executors/queues, transport timeouts, connection pools, and permission checks; `CompletableFuture.orTimeout` does not automatically abort an underlying HTTP request.

Another note: `authorizeOrderRead` in the BFF does not necessarily replace resource-level authorization at the target service. If the owner needs to perform the final permission check, ensure context is propagated appropriately.

## 22. Deadlines, Timeouts, and Partial Responses in Cross-Service Queries

Suppose the client expects a response within 900 ms, the gateway/BFF uses 100 ms for auth/routing and needs 100 ms for serialization. The downstream budget is at most ~700 ms, excluding other buffers.

If an optional branch has a high p99, it makes no sense to let it block core parts until the overall deadline. Give that branch its own 200 ms budget and return a partial response if it misses it.

Mandatory questions:

- Does the overall request have a deadline?
- Is remaining time propagated down to each downstream?
- Are required and optional branches awaited differently?
- On timeout, is remaining work canceled/aborted where possible?
- Do multi-layer retries cause request amplification?
- Does the client understand missing-data states?
- When side effects exist, could a timeout be misinterpreted as "not executed"?

A pure read query may retry within policy bounds while respecting the deadline. For commands with side effects in the same journey, idempotency and uncertain states must be designed explicitly.

## 23. Observability: Identifying Needs Through Metrics, Not Just Code

Distributed tracing reveals which services a request called, how many times, and where it waited. Metrics help identify when composite queries genuinely become bottlenecks.

### 23.1. Metrics to Track

| Group | Useful Metrics |
| --- | --- |
| Composite request | QPS, p50/p95/p99 latency, success rate |
| Fan-out | Outbound calls/request, fan-out depth, distinct downstreams |
| Dependency | Latency and error rate per service/method |
| Bounded concurrency | In-flight requests, queue depth, rejections, pool wait |
| Degradation | Partial-response rate, fallback rate, missing branch count |
| Cache | Hit ratio, miss rate, staleness, invalidation lag |
| Projection | Consumer lag, update latency, event age, rebuild progress |
| Query | Rows examined, query time, index usage, page size |
| Business | Mismatch rate, UNKNOWN state rate, impact of stale data |
| Security | Unauthorized access attempts, anomalous broad queries, cross-tenant rejects |

Metrics must use bounded-cardinality labels; never put raw `orderId` or PII into high-cardinality labels.

### 23.2. Sample Trace

```text
GET /orders/ORD-1042/overview  520 ms
    Auth                         35 ms
    BFF Compose                 450 ms
       Ordering.getOrder        140 ms
       Payment.getByOrder       430 ms
       Shipping.getByOrder      210 ms
    Serialize                   35 ms
```

The spans show Payment is the slowest branch on the critical path. However, one trace is not enough to conclude the architecture is wrong; check frequency, latency distribution, whether the branch is required, and use case needs. You might only need to optimize the Payment endpoint, add targeted caching, or load Payment in a separate widget—not immediately build an event-driven projection.

## 24. Common Architectural Mistakes

### 24.1. Services Reading Each Other's Databases Directly

This creates cross-schema coupling, breaks ownership, complicates upgrades, and weakens access protection. A shared query model can be valid when it is **an explicitly owned and operated read system**, not an invitation for services to query each other's tables freely.

### 24.2. Using Any GET API to Drive Commands

A two-step `GET inventory` followed by `POST reserve` has a race window. With concurrent customers, read data can go stale immediately upon receipt. Reservation invariants must be enforced at the owner via appropriate concurrency control and transactions.

### 24.3. Paginating First, Filtering/Sorting by Another Service Later

Results may be incomplete, misordered, and have wrong total counts. For cross-domain filtering at scale, evaluate a projection/index designed for the query.

### 24.4. Making N+1 Calls and Increasing Thread Pools

Parallelism can reduce single-request latency while increasing in-flight load and saturation. Reduce call counts via batching, caching, or projections before merely raising concurrency.

### 24.5. Caching Without Clear Freshness or Tenant Isolation

Caching improves speed but can return unauthorized data or cause bad decisions. Cache keys, freshness, invalidation, and authorization must be part of the design.

### 24.6. Using Event Streams as Full-Entity Replicas

Publishing raw domain entities or ORM objects couples consumers to internal schemas, bloats payloads, and exposes sensitive data. Use intentionally designed integration events or state transfers.

### 24.7. Treating Read Models as Immediately Consistent

Eventual consistency entails lag and potential duplicate/out-of-order events. Never use a lagging projection as final evidence for sensitive operations.

### 24.8. Letting the BFF Implement Business Rules Across Domains

The BFF reads Payment and Inventory and approves transactions itself, bypassing owners. This creates a second source of logic that easily drifts in version and violates invariants.

### 24.9. Assuming GraphQL Eliminates N+1

GraphQL lets clients pick fields, yet resolvers can trigger the exact same N+1 pattern as REST. Batching/limits and proper read-source design are still required.

### 24.10. Failing to Distinguish "No Data" from "Unable to Read Data"

Returning `paymentStatus=UNPAID` because Payment timed out causes business misinterpretation. `NOT_FOUND`, `UNAVAILABLE`, `PENDING`, and `UNKNOWN` have distinct meanings and must be defined in the contract.

### 24.11. Building Read Projections Before Measuring Load

Projections carry costs for event contracts, consumers, lag, backups, and rebuilds. For a small screen with low traffic and two stable sources, API composition may be simpler and more appropriate.

## 25. Identification Checklist Before Designing a Solution

Create a **query requirement card** for every use case showing signs of needing multiple sources:

| Attribute | Question to Document |
| --- | --- |
| Business question | What does the user actually want to know or decide? |
| Consumer | Web, mobile, backoffice, batch, partner, or another service? |
| Data fields | Which fields are required; which are optional? |
| Data owners | Who owns each field and its semantics? |
| Join keys | Are there stable business IDs and permission to correlate data? |
| Consistency | Consistent snapshot, read-your-writes, or eventual consistency? |
| Freshness | What maximum staleness is acceptable? |
| Scale | Single ID, small list, millions of records, or aggregates? |
| Query shape | Which owners' fields are filtered/sorted/paginated? |
| Latency & availability | p95/p99 SLOs, which parts are mandatory? |
| Failure behavior | When a source fails, return partial, cache, or fail? |
| Authorization | Who may view the data; is it multi-tenant? |
| Operations | Who owns, monitors, and repairs the projection/BFF? |
| Evolution | How do contracts and schemas evolve independently? |

Once filled out, write a decision statement:

> "Use case **[X]** needs to read data from **[A, B, C]** for **[display/decision-making/reporting]**, with freshness **[T]**, latency **[SLO]**, and filters **[F]**; therefore we choose **[API composition/batch/projection/warehouse]** and handle errors according to **[contract]**."

If you cannot answer these yet, debating REST vs. Kafka or GraphQL vs. CQRS is putting the cart before the horse.

## 26. Step-by-Step Decision Process

1. **Understand the use case** in the user's words, not via existing endpoints.
2. **List required output fields** and separate required from optional.
3. **Identify the service owner** for each field, not inferred from current tables.
4. **Define business keys** to correlate data without exposing storage structures.
5. **Classify the query:** single-entity, list, cross-filter, analytics, or command prerequisite.
6. **Document freshness/consistency requirements** using verifiable criteria.
7. **Set SLOs and failure semantics:** when a source is missing, what results remain valid?
8. **Estimate fan-out and cardinality:** outbound calls, rows, payload size, QPS.
9. **Choose the simplest solution:** composition or batching before adding projections if sufficient.
10. **If a projection is needed:** define event contracts, lag budgets, deduplication, replay, rebuilds, auth, and reconciliation.
11. **Verify via load/failure tests:** latency, errors, partial responses, cache staleness, downstream saturation.
12. **Observe and adjust:** changing workloads or UX may outgrow the initial choice.

You do not need a massive document for every step. A clear one-page design backed by reliable measurements is usually worth more than a complex microservices diagram disconnected from concrete needs.

## 27. Practical Exercises

An e-commerce platform has these services: Catalog, Pricing, Ordering, Payment, Inventory, Shipping, Notification, and Analytics.

Classify six requirements:

**A. Order detail page:** fetch order, payment status, shipping, and product images. Status data is critical; images may be missing.

**B. Product search:** filter thousands of products by name, price range, stock status, sorted by ascending price, paginated 20 per page.

**C. Checkout screen:** display estimated total price and orderability, then confirm stock reservation and payment when the customer submits.

**D. Revenue dashboard:** report captured revenue, refunds, and daily order counts with an allowed 15-minute update delay.

**E. Recent orders list:** display 10 orders and shipping status; very low traffic.

**F. Backoffice:** find 50 paid orders with failed delivery, sorted by `paidAt`, with an accurate total count.

For each case, answer:

1. Which field belongs to which service?
2. Is there a business key to safely join the data?
3. Is the query for display, analytics, or a command prerequisite?
4. How fresh must the data be? Is eventual consistency acceptable?
5. Are there cross-domain filters/sorts/pagination?
6. Is API composition, batching, a projection, a warehouse, or another command workflow needed?
7. If a dependency fails, can it return partial results or must it fail?
8. How do you prevent N+1 calls, data leaks, and fabricated business states?
9. Which metrics prove the solution meets its SLO?
10. When schema/event versions change, can consumers still read older data?

### Discussion Guidance

- **A:** API composition/BFF may fit initially; optional images can be cached or returned partially.
- **B:** Searching across Catalog/Pricing/Inventory at scale suggests a search index/read model with clear update and freshness rules.
- **C:** Reading data only supports display; confirmation is a command requiring invariants, not simply combining GETs.
- **D:** A reporting pipeline/warehouse with watermarks fits better than synchronous fan-out across millions of records.
- **E:** A small BFF or batch API may suffice; no projection is needed without evidence.
- **F:** Cross-domain filtering/sorting/pagination is a strong signal for a dedicated projection/index.

These are not the only answers. Justify choices based on business contracts, cardinality, freshness, and operations.

## 28. Conclusion

**Identifying cross-service query requirements** is the step of determining precisely what information a use case needs, who owns it, as of when, and under what failure contract. It precedes decisions about API Gateways, GraphQL, CQRS, Kafka, caches, or databases.

A single-ID query across a few services can start with **API composition** and batch calls. A list with cross-domain filtering/sorting/pagination may require a **read projection or search index**. A high-volume analytical dashboard may require a **reporting store/warehouse**. Reserving inventory or capturing payment must rely on **command workflows and authoritative invariants**, never safely on combined read data alone.

What matters is protecting ownership boundaries, avoiding N+1 calls, declaring freshness and missing-data states, enforcing proper access control, and having the ability to measure and repair drift. **Good read architecture does not force all data into one place at all costs; it provides the right view with the appropriate consistency, cost, and reliability for each use case.**
