# Identifying Limits from Databases and Dependent Services

> **Context:** Software Design / Software Architecture / System Architecture / Microservices  
> **Knowledge Area:** Scalability  
> **Objective:** Learn how to determine a system's true capacity ceiling when a database, cache, message broker, internal API, or third-party service becomes the bottleneck; translate technical limits into load budgets, protective designs, and verifiable scaling plans.

## 1. Scaling the Application Does Not Mean the Whole System Scales

Suppose an order API runs on 4 replicas. As load grows, the operations team scales it up to 12 replicas. CPU per replica drops, yet the API's p99 latency increases, and both DB timeouts and 429s from the payment gateway climb. This happens because the new replicas push more requests onto resources that **did not scale proportionally**: the primary database, connection pools, a hot table/row, or Payment API quotas.

~~~text
                        Load Balancer
                             |
           +-----------------+-----------------+
           |                 |                 |
        Order A           Order B           Order C      ... N replicas
           |                 |                 |
           +-----------------+-----------------+
                             |
                  +----------+----------+
                  |                     |
                  v                     v
            Primary Database       Payment Provider
            - CPU / IOPS           - Rate limit
            - Connections          - Concurrency limit
            - Locks                - Latency / downtime
            - Replication          - Quota / cost
~~~

One tier can **scale out** easily, yet end-to-end performance remains bounded by shared dependencies. If replica counts rise while total throughput stays nearly flat, locate the bottleneck before scaling further.

**Core principle:** the useful serving capacity of a request path is limited by the required resource that hits its threshold first, not by total pods or total vCPUs. Measure the request path and the actual load reaching each dependency.

## 2. Foundational Concepts

| Concept | Meaning | Example |
|---|---|---|
| Throughput | Work completed per unit time | 700 orders/s, 1,500 queries/s |
| Latency | Time to complete an operation/request | p95 = 280 ms; p99 = 1.2 s |
| Capacity | Load sustainable under specific conditions and SLOs | 500 requests/s below target p99 |
| Saturation | Degree to which a resource is full or queued | DB connections used/limit |
| Bottleneck | Component limiting a flow's throughput or SLO | DB writer CPU or Payment quota |
| Contention | Multiple tasks competing for the same resource | Row locks, hot partitions |
| Queueing | Work waiting when processing cannot keep up with arrival | Connection pool wait |
| Fan-out | One request spawning multiple downstream calls | 1 request → 6 DB queries |
| Headroom | Spare capacity to absorb bursts, failures, and rollouts | Keeping normal load below measured capacity |
| Load shedding | Rejecting part of load early to keep the system alive | Returning 429/503 over capacity |
| Dependency budget | Limit allocated to each service or resource | 60 Payment calls/s for Order |
| Scaling ceiling | Point where adding resources to the current tier stops improving results | Adding pods increases DB lock waits |

**Any capacity number is conditional.** Saying "the DB handles 10,000 QPS" is incomplete: reads vs. writes, data size, cache hit rate, isolation level, connection count, lock distribution, target p99, network zone, and error rate all affect the conclusion.

Capacity is not simply the highest load before a process crashes. If the system still returns HTTP 200 while p99 is 10x worse than committed, that is not SLO-compliant capacity.

## 3. From User Requests to Pressure on Dependencies

One API request can trigger multiple distinct units of work:

~~~text
GET /orders/123
  -> Auth Service:            1 call
  -> Order DB:                2 queries
  -> Customer DB/API:         1 call
  -> Cache:                   1 lookup

POST /orders
  -> Inventory Service:       1 call
  -> Payment Provider:        1 call
  -> Order DB:                3 statements + 1 commit
  -> Event Outbox:            1 row write in transaction
~~~

If 1,000 requests/s each call the DB 4 times on average, potential load is already 4,000 queries/s, excluding retries, background jobs, read replicas, and N+1 queries. Yet you cannot infer capacity from query count alone: a 2 ms cached query and a 2-second full-table scan impose vastly different CPU/I/O demands.

### 3.1. Mapping the Dependency Graph per Business Flow

For each critical endpoint, record:

1. Which components are **mandatory** for a correct outcome?
2. Which components are **optional** or can run asynchronously?
3. How many calls does each request make to each dependency at p50/p95/p99? Are there data-dependent N+1 or fan-out patterns?
4. Are calls executed **sequentially**, **in parallel**, or inside a long transaction?
5. What resources does each call consume: CPU, I/O, connections, threads, locks, quotas?
6. Which layers have retries, timeouts, circuit breakers, and fallbacks?
7. Do other workloads share the dependency: reporting, batch, migrations, consumers, analytics?
8. If the dependency slows or fails, how long will the request wait and what resources will it hold?

A non-critical dependency called synchronously on the hot path can inadvertently become a hard constraint. Consider removing it from the critical path, caching it, or degrading gracefully.

### 3.2. Calculating Pressure from Fan-Out

For request flow type $i$ with arrival rate $\lambda_i$ requests/s and average calls to dependency $d$ equal to $a_{i,d}$:

\[
Q_d \approx \sum_i \lambda_i a_{i,d}
\]

This is expected call volume **before accounting for retries or background traffic**. For flows with retries, multiply by the average attempts per originating request.

For example, 400 GET/s × 2 queries + 100 POST/s × 5 statements = 1,300 DB operations/s, excluding consumers and reporting. If each GET issues extra queries per returned item, $a_{i,d}$ is not constant; measure its distribution and the maximum supported input size.

### 3.3. Distinguish Peak Load from Averages

A daily average of 100 requests/s says nothing about surviving a 3,000 requests/s sale opening for 2 minutes. Measure:

- 1-minute, 5-minute, and hourly rates; peak concurrent requests.
- Endpoint mix and data sizes per flow.
- Internal requests generated per external request.
- Async work arriving after each burst.
- Peak hours, scheduled batches, backups, index builds, failovers.
- Warm cache state versus cold starts.

When using autoscaling, do not only calculate per-instance load once all replicas are up; also account for the gap between when a burst starts and when new replicas become ready.

## 4. Identifying Bottlenecks from Real Signals

A component becomes a bottleneck when adding load causes **wait latency, saturation, or error rates** to surge while useful throughput grows slowly or plateaus.

