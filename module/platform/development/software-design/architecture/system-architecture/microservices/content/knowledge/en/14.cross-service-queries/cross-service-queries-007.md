# Handling Unavailable Data Sources and Partial Results

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Cross-Service Queries  
> **Focus:** Designing aggregated queries across multiple services when one or more data sources fail, slow down, or return partial results; ensuring displayed information is never misleading, never violates business invariants, and can be monitored, recovered, and reconciled.

## 1. Context: Querying One Screen Across Multiple Systems

A product detail page may depend on four sources:

- **Catalog:** name, description, images, and publication status.
- **Pricing:** price, currency, and valid promotions.
- **Inventory:** available quantity/status.
- **Recommendations:** related products.

An operations dashboard may need figures from Orders, Payments, Fulfillment, and Analytics. An account overview page may need balance, recent transactions, limits, and notifications.

In a distributed system, each source has its own deployment lifecycle, database, quotas, and fault profile. When one source fails, **failing the entire query** is sometimes overly harsh; however, **fabricating a response that looks complete** can be far more dangerous.

Examples:

- Recommendations fails: you can still display the product and hide the recommendation block.
- Pricing fails: you can show the description, but must not allow purchase using an unverified old price.
- Inventory fails: never default to "in stock."
- Payments fails on a dashboard: never report total revenue by silently treating unreachable payments as 0.
- Account Balance fails: never treat yesterday's balance as current to authorize a money transfer.

The crux of this topic is **semantically accurate partial results**: the system must indicate what is known, what is unknown, how fresh the data is, and which actions remain permitted.

### Learning Objectives

After this lesson, learners can:

1. Distinguish unavailable sources, nonexistent data, empty responses, and stale data.
2. Classify required, optional, and substitutable data by business context.
3. Design responses expressing per-component status, confidence, and data provenance.
4. Configure deadlines, timeouts, retry budgets, circuit breakers, bulkheads, and fallbacks appropriately.
5. Choose among fail-fast, graceful degradation, stale caches, and asynchronous materialized read models.
6. Handle fan-out, joins, pagination, partial totals, and consistency across independent sources.
7. Design UIs that never confuse "none" with "failed to load."
8. Test failure modes and define SLOs for both complete results and usable results.

## 2. Distinguish Data States Before Choosing a Fallback

A common mistake is collapsing every case into `null`, `false`, `0`, or an empty list. Those representations carry distinct meanings.

| State | Interpretation | Example | Handling |
| --- | --- | --- | --- |
| `AVAILABLE` | Eligible data successfully queried | Current price confirmed by Pricing | Display/use per contract |
| `EMPTY` | Query succeeded with zero records | No recommended products | Render valid empty state |
| `NOT_FOUND` | Requested entity does not exist or may not be disclosed | Product ID does not exist | 404 or corresponding policy |
| `UNAVAILABLE` | Source unreachable | Service timeout, 503, network partition | Make no data assumptions; apply conditional fallback |
| `PARTIAL` | Some sections succeeded, others did not | Description and images present, price missing | Clearly mark missing parts; lock risky actions |
| `STALE` | Older data present, unverified against live source | Inventory snapshot from 5 minutes ago | Record staleness; use only if business permits |
| `INVALID` | Returned data fails validation | Negative price or wrong currency unit | Treat as data error; never publish as valid |
| `CONFLICTING` | Multiple sources return contradictory facts | Order canceled yet fulfillment shows in transit | Apply source-of-truth/reconciliation policy |
| `UNKNOWN` | Insufficient evidence to conclude | Payment status lost during timeout | Set unknown status; never guess |

An HTTP 200 returning an empty list is not the same as a request timeout. A `0` from an authoritative system is not the same as `null` from a failing read path. This distinction must flow from adapters all the way to responses and UI.

### 2.1. Bad Example: Turning Errors into Valid Values

~~~java
// Anti-pattern: Inventory errors are disguised as "0 items in stock."
int stock;
try {
    stock = inventory.getAvailableQuantity(productId);
} catch (Exception e) {
    stock = 0;
}
~~~

This code conflates three situations: genuinely out of stock, nonexistent product, and unreachable inventory service. It drives false conclusions, corrupts reports, and hides outages from operations.

### 2.2. Semantic Representation

~~~java
sealed interface AvailabilityResult
    permits Available, OutOfStock, UnknownAvailability {}

record Available(int quantity, Instant checkedAt)
    implements AvailabilityResult {}

record OutOfStock(Instant checkedAt)
    implements AvailabilityResult {}

record UnknownAvailability(
    String reasonCode, Instant lastKnownAt)
    implements AvailabilityResult {}
~~~

This example uses Java sealed types to express states explicitly. In production, align the model with Java version, API schemas, and domain rules. A source returning `UNKNOWN` must never be silently converted into `AVAILABLE`.

## 3. First Understand What "Complete" Means for the Use Case

A complete result does not mean "every service returned success." Some services provide optional data, so the application can fulfill the use case even if they fail.

Consider the product page:

| Component | Criticality | On Failure | Can the Page Still Be Served? |
| --- | --- | --- | --- |
| Catalog product identity | Required | Unknown which product this is | Usually no |
| Catalog images | Important but substitutable | Show placeholder image if policy allows | Yes |
| Pricing quote | Required to commit purchase price | Hide/disable buy CTA, report price unconfirmed | Viewable, not purchasable |
| Inventory availability | Required to place/reserve order in some models | Show `UNKNOWN`, disable or defer to "recheck" | Viewable; action per policy |
| Recommendations | Optional | Hide recommendation block | Yes |
| Ratings/reviews | Optional | Hide or mark temporarily unavailable | Yes |

A field may be **optional for a read view** yet **mandatory for a write command**. Stale prices may serve illustrative display if clearly labeled; when placing an order, Pricing or the checkout application service must verify business rules strictly.

### 3.1. Classifying Data by Business Policy

Three tiers can be used:

1. **Critical / required:** core behavior cannot proceed without it; must fail closed or enter a pending state.
2. **Degradable:** partial value can still be delivered with a defined fallback; degradation must be surfaced.
3. **Optional:** absence does not impair the core; the UI block can be hidden, while still measuring and alerting operationally.

Classification is not fixed by microservice name. Recommendations are normally optional, yet could be critical in a clinical or credit decision if they actually perform a mandatory check. Always confirm with the domain owner.

### 3.2. Journey Dependency Matrix

A system might specify:

- Product Detail — Catalog critical, Pricing important, Inventory important, Recommendations optional.
- Checkout Preview — Pricing and Cart critical, Inventory per policy; Recommendations optional.
- Submit Order — Ordering/application workflow critical; never substitute arbitrary cached results.
- Sales Dashboard — Orders critical for order counts; Payments critical for captured revenue; Analytics optional if labeled.
- Customer Support Screen — Order status critical, audit history important, chat suggestions optional.

Write this matrix before adding retries or circuit breakers. You cannot choose responsible fallbacks until you know which decisions each field drives.

## 4. Cross-Service Queries Take Many Shapes

### 4.1. Synchronous Fan-Out / API Composition

~~~text
                   +--> Catalog -----------+
                   |                       |
User --> BFF ------+--> Pricing -----------+--> Compose view
                   |                       |
                   +--> Inventory ---------+
                   |                       |
                   +--> Recommendations ---+
