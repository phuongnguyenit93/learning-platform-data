# Handling Hotspots and Skewed Distribution by Business Key

A microservices system may run dozens of instances, multiple partitions, and many shards, yet still slow down when a single **business key** receives most of the traffic. For example, millions of users viewing the same discounted product, one large merchant generating most orders, one tenant sending the majority of requests, or all events for one account landing in the same message broker partition. This is **hot key / hot partition / skewed workload**: load does not divide evenly across processing units, so adding overall resources does not necessarily raise useful throughput.

This lesson focuses on identifying, measuring, and mitigating business-key hotspots in microservices architectures. The emphasis is not merely spreading requests around, but preserving invariants such as **never overselling inventory, never duplicating payments, preserving event ordering when needed, and preventing one tenant from stalling others**.

Examples simulate an e-commerce platform comprising Catalog, Inventory, Order, Payment, and Analytics. All load figures and thresholds below are illustrative; real deployments must rely on SLOs, benchmarks, and system consistency boundaries.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain why uniform hashing over key counts **does not guarantee** uniform load when key access frequencies vary.
- Distinguish **hot read**, **hot write**, **hot row**, **hot tenant**, **hot shard**, **hot partition**, and ordering-induced bottlenecks.
- Choose metrics and techniques to analyze traffic distributions by key, partition, shard, consumer, and tenant.
- Identify autoscaling/horizontal scaling limits when every request for a key must flow through one sequential unit.
- Compare caching, replication, request coalescing, rate limiting, batching, bucketing, salting, virtual shards, and aggregate-boundary redesign.
- Design hotspot-splitting approaches while preserving idempotency, ordering, transactions, and reconciliation.
- Write skewed load tests, validate final data correctness, and execute safe migrations/rollbacks.

## 2. What Is a Hotspot?

A **business key** is a value used to route or group data by business domain: `productId`, `orderId`, `merchantId`, `accountId`, `tenantId`, `campaignId`, or `customerId`.

In distributed systems, that key can dictate where work executes:

~~~text
HTTP requests ------------> route by tenantId
Cache get -----------------> cache key productId
DB queries ----------------> shard by merchantId
Message events ------------> Kafka partition by orderId
Counter updates -----------> row by productId
~~~

A **hotspot** arises when one key or a small set of keys generates load exceeding the capacity of the unit holding or directly processing them. Not every hotspot involves high request counts; a single key performing very expensive operations (long locks, heavy queries, huge payloads) can also saturate resources.

For example, Catalog holds 10,000 products, yet 60% of views target one product featured in a livestream. A hash function can spread 10,000 product IDs relatively evenly across 16 shards, yet **60% of read traffic** still hits the exact shard holding that product if the system only uses `hash(productId)` for shard selection.

~~~text
Product A (60% requests) ----> Shard 03 [HOT]
Product B (5%) -------------> Shard 09
Product C (4%) -------------> Shard 11
... many smaller products --> Remaining shards
~~~

Distributing keys evenly by **count** does not guarantee even distribution by **work weight**.

## 3. Ideal Uniform Distribution vs. Real Distribution

Suppose a service receives 12,000 requests/second across 12 partitions. If every partition has equivalent work, each receives roughly:

~~~text
12,000 / 12 = 1,000 requests/second
~~~

However, when one key accounts for 50% of all requests and maps to partition 4:

~~~text
Partition 4:
  6,000 requests/second from hot key
  + a share of other requests

Remaining 11 partitions:
  split the remaining load according to distribution
~~~

Even if each partition sustainably handles only 2,000 requests/second, partition 4 overloads while other partitions sit idle. That is why scaling from 12 to 24 partitions may not help: **all messages with the same key still route to one partition per the partitioner policy**.

In practice, access frequencies often follow a heavy tail: a tiny handful of keys drive a huge share of traffic, while vast numbers of keys are rarely touched. Zipf distributions are sometimes used to generate synthetic test workloads, though you should not assume production data always follows a fixed theoretical curve.

### Terms to Distinguish

| Term | Interpretation | Example |
|---|---|---|
| Hot key | One key generating unusually high load | `productId=flash-sale-42` |
| Hot row | One DB row facing intense updates/locks | Row `inventory(product_id=42)` |
| Hot partition | One partition receiving excessive data or work | Kafka partition holding all events of a huge shop |
| Hot shard | One database/cache shard carrying skewed load | Shard holding a large tenant |
| Noisy neighbor | One party consuming resources and degrading others | Tenant A spiking Tenant B's latency |
| Key skew | Imbalanced frequency or cost distribution across keys | 1% of keys driving 80% of queries |
| Head-of-line blocking | Slow work ahead stalling queued work behind it | Big shop's events delaying other events on the same partition |

Do not inspect only cluster-wide average CPU. One node at 100% CPU while 19 nodes sit at 15% CPU can still violate customer SLOs.

## 4. Minimal Capacity Model

Let:

- `λ_i`: work arrival rate at processing unit $i$, e.g., requests/second.
- `μ_i`: sustainable processing throughput of unit $i$, assuming corresponding work cost.
- `ρ_i = λ_i / μ_i`: utilization ratio under the simple model.

If `λ_i >= μ_i` persists, unit $i$'s backlog tends to grow. Under traffic bursts, queues can grow sharply even when long-term averages sit below capacity. When per-key processing times differ, measure **work units** (CPU time, DB time, bytes, lock operations) instead of raw request counts alone.

Example:

