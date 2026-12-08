# Caching at Client, Gateway, Service, and Data Layers in Microservices

## Learning objectives

After this lesson, learners can distinguish the roles of caching at the client, API gateway/edge, individual microservice, and data layer; choose where to cache based on data characteristics and consistency requirements; design cache keys, TTLs, and update/invalidation mechanisms; recognize cache stampedes, hot keys, stale data, and security pitfalls; and use metrics and load testing to verify whether a cache genuinely reduces load, improves latency, and lowers cost.

In a microservices architecture, a cache is a **data copy with its own lifecycle and consistency properties**, not simply an accelerator you can drop anywhere. Each caching tier serves a distinct access pattern and introduces specific risks that must be managed.

## 1. Big picture: where can a cache live?

A request to view product details can pass through several layers:

~~~text
                Browser / Mobile App
                [Client cache]
                       |
                       v
                CDN / API Gateway
                [Edge / Gateway cache]
                       |
                       v
               Catalog Service
                [L1 local cache]
                       |
                       v
              Redis / Shared Cache
               [L2 distributed]
                       |
                       v
            PostgreSQL / Search Store
         [DB buffer / read model / data cache]
~~~

This path is a reference model. You do not have to deploy all four layers. A small application may only need HTTP caching and a well-tuned database; a high-traffic system may add a CDN and Redis; a service requiring strong transactional correctness may avoid caching sensitive state altogether.

A **cache hit** occurs when data is served from cache without querying the backing layer. A **cache miss** occurs when no entry exists, an entry has expired, or the cache key does not match; the system must fetch from the next source and may store the result for future reads.

When multiple layers exist, requests are ideally answered by the layer closest to the user that still satisfies freshness, access control, and semantic requirements. For instance, a fresh browser copy skips the gateway; a browser miss followed by a CDN hit skips Catalog Service; a Redis hit avoids querying PostgreSQL.

Remember: **raising the hit ratio is not an end in itself**. A cache hit returning wrong data or another user's data is worse than a cache miss. Base final decisions on p95/p99 latency, successful throughput, cost, resource usage, and business correctness.

## 2. Why does each microservice need a different caching strategy?

Microservices differ in traffic patterns, data ownership, and consistency needs:

| Service | Data | Change frequency | Potentially suitable caching direction |
| --- | --- | --- | --- |
| Catalog | Product descriptions, images, categories | Low to medium | Browser, CDN, gateway, local/Redis |
| Search | Filtered result lists | Medium, diverse keys | Selective CDN or short-TTL service cache |
| Pricing | Prices, promotional campaigns | Can vary by time/customer | Cache by policy version, tenant, and short TTL |
| Inventory | Available stock | High, write contention | Cache for display with freshness notes; verify accurately at checkout |
| Identity | Permissions and session state | Security-sensitive | Tightly bounded cache; support revocation/invalidation |
| Order | Per-user order status | High, strict authorization | Cache scoped strictly by permission and state lifecycle |
| Reporting | Historical aggregations | Batched or periodic | Cache computed outputs/read models with versioned long TTLs |

The service owning the data is responsible for defining **what may be cached and what freshness means**. Callers should not decide on their own that five-minute-old Inventory state is good enough to confirm stock for an order. For personal or account data, design explicitly against cross-user cache leaks.

### Distinguishing latency and freshness

Suppose the origin query has p95 = 150 ms, cache hits return in 5 ms, and the hit ratio is 80%. Average latency may drop sharply; yet end-to-end p95 will not automatically fall to 5 ms because the 20% misses can still occupy the tail. If misses arrive in bursts, the database can become even slower than before.

Freshness is the lag between the source state and the cached copy. A 60-second TTL cache can return stale copies throughout that window unless invalidated or refreshed earlier. Determine whether the business can tolerate that lag rather than picking TTLs by guesswork.

## 3. Client cache: closest to the user

A client cache stores data in a browser, mobile app, or desktop app. It may take the form of a browser-managed HTTP cache, in-memory state, service worker / Cache Storage, local database, or app storage.

Benefits:
- Eliminates network round-trips for still-usable data.
- Reduces request volume hitting gateways and backends.
- Improves UX on weak networks, on the move, or offline.
- Saves bandwidth for images, fonts, JavaScript, and slowly changing data.

Risks:
- Stale data can linger after backend updates.
- Personal data might remain on shared devices or beyond intended lifetimes.
- Clients have independent lifecycles; the server cannot guarantee instant deletion across all stored copies.
- When a user logs out or switches accounts, caches must never show data from the prior session.

### HTTP caching in the browser

A `GET` response may carry:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
ETag: "product-42-v7"
Content-Type: application/json
~~~

While the cached resource stays fresh for 300 seconds, the browser can reuse it per HTTP caching rules. When revalidation is needed, the client sends:

~~~http
GET /api/products/42 HTTP/1.1
If-None-Match: "product-42-v7"
~~~

If the representation is unchanged, the server can return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-42-v7"
Cache-Control: public, max-age=300
~~~

