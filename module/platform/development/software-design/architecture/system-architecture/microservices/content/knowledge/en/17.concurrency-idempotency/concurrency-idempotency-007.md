# Business-Key Ordering and Limits of Global Guarantees

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Concurrency and Idempotency  
> **Focus:** Defining meaningful ordering scopes in the business domain, organizing processing by business key, protecting state versions, and understanding the limits of ordering guarantees when multiple services, partitions, and workers operate concurrently.

## 1. Learning Objectives

After this lesson, readers can:

- Distinguish total order, per-key order, per-partition order, causal order, and best-effort order.
- Choose the right business key for operations: `orderId`, `accountId`, `customerId`, `seatId`, `SKU`, `tenantId`, or `resourceId`.
- Explain why message order in a broker does not automatically guarantee effect order at consumers or final order across multiple services.
- Design partitioning and consumer concurrency so events for the same aggregate are processed in the required sequence.
- Use aggregate version/sequence, optimistic concurrency, conditional updates, and state machines to reject stale or out-of-order updates.
- Distinguish event time, processing time, commit order, and causal relationships; never rely on clocks across multiple machines as sole proof of order.
- Handle duplicates, out-of-order delivery, retries, dead-letter queues, replays, and partition rebalances.
- Recognize when per-key ordering is insufficient because invariants span multiple keys, multiple services, or global quotas.
- Evaluate the cost of global sequencing/serialization and choose mechanisms demonstrably correct for the system's throughput, availability, and latency.

## 2. Opening Scenario: Two Operations on the Same Order

An order has a state machine:

~~~text
CREATED → PAID → PACKING → SHIPPED → DELIVERED
                 |
                 +→ CANCELLED (only when conditions hold)
~~~

Two events are produced close together:

- `PaymentCaptured(order-101)` confirms money has been collected.
- `CancelRequested(order-101)` requests canceling the order.

If two consumers process concurrently, both may read status `CREATED` and then write conflicting outcomes:

~~~text
Worker A                         Worker B
   |                                |
   | PaymentCaptured                | CancelRequested
   v                                v
read order=CREATED               read order=CREATED
   |                                |
   v                                v
write PAID                       write CANCELLED
   |                                |
   +------------- race -------------+
~~~

Depending on commit order, the record may end up `CANCELLED` even though payment was captured, or `PAID` even though a valid cancellation was processed earlier. An old event overwriting newer state can cause faulty side effects such as packing a canceled order or refunding twice.

**Design question:** which order actually needs to be guaranteed? By `orderId`, `customerId`, the whole system, or causal relationships between operations? No single ordering fits every type of data.

## 3. Ordering Has Multiple Scopes

### 3.1. Total Order

Every event within the considered scope has a single global order:

~~~text
E1 < E2 < E3 < E4 < E5
~~~

All consumers observe the same sequence. Total order is useful when all operations contend on one logical resource or the domain genuinely requires a shared sequencer. It is typically expensive in throughput and availability because it demands a single point or consensus group coordinating sequence.

### 3.2. Per-Key Order

Only events sharing the same business key must be ordered:

~~~text
order-101: E1 → E2 → E3
order-102: A1 → A2
order-103: B1 → B2 → B3
~~~

Different keys can be processed in parallel. This is a useful model for aggregates such as orders, accounts, shipments, or seats.

### 3.3. Per-Partition Order

Brokers like Kafka preserve append order within a partition:

~~~text
Partition 0: E1 → E2 → E3
Partition 1: A1 → A2
Partition 2: B1 → B2
~~~

Consumers read records within a partition by offset, yet the application can break effective processing order if it dispatches records from the same partition to asynchronous threads and commits/writes results out of order. Broker ordering is only one layer in the pipeline.

### 3.4. Causal Order

If B was created because A happened, B must be processed after A within that causal relationship:

~~~text
OrderCreated → PaymentRequested → PaymentCaptured → OrderPaid
~~~

Two unrelated events do not need a relative order. Causal order avoids forcing the entire system to agree on the order of all independent events.

### 3.5. Best-Effort or Unordered

Independent events such as metrics, telemetry, or notifications can be processed out of order if the contract permits. Consumers still need idempotency/deduplication, without needing to serialize the whole stream.

## 4. Choosing the Right Business Key

A business key defines **which operations contend over the same state or invariant**.

| Business Key | Operations Needing Order | Example |
| --- | --- | --- |
| `orderId` | State transitions of an order | Paid, cancel, pack, ship |
| `accountId` | Debits/credits on one account ledger | Debit, credit, hold, release |
| `seatId` | Holding/confirming/releasing same seat | Reserve, confirm, expire |
| `sku + warehouseId` | Stock changes at one warehouse | Reserve, receive, allocate |
| `customerId` | Certain per-customer quota rules | Coupon quota, profile sequence |
| `tenantId` | Tenant-wide quotas or settings | API quota, tenant policy |
| `aggregateId` | Event sequence of one aggregate | Domain event stream |

### 4.1. Overly Broad Keys Kill Parallelism

Using `tenantId` as the partition key for every operation of a large tenant routes all orders for that tenant into one partition/worker. A high-traffic tenant becomes a hot key, bottlenecking throughput even when orders are independent.

### 4.2. Overly Narrow Keys Fail to Protect Invariants

If a campaign has only 100 vouchers yet partitions by `customerId`, two hundred different customers can compete for the quota simultaneously. Per-customer order does not ensure the campaign total stays within 100.

### 4.3. One Operation Can Require Multiple Ordering Scopes

Checkout may require:

- `orderId` to serialize order state transitions.
- `sku + warehouseId` to protect stock.
- `paymentAccountId` to protect payment operations.
- `campaignId` to protect promotional quotas.

You cannot pick a single key and expect it to protect every invariant. Ownership and transactions/coordination are required at each resource boundary.

### 4.4. Pick Keys by Invariant, Not DTO Convenience

Ask: "If two requests with different keys run concurrently, can they violate the same business rule?" If yes, the current key may be insufficient or the invariant must be enforced at a different shared owner/transaction.

## 5. Guarantee Levels and Their Limits

