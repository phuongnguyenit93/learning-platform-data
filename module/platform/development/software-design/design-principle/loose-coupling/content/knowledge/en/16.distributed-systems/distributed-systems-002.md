# Identifying Services That Must Be Simultaneously Available

**Chapter:** Distributed Systems  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

A service can be deployed, scaled, and released independently yet still remain tightly dependent on other services during request processing. If the Ordering API must synchronously call Identity, Inventory, Pricing, and Payment before returning a result, any single unavailable service in the chain can cause the order operation to fail. Those services must then be available simultaneously within a time window for a feature to complete.

This is **availability coupling**. It typically appears when a synchronous request crosses multiple network boundaries, when a service fans out to multiple dependencies, or when an optional step is placed on the mandatory processing path. Increasing the number of independent services does not automatically make a system more resilient; each mandatory dependency can reduce the flow's probability of success and widen the blast radius during an outage.

To reduce availability dependence, you need to identify which dependencies are genuinely mandatory for each operation, which serve only supplementary experiences, and where local data or asynchronous processing can be used. Not every synchronous call is wrong: decisions requiring fresh data or strong consistency may need to wait. The goal is to clarify trade-offs, contain failure scopes, and avoid forcing every feature to depend on the entire system.

## 1. What Is Availability Coupling?

A service has availability coupling with a dependency when its ability to complete an operation depends on whether that dependency can respond on time and fulfill its contract.

For example, a product detail page might call:

- Catalog to get name and description;
- Pricing to get the current price;
- Recommendation to get suggested products;
- Review to get ratings and reviews;
- Promotion to get active promotions.

If the API only returns the page when all five services respond successfully, all five sit on the mandatory processing path. Recommendation or Review may only enrich the content, yet the current design gives them the power to block the entire page from rendering.

Availability coupling can exist even when:

- services have separate repositories and deployment pipelines;
- each service has its own autoscaling and health checks;
- independent teams own the services;
- communication uses versioned APIs, or publishes/consumes to a message broker synchronously right inside the mandatory processing path.

What decides this is runtime dependency. If service A cannot complete an operation when service B is unavailable, A and B are coupled on availability for that operation.

### 1.1. Distinguishing from Deployment Coupling

Two services can release independently yet still have to run together to serve a request. Conversely, two modules in the same process can be deployed together without needing to depend on each other in every operation.

| Dependency Type | Key Question | Example |
|---|---|---|
| Source code dependency | Which module imports or calls which module? | Application imports a specific SDK |
| Deployment dependency | Must components release or start together? | Two services require a synchronized release |
| Temporal dependency | Which component must be initialized or called first? | Cache must wait for database to load data |
| Availability dependency | Does an operation fail if the dependency is unavailable? | Product page fails to display because Recommendation times out |

Multiple dependency types can coexist. A synchronous API call to another service often creates both temporal and availability dependencies, though it does not necessarily force the two services to deploy together.

## 2. Identifying Dependencies on the Mandatory Processing Path

The key is to analyze by **business operation**, not merely by service. A service might have one endpoint requiring dependency X, while another endpoint continues working when X fails.

### 2.1. Synchronous Call Chains

```mermaid
flowchart LR
    CLIENT["Client"] --> API["Product API"]
    API --> CAT["Catalog"]
    CAT --> PRICE["Pricing"]
    PRICE --> PROMO["Promotion"]
    PROMO --> API
    API --> CLIENT
```

In this chain, the Product API only returns a result after all mandatory calls finish. If Promotion fails to respond within the timeout, the API can fail even while Catalog and Pricing remain healthy.

The longer the chain, the more points where failure or latency can prevent a request from completing. Transitive dependencies also lie on the processing path: Product API calls Pricing, Pricing calls Promotion; Product API has availability coupling with Promotion even without calling it directly.

### 2.2. Fan-out to Multiple Dependencies

A service may call multiple dependencies in parallel:

```mermaid
flowchart TD
    CLIENT["Client"] --> API["Dashboard API"]
    API --> ACCOUNT["Account"]
    API --> BILLING["Billing"]
    API --> USAGE["Usage"]
    API --> ALERT["Alert history"]
    ACCOUNT --> API
    BILLING --> API
    USAGE --> API
    ALERT --> API
    API --> CLIENT
```

Calling in parallel can reduce waiting time compared to sequential calls, but if every result is mandatory, all dependencies must still be available. One failing branch can still cause the entire dashboard to fail.

### 2.3. Hidden Dependencies Through Shared Infrastructure

Availability coupling does not come only from HTTP or RPC. An operation can also depend on a broker if it must publish or receive message acknowledgment before completing. Additionally, components can share dependencies on:

