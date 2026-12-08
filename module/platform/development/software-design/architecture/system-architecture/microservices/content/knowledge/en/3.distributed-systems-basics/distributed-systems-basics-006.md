# Data Consistency Levels and Eventual Consistency

## 1. Context: Why Must Microservices Be Explicit About Consistency?

In a monolithic application, an operation can read and update multiple tables inside a single database transaction. Once capabilities are split into microservices, each service usually owns its own data; network calls, messages, and replicas no longer update at the exact same moment. A user may place an order successfully yet not see the new order in order history immediately; stock may be reserved in the ordering system while the search index still shows the old quantity for several seconds.

This delay is not necessarily a bug. It becomes a problem when the system **promises a stronger consistency level than it actually delivers** or when the business cannot tolerate data divergence.

The design question is: **For each piece of data and each operation, how long can users observe stale state, which invariants must always hold, and how will the system behave while replicas are not yet synchronized?**

Learning objectives:
- Distinguish consistency from business-rule correctness, transaction isolation, and data durability.
- Understand common guarantees: linearizability, sequential consistency, causal consistency, eventual consistency, bounded staleness, and session guarantees.
- Analyze how sync/async replication, read replicas, events, caches, and networks shape user observations.
- Design business flows that tolerate in-progress states, delayed/duplicate/out-of-order events, retries, and reconciliation.
- Choose consistency levels using invariants and measured evidence rather than applying a blanket "strong" or "eventual" label to the whole system.

**Guiding Principle:** There is no requirement for all data in a system to share the same consistency level. Available balance, transaction limits, shopping carts, search indexes, view counts, and confirmation emails can require very different guarantees.

## 2. Foundational Concepts to Distinguish

### 2.1. Authoritative State, Replicas, and Observation Views

- **Source of truth:** Where authoritative state and invariants for a data item are decided. For example, Inventory Service governs available quantities for each SKU.
- **Replica:** A copy synchronized from elsewhere to scale reads, tolerate faults, or serve geographic regions.
- **Read projection / materialized view:** Data transformed for querying, such as an order summary table on a profile page. It may update after the source of truth commits.
- **Cache:** A copy governed by expiration or invalidation policies. Stale caches can appear even when the backing database enforces strong reads.
- **Observation:** The outcomes a client sees over time. A consistency level is a contract specifying which read/write histories are permissible to observe.

A simple visualization:

    10:00:00.000  Service A writes order status = PAID to owned storage
    10:00:00.020  A's transaction commits successfully
    10:00:00.035  A publishes OrderPaid event into stream
    10:00:00.120  Service B updates order history read model
    10:00:00.150  Client reads B and sees PAID

Between 20 and 120 ms, A has already confirmed the new state while B may still display the old state. Numbers are illustrative; actual lag also depends on queues, networks, retries, errors, and load.

### 2.2. Consistency Is Not Equivalent to Correctness

In distributed systems theory, "consistency" usually refers to **the ordering and recency of observed values**. In ACID, the **C — Consistency** refers to a transaction moving a database from one valid state to another per defined constraints. The two meanings are related but **not identical**.

For example, an application can offer linearizable reads returning stock `-3` if it allows invalid operations to commit. Reading the "latest" value does not fix missing oversell checks. Conversely, a projection lagging by a few seconds can serve analytics dashboards fine, provided money-critical operations use the source of truth for decisions.

Also distinguish:
- **Isolation:** How concurrent transactions affect and observe one another inside a datastore.
- **Durability:** Whether committed transactions survive crashes/restarts per the storage engine's commitment.
- **Availability:** Whether the system returns valid responses when requested.
- **Consistency model:** Rules governing values and orderings visible to reads and writes.

A database supporting ACID transactions does not automatically ensure every replica or read model in the system shares the exact same state immediately upon commit.

### 2.3. Data Freshness and Convergence

**Freshness** answers "How far behind the authoritative source is this value?" It can be measured by time since last update, version age, or event-stream lag. **Convergence** means replicas arrive at a compatible result under merge rules once new writes stop and synchronization completes successfully.

Never use "eventual" to imply "guaranteed synced within 5 seconds". Basic eventual consistency provides no fixed time bound; if you promise p99 lag under 2 seconds, you need **explicit SLOs, measurement, and violation handling**.

## 3. Viewing Consistency Levels Through Read and Write Behavior

Guarantees can be described along two dimensions: **global guarantees** across all clients and **session guarantees** for a single client or sequence of operations. Models do not strictly form a single linear hierarchy from weak to strong; causal consistency, bounded staleness, and session guarantees address different requirements.

### 3.1. Linearizability

A linearizable system allows picturing every successful operation as taking effect at **an instantaneous point** between its invocation and response. If writing `X=2` completed before a read of `X` begins, that read must return `2` or a value written later. It respects real-time ordering across non-overlapping operations.