**304 Not Modified** avoids re-downloading the body, though revalidation still takes a round-trip to the server. Having an `ETag` does not automatically guarantee correctness; ETag generation must reflect the actual representation, including version, language, and any factor altering output.

Common `Cache-Control` directives:

| Directive | Basic meaning |
| --- | --- |
| `public` | Allows shared caches to store when other HTTP conditions permit |
| `private` | Suitable only for private caches, disallowed in shared caches |
| `no-store` | Do not store the response in any HTTP cache |
| `no-cache` | May store, but must revalidate before reuse |
| `max-age=N` | Freshness lifetime in seconds for applicable caches |
| `s-maxage=N` | Freshness specifically for shared caches, typically CDN/proxy |
| `must-revalidate` | Once stale, cache must revalidate per HTTP semantics |
| `stale-while-revalidate=N` | May temporarily serve stale within the window while revalidating |

Responses with account details or sensitive balances usually warrant strict headers like:

~~~http
Cache-Control: private, no-store
~~~

Do not treat `private` as a standalone security layer. Authentication, authorization, transport encryption, and client storage policies remain essential.

### Data caching in SPAs and mobile apps

Alongside HTTP caching, frontends commonly use query caches to deduplicate requests, combining stale times, refocus refetches, mutation invalidation, and optimistic updates.

For instance, a Product Detail screen uses a distinguishing key:

~~~text
product-detail / product-id=42 / locale=vi-VN / currency=VND
~~~

If multiple screens display the same data, a shared local entry can be reused. After an authorized product mutation, invalidate or update related queries. For account-scoped data, bind keys and lifecycles to identity/scope, and clear caches properly on logout or account switch.

Data in `localStorage` or `IndexedDB` persists across sessions; store it there only when necessary and risk-assessed. Never casually cache access tokens or secrets.

## 4. Gateway and edge cache: sharing results across clients

CDNs, reverse proxies, and API gateways can cache responses before requests reach microservices. This fits `GET` endpoints whose representations are shared across many users.

Example:

~~~text
                 100,000 clients GET /products/42
                              |
                              v
                       CDN / Gateway
                        cache hit 95%
                              |
                         cache miss
                              v
                         Catalog API
                              |
                              v
                           Database
~~~

When responses are safely shareable, edge caching absorbs traffic before it enters the cluster and shields backends during traffic spikes.

Suitable content:
- Product images, logos, CSS/JS/fonts with content-fingerprinted asset URLs.
- Slowly changing public product descriptions and categories.
- Public configuration or lookup data returning identical results to all clients.
- `GET` APIs with well-defined payloads, TTLs, access rules, and cache keys.

### Cache keys at the gateway

You cannot key solely by path if outputs depend on query strings, language, currency, tenant, or user. These two queries may require separate cached entries:

~~~text
GET /products?category=books&sort=price&currency=VND
GET /products?category=books&sort=price&currency=USD
~~~

A valid key must cover every input affecting the response: HTTP method/host/path, normalized query parameters, relevant headers, locale, API version, tenant, and permission scope if cached per scope. Specific CDN/gateway products have their own cache-key rules, so configure and test them explicitly.

The **`Vary`** header tells HTTP caches which request headers influence representation selection:

~~~http
Vary: Accept-Language, Accept-Encoding
~~~

However, simply adding `Vary` does not make caching APIs with `Authorization` safe. For authenticated data, the conservative default is **bypassing shared caches**. If authenticated shared caching is needed, build dedicated partitioning by identity, tenant, policy, and invalidation—never rely on a single shared URL.

### Edge TTL and purging

CDNs can hold longer TTLs than browsers to reduce origin load, paired with URL/tag purges or versioned URLs. Content-hashed image URLs can use long TTLs because updating an image produces a new URL. Frequently changing product prices need shorter TTLs or policy-driven event invalidation.

A purge command does not necessarily clear all client caches, intermediate proxies, and local caches simultaneously. Know which layers actually receive and confirm purges. When urgent data revocation is required, never depend solely on long TTLs in uncontrolled layers.

## 5. Per-microservice caching: cutting repeated queries

In the backend, a service can cache query results, configuration, reference data, or expensive computations in two main forms:

**Local cache (L1):** lives inside each instance's RAM (e.g., Caffeine). Access is very fast with zero network hops. Because each Pod keeps its own copy, replicas can diverge after updates, and scaling out multiplies RAM consumption.

**Distributed cache (L2):** lives in a shared cache service such as Redis. Multiple instances access a shared keyspace with centralized TTL and invalidation. In exchange, it adds network I/O, serialization, memory quotas, connection pooling, and a new dependency's failure modes.

| Criterion | Local cache | Distributed cache |
| --- | --- | --- |
| Access latency | Very low, in-process | Adds network hop and serialization |
| Sharing across Pods | Not automatic | Shared within the same cluster/namespace |
| Memory management | Consumes RAM per Pod | Consumes RAM on the cache cluster |
| Invalidation | Each Pod must receive events or expire via TTL | Single entry deletion applies across readers |
| Impact when cache fails | Usually only loses local warm entries | Can cause dependency outage and miss storm |
| Suitable data | Small reference sets, short TTLs, immutable data | Shared data, repeated lookups, controlled TTLs |

