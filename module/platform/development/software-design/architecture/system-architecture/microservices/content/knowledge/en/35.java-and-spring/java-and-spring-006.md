# Implementing Outbox and Idempotent Consumers with Java and Spring

In a microservices architecture, a single business operation often needs to both update a database and notify other services. For example, Order Service confirms an order and emits an OrderConfirmed event so Inventory, Payment, Shipping, or Notification can continue processing.

If the application executes two independent operations:

    1. Save the order to PostgreSQL.
    2. Publish OrderConfirmed to Kafka/RabbitMQ.

then failures can occur between the two steps. The database commits successfully yet the broker never receives the event; or the broker receives the event yet the application crashes before learning the outcome. A local database transaction cannot automatically span a broker transaction and consumer side effects.

**Transactional Outbox** bridges the gap between committing business data and recording the intent to emit an event by persisting both within the same database transaction. A separate relay then forwards outbox records to the broker. Because the relay may resend messages when publish outcomes are uncertain, **consumers must process duplicates safely (be idempotent)** using event IDs, inbox/deduplication, business versions, and proper transaction boundaries.

This lesson presents how to implement an Outbox and safe consumers with Java, Spring Boot, Spring Data JPA/JDBC, PostgreSQL, and Kafka/RabbitMQ. The goal is to ensure committed business changes are emitted reliably, duplicate messages do not create duplicate business side effects, and transient errors recover without data loss.

## 1. The Dual-Write Problem

Suppose Order Service needs to create an order and emit an event:

    Client
      |
      v
    Order Service
      |
      +----> PostgreSQL: INSERT orders
      |
      +----> Kafka: publish OrderCreated
                    |
                    +--> Inventory
                    +--> Payment
                    +--> Notification

A naive implementation:

    @Transactional
    public Order createOrder(CreateOrderCommand command) {
        Order order = orderRepository.save(...);
        kafkaTemplate.send("orders", new OrderCreated(...));
        return order;
    }

The default @Transactional annotation manages transactions for the configured database transaction manager. The Kafka send call does not automatically become an atomic part of that PostgreSQL transaction.

There are two dangerous scenarios:

**Database commits, publish fails**

    DB commit order -> succeeds
    Broker publish   -> errors or times out

The order exists, yet Inventory/Payment never receive the event. Without a replay mechanism, the workflow stalls.

**Publish succeeds, database rolls back**

    Broker publish   -> succeeds
    DB transaction   -> rolls back

Consumers receive OrderCreated for a nonexistent order. This is a phantom event.

Whether publishing before or after commit, an error window remains. Putting the publish inside a @Transactional method does not merge two independent systems into a distributed transaction.

### 1.1. Why Not Just Use try/catch?

If publishing throws an error, the code can roll back the database; however, if the broker already accepted the message and the response was lost, the application does not know whether publishing succeeded. Rolling back the database still leaves the message on the broker.

If you commit the DB first and catch publish errors, the order still exists while the event is lost unless the intent to resend is stored durably.

The issue is not a missing try/catch. The issue is **lacking a single shared commit point** across two independent systems.

## 2. What Is the Transactional Outbox?

An outbox is a table in the same database as the business data. Within a local transaction, the application:

1. Updates the aggregate or business record.
2. Creates an outbox event containing event ID, aggregate ID, type, version, and payload.
3. Commits both together.

A relay reads unpublished outbox records and sends them to the broker.

    Order Service database
      +----------------------+
      | orders               |
      | outbox_events        |
      +----------------------+
               |
               | local DB transaction
               v
       Order + Outbox commit
               |
               v
         Outbox Relay
               |
               v
        Kafka / RabbitMQ
               |
          +----+----+
          v         v
      Inventory   Payment

If the transaction rolls back, neither the order nor the outbox event exists. If it commits successfully, the outbox event is stored durably and the relay can send it once the broker recovers.

**Outbox does not guarantee messages are published only once.** A relay can publish successfully yet crash before marking the record as sent. Upon restart, it can resend the same event. Consumers therefore need idempotency.

## 3. Components and Responsibilities

An Outbox design typically involves four components:

| Component | Responsibility |
| --- | --- |
| Business application service | Executes the use case, updates the aggregate, and creates the event in one transaction |
| Outbox table | Durably records event-emission intent alongside the business transaction |
| Relay/publisher | Reads unsent records, publishes, and updates statuses |
| Consumer/inbox | Receives messages, deduplicates, and safely updates business state |

**Producers** ensure events reflect committed changes. **Relays** handle transport per chosen delivery semantics. **Consumers** handle redeliveries, versions, transactions, and side effects.

Avoid cramming all logic into a single @Transactional method that writes the DB, sends to the broker, retries, sleeps, and handles errors. Separating transaction boundaries clarifies what has committed and what can safely re-run.

## 4. Designing the Outbox Table

An illustrative PostgreSQL schema:

    create table outbox_events (
        id uuid primary key,
        aggregate_type varchar(120) not null,
        aggregate_id varchar(200) not null,
        aggregate_version bigint,
        event_type varchar(160) not null,
        event_version integer not null,
        payload jsonb not null,
        headers jsonb,
        occurred_at timestamptz not null,
        created_at timestamptz not null default now(),
        published_at timestamptz,
        status varchar(20) not null default 'PENDING',
        attempts integer not null default 0,
        next_attempt_at timestamptz not null default now(),
        locked_by varchar(120),
        locked_until timestamptz,
        last_error_code varchar(100)
    );

    create index outbox_pending_idx
        on outbox_events (next_attempt_at, created_at)
        where published_at is null;

    create index outbox_aggregate_idx
        on outbox_events (aggregate_type, aggregate_id,
                          aggregate_version);

This is a reference schema; statuses, locks, and indexes should match your relay implementation. Some systems use only created_at/published_at; others add leases, retry schedules, partitions, and dead-letter states.

### 4.1. Column Meanings

- id: unique event ID, stable across all retries.
- aggregate_type: aggregate kind, e.g., Order.
- aggregate_id: ID of the order or root entity.
- aggregate_version: business version of the aggregate after the mutation.
- event_type: event name, e.g., OrderConfirmed.
- event_version: version of the event schema/contract.
- payload: consumer-needed data per contract.
- headers: metadata such as correlation ID, trace context, or safe tenant context.
- occurred_at: business occurrence timestamp per clock/transaction policy.
- created_at: timestamp when the outbox record was created.
- published_at/status: relay status.
- attempts/next_attempt_at: retry metadata.
- locked_by/locked_until: lease for the active worker.
- last_error_code: normalized error for investigation.

