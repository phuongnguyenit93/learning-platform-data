# Latency vs. Consistency Trade-Offs Under Normal System Operation

## Learning Objectives

In distributed systems, data typically resides across multiple replicas, processes, or deployment regions. Even when **there is no network partition**, replicas still take time to transmit and apply updates. Consequently, a request needing a fast response may have to accept slightly stale data, whereas a request needing the freshest data may have to wait for inter-node coordination.

This is the topic of **Latency versus Consistency under normal operating conditions**—the "Else" branch of the **PACELC** perspective. It answers a practical question: **When all components can still communicate with one another, does the system prioritize an early answer or a stronger consistency guarantee?**

After this lesson, learners will be able to:

- Explain why latency and consistency trade off even while replicas operate normally.
- Distinguish network-partition scenarios in CAP from partition-free scenarios in PACELC.
- Distinguish strong consistency, eventual consistency, bounded staleness, and session consistency guarantees.
- Analyze how replica reads, synchronous writes, asynchronous writes, quorums, and geography affect latency.
- Select appropriate consistency policies per business flow and know how to measure outcomes.

## 1. Context: Why Does "Normal" Operation Still Have Latency?

Suppose an application maintains two data replicas:

- Replica A sits near the user and answers queries quickly.
- Replica B receives updates from A over the network and serves users in another region.

At time `t0`, both A and B hold user profile version `v7`. At `t1`, the user updates their name on A; A writes `v8`. Propagating `v8` to B takes time. At `t2`, a read hits B while B is still at `v7`.

~~~text
Time →
User                    Replica A                 Replica B
    |                       |                         |
    | -- rename = v8 -----> |                         |
    |                       | -- send update v8 ----> |
    | <--- write success -- |                         |
    |                       |                         |
    | -------- read at B ---------------------------> |
    | <-------------------------- returns v7 ---------|
    |                       |                    receives v8
~~~

In this example, **no network break occurred**. There is simply a gap between when replica A records the change and when B applies it. A read at B responds very fast yet observes stale data.

If the system requires reading `v8` immediately after writing, it may have to route the read to the node holding the latest state, wait for B to sync, or run another coordination protocol. Those steps increase latency and depend on network conditions.

Note that latency and staleness are two distinct quantities:

- **Latency:** time elapsed from sending a request until receiving its response, usually measured in milliseconds.
- **Staleness:** how far behind the latest version or update time the returned data is; expressible by time, version, or sequence number.
- **Consistency guarantee:** the exact rules governing which read/write outcomes the system commits to permit.

A 5 ms query is not automatically "good" if the data violates business rules. Nor is a 150 ms query automatically "good" merely for waiting longer: you must know what guarantee it waited to uphold.

## 2. CAP and PACELC: Two Different Situations

### 2.1. CAP Focuses on Network Partitions

The CAP theorem describes limits when a distributed system suffers a **network partition**: groups of nodes cannot communicate reliably with one another. Under that condition, a system cannot simultaneously provide full:

- **CAP Consistency:** commonly tied to linearizability—operations appear ordered uniquely respecting real-time order.
- **CAP Availability:** requests reaching non-failing nodes receive valid responses per definition, even during a partition.

"Availability" in CAP has a specific technical meaning; it is not simply the number of "nines" in an uptime SLA. During an actual partition, a design may reject or stall some operations to avoid conflicting answers, or keep accepting writes on multiple sides and resolve conflicts later.

However, **CAP never implies that consistency and latency cease to matter once the network is healthy**.

### 2.2. PACELC Adds Choices When No Partition Exists

PACELC describes distributed system design along two branches:

~~~text
               Network partition (P)?
                       /             \
                     Yes              No (Else)
                     |                    |
              Choose priority        Choose priority
             Availability (A)         Latency (L)
                   or                     or
              Consistency (C)        Consistency (C)
~~~

Remember it as: **P → A/C; Else → L/C**.

