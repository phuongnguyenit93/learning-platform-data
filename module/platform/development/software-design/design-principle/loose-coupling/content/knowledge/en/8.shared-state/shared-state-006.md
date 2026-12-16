# Controlling Shared Caches and Data Expiration Assumptions

Caches reduce access latency and load on databases or external services by temporarily storing reusable results. When multiple components read from the same cache, the cache becomes a form of **shared state**. Components begin to depend on key naming conventions, data expiration times, refresh rules, and invalidation mechanisms. If those conventions are not clearly defined, a change in the cache writer can cause readers to receive stale data, wrong-scoped data, or data that no longer matches business rules.

In loosely coupled design, a cache must be treated as a collaboration boundary with a contract. The contract must describe what data is stored, what keys mean, how long data is considered valid, when it must be refreshed, and how the system behaves when the cache is unavailable. *Time to live* (TTL) is a technical policy that bounds retention time; it does not by itself guarantee that data is always fresh or that all components observe the same value.

This lesson explains how to govern shared caches, clarify data freshness assumptions, and reduce hidden dependencies among components sharing a cache.

## 1. A Shared Cache Creates a State Contract

Suppose the product service, cart service, and search page all read pricing information from a single cache. The product service writes data, and the other services read by key:

```text
product:SKU-01 -> {
  "name": "Keyboard",
  "price": 49.00,
  "currency": "USD"
}
```

If each party interprets keys or expiration in its own way, problems quickly emerge:

- The writer uses key `product:SKU-01`, while a reader uses `products:SKU-01`.
- One side assumes cached prices remain valid for one minute, while another assumes data updates immediately when a price changes.
- A reader holds a local in-memory copy longer than the shared cache's TTL.
- One application version writes a new schema, while an older version still parses according to the prior schema.
- One tenant's or user's data is accidentally served to another tenant or user because keys lack scope.

A cache is therefore not merely a performance optimization. When multiple components rely on it, conventions around data and lifecycle become a contract between components.

```mermaid
flowchart LR
    P[Product Service] -->|Write / invalidate| C[(Shared Cache)]
    O[Order Service] -->|Read per contract| C
    S[Search Service] -->|Read per contract| C
    DB[(Database)] --> P
    DB --> O
```

This diagram illustrates only the high-level relationships. Each component should know the cache operations it needs through an appropriate abstraction, rather than depending directly on another service's internal structure or interpreting data arbitrarily.

## 2. What Does TTL Mean and What Does It Not Guarantee?

TTL is the duration a cache entry is allowed to live under an expiration policy. For instance, a 60-second TTL usually means the cache entry is considered expired after that interval from the anchor point the cache uses to measure age.

However, you must clearly define from when TTL is measured and what specific expiration policy applies:

- **Expire after write:** expires after a fixed duration since the most recent write or replacement.
- **Expire after access:** expiration extends whenever the entry is read; frequently accessed entries can remain indefinitely longer.
- **Refresh after write:** after a set interval, the system permits or triggers a refresh while potentially continuing to return stale data.
- **Stale-while-revalidate:** stale data is served temporarily while a background process fetches fresh data.

These policies behave differently. When saying "the cache has a 5-minute TTL," specify whether that means expire-after-write, expire-after-access, or refresh-after-5-minutes.

TTL also does not equal a guarantee of the latest data. An entry may expire in the cache while a client still holds a copy in memory. A node might not yet have received an invalidation message. An in-flight request might read stale data just before TTL expires and continue using that result after cache expiration.

Therefore, distinguish:

- **Cache retention window:** how long an entry is kept or treated as valid in the cache.
- **Maximum acceptable update lag:** how stale the business allows data to be.
- **Time source data changes:** when authoritative data commits.
- **Time change is observed:** when caches and consumers observe the new data.

TTL is only one piece of a freshness policy. If business rules require data to be immediately fresh after an operation, synchronous or additional verification mechanisms are needed rather than simply raising or lowering TTL.

## 3. Identifying the Authoritative Data Source

A cache is typically a copy of data from an authoritative source (*source of truth*), such as a business database or a data-owning system. The contract must state clearly who is authorized to change the source data and who may only read copies.

For example:

- Product Service owns pricing and product details.
- Search Service maintains an index for search.
- Order Service owns orders and totals finalized at checkout time.
- Shared Cache holds only replicated data to accelerate reads.

