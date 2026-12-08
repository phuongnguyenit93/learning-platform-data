# TTL, Cache Invalidation, and Staleness Tolerance in Microservices

## 1. Why is cache freshness management an architectural problem?

In a microservices system, caching reduces response times and load on databases or downstream services. However, a copy of data kept in an instance's memory, Redis, CDN, or gateway can **diverge from the source of truth** the moment underlying data changes.

Suppose `catalog-service` serves product prices from cache. The business team updates prices in the database, yet three `catalog-service` instances and a CDN layer still hold old prices. Different users may see different prices, and a checkout request trusting stale cached prices directly can cause financial discrepancies. Conversely, if an article or category list lags by a few tens of seconds, user experience remains acceptable and caching delivers major gains.

The right question is not simply **"what TTL should I set?"** It includes:
- Which data may be stale, for how long, and under what conditions?
- What is the source of truth, and which events invalidate copies?
- After a successful write, which readers must see the new value immediately?
- If invalidation events are delayed or lost, what is the final safety net?
- How can multi-layer caches extend staleness unexpectedly?
- When Redis or the database fails, should we serve stale data or fail?
- How do we prove freshness policies hold via metrics and tests?

**TTL (Time to Live)** governs how long an entry may remain stored or be considered valid under cache rules. **Invalidation** actively marks or removes copies when source data changes or becomes untrusted. **Staleness tolerance** defines the upper bound on staleness the business accepts for returned values.

These three mechanisms complement each other: TTL bounds maximum lifetime; invalidation shrinks the post-write inconsistency window; staleness tolerance dictates when stale copies may be served, when a fresh fetch is mandatory, and when to reject requests.

## 2. Learning objectives

After this lesson, learners can:
1. Distinguish TTL, expiration, eviction, invalidation, freshness, and entry age.
2. Design cache-aside, write-through, write-behind, and event-driven invalidation in microservices.
3. Define soft TTL, hard TTL, stale-while-revalidate, and stale-if-error from business requirements.
4. Explain race conditions that resurrect stale entries after deletion.
5. Design key/versioning, outboxes, retries, and protection against out-of-order events.
6. Measure hit ratios, stale age, invalidation lag, cache stampedes, and database impact.
7. Build strategies for multi-tier caches, failing data sources, and sensitive data.
8. Test and roll out observable caching policies with safe tuning controls.

## 3. From source of truth to cached copies

Example multi-layer cache architecture:

~~~text
Client / Browser cache
        │
        ▼
CDN / API Gateway cache
        │
        ▼
catalog-service
   ├── Local in-process cache (L1, per instance)
   ├── Redis / distributed cache (L2)
   └── Catalog database (source of truth)

Other services can subscribe to ProductUpdated events
and maintain separate read models or caches.
~~~

Each layer has distinct TTL policies, invalidation mechanics, quotas, and risks:
- **Browser/CDN** sits closest to users and works well for shareable content, requiring matching HTTP cache headers and authorization boundaries.
- **In-process cache** gives ultra-low latency yet keeps isolated copies per instance; invalidating one instance leaves peer instances untouched.
- **Distributed cache** is shared across replicas yet remains a copy of the database; multi-region deployments can introduce replication lag.
- **Read models / materialized views** typically sync asynchronously via events; they act as derived data stores whose update lag must be monitored.
- **Database** is the source of truth per aggregate ownership boundary; never treat a cache as the sole primary record unless explicitly engineered with equivalent durability guarantees.

Freshness policy must follow the **actual request path**. A Redis entry that just expired can be repopulated from a stale local cache, or an outer CDN with a longer TTL than inner tiers can still serve old responses.

## 4. Terms to distinguish

| Term | Meaning | Notes |
| --- | --- | --- |
| TTL | Lifetime duration per cache policy | Usually set on creation/update; may be fixed or sliding |
| Expiration | Entry passes its validity duration | Not necessarily freed from RAM at that exact instant |
| Eviction | Entry removed due to capacity or replacement policy | Can happen well before TTL expires |
| Invalidation | Actively removing or marking untrusted cache entries | Must reach the right layers and keys |
| Freshness | Alignment with committed data state | Not identical to how long an entry sat in cache |
| Stale data | Cached copy missing newer source updates | May be detectable or undetectable locally |
| Entry age | Elapsed time since the entry was fetched/created | Does not prove the source stayed unchanged |
| Soft TTL | Threshold where refresh triggers while stale may still be served | Commonly paired with stale-while-revalidate |
| Hard TTL | Final age limit beyond which stale data must not be served | Must be enforced consistently across tiers |
| Invalidation lag | Time from source change to copy invalidation | Measurable via event/version timestamps |
| Consistency window | Divergence period between source and readers | Depends on sync, failures, retries, and topology |

**Entry age does not equal "staleness duration."** An entry loaded 90 seconds ago is still completely fresh if the source has not changed. Conversely, an entry loaded 1 second ago is already stale if a write committed right afterward. True staleness requires comparing against source version, source modification time, or reliable event watermarks.

In Redis or cache libraries, distinguish **fixed TTL after write** from **sliding TTL (time-to-idle)**. Sliding TTL can keep hot entries alive indefinitely; without a hard age ceiling or proper invalidation, it gives no real-time staleness bound.

## 5. Consistency levels and acceptable business staleness

Not every API requires the same consistency model.

**Strong/linearizable reads** require reads to observe a total update order under strong guarantees; asynchronous caches cannot provide this on their own. **Read-your-writes** ensures a user who updates data immediately sees their own new version. **Monotonic reads** ensure a client never sees an older version after observing a newer one. **Eventual consistency** permits temporary divergence while guaranteeing convergence once updates and retries run.

Write policies in testable terms:

| Data and action | Suggested design staleness | Decision when unguaranteed |
| --- | --- | --- |
| Introductory pages, rarely updated categories | Minutes or longer if business agrees | Serve bounded stale; refresh in background |
| Product listing pages | Seconds/minutes depending on campaigns | Short TTL + `ProductUpdated` invalidation |
| Reference display prices | Short staleness, notify if final price changed | Verify current price at transaction checkout |
| Displayed inventory | Briefly approximate | Reserve/verify at owning source on order placement |
| Access permissions, account lock status | Very high freshness and fast revocation | Deny or query authoritative source rather than serving stale indefinitely |
| Transaction limits, payments, fraud checks | Strict consistency requirements | Never make final decisions from stale cache |
| Analytics dashboards & recommendations | Tolerates stale labeled "updated at ..." | Defer refreshes or serve last-known-good |

Table durations are illustrative starting points, not default SLAs. Business owners must sign off on **maximum staleness**, impact when exceeded, and fallback behavior.

A clear requirement beats "cache for 5 minutes": **"For the catalog read API, under normal operation 99% of requests see updates within 60 seconds of source commit; during source outages responses up to 5 minutes old may be served marked degraded; checkout always verifies prices and stock with the owning services."** This defines measurable targets and outage behavior.

## 6. TTL: choosing values by risk, load, and update rate

Longer TTLs reduce cache misses and origin load, but widen the staleness window whenever invalidation fails or lags. Shorter TTLs improve refresh cadence at the cost of higher origin load and miss latency.

No single TTL fits every key. Weigh:
1. **Update frequency:** prices, config, and permissions change differently from static catalogs.
2. **Impact of staleness:** wrong checkout pricing hurts far more than a slightly delayed dashboard view count.
3. **Cost of a cache miss:** heavy DB queries, RPC fan-outs, or metered third-party APIs.
4. **Traffic and key hotness:** hot keys risk stampedes when expiring simultaneously.
5. **SLOs:** can miss latency push p95/p99 over target?
6. **Invalidation reliability:** are change events reliable, and what handles dropped events?
7. **Multi-layer and multi-region topology:** effective TTL compounds across local, Redis, CDN, replicas, and regions.

### 6.1. Simple quantitative example

If updates to a key approximate a Poisson process at mean rate $\lambda$ updates/second, the probability of at least one update within interval $t$ is:

**P(change within t) = 1 − exp(−λ × t).**

For config changing every 300 seconds on average ($\lambda = 1/300$), over 60 seconds the probability of at least one change is roughly **18.1%**.

This is **not the exact fraction of requests guaranteed to see stale data**. The formula estimates source-change likelihood under idealized assumptions; it omits refresh timing, access skew, invalidation, event lag, and multi-tier caching. Use it to build TTL intuition rather than replace empirical measurement.

### 6.2. Fixed vs. sliding TTL

- **Fixed TTL:** expires at a fixed offset from creation/update, making hard age limits straightforward.
- **Sliding TTL / time-to-idle:** reads extend expiration; useful for managing idle resources, risky for keeping hot entries stale forever.
- **Expire at business boundary:** e.g., price tables expiring at 00:00 in a defined timezone, or tokens/offers with official expiry timestamps. Business boundaries must still be enforced at the authoritative source and final decision points, not solely by cache timers.

Pair TTLs with versions, epochs, or validity timestamps when staleness carries high risk. Standardize clocks, monotonic timers, and clock-skew handling for timestamped entries.

## 7. Cache-aside pattern and the role of invalidation

Cache-aside (lazy loading) is widely used:

~~~text
READ(key):
    value = cache.get(key)
    if value exists and is fresh:
        return value

    value = authoritativeStore.read(key)
    cache.put(key, value, ttl)
    return value
~~~

Pros: caches only actively read data and is easy to add to a service. Cons: misses hit the origin and updates require synchronization.

Corresponding write flow:

~~~text
WRITE(key, newValue):
    commit newValue to authoritativeStore
    after successful commit:
        publish change notification / invalidate cache(key)
~~~

**Never invalidate before the database commit succeeds** and assume sync is done. A concurrent reader can miss, read old pre-commit DB data, and repopulate the cache with stale data. Yet **post-commit invalidation alone still does not prevent all races**; the next sections show how stale data can return.

If a cache miss hits a database failure, serving stale data depends on operation policy. For checkout, failing closed or returning an error is safer than deciding from unverified data.

## 8. Cache write and update strategies

| Strategy | Main flow | Strengths | Risks |
| --- | --- | --- | --- |
| Cache-aside + invalidate | Write DB, invalidate key post-commit | Simple, caches on demand | Races, miss storms, event lag |
| Write-through | Write layer updates DB and cache | Cuts misses right after writes | Must manage atomicity and concurrent write order |
| Write-around | Write source only, skip populating cache | Keeps seldom-read writes out of cache | Next read misses |
| Write-behind / write-back | Write cache first, flush DB asynchronously | Low write latency | Data loss on cache failure, ordering/durability complexity |
| Event-driven invalidation | Post-commit event deletes/marks keys | Propagates across caches/consumers | Delayed, duplicate, out-of-order, or lost events |
| Versioned keys | Key embeds source version or epoch | Prevents stale resurrection | Needs current version lookup, old-key GC |
| Short TTL only | Wait for natural expiration | Minimal sync infrastructure | Staleness window up to TTL (or more across tiers) |

Microservices commonly combine **database as source of truth + cache-aside + event-driven invalidation + bounded TTL**. This converges eventually even if events drop, though it does not create strong consistency by itself.

Write-behind is viable only when durability, idempotency, ordering, and crash recovery are explicitly engineered. For critical transactions, never treat "written to cache" as proof that business data committed durably.

## 9. Active cache invalidation

### 9.1. Key-based invalidation

When `catalog-service` updates product 42, the application clears or invalidates keys:
- `product:42`
- `product-summary:42`
- Affected cached search results
- Relevant locale, currency, or tenant variants

The hard part is the **cache dependency graph**. One field change can span multiple aggregated keys. Clearing `product detail` while forgetting `category listing` or `search page` leaves users seeing stale values on other screens.