### 4.1. CPU, I/O, Memory, and Connections Are Not Equivalent

| Signal | Possible Indication | Further Checks |
|---|---|---|
| High DB CPU | Compute-heavy queries, parsing, sorting, index maintenance | Query plans, workload mix, locks, CPU quota |
| High disk IOPS / latency | Heavy random reads/writes, cache misses, log flushes | Storage throughput, buffer cache, checkpoints |
| DB connections used near limit | Many clients, oversized pools, connection leaks | Active vs. idle, pool waits, transaction duration |
| Rising lock waits / deadlocks | Hot rows, long-held transaction locks | Transaction boundaries, indexes, access ordering |
| Memory/heap or cache pressure | Dataset exceeds cache, sorts/hashes, page churn | Query memory, cache hits, swap/OOM |
| Rising replica lag | Follower falling behind writes or network | Read consistency and failover readiness |
| Network egress hitting cap | Large payloads, high fan-out, cross-region | Bytes/request, compression, topology |
| 429/QuotaExceeded | Dependency enforcing rate/quota limit | Is limit cluster-wide, per client, or per key? |
| Downstream 503/timeouts | Dependency overloaded or failing | In-flight calls, queues, retry amplification |
| Rising queue depth and age | Arrival > service rate, or stuck consumers | Retries/DLQ, partition skew, DB dependency |

**Low CPU does not prove spare capacity.** The database may be waiting on locks or storage, app threads may be waiting on connection pools, and a third-party API may enforce a very low quota while our CPU sits idle.

### 4.2. Observe at Both Caller and Callee

The caller sees: downstream latency, timeouts, pool waits, retries, breaker-open events, fallbacks, in-flight counts.

The callee sees: accepted requests, queues, processing duration, resource usage, reject rates, error causes.

An API observing Payment p99 = 3 seconds might actually spend 2.5 seconds waiting for an HTTP connection + 100 ms network + 400 ms provider processing. Measuring only at the provider side could mislead ops into assuming Payment is healthy and unrelated to the errors.

Place telemetry at boundaries:

~~~text
Request accepted
   -> waiting for worker slot
   -> waiting for client connection
   -> DNS/TLS/network
   -> downstream queue
   -> downstream processing
   -> result / retry / error
   -> transaction commit
   -> response delivered
~~~

Not every library exposes every boundary separately; document whether metrics include connection acquisition, queueing, and retries.

## 5. Little's Law: Why High Latency Exhausts Resources

Under stable system conditions, Little's Law states:

\[
L = \lambda W
\]

Where $L$ is the average number of work items in the system, $\lambda$ is the average completion/arrival rate (in steady state), and $W$ is the average time a work item spends in the system.

Suppose Checkout receives 400 requests/s:

- If each request lives an average of 0.25 seconds, concurrent requests are roughly $400 \times 0.25 = 100$.
- If a slow dependency pushes duration to 1.5 seconds while load remains 400 requests/s, concurrency demand becomes roughly $400 \times 1.5 = 600$.

If HTTP worker pools and connection pools only hold 150 concurrent tasks, the system queues or rejects additional work, worsening latency. This is the mechanism by which failures in a DB or Payment propagate upstream to calling services.

Scope caveat: this is an average relationship for stable systems; do not infer p99 directly from the formula, and do not assume bounded backlogs when arrival rate exceeds processing capacity.

### 5.1. High Utilization Makes Tail Latency Sensitive

As a queue approaches 100% utilization, wait times typically jump and fluctuate widely, especially when service times are uneven. Do not pick a target capacity right next to maximum measured throughput.

For instance, a DB might reach 2,000 ops/s at 3-second p99 versus 1,500 ops/s at 180 ms p99. If the SLO requires p99 below 250 ms, useful capacity is closer to the second figure, even though the machine did not crash at 2,000 ops/s.

Headroom also absorbs:
- Bursts and retries.
- Replica failures shifting traffic to survivors.
- Resources consumed by backups/migrations.
- Query mix shifts.
- Monitoring, replication, and failover overhead.
- Rollouts where old and new versions connect to the DB simultaneously.

There is no universal target utilization percentage; choose based on empirical latency–load curves and risk tolerance.

## 6. Databases: Common Limits

### 6.1. Connections (Connection Limits and Pools)

Databases typically cap connection counts due to configuration, memory, CPU, and connection architecture. A connection count is not equivalent to queries/s capacity; many connections may sit idle while a few heavy queries overload the DB.

Measure:

- Active, idle, and total connections on the database.
- Waiting threads, connection acquisition timeouts, and leaks in app pools.
- Connection hold time, transaction duration, pool pending count.
- Max connections, plus connections reserved for operations, replication, and admin.
- Pool limits across all services, jobs, migrations, and autoscaling `maxReplicas`.

Suppose a database allows 500 connections, reserving 80 for operations and other components; the app budget is 420. With 20 Orders replicas and 10 Reporting replicas, planned allocation:

~~~text
Orders:   20 replicas x 12 connections = 240
Reporting:10 replicas x  8 connections =  80
Other services and reserve           = 100
Total planned                        = 420
~~~

These numbers illustrate budgeting math. Use **maximum** replica counts during autoscaling/rollouts, not just steady-state pod counts. During rolling updates, `maxSurge` can temporarily raise concurrent pods and connections. Connection poolers/proxies help manage connections, but do not inherently add database CPU/I/O capacity.

**Anti-pattern:** each Pod sets `maxPoolSize=50`, HPA scales from 6 to 30 Pods → up to 1,500 connections from one service alone against a 500-connection DB. Adding Pods both wastes API resources and slows the DB.

### 6.2. CPU and Query Execution Plans

A query lacking an appropriate index can scan millions of rows, perform large sorts, execute memory-heavy joins, or spill temporary data. As request rates climb, DB CPU and I/O grow faster than expected.

Example API listing orders by tenant and status:

~~~sql
SELECT id, customer_id, total_amount, status, created_at
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
ORDER BY created_at DESC
LIMIT 50;
~~~

A composite index might be considered depending on engine and data distribution:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC);
~~~

Do not assume this index is always optimal. Evaluate selectivity, cardinality, write frequency, index-only coverage, actual execution plans, and data volume. Extra indexes also add write and index-maintenance overhead.

