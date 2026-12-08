# Distinguishing Broker, Producer, Consumer, and Consumer Group

In microservices architecture, **asynchronous communication** allows a service to send a message and continue its work without waiting for the target service to finish immediately. To design this properly, four components must be distinguished:

- **Producer** is the party that creates and sends messages.
- **Broker** is the system that receives, stores, and routes or serves messages according to its protocol and configuration.
- **Consumer** is the party that receives, reads, and processes messages within the business scope it owns.
- **Consumer group** is a set of consumers coordinating to divide read/processing workload according to the messaging system's mechanism. In Apache Kafka, a group has a group ID and independent offset progress; in classic RabbitMQ queues, multiple workers on the same queue form a competing-consumers model similar in work-sharing purpose, though not the same mechanism.

The four roles answer four different questions: **Who publishes? Who transports and stores? Who executes? Which instances split the work?** You should not call every subscriber a "consumer group," nor assume the broker guarantees every business action happens only once.

This lesson applies to an e-commerce system comprising Ordering, Inventory, Payments, Notifications, and Analytics. The explanation distinguishes general principles from platform-specific behaviors of Kafka and RabbitMQ to avoid misapplying partitions, offsets, or ACKs across platforms.

## 1. High-Level Diagram

~~~text
         PRODUCER                            BROKER
+----------------------+     +------------------------------------+
| Ordering Service     |     | Topic / Exchange / Queue           |
| - commit Order       |---->| - receive and route messages       |
| - outbox publisher   |     | - store and distribute per config  |
+----------------------+     +------------------------------------+
                                             |
                          +------------------+-------------------+
                          |                  |                   |
                          v                  v                   v
                  Analytics group      Notify group        Audit group
                   +-----------+       +-----------+       +-----------+
                   | Worker A1 |       | Worker N1 |       | Worker U1 |
                   | Worker A2 |       | Worker N2 |       +-----------+
                   +-----------+       +-----------+
                   load sharing        load sharing
~~~

An OrderPlaced event can be received independently by each logical group: Analytics updates reports, Notifications creates email requests, and Audit stores history. Inside the Analytics group, workers can split partitions or messages; **not every worker needs to process every event**.

If multiple applications must all receive every event, you must create independent subscriptions/groups/queues appropriate to the broker. If you only want to increase processing capacity for one application, add consumer instances within the same work-sharing unit subject to platform limits.

## 2. Comparison Table of the Four Roles

| Role | Primary Function | What It Knows About | Responsibilities Not Belonging to It |
| --- | --- | --- | --- |
| Producer | Create messages, pick key/destination, publish, handle send results | Message contract and publish destination | Proving every subscriber finished processing |
| Broker | Receive, route, store, distribute or serve logs; manage transport | Topics, queues, partitions, subscribers/connections | Enforcing payment, inventory, or order invariants |
| Consumer | Deserialize, execute business logic, write data, confirm progress | Contracts, business keys, local transactions | Directly updating another service's data |
| Consumer group | Coordinate consumers to split work over a data source | Members, assignment/progress unit per platform | Making different applications all receive every message |

A single service can be both a consumer and a producer. For example, Inventory **consumes** the ReserveStock command, checks stock levels, and then **produces** a StockReserved event after the reservation transaction succeeds.

## 3. Producer: Who Creates and Emits Messages?

A producer can be an API handler, application service, worker, or a publisher reading a transactional outbox. Its core job is to publish the **right message, at the right time, from the authoritative source**.

For instance, Ordering owns Orders and therefore has authority to emit OrderPlaced. Analytics reads OrderPlaced to compute reports, but does not become the owner of the OrderPlaced event.

A producer must define:

1. **Semantics:** is this a command requesting work or an event confirming a fact that happened?
2. **Destination:** which topic, queue, or exchange/routing key?
3. **Key:** which orderId, customerId, or business ID needs partitioning/ordering guarantees?
4. **Schema:** message name, schemaVersion, required fields, currency units, timestamps, and semantics.
5. **Identity:** stable messageId/eventId/commandId for tracing and deduplication.
6. **Reliability:** when is a publish considered accepted by the broker?
7. **Retry:** if an ACK is lost or times out, how is it retried?
8. **Security:** is the producer authorized to publish to that destination, and does the payload contain sensitive data?
9. **Observability:** are publish failures, retries, outbox age, and throughput measured?

Integration event example:

