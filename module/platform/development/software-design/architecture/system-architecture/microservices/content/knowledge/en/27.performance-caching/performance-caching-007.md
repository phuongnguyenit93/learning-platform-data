# Cache Stampede, Refresh Locks, and Preventing Concurrent Reloads

> **Topic:** Software Design / Software Architecture / System Architecture / Microservices  
> **Knowledge area:** Performance & Caching  
> **Objective:** Recognize when multiple requests miss cache and reload the same data concurrently, design per-key single-flight, coordinate refresh locks across replicas, protect databases/APIs with load bounds, and guarantee correct results during TTL expiration, cache failures, or competing refreshes.

## 1. What is a cache stampede?

Caches normally reduce database or downstream calls by serving stored entries. Yet when a heavily accessed cache entry expires, hundreds or thousands of requests can miss simultaneously and **concurrently** execute the exact same reload work.

This phenomenon is called a **cache stampede** (sometimes called a cache dogpile), exhibiting thundering-herd behavior. A single miss is harmless. The trouble is **multiplying reload work for the same key across all callers** instead of loading once and sharing the result.

Suppose Product A is on promotion and receives 5,000 requests/second:

~~~text
                5,000 requests/second
                         |
                         v
                  Cache GET(product:A)
                         |
                        MISS
                         |
           +-------------+-------------+
           |             |             |
           v             v             v
        Request 1     Request 2     Request N
           |             |             |
           +-------------+-------------+
                         |
               Product DB / Catalog API
                         |
        Connections, CPU, I/O, locks increase
                         |
         Latency increases -> more requests wait
                         |
           Timeouts and retries amplify load
~~~

If the database takes 300 ms to query and build the payload, roughly 1,500 new requests for that key can arrive during that window. If every request queries the DB, one TTL expiry sparks thousands of redundant queries. If the DB slows to 2 seconds, piled-up requests grow even larger.

A dangerous feedback loop forms: a slower DB stretches cache refresh time; more callers miss; DB load rises and slows further; client retries compound the load. The outage can spill over to unrelated endpoints sharing the DB, connection pool, or CPU.

**Goal:** When many callers request the same data, allow only a tiny controlled number of origin loads per coordination scope; remaining callers share the result, use permitted stale data, or get rejected cleanly.

## 2. Distinguishing related cache incidents

| Scenario | Defining trait | Example | Primary mitigation |
|---|---|---|---|
| Normal cache miss | Key never cached or expired | First view of a SKU | Load and cache |
| Cache stampede / dogpile | Many callers reload the same key concurrently | Hot SKU TTL just expired | Single-flight, per-key refresh lock |
| Hot-key expiration / breakdown | One ultra-hot key expires | Viral promo price | SWR, refresh-ahead, coalescing |
| Cache avalanche | Many keys expire together or widespread cache loss | Redis restart, synchronized TTLs | TTL jitter, bounded warm-up |
| Cache penetration | Many queries for non-existent keys | Bot scanning fake IDs | Negative caching, validation, rate limits |
| Post-failure stampede | Origin errors make every request retry refreshes | DB 503, continuous misses | Breakers, retry budgets, `stale-if-error` |

Terminology varies in practice. During an incident, what matters is measuring: how many keys are missing, which keys are hot, how many callers are waiting, how many loaders are actually running, and how loaded the origin is.

### 2.1. Common triggers

- Hot key TTL expiration.
- Many keys created with identical fixed TTLs during a warm-up or deployment.
- Cache evictions under memory pressure.
- Redis/Memcached restarts, failovers, or shard loss.
- Key schema/version changes on release causing every request to miss the new key.
- Bulk invalidation after a database table update.
- Cache client networking errors treating cache outages as cache misses.
- Loader timeouts, failures, or failed `SET` writes.
- Unbounded retries stacked across application tiers.
- Single-flight scoped to a single Pod while multiple Pods miss simultaneously.

**Never treat a cache miss and an unavailable cache backend as the same state.** An absent entry and a down Redis cluster often require completely different handling.

## 3. Impact on system capacity and latency

Little's Law, in steady state:

\[
L = \lambda W
\]

Where $\lambda$ is average arrival/completion rate, $W$ is average time work stays in the system, and $L$ is average work items present.

For example, 2,000 requests/second waiting to load a key:
- Loader takes 0.1 s: roughly 200 callers waiting at any instant.
- Loader takes 1 s: roughly 2,000 callers waiting.
- If every caller independently hits the DB, connection and query demand surges.
- If only one caller acts as loader, waiting callers may still number in the hundreds, yet the DB sees only one load for that key within the single-flight scope.

This illustrates averages, not p99 guarantees or unstable overload behavior. Always watch queueing, fan-out, retries, and timeouts.

### 3.1. Measuring actual request demand

Separate two quantities:
- **Logical misses:** requests that initially find no valid cached entry.
- **Actual source loads:** actual queries sent to the origin to reload data.

Without stampede protection, actual source loads can approach logical misses as every request reloads independently. With effective single-flight, many logical misses share one actual source load.

Illustrative metric:

~~~text
coalescingFactor =
  eligibleMissRequests / max(actualSourceLoads, 1)
~~~

A high ratio shows effective call coalescing, though it does not guarantee happy users: thousands of requests could still be waiting on one very slow loader. Pair it with latency, stale-served ratio, timeouts, and waiter counts.

## 4. Cache-aside: where stampedes commonly originate

Standard cache-aside flow:

~~~text
GET /products/42
    |
    v
