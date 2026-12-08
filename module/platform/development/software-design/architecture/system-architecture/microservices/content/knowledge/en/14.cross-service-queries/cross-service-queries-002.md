# API Composition and Request-Time Result Aggregation

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Cross-Service Queries  
> **Focus:** Designing an API that returns aggregated data from multiple services at request time while preserving data ownership, managing latency, partial failures, and consistency semantics.

## 1. Learning Objectives

After this lesson, learners can:

- Explain **API Composition** as a fan-out/fan-in cross-service query pattern: receiving one request, fetching data from multiple services with separate ownership, and combining it into a consumer-facing response.
- Distinguish request-time composition from shared-database queries, **CQRS/materialized read models**, Backend for Frontend (BFF), GraphQL federation, and business command orchestration workflows.
- Identify which data belongs to which domain; prevent the aggregation layer from becoming a service that arbitrarily writes to or directly reads other services' databases.
- Design parallel or sequential call chains based on **data dependencies**, **latency budgets**, **fan-out**, **timeouts**, concurrency limits, and resources.
- Define when one service's failure fails the entire request, and when partial responses, caches, or stale data can be used without violating business correctness.
- Handle differences among **state snapshots from multiple services at different timestamps**, data versions, currencies, identities, tenants, and missing-result cases.
- Implement a Java/Spring Boot example using WebClient without blocking the event loop, with per-dependency timeouts, semantic fallbacks, and data protection.
- Plan contract tests, fault injection, performance tests, authorization checks, and observability to choose between API Composition and asynchronously updated read models.

## 2. Opening Scenario: Product Detail Screen

An e-commerce application renders a product detail screen. The client needs several pieces of information:

- Name, description, images: owned by **Catalog Service**.
- Applicable price by customer, region, and campaign: owned by **Pricing Service**.
- Whether it is sellable/shippable immediately: owned by **Inventory Service**.
- Rating score and review count: owned by **Review Service**.
- Customer-eligible offers: owned by **Promotion/Eligibility Service**.

The first approach is for the client to call five APIs:

~~~text
Mobile / Browser
     |---- GET /catalog/products/p-101 ----> Catalog
     |---- GET /prices?sku=p-101 ----------> Pricing
     |---- GET /inventory?sku=p-101 -------> Inventory
     |---- GET /reviews/summary?p=p-101 ---> Review
     +---- GET /promotions/eligible --------> Promotion
~~~

Drawbacks: the client must understand logical topology, coordinate multiple contracts, manage five timeouts, handle diverse error states, and potentially perform too many round-trips over mobile networks.

Another approach is to have the client call **one API composition endpoint**:

~~~text
Client
  |
  | GET /v1/product-details/p-101
  v
+-------------------------------+
| Product Detail Composer/BFF   |
| - authenticate/context        |
| - fan out                     |
| - normalize representations   |
| - build response              |
| - handle partial failures     |
+-----+-------+------+----------+
      |       |      |
      v       v      v
   Catalog  Pricing Inventory -----+
      |       |      |             |
      +-------+------+---- Review -+
                  |
                  v
         ProductDetailView
                  |
                  v
                Client
~~~

The Composer calls APIs **published** by other services rather than running JOINs directly across their databases. It creates a UI-oriented representation and does not become the source of truth for pricing, inventory, or reviews.

Example response:

~~~json
{
  "productId": "p-101",
  "name": "Mechanical Keyboard",
  "price": {
    "amountMinorUnits": "1290000",
    "currency": "VND"
  },
  "availability": {
    "state": "IN_STOCK",
    "observedAt": "2026-11-11T09:00:03Z"
  },
  "rating": {
    "average": 4.6,
    "count": 218
  },
  "sections": {
    "catalog": "AVAILABLE",
    "pricing": "AVAILABLE",
    "inventory": "AVAILABLE",
    "reviews": "AVAILABLE"
  }
}
~~~

This is an illustrative contract example. Prices may depend on identity, tenant, and timestamp; inventory "in stock" is only a snapshot and **does not automatically guarantee stock reservation at checkout**.

## 3. Definition and Scope of API Composition

**API Composition** is a query implementation pattern in which a front-facing component calls one or more data-owning services, combines their responses, and returns a caller-appropriate view **while the request is being processed**.

Logical steps:

1. Receive the request and identify caller, tenant, permissions, and parameters.
2. Determine required data and decompose it into upstream calls.
3. Call dependent services—in parallel when independent, sequentially when one output feeds another input.
4. Interpret results per contract and enforce permissions and constraints.
5. Combine/transform data for the **read view**, including metadata where needed.
6. Return the response within the time budget; handle timeouts, missing data, and dependency errors according to policy.

### 3.1. Not a Distributed SQL JOIN

A direct cross-service JOIN usually exposes internal tables of multiple services to the Composer, weakening database ownership and allowing a schema migration to break external APIs.

~~~text
Avoid:
Composer -> Catalog DB
         -> Pricing DB
         -> Inventory DB
         -> Review DB

Prefer:
Composer -> Catalog API
         -> Pricing API
         -> Inventory API
         -> Review API
~~~

Exceptions exist, such as analytics data or an intentionally governed shared database, but that is **no longer a basic example of API Composition across service boundaries**. To use a shared read model, define clear ownership and update contracts instead of letting services arbitrarily access each other's tables.

### 3.2. Composition Is Querying, Not Transaction Orchestration

A **GET /product-details** request can read Catalog/Pricing/Inventory. By contrast, a **POST /checkout** request must reserve inventory, process payment, create an order, and handle rollbacks/compensation; it is a business workflow with invariants and side effects.

Do not turn a UI-serving Composer into the coordinator for the entire checkout simply because it already knows how to call multiple services. Write operations require proper owners and transaction/saga models.

### 3.3. Not All Data Needs to Be Fetched Synchronously

Slow-changing data such as rating summaries or category metadata can come from a cache/read model. Personalized pricing may require the latest response from Pricing or a business-locked quote. Inventory must also distinguish display information from reservation commitments.

API Composition makes sense when **the value of on-demand data outweighs the cost of fan-out and runtime coupling**.

## 4. Comparison with Related Approaches

| Approach | Core Idea | Best Fit | Trade-offs |
| --- | --- | --- | --- |
| **Client-side composition** | Client calls multiple services and merges | UI needs flexibility, few calls, reliable network | Multiple round-trips; client manages timeouts/security |
| **Server-side API Composition** | A composer calls upstreams at request time | Screen needs data from a few boundaries with high freshness | Tail latency, fan-out, partial failures |
| **BFF** | API adapter tailored to web/mobile/partner, often with composition | Clear differences between client types | Additional runtime and contracts to operate |
| **GraphQL gateway/federation** | Client selects fields across resolvers/subgraphs | Many screens need flexible data shapes | N+1, query complexity, security, field ownership |
| **CQRS materialized read model** | Builds projections from events/changes ahead of queries | Complex/high-traffic queries, cross-domain sort/filter | Eventual consistency, data pipeline, backfill |
| **Pure API Gateway routing** | Forwards request to one upstream by route | Shared auth/traffic/routing | Does not aggregate multi-source data itself |
| **Business orchestrator/saga** | Coordinates commands with side effects and state | Ordering/payment/long-running workflows | Recovery, idempotency, compensation |