Do not serialize entire entities into payload. Include only fields consumers need, avoiding leaking PII, secrets, or internal implementation details.

### 4.2. UUIDs and Business Keys

The Event ID must be generated once when the business transaction creates the outbox record. The relay must not generate a new ID on retries. If retries assign new IDs, consumers cannot recognize two messages as the same event.

The Aggregate ID identifies which entity the event belongs to. Event ID and aggregate ID serve distinct roles:

- Event ID: identifies a single logical change.
- Aggregate ID: groups events by entity and supports ordering.
- Idempotency key: identifies a logical command/request; may differ from event ID.
- Correlation ID: links workflow steps; not a deduplication key.

## 5. Transaction Boundaries at the Producer

Business records and outbox records must be written using **the same database transaction manager** and within the same transaction.

Example:

    @Service
    public class OrderApplicationService {
        private final OrderRepository orders;
        private final OutboxRepository outbox;
        private final EventPayloadFactory payloadFactory;

        public OrderApplicationService(
                OrderRepository orders,
                OutboxRepository outbox,
                EventPayloadFactory payloadFactory) {
            this.orders = orders;
            this.outbox = outbox;
            this.payloadFactory = payloadFactory;
        }

        @Transactional
        public OrderResult confirm(ConfirmOrderCommand command) {
            Order order = orders.findForUpdate(
                command.orderId(), command.tenantId()
            ).orElseThrow(OrderNotFoundException::new);

            order.confirm();
            long version = order.version();

            orders.save(order);

            OrderConfirmed event = payloadFactory.orderConfirmed(
                order, version
            );

            outbox.save(OutboxEvent.from(
                UUID.randomUUID(),
                "Order",
                order.id().toString(),
                version,
                "OrderConfirmed",
                1,
                event
            ));

            return OrderResult.from(order);
        }
    }

These repositories, commands, events, and factories are illustrative domain components. The key point is that the method persists Order and Outbox inside one local transaction. If the outbox insert fails, the business update also rolls back; if the transaction commits, both are durable.

### 5.1. Create Events Only After Valid Domain Changes

Never create an event based on caller intent before checking the aggregate. For instance, OrderConfirmed should only be created once the Draft/Pending → Confirmed transition succeeds per domain rules.

You can let aggregates emit domain events that the application service maps to integration events. Domain events and integration events do not necessarily share payloads or lifecycles:

- Domain events operate within a bounded context.
- Integration events are public contracts for other services.
- Outbox stores integration events after the business transaction is validated.

### 5.2. Transaction Rollback

If validation, constraints, or outbox insertion fails, the transaction must roll back. Configure the transaction manager and propagation properly; do not catch and swallow exceptions before the transaction finishes.

Spring rolls back by default on unchecked RuntimeExceptions and Errors; checked exceptions follow different rules unless rollbackFor is declared. Understand your project's actual policy.

### 5.3. Avoid Calling @Transactional via Self-Invocation

In Spring proxy mode, calling a @Transactional method from another method on the same instance normally bypasses the proxy, so the annotation may not apply as expected.

Move transaction boundaries into separate beans/services or use appropriate configurations. Verify transaction behavior with integration tests against a real database rather than assuming from annotations alone.

## 6. JPA Entity for Outbox

A minimal entity:

    @Entity
    @Table(name = "outbox_events")
    public class OutboxEventEntity {
        @Id
        private UUID id;

        @Column(name = "aggregate_type", nullable = false)
        private String aggregateType;

        @Column(name = "aggregate_id", nullable = false)
        private String aggregateId;

        @Column(name = "aggregate_version")
        private Long aggregateVersion;

        @Column(name = "event_type", nullable = false)
        private String eventType;

        @Column(name = "event_version", nullable = false)
        private int eventVersion;

        @Column(name = "payload", columnDefinition = "jsonb",
                nullable = false)
        private String payload;

        @Column(name = "created_at", nullable = false)
        private Instant createdAt;

        @Column(name = "published_at")
        private Instant publishedAt;

        protected OutboxEventEntity() {}

        // Constructor and accessors omitted in this illustrative model.
    }

This snippet shows structure, not a production-ready class for every project. JSON payloads can be stored as String/JsonNode or via converters depending on driver and Hibernate version. Never use Java native serialization as a durable contract because class/package renames can break reading historical events.

### 6.1. Use JdbcTemplate When the Relay Needs SQL Control

JPA works well for business aggregates, whereas a polling relay often needs specific SQL such as SKIP LOCKED, leases, and conditional status updates. JdbcTemplate or native repository queries make locking easier to control.

You can mix JPA for business transactions and JDBC for the relay provided both share the same DataSource/transaction manager when atomicity is needed. Avoid accidentally creating two distinct DataSources or transaction managers and assuming they share a transaction.

## 7. Polling Publisher Relay

A polling relay periodically queries pending outbox records and publishes them.

A simple flow:

    SELECT pending rows
       |
       v
    Publish to broker
       |
       v
    Mark published_at

Advantages:

- Easy to understand, fewer infrastructure components.
- Uses the existing database.
- Can retry directly from remaining pending records.
- Fits small/medium systems or relaxed latency requirements.

Trade-offs:

- Adds polling load to the DB.
- Requires handling concurrency across multiple relays.
- Must avoid holding DB transactions during broker network waits.
- Needs lock/lease management if workers crash.
- Can redeliver events after a successful publish if marking fails.

### 7.1. Do Not Hold DB Transactions Open While Publishing

A poor design:

    BEGIN DB TRANSACTION
      SELECT outbox row FOR UPDATE
      publish to broker (wait network)
      UPDATE outbox SET published_at = now()
    COMMIT

If the broker slows down, the DB transaction holds locks long, reducing throughput and increasing lock contention. With multiple workers, this can deadlock or tie up connections too long.

Usually it is better to split into:

1. Claim a batch in a short transaction.
2. Commit the lease/claim.
3. Publish outside the transaction.
4. Mark success in a short transaction.
5. On publish error, schedule retry and release the lease.

