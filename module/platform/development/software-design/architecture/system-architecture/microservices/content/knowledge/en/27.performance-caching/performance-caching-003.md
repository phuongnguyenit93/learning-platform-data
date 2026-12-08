# Reducing Network Round-Trips and Avoiding Chatty APIs

**Knowledge area:** Performance and caching in system design, microservices architecture, and distributed applications.

A microservice may respond in a few milliseconds when tested in isolation while the whole application page still takes several seconds to load. Sometimes the culprit is not CPU or algorithms, but **too many small network calls, sequential dependencies, and data exchanges unaligned with actual usage**. An orders page that calls an API to fetch a list, then calls more APIs for product names, prices, inventory, and payment status per order can trigger dozens or hundreds of requests. Every request carries network, queueing, authentication, processing, serialization, and logging overhead.

A chatty API design occurs when a business operation requires more network round-trips than reasonable. The solution is not simply lumping everything into one giant API, but **setting network boundaries around business needs, keeping data scope right-sized, measuring the critical path, and bounding load on backend services**.

This lesson guides you through identifying N+1 calls, choosing batch/bulk APIs, API composition, backend-for-frontend (BFF), on-demand reads, caching, synchronous vs. asynchronous delivery, transport optimizations, partial failure design, performance testing, and migrating APIs while preserving system contracts.

## 1. The core question: how many network crossings does one business operation take?

Suppose an application displays 30 orders. The list API returns only `orderId`. The client then makes 30 requests for customer details, 30 requests for payment status, and 30 requests for inventory. A single display action can generate:

~~~text
GET /orders?limit=30                      1 request

30 × GET /customers/{customerId}         30 requests
30 × GET /payments/by-order/{orderId}     30 requests
30 × GET /inventory/for-order/{orderId}   30 requests

Total: 91 client-side requests
(excluding internal calls spawned inside each service)
~~~

If a BFF or API Gateway also fans out item-by-item across multiple layers, the actual exchange count grows even larger. Repeated calls are easily hidden inside SDKs, ORMs, GraphQL resolvers, or object mappers.

A more deliberate approach:

~~~text
Client
  |
  | 1 screen- / business-oriented request
  v
Orders View API / BFF
  |
  +--> Orders Service: fetch 30 orders
  +--> Customer Service: batch by customerId list
  +--> Payment Service: batch by orderId list
  +--> Inventory Service: batch by SKU list if truly needed
  |
  v
Return one aggregated, paginated, field-selected response
~~~

Client round-trips drop sharply; the server still queries required data sources, but it can **batch, bound execution concurrency, and cache** instead of looping element by element.

Distinguish three quantities:

- **Client-to-system requests:** affect device experience, connectivity, and edge resource usage.
- **Service-to-service RPC/HTTP calls:** affect overall latency, internal network load, downstreams, and dependency chain complexity.
- **Backend DB/cache/broker queries:** affect data performance and scalability stability.

Optimizing one layer while sharply increasing cost at another does not necessarily yield a net win.

## 2. Chattiness, N+1, and fan-out: concepts to distinguish

| Phenomenon | Nature | Symptoms |
|---|---|---|
| **Chatty API** | One operation requires many small network interactions | Timeline shows many same-type spans, small payloads, many RTTs |
| **N+1 HTTP/RPC** | After one call fetching N items, spawns one call per item | `GET` list followed by N × `GET` detail |
| **N+1 database query** | After one query fetching N records, ORM/code issues N more queries | ORM lazy-loading per relation |
| **Fan-out** | One incoming request calls many dependencies in parallel/sequence | An API gateway calling dozens of services |
| **Under-fetching** | Response lacks needed data, forcing extra client calls | Client fetches a list then fetches individual attributes |
| **Over-fetching** | Response includes lots of unneeded data | An endpoint returns a massive object graph |
| **Waterfall** | Sequential calls where each waits for the previous result | A → B → C → D on the critical path |
| **Request amplification** | One inbound request creates disproportionate downstream work or retries | 100 external RPS generating 3,000 internal RPC/s |

**N+1 database queries and N+1 HTTP calls** look similar on the surface but are fixed in different places. For ORMs, use projections, joins, or batch loading. For RPCs, consider bulk contracts, composition, or caching. Putting all data into one microservice just to avoid network calls is not always acceptable: it can break data ownership boundaries.

Making multiple requests is not inherently wrong if they are independent, streaming, or serve distinct tasks. The problem arises when **exchange count is disproportionate to value and degrades SLOs or capacity**.

## 3. Why does every request have a cost?

A service call can traverse:

~~~text
Caller
  -> DNS / pick connection from pool
  -> TCP/TLS or existing channel
  -> network routing / proxy / service mesh
  -> server-side queueing
  -> authentication/authorization
  -> deserialize request
  -> business logic + DB/downstream
  -> serialize response
  -> network back to caller
  -> parse result and update state
~~~

Requests do not always open new connections: connection pooling, HTTP keep-alive, HTTP/2 multiplexing, and HTTP/3 save significant connection setup cost. Yet even over a reused connection, every request still incurs **processing overhead, headers, scheduling, latency propagation, and failure risk**.

Thus, switching from HTTP/1.1 to HTTP/2 will not fix a system making 100 calls to render one screen. Transport optimization shrinks per-request overhead, **not fragmented API boundaries**.

### 3.1. Cumulative sequential latency

Suppose a dependent call averages 30 ms and a page waits on 20 **sequential** calls. That chain alone adds roughly:

~~~text
20 × 30 ms = 600 ms
~~~

Total time also includes initial work, rendering, DB, and client processing. This is an illustrative example, not a fixed estimate for all networks.

For independent calls running **in parallel**, ideal group duration approaches the slowest call, though real execution still incurs queues, pools, CPU, concurrency caps, and shared dependencies. Mental model:

~~~text
T_sequential ≈ sum of durations along the sequential path

T_parallel ≈ max(durations of independent branches)
             + coordination overhead
             + resource wait time

T_request ≈ critical path duration
            + pre/post processing segments
~~~

Moving 20 calls to parallel execution lowers latency but **does not reduce total request count**. Under high user concurrency, downstream connections and load can spike. Solve the problem in two steps: eliminate unnecessary calls first, then optimize scheduling for the remaining ones.

### 3.2. Payload size matters too

An oversized batch reduces RTTs yet can create tens of megabytes of payload, consuming serialization CPU, RAM, bandwidth, GC, and wait time. Performance optimization balances:

~~~text
Total cost ≈ round-trips × per-request overhead
           + bytes transferred × transfer/processing cost
           + server-side processing cost
           + queueing and failure cost
~~~

This is a mental model, not an exact latency predictor. You cannot pick batch sizes solely by RTT without measuring message size and resource impact.

## 4. Step one: measure before changing the API

Optimizing blind can accidentally shift load onto the DB, bloat response sizes, or hurt cache efficiency.

Minimum metrics:

| Metric | Purpose | Question |
|---|---|---|
| Client requests per user action | External round-trip count | How many requests does one user action trigger? |
| Internal RPC calls per inbound request | Actual fan-out | How many downstream calls does one API call make? |
| Span count / trace depth | Call chain depth | Is there N+1 or a waterfall? |
| p50/p95/p99 latency | Perceived and tail latency | What do the slowest users experience? |
| Payload bytes in/out | Transfer volume | Does batching bloat data excessively? |
| DB query count per request | Data-layer N+1 | Does each order trigger separate queries? |
| Connections active / wait | Pool pressure | Does higher parallelism saturate pools? |
| Timeout/retry rate | Cascading failure effects | Is retry amplification happening? |
| CPU, heap, GC, network | Processing cost | Did fewer RPCs increase CPU/heap? |
| Cache hit/miss and stale reads | Cache effectiveness | Are queries genuinely reduced? |
| Downstream saturation | Shared bottlenecks | Is the API faster while the DB weakens? |