~~~json
{
  "eventId": "evt-order-1001-v1",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "producer": "ordering",
  "occurredAt": "2026-11-11T09:21:15Z",
  "aggregateId": "ord-1001",
  "aggregateVersion": 1,
  "correlationId": "checkout-888",
  "payload": {
    "orderId": "ord-1001",
    "customerId": "cust-71",
    "total": {"amountMinor": 159900, "currency": "VND"}
  }
}
~~~

This event describes that an order was recorded; it **does not** mean the confirmation email was sent, stock was reserved, or payment was completed. A broker ACK to the producer also does not prove downstream consumer steps succeeded.

### 3.1. Do Not Publish Events That Do Not Match Committed State

A common bug:

~~~text
1. INSERT INTO orders ...
2. COMMIT
3. Publish OrderPlaced
4. Process crashes between step 2 and step 3
=> Order exists, but the event is never published.
~~~

Use a **transactional outbox** to store the Order and event record in the same database transaction:

~~~text
BEGIN TRANSACTION
  INSERT INTO orders ...
  INSERT INTO outbox (event_id, type, payload, created_at)
COMMIT

Outbox publisher:
  read unpublished records
  send to broker
  mark as published or retry
~~~

If the publisher sends the message but crashes before marking it, it may send duplicates upon restart. Producers must keep the same eventId for the same logical event, and consumers must be idempotent. Outbox solves the dual-write problem between state and the publish record; it does not create an atomic transaction with consumers' databases.

## 4. Broker: Intermediate Messaging Infrastructure

A broker can support:

- Receiving messages from producers and acknowledging according to durability settings.
- Routing by topic, queue, exchange, routing key, or partition.
- Storing messages until processed or until retention expires, depending on broker type.
- Serving pull/poll consumers or pushing deliveries to consumers.
- Monitoring client connections, load distribution, retry/redelivery, and offsets/ACKs depending on platform.
- Blocking unauthorized access, enforcing quotas, replication, and recovery after node failures.
- Exposing metrics on backlog, throughput, latency, disk/memory, and availability.

**The broker does not run Ordering or Inventory business logic.** A message safely held by a broker does not prove consumer business invariants were checked or side effects finished.

### 4.1. Infrastructure Concepts Are Not Synonymous

| Concept | Key Meaning to Remember |
| --- | --- |
| Topic | Message channel/stream; in Kafka consists of partitions |
| Partition | An independent ordered log in Kafka supporting key-based sharding |
| Offset | Record position in a partition; consumer groups track progress with it |
| Queue | Waiting line for delivering messages to workers, typically with ACK/NACK |
| Exchange | Message entry point in RabbitMQ that routes to queues |
| Routing key | Attribute used for routing in RabbitMQ |
| Consumer group | Group of consumers coordinating reads, with specific semantics in Kafka |
| Subscription | Registered relationship to receive a message stream/type |
| Acknowledgment | Signal of acceptance/delivery/processing depending on protocol and level |
| Retention | Duration/size the broker keeps records available for re-reading |
| DLQ/DLT | Destination holding messages that failed processing after retry policy |

Do not infer "an ACKed message disappears" in Kafka: committing an offset only records group progress, while records remain according to retention or compaction policies. In classic queues, once a delivery is validly ACKed, the message is typically removed from the queue according to that queue type's semantics.

## 5. Kafka: Topics, Partitions, and Offsets

Kafka stores events in multi-partition topics:

~~~text
Topic: order-events

Partition 0: offset 0, 1, 2, 3, ...
Partition 1: offset 0, 1, 2, 3, ...
Partition 2: offset 0, 1, 2, 3, ...
~~~

Producers send records to a partition. If records for the same orderId use a stable key, they are typically routed to the same partition by the partitioner, enabling per-partition ordered processing. **Kafka does not guarantee topic-wide ordering across multiple partitions.**

Consumers usually poll/fetch records, process them, and commit offsets according to configured strategy. One topic can be read by multiple independent consumer groups; each group has its own progress. When one group has processed a record, other groups can still read the same record.

Example:

~~~text
Topic order-events: P0 P1 P2 P3

Group: analytics-orders
  analytics-1 -> P0,P1
  analytics-2 -> P2,P3

Group: notification-orders
  notify-1 -> P0,P1,P2,P3

Group: audit-orders
  audit-1 -> P0,P1,P2,P3
~~~

Analytics has two instances sharing work inside its group, while Notifications and Audit each get to read the entire stream at their own pace.

