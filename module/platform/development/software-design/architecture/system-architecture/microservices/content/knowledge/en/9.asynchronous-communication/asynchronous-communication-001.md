# Roles of Queues, Topics, and Event Logs

> **Topic:** Software Design Architecture System Architecture Microservices  
> **Knowledge Branch:** Asynchronous Communication  
> **Scope:** Understand queues, topics (publish–subscribe channels), and event logs; choose the right model for jobs and business events; design consumers, retention, replay, error handling, and operations in distributed systems.

## 1. Why Are Three Ways of Organizing Messages Needed?

In a system with multiple modules or microservices, components do not always need to call each other directly and wait. When an order is confirmed, one component can send an email, one component updates search, and one component records analytics data. When a user uploads a video, the system can accept the request immediately and offload heavy processing to a worker. When the system recalculates a leaderboard, multiple consumers may need to read the same stream of data changes at different times.

These needs relate to three independent questions:

1. **Who needs to receive the message?** One worker executing a task, multiple systems interested in the same event, or multiple consumer groups reading a historical stream?
2. **How long does the message exist?** Only until completed and acknowledged, stored per subscription, or retained by time/size/policy?
3. **How do consumers track progress?** Pulling a message and acknowledging it, each subscription maintaining its own state, or storing an offset to be able to re-read part of the history?

A **queue** is usually suited for assigning work to one of several workers. A **topic** is suited for broadcasting a message to multiple independent recipient groups. An **event log/stream** is suited for storing a locally ordered sequence of records so consumers can manage their read position and replay data while it is still retained.

These three concepts do not necessarily correspond to three different technology products. A single broker can provide multiple models. For example, a topic in a streaming ecosystem may itself be a partitioned log; a subscription model in a publish–subscribe system may provision a logical queue per recipient. It is necessary to understand the **behavioral contract** rather than just looking at API names.

### Learning Objectives

- Explain the differences between a queue, a topic, and an event log in terms of delivery, acknowledgment, retention, and replay.
- Distinguish commands/jobs from domain events and integration events.
- Design asynchronous communication flows for background processing, fan-out, and building read models.
- Understand delivery semantics, idempotency, ordering, consumer groups, retries, and dead-letter queues.
- Know how to control backlog, throughput, latency, quotas, schemas, and data safety.
- Make decisions based on business needs instead of defaulting to one broker for everything.

## 2. Mental Model: Messages, Channels, and Recipients

An asynchronous communication system typically has:

- **Producer/publisher:** the party creating a command or publishing an event.
- **Message:** information payload along with an identifier, timestamp, partition key, and metadata.
- **Broker/transport:** the intermediary that receives, stores, routes, or allows re-reading messages.
- **Queue/topic/stream:** the way messages are grouped and distributed within the broker.
- **Consumer/worker:** the component that processes messages.
- **Ack/offset/checkpoint:** proof or position indicating how far a consumer has processed.
- **Dead-letter path:** the place holding failed messages that need investigation or recovery actions.
- **Ownership and contract:** who is responsible for data meaning, versioning, error handling, and retention lifetime.

A good design needs to define both **business meaning** and **transport semantics**. "Event published" does not prove "consumer completed the business action." "Empty queue" also does not prove all work succeeded; messages may have been acked by mistake, moved to a DLQ, or failed during processing.

### Three Quick Visualizations

~~~text
QUEUE — distributing work among workers in a logical group

 Producer ---> [ Queue: GenerateReport ] ---> Worker A
                                      \-----> Worker B
                                      \-----> Worker C
 Each job is typically handled by one worker in the group
 at a time; failures/timeouts can trigger redelivery.

TOPIC — one event for multiple interested groups

 Publisher ---> [ Topic: OrderPlaced ] ---+--> Subscription Email
                                         +--> Subscription Search
                                         +--> Subscription Analytics

LOG — records persist by position in a sequence

 Producer ---> [ Partition 0: e0 e1 e2 e3 e4 ... ]
                           |         |
                        Group A    Group B
                       offset=3   offset=1
 Groups can move at different speeds and re-read
 records while the retention policy still allows.
~~~

The diagram is meant to illustrate logical models. An actual broker may combine queues, subscriptions, partitions, and logs at different layers.

## 3. Queues: Assigning Work for Processing

### 3.1. The Problem Queues Solve

An API receives a request to generate a 50,000-page report. Running it inline inside the HTTP request could cause request timeouts and exhaust resources. Instead, the API creates a job record, sends a task to a queue, and returns a tracking ID; workers pick up the task when they have capacity to process it.

This is the **work queue/competing consumers** pattern:

~~~text
User --> Report API --> Job Store --> Queue
                                       |
                    +------------------+------------------+
                    v                  v                  v
                 Worker 1           Worker 2           Worker 3
                    \                  |                  /
                     +-------> Result Store <------------+
                                   |
                              Status API
~~~

Workers all process the same kind of work. The usual goal is for **each job to achieve its business outcome exactly once**, even though a message may be redelivered or a task may have multiple attempts.

### 3.2. Semantics to Define

- **Enqueue:** the producer sends a processing request and needs to know when the request is durably stored.
- **Delivery/receive:** a worker receives processing rights or a copy of the message.
- **Visibility/lease:** while being processed, the message may be temporarily hidden from other workers; if the worker disconnects or exceeds the deadline, the message may reappear.
- **Ack:** the worker confirms it has processed up to a safe enough point; the broker can delete or mark the message as completed.
- **Nack/requeue:** the worker reports it could not process the message and returns it or routes it elsewhere.
- **Retry/DLQ:** strategy for handling transient errors, permanent errors, and repeatedly failing messages.

