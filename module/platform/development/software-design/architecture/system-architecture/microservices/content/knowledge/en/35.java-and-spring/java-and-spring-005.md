# Broker Integration for Business Messaging

In a microservices system, services frequently need to notify one another when a business event occurs: an order is created, a payment is confirmed, inventory is reserved, a profile is updated, or an invoice is issued. If every service makes synchronous HTTP calls back and forth, a single request can depend on multiple systems at once; when one dependency slows down or temporarily goes offline, failures easily cascade and teams must tightly coordinate releases.

**A message broker** provides an intermediary mechanism for producers to send messages and consumers to receive and process them asynchronously. Brokers decouple send time from processing time, absorb traffic bursts, distribute messages to multiple consumers, and support policy-driven retries. However, introducing a broker does not automatically make transactions consistent, does not guarantee consumers run only once, and does not replace designing domain contracts.

In Java and Spring, integrating a broker for business messaging requires coordinating **domain events/commands, message contracts, producers, consumers, transactions/outbox, idempotency, ordering, retries/DLQs, schema evolution, security, observability, and operations**. This lesson uses Spring Boot with Kafka and RabbitMQ as examples; specific choices depend on required semantics, the platform your organization operates, and library versions.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish domain events, commands, notifications, integration events, and internal messages.
2. Choose between HTTP/RPC, queues, pub/sub, event logs, and streaming based on business needs.
3. Design message contracts with event IDs, types, versions, occurred times, producers, aggregate references, and correlation/causation.
4. Create producers and consumers using Spring Kafka or Spring AMQP.
5. Understand delivery semantics: at-most-once, at-least-once, and the limits of exactly-once.
6. Use transactional outbox to avoid dual-writes between databases and brokers.
7. Design idempotent consumers, handle duplicates, and preserve ordering when needed.
8. Distinguish transient retries, permanent data failures, dead-lettering, and replays.
9. Version schemas safely when producers and consumers deploy independently.
10. Protect messages using authentication, authorization, TLS, validation, and sensitive-data controls.
11. Monitor publish/consume latency, consumer lag, retries, DLQs, and business outcomes.
12. Test integration/failure paths and operate brokers in production.

## 2. What Problems Does a Broker Solve?

Consider an order placement flow:

~~~text
Client
  |
  v
Order Service -------> Order Database
  |
  | OrderPlaced
  v
Message Broker
  |
  +------> Billing Service
  |
  +------> Inventory Service
  |
  +------> Notification Worker
  |
  +------> Analytics Consumer
~~~

Order Service does not need to wait for an email to be sent or reports to be updated before returning the order creation result. It records the order and emits a message describing the event that occurred. Consumers process at their own pace.

Common benefits:

- **Reduced temporal coupling:** producers do not need consumers online at the exact time of sending if the broker retains messages per durability/retention policies.
- **Burst absorption:** brokers buffer messages when consumers process slowly, within capacity and retention limits.
- **Fan-out:** multiple independent consumers receive the same event per broker semantics.
- **Consumer scaling:** increase consumer instances to process backlogs when partition/queue topology permits.
- **Decoupled deployment lifecycles:** producers and consumers can release independently if contracts remain compatible.
- **Replay/audit:** some brokers retain message logs long enough to re-read; requires appropriate policies and permissions.
- **Resilience:** one consumer failing does not immediately fail the producer, though backlogs and side effects still need management.

Brokers also introduce new challenges:

- Messages can be redelivered, delayed, or out of order depending on topology.
- Consumers can crash after performing side effects yet before ACK/offset commit.
- Brokers can run out of space, lose connectivity, fail over, or expire retention.
- Poison messages can block a partition/queue.
- Incompatible contracts can break multiple consumers at once.
- Messages containing PII/secrets can persist in logs, DLQs, backups, and replays longer than intended.
- Asynchronous debugging is harder than tracing an HTTP call stack.

Therefore, brokers fit when the benefits of asynchrony and event distribution outweigh the cost of managing delivery, state, and operations.

## 3. Distinguishing Events, Commands, and Notifications

Message names must accurately express their meaning:

- **Domain event:** an event that already occurred in the domain, typically named in the past tense: OrderPlaced, PaymentAuthorized, InventoryReserved.
- **Command:** a request for a specific consumer to perform an action: ReserveInventory, SendInvoice. Commands have a clear target/owner and can be rejected.
- **Notification:** informs interested parties that state changed, generally without requiring a specific consumer to take one mandated action.
- **Integration event:** an event published across service boundaries with a stable contract for consumers outside the domain.
- **Internal event:** an event serving logic within the same bounded context/process, not necessarily a public contract.

Example:

~~~text
Order Service:
  OrderPlaced            = event
  ReserveInventory       = command sent to Inventory
  OrderConfirmationReady = event

Inventory Service:
  InventoryReserved      = event
  InventoryReservationRejected = event

Billing Service:
  AuthorizePayment       = command
  PaymentAuthorized      = event
  PaymentDeclined        = event
~~~

Do not turn an event into a command simply because a topic name contains a verb. OrderPlaced states what happened; PlaceOrder requests creating an order. A consumer receiving a command needs clear semantics for ownership, outcomes, and errors; a consumer receiving an event reacts in its own way.

### 3.1. Events Are Not Entity Copies

Do not broadcast the entire Order object to every consumer when they only need order reference, total, currency, and status. Oversized payloads increase network traffic, create coupling to internal schemas, and risk data leaks.

A good event reflects a stable business fact. It should not depend on database column names, lazy-loaded ORM graphs, or internal producer classes.

## 4. When to Use HTTP vs. When to Use a Broker?

| Need | Typically Suitable Mechanism | Reason |
|---|---|---|
| Immediate result required for caller | HTTP/gRPC | Direct request-response |
| Synchronous validation required before accepting command | HTTP/gRPC or command API | Caller gets validation/errors immediately |
| Broadcast a fact to multiple groups | Pub/sub or event log | Fan-out and independent consumers |
| Background work that can wait | Queue | Buffering and worker pools |
| Retain history for multiple independent readers | Kafka/event log or equivalent | Retention and independent offsets |
| High-throughput continuous data stream | Kafka/streaming platform | Partitioned logs, consumer groups |
| Tasks processed by competing workers | RabbitMQ queue or equivalent | Work distribution/ACKs |
| Atomic transactions across multiple services | Sagas/workflows + local transactions | A broker alone does not create distributed business transactions |

Brokers do not replace all APIs. If a user clicks "confirm payment" and needs to know right away whether it was accepted, a command API can return an accepted status; provider execution can proceed asynchronously and update status later. Contracts must distinguish accepted, pending, succeeded, declined, and unknown.

### 4.1. A Flow Can Combine Sync and Async

~~~text
Client
  |
  v
Order API --validate--> Order DB
  |                         |
  |<------ accepted --------|
  |
  +--> OrderPlaced event --> Broker
                               |
                               +--> Inventory
                               +--> Billing
                               +--> Notification
~~~

The API can return 202 Accepted or an appropriate domain response once the order commits. Never return "paid" merely because a command was placed onto a broker.

## 5. Choosing a Broker by Semantics and Operational Capability

Kafka and RabbitMQ both transmit messages, yet their storage, consumption, and operational models differ.