~~~text
Worker A: λ=1,800 msg/s, μ=1,000 msg/s -> backlog grows
Worker B: λ=200 msg/s,   μ=1,000 msg/s -> spare capacity
Worker C: λ=250 msg/s,   μ=1,000 msg/s -> spare capacity
~~~

Adding Worker D can be futile if all messages of the hot key remain bound to a partition owned by Worker A. You must solve **work distribution or per-item cost**, not merely add workers.

### Load Skew Metrics

Useful measures to track:

- `max(partition_load) / mean(partition_load)`: a simple ratio showing how far the hottest partition sits above average.
- `p95(partition_load)`, `p99(partition_load)`, `max(partition_load)`: prevent averages from hiding peaks.
- Percentage of requests/bytes/CPU time belonging to **top 1, top 10, top 1% keys**.
- Max-vs-mean gap in backlog or processed items across partitions.
- `p95/p99` latency **by tenant or key group**, compared against system-wide latency.

The max/mean ratio helps spot skew, but does not identify root cause on its own: a partition may receive fewer messages yet still run hot due to expensive processing or lock contention.

## 5. Do Not Misdiagnose Hotspots as Other Failures

Rising service latency does not automatically mean a hot key. Distinguish:

| Symptom | Indicative Clues | Checks Needed |
|---|---|---|
| Hot read key | Cache misses/DB reads surging on one product | Top accessed keys, cache hits, request coalescing |
| Hot write row | High DB lock waits, deadlocks/retries on one row | Transaction duration, row locks, update frequency |
| Hot Kafka partition | One consumer's lag climbs while others stay idle | Per-partition lag and input rate, message processing time |
| Slow dependency | Latency rises across many keys together | Timeouts, upstream/downstream saturation |
| Small connection pool | Queue waits rise across all keys | Pool utilization, active/idle/wait |
| GC or memory pressure | Rising pauses and allocations | JVM heap, native memory, GC metrics |
| Missing query index | One query type is slow, not tied to one key | Query plans, scanned rows, DB CPU |
| Network hotspot | Bandwidth/NIC saturation on one node | Bytes, retransmits, NIC/network metrics |
| Noisy-neighbor tenant | Other tenants slow down when one tenant surges | Per-tenant quotas, concurrency, queues |

Investigate starting from the affected SLO surface, tracing back through traces, queues, DB, and key distributions. Never observe high lag on one partition and assume merely increasing partition counts will fix it.

## 6. Identifying Hot Keys with Controlled Observability

Per-key metrics easily cause **cardinality explosion**. Putting `productId` on every Prometheus metric series across millions of products creates massive time-series counts. Viable approaches:

1. Aggregate metrics: request rate, latency, error rate, queue depth by service/partition/shard.
2. Low-cardinality group metrics: tenant tier, route, shard ID, partition ID, or business category.
3. Top-N heavy-hitter tracking via sketches, sampling, or stream aggregation.
4. Traces/logs carrying key IDs where permitted, bounded by access control and data policies; never log sensitive payloads or secrets.
5. Before-and-after comparisons across flash sales, campaigns, batch jobs, or special load events.

Example top-key report:

~~~text
Window: 5 minutes
Total requests: 3,600,000

product:flash-42    1,800,000 (50.0%)
product:normal-7      108,000 (3.0%)
product:normal-3       72,000 (2.0%)
top 10 keys         2,400,000 (66.7%)
all remaining       1,200,000 (33.3%)
~~~

For security and privacy, consider hashing/anonymizing user IDs in analytics data and bounding retention. The aim is spotting load skew, not collecting excess identifying data.

### Monitoring in Message Brokers

For Kafka or partitioned brokers, observe:

- Records in/bytes in per topic and partition.
- Consumer lag and processing rate per partition.
- Processing latency, failure rate, and retries per handler.
- Message counts of top-N business keys per interval.
- Offset commit rates; retried or DLQ-routed records.
- Consumer assignments/rebalances and partitions per consumer.

If lag grows on one partition while consumer CPU stays low, there may be locks, I/O waits, dependency timeouts, or a blocking poison message. Skewed distribution is a hypothesis to verify.

## 7. Determine Whether the Hotspot Is Read, Write, or Coordination

Three scenarios call for different solutions.

### 7.1. Hot Read

Many callers read the same infrequently changing data (prices, descriptions, campaign state). Read results can be replicated/cached because repeated reads need not hit the same database row every time.

### 7.2. Hot Write

Many requests update the same object with strong invariants (remaining tickets, account balance, total inventory). Splitting data into buckets can boost throughput, but complicates consolidated reads and preserving correctness.

### 7.3. Hot Workflow or Hot Ordered Stream

All work for a merchant/tenant/order is sent under one key to preserve ordering. A single partition becomes the bottleneck. Arbitrarily changing the key to spread load can cause consumers to observe same-entity events out of order.

A sound solution always answers three questions first:

1. What truly **needs sequential processing**?
2. What can be read from replicas or processed in parallel?
3. What information must be aggregated/reconciled to guarantee final business state?

## 8. Hot Reads: Caching, Replication, and Reducing Origin Hits

Suppose Catalog DB reads product P at 8,000 requests/second, mostly returning identical responses. If 95% of requests are served from cache, the DB only receives roughly 400 requests/second (ignoring prefetches and other flows).

~~~text
Client requests
       |
       v
API / Cache layer
       |            cache hit -> return result
       |
       +-- cache miss --> database
       |                    |
       +<-- populate cache -+
~~~

### 8.1. Common Techniques

