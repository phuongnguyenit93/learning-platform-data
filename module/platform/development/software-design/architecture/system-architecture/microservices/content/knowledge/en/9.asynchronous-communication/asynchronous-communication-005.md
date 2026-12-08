# Partitioning, Message Keys, and Ordering Guarantee Scopes in Microservices Asynchronous Communication

> **Context:** Software Design Architecture → System Architecture → Microservices → Asynchronous Communication.  
> **Goal:** Understand how partitions and message keys define ordering scopes; choose keys based on business invariants; protect state against concurrency, retries, duplicates, rebalances, and replays; design systems that process in parallel while preserving the orderings that truly matter.

## 1. Why Is Event Ordering Not Solely the Broker's Concern?

In Microservices, a business journey often emits multiple events over time:

~~~text
OrderCreated(orderId=O-101, version=1)
OrderSubmitted(orderId=O-101, version=2)
PaymentAuthorized(orderId=O-101, version=3)
OrderCancelled(orderId=O-101, version=4)
~~~

If a consumer applies `Cancelled` first and then overwrites it with a late `Submitted`, the final state is wrong. If a service sends a confirmation email after the order was already canceled, the user receives confusing information. If a financial consumer processes a debit twice due to redelivery, the consequences are even worse.

At the same time, the system must process thousands of independent orders in parallel. Forcing all events across all orders to run sequentially in a single stream can protect one form of order, but degrades throughput, wait time, and availability.

Therefore, the first question is:

**Which messages must be processed in order relative to one another to preserve correctness, and which messages can be processed in parallel?**

Issues to examine end-to-end:

1. Does the producer emit events in business order?
2. Does the message key route events of the same entity into the same ordering scope?
3. Does the broker provide ordering per partition, queue, or message group?
4. When a consumer receives in order, does it also commit results in order?
5. Do retries or DLQs allow a later event to overtake an earlier failing event?
6. Do rebalances, crashes, replays, and key migrations cause older events to reappear?
7. Does the state store enforce versioning and idempotency against stale mutations?

Ordering guarantees must be defined by **observable business outcomes**, not merely by inspecting the order records appear in a log.

## 2. Terms to Distinguish

| Term | Meaning | Example |
|---|---|---|
| Partition | A shard of data/stream for storage and parallel processing | Kafka topic with 12 partitions |
| Message key | Value used to route or group related messages | `orderId`, `accountId` |
| Partitioning function | Rule mapping a key to a partition | Hash function or routing policy |
| Offset | Record position within a partition log | Partition 3, offset 542 |
| Producer order | Order in which producer sends / broker accepts records | Event v2 appended after v1 |
| Delivery order | Order in which broker delivers records to a consumer | Consumer receives A then B |
| Processing order | Order in which handlers start executing | B may start before A finishes |
| Completion order | Order in which results/transactions commit | B may commit before A |
| Per-key order | Order among messages sharing one key | Events of Order O-101 |
| Per-partition order | Order of records within one partition | Offset 10 before offset 11 |
| Global order | A single total order across the whole stream | Not natively provided across multiple Kafka partitions |
| Causal order | Order dictated by cause-and-effect relationships | Submit before Cancel of the same order |
| Aggregate version | Mutation version of a business entity | Order version 7 |
| Idempotency | Reprocessing creates no unintended additional effects | Event received twice still creates one reservation |
| Sequence gap | Detecting a missing event under an ordering contract | Applied v7, then received v9 |
| Rebalance | Reassigning partitions across a consumer group | A partition moves from A to B |
| Replay/redrive | Re-reading old messages from log, retry, or DLQ | v8 reappears when projection is already at v10 |

**Important note:** Brokers can guarantee storage or delivery order within a defined scope, but do not automatically guarantee the order of **database commits**, sending emails, calling payment providers, or external side effects when a consumer uses multiple workers.

## 3. Ordering Map from Domain to Final State

~~~text
Domain state transition
          |
          v
Database transaction + Outbox
          |
          v
Producer / Publisher
          |
          v
Broker Topic / Queue
          |
          v
Consumer poll or receive
          |
          v
Application handler / worker pool
          |
          v
Database write / external side effect
          |
          v
ACK or offset commit
~~~

Ordering can break at every boundary:

- **Domain → Outbox:** concurrent transactions emit events for the same aggregate, yet the outbox dispatcher publishes out of order.
- **Publisher → Broker:** multiple competing producers; network arrival order does not reflect commit order.
- **Broker → Consumer:** partitions are independent; no total order exists across them.
- **Consumer → Worker:** handler dispatches asynchronously, and a later task finishes faster.
- **Worker → DB:** a later transaction commits first or overwrites newer state.
- **DB → ACK:** DB committed, yet consumer crashes before confirming, leading to redelivery.
- **Retry/DLQ → Consumer:** an older event returns after a newer event.

A resilient design typically combines **stable keys + sequence/version + idempotency + transaction/concurrency control + retry policies**. No single broker flag solves every layer.

## 4. Where Does Kafka Guarantee Ordering?

Apache Kafka stores records in each **partition log** with monotonically increasing offsets. A consumer reads records from a partition in log order during `poll`. Within a consumer group, a partition is typically assigned to one member at a time per the assignment strategy.

Example:

~~~text
Topic: orders.events

Partition 0:
  offset 10: O-101 v1
  offset 11: O-205 v1
  offset 12: O-101 v2
  offset 13: O-205 v2

Partition 1:
  offset 21: O-303 v1
  offset 22: O-303 v2

Partition 2:
  offset  8: O-507 v1
~~~