| Criterion | Kafka | RabbitMQ |
|---|---|---|
| Core model | Distributed append-only log by topic/partition | Message broker with exchanges, queues, and bindings |
| Consumers | Consumer groups, per-partition offsets | Consumers pull/receive from queues and ACK |
| Replay | Re-read by offset within retention | Often requires retaining/requeueing/DLQ or dedicated queue design |
| Ordering | Ordered within a single partition | Ordering depends on queues, consumers, requeues, and topology |
| Fan-out | Multiple consumer groups read the same topic | Exchanges route to multiple queues |
| Throughput | Well suited for high-throughput streams | Flexible for routing/queue workloads |
| Work distribution | Partition assignment within a group | Competing consumers on a queue |
| Routing | Topic/partition/key and stream processing | Direct/topic/fanout/headers exchanges |
| Message lifetime | Controlled by retention, not necessarily deleted on read | Queue/ACK and TTL/dead-letter policies |
| Best suited for | Event streams, replay, analytics, multiple consumer groups | Task queues, flexible routing, work distribution |

This is a conceptual comparison. Specific versions, managed offerings, plugins, durability modes, and configurations alter behavior. Choose based on message rate, size, retention, ordering, replay, routing, consumer concurrency, availability, and existing operational expertise.

Do not pick Kafka just because "modern microservices use it" or RabbitMQ just because it seems "easy." A broker is a critical dependency; teams must know backup/restore, capacity, security, upgrades, partition/queue recovery, and backlog handling.

## 6. Designing Topics, Exchanges, and Queues

Names and topologies should reflect domain ownership rather than merely teams or database tables.

Example Kafka topics:

~~~text
orders.order-placed.v1
orders.order-cancelled.v1
payments.payment-authorized.v1
inventory.inventory-reserved.v1
~~~

Example RabbitMQ:

~~~text
Exchange: commerce.events (topic)
Routing keys:
  orders.placed
  orders.cancelled
  payments.authorized

Queues:
  billing.order-placed
  notification.order-placed
  analytics.order-placed
~~~

Principles:

- Each domain event has a clear producer owner.
- Topics/exchanges must not become places where any service writes arbitrarily.
- Distinguish events and commands through naming/ownership.
- Establish conventions for environment, version, and domain.
- Define retention, TTL, max message size, and DLQs.
- Specify who may publish/consume.
- Enforce quotas and lifecycles when events have no remaining consumers.
- Do not share a single queue across work types with different SLAs/retries if semantics conflict.

### 6.1. Kafka Partition Keys

Kafka guarantees ordering only within a partition. If ordering per order is needed, pick a stable key such as orderId:

~~~text
key = orderId
value = OrderStatusChanged
~~~

Events sharing the same key normally land in the same partition depending on the partitioner and topic configuration. This preserves per-aggregate ordering within a partition, though not global ordering across orders. Changing partition counts can alter key→partition mapping; understand its impact on event ordering and stateful consumers.

### 6.2. RabbitMQ Routing

RabbitMQ exchanges route messages to queues based on exchange type and bindings:

- **Direct:** exact routing key match.
- **Topic:** patterns such as orders.* or orders.#.
- **Fanout:** broadcasts to all bound queues.
- **Headers:** routes based on header arguments.

A business consumer group should have its own queue when independent retries, backlogs, and lifecycles are needed. Multiple consumers reading one queue normally split messages among themselves; they do not receive fan-out copies of the same message.

## 7. Designing Message Contracts

An integration event should have a stable envelope and a schema-versioned domain payload.

Example:

~~~json
{
  "eventId": "2df5101d-fd53-4bba-b090-4da9788b8c68",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-11-12T03:15:24.112Z",
  "producer": "order-service",
  "aggregate": {
    "type": "Order",
    "id": "order-7812",
    "version": 18
  },
  "correlationId": "checkout-req-882",
  "causationId": "command-991",
  "payload": {
    "orderId": "order-7812",
    "customerRef": "customer-42",
    "totalMinorUnits": 129900,
    "currency": "VND"
  }
}
~~~

Field meanings:

- eventId: unique identifier of the logical event; used by consumers for deduplication.
- eventType: name of the business fact that occurred.
- schemaVersion: contract version, not necessarily the application version.
- occurredAt: timestamp when the business fact occurred; distinct from publish/consume time.
- producer: service owning the event; at the transport level, identity should be verified independently.
- aggregate.id and aggregate.version: tie the event to an entity and its mutation order.
- correlationId: links a longer workflow/request.
- causationId: points to the direct command/event that triggered this event.
- payload: minimal data consumers need to fulfill the contract.

Do not force consumers to depend on internal Java classes of the producer. A JSON event can be stored in a schema registry or contract docs with examples and compatibility rules.

### 7.1. Event Time vs. Processing Time

An event may occur at 10:00 yet reach a consumer at 10:03. Distinguish:

- occurredAt: when the fact occurred in the domain.
- publishedAt: when the producer/broker recorded publication, if available.
- consumedAt: when the consumer received it.
- processedAt: when processing completed.

Do not use message arrival time to determine business order when event time and aggregate version are the true source. Clocks across services can skew; versions/sequences assigned by the owner are more reliable for a single aggregate.

## 8. Schema Evolution and Backward Compatibility

Producers and consumers deploy independently, so contracts must outlive a single release.

### Generally Safer Changes

- Adding optional fields with sensible defaults.
- Adding enum values if consumers are designed to tolerate unknown values.
- Adding new event types without altering existing event semantics.
- Extending envelope metadata without breaking older consumers.

### Easily Breaking Changes

- Removing a field used by consumers.
- Renaming or changing the type of a field.
- Changing units (milliseconds to seconds).
- Changing enum/status meaning while keeping the same name.
- Changing null/missing/default semantics.
- Changing timezone/rounding or amount calculation rules.
- Turning a "payment completed" event into a "payment requested" event.

When a breaking change is needed:

1. Create a new schema/event version or an explicit contract migration.
2. Deploy consumers able to read both old and new versions.
3. Only then emit the new version.
4. Monitor consumer lag/errors/DLQs and verify everyone has upgraded.
5. Retire the old version per deprecation window and evidence.
6. Retain ability to replay/read old events if retention requires it.

### 8.1. Do Not Use Application Version as Schema Version

order-service 3.7.2 can emit OrderPlaced schema v1; a subsequent 3.8.0 release can still emit the same schema v1. Schema version describes the contract; application version describes the artifact. The two have different lifecycles.

### 8.2. Schema Registry and Serialization

Organizations can use JSON Schema, Avro, or Protobuf with a schema registry. Registries check compatibility and manage schema IDs, yet do not replace semantic reviews. A syntactically "backward compatible" schema change can still break business logic if an amount field changes from gross to net.

## 9. Java and Spring: Integration Choices

In Spring Boot, two abstractions are common:

- **Spring for Apache Kafka:** KafkaTemplate, @KafkaListener, listener containers, consumer factories, and transaction configuration.
- **Spring AMQP:** RabbitTemplate, @RabbitListener, connection factories, exchanges/queues/bindings, and acknowledgments.

Spring Cloud Stream provides binder abstractions across multiple brokers. It is handy when separating function logic from broker-specific APIs, yet you must understand binder semantics, partitioning, retries, DLQs, and transaction behaviors of the chosen implementation.

Examples in this lesson are illustrative; verify against your project's Spring Boot/Spring Kafka/Spring AMQP versions. Never mix dependencies/configs across major versions without checking compatibility.

### 9.1. Choose Abstractions by Need

- Use the Kafka API directly when fine control over partitions, offsets, transactions, or Kafka-specific behavior is needed.
- Use Spring AMQP when Rabbit exchanges, bindings, routing, and queue semantics are needed.
- Use Spring Cloud Stream when function-based processing and portability provide real value and binder contracts are acceptable.
- Do not build an overly abstract generic MessageBrokerClient if it hides essential ACK, offset, ordering, or DLQ semantics.

## 10. Basic Spring Kafka Configuration

