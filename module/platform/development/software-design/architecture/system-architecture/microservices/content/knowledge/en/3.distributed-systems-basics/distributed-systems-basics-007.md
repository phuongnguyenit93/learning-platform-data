# CAP Under Network Partitions and Limits of Interpretation

> **Context:** Software Design Architecture → System Architecture → Microservices → Distributed Systems Fundamentals.
>
> **Goal:** understand what CAP actually states, why network partitions force a trade-off between two specific properties, and how to apply that insight when designing data and business workflows in microservices systems.

## 1. What Problem Does CAP Address?

A distributed system commonly places data replicas across multiple nodes or regions to handle load, tolerate hardware faults, and serve nearby users. Nodes must exchange messages to know which values were written, who may write, and which results to return.

Normally, nodes communicate reliably. Yet networks can drop packets, suffer one-way connectivity loss, stall abnormally, misroute, or split into groups unable to communicate. That condition is called a **network partition**.

Consider a simple datastore holding remaining inventory across three replicas A, B, and C:

~~~text
                     Before the fault
                  A  <-->  B  <-->  C
                  |       data: 10         |
                  
                   When network is partitioned
              [ Node A ]   X   [ Node B <--> Node C ]
                 group 1             group 2

              User X               User Y
                  |                    |
                  v                    v
            write/read at A      write/read at B or C
~~~

Suppose a user in group 1 receives confirmation of purchasing one item. Another user in group 2 immediately checks stock, yet group 2 cannot learn about the purchase just confirmed in group 1. If both sides keep answering from local data, they can return results inconsistent with a single coherent history. If one side waits or rejects operations until communication resumes, users on that side lose the ability to complete operations in time.

This is the core of the **CAP theorem**: during a partition preventing participating nodes from communicating, a system cannot simultaneously guarantee both **consistency (in the strong CAP sense)** and **availability (as defined by CAP)** for all affected operations.

CAP is a theoretical boundary of distributed systems. It is not a trio of checkboxes that development teams toggle at will.

## 2. The Three Letters C, A, and P Must Be Understood Accurately

### 2.1. C — Consistency: A Single-Copy Observable History

**Consistency in CAP is typically interpreted as linearizability**: every read/write operation appears to take effect atomically at some point between its start and completion; all operations align with a single total order that respects real-time ordering between non-overlapping operations.

Picture a system with variable `X`, initially `X = 0`:

~~~text
Time -------------->

Client 1: WRITE X=1 ------- receives SUCCESS
Client 2:                             READ X ------- must observe 1 or newer value
~~~

If Client 2's read **starts after** Client 1's successful write **finished**, a linearizable system cannot return the stale `0` unless a valid newer write replaced it.

If two operations overlap in time, multiple valid orderings may exist. Linearizability does not mean every replica holds identical bytes every microsecond; the requirement is that **responses returned to clients** match a history as if only one authoritative copy existed.

Note: C in CAP is **not synonymous** with C in database ACID. ACID Consistency means transactions preserve defined database integrity constraints; CAP Consistency refers to an ordering and visibility guarantee across distributed nodes.

### 2.2. A — Availability: Every Non-Failing Node Must Respond to Valid Operations

In the CAP model, **availability** requires that every request sent to a **non-failing** node eventually receives a **non-error, valid response for that operation**, rather than hanging indefinitely or failing solely because it cannot coordinate with another partition.

If one side of a partition is alive yet refuses writes for lack of quorum, that system has sacrificed A under CAP's definition for that request, even if it responds rapidly with HTTP 503.

Distinguish clearly:

- **CAP availability:** theoretical property that "every valid request to a non-failing node is served".
- **Service availability / SLA / SLO:** percentage of successful requests, such as 99.9% over a window; also depends on practical timeouts, load, application bugs, operations, and success definitions.
- **Responsiveness / latency:** how fast responses arrive. CAP makes no promise like `p95 = 100 ms` or a 2-second timeout.
- **Node health:** a running process does not guarantee business operations can succeed.