**Running multiple Pods does not automatically mandate Redis.** For rarely changing reference data, a short-TTL local cache may suffice. Conversely, a centralized Redis cache is not guaranteed to beat optimizing SQL queries or relying on a well-indexed database buffer cache.

### Multi-tier L1 + L2 caching

Some systems layer them:

~~~text
Service Pod A -> L1 local cache --+
                                  |
Service Pod B -> L1 local cache --+--> L2 Redis --> Database
                                  |
Service Pod C -> L1 local cache --+
~~~

L1 cuts Redis calls; L2 cuts database load and shares warm data across Pods. The price is **different staleness across two tiers**. Deleting a key in Redis without clearing Pod B's local cache lets Pod B keep serving stale data.

Combine short L1 TTLs, event-driven invalidation, versioned keys, or version checks. Do not treat bare Redis Pub/Sub as a durable event bus: disconnected subscribers miss messages, so pair it with TTL fallbacks or reliable delivery for sensitive data.

## 6. Data-layer caching: clearing up common confusion

The phrase "database cache" can refer to several distinct mechanisms:

1. **DB buffer pool / page cache:** the DBMS keeps data/index pages in RAM to reduce disk reads. Applications normally do not define cache keys here.
2. **Prepared statement / plan cache:** reuses execution plans or query structures depending on DB/driver. Distinct from caching query results.
3. **Result cache or materialized view:** stores computed/query outputs via DBMS features or refresh jobs, requiring refreshes and introducing lag.
4. **Dedicated read model:** CQRS projections, search indexes, or summary tables tailored to specific read patterns. This is a synchronized data replica, not a simple hashmap cache.
5. **Redis / key-value cache near the DB:** even if drawn in the data tier, it remains a separate caching system with its own TTLs, evictions, and operational rules.

A well-indexed `SELECT` hitting the DB buffer cache may already be fast enough. Adding Redis introduces versioning overhead and distributed failure modes without noticeably improving SLOs. Conversely, a heavy multi-table aggregation may belong in a materialized view or read model rather than caching millions of query-parameter variants.

### Read replicas are not equivalent to caches

Read replicas distribute read load yet typically experience replication lag. Reading from a replica immediately after writing to the primary can return stale pre-write data. Explicitly define which paths require read-after-write consistency and acceptable lag. A replica is stateful storage, not an expendable cache entry you can simply evict.

## 7. Four common cache read/write patterns

### 7.1 Cache-aside (lazy loading)

The application checks cache first; on miss, queries the DB and populates the cache:

~~~text
GET product(id)
    |
    v
cache.get(key) ------ hit -----> return
    |
   miss
    v
database.select(id)
    |
    v
cache.set(key, value, ttl)
    |
    v
return
~~~

Pseudocode:

~~~java
Product getProduct(String id) {
    String key = "catalog:product:v2:" + id;
    Product cached = cache.get(key);
    if (cached != null) return cached;

    Product product = repository.findById(id);
    if (product != null) cache.put(key, product, Duration.ofSeconds(60));
    return product;
}
~~~

Pros: simple, caches only actively read entries. Cons: misses are slow; data can go stale after writes; concurrent misses can stampede the DB. Production code must handle serialization, timeouts, and cache unavailability.

### 7.2 Read-through

The application requests data through a cache abstraction, which invokes a loader on misses. This centralizes read logic, though you must still design the loader, TTLs, error handling, and slow backing-store behavior. Never assume every library implements read-through identically.

### 7.3 Write-through

On writes, the cache layer coordinates updating both the backing store and the cache before acknowledging. This reduces stale reads after writes, at the expense of write-path complexity and added write latency. Clarify who owns the transaction, what happens if the DB succeeds while the cache fails, and what order readers observe.

### 7.4 Write-behind / write-back

The cache absorbs writes first and flushes to the database asynchronously later. This lowers write latency at the risk of data loss if the cache/queue crashes before flushing. For payments, inventory, or ledgers, never use write-behind as if it automatically matched transactional database durability.

| Strategy | Characteristics | Main risk |
| --- | --- | --- |
| Cache-aside | App manages misses and invalidation | Staleness and stampedes |
| Read-through | Cache abstraction invokes loader | Hidden loader/timeouts and miss storms |
| Write-through | Coordinated DB/cache write path | Dual-write failures and write latency |
| Write-behind | Cache writes first, DB later | Lost updates on crashes and ordering complexity |

Systems often mix strategies by data category rather than forcing one pattern across all services.

## 8. Designing semantically accurate cache keys

A **cache key** must uniquely identify the exact representation of the data. If two requests expecting different results share a key, you have a correctness bug or data leak.

Product detail example:

~~~text
catalog:product:v3:tenant-7:product-42:locale-vi:currency-VND
~~~