Conceptual Maven dependency:

~~~xml
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
</dependency>
~~~

In Spring Boot, BOM dependency management typically selects compatible versions; avoid arbitrarily pinning a version different from Spring Boot's baseline.

Example application.yml:

~~~yaml
spring:
  kafka:
    bootstrap-servers: \${KAFKA_BOOTSTRAP_SERVERS:localhost:9092}
    consumer:
      group-id: billing-service
      auto-offset-reset: earliest
      enable-auto-commit: false
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      properties:
        spring.json.trusted.packages: "com.example.contracts"
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      acks: all
      properties:
        enable.idempotence: true
~~~

This configuration is illustrative for local/test environments. Production requires authentication, TLS/SASL per broker, ACLs, timeouts, retries, producer batching, consumer poll limits, partition strategies, schema handling, and secret references. Never store credentials in committed YAML.

auto-offset-reset applies only when a group has no committed offset or the offset is no longer valid; it is not a replay policy on every restart. enable-auto-commit=false lets the listener container manage commits according to acknowledgment/error handling, though you must understand exact AckMode and transaction settings.

### 10.1. Producer with KafkaTemplate

~~~java
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderEventPublisher {
    private static final String TOPIC = "orders.order-placed.v1";

    private final KafkaTemplate<String, OrderPlacedEvent> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderPlacedEvent> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(OrderPlacedEvent event) {
        kafkaTemplate.send(TOPIC, event.orderId(), event);
    }
}
~~~

The example illustrates sending key/value pairs. In production, handle the asynchronous result of send, log eventId and publish outcomes safely, set timeout/exception policies, and avoid treating a non-throwing send call as proof the broker durably persisted the message. In modern Spring Kafka versions, send returns a CompletableFuture; older APIs may differ.

### 10.2. Consumer with @KafkaListener

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderConsumer {

    private final BillingApplicationService billing;

    public BillingOrderConsumer(BillingApplicationService billing) {
        this.billing = billing;
    }

    @KafkaListener(
        topics = "orders.order-placed.v1",
        groupId = "billing-service"
    )
    public void onOrderPlaced(OrderPlacedEvent event) {
        billing.startBilling(event);
    }
}
~~~

This consumer is only a skeleton. In a real application, determine:

- When the listener container commits offsets.
- Which exceptions retry and which go to the DLQ.
- Whether database side effects are idempotent.
- Whether the consumer can process multiple partitions concurrently.
- How invalid message schemas are handled.
- How consumer shutdowns/rebalances mid-processing can cause redeliveries.

## 11. Configuring Spring AMQP with RabbitMQ

Maven dependency:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Example config:

~~~yaml
spring:
  rabbitmq:
    host: \${RABBITMQ_HOST:localhost}
    port: \${RABBITMQ_PORT:5672}
    username: \${RABBITMQ_USERNAME:app}
    password: \${RABBITMQ_PASSWORD:local-only}
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        concurrency: 2
        max-concurrency: 8
~~~

Default credentials are only for local examples; production uses a secret manager, TLS, network restrictions, and dedicated users/vhosts. prefetch affects how many messages the broker delivers ahead to a consumer; high values can raise throughput yet increase in-flight messages and load imbalance when processing times vary.

### 11.1. Declaring Exchanges, Queues, and Bindings

~~~java
import org.springframework.amqp.core.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CommerceRabbitConfig {

    @Bean
    TopicExchange commerceEventsExchange() {
        return ExchangeBuilder
                .topicExchange("commerce.events")
                .durable(true)
                .build();
    }

    @Bean
    Queue billingOrderPlacedQueue() {
        return QueueBuilder
                .durable("billing.order-placed")
                .build();
    }

    @Bean
    Binding billingOrderPlacedBinding(
            Queue billingOrderPlacedQueue,
            TopicExchange commerceEventsExchange) {
        return BindingBuilder
                .bind(billingOrderPlacedQueue)
                .to(commerceEventsExchange)
                .with("orders.placed");
    }
}
~~~

Production needs dead-letter exchanges/queues, TTLs, max lengths, or overflow behaviors per policy; topology can be managed via IaC/operators instead of letting every service auto-declare resources with broad permissions. Queues and exchanges must have ownership, retention/expiry, and cleanup policies.

### 11.2. Publishing with RabbitTemplate

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderRabbitPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderRabbitPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(OrderPlacedEvent event) {
        rabbitTemplate.convertAndSend(
                "commerce.events",
                "orders.placed",
                event,
                message -> {
                    message.getMessageProperties()
                           .setMessageId(event.eventId());
                    message.getMessageProperties()
                           .setContentType("application/json");
                    return message;
                }
        );
    }
}
~~~

To know whether the broker received a message, enable publisher confirms and handle returned messages when mandatory routing is active; convertAndSend returning does not prove the message routed to the intended queue. Confirm/return callback setups vary by Spring AMQP version and connection factory.

### 11.3. Consumer with @RabbitListener

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingRabbitConsumer {

    private final BillingApplicationService billing;

    public BillingRabbitConsumer(BillingApplicationService billing) {
        this.billing = billing;
    }

    @RabbitListener(queues = "billing.order-placed")
    public void onOrderPlaced(OrderPlacedEvent event) {
        billing.startBilling(event);
    }
}
~~~

With manual ACK, the listener should ACK after the business transaction completes and explicitly decide reject/requeue/DLQ rules. With container-managed acknowledgment, transaction/error handler configs must match semantics. Never ACK before side effects commit if you want the broker to redeliver on processing failures.

## 12. Delivery Semantics: At-Most-Once, At-Least-Once, Exactly-Once

### 12.1. At-Most-Once

Messages may be lost but are never redelivered once the consumer commits/acks per those semantics. Suitable for certain telemetry or droppable signals; unsuitable for critical business events if losing events is unacceptable.

### 12.2. At-Least-Once

Messages are redelivered until the broker records an ACK/offset commit per policy. Consumers may process the same event multiple times if crashes/rebalances occur or ACKs/commits fail to complete.

This is the common choice for business messaging because avoiding message loss takes priority, though it requires **idempotent** consumers.

### 12.3. Exactly-Once

Distinguish the scope:

- A broker may support exactly-once processing within certain Kafka-transactional flows between Kafka inputs and Kafka outputs.
- That does not automatically create an atomic transaction across PostgreSQL, an email provider, a payment gateway, or external APIs.
- When a consumer commits to the DB and crashes before committing offsets, the message can be redelivered.
- An external provider may have processed a request despite a client timeout.

Therefore, the practical target is usually **at-least-once delivery + idempotent business effects + clear transaction boundaries**. If an exactly-once business outcome is required, use idempotency keys, unique constraints, transactional state, and domain-level reconciliation.

## 13. The Dual-Write Problem Between Database and Broker

A producer often has to do two things:

1. Write business data to the database.
2. Publish an event to the broker.

Two operations across two different systems are not naturally atomic:

~~~text
BEGIN DB
  UPDATE orders
COMMIT

PUBLISH OrderPlaced
~~~

If the process dies after DB commit yet before publish, the order exists without consumers knowing. If published first and the DB rolls back, consumers process an event with no corresponding business state.

This is the **dual-write problem**.

### 13.1. Transactional Outbox

Write the business row and an outbox row inside the same database transaction:

~~~text
Order Service
   |
   v
BEGIN TRANSACTION
   |
   +--> INSERT/UPDATE orders
   |
   +--> INSERT outbox(event_id, type, payload, created_at)
   |
COMMIT
   |
   v
Outbox Relay / CDC
   |
   v
Broker
   |
   v
Consumers
~~~