Example:

    Client A: write(balance=90) --- returns success
                                      |
    Client B:                          +--- read(balance) => 90 or newer

If Client B starts reading **after** A receives confirmation of a successful write, returning the stale `100` violates linearizability for that object, assuming no other write reverted it to `100`.

Suitable for:
- Exclusive ownership control, locks, or remaining-seat counters requiring single-source decisions.
- Controlling available stock under strict invariants.
- Critical configuration updates or state transitions where stale reads cause dangerous decisions.

Trade-offs: typically requires inter-node coordination and explicit behavior during network partitions; latency and availability for certain operations can be affected.

**Note:** A transaction with `serializable` isolation is not automatically `linearizable` in real time. Serializability requires equivalence to some serial execution order of transactions; linearizability additionally enforces real-time ordering across non-overlapping operations. Combining both for transactions is known as strict serializability.

### 3.2. Sequential Consistency

Operations across all clients can be explained by **a single common sequential order** that preserves the program order of **each individual client**. However, that global order need not respect real-time order across different clients.

For example, A finishes a write and B starts reading afterward, yet B could still see an older value if the chosen serial explanation remains consistent with each client's local order. This distinguishes it from linearizability.

In practical application engineering, teams rarely rely solely on the label "sequential"; verify the exact scope, objects, and guarantees your datastore actually provides.

### 3.3. Causal Consistency

If operation B **causally depends** on operation A, anyone observing B must be able to observe A before or together with B per system rules. Independent, concurrent operations may be observed in different orders by different replicas.

Example:
1. A user publishes post P.
2. Another user reads P and writes comment C replying to P.
3. A client that sees C should not observe "a comment on a non-existent post" because P is absent from that client's view.

Causality is not mere timestamp proximity. The system must track or propagate dependency metadata, such as via versions, logical clocks, or database/protocol contexts. Without that tracking, processing events by arrival time does not guarantee causal consistency.

### 3.4. Eventual Consistency

If **new updates stop** and synchronization messages/mechanisms are delivered and applied successfully, replicas **converge** to a defined state. While synchronization is in flight, replicas may return different values and reads may see stale data.

Example:

    T0:      Product price at source of truth = 120
    T0+10ms: Search projection still = 100
    T0+2s:   Projection receives event, updates = 120

This is acceptable if search prices are purely informational and final checkout price is verified at Pricing/Checkout. Using the stale `100` to lock in a charge without verification applies the wrong consistency level.

**Conditions to state explicitly:** "Eventual" does not mean all errors self-heal. If messages are lost, consumers stall indefinitely, merges are non-deterministic, or records are erroneously deleted, data may fail to converge. You need delivery, retry, recovery, and reconciliation mechanisms matched to real commitments.

### 3.5. Bounded Staleness

A system may guarantee reads are never staler than **a time window K** or **a number of update versions** per a specific protocol. This strengthens "eventually right" regarding staleness bounds, without necessarily imposing a global linearizable order.

Example dashboard contract: "Maximum allowed update lag is 30 seconds; if lag cannot be verified, indicate stale status and never use results for payment decisions."

Distinguish **technical enforcement** by the data platform from **SLO targets**. Observing a p99 lag of 3 seconds does not prove every single read is strictly bounded to 3 seconds.

### 3.6. Session Guarantees

Users expect a stable experience within their own session even while global replication runs asynchronously:

| Guarantee | Meaning Within a Session | Example |
|---|---|---|
| **Read-your-writes** | After your own write succeeds, your subsequent reads do not see pre-write state | Edit profile name, refresh, still see new name |
| **Monotonic reads** | Once a session has seen a newer version, later reads do not revert to an older version | Switching replicas does not make an already-seen order "vanish" |
| **Monotonic writes** | Sequential writes from the same session apply in proper order | Update avatar A then B; B is not later overwritten by A |
| **Writes-follow-reads** | Writes based on previously read data are ordered after the updates the session observed | Replying to a comment the client already saw |

Example read-your-writes bug:

    09:00:00  POST /profile   → writes primary, returns 200
    09:00:01  GET /profile    → hits lagging replica, returns old name
    09:00:03  GET /profile    → replica catches up, returns new name

Remedies include reading from primary briefly, carrying session/minimum-version tokens, waiting for replica catch-up with a timeout, or temporarily displaying the just-written result in UI with clear status. Each option carries specific costs and risks.

## 4. Design Comparison Table