Use distributed tracing to inspect the full call tree. A hypothetical trace:

~~~text
GET /order-summary                     820 ms
  ├─ GET /orders/123                    45 ms
  ├─ GET /items?order=123               70 ms
  ├─ GET /catalog/items/a               36 ms
  ├─ GET /catalog/items/b               34 ms
  ├─ GET /catalog/items/c               41 ms
  ├─ ...
  ├─ GET /inventory/a                   39 ms
  ├─ GET /inventory/b                   42 ms
  └─ GET /inventory/c                   40 ms
~~~

When timelines show repeated sequential spans, bulk lookups or projections are strong candidates. If spans are long due to a slow database, merging requests alone will not clear the bottleneck.

**Observability note:** spans should record service, operation, and status; avoid putting `orderId`/`customerId` or sensitive content into high-cardinality metric labels. Trace sampling can miss rare cases; pair traces with counters and controlled logs.

## 5. Core principle: design APIs around the caller's job

Chatty APIs often arise when endpoints mechanically mirror individual tables or fields:

~~~text
GET /orders/{id}
GET /orders/{id}/customer-id
GET /customers/{id}/name
GET /customers/{id}/tier
GET /orders/{id}/status
GET /orders/{id}/line-items
GET /items/{sku}/price
GET /items/{sku}/image
~~~

For an order list screen, the user needs **one semantically clear read operation**: fetching just enough information to render 20 orders. The endpoint should reflect the use case, such as:

~~~http
GET /orders?view=summary&limit=20&cursor=...
~~~

The response might look like:

~~~json
{
  "items": [
    {
      "orderId": "ord-101",
      "createdAt": "2026-11-12T02:00:00Z",
      "status": "PAID",
      "customerDisplayName": "Customer A",
      "amountMinor": 125000,
      "currency": "VND",
      "lineItemCount": 3
    }
  ],
  "nextCursor": "opaque-next-page-token"
}
~~~

However, `customerDisplayName` may belong to Customer Service, while payment status belongs to Payment Service. Returning an aggregated response does not mean Orders Service may directly query other services' database tables. Choose **composition, projections, or read models** aligned with data ownership and consistency needs.

### 5.1. Coarse enough API boundaries, not overly coarse

**Too chatty:** one call per attribute or record, forcing the client to stitch together dozens of calls.

**Just right:** one API reflects a meaningful operation, allows scoped selection, and returns a bounded number of items.

**Too coarse:** an endpoint returns full order history, customer profile, shipping details, invoices, payment statuses, and thousands of line items when the screen only needs titles.

The balance depends on the use case, network, UI, device, data sensitivity, and scalability. Do not turn every API into an unbounded `getEverything` endpoint out of fear of round-trips.

## 6. Batch read: combining multiple lookups of the same kind

This is a simple and effective remedy when there are N calls for the **same resource, same logic, and no sequential dependency**.

Before optimization:

~~~http
GET /inventory/availability/SKU-001
GET /inventory/availability/SKU-002
GET /inventory/availability/SKU-003
GET /inventory/availability/SKU-004
...
~~~

After optimization, a batch endpoint:

~~~http
POST /internal/inventory/availability:batchGet
Content-Type: application/json

{
  "skus": ["SKU-001", "SKU-002", "SKU-003", "SKU-004"]
}
~~~

Response:

~~~json
{
  "results": [
    {"sku": "SKU-001", "status": "FOUND", "available": 12},
    {"sku": "SKU-002", "status": "FOUND", "available": 0},
    {"sku": "SKU-003", "status": "NOT_FOUND"},
    {"sku": "SKU-004", "status": "FOUND", "available": 8}
  ]
}
~~~

**Key contract points:**

1. Enforce a per-request **maxItems** limit, such as 100 or a measured cap.
2. Deduplicate keys if a caller has multiple line items with the same SKU; document whether results preserve input order.
3. Support per-item errors: a missing SKU should not fail the entire batch if the use case allows partial results.
4. Distinguish per-record errors from whole-request errors like unauthenticated callers, oversized bodies, or infrastructure failures.
5. Enforce deadlines and concurrent batch limits; one batch must not tie up workers indefinitely.
6. Return minimal data; do not dump full inventory records when only available quantity is needed.
7. Enforce **per-object authorization** if data is partitioned by tenant or private permissions.
8. Emit metrics by item count and bytes; verify batching actually cuts backend DB/RPC queries instead of merely moving the loop server-side.
9. Define consistency: are items read from the same snapshot or potentially different points in time?
10. When caching applies, design per-key caching and invalidation strategies.

**Using POST for batch reads** makes sense for long key lists to avoid URL length limits and support structured request bodies. Although semantically a read, `POST` is not automatically HTTP-cacheable by default in many clients/proxies. If HTTP caching is needed, use bounded `GET` parameters or explicit application-level caching.

### 6.1. Distinguishing batch and bulk

Across system docs and APIs, **batch** usually means grouping multiple operations while **bulk** may emphasize high-volume processing; there is no single universal definition. What matters is the contract: size limits, atomicity, ordering, per-item errors, idempotency, and retry behavior.

An API designed for 50 keys is not necessarily right for 1 million keys. For massive datasets, use pagination, export jobs, streaming, or batch workers rather than allowing an unbounded HTTP request.

## 7. Batch write: deciding atomicity and idempotency

Batch reads are usually simpler than batch writes. For updating 100 products, you must answer:

- **All-or-nothing:** does the whole batch commit or roll back if any single item fails?
- **Partial success:** are valid items processed while failing items are reported individually?
- **Ordering:** does operation order within the batch affect outcomes?
- **Duplicates:** if the caller retries the entire batch after some items succeeded, will duplicates be written?
- **Transaction boundary:** do items live in one database or span multiple services?
- **Authorization:** is the caller allowed to modify every item in the batch or only a subset?
- **Size/deadline:** if the batch is large, should an async job replace holding an HTTP connection?

A partial-success response should carry enough detail for the client to retry precisely the failed items:

~~~json
{
  "batchId": "batch-2104",
  "results": [
    {"itemId": "p-1", "status": "UPDATED", "version": 7},
    {"itemId": "p-2", "status": "REJECTED", "code": "FORBIDDEN"},
    {"itemId": "p-3", "status": "RETRYABLE", "code": "DEPENDENCY_UNAVAILABLE"}
  ]
}
~~~

The overall request HTTP status must follow the API contract; it may be `200` with per-item results or an appropriate summary code, but never rely on HTTP `200` alone to claim every item succeeded. Status **207 Multi-Status** comes from WebDAV and is not mandatory for every batch API.

**Idempotency keys:** for operations with side effects, use request-level or item-level idempotency keys and store processing state with clear scope and retention. If partial success occurred and the caller retries, the server must avoid re-applying already-committed changes. Resending a batch is never automatically safe.

If distributed transactions span multiple services, do not promise an "atomic batch" solely through one aggregator endpoint. Consider sagas/compensation, transactional outbox, durable workflows, or rethinking business responsibility boundaries.

