# Transactional Outbox and Transaction Boundaries with Business Data

## Lesson Objectives

In Microservices, a service often both modifies business data and needs to notify other services of that change. For example, Order Service saves a new order to its database and then emits an `OrderCreated` event for Inventory Service to reserve stock and Analytics Service to update reports. These two actions may look like a single job, but in reality they sit across **two systems with different transaction boundaries**: the Order database and the message broker.

If data is written first and the event is published afterward, the service can crash between the two steps: the order exists, yet no consumer receives the message. If the event is published before committing data, consumers can receive an event about an order that subsequently rolls back. Simply placing both lines of code inside an `@Transactional` method does not solve either failure window on its own.

**Transactional Outbox** is a design pattern that writes **business data and the intent to publish a message** within **the same local database transaction**. Another process reads the outbox and sends the message to the broker. It protects the relationship "if business state committed, an event record exists to be published," but **it does not create an ACID transaction spanning the database and broker**, nor does it eliminate the possibility of the broker receiving duplicate messages.

After this lesson, you will be able to:
- Explain atomicity boundaries across business data, outbox, relay, broker, and consumers.
- Analyze why "save to DB" and "publish event" are not inherently atomic.
- Design an outbox table and write to it alongside business data in a single local transaction.
- Compare polling-based relays and Change Data Capture (CDC).
- Protect data when a relay crashes before/after publishing, when messages duplicate, or when consumer processing fails.
- Design identity, ordering, schema evolution, retries, retention, and backlog observability.
- Implement SQL and Spring Boot/Java patterns, and build time-targeted failure tests.

## 1. Context: Business Data Must Accompany Events

A checkout flow might start like this:

~~~text
Client
   |
   v
Order Service
   |                     +--> Inventory Service
   |                     |
   +--> Orders DB        +--> Notification Service
   |                     |
   +--> Broker ----------+--> Analytics Service
~~~

When a client creates `order-471`, Order Service has two related responsibilities:

1. Save `Order(id=order-471, status=PENDING)` as the authoritative business state.
2. Deliver the `OrderCreated(orderId=order-471)` message to the event distribution system.

If only step 1 completes and step 2 is missed, Inventory does not know it needs to reserve items. If only step 2 completes and step 1 rolls back, consumers may process a non-existent order.

The business invariant can be stated as:

> For every successfully committed Order, there must be a durable intent to publish OrderCreated so downstream workflows can proceed.

This invariant **does not require every consumer to finish immediately**. It requires not losing the trigger that starts the workflow when the Order transaction succeeds.

### 1.1. Difference Between a Business Record and an Event Record

**Business record** is the authoritative state inside a service, such as `Order`, `Payment`, or `InventoryReservation`.

**Outbox record** stores the information needed to publish an event or command outside the service; it is a **committed communication intent**, not another copy authorized to mutate business state.

An `Order` row may have status `PENDING` while its outbox event is still `NEW`. That is completely valid: the business data has committed and the event has not yet been relayed.

## 2. Why Direct Publishing Creates the Dual-Write Problem

Consider this code:

~~~java
@Transactional
public void createOrder(CreateOrderCommand command) {
    orderRepository.save(Order.pending(command));
    kafkaTemplate.send("orders", toOrderCreated(command));
}
~~~

Both lines of code may sit in the same method, yet they do not by default belong to the same atomic commit unit.

### 2.1. Writing to the Database First and Publishing After

~~~text
T0  Begin DB transaction
T1  Insert Order(PENDING)
T2  COMMIT Orders DB
T3  Process crash
T4  OrderCreated not yet published
~~~

At T2, the Order is saved. At T3, the process terminates before the broker has the message. A controller retry does not always happen; even if the client retries, it might generate a new order or be deduplicated. The original event can still be lost if there is nowhere durable storing the publish intent.

### 2.2. Publishing First and Committing After

~~~text
T0  Begin DB transaction
T1  Publish OrderCreated to broker
T2  Broker receives and ACKs
T3  DB transaction fails and ROLLBACK
T4  Consumer processes OrderCreated
~~~

Consumers can observe an Order that does not exist in the source of truth. A broker ACK does not force the Orders DB to commit.

### 2.3. Waiting on a Publish Future Still Does Not Eliminate Failures

Suppose the code calls `send(...).get()` and waits for the broker ACK before committing the DB. Execution can still follow:

~~~text
Broker ACK success
       |
       v
DB commit fails
~~~

Conversely, committing the DB first and waiting for an ACK still risks losing the message on a process crash. If the broker received it but the ACK was lost, the application may also republish and cause duplicates.

**The problem lies in two resources having independent commits**, not merely whether synchronous or asynchronous APIs are used.

### 2.4. Which Resources Does `@Transactional` Protect?

In a Spring Boot application using a single `DataSource`, `@Transactional` typically controls the database transaction via the configured transaction manager. Kafka, RabbitMQ, REST APIs, object storage, and email providers do not automatically join that same local DB transaction simply because their code is called from that method.

Some frameworks support transaction coordination across resources to a limited extent; you must understand the exact boundaries and failure guarantees. Never assume any form of synchronization equals an atomic commit across DB and broker.

## 3. Where Does Transactional Outbox Place the Atomicity Boundary?

Standard flow:

~~~text
           Order Service
                 |
                 v
          BEGIN local DB tx
                 |
       +---------+----------+
       |                    |
       v                    v
INSERT/UPDATE Order    INSERT OutboxEvent
       |                    |
       +---------+----------+
                 |
                 v
           COMMIT DB
                 |
                 v
             Orders DB
                 |
                 v
          Outbox relay/CDC
                 |
                 v
              Broker
                 |
                 v
       Inventory / Analytics
~~~

**The guaranteed atomic unit is the business write + outbox write within the same database transaction.**

Because both records live in the local transaction, key cases behave as follows:

| Local DB transaction outcome | Business state | Outbox intent |
| --- | --- | --- |
| Commit succeeds | Present | Present |
| Rollback | No changes from that transaction | No intent record from that transaction |
| Application crash before commit | DB recovers per transaction semantics | Same outcome as business state |
| Crash after commit | Business state exists | Intent still exists; relay can continue |

After commit, publishing the event to the broker is a **separate** operation that can be retried from persisted data.

### 3.1. What Does the Outbox Guarantee?

When implemented properly:
- **Publish intent** is not lost merely due to a process crash after business commit.
- No event is emitted from the outbox for a rolled-back transaction.
- Message publishing can be decoupled from HTTP request latency.
- Checkpoints/statuses exist so the relay can recover after restart.
- Pending or failed messages can be observed.