| Technique | Benefit | Risks / Considerations |
|---|---|---|
| Local in-process cache | Eliminates network hops for ultra-hot data | Duplicated per pod, stale data, harder synchronized invalidation |
| Distributed cache | Offloads DB across pods | A single cache key can still become a hotspot on one node |
| CDN/edge cache | Fits public or static data | Headers, authorization, and invalidation |
| Read replicas | Increases DB read capacity | Replication lag; does not serve read-after-write without design |
| Request coalescing/single-flight | Merges concurrent misses for one key into one origin load | Must handle timeouts, memory, and origin failures |
| TTL + jitter | Prevents many keys expiring together | Does not prevent stampedes on a single hot key |
| Stale-while-revalidate | Keeps availability with briefly stale data | Unsuitable for strict security/financial/inventory state |
| Negative caching | Stops repeated DB "not found" lookups | Can hide newly created records if TTL is too long |

Distinguish **hot reads** from data requiring strict freshness. Product descriptions can often be cached for seconds/minutes per contract; balances or final inventory require tighter logic.

### 8.2. Cache Stampede

Suppose all requests for `productId=P42` hit one cache key with a 60-second TTL. At second 60, the key expires; 20,000 requests simultaneously miss the cache and hammer the database.

~~~text
T=59s: cache hit, DB light
T=60s: cache expired
       -> 20,000 cache misses
       -> DB overloaded
~~~

Mitigations:

- Single-flight or per-key lock with timeout so one request refreshes while others wait or read stale if permitted.
- Proactive refresh before TTL expiration for known hot keys.
- TTL jitter to avoid **different keys** expiring simultaneously; for a single key, jitter does not stop all callers seeing it expire together.
- Bound the number of miss requests allowed to reach the origin.
- Allow stale data within business-contract tolerances.
- Monitor cache misses and DB QPS after policy changes.

**Never use an unbounded distributed lock** for all read requests, because the lock itself can become a new hotspot and cause deadlocks if the holder dies. Locks need TTLs, ownership, wait limits, and fallback paths.

### 8.3. Hot Cache Keys

A Redis-like cache typically maps each key to a specific shard. If one key receives massive reads, the shard owning it runs hot even though total keys are balanced. Read copies can be replicated across multiple nodes/local caches when data permits, or multiple cache keys can represent the same data version to spread reads across copies. Every copy still needs invalidation and staleness bounds.

Example distributed read-key pattern:

~~~text
product:P42:v18:replica:0
product:P42:v18:replica:1
product:P42:v18:replica:2
product:P42:v18:replica:3
~~~

The `v18` key is just an illustrative logical version controlled by an authoritative source. Generating random replicas without managing updates can expose conflicting data across consecutive user reads.

## 9. Hot Writes: Why One DB Row Is Hard to Scale Horizontally

Example inventory table:

~~~sql
CREATE TABLE inventory (
    product_id VARCHAR(100) PRIMARY KEY,
    available_quantity BIGINT NOT NULL
);
~~~

One way to sell stock:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = :productId
  AND available_quantity > 0;
~~~

Under appropriate transaction isolation, the updated row count indicates whether stock remained. Yet when 20,000 requests/second concurrently update `productId=P42`, all transactions contend for the lock on that single row. Scaling from 2 to 20 application instances **does not let 20 transactions update one row independently in parallel**; serialization remains at the database.

Symptoms:

- Rising transaction lock wait times.
- Rising deadlocks/serialization failures/optimistic conflicts.
- High update p99 latency even when average DB CPU is well below 100%.
- Connection pools held busy by transactions waiting on locks.
- Rising conflict retries, amplifying write load further.

### 9.1. The First Solution Need Not Be Sharding

Before introducing complex architecture, try:

- Shortening transactions; never make network API calls while holding DB locks.
- Ensuring proper indexes and query plans; cutting redundant updates.
- Using atomic conditional updates instead of separate read-modify-write.
- Batching operations where contracts allow, reducing row touches.
- Separating read-heavy from write-heavy traffic via caches/replicas.
- Enforcing admission limits and bounded queues when a flash-sale item hits max capacity.
- Using pre-reservations/queue tokens if the business tolerates asynchronous processing.

Simple optimizations often cut hotspots significantly without complicating business logic.

## 10. Splitting Keys: Bucketing, Salting, and Striped Counters

**Key salting/bucketing** appends a sub-component to a business key to create multiple routing units:

~~~text
Before:
  key = productId
  "P42" -> partition 7

After:
  key = productId + ":" + bucket
  "P42:0" -> partition 2
  "P42:1" -> partition 9
  "P42:2" -> partition 4
  "P42:3" -> partition 12
~~~

If each request can choose a bucket independently while preserving business correctness, load on one hot key spreads across partitions/shards. The core challenges are **deriving buckets from stable inputs** and **aggregating results**.

### 10.1. Choosing Buckets with a Stable Key

Illustrative formula:

~~~text
bucket = floorMod(hash(operationId), bucketCount)
partitionKey = businessKey + ":" + bucket
~~~

`operationId` must remain stable across retries and redeliveries. Generating a random bucket on each retry can route the same operation to multiple places, increasing duplicate risk and breaking deduplication.

Example Java logic:

~~~java
import java.util.Objects;

public final class BucketKey {
    private BucketKey() {}

    public static String forOperation(
            String businessKey,
            String operationId,
            int bucketCount) {
        if (bucketCount <= 0) {
            throw new IllegalArgumentException("bucketCount must be positive");
        }
        int hash = Objects.requireNonNull(operationId).hashCode();
        int bucket = Math.floorMod(hash, bucketCount);
        return Objects.requireNonNull(businessKey) + ":" + bucket;
    }
}
~~~