## 8. API composition and Backend-for-Frontend (BFF)

**API composition** aggregates data from multiple sources to fulfill a read request. A **BFF** is a backend tailored to the needs of a specific client type—such as web or mobile—so the client does not orchestrate multiple services directly.

~~~mermaid
flowchart LR
    WEB["Web / Mobile"] --> BFF["Order Summary BFF"]
    BFF --> O["Orders Service"]
    BFF --> C["Customer Service"]
    BFF --> P["Payment Service"]
    BFF --> I["Inventory Service"]
    O --> ODB[("Orders DB")]
    C --> CDB[("Customers DB")]
    P --> PDB[("Payments DB")]
    I --> IDB[("Inventory DB")]
~~~

A BFF reduces client round-trips and moves aggregation closer to backend services. However, the BFF becomes a **fan-out and dependency hub** requiring careful operational design.

### 8.1. What should a BFF be responsible for?

Appropriate:
- Fetching the data required for a specific screen.
- Merging multiple lookups of the same type.
- Shaping response DTOs, selecting fields, and paginating.
- Applying deadlines, concurrency limits, caching, and fallbacks for optional parts.
- Translating dependency errors into displayable client information.
- Enforcing edge authorization and propagating identity/delegation properly to data-owning services.

Inappropriate:
- Replacing core domain logic of Orders, Payment, or Inventory.
- Reading/writing directly to another service's DB to "save one RPC."
- Retaining copies of sensitive data without proper owner, retention, and access controls.
- Exposing aggregation endpoints with unbounded depth, record count, or service count.
- Masking failures behind `200` responses with fabricated data presented as accurate.

If multiple clients need the same read model, place it in a **query service** or dedicated projection rather than duplicating logic across BFFs.

### 8.2. When should you avoid a BFF?

If the application is very small, has only two endpoints, and shows no clear N+1 problem, adding a BFF introduces an extra network hop, another deployment, and another failure point. Add a composition layer only when measurements or client contracts show benefits outweighing costs.

## 9. Controlled parallel calls instead of waterfalls

Even after eliminating N+1 calls, three independent dependencies may remain: Orders, Payment, and Customer. If they have no data dependencies on each other, call them in parallel to shorten the critical path.

~~~text
SEQUENTIAL
Order 40ms -> Payment 60ms -> Customer 50ms
Total dependency wait ~150ms + overhead

PARALLEL
Order 40ms ----+
Payment 60ms --+-> aggregate
Customer 50ms -+
Slowest branch ~60ms + overhead
~~~

Numbers are illustrative. If Payment requires `orderId` from Orders, that branch cannot start before `orderId` is obtained unless supplied another way. Never force parallel execution of dependent operations and introduce inconsistency.

### 9.1. Limiting fan-out and concurrency

If one request fires 10 concurrent RPCs, 100 active requests can leave roughly 1,000 RPCs queued or in flight downstream. Without connection pool and concurrency caps, "speeding up" individual requests can slow down the entire system.

Controls:
- Cap concurrent branches per request.
- Cap **instance-wide** concurrency per dependency using semaphores/bulkheads.
- Enforce per-request deadlines and budget time across branches.
- Cancel or stop awaiting tasks no longer needed once the request deadline expires.
- Apply rate limiting or admission control to shed load before overwhelming backends.
- Avoid simultaneous retries across every branch that amplify traffic.
- Size pools and replicas based on actual downstream capacity.

**Do not confuse concurrency with throughput.** Raising concurrency when a service already has deep queues does not guarantee more completed requests per second.

### 9.2. Tail latency under fan-out

If a screen needs data from 12 dependencies and must wait for **all**, the probability that at least one branch is slow rises with branch count, even when each service is usually fast. Aggregated response latency gets dragged down by the slowest branch.

Accordingly, reducing dependencies on the critical path often matters more than shaving a few milliseconds off individual services. For optional data, returning flagged partial results helps meet SLOs without misrepresenting business state.

## 10. Deadlines, timeouts, and retry budgets

An aggregation API should receive an **overall deadline** and allocate time across steps rather than giving every service huge timeouts.

Example:

~~~text
Total request budget: 900 ms

Input parsing and auth:         up to 80 ms
Call Orders:                    up to 200 ms
Batch Payment + Customer:       up to 350 ms
Aggregate and send response:    remaining budget
Queue/network reserve:          remainder
~~~

This is an illustrative model; real budgets come from latency distributions and SLOs. Parallel branches do not require summing timeouts like sequential steps, yet each branch must still receive a cap that does not exceed the parent deadline.

**Retries are not free.** If 100 initial requests hit a transient fault and each layer retries three times, downstream calls multiply dramatically across layers. Instead:
- Retry at one clearly owned layer.
- Retry only genuinely recoverable faults, with backoff and jitter.
- Guarantee idempotency on write operations.
- Never retry after the overall deadline has expired.
- Use retry budgets and circuit breakers appropriately.
- Measure `retry_attempts / initial_requests` and saturation, not only final success.

When an optional dependency fails, fall back or serve cache and mark the data missing. When a dependency governs payment safety, never return "payment succeeded" just to preserve latency.

## 11. CQRS and materialized read models: eliminating repeated fan-out

For read screens frequently aggregating 5–10 services, each BFF call still triggers multiple RPCs. An alternative is building a query-optimized **read model** updated from events.

~~~mermaid
flowchart TB
    O["Orders Service"] --> OE["Order events"]
    P["Payment Service"] --> PE["Payment events"]
    C["Customer Service"] --> CE["Customer events"]
    OE --> PROJ["Order Summary Projector"]
    PE --> PROJ
    CE --> PROJ
    PROJ --> READ[("Order Summary Read DB")]
    UI["Web / Mobile"] --> API["Order Summary Query API"]
    API --> READ
~~~

Advantages:
- A single read query retrieves screen fields without runtime RPC fan-out.
- Easy to index, paginate, filter, and sort for display needs.
- Fits high read volume, dashboards, and summary lists.

Trade-offs:
- **Eventual consistency:** projection data can lag behind the source.
- Must handle duplicate events, out-of-order delivery, schema versions, and replays.
- Must enforce access control, retention, deletion, and privacy over combined data.
- Projections can drift or lag; rebuild and reconciliation capabilities are required.
- Unsuitable for replacing strict-consistency transactional reads without compensating controls.

**BFF composition or read model?** If a screen has modest traffic, needs very fresh data, and touches only a few dependencies, composition can suffice. If reads are frequent, complex, repeat the same fan-out, and tolerate brief update lag, a read model is worth evaluating.

Never violate data ownership by letting a BFF read directly from service databases. If local data is needed, build a read model with explicit sync contracts and clear ownership.

## 12. DataLoader and GraphQL: solving N+1 in resolvers

GraphQL lets clients select fields, but **does not solve N+1 on its own**. A query fetching 50 orders plus each order's `customer` field can trigger 50 calls from the resolver to Customer Service.

~~~text
orders resolver -> fetch 50 orders
customer resolver(order 1) -> RPC
customer resolver(order 2) -> RPC
...
customer resolver(order 50) -> RPC
~~~

**DataLoader** batches keys collected within an execution tick and invokes a batch endpoint. It can also cache results per key for the request's lifetime to avoid loading the same `customerId` repeatedly.

~~~text
50 order resolvers
    |
    v
Customer DataLoader
    |
    v
customers.batchGet([id1, id2, ..., idN])
    |
    v