The key point is that **ack does not automatically mean business success**. If a worker acks before writing the result, a worker crash can cause the job to be lost. If a worker writes the result but crashes before acking, the message is redelivered; side effects must tolerate repeated processing.

### 3.3. When Is a Queue Appropriate?

- Generating thumbnails, encoding videos, building reports, importing files.
- Processing emails/SMS owned by a notification system.
- Calling partners with quotas/rate limits where concurrency must be capped.
- Running independent tasks that can be handled by any worker with sufficient permissions and capacity.
- Smoothing pressure on a slow downstream service by buffering tasks.

A queue is **not by default** a place to store long-term business event history. If another system needs to rebuild state from past events, you must check whether the broker supports retention/replay or add an event log.

### 3.4. Queues Do Not Guarantee Strict "Once"

Some brokers have FIFO modes or certain deduplication mechanisms, but in practical design you usually have to prepare for consumers receiving a message again after a timeout, reconnect, or failover. Saying "one job goes to one worker" describes **distribution at delivery time**, not a claim that there will only be one processing attempt across the entire lifecycle.

## 4. Topics: Distributing One Signal to Multiple Independent Groups

### 4.1. Publish–Subscribe and Fan-Out

After the Order context records **OrderPlaced**, multiple units need to react:

- Notifications sends an alert.
- Search updates the index.
- Analytics updates metrics.
- Loyalty checks the rewards program.
- Fraud Monitoring runs its own analysis if needed.

Ordering should not hard-code a direct loop calling all of these systems. It publishes a business event with a clear contract; each party creates a subscription if it actually needs it.

~~~text
                      +-----------------> Notifications
                      |
Ordering --> Topic: OrderPlaced ------------> Analytics
                      |
                      +-----------------> Search Projection
                      |
                      +-----------------> Loyalty
~~~

The central concept of a topic is **grouping by topic of interest**. A message can be delivered to **each independent subscription**, and each subscription can have multiple competing workers to handle its share of the work.

### 4.2. Consumers Are Independent at the Group Level, Not per Replica

If Analytics has three replicas sharing a single subscription/group, the goal is usually load sharing: one message is processed for the Analytics group by one replica according to the broker's mechanism. Meanwhile, Notifications, Search, and Analytics are **three different groups**, so each group receives a logical copy of the event.

Common misconception: creating three consumer replicas and expecting every replica to receive every event. Distinguish between:

- **Broadcast across groups:** each subscription/group has its own progress.
- **Load balancing within a group:** replicas share work, avoiding all of them executing the same side effect.
- **Multiple subscriber instances:** the exact mechanism depends on the broker, subscription type, and group configuration.

### 4.3. Topics Do Not Guarantee Retention

A topic can be:

- **Non-durable pub/sub:** subscribers only receive messages while connected or according to temporary buffering configuration.
- **Topic with durable subscriptions:** the broker retains messages for a subscriber until acked or expired.
- **Log/stream-backed topic:** records are kept according to retention, and consumers read by offset.

Therefore, the statement "using a topic means you can replay" is **not always true**. To replay, you must verify how long the broker stores data, whether seek/rewind is supported, access permissions, and completeness of historical data.

### 4.4. When Is a Topic Appropriate?

- A domain event needs multiple independent consumers.
- The producer does not need to know each specific subscriber.
- Consumers can be added/removed as the product evolves, as long as the contract is not broken.
- Deployment cadences need to be decoupled between publishers and subscribers.
- There are side effects outside the core transaction, such as analytics or notifications.

A topic does not mean **every minor event in code** is worth broadcasting system-wide. Published events should have business value, clear ownership, minimal exposure of internal structure, and support contract evolution.

## 5. Event Logs (Event Streams): History Readable by Position

### 5.1. Append-Only and Retention

An event log is an append-only sequence of records. Instead of deleting a message immediately after one consumer processes it, the broker usually retains records based on time, size, or compaction policies. Consumers track an **offset/sequence** to know how far they have read.

~~~text
Topic: orders.events

Partition 0  [offset 0][1][2][3][4][5]...
                 |           |
                 |           +--- Consumer A continues
                 +--------------- Consumer B re-reads from the beginning

Partition 1  [offset 0][1][2][3]...
Partition 2  [offset 0][1][2][3][4]...
~~~

A partitioned log typically guarantees ordering **within each partition**, with no simple global order across all partitions. A consumer group receives partition assignments; different groups read the same data source at their own pace.

### 5.2. Offset Is a Read Position, Not Proof of Business Completion

Consumer A reads the message at offset 120, updates the database, and then commits offset 121 to say "next time start at 121" (exact representation depends on client/broker). If it commits the offset before writing to the database, a crash can lose the update. If it writes to the database first and crashes before committing, the message is read again.

Therefore, when transforming data or building projections, consumers must handle duplicates safely. You can store the committed position alongside the result in a single transaction if a mechanism compatible with your storage and processing model is available. Otherwise, use idempotent upserts, a processed-event table, or entity versioning.

### 5.3. Replay and Rebuilding Projections

Suppose Search Projection had a logic bug and indexed data incorrectly. If the event history is still intact and contracts are compatible, the team can:

1. Create a new projection / new consumer group.
2. Re-read events from the required starting offset/timestamp.
3. Build read data into a new index.
4. Reconcile correctness, latency, and completeness.
5. Switch queries to the new index once requirements are met.