Do not let multiple services write directly to the same cache entry as if the cache were a shared database. If multiple parties can update the same key, write order determines the final value and it is no longer clear who is responsible for correctness.

A useful rule of thumb is: **the data-owning component is responsible for update rules; the cache serves replicas under a published policy**.

For critical data such as paid prices, access permissions, or balances, never rely on a potentially stale cache entry as the sole basis for sensitive business decisions. Determine the required consistency level and read from the authoritative source or re-verify when executing the operation.

## 4. Choosing TTL Based on Business Requirements

Do not pick a TTL just because a number looks convenient. Understand how frequently data changes, the consequences of reading stale data, and the cost of refreshing.

| Data Type | Example Policy | Considerations |
|---|---|---|
| Infrequently changing data | Longer TTL | Reduces load while meeting freshness requirements |
| Frequently changing display data | Short TTL or invalidation | Limits how long stale information is shown |
| Personal or permission-scoped data | Clear key scoping, appropriate TTL, invalidate on permission change | Prevents cross-user leaks and keeps access rights accurate |
| Data for financial decisions | Verify authoritative source | Never rely on a potentially stale replica |
| Expensive queries with rare changes | TTL or controlled refresh | Balances performance and freshness |
| "Not found" results | Short negative cache TTL | Avoids repeated queries while still allowing new data to appear |

For instance, product names and descriptions might tolerate being a few minutes stale. Displayed prices might need faster updates. Revoked permissions may require near-immediate invalidation. An order just paid should not rely on a status replica with unbounded lag.

Write requirements in a testable way, such as: "The catalog page may show product details stale by at most 2 minutes" or "After permission revocation, the next request must check updated permissions before returning protected data." Such statements carry clearer business meaning than an isolated TTL setting.

## 5. Cache-Aside and Refresh Responsibility

A common strategy is **cache-aside**: the application checks the cache first; if no valid data is found, it reads the authoritative source and then stores the result in the cache.

```mermaid
sequenceDiagram
    participant Client
    participant Service
    participant Cache
    participant DB as Database
    Client->>Service: getProduct(id)
    Service->>Cache: get(key)
    alt Cache hit
        Cache-->>Service: cached value
    else Cache miss
        Cache-->>Service: absent
        Service->>DB: load product
        DB-->>Service: current product
        Service->>Cache: set(key, value, TTL)
    end
    Service-->>Client: product
```

Illustrative code example:

```java
interface ProductCache {
    Optional<ProductView> get(ProductId id);
    void put(ProductId id, ProductView product, Duration ttl);
    void evict(ProductId id);
}

class ProductQueryService {
    private final ProductRepository repository;
    private final ProductCache cache;
    private final Duration ttl;

    ProductQueryService(
            ProductRepository repository,
            ProductCache cache,
            Duration ttl) {
        this.repository = repository;
        this.cache = cache;
        this.ttl = ttl;
    }

    ProductView find(ProductId id) {
        Optional<ProductView> cached = cache.get(id);
        if (cached.isPresent()) {
            return cached.get();
        }

        Product product = repository.findById(id)
                .orElseThrow(ProductNotFoundException::new);

        ProductView view = ProductView.from(product);
        cache.put(id, view, ttl);
        return view;
    }
}
```

Here `ProductQueryService` depends on the `ProductCache` contract without knowing whether the cache uses Redis, Caffeine, or another mechanism. The TTL is configured and injected rather than hardcoding magic numbers in multiple places.

The `ProductCache` contract also needs to clarify cache misses, cache errors, serialization, size limits, and TTL semantics. The simplified example above does not yet address all concurrency or invalidation edge cases; the application must add an appropriate policy.

## 6. Invalidation: When Source Data Changes

Natural TTL expiration is sometimes insufficient. When data changes, the system may need to invalidate cache entries immediately after the change commits.

A common flow:

1. Update data in the database.
2. Commit the transaction successfully.
3. Publish a notification or perform invalidation for the relevant cache keys.
4. Subsequent reads load fresh data from the authoritative source.

Example:

```java
class ProductCommandService {
    private final ProductRepository repository;
    private final ProductCache cache;

    void changePrice(ProductId id, Money newPrice) {
        repository.updatePrice(id, newPrice);
        cache.evict(id);
    }
}
```

This code illustrates only the intended order; if the repository and cache are two independent systems, a failure can occur after the database commits but before invalidation succeeds. In that case, stale cache entries remain.