- a database or database cluster;
- a message broker;
- a DNS resolver, identity provider, or secrets service;
- a central cache;
- a network zone, gateway, or cloud region;
- a certificate issuance or configuration service.

If a shared database goes down, multiple independently deployable services can lose processing capability together. When building a dependency graph, record both service-level dependencies and shared infrastructure along with failure domains.

## 3. Quantifying the Impact of Multiple Mandatory Dependencies

When an operation succeeds only if all mandatory dependencies are available, the operation's probability of success is usually lower than the individual availability of each dependency.

If dependencies are independent and the operation requires all of them, the chain's availability can be estimated as the product of their availabilities:

\[
A_{chain}=\prod_{i=1}^{n} A_i
\]

Suppose an API simultaneously needs three services, each with 99.9% availability:

\[
0.999\times0.999\times0.999=0.997002999
\]

<text color="secondary" size="sm">Estimated availability of the dependency portion of the chain:</text>

<title size="2xl" color="default" tabularNums>99.70%</title>

A chain of three dependencies each with 99.9% individual availability only achieves roughly 99.70% under the assumption of independence and requiring all to be simultaneously available. This calculation illustrates the dependency portion; actual API availability also depends on the API itself, network, timeouts, retries, load, and shared failure domains.

### 3.1. Limits of the Independence Assumption

The product formula is only a simplified model when failures are independent. In practice, multiple services can simultaneously suffer from a zone outage, a DNS failure, a configuration change, or a cloud provider incident. Failures are then correlated, and multiplying independently can misestimate risk.

Availability is also more than process uptime. A service can report healthy yet respond slower than the caller's timeout, return invalid data, or reject a subset of requests. For an operation, evaluate at least:

- ability to respond within the deadline;
- result conforming to the contract;
- whether the dependency has sufficient capacity as load increases;
- whether errors are properly classified and recovered.

### 3.2. Cumulative Latency

In a sequential chain, waiting time can approach the sum of dependency times plus local processing time:

\[
T_{request}\approx T_{local}+\sum_{i=1}^{n}T_i
\]

Parallel calls can reduce wait time closer to the slowest dependency, yet remain subject to the deadline and require all branches to finish if every branch is mandatory. With retries, total duration can increase further and exhaust caller threads, connections, or request slots.

### 3.3. Reading SLOs Per Operation

Service-level availability in aggregate can hide differences between endpoints. Measure and set SLOs based on user-facing behaviors:

- checkout completion rate;
- rate of product detail views with valid prices;
- rate of searches returning results within deadline;
- rate of notification sends accepted;
- consumer event-processing lag.

Do not mechanically add or multiply SLO percentages without verifying matching measurement windows, success definitions, load levels, and failure correlations.

## 4. Classifying Dependencies by Criticality

Not every dependency needs to be waited on before returning a response. Classifying per use case helps identify where coupling can be reduced.

| Category | Meaning | Behavior When Dependency Fails | Example |
|---|---|---|---|
| Mandatory for correctness | Cannot return a valid result without the dependency | Reject or report temporarily unavailable | Permission check before reading private data |
| Conditionally mandatory | Needed only on a business branch | Wait only when that condition is selected | Payment needed only when customer selects online payment |
| Optional for experience | Core result can still be returned without it | Use cache/fallback or omit supplementary section | Recommendations, avatar, review summary |
| Can be processed later | Work need not finish within current request | Record work and process asynchronously | Confirmation email, analytics, search indexing |
| Can use local data | Can tolerate bounded stale data | Read local read model or cache with freshness policy | Dashboards, catalogs, public configuration |

A single dependency can belong to different categories in two use cases. Pricing may be mandatory when confirming an order, whereas on a product page it might show the most recent cached price along with its update timestamp if the business permits.

### 4.1. Avoid Turning Optional Dependencies into Mandatory Ones

If a product page only needs Catalog and Pricing to show primary information, calling Recommendation synchronously before returning a response unnecessarily expands the failure domain. Recommendations can be loaded separately, or the page can return first and fetch recommendations via an independent request.

Do not bundle every convenience into the same transaction or the same request solely for implementation convenience. Determine which parts alter the correctness of the outcome and which merely enhance the experience.

## 5. How to Detect Availability Coupling in Existing Systems

Do not rely solely on architecture diagrams or documentation. Combine call graphs, telemetry, and fault testing.

### 5.1. Inspect Call Graphs and Request Paths

For each critical operation, document:

- the service receiving the initial request;
- direct and indirect synchronous calls;
- which dependencies must respond for the caller to return success;
- timeouts, retries, and deadlines at each step;
- which dependencies only supply supplementary data;
- shared infrastructure among dependencies.

