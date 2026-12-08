# Trade-offs Between Local and Shared Caches

When a microservice repeatedly reads the same product data, configuration, access permissions, or computed results, a **cache** can reduce latency and relieve load on databases or downstream services. Yet choosing between keeping the cache in each process's memory or in a shared caching system is not merely deciding "which is faster." The two choices differ in **sharing scope, consistency, availability, cost, scalability, access control, and operations**.

A **local (in-process) cache** stores data inside an application instance's memory; reads usually require no network trip. A **shared (distributed) cache** stores data in a separate cache service—such as Redis or Memcached—so multiple instances can access the same logical data space. Some systems combine both into an **L1/L2 cache**.

The goal is choosing an architecture aligned with data traits and business needs, understanding trade-offs when caches fail or data mutates, and putting safeguards in place against common failures such as stampedes, stale data, and cache outages.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe the read/write paths of local caches, shared caches, and two-tier models.
2. Compare cache hit latency, network hops, data duplication, memory efficiency, and operational costs.
3. Explain why adding replicas can lower local cache hit ratios or amplify warm-up effects.
4. Distinguish TTL, eviction, invalidation, cache-aside, write-through, write-around, and write-behind.
5. Design consistency contracts for mutable data: allowed staleness, update points, and invalidation rules.
6. Defend against cache stampedes, hot keys, cache penetration, negative caching, and thundering herds.
7. Assess the risk of introducing Redis/shared cache as a new dependency on the request path.
8. Instrument hit/miss, load latency, memory pressure, and freshness metrics for evidence-based decisions.
9. Choose local, shared, or L1/L2 caching for a concrete microservices scenario.

## 2. Where does a cache sit in the system?

Consider an e-commerce system with four services:

~~~text
                     +----------------+
                     |  API Gateway   |
                     +--------+-------+
                              |
                              v
                +-------------+-------------+
                |        Catalog API        |
                |      Pod A / Pod B        |
                +-------------+-------------+
                              |
                 +------------+------------+
                 |                         |
                 v                         v
          Product Database          Pricing Service
                                          |
                                          v
                                      Database
~~~

`GET /products/{id}` may be called thousands of times for popular products; list prices and descriptions rarely change, whereas stock fluctuates constantly. Caching all three fields inside a single object with a long TTL cuts queries but can serve wrong stock counts. Architectures often need to **separate data by update characteristics**.

Questions to answer before choosing a cache type:

- What data is cached? Product records, catalogs, access policies, prices, inventory, or computed results?
- How often is it updated, and which service owns it?
- What is the maximum acceptable staleness?
- What is the read/write ratio, and does key access skew heavily toward a few hot keys?
- Must a request always read the exact latest value?
- When the cache fails, can the system fall back to the source of truth or must it reject requests?
- How much load do cache misses place on the database or downstreams?
- Are there sensitive data, tenant isolation, or geographic boundary constraints?

**A cache is not the source of truth** unless a system deliberately builds a data store with dedicated durability contracts. Seeing a key in Redis or Caffeine does not prove it is fresh, valid, or authorized.

## 3. Local cache mechanics

A local cache lives inside a single process:

~~~text
Client
  |
  v
Load Balancer
  |
  +--> Catalog Pod A ----> Local Cache A ----\
  |                                          |
  +--> Catalog Pod B ----> Local Cache B ----+--> Catalog Database
  |                                          |
  +--> Catalog Pod C ----> Local Cache C ----/
~~~

Each Pod has its own memory space. Key `product:42` can sit in Pod A while missing in Pod B; when Pod B serves a request, it must load from the database. When Pod A restarts, Cache A is lost while B and C keep theirs.

### Advantages

- **Fast access:** reads from process RAM without a network hop to a cache server.
- **Fewer dependencies:** no separate cache server or external connection needed per read.
- **Lower network load:** local hits generate zero traffic toward Redis or the DB.
- **Survives shared-cache outages:** if local data remains valid and policy allows, it buffers impact.
- **Simple for service-internal data:** small lookup tables, fixed schemas/metadata, or nearly immutable config.

### Limitations

- **Duplicated data across replicas:** 10 Pods holding the same hot keys multiply memory consumption.
- **Divergence across instances:** Pod A receives an update while Pod B remains un-invalidated, making responses depend on routing.
- **No cross-Pod hit sharing:** adding replicas can drop hit ratios during cold starts or across wide key spaces.
- **Cold starts and restarts:** each instance warms its own cache; rolling updates can trigger concurrent DB load.
- **JVM heap / GC pressure:** large caches inflate memory footprint and risk GC pauses or OOMs.
- **Hard cluster-wide invalidation:** broadcasting events to every instance can lag, drop messages, or miss newly booted Pods.

Local caching is not broken merely because it lacks global consistency; it fits when the system has **a freshness contract allowing eventual consistency** or data is insensitive to exact update timing.

## 4. Shared cache mechanics

A shared cache is a dedicated service accessed by many clients:

~~~text
           Catalog Pod A ---\
           Catalog Pod B ----+----> Shared Cache Cluster ---> Catalog DB
           Catalog Pod C ---/
~~~

All Pods query the logical key `catalog:product:42`. Once Pod A populates the shared cache, Pod B reuses it. Deployments can be single-node, primary/replica, sharded clusters, or managed services; topology directly shapes latency and consistency.

### Advantages

- **Shared read hits:** replicas avoid reloading the same key independently.
- **Clear invalidation point:** updating or deleting one key in the shared cache affects subsequent reads from any client.
- **Centralized capacity management:** memory budgets and eviction policies are managed at the cache cluster level.
- **Effective for large keysets:** multiple service instances share one warm working set.
- **Decouples cache lifecycle from Pods:** Pod restarts do not wipe cached state.
- **Centralized observability:** inspect hits, misses, memory, ops, network, and evictions on the cache server.