| Level / Guarantee | Permitted Observations | Where Valuable | What Must Be Clarified |
|---|---|---|---|
| Linearizable | Reads starting after write completes see that write or newer | Decisions on strict invariants | Object/transaction scope, partitions, latency |
| Sequential | Common order preserving each client's local order | Logical per-client ordering | Need not honor cross-client real time |
| Causal | Effect never seen before cause | Discussions, collaboration, dependent update chains | Causal tracking and merge rules |
| Eventual | Stale reads possible; converges once sync finishes | Search indexes, feeds, analytics, read models | No fixed convergence time guarantee |
| Bounded staleness | Staleness does not exceed committed threshold | Reports needing minimum freshness | Enforcement mechanism and breach behavior |
| Read-your-writes | Same session does not see state prior to its completed write | Profiles, carts, interactive edits | Session tokens, read routing, duration |
| Monotonic reads | Session never regresses to older version | Stable UI across replica switches | Tracking highest seen version |

**Do not treat this as a linear ranking scale**: linearizability is strong in real time, whereas causal and session guarantees constrain different relationships. Always state whether a guarantee applies to **a single key, a collection, a transaction, a service, or the entire system**.

## 5. Infrastructure Choices Creating Consistency Differences

### 5.1. Synchronous vs. Asynchronous Replication

**Synchronous replication:** A write waits for confirmations from a required number or majority of replicas before returning success. This reduces divergence among eligible replicas, yet does not automatically make all follower reads linearizable; read behavior depends on protocol, quorums, leader leases, and cluster membership handling.

**Asynchronous replication:** Primary acknowledges writes before followers receive updates. Follower reads can observe stale data, and if the primary fails right after acknowledging, newly elected replicas risk losing acknowledged writes unless failover preserves them.

**Questions to ask your datastore/design:** Where is a successful write durable? Which replicas may serve reads? Is read-after-write guaranteed? Can failover drop ACKed writes? Under partitions, which operations get rejected?

### 5.2. Leaders, Followers, and Quorums

Leader-based systems typically route writes through a leader and replicate to followers. To read the latest state in a leader model, you may need to read through the leader or verify leader validity; arbitrary follower reads can be stale.

In some quorum replication models with `N` replicas, `W` write acks, and `R` read responses, the condition **`R + W > N`** is often cited. This is merely an intuition about overlapping replica sets under **specific assumptions**; it does not guarantee linearizability in every system. Sloppy quorums, hinted handoff, version conflicts, concurrent writes, failure detection, and latest-version selection can invalidate naive conclusions.

For example, `N=3, W=2, R=2` ensures at least one node overlaps between read and write sets. Yet the application still must know how nodes/versions are selected, how writes are persisted, and whether conflict resolution matches requirements. **Never configure quorums solely from the formula while ignoring the specific datastore's documentation.**

### 5.3. Caches and Read Replicas

A strong primary still produces an eventual-consistency user experience when data passes through:
- Caches with unexpired TTLs.
- CDNs serving older documents or API responses.
- Read replicas lagging behind writes.
- Read models updated asynchronously from events.
- Browsers caching stale data or ignoring write responses.

Design **end-to-end consistency** across the real request path. Saying "our database is ACID" means little if the UI reads an uninvalidated cache.

### 5.4. Events and Read Projections (CQRS)

With CQRS, write and read paths can use distinct models. Typically:

    Client -> Command API -> Source of Truth -> Commit
                                             |
                                             +-> Event/Outbox
                                                  |
                                                  v
                                            Consumer
                                                  |
                                                  v
                                          Read Projection
                                                  |
    Client <- Query API <-------------------------+

The write path protects invariants inside a local transaction; the read projection updates asynchronously afterward. This neither requires event sourcing nor forces every CQRS query to be asynchronous.

Contracts should state: when a write returns success, **which part completed**, when projections may reflect new data, and how clients should handle intermediate states.

## 6. CAP and PACELC: Using Them Within Scope

### 6.1. What Does CAP State?

In a distributed data store subject to **network partitions**, CAP highlights the tension between:
- **C — Consistency:** Single-copy / linearizable consistency in the CAP sense.
- **A — Availability:** Requests reaching non-failing nodes must receive valid responses (not merely error pages) per the model.
- **P — Partition tolerance:** The system must account for network partitions splitting nodes so they cannot communicate.

During a partition, a design cannot simultaneously promise valid success responses everywhere and maintain that strong consistency across all sides. Systems either reject/block some operations to preserve consistency, or allow operations to proceed and reconcile conflicts per policy.

Do not over-extrapolate:
- "Microservices must pick AP" is false: choices can vary per operation and data item.
- "CA exists normally across partitioned networks without trade-offs" omits preconditions.
- "CP means the entire system halts on any failure" is an oversimplification.
- "CAP tells us everything about latency" is false: CAP does not fully explain trade-offs during healthy network operation.

### 6.2. What Does PACELC Add?

PACELC reminds us that **if there is a Partition (P), trade off Availability (A) and Consistency (C); Else (normal operation), trade off Latency (L) and Consistency (C)**.

For instance, waiting for cross-region write acknowledgment strengthens guarantees at the expense of response latency. Reading from a nearby read model cuts latency while accepting updates a few hundred milliseconds or seconds later.