A Composer can live inside a BFF; a shared gateway can route to the BFF. **You do not have to cram composition into the API Gateway** if doing so creates hard-to-manage business or deployment dependencies.

### 4.1. Deployment Placement

A common architecture:

~~~text
Web / Mobile
     |
     v
  API Gateway
     |
     v
Product Detail BFF / Composer
     |        |        |
     v        v        v
  Catalog   Pricing  Inventory
     |
     +--------> Review (optional)
~~~

The Gateway manages edge policies (routing, coarse authentication, rate limiting); the BFF/Composer handles view mapping; domain services own data and fine-grained access control.

A small system can combine the BFF and gateway if responsibilities are kept disciplined. As composite endpoints grow and participating domains evolve independently, separating runtimes or modules helps preserve clear ownership.

## 5. Start from the Composite Response Contract

Before writing downstream calls, define **what the response actually promises**.

Example proposed contract:

~~~http
GET /v1/product-details/p-101?include=reviews,availability
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~json
{
  "product": {
    "id": "p-101",
    "name": "Mechanical Keyboard",
    "brand": "Example"
  },
  "price": {
    "amountMinorUnits": "1290000",
    "currency": "VND",
    "priceListVersion": "PL-42"
  },
  "availability": {
    "state": "UNKNOWN",
    "observedAt": null
  },
  "reviews": {
    "average": 4.6,
    "count": 218
  },
  "completeness": {
    "product": "COMPLETE",
    "price": "COMPLETE",
    "availability": "UNAVAILABLE",
    "reviews": "COMPLETE"
  },
  "generatedAt": "2026-11-11T09:00:04Z"
}
~~~

Points to specify:

- Which fields are **mandatory** for the response to remain meaningful?
- When a section cannot be fetched, return **null**, omit the section, or include a status?
- **UNKNOWN** means unknown, not out of stock.
- Which price applies: list price, personalized price, or locked quote?
- Each service's `observedAt` indicates when the data was measured, not a global transaction timestamp.
- Is stale data permitted? If so, for how long and how is it displayed?
- Can the response be cached, and keyed by which user/tenant/locale/currency?
- When the client proceeds to payment, which API has authority to confirm price/stock at commit time?

The composition layer should have **an independent, explicitly published API contract**, rather than stitching raw downstream JSON fragments together and expecting clients to cope.

### 5.1. A View Should Not Leak Internal Schemas

If Catalog renames `title` to `displayName`, the Composer can preserve the public contract name during migration. However, the mapper must have an owner and tests—never silently alter semantics.

Avoid returning an object bloated with internal fields such as `vendorId`, `internalCost`, or `secretFlag` merely because an upstream DTO contains them. Use dedicated DTOs/mappers and apply **data minimization**.

## 6. Defining Data Ownership and JOIN Keys

An input table should be established:

| Data | Source of Truth | Query / Join Key | Business Authority |
| --- | --- | --- | --- |
| Product metadata | Catalog | productId/SKU | Catalog |
| Market/customer price | Pricing | productId + currency + customer context | Pricing |
| Sellable inventory | Inventory | SKU + fulfillment location | Inventory |
| Review summary | Review | productId | Review |
| Personal offers | Promotion/Eligibility | principal + cart/product context | Promotion |
| Placed orders | Order | orderId/customerId | Order |
| Data visibility rights | Owning service, by identity context | tenantId + resourceId | Domain owner |

### 6.1. Join Keys Require Contracts

Catalog's `productId` is not necessarily identical to Inventory's `SKU`. If they are distinct IDs, an officially owned mapping is required:

~~~text
Catalog product p-101
   |-- variant v-11 → inventory sku-87
   +-- variant v-12 → inventory sku-88
~~~

If the Composer assumes `p-101 = sku-101`, wrong results may occur without raising an HTTP error. Use a Catalog-owned mapping API or a pre-supplied view containing variant/SKU rather than guessing from ID strings.

### 6.2. Prices and Currencies Cannot Be Combined Arbitrarily

A Catalog response in VND, Pricing in USD, and Promotion discount in VND cannot simply have raw numbers added or subtracted. Rules for currency, minor units, rounding, and pricing effective time published by Pricing/Order are required.

The Composer should only map **prices validly calculated by domain services**, not reimplement all tax/discount rules itself.

### 6.3. Authorization Is a Precondition of the JOIN

If an Order belongs to tenant A, the Composer must not fetch a Customer Profile from tenant B and join them into the same response. Request inputs (`orderId`, `customerId`) are **not proof of access rights**. Each service must verify principal/tenant/resource ownership appropriately; the Composer must not become a bypass path.

## 7. Fan-Out/Fan-In: Parallel or Sequential?

### 7.1. Independent Calls Should Consider Parallel Execution

For Product Detail, Catalog, Pricing, and Review may be independent if the caller already has a valid `productId` and every service understands the same identifier.

~~~text
t=0ms  Composer receives request
       |--- Catalog (120ms) ----|
       |--- Pricing (180ms) ----------|
       |--- Review (90ms) ---|
       |--- Inventory (140ms) ------|
                                  |
                             Compose + respond
~~~

Called **sequentially**, upstream time alone is `120 + 180 + 90 + 140 = 530 ms`. Called in parallel with no dependencies, the ideal upstream wait approaches **`max(120, 180, 90, 140) = 180 ms`** plus overhead, queuing, network, and mapping. These are illustrative numbers, not real-world metrics.

However, calling many dependencies in parallel creates **higher concurrent downstream load** and increases the probability that at least one component is slow.

### 7.2. Data Dependencies Force Partial Sequentiality

For example, Inventory needs `variantSku` retrieved from Catalog:

~~~text
Request
  |
  v
Catalog.lookupProduct(productId)
  |
  +----> inventory.getAvailability(variantSku)
  +----> pricing.getPrice(variantSku, principal)
          |
          +---- parallel after catalog -------------------+
                                                           |
                                                    Compose response
~~~

Inventory cannot be called accurately before knowing `variantSku`, unless a contract-guaranteed key comes from the client or a shared lookup. Attempting parallel calls with guessed IDs is a business mapping bug.

### 7.3. Critical Path

Given dependencies:

- Catalog takes 100 ms.
- After Catalog, Pricing takes 150 ms and Inventory takes 220 ms.
- Review runs in parallel from the start and takes 180 ms.

The assumed structural critical path is roughly **`100 + max(150, 220) = 320 ms`**, excluding overhead. Latency is neither simply the sum of all calls nor simply the max when sequential branches exist.

**Good design:** draw the request's dependency DAG, mark required calls, costs, timeouts, and candidates to offload to caches/read models.