Never manage dependencies by wildcard-scanning all of Redis on every write in high-load systems. Use versioned key namespaces, explicit dependency indexes, aggregate-routed events, or short TTLs for aggregations too complex to invalidate precisely.

### 9.2. Event-driven invalidation

A more reliable flow emits an identifiable event:

~~~text
ProductUpdated {
  eventId: "event-9812",
  productId: "42",
  version: 18,
  committedAt: "timestamp-from-source"
}
~~~

Cache consumers read the event and evict/mark matching keys. Events need **aggregate ID**, **version/sequence**, and change type. Exclude sensitive fields consumers do not need.

Flow:

~~~mermaid
sequenceDiagram
    participant API as Catalog API
    participant DB as Catalog DB
    participant OB as Outbox
    participant BUS as Event broker
    participant IC as Invalidation consumer
    participant CACHE as Cache

    API->>DB: Update product, version = 18
    API->>OB: Store ProductUpdated in same DB transaction
    DB-->>API: Commit
    OB->>BUS: Publish committed event
    BUS->>IC: Deliver event (may retry)
    IC->>CACHE: Invalidate key/version
    IC-->>BUS: Acknowledge after handling
~~~

Conceptually, the outbox record commits **in the same DB transaction as the data write** under the transactional outbox pattern. A relay/CDC worker publishes post-commit, with retries and deduplication for at-least-once delivery. If the DB cannot share a transaction across both records, design another reliable mechanism.

### 9.3. Handling lost events

If an event is lost or a consumer stalls, caches do not invalidate promptly. A finite TTL serves as a **fallback convergence mechanism**, though it cannot guarantee a business staleness SLA if local caches keep reloading from stale Redis, sliding TTLs extend lifetimes, or sources serve lagging read models.

Safeguards:
- Durable subscriptions/offsets and retries on handler errors.
- Dead-letter queues or backlog detection with operational alerts.
- Lag metrics from commit timestamp to target tier invalidation.
- Idempotent handlers for duplicate events.
- Version reconciliation or full cache refresh/rebuild mechanisms.
- Independent TTLs and hard age caps to block overly old copies.

## 10. Race condition: stale data returning after invalidation

A classic race between a read miss and a write:

~~~text
T0  Reader A misses key product:42
T1  Reader A starts SELECT product -> reads version 17
T2  Writer B commits product version 18
T3  Writer B deletes cache product:42
T4  Reader A finishes and SETS cache = version 17 with fresh TTL
T5  Reader C reads cached version 17 even after invalidation ran
~~~

Using only "write DB then delete cache" still allows stale repopulation at `T4`, keeping old data alive for another full TTL.

Solutions depending on required consistency:

1. **Versioned cache keys:** write `product:42:v18` instead of overwriting `product:42`. Readers fetch the authoritative version or a reliable pointer; never rely indefinitely on a stale version pointer.
2. **Version compare-and-set:** cache writes succeed only if the incoming version is not lower than the stored watermark/version.
3. **Tombstone / fencing token:** invalidation bumps a generation counter so older in-flight loaders cannot write back under an obsolete generation.
4. **Read-after-write from source:** freshness-critical requests bypass cache or supply a `minimumVersion` so readers reject older entries.
5. **Short TTL + invalidation:** accept bounded staleness risk for low-impact data, backed by monitoring.

Simply adding a `version` field to JSON does not fix the race. Define **who issues versions**, where watermarks live, how atomic ordering is enforced, and how delayed loaders behave.

## 11. Out-of-order events and duplicates

Suppose `ProductUpdated(version=19)` arrives before `ProductUpdated(version=18)` due to retries, partitioning, or processing lag. If a consumer overwrites the cache blindly with the latest arrived event payload, it regresses state back to version 18.

Handling pattern:

~~~text
onEvent(event):
    lastSeen = watermarkStore.get(event.aggregateId)
    if event.version <= lastSeen:
        acknowledge / ignore duplicate or older event
        return

    invalidateAssociatedKeys(event.aggregateId)
    watermarkStore.advanceIfGreater(event.aggregateId, event.version)
    acknowledge after reliable handling
~~~

This is pseudocode. Production implementations must handle concurrency, mid-step crashes, and eventual retries when checking/advancing watermarks and invalidating. Depending on policy, advance the watermark after invalidation completes or use atomic store fencing. **Never acknowledge before durable processing evidence exists** if doing so risks dropping an event while leaving stale data cached.

With partitioned consumers, ordering holds **per partition/key**—never assume global total order across all events. Per-aggregate monotonic versions are far safer than distributed timestamps prone to clock skew.

If an event merely signals "changed," invalidating keys is usually safer than overwriting cache values from delayed event payloads. When events directly update read models, version guards and reconciliation become even more vital.

## 12. Soft TTL, hard TTL, and controlled stale serving

A flexible policy partitions entry age into zones:

~~~text
Loaded at t0
  |
  |---- Fresh ----------------------|  soft TTL
  |                                 |
  |---- Conditionally allowed stale --------------| hard TTL
                                                   |
  |---- Never serve; must refresh or error -------|
~~~

Example:
- **Soft TTL = 30 seconds:** after 30 s, trigger background refresh.
- **Hard TTL = 120 seconds:** relative to when data was fetched/verified at the source, never serve entries older than 120 s.
- **Stale-while-revalidate:** between 30–120 s, serve stale copies and refresh asynchronously if the operation allows.
- **Stale-if-error:** when the source fails, keep serving last-known-good only up to 120 s and record degraded status.

Numbers are illustrative. Crucially, **hard age must anchor to when the source verified the data**, never resetting when an instance copies the same stale entry from Redis into a local cache.

Pseudocode:

~~~text
read(key, policy):
    entry = cache.get(key)

    if entry exists and entry.age <= policy.softTtl:
        return entry.value

    if entry exists
       and entry.age <= policy.hardTtl
       and policy.allowStaleForThisOperation:
        scheduleSingleBackgroundRefresh(key)
        return entry.value with freshness metadata

    fresh = source.read(key)
    if fresh succeeds:
        cache.replaceWithSourceVersion(fresh)
        return fresh.value

    if entry exists
       and entry.age <= policy.hardTtl
       and policy.allowStaleOnError:
        recordStaleServed(key)
        return entry.value with degraded freshness metadata

    fail according to operation contract
~~~

Production code needs per-key refresh locking, deadlines, cancellation, metrics, and care not to leak sensitive staleness internals via headers. For strong-consistency actions, disable `allowStale` and route directly to authoritative reads or fail cleanly.

**Stale-while-revalidate never means "stale forever as long as responses stay fast."** Once hard TTL expires, fail closed or query the source.

## 13. Stale-if-error and choosing fail-open vs. fail-closed

When the source is unavailable, serving stale data improves availability, yet must match business impact.

| Scenario | Safe to serve stale? | Conditions |
| --- | --- | --- |
| Static product catalog | Usually yes | Show update timestamp or notice if needed |
| Help articles, static images | Yes | Within retention and not violating takedown rules |
| Displayed prices | Bounded | Reference only; verify at payment |
| Displayed stock | Bounded | Ordering/reservation requires live source |
| Locked account status | Usually no | Skip stale or query consistent store |
| Permissions, auth decisions | Very restricted | Per security policy; default to denying unverified grants |
| Payment authorization, fraud scoring | Strictly risk-governed | Never decide using expired data |

Distinguish **availability SLOs** from **correctness SLOs**. Returning stale copies during a DB outage raises HTTP 200 rates while eroding business accuracy. Track and surface degraded responses explicitly in operations tooling.

Never use `stale-if-error` to mask a prolonged dependency outage indefinitely. Enforce hard age caps, alerts, backoff retries, and clean recovery to fresh reads once the source heals.

## 14. Multi-tier caches and effective end-to-end age

Suppose:
- L1 local cache TTL = 10 s.
- L2 Redis TTL = 60 s.
- CDN TTL = 120 s.

You cannot assume responses are always fresher than 120 s simply from the largest single TTL. If local cache fetches from Redis right before Redis expires and starts a fresh 10 s local TTL, and the CDN caches that copy for 120 s, total age compounds across **cascading refetches**. Sliding TTLs or refreshing from stale intermediate sources extends staleness further.

Controls:
1. Embed `sourceVersion` and `fetchedAt`/`verifiedAt` inside cache entries where possible.
2. Compute hard age from source verification time; never reset it when copying between tiers.
3. Map which layers must be purged or namespace-bumped on invalidation.
4. Align CDN, gateway, local, and Redis TTLs under one freshness contract.
5. In multi-region setups, account for replication lag and event propagation delay.
6. Never let public CDNs cache user- or tenant-specific payloads under shared keys.
7. Test end-to-end with all tiers active; testing a backend service directly misses CDN staleness.

Designs often pick L1 TTLs shorter than L2 plus invalidation events for L1; tune exact values from latency/miss costs and freshness contracts rather than habit.

## 15. HTTP cache headers and CDNs

For HTTP APIs, cache headers form a contract between servers and clients/shared caches. Common directives:

- **`Cache-Control: max-age=60`**: allows caches to treat the response as fresh for 60 s under HTTP rules.
- **`s-maxage=120`**: freshness lifetime specifically for shared caches, overriding `max-age` there.
- **`stale-while-revalidate=30`**: permits serving stale for an extra window during background revalidation where supported.
- **`stale-if-error=60`**: permits serving stale on origin errors where supported.
- **`private`**: restricts response to private caches; forbidden in shared caches.
- **`no-store`**: forbids caching; standard for protected sensitive content.
- **`ETag` + `If-None-Match`**: conditional revalidation returning `304` when unchanged.
- **`Vary`**: declares request headers affecting representation so shared caches separate variants.

Example for a slowly changing public catalog:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=60, stale-while-revalidate=30
ETag: "catalog-v18"
Content-Type: application/json
~~~

This policy is illustrative and depends on CDN/browser capabilities. When immediate update purges are required, add CDN invalidation or versioned keys. For user- or tenant-scoped responses, design `Cache-Control`, authorization, cookies, `Vary`, and cache keys carefully; never mark responses `public` merely because the method is `GET`.

Distinguish HTTP caching from backend application caches in Redis. Sending `max-age` governs HTTP caches, not Redis keys inside your services.

## 16. TTL jitter and preventing cache stampedes

A **cache stampede** occurs when many requests miss a hot key simultaneously (or many keys expire together), driving hundreds of queries into the database in moments.

Example: 500 req/s reading the same popular product. When its entry expires, 500 concurrent `SELECT`s can exhaust DB pools and trigger timeouts.

Mitigations:
- **Single-flight / request coalescing:** per instance, only one request fetches from the origin per key while others wait up to a deadline.
- **Distributed leases/locks:** minimize duplicate refreshes across instances; require lease TTLs, fencing, and dead-owner recovery.
- **Stale-while-revalidate:** return stale within hard TTL while one background worker refreshes.
- **TTL jitter:** spread expirations across keys—for example, randomizing within 90–110% of base TTL per policy.
- **Prewarming:** warm critical keys post-deploy or ahead of predicted spikes.
- **Backpressure / rate limiting:** cap miss traffic reaching dependencies.
- **Negative caching:** briefly cache verified "not found" states when permitted by contract.

Jitter prevents **many keys** from expiring together; for a single ultra-hot key, pair it with single-flight, locks, or bounded stale serving. Locks alone do not prevent stale overwrites if an old holder wakes after lease expiry or multiple cache layers exist.

With distributed locks, use source versions or fencing tokens so an expired lock holder cannot overwrite a newer worker's result.

## 17. Negative caching and caching errors