Key components often include:
- **Namespace:** `catalog:product` to avoid collisions across domains.
- **Schema/version:** `v3` to isolate serialization or semantic changes across deployments.
- **Tenant/identity/scope:** whenever output varies by access rights.
- **Entity ID:** canonical resource identifier.
- **Locale/currency/device variant:** if they affect the response.
- **Query params:** normalized to avoid duplicate keys or wrong results.

Never omit tenant IDs in multi-tenant caches. Never put raw access tokens, passwords, secrets, or sensitive URLs into keys/logs. If user-level cardinality is huge, weigh per-user caching against caching shared base data followed by a live permission check before returning responses.

### Key explosion

A search API accepting dozens of filters can generate near-infinite combinations. Caching every combination with long TTLs fills cache memory rapidly while achieving low hit ratios. Consider limiting which queries are cacheable, normalizing parameters, caching only popular queries, setting `maxEntries`, capping value sizes, and watching memory cost.

Normalize semantically identical query strings with different parameter orders before keying, where cache semantics allow:

~~~text
?category=book&sort=price
?sort=price&category=book
~~~

Canonicalization must respect parameter semantics—never reorder arrays whose order matters, such as multi-level sort keys.

## 9. TTL, freshness, and three invalidation strategies

No single TTL fits all data. Derive TTL from **acceptable staleness** and **origin query cost**:

| Data | Illustrative TTL | Notes |
| --- | --- | --- |
| Content-hashed images/static assets | Long: hours to months | Rename asset URL when content changes |
| Public product descriptions | Minutes | Can purge on update |
| Country/language code tables | Hours or days | Consider versioned keys |
| Promotional pricing | Seconds to minutes | Checkout must verify against authoritative source |
| Displayed inventory | Very short or event-driven | Checkout must never trust a stale cache copy |
| Account balances & permissions | Usually bypass shared caches | Prioritize correctness, revocation, and security |

These ranges are learning examples; finalize TTLs using SLOs, business requirements, and empirical data.

**Time-based expiration:** entries expire after their TTL. Simple and self-healing against missed invalidations, yet always leaves a staleness window.

**Event-based invalidation:** after authoritative changes, emit events or delete keys. Improves freshness, though events can arrive late, duplicate, or get dropped—especially across services.

**Versioned cache keys:** embed entity/schema/policy versions in keys. When data updates, readers query the new versioned key while old keys expire or get evicted. Ensure resolving the current version does not cost more than the cache saves.

### TTL jitter and synchronized expiration

If a million entries are populated together with a 300-second TTL, they can expire simultaneously and slam the database. Jitter adds controlled randomness around the TTL—say 240 to 360 seconds where permissible. Never add positive jitter beyond maximum allowed staleness.

### Stale-while-revalidate

Allows temporarily serving a stale entry within a short grace window while a background task refreshes it. Great for public catalogs and dashboards without strict real-time demands. Unacceptable for payment checks, access control, or inventory commitments.

## 10. Cache invalidation on writes

A common cache-aside pattern:

~~~text
UPDATE product
   |
   v
COMMIT database
   |
   v
INVALIDATE product cache
   |
   v
Subsequent reads reload fresh data
~~~

Pay close attention to **commit timing**. Deleting the cache before the write transaction commits lets another request miss, read the old pre-commit DB value, and write the stale value back into cache. Trigger invalidation from post-commit callbacks/events or a transactional outbox/CDC consumer.

### Read-write race conditions

Even when writers delete the cache after commit, a race remains:

~~~text
T1  Request A cache miss, starts SELECT old-value
T2  Request B updates new-value and COMMITS
T3  Request B deletes cache key
T4  Request A finishes SELECT old-value and SETS cache
T5  Request C hits stale old-value in cache
~~~

That is why "write DB then `DELETE` key" does not eliminate staleness under concurrency. Mitigations depend on data needs: short TTLs, versioned keys, conditional version/timestamp writes, per-key synchronization, delayed re-invalidation, or bypassing cache on critical reads.

For versioned entities, cache payloads can store the version. Writers/loaders prevent older versions from overwriting newer cached versions via compare-and-set or versioned keys. Never rely on unsynchronized wall-clock timestamps across multiple machines for ordering.

### Cross-instance and cross-service invalidation

Updating via Catalog Pod A only clears Pod A's local cache; Pods B and C can still hold stale copies. Options:
- Short local cache TTLs accepting lag until expiry.
- Publish invalidation events so every Pod clears matching entries.
- Store shared caches in Redis so one deletion applies to all Pods reading Redis.
- Use versioned keys so readers ignore stale entries.
- Use transactional outbox and durable events when missed invalidations cause serious harm.

Never assume event delivery is exactly-once or strictly ordered. Consumers must be idempotent, with explicit handling for late, duplicate, and out-of-order events. When a service caches copies from another service, remember the receiving service's cache is never the source of truth.

## 11. Cache stampede and synchronized misses

A **cache stampede** happens when many concurrent requests miss a popular key and hit the origin together. Common triggers:
- Cold cache after deploy or restart.
- Hot key TTL expiring under load.
- Redis data loss or mass evictions.
- A marketing campaign suddenly concentrating traffic on one item.
- All Pods booting with empty local caches.