### 5.1. Partitions Constrain Scaling

Under standard group assignment, a topic partition is assigned to at most one active consumer within a group at any given time. If a topic has four partitions but you run six consumers in a group, at least two instances may have no partitions to read. Adding replicas will not scale parallelism indefinitely.

If a very hot customerId sends most events to one partition, one consumer can become a bottleneck even while others sit idle. You must review keys, partitioning, or workload modeling, keeping in mind that changing keys when ordering is required can break logical order.

### 5.2. Consumer Groups in Kafka

A Group ID represents one logical consuming unit:

~~~properties
analytics.group.id=analytics-order-projection
notifications.group.id=order-notifications
audit.group.id=order-audit
~~~

If Analytics and Notifications share the **same group.id**, Kafka can split partitions between the two applications: each sees only part of the events. That is a serious design bug when both need all OrderPlaced events.

Conversely, if each Notifications replica is given a different group ID, they may all read every record and trigger duplicate emails. Replicas scaling the **same function** must coordinate within one group, alongside proper idempotency handling.

## 6. RabbitMQ: Exchanges, Bindings, and Queues

In RabbitMQ with AMQP 0-9-1, producers publish to an exchange. The exchange applies routing/bindings to send copies to one or more queues:

~~~text
Ordering
  |
  v
Exchange: orders.events
  | binding: order.placed
  +--> queue: analytics.order-placed
  |       -> analytics worker A1
  |       -> analytics worker A2
  |
  +--> queue: notify.order-placed
  |       -> notification worker N1
  |       -> notification worker N2
  |
  +--> queue: audit.order-placed
          -> audit worker U1
~~~

Each **separate queue** can receive message copies per its bindings. Multiple consumers on **one queue** compete for deliveries; typically one consumer receives a given delivery, and the broker can redeliver if ACK is missing or the connection drops.

Classic RabbitMQ queues do not have Kafka-style `group.id` and offset logs. You might colloquially call workers sharing a queue a "consumer group," but do not apply Kafka partition/replay rules to classic queues. RabbitMQ Streams have different semantics and must be understood according to the deployed destination type.

### 6.1. Rules for Fan-Out and Work Sharing

- **Want both Analytics and Notifications to receive the event:** two independent queues or subscriptions.
- **Want Analytics to process faster:** multiple workers on the same analytics queue.
- **Want Audit to read history:** design appropriate retention/replay capability, since queue ACKs do not inherently preserve a historical log like Kafka.
- **Want to send a command to a single owner:** use a queue/destination controlled by that owner, avoiding multiple different business handlers executing the same task.

## 7. Consumer: Who Processes and Decides Side Effects

A consumer is the actual runtime instance receiving messages from the broker: a pod, process, worker thread, or framework-managed client. A good consumer must handle:

1. Deserialize and validate schema/version.
2. Verify messageType matches the handler.
3. Check permissions/message origin if trust boundaries require it.
4. Extract message ID and business operation ID for deduplication.
5. Check local invariants and concurrency conditions.
6. Apply changes within a local transaction.
7. Record inbox/processed ID in the same transaction if using a database for idempotency.
8. Write resulting events to an outbox if needed.
9. Only ACK or commit offset after reaching the contracted durable persistence point.
10. Record metrics, traces, retries, DLQ entries, and failure states for recovery.

For example, when Inventory receives ReserveStock, it does **not** assume stock is available just because Ordering sent the message. It must check authoritative Inventory state, guard against race conditions when two commands compete for the same SKU, and then publish StockReserved or ReservationRejected.

When Analytics receives OrderPlaced, it updates its own projection/reporting tables rather than directly modifying Order tables owned by Ordering.

### 7.1. A Consumer Can Both Receive Events and Send Commands

Notifications receives the OrderPlaced event and decides to create an internal SendReceiptEmail command. Once the email provider accepts the job per contract, Notifications can emit EmailDispatched. This is consumer/producer chaining within the same service without changing the original meaning of OrderPlaced.

## 8. Consumer Group: Sharing Work Within One Logical Application

Distinguish two goals:

**Fan-out:** "Analytics, Notifications, and Audit must all receive the message." The solution is independent subscriptions/groups/queues.

**Load sharing:** "Analytics has heavy message volume; split it among Analytics workers." The solution is multiple consumers within the same group/queue.