Map results back to each resolver
~~~

Checkpoints:
- Batch functions handle duplicate keys and map results accurately; never assume backend response order matches input order.
- Per-request caches never leak into cross-tenant caches.
- Enforce max batch size, query depth, and query complexity limits.
- Resolvers still verify authorization on each order/customer.
- Prevent arbitrary GraphQL queries from triggering unbounded multi-service fan-out.
- Test query depth, DB/RPC query counts, and latency against large fixtures.

GraphQL can cut over-fetching and under-fetching when implemented well, or conceal expensive internal fan-out. What determines performance is **how resolvers and backends load data**.

## 13. Field selection and projections: avoiding unnecessary data transfer

List APIs typically need only a small subset of fields. Returning full objects with long descriptions, line-item arrays, payment history, and metadata inflates byte counts even in a single request.

Options:
- **Use-case DTOs:** `OrderSummary`, `OrderDetail`, `PaymentStatus`.
- **Field selection:** strictly defined `fields` parameter, e.g., `fields=id,status,total`.
- **DB projection:** select only columns needed for the response instead of loading full entity graphs.
- **GraphQL selection sets:** clients select fields; the server bounds complexity and depth.
- **Pagination:** cap records returned per fetch.
- **Conditional requests/ETags:** avoid re-sending large unchanged bodies.

Do not expose unbounded arbitrary field selection if it causes cache key explosion or too many backend code paths. Fixed DTOs for high-traffic use cases are often simpler.

### 13.1. ORM-level N+1 still matters

A single HTTP endpoint can emit 500 SQL statements due to lazy relationships:

~~~text
GET /orders/summary
  -> SELECT * FROM orders LIMIT 50        (1)
  -> SELECT * FROM order_items WHERE ...   (50)
  -> SELECT * FROM customers WHERE ...     (50)
  -> ...
~~~

Here HTTP requests were reduced while DB N+1 remained. Use batch fetching, targeted joins, projections, or bulk queries depending on the data model. Avoid uncontrolled giant joins that multiply rows and memory via Cartesian products.

Measure both **SQL query count** and **data volume** before and after; never assume one endpoint equals one query.

## 14. Pagination and bounding batch sizes

An endpoint returning all 200,000 records at once has few round-trips but spikes RAM, network, and serialization time, risking timeouts.

Safer approach:

~~~http
GET /orders?limit=50&cursor=eyJ...
~~~

Response:

~~~json
{
  "items": [
    {"orderId": "ord-601", "status": "PAID"},
    {"orderId": "ord-602", "status": "PENDING"}
  ],
  "nextCursor": "opaque-cursor",
  "hasMore": true
}
~~~

**Cursor pagination** excels when lists change frequently and sequential traversal is needed, provided the sort key is stable and the cursor is properly constructed. Offset pagination is simpler but can slow down or skip/duplicate rows under mutations depending on the query and database.

Limits to define:
- `maxPageSize` and default size.
- `maxBatchItems`, `maxRequestBytes`, `maxResponseBytes`.
- Timeouts and overall load budgets.
- Allowed filters/sorts and matching indexes.
- Behavior for expired or invalid cursors.
- Consistency rules when data changes during pagination.
- Per-tenant and per-user authorization on every page.
- Behavior when callers want to export entire datasets.

For massive exports, **asynchronous export jobs** writing results to access-controlled object storage with retention limits and expiring links are usually better than holding open long HTTP connections. Protect sensitive data and avoid issuing public download links.

## 15. Caching: reducing both calls and backend work

Caching avoids calling the data source again when stored data meets freshness requirements.

Common cache layers:

| Layer | Examples | Benefits | Risks |
|---|---|---|---|
| Browser/mobile | HTTP cache, local store | Eliminates network requests | Stale data, changed permissions, shared devices |
| CDN/edge | Images, public data | Cuts latency and origin load | Wrong cache keys and invalidation |
| BFF | Aggregated response cache | Reduces downstream RPCs | Combining sources with differing TTLs |
| Service | Customer/Profile cache by ID | Avoids repeated lookups | Cross-tenant leaks, memory pressure |
| Redis/distributed cache | Read-through key-value | Shared across replicas | Cache stampedes and staleness |
| DB query/materialized view | Read models/indexes | Avoids heavy queries | Update overhead, eventual consistency |

Every caching strategy needs:
- **Key:** includes tenant, identity/permission scope, schema/version, and necessary filter parameters.
- **TTL/staleness:** how old data may be.
- **Invalidation:** how entries are deleted or refreshed when source data changes.
- **Fallthrough:** what happens on miss; load caps toward the source.
- **Failure behavior:** on cache failure, fall back to DB, serve stale, or fail based on sensitivity.
- **Observability:** hit rate, miss rate, evictions, stale reads, errors, and stampedes.

### 15.1. Cache aggregated results with care

For example, `OrderSummary` has relatively static order details, mutable customer names, and rapidly changing `PaymentStatus`. Caching the whole object for 10 minutes can show wrong statuses on payment screens.

Options:
- Separate stable fields from fast-changing status fields.
- Use different TTLs per component.
- Update/invalidate on events; document eventual consistency explicitly.
- Re-read the authoritative source at decision time when final status verification is required.

**Cache is not the source of truth for critical actions when the contract requires live verification.** Showing "In Stock" from cache does not guarantee checkout can deduct stock; reservation must check and write at Inventory Service.

### 15.2. Preventing cache stampedes

When a popular key expires, thousands of simultaneous misses can flood the DB. Mitigations:
- Single-flight: only one loader runs per key within the appropriate scope.
- TTL jitter so keys do not expire simultaneously.
- Stale-while-revalidate when freshness permits.
- Concurrency limits toward the origin.
- Controlled warm-up for popular data.
- Very short negative caching where suitable, accounting for permissions and newly created records.

The goal is reducing real work, not trading N+1 for a synchronized miss storm.

## 16. HTTP keep-alive, HTTP/2, HTTP/3, and connection pooling

Once API boundaries are sound, transport tuning cuts residual overhead.

**HTTP/1.1 keep-alive:** reuses TCP/TLS connections across requests when client/server/proxy support it. Avoid opening a fresh connection per request unnecessarily.

**HTTP/2:** multiplexes multiple streams over one connection with header compression and flow control, lowering costs when multiple requests are needed. Still, a single TCP connection can suffer transport-level packet-loss head-of-line blocking, and HTTP/2 does not eliminate logical fan-out work.

**HTTP/3:** uses QUIC with stream handling different from TCP; benefits depend on network, client, server, and proxies. Never assume HTTP/3 is always faster on low-latency internal networks.

**gRPC:** typically uses HTTP/2 with Protocol Buffers, supporting unary and streaming RPCs; well suited to internal connections with strict contracts. gRPC does not stop a service from making N unary RPCs; batching or streaming is still needed when appropriate.

**Connection pooling:** bound max connections, idle lifetime, TLS verification, timeouts, and circuit breaking. Oversized pools overwhelm DBs/downstreams; undersized pools queue requests waiting for connections.

### 16.1. When is streaming better than a batch response?

Streaming works well when:
- Data can be returned incrementally without buffering everything in RAM.
- Clients can consume chunks and handle partial progress.
- Long-running streams support flow control, cancellation, and backpressure.
- Ordered delivery or subscriptions are required.

Long streams are not automatically superior to batches: they require reconnect logic, resume tokens, duplicate handling, authorization, and connection lifetime management. Over mobile networks or proxies with idle timeouts, streaming can be more complex than simple pagination.