A well-run service with high uptime can deliberately choose CP behavior during partitions; "CP" does not mean a service is always slow or frequently down.

### 2.3. P — Partition Tolerance: Partitions Are a Condition Design Must Face

**Partition tolerance** means the system continues to be analyzed when messages between node groups can be arbitrarily lost or delayed in the model. For distributed systems communicating over real networks, you cannot prove the network will never fail. Thus P must be treated as an expected fault assumption, not an optional configuration "feature".

A partition differs from a node crashing completely. Node A may remain healthy and serve users while unable to reach B and C. This is tricky because **both sides believe they are still alive** and want to keep making decisions.

Timeouts alone cannot reliably distinguish "the other side is dead" from "the other side is alive on a very slow network". Real systems set deadlines and use quorums/leaders/fencing to decide which operations are safe; never assume an expired timeout stopped the old session from executing.

## 3. Why Cannot C and A Both Hold During a Partition?

Consider two replicas A and B storing `X = 0`. When the network splits, A and B cannot exchange messages.

~~~text
Replica A                         Replica B
   X=0                                X=0
    |                                  |
    |    Network severed A <-> B       |
    X==================================X
    |                                  |
Client 1: WRITE X=1                   |
    |                                  |
    | returns SUCCESS                  |
    |                         Client 2: READ X
    |                                  |
    |                         B did not receive WRITE
    |                                  |
    |                         What can B return?
~~~

Suppose Client 1's `WRITE` succeeded **before** Client 2 began `READ`. If B returns `X = 0`, the system violates linearizability: the user observes history going backward prior to a completed operation. If B wants the latest value yet cannot reach A, B must wait, decline to serve, or find other proof to answer safely. Then B no longer satisfies availability under CAP.

For both A and B to keep serving operations throughout an arbitrary partition, one side risks returning results incompatible with a single history. No protocol can eliminate that contradiction for general reads/writes when communication is severed.

**Key distinction:** this conflict arises between the two guarantees *when a partition actually affects the operation*. Without a partition, many systems provide both linearizable results and high responsiveness. The theorem does not claim a system may only ever possess two out of three traits on ordinary days.

## 4. CP Behavior: Preserving Consistency, Possibly Rejecting Some Requests

A system is commonly called **CP** when, during a partition, it refuses to return results violating its committed linearizability guarantee. It may block or reject certain operations on nodes lacking authority to confirm shared state.

Example of a three-replica cluster using a leader and majority quorum:

~~~text
N = 3: A, B, C
Majority quorum = 2 of 3 nodes

When partitioned:
    Group 1                Group 2
      [A]           X     [B] <--> [C]
     1/3 nodes                 2/3 nodes

A: no quorum             B,C: can reach quorum
=> cannot safely         => can continue confirming
   confirm new writes       new writes per protocol
~~~

With a properly designed consensus/replication protocol, B–C can keep accepting writes while holding a valid leader. Node A must reject or defer operations it cannot prove safe; if A still serves older data, the API must **explicitly mark it as a stale read with no linearizability guarantee**.

Merely setting `N = 3` and "`W = 2, R = 2`" does not automatically deliver linearizability. You must examine leader election, commit ordering, linearizable reads, membership changes, fencing tokens, stale-leader handling, and partition edge cases. Quorum intersection is a helpful intuition, not a replacement for the storage engine's consistency specification.

### 4.1. Practical Application: Inventory Reservation and Payment

Suppose only one unit remains in stock. Two regions lose connectivity with each other and each receives an order. If both allow deducting one unit from the same global inventory, the system can oversell.

If the required invariant is **never confirm sales exceeding allocated stock**, we can allow only the region with quorum to confirm reservations; the other region returns "cannot order right now", "pending confirmation", or asks to retry.