Kafka knows offset 10 precedes offset 12 in partition 0, yet **there is no built-in notion of whether offset 12 in partition 0 happened before or after offset 21 in partition 1**. Offsets only carry meaning within their partition.

If all messages for O-101 use the same key, same partitioner, and same partition count over their active period, they typically land in the same partition. When producers emit in domain order, that forms the foundation for per-order log ordering.

### Conditions Not to Forget

- Same key does not guarantee **producers publish in domain order** when multiple producers race.
- Changing partition counts or partitioner algorithms can route the same key to a different partition.
- Polling in offset order does not mean handler side effects finish in offset order if the application dispatches to parallel workers.
- Crashes/rebalances can redeliver already-processed records.
- Kafka transactions / exactly-once semantics have specific scope inside Kafka; they do not automatically cover external DBs or providers.
- Kafka uses retention/compaction, so replaying full history is not always possible.

Accurate phrasing: **Kafka provides ordering within a single partition log; state-machine correctness also depends on producers, key mapping, consumers, and storage.**

## 5. Why Is the Message Key a Business Decision?

A good key represents the scope that requires serialization.

| Flow | Usually Suitable Key | Reason |
|---|---|---|
| OrderCreated/Submitted/Cancelled | `orderId` | Transitions of a single order |
| CustomerProfileChanged | `customerId` | Profile versions of one customer |
| SubscriptionStarted/Renewed/Cancelled | `subscriptionId` | Subscription lifecycle |
| PaymentAuthorized/Captured/Refunded | `paymentId` | States of one payment |
| AccountCredited/Debited | `accountId` | Per-account balance invariants |
| ShipmentDispatched/Delivered | `shipmentId` | Delivery sequence |
| StockReserved/Released | `stockBucketId` or `sku:warehouseId` | Inventory contention within the same bucket |
| DeviceTelemetry | `deviceId` | Observation order per device |

There is no universal key for all services. One event might carry `orderId`, `customerId`, `sku`, and `paymentId`; the choice depends on **what must be protected when concurrent events compete**.

### Overly Broad Keys

`Key=tenantId` pushes every message of a tenant into one partition. If a tenant has millions of independent orders, it creates unnecessary hot partitions. `Key=orderId` allows independent orders to run in parallel.

### Overly Narrow Keys

`Key=random messageId` scatters each event across partitions, losing lifecycle grouping for an Order. If the application needs v1→v2→v3 state transitions, that choice is hazardous unless a durable reordering/versioning layer exists.

### Keying by Invariant Boundary

Choose the **narrowest key that still covers the invariant requiring ordering**. If an invariant spans two accounts, partitioning per account does not automatically make a transfer between two accounts atomic. You also need a ledger/process manager or appropriate transactional boundary.

## 6. Inventory Example: `key=orderId` vs. `key=sku`

Inventory receives:

~~~text
Reserve(order=O1, sku=A, qty=2)
Reserve(order=O2, sku=A, qty=5)
Reserve(order=O3, sku=B, qty=3)
~~~

With `key=orderId`, O1 and O2 can run on two partitions, both contending for `sku=A`. That is **not necessarily wrong** if Inventory DB protects stock via transactions, locks, optimistic concurrency, or atomic updates.

With `key=sku`, all commands for `sku=A` land in one stream, reducing application-level contention. However, a bestselling product becomes a hot key.

If each warehouse tracks its own stock, `key=sku:warehouseId` shards by location, yet moving stock between two warehouses spans two keys and needs coordination.

**Partition keys do not replace database concurrency control.** Key selection shapes workload layout and ordering; transactions and state machines enforce correctness under races, redeliveries, and multiple write paths.

## 7. Partition Count and Parallel Consumers

Suppose a Kafka topic has 8 partitions and a consumer group has 4 members:

~~~text
Consumer A: partition 0, 4
Consumer B: partition 1, 5
Consumer C: partition 2, 6
Consumer D: partition 3, 7
~~~

This is an illustrative assignment. Scaling from 4 to 8 members can assign one partition to each member. Scaling to 12 members yields no extra partition-level parallelism for an 8-partition topic; some members will own zero partitions of that topic.

Yet throughput also depends on:

- Processing speed per message.
- Key distribution and hot keys.
- Batch size, network, serialization.
- Database connections, locks, external provider quotas.
- Handler concurrency and commit order.
- Rebalances, retries, message age, and backpressure.

One hot partition can lag severely even while other partitions sit idle. Adding consumers will not fix a hot partition driven by a single strictly sequential key.

Do not pick partition counts based solely on today's instance count while ignoring future capacity and the migration cost of changing mappings later.

## 8. `Hash(key)` and Key Serialization Rules

A common illustrative formula:

~~~text
partition = positiveHash(serializedKey) mod partitionCount
~~~

This is not a mandatory specification for every Kafka partitioner or broker. Real clients can use custom hash functions, sticky strategies, explicit partitions, or custom routing.

Business-identical keys may not produce identical bytes:

~~~text
"ORDER-100"
"order-100"
" ORDER-100 "
UUID text vs UUID binary bytes
tenant + orderId joined without separators
~~~

A key contract should specify:

~~~text
Stream: ordering.events.v2
Key: tenantId + ":" + canonicalOrderId
Encoding: UTF-8
Case: canonical form, consistent for all producers
Null key: not allowed for lifecycle changes
Owner: Ordering
Partitioner: documented client/routing policy
Partition count migration: explicit change procedure required
Ordering scope: per Order aggregate; no cross-order total order
~~~