This illustrates deterministic mapping, not authorization or a full distributed hashing protocol. Java's `String.hashCode()` is consistent within the JVM for a given string, but across multiple languages or long-lived mappings, define a language-independent, versioned hashing algorithm and encoding.

### 10.2. Why Not Always Use Random?

Random buckets can fit **reading identical replicas**, since any replica can serve reads. For writes needing idempotency or event ordering, picking a random bucket per attempt can break constraints. Stable keys such as `orderId`, `paymentAttemptId`, or `eventId` ensure the same operation hits the same bucket across retries.

Conversely, hashing `businessKey` and adding a fixed bucket does not help if every operation sharing `businessKey` maps to **one bucket**. The hashed input must differentiate operations that are allowed to run in parallel.

### 10.3. The Cost of Bucketing

- Aggregate reads must query multiple buckets or maintain a summary table.
- Choosing `bucketCount` affects mapping and future migrations.
- Overall ordering per `businessKey` is no longer naturally preserved across buckets.
- Each bucket needs proper deduplication and checkpointing.
- One bucket can still run hot if `operationId`s distribute unevenly.
- Not all side effects can update in parallel while preserving invariants.

Thus salting is **a coordination technique**, not an automatic consistency guarantee.

## 11. Example 1: Striped Counter for Page Views

A favorable case for splitting writes is product view counts. If eventual consistency on the aggregated total is acceptable, split the counter:

~~~text
product_views[P42][bucket=0] = 1203
product_views[P42][bucket=1] = 1188
product_views[P42][bucket=2] = 1235
product_views[P42][bucket=3] = 1196

Total views = SUM(all buckets)
~~~

Each view event carries a stable `viewEventId`; the bucket is chosen by hashing `eventId` to distribute writes. Depending on required accuracy, consumers deduplicate events and handle replays. If approximate analytics suffice, sampling or approximate counters with bounded error can be used.

**Do not confuse commutativity with idempotency.** Addition is order-independent, yet adding the same event twice still inflates the count. At-least-once processing still needs deduplication by `eventId` or explicit error tolerance.

Illustrative schema:

~~~sql
CREATE TABLE product_view_bucket (
    product_id VARCHAR(100) NOT NULL,
    bucket_no INTEGER NOT NULL,
    view_count BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (product_id, bucket_no)
);
~~~

Atomic update on one bucket:

~~~sql
UPDATE product_view_bucket
SET view_count = view_count + :delta
WHERE product_id = :productId AND bucket_no = :bucketNo;
~~~

Choosing `bucketNo = hash(viewEventId) mod 16` spreads updates across 16 buckets instead of one row; benchmark to quantify real gains. Aggregation can use batch jobs or materialized views with explicit freshness lag.

## 12. Example 2: Flash-Sale Inventory Requiring Strong Invariants

Page views can be eventual; **inventory** cannot arbitrarily split counters while ignoring the total stock limit.

Suppose Inventory holds 1,000 units of product P42, split into 4 buckets each granted authority to sell at most 250 units:

~~~text
Bucket 0: 250 sell tokens
Bucket 1: 250 sell tokens
Bucket 2: 250 sell tokens
Bucket 3: 250 sell tokens
Total issued tokens = 1,000
~~~

Each bucket decrements tokens locally via atomic conditional updates. When one bucket runs empty, requests can fall back to another bucket per clear policy; **never mint extra tokens**. Tokens can be transferred between buckets, provided transfers conserve the total and prevent double-issuance.

### Invariants to Protect

1. `sold + reserved + available <= initialInventory`, with clearly defined states and cancellation/refund rules.
2. Each `reservationId` creates at most one reservation despite request retries.
3. A token transferred from bucket A to B is never counted in both buckets simultaneously.
4. Expired/canceled reservations return tokens exactly once.
5. The system can reconcile total tokens against confirmed orders.

Example transaction for one bucket:

~~~sql
UPDATE inventory_bucket
SET available = available - 1
WHERE product_id = :productId
  AND bucket_no = :bucketNo
  AND available > 0;
~~~

Only when the update succeeds and the reservation record is persisted within an appropriate transaction boundary is the request confirmed. When the DB and payment service sit in separate systems, use sagas/outbox, idempotency keys, or reconciliation; a local DB transaction never makes two external systems atomic.

### When Should You Not Split into Buckets?

If every command must be accepted in a strict global order (such as an auction with interdependent bid constraints), bucketing can break semantics. Instead, maintain a controlled **single writer** with bounded queues, admission control, and measured capacity rather than pretending all operations parallelize.

## 13. Message Brokers: Partition Keys Can Become Bottlenecks

A common way to preserve per-aggregate ordering is using `aggregateId` as the message key.

~~~text
Producer: OrderEvent(orderId="O-17")
             |
             v
         hash(orderId)
             |
             v
      Kafka partition 4
             |
             v
       Single consumer handles
~~~

Kafka generally preserves record order within a partition, and in a normal consumer group a partition is assigned to one consumer at a time. This **does not create system-wide order** across partitions; event reordering can still occur via retry topics, multiple producers, async processing, or app code.

If all events for `merchantId=BIG-SHOP` go to the same partition, one shop can saturate that partition's capacity even with many consumers in the cluster. Scaling consumers past partition counts will not let multiple consumers process that partition in parallel with guaranteed order.

### 13.1. Do Not Change Message Keys Arbitrarily

Suppose the old flow:

~~~text
Merchant=BIG-SHOP:
    OrderCreated -> PaymentAuthorized -> OrderShipped
~~~

If you salt `merchantId` without keeping same-order events under one key, events for the same order can land on different partitions and execute out of order.

