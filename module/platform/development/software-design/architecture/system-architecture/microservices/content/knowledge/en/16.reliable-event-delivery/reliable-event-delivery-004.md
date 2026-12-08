# Handling Duplicates and Preserving Required Ordering in Reliable Event Delivery

## 1. Introduction: The Same Event Can Arrive Twice, and a Newer Event Can Arrive Before an Older One

In a Microservices architecture, **Ordering Service** publishes events about orders. **Inventory**, **Payments**, **Notifications**, and **Analytics** consume events from a message broker such as Kafka, RabbitMQ, or an equivalent event platform.

Suppose an order `ORD-1001` goes through:

~~~text
10:00:00 OrderPlaced      (order version 1)
10:00:05 OrderConfirmed   (order version 2)
10:00:10 OrderCancelled   (order version 3)
~~~

On the consumer side, what can actually happen is:

~~~text
10:00:01 received OrderPlaced v1
10:00:06 received OrderConfirmed v2
10:00:07 received OrderConfirmed v2 again <-- duplicate delivery
10:00:11 received OrderCancelled v3
10:00:12 received late OrderConfirmed v2  <-- older event arrives later
~~~

If the consumer **sends the confirmation email twice**, the customer is annoyed. If the consumer **deducts inventory twice**, stock counts become wrong. If the order projection **overwrites `CANCELLED` with `CONFIRMED`**, the screen displays an incorrect status. In a payment workflow, duplicate processing or out-of-order errors can even cause severe financial impact.

This lesson focuses on two distinct skills that often must be combined:

1. **Handling duplicate messages (duplicate delivery / duplicate processing):** an event or business request is delivered again, yet must not cause unintended additional side effects.
2. **Preserving required ordering:** events whose business semantics require a before–after relationship must be applied within a clear scope and according to explicit rules, regardless of how the broker, network, retries, or parallel consumers behave.

The core principle is: **never assume the broker delivers strictly once and globally in order across the entire system; determine each layer's real guarantees and protect invariants at the consumer**.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish duplicate publish, duplicate delivery, duplicate command, and duplicate business operation.
- Explain at-most-once, at-least-once, scoped exactly-once, and the boundaries of those guarantees.
- Design an event envelope with `eventId`, `aggregateId`, `aggregateVersion`, `operationId`, and `correlationId`.
- Use Transactional Outbox, consumer Inbox, unique constraints, and idempotent state transitions.
- Choose message keys/partition keys to maintain ordering per aggregate or entity when needed.
- Handle duplicate, stale, out-of-order, missing, retried, rebalance-redelivered, or replayed events.
- Understand key considerations for Kafka partitions/producers/consumers and RabbitMQ queues/ACKs/prefetch.
- Design domain-scoped ordering without turning a single Order's ordering need into expensive system-wide total ordering.
- Handle hard-to-undo side effects such as charges, refunds, emails, and external API calls.
- Operate, test, and observe event pipelines under realistic failures.

## 2. Distinguishing Four Kinds of "Duplicates"

Not every time you see two messages do they share the same cause.

### 2.1. Producer Re-emits the Same Event

Ordering committed `OrderPlaced`, sent the message, yet received no confirmation from the broker due to a dropped connection. The producer retries sending the same event.

~~~text
Ordering -> Broker: OrderPlaced(eventId=E-1)
Broker stored E-1
ACK was lost
Ordering -> Broker: OrderPlaced(eventId=E-1) again
~~~

Depending on broker and producer configuration, the log may contain more than one record representing the same logical event. Kafka's idempotent producer can reduce/eliminate certain retry duplicates within a producer session and partition per Kafka's mechanism, yet it does not replace consumer deduplication rules across all duplicate sources.

### 2.2. Broker Redelivers After Consumer Already Processed

The consumer receives the event and updates its database successfully, then crashes before committing its offset or sending an ACK.

~~~text
Broker -> Consumer: E-1
Consumer -> DB: COMMIT business effect
Consumer crashes before ACK
Broker -> Consumer: E-1 again
~~~

On the second delivery, the database already reflects the first execution's result. If the consumer is not idempotent, the side effect repeats.

### 2.3. Two Different Messages Request the Same Action

A client retries `POST /orders` with a different key, producing `OrderPlaced(eventId=E-1)` and `OrderPlaced(eventId=E-2)`. These are **two events with different IDs** that may refer to the same user action.

Deduplicating by `eventId` alone **is not enough**. You need a **business operation ID/idempotency key** enforced where orders are created or side effects occur.

### 2.4. Two Similar Events That Are Both Valid

A customer buys the same SKU twice in two separate orders. Both events have nearly identical payloads yet represent two real operations. Never discard an event merely because its payload looks similar.

**Conclusion:** choose identity keys at the right level:
- `eventId` guards against redelivery of **the same event**;
- `operationId`/`idempotencyKey` guards against re-executing **the same business request**;
- `aggregateId` identifies **the source entity**;
- `aggregateVersion` or sequence supports **change ordering**;
- `correlationId` helps **link flows**, not act as a deduplication key itself.

## 3. Message Delivery Guarantees: At-Most-Once, At-Least-Once, Exactly-Once

| Term | Conceptual meaning | Consequences to manage |
| --- | --- | --- |
| **At-most-once delivery** | Never redelivers when outcome is unknown; messages can be lost | Must tolerate loss or provide another recovery mechanism |
| **At-least-once delivery** | Retries/redeliveries help ensure processing, yet messages can arrive multiple times | Consumer must be idempotent |
| **Exactly-once processing/effect** | A given effect is observed once within **a defined guarantee scope** | Must inspect storage, broker, and external side-effect scopes |

The phrase "exactly once" is misleading unless you specify **what** is exactly once:

- A record written to a single partition?
- A topic-to-topic transformation inside a Kafka transaction?
- One update to a SQL table?
- One external payment charge?
- One email read by a recipient?

These scopes are not equivalent.

### Example Limit of Broker Transactions

A stream processor can use Kafka transactions to tie offset reads and output topic writes within Kafka's supported scope. That **does not automatically bring an independent PostgreSQL database or external payment gateway into the same transaction**.

Therefore, even when a pipeline advertises exactly-once, a `ChargePayment` call still needs an idempotency key at the Payment Service/provider and reconciliation when outcomes are unknown.

### Why Is At-Least-Once + Idempotent Consumer Usually a Good Starting Point?

The system can accept broker redeliveries to avoid dropping data, and then the consumer checks a stable ID and updates state using transactions/constraints that prevent duplicate side effects. This design is clearer than assuming infrastructure will prevent every duplicate on the application's behalf.

## 4. Ordering Is a Scoped Relationship, Not a Global Number

Required ordering usually pertains to **one aggregate or a group of entities**.

Example requirements:

~~~text
Order ORD-1001:
  OrderPlaced(v1)
  OrderConfirmed(v2)
  OrderCancelled(v3)

Order ORD-1002:
  OrderPlaced(v1)
  OrderConfirmed(v2)
~~~

Ordering **within each Order** matters so `ORD-1001` does not regress from `CANCELLED` back to `CONFIRMED`. Yet `ORD-1002` does not necessarily have to wait for `ORD-1001` to finish.

That is **per-aggregate ordering** rather than global total ordering.

### Common Scopes

| Scope | Example | Really needed? |
| --- | --- | --- |
| Single aggregate | State changes of `ORD-1001` | Usually yes |
| Single customer | Reward points updates by `customerId` | Possibly, depending on model |
| Single account/ledger | Transactions protecting balance | May need serialization/specific transactions |
| Single partition | Log order within one Kafka partition | Log guarantee; not automatically processing completion order |
| Multi-partition topic | Every Order across the entire topic | Rarely needed and not guaranteed by default |
| Multiple topics/contexts | `OrderPlaced` before `PaymentSucceeded` across topics | No default total order |
| Entire system | Every message from every service in one order | Very expensive and usually unnecessary |