~~~

A BFF/API aggregator calls multiple services and combines results at request time. Simple for a few sources, yet governed by **tail latency**, per-source failure rates, and downstream call counts.

### 4.2. Sequential Dependency Chain

~~~text
User --> BFF --> Orders --> Payments --> Ledger
~~~

When each downstream can be called only after the previous output arrives, timeouts stack and errors cascade. Evaluate whether the logic belongs in a dedicated application service or can be restructured into independent parallel steps.

### 4.3. Asynchronous Projection / Materialized Read Model

~~~text
Orders ---- OrderChanged -----+
                              |
Payments -- PaymentChanged ---+--> Projection builder --> Read DB
                              |
Shipping -- ShipmentChanged --+
                                                     |
User --> Query API --------------------------------> Read DB
~~~

When a screen repeatedly aggregates multiple sources and requires predictable latency, build a **query-dedicated read model** from defined events/CDC/contracts. Queries then avoid calling every service per request, at the trade-off of eventual consistency, freshness, replays, and projection errors.

### 4.4. Federated Query / Query Gateway

A query layer decomposes a question into requests across multiple sources and joins/aggregates them. Flexible, yet prone to N+1 queries, heavy scans, weak size controls, and non-atomic snapshots across sources. Runtime cross-domain querying never grants direct access to another service's private database.

### 4.5. Batch or Background Reports

When reports scan large volumes or slow sources, create an **asynchronous report job**, returning a tracking ID, per-source status, final output, and incomplete sections. This is far better than holding an HTTP request open for minutes.

## 5. Response Policies When a Source Fails

### 5.1. Fail-Fast

If a required source fails, return an error immediately rather than crafting a half-baked response that looks valid.

Example: a query deciding whether to allow a bank transfer must verify balance and account permissions. If required data cannot be confirmed, reject or enter a pending verification state instead of guessing.

**Pros:** unambiguous, protects correctness, easy to reason about.  
**Cons:** the whole use case becomes unavailable even when other data remains readable.

### 5.2. Partial Success / Graceful Degradation

Return confirmed sections, explicitly mark missing sections caused by errors, and adjust permitted interactions.

Example:

~~~json
{
  "product": {
    "id": "p-101",
    "title": "Camera"
  },
  "purchase": {
    "status": "UNAVAILABLE",
    "price": null,
    "availability": "UNKNOWN",
    "canCheckout": false
  },
  "recommendations": {
    "status": "UNAVAILABLE",
    "items": []
  },
  "meta": {
    "completeness": "PARTIAL",
    "unavailableSources": ["pricing", "recommendations"]
  }
}
~~~

Here, an empty `items` array does not mean "there truly are no recommendations": the `status` field explicitly indicates that section **failed to load**.

### 5.3. Stale-But-Usable

Serve previously cached data when the live source is unavailable, provided:

- The data type permits staleness.
- Age stays within agreed bounds.
- Users are informed it is not live if that affects decisions.
- Write actions re-verify against authoritative sources.
- Source status and data age remain observable.

For example, banners, images, and public descriptions tolerate older caches far longer than prices, inventory, permissions, or balances.

### 5.4. Grounded Default Values

A default value is safe only when **it carries genuine business meaning**. Missing an optional "brand story" block can cleanly hide that block. Never default price to `0`, payment status to `success`, or stock to `0` merely to avoid nulls.

### 5.5. Deferred Result / Pending

For sources requiring confirmation that cannot answer immediately, return an operation ID, `PENDING` status, and a way to check back later. This requires a workflow owner, state machine, deadlines, and explicit error handling. `PENDING` is not `SUCCEEDED`.

### 5.6. Refuse to Serve / Maintenance Mode

When missing data governs critical, financial, legal, or authorization decisions, no safe fallback exists. Returning 503, a maintenance message, or "please try again" is responsible engineering—not a UX failure.

## 6. Do Not Confuse HTTP Success with Business Completeness

HTTP status describes protocol outcome; business completeness must be expressed in the contract.

Common approaches:

| Scenario | HTTP Handling | Payload |
| --- | --- | --- |
| All essential parts present | 200 | Data + `COMPLETE` status |
| Optional part missing, core usable | Often 200 per contract | Data + `PARTIAL`, unavailable sections |
| Critical source unavailable | 503 or suitable error code | Error code + retry guidance |
| Invalid request input | 400/422 per convention | Validation error |
| Resource genuinely nonexistent | 404 per policy | Clear semantic not-found |
| Result available later | 202 if operation/job accepted | Operation ID + status URL |
| Insufficient auth or permissions | 401/403 per case | Never leak unauthorized resources |
| Source returned invalid schema | 502/500 or normalized code | Prevent presenting invalid data |

**Do not default to HTTP 206 Partial Content** for missing business data. 206 is defined for HTTP byte-range requests. HTTP 207 Multi-Status originates from WebDAV and should be used only if contracts and clients explicitly support it. For standard composite APIs, 200 plus explicit completeness fields is clearer, provided required data remains accurate.

Nor should you return a fixed HTTP 200 for every failure and leave the frontend guessing from an `error` field; that hides errors and undermines HTTP monitoring.

### 6.1. Example Response with Per-Component Status

~~~json
{
  "data": {
    "order": {
      "id": "o-742",
      "status": "SHIPPED"
    },
    "payment": null,
    "shipment": {
      "carrier": "Carrier A",
      "status": "IN_TRANSIT"
    }
  },
  "sections": {
    "order": {
      "status": "AVAILABLE",
      "asOf": "2026-11-11T08:35:20Z"
    },
    "payment": {
      "status": "UNAVAILABLE",
      "reasonCode": "PAYMENTS_TIMEOUT",
      "retryable": true
    },
    "shipment": {
      "status": "AVAILABLE",
      "asOf": "2026-11-11T08:34:58Z"
    }
  },
  "meta": {
    "completeness": "PARTIAL",
    "requestId": "req-c8e2"
  }
}
~~~

Timestamps illustrate shape only. An `asOf` field might indicate source confirmation time, projection write time, or composition time; define its meaning clearly in the API.

### 6.2. An Unusable Schema

~~~json
{
  "orderId": "o-742",
  "paymentAmount": 0,
  "paymentStatus": null,
  "shipmentStatus": "",
  "errors": ["some service failed"]
}
~~~

Callers cannot tell whether `0` is real or a fallback, what an empty string means, which service failed, or whether proceeding is safe. Guessing leads different clients to incompatible conclusions from the same payload.

## 7. Designing a Per-Source Result Model

Structured result types prevent error masking:

~~~text
SourceResult<T> =
  Available(value, asOf, sourceVersion)
  | Empty(asOf)
  | NotFound
  | Stale(value, asOf, maxAllowedAge)
  | Unavailable(errorCode, retryable, observedAt)
  | Invalid(reasonCode)
~~~

This is a logical model; you need not serialize every field into the public API. The application layer classifies outcomes, then the BFF builds a view model tailored to each experience.

### 7.1. `SourceResult` Differs from Overall Request Result

Example:

- Catalog: `Available`.
- Pricing: `Unavailable`.
- Inventory: `Available`.
- Recommendations: `Empty`.

The final response may be `Partial`, **rendering the page while disabling checkout**. Never judge overall status by counting successes (3 of 4); what matters is **criticality and the impact of the failing source**.