Do not assume a database write and cache eviction form an atomic transaction. Mitigations include:

- **Retry invalidation:** record the needed cache eviction and retry on failure.
- **Transactional outbox:** write an invalidation event in the same transaction as the data change; a separate process emits the event after commit.
- **Fallback TTL:** bound how long stale cache entries can survive if invalidation is lost.
- **Versioned keys:** new data uses keys with a new version so readers do not continue using old entries.
- **Verification reads:** for critical operations, re-read the authoritative source before deciding.

If an invalidation notice is sent before the database commits, a reader can evict the cache, re-read old data from the database, and write that stale data back into the cache. Therefore, specify event emission timing and how to prevent reloading stale data.

## 7. Handling Race Conditions During Cache Refresh

Shared caches are frequently accessed by many concurrent requests. Several situations require attention:

### Concurrent Cache Misses (Thundering Herd)

When an entry expires, hundreds of requests may query the database simultaneously and write back results together. This phenomenon is commonly called a *cache stampede* or *thundering herd*.

Load can be mitigated via:

- Single-flight or request coalescing: only one request refreshes a given key; other requests wait or use allowed stale data.
- Distributed locks with timeouts and safe release mechanisms when coordinating across multiple nodes.
- TTL jitter: add small random offsets so many keys do not expire at the exact same moment.
- Stale-while-revalidate: serve stale data within business-allowed bounds while refreshing in the background.

Not all data is permitted to be served stale. For permissions, balances, or transaction statuses, stricter policies are needed.

### Stale Data Overwriting Fresh Data

One request starts loading old data from the database. Meanwhile, another request updates new data and evicts the cache. The first request finishes late and writes the stale data back into the cache.

This risk can be reduced by:

- Attaching a version or update sequence number to the data.
- Allowing cache writes only when the version is newer than the current version.
- Using versioned keys and switching the pointer to the new version after commit.
- Checking the source version before writing if the cost is acceptable.
- Bounding the duration of refresh tasks and coordinating with invalidation mechanisms.

For example, a cache might store:

```json
{
  "version": 42,
  "value": {
    "price": 49.00,
    "currency": "USD"
  }
}
```

If a request attempts to write version 41 after version 42 already exists, the write must be rejected. Version comparison must execute atomically at the cache store; reading and comparing on the client alone is insufficient protection against concurrent writes.

## 8. Multi-Node Shared Caches and Invalidation Broadcasts

In multi-instance deployments, each instance may maintain a local in-memory cache while other instances also hold copies of the same data. If one instance updates data, the remaining instances must learn their copies are no longer valid.

Common topologies:

| Topology | How It Works | Considerations |
|---|---|---|
| Shared distributed cache | Multiple services or nodes access one cache store | Requires clear namespaces, access controls, schemas, and TTL policies |
| Node-local cache | Each instance keeps its own copy | Requires broadcast invalidation or short TTLs; skew across nodes can exist |
| Two-tier cache | Local L1, distributed L2 | Must define synchronization and precedence between tiers |
| Per-service cache | Each service owns its own cache | Reduces direct sharing but requires events or APIs to refresh data |

Broadcast invalidation via pub/sub can help nodes evict local copies. However, if a message is lost, a node can hold stale data until TTL expires. You must know whether the messaging mechanism guarantees delivery, persists messages, and resynchronizes when a node reconnects.

Never treat a "published" notification as proof that every node has processed invalidation. If business rules demand strict guarantees, use acknowledgments or version checks; if eventual consistency is acceptable, define time bounds and lag observability.

## 9. Designing Cache Keys to Prevent Coupling or Data Leaks

Cache keys are part of the contract. Keys must be specific enough to distinguish data and stable enough for parties to share under the same rules.

A key might follow:

```text
{domain}:{schema-version}:{tenant}:{resource-id}:{representation}
```

Example:

```text
catalog:v2:tenant-17:product-SKU-01:summary
```

Points to consider:

- **Namespace:** distinguish data domains and prevent collisions across modules.
- **Schema version:** avoid reading old payloads with new code or vice versa.
- **Tenant or permission scope:** private data must not accidentally be shared across tenants.
- **Query parameters:** if results depend on language, currency, region, role, or filters, those factors must be reflected in the key.
- **Normalization:** casing, encoding, and segment delimiter rules must be consistent.
- **Size and sensitive data:** avoid placing secrets or personal data directly in key names.

