# Fallbacks and Acceptable Feature Degradation in Microservices

In a microservices architecture, a single user request often traverses multiple services: catalog, pricing, inventory, payment, search, recommendations, notifications, and more. A slowdown or outage in just one dependent service can cause the entire flow to fail if the system treats every capability as mandatory.

A **fallback** is substitute behavior when the primary path is unavailable—such as serving still-valid cached data, switching to a secondary provider, or hiding a non-essential widget. **Graceful degradation** is the practice of continuing to deliver core value at reduced functionality or quality within business-accepted bounds. Fallbacks are one technique used to achieve graceful degradation.

The goal is not to "return HTTP 200 at any cost." The goal is to **uphold business commitments, avoid causing harm, and isolate faults**, while making degraded parts visible to users and operations teams.

## 1. Why Are Fallbacks Needed?

Suppose a product detail page calls three services:

- **Catalog Service**: core product information.
- **Recommendation Service**: suggested products list.
- **Review Service**: ratings and customer reviews.

If Recommendation Service times out, the page can still show product details, pricing, and primary action buttons; recommendations can use an appropriate cache or be temporarily hidden. Returning an error for the entire page just because suggestions are missing turns a minor glitch into a major outage.

However, in an order confirmation flow, **final price, inventory, purchase eligibility, and payment outcomes** may be mandatory. Never substitute a default number to pretend validation succeeded. A fallback is only valid when the system still preserves business correctness.

Three states must be distinguished:

1. **Full service**: both primary and secondary data/features respond normally.
2. **Degraded service**: the core flow remains accurate while selected secondary features are substituted, delayed, or hidden.
3. **Unavailable / fail safely**: core preconditions cannot be verified; the system rejects or marks the action pending transparently.

## 2. Distinguishing Related Fault-Tolerance Mechanisms

| Mechanism | Purpose | Example |
|---|---|---|
| Timeout / deadline | Cap wait time on a dependency | Stop waiting on recommendations after 180 ms |
| Bounded retry | Retry transient errors when safe | Retry a read query once with backoff and jitter |
| Circuit breaker | Stop sending calls to a heavily failing dependency | Open the circuit and immediately return fallback results |
| Bulkhead / concurrency limit | Prevent one dependency from exhausting shared resources | Separate pools for search and payment |
| Failover | Switch to an alternate instance, zone, or provider | Read from a qualified replica |
| Fallback | Provide an alternate result or action | Use valid cache, default list, or hide suggestions |
| Graceful degradation | Policy of operating at reduced quality | Product page remains viewable without personalized picks |

These mechanisms work together. Timeouts, bulkheads, and circuit breakers protect resources; fallbacks decide **what to return or do** after a fault is detected; degradation policies decide **which capabilities are allowed to degrade**.

**Note:** Failover is not automatically safe. Replicas can lag behind primary data; a second payment provider can create duplicate charges if the first attempt's outcome is unknown.

## 3. Defining "Acceptable" by Business Semantics

Before coding a fallback, classify each dependency by criticality, data constraints, and the consequences of inaccurate results.

| Feature / Dependency | Acceptable Fault Handling | What Must Not Be Done |
|---|---|---|
| Product recommendations | Cache within allowed age or hide the recommendations block | Returning another user's data |
| Reviews, display counts | Hide or show cached numbers with an appropriate label | Presenting stale metrics as real-time |
| Search | Drop advanced ranking; return basic results if still valid | Fabricating results or bypassing access controls |
| Estimated delivery date | Show "unable to estimate yet" while allowing browsing | Promising delivery dates without basis |
| Final price, tax, promos at checkout | Block confirmation; ask to retry once verified | Using default prices or expired caches |
| Inventory / stock reservation | Confirm only after an authoritative reservation succeeds | Saying "reserved" when reservation failed |
| Login, authorization, mandatory fraud checks | Fail closed: deny protected actions | Allowing access by default because the security service failed |
| Payment | Query status by transaction/idempotency key; keep "verifying" if unknown | Treating timeout as definite failure and charging twice |
| Async notification emails | Persist durably to send later once request is safely accepted | Claiming "sent" when only queued |

Cache lifetimes such as 5 minutes or 6 hours are **design examples only**, not universal rules. Each business domain must approve maximum staleness, data sources, authorized viewers, and user messaging.

A crucial litmus test: **If a fallback returns slightly stale data, could users make wrong decisions, be billed incorrectly, see unauthorized data, or believe an unconfirmed action succeeded?** If yes, narrow the fallback or fail safely.

## 4. Common Fallback Strategies

### 4.1. Valid Cached Data

Serve recent snapshots for staleness-tolerant data, such as product images, general suggestions, or permitted delayed stats.