| Guarantee | What It Guarantees | What It Does Not Guarantee |
| --- | --- | --- |
| FIFO in a single queue | Consumer receives items in enqueue order of that queue | Across multiple queues, producers, or external side effects |
| Per-partition ordering | Records in same partition ordered by offset | Ordering across partitions; completion order if consumer runs concurrently |
| Per-key ordering | Same key passes sequentially through one lane | Invariants spanning multiple keys or services |
| Aggregate version | Rejects state transitions older than current version | Global ordering across aggregates |
| Causal ordering | Dependency relationships are respected | Relative order between independent events |
| Global total order | One shared order within defined scope | Not free; incurs coordination/availability cost |
| Timestamp sort | Sorts by recorded timestamp field | Does not prove commit/causal order under clock skew or ties |

### 5.1. There Is No Natural System-Wide Ordering

Each service has its own database, clock, queue, and transactions. There is no absolute global clock and no automatic global commit order simply because messages carry timestamps.

If the business does not require ordering between two independent orders, forcing them into one global queue lowers throughput without improving correctness.

### 5.2. Ordering Contracts Must State Their Scope

A claim like "events are ordered" is incomplete. The contract must state:

- Ordered by which key?
- Within which topic, partition, aggregate, or workflow?
- Is order established at acceptance, commit, or publish?
- Can duplicates occur?
- How much parallelism does the consumer use?
- On retries/DLQ, how is order restored?
- How long are versions/sequences retained?

## 6. Timestamps Are Not Commit Order

An event may contain:

~~~json
{
  "eventType": "PaymentCaptured",
  "orderId": "order-101",
  "occurredAt": "2026-11-11T10:00:00.100Z"
}
~~~

Timestamps do not prove ordering because:

- Clocks on two instances drift apart.
- Millisecond precision allows multiple events to share the exact same timestamp.
- An event object may be constructed earlier yet its transaction commits later.
- Messages can be retried/published late.
- Replays preserve historical timestamps while processing time is present.
- Timestamps originate from different clients, gateways, services, or databases.

### 6.1. Distinguishing Time Fields

| Field | Meaning |
| --- | --- |
| `occurredAt` | When the business event reportedly occurred at the source |
| `committedAt` | When the change committed in the owner database, if observable |
| `publishedAt` | When the relay/broker received the event |
| `processedAt` | When the consumer processed it |

Do not collapse these into one generic timestamp if the system needs to diagnose latency or ordering.

### 6.2. Timestamps Are Useful, Yet Do Not Replace Sequences

Timestamps suit auditing, UX, time-window analytics, and debugging. To guard aggregate state-transition ordering, use owner-issued sequences/versions within the transaction.

### 6.3. Wall Clocks vs. Monotonic Clocks

- Wall clock/UTC timestamps suit recording calendar times and comparing policy deadlines.
- Monotonic clocks suit measuring elapsed duration within a single process.
- Monotonic counters/versions suit representing logical order within an owner's scope.

Never directly compare monotonic clock values across two processes; never use a standalone UTC timestamp as a fencing token.

## 7. Aggregate Sequences and Versions

An aggregate can carry an incrementing version:

~~~text
order-101:
  version=1  OrderCreated
  version=2  PaymentAuthorized
  version=3  OrderConfirmed
  version=4  PackingStarted
~~~

Each time the owner commits a valid transition, version increments by one. Consumers receiving events can tell which event is stale, which is next, and which is missing.

Illustrative envelope:

~~~json
{
  "eventId": "evt-903",
  "eventType": "OrderConfirmed",
  "aggregateType": "Order",
  "aggregateId": "order-101",
  "aggregateVersion": 3,
  "occurredAt": "2026-11-11T10:00:03Z",
  "correlationId": "saga-101",
  "causationId": "cmd-552",
  "payload": {
    "orderId": "order-101",
    "status": "CONFIRMED"
  }
}
~~~

### 7.1. Versions Are Issued at the Owner

Never let consumers infer sequences from timestamps. The owner updates version together with state inside the transaction:

~~~sql
UPDATE orders
SET status = :next_status,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = :order_id
  AND status = :expected_status
  AND version = :expected_version;
~~~

If `affected rows = 1`, the transition won. If 0, state/version changed or preconditions no longer hold. The application re-reads state to classify conflict, conditionally retry, or return 409.

Events/outbox entries must be written in the same transaction and carry the committed version.

### 7.2. Optimistic Locking Is Not a Queue

Versioning catches stale writes, yet does not force requests to arrive in order. If command for version 4 arrives before version 3, the service can reject 4 due to `expectedVersion` mismatch; the caller must query/retry once state matches.

### 7.3. Version Gaps

A consumer currently at version 3 receives version 5. It has not seen version 4 yet. Possibly:

- Version 4 is still in flight.
- Event 4 is retrying or failed.
- An event was not emitted due to a bug.
- The contract does not require every version to appear in that consumer's stream.

If events are deltas that must apply sequentially, do not skip gaps. You can buffer, retry, query the owner snapshot, or reconcile. If events are full snapshots with semantics "state at version 5", a newer version may be applied per contract; never apply that rule to delta events.

## 8. Kafka: Ordering Within a Partition

Kafka orders records by offset within each partition. Producers sending records with the same key typically route to the same partition when the partitioning strategy and topology align.

~~~text
Topic: order-events
  Partition 0: order-101 v1 → order-101 v2 → order-101 v3
  Partition 1: order-102 v1 → order-102 v2
  Partition 2: order-103 v1 → order-103 v2
~~~

Here the key is `orderId`. Different orders process in parallel; events of the same order travel the same lane.

### 8.1. Producer Record Key

~~~java
ProducerRecord<String, OrderEvent> record =
    new ProducerRecord<>(
        "order-events",
        event.orderId(),
        event
    );

kafkaTemplate.send(record);
~~~

This is a Spring Kafka example. Serializers, topics, producer settings, transactions, and exception handling must fit the application.

### 8.2. Kafka Ordering Does Not Guarantee the Whole Pipeline

- There is no total order across partitions.
- Consumers can dispatch records from the same partition onto different executors and finish out of order.
- Two independent producers sending the same key can race; sequence/transactional ownership is needed if business order must be strict.
- Retries/DLTs/replays can reintroduce an older record behind a newer one.
- Changing partition counts can remap keys; older records remain in old partitions while new ones go to new partitions, breaking natural cross-partition ordering.
- Consumer side effects can commit outside the database before offset commits, producing duplicates upon restart.