This is a **mental framework**, not an automatic system classifier. Datastores expose diverse read/write modes and protocols; verify real behavior under specific configurations and fault scenarios.

## 7. Choosing Consistency Levels from Business Rules

A key criterion is the **business invariant**: a condition that must always hold within a decision boundary.

| Capability / Scenario | Invariant or Expectation | Commonly Suitable Choice |
|---|---|---|
| Deducting last remaining tickets | Never confirm sales exceeding permitted ticket count | Atomic decision at inventory authority; strong reads or tight pre-allocation |
| Recording payment | Never record the same transaction twice; status never regresses | Local transaction + idempotency + state machine; reconciliation |
| Displaying view counts | Seconds or minutes of lag acceptable | Eventual consistency; batched aggregation |
| Product search page | Results may lag, but checkout verifies price/stock | Eventual index + authoritative check before commit |
| Editing personal profile | Editor expects to see changes right away | Read-your-writes or explicit saved-state response |
| Revenue dashboard | Metrics need clear cutoff time and published lag | Snapshot / bounded-staleness SLO + timestamp |
| Friends list and comments | A comment should not appear before the post it references | Appropriate causal/ordering rules, or UI handling incomplete state |
| Distributed locks, leases | At most one valid owner at a time | Consensus/lease mechanism with fencing tokens and validity checks |

Important: **The entire system does not need linearizability to protect a single invariant.** You can use conditional writes at the rule-owning aggregate, optimistic concurrency, or quota pre-allocation while related screens and projections remain eventual.

### Distinguishing Display State from Decision Authority

Suppose a product page shows "1 left in stock" from a 2-second-old cache. That is acceptable if treated as **informational**, and the system re-verifies stock during reservation.

Conversely, if checkout trusts that cache to confirm "order placed", it can violate invariants even if the cache is only 100 ms stale. Low latency never substitutes for data authority.

## 8. Designing a Controlled Eventual Consistency Flow

Suppose an order flow involves **Order**, **Inventory**, and **Payment**. Each owns its data without a shared ACID transaction across all three.

### 8.1. Defining Explicit Business States

An illustrative flow:

    OrderCreated
         |
         v
    PENDING_RESERVATION
         |--- InventoryReserved ---> PENDING_PAYMENT
         |                               |--- PaymentSucceeded ---> CONFIRMED
         |                               +--- PaymentFailed ------> CANCELLING
         +--- InventoryRejected ----> REJECTED

    CANCELLING --(release reservation / refund if necessary)--> CANCELLED

This is **one possible model**, not a universal standard. States must capture what the business knows, what is pending, and what is recoverable. Do not report "Order complete" upon merely recording `OrderCreated`, unless the product contract explicitly defines what "accepted" guarantees.

### 8.2. Separating Local Commits from Cross-Service Effects

- Order commits the order in `PENDING` state inside Order's transaction.
- A reliable event or command requests Inventory to reserve stock.
- Inventory runs a local transaction to verify quantity and reserve; returns the outcome via message.
- Order updates state based on the result and requests Payment when appropriate.
- If Payment fails, the workflow releases the reservation or routes to controlled exception handling.

There is no "single transaction" spanning three services merely because an external API returns one HTTP status. Treat the workflow as **finite intermediate states**, each with an owner and recovery path.

### 8.3. Source of Truth per Data Item

| Data | Authoritative Service | Replicas Tolerating Lag |
|---|---|---|
| Orders and order status | Order | Profile order history, reporting |
| Stock availability and reservations | Inventory | "In stock" badges, search index |
| Payment transactions, confirmations, refunds | Payment | Order summary screens, analytics |
| Email/SMS delivery | Notification | Delivery status reports |

Consumers should never directly mutate tables owned by another service. Projections update via contracts, while invariant-bearing decisions consult the owning service or an authorized mechanism with equivalent guarantees.

## 9. Guaranteeing Event Emission: Avoiding the Dual-Write Problem

### 9.1. The Dual-Write Bug

This pseudocode has a flaw:

~~~text
BEGIN transaction
  UPDATE orders SET status = 'PAID' WHERE id = 42;
COMMIT
publish("OrderPaid", orderId=42);
~~~

If the process crashes between `COMMIT` and `publish`, the database holds a `PAID` order yet readers and other services never learn of the event. Publishing before commit flips the bug: an event can be emitted for a transaction that ultimately rolls back.

### 9.2. Transactional Outbox

A standard practice is **writing the business record and the outbound event record** within the same transaction of **one datastore**:

~~~sql
BEGIN;

UPDATE orders
SET status = 'PAID', version = version + 1
WHERE id = 42 AND status = 'PENDING_PAYMENT';