Cache GET
    |
    +-- HIT --> Return
    |
    +-- MISS --> Database SELECT
                     |
                     v
                   Cache SET
                     |
                     v
                   Return
~~~

When 100 requests arrive together, all can execute `GET` before any finishes `SET`. If the loader takes 300 ms, that wide window lets all 100 run `SELECT`.

Safer design:

~~~text
GET /products/42
    |
    v
Cache GET
    |
    +-- HIT --> Return
    |
    +-- MISS --> Join / create in-flight load for key
                         |
                         +-- Winner: load DB, write cache
                         |
                         +-- Followers: await same result
                         |
                         v
                    Return / fallback
~~~

Never lock the entire cache while querying the DB. One slow key must not stall unrelated keys. Locks or futures must be **per key**, backed by a cap on total concurrent loads.

### 4.1. Define keys before optimizing

Key `product:42` is insufficient if payloads depend on tenant, locale, currency, or caller permissions. You may need:

~~~text
catalog:v3:tenant-9:locale-vi:currency-VND:product-42
~~~

Never put secrets, access tokens, or raw PII in keys. Privacy-scoped data may not belong in shared caches at all. **Correctness and data boundaries outrank cache hit rates.**

## 5. Toolkit for curbing stampedes

| Mechanism | Purpose | What it leaves unsolved |
|---|---|---|
| TTL jitter | Stop many keys expiring together | A single hot key still expires |
| In-process single-flight | Coalesce same-key callers into one loader | Peer Pods still run their own loaders |
| Distributed refresh lock | Coordinate Pods refreshing the same key | Lock expiry, split owners, stale writes |
| Soft TTL + stale-while-revalidate | Serve stale during background refresh | Valid only where staleness is permitted |
| Refresh-ahead | Reload ahead of expiry | Background compute cost, scheduling |
| Bounded loader executor | Cap concurrent origin loads | May need to queue or reject requests |
| Rate limits / backpressure | Shield DB/API beyond capacity | Does not create new capacity |
| Negative caching | Curb repeated queries for absent keys | Newly created records may be temporarily hidden |
| Circuit breakers & retry budgets | Stop piling load onto failing downstreams | Needs contract-compliant fallbacks |
| Controlled prewarming | Avoid cold misses on critical hot keys | Uses cache space and origin capacity |
| Versioned writes / fencing | Stop stale loaders overwriting fresh cache | Requires atomic/reliable write checks |

Strong designs layer **multiple defenses** rather than relying on one silver bullet. TTL jitter stops avalanches, single-flight deduplicates per-key loads, and global admission control shields the DB when thousands of distinct keys miss together.

## 6. TTL jitter and synchronized expiration

Suppose a service prewarms 50,000 keys in 5 seconds post-deploy, all with a 600-second TTL. Ten minutes later, all 50,000 can expire simultaneously, spiking database load.

TTL jitter spreads expirations:

~~~text
baseTTL  = 600 seconds
jitter   = random(-60, +60) seconds
actualTTL = baseTTL + jitter
~~~

You can choose negative-only jitter so entries never outlive maximum allowed staleness. Base the distribution and window on SLOs, memory, traffic patterns, and data volatility.

**Limitation:** hot key X has only one entry. Whether its randomized TTL is 553 or 642 seconds, it still expires at a single instant. Thousands of concurrent misses on key X require single-flight or stale serving, not jitter alone.

### 6.1. Choosing TTL by data type

| Data | Freshness contract | Candidate policy |
|---|---|---|
| Product descriptions / images | Few minutes stale allowed | Soft/hard TTL, SWR |
| Recommendations | May be stale or empty | Refresh-ahead, `stale-if-error` |
| Display pricing | Depends on campaigns and effective times | Event invalidation, versioning, fitting TTL |
| Stock at order confirmation | Must verify/reserve at transactional store | Cache for display, verify on write |
| Revoked access permissions | Strict security requirements | Never serve stale past policy |
| Final payment status | Never fake confirmation | Query authoritative or verified state |

No default TTL fits all data. Setting TTLs is a correctness, performance, and cost decision.

## 7. In-process single-flight

**Single-flight** makes concurrent callers for the same key wait on **one active load**, typically via a `key -> Future/Promise` map.

~~~text
Request A(keyX) ──┐
Request B(keyX) ──┤
Request C(keyX) ──┼─> inFlight[keyX] ─> ONE source load
Request D(keyX) ──┤                      |
Request E(keyX) ──┘                      v
                                  Cache updated
                                       |
                                Shared result
~~~

Another key Y can load concurrently. Ensure:
1. The winner is elected atomically.
2. Followers never query the DB themselves.
3. The future completes exactly once.
4. The map entry is removed on both success and failure.
5. The cache is populated in proper order before releasing new requests.
6. One waiter canceling does not abort the shared load for other waiters.
7. Timeouts and caps bound total in-flight keys/futures.

### 7.1. Java: single-flight with `ConcurrentHashMap`