## 8. Tail Latency and Failure Probability of Fan-Out

Suppose each individual upstream has 99.9% reliability over a measurement window, assuming **independence** strictly for illustration. If the composer needs all 5 upstreams to succeed, the ideal simultaneous success probability is:

~~~text
0.999 ^ 5 ≈ 0.9950 = 99.50%
~~~

This is lower than any single upstream's 99.9%. In practice, failures are often **correlated** (shared DB, network, identity provider, overload), so production SLOs must never be derived via simple multiplication.

### 8.1. One Slow Call Can Stall the Whole Response

With mandatory fan-out, response time usually depends on the **slowest branch** on the critical path. Even if each service's median is good, the composite request's P99 can be much worse.

Factors creating tail latency:

- Queuing in HTTP connection pools.
- Blocked thread pools/event loops.
- Database locks or expensive queries.
- Garbage collection and CPU saturation.
- Retries adding extra attempts.
- Dependencies with no timeout or overly large timeouts.
- N+1 queries from calling per item individually.
- Shared resource contention when many composite requests run concurrently.

### 8.2. Fan-Out Amplification

One client request can generate 5 calls. At 1,000 requests/second, the composition service generates roughly 5,000 backend calls/second in a simple model, before accounting for retries and caching.

If each dependency is called per item in a list, load escalates much faster. For example, returning 20 products where each product triggers separate Price and Inventory calls produces roughly **40 upstream calls** plus the catalog call. When clients send concurrent requests, saturation hits quickly.

Design batching, aggregation endpoints, `pageSize`/fan-out limits, concurrency budgets, and appropriate caching.

## 9. End-to-End Time Budgets

Never configure every downstream timeout to 5 seconds while the client deadline is 2 seconds. Calls still waiting after the client has given up merely waste resources.

An illustrative budget:

~~~text
Client deadline: 800ms
  |
  | Gateway auth/routing: ~40ms budget
  |
  | Composer decode/serialize: ~40ms
  |
  | Upstream critical-path budget: ~600ms
  |
  | Safety margin, network, queueing: remainder
~~~

Values are illustrative; actual deadlines must rely on SLOs and measurements. Distinguish **connect timeout**, **response/read timeout**, **overall request timeout**, and **idle timeout** for streams.

### 9.1. Remaining Budget Must Be Propagated or Computed

If a request reaches the Composer with only 250 ms left on the client deadline, do not call Pricing with a fresh 2-second timeout. Propagate a compatible deadline context across hops or compute remaining time per policy.

Maintaining a shared budget prevents orphan requests after the caller has timed out, especially when another service calls further downstream dependencies.

### 9.2. A Timeout Does Not Mean the Data Does Not Exist

If Inventory times out, the accurate state may be `UNKNOWN` or `TEMPORARILY_UNAVAILABLE`. Do not turn it into `OUT_OF_STOCK`; doing so can cost sales and corrupt reports.

If Pricing times out, do not return a price of 0 or an unapproved stale price just to preserve HTTP 200. Every data type must have a fallback approved by its **business owner**.

## 10. Required and Optional Dependencies: Defining Partial Failure Policies

A composer must distinguish:

- **Required:** without this data, the response is unsafe or meaningless per contract.
- **Optional:** if missing, a valid view can still be returned with explicit missing indicators.
- **Conditional:** mandatory in one context but optional in another, e.g., shipping address when the client is only browsing products.

Product Detail example:

| Dependency | Illustrative Policy | On Failure | Why |
| --- | --- | --- | --- |
| Catalog | Required | Return upstream error or not found per cause | No product identity to present |
| Pricing | Required if showing a buy button with price | Do not return unverified price; e.g., return 503 | Must not display/lock wrong prices |
| Inventory | Optional for viewing, required to commit purchase if policy dictates | UNKNOWN/disable buy or error at checkout | Inventory snapshot is not a reservation |
| Review | Optional | Hide rating or mark unavailable | Does not alter transaction invariants |
| Recommendation | Optional | Omit recommendations | Degraded UX but core remains meaningful |

This policy is **an example for reasoning**, not a rule for every business. Some products allow backordering out-of-stock items; others require stock checks before showing prices. Choose required/optional based on consumer contracts and invariants.

### 10.1. Partial Responses Must Be Explicit

An HTTP 200 response can contain unavailable sections if the contract defines missing data as a valid outcome:

~~~json
{
  "product": {
    "id": "p-101",
    "name": "Mechanical Keyboard"
  },
  "price": {
    "amountMinorUnits": "1290000",
    "currency": "VND"
  },
  "availability": {
    "state": "UNKNOWN"
  },
  "reviews": null,
  "completeness": {
    "product": "COMPLETE",
    "price": "COMPLETE",
    "availability": "TIMED_OUT",
    "reviews": "UNAVAILABLE"
  }
}
~~~

Do not use 206 Partial Content as a default code for every partial business response: in HTTP, 206 is tied to range request semantics. Some applications consider 207 Multi-Status in specific contexts, but it is not a standard replacement for normal composite contracts. **What matters is a clearly defined public API body and status.**

### 10.2. Do Not Turn Authorization Errors into "Missing Optional Data"

If Review returns 403 because the caller lacks permission to view a type of data, the Composer must not re-fetch it using broad service credentials and merge it into the response. If a service returns 401/403, distinguish credential propagation/configuration failure from denied permissions. Never swallow security errors as ordinary timeouts.

### 10.3. Fallbacks and Stale Data Must Include Provenance

When using a cache:

~~~json
{
  "rating": {
    "average": 4.6,
    "count": 218
  },
  "freshness": {
    "rating": {
      "source": "CACHE",
      "asOf": "2026-11-11T08:58:00Z",
      "stale": true
    }
  }
}
~~~

Not every API needs to expose freshness details to clients, but the system must have policies/telemetry tracking which data is stale. For money and authorization data, stale fallbacks must be restricted or prohibited per invariants.

## 11. Data Consistency: No Automatic "Shared Snapshot"

The Composer calls multiple services at different instants:

~~~text
09:00:00.100 Catalog returns product ACTIVE
09:00:00.130 Pricing returns price 1,290,000 VND
09:00:00.210 Inventory returns available=true
09:00:00.240 Catalog changes state to DISCONTINUED
09:00:00.260 Composer returns response
~~~

The response may combine values **each valid at the moment it was read**, yet never simultaneously existing as a global snapshot. That is a natural limit of query-time composition when services have independent transactions.

### 11.1. Consistency Levels to Distinguish

- **Best-effort current view:** data near request time, tolerating slight skew.
- **Bounded staleness:** data no older than a published threshold.
- **Read-your-writes:** after a client modifies a resource, subsequent reads must see the change within contract scope.
- **Monotonic reads:** the caller does not observe data "moving backward" in a prohibited manner.
- **Snapshot consistency:** all data corresponds to the same logical version/time via a coordination mechanism.
- **Transactional correctness:** at business command commit time, invariants are protected by the service owner.