Handle crashes carefully between steps; expiring claim leases lets other workers take over.

## 8. Claiming Batches Safely with FOR UPDATE SKIP LOCKED

PostgreSQL supports SKIP LOCKED so multiple relay workers pick different rows without waiting on rows locked by another worker.

An example claim via lease:

    with candidates as (
        select id
          from outbox_events
         where published_at is null
           and next_attempt_at <= now()
           and (
             locked_until is null
             or locked_until < now()
           )
         order by created_at, id
         for update skip locked
         limit :batch_size
    )
    update outbox_events o
       set locked_by = :worker_id,
           locked_until = now() + interval '30 seconds',
           attempts = attempts + 1
      from candidates c
     where o.id = c.id
    returning o.*;

This is illustrative SQL; verify syntax, isolation, indexes, and status semantics on your PostgreSQL version.

Once claimed, the transaction ends and the worker publishes each event. If the worker dies, the lease expires so another worker can pick it up.

### 8.1. Leases and Fencing

A 30-second lease is just an example. If publishing takes 45 seconds, the lease can expire while the old worker is still running; another worker can claim the same event. That creates duplicate publishes, which is why consumers still must be idempotent.

Leases can be renewed for slow work, using worker identity and claim tokens/epochs to stop stale workers from updating status after losing ownership. Even so, leases alone cannot eliminate all duplicates.

### 8.2. Per-Aggregate Event Ordering

ORDER BY created_at does not guarantee events for the same aggregate publish in business-version order if multiple workers claim in parallel.

When ordering is mandatory:

- Use aggregate ID as partition/routing key.
- Ensure only one worker processes an aggregate/lane at a time, or only claim the next event once the prior version has published.
- Include sequences/versions and check for gaps at consumers.
- Never let a retrying older event be skipped while a newer event publishes if business rules demand order.

Global ordering is expensive and rarely necessary. Usually per-aggregate or per-workflow ordering suffices.

## 9. Publish Then Mark: An Unavoidable Duplicate Window with Simple Polling

Suppose:

    1. Relay sends event E to the broker.
    2. Broker receives and confirms publish.
    3. Relay crashes before updating published_at.
    4. New relay picks up E again.
    5. E is sent a second time.

This is normal behavior under at-least-once delivery. If the relay marks published before sending:

    1. Mark E published.
    2. Relay crashes before broker receives E.
    3. E is never resent.

Thus the safer order is usually **publish confirmed by the broker before marking published**, accepting duplicates and designing idempotent consumers.

If broker confirmation times out, the outcome is uncertain: the broker might have received the message. Retry with the exact same event ID—never generate a new event ID.

## 10. Broker Acknowledgments and Delivery Semantics

Distinguish:

- **Producer send completion:** the client library dispatched the request.
- **Broker acknowledgment/confirmation:** the broker confirmed receipt per durability/replication config.
- **Consumer delivery:** the message was handed to the consumer.
- **Consumer acknowledgment/offset commit:** the consumer confirmed processing per broker semantics.

With RabbitMQ, configure publisher confirms and durable queues/messages as required. Consumers ACK after business transactions commit. With Kafka, configure producer acks/idempotence and consumer offset commits properly.

Never treat a send completion callback as proof of durability if broker settings do not guarantee it.

### 10.1. Kafka

Producers can use idempotent producers to minimize duplicates from producer-layer retries within Kafka's scope. However, that does not replace event IDs/inboxes at consumers and does not solve atomicity between PostgreSQL and Kafka.

A transactional Kafka producer can coordinate topic writes and offsets inside a Kafka transaction for certain Kafka-to-Kafka pipelines. It does not merge Order Service's PostgreSQL transaction with Inventory Service's database.

### 10.2. RabbitMQ

Publisher confirms inform producers that the broker confirmed publishing. Durable queues, persistent messages, and replication/quorum queues determine message survival depending on configuration. Consumer ACKs should happen only after local business transactions commit.

If a consumer ACKs before commit and the DB rolls back, the message can vanish from the queue with no business update persisted.

## 11. CDC Relay as an Alternative to Polling

Another option uses Change Data Capture reading the database transaction log—for example Debezium with PostgreSQL WAL—and publishing outbox rows to Kafka.

    Business DB transaction
      +--> orders
      +--> outbox_events
                |
                v
           PostgreSQL WAL
                |
                v
             Debezium
                |
                v
              Kafka
                |
                v
            Consumers

Advantages:

- Eliminates continuous polling queries.
- Reduces published_at updates on the outbox table.
- CDC follows the transaction log and scales to high throughput.
- Offsets and log streams recover via connector mechanisms.

Trade-offs:

- Adds connector infrastructure, schema registry/serialization, and operations.
- Requires monitoring replication slots/WAL retention; a stalled connector can fill disk.
- Must manage snapshots, schema evolution, and offsets.
- Connector replays can re-emit records.
- Consumers still need idempotency.

With CDC, a published_at column solely to mark relay progress is unnecessary if the connector manages checkpoints. Still, establish a cleanup policy for outbox rows once the connector has safely passed them—never delete rows still needed for replay.

## 12. Spring Boot: Configuring Producer and Transaction Manager

Conceptual configuration:

    @Configuration
    public class OutboxConfiguration {
        @Bean
        Clock clock() {
            return Clock.systemUTC();
        }
    }

Spring Boot can auto-configure DataSource, JPA, and KafkaTemplate from properties. What matters is that the business service and outbox repository use the same database transaction manager.

With multiple databases, specify which transaction manager governs both operations. Two separate @Transactional managers do not magically form a cross-database atomic transaction.

Never slap @Transactional("dbTxManager") on a method assuming Kafka send joins that transaction. If using a Kafka transaction manager, understand coordination and limits across the two systems; Outbox is typically chosen precisely to avoid relying on distributed commits between DB and broker.

## 13. Spring Boot: Writing Business Records and Outbox in One Transaction