~~~text
                       OrderPlaced
                           |
                           v
                     Topic / Exchange
                        /    |    \
                       /     |     \
                Analytics  Notify   Audit
                group      group    group
               A1 A2 A3    N1 N2     U1
             load share  load share  independent
~~~

Each consumer group can scale according to its application's needs. A single consumer group does not encompass every service subscribed to the topic.

### 8.1. Rebalances in Kafka

When consumers join or leave a group, assignments can change. Kafka performs a rebalance according to the coordinator and the group protocol in use. A new consumer may take over a partition from an old consumer, including messages where the old instance already executed the business side effect but had not yet committed the offset.

Therefore, consumers must:

- Enforce idempotency in the database or external effect.
- Never commit offsets early while messages are still in progress.
- Configure processing timeouts, heartbeats, and graceful shutdown appropriately.
- Monitor rebalance count/duration, lag, and redelivery counts.
- Handle mixed versions safely during rolling deployments.

Scaling instances up and down helps throughput, but also causes rebalances and temporary pauses; autoscaling must balance throughput gains against that overhead.

### 8.2. Competing Consumers in RabbitMQ

Workers subscribed to the same queue are dispatched messages according to availability, prefetch, priority, and queue policy. When a worker dies with unACKed messages, the broker can redeliver them. A message is not guaranteed to be processed strictly once at the business layer.

When every application needs a copy, create additional queues/bindings rather than adding another application's workers to an existing queue.

## 9. Delivery Guarantees and Confirmation Milestones

| Milestone | What Is Known | What Remains Unknown |
| --- | --- | --- |
| Producer calls send | Client library was asked to send | Whether the broker stored it |
| Broker ACK/confirm | Broker accepted per config | Whether consumers finished |
| Consumer receives message | Client read the delivery/record | Whether local transaction committed |
| Consumer commits database | Local side effect persisted | Whether broker recorded progress |
| Consumer ACK/offset commit | Broker knows progress per model | Whether external side effects duplicated |
| Result event published | Owner published a business fact | Whether all subscribers synced immediately |

Three commonly mentioned models:

- **At-most-once:** chooses not to redeliver after a checkpoint; messages can be lost on mid-flight failure.
- **At-least-once:** broker/client redelivers if progress is unconfirmed; can produce duplicates, requiring idempotency.
- **Exactly-once within a scope:** some systems provide transactions/deduplication inside defined boundaries; never infer that "payment gateways and external databases are also affected only once."

The practical model for critical business flows is usually **at-least-once delivery + idempotent consumer + local transaction + reconciliation**.

## 10. Why Is ACKing Before DB Commit Dangerous?

~~~text
WRONG:
  1. Consumer receives ReserveStock
  2. ACK broker / commit offset
  3. Update inventory database
  4. Process crashes at step 3
=> Broker thinks it is done, but inventory was never updated.
~~~

A safer flow:

~~~text
  1. Receive ReserveStock(commandId)
  2. Begin local transaction
  3. Check processed command ID
  4. If new: enforce invariants, write state, inbox, outbox
  5. Commit transaction
  6. ACK broker or commit offset
~~~

If a crash happens between steps 5 and 6, the broker may redeliver. The consumer must recognize the command was already processed so it does not reserve stock a second time. In Kafka, committing offsets tracks per-partition progress; in RabbitMQ, `basic.ack` confirms delivery on the channel. Understand your platform and framework primitives before configuring them.

### 10.1. Idempotency at the Business Operation Level

Suppose ReserveStock is redelivered with the same commandId. The consumer can use a `processed_commands` table with `UNIQUE(command_id)`, or a business operation key such as `orderId + reservationAttempt`.

~~~sql
BEGIN;

INSERT INTO processed_commands (command_id)
VALUES ('cmd-reserve-771')
ON CONFLICT DO NOTHING;

-- Only when this is the first insert do we enforce
-- invariants, update reservation, and write outbox.

COMMIT;
~~~

This SQL snippet illustrates the concept, not a self-contained algorithm: the application must check the insert outcome and control concurrent transactions/locking. Do not use a `SELECT` check followed by an unguarded `INSERT` without a unique constraint, because two workers could pass the check concurrently.

### 10.2. External Side Effects Outside the Database

Sending emails, capturing payments, and calling third-party APIs do not naturally participate in the inbox's local transaction. You need stable operation keys, job state tracking, downstream idempotency if available, and reconciliation when responses are lost. An inbox only prevents certain duplicate local state updates; **it does not magically make the entire system exactly-once**.