A better design uses `orderId` instead of `merchantId` as the key if ordering invariants only apply **per order**, not shop-wide. A merchant has thousands of independent orders; shifting the aggregate boundary from shop to order naturally spreads load while preserving per-order ordering.

That is the key insight: **narrowing the serialization boundary** is often more effective and safer than random salting.

### 13.2. When to Use Buckets in Streams

If a merchant's events are independent operations, route by `merchantId + bucket(orderId)`. When consumers need merchant-level summaries, merge results by version or run aggregation jobs.

If business logic strictly requires applying a single sequence with unique `merchantSequence`, splitting across partitions requires consumers to:

- Obtain sequence numbers from an authoritative source.
- Buffer or detect gaps when events arrive out of order.
- Never let stale events overwrite newer state.
- Use bounded buffer windows, timeouts, and missing-event recovery.
- Deduplicate by `eventId` and business key.
- Plan handling for missing events, DLQs, and reconciliation.

Without these mechanisms, never promise "multi-partition splitting with absolute ordering."

## 14. Options for Hot Kafka Partitions

| Approach | Suitable Conditions | Limitations |
|---|---|---|
| Optimize hot-partition handler | Work has reducible CPU/I/O | Bounded when one partition still runs sequentially |
| Reduce blocking I/O and batch | Events can batch, pool tuned | Can raise latency or break order if concurrency is uncontrolled |
| Narrow key from `tenantId` to smaller `aggregateId` | Ordering only needed per smaller aggregate | Must validate consumer contracts and migration |
| Salt key by stable sub-entity | Operations independent across buckets | Must handle aggregation and versioning |
| Split topics by work class | Hot and normal keys have different SLOs | Increases routing, consumer, and operational complexity |
| Dedicated partition/topic/consumer for hot tenant | Large tenant warrants isolation | Requires dedicated onboarding/migration and capacity ops |
| Throttle/admission control | Capacity cannot be raised immediately | Some requests wait or reject per contract |
| Per-key queues with fair scheduler | Need load isolation and anti-starvation | Costs memory/backlog management; needs fairness |
| Increase partition count | Load spans many keys needing wider spread | A single hot key still hits only one partition |

Changing a Kafka topic's partition count can alter key→partition mapping (depending on partitioner and timing), splitting old and new events of the same key across different partitions during transition. Under strict ordering, execute a controlled migration/cutover verified with real data.

## 15. Database Sharding and Hot Tenants

If data is sharded by `tenantId`, one enterprise customer can generate 70% of writes and 50% of storage on a shard:

~~~text
Shard A: Tenant BIG (70%) + many small tenants
Shard B: Small tenants
Shard C: Small tenants
~~~

Adding Shard D and rehashing **may** move smaller tenants, but cannot split Tenant BIG's internal load if the entire tenant must live on one shard.

Mitigations:

1. **Isolate large tenants:** place on dedicated shards/clusters to protect other tenants.
2. **Split by sub-key:** partition a large tenant's data by project, account, workspace, or domain entity where independent boundaries exist.
3. **Reduce query cost:** indexes, query shapes, caching, batching, partition pruning.
4. **Separate reads from writes:** replicas or materialized read models where allowed.
5. **Apply quotas and fair scheduling:** stop one tenant from exhausting pools.
6. **Monitor hot indexes/rows:** even on dedicated shards, a sequence row or monotonically increasing unique index can become a contention point.

### 15.1. Dedicated Shards Are Not Infinite

Isolating a big tenant eliminates noisy-neighbor impact, yet the hot tenant can still overload its dedicated shard. Measure its capacity and plan next steps: sub-entity splitting, read replicas, async queues/workflows, or data-model redesign. Huge tenants rarely fit uniform tenant-hash sharding.

### 15.2. Index Hotspots

For instance, writing all records into an index with a shared leading key or monotonically increasing value can cause contention on one region of the index structure depending on the database engine. Do not label every situation "row lock." Inspect execution plans, index maintenance, WAL/redo, page contention, and engine behavior. Fixes may involve adjusting keys/indexes, partitioning, or reducing write frequency depending on the technology.

## 16. Redis/Cache Clusters Also Have Hotspots

In a key-value cluster, each key maps to a specific slot/shard. If `stock:P42` receives 100,000 `GET`s/second, adding more shards may not help because it is still **one key**.

Options to consider:

- Local cache at the application layer for read-only/stale-tolerant fields.
- Replicas or read distribution supported by the cache system, noting consistency tradeoffs.
- Replicating values across multiple keys with deterministic read routing; updates must sync per policy.
- Coalescing duplicate requests and handling hits before touching Redis.
- Replacing per-request writes with batches or streams where contracts allow.
- Rate limits/circuit breakers when a cache shard reaches threshold.
- Moving hot keys to specialized architectures with dedicated limits and telemetry.

Never use a cache to mask an invariant-bearing hot write without durable design. For example, incrementing inventory only in cache and flushing lazily can lose data on node crashes if there is no durable source and recovery process.

## 17. Multi-Tenant Fairness: Preventing Noisy Neighbors

Another facet of skew is Tenant A's workload exhausting queues, workers, and connection pools, slowing Tenant B despite B sending very little traffic.

Design controls:

- **Per-tenant rate limits:** max rate or request budget per tenant.
- **Per-tenant concurrency limits:** one tenant cannot consume all threads, connections, or worker slots.
- **Weighted fair queuing:** allocate slots by service tier/contract with a system-wide cap.
- **Bulkheads:** isolated pools or queues per workload class to curb failure propagation.
- **Hot-tenant isolation:** route large tenants to dedicated worker pools/shards.
- **Backpressure:** return 429/503 per contract or enqueue with bounded capacity rather than accepting endlessly.