~~~text
Reserve 1 item
       |
       v
 Can verify latest state and commit safely?
       |                                  |
      Yes                                 No
       |                                  |
  Create reservation atomically     Do not confirm stock held
  and return CONFIRMED              Return PENDING / UNAVAILABLE
~~~

In practice, code still needs concurrency control, idempotency keys, transaction boundaries, and handling for payments processed with lost responses. CAP does not replace those correctness mechanisms.

### 4.2. CP Does Not Mean "The Entire System Must Halt"

With three replicas split 1–2, the majority side continues serving. With a 2–2 split or a cluster lacking quorum, neither side may accept writes. Operations independent of the partitioned data still run normally.

Depending on the model, the system can also:

- Permit reading stale state labeled **`stale`**, lowering the guarantee of that specific read.
- Route traffic to the region holding quorum if client-to-region connectivity remains intact.
- Use previously published read-only data for tasks not requiring freshness.
- Return an in-progress status instead of promising business completion.

Designs should declare explicitly which APIs maintain strong consistency and which allow relaxed guarantees.

## 5. AP Behavior: Continuing Service While Split, Accepting Divergent Data

A design is commonly called **AP** when surviving nodes on both sides of a partition continue accepting and answering operations even without guaranteeing a global linearizable order.

For example, each region lets users add items to a favorites list:

~~~text
Initially: favorites = {A}

Region 1: add B -> {A, B}
                     \
                      \    network partitioned
                      /
Region 2: add C -> {A, C}

After network recovers:
   merge via set union -> {A, B, C}
~~~

If data is modeled as a set with a suitable merge operator (e.g., an appropriate CRDT), both sides can converge without losing independent additions. However, item removals, access permissions, priority ordering, or exact counts may demand more complex models.

**Core point:** AP systems do not mean "wrong data is fine". They require **convergence policies** and clarity on which business properties may diverge temporarily.

### 5.1. Resolving Conflicts When Connectivity Returns

If both sides modify the same record, define how changes merge:

| Mechanism | Idea | What Requires Caution |
| --- | --- | --- |
| Last-write-wins | Pick one version by timestamp/version rule | Can silently drop updates; skewed clocks or timestamps may misrepresent business order |
| Domain-based merge | Combine changes using data semantics | Needs clear rules when two changes truly conflict |
| CRDT | Structures whose merge converges across duplicates, delays, and reordering within model assumptions | Does not fit all invariants; requires proper data type and semantics |
| Manual reconciliation | Preserve conflicting versions and ask owners/users to resolve | Adds UX, operational, and audit costs |
| Pre-split ownership | Pre-allocate quotas/escrows/ownership per region | Each region can spend only its granted share; needs rebalancing workflow |

Never treat "eventually consistent" as a complete answer without specifying: **eventual under what conditions, converging to what, within what timeframe, and protecting which invariants?**

### 5.2. Preserving Certain Constraints Even When Prioritizing Availability

Suppose total stock is 10 units, and the system **pre-allocates** reservation rights of 6 units to Region A and 4 units to Region B. During a partition, each region confirms reservations only within its assigned quota. Many local requests succeed while total allocation never exceeds the global limit.

The trade-off is that one region may exhaust its quota while the other has spare units yet cannot transfer them across a severed link. Quota pre-allocation fits some problems, without allowing unbounded arbitrary global mutations.

This example also shows **guarantees depend on the data model and operation type**. Local availability with a specific invariant can be achieved by constraining write authority, rather than treating every operation as a single global linearizable register.

## 6. Comparing Behavior During Partitions