For composite keys, prevent collisions. `("AB","C")` and `("A","BC")` both yield `"ABC"` if concatenated without a delimiter; if components can contain the delimiter, escape them or use length-prefixed encoding.

**Null keys** cannot be relied on for per-entity routing. Clients may distribute null keys using strategies that make no guarantee of landing in the same partition.

## 9. What Happens When Partition Count Increases?

Suppose key `O-101` routed to partition 2 when the topic had 6 partitions. After increasing to 12, the same key may route to partition 8.

~~~text
Before migration:
  partition 2: O-101 v40, O-101 v41

After migration:
  partition 8: O-101 v42, O-101 v43
~~~

If the partition 8 consumer processes v42 before partition 2 finishes v41, business completion order can invert. Kafka does not stitch a total order across two partitions.

Mitigations:

1. Identify upfront which topics/keys truly require strict ordering.
2. Pick an appropriate anticipated partition count if changing it later carries high risk.
3. Have a migration/cutover plan to drain or reconcile older records per key.
4. Use `aggregateVersion` and idempotency to detect stale, missing, or out-of-order events.
5. Consider a new topic, virtual shards, or controlled routing instead of unplanned partition expansion.
6. Test scenarios where old and new producers coexist, consumer lag remains, and retry/DLT backlogs exist.
7. Never claim migration is safe merely because the broker supports increasing partition counts.

A key can keep the same scope **within each epoch** without keeping the same physical partition across a migration. Contracts must distinguish the two.

## 10. Key Skew and Hot Partitions

A key receiving 50% of all messages will overload its partition:

~~~text
p0:   40 messages/second
p1:   45 messages/second
p2:  950 messages/second  <-- one hot aggregate
p3:   52 messages/second
~~~

Adding partitions or consumer instances may not help if one aggregate must run sequentially.

Mitigation directions:

- Measure distribution, lag, and processing time per partition/key group.
- Verify whether every event of the hot key actually needs strict total ordering.
- Split the aggregate into independent sub-aggregates if the domain permits.
- Batch/coalesce updates with compatible semantics.
- Optimize DB contention, serialization, caching, and external calls.
- Isolate workloads by tenant/capability where contracts permit.
- Set backlog/age SLOs and backpressure.
- Accept bounded throughput for an invariant requiring strict serializability when safe splitting is impossible.

Do not append random suffixes to split a hot key if doing so breaks invariants. For instance, an account balance cannot arbitrarily write debits across two "salted accounts" and merge with last-write-wins.

## 11. Producers Can Break Ordering Before the Broker Receives Anything

Two instances of Ordering mutate the same order:

~~~text
Server A commits Order v10
Server B commits Order v11

A is delayed before publishing v10.
B publishes v11.
A publishes v10.
~~~

Both events use `key=O-101`, yet the broker may append v11 before v10. Keys only pick partitions; they do not automatically know domain transaction order.

Required:

- A single source of truth determining `aggregateVersion` per transaction.
- Optimistic locking or serialization for concurrent writes.
- Transactional outbox persisting event intent alongside business state changes.
- Outbox dispatcher enforcing per-aggregate order, rather than dispatching two records for the same aggregate concurrently.
- Proper producer ack/failure handling and idempotent sending.
- Consumer version guards preventing stale events from overwriting newer state.

Never use timestamps from different servers as an absolute order. Clock skew and network delays prevent wall-clock logging times from replacing `aggregateVersion`.

## 12. Transactional Outbox Does Not Solve Ordering Automatically

Outbox reduces dual-write failures between DB and broker:

~~~text
BEGIN
  Update Order to v11
  Insert outbox event for v11
COMMIT

Outbox dispatcher:
  Read pending events
  Publish to broker
  Mark as published
~~~

This keeps events durable alongside business transactions. Yet if two dispatchers publish v11 before v10, per-aggregate ordering still breaks. If publish succeeds and the service crashes before marking published, the event can be published again.

Verify:

- Sequence/ordering rests on `aggregateVersion` or well-defined commit order.
- Dispatchers can parallelize across aggregates while preserving order within the same aggregate.
- Publish retries do not let a later event overtake an earlier one when forbidden by contract.
- `EventId` stays unchanged across retries of the same event.
- Consumers handle duplicates and stale events.
- Outbox lag, retry counts, gaps, and publish failures are measured.
- During schema migrations, older queued events can still arrive after new code deploys.

An outbox table with an auto-increment ID does not always equal commit order under all DB concurrency scenarios; design around actual database semantics.

## 13. Consumer Versioning: Preventing State Regression

Projection example:

~~~text
orderId = O-101
currentVersion = 7
status = SUBMITTED
~~~

When a consumer receives event version `v`:

- **`v = current + 1`:** apply event if transition is valid, increment version in the same transaction.
- **`v <= current`:** duplicate or stale event; do not apply or regress state.
- **`v > current + 1`:** gap detected; durably persist pending or trigger reconciliation per policy.
- **`v` unrelated to the same sequence:** requires a different contract; do not compare across incompatible sequences.

Pseudocode:

~~~text
onEvent(event):
    begin transaction
    state = loadForUpdate(event.aggregateId)

    if event.version <= state.appliedVersion:
        commit
        return STALE_OR_DUPLICATE

    if event.version > state.appliedVersion + 1:
        persistPendingGap(event)
        commit
        return WAITING_FOR_PREDECESSOR

    verifyTransition(state, event)
    apply(state, event)
    state.appliedVersion = event.version
    commit
    return APPLIED
~~~

Perform the comparison and mutation in one transaction or atomic compare-and-set so two workers cannot both read an older version and overwrite each other.