### 7.2. Aggregation Matrix

| Catalog | Pricing | Inventory | Recommendation | Interpretation |
| --- | --- | --- | --- | --- |
| Available | Available | Available | Available | Complete page |
| Available | Available | Available | Unavailable | Usable page, hide recommendations |
| Available | Unavailable | Available | Available | View product, do not commit price |
| Available | Available | Unavailable | Available | View product, stock status unknown |
| Unavailable | Available | Available | Available | Insufficient base data to build page |
| NotFound | Any | Any | Any | Product truly nonexistent per authoritative source |
| Stale | Available | Available | Available | Use stale Catalog only if policy permits |

Distinguish **verified Catalog `NotFound`** from Catalog `Unavailable`. Never return 404 on Catalog timeout: failing to query data does not prove an entity is absent.

## 8. Time Budgets: Prevent Slow Sources from Blocking the Whole Screen

### 8.1. End-to-End Deadline

Suppose the BFF's response target is ~800 ms. It must budget time for gateway/network, BFF processing, downstream calls, and serialization.

~~~text
Client -> Gateway/BFF: 100 ms
Auth + parsing:         70 ms
Downstream fan-out:    450 ms
Composition:            80 ms
Safety margin:         100 ms
Total budget:          800 ms
~~~

Numbers are purely illustrative, not universal SLOs.

If Recommendations misses the optional deadline, the BFF drops it and returns core results. If Pricing is critical, the BFF returns an error or unpurchasable state. Either way, **never wait indefinitely**.

### 8.2. Propagate Deadlines Rather Than Summing Arbitrary Timeouts

If the gateway has only 600 ms left before deadline and the BFF calls three services sequentially with 1,000 ms timeouts each, total latency far exceeds expectations. Propagate or compute remaining budget per call.

~~~text
requestDeadline = absolute timestamp or remaining budget

BFF:
  timeRemaining = deadline - now
  catalogTimeout = min(policyCatalog, timeRemaining)
  pricingTimeout = min(policyPricing, timeRemaining)
  recommendationsTimeout = min(policyOptional, timeRemaining)
~~~

Understand connect, TLS handshake, read, per-attempt, and total-request timeouts; a single timeout setting rarely covers every phase.

### 8.3. Parallel Calls for Independent Sources

When Catalog, Pricing, and Inventory have no data dependencies, parallel execution cuts latency—though parallelism also raises peak load, connection usage, and tail risk.

~~~text
                  +--> Catalog (180 ms) --------+
                  |                             |
Query -> BFF -----+--> Pricing (270 ms) --------+--> Compose
                  |                             |
                  +--> Inventory (220 ms) ------+
                  |                             |
                  +--> Recommendations (timeout)-+  optional
~~~

When the deadline arrives, the BFF merges completed results with failure/timeout statuses for unfinished branches. Do not mistake canceling a future in the BFF for guaranteeing the downstream server stopped processing.

## 9. Retries: Retry Only When Success Is Plausible

Retries can overcome brief network hiccups, yet also amplify load.

### 9.1. When Retries Make Sense

- Transient failures from which the upstream typically recovers quickly.
- Read-only/idempotent requests, or side-effecting operations protected against duplicates.
- Sufficient budget remains before the deadline.
- Retry budget has not been exhausted.
- No signals indicate severe downstream overload needing load shedding.

### 9.2. When Not to Retry

- Invalid inputs.
- 403 and definitive permission denials.
- Authoritatively nonexistent resources.
- Expired deadlines.
- Widespread upstream outages where retries worsen congestion.
- Non-idempotent commands lacking duplicate protection.

### 9.3. Retry Amplification

A client SDK retries twice; the gateway retries twice; the BFF retries three times across four downstream calls. Attempt counts multiply dramatically even without malicious intent. Design an **end-to-end retry budget** and pick deliberately which layer retries.

### 9.4. Backoff and Jitter

For less latency-sensitive operations, exponential backoff with jitter prevents synchronized retry storms. For a UI request with a 500 ms budget, long retry delays help little; returning partial/error states is often safer.

**Principle:** never let retries turn a sustained service outage into thousands of futile queries.

## 10. Circuit Breakers and Bulkheads

### 10.1. Circuit Breakers

A circuit breaker temporarily halts calls to a consistently failing source, cutting hopeless requests and protecting BFF latency.

Logical state machine:

~~~text
CLOSED
  | failures exceed threshold
  v
OPEN -- after recovery window --> HALF_OPEN
  ^                                   |
  | failure                           | limited trial calls
  +-----------------------------------+
                                      |
                                      +-- success --> CLOSED
~~~

While `OPEN`, the adapter returns `Unavailable` fast. Never equate "circuit open" with "no data." Circuit breakers can also oscillate if thresholds are overly sensitive or all clients open/close in lockstep.

### 10.2. Bulkheads

Bulkheads isolate resource pools per dependency. Slow Reporting calls must not exhaust threads/connections needed by critical Billing requests. Bound concurrency, connection pools, queue capacity, and execution isolation per downstream group.

~~~text
BFF worker capacity
   |
   +-- Pricing calls: max N concurrent
   +-- Inventory calls: max M concurrent
   +-- Recommendation calls: max K concurrent
~~~

Tune N/M/K from production workload measurements. Too low triggers false rejections under load; too high overloads downstreams. Bulkheads do not replace backpressure or capacity planning.

### 10.3. Fallbacks When a Breaker Opens

Apply the same fallback policy as normal `Unavailable` responses: hide optional sections, serve valid cached read-only data as stale, or fail/mark `UNKNOWN` for critical data. Never let an open breaker emit fake valid defaults.

## 11. Caching and Stale Data: Match Risk Level

Caches reduce real-time source dependency, yet stale caches can corrupt business truth.

### 11.1. Options

| Strategy | Idea | Notes |
| --- | --- | --- |
| Cache-aside | Query cache; on miss call source and populate | Stampede, TTL, invalidation |
| Stale-while-revalidate | Serve stale within valid window, refresh asynchronously | Needs staleness cap and clear notice |
| Stale-if-error | Serve stale only when source fails | Must record staleness and contract |
| Precomputed read model | Build from events/CDC into query store | Eventual consistency, lag, replay |
| Last-known-good snapshot | Retain verified snapshot | Fits low-churn data; not all domains |
| No cache | Always query authoritative source | Fits strict data, must handle failures explicitly |

### 11.2. Data Freshness Budgets

**Illustrative** examples:

- Images and marketing copy: longer staleness fine if content versions are published.
- Ratings/recommendations: minutes of staleness acceptable depending on UX.
- Promotional prices: tighter bounds and re-verification before writes.
- Inventory: volatile; display-only stale data marked informational.
- Available balances and transaction permissions: never use UI caches as proof for monetary commands.
- Access rights: caches must respect revocation policies; never sustain revoked access.

Never pick TTLs purely from technical convenience. Tie TTLs to **business-acceptable error or staleness bounds**.

### 11.3. Timestamps and Provenance

A stale response should expose facts such as:

~~~json
{
  "value": {
    "estimatedStock": 12
  },
  "status": "STALE",
  "source": "inventory-projection",
  "dataAsOf": "2026-11-11T08:00:00Z",
  "servedAt": "2026-11-11T08:05:00Z",
  "ageSeconds": 300,
  "isAuthoritativeForCheckout": false
}
~~~