Start with the question: **which two events, if reordered, would cause an incorrect business outcome?** Then determine the entity/key and corresponding protection mechanism.

## 5. An Envelope for Reliable Events

Example:

~~~json
{
  "eventId": "evt-order-0003",
  "eventType": "OrderCancelled",
  "eventVersion": 1,
  "sourceContext": "Ordering",
  "aggregateType": "Order",
  "aggregateId": "ORD-1001",
  "aggregateVersion": 3,
  "operationId": "cancel-ORD-1001-01",
  "correlationId": "checkout-1001",
  "causationId": "cmd-cancel-1001",
  "occurredAt": "2026-11-11T10:00:10Z",
  "data": {
    "orderId": "ORD-1001",
    "reasonCode": "CUSTOMER_REQUEST"
  }
}
~~~

Meanings:

- **eventId** identifies the logical event and must remain stable if the same event is republished.
- **eventType** and **eventVersion** declare the contract so consumers understand the payload.
- **sourceContext** names the context owning the data and authorized to publish it.
- **aggregateId** is the source entity requiring ordering.
- **aggregateVersion** increments on source aggregate commits, if the system adopts this model.
- **operationId** identifies the operation causing the change, helpful when clients retry.
- **correlationId** links a workflow such as checkout.
- **causationId** references the command/event that triggered this event.
- **occurredAt** is an audit timestamp; it does not prove system-wide ordering by itself.
- **data** carries the business state/information published per contract.

There is no mandatory envelope across all projects. What matters are field semantics and stability across retries. A broker message has its own key, headers, and offset; those do not replace `eventId` or `aggregateVersion` by default.

### Especially Important ID Distinction

Two different events for the same Order share `aggregateId` yet have different `eventId`s. Re-sending the exact same event must preserve `eventId`. If a producer creates a new `eventId` every time it retries an outbox record, deduplication by `eventId` fails.

## 6. Event Source and Transactional Outbox

A producer routinely faces the **dual write** problem: writing to its business database and sending a message via the broker.

### Unsafe Approach

~~~text
BEGIN
UPDATE orders SET status='CONFIRMED'
COMMIT

publish OrderConfirmed
~~~

If the service crashes after commit but before publishing, consumers never learn the Order was `CONFIRMED`.

Conversely, publishing before commit can let consumers see `OrderConfirmed` right before the Order transaction rolls back.

### Transactional Outbox

Within one local DB transaction:

~~~sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED', version = version + 1
WHERE order_id = 'ORD-1001' AND version = 1;

INSERT INTO outbox_events (
    event_id, aggregate_type, aggregate_id,
    aggregate_version, event_type, payload, created_at
) VALUES (
    'evt-order-0002', 'Order', 'ORD-1001',
    2, 'OrderConfirmed', '{"orderId":"ORD-1001"}', NOW()
);

COMMIT;
~~~

An outbox publisher or CDC connector reads committed records and sends them to the broker.

### What Does Outbox Help With?

- Ties state changes and event-emission intent together in one local transaction.
- Allows resuming publication after producer restarts.
- Enables inspecting backlog and event emission latency.
- Reduces the risk of committing a business change while losing its corresponding notification.

### What Does Outbox Not Help With Automatically?

- Does not guarantee consumers see an event only once.
- Does not guarantee ordering if multiple publishers process the outbox in parallel without rules.
- Does not span transactions across Inventory, Payments, and the broker.
- Does not protect business side effects when a client sends two duplicate commands.
- Does not prove all consumers have applied the event.

Outbox design must combine **stable IDs, an ordering strategy, publish checkpoints, and idempotent consumers**.

## 7. Consumer Inbox: Guarding Against Redelivery of the Same Event

A common approach is a table recording already-processed events:

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Different logical consumers may process the same event for different purposes. Therefore, the key usually includes **consumer identity + `eventId`**, rather than just `eventId` globally.

### Transaction Flow

~~~text
receive event E-1
BEGIN
  INSERT (consumerName, eventId) into inbox
  if duplicate:
      do not re-apply business effect
  if insert succeeded:
      validate domain state
      update business DB / projection
      write Outbox for new events if needed
COMMIT
ACK / commit offset
~~~

**The inbox and the business effect must be in the same local transaction or have an equivalent atomic design.** If you save the inbox first and the DB update fails, subsequent redeliveries will think the event was processed and skip the outcome.

### Race Condition with Multiple Instances

~~~text
Consumer A receives E-1
Consumer B also receives E-1 due to rebalance/retry

A: SELECT inbox does not see E-1
B: SELECT inbox does not see E-1
A: updates state
B: updates state
~~~

Simply running `SELECT` and branching with `if` is insufficient. Database unique constraints / atomic `INSERT`s let one side win and the other detect the duplicate. Transaction isolation/locking and update logic must still fit the use case.

## 8. An Idempotent Consumer Must Also Handle Side Effects

Event deduplication can prevent repeated SQL updates, yet emails, RPCs, and provider calls remain.

Example:

~~~text
on OrderConfirmed:
  INSERT inbox(E-2)
  UPDATE order_read_model
  sendEmail()
  COMMIT
~~~

If the email sends successfully and then the DB transaction rolls back, event redelivery can send the email a second time. If DB commits first and then the process dies before sending the email, status shows "processed" yet the notification is never sent.

### Separating Intent into an Outbox

One approach:

~~~text
BEGIN
  INSERT inbox(E-2)
  UPDATE read model
  INSERT notification_outbox(
      notificationId='order-confirmed-ORD-1001',
      template='order_confirmed',
      recipientRef='CUS-17')
COMMIT

Notification worker:
  send notification with stable idempotency reference where supported
  record provider response / retry
~~~

Not every email provider supports comprehensive idempotency. For email, the target may be **at-least-once delivery with internal deduplication**, recognizing that duplicate sends remain possible in ambiguous windows. For payments, stricter guarantees are needed: idempotency at Payment Service/provider and reconciliation by reference.

### Distinguishing "No Repeated Effect" from "Sent Only Once"

A system can publish a command multiple times while ensuring the same `operationId` never creates two reservations. Protecting the **business effect** matters more than trying to prove only one network packet/message was ever sent.

## 9. Idempotent State Transitions

A consumer does not always need an inbox row for every event if state transitions are designed to be idempotent and versioned, though this must be proven across all side effects.

Example projection storing latest state:

~~~sql
UPDATE order_projection
SET status = 'CANCELLED',
    source_version = 3
WHERE order_id = 'ORD-1001'
  AND source_version < 3;
~~~

If event `version=3` is redelivered, `UPDATE` makes no additional change. If `version=2` arrives later, it also fails to revert status back to `CONFIRMED`.

However, if the handler also sends an email or deducts inventory, a 0-row `UPDATE` does not automatically guarantee those side effects ran properly or were not duplicated. An inbox/outbox or separate operation ledger may still be required.

### For Cumulative Operations

~~~text
Unsafe on duplicates:
  reward_points = reward_points + 100
  stock_reserved = stock_reserved + 2
  money_captured = money_captured + 500000
~~~

Additions must be wrapped by business identity/unique constraints or a transaction ledger with unique IDs. If event `E-1` is redelivered, the addition must occur only once per business rule.

## 10. Choosing Message Keys and Partition Keys to Preserve Order

In Kafka, records carry a **key**. Producer partitioners typically use the key to determine the target partition per configured rules.

Example:

~~~text
topic: orders.events

key=ORD-1001  OrderPlaced(v1)
key=ORD-1001  OrderConfirmed(v2)
key=ORD-1001  OrderCancelled(v3)

key=ORD-1002  OrderPlaced(v1)
key=ORD-1002  OrderConfirmed(v2)
~~~

Placing events for the same Order in the same partition leverages **single-partition log ordering**, provided the producer, partition mapping, and event emission follow contract.

### Why Use `orderId` Instead of `eventId`?