### 3.2. What Does the Outbox Not Guarantee?

- It does not create an atomic commit between Orders DB and Kafka.
- It does not guarantee a message appears only once on the broker.
- It does not force every consumer to process the event successfully.
- It does not prevent consumers from duplicate processing if idempotency is missing.
- It does not guarantee global ordering across multiple services and partitions.
- It does not make an external payment API idempotent.
- It does not change the fact that downstream read models may update with lag.
- It does not prevent event schema changes from breaking consumer compatibility.

In short, the outbox **shifts the problem from "events can be permanently lost" to "stored events can be re-emitted."** Re-emitting is a major advantage, provided consumers are designed to tolerate duplicates.

## 4. Designing Business Data and Outbox Tables

Example database belonging to Order Service:

~~~sql
CREATE TABLE orders (
    id VARCHAR(100) PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    customer_id VARCHAR(100) NOT NULL,
    status VARCHAR(40) NOT NULL,
    total_minor BIGINT NOT NULL,
    currency VARCHAR(3) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);

CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload TEXT NOT NULL,
    status VARCHAR(30) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP,
    lease_owner VARCHAR(100),
    lease_until TIMESTAMP,
    created_at TIMESTAMP NOT NULL,
    published_at TIMESTAMP
);
~~~

This is an illustrative schema. Data types, indexing, status/lease model, timezones, lock semantics, and retention must be chosen for the specific database.

### 4.1. Notable Outbox Fields

| Field | Role |
| --- | --- |
| event_id | Stable identity for deduplication and investigation |
| aggregate_type | Domain entity or aggregate the event relates to |
| aggregate_id | Key for partitioning and per-aggregate ordering |
| aggregate_version | State version, helping discard stale events |
| event_type | Event name per integration contract |
| schema_version | Payload version so consumers interpret it correctly |
| payload | Packaged integration event content |
| status | NEW, CLAIMED, PUBLISHED, or operational status |
| attempt_count | Number of relay send attempts |
| next_attempt_at | Next retry timestamp |
| lease_owner, lease_until | Supports multiple relay workers, if using polling |
| created_at, published_at | Measures backlog and time from commit to publish |
| tenant_id | Scope, quotas, permissions, and tracing |

Not every implementation needs status/lease fields. A CDC relay reading the transaction log might not need polling statuses as shown above.

### 4.2. Identity and Ordering

The Event ID must remain identical across retries; if the relay generates a new event ID on each publish attempt, consumers cannot easily recognize a redelivered event.

Aggregate ID helps partition messages by entity. If Order 471 changes from `PENDING` to `CONFIRMED`, consumers need meaningful ordering between `OrderCreated` and `OrderConfirmed`. Aggregate version/sequence is a useful tool, though it must work alongside broker partitioning, publisher concurrency, and consumer behavior.

### 4.3. Payload Is a Contract, Not a Database Entity

Do not serialize a JPA entity or an entire `orders` table row directly into an event. Adding a new database column would inadvertently impact consumers. An integration event should contain only fields consumers are authorized and need to use:

~~~json
{
  "eventId": "evt-order-471-created",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-12T02:00:00Z",
  "aggregateId": "order-471",
  "aggregateVersion": 1,
  "tenantId": "tenant-A",
  "data": {
    "orderId": "order-471",
    "customerId": "customer-91",
    "totalMinor": 159900,
    "currency": "VND"
  }
}
~~~

The payload in this example is an integration contract; real systems need policies covering personal data, financial data, schema registries, and retention.

## 5. SQL Transaction: Business Data and Outbox Commit Together

An order creation example:

~~~sql
BEGIN;

INSERT INTO orders (
    id, tenant_id, customer_id, status,
    total_minor, currency, version, created_at, updated_at
) VALUES (
    'order-471', 'tenant-A', 'customer-91', 'PENDING',
    159900, 'VND', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
);

INSERT INTO outbox_events (
    event_id, tenant_id, aggregate_type, aggregate_id,
    aggregate_version, event_type, schema_version,
    payload, status, created_at
) VALUES (
    'evt-order-471-created',
    'tenant-A', 'Order', 'order-471',
    1, 'OrderCreated', 1,
    '{"orderId":"order-471","status":"PENDING"}',
    'NEW', CURRENT_TIMESTAMP
);

COMMIT;
~~~

Both `INSERT` statements must use **the same transaction of the same database connection/transaction manager**. Writing to the outbox only after the business transaction has committed recreates the original failure window.

### 5.1. Do Not Call the Broker Inside This Boundary to Replace the Outbox

Transactional Outbox does not require the service to publish before commit. Typically:
1. Validate business rules.
2. Write domain state.
3. Write the corresponding outbox record.
4. Commit quickly.
5. Return the response per contract.
6. Let the relay/CDC publish the event afterward.

Keeping database transactions short reduces lock contention and connection hold times. Waiting on a broker, downstream HTTP calls, or retries inside the transaction holds resources long without eliminating the dual-write problem.

### 5.2. Business Data Updates Must Pair with Appropriate Events

Order confirmation example:

~~~sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = 'order-471'
  AND status = 'PENDING'
  AND version = 1;

-- Only write OrderConfirmed if UPDATE actually transitioned state
-- and business conditions for confirmation were met.

INSERT INTO outbox_events (
    event_id, tenant_id, aggregate_type, aggregate_id,
    aggregate_version, event_type, schema_version,
    payload, status, created_at
) VALUES (
    'evt-order-471-confirmed',
    'tenant-A', 'Order', 'order-471',
    2, 'OrderConfirmed', 1,
    '{"orderId":"order-471","status":"CONFIRMED"}',
    'NEW', CURRENT_TIMESTAMP
);

COMMIT;
~~~

This SQL merely illustrates two operations in one transaction. A real implementation must **check that the affected row count equals 1 before writing to the outbox**; otherwise, an invalid state transition could still generate an event. Events must also be derived from authoritative domain state, not blindly inferred from an uncommitted request.

## 6. Spring Boot: Saving Order and Outbox in One Local Transaction

An application pattern:

~~~java
public record CreateOrderCommand(
    String orderId,
    String tenantId,
    String customerId,
    long totalMinor,
    String currency
) {}

public record OrderCreatedPayload(
    String orderId,
    String customerId,
    long totalMinor,
    String currency
) {}