| Aspect | Prioritizing Strong Consistency (CP) | Prioritizing Availability (AP) |
| --- | --- | --- |
| Node cannot reach latest authoritative side | Defer/reject operations it cannot prove valid | Serve local state per published consistency level |
| Concurrent writes on two sides | Coordination, quorum, or ownership prevents conflicting commits | Accept multiple updates, then reconcile/converge |
| User experience | May see `PENDING`, retry, or `UNAVAILABLE` | May see local success yet temporary/provisional state |
| Data after network heals | Replicas sync to accepted commit history | Propagate and merge diverged updates |
| Primary business risk | Some requests cannot finish during partition | Conflicts, stale reads, side effects of acting on unconverged data |
| Best suited when | Strict invariants, real-time ordering, or hard global limits apply | Provisional outcomes, mergeable ops, or reconciliation strategies exist |

This table describes **behavior of specific affected operations**, not permanent labels for an entire company, microservice, or all endpoints. One system can use strong consistency for reservations, eventual caches for catalogs, and queues for notifications. When components interact, evaluate correctness across the **entire workflow**, not just individual databases.

## 7. Common CAP Limitations and Misconceptions

### Misconception 1: "A system can only pick two of three: C, A, P"

This phrasing hides the critical condition **when a partition occurs**. When the network is healthy, systems can provide both available and linearizable responses. When a partition prevents an operation from knowing global state, you choose whether to prioritize C or A for that operation.

In real distributed systems, partitions can never be ruled out forever; claiming "pick CA, drop P" while deploying across hosts over a real network usually just means **assuming the network won't fail**. When that assumption breaks, the design still needs deterministic behavior.

### Misconception 2: "P means keeping the system running if a node crashes"

Network partitions and host failures are different fault models. P concerns defining behavior when live nodes cannot communicate; surviving node crashes also depends on replication, quorums, leader election, independent failure zones, durability, and recovery.

### Misconception 3: "CAP Consistency is the same as ACID Consistency"

ACID involves atomicity, invariant-preserving consistency, isolation, and durability of transactions. CAP usually concerns linearizability of distributed data objects. A database with internal ACID transactions does not automatically make all network read replicas linearizable. Conversely, a key-value store with single-key linearizable reads/writes does not automatically provide multi-record ACID transactions.

Also distinguish:

- **Strong / linearizable consistency:** responses behave like a single copy respecting real-time order.
- **Sequential consistency:** a global order exists preserving each client's order, not necessarily cross-client real time.
- **Causal consistency:** causally related operations are observed in causal order.
- **Eventual consistency:** if updates cease and sync conditions recover, replicas eventually converge.
- **Session guarantees:** read-your-writes, monotonic reads, etc., improve UX even without global linearizability.

These levels differ; do not collapse all of them into binary "C" vs. "no C" labels.

### Misconception 4: "AP means eventual consistency, CP means every operation is transactional"

AP often pairs with convergent models, yet claiming eventual consistency does not prove availability under all partitions. An eventually consistent service can still reject requests due to missing leaders, missing local replicas, security policies, or overload. Likewise, CP does not guarantee multi-table, cross-service, or atomic business workflows.

### Misconception 5: "CAP Availability = 99.99% uptime"

A 99.99% uptime system may reject requests in a minority partition to preserve consistency while still achieving high monthly success rates. The two concepts measure different things. Products still need latency SLOs, error budgets, recovery times, throughput, and pending-state handling.

### Misconception 6: "If we pick AP, adding retries will fix the data"

Retries cannot resolve semantic conflicts. Redelivered, late, or reordered messages can double-charge, mis-return stock, or overwrite newer updates. You need idempotency, versioning, deduplication, merge policies, and business reconciliation.

### Misconception 7: "CAP classifies an entire microservices system with one label"

A product has dozens of flows, and one service can expose endpoints with differing consistency levels. A single HTTP call between API Gateway and Payment Service lacks enough context to label "CP/AP"; first identify **which data objects are replicated, which operations share a total order, and what happens when communication between replicas breaks**.

### Misconception 8: "No partition means no trade-offs"

Even without partitions, systems trade stronger consistency for higher latency, or fast responses from nearby replicas for possible stale reads. CAP does not capture trade-offs across latency, throughput, storage cost, peak load, or maintenance complexity.