**Broker order is a narrow guarantee; end-to-end business order requires extra controls.**

### 8.3. Changing Partition Counts

Suppose `order-101` previously mapped to partition 1. After increasing partition count, the partitioner maps it to partition 4. Old events remain in partition 1 while new events go to partition 4. The consumer group processes both partitions independently; there is no guarantee old events finish before new ones.

If per-key ordering is a hard requirement, plan migrations carefully: drain old topics, use versioned topics, routing epochs, stable partition mappings, or owner version validation. Never raise partition counts while ignoring key affinity impact.

### 8.4. Consumer Groups and Partition Ownership

Within a consumer group, a partition is assigned to one consumer; rebalances can transfer ownership. Consumers must handle in-flight work, commit offsets accurately, and stop stale workers from causing side effects after losing ownership.

Even though the broker assigns a partition to one consumer at a time, consumer code can still break order if it spawns unserialized async tasks.

## 9. Effective Processing Order at the Consumer

A consumer may read sequentially:

~~~text
poll offsets: 10, 11, 12
dispatch async:
  offset 10 → slow worker
  offset 11 → fast worker
  offset 12 → fast worker

completion:
  11, 12, 10
~~~

The broker delivered in order, yet side effects finished backwards. If records belong to the same aggregate, the consumer must:

- Process sequentially per partition or per key lane.
- Or use aggregate version/CAS to reject stale transitions.
- Commit offsets only once processing and retry semantics are guaranteed.
- Use bounded concurrency and backpressure.
- Never allow stale tasks to keep writing after a rebalance without fencing/version checks.

### 9.1. Early Offset Commits Are Dangerous

If a consumer commits offset 12 before offsets 10/11 finish, a crash can leave side effects unfinished while the broker never redelivers them. Understand your framework's commit and asynchronous acknowledgment mechanics.

### 9.2. Late Offset Commits Can Create Duplicates

If database side effects commit yet offsets are not committed, restarting causes redelivery. Consumers need inboxes/deduplication or idempotent state transitions.

### 9.3. Parallelizing Across Keys

Multiple lanes can be used:

~~~text
order-101 lane 0: v1 → v2 → v3
order-102 lane 1: v1 → v2
order-103 lane 2: v1 → v2
~~~

However, ensure two records with the same key never run concurrently, and lane rebalances/failures have recovery mechanisms. Hashing a key onto an in-process thread only guarantees local ordering for that process's lifetime; multiple replicas still rely on broker/owner state.

## 10. Transactional Outbox and Publish Ordering

An outbox protects changing state and recording event-emission intent in the same transaction:

~~~text
BEGIN DB TRANSACTION
  UPDATE order state, version=5
  INSERT outbox(order-101, version=5, event)
COMMIT
~~~

The outbox relay publishes events. If multiple relay workers run, they can read two rows of the same aggregate and publish version 5 before version 4 without a claim/ordering policy.

### 10.1. Preserving Order in the Relay

Approaches include:

- Claiming/serializing per `aggregateId`.
- Publishing the next event for an aggregate only after the previous one is confirmed.
- Partitioning outbox work by a stable hash of `aggregateId`.
- Carrying sequences so consumers check gaps/versions.
- Publishing to the broker with `key=aggregateId` so the same key lands in one partition.

You do not need to serialize the entire outbox. Aggregates can run in parallel while preserving order within each aggregate.

### 10.2. Relays Can Still Publish Duplicates

A relay can publish successfully and crash before marking sent. On the next run, it republishes. Consumers must deduplicate `eventId`/`aggregateVersion` and protect side effects.

### 10.3. Never Sort Solely by createdAt

Multiple relay workers can claim, retry, and publish with delays. `createdAt` is insufficient to prove version order. Use aggregate sequences and relay policies.

## 11. Inbox, Deduplication, and Handling Stale Events

An inbox table can store:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    aggregate_id VARCHAR(120) NOT NULL,
    aggregate_version BIGINT,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumer processes inside one transaction:

~~~text
BEGIN
  INSERT inbox(eventId)
  if duplicate:
      return already processed

  verify aggregate version/state
  apply local business change
  write own outbox if needed
COMMIT
ack broker
~~~

The unique constraint prevents two consumers from processing a duplicate event ID simultaneously. If event 12 arrives before 11, the inbox must not mark event 12 as completed when it has not been applied; use a `PENDING`/`BUFFERED` state or roll back the transaction to retry depending on strategy.

### 11.1. Duplicates and Out-of-Order Are Distinct Problems

- Duplicate: the same logical event appears multiple times.
- Out-of-order: different logical events arrive in the wrong sequence.
- Stale command: caller sends a command based on an old state version.
- Replay: historical events are intentionally re-emitted.
- Concurrent commands: multiple new operations contend on the same aggregate.

Deduplication does not fix ordering on its own; sequence checks do not stop duplicate side effects if the same version is processed repeatedly.

## 12. Handling Out-of-Order Events

Consumer currently stores state version 5:

- Receives version 5 again: duplicate/stale; ignore or return idempotent result.
- Receives version 4: stale; never allow state regression.
- Receives version 6: next in line; can apply.
- Receives version 8: gap at 7; handle per event semantics.

### 12.1. Three Strategies

**Reject and retry:** refuse events with gaps; roll back/do not ack to retry after prior events are processed. Beware of poison messages blocking a partition indefinitely.

**Buffer by aggregate:** save early-arriving events into a pending table and wait for missing versions; a worker applies them once complete. Requires TTL, bounded storage, alerts, and reconciliation if the missing event never arrives.

**Fetch authoritative snapshot:** query the owner for the latest state, then sync the consumer projection. Fits when consumers only need current state, though it may miss per-event side effects. Distinguish projection rebuilds from business command processing.

### 12.2. Snapshots vs. Deltas

- `OrderStateChanged` can be a full snapshot `state=PAID, version=6`.
- `PaymentCapturedAmountIncreased` can be a delta `+10000, version=6`.

With snapshots, you can apply newer versions if the contract permits skipping intermediates. With deltas, skipping version 5 corrupts totals. Event contracts must explicitly state their data semantics.

### 12.3. DLQs Must Not Break Invariants

Sending an event to a DLQ unblocks a partition, yet if that event was a mandatory step in an aggregate sequence, subsequent events may be unsafe to apply. Define policies for per-key pausing, aggregate quarantine, manual repair, or snapshot reconciliation. Never simply skip every poison message.