INSERT INTO outbox (
    event_id, aggregate_type, aggregate_id, event_type, payload, created_at
) VALUES (
    'evt-42-paid', 'Order', '42', 'OrderPaid',
    '{"orderId":42,"status":"PAID","version":5}', CURRENT_TIMESTAMP
);

COMMIT;
~~~

This is illustrative SQL, not verbatim syntax for every dialect. In production, verify the `UPDATE` affected-row count to ensure valid transition, generate unique event IDs, and insert into outbox only when a real business state change occurred. Do not derive `event_id` statically from `orderId` if an order can emit multiple events of the same type across valid transitions.

A separate publisher reads the outbox and dispatches messages. The publisher can succeed in sending and crash before marking sent, causing **duplicate emissions**. Thus outbox prevents losing events due to dual writes, yet **does not create end-to-end exactly-once processing**.

Requirements include:
- Claiming/locking rules for outbox rows when multiple publishers run concurrently.
- Bounded retries, backoff, lag monitoring, and error records.
- Deleting or archiving outbox rows only when recovery conditions are clear.
- Distinguishing "published to broker" from "applied by every consumer".

Outbox dispatching can use polling or change data capture (CDC) if infrastructure supports it. Business contracts should not depend on the specific transport mechanism.

## 10. Consumers Safe Against Duplicates and Out-of-Order Events

### 10.1. At-Least-Once Delivery and Idempotency

Messaging systems frequently redeliver after timeouts, reconnects, rebalances, or crashes. Consumers must handle duplicates safely within their effect scope.

A simplified pattern:

~~~text
onMessage(event):
    begin local transaction
        if processed_events already contains event.eventId:
            commit
            ack message
            return

        validate event schema and business transition
        update local projection or state
        insert processed_events(eventId)
    commit

    ack message
~~~

**Key insight:** Recording "processed" and mutating local data **must happen in the same local transaction** whenever possible; otherwise a crash window remains. The `processed_events` table needs a unique constraint on `eventId` within the appropriate scope; if two consumers race on the same ID, unique constraints or transaction locks must prevent doubled effects.

When the effect calls an external API (e.g., sending SMS or capturing payment), local transactions cannot span the external system. Use **idempotency keys**, request state tracking, careful retries, and reconciliation aligned with the provider's guarantees. End-to-end protocols usually achieve "effectively once" within defined bounds rather than absolute exactly-once across every boundary.

### 10.2. Message Ordering and Version Guards

A queue may guarantee order **within a single partition/key**, yet not across all keys, consumers, or replays/rehydrations. If events for one order arrive as:

    OrderStatusChanged(order=42, version=7, status=PAID)
    OrderStatusChanged(order=42, version=6, status=PENDING_PAYMENT)

A consumer blindly overwriting by arrival order will regress status back to `PENDING_PAYMENT`.

Read models can use **monotonically increasing per-aggregate versions**:

~~~sql
UPDATE order_projection
SET status = :status,
    source_version = :incoming_version
WHERE order_id = :order_id
  AND source_version < :incoming_version;
~~~

Depending on the case, handle missing records via conditional UPSERT. Also decide what to do when version 7 arrives without version 6: if events carry **full state snapshots**, skipping older versions may be fine; if events carry **sequential deltas**, wait/replay in order or rebuild from source.

Never rely on server timestamps to establish order when clocks may skew, unless your system has rigorously defined clock bounds and merge policies.

### 10.3. Deletions and Tombstones

If the source deletes an entity and a stale update event arrives afterward, the read model could "resurrect" deleted data. Use versions/sequences and tombstones, or replay-safe cleanup policies, to prevent resurrection.

When sensitive-data deletion is mandated, design tombstones to comply with retention and erasure policies; do not retain sensitive payloads indefinitely merely for synchronization.

## 11. Write Conflicts and Data Merging

Eventual consistency can produce **concurrent writes** when multiple replicas accept updates. A single-writer system serializing commands faces different conflict mechanics than a multi-primary system.

Strategies:

| Strategy | Description | Risk |
|---|---|---|
| Single writer/leader | All changes for a given key pass through a single coordinator | Reduced availability or added latency if leader fails |
| Optimistic concurrency | Write succeeds only if previously read version still matches | Client must handle conflicts/retries |
| Last-write-wins | A "newer" update wins per chosen timestamp/version | Can lose valid updates; vulnerable to clock skew |
| Domain-rule merge | Combines changes using business semantics | Requires defining associativity/commutativity and edge cases |
| CRDT | Data types whose merge operation converges under its model assumptions | Does not fit every invariant; structural and metadata overhead |
| Manual resolution | Humans or reconciliation workflows select the outcome | Latency, operational cost, requires audit trails |

**Example:** "Like" counts fit mergeable counters well. Remaining ticket count is a strict invariant *never oversell capacity*; you cannot simply sum updates and expect eventual consistency to enforce the cap. If multiple regions allocate tickets offline, pre-allocate quotas/escrows and define reclamation/reconciliation rules.