## 8. PACELC: Extending the Mindset to Normal Network Operation

A helpful complement to CAP is **PACELC**, framing two questions:

~~~text
If there is a Partition (P):
  trade off Availability (A) and Consistency (C).

Else (E) — when there is no partition:
  trade off Latency (L) and Consistency (C).
~~~

Suppose two replicas sit on two continents:

- Requiring synchronous cross-region write confirmation slows responses yet simplifies strong consistency guarantees.
- Allowing local writes or reading nearby replicas lowers latency while requiring explicit freshness or linearizability rules.
- If the remote region becomes unreachable, cross-region consensus operations may block while local operations proceed under different guarantees.

PACELC is a **framework for reasoning about trade-offs**, not an automatic measurement or rigid label for every system. Many databases allow tuning consistency per operation; request paths, quorums, topology, and data design decide real outcomes.

When choosing a datastore, read and test concrete guarantees: supported read/write levels, commit mechanics, multi-region replication, behavior on quorum loss, measured latency, and failover mechanics. Marketing labels like "CP/AP" are only a starting point.

## 9. Applying CAP to Microservices Architecture

### 9.1. Do Not Confuse Service Boundaries with Data Boundaries

A system may include Order, Inventory, Payment, and Catalog Services. CAP applies most directly to distributed, replicated state requiring coordination. For example:

~~~text
              Client
                |
                v
           API Gateway
                |
         +------+------+------------------+
         |             |                  |
         v             v                  v
    Order Service  Catalog Service   Payment Service
         |             |                  |
         v             v                  v
    Order Store   Replica/Cache      Payment Store
         |
         v
    Inventory Service -> Inventory Replica Group
         |
         v
    Event Broker -> Notification Consumer
~~~

You cannot glance at multiple boxes and conclude "microservices are AP". Examine each piece: how data is replicated, where clients connect, who decides writes, which links partition, and which responses count as success.

### 9.2. Orders and Inventory: Protect Invariants First

Suppose one unit remains in stock and two regions lose connectivity. The **business invariant** is never confirming two reservations for the same single unit.

A safe path is usually an authoritative data store with transactions or consensus protecting reservations. A region unable to verify must return an uncertain/unavailable status rather than confirming orders blindly.

If product requirements mandate accepting orders offline, **separate "accepting intent" from "confirming stock reserved"**:

~~~text
Receive request while offline -> ACCEPTED_FOR_PROCESSING
                                         |
                                    synchronizes
                                         |
                             Check stock & reserve safely
                               /                    \
                         CONFIRMED                REJECTED
~~~

Accepting processing intent improves intake availability, yet its business commitment is weaker than "stock reserved". APIs and UIs must clearly express that distinction.

### 9.3. Payments: Timeouts Do Not Prove Failure

Payment Service may commit a transaction before the response is lost. If Order sees a timeout and sends a new charge request with a fresh ID, the customer risks being charged twice.

Design approach:

1. Each payment intent uses one stable **idempotency key**; Payment defines clear key scope and retention.
2. On timeout, query transaction status by idempotency key or transaction ID; never assume failure automatically.
3. Transition Order to `PAID` only with valid evidence of payment processing.
4. Implement reconciliation, compensation/refunds, and handling for late or duplicate callbacks/events.
5. Separate `UNKNOWN`/`PENDING` from `FAILED` so users are not misled.

This is a **workflow** consistency and failure-handling problem. CAP explains why guaranteed answers are impossible under severed links; Sagas, outbox, idempotency, and reconciliation handle the rest of the business flow.

### 9.4. Shopping Carts and Favorites: Availability-First Candidates

Adding items to favorites typically lets users act offline and sync later using operation IDs and set-appropriate merges.

Shopping carts with quantities, deletions, promotions, and price validation are trickier than append-only sets. Specify whether delete beats add or vice versa, how quantity conflicts resolve, and ensure **checkout re-verifies prices and stock** upon ordering. Adding to a cart is not a promise that stock is held.