That is a major strength of a log. However, replay can re-trigger **side effects** if consumers do not separate responsibilities properly. A replay intended to rebuild a search index must not accidentally re-send emails, charge payments, or create shipping orders. Consumers with side effects need separate replay policies.

### 5.4. Log Does Not Mean Event Sourcing

- **Event log/stream:** infrastructure for storing and distributing event records.
- **Event sourcing:** a pattern where the state of an aggregate is reconstructed from event history as the primary source of truth.
- **CQRS:** separating the write/change model from the read model when useful.
- **Change Data Capture (CDC):** capturing changes from database logs/transactions for integration.
- **Audit log:** storing events for auditing, with specific requirements for immutability and retention.

A system can use a log as a transport channel while still storing normal business tables. You do not need event sourcing to have queues, topics, or replay. Conversely, an event-sourced system requires stricter commitments around event versioning, completeness, and long-term recoverability.

### 5.5. Retention and Log Compaction

Two common storage modes:

- **Time/size retention:** old records are deleted when they exceed a time limit or storage limit. Overly slow consumers may lose data they need to read.
- **Key-based compaction:** the broker tries to retain the latest record per key, useful for building current state or lookup tables. Depending on the mechanism, intermediate records are no longer complete; tombstones and retention windows must also be understood.

If the business requires every state transition for auditing, a compacted log may not suffice. If only the latest state per product SKU is needed, compaction can be useful. Retention must be chosen based on product needs, not arbitrary broker defaults.

## 6. Comparison Table: Queue, Topic, and Event Log

| Comparison Dimension | Work Queue | Publish–Subscribe Topic | Event Log/Stream |
| --- | --- | --- | --- |
| Primary question | Who executes the task? | Which groups need to know what happened? | Who needs to read history and from which position? |
| Logical distribution | One worker in a group processes one job per delivery | Each subscription/group gets a logical copy | Multiple groups have separate offsets; replicas split partitions |
| Data model | Task/command | Published event or message | Sequence of records with key, offset/sequence |
| After processing | Can be acked for broker to delete/hide task | Depends on subscription and broker | Usually kept according to retention |
| Progress tracking | Ack, visibility/lease, job state | Ack/subscription cursor | Offset/checkpoint per group |
| History replay | Usually limited; must be designed separately | Depends on retention and seek support | A primary goal while history is retained |
| Ordering | Depends on queue; FIFO modes may or may not exist | Depends on broker/subscription | Usually ordered per partition |
| Scaling | Add workers | Add workers per subscription | Add consumers within partition/assignment limits |
| Examples | Generate PDF, send email by task | OrderPlaced for multiple systems | CDC, projections, analytics, event history |
| Major risks | Duplicates, lost jobs on bad ack, backlog | Fan-out failures, contract coupling | Lag, replay side effects, retention, partition skew |

**Note:** this table presents **architectural patterns**, not an exclusive feature list of individual products. A Kafka topic is a partitioned log but can also be used for work distribution via a consumer group; a queue broker's exchange/topic can route messages to multiple queues; managed pub/sub services may offer retention and seek. Always inspect the APIs and specific guarantees of the chosen system.

## 7. Choosing the Right Message: Command, Job, Event, or Data Change

### 7.1. Commands and Tasks

A **Command** is a request for a subject to perform an action. Examples:

- GenerateMonthlyReport
- ReserveInventory
- SendWelcomeEmail

The recipient is responsible for accepting/rejecting and handling errors. When sent over a queue, you should know which subject is the owner, when it counts as completed, the idempotency key, deadline, and how results are reported. A command usually targets **one primary responsible capability**, even if multiple workers execute it.

### 7.2. Domain Events and Integration Events

A **Domain event** is a fact that happened inside a bounded context, e.g., PaymentCaptured, OrderCancelled. An **Integration event** is a contract published externally so other contexts learn about a meaningful change. Not every internal domain event needs to be published as an integration event.

Event names must have clear meaning:

- **OrderPlaced:** an order was placed as defined by Ordering.
- **PaymentCaptured:** Payments has confirmed recording a payment capture.
- **ShipmentDelivered:** Shipping confirms successful delivery per its rules.

Avoid overly vague names like DataChanged, UpdateStatus, or RowInserted, because consumers will have to guess the business meaning or couple directly to the producer's database structure.

### 7.3. Event-Carried State Transfer vs. Notification

Two payload styles:

1. **Event notification:** announces an important change and identifier; consumers call an API or read another source if they need more details.
2. **Event-carried state transfer:** includes necessary fields so consumers can update projections without calling back to the producer.

The first style reduces data leakage and payload contract size but can create many synchronous callbacks. The second supports more independent consumers but requires versioning, data boundaries, and consistency management. Do not publish an entire database row out of convenience. Select fields according to an agreed contract.

### 7.4. Envelope Example

~~~json
{
  "eventId": "evt-79c1",
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "aggregateId": "order-742",
  "tenantId": "tenant-17",
  "occurredAt": "2026-11-11T08:15:20Z",
  "publishedAt": "2026-11-11T08:15:22Z",
  "correlationId": "checkout-req-89",
  "payload": {
    "orderId": "order-742",
    "customerId": "customer-115",
    "currency": "VND",
    "totalAmount": "250000"
  }
}
~~~

This is an illustrative payload. In real designs, you need to specify currency/units and avoid precision errors, timestamp semantics, tenant ID trustworthiness, a schema registry if needed, retention, and data authorization. Event ID should remain stable across retries of the same event. Do not put unnecessary personally identifiable information in a topic with many subscribers.

