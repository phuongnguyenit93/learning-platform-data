# Handling Duplicate, Late, and Out-of-Order Messages

In a Domain-Driven Design system with multiple Bounded Contexts, a business event is often produced in one context and consumed in another. Because the two contexts have separate models, data, and lifecycles, sending messages over a broker does not automatically make their states consistent. A consumer may receive the same message multiple times, receive a message after newer messages have already been processed, or receive messages in a different order than they were created.

For example, Order Management emits `OrderPlaced`, `OrderCancelled`, and `OrderConfirmed`. Inventory reacts to reserve or release stock. If `OrderPlaced` is redelivered twice, Inventory must not reserve stock twice. If `OrderCancelled` arrives before `OrderPlaced`, the consumer should not produce an invalid state merely because it processes messages in arrival order. If `OrderPlaced` was processed but `OrderCancelled` arrives late, the consumer must be able to determine which version is newer.

The problem, therefore, is not forcing the entire system into a single transaction. The problem is identifying which invariants must be protected inside each Bounded Context, what level of consistency is needed across context boundaries, and then designing messages and consumers to withstand the real-world characteristics of distributed systems.

## 1. Start from the Bounded Context's Invariants

Each Bounded Context owns its own model and set of invariants. When a context receives events from another context, it must protect its own invariants. Do not turn the consumer into a place attempting to replicate the producer's entire model.

Suppose Order Management owns order status:

~~~text
OrderPlaced -> Confirmed -> Shipped -> Completed
                  |
                  v
              Cancelled
~~~

Inventory has a different model:

~~~text
InventoryItem
    |
    +-- availableQuantity
    +-- reservedQuantity
    +-- reservations
~~~

Inventory does not need to know every detail of an Order. It only needs the events and data required by its stock reservation rules. If Inventory receives `OrderCancelled`, a local invariant might be:

> Never release the same reservation more than once.

This is why idempotency is the consumer's responsibility. A producer can emit the same event multiple times without breaking Inventory's invariants.

Another invariant might be:

> Total reserved quantity must not exceed reservable quantity.

If a consumer processes out of order and applies an old event onto newer state, this invariant can be violated. Checking `eventId` alone is then insufficient; the consumer also needs version or business ordering information.

## 2. Three Common Failure Modes Are Not Identical

Duplicate messages, late messages, and out-of-order messages often appear together, yet require different handling mechanisms.

| Scenario | Example | Key Question |
|---|---|---|
| Duplicate | `OrderPlaced` with the same `eventId` delivered twice | Has this event already been processed? |
| Late | `OrderCancelled` occurred earlier but reaches consumer minutes later | Is this event still meaningful for the current state? |
| Out of order | Consumer receives version 5 before version 4 | Can version 5 be applied immediately? |
| Retry | Consumer hits transient failure and broker redelivers | Will retrying duplicate side effects? |
| Redelivery after timeout | Consumer wrote DB but failed to acknowledge broker | Broker treats event as unprocessed and redelivers |

A well-designed consumer typically must tolerate all three characteristics simultaneously. For example, event version 7 might be delivered before version 6, and then version 6 is delivered twice. Designs relying on a single technique are usually insufficient.

## 3. Event ID and Idempotency

Every domain event or integration event needs a stable identifier. `eventId` represents the message instance itself, not each broker delivery attempt.

An envelope might look like:

~~~json
{
  "eventId": "01J...",
  "eventType": "OrderCancelled",
  "aggregateId": "order-123",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-18T10:15:00Z",
  "schemaVersion": 1,
  "correlationId": "checkout-456",
  "causationId": "payment-failed-789"
}
~~~

If the broker redelivers the same event, `eventId` remains unchanged. The consumer can record processed events:

~~~text
processed_message
-----------------------------
consumer_name
event_id
processed_at
result

inventory-service | 01J... | ...
~~~

A unique key on the pair `consumer_name + event_id` forms a simple barrier against duplicate processing.

Crucially, the duplicate check must reside in the same transaction as the side effect it protects whenever possible. If the consumer performs:

~~~text
1. check that eventId does not exist yet
2. update inventory
3. record eventId as processed
~~~

without those three steps sharing a transaction, two consumer threads could both see the event as unprocessed and both apply the side effect.

With a relational database, a common pattern is:

~~~text
BEGIN

INSERT INTO processed_message(consumer_name, event_id)
VALUES ('inventory', :eventId)

-- If unique constraint reports duplicate:
-- roll back and treat message as already processed.

UPDATE inventory_item
SET reserved_quantity = reserved_quantity + :quantity
WHERE sku = :sku;

COMMIT
~~~

If the insert succeeds but the update fails, the transaction rolls back and the message can be retried. If both insert and update commit, any subsequent redelivery is blocked by the unique constraint.

This is a form of the Inbox pattern. The Inbox records messages accepted by the consumer. It is especially effective when the primary side effect lives in the same database transaction as the inbox.

## 4. Idempotency Is More Than Checking Event IDs

`eventId` identifies a redelivered instance of the same event. It does not solve the case where a producer emits two distinct events representing a single business action that the consumer should execute only once.

Example:

~~~text
eventId=A, OrderCharged(order-123, payment-456)
eventId=B, OrderCharged(order-123, payment-456)
~~~

Two events have different `eventId` values but reference the same `paymentId`. If business rules require a payment to be recorded only once, the consumer needs an invariant keyed by `paymentId`, not just `eventId`.

A unique key on a business key may be needed:

~~~text
payment_id UNIQUE
~~~

or a command idempotency key:

~~~text
requestId + operationName
~~~

Therefore, distinguish:

| Mechanism | What It Protects |
|---|---|
| `eventId` | The same message being redelivered |
| `aggregateId + version` | Version of the same aggregate |
| `businessId` | A business action being executed only once |
| `commandId` | The same command request being retried |

## 5. Aggregate Version Is a Better Ordering Signal Than Time

Timestamps do not always reflect true business order. Two services may have clock skew, events can sit in queues, and an earlier event may be published later.

If a producer owns the `Order` aggregate, it can increment a version on every aggregate change:

~~~text
Order v1 -> OrderPlaced
Order v2 -> AddressChanged
Order v3 -> OrderConfirmed
Order v4 -> OrderCancelled
~~~

The consumer can store `lastProcessedVersion` per aggregate:

~~~text
order-123 -> version 4
~~~

When receiving an event:

~~~text
event.version <= lastProcessedVersion
    -> stale or duplicate event, ignore

event.version == lastProcessedVersion + 1
    -> can be processed in order

event.version > lastProcessedVersion + 1
    -> missing earlier event
~~~

However, consecutive-version checks only fit when the consumer genuinely needs to process every event of the aggregate sequentially. Some consumers care only about the latest state. In that case, they can accept version 8 without seeing version 7, provided event 8 carries sufficient data or the consumer can fetch current state from an appropriate source.

Thus, version is a tool for expressing order, whereas whether strict ordering is mandatory remains a business and architectural decision.

## 6. When Events Arrive Out of Order

Suppose Inventory receives:

~~~text
OrderConfirmed v3
OrderPlaced    v1
OrderCancelled v4
~~~

There are at least three strategies.

### Ignore Ordering

The consumer processes events in arrival order. This only works when each event is independent and order does not affect invariants.

For example, a consumer writing events to an audit log might not need to reconstruct exact aggregate state.

### Drop Stale Events

The consumer stores the latest version and ignores events whose version is less than or equal to the processed version.

This suits projections whose goal is reflecting the latest state.

Example:

~~~text
lastVersion = 5
incomingVersion = 3

=> ignore
~~~

Do not use this approach if version 3 carries a mandatory side effect that must happen independently and version 5 cannot supersede it.

### Wait for Missing Events

If receiving version 5 while at version 3, the consumer can store version 5 in a pending buffer:

~~~text
lastVersion = 3
pending = {4, 5}
~~~

When version 4 arrives:

~~~text
apply v4
apply v5
lastVersion = 5
~~~