Clarify timestamp meaning: event time, projection update time, or read time. If upstream clocks are unsynchronized, avoid asserting absolute precision.

### 11.4. Cache Stampede

When a popular key expires while the source is degraded, thousands of requests can hammer upstream at once. Use request coalescing/single-flight, TTL jitter, bounded refresh concurrency, and controlled stale fallbacks. Never let caching amplify a downstream incident.

### 11.5. Negative Caching

Authoritative `NotFound` results may be cached briefly in certain cases. However, timeouts/503s must never be cached as "resource does not exist." Separate valid-empty/valid-not-found cache entries from error states.

## 12. Joining Cross-Service Data When One Side Is Missing

Aggregated queries commonly join by ID, e.g., Order + Payment + Shipment. Join semantics carry business consequences.

### 12.1. Inner Joins Are Dangerous When Sources Fail

Suppose 100 orders exist and Payments temporarily fails for 30 of them. If the aggregator keeps only orders with Payment data, the UI shows 70 orders and reports "Total orders: 70." Users may think 30 orders vanished. That is **query-design data loss**, not truly 70 orders.

### 12.2. Left Join with Source Status

Start from authoritative Orders as the base set, attaching Payment and Shipment where reachable:

~~~text
Order o-1: payment AVAILABLE, shipment AVAILABLE
Order o-2: payment UNAVAILABLE, shipment AVAILABLE
Order o-3: payment AVAILABLE, shipment EMPTY
~~~

Use "Payment EMPTY" only when Payments confirms zero records per contract. On timeout, report `UNKNOWN`/`UNAVAILABLE`.

### 12.3. The Base Set Itself May Be Incomplete

If the Orders query returns partial results due to timeout, pagination, or a missing shard, a left join cannot repair it. Mark the response **base set incomplete** and avoid presenting totals as full statistics.

### 12.4. Keys and Join Correctness

- Join on stable contracted business IDs, never display names.
- Scope IDs by tenant to prevent cross-customer collisions.
- Respect one-to-many cardinalities so row multiplication does not inflate sums.
- Verify currency and units before aggregating.
- Track versions/effective times when sources reflect differing instants.
- Never silently drop unmatched rows without verifying absence is valid.

## 13. Aggregating Numbers Under Partial Results

This is especially severe in dashboards and financial reports.

### 13.1. Never Silently Treat Failed Sources as Zero

Suppose a dashboard sums revenue across three regions:

| Region | Outcome | Value |
| --- | --- | ---: |
| Region A | `AVAILABLE` | 400M |
| Region B | `AVAILABLE` | 300M |
| Region C | `UNAVAILABLE` | Unknown |

Displaying "System-wide revenue: 700M" unqualified misleads readers into assuming a complete total. A clearer representation:

~~~json
{
  "metric": "recognizedRevenue",
  "value": 700000000,
  "currency": "VND",
  "scope": "KNOWN_REGIONS_ONLY",
  "completeness": "PARTIAL",
  "regionsIncluded": ["A", "B"],
  "regionsUnavailable": ["C"],
  "displayAsFinalTotal": false
}
~~~

700M is a **known-regions subtotal**, not a global total. If a critical region is missing, consider omitting any total and showing an unavailable state.

### 13.2. Partial Counts and Pagination

If a query returns 50 rows from two shards while a third shard fails:

- `totalCount` from two shards is not the system-wide `totalCount`.
- Next-page cursors miss shard data and may break once the shard recovers.
- Global sort order may be wrong if the missing shard holds newer records.
- Clients may skip records if paging across incomplete results.

Declare page completeness and cursor contracts; consider failing fast for screens demanding full accuracy and ordering.

### 13.3. Estimates Are Not Actual Figures

Analytics systems may show estimates with confidence intervals under approved models, but must never disguise missing data as arbitrary estimates. When estimating, distinguish estimates from observed totals, methodology, and confidence bounds.

### 13.4. Impact on Automated Decisions

A human-read dashboard may tolerate partial displays. Automated systems making credit, tax, or payout decisions may forbid partial data entirely. Bind policies to consumer needs, not producers alone.

## 14. Consistency: Sources Correct Individually, Skewed Across Time

Even when every service is healthy, a cross-service query can fetch data **outside a single snapshot**.

Example:

1. Orders returns `"PAID"` at 10:00:01.
2. Payments returns `"REFUNDED"` at 10:00:03.
3. Shipping returns `"DELIVERED"` at 10:00:05.

All three answers were valid at their respective instants without forming a consistent transactional snapshot. If the BFF infers "definitely paid and not refunded," the conclusion is wrong.

### 14.1. Consistency Levels

- **Best-effort view:** sources read near current time, tolerating seconds of skew.
- **Snapshot as-of:** queries synchronized to a watermark or snapshot version.
- **Read-your-writes:** users immediately see their own updates per contract.
- **Strong consistency for critical decisions:** executed at an owning domain service with proper transactional checks.
- **Eventual consistency projection:** event-updated read model with managed lag and freshness metadata.

Calling multiple HTTP APIs "simultaneously" never yields a strong cross-service snapshot. True snapshots require versioning, watermarks, snapshot storage, or keeping decisions inside the right bounded context.

### 14.2. Watermarks and Projection Lag

A read model may record:

~~~json
{
  "projectionVersion": "v4",
  "lastAppliedEventTime": "2026-11-11T08:28:00Z",
  "lastAppliedSequence": 745821,
  "status": "LAGGING"
}
~~~

Illustrative only. `lastAppliedEventTime` depends on event time and source clocks; offsets/sequences generally scope to a partition/stream. Never use an arbitrary sequence number to claim all services are synchronized.

### 14.3. Data Conflicts Do Not Vanish with Retries

If Orders and Payments report conflicting states, causes include event lag, races, or business bugs. Blindly retrying may flip display states while adding load. Identify the source of truth and maintain reconciliation processes.

## 15. API Gateway, BFF, Query Aggregator, and Domain Owners

### 15.1. BFF/Aggregator Combines Views Without Owning Truth

A BFF tailors screens, orchestrates read-only calls, and maps `UNAVAILABLE` states. It must not:

- Recalculate bank balances using custom formulas violating domain contracts.
- Confirm payments from cached states unapproved by Payments.
- Write directly to microservices' databases as shortcuts.
- Enforce business invariants without an owning domain service.
- Arbitrate conflicts across bounded contexts without contracts.

### 15.2. Gateways Are Not the Place for Every Partial Failure Rule

Gateways handle TLS, routing, rate limits, and edge policies. While some gateways offer response aggregation plugins, logic like "hide buy button if price is missing, still render if recommendations fail" is UX/domain knowledge. Burying those rules in giant gateway configs harms testing, observability, and ownership.

### 15.3. Dedicated Query Service / Read Model

When multiple consumers share a stable read model like `OrderOverview`, create an owned query service with its own projection store fed by source events. It must never become a service snooping across everyone's databases. Define data contracts, schema evolution, event completeness, and lag ownership.

### 15.4. When Workflows Are Needed Instead of Query Aggregation

If the user creates new cross-service state (placing orders, issuing refunds, granting access), aggregating reads is insufficient. Use an application/workflow owner handling retries, idempotency, compensation, and business state. **Query-time graceful degradation** must never mask command failures.

## 16. GraphQL and Partial Errors