## 13. HTTP Requests Can Also Arrive Out of Order

Clients can send two requests nearly simultaneously over HTTP/2 multiplexing, gateways can retry, different replicas can process at different speeds, and databases commit on separate schedules.

For example, a user:
1. Changes shipping address.
2. Places an order using the new address.

If both requests run in parallel, `CreateOrder` may read the old address even though the user clicked second. Never rely on click order or packet arrival time to guarantee business semantics.

### 13.1. Expressing Order in Contracts

- Client awaits the previous step's response before sending the next step when dependency is explicit.
- Use `expectedVersion`/`If-Match` for resource updates.
- Send a command carrying the confirmed snapshot/reference version.
- Funnel sequential operations through a coordinator/queue by aggregate key.
- Use an owner transaction when modifying the same resource/database.

### 13.2. Optimistic Concurrency with ETag

~~~http
PATCH /v1/accounts/acct-11
If-Match: "version-7"
Content-Type: application/json

{"shippingAddressId":"addr-22"}
~~~

If the current version is already 8, the server can return `412 Precondition Failed`. The caller re-reads the resource and decides the next action instead of overwriting newer changes.

### 13.3. Idempotency Does Not Imply Ordering

Idempotency ensures repeating the same operation does not create repeated side effects. It does not dictate that A must occur before B. Two requests with two different keys can still race; versions/preconditions/queues or state machines are still required.

## 14. Causal Order Across Multiple Services

A workflow:

~~~text
OrderCreated
    |
    v
PaymentRequested
    |
    v
PaymentAuthorized
    |
    v
InventoryConfirmRequested
    |
    v
OrderConfirmed
~~~

Each step arises from the outcome of the previous step. `causationId` can record the event/command that directly caused the current event; `correlationId` links messages in the same workflow. They help trace the causal chain, though they do not enforce ordering automatically.

### 14.1. Saga Coordinators Maintain Workflow Sequence

A coordinator persists a state machine and emits the next command only once preconditions hold. If a worker restarts, it reads durable state and resumes. Never rely on coincidental message order to orchestrate.

### 14.2. Choreography Still Needs State Guards

In choreography, multiple services react to events. If two events concurrently trigger different steps, owners must have state transition guards. Event correlation does not replace atomicity.

### 14.3. Cross-Service Global Order Is Rarely Needed

Independent Order A and Order B do not need a global order. Maintain order within each `orderId` and respective resource invariants. If a campaign quota is shared, Promotion Service protects that quota at the owner; there is no need to serialize every system-wide event into one stream.

## 15. When Is Total/Global Ordering Needed?

Global ordering should be used only when the domain genuinely requires one unique sequence within a specific scope:

- A ledger requiring sequence authority for an account or ledger scope.
- A single resource receiving all contending commands.
- A migration protocol needing barriers/epochs.
- A global sequence for auditing or snapshot consistency.
- A replicated state machine requiring nodes to apply the exact same command log.

Even when needed, scope can usually be narrowed: one account ledger, one resource, one partition, or one shard rather than the whole company.

### 15.1. Mechanisms for Establishing Global Order

- Sequencer/leader issuing sequence numbers.
- Consensus-backed replicated log.
- Database transactions/sequences with serialization in a defined scope.
- Single-writer partition/actor per resource.
- Coordinator using fenced leases when the owner validates tokens.

Each choice has trade-offs. A single leader has bottlenecks/failovers; database sequences assign incrementing IDs without automatically proving commit order; consensus incurs network/quorum overhead and becomes unavailable if quorum is lost.

### 15.2. Where Global Total Order Gets Expensive

- Every writer must coordinate with the same authority.
- Contention and queuing spike at high throughput.
- The leader/quorum/network becomes a critical dependency.
- Failovers need fencing/epochs so stale leaders stop writing.
- Latency rises due to coordination.
- One hot partition/resource can throttle the whole pipeline.

If only per-account order is needed, a global sequencer across all accounts is wasteful.

### 15.3. Serializable Transactions Are Not System-Wide Global Order

`SERIALIZABLE` isolation protects transactions inside one database per engine semantics. It does not create a total order across independent databases/services. Distinguish transaction scope from business invariant scope.

## 16. Multi-Key Invariants: Limits of Per-Key Ordering

A campaign has a total quota of 100 vouchers. Partitioning by `customerId` gives each customer their own order, yet 200 customers can still all see quota left and claim simultaneously:

~~~text
customer-A lane ─┐
customer-B lane ─┼──> Promotion global quota = 100
customer-C lane ─┘
~~~

Per-customer ordering does not protect a global quota. The owner needs atomic quota decrements, reservation pools/escrows, or explicitly bounded per-shard quota allocations.

### 16.1. Multi-SKU Inventory

An order needs `SKU-A` and `SKU-B`. If the two keys live in different partitions, there is no default atomic cross-partition transaction. You can:
- Use a local DB transaction at the Inventory owner if both records share a database.
- Use reservation groups and a Saga if resources/owners are separate.
- Enforce a fixed lock order to reduce deadlocks within the same datastore.
- Use an escrow/allocation model pre-allocating quota per shard.
- Allow partial holds with controlled compensation.

### 16.2. Account Transfers

Transferring money from account A to B must protect both balances. Per-account ordering serializes each account, yet a transfer is a multi-key operation. If under the same ledger owner, an atomic/serializable transaction can protect both; if separate owners, a transfer state machine with idempotent debit/credit, holds, and reconciliation is needed.

### 16.3. Cross-Key Coordination Need Not Mean Global Ordering

Coordinate only the keys participating in the same operation. There is no need to force unrelated accounts or SKUs into a global queue.

## 17. Partition Key and Hot-Key Trade-Offs

| Key | Benefits | Risks |
| --- | --- | --- |
| `orderId` | Natural per-order sequence, parallel across orders | One order with bursty events becomes a hot key |
| `customerId` | Per-customer ordering | Large customers create hotspots; fails to protect global stock |
| `tenantId` | Easy tenant-wide sequences/quotas | Large tenants overheat one partition |
| `sku` | Same SKU in one lane | Popular SKUs run hot; multiple warehouses need `warehouseId` |
| `accountId` | Sequential ledger/account events | Multi-account transfers require coordination |
| Random key | Even distribution | Does not preserve business ordering |