In the **Else** branch, the system is connected, yet ensuring an operation sees consistent state across multiple nodes typically incurs network coordination overhead. Prioritizing low-latency local responses with fewer round trips often means tolerating stale data or unsynchronized observation orders.

PACELC is an **explanatory trade-off model**, not a law forcing every operation to one extreme. If data lives on one node, requests execute locally, or links are ultra-fast, an operation can enjoy both low latency and strong guarantees. The actual trade-off depends on data placement, consistency requirements, algorithms, distance, and load.

### 2.3. Quick Comparison Table

| Criterion | CAP Under Partition | PACELC Under Normal Operation |
| --- | --- | --- |
| Condition | Some node groups lose communication | All nodes can communicate |
| Focus | Keep answering requests or protect consistency? | Answer fast or wait for coordination for stronger consistency? |
| Common impact | Some requests rejected/blocked, or conflicting versions arise | Higher RTT, tail latency, or reading stale values |
| Design question | What do we do when a partition strikes? | Under normal networks, which ops need local speed vs. global confirmation? |

This lesson focuses on the **Else** branch. Do not cite CAP as your sole reason for everyday read/write policies.

## 3. Understanding Data Consistency Levels Accurately

In practice, "strong" and "eventual" sit at opposite ends of several distinct guarantees. To decide properly, specify **the object, the operation, and the observation order** guaranteed.

### 3.1. Linearizability (Real-Time Strong Consistency)

Each read/write on an object appears to take effect at a unique point between its start and completion. If writing `v8` **completed** before a new read starts, that read cannot see `v7` absent another valid write changing state.

For example: a user updates their shipping address, receives confirmation, and immediately views the address again. With linearizability for that object, the new read must reflect the completed write.

Achieving this across replicated data typically requires ordered writes, routing to a leader, quorum/consensus, or equivalent mechanisms. Specific mechanics depend on the database and configuration.

**Do not equate linearizability with serializability.** Linearizability concerns real-time ordering of operations; serializability concerns equivalence to some serial schedule of transactions. A system can guarantee one property without guaranteeing the other for every transaction.

### 3.2. Eventual Consistency

If updates pause and the system continues delivering/applying changes successfully, replicas eventually converge to a unified state per system rules. In the interim, replicas may return differing values.

For example: after changing an avatar, a profile page in another region still displays the old image briefly.

**"Eventual" does not mean "guaranteed after 2 seconds".** Promising bounded staleness requires explicit mechanisms, limits, and preconditions. If replication builds a backlog, retries stall, or conflict resolution lags, convergence delays can run longer than expected.

### 3.3. Bounded Staleness

Some systems guarantee read data lags by at most a bounded time window or version count under documented conditions. For instance, a query tolerates data at most 5 seconds old; if a replica is further behind, it waits, reroutes, or errors per policy.

Bounded staleness sits between extremes for many workloads: fast answers from nearby replicas while capping staleness.

That bound must be **enforced and measured by the system**; merely setting a cache `TTL=5s` does not guarantee all served data is at most 5 seconds old, given load, sync, and upstream timing.

### 3.4. Session Guarantees: Read-Your-Writes and Monotonic Reads

Even without requiring everyone globally to see updates simultaneously, UX often demands local session guarantees:

- **Read-your-writes:** after a session writes successfully, subsequent reads in that session see at least that write.
- **Monotonic reads:** once a session observes version `v8`, subsequent reads never revert to `v7`.
- **Monotonic writes:** writes for the same entity/session apply in appropriate order.
- **Causal consistency:** causally linked operations are observed in causal order.

For example, most users read from the nearest replica, while right after user A updates their profile, A's reads route temporarily to a source that received A's write. This achieves read-your-writes without routing all global reads to one location.

These are **architecture and protocol guarantees**, not something achieved automatically just by turning on load-balancer sticky sessions.

### 3.5. Data Durability Is a Separate Property