If version 4 does not arrive within an allowed window, the consumer can retry, request a replay, re-read state from the source, or route the case to a dead-letter workflow.

## 7. Not Every Event Needs Sequential Processing

A common mistake is enforcing system-wide ordering just because a single aggregate needs ordering.

Example:

~~~text
Order-123:
  v1 -> v2 -> v3 -> v4

Order-456:
  v1 -> v2
~~~

Typically, ordering only needs to be preserved within a causally related aggregate. Events for `Order-123` do not need to block events for `Order-456`.

If the broker supports partition keys, `aggregateId` can be used as the partition key so events for the same aggregate land in the same partition:

~~~text
partition key = orderId
~~~

This helps producers preserve publish order per partition, though it does not eliminate idempotency requirements. Consumers must still tolerate retries, redeliveries, and recovery scenarios.

## 8. Late Events Are Not Necessarily Invalid Events

An event with an old `occurredAt` processed at the present time can still be completely valid.

Example:

~~~text
10:00  OrderCancelled occurs
10:01  PaymentRefundRequested created
10:05  Payment context receives OrderCancelled
~~~

`OrderCancelled` arriving five minutes later does not mean the event expired. Consumers must distinguish:

- when the business event occurred;
- when the message was published;
- when the message was delivered by the broker;
- when the consumer processed it.

A good envelope includes both `occurredAt` and tracing metadata. Consumers should not use arrival time as proof that one event is newer than another when the business requires ordering.

## 9. Late Events and Processing Windows

Some problems accept late data within a defined window. For example, a reporting context aggregating daily revenue might allow yesterday's data to update for a few extra minutes.

In that case, define a processing window:

~~~text
Business date: 2026-11-18
Late-event grace period: 30 minutes
Book close: 2026-11-19 00:30
~~~

After book close, late-arriving events may:

1. apply a correction;
2. create an adjustment entry;
3. enter a reconciliation workflow;
4. be rejected if the business strictly disallows changes.

Do not use an arbitrary technical timeout to dictate business policy. Late-event acceptance windows must come from domain requirements.

## 10. Snapshots and Current State

A consumer encountering event version 12 while at version 8 might not need to replay versions 9, 10, and 11 if the domain permits fetching current state from a trusted source.

Example:

~~~text
Event stream
v1 v2 v3 v4 v5 v6 v7 v8 v9 v10 v11 v12
                     ^
                  consumer
~~~

The consumer can:

~~~text
1. detect gap 9..11
2. request snapshot or current state
3. update projection
4. record lastVersion = 12
~~~

This fits read models needing current state. It does not fit if each event triggers a distinct side effect that cannot be reconstructed from final state.

## 11. Combining Inbox with Version Checks

In many systems, a consumer needs both layers of protection:

~~~text
                 +----------------+
message -------->| Inbox / dedup  |
                 +-------+--------+
                         |
                         v
                 +----------------+
                 | Version check  |
                 +-------+--------+
                         |
                         v
                 +----------------+
                 | Domain update  |
                 +----------------+
~~~

The Inbox answers:

> Is this the exact same message already processed?

The Version check answers:

> Does this message match the aggregate's current version state?

These are two distinct questions. A new event may be non-duplicate yet arrive out of order. An in-order event may still be redelivered by the broker.

## 12. Consumer Pattern in Java

A simple consumer can express version policy as follows:

~~~java
public final class OrderEventConsumer {

    private final ProcessedMessageRepository inbox;
    private final OrderProjectionRepository projection;

    public void handle(OrderEvent event) {
        if (inbox.exists(event.eventId())) {
            return;
        }

        OrderProjection current =
                projection.findByOrderId(event.orderId());

        if (event.version() <= current.lastVersion()) {
            inbox.markProcessed(event.eventId());
            return;
        }

        if (event.version() > current.lastVersion() + 1) {
            throw new MissingEventException(
                    event.orderId(),
                    current.lastVersion(),
                    event.version()
            );
        }

        apply(event, current);
        projection.save(current.withLastVersion(event.version()));
        inbox.markProcessed(event.eventId());
    }
}
~~~