### Do Not Assume Versions Are Always Contiguous Unless Contracted

If a consumer subscribes only to a subset of event types for an aggregate, versions can jump because of unsubscribed events. If starting from snapshot v100, do not expect the first event to be v1.

Choose a **consumer-specific sequence**, or define rules for applying snapshots/latest state. The `current + 1` check is only valid when the consumer is guaranteed to see every version in that sequence.

## 14. Gap Detection and Missing Predecessors

Suppose a consumer is at v7 and receives v9:

~~~text
Applied: O-101 v7
Received: O-101 v9
Missing: O-101 v8
~~~

Possible causes:

- v8 arrived later than v9 due to publish concurrency.
- v8 landed in another partition after migration.
- v8 is sitting in a retry topic or DLQ.
- v8 was lost due to a dual-write bug.
- v8 was purged by retention/compaction.
- Version sequence is non-contiguous per consumer contract.
- Publisher or consumer bug.

Handling steps:

1. Record the gap with `eventId`, key, expected/actual versions, and correlation ID.
2. Do not blindly apply v9 if invariants require v8.
3. Store v9 in a durable pending store with age/size caps, or pause the key per policy.
4. Locate v8 from outbox, event log, or source of truth.
5. If found, durably replay with version guards/idempotency.
6. Otherwise, consider rebuilding from snapshot or reconciling per contract.
7. Alert if the gap persists beyond SLO.

Do not hold gaps purely in memory and ACK the broker, since a crash will lose the event. Also do not hot-retry an event endlessly while its predecessor is missing.

## 15. Duplicates and Ordering Are Distinct Problems

A consumer may process v8 successfully:

~~~text
1. Receive O-101 v8
2. Commit database state v8
3. Crash before ACK or commit offset
4. Broker redelivers O-101 v8
~~~

Without deduplication, the same event could resend emails, duplicate reservations, or adjust balances twice.

Solutions:

- **Inbox / `messageId` dedup:** record `consumer + messageId` with a unique constraint.
- **`AggregateVersion`:** prevent re-applying older or identical versions.
- **Business operation key:** two messages with different IDs but the same business intent must still produce no duplicate effects.
- **Atomic state change:** processed marker and domain mutation share the same DB transaction whenever possible.
- **External idempotency:** payments/refunds/bookings require provider idempotency keys or lookup and reconciliation.
- **ACK after durable outcome:** commit DB before ACK, expecting redeliveries.

Example:

~~~sql
CREATE TABLE consumed_messages (
  consumer_name VARCHAR(100) NOT NULL,
  message_id VARCHAR(150) NOT NULL,
  consumed_at TIMESTAMP NOT NULL,
  PRIMARY KEY (consumer_name, message_id)
);
~~~

If the processed marker is committed separately **before** the domain mutation, a crash causes redeliveries to be skipped even though the business effect never happened. Never use an inbox table that way.

## 16. Consumer Poll Order Differs from Commit Order

A Kafka consumer polls two records from the same partition:

~~~text
offset 100: O-101 v8
offset 101: O-101 v9
~~~

The application runs:

~~~java
for (ConsumerRecord<String, OrderEvent> record : records) {
    executor.submit(() -> handle(record));
}
~~~

Because the worker pool runs multiple threads, v9 can commit before v8. The broker delivered records in offset order, yet the application did not preserve **completion order**.

Options:

- Process sequentially within a partition if throughput suffices.
- Use a per-key serial executor/actor.
- Allow parallel computation but serialize commits by key/version.
- Use commutative domain operations if the contract permits out-of-order application.
- Keep optimistic concurrency/version guards even with a serial executor to survive crashes, replays, and alternate write paths.

### Offset Commits Under Parallel Processing

~~~text
offset 100 = PROCESSING
offset 101 = DONE
offset 102 = DONE
offset 103 = PROCESSING
~~~

Do not commit past 102 just because 101/102 finished. On crash, 100 would be skipped. Track **contiguous completed progress**. If a failed record is durably handed off to retry/DLT, committing can be valid under the designed workflow, while still respecting business key ordering.

Do not confuse broker ACK with business completion: a message can be durably handed off to pending-gap/reconciliation and the original delivery ACKed if the contract ensures proper continuation.

## 17. Rebalances and In-Flight Old Tasks

When a new consumer joins a group or a member leaves, Kafka reassigns partitions.

~~~text
Consumer A owns partition 3.
A receives O-101 v8; async task still running.

Rebalance:
  partition 3 moves to Consumer B.
B reads from last committed offset.
A's old task may still be running.
~~~

While the broker manages group ownership, A's in-flight application task can still write to the DB after B starts. That is why you need:

- Drain/cancel tasks when partitions are revoked, with bounded timeouts.
- Never commit offsets before confirming work completed.
- Version guards and idempotency in the database.
- Fencing tokens/epochs when stale writers must be blocked; the write target must actually validate tokens.
- Testing for crashes, rolling deploys, long GC pauses, and network partitions.
- Monitoring rebalance counts/durations and duplicate processing.

Static membership or cooperative rebalancing can reduce disruption in suitable setups, yet never replace correctness controls.

## 18. Kafka Producer Retries and Idempotence

A producer can send batch A then B. If A hits a transient error and retries later, improper settings can let B persist before A. Idempotent producers with appropriate in-flight and retry settings preserve producer-level ordering within a partition, depending on client/version semantics.

Do not assume:

- Idempotent producer guarantees causal order across two independent producers.
- Kafka transactions ensure exactly-once with external payment providers.
- Same key guarantees records are published in business commit order.
- `send()` returning a future means the event is already durably stored.
- Generating a new event ID on retry helps deduplicate the same intent.