Returning "success" after one node processes a write, after multiple nodes accept it, or after fsync to durable disk represent distinct policies.

Durability, consistency, availability, and latency are related yet **distinct concepts**. When designing write APIs, define what "success" guarantees; an ACK count alone reveals little about durability without knowing how each node logs or flushes storage.

## 4. Where Does Latency Come From?

Serving a request may include:

~~~text
Client → Gateway → Service → Data node → Replica coordination → Data node → Service → Client
            |           |               |
          queue      process        network + wait ACK
~~~

Main contributors:

1. **Round-trip time (RTT):** network round-trip transit time. Geography and routing limit achievable reductions.
2. **Communication rounds:** one round trip to a leader differs from multiple coordination rounds across nodes.
3. **Queueing and processing:** CPU, I/O, locks, transactions, queues, and contention affect response time.
4. **Quorums and slow nodes:** when awaiting enough responses, one slow node stretches latency or distribution tails.
5. **Version-verification reads:** reading from a lagging replica may require waiting for catch-up, querying the leader, or rerouting.
6. **Serving near users:** edge caches/replicas trim network distance while risking slightly older snapshots.

Inspect **P50, P95, and P99 latency**, not averages alone. An architecture with a 20 ms mean yet a 900 ms P99 can deliver a worse experience than a steady 60–100 ms system on latency-sensitive flows.

### Hypothetical Latency Example

Suppose querying a nearby replica takes 8 ms of processing. Coordinating with a remote-region node adds roughly 70 ms RTT plus an acknowledgment step. When reads may use nearby data, responses return in around 8 ms. When forced to verify latest state across the remote node, latency jumps noticeably.

These numbers illustrate **cost structure**, not fixed network speeds or any database product's guarantee. Actual timings depend on topology, protocols, load, and parallelism.

## 5. Three Common Replication Strategies and Trade-Offs

### 5.1. Synchronous Replication Across Multiple Replicas

A write completes per policy once required acknowledgments from replicas or quorum arrive.

~~~text
Client          Leader                 Replica
  |                |                       |
  | -- write v8 -->|                       |
  |                | -- replicate v8 ----> |
  |                | <----- required ACK --|
  | <-- success ---|                       |
~~~

**Pros:** helps form a basis for ordering and visibility of completed writes, depending on the algorithm. **Cost:** writes must wait for network communication and eligible nodes; tail latency rises when a replica lags.

Not every "synchronous write" system is linearizable: examine leader election, read handling, epochs/terms, and protection against stale replicas.

### 5.2. Asynchronous Replication to Replicas

The leader responds after meeting its local confirmation policy; updates propagate to replicas in the background.

~~~text
Client          Leader                 Replica
  |                |                       |
  | -- write v8 -->|                       |
  | <-- success ---|                       |
  |                | -- replicate v8 ----> |
  |                |                       | -- apply v8
~~~

**Pros:** the write response path does not wait on distant nodes, lowering normal-case latency. **Cost:** after write success, other replicas may still return `v7`. Risk of losing recent writes on failover depends on durability policy and ACK boundaries.

Reading from the leader yields fresher state than arbitrary follower reads, though exact guarantees depend on database, isolation level, and concurrency handling.

### 5.3. Nearest-Replica Reads

Route reads geographically close to users, especially for infrequently changing or short-lag-tolerant data.

Pros include reduced RTT and offloaded primary traffic. Cons include needing a **staleness budget**, read-after-write routing, cache invalidation, and behavior when replicas lag too far. A fast replica does not automatically make data current.

### 5.4. Read/Write Quorums

In a simple quorum model with `N` replicas:

- `W` is the minimum replicas required to acknowledge a write.
- `R` is the minimum replicas consulted for a read.

The condition **`R + W > N`** forces read and write replica sets to **overlap**, assuming selection from the same node pool and strict quorum enforcement.