JDK example assuming application-provided `Cache` and `Repository` interfaces:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class ProductReader {
    private final ConcurrentHashMap<String, CompletableFuture<Product>>
            inFlight = new ConcurrentHashMap<>();

    private final Cache cache;
    private final Repository repository;
    private final Executor loaderExecutor;

    public ProductReader(
            Cache cache,
            Repository repository,
            Executor loaderExecutor
    ) {
        this.cache = cache;
        this.repository = repository;
        this.loaderExecutor = loaderExecutor;
    }

    public CompletableFuture<Product> get(String key) {
        Product hit = cache.getIfPresent(key);
        if (hit != null) {
            return CompletableFuture.completedFuture(hit);
        }

        CompletableFuture<Product> mine = new CompletableFuture<>();
        CompletableFuture<Product> prior = inFlight.putIfAbsent(key, mine);

        if (prior != null) {
            // Dependent stage avoids handing the root future to callers.
            return prior.thenApply(v -> v);
        }

        try {
            loaderExecutor.execute(() -> {
                try {
                    Product value = repository.load(key);
                    cache.put(key, value);
                    mine.complete(value);
                } catch (Throwable failure) {
                    mine.completeExceptionally(failure);
                } finally {
                    inFlight.remove(key, mine);
                }
            });
        } catch (RejectedExecutionException rejected) {
            inFlight.remove(key, mine);
            mine.completeExceptionally(rejected);
        }

        return mine.thenApply(v -> v);
    }

    public interface Cache {
        Product getIfPresent(String key);
        void put(String key, Product value);
    }

    public interface Repository {
        Product load(String key);
    }

    public record Product(String id, String name) {}
}
~~~

Key details:

- `putIfAbsent` picks the winner before dispatching the loader; only one shared future is registered per key at a time.
- `prior.thenApply` wraps a dependent stage for followers so no single caller can control or cancel the root future.
- Populate cache before completing and removing the entry to minimize gaps that spawn duplicate loaders.
- `remove(key, mine)` removes only the owner's future, preventing deletion of a subsequent unrelated entry.
- `loaderExecutor` must have bounded workers and queues. Single-flight on one key does not protect against thousands of distinct keys missing together.
- Enforce deadlines on both loading and caller waits, and classify errors for retry/fallback handling.
- If `cache.put` fails after a successful DB load, this example fails the future; an alternative returns the loaded data while reporting cache write failure separately, depending on contract.
- Catching `Throwable` prevents hanging futures; production code should distinguish fatal runtime errors and handle logging/exceptions appropriately.
- This snippet omits per-tenant auth, multi-Pod locking, staleness policies, and shutdown hooks—add those as separate layers.

### 7.2. Races to watch out for

**Future completes before cache updates:** incoming requests see a cache miss and launch a second loader. Follow `put → complete → remove` ordering carefully.

**Failed future never removed:** all future callers keep receiving the stale exception. Always remove on failure, or use an explicit short-TTL failure cooldown.

**Waiter cancels the shared future:** exposing the root `Future` lets one caller's cancel break everyone else. Wrap dependent stages or use dedicated wait APIs.

**Coarse locking:** synchronizing on the entire cache lets one slow key block all keys. Coalesce strictly per key.

**Unbounded in-flight map:** floods of random keys can fill maps and executors. Cap total loaders, waiters, and invalid-key request rates.

### 7.3. Caffeine and cache loaders

Libraries like Caffeine offer loading caches and per-key refreshes within a single cache instance—read your exact version's semantics carefully. For example, `refreshAfterWrite` marks entries eligible for refresh on access rather than eagerly polling idle entries on a timer.

Crucially: a Caffeine cache per JVM **never automatically becomes distributed single-flight**. Across 20 Pods with L1 misses, you can still get 20 concurrent origin loads unless L2 or distributed coordination protects the origin.

## 8. Multiple Pods need distributed refresh locks

Shared L2 caches like Redis serve many Pods. When L2 misses a hot key, local single-flight alone does not protect the backend cluster-wide.

~~~text
Pod A          Pod B          Pod C
  |              |              |
  +--------------+--------------+
                 |
             Redis GET(key)
                 |
                MISS
                 |
           Try lock(key)
                 |
       +---------+----------+
       |                    |
      WINNER               LOSERS
       |                    |
     Load DB          Return stale
       |              or bounded wait
     Cache SET               |
       |                 Recheck cache
    Release lock             |
       +--------------------+
                 |
               Return
~~~

Scope locks to **a single cache object**. Never put one global mutex across independent keys.

### 8.1. Acquiring a lease safely vs. bare `SETNX`

Redis example:

~~~text
SET refresh:product:42 <random-owner-token> NX PX 10000
~~~

- `NX`: create only if absent.
- `PX`: 10,000 ms expiry so locks cannot linger forever if the owner crashes.
- Random owner token: identifies which task is authorized to delete the lock.

The 10-second duration is illustrative. Size leases from loader p99, GC/pause spikes, network delays, and recovery targets. Too-short leases expire mid-load; too-long leases stall recovery when owners die.

### 8.2. Releasing must verify owner atomically

Never blindly issue `DEL`:

~~~text
A acquires lease
A pauses past expiry
A's lease expires
B acquires new lease
A wakes up and runs DEL, deleting B's lock
C can now acquire a third lock
~~~

Illustrative compare-and-delete Lua script:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
~~~

This deletes only when the stored owner token matches the caller. Note that this **only protects the unlock operation**; it does not stop expired owner A from writing stale data after B wrote fresh data.

### 8.3. Double-check cache after acquiring the lock

Refresh workflow:

1. `GET key` → `MISS`.
2. Try acquiring lease.
3. Once acquired, `GET key` again.
4. If another worker populated the cache while racing for the lock, return the hit without hitting the DB.
5. If still missing, load from DB within deadline.
6. Write cache with version checks where needed.
7. Release lease via owner-checked delete.
8. Return data or contract-defined fallback/error.

Skipping the second cache check lets queued lock contenders reload the exact same key right after it was just populated.

### 8.4. What should followers do when they lose the lock?