### Limitations

- **Network hops:** every cache lookup goes through connection pools, networking, and server processing; p99 suffers if caches or networks slow down.
- **New critical-path dependency:** cache outages, timeouts, or pool exhaustion can impact many requests simultaneously.
- **Operational overhead:** HA, backups where needed, failovers, TLS, auth, patching, topology, sharding, capacity, and on-call.
- **Hot keys / hotspots:** a single key or shard can attract extreme load and bottleneck.
- **Does not automatically ensure strong consistency:** TTLs, failovers, replica lag, and DB-vs-cache sync races remain.
- **Sensitive data crosses the network:** requires access control, encryption, tenant isolation, and retention policies.

A shared cache may serve multiple services, yet must never become a **shared database lacking clear schema and lifecycle ownership**. In particular, never let Service A overwrite Service B's cache entries and assume everything stays consistent.

## 5. Comparing both options across design criteria

| Criterion | Local cache | Shared cache |
|---|---|---|
| Hit latency | Usually very low, in-process lookup | Adds network + client/server processing |
| Network dependency | None on hits | Required on every cache access |
| Memory | Duplicated across replicas | Centralized; small client overhead |
| Cross-replica hit sharing | No | Yes |
| Pod restart impact | Pod loses its local cache | Shared cache survives while cache cluster lives |
| Cross-instance invalidation | Needs TTL/events/broadcasts or other strategies | Delete/update shared key; races/replica lag remain |
| Scalability | Scaling app Pods multiplies total cache RAM | Cache scales independently; needs sharding/HA |
| Fault isolation | Failures stay scoped to a Pod, easy fallback | Cache outage can hit many services at once |
| Observability | Must aggregate metrics across instances | Both client-side and cache-server metrics |
| Security | Secrets/data sit inside each process's memory | Data traverses networks and shared infra |
| Best fit | Small/hot keys, rarely changing data, short TTLs, ultra-low latency | Many replicas, large shared keysets, cross-process reuse |
| Complexity | Simple setup, cross-Pod consistency is hard | Heavier infrastructure; cache & consistency logic still needed |

Neither option always wins. Measure under realistic workloads—including scaling replicas, traffic shifts, faults, and active updates.

## 6. Distinguishing hit ratio, latency, and cost

**Hit ratio** is the fraction of lookups served by the cache. It matters, yet a high hit ratio helps little if cache lookups are slow or serialization/deserialization burns excessive CPU.

For a single cache tier:

~~~text
H = cache hits / total cache lookups

Approximate expected latency:
E[T] = H × T_hit + (1-H) × (T_miss_lookup + T_origin)
~~~

This formula is illustrative; real latency includes queueing, concurrency, serialization, timeouts, tail latency, and retries. Define clearly whether `T_hit` covers full successful lookup time or only cache processing to avoid double-counting.

### Local vs. shared example

Suppose the source of truth is a database taking 40 ms for a typical read.

- Local hit: 0.2 ms; measured local hit ratio = 65%.
- Shared hit: 2.5 ms; measured shared hit ratio = 90%.
- On miss, lookup checks cache then queries DB; ignore network jitter for illustration.

Approximate calculation:

~~~text
Local:  0.65 × 0.2 + 0.35 × (0.2 + 40)
      = 0.13 + 14.07 = 14.20 ms

Shared: 0.90 × 2.5 + 0.10 × (2.5 + 40)
      = 2.25 + 4.25 = 6.50 ms
~~~

Even though individual local hits are faster, the shared cache achieves a lower **overall average latency** by sharing far more hits across Pods. These hit ratios are hypothetical; compare meaningfully only on measurements from identical workloads.

Conversely, for a lookup table of a few hundred rarely changing keys sitting in every Pod, near-100% local hit ratios let local caching win cleanly—without operating Redis at all.

### Easily overlooked costs

- **Memory duplication:** replica count × local cache footprint.
- **Network cost:** bytes and requests to shared caches, plus cross-zone transfer charges.
- **Compute:** serialization/deserialization, compression, key hashing, client pools, JVM GC.
- **Operations:** HA, monitoring, patching, backups, and on-call burden.
- **Cold starts:** DB spikes when many Pods or cache clusters restart.
- **Freshness failures:** business damage from serving stale data can outweigh cache savings.

## 7. Impact of scaling out and traffic distribution

A local cache has no idea another Pod already loaded a key. Scaling from 2 to 20 replicas:

1. Total RAM used for caching scales roughly with Pod count.
2. Hot keys are replicated 20×—good for read latency, expensive in memory.
3. Under random load balancing, each Pod needs enough traffic to warm its keyset.
4. Newly launched Pods suffer high miss rates during startup.
5. Burst autoscaling can make new Pods query the DB for identical keys simultaneously.
6. Concurrent code versions during rollouts can share key names while expecting different schemas.

**Session affinity / sticky routing** sometimes improves local hit ratios, yet causes load skew, hurts failover, and couples request routing to caching. Never rely on sticky routing alone for cache consistency.

Shared caches eliminate duplicated loads across Pods, yet can suffer **hot shards** as replicas scale. The bottleneck shifts from app instance RAM to networking, cache-server CPU, and hot-key distribution.

## 8. Cache keys are part of data design

Keys must accurately identify the cached payload and every parameter affecting output.

Examples:

~~~text
catalog:v3:product:42
pricing:v2:region:vn:sku:ABC123
settings:v1:tenant:T42:feature:F01
inventory:v2:warehouse:W03:sku:ABC123
~~~

Good keys include:

- Clear namespace/prefix preventing cross-service collisions.
- Schema or logical version for safe payload evolution.
- All output-varying dimensions: region, locale, currency, tenant, feature cohort.
- Bounded length, with zero raw secrets or PII.
- Canonicalized values: consistent casing, encoding, and parameter ordering.
- Lifecycle rules: creator, updater, TTL, and invalidation triggers.

**Omitting tenant from keys** causes cross-tenant leaks. **Stuffing full URLs containing tokens into keys** leaks credentials into cache metrics, command logs, or dumps. If sensitive IDs must inform keys, use controlled tokenization or surrogate identifiers—never assume raw hashes automatically anonymize inputs.

### Splitting data by freshness requirements

Never lump a slowly changing description, intra-day changing price, and second-by-second stock count into one long-TTL "product page" entry. Split them:

~~~text
catalog:product:42      -> name, description, images    longer TTL
pricing:sku:42          -> conditional pricing          medium TTL
inventory:sku:42:W01    -> stock quantity               very short TTL / bypass
~~~

Payment authorization and stock commitments must query and lock at the source of truth via proper transactions or consistency protocols. Displayed stock cache must never authorize overselling.

## 9. TTL, expiration, eviction, and invalidation

These terms are related yet distinct:

- **TTL (time to live):** maximum validity lifetime measured from a reference event, typically write time.
- **Expire after write:** expires a fixed time after the last write.
- **Expire after access:** extends lifetime on reads; useful for some workloads, risky for keeping hot stale entries alive without a separate freshness ceiling.
- **Eviction:** removing keys to free capacity under size limits, memory pressure, or replacement policies.
- **Invalidation:** actively deleting or invalidating keys when business events render them obsolete.
- **Refresh:** reloading from the source of truth, either synchronously or asynchronously.

TTL is an **approximate bound on staleness**, not a guarantee of freshness. Across multi-tier caches where TTLs start at different instants, data can stay stale longer than expected. Random TTL jitter prevents synchronized expiry, though freshness bounds must still hold.

### When is TTL alone enough?

Simple TTL suffices when:

- Data changes infrequently and staleness is acceptable.
- The origin handles periodic reloads comfortably.
- All consumers agree to the freshness contract.
- Serving stale data breaks neither security nor business correctness.
- Immediate revocation (e.g., locking accounts or revoking permissions) is not required.

For example, revoking permissions demands stricter verification/invalidation. Long-TTL authorization caches can keep granting access after permissions were stripped.

## 10. Common read/write patterns

### 10.1. Cache-aside (lazy loading)

The application checks cache first; on miss, fetches from the origin and populates cache:

~~~text
read(key):
    value = cache.get(key)
    if value exists and valid:
        return value
    value = database.read(key)
    cache.set(key, value, ttl)
    return value
~~~

Pros: caches only requested data; works cleanly for both local and shared caches. Cons: misses pay origin latency; cached data can go stale; hot-key misses trigger stampedes. Define behavior for "not found," timeouts, and exceptions—never cache errors as valid responses.

### 10.2. Write-through

The application updates both source and cache in the write path under a designed consistency protocol. Calling it "write-through" does not magically make two separate systems an atomic transaction. Analyze what happens if the cache write succeeds while the DB write fails, or vice versa.

### 10.3. Write-around

Writes go solely to the source of truth, either invalidating the cache or letting TTL expire; suitable for write-heavy, read-rarely data. Without invalidation, stale data lingers until TTL expires.

### 10.4. Write-behind / write-back

Writes hit cache first and sync asynchronously to the origin later. Cuts write latency at the risk of data loss if the cache crashes before flushing. Use only when durability/replay, ordering, failure recovery, and correctness are rigorously designed; never use as a default optimization for money or orders.

### 10.5. Read-through and refresh-ahead

A library or cache service transparently loads misses for the application. Refresh-ahead reloads hot keys before expiry, eliminating miss latency at the cost of background compute and potentially reloading unused entries. Cap concurrency, handle errors, and avoid overloading the origin with refreshes.

## 11. Invalidation: the biggest gap between local and shared

Suppose Catalog Service updates product `42`'s description:

~~~text
T0: Database product 42 = "Blue Shirt"
T1: Pod A cache = "Blue Shirt"
T1: Pod B cache = "Blue Shirt"
T2: Database product 42 changes to "Navy Shirt"
T3: Pod A receives invalidation and deletes key
T4: Pod B has not received the event yet
T5: Request hitting A -> "Navy Shirt"
T6: Request hitting B -> "Blue Shirt"
~~~

Local caches need a mechanism so every Pod learns of updates:

- Wait for TTL expiration.
- Broadcast invalidation events via a broker/pub-sub.
- Use shared versions/epochs to reject older entries.
- Or tolerate temporary divergence per freshness contract.

Shared caches let one deletion apply across all clients sharing that cache, yet races between DB updates and cache writes remain. Example:

~~~text
T1 Reader R misses cache, reads old DB version V1
T2 Writer W commits new DB version V2
T3 Writer W deletes cache key
T4 Reader R writes V1 into cache (loaded before W committed)
T5 Subsequent requests read V1 even after the update completed
~~~

This is a **stale repopulation race**. Deleting cache after DB commit helps, yet does not eliminate every race. Mitigations by strictness:

- TTL bounds how long stale entries can survive.
- Embed record/schema versions in keys or values.
- Compare versions on cache write so older versions cannot overwrite newer ones.
- Attach source revisions/ETags to cached values.
- Use per-key ordered events and versioned updates/invalidations.
- On strict-correctness paths, verify the source of truth inside the transaction.

**A single `DEL` command is not strong consistency across a database and a cache.**

## 12. Pub/sub invalidation for local caches

A hybrid approach keeps L1 local caches per Pod while a broker pushes invalidations:

~~~text
Product update
   |
   v
Database commit
   |
   v