### 17.1. Hot Keys Are the Limit of Serialization

If one key requires strictly sequential processing, its throughput is capped by single-lane sequential speed. Adding partitions cannot parallelize a single key while preserving strict order.

Optimize transactions, coalesce/batch events, partition by sub-resources if invariants permit, or redesign the business model. Never arbitrarily split keys just to gain throughput if doing so breaks invariants.

### 17.2. Composite Keys

`sku + warehouseId` separates the same SKU across independent warehouses. However, if inventory is shared region-wide, that key may be too narrow. Keys must mirror the real resource owner and where the invariant is enforced.

### 17.3. Partition Expansion and Migration

Changing partition counts/partitioners can remap keys. Under strict ordering, you must:
1. Identify which keys must maintain order.
2. Choose a cutover time and drain old producers if needed.
3. Drain old partitions up to an offset barrier.
4. Create a new topic/version or stable mapping.
5. Ensure an aggregate is never processed concurrently on both old and new paths.
6. Use `aggregateVersion` to reject stale events.
7. Monitor gaps, duplicates, reordering, and consumer lag.
8. Have replay/reconciliation and rollback plans.

Never assume a key hash stays stable if partition counts or partitioners can change.

## 18. Sequences, Versions, Epochs, and Fencing Tokens

| Token | Purpose |
| --- | --- |
| Aggregate version | Ordering of mutations on an aggregate |
| Event sequence | Event order within a stream/aggregate |
| Partition offset | Position of a record within a broker partition |
| Epoch/generation | Distinguishes generations of owners/leaders/leases |
| Fencing token | Blocks stale writers after authority shifts to a new owner |
| Idempotency key | Identifies the same logical operation |
| Correlation ID | Connects messages across a workflow |
| Causation ID | Records the direct triggering event/command |

Do not substitute these for one another. Offset 100 on partition 0 cannot be compared with offset 100 on partition 1 to infer global order. An idempotency key is not a sequence. A correlation ID does not prove causality without producer rules.

### 18.1. Fencing When Leases/Leaders Change

~~~text
Leader A epoch=7
A experiences a network pause
Leader B is elected epoch=8
Storage accepts epoch=8
A wakes up and sends write epoch=7
Storage rejects stale write
~~~

Lease expiry only tells you A's authority ended per policy. If the receiver does not check the fencing token, A can still cause side effects after its lease expires. Tokens must be checked at the storage/receiver authorized to commit writes.

### 18.2. Epochs and Sequence Resets

Never reset `aggregateVersion` back to 1 when reusing a resource if consumers may still see old events for the same `aggregateId`. Use a new generation, new ID, or `epoch + sequence` to differentiate them.

## 19. Retries, DLQs, and Ordering

Suppose one order has events v1, v2, v3. v1 hits a transient error and is retried; can v2/v3 proceed?

- If the consumer processes ordered deltas, advancing v2/v3 may corrupt state.
- If events are snapshots and version guards protect state, v3 may be applied and stale v1/v2 skipped per contract.
- If v1 is a mandatory payment side effect, skipping it is invalid.
- If v1 is a poison message, quarantine the aggregate or repair instead of blocking the entire topic forever.

### 19.1. Retry Topics Can Invert Ordering

Moving a failed message to a delayed retry topic while later messages continue on the main topic lets later events process first. Decide among:
- Per-key pausing/blocking.
- Retry partitions preserving the same key.
- Version checks + buffering.
- Recomputing the aggregate from current state.
- DLQ/manual repair and how to resume.

### 19.2. A DLQ Is Not "Ignore and Move On"

An event sent to a DLQ can create a sequence gap. Establish alerts, owners, replay tools, idempotency, and checks for whether side effects already committed. Never auto-replay DLQs with fresh keys or edit payloads without auditing.

### 19.3. Consumer Crash After Side Effect

If a consumer calls a Payment provider successfully and crashes before acking, the record is redelivered. The consumer must keep the `operationId`/idempotency key so the provider recognizes the same logical payment without creating a new charge.

## 20. Implementation Options

### 20.1. Actor / Single-Writer per Aggregate

Each aggregate is processed by one actor/mailbox at a time:

~~~text
order-101 mailbox: cmd1 → cmd2 → cmd3
order-102 mailbox: cmdA → cmdB
~~~

Pros: easy per-key reasoning; trade-offs: lifecycle, persistence, rebalancing, hot keys, and failover. When migrating an actor, fencing/epochs are needed so the old writer stops acting.

### 20.2. Partitioned Queues

Route messages with the same key to one partition. Consumers process partitions sequentially or enforce per-key sequential execution. Suits event streaming; still requires versions/deduplication and partition-rebalance handling.

### 20.3. Database Optimistic Concurrency

Each command sends `expectedVersion`; conditional `UPDATE`. Fits resource state inside a single database owner, catching stale writes. Callers handle conflicts via refresh/retry per semantics.

### 20.4. Pessimistic Locking

`SELECT FOR UPDATE`/row locks serialize transactions on the same resource. Suits short critical sections in appropriate databases. Requires lock ordering, timeouts, deadlock handling, and short transactions.

### 20.5. Per-Key Sequencer

A component assigning sequences per aggregate/resource. Can use a database row, counter/transaction, or actor. The sequencer must be authoritative and handle failovers; sequences allocated ahead of transactions that later roll back need gap rules.

### 20.6. Escrow / Quota Partitioning

When a global quota is needed at scale, the owner can distribute allowances across shards:

~~~text
Global quota = 100
  shard A allowance = 30
  shard B allowance = 30
  shard C allowance = 40
~~~

Each shard handles local reservations within its allowance. Global quota is never exceeded if allocation/rebalancing is sound; however, unused quota on A may be temporarily unavailable to B until transferred. This is an availability/efficiency trade-off.

## 21. SQL: Protecting Versions and State Transitions

Suppose Order is currently version 7, `status=PAID`. A command wants to transition to `PACKING`:

~~~sql
UPDATE orders
SET status = 'PACKING',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = :order_id
  AND status = 'PAID'
  AND version = 7;
~~~