Analyze using explain/actual execution plans as supported by the DB (e.g., `EXPLAIN ANALYZE`) in controlled contexts; do not run heavy queries on production solely to gather evidence and cause an outage.

### 6.3. N+1 Queries and ORMs

Suppose a screen returns 100 orders; the ORM fetches the list and then queries each order individually for payment status:

~~~text
1 query fetching 100 orders
+ 100 queries fetching payment records
= 101 queries for 1 HTTP request
~~~

At 200 requests/s, this screen alone can generate roughly 20,200 queries/s if unchanged. Fixes depend on the use case: proper batch fetching, read projections, controlled joins, or precomputed views. Avoid giant joins that explode returned row counts without measurement.

**Metrics needed:** query count per request, total DB time per request, query p95/p99, slow query digests, rows scanned/returned, buffer/cache hit ratio, plan regressions.

### 6.4. Lock Contention and Long Transactions

Transactions holding locks while calling downstream services or waiting on users can block many other operations. Example:

~~~text
BEGIN
  UPDATE inventory SET reserved = reserved + 1 WHERE sku = ...
  CALL external payment (waits 2 seconds)
COMMIT
~~~

If a DB transaction holds locks during a Payment call, concurrent requests for the same SKU queue behind it. Architectures should generally keep local transactions scoped to DB work and use state machines/sagas for external steps when business-appropriate.

A hot row such as a global counter, a popular SKU's inventory, or a "global tenant state" lock can cap write throughput despite multiple replicas and good indexes. Consider partitioning, suitable atomic operations, optimistic concurrency, per-key queues, or redesigning the data model. All solutions must preserve correctness, especially preventing overselling.

### 6.5. I/O, WAL/Redo Logs, and Write Amplification

Writing data is not just writing one row: the database may update indexes, transaction logs, replication streams, `fsync`, backups/CDC, and constraint checks. Write scaling can be bounded by WAL throughput, storage latency, or leader serialization.

Measure commit latency, log flush times, replication apply lag, disk queue depth, bytes written, and checkpoint impact. Do not infer write capacity from `SELECT`-only benchmarks reading RAM-cached data.

### 6.6. Read Replicas and Replication Lag

Read replicas can offload read queries if the system tolerates sync delay, but:
- Replicas do not directly increase the primary's write capacity.
- Replicas can lag under heavy primary writes or heavy queries.
- Reading immediately after writing from a replica can return stale data.
- Failovers can change endpoints, reset connections, or cause temporary inconsistency.

For flows requiring read-your-writes, use primary reads, version/watermarks, or appropriate consistency contracts. Do not route all reads to replicas purely for scale while ignoring data semantics.

### 6.7. Sharding and Partitioning

Sharding splits data/workloads into multiple scalable units, helpful when one primary nears CPU/I/O/storage limits or tenants need isolation.

Yet limits persist:
- Hot shards/hot keys carry disproportionate load.
- Cross-shard joins/transactions are complex and expensive.
- Rebalancing, resharding, schema migrations, and backups are harder.
- Sharding by user/tenant can skew load.
- Global sequences, uniqueness, or aggregates require new contracts.

**Evaluate sharding after understanding access patterns**, not as a first step instead of fixing queries, locks, pools, and transactions.

## 7. Dependent Services: Limits Beyond the Database

### 7.1. Internal HTTP/gRPC Services

A downstream API also has:
- Max requests/s or active requests.
- Thread/event-loop/connection pools.
- CPU, memory, sockets, outbound network.
- Queue capacity and request deadlines.
- Its own shared database or cache.
- Gateway/service mesh limits.

An Orders request calls Inventory, Fraud, and Payment; if Fraud p99 rises, Orders may stall even when Inventory and Payment are healthy. When parallel branches must all finish, request tail latency is governed by the slowest branch; when sequential, latency adds along the critical path.

Measure **per-dependency latency from the caller's perspective**, call frequency, timeouts, in-flight counts, rejections, and upstream availability.

### 7.2. Third-Party Services and Quotas

Payment providers, SMS, email, geocoding, AI inference, or tax services commonly enforce limits:

- Requests/s per API key, account, tenant, region, or endpoint.
- Concurrent request counts.
- Tokens/minute, bytes/day, transactions/day, or total quotas.
- Throttling with burst windows.
- Cost, budgets, access permissions, and tier-based rate limits.
- `Retry-After` headers or provider-specific retry policies.

**Know the scope of the limit.** If Payment allows 120 calls/s **account-wide**, 20 Order Pods cannot each allow themselves 120 calls/s. A combined 2,400 calls/s will receive 429s. Use a shared limiter or controlled budget allocation; local limiters only suffice when the aggregate cannot breach the ceiling.

If a provider advertises quotas without guaranteeing performance at all times, capacity planning should retain headroom and validate under authorized load.

### 7.3. Message Brokers and Consumers

Async decouples request arrival from background work, but does not erase limits:
- Producer publish rates, broker throughput, and storage.
- Consumer partitions/concurrency.
- Message sizes, serialization/deserialization.
- Retry queues, poison messages, and DLQs.
- Downstream DBs used by consumers.
- Backlog age, retry storms, and drain time.

If a broker receives 10,000 messages/s while consumers sustainably process 6,000 messages/s, backlog grows by 4,000 messages/s. After 15 minutes roughly 3.6 million messages accumulate at steady rates. Calculate drain times, storage capacity, and background processing SLOs; never treat "publish succeeded" as business completion.

### 7.4. Caches and Their Own Limits

Caches reduce DB load when keys see reuse and consistency policies fit. However, caches have:
- Memory limits, eviction rates, network bandwidth.
- Hot key contention, cluster shard skew.
- Connection counts, single-threaded execution depending on engine.
- Synchronized TTL expirations, cache stampedes.
- Consistency and invalidation risks.

A 95% global cache hit rate can still mask a critical endpoint with a 20% hit rate, or one hot key dominating traffic. When a cache fails or is cold, all cache misses flood the DB and can overwhelm its limits. Use request coalescing, TTL jitter, stale-while-revalidate where contracts permit, warm-up, and circuits/bulkheads to avoid stampedes.

### 7.5. Identity and Security Systems