Outbox / Event publisher
   |
   +--> Pod A: invalidate product:42
   +--> Pod B: invalidate product:42
   +--> Pod C: invalidate product:42
~~~

Risks:

- Restarting or offline Pods miss events over non-durable pub/sub.
- Events can lag or arrive out of order across partitions.
- Two running app versions may use incompatible cache keys or schemas.
- Publisher success does not guarantee every Pod applied the invalidation.
- A slow subscriber keeps serving stale data until caught up.
- A broker outage leaves all Pods without invalidations.

Boost reliability by pairing TTLs, versioned events, outboxes, replays, or epoch/revision checks where supported. If data **must never be stale after revocation**, verify permissions at the authoritative source or dedicated control plane—never rely solely on eventual-consistency events.

## 13. Two-tier model: L1 local + L2 shared

Two tiers pair local speed with shared cross-Pod coverage:

~~~text
            +------------------+
Request --->| App Pod          |
            |  L1 Local Cache  |
            +---------+--------+
                      | L1 miss
                      v
            +------------------+
            | L2 Shared Cache  |
            +---------+--------+
                      | L2 miss
                      v
            +------------------+
            |  Database/API    |
            +------------------+
~~~

Flow:

~~~text
get(key):
    v1 = L1.get(key)
    if L1 hit and still acceptable:
        return v1

    v2 = L2.get(key)
    if L2 hit:
        L1.set(key, v2, shortTTL)
        return v2

    v3 = source.load(key)
    L2.set(key, v3, longTTL)
    L1.set(key, v3, shortTTL)
    return v3
~~~

Example TTLs: L1 = 5 s, L2 = 60 s. These are illustrative only: for permissions, inventory, or sensitive prices, use shorter TTLs or bypass based on correctness requirements.

### Benefits

- Most hot reads finish locally at maximum speed.
- Newly launched Pods warm from L2 instead of hitting the DB.
- L2 cuts redundant origin loads for keys shared across Pods.
- Short-lived local stale fallback can soften L2 outages if policy permits.

### Price to pay

- Data can go stale in **both L1 and L2**.
- Invalidations must target L2 and L1 with clear ordering/semantics.
- Adds app RAM overhead plus cache cluster operational cost.
- Even when L2 has V2, Pod A's L1 may serve V1 until L1 TTL expires or invalidation arrives.
- Metrics must separate L1 hits, L2 hits, and origin loads.
- Higher code and failure-mode complexity; do not default to L1/L2 for every service.

### Two-tier expected latency formula

Let:

- `p1`: L1 hit probability.
- `p2`: L2 hit probability **given an L1 miss**.
- `t1`: L1 lookup duration.
- `t2`: L2 lookup duration after an L1 miss.
- `to`: origin lookup duration when both miss.

Under steady mean durations, approximately:

~~~text
E[T] ≈ t1 + (1-p1) × t2 + (1-p1) × (1-p2) × to
~~~

Example with `p1=0.70`, `p2=0.80`, `t1=0.2 ms`, `t2=3 ms`, and `to=45 ms`:

~~~text
E[T] = 0.2 + 0.30×3 + 0.30×0.20×45
     = 0.2 + 0.9 + 2.7
     = 3.8 ms
~~~

The double-miss probability is `0.30 × 0.20 = 0.06`, meaning roughly 6% of reads reach the origin here. This is a **mean**, not reflecting p99 or queueing when thousands of requests miss simultaneously.

## 14. Java: local caching with Caffeine

Caffeine is a popular JVM local caching library. The snippet below shows cache-aside with maximum size and TTL:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

import java.time.Duration;

public final class ProductLookupService {
    private final ProductRepository repository;

    private final Cache<String, ProductDto> cache =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofMinutes(2))
                    .recordStats()
                    .build();

    public ProductLookupService(ProductRepository repository) {
        this.repository = repository;
    }

    public ProductDto findProduct(String productId) {
        String key = "product:" + productId;
        return cache.get(key, ignored ->
                repository.findProduct(productId));
    }

    public void onProductChanged(String productId) {
        cache.invalidate("product:" + productId);
    }

    public interface ProductRepository {
        ProductDto findProduct(String productId);
    }

    public record ProductDto(
            String id,
            String name,
            long priceInMinorUnit) {
    }
}
~~~

This is illustrative code; real projects need the Caffeine dependency, null/missing product handling, exception handling, and domain rules. Caffeine's loader coordinates concurrent loads per key within one cache instance when using its loading API, yet **does not coordinate across separate Pods**.

Watch-outs:

1. `maximumSize(10_000)` bounds entry count approximately, not bytes. Oversized entries can still pressure the heap.
2. `expireAfterWrite` bounds age from write time; it never learns of DB updates unless invalidation runs.
3. `onProductChanged` clears only the local instance's cache. Multi-instance setups need broadcast invalidation or TTLs.
4. When the repository does not find a product, decide on negative caching to prevent missing-key floods from hitting the DB repeatedly.
5. `recordStats()` exposes useful metrics; export them via monitoring rather than logging every key.
6. Never cache mutable objects that callers can mutate in place; prefer immutable DTOs such as Java `record`s.

In Spring Boot, Spring Cache integrates with Caffeine or Redis via appropriate `CacheManager` beans. Still, adding `@Cacheable` **does not automatically solve** tenant-scoped keys, right-sized TTLs, cross-instance invalidation, or write consistency.

## 15. Shared cache: conceptual cache-aside with Redis

A typical shared-cache flow:

~~~text
GET product:42
  |
  +--> Redis GET "catalog:v3:product:42"
         |
         +-- hit --> deserialize -> return
         |
         +-- miss --> repository.load(42)
                       |
                       v
                    serialize
                       |
                       v
                Redis SET key value EX 120
                       |
                       v
                     return