Example with Spring Data:

    @Service
    public class OrderService {
        private final OrderRepository orderRepository;
        private final OutboxRepository outboxRepository;
        private final ObjectMapper objectMapper;

        public OrderService(
                OrderRepository orderRepository,
                OutboxRepository outboxRepository,
                ObjectMapper objectMapper) {
            this.orderRepository = orderRepository;
            this.outboxRepository = outboxRepository;
            this.objectMapper = objectMapper;
        }

        @Transactional
        public Order confirm(ConfirmOrderCommand command) {
            Order order = orderRepository
                .findByIdAndTenantId(
                    command.orderId(), command.tenantId()
                )
                .orElseThrow(OrderNotFoundException::new);

            order.confirm();
            orderRepository.save(order);

            OrderConfirmed payload = new OrderConfirmed(
                order.getId(),
                order.getTenantId(),
                order.getVersion(),
                order.getTotal()
            );

            OutboxEvent event = OutboxEvent.create(
                UUID.randomUUID(),
                "Order",
                order.getId().toString(),
                order.getVersion(),
                "OrderConfirmed",
                1,
                serialize(payload, objectMapper)
            );

            outboxRepository.save(event);
            return order;
        }
    }

This is an illustrative pattern; add constructors, entity mappings, validation, error handling, and project imports. Order and OutboxEvent must persist within the same transaction. If payload serialization fails before commit, the transaction must roll back.

### 13.1. Immutable Event Payloads

Once saved to the outbox, the payload should be a snapshot of the event at transaction commit time. Never let a relay later query the current Order and reconstruct historical events on the fly: the order may have already changed state, falsifying historical events.

Payloads need enough data for consumers per contract without dumping every entity field. Passing just aggregate ID/version so consumers call the owner's API is possible when use cases allow, though it introduces synchronous coupling and may fail to reconstruct historical state accurately.

## 14. Idempotent Consumers: The Inbox Pattern

Consumers can receive an event multiple times due to:

- Relay republishing.
- Broker redeliveries after consumer restarts.
- Consumer finishing work yet crashing before ACK/offset commit.
- Offset resets or message replays.
- Operators manually replaying DLQs.
- Producers retrying due to lost confirmations.

**The Inbox pattern** records processed event IDs within the same database transaction as the consumer's business updates.

Schema:

    create table processed_messages (
        consumer_name varchar(150) not null,
        event_id uuid not null,
        processed_at timestamptz not null default now(),
        primary key (consumer_name, event_id)
    );

The consumer performs:

1. Start database transaction.
2. Attempt to insert (consumer_name, event_id).
3. On unique conflict, the event was already processed; skip business side effects.
4. If insert succeeds, update business state.
5. Commit both the processed record and business state together.
6. After transaction commit succeeds, ACK the message or commit Kafka offset per chosen strategy.

If the transaction rolls back, both the inbox record and business update roll back. When redelivered, the consumer can retry cleanly.

### 14.1. Why Must the Inbox Share the Transaction?

Broken design:

    INSERT processed_messages;  -- transaction A commits
    UPDATE inventory;           -- transaction B fails

When redelivered, the inbox claims it was already processed even though inventory never updated. The event is dropped permanently.

Correct design:

    BEGIN
      INSERT processed_messages;
      UPDATE inventory;
    COMMIT

Both succeed or roll back together in the same local DB transaction.

### 14.2. Insert-on-Conflict in PostgreSQL

One way to claim processing rights:

    insert into processed_messages (
        consumer_name, event_id
    )
    values (:consumer_name, :event_id)
    on conflict do nothing;

If affected row count is 1, the event is newly claimed. If 0, it was already recorded. Execute this inside the same transaction as the business update.

Unique constraints coordinate multiple consumer instances; doing a SELECT check followed by a separate INSERT suffers from race conditions.

## 15. Spring Boot: Idempotent Consumer with Inbox

Example using JdbcTemplate and transactions:

    @Service
    public class InventoryEventHandler {
        private static final String CONSUMER = "inventory-order-events";

        private final JdbcTemplate jdbc;
        private final InventoryRepository inventory;

        public InventoryEventHandler(
                JdbcTemplate jdbc,
                InventoryRepository inventory) {
            this.jdbc = jdbc;
            this.inventory = inventory;
        }

        @Transactional
        public void handle(OrderConfirmed event) {
            int inserted = jdbc.update(
                """
                insert into processed_messages(
                    consumer_name, event_id
                )
                values (?, ?)
                on conflict do nothing
                """,
                CONSUMER,
                event.eventId()
            );

            if (inserted == 0) {
                return; // duplicate: business update already committed
            }

            inventory.reserveForOrder(
                event.tenantId(),
                event.orderId(),
                event.items()
            );
        }
    }

If reserveForOrder throws an unchecked exception under the same transaction manager, the inbox insert rolls back alongside the business update. When the broker redelivers, the handler can retry.

If the business method catches and swallows exceptions, the transaction may wrongly commit the inbox record. Let errors propagate or explicitly mark rollback per policy. For checked exceptions, configure rollbackFor where needed.

**Never manually ACK a message before the transactional method commits.** If a listener calls a separate transactional bean, understand when the proxy commits relative to listener container acknowledgment. Configure ack modes properly and test crashes/rollbacks to verify.

## 16. Consumer Acknowledgments and Kafka Offsets

In Kafka, offset commits record how far a consumer group has progressed. If offsets commit before the database transaction:

    Commit offset -> succeeds
    DB update     -> fails

Kafka will not redeliver past the committed offset, losing the business update.

If the DB commits before the offset:

    DB update     -> succeeds
    Consumer crashes before offset commit

Kafka redelivers the event; inbox deduplication blocks repeating the business update. This order usually fits local-DB consumers.

Still, watch out for batch listeners, acknowledgment modes, concurrent partitions, and container auto-commits. Configuration must ensure offsets never advance past records not yet successfully processed per desired semantics.

Kafka transactions can atomically commit output Kafka records and consumed offsets inside a Kafka transaction; when business state lives in PostgreSQL, inbox/local transactions remain necessary for coordination.

## 17. RabbitMQ Acknowledgments

With RabbitMQ:

- Manual acknowledgment ensures the consumer ACKs only after the business transaction commits.
- If the consumer crashes before ACK, the broker redelivers.
- If ACK occurs before DB commit and the transaction rolls back, the message can be lost.
- If DB commit finishes yet ACK fails, the broker redelivers; the inbox handles the duplicate.