~~~text
                  10,000 requests miss together
                     /     |      \
                    v      v       v
               Service A  B ...   Service N
                     \     |      /
                        Database
                    (sudden surge)
~~~

Stampede mitigations:
1. **Request coalescing / singleflight:** within a process, only one loader fetches a given key while concurrent callers await its result.
2. **Distributed locks where appropriate:** one cluster worker refreshes; requires lease timeouts and dead-owner handling.
3. **Stale-while-revalidate:** serve the old entry during refresh when business rules permit.
4. **TTL jitter:** stagger expirations across keys.
5. **Selective pre-warming:** warm critical hot keys post-deploy before traffic arrives.
6. **Rate limiting and bounded concurrency:** cap misses reaching the DB.
7. **Circuit breakers / backpressure:** keep the system standing when both cache and origin struggle.

Do not warm up by loading the entire database into RAM if most keys are rarely accessed. Measure hot-key distributions and available memory budgets.

## 12. Cache penetration and negative caching

**Cache penetration** occurs when traffic queries non-existent or invalid keys, missing cache every time and hitting the database—for example, a bot probing millions of random product IDs.

Mitigations:
- Validate ID formats, permissions, and rate limits before querying.
- Cache verified "not found" results with a very short TTL for valid authenticated queries.
- Use fast pre-filters (e.g., Bloom filters) only when truly needed and with false-positive trade-offs understood.
- Monitor misses caused by non-existent IDs separately.

**Negative caching** must distinguish "genuinely does not exist" from "dependency timeout" or "unauthorized." Never cache User A's 403 error under a shared key and serve it to User B. Never cache a transient 500 error as "product does not exist."

Negative caching can look stale if an entity is created right after a miss; keep TTLs short and invalidate on entity creation when freshness matters.

## 13. Cache eviction and resource limits

Caches have finite capacity. Common policies:
- **TTL / expire-after-write:** entry expires after a duration since write.
- **Expire-after-access:** idle entries drop after inactivity; can keep hot stale items alive indefinitely unless paired with freshness bounds.
- **LRU/LFU or variants:** evicts least recently or least frequently used entries.
- **Maximum size/weight:** caps entry count or memory weight.
- **Memory pressure eviction:** Redis or cache servers evict entries upon hitting memory thresholds.

Eviction and expiration differ: an entry evicted for space is not necessarily stale, while an expired entry drops even if RAM is plentiful. Track both causes separately.

On JVM local caches, oversized caches create heap pressure, GC pauses, or OOMs; size `maximumSize`/`maximumWeight` from real entry sizes. In Redis, account not just for payload bytes, but key overhead, metadata, serialization, replication buffers, and fragmentation.

If unbounded query/tenant/user keys fill the cache, hot keys can be evicted by long-tail one-off keys; consider separate namespaces/quotas and admission policies.

## 14. Spring Boot example: service-level caching with Caffeine

Suppose Catalog Service uses Spring Cache abstraction backed by Caffeine for heavily read product data tolerating brief staleness.

Required project dependencies include Spring Boot cache starter and a compatible Caffeine library:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-cache'
    implementation 'com.github.ben-manes.caffeine:caffeine'
}
~~~

Configure a bounded local cache with TTL:

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {

    @Bean
    public CaffeineCacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("catalogProduct");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(60)));

        return manager;
    }
}
~~~

Query service:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogProduct",
        key = "#id",
        unless = "#result == null"
    )
    public ProductView findById(Long id) {
        return repository.findViewById(id)
            .orElse(null);
    }
}
~~~

This illustrates read caching. `ProductView` and `ProductRepository` are application-provided types. Keying solely by ID is safe only if output does not depend on tenant, locale, or permissions; multi-tenant systems must include full context in keys and enforce authorization before returning data.

Spring Cache intercepts calls via proxies; self-invocation from one method to a `@Cacheable` method **on the same instance** bypasses the proxy and skips caching. For writes that must clear caches, simply putting `@CacheEvict` on an arbitrary method is not enough: account for commit timing, proxy invocation, and clearing local caches on peer Pods.

Example update flow:

~~~text
@Transactional
ProductService.updateProduct(...)
    -> Update database
    -> Commit transaction
    -> After-commit handler invalidates cache key
    -> Broadcast invalidation / version update across multiple Pods
~~~

Register the after-commit handler cleanly with the active transaction manager. With Redis, `RedisCacheManager` can back Spring Cache instead of local memory, while still requiring tuning for serialization, TTLs, key prefixes, cluster failures, and metrics.

## 15. Multi-tier cache design for a Catalog API

Suppose Product Catalog exposes `GET /products/{id}` with name, description, images, and category. Promotional prices and inventory come from separate services or follow separate update rules.

Illustrative design:

~~~text
Browser:
  Long-term cache for versioned assets/images
  Short HTTP cache for product details

Gateway/CDN:
  Public product detail GET: cache 30–120 seconds
  Key includes host, path, locale, currency, API version
  Never cache user-specific responses