- Define **maximum staleness** per data type; verify record age before serving.
- Preserve authorization boundaries: cache keys must include tenant, user, or segment whenever results are permission-scoped.
- Record data source as `CACHED`, last-updated timestamp, and fallback reason.
- Handle cache misses, cache errors, and expired entries explicitly; do not fall back endlessly to arbitrarily old copies.
- Prevent cache stampedes: limit concurrent refreshes per key and avoid slamming a recovering data source.

### 4.2. Default Values or Static Content

Serve popular category defaults, generic messages, or a simplified UI. Defaults must carry **clear business meaning**. An empty list of recommendations can be valid; a price of 0, stock "available," or access "granted" usually is not.

Do not apply one blanket fallback to every error. A non-existent product ID (valid 404) does not mean the catalog service is broken; an unauthorized user (403) cannot be "rescued" with fallback data.

### 4.3. Omitting Optional Features

Hide recommendation widgets, advanced filters, charts, or personalization when their backing service fails. This is often the cheapest and easiest fallback to control.

APIs can return core data alongside per-capability degradation statuses. UIs should only show notices when helpful for users to understand a real limitation; avoid flashing technical warnings for every hidden widget.

### 4.4. Switching to an Alternate Source or Method

For example, switching from behavioral recommendations to a popular-items list, or from advanced search to a basic query. Verify data equivalence, formatting, security, cost, and load placed on the alternate path.

For secondary sources/replicas, know replication lag and read-consistency guarantees. Never assume every replica is suitable for final checkout pricing or payment status.

### 4.5. Deferred Processing, Queues, and Read-Only Mode

Operations that do not need immediate completion can be accepted for later processing **only when durably persisted with a tracking ID, retry policy, and deduplication**. `HTTP 202 Accepted` means accepted for processing—not completed. If enqueueing fails, never report acceptance.

During write incidents, some systems temporarily allow reads while disabling writes. Read-only mode must be explicitly communicated and must never let the UI imply edits were saved.

## 5. Designing Per-Capability Degradation Policies

Instead of a single global "system error" flag, define states per capability:

- **LIVE**: served by primary dependency under normal conditions.
- **CACHED**: served from backup data within age and authorization limits.
- **BASIC**: served via a simpler algorithm or reduced functionality.
- **HIDDEN**: optional block omitted from the response.
- **UNAVAILABLE**: core capability cannot execute safely.
- **PENDING**: task durably accepted, outcome not yet complete or still unknown.

Decision flow for an optional component:

~~~text
Incoming request
  -> Check remaining deadline and load limits
  -> Call primary dependency (appropriate timeout/circuit breaker)
       | success, valid data -> LIVE
       | error / slow / circuit open
       v
     Valid, authorized cache available? -> CACHED
       | no
       v
     Safe basic alternative available? -> BASIC
       | no
       v
     Component safely omittable? -> HIDDEN
       | no
       v
     Fail safely / unknown state -> UNAVAILABLE or PENDING
~~~

This ordering is a decision framework; not every service must pass through cache or `BASIC`. A solid policy documents **trigger conditions, substitute behavior, data age limits, wait caps, API status codes, UI messaging, metrics, and recovery conditions** for each capability.

Avoid endless fallback loops: service A fails → calls B → B calls A. Fallback paths should have bounded steps and latency, with fewer dependencies than the primary path whenever possible.

## 6. Time Budgets and Preventing Failure Propagation

A fallback is only useful if triggered **before the user's request expires**. Set an overall deadline for the request and allocate time to genuinely necessary steps.

Illustrative budget example for an 800 ms max product page:

| Component | Illustrative Max Budget |
|---|---:|
| Core product lookup | 350 ms |
| Optional recommendations | 180 ms |
| App processing, network, response | 140 ms |
| Variance reserve | 130 ms |
| **Total** | **800 ms** |

Once the 180 ms allotted for recommendations expires, fall back immediately; do not retry multiple times and push total duration past 800 ms. Each secondary call must draw only from the **remaining** shared deadline, even when calls run in parallel.

Coordination rules:

1. **Timeouts:** every outbound call has a time limit.
2. **Retries:** retry only eligible errors on idempotent or deduplicated operations, with max attempts, backoff, jitter, and adherence to the shared deadline.
3. **Circuit breaker:** when a dependency fails repeatedly, switch fast to fallback, then probe recovery under control.
4. **Bulkhead / concurrency limit:** prevent thousands of requests waiting on one dependency from exhausting threads, connections, or queues.
5. **Rate limit / load shedding:** under overload, prioritize core paths and shed optional features.

Aggressive retries can turn a small glitch into a request storm. A fallback can also create a new overload if every error triggers an even more expensive database query. Always measure the cost of the **fallback path**, not just the primary path.