If the transaction rolls back, neither the business change nor the outbox event exists. Once committed, the relay can publish even after an outage.

PostgreSQL schema example:

~~~sql
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(200) NOT NULL,
    aggregate_version BIGINT,
    event_type VARCHAR(200) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_event (occurred_at)
    WHERE published_at IS NULL;
~~~

Write in the same transaction:

~~~sql
BEGIN;

UPDATE orders
   SET status = 'PLACED',
       version = version + 1
 WHERE order_id = :order_id
   AND status = 'DRAFT';

-- Write the event only if the UPDATE succeeded for exactly one record.
INSERT INTO outbox_event (
    event_id, aggregate_type, aggregate_id,
    aggregate_version, event_type, schema_version,
    payload, occurred_at
) VALUES (
    :event_id, 'Order', :order_id,
    :new_version, 'OrderPlaced', 1,
    :payload, now()
);

COMMIT;
~~~

This is conceptual SQL; placeholders are bound by the application/driver. Check the updated row count and actual version before inserting the event. Do not emit an OrderPlaced event if the transition was invalid or the update failed.

### 13.2. Relays and CDC

An outbox relay can poll in batches or read CDC from WAL/binlog:

- Polling is simple to understand, but needs row locking/claiming, batch sizing, and cleanup.
- CDC offers lower latency and reduces polling, but requires connectors, offsets, schema handling, and CDC operations.
- Both can republish events after crashes; consumers still need deduplication.
- Never delete outbox rows before proof of successful publish per protocol.
- Monitor the age of the oldest unpublished row and per-producer backlog.

Transactional outbox reduces dual-write risks, yet does not guarantee an event reached every consumer or was processed successfully.

## 14. Consumer Idempotency

Suppose Billing Service receives OrderPlaced, creates an invoice in the DB, and crashes before committing its Kafka offset. On restart, the event is redelivered. If the consumer creates a new invoice each time, duplicate invoices are generated.

Use eventId and a unique constraint:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Inside one transaction:

~~~text
BEGIN

INSERT processed_messages(consumer_name, event_id)
  ON CONFLICT DO NOTHING

if insert did not occur:
    COMMIT and acknowledge duplicate
else:
    create invoice / update billing state
    COMMIT
    acknowledge message
~~~

Key point: inserting the dedup marker and applying business side effects must happen in the **same transaction** if targeting the same database. If the marker commits first and the business update fails, redelivery could treat the message as a duplicate even though the side effect never occurred.

### 14.1. Business-Level Idempotency Keys

Beyond eventId, a command may need idempotency keys like paymentAuthorizationId or reservationRequestId. Two distinct events can occasionally represent the same business intent; deduplicating by eventId alone is insufficient.

Examples:

- AuthorizePayment must use a stable idempotency key for that logical attempt.
- ReserveInventory must control reservations per order/line item.
- SendEmail may need a delivery key per notification purpose and recipient.
- CreateInvoice needs a unique constraint per order/payment reference.

Do not use orderId as the key for every action if an order can legitimately have multiple payment/refund attempts.

## 15. Committing Offsets and ACKing at the Right Time

### Kafka

With listener containers, understand AckMode and transaction behavior:

- Committing before business side effects risks losing messages if processing fails after commit.
- Committing after side effects allows duplicates if the process dies between steps.
- Idempotent consumers handle those duplicates.
- Batch listeners must define how an error on one record affects committing other records.
- Rebalances can occur mid-processing; handlers must be fast enough and handle cancellation/shutdown properly.

Never enable auto-commit by default and assume messages are processed properly. Container configuration must match the application's transactions.

### RabbitMQ

- Manual ACK lets the consumer confirm after processing finishes.
- basic.reject/basic.nack with requeue can cause tight loops on persistently failing messages.
- Immediate continuous requeue creates hot loops and stalls queue progress.
- Prefetch caps in-flight messages.
- Dead-letter routing requires configured queues/exchanges and policies.
- If a consumer channel/connection dies before ACK, the broker can redeliver messages.

Regardless of broker, the rule stands: **business side effects must be durable before confirming processing**, and duplicates must be safe.

## 16. Retries: Transient vs. Permanent Errors

Not every exception should be retried.

| Error Type | Example | Handling Approach |
|---|---|---|
| Transient | Database connection reset, brief timeout, temporary broker dependency error | Bounded retry with backoff |
| Throttling | HTTP 429, provider rate limit | Respect Retry-After, reduce concurrency |
| Permanent/business | Order already cancelled, invalid transition | Do not retry infinitely; record business outcome |
| Invalid message | Malformed JSON/schema, missing required field | Quarantine/DLQ and investigate producer |
| Authorization | Consumer lost access permissions | Stop tight retries, alert, and fix IAM |
| Prolonged dependency outage | Database/third party unavailable | Backoff, circuit breaker, pause/hold when appropriate |

### 16.1. Exponential Backoff and Jitter

Illustrative growing wait times:

~~~text
attempt 1: 1 s
attempt 2: 2 s
attempt 3: 4 s
attempt 4: 8 s
attempt 5: 16 s
...
~~~

Cap maximum delay and add jitter so multiple consumers do not retry in lockstep. Numbers must follow SLAs/deadlines rather than one fixed schedule for every message type.

Retries need:

- Maximum attempts or maximum elapsed time.
- Backoff with jitter.
- Per-call timeouts for dependencies.
- Retry budgets and concurrency limits.
- Exception classification.
- Idempotency for side effects.
- Metrics for attempt counts and retry age.
- A path to DLQ/quarantine.
- Controlled replay procedures.

Do not retry all 5xx errors infinitely; doing so can push an overloaded downstream further down.

## 17. Dead-Letter Queues and Poison Messages

A message that cannot be processed after allowed retries can move to a **dead-letter queue (DLQ)** or quarantine store. A DLQ is for investigation, not a trash bin to ignore.

Store:

- Original event/message ID.
- Original topic/queue/routing key.
- Consumer name and version.
- Failure category and redacted exception class.
- First/last failure times, attempt count.
- Correlation/causation references.
- Schema version and producer revision if available.
- Replay status and the operator/process performing the replay.

Never store stack traces containing secrets or unnecessary sensitive payloads. If payloads contain PII, the DLQ must also have matching access/retention controls.

### 17.1. DLQ Replay

Before replaying:

1. Confirm the root cause has been fixed.
2. Verify schema and consumer version compatibility.
3. Check whether side effects already occurred before the message hit the DLQ.
4. Verify the idempotency/dedup store still retains necessary markers.
5. Select a single message or a bounded batch.
6. Audit the replay operation and actor.
7. Monitor outcomes, duplicates, and business invariants.
8. Be ready to halt the batch if new errors appear.

Do not replay an entire DLQ during peak traffic with a single unbounded command; the backlog can overload databases or providers.

## 18. Ordering and Partitioning

Some domains require ordering per aggregate:

~~~text
Order 7812:
  v18 OrderPlaced
  v19 PaymentAuthorized
  v20 OrderConfirmed
  v21 ShipmentCreated
~~~

If OrderConfirmed arrives before PaymentAuthorized, consumers can apply an invalid state transition.

### Kafka

- Pick the message key as the aggregate ID so events for the same aggregate land in the same partition.
- One partition is processed by only one consumer within a consumer group at a time.
- More partitions increase parallelism, yet ordering holds only per partition.
- Changing partition counts can shift keys between partitions; evaluate ordering during transitions.
- Ordering is not guaranteed across different partitions.

### RabbitMQ

- A queue preserves enqueue ordering at the broker level, yet multiple consumers, prefetch, requeues, and redeliveries can alter completion order.
- If strict ordering is required, limit concurrency per queue/key or shard queues by aggregate.
- One slow consumer can throttle throughput if forced into serial processing.