This example illustrates the concept only. In a real system, `projection.save` and `inbox.markProcessed` should follow an appropriate transactional strategy. If the two operations are not atomic, retries may happen and `apply` must be designed to tolerate retries.

## 13. Consumer-Side Optimistic Concurrency

Versions can also be protected with optimistic concurrency:

~~~sql
UPDATE order_projection
SET status = :status,
    last_version = :incomingVersion
WHERE order_id = :orderId
  AND last_version = :expectedVersion;
~~~

If zero rows are updated, another consumer may have updated the projection first or the message no longer matches the expected version.

This is useful when a partition can be processed concurrently or when multiple workers access the same projection.

## 14. Retries Must Accompany Idempotency

Retry handles transient errors; it does not guarantee a message is processed only once.

A consumer can fail because of:

- temporary database unavailability;
- downstream service timeout;
- network interruption;
- lock contention;
- deployment or restart.

If the broker retries the message, the consumer must assume the message may be redelivered after part of the side effect already succeeded.

Dangerous example:

~~~text
1. Call Payment Provider: charge succeeds
2. Database times out
3. Consumer throws exception
4. Broker retries
5. Charged again
~~~

Here, idempotency must be designed at the boundary of the payment operation. Use a `paymentId` or an idempotency key supported by the Payment Provider.

The principle is:

> Any side effect that can be retried must have a way to detect or absorb retries.

## 15. Dead-Letter Queue Is Not a Business Trash Bin

When an event cannot be processed after several retries, the system can move the message to a Dead Letter Queue (DLQ). However, a DLQ is only an operational mechanism; it does not decide business meaning.

A sound workflow might be:

~~~text
Broker
  |
  v
Consumer
  |
  +-- success ------------------> ACK
  |
  +-- transient failure --------> retry
  |
  +-- missing version ----------> wait/replay
  |
  +-- permanent invalid --------> DLQ + alert
~~~

For example, an event with an invalid schema may belong in the DLQ with an alert. Event version 10 arriving before version 9 should not automatically go straight to the DLQ; it may simply be missing an earlier message.

## 16. Poison Messages and Infinite Retries

A message that always fails due to bad data can create a loop:

~~~text
consume -> fail -> retry -> fail -> retry -> ...
~~~

Retry policies should be bounded and distinguish transient errors from permanent errors.

| Error Type | Handling |
|---|---|
| Database timeout | Retry with backoff |
| Downstream service unavailable | Bounded retry |
| Duplicate event | Acknowledge and ignore |
| Missing version | Wait/replay |
| Invalid schema | DLQ |
| Business rule violated due to data | DLQ or business workflow |

Backoff reduces load when downstream systems are struggling. Yet backoff does not replace idempotency.

## 17. Correlation ID and Causation ID

When one event triggers many others, investigating duplicates or ordering is easier if messages preserve causal relationships.

Example:

~~~text
PlaceOrder command
    |
    +--> OrderPlaced event
             |
             +--> InventoryReserved event
             |
             +--> PaymentAuthorized event
~~~

`correlationId` can tie the entire workflow together. `causationId` identifies which message directly caused the current message.

This does not solve ordering, but helps observability and diagnostics:

~~~text
correlationId = checkout-123

OrderPlaced
  eventId = e1

InventoryReserved
  eventId = e2
  causationId = e1

PaymentAuthorized
  eventId = e3
  causationId = e1
~~~

## 18. Distinguishing Domain Events from Integration Events

A domain event describes an occurrence meaningful inside a Bounded Context. An integration event is a message designed for other contexts to understand and consume.

For instance, the domain model might have:

~~~text
OrderConfirmed
~~~

The integration contract might be:

~~~json
{
  "type": "OrderConfirmed",
  "orderId": "order-123",
  "confirmedAt": "2026-11-18T10:15:00Z",
  "version": 3
}
~~~

Consumers should not depend on all internal aggregate details. Contracts should contain enough data for consumers to fulfill their responsibilities and preserve their own context invariants.

## 19. Do Not Use Distributed Transactions to Cure Everything