GraphQL can return both **`data` and `errors`** in one response for field-resolution failures. While convenient, poor schema design causes clients to confuse `null` with "no value."

Example:

~~~json
{
  "data": {
    "product": {
      "id": "p-101",
      "title": "Camera",
      "price": null,
      "reviews": []
    }
  },
  "errors": [
    {
      "message": "Pricing temporarily unavailable",
      "path": ["product", "price"],
      "extensions": {
        "code": "UPSTREAM_UNAVAILABLE"
      }
    }
  ]
}
~~~

Here `price=null` reflects a resolver failure, distinct from validly having no price. Define nullability and error codes so clients react properly. With non-null fields, GraphQL error propagation bubbles nulls upward; design schemas carefully so optional field failures do not crash the entire query.

### 16.1. DataLoader and N+1

A GraphQL query fetching 50 orders and calling Payments individually per order triggers 50 downstream calls. When Payments slows down, fan-out times out the query. Apply batching, per-request caching, or read models. Still, DataLoader cannot solve partial totals or missing-data consistency.

### 16.2. Do Not Rely on "HTTP 200" Alone

A GraphQL operation can return HTTP 200 while carrying errors on critical fields. Monitor completion and critical-field error rates, not HTTP status alone.

### 16.3. Avoid Making Every Field Nullable to Hide Errors

Making everything nullable forces clients to guess whether `null` means absent, unauthorized, or infrastructure failure. Expose typed result/status wrappers where missing data carries product meaning.

## 17. Security When Cross-Service Queries Partially Fail

### 17.1. Permission Denied Is Not Source Unavailable

If a user lacks permission to read Payment, the aggregator must not retry with a privileged service account or fall back to a shared cache. Return `FORBIDDEN`/`REDACTED` per contract. Public APIs may conceal whether a resource exists, while internal telemetry classifies it properly to avoid blind retries.

### 17.2. Prevent Cache Fallbacks from Leaking Tenants

If a BFF caches `OrderOverview` solely by `orderId` without tenant/owner checks, a source failure could serve another user's cached order. Apply cache keys and authorization checks even when upstreams are skipped.

### 17.3. Stale Data Can Carry Stale Permissions

Revoked access not yet reflected in a projection poses a risk. Authorization fields need strong contracts; never rely on expired cached roles/ownership solely because IAM is unreachable.

### 17.4. Per-Component Authorization

A composite response may mix public Catalog data, tier-specific Pricing, internal Inventory, and sensitive Payment history. Enforce field/section-level permissions rather than guarding only the outer endpoint broadly.

### 17.5. Avoid Leaking Infrastructure Details in Error Messages

Return stable `reasonCode`s like `PRICE_TEMPORARILY_UNAVAILABLE` in payloads. Keep internal hostnames, tokens, stack traces, and database queries strictly in internal logs alongside `traceId`, status, timeout, and attempts.

## 18. Running Example: Order Detail Page

Context: a user opens the order detail page backed by three sources:

- Orders: order identity, status, and line items.
- Payments: payment information.
- Shipping: delivery location/progress.

### 18.1. Request Contract

~~~http
GET /v1/orders/o-742/overview
Authorization: Bearer <token>
Accept: application/json
~~~

Suppose Orders succeeds, Payments times out, and Shipping succeeds. One response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{
  "order": {
    "id": "o-742",
    "status": "CONFIRMED",
    "items": [
      {"sku": "SKU-10", "quantity": 2}
    ]
  },
  "payment": {
    "status": "UNAVAILABLE",
    "details": null,
    "retryable": true
  },
  "shipment": {
    "status": "AVAILABLE",
    "trackingState": "IN_TRANSIT",
    "lastUpdatedAt": "2026-11-11T08:30:00Z"
  },
  "meta": {
    "completeness": "PARTIAL",
    "requestId": "req-519",
    "unavailableSections": ["payment"]
  }
}
~~~

This illustrates a contract for an **informational read screen**. It does not confirm the order was paid. Any "Refund" or "Ship" buttons must validate preconditions at the domain command owners.

### 18.2. UI When Payments Is Missing

~~~text
Order #o-742
Order status: Confirmed
Shipping: In transit

Payment:
[Unable to load payment status]
Please try refreshing later.

[Recheck payment]    [Contact support]
~~~

If payment data is genuinely `EMPTY`, the UI may say "No payment transaction yet" **only when Payments confirms it**. When Payments times out, the UI must never print "Unpaid."

### 18.3. If Orders Fails

Orders owns resource identity and authorization. The BFF returns 503 or an error page—never stitch orphaned payment/shipping records and claim the order was found. Some systems provide an explicitly authorized failover read model, which must be an **intentional design**, not an ad-hoc fallback.

### 18.4. If Shipping Has Stale Records

The BFF may display "Updated at 15:30" with a "May be delayed" badge if policy permits. Yet for deciding "order delivered to release payout," use authoritative sources and checks—never stale UI data.

## 19. Second Example: Multi-Region Revenue Dashboard

Suppose a Dashboard queries RegionA, RegionB, and RegionC for revenue.

~~~text
                    +-- RegionA: 400M --+
Dashboard Query ----+-- RegionB: 300M --+--> Aggregator
                    +-- RegionC: timeout+
~~~

If meant for **regional informational reference**, you can return:

~~~json
{
  "regions": [
    {"id": "A", "status": "AVAILABLE", "revenue": 400000000},
    {"id": "B", "status": "AVAILABLE", "revenue": 300000000},
    {"id": "C", "status": "UNAVAILABLE", "revenue": null}
  ],
  "knownSubtotal": 700000000,
  "overallTotal": null,
  "currency": "VND",
  "completeness": "PARTIAL"
}
~~~

If used for **financial period closing**, refuse to finalize the report and leave the job in `FAILED`/`PENDING_RECONCILIATION` until all data arrives. The same source failure yields different policies depending on business purpose.

### 19.1. Do Not Sum Differing Currencies

If RegionB returns USD and A returns VND, raw numbers cannot be summed. When FX rates are unavailable, return per-currency subtotals or declare insufficient data. Failures extend beyond HTTP timeouts—**schema/unit mismatches** are validity errors too.

### 19.2. Do Not Equate Missing Regions with Zero Sales

In dashboards, `0` means "measured zero revenue." `UNAVAILABLE` means "unknown." Confusing the two corrupts business alerts.

## 20. Java Example: Classifying Source Outcomes Instead of Swallowing Exceptions

### 20.1. Defining `SourceResult`

~~~java
public sealed interface SourceResult<T>
    permits SourceResult.Available, SourceResult.Empty,
            SourceResult.Unavailable {

    record Available<T>(T value, Instant asOf)
        implements SourceResult<T> {}

    record Empty<T>(Instant asOf)
        implements SourceResult<T> {}

    record Unavailable<T>(String code, boolean retryable)
        implements SourceResult<T> {}
}
~~~

This illustrates three core states. Real systems may add `NotFound`, `Forbidden`, `Invalid`, and `Stale` using generics/records matching the Java version.

### 20.2. Error-Classifying Adapter

~~~java
public final class PricingAdapter {
    private final PricingHttpClient client;