For instance, if a pricing page depends on currency, a key containing only `product:SKU-01` can cause USD and EUR requests to share a single result. Similarly, if a response depends on user permissions, the cache must not share a permission-filtered result across everyone.

Do not let multiple modules build key strings independently. Provide a key-building library or abstraction with clear rules, or let the data-owning module manage namespaces and access contracts.

## 10. Negative Caching and Non-Existent Data

Some systems also cache "not found" outcomes to prevent repeated lookups. This is *negative caching*. For example, when looking up a non-existent product SKU, the cache stores the missing result briefly.

Negative caches need a separate TTL because data absent today may be created tomorrow or even seconds later. If the TTL is too long, a newly created product continues to report as not found.

Clearly distinguish:

- Cache miss: the cache has no entry; must load from data source.
- Cached not found: the source was queried and confirmed no data existed at that time.
- Source unavailable: unable to verify because the source is failing.
- Access denied: data exists, but the caller lacks permission.

Do not cache database errors or timeouts as if data does not exist. A transient failure cached by mistake can cause all clients to keep receiving "not found" even after the source recovers.

## 11. Policies When the Cache Is Unavailable

A cache is an infrastructure component that can fail, fill up memory, overload, or lose connectivity. The application contract must define behavior when the cache cannot be read or written.

Options include:

- **Fail open:** bypass the cache and read from the authoritative source. Fits when the source can absorb extra load and correctness outweighs performance.
- **Fail closed:** reject or defer operations when data requirements cannot be guaranteed. Fits when proceeding could cause business or security risk.
- **Bounded stale fallback:** return a stale copy within a maximum allowed window while logging stale status.

No single option fits every kind of data. A catalog page can temporarily serve stale data; permission checks or balance confirmations may require reading the authoritative source.

Avoid infinite retries or stampeding fallbacks directly to the database when the cache fails, as that can trigger sudden load spikes. Configure appropriate timeouts, retry limits, circuit breakers, and concurrency caps.

## 12. Time, Clocks, and TTL Limits

TTL is typically enforced using the cache server's clock or application nodes' clocks. If nodes have skewed clocks, expiration calculations and timestamps can disagree.

Practical guidelines:

- If the cache server manages TTL, let the server handle expiration rather than having each client compute it with local clocks.
- When storing business timestamps, use explicit formats and time zones, typically UTC.
- Do not use wall-clock time to measure elapsed intervals within a process when a monotonic clock is available.
- Define maximum expiration bounds and unit rounding rules.
- Do not confuse cache TTL with legal retention periods, archival lifetimes, or business validity periods.

TTL enforcement can lag due to scan intervals or cache cleanup sweeps. Some caches expire entries lazily on read; others sweep in the background periodically. If strict freshness bounds are needed, inspect the actual cache technology semantics and add explicit verification.

## 13. Testing Cache Contracts

Cache tests should focus on observable behavior and lifecycle assumptions rather than depending on a specific cache library.

Key scenarios:

1. Cache hit returns data matching the contract.
2. Cache miss reads the authoritative source and populates the cache with TTL.
3. Expired entries are refreshed according to policy.
4. Data updates emit invalidation after commit.
5. Invalidation failures are retried or handled via fallback mechanisms.
6. Concurrent requests do not cause uncontrolled refresh load.
7. Stale data does not overwrite newer versions.
8. Keys have proper namespaces and tenant/representation scoping.
9. Negative cache does not retain non-existent results too long.
10. Cache unavailability triggers fail-open, fail-closed, or stale behavior per contract.

A *fake clock* can test TTL without waiting in real time:

```java
@Test
void expiredEntryIsLoadedAgain() {
    FakeClock clock = new FakeClock();
    InMemoryProductCache cache =
            new InMemoryProductCache(clock);

    Duration ttl = Duration.ofMinutes(2);
    cache.put(productId, firstView, ttl);

    assertEquals(Optional.of(firstView), cache.get(productId));

    clock.advance(Duration.ofMinutes(3));

    assertTrue(cache.get(productId).isEmpty());
}
```

This example assumes the cache implementation accepts an injected clock. In real systems, adapters can be verified with shared contract tests to ensure different cache implementations obey identical semantics.

Also test race conditions by controlling completion order of two load-and-write operations. Tests should verify an older version cannot replace a newer version when versioned writes are required by the contract.