Configure prefetch to limit unacked messages and stop one consumer from hoarding work. Retries can use delayed retry/dead-letter topologies; never continuously requeue failing messages in a tight loop.

## 18. Idempotency by Event ID vs. Business Key

An inbox event ID prevents duplicates of **the same message**. Yet two distinct events can represent the same logical action if a producer creates a fresh event on a retried request.

For instance, a client sends CreatePayment twice and the producer accidentally generates two different event IDs. The inbox sees two distinct events. Thus command-boundary idempotency is also needed:

- Clients supply a stable Idempotency-Key per logical command.
- Producers persist key, caller scope, and request hash.
- Unique constraints block creating two order/payment commands for the same key.
- With matching key and payload, return the prior result or in-progress status.
- With matching key and differing payload, return conflict per contract.

Consumers may also enforce unique business constraints such as allowing only one reservation per (tenant_id, order_id). Event ID dedup and business uniqueness guard two distinct layers.

## 19. External Side Effects Outside the Inbox Transaction

Suppose a consumer processes OrderConfirmed:

    BEGIN DB
      INSERT processed_messages
      UPDATE inventory
      CALL external shipping API
    COMMIT

An HTTP call is not covered by a database transaction. If the shipping API succeeds yet the DB commit fails, event redelivery can create a second shipment.

Do not hold DB transactions open during external API calls pretending they are atomic. Instead:

1. Inside the local transaction, record inbox + update state + insert an outbox command.
2. Commit.
3. A relay dispatches the command to the external API.
4. Send a stable idempotency key to the provider if supported.
5. Persist external operation references/statuses.
6. Reconcile on response timeouts or unknown outcomes.

Example:

    OrderConfirmed
       |
       v
    Shipping Consumer transaction
       +--> inbox record
       +--> shipment_request status=PENDING
       +--> outbox CreateShipment
       |
       v
    Commit
       |
       v
    External API relay
       |
       v
    Shipping provider

When a provider lacks idempotency, query by external reference, build local deduplication, or run reconciliation processes. A local inbox alone cannot guarantee exactly-once external side effects.

## 20. Ordering and Business Versions

Inboxes block duplicate event IDs; they do not stop older events from overwriting newer ones.

Example:

    Order v10: CONFIRMED
    Order v11: CANCELLED

The consumer receives v11 first, then v10. An unconditional state update resurrects the order as CONFIRMED.

You need:

- aggregate ID and sequence/version.
- aggregate-based partition keys when broker ordering is needed.
- consumer version guards.
- gap detection if every transition must be applied.
- tombstones or terminal states preventing old events from reviving entities.

A conditional upsert:

    update order_projection
       set status = :status,
           version = :incoming_version
     where order_id = :order_id
       and version < :incoming_version;

If the updated row count is 0, either the event is stale or the aggregate does not exist yet; distinguish those cases. If version jumps from 10 to 12 and event 11 held a mandatory transition, the consumer cannot casually skip 11.

### 20.1. Kafka Partition Keys

Using aggregate ID as message key usually keeps events for the same aggregate in one partition. However:

- Ordering holds only within a single partition.
- Increasing partition counts alters key distribution.
- Multiple topics have no shared ordering.
- Consumer concurrency within a partition must follow container semantics.
- Retry topics can send an old event back behind newer events.

Version guards remain essential even with partition keys.

## 21. Retries, Backoff, and Consumer Dead-Letter Queues

Error classification:

**Transient:** temporary network issues, database failovers, recoverable rate limits. Perform bounded retries with backoff.

**Permanent/business:** schema-invalid payloads, invariant violations, missing tenants, unsupported events. Do not retry infinitely.

**Unknown outcome:** external API timeouts after side effects might have occurred. Require idempotency/status lookups/reconciliation.

Retry policies should define:

- Maximum attempts or retry budgets.
- Exponential backoff and jitter.
- Exception/status classification.
- Work deadlines/TTLs.
- Alerted DLQ or quarantine.
- Safe replay procedures after fixes.
- Metrics on attempts and oldest message age.

Never immediately and continuously requeue failing messages; it burns consumer and broker CPU while starving healthy messages.

### 21.1. A DLQ Is Not Where Responsibility Ends

DLQs need owners, dashboards, retention, reason codes, access controls, and replay procedures. When replaying:

- Keep the original event ID if it is the same logical event.
- Verify whether consumers already processed the event earlier.
- Never alter payloads arbitrarily while preserving the event ID without auditing.
- If issuing a new business correction event, assign a new event ID and link causation/correlation.
- Evaluate ordering relative to subsequent events of the same aggregate.

## 22. Outbox/Inbox Cleanup and Retention

Unbounded outboxes grow forever without relay cleanup. Inboxes likewise grow with every processed message.

### 22.1. Outbox Retention

Options:

- Delete published records after a retention window.
- Archive to object storage or history tables.
- Partition by time and drop expired partitions.
- Retain critical events longer for audit requirements.

Clean up only after:

- Broker confirms publication per configuration.
- Connector/consumer replay windows no longer need the records.
- Backup/recovery policies are satisfied.
- Records are no longer needed for reconciliation or audits.

Never delete pending/failed records merely because they are old. Alert and resolve them.

### 22.2. Inbox Retention

Deleting processed event IDs too early allows replayed old messages to repeat side effects. Retention must at least cover broker retention, DLQ replay windows, backup restore windows, and operational policies.

For financial operations, business uniqueness/ledger constraints may need to outlive inbox retention. Do not rely solely on a short-lived dedup table to protect long-term invariants.

### 22.3. Partitioning and Indexes

At hundreds of millions of outbox rows:

- Partition by created_at/time.
- Use partial indexes for pending records.
- Avoid excessive indexes that slow producer transactions.
- Clean up by dropping partitions instead of massive DELETEs.
- Monitor vacuum/bloat and disk space.
- Cap payload sizes and omit unnecessary data.

Schemas and retention must reflect throughput, broker replays, compliance, and backup/restore needs.

## 23. Spring Boot Listeners: Processing Messages and ACKing at the Right Time

A listener can delegate to a transactional handler bean:

    @Component
    public class OrderEventListener {
        private final InventoryEventHandler handler;

        public OrderEventListener(InventoryEventHandler handler) {
            this.handler = handler;
        }

        @KafkaListener(
            topics = "orders.events",
            groupId = "inventory-service"
        )
        public void onMessage(OrderConfirmed event) {
            handler.handle(event);
        }
    }