## 17. Compression and serialization: conditional byte optimization

JSON responses with repeated field names compress well. For large payloads, compression such as gzip or Brotli where supported reduces network bytes, though it costs CPU and adds encode/decode latency on tiny payloads.

Measure:
- Payload size before and after compression.
- Server/client CPU and memory during compression/decompression.
- Minimum payload threshold before compressing.
- Pre-compressed payloads (images, video, binary formats) that gain nothing.
- Client support for serialization formats (JSON, Protobuf, Avro, etc.).
- Information leakage risks when mixing secrets with attacker-controlled input inside the same compressed response context if relevant to the threat model.

**Smaller serialization does not automatically mean a better system.** Rigid binary formats that complicate schema evolution can raise release overhead. Choose formats based on contracts, team skills, performance, and compatibility.

## 18. Java/Spring Boot: avoiding cross-service N+1

Suppose Order Service returns order items, each with a SKU. Checkout needs inventory checks to build a response. Suboptimal approach:

~~~java
for (OrderItem item : order.items()) {
    Availability availability =
        inventoryClient.getOne(item.sku()); // 1 network call / item

    result.add(toView(item, availability));
}
~~~

With 50 items, this makes 50 HTTP calls even if there are only 20 distinct SKUs.

A better approach:

~~~java
List<String> skus = order.items().stream()
    .map(OrderItem::sku)
    .distinct()
    .toList();

Map<String, Availability> availabilityBySku =
    inventoryClient.getBatch(skus); // 1 batch request, within maxItems

List<OrderItemView> views = order.items().stream()
    .map(item -> toView(
        item,
        availabilityBySku.get(item.sku())))
    .toList();
~~~

Key deduplication trims volume further. However, `getBatch` must truly batch server-side; if it secretly loops over `getOne` per SKU, N+1 has merely moved from caller to library.

If the list exceeds the batch limit, split it into approved chunk sizes. Chunks can execute sequentially or with **bounded** parallelism, never spawning thousands of simultaneous requests.

### 18.1. API DTOs for batch availability

A simple Spring Boot example with Java records:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

record AvailabilityBatchRequest(List<String> skus) {}

record AvailabilityItem(
        String sku,
        String status,
        Integer available) {}

record AvailabilityBatchResponse(List<AvailabilityItem> results) {}

interface InventoryQueryService {
    // Bulk query over the validated SKU set;
    // do not issue another RPC/SQL query per SKU.
    Map<String, Integer> findAvailableQuantities(List<String> skus);
}

@RestController
@RequestMapping("/internal/inventory")
final class InventoryQueryController {
    private final InventoryQueryService queryService;

    InventoryQueryController(InventoryQueryService queryService) {
        this.queryService = queryService;
    }

    @PostMapping("/availability:batchGet")
    AvailabilityBatchResponse getBatch(
            @RequestBody AvailabilityBatchRequest request) {

        if (request == null || request.skus() == null
                || request.skus().isEmpty()
                || request.skus().size() > 100) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "1..100 SKUs required");
        }

        List<String> skus = request.skus().stream()
            .filter(Objects::nonNull)
            .map(String::trim)
            .distinct()
            .toList();

        if (skus.isEmpty()
                || skus.stream().anyMatch(s -> s.isEmpty() || s.length() > 64)) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid SKU");
        }

        Map<String, Integer> quantities =
            queryService.findAvailableQuantities(skus);

        List<AvailabilityItem> items = skus.stream()
            .map(sku -> quantities.containsKey(sku)
                ? new AvailabilityItem(sku, "FOUND", quantities.get(sku))
                : new AvailabilityItem(sku, "NOT_FOUND", null))
            .toList();

        return new AvailabilityBatchResponse(items);
    }
}
~~~

This illustrates API structure, not a complete production service. Production still needs authentication, tenant/SKU authorization, body-size validation, observability, timeouts, concurrency limits, DB error mapping, and preventing disclosure of unauthorized items. `findAvailableQuantities` carries a bulk contract; its implementation must be tested against N+1 SQL.

### 18.2. Watch out for ordering and missing data

Batch responses need not match request order. Callers should map by key. If a key appears multiple times in the input, deduplicate for the network call while reconstructing the exact item list needed by the order. If a service omits a key, never assume `available=0` when business semantics distinguish **not found**, **forbidden**, and **temporarily unavailable**.

Consider explicit status values:

~~~text
FOUND          -> authoritative inventory information present
NOT_FOUND      -> SKU does not exist in the data source
FORBIDDEN      -> caller is not authorized to view
UNAVAILABLE    -> data source temporarily failed to respond
~~~

When serving a purchase screen, `UNAVAILABLE` must never silently become `FOUND` with quantity `0` if that alters business behavior.

## 19. Java example: chunked batching with bounded concurrency

If the Inventory API accepts at most 100 SKUs while an aggregated order has 700 SKUs, split into up to 7 batches rather than firing 700 GETs or 700 RPCs in parallel.

Conceptual pattern:

~~~java
int maxBatchSize = 100;
int maxConcurrentBatches = 3;

List<List<String>> chunks = partition(distinctSkus, maxBatchSize);

// Use a bounded executor or system bulkhead.
// At most maxConcurrentBatches execute concurrently.
// All batches share the request's overall deadline.
List<BatchResult> results =
    boundedBatchExecutor.execute(chunks, maxConcurrentBatches,
        chunk -> inventoryClient.getBatch(chunk, requestDeadline));

Map<String, Availability> merged = mergeBySku(results);
~~~

`partition`, `boundedBatchExecutor`, and `mergeBySku` are application-level pseudocode, not standard Java APIs. The goal is **bounding concurrency, enforcing deadlines, and defining partial-error merging**.

If all 7 batches fail because Inventory is overloaded, retrying them all simultaneously can worsen the outage. Use timeouts, circuit breakers, retry budgets, and proper fallbacks. For consistency-sensitive transactions, splitting batches may read snapshots from slightly different instants; document that in the contract.

## 20. When to use caching instead of batching?

Batching and caching solve two distinct problems:

- **Batching** reduces requests when many keys are needed **in the same operation**.
- **Caching** reduces requests when **the same keys are read repeatedly over time**.

Example 50-product page:
- Batch-fetch prices and stock for the 50 SKUs.
- Cache slowly changing catalog fields such as names and images by SKU.
- Do not cache final payment status as a trusted transaction result when business rules require live verification.

Combine them cleanly:
1. Read from cache via `multi-get`.
2. Identify missing keys.
3. Batch-fetch only the missed keys from the owning service.
4. Populate cache according to TTL and permission policies.
5. Reconstruct the response in the client's expected order.

Bound key counts and apply **single-flight** when many requests miss the same key together. Caching never bypasses data-read permissions or tenant authorization.

## 21. Many network calls in microservices: do not share databases recklessly

A common temptation is "skip Customer API; let Orders read Customer DB directly for speed." That cuts one RPC short-term but creates **tight coupling**:

- Orders depends directly on Customer's DB schema.
- Customer cannot alter tables, migrate, or scale independently.
- Data access scope and sensitive data exposure widen.
- Queries from Orders can overload Customer's DB.
- Transaction and ownership boundaries blur.

Better alternatives:
- A versioned batch API on Customer.
- A query service / BFF composition layer.
- Event-driven replication / read model with an eventual consistency contract.
- Caching with TTL or invalidation events.
- Re-evaluating service boundaries if they were split too finely around the same business capability—though that is a major architectural decision requiring evidence.