Authorization servers, token introspection, policy engines, and key retrieval can be dependencies on every request. If every API call synchronously performs introspection, auth request volume scales with overall traffic. Conditional caching, local token verification for suitable tokens, and highly available identity services reduce bottlenecks; never skip issuer, audience, or permission checks just to boost throughput.

## 8. Determining a Request Path's Throughput Ceiling

A simple model: a required request consumes $q_d$ units of work at dependency $d$, and the dependency has sustainable capacity $C_d$ units/second. Under steady load and per-request cost:

\[
R_{\max} \lesssim \min_d \frac{C_d}{q_d}
\]

The "approximately upper-bounded" symbol reflects that retries, queues, locks, shared workloads, overhead, and tail-latency SLOs can push actual capacity lower.

### 8.1. Combined Example

A "Create Order" API requires:
- Database: 5 DB operations/order.
- Inventory: 1 call/order.
- Payment: 1 call/order.

Measured capacities under representative workload:

| Dependency | Illustrative Sustainable Capacity | Demand per Order | Implied Ceiling |
|---|---:|---:|---:|
| Database | 3,000 operations/s | 5 | 600 orders/s |
| Inventory | 800 calls/s | 1 | 800 orders/s |
| Payment | 250 calls/s | 1 | 250 orders/s |

The theoretical ceiling of this flow is around **250 orders/s**, because Payment is the tightest constraint. If the team wants 20% headroom on the Payment budget, normal target load would be around 200 orders/s. This design example assumes one call/order and no competing traffic from other services.

Scaling Order Pods from 8 to 24 does not raise the Payment quota from 250 to 750. If the system must accept 500 orders/s, change the processing contract, provider capacity, quota allocation, or business architecture—not merely Pod count.

### 8.2. Mixed Request Types

When GET and POST share a database, use a budget:

~~~text
Total DB demand per second
  = GET rate x queries per GET
  + POST rate x DB operations per POST
  + Background workers
  + Report/batch jobs
  + Retry/replay operations
~~~

Each operation type has different CPU/I/O cost, so summing raw "operation counts" only works when operations are roughly comparable or normalized into benchmarked load units. One large table scan can consume more resources than hundreds of index lookups.

### 8.3. Bottlenecks Shift After Optimization

If Payment's quota is raised to 1,000 calls/s, the database at 600 operation-equivalent orders/s becomes the next bottleneck. If the DB is tuned to 1,200 orders/s, Inventory at 800 calls/s becomes the limit.

Thus capacity planning is iterative: **measure → locate limit → make targeted change → re-measure**. Never assume fixing one bottleneck yields infinite linear scaling.

## 9. Amdahl, Fan-Out, and Limits of Horizontal Scaling

**Amdahl's Law** illustrates how unparallelizable work caps speedup even as workers increase. With serial fraction $s$ and $N$ parallel processing units:

\[
Speedup(N) \le \frac{1}{s + \frac{1-s}{N}}
\]

For example, if 10% of work must run serially, even for very large $N$, the model caps speedup at around 10x. In real distributed systems, network overhead, locking, and cross-service coordination add further cost.

Do not use this formula as a literal microservices capacity forecast; its purpose is identifying unscalable parts: single leaders, global locks, central coordination, a hot shard, or a downstream service with a fixed quota.

### 9.1. Fan-Out and Request Failure Probability

When a request requires 8 **independent** dependencies, each succeeding with 99.9% probability under the same conditions:

~~~text
P(all succeed) = 0.999 ^ 8 ≈ 99.2%
~~~

This illustrates the independence assumption, not a general SLO formula. In reality dependencies often have correlated failures via shared DBs, regions, or networks.

The more mandatory dependencies on the hot path, the more places can degrade latency or fail. For optional calls, fallbacks/caches/async designs shrink the failure surface.

### 9.2. Distinguish Concurrency from Throughput

A service handling 200 concurrent requests does not necessarily handle 200 requests/s; it depends on per-request duration. Likewise, 100 DB connections do not guarantee 100 transactions/s, and 100 Kafka partitions do not guarantee 100 effective consumers when worker counts, key distribution, or the DB are weaker.

Measure capacity as **completed useful work per second under latency/error SLOs**, while recording the concurrency observed at that point.

## 10. Timeouts, Retries, and Load Amplification

When downstream is slow, consecutive retries can inject extra load precisely when it is least able to cope. One request with up to 2 retries generates 3 attempts. If 300 requests/s time out together, downstream can suddenly see up to 900 attempts/s during retry clustering.

If Gateway, Orders, and PaymentClient all retry, attempts multiply across layers. This is a major reason stable benchmark capacity fails to match production incidents.

### 10.1. Designing a Retry Budget

- Retry only recoverable errors and **idempotent** operations or those backed by idempotency keys/deduplication.
- Cap attempt counts and total duration.
- Use exponential backoff with jitter to avoid thundering herds.
- Respect `Retry-After`/429 per downstream policy and request deadlines.
- Avoid multiple layers simultaneously retrying the same command.
- Enforce caller-wide and per-dependency retry budgets; shed load during overload.
- Monitor attempts/original requests and retries dropped due to deadline expiration.

For Payment, when a timeout leaves outcome unknown, query status by transaction/idempotency key before retrying side effects. Do not treat retries as a catch-all error fix.

### 10.2. End-to-End Deadline Allocation

Suppose the order API SLO requires completion within 900 ms. An illustrative budget:

~~~text
Authentication:     80 ms
Inventory:         180 ms
Payment:           300 ms
Order DB commit:   180 ms
Network + queue:   160 ms
Total:             900 ms
~~~

If Orders sets a 5-second Payment timeout while the Gateway closes the request after 900 ms, waiting requests hold connections/threads needlessly and may commit after the client has already given up. Propagate **remaining deadline** across downstream calls and bound pool waits, connect, read, and total operation time.

On parallel fan-out paths, budget along the critical path rather than mechanically summing all branches. Timeouts protect time bounds; they do not limit concurrent work volume. Use concurrency limits or bulkheads to protect resources.

## 11. Turning Capacity into Operational Budgets

### 11.1. Global Budgets and Per-Replica Budgets

Suppose total account Payment quota is 180 requests/s. To retain 20% headroom, max usable budget is ~144 requests/s. With 12 Order replicas, equal division yields ~12 calls/s/replica, though live traffic can skew across pods.