~~~

Pseudocode:

~~~java
ProductDto getProduct(String id) {
    String key = "catalog:v3:product:" + id;

    String raw;
    try {
        raw = redis.get(key);
    } catch (CacheUnavailableException error) {
        // Per policy: query source when cache fails,
        // while shielding the source from overload.
        return repository.findProduct(id);
    }

    if (raw != null) {
        return deserializeValidated(raw);
    }

    ProductDto data = repository.findProduct(id);
    if (data != null) {
        try {
            redis.setWithTtl(key, serialize(data), Duration.ofSeconds(120));
        } catch (CacheUnavailableException ignored) {
            // Origin read succeeded.
            // Record cache-error metric; do not fail the read if policy allows.
        }
    }
    return data;
}
~~~

`CacheUnavailableException`, `redis`, `repository`, and serialization helpers are conceptual abstractions, not standalone compilable code. Real implementations configure timeouts, connection pools, binary codecs, ACLs, TLS, retries, and circuit breakers per cache client.

**Never equate a cache error with "origin returned not found."** Negative-cache only confirmed origin absences; timeouts and 5xx errors require separate handling.

### Redis key/value practices

- Prefix keys by service and schema version.
- Never mix users or tenants when access scopes differ.
- Apply TTL at write time; avoid accidentally resetting TTL endlessly on reads/updates.
- Bound value sizes and serialization/deserialization durations.
- Use clear key namespaces for clean rollovers when schemas change.
- Never run cluster-wide key flushes recklessly during deployments or invalidations.
- Evaluate replication/failover guarantees when data requires stricter consistency.

## 16. Cache stampedes and thundering herds

Suppose hot key `product:42` expires right as 10,000 requests arrive within seconds. If every missed request queries the DB independently, the cache amplifies origin load:

~~~text
10,000 concurrent requests
          |
          v
cache miss product:42
          |
          +----> database query
          +----> database query
          +----> database query
          ...
          +----> database query
~~~

Result: growing DB queues, timeouts, retries, and cascading failures. Coordinate protections across layers.

### 16.1. Per-key single-flight in local caches

Inside one Pod, let only one request load a given key at a time; others wait or receive permitted stale values. Caffeine's `cache.get(key, mappingFunction)` computes atomically per key within a cache instance, provided loaders do not deadlock or block excessively.

Limitation: Pods A and B can still load the same key concurrently; local single-flight is not distributed coordination.

### 16.2. Jittered expirations

If 1 million keys load together at deploy with a 60-second TTL, they can expire en masse. Adding bounded jitter around 60 seconds spreads out misses. Design jitter so it **never breaches freshness contracts**—never add unbounded randomness to time-sensitive data.

### 16.3. Stale-while-revalidate

For data tolerating brief staleness:

~~~text
Fresh:        return immediately
Slight stale: return stale copy + trigger one background refresh
Too stale:    load from origin or reject per policy
~~~

Enforce a separate **hard expiry** so stale data is never served forever if refreshes keep failing. Public UI catalogs may tolerate brief staleness, whereas auth checks and financial transactions normally do not.

### 16.4. Origin load caps and distributed coordination

Across multiple Pods, distributed locks/leases or coordinators ensure only limited requests hit the origin, provided you handle expiration, node crashes, and lease ownership properly. Where correctness matters, short leases do not provide strong transactions; use fencing tokens or target-side version checks. Never trust a bare distributed lock to guarantee payment or inventory correctness.

Curb concurrent misses with:

- Token buckets / rate limits for origin loads.
- Explicit timeouts and retry budgets.
- Concurrency-bounded cache warm-ups.
- Request coalescing where appropriate.
- Conditional stale/fallback responses for eligible data.
- Load shedding instead of letting a cache outage topple the DB.

## 17. Cache penetration and negative caching

**Cache penetration** happens when traffic repeatedly queries keys missing from the source, causing perpetual misses—such as bots enumerating millions of fake `productId`s.

Mitigations:

- Validate keys early and rate-limit at edge/API layers.
- Negatively cache verified "does not exist" results with short, bounded TTLs.
- Never share cached 401/403 or authorization denials across users.
- Negatively cache only deterministic origin outcomes; never cache timeouts or 5xx errors as "not found."
- Watch cardinality and memory when many invalid keys arrive.
- If using probabilistic/Bloom filters, account for false positives and update flows when new entities are created.

Negative caching suitable for missing products may not fit newly registered user profiles, pending orders, or rapidly changing permissions. Define "not found" semantics explicitly first.

## 18. Hot keys and load distribution

Certain products, configs, or public tokens receive millions more lookups than average keys.

**Local cache:** hot keys are replicated to every Pod; reads are blazing fast while each Pod spends tiny memory and warms independently.

**Shared cache:** every Pod hammers one key on one shard. Despite high hit ratios, that cache server, connection pool, or network link bottlenecks. Mitigations include L1 local caching for hot keys, policy-compatible read replicas, request coalescing, CDNs for public payloads, or topology-aware read distribution.

Never tack random suffixes onto hot keys to "shard load" arbitrarily if your app needs clean invalidation or consistent values. Replicating a key inside a cache cluster requires matching update/invalidation and memory-cost planning.

### Matching caches to the right layer

- **CDN / HTTP cache:** closest to users, ideal for assets and public `Cache-Control`-governed responses.
- **Application local cache:** closest to business logic, great for safe hot lookups.
- **Shared cache:** cross-instance/service reuse with explicit data ownership.
- **Database buffer cache:** managed by the DBMS; never replaces all app caching.
- **Precomputed / materialized views:** suited to heavy analytical/summary queries with scheduled or event refreshes.

Before adding Redis, verify whether HTTP/CDN caching or query/index tuning solves the problem more simply.