A simple table clarifies the scope:

| Use Case | Dependency | Communication Style | Mandatory? | Failure Behavior |
|---|---|---|---|---|
| View product | Catalog | Sync HTTP | Yes | Do not render page if product missing |
| View product | Pricing | Sync HTTP | Per pricing policy | Cached price or price-unavailable notice if permitted |
| View product | Recommendation | Current sync HTTP | No | Omit recommendations or use cache |
| Checkout | Inventory | Sync RPC/reservation | Yes | Do not confirm order without valid reservation |
| Checkout | Payment | Sync RPC/authorization | Yes for online methods | Keep pending status or report error on deterministic outcome |
| Place order | Email | Async event | No | Retry via worker; do not block order placement result |

### 5.2. Use Distributed Tracing

Traces show which services a request traverses, how long each span takes, and where failures originate. Look for traces with:

- many sequential RPC spans;
- one dependency span dominating total latency;
- repeated retries within the same request;
- an optional branch extending the entire response;
- errors from a single dependency failing multiple endpoints simultaneously.

Traces should carry operation names and appropriate correlation IDs. Avoid recording sensitive payloads or credentials in spans.

### 5.3. Correlate Logs, Metrics, and Incidents

When a dependency fails, examine which endpoints are affected, how error rates shift, and whether recovery time depends on that dependency. A dependency can have high uptime yet high tail latency; this still creates availability coupling if callers use short timeouts.

### 5.4. Controlled Fault Testing

In testing or staging environments, simulate dependency timeouts, connection refusals, malformed responses, or overload. Observe which features stop working alongside it. Experiments must have clear scope, load limits, and stop plans; never inject faults proactively in production without appropriate procedures and approvals.

## 6. Reducing Mandatory Dependencies with Asynchronous Processing

If a task does not need to complete before returning a response, detach it from the synchronous request. Events or queues allow producers to record events and consumers to process them later.

For example, after an order is confirmed, Ordering needs to guarantee that the `OrderConfirmed` event is recorded alongside the order change. Sending the email can be handled later by a Notification consumer:

```mermaid
flowchart TD
    CLIENT["Client"] --> API["Ordering API"]
    API --> ORDER["Save order"]
    ORDER --> OUTBOX["Write outbox in transaction"]
    API --> RESP["Return order result"]
    OUTBOX --> PUBLISHER["Outbox publisher"]
    PUBLISHER --> BROKER["Event broker"]
    BROKER --> NOTIFY["Notification consumer"]
    NOTIFY --> EMAIL["Email provider"]
```

If the Email provider is unavailable, the worker can retry per policy; the Ordering API still returns a confirmed order result once core conditions are satisfied.

Transactional outbox records the event in the same transaction as the business change to avoid a gap between commit and publish. Publishers may resend when unsure whether the broker received the message, so consumers still require idempotency. Queues also need capacity limits, retention, dead-letter handling, and lag monitoring.

### 6.1. Asynchronous Does Not Eliminate All Dependencies

When switching to events, consumers still depend on the broker to receive messages and on the publisher to uphold the contract. The system must also handle latency, duplicate delivery, ordering, and eventual consistency.

If the user needs to know immediately whether an operation has been paid, you cannot simply emit an event and declare success without a valid outcome. You can return a `PENDING` status and provide a status-lookup API or callback later, but that is a contract and UX change requiring explicit design.

## 7. Reducing Synchronous Dependencies with Local Data

A service sometimes calls another service solely to read data it needs frequently. If the data can tolerate lag, the consumer can maintain its own read model or cache.

For example, Dashboard does not necessarily need to call Billing, Usage, and Alert History every time a user opens the page. Consumers can update dedicated projections from events, and Dashboard reads local data.

```mermaid
flowchart LR
    BILLING["Billing"] -->|"InvoicePaid"| BROKER["Event broker"]
    USAGE["Usage"] -->|"UsageRecorded"| BROKER
    ALERT["Alert service"] -->|"AlertRaised"| BROKER
    BROKER --> PROJECTOR["Dashboard projector"]
    PROJECTOR --> READ["Dashboard read model"]
    API["Dashboard API"] --> READ
    API --> CLIENT["Client"]
```

Dashboard does not require every source service to be available at read time. In return, data may lag, and the read model must be synchronized, reconciled, and recovered after consumer outages.

### 7.1. Set Freshness Bounds

A cache or read model should publish:

- how the data is updated;
- maximum acceptable lag;
- timestamp of the last update;
- behavior when data is too stale;
- how discrepancies are detected and repaired.