Negative caching stores "not found" or "empty" states to stop repeated origin misses. For instance, a non-existent product ID queried 100 times/second can be negatively cached for a few seconds to shield the DB.

Watch-outs:
- Newly created products may return 404 until the negative TTL expires.
- A 404 resulting from authorization (hiding object existence) must never be shared across tenants.
- Timeouts, 503s, and dependency outages must never be cached as "does not exist" unless explicitly intended.
- Negative entries need separate keys, versions, and risk-appropriate TTLs.
- Bypass negative caches on operations reading immediately after creation.

Model explicit result types—`ProductFound(version=18)`, `ProductNotFound(checkedAt=...)`—instead of ambiguous `null` values conflating "never queried" with "verified absent."

## 18. Distinguishing cache deletion from data revocation

Special cases include revoked permissions, legal takedowns, or personal data deletion requests. A 24-hour cache TTL is no excuse to keep serving revoked content.

Build a **revocation/invalidation path**:
1. Update the authoritative source or ownership/permissions.
2. Emit a high-priority change event/outbox entry.
3. Bump a version/revocation epoch or purge affected layers.
4. On incoming requests, verify current version/permissions whenever cached entries might lag.
5. Verify via telemetry that every serving endpoint stopped returning revoked data.
6. Maintain emergency purge procedures and audit trails.

**TTL expiry does not guarantee immediate physical erasure.** Expired bytes can linger in RAM, snapshots, backups, or replicas. Handle retention and erasure through dedicated storage, security, and privacy controls rather than relying on small TTLs alone.

## 19. Cache keys, namespaces, and multi-tenancy

Under-specified keys cause wrong outputs or leaks:

~~~text
Insufficient: product:42
Required when output varies: tenant:<tenant>:product:42:currency:VND:locale:vi
~~~

This key format is illustrative; real systems apply encoding/canonicalization, length bounds, and schema versioning.

Evaluate key dimensions:
- Tenant or access scope whenever output differs across tenants.
- Locale, currency, feature flags, and price-visibility permissions.
- API/schema version when payload structure changes.
- Query parameters affecting output, with normalized ordering/encoding.
- Never embed raw tokens, secrets, or unnecessary PII in keys.
- Service and environment namespaces to prevent collisions on shared clusters.

Staging catalogs must never share keys with production catalogs; isolate cache instances and credentials per environment for safety. On multi-tenant Redis clusters, back naming conventions with ACLs and network isolation.

## 20. Versioned keys and generation-based invalidation

For rapidly changing data or high stale-resurrection risk, embed versions in keys:

~~~text
product:42:v17 → old copy
product:42:v18 → new copy
current-version:product:42 → 18
~~~

Readers obtain the current version from a suitably trusted source and read the corresponding versioned key. Writers commit version 18 and advance the published version. Old keys can linger until TTL without being picked by valid readers.

**Weakness to address:** if `current-version` itself is cached stale, readers still pick v17. Never assume versioned keys automatically give strong consistency. Sensitive operations may need authoritative version lookups, reliable watermarks, or minimum versions carried in session tokens.

Versioned keys raise key counts and storage usage; enforce retention and garbage collection so mutations do not accumulate endless copies. In multi-region setups, define version scope and concurrent-writer conflict rules.

## 21. Read-your-writes and user sessions

Suppose a user renames their display name from "Lan" to "Lan Anh"; an immediate follow-up read hits another replica or stale cache and sees "Lan." That violates read-your-writes even though eventual consistency is technically working.

Options:
1. Return the updated state in the write response so the UI updates directly from it.
2. Bypass cache or query the authoritative source during the post-write session window.
3. Pass the newly written **`minimumVersion`** so readers accept only cache entries at least that new.
4. Advance a session revision token to route reads to caught-up read models or wait up to a deadline.
5. Use stronger consistency mechanisms for operations requiring strict guarantees.

If `minimumVersion` cannot be met before the deadline, define clear fallback behavior: bounded wait, source read, or explicit unsynced status. Never silently serve stale data when the API promises read-your-writes.

Access-permission changes require tighter guarantees than display-name edits; never apply casual UI rules to security enforcement.

## 22. Relationship to transactions and the transactional outbox

Committing a database write and publishing an event to a broker touch two separate systems. If the DB commit succeeds and event publishing fails, cache consumers never hear about the change. If an event publishes before commit and the transaction rolls back, caches invalidate for a change that never occurred.

**Transactional outbox** mitigates this:
1. Business write and outbox row commit in the same database transaction.
2. A relay/CDC worker reads committed outbox rows and publishes events.
3. Broker/consumers process at-least-once with idempotency and retries.
4. Consumers advance watermarks, invalidate caches, or refresh read models.
5. Monitor outbox backlog and age to spot convergence delays.

An outbox does not create distributed atomicity between DB and cache; it makes change notifications far more reliable. Read models and caches remain eventually consistent, backed by TTLs, hard age caps, and source versions.

If event delivery lags by several minutes, an outbox alone cannot meet a few-second freshness SLA; monitor lag and bypass cache or prioritize sync channels when lag exceeds bounds.

## 23. Caching strategies across microservices data types

| Data category | Suggested approach | Risks and guardrails |
| --- | --- | --- |
| Reference catalog | Cache-aside, moderate TTL, event invalidation | Staleness tolerable within explicit bounds |
| Product detail | L1/L2 cache-aside, versions, TTL | Purge all key variants on update |
| Promotional pricing | Short TTL, price-change invalidation | Order confirmation must verify live pricing |
| Displayed stock | Very short TTL or lag-monitored read model | Stock reservation must be authoritative to prevent oversell |
| Non-sensitive session metadata | Session-aligned TTL and security policy | Never leak sessions across users/tenants |
| Access permissions | Proper revocation and consistency mechanism | Never grant access from revoked cached state |
| Feature flags | Push invalidation or short-TTL polling | Kill switches need fast, reliable propagation |
| Reports/analytics | Longer TTLs with "as of" timestamps | Surface sync lag and data timestamp clearly |
| High-quota external APIs | Bounded cache, backoff, `stale-if-error` | Track provenance, cap age, avoid semantic errors |
| Rate-limit counters | Atomic counters, window-aligned TTL | Avoid best-effort caches for strict protection |