Rule: **network optimization must never erase data ownership and security boundaries.**

## 22. Synchronous vs. asynchronous: choose by when the result is needed

Not every task needs to finish inside one HTTP request.

**Synchronous fits** when the caller needs an immediate decision—such as checking permissions or calculating totals before confirming checkout. Even then, apply deadlines, caching/batching, and dependency error handling.

**Asynchronous fits** work that can finish later:
- Sending emails or exporting reports.
- Generating thumbnails or transcoding media.
- Updating search indexes or projections.
- Syncing analytics data.
- Processing large checkpointed batches.

Example:

~~~text
Client
  |
  | POST /exports
  v
Export API -> persist Job (status=PENDING)
  |
  +--> Queue -> Export Worker -> Object Storage
  |
  v
202 Accepted + jobId

Client
  |
  +--> GET /exports/{jobId}
       or receive callback/notification
~~~

Moving long tasks to background jobs avoids tying up HTTP connections and buffers load via queues. Yet it introduces new concerns: **at-least-once delivery, idempotency, retries, DLQs, job status tracking, result authorization, and handling user cancellations**. Never use async merely to disguise an operation that requires immediate consistency.

## 23. Partial failure in aggregated APIs

Suppose `OrderSummary` needs three sources:

- Orders: required information.
- Payment: required payment status for business decisions.
- Recommendations: optional product suggestions.

If Recommendations fails, the UI can render the order without suggestions. If Orders fails, there is no base record; return an appropriate error. If Payment fails, never guess `PAID` or `NOT_PAID` when actual status is unknown.

An aggregated response can represent partial status explicitly:

~~~json
{
  "order": {
    "orderId": "ord-123",
    "status": "CREATED"
  },
  "payment": {
    "status": "UNAVAILABLE",
    "lastVerifiedAt": null
  },
  "recommendations": [],
  "partial": true,
  "warnings": [
    {
      "component": "payment",
      "code": "DEPENDENCY_TIMEOUT"
    }
  ]
}
~~~

HTTP codes and schemas must follow the application contract. Never return HTTP 200 claiming "full success" while leading the client to think payment was verified. Conversely, not every optional failure should fail the entire read; choose based on criticality.

**Both a multi-item batch and a multi-dependency composition** need a partial-failure plan. Never assume combining requests makes disparate operations an atomic transaction.

## 24. Security in data aggregation: BOLA risk and cross-tenant leaks

A batch endpoint might let a caller submit 100 arbitrary IDs. If the server checks permission only once for the endpoint rather than **per object**, a user can read another customer's data.

Dangerous example:

~~~http
POST /orders:batchGet
{
  "orderIds": [
    "order-my-account",
    "order-other-tenant",
    "order-confidential"
  ]
}
~~~

Required safeguards:
- Authenticate and authorize the calling user/workload.
- Enforce object-level / tenant-level authorization on every ID.
- Avoid error details that leak the existence of sensitive records.
- Cap batch size, response size, and caller rate limits.
- Include tenant and appropriate permission scope in cache keys.
- Control PII/secrets when a BFF aggregates multiple sources.
- Never log full ID lists if sensitive; metrics should use batch-size buckets rather than per-ID labels.
- If a response mixes sources from different points in time, state freshness and access rules per field.

**API aggregation expands the data exposed per response**, so revisit the threat model: does the client truly need every field? Performance optimization is never an excuse to widen read permissions.

## 25. Designing multi-layer limits to prevent bulk endpoint abuse

A bulk API becomes a DoS vector if callers request too many items, too many fields, or flood large batches.

Multi-layer limits:

| Layer | Control | Purpose |
|---|---|---|
| Request | `maxItems`, `maxBytes`, schema validation | Reject oversized payloads |
| Authentication | Principal, tenant, scopes | Allow only valid callers |
| Authorization | Per-object checks | Prevent cross-tenant data leaks |
| Concurrency | Semaphore/bulkhead | Cap concurrent batches |
| Rate | Per-caller/tenant quota | Prevent request amplification |
| DB | `IN` parameter count, query plan, indexes | Prevent heavy queries |
| Cache | TTL, single-flight, size limit | Curb miss storms |
| Output | `maxResponseBytes`, pagination/streaming | Avoid huge buffered responses |
| Timeout | Overall request deadline | Keep workers from blocking long |
| Observability | Batch size, p99, rejected count | Spot abuse and performance decay |

In multi-tenant systems, never let one tenant monopolize backend pools with large batches. Quotas and resource fairness matter just as much as cutting request counts.

## 26. Scenario 1: e-commerce product listing

**Context:** Client shows 40 products per page, each needing name, image, display price, and stock status.

**Poor design:**

~~~text
GET /products?page=1       -> 1 request
40 × GET /product/{id}     -> 40 requests
40 × GET /prices/{id}      -> 40 requests
40 × GET /stocks/{id}      -> 40 requests

Total: 121 client requests
~~~

Better approach:
1. Product list endpoint returns a **summary** containing catalog fields needed for listing.
2. Price Service provides a bounded **batchGet** by product IDs.
3. Inventory Service provides **batch availability** by SKU.
4. BFF merges data; caches images/catalog with suitable TTLs.
5. List uses cursor/pagination and omits price history and unused metadata.
6. Client makes one request per page instead of querying items one by one.
7. Customer/tenant pricing policies and authorization run inside the owning services.
8. Measure internal RPCs, bytes, p95, p99, CPU, cache hit rate, and data freshness.

**Trade-offs:** fewer round-trips, yet the BFF awaits multiple sources; Price may depend on customer segment, and Stock fluctuates rapidly across timestamps. The UI must indicate unconfirmed info if a source fails.

### 26.1. Further optimization with a read model

If product listing traffic is very high and indicative stock status is acceptable, build a `ProductListingProjection` from Catalog, Price, and Inventory events. Checkout must still verify live price, permissions, and inventory per transactional contracts.

Never use stale projection data to automatically deduct inventory or charge customers without authoritative checks.

## 27. Scenario 2: admin orders page with multi-layer fan-out

An operator opens a list of 100 orders. Gateway calls Orders; Orders calls Customer per order; BFF calls Payment per order. Each upper-layer call triggers multiple lower-layer calls, causing amplification.

**Layered solution:**
- Orders returns paginated `OrderSummary` rows via a DB projection.
- Customer exposes batch profile lookups over distinct authorized `customerId`s.
- Payment exposes batch status lookups or an order-payment projection.
- BFF bounds concurrency across sources and avoids N+1 loops.
- Fetch full order details only when the operator opens a specific order.
- Cache slowly changing catalog data, never blindly caching critical payment states.
- Monitor queues, DB connections, and downstream timeouts when 100 operators view the page simultaneously.

**What to measure:** count internal RPCs **per page load**, not just browser requests. Dropping from 301 client requests to 1 while the BFF still makes 300 RPCs may help external networking without fixing server bottlenecks.

## 28. Scenario 3: multi-hop service mesh

Suppose every microservice call traverses sidecar proxies with mTLS and telemetry. One query crosses five sequential services, each calling two other sources.

A service mesh helps with identity, mTLS, routing, and observability, yet **does not eliminate sequential dependencies**. Unnecessary calls still add:
- Extra proxy hops and queueing.
- Extra headers, traces, and telemetry.
- Extra timeout, retry, and circuit-breaker points.
- Multiplied fan-out under concurrent users.