For optimistic concurrency, envision:

~~~sql
UPDATE inventory
SET available = available - 1,
    version = version + 1
WHERE sku = :sku
  AND available >= 1
  AND version = :expected_version;
~~~

If affected rows equal 0, the operation is **not confirmed**: re-read and decide whether to retry, report out of stock, or return a conditional result. This protects the invariant at the authoritative decision point even while read models lag.

## 12. Transaction Consistency vs. Inter-Service Consistency

### 12.1. Isolation Levels Are Not Replication Consistency Levels

Inside a database, common isolation levels include:
- **Read committed:** Prevents dirty reads of uncommitted data; does not guarantee repeating a query sees identical values.
- **Repeatable read:** Engine-dependent; stabilizes reads via snapshots/locks, with varying phantom and write-skew semantics across products.
- **Serializable:** Concurrent transactions produce results equivalent to some valid serial execution order; may require retries on serialization conflicts.

These govern **concurrent transactions**. Reading from a replica seconds behind the primary does not become "latest serializable" merely because the database supports serializable transactions. You must specify read paths and commit points.

### 12.2. Strong Consistency Inside a Boundary, Eventual Across Boundaries

A common strategy:
1. Keep invariants requiring atomicity within **one ownership boundary** where sensible.
2. Resolve commands at the authoritative source using local transactions, conditional updates, and appropriate locks/versions.
3. Emit outcomes to other services via retryable contracts.
4. Allow read models and non-critical work to converge over time.
5. Expose intermediate states to users rather than hiding them.

For example, stock reservation decides atomically at Inventory; an "Orders in preparation" summary updates asynchronously via events. **Strong at decision points** and **eventual on summary views** coexist naturally.

### 12.3. Sagas Are Not Cross-System ACID Transactions

A Saga coordinates a chain of local transactions with compensating actions when needed. Compensation **does not necessarily undo cleanly** an effect that already happened. An already-sent email cannot be pulled back from a mailbox; a funds transfer may require a separate refund workflow; a released seat might no longer remain free when compensating.

When designing a saga, specify:
- Intermediate states, timeouts, and completion conditions.
- Idempotency for every forward step and every compensating action.
- Bounded retries, dead-letter queues, alerts, and manual intervention paths.
- Transient failures versus final business failures.
- Guards preventing late messages from overturning already-decided states.

A saga can support eventual correctness of a **workflow**, without turning data across services into a single atomic transaction.

## 13. User Experience While Data Has Not Yet Converged

### 13.1. Naming States Accurately

Instead of immediately returning "Success" for an entire workflow, distinguish:
- **Request accepted:** Valid request durably recorded for further processing.
- **Processing:** One or more steps outside the local boundary are pending.
- **Confirmed:** Required invariants to commit the business action have succeeded.
- **Failed / action needed:** Workflow failed and needs compensation or reconciliation.

Example order-creation API:

~~~http
POST /orders
Idempotency-Key: order-client-8f2c

HTTP/1.1 202 Accepted
Location: /orders/ord-123

{
  "orderId": "ord-123",
  "status": "PENDING_RESERVATION",
  "statusUrl": "/orders/ord-123"
}
~~~

This is an optional contract example; not every system must use HTTP 202. If local/business commitments defined by the contract are already complete at response time, 201/200 can fit. What matters is not equating "accepted" with "completed".

### 13.2. Read-Your-Writes in the UI

Right after updating a shipping address, clients expect to see the updated value. Approaches:
1. Write API returns the committed value and version; UI temporarily renders that response.
2. Reads immediately following a write route to primary or a replica meeting the minimum version.
3. Client passes a session/causal token to the read service.
4. If the read model lags, show "Syncing" and poll with a timeout.

**Be cautious with optimistic UI:** Never display "paid" when a transfer was merely requested. For financially sensitive actions, status must rest on authoritative confirmation; the UI can display "verifying result".

### 13.3. Preventing Pages from "Jumping Backward" in Time

If the first load shows an order as `SHIPPED` and a second load hits a lagging replica returning `PACKING`, the UI regresses. Keep the **highest version seen in the session**, request reads at or above that minimum version, or display the known state alongside a syncing notice.

Do not rely on naive string comparison of state names for state machines with independent branches, refunds, or corrections. Use **ordered versions** or explicit state transition rules per aggregate.

## 14. Measuring and Operating Eventual Consistency

An eventual consistency system that cannot measure how far behind it is running is hard to operate. Measure pipeline stages separately:

    DB commit
       -> outbox ready
       -> broker accepted
       -> consumer received
       -> projection committed
       -> query sees version