public interface OrderRepository {
    void save(Order order);
}

public interface OutboxRepository {
    void save(OutboxEvent event);
}
~~~

Use case:

~~~java
@Service
public class CreateOrderUseCase {
    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final EventIdFactory ids;
    private final Clock clock;

    public CreateOrderUseCase(
            OrderRepository orders,
            OutboxRepository outbox,
            EventIdFactory ids,
            Clock clock) {
        this.orders = orders;
        this.outbox = outbox;
        this.ids = ids;
        this.clock = clock;
    }

    @Transactional
    public void create(CreateOrderCommand cmd) {
        Order order = Order.pending(
                cmd.orderId(), cmd.tenantId(),
                cmd.customerId(), cmd.totalMinor(),
                cmd.currency(), clock.instant());

        orders.save(order);

        OutboxEvent event = OutboxEvent.newEvent(
                ids.forOrderCreated(order.id()),
                cmd.tenantId(),
                "Order",
                order.id(),
                order.version(),
                "OrderCreated",
                1,
                new OrderCreatedPayload(
                        order.id(), order.customerId(),
                        order.totalMinor(), order.currency()),
                clock.instant());

        outbox.save(event);
    }
}
~~~

This is a structural example, not standalone code with full models/repositories/serializers. Things to keep right:
- `OrderRepository` and `OutboxRepository` share **the same transaction manager and `DataSource` belonging to the same data source**.
- When an error occurs on either insert, the transaction rolls back both the business write and the outbox write.
- Do not swallow exceptions in a way that lets the transaction commit unintentionally.
- If a command duplicates due to retry, business idempotency/unique constraints are needed to prevent creating endless new Orders and events.
- Create events from accepted domain transitions, not from unverified requests.

### 6.1. Spring Transaction Pitfalls

An `@Transactional` annotation can be present yet fail to apply a transaction as expected when invoking internal methods via self-invocation or when the transaction manager is misconfigured. Cases involving multiple `DataSource`s must explicitly specify the manager and separate data boundaries.

Instead of merely looking at annotations, verify via integration tests that both inserts truly commit/roll back together. This is testing a **transactional guarantee**, not adding extra annotations for peace of mind.

### 6.2. Do Not Modify Event Payloads After Commit

An outbox record should represent an immutable event with a clear event ID and schema version. If the relay queries current Order data on every retry to rebuild the payload, a retry of `OrderCreated` might contain information that changed later, making it hard for consumers to reconstruct state as of the event time.

There are two deliberate options:
- Store an immutable payload into the outbox right inside the transaction.
- Store a sufficiently durable representation and derive the integration payload with guaranteed version/semantics.

Do not fetch the "latest data" in place of "the event that happened" if the contract requires values as of occurrence time.

## 7. What Happens When the Service Crashes?

Examine each point:

~~~text
A: BEGIN
B: Save Order
C: Save Outbox
D: COMMIT DB
E: Relay read Outbox
F: Broker receives event
G: Broker ACK reaches relay
H: Relay marks PUBLISHED
I: Consumer processes event
J: Consumer commits local result
K: Consumer ACKs broker
~~~

| Failure point | Consequence | Recovery mechanism |
| --- | --- | --- |
| Before COMMIT | Transaction rolls back or DB recovers per ACID | No orphan events if in same transaction |
| After COMMIT, before relay | Order + outbox durable | Relay reads from outbox |
| Relay read, not yet published | Outbox still present | Retry after lease or next poll |
| Broker received, ACK lost | Relay unsure if published | Retry may publish duplicate |
| Broker ACKed then relay crashes before marking PUBLISHED | Message already on broker, outbox unmarked | Relay republishes; consumer must deduplicate |
| Relay marks PUBLISHED | Event should not be lost if ACK truly means durable per broker contract | Monitor broker retention, consumer health |
| Consumer commits then crashes before ACK | Broker may redeliver | Inbox/idempotent domain handler |
| Consumer fails before commit | Local DB rollback | Broker redelivery or retry per policy |

This table shows **each pair of systems has its own failure window**. Transactional Outbox handles the first gap well—between the business DB and message intent—but relay/consumers must still be designed for real delivery semantics.

### 7.1. Cannot Solve by "Marking Sent First"

If the relay marks `PUBLISHED` in the DB **before** the broker confirms receipt of the event:

~~~text
Mark PUBLISHED → Crash → Event not yet sent
~~~

The record is no longer retried and the event can be lost.

If the relay marks `PUBLISHED` **after** the broker ACK:

~~~text
Broker ACK → Crash → Not yet marked PUBLISHED
~~~

The event may be republished, but is not lost merely due to a local relay crash. This is typically an intentional trade-off favoring **at-least-once publication + idempotent consumer**.

### 7.2. Broker ACKs Must Be Understood per Configuration

A successful `send()` call returning from a client library does not always mean the message is durably stored as required. In Kafka, acknowledgments and producer idempotence/durability settings must be properly understood; in RabbitMQ, you must understand publisher confirms, queue durability, and appropriate delivery modes.

An outbox cannot compensate for a broker ACKing a message and later losing it due to weak durability settings, unsuitable retention, or misoperation. Reliability is the result of **the entire chain of commitments**, not just an outbox table.

## 8. Relay via Polling

One implementation approach is a periodic worker reading unpublished events:

~~~text
Outbox table --poll--> Relay worker --publish--> Broker
                              |
                              +-- mark published
~~~

Flow:
1. Find `NEW` records due for retry.
2. Claim a batch using a concurrency-safe mechanism.
3. Publish each event using the stored event ID, key, and payload.
4. Wait for broker ACK per contract.
5. Mark `PUBLISHED` after ACK.
6. On failure, increment attempt count and schedule retry with backoff.
7. When a worker crashes, the lease expires and another worker can reclaim.

### 8.1. Claiming Batches Properly with Concurrent Relays

With databases supporting the relevant syntax, you can use a query such as:

~~~sql
SELECT event_id
FROM outbox_events
WHERE (
    status = 'NEW'
    OR (status = 'CLAIMED' AND lease_until < CURRENT_TIMESTAMP)
)
  AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
ORDER BY created_at, event_id
LIMIT 100
FOR UPDATE SKIP LOCKED;
~~~

This SQL is illustrative; syntax and semantics of `SKIP LOCKED`, `LIMIT`, row locking, and isolation depend on the database. Workers should claim records in a short transaction, save `lease_owner`/`lease_until`, and commit the claim **before** waiting on broker sends.