This table is a starting point. One API may mix freshness tiers—such as homepage display pricing vs. final payment pricing. Separate contracts per operation rather than forcing one TTL on an entire aggregate.

## 24. Implementation patterns in Java/Spring Boot

In Spring Boot, you can use the cache abstraction or Redis/Caffeine clients directly. However, simple `@Cacheable` annotations do not automatically solve event ordering, stale-while-revalidate, outboxes, or multi-instance consistency.

### 24.1. Java pseudocode for version-guarded cache-aside

~~~java
public ProductView getProduct(String tenantId, String productId) {
    String key = cacheKey(tenantId, productId);
    CacheEntry<ProductView> cached = cache.get(key);

    if (cached != null && freshnessPolicy.isFresh(cached)) {
        return cached.value();
    }

    ProductRecord fromDb = productRepository.findById(tenantId, productId);
    ProductView value = ProductView.from(fromDb);

    // Write to cache only if sourceVersion/watermark does not regress.
    cache.putIfVersionNotOlder(
        key,
        CacheEntry.of(value, fromDb.version(), clock.instant()),
        freshnessPolicy.hardTtl()
    );
    return value;
}
~~~

`CacheEntry`, `putIfVersionNotOlder`, and `freshnessPolicy` are illustrative abstractions, not built-in Spring Boot APIs. Version comparison must execute atomically in the cache backend. Storing versions without CAS still leaves concurrent writes vulnerable to out-of-order overwrites.

### 24.2. Binding invalidation to transaction commit

~~~java
@Transactional
public void updateProduct(UpdateProduct command) {
    Product product = productRepository.loadForUpdate(command.id());
    product.apply(command);
    product.incrementVersion();

    productRepository.save(product);
    outboxRepository.add(ProductUpdatedEvent.from(product));
    // Event relay publishes post-commit. Never rely on calling Redis
    // as primary evidence of a committed transaction.
}
~~~

This is a skeleton: classes and methods are illustrative and require real repositories, transaction boundaries, and outbox definitions. Under concurrent writers, apply optimistic or pessimistic locking so versions increment monotonically without lost updates.

### 24.3. Idempotent invalidation consumer

~~~java
public void onProductUpdated(ProductUpdated event) {
    if (!versionStore.tryAdvance(event.productId(), event.version())) {
        return; // duplicate or older than already processed version
    }
    cacheInvalidator.invalidateProductAndDependentKeys(event.productId());
}
~~~

This snippet is illustrative. Advancing the watermark **before** invalidation completes risks skipping retries on crash and leaving stale cache behind. Production implementations must order steps or persist processing state so premature acks/advances never occur—for example, invalidating idempotently before committing the watermark, or using an outbox/state machine.

Real consumers must specify acks, retries, timeouts, and mid-step crash handling. Sample code clarifies responsibilities rather than replacing a fully designed sync protocol.

## 25. Observing data freshness and cache effectiveness

**Cache hit rate** is helpful yet insufficient: a cache serving stale errors at a 99% hit rate is broken. Track these groups:

| Category | Suggested metrics | Questions to answer |
| --- | --- | --- |
| Effectiveness | Hit/miss rate by service/operation | Does the cache actually cut origin load? |
| Latency | Cache read/write p95, source fetch p95 | How much latency does caching save? |
| Freshness | Served entry age, stale-served count | Are responses breaching hard age? |
| Synchronization | Invalidation lag, outbox lag, consumer lag | How long from commit until copies clear? |
| Versioning | Stale-version rejections, version mismatches | Are old entries resurfacing after invalidation? |
| Pressure | Evictions, memory usage, connection errors | Is the cache saturating? |
| Contention | Single-flight refresh waits, lock timeouts | Are stampedes or duplicate refreshes happening? |
| Origin | DB QPS, query latency, pending pool waits | Are cache misses exceeding DB capacity? |
| Reliability | Timeouts, fail-open/fail-closed counts | Do cache outages follow policy? |

For example, if an event is created at 10:00:00 and handled by the invalidation consumer at 10:00:02, invalidation lag is 2 seconds in that measurement. Timestamps must come from reliable clocks; inter-host skew can yield negative or distorted numbers. Use broker offsets or synchronized timing where needed.

**Measure real staleness** by sampling cache versions against source versions or tracking event/commit versions rather than checking remaining TTL alone. Sampling origin comparisons carries cost, so apply sampling rates and quotas.

### 25.1. Metric misconceptions

- High hit rates do not prove freshness or correctness.
- Publishing an invalidation event does not prove every cache instance processed it.
- Deleting a Redis key does not prove browsers, CDNs, or L1 caches are clean.
- A 60-second TTL does not guarantee updates reach all readers within 60 seconds when relays, layered refetches, or sliding TTLs exist.
- Lower request p99 does not prove business actions are valid.
- Zero error logs do not prove stale data is not being served.

For critical data, put deployment version, source version, policy revision, and freshness status on the same dashboard to distinguish code bugs from invalidation changes during incidents.

## 26. SLIs/SLOs for freshness and correctness

Testable SLIs:

1. **Fresh read ratio:** share of responses with `sourceVersion >= requiredVersion` on versioned requests.
2. **Bounded staleness ratio:** share of responses with known data age `<= X seconds` for a given operation.
3. **Invalidation propagation latency:** p95/p99 time from commit until target cache tiers are invalidated.
4. **Stale served on error:** count of degraded responses served during source errors and their age distribution.
5. **Unauthorized stale use:** count of access decisions made using revoked state.
6. **Correct business outcome:** share of checkouts using authoritatively validated price and stock.