For example, `N=3, W=2, R=2`: any 2-node read set and 2-node write set share at least one node. However, **overlap alone is insufficient to guarantee linearizability**. You still need version-selection rules, concurrent-write handling, committed-version tracking, membership-change handling, strict quorums (vs. sloppy/hinted handoff), and database-specific mechanics.

Common trade-offs:

| Illustrative Config | Read Path | Write Path | Notes |
| --- | --- | --- | --- |
| `R=1, W=2, N=3` | Can read very fast | Write waits for 2 responses | Single-replica read may see stale data |
| `R=2, W=1, N=3` | Read waits for 2 responses | Write can be faster | Freshness depends on read/version selection |
| `R=2, W=2, N=3` | Both read and write wait for multiple nodes | Balanced replica participation | Quorums intersect, still needs proper protocol |
| `R=3, W=3, N=3` | Reads and writes wait for all | Can become very slow if any node lags | Waiting for all does not automatically prevent races |

These configurations are **models for reasoning**, not plug-and-play formulas for every database.

## 6. Analyzing Three Business Scenarios

### Scenario A — Updating a Profile and Showing It Immediately

**Requirement:** a user changes their display name, sees a success notice, refreshes the page, and expects to see the new name.

**Risk:** the update succeeds on primary, yet the next `GET` hits a lagging read replica; the UI shows the old name and the user thinks the save failed.

**Pragmatic choice:** guarantee read-your-writes for the writing session. Options compatible with your storage include:

- Route reads to primary for a short window after writing.
- Carry the write's version/token and serve only from replicas caught up to that version.
- Wait for sync with a timeout, falling back to primary.
- Update client UI immediately while still syncing and verifying when needed, without confusing optimistic UI with durable persistence.

**Trade-off:** a few post-write requests experience higher latency; most general profile views continue hitting fast replicas.

### Scenario B — Placing an Order and Controlling Inventory

**Requirement:** never confirm two orders consuming the same remaining unit of inventory.

**Risk:** two concurrent requests both read `stock = 1` from replicas and both conclude "in stock". Stale reads or write races violate the invariant.

**Pragmatic choice:** protect the reservation rule **at the write decision boundary** using an appropriate atomic mechanism: properly isolated transactions, conditional updates, compare-and-swap versioning, valid locks, or reservation designs. Strongly consistent reads followed by non-atomic updates still fail to prevent overselling.

Pseudocode example:

~~~sql
UPDATE inventory
SET available = available - 1
WHERE sku = :sku
  AND available >= 1;
~~~

Confirm reservation only when the atomic update actually modifies one row, paired with proper transaction and idempotency handling. This illustrates enforcing invariants on the write itself; exact syntax and atomicity guarantees must be checked against your database engine.

**Trade-off:** order placement may be slower due to hitting authoritative sources, locks, or consensus. Product catalog browsing can still optimize for speed via caches or read replicas; **never apply one uniform policy across every endpoint**.

### Scenario C — Analytics Dashboards and View Counters

**Requirement:** stats pages, sales charts, and aggregate metrics load quickly; lags of a few seconds are fine if disclosed.

**Risk:** gathering live authoritative totals across every shard or region on every dashboard open spikes latency and system load.

**Pragmatic choice:** update asynchronously via events/queues, aggregate by time windows, apply cache TTLs, and display "Updated at ...". Define rules for duplicate, late, and out-of-order events plus recomputation.

**Trade-off:** lowers read latency and cost while users accept boundedly delayed figures. Financial settlement or regulatory reports may use a stricter reconciliation path.

## 7. Choosing Policies per Operation, Not Just per System

One application routinely runs multiple consistency levels simultaneously. Example:

| Operation | Consequence of Stale Read | Guarantee to Consider | Approach |
| --- | --- | --- | --- |
| View public article | Briefly shows prior version | Eventual / bounded staleness | Edge CDN/cache/replicas |
| Edit profile then reload | User misses their own edit | Read-your-writes | Read primary or version token |
| Check revoked permission | Revoked user retains access | Strong consistency or strictly bounded revocation | Authoritative auth check, tight cache policy |
| Reserve last remaining item | Overselling inventory | Atomic invariant on write | Transaction/conditional write |
| View view counts, likes | Counts update slightly behind | Eventual | Async aggregation |
| Confirm payment | Shows paid without authoritative status | Clear state workflow and truth source | Status verification and idempotent processing |

Distinguish **data that may be stale** from **decisions that may be wrong**. A product page saying "in stock" from cache can serve as guidance, whereas checkout must verify authoritatively before committing.

## 8. Reducing Latency Without Sacrificing Necessary Guarantees

### 8.1. Colocate Critical Processing Near Authoritative Data

If most consistency-sensitive steps operate within one domain, colocating compute and database reduces coordination RTTs. Place read-only replicas in distant regions for lag-tolerant queries.

Adding replicas near users does not speed up all reads and writes simultaneously: if writes require cross-region confirmation, writers still pay inter-region RTT.

### 8.2. Tier Consistency Requirements by Endpoint

An API contract might explicitly specify:

~~~text
GET  /products/{id}          → may read cache/replica
GET  /me/profile             → session read-your-writes
POST /orders                 → enforces order placement invariants
GET  /analytics/summary      → bounded lag per reporting SLO
~~~

Document consistency levels **in the data usage contract**, not just internal design notes. Consumers need to know whether results may lag or represent provisional state.

### 8.3. Versions and Tokens to Check Replica Catch-Up

Attach a version or log sequence number to committed writes. If a read requires at least `v42`, the read layer can:

1. Try the nearest replica.
2. Check whether the replica has applied at least `v42`.
3. If not, wait within the latency budget, route to a fresher source, or return status per policy.

Tokens work only if the backend validates version order and enforces catch-up accurately. Generating client-side timestamps and comparing them across servers does not prove update order.

### 8.4. Caches and Invalidation

Caches lower read costs while adding another staleness layer:

~~~text
Client → CDN / app cache → read replica → authoritative store
~~~

Each layer needs TTL, invalidation, refresh, and fallback policies. For sensitive data like revoked permissions, cache strategies must match risk tolerance and propagation SLAs.

**Cache TTL** is not an end-to-end staleness promise if upstream data was already stale or refresh paths are unreliable.

### 8.5. Separating Read and Write Paths Deliberately

Systems can use read models, materialized views, or CQRS for fast queries while mutating commands route through authoritative write models.

This introduces projection update lag; handle retries, duplicate events, update ordering, and monitor projection lag. Never assume "using events means views update instantaneously".

### 8.6. Batching, Asynchrony, and Trimming Network Round Trips

Minimize request/response hops, batch where suitable, and offload non-critical work asynchronously. Critically, never report "success" meaning business completion when work was merely queued.

Distinguish response states clearly:

~~~text
202 Accepted        Request accepted for later processing
PROCESSING          Asynchronous task in progress
CONFIRMED           Business preconditions verified
FAILED              Task failed or could not be confirmed
~~~

HTTP status codes are just one representation; business statuses and API contracts must align on what the system actually confirmed.

## 9. Design Example in a Spring Boot Service

Suppose a system has a primary database and a read replica. A service layer selects the read source based on operation type:

~~~java
public interface CustomerReader {
    CustomerView findById(String customerId);
}

// Adapter hitting the authoritative source for requests needing fresh data.
public final class PrimaryCustomerReader implements CustomerReader {
    private final CustomerStore primary;

    public PrimaryCustomerReader(CustomerStore primary) {
        this.primary = primary;
    }

    @Override
    public CustomerView findById(String customerId) {
        return primary.load(customerId);
    }
}

// Adapter permitting nearby replica reads when business rules tolerate staleness.
public final class ReplicaCustomerReader implements CustomerReader {
    private final CustomerStore replica;