Never busy-poll Redis every 1 ms; thousands of followers will overload Redis instead. Options:
- Return last-known-good stale data if within permitted window.
- Wait with bounded backoff + jitter and recheck cache.
- Use a local future so each Pod runs at most one representative poller/waiter per key.
- Stop waiting once the request deadline expires.
- Return 503/429/fallback per contract when accurate results cannot be served.
- Retry lock acquisition only after lease expiry and if budget/permissions remain.

Even when wake-up notifications exist, always recheck cache and handle dropped, early, or duplicate notifications. Never treat non-durable Pub/Sub as guaranteed delivery.

## 9. Why expired locks can produce stale overwrites

Consider this race:

~~~text
T0: A acquires lease L1 and reads product version=10
T1: A hits a GC pause or very slow loader
T2: L1 expires
T3: B acquires lease L2
T4: B reads product version=11
T5: B writes cache SET version=11
T6: A wakes up and writes cache SET version=10
~~~

Even with a valid lock on B, A's delayed write overwrites newer data. Owner-checked unlock does not prevent stale cache writes.

### 9.1. Version-aware conditional cache writes

Store payloads alongside their source version:

~~~json
{
  "sourceVersion": 11,
  "data": {
    "productId": "42",
    "displayName": "Product 42"
  }
}
~~~

On write, accept the new value only if `sourceVersion` is not lower than the stored version. Comparison and write must run atomically inside the cache backend or storage engine. Splitting `GET version` and `SET payload` into two non-atomic calls leaves the race open.

Versions must provide reliable ordering within the aggregate/stream. Wall-clock timestamps from multiple skew-prone machines are not guaranteed monotonic.

### 9.2. Fencing tokens

Alternatively, issue a monotonically increasing fencing token on each lease grant:

~~~text
A obtains fence = 101
B obtains fence = 102

Storage accepts write from B (102)
Storage rejects delayed write from A (101)
~~~

**Mandatory requirement:** the target receiving side effects must **atomically** validate and persist the highest token. Generating tokens only for logging or sending them when storage ignores them provides zero protection. Also assess the token generator and coordinator's failover semantics.

Never treat a Redis lease as an exactly-once guarantee for critical side effects like payments. Those operations need idempotency, transactions, reconciliation, and dedicated state machines.

## 10. Soft TTL, hard TTL, and stale-while-revalidate

Certain data—recommendations, avatars, product descriptions—tolerates brief staleness. Instead of deleting entries right when soft TTL expires, retain old copies to return immediately while refreshing asynchronously.

- **Soft TTL / `refreshAt`:** when background refresh should begin.
- **Hard TTL / `expiresAt`:** past this point, never return stale data unless an explicit `stale-if-error` policy allows it.

~~~text
T0: Entry written
  |
  v
FRESH window
  |  requests return cached value
  v
Soft TTL reached
  |  return stale-but-allowed
  |  trigger ONE background refresh
  v
Hard TTL reached
  |  old data no longer valid
  |  bounded load / reject / explicit fallback
  v
EXPIRED
~~~

Illustrative example:
- 0–60 seconds: fresh.
- 60–180 seconds: serve stale while refreshing asynchronously.
- After 180 seconds: stop serving stale under normal contracts.

These numbers do not fit all data. Recently revoked permissions must never get a 2-minute stale grace window just to boost hit rates.

### 10.1. SWR still requires single-flight

If every request arriving past soft TTL spawns its own refresh task, SWR turns a synchronous stampede into a **background refresh stampede**. Enforce per-key refresh ownership, bounded executors, and error cooldowns/backoff.

### 10.2. Entry state machine

~~~text
MISSING
  |
  | successful load
  v
FRESH
  |
  | soft expiry
  v
STALE_REFRESHABLE
  |
  +--> acquire refresh ownership
  |         |
  |         v
  |      REFRESHING
  |         | success
  |         v
  |        FRESH
  |
  +--> refresh failed -> cooldown + stale if allowed
  |
  | hard expiry
  v
EXPIRED / NOT_SERVABLE
~~~

Never let repeated refresh failures keep a stale entry alive past a hard freshness limit.

### 10.3. `Stale-if-error` vs. SWR

- **Stale-while-revalidate:** intentionally serves slightly stale data while fetching fresh data in the background.
- **Stale-if-error:** serves last-known-good temporarily when fresh loading fails, within an explicit window.
- **Hard correctness limit:** cutoff forcing rejection or authoritative reads regardless of hit rate.

Monitor stale age and stale-served ratio so HTTP 200 responses never silently mask a failing database.

## 11. Refresh-ahead and prewarming

**Refresh-ahead** reloads entries before hard TTL expires, ideal for predictable hot keys such as upcoming flash-sale SKUs or continuously read catalogs.

Approaches:
1. Periodic scheduler refreshing top hot keys with jitter.
2. Triggering refresh on access when an entry nears soft TTL.
3. Source change events driving proactive refresh or invalidation.
4. Prewarming expected campaign keys before traffic hits.
5. Concurrency- and rate-bounded background queues.

Refresh-ahead **is not free**. If every Pod refreshes 1,000 hot keys per minute independently, origin load multiplies by replica count. Use shared ownership or distributed refresh leases, and cap refresh budgets so background refreshes never starve live transactions.

### 11.1. Avoiding synchronized full warm-ups

After a cluster restart, never have hundreds of Pods simultaneously read millions of keys from the DB. Chunk batches, jitter start times, cap concurrent loaders, prioritize hot keys, and measure impact. Warming hundreds of thousands of cold keys wastes memory too.