Specify denominators clearly: if freshness SLIs come from sampled responses, state sample scope and confidence. Never claim "99.99% of users see fresh data" from Redis metrics alone when CDNs and browsers go unmeasured.

Hypothetical catalog SLO: 99% of cached queries verified within 60 seconds of source version under healthy sync infrastructure. Production SLOs must pin down version checks, age measurement, and outage semantics—a name alone cannot substitute for an exact measurement definition.

For payments and auth, correctness/authorization SLIs outweigh "cache response time." Certain decisions should never pass through stale caches under any window.

## 27. Failure modes and operational playbooks

### 27.1. Redis disconnects

- Short cache client timeouts paired with circuit breakers and bulkheads.
- Rate-limit or concurrency-cap fallbacks to the origin.
- Keep single-flight active to avoid flooding the database.
- If the origin lacks capacity, return 503/429 per contract instead of triggering retry storms.
- Low-sensitivity data can fall back to local last-known-good within hard TTL.
- Monitor DB QPS, pending pool waits, and cache reconnects.

### 27.2. Invalidation consumer falls behind

- Monitor lag per partition/consumer group and handler error rates.
- Stop serving stale once hard age limits are exceeded.
- Recover consumers, replay from durable logs, and reconcile versions.
- If affected keys cannot be scoped reliably, bump the namespace epoch to invalidate stale caches—while forecasting the resulting miss load.

### 27.3. Region replication lag

- Clarify the authoritative write source and replication topology.
- Monitor per-region lag.
- For read-your-writes requests, enforce minimum versions, route appropriately, or fall back per policy.
- Avoid resolving concurrent writes with unsynchronized wall-clock timestamps; use source-assigned ordering/versions.

### 27.4. Emergency data takedown

- Trigger version/namespace purges or priority invalidation channels.
- Block sensitive routes at the gateway or origin if necessary.
- Verify serving endpoints reflect the new state and reconcile.
- Record an audit trail of the revocation decision and completion timestamp.

### 27.5. Post-deploy cache stampede

- Check whether a new schema version shifts all cache keys at once.
- When changing namespaces, prewarm hot keys in a controlled fashion.
- Apply single-flight, TTL jitter, origin quotas, and gradual rollouts.
- Avoid abruptly shrinking TTLs across all keys during peak traffic.

## 28. Testing TTL and invalidation

Tests must prove *time-dependent and concurrent behavior*, not merely basic get/set.

### 28.1. Time-based tests

Use a fake or injectable clock:
1. At $t = 0$, read source version 1 and populate cache.
2. At $t = \text{soft TTL} - 1\text{ ms}$: response is still fresh.
3. At $t = \text{soft TTL} + 1\text{ ms}$: background refresh triggers per policy.
4. At $t = \text{hard TTL} - 1\text{ ms}$: if source fails and operation allows, stale may be served.
5. At $t = \text{hard TTL} + 1\text{ ms}$: stale entry is no longer returned.
6. Copying an entry from L2 to L1 does not reset `verifiedAt` without re-verifying the source.
7. Eviction before TTL triggers a clean miss and reload.

### 28.2. Concurrency race tests

Stage deterministic races using barriers:
- Reader selects version 17 and pauses right before `cache.put`.
- Writer commits version 18 and invalidates.
- Reader resumes and attempts to store 17.
- Verify version guards/fencing block version 17 from becoming valid.

Likewise, deliver event version 19 before 18, duplicate identical events, and crash a consumer between invalidation and ack. Verify caches never regress versions and incomplete events retry cleanly.

### 28.3. Multi-tier tests

Simulate local cache, Redis, and a gateway/CDN stub:
- Invalidating a product clears or updates all locale/currency variants properly.
- Updates are not masked past limits by an outer layer with lingering TTLs.
- Instances receiving invalidations asynchronously still converge.
- Sessions and tenants stay completely isolated.
- Layer outages trigger fail-open or fail-closed strictly per operation policy.

### 28.4. Load and fault tests

- Concurrent misses on a single hot key.
- Redis delays/timeouts with a connection-capped database.
- Multi-minute broker outage followed by recovery and event replay.
- Thousands of keys expiring together to verify TTL jitter and prewarming.
- Source returning 404, 500, or timeouts to confirm negative-cache discrimination.
- OOM evictions without cascading past DB capacity.

Record request rates, hits/misses, source QPS, p95 latency, stale served counts, and final source state per test. Load tests do not need production if isolated staging environments reflect production topology without real side effects.

## 29. Step-by-step TTL and invalidation design workflow

**Step 1 — Inventory cacheable data.** For each key/operation, identify owner, update frequency, payload size, hotness, and consumers.

**Step 2 — Write freshness contracts.** Define max staleness, read-your-writes requirements, source-outage decisions, no-stale operations, and degraded signaling.

**Step 3 — Choose topology.** L1/L2/CDN, read/write paths, key namespaces, tenant isolation, and multi-region sync.

**Step 4 — Pick strategies.** Cache-aside, event invalidation/outbox, versioned keys/CAS for impactful races, soft/hard TTLs, negative caching, and single-flight.

**Step 5 — Set bounds and failure policies.** Base TTLs from mutation rate, miss cost, and SLOs; independent hard age; TTL jitter; `stale-if-error` rules; origin connection budgets.

**Step 6 — Instrument observability.** Hits/misses, source QPS, stale age, invalidation lag, consumer lag, rejected old versions, cache outages, and business correctness.

**Step 7 — Test concurrency.** Fetch/write/invalidation races, duplicate/out-of-order events, broker drops, cross-tier expiry, failovers, and source recovery.

**Step 8 — Controlled rollout.** Enable on a slice of traffic, watch SLOs and real staleness, tune TTLs from data, and keep rollback or cache-bypass switches ready if bad data is suspected.

**Step 9 — Maintain.** Whenever new fields, consumers, or key variants appear, update invalidation dependencies; audit sensitive data rules and retention.