Illustrative policy:

~~~text
Tenant GOLD:   800 requests/second, max 120 concurrent
Tenant BASIC:  100 requests/second, max  20 concurrent
Global:      3,000 requests/second, max 500 concurrent
~~~

Numbers are illustrative and must align with capacity plans/SLAs. Per-instance rate limits do not enforce **system-wide** per-tenant quotas when a tenant's traffic hits multiple instances. Design coordinated budget sharing or declare acceptable error margins.

### Rate Limits Are Protection, Not the Sole Solution

If a legitimate tenant contractually needs 2,000 requests/second, slashing its quota to 100 to hide capacity problems is inappropriate. Evaluate how to add capacity or distribute load; rate limiting enforces boundaries and fairness, not a substitute for capacity planning.

## 18. Changing Bucket Counts and Versioning Routing Functions

Initially `P42` has 4 buckets. When scaling to 16 buckets, `hash(operationId) mod bucketCount` shifts the mapping for many operations. Retries of older operations could hit new buckets, causing duplicates or missing prior state.

Design **mapping versions**:

~~~text
Routing policy v1:
  bucketCount=4
  operation P-17 -> P42:v1:b2

Routing policy v2:
  bucketCount=16
  operation P-18 -> P42:v2:b11
~~~

An operation must keep the mapping recorded at creation. Store `routingVersion` and `bucketId` in commands/events or an operation ledger. On retry, read the recorded routing decision rather than recomputing from new config.

### Safe Migration Process

1. **Observe:** identify hot keys, capacity, backlogs, and correctness invariants.
2. **Prepare schema:** support both old and new routing versions along with corresponding read/merge logic.
3. **Deploy compatible readers:** consumers can process data from both versions.
4. **Controlled writer cutover:** new operations use v2; older operations use recorded mappings.
5. **Validate data:** counts, checksums, ledgers, reconciliation, lag, and invariants.
6. **Monitor mixed state:** run with both routing versions active per policy.
7. **Retire old version:** only after no operations need retries, historical data is processed, and the rollback window closes.

Never assume **dual-writes** into both buckets are harmless. If both writers trigger independent side effects, revenue or inventory can double. If dual-write is needed during migration, designate one authoritative source, enforce idempotency, and verify consistently.

## 19. Dynamic Hot Keys: Automated Detection and Handling

Sometimes hotspots shift over time: product A goes viral this minute, campaign B kicks off the next. Automated detection is possible, but must avoid endless self-reconfiguration loops.

A control loop:

~~~text
Per-key / per-partition telemetry
               |
               v
  Hot-key detector (time window)
               |
               v
 Evaluate load, SLO, confidence
               |
               v
  Choose reversible action
      /       |        \
   Cache    Isolate   Change routing
      \       |        /
               v
  Monitor outcome + cooldown
~~~

### Anti-Oscillation Design

- Use distinct activation and deactivation thresholds (hysteresis) to prevent rapid toggling.
- Enforce minimum windows, sustained detection criteria, and post-action cooldowns.
- Cap the number of keys split automatically and maximum bucket counts.
- Pause automation when telemetry is missing, data errors occur, lag spikes abnormally, or consistency boundaries are uncertain.
- Record mapping versions, timestamps, human/automation actor, and rollback plans.
- Prefer reversible **read caching** before changing write routing on critical data.

Do not automatically salt every high-CPU key: CPU might come from a bad query or one expensive operation, not distributable traffic.

## 20. End-to-End Architecture Example: Flash Sale on Product P42

An e-commerce system:

~~~text
Users -> Gateway -> Catalog API -> Cache -> Catalog DB
                 |
                 +-> Order API -> Inventory -> Inventory DB
                                    |
                                    +-> Inventory events -> Broker
                                                |
                                                v
                                         Analytics Consumer
~~~

During the flash sale, P42 receives:

- 15,000 view requests/second.
- 1,500 reservation requests/second.
- 1,500 inventory events/second.
- Most events carry `productId=P42`.

Routing everything by `productId` risks simultaneous hot cache keys, hot inventory rows, and hot Kafka partitions.

### 20.1. Catalog Layer: Solving Hot Reads

Cache product pages/metadata with controlled versions or TTLs. Use single-flight on cache misses; use CDNs for stable public content. If prices can change, define explicit freshness and invalidation policies. The goal is cutting real hits on Catalog DB without losing price-update capability.

### 20.2. Inventory Layer: Solving Hot Writes

Measure lock waits, DB CPU, and reservation latency. First optimize atomic updates, transaction duration, and admission limits. If still insufficient, evaluate splitting inventory quotas into buckets/escrow preserving total inventory invariants and handling token transfers.

### 20.3. Event Layer: Choosing Properly Scoped Keys

If events feed view/order-count analytics, they can use `orderId` or `eventId` to spread across partitions and aggregate by `productId`. If events drive reservation state transitions, keep ordering per `reservationId`/corresponding aggregate. Never force all P42-related events onto one partition unless they truly need a single sequential queue.

### 20.4. Tenant Fairness Layer

If the flash sale belongs to Merchant A, apply quotas and bulkheads so Merchant B/C requests do not stall in shared pools. Dedicated capacity can be allocated for major campaigns, with cost measured and controlled.

### 20.5. Correctness After Splitting Load

Critical assertions:

- `reserved + sold + available` never exceeds valid stock per model.
- One `orderId/reservationId` never claims two tokens across retries.
- Replayed events never double-count statistics or inventory deductions.
- Order/reservation states never regress from late-arriving events.
- Bucketed request distribution improves; backlogs drain when load drops.
- Other merchants suffer no SLO breaches from one campaign.

## 21. Designing Skewed Load Tests

If a load test sends 10,000 requests/second choosing keys uniformly at random across a million keys, it fails to reproduce real hotspots. Generate data matching appropriate distributions.

### 21.1. Load Profiles

| Profile | Key Distribution | Objective |
|---|---|---|
| Uniform | Roughly equal requests across many keys | System baseline |
| Single hot key | One key receives most traffic, e.g., 60% | Test single-partition/row bottleneck |
| Multi-hot heavy tail | Top few keys dominate traffic | Test hashing, caching, fairness, and scaling |
| Moving hotspot | Hot key shifts across time windows | Test detection, cooldowns, and migration |
| Bursty campaign | Rapid surge then drop | Test queues, backpressure, recovery |

Example test stream with 100,000 logical requests:

~~~text
60,000 requests  -> product P42
10,000 requests  -> product P17
30,000 requests  -> 1,000 other products
~~~

If a request targets P42 and needs a distinct idempotency key, generate a stable ID per logical operation. For retry tests, resend **the same** operation ID rather than generating a fresh ID each time.

### 21.2. Skew Generation Pseudocode

~~~text
function chooseBusinessKey(rng):
    p = rng.nextDouble()

    if p < 0.60:
        return "P42"

    if p < 0.70:
        return "P17"

    return "P" + chooseOneOfOtherProducts(rng)
~~~

This is a specific test-defined distribution, not an assumption that production data is strictly 60/10/30. Seed the generator for reproducibility; pair per-key/partition metrics with data correctness assertions.

### 21.3. Test Metrics

- Total and per-hot-key request throughput.
- p50/p95/p99 latency by hot/normal key or tenant.
- Timeout, 429/503, retry, and queue-rejection rates.
- Partition/shard max/mean load, p95, and backlog.
- Lock waits, DB contention, consumer lag, connection pool saturation.
- Cache hit/miss rates and actual DB reads.
- Final record/side-effect counts matching unique operations.
- Backlog recovery time after burst stops.
- CPU/memory/network costs and actual replicas/buckets required.

A test fails if aggregate throughput climbs while a small tenant still stalls or inventory is oversold.

## 22. Testing Bucketing Correctness

Separate performance measurement from invariant checks.

### 22.1. Deterministic Routing

For the same `operationId`, routing must yield the same bucket while `routingVersion` is unchanged. Retries and redeliveries must use the recorded mapping. Property-test thousands of `operationId`s to verify buckets fall in `[0, bucketCount-1]` and mapping is deterministic.

### 22.2. Reasonably Balanced Distribution

Across many well-distributed operation IDs, bucket histograms should stay within test balance tolerances. Do not demand **exact** equality across buckets; hashing does not guarantee identical counts on finite samples.

### 22.3. Concurrent Writes

Have many workers place reservations for P42 across buckets concurrently. Test against a real DB to confirm atomic conditional updates, unique idempotency records, and non-negative token totals.

### 22.4. Crashes, Timeouts, Replays

Inject a crash after DB commit but before event ACK; redelivery must not deduct a second token. Inject a timeout after provider acceptance and retry with the same key; verify side effects do not duplicate.

### 22.5. Routing Version Migration

Create operations at `bucketCount=4`, raise config to 16, and retry old operations. The system must process them via v1 mapping or equivalent lookup. As new operations use v2, aggregators must still compute accurate totals.

### 22.6. Ordering and Gaps

Send events for the same reservation in sequence order `[2,1,3,2]`. The system must respond per contract: hold gaps, apply sequentially, ignore replays, and never regress state version. For independent events like page views, commutative addition works while still handling duplicates to required accuracy.

## 23. Operational Playbook During a Hotspot Outage

A concise playbook prevents panicked partition/shard changes:

**Step 1 — Verify impact.** Identify affected services, tenants, keys, and SLOs. Check whether this is a single-key issue or a shared dependency failure.

**Step 2 — Measure the bottleneck.** Inspect top-key distributions, shard/partition loads, queue lag, DB lock waits, and saturation. Locate the critical path before scaling.

**Step 3 — Relieve immediate pressure.** For reads, boost controlled caching/coalescing; for writes, apply admission control/bounded queues; for tenants, enforce contractual quotas. Prevent retry storms from worsening load.

**Step 4 — Choose structural fixes.** If ordering is only per-order, change key from merchant to order; if a hot row holds invariants, consider quota buckets or a capacity-bounded single writer; if hot reads, replicate/cache.

**Step 5 — Stage with real skew.** Do not benchmark uniform loads alone. Test retries, duplicates, out-of-order events, and invariant checks.

**Step 6 — Controlled rollout.** Canary by key/tenant groups; monitor mapping versions and capacity. Keep a rollback path that never duplicates effects.

**Step 7 — Measure after change.** Compare p99 latency, max/mean partition load, backlog drain, fairness, and cost. If load merely shifts to a new bottleneck, revise the plan.

**Step 8 — Document.** Record root cause, key distributions, alert thresholds, routing policy owner, and future bucket-scaling procedures.

## 24. Common Architectural Mistakes

**Scaling pods without changing key distribution.** If all requests hash to one partition/row, new pods may sit idle. Measure the bottleneck first.

**Monitoring average CPU instead of percentiles and top partitions.** One saturated node hides behind a 25% cluster average. Collect max/mean and per-key/per-shard telemetry.