Useful metrics:
- **Outbox backlog/age:** Pending event count and oldest event age.
- **Broker consumer lag:** Offset or time lag from appropriate metrics.
- **End-to-end propagation delay:** Elapsed time from source commit until projection commit.
- **Version gap:** Difference between applied projection version and observable source version.
- **Retries, duplicates, poison events, DLQ:** Counts of retried, deduplicated, or escalated events.
- **Reconciliation mismatches:** Number of projections diverging from source and time to repair.
- **Read-your-writes violations:** Sessions receiving stale versions after confirmed writes.
- **Business impact:** Stuck orders, expired holds, amounts pending reconciliation, wrong-display incidents.

### Example Measurement Contract

For order history:
- Operational target (example): p99 propagation lag under **3 seconds**.
- When lag exceeds **10 seconds**, alert operations and render a "data updating" indicator.
- When lag is excessive or unmeasured, never use the projection to decide refunds or fulfillment.
- Projections can be rebuilt from authoritative sources or retained event logs under controlled procedures.

These are **illustrative thresholds**, not universal timings. A p99 target is also not a hard upper bound for every single update. If business rules demand hard bounds, the solution must enforce or reject operations when unguaranteed.

### Failed Events, DLQs, and Reconciliation

Dead-letter queues prevent one malformed message from blocking an entire stream forever. However, "moved to DLQ" **is not successful convergence**. You need owners, handling SLAs, safe repair/replay tooling, and ordering controls.

Reconciliation can run periodically comparing versions, keyed aggregates, or business checks at sources of truth. Repair procedures must be idempotent with audit trails; do not rely solely on wiping and rebuilding entire projections when data volumes are large or availability requirements are high.

## 15. Fault Testing to Prove Guarantees

Do not test only "send event and verify data appears". Design fault scenarios:

| Scenario | What to Observe | Desired Outcome |
|---|---|---|
| Publisher crashes after commit, before publish | Does outbox retain record? | Event publishes upon recovery |
| Publisher crashes after broker ACK, before marking outbox | Is a duplicate event emitted? | Consumer handles duplicate safely |
| Consumer crashes after updating projection, before ACK | Does it re-apply? | State effects do not double |
| Event version 8 arrives before version 7 | Does status regress or lose deltas? | Version guard/replay preserves semantics |
| Replica or cache lags | Does a just-written client see stale data? | Behavior honors session contract |
| Broker interrupted for 2 minutes | How do backlog, retries, and SLOs behave? | Controlled degradation and convergence after recovery |
| Payment transaction times out | Does caller accidentally re-charge? | Status queried/reconciled via idempotency key |
| Projection misses a slice of data | Can it be rebuilt/reconciled? | Recovers consistently with source |

Run tests in appropriate staging environments or via controlled fault injection. Never risk corrupting production data or triggering real financial charges outside approved operational plans.

## 16. Common Misconceptions

**"Eventual consistency means we don't care about data accuracy."** False. It permits temporary lag on certain views; critical invariants must still be protected at decision points.

**"After 5 seconds every replica is guaranteed to match."** True only if enforced by protocol or operational controls. Basic eventual consistency carries no default time bound.

**"Once the broker accepts an event, the business operation is done."** A broker ACK does not mean consumers applied it or customers received emails.

**"Using Kafka/queues gives exactly-once across every system."** A platform may provide specific guarantees within its own transaction scope; external databases, webhooks, and payment gateways still need idempotency and reconciliation.

**"Global total ordering is free."** Ordering usually holds within a key/partition or transaction group; widening coordination globally costs latency and throughput.

**"Just pick the largest timestamp."** Last-write-wins (LWW) can drop valid updates, especially with skewed clocks or non-commutative business operations.

**"Reading from primary makes every screen consistent."** Pages can still hit caches, read models, aggregated metrics, or incomplete multi-service workflows.

**"If using eventual consistency, we don't need transactions."** Local transactions, conditional updates, unique constraints, and state machines become even more essential to protect decision boundaries.

**"One separate service means one consistency model for all its data."** One service can expose strongly consistent APIs for decision commands alongside lagging projection endpoints; contracts must make the distinction explicit.

**"Retries will make everything right."** Uncontrolled retries can duplicate payments, overload dependencies, reorder updates, or spin endlessly. Retries need policies, duplicate detection, and stop bounds.

## 17. Decision Process for a Specific Business Flow

### Step 1 — List Operations and Data

For example, "placing an order" includes: creating request, reserving stock, calculating price, confirming payment, issuing order, sending notifications, and updating dashboards. Record which data is the source of truth and who owns mutating it.

### Step 2 — Write Testable Invariant Statements

Instead of "inventory must be consistent", write: "For each SKU, the sum of sold units and active valid reservations never exceeds allocatable stock, unless business rules explicitly permit controlled overbooking." For payments: "Each business request carries an idempotency ID; retrying with the same ID creates no additional equivalent charge."

### Step 3 — Define Staleness Tolerance Limits