Catalog Service:
  L1 Caffeine: 15–30 seconds for hot metadata
  L2 Redis: 2–5 minutes for slowly changing data
  Fetch authoritative data from Catalog DB on miss

Catalog DB:
  Indexed product ID lookup
  Buffer pool holding hot data/indexes
~~~

These TTLs illustrate tiering; actual TTLs depend on acceptable staleness and miss cost. Importantly, a gateway response with a 120-second TTL does not refresh automatically just because a 15-second local cache expired. **User-visible staleness is governed by every layer capable of holding stale copies, not just the shortest inner TTL.**

When an admin updates a product description:
1. Catalog Service validates and commits the change in the authoritative store.
2. Post-commit, a reliable mechanism emits an invalidation/version event.
3. Local caches and Redis delete or version-bump affected keys.
4. Gateway/CDN purges or ages out per SLA policy.
5. The admin frontend revalidates/invalidates locally if it needs immediate visibility after editing.

There is no guarantee all caches clear atomically at the exact same instant. If legal or access-control rules demand immediate revocation, avoid uncontrolled caches or verify permissions live at read time rather than relying on purges.

## 16. Price and Inventory: why caches never replace the source of truth

On a product page, Redis might say "5 left" while someone else buys the remaining stock milliseconds later. The UI can display an approximate value; **order confirmation must verify stock inside an appropriate transaction/concurrency check at the authoritative store**.

Hypothetical PostgreSQL inventory check:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND available >= :quantity;
~~~

Check the updated row count. Under concurrent deductions for the same product, this single-row SQL condition prevents overselling. Architectures with multiple warehouses, reservations, events, or distributed transactions need broader consistency designs.

Similarly, displayed prices can be cached, yet final checkout prices must be computed or verified per policy: price-lock timestamp, promotion version, currency, taxes, and eligibility. Never charge from a stale cached price when business rules require current pricing.

One clean pattern returns version metadata alongside display values:

~~~json
{
  "productId": 42,
  "displayPrice": 125000,
  "currency": "VND",
  "priceVersion": 18,
  "inventoryDisplay": "LOW_STOCK"
}
~~~

Clients know these are display values and handle checkout responses indicating price or stock changes.

## 17. Cache security across users and tenants

A flawed cache key or shared cache rule can cause severe data leaks.

**Never cache per-user responses solely by URL path** when content varies by `Authorization`, cookies, tenant, or role. For example, `GET /me` returns the logged-in user's profile: keying only on `/me` at the gateway leaks User A's profile to User B.

Safeguards:
- Classify endpoints as `public`, `private`, or `sensitive` directly in the API contract.
- Emit matching `Cache-Control` headers; use `no-store` for sensitive data when policy requires.
- Bypass shared caches by default for requests with `Authorization`/cookies unless explicitly architected for authenticated caching.
- Include tenant, auth scope, locale, currency, and representation-affecting variants in keys.
- Never log or emit sensitive data or tokens inside cache key metrics/logs.
- Use short TTLs, clear state on logout/revocation, and never rely solely on TTLs when immediate permission revocation is required.
- Test with two accounts/tenants concurrently hitting the same URL, switching roles, and revoking permissions.
- Secure Redis with network isolation, ACLs, TLS, and per-environment quotas; never treat cache contents as non-sensitive merely because it is not the primary DB.

Caching authorization checks can keep revoked permissions alive during the stale window. When immediate revocation is needed, check a policy version or live status at decision time instead of trusting long TTLs.

## 18. Fault tolerance: caches must help, not become a new single point of failure

Never assume Redis is always up and always fast. When Redis fails:
- Cache-aside workloads may fall back to the DB, **without letting everyone miss at once and crash the DB**.
- Combine fallback concurrency caps, short cache timeouts, circuit breakers, and bulkheads.
- If the cache is mandatory to sustain peak latency, plan load shedding, degraded responses, or disabling non-essential features during cache outages.
- Redis replication/cluster failover improves availability, yet still causes latency spikes, dropped connections, and data edge cases to test.
- Out-of-memory evictions raise miss rates without raising connection errors; metrics must distinguish the two.

### Avoiding retry storms when a cache slows down

If every Redis call waits for a 2-second timeout and retries three times, requests tie up threads for seconds before even reaching the DB. Fit cache timeouts and retries inside the latency budget. Since caches are an optimization, multiple retries per request are rarely worthwhile; fail fast, observe, and protect the origin.

### Post-deployment cache warming

Deploying 20 Pods simultaneously empties all local caches. If every Pod preloads the full catalog, the backend can overload during rollout. Use rolling deployments, capped warm-up of top hot keys, or lazy on-demand loading guarded by singleflight and rate limits.

## 19. Measuring whether a cache actually helps

Core metrics:

| Metric | Question to answer |
| --- | --- |
| Cache hit/miss ratio per tier | How much traffic is served at client, edge, L1, and L2? |
| Request latency p50/p95/p99 | Does the cache actually improve user experience and SLOs? |
| Database QPS and query latency | Did the cache relieve pressure on the authoritative store? |
| Cache operation latency/error rate | Has the cache itself become slow or unstable? |
| Evictions, memory usage, key count | Is the cache constrained by capacity or key cardinality? |
| Stale data incidents / age | Are responses exceeding freshness commitments? |
| Redis network/connection saturation | Are network bytes or pools spiking unexpectedly? |
| Stampede/singleflight wait | Are concurrent misses piling onto one key? |
| Cost per successful request | Did total infrastructure cost actually drop? |