### 18.1. Consumer-Side Version Checks

Consumers can store lastProcessedVersion for an aggregate. When receiving an event:

- version == last + 1: process next.
- version <= last: duplicate/old event; handle per policy.
- version > last + 1: gap detected; hold/retry or trigger reconcile/snapshot.

This is conceptual logic. If certain event types do not increment versions or span multiple aggregates, define appropriate sequence semantics. Never silently drop events with a version gap, as that can lose a business transition.

## 19. Sagas and Multi-Service Workflows

A process like ordering can span multiple local transactions:

~~~text
Order Service
  |
  | OrderPlaced
  v
Inventory Service
  | reserve stock
  | InventoryReserved / InventoryRejected
  v
Payment Service
  | authorize payment
  | PaymentAuthorized / PaymentDeclined
  v
Order Service
  | confirm or cancel order
  v
Notification
~~~

This is a **Saga**: each service commits a local transaction and emits the next event/command. If a step fails, the workflow may require compensating actions such as releasing reservations or voiding authorizations.

Brokers carry messages between steps, yet Sagas need:

- State machine/workflow owner.
- Correlation IDs and command IDs.
- Per-step timeouts.
- Idempotency and deduplication.
- Compensation semantics.
- Handling UNKNOWN state when external providers time out.
- Reconciliation when callbacks/events are lost or delayed.
- End-to-end auditing and observability.

Do not assume compensation is always a true rollback. For instance, a captured payment may require a refund; this is a new transaction with side effects, not erasing capture history.

## 20. Spring Kafka: Retries and Error Handling

Spring Kafka provides listener containers and error handlers for failures. Exact APIs/configs vary across versions; below is an illustrative example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.util.backoff.ExponentialBackOffWithMaxRetries;

@Configuration
public class KafkaErrorConfig {

    @Bean
    DefaultErrorHandler kafkaErrorHandler() {
        var backOff =
            new ExponentialBackOffWithMaxRetries(4);

        backOff.setInitialInterval(1_000L);
        backOff.setMultiplier(2.0);
        backOff.setMaxInterval(10_000L);

        return new DefaultErrorHandler(backOff);
    }
}
~~~

This demonstrates defining retry backoff; production requires configuring recoverers/DLTs, exception classification, deserialization failures, non-retryable exceptions, listener container factories, and transactional behavior. Never retry permanent validation failures like transient errors.

### 20.1. Dead-Letter Topics

In Kafka, a dead-letter topic might be named:

~~~text
orders.order-placed.v1
orders.order-placed.v1.DLT
~~~

Define who can publish/consume the DLT, retention, alerts, and replay tooling. A DLT is not automatically created or safely operated just because the error handler knows the topic name; topic ACLs, partitions, replication, and lifecycles must be managed.

### 20.2. Deserialization Errors

If JSON fails to deserialize into a Java class, the listener method may never be invoked. Handle errors at the deserializer/error-handler layer and capture raw messages under proper access controls for investigation. Never let a schema-invalid message stall a consumer group forever without alerting.

## 21. Spring AMQP: ACK, Reject, and Dead-Lettering

A manual-acknowledgment consumer can be written as:

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderRabbitListener {

    private final BillingApplicationService billing;

    public OrderRabbitListener(BillingApplicationService billing) {
        this.billing = billing;
    }

    @RabbitListener(queues = "billing.order-placed")
    public void consume(
            OrderPlacedEvent event,
            Message message,
            Channel channel) throws Exception {

        long tag = message.getMessageProperties()
                           .getDeliveryTag();

        try {
            billing.startBillingIdempotently(event);
            channel.basicAck(tag, false);
        } catch (PermanentMessageException ex) {
            channel.basicReject(tag, false);
        } catch (Exception ex) {
            channel.basicNack(tag, false, false);
        }
    }
}
~~~

This illustrates manual ACK. basicReject(..., false) or basicNack(..., false, false) routes to a DLX only if the queue has dead-letter configuration; otherwise, messages can be dropped per broker semantics. For transient errors, this example needs a separate retry strategy rather than immediately sending every error to the DLQ. Never use infinite requeue=true without delays/backoff.

### 21.1. Delayed Retries

RabbitMQ can implement retries via TTL + dead-letter routing or a delayed-message plugin depending on environment. Check:

- How many times does a message return to the original queue?
- How is the retry count header managed?
- Do retry queues have bounds and a final DLQ?
- How is message ordering affected?
- Can TTL expiration create bursts when many messages expire together?
- Is the plugin/version supported by your organization?

Do not assume plugins are available on every managed broker. If unsupported, use explicitly configured retry queues or separate retry orchestration.

## 22. Transactions in Consumers

Suppose a consumer writes to the database and ACKs a message. There is no default atomic transaction covering both the DB and the broker ACK.

A safe flow is typically:

~~~text
Receive message
    |
    v
BEGIN DB TRANSACTION
    |
    +--> insert processed event ID
    |
    +--> apply business state change
    |
COMMIT DB
    |
    v
ACK / commit offset
~~~

If a crash occurs after DB commit yet before ACK, the broker may redeliver; the idempotency marker prevents the next run from repeating side effects. If ACK/offset commits before DB commit, crashes can lose messages before business updates finish.

Some platforms support transactions across broker inputs/outputs or chained transaction managers, yet **they do not cover external databases and all side effects by default**. Verify exact transaction managers, isolation, offset commits, and failure scenarios.

### 22.1. Do Not Hold DB Transactions Open While Calling Slow External Providers

Calling a Payment Provider inside a DB transaction can hold connections/locks too long. Usually it is better to:

1. Record PAYMENT_PENDING state and idempotency key.
2. Commit the local transaction.
3. Call the provider via a workflow/worker with timeouts.
4. Record the outcome in another transaction.
5. Handle callbacks/timeouts/reconciliation.
6. Emit outcome events via outbox.

Design depends on business semantics; do not turn a broker consumer into a prolonged distributed transaction.

## 23. Correlation, Tracing, and Logging

Messages should carry metadata to connect workflows:

- eventId: logical message identifier.
- correlationId: links the business workflow.
- causationId: command/event that directly produced this event.
- traceparent: W3C trace context when instrumentation supports it.
- producer: owning domain/service.
- schemaVersion: contract version.
- aggregateId/aggregateVersion: entity and sequence.

Logs can record:

~~~text
eventId=evt-01
eventType=OrderPlaced
consumer=billing-service
correlationId=checkout-882
outcome=SUCCEEDED
processingMs=34
~~~

Do not log full payloads containing PII or secrets. Do not use eventId, orderId, or userId as high-cardinality metric labels; use access-controlled traces/logs for specific lookups. traceparent connects traces but is not authentication proof.

### 23.1. Essential Metrics

| Metric | Meaning |
|---|---|
| messages_published_total | Messages sent by producer |
| publish_failures_total | Publish failures |
| consumer_messages_total{outcome} | Consume success/duplicate/fail |
| consumer_processing_duration | Processing duration |
| consumer_lag | Offset/stream lag or backlog |
| queue_depth | Messages waiting in queue |
| oldest_message_age | Age of oldest unprocessed message |
| retry_attempts_total | Retries by cause |
| dead_letter_total | Messages sent to DLQ |
| outbox_pending_total | Unpublished outbox items |
| outbox_oldest_age | Age of oldest outbox event |
| duplicate_events_total | Duplicates blocked |
| schema_rejections_total | Messages failing contract checks |