Ask directly:
- Who reads this data, when, and is it for display or **for making a decision**?
- If users see data stale by 1 second, 10 seconds, or 1 minute, what is the consequence?
- Are read-your-writes or monotonic reads required within a session?
- When the authoritative source is unreachable, reject transactions or accept pending intents?

### Step 4 — Pick the Simplest Mechanism Meeting Requirements

For hard invariants: transactions, conditional writes, optimistic locking, leader/quorum, or a designated authority as appropriate. For lag-tolerant displays: caches/replicas/read models, events, and explicit UI states. For multi-step workflows: state machines and recoverable coordination/compensation.

Do not apply the costliest mechanism to the entire flow just because one step needs strong guarantees.

### Step 5 — Define Contracts and Asynchronous Windows

Specify:
- At which step is a command considered accepted versus completed?
- Are events delivered at least once or under another guarantee?
- How do consumers handle duplicates, out-of-order events, and stale versions?
- How much lag is permitted for projections under SLOs?
- When SLOs are breached, what do APIs and UIs display?

### Step 6 — Test Faults and Measure Post-Deploy

Run fault injection, reconcile data, track p95/p99 lag, and monitor session-guarantee violations. Revisit choices when traffic, costs, or business constraints change. Never equate "deployed and running" with "proven to satisfy promised consistency".

## 18. Architecture Decision Record (ADR) Template

~~~text
ADR: Consistency Level for <data/flow>
Date / Owner:
Source of Truth:
Writers and Readers:
Invariants That Must Never Break:
Cases Where Stale Reads Are Permitted:
Real-Time or Session Guarantees:
Latency / Lag SLOs and Measurement Method:
Behavior During Network Partitions or Target Failures:
Mechanisms: transactions, quorums, outbox, events, projections, caches...
Idempotency, Versioning, Ordering, and Conflict Resolution:
Intermediate States, Timeouts, and Compensation:
Alerts, DLQ, Reconciliation, and Recovery Procedures:
Alternatives Considered:
Risks and Costs:
Acceptance Tests:
Triggers to Revisit:
~~~

**Example Scoped Decision:** "The product search page reads from an asynchronously updated index with an SLO p99 lag under 5 seconds. Prices and stock counts on search are informational only; checkout verifies both against authoritative sources. When index lag exceeds threshold, the UI indicates updating data. Never use the search index to approve payments or reserve inventory." Numbers here are illustrative only.

## 19. Practice Exercise: Ticketing Application

A ticketing platform has 500 seats for an event and three components:
- **Reservation** handles seat hold requests.
- **Payment** processes charges via an external provider.
- **TicketView** builds the "My Tickets" screen from events.

Assume 2,000 concurrent users; projections may lag 4 seconds; a message is redelivered after a consumer restart; a `ReservationExpired` event arrives after `PaymentSucceeded`; and ticket details have a 10-second cache.

**Requirements:**
1. Identify the source of truth and invariant for issuing seats. Why cannot you rely on remaining seats shown by `TicketView`?
2. State the required consistency level for **seat reservation**, acceptable consistency for **ticket listings**, and session guarantees helpful after payment.
3. Design a minimal state machine for `PENDING`, `RESERVED`, `PAID`, `EXPIRED`, `FAILED`. Specify transition guards so stale events cannot overturn confirmed states.
4. Propose event IDs, per-reservation versioning, and Payment idempotency keys. Describe duplicate-message handling.
5. Name at least two metrics confirming `TicketView` converges properly within SLO.
6. Explain system behavior during a network partition: reject new seat assignments, accept pending requests, or allow temporary holds within pre-allocated quotas?

### Reference Guidance

A sound approach enforces seat limits inside Reservation using transactions/conditional updates so capacity is never oversold; Payment protects charges with idempotency IDs and reconciliation; `TicketView` is an eventual projection tolerating lag while guarding against versions and duplicates. After payment, UI can display authoritative return state or use session tokens to avoid backward status jumps. Late expiration events must not cancel a `PAID` ticket once business rules confirm payment validity. When seat assignment cannot be guaranteed during a partition, return an unconfirmed status or decline commitment according to published policy.

## 20. Key Takeaways

1. **Consistency is an observation contract**: who reads what, after which write, within what scope and time?
2. **Business invariants dictate guarantees at decision points**; display read models can consume lagging copies.
3. **Eventual consistency promises convergence over time**, not automatic multi-second SLAs, lost-event healing, or conflict-free merges.
4. **Outbox, idempotency, versions, bounded retries, state machines, and reconciliation** are practical tools for coordinating multiple local transactions.
5. **Session guarantees** such as read-your-writes and monotonic reads directly shape user experience.
6. **CAP/PACELC are conditional trade-off frameworks**, not rigid labels applied across all microservices.
7. **Measuring lag, injecting faults, and expressing intermediate states** belong inside consistency design, not as an operational afterthought.
