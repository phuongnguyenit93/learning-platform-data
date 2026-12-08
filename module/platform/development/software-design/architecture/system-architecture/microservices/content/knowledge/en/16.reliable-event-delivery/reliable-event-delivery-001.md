# The Non-Atomic Database Write and Message Publish Problem

In microservices systems, many business changes need to **simultaneously write local state** and **emit a message to another component**. For example, Ordering writes a new order to the database and then emits an OrderPlaced event so Inventory, Payments, or Notifications can continue the workflow. If the database and the broker are not within the same atomic transaction, the two actions can succeed or fail **independently**. This is the **dual write** problem (writing to two systems) and is a very common source of lost events, phantom events, or duplicate deliveries.

~~~text
Ordering Service
      |
      +--> (1) Database: save new Order
      |
      +--> (2) Message broker: publish OrderPlaced
~~~

The core question is: **How do we ensure that once a business state has been committed, the necessary message can eventually be published, even if the application crashes or the network fails between the two steps?** At the same time, if the publisher must retry sending, how do we prevent the consumer from processing the same effect twice?

A common answer is the **transactional outbox**, combining a local database transaction, an outbox publisher/CDC, a broker with durability mechanisms, and an idempotent consumer. This is not a system-wide ACID transaction; it primarily shifts the problem from "one of the two writes is permanently lost" to "an event may be sent repeatedly, but can be recovered and controlled." The lesson below walks through the failure timeline, solutions, table design, Java/Spring, operations, testing, and guarantee boundaries.

## 1. Distinguishing Atomicity from Reliability

**Atomicity** is a property of a transaction: changes within the same scope are committed together or rolled back together. A local ACID transaction in a single database can atomically write to both the Orders table and the Outbox table if both tables belong to the same transaction boundary.

**Dual write** occurs when an application must perform two operations with durable effects on systems with independent transactions, such as:

- INSERT an Order into PostgreSQL and publish OrderPlaced to Kafka.
- UPDATE a Payment in MySQL and send a message to RabbitMQ.
- Write state to a database and call an HTTP API to create a shipment request.
- Commit a transaction and then call an email service or payment gateway.
- Write to one database and update another database that does not share a transaction coordinator.

**Reliable event delivery** is the desire that messages are not lost due to crashes or outages under designed conditions, with retries, observability, and recovery. This guarantee must specify its scope: what the producer stored, to what level the broker acknowledged, how long the consumer can re-read, and how DLQ/replay is handled.

**At-least-once delivery** allows re-sending a logical message multiple times to reduce the likelihood of loss. It is **not synonymous** with "the business effect is applied only once."

**Idempotent processing** ensures that processing the same operation identity multiple times does not multiply unintended business effects. It is especially important when the outbox publisher or broker performs redelivery.

**Exactly-once** must come with a very specific scope. Some platforms support transactions or deduplication within their own log/stream scope, but do not by default provide an atomic transaction spanning a PostgreSQL database, a broker, and an external payment gateway.

## 2. Why Can't We Just Wrap Both Calls in a Java Transaction?

A flawed example:

~~~java
@Transactional
public Order placeOrder(PlaceOrder request) {
    Order order = orderRepository.save(Order.create(request));
    kafkaTemplate.send("order-events", order.id(), toOrderPlaced(order));
    return order;
}
~~~

A standard Spring `@Transactional` annotation on a JPA repository manages the **database transaction**. `KafkaTemplate.send` has its own send/ACK mechanism and transaction (if configured). Placing both statements in the same Java method does not make them commit together under a single ACID transaction.

There are at least two resources to care about:

~~~text
Resource 1: relational database      COMMIT DB?
Resource 2: message broker           PUBLISH ACCEPTED?
~~~

If the JVM or network dies between the two commit decisions, no `finally`, `catch`, or Java rollback call can guarantee returning both to the same state. Even a lost producer ACK leaves the application **not knowing** whether the broker has stored the event or not.

**A sequential function execution is not a distributed transaction.** Achieving atomicity between two resources requires a transaction coordination protocol supported by both sides, or changing the design so there is only one atomic commit followed by retryable asynchronous delivery.

## 3. Failure Windows When Writing to DB First, Sending Message After

The direct approach:

~~~text
T1: INSERT Order
T2: COMMIT database
T3: publish OrderPlaced
T4: broker ACK
~~~

Failure matrix:

| Time of failure | Database | Broker | Consequence |
| --- | --- | --- | --- |
| Before T1 | Unchanged | No event yet | Usually safe, retry command using idempotency |
| During transaction before T2 | Rolled back | No event yet | No half-baked state created |
| **After T2, before T3** | Order committed | No event yet | **Lost event** if no recovery mechanism exists |
| After T3 but before T4 | Order committed | May have stored event | Producer does not know outcome, retry may send duplicate |
| After T4 | Order committed | Broker ACKed per policy | Does not yet prove consumer has processed it |

The most dangerous situation is when **the DB commit succeeds, but the event is not published**. Inventory does not receive OrderPlaced and does not initiate stock reservation; Notifications has no message to send confirmation; Analytics is missing an order in reports. The system might not even throw an exception because the process died before logging.

If you only retry inside the `catch` block of the same request, the retry will not run when the process is killed, a pod is evicted, a machine loses power, or a prolonged network partition occurs. Retries must rely on **durable state that survives after the process dies**.

## 4. Reversing the Order: Is Sending Message First and Committing DB Better?

If reversed:

~~~text
T1: publish OrderPlaced
T2: broker ACK
T3: INSERT Order
T4: COMMIT database
~~~

A failure after T2 but before T4 leads to a **phantom event**: the consumer sees OrderPlaced, but the Order does not exist because the database transaction subsequently rolled back.

~~~text
Ordering publishes OrderPlaced
             |
             v
Inventory receives event -> starts reserving stock
             |
             v
Ordering rolls back transaction creating Order
=> Inventory performs an action based on a non-existent order
~~~

This can create orphaned reservations, incorrect confirmation emails, or reporting data without a source entity. Sending first does not fix dual write; it only trades **lost events** for **events that do not correspond to committed facts**.

Publishing an in-memory domain event before commit must also be distinguished from **public integration event publishing**: a domain event may be created when an aggregate changes, but an integration event should not be published via the broker to the outside before the authoritative transaction commits successfully.

## 5. "Quick Fixes" That Are Not Safe Enough

### 5.1. try/catch and Immediate Retry

~~~java
orderRepository.save(order);

try {
    publisher.publish(event);
} catch (Exception ex) {
    publisher.publish(event); // retry once
}
~~~

This does not handle a process crash between commit and the first publish, does not prove the DB transaction has committed, and can create duplicates if the ACK is lost. Retries need a **durable source of work** and appropriate limits/backoff.

### 5.2. @TransactionalEventListener(AFTER_COMMIT)

Running a listener after commit helps avoid some cases of publishing before commit, but if the application dies after DB commit and before the listener runs, the event is still lost. `AFTER_COMMIT` is an in-process listener execution timing mechanism, **not a durable outbox**.

### 5.3. Putting Publish in finally

`finally` does not run when the process is force-killed, the machine loses power, or the runtime crashes. Nor does a callback turn two resources into an atomic transaction.