Producer checklist: authoritative owner, stable key/serializer, `eventId`, `aggregateVersion`, durable publish/outbox, broker acknowledgement, retry policy, and ordered dispatch.

## 19. SQS Standard vs. SQS FIFO

### SQS Standard

SQS Standard offers flexible distributed throughput without strict ordering guarantees. Duplicates and out-of-order deliveries can occur. Consumers require idempotency and versioning when mutating state.

### SQS FIFO

SQS FIFO uses **`MessageGroupId`** to group messages requiring sequence within the same group. Independent groups can process in parallel. `MessageDeduplicationId` or content-based deduplication provides deduplication within a defined window; it does not replace long-term business idempotency.

~~~text
Queue: orders.fifo

Group O-101:
  Created v1
  Submitted v2
  Cancelled v3

Group O-202:
  Created v1
  Submitted v2
~~~

Things still to check:

- Do producers send to the same group in business order?
- Can multiple producers on the same group create races?
- Is the visibility timeout long enough for the handler?
- Do undeleted messages block the group or cause redelivery?
- Do DLQs/redrives break desired ordering?
- Are `MessageGroupId` and `DeduplicationId` stably scoped?
- If side effects occurred yet `DeleteMessage` failed, is idempotency protecting against duplicates?

FIFO supports group-scoped ordering, not once-only charge/refund guarantees on external systems.

## 20. RabbitMQ Queues and Concurrency

RabbitMQ queues preserve enqueue/dequeue order under certain conditions; however, multiple consumers, prefetch, and reject/requeue can alter **completion order**.

~~~text
Queue receives: A, B

Consumer 1 receives A -> slow DB transaction
Consumer 2 receives B -> fast DB transaction

Commit order: B before A
~~~

Mitigations:

- Route the same business key to the same logical queue/shard.
- Use serial consumers or single-active-consumer where suitable.
- Tune prefetch, concurrency, ACK/NACK, and requeue policies.
- Enforce version guards against replay and stale writes.
- Plan routing migrations when changing shard queue counts.
- Test poison messages and head-of-line blocking.

RabbitMQ does not have an identical Kafka partition-offset model. You can use a consistent-hash exchange or manage shard queues directly, in which case migration, assignment, and key guarantees become your architecture's responsibility.

## 21. Comparison of Guarantee Scopes

| System / Mechanism | Ordering Scope You Can Rely On | Not Automatically Guaranteed |
|---|---|---|
| Kafka partition | Log record order by offset | Cross-partition order; DB commit order |
| Kafka consumer group | Partition assignment to members | Exactly-once side effects after crashes |
| SQS Standard | No strict ordering guarantee | Per-key delivery order |
| SQS FIFO group | Order by `MessageGroupId` when used properly | Global order; external exactly-once |
| RabbitMQ queue | Enqueue/dequeue per configuration and conditions | Completion order with competing consumers |
| Transactional outbox | Records publish intent in the same DB transaction | Publish order if dispatcher runs improperly |
| Single-thread handler | Processing order within the thread | Duplicates and side effects outside transactions |
| Per-key serial executor | In-runtime serialization by key | Durability/crash recovery if memory-only |
| `AggregateVersion` check | Prevents state regression per contract | Recovering missing events without a source |

"Preserves ordering" must always include **scope and conditions**. Event contracts should explicitly state what is guaranteed and what is not.

## 22. Retries, DLQs, and Redrives Can Break Ordering

~~~text
partition P:
  O-101 v10 -> fails, sent to retry
  O-101 v11 -> succeeds
  O-101 v10 -> returns after delay
~~~

If v10 is a mandatory prerequisite before v11, processing v11 right away can produce invalid state. If v11 is a self-contained full snapshot, the consumer might safely ignore v10 per policy. Those are two different use cases.

Strategies:

1. **Block partition:** do not advance to v11 until v10 succeeds; preserves strict order at the cost of head-of-line blocking for other keys.
2. **Pause/buffer per key:** let independent keys proceed while holding v11 of O-101 in a durable pending store.
3. **Skip-to-DLQ with version guard:** advance the log without applying events missing predecessors; resolve via reconciliation.
4. **Rebuild projection:** when a complete state/snapshot source exists and replaying causes no dangerous side effects.
5. **Compensate:** for business actions that cannot be undone via state overwrite.

Never blindly adopt "after N attempts send to DLQ and move to the next record" if the domain requires strict sequencing and lacks gap handling.

### Poison Messages and Head-of-Line Blocking

A single unparseable record can stall an entire partition. Skipping it risks leaving missing history. Decide by stream type:

- Financial ledger: may require halting and investigating first.
- Rebuildable read projection: can quarantine, resync via snapshot, and continue.
- Notification: may drop expired notices, with auditing if delivery commitments exist.
- Inventory reservation: inspect current order state, existing reservations, and stock accuracy.

A DLQ is an **isolation mechanism**, not an automatic consistency fix. Redrives must verify current `aggregateVersion`, idempotency, and business deadlines.

## 23. Replay, Log Compaction, and Historical Data

Kafka records can be re-read within retention limits. With log compaction, older values for the same key can be removed, fitting certain state changelogs without preserving full event history.

Distinguish:

- **Event sourcing history:** requires retaining all events per policy to replay every transition.
- **Compacted state topic:** can recover latest values per key, yet does not guarantee all intermediate changes survive.
- **Read model rebuild:** reconstructs projections from sufficient snapshots/logs without necessarily re-triggering side effects.
- **Business command replay:** might re-issue payments/emails/refunds; demands idempotency and authorization.
- **DLQ redrive:** deliberate reprocessing of failed messages, distinct from normal polling.