## 14. Observing and Operating Caches

A cache policy cannot be evaluated merely by checking whether the application runs. Track metrics showing whether the cache serves its purpose and upholds freshness commitments.

Useful metrics:

- **Hit rate / miss rate:** fraction of requests served from cache versus loaded from source.
- **Latency:** cache read/write latency and fallback latency.
- **Eviction and expiration:** entries removed due to expiration or memory pressure.
- **Invalidation delay:** time from source commit until related cache entries are refreshed or evicted.
- **Stale response:** count of stale responses served under stale policies.
- **Refresh error:** errors when loading fresh data.
- **Stampede / lock contention:** concurrent requests waiting to refresh the same key.
- **Memory usage and key cardinality:** unexpected growth in memory or key counts.

A high hit rate does not automatically indicate good quality. A cache can serve stale data or mix scopes while still reporting a high hit rate. Therefore, combine performance metrics with freshness, error, and correctness metrics.

Do not log sensitive contents or entire payloads solely for cache monitoring. Log namespaces, operation types, data versions, and protected identifiers compliant with the system's data policy.

## 15. Common Mistakes

- **Treating TTL as a freshness guarantee:** TTL only bounds entry lifetime under a specific policy; clients or other nodes may still hold stale copies.
- **Using one TTL for all data types:** display data, permissions, and financial decisions have different freshness requirements.
- **Letting multiple services write the same key:** unclear which component owns the data and which write order is right.
- **Evicting cache before source data commits:** another request may reload the old value and store it in the cache.
- **Ignoring lost invalidations:** other nodes continue serving stale data until expiration.
- **Omitting versions on concurrent writes:** a slower refresh task can overwrite newer results.
- **Using insufficiently scoped keys:** tenant, language, currency, or permission data can leak across requests.
- **Caching errors as "not found":** transient outages turn into persisted negative results.
- **Failing to bound cache stampedes:** many requests hit the source simultaneously when an entry expires.
- **Scattering TTLs and keys across code:** components form conflicting assumptions that are hard to update together.

## 16. Shared Cache Design Process

When introducing a cache at a collaboration boundary or fixing a shared cache, follow these steps:

1. **Identify the data owner:** which component has authority to modify source data and responsibility for correctness?
2. **Identify consumers:** which components read copies and how fresh does each need the data?
3. **Define the key contract:** namespace, tenant, schema version, and parameters affecting the result.
4. **Define TTL semantics:** expire-after-write, expire-after-access, refresh, or stale-while-revalidate; specify defaults.
5. **Choose refresh strategy:** cache-aside, background refresh, or another strategy suited to load and business requirements.
6. **Design invalidation:** specify post-commit timing, replay on failure, and latency bounds.
7. **Handle concurrency:** prevent stampedes and block stale data from overwriting fresh data if needed.
8. **Define failure behavior:** fail-open, fail-closed, or bounded stale fallback.
9. **Test the boundary:** use fake clocks, test stale/fresh values, test invalidation, and test multiple consumers.
10. **Monitor operations:** track hit rate, invalidation lag, stale responses, refresh failures, and memory pressure.

## 17. Checklist

- [ ] There is a single authoritative data source and a clear owner.
- [ ] The cache is treated as a contracted replica, not an ad-hoc shared source of truth.
- [ ] Cache keys include required namespace, version, and tenant/representation scopes.
- [ ] TTL is defined with explicit semantics and business freshness requirements.
- [ ] An appropriate refresh and invalidation strategy exists.
- [ ] Invalidation occurs after source data commits and handles notification failures.
- [ ] Safeguards prevent stale tasks from overwriting newer data where needed.
- [ ] Cache misses, negative caches, and source errors are distinguished.
- [ ] Cache unavailability policies are defined per data type.
- [ ] Cache stampedes, timeouts, and retries are controlled.
- [ ] TTL and invalidation tests do not depend on wall-clock time.
- [ ] Freshness and invalidation delay metrics are tracked alongside hit rate.

Controlling shared caches and data expiration assumptions allows components to share data copies while keeping responsibilities and contracts clear. When the authoritative source, TTL semantics, keys, invalidation, failure behavior, and testing are explicitly defined, caches can be changed or replaced without forcing consumers to understand each other's implementation details. This reduces hidden dependencies and limits cascading impacts in the system.