    public ReplicaCustomerReader(CustomerStore replica) {
        this.replica = replica;
    }

    @Override
    public CustomerView findById(String customerId) {
        return replica.load(customerId);
    }
}

// Application service choosing policy per use case.
public final class CustomerQueryService {
    private final CustomerReader primaryReader;
    private final CustomerReader replicaReader;

    public CustomerQueryService(
            CustomerReader primaryReader,
            CustomerReader replicaReader) {
        this.primaryReader = primaryReader;
        this.replicaReader = replicaReader;
    }

    public CustomerView readForCurrentUser(String id) {
        return primaryReader.findById(id);
    }

    public CustomerView readPublicPreview(String id) {
        return replicaReader.findById(id);
    }
}
~~~

This example shows **consistency choice belongs to the use case** while data routing belongs in adapters. It does not prove primary reads are always linearizable across all transactions: verify database settings, isolation, transactions, failovers, and read routing. For read-your-writes across multiple deployments, version tokens or session routing may also be needed; the two adapters above illustrate only the structural split.

### Writing an Explicit Contract for an Operation

Example specification for a profile read API:

~~~text
Endpoint: GET /me/profile
Guarantee: Read-your-writes for profile updates that returned CONFIRMED.
Latency target: p95 < 200 ms within target deployment region.
Fallback: If replica lags behind, query primary within time budget.
Over budget: Return temporary status/error per API contract.
Observability: latency p95/p99, primary/replica route, replica lag.
~~~

Thresholds here illustrate how to formulate SLOs; teams choose concrete numbers from real needs and measurements.

## 10. Measuring Trade-Offs in Practice

Never evaluate policies from configuration parameters alone. Measure both **latency** and **data accuracy/freshness** across representative flows.

| Metric | Question Answered |
| --- | --- |
| Read latency P50/P95/P99 | How fast are queries on median and in the tail? |
| Write ACK latency P95/P99 | How long do writes wait under current durability/replication policy? |
| Replica lag (time/sequence) | How far behind the source do replicas typically and maximally lag? |
| Stale read rate | What fraction of reads return older versions per test probes? |
| Read-your-writes violation rate | How often do sessions fail to see their own confirmed writes? |
| Conflict/reconciliation count | How many updates require conflict resolution or resync? |
| Timeout and retry rates | Does waiting for consistency cause timeouts or load amplification? |
| Primary/replica traffic split | Does the read path genuinely offload primary and cut RTT? |
| Business invariant violations | Did oversells, wrong state confirmations, or invalid grants occur? |

Where the database exposes native replication lag metrics, combine them with synthetic read/write probes. An "average lag" hides P99 lag spikes; break measurements down by region, query type, and time.

### Test Scenario

Suppose choosing between two read setups:

- **Option A:** route all profile GETs to primary.
- **Option B:** GET from nearest replica, routing recent writers to primary or waiting for version catch-up.

Test procedure:

1. Run a representative concurrent read/write workload; capture P50/P95/P99.
2. Immediately after every confirmed write, issue a GET and log the returned version.
3. Introduce controlled replica lag to verify fallback under healthy connectivity yet heavy load.
4. Compare read-your-writes violations, primary load, cost, and user experience.
5. Choose based on SLOs and business invariants; document the trade-off in an ADR.

This validates **runtime behavior**, distinct from network-partition fault tests.

## 11. Misconceptions to Avoid

### "Without partitions, every replica holds identical data"

False. Propagating and applying records takes time even on healthy networks. Replica lag, cache lag, and asynchronous updates occur routinely in healthy systems.

### "Eventual consistency means wrong data"

Not necessarily. Data may lag behind the source within policy-defined windows. That fits low-sensitivity displays well, while remaining unsuitable for critical transactional decisions.

### "Enabling quorum `R + W > N` automatically gives strong consistency"

Insufficient. Quorum intersection alone does not ensure write ordering, race protection, stale-failover safety, or linearizable reads. Understand your datastore's exact protocol guarantees.