Do not hold a SQL transaction/row lock open across a network call to the broker lasting seconds or minutes. Doing so increases contention and connection hold times without creating an atomic commit between DB and broker.

### 8.2. Claim -> Publish -> Acknowledge Pattern

~~~text
Local transaction:
  Claim batch and set lease
COMMIT

For each claimed event:
  Publish with stable event_id
  Await broker acknowledgement

Local transaction:
  Mark PUBLISHED
COMMIT
~~~

If the process crashes after publishing but before marking `PUBLISHED`, the event may be republished. Therefore, the relay must be designed for **safe re-emission**, rather than trying to claim exactly-once across two commits.

### 8.3. When a Lease Expires While the Old Worker Is Still Running

A worker can pause due to GC or network issues, its lease expires, and a second worker claims the same event. Both might publish. Risks can be reduced via owner tokens, claim generation/fencing tokens, and reasonable lease durations, but **leases cannot replace consumer idempotency**.

Prevent an old worker from writing `PUBLISHED` over a newer claim if doing so breaks management logic. A conditional `UPDATE` checking owner/claim generation can protect record state.

### 8.4. Poll Interval and Batch Size

Polling every few milliseconds can spike query load; polling too infrequently adds large event latency. Batches that are too large keep many events under a single lease, driving up tail latency when a worker crashes.

Parameters to measure:
- Poll interval.
- Batch size.
- Max concurrent publishes.
- Lease TTL.
- Broker ACK timeout.
- Retry backoff and jitter.
- Number of pending outbox rows.
- Publish throughput and backlog age.

Balance these against workload, database CPU/I/O, and broker capacity rather than picking a "standard" value for every system.

## 9. Relay via Change Data Capture (CDC)

Another option is CDC reading changes from the database transaction log and turning outbox inserts into messages.

~~~text
Business + Outbox COMMIT
          |
          v
Database transaction log
          |
          v
CDC connector (e.g., Debezium)
          |
          v
Event mapping / outbox router
          |
          v
Message broker
~~~

Potential advantages:
- No need to poll the table continuously on an interval.
- Can detect committed inserts near real-time.
- Leverages ordering in the database transaction log.
- Reduces polling query volume, depending on load and implementation.

However, CDC **does not automatically solve everything**:
- The connector must persist and recover offsets.
- Transaction logs/WAL/binlog incur retention and storage costs.
- Replication slots or slow connectors can cause logs to accumulate.
- Event routing/serialization must maintain stable contracts.
- When the broker fails, connector lag increases.
- When the outbox schema changes, connector mappings must stay compatible.
- Consumers can still receive duplicate messages during restarts/replays.

### 9.1. Do Not Equate Raw CDC with Integration Events

If a consumer subscribes directly to CDC of the `orders` table, it becomes coupled to internal database columns. When Order Service changes its schema, consumers can break even if the business contract did not change.

The outbox pattern uses CDC as a mechanism to **read outbox records designed as integration events**, rather than exposing all domain table mutations externally.

### 9.2. Polling or CDC?

| Criterion | Polling relay | CDC relay |
| --- | --- | --- |
| Initial complexity | May be simpler | Requires connector/log configuration |
| Latency | Depends on interval/batch | Can be low, depends on lag |
| Database load | Frequent table queries | Log reading and retention management |
| Ordering | Must design claim/publish order | Log-ordered at source, still needs broker mapping |
| Retry | Worker manages itself | Connector/offset and downstream retries |
| Operability | Workers/leases/indexes | Connector health, log slots, offsets |
| Duplicate emission | Yes | Possible |
| Best fit | Simpler systems or well-controlled polling | High volume/low latency when CDC expertise exists |

Choose based on operational capability and concrete commitments. Both start from the same principle: **business state and outbox intent are committed atomically in the local database**.

## 10. Ordering: Outbox Does Not Guarantee Global Ordering

Suppose Order Service emits:

~~~text
OrderCreated(order-471, version=1)
OrderConfirmed(order-471, version=2)
OrderCancelled(order-471, version=3)
~~~

A multi-worker relay, multi-partition broker, and parallel consumers can cause received order to differ from creation order without a policy. What can happen:
- Worker A claims event v1 but publishes slowly.
- Worker B claims event v2 and publishes first.
- Consumer receives v2 before v1.

### 10.1. Per-Aggregate Ordering

Usually only ordering within the same aggregate is needed, not total global order across all Orders.

Solutions may include:
1. Each aggregate has a version/sequence incrementing per transaction.
2. Use `aggregateId` as the partition key so the broker supports key-based ordering.
3. Control relay concurrency and claim order per aggregate.
4. Consumers check version; never apply an older event over newer state.
5. Handle gaps: wait/retry, query the authoritative source, or rebuild projection.
6. Have rules when events expire from retention or state is deleted.

### 10.2. Sequences Must Be Allocated Atomically

It is not enough for two concurrent transactions to count events and both assign `version=5`. Protect with aggregate row versions, optimistic locking, or suitable sequence allocation inside the local DB transaction.

An event version can come from the domain aggregate after a committed transition. If the transaction rolls back, that version and event should not become business fact.

### 10.3. Broker Ordering Has Scope

Kafka generally preserves order within a single partition, without guaranteeing total order across partitions. A topic keyed by `aggregateId` helps, yet consumer rebalances/retries/side effects still must handle idempotency and event versions. Never treat partition ordering as proof of no duplicates.

## 11. Consumers Need an Inbox/Idempotency

Complete path:

~~~text
Order DB:
  Order + Outbox --atomic COMMIT
          |
          v
Relay -> Broker (may publish again)
          |
          v
Inventory Consumer
          |
          v
Inventory DB:
  Inbox + Reservation --atomic COMMIT
~~~

Consumers can receive an event multiple times because:
- Relay republishes after an ambiguous ACK.
- Broker redelivers after a consumer crash.
- Consumer finishes processing but the ACK message is lost.
- Data replay to rebuild a service.
- Operators manually re-drive events.

### 11.1. Inbox Table

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within a local Inventory transaction:
1. Validate event schema/tenant/business conditions.
2. Claim `eventId` in the inbox via a unique constraint.
3. If already processed, return idempotent success.
4. If not yet processed, perform reservation by business key.
5. Commit the inbox record and business changes together.
6. ACK the broker per contract.

If the consumer crashes after local commit but before ACK, the broker may redeliver; the inbox protects the committed step.

### 11.2. SQL Example with Business Invariant