    public SourceResult<Price> readPrice(String productId) {
        try {
            Price price = client.fetchPrice(productId);
            if (price == null) {
                // Use Empty only if the contract explicitly defines null that way.
                return new SourceResult.Empty<>(Instant.now());
            }
            return new SourceResult.Available<>(
                price, price.observedAt());

        } catch (UpstreamTimeoutException ex) {
            return new SourceResult.Unavailable<>(
                "PRICING_TIMEOUT", true);

        } catch (UpstreamServiceException ex) {
            return new SourceResult.Unavailable<>(
                "PRICING_UNAVAILABLE", ex.isRetryable());
        }
    }
}
~~~

Never catch generic `Exception` and label every fault a timeout; classify mapping, schema, and authorization failures separately. The adapter handles connect timeouts, read timeouts, authentication, and tracing at the infrastructure layer.

### 20.3. Consistent Composer Rules

~~~java
public final class ProductPageComposer {
    public ProductPageView compose(
            SourceResult<Product> catalog,
            SourceResult<Price> pricing,
            SourceResult<Availability> inventory,
            SourceResult<List<Product>> recommendations) {

        if (!(catalog instanceof SourceResult.Available<Product> c)) {
            throw new RequiredSourceUnavailableException("catalog");
        }

        boolean hasValidPrice =
            pricing instanceof SourceResult.Available<Price>;
        boolean hasValidStock =
            inventory instanceof SourceResult.Available<Availability>;

        PurchaseView purchase = new PurchaseView(
            hasValidPrice && hasValidStock
                ? PurchaseState.CHECK_REQUIRED
                : PurchaseState.UNAVAILABLE);

        return ProductPageView.of(
            c.value(),
            purchase,
            mapPrice(pricing),
            mapStock(inventory),
            mapRecommendations(recommendations),
            completenessOf(pricing, inventory, recommendations));
    }
}
~~~

**Note:** helper types and methods are pseudocode, not standalone compilable code. Even when price and availability return `AVAILABLE`, checkout still re-verifies invariants at the domain command owner. Never treat a BFF read as an unverified purchase authorization.

### 20.4. `CompletableFuture` for Independent Sources

~~~java
var catalogFuture = fetchAsync(() -> catalog.readProduct(id));
var pricingFuture = fetchAsync(() -> pricing.readPrice(id));
var inventoryFuture = fetchAsync(() -> inventory.readStock(id));
var recommendationsFuture =
    fetchAsync(() -> recommendations.readFor(id));

awaitWithinSharedDeadline(
    catalogFuture,
    pricingFuture,
    inventoryFuture,
    recommendationsFuture);

var product = resultOrUnavailable(catalogFuture);
var price = resultOrUnavailable(pricingFuture);
var stock = resultOrUnavailable(inventoryFuture);
var suggestions = resultOrUnavailable(recommendationsFuture);

return composer.compose(product, price, stock, suggestions);
~~~

This pseudocode outlines the idea. Real Java implementations need bounded thread pools, deadline propagation, cancellation semantics, exception handling, context propagation, concurrency limits, and timeout policies. Never spawn unbounded threads per HTTP request.

### 20.5. Request-Scoped Context

Each composition operation needs correlation ID, tenant, user identity, deadline, and controlled request metadata. Across async tasks, ensure security and trace contexts are never dropped or leaked across reused threads. Never write raw tokens to logs.

## 21. Domain-Driven Design: Fail Open or Fail Closed?

"Fail open" and "fail closed" are not global switches. They depend on whether the system is **reading for display** or **authorizing actions/permissions**.

### 21.1. Displaying Product Recommendations

When Recommendations fails, fail open for the main page: return complete product details and hide suggestions without endangering business invariants.

### 21.2. Selling Products with Unknown Stock

When Inventory fails, users may view product info, yet should not check out assuming "must be in stock." Adding to cart marked unchecked may suit policy; upon submitting the order, the owner must verify stock.

### 21.3. Fraud Controls

If fraud scoring is mandatory, losing the source requires blocking or holding the transaction for review rather than passing it through. If an approved risk-capped fallback exists, specify transaction types, limits, auditing, and ownership.

### 21.4. Security and Access Control

When the authorization source is down, never grant permissions merely because the user is authenticated. Short-lived cached permissions may apply only under explicit, high-assurance policy—never as a careless default.

### 21.5. UX Fallback vs. Business Fallback

A UI can say "temporarily unable to load info" instead of leaving a blank page, whereas business commands must rely on authoritative checks. This boundary prevents graceful degradation from causing invalid business behavior.

## 22. Moving from Synchronous Fan-Out to a Read Model

If a screen queries 12 services and suffers frequent partial failures, rethink the architecture instead of perpetually raising timeouts.

### 22.1. Questions Before Building a Read Model

- How many sources are truly required for the use case?
- Can read APIs be consolidated inside the owning bounded context?
- Can calls run in parallel or batches?
- Which sources have valid caches?
- Do multiple screens genuinely share the same read shape?
- Can parts be pre-materialized via events/CDC?
- How much staleness is acceptable?
- Can completeness be tracked via versions or watermarks?

### 22.2. Event-Driven Read Model

~~~text
OrderCreated / OrderUpdated ----+
                                |
PaymentCaptured / Refunded -----+--> Projection updater --> OrderOverview DB
                                |
ShipmentCreated / Delivered ----+
                                                       |
User --> Overview Query ------------------------------+
~~~

Read models deliver low query latency without runtime fan-out. Yet when event pipelines lag or drop messages:

- Projections may lack Payment or Shipping updates.
- Events may duplicate or arrive out of order.
- Replays must tolerate old schemas and avoid side effects.
- Retention may not cover full history from scratch.
- Rebuilds, checkpoints, and reconciliation are mandatory.

A read model is not automatically complete; it shifts partial-failure handling from request time to the projection pipeline.

### 22.3. Watermarks and Completeness

Track independent watermarks per source:

~~~json
{
  "sourceWatermarks": {
    "orders": "2026-11-11T08:30:00Z",
    "payments": "2026-11-11T08:29:45Z",
    "shipping": "2026-11-11T08:29:10Z"
  },
  "projectionStatus": "LAGGING",
  "completeForRequestedSnapshot": false
}
~~~

Define exactly what watermarks signify; never treat three timestamps as proof of a transactionally consistent snapshot. Multi-partition streams require partition-level progress tracking.

## 23. Designing APIs for Missing Results and Payload Invariants

### 23.1. Metadata-Enriched Response Model

One implementation style:

~~~json
{
  "data": {
    "customer": {
      "id": "c-1",
      "displayName": "Nguyen A"
    },
    "recentOrders": {
      "items": [],
      "status": "UNAVAILABLE"
    }
  },
  "meta": {
    "completeness": "PARTIAL",
    "generatedAt": "2026-11-11T08:35:00Z",
    "requestId": "req-4c71"
  }
}
~~~

When `items=[]` and `status=UNAVAILABLE`, the UI must never assume "customer has no orders." Returning `items=null` for unknown states can be even clearer; what matters is an unambiguous contract so clients do not guess.

### 23.2. Independent Per-Section Indicators

Example:

~~~json
{
  "sections": {
    "customer": {
      "status": "AVAILABLE",
      "data": {"id": "c-1"}
    },
    "recentOrders": {
      "status": "UNAVAILABLE",
      "data": null,
      "reason": "ORDERS_TIMEOUT"
    }
  }
}
~~~

This reduces confusion across independent sections at the cost of slightly longer payloads and explicit frontend state mapping.