The handler is a separate bean annotated with @Transactional. This lets the listener call through the Spring proxy so the transaction finishes before the listener method returns, subject to container/ack-mode settings.

Configure Kafka listener containers to commit offsets after the listener succeeds. With manual acknowledgment, acknowledge only after handler commit. Check batch modes, async return types, and error handlers because they alter lifecycles.

For RabbitMQ, listener containers follow similar manual ACK semantics: basicAck only after handler commit. When handlers throw, reject/nack per retry/DLQ policy.

Never copy default configs blindly between Kafka and RabbitMQ; delivery/ACK/offset semantics differ.

## 24. Transaction Propagation and Multiple Datasources

Outbox is atomic only when business rows and outbox rows share the same transaction boundary. Watch out for:

- Business repository on the primary DataSource, outbox repository on another DataSource.
- @Transactional binding only one transaction manager when multiple DBs exist.
- Internal method calls bypassing proxies.
- Async executors running outside the transaction.
- Transactions committing before outbox saves due to REQUIRES_NEW propagation.
- Publishing events in @TransactionalEventListener(AFTER_COMMIT) mistaken for a durable outbox.

If business data sits in database A and the outbox in database B, writing both is still a dual write. Place the outbox in the same DB as the source of truth, or use another designed and verified coordination mechanism.

## 25. Does @TransactionalEventListener(AFTER_COMMIT) Replace Outbox?

Spring supports:

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void publish(OrderCreated event) {
        kafkaTemplate.send(...);
    }

This ensures the listener runs after the transaction commits, yet **is not durable across crashes** between DB commit and listener publish:

    DB commit succeeds
    Process crashes
    AFTER_COMMIT listener never publishes
    Event is lost

Thus AFTER_COMMIT suits best-effort internal side effects or setups with separate durability guarantees, yet does not replace transactional outbox when missing integration events is unacceptable.

Spring application events can decouple code in-process, while outbox records remain the durable source for the relay.

## 26. Outbox Relay Concurrency and Starvation

Multiple workers can claim batches in parallel. Address:

- Row locking/leases.
- Dead or stalled workers.
- Leases expiring while publishing is still running.
- A poison event perpetually blocking the head of the queue.
- Per-aggregate ordering.
- Retry schedules starving pending records.
- Batch sizes and broker throughput.
- Worker scaling up/down.
- Graceful shutdowns to avoid abandoning claims improperly.

If using ORDER BY created_at and one old event keeps failing, it can block newer events unless retries push it onto its own schedule. Use next_attempt_at, attempts, and quarantine after a threshold.

Never mark an event PUBLISHED just to ignore errors. If a business event cannot publish, move it to a failed/quarantined state with human attention and alerts.

## 27. Distinguishing Business/Domain Events vs. Integration Events

A domain event may carry internal details used by handlers inside the same bounded context. An integration event is a public contract for other services.

Example:

    Domain event:
      OrderPricingRecalculated

    Integration event:
      OrderConfirmed

Do not publish every internal event onto the broker. Integration events should:

- Have stable schemas.
- Express facts that already occurred.
- Carry the minimal required data.
- Include event ID, aggregate ID, version, and occurredAt.
- Carry valid tenant/correlation context.
- Hide entity internals.
- Have versioning/compatibility policies.

Consumers should not infer business state from event names unless semantics are documented.

## 28. Observability for Outbox and Consumers

Monitor producers, relays, and consumers alike.

| Metric | Meaning |
| --- | --- |
| outbox_pending_count | Pending record count |
| outbox_oldest_pending_age_seconds | Age of oldest pending record |
| outbox_publish_total | Successful publishes |
| outbox_publish_failures_total | Publish failures |
| outbox_retry_total | Retry attempts |
| outbox_lease_expired_total | Expired leases |
| outbox_quarantined_total | Records requiring manual handling |
| consumer_received_total | Received messages |
| consumer_processed_total | Newly processed messages |
| consumer_duplicate_total | Deduplicated messages |
| consumer_processing_failures_total | Processing failures |
| consumer_processing_duration_seconds | Processing duration |
| consumer_lag | Lag behind broker |
| inbox_size | Recorded event ID count |
| business_reconciliation_mismatch | Mismatches needing reconciliation |

Metric names are illustrative. Use bounded-cardinality labels such as service, topic, event_type, status, and consumer group; never attach order_id/event_id as metric labels.

### 28.1. Essential Alerts

- Outbox oldest pending age exceeding SLO.
- Steadily growing pending counts.
- Increasing relay publish errors or lease expirations.
- New messages entering DLQ/quarantine.
- Consumer lag threatening business deadlines.
- Unusual spikes in duplicate rates.
- Inbox or outbox DB growing rapidly/low disk.
- Consumers succeeding yet business reconciliation spotting missing state.
- Relay not publishing despite pending records in DB.

A broker can look healthy while the relay is dead; build end-to-end dashboards from business commits through consumer outcomes.

## 29. Security and Data Hygiene in Events

Outboxes and brokers retain data longer than the original request. Ensure:

- Include only data consumers truly need.
- Never send passwords, access tokens, secrets, or credentials.
- Classify PII and apply encryption/access policies.
- Protect outbox/inbox tables and DLQs with least privilege.
- Restrict event read/replay permissions.
- Never log full payloads when debugging.
- Define retention and deletion policies.
- Authenticate tenant context at consumers; do not trust tenant IDs inside payloads from untrusted producers.
- Validate schemas and message sizes to prevent oversized or malicious payloads.

If event payloads hold PII snapshots, define how historical events, DLQs, archives, and backups comply when users request deletion. Never silently edit historical payloads without an audit trail.

## 30. Failure Matrix: What Happens at Each Point?