Never reset offsets to the beginning of a topic without checking retention, schema compatibility, and side-effect impact. Replaying older events when state is already ahead requires clear stale/gap policies.

## 24. Cross-Partition Ordering and Multi-Aggregate Transactions

Transfer example:

~~~text
Transfer T-900:
  Debit Account A
  Credit Account B
~~~

With `key=accountId`, Debit A and Credit B can enter two different partitions. **There is no total order across two partitions.** Partition ordering does not create an atomic transaction spanning two accounts.

Approaches:

- Ledger/accounting service with an appropriate transactional boundary.
- Process manager / Saga with `transferId`, durable state, and reconciliation.
- Per-account versioning and transfer-level idempotency.
- Explicit `PENDING`/`CONFIRMED` states for async execution.
- A narrowly scoped coordinator/sequencer if total order is genuinely required.

Do not force every enterprise event into a single partition just for transfers. Usually you need per-aggregate ordering combined with workflow consistency, not global order.

### Causal Order Differs from Timestamp Order

An event on machine A timestamped `10:00:00.100` and on machine B timestamped `10:00:00.050` does not prove B happened before A in business causality. Network delays, clock skew, and async publishing make wall-clock times unreliable for absolute commit order. Use versions/sequences or domain-persisted causal dependencies.

## 25. Event Time, Ingestion Time, and Watermarks

In stream processing, key timestamps include:

- **Event time:** when the event occurred at the source.
- **Ingestion time:** when the streaming system received it.
- **Processing time:** when the consumer computed over it.
- **Watermark:** event-time progress metric used in windowing to tolerate bounded lateness.

For example, telemetry `e1` occurred at `10:00:01` yet arrived after `e2` at `10:00:02`. The broker might append `e2` before `e1`. A stream processor can group by event-time windows for analytics even when processing order differs from event-time order.

**Watermarks do not replace `aggregateVersion` for `OrderSubmitted`/`Cancelled`.** They fit windowed analytics and late-data aggregation; state machines need causality rules and business invariants.

For late events, define whether windows update, emit to side outputs, or drop after allowed lateness. These choices impact reporting accuracy and data SLOs.

## 26. Message Envelope for Per-Aggregate Ordering

~~~json
{
  "eventId": "evt-8af1",
  "eventType": "OrderSubmitted",
  "eventVersion": 2,
  "aggregateType": "Order",
  "aggregateId": "O-101",
  "aggregateVersion": 8,
  "producer": "ordering-service",
  "occurredAt": "2026-11-11T08:00:00Z",
  "correlationId": "checkout-4e1",
  "causationId": "submit-command-901",
  "payload": {
    "orderId": "O-101",
    "status": "SUBMITTED"
  }
}
~~~

The broker record key can be `tenantId:aggregateId`, set separately from the JSON body. Do not trust a `partitionKey` field inside JSON if the producer never actually passed it to broker metadata.

Useful fields:

- `eventId` for deduplication.
- `aggregateId` and `aggregateVersion` for state guards.
- `eventType`/`eventVersion` to select schemas/handlers.
- `correlationId`/`causationId` to trace flows.
- `occurredAt` to measure message age, not as a sequence replacement.
- `owner`/`producer` to identify the source of truth.
- Tenant scope when needed, with authorization and data protection.

A message need not embed the entire `Order` object. Lean payloads protect data, avoid coupling, and reduce broker overhead.

## 27. Java: Kafka Producer with a Stable Key

Spring Kafka example:

~~~java
import org.springframework.kafka.core.KafkaTemplate;

public final class OrderEventPublisher {
    private final KafkaTemplate<String, OrderEvent> template;

    public OrderEventPublisher(KafkaTemplate<String, OrderEvent> template) {
        this.template = template;
    }

    public void publish(OrderEvent event) {
        if (event.orderId() == null || event.orderId().isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }

        String key = event.tenantId() + ":" + event.orderId();
        template.send("ordering.events", key, event);

        // Production must observe the asynchronous send outcome;
        // use outbox or an appropriate reliable publish mechanism,
        // never treat send() returning as durable broker persistence.
    }
}
~~~

This is a conceptual example assuming `OrderEvent` accessors and configured serializers. Production requires canonical keys, schema evolution, acknowledgments, retry/idempotent producers, and domain-ordered emission. Even when multiple Order instances publish with the same key, consumers still need version guards.

## 28. Java: Consumer Using a Version Guard

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderProjectionListener {
    private final OrderProjectionUseCase useCase;

    public OrderProjectionListener(OrderProjectionUseCase useCase) {
        this.useCase = useCase;
    }

    @KafkaListener(
        topics = "ordering.events",
        groupId = "order-projection"
    )
    public void consume(OrderEvent event) {
        useCase.applyIdempotentlyWithVersionGuard(event);
    }
}
~~~

Service-layer pseudocode:

~~~text
@Transactional
applyIdempotentlyWithVersionGuard(event):
  state = repository.lockByOrderId(event.orderId)

  if inbox contains event.eventId:
      return ALREADY_APPLIED

  if event.aggregateVersion < state.expectedNext:
      return STALE_EVENT

  if event.aggregateVersion > state.expectedNext:
      persistGapForReconciliation(event)
      return WAITING_FOR_GAP

  domainCheckAndApply(event, state)
  state.expectedNext++
  inbox.insert(event.eventId)
  commit
  return APPLIED
~~~