### 23.3. Schema Evolution

When adding a new source, decide whether it is optional or required. If older clients ignore new fields, overall completeness semantics may shift unexpectedly. Version contracts or preserve compatibility, test consumers, and classify each section.

### 23.4. Error Codes and Retry Hints

Use stable error codes rather than free-form strings so clients can localize displays or decide retries. `retryable=true` hints at fault class while still requiring retry caps, backoff, and manual user retry. Never expose internal exception class names as public error codes.

## 24. Observability: Measure Usable Outcomes, Not Just HTTP 200

### 24.1. Composite API Metrics

- Request count, p50/p95/p99 latency, 4xx/5xx.
- **`COMPLETE`/`PARTIAL`/`UNAVAILABLE` rates** per endpoint/use case.
- Missing-section rates for pricing, inventory, and recommendations.
- Stale-cache response rates and data-age distributions.
- Business-action disabled rates due to critical source faults.
- Fan-out call counts, concurrency, and connection pool saturation.
- Total downstream attempts and retry amplification ratios.
- Requests terminated by deadline or client cancellation.

### 24.2. Per-Source Metrics

| Metric | Meaning |
| --- | --- |
| Upstream p50/p95/p99 | Source latency distribution |
| Timeout rate | Calls exceeding deadlines |
| 5xx rate / error codes | Source infrastructure failures |
| Circuit breaker state | Whether calls are blocked or probing recovery |
| Cache hit / stale rates | Upstream bypass and stale exposure |
| Bulkhead rejection rate | Concurrency limit saturation |
| Data validation errors | Schema/semantic contract violations |
| Projection lag | Read-model delay behind events |
| Reconciliation mismatches | Drift from authoritative sources |

### 24.3. Logs and Traces

An illustrative trace:

~~~text
GET /orders/o-742/overview (requestId=req-519)
 |
 +--> Orders GET /orders/o-742             82 ms SUCCESS
 +--> Payments GET /payments?order=o-742  300 ms TIMEOUT
 +--> Shipping GET /shipments?order=o-742 104 ms SUCCESS
 |
 +--> compose PARTIAL  -> 200
~~~

Log logical source, error code, retry attempts, remaining deadline, and completeness. Never log card details, credentials, or unnecessary PII.

### 24.4. Experience-Based Alerting

An endpoint with 99.9% HTTP 200 where 40% of responses are `PARTIAL` due to Pricing failures is still an outage. Alert on missing critical fields and impacted users, not HTTP 5xx alone.

### 24.5. Illustrative SLOs

Product-specific targets requiring validation:

- 99% of product detail requests include complete Catalog data.
- 99% of checkout preview requests obtain verified pricing within the latency budget.
- Under 2% of product details miss Recommendations under normal load.
- 95% of order overview requests return all critical sections under 500 ms.
- Stale data stays within freshness policy bounds.

A "super-fast latency" SLO is meaningless if speed is achieved by dropping critical sources.

## 25. Failure-Matrix Testing

### 25.1. Do Not Test Only the Happy Path

Test:

1. All sources return `Available`.
2. Optional source times out.
3. Critical source times out.
4. Source returns valid `Empty`.
5. Source returns `NotFound`.
6. Source returns 403.
7. Source returns invalid schema.
8. Stale cache within bounds.
9. Stale cache past bounds.
10. Two sources return conflicting data.
11. Two upstreams fail simultaneously.
12. Overall request deadline approaches zero.
13. Source recovers after circuit breaker opens.
14. Retries cause duplicate responses/attempts.
15. Partial pagination and missing shards.
16. Older client receives a response with an added section.
17. Tenant A requests tenant B's data.
18. Read model lags or stalls.
19. Source responds very slowly without erroring.
20. Cache stampede on popular key expiration.

### 25.2. Contract Tests

Source contracts must stabilize `NotFound`, `Empty`, `Forbidden`, `Retryable`, timestamps, units, and schemas. If the BFF expects 404 for "no price" while Pricing switches to 204 or empty body, UI behavior breaks easily. Contract tests catch drift pre-deploy.

### 25.3. Fault Injection

Use test doubles or controlled staging environments to inject timeouts, 503s, delays, and corrupted payloads. Never break a critical production dependency without tight blast-radius controls, runbooks, and rollback plans.

### 25.4. Property-Based / Contract Invariants

Strong test invariants:

- If Pricing is not `AVAILABLE`, `canCheckout` must never be true simply because Catalog succeeded.
- If source status is `UNAVAILABLE`, never interpret an empty list as "no records exist."
- If `partialTotal=true`, the response must never bear an `overallTotalFinal` label.
- If cache age exceeds `maxAge`, never return `AVAILABLE_FRESH`.
- If unauthorized, never fall back to cache and leak the resource.
- An `INVALID` source must never contribute to monetary sums.

These invariants can be verified automatically regardless of specific datasets.

## 26. Incident Response Plan for Unavailable Sources

A practical runbook covers:

### Step 1: Triage Blast Radius

- Which source is failing?
- Are dependent use cases critical or optional?
- How many requests/tenants/users are impacted?
- Are APIs degrading partially or failing completely?
- Is stale data exceeding permitted thresholds?
- Might business actions have executed erroneously?

### Step 2: Stabilize the Call Path

- Tighten retry limits and request fan-out.
- Enable/tune circuit breakers per tested policy.
- Throttle concurrency or shed load if backends saturate.
- Shed optional features where possible.
- Prevent cache stampedes and upstream floods.
- Temporarily disable unsafe unverified operations if needed.

### Step 3: Verify Business Truth

- Check authoritative source health.
- Audit displayed/created records and critical commands.
- Identify any decisions misled by partial/stale data.
- Trigger business remediation and owner-led audits if needed.

### Step 4: Controlled Recovery

- As the source recovers, let breakers probe gradually via half-open limits.
- Watch backlogs, caches, and projections refresh.
- Prevent all clients from refreshing simultaneously.
- Confirm completeness and freshness before declaring recovery.

### Step 5: Postmortem

- What allowed the failure to propagate?
- Did responses mask `UNKNOWN` as valid values?
- Did alerts catch elevated `PARTIAL` rates?
- Did deadlines/retries/breakers aggravate overload?
- Should runtime fan-out move to a read model or optimized domain API?

## 27. Common Anti-Patterns

| Anti-Pattern | Consequence | Better Design |
| --- | --- | --- |
| Catch-all returning `null`/0/`false` | Errors become valid conclusions | Typed results with explicit status |
| Any source failure returns 500 everywhere | Total outage from auxiliary failures | Classify critical vs. optional |
| Every source failure returns 200 "success" | Monitoring and UI miss outages | Explicit completeness/error codes |
| Treating timeouts as `NotFound` | Existing entities hidden or misprocessed | Distinguish verified 404 from `Unavailable` |
| Showing known subtotal as global total | Corrupted dashboards and decisions | Explicit partial scope and unknown total |
| Serving stale cache indefinitely | Stale facts drive bad decisions | Freshness budgets and fallback policies |
| Checking auth only on live reads, not cache | Cross-tenant/user data leaks | Enforce auth on every return path |
| Retrying every failure continuously | Extra load, higher latency, retry storms | Retry budgets and error classification |
| Chaining all upstream calls sequentially | High tail latency and cascading faults | Parallelize/batch independent calls |
| Hundreds of calls per page | N+1 and fan-out explosion | Read models, batch APIs, pagination |
| Overly long single timeouts | Blocked connections/threads, hung UX | End-to-end deadlines |
| Using 206 for all partial payloads | Violates HTTP range semantics | Contracts with explicit completeness |
| Measuring only HTTP error rates | Misses missing core data | Track completeness and staleness metrics |
| Inner joins dropping missing records | Silently loses report rows | Left joins with status or fail-fast |
| Letting BFF enforce business invariants | Duplicated logic, no source of truth | Keep in domain/application owners |
| Read models without watermarks | Invisible missing data | Lag, freshness, and completeness metadata |
| No per-section failure ownership | Unowned incidents | Assign owners, SLOs, runbooks, escalation |
| Testing only happy paths | Partial failures discovered in production | Failure matrices, contracts, fault injection |