Track metrics by service, cache name, and operation; avoid labels with product IDs, user IDs, or free-form keys that explode cardinality. For stale-data debugging, structured logs/traces can include redacted keys, versions, cache tier, age, and correlation IDs where appropriate.

Example:
- Before caching: 1,000 req/s, DB handles 800 queries/s, API p95 = 250 ms.
- After caching: still 1,000 req/s, DB drops to 150 queries/s, API p95 = 90 ms.
- Yet if p99 jumps to 2 seconds whenever caches expire together, stampede control is needed; hit ratio alone would miss this.

Never judge a caching change solely by happy-path hit latency. Measure misses, cold starts, invalidations, and degraded cache states.

## 20. Testing caches at the right layer

**Unit/component tests:** verify keys vary properly across locale/tenant/currency; hits skip the loader; misses invoke the loader; TTLs and negative caching follow rules.

**Integration tests:** run against real Redis or actual cache tech in test environments; verify serialization, TTLs, eviction, timeouts, and connection errors. With Spring `@Cacheable`, verify calls pass through proxies properly.

**Concurrency tests:** concurrent requests for the same key on empty cache; a reader missing mid-writer-commit; concurrent invalidation across Pods; delayed and out-of-order events.

**Security tests:** two users/tenants calling the same endpoint; verifying role changes or logout cannot serve another user's cached entry; verifying private responses never serve from shared edge caches to unauthorized users.

**Load tests:** warm cache, cold cache, Redis outage, hot keys, low hit ratio, traffic spikes, rolling deploys, and scale-outs. Watch DB QPS, p95/p99, evictions, thread pools, and failed requests.

**Selective E2E tests:** when admins edit public content, users see updates within the freshness SLA; checkout always verifies live prices and stock at decision time.

A test suite can pass "because everything hits cache" while hiding staleness bugs if it never mutates data and tests real invalidation. Test before, during, and after TTL expiration, using controllable clocks/schedulers or bounded polling rather than arbitrary `Thread.sleep`.

## 21. Choosing cache tiers by scenario

| Scenario | Preferred tier | Rationale |
| --- | --- | --- |
| Content-hashed CSS/JS/images | Client + CDN | URL-immutable resources, high bandwidth savings |
| Public product catalog | CDN/gateway + service | Shared reads, needs TTL and purging |
| Small internal reference config | Local cache | Fast access, rarely changes, no network hop |
| Shared lookups across many Pods | Distributed cache | Cuts duplicate queries across replicas |
| CPU/SQL-heavy summary reports | Materialized view / read model + optional cache | Precomputed with managed refresh |
| Displayed inventory | Short-TTL cache | UI tolerates lag; checkout re-verifies |
| Payment or access control | Authoritative source / security check | Never let stale data decide sensitive outcomes |
| Search with endless rare filters | Selective or no cache | High cardinality, poor hit ratio |
| Per-user data | Client/private or scoped service cache | Prevents shared-cache leaks |

Cache at the earliest layer that can respond **safely** and with acceptable freshness. Too many tiers, however, can make invalidation harder than the speedup is worth; add tiers only when bottleneck evidence and operational readiness justify them.

## 22. Real-world scenario: Catalog during a flash sale

Suppose Catalog Service runs 8 replicas with PostgreSQL and Redis. The homepage features 100 top products, with most traffic hitting 10 hot items. Before the flash sale, backend p95 is 220 ms and the database nears its read IOPS ceiling.

### Design phase

1. Content-hashed images and assets cache long-term in browsers/CDNs.
2. Public catalog responses cache briefly at the CDN, keyed by locale/currency.
3. Product metadata uses short-TTL local Caffeine plus longer-TTL Redis, both with proper max sizes/eviction.
4. Product updates emit post-commit invalidation/version signals.
5. Dynamic pricing and inventory are separated from metadata with stricter freshness; checkout verifies the authoritative source.
6. On mass misses, singleflight and concurrency limits shield the DB.
7. Dashboards track per-tier hit ratios, read QPS, and stale age.

### An update while readers are active

~~~text
12:00:00  Product v7 cached in CDN and Redis
12:00:10  Admin updates description -> Product v8 in DB
12:00:11  Catalog commits -> invalidation/version event
12:00:12  Redis and local caches cleared or key-versioned
12:00:13  CDN begins purge or ages out per policy
12:00:15  New clients may receive v8 depending on serving tier
~~~

Do not treat this timeline as a guarantee of simultaneous cross-tier consistency. If the business commits to showing updates within 60 seconds, measure from commit to user visibility across **every serving tier**. If immediate updates are required, remove uncontrolled cache tiers or use a stricter propagation mechanism.

### Post-deployment evaluation

