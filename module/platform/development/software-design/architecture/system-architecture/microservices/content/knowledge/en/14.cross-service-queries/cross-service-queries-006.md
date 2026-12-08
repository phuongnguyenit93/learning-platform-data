# Pagination, Sorting, and Filtering Across Multiple Data Sources in Microservices

## Learning Objectives

In a Microservices architecture, business data is often managed across multiple bounded contexts: Order owns orders, Payment owns payment status, Customer owns buyer profiles, and Catalog owns products. Yet an admin screen may ask for all **paid** orders from customers in a specific segment, containing products in the Electronics category, sorted descending by payment timestamp and paginated 20 items at a time.

The challenge is not merely calling a few APIs and stitching JSON together. **Pagination, sorting, and filtering define a single logical result set with a global total order.** When filter/sort fields belong to different services, fetching a local page from each source usually fails to yield a valid global page. You must decide query ownership, join strategy, consistency, cursors, authorization, cost, and data limits.

After this lesson, learners can:

1. Distinguish single-source pagination from multi-source pagination.
2. Explain why "fetch page N from each service, then merge" or "fetch 20 Orders then filter Payment" is usually wrong.
3. Design total orders with a **unique tie-breaker** and distinguish offset from keyset/cursor pagination.
4. Apply filter pushdown, batch enrichment, live fan-out, sorted-stream merge, and materialized read models semantically.
5. Understand why multi-source cursors require **per-source consumed positions**, never skipping fetched-but-unconsumed items.
6. Analyze consistency levels: live best-effort, snapshot, event-driven projection, and read-your-writes.
7. Design API contracts with filter/sort whitelists, opaque cursors, page size, `hasNext`, count semantics, errors, and freshness metadata.
8. Handle access control, multi-tenant data, partial failures, retries, and timeouts in cross-service queries.
9. Measure cost/SLOs and test for zero duplicates/skips on static datasets; document limits under concurrent changes.
10. Write an ADR selecting an appropriate solution without turning the query layer into a shared database for all domains.

**Scope:** This lesson belongs to **Cross-Service Queries** under Software Design / System Architecture / Microservices. Order–Payment–Customer–Catalog examples illustrate how a read API satisfies query requirements; they do not imply services share write permissions or databases.

## 1. A Seemingly Simple Requirement That Is Not Simple

An "Order List" screen specifies:

- `tenantId` derived from the authenticated identity;
- `createdAt` within a date range;
- `orderStatus=CONFIRMED`;
- `paymentStatus=PAID`;
- `customerSegment=LOYAL`;
- `productCategory=ELECTRONICS`;
- `sort=-paidAt,orderId`;
- `limit=20` with `nextCursor`;
- optionally displays customer name, total amount, and item count.

Data sources:

| Source | Owner | Illustrative Fields |
|---|---|---|
| Order | Order Service | `orderId`, `tenantId`, `customerId`, `createdAt`, `orderStatus`, `totalAmount` |
| Payment | Payment Service | `paymentId`, `orderId`, `status`, `paidAt`, `refundedAt` |
| Customer | Customer Service | `customerId`, `displayName`, `customerSegment` |
| Catalog | Catalog Service | `productId`, `category`, `productName` |
| Order lines | Order or related aggregate | `orderId`, `productId`, `quantity` |
| Query projection | Read service if present | Aggregated/indexed fields serving search |

A common erroneous implementation:

~~~text
1. GET Order?page=1&size=20
2. Take 20 orderIds
3. Ask Payment which orders are PAID
4. Ask Customer which customers are LOYAL
5. Ask Catalog which products belong to ELECTRONICS
6. Filter, sort, and return remaining 3 items
~~~

If only 3 of the first 20 Orders match while 100 matching orders sit on unread Order pages, returning 3 items is **not a valid first page** of the global query. Moreover, sorting by `paidAt` after reading only 20 orders fails to find the 20 orders with the latest `paidAt` across the whole dataset.

### 1.1. Exact Semantics of a Page

Formally:

~~~text
D = set of entities the caller is authorized to read

F = normalized filter predicates over required attributes
K = total order with a unique tie-breaker

Filtered = {x ∈ D | F(x) holds}
Sorted = sort(Filtered, K)
Page = contiguous slice of Sorted per valid cursor/offset
~~~

This is a **logical model**; it does not mandate storing everything in one DB. However, the implementation architecture must ensure returned items honor filters, ordering, and cursors within the published consistency level.

### 1.2. No Automatic Global JOIN

In a monolith sharing one database, you can use `JOIN`, `WHERE`, `ORDER BY`, and `LIMIT`. When each service owns its own database, never silently assume a shared transaction snapshot or global index. A query aggregator may call APIs, subscribe to events, or maintain a projection, but must decide who owns **global membership, global sorting, and page continuity**.

## 2. Distinguishing Three Tasks: Filtering, Sorting, Pagination

**Filtering:** Determines which entities belong in the result set—for example, only Orders whose Payment is `PAID`, not merely Orders with any payment attempt.

**Sorting:** Defines the ordering relation across all matching entities—for instance, `paidAt DESC, orderId ASC`. If `paidAt` lives in Payment and Order lacks it, Order cannot sort globally on its own.

**Pagination:** Selects a contiguous slice of the filtered and sorted results. A page is meaningful only once filtering and sorting are established.

Logical sequence:

~~~text
Identify authorized universe
      ↓
Join/derive fields needed by predicates
      ↓
Apply all required filters
      ↓
Establish total order
      ↓
Select page or continuation
      ↓
Optionally enrich display-only fields
      ↓
Return response and cursor
~~~

Optimizations can push steps down to individual sources or precompute indexes without **changing semantics**. Display-only fields can be enriched after pagination; fields governing filtering or sorting cannot simply be tacked on after choosing the page.

## 3. Offset Pagination Within a Single Source

Example Order query where `createdAt` belongs to Order:

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'CONFIRMED'
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 40;
~~~

### Advantages

- Easy to implement and explain: page 1, page 2, page 3.
- Supports jumping to an arbitrary page number.
- Works well for small/relatively static datasets where indexed queries meet SLOs.

### Limitations

- Deep offsets grow expensive as the DB scans/skips many rows.
- Inserts at the top or prior deletions cause subsequent offset pages to duplicate or skip items.
- `OFFSET 40` on Order differs completely from `OFFSET 40` on Order joined with Payment.
- Across multiple sources, summing local offsets does not yield a global position.

For example, after page 1 returns Orders 1–20, a new Order is inserted at the front. Page 2 (`OFFSET 20`) starts at old Order 20—duplicating an item. That is inherent to relative positioning on mutating sets, not merely a coding mistake.

## 4. Keyset/Seek Pagination