If `key=eventId`, events of the same Order have distinct keys and can land in different partitions. Consumers then cannot assume they arrive in `v1 -> v2 -> v3` order.

If `key=orderId`, events for the same entity normally go to the same partition under a stable partitioner configuration, allowing consumers to process them in log order for that entity.

### Why Not Use One Partition for the Entire Topic?

One partition gives clear log order, yet every record must pass through the same consumption bottleneck under that consumption model, capping throughput/parallelism. When business rules only require ordering **within each Order**, forcing all Orders into one partition is stricter than necessary.

### Keys Are Contracts, Not Mere Technical Parameters

Changing the key from `orderId` to `customerId` can:

- route an Order's events to a different partition;
- alter the order consumers previously relied upon;
- affect how compacted topics retain records;
- shift load distribution and create hot partitions;
- disrupt consumer state stores or local caches.

Changing a partition key requires review, migration, and testing just like changing an important API contract.

## 11. How Far Does Kafka Guarantee Ordering?

In Kafka, **each partition is an offset-ordered log**:

~~~text
Partition P2:
offset 150 -> OrderPlaced(v1, ORD-1001)
offset 151 -> OrderConfirmed(v2, ORD-1001)
offset 152 -> OrderCancelled(v3, ORD-1001)
~~~

A consumer reading P2 sequentially by offset observes that log order. However, there are conditions and limits:

1. **No default total order across multiple partitions.**
2. **No default total order across multiple topics.**
3. Log order does not automatically equal **business commit order** if the producer emitted events out of sequence.
4. When a consumer processes asynchronously without care, **DB update completion order** can differ from poll order.
5. Message redelivery/replay can cause consumers to revisit older events.
6. Changing keys or adding partitions can change key-to-partition mapping for future records depending on the partitioner.
7. Multiple producers writing for one aggregate need a source-ordering mechanism; the broker only orders records by the sequence appended to the partition.

Thus, **partition guarantees are necessary but not sufficient** for correctness of the Order state machine.

### Offset Is Not `aggregateVersion`

Offset 152 is only a position inside P2; it contains events from many Orders. Offset 152 does not mean Order `ORD-1001` is at version 152.

`AggregateVersion=3` is assigned and protected by the domain/source on commit. Consumers can use it to decide whether an event is older or newer for an Order.

## 12. Be Careful When Increasing Partition Counts

Suppose a topic starts with 4 partitions and `key=ORD-1001` maps to P1. After expanding to 8 partitions, some hashing strategies may map that key to P5 for new records.

Consequence:

~~~text
Before:
  ORD-1001 v1 -> P1
  ORD-1001 v2 -> P1

After partition expansion:
  ORD-1001 v3 -> P5
~~~

If partitions are consumed concurrently, a consumer may process v3 before v2 even though the producer emitted v2 first. You cannot simply say "same key means always same partition forever" without accounting for configuration and partition-count changes.

### Management Options

- Keep partition counts stable while strict ordering is required; scale capacity through other strategies.
- Use custom stable partitioning/mapping if provable and operationally suitable.
- When repartitioning is necessary, create a new topic and execute a cutover/migration process.
- Design consumers to reject stale events via `aggregateVersion` and reconciliation.
- Evaluate hot keys, throughput, and consumer assignment before changing partition counts.

None of these options skips testing. Partition selection policies also depend on the client/broker, key format, and specific settings.

## 13. Kafka Producer: Idempotence, Retries, and Ordering

Kafka producers offer an **idempotent producer** mechanism to prevent duplicates from producer retries within protocol scope. It uses producer identity and sequence numbers so the broker recognizes retried records in a partition.

To preserve ordering requirements across retries, verify:

- `enable.idempotence` and related settings in your client version;
- `acks` matching durability requirements;
- `max.in.flight.requests.per.connection` and limits compatible with idempotence;
- `retries`, `delivery.timeout`, and `request.timeout`;
- partitioner and key selection;
- delivery callbacks, error handling, and producer restart behavior;
- order in which records are read from the outbox and number of concurrent publishers.

**Do not assert that every producer configuration provides the same guarantee.** Defaults and constraints vary by Kafka version; verify against the running client/broker.

### Idempotent Producer Does Not Replace Business Deduplication

A service can create **two different `eventId`s** for the same action during an application-level retry. Producer idempotence cannot know those two events should be merged because they are two distinct logical records.

If Ordering creates two `OrderPlaced` events from a double-click across two separate transactions, you must guard at the domain via idempotency keys/unique constraints rather than merely enabling producer idempotence.

### Multiple Publishers Reading the Same Outbox

If multiple workers publish events of one aggregate in parallel, they can pick up v2 and v3 and send v3 before v2. The broker appends them in arrival order, which is no longer true business order.

Design:
- outbox ordering by aggregate/version;
- proper serialization or locking for the same aggregate;
- consistent partitioning;
- batch/parallelism handling that preserves sequencing;
- consumer version guards against stale/out-of-order events.

## 14. Kafka Consumer: Poll Order Differs from Processing Completion Order

A consumer can poll records in ascending offset order yet dispatch processing asynchronously:

~~~text
Poll:
  offset=151 v2 -> Worker A (slow DB)
  offset=152 v3 -> Worker B (fast DB)

Completion:
  Worker B commits v3 first
  Worker A commits v2 later
~~~

Without conditions/versions, the final outcome can be overwritten back to v2. **Broker ordering cannot rescue careless concurrent application logic lacking guards.**

### Processing Strategies

1. Process sequentially per partition or per aggregate when operations require strict ordering.
2. Allow parallelism across independent partitions/keys, never across conflicting events of the same aggregate.
3. Use versioned state machines/optimistic locking to prevent stale overwrites.
4. When using async worker pools, partition/aggregate-aware work queues and offset acknowledgments must track unfinished records.
5. Track work-in-flight and rebalances so offsets never commit past records not yet durably applied.

In particular, **committing offset N+1** can cause earlier records to be skipped after a crash if the application handed off multiple work items without waiting for them to finish. Checkpoint only past the contiguous completed prefix according to consumer semantics.

## 15. RabbitMQ: Queue Ordering and Practical Processing

RabbitMQ models exchanges, queues, consumers, delivery acknowledgments, and prefetch. Its ordering conditions differ from Kafka because it is not the same type of partitioned log.

Example queue:

~~~text
Publisher -> Exchange -> Queue:
  M1, M2, M3
~~~

One sequential consumer with suitable prefetch may observe the expected delivery order. Yet with **multiple consumers**, messages can be dispatched to different processes and finish out of original order. Requeues/redeliveries, priorities, concurrency, and other queue features also affect observed ordering.

### Design Considerations

- Consumer count and prefetch.
- Manual ACK after durable updates.
- Handling NACK/requeue on failed messages.
- Do DLQs and retry queues return messages out of original order?
- Is a single consumer or key-sharded queues needed to serialize?
- TTL, delayed retries, dead-lettering, and poison message behavior.
- Does **delivery** order matter, or **business effect** order?

Never assume RabbitMQ is "strictly FIFO" across all configurations. To preserve order for an entity group, design topology, routing keys, and processing accordingly, or enforce version guards at the consumer.

## 16. Idempotency and Ordering Are Two Independent Problems

A duplicate event is not necessarily an old event, and an old event is not necessarily a duplicate.

| Case | Example | Handling |
| --- | --- | --- |
| Same `eventId` arrives again | E-2 v2 arrives twice | Dedupe/inbox; do not repeat side effects |
| Different `eventId`, same `operationId` | E-2a and E-2b from client retry | Business operation dedup/unique constraint |
| Event v2 arrives after v3 | v3 applied, v2 arrives late | Version guard; do not regress state |
| Event v3 arrives before v2 | Skips a meaningful change | Buffer/reconcile or apply guarded snapshot |
| Event v5 arrives, v4 missing | Sequence gap | Choose strict gap check or snapshot-based recovery |
| Identical payload for two Orders | Two customers order same SKU | Process both since operation/entity differ |
| Old event replayed during rebuild | Reprocessing history | Intentional separate rebuild mode and offset/ledger |