If the update succeeds, the transition was valid. Otherwise, the caller reads state/version to distinguish:
- Already `PACKING` from a duplicate request: return idempotent result.
- Already `CANCELLED`: must not pack.
- Version incremented by another transition: conflict/stale command.
- Order missing or caller unauthorized: handle per contract.

### 21.1. Event/Outbox in the Same Transaction

~~~sql
BEGIN;

UPDATE orders
SET status = 'PACKING',
    version = version + 1
WHERE order_id = :order_id
  AND status = 'PAID'
  AND version = :expected_version;

-- Only when affected rows = 1:
INSERT INTO outbox_events(
    event_id, aggregate_id, aggregate_version,
    event_type, payload, created_at
) VALUES (
    :event_id, :order_id, :new_version,
    'PackingStarted', :payload, CURRENT_TIMESTAMP
);

COMMIT;
~~~

The application must verify `affected rows` and insert into the outbox only when the transition succeeded; on failure, roll back or return conflict per contract.

### 21.2. Sequence IDs Are Not Commit Order by Default

A database sequence can assign ID 100 to transaction A and 101 to B; B may commit before A. Incrementing sequences do not prove commit order. When aggregate order matters, increment `version` inside the same aggregate transaction/lock.

## 22. Java/Spring: Handling Versions and Stale Events

Event DTO:

~~~java
public record OrderEvent(
    String eventId,
    String orderId,
    long aggregateVersion,
    String eventType,
    Instant occurredAt
) {}
~~~

Version-checking consumer (pseudo-code):

~~~java
@Transactional
public ApplyResult apply(OrderEvent event) {
    if (inboxRepository.existsByEventId(event.eventId())) {
        return ApplyResult.DUPLICATE;
    }

    OrderProjection current =
        projectionRepository.lockByOrderId(event.orderId());

    if (event.aggregateVersion() <= current.version()) {
        inboxRepository.record(event);
        return ApplyResult.STALE;
    }

    if (event.aggregateVersion() != current.version() + 1) {
        return ApplyResult.GAP;
    }

    projectionRepository.apply(event);
    inboxRepository.record(event);
    return ApplyResult.APPLIED;
}
~~~

This is pseudo-code. When returning `GAP`, the transaction must roll back or explicitly store the event as pending; never mark the inbox as "processed" and discard the event. Duplicate checks and projection updates should share the same transaction so crashes cannot leave half-applied state.

### 22.1. If the Event Is a Snapshot

If the contract defines the event as a full state snapshot, the consumer can use:

~~~sql
UPDATE order_projection
SET status = :status,
    version = :incoming_version
WHERE order_id = :id
  AND version < :incoming_version;
~~~

This skips stale versions and advances to newer versions. Use only when snapshot events contain complete replacement state; never use for deltas or step-by-step side effects.

### 22.2. Spring Kafka: Keyed by Aggregate

~~~java
kafkaTemplate.send(
    "order-events",
    event.orderId(),
    event
);
~~~

Consumer listener:

~~~java
@KafkaListener(
    topics = "order-events",
    groupId = "fulfillment-projection"
)
public void consume(OrderEvent event) {
    orderEventHandler.apply(event);
}
~~~

Real configurations must define serializers/deserializers, partition counts, ack/commit modes, concurrency, error handlers, retry/DLTs, and transaction semantics. Merely setting a key and using `@KafkaListener` does not keep consumer side effects ordered if the handler dispatches asynchronously.

### 22.3. Running Keys in Parallel

One approach is matching concurrency to partitions and processing records sequentially per partition. To run multiple keys within the same partition in parallel, use a keyed executor/partitioned processor alongside version checks. Account for rebalances, in-flight tasks, and offset commits before optimizing.

## 23. Changing Partitioning and Ordering Contracts

When increasing partition counts, changing key schemas, or switching topics, treat it as an operational contract change:

1. Identify which keys must keep order.
2. Pick a cutover point and pause/throttle old producers if necessary.
3. Drain old partitions to an offset barrier.
4. Create a new topic/version or stable mapping.
5. Ensure each aggregate is never processed simultaneously across old and new paths.
6. Use `aggregateVersion` to reject stale events.
7. Monitor gaps, duplicates, reordering, and consumer lag.
8. Prepare replay/reconciliation and rollback plans.

Never simply bump partition counts and assume the broker migrates old records to new partitions.

## 24. Global Ordering: When Is It Worth the Cost?

Some domains genuinely require a shared order over a small scope: one account's ledger, a single resource receiving all contending commands, an audit stream with sequence authority, or a replicated state machine.

Keep scope as small as possible. **A global sequence across all orders** is rarely needed when orders are independent.

### 24.1. Sequencer/Leader

A leader issues monotonic sequences. Requires:
- Leader election and epochs.
- Fencing so stale leaders cannot write.
- Durable sequence state.
- Defined behavior when quorum/leader is unavailable.
- Capacity/latency sizing.

If the sequencer is unavailable, requests may stall; if writers self-assign sequences, global uniqueness/order breaks.

### 24.2. Consensus Log

A replicated consensus log places commands into an agreed cluster-wide order. However, quorum/network coordination raises latency, and without quorum the cluster cannot accept writes. It does not automatically form a shared transaction with external services.

### 24.3. Serializable Transactions

A database with `SERIALIZABLE` isolation detects/aborts conflicting transactions within that database. Scope remains bounded to that database/transaction engine; it does not cover Payment APIs or other services' databases.

### 24.4. Correctness Without Global Order

If invariants can be protected at their owners:
- Per-order state uses order version.
- Per-SKU stock uses inventory transactions.
- Per-account balance uses ledger transactions.
- Cross-service checkout uses Sagas.

then no single global stream is required.

## 25. Exercise: Identify Keys and Guarantees

| Scenario | Suitable Key | Guarantee to Consider |
| --- | --- | --- |
| Updating order status | `orderId` | Per-aggregate order + version |
| Debiting same account | `accountId` | Per-account serialization/ledger invariant |
| Reserving a seat | `seatId` | Atomic single-resource transition |
| Holding stock in a warehouse | `sku + warehouseId` | Per-resource atomic capacity |
| Campaign-wide coupon limit | `campaignId` | Shared quota/atomic decrement |
| Notification analytics | No business key needed or load-balancing key | Unordered/at-least-once + dedupe |
| Updating one customer profile | `customerId` | Per-customer version |
| Transferring funds A → B | `transferId` + both account owners | Multi-key transaction/workflow |