~~~sql
CREATE TABLE reservations (
    reservation_id VARCHAR(100) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(30) NOT NULL,
    UNIQUE (order_id, sku)
);
~~~

`UNIQUE (order_id, sku)` is just an example. If the business allows multiple reservations for the same SKU across different fulfillment attempts, the proper key might be `(order_id, sku, reservation_purpose)` or another business operation ID.

Do not rely solely on `eventId` to block duplicate side effects if upstream can emit two different event IDs for the same business intent. Both **message deduplication** and **business idempotency** are required.

### 11.3. Handling Duplicate Events Must Cause Zero Side Effects

If the consumer sees an event was already processed, it must not deduct stock or create a shipment again. It can safely ACK once it confirms the previous transaction succeeded.

Specifically, never save the inbox separately first and write the reservation in another transaction; if a crash occurs between the two steps, redelivery will assume the event was processed even though the business effect never happened.

## 12. At-Least-Once and "Exactly Once" Must Be Scoped Properly

A practical interpretation:
- **At-most-once:** messages may be lost, generally not re-sent.
- **At-least-once:** retried until confirmed per policy; messages may duplicate.
- **Exactly-once within a specific scope:** a platform can guarantee certain transactional operations or state updates within its own bounds.

Transactional Outbox is usually paired with **at-least-once publication** from the relay. It does not make consumer side effects happen once if the consumer is not idempotent.

Even when a broker offers exactly-once features for producers/stream processing, charging a card at a PSP, writing SQL in an external database, or sending an email still crosses different transaction boundaries.

Rather than claiming "end-to-end exactly once," describe the **protected business invariants**:
- One `OrderCreate` intent creates at most one Order.
- One `ReserveInventory` intent never reduces available stock twice.
- One `PaymentCapture` intent never captures twice.
- A state transition event is never applied repeatedly once committed.
- A workflow can recover from duplicates and crashes.

## 13. Event Identity, Correlation, and Contracts

An outbox message should carry metadata for both transport and business logic:

| Metadata | Purpose |
| --- | --- |
| eventId | Stable deduplication identity |
| eventType | Business meaning of the event |
| schemaVersion | Rules for reading the payload |
| aggregateId | Correlation/partitioning |
| aggregateVersion | Per-aggregate ordering |
| occurredAt | Business timestamp when recorded |
| correlationId | Links workflow steps together |
| causationId | Event/command that triggered the current event |
| tenantId | Data scope and security |
| traceparent | Links distributed tracing, if needed |
| producerService | Ownership, operations, audit |

Do not rely on system clocks across multiple services to establish absolute **total ordering**: clocks can drift. Sequence/version meaningful within a bounded context is usually better when ordering matters.

### 13.1. Events Are Facts That Happened, Not Unexecuted Intentions

Examples:
- `OrderCreated`: Order has been committed successfully.
- `InventoryReserved`: reservation has been committed.
- `PaymentAuthorized`: payment service has reached an authoritative conclusion per contract.
- `RequestInventoryReservation` may be a command, not the fact that Inventory has reserved.

Event naming must reflect the commit point. Emitting `OrderConfirmed` before the Order transaction commits means the message asserts an unconfirmed fact.

### 13.2. Do Not Expose Internal Aggregates

The domain model can evolve asynchronously from consumers. Integration events need a stable, versioned, information-bounded schema. Do not serialize entire ORM entities, lazy-loaded relations, or unnecessary passwords/tokens/PII.

## 14. Event Schema Evolution

When Order Service adds `currency` and removes an old field, consumers may not have upgraded yet. Outbox records persist with the payload version as of local commit, and the relay may publish minutes or hours later.

Therefore:
- Schema version must be stored with the event.
- Consumers may need to support old and new versions during a compatibility window.
- Do not remove old serializers/decoders while the backlog still contains old payloads.
- Check replay data from retention or archives.
- Business semantic changes must also be governed, not just data types.
- Schema registries/AsyncAPI can aid governance but do not automatically detect every semantic break.

### 14.1. Additive Change Example

Payload v1:

~~~json
{
  "orderId": "order-471",
  "totalMinor": 159900
}
~~~

Payload v2:

~~~json
{
  "orderId": "order-471",
  "totalMinor": 159900,
  "currency": "VND"
}
~~~

Adding a field can be compatible if older consumers ignore unknown fields and semantics remain unchanged; however, a strict JSON parser might reject new fields. Contract tests must reflect actual consumer behavior.

### 14.2. Never Silently Change Units or Field Meanings

If `totalMinor` represents minor currency units and the producer begins sending another unit under the same field name, the system can malfunction even though the JSON schema remains valid. That is a breaking semantic change.

## 15. Retries and Handling Failed Messages

Not all publish errors are the same.

**Transient:**
- Broker temporarily unavailable.
- Network timeout.
- Throttling.
- Connection reset.

These errors are generally suited for retries with backoff/jitter and a retry budget.

**Permanent or requiring intervention:**
- Payload fails serialization per contract.
- Topic does not exist due to misconfiguration.
- Message exceeds broker size limits.
- Authorization denied.
- Schema version rejected.
- Internal data invalid.

Do not infinitely retry a poison event without raising an alert.

### 15.1. Illustrative Retry Policy

~~~text
Initial attempt  -> failed
Retry 1: +1 second + jitter
Retry 2: +3 seconds + jitter
Retry 3: +10 seconds + jitter
Retry 4: +30 seconds + jitter
...
Max attempts / max age / manual review
~~~

These numbers are only examples; policy depends on SLA, latency, broker, event type, and criticality. An `OrderCreated` needed for prompt downstream progress may prioritize alerts and recovery differently from a less urgent `AnalyticsUpdate`.

### 15.2. Dead-Letter Queue and Stuck Outbox Records

When an event cannot be published due to non-self-recovering errors, it can move to `FAILED` status or a dead-letter path. However, DLQ does not mean "resolved":
- Needs an owner, alerts, and an investigation procedure.
- Never auto-delete events whose business effect remains unprocessed.
- Replays must preserve appropriate identity for deduplication.
- Fixing payloads or schemas must be audited and approved when required.
- Distinguish relay retries from consumer retries.

A system that "never loses messages" yet leaves events sitting in a DLQ for weeks can still violate business SLAs.

## 16. Preventing the Outbox Table from Growing Unbounded

The outbox grows continuously as the service handles transactions. Without retention and cleanup, the table becomes huge, indexes grow heavy, and polling slows down.