**Never propose disabling mTLS or authentication to save a few milliseconds.** Instead inspect traces, merge repeated lookups, adopt read models/batches, enforce deadlines, and tune transport settings within accepted security boundaries.

If requests hop through multiple gateways due to overly layered routing, streamline the path while preserving required security controls.

## 29. Scenario 4: mobile networks and slow APIs

On cellular networks, RTT varies widely. A screen making 30 sequential calls suffers much more from packet loss, handoffs, and reconnects than a single moderately sized aggregated response.

Practices:
- Screen-tailored BFF: one response with enough data for the initial render.
- Return primary sections first and load secondary sections later if UX allows.
- Cache with appropriate ETags/TTLs; avoid re-downloading immutable data.
- Right-size images for the device and lazy-load them.
- Batch required IDs and optimize pagination.
- Use connection reuse and HTTP/2/HTTP/3 when supported end-to-end.
- Measure **time to useful content** and real-world UX p95, not only internal API latency.

Do not pack every screen into a 20 MB payload; over-fetching costs mobile users data and wait time even when request count is 1.

## 30. Performance testing: comparing before and after under identical workloads

A meaningful benchmark compares:

- Same record counts and realistic data.
- Same warm/cold cache ratio, or clearly reported separate scenarios.
- Same concurrency, network profile, and downstream configuration.
- Both steady rates and burst traffic.
- Payload size and serialization overhead accounted for.
- Dependency errors, timeouts, and retries included.
- Measured query count, RPC count, DB pool waits, and p95/p99.
- Agreed baseline and acceptance thresholds.

Hypothetical experiment table:

| Metric | Before improvement | After batch + BFF | Notes |
|---|---:|---:|---|
| Browser requests/page | 91 | 1 | Fewer client round-trips |
| Internal RPCs/page | 90 | 3 | Reduced fan-out |
| SQL queries/page | 95 | 8 | More efficient bulk DB queries |
| Page p95 | 1,600 ms | 380 ms | Substantial improvement |
| Response size | 70 KB | 115 KB | Larger payload, still reasonable |
| DB p99 latency | 120 ms | 140 ms | Watch added query pressure |
| Partial errors/page | Unclear | Tracked separately | Clearer observability |

These numbers are illustrative, not real guarantees. If batching improves p50 while spiking DB p99 or triggering rate-limit rejections, tune batch size and concurrency caps.

### 30.1. Separate cold and warm cache tests

Comparing a 100% warm post-optimization run against a cold baseline is unfair. Test at least:
- Cold cache with diverse data.
- Warm cache with repeated keys.
- Cache invalidation and TTL-expiry stampedes.
- Slow or failing dependencies.
- Peak concurrency within production limits.

Monitor BFF CPU/RAM/GC because aggregating responses can raise memory allocation.

## 31. Unit, contract, and integration tests for batch APIs

### 31.1. Unit tests

- Empty, null, duplicate, invalid keys, and exceeding `maxItems`.
- Deduplication without losing item counts needed by the UI.
- Out-of-order backend responses mapped back correctly.
- Missing keys never interpreted as quantity `0`.
- Pricing/currency rules remain identical in bulk mode.
- Timeouts and fallbacks never fabricate fake "success" states.
- Per-item errors represented consistently.
- Per-object authorization enforced by user/tenant.

### 31.2. Contract tests

- Old and new APIs preserve semantics on the same fixtures.
- `status`, `currency`, and `amountMinor` keep identical meanings.
- Endpoint names, JSON schemas, error codes, `maxItems`, and ordering documented.
- Legacy clients still parse formats per support policy.
- Batch responses never expose data that single-item APIs denied.
- Multi-source aggregations accurately describe consistency/staleness.

### 31.3. Integration tests

- Exercise real serializers, HTTP clients, auth, databases, and realistic/mocked services.
- Send batches of 1, 10, 100, and 101 items to verify bounds.
- Use N-item fixtures and assert actual SQL/RPC counts do not scale linearly unexpectedly.
- Test single-item failures, total downstream failures, timeouts, retries, and circuit breakers.
- Verify tenant A requesting tenant B's IDs is properly blocked.
- Mutate data mid-request to evaluate consistency behavior.
- Measure body size, memory, GC, and serialization time near limits.

If a new endpoint returns correct JSON while still looping over `getOne` internally, JSON-only tests miss it; **count calls and queries** as a non-functional assertion.

## 32. Reliability testing under load

Reducing calls is part of resilient design. Test:
1. A dependency running 10× slower than normal.
2. An unresponsive dependency hitting timeouts.
3. A dependency returning bursts of 429/503 errors.
4. High concurrent BFF requests pushing total concurrency near max.
5. Flushed or unreachable cache clusters.
6. Finite DB connection pools while scaling app replicas.
7. Payloads exceeding `maxBatchItems` or `maxResponseBytes`.
8. Clients canceling mid-flight across parallel branches.
9. Aggregated endpoints combining multiple schema versions.
10. Rolling deployments mixing old and new clients and servers.

**Expectation:** controlled overload rejection, no turning one request into hundreds of retries, no indefinite connection holds, and no misreported business outcomes.

For optional reads, graceful degradation is acceptable. For financial or inventory writes, failures must be explicit with idempotency and reconciliation.

## 33. Rollout: replacing chatty APIs with batches without breaking old clients

A typical migration path:

### Phase 1 — Measure and lock contracts

- Measure request/RPC/query counts, latency, and load.
- Identify exact fields needed per use case.
- Document old and new API contracts, `maxItems`, partial errors, auth, and staleness.
- Audit which clients still depend on single-item endpoints.

### Phase 2 — Add batch APIs to data-owning services

- Keep legacy endpoints active during migration.
- Implement genuine bulk queries in DB/cache.
- Add item/byte caps and per-item authorization.
- Test positive/negative cases and performance.

### Phase 3 — Migrate BFF or clients by cohort

- Pick a small page/tenant cohort and measure against baseline.
- Release batch-enabled client/BFF while keeping rollback paths.
- Bound concurrency and retry budgets for dependencies.
- Monitor p95/p99, query counts, payload bytes, DB pools, and partial errors.

### Phase 4 — Expand and roll back if needed

- Ramp traffic while guardrails hold.
- If DB p99 degrades or business errors rise, halt rollout and shift traffic back.
- Never remove legacy endpoints while un-upgraded clients or unverified flows remain.

### Phase 5 — Planned legacy retirement

- Publish deprecation policy and end-of-support dates.
- Monitor real traffic still hitting legacy endpoints.
- Clean up client code and tests off chatty endpoints.
- Retain performance metrics as long-term proof of improvement.

Never treat a batch response as an atomic transaction if its items come from independent systems. If contracts change semantics, provide versioning or a clear migration plan.

## 34. Decision matrix: which solution to choose?