| Failure Point | Possible State | Recovery |
| --- | --- | --- |
| Before DB commit | Business and outbox roll back | Client retries command with idempotency |
| Outbox insert fails | Business transaction rolls back | Fix DB/validation, retry |
| After DB commit, before relay | Outbox remains pending | Relay resumes when healthy |
| Broker rejects publish | Outbox still unpublished | Backoff and retry |
| Broker accepts, response lost | Publish outcome unknown | Retry with same event ID; consumer dedupes |
| Publish succeeds, relay crashes before mark | Event resent | Inbox/idempotent consumer |
| Consumer crashes before DB commit | Inbox/business roll back | Broker redelivers |
| Consumer DB commits, crashes before ACK | Message redelivered | Inbox detects duplicate and skips |
| External API succeeds, DB misses outcome | External side effect happened | Provider idempotency/reconciliation |
| Schema-invalid event | Consumer cannot process | Quarantine/DLQ, fix consumer, replay |
| Outbox disk full | Producer transactions fail | Alert/capacity/safe cleanup |

This is a useful pre-implementation analysis: list every crash point, durable state, and subsequent retry behavior.

## 31. Testing Against Real PostgreSQL and Brokers

Unit tests mocking repositories cannot prove transactions, locking, unique constraints, or ACK semantics.

Integration tests should cover:

**Producer atomicity**
- Business insert/update and outbox commit together.
- Outbox insert failure rolls back the business transaction.
- Domain validation failures produce no events.
- Transaction rollbacks emit no events.
- Stored payload matches an exact snapshot at commit time.

**Relay**
- Pending rows publish and get marked.
- When broker is unavailable, records stay pending/retry.
- Publish succeeding before relay crash causes a duplicate with the exact same event ID.
- Two relay workers claiming do not process the same row normally.
- Expired leases are taken over by another worker.
- Per-aggregate ordering obeys policy.

**Consumer**
- Receiving the same event ID repeatedly produces one business update.
- Concurrent duplicate deliveries across two consumer instances are stopped by unique constraints.
- DB transaction rollback leaves no inbox record.
- Crashing after commit before ACK leads to a deduplicated redelivery.
- Older events never overwrite newer versions.
- Deletes/tombstones are never resurrected by stale events.

**External side effects**
- Timeouts after the provider may have executed the command.
- Retrying with the same idempotency key.
- Reconciliation for UNKNOWN states.
- No double charges/double shipments.

**Operations**
- DLQ, retry schedules, and replays.
- Retention/cleanup never deletes pending records.
- Growing backlogs and alerts.
- Rolling deploys with mismatched producer/consumer schema versions.

Use Testcontainers for PostgreSQL and Kafka/RabbitMQ. Use Awaitility or bounded polling for async assertions; never rely on fixed sleeps as proof of completion.

## 32. Example Integration Test for Consumer Duplicates

JUnit pseudo-test:

    @Test
    void duplicateEventChangesInventoryOnlyOnce() {
        OrderConfirmed event = sampleEvent(
            UUID.fromString("00000000-0000-0000-0000-000000000123")
        );

        handler.handle(event);
        handler.handle(event);

        assertThat(inventory.reservedQuantity(event.orderId()))
            .isEqualTo(2);

        assertThat(inbox.count(
            "inventory-order-events", event.eventId()
        )).isEqualTo(1);
    }

This is an illustrative test skeleton. Set up a real database/container, seed data, and proper assertions. Crucially, assert **final business state**, not merely that a handler was called once. Also add concurrent execution tests to prove unique constraints handle races.

## 33. Outbox with Multiple Events in One Transaction

A single business command can emit multiple events. Decide:

- Are all events written in the same transaction?
- Which sequence expresses event order within the aggregate?
- If one event fails to publish, may later events go ahead?
- Which consumers need each event?
- Which events are public contracts vs. internal?

For instance, an order might emit OrderConfirmed and InvoiceRequested. If both reflect one commit, save both in the same transaction. When order matters, attach aggregate_version/event_sequence and enforce it across relays and consumers.

Do not assign the same aggregate_version to multiple events and assume ordering can be inferred if consumers require intra-transaction order; add a distinct event sequence or stable tie-breaker.

## 34. Batch Relays and Throughput

Large batch sizes reduce query overhead yet increase lease durations and the blast radius of events published prior to a crash. Small batches shrink blast radius yet cost more round trips.

Measure:

- Outbox insert rate.
- Relay fetch latency.
- Broker publish confirmation latency.
- DB update latency.
- Pending age and queue depth.
- Batch retry/failure rates.
- DB pool utilization.
- Broker throughput/partition distribution.

Do not spin up dozens of relay workers to drain a backlog if the broker or consumers are the bottleneck. Scaling relays requires considering ordering, lock contention, and downstream capacity.

## 35. Outbox Cleanup and Schema Evolution

A production outbox table needs a lifecycle strategy:

- Retain published records for audit/replay windows as needed.
- Archive or partition by time at scale.
- Clean up in batches to avoid huge delete transactions.
- Keep pending/failed records until resolved or operationally decided.
- Never delete records merely due to age.
- Keep historical event schemas readable or maintain upcasters/converters.
- Evolve payload schemas while keeping consumers able to read historical messages.

When altering the outbox schema, never deploy consumers/relays assuming new fields exist before database migrations apply. Use expand-contract on tables and serializers.

## 36. When to Choose CDC Relay Over Polling?

Polling fits moderate throughput, simple operations, and multi-second latency tolerances. CDC fits high event rates, reducing polling queries, or organizations already running log-based streaming platforms.

| Criterion | Polling Relay | CDC Relay |
| --- | --- | --- |
| Operational components | Fewer | Connector/CDC stack |
| Latency | Tied to polling/batches | Often lower |
| DB polling load | Present | Fewer polling queries |
| Publish status column | Usually present | Often unnecessary |
| Checkpoint | DB row/lease | Connector offset/log position |
| Replay | By outbox rows | By offset/retention |
| Failure modes | Locks/leases/duplicates | WAL retention/connector lag/schema |
| Best suited for | Simplicity, moderate volume | Streaming platforms, high volume |

Neither option wins universally. Account for operational cost, recovery, retention, and ordering requirements.

## 37. Common Mistakes

**"Adding @Transactional is enough to commit DB and Kafka together."** Default DB transaction managers do not cover the broker.

**"Send the message first, then save the outbox."** Outbox must be written inside the same transaction as the business change.

**"Mark published before sending."** Crashing after marking loses events.

**"Publish then mark guarantees exactly-once."** Crashing between steps causes duplicates; consumers must be idempotent.