Measures:
- Index on `status`, `next_attempt_at`, and `created_at` suited to queries.
- Clean up `PUBLISHED` records per an agreed retention period.
- Partition the table by time or tenant if volume is high, depending on the database.
- Clean up in batches rather than using massive locking deletes.
- Monitor disk utilization, index bloat, and replication lag.
- If historical audit is required, store in a separate audit/archive system instead of keeping all records in the hot outbox forever.

### 16.1. Do Not Delete `NEW` Records Just Because They Are Old

A `NEW` event waiting three days might be a critical unpublished event. Cleaning up by TTL without checking status can lose intent. Cleanup must distinguish `PUBLISHED`, `FAILED`, and overdue `NEW`/`CLAIMED`.

If an event still cannot be published, it needs a handling/recovery workflow rather than deletion to make backlog metrics "look clean."

### 16.2. Purge Only with Sufficient Proof

Status `PUBLISHED` means the broker ACKed per contract, not that all consumers processed it. If business rules require proof of consumer completion, separate tracking/workflow confirmation is needed. Never use outbox retention as proof of end-to-end processing.

## 17. Backpressure Across DB, Relay, and Broker

Suppose Order Service generates 20,000 events per second while the relay only publishes 5,000 events per second. The outbox backlog grows even though every business transaction commits successfully.

~~~text
Business transactions --> Outbox table --> Relay --> Broker
      20k/s                 growing         5k/s
~~~

This is a **queueing/throughput problem**, not a SQL transaction bug.

Options:
- Increase relay workers or CDC throughput, if the broker and DB can handle it.
- Tune batch size, polling interval, and network/TLS settings.
- Partition events by aggregate/tenant, preserving required ordering.
- Throttle or defer certain non-critical writes when downstream is overloaded per policy.
- Define maximum buffer capacity and event delivery SLAs.
- Monitor outbox oldest age and catch-up capacity after broker outages.
- Avoid storing unnecessarily large payloads.

### 17.1. Scaling Relays Trades Off Ordering

Increasing worker concurrency can improve throughput, yet increases the risk of event v2 being published before v1 for the same aggregate. When ordering matters, appropriate claim and partitioning strategies are needed, not simply adding more workers.

### 17.2. Backpressure Does Not Automatically Arise from a SQL Table

An outbox table durably stores intent, yet does not automatically signal demand back to Order Service. If the backlog can exceed the storage budget, the system needs proactive policies: early alerts, quotas, admission control, or degraded-load modes proportional to business impact.

## 18. Observability and SLOs for the Outbox

Useful metrics:

| Metric | Meaning |
| --- | --- |
| outbox_pending_count | Number of unpublished events |
| outbox_oldest_pending_age | How long the oldest event has waited |
| outbox_publish_latency | Time from business commit to broker ACK |
| outbox_publish_attempts | Number of attempts per event |
| outbox_publish_errors | Errors by broker/topic/reason |
| outbox_relay_throughput | ACKed events/s |
| outbox_claimed_expired | Number of expired leases needing reclaim |
| outbox_poison_event_count | Events unable to auto-publish |
| broker_consumer_lag | How far behind consumers are from the broker |
| consumer_duplicate_count | Number of events successfully deduplicated |
| consumer_processing_errors | Domain/integration errors at consumers |
| end_to_end_workflow_age | How long a new Order takes to reserve/confirm |
| db_outbox_size | Disk usage, row/index size |
| cdc_connector_lag | Whether CDC is keeping up with the transaction log |

### 18.1. Do Not Measure Only Messages Sent

A dashboard showing the relay sent 10,000 messages/minute does not prove safety if 2,000 `NEW` events are exceeding SLA or consumer lag is continuously climbing.

Distinguish:
1. **Local commit succeeded.**
2. **Event intent saved in outbox.**
3. **Broker ACKed publish.**
4. **Consumer committed processing.**
5. **Final business workflow completed.**

Each step has its own source of truth and metrics.

### 18.2. Alerting on Backlog Age

Total pending count is useful, yet the age of the oldest record usually reflects business delay better. A small backlog with one critical event stuck for hours can be more alarming than a large backlog just formed during a burst.

Set separate alerts for critical events like `PaymentAuthorized` or `OrderCreated`, and separate less urgent `AnalyticsUpdate` streams if the architecture requires prioritization.

## 19. Security, Data Permissions, and Database Access Control

In a multi-tenant system:
- Outbox payloads can hold sensitive business data; store only necessary fields.
- Outbox tables must have proper access controls; do not allow every service to read directly.
- Relay credentials need permissions to read/update outbox state and publish to allowed topics, without broad DDL privileges if unneeded.
- Consumers must not treat `eventId` as proof of authorization; verify tenant/context.
- Tracing/logging should not dump full payloads containing PII or secrets.
- Broker ACLs, encryption in transit/at rest, and retention must be configured per data classification.
- Event replay must enforce permissions and auditing, especially when an old consumer is no longer authorized to access data.

Do not use the outbox as a backdoor to expose raw database schemas. Integration events must be governed by the service owning the business contract.

## 20. Outbox and the Saga Pattern

A Saga can use an outbox to reliably emit events/commands after each local step:

~~~text
Order DB:
  Create Order(PENDING) + Outbox(OrderCreated)
           |
           v
       Broker
           |
           v
Inventory DB:
  Reserve + Outbox(InventoryReserved)
           |
           v
       Broker
           |
           v
Payment DB:
  Mark request + Outbox(PaymentAuthorizationRequested)
           |
           v
       Payment processing / PSP
~~~

Saga and outbox solve **two different problems**:
- Saga: manages business step sequencing, intermediate states, timeouts, and compensation.
- Outbox: ensures message-sending intent corresponding to a committed local transaction is not lost between DB and broker.

A Saga can use an outbox; an outbox alone does not create a Saga. If Payment fails after Inventory reserved stock, you need a `ReleaseReservation` compensation and a state machine. The outbox only helps emit the respective commands/events reliably.

### 20.1. Command or Event?

**Event:** notifies of a fact that occurred, e.g., `InventoryReserved`.

**Command:** asks a service to perform an action, e.g., `ReserveInventory`.

Both can be stored in the outbox as message intents to be sent via the broker. However, the contract must distinguish them: publishing a `ReserveInventory` command does not mean Inventory has reserved stock. Only when Inventory commits the reservation and emits `InventoryReserved` is there proof the fact occurred.

### 20.2. UNKNOWN States Still Exist