## 8. End-to-End Example: Ordering System

Suppose an e-commerce platform has Ordering, Payments, Inventory, Notifications, and Analytics. When a customer places an order:

1. Ordering validates order acceptance rules and saves the order to the database.
2. Ordering publishes OrderPlaced via a reliable publishing mechanism.
3. A process manager or workflow owner issues commands requesting payment/stock reservation according to business policy.
4. Payments processes payment collection and publishes the confirmed result.
5. Inventory handles stock reservation and may return results asynchronously.
6. Notifications and Analytics react to appropriate events without blocking the critical path.

### 8.1. Separating Three Channels by Semantics

~~~text
                     [Ordering]
                        |
                Outbox OrderPlaced
                        |
                        v
              [orders.events TOPIC/LOG]
                   |             |
                   v             v
             [Analytics]     [Process Manager]
                                   |
                         Command: ReserveStock
                                   |
                                   v
                         [inventory.commands QUEUE]
                                   |
                         [Inventory workers]
                                   |
                           StockReserved
                                   |
                                   v
                      [inventory.events TOPIC/LOG]
                                   |
                           [Ordering projection]
~~~

This diagram is one option, not a payment/inventory order applicable to every business. Some businesses must reserve stock before capturing payment; some allow pending payments; some share a single module in a modular monolith. The communication model must follow agreed business rules.

### 8.2. Role of Each Channel

| Channel | Nature | Why It Is Used |
| --- | --- | --- |
| inventory.commands | Command queue | Distributes ReserveStock tasks to capable workers |
| orders.events | Order events topic/log | Lets multiple contexts learn about OrderPlaced or OrderCancelled |
| inventory.events | Inventory events topic/log | Lets interested parties update projections per contract |
| notification.jobs | Work queue | Buffers and rate-limits email/SMS sending to providers |
| analytics.events | Stream/log | Serves analytics consumers and rebuilds read models when needed |

You do not have to create every channel if a smaller system can do it more simply. Each queue/topic adds responsibilities for schemas, owners, retention, ACLs, monitoring, and cleanup.

### 8.3. Why Not Let Every System Call Ordering Directly?

If every consumer calls Ordering immediately upon receiving OrderPlaced to fetch data, during a major campaign Ordering could suffer a fan-out spike of requests. You can publish a payload with enough needed information or use a projection/read model. However, do not stuff sensitive attributes or the entire order into every event.

A practical criterion: **what data does a consumer need to make its own decision, and how stably can the producer commit to that contract?**

### 8.4. What Happens If Notifications Is Slow?

Ordering must still produce the order acceptance result according to its own rules. The notification queue can accumulate and process later. Notifications needs to monitor message age, bounded retries, and error reporting. If notification is a mandatory business commitment, Ordering or the owning workflow must track delivery status rather than treating a successful publish as sufficient.

### 8.5. What Happens If a Payment Event Arrives Twice?

The consumer updating order status or triggering shipping commands must use eventId/business identifiers to avoid duplicate execution. If a payment has multiple attempts, you must distinguish **a redelivered event** from **two genuinely distinct payment outcomes**. Idempotency does not mean ignoring every event with the same orderId.

## 9. Delivery Semantics: At-Least-Once, At-Most-Once, Exactly-Once

### 9.1. At-Most-Once

Messages can be lost if an error occurs; the broker does not try to redeliver or progress is acknowledged before processing. Suitable for unimportant signals or telemetry where loss is tolerable, but usually unsuitable for financial operations or mandatory state changes.

### 9.2. At-Least-Once

The broker/consumer attempts redelivery when no ack or checkpoint is seen. Messages may be processed multiple times. This is the common and practical model for tasks requiring reliability, when consumers are designed to be **idempotent**.

### 9.3. Exactly-Once and Its Scope of Commitment

Some systems provide transactional producers, deduplication, or exactly-once mechanisms within a **specific scope** (e.g., processing between streams within the same infrastructure). You must not infer that external APIs, emails, another database, or a payment gateway will automatically have an exactly-once business effect.

A consumer can successfully commit data and then lose connection before acking; the broker redelivers. For the system to be correct, side effects must be designed to be safe against duplicates, or use an idempotency protocol with external systems.

### 9.4. Idempotent Consumer Pattern

A common approach: within the same DB transaction, record the processed message and update business state. Use a unique key combining consumer logic + event ID.

~~~sql
BEGIN;

INSERT INTO processed_messages(consumer_name, event_id)
VALUES ('order_projection', 'evt-79c1')
ON CONFLICT DO NOTHING;

-- Only update projection if the INSERT actually created a new row.
-- Must check affected row count or use a conditional CTE.
UPDATE order_read_model
SET payment_status = 'CAPTURED'
WHERE order_id = 'order-742'
  AND payment_status <> 'CAPTURED';

COMMIT;
~~~

This pseudo-SQL illustrates the idea, not a complete production-ready transaction: the UPDATE must be tied to the INSERT result/event version and ordering rules. Business state must be persisted accurately before ack/offset commit. If side effects lie outside the DB, such as sending emails or calling a payment gateway, idempotency is needed at that boundary.

### 9.5. Identifiers and Idempotency Keys