Metric names are illustrative. Labels must be bounded—never raw message keys, user IDs, emails, or payloads. For Kafka, consumer lag is normally measured by group/topic/partition; for RabbitMQ, queue depth and unacked messages provide distinct signals.

## 24. Broker and Message Security

Brokers can store business data for extended durations, so protect them like a data platform.

- TLS between producers/consumers and brokers.
- Authentication via workload identity, SASL, client certificates, or platform-supported mechanisms.
- ACLs per topic/queue/exchange and publish/consume/configure actions.
- Separate credentials per service/environment.
- Do not grant broker admin rights to runtime consumers.
- Never put secrets in message headers/payloads.
- Classify PII and encrypt payloads when policy requires.
- Cap message sizes, rates, and retention.
- Protect DLQ/replay tools with access audits.
- Manage schema registry permissions.
- Rotate credentials/certificates and verify consumer refresh behavior.
- Never trust self-declared producer names or tenant IDs without checking authenticated identities.

### 24.1. Multi-Tenant Isolation

If topics hold multi-tenant data, define:

- Which tenants may publish events?
- Which consumers may read which tenants?
- Does partitioning/keying leak patterns or create hot tenants?
- Do DLQs mix cross-tenant data?
- Do replay APIs enforce tenant scoping?
- Do schemas/retention comply with data residency?

Simply adding tenantId to payloads does not establish isolation. Authorization must be enforced by broker ACLs or application-level policies at the right boundaries.

## 25. Designing Safe and Concise Payloads

Messages should hold sufficient data for consumers to fulfill the contract. Two common strategies:

### Event-Carried State Transfer

Events include a compact snapshot of fields consumers need. Advantage: consumers avoid calling producers back for every field; drawback: larger payloads and potential staleness.

### Reference-Based Events

Events carry only entity IDs/versions, and consumers call APIs or read models. Advantage: small payloads and less duplicated data; drawback: consumers depend on producer availability/auth, and data may have changed by the time the consumer reads.

Hybrid approaches work too: carry references/versions alongside key facts captured when the event occurred. For instance, OrderPlaced should retain the finalized amount/currency per contract if consumers need the transaction values as of placement rather than querying live prices later.

Never issue tokens letting consumers call APIs impersonating the producer. Use the consumer's own workload identity and distinct authorization.

## 26. Consumer Concurrency and Backpressure

Adding more consumers does not always raise throughput:

- Kafka: max parallelism of a consumer group is capped by partition count; extra consumers sit idle.
- RabbitMQ: too many consumers raise concurrency yet can overwhelm DBs/downstreams.
- Database connection pools and provider rate limits can bottleneck throughput.
- Long message processing can exceed max.poll.interval.ms or trigger ACK timeouts depending on broker.
- High prefetch increases in-flight messages and can hurt fairness.
- Rebalances/requeues can generate duplicates.
- A hot key or hot partition bottlenecks throughput.

Bound concurrency to downstream capacity rather than max Pod replicas. Backpressure tools include pausing partitions, lowering consumer concurrency, rate limiting, or letting broker backlogs grow within retention/capacity limits.

### 26.1. Batch Consumption

Batch listeners reduce overhead yet add complexity:

- If one record in a batch fails, how are the rest committed/ACKed?
- Could retrying the whole batch duplicate side effects?
- Per-event idempotency is required.
- Bound batch sizes and processing durations.
- Batches must preserve ordering when business rules require it.

Do not adopt batching solely for benchmark throughput if failure recovery has not been designed.

## 27. Message Size, Retention, and Throughput

Large messages increase network, memory, disk, replication, and serialization overhead. Avoid pushing large binaries/documents or entire entity graphs through a broker when they can live in object storage with a reference/version/checksum sent in the message.

Design for:

- Maximum payload size.
- Compression and CPU cost.
- Retention per event type and consumer needs.
- Replication factor/quorum/durability.
- Queue TTLs, max lengths, and overflow policies.
- Disk capacity and alert thresholds.
- Partition/queue counts.
- Network bandwidth and cross-zone costs.
- Backup/recovery and replay windows.
- Schema registry retention.

Long retention aids replays yet increases cost and exposure of sensitive data. For events with PII, plan deletion/correction policies and how replays handle data requested for deletion.

## 28. Testing Producers and Consumers

### 28.1. Unit Tests

Producer/domain mapping:

- Emits events only after valid business transitions.
- Correct event type, schema version, amount/currency, and aggregate version.
- No unauthorized sensitive fields in payloads.
- Unique Event ID per logical emission.
- Accurate correlation/causation propagation.

Consumer:

- Handles success and duplicates.
- Retries transient errors per policy.
- Does not retry permanent errors infinitely.
- Routes invalid schemas to quarantine/DLQ.
- Handles old/new event versions per contract.
- Detects ordering/version gaps.
- Ensures side effects are idempotent.

### 28.2. Integration Tests

- Producer sends to a real/testcontainer broker and consumer receives it.
- Compatible serialization/deserialization.
- Kafka keys route to expected partitions, or Rabbit routing keys reach target queues.
- ACKs/offset commits occur at intended boundaries.
- Retries/DLQs function properly.
- Outbox commits and relay publishes.
- Duplicate deliveries do not repeat business side effects.
- Consumer restarts/rebalances do not lose messages.
- Broker outages and reconnects behave cleanly.
- New schema versions run against old consumers per compatibility matrix.

### 28.3. Contract Tests

Producers and consumers can be verified independently using a schema registry or contract artifacts. Check:

- Required/optional fields.
- Enum evolution.
- Default/null semantics.
- Field units and meanings.
- Event ordering/aggregate versions.
- Consumer handling of unknown fields.
- Producers not removing fields before consumers migrate.

Do not test only that JSON parses cleanly; verify business semantics.

## 29. Failure and Recovery Testing

Broker integration suites should exercise:

1. Producer crash after DB commit yet before relay.
2. Relay publishes successfully yet crashes before marking the outbox row.
3. Consumer crash after DB commit yet before ACK/offset commit.
4. Broker leader/node failover.
5. Consumer disconnect mid-processing.
6. Duplicate events and out-of-order events.
7. Un-deserializable poison messages.
8. Downstream database/provider timeouts.
9. Full DLQs or expired retention.
10. Consumer group scale-up/down and rebalances.
11. Unreachable schema registry.
12. Expired certificates/credentials.
13. Backlogs growing faster than processing rate.
14. Large batch replays during high production traffic.

Verify business outcomes: no lost orders, no duplicate charges, non-negative reservations, no unintended duplicate emails, and every pending state has a reconciliation path.

## 30. Local Development with Testcontainers

Testcontainers can launch temporary brokers in integration tests instead of mocking everything. Kafka example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.kafka.core.KafkaTemplate;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class OrderEventIntegrationTest {

    @Container
    static KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.6.1")
        );

    @Autowired
    KafkaTemplate<String, OrderPlacedEvent> kafkaTemplate;

    @Test
    void publishesOrderPlacedEvent() {
        // Test configuration must inject bootstrap servers
        // from kafka.getBootstrapServers() before context startup.
        // Send event and assert consumer/sink receives matching contract.
    }
}
~~~

This is a skeleton, not a complete test: bootstrap servers must be wired via @DynamicPropertySource or an equivalent mechanism **before the Spring context initializes**; the image version must match Testcontainers and your environment. Do not treat illustrative snippets as executed tests.

With RabbitMQ, use the Testcontainers RabbitMQ module or an organization-approved container image. Integration tests should verify exchanges/queues/bindings, ACKs, DLQs, and retry semantics.

### 30.1. Limitations of Mocking Brokers