Instead of skipping a fixed row count, seek from the previous page's final key:

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'CONFIRMED'
  AND (
       created_at < :last_created_at
       OR (created_at = :last_created_at
           AND order_id < :last_order_id)
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

This example uses both `createdAt` and `orderId` in `DESC` order. That is a **keyset cursor**: the next page holds records following the marked position in the total order.

### Advantages

- Generally ideal for infinite scroll and large datasets with matching indexes.
- New inserts ahead of the cursor rarely shift already-viewed positions.
- Avoids scanning from the start to skip deep offsets.
- Cursors act as continuation tokens capable of carrying metadata and snapshot context.

### Limitations

- Difficult to jump directly to page 500 without precomputed anchors.
- If a record's sort key mutates, the item can cross the cursor, causing duplicates/skips in live views.
- Does not guarantee an immutable snapshot by itself.
- Cursors must encode enough context to reconstruct exact filters, sort, tenant scope, and contract version.

### 4.1. Total Order Must Be Strict and Unique

~~~sql
ORDER BY created_at DESC
~~~

is insufficient when multiple orders share the same `createdAt`. Databases can permute tied rows across queries. Include a tie-breaker:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

Across multiple sources that may have colliding local IDs, use:

~~~text
GlobalSortKey = (
    createdAt DESC,
    sourceId ASC,
    entityId ASC
)
~~~

Comparators must specify `NULLS FIRST`/`LAST`, timezone, collation, case/accent rules, and data types. Timestamps recorded on different hosts do not automatically establish absolute causal order across events.

## 5. Why Paginating Each Source Then Merging Fails

Suppose two sources return records descending:

~~~text
Source A:
A1 (12:00)
A2 (11:58)
A3 (11:55)
A4 (11:30)

Source B:
B1 (11:59)
B2 (11:57)
B3 (11:56)
B4 (11:20)

Global:
A1, B1, A2, B2, B3, A3, A4, B4
~~~

With `pageSize=3`:

- Correct Page 1: `A1, B1, A2`.
- Correct Page 2: `B2, B3, A3`.

Fetching `page=2,size=3` from both A and B yields `A4` and `B4`, skipping the entire start of true Page 2.

### 5.1. Even Over-Fetching Has Limits

Fetching 30 or 100 items from each source provides more candidates. Yet "fetch 5x page size" is only a heuristic:

- One source may contain thousands of items newer than another source.
- Filters can reject 99.9% of candidates.
- Some items may fail authorization and get dropped.
- The sort key may not even live in the paginated source.
- Duplicate entities across sources must be deduplicated.
- For deep pages, the number of candidates to inspect lacks a tight upper bound.

Over-fetching reduces round-trips but does not prove pagination correctness across arbitrary queries.

## 6. Global Sorting: Choose Where Sufficient Data Lives

### 6.1. Sort Owned by the Primary Domain

If the API sorts Orders by `Order.createdAt`, Order can filter and paginate accurately on its own fields; the Query API then enriches customer names and payment statuses **strictly for display**.

~~~mermaid
sequenceDiagram
    participant U as UI
    participant Q as Query API
    participant O as Order
    participant P as Payment
    participant C as Customer
    U->>Q: List Orders by createdAt
    Q->>O: Filter + keyset pagination
    O-->>Q: 20 Orders + cursor
    par Parallel enrichment
        Q->>P: Batch payment statuses
        P-->>Q: Payment statuses
    and
        Q->>C: Batch customer names
        C-->>Q: Customer names
    end
    Q-->>U: 20 Orders in original order
~~~

**Condition:** Payment status and customer name must not affect query membership or ordering. If you need `paymentStatus=PAID` filtering or sorting by `customerName`, a different design is required.

### 6.2. Sort Owned by Payment

If the client requests `sort=-paidAt`, Order Service cannot fetch the top 20 by `paidAt` unless that field is synced/indexed under contract. Options:

- Use Payment as the driving source, fetching `orderId`s ordered by `paidAt` and joining Order; still must enforce Order filters and permissions.
- Build a read model containing `paidAt` and required order fields.
- Run a request-time distributed join/materialization, usually costly and hard to keep within SLOs.
- Restrict the sort feature until proper architectural support exists.

### 6.3. Sorting by Computed Values

For example, sorting by `netRevenue = capturedPayments - refunds`. The definition of `netRevenue` may belong to Reporting/Finance. To find the global top N, compute it across **all eligible candidates** or maintain an index/materialization. Computing `netRevenue` on only 20 pre-fetched items yields the wrong top N.

### 6.4. Sorting Monetary Values

Sorting `totalAmount` across currencies requires conversion rules or currency filters. Never compare 100 VND and 100 USD as raw numbers. Define amount, currency, FX rate semantics, and effective rate timestamp.

### 6.5. Stable Sorting Across Versions

Changing collation, timezone rules, or field derivation during deployments can invalidate cursors from older schemas. Version cursors and handle index/schema generations explicitly.

## 7. Filter Pushdown and Cross-Source Queries

**Filter pushdown** pushes predicates down to sources capable of evaluating them via indexes rather than pulling all rows up to the aggregator to filter.

For predicates owned by Order:

~~~text
tenantId = T-5
createdAt >= 2026-11-01
status = CONFIRMED
~~~

let Order filter inside its database. Benefits include fewer bytes transferred, less aggregator memory, lower fan-out, and index usage.

However, for:

~~~text
Order.status = CONFIRMED
AND Payment.status = PAID
AND Customer.segment = LOYAL
AND Catalog.category = ELECTRONICS
~~~

no single service holds every field. Sub-predicates can be pushed down individually, while one place must determine final membership.

### 7.1. Driving Source

If `Payment.status=PAID` is very selective, starting from Payment's `orderId`s can be efficient. If the Order date range matches 30 records while Payment holds millions, starting with Order makes more sense. The choice depends on selectivity, cardinality, indexes, network cost, permissions, and query frequency.

Never pick a driving source purely by service name or static guesses: per-tenant data distributions vary dramatically.

### 7.2. Cross-Service Filtering Suffers Without Snapshots

Order is read at T1 and Payment at T2. An order may change state between T1 and T2. Without cross-domain snapshot coordination, the query layer constructs a mixed-time view.

For dashboards, mixed-time/best-effort views may be fine. For audit reports requiring consistent snapshots, materialization, checkpoints, or stronger coordination may be required.

### 7.3. When Should Filtering Happen?

- **Before pagination:** Any field deciding whether an item belongs in the result set.
- **Before or during sorting:** Any field governing result order.
- **After pagination:** Only display-only enrichment fields that affect neither membership nor order.

Security constraints define the authorized universe and must never be treated lightly as post-pagination display filters.

## 8. Three Architectural Options

### A. Owner Pagination + Display-Only Enrichment

Order filters, sorts, and issues cursors; Query API calls Payment/Customer to enrich display fields.

**Fits when:**

- Filters and sorts belong to Order.
- Items per page are bounded.
- Enrichment provides batch APIs or valid caches.
- Display-only source failures have partial-display contracts.

**Fails when:** Payment, Customer, or Catalog determines filtering or sorting. Post-filtering after owner pagination corrupts membership.

### B. Live Fan-Out and Sorted-Stream Merge

Query API calls multiple sources; each returns a stream sorted by **the same comparator** with local cursors. Query API merges into global order.

**Fits when:**

- Sources partition/shard the same entity type by region or shard;
- Every source shares a compatible sort key;
- Source count is bounded;
- Query volume and dataset size tolerate fan-out;
- Contracts define failure and freshness semantics.

**Struggles when:**

- Sort keys differ across sources;
- Cross-domain filters require multi-way joins;
- Deep pagination is needed;
- Too many sources/cursor states exist;
- Concurrent mutations occur across instances.

### C. Materialized Read Model / Search Index

Domains emit events or changes via formal contracts; a Projection Builder maintains documents/rows holding searchable fields. The API queries one index supporting global filtering, sorting, and pagination.

**Fits when:**

- Filters/sorts span multiple bounded contexts;
- Full-text search, facets, and aggregate counts are needed;
- Query volume is high;
- Predictable latency is required;
- A team can operate projections and replays;
- Eventual consistency fits the read path.

**Trade-offs:** Read model lags sources, must handle duplicate/out-of-order events, index rebuilds, schema evolution, access control, and retention.

### Comparison Table

| Criterion | Owner + Enrichment | Live Merge | Read Model |
|---|---|---|---|
| Single-owner filter/sort | Excellent | Possible but overkill | Good if already present |
| Multi-domain filtering | Insufficient via enrichment | Can be expensive | Usually suitable |
| K-way merge of uniform schemas | Not required | Suitable | Suitable |
| Query latency | Usually good if batched | Depends on multiple sources | Optimized via indexes |
| Freshness | Near source | Sources read at differing times | Eventual, needs lag metadata |
| Operational cost | Lower | Complex query logic | Needs pipeline/index |
| Partial failure | Enrichment can be optional | Can affect global page | Queries still run if producer fails |
| Global cursor | Managed by owner | Needs per-source state | Managed by index |
| Reporting/export | Limited | Can be costly | Suitable or via snapshot job |
| Security | Owner auth + Query layer | All sources enforce policy | Index ACL/cache must be sound |

## 9. K-Way Merge on Sorted Streams

Suppose A, B, and C each serve entities under the same global sort key:

~~~text
A: A1(100), A2(97), A3(91)
B: B1(99),  B2(98), B3(90)
C: C1(101), C2(96), C3(95)
~~~

Global order:

~~~text
C1(101), A1(100), B1(99), B2(98),
A2(97), C2(96), C3(95), A3(91), B3(90)
~~~

With `pageSize=4`, page 1 is `C1, A1, B1, B2`. Page 2 must start with `A2, C2, C3, A3`.

### 9.1. Conceptual Algorithm

1. Fetch candidate head from each source using that source's cursor.
2. Push heads into a priority queue ordered by the **global comparator**.
3. Pop the globally leading candidate.
4. Apply any remaining predicates/ACLs and deduplicate at the entity grain if needed.
5. Mark the candidate **consumed** in its source's progress state.
6. Load the next candidate from that source.
7. Repeat until `pageSize` valid items are collected or all sources are exhausted.
8. Build a cursor recording per-source consumed positions and state for unconsumed candidates.

CPU complexity for k-way merge on sorted streams is roughly `O(n log k)` for `n` inspected elements and `k` sources. Actual latency depends on network hops, batch sizes, errors, filtering selectivity, deduplication, and timeouts.

### 9.2. Critical Bug: Fetched Is Not Consumed

Suppose the system fetches 3 items per source (9 total) yet emits only 4. If `nextCursor` records the **end of the fetched batch** in A/B/C, un-emitted items `A2, A3, C2, C3` vanish from subsequent pages.

Correct approaches:

- Store `lastConsumedPosition` per source; the next request re-fetches from what was actually consumed.
- Or store a buffer of fetched-but-unconsumed candidates in server-side cursor state alongside next positions and a TTL.
- If a candidate is rejected by filters or dedup, advance its consumed state explicitly to avoid infinite loops.

**Never mark uninspected candidates as consumed merely because they arrived in an HTTP batch.**

### 9.3. Compatible Comparators Are Mandatory

One source sorted by `createdAt`, another by `paidAt`, and a third by `displayName` cannot merge heads into a meaningful global order without recomputing keys. Each stream must sort by **the same total order**, or results must be materialized and re-sorted on shared criteria.

### 9.4. Proving `hasNext`

With a simple source, fetching `pageSize + 1` reveals whether more items remain. With cross-service filtering, the raw `(pageSize + 1)`-th item may fail filters. To return accurate `hasNext=true/false`, the query must locate at least one **next valid item** or prove all sources are exhausted per semantics.

If the deadline expires before determining this, return an error/partial/unknown contract—never default to `false` merely because an upstream timed out.

## 10. Multi-Source Cursors

A single-source cursor may hold just the last sort key. A cross-source cursor may need:

~~~json
{
  "version": 2,
  "queryFingerprint": "hash-of-normalized-filters-and-sort",
  "subjectScope": "tenant-T5",
  "sort": ["createdAt:desc", "sourceId:asc", "entityId:asc"],
  "sourcePositions": {
    "region-a": {"lastConsumed": ["2026-11-11T10:00:00Z", "region-a", "A-10"]},
    "region-b": {"lastConsumed": ["2026-11-11T09:59:00Z", "region-b", "B-21"]}
  },
  "snapshotRef": "optional-snapshot-id",
  "expiresAt": "2026-11-11T10:30:00Z"
}
~~~

This illustrates logical structure only. Public cursors should be **opaque tokens** with integrity protection (e.g., server signatures) so clients cannot tamper with positions. If carrying sensitive state, encrypt them or keep state server-side behind an opaque ID.

### 10.1. Essential Constraints

- Bind cursors to normalized filters, sort, tenant/identity scope, and version.
- When filters or sort change, restart from page 1 or reject the stale cursor.
- Enforce a cursor TTL; return a clear contract error upon expiration.
- Signed cursors do not replace current authentication/authorization checks.
- Validate index generation or snapshot IDs across rollouts and rebuilds.
- Across multiple sources, accurately preserve consumed positions and buffered candidates.
- Bound cursor size: never stuff thousands of documents into HTTP headers or query strings.

### 10.2. Stateful vs. Stateless Cursors

**Stateless:** Token carries signed/encrypted positions and metadata. No external store dependency, though tokens can grow large.

**Stateful:** Server persists source positions, snapshot handles, and pending buffers under an opaque session ID. Smaller tokens, but requires durable storage/cache, TTLs, cleanup, HA, and session-loss handling.

If cursor state is lost, never pretend to continue accurately. Return `CURSOR_EXPIRED` or an appropriate error prompting the client to restart the query.

### 10.3. Cursors Do Not Grant Authorization

A valid pagination token only encodes query position and criteria. If an employee loses permission to view Customer or switches tenants between pages, the next query must re-check permissions. Never treat an old cursor as a perpetual capability token.

## 11. Concurrent Writes and Cross-Page Consistency

Data mutates continuously:

- A new Order is inserted at the top;
- An Order is canceled or deleted;
- Payment transitions from `PENDING` to `PAID`;
- Customer changes segment;
- Product changes category;
- An event reaches the projection late.

### 11.1. Live Best-Effort Pagination

Each page reads data at request time. Keyset cursors mitigate offset shifts from preceding inserts, yet cannot guarantee every item appears exactly once when **sort keys or membership mutate**.

Suited for live feeds/dashboards tolerating dynamic updates; UIs can offer refresh buttons and indicate live-changing data.

### 11.2. Snapshot Pagination

Page 1 establishes a point-in-time view; later pages reference the same snapshot within its validity window. This stabilizes results **while the snapshot remains valid**, at the cost of retention, session state, or transaction/index snapshots.

Never label an ordinary keyset cursor a "snapshot" unless underlying infrastructure actually holds a snapshot.

### 11.3. Cross-Service Snapshots Are Harder

An Order snapshot does not freeze Payment or Customer. Reading Order at 10:00:01 and Payment at 10:00:03 creates a mixed-time view. Achieving a cross-domain consistent snapshot requires synchronizing versions/checkpoints or materializing at a valid milestone.

Most dashboards do not require distributed strong snapshots; an **eventually consistent read model with freshness metadata** often suffices, provided guarantees are stated honestly.

### 11.4. Stable Exports

When users need an audit listing or multi-million-row export, provide an **async report job**:

~~~text
POST /reports/orders-export → 202 Accepted + jobId
Worker materializes query result at documented asOf
GET /reports/{id}/status
Download immutable export artifact when complete
~~~

An export snapshot achieves internal consistency more easily than deep interactive pagination across live-mutating sources, though freshness remains bounded by source updates.

### 11.5. Read-Your-Writes

If a user just created Order O-101 and the list index lags, the UI can display the command result or fetch O-101 directly from the Order owner. Never assume the index has updated; never use a stale list to authorize Refunds or Payments.

## 12. Materialized Read Models and CQRS

A query read model may hold:

~~~text
OrderSearchDocument:
    tenantId
    orderId
    customerId
    customerName
    customerSegment
    orderStatus
    createdAt
    paymentStatus
    paidAt
    productCategories[]
    totalAmount
    currency
    projectionVersion
    indexedAt
~~~

### 12.1. Update Flow

~~~mermaid
sequenceDiagram
    participant O as Order
    participant P as Payment
    participant C as Customer
    participant K as Catalog
    participant B as Event Bus
    participant X as Projection Builder
    participant R as Read Index
    O->>B: OrderCreated
    P->>B: PaymentAuthorized
    C->>B: CustomerSegmentChanged
    K->>B: ProductCategoryChanged
    B->>X: Deliver events
    X->>X: Dedup, order/version checks, join policy
    X->>R: Upsert document
~~~

The read model is a query-serving copy; **it does not replace the sources of truth** in Order, Payment, Customer, and Catalog.

### 12.2. Out-of-Order Events

`PaymentAuthorized` may arrive before `OrderCreated` due to lag or retries. Projections need policies:

- Create a partial document and enrich later?
- Park the event as pending until the Order arrives?
- Reconcile against source APIs?
- Use aggregate versions to reject stale events?
- Flag missing data and monitor stuck projections?

**Receiving an event does not mean every field is populated for search.** If the index lacks Payment status, define whether filtering `PAID` treats it as false, unknown, or pending. That belongs in the contract.

### 12.3. Historical vs. Current Attributes

A customer upgrades from `NEW` to `LOYAL`. In historical order lists, does filtering by segment mean:

- The customer's **current** segment?
- The segment **at order placement time**?

Likewise, product categories can change after an order is placed. A search index must define whether to backfill affected Orders or preserve point-in-time snapshots, rather than copying fields without semantics.

### 12.4. CQRS Does Not Mandate Event Sourcing

CQRS separates read models from write models when their shapes diverge. Event-updated projections are one implementation choice. Event sourcing stores the event stream as the aggregate's source of truth—a deeper storage choice not required for query indexes.

### 12.5. Backfill and Rebuild

When search schemas evolve, plan how to:

- Rebuild from valid source data or event history;
- Execute idempotent upserts;
- Track index versions/generations;
- Monitor backlogs and projection lag;
- Prevent replays from regressing state to older versions;
- Reconcile counts/checksums where appropriate;
- Swap aliases/index generations smoothly;
- Handle cursors bound to older index generations;
- Honor deletions and privacy retention.

## 13. Full-Text Search, Facets, and Relevance Sorting

When searching customer/product names, categories, statuses, and facets, a search engine or properly indexed RDBMS enables filtering, sorting, and pagination across an aggregated dataset.

### 13.1. Relevance Scores

Sorting by search relevance differs from sorting by `createdAt`. Scores shift as indexes update, term statistics change, or documents are added/removed. Deep pagination requires snapshots/PIT and unique tie-breakers if supported. Never assume relevance scores are immutable keys.

### 13.2. Deep Pagination

Many search engines restrict or penalize deep `OFFSET`/`from+size`. Use `search_after`/cursors with point-in-time contexts where supported. Large exports belong in async jobs rather than users paging through hundreds of thousands of UI pages.

### 13.3. Facet Counts

Counts by category/`paymentStatus`/region must apply the exact same tenant and ACL filters as returned items. Never leak record counts from other tenants through facets. State clearly whether counts are exact, approximate, or lower-bound.

### 13.4. Normalization

Text search varies by Unicode normalization, Vietnamese diacritic folding, case folding, stemming, and tokenization. Filtering by "An" may match "An", "Ân", or longer substrings depending on the analyzer. Never treat `contains` as identical across sources with differing analyzers.

## 14. Total Count and `hasNext`

A list API may return:

~~~json
{
  "pageInfo": {
    "hasNextPage": true,
    "nextCursor": "opaque-cursor",
    "totalCount": 8731,
    "totalCountRelation": "EXACT"
  }
}
~~~

**Exact count** holds only within the defined result set, filters, ACLs, and snapshot/time. Across distributed results, counting can be costly; summing raw Order and Payment counts fails whenever joins or duplicates occur.

Options:

- **`EXACT`:** Proven exact total within snapshot/query scope.
- **`APPROXIMATE`:** Estimated value; explain error bounds/semantics if exposed.
- **`GTE`/lower-bound:** Total is at least N, not exact N.
- **`UNKNOWN`:** Omit count; rely on `hasNext` and `nextCursor`.

### 14.1. `hasNext` Is Not Just "Raw Buffer Has Items"

If cross-source filters drop most records, having remaining candidates in one source does not prove another item **passes all filters**. To assert `hasNext`, find the next valid item or prove via index semantics.

If a required source fails, never return `hasNext=false` as though the entire result set were exhausted.

### 14.2. Don't Make APIs Expensive Just to Display "Page 1 of 10,000"

UIs can use infinite scroll without `totalCount` when exact counts are too costly. For real reporting or exact counts, offer dedicated endpoints/jobs or contracted approximate counts.

## 15. Proposed API Contract

~~~http
GET /api/orders/search?limit=20&sort=-createdAt,orderId&status=CONFIRMED&paymentStatus=PAID
Authorization: Bearer <access-token>
Accept: application/json
~~~

Illustrative response:

~~~json
{
  "items": [
    {
      "orderId": "O-101",
      "createdAt": "2026-11-11T10:00:00Z",
      "orderStatus": "CONFIRMED",
      "paymentStatus": "PAID",
      "customer": {"id": "C-7", "displayName": "An Nguyen"}
    }
  ],
  "pageInfo": {
    "pageSize": 20,
    "hasNextPage": true,
    "nextCursor": "opaque-signed-cursor"
  },
  "sort": [
    {"field": "createdAt", "direction": "DESC"},
    {"field": "orderId", "direction": "ASC"}
  ],
  "consistency": {
    "mode": "EVENTUAL",
    "indexedAt": "2026-11-11T09:59:55Z"
  }
}
~~~

### 15.1. Field Contract

| Component | Rules |
|---|---|
| `limit`/`pageSize` | Default, min/max; prevent callers from pulling unbounded pages |
| `sort` | Whitelisted fields and directions, always including a tie-breaker |
| `filters` | Clear types, operators, nulls, timezones, and normalization |
| `cursor` | Opaque, integrity-protected, versioned, expiring, bound to query |
| `hasNext` | Computed over filtered/authorized set, not raw upstream pages |
| `totalCount` | `EXACT`/`APPROX`/`UNKNOWN` semantics |
| `consistency` | `LIVE_BEST_EFFORT`, `SNAPSHOT`, or `EVENTUAL` per design |
| `indexedAt`/`asOf` | Exposes freshness where relevant |
| `errors` | Invalid cursor, expired cursor, unsupported filter, timeout, partial source |
| `tenant` | Derived from verified identity and policy |
| `correlationId` | Enables tracing without leaking secrets/PII |

### 15.2. Filter/Sort Whitelists

Never interpolate user sort input directly into SQL fragments. Map approved API field names to parameterized query builders.

~~~json
{
  "allowedSortFields": ["createdAt", "orderId", "paidAt", "totalAmount"],
  "allowedFilters": {
    "status": ["EQ", "IN"],
    "createdAt": ["GTE", "LT"],
    "paymentStatus": ["EQ", "IN"],
    "customerName": ["CONTAINS"]
  }
}
~~~

Cap filter clause count, `IN`-list size, query length, date span, page size, sort-field count, and overall query timeout. Never let callers pass raw SQL or arbitrary search DSLs into public APIs.

### 15.3. Tricky Filter Semantics to Document

- Does `NULL` `paymentStatus` mean no attempt yet, unknown, or not applicable?
- If an Order has multiple payment attempts, which status counts as final?
- Which locale sorts names, and are Vietnamese diacritics distinguished?
- Is `11/01` evaluated in the user's timezone or UTC?
- Does category reflect purchase time or current catalog state?
- Can differing currencies be compared against one another?
- When an entry appears in multiple sources, which global entity ID deduplicates it?
- Does a 5-line order return 1 row/order or 5 rows/line?

**Define entity grain** before pagination; otherwise one-to-many joins duplicate items and skew counts.

## 16. Authorization Is a Mandatory Filter

Every page must be computed solely over records the caller is authorized to read.

If the Query API fetches 20 company-wide Orders and then drops other tenants' Orders, the client may receive 2 items even though its tenant owns many more Orders further down. Even total counts or response timings could leak cross-tenant information.

Proper model:

~~~text
effectiveFilter =
    authenticatedTenantScope
    AND resourceAccessPolicy
    AND userRequestedFilters
~~~

Apply access constraints at the query boundary before pagination, while owners continue enforcing business authorization where required.

### 16.1. Cursors Do Not Grant Permissions

Even with server-signed cursors, every request must validate **current** identity, tenant, and permissions. Prevent a user from replaying tenant A's cursor with tenant B's token.

### 16.2. Per-User/Tenant Caching

Cache keys must include or isolate identity/permission scope, filters, sort, cursor/snapshot, and index version per semantics. Never share caches keyed only by URL across tenants issuing identical query strings.

### 16.3. Search Indexes Containing PII

A projection may copy names, emails, phone numbers, and addresses. Enforce data minimization, masking, ACLs, retention, deletion propagation, and auditing. Easy queryability does not authorize broad field exposure.

### 16.4. Permission Changes Between Pages

A user whose access is revoked may still hold a cursor and stale UI data. The server must stop disclosing restricted data once permissions expire. If ACLs sync via events, evaluate whether sync lag is acceptable; for sensitive data, recheck the owner/policy instead of relying solely on a stale projection.

## 17. Partial Failures and API Semantics

A Query API fanning out to Order, Payment, Customer, and Catalog may hit a timeout on one dependency.

### 17.1. Required Source

If `Payment.status` is a mandatory filter, failing to reach Payment leaves it unproven whether returned Orders are `PAID`. Return an error or explicitly contracted partial semantics—**never return complete success**.

### 17.2. Optional Enrichment

If `Customer.displayName` is strictly for display (not filtering or sorting), returning `null`/unavailable with an appropriate flag on Customer timeout preserves the owner's Order list and cursor.

### 17.3. Partial Response

A system might return:

~~~json
{
  "items": [],
  "partial": true,
  "unavailableSources": ["region-b"],
  "pageInfo": {
    "hasNextPage": null,
    "nextCursor": null
  }
}
~~~

This is an example contract, not a mandatory standard. Many products should fail fast with an explicit error rather than returning an incomplete list that looks complete. If partial pages are supported, the UI must recognize them and never claim "no more results."

### 17.4. Overall Deadlines and Retries

With an 800 ms API SLO, never give each of 5 sequential calls an 800 ms timeout. Enforce overall deadlines, bounded parallelism, per-dependency timeouts, and request budgets.

GETs may be idempotent, yet multi-tier retries against slow sources still trigger overload. Never allow the Gateway, aggregator, and SDK to each retry three times unchecked.

## 18. N+1 Calls, Batching, and Bounded Concurrency

Example for a 20-order page:

~~~text
1 Order list call
20 Payment calls
20 Customer calls
40 Catalog calls
= 81 network calls
~~~

Even with low average call latency, tail latency turns 81 calls into high p99 latency and heavy backend load.

### 18.1. Batch APIs

Example:

~~~http
POST /internal/payments/by-order-ids
Content-Type: application/json

{"orderIds":["O-100","O-101","O-102"]}
~~~

Batch APIs must specify max IDs, output order, missing items, per-ID errors, auth/tenant scope, semantics when orders have multiple payment attempts, and timeouts.

### 18.2. Deduplicate Before Batching

If 20 orders reference only 4 distinct `customerId`s, the Query API should batch-fetch 4 customers instead of making 20 calls. Caches must honor TTLs, permissions, and privacy.

### 18.3. Bounded Concurrency

Call Payment/Customer/Catalog in parallel, yet never spawn 1,000 unbounded in-flight requests. Apply semaphores, bulkheads, and connection pool limits while monitoring saturation.

### 18.4. Batch Endpoints Are Not Backdoors

Data-owning services must uphold authorization. Never design batch endpoints that let an arbitrary internal caller dump the entire Payment table unchecked.

## 19. Indexes and Schemas for Read Models

Example relational search schema:

~~~sql
CREATE TABLE order_search (
  tenant_id VARCHAR(64) NOT NULL,
  order_id VARCHAR(64) NOT NULL,
  created_at TIMESTAMP NOT NULL,
  order_status VARCHAR(32) NOT NULL,
  payment_status VARCHAR(32),
  paid_at TIMESTAMP,
  customer_id VARCHAR(64) NOT NULL,
  customer_name VARCHAR(256),
  customer_segment VARCHAR(32),
  total_amount DECIMAL(18, 2),
  currency VARCHAR(3),
  indexed_at TIMESTAMP NOT NULL,
  PRIMARY KEY (tenant_id, order_id)
);
~~~

Illustrative indexes:

~~~sql
CREATE INDEX idx_order_search_created
ON order_search (tenant_id, order_status, created_at DESC, order_id DESC);

CREATE INDEX idx_order_search_paid
ON order_search (tenant_id, payment_status, paid_at DESC, order_id DESC);
~~~

Types and syntax vary by database. An index tuned for `createdAt` does not automatically optimize `paidAt`, `totalAmount`, or full-text search. Expanding sortable/filterable fields requires weighing write amplification, storage, selectivity, query plans, and SLOs.

### 19.1. One-to-Many Joins

One order can have multiple products or payment attempts. Querying one row per order line can yield a 20-row page containing only 5 distinct orders. Define **entity grain** and aggregation semantics—e.g., one document per order carrying `productCategories[]` and `latestSuccessfulPaidAt`.

### 19.2. Projections Are Copies

Order, Payment, Customer, and Catalog remain owners. The read model stores only searchable fields. Never let multiple domains write directly into the projection and treat it as the source of truth.

### 19.3. Projection Reconciliation

Reconcile document counts, versions/watermarks, lag, and sample records against owners. Rebuilds must preserve permissions, event schema evolution, deduplication, and cursor compatibility across index generations.

## 20. Java Example: Owner API Using a Keyset Cursor

An illustrative port:

~~~java
import java.time.Instant;
import java.util.List;

public record OrderSortKey(Instant createdAt, String orderId) {}

public record OrderFilter(
        String tenantId,
        Instant fromInclusive,
        Instant toExclusive,
        String orderStatus
) {}

public record OrderPageRequest(
        OrderFilter filter,
        OrderSortKey after,
        int limit
) {}

public record OrderSummary(
        String orderId,
        String customerId,
        Instant createdAt,
        String orderStatus
) {}

public record OrderPage(
        List<OrderSummary> items,
        OrderSortKey lastKey,
        boolean hasNextPage
) {}

public interface OrderQueryPort {
    OrderPage list(OrderPageRequest request);
}
~~~

The application service calls the port for Order-owned filtering/sorting. HTTP/DB adapters implement SQL keyset queries and encode opaque cursors at the API layer.

Production implementations must add authenticated tenant context, limit validation, null handling, indexes, structured errors, safe logging without sensitive leaks, snapshot semantics, and token integrity.

### 20.1. Java Pseudocode for Enrichment

~~~text
getOrdersPage(query, principal):
    safeFilter = normalizeAndAuthorize(query.filter, principal)
    orderPage = orderQuery.list(safeFilter, query.cursor, query.limit)

    customerIds = distinct(orderPage.items.customerId)
    orderIds = orderPage.items.orderId

    paymentData = paymentBatchGet(orderIds)
    customerData = customerBatchGet(customerIds)

    result = enrichWithoutChangingMembershipOrGlobalOrder(
        orderPage.items, paymentData, customerData
    )

    return result, orderPage.nextCursor
~~~

**Do not apply this pseudocode if Payment/Customer drive filtering or sorting**, unless those filters/sorts are already accurately represented at the owner/index prior to page selection.

## 21. Java Pseudocode for Multi-Source Merge

~~~text
Input:
  size, normalizedQuery, cursor,
  sortedSources S1..Sk with the same comparator

state = validateAndLoadCursor(cursor, normalizedQuery)
for each source:
    open stream from state.lastConsumedPosition[source]
    load first candidate if available

priorityQueue = one head from each nonempty stream
result = []

while result.size < size:
    if priorityQueue empty:
        break

    candidate = pop globally smallest-or-largest head
    advance only the consumed position for candidate.source

    if candidate passes filters, authorization and dedup:
        result.add(candidate)

    load next candidate from that same source
    push it into priorityQueue when available

build continuation:
    preserve unconsumed fetched candidates
    or ensure next call resumes from consumed watermark
    include any required snapshot, filter, sort and identity bindings

return result and validated continuation metadata
~~~

When filters have low selectivity, the algorithm may examine far more than `pageSize` records to assemble one page. Enforce query budgets to avoid unbounded fetching. If the budget exhausts before completion, return clear failure/partial semantics.

### 21.1. Per-Source Consumed Cursors

Distinguish:

- **Fetched:** Item pulled into memory.
- **Considered:** Item passed through the comparator and filters.
- **Emitted:** Item included in the response.
- **Consumed cursor:** Watermark from which the next call resumes without skipping unconsidered items.

An item considered and rejected by filters can be marked consumed per query rules. An item merely fetched must **not** be skipped. With server-side buffers, positions and buffered items must share one consistent state version.

## 22. End-to-End Use Case: Orders Search

### 22.1. Requirements

Support UI needs filters on `orderStatus`, `paymentStatus`, `customerSegment`, and `productCategory`; sorting by `createdAt` or `paidAt`; `pageSize=25`; tenant isolation; predictable search latency; and authoritative Payment accuracy for refunds.

### 22.2. Suggested Design

Choose **Orders Query Service + materialized search index**, since filters/sorts span multiple contexts:

~~~mermaid
flowchart TD
    UI["Support UI"] --> G["API Gateway"]
    G --> Q["Orders Query API"]
    Q --> IDX[("Orders Search Index")]
    O["Order"] --> EV["Domain Events / Outbox"]
    P["Payment"] --> EV
    C["Customer"] --> EV
    K["Catalog"] --> EV
    EV --> X["Projection Builder"]
    X --> IDX
    Q -->|Business decision recheck| O
    Q -->|Payment action recheck| P
~~~

### 22.3. Ownership

- Gateway: authentication, API quotas, and routing.
- Query API: query validation, auth scope, cursors, cost budgets, and response contracts.
- Projection builder: event handling, idempotency, joins, versioning, and backfills.
- Search index: filtering, sorting, and pagination over a unified document set.
- Order/Payment/Customer/Catalog: sources of truth and business invariants.
- UI: displays freshness, resets pagination on filter changes, handles cursor expiry.

### 22.4. API Response

~~~http
GET /api/orders/search?limit=25&sort=-paidAt,orderId&paymentStatus=PAID
Authorization: Bearer <access-token>
~~~

~~~json
{
  "items": [
    {
      "orderId": "O-201",
      "paymentStatus": "PAID",
      "paidAt": "2026-11-11T10:12:00Z",
      "customerName": "An Tran"
    }
  ],
  "pageInfo": {
    "hasNextPage": true,
    "nextCursor": "opaque-cursor",
    "totalCountRelation": "UNKNOWN"
  },
  "dataFreshness": {
    "consistency": "EVENTUAL",
    "indexedAt": "2026-11-11T10:11:57Z"
  }
}
~~~

**Contract:** The search index has lag. When an agent clicks Refund, Payment Service must re-verify live state and authorization; never execute financial actions based solely on `paymentStatus` in a potentially stale read model.

### 22.5. Changing Filters/Sort

When a user switches from `sort=-paidAt` to `sort=-createdAt`, the UI must discard the old cursor and start a fresh query. The backend rejects cursors tied to an outdated query fingerprint.

### 22.6. When Payment Events Lag

After `PaymentAuthorized`, an Order may briefly appear with `paymentStatus=PENDING` in the index. The API exposes `indexedAt`; if UX demands read-your-writes, overlay command results or fetch the individual `orderId` from the owner.

## 23. Metrics and Observability

### 23.1. Query API

| Metric | Meaning |
|---|---|
| p50/p95/p99 latency by route and query type | User experience and SLOs |
| Requests/s and concurrency | Capacity |
| Query plan/cost and scanned records | Identify expensive queries |
| Actual `pageSize`, deep cursor usage | Pagination behavior |
| Fan-out calls/query and bytes transferred | Cross-service cost |
| Upstream timeouts/errors | Composition stability |
| Cache hit/miss | Cache effectiveness and risk |
| Invalid/expired cursors | UX friction and rollout issues |
| Partial-result rate | Source failure impact |
| Count query duration | Cost of exact counts |

### 23.2. Projection

- Consumer lag and oldest event age;
- Event delivery attempts/DLQ;
- Projection `indexedAt` lag;
- Failed joins or partial documents;
- Duplicate/out-of-order events;
- Rebuild progress and index generations;
- Discrepancies during reconciliation with owners;
- Document update throughput and index storage.

### 23.3. Logging/Tracing

Query traces should link `requestId`, normalized query shape, route, source calls, index generation, and consistency mode. Avoid logging raw access tokens, PII, or queries containing emails/phone numbers outside policy. Never put `orderId`/`customerId` into high-cardinality metric labels.

### 23.4. Business Outcomes

Fast Gateway/API responses do not prove search correctness. Also verify duplicate/missing rates in reference tests, freshness SLOs, and data authorization via synthetic checks, sampling/reconciliation, and periodic contract verification.

## 24. Performance and Capacity

### 24.1. Illustrative Latency Budget

~~~text
Gateway overhead:                  20 ms
Order list query:                 110 ms
Payment batch enrichment:        120 ms
Customer batch enrichment:       100 ms
Serialization/response:           25 ms
Reserve/variance budget:          75 ms
Illustrative total sequential:   450 ms
~~~

Illustrative only, not a default SLA. Payment and Customer can run in parallel when independent, yet overall latency still depends on the slowest branch plus overhead. Measure p95/p99 under realistic traffic.

### 24.2. Fan-Out Amplification

One public search triggers 4 upstream calls: 1,000 searches/s produces ~4,000 calls/s before retries. Calling a separate API per item scales calls with `pageSize`. Apply batching, proper caching, bounded concurrency, and policies protecting owner services from overload.

### 24.3. Index Selection by Workload

An index on `(tenantId, orderStatus, createdAt)` does not automatically serve `paidAt` sorts or full-text filters well. Adding indexes increases storage and write amplification. Use query `EXPLAIN`, selectivity stats, and realistic benchmarks to choose.

### 24.4. Very Large Queries

If a user wants to export 2 million Orders with multiple joins, use an async job/snapshot and TTL-guarded artifact downloads instead of paging through hundreds of thousands of HTTP pages with long-lived cursors.

### 24.5. Query Budgets

Bound:

- Page size and filter clause counts;
- Sort-field count and whitelisted fields;
- Full-text query length and `IN`-list sizes;
- Maximum date span where needed;
- Fan-out sources and batch request counts;
- Overall query deadline;
- Per-tenant concurrency;
- Deep pagination depth;
- Aggregator memory and CPU budgets;
- Count queries or expensive facets.

When limits are exceeded, return a clear contract error or route to an async job—never silently truncate results while claiming completeness.

## 25. Common Anti-Patterns

**1. Fetching page 2 from each service and merging.** Local positions do not correspond to global positions.

**2. Fetching 20 Orders first then filtering Payment.** Post-pagination filtering produces incomplete pages.

**3. Sorting only the 20 fetched records by `paidAt`.** Does not guarantee the global top 20.

**4. Only `ORDER BY createdAt`.** Ties can permute results across requests; add a unique tie-breaker.

**5. Using `lastFetched` instead of `lastConsumed` in cursors.** Drops unconsidered/unemitted candidates.

**6. Using deep `OFFSET` everywhere.** High cost and vulnerable to concurrent inserts/deletes.

**7. Calling a keyset cursor a snapshot.** Keyset pagination does not freeze sources or sort keys.

**8. Reusing a cursor after changing filters/sort.** Positions belong to the prior query.

**9. Computing `totalCount` by summing multiple sources.** Risks double-counting or ignoring global filters.

**10. Labeling mixed-time joins "strongly consistent."** Lacks snapshot coordination.

**11. Treating projections as instantaneously fresh.** Eventual lag affects filtered results.

**12. Using the query index as source of truth for refunds.** Business actions must verify with owners.

**13. Unbounded N+1 synchronous HTTP calls.** Inflates tail latency and downstream load.

**14. Caching without tenant/ACL isolation.** Risks cross-tenant data leakage.

**15. Enforcing ACLs after page selection.** Yields short pages and leaks existence via counts/timing.

**16. Sorting mixed currencies as plain numbers.** Violates business semantics.

**17. Returning multi-line orders as duplicate items inadvertently.** Breaks entity grain and counts.

**18. Sorting by search relevance without snapshots/tie-breakers.** Results shift across pages.

**19. Accepting raw SQL/sort expressions from users.** Injection risk and unbounded query cost.

**20. Silent partial pages when a required source times out.** Misleads clients on completeness.

**21. Creating excessive indexes for arbitrary filter combinations.** Increases write amplification and operational burden.

**22. Omitting event deduplication/ordering in projections.** Allows states to regress.

**23. Omitting cursor versions/snapshot expiration.** Old cursors break across index rebuilds.

**24. Optimizing speed at the expense of correctness.** Fast responses with missing or duplicate records fail requirements.

## 26. Testing Correctness

### 26.1. Static Datasets

Create small datasets from A, B, and C with interleaved sort keys, duplicate timestamps, and a global tie-breaker. Compute expected global results independently.

Verify:

1. Concatenating pages 1, 2, 3 matches exact global order.
2. Zero duplicates, zero missing items.
3. Empty sources behave cleanly.
4. One source holding all top-ranked items works properly.
5. Filters rejecting 90% of items still return accurate pages.
6. Duplicate entity IDs across sources deduplicate cleanly.
7. Buffered records are never lost across cursor boundaries.
8. `pageSize=1`, `pageSize=max`, and final partial pages work.
9. `hasNext` reflects the existence of a next valid item.
10. Changing query filters causes old cursors to be rejected.

### 26.2. Concurrent Updates

1. Insert a new item ahead of the cursor between pages.
2. Delete an already-viewed item.
3. Update an item's sort key ahead of the cursor.
4. `Payment.status` transitions `PENDING` → `PAID`.
5. `CustomerSegmentChanged` lags in reaching the projection.
6. Out-of-order and duplicate events.
7. Snapshot/cursor expiration.
8. Index generation swap during rollout.

Evaluate against promised consistency semantics. A live feed without snapshots cannot promise perfection during concurrent mutations—but never promise stronger guarantees than the architecture delivers.

### 26.3. Auth/Security

1. Tenant A's cursor replayed with tenant B's identity.
2. User permissions revoked between pages.
3. Queries using disallowed fields or operators.
4. Oversized `IN` lists or overly broad wildcard text.
5. Cache serving another user's results.
6. Index exposing unauthorized PII fields.
7. Counts/facets leaking cross-tenant data.
8. Source failures masked as complete success.

### 26.4. Reliability/Performance

1. Payment timeout during display-only enrichment.
2. Payment timeout when used as a required filter.
3. One source returning 429/503.
4. Overall deadline exceeded.
5. Burst of 1,000 searches/s.
6. A single tenant with millions of orders.
7. Deep pagination or large exports.
8. Prolonged projection lag and event replays.
9. Query index rebuild or failover.
10. Connection pool and bounded fan-out saturation.

## 27. Hands-On Lab: Cross-Domain Order Search

**Problem:** The system has Order, Payment, Customer, and Catalog. The UI needs 25 orders/page filtered by date, `orderStatus`, `paymentStatus`, `customerSegment`, and `productCategory`, sorted by `createdAt` or `paidAt`.

### Step 1 — Define Semantics

Build a table listing entity grain, each field and owner, types/filter operators, null semantics, global sort key, tenant/ACL scope, freshness expectation, page size, count semantics, and response contract.

### Step 2 — Prove the Naive Approach Wrong

Create 50 Orders where only a small subset is `PAID`. Fetch the first 20 Orders and then filter `PAID`. Compare against filtering `PAID` globally first and taking 20. Highlight dropped items and incorrect `hasNext`.

### Step 3 — Simulate K-Way Merge

Construct three interleaved sorted lists A/B/C with `pageSize=4`. Write merge pseudocode. Persist per-source `lastConsumedPosition` after page 1. Fetch page 2 and prove no fetched-but-unemitted candidates are skipped.

### Step 4 — Design Three Options

- Order owner pagination + enrichment;
- Live query with distributed join/merge;
- Event-driven materialized projection/index.

Compare correctness, latency, consistency, cost, observability, operational ownership, and complexity.

### Step 5 — Design API and Cursor

Draft sample request/response payloads with filters, sort, `nextCursor`, `hasNext`, `consistency`/`asOf`, and `INVALID_CURSOR`/`EXPIRED` errors. Describe cursor signing bound to tenant and query fingerprint.

### Step 6 — Projection Design

Specify events and document schema. Design handling for duplicates, out-of-order arrival, missing Order when `PaymentAuthorized` arrives first, current vs. historical `customerSegment`, rebuilds, and lag metrics.

### Step 7 — Fault Injection

Simulate Payment timeout, stale index, cursor expiry, tenant switch, duplicate events, index generation changes, and an unresponsive source. Document expected responses and rationale for each.

### Step 8 — Load Testing and ADR

Measure p95/p99, query cost, fan-out amplification, index lag, errors, and deep pagination. Write an ADR picking a workload-appropriate solution, stating real guarantees and accepted limits.

**Deliverables:** ownership/filter table, global comparator, API/cursor contract, architecture diagram, test cases, and ADR.

## 28. ADR Template

~~~text
Title: Cross-Service Orders Search and Pagination

Context:
- Entity grain and owners:
- Consumers and use cases:
- Required filter fields:
- Required sort fields:
- Authorization and tenant scope:
- Consistency/freshness expectation:
- Latency and query volume SLO:

Alternatives:
A. Owner pagination + enrichment
B. Live fan-out/merge
C. Materialized read model
D. Snapshot/export job for heavy queries

Decision:
- Query API owner:
- Selected architecture:
- Filter pushdown:
- Global comparator and tie-breaker:
- Pagination type:
- Cursor state and expiry:
- Snapshot/freshness semantics:
- Total count and hasNext semantics:
- Security/ACL:
- Partial failure policy:
- Query budgets/timeouts:
- Projection replay/reconciliation:
- Observability and test strategy:

Consequences:
- Benefits:
- Correctness guarantees:
- Known limitations:
- Cost/operational burden:
- Risks and mitigation:
- Revisit conditions:
~~~

## 29. Review Questions

1. Why can you not fetch page N from A and B and treat that as page N of `A ∪ B`?
2. Why must the logical order be filter first, sort second, then slice the page?
3. When is enriching `CustomerName` after paginating Orders valid?
4. Why is filtering `Payment.status` after fetching the first 20 Orders potentially wrong?
5. What risks does `OFFSET` carry when rows are inserted or deleted between requests?
6. Which problems does keyset pagination mitigate, and which does it not solve?
7. Why does `createdAt` need an `orderId` tie-breaker?
8. If multiple sources have overlapping local IDs, what component should the global sort key add?
9. What requirement must each stream's sort comparator satisfy for k-way merge?
10. Why does `lastFetchedPosition` differ from `lastConsumedPosition`?
11. When filters reject most candidates, why is determining `hasNext` hard?
12. How must a cursor be bound to filters, sort, and tenant?
13. Why does a validly signed cursor not grant perpetual access rights?
14. When does a single database snapshot fail to provide a system-wide snapshot?
15. How does projection lag affect `PAID` search results?
16. When `PaymentAuthorized` arrives before `OrderCreated`, how should a projection handle it?
17. Should `CustomerSegment` reflect current state or order-placement time?
18. Why does sorting top N by computed `totalProfit` require materialization?
19. How do exact total counts differ from approximate and unknown counts?
20. How can facet counts leak cross-tenant data?
21. Why do N+1 calls degrade latency and availability?
22. What authorization and per-item error semantics do batch APIs require?
23. Why is an index on `createdAt` insufficient for every sort field?
24. How can search relevance scores alter cursor behavior across pages?
25. When should async exports replace deep pagination?
26. When should partial responses be returned?
27. When a required source times out, why must complete success never be returned?
28. How does an order having multiple payment attempts complicate entity grain?
29. Why must a stale projection never directly drive a Refund decision?
30. Which architecture would you choose if sorting solely by `Order.createdAt` while displaying `CustomerName`?
31. Which architecture fits full-text filtering on `CustomerName` and sorting by `Payment.paidAt` across millions of Orders?
32. How do you test pagination for zero duplicates/skips on static datasets?
33. Under mutating data, which consistency contract must be documented?
34. Why can data freshness metadata matter for UX?
35. Which metrics demonstrate the query layer is not overloading domain owners?

## 30. Pre-Implementation Checklist

- [ ] Clearly define entity grain, owners, and data types for every field.
- [ ] Establish a single logical result set with filters and authorization applied before page selection.
- [ ] Global sort is a total order with a unique tie-breaker.
- [ ] Never merge page N from individual sources as though it were global page N.
- [ ] Enrich after pagination only if enrichment alters neither membership nor order.
- [ ] Push filters down to owners/indexes where possible without altering semantics.
- [ ] Cross-domain sort fields are evaluated across all eligible candidates or in a projection.
- [ ] Live merges use compatible comparators and complete per-source cursor state.
- [ ] Never advance cursors past merely fetched candidates.
- [ ] Cursors carry version, TTL, integrity protection, query fingerprint, and tenant scope.
- [ ] Subsequent requests still enforce current permissions.
- [ ] Consistency mode is declared: `LIVE`, `SNAPSHOT`, or `EVENTUAL`.
- [ ] Never label a keyset cursor a snapshot without real snapshot support.
- [ ] Projections have event dedup, versioning, rebuilds, reconciliation, and lag metrics.
- [ ] Search results display `indexedAt`/`asOf` when freshness matters.
- [ ] Facet/count semantics are explicit: exact, approximate, lower-bound, or unknown.
- [ ] `hasNext` reflects valid records after global filtering.
- [ ] Required source failures are never masked as complete results.
- [ ] Queries enforce page size, filter/sort whitelists, timeouts, and cost budgets.
- [ ] Batch APIs, bounded concurrency, and connection pools prevent N+1 calls.
- [ ] Never cache without tenant/ACL isolation or cursor/snapshot context.
- [ ] Read models never replace domain sources of truth.
- [ ] Critical business actions re-verify preconditions at owners.
- [ ] Tested on static datasets, concurrent writes, duplicate events, and cursor expiry.
- [ ] Measured p95/p99 latency, fan-out, deep pagination cost, and projection lag.
- [ ] An ADR documents choices, risks, trade-offs, and revisit triggers.

**Conclusion:** Pagination, sorting, and filtering across multiple data sources are meaningful only when the system accurately defines **membership and global ordering**. When filters and sorts belong to one domain, paginating at the domain owner and enriching display fields is simple and sufficient. For compatible sorted streams, use k-way merge with cursors tracking consumed positions. For cross-domain filters/sorts, high volume, and rich search, a **materialized read model/search index** is usually more practical—provided you manage eventual consistency, ACLs, replay, and freshness. Whichever approach you choose, cursor correctness, authorization, counts, partial failures, and query costs are mandatory parts of the **API contract**, not secondary details to skip.