Do not label a composite response "strongly consistent" just because the HTTP calls ran in parallel.

### 11.2. Data Versions and Correlation

When correlation is needed, services can return metadata such as `productVersion`, `priceListVersion`, `inventorySnapshotTime`, or event sequence. The Composer uses them to detect certain incompatible value pairs or indicate freshness.

However, `observedAt` timestamps from unsynchronized clocks do not create a transactional snapshot. True snapshots require specialized mechanisms such as version barriers, shared logical timestamps, coordinator support, or suitable read models—often at higher cost.

### 11.3. Checkout Must Re-Verify Invariants

Product Detail may show "in stock" at 09:00. The user clicks buy at 09:02. Inventory may now be exhausted. **Order/Inventory must verify and reserve at the time the business operation requires**, rather than trusting an old composition result to commit.

Similarly, Pricing/Order must determine the final locked price per contract rather than trusting a price field echoed back by the client.

## 12. N+1 Calls and Batching

A listing page has 30 products. The naive approach:

~~~text
GET /catalog/products?pageSize=30
  |
  +-- for each product:
       GET /pricing/{id}
       GET /inventory/{id}
       GET /review/{id}
~~~

This totals **1 + 30 × 3 = 91 upstream requests** for a single page. Even in parallel, the system burns connections, CPU, headers, auth validation, and easily hits rate limits.

### 12.1. Batch Endpoints

A more suitable design:

~~~http
POST /internal/prices:batch
Content-Type: application/json

{
  "productIds": ["p-101", "p-102", "p-103"],
  "currency": "VND"
}
~~~

~~~json
{
  "items": [
    {
      "productId": "p-101",
      "amountMinorUnits": "1290000",
      "currency": "VND"
    },
    {
      "productId": "p-102",
      "amountMinorUnits": "990000",
      "currency": "VND"
    }
  ],
  "errors": [
    {
      "productId": "p-103",
      "code": "PRICE_UNAVAILABLE"
    }
  ]
}
~~~

POST syntax is used to pass a large key set while the contract remains query/read-only. Define batch size limits, response ordering, missing items, per-item errors, authorization, and caching.

### 12.2. Other Strategies

- Fetch only data actually needed on the current page.
- Provide summary-enriched search/list endpoints managed by the service owner.
- Use DataLoader/batching in GraphQL to avoid resolver N+1s.
- Cache slow-changing sections with proper keys and TTLs.
- Use materialized read models for screens with heavy fan-out, complex filters/sorts, or high traffic.
- Lazy-load sections when the user opens a tab instead of fetching everything upfront.
- Cap `productIds`/client `pageSize` and enforce fan-out amplification rules.

Never scale thread pools indefinitely to mask an inefficient query plan.

## 13. Bounding Upstream Calls and Resources

A query can expand per request:

~~~text
GET /v1/product-details?ids=1000-items
~~~

If the composer calls a service per item, one user request can open thousands of connections. Enforce input bounds:

- Max item count / page size.
- Max fan-out calls per request.
- Max nested depth or query cost in GraphQL.
- Concurrency limits per downstream.
- Queue length and connection pool wait time.
- Payload size and composite response body limits.
- Per-tenant/user quotas and abuse controls.
- Cancellation on client disconnect to avoid wasting resources.

### 13.1. Bulkhead

Bulkheads partition resources by dependency or route so slow Inventory calls do not starve all Catalog requests. Limit concurrent calls to Review separately using capped semaphores/connection pools and return fallbacks when saturated.

Limits set too low cause false errors; limits set too high overload downstreams. Choose thresholds based on capacity measurements, SLOs, and load testing.

### 13.2. Preventing Unbounded Queues

If every request piles into an unbounded queue, latency rises and requests expire before processing. Prefer admission control/load shedding and clear error responses when budgets are exceeded rather than accepting work that cannot finish.

## 14. Spring Boot WebClient Example: Parallel Composition

This example assumes Spring Boot WebFlux or Reactor, with service clients returning `Mono` and DTOs having clear contracts.

### 14.1. DTOs and Composite State

~~~java
public record ProductDto(
    String id,
    String name,
    String defaultSku
) {}

public record PriceDto(
    String amountMinorUnits,
    String currency
) {}

public record AvailabilityDto(
    String state,
    Instant observedAt
) {}

public record ReviewSummaryDto(
    Double average,
    Integer count
) {}

public record ProductDetailView(
    ProductDto product,
    PriceDto price,
    AvailabilityDto availability,
    ReviewSummaryDto reviews,
    Map<String, String> completeness
) {}
~~~

These are illustrative representations; production code also requires validation, domain mapping, null handling, an error model, and authorization.

### 14.2. Dedicated Clients

~~~java
public interface CatalogClient {
    Mono<ProductDto> getProduct(String productId);
}

public interface PricingClient {
    Mono<PriceDto> getPrice(String sku, String customerId);
}

public interface InventoryClient {
    Mono<AvailabilityDto> getAvailability(String sku);
}

public interface ReviewClient {
    Mono<ReviewSummaryDto> getSummary(String productId);
}
~~~

Each client should own the URI, auth context, mapping, error classification, connection pool, and telemetry for its downstream. The Composer should not scatter URL strings across business logic.

### 14.3. Required and Optional Parts

An example:

~~~java
@Service
public class ProductDetailComposer {

    private final CatalogClient catalog;
    private final PricingClient pricing;
    private final InventoryClient inventory;
    private final ReviewClient reviews;

    public ProductDetailComposer(
            CatalogClient catalog,
            PricingClient pricing,
            InventoryClient inventory,
            ReviewClient reviews) {
        this.catalog = catalog;
        this.pricing = pricing;
        this.inventory = inventory;
        this.reviews = reviews;
    }

    public Mono<ProductDetailView> getDetail(
            String productId, String customerId) {

        // Catalog is required and supplies the SKU for downstream calls.
        return catalog.getProduct(productId)
            .flatMap(product -> {

                Mono<PriceDto> price = pricing
                    .getPrice(product.defaultSku())
                    .timeout(Duration.ofMillis(250));

                Mono<AvailabilityDto> availability = inventory
                    .getAvailability(product.defaultSku())
                    .timeout(Duration.ofMillis(160))
                    .onErrorResume(ex ->
                        Mono.just(new AvailabilityDto("UNKNOWN", null)));

                Mono<ReviewSummaryDto> reviewSummary = reviews
                    .getSummary(product.id())
                    .timeout(Duration.ofMillis(120))
                    .onErrorResume(ex ->
                        Mono.just(new ReviewSummaryDto(null, null)));

                return Mono.zip(price, availability, reviewSummary)
                    .map(tuple -> {
                        Map<String, String> status = new LinkedHashMap<>();
                        status.put("catalog", "COMPLETE");
                        status.put("price", "COMPLETE");
                        status.put("availability",
                            "UNKNOWN".equals(tuple.getT2().state())
                                ? "UNAVAILABLE" : "COMPLETE");
                        status.put("reviews",
                            tuple.getT3().average() == null
                                ? "UNAVAILABLE" : "COMPLETE");

                        return new ProductDetailView(
                            product,
                            tuple.getT1(),
                            tuple.getT2(),
                            tuple.getT3(),
                            status);
                    });
            });
    }
}
~~~