Pseudocode is not directly compilable code: it needs concrete types, transaction/repository wiring, error mapping, and an idempotency store. In particular, if saving a pending gap and advancing the Kafka offset, the pending store must be durable with a recovery consumer/job. Skipping/committing on retry depends on the application's ordering policy.

Spring Kafka supports multiple listener concurrency modes, acknowledgment strategies, retry handlers, and DLTs; verify exact behavior for your actual version and configuration. Do not assume annotations automatically give transactional exactly-once across external DBs.

## 29. Parallel Across Keys, Serial Within Each Key

Common target:

~~~text
Incoming stream
      |
      v
Per-key serial dispatcher
      |
      +--> O-101: v1 -> v2 -> v3
      |
      +--> O-202: v1 -> v2
      |
      +--> O-303: v1 -> v2 -> v3 -> v4
~~~

Independent keys run in parallel, while for any single key needing strict ordering, the next transition commits only after its predecessor completes or policy resolves it cleanly.

Questions to answer:

- Does the per-key queue live in memory or durable storage?
- How do you bound millions of keys or very hot keys?
- When key A fails, does it block only A or the entire partition?
- How do offset commits track contiguous completed progress?
- During a rebalance, are tasks still running, and who becomes the new owner?
- If external side effects exist, how is the business idempotency key derived?
- Do you require strict processing order or only monotonic final state?

An in-memory serial executor helps runtime concurrency, yet **does not solve crashes/recovery on its own**. ACKing before durable handoff risks losing work.

## 30. Production Investigation Procedure for Out-of-Order Bugs

When discovering an Order projection reverted from `CANCELLED` back to `SUBMITTED`:

1. Identify `orderId`, expected/applied versions, `eventId`, topic, partition, and offset.
2. Inspect producer key bytes, partitioner, partition count, and migration timestamps.
3. Compare domain transaction order against outbox publish order.
4. Check producer retries, multiple producers, and acknowledgments.
5. Inspect consumer concurrency, async workers, and DB commit timing.
6. Check offset commits, rebalances, and lingering in-flight tasks.
7. Check retries/DLT and past redrives.
8. Evaluate inbox/idempotency and transaction boundaries.
9. Choose recovery: pause key/partition, fix handler, rebuild projection, or reconcile.
10. Before replaying, inspect external side effects and current business validity.
11. Monitor gap counts, stale event rates, duplicate rates, and SLOs after the fix.

Never run a topic-wide `reset-offset` to fix state corruption without verifying whether business side effects are safe to replay.

## 31. Observability for Partitioning and Ordering

| Metric | Signal |
|---|---|
| Produced records/bytes per partition | Load balance |
| Consumer lag per partition | Which partition is congested |
| Oldest unprocessed message age | Latency affecting business |
| Handler duration by operation | Processing bottlenecks |
| In-flight work per partition | Controlled concurrency |
| Sequence gap count/age | Missing predecessors |
| Stale/duplicate event count | Replays and reprocessing |
| Retry/DLT entries by code | Poison messages or dependency errors |
| Rebalance count/duration | Disruptive ownership shifts |
| Outbox dispatch lag | Slow or stuck publishing |
| Business completion latency | True user-facing outcome timing |
| Hot-key skew/top-K | Keys clogging partitions |
| Reconciliation backlog | Errors awaiting final resolution |

Never use raw `orderId`, `accountId`, or `customerId` as high-cardinality metric labels. Use aggregated metrics alongside access-controlled logs/traces for per-ID investigation.

Alerts are actionable when they pinpoint remediation: high lag on a single partition, sequence gaps exceeding deadlines, one bad key blocking a partition, rising retries post-rollout, or abnormal stale-event spikes during a redrive.

## 32. Mandatory Test Scenarios for Ordering

### Test 1: Multiple Aggregates

Interleave `O-101 v1→v2` and `O-202 v1→v2`. Both orders can run in parallel, and each order's final state must be exact.

### Test 2: Two Producers

A commits v10 yet publishes slowly; B publishes v11 first. Consumers must detect the gap, or producers must enforce ordered dispatch.

### Test 3: Duplicate After Crash

Consumer commits DB and dies before ACK. Record redelivers; the system must produce zero additional side effects.

### Test 4: Parallel Handlers

Force handler v8 to run slower than v9. Verify per-key serialization or version guards block stale overwrites.

### Test 5: Rebalance Mid-Task

A still has an unfinished task when B takes over the partition. Prevent the old task from regressing state or duplicating payments.

### Test 6: Retry/DLQ Mid-Sequence

v10 fails and moves to DLT while v11 arrives next. Verify block/pending/reconciliation policy behaves properly.

### Test 7: Partition Count Expansion

Simulate a topic expanding from 6 to 12 partitions while backlog/retries remain. The same key may route elsewhere; cutover must preserve correctness.

### Test 8: Hot Key

One key drives 40% of traffic. Measure lag, capacity, and test backpressure; do not pointlessly add partitions when the key cannot be split.

### Test 9: Replaying Stale Events

After state reaches v20, redrive v18. Do not let projections regress or trigger side effects again.

### Test 10: Source of Truth and Schemas

Consumer subscribes only to a subset of events so versions have valid gaps; ensure logic does not block forever on false sequence assumptions.

Test assertions must verify **business state and side-effect counts**, not merely broker offset order.

## 33. E-Commerce Example: Three Different Streams

**Order lifecycle:** Key by `orderId` so `Created`/`Submitted`/`Cancelled` transitions stay together. `AggregateVersion` and inbox prevent stale/duplicate effects. Different Orders process in parallel.