## 28. Practice Exercise A — Multi-Source Product Page

**Context:** BFF calls Catalog, Pricing, Inventory, Reviews, and Recommendations. Catalog replies in 60 ms, Pricing times out at 250 ms, Inventory returns `"UNKNOWN"` after 120 ms, Reviews succeeds, and Recommendations returns 503.

Design:

1. A dependency matrix for the detail view and the buy button.
2. Full JSON response with data, per-section statuses, and completeness.
3. HTTP statuses for the informational page and for the pre-checkout quote endpoint.
4. UI copy when Pricing times out without fabricating prices or stock.
5. A 400 ms deadline with per-dependency timeout budgets.
6. A retry policy if Pricing returns transient 503s.
7. Which parts may use stale caches and their freshness bounds.
8. Metrics/alerts distinguishing critical Pricing from optional Recommendations.
9. Two test cases preventing "out of stock" display when Inventory fails.
10. Ways to reduce fan-out if the page calls 20 services.

**Analysis hints:** Catalog and Reviews can render; price and inventory must be marked unverified with checkout disabled or routed to re-verification per policy. Recommendations can be hidden. The page view may return partial 200; the purchase command must validate preconditions inside domain owners. Any fallback requires an explicit contract.

## 29. Practice Exercise B — Cross-Region Financial Report

**Context:** A dashboard gathers figures from five regions. Four regions respond; the fifth times out. One of the four returns USD while the others return VND. Current logic turns failed sources into 0 and prints "Total System Revenue."

Tasks:

1. Identify conclusions that must never be drawn from the available data.
2. Design schemas for observed subtotal, overall total, completeness, currency, and unavailable regions.
3. Explain differing policies for an informational dashboard versus a period-closing financial report.
4. Propose where to manage FX rates, effective timestamps, and rounding rules.
5. Design data reconciliation once the failing region recovers.
6. If the report takes 10 minutes, distinguish direct API requests from report jobs.
7. Propose completeness and deadline SLOs instead of HTTP 200 alone.
8. Write two alerts: missing source and stale source.
9. Explain how to verify data from two tenants never mixes.
10. Design tests contrasting a region with genuine `amount=0` against an `unavailable` region.

**Hints:** Subtotals can appear with clear scope, while `overallTotal` should be `null`/`unknown` if an essential region is missing. Never add mismatched currencies. Legal or financial-close reports require completion/reconciliation per contract—never close on estimates.

## 30. Sample ADR — Graceful Degradation for Order Overview

~~~markdown
# ADR: Partial Responses for Order Overview

## Context
Order Overview requires Orders, Payments, and Shipping.
Orders owns order identity and authorization.
Payments may fail transiently; Shipping may lag.

## Decision
- Querying Orders is mandatory; failures return an appropriate error.
- Payments and Shipping surface AVAILABLE, EMPTY, UNAVAILABLE,
  or STALE statuses per contract.
- If Payments is UNAVAILABLE, still show the order without
  inferring paid/unpaid status.
- If Shipping is STALE, display only within approved age limits
  with its update timestamp.
- Sensitive write commands re-verify at domain owners.
- BFF enforces overall deadlines, bounded retries, and tracing.
- Track completeness and critical-section error rates.

## Alternatives Considered
A. Fail the whole page if any source fails.
B. Always return 200 with failed fields as null.
C. Partial response with per-section statuses.
D. Use a read model for all sources.

## Consequences
- UI must handle explicit source statuses.
- Slightly richer API contract, preventing false data.
- Requires metrics and contract tests for partial data.
- Re-evaluate read models if fan-out grows costly.

## Verification
- Test Pricing/Payments timeouts, 403, 404, Empty, Stale.
- Test null/timeout never turns into business outcomes.
- Test tenant isolation across caches and upstreams.
- Measure p95/p99, partial response rates, and freshness.

## Revisit Triggers
- Partial response rate breaches SLO.
- Multiple consumers need the same aggregated view.
- Query latency and fan-out become hard to control.
~~~

## 31. Pre-Implementation Design Checklist

**Data Contracts**

- [ ] Distinguish `Empty`, `NotFound`, `Unavailable`, `Invalid`, `Stale`, and `Conflict`.
- [ ] Identify the source of truth for every field.
- [ ] Classify critical/optional/degradable per use case.
- [ ] Express response completeness and section statuses explicitly.
- [ ] Never use `null`, `0`, or empty lists to mask errors.
- [ ] Aggregated fields carry scope, units, and completeness status.
- [ ] Policies cover conflicting and multi-timestamp data.

**Reliability**

- [ ] End-to-end deadlines and per-source timeouts exist.
- [ ] Independent sources run in parallel with bounded concurrency.
- [ ] Retries are conditional, capped, and guarded against storms.
- [ ] Circuit breakers/bulkheads have owners and measured parameters.
- [ ] Cache fallbacks enforce max stale age and invariant safety.
- [ ] Permission denials are not treated as infra faults and retried blindly.
- [ ] Clear behavior defined when all or critical sources fail.

**Security and Operations**

- [ ] Tenant/user authorization applies to cache fallback paths too.
- [ ] Responses leak no internals, secrets, or unauthorized data.
- [ ] Metrics track `COMPLETE`/`PARTIAL`/`UNAVAILABLE` and section errors.
- [ ] Traces/logs capture source, deadline, retries, cache, and `requestId`.
- [ ] Alerts reflect business usefulness, not HTTP status alone.
- [ ] Runbooks cover source outages, projection lag, and recovery.
- [ ] Tests cover fault injection, contracts, and partial joins/pagination.
- [ ] Clear ownership exists for correctness and data reconciliation.

## 32. Summary

In **cross-service queries**, unavailable data sources are normal operating states to design for upfront—not exceptions to swallow wholesale. The goal is not always rendering a "pretty" page, but returning **what the system actually knows**, flagging what is unknown, and preventing dangerous actions from missing data.

A resilient design accomplishes four things simultaneously:

1. **Semantic accuracy:** separates empty results, nonexistence, query errors, and stale data.
2. **Proportional criticality:** optional parts degrade gracefully; critical parts protect invariants.
3. **Sound engineering:** applies deadlines, retry budgets, circuit breakers, bulkheads, caches/read models, and backpressure.
4. **Actionable observability:** shows which sources are missing or stale, which use cases are affected, who owns recovery, and when full health returns.

Done right, systems continue delivering value during localized failures without turning **partial results** into **fabricated completeness**.