| Symptom | First approach to try | Key trade-off |
|---|---|---|
| N × `GET` on same resource | `BatchGet` / `multi-get` | Size limits and per-item errors |
| 50 RPCs to render one screen | BFF / API composition | Fan-out shifts to the BFF |
| N+1 SQL inside one API | Projection / batch DB query | Query plans, join explosion |
| Many screens need the same joined data | Materialized read model | Eventual consistency and rebuilds |
| Same key read repeatedly | Cache with TTL/invalidation | Staleness and cache stampede |
| Many independent sequential branches | Bounded parallelism | Downstream concurrency, tail latency |
| Many tiny HTTP requests | Keep-alive / HTTP/2 / gRPC | Does not fix logical N+1 |
| Overly large lists | Pagination / streaming | Multiple controlled fetches |
| Exporting millions of records | Async job + object storage | Job lifecycle, auth, retries |
| Payload larger than needed | Summary DTO / field selection | More views/schemas to maintain |
| Slow optional dependency | Fallback, cache, deadline | Completeness / freshness of response |
| Screens aggregate sensitive cross-service data | BFF + per-object authz | Higher security burden at aggregator |

A system often combines multiple measures; **no optimization technique replaces mapping the critical path and data boundaries**.

## 35. Common mistakes analysis

| Mistake | Consequence | Fix |
|---|---|---|
| Merging everything into one giant endpoint | Huge responses, hard to cache, over-exposed data | Use-case DTOs, field selection, pagination |
| Only reducing browser requests | BFF still performs N+1 internally | Count internal RPCs and SQL queries |
| Running all N calls concurrently | Downstream overload and higher p99 | Batching and bounded concurrency |
| Treating HTTP/2 as a cure for N+1 | Logical fan-out remains | Redesign API granularity |
| Batch endpoint looping `getOne` internally | Zero backend load reduction | True bulk DB/cache queries |
| Unbounded batch sizes | DoS via giant bodies and queries | `maxItems`, bytes, deadlines, quotas |
| Caching by ID without tenant scope | Cross-user data leaks | Scope keys and access checks |
| Merging data without marking partial errors | Clients assume everything is reliable | Component- or item-level status |
| Retrying at multiple layers | Request amplification | Retry budgets, backoff, clear ownership |
| Ignoring serializers and response sizes | Higher GC, CPU, network cost | Measure bytes, RSS, p99 |
| Non-idempotent bulk writes | Retries duplicate changes | Idempotency keys, per-item results |
| Reading another service's DB directly | Tight coupling and over-broad access | API contracts / read models |
| Using materialized views as live transactional sources | Errors from eventual consistency | Verify at owning service on commit |
| Skipping SQL N+1 checks | Single endpoint stays slow | Query-count tests and tracing |
| Mishandling missing/unauthorized items | Wrong calculations or object enumeration | Distinct result statuses |
| Benchmarking only warm caches | Overly optimistic numbers | Cold/warm/failure scenarios |
| No rollback plan for new APIs | Hard-to-recover prod regressions | Progressive rollout, keep old path temporarily |

## 36. Practice exercises

**Exercise A — Spot N+1:** A page displays 60 orders. `/orders` returns the list; the client calls `/payments/order/{id}` and `/customers/{id}` per order. Compute total client requests, sketch the sequential critical path, and propose batch APIs plus a reasonable summary response.

**Exercise B — Batch design:** Inventory API accepts up to 100 SKUs. Define JSON request/response formats and semantics for missing SKUs, forbidden SKUs, DB errors, and duplicate inputs. State what happens if a caller sends 101 SKUs.

**Exercise C — Idempotency:** A bulk endpoint updates 50 products; 45 succeed, 5 time out. The caller retries the full batch. Design idempotency keys, state persistence, per-item responses, and duplicate prevention.

**Exercise D — Fan-out:** A BFF has 8 dependencies, each with ~80 ms p95. Explain why parallel calls can beat sequential calls yet worsen tail latency and downstream concurrency; choose deadlines and bulkheads.

**Exercise E — GraphQL:** A query fetches 100 articles and each article's author. Design an author-batching DataLoader with per-request caching, result mapping, tenant authorization, and complexity limits.

**Exercise F — CQRS:** An admin page aggregates Order, Payment, and Delivery at 10,000 reads/min and tolerates a few seconds of lag. Design the projection, event versioning, idempotency, replay, and lag monitoring. Specify which actions must still query the source directly.

**Exercise G — Caching:** A `ProductSummary` cache entry just expired as 2,000 users open the page. Identify stampede risks and propose appropriate single-flight, TTL jitter, concurrency caps, and stale-while-revalidate.

**Exercise H — Mobile network:** Compare 20 small requests against one 3 MB aggregated response over high-RTT cellular networks. Analyze over-fetching and propose screen-tailored APIs, lazy loading, and conditional compression.

**Exercise I — Measurement:** Define traces, metrics, and before/after benchmarks for an N+1 fix. Which metrics prove fewer internal RPCs, which verify the DB is unchoked, and which reflect user experience?

**Exercise J — Rollout:** Design the migration from 30 × `GET /inventory/{sku}` to `POST /availability:batchGet`. Cover feature flags, canarying, guardrails, rollback, deprecation, and contract tests while legacy clients remain.

## 37. Project implementation checklist

When an API exhibits high latency or excessive network chatter, follow this sequence:

1. **Clarify the real use case:** what data does the screen/task need, and how fresh must it be?
2. **Measure the request graph:** external requests, internal RPCs, SQL query count, bytes, and critical path.
3. **Locate N+1:** repeated calls per element across HTTP, RPC, resolvers, or ORM.
4. **Strip unneeded data:** summary DTOs, field selection, and pagination.
5. **Batch independent lookups:** define `maxItems`, per-item errors, auth, and ordering.
6. **Choose composition vs. read model:** based on traffic, consistency needs, and data ownership.
7. **Bound concurrency:** deadlines, pools, semaphores, backpressure, and retry budgets.
8. **Apply contract-driven caching:** keys, tenant scope, TTL, invalidation, and failure behavior.
9. **Test edge/error cases:** missing data, partials, duplicates, overload, cache misses, downstream timeouts.
10. **Roll out with observability:** compare under identical workloads across p95/p99, errors, DB saturation, and cost.
11. **Preserve rollback paths:** keep legacy clients/APIs or adapters working during transition.
12. **Retire old design:** deprecate only after proving zero active usage and unchanged correctness.

## 38. Key takeaways

- **Every request has a cost**, even over reused HTTP/TLS connections; sequential calls compound latency on the critical path.
- **N+1 occurs in HTTP/RPC as well as databases and GraphQL resolvers.** Measure requests, RPCs, and query counts rather than inspecting only external endpoints.
- **`BatchGet` and bulk queries** cut round-trips for same-type lookups; require `maxItems`, validation, per-key outcomes, authorization, and resource caps.
- **BFF / API composition** reduces client chattiness, yet must avoid pushing N+1 server-side or creating uncontrolled fan-out.
- **Materialized read models / CQRS** fit repetitive aggregated reads when eventual consistency and reconciliation are acceptable.
- **Parallelism cuts waterfalls, not call counts;** wide fan-out can worsen p99 and overload downstreams.
- **Caching, field selection, pagination, and compression** target different causes; cutting request counts must not inflate payloads or expose dangerous stale data.
- **Timeouts, retry budgets, idempotency, and partial failures** govern safety when aggregated or batch APIs fail.
- **Preserve data ownership and object-level authorization** when combining multiple sources or IDs.
- **Claim improvement only after identical-workload benchmarks** tracking latency, errors, bytes, RPC/SQL counts, saturation, and user experience.

Good API design is neither one endpoint for everything nor one endpoint per field. It is designing **each network exchange to serve a clear need, transfer the right amount of data, enforce load bounds, and uphold contracts as the system grows**. Once you measure fan-out and pick proper boundaries, the system both responds faster and reduces pressure and blast radius on downstream services.