- **eventId:** a single occurrence of a fact; stays the same across redeliveries.
- **commandId/requestId:** a single request for an action; may be resent by a client.
- **business key:** e.g., paymentId, shipmentId, orderId; used to identify side effects allowed once per business rules.
- **attemptId:** each worker processing attempt; may change even if the job/message does not.
- **correlationId:** links traces of steps within the same journey; do not use in place of eventId if one journey emits multiple events.

Choose keys based on business semantics; do not blindly use orderId to ignore all changes after the first order event.

## 10. Data Transactions and Publishing: Outbox, CDC, and Recovery

### 10.1. The Dual-Write Problem

~~~text
1. COMMIT order to database.
2. PUBLISH OrderPlaced to broker.
~~~

If step 1 succeeds but step 2 fails, other parties are not notified. If publishing before commit and the DB fails, consumers may observe an event for a fact that was never recorded.

### 10.2. Transactional Outbox

~~~text
Database transaction:
  INSERT orders(...)
  INSERT outbox(eventId, type, payload, ...)
COMMIT

Outbox relay:
  read unsent outbox rows
  publish messages
  mark or checkpoint as sent

Consumers:
  verify eventId, process idempotently
~~~

Outbox ensures publishable information is written in the same business transaction. However, the relay can resend after a crash; thus, outbox **does not replace idempotency** at the consumer. You need to monitor backlog, publish delay, poison events, and outbox cleanup policies.

### 10.3. CDC and Database Changes

CDC can read the transaction log and emit changes. It is useful for building projections or integration, but row-level changes do not automatically carry enough **business semantics**. A change in a status column might not tell whether the customer just canceled or the system auto-canceled due to expiration.

You can use CDC to forward outbox records instead of having the application poll. If using CDC directly on business tables, you must design ownership, schema evolution, deletions, snapshot handling, and mapping to appropriate event semantics.

### 10.4. Inbox and Processed-Message Store

The receiving side can maintain an inbox/processed-event table to prevent duplicate processing and control work. In some workflows, a **stateful inbox** is needed to accept events first and let internal workers process them at a steady pace. You must define when the broker is acked and what data is durably persisted.

## 11. Event Ordering and Partitioning

### 11.1. What Ordering Is Truly Needed?

For example, an order has events:

1. OrderPlaced
2. PaymentCaptured
3. OrderCancelled

If processed out of order, a projection might display an impossible state. Note, however, that these may be emitted from different bounded contexts and do not automatically share a global order. You must establish causality and state versioning rather than relying on "a smaller timestamp definitely arrives first."

In a partitioned log, ordering is usually guaranteed **within a partition**. One strategy is partitioning by orderId so related events for the same order from the **same source/valid partition scheme** are processed in order. If producers span multiple sources, you must manage versions and coordination contracts; sharing a key does not magically create causal order.

### 11.2. Choosing a Partition Key

| Candidate Key | When Useful | Risk |
| --- | --- | --- |
| orderId | Per-order ordering | An extremely hot order can cause a hotspot |
| customerId | Sequential processing per customer | Large customers create skew; reduces parallelism |
| tenantId | Isolation/ordering per tenant | Large tenants concentrate on one partition |
| random ID | Relatively even load distribution | Does not preserve per-entity ordering |
| composite key | Tied to a specific domain aggregate | Hard to change if the contract is unclear |

Choose the key based on the **unit needing ordering** and throughput limits. Too many partitions increase operational overhead; too few partitions limit parallel execution.

### 11.3. Rebalances, Late Messages, and Reprocessing

When a consumer group adds/removes replicas, partitions can change owners. Consumers need to manage checkpoints and graceful shutdowns. If an older event arrives after a newer event due to multiple sources or retries, projections can use versions, monotonic state transitions, event time, and late-event handling logic.

Do not rely solely on server timestamps to infer absolute ordering across machines when the business needs strong guarantees.

## 12. Retries, Dead-Letter Queues, and Poison Messages

### 12.1. Transient vs. Permanent Errors

- **Transient:** 503, timeouts, throttling, database under maintenance; usually retried with exponential backoff and jitter.
- **Invalid data:** missing required fields, malformed schema; usually not retried infinitely.
- **Business rule rejection:** e.g., expired coupon; may produce a rejected outcome instead of an infrastructure error.
- **Code bug/poison message:** same payload repeatedly throws exceptions; needs isolation so it does not block the whole channel.

### 12.2. Retries Must Not Cause Storms

If 10,000 workers all retry after 1 second when a provider recovers, downstream can crash again. Use backoff, jitter, concurrency caps, circuit breakers, and retry budgets. For messages needing ordering, moving a failed item to a retry lane can affect ordering; you must decide whether out-of-order is acceptable.

### 12.3. Dead-Letter Queue (DLQ)

A DLQ holds messages that exceeded attempts or cannot be processed for investigation. Record source, reason, timestamp, attempt count, correlation ID, and provide re-drive tooling.

~~~text
Main Queue/Subscription
        |
        v
    Consumer
      |   \
   success  transient failure
      |          |
      ack       retry/backoff
                 |
          exceeds allowed attempts
                 |
                 v
                DLQ --> Dashboard/Alert --> Investigate/Re-drive
~~~

A DLQ is **not a graveyard for events**. If no one owns it, business failures can stay hidden. Re-driving requires checking whether the work partially succeeded, was already compensated, or has expired; never blindly replay all old messages automatically.

### 12.4. Re-Drive and Side Effects

For email notifications, re-sending according to policy may be acceptable. For capturing payments, issuing refunds, or granting access permissions, re-drive must enforce strong deduplication, check current state, and require approval workflows when needed. Replaying into a new consumer must also have isolation so it does not unintentionally affect production.