## 30. End-to-end example: catalog, pricing, and inventory

An e-commerce platform has:
- **`catalog-service`** owning product descriptions and metadata.
- **`pricing-service`** owning active price lists.
- **`inventory-service`** owning stock and reservations.
- **`checkout-service`** orchestrating order creation, price checks, and stock holds.

### 30.1. Product detail page

Catalog details are read-heavy and rarely updated:
- L1 TTL 5 s, L2 soft TTL 30 s, hard age 120 s (illustrative).
- On `ProductUpdated` commit, the outbox emits invalidation events for related keys.
- Readers may serve stale within the refresh window for non-sensitive fields.
- L1 and L2 store `sourceVersion` and `verifiedAt`; copying across tiers never resets verified age.
- UI edits immediately reflect via write response or `minimumVersion` queries.

### 30.2. Displayed prices

`pricing-service` emits `PriceChanged` with version and effective timestamp:
- Product pages can display briefly cached prices with context when needed.
- At checkout, `checkout-service` fetches live prices or validates `priceVersion` with `pricing-service`.
- If price changes after add-to-cart, checkout explains and applies the defined business policy.
- Never treat an HTTP 200 from cache as sufficient to lock the payable amount.

### 30.3. Inventory

`inventory-service` may serve `availableQuantity` via cache for "in stock" display:
- Very short TTL or event-driven updates.
- Displayed numbers may be briefly approximate.
- When ordering, `inventory-service` verifies and reserves consistently to prevent overselling.
- Lagging invalidation might leave "Buy" enabled after stock runs out; the UI must handle reservation failure gracefully.

### 30.4. Change timeline

~~~text
10:00:00  Catalog cache holds product 42 version 17
10:00:01  Admin updates -> DB commits version 18
10:00:01  Outbox records ProductUpdated version 18
10:00:02  Relay publishes; cache consumers receive event
10:00:02  L2 Redis and instance L1 caches invalidate/update version guards
10:00:03  User reads -> fetches version 18 from source and populates cache
~~~

Timings are illustrative. If consumers lag by 30 seconds, readers during that gap may receive v17 if policy allows. Operations requiring v18 pass `minimumVersion=18` or bypass cache. Once hard age expires without a refresh, reads follow the failure policy.

## 31. Practice exercise

Suppose a microservices system has catalog, pricing, and checkout. Currently:
- Redis caches product details with a 15-minute TTL.
- Each replica has an L1 cache with a 5-minute time-to-idle.
- When admins update prices, catalog deletes the Redis key right before the DB transaction commits.
- An event consumer deletes cache keys without storing event versions.
- Checkout charges using prices taken straight from cache.
- When Redis fails, the app serves local cache entries even if hours old.

**Task A — Analyze flaws:** list every path where data can stay stale past bounds, including sliding local TTLs, pre-commit invalidation, out-of-order events, and checkout decisions.

**Task B — Design freshness contracts:** separate policies for descriptions, display prices, final checkout prices, and stock; pick hard ages and outage behavior with business justifications.

**Task C — Redesign write/read paths:** commit DB and outbox together; version events; use version-guarded cache-aside or generational keys; use `minimumVersion` for read-your-writes.

**Task D — Load control:** apply single-flight, jitter, rate limits, and stale-while-revalidate with hard TTLs; walk through 1,000 concurrent misses.

**Task E — Observability:** propose at least 6 metrics including stale served counts, invalidation lag, source QPS, and rejected stale-version writes.

**Task F — Testing:** simulate stale `SELECT` → new commit → invalidation → stale `SET`, duplicate events, and Redis timeouts; state expected observable outcomes.

A solid solution clearly identifies **the source of truth**, **maximum acceptable staleness**, **when live values must be verified**, and **how infinite staleness is prevented during failures**.

## 32. Self-check questions

1. How do TTL, expiration, eviction, and invalidation differ?
2. Why doesn't a 60-second Redis TTL prove all clients see updates within 60 seconds?
3. Under what conditions do soft TTL and hard TTL add value?
4. When is `stale-if-error` appropriate and when must you fail closed?
5. Why can deleting a cache entry after DB commit still let stale data re-enter?
6. Do versioned keys solve staleness if the version pointer itself is cached stale?
7. Why is an outbox needed when emitting invalidation events after writes?
8. How do consumers prevent older-version events from rolling back cache state?
9. When should you delete keys versus bump a namespace generation?
10. Why can raising cache hit rates cause harm if freshness goes unmeasured?
11. Which dimensions belong in multi-tenant cache keys?
12. How can negative caching turn a transient 404 into a lingering error?
13. Does an expired cache entry guarantee immediate physical erasure from memory and backups?
14. What happens when Redis fails and all traffic falls back to the database?
15. Should checkout pull prices/stock from cache or verify the source, and when?
16. Should stale age be measured via remaining TTL or against source version? Why?

## 33. Key takeaways

- **TTL caps entry lifetime**, not a guarantee that every copy becomes fresh right after a write.
- **Invalidation narrows the staleness window**, yet requires handling commit ordering, races, retries, duplicates, and multiple instances.
- **Staleness tolerance is an operation-level business decision**: reference content tolerates staleness while transactions and access control demand stricter guarantees.
- **Soft TTL + hard TTL + stale-while-revalidate** balances latency and availability when anchored to reliable source ages and hard caps.
- **Source versions, `minimumVersion`, CAS, or fencing** stop stale resurrection after invalidation and support read-your-writes.
- **Transactional outboxes** make change notifications reliable without turning DB + cache into an atomic distributed transaction.
- **Multi-tier caches, sliding TTLs, and event lag** complicate freshness guarantees far beyond a single Redis key.
- **Hit rate never replaces correctness**; measure data age, invalidation lag, source versions, stale rates, and business outcomes.
- Good designs explicitly define when to **serve stale**, when to **bypass cache**, and when to **fail explicitly rather than make wrong decisions**.