### 5.4. Waiting for Broker ACK Before Returning HTTP Response

An ACK is useful for knowing a certain level of acceptance by the broker, but it does not solve the "DB committed, publisher has not sent yet" state when the process dies. If the publisher ACK is lost, the server does not even know whether the publish succeeded.

### 5.5. "Using Kafka Transactions Is Enough"

Kafka transactions can provide guarantees within the scope of related records/offsets in Kafka as configured, but they do not by default include the commit of an arbitrary SQL database. Do not conclude that a synchronized transaction between JPA and Kafka is end-to-end ACID simply because both support their own transactions.

### 5.6. "Just Republish When a GET Sees Something Missing"

Consumers and read models can legitimately lag; querying a replica cannot tell whether the source is missing an event or merely lagging. Indiscriminate republishing can cause duplicates and provides no clear recovery path when users do not continue querying.

## 6. Transactional Outbox: Changing the Model

The idea: instead of writing to the database and sending to the broker as two non-atomic actions inside a request, **write the business data and a message-publish request record in the same local transaction**.

~~~text
                   SAME DATABASE / SAME TRANSACTION
Ordering             +-----------------------------+
  | -- BEGIN ------->| Orders table                |
  | -- INSERT Order ->| Order #1001                 |
  | -- INSERT Outbox->| Outbox(evt-1001, PENDING)   |
  | -- COMMIT ------>| Both commit together        |
                     +-----------------------------+
                                  |
                                  v
                           Outbox publisher
                                  |
                                  v
                             Message broker
                                  |
                                  v
                             Consumers
~~~

If the database commit fails, **neither the Order nor the outbox record exists**. If the commit succeeds, **both exist together**. The publisher may die, but the outbox record remains in the database for another worker or a subsequent run to continue publishing.

The atomicity achieved is between **business state and the intent to publish the message** within the same database. Delivering the message over the network and consumer processing remain asynchronous, subject to delay and duplication.

### 6.1. Why Does the Outbox Not Need to Send Inside the Request?

The request can commit the Order and outbox very quickly, returning `201 Created` or an appropriate command status. A worker/CDC handles publishing. This reduces the command's direct runtime dependency on the broker, while introducing **eventual consistency**: consumers receive the message some time after commit.

It is necessary to clearly state the event delivery SLA, monitor backlog, and define when the command is considered complete. For example, `PlaceOrder` may complete the order-recording step while the overall payment/shipping workflow is `PENDING`.

### 6.2. When Should It Be Used?

Transactional outbox is suitable when:

- A service owns a local database and needs to emit integration events corresponding to data changes.
- You cannot afford to lose events when the broker is temporarily down after DB commit.
- Asynchronous propagation and duplicate handling are acceptable.
- You want to scale the publisher independently from request handlers.
- You want to audit/troubleshoot events waiting to be published.

Not every message requires an outbox. Non-critical telemetry may tolerate loss; commands without a DB write at the sender can use direct durable broker sends with appropriate retries. The decision depends on business requirements.

## 7. Designing the Outbox Table

An illustrative PostgreSQL schema:

~~~sql
CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(32) NOT NULL,
    total_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    version BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(120) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    claimed_by VARCHAR(120),
    claim_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    last_error TEXT
);

CREATE INDEX outbox_pending_idx
    ON outbox_events (next_attempt_at, occurred_at)
    WHERE status = 'PENDING';

CREATE INDEX outbox_aggregate_idx
    ON outbox_events (aggregate_type, aggregate_id, aggregate_version);
~~~

Fields:

| Field | Purpose |
| --- | --- |
| event_id | **Logical event** identifier stable across retries |
| aggregate_type/id | Owner and business entity of the event |
| aggregate_version | Version for consumers to check ordering and stale updates |
| event_type | Semantic event name, e.g., OrderPlaced |
| schema_version | Payload contract version |
| payload | Snapshot of event data at transaction time |
| occurred_at | Timestamp when the fact was recorded by the owner |
| status | PENDING, CLAIMED, PUBLISHED, or designed states |
| attempts/next_attempt_at | Retry budget and backoff |
| claimed_by/claim_until | Coordination across multiple publisher workers |
| published_at | Timestamp when publishing was confirmed per policy |
| last_error | Error information for operations |

This schema is only an example. For a multi-worker poller, indexes and states must fit the actual claim queries; if using CDC, fields like PENDING/CLAIMED/PUBLISHED may not be needed because progress is checkpointed at the connector. Do not apply this exact table blindly to every outbox style without considering the delivery method.

### Designing the Payload at Commit Time

The outbox should contain the data to be published in the state determined **within the transaction**, rather than storing only `orderId` and having the publisher fetch the `Order` minutes later. If the Order data has changed, reading the current state could cause the `OrderPlaced` event to contain data from after the Order was modified or cancelled, no longer matching the original fact.

If an event is too large, a separate reference/snapshot can be stored, provided the referenced data has an appropriate lifecycle, versioning, and access control. Simply storing a pointer to current state does not automatically preserve past semantics.

## 8. Writing Order and Outbox in a Single Transaction

Pseudo flow:

~~~text
POST /orders
  -> authenticate, authorize, validate
  -> begin database transaction
  -> create Order per domain rules
  -> INSERT orders(...)
  -> INSERT outbox_events(eventId, OrderPlaced, payload)
  -> COMMIT
  -> return Order id/status/version
~~~

In Java/Spring:

~~~java
@Service
public class PlaceOrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final EventSerializer serializer;

    public PlaceOrderService(
            OrderRepository orders,
            OutboxRepository outbox,
            EventSerializer serializer) {
        this.orders = orders;
        this.outbox = outbox;
        this.serializer = serializer;
    }

    @Transactional
    public PlaceOrderResult place(PlaceOrderCommand command) {
        Order order = Order.create(
            command.orderId(),
            command.customerId(),
            command.items()
        );

        orders.save(order);

        OrderPlaced event = new OrderPlaced(
            UUID.randomUUID(),
            order.id(),
            order.version(),
            Instant.now(),
            order.customerId(),
            order.totalMinor(),
            order.currency()
        );

        outbox.insert(
            event.eventId(),
            "Order",
            event.orderId().toString(),
            event.orderVersion(),
            "OrderPlaced",
            1,
            serializer.toJson(event)
        );

        return new PlaceOrderResult(order.id(), order.status().name());
    }
}
~~~

Types such as `Order`, `OrderRepository`, `OutboxRepository`, `Command`, `EventSerializer`, and records are illustrative components not fully defined in this snippet. A real implementation needs imports, validation, optimistic locking, a unique constraint for command idempotency, and transaction tests.

Mandatory conditions:

- `orders.save` and `outbox.insert` must genuinely participate in the **same database transaction**.
- Do not configure `REQUIRES_NEW` on the outbox, which would let it commit independently of the Order.
- If the outbox insert fails, the entire transaction must roll back.
- Domain events are only published to the broker after commit via the publisher.
- `eventId` should be generated once per logical event; workers must preserve it across retries.
- If the `PlaceOrder` HTTP request is retried after a response timeout, **command idempotency** is needed to avoid creating two Orders and two different logical events.
- If multiple events arise within one transaction, write each outbox record with an appropriate aggregate version or sequence.