Keys must always follow real ownership and invariants.

## 26. Testing Ordering and Concurrency

### 26.1. Same Key, Two Commands

~~~text
Given:
  order-101 version=5, state=PAID

When:
  Command A: StartPacking(expectedVersion=5)
  Command B: Cancel(expectedVersion=5)
  execute concurrently

Then:
  Only one valid transition wins per the state machine.
  The other command gets a clear conflict/terminal state.
  No two incompatible side effects occur.
~~~

### 26.2. Different Keys Can Run in Parallel

~~~text
Given:
  independent order-101 and order-102

When:
  consumer receives events for both

Then:
  both keys can process in parallel
  each aggregate still increments versions sequentially
~~~

### 26.3. Out-of-Order Events

Projection at version 8 receives version 10 then version 9. Verify:
- Version 10 is not wrongly applied if it is a delta.
- Gap is buffered/retried/repaired.
- Version 9 arriving afterward does not regress state.
- Alerts fire when gaps linger.
- Replays do not duplicate side effects.

### 26.4. Partition Rebalances

- Consumer A is processing record v5 and loses ownership.
- Consumer B receives the partition and starts v6.
- A still has an uncancelled async task running.
- Verify fencing/version checks block A from writing after B.
- Offset commits never drop records.

### 26.5. Parallel Outbox Relays

Two relay workers read versions 4 and 5 of the same order. Force version 5 to publish first. Verify the consumer detects the gap and avoids misapplying it; or verify the relay policy preserves per-aggregate publish order.

### 26.6. Partition Expansion

Emit events with the same key before and after increasing partition count. Verify the migration strategy preserves ordering/sequences without old and new consumers overwriting each other.

### 26.7. Retries and Duplicates

- Same `eventId` delivered twice.
- Two events with different `eventId`s sharing the same `aggregateVersion`.
- Command retried with the same idempotency key.
- Retry topic delivers an older event behind a newer one.
- DLQ replay after the aggregate has already reached a terminal state.

### 26.8. Global Quotas

Two hundred customer keys concurrently claim 100 coupons. Per-customer ordering is insufficient. Verify atomic quota owners/escrow allocations never exceed 100.

### 26.9. Assertions

~~~text
aggregate.version never decreases
never apply a delta if prior sequences are missing
one eventId never creates a side effect twice
same key never undergoes two conflicting terminal transitions
global invariant holds when multiple keys run in parallel
outbox event version matches the aggregate commit
~~~

## 27. Observability for Ordering

| Metric | What to Detect |
| --- | --- |
| `aggregate_version_gap` | Consumers missing versions |
| `stale_event_count` | Old events arriving late |
| `duplicate_event_count` | Duplicate messages/events processed |
| `per_key_queue_depth` | Hot keys or per-aggregate backlogs |
| `partition_lag` | Consumers lagging on partitions |
| `processing_out_of_order` | Completion order inverted vs. sequence |
| `dlq_count` / `dlq_age` | Failed events lingering |
| `outbox_publish_lag` | Events unpublished beyond threshold |
| `rebalance_count` | Partition ownership churn |
| `optimistic_lock_conflict` | Concurrent state transitions |
| `global_quota_conflict` | Multiple keys contending on shared resource |
| `hot_key_processing_time` | Single key bottlenecking throughput |
| `reconciliation_backlog` | Unrecovered sequence gaps/workflows |

### 27.1. Trace Fields

Include in spans/logs:
- `aggregateId` (anonymized or bounded cardinality).
- `aggregateVersion`/sequence.
- `eventId`, `correlationId`, `causationId`.
- `topic`/`partition`/`offset`.
- Consumer instance/version.
- Retry count, processing attempt.
- State before/after.

Never put raw `aggregateId`s into unbounded-cardinality metric labels. Logs/traces must comply with PII and secret policies.

### 27.2. Alert by Business Impact

A persistent version gap on an Order can halt fulfillment; a gap on telemetry does not carry the same impact. Alert based on owner, event type, age, and business impact, rather than raw total gap counts alone.

## 28. Common Anti-Patterns

**"Kafka guarantees order, so the whole system is ordered."**  
False. Kafka guarantees order only within a partition; async consumers, retries, and side effects can reorder outcomes.

**"Sorting by timestamp is enough."**  
False. Clock skew, commit delays, and duplicate timestamps prevent timestamps from proving causal/commit order.

**"Using `customerId` as the key protects stock."**  
False. Different customers still compete for the same SKU. Keys must follow the invariant resource.

**"Increasing partition count always boosts throughput safely."**  
False. Key mappings shift, creating two concurrent lanes for the same aggregate across cutover.

**"Consumer concurrency=10 naturally keeps per-key order."**  
Not if code dispatches same-key records concurrently. Per-key serialization or version/CAS is required.

**"Outbox has `createdAt`, so the relay just runs `ORDER BY createdAt`."**  
Insufficient when multiple workers claim/publish concurrently. Use aggregate sequences and relay policies.

**"Idempotency ensures command A runs before B."**  
No. Idempotency handles repeating the same operation; ordering requires sequences/preconditions.

**"Database global sequence automatically equals commit order."**  
No. Sequences may be allocated before transactions commit in a different order.

**"Per-key ordering protects every invariant."**  
No, when invariants span multiple keys, campaign quotas, or cross-resource transfers.

**"Send failed events to DLQ and continue processing all later events."**  
Can leave consumer state missing mandatory transitions. Requires gap/quarantine/replay policies.

**"Late-arriving events should always overwrite because they just arrived."**  
False. Arrival time is not business version; overwriting causes state regression.

**"Having `aggregateVersion` eliminates the need for idempotency."**  
No. Duplicate side effects at the same version can still happen if handlers do not deduplicate.

**"One global queue is the simplest solution."**  
It becomes a bottleneck and single point of coordination. Use only when global total order is genuinely required.

## 29. Practice Exercises

### Exercise 1 — Choosing an Order Key
`OrderCreated`, `PaymentCaptured`, `CancelRequested`, and `ShipmentStarted` all carry `orderId`. Define the key and state transitions so an order is never both canceled and shipped.

### Exercise 2 — Partition Key for Inventory
Inventory spans multiple SKUs and warehouses. Pick the key, analyze hot SKUs, and explain why `customerId` fails to protect stock.