### 11.2. Event invalidation requires version safety

Suppose loader A reads version 10, the source commits version 11 and emits invalidation, and then A writes version 10 into the cache. This is a load-vs-invalidation race. Use versioned cache writes, version floors, or versioned keys whenever consistency requires. Transactional outboxes help deliver DB updates reliably into the invalidation pipeline.

## 12. Negative caching to block missing-key floods

Non-existent keys get queried repeatedly: dead links, bots scanning IDs, broken references. If every miss hits the DB, the system suffers cache penetration.

**Negative caching** stores verified non-existence with a short TTL:

~~~text
key = product:9999999
value = NOT_FOUND
negativeTTL = 15 seconds  # illustrative example
~~~

Rules:
- Negative-cache only genuine `NOT_FOUND` responses from the authoritative source.
- Never turn timeouts, 500s, or connection errors into `NOT_FOUND`.
- Respect tenant/authorization boundaries; never use negative caching to leak record existence to unauthorized callers.
- Keep TTLs short and invalidate when records can be newly created.
- Bound negative entry counts so attackers cannot fill cache memory with random keys.
- Pair with input validation and rate limiting because every unique random key still triggers an initial lookup.

Single-flight coalesces identical keys; when attackers spray millions of distinct random keys, global load budgets protect the origin.

## 13. Capping total loader load: per-key single-flight is not enough

If Redis restarts and 20,000 distinct keys miss at once, one loader per key still means 20,000 loaders. The database can overload even with single-flight working per key.

Add an admission-control layer:

~~~text
Cache Miss
    |
    v
Per-key single-flight / refresh ownership
    |
    v
Global loader semaphore / rate limiter
    |
    +-- permit -> DB/API load with deadline
    |
    +-- no permit
           |
           +--> serve stale if allowed
           +--> bounded wait
           +--> reject / degrade according to contract
~~~

### 13.1. Concurrency limit vs. rate limit

- Concurrency limit: max active loaders running simultaneously.
- Rate limit: max loader starts per second.
- Bounded queue: max waiting callers/tasks.
- Backpressure: signaling or throttling upstream so work does not exceed capacity.

A 100 loads/s rate limiter can still pile up 1,000 in-flight loaders if each load takes 10 seconds. A 100-slot semaphore can sustain thousands of loads/s when each load is fast. Choose limits reflecting real DB or API provider bounds.

### 13.2. Cluster-wide vs. per-Pod limits

Suppose the DB supports 80 concurrent cache-miss loads system-wide. Across 20 Pods, giving each Pod 80 slots yields 1,600—20× over budget. Allocate 4 slots/Pod when replica counts are stable, or use a coordinated global limiter when HPA and traffic skew vary.

Remember the DB also serves:
- Business write transactions.
- Background consumers.
- Batch/reporting jobs.
- Queries from other services.
- Migrations, backups, and operational access.

Bulkheads only work if real capacity is respected at the origin or via coordinated budgets.

### 13.3. Request deadlines and bounded waiting

Suppose a user has a 900 ms deadline, the loader takes 500 ms, and 400 ms already elapsed before reaching cache. Queueing 300 ms before starting the loader makes missing the deadline almost certain. Check remaining deadlines, origin timeouts, response costs, and fallback policies.

Never let a cache miss hold a worker or connection past the caller's deadline merely because a shared future is running. Individual waiters can time out while the loader finishes for remaining waiters, depending on policy.

## 14. Multi-tier L1/L2 caches and coordination boundaries

A layered architecture:

~~~text
Request
  |
  v
L1 Caffeine / local cache
  |
  +-- hit -> return
  |
  v
L2 Redis shared cache
  |
  +-- hit -> fill L1 -> return
  |
  v
Local single-flight
  |
  v
Distributed per-key refresh ownership
  |
  v
Global backend load budget
  |
  v
Source DB / API
~~~

L1 cuts network latency, L2 shares cache across Pods, local single-flight coalesces within a Pod, distributed coordination stops multiple Pods loading the same key, and global limiters prevent distinct-key storms from overloading the origin.

### 14.1. Cache consistency between L1 and L2

If L2 holds a newer version while one Pod's L1 retains an older copy, users can still see stale values. Design with:
- Short L1 TTLs matched to freshness contracts.
- Invalidation messages carrying source versions.
- Key versioning or version-aware replacement.
- Periodic reconciliation if notifications can drop.
- Strict authoritative verification on critical business actions.

Never treat standard Redis Pub/Sub as a durable log. Where dropped notifications carry heavy impact, add reliable delivery and recovery.

### 14.2. Preventing cross-tenant cache pollution

Include every payload-affecting dimension in cache keys: tenant, locale, customer tier, currency, API version, or access scope where needed. Never share a generic key for private data, and never embed raw tokens or passwords in keys. If data depends on per-user permissions, evaluate whether shared-tier caching is safe at all.

## 15. Races between updates and refreshes

A classic dangerous sequence:

~~~text
T0: Loader A starts reading product version 10
T1: Admin updates product to version 11
T2: Cache invalidation event is sent
T3: Redis key is deleted
T4: Loader A finishes and SETS version 10 with a fresh TTL
~~~

After `T4`, the cache holds stale data despite invalidation having run. Unconditional `DEL` on writes paired with unconditional `SET` on loads can keep stale entries alive for a full new TTL.