**Technical note:** `PricingClient` in the interface has two parameters in the example; in real implementation, pass `customerId` as well to obtain customer-specific pricing. The code snippet above must match the defined method signature; a consistent version is:

~~~java
Mono<PriceDto> price = pricing
    .getPrice(product.defaultSku(), customerId)
    .timeout(Duration.ofMillis(250));
~~~

The pattern here focuses on clarifying data flow. Do not copy snippets without aligning DTO/call signatures and security context. In particular, using `onErrorResume` on all errors is overly broad if it catches 401/403, parsing, or configuration errors; the next section shows a stricter policy.

### 14.4. Classify Errors Before Falling Back

Instead of swallowing all exceptions, design a classifier:

~~~java
private Mono<AvailabilityDto> safeAvailability(String sku) {
    return inventory.getAvailability(sku)
        .timeout(Duration.ofMillis(160))
        .onErrorResume(TimeoutException.class,
            ex -> Mono.just(new AvailabilityDto("UNKNOWN", null)))
        .onErrorResume(InventoryTemporarilyUnavailable.class,
            ex -> Mono.just(new AvailabilityDto("UNKNOWN", null)));
}
~~~

Do not apply similar fallbacks to `ForbiddenException` or `UnauthenticatedException`. They must be surfaced as permission/credential errors per contract; otherwise, the system can silently mask a security misconfiguration as "inventory unavailable."

### 14.5. Mono.zip and Handling Empty Results

`Mono.zip` requires each source to emit an item. If a `Mono` completes empty, `zip` may emit no combined value. Distinguish **not found** from **empty success**, and decide:

- Catalog not found: return 404 if the resource does not exist and the caller is permitted to know.
- Pricing not found: do not default price to 0; return an appropriate domain error.
- Review has no ratings: return `count=0` per contract.
- Review service error: return `UNAVAILABLE` status, distinct from "no reviews yet."

Handling placeholders/null/Optional must align with DTOs and serializers. "Does not exist" and "temporarily unreachable" must never be conflated.

### 14.6. Do Not Call block() in a Reactive Request Pipeline

In Spring WebFlux, calling `block()` inside an event-loop request handler can cause stalls, reduce throughput, and inflate tail latency. `Mono`/`Flux` let you compose and handle async signals reactively.

That does not mean WebFlux is always superior to Spring MVC. An MVC application using HTTP clients with proper timeouts and concurrency controls can also implement composition effectively. What matters is **not exhausting resources** and **bounding maximum concurrent calls** for the chosen runtime.

### 14.7. Simple Controller

~~~java
@RestController
@RequestMapping("/v1/product-details")
public class ProductDetailController {

    private final ProductDetailComposer composer;

    public ProductDetailController(ProductDetailComposer composer) {
        this.composer = composer;
    }

    @GetMapping("/{id}")
    public Mono<ProductDetailView> get(
            @PathVariable String id,
            Authentication authentication) {
        String customerId = authentication.getName();
        return composer.getDetail(id, customerId);
    }
}
~~~

This is an illustrative sketch. Production systems must check for null `Authentication` on public endpoints, map identity to `customerId` via the identity provider, enforce tenant and principal rights, and return only data the caller is authorized to view.

## 15. Implementing with WebClient and Deadlines

An illustrative downstream client:

~~~java
@Component
public class InventoryWebClient {

    private final WebClient webClient;

    public InventoryWebClient(WebClient.Builder builder) {
        this.webClient = builder
            .baseUrl("http://inventory-service")
            .build();
    }

    public Mono<AvailabilityDto> getAvailability(String sku) {
        return webClient.get()
            .uri(uri -> uri.path("/internal/availability/{sku}")
                .build(sku))
            .retrieve()
            .bodyToMono(AvailabilityDto.class);
    }
}
~~~

Production elements not shown in this snippet:

- Service-to-service call authentication.
- Connect/response timeouts and HTTP client connection pool tuning.
- Error mapping by HTTP status and domain error code.
- Propagating `traceparent`/request IDs and relevant context metadata.
- Conditional, bounded retries.
- Micrometer/OpenTelemetry metrics and traces.
- Real-environment DNS/service discovery and readiness checks.
- Header sanitization and avoiding forwarding raw user tokens across untrusted hops.

### 15.1. Remaining Overall Deadline

One organization is a `CompositionContext` carrying an overall deadline established at request entry, with each client calculating `remainingTime`. Pseudocode:

~~~text
remaining = requestDeadline - now

if remaining <= 0:
    stop and return timeout

subcallTimeout = min(configuredDependencyBudget, remaining)
call dependency with subcallTimeout
~~~

No upstream call should use a timeout longer than the caller is still willing to wait. Cancellation should propagate to free connections and resources once downstream requests lose value.

### 15.2. Do Not Retry Mutations Through a Composer

Query-time composition generally executes read-only operations. Never accidentally attach side effects such as "record coupon usage," "reserve inventory," or "create payment" to `GET /product-details`. A GET can be cached, prefetched, retried, or hit by crawlers, triggering unintended side effects.

For safe GETs and idempotent clients, retrying transient network errors can make sense; however, avoid retry storms and always honor deadlines and concurrency budgets.

## 16. Security: Identity Propagation and Trust Boundaries

The Composer is an intermediary service, yet it should not hold default permissions to read every tenant.

~~~text
User U
  |
  | Bearer token (scope, tenant)
  v
Gateway
  |
  v
Composer
  |
  +--> Catalog API (resource policy)
  +--> Pricing API (price visibility/tenant policy)
  +--> Order API (object ownership)
~~~

Questions to answer:

1. How does the Composer authenticate the caller?
2. Does it propagate identity upstream via token relay, token exchange, or workload identity?
3. How do upstreams distinguish **end users** from **service callers**?
4. Are permissions to view prices/coupons/orders enforced at the owning service?
5. If data is missing due to 403, should the section return `UNAVAILABLE` or a permission error?
6. Are clients prevented from forging `X-User-Id`/`X-Tenant-Id` headers?
7. Do cache keys properly isolate tenant/user/scope/currency?
8. Do logs/traces avoid leaking tokens and PII?

### 16.1. Forged Identity Headers

If the Composer trusts a header like `X-Customer-Id` supplied by the client, callers can splice another customer's data. Never treat an arbitrary header as identity proof. The Gateway can strip and replace it with signed/verified context over a trusted link, or upstreams can verify tokens per trust policy.

### 16.2. Over-Privileged Service Credentials

A Composer using client credentials with "read all orders" authority creates a data-leak bypass if any client can request arbitrary `orderId`s. Either propagate user permissions, have the domain service verify ownership against a proven user/tenant, or expose sufficiently narrow dedicated endpoints.