Mocking KafkaTemplate/RabbitTemplate helps unit-test mapping and code-level error handling, yet cannot verify partitions, offsets, ACKs, routing, serialization, rebalances, or broker failures. Maintain integration tests with real/containerized brokers for critical semantics.

## 31. Deploying and Upgrading Consumers Safely

Consumers may need to roll out separately from producers:

- Rolling deployments run old and new versions simultaneously.
- New events can hit old consumers during rollouts.
- Consumer groups rebalance when instances scale up/down.
- Schema registry compatibility must match deployment order.
- Partition assignments can shift.
- DLQ/retry policy updates can alter semantics.

A generally safer rollout order:

1. Deploy consumers capable of reading both old and new schemas.
2. Verify consumer group stability and healthy lag.
3. Deploy producers emitting the new schema.
4. Monitor errors, lag, DLQs, and business outcomes.
5. After the deprecation window, drop support for the old schema.
6. Clean up old topics/queues once no consumers remain and retention/replay needs end.

For incompatible changes, create a new topic/version or bridge adapter. Never deploy new producers before consumers if old consumers fail to parse new payloads.

## 32. Operating Kafka in Production

Topics requiring clear ownership:

- Topic partitions and replication factors.
- min.insync.replicas, producer acks, and idempotence.
- Time/size retention and cleanup policies.
- Consumer groups, offset resets/replays, and lag alerts.
- Partition skew/hot keys.
- Broker disk/network/CPU.
- Under-replicated partitions and ISR health.
- ACLs/SASL/TLS, certificate rotation.
- Schema Registry availability/compatibility.
- Protocol/broker version upgrades.
- Backup/restore or cross-cluster replication if required.
- Capacity planning and quotas.

For example, producer acks=all combined with replication/quorum policies improves durability, yet does not protect everything if topic replication and min.insync.replicas are misconfigured. Understand end-to-end durability configuration rather than a single property.

## 33. Operating RabbitMQ in Production

Monitor:

- Queue depth and oldest message age.
- Unacked messages and consumer utilization.
- Publisher confirms/returns.
- Connection/channel counts.
- Memory/disk alarms.
- Node/cluster health and quorum queue status.
- Queue TTLs, DLXs, max lengths, and overflows.
- Redelivery/requeue rates.
- Consumer prefetch/concurrency.
- Users/vhosts/permissions and TLS.
- Federation/shovels if used.
- Upgrades, definition backups, and recovery plans.

Quorum queues have distinct durability/replication semantics; never assume classic queues and quorum queues share failure behavior. Select queue types based on durability, performance, topology, and RabbitMQ version.

## 34. Broker Outages and Degraded Modes

When brokers fail, producers/consumers need clear behavior:

- Producers with outboxes can keep committing business transactions if outbox capacity and policies allow; backlogs must have limits/alerts.
- Producers without outboxes may lose events or must fail requests; decide per business semantics.
- Consumers pause while brokers buffer messages within retention/queue limits.
- Downstreams should avoid retry storms when brokers recover.
- Upon broker recovery, rate-limit replay/backlog processing.
- Messages lost to expired retention or queue overflows require reconciliation workflows.
- Service health should distinguish degraded messaging from total process unhealthiness.

Do not let "broker down" automatically turn every API into 500 if business actions can be durably recorded in DB/outbox. Conversely, never return success if the business contract requires broker confirmation before durable handoff exists.

## 35. Organizational Security, Schemas, and Governance

To prevent a message broker from turning into data leaks or integration spaghetti:

- Every event type has an owner and documentation.
- Producers publish only to authorized topics/queues.
- Consumers read only required resources.
- Schema registry enforces registration/read permissions by ownership.
- Events carry data classification and retention policies.
- CI enforces contract compatibility gates.
- Deprecation windows and consumer inventories exist.
- Audits track ACL, topology, schema, and replay changes.
- Quotas/limits stop a buggy producer from flooding billions of messages.
- Naming conventions follow domain/environment standards.
- Prevent arbitrary services from writing into shared topics like an ungoverned database table.

### 35.1. Event Catalog

An event catalog should specify:

| Field | Example |
|---|---|
| Event type | OrderPlaced |
| Owner | order-service |
| Topic | orders.order-placed.v1 |
| Schema | JSON Schema v1 |
| Meaning | Order committed in new state |
| Key | orderId |
| Consumers | billing, inventory, analytics |
| Retention | Per event class policy |
| PII classification | Internal, no raw addresses |
| Compatibility | Additive optional fields |
| Replay policy | Controlled, idempotent |
| Support | Owning team/on-call |

Catalogs help developers discover existing events and avoid inventing duplicate ones. They also track consumer inventories prior to deprecating versions.

## 36. Process for Designing an Integration Event

**Step 1 — Identify the business fact.** What actually happened, when, and which domain owns it?

**Step 2 — Identify consumers and use cases.** Who needs to know? What data do they need? Is fan-out or a single command queue needed?

**Step 3 — Choose semantics.** Kafka log or Rabbit queue/routing? What replay, ordering, retention, and consumer groups are required?

**Step 4 — Define the contract.** Event ID, type, schema version, aggregate version, timestamps, correlation/causation, and payload allowlist.

**Step 5 — Choose serialization/schema management.** JSON/Avro/Protobuf, schema registry, compatibility rules.

**Step 6 — Guarantee publishing.** Transactional outbox or proven atomic handoff; handle publish confirms and retries.

**Step 7 — Design consumers.** Idempotency, transactions, ACKs/offsets, concurrency, ordering, and side effects.

**Step 8 — Design failure handling.** Retries/backoff, permanent errors, DLQs, replays, poison messages, and outage behaviors.

**Step 9 — Security.** Identity, ACLs, TLS, tenant scoping, payload classification, and retention.

**Step 10 — Observability.** Publish/consume latencies, lag, backlogs, outbox, retries, DLQs, correlation, and business outcomes.

**Step 11 — Test.** Contracts, integration, duplicates, crash windows, replays, failovers, and load.

**Step 12 — Operate.** Ownership, runbooks, capacity, upgrades, recovery, deprecation, and support.

## 37. End-to-End Example: OrderPlaced to Billing Service

Suppose Order Service persists an order and Billing Service must start invoicing.

### Producer Side

1. Client sends create-order command.
2. Order Service authenticates and checks domain rules.
3. One transaction records the new order version and outbox event.
4. Transaction commits.
5. Outbox relay publishes the event with eventId, orderId key, and aggregate version.
6. Broker confirms per durability config.
7. Relay marks published; crashes can repeat delivery, so consumers deduplicate.

### Consumer Side

1. Billing receives the event.
2. Validates schema/version and tenant scope.
3. Begins a DB transaction.
4. Inserts (consumerName, eventId) into the processed table.
5. If duplicate, exits safely.
6. If new, creates the billing record with a unique order reference.
7. Commits the DB transaction.
8. ACKs/commits offset.
9. On transient failures, retries with backoff; permanently invalid events move to DLQ.
10. Emits InvoiceCreated via Billing's outbox if downstream notification is needed.

### Things to Verify

- Order DB commits always have corresponding outbox rows.
- Billing never creates duplicate invoices upon redelivery.
- Event versions are respected when multiple states arrive back-to-back.
- Broker outages do not lose order events.
- DLQs have owners and replay procedures.
- Metrics report outbox age, consumer lag, and invoice completion.
- No raw customer PII or unnecessary secrets appear in messages.

## 38. Common Mistakes

