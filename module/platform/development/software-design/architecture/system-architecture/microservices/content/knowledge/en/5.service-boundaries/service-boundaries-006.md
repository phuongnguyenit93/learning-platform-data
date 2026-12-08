# Evaluating Excessive Communication Between Related Services

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Service Boundaries

## 1. When Does Communication Between Microservices Become a Problem?

Microservices are designed so business capabilities can change and operate relatively independently. However, when a small task must trigger repeated calls across many services, the architecture can fall into a state of **chatty services**: more network round trips than necessary to complete the work.

For example: to display a cart of 20 products, Checkout calls Catalog 20 times for names, Pricing 20 times for prices, and Inventory 20 times for stock availability. One user request generates at least 60 internal calls, before even counting authentication, promotions, and shipping fees.

    User
       |
       v
    Checkout
       |---- Catalog.getProduct(id_1) ... getProduct(id_20)
       |---- Pricing.getPrice(id_1)  ... getPrice(id_20)
       '---- Inventory.getStock(id_1) ... getStock(id_20)

The outcome may be functionally correct, yet the execution path bears heavy round trips, connection counts, queuing, timeouts, and failure points. If those services also must be modified and deployed together for most changes, the current boundaries may have produced a **distributed monolith**.

**There is no fixed threshold such as “above N requests is wrong.”** High communication volume is concerning only when it significantly increases execution cost, introduces unnecessary dependencies, or reflects poorly aligned business boundaries. The goal is to evaluate evidence, business rationale, and cost of change, rather than mechanically counting services or APIs.

## 2. Distinguishing Necessary Communication from Excessive Communication

Some systems legitimately require frequent message exchange—for instance, distributing telemetry, streaming real-time data, or coordinating multi-step workflows. The issue lies not merely in **frequency**, but in how interactions couple services together.

| Perspective | Normal or Justified Sign | Signal Worth Investigating |
| --- | --- | --- |
| Purpose | Exchanging outcomes at clear capability boundaries | Calling individual services just to assemble internal data fields |
| Granularity | One API expresses a sufficiently complete business task | Many tiny CRUD APIs forcing callers to assemble business logic |
| Timing | Using async when immediate response is unnecessary | Blocking the whole request waiting on tasks that do not decide the outcome |
| Data ownership | Each service protects its own data invariants | Other services query field-by-field or write directly to each other's tables |
| Deployment | Internal changes do not force simultaneous releases | One minor rule change forces multiple services to alter contracts together |
| Failures | Dependency faults are handled within permitted business bounds | One auxiliary service slowing down halts the entire user journey |

A payment request calling Payment over the network is a legitimate business dependency. However, Payment calling Pricing multiple times for individual calculation details, and Ordering calling Pricing again to compute the same result, signals a need to inspect boundaries and contracts.

## 3. Common Manifestations

### 3.1. N+1 Remote Calls

The application fetches a list of N records, then calls another service N times to retrieve details for each record:

    orderItems = order.getItems()
    for item in orderItems:
        item.price = pricing.getPrice(item.productId)

With 100 line items, the loop issues 100 remote calls. This is the **N+1** pattern at the service layer: one fetch for a list, followed by per-element dependency calls. It can be mitigated with a batch API when business logic permits—for instance, `getPrices(productIds, priceContext)`—while still accounting for price versions, customer context, and whole-cart calculation rules.

### 3.2. Overly Long Synchronous Call Chains

    Gateway → Checkout → Ordering → Pricing → Promotion → Tax
                                  → Inventory → Warehouse

If one service must wait for the next service's result before returning, latency and availability of the journey depend on the entire chain. Long chains are not automatically wrong; determine which steps truly belong on the immediate response path and which can be deferred.

### 3.3. Ping-Pong Between Two Services

For instance, Ordering asks Payment for transaction status, Payment calls Ordering to fetch order details, and Ordering calls Payment to recalculate payment conditions. Call loops or multi-step mutual reliance on internal data often signal contracts that do not clearly reflect responsibility ownership.

### 3.4. Wide Fan-Out for a Single Request