## 13. Backpressure and Scaling Processing Capacity

Queues decouple producer and consumer pacing: during traffic spikes, work is queued instead of running with unbounded concurrency. But if producers enqueue faster than consumers complete over a sustained period, the backlog will keep growing.

### 13.1. Capacity Estimation

Suppose a job takes an average of 20 seconds on one worker, with 15 effective parallel workers:

- Theoretical capacity: 15/20 = 0.75 jobs/second, or about 45 jobs/minute.
- If arrival load stays at 60 jobs/minute, backlog grows by about 15 jobs/minute, before accounting for retries and overhead.
- With 900 waiting jobs, even taking 900/45 = 20 minutes shows the time required to clear that backlog at ideal average throughput; actual wait also depends on newly arriving jobs, job size variance, and queuing policy.

This is a simple quantitative example; production needs monitoring of processing-time distributions, contention, I/O, load variance, errors, and downstream limits.

### 13.2. Queue Depth vs. Queue Age

A queue with 100 small messages can clear faster than a queue with 10 messages where each job takes 2 hours. Measure simultaneously:

- Queue depth, oldest unprocessed message age.
- Time from publish to processing start.
- Processing duration, end-to-end completion, retry count.
- Consumer throughput, concurrency, CPU/memory, and downstream saturation.
- Number of messages in DLQ, stalled jobs, and per-tenant disparities.

For logs/streams, you typically measure **consumer lag** by offset or time behind the latest event. Record-count lag does not automatically equal actual wait time; observe throughput and consumption time as well.

### 13.3. Backpressure and Fairness

- Rate-limit incoming requests when overloaded and return appropriate wait/retry responses.
- Cap queued/running jobs per tenant and task type.
- Use priorities or separate queues for workloads with different SLAs.
- Use separate worker pools for CPU-heavy tasks and I/O tasks.
- Cap batch size, prefetch, concurrency, and appropriate timeouts.
- Do not let reporting jobs starve business consumers needing fast responses.

Autoscaling workers only helps if downstream can also handle the increased load. Doubling consumers when the database is already out of connections can make the whole system worse.

## 14. Consumer Groups and Horizontal Scaling

A log topic has six partitions and the Analytics group has three consumers; the broker typically assigns partitions so each consumer handles a subset of partitions. Adding a fourth consumer can increase parallelism if distribution and load allow; adding a seventh consumer in the same group usually does not increase the number of partitions read in parallel at that moment.

~~~text
log topic (6 partitions)
  P0 ----> Analytics consumer A
  P1 ----> Analytics consumer A
  P2 ----> Analytics consumer B
  P3 ----> Analytics consumer B
  P4 ----> Analytics consumer C
  P5 ----> Analytics consumer C

Independent Search group:
  P0..P5 ---> Search consumers with separate offsets
~~~

Assignment/rebalance details depend on the broker and client. Understand consumer locking/ordering mechanisms and the rule that one partition within a group has one primary active processing owner at a time. A traditional queue can spread load across many workers without fixed partitions; both approaches require measuring contention and actual throughput.

### When Should You Create a New Group?

- Need to build a new projection from the same source.
- Another consuming application has independent ownership/latency needs.
- Need safe experimental replay in an isolated environment.
- Changing consumer logic and needing to run in parallel for comparison.

Do not create a new group just to add replicas for the same side effect; if each replica uses a different group, every message can trigger duplicate side effects.

## 15. Contracts, Schema Evolution, and Reprocessability

### 15.1. Events Outlive Code Versions

A producer may deploy a new version while old messages remain in the queue/log and consumers run a different version. Contracts need rules:

- Stable semantic event names and explicit versions.
- Add optional fields with sensible defaults when maintaining compatibility.
- Never silently change the meaning of existing fields.
- Support versions still present within retention or migration windows.
- Consumers tolerate unknown fields if the format allows.
- Have a transition plan when breaking structural changes are unavoidable.

### 15.2. Event Change Example

Version 1:

~~~json
{
  "eventType": "OrderPlaced",
  "version": 1,
  "orderId": "o-1",
  "amount": "250000"
}
~~~

Version 2 might add currency to reduce ambiguity:

~~~json
{
  "eventType": "OrderPlaced",
  "version": 2,
  "orderId": "o-1",
  "amount": "250000",
  "currency": "VND"
}
~~~

If old consumers assumed amount was in a fixed default currency, this change may still require semantic compatibility rules. A new field is not automatically safe if it changes how amount, rounding, or precision are interpreted.

### 15.3. Schema Registry and Compatibility

When there are multiple producers/consumers, a registry or versioned contract store helps govern schemas and detect breaking changes. JSON Schema, Avro, or Protobuf can be used depending on infrastructure. However, a registry does not replace agreeing on business meaning: a valid string type can still carry a wrong enum or an event emitted at the wrong moment.

### 15.4. Replay Requires Compatible Data and Code

When re-reading logs spanning years, event versions may differ. Upcasters/migrations may be needed to translate old data into the current consumer model. You must also distinguish event-time from processing-time; re-running today does not change when a past event occurred.

History may be deleted by retention or collapsed by compaction to latest state. Do not promise "full system recovery from topics" if storage conditions do not guarantee it.

## 16. Security, Personal Data, and Access Control

A topic fanning out to multiple consumers spreads data wider than a direct API. A long-retained log can store sensitive information long after the source application has modified or deleted data.

Design for:

- **Producer/consumer ACLs:** who can publish, subscribe, create subscriptions, or replay history.
- **Encryption in transit and at rest:** TLS and encryption at rest appropriate to infrastructure.
- **Payload minimization:** include only necessary data, preferring IDs or approved public fields.
- **Tenant isolation:** scope messages and read permissions by tenant/trust boundary when needed.
- **Retention and deletion:** ensure retention policies, deletion rights, tombstones, or strategies for data deletion requests.
- **Secret management:** never put API tokens, passwords, or secret keys into payloads/logs.
- **Auditing:** record who created/viewed/replayed sensitive streams and who re-drove DLQs.
- **Schema and contract governance:** prevent consumers from depending on private producer fields.

You may need to split topics by data classification or bounded context. Never assume every team has permission to see all events just because they are published internally.

## 17. Observability and SLOs for Communication Paths

### 17.1. Producer Metrics

- Number of messages published successfully/failed, by type.
- Publish retry rate and publish latency.
- Outbox backlog / oldest outbox age.
- Number of schema-invalid or rejected events.
- Rate of committed business transactions whose events remain unpublished beyond threshold.

### 17.2. Consumer Metrics

- Received, processed, failed, retried, dead-lettered.
- Processing duration and end-to-end event latency.
- Consumer lag, queue age, and waiting message count.
- Duplicates detected; failed side effects.
- Partition skew, rebalance frequency, stalled consumers.
- Rate of events intentionally skipped due to unsupported versions.
- Projection correctness via periodic reconciliation.

### 17.3. Correlation ID Across Steps

~~~text
HTTP request: req-81
   |
   +--> business transaction order-742
   |       |
   |       +--> outbox eventId=evt-79c1
   |                 |
   |                 +--> broker topic orders.events
   |                            |
   |                            +--> Analytics consumer attempt-4
   |                            +--> Search consumer attempt-2
   |                            +--> Notification job send-99
~~~

Async trace paths can use correlation IDs, span links, or dedicated metadata instead of assuming a single HTTP span stays open until all consumers finish. Never log full payment payloads or personal data for debugging.

### 17.4. SLO Examples

Illustrative targets, to be adapted per business:

- 99.9% of outbox events delivered to the broker within 30 seconds.
- 99% of notification jobs completed within 2 minutes under normal provider health.
- Search projection lag under 15 seconds at normal load.
- No DLQ message uninvestigated for more than 1 hour without an assigned owner.

Producer SLOs and individual consumer SLOs differ. A successful producer publish does not prove search was updated or an email reached the recipient.

## 18. Choosing Technology: Focus on Semantics and Operations

Commonly mentioned technologies:

| Ecosystem / Example | Common Model | What to Investigate Before Choosing |
| --- | --- | --- |
| RabbitMQ and message queue brokers | Queues, exchange routing, competing consumers | Ack, DLQ, retry, ordering, durability, consumer flow control |
| Kafka and similar streaming platforms | Partitioned log topics, consumer groups, offsets | Retention, partitions, replay, compaction, lag, schemas |
| AWS SQS | Managed queue, standard/FIFO modes | Visibility timeout, duplicates, ordering scope, DLQ |
| AWS SNS and SQS | Pub–sub fan-out combined with queues | Subscriptions, filter policies, retries, error linking |
| Google Cloud Pub/Sub | Managed topics and subscriptions | Ack deadline, retention, ordering keys, configured replay/seek |
| NATS and companion streaming | Pub/sub, queue groups, and durable streams per config | Persistence, ack, replay, retention, consumer state |
| Database job table | Work queue right inside the application DB | Leases, concurrency, indexes, polling, recovery, and DB load |

This table introduces **model families**, not a claim that every version/configuration has identical features. When implementing, read the documentation for your exact version, test actual delivery/retention behavior, and verify SLAs and operational costs. A small system might use a simple job table; a system with large stream history requirements needs matching tooling and operations.

### Infrastructure Selection Questionnaire

1. Is the message for **assigning one task** or **publishing an event to multiple parties**?
2. Is replay needed? For how long and at what scale?
3. What are the throughput, fan-out, message size, and peak load?
4. Which entity requires ordering?
5. Are transactions/outbox/CDC used to prevent lost events?
6. Is there already a well-operated broker in the organization?
7. Who owns ACLs, quotas, backups, DR, upgrades, and cost?
8. How long can a consumer be down before messages expire out of retention?
9. Are DLQ, re-drive, and audit procedures clearly defined?
10. Can load tests and failure-injection tests be run before committing?

## 19. Common Design Mistakes

| Mistake | Consequence | Better Approach |
| --- | --- | --- |
| Using a queue for all events so only one consumer receives them | Other systems lack independent fan-out | Separate publish–subscribe contracts when multiple groups need the same event |
| Using a topic assuming every subscriber gets full history | New consumers may miss older events | Verify retention, durable subscriptions, and replay |
| Using a log assuming messages disappear when read | Misjudges storage cost and replay access | Understand offsets and retention policies |
| Giving each replica its own consumer group to scale | Every replica processes the same event, causing duplicate side effects | Share one group when load-sharing |
| Committing offsets/acking before writing results | Crashes lose business effects | Acknowledge only after durable checkpoints, with idempotency |
| Relying solely on FIFO to prevent duplicates | Redelivery can still happen | Enforce idempotency at commands/consumers and side effects |
| Using timestamps as absolute ordering across services | Races and state regression | Versioning, causal rules, and appropriate partition keys |
| Writing to DB and broker in two uncoordinated operations | Dual-write gap loses events | Appropriate transactional outbox/CDC |
| Retrying poison messages infinitely | Blocks queues and wastes resources | Error classification, backoff, owned DLQ |
| Using topics as public producer database tables | Schema coupling and data leaks | Business contracts, payload limits, ACLs |
| Running replay against consumers with real side effects | Resends emails, charges, or grants wrong permissions | Isolated replay and strong idempotency |
| Monitoring only broker up/down status | Misses lag and silent processing failures | End-to-end metrics and business reconciliation |
| Choosing a broker purely for popularity | Hard to operate, mismatched semantics | Compare against use cases and team capability |
| Splitting topics by DB table instead of domain | Meaningless events; consumers must guess | Start from bounded context behavior/contracts |
| No owner for events/topics | Schema changes break consumers with no accountability | Clear catalog, lifecycle, versioning, and ownership |