For account balances, access permissions, or payment statuses used to decide transactions, stale data can have severe consequences. Do not use stale caches when the business requires verifying current state.

### 7.2. Avoid Creating Unowned Read Models

The consumer owns its read model structure and is responsible for updates, replay, versioning, and reconciliation. The publisher owns the event contract. Do not let consumers read internal tables of the publisher directly just to save an API call, as structural coupling and data-ownership issues remain.

## 8. Graceful Degradation and Fallback

When an optional dependency is unavailable, a service can continue serving core functionality with a controlled degraded experience.

For example, a product page can:

- display Catalog details and a verified price;
- omit the Recommendation section if the recommendation service fails;
- use a cached review summary with an update timestamp;
- clearly indicate when the current price cannot be verified rather than displaying a misleading default price.

Abbreviated Python example:

```python
import asyncio


async def product_page(product_id, catalog, pricing, recommendations, rec_cache):
    product = await asyncio.wait_for(
        catalog.get_product(product_id),
        timeout=0.4,
    )
    price = await asyncio.wait_for(
        pricing.get_current_price(product_id),
        timeout=0.5,
    )

    try:
        suggested = await asyncio.wait_for(
            recommendations.for_product(product_id),
            timeout=0.15,
        )
    except (TimeoutError, RecommendationUnavailable):
        suggested = rec_cache.get_recent(product_id) or []

    return ProductPage(product=product, price=price, recommendations=suggested)
```

In this example, Catalog and Pricing are mandatory dependencies for producing the core result; Recommendation is optional and has a fallback. Timeouts are set within the request budget rather than waiting indefinitely. Production code needs exceptions matching the HTTP client/runtime, cache freshness checks, and metrics for degraded states.

### 8.1. Fallbacks Must Preserve Semantics

Fallbacks must not turn errors into data that looks valid but is wrong. Several principles:

- Do not replace an unverified price with `0` if `0` means free.
- Do not grant access when the auth service fails if policy requires fail-closed.
- Do not mark a payment as succeeded when the payment provider times out.
- You may omit recommendations or show cached data if users are clearly informed of freshness.
- You may use a previously verified result if the contract specifies validity duration and scope.

Graceful degradation is only appropriate when the system can provide a degraded result that remains correct and safe.

## 9. Timeouts, Circuit Breakers, Bulkheads, and Retries

When synchronous calls remain necessary, bound how a dependency can affect the caller.

### 9.1. Timeouts and Deadlines

Every network call needs a finite timeout. The overall request deadline must be budgeted across steps so that one dependency cannot consume all the time the caller needs for remaining steps.

If a request has a 1-second deadline, do not let three dependencies each wait 1 second before returning. Allocate the budget, accounting for local processing and serialization time.

### 9.2. Circuit Breakers

A circuit breaker temporarily stops calling a dependency when error or timeout rates exceed a threshold. After a wait period, it allows a few probes to check whether the dependency has recovered.

Circuit breakers prevent callers from continuously adding load to a failing dependency and reduce wait times. They do not create fallbacks by themselves; callers still need to decide whether to return an error, use a cache, or drop a feature.

### 9.3. Bulkheads

Bulkheads limit resources allocated to each dependency or workload group. If Recommendation hangs, it should not exhaust all connections or worker threads and prevent the Catalog API from handling requests.

Dedicated pools, semaphores, queues, or concurrency limits can be used. Limits should be grounded in actual capacity and monitored to prevent oversized queues.

### 9.4. Conditional Retries

Retries are only suitable for transient errors and operations that are safe to repeat or carry an idempotency key. Retries need attempt caps, backoff, and jitter. Retrying at multiple layers simultaneously can multiply request counts rapidly.

Do not retry authentication errors, data errors, or business errors fixable only in the input. On write timeouts, the outcome may be unknown; look up state or use an idempotency key before resending.

### 9.5. Load Shedding and Backpressure

Under overload, shedding non-essential requests early protects core capabilities. Queues need capacity limits and consumers must enforce backpressure. Continuing to accept work faster than processing capacity drives latency and memory up until the system collapses.

## 10. When Must Dependencies Remain Synchronous?

Not every dependency can be turned into events or caches. Some operations require fresh verification to preserve correctness.

| Need | Why Synchronous May Be Required | Design Direction |
|---|---|---|
| Check access rights to sensitive data | Decision must reflect valid permissions under current policy | Call identity/authorization with a clear deadline; cache permissions only with strict freshness and revocation bounds |
| Reserve inventory before confirmation | Need to prevent overselling | Use atomic reserve operations or reservation tokens; manage timeouts and compensation |
| Authorize payment | Caller needs transaction status to decide next step | Use a payment contract with explicit pending/unknown states; idempotency and reconciliation |
| Check current credit limit | Stale data may allow transactions over the limit | Keep the check at the limit owner or use reservation mechanisms with appropriate consistency |
| Display personalized recommendations | Usually does not determine core operation correctness | Can process asynchronously or fall back to cache |