### 16.3. Inference Attacks via Partial Errors

An endpoint can leak resource existence if it responds differently across 403, 404, and missing sections. Information-hiding policies are also part of the public contract. Do not let clients probe other users' orders through a composite endpoint.

## 17. Caching and Stale Data

API Composition can generate heavy load. Caching helps, provided data is classified carefully.

| Data Type | Cacheability | Notes |
| --- | --- | --- |
| Public catalog | Usually TTL/ETag cacheable | Name/image updates need invalidation |
| Rating summary | Can tolerate minutes of lag if product permits | Must understand asOf/stale semantics |
| List price | Depends on version/price list | Do not mix currencies/regions |
| Personalized price | Very cautious | Cache key must include principal/tenant/campaign |
| Inventory availability | Very short TTL at most if display-only | Never use snapshot to guarantee reservation |
| Personal profile/orders | Usually avoid shared cache without security keys | Privacy, compliance, access control |
| Access decisions | Cache only under strict policy | Revocations and permission changes |

### 17.1. Where to Cache?

- **Upstream service cache:** keeps ownership close to the data source.
- **Per-section Composer cache:** reuses slow-changing data across requests.
- **Whole-response cache:** safe only when keys cover every differentiating, consistency, and authorization dimension.
- **CDN/browser cache:** suitable for public content; personal data requires strict policy checks.

### 17.2. What Belongs in the Cache Key?

A product detail view can depend on:

~~~text
productId
+ tenantId
+ customer segment / principal
+ locale
+ currency
+ sales channel
+ region
+ promotion context
+ contract version
~~~

Not every dimension applies to every endpoint, but omitting a dimension that affects price or access is a critical bug. If a safe whole-response key cannot be defined, **do not cache the whole response**—cache only public sections.

### 17.3. Negative Caching

If Catalog returns 404, caching "not found" can reduce load. However, if a resource was just created, an overly long 404 cache hides new products from clients. Crucially, never cache a permission-denied 403 as a global 404 across all users.

### 17.4. Cache Stampede

Concurrent expirations of a hot key cause the Composer to flood downstreams simultaneously. Use single-flight coalescing, jittered TTLs, data-appropriate stale-while-revalidate, prewarming, or rate limiting. Ensure stale fallbacks do not break business invariants.

## 18. GraphQL Aggregation: When to Consider It?

GraphQL lets clients fetch the exact fields they need:

~~~graphql
query ProductScreen($id: ID!) {
  product(id: $id) {
    id
    name
    price {
      amountMinorUnits
      currency
    }
    availability {
      state
    }
    reviewSummary {
      average
      count
    }
  }
}
~~~

Fields can be served by different subgraphs/services depending on federation/resolver design. The composition concept still exists, with fan-out sitting behind the query executor.

Benefits include client flexibility and avoiding bespoke endpoints. Trade-offs:

- Resolver N+1 on large lists.
- Query depth/complexity letting one request generate excessive load.
- Field/object-level authorization; risk of leaking sensitive data via resolvers.
- Complex partial-response and error-propagation behavior.
- Difficult caching for personalized data.
- Schema ownership and cross-domain field changes.
- Batching/loaders, concurrency, and timeouts require measurement.

GraphQL does not solve tail latency or consistency by itself. It is a **contract and query-composition implementation style**, not a substitute for resilience design.

## 19. Pagination and Sorting Across Multiple Services

Suppose a "My Orders" screen needs payment and shipping statuses. Fetching 20 Orders and batch-calling Payment/Fulfillment is a common composition pattern.

However, if you need to filter/sort by fields owned by multiple services, for example:

> Return the 20 most recent paid orders with delayed delivery, sorted by support priority.

Fetching the first 20 Orders, joining Payment/Fulfillment, and filtering afterward may **fail to return 20 globally valid results**. Orders beyond the first page might satisfy the cross-domain filter.

### 19.1. Options

1. **A query-owning service** maintaining a projection of the fields needed for filtering/sorting.
2. **Materialized read model/CQRS** updated from events for complex cross-domain queries.
3. **Pushdown-capable query federation** with clear contracts, if supported.
4. **Bounded over-fetch** for small cases, accepting approximate results per contract; do not use when exact pages are required.
5. **Split UX:** paginate by Order and display each order's status without claiming global cross-domain filtering.

### 19.2. Cursors and Snapshots

A cursor from Order is not automatically a valid cursor for Payment/Fulfillment. When aggregating continuously changing sources, design pagination semantics, duplicate/skip handling, and observation timestamps. Never claim results are complete if you only joined a subset.

## 20. When Is API Composition the Right Choice?

Favorable conditions:

- Small, manageable number of dependencies.
- Queries primarily join on clear keys (`productId`/`orderId`).
- Data needs to be relatively fresh and can tolerate lacking a global snapshot.
- Clients benefit from a tailored view with fewer round-trips.
- Upstreams offer suitable batch APIs and latency.
- Optional/required semantics and safe fallbacks can be defined.
- Traffic load and fan-out cost remain within budget.
- Each service preserves data ownership and authorization.
- Business correctness does not rely on the Composer executing side effects.

### 20.1. When to Move to a Read Model?

Signals:

- A single request routinely calls too many services or per-item endpoints.
- High traffic causes heavy backend request amplification.
- Queries require filtering, sorting, searching, or paginating on fields from multiple domains.
- Reporting requires complex queries and large aggregations.
- Target latency is tighter than the services' combined critical path.
- Compound partial failures degrade product SLAs.
- Data can tolerate eventual consistency with transparent `asOf`/lag indicators.

Read models carry costs too: event reliability, deduplication, ordering, backfills, replay, consistency lag, and ownership. Moving to CQRS does not give "free latency."

### 20.2. Hybrid

A design can combine both:

~~~text
Client
  |
  v
Composer/BFF
  |---- Catalog summary read model
  |---- Fresh Price API
  |---- Inventory availability API
  +---- Cached Review summary
~~~

The composition layer still exists, synchronously calling only dependencies requiring the freshest data while serving the rest from projections/caches per policy.

## 21. Observability, Measurement, and SLOs

Measure both the public API and every downstream call:

| Group | Essential Metrics | Purpose |
| --- | --- | --- |
| Public response | RPS, error rate, P50/P95/P99 | Reflect end-user experience |
| Dependency latency | P50/P95/P99 per service/route | Identify critical paths and tail latency |
| Fan-out | Calls per incoming request, max fan-out | Detect request amplification |
| Timeout | Timeout count per dependency | Identify mismatched budgets |
| Partial response | Missing-section rate, fallback usage | Distinguish HTTP 200 from incomplete data |
| Retry | Retry attempts, amplification, budget exhaustion | Detect retry storms |
| Capacity | In-flight requests, pool saturation, queue length | Prevent overload |
| Cache | Hit/miss/stale, TTL, key cardinality | Evaluate effectiveness and risk |
| Data freshness | As-of lag, version mismatch | Track data delay |
| Business correctness | Wrong prices, data leaks, invalid checkouts | Prevent fast-but-wrong APIs |
| Deploy | Version, canary, contract incompatibility | Correlate errors with rollouts |