**"Consumer SELECT then INSERT into inbox is enough."** Two instances can both SELECT nothing and both proceed; unique constraints/atomic inserts must arbitrate.

**"Commit inbox insert separately before updating business state."** Can mark processed even when the business update fails.

**"ACK before DB commit."** Crashing post-ACK before commit loses business updates.

**"Event IDs solve every duplicate."** Two different event IDs can still represent the same logical command; idempotency/business unique keys are still needed.

**"Kafka idempotent producer protects all consumer side effects."** It only handles a producer/broker scope, not downstream databases or external APIs.

**"Put external APIs inside @Transactional."** HTTP calls never roll back with database transactions.

**"Infinite retries prevent losing messages."** Creates hot loops, backlogs, and can crush dependencies.

**"Once it hits the DLQ, we're done."** Failed messages still need owners, alerts, retention, and replays.

**"Inboxes can be purged after a few hours."** Subsequent replays from backups/DLQs can re-trigger side effects.

**"Event ordering is automatic."** Specify partition/aggregate scopes, versions, and retry semantics.

**"Just serialize the entity as outbox payload."** Couples contracts to JPA models, risks PII leaks, and breaks replays when entities evolve.

## 38. Step-by-Step Implementation Guide

1. **Identify business events:** emit events only on valid aggregate state transitions.
2. **Define contracts:** event type, ID, aggregate key, schema version, business version, and minimal payload.
3. **Create the outbox schema:** pending index, statuses, retry/lease fields, and retention.
4. **Write outbox inside business transactions:** use the same DB transaction manager.
5. **Choose a relay:** polling or CDC based on volume, latency, and operational capacity.
6. **Confirm publishes:** use appropriate broker confirmations/ACKs.
7. **Accept at-least-once:** retry with the same event ID; never assume exactly-once.
8. **Create the inbox:** unique key per consumer + event ID.
9. **Update business state in the same inbox transaction:** commit/roll back atomically.
10. **Place ACK/offset after commit:** verify listener container settings.
11. **Protect external side effects:** idempotency keys, outbox commands, and reconciliation.
12. **Handle ordering:** aggregate versions/sequences, partition keys, and gap policies.
13. **Design retries/DLQs:** bounded attempts, backoff, jitter, owners, and replays.
14. **Observe:** pending age, publish failures, duplicate rates, consumer lag, and business outcomes.
15. **Test failure windows:** crashes before/after commit, publish, mark, and ACK.
16. **Operate retention:** safe cleanup, backups, schema evolution, and auditing.

## 39. Practical Exercise

An Order Service uses PostgreSQL and Kafka. When an order confirms, Inventory Service must reserve stock and Notification Service sends an email. Assumptions:

- Orders can receive repeated confirm commands from client retries.
- Producers can crash after DB commit.
- Brokers can receive events while relays miss confirmations.
- Consumers can crash after DB commit before ACK.
- Inventory reservations must never be created twice.
- Email providers may succeed yet time out on response.
- Events for the same order must process in version order.

**Requirements:**

1. Design an outbox table with event ID, aggregate key/version, payload, status, and retry/lease fields.
2. Define the transaction committing order and outbox atomically.
3. Choose polling or CDC relay and justify it.
4. Handle publish succeeding while the relay crashes before marking.
5. Design an inbox unique on consumer_name + event_id.
6. Ensure inbox and inventory updates share one local transaction.
7. Specify timing for Kafka offsets/RabbitMQ ACKs.
8. Prevent two consumer instances from processing the same event concurrently.
9. Distinguish duplicate events from command retries carrying new event IDs.
10. Handle version 12 arriving before version 11.
11. Move emails to an external command/outbox and handle ambiguous timeouts.
12. Define retries, DLQs, retention, and replays.
13. Design metrics/alerts detecting pending backlogs and duplicate rates.
14. Write integration tests for crashing after commit before ACK.
15. Explain why exactly-once across the whole workflow cannot be guaranteed by the broker alone.

**Reference Solution Direction:** Order and outbox persist in the same PostgreSQL transaction; relay publishes then marks, accepting duplicates; event ID stays fixed; Inventory consumer inserts inbox and reserves stock in one transaction; offset/ACK follows commit; business idempotency keys guard command retries; version guards protect ordering; Email consumer persists durable outbound requests and uses provider idempotency/reconciliation; DLQs and metrics have owners.

## 40. Acceptance Checklist

### Producer / Outbox

- Are events emitted only on valid business state transitions?
- Do business rows and outbox rows share the same database transaction?
- Do rollbacks leave zero events behind?
- Are Event IDs stable across all retries?
- Are Aggregate IDs/versions and schema versions clear?
- Do payloads follow a contract rather than depending on JPA entities?
- Does the relay verify appropriate broker confirmations?
- Are duplicates safe if publish succeeds yet marking fails?
- Are claims/leases/concurrency bounded?
- Is per-aggregate ordering handled where needed?

### Consumer / Inbox

- Is the inbox unique per consumer and event ID?
- Do inbox inserts and business updates share one transaction?
- Do ACKs/offsets advance only after commit?
- Are concurrent duplicates stopped by database constraints?
- Do business command retries carry idempotency keys?
- Do stale/out-of-order events hit version guards?
- Do external side effects have provider idempotency or reconciliation?
- Do retries/DLQs have limits, alerts, and replay policies?

### Operations

- Are pending age/backlog/lag monitored?
- Is disk/WAL/partition/inbox retention sufficient?
- Does cleanup avoid deleting pending or replay-needed records?
- Are PII and event access privileges protected?
- Are crash tests run across every failure window?
- Do runbooks cover broker outages, relay backlogs, DLQs, and replays?
- Is schema evolution compatible with historical events?
- Are business invariants verified after processing?

---

**Core Takeaway:** Transactional Outbox ensures **business changes and event-emission intent commit atomically inside a single database transaction**. Relays typically deliver at-least-once, making duplicates a first-class failure mode to design for. Consumers use an Inbox/unique event ID, update business state in the same transaction, and ACK after commit; command retries need idempotency keys, ordering needs versions/sequences, and external side effects need follow-on outboxes and reconciliation. Combining these with bounded retries, DLQs, observability, and failure-window integration tests enables distributed workflows to recover safely when processes, databases, brokers, or consumers fail.