### 9.5. Catalogs and Read Content: Stale Reads Acceptable Depending on Context

Product catalogs, guides, images, and low-risk settings can use caches, CDNs, or read replicas with published lag bounds. Conversely, contract pricing, access permissions, or discontinued statuses may demand fresher guarantees depending on the product.

Document data age, invalidation, TTLs, update-failure behavior, and which stale data must never authorize financial decisions. If serving stale cache during an outage, treat it as the endpoint's **degraded consistency mode**, never claiming linearizability while freely reading stale copies.

### 9.6. Brokers and Async Messaging Do Not Automatically Make Systems AP

Publishing events via a broker decouples producer and consumer uptime, yet brokers themselves have replicas, leaders, partitions, retention, backpressure, and consistency rules. Producers may fail to publish; consumers may lag, duplicate, or process out of order.

To mitigate network breaks:

- Use transactional outbox to avoid committing DB state while losing corresponding events.
- Build idempotent consumers with bounded retries and dead-letter handling.
- Monitor queue depth, consumer lag, message age, and publish-to-apply latency.
- Clarify whether "event accepted" permits "workflow not yet complete".
- On recovery, drive replays and reconciliation from authoritative stores.

**Eventual consistency between services** does not mean every component or request is AP under CAP.

## 10. Case Analysis: One Remaining Item Across Two Regions

Suppose East and West regions both serve orders. One SKU has 1 unit left. Both regions receive purchase requests almost simultaneously, right as the sync link between regions drops.

**Requirement 1:** never oversell stock. **Requirement 2:** customers in both regions want to order immediately. These two demands conflict when one global stock unit requires coordination.

### Option A — Keep One Authoritative Region

~~~text
   East Region                West Region
   request A                  request B
       |                          |
  owner/quorum             cannot reach owner/quorum
       |                          |
   confirms order          cannot confirm yet
~~~

Prioritizes exact reservation accuracy. One side may reject/wait or reroute client traffic to the authoritative region if client connectivity allows. Appropriate when overselling carries high cost.

### Option B — Both Sides Confirm Sales

Both see stock = 1 and both deduct 1. When connectivity heals, 2 confirmed orders exist for 1 item. If customers were promised "order confirmed", this violates business invariants; post-hoc reconciliation must cancel/compensate one order. You cannot disguise that violation by calling it "eventual consistency".

### Option C — Accept Orders Pending Confirmation

Both sides accept purchase intent and return a tracking code clearly stating "verifying availability". When sync resumes, the authoritative inventory store decides which order confirms. **Intake** availability stays high, while **immediate business completion** is deferred.

### Option D — Pre-Allocate Reservation Quotas

With multiple SKUs and sufficient stock, each region can be pre-allocated a share of reservation rights. Each region confirms only within its quota. This reduces cross-region dependency during partitions, though one region may exhaust its quota while another has surplus unable to transfer until connectivity returns.

**Lesson:** Under the single goal "website keeps working if the network drops", there are multiple ways to define success. Separate "request received", "intent recorded", "stock reserved", and "payment captured" because each promise carries different data guarantees.

## 11. Choosing Trade-Offs per Operation Type

Instead of labeling the entire system, build a decision table per **command, query, and invariant**:

| Operation | Correctness to Preserve | Reasonable Partition Response | Consequences to Disclose |
| --- | --- | --- | --- |
| Reserve scarce stock | No two orders claim the same unit | Commit only with authority/quorum; else `PENDING`/`UNAVAILABLE` | May reject or delay confirmation |
| Capture payment | No double charge; evidence-backed state | Idempotency, status query, reconcile; never guess | `UNKNOWN`/`PENDING` may appear |
| Browse catalog | Short lag permitted per policy | Serve appropriate replica/cache | Stale data possible |
| Add to favorites | Independent actions mergeable | Write locally and sync/merge | Updates may appear late on other devices |
| Send notifications | Avoid duplicate sends where needed without breaking core txn | Queue, retry, deduplicate | Notifications may be delayed |
| View analytics dashboard | Near-real-time numbers acceptable | Read latest snapshot with timestamp | May exclude newest transactions |
| Security permission change | Revoked access must take effect per risk policy | May fail closed if latest permissions cannot be verified | Some actions blocked during outages |