If a decision requires multiple services participating in a long-running flow, a saga or workflow orchestration can be used. Sagas split distributed transactions into local steps and compensating actions; they do not provide a single ACID transaction across services. Intermediate states and recovery mechanisms must be designed explicitly.

## 11. Example Redesign of a Product Page

### 11.1. Design with High Availability Coupling

The product page returns only when Catalog, Pricing, Promotion, Recommendation, and Review all respond. An outage in Recommendation prevents users from viewing product names and prices.

```mermaid
flowchart LR
    CLIENT["Client"] --> API["Product API"]
    API --> CAT["Catalog"]
    API --> PRICE["Pricing"]
    API --> PROMO["Promotion"]
    API --> REC["Recommendation"]
    API --> REVIEW["Review"]
    CAT --> API
    PRICE --> API
    PROMO --> API
    REC --> API
    REVIEW --> API
    API --> CLIENT
```

### 11.2. Design with Classified Dependencies

After analysis, the team determines:

- Catalog is mandatory to identify the product.
- Pricing is mandatory if current effective price at view time is required; if business permits, a cached price within a published freshness window can be used.
- Promotion can be calculated alongside Pricing or supplied separately; avoid applying stale promotions without notice.
- Recommendation is optional.
- Review summary can come from an asynchronously updated read model.

```mermaid
flowchart TD
    CLIENT["Client"] --> API["Product API"]
    API --> CAT["Catalog - required"]
    API --> PRICE["Pricing - required by policy"]
    API -.-> REC["Recommendation - optional"]
    API --> READ["Review read model"]
    REC -.-> FALLBACK["Cache / omit section"]
    READ --> API
    CAT --> API
    PRICE --> API
    API --> CLIENT
```

The page can still return core information when Recommendation is unavailable. Review summary is read from a read model with explicit freshness. Pricing continues to be checked per policy because showing wrong prices can have business consequences.

### 11.3. Measuring After the Change

Compare before and after using metrics:

- product page completion rate;
- error and timeout rates per dependency;
- p95/p99 latency of the Product API;
- percentage of responses in degraded state;
- age of review data and cached prices;
- recommendation fallback rate;
- number of requests retried or rejected by circuit breakers.

A good change reduces failure scope while preserving the semantics of core data. Do not optimize uptime by returning success responses containing untrustworthy prices or statuses.

## 12. Process for Evaluating Availability Coupling

When designing a new use case or investigating an incident, follow these steps:

1. **Select a concrete operation.** Identify the endpoint or business action the user needs to complete.
2. **Build the dependency graph.** Record direct calls, transitive calls, and shared infrastructure.
3. **Classify each dependency.** Mandatory, conditionally mandatory, optional, deferrable, or satisfiable via local data.
4. **Define success conditions.** State timely response, valid status, freshness, and required consistency.
5. **Quantify impact.** Use SLOs, traces, latency, and incident history; document failure correlation assumptions.
6. **Detach non-synchronous work.** Consider events, queues, outbox, read models, or caches with freshness limits.
7. **Bound remaining dependencies.** Use timeouts, deadlines, circuit breakers, bulkheads, conditional retries, and backpressure.
8. **Define degraded behavior.** Specify which data can be omitted, cached, or returned as pending; never corrupt business decisions.
9. **Test failures.** Simulate timeouts, unavailability, bad data, and overload in controlled environments.
10. **Monitor and review.** Watch per-use-case SLOs, degraded states, consumer lag, and newly added dependencies.

A helpful review question is: *If this dependency fails to respond in the next few seconds, which operations genuinely cannot complete correctly?* The answer separates essential dependencies from conveniences accidentally blocking the entire request.

## 13. Conclusion

Services can be independently deployable yet still require simultaneous availability when a request calls them synchronously. Dependency chains and fan-out increase failure points, accumulate latency, and widen failure domains. A flow's availability depends on mandatory dependencies and assumptions about failure independence.

Evaluate per use case, distinguish mandatory dependencies from optional ones, move work not requiring immediate responses to asynchronous processing, and use local data where freshness allows. For dependencies that must remain synchronous, enforce deadlines, retries, and resource bounds; design semantically sound fallbacks and measure at the operation level. This approach reduces the number of components that must be available simultaneously for every feature, while keeping critical business decisions grounded in sufficiently reliable data.