**Inventory reservations:** Choose keys by stock bucket / SKU-location if serializing contention within one bucket helps, while still using database transactions to guard stock counts. If two SKUs are reserved for one order, the workflow may need compensation if one SKU fails.

**Payment events:** Key by state-machine `paymentId`/`transactionId`. Authorization, Capture, and Refund carry external provider side effects; broker ordering does not replace idempotency keys and reconciliation. For account balances, invariants may demand dedicated ledger-level design.

One system using different keys across three streams reflects differing domain ownership and invariants—that is sound design, not inconsistency.

## 34. Calculation and Reasoning Exercises

**Question 1:** A Kafka topic has 6 partitions, and a consumer group has 10 consumers. At most how many members are assigned partitions of that topic under the standard model?  
**Hint:** At most 6 members hold partitions of that topic simultaneously, while the rest stay idle for that topic; actual throughput still depends on load and processing speed.

**Question 2:** Two messages `O-101 v8` and `v9` share a partition, yet handlers run via two futures. Does Kafka guarantee v8 commits to DB before v9?  
**Hint:** No. Log order differs from completion order. You need serialization or atomic version guards.

**Question 3:** A producer uses `key=tenantId`, and one large tenant causes 70% of traffic. Should we switch to `key=orderId`?  
**Hint:** Only if events across different orders are independent with respect to invariants. If tenant-wide serialization is required by another rule, changing keys can break correctness.

**Question 4:** After expanding partition count, the same `orderId` lands on a new partition. Is per-order business completion order automatically preserved?  
**Hint:** Cannot be assumed. Requires a migration/cutover strategy, backlog draining, or versioning/reconciliation.

**Question 5:** Consumer receives v12 while missing v11. Should it ACK and drop?  
**Hint:** Depends on contract. For strict sequences, durably persist a pending gap or block; do not drop the message. For superseding full snapshots, a different policy may apply.

**Question 6:** A payment event is redelivered after a successful provider capture. Is checking the Kafka offset alone enough to avoid duplicate capture?  
**Hint:** No. You need business idempotency, operation keys, and provider reconciliation.

**Question 7:** SQS FIFO group O-101 guarantees order; do two producers sending to that group automatically know which event caused which?  
**Hint:** No. Producers must enforce domain sequencing, and state needs versioning.

**Question 8:** A Kafka DLT contains v3 of an aggregate while the main consumer has already applied v4. Can v3 be replayed as-is?  
**Hint:** Must check snapshot vs. delta semantics, current state, and side effects; blind replay can corrupt data.

## 35. Production Readiness Checklist

### Domain and Partition Keys

- [ ] Identified exact invariants requiring ordering.
- [ ] Documented whether guarantees are per-key, per-partition, per-group, or cross-key.
- [ ] Key is neither too broad nor too narrow for the business scope.
- [ ] Key serialization, normalization, and null policies are stable.
- [ ] Planned for hot keys and partition count increases.
- [ ] Appropriate `eventId` and `aggregateVersion`/sequence present.
- [ ] Clarified whether events are full snapshots or deltas.
- [ ] Never rely on cross-machine timestamps as absolute total order.

### Producer and Broker

- [ ] Producer/domain owner clearly defined.
- [ ] DB transaction + publish protected reliably (e.g., outbox) when needed.
- [ ] Concurrent publishers cannot break per-aggregate order.
- [ ] Producer retry/idempotence/in-flight settings configured properly.
- [ ] Understood actual ordering scopes of Kafka/SQS/RabbitMQ.
- [ ] Cutover and recovery plans exist for partition/key migrations.
- [ ] Retention/compaction matches replay requirements.

### Consumer and Error Handling

- [ ] Consumers do not confuse poll order with completion order.
- [ ] Atomic version guards / optimistic locking implemented.
- [ ] Idempotency handles duplicates after DB commit before ACK.
- [ ] With parallel work, offsets commit only contiguous completed progress.
- [ ] Rebalances prevent old workers from regressing state.
- [ ] Gaps are durably stored with a reconciliation workflow.
- [ ] Retries/DLT state explicitly whether keys/partitions block or proceed.
- [ ] Redrives verify current state and existing external side effects.
- [ ] Never ACK before a durable business outcome or durable handoff.
- [ ] External APIs use idempotency/lookups when outcomes are uncertain.

### Operations and Verification

- [ ] Track per-partition lag, hot-key skew, and oldest message age.
- [ ] Metrics exist for sequence gaps, stale/duplicates, retries, and rebalances.
- [ ] Runbooks exist for poison messages and out-of-order states.
- [ ] Tested producer concurrency, crashes, rebalances, and migrations.
- [ ] Tested replaying old events and DLT redrives.
- [ ] SLOs measure business completion, not just consumer uptime.
- [ ] Avoid excessive metric cardinality and PII exposure.
- [ ] Documentation states both guarantees and what is **not** guaranteed.

## 36. Conclusion

**Partitions are units of load sharding; message keys are decisions tied to business boundaries; ordering is guaranteed only within a defined scope.** Kafka orders logs per partition, SQS FIFO ties order to `MessageGroupId`, and RabbitMQ depends on queue routing, consumer concurrency, and ACK/requeue behavior. No system automatically turns delivery order into exact once-only execution of side effects in external databases or providers.

Reliable designs combine **stable per-aggregate keys, ordered producers/outbox, aggregate versions, atomic consumer state, idempotency, ordering-aware retries/DLT, and controlled migrations/replays**. Let independent aggregates process in parallel when shared ordering is unnecessary; enforce strict ordering where invariants demand it, and use observability and testing to prove those promises actually hold.