This table is a design example, **not a universal rulebook**. Security policies vary in freshness demands; even catalog views may need blocking if pricing or legal compliance data is excessively stale.

### 11.1. Decision Questions

1. **Which data object?** Order record, balance, quota, cart, or cache? How many replicas exist and who may write?
2. **Which invariants must never break?** No double charges, no overselling, no unauthorized access, or convergence only?
3. **What is promised when returning SUCCESS?** "Request received" differs from "completed"; HTTP 202/200/201 must match real semantics.
4. **During prolonged partitions, who continues?** Majority nodes, data-owning region, or all regions within pre-allocated quotas?
5. **If returning stale data, what are max staleness and UX?** Which session guarantees, versions, timestamps, or degraded labels apply?
6. **If both sides write, how do conflicts merge?** Are unresolvable conflicts possible, and who reconciles them?
7. **When a response is lost, did the request execute?** Are idempotency keys, pending states, status lookups, and deduplication implemented?
8. **Once connectivity heals, what do we verify?** Did data converge, were events missed, are stale writers fenced, and are queues draining?

## 12. Architectures and Protocols Implementing These Choices

### 12.1. Quorums and Leaders

Consensus/leader-based replication determines which group can commit operations in an agreed order. Systems must prevent an old leader from continuing to write after losing authority, using terms, epochs, or fencing tokens per platform mechanics.

Majority quorums prevent two isolated groups from both committing conflicting histories, yet require understanding fault tolerance limits, topology, and failure scenarios. Test **both reads and writes**: reading from a lagging replica may not be linearizable even when writes commit safely.

### 12.2. Idempotency, Deduplication, and Uncertain States

A request may execute successfully while its response is lost. For safe retries, clients reuse the same idempotency key and the server returns the recorded outcome for that business intent per an explicit contract.

~~~text
Client                         Payment
  | POST /charge (key=K)          |
  |------------------------------>|
  |                               | charged & recorded K
  |             [response lost]   |
  X                               |
  | POST /charge (key=K)          |
  |------------------------------>|
  |                               | finds K already processed
  |<------------------------------|
  | returns status of txn K       |
~~~

Never rotate keys while retrying the same payment intent. Key records must persist long enough for business rules and never live solely in one volatile replica's RAM. Also prevent reusing a key for a different payload.

### 12.3. Outbox, Events, and Reconciliation

If a local transaction commits yet publishing to the broker fails, other services may never learn of the change. Transactional Outbox couples event recording to the business data's local commit. A dispatcher sends later; consumers still must be idempotent because events can be redelivered.

Reconciliation audits differences between authoritative stores and read models or downstream systems, repairing states or routing discrepancies to incident queues. It is essential for multi-service workflows and cannot be replaced by merely declaring "eventual consistency".

### 12.4. Caches, Stale Reads, and Data Versions

To keep serving queries during partitions, use TTL caches, read replicas, or local snapshots. APIs should document freshness characteristics and avoid using stale results for decisions requiring latest truth.

Attach versions/ETags, source timestamps, or cache policies; on writes, use version conditions to catch concurrent modifications where the model allows. A local replica version check **does not resolve** conflicts across two disconnected regions, so ownership/quorum or merging is still required.

## 13. Testing CAP Under Realistic Network Faults

To verify a system truly honors its commitments, merely testing "kill one pod" is insufficient. Simulate **live nodes whose communication is severed or flaky**. Test setups can use network fault injection, fault-injecting proxies, network policies, or staging chaos tests suited to the platform.