An aggregation API calls 15 services in parallel to render an admin screen. Even though total duration may approximate the slowest branch, it still multiplies failure sources and resource consumption. If all 15 results are mandatory before returning, one failing auxiliary service breaks the entire screen.

### 3.5. Updating State via Many Tiny Calls

For instance, a single business action sequentially invokes `reserveItem`, `decreaseAvailable`, `addAudit`, and `setReservationState` on the same service. The caller is orchestrating internal invariant details of the target service rather than calling one business operation such as `reserveInventoryForOrder`. Fine-grained steps may need to stay atomic inside the data owner.

## 4. Why Do “Many Calls” Hurt Response Time?

Every remote call can add network transit, encryption/decryption, routing, authentication, TLS, connection pool wait, queuing, server processing, and response transmission. Even with tiny payloads, round trips carry overhead.

### 4.1. Sequential Call Cost

Suppose a request actually executes 12 sequential calls, each observed to take 15 ms across network and processing time:

    12 calls × 15 ms/call = 180 ms

That covers only the 12 calls, excluding everything else. Switching to one batch API that yields sufficient results in 35 ms saves around 145 ms in this hypothetical example. **Real outcomes must be re-measured** because batching can incur higher CPU, larger payloads, or heavier query paths.

Never sum individual services' p95 values and claim that sum is end-to-end p95. Percentiles depend on distributions, ordering, and correlation across calls; measure the full journey directly.

### 4.2. Impact on Success Probability

If a journey requires 12 mandatory calls to all succeed, and each independently has a 99.9% success probability, the probability all succeed is approximately:

    0.999^12 ≈ 98.81%

This is a simplified illustrative model, **not a production availability prediction**. Failures are often correlated through shared network zones, databases, or infrastructure; systems may also use retries, caches, and fallbacks. Still, the model illustrates why many synchronous dependency points enlarge the failure surface.

### 4.3. Request Amplification

Suppose each client request triggers 40 internal calls. At 200 client requests/second, downstream services may receive roughly 8,000 calls/second under steady access patterns and load. With concurrent retries across layers, actual call volume climbs further.

When one downstream slows down, upstream holds threads and connections longer, causing queues to grow and timeouts to cascade. Error rates can spike rapidly even while user traffic stays flat.

## 5. Gathering Evidence with Distributed Tracing and Metrics

Evaluating chatty communication must tie to **a user action or business operation**, not merely aggregate HTTP request counters.

### 5.1. Tracing Along a Business Journey

Propagate a trace ID across Gateway, callers, and callees. For each trace, inspect:

- Outbound span counts by downstream service and endpoint.
- Number of **sequential** calls, **parallel** calls, dependency chain depth, and repeated calls to the same endpoint.
- Time spent in remote calls versus internal processing time.
- Retry counts, timeouts, error responses, and their distribution by position.
- Request/response payloads, data volume transferred, and repeated data.
- Relationship between spans and business operation type, such as `CreateOrder` or `ViewCart`.

A single trace illustrates a concrete case, yet cannot establish trends. Combine p50/p95/p99 statistics, representative sample sets, peak traffic, and grouping by request type. If tracing uses sampling, understand the sampling rate before concluding proportions.

### 5.2. Metrics to Examine Side by Side

| Metric | Practical Meaning |
| --- | --- |
| Internal calls per business request | Call amplification per user action |
| Synchronous dependency depth | Length of mandatory synchronous wait chain |
| Fan-out width | Number of parallel dependencies invoked by an operation |
| Repeated calls to same endpoint | Signs of N+1, repeated reads, overly granular contracts |
| Remote time share | Proportion of request time spent waiting on downstream |
| p95/p99 end-to-end latency | Experience of the slower tail of users |
| Dependency timeout/error rate | Contribution of communication faults |
| Retry amplification | Extra call volume generated by retries |
| Cross-service change coupling | How many services must change together for one requirement |
| Joint release frequency | Do two services routinely require lockstep releases? |

Example **hypothetical** before/after table for the same endpoint:

| State | Internal Calls / Request | Deepest Sync Chain | End-to-End p95 |
| --- | ---: | ---: | ---: |
| Before improvement | 64 | 7 steps | 930 ms |
| After batching and removing duplicate calls | 9 | 4 steps | 410 ms |

Numbers in the table illustrate before/after presentation only, not measurements from a real system. Beyond speed, record error rates, CPU, network egress, throughput, and data consistency impact to verify whether the improvement genuinely helped.

## 6. Finding Root Causes in Business Boundaries

Counting requests only reveals **symptoms**. The critical question is: why were information or responsibilities split across points that every operation must traverse?

### 6.1. Splitting Services by Tables or CRUD Operations

Creating `UserService`, `AddressService`, `OrderLineService`, and `DiscountRuleService` simply because each table has its own repository can force one business capability to hit dozens of services to complete. Class size and table counts are poor criteria for defining microservices.

Return to **business capabilities**, **bounded contexts**, data invariants, and each capability's reason to change.

### 6.2. Overly Granular API Contracts

For instance, `getBasePrice`, `getTaxRate`, `getPromotion`, `getMemberTier`, and `calculateDiscount` force Ordering to assemble pricing rules itself. Likely Pricing itself should own a `quoteOrder` operation returning a valid quote with required details.

This does not mean “cramming multiple endpoints into one URL”; it is about returning **business decisions** to the service that owns them.

### 6.3. Cross-Service Data Reads Due to Unclear Ownership

Service A repeatedly requests internal fields from B to make decisions belonging to B's domain. This creates knowledge coupling, forcing multiple clients to update whenever B changes storage structure.

If A genuinely needs a decision from B, the API should express that decision. If A needs data for an aggregated display screen, use a dedicated read model with controlled replication rather than forcing A to manipulate B's tables directly.

### 6.4. Coordinating Too Much on the Synchronous Path

An orchestrator service synchronously executes every task, including sending emails, updating search indexes, writing analytics, and generating reports. If trailing tasks do not decide the business response, waiting on them lengthens the path and introduces unnecessary failures.

Moving to asynchronous events requires event contracts, deduplication, retries, dead-letter queues, ordering, and reconciliation. That is a change in processing semantics, not just swapping REST for a message broker.

### 6.5. Services Lacking Independent Changeability

Two services calling each other frequently is not enough to prove they must merge. However, if they **repeatedly must change together**, share business invariants, cannot deploy compatibly, and have the same owning team, evaluate whether the current split makes sense.

## 7. Scenario: A 20-Item Shopping Cart

Suppose `CartService` must display a list containing name, image, price, promotion, and sellable stock status.

**Chatty design:**

    GET /cart
      → CartService
        → Catalog.getProduct(id) × 20
        → Pricing.getPrice(id) × 20
        → Inventory.getAvailability(id) × 20

Depending on execution, these 60 calls may be sequential, bounded-parallel, or fully parallel. Each mode has trade-offs; the number 60 represents call volume, not latency by itself.

**Contract-level improvement direction:**

    GET /cart
      → CartService
        → Catalog.getProducts(ids)
        → Pricing.quoteCart(items, customerContext)
        → Inventory.getAvailability(ids)

This example eliminates per-item call repetition while letting Pricing own whole-cart pricing rules. Calls run in parallel only when data dependencies and business rules allow.

Things that must be clarified:

- How long are returned prices valid? Are `quoteId`, `expiresAt`, and currency/tax context included?
- Is displayed inventory informational or a reservation promise? If informational, checkout still must verify/reserve stock under invariants.
- Do discount rules depend on cart total, customer, market, and timestamp?
- When Catalog is disconnected, may names/images be served from cache? When Payment is disconnected, may an order be confirmed?

**Key point:** Appropriately granular APIs express business intent and protected invariants, rather than stuffing many CRUD operations into one big payload.

## 8. Strategies to Reduce Excessive Communication

### 8.1. Batch APIs and Bulk Reads

Replace N calls of the same kind with one call by ID list or one multi-item business operation. Suitable when the caller truly needs the same dataset. Specify batch size limits, per-item errors, pagination when needed, data versions, and semantic preservation.