A single "seen event IDs" mechanism alone cannot handle all of these situations.

## 17. State Machines Protect Business Logic

An Order has valid state transitions:

~~~text
PENDING -> RESERVED -> CONFIRMED -> FULFILLING -> DELIVERED
    |          |
    v          v
 REJECTED   CANCELLED
~~~

For example, if an Order is already `DELIVERED`, re-receiving `OrderConfirmed` must not revert it to `CONFIRMED`. State machines in domains/read models must know permitted transitions.

A conditional SQL update pattern:

~~~sql
UPDATE order_projection
SET status = 'CANCELLED',
    source_version = 3
WHERE order_id = 'ORD-1001'
  AND source_version < 3
  AND status IN ('PENDING', 'RESERVED', 'CONFIRMED');
~~~

This condition is an example; real business rules may disallow cancelling from `CONFIRMED` once a shipment is handed over, or require a `CANCEL_REQUESTED` state. **Versions protect against stale writes; state machines protect semantic transitions.** The two complement each other.

### When Older Events Contain Additional Data

If event v1 contains `customerId` while event v3 does not, applying v3 first and discarding v1 outright can leave the projection missing `customerId`. Choose one of these designs:

- snapshot events containing all fields needed for the projection;
- pending events stored until all versions arrive;
- splitting read data by field/event type;
- bootstrapping a snapshot and continuing with incremental events;
- reconciling from the authoritative context.

Do not simply say "drop all smaller versions" if events lack snapshot semantics.

## 18. Strict Ordering or Monotonic State?

There are at least two distinct requirements:

**Strict in-order processing:** must apply v1, then v2, then v3, because each delta depends on the previous version's state.

**Monotonic update / latest-state wins with guard:** a full state snapshot at v3 can apply directly if it carries all needed data; a late-arriving v2 is skipped.

### Example Delta Requiring Strict Order

~~~json
{"eventType":"QuantityIncreased","aggregateVersion":2,"delta":5}
{"eventType":"QuantityDecreased","aggregateVersion":3,"delta":3}
~~~

If the consumer skips v2 because it saw v3 first, the total becomes wrong. Sequences must be enforced, or an authoritative snapshot fetched. For financial ledgers, use a proper transaction ledger model and invariants rather than arbitrarily storing only the "latest" balance.

### Example Snapshot Allowing Version Skipping

~~~json
{"eventType":"OrderSnapshotUpdated","aggregateVersion":3,
 "data":{"status":"CANCELLED","totalMinor":500000,"currency":"VND"}}
~~~

If the contract guarantees the message is a complete snapshot of fields needed by the projection, receiving v3 before v2 can allow a version-guarded update without applying every delta. Still be careful with side effects attached to intermediate versions.

**Choosing strict ordering vs. skip-stale** must follow event semantics, not merely broker technology.

## 19. Detecting Sequence Gaps

A consumer is at `version=5` and receives `version=7`:

~~~text
Expected: 6
Received: 7
Gap: version 6 has not been seen yet
~~~

If events are deltas and v6 matters, do not apply v7 and assume v6 was handled. Options:

1. Hold event v7 in a pending store with TTL/limits.
2. Wait for v6 for a reasonable duration.
3. Query the source of truth or a snapshot with `version >= 7`.
4. Backfill/replay if the log still retains v6.
5. Alert/escalate for investigation if the gap cannot be closed.
6. Only commit the corresponding checkpoint once required semantics are preserved.

### Pending Events Cannot Grow Unbounded

A partition missing v6 while receiving v7...v1000 can bloat a pending store. Enforce message count limits, wait timeouts, quotas, recovery mechanisms, and alerts to prevent memory exhaustion.

## 20. Multiple Source Contexts Do Not Share a Global Version

Ordering emits `OrderConfirmed(version=5)`, Payments emits `PaymentSucceeded(version=4)`, Fulfillment emits `ShipmentCreated(version=2)`. Those numbers belong to **independent aggregates**.

~~~text
Order version 5
Payment version 4
Shipment version 2
~~~

You cannot conclude the Order event is newer than the Payment event because `5 > 4`.

Composite read models should track progress per source:

~~~json
{
  "orderId": "ORD-1001",
  "orderStatus": "CONFIRMED",
  "paymentStatus": "SUCCEEDED",
  "shipmentStatus": "CREATED",
  "sourceVersions": {
    "ordering:ORD-1001": 5,
    "payments:PAY-101": 4,
    "shipping:SHIP-9": 2
  }
}
~~~

Each event updates only the slice belonging to its authoritative source. A `PaymentSucceeded` arriving before `OrderPlaced` can be stored in a separate `PaymentProjection` or pending store instead of being dropped because the Order row does not exist yet.

**Global total order across multiple services** is an extremely strong requirement and usually incompatible with service autonomy; if business logic truly demands one shared order, design an explicit coordinator/ledger/serialization boundary and accept its trade-offs.

## 21. Parallel Consumer Processing While Preserving Per-Key Ordering

For high throughput, you do not have to run every event sequentially on one worker. You can serialize **by `aggregateId`** while processing multiple aggregates concurrently.

~~~text
Partition / Key ORD-1001 -> Worker lane A:
  v1 -> v2 -> v3

Partition / Key ORD-1002 -> Worker lane B:
  v1 -> v2

Partition / Key ORD-1003 -> Worker lane C:
  v1 -> v2 -> v3 -> v4
~~~

Ensure the same aggregate routes to the same logical lane/lock during processing and across restarts/rebalances. In Kafka, consumer group partition assignment typically gives one active owner per partition, though internal code might still dispatch across threads. In RabbitMQ, sharding/routing-key queues can be used per policy.

### The Hot Key Problem

One customer with millions of updates under `customerId` can become a hot key, bottlenecking that lane's throughput. Evaluate:

- Is ordering truly needed by `customerId`, or by `orderId`?
- Can the aggregate split into independent accounts/shards/sub-entities?
- Can cumulative updates move to a ledger/transactional aggregation model?
- Can commutative operations run in parallel?
- Are safe repartitioning and backfill procedures in place?

Do not switch to random keys for throughput if doing so violates entity ordering requirements.

## 22. Handling Retries Without Breaking Business Ordering

A consumer receives v2 when the DB is unavailable. If the consumer sends v2 to a delayed retry topic and continues processing v3 on the main topic, v3 can complete before v2.

~~~text
Main topic:
  v2 -> DB error -> delayed retry topic
  v3 -> processed successfully

Retry topic later:
  v2 -> arrives after v3
~~~

With a snapshot-based state projection, a version guard keeps things safe. With **deltas**, v3 depends on v2, so gaps or blocking/resuming must be handled properly.

### Common Strategies

**A. In-place retry with partition pause:** pause processing subsequent records on that partition while v2 must complete, with backoff and limits. Pro: preserves order. Con: blocks all keys on the same partition.

**B. Per-aggregate parking lot:** move the failing event and dependent events of the same key into a pending store. Other keys continue processing; requires more complex version/checkpoint logic.

**C. Retry topic with sequence guard:** allow out-of-band retries, yet the consumer refuses to apply v3 until v2 completes per business rules.

**D. Snapshot/reconciliation:** if each event is a state snapshot or the source exposes a fresh state API, skip stale deltas once valid state is built from a versioned snapshot.

**E. DLQ/quarantine:** used when a payload is unprocessable; does not justify ignoring a sequence gap permanently without alerting.

### Why Can a DLQ Create an Ordering Hole?

If event v2 goes to the DLQ and the consumer continues with v3, the log remains ordered, yet business effects may lack v2. Decide explicitly whether skipping v2 is permissible and how to resynchronize before proceeding.

## 23. ACK, Offsets, and Checkpoint Timing

In an at-least-once consumer:

~~~mermaid
sequenceDiagram
    autonumber
    participant B as Broker
    participant C as Consumer
    participant D as Business DB

    B-->>C: Deliver event E-1
    C->>D: BEGIN + dedupe + apply update
    D-->>C: COMMIT successful
    C->>B: ACK / commit offset
~~~

**ACK after COMMIT** ensures that if the DB commit fails, the broker can still redeliver. If the consumer crashes between COMMIT and ACK, the event returns: that is where idempotency applies.

If ACK/offset commit happens **before** DB COMMIT, a crash can lose the event from normal processing. Some frameworks provide transaction integrations or alternative offset management; still analyze the actual atomicity boundaries.

### Offset Commits Under Parallel Processing

If `offset=10` is still running slowly while `offset=11` finishes, committing past `11` can skip `10` on consumer restart. Commit only along a **contiguous processed prefix** or an equivalent checkpoint/recovery mechanism rather than blindly taking the "highest finished offset."

## 24. Sagas: Do Not Compensate Wrongly on Duplicate or Late Events

In a checkout Saga:

~~~text
OrderPlaced -> ReserveStock -> StockReserved
            -> AuthorizePayment -> PaymentAuthorized
            -> ConfirmOrder
~~~

A redelivered `StockReserved` must not trigger a new `AuthorizePayment` if the Saga has already moved past that step. A `PaymentAuthorized` arriving after the Saga transitioned to `COMPENSATING` must not blindly set the order to `CONFIRMED`.

A Saga state machine needs:

- `sagaId` and currently awaited step;
- expected `operationId`;
- already-received `eventId`s;
- statuses of reservation/payment/compensation;
- Saga state `version`;
- timeout/reconciliation status;
- local transaction + outbox for the next command;
- rules for when late events arrive.

Example:

~~~text
WAITING_FOR_PAYMENT + PaymentAuthorized(expected operationId)
    -> CONFIRMING_ORDER

WAITING_FOR_PAYMENT + PaymentRejected(expected operationId)
    -> RELEASING_STOCK

COMPENSATING + late PaymentAuthorized
    -> RECONCILE / VOID_OR_REFUND decision
    -> do not auto-CONFIRM_ORDER
~~~

**Do not drop all late events unconditionally**, especially events confirming funds were captured. They may require compensation or manual intervention.

## 25. Duplicates Can Appear After Replay or Rebuild

A consumer rebuilding a read model may re-read events from the beginning:

~~~text
Production consumer: already processed E-1 ... E-500
Rebuild consumer: re-reads E-1 ... E-500
~~~

If the rebuild only updates an isolated v2 read database, this is intentional. If the same listener sends emails or calls `ChargePayment`, replay causes unwanted side effects.

Distinguish:

- **Operational redelivery:** the same consumer re-executes a message due to ACK/offset behavior.
- **Intentional replay:** re-running history to build a projection or recompute.
- **Business re-execution:** a user genuinely requests a new operation.

### Safe Rebuilding

1. Isolate new projectors/read models from side-effecting consumers.
2. Use a separate consumer group/checkpoint.
3. Keep old schemas, decoders, and sufficient history for replay.
4. Use appropriate event identity/version guards.
5. Never repeat external calls like payments/emails when only rebuilding read stores.
6. Catch up to live events and verify watermarks before cutover.
7. Reconcile record counts and business totals before swapping live read models.

Events purged by retention can leave rebuilds incomplete; snapshots/backfills or archives are needed.

## 26. Database-Backed Deduplication Mechanism

A straightforward pattern:

~~~sql
CREATE TABLE operations (
    operation_scope VARCHAR(128) NOT NULL,
    operation_id VARCHAR(128) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    status VARCHAR(32) NOT NULL,
    result_reference VARCHAR(128),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (operation_scope, operation_id)
);
~~~

When a `ReserveStock` command arrives:

1. Determine `operation_scope`, e.g., tenant + `commandType`.
2. Look up/register `operation_id` inside the transaction.
3. If it exists and `payload_hash` matches, return the outcome of **the same operation** or its in-progress status.
4. If it exists with a different payload, return conflict.
5. If new, check business invariants and create the reservation.
6. Persist the operation result alongside durable state.
7. Publish outcome via outbox if needed.

### Why Keep a Payload Hash?

A client might accidentally reuse a key while changing quantity from 2 to 3. Silently returning the `quantity=2` outcome misleads the user. The contract should define same-key + different-payload as an error or follow explicit business rules.

### Retention of the Deduplication Ledger

Never delete `operation_id` before valid retries can arrive, especially for late payment provider callbacks. Deduplication retention must match business lifecycles, max delays, and reconciliation needs, rather than applying a 10-minute TTL everywhere.

For critical financial resources, unique business references and durable ledgers may need to outlive message broker retention.

## 27. SQL Example: Handling Inbox and Projection Update in One Transaction

Illustrative PostgreSQL model:

~~~sql
CREATE TABLE order_status_projection (
    order_id VARCHAR(64) PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    source_version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE projection_inbox (
    projector_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (projector_name, event_id)
);
~~~

Pseudo-flow for an event:

~~~sql
BEGIN;

INSERT INTO projection_inbox (projector_name, event_id)
VALUES ('order-status-v1', 'evt-order-0003')
ON CONFLICT DO NOTHING;

-- Application must check whether INSERT added 1 row or 0 rows.
-- If 0: duplicate eventId, do not apply business update again.
-- If 1: run conditional update per state/version.

UPDATE order_status_projection
SET status = 'CANCELLED',
    source_version = 3,
    updated_at = NOW()
WHERE order_id = 'ORD-1001'
  AND source_version < 3;

COMMIT;
~~~

This is an **illustrative processing outline**, not a self-contained runnable script. The application must wire the conditional insert result to the update decision within the same transaction. When no row exists for an event, you need a row-creation or pending strategy per semantics rather than assuming a 0-row `UPDATE` means complete processing.

### When Inbox Insert Succeeds, Yet Event Cannot Be Applied

If a handler receives `version=7` while requiring `version=6` which has not arrived, do not mark "fully processed" and drop the event. Store `PENDING` with the event payload in a durable pending store; clearly define processed vs. accepted vs. applied and your checkpoint strategy.

## 28. Java/Spring: Idempotent Consumer with Version Guard

Illustrative structural code assuming repositories and models are defined by the application:

~~~java
public record OrderStatusEvent(
    String eventId,
    String orderId,
    long aggregateVersion,
    String newStatus
) {}

@Service
public final class OrderStatusProjector {
    private final InboxRepository inbox;
    private final OrderProjectionRepository projection;

    public OrderStatusProjector(
        InboxRepository inbox,
        OrderProjectionRepository projection
    ) {
        this.inbox = inbox;
        this.projection = projection;
    }

    @Transactional
    public void apply(OrderStatusEvent event) {
        // insertIfAbsent must execute via unique constraint
        // in the same local transaction as the projection update.
        boolean fresh = inbox.insertIfAbsent(
            "order-status-v1", event.eventId()
        );
        if (!fresh) {
            return;
        }

        // Repository must check version and transition rules.
        projection.applyIfNewerAndAllowed(
            event.orderId(),
            event.aggregateVersion(),
            event.newStatus()
        );
    }
}
~~~

Example Kafka listener:

~~~java
@Component
public class OrderEventListener {
    private final OrderStatusProjector projector;

    public OrderEventListener(OrderStatusProjector projector) {
        this.projector = projector;
    }

    @KafkaListener(
        topics = "orders.events",
        groupId = "order-status-v1"
    )
    public void onEvent(OrderStatusEvent event) {
        projector.apply(event);
        // Offset/ACK is only safe after the DB transaction completes.
        // Proper consumer/container/error-handler configuration is required.
    }
}
~~~

**Interfaces, entities, serializers, and Spring Kafka settings are omitted for brevity**; this is a conceptual example for students. If events carry delta semantics and arrive missing a version, the repository must reject/quarantine/wait or reconstruct rather than simply letting `>` pass.

### Simulated Test Cases

~~~text
Event v1 arrives: applied successfully
Event v1 arrives again: inbox duplicate, no-op
Event v3 arrives: if snapshot suffices, apply or wait for v2 per contract
Event v2 arrives after v3: stale, does not regress state
Event v4 for another order: processed independently
DB crash before COMMIT: event can redeliver and apply safely
DB COMMIT then crash before ACK: inbox blocks duplicate side effect
~~~

## 29. Distinguishing "Received", "Applied", and "Forwarded" States

A pipeline can have several milestones:

~~~text
Message received
   -> validated
   -> accepted / stored
   -> domain change applied
   -> outgoing event committed to outbox
   -> broker ACK
   -> downstream processed
~~~

Using the word **processed** without naming the milestone invites confusion. For instance, a listener enqueuing an event into an in-memory queue and ACKing the broker does not prove the result was durably saved; crashing after ACK loses work.

Record clear telemetry and states:

- `ACCEPTED`: message received/written to durable inbox.
- `APPLIED`: change in read/business DB committed.
- `PUBLISHED`: follow-up event confirmed by broker per policy.
- `COMPLETED`: business workflow reached a terminal state per authority.
- `RECONCILING`: outcome uncertain, verification needed.
- `QUARANTINED`: event cannot be processed automatically.

These names are illustrative conventions; each system should define a consistent lifecycle.

## 30. Payment Case: Deduplication Is Not Enough If the Provider Outcome Is Uncertain

Suppose Payment Service receives `ChargePayment(operationId=charge-ORD-1001)`:

~~~text
Payment Service -> Provider: POST charge
Provider charged successfully
Response lost
Payment Service times out
Broker redelivers ChargePayment
~~~

If Payment Service generates a new provider idempotency key on retry, it may charge twice.

Proper design:

1. Payment Service stores the payment attempt with a unique `operationId`.
2. Provider requests reuse the **same provider idempotency reference** for the same attempt where supported.
3. After timeout, hold status as `UNKNOWN`/`PENDING` until verified.
4. If the provider supports lookup by reference, run reconciliation.
5. Duplicate commands with the same `operationId` never create a new payment attempt.
6. `PaymentSucceeded` is emitted only after the financial authority confirms appropriate semantics.
7. Refunds/voids are **new operations** with distinct IDs and explicit business conditions.

`eventId` deduplication only handles redelivery of a single event; the **business operation ledger** is the primary defense against double charges.

## 31. Inventory Case: Avoiding Overselling with Concurrent Consumers

Two distinct valid requests can simultaneously try to reserve the last unit of stock. Event deduplication alone cannot stop this because `operationId`s differ; atomic stock constraints are required.

~~~sql
UPDATE inventory_stock
SET available_qty = available_qty - 1,
    reserved_qty = reserved_qty + 1
WHERE sku = 'BOOK-01'
  AND available_qty >= 1;
~~~

If 0 rows are affected, stock is insufficient or state changed; the domain handler emits `StockRejected` with the proper reason. Store the reservation row and operation ID inside the appropriate transaction so retrying the same operation does not reserve additional stock.

**JVM `synchronized` locks** on a single instance do not protect multiple replicas. Transactions/constraints at the authoritative store handle concurrency.

### `ReleaseStock` Must Also Be Idempotent

During Saga compensation, `ReleaseStock(reservationId=RES-1, operationId=release-RES-1)` may arrive twice. `available_qty` must only increment once when the reservation actually transitions `RESERVED -> RELEASED`. Use a conditional update on reservation status and update stock in the same transaction.

## 32. Notifications Case: Avoiding Duplicate Emails

A confirmation email is triggered by `OrderConfirmed`. The broker can redeliver the event, and email providers do not necessarily deduplicate by idempotency keys.

Measures:

- Generate a stable `notificationId` from `(orderId, template, business trigger)`.
- Enforce a unique constraint on notification intent.
- Send via an outbox/worker with `SENDING`/`SENT`/`RETRY` states.
- Track provider message IDs when available.
- Avoid enqueueing two notification intents when the same event redelivers.
- If delivery outcome is unknown after timeout, recognize duplicates can occur if the provider lacks verification/idempotency APIs.
- Design templates gracefully in case a recipient rarely receives two notices; never treat an email receipt as proof a payment transaction succeeded.

Do not promise "exactly one email" if the provider and network cannot guarantee it.

## 33. Why Enforcing Global Ordering Degrades System Efficiency

Suppose 10,000 independent orders all wait behind a single-threaded consumer because the team demanded "every `OrderPlaced` must be strictly globally ordered." When that consumer processes one Order slowly, everything behind it stalls.

In most applications, business rules only need:

- Changes to the **same Order** never applied backward.
- Transactions on the **same account** preserve balance invariants.
- Reservations on the **same SKU/stock bucket** never exceed available stock.
- Independent events processed in parallel.

These requirements need different mechanisms. Not every invariant is solved by one Kafka partition: bank balances may need serializable DB transactions/ledgers; stock needs atomic updates; Order projections need version guards; emails need stable notification identities.

**Narrowing ordering scope to the true business boundary** lets the system scale, reduces hotspots, and prevents one bad message from blocking unrelated traffic.

## 34. Hot Partitions and Throughput

Some keys concentrate too many messages into a single partition—for instance, using `tenantId` as the key when one giant tenant generates heavy traffic. If actual ordering is only needed per `orderId`, keying by `tenantId` creates an unnecessary hot partition.

Factors to examine:

1. Real key distribution: records/sec per key and partition.
2. Which key the business invariant genuinely groups by.
3. Number of partitions and threads in the consumer group.
4. Whether DB side effects have another shared contention point.
5. Whether message size, batching, and async processing can improve while keeping ordering.
6. Whether a migration/checkpoint/version guard plan exists if repartitioning is needed.

Never change keys or add partitions purely for throughput without inspecting in-flight log events and older consumers' ordering assumptions.

## 35. Observability: Measuring Duplicates and Out-of-Order Events Effectively

A system with "zero HTTP errors" can still silently drop or duplicate events. Track these metrics:

| Metric | Meaning |
| --- | --- |
| Duplicates detected | Times inbox/operation ledger caught a duplicate |
| Consumer lag | Waiting messages per partition/group |
| Max event age | Age of the oldest unapplied event |
| Out-of-order count | Older event versions arriving after newer ones, or gaps |
| Sequence gaps pending | Aggregates waiting on missing versions |
| Retry attempts | Transient errors and retry storm risk |
| DLQ/quarantine count | Events unable to process automatically |
| Outbox pending age | Events committed at source yet unpublished |
| Projection source lag | How far behind read models lag the source |
| Business reconciliation mismatch | Inventory/payment discrepancies |
| Consumer rebalances/crashes | Moments prone to redelivery |
| Side-effect duplicates prevented | Duplicate operations blocked by idempotency |

### Structured Logs

~~~text
service=order-projection consumer=order-status-v1
eventId=evt-order-0003 orderId=ORD-1001
aggregateVersion=3 processing=APPLIED

service=order-projection consumer=order-status-v1
eventId=evt-order-0003 orderId=ORD-1001
aggregateVersion=3 processing=DUPLICATE_SKIPPED

service=order-projection consumer=order-status-v1
eventId=evt-order-0002 orderId=ORD-1001
aggregateVersion=2 processing=STALE_EVENT_SKIPPED
~~~

Retain `eventId`, `operationId`, `orderId`, and `correlationId` in logs per data-protection policies. Never log tokens, card numbers, passwords, credentials, or unnecessary PII payloads. Avoid using `orderId`/`eventId` as **high-cardinality metric labels**; IDs belong in access-controlled logs/traces.

### Traces Are Not Business Order

`traceId` and timestamps aid debugging, yet do not guarantee causal order across multiple message streams. One Saga can span many traces; `correlationId` and Saga ID tie them together.

## 36. Testing Under Failure: More Than One Happy Path

### Test A — Duplicate After Commit

1. Consumer receives E-1 and commits DB.
2. Simulate crash before ACK.
3. Broker redelivers E-1.
4. Verify domain effect applied once and inbox recorded the duplicate.

### Test B — Producer Retry After Lost ACK

1. Outbox publisher sends E-1 and broker persists it.
2. Simulate publisher failing to save checkpoint.
3. Publisher re-emits E-1.
4. Verify `eventId` stays unchanged and consumer avoids repeating side effects.

### Test C — Out-of-Order

1. Send `OrderCancelled(v3)` before `OrderConfirmed(v2)`.
2. With snapshot semantics, version guard prevents state regression.
3. With delta semantics, consumer detects gap and waits/rebuilds properly.
4. Verify logs/metrics reflect the decision.

### Test D — Concurrent Consumers

1. Two workers process the same `operationId`.
2. Unique constraint/transaction allows only one commit of the business effect.
3. The second worker returns the existing result or handles the duplicate per contract.

### Test E — Retry Topic Reorders Events

1. Force v2 transient error and move to delayed retry.
2. Deliver v3 to the main consumer.
3. Verify strict/pending/version-guard policy.
4. Never silently drop v2 if v2 carries a mandatory delta.

### Test F — Partition Count Change

1. Create a test topic with the old partition count.
2. Emit events keyed by `orderId`.
3. Increase partition count in test environment.
4. Observe key mapping, ordering, and consumer behavior.
5. Never deploy to production without a transition plan.

### Test G — Crash and Rebalance

1. Consumer receives a batch.
2. One record processes slowly while a later record finishes.
3. Trigger rebalance/restart.
4. Verify checkpoint does not skip the unfinished record.

### Test H — Payment Timeout

1. Provider sandbox confirms charge yet drops the response.
2. Broker redelivers command.
3. Payment Service reuses the same idempotency reference / queries provider.
4. Verify zero double charges and reconciled state.

### Test I — Replay

1. Create an empty v2 read model.
2. Replay historical events into projector v2.
3. Verify zero emails/charges are re-sent.
4. Ensure v2 catches up and reconciles with source before cutover.

## 37. Step-by-Step Java/Spring and Kafka Lab Exercise

Exercise: build an **OrderStatusProjector** consuming Ordering events. An Order has only four states in this lesson—`PENDING`, `CONFIRMED`, `CANCELLED`, and `DELIVERED`—alongside increasing versions.

### Step 1 — Define the Contract

~~~json
{
  "eventId": "evt-1",
  "eventType": "OrderStatusChanged",
  "aggregateId": "ORD-1001",
  "aggregateVersion": 2,
  "operationId": "confirm-ORD-1001",
  "data": {
    "newStatus": "CONFIRMED"
  }
}
~~~

Document requirements:
- `eventId` stable across resends;
- `aggregateVersion` increases per source commit;
- Kafka key is `aggregateId`;
- consumer handles duplicates and stale events;
- unknown status/version reported per policy.

### Step 2 — Create Tables

~~~sql
CREATE TABLE order_projection (
    order_id VARCHAR(64) PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

### Step 3 — Transactional Processing

In one transaction, insert new `eventId` into `processed_events` and update `order_projection` by version + status. If duplicate, skip side effects. If a gap exists, state clearly whether to wait or apply a snapshot.

### Step 4 — Configure Producer and Consumer

Set partition `key=orderId` and a dedicated group ID for the projector. Configure delivery/retry/ack settings for your Kafka client/framework and ensure compatible idempotence settings. Do not rely solely on poll order if the handler dispatches asynchronously.

### Step 5 — Emit a Fault Sequence

~~~text
ORD-1001 v1
ORD-1001 v2
ORD-1001 v2 duplicate
ORD-1001 v3
ORD-1001 v2 delayed
ORD-1002 v1
~~~

Expectations:
- `ORD-1001` reflects v3 per state machine.
- Duplicate v2 creates no new side effect.
- Delayed v2 does not revert state.
- `ORD-1002` processes independently.
- Metrics/logs record duplicate and stale counts.

### Step 6 — Test Concurrency

Run multiple consumer instances in the same group and emit across many keys. Measure throughput, distribution, and DB contention. Send many events for the same key to observe serialization limits.

### Step 7 — Test Recovery

Crash the consumer after DB COMMIT before offset commit. On restart, the event redelivers yet data stays correct. Next, crash before DB COMMIT; the event must get another chance to process.

### Step 8 — Test Replay

Create a separate v2 projection using a different consumer group to replay. Do not connect the replay listener to Payment/email side effects. Reconcile v2 against v1 and the authoritative source.

## 38. Difference Between an Event Stream and a Business Transaction Ledger

For money and cumulative additions, the right design is sometimes a **ledger** with transaction IDs and constraints, emitting events from the ledger via an outbox.

~~~text
Payment ledger:
  transaction TX-1: authorize 500000
  transaction TX-2: capture 500000
  transaction TX-3: refund 100000
~~~

A read model can project the ledger into a summary. The source ledger enforces invariants; consumers must never create a new transaction every time an event is replayed.

When summing money from delta events, ensure each transaction is counted once, enforce sequence/version, or verify ledger completeness. **Last-write-wins** is not the right model for financial totals.

## 39. Data Security and Privacy in Event Pipelines

Because events can be replayed or delivered to many consumers, sensitive data can persist long-term across brokers, DLQs, and archives.

Principles:
- Publish only fields genuinely required by authorized consumers.
- Authenticate producer/consumer identities with service credentials and TLS/mTLS where appropriate.
- Broker ACLs restrict topic publish/consume; schema registry read access does not substitute for payload authorization.
- Never send payment tokens/passwords/raw card details in events.
- Log only necessary metadata; avoid dumping full PII payloads on deserialization errors.
- DLQs also require retention, encryption, and access policies.
- When user data is deleted/anonymized upon valid request, update projections and replay/backup plans accordingly.
- Never allow arbitrary services to emit `PaymentSucceeded` or `StockReleased` just because they know the schema.
- Validate correlation/operation IDs, yet never treat them as credentials.

A compromised consumer could replay events or inject fake messages if ACLs/identities are unguarded. Deduplication and version guards are useful, yet **do not replace producer authentication and authorization**.

## 40. Anti-Patterns to Avoid

### 1. Assuming Each Message Arrives Only Once

Passing in staging does not prove redelivery will never happen on crashes, rebalances, publish timeouts, or network partitions. Design idempotently from the start for critical side effects.

### 2. Generating a New `eventId` on Each Outbox Retry

The same logical event gets two IDs, defeating `eventId` inbox deduplication. Determine and persist `eventId` alongside the event intent.

### 3. Deduplicating by Payload Hash for All Event Types

Two independent orders with identical payloads are valid. Hashing helps detect conflicts under the same operation key, not replace business identity.

### 4. Checking Only `eventId` and Ignoring `operationId`

Two messages with different `eventId`s can stem from the same command retried by a client. Business operations need their own unique references.

### 5. Using a Static `Map` to Track Processed IDs

Multiple replicas do not share in-memory Maps; restarts wipe them. Use durable storage or constraints at the authoritative store.

### 6. ACKing Before Transaction COMMIT

A crash loses messages without applying business effects. Fix commit order and redelivery handling.

### 7. Reading Offsets Sequentially While Updating DB Arbitrarily in Parallel

A slow v2 can commit after v3. Use partition/key-aware serialization or version guards.

### 8. Treating Timestamps as Total Order

Clock skew across services, publish delays, and network reordering make timestamps insufficient to establish causal order.

### 9. Adding Partitions Without Evaluating Key Mapping

Future messages for a key can land in a different partition, changing observed ordering scope.

### 10. Using a Retry Topic and Ignoring Sequence Gaps

Failed v2 goes to delayed retry while v3 succeeds. If v2 is a mandatory delta, data becomes incomplete.

### 11. Assuming Broker Exactly-Once Extends to External Payments

External providers sit outside broker transactions. Payment operation IDs and reconciliation are required.

### 12. Using One Global Queue for Unnecessary Ordering

One poison message blocks all independent Orders. Scope ordering to true business boundaries.

### 13. Unconditionally Dropping Late `PaymentSucceeded`

The Saga may have cancelled, yet funds may have been captured. Late events need reconciliation/void/refund per authority, rather than dropping because state looks unexpected.

### 14. Replays Triggering External Side Effects Again

Rebuilding a read model must not re-send emails or re-request charges. Separate projectors from command handlers.

### 15. Ignoring Duplicate and Stale Event Metrics

HTTP APIs still return 200 while side effects corrupt or projections regress. Logs, metrics, alerts, and reconciliation are mandatory.

## 41. Pre-Production Design Checklist

| Item | Question to decide |
| --- | --- |
| Business invariant | Which effects must never repeat or apply out of order? |
| Event identity | Does `eventId` stay identical on republish? |
| Operation identity | Which key identifies the same business operation across retries? |
| Aggregate scope | Is ordering needed per Order, Account, Customer, or SKU? |
| Partition key | Does the key match aggregate boundaries and distribution? |
| Broker guarantee | Within what scope and configuration version do ordering/delivery hold? |
| Producer | Outbox, publish retries, stable IDs, producer idempotence? |
| Outbox ordering | Can multiple publishers reorder versions of the same aggregate? |
| Consumer | Inbox, unique constraints, local transactions, ACK timing? |
| Parallelism | Can workers run concurrently on the same key? |
| Versioning | Per-`aggregateVersion`, snapshot/delta semantics? |
| Gap handling | When v6 is missing and v7 arrives, wait or reconstruct? |
| Dedupe retention | How long are keys kept vs. retry/replay/business obligations? |
| External side effect | Do payment/email/providers have idempotency or reconciliation? |
| Retry policy | In-place retry, delayed retry, quarantine, DLQ? |
| Poison message | Will a malformed message block the whole partition? |
| Partition changes | How do adding partitions or changing keys affect ordering? |
| Schema evolution | Are old and new producers/consumers compatible? |
| Observability | Duplicates, stale events, gaps, lag, retries, DLQ, business mismatches? |
| Security | Producer identity, broker ACLs, PII, logs, DLQ retention? |
| Replay/rebuild | Can read models rebuild without running side effects? |
| Recovery | Runbooks for missing events, timeouts, out-of-order? |
| Testing | Crash before/after commit, rebalance, and network fault tests? |

## 42. Applied Exercises

### Exercise 1: Choosing IDs to Prevent Duplicates

A customer double-clicks "Place Order." The gateway forwards two requests producing two different `eventId`s. Is `eventId` deduplication at Inventory enough? Design `operationId` and a unique constraint at Ordering so only one Order is created for the same idempotency key.

### Exercise 2: Handling Lost ACK

A consumer commits `PaymentProjection` and crashes before ACK. On restart, the message arrives a second time. Describe the inbox + projection transaction and what status to return on duplicates.

### Exercise 3: Designing Keys for the Order Lifecycle

A topic carries many Orders. Choose a key so all states of `ORD-1001` share a partition under stable configuration while `ORD-1002` processes concurrently.

### Exercise 4: Event v3 Arrives Before v2

Under two contracts—(A) v3 is a full snapshot, (B) v3 is a delta containing only the change amount—explain the different handling required and why `sourceVersion > currentVersion` alone does not fit every case.

### Exercise 5: DLQ Creates a Gap

`OrderConfirmed` v2 fails schema validation and goes to the DLQ; `OrderCancelled` v3 is still processed. If the projection needs v2 to calculate cancellation fees, how should this be fixed? If v3 is an authoritative snapshot, can it be solved differently?

### Exercise 6: Kafka Partition Expansion

Topic `orders.events` expands from 4 to 8 partitions, changing key mapping. List tests to run before deployment and consumer mechanisms to protect against stale state.

### Exercise 7: Two Workers Updating Inventory Simultaneously

Two workers receive `ReserveStock(operationId=R-1)` concurrently. Both run `SELECT` and see no existing operation. Design unique constraints/atomic claims so stock is not reserved twice.

### Exercise 8: RabbitMQ Concurrency

A queue holds M1, M2, M3; three consumers process them in varying durations. Explain why completion order can differ from delivery order, and how to preserve per-entity ordering when required by business rules.

### Exercise 9: Payment Timeout

A PSP executes a charge yet the response is lost. A worker retries with a new ID. Analyze the risk, design a stable provider reference, and describe reconciliation.

### Exercise 10: Rebuilding a Projection

A read model has a bug and must replay 30 days of data. How do you avoid re-sending emails during the rebuild? If the broker only retains 7 days, what other source is needed?

### Exercise 11: Events from Two Contexts

Ordering `version=5` and Payments `version=3` both relate to `ORD-1001`. Can you compare `5 > 3` to discard `PaymentSucceeded`? Design independent `sourceVersions` in the read model.

### Exercise 12: Combining Inbox and Outbox

Consumer E-1 updates its database and produces event E-2. If the service crashes before publishing E-2, what transaction design guarantees E-2 is not lost, and why can E-2 still be emitted twice?

## 43. Self-Check Questions

1. How does duplicate publish differ from duplicate delivery?
2. How does `eventId` differ from `operationId`?
3. What property does at-least-once require of a consumer?
4. Does Kafka exactly-once mean external payment effects execute strictly once?
5. How does the outbox solve the dual-write gap on the producer?
6. What transactional relationship should inbox and business effects share?
7. Why can ACKing an event before DB COMMIT lose business effects?
8. Does one Kafka partition guarantee DB apply order when a consumer dispatches asynchronously?
9. How does `aggregateVersion` differ from broker offset?
10. Why is `key=eventId` usually unsuitable for preserving an Order's event sequence?
11. Can increasing partition counts change key-to-partition mapping?
12. Why is there no total order between events across different topics?
13. When v3 arrives before v2, do snapshots and deltas require the same handling?
14. How can a retry topic reorder effects for an entity?
15. Under parallel processing, should checkpoints advance to the highest completed offset or the contiguous completed prefix?
16. Does RabbitMQ guarantee completion order when multiple consumers read the same queue?
17. Why must `ChargePayment` carry a provider idempotency reference?
18. Can a late `PaymentAuthorized` simply be dropped when a Saga is already `COMPENSATING`?
19. Should read-model replays be allowed to re-send emails or re-run charges?
20. When a hot key limits throughput, which business invariants should be re-examined?
21. How does preventing duplicates at the business source differ from `duplicate detected` metrics?
22. Does a Schema Registry replace event identity, ordering, and idempotency?
23. If a consumer has seen v7 while missing v6, what recovery options exist?
24. Why is log timestamp insufficient on its own to determine business ordering?

## 44. Summary

For reliable event delivery, systems must **tolerate duplicates** and **protect ordering within the required scope**. These are related yet distinct problems.

- **Duplicates:** use stable `eventId`s for redelivery, `operationId`s for business requests, Outbox on producers, Inbox/unique constraints/transactions on consumers, and provider idempotency for external side effects.
- **Ordering:** choose suitable aggregate boundaries and keys/partitions; understand broker log order limits; combine `aggregateVersion`, state machines, gap handling, and concurrency control.
- **Recovery:** ACK after durable updates per consumption model, bounded retries, DLQ/quarantine handling, reconciliation on timeouts, and replays that avoid repeating side effects.
- **Observability:** measure duplicates, stale events, sequence gaps, consumer lag, outbox backlog, and business discrepancies rather than merely counting messages read.

Instead of aiming for "messages never duplicate and every message worldwide arrives in order," design so that **even when messages redeliver, arrive late, arrive out of order, or go temporarily missing, every critical business invariant stays protected and the system has a clear recovery path**.