An outbox does not solve the case where Payment calls a PSP and the response is lost. Payment Service must use a stable provider reference, idempotency, and reconciliation with the PSP. The outbox can emit `PaymentAuthorized` **after** Payment has an authoritative outcome and commits it locally.

Do not emit `PaymentAuthorized` simply because a request was sent to the PSP.

## 21. Outbox and Read Models / Eventual Consistency

Analytics or Search Service can build projections from events. When an Order commits at 10:00 and the event publishes at 10:00:02, a search index might not reflect the new order until 10:00:05.

~~~text
Orders DB     COMMITTED Order
Outbox        NEW -> PUBLISHED
Broker        Has OrderCreated
Search index  Still old -> catches up
~~~

This is consistency lag between the source of truth and read models.

If a client just created an Order and needs to see it immediately:
- Read directly from Order Service when read-your-writes is required.
- Return `OrderId`/representation from the command response.
- Provide operation status endpoints.
- Use version tokens or read-model watermarks if supported by the system.

Do not assume an eventually consistent projection is the authority for strong business invariants such as "is stock reserved?" or "has payment been collected?" if lag exists.

## 22. Mixing Synchronous REST Calls and Events

A service might make synchronous REST calls and emit asynchronous events. Business ownership must be clear:

~~~text
Order Service
  |
  +-- Local COMMIT Order(PENDING) + Outbox(OrderCreated)
  |
  +-- Optionally GET Customer profile for validation
  |
  +-- Event drives Inventory workflow
~~~

If a downstream HTTP call sits inside a local transaction, it still does not participate in the DB `COMMIT` without a real distributed transaction. Separate transaction boundaries and manage timeouts/unknown outcomes.

A useful design principle:
- If a synchronous result is required to decide whether business state may commit, evaluate where invariants are owned and how data is fetched prior to the transaction.
- If downstream work can happen after commit, save the event/command intent in the outbox.
- If downstream has critical side effects, use idempotency and status inquiry.
- If the whole workflow must preserve immediate invariants that cannot be compensated, re-examine service boundaries rather than forcing the outbox to guarantee what it cannot.

## 23. Common Mistakes

**"Using `@Transactional` commits Kafka alongside the DB."** False in standard local transaction setups. The broker resource has its own failure window.

**"Outbox guarantees end-to-end exactly-once."** False. The relay can publish duplicates after crashes or ambiguous ACKs; consumers must be idempotent.

**"Outbox events are copies of database rows."** Avoid this. Integration events need their own business contracts, data permissions, and schema versions.

**"Publishing first and committing DB after is fine if the broker is fast."** False. Consumers can process events from rolled-back transactions.

**"Mark `PUBLISHED` before sending to prevent duplicates."** Dangerous: crashing after marking but before sending loses the event.

**"Mark `PUBLISHED` after sending means zero duplicates."** False: a broker ACK can happen before a crash while the DB mark has not committed.

**"Multiple relay workers automatically preserve order."** False. You need per-aggregate sequencing/partitioning or consumer version guards.

**"Let the outbox table grow forever for auditing."** Can overload polling, indexes, and storage; auditing and hot outboxes serve different purposes.

**"Deleting events older than three days is good housekeeping."** Wrong if they are unpublished. Retention must check status/ACK and data policies.

**"CDC is always better than polling."** No universal answer; CDC requires operating logs, offsets, connector lag, and recovery.

**"Broker exactly-once means SQL consumers do not need idempotency."** Wrong scope. SQL/PSP side effects still have independent transaction boundaries.

**"Outbox solves Sagas and compensation automatically."** False. Sagas need state machines, deadlines, intermediate states, and compensating steps.

**"Having an event ID is enough for business deduplication."** Not necessarily. The same business intent can be emitted under multiple event IDs by upstream if the source is not idempotent; unique business keys are needed.

**"Broker ACK means all consumers have processed."** False. Publish ACK and consumer completion are distinct milestones.

**"After Order commits, the event must reach every consumer immediately."** Outbox supports eventual reliable delivery governed by relay/broker behavior; latency, backlog, and recoverable failures still occur.

## 24. Technical Testing Across Failure Points

Testing only the `OrderCreated`-to-Inventory happy path is insufficient. Include fault injection and data assertions.

### Case 1 — Business Transaction Rollback

Make `OrderRepository` throw or trigger a constraint failure after preparing the event. Expected: no new Order and no orphaned outbox event.

### Case 2 — Outbox Insert Failure

Force outbox `INSERT` to fail before commit. Expected: Order `INSERT` also rolls back; client receives an appropriate error and can retry with business identity.

### Case 3 — Crash Immediately After Local COMMIT

Stop the Order process before the relay runs. Expected: Order + outbox persist; after restart, the relay publishes `OrderCreated`.

### Case 4 — Broker Unavailable

Outbox continues holding `NEW`/`CLAIMED` and the worker retries with backoff; after broker recovery, events are published. Backlog age and publish errors must emit metrics/alerts.

### Case 5 — Broker Receives Event, ACK Response Lost

Relay retries with the same `eventId`. Expected: consumer is idempotent and business side effect occurs once.

### Case 6 — Relay Crashes Before Marking PUBLISHED

Broker ACKed, relay crashes. After lease expiration, the event may be republished. No lost data and no duplicate reservations.

### Case 7 — Two Relay Workers Claim Simultaneously

Have two workers compete. Expected: claim/lease state remains valid, no record gets permanently stuck; if a duplicate publish happens due to a lease race, the consumer remains safe.

### Case 8 — Consumer Crashes After Local Commit Before ACK

Inventory already created the reservation, yet the broker redelivers. Expected: inbox/business constraint prevents deducting stock twice.

### Case 9 — Event v2 Arrives Before v1

Expected: consumer applies version guard, retries/rebuilds per policy, and does not overwrite newer aggregate state with stale state.

### Case 10 — Schema v1 Still in Backlog When Code Deploys v2

Expected: relay can send v1 payload and the newer consumer still understands it within the compatibility window.

### Case 11 — Poison Event

Invalid payload or misconfigured topic/ACL. Expected: does not silently retry forever; enters error state, alerts, has owner and resolution path.

### Case 12 — Prolonged Broker Outage

Outbox accumulates many rows. Expected: database retains capacity, backlog is observable, quotas/load shedding and post-recovery catch-up exist.

### Case 13 — Tenant Isolation

Two tenants share an `aggregateId`. Expected: event scoping and consumer authorization are correct; no cross-tenant payload leaks.