**Hashing a business key and expecting the hot key to split.** Hashing a fixed key always produces one output under the same routing policy. Use sub-keys/buckets or shift aggregate boundaries where allowed.

**Randomly salting on every retry.** Operations can hit different buckets and create duplicates. Use stable IDs, versioned mappings, and idempotency.

**Splitting writes without designing aggregation/consistency.** Striped page-view counters differ from escrow inventory; never apply identical semantics blindly.

**Changing partition keys while forgetting event ordering.** If consumers need strict order, salting can break workflows. Pick proper aggregate boundaries and keep version/gap handling.

**Auto-changing bucket counts under load without versioning.** Older operations may route differently on retries. Record mapping versions, especially for non-idempotent side effects.

**Putting every business key in metric labels.** Cardinality grows out of control. Use protected top-N/aggregations/traces.

**Infinite caching for freshness-sensitive data.** Prices, inventory, and permissions need dedicated consistency/freshness contracts.

**Letting one tenant exhaust shared connection pools.** Adding shards does not solve application-tier fairness. Use quotas, bulkheads, and fair scheduling.

**Scaling on metrics that trigger feedback loops.** Dynamic hot-key re-routing without hysteresis and cooldowns causes instability.

**Forgetting post-incident reconciliation.** Even with high throughput, duplicate reservations or lost events cause business failures.

## 25. Design Checklist

When a hot key appears, answer:

1. Which key drives routing: product, merchant, tenant, order, or account?
2. What percentage of peak traffic do the top 1/top 10 keys represent?
3. Is the bottleneck in cache, DB rows, indexes, shards, broker partitions, consumers, or worker pools?
4. Do operations have uniform cost, or do certain keys trigger much heavier work?
5. Can origin load be reduced via caching, batching, coalescing, or async processing?
6. What requires ordering: all events of a merchant, or only one order/reservation?
7. Can keys split by sub-entity without violating aggregate invariants?
8. If bucketing, are aggregation math and quota allocation safe under concurrency/replays?
9. Do retries retain the same routing version and idempotency key?
10. When changing bucket counts, can legacy data be read/migrated safely?
11. Are unrelated tenants protected via quotas/bulkheads?
12. Does observability expose partition/shard load and backlog along the right dimensions?
13. Have benchmarks run with skew, bursts, and moving hotspots instead of uniform traffic alone?
14. Is there a rollback plan that neither drops data nor duplicates side effects?
15. Does an owner manage routing algorithms, version mappings, and hot-tenant operations?

These questions identify **the simplest solution that still satisfies business correctness**. Not every service needs sharding/salting if caching or query tuning already handles most load.

## 26. Practical Exercises

### Exercise A — Skewed Read Key Distribution

A system receives 24,000 read requests/second, of which one product accounts for 14,400 requests/second. It has 24 shards hashed by `productId`. Each shard handles at most 2,000 read requests/second before latency spikes. Explain why adding shards is insufficient, and propose caching/single-flight/read-replicas with tests confirming real DB QPS drops.

### Exercise B — Hot Kafka Partition

One large merchant generates 80% of events, and all events use `merchantId` as the key. Each order has its own state machine, with no total order required across orders. Choose an alternative key, explain per-order ordering preservation, retry-topic handling, and a test measuring per-partition lag and balance.

### Exercise C — Distributed Counter

Design 16 buckets counting P42 views. Write a bucket-selection function from a stable `eventId`; describe aggregation, duplicate handling, changing bucket counts, and testing a crash after commit before ACK.

### Exercise D — Bounded Inventory

A product has 800 units split into 8 initial buckets. Design allocation and atomic reservations preventing overselling, avoiding double-claimed tokens across retries, and returning tokens when orders cancel. List scenarios requiring DB transactions and reconciliation.

### Exercise E — Noisy-Neighbor Tenant

Tenant A sends 3,000 requests/second while Tenants B/C send 50 requests/second each. All three share 100 worker slots. Build quota/concurrency/fair-queueing policies and verify B/C p99 never breaches SLOs when A surges, rather than checking aggregate throughput alone.

### Exercise F — Migrating from 4 to 16 Buckets

When changing routing policy from v1 to v2, an earlier payment operation retries 30 minutes later. Explain why recomputing `hash(operationId) mod 16` can fail, and propose a schema storing `routingVersion` plus an operation-ledger lookup strategy. Test old and new operations coexisting.

### Exercise G — Diagnosing a Hot Row

An Inventory DB averages 35% CPU, yet reservation p99 spikes to several seconds. High lock waits on one row and a nearly full connection pool are observed. Describe investigation order, transaction optimization, admission handling before considering bucketing, and criteria for choosing escrow quotas.

## 27. Conclusion

Hotspots are not merely a shortage of machines; they are **a mismatch between work distribution and data/business boundaries**. One key can generate most requests, lock a single row, stall a partition, or consume resources meant for other tenants. Hashing keys uniformly by count does not guarantee uniform actual load.

Handling them starts by **measuring top keys and bottlenecks**, then cutting origin hits via caching/coalescing, adding valid processing capacity, narrowing key scopes where business rules allow, or splitting via versioned buckets/salting. For read-mostly workloads, replication can be highly effective; for hot writes and ordered events, you must also design idempotency, quotas, versioning, transactions, and reconciliation.

Success is not merely a prettier CPU chart. A system has truly resolved hotspots when **latency and backlogs improve**, unrelated tenants remain protected, and **all data invariants hold** across concurrency, retries, crashes, redeliveries, and migrations.