### Exercise 3 — Event Version Gap
Projection at version 8 receives version 10 before version 9. Write strategies for delta vs. snapshot events; define timeouts, DLQ, and reconciliation.

### Exercise 4 — Consumer Concurrency
A Kafka partition has offsets 100, 101, 102 for the same `orderId`. Consumer polls sequentially yet dispatches to an executor; 101 finishes before 100. Fix the design and offset commits.

### Exercise 5 — Global Quota
Campaign quota 1,000, partitioned by `customerId`. Design atomic quota decrements or escrow allocations and describe trade-offs when one shard runs out of allowance.

### Exercise 6 — Expanding Partitions
Topic scales from 12 to 24 partitions. Describe key-remapping risks and a cutover/drain/version-validation plan.

### Exercise 7 — Timestamps and Causality
Service A records `occurredAt=10:00:01.100`; service B records a dependent event `occurredAt=10:00:00.900` due to clock skew. Show why timestamp sorting fails and how to use `causationId`/`aggregateVersion`.

### Exercise 8 — Outbox Relay
Two workers publish aggregate versions 4 and 5 out of order. Choose relay serialization, partition keys, and consumer gap handling.

### Exercise 9 — Multi-Account Transfer
A transfer must debit A and credit B; each account has per-key ordering. Design the transfer state machine and handle partial success/retries/reconciliation.

### Exercise 10 — Evaluating Global Ordering
A product team wants one incrementing sequence for every company event. Identify which requirements truly need total order, propose narrower scopes, and calculate sequencer costs.

## 30. Pre-Commitment Ordering Checklist

### Business Scope
- [ ] Explicitly stated which business key requires ordering.
- [ ] Key reflects the actual resource/invariant owner.
- [ ] Identified invariants spanning multiple keys.
- [ ] Did not demand global total order for independent aggregates.
- [ ] Causal dependencies and state machines documented.

### Producer/Storage
- [ ] Owner issues `aggregateVersion`/sequence inside the transaction.
- [ ] State transitions use expected state/version or atomic constraints.
- [ ] Outbox events commit alongside state.
- [ ] Relay avoids inverting versions per aggregate, or consumers handle gaps.
- [ ] Partition keys are stable with a plan for partition-count changes.

### Consumer
- [ ] Same key never executes conflicting concurrent side effects.
- [ ] Duplicate events are deduplicated.
- [ ] Stale versions are safely ignored.
- [ ] Version gaps are buffered/retried/snapshotted/reconciled appropriately per event type.
- [ ] Offsets/acks commit only per processing semantics.
- [ ] Retries/DLQs/replays do not corrupt sequences.
- [ ] Rebalances/stale workers have fencing/version protection when needed.

### Global Invariants
- [ ] Campaign quotas, stock, and multi-account ops have dedicated owners/atomic coordination.
- [ ] Never claim global guarantees from per-key ordering.
- [ ] If using sequencers/consensus, evaluated availability, latency, and failover.
- [ ] Epochs/fencing exist if leaders/leases can shift.
- [ ] Reconciliation exists when services do not share transactions.

### Operations
- [ ] Metrics cover gaps, stale events, duplicates, hot keys, partition lag, outbox lag.
- [ ] Alerts reflect age and business impact.
- [ ] Load tests include hot keys and cross-key contention.
- [ ] Runbooks exist for partition migrations/replays.
- [ ] Contracts explicitly state scope, duplicates, ordering, and version semantics.

## 31. Sample ADR

~~~markdown
# ADR: Business-Key Ordering Strategy

## Context
- Aggregate/resource:
- Business invariant:
- Competing operations/events:
- Throughput and hot-key profile:
- Participating services/queues/databases:

## Ordering requirement
- Key:
- Scope: per entity / partition / causal / global
- Ordering point: accepted / committed / published / processed
- Duplicate delivery policy:
- Out-of-order/gap policy:
- Snapshot vs delta event semantics:

## Decision
- Partition key:
- Aggregate version/sequence:
- Producer/outbox serialization:
- Consumer concurrency:
- Inbox/deduplication:
- Retry/DLQ/replay:
- Optimistic/pessimistic concurrency:
- Cross-key coordination:
- Fencing/epoch:
- Global sequencer (only if truly required):

## Alternatives
- Single global queue:
- Per-key partitions:
- Actor/single writer:
- Database serialization:
- Materialized state/version checks:

## Consequences
- Throughput:
- Tail latency:
- Hot-key risk:
- Availability/failover:
- Operational complexity:
- Reconciliation requirements:

## Validation
- Concurrent same-key commands:
- Different-key parallelism:
- Duplicate/out-of-order events:
- Rebalance and partition expansion:
- Global quota/cross-key invariants:
- DLQ/replay:
- Metrics and alerts:
~~~

## 32. Summary

**Ordering must be defined by the business scope requiring protection.** Independent aggregates can run in parallel; operations on the same aggregate or resource require a verifiable order. Broker partitions, aggregate versions, database transactions, causal metadata, and global sequencers offer different layers of guarantees that must not be conflated.

Principles to remember:

1. **Choose business keys by invariants.** `orderId` protects an order's state; `sku`/`warehouse` protects stock; `campaignId` protects shared quotas.
2. **Distinguish per-key, per-partition, causal, and global order.** Never advertise guarantees broader than your actual mechanisms.
3. **Use owner-side versions/sequences.** Timestamps and arrival order never prove commit order.
4. **Broker order is not end-to-end order.** Consumer concurrency, retries, DLQs, rebalances, and side effects can invert results.
5. **Idempotency and ordering solve two different problems.** Both are needed under duplicates and concurrent commands.
6. **Per-key ordering does not protect multi-key invariants.** Shared quotas, multi-SKU carts, and transfers need owner transactions/coordination.
7. **Global ordering has costs.** Restrict it to scopes genuinely needing it, backed by sequencers/consensus/fencing and failover plans.
8. **Test both normal operation and failures.** Duplicates, gaps, hot keys, partition expansion, consumer crashes, and replays are part of the contract.

Final review question: **"Which ordering is genuinely required to uphold the invariant, who has authority to issue sequences, and what happens when an older event arrives after a newer one?"** A sound design answers all three while letting independent business keys run in parallel.