### 21.1. Distributed Tracing

Each request produces a trace, for example:

~~~text
Trace: GET /product-details/p-101
  |
  +-- Span: authenticate/authorize
  +-- Span: Catalog.GET /products/p-101
  +-- Span: Pricing.GET /prices/p-101
  +-- Span: Inventory.GET /availability
  +-- Span: Review.GET /summary
  +-- Span: compose/serialize
~~~

Traces separate upstream wait, mapping, and queuing time. When spans run in parallel, do not sum all span durations to infer wall-clock latency.

### 21.2. Safe Logging

Logs can include `requestId`, `traceId`, route, dependency, outcome, budget, and `elapsedTime`. Never log raw `Authorization` headers, session cookies, delivery addresses, or sensitive payment info. Use encrypted/anonymized `operationId`s instead of PII where appropriate.

### 21.3. HTTP 200 Rate Is Not Enough

A Composer can return 200 even if Review is continuously unavailable. If dashboards only count 5xx responses, operators think the system is healthy while UX degrades. Track explicit metrics for **completeness**, partial rates, and business impact.

## 22. Testing API Composition

### 22.1. Contract Tests

- Catalog v1/v2 still returns required `productId`/`sku`.
- Pricing returns accurate amount units/currency even across field version changes.
- Inventory can return `UNKNOWN` and the Composer does not treat it as `IN_STOCK`.
- Review distinguishes zero ratings from service unavailable.
- Public API preserves promised shapes, nullable semantics, and error codes.
- Each service enforces appropriate permissions for caller/tenant.

### 22.2. Happy Path

~~~text
Given:
  Catalog, Pricing, Inventory, Review are all healthy.
  Product p-101 exists; caller is authorized to view.

When:
  GET /v1/product-details/p-101

Then:
  Public response contains product/price/availability/review per contract.
  No cross-service DB queries violate ownership.
  Trace shows fan-out and each upstream's result.
~~~

### 22.3. Optional Dependency Failure

~~~text
Given:
  Review Service times out.
  Catalog and Pricing are healthy.

When:
  Client calls Product Detail.

Then:
  If contract permits, response still succeeds.
  Rating is marked UNAVAILABLE, not assigned 0 stars.
  partial_result metric and timeout trace/span are recorded.
  Total response does not exceed committed deadline.
~~~

### 22.4. Required Dependency Failure

~~~text
Given:
  Pricing is unavailable.
  Business rules forbid showing unverified prices.

When:
  Client calls Product Detail.

Then:
  Composer returns an appropriate error (e.g., 503 per API contract).
  Does not use price 0 or unapproved stale price.
  Trace identifies Pricing as the failing dependency.
~~~

### 22.5. Security/Tenant Isolation

- Tenant A user requests tenant B's product/order.
- Client sends forged `X-User-Id`/`X-Tenant-Id`.
- Composer's service credential has broader rights than the end user.
- Cache warmed by user A, followed by user B requesting the same `productId`.
- Data scope changes while a composite request is in flight.

Expected: no data leakage; domain services enforce permissions; caches isolate tenant and permissions per contract.

### 22.6. Performance and Fault Injection

- 1, 10, 100, 1,000 concurrent client requests (scaled to actual capacity).
- One upstream's P99 latency spikes multiple times over.
- Review returns 429; Inventory returns 503; Pricing is slow.
- Connection pool saturation.
- Client cancels request while upstreams are still processing.
- An HTTP call hits DNS/connect timeout.
- A paginated endpoint requests an anomalous 1,000 items.
- Retry bursts from client SDKs and upstreams.

Verify **latency**, **downstream load**, **partial rates**, and **business correctness**, not just completed request counts.

### 22.7. Mixed-Version

A new Composer calls an old Catalog and new Pricing, or vice versa during a rolling deploy. Contracts must remain compatible across schemas, enums, currencies, optional fields, error codes, and identity propagation; otherwise canaries fail a subset of requests.

## 23. Common Anti-Patterns

**"Just fetch from all services and merge the JSON."**  
Wrong. You must define owners, join keys, permissions, data types, semantics, freshness, and required/optional policies.

**"Parallel calls always make the API faster."**  
Not always. Parallelism reduces wait time for a single request when calls are independent, but adds concurrent load and can worsen P99 when dependencies saturate.

**"If there are 10 services, 10 calls is normal."**  
May indicate excessive fan-out. Some UIs genuinely need rich data, yet batching, caching, aggregation owners, or read models should be analyzed.

**"Partial responses just need to return HTTP 200."**  
Insufficient. Consumers must know what is missing, whether it can drive business decisions, and where errors are observed.

**"Inventory timeout means out of stock."**  
Wrong. Being unable to retrieve stock differs from confirmed zero stock. `Unknown` must be preserved.

**"An old price is always better than no price."**  
Unsafe. Stale prices can violate pricing/consumer protection rules or cause erroneous transactions; fallbacks require owner approval.

**"The Composer can query all databases directly to cut latency."**  
Weakens autonomy and data ownership; internal DB schema changes will break the Composer. If a read model is needed, design and govern it as an explicit boundary.

**"GET is always consistent because it's read-only."**  
False. Reading across multiple services does not automatically yield a global snapshot.

**"A 404 from any upstream means the same thing."**  
False. Catalog lacking a product differs from Review having no ratings yet or Pricing lacking a price. Distinguish absence from error.

**"Per-client timeouts are enough."**  
Insufficient. End-to-end deadlines, work cancellation, and retry budgets are also required.

**"The BFF can trust any client ID passed in."**  
Wrong. Identity/tenancy must be verified and resource-level authorization enforced at the data owner.

**"GraphQL automatically solves N+1 and rate limiting."**  
No. Resolvers can generate massive fan-out; batching, query complexity, concurrency limits, and security remain essential.

**"A CQRS read model is always better than composition."**  
No. It adds event pipelines, lag, backfills, consistency trade-offs, and operational overhead. Choose based on query needs and SLOs.

## 24. Practical Exercises

### Exercise 1 — Designing the Product Detail Response

Given Catalog, Pricing, Inventory, and Review. Catalog and Pricing are required; Review is optional; Inventory must return `UNKNOWN` when unreachable.

**Task:** draw the call diagram, design JSON responses for complete data and for a Review timeout, and identify who has authority over final Order pricing.

**Hint:** Composer returns a view; Pricing/Order own locked price rules, Inventory owns reservations. Never substitute zero price or zero rating when a dependency is unavailable.

### Exercise 2 — Computing the Critical Path

Catalog takes 120 ms. Pricing and Inventory depend on Catalog and take 200 ms and 150 ms respectively. Independent Review takes 180 ms. Assume calls start immediately once inputs are ready with zero queuing/overhead.

**Task:** compare sequential duration with the parallel DAG. Distinguish wall-clock latency from total span duration.