A local per-replica limiter is only an approximation when:
- Replica counts change.
- Routing skews traffic.
- Retries and background workers also consume quota.
- Multiple services share the same API key/quota.

For shared quotas, use coordinated rate limiting or controlled token/budget allocation across tenants, services, and replicas. If the coordinating limiter fails, fail-open/fail-closed behavior must be defined by business policy; never silently allow quota breaches.

### 11.2. Concurrency Limits

Concurrency limits bound simultaneous in-flight operations and typically reflect saturation well when latency fluctuates.

Suppose a DB grants 240 connections to Orders and HPA scales up to 20 pods, giving ~12 connections per pod under simple division. However, **pool size is not a target meant to be kept full**. If the DB performs best at 120 active queries, allowing 240 active queries can drop throughput due to contention and context switching.

Use pool waits, active DB queries, CPU/I/O/lock waits, and load tests to identify useful concurrency. Beyond that cap, reject early or use a **bounded** queue with deadlines—never an unbounded queue.

### 11.3. Functional Bulkheads

Suppose Search, Checkout, and Reporting APIs share a DB. Reporting's heavy scans can consume the entire connection pool, causing Checkout timeouts. Separate pools/concurrency budgets, route reads to suitable read replicas, prioritize admission control, or isolate reporting into its own workload.

~~~text
DB Capacity Budget
   |
   +-- Checkout critical quota
   +-- Read API quota
   +-- Batch/Reporting limited quota
   +-- Reserved operational capacity
~~~

Bulkheads only work when resources have true boundaries. Splitting app executors while still sharing one unconstrained DB pool may fail to protect the DB.

### 11.4. Rate Limiting, Load Shedding, and Backpressure

- **Rate limit:** caps request frequency by source/tenant/endpoint.
- **Concurrency control:** caps active in-flight work.
- **Load shedding:** proactively rejects lower-priority load near saturation.
- **Backpressure:** throttles producers based on consumer capacity, critical in streaming and queues.
- **Bounded queues:** cap waiting items with clear behavior when full.
- **Circuit breakers:** halt repeated calls to failing or overly slow dependencies, with half-open probing for recovery.

Failing fast on a small fraction of requests can protect p99 and success rates for the remainder. Return meaningful status codes, such as 429 for quota/rate limits or 503 for temporary unavailability per contract. For operations with side effects, clients must know how to retry safely.

## 12. Reduce Demand Instead of Only Adding Resources

There are at least four categories of measures:

### 12.1. Reduce Operations per Request

- Eliminate N+1 queries.
- Batch lookups where correctness permits.
- Optimize queries/indexes, trim excess payloads, paginate.
- Cache data where staleness is acceptable.
- Coalesce duplicate requests (request coalescing).
- Reduce fan-out via projections/read models when genuinely needed.

Reducing from 5 DB operations to 2 operations/order in the same workload raises the simple division-based DB ceiling roughly 2.5x; actual gains depend on per-query cost and new contention.

### 12.2. Move Work Off the Synchronous Path

Tasks like emails, analytics, search index updates, or recommendations need not block order creation responses. Transactional outbox + broker enable deferred processing, provided messages are durably persisted and consumers are idempotent.

This **shifts** load onto async pipelines; consumer capacity, queue retention, backlog age, and final SLOs still need management. Do not equate "fast API response" with "fast end-to-end business completion".

### 12.3. Separate Reads/Writes or Workloads

Read replicas, CQRS projections, analytical stores, or caches reduce read pressure on the primary. Design consistency, replication lag, invalidation, backfills, and cutovers carefully.

Separating batch/reporting from transactional workloads prevents lock and I/O contention. For sensitive data, tenant partitioning can improve isolation at added operational cost.

### 12.4. Add Capacity in the Right Place

When the real limit is:
- DB CPU: optimize queries, resize the DB, distribute read/write workloads.
- DB hot-row locks: adjust data models/transactions or serialize appropriately by key.
- DB connections: tune pool/replica budgets, consider a pooler; do not merely raise `max_connections`.
- Payment quota: negotiate capacity, adjust workflow design, or throttle.
- Hot Kafka partition: examine key distribution and partitioning; adding consumers alone will not suffice.
- Hot cache key: apply request coalescing, suitable replication, or redistribution.

Measure after every change, as the next bottleneck may appear elsewhere.

## 13. A Repeatable Process for Identifying Limits

### Step 1 — Define SLOs and Priority Flows

Examples:
- Create Order: p99 under 900 ms, success rate at least agreed threshold.
- Read Order: p99 under 250 ms.
- Projection freshness: 99% of updates visible within 5 seconds.
- Payment requests: respect quota and avoid duplicate transactions.

Do not benchmark using a single generic RPS target when GET/POST workloads and business consequences differ.

### Step 2 — Map the Dependency Graph and Demand Table

Record endpoints, downstream services, calls/request, mandatory vs. optional status, durations, retries, query types, data volumes, and published/measured limits. Include async workers, migrations, analytics, and peak-hour co-located workloads.

### Step 3 — Capture Production Baseline

Within observable scope: actual throughput, p50/p95/p99, error rate, saturation, pool waits, DB connections, slow queries, lock waits, broker backlogs, and quota rejections. Tag release/config versions to track which changes shift capacity.

### Step 4 — Predict the First Limit

Use simple demand/capacity math and inspect:
- DB CPU/IOPS or connections?
- Hot rows/partitions?
- Dependent service throughput?
- Account-wide quotas?
- Consumer processing rates?
- Network bandwidth?
- Thread pools and queues?

Do not blame every symptom on "slow DB" if callers are actually waiting on connection acquisition.

### Step 5 — Run Controlled Load Tests

Step load up incrementally, holding each step long enough to measure; use representative data volumes, key skew, and transaction mixes. Collect metrics from APIs and dependencies, not only load generator output.

Record where latency/error SLOs first breach and where throughput plateaus. Scope tests so they do not place unintended pressure on live payment/third-party systems or production data.

### Step 6 — Test Degraded Scenarios

Beyond steady state:
- Loss of a DB replica/read replica.
- Termination of an app Pod at high load.
- Sudden cache miss spike.
- 10x latency increase in a dependency.
- Provider returning 429/503.
- Slow Kafka consumers.
- Concurrent client retries.
- Rolling update with `maxSurge`.
- Sudden surge on one tenant/partition.