Ways to mitigate this race:
- Embed `sourceVersion`/`rowVersion` in cached payloads.
- Write cache entries via atomic compare-and-set rejecting version regressions.
- Maintain a per-aggregate version watermark or invalidation floor.
- Use immutable/versioned cache keys and switch pointers atomically.
- For highly sensitive data, read the authoritative source on writes or forbid stale reads.
- Combine outboxes and reconciliation to catch missed events.

**A Redis lock never gives exactly-once guarantees.** Data versions and state transitions must be validated at the authoritative store when business rules require it.

## 16. Timeouts, retries, and circuit breakers on the refresh path

When a loader fails, immediate retries by every caller amplify load:

~~~text
One request: initial attempt + 2 retries = 3 loads
1,000 logical misses/s -> up to 3,000 load attempts/s
~~~

If Gateway, service, and HTTP client each retry independently, attempts multiply across tiers. For cache misses, retries should:
- Apply only to eligible transient failures.
- Enforce max attempts and overall deadlines.
- Use exponential backoff with jitter.
- Honor downstream `Retry-After` and quotas.
- Stop once the remaining deadline can no longer succeed.
- Never let every follower retry while the winner is still active.
- Use circuit breakers/cooldowns when the origin is failing.
- Preserve idempotency for operations with side effects.

Never cache a timeout as "product not found"; those are distinct states. On loader failure, serve permitted stale copies or return an explicit error.

### 16.1. Circuit breakers do not replace semaphores

A circuit breaker trips after failures/slow calls cross thresholds. While the breaker remains `CLOSED`, a sudden surge of misses can still exhaust connection pools before the breaker opens. Keep concurrency limits, bounded queues, timeouts, and rate budgets active alongside breakers.

### 16.2. When the lock/cache service fails

If Redis becomes unreachable:
- Data potentially cached stale in L1: evaluate serving within bounds.
- Sources needing strict correctness: fail safe or query the origin within a hard budget.
- Never fail open letting unlimited requests hit the DB.
- Emit metrics for cache backend unavailability, fallback path usage, and actual source loads.
- When Redis recovers, avoid refilling all keys in a single second.

## 17. Observability: detecting stampedes and proving protection works

| Metric | Type | Meaning |
|---|---|---|
| `cache_lookup_total{result}` | Counter | Hit/miss/stale/error |
| `cache_miss_requests_total` | Counter | Callers initially seeing a miss |
| `cache_source_load_total{outcome}` | Counter | Loaders actually querying the origin |
| `cache_source_load_seconds` | Histogram | p50/p95/p99 loader duration |
| `cache_inflight_loader` | Gauge | Currently executing loaders |
| `cache_waiter_count` | Gauge | Callers waiting on shared results |
| `cache_lock_attempt_total{result}` | Counter | Lease acquired/contended/failed |
| `cache_lock_wait_seconds` | Histogram | Time waiting on locks/results |
| `cache_lease_expired_total` | Counter | Leases expiring before loader completion |
| `cache_refresh_total{result}` | Counter | Refresh success/failure/timeout |
| `cache_stale_served_total` | Counter | Requests served stale entries |
| `cache_data_age_seconds` | Histogram | Age of served cached data |
| `cache_loader_rejected_total` | Counter | Loaders blocked by admission control |
| `cache_backend_error_total` | Counter | Redis/cache errors |
| `cache_eviction_total` | Counter | Evictions by reason |
| `cache_invalidation_total` | Counter | Invalidation events processed |
| `db_cache_reload_queries_total` | Counter | DB queries driven by misses/refreshes |

Never put raw cache keys, product IDs, user IDs, saga IDs, or tokens into metric labels due to high cardinality and sensitivity. Use `cache_name`, `endpoint`, `key_class`, `environment`, `tier`, and `outcome`. To inspect specific hot keys, use sampled logs or access-controlled top-K trackers.

### 17.1. Correlating cache and backend signals

Typical signature:

~~~text
cache hit rate ↓
logical misses ↑
actual source loads ↑
DB active connections / QPS ↑
DB p99 ↑
waiters / timeouts ↑
client retries ↑
API p99 / 5xx ↑
~~~

If logical misses spike while actual loads climb only slightly, single-flight is likely working. Still check end-to-end p99 and stale rates, as many waiters may be stalling behind a slow loader. If source loads stay flat while stale age climbs steadily, background refreshes may have silently died.

### 17.2. Alert on real impact

- Actual source loads/s approaching budget or DB active connections nearing ceiling.
- Cache miss rate rising alongside DB p99/timeouts.
- Sharp rises in lock contention or lease expirations.
- High stale-served ratio with data age breaching policy.
- Sustained increases in loader rejections.
- Redis errors/evictions spiking alongside cache misses.
- Post-rollout cache key version changes crashing hit rates across all Pods.

Do not alert merely because hit rate dips on rarely accessed keys; tie thresholds to SLOs and dependency saturation.

## 18. Load testing cache stampedes

A thorough test validates loader counts, data correctness, and failure handling.

### 18.1. Single hot key

1. Warm entry X in cache.
2. Have thousands of callers hit X simultaneously right as its TTL expires.
3. Measure cache misses, local coalescing, distributed lock contention, and actual source calls.
4. Check DB p99, connection saturation, and request p99.
5. Compare 1 Pod vs. multiple Pods.
6. Verify responses carry accurate payloads and versions.

Expectation: local single-flight coalesces within each process; distributed coordination caps cross-Pod duplicates within lease windows; version/fencing guards block stale writes if an owner overruns its lease.

### 18.2. Mass simultaneous key expiration

Populate many keys with identical TTLs, then compare:
- Without jitter.
- With jitter.
- Jitter + single-flight.
- Jitter + global limiter.
- Refresh-ahead and SWR.