Compare identical workloads before and after: p95/p99, throughput, DB QPS, Redis p95, CDN offload, miss surges, and error rates. Explicitly test Redis disconnects, delayed CDN purges, missing products, and price changes right before checkout. Tune TTLs and cost from evidence rather than inflating TTLs merely for prettier hit ratios.

## 23. Mistakes to avoid

1. **Caching full gateway responses solely by URL path:** leaks wrong locale/tenant/user data or unauthorized responses.
2. **Long TTLs on transactional data:** stale prices, inventory, or permissions break correctness at decision time.
3. **Forgetting multi-Pod invalidation:** clearing one Pod's local cache leaves peer Pods stale.
4. **Clearing cache before DB commit:** concurrent loaders can repopulate stale pre-commit values.
5. **Tracking only hit ratio:** misses p99 tail latency, stale errors, cost, and origin health.
6. **Adding Redis as a fix for every slow query:** masks missing indexes/bad SQL while adding a new dependency.
7. **Caching unbounded filter combinations:** high cardinality triggers constant eviction and wasted cost.
8. **Ignoring cache stampedes:** synchronized TTL expiry or cold starts flood the DB.
9. **Caching 404/403/500 identically:** hides outages and leaks cross-permission results.
10. **Confusing `no-cache` and `no-store`:** `no-cache` still allows storage with revalidation; `no-store` forbids caching.
11. **Treating read replicas as instant truth:** replication lag breaks read-after-write.
12. **Treating cache as authoritative storage:** eviction or cache loss must never lose confirmed transactions.
13. **Ignoring memory, serialization, and network overhead:** huge caches trigger JVM GC stalls or overload Redis.
14. **Untested cache outages:** unbounded DB fallback crashes the backend.
15. **Sharing cache keys across schema versions:** rolling deploys fail deserializing incompatible payloads.
16. **Storing tokens or sensitive data in shared caches:** creates severe security exposure.

## 24. Production caching checklist

- [ ] Bottleneck and target SLOs identified; baseline measured before caching.
- [ ] Authoritative source, maximum staleness, and sensitivity defined per data group.
- [ ] Appropriate cache tier chosen: client, gateway, local service, Redis, or data/read model.
- [ ] Cache keys include method/path/query/locale/currency/tenant/scope/version wherever output varies.
- [ ] `Cache-Control`, `ETag`/`Vary`, or equivalent HTTP policies defined.
- [ ] Shared caches never store private data beyond permitted scope.
- [ ] TTLs and eviction caps prevent unbounded memory growth.
- [ ] Post-commit invalidation or versioned keys handle updates.
- [ ] Multi-Pod local caches and delayed invalidation events accounted for.
- [ ] Races between miss loaders and update writers addressed.
- [ ] Mitigations in place for stampedes, hot keys, and negative misses.
- [ ] Cache failures use timeouts, bounded fallbacks, or load shedding to protect the DB.
- [ ] Checkout, payment, and authorization verify live authoritative sources rather than trusting stale cache.
- [ ] Metrics track hits/misses, p95/p99, staleness, evictions, errors, DB QPS, and cost.
- [ ] Tested across cold starts, purges, concurrency, TTL expiry, multi-tenancy, and cache failures.
- [ ] Owners, invalidation runbooks, and incident playbooks assigned.

## 25. Practice exercise

Design caching for a system with Product Service, Pricing Service, Inventory Service, and Gateway. Peak traffic is 3,000 product-view requests/s, 200 personalized promo-price requests/s, and 80 checkout requests/s. Images rarely change, descriptions change a few times a day, prices can change every minute, and inventory updates continuously.

Answer:

1. Which data can cache at clients and CDNs with long TTLs or content-hashed URLs?
2. Which endpoints fit a shared gateway cache, and which must bypass it?
3. Should Catalog use local cache, Redis, or both across multiple replicas?
4. Which components must cache keys contain to isolate tenant, locale, currency, and permissions?
5. When an admin updates a description, how do you invalidate across Pods and CDNs?
6. If 10,000 requests miss a hot product simultaneously, how do you bound database queries?
7. If Redis disconnects at peak traffic, what fallback and rate-limit guardrails apply?
8. Why must checkout never rely solely on cached stock or cached prices?
9. Which metrics prove caching improved p95/p99 without raising stale errors?
10. When a user's access is revoked, how long can cached data still be served under your design?

Sketch request paths, cache keys, TTLs, and invalidation events for three data classes: public info, account-scoped data, and transactional data. Then test a rolling deployment where an old Pod still holds an L1 cache incompatible with the new version.

## Conclusion

Caching in microservices spans multiple tiers with distinct responsibilities: client caches cut network trips and improve UX; gateway/CDN caches share public responses; local/distributed caches trim service work; buffer pools, materialized views, and read models speed up the data tier. Sound design begins by establishing the source of truth, freshness bounds, and access rules—then choosing keys, TTLs, invalidation, resource caps, and cache-failure behavior. True caching value is proven by SLOs, accurate throughput, consistency, security, and total cost under realistic multi-instance load.