These reveal **degraded capacity**, not just sunny-day capacity when everything is healthy.

### Step 7 — Establish Guardrails and Roll Out

Set global/per-tenant rate limits, pool limits, bulkheads, deadlines, bounded queues, retry budgets, and saturation-based alerts. Canary changes, compare latency/throughput/errors, ramp traffic gradually, and keep rollback plans ready.

### Step 8 — Re-Measure After Optimizations

Fixing one bottleneck can shift the bottleneck elsewhere. Update dependency budgets, runbooks, and capacity models with newly measured evidence.

## 14. Capacity Testing: Data Design and Load Profiles

Tests easily skew when test data differs from production:

- Tiny datasets fit entire tables in RAM.
- Testing one tenant and one SKU misses key skew.
- Clients calling the exact same URL inflate cache hits near 100%.
- Missing background jobs and CDC.
- No hot rows/partitions like flash sales.
- Running only 30 seconds, missing GC, cache churn, and replication lag.
- No realistic provider rate limits; mocks respond instantaneously to everything.
- Measuring only average response time, ignoring p99, timeouts, and failed operations.
- Saturated load generators falsely suggesting the server has spare capacity.

Common test types:

| Type | Purpose |
|---|---|
| Baseline load | Measure latency/throughput curves at expected load |
| Step/ramp load | Find saturation thresholds and throughput plateaus |
| Stress test | Observe behavior past capacity and rejection mechanics |
| Spike test | Check bursts, queues, autoscaling, and cache stampedes |
| Soak test | Uncover leaks, replication lag, backlogs, long-term degradation |
| Dependency impairment | Determine impact when DB/APIs slow down or error |
| Scale/failover test | Verify pod/zone loss and traffic shifting |
| Mixed workload test | Evaluate contention among reads, writes, batches, and consumers |

Set safe stop conditions, appropriate environments, and authorized test quotas, especially when integrating paid APIs or real-world side effects.

## 15. Example Capacity Budget for an Ordering System

**Illustrative assumptions:**

- Orders normally runs 15 Pods, HPA max 24 Pods.
- Database allows 600 connections; 120 reserved for admin, reporting, and other services.
- Orders may occupy at most 288 connections even at maximum scale.
- Payment limits account to 300 calls/s; target 20% headroom.
- Each new order calls Payment once without retries.
- Database sustains ~2,000 DB operations/s under target p99 for this workload.
- Each order generates an average of 5 DB operations.

Budget calculations:

~~~text
Orders DB pool cap per Pod
  = 288 / 24 = 12 connections/Pod (allocation upper bound)

Payment planned budget
  = 300 x 0.80 = 240 calls/s

DB operation-equivalent cap for Create Order
  = 2,000 / 5 = 400 orders/s

Initial Create Order throughput planning ceiling
  = min(240, 400) = 240 orders/s
~~~

**Conclusion under assumptions:** Payment limits this flow before the database; adding Pods alone cannot serve 500 synchronous Create Orders/s. Moreover, 240 orders/s is still only an **initial budget**, because Payment has latency, concurrency, and retries; the DB also handles reads/jobs, plus pool waits and contention.

Follow-up questions:
- Over what window is Payment's 300/s enforced, and is there a concurrent call limit?
- Do other services under the same Payment account consume quota?
- How many retries and Payment calls occur per order type?
- What other query mixes hit Orders DB? Do peak reads reduce write capacity?
- If 1/3 of Pods are lost, do survivors have sufficient throughput and valid pools?
- If Payment latency rises from 200 ms to 2 s, how many concurrent requests arise and how many connections/workers are needed?
- Is there a business flow for `PENDING_PAYMENT` and async processing?

### 15.1. Computing Payment Concurrency via Little's Law

If sustaining 240 Payment calls/s with an average call duration of 0.2 seconds:

~~~text
Expected concurrent Payment calls ≈ 240 x 0.2 = 48
~~~

If the provider slows to 2 seconds while still receiving 240 calls/s:

~~~text
Expected concurrent Payment calls ≈ 240 x 2 = 480
~~~

Concurrency jumps 10x under steady-state assumptions; 480 in-flight calls may exceed real limits, causing queueing, timeouts, and retries. Thus concurrency limiters, deadlines, and over-capacity handling are required. Do not use this calculation to guarantee the real system can sustain 240 calls/s while the provider is degraded: the provider may shed capacity or return 429s.

### 15.2. Behavior When Hitting Limits

A possible design:
1. Reserve quota for critical order-placement flows.
2. Fail fast or transition state intentionally when no slots are available.
3. If business rules allow, accept `PENDING_PAYMENT` orders and process via a durable queue.
4. Use idempotency keys to avoid duplicate Payments during retries.
5. Display truthful business state; never return "payment succeeded" without confirmation.
6. Measure backlog, work age, terminal rates, and completion times alongside HTTP SLOs.

Async helps APIs absorb bursts, but does not increase third-party quotas; backlogs and completion times must still stay within acceptable bounds.

## 16. Sample Spring Boot Config and Protection Mechanisms

Illustrative config for pools and dependency timeouts:

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 5000

payment:
  client:
    connect-timeout: 200ms
    request-timeout: 800ms
  bulkhead:
    max-concurrent-calls: 16
  retry:
    max-attempts: 1
~~~

Properties under `payment.*` are a **custom application schema**, taking effect only when bound and enforced by application code. Hikari values here illustrate pool sizing and millisecond units for `connection-timeout`, not universal defaults for every project.

Pool size = 12 matches the example 24 Pods × 12 = 288 connections, but does not replace actual capacity testing. Notes:
- If max Pods change, recalculate the budget.
- Higher `minimum-idle` is not automatically better.
- Connection acquisition timeout must fit within the caller's deadline.
- SQL statement/query timeouts and transaction timeouts must fit the workload, not only connection acquisition.
- Pools do not protect the DB from expensive queries or hot locks even at low active query counts.
- If the app initializes multiple DataSource/consumer pools, sum all connections.
- Micrometer/Hikari metrics measure pending, active, idle, timeouts, and wait times.

### 16.1. Simple Bulkhead for an Optional Dependency