### 8.2. Business-Operation-Oriented API Design

Replace granular steps such as `getBalance` + `debit` + `writeLedger` with a clearly owned business operation such as `authorizePayment`. In financial domains, bundling logic must pair with atomicity constraints, idempotency, and auditing; renaming an API alone does not guarantee correctness.

### 8.3. Strategic Caching

Caching reduces repeated reads when data change infrequently or staleness is acceptable. Define TTL, invalidation policies, data sensitivity, key scope, stampede protection, and stale-data behavior.

Never cache decisions involving money, balances, or resource reservations where stale data could break invariants without verification.

### 8.4. Read Models or Replicated Data for Queries

For composite screens needing data from multiple domains, create projections updated via events or data pipelines. Queries then read a purpose-optimized model.

The trade-offs are **eventual consistency**, duplicate/out-of-order event handling, schema evolution, rebuild procedures, and divergence detection. Publish expected freshness and where canonical data reside.

### 8.5. Making Non-Critical-Path Tasks Asynchronous

Emails, analytics, search index updates, and deferrable side effects can consume messages/events instead of making checkout responses wait. Use an outbox or equivalent reliability mechanism when coordinating data commits with event emission; consumers must be safe against duplicate messages.

### 8.6. Merging or Adjusting Service Boundaries

If a set of operations always requires a shared transaction, shared business invariants, and co-changes, evaluate bringing them under one ownership boundary. You may merge services or shift responsibilities between services; the goal is reducing coupling and protecting correctness.

Merging is not the default cure for every chatty interaction. A large service can create change and deploy bottlenecks, so decisions must rest on domain models and overall operational costs.

### 8.7. Parallel Execution Where Appropriate

When multiple dependencies are independent, callers can invoke them concurrently with concurrency limits and a shared deadline. This cuts sequential wait time, though it does not reduce request count, total load, or failure surface. Overly wide fan-out can worsen tail latency and downstream pressure.

## 9. Comparing Options and Trade-Offs

| Approach | Typically Improves | New Costs or Risks |
| --- | --- | --- |
| Batch API | Multiple round trips for same-type ops | Large payloads, partial errors, APIs growing overly generic |
| Business-oriented API | Callers stop orchestrating internal invariants | Must establish clear business owner |
| Cache | Repeated read calls, load reduction | Staleness, invalidation, thundering-herd misses |
| Read projection | Multi-domain composite queries | Event sync, lag, derived data, rebuilds |
| Async events | Wait time on response path | Eventual consistency, retries, duplicates, ordering, reconciliation |
| Parallel requests | Unnecessary serialization latency | Fan-out, higher resource use, branch failures |
| Merge services | Call loops and complex invariant sharing | Larger deployment unit, ownership impact |
| Concurrency limits / timeouts | Cascading errors when dependencies lag | Does not directly remove coupling or redundant requests |

When choosing, distinguish **local performance optimization** from **fixing architectural boundaries**. Batching or caching can improve p95 immediately, yet if every rule change still forces multiple teams to release together, coupling remains unsolved.

## 10. Evaluation Process Applicable to Projects

**Step 1 — Pick a specific journey.** For example, `ViewCart`, `CreateOrder`, `ApplyPromotion`, or `RefundPayment`. Define expected user outcomes, SLOs, and business invariants.

**Step 2 — Build the actual dependency graph.** Pull traces, logs, and metrics from representative hours. Map who calls whom, which endpoints, call counts, ordering, and blocking wait conditions.

**Step 3 — Isolate suspicious calls.** Look for N+1s, duplicate reads, A→B→A cycles, long sync chains, wide fan-out, and retry amplification. Record latency, errors, network egress, and load.

**Step 4 — Ask who owns the business decision.** For each call, classify: fetching info, requesting a decision, writing a state change, or emitting an event? Which bounded context owns that operation? Does it need the same transaction?

**Step 5 — Design one small, verifiable change.** For example, replace the `getPrice(item)` loop with `quoteCart` owned by Pricing. Define contracts, versioning, partial failures, deadlines, batch limits, security, and consistency.