## 7. Implementation Example: Product Page in Java

Assume the product page **requires** loading a `Product` from Catalog Service, while recommendations are optional. `RecommendationClient` already configures timeouts and a circuit breaker, mapping connection/timeout/open-circuit errors to `RecommendationFailure`. The cache only returns entries within the allowed age limit.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Optional;

record Product(String id, String name) {}

enum RecommendationMode { LIVE, CACHED, HIDDEN }

record ProductPage(
    Product product,
    List<Product> recommendations,
    RecommendationMode recommendationMode
) {}

interface ProductClient {
    Product loadRequired(String productId);
}

interface RecommendationClient {
    List<Product> loadWithin(String productId, Duration budget);
}

interface RecommendationCache {
    Optional<List<Product>> findValid(
        String productId, Duration maxAge
    );
}

class RecommendationFailure extends RuntimeException {}

final class ProductPageService {
    private final ProductClient products;
    private final RecommendationClient recommendations;
    private final RecommendationCache cache;

    ProductPageService(
        ProductClient products,
        RecommendationClient recommendations,
        RecommendationCache cache
    ) {
        this.products = products;
        this.recommendations = recommendations;
        this.cache = cache;
    }

    ProductPage load(String productId) {
        Product product = products.loadRequired(productId);

        try {
            List<Product> live = recommendations.loadWithin(
                productId, Duration.ofMillis(180)
            );
            return new ProductPage(
                product, live, RecommendationMode.LIVE
            );
        } catch (RecommendationFailure ex) {
            return cache.findValid(productId, Duration.ofHours(6))
                .map(saved -> new ProductPage(
                    product, saved, RecommendationMode.CACHED
                ))
                .orElseGet(() -> new ProductPage(
                    product, List.of(), RecommendationMode.HIDDEN
                ));
        }
    }
}
~~~

**Key points of this example:**

- If Catalog Service fails, the method does not fabricate a fake product. The API layer must handle that error per the core flow's policy.
- Only classified failures from Recommendation Service trigger the fallback; never catch broad `Exception` and mask programming, data, or authorization bugs.
- Cache is an age-checked alternative; if no valid cache exists, return an empty list marked `HIDDEN`.
- The 180 ms and 6-hour parameters are illustrative; production values must obey shared deadlines, SLAs, and business rules.
- The snippet focuses on fallback policy; HTTP client configuration, circuit breakers, tracing, permission-scoped cache keys, and logging belong in actual integration components.

A valid response when recommendations are hidden might look like:

~~~json
{
  "product": {
    "id": "p-42",
    "name": "Insulated Water Bottle"
  },
  "recommendations": [],
  "degradation": {
    "recommendations": "HIDDEN"
  }
}
~~~

The API can return HTTP 200 because **the core product flow succeeded**. Clients inspect `degradation.recommendations` to hide the recommendation section or show an appropriate notice. Never expose internal details like stack traces, hostnames, or infrastructure specifics in user responses.

## 8. When to Return 200, 202, 503, or a Business Error

HTTP status codes must reflect the **actual** outcome of the operation:

- **200 OK:** core data/business operation succeeded; optional parts may be `CACHED`, `BASIC`, or `HIDDEN`. Degraded status must appear in payload metadata and metrics.
- **202 Accepted:** async operation has been durably accepted for deferred execution; include a tracking ID and lookup instructions. Never return 202 unless the request was durably stored.
- **503 Service Unavailable:** service cannot currently deliver core capabilities because a dependency is unavailable or overloaded; provide `Retry-After` when appropriate.
- **Valid 4xx:** invalid input, insufficient permissions, missing resource, or business-rule rejection. Never mask these behind a fake success fallback.
- **Unknown outcome state:** e.g., a payment timeout after sending the request. Record `PENDING`/`UNKNOWN`, verify via the same idempotency key or transaction ID, and confirm only with proof.

Especially for payments: a timeout **does not prove** the transaction failed to process. Retrying with a new request lacking a deduplication key can charge the customer twice. Failing over to another provider must also respect anti-duplication and reconciliation rules.

## 9. Observing and Operating Graceful Degradation

API-level fallback success does not prove the system is healthy. If 90% of pages return 200 yet all recommendations disappeared, customers are still losing part of the service's value.

Track at minimum:

| Signal | Question to Answer |
|---|---|
| Degraded response rate per capability | What share of requests are in `CACHED`/`BASIC`/`HIDDEN`? |
| Fallback counts by reason | Triggered by timeout, 5xx, 429, open circuit, or cache miss? |
| Cache age at read time | Is backup content approaching its staleness limit? |
| p95/p99 latency, timeouts, retries | Are fallbacks keeping deadlines intact and avoiding retry storms? |
| Circuit breakers, bulkheads, queues | Is the primary dependency failing or is the fallback system overloading? |
| Core action completion rate | Are users still able to browse, order, and pay properly? |
| Relevant business metrics | Does hiding suggestions hurt search, conversion, or revenue? |