~~~java
import java.util.concurrent.Semaphore;

public final class OptionalFeatureGateway {
    private final Semaphore permits = new Semaphore(16);

    public String getSuggestions() {
        if (!permits.tryAcquire()) {
            return "[]"; // Valid fallback if business permits.
        }

        try {
            return callSuggestionsApiWithBoundedTimeout();
        } catch (ExpectedTemporaryDependencyFailure ex) {
            return "[]";
        } finally {
            permits.release();
        }
    }

    private String callSuggestionsApiWithBoundedTimeout() {
        // Use an HTTP client with connect/request deadlines.
        // Example only illustrates a resource boundary.
        throw new UnsupportedOperationException("Illustrative only");
    }

    static final class ExpectedTemporaryDependencyFailure
            extends RuntimeException {}
}
~~~

This snippet illustrates admission control concepts, not a drop-in production integration client. Limit 16 is **per instance**, so account for max replicas and downstream ceilings. An empty fallback is only valid for optional features; Payment/Authorization/Inventory require contract-safe handling.

Never catch all exceptions and return fake success for critical transactions. On Payment timeouts, enter an "unknown" state with reconciliation rather than assuming payment succeeded.

### 16.2. Cost of a Retry

If the API calls Payment with 1 attempt, demand = 1 Payment call/order. Adding 2 retries pushes worst-case demand to 3 attempts/order. To stay within 240 Payment attempts/s, real order throughput can drop sharply.

Evaluate retry budgets, backoff + jitter, circuit breakers, and source status rather than assuming retries are free.

## 17. Observability and Alerting to Detect Limits Early

A request-path-level dashboard should include:

| Group | Key Signals |
|---|---|
| API edge | Request rate, p50/p95/p99, 4xx/5xx, in-flight, queue/rejections |
| Downstream HTTP | Call rate, p99, timeouts, 429, 503, retries, limiter rejects, breaker state |
| DB pool | Active/idle/pending, acquisition latency, timeouts, pool limit |
| DB engine | CPU, I/O latency, slow queries, lock waits, commits/s, replication lag |
| Cache | Hit/miss by use case, evictions, hot keys, command p99, memory |
| Broker/worker | Producer/consumer rate, lag, oldest age, retries/DLQ, processing p99 |
| Scaling | Ready/max replicas, pod CPU/memory, rollout surge, startup/warmup |
| Business | Completed orders/s, duplicate prevention, successful payments, async completion |
| Revision | Release version, config revision, feature flag/limit changes |

"API throughput increased" cannot be the sole measure of success if duplicate payments or stale reads also climb. Track correctness and business outcome metrics.

### 17.1. Detecting Bottlenecks via Signal Chains

**DB pool hitting ceiling:**
- Pool pending climbs; acquisition wait p99 rises.
- DB connections may still appear free or queries are held long.
- Inspect active vs. idle, transaction duration, and leaks.

**DB CPU/I/O limit:**
- Query p99, CPU, or I/O latency climbs.
- Useful throughput plateaus.
- App adds pods without DB improvement.

**Hot locks:**
- CPU is not necessarily high.
- Lock waits/deadlocks and transaction duration climb on a specific set of keys/rows.
- Use tracing/query fingerprints and key distribution to isolate.

**Payment quota:**
- 429s climb as call attempts/s approach quota.
- Retries climb and end-to-end success drops.
- Enforce account-wide budgets, not just per-Pod limits.

**Consumers falling behind:**
- Backlog and oldest pending age grow continuously.
- Processing rate lags arrival rate.
- Analyze partition skew, retries, DB writes, and downstream saturation.

### 17.2. "Scalable" Metrics Must Follow SLOs

Example SLI:

~~~text
Good request ratio =
  requests completed business-correctly within deadline
  / valid eligible requests
~~~

A capacity report can specify the highest load simultaneously meeting:
- Desired minimum throughput.
- p99 below deadline.
- Error rate below threshold.
- Retries/429s and queue age within budget.
- Zero violations of correctness or consistency contracts.
- Headroom to survive losing a replica or reduced dependency capacity.

Avoid treating 100% CPU as an ideal operational target; high CPU may be reasonable for batch workers, but in latency-sensitive APIs it can degrade tail latency.

## 18. Handling Bottlenecks During an Incident

**Scenario:** after launching a sales campaign, Checkout p99 jumps from 300 ms to 4 seconds; HPA scales Pods from 8 to 24; DB connection timeouts and Payment 429s surge simultaneously.

A practical runbook:

1. **Isolate:** endpoint, region, tenant, campaign start time; check release/config revisions.
2. **Identify critical path:** Payment, Inventory, DB, cache, and event queues; record in-flight and timeouts at each hop.
3. **Separate limits:** is DB pool pending high because active queries are slow, or is DB max connections too low? Are Payment 429s from account quota or a specific endpoint?
4. **Curb amplification:** throttle retries and fan-out, open circuit breakers when conditions apply, pause low-priority batch/reporting.
5. **Protect correctness:** never retry Payment blindly; use idempotency/reconciliation for unknown outcomes.
6. **Apply admission control:** limit by tenant/endpoint, fail fast, or route eligible work to durable queues.
7. **Restore capacity:** fix slow queries/locks, align pools to DB budget, coordinate quota with providers, or adjust workflow architecture.
8. **Verify:** p99, errors, completed orders, DB locks/pools, Payment attempts/s, backlog age, and duplicate rates return to acceptable bounds.
9. **Prevent recurrence:** burst benchmarks, shared quota budgets, autoscaling guardrails, saturation alerts, and updated runbooks.

Do not rush to add 50 more Pods when the DB is out of connections; that can worsen everything. Nor simply slash timeouts to a few milliseconds to "cut errors," which can push more transactions into unknown states, increase retries, and lose outcomes.

## 19. Common Anti-Patterns

**"Adding Pods scales throughput linearly."** Shared databases, global locks, provider quotas, and shared networks impose ceilings. Each new Pod also consumes extra connections and control-plane overhead.

**"The DB has 1,000 connections, so 1,000 concurrent queries are fine."** Connection count is a technical cap; optimal active query concurrency is usually much lower depending on workload and contention.

**"Watch only DB CPU."** Lock waits, I/O, connection pools, replica lag, and API quotas can bottleneck even while CPU stays low.