**Step 6 — Re-measure the same journey and load conditions.** Compare internal calls/request, dependency depth, end-to-end p95/p99, error rates, CPU, memory, network egress, and time to make business changes. Never declare success just because request count dropped.

**Step 7 — Check cost of change.** Across several releases, observe whether services deploy more independently, or whether complexity simply shifted into a new orchestrator.

## 11. Questions to Decide Whether to Merge Two Services

When two related services communicate constantly, ask:

1. Must they jointly protect a business invariant requiring high transactional consistency?
2. Does a single business requirement routinely force both to edit code and deploy?
3. Is there an A→B→A loop, or must one service understand the other's storage details?
4. Can a stable business contract be defined between them in place of many fine-grained calls?
5. Do the two teams genuinely have distinct ownership and release cadences?
6. Do the two parts have markedly different scaling, security, reliability, or regulatory demands?
7. If merged, would fault isolation and independent deployability degrade unacceptably?
8. Is there a less disruptive option such as batch APIs, read models, or moving one capability to the rightful owner?

Answers do not all have to point toward merging to improve the architecture. Sometimes services should stay split for clear business boundaries, while revising contracts or query patterns.

## 12. Mistakes When Optimizing Communication

- **Optimizing HTTP call count alone:** a giant composite request returning bloated payloads or choking servers can be worse than several well-scoped small calls.
- **Letting all services share a database directly:** cuts round trips short-term yet breaks data ownership, increases coupling, and blocks independent schema evolution.
- **Using caches to mask bad boundaries:** caches do not fix business-rule ownership or consistent write updates.
- **Switching everything to events:** operations requiring immediate results may not fit; events carry operational costs and lagged data.
- **Treating every cross-domain call as wrong:** a business task genuinely spanning capabilities has legitimate reasons to communicate.
- **Merging every pair of services that call each other often:** creates oversized services, deploy bottlenecks, and wider blast radii.
- **Optimizing from a single trace:** use data across time windows, request types, load levels, and error states.
- **Ignoring retries:** actual call counts during downstream failures can far exceed the healthy-state call graph.
- **Ignoring correctness:** speed cannot come at the expense of miscalculating prices, double-charging, or losing order state.

## 13. Practice Exercise

A retail system has the `GET /orders/{id}/summary` flow:

    API
      → OrderService.getOrder(id)                  (1 time)
      → CustomerService.getCustomer(customerId)   (1 time)
      → CatalogService.getProduct(productId)       (12 times)
      → PricingService.getCurrentPrice(productId)  (12 times)
      → ShippingService.getShipment(orderId)       (1 time)

Discuss:

1. What is the total number of remote calls in the example? Which services show N+1 signs?
2. Why can displaying “current price” for an already-paid order be a business bug?
3. Can price and item name snapshots be saved on the order at purchase time to avoid dependencies when viewing history? How does this affect product edits?
4. When should `Catalog.getProducts(ids)` be batched, and when is a dedicated screen projection warranted?
5. If Shipping is slow, can the order page show already-available details and load shipping status afterward? How do UX and business rules decide?
6. Which metrics should be measured before and after changes to prove gains without sacrificing correctness?

**Hint:** 27 total remote calls if each line on the diagram actually executes once: 1 + 1 + 12 + 12 + 1. Yet the first priority is understanding which data belong to an order's immutable snapshot, which are display-only, and which truly require real-time updates.

## 14. Key Takeaways

“Chatty services” is a **symptom of communication exceeding the reasonable needs of a business operation**. It can cause cumulative latency, load amplification, timeout risk, and expose unsuitable service boundaries.

Proper evaluation combines **journey-level tracing and metrics**, call-pattern analysis (N+1, chains, fan-out, cycles), data ownership, invariants, and co-change frequency. Remedies include batching, business-oriented APIs, caching, read projections, asynchrony, parallel calls, or adjusting service boundaries. Pick solutions that make journeys faster and more reliable **while preserving correctness and independent change**.