**Hint:** sequential is the sum of all four durations; parallel has a critical path through Catalog + Pricing versus independent Review.

### Exercise 3 — N+1 in Product Listings

A result page returns 40 products. Afterward, the Composer calls Price and Inventory once per product.

**Task:** calculate upstream calls, design a batch API, page size limits, and per-item error handling.

**Hint:** 1 catalog call plus up to 80 item calls before retries; batching by key sets reduces round-trips.

### Exercise 4 — Defining Partial Failure

Suppose Pricing times out; Review returns 4.7 stars; Inventory returns in stock.

**Task:** may HTTP 200 be returned with a null price? Under what circumstances? Who decides? Which data must not be cached?

**Hint:** depends on the contract and UI use case. If the buy button requires a verified price, Pricing is required and the error must be surfaced instead of defaulting price to 0.

### Exercise 5 — Correctness of Cross-Service Filtering/Sorting

A screen wants the 20 newest paid orders with delayed delivery. The Composer fetches the 20 newest orders from Order, then filters via Payment and Fulfillment.

**Task:** prove this can miss valid records; propose a suitable read model or query owner.

### Exercise 6 — Security Review

The Composer reads `orderId` and `customerId` from the query string, calls Order with read-all service credentials, and caches the whole response keyed solely by `orderId`.

**Task:** list at least four risks, and propose identity propagation, ownership checks, and safe cache keys.

### Exercise 7 — Simulating Latency and Failures

Inventory Service P99 spikes from 100 ms to 2 seconds. Composer has a 500 ms deadline; 30% of requests miss Review and Inventory sections.

**Task:** determine optional/required status, per-service timeouts, bulkhead thresholds, response shape, and metrics to track.

**Hint:** do not measure only HTTP 5xx; measure partial/completeness ratios and business impact.

### Exercise 8 — Choosing Composition vs. Read Model

Three scenarios:

1. Product Detail fetching four sections by `productId`, 50 RPS.
2. Dashboard over millions of orders filtered/sorted by fields from four domains, 3,000 RPS.
3. Order tracking screen combining Order with Shipping Status, tolerating 30-second lag.

**Task:** pick composition, read model, or hybrid for each, stating freshness needs and operational costs.

### Exercise 9 — Writing Contract Tests

Write tests for Catalog 404, Pricing 401, Inventory `UNKNOWN`, Review with no ratings, Review timeout, and a cross-tenant client request.

**Hint:** distinguish each state and define the corresponding public status/error body.

## 25. Pre-Implementation Design Checklist

- [ ] Every field in the composite response has a clear owner and source API contract.
- [ ] No direct JOINs across other services' internal databases without explicit ownership design.
- [ ] Join keys/ID mappings are defined; never assume `productId = SKU`.
- [ ] Rules for currency, rounding, timezones, units, and nullable semantics are published.
- [ ] Required/optional/conditional dependencies are confirmed with the business.
- [ ] End-to-end deadlines and per-dependency timeouts are reasonably budgeted.
- [ ] Independent calls run in parallel where beneficial; dependent calls form a DAG.
- [ ] Fan-out, concurrency, page size, connection pools, and queues are bounded.
- [ ] Batch calls or alternatives exist for lists to avoid N+1.
- [ ] Timeout/503 is distinct from not-found; unknown is distinct from zero or out-of-stock.
- [ ] Partial responses have contracts for completeness/freshness/fallbacks.
- [ ] Stale/cached data is permitted per field and never breaks invariants.
- [ ] Actual transactions re-verify price/inventory at commit time when required.
- [ ] The Composer does not own business workflow side effects of other services.
- [ ] Identity/tenant/rights are not trusted from unverified headers/IDs.
- [ ] Upstream owners enforce object-level authorization under the trust model.
- [ ] Cache keys prevent leaks across users/tenants.
- [ ] Contract tests cover mixed-version and unknown/partial/error cases.
- [ ] SLOs/metrics track latency, fan-out, dependency errors, and partial-result ratios.
- [ ] Tracing records spans per upstream while keeping tokens/PII out of logs.
- [ ] Load shedding, degradation, and rollback plans are clear.
- [ ] For complex cross-domain filtering/sorting, materialized read models/CQRS were evaluated.

## 26. Architecture Decision Record Template

~~~markdown
# ADR: Product Detail Composition

## Context
- Client/use case:
- Fields/sections to display:
- Upstream service owners:
- Latency/availability SLO:
- Freshness requirement:
- Expected RPS and fan-out:

## Decision
- Where does the Composer live (BFF/module/service)?
- Required and optional dependencies:
- Call DAG:
- Overall deadline and per-call budgets:
- Batching, caching, pagination:
- AuthN/AuthZ and identity propagation:
- Partial response contract:
- Versioning/compatibility:
- Operational ownership:

## Alternatives Considered
- Client-side fan-out:
- GraphQL/federation:
- Read model/CQRS:
- Hybrid:
- Defer aggregation at this stage:

## Risks and Mitigations
- Tail latency:
- Compound availability:
- Shared dependencies:
- N+1:
- Consistency/freshness:
- Data leakage:
- Retry amplification:
- Rollback:

## Validation Evidence
- Contract tests:
- Fault injection:
- Load tests:
- Authorization tests:
- Dashboards/SLOs:
- Signals to migrate to a read model:
~~~

This template frames composition as a measurable, bounded engineering decision rather than simply "an endpoint that returns lots of JSON."

## 27. Summary

**API Composition** builds an on-demand read view by calling multiple services and aggregating results at request time. It reduces client complexity and leverages live data from domain owners, at the trade-off of fan-out, tail latency, runtime coupling, and partial failures.

Key principles:

1. **Keep data ownership clear.** The Composer only aggregates/maps via APIs; it does not own prices, inventory, orders, or other services' data.
2. **Design the DAG and latency budget.** Run independent calls in parallel; protect backends with batching, fan-out limits, concurrency bounds, and deadlines.
3. **Distinguish missing data from unreachable data.** `UNKNOWN`/`UNAVAILABLE` does not mean `EMPTY`, `ZERO`, `FAILED`, or `OUT_OF_STOCK`.
4. **Do not assume a shared snapshot.** Prices, stock, and reviews may be observed at different instants. Commit-time invariants must be verified by owning business services.
5. **Do not sacrifice security for composition convenience.** Identity, tenancy, and resource permissions must be checked at appropriate trust boundaries; caches must be safe.
6. **Measure real user experience.** HTTP 200 can still carry incomplete data; track completeness, staleness, critical paths, and business correctness.
7. **Know when not to use composition.** When queries are complex, fan-out is excessive, or SLOs cannot be met, consider read models/CQRS or a hybrid design.

The design question to answer is: **"If a downstream slows down, returns skewed timestamps, lacks an item, or denies permission, is the composite response still semantically accurate and safe for the client's next decision?"** Being able to answer through contracts, tests, and metrics is the hallmark of intentional API Composition.