## 20. Exercise 1: Designing Channels for a Learning Platform

**Context:** An online learning platform has Enrollment, Certificates, Notifications, and Analytics capabilities. When a student enrolls in a course, the system records the enrollment, sends an email, and updates dashboards. Upon course completion, generating a PDF certificate takes 20–90 seconds; analytics reports may need rebuilding from history.

**Requirements:**

1. Identify the synchronous boundary Enrollment must complete before returning "Enrollment successful."
2. Propose a channel to publish EnrollmentCreated for Notifications and Analytics. Is this a command or an event?
3. Propose a queue for generating Certificate PDFs and how to distribute work across 10 workers.
4. Design certificate job states including QUEUED, RUNNING, SUCCEEDED, FAILED, and how results are retrieved.
5. If Notifications has a 30-minute outage, what must be retained and which dashboard should alert?
6. If Analytics needs 30-day replay, what conditions must retention and read permissions satisfy?
7. If Certificates receives a duplicate message after a timeout, how do you avoid issuing two certificates with different codes?
8. If a student's enrollment is canceled before certificate generation finishes, where should the workflow check business preconditions?

**One design direction:** Enrollment commits the enrollment and outbox event in the same DB transaction; the event is distributed to independent subscriptions. Certificates receives GenerateCertificate work via a queue, persists job status durably, and deduplicates using a student–course–issuance key per business rules. Analytics uses a log/stream with retention and reprocessing capability; replay neither sends emails nor re-issues certificates.

## 21. Exercise 2: Handling Out-of-Order, Duplicates, and Backlog

Suppose a consumer updates a read model from events for an account:

~~~text
AccountOpened   version=1
AddressUpdated  version=2
AddressUpdated  version=3
AccountClosed   version=4
~~~

At the consumer, due to redelivery or multiple threads, arrival order is: 1, 3, 2, 3, 4.

**Questions:**

1. Is idempotency by eventId alone enough to keep the latest address state?
2. What should the consumer do when event version 2 arrives after version 3?
3. If event version 2 is an independently meaningful event requiring audit, can it be dropped completely?
4. What does partitioning by accountId help with? What cases does it not solve?
5. If the stream retention expires before the consumer catches up, what recovery options are viable?
6. If backlog grows due to heavy CPU processing, how does adding partitions/workers help and what limits it?
7. If address-change events contain personal data, what policies must consumers and logs follow?

**Hint:** For a current-state projection, versions can prevent old events from overwriting newer data. However, for audits, business rules, or important side effects, older events may still need to be recorded/evaluated; do not simply drop every lower-version event. Replay capability is not infinite if retention is insufficient.

## 22. Practical Implementation Checklist

**Contract Definition**

- [ ] Distinguish commands/jobs, domain events, and integration events.
- [ ] Clear owner, name, and meaning for each message/topic/queue.
- [ ] Know which consumers/groups must receive messages and whether fan-out and replay are needed.
- [ ] Have schema versions, idempotency keys/eventIds, correlation IDs, and minimal payloads.
- [ ] Decided ordering keys, consistency, and when the business action counts as succeeded.

**Reliability Protection**

- [ ] Durable persistence and dual-write handling (outbox/CDC where appropriate).
- [ ] Consumers safely handle duplicates and crashes at commit/ack boundaries.
- [ ] Error-typed retry policies, backoff/jitter, and owned DLQs.
- [ ] Replay/re-drive runbooks; operations do not trigger unwanted side effects.
- [ ] Verify retention covers expected consumer downtime or rebuild duration.

**Operability**

- [ ] Measure queue age, lag, processing time, error rate, and DLQ.
- [ ] Bound throughput, concurrency, quotas, and prevent downstream overload.
- [ ] Plan scaling by workers or partitions matched to the workload.
- [ ] Enforce ACLs, retention, sensitive-data controls, and auditing.
- [ ] Test failures across producer, broker, consumer, ack, crash, duplicate, rebalance, and poison messages.
- [ ] Have on-call ownership and recovery procedures when events are delayed, lost, or corrupted.

## 23. Conclusion

**Queues** help distribute work and control load across workers. **Topics** enable one event to be consumed independently by multiple groups. **Event logs** store sequences of records and read positions so groups can progress at their own pace or replay retained history. They are complementary models; a single technology product can provide one or more of them.

Successful asynchronous communication design does not stop at creating queues or topics. What matters is accurately defining **who owns the truth, who is responsible for acting, and when completion is achieved**, then ensuring publishing/receiving, acks, retries, idempotency, retention, and observability align. When these conditions are clear, systems can reduce synchronous coupling, improve resilience, and scale without sacrificing business correctness.