## 9. Where Can a Transaction Fail?

| Failure | Order row | Outbox row | Conclusion |
| --- | --- | --- | --- |
| Exception before BEGIN | None | None | Safe |
| Order INSERT error | Rolled back | None | Safe |
| Outbox INSERT error | Order rolled back | Rolled back | Prevents an Order missing its event |
| DB commit succeeds | Present | Present | Durable record exists to publish |
| Process dies right after commit | Present | Present | Another publisher can continue |
| Broker down for several minutes | Present | Present | Outbox accumulates, needs monitoring |
| Publisher publishes successfully but ACK is lost | Present | Present, unmarked | Risk of duplicate send on retry |
| Publisher sends successfully then dies before marking PUBLISHED | Present | Present, still pending/claimed | Risk of duplicate send |
| Consumer processes then dies before ACK | Present | Present | Broker may redeliver, consumer must be idempotent |

Do not claim the system is "exactly once" from the table above. The goal is **not losing a logical event due to the gap between DB commit and publish**, while duplicates are controlled using identity, inbox/idempotency, and consumer transactions.

## 10. Two Common Ways to Publish the Outbox

### 10.1. Polling Publisher

A worker periodically queries unpublished outbox records and publishes them to the broker. When multiple workers exist, records must be claimed safely so they do not all continuously send the same records.

~~~text
Outbox database
   |
   +-- poll unpublished batch
   +-- claim records via lease/locking
   +-- publish to broker, wait for confirmation
   +-- mark PUBLISHED
   +-- if outcome unknown, retry after backoff
~~~

Pros: simple, easy to understand, no CDC infrastructure required. Cons: must manage polling interval, retries, dead-lettering, contention, ordering, outbox table size, and cleanup.

**Do not keep a DB transaction open while waiting a long time for a broker ACK.** You can claim a batch quickly in a transaction, commit the claim, publish outside the transaction, and then update the status based on the result. When a lease expires or a worker dies, another worker can reclaim the record; duplicates can still happen and must be accepted.

An example claim in PostgreSQL within a short transaction:

~~~sql
-- Illustrative; requires application code to control transaction and lease.
WITH picked AS (
    SELECT event_id
    FROM outbox_events
    WHERE
        status = 'PENDING'
        AND next_attempt_at <= now()
    ORDER BY occurred_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE outbox_events AS o
SET
    status = 'CLAIMED',
    claimed_by = 'publisher-1',
    claim_until = now() + interval '30 seconds',
    attempts = attempts + 1
FROM picked
WHERE o.event_id = picked.event_id
RETURNING o.*;
~~~

**Important:** When using a `CLAIMED` status, there must be a job/condition to **reclaim expired leases**, otherwise a dead process will leave records stuck forever. The example above only claims `PENDING`; a real system must make expired `CLAIMED` rows eligible to be claimed again and prevent an old worker from marking `PUBLISHED` after another worker has taken the lease unless controlled by an appropriate lease token/fencing mechanism.

The worker can:

1. Claim records and receive a lease token.
2. Send the message with a stable `eventId`.
3. Wait for broker ACK according to the durability policy.
4. Update to `PUBLISHED` only if the claim is still valid or via a safe fencing protocol.
5. On timeout, compute `nextAttemptAt` and transition state for retry.
6. On permanent errors such as invalid schema, move to a state requiring investigation rather than hot-retrying infinitely.

If the broker received the message but the ACK timed out, the worker must assume the outcome is **unknown**, not definitely failed. Retrying can create a duplicate.

### 10.2. Change Data Capture (CDC)

Instead of polling rows, a CDC connector can read committed changes from the database transaction log/WAL and emit outbox records to the broker.

~~~text
Ordering transaction:
  INSERT Order
  INSERT Outbox
  COMMIT
          |
          v
Database WAL / change stream
          |
          v
CDC connector (e.g., Debezium)
          |
          v
Kafka topic(s)
          |
          v
Consumers
~~~

Pros:

- Reads changes from the log, avoiding high-frequency polling queries on the table.
- Can preserve relation to commit order within the scope supported by the database/connector.
- Can route events using an outbox event router/transform.
- Decouples the application write path from publish workers.

Challenges:

- Requires operating connectors, replication slots, log retention, and checkpoints.
- Database WAL can grow in size if the connector lags for a long time.
- Initial snapshots or connector restarts need policies to avoid unexpected duplicates.
- Outbox schema and routing transforms become operational contracts.
- When the connector fails, retries, alerts, replay/backfill, and consistency protection are required.
- Ordering guarantees across partitions/broker topics must be verified; do not assume global order.
- CDC does not by itself solve consumers causing duplicate side effects.

**Both polling and CDC rely on the same principle: event intent is recorded atomically with business data.** They differ in how committed records are delivered to the broker and how progress is managed.

## 11. Comparing Polling Outbox and CDC

| Criterion | Polling publisher | CDC from transaction log |
| --- | --- | --- |
| Application integration | Self-implemented worker and repository | Specialized connector/stream processor |
| Latency | Depends on polling interval and load | Typically low, depends on connector/log/broker |
| Database load | Querying/claiming/updating outbox | Reading logs, still incurs WAL/slot overhead |
| Multiple workers | Claim/lease, avoiding contention | Connector coordinator/partitioning |
| Retry | Application manages state and backoff | Connector manages checkpoints/retries; still needs operations |
| Ordering | Must be designed per aggregate/sequence | Can preserve commit order within source scope then route appropriately |
| Cleanup | Needs deletion/archival of published rows | Needs data retention and log/slot management |
| Failure recovery | Rescan pending/expired leases | Resume from checkpoint/log position |
| Operations | Less infrastructure, more custom code | Specialized infrastructure and connector monitoring |
| Duplicates | Possible, especially on ambiguous publish ACK | Still possible during replay/checkpointing |
| When suitable | Small teams, moderate workload, direct control desired | Systems with CDC platform, high throughput, streaming needs |

Do not choose CDC just to call the solution "exactly once." Both remain subject to network, broker, and consumer failure modes.

## 12. Publish Outcomes Must Be Understood by Layers

An event goes through stages:

~~~text
1. Business transaction committed
2. Outbox record exists
3. Publisher reads record
4. Client library accepts send
5. Broker ACK per configuration
6. Consumer receives record
7. Consumer commits local database
8. Consumer ACK/commits offset
9. Workflow/business completed
~~~

Stage 4 does not guarantee the broker has stored it. Stage 5 does not prove the consumer has finished. Stage 8 does not prove external side effects such as email/payment gateway happened once. Stage 9 is a separate business state determined by the domain owner/workflow.

Example when a user places an order:

- `201 Created` from Ordering may mean **Order created and outbox written**.
- `StockReserved` event may arrive later and require a saga to update the Order.
- `PaymentCaptured` event may arrive late or fail.
- Only when domain conditions are satisfied can the Order transition to `CONFIRMED` or `READY_TO_SHIP`.

The UI must distinguish between **request received/saved** and **entire workflow completed**.

## 13. Duplication Is Inevitable in the Unknown ACK Window

A scenario:

~~~text
Publisher -> Broker: publish OrderPlaced(evt-101)
Broker: stores successfully
Broker -> Publisher: ACK
Connection drops before Publisher receives ACK
Publisher: unknown outcome
Publisher retries evt-101
Broker may receive evt-101 again
~~~

If the publisher changes `eventId` on each retry, the consumer cannot easily tell that two messages are the same logical event. Generate `eventId` **when writing to the outbox** and reuse it unchanged across all publish/replay attempts of that record.

The consumer can store processed event IDs in the same local transaction as the projection:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumer execution:

~~~text
Receive OrderPlaced(eventId)
BEGIN TRANSACTION
  if (consumer, eventId) already processed:
      do not create new side effects
  else:
      INSERT processed_events unique
      update projection / write internal command
COMMIT
ACK broker or commit offset
~~~

You can use `INSERT ... ON CONFLICT DO NOTHING` to handle races, but the application must check that the insert actually inserted a row before running side effects. The processed ID and projection must be in the same transaction; if the inbox commits before the projection, a crash could cause subsequent deliveries to skip an event that was never applied.

### Cases Requiring Business Idempotency Beyond Event ID

If the publisher or upstream creates two **different logical events** for the same business operation, deduplicating by `eventId` is not enough. For example, an HTTP `POST PlaceOrder` retried with a new request ID creates two Orders. You need an idempotency key at the **command boundary**, a unique constraint on the business operation, and returning the saved result when receiving the same request.

Order example: `customerId + checkoutAttemptKey` is the operation identity, while `eventId` identifies each event generated from a commit. These two layers have different responsibilities.

## 14. Consumer Side Effects and Inbox

Suppose Analytics receives `OrderPlaced` and increments revenue:

~~~text
Receive evt-101
  -> UPDATE daily_revenue += 159900
  -> COMMIT DB
  -> ACK broker
~~~

If a crash happens after COMMIT but before ACK, the broker redelivers and Analytics adds the amount again. Use an inbox/processed ID in the same transaction so revenue is updated **once per eventId**.

Java pseudocode:

~~~java
@Service
public class OrderPlacedProjectionHandler {
    private final ProcessedEventRepository inbox;
    private final RevenueProjectionRepository projections;

    public OrderPlacedProjectionHandler(
            ProcessedEventRepository inbox,
            RevenueProjectionRepository projections) {
        this.inbox = inbox;
        this.projections = projections;
    }

    @Transactional
    public void handle(OrderPlaced event) {
        boolean firstProcessing = inbox.tryInsertUnique(
            "analytics-order-projection", event.eventId());

        if (!firstProcessing) {
            return; // This event has already affected the projection.
        }

        projections.addRevenue(
            event.occurredAt(),
            event.currency(),
            event.totalMinor()
        );
    }
}
~~~

This code illustrates the interface and transaction, not a complete project. In production, ensure `tryInsertUnique` has a real unique constraint, the transaction is not split, the handler does not ACK the broker before commit, and monetary addition follows business rules.

For upsert-style read models, `aggregateVersion` can also be used to discard stale updates, but **a version check does not by itself replace event deduplication** when an event produces cumulative side effects or dispatches tasks.

## 15. External Side Effects Require Separate Strategies

A consumer might call:

- A payment gateway to charge/refund.
- An email/SMS provider to send notifications.
- A shipping provider to create a waybill.
- An external ERP to issue an invoice.

These systems **do not participate in the inbox table's local transaction**. A tricky situation:

~~~text
Notifications:
  1. Call email provider
  2. Provider accepts and sends email
  3. Notifications crashes before writing SENT
  4. Retry -> may send email again
~~~

An inbox alone does not prove an email is sent only once. You must check whether the provider supports an **idempotency key**, define a stable business operation ID, store `PENDING/SENT/UNKNOWN` states, and reconcile when the outcome is unknown. For emails without end-to-end idempotency, you may accept controlled duplicate risk or design a notification policy that avoids unconditional resends.

Especially with payments, when a gateway times out after capturing funds, **do not create a new capture attempt with a different operation key** before checking the outcome of the old key. You need a payment operation record, a unique constraint, gateway idempotency when supported, webhook/sync reconciliation, and `UNKNOWN/PENDING` states.

### Combining Outbox and Inbox

~~~text
Ordering DB:
  Order + outbox(OrderPlaced) in one transaction
         |
         v
      Broker
         |
         v
Analytics DB:
  inbox(eventId) + projection update in one transaction
         |
         v
  ACK/offset after commit
~~~

This is a pragmatic model that helps the system withstand disconnects and redelivery. Subsequent steps such as Payments or Shipment still require their own sagas, idempotency, and business compensation.

## 16. Preserving Order When an Aggregate Emits Multiple Events

For example, Ordering emits:

~~~text
OrderPlaced(orderId=1001, version=1)
OrderConfirmed(orderId=1001, version=2)
OrderCancelled(orderId=1001, version=3)
~~~

If a multi-threaded publisher fetches outbox records by creation time and publishes without coordination, event v3 can arrive at the consumer before v2. If the consumer applies blindly, the state can regress from `CANCELLED` back to `CONFIRMED`.

Design:

1. Record `aggregateVersion`/sequence in the transaction that updates the aggregate.
2. Key by `aggregateId` to route events of the same aggregate to the same partition if the broker supports it and ordering is required.
3. Define the owner of ordering: commit order, publish order, or apply order?
4. With multi-worker polling, restrict concurrent claiming of events belonging to the same aggregate when publish ordering must be preserved.
5. Consumers check version, ignoring older events or waiting/fetching from source on gaps according to the state machine.
6. Do not assume a multi-partition topic has **global ordering**.
7. If increasing partition counts or changing the partitioner, evaluate the impact on key mapping and ordering.
8. When replaying the outbox, ensure version rules remain enforced.

A single `occurredAt` timestamp is insufficient as a total order across machines. A sequence/version scoped to an aggregate is more reliable when updated atomically.

## 17. Distinguishing Event Intent from Workflow Completion

In an event-driven workflow, `OrderPlaced` usually only means an Order was recorded. Subsequent steps require:

~~~text
OrderPlaced
   |
   v
OrderSaga sends ReserveStock
   |
   +--> StockReserved
   |        |
   |        v
   |   AuthorizePayment
   |        |
   |        +--> PaymentAuthorized -> ConfirmOrder
   |        +--> PaymentDeclined -> ReleaseReservation, CancelOrder
   |
   +--> ReservationRejected -> CancelOrder
~~~

The outbox ensures committed facts can be propagated; it **does not guarantee downstream steps will succeed**. Insufficient stock, gateway errors, or mid-flow customer cancellations remain business outcomes requiring a state machine, timeouts, and compensation.

Distinguish between:

- Event written to outbox.
- Event received by broker.
- Downstream command received.
- Downstream command executed successfully.
- Workflow reached a terminal state per business invariants.

Conflating them into a single `SUCCESS` flag causes inaccurate reporting, misleading UIs, and hard-to-recover failures.

## 18. Bounding Latency and Protecting Against Backlog

When the broker is down for 30 minutes, Ordering can still record Orders and outbox rows if the database is up. This helps durability, but backlog grows. No system has infinite storage.

Define:

- Maximum records/GB the outbox can hold?
- Additional write load on the database when each business transaction adds an event record?
- How long does the worker/connector need to catch up after an outage?
- If the outbox hits a safety threshold, will the service shed load, reject commands, or keep writing?
- When the broker recovers, will replaying many events overload consumers and downstream databases?
- Which events have processing deadlines? Does a late event still make sense?
- How long are published outbox records retained for audit/recovery?
- Are backup/restore and reconciliation in place if outbox data is lost?

A design with infinite retries and no alerts, quotas, or runbook will turn a minor broker incident into a database capacity crisis.

### Key Metrics

| Metric | Meaning |
| --- | --- |
| outbox_pending_count | Number of events not yet confirmed published |
| outbox_oldest_pending_age | How long the oldest event has been waiting |
| outbox_publish_rate | Rate at which the publisher is sending |
| outbox_publish_errors | Routing/serialization/auth/broker errors |
| publisher_retry_count | How many times sends had to be retried |
| lease_expired_count | Workers dying or slowing down while holding claims |
| broker_ack_latency | Time publisher waits for confirmation |
| consumer_lag | How far behind the consumer is from the broker |
| consumer_duplicate_skipped | How many duplicate messages were identified |
| dlq_count/age | Unprocessable messages currently waiting |
| event_propagation_p95/p99 | From owner commit to consumer projection |
| saga_stuck_count | Business workflows stuck |
| reconciliation_mismatch | Discrepancy between owner and replicas |

Set alerts based on **waiting event age** and SLOs, not only record count. Ten thousand events waiting a few seconds in a high-throughput system might be normal; a single payment event waiting an hour is critical.

## 19. Retry Policy and Dead-Lettering for the Publisher

Not every error should be retried the same way.

| Error | Appropriate handling |
| --- | --- |
| Broker temporarily unreachable | Retry with exponential backoff/jitter |
| Broker overloaded/rate limited | Slow down, bounded retries, alert |
| Producer ACK timeout | Outcome unknown, retry with same eventId |
| Authorization denied | Stop hot-retrying, alert on config/ACL |
| Schema invalid | Quarantine record, fix mapping/schema |
| Payload too large | Triage and address payload design |
| Event deadline expired | Follow business policy, do not silently delete |
| Lease claim lost | Old worker must not continue finalizing an invalid claim |
| Record stuck past SLO | Escalate and follow runbook/replay |
| CDC connector lost WAL | Controlled recovery/re-snapshot required |

A publisher's dead-letter state should not mean "done." Records removed from the main flow need an owner, a safe inspection mechanism, and a replay path. An event might fail schema validation while the Order has already committed; dropping the event leaves downstream unaware. Recovery decisions must consider business impact.

## 20. Safe Outbox Table Cleanup

If a polling publisher marks rows `PUBLISHED`, keeping every record forever enlarges the table and degrades indexes/queries. Establish a policy:

- Only clean up records after reaching a confirmed publish milestone per contract.
- Retain long enough for investigation, duplicate/replay handling, and audit if needed.
- Clean up in batches/partitions to avoid large table locks.
- Ensure outbox retention aligns with log/recovery strategy.
- Do not clean up `PENDING` or `CLAIMED` rows that may still need retry simply because they are old.
- With CDC, do not delete/clean up outbox rows in a way that causes the connector to miss uncheckpointed changes.
- When restoring from backup, reconcile offsets/checkpoints to avoid gaps or uncontrolled replays.
- Monitor table size, index bloat, WAL/replication slots, and cleanup failures.

An event ACKed by the broker might expire from broker retention before an offline consumer catches up; that is a different failure/recovery scenario from dual-write and needs its own retention policy. Do not treat deleting an outbox record as proof that all consumers have finished.

## 21. Updating a Database and Calling a Synchronous API

Not all dual-writes are database + broker. Example:

~~~text
Order Service:
  1. COMMIT order
  2. HTTP POST /shipments to Shipping
~~~

If a crash occurs between the two steps, the shipment is not created. If an HTTP timeout happens after Shipping created the shipment, retrying may create duplicate shipments.

Handling approaches:

- In the Order transaction, write an **outbox command intent** to send `CreateShipment` with a stable operation key.
- A worker dispatches the command via broker or calls HTTP after reading the durable record.
- Shipping handles idempotently by `shipmentOperationId`/business key.
- OrderSaga tracks `ShipmentCreated`/`ShipmentRejected` or operation status.
- Reconcile when responses are unknown.

An **OrderPlaced** event and a **CreateShipment** command have different meanings. The outbox is a durability mechanism for dispatching; it does not replace deciding whether to publish a fact or send a command.

For external HTTP APIs, a workflow engine or job table can be used instead of a dedicated outbox event, provided **the intent is committed with the originating change** and the handler has retry/idempotency.

## 22. Saga and Transactional Outbox Solve Two Different Problems

**Outbox** solves the atomicity of **business state + message intent** within a single service.

**Saga/process manager** solves a business workflow spanning multiple services, potentially involving commands, result events, timeouts, compensation, and reconciliation.

~~~text
Ordering local transaction:
    Order PENDING + outbox(OrderPlaced)

Outbox publish:
    OrderPlaced -> Broker

OrderSaga:
    ReserveStock -> Inventory
    StockReserved -> OrderSaga
    CapturePayment -> Payments
    PaymentCaptured -> OrderSaga
    ConfirmOrder -> Ordering
~~~

If Inventory lacks stock, that is a business rejection; the broker and outbox may still have worked flawlessly. If Payments completes capture but a subsequent step fails, the saga needs compensation/reconciliation rather than simply "rolling back everything" like inside a single database.

Do not promote the outbox as a replacement for distributed workflow state. The two typically complement each other.

## 23. When to Use Distributed Transactions / XA / 2PC?

In theory, a transaction coordinator and resources supporting the 2-phase commit protocol can coordinate commits across multiple resources. However:

- Broker, database, client libraries, and transaction manager must **genuinely share support for the protocol**.
- Locks and prepared states can linger when the coordinator fails.
- Availability and performance can suffer from network partitions and recovery.
- Upgrades, operations, retries, and rollbacks are more complex.
- Not all brokers or managed services support XA in the desired way.
- Transactions spanning multiple bounded contexts can increase coupling and scaling risk.

When the platform provides a suitable transaction coordinator, 2PC can be an option within a narrow scope; it should not be declared universally wrong. However, with microservices and common message brokers, **local transaction + outbox + idempotent consumer** is usually easier to operate and more fault-tolerant.

A Kafka transactional producer has its own guarantee scope and does not automatically turn a PostgreSQL transaction into an XA participant. If a team relies on a framework transaction feature, they must specifically test crashes between commit steps to know what is actually guaranteed.

## 24. Choosing Polling, CDC, or Broker Transactions

Decision table:

| Condition | Approach to consider |
| --- | --- |
| A service has a relational database and needs reliable event emission | Transactional outbox |
| Low event volume, team wants simple deployment | Outbox + polling worker |
| Infrastructure already has CDC, many services, high throughput | Outbox + log-based CDC |
| Broker has internal transactions across topics/offsets | Use within broker scope if appropriate; still verify DB boundary |
| Multi-service workflow and compensation | Saga + outbox/inbox |
| External API with idempotency key | Durable job/outbox + stable key + reconciliation |
| Non-critical event where loss is acceptable | Intentional best-effort publish may suffice |
| Source database does not allow transactions writing alongside an outbox | Evaluate redesign, change stream/CDC, command journal, or other durable mechanism |

**Do not choose a solution solely by technology name.** Draw the commit milestones and identify failure windows, replay capability, ordering to protect, and recovery cost.

## 25. Contracts and Metadata for Events

An outbox event needs enough information so the publisher does not have to guess:

~~~json
{
  "eventId": "60d18c9a-944a-4e37-a73f-0e390c3bf2f8",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "ord-1001",
  "aggregateVersion": 1,
  "occurredAt": "2026-11-11T09:21:15Z",
  "correlationId": "checkout-888",
  "causationId": "cmd-place-1001",
  "payload": {
    "orderId": "ord-1001",
    "customerId": "cust-71",
    "totalMinor": 159900,
    "currency": "VND"
  }
}
~~~

- **eventId** is stable across retries and serves as the message deduplication key.
- **eventType** describes a fact, not just a DB table update.
- **schemaVersion** supports old/new consumers during rolling deployments.
- **aggregateVersion** supports ordering within an Order.
- **occurredAt** is recorded by the owner when the fact commits, not when the worker publishes.
- **correlationId** links a workflow; **causationId** indicates the immediate triggering action.
- **payload** describes the fact with necessary data without exposing sensitive information.

Multiple consumer versions may coexist; schema compatibility must be checked so events are not lost during producer upgrades. Changing a field from integer to string, changing the meaning of `PAID`, or removing a required field is a contract-breaking change even if outbox publishing succeeds.

## 26. Duplicates, Losses, and Out-of-Order: Clear Classification

| Symptom | Possible source | Protection mechanism |
| --- | --- | --- |
| Order exists but no event | DB committed then app crashed before publish | Atomic Order+outbox |
| Event exists but Order does not | Published before commit/rollback | Only publish committed intents |
| Same eventId appears twice | Publisher retried after lost ACK | Consumer inbox/idempotency |
| Two eventIds for one checkout | HTTP command retry created two operations | Command idempotency/business key |
| Consumer updates twice after redelivery | Committed DB then crashed before ACK | Inbox in same local transaction |
| Event v3 arrives before v2 | Publish/partition/concurrency | Aggregate sequence, consumer state guard |
| Event dropped past retention | Consumer offline long, broker log expired | Recovery/backfill, retention policy |
| Event schema fails continuously | Producer/consumer contract break | Registry/contract tests, DLQ, replay |
| Publish succeeds but workflow incomplete | Downstream business rejection/timeout | Saga, operation state |
| Email/charge repeated | External side effect outside transaction | Operation ID, provider idempotency, reconciliation |

Do not lump every symptom into "Kafka lost an event"; it could be an outbox gap, publisher delay, consumer lag, or faulty state machine. Each layer has its own metrics and ownership boundary.

## 27. Java/Spring: Illustrative Polling Worker

A publisher might look like this:

~~~java
@Component
public class OutboxPublisher {
    private final OutboxStore store;
    private final BrokerPublisher broker;

    public OutboxPublisher(OutboxStore store, BrokerPublisher broker) {
        this.store = store;
        this.broker = broker;
    }

    @Scheduled(fixedDelayString = "\${outbox.poll.delay-ms:500}")
    public void publishBatch() {
        // claimBatch executes a short DB transaction.
        // Each record has a lease token and an idempotent event ID.
        List<ClaimedOutboxEvent> claimed = store.claimBatch(100);

        for (ClaimedOutboxEvent event : claimed) {
            try {
                // Wait for broker ACK outcome, with an appropriate timeout.
                broker.publishAndConfirm(
                    event.destination(),
                    event.aggregateId(),
                    event.eventId(),
                    event.payload());

                // Mark only if lease token/version is still valid.
                store.markPublished(event.eventId(), event.claimToken());
            } catch (Exception ex) {
                store.scheduleRetry(
                    event.eventId(),
                    event.claimToken(),
                    ex.getClass().getSimpleName());
            }
        }
    }
}
~~~

This is Java/Spring pseudocode with project-supplied interfaces. This worker cannot run standalone without broker configuration, transaction/lease implementation, retry policy, and dependencies. Key points:

- `claimBatch` opens a short transaction and commits, avoiding holding DB locks while waiting for the broker.
- Workers need a path to reclaim expired leases so records do not get stuck if an instance dies.
- `BrokerPublisher` must await the appropriate publish confirmation level; `client.send` returning does not guarantee the broker received it.
- If the broker received the message but the ACK was lost, `scheduleRetry` causes the event to reappear. Consumers must deduplicate.
- `markPublished` and `scheduleRetry` must compare `claimToken` to prevent an old worker from overwriting a newer worker's state.
- When both the broker and database fail, the worker must not silently delete events; monitor and recover when systems become available.
- For oversized messages or many failed attempts, maintain policies for quarantine, alerting, and manual replay.
- Do not rely on `@Scheduled` to imply total ordering when running multiple replicas; key/sequence and concurrency design are required.

With Spring Kafka, a `KafkaTemplate` can be used inside `BrokerPublisher`. Configure producer serializer, ACK policy, retries, and idempotence as appropriate; do not treat broker settings as a substitute for an application-level event ID.

## 28. Recoverable SQL Claim/Lease Example

Workers must treat expired `CLAIMED` records as eligible for reclamation, such as with this query rule:

~~~sql
SELECT event_id
FROM outbox_events
WHERE
  (status = 'PENDING' AND next_attempt_at <= now())
  OR
  (status = 'CLAIMED' AND claim_until < now())
ORDER BY occurred_at, event_id
FOR UPDATE SKIP LOCKED
LIMIT 100;
~~~

A claim transaction must update selected records to `CLAIMED` with a new lease token. Avoid two workers reading the same record without atomic locking/claiming.

When finalizing:

~~~sql
UPDATE outbox_events
SET status = 'PUBLISHED',
    published_at = now(),
    claimed_by = NULL,
    claim_until = NULL
WHERE event_id = :event_id
  AND claimed_by = :worker_id
  AND claim_until >= now()
  AND status = 'CLAIMED';
~~~

This is a schematic example, not a complete fencing solution: worker IDs can be reused and the time check relies on the DB clock. Production systems should use a **monotonically increasing claim token/version or unique UUID per claim**, atomically comparing the token before finalizing. If the `UPDATE` returns 0 rows, the worker must treat itself as no longer authorized to finalize, rather than assuming the message is done.

Because a publisher may finish publishing and lose its lease while waiting for an ACK, another worker may resend; this is an acceptable duplicate window, so an idempotent consumer remains a core requirement.

## 29. CDC with Debezium: High-Level Flow

A common CDC solution uses PostgreSQL logical decoding and Debezium to read outbox changes:

~~~text
Business transaction: Orders + outbox_events COMMIT
             |
             v
        PostgreSQL WAL
             |
             v
      Debezium connector
             |
             v
      Outbox event routing
             |
             v
          Kafka
             |
             v
        Consumer groups
~~~

Design steps:

1. Enable necessary database replication/logging per infrastructure policy.
2. Give the outbox a stable schema with `eventId`, aggregate key, event type, and payload.
3. Restrict the connector to read only authorized tables/outboxes.
4. Routing transforms determine the appropriate topic and key.
5. Store checkpoints/offsets recoverably.
6. Monitor connector status, restarts, WAL backlog, replication slots, and broker publishes.
7. Test failures: connector restart after commit, broker outage, schema evolution, replay.
8. Verify consumers remain idempotent when messages are replayed.

A **connector in RUNNING status does not suffice to prove there are no gaps**. You need propagation time metrics, event volume checks, and reconciliation against the source, especially after backup/restore, database migrations, or replication slot adjustments.

Pay special attention to PostgreSQL WAL retention when a CDC consumer lags for a long time; slots can retain WAL and fill disks. This is a different operational failure mode from polling outboxes.

## 30. Ensuring Contract Compatibility for Late-Published Events

Suppose an event is written to the outbox with `schemaVersion=1` on Monday. The broker goes down, and the publisher only publishes it on Wednesday, by which time consumers have upgraded to version 2.

If consumer v2 only reads event v2, the old message fails even though outbox persistence and publishing were both correct. Reliable event transmission design must also cover:

- New consumers able to read old schemas within the retention/recovery window.
- Producers not changing the meaning of already-published `eventType` values.
- Event payloads snapshotted at the original transaction and not arbitrarily serialized from newer state.
- Not deleting old schemas/versions until related backlogs and DLQs are drained.
- Events carrying timestamps so consumers can decide if late processing is still valid.
- When events require sequencing, having `aggregateVersion` and stale-event handling.
- Contract tests in CI covering producer/consumer version combinations that may coexist during replays.

For example, `StockReserved` occurred yesterday, but today the reservation was released. If yesterday's `StockReserved` arrives late, the consumer cannot blindly set the latest state to `RESERVED`; it must evaluate version/state transitions.

## 31. Do Not Confuse Delivery Success with Business Outcome

An `OrderPlaced` event may have reached the Payments consumer, yet Payment is declined due to an invalid card. This is **not a message delivery failure**. Operators need visibility into:

| State | What the system should show |
| --- | --- |
| Order + outbox committed | Order recorded |
| Event not yet published | Waiting for event delivery |
| Event published | Broker received the event |
| Command ReserveStock accepted | Stock reservation in progress |
| StockReserved | Stock reserved per Inventory owner |
| ReservationRejected | Cannot reserve stock for business reasons |
| PaymentAuthorized | Payment authorized per contract |
| PaymentCaptured | Funds captured per owner |
| OrderConfirmed | Ordering confirms business conditions completed |

Do not use a single `SENT` status to describe the states above. "Event sent" and "order fulfilled" are two distinct facts.

## 32. Testing Crashes and Failure Windows

Running only the happy path is insufficient. Test killing processes, slowing the broker, and causing timeouts at each boundary:

| Test scenario | Expected outcome |
| --- | --- |
| Outbox insert fails before DB commit | Order also rolls back |
| Order insert fails | No outbox event created |
| Process killed right after COMMIT | Event remains in outbox and is published after restart |
| Broker unavailable for 10 minutes | Pending grows, no events lost, catches up after recovery |
| Publisher gets ACK timeout but broker stored it | May publish duplicate; consumer applies business effect once |
| Publisher killed after ACK before marking PUBLISHED | Retry preserves eventId and does not multiply side effects |
| Worker claims then dies | Lease expires, another worker reclaims |
| Two workers claim simultaneously | Each record claimed per policy, no lost updates |
| Consumer commits DB then dies before offset commit | Redelivery does not add revenue twice |
| Invalid message schema | Quarantined/DLQed, no infinite retries |
| Event version 3 arrives before version 2 | Consumer handles gap/stale per state policy |
| HTTP CreateOrder retried with same key | Does not create two Orders/OrderPlaced events |
| Payment gateway times out after capture | Does not initiate uncontrolled new captures |
| CDC connector restarts after uncertain checkpoint | No lost events, duplicates possible and consumer deduplicates |
| Outbox grows too large | System applies backpressure/alerts, does not silently run out of disk |
| Consumer offline past retention | Recovery/backfill exists or blocker is clearly surfaced |

Tests should assert **both database state and the list of logical events and side effects**, not just an HTTP 200 status.

### Testing Technique Suggestions

- Use Testcontainers or a real integration environment with database and broker.
- Place fault injection hooks after commit/publish/ACK points in test environments.
- Record `eventId` and `operationId` to reconcile before/after crashes.
- Write retry and concurrent publisher tests to catch races.
- Use a simulated clock/lease or time-controllable environment.
- Test DLQ/replay and old schemas while newer consumers run.
- Monitor p95/p99 propagation and outbox pending counts after failures.
- Verify no code path publishes before transaction commit.

## 33. Tracing an Event from Source to Destination

A structured trace/log:

~~~text
correlationId = checkout-888
commandId     = cmd-place-1001
orderId       = ord-1001
eventId       = evt-order-1001-v1

Ordering:
  transaction COMMIT, outbox persisted

Outbox Publisher:
  record claimed, attempt=1
  publish broker topic=order-events
  broker ACK offset=144
  outbox marked PUBLISHED

Analytics:
  eventId received
  inbox inserted
  projection committed
  consumer offset committed

Notifications:
  eventId received
  email operation created
  provider status PENDING
~~~

Combine metrics and tracing; do not log raw payloads containing card numbers, tokens, passwords, or unnecessary personal data. `correlationId` links the journey; `causationId` explains which event/command caused the current event.

Maintain an investigation path: **Business state at owner -> outbox row -> broker record/offset -> consumer inbox -> projection/workflow state**. If an event is in the DB but not in the broker, investigate the publisher; if it is in the broker but not in the projection, investigate the consumer, DLQ, or transaction.

## 34. Recovering When Data Has Already Drifted

For bugs predating outbox adoption or severe operational incidents, an Order may be committed **without an outbox row**. The outbox publisher itself cannot regenerate an event it was never asked to record.

Reconciliation is needed:

1. Identify the scope of business records and versions needing events.
2. Cross-check logs/transaction records/outbox/event store to find gaps.
3. Choose a fix: generate a recovery integration event, backfill read models, or call a sync API provided by the owner.
4. Keep `eventId`/operation identity consistent and record recovery actions.
5. Determine semantics of the recovered event: replay an old fact or emit a current snapshot?
6. Ensure consumers can re-receive it without multiplying side effects.
7. Run a canary/limited replay before emitting in full.
8. Monitor lag, DLQ, and state after recovery.
9. Document the incident timeline and root cause to prevent recurrence.

Do not blindly re-emit all historical `OrderPlaced` events onto a production topic without checking whether Notifications would send fresh emails to all customers or Payments would charge again. Replays must scope consumers, side effects, and versions.

## 35. Common Architectural Mistakes

**Mistake 1 — Calling publisher inside `@Transactional` and believing everything is atomic.** Database and broker are two resources; standard annotations do not commit them atomically.

**Mistake 2 — Publishing before DB commit.** Consumers can see facts that never happened after a rollback.

**Mistake 3 — Using only `@TransactionalEventListener(AFTER_COMMIT)`.** Prevents publishing before commit, but does not survive a process crash after commit.

**Mistake 4 — Using an outbox, but having the event payload read the latest state hours later.** The event no longer represents a snapshot of the original fact.

**Mistake 5 — Generating a random `eventId` on each retry.** Consumers cannot deduplicate the previously sent logical event.

**Mistake 6 — ACKing the consumer before committing the projection.** A crash loses unapplied progress.

**Mistake 7 — Committing the inbox before the business side effect.** On crash, the event is treated as processed even though the effect never happened.

**Mistake 8 — Believing broker exactly-once extends to a payment gateway.** Broker guarantees have bounded scopes; external APIs need idempotency/reconciliation.

**Mistake 9 — Claiming outbox rows without lease recovery.** Dead workers leave rows `CLAIMED` forever.

**Mistake 10 — Cleaning up `PENDING` outbox rows because they are old.** Loses messages for committed transactions.

**Mistake 11 — Not monitoring pending event age.** The outbox accumulates for days while the application still returns HTTP 201 normally.

**Mistake 12 — Deleting schema v1 while v1 outbox rows still exist.** New consumers cannot process late-published events.

**Mistake 13 — Guaranteeing publish only, without handling redelivery.** Analytics adds revenue or Notifications sends emails twice.

**Mistake 14 — Publishing commands and events with the same name.** Consumers cannot tell an action request from a committed fact, leading to duplicate side effects.

**Mistake 15 — Running integration tests only when all services are at the latest version.** Fails to catch old events/schemas sitting in the outbox or broker.

**Mistake 16 — Treating outbox as solving the entire saga.** A declined payment step still requires compensation/timeouts and explicit business state.

**Mistake 17 — Choosing global ordering for all events.** Creates unnecessary bottlenecks; scope ordering per aggregate or workflow where sufficient.

**Mistake 18 — Retrying infinitely without load limits.** When the broker returns, a publish wave can overwhelm consumers and downstream DBs.

## 36. Practice Exercise: OrderPlaced Never Lost, Never Double-Counting Revenue

Context:

- Ordering writes Order and needs to emit `OrderPlaced`.
- Analytics increments revenue per order.
- Notifications creates a confirmation email request.
- The broker can disconnect for 5 minutes.
- Producer or consumer can be killed at any point.
- Orders must not be saved while losing the event; revenue must not be added twice.
- Duplicate emails must be minimized; whether the downstream provider supports idempotency is uncertain.

### Design Requirements

1. Draw failure windows when DB commits before publish and when publish happens before DB commit.
2. Design an outbox table with `eventId`, `aggregateId`/version, `eventType`, `schemaVersion`, `payload`, and publish state.
3. Write the local transaction creating Order and outbox atomically.
4. Choose polling or CDC, explaining why.
5. Describe publisher retries on ACK timeout and on crash after broker ACK.
6. Build inbox/idempotency for Analytics.
7. Design the Notification operation key and how to handle gateway timeouts.
8. Propose a way to preserve `OrderPlaced`/`OrderCancelled` ordering.
9. Choose alerting metrics when backlog exceeds SLO.
10. Create fault injection scenarios at DB commit, broker ACK, and consumer commit points.
11. Design recovery if old events are no longer within broker retention.
12. Distinguish "Order created" from "paid/email sent" in the UI.

### A Reference Solution

~~~text
PlaceOrder HTTP
  -> validate + command idempotency
  -> local transaction:
       insert Order
       insert Outbox(OrderPlaced, fixed eventId)
     commit
  -> return Order created, workflow PENDING

Outbox publisher
  -> claim/poll or CDC
  -> publish OrderPlaced
  -> on ambiguous ACK retry same eventId

Analytics consumer
  -> local transaction:
       insert processed(eventId) unique
       increment/update projection only on first insert
     commit
  -> ACK/commit offset

Notifications consumer
  -> local transaction:
       insert email_operation(orderId, type) unique
     commit
  -> durable worker sends to email provider with stable key if supported
  -> persist result/reconcile before retrying ambiguous effect
~~~

With this approach, a broker outage does not necessarily lose `OrderPlaced` because the outbox record remains durable. However, if the DB runs out of storage due to backlog, the application still needs backpressure/alerts. For email providers without idempotency support, state the guarantee limits clearly rather than promising duplicates can never happen.

## 37. Design and Release Checklist for Reliable Event Transmission

1. **Owner:** Which service owns the business state and fact event?
2. **Atomicity boundary:** Are data and outbox genuinely in the same DB transaction?
3. **Event identity:** Is `eventId` generated once and stable across retries?
4. **Command idempotency:** Can retried HTTP requests create multiple logical operations?
5. **Payload:** Is the event an accurate snapshot at commit time, rather than reading future data?
6. **Version:** Do schema/version/aggregate sequences have clear contracts?
7. **Publisher:** Polling or CDC? Who owns operations?
8. **Claim/recovery:** Can dead workers' items be reclaimed? Are leases/fencing safe?
9. **ACK policy:** Which broker confirmation is `PUBLISHED` marked upon?
10. **Ambiguous outcome:** If an ACK is lost, are duplicates tolerated and deduplicated?
11. **Consumer:** Are inbox/processed IDs in the same local transaction as the effect?
12. **External effects:** Do payment/email/shipping APIs have idempotency and reconciliation?
13. **Ordering:** Which aggregate needs ordering? How do keys/sequences protect it?
14. **Retention:** Do outbox/broker/DLQ provide enough recovery time?
15. **Error handling:** Are retry backoff, poison messages, and DLQ monitored?
16. **Backpressure:** Will a prolonged broker outage fill the database?
17. **Observability:** Do pending age, publish errors, consumer lag, and business completion have SLOs?
18. **Security:** Are ACLs, credentials, payload PII, and logs protected?
19. **Compatibility:** Can new consumers read older late-published events?
20. **Testing:** Are there crash/kill tests before and after commit/ACK points?
21. **Runbook:** Is there safe manual replay/reconciliation that does not multiply side effects?
22. **Business state:** Does the UI clearly state accepted, committed, pending downstream, and completed?
23. **Cleanup:** Is there a safe way to delete/archive outbox rows after confirmed milestones?
24. **Boundary:** Does the team distinguish local atomicity from end-to-end delivery and final business outcomes?

---

**Principle to remember:** Two operations—"writing to a database" and "sending a message" to two independent resources—**do not become atomic simply by being placed next to each other in code or sharing `@Transactional`**. Writing to the DB first risks losing events; sending first risks emitting phantom events. **Transactional outbox** puts business state and message intent into the same local commit to eliminate that gap; **publisher/CDC** delivers from durable state; **idempotent consumers/inbox** prevent doubling effects upon redelivery; **sagas/reconciliation** handle workflow coordination and external resources outside the database. Reliable design requires stating guarantee boundaries explicitly, testing real crashes, and measuring recovery time instead of making vague "exactly-once" claims.