### "Leader reads are always strong, replica reads are always weak"

No universal rule applies. Leaders vary in guarantees; followers may support consistent reads via tokens, read indexes, or catch-up waits. Read each engine's documentation and semantics.

### "Lowest latency must always be priority number one"

False for operations where stale reads cause severe harm: funds transfers, oversell prevention, permission checks, payment states. The goal is **meeting latency targets while upholding required business guarantees**.

### "Strong consistency means nothing can be asynchronous"

False. Writes and invariant-bearing decisions can be synchronous/strong while notifications, search indexes, and analytics update asynchronously. One product routinely combines multiple policies.

### "Raising timeouts solves the trade-off"

Longer timeouts sometimes let replicas catch up, at the cost of tail latency and held resources. You need explicit fallback, error, and load-limiting policies; no timeout substitutes for versioned ordering design.

## 12. Decision Framework for Architects and Engineers

When adding a replica, cache, or deployment region, answer sequentially:

1. **What is being read/written?** Identify the entity, operation, and transaction boundary.
2. **What happens if data is stale?** Minor display quirk, or broken invariant and real harm?
3. **What is the minimum required guarantee?** Linearizability, transaction isolation, read-your-writes, monotonic reads, bounded staleness, or eventual consistency?
4. **How is data replicated?** Single leader, multi-leader, quorum, async replication, cache, or materialized view?
5. **Is cross-region communication required?** Placement of clients, services, primary, replicas, and RTT count on the critical path.
6. **What is the realistic latency budget?** Target P95/P99, timeouts, and error behavior when guarantees cannot be met.
7. **How are violations measured?** Version tokens, invariant checks, replica lag, stale read rate, and business errors.
8. **How do we adapt when requirements change?** Per-endpoint policies and review triggers.

Write a concise decision summary:

~~~text
Operation:       Confirm inventory reservation
Correctness:     Never confirm beyond available stock
Guarantee:       Atomic conditional write at authoritative source
Latency budget:  Per checkout SLO, measure p95/p99
Replica reads:   Informational stock browsing only
Fallback:        Do not confirm order if invariant cannot be verified
Revisit:         When load/cost/latency crosses agreed thresholds
~~~

## 13. Case Exercises

**Exercise 1.** A user updates their email, the write API returns 200, yet the immediate next GET returns the old email. There is no network outage. What likely happened, and which experience guarantee should be protected?

*Hint:* GET may have hit a read replica that has not yet applied the write. Consider read-your-writes and verify when the API may report update success.

**Exercise 2.** A news platform serves millions of article reads whose content changes infrequently and demands fast multi-region display. What should be considered?

*Hint:* Nearby replicas, CDN/caches, and invalidation. Accept bounded staleness with explicit policies for retracted articles or urgent corrections.

**Exercise 3.** `N=3, W=2, R=2`. Can you claim every GET is linearizable?

*Hint:* Not yet. Quorum overlap is only one piece; check read/write protocols, versioning, concurrent writes, membership changes, and actual engine semantics.

**Exercise 4.** Analytics data may lag 10 seconds, yet endpoint p99 is high due to querying a remote node. Propose how to measure and improve it.

*Hint:* Define how bounded staleness is enforced; use nearby replicas/projections, monitor P99 lag, inspect RTT, and compare against latency targets.

## 14. Summary

Even while a distributed system operates normally, replicas incur synchronization delay and confirming the latest state requires extra coordination. **PACELC** frames the complete question: beyond choosing Availability vs. Consistency under partitions, systems must weigh **Latency vs. Consistency when no partition exists**.

No single mode fits all data. Pragmatic systems pair fast reads where staleness is tolerable, read-your-writes after user edits, and atomic writes or consensus for business invariants. Base decisions on **data semantics, impact of staleness, P95/P99 latency, replica lag, and empirical verification**, rather than guessing between "strong" and "eventual".