Measure peak concurrent loaders, backend QPS, latency, rejected requests, and stale age. A clean run on a warm cache never proves cold-start safety.

### 18.3. Failure scenarios to test

| Fault injection | Signal | Expected behavior |
|---|---|---|
| Loader 10× slower | Waiters, p99 rise | No unbounded loader creation |
| DB returns 503 | Refresh failures rise | Breaker/backoff active, no retry storm |
| Lease holder dies | Lock held until expiry | Other workers recover cleanly |
| Holder pauses past lease | New owner takes over | Version/fencing blocks stale overwrite |
| Redis outage | Cache errors rise | No unbounded fail-open DB flooding |
| Cache `SET` fails | Load succeeds, cache write errors | Response/fallback per policy |
| Flood of missing keys | Negative cache / rate limits engage | DB shielded from flood |
| 20,000 keys miss at once | Global limiter engages | DB stays within budget |
| Source updates mid-refresh | Version conflict | Cache never regresses versions when policy forbids |
| Rollout alters key schema | Hit rate drops | Warmup/rollout avoids avalanche |
| Mass cache evictions | Miss burst | Capacity and admission control shield origin |

Run all load tests in controlled/authorized environments; never trigger real payments or external third-party side effects.

## 19. Runbook when cache misses bottleneck the database

**Step 1 — Protect the dependency:** inspect DB CPU, I/O, locks, active connections, and p99. Lower loader concurrency/rate budgets, pause low-priority prewarms/reporting, and stop blind retries.

**Step 2 — Classify the incident:** one hot key expired, synchronized multi-key TTLs, Redis outage, evictions, key version change, or refresh failures? Inspect logical misses, actual loaders, and lock contention.

**Step 3 — Isolate scope:** affected endpoints, cache namespaces, tenants/cohorts, release/config revisions, regions, and Pods.

**Step 4 — Recover per contract:** where staleness is permitted, serve bounded last-known-good. Where freshness is mandatory, bound loads or return explicit errors. Warm keys incrementally—never flush the entire cache as a knee-jerk reaction.

**Step 5 — Fix the root cause:** add missing single-flight; tune TTL jitter, distributed lock expirations, versioned writes, executor bounds, retry budgets, or slow SQL queries.

**Step 6 — Verify recovery:** actual source loads drop, cache hits recover, DB p99 and active connections return to safe margins, stale age stays within policy, no stale overwrites occur, and critical requests meet SLOs.

Never set "very long TTLs" to paper over consistency bugs; if prices, stock, or permissions change, long TTLs create far worse business failures.

## 20. Flash-sale architecture example

Suppose:
- 25 API Pods.
- 12,000 req/s hitting product detail pages.
- ~300 ultra-hot SKUs.
- DB budget allows only 500 queries/s for cache refreshes at peak.
- Descriptions and images tolerate 2 minutes of staleness; checkout verifies prices transactionally.
- L1 in-process cache + L2 shared Redis.

Design elements:
1. Separate slowly changing descriptions from fast-changing stock/price keys.
2. Short jittered L1 TTLs to reduce Redis read load.
3. L2 entries carrying soft/hard freshness timestamps and `sourceVersion`.
4. Per-key local single-flight inside every Pod.
5. Shared per-key Redis refresh leases with safe compare-and-delete.
6. Version-aware cache writes blocking older-version overwrites.
7. Global loader concurrency/rate cap sized from the 500 DB queries/s budget and per-load query count.
8. Bounded, jittered refresh-ahead for the hot SKU set.
9. Stale-while-revalidate for descriptions and recommendations, never using stale stock to commit orders.
10. Bounded negative caching for confirmed non-existent SKUs.
11. Observability across source loads, waiters, stale age, cache errors, and completed orders.

### 20.1. Budget math

If loading one Product Detail runs 2 DB queries, a 500 queries/s budget allows roughly 250 loads/s assuming uniform query cost. That does not mean 250 **concurrent** loaders; allowed concurrency also depends on query duration and DB saturation.

With only local single-flight across 25 Pods, each hot key can still trigger 25 concurrent loaders. If 300 hot keys miss together, potential loaders multiply sharply. Distributed coordination and global limits work together to cap that surge. Also check whether 250 loads/s suffices to meet freshness SLOs across hot keys; if not, cut origin query cost via better data models, indexes, event updates, or higher origin capacity.

### 20.2. Caches optimize reads; the source guarantees correctness

An API can temporarily show stale display prices if policy allows, yet checkout must confirm final prices and communicate changes clearly. Inventory reservations must prevent overselling at the source of truth. Never use caching as a substitute for transactions or authorization.

## 21. Common misconceptions

**"Raising TTL eliminates stampedes."** Longer TTLs reduce frequency, yet a hot key still eventually expires—while wider staleness risks bad data.

**"Jitter solves everything."** Jitter staggers when distinct keys expire; it does nothing for thousands of concurrent requests hitting one expired hot key.

**"Redis automatically coalesces cache misses."** Redis shares stored values, not origin loads across Pods. Pods still see `MISS` together.

**"Java `synchronized` locks the cluster."** It locks only within one JVM. Multi-Pod coordination requires shared state.

**"`SETNX` gives a strict mutex."** Leases can expire while an owner is still running; pair with version/fencing checks against stale writes and token-checked releases.

**"A plain `DEL` safely unlocks."** An expired old owner can delete the next owner's valid lock.

**"Distributed locks prevent backend overload."** Distinct keys still create distinct lock winners; global loader limits are needed to stay inside DB budgets.