When two contexts must commit changes together, the first instinct is often attempting a transaction across both contexts. This sharply increases coupling and erodes the benefits of bounded contexts.

A usually better alternative is:

~~~text
Context A
  |
  | local transaction
  v
Domain change + Outbox
  |
  v
Message Broker
  |
  v
Context B
  |
  | local transaction
  v
Inbox + Domain change
~~~

The Outbox ensures data changes and writing the message to publish belong to the same local transaction. The Inbox lets consumers handle redeliveries safely. Together, these two patterns form a practical path for eventual consistency.

## 20. Sagas and Out-of-Order Messages

A long-running workflow across multiple contexts can be modeled with a Saga or Process Manager. Ordering then becomes not only a single-aggregate concern, but also a workflow concern.

Example:

~~~text
OrderPlaced
    |
    v
ReserveInventory
    |
    v
AuthorizePayment
    |
    v
ConfirmOrder
~~~

If `PaymentAuthorized` arrives after `OrderCancelled`, the Process Manager must maintain its own state to know where the workflow stands and decide how to react.

Do not assume the broker will always deliver messages in business-process order. The Process Manager must model workflow states and transition conditions.

## 21. Workflow State Machine

A Process Manager may have states:

~~~text
WAITING_FOR_INVENTORY
WAITING_FOR_PAYMENT
COMPLETED
CANCELLED
~~~

When events arrive:

~~~text
WAITING_FOR_PAYMENT + PaymentAuthorized
    -> COMPLETED

COMPLETED + PaymentAuthorized duplicate
    -> ignore

CANCELLED + PaymentAuthorized late
    -> compensate or ignore per policy
~~~

The key point is that transitions must be defined according to business rules. Not every late-arriving event is a technical error.

## 22. Commands and Events Have Different Requirements

A command typically has a requester and a single owner responsible for deciding whether to execute it. An event describes what has already happened.

For commands:

~~~text
CancelOrder(commandId=cmd-1, orderId=order-123)
~~~

The consumer or application service can store `commandId` to ensure a retried command is not executed twice.

For events:

~~~text
OrderCancelled(eventId=evt-1, aggregateVersion=4)
~~~

The consumer cares whether the event has already been processed and whether it fits the current version.

Do not rely on a single field to handle every message type.

## 23. How Long Should Inbox Records Be Retained?

The Inbox does not necessarily have to live forever. Retention depends on the system's replay capabilities and how long the broker can redeliver messages.

If duplicates can reappear days later due to replays, purging the Inbox too early can cause consumers to reapply side effects.

Therefore, answer:

1. Over what time span can messages be replayed?
2. Can the side effect be safely invoked again?
3. Does a business key provide an extra layer of idempotency?
4. Is a processing audit trail required?

If side effects are financial or irreversible business actions, retention and auditing generally must be stricter.

## 24. When Not to Deduplicate with Time-Bounded Caches

An easy but dangerous shortcut is caching `eventId` with a short TTL:

~~~text
eventId -> Redis TTL 5 minutes
~~~

If the broker redelivers after 6 minutes, the consumer no longer sees `eventId` and can execute the side effect again.

TTL is only suitable when the business tolerates duplicates after that period or when the side effect has its own idempotency. For critical invariants, use storage and retention driven by business requirements.

## 25. Ordering and Partitioning

If the broker supports partitions, a common strategy is:

~~~text
partitionKey = aggregateId
~~~

Then:

~~~text
Order-123 -> partition 4
Order-456 -> partition 7
Order-789 -> partition 4
~~~

Events for the same aggregate can be processed sequentially within a partition, while other aggregates still run in parallel.

Yet partitioning does not guarantee everything:

- retries can cause message redelivery;
- consumer restarts can shift processing timing;
- events from different producers may not share the same ordering domain;
- workflows spanning multiple aggregates may still need a Process Manager.

Thus, broker ordering is only part of the design. Invariants must still be protected in the consumer.

## 26. Multiple Aggregates Lack a Single Version

Suppose Payment and Order are two independent aggregates:

~~~text
Order v10
Payment v7
~~~

There is no shared `aggregateVersion` to say which event is globally newer. `OrderConfirmed` and `PaymentAuthorized` can be produced independently.

Do not try to merge two versions into an artificial global sequence. If the business requires a sequence of actions, represent that sequence using workflow or process state.

## 27. Read Models Can Accept Eventual Consistency

A dashboard page might display:

~~~text
Order: Confirmed
Inventory: Updating
~~~

This can be acceptable if users are clearly informed and critical write operations still validate authoritative data at the owning context.

A read model should not become the source of truth merely because it updates quickly. Each context must know which data is authoritative and which is only a projection.

## 28. When Events Are Lost

Duplicates and out-of-order delivery are mentioned more often than lost messages, yet consumers also need ways to detect or recover from gaps.

If a consumer receives:

~~~text
v1
v2
v4
~~~

recording `lastVersion=4` without detecting missing `v3` can leave a corrupted projection.

Recovery mechanisms can include:

- broker retention for replays;
- an event store;
- snapshots;
- APIs reading authoritative state;
- reconciliation jobs;
- periodic cross-checks.

A reliable system needs a recovery path when messages are lost or a consumer misprocesses them.

## 29. Reconciliation as the Final Safety Net

Never assume every consumer is always accurate. A reconciliation process can periodically compare projections against the source of truth:

~~~text
Authoritative Context
        |
        | compare
        v
Read Model
        |
        v
Mismatch detected
        |
        +--> replay
        +--> rebuild
        +--> correction
~~~

Reconciliation is particularly useful for contexts with important data that do not require synchronous transactions.

## 30. Testing Duplicate, Late, and Out-of-Order Cases

A consumer with idempotency logic needs tests for scenarios the happy path cannot prove.

Example:

~~~text
Given lastVersion = 3

When v4 arrives
Then projection becomes v4

When v4 arrives again
Then projection remains v4
And side effect is not repeated

When v6 arrives before v5
Then v6 is buffered or rejected according to policy

When v5 arrives
Then v5 and v6 are applied in valid order
~~~

Separate tests should cover:

| Scenario | Expectation |
|---|---|
| Same `eventId` twice | Side effect happens once |
| Two events with different `eventId`s but same business key | Business invariant remains protected |
| Old version | Ignored or handled per policy |
| Future version | Buffered/retried/rejected per policy |
| Retry after DB failure | No duplicate side effects |
| Invalid event schema | DLQ or error workflow |
| Consumer restarts mid-transaction | Can resume safely |

## 31. A Complete Example

Suppose Order Management emits:

~~~text
OrderPlaced       v1
OrderConfirmed    v2
OrderCancelled    v3
~~~

Inventory receives in order:

~~~text
OrderConfirmed v2
OrderPlaced v1
OrderPlaced v1
OrderCancelled v3
~~~

The consumer can handle this as follows:

~~~text
v2 arrives
  lastVersion=0
  gap detected
  -> pending v2

v1 arrives
  lastVersion=0
  -> apply v1
  -> lastVersion=1
  -> apply pending v2
  -> lastVersion=2

v1 arrives again
  -> eventId already processed
  -> ignore

v3 arrives
  -> apply cancellation
  -> release reservation
  -> lastVersion=3
~~~

If releasing the reservation calls another service, that release operation must also carry an idempotency key. Inventory's Inbox protection does not automatically protect external side effects.

## 32. Designing the Message Envelope

A pragmatic envelope can include:

~~~text
eventId
eventType
schemaVersion
aggregateType
aggregateId
aggregateVersion
occurredAt
correlationId
causationId
producer
payload
~~~

Not every system needs all fields. However, these fields typically answer key operational questions:

- Which message is this?
- Which aggregate does it belong to?
- Which business version?
- When did it occur?
- Which message caused it?
- Which workflow does it belong to?
- Which producer emitted it?

## 33. Choosing a Strategy by Consumer Type

There is no single ordering strategy for every consumer.