## 11. Retries, Backoff, and DLQ/DLT

A consumer may encounter various situations:

| Situation | Handling Approach |
| --- | --- |
| Transient database error | Retry with backoff, jitter, and caps |
| Downstream HTTP timeout | Retry if idempotent or look up outcome first |
| Insufficient inventory | Business rejection; no infinite technical retries |
| Unparseable message schema | Quarantine/DLQ, alert, fix then replay |
| Stale event version | Ignore or reconcile state per policy |
| Duplicate message ID | Do not repeat side effects; complete idempotently |
| Consumer killed mid-processing | Redelivery and transaction controls |
| Out-of-order event arrival | Version/sequence, wait or fetch authoritative source |
| Growing backlog | Backpressure, scaling, in-flight caps, DB optimization |
| Broker outage | Producer/outbox retry, consumer reconnect, SLA tracking |

A poison message is a message that repeatedly causes the handler to fail (e.g., invalid schema). If retried infinitely, a partition or queue can stall. You need a retry budget, DLQ/DLT, and a responsible triage/replay process. Moving to DLQ does not mean the business error is resolved.

### 11.1. Returning Command Outcomes vs. Retrying Delivery

Ordering sends ReserveStock, but Inventory determines there is not enough stock. This is a **business outcome**; Inventory can emit ReservationRejected so the saga decides to CancelOrder. Do not throw an exception and let the broker keep redelivering as if Inventory had a technical outage.

## 12. Ordering and Partition Keys

Suppose Ordering emits:

~~~text
OrderPlaced(orderId=1001, version=1)
OrderConfirmed(orderId=1001, version=2)
OrderCancelled(orderId=1001, version=3)
~~~

If Analytics receives OrderCancelled and later processes an older OrderPlaced without checking versions, the projection could regress state.

Kafka orders within a partition, not across an entire multi-partition topic. For events sharing an orderId that need ordering, use a stable key and design producers in logical order. Even then, retries, multiple producers, partition count changes, and replays still require consumers to check `aggregateVersion`.

Some suitable keys:

| Business Domain | Key | Considerations |
| --- | --- | --- |
| Order events | orderId | Keeps per-Order ordering; hot Order risk |
| Account balance | accountId | Update contention and transactions |
| Product updates | productId | Product versioning |
| Per-tenant orders | tenantId + orderId | ID scoping and load distribution |
| Order-independent metrics | even spread | Aggregation and replay needs |

Adding consumers only helps parallelism when the broker has matching work-sharding units. It does not solve a hot key or database write locks.

## 13. Java Example with Kafka

Using Spring Kafka to illustrate applications having separate groups. Types like `OrderPlacedEvent` and services used in the example require corresponding definitions in your project; serializers, transactions, and error handlers depend on the environment.

### 13.1. Producer Sending an Event

~~~java
@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, OrderPlacedEvent> kafka;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderPlacedEvent> kafka) {
        this.kafka = kafka;
    }

    public CompletableFuture<SendResult<String, OrderPlacedEvent>> publish(
            OrderPlacedEvent event) {
        // Key by orderId to support per-Order ordering
        // under the active partitioner policy.
        return kafka.send("order-events", event.orderId(), event);
    }
}
~~~

The `CompletableFuture` reports the broker publish result according to producer configuration. It does not prove Analytics or Notifications processed the event. When an Order is saved in a database, publish from a committed outbox record or equivalent guarantee to avoid losing events.

### 13.2. Analytics Consumer

~~~java
@Component
public class OrderAnalyticsConsumer {
    private final AnalyticsProjection projection;

    public OrderAnalyticsConsumer(AnalyticsProjection projection) {
        this.projection = projection;
    }

    @KafkaListener(
        topics = "order-events",
        groupId = "analytics-order-projection"
    )
    public void onOrderPlaced(OrderPlacedEvent event) {
        projection.applyIfNew(event);
    }
}
~~~

Use inbox/idempotency and a transaction inside `projection.applyIfNew`; when receiving the same eventId again, do not double-count revenue.

### 13.3. Notifications Consumer Using a Separate Group

~~~java
@Component
public class OrderNotificationConsumer {
    private final NotificationWorkflow workflow;

    public OrderNotificationConsumer(NotificationWorkflow workflow) {
        this.workflow = workflow;
    }