### Case 14 — Outbox Cleanup

Clean up published records per retention. Expected: does not delete unresolved `NEW`/`FAILED` rows, does not break required replay capability.

### Case 15 — Long Local Transactions

Simulate a slow broker and verify `createOrder` does not hold a database transaction waiting for broker ACK. Expected: lock/connection hold time follows local DB operations, not broker latency.

**Core success criteria:** every committed business transaction has a corresponding intent; no events emitted for rolled-back transactions; duplicate publications do not multiply side effects; eventual delivery is observable and recoverable.

## 25. Transactional Outbox Implementation Checklist

- [ ] Identified the service owning the business data and database?
- [ ] Business write and outbox insert live in the same local transaction?
- [ ] Not publishing directly as the sole mechanism hoping two resources commit atomically?
- [ ] Events created from accepted business transitions?
- [ ] Event ID stable and unique per contract?
- [ ] Payload/schema version stored durably, not mutating from latest DB state?
- [ ] Suitable `aggregateId`, `aggregateVersion`, and ordering policy in place?
- [ ] Reasonable indexes/batch sizes and polling/CDC tooling?
- [ ] Recovery exists when relay processes crash?
- [ ] Marked `PUBLISHED` only after appropriate broker ACK?
- [ ] Retry backoff/jitter and poison event handling in place?
- [ ] Lease/concurrent claim safety or CDC offsets/recovery in place?
- [ ] Consumers use inbox/dedup within local business transactions?
- [ ] Business idempotency protects duplicate intents beyond `eventId`?
- [ ] Policies exist for schema evolution and historical replay?
- [ ] Security policy covers outbox payloads, topic ACLs, and tenant scope?
- [ ] DB storage limits and cleanup apply only to eligible events?
- [ ] Metrics exist for `oldest_pending_age`, retries, errors, throughput, consumer lag?
- [ ] Alerts and owners exist for stuck/`FAILED` events?
- [ ] Fault injection tested at COMMIT/ACK/crash/redelivery points?
- [ ] Clear distinction between "broker received" and "consumer processed"?
- [ ] Downstream Sagas/commands retain idempotency, status queries, and compensation?

## 26. Scenario Exercises

### Exercise 1 — Crash Between DB and Kafka

Order Service commits an order and crashes before `kafkaTemplate.send()`.

**Question:** What is lost, and how does the outbox fix it?

*Hint:* The Order is not lost, but the intent to publish the event is lost if kept only in RAM. Write Order and OutboxEvent in the same local transaction so the relay recovers after restart.

### Exercise 2 — Broker ACK Then Relay Crash

The relay publishes `OrderCreated`, the broker ACKs, and the relay crashes before `UPDATE status=PUBLISHED`.

**Question:** What should the restarted relay do? What mechanism does the consumer need?

*Hint:* Retry with the same `eventId` since there is no local confirmation mark. Consumers use an inbox and business unique constraints; absolute single-publish cannot be relied upon.

### Exercise 3 — Publishing Before Commit

A service sends `InventoryReservationRequested`, and then the DB transaction creating the Order rolls back.

**Question:** Why is this event no longer consistent with the source of truth? How to fix it?

*Hint:* Do not dispatch commands from an uncommitted transaction; store message intent in the outbox and publish after local `COMMIT`.

### Exercise 4 — Two Relay Workers

Two workers select the same 100 `NEW` rows, publish duplicates, and update statuses concurrently.

**Question:** What concurrency mechanism is needed?

*Hint:* Atomic claim, row locking/lease, or a CDC pipeline; owner tokens and idempotent consumers. Do not rely on unguarded read-then-update.

### Exercise 5 — Event Ordering

`OrderCreated` v1 and `OrderConfirmed` v2 reach the broker in reverse order due to two relay workers.

**Question:** What design preserves or reconstructs proper order?

*Hint:* Aggregate sequence/version, partition key, claim/publish policy, and consumer version guards/gap handling.

### Exercise 6 — Three-Day Backlog

A broker outage leaves one million `NEW` events in the outbox; a cleanup job deletes rows older than 48 hours.

**Question:** Is this safe?

*Hint:* No. Cleanup must never delete unpublished intent; backlog capacity, alerts, retry/recovery, and status-aware retention are needed.

### Exercise 7 — Sensitive Data in Events

A service stores the entire `CustomerEntity` (including internal PII) into the outbox and publishes it to all consumers.

**Question:** What is wrong here?

*Hint:* Outbox payloads must be minimal integration contracts with authorization/ACLs and privacy retention, not raw entities.

### Exercise 8 — Consumer Committed, Then Broker Redelivery

Inventory consumer records a reservation and crashes before message ACK.

**Question:** How do we avoid deducting inventory twice?

*Hint:* Inbox record and reservation in the same local transaction, with unique business keys and idempotent transitions.

### Exercise 9 — Does "Event Published" Mean "Checkout Complete"?

`OrderCreated` outbox `status=PUBLISHED`, yet Inventory has not reserved stock.

**Question:** Can `Order.CONFIRMED` be returned?

*Hint:* No. Broker publish ACK only confirms the send milestone; evidence from each Saga step or authoritative reservation/payment status is required.

### Exercise 10 — Polling or CDC?

A small service produces 20 events/sec and the team operates no CDC connectors. A large system produces tens of thousands of events/sec and has a CDC platform.

**Question:** How should these two contexts evaluate solutions?

*Hint:* Weigh SLOs, latency, volume, polling DB cost, CDC log/offset retention, and operational capability. Do not assume one technique is always superior.

## 27. Conclusion

**Transactional Outbox solves the critical gap between a local database COMMIT and the intent to publish an external message.** When business records and outbox events are stored in **the same ACID transaction**, they commit or roll back together. A process can crash after commit without losing trace of the event to be emitted, because a relay/CDC can read the outbox to resume.

Yet after COMMIT, the broker, relay, and consumers still operate across separate transaction boundaries. **Messages can be published in duplicate; consumers can crash after commit before ACK; events can arrive late or out of order.** Therefore, reliable design must combine the outbox with stable event IDs, polling/CDC recovery, retry/backoff, per-aggregate ordering, inbox/idempotent consumers, business constraints, schema compatibility, monitoring, and backlog handling procedures.

Practical principle: **Anything that must be atomic with business data should be written within the same local database transaction; anything traversing the network/broker must accept failure windows and implement verifiable re-emission, deduplication, and recovery mechanisms.**