### 13.1. Minimal Test Suite

- Split a 3-replica cluster 1–2; send reads/writes to both sides. Verify the unprivileged side does not confirm operations violating strong consistency guarantees.
- Split 2–2 or sever access to quorum; measure timeouts, retries, and user-facing states.
- Send a successful `WRITE` on the quorum side, then `READ` via another access path; verify freshness against published consistency rules.
- Simulate losing the response **after server commit**; verify retrying with the same idempotency key creates no duplicate transaction.
- Deliberately revive an old leader after failover; verify fencing/term checks block invalid writes.
- For diverged-allowed data, write conflicting updates on both sides; heal the network and verify merge rules lose no expected updates.
- Simulate duplicate events, reordering, queue lag, and dead letters; verify final state and reconciliation.
- Measure transition time to degraded mode, recovery time, p95/p99, error rate, overdue `PENDING` tasks, and remaining data discrepancies.

### 13.2. Evidence to Record

Do not merely log "test passed"—capture partition topology, operations and timeline, request IDs/idempotency keys, replica/leader states, commit indexes or versions, corresponding logs/traces, user responses, and post-recovery reconciliation checks.

A valuable CAP test demonstrates **which guarantee held and which operations lost availability or relaxed consistency**, rather than merely showing pods restarted.

### 13.3. Production Observability

Track signals matching chosen trade-offs: quorum loss, leader changes, replication lag, stale read rate, conflict rate, manual merge counts, retry rates, duplicate commands, consumer lag, `PENDING` durations, and recovery costs. Alert on business impact (unconfirmed orders, indeterminate payments, overly stale access permissions), rather than only CPU or running pod counts.

If you deliberately choose CP for critical operations, returning errors upon losing quorum can be **the right behavior to protect data integrity**. Even then, operational alerts and recovery plans are required; never disguise those failures as "100% available".

## 14. Summary of CAP's Essence

- **CAP Consistency** means single-copy behavior respecting real-time ordering (linearizability); it is not synonymous with ACID Consistency.
- **CAP Availability** requires non-failing nodes to serve valid operations; it is not merely fast HTTP responses or monthly uptime percentages.
- **Partitions** occur when live nodes cannot reliably exchange messages. Real systems must plan for them.
- **When a partition affects an operation, C and A cannot both be guaranteed in the CAP sense.** Preserve C by rejecting/deferring operations, or preserve A by accepting weaker consistency with convergence/reconciliation mechanisms.
- **Behavior depends on specific data objects and operations.** Never slap a blanket CP/AP label on an entire microservices architecture while ignoring data boundaries, user promises, and real faults.
- **CAP does not capture all trade-offs.** During normal operation you still trade off latency vs. consistency (PACELC), and always need timeouts, retries, idempotency, Sagas/outbox, security, observability, and recovery.
- **Start from business invariants**: what must never be wrong, what can wait, what can display stale data, and what can converge after connectivity returns.

### Self-Check Questions

1. Two replicas cannot communicate. A confirms `WRITE X = 5`; then B is queried for `X`. Why cannot B both answer from stale local data and claim linearizability?
2. A service returns HTTP 503 immediately upon losing quorum. Does that fast response satisfy CAP availability? Why or why not?
3. If two regions receive orders for a single remaining item, how does distinguishing "request received" from "stock reserved" change the business promise?
4. Why does a database supporting ACID transactions not suffice to conclude all its read replicas are linearizable?
5. Under normal network conditions, reading from a nearby replica to cut latency introduces what trade-off omitted by "pick two of three"?
6. Design two endpoints: one reserving stock and one saving favorites. Specify consistency levels, partition behavior, retry handling, recovery, and UI states for each.

A CAP decision is complete when the engineering team can answer: **"If the network splits right in the middle of a submitted user action, what exact response will the system return, which invariants hold, and how will unfinished work be repaired or completed once the network heals?"**