**"Use one simple QPS benchmark for every query."** Query mix, rows scanned, write amplification, cache state, and consistency requirements alter capacity dramatically.

**"Retries improve resilience, so enable them at every layer."** Retry amplification overwhelms weakened dependencies; enforce budgets, backoff, and idempotency.

**"Circuit breakers create extra capacity."** Circuit breakers limit damage from failing dependencies; they do not make a healthy provider process more requests.

**"Moving to a queue eliminates bottlenecks."** Queues buffer bursts, but if arrival exceeds processing long-term, backlogs grow unboundedly and final SLOs fail.

**"99% cache hit means DB load is light."** Hot keys, post-TTL misses, and read/write consistency can still cause DB storms; analyze per use case.

**"Read replicas boost write capacity."** Replicas help reads; write serialization on the primary remains the bottleneck.

**"Sharding fixes every slow query."** Poor shard keys cause hot shards; cross-shard transactions increase complexity.

**"No 429s means we haven't hit quota."** Providers may increase latency, queue requests, or degrade performance before returning 429s. Watch latency/in-flight calls alongside published limits.

**"Benchmarking averages is enough."** Peak load, p99, tenant skew, background jobs, and failure modes reveal the limits users actually hit.

**"One service having green metrics means the whole workflow is healthy."** An API can return 202 fast while consumer queues, projections, and sagas stall, leaving users waiting.

## 20. Case Study Exercise with Suggested Solution

A retail system has:
- 10 Order API replicas; HPA max 30 replicas.
- Database allows max 700 connections, with 100 reserved for admin/backups and 150 for other services.
- Each Order Pod is configured with max pool size 20 connections.
- Payment quota is 180 calls/s account-wide.
- Each `POST /orders` performs 1 Payment call and 4 DB operations.
- Measured database capacity under this workload is 1,200 DB operations/s under SLO.
- Normal load is 150 POST/s; campaign rises to 350 POST/s.
- Current retry policy allows up to 3 attempts for Payment.

**Questions:**

1. If HPA scales to 30 Pods, what is Order's total connection ceiling? Does it exceed the remaining DB budget?
2. Given the DB capacity above, what is the DB-derived Order/s ceiling?
3. How many Order/s does Payment cap without retries?
4. When retries trigger as the provider times out, why can internal traffic exceed quota?
5. Should we keep adding Pods? What guardrails are needed?
6. If Payment moves to an async step, what improves and what remains constrained?
7. Which metrics prove the campaign still meets SLOs without duplicate payments?

**Illustrative calculations:**

~~~text
DB connections available for Order
  = 700 - 100 - 150 = 450

30 pods x 20 pool connections
  = 600 (exceeds 450 connection budget if all open to max)

DB-derived POST cap
  = 1,200 / 4 = 300 orders/s

Payment-derived POST cap without retry
  = 180 / 1 = 180 orders/s

Initial synchronous path bound
  = min(300, 180) = 180 orders/s (before headroom)
~~~

Conclusion under assumptions: Payment is the first bottleneck, and DB pools risk breaching budget during autoscaling. 350 POST/s cannot be achieved by merely adding Pods. Apply account-wide rate/concurrency limits, align max pool size to `maxReplicas`, bound retries, enforce idempotency, and consider a `PENDING_PAYMENT`/queue flow if business rules permit.

If Payment runs asynchronously, the API can accept/record orders faster, yet unconfirmed Payment status must remain explicit; consumers can only clear work at quota speed and backlog age will grow if arrivals exceed long-term capacity. Measure ultimate success rate, completion time, and duplicate transaction counts.

## 21. Scalability Assessment Checklist

1. **Clear SLOs:** useful throughput, p95/p99, error rate, data freshness, and completion targets.
2. **Dependency graph:** list all mandatory and optional APIs/DBs/caches/brokers per request.
3. **Demand per request:** query/transaction/call counts, bytes, durations, retries, and fan-out.
4. **Global capacity:** DB CPU/IOPS/connections/locks, service concurrency, provider quotas/account limits.
5. **Autoscaling caps:** max Pods, `maxSurge`, pool/connection budgets during rollouts/failovers.
6. **Tail latency:** measure queue wait, pool wait, downstream p99, transaction duration, critical path.
7. **Shared workloads:** batch, reporting, outbox relays, consumers, backups, migrations, and other tenants.
8. **Failure modes:** bursts, cache misses, retry storms, node loss, slow dependencies, and quota cuts.
9. **Guardrails:** bounded queues, admission control, backpressure, bulkheads, circuit breakers, deadlines.
10. **Correctness:** transactions, idempotency, read consistency, replays, workflow completion.
11. **Optimization:** eliminate N+1s, proper indexes, short transactions, valid caches, appropriate async, shard only when necessary.
12. **Telemetry:** caller/callee metrics and traces, config revisions, SLO/saturation alerts.
13. **Benchmarks:** realistic data and query mixes, ramp/spike/soak/failure tests.
14. **Operational plan:** headroom targets, capacity budget ownership, canary/rollback, and runbooks.
15. **Re-evaluation:** re-measure bottlenecks after every change, updating capacity models and operational limits.

## 22. Key Takeaways

- **End-to-end scalability is bounded by the mandatory dependency that hits its limit first.** App replica counts cannot bypass third-party quotas or shared database capacity.
- **Measure capacity under SLOs**, not just peak RPS before crashing. p99, saturation, 429s, and correctness all matter.
- **Databases have multiple ceilings:** query plans, I/O, locks, connections, write logs, hot keys, replication, and consistency. Adding connections does not equal adding throughput.
- **Every request can amplify load** via fan-out, N+1 queries, and retries. Budget calls/operations per request against peak workload.
- **Little's Law explains why slow downstream services increase in-flight load**, filling threads/connections/queues even at constant traffic.
- **Quotas and concurrency must be managed at their true scope**, especially account-wide limits and shared DBs during autoscaling and rollouts.
- **Protect with deadlines, bulkheads, rate limiting, bounded queues, backpressure, and idempotency.** Caches/async can reduce or defer load, but never eliminate limits.
- **Capacity planning is an iterative loop: measure → identify bottleneck → change → re-measure.** The goal is accurate, stable, resilient business outcomes even when dependencies degrade.