    @KafkaListener(
        topics = "order-events",
        groupId = "order-notifications"
    )
    public void onOrderPlaced(OrderPlacedEvent event) {
        workflow.enqueueReceiptIfNew(event.eventId(), event.orderId());
    }
}
~~~

The two listeners have different groups because both Analytics and Notifications must receive the event. If both used the same group, some partitions might be read by only one application. If Notifications scales to more replicas, those replicas must share the same group to split load.

Offset commit configuration, error handlers, transactions, and DLT routing must follow specific contracts; the snippet alone does not provide those guarantees automatically.

## 14. Example with RabbitMQ and Competing Consumers

An exchange routes the same event to two queues:

~~~text
exchange: orders.events
  -> queue: analytics.order-placed
        analytics-worker-1
        analytics-worker-2
  -> queue: notify.order-placed
        notify-worker-1
        notify-worker-2
~~~

Listener example:

~~~java
@Component
public class AnalyticsQueueConsumer {
    private final AnalyticsProjection projection;

    public AnalyticsQueueConsumer(AnalyticsProjection projection) {
        this.projection = projection;
    }

    @RabbitListener(queues = "analytics.order-placed")
    public void onMessage(OrderPlacedEvent event) {
        projection.applyIfNew(event);
    }
}
~~~

Queue/exchange/binding setup, persistent messages, publisher confirms, manual/auto ACK, prefetch, dead-letter exchanges, and retry policies must be configured outside this snippet. When a consumer throws an exception, do not assume the framework retries an exact number of times; infinite requeuing causes retry storms.

### 14.1. Comparing Kafka and Classic RabbitMQ Queues

| Topic | Kafka | Classic RabbitMQ Queue |
| --- | --- | --- |
| Storage | Append-only partitioned log | Queue with delivery/ACK |
| Fan-out | Multiple groups read the same topic | Multiple queues bound to an exchange |
| Load sharing | Consumers in the same group split partitions | Multiple workers on the same queue |
| Consumer progress | Offset per group/partition | Delivery ACK/NACK |
| Replay | Read older offsets while retained | Once ACKed, message usually leaves queue |
| Ordering | Per partition | Affected by multiple workers and redelivery |
| Scaling | Assignment bounded by partition count | Bounded by queue throughput, prefetch, broker, and workers |
| Consumer failure | Reassignment, redelivery by offset | Requeue/redelivery by ACK |

RabbitMQ Streams and advanced Kafka patterns have distinct behaviors; architectural decisions must match the exact topic/queue type and production version.

## 15. Backpressure, Throughput, and Consumer Lag

Asynchronous communication absorbs traffic bursts via backlogs, but backlogs cannot grow forever:

- If producers emit faster than total processing speed, latency rises.
- Sustained high Kafka consumer lag may indicate slow consumers, hot partitions, or errors.
- Rising RabbitMQ queue depth and unacked counts may indicate too few workers, slow downstream dependencies, or overly high prefetch.
- When retries fail repeatedly, DLQ/DLT volume and broker CPU can spike rapidly.
- If records expire past retention before being read, part of the data can no longer be replayed from the broker.

Mitigations: scale instances within partition/queue limits, optimize databases, batch appropriately, shrink payloads, bound concurrent calls, set quotas/backpressure, and monitor business processing times.

Do not autoscale based solely on CPU. A consumer may have idle CPU while waiting on DB locks; adding replicas only increases contention. Monitor lag, processing time, errors, and broker throughput together.

## 16. Consumer Groups in Kubernetes

Example deployment with three Analytics replicas:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-analytics
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-analytics
  template:
    metadata:
      labels:
        app: order-analytics
    spec:
      containers:
        - name: worker
          image: example/order-analytics:1.0.0
          env:
            - name: KAFKA_GROUP_ID
              value: analytics-order-projection
~~~

Three pods share the same group ID. With a two-partition Kafka topic, one pod may receive no partition assignment. During a rolling update, old and new versions in the same group can coexist briefly, so event contracts must remain compatible.

This YAML is illustrative and omits secrets, resource limits, health probes, and networking required for real deployments. Pods need graceful shutdown to avoid committing offsets while work is incomplete. For long-running events, tune poll/heartbeat intervals and split heavy work to avoid unnecessary rebalances.

## 17. Security and Least-Privilege Access

Brokers carry data across many services; controls must be designed:

1. Producers only have permissions to publish to required topics/exchanges.
2. Consumers only read required sources, never holding admin rights.
3. Appropriate identity and TLS, with credentials stored via a secret manager.
4. ACLs restricting topics, queues, consumer groups, or namespaces per platform.
5. Payloads avoid leaking tokens, payment data, or unnecessary personal data.
6. Logs/traces do not print full sensitive raw payloads.
7. DLQs, replays, backups, and retention also enforce permissions and retention limits.
8. Schema registries and admin tooling have owners and audit logs.

Do not grant one shared admin principal to every producer/consumer just to save configuration effort. Access control is also part of service boundaries.

## 18. Observing Milestones Across a Flow

A good trace can link:

~~~text
traceId: checkout-888

Ordering:
  Order committed
  outbox eventId=evt-order-1001-v1

Producer:
  published to order-events
  broker confirmed partition=2 offset=144

Analytics group:
  consumer analytics-2 received eventId
  projection committed
  offset advanced

Notifications group:
  consumer notify-1 received eventId
  email job queued
  provider delivery pending
~~~

Key metrics to track:

| Layer | Metrics to Watch |
| --- | --- |
| Producer | Publish rate, errors, retries, outbox backlog/age, ACK latency |
| Broker | Throughput, connections, replication, storage, disk/memory, queue depth |
| Consumer | Processing time, failures, duplicate count, lag, retries, DLQ |
| Group | Member count, rebalance count/duration, partition assignment |
| Business | Order completion time, emails sent, stuck workflow count |

`CorrelationId` connects messages in the same workflow; `causationId` identifies the request/command/event that directly caused the message. Timestamps across multiple machines do not guarantee absolute causal ordering.

## 19. Common Design Mistakes

**Mistake 1 — Using one consumer group for different functions.** Analytics and Notifications split partitions, leaving each missing events. Use separate groups if both need the full stream.

**Mistake 2 — Giving each replica a separate group ID.** Three Notifications pods receive the same event and may send three emails. Use the same group for replicas sharing load.

**Mistake 3 — Equating broker ACK with business completion.** Producer receives ACK, yet consumer still has backlog or fails. Rely on operation status or result events from the owner.

**Mistake 4 — ACKing before DB commit.** Consumer crashes and loses unexecuted messages. Commit state before ACK, combined with idempotency.

**Mistake 5 — Assuming consumers never receive duplicates.** Redeliveries after crashes, timeouts, or rebalances can happen. Use message IDs/business keys and unique constraints.

**Mistake 6 — One queue for all apps needing fan-out.** Analytics and Audit share one RabbitMQ queue, each getting only part of the messages. Use separate queues/bindings.

**Mistake 7 — Scaling consumers beyond partition count.** Throughput does not increase because extra instances stay idle. Evaluate partition counts and key skew.

**Mistake 8 — Retrying every failed message infinitely.** Invalid schemas can block partitions/queues. Use error classification, bounded retries, DLQ/DLT, and replay.

**Mistake 9 — Not versioning schemas.** Producer changes fields/semantics and breaks old consumers. Establish contracts, compatibility tests, and deprecation windows.

**Mistake 10 — Consumers mutating another owner's data.** Analytics writes into Ordering's Order table. Respect ownership boundaries; send commands to the owner if changes are needed.

**Mistake 11 — Ignoring ordering.** Event version 1 arrives after version 3 and regresses the projection. Use business keys and version/state guards.

**Mistake 12 — Turning commands into vague events.** OrderNeedsPayment is broadcast with no accountable owner for the outcome. If Payments must execute, design a command with an owner, timeout, and outcome.

**Mistake 13 — Not monitoring retention.** Consumer stays offline too long, offsets expire, yet the team assumes full replay is still possible. Design independent backfill/recovery sources for critical data.

**Mistake 14 — Scaling only consumers without scaling dependencies.** New workers all wait on the same database or API rate limit. Optimize and cap concurrency end-to-end.

## 20. Design Checklist for an Asynchronous Flow

Before creating topics/queues and deploying consumers:

1. **Semantics:** is this a command or an event? What is its exact meaning?
2. **Owner:** which service has authority to emit the fact or execute the command?
3. **Producer:** who sends it? After which commit is the event created?
4. **Destination:** topic, queue, or exchange? Which routing/partition key?
5. **Groups/subscriptions:** which capabilities must see every message? Which instances only share work?
6. **Durability:** what scope do broker ACKs and retention/replication guarantee?
7. **Ordering:** is it needed per business key/aggregateVersion?
8. **Processing:** inside which local transaction does the consumer process?
9. **Idempotency:** which unique business key or messageId prevents duplicate side effects?
10. **ACK/offset:** only after what point is progress marked?
11. **Retry/DLQ:** are transient errors, permanent errors, and business rejections handled differently?
12. **Scale:** are partition/queue throughput and downstream bottlenecks accounted for?
13. **Compatibility:** do new producers and old consumers understand schemas and semantics during rollouts?
14. **Observability:** are producer errors, consumer lag, rebalances, DLQ, and business latency measured?
15. **Recovery:** if retention expires or consumer data is lost, how is backfill performed?
16. **Security:** ACLs, credentials, history read rights, and sensitive data handling?
17. **Shutdown:** on worker crash/rebalance, is replay safe?
18. **Business outcome:** who confirms completion, rejection, or compensation?

Keep this checklist alongside contract and operations documentation so teams know whether to troubleshoot producer, broker, consumer, or group issues.

## 21. Applied Exercise: OrderPlaced for Three Applications

A system has these requirements:

- Ordering must emit OrderPlaced when an order is created successfully.
- Analytics needs every event to compute revenue, with five workers.
- Notifications needs every event to send emails per policy, with two workers.
- Fraud needs every event to assess risk, with one worker.
- If Analytics stops for 20 minutes, it must catch up while data remains within retention.
- Failure in one subscriber must not block Ordering.
- Redelivering an event must not double its business impact.

**Kafka Design:**

~~~text
Topic order-events: 6 partitions

Group analytics-orders: A1 A2 A3 A4 A5
Group notify-orders:    N1 N2
Group fraud-orders:     F1

Each group maintains its own offset.
~~~

**Classic RabbitMQ Queue Design:**

~~~text
Exchange orders.events
  -> queue analytics.order-placed -> A1 A2 A3 A4 A5
  -> queue notify.order-placed    -> N1 N2
  -> queue fraud.order-placed     -> F1
~~~

Questions to answer:

- If Analytics scales up to seven workers while the Kafka topic has only six partitions, what does the seventh worker do?
- If Analytics and Notifications use the same group ID, where do messages go?
- If Notifications sent an email but crashed before ACK, how do you avoid sending duplicates?
- If Analytics is offline longer than Kafka retention, can it still replay from the broker?
- If an event has an invalid schema, how do you isolate it without triggering infinite retries?
- If OrderCancelled(version 3) is processed before OrderPlaced(version 1), how must the projection react?
- If you want to run a shadow Analytics V2 group for comparison, how must you configure groups/queues and side effects?

Core answer: three **independent consuming units** for fan-out, instances within each unit for load sharing, outbox at the producer, idempotency at consumers, retry/DLQ, and recovery. The broker transports; the business owner determines business state.

## 22. Review Questions

1. What does a producer do, and why does a producer ACK not prove consumer processing?
2. Is a broker a place for executing business logic or infrastructure for routing/storing messages?
3. How does a consumer differ from a consumer group?
4. What is the risk when two different services share the same Kafka group ID?
5. Why should replicas of a single service not arbitrarily create separate group IDs?
6. Are Kafka partitions and offsets equivalent to RabbitMQ queues/ACKs?
7. Why do more consumers than partitions not scale indefinitely?
8. What is fan-out, and what are competing consumers?
9. How do the risks of ACKing before commit differ from ACKing after commit?
10. How does at-least-once delivery affect charging money or sending emails?
11. When are transactional outbox and inbox/processed IDs needed?
12. What data is used to handle late or out-of-order events?
13. Does rising consumer lag necessarily mean a CPU shortage?
14. Why does a DLQ need an owner and a replay procedure?
15. When multiple services must process the same fact, how many logical subscriptions are needed?
16. If an event expires due to retention before a consumer reads it, what recovery paths exist?
17. Why can a broker not replace business validation at the owning service?
18. When rolling out updates to a consumer group, what compatibility issues must be checked?

---

**Takeaway:** **Producers create and publish** messages; **brokers accept, store, or route** them according to their mechanisms; **consumers read and process** within their owned scope; **consumer groups coordinate load sharing** among consumers of the same function. To ensure multiple applications all receive a fact, create independent subscriptions/groups/queues. To speed up one application, add workers within the same group subject to partition/queue and downstream limits. Reliability comes from properly understanding ACKs/offsets, transactions, idempotency, retention, retries, observability, and recovery.