## 19. What happens when a shared cache fails?

Redis/shared-cache failures are not ordinary "misses." They manifest as multi-second timeouts, exhausted connection pools, failovers, auth errors, or degraded partitions.

~~~text
Normal:
App -> Redis hit -> Response

Cache degraded:
App -> Redis timeout -> Database fallback -> Delayed response

Cache outage + unbounded fallback:
All Pods -> Database -> overloaded -> timeouts -> retries -> cascading outage
~~~

Decide **fail-open vs. fail-closed** per data type:

- Public catalog caches: often bypass to DB within budget, or serve bounded stale.
- Non-sensitive feature configs: short-lived local fallback if designed safely.
- Access-permission caches: never "fail open" and grant actions just because the auth cache is unreachable; fall back to an authoritative check or fail closed.
- Caches used as session stores / primary state: outages are real failures; never pretend it is a miss and return defaults.

### Fallback guardrails

1. Short cache lookup timeouts inside the request deadline.
2. Strictly bounded retries—never trigger retry storms against Redis.
3. Circuit breakers when cache endpoints fail persistently.
4. Rate limits or bulkheads capping concurrent origin fallback loads.
5. Separate cache error metrics from cache miss metrics.
6. Stale fallback with hard expiry where business allows.
7. Load shedding when the DB cannot survive uncached peak traffic.
8. When cache recovers, avoid having all Pods warm up at once.

Never assume "Redis has HA so it will never go down." HA reduces outages yet still incurs failover blips, network partitions, replication lag, and misconfigurations.

## 20. Choosing a consistency contract

Before picking local vs. shared, write explicit requirements:

| Data | Freshness hint | Cache decision |
|---|---|---|
| Public product names/descriptions | Tolerates minutes of staleness per business | Local or shared, TTL + invalidation |
| Category/navigation trees | Infrequent writes, heavy reads | Local works well; shared speeds warm-up across many replicas |
| Display prices | Short staleness tolerable; checkout revalidates | Shared or L1/L2 for display; authoritative source for commit |
| Display inventory | Changes rapidly | Short TTL or streaming updates; checkout must use transactions/reservations |
| User permissions/roles | Revocations must take effect per policy | Avoid long TTLs; verify live authoritative source on sensitive actions |
| Feature flags | Cohort-consistent updates and safe defaults | Local SDK cache + refresh/events + fallbacks |
| API rate-limit counters | Shared across replicas for global quotas | Shared counters/coordination with matching semantics |
| Session data | Shared across Pods if not stateless | Shared store with explicit durability/consistency |
| ML recommendation outputs | Tolerates lag per model version | Cache by model/cohort/tenant with TTLs and versioned keys |

These are hints, not universal rules. Legal, financial, or sensitive data may tolerate zero staleness at decision points, restricting caches strictly to UI hints backed by live source verification.

### Sessions and rate limiting are special cases

A local cache cannot enforce a cluster-wide quota across 20 Pods. Allowing 100 req/min per Pod scales effective quota with replica count. Distributed counters or centralized rate limiters enforce cluster quotas, requiring careful handling of atomicity, clocks, failovers, and fallback behavior. This is a distributed state-coordination problem, not merely raising hit ratios.

## 21. Consistency on updates: designing the write path

Suppose Order Service updates order status:

~~~text
Order DB: status PENDING -> PAID
Cache:    order:123
~~~

A common flow updates the DB inside a transaction and invalidates cache post-commit. However:

- If invalidation fails, stale entries survive until TTL.
- If a reader loaded stale state and writes it back after invalidation, staleness resurrects.
- If invalidation publishes before DB commit, consumers can reload pre-commit state.
- If events duplicate, handlers must be idempotent.
- If messages arrive out of order, older events must not overwrite or mis-invalidate newer state.

For critical data, combine post-commit outboxes, per-entity versions/revisions, conditional writes, and bounded TTLs. Still, **never assume transactional atomicity across DB and Redis** without dedicated protocols. Above all, clarify which reads accept staleness and which require authoritative sources.

### Schema/version-aware invalidation

When upgrading serialization from `ProductDto v2` to `ProductDto v3`:

- Use a new key namespace like `catalog:v3:...` so new code never deserializes old payloads mistakenly.
- Let old keys age out via TTL or clean them up methodically.
- Never flush shared caches blindly across services without assessing impact.
- Never share identical keys across incompatible object layouts during rolling deployments.

## 22. Memory cost and eviction policies

A 100 MB local cache across 30 Pods consumes roughly 3 GB of aggregate RAM (ignoring overhead and skew). On heap-constrained Pods, adding local caches spikes GC pauses, OOMs, and scaling costs—even while cutting network hops and shared-cache load on hot keys.

Shared caches centralize storage, yet still add overhead for keys, allocators, replication, and persistence. Primary/replica multi-zone clusters can require several times logical dataset size in physical RAM.

### Bound by entry count or weight?

`maximumSize(10_000)` on local caches does not cap bytes when entry sizes vary widely. Consider `maximumWeight` with a proper weigher, or cap payload sizes before caching. In Redis, set memory budgets, `maxmemory` policies, and appropriate `eviction`/`no-eviction` semantics per dataset.

**Eviction is not TTL.** Valid entries get evicted when RAM fills, forcing origin reloads. Conversely, expired keys do not always return RAM to the OS immediately depending on allocator implementation. Track both expiration and eviction metrics.

## 23. Security and tenant isolation

Caches frequently hold more sensitive data than developers realize because they think of them as "temporary."

Principles:

- Never share keys for user- or tenant-dependent outputs without encoding full scope in the key.
- Never store bearer tokens, cookies, or passwords in cache without strict justification and dedicated threat modeling.
- Shared caches require TLS, auth, ACLs, network isolation, and per-service/namespace identities.
- Local caches live in process memory; heap dumps, debug endpoints, or container compromises expose contents.
- Never put raw PII into metric labels, cache key logs, or trace attributes.
- Enforce retention/TTLs and purge paths for data deletion requests.
- Never treat cache as the final authorization gate for sensitive transactions.
- Partition keys by namespace and owner; sharing a Redis cluster never grants services permission to read or mutate another service's keys.

Encryption at rest does not replace per-caller authorization on cache reads. A missing tenant prefix leaks private data even over TLS.

## 24. Observing caches with metrics and traces

Track per cache tier:

| Metric | Meaning |
|---|---|
| `cache_requests_total{level,result}` | Lookup count by hit/miss/error |
| `cache_hit_ratio` | Cache efficiency over adequate sample sizes |
| `cache_load_duration` | Origin fetch duration on misses |
| `cache_lookup_duration` | Local/remote lookup distribution |
| `cache_evictions_total` | Entries dropped by capacity/policy |
| `cache_expirations_total` | Entries expired by TTL |
| `cache_memory_used_bytes` | RAM used by app or cache server |
| `cache_entry_count` | Stored entry count |
| `cache_fallback_total` | Fallbacks triggered by cache errors |
| `cache_refresh_failures_total` | Failed background refreshes |
| `cache_origin_loads_total` | Origin queries triggered by misses |
| `cache_stale_served_total` | Stale entries served per policy |
| `cache_client_timeouts_total` | Remote cache lookup timeouts |
| `cache_hot_key_skew` | Load skew across keys/shards via safe aggregation |

Metric names are illustrative; standardize naming conventions. Never put user IDs, raw keys, emails, or full URLs in labels due to cardinality explosion and privacy risks.

Traces can separate:

~~~text
HTTP GET /products/{id}
  |
  +-- L1 lookup (hit/miss, duration)
  |
  +-- L2 Redis GET (if L1 missed)
  |
  +-- DB SELECT (if both missed)
~~~

Avoid creating spans for every ultra-fast local memory lookup when telemetry overhead outweighs diagnostic value; use aggregated metrics on hot loops and never dump full cache payloads into span attributes.

### Signals to revisit your architecture

- Local hit ratio plunges after scaling out replicas.
- L1 caches drive up GC pauses or OOMs.
- Shared cache p99 rises despite strong hit ratios.
- Redis connection pools saturate and time out.
- DB load spikes whenever L1/L2 expire simultaneously.
- Evictions climb as the working set exceeds RAM.
- Users see inconsistent values across Pods.
- Deserialization errors spike after rolling deployments/invalidations.
- Stale data causes correctness incidents or revenue loss.

## 25. Commonly overlooked test scenarios

| Scenario | What to observe |
|---|---|
| L1 cold start | How much DB/Redis load rises as new Pods boot |
| Scaling 2 → 20 Pods | Local hit ratio, CPU, RAM, and origin traffic |
| Synchronized hot-key expiry | Stampedes and peak concurrent loads |
| Record mutation | Time until all Pods and L2 see the new version |
| Delayed or dropped invalidation events | Whether TTL/epochs bound staleness |
| Redis 1–2 s timeouts | Request deadlines, fallback load, circuit breakers |
| Slow DB during cache outage | Whether bulkheads/rate limits protect the origin |
| Stale L1 schema during rolling deploy | Whether key/version namespaces isolate formats safely |
| Tenants A and B sharing an entity ID | Whether keys prevent cross-tenant leaks |
| Flood of missing keys | Whether negative caching / rate limits hold |
| Cache memory exceeds budget | Evictions, OOMs, and performance impact |
| Rollouts and rollbacks | Schema/TTL/invalidation compatibility across versions |
| Lagging shared-cache replicas | Whether reads still satisfy freshness contracts |
| User data deletion requests | Whether local/shared copies truly expire or purge |

Test under representative workloads and topologies: realistic replica counts, network latency, object sizes, hot-key skew, and mutation rates. A 100%-hit single-JVM microbenchmark proves nothing about clustered shared caches.

## 26. Data-driven selection workflow

**Step 1 — Document SLOs and correctness bounds.** Which p95/p99 targets need improvement? Which data cannot be stale? Where zero staleness is allowed, caches cannot be the sole decision source.

**Step 2 — Measure the working set.** How many distinct keys are read per minute? Measure access skew, value sizes, update rates, and read/write ratios.

**Step 3 — Measure the origin.** What does each miss cost in latency, CPU, and I/O? Can the DB survive a total cache outage?

**Step 4 — Prototype a small local cache.** For hot, slowly changing keys, measure hit ratio, p99 latency, heap/GC, and cold-start impact across replicas.

**Step 5 — Evaluate a shared cache when reuse matters.** Measure client→cache latency, network cost, failure behavior, RAM budget, and cross-Pod hit gains.

**Step 6 — Consider L1/L2 when both pay off.** Keep L1 TTL shorter, establish explicit versioning/invalidation, and measure L2/origin traffic.

**Step 7 — Design failure policies.** Handle cache misses, cache timeouts, DB timeouts, stampedes, and stale fallbacks distinctly rather than swallowing everything in one catch-all returning defaults.

**Step 8 — Test consistency.** Exercise updates, deletes, permission revocations, tenant boundaries, and rolling deploys.

**Step 9 — Observe in production.** Record before/after p95, p99, origin QPS, hit ratios, memory, cost, and consistency incidents.

**Step 10 — Re-evaluate periodically.** As traffic, replica counts, schemas, and SLOs evolve, the optimal caching topology evolves too.

## 27. Exercise: choosing caches for Catalog, Pricing, and Inventory

Consider a system with:

~~~text
API Gateway
  |
  +--> Catalog Service: 24 Pods
  |        names/descriptions rarely change
  |
  +--> Pricing Service: 12 Pods
  |        regional prices change a few times daily
  |
  +--> Inventory Service: 16 Pods
           stock changes on every order
~~~

Goals:

- Product listing p95 must not exceed 120 ms.
- A user should not see wildly stale pricing upon entering checkout.
- Displayed stock may lag briefly; purchase confirmation must be transactionally accurate.
- If Redis fails, the system must not stampede the database.
- Schema upgrades must roll out safely alongside running older Pods.

**Questions:**

1. Should Catalog use local, shared, or L1/L2 caching? Why?
2. Which dimensions belong in Pricing keys? Should Pricing share Catalog's TTL?
3. Should Inventory rely on cache at transaction confirmation time?
4. If all 24 Catalog Pods restart together, how do you prevent a thundering herd?
5. After a price update, if Pod A still holds stale L1, what invalidation/TTL/version approach fits?
6. When Redis times out, how do you stop fallback floods and honor request deadlines?
7. When rolling out a `ProductDto` schema change, how do key versions and older readers behave?
8. If responses vary by tenant, how must keys and authorization be designed?

**Analysis guide:**

- Catalog is hot and rarely mutates: local helps latency, while L1/L2 cushions DB cold-start load when working sets or Pod counts are large.
- Pricing keys need region, currency, tenant, and every price-affecting parameter; checkout must verify authoritative active pricing.
- Displayed inventory can use short TTLs and invalidation, yet reservation/commitment must read and lock at the source of truth.
- Prevent stampedes with bounded warm-ups, single-flight, jitter, shared L2, origin rate limits, and permitted stale fallbacks.
- Guard L1 staleness with hard TTLs, versioned invalidation events, or revisioned keys—never expect shared-cache deletion to clear local memory automatically.
- Redis timeouts need tight timeout budgets, circuit breakers, bounded fallbacks, and DB bulkheads/load shedding.
- Version cache keys by schema to preserve rolling compatibility rather than mixing incompatible layouts under one key.
- Verify tenant IDs and permissions authoritatively; never trust unverified tenant inputs to fetch another tenant's entries.

## 28. Common mistakes

1. **Choosing local cache solely for lookup speed:** overlooks cold starts and miss drops as replicas scale.
2. **Putting everything in Redis:** adds network dependencies and cost for small reference tables already fitting in RAM.
3. **Assuming shared caches guarantee consistency:** DB/cache races, TTLs, replication lag, and event reordering still occur.
4. **Clearing Redis on writes while keeping long L1 TTLs:** peer Pods keep serving stale local entries.
5. **Infinite TTLs:** stale entries linger indefinitely if an invalidation drops.
6. **Caching errors as "not found":** turns timeouts into false 404s and corrupts negative caches.
7. **Unbounded local caches:** bloats heap until GC stalls or OOMs hit.
8. **Putting raw user IDs/emails in metric labels or keys:** explodes cardinality and leaks PII.
9. **Omitting stampede protection:** synchronized misses topple the database.
10. **Unbounded retries on Redis errors:** amplifies latency and downstream QPS.
11. **Using basic Redis locks as transactional guarantees:** lease expiry and failovers leave races; correctness needs durable checks.
12. **Mixing schema versions under one key:** breaks deserialization during rolling deployments.
13. **Caching authorization locally for too long:** revocations fail to take effect within policy bounds.
14. **Treating hit ratio as the sole goal:** neglects p99 latency, staleness, cost, and RAM.
15. **Grouping fast- and slow-changing fields under one TTL:** sharing TTLs across descriptions and stock creates wrong reads.
16. **Assuming HA Redis never fails:** failovers, partitions, and client timeouts still happen.
17. **Omitting tenant scope in keys:** risks cross-customer data exposure.
18. **Scaling out replicas without controlled warm-up:** autoscaling triggers immediate origin spikes.

## 29. Cache decision design checklist

- [ ] Source of truth and data owner clearly identified.
- [ ] Cacheable data separated from data that must bypass cache.
- [ ] Freshness contract, TTL/hard expiry, and stale behavior documented.
- [ ] Keys include schema version, tenant, region, and context wherever output varies.
- [ ] Working set, entry sizes, replica count, and memory budgets estimated.
- [ ] Hit ratios measured per tier across warm and cold states.
- [ ] p95/p99, origin QPS, cache CPU/memory/network, and costs measured.
- [ ] Stampede protection, concurrency limits, timeouts, and retry budgets configured.
- [ ] Invalidation/versioning handles updates, deletes, and rollbacks.
- [ ] Misses, errors, staleness, and negative caching distinguished clearly.
- [ ] Redis/shared-cache failure paths protect the origin.
- [ ] ACLs, TLS, tenant isolation enforced; zero secrets logged.
- [ ] Tested with multiple replicas and concurrent mutations.
- [ ] Tested for scale-outs, restarts, evictions, and cold starts.
- [ ] Cache proven to improve user outcomes rather than merely inflating one metric.

## 30. Conclusion

**Local caches** trade replicated memory and cross-Pod invalidation overhead for ultra-low hit latency, zero network hops, and fewer infra dependencies. **Shared caches** trade a network hop and HA/operational cost for cross-instance hit sharing, centralized capacity control, and fewer cluster-wide cold misses. **L1/L2** combines both strengths at the cost of two stale layers, extra failure modes, and richer monitoring needs.

The right choice depends on **working set size, replica count, mutation rate, business consistency needs, SLOs, and failure tolerance**. Never use caching as a substitute for database or authorization correctness: define explicitly where staleness is safe, benchmark on realistic workloads, and build safe fallback paths so caching speeds up the system without causing widespread outages.