**"Serving stale means we don't need error observability."** Returning HTTP 200 with hours-old data misleads users while dashboards stay green.

**"Every failure should be negative-cached."** Timeouts are not `NOT_FOUND`; authorization failures are not missing products.

**"Every follower should retry immediately to cut latency."** That triggers retry storms and slows DB recovery.

**"Simpler cache keys are always better."** Omitting tenant, currency, locale, or access scope returns wrong data or leaks information.

**"Flushing Redis is the fastest fix."** Flushing in peak hours can trigger a severe cache avalanche.

**"Any waiter can cancel a shared future."** One caller cancelling must never abort computations serving other callers.

**"If reads are right, writes take care of themselves."** Refresh-vs-invalidation races can still overwrite newer versions with old data.

## 22. Case study exercise

A NewsFeed system runs 16 API Pods, each with Caffeine L1 and Redis L2. The featured feed receives 4,000 req/s. Redis entries expire after 60 s. Building the feed takes the DB 500 ms. Each Pod uses per-key `synchronized` blocks. When Redis restarts, API p99 jumps from 90 ms to 6 s and the DB connection pool exhausts.

**Questions:**

1. Why can't per-Pod `synchronized` enforce a single cluster-wide origin load?
2. On a single-key miss storm, how many concurrent loaders can run across 16 traffic-receiving Pods?
3. Why do 16 loaders/key still cause an outage when thousands of keys miss together?
4. If the feed permits up to 120 s of staleness, how would you set soft TTL and hard TTL?
5. When a lease holder pauses past TTL and a new owner writes a newer version, how do you block stale overwrites?
6. Which metrics distinguish logical misses from actual source loads?
7. If the DB returns 503, why shouldn't all 4,000 callers retry?
8. If L2 disconnects, how should fallback protect the DB from crossing its cap?
9. Does negative caching help invalid feed key queries, and under what conditions?
10. When the source feed mutates, how do you stop an in-flight refresh from overwriting a newer invalidation?

**Solution direction:** local single-flight caps loaders at 1/key/Pod, meaning 16 Pods can still launch 16 loaders. Add shared refresh ownership, version-aware writes, soft/hard TTLs, and permitted stale responses to cut latency. Add a global loader limiter to shield the DB across distinct keys. On origin faults, apply backoff, circuit breakers, and retry budgets; never treat 503 as "not found." Verify using cache miss, source load, lock contention, stale age, DB p99, and caller wait metrics.

## 23. Implementation checklist

1. **Classify data:** is staleness allowed, and what is the hard freshness limit?
2. **Design keys:** isolate tenant, locale, currency, version, and permissions properly?
3. **Measure load:** requests/key, hot-key skew, loader p95/p99, backend QPS/connection budgets.
4. **TTLs:** base TTL, jitter, soft/hard TTLs, and invalidation rules.
5. **Local single-flight:** per-key map/future, success/error/cancel lifecycle, bounded memory.
6. **Cross-Pod coordination:** per-key lease, owner token, timeouts, safe atomic release.
7. **Prevent stale writes:** version-aware atomic writes or target-side fencing.
8. **Double-check:** recheck cache after acquiring lock before querying the source.
9. **Follower policy:** stale serving, bounded waits, jitter, fail-fast per contract.
10. **Global budget:** concurrency limit, rate limit, bounded queues, backpressure.
11. **Refresh policy:** refresh-ahead/SWR without spawning one refresh task per request.
12. **Negative caching:** strictly for verified non-existence with short TTLs and size caps.
13. **Retries:** budgets, deadlines, backoff + jitter, circuit breakers, no multi-tier retry stacking.
14. **Consistency:** source versions, invalidation races, L1/L2 divergence, transactional outbox where needed.
15. **Failure modes:** Redis outage, DB 503, lease expiry, cache write failure, process crashes.
16. **Security:** zero cross-tenant/user mixing, no secrets cached, no stale revoked permissions.
17. **Observability:** logical misses, actual loaders, waiters, stale age, lock contention, errors, DB saturation.
18. **Load testing:** hot keys, mass-key avalanches, multi-Pod runs, crashed holders, slow loaders, Redis failovers.
19. **Runbook:** load shedding, controlled warm-up/rollback, post-incident data reconciliation.
20. **Periodic review:** tune cache size, TTLs, lock leases, hot keys, p99, and global headroom against real traffic.

## 24. Core Takeaways

- **Cache stampede is when many callers simultaneously reload data on a cache miss**, driving a sharp surge in DB/API pressure that can trigger cascading failures.
- **TTL jitter** spreads out expiring keys; **single-flight** coalesces concurrent callers for the same key; **distributed refresh coordination** eliminates duplicate loaders across Pods; and **global admission control** protects against many distinct keys missing at once.
- **A lease does not grant unbounded write authority:** a previous holder can keep running after its lease expires. Check ownership upon release and validate versions/fencing tokens on write whenever freshness matters.
- **SWR and refresh-ahead** keep callers from blocking on every reload, but stale responses must remain strictly within acceptable business bounds.
- **Negative caching, timeouts, retry budgets, circuit breakers, bounded queues, and backpressure** provide defense in depth for missing keys, origin outages, and cache failures.
- **A high cache hit rate alone does not prove system health.** Measure actual loader calls, waiters, stale age, DB saturation, latency, and result correctness.
- **The design must withstand cold starts, hot keys, Redis restarts, lock expirations, and source updates racing with refreshes**, while safeguarding the source of truth and data access boundaries.