| Consumer | Typical Needs |
|---|---|
| Audit log | Can tolerate out-of-order |
| Search index | Usually needs latest state |
| UI projection | Version check and drop stale events |
| Inventory reservation | Idempotency + invariants + per-aggregate ordering if needed |
| Payment | Business-key idempotency is critical |
| Analytics | May need event-time and late-event handling |
| Process Manager | State machine + correlation + compensation |

Designing consumers from domain responsibilities prevents applying one heavy mechanism everywhere.

## 34. Design Process

When a Bounded Context consumes events from another context, follow this process:

~~~text
1. Identify source of truth
        |
2. Identify consumer invariants
        |
3. Determine if events require ordering
        |
4. Choose identities: eventId, businessId, aggregateVersion
        |
5. Design inbox/dedup
        |
6. Design gap and late-event handling
        |
7. Design retries and DLQ
        |
8. Design replay/reconciliation
        |
9. Test duplicate + late + out-of-order
        |
10. Observe and measure in production
~~~

## 35. Operational Metrics to Monitor

When message consistency matters, metrics should reflect both latency and ordering errors:

| Metric | Meaning |
|---|---|
| Consumer lag | How far behind the consumer is |
| Duplicate rate | How many messages are redelivered |
| Gap count | How many aggregates are missing versions |
| Pending event count | How many events are waiting for earlier events |
| DLQ count | How many messages could not be processed |
| Processing latency | How long an event takes from receipt to commit |
| Replay count | How many times recovery replays occurred |

These metrics help distinguish application bugs from normal distributed-system behavior.

## 36. Common Mistakes

### Using Only Timestamps to Decide Newer vs. Older

Clock skew and delivery delays mean arrival timestamps do not reflect business order.

### Deduplicating Only by `eventId`

This fails to protect business keys or side effects triggered by two distinct events.

### Assuming Broker Exactly-Once Solves Everything

Exactly-once at one transport layer does not automatically make external side effects idempotent.

### Sending Every Out-of-Order Event to the DLQ

An early-arriving event may simply be waiting for a preceding event.

### Infinite Retries

Poison messages can stall consumers and obscure valid messages.

### Forcing All Contexts into One Transaction

This breaks ownership boundaries and increases coupling between contexts.

### Lacking Replay or Reconciliation

When projections drift, the system has no reliable recovery mechanism.

### Failing to Identify the Source of Truth

When data diverges between two contexts, not knowing which context is authoritative turns repair into a debate rather than an explicit rule.

## 37. Checklist

Before deploying an integration flow to production, answer:

- Does the event have a stable `eventId`?
- Does the event carry the required aggregate or business operation identity?
- Is the consumer idempotent?
- After how long can duplicates still appear?
- Does the Inbox have adequate retention?
- Must events be processed in exact order?
- If ordering is required, how is order defined?
- What does the consumer do upon encountering a gap?
- What does the consumer do when an event arrives late?
- Can stale events be ignored?
- Do external side effects have their own idempotency?
- Do retries have backoff and limits?
- How are poison messages handled?
- Is there a DLQ handling procedure?
- Are replay or reconciliation in place?
- Do projections have a clear source of truth?
- Are metrics tracked for lag, duplicates, gaps, and DLQs?
- Do tests cover duplicates, retries, late delivery, and out-of-order messages?

## 38. Conclusion

Cross-context consistency is the problem of managing invariants and responsibilities between Bounded Contexts in a distributed system. Messages can duplicate, arrive late, or arrive out of order due to retries, brokers, partitions, consumer restarts, and many operational factors. Good design starts from business requirements: which context owns the truth, which invariants must be protected, and what level of consistency suffices for the use case.

From there, `eventId` and Inbox handle redelivery; business keys protect operations that must execute once; aggregate versions detect stale events or gaps; buffering, replays, and snapshots handle missing order; retries and DLQs provide recovery paths; reconciliation repairs drifted projections. These mechanisms should be combined according to each consumer's responsibilities rather than applying a uniform policy across the entire system.

The ultimate goal is allowing each Bounded Context to evolve independently while upholding necessary business commitments when communicating with other contexts.