1. **Calling the broker before committing the database:** consumers can process events for rolled-back transactions.
2. **Committing the database then publishing directly:** crashes between steps lose events.
3. **Assuming the broker delivers once:** redeliveries/replays are normal under many configurations.
4. **Lacking idempotency:** duplicate messages create duplicate invoices/payments/reservations.
5. **ACKing before side effects:** crashes post-ACK lose work.
6. **Retrying every exception infinitely:** poison messages and dependency outages wedge queues.
7. **Immediate requeue without delay:** creates hot loops burning CPU/network.
8. **Having no DLQ owner:** failed messages sit there forever.
9. **Replaying without checking side effects:** creates duplicate transactions or notifications.
10. **Using timestamps instead of aggregate versions:** out-of-order events corrupt state.
11. **Putting all event types in one topic:** muddles ownership, retention, and consumer semantics.
12. **Using ORM entities as payloads:** couples contracts to internal schemas and leaks data.
13. **Breaking schemas for old consumers:** deploying producers ahead of consumers causes widespread failures.
14. **Failing to distinguish events and commands:** obscures action ownership and outcome semantics.
15. **Making unbounded synchronous calls inside consumers:** backlogs grow when downstream slows.
16. **Scaling consumer concurrency unboundedly:** overloads databases/providers.
17. **Ignoring lag/oldest message age:** user flows stall while producer APIs look green.
18. **Neglecting credentials/ACLs:** any service can read/publish to any topic.
19. **Equating broker exactly-once with business exactly-once:** external side effects can still duplicate.
20. **Lacking an event owner/catalog:** duplicate event meanings, unclear deprecation authority.
21. **Not testing against a real broker:** mocks miss routing/offset/ACK/rebalance behaviors.
22. **Lacking retention/replay policies:** data lingers too long or expires before consumers recover.
23. **Ignoring outbox backlogs:** DB commits succeed yet events never reach consumers.
24. **Mishandling UNKNOWN state:** provider timeouts are wrongly assumed failed or succeeded.

## 39. Implementation Checklist

- [ ] Events/commands have clear business semantics and owners.
- [ ] Broker selected based on ordering, replay, routing, throughput, and operations.
- [ ] Topics/queues/exchanges have naming, ownership, retention, and ACLs.
- [ ] Contracts carry eventId, type, schemaVersion, timestamps, and aggregate versions where needed.
- [ ] Payloads are minimal, without secrets/PII beyond policy.
- [ ] Schema compatibility is checked in CI.
- [ ] Producer publishing is reliable; dual writes handled with outbox/CDC.
- [ ] Consumers are idempotent via event IDs and business idempotency keys.
- [ ] DB side effects commit prior to ACK/offset commit.
- [ ] Ordering/key/partition strategies match domain requirements.
- [ ] Retries have classification, backoff, jitter, bounds, and timeouts.
- [ ] DLQs have alerts, owners, retention, and replay runbooks.
- [ ] Consumer concurrency aligns with downstream capacity.
- [ ] Broker auth/TLS/ACLs and secret rotation are configured.
- [ ] Metrics cover publish/consume/lag/retry/DLQ/outbox.
- [ ] Traces/correlation present without secrets in headers.
- [ ] Integration tests run against real or containerized brokers.
- [ ] Tested duplicates, crash windows, out-of-order, failovers, and replays.
- [ ] Runbooks exist for broker outages, backlogs, schema errors, and credential expiry.
- [ ] Event catalog and deprecation policies exist.

## 40. Case Study Exercise

An e-commerce system has the flow:

~~~text
Order API
   |
   v
Order Service ---> PostgreSQL
   |
   +--> Broker
          |
          +--> Inventory Service
          |
          +--> Billing Service
          |
          +--> Notification Worker
~~~

Requirements:

- Orders must be persisted before notifying other services.
- Billing must never create duplicate invoices.
- Inventory must maintain proper ordering of changes for the same order.
- Notifications can lag a few minutes but must not send endlessly.
- The broker can lose connectivity for 10 minutes.
- New consumers must read older events during rollouts.
- Some messages contain sensitive customer information.

### Questions

1. Should OrderPlaced be an event or a command? Why?
2. Design topics/queues and keys/routing so consumers keep independent lifecycles.
3. How do you prevent losing events when the DB commits yet broker publishing fails?
4. If Billing crashes after creating an invoice yet before ACK, what happens?
5. Should eventId or orderId be used as the idempotency key per use case?
6. If OrderConfirmed arrives before PaymentAuthorized, what should the consumer do?
7. How should provider error retries use backoff/limits?
8. What metadata and replay controls does the DLQ need?
9. During a broker outage, can Order Service keep accepting orders? Which conditions decide?
10. How do you roll out schema v2 while v1 consumers are still running?
11. Which data is allowed in event payloads?
12. Which metrics signal early that business workflows are slowing even while producer APIs return 2xx?

### Self-Check Hints

- OrderPlaced is a fact that already happened; commands like ReserveInventory request a specific action.
- Each consumer group/queue has its own lifecycle and backlog; Kafka uses orderId keys when per-aggregate ordering is needed.
- Use a transactional outbox inside the same transaction as the order.
- Consumers use a processed event table/unique constraint inside the same transaction as invoice creation.
- Event IDs deduplicate delivery; business idempotency keys prevent the same intent from repeating side effects.
- Use aggregate versions and hold/retry/reconcile on gaps; never drop events merely for arriving out of order.
- Retries use error classification, timeouts, backoff, and DLQs; no infinite requeues.
- DLQs keep source, eventId, schema version, consumer version, attempt/failure category, and replay audits.
- If the outbox has capacity and policy allows, Order can commit alongside outbox during broker outages; alert on backlogs and enforce capacity limits.
- Consumers support both v1/v2 schemas before producers switch; deprecate once inventory proves no old readers remain.
- Include only essential fields; tokens, passwords, raw addresses, and PII must be stripped/encrypted per policy.
- Monitor oldest event age, consumer lag, workflow completions, DLQs, and outbox backlogs.

## 41. Practical Exercise: Building an Idempotent Consumer

Implement a consumer receiving PaymentAuthorized:

- Validate event schema and producer identity.
- Check whether eventId has already been processed.
- Verify valid payment/order state transitions.
- Persist payment authorization inside a transaction.
- Write OrderPaymentAuthorized to outbox in the same transaction if needed.
- Commit the database before ACKing/committing offsets.
- For duplicates, do not create a new authorization.
- For version gaps, record and reconcile per policy.
- For transient errors, perform bounded retries.
- For invalid payloads, route to DLQ with a safe reason code.

Minimum tests:

1. Sending the same event twice creates only one authorization.
2. Consumer crashing after DB commit yet before ACK does not trigger a second side effect.
3. DB rollback leaves no processed marker.
4. Malformed message schemas do not stall the consumer group indefinitely.
5. Out-of-order event versions are detected.
6. Broker outages do not leak or lose credentials.
7. DLQ replays after a fix do not double results.

## 42. Conclusion

Message brokers enable microservices to communicate asynchronously, decouple producers from consumers in time, absorb bursts, and distribute domain events to many teams. Yet brokers do not solve business correctness on their own: producers must emit events tied to reliable transactions, consumers must be idempotent, ordering must follow aggregates, and retries/DLQs/replays need explicit policies.

In Java and Spring, KafkaTemplate/@KafkaListener or RabbitTemplate/@RabbitListener streamline integration, though actual semantics depend on the broker, listener container, ACK/offset settings, transaction managers, and deployment configs. Design contracts and failure behaviors before writing listeners; use outbox to avoid dual writes, test duplicates/crashes/replays, protect payloads, and monitor lag through to business outcomes.

**Sound broker integration is judged by whether the right events are delivered and processed safely across failures, retries, deployments, and recovery**—not simply by whether producers can send messages or consumers log "received."