Logs and traces should attach request/correlation IDs, capability name, mode, and degradation reason. Avoid putting high-cardinality user IDs, product IDs, or transaction IDs into metric labels. Alert on both **primary-path health** and **fallback invocation rate**; SLO policies can distinguish core experience from full experience.

When a dependency recovers, let the circuit breaker probe with light traffic, ramp access gradually, expire caches per policy, and watch latency. Avoid opening full traffic simultaneously and triggering a repeat incident.

## 10. Testing Fallback Paths

Error paths are rarely exercised during normal operation, so they must be tested intentionally. Typical cases:

1. Recommendation Service exceeds its latency budget: page still returns product data, mode switches to `CACHED` or `HIDDEN`, and total latency fits within the deadline.
2. Dependency returns 503 or circuit breaker is open: fallback triggers fast without generating excessive retries.
3. Valid cache, cache miss, expired cache, and wrong permission scope: only eligible entries are served.
4. Mandatory Catalog Service fails: does not return a fabricated product as 200.
5. User fails authorization or sends invalid input: does not fall back to public data to "bypass" the error.
6. Payment times out after submission: does not issue a new charge lacking an idempotency key; status is reconciled.
7. Traffic spikes while a dependency is degraded: bulkheads, caches, and fallbacks do not create new bottlenecks.
8. Dependency recovers: primary path restores smoothly and degradation metrics return to baseline.

Use fault injection, staging environments, or load tests to measure behavior; verify both **result correctness** and **latency/resource usage** along the fallback path.

## 11. Common Design Mistakes

**"Catch everything and return success."** Hides programming, data corruption, and permission bugs while making healthy and degraded states indistinguishable.

**"The fallback calls the same failing dependency."** If a cache miss calls the primary service unboundedly, it can create loops or amplify load.

**"Serve whatever is in the cache."** Ignoring TTL, tenant, permissions, or data sensitivity produces wrong decisions and leaks data.

**"Use default price/stock at checkout."** These outcomes affect money and fulfillment promises; verify with an authoritative source or fail safely.

**"All optional features can run in parallel unboundedly."** One slow secondary service can consume all connections/threads needed by core flows. Enforce clear timeouts and bulkheads.

**"Tell nobody that degradation is active."** Users silently see stale data; monitoring stays green if it only counts 200s. Require explicit API contracts, UX cues, and telemetry.

**"No strategy to return to the primary path."** A forgotten feature toggle can leave the system permanently stuck in degraded mode.

## 12. Applying This to a Microservice

For each endpoint or use case, proceed in order:

1. **Map the dependency chain and identify core outcomes.** State clearly which results must never be fabricated.
2. **Classify data and errors.** Account for timeouts, 5xx, load limits, bad inputs, business 4xx, and unknown outcomes.
3. **Set time and resource budgets.** Establish overall deadlines, per-call timeouts, retry caps, and concurrency limits.
4. **Select per-capability fallbacks.** Valid cache, `BASIC`, `HIDDEN`, verified failover, `PENDING`, or `UNAVAILABLE`.
5. **Define the client contract.** HTTP status codes, degradation/mode fields, data freshness, messaging, and next actions.
6. **Instrument observability and recovery criteria.** Track fallback frequency, reasons, user impact, and alert thresholds.
7. **Test real failure scenarios.** Include cache misses, slow dependencies, overload, permission bounds, and recovery.

### Thought Exercise

A ticketing system has services for: trip search, similar-trip suggestions, seat hold, final pricing, and payment. Recommendation Service goes down for 10 minutes; Seat Reservation Service occasionally times out; Payment Service times out after receiving a payment command.

Determine:

- Which feature can become **`HIDDEN`/`CACHED`** while still letting users proceed?
- Which features must **verify status** before reporting "booking confirmed"?
- When a payment outcome is unknown, what should the API and UI say so the user does not pay twice?
- Which metrics expose the incident even if search pages keep returning 200?

**Solution hint:** Suggestions can be hidden or replaced with valid cached data; seat holds and payments must never be treated as successful without authoritative confirmation. Unknown transactions need a tracking ID, pending-reconciliation status, and idempotency; monitor hidden-suggestion rates, seat-hold timeouts, pending transactions, and booking completion rates separately.

---

**Core message:** Good fallbacks let **non-essential parts fail while essential parts stay correct**. When correctness cannot be guaranteed, the system must degrade transparently or fail safely instead of masking incidents behind fake successes.
